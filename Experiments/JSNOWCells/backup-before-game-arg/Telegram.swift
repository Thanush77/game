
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
    @Published private(set) var index: [String: String] = [:]          // file name in the game package -> Telegram remote file id

    private var client: Int32 = 0, started = false, counter = 0, savedChat: Int64 = 0
    private var handlers: [String: ([String: Any]) -> Void] = [:]
    private var pendingUploads: [Int64: String] = [:]                    // temporary message id -> file name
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
            guard let old = (o["old_message_id"] as? Int64) ?? (o["old_message_id"] as? Int).map(Int64.init), let name = pendingUploads.removeValue(forKey: old) else { return }
            if let m = o["message"] as? [String: Any], let c = m["content"] as? [String: Any], let d = c["document"] as? [String: Any], let doc = d["document"] as? [String: Any],
               let remote = doc["remote"] as? [String: Any], let rid = remote["id"] as? String {
                index[name] = rid; saveIndex(); NSLog("CELLS TELEGRAM uploaded %@", name)
                if let c = uploadCopies.removeValue(forKey: name) { try? FileManager.default.removeItem(at: c) }
                if let s = doc["size"] as? Int { uploadBytes += Int64(s) }
            }
            uploadDoneCount += 1; uploadsInFlight -= 1; uploadNext()
        case "updateMessageSendFailed":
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
            openSaved {}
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
        if files.isEmpty { uploadNote = "No game files found in \(folder.lastPathComponent)"; return }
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
                if let url { let dest = folder.appendingPathComponent(n); try? FileManager.default.removeItem(at: dest); do { try FileManager.default.copyItem(at: url, to: dest) } catch { problem = "\(error)" } }
                else { problem = "\(n) is not in Telegram yet" }
                DispatchQueue.main.async { if let problem { failed = problem }; left -= 1
                    if left == 0 { NSLog("CELLS TELEGRAM loading screen files=%lld seconds=%.1f", Int64(needed.count), CACurrentMediaTime() - t0); completion(failed) } }
            }
        }
    }
}

/// HALLOW's first screen in this build: sign in, put the test game into Telegram, play it from Telegram.
struct HallowHome: View {
    @ObservedObject var tg = TelegramLink.shared
    @State private var phone = ""; @State private var code = ""; @State private var password = ""
    @State private var playing = false; @State private var note = ""; @State private var importing = false
    var body: some View {
        if playing { RootView() }
        else {
            ZStack {
                Color.black.ignoresSafeArea()
                ScrollView {
                    VStack(alignment: .leading, spacing: 14) {
                        Text("HALLOW").font(.largeTitle.bold()).foregroundColor(.white)
                        Button("Import a game you own (Witcher 3 from its GOG installer)") { importing = true }.buttonStyle(.bordered)
                        Text(tg.status).foregroundColor(.gray)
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
            .onAppear { tg.start(); if auto, tg.step == .ready { upload() } }
            .onChange(of: tg.step) { step in if auto, step == .ready { upload() } }
            .onChange(of: tg.uploadFinished) { done in if auto, done { play() } }
        }
    }

    private var auto: Bool { LaunchArgs.all.contains("-autoplay") }
    /// -ow: the Witcher-profile open world; otherwise the Proving Ground in Sponza.
    private var game: String { LaunchArgs.all.contains("-brutal") ? "brutal" : LaunchArgs.all.contains("-ow") ? "openworld" : "sponza" }

    private func upload() {
        if LaunchArgs.all.contains("-reupload") { tg.forgetUploads(prefix: game + ".stream/") }      // a new bake of the same game: send it again
        if let data = Bundle.main.url(forResource: "Data", withExtension: nil) { tg.upload(folder: data.appendingPathComponent(game + ".stream"), prefix: game + ".stream/") }
    }

    private func play() {
        note = "Downloading the start of the level from Telegram…"; NSLog("CELLS TELEGRAM play requested")
        let game = self.game, ow = game != "sponza"
        // the brutal test: a level bigger than the phone's 1 GB cache. The loading screen fills the cache with the regions the
        // route needs first (prefetch-order.json), up to -preload-mb (default 985); the rest stream while playing.
        let preload = game == "brutal"
        var extra: [String] = []
        if ow { extra = ["actors.pga", "skins.pgs", "openworld.rules", "openworld-extras.json", "openworld-poses.json"] }
        if preload { extra.append("prefetch-order.json") }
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
                    if ow {
                        var a: [String] = [me, "-bench", "-pack", game + "-streamed", "-only"]
                        if !preload { a.append("-cold") }
                        a += ["-telegram", "-ow", "-minutes", "0", "-skip-prepare", "-cache-mb", String(Int(cacheMB))]
                        if let i = given.firstIndex(of: "-soak-minutes"), i + 1 < given.count { a += ["-soak-minutes", given[i + 1]] }      // the long heat test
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
