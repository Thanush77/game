import XCTest
import CryptoKit
@testable import RuntimeCore

final class USBGameTransferTests: XCTestCase {
    private final class MemorySamples: @unchecked Sendable {
        private let lock = NSLock()
        private var maximum: UInt64 = 0
        func sample() {
            guard let value = HostMetrics.sample().physicalFootprintBytes else { return }
            lock.lock(); maximum = max(maximum, value); lock.unlock()
        }
        var peak: UInt64 { lock.lock(); defer { lock.unlock() }; return maximum }
    }

    func testLargeFileVerificationKeepsMemoryBounded() async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let file = root.appendingPathComponent("large.rpf")
        XCTAssertTrue(FileManager.default.createFile(atPath: file.path, contents: nil))
        let writer = try FileHandle(forWritingTo: file)
        let chunk = Data(repeating: 0x5A, count: 1024 * 1024)
        var hash = SHA256()
        for _ in 0..<256 { try writer.write(contentsOf: chunk); hash.update(data: chunk) }
        try writer.close()
        let bytes = 256 * 1024 * 1024
        let entry: [String: Any] = ["path": "large.rpf", "bytes": bytes,
            "sha256": hash.finalize().map { String(format: "%02x", $0) }.joined()]
        let manifest = root.appendingPathComponent("manifest.json")
        try write([entry], to: manifest, total: bytes)
        let baseline = try XCTUnwrap(HostMetrics.sample().physicalFootprintBytes)
        let samples = MemorySamples()
        try await USBGameTransfer().verify(root: root, manifestURL: manifest) { _ in samples.sample() }
        XCTAssertLessThan(samples.peak, baseline + 64 * 1024 * 1024,
                          "Verification retained file buffers instead of releasing each chunk")
    }
    private func withFixture(_ test: (URL, URL, [[String: Any]]) async throws -> Void) async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let data = Data("original guest file".utf8)
        try data.write(to: root.appendingPathComponent("game.exe"))
        let entry: [String: Any] = ["path": "game.exe", "bytes": data.count,
            "sha256": SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()]
        let manifest = root.appendingPathComponent("manifest.json")
        try await test(root, manifest, [entry])
    }

    private func write(_ entries: [[String: Any]], to url: URL, total: Int = 19) throws {
        try JSONSerialization.data(withJSONObject: ["schemaVersion": 1, "totalBytes": total, "files": entries]).write(to: url)
    }

    private func rejects(_ root: URL, _ manifest: URL) async {
        do {
            try await USBGameTransfer().verify(root: root, manifestURL: manifest)
            XCTFail("Invalid transfer was accepted")
        } catch { /* A failed integrity check must prevent import. */ }
    }

    func testCompleteTransferAndSameSizeCorruption() async throws {
        try await withFixture { root, manifest, entries in
            let size = entries[0]["bytes"] as! Int
            try write(entries, to: manifest, total: size)
            try await USBGameTransfer().verify(root: root, manifestURL: manifest)
            try Data(repeating: 65, count: size).write(to: root.appendingPathComponent("game.exe"))
            await rejects(root, manifest)
        }
    }

    func testMissingFileAndWrongTotal() async throws {
        try await withFixture { root, manifest, entries in
            try write(entries, to: manifest, total: 1)
            await rejects(root, manifest)
            try write(entries, to: manifest, total: entries[0]["bytes"] as! Int)
            try FileManager.default.removeItem(at: root.appendingPathComponent("game.exe"))
            await rejects(root, manifest)
        }
    }

    func testUnsafePathsAndDuplicateEntries() async throws {
        try await withFixture { root, manifest, entries in
            for path in ["../game.exe", "/game.exe", "a//b", "a\\b", "C:game.exe"] {
                var entry = entries[0]; entry["path"] = path
                try write([entry], to: manifest, total: entry["bytes"] as! Int)
                await rejects(root, manifest)
            }
            try write(entries + entries, to: manifest, total: 2 * (entries[0]["bytes"] as! Int))
            await rejects(root, manifest)
        }
    }

    func testSymlinkIsNotHashed() async throws {
        try await withFixture { root, manifest, entries in
            let file = root.appendingPathComponent("game.exe")
            try FileManager.default.moveItem(at: file, to: root.appendingPathComponent("real.exe"))
            try FileManager.default.createSymbolicLink(atPath: file.path, withDestinationPath: "real.exe")
            try write(entries, to: manifest, total: entries[0]["bytes"] as! Int)
            await rejects(root, manifest)
        }
    }
}
