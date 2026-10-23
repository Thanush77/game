import XCTest
@testable import RuntimeCore

final class RuntimeCoreTests: XCTestCase {
    func testTouchStickReturnsToNeutralAndIgnoresJitter() {
        let center = XInputState.stick(x: 0.05, y: -0.05)
        XCTAssertEqual(center.0, 0); XCTAssertEqual(center.1, 0)
        let moved = XInputState.stick(x: 0, y: -1)
        XCTAssertEqual(moved.0, 0); XCTAssertEqual(moved.1, -32768)
        let released = XInputState.stick(x: 0, y: 0)
        XCTAssertEqual(released.0, 0); XCTAssertEqual(released.1, 0)
    }
    func testTouchStickClampsDiagonalsAndRejectsInvalidCoordinates() {
        let diagonal = XInputState.stick(x: 1, y: 1)
        XCTAssertEqual(diagonal.0, diagonal.1)
        XCTAssertEqual(diagonal.0, 23169, accuracy: 1)
        let right = XInputState.stick(x: 1, y: 0)
        XCTAssertEqual(right.0, 32767); XCTAssertEqual(right.1, 0)
        let invalid = XInputState.stick(x: .nan, y: 1)
        XCTAssertEqual(invalid.0, 0); XCTAssertEqual(invalid.1, 0)
    }
    var fixture: Data {
        get throws {
            let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            return try Data(contentsOf: root.appendingPathComponent("Fixtures/hello-x64.exe"))
        }
    }
    func temp() throws -> URL {
        let path = FileManager.default.temporaryDirectory.appendingPathComponent("PCGameRuntimeTests-\(UUID())")
        try FileManager.default.createDirectory(at: path, withIntermediateDirectories: true)
        addTeardownBlock { try? FileManager.default.removeItem(at: path) }
        return path
    }
    func put32(_ value: UInt32, at offset: Int, into data: inout Data) {
        for i in 0..<4 { data[offset + i] = UInt8(truncatingIfNeeded: value >> (i * 8)) }
    }
    func installation(in root: URL) throws -> URL {
        let source = root.appendingPathComponent("Source")
        try FileManager.default.createDirectory(at: source.appendingPathComponent("update"), withIntermediateDirectories: true)
        try FileManager.default.createDirectory(at: source.appendingPathComponent("x64"), withIntermediateDirectories: true)
        try fixture.write(to: source.appendingPathComponent("GTA5.exe"))
        try Data("Synthetic test marker, not a GTA asset".utf8).write(to: source.appendingPathComponent("common.rpf"))
        return source
    }

    func testPEHeadersSectionsAndImports() throws {
        let report = try PEInspector.inspect(data: fixture)
        XCTAssertEqual(report.architecture, "x86-64"); XCTAssertEqual(report.format, "PE32+")
        XCTAssertEqual(report.imageBase, 0x140000000); XCTAssertEqual(report.imageSize, 0x4000)
        XCTAssertEqual(report.subsystem, 3); XCTAssertEqual(report.entryPointRVA, 0x1000)
        XCTAssertEqual(report.sections.map(\.name), [".text", ".data", ".idata"])
        XCTAssertEqual(report.imports.map(\.symbol), ["GetStdHandle", "WriteFile", "ExitProcess"])
        XCTAssertEqual(report.imports.map(\.iatRVA), [0x3060, 0x3068, 0x3070])
        XCTAssertEqual(report.libraries, ["KERNEL32.dll"])
    }
    func testEveryTruncatedPrefixFailsWithoutTrap() throws {
        let data = try fixture
        for count in 0..<data.count { XCTAssertThrowsError(try PEInspector.inspect(data: Data(data.prefix(count))), "prefix \(count)") }
    }
    func testOutOfRangePEHeaderRejected() throws {
        var data = try fixture; put32(.max, at: 0x3c, into: &data)
        XCTAssertThrowsError(try PEInspector.inspect(data: data))
    }
    func testOverlappingSectionsRejected() throws {
        var data = try fixture; put32(0x1000, at: 0x188 + 40 + 12, into: &data)
        XCTAssertThrowsError(try PEInspector.inspect(data: data))
    }
    func testUnbackedImportRVARejected() throws {
        var data = try fixture; put32(0x3200, at: 0x800 + 12, into: &data)
        XCTAssertThrowsError(try PEInspector.inspect(data: data))
    }
    func testUnterminatedImportDescriptorRejected() throws {
        var data = try fixture; put32(20, at: 0x98 + 116 + 8, into: &data)
        XCTAssertThrowsError(try PEInspector.inspect(data: data))
    }
    func testOrdinalImportAndOriginalThunkFallback() throws {
        var data = try fixture
        put32(0, at: 0x800, into: &data)
        data[0x860] = 17; for i in 1..<7 { data[0x860 + i] = 0 }; data[0x867] = 0x80
        let report = try PEInspector.inspect(data: data)
        XCTAssertEqual(report.imports.first?.ordinal, 17)
        XCTAssertEqual(report.imports.first?.symbol, "#17")
    }
    func testPE32Imports() throws {
        var data = try fixture
        data[0x84] = 0x4c; data[0x85] = 0x01
        data[0x98] = 0x0b; data[0x99] = 0x01
        put32(0x400000, at: 0x98 + 28, into: &data)
        for i in (0x98 + 92)..<(0x98 + 240) { data[i] = 0 }
        put32(16, at: 0x98 + 92, into: &data)
        put32(0x3000, at: 0x98 + 96 + 8, into: &data); put32(40, at: 0x98 + 100 + 8, into: &data)
        for base in [0x840, 0x860] {
            for i in 0..<32 { data[base + i] = 0 }
            for (i, rva) in [UInt32(0x30b0), 0x30d0, 0x30f0].enumerated() { put32(rva, at: base + i * 4, into: &data) }
        }
        let report = try PEInspector.inspect(data: data)
        XCTAssertEqual(report.architecture, "x86"); XCTAssertEqual(report.format, "PE32")
        XCTAssertEqual(report.imports.count, 3); XCTAssertEqual(report.imports.last?.iatRVA, 0x3068)
        XCTAssertThrowsError(try PEImageLoader.load(data: data))
    }
    func testDelayImportsAndVARejection() throws {
        var data = try fixture
        put32(0, at: 0x98 + 120, into: &data); put32(0, at: 0x98 + 124, into: &data)
        put32(0x3100, at: 0x98 + 112 + 13 * 8, into: &data)
        put32(64, at: 0x98 + 116 + 13 * 8, into: &data)
        for (i, value) in [UInt32(1), 0x3090, 0, 0x3060, 0x3040, 0, 0, 0].enumerated() { put32(value, at: 0x900 + i * 4, into: &data) }
        XCTAssertTrue(try PEInspector.inspect(data: data).imports.allSatisfy(\.delayed))
        put32(0, at: 0x900, into: &data)
        XCTAssertThrowsError(try PEInspector.inspect(data: data))
    }
    func testGuestImageMapsFileBytesAndZeroFills() throws {
        let source = try fixture
        let mapped = try PEImageLoader.load(data: source)
        XCTAssertEqual(mapped.bytes.count, 0x4000)
        XCTAssertEqual(mapped.bytes[0x1000..<0x1200], source[0x400..<0x600])
        XCTAssertTrue(mapped.bytes[0x1200..<0x2000].allSatisfy { $0 == 0 })
        XCTAssertThrowsError(try PEImageLoader.load(data: source, maxBytes: 4096))
    }
    func testLoaderRejectsTLSAndNonExecutableEntry() throws {
        var data = try fixture; put32(0x2000, at: 0x98 + 112 + 9 * 8, into: &data)
        XCTAssertThrowsError(try PEImageLoader.load(data: data))
        data = try fixture; put32(0x2000, at: 0x98 + 16, into: &data)
        XCTAssertThrowsError(try PEImageLoader.load(data: data))
    }
    func testHostileHeaderMutationsDoNotTrap() throws {
        let original = try fixture
        // Deterministic corpus: mutate every header DWORD, exercising arithmetic and bounds.
        for offset in stride(from: 0, to: 0x200, by: 4) {
            var data = original; put32(.max, at: offset, into: &data)
            _ = try? PEInspector.inspect(data: data)
        }
    }
    func testWindowsPathIsolationAndCaseLookup() throws {
        let root = try temp(), game = root.appendingPathComponent("Game"), drive = root.appendingPathComponent("drive_c")
        try FileManager.default.createDirectory(at: game, withIntermediateDirectories: true)
        try FileManager.default.createDirectory(at: drive.appendingPathComponent("Users"), withIntermediateDirectories: true)
        try Data().write(to: game.appendingPathComponent("GTA5.exe"))
        let mapper = WindowsPathMapper(driveC: drive, gameRoot: game)
        XCTAssertEqual(try mapper.resolve("c:\\gta5\\gta5.EXE").lastPathComponent, "GTA5.exe")
        XCTAssertEqual(try mapper.resolve("C:/users/Player").path, drive.appendingPathComponent("Users/Player").path)
        for bad in ["C:/../outside", "C:/Users/../../outside", "D:/foo", "//server/share", "C:/foo:bar", "C:/NUL.txt", "C:/Users./x"] {
            XCTAssertThrowsError(try mapper.resolve(bad), bad)
        }
        XCTAssertThrowsError(try mapper.resolve("C:/GTA5/file", forWrite: true))
        try FileManager.default.createSymbolicLink(at: drive.appendingPathComponent("escape"), withDestinationURL: root)
        XCTAssertThrowsError(try mapper.resolve("C:/escape/outside"))
    }
    func testCopyImportPersistsAndPreservesSource() async throws {
        let root = try temp(), source = try installation(in: root)
        let store = ContainerStore(root: root.appendingPathComponent("Containers"))
        let original = try Data(contentsOf: source.appendingPathComponent("GTA5.exe"))
        let result = try await GameImporter().importGame(from: source, into: store, mode: .copy)
        XCTAssertEqual(result.mode, .copy); XCTAssertNil(result.bookmark)
        XCTAssertEqual(try store.load()?.id, result.id)
        XCTAssertEqual(try Data(contentsOf: source.appendingPathComponent("GTA5.exe")), original)
        XCTAssertEqual(try Data(contentsOf: store.gameRoot.appendingPathComponent("drive_c/GTA5/GTA5.exe")), original)
        XCTAssertTrue(FileManager.default.fileExists(atPath: store.gameRoot.appendingPathComponent("saves").path))
        let staging = try FileManager.default.contentsOfDirectory(atPath: store.root.path).filter { $0.hasPrefix(".import-") }
        XCTAssertTrue(staging.isEmpty)
        do { _ = try await GameImporter().importGame(from: source, into: store, mode: .copy); XCTFail("Must not overwrite") }
        catch { XCTAssertEqual((error as? RuntimeFailure)?.code, "ALREADY_IMPORTED") }
        XCTAssertFalse(RuntimeCoordinator.blockers(for: result).isEmpty)
        XCTAssertThrowsError(try RuntimeCoordinator.launch(result))
    }
    func testImportRejectsSymlinkWithoutCommittedContainer() async throws {
        let root = try temp(), source = try installation(in: root)
        try FileManager.default.createSymbolicLink(at: source.appendingPathComponent("outside"), withDestinationURL: root)
        let store = ContainerStore(root: root.appendingPathComponent("Containers"))
        do { _ = try await GameImporter().importGame(from: source, into: store, mode: .copy); XCTFail("Must reject symlink") }
        catch { XCTAssertEqual((error as? RuntimeFailure)?.code, "UNSAFE_ENTRY") }
        XCTAssertNil(try store.load())
    }
    func testCancelledImportRollsBack() async throws {
        let root = try temp(), source = try installation(in: root)
        let store = ContainerStore(root: root.appendingPathComponent("Containers"))
        let task = Task {
            try Task.checkCancellation()
            return try await GameImporter().importGame(from: source, into: store, mode: .copy)
        }
        task.cancel()
        do { _ = try await task.value; XCTFail("Must cancel") } catch is CancellationError {} catch { XCTFail("\(error)") }
        XCTAssertNil(try store.load())
    }
    func testCancellationDuringTransferRemovesStaging() async throws {
        let root = try temp(), source = try installation(in: root)
        let store = ContainerStore(root: root.appendingPathComponent("Containers"))
        let task = Task {
            try await GameImporter().importGame(from: source, into: store, mode: .copy) { value in
                if value.completedBytes > 0 { withUnsafeCurrentTask { $0?.cancel() } }
            }
        }
        do { _ = try await task.value; XCTFail("Must cancel") } catch is CancellationError {} catch { XCTFail("\(error)") }
        XCTAssertNil(try store.load())
        XCTAssertTrue(try FileManager.default.contentsOfDirectory(atPath: store.root.path).isEmpty)
        XCTAssertEqual(try Data(contentsOf: source.appendingPathComponent("GTA5.exe")), try fixture)
    }
    func testDescriptorReaderRejectsSymlinkInParentAndLeaf() throws {
        let root = try temp(), source = try installation(in: root)
        try FileManager.default.createSymbolicLink(at: source.appendingPathComponent("escape"), withDestinationURL: root)
        try FileManager.default.createSymbolicLink(at: source.appendingPathComponent("alias.exe"), withDestinationURL: source.appendingPathComponent("GTA5.exe"))
        XCTAssertThrowsError(try ScopedFileReader.openFile(relative: "escape/Source/GTA5.exe", root: source))
        XCTAssertThrowsError(try ScopedFileReader.openFile(relative: "alias.exe", root: source))
        XCTAssertThrowsError(try ScopedFileReader.openFile(relative: "../Source/GTA5.exe", root: source))
        let handle = try ScopedFileReader.openFile(relative: "GTA5.exe", root: source)
        defer { try? handle.close() }
        XCTAssertEqual(try handle.readToEnd(), try fixture)
    }
    func testFileCannotSubstituteForRequiredGameDirectory() throws {
        let root = try temp(), source = try installation(in: root)
        try FileManager.default.removeItem(at: source.appendingPathComponent("x64"))
        try Data().write(to: source.appendingPathComponent("x64"))
        let report = try GTA5Inspector.inspect(folder: source)
        XCTAssertEqual(report.missingFiles, ["x64"])
        XCTAssertFalse(report.structurallyValid)
    }
    func testInvalidInstallationFailsBeforeCreatingContainer() async throws {
        let root = try temp(), source = root.appendingPathComponent("source")
        try FileManager.default.createDirectory(at: source, withIntermediateDirectories: true)
        try fixture.write(to: source.appendingPathComponent("GTA5.exe"))
        let store = ContainerStore(root: root.appendingPathComponent("Containers"))
        do { _ = try await GameImporter().importGame(from: source, into: store, mode: .copy); XCTFail("Must reject incomplete install") }
        catch { XCTAssertEqual((error as? RuntimeFailure)?.code, "INCOMPLETE_INSTALL") }
        XCTAssertFalse(FileManager.default.fileExists(atPath: store.gameRoot.path))
    }
    func testDiagnosticsAllowlistExcludesBookmarkAndPaths() throws {
        let inspection = GameInspection(executable: "GTA5.exe", pe: try PEInspector.inspect(data: fixture), recognizedFiles: [], missingFiles: [], graphicsEvidence: [], warnings: [])
        let secret = "sensitive-bookmark-/Users/private"
        let container = GameContainer(schemaVersion: 1, id: UUID(), importedAt: Date(), mode: .reference,
            bookmark: Data(secret.utf8), inspection: inspection, settings: GTA5Settings())
        let report = DiagnosticReport(device: "test", metalDevice: "test", status: .imported, container: container,
            stage: "test", error: nil, metalTest: nil, controller: "none", events: [])
        let text = String(decoding: try JSONReport.data(report), as: UTF8.self)
        XCTAssertFalse(text.contains(secret)); XCTAssertFalse(text.contains("bookmark")); XCTAssertFalse(text.contains("/Users/"))
        XCTAssertFalse(text.contains(Data(secret.utf8).base64EncodedString()))
    }
    func testControllerAxisConversionClampsAndHandlesNonfinite() {
        XCTAssertEqual(XInputState.axis(-1), -32768); XCTAssertEqual(XInputState.axis(1), 32767)
        XCTAssertEqual(XInputState.axis(2), 32767); XCTAssertEqual(XInputState.axis(.nan), 0)
        XCTAssertEqual(XInputState.trigger(-2), 0); XCTAssertEqual(XInputState.trigger(2), 255)
        XCTAssertEqual(XInputState.trigger(.infinity), 0)
    }
}
