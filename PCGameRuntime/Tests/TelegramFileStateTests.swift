import XCTest
@testable import RuntimeCore

final class TelegramFileStateTests: XCTestCase {
    private func file(size: Any = 4, downloaded: Any = 4, complete: Any = true, path: String = "") -> [String: Any] {
        ["@type": "file", "id": 7, "size": size, "expected_size": size,
         "local": ["path": path, "downloaded_size": downloaded,
                   "is_downloading_active": false, "is_downloading_completed": complete,
                   "can_be_downloaded": true]]
    }
    private func fixture(_ test: (URL, URL) throws -> Void) throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let cache = root.appendingPathComponent("cache")
        try FileManager.default.createDirectory(at: cache, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let local = cache.appendingPathComponent("document.bin")
        try Data([1, 2, 3, 4]).write(to: local)
        try test(cache, local)
    }
    func testPartialDownloadDoesNotExposeLocalFile() throws {
        try fixture { cache, local in
            let state = try XCTUnwrap(TelegramFileState(json: file(downloaded: 2, complete: false, path: local.path)))
            XCTAssertEqual(state.progress, 0.5)
            XCTAssertNil(state.verifiedLocalURL(cacheRoot: cache))
        }
    }
    func testCompletedDownloadVerifiesRealFileAndLength() throws {
        try fixture { cache, local in
            let state = try XCTUnwrap(TelegramFileState(json: file(path: local.path)))
            XCTAssertEqual(state.verifiedLocalURL(cacheRoot: cache), local.resolvingSymlinksInPath())
            try Data([1]).write(to: local)
            XCTAssertNil(state.verifiedLocalURL(cacheRoot: cache))
            try FileManager.default.removeItem(at: local)
            XCTAssertNil(state.verifiedLocalURL(cacheRoot: cache))
        }
    }
    func testSymlinkAndSiblingDirectoryCannotEscapeCache() throws {
        try fixture { cache, local in
            let outside = cache.deletingLastPathComponent().appendingPathComponent("cache-escape")
            try FileManager.default.createDirectory(at: outside, withIntermediateDirectories: true)
            let external = outside.appendingPathComponent("document.bin")
            try Data([1, 2, 3, 4]).write(to: external)
            let link = cache.appendingPathComponent("link.bin")
            try FileManager.default.createSymbolicLink(at: link, withDestinationURL: external)
            for path in [link.path, external.path, cache.path + "/../cache-escape/document.bin"] {
                let state = try XCTUnwrap(TelegramFileState(json: file(path: path)))
                XCTAssertNil(state.verifiedLocalURL(cacheRoot: cache))
            }
            let directory = try XCTUnwrap(TelegramFileState(json: file(path: local.deletingLastPathComponent().path)))
            XCTAssertNil(directory.verifiedLocalURL(cacheRoot: cache))
        }
    }
    func testMalformedMetadataIsRejected() {
        for size in [true, -1, "9223372036854775808", 1.25] as [Any] {
            XCTAssertNil(TelegramFileState(json: file(size: size)))
        }
        for complete in [1, "true", NSNull()] as [Any] {
            XCTAssertNil(TelegramFileState(json: file(complete: complete)))
        }
        var invalid = file(); invalid["id"] = Int64(Int32.max) + 1
        XCTAssertNil(TelegramFileState(json: invalid))
        XCTAssertNil(TelegramFileState(json: file(path: "bad\0path")))
    }
    func testUnknownSizeAndOversizedProgress() throws {
        let unknown = try XCTUnwrap(TelegramFileState(json: file(size: 0, downloaded: 0, complete: false)))
        XCTAssertNil(unknown.progress)
        let over = try XCTUnwrap(TelegramFileState(json: file(downloaded: 8)))
        XCTAssertEqual(over.progress, 1)
        XCTAssertNil(over.verifiedLocalURL(cacheRoot: URL(fileURLWithPath: "/tmp")))
        let large = try XCTUnwrap(TelegramFileState(json: file(size: "5368709120", downloaded: "2684354560", complete: false)))
        XCTAssertEqual(large.progress, 0.5)
    }
}
