// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_CLOUD_MODEL_TEST
import Foundation
enum HaloOSConfig { static let botUsername="fixture_bot" }
private enum LibraryFailure:Error { case check }
private actor AccountFixture:HaloCloudTelegramRequesting {
    var owner:Int64=42, sent=0
    func switchTo(_ owner:Int64) { self.owner=owner }
    func send(_ request:[String:Any]) async throws -> [String:Any] {
        switch request["@type"] as? String {
        case "getMe": return ["id":owner]
        case "searchPublicChat": return ["id":991,"type":["@type":"chatTypePrivate","user_id":991]]
        case "sendMessage": sent+=1; throw LibraryFailure.check
        default: throw LibraryFailure.check
        }
    }
}
private final class MemoryLinks:HaloCloudLinkStorage {
    func load(owner:Int64,bot:Int64) -> HaloCloudStoredLink? {
        let nonce="fixture_nonce_123"
        let value:[String:Any]=["v":1,"nonce":nonce,"token":String(repeating:"x",count:43),"api":"https://localhost:8443"]
        return HaloCloudStoredLink(owner:owner,bot:bot,text:"HALLOW-LINK "+String(data:try! JSONSerialization.data(withJSONObject:value),encoding:.utf8)!,nonce:nonce)
    }
    func save(_ value:HaloCloudStoredLink) throws { throw LibraryFailure.check }
}
private final class FreshLinks:HaloCloudLinkStorage {
    private(set) var saved:HaloCloudStoredLink?
    func load(owner:Int64,bot:Int64) -> HaloCloudStoredLink? { nil }
    func save(_ value:HaloCloudStoredLink) throws { saved=value }
}
private actor LinkFixture:HaloCloudTelegramRequesting {
    var sent=0, nonce=""
    func send(_ request:[String:Any]) async throws -> [String:Any] {
        switch request["@type"] as? String {
        case "getMe": return ["id":42]
        case "searchPublicChat": return ["id":991,"type":["@type":"chatTypePrivate","user_id":991]]
        case "sendMessage":
            guard let content=request["input_message_content"] as? [String:Any],let text=content["text"] as? [String:Any],
                  let command=text["text"] as? String,command.hasPrefix("/hallow ") else { throw LibraryFailure.check }
            sent+=1;nonce=String(command.dropFirst(8));return ["id":1]
        case "getChatHistory":
            func message(chat:Int64=991,sender:Int64=991,nonce:String) throws -> [String:Any] {
                let reply:[String:Any]=["v":1,"nonce":nonce,"token":String(repeating:"x",count:43),"api":"https://localhost:8443"]
                return ["chat_id":chat,"sender_id":["@type":"messageSenderUser","user_id":sender],
                    "content":["@type":"messageText","text":["text":"HALLOW-LINK "+String(data:try JSONSerialization.data(withJSONObject:reply),encoding:.utf8)!]]]
            }
            return ["messages":[try message(chat:992,nonce:nonce),try message(sender:992,nonce:nonce),
                try message(nonce:"stale_nonce_123"),try message(nonce:nonce)]]
        default:throw LibraryFailure.check
        }
    }
}
private actor LibraryFixture:HallowCloudTransport {
    let owner:Int64, delay:UInt64
    init(owner:Int64,delay:UInt64) { self.owner=owner; self.delay=delay }
    func request(_ method:String,path:String,body:Data?) async throws -> Data {
        if delay>0 { try await Task.sleep(nanoseconds:delay) }
        return try JSONSerialization.data(withJSONObject:["user":owner,"configured_workers":1,
            "games":[["game":"Game\(owner)","title":"Account \(owner)","supported":true,"ready":false,"parts_missing":0]]])
    }
}
enum CloudLibraryProbe {
    @MainActor static func run() async throws {
        let td=AccountFixture(),store=MemoryLinks()
        let model=HaloCloudLibraryModel(td:td,links:store,makeAPI:{_,owner in
            HallowCloudAPI(transport:LibraryFixture(owner:owner,delay:owner==42 ? 100_000_000:0),owner:owner)
        })
        let old=Task { await model.refresh() }
        try await Task.sleep(nanoseconds:30_000_000)
        model.accountChanged(); await td.switchTo(99)
        await model.refresh(); await old.value
        guard model.games.map(\.game)==["Game99"],!model.loading else { throw LibraryFailure.check }
        // Also detect an identity switch even if an auth notification was missed.
        await td.switchTo(77); await model.refresh()
        guard model.games.map(\.game)==["Game77"],await td.sent==0 else { throw LibraryFailure.check }
        model.accountChanged()
        guard model.games.isEmpty,model.workers==0 else { throw LibraryFailure.check }
        let freshTD=LinkFixture(),freshStore=FreshLinks()
        let fresh=HaloCloudLibraryModel(td:freshTD,links:freshStore,makeAPI:{_,owner in
            HallowCloudAPI(transport:LibraryFixture(owner:owner,delay:0),owner:owner)
        })
        await fresh.refresh()
        let issuedNonce=await freshTD.nonce
        guard fresh.games.map(\.game)==["Game42"],freshStore.saved?.owner==42,freshStore.saved?.bot==991,
              freshStore.saved?.nonce==issuedNonce,await freshTD.sent==1 else { throw LibraryFailure.check }
    }
}
#endif
