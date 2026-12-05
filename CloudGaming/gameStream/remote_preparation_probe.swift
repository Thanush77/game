// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_REMOTE_PREPARATION_TEST || HALLOW_CLOUD_MODEL_TEST
import Foundation

private enum RemoteCheck:Error {case failed(String)}
@MainActor final class RemotePreparationFixture {
    let root:URL,image:Data,index:HallowGameIntegrity,commit:HallowCatalogCommit
    var payloadReads=0,owner:Int64=42
    var holdDownload=false
    private var downloadContinuation:CheckedContinuation<Void,Never>?
    func releaseDownload() {holdDownload=false;downloadContinuation?.resume();downloadContinuation=nil}
    init(root:URL) throws {
        self.root=root
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true)
        var bytes=Data(count:1024)
        func put(_ offset:Int,_ value:UInt64,_ width:Int) {
            for i in 0..<width {bytes[offset+i]=UInt8(truncatingIfNeeded:value >> (i*8))}
        }
        put(0,0x5a4d,2);put(60,128,4);put(128,0x4550,4)
        put(132,0x8664,2);put(134,1,2);put(148,240,2)
        put(152,0x20b,2);put(168,0x1000,4);put(208,0x2000,4);put(212,512,4)
        put(260,16,4)
        put(400,512,4);put(404,0x1000,4);put(408,512,4);put(412,512,4)
        image=bytes
        let file=HallowGameIntegrity.File(index:0,path:"GTA5.exe",size:Int64(bytes.count),sha256:HallowGameIntegrity.hash(bytes),
            parts:[.init(offset:0,size:Int64(bytes.count),sha256:HallowGameIntegrity.hash(bytes))])
        index=HallowGameIntegrity(version:1,owner:42,upload:String(repeating:"b",count:32),game:"OwnedFixture",files:[file])
        let metadata=try index.encoded()
        let inventory=HallowSavedUpload(version:1,game:"OwnedFixture",chat:42,files:[
            .init(index:0,path:file.path,size:file.size,parts:[.init(offset:0,size:file.size,message:20*1_048_576)])])
        commit=try HallowCatalogCommit(inventory:JSONEncoder().encode(inventory),owner:42,uploadID:index.upload,
            integrity:.init(message:10*1_048_576,bytes:metadata.count,sha256:HallowGameIntegrity.hash(metadata)))
        try image.write(to:root.appendingPathComponent("payload.bin"))
    }
    func request(_ value:[String:Any]) async throws -> [String:Any] {
        switch value["@type"] as? String {
        case "getMe":return ["id":owner]
        case "getMessages":
            let ids=value["message_ids"] as! [Int64]
            return ["messages":try ids.map { id -> [String:Any] in
                let metadata=id==10*1_048_576
                guard metadata || id==20*1_048_576 else {throw RemoteCheck.failed("fixture message")}
                return ["id":id,"chat_id":42,"is_outgoing":true,
                    "sender_id":["@type":"messageSenderUser","user_id":42],
                    "content":["@type":"messageDocument","caption":["text":metadata ?
                        "HALLOW-INTEGRITY v1 \(commit.id) \(commit.integrity!.sha256)":
                        "PC Games OwnedFixture GTA5.exe part 1 bytes 0-1024"],
                        "document":["file_name":metadata ? HallowGameIntegrity.filename:"part.bin",
                            "document":["id":metadata ? 90:100,"size":metadata ? try index.encoded().count:image.count]]]]
            }]
        case "downloadFile":
            payloadReads+=1
            if holdDownload {await withCheckedContinuation {downloadContinuation=$0}}
            guard (value["file_id"] as? NSNumber)?.intValue==100 else {throw RemoteCheck.failed("fixture payload")}
            return ["id":100,"size":image.count,"local":["path":root.appendingPathComponent("payload.bin").path]]
        case "getFileDownloadedPrefixSize":return ["@type":"fileDownloadedPrefixSize","size":image.count]
        default:throw RemoteCheck.failed("unexpected operation")
        }
    }
    func client()->HallowSavedCatalogClient {
        HallowSavedCatalogClient(td:{try await self.request($0)},requireCurrent:{},filesRoot:root,
            readDocument:{id,size in
                let data=try self.index.encoded()
                guard id==90,size==data.count else {throw RemoteCheck.failed("fixture index")};return data
            })
    }
}

#if HALLOW_REMOTE_PREPARATION_TEST
@main private enum RemotePreparationProbe {
    @MainActor static func main() async throws {
        let root=FileManager.default.temporaryDirectory.appendingPathComponent("hallow-remote-prep-"+UUID().uuidString)
        defer {try? FileManager.default.removeItem(at:root)}
        let fixture=try RemotePreparationFixture(root:root.appendingPathComponent("tdlib"))
        var checks=[String]()
        func check(_ value:Bool,_ label:String) throws {
            guard value else {throw RemoteCheck.failed(label)};checks.append(label)
        }
        let report=try await HallowRemoteGamePreparation.inspect(commit:fixture.commit,client:fixture.client())
        try check(report.matches(fixture.commit) && report.source.wholeFileSHA256Verified && fixture.payloadReads==1,
            "actual catalog read verifies original file before PE parsing")
        try check(report.inspection.format=="windows-pe64" && report.inspection.requirements?.status=="complete" &&
            report.inspection.requirements?.libraries.isEmpty==true,"supported PE requirements derive from verified bytes")
        let badSource=HallowVerifiedGameSource.Receipt(binding:report.source.binding,offset:0,length:1024,
            verifiedPartIndices:[0],verifiedBytes:1024,readCalls:2,wholeFileSHA256Verified:true)
        try check(!HallowRemoteGamePreparation.Report(version:1,source:badSource,inspection:report.inspection).matches(fixture.commit),
            "cached report enforces exact bounded verification accounting")
        let cache=HallowRemoteGamePreparationCache(root:root.appendingPathComponent("reports"))
        try cache.save(report,commit:fixture.commit)
        try check(try cache.load(fixture.commit)==report,"exact source bound small report persists and reloads")
        let cachedFiles=try FileManager.default.contentsOfDirectory(at:root.appendingPathComponent("reports"),includingPropertiesForKeys:nil)
        try check(cachedFiles.count==1 && (try Data(contentsOf:cachedFiles[0])).count<8192,
            "cache retains only bounded metadata not original executable")
        let alias=root.appendingPathComponent("alias")
        try FileManager.default.createSymbolicLink(at:alias,withDestinationURL:root.appendingPathComponent("reports"))
        do {_=try HallowRemoteGamePreparationCache(root:alias).load(fixture.commit);throw RemoteCheck.failed("symlink accepted")}
        catch HallowGamePreparationError.invalid {checks.append("cache directory symlink is rejected")}
        let other=try HallowCatalogCommit(inventory:fixture.commit.inventory.canonical,owner:42,uploadID:String(repeating:"c",count:32),
            integrity:fixture.commit.integrity)
        try check(!report.matches(other),"same file under another upload cannot reuse report")
        let file=fixture.index.files[0]
        let duplicate=HallowGameIntegrity.File(index:1,path:"other/GTA5.exe",size:file.size,sha256:file.sha256,parts:file.parts)
        do {_=try HallowRemoteGamePreparation.candidate([file,duplicate]);throw RemoteCheck.failed("ambiguous accepted")}
        catch HallowRemoteGamePreparation.Failure.ambiguousExecutable {checks.append("ambiguous main executable is explicit")}
        let launcher=HallowGameIntegrity.File(index:1,path:"GTAVLauncher.exe",size:file.size,sha256:file.sha256,parts:file.parts)
        try check(try HallowRemoteGamePreparation.candidate([launcher,file]).index==file.index,
            "known main basename selects inspection not a launcher or support permit")
        do {_=try HallowRemoteGamePreparation.candidate([]);throw RemoteCheck.failed("missing accepted")}
        catch HallowRemoteGamePreparation.Failure.noExecutable {checks.append("missing executable is explicit")}
        let store=HallowGamePreparationStore(root:root.appendingPathComponent("local-intake"))
        try check(!store.readiness(fixture.commit).canPlay,"verified original and import report never enable Play")
        let quotaRoot=root.appendingPathComponent("quota"),quota=HallowRemoteGamePreparationCache(root:root.appendingPathComponent("quota"))
        for number in 1...10 {
            let upload=String(format:"%032x",number)
            let index=HallowGameIntegrity(version:1,owner:42,upload:upload,game:fixture.index.game,files:fixture.index.files)
            let data=try index.encoded()
            let commit=try HallowCatalogCommit(inventory:fixture.commit.inventory.canonical,owner:42,uploadID:upload,
                integrity:.init(message:10*1_048_576,bytes:data.count,sha256:HallowGameIntegrity.hash(data)))
            let a=report.source.binding
            let binding=HallowVerifiedGameSource.Binding(version:1,owner:42,upload:upload,game:a.game,
                catalogSHA256:commit.digest,indexSHA256:commit.integrity!.sha256,fileIndex:a.fileIndex,
                path:a.path,fileSize:a.fileSize,fileSHA256:a.fileSHA256)
            let receipt=HallowVerifiedGameSource.Receipt(binding:binding,offset:0,length:1024,
                verifiedPartIndices:[0],verifiedBytes:1024,readCalls:1,wholeFileSHA256Verified:true)
            let version=HallowRemoteGamePreparation.Report(version:1,source:receipt,inspection:report.inspection)
            try quota.save(version,commit:commit)
        }
        var retained=try FileManager.default.contentsOfDirectory(at:quotaRoot,includingPropertiesForKeys:nil)
        try check(retained.count==8,"persistent metadata cache evicts recognized old records at eight entries")
        let unrelated=quotaRoot.appendingPathComponent("keep.txt")
        try Data("keep this file".utf8).write(to:unrelated)
        try quota.save(report,commit:fixture.commit)
        retained=try FileManager.default.contentsOfDirectory(at:quotaRoot,includingPropertiesForKeys:nil)
        let total=try retained.reduce(0) {try $0+Data(contentsOf:$1).count}
        try check(retained.count<=8 && total<=HallowRemoteGamePreparationCache.maximumTotalBytes &&
            (try Data(contentsOf:unrelated))==Data("keep this file".utf8),"quota preserves unrecognized files and bounds retained metadata")
        try Data("bad report".utf8).write(to:cachedFiles[0])
        do {_=try cache.load(fixture.commit);throw RemoteCheck.failed("corrupt metadata accepted")}
        catch is DecodingError {checks.append("corrupt local metadata is rejected")}
        let value:[String:Any]=["checks":checks,"liveTelegram":false,"phoneUsed":false,"gameExecuted":false,
            "fixtureOnly":true,"gameplayQualified":false,"phone10PercentQualified":false]
        print(String(data:try JSONSerialization.data(withJSONObject:value,options:[.sortedKeys]),encoding:.utf8)!)
    }
}
#endif
#endif
