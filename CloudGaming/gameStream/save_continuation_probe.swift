// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

protocol HaloCloudTelegramRequesting {
    func send(_ request:[String:Any]) async throws -> [String:Any]
}

private enum ContinuationCheck:Error {case failed(String),offline,callback}
private struct ContinuationBase:Codable {let parent:String?}
@MainActor private final class ContinuationEpoch {var value:UInt64=1}

/// Owned in-memory TDLib protocol fixture. It never calls an account or service.
@MainActor private final class ContinuationTelegram:HaloCloudTelegramRequesting {
    let cache:URL
    var owner:Int64=42,publications=0,failSearch=false,failPublication=false
    var requests=[String:Int](),afterRequest:((String)->Void)?
    private var next:Int64=1,messages=[String:[String:Any]](),documents=[Int64:Data]()
    init(cache:URL) throws {
        self.cache=cache
        try FileManager.default.createDirectory(at:cache,withIntermediateDirectories:true)
    }
    func send(_ request:[String:Any]) async throws -> [String:Any] {
        let method=request["@type"] as? String ?? ""
        requests[method,default:0]+=1
        let response=try respond(request,method)
        afterRequest?(method)
        return response
    }
    private func respond(_ request:[String:Any],_ method:String) throws -> [String:Any] {
        switch method {
        case "getMe":return ["id":owner]
        case "createPrivateChat":
            guard (request["user_id"] as? NSNumber)?.int64Value==owner else {throw ContinuationCheck.failed("wrong saved chat")}
            return ["id":owner,"type":["@type":"chatTypePrivate","user_id":owner]]
        case "searchChatMessages":
            if failSearch {throw ContinuationCheck.offline}
            guard (request["chat_id"] as? NSNumber)?.int64Value==owner,
                  let query=request["query"] as? String else {throw ContinuationCheck.failed("bad history query")}
            let found=messages.filter {caption,_ in
                if caption==query {return true}
                for prefix in ["HALLOW-SAVES ","HALLOW-CATALOG ","HALLOW-INTEGRITY "] {
                    if query.hasPrefix(prefix),caption.hasPrefix(prefix),caption.contains(String(query.dropFirst(prefix.count))) {return true}
                }
                return false
            }.values.sorted {($0["id"] as! Int64)>($1["id"] as! Int64)}
            return ["messages":found,"next_from_message_id":0]
        case "sendMessage":
            if failPublication {throw ContinuationCheck.offline}
            guard owner==42,(request["chat_id"] as? NSNumber)?.int64Value==owner,
                  let options=request["options"] as? [String:Any],
                  options["allow_paid_broadcast"] as? Bool==false,
                  (options["paid_message_star_count"] as? NSNumber)?.intValue==0,
                  let content=request["input_message_content"] as? [String:Any],content["@type"] as? String=="inputMessageDocument",
                  let wrapper=content["document"] as? [String:Any],wrapper["@type"] as? String=="inputDocument",
                  let file=wrapper["document"] as? [String:Any],file["@type"] as? String=="inputFileLocal",
                  let path=file["path"] as? String,let text=content["caption"] as? [String:Any],
                  let caption=text["text"] as? String else {throw ContinuationCheck.failed("bad publication")}
            let url=URL(fileURLWithPath:path),data=try Data(contentsOf:url),fileID=next+500
            guard data.count<=65_536 else {throw ContinuationCheck.failed("owned fixture byte bound")}
            messages[caption]=["id":next*1_048_576,"chat_id":owner,"is_outgoing":true,
                "sender_id":["@type":"messageSenderUser","user_id":owner],
                "content":["@type":"messageDocument","caption":["text":caption],
                    "document":["file_name":url.lastPathComponent,"document":["id":fileID,"size":data.count]]]]
            documents[fileID]=data;next+=1;publications+=1
            return ["id":-1,"sending_state":["@type":"messageSendingStatePending"]]
        case "getMessages":
            guard let ids=request["message_ids"] as? [Int64] else {throw ContinuationCheck.failed("bad message lookup")}
            return ["messages":try ids.map {id in
                guard let row=messages.values.first(where:{($0["id"] as? NSNumber)?.int64Value==id}) else {
                    throw ContinuationCheck.failed("missing message")
                }
                return row
            }]
        case "downloadFile":
            guard let file=(request["file_id"] as? NSNumber)?.int64Value,let data=documents[file] else {
                throw ContinuationCheck.failed("missing document")
            }
            let path=cache.appendingPathComponent("file-\(file).bin");try data.write(to:path)
            return ["id":file,"size":data.count,"local":["is_downloading_completed":true,"path":path.path]]
        case "getFileDownloadedPrefixSize":
            guard let file=(request["file_id"] as? NSNumber)?.int64Value,let data=documents[file],
                  let offset=(request["offset"] as? NSNumber)?.int64Value,offset>=0,offset<=data.count else {
                throw ContinuationCheck.failed("bad document prefix")
            }
            return ["@type":"fileDownloadedPrefixSize","size":Int64(data.count)-offset]
        default:throw ContinuationCheck.failed("unexpected method "+method)
        }
    }
}

@main private enum SaveContinuationProbe {
    @MainActor static func main() async throws {
        let fm=FileManager.default
        let root=fm.temporaryDirectory.appendingPathComponent("held-save-continuation-"+UUID().uuidString).resolvingSymlinksInPath()
        try fm.createDirectory(at:root,withIntermediateDirectories:false)
        defer {try? fm.removeItem(at:root)}
        let td=try ContinuationTelegram(cache:root.appendingPathComponent("cache")),epoch=ContinuationEpoch()
        let game=HallowGameIntegrity.hash(Data("owned held-player title".utf8)),profile=HallowSaveProfile.libreQuake
        var checks=[String](),rejected=[String]()
        func check(_ condition:Bool,_ label:String) throws {
            guard condition else {throw ContinuationCheck.failed(label)};checks.append(label)
        }
        func service()->HallowNativeSaveSync {
            HallowNativeSaveSync(td:td,root:root.appendingPathComponent("sync"),cache:td.cache,
                generation:{epoch.value},current:{},partBytes:256,
                acknowledgementSeconds:0.03,pollNanoseconds:1_000_000)
        }
        func home(_ name:String)throws -> URL {
            let result=root.appendingPathComponent(name)
            try fm.createDirectory(at:result,withIntermediateDirectories:false);return result
        }
        let empty=try home("empty")
        let fresh=try await service().prepareContinuation(home:empty,game:game,owner:42,profile:profile,
            base:.init(parent:nil),sessionQuiescent:{true},acknowledged:{_ in})
        try check(fresh.parent==nil && td.publications==0 && td.requests["searchChatMessages",default:0]>0,
                  "empty held session checks cloud history before continuation")
        try check(try fm.contentsOfDirectory(atPath:empty.path).isEmpty,"no-save continuation preserves the empty home")

        var calls=td.requests.values.reduce(0,+)
        do {
            _=try await service().prepareContinuation(home:empty,game:game,owner:42,profile:profile,
                base:.init(parent:nil),sessionQuiescent:{false},acknowledged:{_ in})
            throw ContinuationCheck.failed("active writer continued")
        } catch HallowSaveError.changed {rejected.append("active writer")}
        try check(td.requests.values.reduce(0,+)==calls,"active writer is rejected before Telegram requests")
        do {
            _=try await service().prepareContinuation(home:empty,game:game,owner:42,profile:profile,
                base:.init(parent:"invalid"),sessionQuiescent:{true},acknowledged:{_ in})
            throw ContinuationCheck.failed("invalid parent continued")
        } catch HallowSaveError.invalid {rejected.append("invalid parent")}
        try check(td.requests.values.reduce(0,+)==calls,"invalid parent is rejected before history lookup")

        td.failSearch=true
        do {
            _=try await service().prepareContinuation(home:empty,game:game,owner:42,profile:profile,
                base:.init(parent:nil),sessionQuiescent:{true},acknowledged:{_ in})
            throw ContinuationCheck.failed("history outage continued")
        } catch ContinuationCheck.offline {rejected.append("history outage")}
        td.failSearch=false;td.owner=99
        do {
            _=try await service().prepareContinuation(home:empty,game:game,owner:42,profile:profile,
                base:.init(parent:nil),sessionQuiescent:{true},acknowledged:{_ in})
            throw ContinuationCheck.failed("wrong account continued")
        } catch HallowSavedCatalogError.wrongAccount {rejected.append("wrong account")}
        td.owner=42
        td.afterRequest={method in if method=="getMe" {epoch.value+=1;td.afterRequest=nil}}
        do {
            _=try await service().prepareContinuation(home:empty,game:game,owner:42,profile:profile,
                base:.init(parent:nil),sessionQuiescent:{true},acknowledged:{_ in})
            throw ContinuationCheck.failed("changed account epoch continued")
        } catch HallowSavedCatalogError.wrongAccount {rejected.append("account epoch changed during request")}
        epoch.value=1;td.afterRequest=nil
        var quiescent=true
        td.afterRequest={method in if method=="searchChatMessages" {quiescent=false;td.afterRequest=nil}}
        do {
            _=try await service().prepareContinuation(home:empty,game:game,owner:42,profile:profile,
                base:.init(parent:nil),sessionQuiescent:{quiescent},acknowledged:{_ in})
            throw ContinuationCheck.failed("writer resumed during no-save check")
        } catch HallowSaveError.changed {rejected.append("writer resumed during no-save check")}
        td.afterRequest=nil
        try check(td.publications==0,"rejected preflights publish no save or catalog")

        let held=try home("held"),configuration=Data("bind SPACE +jump\n".utf8)
        try fm.createDirectory(at:held.appendingPathComponent("id1"),withIntermediateDirectories:false)
        let configURL=held.appendingPathComponent("id1/config.cfg")
        try configuration.write(to:configURL)
        let one=try await service().prepareContinuation(home:held,game:game,owner:42,profile:profile,
            base:.init(parent:nil),sessionQuiescent:{true},acknowledged:{_ in})
        let history=try await service().versions(game:game,owner:42,profile:profile)
        try check(history.count==1 && one.parent==history[0].commit.digest &&
                  history[0].version.files.map(\.path)==["id1/config.cfg"],
                  "configuration-only held session is acknowledged without a checkpoint file")
        try check(try Data(contentsOf:configURL)==configuration && !fm.fileExists(atPath:held.appendingPathComponent("id1/jsnow_phone_slot.sav").path),
                  "continuation retains configuration and invents no checkpoint")
        var published=td.publications
        let repeated=try await service().prepareContinuation(home:held,game:game,owner:42,profile:profile,
            base:one,sessionQuiescent:{true},acknowledged:{_ in})
        try check(repeated.parent==one.parent && td.publications==published,"unchanged configuration reuses its acknowledged cloud parent")
        var continued=false
        do {
            _=try await service().prepareContinuation(home:held,game:game,owner:42,profile:profile,
                base:one,sessionQuiescent:{true},acknowledged:{_ in throw ContinuationCheck.callback})
            continued=true;throw ContinuationCheck.failed("failed acknowledgement callback continued")
        } catch ContinuationCheck.callback {rejected.append("acknowledgement callback failure")}
        try check(!continued && td.publications==published,"callback failure keeps the writer paused without a new cloud version")
        do {
            _=try await service().prepareContinuation(home:held,game:game,owner:42,profile:profile,
                base:one,sessionQuiescent:{true},acknowledged:{_ in epoch.value+=1})
            throw ContinuationCheck.failed("account change in callback continued")
        } catch HallowSavedCatalogError.wrongAccount {rejected.append("account epoch changed in acknowledgement callback")}
        epoch.value=1;quiescent=true
        do {
            _=try await service().prepareContinuation(home:held,game:game,owner:42,profile:profile,
                base:one,sessionQuiescent:{quiescent},acknowledged:{_ in quiescent=false})
            throw ContinuationCheck.failed("writer resumed in callback continued")
        } catch HallowSaveError.changed {rejected.append("writer resumed in acknowledgement callback")}

        let other=try home("other-device")
        try fm.createDirectory(at:other.appendingPathComponent("id1"),withIntermediateDirectories:false)
        try Data("newer configuration\n".utf8).write(to:other.appendingPathComponent("id1/config.cfg"))
        try Data("owned saved progress".utf8).write(to:other.appendingPathComponent("id1/jsnow_phone_slot.sav"))
        let two=try await service().backup(home:other,game:game,owner:42,profile:profile,sessionQuiescent:{true},base:one)
        published=td.publications
        do {
            _=try await service().prepareContinuation(home:held,game:game,owner:42,profile:profile,base:one,sessionQuiescent:{true},acknowledged:{_ in})
            throw ContinuationCheck.failed("configuration-only stale parent continued")
        } catch HallowSaveError.conflict {rejected.append("configuration-only stale cloud parent")}
        do {
            _=try await service().prepareContinuation(home:empty,game:game,owner:42,profile:profile,base:one,sessionQuiescent:{true},acknowledged:{_ in})
            throw ContinuationCheck.failed("empty stale parent continued")
        } catch HallowSaveError.conflict {rejected.append("empty home with stale cloud parent")}
        try check(try Data(contentsOf:configURL)==configuration && td.publications==published &&
                  fm.contentsOfDirectory(atPath:empty.path).isEmpty,"stale continuations preserve local bytes and publish nothing")
        let currentEmpty=try await service().prepareContinuation(home:empty,game:game,owner:42,profile:profile,
            base:.init(parent:two.commit.digest),sessionQuiescent:{true},acknowledged:{_ in})
        try check(currentEmpty.parent==two.commit.digest && td.publications==published,
                  "no-save continuation retains an already-current acknowledged parent")

        let captured=Data("pending paused configuration A\n".utf8);try captured.write(to:configURL)
        td.failPublication=true
        do {
            _=try await service().prepareContinuation(home:held,game:game,owner:42,profile:profile,
                base:.init(parent:two.commit.digest),sessionQuiescent:{true},acknowledged:{_ in})
            throw ContinuationCheck.failed("unacknowledged publication continued")
        } catch HallowSaveError.pending {rejected.append("unacknowledged publication")}
        let pending=root.appendingPathComponent("sync/42-\(game)/Save-"+String(game.prefix(16)))
        try check(try Data(contentsOf:configURL)==captured && fm.fileExists(atPath:pending.path) && td.publications==published,
                  "failed publication preserves local progress and its pending immutable copy")
        let changed=Data("pending paused configuration B\n".utf8);try changed.write(to:configURL)
        let baseURL=root.appendingPathComponent("held-base.json")
        try JSONEncoder().encode(ContinuationBase(parent:two.commit.digest)).write(to:baseURL,options:.atomic)
        func persist(_ parent:HallowSaveSessionBase)throws {
            try JSONEncoder().encode(ContinuationBase(parent:parent.parent)).write(to:baseURL,options:.atomic)
        }
        td.failPublication=false
        continued=false
        do {
            _=try await service().prepareContinuation(home:held,game:game,owner:42,profile:profile,
                base:.init(parent:two.commit.digest),sessionQuiescent:{true},acknowledged:persist)
            continued=true;throw ContinuationCheck.failed("pending snapshot A admitted newer unsynced B")
        } catch HallowSaveError.changed {rejected.append("pending snapshot differs from current paused home")}
        let acknowledgedA=try JSONDecoder().decode(ContinuationBase.self,from:Data(contentsOf:baseURL))
        let middleHistory=try await service().versions(game:game,owner:42,profile:profile)
        let headA=try HallowSaveRecord.head(middleHistory)
        try check(!continued && acknowledgedA.parent==headA?.commit.digest && headA?.version.parent==two.commit.digest &&
                  headA?.version.files.first?.sha256==HallowGameIntegrity.hash(captured),
                  "old pending snapshot acknowledgement is durably retained before rejecting continuation")
        try check(try Data(contentsOf:configURL)==changed && captured.count==changed.count && !fm.fileExists(atPath:pending.path),
                  "pending A acknowledgement preserves newer paused B without resuming its writer")
        let retried=try await service().prepareContinuation(home:held,game:game,owner:42,profile:profile,
            base:.init(parent:acknowledgedA.parent),sessionQuiescent:{true},acknowledged:persist)
        let finalHistory=try await service().versions(game:game,owner:42,profile:profile)
        let finalHead=try HallowSaveRecord.head(finalHistory)
        let acknowledgedB=try JSONDecoder().decode(ContinuationBase.self,from:Data(contentsOf:baseURL))
        try check(finalHistory.count==4,"pending A and current B remain distinct immutable cloud versions")
        try check(retried.parent==finalHead?.commit.digest && acknowledgedB.parent==retried.parent &&
                  finalHead?.version.parent==acknowledgedA.parent &&
                  finalHead?.version.files.first?.sha256==HallowGameIntegrity.hash(changed) &&
                  !fm.fileExists(atPath:pending.path),"next continuation acknowledges B from A before admitting its writer")
        try check(try Data(contentsOf:configURL)==changed,"successful retry retains original local progress")
        calls=td.requests.values.reduce(0,+)
        let cancelled=Task { @MainActor in
            try await service().prepareContinuation(home:held,game:game,owner:42,profile:profile,base:retried,sessionQuiescent:{true},acknowledged:{_ in})
        }
        cancelled.cancel()
        do {_=try await cancelled.value;throw ContinuationCheck.failed("cancelled continuation admitted")}
        catch is CancellationError {rejected.append("cancelled continuation")}
        try check(td.requests.values.reduce(0,+)==calls,"cancelled continuation performs no Telegram request")
        let report:[String:Any]=["status":"OWNED_HELD_SAVE_CONTINUATION_CONTRACTS_CHECKED_NOT_GAMEPLAY",
            "checks":checks,"rejectedControls":rejected,"checkCount":checks.count,"rejectedCount":rejected.count,
            "liveTelegram":false,"phoneUsed":false,"gameExecuted":false,"heldPlayerExecuted":false]
        print(String(data:try JSONSerialization.data(withJSONObject:report,options:[.sortedKeys]),encoding:.utf8)!)
    }
}
