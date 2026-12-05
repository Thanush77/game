// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_CLOUD_MODEL_TEST
import Foundation
private enum ExistingFailure: Error { case check }
@MainActor private final class ExistingState { var ready = true; var calls = 0; var epoch: UInt64 = 1 }

enum ExistingTelegramProbe {
    @MainActor static func run() async throws {
        let state = ExistingState()
        let bridge = HallowExistingTelegram(ready:{state.ready},call:{method,fields in
            guard method == "getMessages", fields["@type"] == nil, fields["@extra"] == nil,
                  fields["chat_id"] as? Int == 42, fields["message_ids"] as? [Int] == [1048576] else {throw ExistingFailure.check}
            state.calls += 1
            return ["messages":[]]
        })
        let request:[String:Any] = ["@type":"getMessages","chat_id":42,"message_ids":[1048576]]
        let result = try await bridge.send(request)
        guard result["messages"] is [Any],state.calls == 1 else {throw ExistingFailure.check}
        state.ready = false
        do {_ = try await bridge.send(request);throw ExistingFailure.check}
        catch HallowCloudError.unauthorized {}
        guard state.calls == 1 else {throw ExistingFailure.check}
        state.ready = true
        for method in ["setTdlibParameters","setAuthenticationPhoneNumber","checkAuthenticationCode",
                       "checkAuthenticationPassword","requestQrCodeAuthentication","logOut","deleteFile","unknown"] {
            do {_ = try await bridge.send(["@type":method]);throw ExistingFailure.check}
            catch HallowCloudError.malformed {}
        }
        for invalid:[String:Any] in [[:],["@type":true],["@type":"getMe","@extra":"caller-owned"]] {
            do {_ = try await bridge.send(invalid);throw ExistingFailure.check}
            catch HallowCloudError.malformed {}
        }
        guard state.calls == 1 else {throw ExistingFailure.check}
        let lost = HallowExistingTelegram(ready:{state.ready},call:{_,_ in state.ready=false;return ["id":42]})
        do {_ = try await lost.send(["@type":"getMe"]);throw ExistingFailure.check}
        catch HallowCloudError.unauthorized {}
        state.ready = true
        let switched = HallowExistingTelegram(ready:{state.ready},generation:{state.epoch},call:{_,_ in
            // Disconnected and reauthorized during the await: ready is true
            // again, but the old request must not populate the new account.
            state.epoch += 2;return ["id":42]
        })
        do {_ = try await switched.send(["@type":"getMe"]);throw ExistingFailure.check}
        catch HallowCloudError.unauthorized {}
        let cancelled = Task { @MainActor in
            withUnsafeCurrentTask { $0?.cancel() }
            return try await bridge.send(request)
        }
        do {_ = try await cancelled.value;throw ExistingFailure.check}
        catch is CancellationError {}
        guard state.calls == 1 else {throw ExistingFailure.check}
        var forwarded = false
        let handoff = HallowExistingTelegram(ready:{true},call:{method,fields in
            guard method == "getMessageProperties",fields["chat_id"] as? Int == 42,
                  fields["message_id"] as? Int == 1048576 else {throw ExistingFailure.check}
            forwarded = true;return ["can_be_forwarded":true]
        })
        _ = try await handoff.send(["@type":"getMessageProperties","chat_id":42,"message_id":1048576])
        guard forwarded else {throw ExistingFailure.check}
    }
}
#endif
