import Foundation

/// One newest complete compressed frame waiting for the main thread. Replacing
/// a compressed frame loses a reference, so the decoder must seek a keyframe.
final class HaloFrameMailbox {
    struct Delivery {
        let frame:HaloReassembler.Completed,stats:[String:Int],rtt:Double?,discontinuity:Bool,dropped:Int
    }
    private let lock=NSLock()
    private var pending:(HaloReassembler.Completed,[String:Int])?
    private var scheduled=false,enabled=true,discontinuity=false
    private var rtt:Double?,dropped=0
    private let sink:(Delivery)->Void
    init(sink:@escaping (Delivery)->Void) { self.sink=sink }
    func setRTT(_ value:Double) { guard value.isFinite,(0...60_000).contains(value) else { return };lock.lock();rtt=value;lock.unlock() }
    @discardableResult func offer(_ frame:HaloReassembler.Completed,stats:[String:Int])->Bool {
        lock.lock()
        guard enabled else { lock.unlock();return false }
        let replaced=pending != nil
        if replaced { discontinuity=true;dropped+=1 }
        pending=(frame,stats)
        let enqueue = !scheduled
        scheduled=true;lock.unlock()
        if enqueue { DispatchQueue.main.async { self.drain() } }
        return replaced
    }
    private func drain() {
        lock.lock();let entry=pending;pending=nil;scheduled=false
        let ready=enabled,changed=discontinuity,currentRTT=rtt,count=dropped
        discontinuity=false;lock.unlock()
        guard ready,let entry else { return }
        sink(Delivery(frame:entry.0,stats:entry.1,rtt:currentRTT,discontinuity:changed,dropped:count))
    }
    func stop() { lock.lock();enabled=false;pending=nil;lock.unlock() }
    var bufferedFrames:Int { lock.lock();defer { lock.unlock() };return pending==nil ? 0:1 }
}
