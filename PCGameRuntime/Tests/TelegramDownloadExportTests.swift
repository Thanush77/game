import Foundation
import XCTest
@testable import RuntimeCore

final class TelegramDownloadExportTests: XCTestCase {
    func testRemoteFilenameCannotChooseDestinationOrOverwriteAnotherDownload() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        let source = root.appendingPathComponent("complete.bin")
        let data = Data([1, 2, 3, 4])
        try data.write(to: source)
        let downloads = root.appendingPathComponent("Downloads")
        let first = try TelegramDownloadExport.save(source: source, name: "../folder\\file.bin", downloadsRoot: downloads)
        let second = try TelegramDownloadExport.save(source: source, name: "../folder\\file.bin", downloadsRoot: downloads)
        XCTAssertTrue(first.path.hasPrefix(downloads.path + "/"))
        XCTAssertFalse(first.lastPathComponent.contains("/"))
        XCTAssertNotEqual(first, second)
        XCTAssertEqual(try Data(contentsOf: first), data)
        XCTAssertEqual(try Data(contentsOf: second), data)
        XCTAssertEqual(try Data(contentsOf: source), data)
    }

    func testInvalidSourceAndFilenameLeaveNoPartialExport() throws {
        for invalid in ["", ".", "..", "  ", String(repeating: "é", count: 130)] {
            XCTAssertThrowsError(try TelegramDownloadExport.safeName(invalid))
        }
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        XCTAssertThrowsError(try TelegramDownloadExport.save(source: root, name: "folder", downloadsRoot: root.appendingPathComponent("Downloads")))
        XCTAssertFalse(FileManager.default.fileExists(atPath: root.appendingPathComponent("Downloads").path))
        XCTAssertEqual(try TelegramDownloadExport.safeName("save\0game.dat"), "save_game.dat")
    }
}
