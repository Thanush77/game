import SwiftUI
import RuntimeCore
import Darwin

/// Read-only availability/header probe of the existing account's GTA manifest.
/// Never starts a Windows runtime, modifies game bytes or downloads a full game.
@MainActor private enum HallowGTAProbe {
    enum Failure: Error { case account, manifest, document, sample }
    static func run() async throws -> [String: Any] {
        let telegram = TelegramDownloadsModel.shared
        telegram.connect()
        let deadline = ProcessInfo.processInfo.systemUptime + 20
        while telegram.authorization != .ready {
            try Task.checkCancellation()
            guard ProcessInfo.processInfo.systemUptime < deadline else { throw Failure.account }
            try await Task.sleep(nanoseconds: 200_000_000)
        }
        let account = try await telegram.call("getMe", [:])
        guard let manifest = TelegramGameStore.shared.manifest, manifest.game == "GTA5",
              TelegramFileState.integer(account["id"]) == manifest.chat,
              (1...10_000).contains(manifest.files.count),
              Set(manifest.files.map(\.index)).count == manifest.files.count,
              Set(manifest.files.map { $0.path.lowercased() }).count == manifest.files.count else { throw Failure.manifest }
        var requests: [(file: TelegramGameManifest.File, part: TelegramGameManifest.Part)] = []
        var declaredBytes: Int64 = 0
        for file in manifest.files {
            guard file.size > 0, file.size <= 1_099_511_627_776, !file.path.hasPrefix("/"),
                  !file.path.contains("\\"), !file.path.split(separator: "/", omittingEmptySubsequences: false).contains(where: { $0.isEmpty || $0 == ".." || $0 == "." }) else { throw Failure.manifest }
            var end: Int64 = 0
            for part in file.parts {
                guard part.offset == end, part.size > 0, part.size <= 2_097_152_000,
                      part.size <= file.size - end, part.message > 0 else { throw Failure.manifest }
                end += part.size; requests.append((file, part))
            }
            guard end == file.size, requests.count <= 10_000 else { throw Failure.manifest }
            declaredBytes += file.size
        }
        var resolved: [Int64: (id: Int32, size: Int64)] = [:]
        for start in stride(from: 0, to: requests.count, by: 50) {
            try Task.checkCancellation()
            let ids = requests[start..<min(start + 50, requests.count)].map { $0.part.message }
            let reply = try await telegram.call("getMessages", ["chat_id": manifest.chat, "message_ids": ids])
            guard let messages = reply["messages"] as? [Any], messages.count == ids.count else { throw Failure.document }
            for message in messages {
                guard let value = message as? [String: Any], let messageID = TelegramFileState.integer(value["id"]),
                      let content = value["content"] as? [String: Any], let document = content["document"] as? [String: Any],
                      let file = document["document"] as? [String: Any], let id = TelegramFileState.integer(file["id"]),
                      let size = TelegramFileState.integer(file["size"]), id > 0, id <= Int32.max, size > 0 else { throw Failure.document }
                resolved[messageID] = (Int32(id), size)
            }
        }
        guard requests.allSatisfy({ resolved[$0.part.message]?.size == $0.part.size }) else { throw Failure.document }
        var samples: [[String: Any]] = []
        for name in ["GTA5.exe", "PlayGTAV.exe"] {
            guard let request = requests.first(where: { $0.file.path == name && $0.part.offset == 0 }),
                  let part = resolved[request.part.message] else { throw Failure.manifest }
            let bytes = try await sample(telegram: telegram, id: part.id, size: part.size)
            let values = [UInt8](bytes)
            let mz = values.count >= 64 && values[0] == 0x4d && values[1] == 0x5a
            let peOffset = mz ? (0..<4).reduce(0) { $0 | (Int(values[0x3c + $1]) << ($1 * 8)) } : -1
            let pe = peOffset >= 0 && peOffset <= values.count - 26 && Array(values[peOffset..<(peOffset + 4)]) == [0x50, 0x45, 0, 0]
            guard mz, pe else { throw Failure.sample }
            samples.append(["file": name, "requestedSampleBytes": bytes.count, "sampleSHA256": HallowDataManifest.hash(bytes),
                "MZ": mz, "PE": pe, "machine": Int(values[peOffset + 4]) | Int(values[peOffset + 5]) << 8,
                "optionalHeaderMagic": Int(values[peOffset + 24]) | Int(values[peOffset + 25]) << 8])
        }
        return ["status": "PASS", "scope": "Existing GTA Telegram metadata and bounded executable-header reads; no game execution",
            "buildID": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown",
            "game": manifest.game, "files": manifest.files.count, "parts": requests.count,
            "metadataPartsResolved": requests.count, "declaredBytes": declaredBytes, "headerSamples": samples,
            "fullContentIntegrityVerified": false, "gameExecuted": false, "accountDataPreserved": true]
    }
    private static func sample(telegram: TelegramDownloadsModel, id: Int32, size: Int64) async throws -> Data {
        let count = min(Int64(4096), size)
        let file = try await telegram.call("downloadFile", ["file_id": id, "priority": 16, "offset": 0, "limit": count, "synchronous": true])
        let available = try await telegram.call("getFileDownloadedPrefixSize", ["file_id": id, "offset": 0])
        guard TelegramFileState.integer(file["id"]) == Int64(id), TelegramFileState.integer(file["size"]) == size,
              (TelegramFileState.integer(available["size"]) ?? -1) >= count,
              let local = file["local"] as? [String: Any], let path = local["path"] as? String else { throw Failure.sample }
        let fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW)
        guard fd >= 0 else { throw Failure.sample }
        defer { close(fd) }
        var metadata = stat()
        guard fstat(fd, &metadata) == 0, metadata.st_mode & S_IFMT == S_IFREG, metadata.st_size >= count else { throw Failure.sample }
        var bytes = Data(count: Int(count))
        let complete = bytes.withUnsafeMutableBytes { buffer in
            var got = 0
            while got < buffer.count {
                let size = pread(fd, buffer.baseAddress! + got, buffer.count - got, off_t(got))
                if size < 0, errno == EINTR { continue }
                if size <= 0 { return false }; got += size
            }
            return true
        }
        guard complete else { throw Failure.sample }
        return bytes
    }
}

@MainActor struct HallowGTAProbeView: View {
    @State private var started = false
    @State private var status = "Checking existing GTA V Telegram documents…"
    var body: some View {
        VStack(spacing: 20) {
            Text("HALLOW · GTA V library check").font(.title2)
            Text(status)
            Text("Read-only metadata and header validation. Game CPU/GPU execution stays off this iPhone.").font(.caption)
        }.padding().preferredColorScheme(.dark).task {
            guard !started else { return }; started = true
            let report: [String: Any]
            do { report = try await HallowGTAProbe.run(); status = "GTA V documents and executable headers verified. Remote game worker required." }
            catch {
                var failure: [String: Any] = ["status": "FAIL", "errorType": String(reflecting: type(of: error)), "gameExecuted": false]
                if let error = error as? TelegramDownloadsModel.TelegramRequestError { failure["telegramErrorCode"] = error.code }
                report = failure; status = "The library check could not complete. Safe diagnostics were saved."
            }
            let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("HallowLab")
            try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys, .prettyPrinted]) {
                try? data.write(to: folder.appendingPathComponent("gta-library-audit.json"), options: .atomic)
            }
        }
    }
}
