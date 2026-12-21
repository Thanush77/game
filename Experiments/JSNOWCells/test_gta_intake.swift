// Run with GTAIntake.swift as an independent executable on the Mac.
import Foundation
import CryptoKit

@main struct GTAIntakeChecks {
    static func main() async throws {
        var count = 0
        func check(_ ok: Bool, _ label: String) { precondition(ok, label); count += 1 }
        func rejects(_ label: String, _ body: () throws -> Void) {
            do { try body(); preconditionFailure(label) } catch { count += 1 }
        }
        func manifest(_ files: [[String: Any]]) throws -> Data {
            try JSONSerialization.data(withJSONObject: ["version": 1, "game": "GTA5", "chat": 123, "files": files])
        }
        let good: [String: Any] = ["index": 1, "path": "x64a.rpf", "size": 4,
            "parts": [["offset": 0, "size": 4, "message": 20]]]
        let m = try GTAStoredManifest.decode(manifest([good])); check(m.files.count == 1, "valid manifest")
        for path in ["../x64a.rpf", "/x64a.rpf", "a//b", "a/./b", "a\\b", "a:b", "a\nb"] {
            var v = good; v["path"] = path
            rejects("unsafe path \(path)") { _ = try GTAStoredManifest.decode(manifest([v])) }
        }
        var duplicate = good; duplicate["path"] = "X64A.RPF"; duplicate["index"] = 2
        rejects("case alias") { _ = try GTAStoredManifest.decode(manifest([good, duplicate])) }
        var gap = good; gap["parts"] = [["offset": 1, "size": 3, "message": 20]]
        rejects("part gap") { _ = try GTAStoredManifest.decode(manifest([gap])) }
        var short = good; short["size"] = 5
        rejects("incomplete") { _ = try GTAStoredManifest.decode(manifest([short])) }
        duplicate["path"] = "common.rpf"
        rejects("reused message") { _ = try GTAStoredManifest.decode(manifest([good, duplicate])) }
        check(try GTAIntakeValidation.integer("123") == 123, "TDLib decimal strings")
        rejects("boolean identity") { _ = try GTAIntakeValidation.integer(NSNumber(value: true)) }
        rejects("floating identity") { _ = try GTAIntakeValidation.integer(NSNumber(value: 12.5)) }
        let doc: [String: Any] = ["@type": "message", "id": 20, "chat_id": 123,
            "content": ["@type": "messageDocument", "document": ["document": ["id": 42, "size": 4]]]]
        let reply: [String: Any] = ["@type": "messages", "messages": [doc]]
        check(try GTAIntakeValidation.documents(reply, parts: m.files[0].parts, chat: 123).count == 1, "bound documents")
        rejects("wrong account") { _ = try GTAIntakeValidation.documents(reply, parts: m.files[0].parts, chat: 456) }
        rejects("missing message") { _ = try GTAIntakeValidation.documents(["@type": "messages", "messages": [NSNull()]], parts: m.files[0].parts, chat: 123) }
        var changed = doc; changed["content"] = ["@type": "messageDocument", "document": ["document": ["id": 42, "size": 5]]]
        rejects("changed size") { _ = try GTAIntakeValidation.documents(["@type": "messages", "messages": [changed]], parts: m.files[0].parts, chat: 123) }
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent("gta-intake-check-" + UUID().uuidString)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: folder) }
        let original = folder.appendingPathComponent("owned.bin"), output = folder.appendingPathComponent("copy.bin")
        let bytes = Data([1, 2, 3, 4]), hash = SHA256.hash(data: bytes).map { String(format: "%02x", $0) }.joined()
        try bytes.write(to: original)
        check(try GTAIntakeValidation.copyArchive(from: original, to: output, bytes: 4, expectedSHA256: hash) == hash, "byte exact copy")
        rejects("overwrite") { _ = try GTAIntakeValidation.copyArchive(from: original, to: output, bytes: 4, expectedSHA256: hash) }
        let bad = folder.appendingPathComponent("bad.bin")
        rejects("hash mismatch") { _ = try GTAIntakeValidation.copyArchive(from: original, to: bad, bytes: 4, expectedSHA256: String(repeating: "0", count: 64)) }
        check(!FileManager.default.fileExists(atPath: bad.path), "failed copy not published")
        rejects("short bound") { _ = try GTAIntakeValidation.copyArchive(from: original, to: bad, bytes: 3, expectedSHA256: hash) }
        check(try Data(contentsOf: original) == bytes, "original preserved")
        let split: [String: Any] = ["index": 3, "path": "world.rpf", "size": 10,
            "parts": [["offset": 0, "size": 4, "message": 30], ["offset": 4, "size": 6, "message": 31]]]
        let world = try GTAStoredManifest.decode(manifest([split]))
        let crossing = GTAReadRange(id: "cross", path: "world.rpf", offset: 2, length: 6)
        try GTAReadRange.validate([crossing], manifest: world)
        let slices = try crossing.slices(in: world.files[0])
        check(slices.count == 2 && slices[0].offset == 2 && slices[0].length == 2 && slices[0].part.message == 30
            && slices[1].offset == 0 && slices[1].length == 4 && slices[1].part.message == 31, "logical range crosses upload parts")
        let tail = GTAReadRange(id: "tail", path: "world.rpf", offset: 4, length: 6)
        check(try tail.slices(in: world.files[0]).count == 1, "exact part boundary")
        for r in [GTAReadRange(id: "../bad", path: "world.rpf", offset: 0, length: 1),
                  GTAReadRange(id: "bad", path: "missing", offset: 0, length: 1),
                  GTAReadRange(id: "bad", path: "world.rpf", offset: -1, length: 1),
                  GTAReadRange(id: "bad", path: "world.rpf", offset: 0, length: 0),
                  GTAReadRange(id: "bad", path: "world.rpf", offset: 10, length: 1),
                  GTAReadRange(id: "bad", path: "world.rpf", offset: Int64.max, length: Int64.max)] {
            rejects("unsafe range") { try GTAReadRange.validate([r], manifest: world) }
        }
        rejects("duplicate range output") { try GTAReadRange.validate([crossing, crossing], manifest: world) }
        rejects("empty ranges") { try GTAReadRange.validate([], manifest: world) }
        rejects("wrong sliced source") { _ = try crossing.slices(in: m.files[0]) }
        check(try GTAIntakeValidation.readRange(from: original, offset: 1, length: 2) == Data([2, 3]), "read requested bytes only")
        rejects("short sparse range") { _ = try GTAIntakeValidation.readRange(from: original, offset: 3, length: 2) }
        rejects("negative local offset") { _ = try GTAIntakeValidation.readRange(from: original, offset: -1, length: 1) }
        let link = folder.appendingPathComponent("symlink.bin")
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: original)
        rejects("symlink local range") { _ = try GTAIntakeValidation.readRange(from: link, offset: 0, length: 1) }
        let missing = folder.appendingPathComponent("old-temp-path")
        let moved = try await GTAIntakeValidation.readRangeFollowingMove(from: missing, offset: 1, length: 2) { original } repairMissing: { preconditionFailure("moved path should not reset cache") }
        check(moved == Data([2, 3]), "moved cache path refreshes and reads exact bytes")
        let repaired = try await GTAIntakeValidation.readRangeFollowingMove(from: missing, offset: 1, length: 2) { missing } repairMissing: { original }
        check(repaired == Data([2, 3]), "missing cache entry repairs and reads exact bytes")
        do {
            _ = try await GTAIntakeValidation.readRangeFollowingMove(from: missing, offset: 0, length: 1) { missing } repairMissing: { missing }
            preconditionFailure("same missing path must fail")
        } catch { count += 1 }
        var refreshed = false
        do {
            _ = try await GTAIntakeValidation.readRangeFollowingMove(from: link, offset: 0, length: 1) { refreshed = true; return original } repairMissing: { refreshed = true; return original }
            preconditionFailure("symlink must fail")
        } catch { check(!refreshed, "invalid source does not trigger retry") }
        let large: [String: Any] = ["index": 4, "path": "large.rpf", "size": 64 * 1_048_576,
            "parts": [["offset": 0, "size": 64 * 1_048_576, "message": 40]]]
        let largeManifest = try GTAStoredManifest.decode(manifest([large]))
        let overBudget = (0..<5).map { GTAReadRange(id: "r\($0)", path: "large.rpf", offset: Int64($0) * 8 * 1_048_576, length: 8 * 1_048_576) }
        rejects("total recovery budget") { try GTAReadRange.validate(overBudget, manifest: largeManifest) }
        rejects("per range budget") { try GTAReadRange.validate([GTAReadRange(id: "r", path: "large.rpf", offset: 0, length: 8 * 1_048_576 + 1)], manifest: largeManifest) }
        print("GTA intake: \(count) success/rejection checks passed")
    }
}
