// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_GAMESTREAM && JSNOW_TDLIB
import Foundation

/// Uses the containing HALLOW app's already-authorized TDLib request lane.
/// It never creates a client, opens a session database or performs authentication.
@MainActor final class HallowExistingTelegram: HaloCloudTelegramRequesting {
    /// Development observation only; never substitutes replies or credentials.
    static var observer: ((String,[String:Any],[String:Any]) -> Void)?
    typealias Call = (String, [String: Any]) async throws -> [String: Any]
    private let ready: () -> Bool
    private let generation: () -> UInt64
    private let call: Call
    private static let allowed: Set<String> = ["getMe", "createPrivateChat", "searchChatMessages",
        "getMessages", "getMessage", "downloadFile", "searchPublicChat", "sendMessage",
        "getChatHistory", "forwardMessages", "getUser", "getMessageProperties", "getFileDownloadedPrefixSize"]

    init(ready: @escaping () -> Bool, generation: @escaping () -> UInt64 = {0}, call: @escaping Call) {
        self.ready = ready; self.generation = generation; self.call = call
    }

    func send(_ request: [String: Any]) async throws -> [String: Any] {
        try Task.checkCancellation()
        guard ready() else { throw HallowCloudError.unauthorized }
        let epoch = generation()
        var fields = request
        guard let method = fields.removeValue(forKey: "@type") as? String,
              Self.allowed.contains(method), fields["@extra"] == nil else { throw HallowCloudError.malformed }
        let response = try await call(method, fields)
        try Task.checkCancellation()
        guard ready(), generation() == epoch else { throw HallowCloudError.unauthorized }
        Self.observer?(method,fields,response)
        return response
    }
}
#endif
