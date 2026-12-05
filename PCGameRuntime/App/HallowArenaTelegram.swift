import Foundation
import RuntimeCore

/// Uses the user's existing HALLOW TDLib session and Saved Messages. Only the
/// original Arena level or explicitly supplied research worker is uploaded.
/// User game/account data is never cleaned up.
@MainActor enum HallowArenaTelegram {
    private static let attemptID = UUID().uuidString
    enum Failure: String, Error { case authentication, invalidReply, uploadTimeout, integrity }
    static func record(stage: String, error: Error? = nil) {
        let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("HallowLab")
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let connection = TelegramDownloadsModel.shared.launchConnectionState
        var report: [String: Any] = ["stage": stage,
            "attemptID": attemptID,
            "authorization": connection["authorization"] ?? "unknown", "configured": connection["configured"] ?? false,
            "buildID": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown"]
        if error != nil, let data = try? Data(contentsOf: folder.appendingPathComponent("arena-telegram-stage.json")),
           let previous = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
            report["failedAtStage"] = previous["stage"]
        }
        if let error = error as? Failure { report["failure"] = error.rawValue }
        else if let error = error as? TelegramDownloadsModel.TelegramRequestError { report["telegramErrorCode"] = error.code }
        else if let error { report["errorType"] = String(reflecting: type(of: error)) }
        if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys]) {
            try? data.write(to: folder.appendingPathComponent("arena-telegram-stage.json"), options: .atomic)
        }
    }
    struct CloudReference: Codable {
        let owner: Int64
        let remoteID: String
        let sha256: String
        let bytes: Int
    }
    static func roundTrip(artifactURL: URL? = nil, capsule: Bool = false) async throws -> (Data, [String: Any]) {
        guard !capsule || artifactURL != nil else { throw Failure.integrity }
        let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("HallowLab")
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let receipt = folder.appendingPathComponent(capsule ? "capsule-telegram-transfer.json" : artifactURL == nil ? "arena-telegram-transfer.json" : "engine-telegram-transfer.json")
        if FileManager.default.fileExists(atPath: receipt.path) { try FileManager.default.removeItem(at: receipt) }
        let telegram = TelegramDownloadsModel.shared
        record(stage: "connecting")
        telegram.connect()
        let authorizationDeadline = ProcessInfo.processInfo.systemUptime + 20
        while telegram.authorization != .ready {
            try Task.checkCancellation()
            guard ProcessInfo.processInfo.systemUptime < authorizationDeadline else { throw Failure.authentication }
            switch telegram.authorization {
            case .phone, .code, .password, .email, .emailCode, .confirmElsewhere, .unsupported, .closing:
                throw Failure.authentication
            default: break
            }
            try await Task.sleep(nanoseconds: 200_000_000)
        }
        record(stage: "resolving-account")
        let account = try await telegram.call("getMe", [:])
        guard let owner = TelegramFileState.integer(account["id"]), owner != 0 else { throw Failure.invalidReply }
        // Authorization becomes ready before the downloads UI finishes its own
        // asynchronous Saved Messages lookup. Resolve this dependency explicitly.
        record(stage: "resolving-saved-messages")
        let chat = try await telegram.call("createPrivateChat", ["user_id": owner, "force": false])
        guard let chatID = TelegramFileState.integer(chat["id"]), chatID != 0 else { throw Failure.invalidReply }
        let encoder = JSONEncoder(); encoder.outputFormatting = [.sortedKeys]
        let original: Data
        if let artifactURL {
            guard let size = try artifactURL.resourceValues(forKeys: [.fileSizeKey]).fileSize,
                  (1...16_777_216).contains(size) else { throw Failure.integrity }
            original = try Data(contentsOf: artifactURL)
        } else { original = try encoder.encode(ArenaLevel()) }
        if capsule { _ = try HaloGuestCapsule.open(original) }
        let digest = HallowDataManifest.hash(original)
        let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("HallowArenaCloud", isDirectory: true)
        try FileManager.default.createDirectory(at: support, withIntermediateDirectories: true)
        let referenceURL = support.appendingPathComponent(capsule ? "reference-capsule.json" : artifactURL == nil ? "reference.json" : "reference-engine.json")
        let export = support.appendingPathComponent(capsule ? "hallow-original-guest-v1.json" : artifactURL == nil ? "hallow-arena-level-v1.json" : "hallow-remote-engine-v1.bin")
        let start = ProcessInfo.processInfo.systemUptime
        var uploadedNow = false
        let reference: CloudReference
        if let data = try? Data(contentsOf: referenceURL), let existing = try? JSONDecoder().decode(CloudReference.self, from: data),
           existing.owner == owner, existing.sha256 == digest, existing.bytes == original.count {
            reference = existing
        } else {
            record(stage: "sending-original-level")
            try original.write(to: export, options: .atomic)
            let sent = try await telegram.call("sendMessage", ["chat_id": chatID,
                "input_message_content": ["@type": "inputMessageDocument",
                    "document": ["@type": "inputDocument", "document": ["@type": "inputFileLocal", "path": export.path],
                                 "disable_content_type_detection": true],
                    "caption": ["@type": "formattedText", "text": capsule
                        ? "HALLOW original bounded guest capsule v1. Telegram stores this data; the bundled interpreter executes it on the iPhone CPU."
                        : artifactURL == nil
                        ? "HALLOW Arena — original test-game level v1 (data only)"
                        : "HALLOW remote engine — original macOS x86-64 research worker. Stored as data; not executed on iPhone."]]])
            guard let content = sent["content"] as? [String: Any], let document = content["document"] as? [String: Any],
                  let file = document["document"] as? [String: Any], let id = TelegramFileState.integer(file["id"]),
                  id > 0, id <= Int32.max else { throw Failure.invalidReply }
            let deadline = ProcessInfo.processInfo.systemUptime + 60
            record(stage: "waiting-for-upload")
            var remoteID: String?
            while ProcessInfo.processInfo.systemUptime < deadline {
                try Task.checkCancellation()
                let file = try await telegram.call("getFile", ["file_id": id])
                if let remote = file["remote"] as? [String: Any], remote["is_uploading_completed"] as? Bool == true,
                   let remoteName = remote["id"] as? String, !remoteName.isEmpty {
                    remoteID = remoteName; break
                }
                try await Task.sleep(nanoseconds: 250_000_000)
            }
            guard let remoteID else { throw Failure.uploadTimeout }
            reference = .init(owner: owner, remoteID: remoteID, sha256: digest, bytes: original.count)
            try encoder.encode(reference).write(to: referenceURL, options: .atomic)
            uploadedNow = true
        }
        record(stage: "resolving-uploaded-document")
        let resolved = try await telegram.call("getRemoteFile", ["remote_file_id": reference.remoteID,
                                                                 "file_type": ["@type": "fileTypeDocument"]])
        guard let fileID = TelegramFileState.integer(resolved["id"]), fileID > 0, fileID <= Int32.max,
              TelegramFileState.integer(resolved["size"]) == Int64(reference.bytes), reference.bytes <= 16_777_216 else { throw Failure.invalidReply }
        // Evict only this identified synthetic document's disposable TDLib copy.
        // This ensures a local copy cannot satisfy the fresh download validation.
        record(stage: "evicting-synthetic-document-cache")
        // TDLib preserves an external upload source. It belongs to this test,
        // so retire our generated export as well, after remote completion.
        if FileManager.default.fileExists(atPath: export.path) { try FileManager.default.removeItem(at: export) }
        _ = try await telegram.call("deleteFile", ["file_id": fileID])
        let before = try await telegram.call("getFile", ["file_id": fileID])
        let beforeLocal = before["local"] as? [String: Any]
        let beforePath = beforeLocal?["path"] as? String ?? ""
        let beforeFileExists = !beforePath.isEmpty && FileManager.default.fileExists(atPath: beforePath)
        // TDLib may retain completed metadata for an external upload source
        // after that generated source was removed. Check real file absence.
        let localCopyAbsent = !beforeFileExists
        guard localCopyAbsent else { throw Failure.integrity }
        record(stage: "downloading-original-level")
        let downloadStart = ProcessInfo.processInfo.systemUptime
        let downloaded = try await telegram.call("downloadFile", ["file_id": fileID, "priority": 16,
                                                                "offset": 0, "limit": 0, "synchronous": true])
        guard TelegramFileState.integer(downloaded["id"]) == fileID,
              TelegramFileState.integer(downloaded["size"]) == Int64(reference.bytes),
              let local = downloaded["local"] as? [String: Any], local["is_downloading_completed"] as? Bool == true,
              let path = local["path"] as? String, !path.isEmpty else { throw Failure.invalidReply }
        let data = try Data(contentsOf: URL(fileURLWithPath: path))
        record(stage: "verifying-downloaded-level")
        guard data.count == reference.bytes, HallowDataManifest.hash(data) == reference.sha256,
              data == original else { throw Failure.integrity }
        if artifactURL == nil { let level = try JSONDecoder().decode(ArenaLevel.self, from: data); try level.validate() }
        // Account IDs, remote file identifiers and local TDLib paths stay private.
        let evidence: [String: Any] = ["status": "PASS", "transport": "Official TDLib / user Saved Messages",
                       "attemptID": attemptID, "buildID": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown",
                       "artifact": capsule ? "original-bounded-guest-capsule" : artifactURL == nil ? "original-game-level" : "remote-engine-worker-macos-x86-64",
                       "uploadedThisRun": uploadedNow, "bytes": data.count, "sha256": reference.sha256,
                       "localCopyAbsentBeforeDownload": localCopyAbsent, "downloadCompleted": true, "integrityVerified": true,
                       "tdlibCompletedBeforeDownload": beforeLocal?["is_downloading_completed"] as? Bool ?? false,
                       "tdlibPathExistedBeforeDownload": beforeFileExists,
                       "downloadSeconds": ProcessInfo.processInfo.systemUptime - downloadStart,
                       "roundTripSeconds": ProcessInfo.processInfo.systemUptime - start,
                       "executionHardware": "This operation verifies data only; game execution is a separate stage"]
        record(stage: "verified-transfer-complete")
        if let report = try? JSONSerialization.data(withJSONObject: evidence, options: [.sortedKeys, .prettyPrinted]) {
            try? report.write(to: receipt, options: .atomic)
        }
        if artifactURL != nil, !capsule { try data.write(to: folder.appendingPathComponent("engine-restored.bin"), options: .atomic) }
        return (data, evidence)
    }
}
