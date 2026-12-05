// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_CLOUD_MODEL_TEST
import Foundation
private enum UploadProbeError:Error { case check }
private actor UploadServiceFixture:HallowCloudTransport {
    let plan:HallowCloudUploadPlan
    var missing:Set<HallowCloudUploadStatus.Part>
    var writes=0, wrongSource=false, unknownPart=false
    init(_ plan:HallowCloudUploadPlan) { self.plan=plan;missing=Set(plan.entries.map(\.key)) }
    func accept(_ entry:HallowCloudUploadPlan.Entry) { missing.remove(entry.key) }
    func configure(wrongSource:Bool=false,unknownPart:Bool=false) { self.wrongSource=wrongSource;self.unknownPart=unknownPart }
    func request(_ method:String,path:String,body:Data?) async throws -> Data {
        if method=="POST" {
            guard path=="/v1/games/FixtureGame/handoff",body==plan.body else { throw UploadProbeError.check }
            writes+=1
        } else { guard method=="GET",path=="/v1/games/FixtureGame" else { throw UploadProbeError.check } }
        var parts=missing.map { ["path":$0.path,"offset":$0.offset,"size":$0.size] as [String:Any] }
        if unknownPart { parts.append(["path":"other.exe","offset":0,"size":1]) }
        return try JSONSerialization.data(withJSONObject:["game":plan.game,"bytes":plan.total,
            "digest":String(repeating:"a",count:64),"source_sha256":wrongSource ? String(repeating:"b",count:64):plan.sourceSHA256,
            "parts_missing":parts])
    }
}
private actor UploadTelegramFixture {
    let plan:HallowCloudUploadPlan, service:UploadServiceFixture
    var forwards=[Int64](),owner:Int64=42, wrongCaption=false, wrongSize=false, forwardable=true, ack=true, failAt=0, cancelAtRead=false
    init(_ plan:HallowCloudUploadPlan,_ service:UploadServiceFixture) { self.plan=plan;self.service=service }
    func configure(owner:Int64=42,wrongCaption:Bool=false,wrongSize:Bool=false,forwardable:Bool=true,ack:Bool=true,failAt:Int=0,cancelAtRead:Bool=false) {
        self.owner=owner;self.wrongCaption=wrongCaption;self.wrongSize=wrongSize;self.forwardable=forwardable;self.ack=ack;self.failAt=failAt;self.cancelAtRead=cancelAtRead
    }
    func send(_ request:[String:Any]) async throws -> [String:Any] {
        func id(_ value:Any?) -> Int64 { (value as? NSNumber)?.int64Value ?? 0 }
        switch request["@type"] as? String {
        case "getMe":return ["id":owner]
        case "getUser":return ["id":991,"type":["@type":"userTypeBot"]]
        case "createPrivateChat":return ["id":991,"type":["@type":"chatTypePrivate","user_id":991]]
        case "getMessage":
            if cancelAtRead { throw CancellationError() }
            guard id(request["chat_id"])==42,let entry=plan.entries.first(where:{$0.message==id(request["message_id"])}) else { throw UploadProbeError.check }
            return ["id":entry.message,"chat_id":42,"is_outgoing":true,
                "content":["@type":"messageDocument","caption":["text":wrongCaption ? "wrong":entry.caption],
                    "document":["document":["id":123,"size":wrongSize ? entry.key.size+1:entry.key.size]]]]
        case "getMessageProperties":return ["can_be_forwarded":forwardable]
        case "forwardMessages":
            guard id(request["chat_id"])==991,id(request["from_chat_id"])==42,
                  request["send_copy"] as? Bool==false,request["remove_caption"] as? Bool==false,
                  let options=request["options"] as? [String:Any],options["allow_paid_broadcast"] as? Bool==false,
                  id(options["paid_message_star_count"])==0,
                  let ids=request["message_ids"] as? [Int64],ids.count==1,
                  let entry=plan.entries.first(where:{$0.message==ids[0]}) else { throw UploadProbeError.check }
            if failAt>0,forwards.count+1==failAt { failAt=0;throw HallowCloudError.transport }
            forwards.append(entry.message)
            if ack { await service.accept(entry) }
            return ["messages":[["id":9,"chat_id":991,"sending_state":["@type":"messageSendingStatePending"]]]]
        default:throw UploadProbeError.check // Includes any download, upload or delete.
        }
    }
}
enum CloudUploadProbe {
    private static func data() throws -> Data {
        try JSONSerialization.data(withJSONObject:["version":1,"game":"FixtureGame","chat":42,"files":[
            ["index":0,"path":"game.exe","size":5,"parts":[["offset":0,"size":2,"message":11*1_048_576],["offset":2,"size":3,"message":12*1_048_576]]],
            ["index":1,"path":"data/world.bin","size":4,"parts":[["offset":0,"size":4,"message":13*1_048_576]]]]])
    }
    @MainActor private static func handoff(_ plan:HallowCloudUploadPlan,_ service:UploadServiceFixture,_ td:UploadTelegramFixture) -> HallowCloudUploadHandoff {
        HallowCloudUploadHandoff(api:HallowCloudAPI(transport:service,owner:42),td:{try await td.send($0)},requireCurrent:{})
    }
    @MainActor static func run() async throws {
        let plan=try HallowCloudUploadPlan(data:data(),owner:42)
        // Already-acknowledged parts are skipped, without shifting TDLib IDs.
        let service=UploadServiceFixture(plan),td=UploadTelegramFixture(plan,service)
        await service.accept(plan.entries[0])
        try await handoff(plan,service,td).connect(plan,bot:991)
        guard await td.forwards==Array(plan.entries.dropFirst().map(\.message)) else { throw UploadProbeError.check }
        try await handoff(plan,service,td).connect(plan,bot:991)
        guard await td.forwards.count==2 else { throw UploadProbeError.check }
        // A failed later forward retains prior acknowledgements for retry.
        let partial=UploadServiceFixture(plan),ptd=UploadTelegramFixture(plan,partial)
        await ptd.configure(failAt:2)
        do { try await handoff(plan,partial,ptd).connect(plan,bot:991);throw UploadProbeError.check }
        catch HallowCloudError.transport {}
        try await handoff(plan,partial,ptd).connect(plan,bot:991)
        guard await ptd.forwards==plan.entries.map(\.message) else { throw UploadProbeError.check }
        // Account/source/caption/length/permission/cancellation refusals precede forwarding.
        for mode in 0..<8 {
            let s=UploadServiceFixture(plan),t=UploadTelegramFixture(plan,s)
            switch mode {
            case 0:await t.configure(owner:99)
            case 1:await t.configure(wrongCaption:true)
            case 2:await t.configure(wrongSize:true)
            case 3:await t.configure(forwardable:false)
            case 4:await t.configure(cancelAtRead:true)
            case 5:await s.configure(wrongSource:true)
            case 6:await s.configure(unknownPart:true)
            default:break
            }
            let operation=mode==7 ? HallowCloudUploadHandoff(api:HallowCloudAPI(transport:s,owner:42),td:{try await t.send($0)},requireCurrent:{throw CancellationError()}):handoff(plan,s,t)
            var rejected=false
            do { try await operation.connect(plan,bot:991) } catch { rejected=true }
            guard rejected,await t.forwards.isEmpty else { throw UploadProbeError.check }
            if mode<5 || mode==7 { guard await s.writes==0 else { throw UploadProbeError.check } }
        }
        let unacked=UploadServiceFixture(plan),utd=UploadTelegramFixture(plan,unacked)
        await utd.configure(ack:false)
        do { try await handoff(plan,unacked,utd).connect(plan,bot:991,ackTimeout:0.01);throw UploadProbeError.check }
        catch HallowCloudError.missingParts {}
        // Inventory completeness, Windows path collisions and ID conventions.
        for mode in 0..<7 {
            var value=try JSONSerialization.jsonObject(with:data()) as! [String:Any]
            var files=value["files"] as! [[String:Any]]
            switch mode {
            case 0:value["chat"]=99
            case 1:files[0]["path"]="../game.exe"
            case 2:files[1]["path"]="GAME.EXE"
            case 3:files[0]["size"]=6
            case 4:files[0]["parts"]=[["offset":0,"size":5,"message":11]]
            case 5:files[1]["path"]="game.exe/child"
            default:files[1]["parts"]=[["offset":0,"size":4,"message":11*1_048_576]]
            }
            value["files"]=files
            var rejected=false
            do { _ = try HallowCloudUploadPlan(data:JSONSerialization.data(withJSONObject:value),owner:42) } catch { rejected=true }
            guard rejected else { throw UploadProbeError.check }
        }
    }
    static func validateSavedMetadata(_ path:String) throws -> [String:Any] {
        let bytes=try Data(contentsOf:URL(fileURLWithPath:path),options:.mappedIfSafe)
        let value=try JSONDecoder().decode(HallowSavedUpload.self,from:bytes)
        let plan=try HallowCloudUploadPlan(data:bytes,owner:value.chat)
        return ["metadataOnly":true,"files":value.files.count,"parts":plan.entries.count,"bytes":plan.total,
            "sourceReferencesValidated":true,"telegramContacted":false,"gameBytesRead":0,"phoneUsed":false]
    }
}
#endif
