import Foundation
import Combine
import Security
#if canImport(RuntimeCore)
import RuntimeCore
#endif

@MainActor final class TelegramDownloadsModel: ObservableObject, TelegramRangeTransport {
    static let shared = TelegramDownloadsModel()
    enum Authorization: Equatable {
        case disconnected, preparing, phone, code(String), password(String), email, emailCode(String)
        case confirmElsewhere(URL), ready, unsupported, closing
    }
    struct Document: Identifiable {
        let id: Int32
        let name: String
        var file: TelegramFileState
        var localURL: URL?
    }
    @Published private(set) var authorization: Authorization = .disconnected {
        didSet { if authorization != oldValue { accountEpoch &+= 1 } }
    }
    private(set) var accountEpoch: UInt64 = 0
    @Published private(set) var documents: [Document] = []
    @Published private(set) var error: String?
    @Published private(set) var requestPending = false
    @Published private(set) var loadingFiles = false
    @Published private(set) var accountName = ""
    @Published private(set) var hasMore = false
    @Published private(set) var pendingDownloads = Set<Int32>()
    @Published private(set) var exportingFiles = Set<Int32>()
    @Published private(set) var exportedFiles: [Int32: URL] = [:]
    private var client: Int32 = 0
    private var me: Int64 = 0, savedChat: Int64 = 0, lastMessage: Int64 = 0
    private let receiver = DispatchQueue(label: "PCGames.Telegram.receive", qos: .utility)
    private struct Request {
        let tag: String
        let fileID: Int32?
        let timeout: Task<Void, Never>
        let completion: ((Result<[String: Any], Error>) -> Void)?
    }
    private var requests: [String: Request] = [:]
    private var key: Data?
    private var parametersSent = false
    private var rangeFile: Int32?
    private var rangeDownloadStarted = false
    private var connectionPhase = "unknown"
    private var failedRequest: String?
    private var failedRequestCode: Int?
    // Account-independent launch diagnostics. Never contains a phone number,
    // login code, API credential, database key, account ID or server error text.
    var launchConnectionState: [String: Any] {
        let phase: String
        switch authorization {
        case .disconnected: phase = "disconnected"
        case .preparing: phase = "preparing"
        case .phone: phase = "phone"
        case .code: phase = "code"
        case .password: phase = "password"
        case .email: phase = "email"
        case .emailCode: phase = "email-code"
        case .confirmElsewhere: phase = "other-device-confirmation"
        case .ready: phase = "ready"
        case .unsupported: phase = "unsupported"
        case .closing: phase = "closing"
        }
        var state: [String: Any] = ["authorization": phase, "connection": connectionPhase,
            "configured": configured, "savedChatAvailable": savedChat != 0]
        if let failedRequest { state["failedRequest"] = failedRequest }
        if let failedRequestCode { state["failedRequestCode"] = failedRequestCode }
        if let error { state["summary"] = error }
        return state
    }
    lazy var rangeReader = TelegramRangeReader(transport: self)
    private var credentials: (id: Int32, hash: String)? {
        guard let url = Bundle.main.url(forResource: "TelegramConfig", withExtension: "plist"),
              let data = try? Data(contentsOf: url),
              let values = try? PropertyListSerialization.propertyList(from: data, format: nil) as? [String: Any],
              let id = values["api_id"] as? NSNumber, id.int64Value > 0, id.int64Value <= Int32.max,
              let hash = values["api_hash"] as? String, hash.count == 32,
              hash.allSatisfy({ $0.isHexDigit }) else { return nil }
        return (id.int32Value, hash)
    }
    var configured: Bool { pcgr_telegram_available() != 0 && credentials != nil }
    var cacheRoot: URL {
        FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("Telegram/files", isDirectory: true)
    }
    private var databaseRoot: URL { cacheRoot.deletingLastPathComponent().appendingPathComponent("database", isDirectory: true) }

    func connect() {
        guard configured else { error = "Account connection is not configured in this build."; return }
        guard client == 0 else {
            error = nil
            send("getAuthorizationState", tag: "authorization")
            return
        }
        do {
            key = try databaseKey()
            for folder in [databaseRoot, cacheRoot] {
                try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
                var location = folder; var values = URLResourceValues(); values.isExcludedFromBackup = true
                try location.setResourceValues(values)
                try FileManager.default.setAttributes([.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: folder.path)
            }
            _ = "{\"@type\":\"setLogVerbosityLevel\",\"new_verbosity_level\":0}".withCString { pcgr_telegram_execute($0) }
            client = pcgr_telegram_create()
            guard client > 0 else { throw ClientError.unavailable }
            authorization = .preparing; error = nil
            let expectedClient = client
            receiver.async { [weak self] in
                var closed = false
                while !closed {
                    guard let text = pcgr_telegram_receive(0.5) else { continue }
                    // Copy immediately: TDLib owns this buffer and reuses it.
                    let data = Data(String(cString: text).utf8)
                    guard let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                          TelegramFileState.integer(object["@client_id"]) == Int64(expectedClient) else { continue }
                    if let state = object["authorization_state"] as? [String: Any],
                       state["@type"] as? String == "authorizationStateClosed" { closed = true }
                    Task { @MainActor [weak self] in
                        guard let self, self.client == expectedClient else { return }
                        self.receive(object)
                    }
                }
            }
            send("getAuthorizationState", tag: "authorization")
        } catch { self.error = "The secure account session could not be opened."; authorization = .disconnected }
    }

    func submit(_ value: String) {
        guard !requestPending else { return }
        error = nil
        switch authorization {
        case .phone: send("setAuthenticationPhoneNumber", ["phone_number": value], tag: "auth")
        case .code: send("checkAuthenticationCode", ["code": value], tag: "auth")
        case .password: send("checkAuthenticationPassword", ["password": value], tag: "auth")
        case .email: send("setAuthenticationEmailAddress", ["email_address": value], tag: "auth")
        case .emailCode: send("checkAuthenticationEmailCode", ["code": ["@type": "emailAddressAuthenticationCode", "code": value]], tag: "auth")
        default: return
        }
        requestPending = true
    }
    func refresh() {
        guard authorization == .ready, !loadingFiles else { return }
        guard savedChat != 0 else { send("getMe", tag: "me"); return }
        error = nil; lastMessage = 0; documents = []; loadMore()
    }
    func loadMore() {
        guard savedChat != 0, !loadingFiles else { return }
        loadingFiles = true
        send("getChatHistory", ["chat_id": savedChat, "from_message_id": lastMessage, "offset": 0,
                               "limit": 100, "only_local": false], tag: "history")
    }
    func download(_ document: Document) {
        guard authorization == .ready, document.file.canDownload,
              document.localURL == nil, !pendingDownloads.contains(document.id) else { return }
        guard rangeFile != document.id else { error = "This file is being read by the game. Try again after the read finishes."; return }
        do {
            let values = try cacheRoot.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey])
            guard let available = values.volumeAvailableCapacityForImportantUsage else { throw ClientError.storage }
            let requested = max(document.file.size, document.file.expectedSize) - document.file.downloadedBytes
            var remaining = max(0, requested)
            for other in documents where other.id != document.id && (other.file.downloadActive || pendingDownloads.contains(other.id)) {
                let bytes = max(0, max(other.file.size, other.file.expectedSize) - other.file.downloadedBytes)
                let sum = remaining.addingReportingOverflow(bytes)
                guard !sum.overflow else { throw ClientError.storage }
                remaining = sum.partialValue
            }
            let required = remaining.addingReportingOverflow(256 * 1024 * 1024)
            guard !required.overflow, available >= required.partialValue else { throw ClientError.storage }
        } catch { self.error = "There is not enough available iPhone storage for this download."; return }
        error = nil; pendingDownloads.insert(document.id)
        send("downloadFile", ["file_id": document.id, "priority": 16, "offset": 0, "limit": 0, "synchronous": false], tag: "download", fileID: document.id)
    }
    func pause(_ document: Document) {
        pendingDownloads.remove(document.id)
        send("cancelDownloadFile", ["file_id": document.id, "only_if_pending": false], tag: "pause", fileID: document.id)
    }
    // Export only complete, revalidated bytes. This never edits the installed
    // game or deletes the TDLib copy; the file is visible in PC Games/Downloads.
    func saveToFiles(_ document: Document) {
        guard !exportingFiles.contains(document.id),
              let current = documents.first(where: { $0.id == document.id }),
              let source = current.file.verifiedLocalURL(cacheRoot: cacheRoot) else {
            error = "The complete downloaded file is no longer available. Download it again."
            return
        }
        if let saved = exportedFiles[document.id], FileManager.default.fileExists(atPath: saved.path) { return }
        error = nil; exportingFiles.insert(document.id)
        let destination = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("Downloads", isDirectory: true)
        let name = current.name
        Task {
            do {
                let output = try await Task.detached(priority: .utility) {
                    try TelegramDownloadExport.save(source: source, name: name, downloadsRoot: destination)
                }.value
                exportedFiles[document.id] = output
            } catch {
                self.error = "The file could not be saved. Check available iPhone storage and try again."
            }
            exportingFiles.remove(document.id)
        }
    }
    func disconnect() {
        guard client > 0 else { return }
        let authenticated = authorization == .ready
        authorization = .closing; error = nil
        send(authenticated ? "logOut" : "close", tag: authenticated ? "logout" : "close")
    }

    func beginRange(fileID: Int32) async throws {
        guard authorization == .ready, fileID > 0,
              !pendingDownloads.contains(fileID),
              documents.first(where: { $0.id == fileID })?.file.downloadActive != true,
              rangeFile == nil else { throw RangeError.unavailable }
        rangeFile = fileID
        rangeDownloadStarted = false
    }

    func downloadRange(fileID: Int32, offset: Int64, length: Int64) async throws {
        guard authorization == .ready, rangeFile == fileID, length > 0,
              length <= TelegramRangeReader.maximumReadBytes, offset >= 0,
              offset <= 9_007_199_254_740_991 - length else { throw RangeError.unavailable }
        // Retain the lease until finishRange, including when this request fails
        // or is cancelled: cleanup still needs to stop the started transfer.
        rangeDownloadStarted = true
        _ = try await request("downloadFile", ["file_id": fileID, "priority": 32,
            "offset": offset, "limit": length, "synchronous": true])
    }

    func downloadedPrefix(fileID: Int32, offset: Int64) async throws -> Int64 {
        guard authorization == .ready, rangeFile == fileID else { throw RangeError.unavailable }
        let reply = try await request("getFileDownloadedPrefixSize", ["file_id": fileID, "offset": offset])
        guard reply["@type"] as? String == "fileDownloadedPrefixSize",
              let size = TelegramFileState.integer(reply["size"]), size >= 0 else { throw RangeError.invalidResponse }
        return size
    }

    func readDownloadedRange(fileID: Int32, offset: Int64, length: Int64) async throws -> Data {
        guard authorization == .ready, rangeFile == fileID, length > 0,
              length <= TelegramRangeReader.maximumReadBytes else { throw RangeError.unavailable }
        let reply = try await request("readFilePart", ["file_id": fileID, "offset": offset, "count": length])
        guard reply["@type"] as? String == "data", let encoded = reply["data"] as? String,
              encoded.utf8.count <= ((length + 2) / 3) * 4,
              let bytes = Data(base64Encoded: encoded), bytes.count == length else { throw RangeError.invalidResponse }
        return bytes
    }

    func finishRange(fileID: Int32) async {
        guard rangeFile == fileID else { return }
        let cancelTransfer = rangeDownloadStarted
        rangeFile = nil
        rangeDownloadStarted = false
        if cancelTransfer, client > 0, authorization == .ready {
            send("cancelDownloadFile", ["file_id": fileID, "only_if_pending": false], tag: "range-release")
        }
    }

    // Used by TelegramGameStore (game storage in the user's Saved Messages).
    var savedChatID: Int64 { savedChat }
    /// Receives TDLib updates the downloads screen does not consume itself
    /// (message send results, file upload progress).
    var onUpdate: (([String: Any]) -> Void)?
    /// A single TDLib request answered with its result object.
    func call(_ type: String, _ parameters: [String: Any]) async throws -> [String: Any] {
        guard authorization == .ready else { throw RangeError.unavailable }
        return try await request(type, parameters)
    }

    private enum RangeError: Error { case unavailable, invalidResponse, requestFailed }
    /// TDLib's own error for a request (code 406 must never be shown).
    struct TelegramRequestError: Error { let code: Int; let message: String }
    private func request(_ type: String, _ parameters: [String: Any]) async throws -> [String: Any] {
        let token = UUID().uuidString
        return try await withTaskCancellationHandler {
            try Task.checkCancellation()
            return try await withCheckedThrowingContinuation { continuation in
                send(type, parameters, tag: "range", token: token) { continuation.resume(with: $0) }
            }
        } onCancel: {
            Task { @MainActor [weak self] in
                guard let pending = self?.requests.removeValue(forKey: token) else { return }
                pending.timeout.cancel(); pending.completion?(.failure(CancellationError()))
            }
        }
    }

    private func send(_ type: String, _ parameters: [String: Any] = [:], tag: String, fileID: Int32? = nil,
                      token: String = UUID().uuidString, completion: ((Result<[String: Any], Error>) -> Void)? = nil) {
        guard client > 0 else { completion?(.failure(RangeError.unavailable)); return }
        var request = parameters; request["@type"] = type; request["@extra"] = token
        guard let data = try? JSONSerialization.data(withJSONObject: request),
              let json = String(data: data, encoding: .utf8) else { completion?(.failure(RangeError.invalidResponse)); return }
        let timeout = Task { @MainActor [weak self] in
            do { try await Task.sleep(for: .seconds(60)) } catch { return }
            guard let self, let request = self.requests.removeValue(forKey: token) else { return }
            if let completion = request.completion {
                completion(.failure(RangeError.unavailable)); return
            }
            if request.tag == "auth" { self.requestPending = false }
            if request.tag == "history" { self.loadingFiles = false }
            if request.tag == "parameters" { self.parametersSent = false }
            if request.tag == "logout" { self.authorization = .ready }
            if request.tag == "close" { self.authorization = .unsupported }
            if request.tag == "download", let id = request.fileID { self.pendingDownloads.remove(id) }
            self.error = "The connection is taking too long. Check your connection and try again."
        }
        requests[token] = Request(tag: tag, fileID: fileID, timeout: timeout, completion: completion)
        json.withCString { pcgr_telegram_send(client, $0) }
    }
    private func receive(_ object: [String: Any]) {
        let request = (object["@extra"] as? String).flatMap { requests.removeValue(forKey: $0) }
        request?.timeout.cancel()
        let tag = request?.tag
        let type = object["@type"] as? String ?? ""
        if type == "updateConnectionState", let connection = object["state"] as? [String: Any],
           let phase = connection["@type"] as? String,
           ["connectionStateWaitingForNetwork", "connectionStateConnectingToProxy", "connectionStateConnecting",
            "connectionStateUpdating", "connectionStateReady"].contains(phase) {
            connectionPhase = phase
        }
        if type == "error", let code = TelegramFileState.integer(object["code"]) {
            failedRequest = tag
            failedRequestCode = Int(exactly: code)
        }
        if tag == "range-release" { return }
        if let completion = request?.completion {
            if type == "error" {
                completion(.failure(TelegramRequestError(code: Int(TelegramFileState.integer(object["code"]) ?? 0),
                                                         message: object["message"] as? String ?? "")))
            }
            else { completion(.success(object)) }
            return
        }
        if type == "error" {
            if tag == "auth" { requestPending = false }
            if tag == "history" { loadingFiles = false }
            if tag == "parameters" { parametersSent = false }
            if tag == "logout" { authorization = .ready }
            if tag == "close" { authorization = .unsupported }
            if tag == "download", let id = request?.fileID { pendingDownloads.remove(id) }
            let code = TelegramFileState.integer(object["code"]) ?? 0
            // TDLib explicitly forbids processing or showing error 406 text.
            error = code == 429 ? "Too many attempts. Please wait before trying again." : "The request could not complete. Check your connection and try again."
            return
        }
        if tag == "auth" { requestPending = false }
        if tag == "download", let id = request?.fileID { pendingDownloads.remove(id) }
        if type == "updateAuthorizationState", let state = object["authorization_state"] as? [String: Any] { updateAuthorization(state); return }
        if type.hasPrefix("authorizationState") { updateAuthorization(object); return }
        if type == "updateFile", let file = object["file"] as? [String: Any] { updateFile(file); onUpdate?(object); return }
        if type == "updateMessageSendSucceeded" || type == "updateMessageSendFailed" { onUpdate?(object); return }
        if type == "file" { updateFile(object); return }
        if tag == "me", let id = TelegramFileState.integer(object["id"]) {
            me = id; accountName = object["first_name"] as? String ?? "Connected"
            send("createPrivateChat", ["user_id": id, "force": false], tag: "saved-chat")
        } else if tag == "saved-chat", let id = TelegramFileState.integer(object["id"]) {
            savedChat = id; refresh()
        } else if tag == "history" {
            loadingFiles = false
            guard let messages = object["messages"] as? [[String: Any]] else { return }
            let previous = lastMessage
            hasMore = !messages.isEmpty
            for message in messages {
                if let id = TelegramFileState.integer(message["id"]) { lastMessage = id }
                guard let content = message["content"] as? [String: Any], content["@type"] as? String == "messageDocument",
                      let doc = content["document"] as? [String: Any], let name = doc["file_name"] as? String,
                      let file = doc["document"] as? [String: Any], let state = TelegramFileState(json: file),
                      !documents.contains(where: { $0.id == state.id }) else { continue }
                documents.append(Document(id: state.id, name: name, file: state, localURL: state.verifiedLocalURL(cacheRoot: cacheRoot)))
            }
            if lastMessage == previous { hasMore = false }
        }
    }
    private func updateFile(_ json: [String: Any]) {
        guard let file = TelegramFileState(json: json), let index = documents.firstIndex(where: { $0.id == file.id }) else { return }
        documents[index].file = file; documents[index].localURL = file.verifiedLocalURL(cacheRoot: cacheRoot)
        if file.downloadActive || documents[index].localURL != nil { pendingDownloads.remove(file.id) }
    }
    private func updateAuthorization(_ state: [String: Any]) {
        requestPending = false
        switch state["@type"] as? String {
        case "authorizationStateWaitTdlibParameters":
            guard !parametersSent, let credentials, let key else { return }
            parametersSent = true
            send("setTdlibParameters", ["use_test_dc": false, "database_directory": databaseRoot.path,
                 "files_directory": cacheRoot.path, "database_encryption_key": key.base64EncodedString(),
                 "use_file_database": true, "use_chat_info_database": true, "use_message_database": true,
                 "use_secret_chats": false, "api_id": credentials.id, "api_hash": credentials.hash,
                 "system_language_code": Locale.current.language.languageCode?.identifier ?? "en",
                 "device_model": "iPhone", "system_version": ProcessInfo.processInfo.operatingSystemVersionString,
                 "application_version": "1.0"], tag: "parameters")
        case "authorizationStateWaitPhoneNumber": authorization = .phone
        case "authorizationStateWaitCode":
            let info = state["code_info"] as? [String: Any], delivery = info?["type"] as? [String: Any]
            authorization = .code(delivery?["@type"] as? String == "authenticationCodeTypeTelegramMessage" ? "Enter the code sent to your existing Telegram session." : "Enter the verification code Telegram sent you.")
        case "authorizationStateWaitPassword": authorization = .password(state["password_hint"] as? String ?? "")
        case "authorizationStateWaitEmailAddress": authorization = .email
        case "authorizationStateWaitEmailCode": authorization = .emailCode((state["code_info"] as? [String: Any])?["email_address_pattern"] as? String ?? "")
        case "authorizationStateWaitOtherDeviceConfirmation":
            if let text = state["link"] as? String, let url = URL(string: text), url.scheme == "tg" { authorization = .confirmElsewhere(url) }
            else { authorization = .unsupported }
        case "authorizationStateReady": authorization = .ready; error = nil; send("getMe", tag: "me")
        case "authorizationStateLoggingOut", "authorizationStateClosing": authorization = .closing
        case "authorizationStateClosed":
            for request in requests.values {
                request.timeout.cancel(); request.completion?(.failure(RangeError.unavailable))
            }
            rangeFile = nil
            rangeDownloadStarted = false
            client = 0; parametersSent = false; key = nil; requests = [:]; documents = []; pendingDownloads = []
            me = 0; savedChat = 0; lastMessage = 0; accountName = ""; loadingFiles = false; hasMore = false
            authorization = .disconnected
        default: authorization = .unsupported
        }
    }
    private func databaseKey() throws -> Data {
        var query: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: "local.PCGameRuntime.Telegram", kSecAttrAccount as String: "database-key"]
        // The earlier product stored this exact item in its profile's first
        // access group. Pin the lookup so a later build's newly created item
        // in the application-ID group cannot shadow the original key.
        if let group = Bundle.main.object(forInfoDictionaryKey: "TelegramDatabaseAccessGroup") as? String {
            guard !group.isEmpty, !group.contains("$(") else { throw ClientError.keychain }
            query[kSecAttrAccessGroup as String] = group
        }
        var lookup = query; lookup[kSecReturnData as String] = true
        var result: CFTypeRef?
        let status = SecItemCopyMatching(lookup as CFDictionary, &result)
        if status == errSecSuccess, let key = result as? Data, key.count == 32 { return key }
        guard status == errSecItemNotFound else { throw ClientError.keychain }
        // Never generate a replacement key for an existing encrypted session.
        // Losing access must preserve that database for account recovery.
        guard !FileManager.default.fileExists(atPath: databaseRoot.appendingPathComponent("td.binlog").path)
        else { throw ClientError.keychain }
        var bytes = [UInt8](repeating: 0, count: 32)
        guard SecRandomCopyBytes(kSecRandomDefault, bytes.count, &bytes) == errSecSuccess else { throw ClientError.keychain }
        let key = Data(bytes); var add = query; add[kSecValueData as String] = key
        add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        guard SecItemAdd(add as CFDictionary, nil) == errSecSuccess else { throw ClientError.keychain }
        return key
    }
    private enum ClientError: Error { case unavailable, keychain, storage }
}
