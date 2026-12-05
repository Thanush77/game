// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_VERIFIED_SOURCE_TEST
import Foundation

private enum SourceCheck: Error { case failed(String) }

/// Own fixture data only. The production client still performs its real
/// account/message/caption/prefix and regular-file checks around these replies.
@MainActor private final class SourceTelegram {
    let root: URL
    let data: Data
    let integrity: HallowGameIntegrity
    let commit: HallowCatalogCommit
    let parts: [Data]
    var owner: Int64 = 42
    var payloadReads = 0
    var corruptByte: Int?
    var wrongSender = false
    var forwarded = false
    var available = true
    var switchOwnerOnDownload = false
    var cancelOnDownload = false

    init(root: URL, wrongWholeHash: Bool = false) throws {
        self.root = root
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        data = Data((0..<140_037).map { UInt8(truncatingIfNeeded: $0 * 31 + 7) })
        parts = [data.subdata(in: 0..<70_001), data.subdata(in: 70_001..<140_004), data.subdata(in: 140_004..<140_037)]
        var offset: Int64 = 0
        var described = [HallowGameIntegrity.Part](), mapped = [HallowSavedUpload.Part]()
        for (index, part) in parts.enumerated() {
            described.append(.init(offset: offset, size: Int64(part.count), sha256: HallowGameIntegrity.hash(part)))
            mapped.append(.init(offset: offset, size: Int64(part.count), message: Int64(index + 20) * 1_048_576))
            offset += Int64(part.count)
        }
        let hash = wrongWholeHash ? String(repeating: "e", count: 64) : HallowGameIntegrity.hash(data)
        integrity = HallowGameIntegrity(version: 1, owner: 42, upload: String(repeating: "a", count: 32), game: "OwnedFixture",
            files: [.init(index: 0, path: "owned.exe", size: Int64(data.count), sha256: hash, parts: described)])
        let bytes = try integrity.encoded()
        let inventory = HallowSavedUpload(version: 1, game: "OwnedFixture", chat: 42,
            files: [.init(index: 0, path: "owned.exe", size: Int64(data.count), parts: mapped)])
        commit = try HallowCatalogCommit(inventory: JSONEncoder().encode(inventory), owner: 42, uploadID: integrity.upload,
            integrity: .init(message: 10 * 1_048_576, bytes: bytes.count, sha256: HallowGameIntegrity.hash(bytes)))
    }

    func message(_ id: Int64) throws -> [String: Any] {
        let fileID: Int, size: Int, caption: String, filename: String
        if id == 10 * 1_048_576 {
            fileID = 90; size = try integrity.encoded().count
            caption = "HALLOW-INTEGRITY v1 \(commit.id) \(commit.integrity!.sha256)"
            filename = HallowGameIntegrity.filename
        } else {
            guard let index = commit.inventory.value.files[0].parts.firstIndex(where: { $0.message == id }) else {
                throw SourceCheck.failed("unexpected fixture message")
            }
            let part = commit.inventory.value.files[0].parts[index]
            fileID = index + 100; size = Int(part.size)
            caption = "PC Games OwnedFixture owned.exe part \(index + 1) bytes \(part.offset)-\(part.offset + part.size)"
            filename = "part.bin"
        }
        var result: [String: Any] = ["id": id, "chat_id": Int64(42), "is_outgoing": true,
            "sender_id": ["@type": "messageSenderUser", "user_id": wrongSender ? Int64(99) : Int64(42)],
            "content": ["@type": "messageDocument", "caption": ["text": caption],
                "document": ["file_name": filename, "document": ["id": fileID, "size": size]]]]
        if forwarded { result["forward_info"] = ["@type": "messageForwardInfo"] }
        return result
    }

    func send(_ request: [String: Any]) async throws -> [String: Any] {
        switch request["@type"] as? String {
        case "getMe": return ["id": owner]
        case "getMessages":
            guard (request["chat_id"] as? NSNumber)?.int64Value == 42,
                  let ids = request["message_ids"] as? [Int64] else { throw SourceCheck.failed("fixture account request") }
            return ["messages": try ids.map { try message($0) }]
        case "downloadFile":
            guard let id = (request["file_id"] as? NSNumber)?.intValue, (100..<103).contains(id),
                  let offset = (request["offset"] as? NSNumber)?.intValue,
                  let limit = (request["limit"] as? NSNumber)?.intValue,
                  offset >= 0, limit > 0, limit <= 65_536, offset + limit <= parts[id - 100].count else {
                throw SourceCheck.failed("fixture unbounded download")
            }
            payloadReads += 1
            if cancelOnDownload { throw CancellationError() }
            var payload = parts[id - 100]
            let start = Int(integrity.files[0].parts[id - 100].offset)
            if let corruptByte, (start..<start + payload.count).contains(corruptByte) { payload[corruptByte - start] ^= 0xff }
            let path = root.appendingPathComponent("\(id).bin")
            try payload.write(to: path)
            if switchOwnerOnDownload { owner = 99 }
            return ["id": id, "size": payload.count, "local": ["path": path.path]]
        case "getFileDownloadedPrefixSize":
            guard let id = (request["file_id"] as? NSNumber)?.intValue, (100..<103).contains(id),
                  let offset = (request["offset"] as? NSNumber)?.intValue else { throw SourceCheck.failed("fixture prefix request") }
            return ["@type": "fileDownloadedPrefixSize", "size": available ? parts[id - 100].count - offset : 0]
        default: throw SourceCheck.failed("unexpected fixture operation")
        }
    }

    func client() -> HallowSavedCatalogClient {
        HallowSavedCatalogClient(td: { try await self.send($0) }, requireCurrent: {}, filesRoot: root,
            readDocument: { id, size in
                let bytes = try self.integrity.encoded()
                guard id == 90, bytes.count == size else { throw SourceCheck.failed("fixture metadata request") }
                return bytes
            })
    }
}

@MainActor private final class SourceReadGate {
    var entered = false
    var continuation: CheckedContinuation<Void, Never>?
    var enteredWaiter: CheckedContinuation<Void, Never>?
    func wait() async {
        entered = true
        enteredWaiter?.resume(); enteredWaiter = nil
        await withCheckedContinuation { continuation = $0 }
    }
    func waitUntilEntered() async {
        if entered { return }
        await withCheckedContinuation { enteredWaiter = $0 }
    }
    func resume() { continuation?.resume(); continuation = nil }
}

@main private enum VerifiedGameSourceProbe {
    @MainActor static func main() async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent("hallow-source-fixture-" + UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: root) }
        var checks = [String]()
        func check(_ condition: Bool, _ label: String) throws {
            guard condition else { throw SourceCheck.failed(label) }; checks.append(label)
        }
        let fixture = try SourceTelegram(root: root.appendingPathComponent("valid"))
        let source = try await HallowVerifiedGameSource.open(commit: fixture.commit, client: fixture.client())
        let hash = fixture.integrity.files[0].sha256
        let first = try await source.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 17, length: 11)
        try check(first.bytes == fixture.data.subdata(in: 17..<28), "exact bounded range from actual catalog client")
        try check(first.receipt.verifiedPartIndices == [0] && first.receipt.verifiedBytes == 70_001 &&
            first.receipt.readCalls == 2 && !first.receipt.wholeFileSHA256Verified, "prefix verifies whole touched part without claiming whole file")
        try check(first.receipt.binding.catalogSHA256 == fixture.commit.digest && first.receipt.binding.indexSHA256 == fixture.commit.integrity!.sha256 &&
            first.receipt.binding.owner == 42 && first.receipt.binding.fileSHA256 == hash, "account catalog index and original hash are bound")
        try check(try first.receipt.binding.identifier() == source.binding(file: 0, expectedFileSHA256: hash).identifier(), "stable content identity")
        let cross = try await source.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 69_991, length: 30)
        try check(cross.bytes == fixture.data.subdata(in: 69_991..<70_021) && cross.receipt.verifiedPartIndices == [0, 1], "logical read crosses part boundary exactly")
        let whole = try await source.verifiedFile(file: 0, expectedFileSHA256: hash)
        try check(whole.bytes == fixture.data && whole.receipt.wholeFileSHA256Verified && whole.receipt.verifiedBytes == Int64(fixture.data.count) &&
            whole.receipt.verifiedPartIndices == [0, 1, 2] && whole.receipt.readCalls == 5, "single full-file pass verifies all parts and concatenated hash")
        var before = fixture.payloadReads
        do {
            _ = try await source.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 0, length: 1, verificationByteLimit: 70_000)
            throw SourceCheck.failed("part verification limit ignored")
        } catch HallowVerifiedGameSource.Failure.verificationLimit(let required, let allowed) {
            try check(required == 70_001 && allowed == 70_000 && fixture.payloadReads == before, "oversize touched part defers before payload reads")
        }
        do {
            _ = try await source.verifiedFile(file: 0, expectedFileSHA256: hash, maximumFileBytes: 140_036)
            throw SourceCheck.failed("whole-file limit ignored")
        } catch HallowVerifiedGameSource.Failure.fileLimit(let required, let allowed) {
            try check(required == 140_037 && allowed == 140_036 && fixture.payloadReads == before, "full-file limit defers before payload reads")
        }
        do {
            _ = try await source.verifiedRange(file: 0, expectedFileSHA256: String(repeating: "e", count: 64), offset: 0, length: 1)
            throw SourceCheck.failed("different original accepted")
        } catch HallowVerifiedGameSource.Failure.conflict {
            try check(fixture.payloadReads == before, "different expected original is rejected before read")
        }
        for (offset, length) in [(-1, 1), (140_037, 1), (0, 0), (0, 8 * 1_048_576 + 1)] {
            do {
                _ = try await source.verifiedRange(file: 0, expectedFileSHA256: hash, offset: Int64(offset), length: length)
                throw SourceCheck.failed("invalid range accepted")
            } catch HallowVerifiedGameSource.Failure.invalid { }
        }
        try check(fixture.payloadReads == before, "invalid ranges perform no payload reads")
        fixture.corruptByte = 70_000
        do {
            _ = try await source.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 0, length: 16)
            throw SourceCheck.failed("corruption outside requested prefix accepted")
        } catch HallowVerifiedGameSource.Failure.conflict { checks.append("entire touched-part checksum catches corruption outside prefix") }
        fixture.corruptByte = nil
        let retry = try await source.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 0, length: 16)
        try check(retry.bytes == fixture.data.prefix(16), "failed verification releases reader for clean retry")
        fixture.wrongSender = true
        do {
            _ = try await source.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 0, length: 1)
            throw SourceCheck.failed("wrong sender accepted")
        } catch HallowSavedCatalogError.incomplete { checks.append("actual TDLib path rejects wrong message sender") }
        fixture.wrongSender = false; fixture.forwarded = true
        do {
            _ = try await source.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 0, length: 1)
            throw SourceCheck.failed("forwarded source accepted")
        } catch HallowSavedCatalogError.incomplete { checks.append("actual TDLib path rejects forwarded part") }
        fixture.forwarded = false; fixture.switchOwnerOnDownload = true
        do {
            _ = try await source.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 0, length: 1)
            throw SourceCheck.failed("account changed during read")
        } catch HallowSavedCatalogError.wrongAccount { checks.append("account switch during payload read rejects result") }
        fixture.switchOwnerOnDownload = false; fixture.owner = 42; fixture.available = false
        do {
            _ = try await source.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 0, length: 1)
            throw SourceCheck.failed("unavailable prefix accepted")
        } catch HallowSavedCatalogError.incomplete { checks.append("aggregate download bytes cannot replace range availability") }
        fixture.available = true; fixture.cancelOnDownload = true
        do {
            _ = try await source.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 0, length: 1)
            throw SourceCheck.failed("cancel swallowed")
        } catch is CancellationError { checks.append("midstream cancellation propagates without a receipt") }
        fixture.cancelOnDownload = false
        before = fixture.payloadReads
        let cancelled = Task { @MainActor in try await source.verifiedFile(file: 0, expectedFileSHA256: hash) }
        cancelled.cancel()
        do { _ = try await cancelled.value; throw SourceCheck.failed("initial cancellation ignored") }
        catch is CancellationError { try check(fixture.payloadReads == before, "already cancelled read performs no payload access") }
        let inconsistent = try SourceTelegram(root: root.appendingPathComponent("inconsistent"), wrongWholeHash: true)
        let badSource = try await HallowVerifiedGameSource.open(commit: inconsistent.commit, client: inconsistent.client())
        do {
            _ = try await badSource.verifiedFile(file: 0, expectedFileSHA256: inconsistent.integrity.files[0].sha256)
            throw SourceCheck.failed("inconsistent concatenated file hash accepted")
        } catch HallowVerifiedGameSource.Failure.conflict { checks.append("matching part hashes do not bypass whole-file hash") }
        let short = try await HallowVerifiedGameSource.open(commit: fixture.commit,
            loadIntegrity: { _ in fixture.integrity }, readRange: { _, _, _, _ in Data() })
        do {
            _ = try await short.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 0, length: 1)
            throw SourceCheck.failed("short callback accepted")
        } catch HallowVerifiedGameSource.Failure.shortRead { checks.append("short source result cannot obtain verification receipt") }
        do {
            _ = try await HallowVerifiedGameSource.open(commit: fixture.commit,
                loadIntegrity: { _ in inconsistent.integrity }, readRange: { _, _, _, _ in Data() })
            throw SourceCheck.failed("wrong index accepted")
        } catch HallowVerifiedGameSource.Failure.conflict { checks.append("canonical integrity document must match catalog hash") }
        let legacy = try HallowCatalogCommit(inventory: fixture.commit.inventory.canonical, owner: 42)
        do {
            _ = try await HallowVerifiedGameSource.open(commit: legacy, client: fixture.client())
            throw SourceCheck.failed("legacy unverified source accepted")
        } catch HallowVerifiedGameSource.Failure.missingIntegrity { checks.append("legacy no-hash catalogs remain explicit unverified sources") }
        let gate = SourceReadGate()
        let serial = try await HallowVerifiedGameSource.open(commit: fixture.commit, loadIntegrity: { _ in fixture.integrity },
            readRange: { _, _, offset, count in
                if !gate.entered { await gate.wait() }
                return fixture.data.subdata(in: Int(offset)..<Int(offset) + count)
            })
        let pending = Task { @MainActor in try await serial.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 0, length: 1) }
        await gate.waitUntilEntered()
        try check(gate.entered, "serial-read fixture reached suspended payload")
        do {
            _ = try await serial.verifiedRange(file: 0, expectedFileSHA256: hash, offset: 1, length: 1)
            gate.resume(); _ = try await pending.value
            throw SourceCheck.failed("concurrent logical read accepted")
        } catch HallowVerifiedGameSource.Failure.busy { checks.append("concurrent logical reads cannot cancel each other's TDLib offset") }
        gate.resume()
        _ = try await pending.value
        let result: [String: Any] = ["tests": checks.count, "controls": checks,
            "scope": "owned storage fixtures through actual catalog client, no live Telegram, game or phone",
            "gameplayQualified": false, "phone10PercentQualified": false, "fps120Qualified": false]
        let output = try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys, .prettyPrinted])
        FileHandle.standardOutput.write(output + Data("\n".utf8))
    }
}
#endif
