
// MARK: - HALLOW (lean): Telegram as the game's storage. Sign in, upload the game's files, stream them back while playing.
import Security
import TDLibFramework

/// One Telegram account through TDLib's JSON interface. Files go to the account's Saved Messages (private to the user).
final class TelegramLink: ObservableObject {
    static let shared = TelegramLink()
    enum Step { case starting, phone, code, password, ready, failed }
    @Published var step: Step = .starting
    @Published var status = "Connecting to Telegram…"
    @Published var account = ""
    @Published var uploadNote = ""
    @Published var uploading = false
    @Published private(set) var gtaIntakeNote = ""
    @Published private(set) var index: [String: String] = [:]          // file name in the game package -> Telegram remote file id

    private var client: Int32 = 0, started = false, counter = 0, savedChat: Int64 = 0
    private var handlers: [String: ([String: Any]) -> Void] = [:]
    private var pendingUploads: [Int64: String] = [:]                    // temporary message id -> file name
    private var singleUploads: [Int64: (String, (Bool) -> Void)] = [:]    // uploadOne: temporary message id -> file name, completion
    private var rebuiltIndex = false
    /// Each file is sent from a temporary copy that is deleted once Telegram has it, so TDLib cannot later hand the game back from
    /// a local file: every play downloads over the network, as on a phone that never had the game.
    private var uploadCopies: [String: URL] = [:]
    private var uploadQueue: [(name: String, url: URL)] = []
    private var uploadTotal = 0, uploadDoneCount = 0, uploadBytes: Int64 = 0, uploadStarted = 0.0
    private(set) var downloads = 0, downloadBytes: Int64 = 0, downloadSeconds = 0.0
    /// Telegram's notices that it slowed this account's uploads or downloads (non-Premium accounts that move large amounts).
    private(set) var speedLimitNotices = 0
    /// Uploads that went out at once (Telegram takes several files side by side faster than one after another).
    var uploadParallel = 4
    private var uploadsInFlight = 0
    private let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    private var indexURL: URL { documents.appendingPathComponent("telegram-index.json") }
    var playFolder: URL { documents.appendingPathComponent("telegram-play") }

    func start() {
        guard !started else { return }
        started = true
        if let d = try? Data(contentsOf: indexURL), let m = try? JSONSerialization.jsonObject(with: d) as? [String: String] { index = m }
        _ = td_execute("{\"@type\":\"setLogVerbosityLevel\",\"new_verbosity_level\":1}")
        client = td_create_client_id()
        let id = client
        Thread.detachNewThread { [weak self] in
            while true {
                guard let raw = td_receive(1.0) else { continue }
                let text = String(cString: raw)
                guard let data = text.data(using: .utf8), let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { continue }
                if let c = obj["@client_id"] as? Int, c != Int(id) { continue }
                DispatchQueue.main.async { self?.handle(obj) }
            }
        }
        send(["@type": "getOption", "name": "version"])
    }

    func send(_ query: [String: Any], then: (([String: Any]) -> Void)? = nil) {
        var q = query
        if let then { counter += 1; let tag = "q\(counter)"; q["@extra"] = tag; handlers[tag] = then }
        guard let data = try? JSONSerialization.data(withJSONObject: q), let text = String(data: data, encoding: .utf8) else { return }
        td_send(client, text)
    }

    func sendPhone(_ phone: String) { status = "Sending the code…"; send(["@type": "setAuthenticationPhoneNumber", "phone_number": phone.filter { !$0.isWhitespace }], then: failNote) }
    func sendCode(_ code: String) { status = "Checking the code…"; send(["@type": "checkAuthenticationCode", "code": code.filter { $0.isNumber }], then: failNote) }
    func sendPassword(_ password: String) { status = "Checking the password…"; send(["@type": "checkAuthenticationPassword", "password": password], then: failNote) }
    private func failNote(_ r: [String: Any]) { if r["@type"] as? String == "error" { status = "Telegram: " + ((r["message"] as? String) ?? "error") } }

    private func handle(_ o: [String: Any]) {
        if let tag = o["@extra"] as? String, let h = handlers.removeValue(forKey: tag) { h(o); return }
        switch o["@type"] as? String {
        case "updateAuthorizationState":
            if let st = o["authorization_state"] as? [String: Any] { authorization(st) }
        case "updateFile":
            if let f = o["file"] as? [String: Any], let remote = f["remote"] as? [String: Any], uploading {
                let sent = (remote["uploaded_size"] as? Int64) ?? Int64((remote["uploaded_size"] as? Int) ?? 0), size = (f["size"] as? Int64) ?? Int64((f["size"] as? Int) ?? 0)
                if size > 0 { uploadNote = String(format: "Uploading %d of %d: %.1f of %.1f MB", uploadDoneCount + 1, uploadTotal, Double(sent) / 1_048_576, Double(size) / 1_048_576) }
            }
        case "updateSpeedLimitNotification":
            speedLimitNotices += 1
            NSLog("CELLS TELEGRAM speed limit notice upload=%@ count=%lld", (o["is_upload"] as? Bool ?? false) ? "yes" : "no", Int64(speedLimitNotices))
        case "updateMessageSendSucceeded":
            if let old = (o["old_message_id"] as? Int64) ?? (o["old_message_id"] as? Int).map(Int64.init), let single = singleUploads.removeValue(forKey: old) {
                let name = single.0, done = single.1
                if let m = o["message"] as? [String: Any], let c = m["content"] as? [String: Any], let d = c["document"] as? [String: Any], let doc = d["document"] as? [String: Any],
                   let remote = doc["remote"] as? [String: Any], let rid = remote["id"] as? String { index[name] = rid; saveIndex(); NSLog("CELLS TELEGRAM uploaded %@", name) }
                done(true); return
            }
            guard let old = (o["old_message_id"] as? Int64) ?? (o["old_message_id"] as? Int).map(Int64.init), let name = pendingUploads.removeValue(forKey: old) else { return }
            if let m = o["message"] as? [String: Any], let c = m["content"] as? [String: Any], let d = c["document"] as? [String: Any], let doc = d["document"] as? [String: Any],
               let remote = doc["remote"] as? [String: Any], let rid = remote["id"] as? String {
                index[name] = rid; saveIndex(); NSLog("CELLS TELEGRAM uploaded %@", name)
                if let c = uploadCopies.removeValue(forKey: name) { try? FileManager.default.removeItem(at: c) }
                if let s = doc["size"] as? Int { uploadBytes += Int64(s) }
            }
            uploadDoneCount += 1; uploadsInFlight -= 1; uploadNext()
        case "updateMessageSendFailed":
            if let old = (o["old_message_id"] as? Int64) ?? (o["old_message_id"] as? Int).map(Int64.init), let single = singleUploads.removeValue(forKey: old) { single.1(false); return }
            if let old = (o["old_message_id"] as? Int64) ?? (o["old_message_id"] as? Int).map(Int64.init), let name = pendingUploads.removeValue(forKey: old) {
                uploadsInFlight -= 1
                if let c = uploadCopies.removeValue(forKey: name) { try? FileManager.default.removeItem(at: c) }
                uploadNote = "Upload of \(name) failed: \((o["error"] as? [String: Any])?["message"] as? String ?? "error")"; uploading = false; uploadQueue = []
            }
        default: break
        }
    }

    private func authorization(_ st: [String: Any]) {
        switch st["@type"] as? String {
        case "authorizationStateWaitTdlibParameters":
            guard let keys = credentials() else { step = .failed; status = "Telegram app keys are missing from this build"; return }
            let id = keys.0, hash = keys.1
            let root = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("Telegram")
            try? FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
            send(["@type": "setTdlibParameters", "use_test_dc": false, "database_directory": root.appendingPathComponent("database").path, "files_directory": root.appendingPathComponent("files").path,
                  "database_encryption_key": databaseKey().base64EncodedString(), "use_file_database": true, "use_chat_info_database": true, "use_message_database": true,
                  "use_secret_chats": false, "api_id": id, "api_hash": hash, "system_language_code": "en", "device_model": "iPhone",
                  "system_version": ProcessInfo.processInfo.operatingSystemVersionString, "application_version": "1.0"], then: failNote)
        case "authorizationStateWaitPhoneNumber": step = .phone; status = "Sign in to Telegram"
        case "authorizationStateWaitCode": step = .code; status = "Enter the code Telegram sent you"
        case "authorizationStateWaitPassword": step = .password; status = "Enter your two-step verification password"
        case "authorizationStateReady":
            step = .ready; status = "Connected to Telegram"
            NSLog("CELLS TELEGRAM signed in")
            openSaved { [weak self] in
                if LaunchArgs.all.contains("-gta-intake") { self?.beginGTAIntake() }
            }
        case "authorizationStateClosed": step = .failed; status = "Telegram session closed"
        default: break
        }
    }

    /// The account's Saved Messages chat, where the game's files are kept.
    private func openSaved(_ then: @escaping () -> Void) {
        if savedChat != 0 { then(); return }
        send(["@type": "getMe"]) { [weak self] me in
            guard let self else { return }
            guard let uid = (me["id"] as? Int64) ?? (me["id"] as? Int).map(Int64.init) ?? (me["id"] as? NSNumber)?.int64Value else {
                self.uploadNote = "Telegram did not return the account: \(me["message"] as? String ?? "unknown")"; NSLog("CELLS TELEGRAM getMe failed %@", "\(me)"); return
            }
            self.account = [me["first_name"] as? String, me["last_name"] as? String].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " ")
            self.send(["@type": "createPrivateChat", "user_id": uid, "force": false]) { chat in
                self.savedChat = (chat["id"] as? Int64) ?? (chat["id"] as? NSNumber)?.int64Value ?? 0
                NSLog("CELLS TELEGRAM saved messages %@", self.savedChat != 0 ? "open" : "failed: \(chat)")
                if self.savedChat != 0 { then() } else { self.uploadNote = "Could not open Saved Messages" }
            }
        }
    }

    private func credentials() -> (Int32, String)? {
        guard let url = Bundle.main.url(forResource: "Data", withExtension: nil)?.appendingPathComponent("TelegramConfig.plist"), let data = try? Data(contentsOf: url),
              let v = try? PropertyListSerialization.propertyList(from: data, format: nil) as? [String: Any],
              let id = v["api_id"] as? NSNumber, let hash = v["api_hash"] as? String, hash.count == 32 else { return nil }
        return (id.int32Value, hash)
    }

    private func databaseKey() -> Data {
        let base: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "hallow.tdlib", kSecAttrAccount as String: "database"]
        var q = base; q[kSecReturnData as String] = true; var out: CFTypeRef?
        if SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let d = out as? Data { return d }
        var bytes = [UInt8](repeating: 0, count: 32); _ = SecRandomCopyBytes(kSecRandomDefault, bytes.count, &bytes); let d = Data(bytes)
        var add = base; add[kSecValueData as String] = d; add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        SecItemAdd(add as CFDictionary, nil); return d
    }

    /// Forget which files of a game were sent, so the next upload sends them all again (a re-baked game). Done once per launch.
    private var forgotten: Set<String> = []
    func forgetUploads(prefix: String) {
        guard !forgotten.contains(prefix) else { return }
        forgotten.insert(prefix); let n = index.keys.filter { $0.hasPrefix(prefix) }.count
        index = index.filter { !$0.key.hasPrefix(prefix) }; saveIndex(); NSLog("CELLS TELEGRAM forgot %lld uploaded files of %@", Int64(n), prefix)
    }

    private func saveIndex() { if let d = try? JSONSerialization.data(withJSONObject: index, options: [.sortedKeys]) { try? d.write(to: indexURL, options: .atomic) } }

    /// Developer intake only: existing GTA documents are read through this app's
    /// own signed-in account. No upload, deletion or Play readiness is performed.
    private var gtaIntakeStarted = false
    private func beginGTAIntake() {
        guard !gtaIntakeStarted else { return }; gtaIntakeStarted = true
        Task { @MainActor in await recoverGTAInput() }
    }

    @MainActor private func intakeCall(_ query: [String: Any], timeout: Double = 30) async throws -> [String: Any] {
        try await withCheckedThrowingContinuation { continuation in
            counter += 1; let tag = "gta-intake-\(counter)"
            handlers[tag] = { reply in
                if reply["@type"] as? String == "error" {
                    continuation.resume(throwing: GTAIntakeError.invalid("Telegram: \(reply["message"] as? String ?? "request failed")"))
                } else { continuation.resume(returning: reply) }
            }
            var q = query; q["@extra"] = tag; send(q)
            DispatchQueue.main.asyncAfter(deadline: .now() + timeout) { [weak self] in
                guard self?.handlers.removeValue(forKey: tag) != nil else { return }
                continuation.resume(throwing: GTAIntakeError.invalid("Telegram request timed out"))
            }
        }
    }

    @MainActor private func recoverGTAInput() async {
        // Developer copy-to can create an input directory whose owner differs
        // from the app's. Treat that directory as read-only and create all
        // output directly beneath the app-owned Documents directory.
        let inputRoot = documents.appendingPathComponent("GTAIntake", isDirectory: true)
        let root = documents.appendingPathComponent("GTAIntakeOutput", isDirectory: true)
        var result: [String: Any] = ["schema": 1, "status": "INCOMPLETE", "startedUTC": ISO8601DateFormatter().string(from: Date()),
            "game": "GTA5", "messagesSent": 0, "gameplayQualified": false, "gameExecuted": false, "gameAssetsModified": false,
            "scope": "Existing Telegram documents and two bounded source archives for stored-view preparation"]
        func write() { if let data = try? JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys]) { try? data.write(to: root.appendingPathComponent("result.json"), options: .atomic) } }
        do {
            try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
            let requestData = try Data(contentsOf: inputRoot.appendingPathComponent("request.json"))
            let request = try JSONSerialization.jsonObject(with: requestData) as? [String: Any]
            guard let run = request?["runID"] as? String, !run.isEmpty, run.count <= 80,
                  run.utf8.allSatisfy({ (48...57).contains($0) || (65...90).contains($0) || (97...122).contains($0) || $0 == 45 || $0 == 95 }),
                  let request else { throw GTAIntakeError.invalid("Invalid GTA intake request") }
            let mode = request["mode"] as? String ?? "archives"
            guard mode == "archives" || mode == "ranges", !uploading else { throw GTAIntakeError.invalid("Unsupported or busy GTA intake") }
            result["runID"] = run
            let raw = try Data(contentsOf: inputRoot.appendingPathComponent("manifest.json"))
            let digest = SHA256.hash(data: raw).map { String(format: "%02x", $0) }.joined()
            guard request["manifestSHA256"] as? String == digest else { throw GTAIntakeError.invalid("GTA manifest binding changed") }
            let manifest = try GTAStoredManifest.decode(raw)
            result["manifestSHA256"] = digest; result["declaredFiles"] = manifest.files.count
            gtaIntakeNote = "Checking your existing GTA upload in Telegram…"; write()
            let me = try await intakeCall(["@type": "getMe"])
            guard me["@type"] as? String == "user", try GTAIntakeValidation.integer(me["id"]) == manifest.chat,
                  savedChat == manifest.chat else { throw GTAIntakeError.invalid("GTA manifest belongs to a different Telegram account") }
            result["accountMatchesManifest"] = true
            if mode == "ranges" {
                guard let requested = request["ranges"] else { throw GTAIntakeError.invalid("No GTA ranges supplied") }
                let ranges = try JSONDecoder().decode([GTAReadRange].self, from: JSONSerialization.data(withJSONObject: requested))
                try GTAReadRange.validate(ranges, manifest: manifest)
                result["scope"] = "Bounded original archive ranges for actual world-placement and material preparation"
                result["requestedRanges"] = ranges.count; write()
                let output = root.appendingPathComponent(run, isDirectory: true)
                guard !FileManager.default.fileExists(atPath: output.path) else { throw GTAIntakeError.invalid("Use a fresh GTA range run ID") }
                try FileManager.default.createDirectory(at: output, withIntermediateDirectories: false)
                result["recoveredRanges"] = try await recoverGTARanges(ranges, manifest: manifest, output: output)
                result["status"] = "EXISTING_GTA_TELEGRAM_RANGES_RECOVERED_IN_NEW_HALLOW"
                result["finishedUTC"] = ISO8601DateFormatter().string(from: Date()); write()
                gtaIntakeNote = "GTA source ranges recovered for world preparation."
                NSLog("CELLS GTA range intake complete ranges=%lld", Int64(ranges.count))
                return
            }
            guard let hashes = request["selectedArchiveSHA256"] as? [String: String],
                  Set(hashes.keys) == Set(["common.rpf", "x64a.rpf"]) else { throw GTAIntakeError.invalid("Invalid GTA archive request") }
            let parts = manifest.files.flatMap { $0.parts }
            var resolved: [Int64: [String: Any]] = [:]
            for start in stride(from: 0, to: parts.count, by: 100) {
                let group = Array(parts[start..<min(start + 100, parts.count)])
                let reply = try await intakeCall(["@type": "getMessages", "chat_id": manifest.chat, "message_ids": group.map { $0.message }])
                let checked = try GTAIntakeValidation.documents(reply, parts: group, chat: manifest.chat)
                resolved.merge(checked) { first, _ in first }
                result["resolvedParts"] = resolved.count; write()
            }
            let output = root.appendingPathComponent(run, isDirectory: true)
            guard !FileManager.default.fileExists(atPath: output.path) else { throw GTAIntakeError.invalid("Use a fresh GTA intake run ID") }
            try FileManager.default.createDirectory(at: output, withIntermediateDirectories: false)
            var recovered: [[String: Any]] = []
            for name in hashes.keys.sorted() {
                guard let file = manifest.files.first(where: { $0.path == name }), file.size > 0, file.size <= 64 * 1_048_576,
                      file.parts.count == 1, let part = file.parts.first, let document = resolved[part.message] else {
                    throw GTAIntakeError.invalid("Missing bounded GTA archive: \(name)")
                }
                gtaIntakeNote = "Reading \(name) from your GTA upload…"
                let id = try GTAIntakeValidation.integer(document["id"])
                let wasCached = (document["local"] as? [String: Any])?["is_downloading_completed"] as? Bool ?? false
                let downloaded = try await intakeCall(["@type": "downloadFile", "file_id": id, "priority": 8, "offset": 0, "limit": 0, "synchronous": true], timeout: 180)
                guard downloaded["@type"] as? String == "file", try GTAIntakeValidation.integer(downloaded["id"]) == id,
                      try GTAIntakeValidation.integer(downloaded["size"]) == file.size,
                      let local = downloaded["local"] as? [String: Any], local["is_downloading_completed"] as? Bool == true,
                      let path = local["path"] as? String, !path.isEmpty, let expected = hashes[name] else {
                    throw GTAIntakeError.invalid("Telegram did not complete \(name)")
                }
                let destination = output.appendingPathComponent(name), source = URL(fileURLWithPath: path), bytes = file.size
                let actual = try await Task.detached(priority: .utility) {
                    try GTAIntakeValidation.copyArchive(from: source, to: destination, bytes: bytes, expectedSHA256: expected)
                }.value
                recovered.append(["path": name, "bytes": bytes, "sha256": actual, "tdlibAlreadyCached": wasCached])
                result["recoveredArchives"] = recovered; write()
            }
            result["status"] = "EXISTING_GTA_TELEGRAM_INPUT_VERIFIED_IN_NEW_HALLOW"
            result["finishedUTC"] = ISO8601DateFormatter().string(from: Date()); write()
            gtaIntakeNote = "Your GTA upload is connected: \(manifest.files.count) files, \(parts.count) parts. Source archives verified. GTA scene preparation is still required."
            NSLog("CELLS GTA intake complete files=%lld parts=%lld", Int64(manifest.files.count), Int64(parts.count))
        } catch {
            result["error"] = error.localizedDescription; result["finishedUTC"] = ISO8601DateFormatter().string(from: Date()); write()
            gtaIntakeNote = "GTA preparation: \(error.localizedDescription)"; NSLog("CELLS GTA intake stopped %@", error.localizedDescription)
        }
    }

    @MainActor private func recoverGTARanges(_ ranges: [GTAReadRange], manifest: GTAStoredManifest, output: URL) async throws -> [[String: Any]] {
        // Resolve only messages intersecting this request. Retain the exact chat,
        // message and size binding; file IDs alone are session-local references.
        var selected: [Int64: GTAStoredManifest.Part] = [:]
        for range in ranges {
            guard let file = manifest.files.first(where: { $0.path == range.path }) else { throw GTAIntakeError.invalid("Unknown range file") }
            for slice in try range.slices(in: file) { selected[slice.part.message] = slice.part }
        }
        let parts = selected.values.sorted { $0.message < $1.message }
        var resolved: [Int64: [String: Any]] = [:]
        for start in stride(from: 0, to: parts.count, by: 100) {
            let group = Array(parts[start..<min(start + 100, parts.count)])
            let reply = try await intakeCall(["@type": "getMessages", "chat_id": manifest.chat, "message_ids": group.map { $0.message }])
            resolved.merge(try GTAIntakeValidation.documents(reply, parts: group, chat: manifest.chat)) { first, _ in first }
        }
        var recovered: [[String: Any]] = []
        for range in ranges {
            guard let file = manifest.files.first(where: { $0.path == range.path }) else { throw GTAIntakeError.invalid("Unknown range file") }
            gtaIntakeNote = "Reading GTA world data: \(range.path)…"
            var bytes = Data(), sources: [[String: Any]] = []
            for slice in try range.slices(in: file) {
                guard let document = resolved[slice.part.message] else { throw GTAIntakeError.invalid("Unresolved range source") }
                let id = try GTAIntakeValidation.integer(document["id"])
                func available() async throws -> Int64 {
                    let reply = try await intakeCall(["@type": "getFileDownloadedPrefixSize", "file_id": id, "offset": slice.offset])
                    guard reply["@type"] as? String == "fileDownloadedPrefixSize" else { throw GTAIntakeError.invalid("Invalid range availability response") }
                    return try GTAIntakeValidation.integer(reply["size"])
                }
                let before = try await available()
                if before < slice.length {
                    let downloaded = try await intakeCall(["@type": "downloadFile", "file_id": id, "priority": 8,
                        "offset": slice.offset, "limit": slice.length, "synchronous": true], timeout: 180)
                    guard downloaded["@type"] as? String == "file", try GTAIntakeValidation.integer(downloaded["id"]) == id,
                          try GTAIntakeValidation.integer(downloaded["size"]) == slice.part.size else {
                        throw GTAIntakeError.invalid("Range download source changed")
                    }
                }
                guard try await available() >= slice.length else { throw GTAIntakeError.invalid("Requested contiguous GTA range is unavailable") }
                let current = try await intakeCall(["@type": "getFile", "file_id": id])
                guard current["@type"] as? String == "file", try GTAIntakeValidation.integer(current["id"]) == id,
                      try GTAIntakeValidation.integer(current["size"]) == slice.part.size,
                      let local = current["local"] as? [String: Any], let path = local["path"] as? String, !path.isEmpty else {
                    throw GTAIntakeError.invalid("No matching GTA range cache file")
                }
                let initialURL = URL(fileURLWithPath: path)
                let block = try await GTAIntakeValidation.readRangeFollowingMove(
                    from: URL(fileURLWithPath: path), offset: slice.offset, length: slice.length) {
                    // A file can move after getFile; refresh both the source
                    // identity and contiguous-range proof before retrying.
                    let stillAvailable = try await available() >= slice.length
                    let refreshed = try await intakeCall(["@type": "getFile", "file_id": id])
                    guard refreshed["@type"] as? String == "file", try GTAIntakeValidation.integer(refreshed["id"]) == id,
                          try GTAIntakeValidation.integer(refreshed["size"]) == slice.part.size,
                          let local = refreshed["local"] as? [String: Any], let path = local["path"] as? String, !path.isEmpty else {
                        throw GTAIntakeError.invalid("No matching GTA range cache file after move")
                    }
                    if !stillAvailable {
                        guard URL(fileURLWithPath: path) == initialURL, !FileManager.default.fileExists(atPath: path) else {
                            throw GTAIntakeError.invalid("Requested GTA range became unavailable")
                        }
                        return initialURL
                    }
                    return URL(fileURLWithPath: path)
                } repairMissing: {
                    // Reset TDLib's local record only when the same path is
                    // absent and this exact message has a completed remote
                    // copy. The file is confirmed absent immediately before
                    // requesting TDLib's local cache reset.
                    let fresh = try await intakeCall(["@type": "getFile", "file_id": id])
                    guard fresh["@type"] as? String == "file", try GTAIntakeValidation.integer(fresh["id"]) == id,
                          try GTAIntakeValidation.integer(fresh["size"]) == slice.part.size,
                          let local = fresh["local"] as? [String: Any], let latest = local["path"] as? String,
                          URL(fileURLWithPath: latest) == initialURL, latest.hasPrefix("/"),
                          !FileManager.default.fileExists(atPath: latest), local["can_be_downloaded"] as? Bool == true,
                          let remote = fresh["remote"] as? [String: Any], let remoteID = remote["id"] as? String,
                          !remoteID.isEmpty, remote["is_uploading_completed"] as? Bool == true else {
                        throw GTAIntakeError.invalid("Missing GTA cache cannot be safely refreshed")
                    }
                    let cleared = try await intakeCall(["@type": "deleteFile", "file_id": id])
                    guard cleared["@type"] as? String == "ok" else { throw GTAIntakeError.invalid("GTA cache reset failed") }
                    let downloaded = try await intakeCall(["@type": "downloadFile", "file_id": id, "priority": 8,
                        "offset": slice.offset, "limit": slice.length, "synchronous": true], timeout: 180)
                    guard downloaded["@type"] as? String == "file", try GTAIntakeValidation.integer(downloaded["id"]) == id,
                          try GTAIntakeValidation.integer(downloaded["size"]) == slice.part.size,
                          try await available() >= slice.length,
                          let local = downloaded["local"] as? [String: Any], let path = local["path"] as? String, !path.isEmpty else {
                        throw GTAIntakeError.invalid("GTA range could not be downloaded after cache reset")
                    }
                    return URL(fileURLWithPath: path)
                }
                bytes.append(block)
                sources.append(["message": slice.part.message, "partOffset": slice.part.offset, "offset": slice.offset,
                    "length": slice.length, "alreadyAvailable": before >= slice.length])
            }
            guard Int64(bytes.count) == range.length else { throw GTAIntakeError.invalid("Incomplete logical GTA range") }
            let destination = output.appendingPathComponent(range.id + ".bin")
            guard !FileManager.default.fileExists(atPath: destination.path) else { throw GTAIntakeError.invalid("Duplicate GTA range output") }
            try bytes.write(to: destination, options: .atomic)
            let hash = SHA256.hash(data: bytes).map { String(format: "%02x", $0) }.joined()
            recovered.append(["id": range.id, "path": range.path, "offset": range.offset, "length": range.length,
                "sha256": hash, "sources": sources])
            NSLog("CELLS GTA source range %@ bytes=%lld", range.id, range.length)
        }
        return recovered
    }

    /// Every file of a game folder in the app, sent one after another to Saved Messages; names are kept relative to the folder.
    @Published var uploadFinished = false

    func upload(folder: URL, prefix: String) {
        guard step == .ready, !uploading else { NSLog("CELLS TELEGRAM upload refused step=%@ uploading=%@", "\(step)", uploading ? "yes" : "no"); return }
        if savedChat == 0 { uploadNote = "Opening Saved Messages…"; openSaved { [weak self] in self?.upload(folder: folder, prefix: prefix) }; return }
        var files: [(name: String, url: URL)] = []
        if let e = FileManager.default.enumerator(at: folder, includingPropertiesForKeys: [.isRegularFileKey]) {
            for case let u as URL in e where (try? u.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile) == true {
                files.append((name: prefix + u.standardizedFileURL.path.replacingOccurrences(of: folder.standardizedFileURL.path + "/", with: ""), url: u))
            }
        }
        files.sort { $0.name < $1.name }
        uploadQueue = files.filter { index[$0.name] == nil }; uploadTotal = uploadQueue.count; uploadDoneCount = 0; uploadBytes = 0; uploadStarted = CACurrentMediaTime()
        NSLog("CELLS TELEGRAM upload start files=%lld new=%lld folder=%@", Int64(files.count), Int64(uploadQueue.count), folder.path)
        if files.isEmpty, !rebuiltIndex, !index.keys.contains(where: { $0.hasPrefix(prefix) }) {
            // another phone, or this one after a reinstall: the game may already be in Saved Messages
            uploadNote = "Looking for \(folder.lastPathComponent) in Saved Messages…"
            rebuildIndex { [weak self] _ in self?.upload(folder: folder, prefix: prefix) }; return
        }
        if files.isEmpty {
            // the app no longer carries this game (it went to Telegram on an earlier run): play from Telegram
            let have = index.keys.filter { $0.hasPrefix(prefix) }.count
            if have > 0 { uploadNote = "\(have) files of \(folder.lastPathComponent) are already in Telegram"; NSLog("CELLS TELEGRAM upload none here, %lld already in Telegram", Int64(have)); uploadFinished = true; return }
            uploadNote = "No game files found in \(folder.lastPathComponent)"; return
        }
        if uploadQueue.isEmpty { uploadNote = "All \(files.count) files are already in Telegram"; uploadFinished = true; return }
        uploadNote = "Uploading 1 of \(uploadTotal)…"; uploading = true; uploadsInFlight = 0
        for _ in 0..<max(1, uploadParallel) { uploadNext() }
    }

    private func uploadNext() {
        guard !uploadQueue.isEmpty else {
            if uploading, uploadsInFlight <= 0 { uploading = false; uploadFinished = true; let s = CACurrentMediaTime() - uploadStarted
                uploadNote = String(format: "Uploaded %d files, %.1f MB in %.0f s (%.1f MB/s)", uploadDoneCount, Double(uploadBytes) / 1_048_576, s, Double(uploadBytes) / 1_048_576 / max(s, 0.001))
                NSLog("CELLS TELEGRAM upload files=%lld MB=%.1f seconds=%.1f", Int64(uploadDoneCount), Double(uploadBytes) / 1_048_576, s) }
            return
        }
        let (name, original) = uploadQueue.removeFirst()
        let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("hallow-upload", isDirectory: true)
        try? FileManager.default.createDirectory(at: tmp, withIntermediateDirectories: true)
        let copy = tmp.appendingPathComponent(UUID().uuidString + "-" + original.lastPathComponent)
        let url: URL = (try? FileManager.default.copyItem(at: original, to: copy)) != nil ? copy : original
        if url == copy { uploadCopies[name] = copy }
        uploadsInFlight += 1
        send(["@type": "sendMessage", "chat_id": savedChat,
              "input_message_content": ["@type": "inputMessageDocument",
                                        "document": ["@type": "inputDocument", "document": ["@type": "inputFileLocal", "path": url.path], "disable_content_type_detection": true],
                                        "caption": ["@type": "formattedText", "text": "HALLOW · " + name]]]) { [weak self] m in
            guard let self else { return }
            if let id = (m["id"] as? Int64) ?? (m["id"] as? Int).map(Int64.init), m["@type"] as? String == "message" { self.pendingUploads[id] = name }
            else { self.uploadsInFlight -= 1; self.uploadNote = "Upload of \(name) refused: \(m["message"] as? String ?? "error")"; NSLog("CELLS TELEGRAM upload refused %@", "\(m)"); self.uploading = false; self.uploadQueue = [] }
        }
    }

    /// One file sent to Saved Messages outside the game upload (saves). The index learns its name when Telegram confirms it.
    func uploadOne(file: URL, name: String, completion: @escaping (Bool) -> Void) {
        DispatchQueue.main.async {
            guard self.step == .ready else { completion(false); return }
            if self.savedChat == 0 { self.openSaved { [weak self] in self?.uploadOne(file: file, name: name, completion: completion) }; return }
            self.send(["@type": "sendMessage", "chat_id": self.savedChat,
                       "input_message_content": ["@type": "inputMessageDocument",
                                                 "document": ["@type": "inputDocument", "document": ["@type": "inputFileLocal", "path": file.path], "disable_content_type_detection": true],
                                                 "caption": ["@type": "formattedText", "text": "HALLOW · " + name]]]) { [weak self] m in
                if let id = (m["id"] as? Int64) ?? (m["id"] as? Int).map(Int64.init), m["@type"] as? String == "message" { self?.singleUploads[id] = (name, completion) }
                else { NSLog("CELLS TELEGRAM single upload refused %@", name); completion(false) }
            }
        }
    }

    /// Reads Saved Messages back for HALLOW's files (caption "HALLOW · name"), newest first, and adds the ones the index lacks:
    /// a game uploaded from another phone, or saves made there, become playable here. Up to 20 000 messages are read.
    func rebuildIndex(completion: @escaping (Int) -> Void) {
        rebuiltIndex = true
        if savedChat == 0 { openSaved { [weak self] in self?.rebuildIndex(completion: completion) }; return }
        var found = 0, pages = 0
        func page(from: Int64) {
            send(["@type": "getChatHistory", "chat_id": savedChat, "from_message_id": from, "offset": 0, "limit": 100, "only_local": false]) { [weak self] r in
                guard let self = self else { return }
                let list = r["messages"] as? [[String: Any]] ?? []; var last: Int64 = 0
                for m in list {
                    last = (m["id"] as? Int64) ?? (m["id"] as? Int).map(Int64.init) ?? last
                    guard let c = m["content"] as? [String: Any], c["@type"] as? String == "messageDocument", let cap = (c["caption"] as? [String: Any])?["text"] as? String,
                          cap.hasPrefix("HALLOW · "), let doc = (c["document"] as? [String: Any])?["document"] as? [String: Any],
                          let rid = (doc["remote"] as? [String: Any])?["id"] as? String else { continue }
                    let name = String(cap.dropFirst("HALLOW · ".count))
                    if self.index[name] == nil { self.index[name] = rid; found += 1 }
                }
                pages += 1
                if list.isEmpty || last == 0 || pages >= 200 { self.saveIndex(); NSLog("CELLS TELEGRAM index rebuilt found=%lld pages=%lld", Int64(found), Int64(pages)); completion(found) }
                else { page(from: last) }
            }
        }
        page(from: 0)
    }

    /// A file of the game package, downloaded from Telegram (or already in TDLib's cache). Calls back off the main thread.
    func fetch(name: String, completion: @escaping (URL?) -> Void) {
        DispatchQueue.main.async {
            guard let rid = self.index[name] else { DispatchQueue.global().async { completion(nil) }; return }
            let t0 = CACurrentMediaTime()
            self.send(["@type": "getRemoteFile", "remote_file_id": rid, "file_type": ["@type": "fileTypeDocument"]]) { f in
                guard let fid = f["id"] as? Int else { DispatchQueue.global().async { completion(nil) }; return }
                self.send(["@type": "downloadFile", "file_id": fid, "priority": 32, "offset": 0, "limit": 0, "synchronous": true]) { r in
                    let local = r["local"] as? [String: Any]
                    guard let path = local?["path"] as? String, local?["is_downloading_completed"] as? Bool == true else { DispatchQueue.global().async { completion(nil) }; return }
                    self.downloads += 1; self.downloadBytes += Int64((r["size"] as? Int) ?? 0); self.downloadSeconds += CACurrentMediaTime() - t0
                    DispatchQueue.global().async { completion(URL(fileURLWithPath: path)) }
                }
            }
        }
    }

    /// A file of the game package downloaded from Telegram straight into `dest`; TDLib's own copy is then deleted, so the game
    /// takes the phone's storage once (the cache limit counts it once). Calls back off the main thread.
    func fetchInto(name: String, dest: URL, completion: @escaping (Bool) -> Void) {
        DispatchQueue.main.async {
            guard let rid = self.index[name] else { DispatchQueue.global().async { completion(false) }; return }
            let t0 = CACurrentMediaTime()
            self.send(["@type": "getRemoteFile", "remote_file_id": rid, "file_type": ["@type": "fileTypeDocument"]]) { f in
                guard let fid = f["id"] as? Int else { DispatchQueue.global().async { completion(false) }; return }
                self.send(["@type": "downloadFile", "file_id": fid, "priority": 32, "offset": 0, "limit": 0, "synchronous": true]) { r in
                    let local = r["local"] as? [String: Any]
                    guard let path = local?["path"] as? String, local?["is_downloading_completed"] as? Bool == true else { DispatchQueue.global().async { completion(false) }; return }
                    self.downloads += 1; self.downloadBytes += Int64((r["size"] as? Int) ?? 0); self.downloadSeconds += CACurrentMediaTime() - t0
                    DispatchQueue.global().async {
                        try? FileManager.default.removeItem(at: dest)
                        let ok = (try? FileManager.default.copyItem(at: URL(fileURLWithPath: path), to: dest)) != nil
                        DispatchQueue.main.async { self.send(["@type": "deleteFile", "file_id": fid]) }
                        completion(ok)
                    }
                }
            }
        }
    }

    @Published var preloadNote = ""
    /// The loading screen of a streamed level: its regions in the order the route first needs them, into the play cache, until
    /// `budget` bytes, `parallel` at a time. Each region is checked by size and sha256. Regions already in the cache are kept.
    func preloadRegions(game: String, cache: URL, order: [(name: String, bytes: Int, sha256: String)], budget: Int, parallel: Int,
                        completion: @escaping (_ regions: Int, _ bytes: Int, _ alreadyHere: Int, _ failed: Int, _ seconds: Double) -> Void) {
        try? FileManager.default.createDirectory(at: cache, withIntermediateDirectories: true)
        var list: [(name: String, bytes: Int, sha256: String)] = []; var total = 0
        for r in order { if total + r.bytes > budget { break }; list.append(r); total += r.bytes }
        let t0 = CACurrentMediaTime(); var next = 0, running = 0, got = 0, gotBytes = 0, here = 0, failed = 0, finished = false
        NSLog("CELLS TELEGRAM preload start regions=%lld MB=%.1f parallel=%lld", Int64(list.count), Double(total) / 1_048_576, Int64(parallel))
        func finish() {
            guard !finished, next >= list.count, running == 0 else { return }
            finished = true; let s = CACurrentMediaTime() - t0
            NSLog("CELLS TELEGRAM preload regions=%lld MB=%.1f alreadyHere=%lld failed=%lld seconds=%.1f MBps=%.2f speedLimitNotices=%lld", Int64(got), Double(gotBytes) / 1_048_576,
                  Int64(here), Int64(failed), s, Double(gotBytes) / 1_048_576 / max(s, 0.001), Int64(speedLimitNotices))
            completion(got, gotBytes, here, failed, s)
        }
        func pump() {
            while running < max(1, parallel), next < list.count {
                let r = list[next]; next += 1
                let dest = cache.appendingPathComponent(r.name + ".jsnr")
                if let n = (try? FileManager.default.attributesOfItem(atPath: dest.path))?[.size] as? Int, n == r.bytes { here += 1; got += 1; gotBytes += r.bytes; continue }
                running += 1
                fetchInto(name: game + ".stream/regions/" + r.name + ".jsnr", dest: dest) { ok in
                    var good = ok
                    if good, let d = try? Data(contentsOf: dest, options: .alwaysMapped) {
                        good = d.count == r.bytes && SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined() == r.sha256
                    } else { good = false }
                    if !good { try? FileManager.default.removeItem(at: dest) }
                    DispatchQueue.main.async {
                        running -= 1; if good { got += 1; gotBytes += r.bytes } else { failed += 1 }
                        let s = CACurrentMediaTime() - t0
                        self.preloadNote = String(format: "Loading the level from Telegram: %.0f of %.0f MB (%.1f MB/s)", Double(gotBytes) / 1_048_576, Double(total) / 1_048_576, Double(gotBytes) / 1_048_576 / max(s, 0.001))
                        if (got + failed) % 20 == 0 { NSLog("CELLS TELEGRAM preload %lld of %lld MB=%.1f seconds=%.1f", Int64(got + failed), Int64(list.count), Double(gotBytes) / 1_048_576, s) }
                        pump(); finish()
                    }
                }
            }
            finish()
        }
        pump()
    }

    /// The phone that uploaded the files still has them, so TDLib would hand them back without the network. Dropping TDLib's
    /// local copies first makes play download from Telegram for real, as on a phone that never had them.
    func forgetLocalCopies(prefix: String, completion: @escaping () -> Void) {
        let names = index.keys.filter { $0.hasPrefix(prefix) }; var left = names.count; var dropped = 0
        if left == 0 { completion(); return }
        for n in names {
            guard let rid = index[n] else { continue }
            send(["@type": "getRemoteFile", "remote_file_id": rid, "file_type": ["@type": "fileTypeDocument"]]) { f in
                guard let fid = f["id"] as? Int else { left -= 1; if left == 0 { completion() }; return }
                self.send(["@type": "deleteFile", "file_id": fid]) { r in
                    if r["@type"] as? String == "ok" { dropped += 1 }
                    left -= 1; if left == 0 { NSLog("CELLS TELEGRAM local copies dropped %lld of %lld", Int64(dropped), Int64(names.count)); completion() }
                }
            }
        }
    }

    /// Before play: the level's base file and region list come down first (the loading screen); regions follow while playing.
    func preparePlay(game: String, also: [String] = [], completion: @escaping (String?) -> Void) {
        let folder = playFolder.appendingPathComponent(game + ".stream")
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let needed = ["base.jsnw", "manifest.json"] + also; var left = needed.count; var failed: String?
        let t0 = CACurrentMediaTime()
        for n in needed {
            fetch(name: game + ".stream/" + n) { url in
                var problem: String?
                if let url { let dest = folder.appendingPathComponent(n); try? FileManager.default.createDirectory(at: dest.deletingLastPathComponent(), withIntermediateDirectories: true)
                    try? FileManager.default.removeItem(at: dest); do { try FileManager.default.copyItem(at: url, to: dest) } catch { problem = "\(error)" } }
                else { problem = "\(n) is not in Telegram yet" }
                DispatchQueue.main.async { if let problem { failed = problem }; left -= 1
                    if left == 0 { NSLog("CELLS TELEGRAM loading screen files=%lld seconds=%.1f", Int64(needed.count), CACurrentMediaTime() - t0); completion(failed) } }
            }
        }
    }
}

/// SALTLINE's packs in Saved Messages (Store.swift, StoreScreen.swift). What is there is read from the chat itself each time, so it is right on another phone and after a reinstall too, and
/// Telegram's references to the files are fresh. Only messages with the caption "HALLOW · <name>" whose name begins with the prefix are looked at.
extension TelegramLink {
    struct Kept { let file: Int, bytes: Int }
    func kept(prefix: String, completion: @escaping ([String: Kept]?) -> Void) {
        DispatchQueue.main.async { [self] in
            guard step == .ready else { completion(nil); return }
            openSaved { [self] in
                var found: [String: Kept] = [:], pages = 0
                func page(_ from: Int64) {
                    send(["@type": "searchChatMessages", "chat_id": savedChat, "query": "", "from_message_id": from, "offset": 0, "limit": 100, "filter": ["@type": "searchMessagesFilterDocument"]]) { r in
                        guard r["@type"] as? String != "error" else { NSLog("CELLS STORE search failed %@", (r["message"] as? String) ?? ""); completion(nil); return }
                        for m in (r["messages"] as? [[String: Any]]) ?? [] {
                            guard m["sending_state"] == nil, let c = m["content"] as? [String: Any], c["@type"] as? String == "messageDocument", let cap = (c["caption"] as? [String: Any])?["text"] as? String, cap.hasPrefix("HALLOW · " + prefix),
                                  let d = (c["document"] as? [String: Any])?["document"] as? [String: Any], let id = (d["id"] as? NSNumber)?.intValue, let n = (d["size"] as? NSNumber)?.intValue else { continue }
                            let name = String(cap.dropFirst("HALLOW · ".count)); if found[name] == nil { found[name] = Kept(file: id, bytes: n) }          // (the newest first)
                        }
                        let next: Int64 = (r["next_from_message_id"] as? NSNumber)?.int64Value ?? 0; pages += 1
                        if next == 0 || pages >= 400 { completion(found) } else { page(next) }
                    }
                }
                page(0)
            }
        }
    }
    /// One file straight to `to`; TDLib's own copy is let go, so nothing lies on the phone twice. A fetch that was broken off goes on where it was.
    func bring(_ k: Kept, to: URL, completion: @escaping (Bool) -> Void) {
        DispatchQueue.main.async { [self] in
            guard step == .ready else { completion(false); return }
            send(["@type": "downloadFile", "file_id": k.file, "priority": 32, "offset": 0, "limit": 0, "synchronous": true]) { [self] r in
                let local = r["local"] as? [String: Any]
                guard let path = local?["path"] as? String, !path.isEmpty, (local?["is_downloading_completed"] as? Bool) == true else { NSLog("CELLS STORE fetch failed %@", (r["message"] as? String) ?? "not whole"); completion(false); return }
                DispatchQueue.global(qos: .userInitiated).async { [self] in
                    try? FileManager.default.removeItem(at: to); let ok = (try? FileManager.default.copyItem(at: URL(fileURLWithPath: path), to: to)) != nil
                    DispatchQueue.main.async { [self] in send(["@type": "deleteFile", "file_id": k.file]); completion(ok) }
                }
            }
        }
    }
}

/// SALTLINE's level in Telegram: a few large pack files (the level's regions joined end to end, about 40 MB each) beside its
/// small files, instead of one message for each of 500 regions. packs.json says where each region lies in which pack.
enum LevelPacks {
    struct Entry { let pack: String; let offset: Int; let bytes: Int; let sha256: String }
    static func hex(_ d: Data) -> String { SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined() }

    /// packs.json: the packs in order, and where each region lies.
    static func index(_ url: URL) -> (packs: [String], regions: [String: Entry])? {
        guard let d = try? Data(contentsOf: url), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let list = j["packs"] as? [[String: Any]] else { return nil }
        var packs: [String] = []; var regions: [String: Entry] = [:]
        for p in list {
            guard let name = p["name"] as? String, let rs = p["regions"] as? [[String: Any]] else { return nil }
            packs.append(name)
            for r in rs {
                guard let n = r["name"] as? String, let o = (r["offset"] as? NSNumber)?.intValue, let b = (r["bytes"] as? NSNumber)?.intValue, let h = r["sha256"] as? String else { return nil }
                regions[n] = Entry(pack: name, offset: o, bytes: b, sha256: h)
            }
        }
        return (packs, regions)
    }

    /// A new level, once: every file of the level at `root` (the bake's output on the web) comes to the phone, each region
    /// checked by size and sha256 against the level's manifest; the regions are joined into packs in `folder`, which then
    /// holds exactly what goes to Telegram. Calls back off the main thread with nil, or with what went wrong.
    static func intake(root: URL, folder: URL, progress: @escaping (String) -> Void, completion: @escaping (String?) -> Void) {
        DispatchQueue.global(qos: .userInitiated).async {
            let fm = FileManager.default, tmp = fm.temporaryDirectory.appendingPathComponent("saltline-intake", isDirectory: true)
            try? fm.removeItem(at: folder); try? fm.removeItem(at: tmp)
            do {
                try fm.createDirectory(at: folder.appendingPathComponent("car"), withIntermediateDirectories: true)
                try fm.createDirectory(at: folder.appendingPathComponent("packs"), withIntermediateDirectories: true)
                try fm.createDirectory(at: tmp, withIntermediateDirectories: true)
            } catch { completion("no room for the level: \(error.localizedDescription)"); return }
            func get(_ rel: String, to dest: URL) -> Bool {
                let sem = DispatchSemaphore(value: 0); var ok = false
                URLSession.shared.downloadTask(with: root.appendingPathComponent(rel)) { t, resp, _ in
                    if let t, (resp as? HTTPURLResponse)?.statusCode == 200 { try? fm.removeItem(at: dest); ok = (try? fm.moveItem(at: t, to: dest)) != nil }
                    sem.signal()
                }.resume()
                sem.wait(); return ok
            }
            let small: [(String, Bool)] = [("manifest.json", true), ("base.jsnw", true), ("prefetch-order.json", true), ("openworld-poses.json", true), ("sky.jpg", true), ("sky.json", true),
                                           ("car/car.json", true), ("car/car.bin", true), ("openworld-extras.json", false), ("openworld.rules", false)]
            for (rel, must) in small {
                progress("Fetching the new level: \(rel)")
                if !get(rel, to: folder.appendingPathComponent(rel)), must { completion("\(rel) did not arrive"); return }
            }
            // the car's pictures, named in car.json
            if let text = try? String(contentsOf: folder.appendingPathComponent("car/car.json"), encoding: .utf8), let rx = try? NSRegularExpression(pattern: "\"([A-Za-z0-9_.-]+\\.(?:jpg|png))\"") {
                var seen: Set<String> = []
                for m in rx.matches(in: text, range: NSRange(text.startIndex..., in: text)) {
                    if let r = Range(m.range(at: 1), in: text) { let n = String(text[r]); if seen.insert(n).inserted { _ = get("car/" + n, to: folder.appendingPathComponent("car/" + n)) } }
                }
            }
            guard let md = try? Data(contentsOf: folder.appendingPathComponent("manifest.json")), let mj = try? JSONSerialization.jsonObject(with: md) as? [String: Any],
                  let regs = mj["regions"] as? [String: [String: Any]], !regs.isEmpty,
                  let od = try? Data(contentsOf: folder.appendingPathComponent("prefetch-order.json")), let oj = try? JSONSerialization.jsonObject(with: od) as? [String: Any],
                  let order = oj["order"] as? [[String: Any]] else { completion("the level's manifest cannot be read"); return }
            // in the order the route first needs them, then any that order leaves out
            var names: [String] = order.compactMap { $0["name"] as? String }.filter { regs[$0] != nil }
            let listed = Set(names); names += regs.keys.filter { !listed.contains($0) }.sorted()
            func size(_ n: String) -> Int { (regs[n]?["bytes"] as? NSNumber)?.intValue ?? -1 }
            let total = names.reduce(0) { $0 + max(0, size($1)) }
            let lock = NSLock(); var done = 0, doneBytes = 0; var bad: String?
            let gate = DispatchSemaphore(value: 8), group = DispatchGroup()
            for n in names {
                gate.wait()
                lock.lock(); let stop = bad != nil; lock.unlock()
                if stop { gate.signal(); break }
                group.enter()
                DispatchQueue.global(qos: .userInitiated).async {
                    let want = size(n), sha = regs[n]?["sha256"] as? String ?? "", dest = tmp.appendingPathComponent(n + ".jsnr")
                    var good = false, tries = 0
                    while !good, tries < 3 {
                        tries += 1
                        if get("regions/" + n + ".jsnr", to: dest), let d = try? Data(contentsOf: dest, options: .alwaysMapped) { good = d.count == want && hex(d) == sha }
                    }
                    lock.lock(); if good { done += 1; doneBytes += want } else if bad == nil { bad = n }; let a = done, b = doneBytes; lock.unlock()
                    if a % 10 == 0 { progress(String(format: "Fetching the new level: %d of %d files, %.0f of %.0f MB", a, names.count, Double(b) / 1_048_576, Double(total) / 1_048_576)) }
                    gate.signal(); group.leave()
                }
            }
            group.wait()
            if let bad { completion("region \(bad) did not arrive intact"); return }
            progress("Packing the level for Telegram…")
            var packs: [[String: Any]] = []; var current = Data(); var entries: [[String: Any]] = []; let limit = 40 * 1_048_576
            func flush() -> Bool {
                if entries.isEmpty { return true }
                let name = String(format: "pack%03d.bin", packs.count)
                do { try current.write(to: folder.appendingPathComponent("packs/" + name)) } catch { return false }
                packs.append(["name": name, "bytes": current.count, "regions": entries]); current = Data(); entries = []; return true
            }
            for n in names {
                guard let d = try? Data(contentsOf: tmp.appendingPathComponent(n + ".jsnr")) else { completion("region \(n) was lost while packing"); return }
                if current.count > 0, current.count + d.count > limit, !flush() { completion("no room to pack the level"); return }
                entries.append(["name": n, "offset": current.count, "bytes": d.count, "sha256": regs[n]?["sha256"] as? String ?? ""]); current.append(d)
            }
            if !flush() { completion("no room to pack the level"); return }
            guard let pj = try? JSONSerialization.data(withJSONObject: ["packs": packs], options: [.sortedKeys]), (try? pj.write(to: folder.appendingPathComponent("packs.json"))) != nil else { completion("packs.json could not be written"); return }
            try? fm.removeItem(at: tmp)
            NSLog("CELLS TELEGRAM intake regions=%lld MB=%.1f packs=%lld", Int64(names.count), Double(total) / 1_048_576, Int64(packs.count))
            completion(nil)
        }
    }

    /// The level's regions out of Telegram into the play cache: each pack whose regions are not all in the cache is downloaded,
    /// cut into its regions (each checked by size and sha256) and deleted again. Calls back on the main thread.
    static func unpack(tg: TelegramLink, game: String, index url: URL, cache: URL, note: @escaping (String) -> Void,
                       completion: @escaping (_ failed: Int, _ megabytes: Double, _ seconds: Double) -> Void) {
        guard let ix = index(url) else { completion(-1, 0, 0); return }
        try? FileManager.default.createDirectory(at: cache, withIntermediateDirectories: true)
        let t0 = CACurrentMediaTime()
        DispatchQueue.global(qos: .userInitiated).async {
            let fm = FileManager.default, lock = NSLock(); var failed = 0, bytes = 0, packsDone = 0
            let byPack = Dictionary(grouping: ix.regions, by: { $0.value.pack })
            let gate = DispatchSemaphore(value: 4), group = DispatchGroup()
            for pack in ix.packs {
                let missing = (byPack[pack] ?? []).filter { r in ((try? fm.attributesOfItem(atPath: cache.appendingPathComponent(r.key + ".jsnr").path))?[.size] as? Int) != r.value.bytes }
                if missing.isEmpty { lock.lock(); packsDone += 1; lock.unlock(); continue }
                gate.wait(); group.enter()
                let tmp = fm.temporaryDirectory.appendingPathComponent("saltline-" + UUID().uuidString + "-" + pack)
                tg.fetchInto(name: game + ".stream/packs/" + pack, dest: tmp) { ok in
                    var lost = 0, got = 0
                    if ok, let d = try? Data(contentsOf: tmp, options: .alwaysMapped) {
                        for r in missing {
                            let e = r.value
                            if e.offset >= 0, e.offset + e.bytes <= d.count {
                                let part = d.subdata(in: e.offset..<(e.offset + e.bytes))
                                if hex(part) == e.sha256, (try? part.write(to: cache.appendingPathComponent(r.key + ".jsnr"))) != nil { got += e.bytes } else { lost += 1 }
                            } else { lost += 1 }
                        }
                    } else { lost = missing.count }
                    try? fm.removeItem(at: tmp)
                    lock.lock(); failed += lost; bytes += got; packsDone += 1; let k = packsDone, b = bytes; lock.unlock()
                    let s = CACurrentMediaTime() - t0
                    DispatchQueue.main.async { note(String(format: "Loading the level from Telegram: pack %d of %d, %.0f MB (%.1f MB/s)", k, ix.packs.count, Double(b) / 1_048_576, Double(b) / 1_048_576 / max(s, 0.001))) }
                    gate.signal(); group.leave()
                }
            }
            group.wait()
            let s = CACurrentMediaTime() - t0
            NSLog("CELLS TELEGRAM packs MB=%.1f failed=%lld seconds=%.1f", Double(bytes) / 1_048_576, Int64(failed), s)
            DispatchQueue.main.async { completion(failed, Double(bytes) / 1_048_576, s) }
        }
    }

    /// One region for the play cache while playing (it was pushed out of the cache, or its pack failed on the loading screen).
    static func one(tg: TelegramLink, game: String, name: String, entry e: Entry, dest: URL, done: @escaping (Bool) -> Void) {
        let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("saltline-" + UUID().uuidString + "-" + e.pack)
        tg.fetchInto(name: game + ".stream/packs/" + e.pack, dest: tmp) { ok in
            var good = false
            if ok, let d = try? Data(contentsOf: tmp, options: .alwaysMapped), e.offset >= 0, e.offset + e.bytes <= d.count {
                let part = d.subdata(in: e.offset..<(e.offset + e.bytes))
                try? FileManager.default.removeItem(at: dest); good = hex(part) == e.sha256 && (try? part.write(to: dest)) != nil
            }
            try? FileManager.default.removeItem(at: tmp); done(good)
        }
    }
}

/// HALLOW's first screen in this build: sign in, put the test game into Telegram, play it from Telegram.
struct HallowHome: View {
    @ObservedObject var tg = TelegramLink.shared
    @State private var phone = ""; @State private var code = ""; @State private var password = ""
    @State private var playing = false; @State private var note = ""; @State private var importing = false
    @State private var lookedInSaved = false
    private let statusTick = Timer.publish(every: 2, on: .main, in: .common).autoconnect()
    var body: some View {
        if playing { RootView(onExit: { playing = false }) }
        else {
            ZStack {
                Color.black.ignoresSafeArea()
                ScrollView {
                    VStack(alignment: .leading, spacing: 14) {
                        Text("HALLOW").font(.largeTitle.bold()).foregroundColor(.white)
                        Button("Import a game you own (Witcher 3 from its GOG installer)") { importing = true }.buttonStyle(.bordered)
                        Text(tg.status).foregroundColor(.gray)
                        if !tg.gtaIntakeNote.isEmpty { Text(tg.gtaIntakeNote).foregroundColor(.white) }
                        switch tg.step {
                        case .phone:
                            TextField("Phone number with country code, for example +91 98…", text: $phone).keyboardType(.phonePad).textFieldStyle(.roundedBorder)
                            Button("Send code") { tg.sendPhone(phone) }.buttonStyle(.borderedProminent)
                        case .code:
                            TextField("Code", text: $code).keyboardType(.numberPad).textFieldStyle(.roundedBorder)
                            Button("Sign in") { tg.sendCode(code) }.buttonStyle(.borderedProminent)
                        case .password:
                            SecureField("Two-step verification password", text: $password).textFieldStyle(.roundedBorder)
                            Button("Continue") { tg.sendPassword(password) }.buttonStyle(.borderedProminent)
                        case .ready:
                            Text("Signed in as \(tg.account)").foregroundColor(.white)
                            Text("Test game in Telegram: \(tg.index.keys.filter { $0.hasPrefix(game + ".stream/") }.count) files").foregroundColor(.gray)
                            Button(tg.uploading ? "Uploading…" : "Put the test game into Telegram") { upload() }.buttonStyle(.borderedProminent).disabled(tg.uploading)
                            Text(tg.uploadNote).foregroundColor(.white)
                            Button("Play the test game from Telegram") { play() }.buttonStyle(.bordered).disabled(tg.uploading)
                            Text(note).foregroundColor(.white)
                            if !tg.preloadNote.isEmpty { Text(tg.preloadNote).foregroundColor(.white) }
                        case .starting:
                            ProgressView().tint(.white)
                        case .failed:
                            Text("Telegram is not available in this build.").foregroundColor(.red)
                        }
                    }.padding(28)
                }
            }
            .sheet(isPresented: $importing) { ImportView() }
            .onAppear { if driving { try? FileManager.default.removeItem(at: documentsFolder.appendingPathComponent("drive-status.json")) }; tg.start(); if auto, tg.step == .ready { upload() } }
            .onReceive(statusTick) { _ in if driving { writeStatus() } }
            .onChange(of: tg.step) { step in if auto, step == .ready { upload() } }
            .onChange(of: tg.uploadFinished) { done in if auto, done { play() } }
        }
    }

    private var auto: Bool { LaunchArgs.all.contains("-autoplay") }
    /// -game NAME: any game baked by scene_bake.py (its folder Data/NAME.stream); -brutal: the brutal test; -ow: the
    /// Witcher-profile open world; otherwise the Proving Ground in Sponza.
    private var game: String {
        let a = LaunchArgs.all
        if let i = a.firstIndex(of: "-game"), i + 1 < a.count { return a[i + 1] }
        return a.contains("-brutal") ? "brutal" : a.contains("-ow") ? "openworld" : "sponza"
    }
    /// A game from scene_bake.py, which always writes prefetch-order.json.
    private var named: Bool { LaunchArgs.all.contains("-game") }

    /// SALTLINE (-drive): the level is kept in Telegram and nowhere else.
    private var driving: Bool { LaunchArgs.all.contains("-drive") }
    private var documentsFolder: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0] }
    private var intakeFolder: URL { documentsFolder.appendingPathComponent("telegram-intake/" + game + ".stream") }
    /// Where things stand, for whoever started the app from the Mac (Documents/tg-status.json, every 2 s until play starts).
    private func writeStatus() {
        let prefix = game + ".stream/"
        let st: [String: Any] = ["step": "\(tg.step)", "status": tg.status, "note": note, "upload": tg.uploadNote, "preload": tg.preloadNote, "uploading": tg.uploading,
                                 "filesInTelegram": tg.index.keys.filter { $0.hasPrefix(prefix) }.count, "game": game, "playing": playing]
        if let d = try? JSONSerialization.data(withJSONObject: st, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documentsFolder.appendingPathComponent("tg-status.json")) }
    }
    /// If Saved Messages does not hold all of this level yet, it is brought once from the bake's output (-intake URL), checked,
    /// packed and uploaded; play() then deletes the phone's own copy. Otherwise nothing is fetched from anywhere but Telegram.
    private func saltlineStore() {
        let prefix = game + ".stream/", a = LaunchArgs.all, folder = intakeFolder
        let inTelegram = Set(tg.index.keys.filter { $0.hasPrefix(prefix) }.map { String($0.dropFirst(prefix.count)) })
        if inTelegram.isEmpty, !lookedInSaved { lookedInSaved = true; note = "Looking for this level in Saved Messages…"; tg.rebuildIndex { _ in DispatchQueue.main.async { saltlineStore() } }; return }
        func send() { note = "Putting the level into Telegram…"; tg.upload(folder: folder, prefix: prefix) }
        func bring() {
            if FileManager.default.fileExists(atPath: folder.appendingPathComponent("packs.json").path) { send(); return }     // packed on an earlier run; its upload was cut short
            guard let i = a.firstIndex(of: "-intake"), i + 1 < a.count, let root = URL(string: a[i + 1]) else { note = "This level is not in Telegram yet, and no -intake address was given"; return }
            note = "Fetching the new level…"
            LevelPacks.intake(root: root, folder: folder, progress: { s in DispatchQueue.main.async { note = s } }) { problem in
                DispatchQueue.main.async {
                    if let problem { note = "The level could not be fetched: \(problem)"; NSLog("CELLS TELEGRAM intake failed %@", problem); return }
                    send()
                }
            }
        }
        // all there already? The list of packs is read from Telegram's own packs.json
        if inTelegram.contains("packs.json"), inTelegram.contains("base.jsnw"), inTelegram.contains("manifest.json") {
            tg.fetch(name: prefix + "packs.json") { url in
                let packs = url.flatMap { LevelPacks.index($0) }?.packs ?? []
                DispatchQueue.main.async {
                    if !packs.isEmpty, packs.allSatisfy({ inTelegram.contains("packs/" + $0) }) {
                        note = "This level is in Telegram (\(inTelegram.count) files)"; NSLog("CELLS TELEGRAM level already stored files=%lld", Int64(inTelegram.count))
                        if tg.uploadFinished { play() } else { tg.uploadFinished = true }
                    } else { bring() }
                }
            }
            return
        }
        bring()
    }

    private func upload() {
        if driving { saltlineStore(); return }
        if LaunchArgs.all.contains("-reupload") { tg.forgetUploads(prefix: game + ".stream/") }      // a new bake of the same game: send it again
        // a game baked by scene_bake.py ships in Data/games/NAME.stream (the project copies that whole folder); the test worlds in Data/
        if let data = Bundle.main.url(forResource: "Data", withExtension: nil) {
            let own = data.appendingPathComponent("games/" + game + ".stream")
            tg.upload(folder: FileManager.default.fileExists(atPath: own.path) ? own : data.appendingPathComponent(game + ".stream"), prefix: game + ".stream/")
        }
    }

    private func play() {
        note = "Downloading the start of the level from Telegram…"; NSLog("CELLS TELEGRAM play requested")
        let game = self.game, ow = game != "sponza"
        // the brutal test: a level bigger than the phone's 1 GB cache. The loading screen fills the cache with the regions the
        // route needs first (prefetch-order.json), up to -preload-mb (default 985); the rest stream while playing.
        let preload = game == "brutal" || named
        var extra: [String] = []
        if driving {
            let prefix = game + ".stream/", fm = FileManager.default
            // just uploaded: every file must be in Telegram before the phone's own copy goes
            if let e = fm.enumerator(at: intakeFolder, includingPropertiesForKeys: [.isRegularFileKey]) {
                var missing: [String] = []
                for case let u as URL in e where (try? u.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile) == true {
                    let n = u.standardizedFileURL.path.replacingOccurrences(of: intakeFolder.standardizedFileURL.path + "/", with: ""); if tg.index[prefix + n] == nil { missing.append(n) }
                }
                if !missing.isEmpty { note = "\(missing.count) files did not reach Telegram (\(missing[0])…); open the game again to send them"; NSLog("CELLS TELEGRAM upload incomplete missing=%lld", Int64(missing.count)); return }
                try? fm.removeItem(at: intakeFolder)
            }
            extra = tg.index.keys.filter { $0.hasPrefix(prefix) && !$0.contains("/packs/") && !$0.contains("/regions/") }.map { String($0.dropFirst(prefix.count)) }.filter { $0 != "base.jsnw" && $0 != "manifest.json" }
        } else {
            if ow { extra = ["actors.pga", "skins.pgs", "openworld.rules", "openworld-extras.json", "openworld-poses.json"] }
            if preload { extra.append("prefetch-order.json") }
        }
        let also = extra
        tg.forgetLocalCopies(prefix: game + ".stream/") {
            tg.preparePlay(game: game, also: also) { failed in
                if let failed { note = "Cannot play yet: \(failed)"; NSLog("CELLS TELEGRAM play failed %@", failed); return }
                let given = LaunchArgs.all
                func number(_ flag: String, _ fallback: Double) -> Double { if let i = given.firstIndex(of: flag), i + 1 < given.count, let v = Double(given[i + 1]) { return v }; return fallback }
                let cacheMB = preload ? number("-preload-mb", 985) : (game == "brutal" ? 300 : 150)
                func start() {
                    NSLog("CELLS TELEGRAM play starts")
                    // the long step's length and resolution come from the launch options (-minutes N, -sustain-half), so a test can be chosen without a new build
                    var minutes = "5"
                    if let i = given.firstIndex(of: "-minutes"), i + 1 < given.count { minutes = given[i + 1] }
                    let me: String = CommandLine.arguments.first ?? "app"
                    if driving {
                        var a: [String] = [me, "-drive", "-pack", game + "-streamed", "-only", "-telegram", "-cache-mb", String(Int(cacheMB))]
                        for flag in ["-autodrive", "-no-mirror-cube", "-metalfx", "-no-post", "-split", "-loud", "-silent", "-no-road-cube", "-no-traffic", "-debug-hud", "-no-aa", "-rt"] where given.contains(flag) { a.append(flag) }
                        for flag in ["-crawl", "-start", "-start-m", "-copies", "-cam", "-stone-reach", "-plant-reach", "-reach", "-msaa", "-screen-scale", "-render-scale"] {
                            if let i = given.lastIndex(of: flag), i + 1 < given.count { a += [flag, given[i + 1]] }
                        }
                        for flag in given where flag.hasPrefix("-no-car-") || flag.hasPrefix("-car-") || flag == "-no-wheel-smear" || flag.hasPrefix("-no-alive") { a.append(flag) }      // how the live car is drawn (DriveRenderer.Fx)
                        LaunchArgs.all = a
                    }
                    else if ow {
                        var a: [String] = [me, "-pack", game + "-streamed", "-only"]
                        a.append(given.contains("-interactive-ow") ? "-interactive-ow" : "-bench")
                        if given.contains("-game") { a += ["-game", game] }
                        if !preload { a.append("-cold") }
                        a += ["-telegram", "-ow", "-minutes", "0", "-skip-prepare", "-cache-mb", String(Int(cacheMB))]
                        if let i = given.firstIndex(of: "-soak-minutes"), i + 1 < given.count { a += ["-soak-minutes", given[i + 1]] }      // the long heat test
                        for flag in ["-free", "-no-metalfx", "-gpu-probe", "-gpu-ramp"] where given.contains(flag) { a.append(flag) }                                  // walk anywhere; MetalFX off
                        if let i = given.firstIndex(of: "-render-scale"), i + 1 < given.count { a += ["-render-scale", given[i + 1]] }
                        LaunchArgs.all = a
                    }
                    else {
                        var a: [String] = [me, "-bench", "-pack", "sponza-streamed", "-only", "-cold", "-telegram", "-minutes", minutes, "-skip-prepare", "-pg"]
                        if given.contains("-sustain-half") { a.append("-sustain-half") }
                        LaunchArgs.all = a
                    }
                    playing = true
                }
                guard preload else { start(); return }
                if driving {       // the whole level out of its packs into the play cache (what is there already stays), then drive
                    let cache = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("streamed/" + game)
                    if given.contains("-cold") { try? FileManager.default.removeItem(at: cache) }
                    note = "Loading the level from Telegram…"
                    LevelPacks.unpack(tg: tg, game: game, index: tg.playFolder.appendingPathComponent(game + ".stream/packs.json"), cache: cache, note: { s in tg.preloadNote = s }) { failed, mb, s in
                        if failed != 0 { note = failed < 0 ? "The level's pack list is missing in Telegram" : "\(failed) parts of the level did not arrive; they are fetched while driving"
                            NSLog("CELLS TELEGRAM packs incomplete failed=%lld", Int64(failed)); if failed < 0 { return } }
                        start()
                    }
                    return
                }
                let folder = tg.playFolder.appendingPathComponent(game + ".stream")
                guard let d = try? Data(contentsOf: folder.appendingPathComponent("prefetch-order.json")), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
                      let list = j["order"] as? [[String: Any]] else { note = "Cannot play yet: prefetch-order.json is damaged"; NSLog("CELLS TELEGRAM play failed prefetch order"); return }
                let order = list.compactMap { e -> (name: String, bytes: Int, sha256: String)? in
                    guard let n = e["name"] as? String, let b = (e["bytes"] as? NSNumber)?.intValue, let h = e["sha256"] as? String else { return nil }; return (n, b, h) }
                let cache = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("streamed/" + game)
                if given.contains("-cold") { try? FileManager.default.removeItem(at: cache) }
                note = "Loading the level from Telegram…"
                tg.preloadRegions(game: game, cache: cache, order: order, budget: Int(cacheMB * 1_048_576), parallel: Int(number("-preload-parallel", 8))) { _, _, _, failed, _ in
                    if failed > 0 { NSLog("CELLS TELEGRAM preload had %lld failed regions; they stream while playing", Int64(failed)) }
                    start()
                }
            }
        }
    }
}
