// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_GAMESTREAM && JSNOW_TDLIB && JSNOW_TELEGRAM_MEDIA_EXPERIMENT
import Foundation
import CoreFoundation

/// Experimental access to actual TDLib media methods through HALLOW's existing
/// authenticated client. No second client/session, bot, call creation, join,
/// credential rotation, publisher or game executor is supplied by this adapter.
/// Normal HALLOW builds exclude this flag. Media access never implies a game
/// execution capability; live behavior has not been established.
@MainActor final class HallowTelegramMediaAccess {
    typealias Call = (String, [String: Any]) async throws -> [String: Any]

    enum Failure: Error {
        case authorizationChanged, invalidDestination, malformedResponse
        case insufficientRights, noActiveStream, mustJoinExistingStream
        case serverRejected(Int64)
    }

    struct Destination: Sendable {
        let chatID: Int64
        let isChannel: Bool
        let canManageVideoChats: Bool
        let groupCallID: Int32
        fileprivate let accountEpoch: UInt64
    }

    struct Channel: Sendable {
        let id: Int32
        let advertisedScale: Int32
        let latestTimestampMillis: Int64
    }

    struct ExistingStream: Sendable {
        let chatID: Int64
        let groupCallID: Int32
        let uniqueCallID: Int64
        let channels: [Channel]
        fileprivate let accountEpoch: UInt64
    }

    private let ready: () -> Bool
    private let generation: () -> UInt64
    private let call: Call
    private static let maximumInt53: Int64 = 9_007_199_254_740_991
    private static let methods: Set<String> = [
        "getChat", "getBasicGroup", "getSupergroup", "getGroupCall",
        "getGroupCallStreams", "getGroupCallStreamSegment"
    ]

    init(ready: @escaping () -> Bool, generation: @escaping () -> UInt64,
         call: @escaping Call) {
        self.ready = ready
        self.generation = generation
        self.call = call
    }

    /// Reads group/channel identity, current call and the account's own rights.
    /// Saved Messages/private chats cannot host this video-chat media path.
    func inspect(chatID: Int64) async throws -> Destination {
        guard Self.validChatID(chatID) else { throw Failure.invalidDestination }
        let epoch = generation()
        let chat = try await request("getChat", ["chat_id": chatID], epoch: epoch)
        guard chat["@type"] as? String == "chat", Self.integer(chat["id"]) == chatID,
              let type = chat["type"] as? [String: Any],
              let video = chat["video_chat"] as? [String: Any],
              video["@type"] as? String == "videoChat",
              let callID = Self.int32(video["group_call_id"]), callID >= 0
        else { throw Failure.malformedResponse }

        let member: [String: Any]
        let isChannel: Bool
        switch type["@type"] as? String {
        case "chatTypeBasicGroup":
            guard let id = Self.integer(type["basic_group_id"]), id > 0,
                  id <= Self.maximumInt53 else { throw Failure.malformedResponse }
            member = try await request("getBasicGroup", ["basic_group_id": id], epoch: epoch)
            guard member["@type"] as? String == "basicGroup", Self.integer(member["id"]) == id,
                  member["is_active"] as? Bool == true else { throw Failure.invalidDestination }
            isChannel = false
        case "chatTypeSupergroup":
            guard let id = Self.integer(type["supergroup_id"]), id > 0,
                  id <= Self.maximumInt53, let channel = type["is_channel"] as? Bool
            else { throw Failure.malformedResponse }
            member = try await request("getSupergroup", ["supergroup_id": id], epoch: epoch)
            guard member["@type"] as? String == "supergroup", Self.integer(member["id"]) == id,
                  member["is_channel"] as? Bool == channel else { throw Failure.malformedResponse }
            isChannel = channel
        default:
            throw Failure.invalidDestination
        }
        guard let status = member["status"] as? [String: Any] else { throw Failure.malformedResponse }
        let manages: Bool
        switch status["@type"] as? String {
        case "chatMemberStatusCreator":
            guard let joined = status["is_member"] as? Bool else { throw Failure.malformedResponse }
            manages = joined
        case "chatMemberStatusAdministrator":
            guard let rights = status["rights"] as? [String: Any],
                  let value = rights["can_manage_video_chats"] as? Bool
            else { throw Failure.malformedResponse }
            manages = value
        case "chatMemberStatusMember", "chatMemberStatusRestricted",
             "chatMemberStatusLeft", "chatMemberStatusBanned":
            manages = false
        default:
            throw Failure.malformedResponse
        }
        try check(epoch)
        return Destination(chatID: chatID, isChannel: isChannel, canManageVideoChats: manages,
                           groupCallID: callID, accountEpoch: epoch)
    }

    /// Existing owned/managed RTMP stream only. Does not create/join a call or
    /// interrupt one. Successful media discovery is not compute admission.
    func existingStream(for destination: Destination) async throws -> ExistingStream {
        try check(destination.accountEpoch)
        guard destination.canManageVideoChats else { throw Failure.insufficientRights }
        guard destination.groupCallID > 0 else { throw Failure.noActiveStream }
        let fresh = try await inspect(chatID: destination.chatID)
        guard fresh.accountEpoch == destination.accountEpoch, fresh.canManageVideoChats,
              fresh.groupCallID == destination.groupCallID else { throw Failure.noActiveStream }
        let uniqueID = try await joinedRTMPCall(destination.groupCallID, epoch: destination.accountEpoch)
        let response = try await request("getGroupCallStreams",
            ["group_call_id": destination.groupCallID], epoch: destination.accountEpoch)
        guard response["@type"] as? String == "groupCallStreams",
              let items = response["streams"] as? [[String: Any]], items.count <= 64
        else { throw Failure.malformedResponse }
        var channels: [Channel] = []
        var seen = Set<Int32>()
        for item in items {
            guard item["@type"] as? String == "groupCallStream",
                  let id = Self.int32(item["channel_id"]), id > 0, seen.insert(id).inserted,
                  let scale = Self.int32(item["scale"]),
                  let timestamp = Self.integer(item["time_offset"]), timestamp >= 0,
                  timestamp <= Self.maximumInt53 else { throw Failure.malformedResponse }
            // Preserve the advertisement; do not infer a low-latency stream or
            // decoder execution from this deprecated scale field.
            channels.append(Channel(id: id, advertisedScale: scale, latestTimestampMillis: timestamp))
        }
        try check(destination.accountEpoch)
        return ExistingStream(chatID: destination.chatID, groupCallID: destination.groupCallID,
                              uniqueCallID: uniqueID, channels: channels,
                              accountEpoch: destination.accountEpoch)
    }

    /// Retrieves one bounded opaque media segment. No automatic polling,
    /// retries, local decoding, checkpoint interpretation or playback occurs.
    func segment(from stream: ExistingStream, channelID: Int32,
                 timestampMillis: Int64) async throws -> Data {
        try check(stream.accountEpoch)
        guard timestampMillis > 0, timestampMillis <= Self.maximumInt53,
              stream.channels.contains(where: { $0.id == channelID }) else { throw Failure.invalidDestination }
        let current = try await inspect(chatID: stream.chatID)
        guard current.accountEpoch == stream.accountEpoch, current.canManageVideoChats,
              current.groupCallID == stream.groupCallID else { throw Failure.noActiveStream }
        let uniqueID = try await joinedRTMPCall(stream.groupCallID, epoch: stream.accountEpoch)
        guard uniqueID == stream.uniqueCallID else { throw Failure.noActiveStream }
        let response = try await request("getGroupCallStreamSegment", [
            "group_call_id": stream.groupCallID, "time_offset": timestampMillis,
            "scale": 0, "channel_id": channelID,
            "video_quality": ["@type": "groupCallVideoQualityFull"]
        ], epoch: stream.accountEpoch)
        guard response["@type"] as? String == "data", let encoded = response["data"] as? String,
              encoded.utf8.count <= 1_398_104,
              let bytes = Data(base64Encoded: encoded), !bytes.isEmpty, bytes.count <= 1_048_576
        else { throw Failure.malformedResponse }
        try check(stream.accountEpoch)
        return bytes
    }

    private func joinedRTMPCall(_ callID: Int32, epoch: UInt64) async throws -> Int64 {
        let value = try await request("getGroupCall", ["group_call_id": callID], epoch: epoch)
        guard value["@type"] as? String == "groupCall", Self.int32(value["id"]) == callID,
              let uniqueID = Self.integer(value["unique_id"]), uniqueID != 0,
              value["is_active"] as? Bool == true, value["is_video_chat"] as? Bool == true,
              value["is_rtmp_stream"] as? Bool == true, value["can_be_managed"] as? Bool == true
        else { throw Failure.noActiveStream }
        guard value["is_joined"] as? Bool == true else { throw Failure.mustJoinExistingStream }
        return uniqueID
    }

    private func check(_ epoch: UInt64) throws {
        try Task.checkCancellation()
        guard ready(), generation() == epoch else { throw Failure.authorizationChanged }
    }

    private func request(_ method: String, _ fields: [String: Any], epoch: UInt64)
        async throws -> [String: Any] {
        try check(epoch)
        guard Self.methods.contains(method), fields["@type"] == nil, fields["@extra"] == nil
        else { throw Failure.invalidDestination }
        let response = try await call(method, fields)
        try check(epoch)
        if response["@type"] as? String == "error" {
            throw Failure.serverRejected(Self.integer(response["code"]) ?? 0)
        }
        return response
    }

    private static func validChatID(_ value: Int64) -> Bool {
        value != 0 && value >= -maximumInt53 && value <= maximumInt53
    }

    private static func integer(_ value: Any?) -> Int64? {
        if let text = value as? String { return Int64(text) }
        guard let number = value as? NSNumber,
              CFGetTypeID(number) != CFBooleanGetTypeID() else { return nil }
        return Int64(number.stringValue)
    }

    private static func int32(_ value: Any?) -> Int32? {
        guard let integer = integer(value) else { return nil }
        return Int32(exactly: integer)
    }
}

#if PC_HALLOW_UNIFIED_MAIN
@MainActor extension TelegramDownloadsModel {
    /// Development-only entry on the already-authenticated app model. Merely
    /// constructing this adapter performs no request or authorization action.
    func experimentalTelegramMediaAccess() -> HallowTelegramMediaAccess {
        HallowTelegramMediaAccess(
            ready: { [weak self] in self?.authorization == .ready },
            generation: { [weak self] in self?.accountEpoch ?? UInt64.max },
            call: { [weak self] method, fields in
                guard let self else { throw HallowTelegramMediaAccess.Failure.authorizationChanged }
                return try await self.call(method, fields)
            })
    }
}
#endif
#endif
