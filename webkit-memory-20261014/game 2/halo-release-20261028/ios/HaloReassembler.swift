// Bounded assembly of the supplied Python format, including early XOR parity.
import Foundation

final class HaloReassembler {
    struct Completed {
        let frameID:UInt32, data:Data, captureNs:UInt64, isKey:Bool
    }
    private struct Meta {
        let count:Int, captureNs:UInt64
        var key:Bool?, frameLen:Int?
    }
    private struct Parity:Equatable { let size:Int, data:Data }
    private var parts=[UInt32:[Int:Data]](), meta=[UInt32:Meta](), parity=[UInt32:[Int:Parity]]()
    private var order=[UInt32](), newestDone:UInt32?
    private let lookahead:UInt32, maxPending:Int
    private(set) var framesOK=0,framesLost=0,fragmentsLate=0,fragmentsRepaired=0,parityUnused=0,packetsInvalid=0

    init(lookahead:UInt32=2,maxPending:Int=Halo.maxPendingFrames) {
        precondition(lookahead<=64 && (1...Halo.maxPendingFrames).contains(maxPending))
        self.lookahead=lookahead;self.maxPending=maxPending
    }
    private static func after(_ a:UInt32,_ b:UInt32)->Bool { let distance=a &- b;return distance>0 && distance<0x80000000 }
    private func stale(_ fid:UInt32)->Bool { newestDone.map { !Self.after(fid,$0) } ?? false }
    private func reject()->Completed? { packetsInvalid+=1;return nil }
    private func drop(_ fid:UInt32,lost:Bool=false) {
        parts[fid]=nil;meta[fid]=nil;parity[fid]=nil;order.removeAll { $0==fid }
        if lost { framesLost+=1 }
    }
    private func create(_ fid:UInt32,count:Int,captureNs:UInt64) {
        guard meta[fid]==nil else { return }
        if order.count>=maxPending { drop(order[0],lost:true) }
        order.append(fid);parts[fid]=[:];parity[fid]=[:]
        meta[fid]=Meta(count:count,captureNs:captureNs)
    }
    func add(_ datagram:Data)->Completed? {
        guard let type=haloPacketType(datagram) else { return reject() }
        switch type {
        case Halo.tVideo:return addData(datagram)
        case Halo.tFEC:return addParity(datagram)
        default:return nil
        }
    }
    private static func fragmentLength(_ frameLen:Int,_ idx:Int,_ count:Int)->Int {
        idx<count-1 ? Halo.mtuPayload:frameLen-(count-1)*Halo.mtuPayload
    }
    private func addData(_ d:Data)->Completed? {
        guard (Halo.videoHeaderSize...(Halo.videoHeaderSize+Halo.mtuPayload)).contains(d.count),let h=VideoHeader(d) else { return reject() }
        let count=Int(h.fragCount),idx=Int(h.fragIdx),size=d.count-Halo.videoHeaderSize
        guard d[d.startIndex+3]==0,h.flags & ~(Halo.fLast|Halo.fKey)==0,
              (1...Halo.maxFragments).contains(count),idx<count,h.isLast==(idx==count-1),
              (idx==count-1 || size==Halo.mtuPayload),(size>0 || count==1) else { return reject() }
        if stale(h.frameID) { fragmentsLate+=1;return nil }
        let length:Int?=idx==count-1 ? (count-1)*Halo.mtuPayload+size:nil
        guard length.map({ $0<=Halo.maxFrameBytes }) ?? true else { return reject() }
        if let old=meta[h.frameID] {
            guard old.count==count,old.captureNs==h.captureNs,old.key.map({$0==h.isKey}) ?? true else { return reject() }
            if let frameLen=old.frameLen {
                guard size==Self.fragmentLength(frameLen,idx,count),length.map({$0==frameLen}) ?? true else { return reject() }
            }
        }
        let data=d.subdata(in:(d.startIndex+Halo.videoHeaderSize)..<d.endIndex)
        if let old=parts[h.frameID]?[idx],old != data { return reject() }
        create(h.frameID,count:count,captureNs:h.captureNs)
        meta[h.frameID]!.key=h.isKey
        if let length { meta[h.frameID]!.frameLen=length }
        parts[h.frameID]![idx]=data
        // Retry only this group, avoiding an all-groups scan on each fragment.
        repair(h.frameID,group:idx/Halo.fecGroup)
        return complete(h.frameID)
    }
    private func addParity(_ d:Data)->Completed? {
        guard d.count==Halo.maxDatagramSize,let h=FECHeader(d) else { return reject() }
        let length=Int(h.frameLen),count=max(1,(length+Halo.mtuPayload-1)/Halo.mtuPayload)
        let group=Int(h.groupIdx),size=Int(h.groupSize),start=group*Halo.fecGroup
        guard d[d.startIndex+3]==0,h.flags==0,length<=Halo.maxFrameBytes,
              start<count,size==min(Halo.fecGroup,count-start) else { return reject() }
        if stale(h.frameID) { parityUnused+=1;return nil }
        if let old=meta[h.frameID] {
            guard old.count==count,old.captureNs==h.captureNs,old.frameLen.map({$0==length}) ?? true else { return reject() }
        }
        if let chunks=parts[h.frameID],chunks.contains(where:{ $0.value.count != Self.fragmentLength(length,$0.key,count) }) { return reject() }
        let value=Parity(size:size,data:d.subdata(in:(d.startIndex+Halo.fecHeaderSize)..<d.endIndex))
        if let old=parity[h.frameID]?[group],old != value { return reject() }
        create(h.frameID,count:count,captureNs:h.captureNs);meta[h.frameID]!.frameLen=length
        parity[h.frameID]![group]=value
        repair(h.frameID,group:group)
        return complete(h.frameID)
    }
    private func repair(_ fid:UInt32,group:Int) {
        guard let m=meta[fid],let length=m.frameLen,let p=parity[fid]?[group],let have=parts[fid] else { return }
        let indexes=(group*Halo.fecGroup)..<(group*Halo.fecGroup+p.size)
        let missing=indexes.filter { have[$0]==nil }
        guard missing.count==1 else { return } // XOR cannot infer two unknown chunks.
        var bytes=[UInt8](p.data)
        for idx in indexes where idx != missing[0] {
            guard let data=have[idx] else { return }
            for (offset,byte) in data.enumerated() { bytes[offset] ^= byte }
        }
        let count=Self.fragmentLength(length,missing[0],m.count)
        parts[fid]![missing[0]]=Data(bytes.prefix(count));fragmentsRepaired+=1
    }
    private func complete(_ fid:UInt32)->Completed? {
        guard let m=meta[fid],let chunks=parts[fid],chunks.count==m.count else { return nil }
        var data=Data();data.reserveCapacity(m.frameLen ?? min(Halo.maxFrameBytes,m.count*Halo.mtuPayload))
        for i in 0..<m.count { guard let chunk=chunks[i] else { return nil };data.append(chunk) }
        guard data.count<=Halo.maxFrameBytes,m.frameLen.map({$0==data.count}) ?? true else { drop(fid,lost:true);return reject() }
        drop(fid);newestDone=fid;framesOK+=1
        for old in order {
            let age=fid &- old
            if age>lookahead && age<0x80000000 { drop(old,lost:true) }
        }
        return Completed(frameID:fid,data:data,captureNs:m.captureNs,isKey:m.key ?? false)
    }
    var stats:[String:Int] {
        let dataBytes=parts.values.reduce(0) { $0+$1.values.reduce(0) { $0+$1.count } }
        let parityBytes=parity.values.reduce(0) { $0+$1.values.reduce(0) { $0+$1.data.count } }
        return ["frames_ok":framesOK,"frames_lost":framesLost,"fragments_late":fragmentsLate,
            "fragments_repaired":fragmentsRepaired,"parity_unused":parityUnused,"packets_invalid":packetsInvalid,
            "buffered_frames":meta.count,"buffered_bytes":dataBytes+parityBytes]
    }
}
