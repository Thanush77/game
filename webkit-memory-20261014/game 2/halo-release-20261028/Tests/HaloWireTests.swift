import Foundation
import XCTest
@testable import HaloWire

final class HaloWireTests:XCTestCase {
    private func be<T:FixedWidthInteger>(_ value:T)->Data { withUnsafeBytes(of:value.bigEndian) { Data($0) } }
    private func data(_ fid:UInt32=9,_ bytes:Data,_ capture:UInt64=77,_ key:Bool=false)->[Data] {
        let count=max(1,(bytes.count+Halo.mtuPayload-1)/Halo.mtuPayload)
        return (0..<count).map { idx in
            var p=Data([Halo.magic,Halo.tVideo,(idx==count-1 ? Halo.fLast:0)|(key ? Halo.fKey:0),0])
            p.append(be(fid));p.append(be(UInt16(idx)));p.append(be(UInt16(count)));p.append(be(capture))
            p.append(bytes.dropFirst(idx*Halo.mtuPayload).prefix(Halo.mtuPayload));return p
        }
    }
    private func parity(_ fid:UInt32=9,_ bytes:Data,_ capture:UInt64=77)->[Data] {
        let packets=data(fid,bytes,capture),count=packets.count
        return stride(from:0,to:count,by:Halo.fecGroup).map { start in
            let size=min(Halo.fecGroup,count-start)
            var p=Data([Halo.magic,Halo.tFEC,0,0]);p.append(be(fid));p.append(be(UInt16(start/Halo.fecGroup)))
            p.append(be(UInt16(size)));p.append(be(capture));p.append(be(UInt32(bytes.count)))
            var xor=[UInt8](repeating:0,count:Halo.mtuPayload)
            for packet in packets[start..<(start+size)] {
                for (offset,value) in packet.dropFirst(Halo.videoHeaderSize).enumerated() { xor[offset] ^= value }
            }
            p.append(contentsOf:xor);return p
        }
    }
    private func payload(_ count:Int)->Data { Data((0..<count).map { UInt8(($0*31)%256) }) }
    private func hex(_ value:String)->Data {
        var result=Data();var index=value.startIndex
        while index<value.endIndex { let end=value.index(index,offsetBy:2);result.append(UInt8(value[index..<end],radix:16)!);index=end }
        return result
    }
    func testSuppliedVideoAndInputVectors() throws {
        let raw=try Data(contentsOf:Bundle.module.url(forResource:"protocol_vectors",withExtension:"json")!)
        let vectors=try JSONSerialization.jsonObject(with:raw) as! [String:Any]
        for v in vectors["video"] as! [[String:Any]] {
            let header=try XCTUnwrap(VideoHeader(hex(v["first_packet_hex"] as! String)))
            XCTAssertEqual(header.frameID,(v["frame_id"] as! NSNumber).uint32Value)
            XCTAssertEqual(header.captureNs,(v["capture_ns"] as! NSNumber).uint64Value)
            XCTAssertEqual(Int(header.fragCount),v["frag_count"] as! Int)
        }
        for v in vectors["input"] as! [[String:Any]] {
            let f=v["fields"] as! [NSNumber]
            var input=InputState();input.buttons=f[2].uint32Value;input.lx=f[3].int16Value;input.ly=f[4].int16Value;input.rx=f[5].int16Value;input.ry=f[6].int16Value
            XCTAssertEqual(input.encode(seq:f[0].uint32Value,clientNs:f[1].uint64Value),hex(v["hex"] as! String))
        }
    }
    func testParityGoldenVectors() throws {
        let vectors=try JSONSerialization.jsonObject(with:Data(contentsOf:Bundle.module.url(forResource:"protocol_vectors",withExtension:"json")!)) as! [String:Any]
        for v in vectors["fec"] as! [[String:Any]] {
            let packets=parity(9,payload(v["frame_len"] as! Int))
            XCTAssertEqual(packets.count,v["parity_count"] as! Int)
            XCTAssertEqual(packets[0].prefix(Halo.fecHeaderSize),hex(v["first_parity_hex"] as! String))
            XCTAssertEqual(packets[0],hex(v["first_packet_hex"] as! String))
        }
    }
    func testOneLossPerGroupAndShortTail() {
        let bytes=payload(Halo.mtuPayload*10+55),packets=data(9,payload(Halo.mtuPayload*10+55)),r=HaloReassembler()
        var completed:HaloReassembler.Completed?
        for (i,p) in packets.enumerated() where ![0,10].contains(i) { completed=r.add(p) ?? completed }
        for p in parity(9,bytes) { completed=r.add(p) ?? completed }
        XCTAssertEqual(completed?.data,bytes);XCTAssertEqual(r.fragmentsRepaired,2)
    }
    func testEarlyParityRetriedWhenDataArrives() {
        let bytes=payload(Halo.mtuPayload*5+7),r=HaloReassembler();var out:HaloReassembler.Completed?
        for p in parity(9,bytes) { out=r.add(p) ?? out }
        for (i,p) in data(9,bytes).enumerated() where i != 2 { out=r.add(p) ?? out }
        XCTAssertEqual(out?.data,bytes);XCTAssertEqual(r.fragmentsRepaired,1)
    }
    func testTwoLossesInOneGroupAreNotGuessed() {
        let bytes=payload(Halo.mtuPayload*6),r=HaloReassembler();var completed:HaloReassembler.Completed?
        for (i,p) in data(9,bytes).enumerated() where ![1,3].contains(i) { completed=r.add(p) ?? completed }
        for p in parity(9,bytes) { completed=r.add(p) ?? completed }
        XCTAssertNil(completed);XCTAssertEqual(r.fragmentsRepaired,0)
    }
    func testUnusedParityAndDuplicates() {
        let bytes=payload(24500),r=HaloReassembler()
        for p in data(9,bytes) { _=r.add(p) }
        for p in parity(9,bytes) { XCTAssertNil(r.add(p)) }
        XCTAssertEqual(r.parityUnused,3);XCTAssertEqual(r.fragmentsLate,0);XCTAssertEqual(r.framesOK,1)
        XCTAssertNil(r.add(data(9,bytes)[0]));XCTAssertEqual(r.fragmentsLate,1)
    }
    func testZeroAndSingleFragmentParity() {
        for size in [0,1,500,1180] {
            let bytes=payload(size),r=HaloReassembler()
            XCTAssertEqual(r.add(parity(9,bytes)[0])?.data,bytes)
            XCTAssertEqual(r.fragmentsRepaired,1)
        }
    }
    func testIncompleteFrameEvictionAndBound() {
        let r=HaloReassembler()
        for fid in UInt32(0)..<100 {
            XCTAssertNil(r.add(data(fid,payload(2360))[0]))
            XCTAssertLessThanOrEqual(r.stats["buffered_frames"]!,Halo.maxPendingFrames)
        }
        XCTAssertEqual(r.framesLost,92)
        _=r.add(data(110,payload(20))[0]);XCTAssertEqual(r.stats["buffered_frames"],0)
    }
    func testUInt32RolloverDoesNotStopStreaming() {
        let r=HaloReassembler(),bytes=payload(50)
        for id:UInt32 in [UInt32.max-1,UInt32.max,0,1] { XCTAssertEqual(r.add(data(id,bytes)[0])?.data,bytes) }
        XCTAssertNil(r.add(data(UInt32.max,bytes)[0]));XCTAssertEqual(r.framesOK,4)
    }
    func testMalformedAndConflictingMetadataAreRejected() {
        let bytes=payload(2361),good=data(9,bytes),r=HaloReassembler()
        XCTAssertNil(r.add(good[0]))
        var wrong=good[1];wrong[19] ^= 1;XCTAssertNil(r.add(wrong))
        var duplicate=good[0];duplicate[20] ^= 1;XCTAssertNil(r.add(duplicate))
        var badParity=parity(9,bytes)[0];badParity[11]=0;XCTAssertNil(r.add(badParity))
        XCTAssertEqual(r.packetsInvalid,3)
        _=r.add(good[1]);XCTAssertEqual(r.add(good[2])?.data,bytes)
        for p in [Data(),Data([0xA1,3,0]),Data(repeating:0,count:1205)] { XCTAssertNil(r.add(p)) }
    }
    func testDataSlicesWithNonzeroStartIndex() {
        let bytes=payload(1300),r=HaloReassembler();var out:HaloReassembler.Completed?
        for p in data(9,bytes) { var padded=Data([0,0]);padded.append(p);out=r.add(padded.dropFirst(2)) ?? out }
        XCTAssertEqual(out?.data,bytes)
    }
    func testActualDatagramBounds() {
        let bytes=payload(24500)
        XCTAssertEqual(data(9,bytes).map(\.count).max(),1200)
        XCTAssertEqual(parity(9,bytes).map(\.count).max(),1204)
    }
    func testConnectionRoutesParityWithoutStartingSockets() {
        let connection=HaloConnection(host:"127.0.0.1",port:9001)
        var routed=0;connection.onVideo={ _ in routed+=1 }
        connection.handle(parity(9,payload(500))[0]);XCTAssertEqual(routed,1);connection.stop()
    }
    func testMailboxCoalescesToNewestAndReportsReferenceLoss() {
        let done=expectation(description:"main-thread newest frame")
        let box=HaloFrameMailbox { value in
            XCTAssertTrue(Thread.isMainThread);XCTAssertEqual(value.frame.frameID,3)
            XCTAssertTrue(value.discontinuity);XCTAssertEqual(value.dropped,2);done.fulfill()
        }
        for id:UInt32 in 1...3 { box.offer(.init(frameID:id,data:Data([UInt8(id)]),captureNs:77,isKey:false),stats:[:]) }
        XCTAssertEqual(box.bufferedFrames,1);wait(for:[done],timeout:2);XCTAssertEqual(box.bufferedFrames,0)
    }
    func testStoppedMailboxDoesNotDeliverQueuedFrame() {
        let none=expectation(description:"cancelled delivery");none.isInverted=true
        let box=HaloFrameMailbox { _ in none.fulfill() }
        box.offer(.init(frameID:1,data:Data([1]),captureNs:77,isKey:false),stats:[:]);box.stop()
        XCTAssertEqual(box.bufferedFrames,0);wait(for:[none],timeout:0.03)
    }
    func testAnnexBSplitsThreeAndFourByteStartCodes() {
        let bytes=Data([0,0,0,1,0x67,1,2,0,0,1,0x68,3,0,0,0,1,0x65,9,9])
        XCTAssertEqual(HaloVideoDecoder.splitAnnexB(bytes),[Data([0x67,1,2]),Data([0x68,3]),Data([0x65,9,9])])
        XCTAssertEqual(HaloVideoDecoder.splitAnnexB(Data()),[])
    }
}
