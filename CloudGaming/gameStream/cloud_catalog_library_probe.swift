// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_CLOUD_MODEL_TEST
import Foundation
private enum CatalogModelFailure:Error {case check}
private actor CatalogModelTelegram:HaloCloudTelegramRequesting {
    var owner:Int64=42,publishes=0,links=0,flipAtRead=false
    let commit:HallowCatalogCommit
    var stored=false,knownOwner:Int64?
    var localCatalog:URL?
    var readDelay:UInt64=0,readStarted=false
    init(_ commit:HallowCatalogCommit,stored:Bool) {self.commit=commit;self.stored=stored}
    func switchTo(_ owner:Int64) {self.owner=owner}
    func configureFlip() {flipAtRead=true}
    func useLocalCatalog(_ url:URL) {localCatalog=url}
    func delayReads() {readDelay=80_000_000;readStarted=false}
    func bytes(_ file:Int64,_ size:Int) async throws -> Data {
        guard file==500,size==commit.data.count else {throw CatalogModelFailure.check}
        if readDelay>0 {readStarted=true;try await Task.sleep(nanoseconds:readDelay)}
        if flipAtRead {owner=99};return commit.data
    }
    func send(_ request:[String:Any]) async throws -> [String:Any] {
        switch request["@type"] as? String {
        case "getMe":return ["id":owner]
        case "createPrivateChat":
            guard (request["user_id"] as? NSNumber)?.int64Value==owner,request["force"] as? Bool==false else {throw CatalogModelFailure.check}
            knownOwner=owner;return ["id":owner,"type":["@type":"chatTypePrivate","user_id":owner]]
        case "searchPublicChat":links+=1;throw HallowCloudError.unavailable
        case "searchChatMessages":
            guard knownOwner==owner else {throw CatalogModelFailure.check}
            let message:[String:Any]=["id":80*1_048_576,"chat_id":42,"is_outgoing":true,"sender_id":["@type":"messageSenderUser","user_id":42],
                "content":["@type":"messageDocument","caption":["text":commit.caption],
                    "document":["file_name":HallowCatalogCommit.filename,"document":["id":500,"size":commit.data.count]]]]
            return ["messages":stored && owner==42 ? [message]:[],"next_from_message_id":0]
        case "getMessages":
            guard let ids=request["message_ids"] as? [Int64] else {throw CatalogModelFailure.check}
            return ["messages":try ids.map {id -> [String:Any] in
                guard let entry=commit.inventory.entries.first(where:{$0.message==id}) else {throw CatalogModelFailure.check}
                return ["id":id,"chat_id":42,"is_outgoing":true,"content":["@type":"messageDocument","caption":["text":entry.caption],"document":["document":["size":entry.size]]]]
            }]
        case "downloadFile":
            guard let localCatalog,(request["file_id"] as? NSNumber)?.int64Value==500,
                  (request["limit"] as? NSNumber)?.intValue==commit.data.count else {throw CatalogModelFailure.check}
            return ["id":500,"size":commit.data.count,"local":["is_downloading_completed":true,"path":localCatalog.path]]
        case "sendMessage":
            guard (request["chat_id"] as? NSNumber)?.int64Value==42,
                  let content=request["input_message_content"] as? [String:Any],content["@type"] as? String=="inputMessageDocument",
                  let wrapper=content["document"] as? [String:Any],let file=wrapper["document"] as? [String:String],let path=file["path"],
                  try Data(contentsOf:URL(fileURLWithPath:path))==commit.data else {throw CatalogModelFailure.check}
            publishes+=1;stored=true;return ["id":-1,"sending_state":["@type":"messageSendingStatePending"]]
        default:throw CatalogModelFailure.check // In particular, no game bytes or bot forwarding.
        }
    }
}
private final class NoCatalogLinks:HaloCloudLinkStorage {
    func load(owner:Int64,bot:Int64) -> HaloCloudStoredLink? {nil}
    func save(_ value:HaloCloudStoredLink) throws {throw CatalogModelFailure.check}
}
private actor UnavailableCatalogService:HallowCloudTransport {
    func request(_ method:String,path:String,body:Data?) async throws -> Data {throw HallowCloudError.unavailable}
}
extension RemotePreparationFixture:HaloCloudTelegramRequesting {
    func send(_ request:[String:Any]) async throws -> [String:Any] {try await self.request(request)}
}
enum CloudCatalogLibraryProbe {
    @MainActor static func run() async throws {
        let data=try JSONSerialization.data(withJSONObject:["version":1,"chat":42,"game":"FixtureGame","files":[
            ["index":0,"path":"game.exe","size":1,"parts":[["offset":0,"size":1,"message":11*1_048_576]]]]])
        let commit=try HallowCatalogCommit(inventory:data,owner:42)
        func model(_ td:CatalogModelTelegram) -> HaloCloudLibraryModel {
            HaloCloudLibraryModel(td:td,links:NoCatalogLinks(),makeAPI:{_,owner in
                HallowCloudAPI(transport:UnavailableCatalogService(),owner:owner)
            },catalogReader:{try await td.bytes($0,$1)})
        }
        let td=CatalogModelTelegram(commit,stored:true),library=model(td)
        await library.refresh()
        guard library.savedUploads.count==1,library.savedUploads[0].digest==commit.digest,
              library.workers==0,library.games.isEmpty,!library.loading else {throw CatalogModelFailure.check}
        // Execution is unavailable, so a recovered icon cannot allocate/play.
        await library.playSaved(commit)
        guard library.playing==nil,await td.publishes==0 else {throw CatalogModelFailure.check}
        library.accountChanged();guard library.savedUploads.isEmpty else {throw CatalogModelFailure.check}
        // Missed auth notification must still discard another account's library.
        await library.refresh();await td.switchTo(99);await library.refresh()
        guard library.savedUploads.isEmpty else {throw CatalogModelFailure.check}
        let upload=CatalogModelTelegram(commit,stored:false),uploadLibrary=model(upload)
        let ready=await uploadLibrary.connectUploadedGame(manifest:data)
        guard !ready,uploadLibrary.savedUploads.count==1,await upload.publishes==1,
              uploadLibrary.workers==0,uploadLibrary.playing==nil else {throw CatalogModelFailure.check}
        _=await uploadLibrary.connectUploadedGame(manifest:data)
        guard await upload.publishes==1 else {throw CatalogModelFailure.check}
        // A late account change during body retrieval cannot populate stale icons.
        let late=CatalogModelTelegram(commit,stored:true),lateLibrary=model(late)
        await late.configureFlip();await lateLibrary.refresh()
        guard lateLibrary.savedUploads.isEmpty,lateLibrary.games.isEmpty,lateLibrary.workers==0 else {throw CatalogModelFailure.check}
        // The physical-test mode must not link a bot, forward parts or publish.
        let report=FileManager.default.temporaryDirectory.appendingPathComponent("catalog-check-"+UUID().uuidString).appendingPathComponent("latest.json")
        defer {try? FileManager.default.removeItem(at:report.deletingLastPathComponent())}
        let checkTD=CatalogModelTelegram(commit,stored:true)
        let check=HaloCloudLibraryModel(td:checkTD,links:NoCatalogLinks(),makeAPI:{_,owner in
            HallowCloudAPI(transport:UnavailableCatalogService(),owner:owner)
        },catalogReader:{try await checkTD.bytes($0,$1)},catalogCheckOnly:true,catalogCheckReport:report)
        await check.refresh()
        let record=try JSONSerialization.jsonObject(with:Data(contentsOf:report)) as! [String:Any]
        guard check.savedUploads.count==1,check.workers==0,await checkTD.links==0,
              record["status"] as? String=="PASS_DEVICE_CATALOG_METADATA",
              record["physicalDevice"] as? Bool==false,record["serviceLinkAttempted"] as? Bool==false,
              record["injectedCatalogReader"] as? Bool==true else {throw CatalogModelFailure.check}
        let connected=await check.connectUploadedGame(manifest:data)
        guard !connected,await checkTD.publishes==0 else {throw CatalogModelFailure.check}
        check.accountChanged()
        guard !FileManager.default.fileExists(atPath:report.path) else {throw CatalogModelFailure.check}
        // The unified app uses its existing Application Support Telegram cache,
        // not the isolated app's tmp/tdlib-files directory. Exercise real bounded
        // file reads through the existing-session bridge; no injected reader.
        let root=FileManager.default.temporaryDirectory.appendingPathComponent("existing-hallow-"+UUID().uuidString)
        let cache=root.appendingPathComponent("Telegram/files")
        try FileManager.default.createDirectory(at:cache,withIntermediateDirectories:true)
        defer {try? FileManager.default.removeItem(at:root)}
        let document=cache.appendingPathComponent(HallowCatalogCommit.filename)
        try commit.data.write(to:document)
        let existingTD=CatalogModelTelegram(commit,stored:true)
        await existingTD.useLocalCatalog(document)
        let bridge=HallowExistingTelegram(ready:{true},call:{method,fields in
            var request=fields;request["@type"]=method
            return try await existingTD.send(request)
        })
        let existing=HaloCloudLibraryModel(td:bridge,links:NoCatalogLinks(),makeAPI:{_,owner in
            HallowCloudAPI(transport:UnavailableCatalogService(),owner:owner)
        },catalogFilesRoot:cache)
        await existing.refresh()
        guard existing.savedUploads.count==1,existing.savedUploads[0].digest==commit.digest,
              existing.workers==0,existing.playing==nil else {throw CatalogModelFailure.check}
        let wrongRoot=HaloCloudLibraryModel(td:bridge,links:NoCatalogLinks(),makeAPI:{_,owner in
            HallowCloudAPI(transport:UnavailableCatalogService(),owner:owner)
        })
        await wrongRoot.refresh()
        guard wrongRoot.savedUploads.isEmpty else {throw CatalogModelFailure.check}
        // A newly committed foreground upload must survive an older refresh
        // completing afterward, even when there is no game executor/service.
        let inFlightTD=CatalogModelTelegram(commit,stored:true),inFlight=model(inFlightTD)
        await inFlight.refresh();await inFlightTD.delayReads()
        let refreshing=Task {@MainActor in await inFlight.refresh()}
        let deadline=ProcessInfo.processInfo.systemUptime+2
        while !(await inFlightTD.readStarted) {
            guard ProcessInfo.processInfo.systemUptime<deadline else {throw CatalogModelFailure.check}
            try await Task.sleep(nanoseconds:1_000_000)
        }
        let other=try HallowCatalogCommit(inventory:JSONSerialization.data(withJSONObject:["version":1,"chat":42,"game":"NewUpload","files":[
            ["index":0,"path":"other.exe","size":1,"parts":[["offset":0,"size":1,"message":12*1_048_576]]]]]),owner:42)
        try inFlight.uploadCompleted(other);await refreshing.value
        guard inFlight.savedUploads.count==2,inFlight.savedUploads.contains(where:{$0.id==other.id}),
              inFlight.workers==0,inFlight.playing==nil,!inFlight.loading else {throw CatalogModelFailure.check}
        let conflict=try HallowCatalogCommit(inventory:other.inventory.canonical,owner:42,uploadID:commit.id)
        do {try inFlight.uploadCompleted(conflict);throw CatalogModelFailure.check}
        catch HallowSavedCatalogError.conflict {}
        let foreign=try HallowCatalogCommit(inventory:JSONSerialization.data(withJSONObject:["version":1,"chat":99,"game":"Foreign","files":[
            ["index":0,"path":"other.exe","size":0,"parts":[]]]]),owner:99)
        do {try inFlight.uploadCompleted(foreign);throw CatalogModelFailure.check}
        catch HallowSavedCatalogError.wrongAccount {}
        let nativeTD=CatalogModelTelegram(commit,stored:true),nativeStore=HallowGamePreparationStore(root:root.appendingPathComponent("native-preparation"))
        let native=HaloCloudLibraryModel(td:nativeTD,links:NoCatalogLinks(),makeAPI:{_,owner in
            HallowCloudAPI(transport:UnavailableCatalogService(),owner:owner)
        },catalogReader:{file,size in try await nativeTD.bytes(file,size)},preparation:nativeStore)
        await native.refresh()
        guard native.savedUploads.count==1,await nativeTD.links==0,!native.canPlaySaved(commit),
              native.savedStatus(commit).contains("inspection") else {throw CatalogModelFailure.check}
        await native.playSaved(commit)
        guard native.playing==nil,await nativeTD.links==0,
              !(await native.connectUploadedGame(manifest:commit.inventory.canonical)) else {throw CatalogModelFailure.check}
        // Exercise the actual unified library's automatic recovery task, not
        // just a parser: verified bytes -> small cached report -> pending Play.
        let remote=try RemotePreparationFixture(root:root.appendingPathComponent("remote-source"))
        let remoteCache=HallowRemoteGamePreparationCache(root:root.appendingPathComponent("remote-reports"))
        func remoteLibrary()->HaloCloudLibraryModel {
            HaloCloudLibraryModel(td:remote,links:NoCatalogLinks(),makeAPI:{_,owner in
                HallowCloudAPI(transport:UnavailableCatalogService(),owner:owner)
            },catalogReader:{id,size in
                let data=try remote.index.encoded()
                guard id==90,data.count==size else {throw CatalogModelFailure.check};return data
            },catalogFilesRoot:remote.root,
                preparation:HallowGamePreparationStore(root:root.appendingPathComponent("remote-intake")),remotePreparation:remoteCache)
        }
        let recovered=remoteLibrary()
        try recovered.uploadCompleted(remote.commit)
        let inspectDeadline=ProcessInfo.processInfo.systemUptime+3
        while recovered.savedStatus(remote.commit) != "Uploaded · JSNOW compatibility pending" {
            guard ProcessInfo.processInfo.systemUptime<inspectDeadline else {throw CatalogModelFailure.check}
            try await Task.sleep(nanoseconds:1_000_000)
        }
        guard remote.payloadReads==1,try remoteCache.load(remote.commit) != nil,
              !recovered.canPlaySaved(remote.commit),recovered.playing==nil,recovered.workers==0 else {throw CatalogModelFailure.check}
        let reload=remoteLibrary();try reload.uploadCompleted(remote.commit)
        let reloadDeadline=ProcessInfo.processInfo.systemUptime+3
        while reload.savedStatus(remote.commit) != "Uploaded · JSNOW compatibility pending" {
            guard ProcessInfo.processInfo.systemUptime<reloadDeadline else {throw CatalogModelFailure.check}
            try await Task.sleep(nanoseconds:1_000_000)
        }
        guard remote.payloadReads==1,!reload.canPlaySaved(remote.commit) else {throw CatalogModelFailure.check}
        // A second upload can cancel a current inspection. Its old completion
        // must not leave a Preparing label or publish a stale cache record.
        let delayed=try RemotePreparationFixture(root:root.appendingPathComponent("delayed-source"))
        let delayedCache=HallowRemoteGamePreparationCache(root:root.appendingPathComponent("delayed-reports"))
        let interrupted=HaloCloudLibraryModel(td:delayed,links:NoCatalogLinks(),makeAPI:{_,owner in
            HallowCloudAPI(transport:UnavailableCatalogService(),owner:owner)
        },catalogReader:{id,size in
            let data=try delayed.index.encoded()
            guard id==90,data.count==size else {throw CatalogModelFailure.check};return data
        },catalogFilesRoot:delayed.root,
            preparation:HallowGamePreparationStore(root:root.appendingPathComponent("delayed-intake")),remotePreparation:delayedCache)
        delayed.holdDownload=true;try interrupted.uploadCompleted(delayed.commit)
        let delayDeadline=ProcessInfo.processInfo.systemUptime+3
        while delayed.payloadReads==0 {
            guard ProcessInfo.processInfo.systemUptime<delayDeadline else {throw CatalogModelFailure.check}
            try await Task.sleep(nanoseconds:1_000_000)
        }
        guard let interruptedTask=interrupted.inspectionCompletionForTesting() else {
            delayed.releaseDownload();throw CatalogModelFailure.check
        }
        try interrupted.uploadCompleted(delayed.commit)
        guard interrupted.savedStatus(delayed.commit)=="Uploaded · JSNOW inspection pending",
              delayed.payloadReads==1 else {delayed.releaseDownload();throw CatalogModelFailure.check}
        delayed.releaseDownload()
        await interruptedTask.value
        guard interrupted.savedStatus(delayed.commit)=="Uploaded · JSNOW inspection pending",
              delayed.payloadReads==1,try delayedCache.load(delayed.commit)==nil,
              !interrupted.canPlaySaved(delayed.commit) else {throw CatalogModelFailure.check}
    }
}
#endif
