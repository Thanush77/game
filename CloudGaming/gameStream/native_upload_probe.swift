// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_NATIVE_UPLOAD_TEST || HALLOW_CLOUD_MODEL_TEST
import Foundation
import CryptoKit

#if HALLOW_NATIVE_UPLOAD_TEST
protocol HaloCloudTelegramRequesting {
    func send(_ request:[String:Any]) async throws -> [String:Any]
}
#endif
private enum UploadCheck:Error {case failed(String)}
@MainActor private final class UploadEpoch {var value:UInt64=1}
@MainActor private final class UploadTelegram:HaloCloudTelegramRequesting {
    let cache:URL
    var owner:Int64=42,partSends=0,catalogSends=0,indexSends=0
    var maximumPartBytes=4
    var hold=false,failCatalog=false,corruptSender=false,wrongSavedChat=false
    var allowPayloadReads=false,corruptPayloadReads=false
    var payloadReads=0,failReadAfter:Int?
    var savePayloadSearchHits=0
    private var fileIdentities=[String:String]()
    private var indexedGames=Set<String>()
    var afterPart:(()->Void)?
    var messages=[String:[String:Any]](),payloads=[String:Data](),catalogs=[Int64:Data](),gameDocuments=[Int64:Data]()
    private var next:Int64=1
    init(cache:URL) throws {self.cache=cache;try FileManager.default.createDirectory(at:cache,withIntermediateDirectories:true)}
    private func message(caption:String,bytes:Data,name:String)->[String:Any] {
        defer {next+=1}
        return ["id":next*1_048_576,"chat_id":42,"is_outgoing":true,
            "sender_id":["@type":"messageSenderUser","user_id":42],
            "content":["@type":"messageDocument","caption":["text":caption],
                "document":["file_name":name,"document":["id":next+500,"size":bytes.count]]]]
    }
    func send(_ request:[String:Any]) async throws -> [String:Any] {
        switch request["@type"] as? String {
        case "getMe":return ["id":owner]
        case "createPrivateChat":
            guard (request["user_id"] as? NSNumber)?.int64Value==owner else {throw UploadCheck.failed("wrong saved chat")}
            if wrongSavedChat {return ["id":99,"type":["@type":"chatTypePrivate","user_id":99]]}
            return ["id":owner,"type":["@type":"chatTypePrivate","user_id":owner]]
        case "searchChatMessages":
            guard let query=request["query"] as? String,(request["chat_id"] as? NSNumber)?.int64Value==owner else {throw UploadCheck.failed("bad query")}
            var found=[[String:Any]]()
            for (caption,value) in messages where caption==query ||
                (query=="HALLOW-CATALOG" && caption.hasPrefix("HALLOW-CATALOG ")) ||
                (query.hasPrefix("HALLOW-CATALOG ") && caption.contains(String(query.dropFirst("HALLOW-CATALOG ".count)))) ||
                (query.hasPrefix("HALLOW-SAVES ") && caption.hasPrefix("HALLOW-SAVES ") && caption.contains(String(query.dropFirst("HALLOW-SAVES ".count)))) ||
                (query.hasPrefix("HALLOW-SAVES ") && caption.hasPrefix("PC Games Save-") && caption.contains("hallow-save-v1.json") &&
                 query.split(separator:" ").dropFirst().allSatisfy({caption.contains($0)})) ||
                (query.hasPrefix("HALLOW-INTEGRITY ") && caption.contains(String(query.dropFirst("HALLOW-INTEGRITY ".count)))) {
                var row=value
                if query.hasPrefix("HALLOW-SAVES "),caption.hasPrefix("PC Games ") {savePayloadSearchHits+=1}
                if hold && caption.hasPrefix("PC Games ") {row["id"] = -1;row["sending_state"]=["@type":"messageSendingStatePending"]}
                if corruptSender {row["sender_id"]=["@type":"messageSenderUser","user_id":99]}
                found.append(row)
            }
            return ["messages":found,"next_from_message_id":0]
        case "sendMessage":
            guard (request["chat_id"] as? NSNumber)?.int64Value==owner,owner==42,
                  let options=request["options"] as? [String:Any],options["allow_paid_broadcast"] as? Bool==false,
                  (options["paid_message_star_count"] as? NSNumber)?.intValue==0,
                  let content=request["input_message_content"] as? [String:Any],content["@type"] as? String=="inputMessageDocument",
                  let wrapper=content["document"] as? [String:Any],wrapper["@type"] as? String=="inputDocument",
                  let file=wrapper["document"] as? [String:Any],file["@type"] as? String=="inputFileLocal",let path=file["path"] as? String,
                  let text=content["caption"] as? [String:Any],let caption=text["text"] as? String else {throw UploadCheck.failed("bad send")}
            let data=try Data(contentsOf:URL(fileURLWithPath:path))
            if caption.hasPrefix("HALLOW-CATALOG ") || caption.hasPrefix("HALLOW-SAVES ") || caption.hasPrefix("HALLOW-INTEGRITY ") {
                if caption.hasPrefix("HALLOW-CATALOG ") || caption.hasPrefix("HALLOW-SAVES ") {catalogSends+=1;if failCatalog {throw UploadCheck.failed("injected catalog outage")}}
                else {
                    indexSends+=1;let plan=try HallowGameIntegrity.read(data)
                    guard !messages.keys.contains(where:{$0.hasPrefix("PC Games "+plan.game+" ")}) else {throw UploadCheck.failed("index sent after payload")}
                    indexedGames.insert(plan.game)
                }
                let row=message(caption:caption,bytes:data,name:URL(fileURLWithPath:path).lastPathComponent)
                let doc=(row["content"] as! [String:Any])["document"] as! [String:Any]
                let id=((doc["document"] as! [String:Any])["id"] as! Int64)
                catalogs[id]=data;messages[caption]=row
            } else {
                guard indexedGames.contains(where:{caption.hasPrefix("PC Games "+$0+" ")}) else {throw UploadCheck.failed("payload before checksum index")}
                guard fileIdentities[path]==nil || fileIdentities[path]==caption else {throw UploadCheck.failed("different payload reused TDLib local file path")}
                fileIdentities[path]=caption
                partSends+=1
                guard data.count<=maximumPartBytes else {throw UploadCheck.failed("fixture staging bound")}
                payloads[caption]=data;let row=message(caption:caption,bytes:data,name:"part.bin");messages[caption]=row
                let document=(row["content"] as! [String:Any])["document"] as! [String:Any]
                gameDocuments[(document["document"] as! [String:Any])["id"] as! Int64]=data
                let action=afterPart;afterPart=nil;action?()
            }
            return ["id":-1,"sending_state":["@type":"messageSendingStatePending"]]
        case "getMessages":
            guard let ids=request["message_ids"] as? [Int64] else {throw UploadCheck.failed("bad source ids")}
            return ["messages":try ids.map { id in
                guard let value=messages.values.first(where:{($0["id"] as? NSNumber)?.int64Value==id}) else {throw UploadCheck.failed("missing source")}
                return value
            }]
        case "downloadFile":
            guard let id=(request["file_id"] as? NSNumber)?.int64Value else {throw UploadCheck.failed("missing file id")}
            var data:Data
            if let metadata=catalogs[id] {data=metadata}
            else {
                guard allowPayloadReads,let original=gameDocuments[id] else {throw UploadCheck.failed("game download attempted")}
                if let failReadAfter,payloadReads>=failReadAfter {throw UploadCheck.failed("injected interrupted download")}
                payloadReads+=1;data=original
                if corruptPayloadReads,!data.isEmpty {data[0] ^= 0xff}
            }
            let file=cache.appendingPathComponent("file-\(id).bin");try data.write(to:file)
            return ["id":id,"size":data.count,"local":["is_downloading_completed":true,"path":file.path]]
        case "getFileDownloadedPrefixSize":
            guard let id=(request["file_id"] as? NSNumber)?.int64Value,let offset=(request["offset"] as? NSNumber)?.int64Value,
                  let data=gameDocuments[id],offset>=0,offset<=data.count else {throw UploadCheck.failed("bad prefix query")}
            return ["@type":"fileDownloadedPrefixSize","size":Int64(data.count)-offset]
        default:throw UploadCheck.failed("unexpected method")
        }
    }
}

enum NativeUploadProbe {
    @MainActor static func run() async throws -> [String:Any] {
        let fm=FileManager.default,base=fm.temporaryDirectory.appendingPathComponent("native-upload-"+UUID().uuidString)
        try fm.createDirectory(at:base,withIntermediateDirectories:false)
        defer {try? fm.removeItem(at:base)}
        var controls=[String]()
        func check(_ yes:Bool,_ name:String) throws {guard yes else {throw UploadCheck.failed(name)};controls.append(name)}
        func fixture(_ name:String) throws -> (URL,URL,UploadTelegram,UploadEpoch) {
            let folder=base.appendingPathComponent(name+"/source"),root=base.appendingPathComponent(name+"/job")
            try fm.createDirectory(at:folder.appendingPathComponent("data"),withIntermediateDirectories:true)
            try Data("0123456789".utf8).write(to:folder.appendingPathComponent("game.exe"))
            try Data("abcde".utf8).write(to:folder.appendingPathComponent("data/world.bin"))
            try Data().write(to:folder.appendingPathComponent("empty.txt"))
            return (folder,root,try UploadTelegram(cache:base.appendingPathComponent(name+"/cache")),UploadEpoch())
        }
        func model(_ root:URL,_ td:UploadTelegram,_ epoch:UploadEpoch)->HallowNativeUpload {
            HallowNativeUpload(td:td,root:root,catalogFilesRoot:td.cache,generation:{epoch.value},partBytes:4,
                acknowledgementSeconds:0.02,pollNanoseconds:1_000_000)
        }
        // Complete nested source, multiple parts and a zero-byte file. Final
        // server IDs and exact source bytes must reach the committed inventory.
        let (source,root,td,epoch)=try fixture("complete"),upload=model(root,td,epoch)
        var result:HallowCatalogCommit?
        await upload.upload(folder:source) {result=$0}
        try check(result != nil && !upload.hasPending && td.catalogSends==1,"commit acknowledged before completion")
        let commit=result!
        try check(commit.inventory.value.files.count==3 && commit.inventory.entries.count==5 && td.partSends==5,"nested multipart and zero-size files")
        for file in commit.inventory.value.files {
            var reconstructed=Data()
            for entry in commit.inventory.entries where entry.path==file.path {reconstructed.append(td.payloads[entry.caption]!)}
            try check(reconstructed == Data(contentsOf:source.appendingPathComponent(file.path)),"exact original bytes: "+file.path)
        }
        let storage=HallowSavedCatalogClient(td:{try await td.send($0)},requireCurrent:{},filesRoot:td.cache,
            stagingRoot:base.appendingPathComponent("readback-staging"))
        let integrity=try await storage.loadIntegrity(commit)
        try check(commit.integrity != nil && td.indexSends==1 && integrity.files.count==3,"first checksum index bound to version2 final catalog")
        let discovery=try await storage.discover(owner:42)
        try check(discovery.commits.count==1 && discovery.commits[0].data==commit.data && discovery.rejected==0 && !discovery.truncated,
                  "fresh catalog recovery validates linked checksum index")
        let indexMessage=td.messages.values.first {($0["id"] as? NSNumber)?.int64Value==commit.integrity!.message}!
        let indexDocument=(indexMessage["content"] as! [String:Any])["document"] as! [String:Any]
        let indexFileID=((indexDocument["document"] as! [String:Any])["id"] as! NSNumber).int64Value
        let indexBytes=td.catalogs[indexFileID]!
        var badIndex=indexBytes;badIndex[0] ^= 1;td.catalogs[indexFileID]=badIndex
        let rejectedIndex=try await storage.discover(owner:42)
        try check(rejectedIndex.commits.isEmpty && rejectedIndex.rejected==1,"corrupt linked index cannot recover as a verified catalog")
        td.catalogs[indexFileID]=indexBytes
        for file in integrity.files {
            try check(file.sha256==HallowGameIntegrity.hash(Data(contentsOf:source.appendingPathComponent(file.path))),"index carries original whole-file SHA256: "+file.path)
        }
        td.allowPayloadReads=true
        let restored=base.appendingPathComponent("restored")
        let receipt=try await storage.restoreVerified(commit,to:restored)
        for file in integrity.files {
            try check(Data(contentsOf:restored.appendingPathComponent("files/\(file.index).bin"))==Data(contentsOf:source.appendingPathComponent(file.path)),"TDLib restore reassembles exact bytes: "+file.path)
        }
        try check(receipt.fetchedBytes==15 && receipt.reusedBytes==0,"bounded verified payload restoration")
        let reads=td.payloadReads
        let again=try await storage.restoreVerified(commit,to:restored)
        try check(again.fetchedBytes==0 && again.reusedBytes==15 && td.payloadReads==reads,"verified cache survives fresh restore call without payload downloads")
        // An interruption preserves only complete verified chunks.
        let interrupted=base.appendingPathComponent("interrupted")
        td.failReadAfter=td.payloadReads+1
        do {_ = try await storage.restoreVerified(commit,to:interrupted);throw UploadCheck.failed("interruption ignored")}
        catch UploadCheck.failed(let message) {guard message=="injected interrupted download" else {throw UploadCheck.failed(message)}}
        td.failReadAfter=nil
        let resumedRestore=try await storage.restoreVerified(commit,to:interrupted)
        try check(resumedRestore.reusedBytes==4 && resumedRestore.fetchedBytes==11,"restore resumes from verified chunks after network interruption")
        td.corruptPayloadReads=true
        let corrupt=base.appendingPathComponent("corrupt-restore")
        do {_ = try await storage.restoreVerified(commit,to:corrupt);throw UploadCheck.failed("corrupt payload accepted")}
        catch HallowSavedCatalogError.conflict {}
        try check((try fm.contentsOfDirectory(atPath:corrupt.appendingPathComponent("chunks").path)).isEmpty,"corrupt payload never enters verified cache")
        td.corruptPayloadReads=false
        _=try await storage.restoreVerified(commit,to:corrupt)
        try check(true,"clean retry repairs an interrupted corrupt restore")
        let legacy=try HallowCatalogCommit(inventory:commit.inventory.canonical,owner:42,uploadID:commit.id)
        do {_ = try await storage.restoreVerified(legacy,to:base.appendingPathComponent("legacy-restore"));throw UploadCheck.failed("legacy bytes called verified")}
        catch HallowSavedCatalogError.incomplete {}
        try check(!fm.fileExists(atPath:base.appendingPathComponent("legacy-restore").path),"legacy no-hash inventory preserved and refused by verified restore")
        let other=try HallowCatalogCommit(inventory:commit.inventory.canonical,owner:42,uploadID:String(repeating:"e",count:32),integrity:commit.integrity)
        do {_ = try await HallowVerifiedGameRestore.restore(commit:other,integrity:integrity,to:restored) {_,_,_ in Data()};throw UploadCheck.failed("wrong upload reused state")}
        catch HallowSavedCatalogError.conflict {}
        try check(true,"integrity descriptor cannot be rebound to a different upload")
        try check(!fm.fileExists(atPath:root.appendingPathComponent("upload.json").path) &&
                  !(fm.enumerator(at:root,includingPropertiesForKeys:nil)?.allObjects as? [URL] ?? []).contains(where:{$0.pathExtension=="bin"}),"no staged game part after completion")
        try check(!commit.title.contains(commit.id),"recoverable game title omits upload nonce")
        // A pending send cannot become a completed icon. Recreate the uploader
        // from disk; account mismatch and changed folder must not send anything.
        let (resumeSource,resumeRoot,resumeTD,resumeEpoch)=try fixture("resume")
        resumeTD.hold=true
        var resumed:HallowCatalogCommit?
        await model(resumeRoot,resumeTD,resumeEpoch).upload(folder:resumeSource) {resumed=$0}
        try check(resumed==nil && resumeTD.partSends==1 && resumeTD.catalogSends==0,"pending send is not completion")
        let before=try Data(contentsOf:resumeRoot.appendingPathComponent("upload.json"))
        resumeTD.owner=99
        await model(resumeRoot,resumeTD,resumeEpoch).upload(folder:resumeSource) {resumed=$0}
        try check(resumed==nil && resumeTD.partSends==1 && before == Data(contentsOf:resumeRoot.appendingPathComponent("upload.json")),"wrong account preserves original job")
        do {try await model(resumeRoot,resumeTD,resumeEpoch).forgetPending();throw UploadCheck.failed("foreign forget allowed")}
        catch HallowNativeUploadError.wrongAccount {}
        try check(before == Data(contentsOf:resumeRoot.appendingPathComponent("upload.json")),"wrong account cannot forget another account job")
        resumeTD.owner=42;resumeTD.hold=false
        await model(resumeRoot,resumeTD,resumeEpoch).upload(folder:resumeSource) {resumed=$0}
        try check(resumed != nil && resumeTD.partSends==5,"process restart reuses acknowledged part")
        let (changeSource,changeRoot,changeTD,changeEpoch)=try fixture("change")
        changeTD.hold=true
        let changed=model(changeRoot,changeTD,changeEpoch)
        await changed.upload(folder:changeSource) {_ in throw UploadCheck.failed("premature commit")}
        let changedBytes=Data("edited-original".utf8)
        try changedBytes.write(to:changeSource.appendingPathComponent("game.exe"))
        changeTD.hold=false
        await changed.upload(folder:changeSource) {_ in throw UploadCheck.failed("changed source committed")}
        try check(changeTD.partSends==1 && changeTD.catalogSends==0,"changed source rejected before resume")
        let unrelated=changeRoot.appendingPathComponent("keep.txt");try Data("keep".utf8).write(to:unrelated)
        let savedJob=try JSONDecoder().decode(HallowNativeUpload.Job.self,from:Data(contentsOf:changeRoot.appendingPathComponent("upload.json")))
        let retained=changeRoot.appendingPathComponent(savedJob.id+"/keep.txt")
        try Data("retain".utf8).write(to:retained)
        try await changed.forgetPending()
        try check(Data(contentsOf:unrelated)==Data("keep".utf8) && Data(contentsOf:changeSource.appendingPathComponent("game.exe"))==changedBytes && changeTD.payloads.count==1,"forget touches neither originals nor cloud parts nor unrelated files")
        try check(Data(contentsOf:retained)==Data("retain".utf8),"forget cannot recursively remove unexpected staging contents")
        // Epoch changes during an accepted send cannot publish into a new account.
        let (switchSource,switchRoot,switchTD,switchEpoch)=try fixture("epoch")
        switchTD.afterPart={switchEpoch.value+=2}
        var switched:HallowCatalogCommit?
        await model(switchRoot,switchTD,switchEpoch).upload(folder:switchSource) {switched=$0}
        try check(switched==nil && switchTD.catalogSends==0,"epoch changed during send discards reply")
        await model(switchRoot,switchTD,switchEpoch).upload(folder:switchSource) {switched=$0}
        try check(switched != nil && switchTD.partSends==5,"epoch interruption resumes without duplicate acknowledged data")
        // Failure of the final metadata send leaves fully confirmed parts intact.
        let (catalogSource,catalogRoot,catalogTD,catalogEpoch)=try fixture("catalog")
        catalogTD.failCatalog=true;var recovered:HallowCatalogCommit?
        await model(catalogRoot,catalogTD,catalogEpoch).upload(folder:catalogSource) {recovered=$0}
        try check(recovered==nil && catalogTD.partSends==5,"catalog outage keeps completed data job")
        catalogTD.failCatalog=false
        await model(catalogRoot,catalogTD,catalogEpoch).upload(folder:catalogSource) {recovered=$0}
        try check(recovered != nil && catalogTD.partSends==5,"catalog-only retry sends no game parts")
        // Source links and unrepresentable inventories fail before any sends.
        let (linkSource,linkRoot,linkTD,linkEpoch)=try fixture("link")
        try fm.createSymbolicLink(at:linkSource.appendingPathComponent("escape"),withDestinationURL:source)
        await model(linkRoot,linkTD,linkEpoch).upload(folder:linkSource) {_ in throw UploadCheck.failed("link committed")}
        try check(linkTD.partSends==0 && linkTD.catalogSends==0,"source symlink rejected before sending")
        let (boundSource,boundRoot,boundTD,boundEpoch)=try fixture("bound")
        try Data(repeating:1,count:8_193).write(to:boundSource.appendingPathComponent("too-many-parts.bin"))
        await model(boundRoot,boundTD,boundEpoch).upload(folder:boundSource) {_ in throw UploadCheck.failed("oversize inventory committed")}
        try check(boundTD.partSends==0,"catalog part limit enforced before sending")
        let (senderSource,senderRoot,senderTD,senderEpoch)=try fixture("sender")
        senderTD.corruptSender=true
        await model(senderRoot,senderTD,senderEpoch).upload(folder:senderSource) {_ in throw UploadCheck.failed("wrong sender committed")}
        try check(senderTD.partSends==0 && senderTD.catalogSends==0 && senderTD.indexSends==1,"wrong index sender acknowledgement rejected before payload")
        // A source edited after its first upload cannot sneak past final rescan.
        let (lateSource,lateRoot,lateTD,lateEpoch)=try fixture("late-source")
        func afterLastPart() {
            if lateTD.partSends==5 {try? Data("longer-source".utf8).write(to:lateSource.appendingPathComponent("data/world.bin"))}
            else {lateTD.afterPart=afterLastPart}
        }
        lateTD.afterPart=afterLastPart
        await model(lateRoot,lateTD,lateEpoch).upload(folder:lateSource) {_ in throw UploadCheck.failed("late source committed")}
        try check(lateTD.partSends==5 && lateTD.catalogSends==0,"final source rescan prevents catalog commit after last part mutation")
        let (pauseSource,pauseRoot,pauseTD,pauseEpoch)=try fixture("pause")
        let paused=model(pauseRoot,pauseTD,pauseEpoch);pauseTD.afterPart={paused.pauseAfterPart()}
        await paused.upload(folder:pauseSource) {_ in throw UploadCheck.failed("pause ignored")}
        try check(pauseTD.partSends==1 && paused.hasPending && !paused.running,"pause waits for current part acknowledgement")
        var pauseCommit:HallowCatalogCommit?
        await paused.upload(folder:pauseSource) {pauseCommit=$0}
        try check(pauseCommit != nil && pauseTD.partSends==5,"paused job resumes without repeating confirmed parts")
        let (hardSource,hardRoot,hardTD,hardEpoch)=try fixture("hardlink")
        hardTD.hold=true
        await model(hardRoot,hardTD,hardEpoch).upload(folder:hardSource) {_ in throw UploadCheck.failed("hardlink early completion")}
        let hardJob=try JSONDecoder().decode(HallowNativeUpload.Job.self,from:Data(contentsOf:hardRoot.appendingPathComponent("upload.json")))
        let hardPart=hardRoot.appendingPathComponent(hardJob.id+"/"+HallowNativeUpload.stagedPartName(file:hardJob.pending!.file,part:hardJob.pending!.part))
        let outside=base.appendingPathComponent("outside.txt"),outsideBytes=Data("safe".utf8)
        try outsideBytes.write(to:outside);try fm.removeItem(at:hardPart);try fm.linkItem(at:outside,to:hardPart)
        hardTD.hold=false
        await model(hardRoot,hardTD,hardEpoch).upload(folder:hardSource) {_ in throw UploadCheck.failed("hardlink committed")}
        try check(hardTD.partSends==1 && Data(contentsOf:outside)==outsideBytes,"staging hardlink cannot truncate unrelated file")
        let (badSource,badRoot,badTD,badEpoch)=try fixture("bad-stage")
        badTD.hold=true
        await model(badRoot,badTD,badEpoch).upload(folder:badSource) {_ in throw UploadCheck.failed("bad-stage early completion")}
        let badJob=try JSONDecoder().decode(HallowNativeUpload.Job.self,from:Data(contentsOf:badRoot.appendingPathComponent("upload.json")))
        try Data("BAD!".utf8).write(to:badRoot.appendingPathComponent(badJob.id+"/"+HallowNativeUpload.stagedPartName(file:badJob.pending!.file,part:badJob.pending!.part)))
        badTD.hold=false
        await model(badRoot,badTD,badEpoch).upload(folder:badSource) {_ in throw UploadCheck.failed("corrupt staging committed")}
        try check(badTD.partSends==1 && badTD.catalogSends==0,"corrupt pending staging hash rejected before resend")
        let (wideSource,wideRoot,wideTD,wideEpoch)=try fixture("wide-catalog")
        for index in 0..<1600 {
            try Data().write(to:wideSource.appendingPathComponent(String(repeating:"é",count:100)+"-\(index).bin"))
        }
        await model(wideRoot,wideTD,wideEpoch).upload(folder:wideSource) {_ in throw UploadCheck.failed("oversize catalog committed")}
        try check(wideTD.partSends==0 && wideTD.catalogSends==0,"encoded catalog byte limit checked before game payload")
        let (chatSource,chatRoot,chatTD,chatEpoch)=try fixture("wrong-chat")
        chatTD.wrongSavedChat=true
        await model(chatRoot,chatTD,chatEpoch).upload(folder:chatSource) {_ in throw UploadCheck.failed("wrong chat committed")}
        try check(chatTD.partSends==0 && chatTD.catalogSends==0,"Saved Messages identity initialized and checked before sending")
        // Exercise multiple bounded range reads inside one actual part, not
        // only tiny parts. This crosses both the 64 KiB buffer and part boundary.
        let (rangeSource,rangeRoot,rangeTD,rangeEpoch)=try fixture("ranged-payload")
        let rangeBytes=Data((0..<131_089).map {UInt8(truncatingIfNeeded:$0*31)})
        try rangeBytes.write(to:rangeSource.appendingPathComponent("stream.bin"));rangeTD.maximumPartBytes=131_072
        let rangeUpload=HallowNativeUpload(td:rangeTD,root:rangeRoot,catalogFilesRoot:rangeTD.cache,
            generation:{rangeEpoch.value},partBytes:131_072,acknowledgementSeconds:0.1,pollNanoseconds:1_000_000)
        var rangeCommit:HallowCatalogCommit?
        await rangeUpload.upload(folder:rangeSource) {rangeCommit=$0}
        guard let rangeCommit else {throw UploadCheck.failed("ranged upload incomplete")}
        rangeTD.allowPayloadReads=true
        let rangeClient=HallowSavedCatalogClient(td:{try await rangeTD.send($0)},requireCurrent:{},filesRoot:rangeTD.cache,
            stagingRoot:base.appendingPathComponent("range-readback"))
        let rangeOutput=base.appendingPathComponent("range-restored")
        let rangeReceipt=try await rangeClient.restoreVerified(rangeCommit,to:rangeOutput)
        let rangeFile=rangeCommit.inventory.value.files.first {$0.path=="stream.bin"}!
        try check(Data(contentsOf:rangeOutput.appendingPathComponent("files/\(rangeFile.index).bin"))==rangeBytes &&
                  rangeReceipt.fetchedBytes==131_104 && rangeTD.payloadReads>=5,"exact restoration across 64 KiB reads and multipart boundaries")
        // Large-file metadata only: no 100 GB allocation or payload I/O.
        let largeSize:Int64=100_000_000_000,partSize:Int64=128*1_048_576,dummy=String(repeating:"0",count:64)
        var largeParts=[HallowGameIntegrity.Part](),nativeParts=[HallowSavedUpload.Part]()
        var position:Int64=0
        while position<largeSize {
            let size=min(partSize,largeSize-position)
            largeParts.append(.init(offset:position,size:size,sha256:dummy))
            nativeParts.append(.init(offset:position,size:size,message:Int64(nativeParts.count+1)*1_048_576));position+=size
        }
        let largePlan=HallowGameIntegrity(version:1,owner:42,upload:String(repeating:"a",count:32),game:"LargeMetadata",
            files:[.init(index:0,path:"world.rpf",size:largeSize,sha256:dummy,parts:largeParts)])
        let largeInventory=HallowSavedUpload(version:1,game:largePlan.game,chat:42,
            files:[.init(index:0,path:"world.rpf",size:largeSize,parts:nativeParts)])
        try largePlan.matches(largeInventory,uploadID:largePlan.upload)
        let largeEncoded=try largePlan.encoded()
        let largeCommit=try HallowCatalogCommit(inventory:JSONEncoder().encode(largeInventory),owner:42,uploadID:largePlan.upload,
            integrity:.init(message:1000*1_048_576,bytes:largeEncoded.count,sha256:HallowGameIntegrity.hash(largeEncoded)))
        try check(largeCommit.inventory.total==largeSize && largeParts.count==746 && largeEncoded.count<HallowGameIntegrity.maximumBytes,
                  "100 GB metadata offsets and descriptor bounds; payload not allocated or transferred")
        // Exercise the real upload-to-JSNOW hooks, not a stand-alone status mock.
        let (autoSource,autoRoot,autoTD,autoEpoch)=try fixture("automatic-jsnow")
        var pe=Data(repeating:0,count:512)
        func word(_ offset:Int,_ value:UInt32,_ count:Int=4) {
            for byte in 0..<count {pe[offset+byte]=UInt8(truncatingIfNeeded:value>>(byte*8))}
        }
        pe[0]=0x4d;pe[1]=0x5a;word(0x3c,128)
        pe[128]=0x50;pe[129]=0x45;word(132,0x8664,2);word(148,240,2)
        word(152,0x20b,2);word(168,4096);word(208,16384)
        try pe.write(to:autoSource.appendingPathComponent("game.exe"))
        let rpfSignature=Data([0x37,0x46,0x50,0x52])
        let rpfInspectionFile=HallowGameIntegrity.File(index:0,path:"world.rpf",size:4,
            sha256:HallowGameIntegrity.hash(rpfSignature),parts:[])
        try check(HallowGameInspection.inspect(rpfSignature,file:rpfInspectionFile).format=="rage-rpf7",
                  "actual little-endian GTA archive signature requests archive preparation")
        try check(HallowGameInspection.inspect(Data("RPF7".utf8),file:rpfInspectionFile).format=="opaque",
                  "display label RPF7 does not impersonate original archive bytes")
        try check(HallowGameInspection.inspect(rpfSignature.prefix(3),file:rpfInspectionFile).format=="opaque",
                  "truncated GTA archive signature remains unidentified")
        try Data("7FPRworld".utf8).write(to:autoSource.appendingPathComponent("data/world.bin"))
        autoTD.maximumPartBytes=128
        let preparationRoot=base.appendingPathComponent("preparation")
        let preparation=HallowGamePreparationStore(root:preparationRoot)
        let automatic=HallowNativeUpload(td:autoTD,root:autoRoot,catalogFilesRoot:autoTD.cache,generation:{autoEpoch.value},
            partBytes:128,acknowledgementSeconds:0.02,pollNanoseconds:1_000_000,preparation:preparation)
        var inspectedBeforePayloadConfirmed=false
        var bakeRequestedBeforePayload=false
        autoTD.afterPart={
            if let data=try? Data(contentsOf:autoRoot.appendingPathComponent("upload.json")),
               let job=try? JSONDecoder().decode(HallowNativeUpload.Job.self,from:data),
               let report=try? preparation.snapshot(owner:42,upload:job.id) {
                inspectedBeforePayloadConfirmed=report.files.count==3 && report.uploadedBytes==0 &&
                    report.files.contains(where:{$0.format=="windows-pe64" && $0.machine==0x8664 && $0.imageBytes==16384}) &&
                    report.files.contains(where:{$0.format=="rage-rpf7"})
                if let request=job.integrity?.bakeRequest {
                    let available=(try? preparation.availableBakeWork(owner:42,upload:job.id)) ?? []
                    bakeRequestedBeforePayload=request.version==1 && request.tasks.count==3 &&
                        request.tasks.contains(where:{$0.operation=="prepare-native-code"}) &&
                        request.tasks.contains(where:{$0.operation=="inspect-archive"}) &&
                        available.count==1 && available[0].path=="empty.txt"
                }
            }
            automatic.pauseAfterPart()
        }
        var autoCommit:HallowCatalogCommit?
        await automatic.upload(folder:autoSource) {autoCommit=$0}
        try check(inspectedBeforePayloadConfirmed && autoCommit==nil && automatic.hasPending && autoTD.partSends==1,
                  "JSNOW inspects all files before first payload acknowledgement and checkpoints during upload")
        try check(bakeRequestedBeforePayload,"versioned auto-bake request exists before first payload; only confirmed inputs become available")
        let firstJob=try JSONDecoder().decode(HallowNativeUpload.Job.self,from:Data(contentsOf:autoRoot.appendingPathComponent("upload.json")))
        let partialBake=try preparation.availableBakeWork(owner:42,upload:firstJob.id)
        try check(partialBake.contains(where:{$0.path=="data/world.bin" && $0.parts.count==1}) &&
                  !partialBake.contains(where:{$0.path=="game.exe"}),
                  "Mac bake inputs become available file-by-file without waiting for whole upload")
        // Simulate an older job without inspection metadata; no confirmed part
        // or checksum index may be regenerated/reuploaded on resume.
        var oldJob=try JSONSerialization.jsonObject(with:Data(contentsOf:autoRoot.appendingPathComponent("upload.json"))) as! [String:Any]
        oldJob.removeValue(forKey:"inspections")
        try JSONSerialization.data(withJSONObject:oldJob).write(to:autoRoot.appendingPathComponent("upload.json"),options:.atomic)
        let oldUpload=oldJob["id"] as! String
        try Data("{".utf8).write(to:preparationRoot.appendingPathComponent("42-\(oldUpload).json"),options:.atomic)
        let resumedPreparation=HallowGamePreparationStore(root:preparationRoot)
        let jsnowResumed=HallowNativeUpload(td:autoTD,root:autoRoot,catalogFilesRoot:autoTD.cache,generation:{autoEpoch.value},
            partBytes:128,acknowledgementSeconds:0.02,pollNanoseconds:1_000_000,preparation:resumedPreparation)
        await jsnowResumed.upload(folder:autoSource) {autoCommit=$0}
        guard let autoCommit else {throw UploadCheck.failed("automatic preparation resume: "+jsnowResumed.status)}
        let report=try resumedPreparation.snapshot(owner:42,upload:autoCommit.id)!
        let bakeWork=try resumedPreparation.availableBakeWork(owner:42,upload:autoCommit.id)
        try check(bakeWork.count==3 && bakeWork.allSatisfy({$0.owner==42 && $0.upload==autoCommit.id &&
                  $0.indexSHA256==report.indexSHA256 && $0.parts.reduce(0,{$0+$1.size})==$0.bytes}),
                  "resumed auto-bake work binds exact owner, upload, checksums and confirmed remote parts")
        try check(try resumedPreparation.availableBakeWork(owner:99,upload:autoCommit.id).isEmpty,
                  "auto-bake work does not cross Telegram accounts")
        if let request=report.index.bakeRequest {
            let reordered=try HallowBakeRequest.make(files:Array(report.index.files.reversed()),
                formats:Dictionary(uniqueKeysWithValues:report.files.map {($0.index,$0.format)}))
            try check(request.sourceSHA256==reordered.sourceSHA256 &&
                      Dictionary(uniqueKeysWithValues:request.tasks.map {($0.file,$0.cacheKey)}) ==
                      Dictionary(uniqueKeysWithValues:reordered.tasks.map {($0.file,$0.cacheKey)}),
                      "bake cache keys ignore upload ordering and Telegram reference identity")
            var object=try JSONSerialization.jsonObject(with:report.index.encoded()) as! [String:Any]
            var malformed=object["bakeRequest"] as! [String:Any]
            malformed["target"]="downloaded-executable";object["bakeRequest"]=malformed
            let altered=try JSONDecoder().decode(HallowGameIntegrity.self,from:JSONSerialization.data(withJSONObject:object))
            do {try altered.validate();throw UploadCheck.failed("forged bake target accepted")}
            catch HallowSavedCatalogError.invalid {controls.append("forged bake target rejected without enabling Play")}
        } else {throw UploadCheck.failed("missing auto-bake request")}
        try check(!jsnowResumed.hasPending && autoTD.partSends==5 && autoTD.indexSends==1 && report.parts.count==5 &&
                  report.uploadedBytes==521 && report.catalogDigest==autoCommit.digest,
                  "JSNOW resumes old progress with bounded headers and exact confirmed Telegram references")
        try check(try fm.contentsOfDirectory(atPath:preparationRoot.path).contains(where:{$0.contains(".invalid-")}),
                  "damaged preparation record is preserved and rebuilt automatically from validated upload progress")
        try check(report.indexSHA256==autoCommit.integrity?.sha256 && report.files.count==3 &&
                  report.files.first(where:{$0.path=="empty.txt"})?.format=="empty" &&
                  report.files.first(where:{$0.path=="game.exe"})?.sha256==HallowGameIntegrity.hash(pe),
                  "all original files including empty files bind to exact preparation checksums")
        let restarted=HallowGamePreparationStore(root:preparationRoot)
        try check(try restarted.availableBakeWork(owner:42,upload:autoCommit.id)==bakeWork,
                  "restart preserves identical one-time bake keys and available inputs")
        try check(restarted.readiness(autoCommit) == .compatibilityRequired && !restarted.readiness(autoCommit).canPlay,
                  "restart restores preparation and never enables Play from upload success")
        try check(try restarted.snapshot(owner:99,upload:autoCommit.id)==nil,"preparation never crosses Telegram owners")
        let foreignIndex=HallowGameIntegrity(version:report.index.version,owner:42,upload:report.index.upload,game:report.index.game,
            files:report.index.files.map {f in .init(index:f.index,path:f.path,size:f.size,sha256:String(repeating:"a",count:64),parts:f.parts)})
        let foreignFiles=zip(report.files,foreignIndex.files).map {old,file in
            HallowGameInspection(index:old.index,path:old.path,size:old.size,sha256:file.sha256,format:old.format,
                inspectedBytes:old.inspectedBytes,machine:old.machine,imageBytes:old.imageBytes,entryRVA:old.entryRVA)
        }
        do {try restarted.begin(index:foreignIndex,files:foreignFiles,confirmed:[]);throw UploadCheck.failed("changed input reused preparation")}
        catch HallowGamePreparationError.conflict {controls.append("changed game bytes invalidate preparation reuse")}
        // Persisted readiness-like fields are not execution evidence.
        let reportURL=preparationRoot.appendingPathComponent("42-\(autoCommit.id).json")
        var preCommitJournal=try JSONSerialization.jsonObject(with:Data(contentsOf:reportURL)) as! [String:Any]
        preCommitJournal.removeValue(forKey:"catalogDigest")
        try JSONSerialization.data(withJSONObject:preCommitJournal).write(to:reportURL,options:.atomic)
        let commitRecovery=HallowGamePreparationStore(root:preparationRoot)
        try commitRecovery.reconcile(autoCommit)
        try check(commitRecovery.readiness(autoCommit) == .compatibilityRequired &&
                  (try commitRecovery.snapshot(owner:42,upload:autoCommit.id))?.catalogDigest==autoCommit.digest,
                  "Telegram commit is rebound after a crash without retransferring source files")
        var forged=try JSONSerialization.jsonObject(with:Data(contentsOf:reportURL)) as! [String:Any]
        forged["ready"]=true;forged["fps"]=120
        try JSONSerialization.data(withJSONObject:forged).write(to:reportURL,options:.atomic)
        let forgedStore=HallowGamePreparationStore(root:preparationRoot)
        try check(!forgedStore.readiness(autoCommit).canPlay,"JSON ready/FPS claims cannot manufacture runtime readiness")
        let (blockedSource,blockedRoot,blockedTD,blockedEpoch)=try fixture("blocked-preparation")
        let blockedPath=base.appendingPathComponent("preparation-is-a-file");try Data([1]).write(to:blockedPath)
        let blocked=HallowNativeUpload(td:blockedTD,root:blockedRoot,catalogFilesRoot:blockedTD.cache,generation:{blockedEpoch.value},
            partBytes:4,acknowledgementSeconds:0.02,pollNanoseconds:1_000_000,preparation:HallowGamePreparationStore(root:blockedPath))
        var blockedCommitted=false
        await blocked.upload(folder:blockedSource) {_ in blockedCommitted=true}
        try check(!blockedCommitted && blocked.hasPending && blockedTD.partSends==0 && blocked.status.contains("JSNOW"),
                  "preparation failure preserves resumable upload and never publishes a false ready icon")
        #if HALLOW_PE_REQUIREMENTS_TEST
        let (peSource,peRoot,peTD,peEpoch)=try fixture("import-requirements")
        let ownedPE=HallowPERequirementsProbe.fixture()
        try ownedPE.write(to:peSource.appendingPathComponent("game.exe"));peTD.maximumPartBytes=4096
        var pendingHeader=[UInt8](repeating:0,count:64)
        pendingHeader[0]=0x4d;pendingHeader[1]=0x5a
        HallowPERequirementsProbe.put(0x10080,60,4,&pendingHeader)
        try Data(pendingHeader).write(to:peSource.appendingPathComponent("pending-header.exe"))
        let pePreparationRoot=base.appendingPathComponent("pe-preparation")
        let pePreparation=HallowGamePreparationStore(root:pePreparationRoot)
        let peUpload=HallowNativeUpload(td:peTD,root:peRoot,catalogFilesRoot:peTD.cache,generation:{peEpoch.value},
            partBytes:4096,acknowledgementSeconds:0.02,pollNanoseconds:1_000_000,preparation:pePreparation)
        var importsBeforePayload=false
        peTD.afterPart={
            if let data=try? Data(contentsOf:peRoot.appendingPathComponent("upload.json")),
               let job=try? JSONDecoder().decode(HallowNativeUpload.Job.self,from:data),
               let report=try? pePreparation.snapshot(owner:42,upload:job.id),
               let req=report.files.first(where:{$0.path=="game.exe"})?.requirements {
                importsBeforePayload=req.status=="complete" && req.libraries.first?.symbols.count==2 && report.parts.isEmpty
            }
            peUpload.pauseAfterPart()
        }
        await peUpload.upload(folder:peSource) {_ in throw UploadCheck.failed("pause did not retain job")}
        try check(importsBeforePayload && peUpload.hasPending,"static requirements collected in checksum intake before payload acknowledgement")
        peTD.afterPart=nil
        var oldPEJob=try JSONSerialization.jsonObject(with:Data(contentsOf:peRoot.appendingPathComponent("upload.json"))) as! [String:Any]
        oldPEJob.removeValue(forKey:"inspections")
        try JSONSerialization.data(withJSONObject:oldPEJob).write(to:peRoot.appendingPathComponent("upload.json"),options:.atomic)
        let peResumedStore=HallowGamePreparationStore(root:pePreparationRoot)
        let peResume=HallowNativeUpload(td:peTD,root:peRoot,catalogFilesRoot:peTD.cache,generation:{peEpoch.value},
            partBytes:4096,acknowledgementSeconds:0.02,pollNanoseconds:1_000_000,preparation:peResumedStore)
        var peCommit:HallowCatalogCommit?
        await peResume.upload(folder:peSource) {peCommit=$0}
        guard let peCommit,let peReport=try peResumedStore.snapshot(owner:42,upload:peCommit.id) else {
            throw UploadCheck.failed("requirements resume: "+peResume.status)
        }
        try check(peReport.files.first(where:{$0.path=="game.exe"})?.requirements?.libraries.first?.symbols.count==2 &&
                  peTD.partSends==4 && peTD.indexSends==1 && !peResume.hasPending,
                  "legacy-header resume retains deeper requirements and confirmed original parts")
        try check(peReport.files.first(where:{$0.path=="pending-header.exe"})?.requirements==nil &&
                  peReport.files.first(where:{$0.path=="pending-header.exe"})?.format=="windows-header-pending",
                  "headers needing unsupported deeper classification do not block original upload")
        try check(!peResumedStore.readiness(peCommit).canPlay && HallowGameIntegrity.hash(ownedPE)==peReport.files.first(where:{$0.path=="game.exe"})?.sha256,
                  "requirements retain original hashes without manufacturing Play")
        #endif
        if let proofPath=ProcessInfo.processInfo.environment["HALLOW_BAKE_PROOF_ROOT"] {
            let proof=URL(fileURLWithPath:proofPath),source=proof.appendingPathComponent("source")
            try fm.createDirectory(at:source,withIntermediateDirectories:false)
            try Data(contentsOf:proof.appendingPathComponent("owned.png")).write(to:source.appendingPathComponent("texture.png"))
            try Data(contentsOf:proof.appendingPathComponent("owned.dds")).write(to:source.appendingPathComponent("texture.dds"))
            for name in ["owned-vertex.dxbc","owned-pixel.dxbc"] {
                try Data(contentsOf:proof.appendingPathComponent(name)).write(to:source.appendingPathComponent(name))
            }
            try Data([1,2,3]).write(to:source.appendingPathComponent("unknown.bin"))
            try Data().write(to:source.appendingPathComponent("empty.txt"))
            let proofTD=try UploadTelegram(cache:proof.appendingPathComponent("td-fixture"));proofTD.maximumPartBytes=128
            let proofStore=HallowGamePreparationStore(root:proof.appendingPathComponent("preparation"))
            let proofUpload=HallowNativeUpload(td:proofTD,root:proof.appendingPathComponent("upload"),catalogFilesRoot:proofTD.cache,
                generation:{1},partBytes:128,acknowledgementSeconds:0.02,pollNanoseconds:1_000_000,preparation:proofStore)
            var proofCommit:HallowCatalogCommit?
            await proofUpload.upload(folder:source) {proofCommit=$0}
            guard let commit=proofCommit,let report=try proofStore.snapshot(owner:42,upload:commit.id) else {throw UploadCheck.failed("Texture bake proof upload failed: "+proofUpload.status)}
            let jobs=try proofStore.availableBakeWork(owner:42,upload:commit.id)
            try check(jobs.count==6 && jobs.contains(where:{$0.task.format=="png"}) && jobs.contains(where:{$0.task.format=="dds-texture"}) &&
                      jobs.filter({$0.task.format=="directx-shader-container"}).count==2 &&
                      jobs.contains(where:{$0.task.format=="opaque"}) && !proofStore.readiness(commit).canPlay,
                      "actual texture and DXBC upload exports acknowledged Mac bake inputs without claiming gameplay readiness")
            let inbox=proof.appendingPathComponent("inbox");try fm.createDirectory(at:inbox,withIntermediateDirectories:false)
            let encoder=JSONEncoder();encoder.outputFormatting=[.sortedKeys]
            for job in jobs {try encoder.encode(job).write(to:inbox.appendingPathComponent(job.task.cacheKey+".json"))}
            try report.index.encoded().write(to:proof.appendingPathComponent("index.json"))
        }
        return ["tests":controls.count,"controls":controls,"stagingBoundTestBytes":4,"defaultPartBytes":128*1_048_576,
                "liveTelegram":false,"phoneUsed":false,"gameExecuted":false]
    }
}
#if HALLOW_NATIVE_SAVE_TEST
enum NativeSaveProbe {
    @MainActor static func run() async throws -> [String:Any] {
        let fm=FileManager.default,base=fm.temporaryDirectory.appendingPathComponent("native-saves-"+UUID().uuidString).resolvingSymlinksInPath()
        try fm.createDirectory(at:base,withIntermediateDirectories:false)
        defer {try? fm.removeItem(at:base)}
        var checks=[String]()
        defer {FileHandle.standardError.write(Data(("save checkpoints: "+checks.joined(separator:"; ")+"\n").utf8))}
        func check(_ yes:Bool,_ name:String) throws {guard yes else {throw UploadCheck.failed(name)};checks.append(name)}
        let profile=HallowSaveProfile.gtaV,relative="Documents/Rockstar Games/GTA V/Profiles/ABC123/SGTA50000"
        try check(profile.includes(relative) && profile.includes("Documents/Rockstar Games/GTA V/Profiles/ABC123/cfg.dat"),"GTA single-player save locations detected")
        try check(!profile.includes("Documents/Rockstar Games/GTA V/Profiles/ABC123/crash.log") && !profile.includes("Other/SGTA50000"),"unrelated files excluded")
        do {try HallowSaveProfile(id:"bad",roots:["../other"]).validate();throw UploadCheck.failed("unsafe profile accepted")}
        catch HallowSaveError.invalid {checks.append("unsafe profile rejected")}
        let home=base.appendingPathComponent("home"),source=home.appendingPathComponent(relative)
        try fm.createDirectory(at:source.deletingLastPathComponent(),withIntermediateDirectories:true)
        let first=Data((0..<131_089).map{UInt8($0%251)})
        try first.write(to:source)
        try Data().write(to:source.deletingLastPathComponent().appendingPathComponent("cfg.dat"))
        let log=source.deletingLastPathComponent().appendingPathComponent("crash.log")
        try Data("keep unrelated file".utf8).write(to:log)
        let td=try UploadTelegram(cache:base.appendingPathComponent("cache"));td.maximumPartBytes=65_536;td.allowPayloadReads=true
        let epoch=UploadEpoch(),game=HallowGameIntegrity.hash(Data("owned game identity".utf8)),root=base.appendingPathComponent("sync")
        func sync()->HallowNativeSaveSync {
            HallowNativeSaveSync(td:td,root:root,cache:td.cache,generation:{epoch.value},current:{},partBytes:65_536,
                acknowledgementSeconds:0.03,pollNanoseconds:1_000_000)
        }
        let service=sync()
        do {_=try await service.backup(home:home,game:game,owner:42,profile:profile,sessionQuiescent:{false});throw UploadCheck.failed("active save writer accepted")}
        catch HallowSaveError.changed {checks.append("capture requires stopped save writer")}
        let one=try await service.backup(home:home,game:game,owner:42,profile:profile,sessionQuiescent:{true},base:.init(parent:nil))
        try check(one.version.files.count==2 && one.version.parent==nil,"first version records regular and empty saves")
        try check(one.commit.isSaveSnapshot,"save catalog distinguished from playable games")
        try check(Data(contentsOf:source)==first && Data(contentsOf:log)==Data("keep unrelated file".utf8),"original saves and unrelated files retained")
        let discovered=try await sync().versions(game:game,owner:42,profile:profile)
        try check(discovered.count==1 && discovered[0].version==one.version,"fresh service recovers save version via native catalog")
        func invalidCatalog(_ caption:String,_ message:Int64,_ file:Int64,_ name:String)->[String:Any] {
            td.catalogs[file]=Data("{}".utf8)
            return ["id":message*1_048_576,"chat_id":42,"is_outgoing":true,
                "sender_id":["@type":"messageSenderUser","user_id":42],
                "content":["@type":"messageDocument","caption":["text":caption],
                    "document":["file_name":name,"document":["id":file,"size":2]]]]
        }
        let badGame="HALLOW-CATALOG v1 "+String(repeating:"e",count:32)+" "+String(repeating:"e",count:64)
        td.messages[badGame]=invalidCatalog(badGame,9000,9990,HallowCatalogCommit.filename)
        let gameReader=HallowSavedCatalogClient(td:{try await td.send($0)},requireCurrent:{},filesRoot:td.cache)
        let games=try await gameReader.discover(owner:42)
        try check(games.rejected==1 && games.commits.isEmpty,"save catalogs excluded from game discovery even beside a bad legacy catalog")
        let scoped=try await sync().versions(game:game,owner:42,profile:profile)
        try check(scoped.count==1,"unrelated bad game catalog cannot block game-specific save recovery")
        try check(td.savePayloadSearchHits>0,"full-text payload hits ignored before exact catalog-tag validation")
        let badSave="HALLOW-SAVES v1 "+String(game.prefix(16))+" "+String(repeating:"f",count:32)+" "+String(repeating:"f",count:64)
        td.messages[badSave]=invalidCatalog(badSave,9001,9991,HallowCatalogCommit.saveFilename)
        do {_=try await sync().versions(game:game,owner:42,profile:profile);throw UploadCheck.failed("bad target save silently ignored")}
        catch HallowSaveError.incompleteHistory {checks.append("bad catalog inside target save history still blocks unsafe recovery")}
        td.messages.removeValue(forKey:badSave)
        let count=td.partSends,unchanged=try await sync().backup(home:home,game:game,owner:42,profile:profile,sessionQuiescent:{true})
        try check(unchanged.commit.digest==one.commit.digest && td.partSends==count,"unchanged saves do not upload another version")
        let restored=base.appendingPathComponent("restored-one")
        try await sync().restore(one,profile:profile,into:restored)
        try check(Data(contentsOf:restored.appendingPathComponent(relative))==first,"verified multipart save restored at original path")
        try check(!fm.fileExists(atPath:restored.appendingPathComponent("Documents/Rockstar Games/GTA V/Profiles/ABC123/crash.log").path),"restore excludes unrelated files")
        do {try await sync().restore(one,profile:profile,into:home);throw UploadCheck.failed("existing live home overwritten")}
        catch HallowSaveError.conflict {checks.append("existing local progress never overwritten")}
        let second=Data("newer real progress".utf8);try second.write(to:source)
        let beforeStale=td.partSends
        do {_=try await sync().backup(home:home,game:game,owner:42,profile:profile,sessionQuiescent:{true},base:.init(parent:nil));throw UploadCheck.failed("stale game session silently rebased")}
        catch HallowSaveError.conflict {checks.append("session based on no cloud head cannot overwrite existing progress")}
        try check(td.partSends==beforeStale && Data(contentsOf:source)==second,"stale session sends no payload and keeps local progress")
        let two=try await sync().backup(home:home,game:game,owner:42,profile:profile,sessionQuiescent:{true},base:.init(parent:one.commit.digest))
        try check(two.version.parent==one.commit.digest && two.version.id != one.version.id,"changed saves append linked immutable version")
        let history=try await sync().versions(game:game,owner:42,profile:profile)
        try check(try HallowSaveRecord.head(history)?.commit.digest==two.commit.digest,"history selects unique descendant without timestamps")
        try check(Data(contentsOf:source)==second,"backup leaves newer local progress intact")
        let cleanNewHome=base.appendingPathComponent("clean-older-follows-cloud"),beforeResumeSends=td.partSends
        let cleanResume=try await sync().resume(home:restored,game:game,owner:42,profile:profile,base:.init(parent:one.commit.digest),
            replacement:cleanNewHome,sessionQuiescent:{true})
        try check(cleanResume.restored && cleanResume.home==cleanNewHome && cleanResume.parent==two.commit.digest &&
                  Data(contentsOf:cleanNewHome.appendingPathComponent(relative))==second,
                  "unchanged older local save follows verified newer cloud state into a fresh home")
        try check(Data(contentsOf:restored.appendingPathComponent(relative))==first && td.partSends==beforeResumeSends,
                  "following cloud keeps the older home and sends no replacement version")
        let identicalResume=try await sync().resume(home:home,game:game,owner:42,profile:profile,base:.init(parent:one.commit.digest),
            replacement:base.appendingPathComponent("unused-identical"),sessionQuiescent:{true})
        try check(!identicalResume.restored && identicalResume.home==home && identicalResume.parent==two.commit.digest,
                  "identical already-acknowledged bytes recover a stale local parent without rewriting progress")
        let dirtyOld=Data("unsynced progress from older session".utf8)
        try dirtyOld.write(to:restored.appendingPathComponent(relative))
        let refusedHome=base.appendingPathComponent("dirty-must-not-restore")
        do {_=try await sync().resume(home:restored,game:game,owner:42,profile:profile,base:.init(parent:one.commit.digest),
            replacement:refusedHome,sessionQuiescent:{true});throw UploadCheck.failed("divergent older local save discarded")}
        catch HallowSaveError.conflict {checks.append("divergent older local progress stays an explicit conflict")}
        try check(Data(contentsOf:restored.appendingPathComponent(relative))==dirtyOld && !fm.fileExists(atPath:refusedHome.path) && td.partSends==beforeResumeSends,
                  "rejected reconciliation preserves local and cloud bytes without new payloads")
        let emptyLocal=base.appendingPathComponent("empty-local"),emptyRestored=base.appendingPathComponent("empty-restored")
        try fm.createDirectory(at:emptyLocal,withIntermediateDirectories:false)
        let emptyResume=try await sync().resume(home:emptyLocal,game:game,owner:42,profile:profile,base:.init(parent:two.commit.digest),
            replacement:emptyRestored,sessionQuiescent:{true})
        try check(emptyResume.restored && Data(contentsOf:emptyRestored.appendingPathComponent(relative))==second,
                  "empty local save home restores the acknowledged cloud save instead of starting over")
        do {_=try await sync().resume(home:home,game:game,owner:42,profile:profile,base:.init(parent:two.commit.digest),
            replacement:base.appendingPathComponent("active-must-not-restore"),sessionQuiescent:{false});throw UploadCheck.failed("active writer reconciled")}
        catch HallowSaveError.changed {checks.append("save reconciliation requires a stopped game writer")}
        do {_=try await sync().backup(home:home,game:game,owner:42,profile:profile,sessionQuiescent:{true},base:.init(parent:one.commit.digest));throw UploadCheck.failed("older cloud parent silently rebased")}
        catch HallowSaveError.conflict {checks.append("older restored session cannot claim a newer cloud parent")}
        let originalVersion=base.appendingPathComponent("restored-old-version")
        try await sync().restore(one,profile:profile,into:originalVersion)
        try check(Data(contentsOf:originalVersion.appendingPathComponent(relative))==first,"older save version remains recoverable")
        let third=Data("pending upload progress".utf8);try third.write(to:source);td.failCatalog=true
        do {_=try await sync().backup(home:home,game:game,owner:42,profile:profile,sessionQuiescent:{true},base:.init(parent:two.commit.digest));throw UploadCheck.failed("outage acknowledged")}
        catch HallowSaveError.pending {checks.append("unacknowledged save stays pending")}
        let pendingCount=td.partSends;td.failCatalog=false
        let three=try await sync().backup(home:home,game:game,owner:42,profile:profile,sessionQuiescent:{true},base:.init(parent:two.commit.digest))
        try check(td.partSends==pendingCount && three.version.parent==two.commit.digest,"fresh object resumes acknowledged parts without duplicate payload")
        let thirdHome=base.appendingPathComponent("restored-after-outage")
        try await sync().restore(three,profile:profile,into:thirdHome)
        try check(Data(contentsOf:thirdHome.appendingPathComponent(relative))==third,"pending version restores exact progress after retry")
        let recoveredPack=root.appendingPathComponent("42-\(game)/Save-"+String(game.prefix(16)))
        let recoveredVersion=try HallowSaveFiles.capture(home:home,profile:profile,owner:42,game:game,parent:two.commit.digest,into:recoveredPack)
        try check(recoveredVersion.files==three.version.files,"acknowledgement recovery retains exact saved payload")
        try three.version.data().write(to:recoveredPack.appendingPathComponent(HallowSaveVersion.filename),options:.atomic)
        let acknowledgedCount=td.partSends
        let recovered=try await sync().backup(home:home,game:game,owner:42,profile:profile,sessionQuiescent:{true},base:.init(parent:two.commit.digest))
        try check(recovered.commit.digest==three.commit.digest && td.partSends==acknowledgedCount,
                  "same already-acknowledged version resumes with its original session parent")
        let branchVersion=HallowSaveVersion(schema:one.version.schema,owner:42,game:game,id:String(repeating:"b",count:32),profile:profile.id,parent:one.commit.digest,files:two.version.files)
        let branchCommit=try HallowCatalogCommit(inventory:two.commit.inventory.canonical,owner:42,uploadID:String(repeating:"b",count:32),integrity:two.commit.integrity)
        let branch=HallowSaveRecord(version:branchVersion,commit:branchCommit)
        do {_=try HallowSaveRecord.head([one,two,branch]);throw UploadCheck.failed("concurrent branch silently chosen")}
        catch HallowSaveError.conflict {checks.append("two-device save branches require resolution")}
        do {_=try HallowSaveRecord.head([two]);throw UploadCheck.failed("missing parent ignored")}
        catch HallowSaveError.incompleteHistory {checks.append("incomplete history never treated as newest")}
        td.corruptPayloadReads=true
        do {try await sync().restore(two,profile:profile,into:base.appendingPathComponent("bad-restore"));throw UploadCheck.failed("corrupt metadata accepted")}
        catch is HallowSavedCatalogError {checks.append("corrupted save metadata rejected")}
        td.corruptPayloadReads=false
        do {_=try await sync().versions(game:game,owner:99,profile:profile);throw UploadCheck.failed("other account accepted")}
        catch HallowSavedCatalogError.wrongAccount {checks.append("save history bound to existing account")}
        let emptyHome=base.appendingPathComponent("empty-home");try fm.createDirectory(at:emptyHome,withIntermediateDirectories:false)
        do {_=try await sync().backup(home:emptyHome,game:HallowGameIntegrity.hash(Data("other game".utf8)),owner:42,profile:profile,sessionQuiescent:{true});throw UploadCheck.failed("empty source replaced backup")}
        catch HallowSaveError.noSaves {checks.append("no saves does not erase existing history")}
        let symlinkHome=base.appendingPathComponent("symlink-home"),linkRoot=symlinkHome.appendingPathComponent("Documents/Rockstar Games/GTA V")
        try fm.createDirectory(at:linkRoot,withIntermediateDirectories:true)
        try fm.createSymbolicLink(at:linkRoot.appendingPathComponent("Profiles"),withDestinationURL:source.deletingLastPathComponent())
        do {_=try HallowSaveFiles.capture(home:symlinkHome,profile:profile,owner:42,game:game,parent:nil,into:base.appendingPathComponent("unsafe-copy"));throw UploadCheck.failed("symlink followed")}
        catch HallowSaveError.invalid {checks.append("save directory symlink rejected")}
        return ["tests":checks.count,"controls":checks,"liveTelegram":false,"phoneUsed":false,"gameExecuted":false,
                "sourcePayloadBytes":first.count,"versions":3]
    }
}
#endif
#if HALLOW_NATIVE_UPLOAD_TEST && !HALLOW_PE_REQUIREMENTS_TEST
@main enum NativeUploadMain {
    @MainActor static func main() async throws {
        var result=try await NativeUploadProbe.run()
        #if HALLOW_NATIVE_SAVE_TEST
        result["saveSync"]=try await NativeSaveProbe.run()
        #endif
        print(String(data:try JSONSerialization.data(withJSONObject:result,options:[.sortedKeys]),encoding:.utf8)!)
    }
}
#endif
#endif
