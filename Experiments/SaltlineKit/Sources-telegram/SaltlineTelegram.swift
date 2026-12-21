// SALTLINE's own Telegram connection inside HALLOW (TDLib JSON client, statically linked into SaltlineKit).
// It has its own database folder, so HALLOW's existing Telegram session and data are never opened or changed.
// Only reads the account's Saved Messages and downloads one file. The user types phone, code and password himself.
import Foundation
import Security

enum SaltlineError: LocalizedError {
    case telegram(String), storage(String), archive(String)
    var errorDescription: String? {
        switch self { case .telegram(let s), .storage(let s), .archive(let s): return s }
    }
}

func saltlineInt64(_ value: Any?) -> Int64? {
    if let n = value as? NSNumber { return n.int64Value }
    if let s = value as? String { return Int64(s) }
    return nil
}

@MainActor final class SaltlineTelegram: ObservableObject {
    static let shared = SaltlineTelegram()
    enum Step: Equatable {
        case idle, starting, phone, code(String), password(String), email, emailCode(String), ready, failed(String)
    }
    @Published private(set) var step: Step = .idle
    @Published private(set) var busy = false
    @Published var note = ""

    private var client: Int32 = 0
    private var counter = 0
    private var handlers: [String: ([String: Any]) -> Void] = [:]
    private var savedChat: Int64 = 0

    static var root: URL {
        FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("SALTLINE-Telegram", isDirectory: true)
    }

    func start() {
        guard client == 0 else { return }
        step = .starting
        _ = td_execute("{\"@type\":\"setLogVerbosityLevel\",\"new_verbosity_level\":1}")
        client = td_create_client_id()
        let id = client
        Thread.detachNewThread {
            while true {
                guard let raw = td_receive(1.0) else { continue }
                let data = Data(String(cString: raw).utf8)
                guard let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { continue }
                if let c = saltlineInt64(object["@client_id"]), c != Int64(id) { continue }
                let box = SaltlineBox(object)
                DispatchQueue.main.async { MainActor.assumeIsolated { SaltlineTelegram.shared.handle(box.value) } }
            }
        }
        send(["@type": "getOption", "name": "version"])
    }

    // MARK: sign-in (values typed by the user)
    func submit(_ value: String) {
        let query: [String: Any]
        switch step {
        case .phone: query = ["@type": "setAuthenticationPhoneNumber", "phone_number": value.filter { !$0.isWhitespace }]
        case .code: query = ["@type": "checkAuthenticationCode", "code": value.filter { $0.isNumber }]
        case .password: query = ["@type": "checkAuthenticationPassword", "password": value]
        case .email: query = ["@type": "setAuthenticationEmailAddress", "email_address": value.trimmingCharacters(in: .whitespaces)]
        case .emailCode: query = ["@type": "checkAuthenticationEmailCode",
                                  "code": ["@type": "emailAddressAuthenticationCode", "code": value.filter { $0.isNumber }]]
        default: return
        }
        busy = true; note = ""
        Task {
            do { _ = try await call(query) } catch { note = error.localizedDescription }
            busy = false
        }
    }

    // MARK: requests
    func call(_ query: [String: Any], timeout: Double = 60) async throws -> [String: Any] {
        guard client != 0 else { throw SaltlineError.telegram("Telegram is not connected.") }
        return try await withCheckedThrowingContinuation { continuation in
            counter += 1
            let tag = "saltline-\(counter)"
            handlers[tag] = { reply in
                if reply["@type"] as? String == "error" {
                    let code = saltlineInt64(reply["code"]) ?? 0
                    // TDLib forbids showing the text of error 406.
                    let text = code == 406 ? "Telegram refused the request." :
                        code == 429 ? "Too many attempts. Wait a little and try again." :
                        "Telegram: \(reply["message"] as? String ?? "request failed")"
                    continuation.resume(throwing: SaltlineError.telegram(text))
                } else { continuation.resume(returning: reply) }
            }
            var q = query; q["@extra"] = tag
            send(q)
            DispatchQueue.main.asyncAfter(deadline: .now() + timeout) { [weak self] in
                guard let self, self.handlers.removeValue(forKey: tag) != nil else { return }
                continuation.resume(throwing: SaltlineError.telegram("Telegram took too long to answer. Check the connection and try again."))
            }
        }
    }

    private func send(_ query: [String: Any]) {
        guard let data = try? JSONSerialization.data(withJSONObject: query),
              let text = String(data: data, encoding: .utf8) else { return }
        td_send(client, text)
    }

    private func handle(_ object: [String: Any]) {
        if let tag = object["@extra"] as? String, let handler = handlers.removeValue(forKey: tag) { handler(object); return }
        if object["@type"] as? String == "updateAuthorizationState", let state = object["authorization_state"] as? [String: Any] {
            authorization(state)
        }
    }

    private func authorization(_ state: [String: Any]) {
        switch state["@type"] as? String {
        case "authorizationStateWaitTdlibParameters":
            do {
                let keys = try credentials(), key = try databaseKey()
                let database = Self.root.appendingPathComponent("database", isDirectory: true)
                let files = Self.root.appendingPathComponent("files", isDirectory: true)
                for folder in [database, files] {
                    try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
                    var url = folder; var values = URLResourceValues(); values.isExcludedFromBackup = true
                    try? url.setResourceValues(values)
                }
                Task {
                    do {
                        _ = try await call(["@type": "setTdlibParameters", "use_test_dc": false,
                            "database_directory": database.path, "files_directory": files.path,
                            "database_encryption_key": key.base64EncodedString(), "use_file_database": true,
                            "use_chat_info_database": true, "use_message_database": true, "use_secret_chats": false,
                            "api_id": keys.id, "api_hash": keys.hash, "system_language_code": "en", "device_model": "iPhone",
                            "system_version": ProcessInfo.processInfo.operatingSystemVersionString,
                            "application_version": "SALTLINE 1.0"])
                    } catch { step = .failed(error.localizedDescription) }
                }
            } catch { step = .failed(error.localizedDescription) }
        case "authorizationStateWaitPhoneNumber": step = .phone
        case "authorizationStateWaitCode":
            let info = state["code_info"] as? [String: Any], type = info?["type"] as? [String: Any]
            step = .code(type?["@type"] as? String == "authenticationCodeTypeTelegramMessage"
                         ? "Telegram sent the code to your Telegram app." : "Enter the code Telegram sent you.")
        case "authorizationStateWaitPassword": step = .password(state["password_hint"] as? String ?? "")
        case "authorizationStateWaitEmailAddress": step = .email
        case "authorizationStateWaitEmailCode":
            step = .emailCode((state["code_info"] as? [String: Any])?["email_address_pattern"] as? String ?? "")
        case "authorizationStateReady": step = .ready; note = ""
        case "authorizationStateWaitOtherDeviceConfirmation", "authorizationStateWaitRegistration":
            step = .failed("This Telegram sign-in step isn't supported here. Use a phone number that already has a Telegram account.")
        case "authorizationStateLoggingOut", "authorizationStateClosing": break
        case "authorizationStateClosed":
            step = .failed("The Telegram session closed. Close SALTLINE and open it again."); client = 0; savedChat = 0
        default: break
        }
    }

    // MARK: Saved Messages
    func savedMessagesChat() async throws -> Int64 {
        if savedChat != 0 { return savedChat }
        let me = try await call(["@type": "getMe"])
        guard let user = saltlineInt64(me["id"]) else { throw SaltlineError.telegram("Telegram did not return the account.") }
        let chat = try await call(["@type": "createPrivateChat", "user_id": user, "force": false])
        guard let id = saltlineInt64(chat["id"]), id != 0 else { throw SaltlineError.telegram("Saved Messages could not be opened.") }
        savedChat = id
        return id
    }

    struct Found { let fileID: Int32; let size: Int64 }

    /// Newest document in Saved Messages with exactly this file name.
    func findDocument(named name: String, progress: (Int) -> Void) async throws -> Found? {
        let chat = try await savedMessagesChat()
        var from: Int64 = 0, scanned = 0, emptyReplies = 0
        while scanned < 20_000 {
            let reply = try await call(["@type": "getChatHistory", "chat_id": chat, "from_message_id": from,
                                        "offset": 0, "limit": 100, "only_local": false])
            let messages = reply["messages"] as? [[String: Any]] ?? []
            if messages.isEmpty {
                // A fresh session can answer empty once while it syncs; ask again before giving up.
                emptyReplies += 1
                if emptyReplies > 2 { return nil }
                try await Task.sleep(for: .seconds(1)); continue
            }
            emptyReplies = 0
            for message in messages {
                scanned += 1
                if let id = saltlineInt64(message["id"]) { from = id }
                guard let content = message["content"] as? [String: Any], content["@type"] as? String == "messageDocument",
                      let document = content["document"] as? [String: Any], document["file_name"] as? String == name,
                      let file = document["document"] as? [String: Any], let id = saltlineInt64(file["id"]) else { continue }
                let size = max(saltlineInt64(file["size"]) ?? 0, saltlineInt64(file["expected_size"]) ?? 0)
                return Found(fileID: Int32(id), size: size)
            }
            progress(scanned)
        }
        return nil
    }

    struct FileState { let downloaded: Int64; let size: Int64; let complete: Bool; let active: Bool; let path: String }

    func fileState(_ id: Int32) async throws -> FileState {
        let file = try await call(["@type": "getFile", "file_id": id])
        let local = file["local"] as? [String: Any] ?? [:]
        return FileState(downloaded: saltlineInt64(local["downloaded_size"]) ?? 0,
                         size: max(saltlineInt64(file["size"]) ?? 0, saltlineInt64(file["expected_size"]) ?? 0),
                         complete: local["is_downloading_completed"] as? Bool ?? false,
                         active: local["is_downloading_active"] as? Bool ?? false,
                         path: local["path"] as? String ?? "")
    }

    // MARK: streaming byte ranges of a file that stays in Telegram
    /// Points Telegram's download of this file at `offset` (it continues from there: read-ahead while driving).
    func download(_ id: Int32, from offset: UInt64) async throws {
        _ = try await call(["@type": "downloadFile", "file_id": id, "priority": 32, "offset": Int64(offset), "limit": 0, "synchronous": false])
    }

    /// Bytes already fetched starting at `offset`.
    func prefixSize(_ id: Int32, offset: UInt64) async throws -> Int64 {
        let reply = try await call(["@type": "getFileDownloadedPrefixSize", "file_id": id, "offset": Int64(offset)])
        return saltlineInt64(reply["size"]) ?? 0
    }

    func readPart(_ id: Int32, offset: UInt64, count: Int) async throws -> Data {
        let reply = try await call(["@type": "readFilePart", "file_id": id, "offset": Int64(offset), "count": count])
        guard let text = reply["data"] as? String, let data = Data(base64Encoded: text), data.count == count else {
            throw SaltlineError.telegram("Telegram returned an incomplete piece of the game.")
        }
        return data
    }

    /// Stops streaming and clears the streamed pieces from SALTLINE's Telegram cache. The zip stays in Saved Messages.
    func clearStreamed(_ id: Int32) async {
        _ = try? await call(["@type": "cancelDownloadFile", "file_id": id, "only_if_pending": false])
        _ = try? await call(["@type": "deleteFile", "file_id": id])
    }

    // MARK: keys
    private func credentials() throws -> (id: Int32, hash: String) {
        guard let url = Bundle.main.url(forResource: "TelegramConfig", withExtension: "plist"),
              let data = try? Data(contentsOf: url),
              let values = try? PropertyListSerialization.propertyList(from: data, format: nil) as? [String: Any],
              let id = values["api_id"] as? NSNumber, id.int64Value > 0, id.int64Value <= Int32.max,
              let hash = values["api_hash"] as? String, hash.count == 32 else {
            throw SaltlineError.telegram("This HALLOW build has no Telegram app keys.")
        }
        return (id.int32Value, hash)
    }

    private func databaseKey() throws -> Data {
        var query: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
                                    kSecAttrService as String: "local.Saltline.Telegram", kSecAttrAccount as String: "database-key"]
        if let group = Bundle.main.object(forInfoDictionaryKey: "TelegramDatabaseAccessGroup") as? String,
           !group.isEmpty, !group.contains("$(") { query[kSecAttrAccessGroup as String] = group }
        var lookup = query; lookup[kSecReturnData as String] = true
        var result: CFTypeRef?
        let status = SecItemCopyMatching(lookup as CFDictionary, &result)
        if status == errSecSuccess, let key = result as? Data, key.count == 32 { return key }
        guard status == errSecItemNotFound else { throw SaltlineError.telegram("SALTLINE's secure key could not be read (\(status)).") }
        // Never replace the key of an existing encrypted session.
        guard !FileManager.default.fileExists(atPath: Self.root.appendingPathComponent("database/td.binlog").path) else {
            throw SaltlineError.telegram("SALTLINE's Telegram session key is missing.")
        }
        var bytes = [UInt8](repeating: 0, count: 32)
        guard SecRandomCopyBytes(kSecRandomDefault, bytes.count, &bytes) == errSecSuccess else {
            throw SaltlineError.telegram("A secure key could not be made.")
        }
        let key = Data(bytes)
        var add = query; add[kSecValueData as String] = key
        add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        let added = SecItemAdd(add as CFDictionary, nil)
        guard added == errSecSuccess else { throw SaltlineError.telegram("SALTLINE's secure key could not be saved (\(added)).") }
        return key
    }
}

/// Carries a TDLib reply from the receive thread to the main thread.
final class SaltlineBox: @unchecked Sendable {
    let value: [String: Any]
    init(_ value: [String: Any]) { self.value = value }
}
