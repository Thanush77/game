// SPDX-License-Identifier: GPL-3.0-or-later
// In-process protocol/filesystem controls only. No account or game operations.
import Foundation

private enum ProbeFailure:Error {case check(String)}
private func require(_ condition:Bool,_ text:String) throws {if !condition {throw ProbeFailure.check(text)}}
private func native(parts:Int=3) throws -> Data {
    let pieces=(0..<parts).map { ["offset":$0,"size":1,"message":(11+$0)*1_048_576] }
    return try JSONSerialization.data(withJSONObject:["version":1,"game":"FixtureGame","chat":42,"files":[
        ["index":0,"path":"données/世界😀.rpf","size":parts,"parts":pieces],
        ["index":1,"path":"empty","size":0,"parts":[]]]])
}
private func catalogMessage(_ commit:HallowCatalogCommit,file:Int64,message:Int64=80*1_048_576) -> [String:Any] {
    ["id":message,"chat_id":commit.owner,"is_outgoing":true,"sender_id":["@type":"messageSenderUser","user_id":commit.owner],
     "content":["@type":"messageDocument","caption":["text":commit.caption],
        "document":["file_name":HallowCatalogCommit.filename,"document":["id":file,"size":commit.data.count]]]]
}
private actor TelegramFixture {
    var owner:Int64=42,sends=0,searches=0,metadataReads=0,savedChatKnown=false,wrongChat=false
    var sourceBatches=[Int](),sourceMessages=[Int64:[String:Any]](),catalogs=[[String:Any]](),data=[Int64:Data]()
    var wrongCaption=false,wrongSize=false,switchAfterSources=false,ack=true,corruptRead=false,pages:[[String:Any]]?
    let commit:HallowCatalogCommit
    init(_ commit:HallowCatalogCommit) {
        self.commit=commit
        for entry in commit.inventory.entries {sourceMessages[entry.message]=["id":entry.message,"chat_id":42,"is_outgoing":true,
            "content":["@type":"messageDocument","caption":["text":entry.caption],"document":["document":["size":entry.size]]]]}
    }
    func configure(owner:Int64=42,wrongCaption:Bool=false,wrongSize:Bool=false,switchAfterSources:Bool=false,ack:Bool=true,corruptRead:Bool=false,wrongChat:Bool=false) {
        self.owner=owner;self.wrongCaption=wrongCaption;self.wrongSize=wrongSize;self.switchAfterSources=switchAfterSources;self.ack=ack;self.corruptRead=corruptRead
        self.wrongChat=wrongChat
    }
    func seed(_ values:[HallowCatalogCommit]) {
        catalogs=[];data=[:]
        for (i,value) in values.enumerated() {let file=Int64(500+i);catalogs.append(catalogMessage(value,file:file,message:Int64(80+i)*1_048_576));data[file]=value.data}
    }
    func setPages(_ value:[[String:Any]]) {pages=value}
    func read(_ file:Int64,_ size:Int) async throws -> Data {
        guard let bytes=data[file],file>=500 else {throw ProbeFailure.check("attempt to download game content")}
        metadataReads+=1
        return corruptRead ? Data(repeating:120,count:size):bytes
    }
    func send(_ request:[String:Any]) async throws -> [String:Any] {
        switch request["@type"] as? String {
        case "getMe":return ["id":owner]
        case "createPrivateChat":
            guard (request["user_id"] as? NSNumber)?.int64Value==owner,request["force"] as? Bool==false else {throw ProbeFailure.check("wrong saved chat request")}
            savedChatKnown = !wrongChat
            let id=wrongChat ? Int64(99):owner
            return ["id":id,"type":["@type":"chatTypePrivate","user_id":id]]
        case "getMessages":
            guard savedChatKnown,(request["chat_id"] as? NSNumber)?.int64Value==42,let ids=request["message_ids"] as? [Int64],ids.count<=100 else {throw ProbeFailure.check("wrong source scope")}
            sourceBatches.append(ids.count)
            var replies=ids.reversed().compactMap {sourceMessages[$0]}
            if wrongCaption || wrongSize {
                var m=replies[0],content=m["content"] as! [String:Any]
                if wrongCaption {content["caption"]=["text":"different upload"]}
                if wrongSize {content["document"]=["document":["size":99]]}
                m["content"]=content;replies[0]=m
            }
            if switchAfterSources {owner=99}
            return ["messages":replies]
        case "searchChatMessages":
            guard savedChatKnown,(request["chat_id"] as? NSNumber)?.int64Value==42,(request["limit"] as? Int)==20,
                  (request["filter"] as? [String:String])?["@type"]=="searchMessagesFilterDocument" else {throw ProbeFailure.check("invalid search scope")}
            searches+=1
            if let pages {return pages[min(searches-1,pages.count-1)]}
            var values=catalogs
            if !ack {for i in values.indices {values[i]["sending_state"]=["@type":"messageSendingStatePending"]}}
            return ["messages":values,"next_from_message_id":0]
        case "sendMessage":
            guard savedChatKnown,(request["chat_id"] as? NSNumber)?.int64Value==42,
                  let options=request["options"] as? [String:Any],options["allow_paid_broadcast"] as? Bool==false,
                  (options["paid_message_star_count"] as? NSNumber)?.intValue==0,
                  let content=request["input_message_content"] as? [String:Any],content["@type"] as? String=="inputMessageDocument",
                  (content["caption"] as? [String:String])?["text"]==commit.caption,
                  let wrapper=content["document"] as? [String:Any],wrapper["@type"] as? String=="inputDocument",
                  let file=wrapper["document"] as? [String:String],file["@type"]=="inputFileLocal",let path=file["path"] else {throw ProbeFailure.check("wrong publication request")}
            let bytes=try Data(contentsOf:URL(fileURLWithPath:path));try require(bytes==commit.data,"wrong metadata uploaded")
            sends+=1;catalogs=[catalogMessage(commit,file:500)];data[500]=bytes
            return ["id":-1,"sending_state":["@type":"messageSendingStatePending"]]
        default:throw ProbeFailure.check("unexpected or game-payload operation")
        }
    }
}
@main private struct CatalogProbe {
    @MainActor static func client(_ fixture:TelegramFixture,root:URL,check:@escaping () throws -> Void={}) -> HallowSavedCatalogClient {
        HallowSavedCatalogClient(td:{try await fixture.send($0)},requireCurrent:check,stagingRoot:root,
            readDocument:{try await fixture.read($0,$1)})
    }
    @MainActor static func refused(_ operation:() async throws -> Void) async throws {
        var rejected=false;do {try await operation()} catch {rejected=true};try require(rejected,"expected refusal")
    }
    @MainActor static func run() async throws -> [String:Any] {
        var tests=[String]()
        let root=FileManager.default.temporaryDirectory.appendingPathComponent("hallow-catalog-probe-"+UUID().uuidString)
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:false);defer {try? FileManager.default.removeItem(at:root)}
        let commit=try HallowCatalogCommit(inventory:native(),owner:42)
        let round=try HallowCatalogCommit(data:commit.data,owner:42)
        try require(round.data==commit.data && round.inventory.entries.count==3 && round.inventory.total==3,"roundtrip")
        let again=try HallowCatalogCommit(inventory:native(),owner:42)
        try require(again.id==commit.id && again.data==commit.data,"retry identity")
        tests.append("canonical Unicode roundtrip and idempotent identity")
        for mode in 0..<5 {
            var object=try JSONSerialization.jsonObject(with:commit.data) as! [String:String]
            switch mode {case 0:object["owner"]="99";case 1:object["schema"]="unknown";case 2:object["extra"]="field";case 3:object["inventory_sha256"]=String(repeating:"a",count:64);default:object["inventory_b64"]="invalid"}
            let data=try JSONSerialization.data(withJSONObject:object)
            try await refused {_=try HallowCatalogCommit(data:data,owner:42)}
        }
        try await refused {_=try HallowCatalogCommit(data:Data(" ".utf8)+commit.data,owner:42)}
        tests.append("wrong account unknown schema tampering and noncanonical body rejected")
        let td=TelegramFixture(commit),api=client(td,root:root)
        let id=try await api.publish(commit,timeout:0.1,pollNanoseconds:1_000_000)
        try require(id==80*1_048_576,"pending send incorrectly acknowledged")
        _=try await api.publish(commit,timeout:0.1,pollNanoseconds:1_000_000)
        let sends=await td.sends;try require(sends==1,"retry duplicate send")
        tests.append("publication server readback and idempotent retry")
        let freshTD=TelegramFixture(commit);await freshTD.seed([commit])
        let fresh=try await client(freshTD,root:root).discover(owner:42)
        try require(fresh.commits.count==1 && fresh.commits[0].data==commit.data && !fresh.truncated,"fresh recovery")
        tests.append("fresh client recovers upload without game bytes")
        let otherChat=TelegramFixture(commit);await otherChat.configure(wrongChat:true)
        try await refused {_=try await client(otherChat,root:root).discover(owner:42)}
        let otherSearches=await otherChat.searches;try require(otherSearches==0,"wrong Saved Messages chat searched")
        tests.append("fresh login initializes exact Saved Messages chat before any search")
        for mode in 0..<3 {
            let bad=TelegramFixture(commit)
            await bad.configure(wrongCaption:mode==0,wrongSize:mode==1,switchAfterSources:mode==2)
            try await refused {_=try await client(bad,root:root).publish(commit,timeout:0.02,pollNanoseconds:1_000_000)}
            let count=await bad.sends;try require(count==0,"source/account failure sent metadata")
        }
        tests.append("wrong caption size and account switch precede writes")
        let pending=TelegramFixture(commit);await pending.configure(ack:false)
        try await refused {_=try await client(pending,root:root).publish(commit,timeout:0.015,pollNanoseconds:1_000_000)}
        tests.append("pending send never counts as a durable commit")
        try await refused {_=try await client(pending,root:root).publish(commit,timeout:0.015,pollNanoseconds:1_000_000)}
        let pendingSends=await pending.sends;try require(pendingSends==1,"pending retry duplicated metadata")
        await pending.configure(ack:true)
        _=try await client(pending,root:root).publish(commit,timeout:0.1,pollNanoseconds:1_000_000)
        tests.append("pending metadata retains one stable source and acknowledgement cleans it")
        let corrupt=TelegramFixture(commit);await corrupt.seed([commit]);await corrupt.configure(corruptRead:true)
        try await refused {_=try await client(corrupt,root:root).publish(commit,timeout:0.02,pollNanoseconds:1_000_000)}
        let corruptSends=await corrupt.sends;try require(corruptSends==0,"corrupt existing acknowledgement caused write")
        tests.append("forged caption with corrupt body cannot acknowledge publication")
        let cancelled=TelegramFixture(commit)
        try await refused {_=try await client(cancelled,root:root,check:{throw CancellationError()}).publish(commit)}
        let cancelledSends=await cancelled.sends;try require(cancelledSends==0,"cancel wrote metadata")
        tests.append("cancelled generation does not write")
        let big=try HallowCatalogCommit(inventory:native(parts:202),owner:42),large=TelegramFixture(try HallowCatalogCommit(inventory:native(parts:202),owner:42))
        _=try await client(large,root:root).publish(big,timeout:0.1,pollNanoseconds:1_000_000)
        let batches=await large.sourceBatches;try require(batches==[100,100,2],"part metadata not bounded/batched")
        tests.append("202 exact sources validated in 100 100 2 batches")
        let collisionA=try HallowCatalogCommit(inventory:native(),owner:42,uploadID:String(repeating:"a",count:32))
        let collisionB=try HallowCatalogCommit(inventory:native(parts:4),owner:42,uploadID:String(repeating:"a",count:32))
        let selected=try HallowCatalogCommit.select([collisionA,collisionA,collisionB,commit])
        try require(selected.commits.count==1 && selected.conflicts==1,"conflicting inventories merged")
        let duplicates=TelegramFixture(commit);await duplicates.seed([commit,commit])
        let duplicateSnapshot=try await client(duplicates,root:root).discover(owner:42)
        try require(duplicateSnapshot.commits.count==1,"duplicate catalog rows")
        tests.append("duplicates collapse conflicts never merge")
        let wrong=TelegramFixture(commit);await wrong.seed([commit]);await wrong.configure(wrongSize:true)
        let snapshot=try await client(wrong,root:root).discover(owner:42)
        try require(snapshot.commits.isEmpty && snapshot.rejected==1,"stale source shown as complete")
        tests.append("stale source prevents complete recovered icon")
        let cursor=TelegramFixture(commit);await cursor.setPages([["messages":[],"next_from_message_id":90*1_048_576]])
        try await refused {_=try await client(cursor,root:root).discover(owner:42)}
        tests.append("nonprogressing search cursor rejected")
        // Exercise the real bounded local-reader path, not an injected byte reader.
        let cache=root.appendingPathComponent("files");try FileManager.default.createDirectory(at:cache,withIntermediateDirectories:false)
        let path=cache.appendingPathComponent("catalog.json");try commit.data.write(to:path)
        let reader=HallowSavedCatalogClient(td:{request in
            if request["@type"] as? String=="downloadFile" {return ["id":500,"size":commit.data.count,"local":["path":path.path,"is_downloading_completed":true]]}
            return try await td.send(request)
        },requireCurrent:{},filesRoot:cache,stagingRoot:root.appendingPathComponent("staging"))
        let local=try await reader.discover(owner:42);try require(local.commits.count==1,"real bounded reader")
        let outside=root.appendingPathComponent("outside.json");try commit.data.write(to:outside)
        try FileManager.default.removeItem(at:path);try FileManager.default.createSymbolicLink(at:path,withDestinationURL:outside)
        let refusedPath=try await reader.discover(owner:42);try require(refusedPath.commits.isEmpty && refusedPath.rejected==1,"symlink escape")
        tests.append("actual local reader accepts bounded metadata and rejects symlink escape")
        try require((try FileManager.default.contentsOfDirectory(at:root,includingPropertiesForKeys:nil)).allSatisfy { ["files","outside.json"].contains($0.lastPathComponent) },"publication staging leaked")
        tests.append("metadata staging cleaned after successful acknowledgements")
        return ["status":"PASS_CATALOG_CONTROLS_ONLY","tests":tests.count,"cases":tests,"gameBytesDownloaded":0,"liveTelegram":false,"gameExecuted":false]
    }
    @MainActor static func main() async throws {
        let args=Array(CommandLine.arguments.dropFirst())
        if args.count==2,args[0]=="--vectors" {
            let directory=URL(fileURLWithPath:args[1]);let inputs=try JSONSerialization.jsonObject(with:Data(contentsOf:directory.appendingPathComponent("python-vectors.json"))) as! [[String:Any]]
            var outputs=[[String:Any]]()
            for input in inputs {
                let data=Data(base64Encoded:input["inventory_b64"] as! String)!,owner=(input["owner"] as! NSNumber).int64Value
                let commit=try HallowCatalogCommit(inventory:data,owner:owner,uploadID:input["upload"] as? String)
                try require(commit.data.base64EncodedString()==input["commit_b64"] as! String,"Python Swift wire mismatch")
                _=try HallowCatalogCommit(data:commit.data,owner:owner)
                outputs.append(["commit_b64":commit.data.base64EncodedString(),"owner":owner,"digest":commit.digest])
            }
            try JSONSerialization.data(withJSONObject:outputs,options:.sortedKeys).write(to:directory.appendingPathComponent("swift-vectors.json"))
            print("{\"crossLanguageVectors\":\(outputs.count),\"passed\":true}");return
        }
        if args.count==1 {
            let handle=try FileHandle(forReadingFrom:URL(fileURLWithPath:args[0]));defer {try? handle.close()}
            let data=try handle.read(upToCount:HallowCatalogCommit.maximumInventory+1) ?? Data()
            let value=try JSONDecoder().decode(HallowSavedUpload.self,from:data)
            let commit=try HallowCatalogCommit(inventory:data,owner:value.chat)
            _=try HallowCatalogCommit(data:commit.data,owner:value.chat)
            let summary:[String:Any]=["status":"PASS_EXISTING_METADATA_OFFLINE","files":value.files.count,"parts":commit.inventory.entries.count,"bytes":commit.inventory.total,"commitBytes":commit.data.count,"gameBytesRead":0,"telegramContacted":false]
            print(String(data:try JSONSerialization.data(withJSONObject:summary,options:.sortedKeys),encoding:.utf8)!);return
        }
        let result=try await run();print(String(data:try JSONSerialization.data(withJSONObject:result,options:.sortedKeys),encoding:.utf8)!)
    }
}
