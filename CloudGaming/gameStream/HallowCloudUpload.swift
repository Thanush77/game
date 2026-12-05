// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit

struct HallowCloudUploadStatus: Decodable {
    struct Part: Decodable, Hashable { let path:String, offset:Int64, size:Int64 }
    let game:String, digest:String, bytes:Int64, sourceSHA256:String?, partsMissing:[Part]
    enum CodingKeys:String,CodingKey {
        case game,digest,bytes
        case sourceSHA256="source_sha256", partsMissing="parts_missing"
    }
}
struct HallowCloudUploadPlan {
    struct Entry {
        let key:HallowCloudUploadStatus.Part, message:Int64, caption:String
    }
    let owner:Int64, game:String, total:Int64, sourceSHA256:String, body:Data, entries:[Entry]
    init(data:Data,owner:Int64) throws {
        let inventory:HallowCatalogInventory
        do { inventory=try HallowCatalogInventory(data:data,owner:owner) }
        catch { throw HallowCloudError.malformed }
        let value=inventory.value
        let entries=inventory.entries.map { entry in
            Entry(key:.init(path:entry.path,offset:entry.offset,size:entry.size),message:entry.message,caption:entry.caption)
        }
        let encoder=JSONEncoder(); encoder.outputFormatting=[.sortedKeys,.withoutEscapingSlashes]
        // Preserve the service's existing v1 source-fingerprint encoding.
        let sorted=HallowSavedUpload(version:1,game:value.game,chat:value.chat,files:value.files.sorted { $0.path<$1.path })
        let fingerprint=Data(SHA256.hash(data:try encoder.encode(sorted))).hallowHex
        let manifest:[String:Any]=["version":2,"game":value.game,"files":value.files.map { file in
            ["path":file.path,"size":file.size,"parts":file.parts.map { ["offset":$0.offset,"size":$0.size] }] as [String:Any]
        }]
        let body=try JSONSerialization.data(withJSONObject:["source_sha256":fingerprint,"manifest":manifest],options:[.sortedKeys,.withoutEscapingSlashes])
        guard body.count<=1_048_576 else { throw HallowCloudError.malformed }
        self.owner=owner;game=value.game;total=inventory.total;sourceSHA256=fingerprint;self.body=body;self.entries=entries
    }
    func validate(_ status:HallowCloudUploadStatus,digest:String?=nil) throws {
        let known=Set(entries.map(\.key))
        guard status.game==game,status.bytes==total,status.sourceSHA256==sourceSHA256,
              status.digest.range(of:"^[0-9a-f]{64}$",options:.regularExpression) != nil,
              digest.map({ $0==status.digest }) ?? true,
              Set(status.partsMissing).count==status.partsMissing.count,
              status.partsMissing.allSatisfy({ known.contains($0) }) else { throw HallowCloudError.malformed }
    }
}

/// Called by the foreground upload completion path with its original manifest.
/// Uses Telegram forwarding, never downloadFile/uploadFile/deleteMessages.
/// The isolated app cannot read another installed app's private manifest.
@MainActor final class HallowCloudUploadHandoff {
    typealias Request=([String:Any]) async throws -> [String:Any]
    private let api:HallowCloudAPI, td:Request, requireCurrent:() throws -> Void
    init(api:HallowCloudAPI,td:@escaping Request,requireCurrent:@escaping () throws -> Void) {
        self.api=api;self.td=td;self.requireCurrent=requireCurrent
    }
    private func check() throws { try Task.checkCancellation();try requireCurrent() }
    private static func id(_ value:Any?) -> Int64 { (value as? NSNumber)?.int64Value ?? 0 }
    private func identity(_ owner:Int64) async throws {
        try check()
        let me=try await td(["@type":"getMe"])
        try check();guard Self.id(me["id"])==owner else { throw HallowCloudError.unauthorized }
    }
    func connect(_ plan:HallowCloudUploadPlan,bot:Int64,ackTimeout:TimeInterval=60) async throws {
        guard plan.owner==api.owner,bot>0,bot != plan.owner,ackTimeout>0,ackTimeout<=120 else { throw HallowCloudError.unauthorized }
        try await identity(plan.owner)
        let user=try await td(["@type":"getUser","user_id":bot])
        try check()
        guard Self.id(user["id"])==bot,(user["type"] as? [String:Any])?["@type"] as? String=="userTypeBot" else { throw HallowCloudError.unauthorized }
        let target=try await td(["@type":"createPrivateChat","user_id":bot,"force":false])
        try check()
        guard Self.id(target["id"])==bot,let type=target["type"] as? [String:Any],
              type["@type"] as? String=="chatTypePrivate",Self.id(type["user_id"])==bot else { throw HallowCloudError.unauthorized }
        // Validate the entire inventory before registering or forwarding any part.
        for entry in plan.entries {
            try check()
            let message=try await td(["@type":"getMessage","chat_id":plan.owner,"message_id":entry.message])
            try check()
            guard Self.id(message["id"])==entry.message,Self.id(message["chat_id"])==plan.owner,
                  message["sending_state"]==nil,message["is_outgoing"] as? Bool==true,
                  let content=message["content"] as? [String:Any],content["@type"] as? String=="messageDocument",
                  let caption=content["caption"] as? [String:Any],caption["text"] as? String==entry.caption,
                  let document=content["document"] as? [String:Any],let file=document["document"] as? [String:Any],
                  Self.id(file["size"])==entry.key.size else { throw HallowCloudError.missingParts }
            let properties=try await td(["@type":"getMessageProperties","chat_id":plan.owner,"message_id":entry.message])
            try check();guard properties["can_be_forwarded"] as? Bool==true else { throw HallowCloudError.missingParts }
        }
        try await identity(plan.owner)
        var status=try await api.registerUpload(plan)
        try check();try plan.validate(status)
        let digest=status.digest
        // Service acknowledgements, rather than outgoing/pending TDLib results,
        // decide completion. A later call forwards only parts still missing.
        let missing=Set(status.partsMissing)
        for entry in plan.entries where missing.contains(entry.key) {
            try await identity(plan.owner)
            let reply=try await td(["@type":"forwardMessages","chat_id":bot,"from_chat_id":plan.owner,
                "message_ids":[entry.message],"send_copy":false,"remove_caption":false,
                "options":["@type":"messageSendOptions","disable_notification":true,
                    "allow_paid_broadcast":false,"paid_message_star_count":0]])
            try check()
            guard let messages=reply["messages"] as? [[String:Any]],messages.count==1,
                  Self.id(messages[0]["chat_id"])==bot,
                  (messages[0]["sending_state"] as? [String:Any])?["@type"] as? String != "messageSendingStateFailed" else { throw HallowCloudError.missingParts }
        }
        let deadline=ProcessInfo.processInfo.systemUptime+ackTimeout
        while true {
            try await identity(plan.owner)
            status=try await api.uploadStatus(game:plan.game)
            try check();try plan.validate(status,digest:digest)
            if status.partsMissing.isEmpty { return }
            guard ProcessInfo.processInfo.systemUptime<deadline else { throw HallowCloudError.missingParts }
            try await Task.sleep(nanoseconds:250_000_000)
        }
    }
}
