import XCTest
@testable import RuntimeCore

private actor FetchCounter {
    var count = 0
    func increment() { count += 1 }
}
final class VerifiedDataPackageTests: XCTestCase {
    func store() throws -> VerifiedDataPackageStore {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent("HallowPackages-" + UUID().uuidString)
        addTeardownBlock { try? FileManager.default.removeItem(at: root) }
        return VerifiedDataPackageStore(root: root)
    }
    func package(_ version: String = "1", content: Data = Data(repeating: 7, count: 150_000)) throws -> (HallowDataManifest, [String: Data]) {
        try HallowDataManifest.make(packageID: "hallow.arena", version: version, files: ["level.json": content])
    }
    func testInstallDeduplicatesChunksAndReconstructsExactBytes() async throws {
        let store = try store(), data = Data(repeating: 7, count: 150_000)
        let (manifest, chunks) = try package(content: data)
        let receipt = try await store.install(manifest) { chunks[$0.sha256]! }
        XCTAssertEqual(receipt.resourceBytes, data.count)
        XCTAssertEqual(receipt.fetchedBytes, 84_464); XCTAssertEqual(receipt.reusedBytes, 65_536)
        let actual = try await store.resource("level.json", packageID: "hallow.arena")
        XCTAssertEqual(actual, data)
        let cached = try await store.install(manifest) { _ in XCTFail("Must reuse verified cache"); return Data() }
        XCTAssertEqual(cached.fetchedBytes, 0); XCTAssertEqual(cached.reusedBytes, 150_000)
    }
    func testFailureRetainsCheckpointWithoutActivatingPartialVersion() async throws {
        let store = try store(), (initial, initialChunks) = try package("1", content: Data([1]))
        _ = try await store.install(initial) { initialChunks[$0.sha256]! }
        let (next, chunks) = try package("2"), counter = FetchCounter()
        do {
            _ = try await store.install(next) { ref in
                await counter.increment()
                if await counter.count == 2 { throw URLError(.networkConnectionLost) }
                return chunks[ref.sha256]!
            }; XCTFail("Expected interruption")
        } catch {}
        let active = try await store.active("hallow.arena"); XCTAssertEqual(active.version, "1")
        let resumed = try await store.install(next) { chunks[$0.sha256]! }
        XCTAssertEqual(resumed.fetchedBytes, 18_928); XCTAssertEqual(resumed.reusedBytes, 131_072)
        let restored = try await store.resource("level.json", packageID: "hallow.arena")
        XCTAssertEqual(restored, Data(repeating: 7, count: 150_000))
    }
    func testForgedChunkCannotActivateAndCancellationDoesNotRemoveOldData() async throws {
        let store = try store(), (manifest, _) = try package()
        do { _ = try await store.install(manifest) { _ in Data([0]) }; XCTFail("Expected hash failure") }
        catch DataPackageError.corruptChunk {} catch { XCTFail("Unexpected \(error)") }
        let task = Task { try await store.install(manifest) { _ in try await Task.sleep(nanoseconds: 1_000_000_000); return Data() } }
        task.cancel()
        do { _ = try await task.value; XCTFail("Expected cancellation") } catch is CancellationError {} catch { XCTFail("Unexpected \(error)") }
        do { _ = try await store.active("hallow.arena"); XCTFail("Must not activate") } catch DataPackageError.noActiveVersion {}
    }
    func testCorruptCachedChunkAndInstalledResourceAreRepaired() async throws {
        let store = try store(), (manifest, chunks) = try package(), root = await store.root
        _ = try await store.install(manifest) { chunks[$0.sha256]! }
        try Data([0]).write(to: root.appendingPathComponent("chunks/" + manifest.resources[0].chunks[0].sha256))
        try Data([0]).write(to: root.appendingPathComponent("installed/hallow.arena/1/level.json"))
        let receipt = try await store.install(manifest) { chunks[$0.sha256]! }
        XCTAssertEqual(receipt.fetchedBytes, 65_536)
        let restored = try await store.resource("level.json", packageID: "hallow.arena")
        XCTAssertEqual(restored.count, 150_000)
    }
    func testRollbackVerifiesOldVersionAndConflictingVersionCannotReplaceIt() async throws {
        let store = try store(), (first, a) = try package("1", content: Data([1])), (second, b) = try package("2", content: Data([2]))
        _ = try await store.install(first) { a[$0.sha256]! }; _ = try await store.install(second) { b[$0.sha256]! }
        try await store.activate(packageID: "hallow.arena", version: "1")
        let active = try await store.active("hallow.arena"); XCTAssertEqual(active, first)
        let (conflict, c) = try package("1", content: Data([3]))
        do { _ = try await store.install(conflict) { c[$0.sha256]! }; XCTFail("Must reject conflict") }
        catch DataPackageError.versionConflict {}
        let data = try await store.resource("level.json", packageID: "hallow.arena"); XCTAssertEqual(data, Data([1]))
    }
    func testUntrustedManifestsRejectTraversalCodeAndImpossibleSizes() throws {
        for name in ["../evil.json", "/evil.json", "a//b.json", "a/./b.json", "run.exe", "script.js", "code.dylib", "a\\b.json"] {
            XCTAssertThrowsError(try HallowDataManifest.make(packageID: "arena", version: "1", files: [name: Data([1])]), name)
        }
        let (valid, _) = try package(content: Data([1]))
        var object = try JSONSerialization.jsonObject(with: JSONEncoder().encode(valid)) as! [String: Any]
        for engine in ["downloaded.native.code", ""] {
            object["engine"] = engine
            let bad = try JSONDecoder().decode(HallowDataManifest.self, from: JSONSerialization.data(withJSONObject: object))
            XCTAssertThrowsError(try bad.validate())
        }
    }
    func testEmptyResourcesAndFileDirectoryConflicts() async throws {
        let store = try store()
        let (manifest, _) = try HallowDataManifest.make(packageID: "arena", version: "1", files: ["empty.bin": Data()])
        _ = try await store.install(manifest) { _ in XCTFail("No chunks"); return Data() }
        let empty = try await store.resource("empty.bin", packageID: "arena"); XCTAssertTrue(empty.isEmpty)
        XCTAssertThrowsError(try HallowDataManifest.make(packageID: "arena", version: "1", files: ["a.json": Data(), "a.json/b.json": Data()]))
    }
}
