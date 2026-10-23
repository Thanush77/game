import XCTest
@testable import RuntimeCore

final class PEWindowsLauncherTests: XCTestCase {
    private struct Import {
        let library: String
        let symbol: String
        let ordinal: UInt16?
        init(_ library: String, _ symbol: String, ordinal: UInt16? = nil) {
            self.library = library; self.symbol = symbol; self.ordinal = ordinal
        }
    }

    private let optional = 0x98
    private let sectionTable = 0x188

    private func put(_ value: UInt64, at offset: Int, bytes: Int, into data: inout Data) {
        for index in 0..<bytes { data[offset + index] = UInt8(truncatingIfNeeded: value >> (index * 8)) }
    }

    private func word(_ data: Data, at offset: Int) -> UInt64 {
        (0..<8).reduce(0) { $0 | UInt64(data[offset + $1]) << ($1 * 8) }
    }

    // A small complete PE32+ file. Every import has an independent descriptor,
    // terminated INT/IAT, and a separately file-backed name. It contains one
    // actual DIR64 relocation and a RET entry instruction; no DLL or host code
    // is needed to test the executable preparation contract.
    private func fixture(_ imports: [Import] = []) -> Data {
        precondition(imports.count <= 23)
        var data = Data(count: 0x2800)
        put(0x5a4d, at: 0, bytes: 2, into: &data)
        put(0x80, at: 0x3c, bytes: 4, into: &data)
        put(0x4550, at: 0x80, bytes: 4, into: &data)
        put(0x8664, at: 0x84, bytes: 2, into: &data)
        put(3, at: 0x86, bytes: 2, into: &data)
        put(240, at: 0x94, bytes: 2, into: &data)
        put(0x22, at: 0x96, bytes: 2, into: &data)
        put(0x20b, at: optional, bytes: 2, into: &data)
        put(0x1000, at: optional + 16, bytes: 4, into: &data)
        put(0x140000000, at: optional + 24, bytes: 8, into: &data)
        put(0x1000, at: optional + 32, bytes: 4, into: &data)
        put(0x200, at: optional + 36, bytes: 4, into: &data)
        put(0x6000, at: optional + 56, bytes: 4, into: &data)
        put(0x400, at: optional + 60, bytes: 4, into: &data)
        put(3, at: optional + 68, bytes: 2, into: &data)
        put(16, at: optional + 108, bytes: 4, into: &data)
        func section(_ index: Int, _ name: String, _ rva: UInt64, _ raw: UInt64,
                     _ size: UInt64, _ characteristics: UInt64) {
            let offset = sectionTable + index * 40
            let encoded = Array(name.utf8)
            for i in encoded.indices { data[offset + i] = encoded[i] }
            put(size, at: offset + 8, bytes: 4, into: &data)
            put(rva, at: offset + 12, bytes: 4, into: &data)
            put(size, at: offset + 16, bytes: 4, into: &data)
            put(raw, at: offset + 20, bytes: 4, into: &data)
            put(characteristics, at: offset + 36, bytes: 4, into: &data)
        }
        section(0, ".text", 0x1000, 0x400, 0x200, 0x60000020)
        section(1, ".idata", 0x2000, 0x600, 0x2000, 0xc0000040)
        section(2, ".reloc", 0x5000, 0x2600, 0x200, 0x42000040)
        data[0x400] = 0xc3
        put(0x140001000, at: 0x480, bytes: 8, into: &data)
        put(0x5000, at: optional + 112 + 5 * 8, bytes: 4, into: &data)
        put(12, at: optional + 116 + 5 * 8, bytes: 4, into: &data)
        put(0x1000, at: 0x2600, bytes: 4, into: &data)
        put(12, at: 0x2604, bytes: 4, into: &data)
        put(0xa080, at: 0x2608, bytes: 2, into: &data)
        func rva(_ raw: Int) -> UInt64 { UInt64(0x2000 + raw - 0x600) }
        var nextName = 0x1100
        func string(_ value: String) -> Int {
            let offset = nextName
            let encoded = Array((value + "\0").utf8)
            data.replaceSubrange(offset..<offset + encoded.count, with: encoded)
            nextName += encoded.count
            return offset
        }
        if !imports.isEmpty {
            put(0x2000, at: optional + 112 + 8, bytes: 4, into: &data)
            put(UInt64((imports.count + 1) * 20), at: optional + 116 + 8, bytes: 4, into: &data)
        }
        for (index, item) in imports.enumerated() {
            let descriptor = 0x600 + index * 20
            let lookup = 0x800 + index * 16, iat = 0xc00 + index * 16
            let library = string(item.library)
            let value: UInt64
            if let ordinal = item.ordinal { value = 0x8000000000000000 | UInt64(ordinal) }
            else {
                let hint = nextName; nextName += 2
                _ = string(item.symbol)
                value = rva(hint)
            }
            put(rva(lookup), at: descriptor, bytes: 4, into: &data)
            put(rva(library), at: descriptor + 12, bytes: 4, into: &data)
            put(rva(iat), at: descriptor + 16, bytes: 4, into: &data)
            put(value, at: lookup, bytes: 8, into: &data)
            put(value, at: iat, bytes: 8, into: &data)
        }
        return data
    }

    func testEveryAuditedImportHasTheExactCFunctionID() throws {
        let catalog: [(String, String)] = [
            ("kernel32.dll", "GetTickCount64"), ("kernel32.dll", "QueryPerformanceCounter"),
            ("kernel32.dll", "QueryPerformanceFrequency"), ("kernel32.dll", "GetModuleHandleW"),
            ("kernel32.dll", "GetStdHandle"), ("kernel32.dll", "WriteFile"),
            ("kernel32.dll", "ExitProcess"), ("kernel32.dll", "Sleep"),
            ("user32.dll", "RegisterClassExW"), ("user32.dll", "CreateWindowExW"),
            ("user32.dll", "ShowWindow"), ("user32.dll", "UpdateWindow"),
            ("user32.dll", "GetClientRect"), ("user32.dll", "PeekMessageW"),
            ("user32.dll", "TranslateMessage"), ("user32.dll", "DispatchMessageW"),
            ("user32.dll", "DefWindowProcW"), ("user32.dll", "PostQuitMessage"),
            ("user32.dll", "GetDC"), ("user32.dll", "ReleaseDC"),
            ("gdi32.dll", "SetDIBitsToDevice"), ("kernel32.dll", "GetLastError"),
            ("kernel32.dll", "SetLastError")
        ]
        let source = fixture(catalog.map { Import($0.0.uppercased(), $0.1) })
        let prepared = try PEWindowsLauncher.prepare(data: source)
        XCTAssertEqual(prepared.bindings.map(\.function.rawValue), (1...23).map { UInt32($0) })
        XCTAssertEqual(prepared.bindings.map(\.iatRVA), (0..<23).map { UInt32(0x2600 + $0 * 16) })
        XCTAssertEqual(prepared.bindings.map(\.symbol), catalog.map { $0.1 })
        XCTAssertEqual(WindowsAPIFunction.allCases.count, 38)
        XCTAssertNil(prepared.image.tls)
        XCTAssertFalse(prepared.image.isDLL)
        XCTAssertEqual(prepared.image.report.sections[0].characteristics, 0x60000020)
        // C, not Swift, installs gate addresses into its private guest copy.
        XCTAssertEqual(word(prepared.image.bytes, at: 0x2600), word(source, at: 0xc00))
    }

    func testThreadAndEventImportsHaveExactDistinctKernelBindings() throws {
        let symbols = ["CreateThread", "GetCurrentThreadId", "ExitThread", "ResumeThread",
                       "SuspendThread", "WaitForSingleObject", "GetExitCodeThread", "CloseHandle",
                       "CreateEventW", "SetEvent", "ResetEvent", "TlsAlloc", "TlsFree",
                       "TlsGetValue", "TlsSetValue"]
        let source = fixture(symbols.map { Import("KERNEL32.dll", $0) })
        let prepared = try PEWindowsLauncher.prepare(data: source)
        XCTAssertEqual(prepared.bindings.map(\.function.rawValue), (24...38).map { UInt32($0) })
        XCTAssertEqual(prepared.bindings.map(\.symbol), symbols)
        let wrongDLL = try PEWindowsLauncher.preflight(data: fixture([Import("user32.dll", "CreateThread")]))
        XCTAssertEqual(wrongDLL.unsupportedImports.count, 1)
    }

    func testNoImportExecutableAndActualRelocationsPreserveTheSource() throws {
        let source = fixture(), original = source
        for base: UInt64 in [0x130000000, 0x140000000, 0x150000000] {
            let prepared = try PEWindowsLauncher.prepare(data: source, loadBase: base)
            XCTAssertTrue(prepared.bindings.isEmpty)
            XCTAssertEqual(prepared.image.loadBase, base)
            XCTAssertEqual(word(prepared.image.bytes, at: 0x1080), base + 0x1000)
            XCTAssertEqual(prepared.image.relocatedFields, base == 0x140000000 ? 0 : 1)
            XCTAssertEqual(prepared.image.bytes[0x1000], 0xc3)
        }
        XCTAssertEqual(source, original)
        XCTAssertEqual(word(source, at: 0x480), 0x140001000)
    }

    func testUnknownImportsAreCompleteOrderedAndExactBeforePreparation() throws {
        let source = fixture([
            Import("kernel32.dll", "GetTickCount64"),
            Import("KERNEL32.DLL", "CreateWindowExW"),
            Import("user32.dll", "WriteFile"),
            Import("user32.dll", "#77", ordinal: 77),
            Import("d3d11.dll", "D3D11CreateDevice")
        ])
        let report = try PEWindowsLauncher.preflight(data: source)
        XCTAssertEqual(report.bindings.map(\.function), [.getTickCount64])
        XCTAssertEqual(report.unsupportedImports.map(\.library), ["KERNEL32.DLL", "user32.dll", "user32.dll", "d3d11.dll"])
        XCTAssertEqual(report.unsupportedImports.map(\.symbol), ["CreateWindowExW", "WriteFile", "#77", "D3D11CreateDevice"])
        XCTAssertEqual(report.unsupportedImports[2].ordinal, 77)
        XCTAssertEqual(report.unsupportedImports.map(\.iatRVA), [0x2610, 0x2620, 0x2630, 0x2640])
        XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: source)) { error in
            XCTAssertEqual(error as? WindowsExecutablePreparationError, .unsupportedImports(report.unsupportedImports))
            XCTAssertTrue(error.localizedDescription.contains("d3d11.dll!D3D11CreateDevice"))
            XCTAssertTrue(error.localizedDescription.contains("user32.dll!#77"))
        }
        let decoded = try JSONDecoder().decode(WindowsExecutablePreflight.self, from: JSONReport.data(report))
        XCTAssertEqual(decoded.unsupportedImports, report.unsupportedImports)
    }

    func testSymbolsAreExactAndOnlyAuditedDLLNamesAreAccepted() throws {
        for (library, symbol) in [("kernel32.dll", "getTickCount64"), ("kernelbase.dll", "GetTickCount64"),
                                  ("kernel32", "GetTickCount64"), ("C:\\kernel32.dll", "GetTickCount64"),
                                  ("../kernel32.dll", "GetTickCount64"), ("api-ms-win-core-sysinfo-l1-2-1.dll", "GetTickCount64")] {
            let source = fixture([Import(library, symbol)])
            let report = try PEWindowsLauncher.preflight(data: source)
            XCTAssertEqual(report.unsupportedImports.count, 1)
            XCTAssertEqual(report.unsupportedImports[0].library, library)
            XCTAssertEqual(report.unsupportedImports[0].symbol, symbol)
            XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: source))
        }
    }

    func testEmptyTLSCanBePreparedButMalformedTLSAndDelayDirectoriesAreRejected() throws {
        var tls = fixture()
        put(0x2000, at: optional + 112 + 9 * 8, bytes: 4, into: &tls)
        put(40, at: optional + 116 + 9 * 8, bytes: 4, into: &tls)
        let prepared = try PEWindowsLauncher.prepare(data: tls)
        XCTAssertNotNil(prepared.image.tls)
        XCTAssertEqual(prepared.image.tls?.totalBytes, 0)
        XCTAssertEqual(prepared.image.tls?.callbackRVAs, [])
        put(0, at: optional + 112 + 9 * 8, bytes: 4, into: &tls)
        XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: tls))
        for (index, rva, size, feature) in [(13, UInt64(0x2000), UInt64(32), WindowsExecutableFeature.delayImports)] {
            var source = fixture()
            put(rva, at: optional + 112 + index * 8, bytes: 4, into: &source)
            put(size, at: optional + 116 + index * 8, bytes: 4, into: &source)
            let report = try PEWindowsLauncher.preflight(data: source)
            XCTAssertTrue(report.report.imports.isEmpty)
            XCTAssertEqual(report.unsupportedFeatures, [feature])
            XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: source)) { error in
                XCTAssertEqual(error as? WindowsExecutablePreparationError, .unsupportedFeatures([feature]))
            }
        }
    }

    func testDelayImportedKnownAPIStillCannotExecute() throws {
        var source = fixture([Import("kernel32.dll", "GetTickCount64")])
        let library = UInt64(source[0x60c]) | UInt64(source[0x60d]) << 8
        put(0, at: optional + 112 + 8, bytes: 8, into: &source)
        source.replaceSubrange(0x600..<0x640, with: Data(count: 64))
        put(0x2000, at: optional + 112 + 13 * 8, bytes: 4, into: &source)
        put(64, at: optional + 116 + 13 * 8, bytes: 4, into: &source)
        put(1, at: 0x600, bytes: 4, into: &source)
        put(library, at: 0x604, bytes: 4, into: &source)
        put(0x2600, at: 0x60c, bytes: 4, into: &source)
        put(0x2200, at: 0x610, bytes: 4, into: &source)
        let report = try PEWindowsLauncher.preflight(data: source)
        XCTAssertEqual(report.bindings.map(\.function), [.getTickCount64])
        XCTAssertTrue(report.report.imports[0].delayed)
        XCTAssertEqual(report.unsupportedFeatures, [.delayImports])
        XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: source))
    }

    func testDLLArchitectureSubsystemAndMissingEntryAreExplicitFeatures() throws {
        for (offset, value, bytes, feature) in [
            (0x96, UInt64(0x2022), 2, WindowsExecutableFeature.dll),
            (0x84, 0xaa64, 2, .architecture),
            (optional + 68, 1, 2, .subsystem),
            (optional + 16, 0, 4, .missingEntryPoint)
        ] {
            var source = fixture()
            put(value, at: offset, bytes: bytes, into: &source)
            XCTAssertEqual(try PEWindowsLauncher.preflight(data: source).unsupportedFeatures, [feature])
            XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: source))
        }
    }

    func testDuplicateHeaderAndOverlappingIATSlotsAreRejected() throws {
        let original = fixture([Import("kernel32.dll", "GetTickCount64"), Import("kernel32.dll", "Sleep")])
        for (offset, rva) in [(0x610, UInt64(0x300)), (0x610, 0x260c), (0x624, 0x2600)] {
            var source = original
            put(rva, at: offset, bytes: 4, into: &source)
            XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: source)) { error in
                XCTAssertEqual((error as? RuntimeFailure)?.code, "IMPORT_CELL")
            }
        }
    }

    func testNonoverlappingFourByteAlignedIATCanBePreparedWithoutChangingFileData() throws {
        var source = fixture([Import("kernel32.dll", "GetTickCount64"), Import("kernel32.dll", "Sleep")])
        put(0x2804, at: 0x610, bytes: 4, into: &source)
        put(0x2814, at: 0x624, bytes: 4, into: &source)
        let immutable = source
        let prepared = try PEWindowsLauncher.prepare(data: source)
        XCTAssertEqual(prepared.bindings.map(\.iatRVA), [0x2804,0x2814])
        XCTAssertEqual(source, immutable)
    }

    func testReadableReadOnlyIATRetainsItsFinalPermissions() throws {
        var source = fixture([Import("kernel32.dll", "Sleep")])
        put(0x40000040, at: sectionTable + 40 + 36, bytes: 4, into: &source)
        let prepared = try PEWindowsLauncher.prepare(data: source)
        XCTAssertEqual(prepared.bindings.map(\.function), [.sleep])
        XCTAssertEqual(prepared.image.report.sections[1].characteristics, 0x40000040)
        XCTAssertEqual(word(prepared.image.bytes, at: 0x2600), word(source, at: 0xc00))
        put(0x20000020, at: sectionTable + 40 + 36, bytes: 4, into: &source)
        XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: source)) { error in
            XCTAssertEqual((error as? RuntimeFailure)?.code, "IMPORT_CELL")
        }
    }

    func testOriginalFirstThunkFallbackDoesNotDependOnALoadedDLL() throws {
        var source = fixture([Import("user32.dll", "GetDC")])
        put(0, at: 0x600, bytes: 4, into: &source)
        XCTAssertEqual(try PEWindowsLauncher.prepare(data: source).bindings.map(\.function), [.getDC])
    }

    func testMalformedImagesBudgetsAndEntryPermissionsFailClosed() throws {
        let source = fixture([Import("kernel32.dll", "ExitProcess")])
        for limit in [0, -1, 4096, 256 * 1024 * 1024 + 1] {
            XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: source, maxBytes: limit))
        }
        XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: source, loadBase: 0x140000001))
        XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: Data(source.prefix(100))))
        var badEntry = source
        put(0x2000, at: optional + 16, bytes: 4, into: &badEntry)
        XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: badEntry)) { error in
            XCTAssertEqual((error as? RuntimeFailure)?.code, "ARCHITECTURE_OR_ENTRY")
        }
        var badRelocation = source
        put(0x3080, at: 0x2608, bytes: 2, into: &badRelocation)
        XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: badRelocation, loadBase: 0x150000000))
    }

    func testPreparedLayoutMatchesCanonicalAndPageBoundsOfTheCBackend() throws {
        let source = fixture()
        for base: UInt64 in [0x70000000, 0x800000000000, 0xffffffffffff0000] {
            XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: source, loadBase: base)) { error in
                XCTAssertEqual((error as? RuntimeFailure)?.code, "BASE_ADDRESS")
            }
        }
        XCTAssertNoThrow(try PEWindowsLauncher.prepare(data: source, loadBase: 0x7fffffff0000))
        var nonPageSize = source
        put(0x6001, at: optional + 56, bytes: 4, into: &nonPageSize)
        XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: nonPageSize)) { error in
            XCTAssertEqual((error as? RuntimeFailure)?.code, "IMAGE_LAYOUT")
        }
        var noPermissions = source
        put(0x40, at: sectionTable + 40 + 36, bytes: 4, into: &noPermissions)
        XCTAssertThrowsError(try PEWindowsLauncher.prepare(data: noPermissions)) { error in
            XCTAssertEqual((error as? RuntimeFailure)?.code, "SECTION_LAYOUT")
        }
    }
}
