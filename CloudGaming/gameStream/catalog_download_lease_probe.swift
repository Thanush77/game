// Owned local TDLib replies only; exercises the production catalog clients.
// Compile with HallowSavedCatalog.swift and HallowVerifiedGameSource.swift,
// defining HALLOW_CATALOG_LEASE_TEST for read-only queue observations.
import Foundation

private enum LeaseCheck:Error { case failed(String),consume }

@MainActor private final class LeaseGate {
    private var entered=false
    private var arrival:CheckedContinuation<Void,Never>?
    private var completion:CheckedContinuation<Void,Never>?
    func block() async {
        precondition(!entered)
        entered=true;arrival?.resume();arrival=nil
        // Intentionally ignores task cancellation until the fixture replies.
        await withCheckedContinuation {completion=$0}
    }
    func waitUntilEntered() async {
        if entered {return}
        await withCheckedContinuation {arrival=$0}
    }
    func finish() {completion?.resume();completion=nil}
}

@MainActor private final class LeaseEpoch {
    var current=true
    func check() throws {if !current {throw HallowSavedCatalogError.wrongAccount}}
}

@MainActor private final class LeaseTelegram {
    let root:URL,content:Data,integrity:HallowGameIntegrity,commit:HallowCatalogCommit
    let metadataCopy:HallowCatalogCommit
    private let payloads:[Int64:Data]
    var gate:LeaseGate?,gateFile:Int64=77,gateMethod="downloadFile"
    var prefixAvailable=true,payloadIDOverride:Int64?,metadataIDOverride:Int64?
    private(set) var downloads=[Int64]()
    private(set) var requestCount=0
    private(set) var prefixQueries=0
    init(root:URL) throws {
        self.root=root
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:false)
        content=Data((0..<20).map(UInt8.init))
        let parts=[content.subdata(in:0..<10),content.subdata(in:10..<20)]
        let plan=HallowGameIntegrity(version:1,owner:42,upload:String(repeating:"a",count:32),game:"Owned",
            files:[.init(index:7,path:"game.bin",size:20,sha256:HallowGameIntegrity.hash(content),parts:[
                .init(offset:0,size:10,sha256:HallowGameIntegrity.hash(parts[0])),
                .init(offset:10,size:10,sha256:HallowGameIntegrity.hash(parts[1]))])])
        integrity=plan
        let encoded=try plan.encoded()
        let inventory=HallowSavedUpload(version:1,game:"Owned",chat:42,files:[
            .init(index:7,path:"game.bin",size:20,parts:[
                .init(offset:0,size:10,message:1_048_576),.init(offset:10,size:10,message:2_097_152)])])
        commit=try HallowCatalogCommit(inventory:JSONEncoder().encode(inventory),owner:42,uploadID:plan.upload,
            integrity:.init(message:10*1_048_576,bytes:encoded.count,sha256:HallowGameIntegrity.hash(encoded)))
        // A second upload can legitimately reference the same TDLib document.
        // Its payload is byte-identical to the first upload's integrity file.
        let copied=HallowSavedUpload(version:1,game:"MetadataCopy",chat:42,files:[
            .init(index:9,path:"index.json",size:Int64(encoded.count),parts:[
                .init(offset:0,size:Int64(encoded.count),message:3_145_728)])])
        metadataCopy=try HallowCatalogCommit(inventory:JSONEncoder().encode(copied),owner:42)
        payloads=[77:parts[0],78:parts[1],90:encoded]
        for (id,data) in payloads {try data.write(to:root.appendingPathComponent(String(id)))}
    }
    func client(epoch:LeaseEpoch?=nil,wait:Duration = .seconds(60)) -> HallowSavedCatalogClient {
        HallowSavedCatalogClient(td:{try await self.request($0)},requireCurrent:{try epoch?.check()},
            filesRoot:root,downloadWait:wait)
    }
    func hold(file:Int64=77,method:String="downloadFile") -> LeaseGate {
        let next=LeaseGate();gate=next;gateFile=file;gateMethod=method;return next
    }
    func unhold(_ held:LeaseGate) {gate=nil;held.finish()}
    private func message(_ id:Int64) throws -> [String:Any] {
        let file:Int64,size:Int64,caption:String,name:String
        if id==10*1_048_576 {
            file=metadataIDOverride ?? 90;size=Int64(payloads[90]!.count)
            caption="HALLOW-INTEGRITY v1 \(commit.id) \(commit.integrity!.sha256)";name=HallowGameIntegrity.filename
        } else if id==3_145_728 {
            file=90;size=Int64(payloads[90]!.count)
            caption="PC Games MetadataCopy index.json part 1 bytes 0-\(size)";name="part.bin"
        } else {
            guard id==1_048_576 || id==2_097_152 else {throw LeaseCheck.failed("unknown fixture message")}
            let index=id/1_048_576-1
            file=index==0 ? payloadIDOverride ?? 77:78;size=10
            caption="PC Games Owned game.bin part \(index+1) bytes \(index*10)-\(index*10+10)";name="part.bin"
        }
        return ["id":id,"chat_id":Int64(42),"is_outgoing":true,
            "sender_id":["@type":"messageSenderUser","user_id":Int64(42)],
            "content":["@type":"messageDocument","caption":["text":caption],
                "document":["file_name":name,"document":["id":file,"size":size]]]]
    }
    func request(_ value:[String:Any]) async throws -> [String:Any] {
        requestCount+=1
        switch value["@type"] as? String {
        case "getMe":return ["id":Int64(42)]
        case "getMessages":
            guard let ids=value["message_ids"] as? [Int64] else {throw LeaseCheck.failed("message IDs")}
            return ["messages":try ids.map(message)]
        case "downloadFile":
            guard let id=(value["file_id"] as? NSNumber)?.int64Value,let bytes=payloads[id],
                  let offset=(value["offset"] as? NSNumber)?.int64Value,
                  let limit=(value["limit"] as? NSNumber)?.int64Value,
                  offset>=0,offset<=Int64(bytes.count),limit>=0,
                  limit==0 || limit<=Int64(bytes.count)-offset,
                  value["synchronous"] as? Bool==true else {throw LeaseCheck.failed("download bounds")}
            downloads.append(id)
            if let gate,gateFile==id,gateMethod=="downloadFile" {await gate.block()}
            return ["id":id,"size":bytes.count,"local":["path":root.appendingPathComponent(String(id)).path,
                "is_downloading_completed":true]]
        case "getFileDownloadedPrefixSize":
            guard let id=(value["file_id"] as? NSNumber)?.int64Value,let bytes=payloads[id],
                  let offset=(value["offset"] as? NSNumber)?.int64Value else {throw LeaseCheck.failed("prefix bounds")}
            prefixQueries+=1
            if let gate,gateFile==id,gateMethod=="getFileDownloadedPrefixSize" {await gate.block()}
            return ["@type":"fileDownloadedPrefixSize","size":prefixAvailable ? Int64(bytes.count)-offset:0]
        default:throw LeaseCheck.failed("unexpected TDLib call")
        }
    }
}

@main private enum CatalogDownloadLeaseProbe {
    @MainActor static func main() async throws {
        let watchdog=Task {
            do {try await Task.sleep(nanoseconds:10_000_000_000)} catch {return}
            fatalError("owned lease fixture deadline")
        }
        defer {watchdog.cancel()}
        let root=FileManager.default.temporaryDirectory.appendingPathComponent("hallow-download-lease-"+UUID().uuidString)
        defer {try? FileManager.default.removeItem(at:root)}
        let td=try LeaseTelegram(root:root),first=td.client(),peer=td.client()
        var checks=[String]()
        func check(_ value:Bool,_ label:String) throws {
            guard value else {throw LeaseCheck.failed(label)};checks.append(label)
        }
        func waitQueue(_ count:Int) async throws {
            let clock=ContinuousClock(),deadline=clock.now.advanced(by:.seconds(2))
            while HallowCatalogDownloadLeaseTestState.queuedCount != count {
                guard clock.now<deadline else {throw LeaseCheck.failed("queue observation deadline")}
                try await clock.sleep(until:clock.now.advanced(by:.milliseconds(1)))
            }
        }
        func queued<T:Sendable>(_ label:String,count:Int=1,_ work:@escaping @MainActor () async throws -> T) async throws -> Task<T,Error> {
            let before=td.downloads.count
            let pending=Task {try await work()}
            try await waitQueue(count)
            try check(td.downloads.count==before,label+" waits before changing download offset")
            return pending
        }
        let a=try await HallowVerifiedGameSource.open(commit:td.commit,client:first)
        let b=try await HallowVerifiedGameSource.open(commit:td.commit,client:peer)
        let hash=td.integrity.files[0].sha256
        var held=td.hold()
        let start=td.downloads.count
        let verified=Task {try await a.verifiedRange(file:7,expectedFileSHA256:hash,offset:1,length:3)}
        await held.waitUntilEntered()
        let second=try await queued("second verified source sharing TDLib") {
            try await b.verifiedRange(file:7,expectedFileSHA256:hash,offset:2,length:3)
        }
        let other=td.client()
        let different=try await queued("distinct file ID with possible merged-node alias",count:2) {
            try await other.runtimeRange(td.commit,file:7,offset:10,length:3)
        }
        let discardedClient=td.client()
        let discarded=try await queued("third queued owner",count:3) {
            try await discardedClient.runtimeRange(td.commit,file:7,offset:3,length:2)
        }
        discarded.cancel()
        do {_=try await discarded.value;throw LeaseCheck.failed("cancelled queued request published")}
        catch is CancellationError {checks.append("queued cancellation removes only its ticket")}
        try await waitQueue(2)
        try check(HallowCatalogDownloadLeaseTestState.activeFile==77 && td.downloads.count==start+1,
            "cancelled waiter retains active owner and other FIFO tickets")
        td.unhold(held)
        let actual=try await verified.value,recovered=try await second.value,separate=try await different.value
        try check(actual.bytes==Data([1,2,3]) && actual.receipt.verifiedBytes==10,
            "first owner returns exact checksum-verified bytes")
        try check(recovered.bytes==Data([2,3,4]) && separate==Data([10,11,12]),
            "same-ID and distinct-ID queued reads both succeed")
        try check(Array(td.downloads.dropFirst(start))==[77,77,78],"download admission follows FIFO order across file IDs")

        held=td.hold(method:"getFileDownloadedPrefixSize")
        let prefixRead=Task {try await first.runtimeRange(td.commit,file:7,offset:0,length:2)}
        await held.waitUntilEntered()
        let prefixPeer=try await queued("owner retains prefix validation and local-copy scope") {
            try await peer.runtimeRange(td.commit,file:7,offset:2,length:2)
        }
        td.unhold(held)
        let prefixBytes=try await prefixRead.value,prefixOther=try await prefixPeer.value
        try check(prefixBytes==Data([0,1]) && prefixOther==Data([2,3]),"prefix and waiting read publish exact complete bytes")

        held=td.hold(file:90)
        let metadata=Task {try await first.loadIntegrity(td.commit)}
        await held.waitUntilEntered()
        let metadataPeer=try await queued("metadata download owns the shared range lane") {
            try await peer.runtimeRange(td.metadataCopy,file:9,offset:0,length:4)
        }
        td.unhold(held)
        let plan=try await metadata.value,metadataBytes=try await metadataPeer.value
        try check(plan==td.integrity && metadataBytes==Data((try td.integrity.encoded()).prefix(4)),
            "metadata owner then runtime alias return original bytes")
        held=td.hold(file:90,method:"getFileDownloadedPrefixSize")
        let alias=Task {try await first.runtimeRange(td.metadataCopy,file:9,offset:0,length:4)}
        await held.waitUntilEntered()
        let aliasPeer=try await queued("runtime range owns the shared metadata lane") {try await peer.loadIntegrity(td.commit)}
        td.unhold(held)
        let aliasBytes=try await alias.value,aliasPlan=try await aliasPeer.value
        try check(aliasBytes==metadataBytes && aliasPlan==td.integrity,"range then metadata waiter both finish")

        held=td.hold();var streamed=Data()
        let stream=Task {try await first.streamRuntimeFile(td.commit,file:7,maximumBytes:20) {streamed.append($0)}}
        await held.waitUntilEntered()
        let streamPeer=try await queued("whole-document stream owns the shared range lane") {
            try await peer.runtimeRange(td.commit,file:7,offset:1,length:3)
        }
        td.unhold(held);try await stream.value
        let streamBytes=try await streamPeer.value
        try check(streamed==td.content && streamBytes==Data([1,2,3]),
            "stream releases completed parts without recursively claiming its wrapper")

        held=td.hold()
        let cancelled=Task {try await first.runtimeRange(td.commit,file:7,offset:1,length:3)}
        await held.waitUntilEntered()
        let afterCancel=try await queued("waiter behind cancelled active request") {
            try await peer.runtimeRange(td.commit,file:7,offset:2,length:2)
        }
        let beforeCancel=td.downloads.count
        cancelled.cancel()
        try await Task.sleep(for:.milliseconds(2))
        try check(HallowCatalogDownloadLeaseTestState.activeFile==77 && td.downloads.count==beforeCancel,
            "active cancellation does not release TDLib before the request unwinds")
        td.unhold(held)
        do {_=try await cancelled.value;throw LeaseCheck.failed("cancelled active result published")}
        catch is CancellationError {checks.append("cancelled active owner publishes no bytes")}
        let cancelBytes=try await afterCancel.value
        try check(cancelBytes==Data([2,3]),"queued owner succeeds after active cancellation unwinds")

        let queuedEpoch=LeaseEpoch(),queuedOldAccount=td.client(epoch:queuedEpoch)
        held=td.hold()
        let epochBlocker=Task {try await first.runtimeRange(td.commit,file:7,offset:0,length:2)}
        await held.waitUntilEntered()
        let staleQueued=try await queued("old-account queued request") {
            try await queuedOldAccount.runtimeRange(td.commit,file:7,offset:1,length:2)
        }
        queuedEpoch.current=false
        do {_=try await staleQueued.value;throw LeaseCheck.failed("stale queued account admitted")}
        catch HallowSavedCatalogError.wrongAccount {checks.append("current-account check removes stale queued ticket")}
        try await waitQueue(0)
        try check(HallowCatalogDownloadLeaseTestState.activeFile==77,"stale queued cleanup preserves active owner")
        td.unhold(held);_=try await epochBlocker.value

        let epoch=LeaseEpoch(),oldAccount=td.client(epoch:epoch)
        held=td.hold()
        let stale=Task {try await oldAccount.runtimeRange(td.commit,file:7,offset:1,length:3)}
        await held.waitUntilEntered()
        let afterEpoch=try await queued("new owner behind stale active account") {
            try await peer.runtimeRange(td.commit,file:7,offset:3,length:2)
        }
        epoch.current=false;td.unhold(held)
        do {_=try await stale.value;throw LeaseCheck.failed("stale active account result published")}
        catch HallowSavedCatalogError.wrongAccount {checks.append("stale active owner publishes no bytes")}
        let epochBytes=try await afterEpoch.value
        try check(epochBytes==Data([3,4]),"old-account unwind releases only its operation")

        held=td.hold()
        let deadlineBlocker=Task {try await first.runtimeRange(td.commit,file:7,offset:0,length:2)}
        await held.waitUntilEntered()
        let timed=td.client(wait:.milliseconds(5)),beforeTimeout=td.downloads.count
        do {_=try await timed.runtimeRange(td.commit,file:7,offset:1,length:2);throw LeaseCheck.failed("download wait deadline ignored")}
        catch HallowSavedCatalogError.unavailable {checks.append("monotonic queue deadline rejects late admission")}
        try check(HallowCatalogDownloadLeaseTestState.queuedCount==0 &&
            HallowCatalogDownloadLeaseTestState.activeFile==77 && td.downloads.count==beforeTimeout,
            "deadline cleanup neither downloads nor releases the active owner")
        td.unhold(held);_=try await deadlineBlocker.value

        held=td.hold()
        let capacityBlocker=Task {try await first.runtimeRange(td.commit,file:7,offset:0,length:2)}
        await held.waitUntilEntered()
        var pending=[Task<Data,Error>]()
        for index in 0..<16 {
            let client=td.client()
            pending.append(Task {try await client.runtimeRange(td.commit,file:7,offset:1,length:2)})
            try await waitQueue(index+1)
        }
        let overflow=td.client(),beforeCapacity=td.downloads.count
        do {_=try await overflow.runtimeRange(td.commit,file:7,offset:2,length:2);throw LeaseCheck.failed("unbounded download queue")}
        catch HallowSavedCatalogError.conflict {checks.append("seventeenth waiting operation is rejected")}
        try check(td.downloads.count==beforeCapacity && HallowCatalogDownloadLeaseTestState.queuedCount==16,
            "queue limit preserves every owned ticket without starting payload reads")
        for task in pending {task.cancel()}
        for task in pending {
            do {_=try await task.value;throw LeaseCheck.failed("cancelled capacity waiter published")}
            catch is CancellationError {}
        }
        try await waitQueue(0)
        try check(HallowCatalogDownloadLeaseTestState.activeFile==77,"all cancelled waiters leave active owner intact")
        td.unhold(held);_=try await capacityBlocker.value

        for duration in [Duration.zero,Duration.seconds(-1),Duration.seconds(61)] {
            let invalid=td.client(wait:duration),before=td.requestCount
            do {_=try await invalid.runtimeRange(td.commit,file:7,offset:0,length:1);throw LeaseCheck.failed("invalid wait policy")}
            catch HallowSavedCatalogError.invalid {}
            try check(td.requestCount==before,"invalid wait duration rejects before first network request")
        }
        td.prefixAvailable=false
        do {_=try await first.runtimeRange(td.commit,file:7,offset:0,length:2);throw LeaseCheck.failed("unavailable prefix accepted")}
        catch HallowSavedCatalogError.incomplete {checks.append("prefix failure rejects output")}
        td.prefixAvailable=true
        let afterFailure=try await peer.runtimeRange(td.commit,file:7,offset:0,length:2)
        try check(afterFailure==Data([0,1]),"prefix failure releases lease")
        do {
            try await first.streamRuntimeFile(td.commit,file:7,maximumBytes:20) {_ in throw LeaseCheck.consume}
            throw LeaseCheck.failed("stream consumer failure ignored")
        } catch LeaseCheck.consume {checks.append("stream consumer failure retained")}
        let afterConsumer=try await peer.runtimeRange(td.commit,file:7,offset:0,length:2)
        try check(afterConsumer==Data([0,1]),"stream consumer failure releases lease")
        for badID in [Int64(0),Int64(Int32.max)+1] {
            let count=td.downloads.count
            td.payloadIDOverride=badID;td.metadataIDOverride=badID
            do {_=try await first.runtimeRange(td.commit,file:7,offset:0,length:1);throw LeaseCheck.failed("invalid range file ID")}
            catch HallowSavedCatalogError.incomplete {}
            do {try await first.streamRuntimeFile(td.commit,file:7,maximumBytes:20) {_ in};throw LeaseCheck.failed("invalid stream file ID")}
            catch HallowSavedCatalogError.incomplete {}
            do {_=try await first.loadIntegrity(td.commit);throw LeaseCheck.failed("invalid metadata file ID")}
            catch HallowSavedCatalogError.incomplete {}
            try check(td.downloads.count==count,"invalid file ID rejected by all three entry paths")
        }
        td.payloadIDOverride=nil;td.metadataIDOverride=nil
        let final=try await peer.runtimeRange(td.commit,file:7,offset:0,length:2)
        try check(final==Data([0,1]) && HallowCatalogDownloadLeaseTestState.queuedCount==0 &&
            HallowCatalogDownloadLeaseTestState.activeFile==nil,"all failed admissions leave shared ownership usable")
        let result:[String:Any]=["checks":checks,"checkCount":checks.count,"crossClientSharedDownloadOwnership":true,
            "differentFileIDsSerialized":true,"FIFO":true,"maximumQueuedOperations":16,
            "allThreeDownloadEntryPaths":true,"matchingOwnerCleanup":true,"verifiedSourceIntegration":true,
            "monotonicBoundedWaiting":true,"networkTransferCancellationClaimed":false,
            "liveTelegram":false,"phoneUsed":false,"gameExecuted":false]
        print(String(data:try JSONSerialization.data(withJSONObject:result,options:[.sortedKeys]),encoding:.utf8)!)
    }
}
