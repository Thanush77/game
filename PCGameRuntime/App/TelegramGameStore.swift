// SPDX-License-Identifier: GPL-2.0-or-later
// Game files kept in the player's own Telegram cloud (their Saved Messages).
//
// Upload: each chosen archive is sent as a document; files over Telegram's
// 2000 MiB limit are split into parts. A manifest records every part's message.
// Play: HALLOW creates sparse placeholders from the Telegram manifest under
// CloudPlay/<game>. Reads fetch exact bytes through PCGamesCloudFiles, which
// keeps a bounded local cache. The older native development product retains
// its previous clone-based preparation behind its own build condition.
// The original game folder is never modified or deleted.
import Foundation
import Darwin
import UIKit
#if PC_WEBKIT_GAME_MAIN
import RuntimeCore
#endif
#if PC_WEBKIT_GAME_FILES
import WebKit
#endif

struct TelegramGameManifest: Codable, Equatable {
    struct Part: Codable, Equatable { var offset: Int64; var size: Int64; var message: Int64 }
    struct File: Codable, Equatable { var index: UInt32; var path: String; var size: Int64; var parts: [Part] }
    var version = 1
    var game: String
    var chat: Int64
    var files: [File]
    var uploadedBytes: Int64 { files.reduce(0) { $0 + $1.parts.reduce(0) { $0 + $1.size } } }
    func complete(_ file: File) -> Bool { file.parts.reduce(0) { $0 + $1.size } == file.size }
}

/// Timestamped breadcrumbs in Documents/telegram-play-trace.log (diagnostics).
enum TelegramPlayTrace {
    private static let lock = NSLock()
    private static let start = ProcessInfo.processInfo.systemUptime
    static func note(_ text: String) {
        let line = String(format: "%8.3f ", ProcessInfo.processInfo.systemUptime - start) + text + "\n"
        let url = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("telegram-play-trace.log")
        lock.lock(); defer { lock.unlock() }
        if let handle = try? FileHandle(forWritingTo: url) { handle.seekToEndOfFile(); handle.write(Data(line.utf8)); try? handle.close() }
        else { try? Data(line.utf8).write(to: url) }
    }
}

/// Immutable lookup used on the engine thread: file index -> parts with TDLib file IDs.
final class TelegramCloudFetchTable: @unchecked Sendable {
    struct Part { let offset: Int64; let size: Int64; let fileID: Int32 }
    let parts: [UInt32: [Part]]
    let reader: TelegramRangeReader
    init(parts: [UInt32: [Part]], reader: TelegramRangeReader) { self.parts = parts; self.reader = reader }

    private final class Box: @unchecked Sendable { var data: Data? }

    /// Blocks the calling (engine) thread until the bytes arrive or retries end.
    func fetch(file: UInt32, offset: UInt64, into buffer: UnsafeMutableRawPointer, length: Int) -> Bool {
        TelegramPlayTrace.note("fetch begin file=\(file) offset=\(offset) length=\(length) main=\(Thread.isMainThread)")
        defer { TelegramPlayTrace.note("fetch end file=\(file) offset=\(offset)") }
        guard let list = parts[file], length > 0 else { return false }
        var done = 0
        while done < length {
            let at = Int64(offset) + Int64(done)
            guard let part = list.first(where: { at >= $0.offset && at < $0.offset + $0.size }) else { return false }
            let inside = at - part.offset
            let count = Int(min(Int64(length - done), part.size - inside, TelegramRangeReader.maximumReadBytes))
            guard let data = read(part: part, offset: inside, length: Int64(count)), data.count == count else { return false }
            data.withUnsafeBytes { buffer.advanced(by: done).copyMemory(from: $0.baseAddress!, byteCount: count) }
            done += count
        }
        return true
    }

    private func read(part: Part, offset: Int64, length: Int64) -> Data? {
        // Network hiccups are retried; the game waits instead of crashing.
        for attempt in 0..<5 {
            if attempt > 0 { Thread.sleep(forTimeInterval: Double(1 << (attempt - 1))) }
            TelegramPlayTrace.note("read attempt=\(attempt) fileID=\(part.fileID) offset=\(offset)")
            if let data = blocking({ await Self.direct(part: part, offset: offset, length: length) }) {
                TelegramPlayTrace.note("direct ok bytes=\(data.count)")
                return data
            }
            let reader = self.reader
            if let data = blocking({ try? await reader.read(fileID: part.fileID, fileSize: part.size, offset: offset, length: length) }) {
                return data
            }
        }
        return nil
    }

    private func blocking(_ work: @escaping @Sendable () async -> Data?) -> Data? {
        let box = Box(), done = DispatchSemaphore(value: 0)
        Task.detached(priority: .userInitiated) { box.data = await work(); done.signal() }
        done.wait()
        return box.data
    }

    private static func direct(part: Part, offset: Int64, length: Int64) async -> Data? {
        guard let file = try? await TelegramDownloadsModel.shared.call("downloadFile", ["file_id": part.fileID,
                "priority": 32, "offset": offset, "limit": length, "synchronous": true]),
              TelegramFileState.integer(file["id"]) == Int64(part.fileID),
              TelegramFileState.integer(file["size"]) == part.size,
              let local = file["local"] as? [String: Any], let path = local["path"] as? String, !path.isEmpty else { return nil }
        let completed = local["is_downloading_completed"] as? Bool ?? false
        let start = TelegramFileState.integer(local["download_offset"]) ?? -1
        let prefix = TelegramFileState.integer(local["downloaded_prefix_size"]) ?? 0
        guard completed || (start >= 0 && start <= offset && start + prefix >= offset + length) else { return nil }
        // readFilePart rejects uploaded files outside TDLib's managed cache
        // even when TDLib reports a valid complete local copy. Query the
        // contiguous available range instead; aggregate downloaded_size is
        // never sufficient evidence that these particular bytes exist.
        guard let availability = try? await TelegramDownloadsModel.shared.call("getFileDownloadedPrefixSize",
                ["file_id": part.fileID, "offset": offset]),
              availability["@type"] as? String == "fileDownloadedPrefixSize",
              let available = TelegramFileState.integer(availability["size"]), available >= length else { return nil }
        let fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW)
        guard fd >= 0 else { return nil }
        defer { close(fd) }
        var before = stat()
        guard fstat(fd, &before) == 0, before.st_mode & S_IFMT == S_IFREG,
              before.st_size >= offset + length else { return nil }
        var data = Data(count: Int(length))
        let ok = data.withUnsafeMutableBytes { buffer -> Bool in
            var got = 0
            while got < Int(length) {
                let n = pread(fd, buffer.baseAddress! + got, Int(length) - got, off_t(offset) + off_t(got))
                if n < 0 && errno == EINTR { continue }
                if n <= 0 { return false }
                got += n
            }
            return true
        }
        var after = stat()
        guard ok, fstat(fd, &after) == 0, before.st_size == after.st_size,
              before.st_mtimespec.tv_sec == after.st_mtimespec.tv_sec,
              before.st_mtimespec.tv_nsec == after.st_mtimespec.tv_nsec else { return nil }
        return data
    }
}

private let telegramCloudFetch: @convention(c) (UnsafeMutableRawPointer?, UInt32, UInt64, UnsafeMutableRawPointer?, Int) -> Int32 = {
    context, file, offset, buffer, length in
    guard let context, let buffer else { return -1 }
    let table = Unmanaged<TelegramCloudFetchTable>.fromOpaque(context).takeUnretainedValue()
    return table.fetch(file: file, offset: offset, into: buffer, length: length) ? 0 : -1
}

@MainActor final class TelegramGameStore: ObservableObject {
    static let shared = TelegramGameStore()
    /// Whole-upload progress, measured from Telegram's own upload reports.
    struct UploadProgress: Equatable {
        var file: String
        var doneBytes: Int64
        var totalBytes: Int64
        var bytesPerSecond: Double
        var fraction: Double { totalBytes > 0 ? min(1, Double(doneBytes) / Double(totalBytes)) : 0 }
        var secondsRemaining: Double? {
            bytesPerSecond >= 1 ? Double(max(0, totalBytes - doneBytes)) / bytesPerSecond : nil
        }
    }
    enum Phase: Equatable {
        case idle
        case uploading(UploadProgress)
        case preparing
        case failed(String)
    }
    /// Telegram's document limit for accounts without Premium.
    static let maximumPartBytes: Int64 = 2000 * 1024 * 1024
    /// Parts of larger files are written to a temporary file of this size.
    static let splitPartBytes: Int64 = 1900 * 1024 * 1024
    /// First test set: GTA's core startup archives (~1.3 GiB).
    static let startupArchives = ["common.rpf", "x64a.rpf", "x64b.rpf", "update/update.rpf"]

    /// Every game archive (.rpf), startup archives first; small files stay on the phone.
    func allArchives() -> [String] {
        let root = installedFolder.standardizedFileURL.path + "/"
        var found: [String] = []
        if let walk = FileManager.default.enumerator(at: installedFolder, includingPropertiesForKeys: [.isRegularFileKey]) {
            for case let url as URL in walk where url.pathExtension.lowercased() == "rpf" {
                let path = url.standardizedFileURL.path
                if path.hasPrefix(root), (try? url.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile) == true {
                    found.append(String(path.dropFirst(root.count)))
                }
            }
        }
        let rest = found.filter { !Self.startupArchives.contains($0) }.sorted()
        return Self.startupArchives.filter { found.contains($0) } + rest
    }

    @Published private(set) var phase: Phase = .idle { didSet { writeStatus() } }
    @Published private(set) var manifest: TelegramGameManifest?
    @Published private(set) var finishedMessage: String?
    static let pendingUploadKey = "PCGames.pendingTelegramUpload"
    var pendingUploadPaths: [String]? { UserDefaults.standard.stringArray(forKey: Self.pendingUploadKey) }
    static func formatted(_ bytes: Int64) -> String { ByteCountFormatter.string(fromByteCount: bytes, countStyle: .file) }

    private let game = "GTA5"
    private var telegram: TelegramDownloadsModel { .shared }
    private var cache: OpaquePointer?
    private var fetchTable: TelegramCloudFetchTable?
    #if PC_WEBKIT_GAME_FILES
    private weak var webkitCloudLease: WebKitCloudReadLease?
    // A weak lease disappears before its asynchronous native teardown joins
    // the prefetcher. Do not rebuild those same placeholders during that gap.
    private var webkitSessionActive = false
    private var webkitPreparing = false
    private var manifestBeforeBootstrap: TelegramGameManifest?
    #endif
    private var warmup: Task<Void, Never>?
    private var pendingSends: [Int64: CheckedContinuation<Int64, Error>] = [:]
    // A small upload can finish before its waiter is registered.
    private var finishedSends: [Int64: Result<Int64, Error>] = [:]
    private var uploadingFileID: Int32?
    private var jobTotal: Int64 = 0, jobCompleted: Int64 = 0, partSent: Int64 = 0, uploadName = ""
    private var samples: [(time: TimeInterval, done: Int64)] = []

    private var support: URL {
        FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("PCGames/Telegram/\(game)", isDirectory: true)
    }
    private var manifestURL: URL { support.appendingPathComponent("manifest.json") }
    private var stateURL: URL { support.appendingPathComponent("cache-state", isDirectory: true) }
    private var tempURL: URL { support.appendingPathComponent("upload-part.bin") }
    private var documents: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0] }
    var installedFolder: URL { documents.appendingPathComponent("Incoming/\(game)", isDirectory: true) }
    var cloudFolder: URL { documents.appendingPathComponent("CloudPlay/\(game)", isDirectory: true) }

    private init() {
        if let data = try? Data(contentsOf: manifestURL) { manifest = try? JSONDecoder().decode(TelegramGameManifest.self, from: data) }
    }

    var readyToPlay: Bool {
        guard let manifest, !manifest.files.isEmpty else { return false }
        return manifest.files.allSatisfy { manifest.complete($0) }
    }

    // MARK: Upload

    /// Uploads the given archives (relative paths) to the user's Saved Messages.
    /// Resumable: parts already recorded in the manifest are skipped.
    func upload(paths: [String], backgroundKeepAlive: Bool = true) async {
        if case .uploading = phase { return }  // one upload at a time
        finishedMessage = nil
        guard telegram.authorization == .ready, telegram.savedChatID != 0 else {
            phase = .failed("Connect Telegram first."); return
        }
        do {
            try FileManager.default.createDirectory(at: support, withIntermediateDirectories: true)
            var current = manifest ?? TelegramGameManifest(game: game, chat: telegram.savedChatID, files: [])
            guard current.chat == telegram.savedChatID else { throw StoreError.otherAccount }
            telegram.onUpdate = { [weak self] update in self?.handle(update) }
            // Remember the job so an interrupted upload resumes next launch.
            let previousIdleTimerState = UIApplication.shared.isIdleTimerDisabled
            UIApplication.shared.isIdleTimerDisabled = true
            #if !PC_WEBKIT_GAME_MAIN
            if backgroundKeepAlive { BackgroundUploadKeepAlive.shared.start() }
            #endif
            UserDefaults.standard.set(paths, forKey: Self.pendingUploadKey)
            defer {
                UIApplication.shared.isIdleTimerDisabled = previousIdleTimerState
                #if !PC_WEBKIT_GAME_MAIN
                if backgroundKeepAlive { BackgroundUploadKeepAlive.shared.stop() }
                #endif
            }
            jobTotal = 0; jobCompleted = 0; partSent = 0; samples = []
            for path in paths {
                let size = (try? FileManager.default.attributesOfItem(atPath: installedFolder.appendingPathComponent(path).path)[.size] as? Int64) ?? 0
                jobTotal += size
                jobCompleted += current.files.first(where: { $0.path == path })?.parts.reduce(0) { $0 + $1.size } ?? 0
            }
            for path in paths {
                try Task.checkCancellation()
                let source = installedFolder.appendingPathComponent(path)
                let size = try FileManager.default.attributesOfItem(atPath: source.path)[.size] as? Int64 ?? 0
                guard size > 0 else { continue }
                var entry = current.files.first(where: { $0.path == path }) ??
                    TelegramGameManifest.File(index: UInt32(current.files.count), path: path, size: size, parts: [])
                guard entry.size == size else { throw StoreError.changedFile(path) }
                let partSize = size <= Self.maximumPartBytes ? size : Self.splitPartBytes
                var offset = entry.parts.reduce(0) { $0 + $1.size }
                uploadName = path
                while offset < size {
                    try Task.checkCancellation()
                    let count = min(partSize, size - offset)
                    partSent = 0
                    report()
                    let upload: URL
                    if count == size { upload = source } else {
                        try copyRange(of: source, offset: offset, length: count, to: tempURL); upload = tempURL
                    }
                    let message = try await send(file: upload, caption: "PC Games \(game) \(path) part \(entry.parts.count + 1) bytes \(offset)-\(offset + count)")
                    if upload == tempURL { try? FileManager.default.removeItem(at: tempURL) }
                    entry.parts.append(.init(offset: offset, size: count, message: message))
                    jobCompleted += count; partSent = 0; report()
                    if let index = current.files.firstIndex(where: { $0.path == path }) { current.files[index] = entry }
                    else { current.files.append(entry) }
                    try save(current)
                    offset += count
                }
            }
            // Commit the recoverable cloud index only after every part has its
            // final server ID. A failed catalog send keeps this job resumable.
            // All part continuations have completed; catalog polling owns no
            // update callbacks and must not accumulate unused early-send entries.
            telegram.onUpdate = nil
            let owner = current.chat
            let commit = try HallowCatalogCommit(inventory: JSONEncoder().encode(current), owner: owner)
            let catalog = HallowSavedCatalogClient(td: { [weak self] request in
                guard let self else { throw CancellationError() }
                var fields = request
                guard let method = fields.removeValue(forKey: "@type") as? String else { throw HallowSavedCatalogError.invalid }
                return try await self.telegram.call(method, fields)
            }, requireCurrent: { [weak self] in
                guard let self, self.telegram.authorization == .ready,
                      self.telegram.savedChatID == owner else { throw HallowSavedCatalogError.wrongAccount }
            }, filesRoot: telegram.cacheRoot)
            _ = try await catalog.publish(commit)
            UserDefaults.standard.removeObject(forKey: Self.pendingUploadKey)
            phase = .idle
            finishedMessage = "Upload complete: \(Self.formatted(jobTotal)) stored in Telegram."
            #if !PC_WEBKIT_GAME_MAIN
            // Legacy development product only; HALLOW stays in the foreground.
            if backgroundKeepAlive && UIApplication.shared.applicationState != .active {
                try? await Task.sleep(nanoseconds: 2_000_000_000)
                TelegramPlayTrace.note("upload finished with the app in the background: closing")
                exit(0)
            }
            #endif
        } catch {
            try? FileManager.default.removeItem(at: tempURL)
            phase = .failed(Self.describe(error))
        }
        telegram.onUpdate = nil
    }

    private func send(file: URL, caption: String) async throws -> Int64 {
        let reply = try await telegram.call("sendMessage", [
            "chat_id": telegram.savedChatID,
            // Pinned TDLib schema: inputMessageDocument document:inputDocument caption:formattedText.
            "input_message_content": ["@type": "inputMessageDocument",
                "document": ["@type": "inputDocument",
                             "document": ["@type": "inputFileLocal", "path": file.path],
                             "disable_content_type_detection": true],
                "caption": ["@type": "formattedText", "text": caption]]])
        guard let temporary = TelegramFileState.integer(reply["id"]) else { throw StoreError.badReply }
        if let content = reply["content"] as? [String: Any], let document = content["document"] as? [String: Any],
           let inner = document["document"] as? [String: Any], let id = TelegramFileState.integer(inner["id"]) {
            uploadingFileID = Int32(truncatingIfNeeded: id)
        }
        // A sent message keeps its temporary ID until the upload completes.
        defer { uploadingFileID = nil }
        if let early = finishedSends.removeValue(forKey: temporary) { return try early.get() }
        return try await withCheckedThrowingContinuation { pendingSends[temporary] = $0 }
    }

    private func handle(_ update: [String: Any]) {
        switch update["@type"] as? String {
        case "updateFile":
            guard let file = update["file"] as? [String: Any], let id = TelegramFileState.integer(file["id"]),
                  Int32(truncatingIfNeeded: id) == uploadingFileID,
                  let remote = file["remote"] as? [String: Any],
                  let sent = TelegramFileState.integer(remote["uploaded_size"]) else { return }
            partSent = sent; report()
        case "updateMessageSendSucceeded":
            guard let old = TelegramFileState.integer(update["old_message_id"]),
                  let message = update["message"] as? [String: Any], let id = TelegramFileState.integer(message["id"]) else { return }
            if let waiter = pendingSends.removeValue(forKey: old) { waiter.resume(returning: id) }
            else { finishedSends[old] = .success(id) }
        case "updateMessageSendFailed":
            guard let old = TelegramFileState.integer(update["old_message_id"]) else { return }
            if let waiter = pendingSends.removeValue(forKey: old) { waiter.resume(throwing: StoreError.sendFailed) }
            else { finishedSends[old] = .failure(StoreError.sendFailed) }
        default: return
        }
    }

    // MARK: Play

    /// Prepares CloudPlay/<game> and routes the engine's reads of uploaded
    /// archives to Telegram. Returns the folder the engine should run from.
    func preparePlay(cacheLimitBytes: UInt64 = 6 << 30) async throws -> URL {
#if PC_WEBKIT_GAME_FILES
        guard !webkitSessionActive, !webkitPreparing else { throw StoreError.cache }
        webkitPreparing = true
        defer { webkitPreparing = false }
#endif
        guard let manifest, readyToPlay else { throw StoreError.notUploaded }
        guard telegram.authorization == .ready, telegram.savedChatID == manifest.chat else { throw StoreError.notConnected }
        phase = .preparing
        TelegramPlayTrace.note("preparePlay begin files=\(manifest.files.count)")
        defer { if phase == .preparing { phase = .idle } }
        // TDLib file IDs belong to this session: look each message up again.
        var table: [UInt32: [TelegramCloudFetchTable.Part]] = [:]
        for file in manifest.files {
            for part in file.parts {
                let message = try await telegram.call("getMessage", ["chat_id": manifest.chat, "message_id": part.message])
                guard let content = message["content"] as? [String: Any], let document = content["document"] as? [String: Any],
                      let inner = document["document"] as? [String: Any], let id = TelegramFileState.integer(inner["id"]),
                      TelegramFileState.integer(inner["size"]) == part.size else { throw StoreError.missingPart(file.path) }
                table[file.index, default: []].append(.init(offset: part.offset, size: part.size, fileID: Int32(truncatingIfNeeded: id)))
            }
        }
        TelegramPlayTrace.note("messages resolved")
#if PC_WEBKIT_GAME_FILES
        await releasePreparedWebKitCache()
#endif
        try preparePlaceholders(for: manifest)
        TelegramPlayTrace.note("placeholders ready")
#if !PC_WEBKIT_GAME_FILES
        detach()
#endif
        try FileManager.default.createDirectory(at: stateURL, withIntermediateDirectories: true)
        let fetchTable = TelegramCloudFetchTable(parts: table, reader: telegram.rangeReader)
        var fetcher = PCCloudFetcher(context: Unmanaged.passUnretained(fetchTable).toOpaque(), fetch: telegramCloudFetch)
        guard let cache = pc_cloud_files_create(stateURL.path, cacheLimitBytes, &fetcher) else { throw StoreError.cache }
        for file in manifest.files {
            let placeholder = cloudFolder.appendingPathComponent(file.path).path
            guard pc_cloud_files_add(cache, placeholder, UInt64(file.size), file.index) == 0 else {
                pc_cloud_files_destroy(cache); throw StoreError.cache
            }
        }
        self.fetchTable = fetchTable; self.cache = cache
        pc_games_cloud_attach(cache)
        // The order this game read its files in earlier sessions is downloaded
        // ahead of it (256 MiB ahead); the first 1.5 GiB of that order, the
        // startup working set, is the last to be evicted.
        _ = pc_cloud_files_start_prefetcher(cache, 256 << 20, 1536 << 20)
        var stats = PCCloudFilesStats(); pc_cloud_files_stats(cache, &stats)
        TelegramPlayTrace.note("cache attached profileBlocks=\(stats.profile_blocks)")
        warmup?.cancel()
        // With a saved read order the prefetcher covers the archive starts.
        guard stats.profile_blocks == 0 else { return cloudFolder }
        // First session: GTA computes for ~35 s before it reads its archives,
        // then reads the start of every one. Fetch those starts meanwhile, one
        // at a time: ~100 parallel downloads flood the main thread with
        // progress updates and stall the game's start (seen on the phone).
        // Same offset/limit as the engine's first-block read, so the two never
        // cancel each other.
        let starts = manifest.files.compactMap { file in table[file.index]?.first(where: { $0.offset == 0 }) }
        warmup = Task {
            for part in starts {
                if Task.isCancelled { return }
                TelegramPlayTrace.note("warmup fileID=\(part.fileID)")
                _ = try? await telegram.call("downloadFile", ["file_id": part.fileID, "priority": 1, "offset": 0,
                    "limit": min(part.size, Int64(PC_CLOUD_BLOCK_BYTES)), "synchronous": true])
            }
        }
        return cloudFolder
    }

    /// Only after the engine has stopped reading.
    func detach() {
        warmup?.cancel(); warmup = nil
        pc_games_cloud_attach(nil)
        if let cache { pc_cloud_files_destroy(cache) }
        cache = nil; fetchTable = nil
    }

    func cacheStats() -> PCCloudFilesStats? {
        #if PC_WEBKIT_GAME_FILES
        if let webkitCloudLease { return webkitCloudLease.stats() }
        #endif
        guard let cache else { return nil }
        var stats = PCCloudFilesStats(); pc_cloud_files_stats(cache, &stats); return stats
    }

    #if PC_WEBKIT_GAME_FILES
    /// Migrate the older archive-only upload before a cloud-only launch. The
    /// existing user's installation is an upload source here, never a runtime
    /// fallback. Subsequent launches require only the manifest and its cache.
    func ensureWebKitBootstrapUploaded(requiredPaths: [String]) async throws {
        guard !webkitSessionActive, !webkitPreparing, let current = manifest else { throw StoreError.cache }
        let present = Set(current.files.filter { current.complete($0) }.map { $0.path.lowercased() })
        guard requiredPaths.contains(where: { !present.contains($0.lowercased()) }) else { return }
        var paths = Set(requiredPaths.filter { !present.contains($0.lowercased()) })
        if let walk = FileManager.default.enumerator(at: installedFolder,
            includingPropertiesForKeys: [.isRegularFileKey, .isSymbolicLinkKey], options: [.skipsHiddenFiles]) {
            let prefix = installedFolder.standardizedFileURL.path + "/"
            for case let url as URL in walk {
                let metadata = try url.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey])
                guard metadata.isRegularFile == true, metadata.isSymbolicLink != true,
                      !["rpf", "log"].contains(url.pathExtension.lowercased()), url.standardizedFileURL.path.hasPrefix(prefix) else { continue }
                let relative = String(url.standardizedFileURL.path.dropFirst(prefix.count))
                // Repack bonus/tool archives are not game runtime inputs.
                // Do not upload those unrelated trees as part of startup.
                guard relative.split(separator: "/").first?.lowercased() != "bonus" else { continue }
                if !present.contains(relative.lowercased()) { paths.insert(relative) }
            }
        }
        for path in paths {
            guard Self.safeCloudPath(path), FileManager.default.fileExists(atPath: installedFolder.appendingPathComponent(path).path)
            else { throw StoreError.missingPart(path) }
        }
        manifestBeforeBootstrap = current
        await upload(paths: paths.sorted(), backgroundKeepAlive: false)
        try Task.checkCancellation()
        guard let updated = manifest, requiredPaths.allSatisfy({ path in
            updated.files.contains(where: { $0.path.caseInsensitiveCompare(path) == .orderedSame && updated.complete($0) })
        }) else { throw StoreError.cache }
    }
    private static func safeCloudPath(_ path: String) -> Bool { CloudPlaceholderLayout.safePath(path) }
    /// A synchronous cloud read needs TDLib's main actor. Destroy/join the
    /// prefetcher on a worker, retain its callback owner, and await completion
    /// before touching its placeholder files or block maps.
    func releasePreparedWebKitCache() async {
        warmup?.cancel(); warmup = nil; pc_games_cloud_attach(nil)
        guard let oldCache = cache else { return }
        let resources = BootstrapCache(cache: oldCache, owner: fetchTable as AnyObject?)
        cache = nil; fetchTable = nil
        await Task.detached(priority: .utility) { pc_cloud_files_destroy(resources.cache); withExtendedLifetime(resources.owner) {} }.value
    }
    private final class BootstrapCache: @unchecked Sendable {
        let cache: OpaquePointer
        let owner: AnyObject?
        init(cache: OpaquePointer, owner: AnyObject?) { self.cache = cache; self.owner = owner }
    }
    /// Fill the startup PE/configuration files through the same real cloud
    /// reader before WebKit's resource loader reads them as immutable data.
    func prepareWebKitBootstrap(requiredPaths: [String]) async throws {
        guard let cache, let fetchTable, let manifest else { throw StoreError.cache }
        let files = try requiredPaths.map { path -> (String, UInt64) in
            guard Self.safeCloudPath(path), let file = manifest.files.first(where: { $0.path.caseInsensitiveCompare(path) == .orderedSame }),
                  manifest.complete(file), file.size > 0, file.size <= 128 * 1024 * 1024 else { throw StoreError.missingPart(path) }
            return (cloudFolder.appendingPathComponent(file.path).path, UInt64(file.size))
        }
        let resources = BootstrapCache(cache: cache, owner: fetchTable)
        let work = Task.detached(priority: .userInitiated) {
            for (path, size) in files {
                try Task.checkCancellation()
                let fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW)
                guard fd >= 0 else { throw StoreError.cache }
                defer { close(fd) }
                var offset: UInt64 = 0
                while offset < size {
                    try Task.checkCancellation()
                    let count = min(UInt64(8 * 1024 * 1024), size - offset)
                    guard pc_cloud_files_prepare(resources.cache, fd, offset, count) == 0 else { throw StoreError.cache }
                    offset += count
                }
            }
            withExtendedLifetime(resources.owner) {}
        }
        try await withTaskCancellationHandler(operation: { try await work.value }, onCancel: { work.cancel() })
    }
    /// After preparePlay, transfers the existing cache and its callback owner
    /// to the WebKit session. C:\game uses the complete prepared game folder;
    /// C:\windows remains rooted in the app's supplied Windows libraries.
    /// One session owns reads. Closing it releases the cache off the main actor.
    func takePreparedWebKitFiles(windowsRoot: URL) throws -> WebKitNTFileHost {
        guard !webkitSessionActive, let cache, let fetchTable else { throw StoreError.cache }
        let lease = WebKitCloudReadLease(cache: cache, fetchOwner: fetchTable, onDestroyed: { [weak self] in
            Task { @MainActor [weak self] in self?.webkitSessionActive = false }
        })
        let host = try WebKitNTFileHost(directory: windowsRoot, gameDirectory: cloudFolder,
            readFile: { [lease] fd, offset, buffer in lease.read(fd: fd, offset: offset, into: buffer) })
        warmup?.cancel(); warmup = nil
        pc_games_cloud_attach(nil)
        lease.adopt(); webkitCloudLease = lease; webkitSessionActive = true
        self.cache = nil; self.fetchTable = nil
        return host
    }
    /// Uses the same queued file transport as the original-Windows game
    /// consumer. Register this handler as engine://local's hostService before
    /// loading its page; the session owns it until all guest execution stops.
    func takePreparedWebKitFileService(windowsRoot: URL,
                                      otherServices: WKScriptMessageHandlerWithReply) throws -> WebKitGameFileService {
        let files = try takePreparedWebKitFiles(windowsRoot: windowsRoot)
        return WebKitGameFileService(files: files, otherServices: otherServices)
    }
    #endif

    private func preparePlaceholders(for manifest: TelegramGameManifest) throws {
#if PC_WEBKIT_GAME_FILES
        let encoder = JSONEncoder(); encoder.outputFormatting = [.sortedKeys]
        let expected = try encoder.encode(manifest)
        let legacy = manifestBeforeBootstrap.flatMap { previous -> Data? in
            guard previous.chat == manifest.chat, previous.files.allSatisfy({ manifest.files.contains($0) }) else { return nil }
            return try? JSONEncoder().encode(previous.files.map { [$0.path, String($0.size)] })
        }
        try CloudPlaceholderLayout.prepare(folder: cloudFolder, state: stateURL, identity: expected,
            legacyIdentity: legacy, entries: manifest.files.map { CloudPlaceholderEntry(path: $0.path, size: $0.size) })
        manifestBeforeBootstrap = nil
#else
        let fm = FileManager.default
        let marker = cloudFolder.appendingPathComponent(".pc-games-placeholders.json")
        let expected = try JSONEncoder().encode(manifest.files.map { [$0.path, String($0.size)] })
        if let existing = try? Data(contentsOf: marker), existing == expected { return }
        // Rebuild from scratch: never reuse block maps for different placeholders.
        try? fm.removeItem(at: cloudFolder); try? fm.removeItem(at: stateURL)
        try fm.createDirectory(at: cloudFolder.deletingLastPathComponent(), withIntermediateDirectories: true)
        try fm.copyItem(at: installedFolder, to: cloudFolder) // APFS clone: no extra space
        for file in manifest.files {
            let path = cloudFolder.appendingPathComponent(file.path).path
            let fd = open(path, O_WRONLY | O_CLOEXEC)
            guard fd >= 0 else { throw StoreError.placeholder(file.path) }
            defer { close(fd) }
            guard ftruncate(fd, 0) == 0, ftruncate(fd, off_t(file.size)) == 0 else { throw StoreError.placeholder(file.path) }
        }
        try expected.write(to: marker, options: .atomic)
#endif
    }

    // MARK: Helpers

    /// Publishes progress; speed is the average over the last 15 seconds.
    private func report() {
        let now = ProcessInfo.processInfo.systemUptime, done = min(jobTotal, jobCompleted + partSent)
        samples.append((now, done))
        samples.removeAll { now - $0.time > 15 }
        var speed = 0.0
        if let first = samples.first, now - first.time >= 2 { speed = Double(done - first.done) / (now - first.time) }
        phase = .uploading(UploadProgress(file: uploadName, doneBytes: done, totalBytes: jobTotal, bytesPerSecond: max(0, speed)))
    }

    /// Documents/telegram-upload-status.json, for checking progress over USB.
    private func writeStatus() {
        var status: [String: Any] = ["uploadedBytes": manifest?.uploadedBytes ?? 0, "readyToPlay": readyToPlay,
                                     "updated": Date().timeIntervalSince1970]
        switch phase {
        case .idle: status["phase"] = "idle"
        case .preparing: status["phase"] = "preparing"
        case .failed(let reason): status["phase"] = "failed"; status["reason"] = reason
        case .uploading(let progress):
            status["phase"] = "uploading"; status["file"] = progress.file; status["doneBytes"] = progress.doneBytes
            status["totalBytes"] = progress.totalBytes; status["percent"] = (progress.fraction * 1000).rounded() / 10
            status["bytesPerSecond"] = Int(progress.bytesPerSecond)
            if let left = progress.secondsRemaining { status["secondsRemaining"] = Int(left) }
        }
        if let data = try? JSONSerialization.data(withJSONObject: status, options: [.sortedKeys]) {
            try? data.write(to: documents.appendingPathComponent("telegram-upload-status.json"), options: .atomic)
        }
    }

    private func save(_ value: TelegramGameManifest) throws {
        try JSONEncoder().encode(value).write(to: manifestURL, options: .atomic)
        manifest = value
    }

    private func copyRange(of source: URL, offset: Int64, length: Int64, to target: URL) throws {
        try? FileManager.default.removeItem(at: target)
        guard FileManager.default.createFile(atPath: target.path, contents: nil) else { throw StoreError.storage }
        let input = try FileHandle(forReadingFrom: source), output = try FileHandle(forWritingTo: target)
        defer { try? input.close(); try? output.close() }
        try input.seek(toOffset: UInt64(offset))
        var remaining = length
        while remaining > 0 {
            let chunk = try input.read(upToCount: Int(min(remaining, 8 << 20))) ?? Data()
            guard !chunk.isEmpty else { throw StoreError.storage }
            try output.write(contentsOf: chunk); remaining -= Int64(chunk.count)
        }
    }

    enum StoreError: Error {
        case otherAccount, changedFile(String), badReply, sendFailed, notUploaded, notConnected
        case missingPart(String), cache, placeholder(String), storage
    }
    static func describe(_ error: Error) -> String {
        if let telegram = error as? TelegramDownloadsModel.TelegramRequestError {
            return telegram.code == 406 ? "Telegram could not complete the request." :
                "Telegram error \(telegram.code): \(telegram.message)"
        }
        // The game index is published last; every stored part stays recorded,
        // so retrying the upload skips them and only republishes the index.
        if let catalog = error as? HallowSavedCatalogError {
            let reason: String
            switch catalog {
            case .wrongAccount: reason = "The Telegram account changed before the upload finished. Connect the same account and upload again to finish."
            case .incomplete: reason = "Some game parts are not fully stored yet. Upload again to finish."
            case .conflict: reason = "Telegram returned a game index that does not match this upload. Upload again to finish."
            case .unavailable: reason = "Telegram did not confirm the game index. Check your connection and upload again to finish."
            case .invalid: reason = "Telegram returned an unexpected reply while saving the game index. Upload again to finish."
            }
            return "\(reason) (catalog: \(catalog))"
        }
        if !(error is StoreError) { return "Error: \(error.localizedDescription) (\(String(describing: error)))" }
        switch error as? StoreError {
        case .otherAccount: return "These game files were stored with a different Telegram account."
        case .changedFile(let path): return "\(path) changed since it was stored. Store it again."
        case .sendFailed: return "Telegram could not finish the upload. Check your connection and try again."
        case .notUploaded: return "The game is not fully stored in Telegram yet."
        case .notConnected: return "Connect the same Telegram account to play from Telegram."
        case .missingPart(let path): return "A stored part of \(path) is missing from Telegram."
        case .placeholder, .cache: return "The Telegram copy of the game could not be prepared."
        case .storage: return "There is not enough free space for the upload."
        default: return "Telegram did not answer. Check your connection and try again."
        }
    }
}
