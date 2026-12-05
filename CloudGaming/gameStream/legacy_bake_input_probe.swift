// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

private enum Check:Error {case failed(String),account}
@MainActor private final class Telegram {
    var owner:Int64=42,wrongSender=false,forwarded=false,incomplete=false,wrongSize=false
    var calls=[String:Int](),messages=[Int64:[String:Any]](),files=[Int64:URL]()
    let cache:URL
    init(cache:URL) {self.cache=cache}
    func send(_ request:[String:Any]) throws -> [String:Any] {
        let method=request["@type"] as! String;calls[method,default:0]+=1
        switch method {
        case "getMe":return ["id":owner]
        case "createPrivateChat":return ["id":owner,"type":["@type":"chatTypePrivate","user_id":owner]]
        case "getMessages":return ["messages":try (request["message_ids"] as! [Int64]).map {id -> [String:Any] in
            guard var message=messages[id] else {throw Check.failed("missing message")}
            if wrongSender {message["sender_id"]=["@type":"messageSenderUser","user_id":99]}
            if forwarded {message["forward_info"]=["origin":"other"]}
            return message
        }]
        case "downloadFile":
            let id=(request["file_id"] as! NSNumber).int64Value,url=files[id]!
            let size=try url.resourceValues(forKeys:[.fileSizeKey]).fileSize!
            return ["id":id,"size":size+(wrongSize ? 1:0),"local":["path":url.path,"is_downloading_completed": !incomplete]]
        default:throw Check.failed("unexpected method "+method)
        }
    }
}

@main enum LegacyBakeInputProbe {
    @MainActor static func main() async throws {
        let fm=FileManager.default,root=fm.temporaryDirectory.appendingPathComponent("legacy-bake-"+UUID().uuidString).resolvingSymlinksInPath()
        try fm.createDirectory(at:root,withIntermediateDirectories:false)
        defer {try? fm.removeItem(at:root)}
        let cache=root.appendingPathComponent("cache");try fm.createDirectory(at:cache,withIntermediateDirectories:false)
        let td=Telegram(cache:cache),payload=Data((0..<131_089).map{UInt8($0%251)}),launcher=Data("owned launcher input".utf8)
        var next:Int64=1,files=[HallowSavedUpload.File](),checks=[String](),current=true
        func check(_ name:String,_ yes:Bool) throws {guard yes else {throw Check.failed(name)};checks.append(name)}
        // An owned RPF7 fixture with one empty root, plus declared-unused tail
        // bytes. Recovery preserves original bytes; archive interpretation is
        // checked independently by the real Mac reader.
        var rpf=Data()
        for value:UInt32 in [0x52504637,1,16,0x4E45504F,0,0x7FFFFF00,1,0] {
            var little=value.littleEndian;withUnsafeBytes(of:&little){rpf.append(contentsOf:$0)}
        }
        rpf.append(Data(repeating:0,count:512-rpf.count))
        let archive=rpf+Data((0..<131_089).map{UInt8($0%251)})
        for (index,pair) in [("GTA5.exe",payload),("PlayGTAV.exe",launcher),("common.rpf",rpf),("x64a.rpf",archive)].enumerated() {
            var parts=[HallowSavedUpload.Part](),offset=0
            while offset<pair.1.count {
                let end=min(offset+65_540,pair.1.count),bytes=pair.1.subdata(in:offset..<end),message=next*1_048_576,id=next+100;next+=1
                let path=cache.appendingPathComponent("part-\(id)");try bytes.write(to:path);td.files[id]=path
                let caption="PC Games GTA5 \(pair.0) part \(parts.count+1) bytes \(offset)-\(end)"
                td.messages[message]=["id":message,"chat_id":42,"is_outgoing":true,
                    "sender_id":["@type":"messageSenderUser","user_id":42],
                    "content":["@type":"messageDocument","caption":["text":caption],
                        "document":["document":["id":id,"size":bytes.count]]]]
                parts.append(.init(offset:Int64(offset),size:Int64(bytes.count),message:message));offset=end
            }
            files.append(.init(index:UInt32(index),path:pair.0,size:Int64(pair.1.count),parts:parts))
        }
        let inventory=HallowSavedUpload(version:1,game:"GTA5",chat:42,files:files)
        let commit=try HallowCatalogCommit(inventory:JSONEncoder().encode(inventory),owner:42)
        let client=HallowSavedCatalogClient(td:{try td.send($0)},requireCurrent:{guard current else {throw Check.account}},filesRoot:cache)
        try await client.verifyAvailability(commit)
        try check("all legacy documents authenticated without payload reads",td.calls["downloadFile",default:0]==0)
        let paths=["GTA5.exe","PlayGTAV.exe"],output=root.appendingPathComponent("ready")
        let receipt=try await HallowLegacyBakeInput.recover(commit,paths:paths,client:client,into:output,current:{guard current else {throw Check.account}})
        try check("whole multipart executable recovered byte for byte",try Data(contentsOf:output.appendingPathComponent(paths[0]))==payload)
        try check("whole selected launcher recovered byte for byte",try Data(contentsOf:output.appendingPathComponent(paths[1]))==launcher)
        try check("observed hashes bind all current original bytes",receipt.files[0].sha256==HallowGameIntegrity.hash(payload) && receipt.files[1].sha256==HallowGameIntegrity.hash(launcher))
        try check("legacy observation cannot claim prior checksums or Play",!receipt.preexistingContentChecksums && !receipt.canPlay && !receipt.gameExecuted)
        try check("one actual document download per selected part",td.calls["downloadFile"]==files.filter{paths.contains($0.path)}.reduce(0,{$0+$1.parts.count}))
        let stored=try JSONDecoder().decode(HallowLegacyBakeInput.Receipt.self,from:Data(contentsOf:output.appendingPathComponent("bake-input.json")))
        try check("atomic result retains exact inventory/catalog/input receipt",stored==receipt && receipt.catalogSHA256==commit.digest)
        func reject(_ name:String,_ operation:() async throws -> Void) async throws {
            do {try await operation()}catch {checks.append(name);return}
            throw Check.failed(name)
        }
        let before=td.calls["downloadFile",default:0]
        try await reject("published input never overwritten") {_ = try await HallowLegacyBakeInput.recover(commit,paths:paths,client:client,into:output,current:{})}
        try check("existing destination causes no payload transfer",before==td.calls["downloadFile",default:0])
        td.wrongSender=true
        try await reject("foreign sender rejected during availability") {try await client.verifyAvailability(commit)}
        try await reject("foreign sender cannot supply baker bytes") {_ = try await HallowLegacyBakeInput.recover(commit,paths:paths,client:client,into:root.appendingPathComponent("sender"),current:{})}
        td.wrongSender=false;td.forwarded=true
        try await reject("forwarded metadata cannot stand in for owned upload") {try await client.verifyAvailability(commit)}
        td.forwarded=false;td.owner=99
        try await reject("account switch stops original byte intake") {_ = try await HallowLegacyBakeInput.recover(commit,paths:paths,client:client,into:root.appendingPathComponent("account"),current:{})}
        td.owner=42;td.incomplete=true
        try await reject("unfinished file rejected without publishing") {_ = try await HallowLegacyBakeInput.recover(commit,paths:paths,client:client,into:root.appendingPathComponent("short"),current:{})}
        td.incomplete=false;td.wrongSize=true
        try await reject("wrong remote file length rejected") {_ = try await HallowLegacyBakeInput.recover(commit,paths:paths,client:client,into:root.appendingPathComponent("size"),current:{})}
        td.wrongSize=false
        try await reject("cancelled generation removes only new staging") {
            _ = try await HallowLegacyBakeInput.recover(commit,paths:paths,client:client,into:root.appendingPathComponent("cancel"),current:{guard current else {throw Check.account}}) {_,_ in current=false}
        }
        current=true
        try check("rejections keep originals and no partial playable directory",try Data(contentsOf:output.appendingPathComponent(paths[0]))==payload && !fm.fileExists(atPath:root.appendingPathComponent("cancel").path) &&
            !(try fm.contentsOfDirectory(atPath:root.path)).contains(where:{$0.hasPrefix(".bake-input-")}))
        try await reject("duplicate selection rejected before source reads") {_ = try await HallowLegacyBakeInput.recover(commit,paths:[paths[0],paths[0]],client:client,into:root.appendingPathComponent("duplicate"),current:{})}
        var large=files;large[0] = .init(index:0,path:paths[0],size:HallowLegacyBakeInput.maximumFileBytes+1,
            parts:[.init(offset:0,size:HallowLegacyBakeInput.maximumFileBytes+1,message:1_048_576)])
        let oversized=try HallowCatalogCommit(inventory:JSONEncoder().encode(HallowSavedUpload(version:1,game:"GTA5",chat:42,files:large)),owner:42)
        let limitBefore=td.calls["getMe",default:0]
        try await reject("oversized executable rejected before a Telegram call") {_ = try await HallowLegacyBakeInput.recover(oversized,paths:paths,client:client,into:root.appendingPathComponent("large"),current:{})}
        try check("limits do not trigger remote requests",td.calls["getMe",default:0]==limitBefore)
        try check("no upload or message mutation method was called",Set(td.calls.keys).isSubset(of:["getMe","createPrivateChat","getMessages","downloadFile"]))
        let assetPaths=["common.rpf","x64a.rpf"],assetOutput=root.appendingPathComponent("assets-ready")
        let assetReceipt=try await HallowLegacyBakeInput.recover(commit,paths:assetPaths,client:client,into:assetOutput,current:{guard current else {throw Check.account}})
        try check("selected base archive input preserves single and multipart bytes",
            try Data(contentsOf:assetOutput.appendingPathComponent(assetPaths[0]))==rpf && Data(contentsOf:assetOutput.appendingPathComponent(assetPaths[1]))==archive)
        try check("archive result binds actual original names sizes and computed hashes",
            assetReceipt.files.map{$0.path}==assetPaths && assetReceipt.files.map{$0.bytes}==[Int64(rpf.count),Int64(archive.count)] &&
            assetReceipt.files.map{$0.sha256}==[HallowGameIntegrity.hash(rpf),HallowGameIntegrity.hash(archive)])
        try check("archive recovery retains original code result and cannot enable Play",
            try Data(contentsOf:output.appendingPathComponent(paths[0]))==payload && !assetReceipt.canPlay && !assetReceipt.gameExecuted && !assetReceipt.preexistingContentChecksums)
        let result:[String:Any] = ["tests":checks.count,"controls":checks,"liveTelegram":false,"phoneUsed":false,"gameExecuted":false]
        print(String(data:try JSONSerialization.data(withJSONObject:result,options:[.sortedKeys]),encoding:.utf8)!)
    }
}
