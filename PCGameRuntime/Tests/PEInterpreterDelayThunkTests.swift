import XCTest
@testable import RuntimeCore

// These original synthetic images qualify guest-data loading only. No thunk
// executes, no real DLL is supplied, and these tests make no GTA startup claim.
final class PEInterpreterDelayThunkTests: XCTestCase {
    private static let mainName = "delay-main.exe"
    private static let preferredBase: UInt64 = 0x140000000
    private static let optionalHeader = 0x98
    private static let iatRVA: UInt32 = 0x2060
    private static let iatFileOffset = 0x660
    private static let thunkRVA: UInt64 = 0x1040

    private final class ModuleSource {
        let data: Data
        var requested: [String] = []

        init(_ data: Data) { self.data = data }

        func read(_ name: String) throws -> Data {
            requested.append(name)
            guard name == PEInterpreterDelayThunkTests.mainName else {
                throw RuntimeFailure("PE", "UNEXPECTED_DELAY_DLL_READ", "test",
                                     "Preserved delay thunks must not eagerly read a DLL.")
            }
            return data
        }
    }

    private func put(_ value: UInt64, at offset: Int, width: Int, into data: inout Data) {
        for byte in 0..<width {
            data[offset + byte] = UInt8(truncatingIfNeeded: value >> (8 * byte))
        }
    }

    private func word(_ data: Data, at offset: Int) -> UInt64 {
        (0..<8).reduce(0) { $0 | UInt64(data[offset + $1]) << (8 * $1) }
    }

    private func string(_ value: String, at offset: Int, into data: inout Data) {
        let bytes = Data((value + "\0").utf8)
        data.replaceSubrange(offset..<offset + bytes.count, with: bytes)
    }

    private func optInLimits() -> PEInterpreterModuleLimits {
        var limits = PEInterpreterModuleLimits()
        limits.preserveOriginalDelayLoadThunks = true
        limits.nativeGatesEnabled = false
        return limits
    }

    private func prepare(_ source: ModuleSource, base: UInt64? = nil,
                         limits: PEInterpreterModuleLimits = .init()) throws -> PEInterpreterProcessImage {
        try PEInterpreterModules.prepare(mainName: Self.mainName, mainLoadBase: base,
                                         limits: limits, moduleData: source.read)
    }

    // PE32+ AMD64, four independent 512-byte sections, and two bounded import
    // name slots. The delay IAT contains real image-relative executable targets
    // expressed as preferred-base VAs, with DIR64 relocation entries.
    private func fixture(delayedCount: Int = 1, iatRVA: UInt32 = 0x2060,
                         dataFlags: UInt32 = 0xc0000040,
                         regularIAT: UInt32? = nil) -> Data {
        precondition((1...2).contains(delayedCount))
        var data = Data(count: 0xc00)
        put(0x5a4d, at: 0, width: 2, into: &data)
        put(0x80, at: 0x3c, width: 4, into: &data)
        put(0x4550, at: 0x80, width: 4, into: &data)
        put(0x8664, at: 0x84, width: 2, into: &data)
        put(4, at: 0x86, width: 2, into: &data)
        put(240, at: 0x94, width: 2, into: &data)
        put(0x22, at: 0x96, width: 2, into: &data)
        let opt = Self.optionalHeader
        put(0x20b, at: opt, width: 2, into: &data)
        put(0x200, at: opt + 4, width: 4, into: &data)
        put(0x600, at: opt + 8, width: 4, into: &data)
        put(0x1000, at: opt + 16, width: 4, into: &data)
        put(0x1000, at: opt + 20, width: 4, into: &data)
        put(Self.preferredBase, at: opt + 24, width: 8, into: &data)
        put(0x1000, at: opt + 32, width: 4, into: &data)
        put(0x200, at: opt + 36, width: 4, into: &data)
        put(0x5000, at: opt + 56, width: 4, into: &data)
        put(0x400, at: opt + 60, width: 4, into: &data)
        put(3, at: opt + 68, width: 2, into: &data)
        put(16, at: opt + 108, width: 4, into: &data)

        let sections: [(String, UInt32, UInt32)] = [
            (".text", 0x1000, 0x60000020),
            (".data", 0x2000, dataFlags),
            (".rdata", 0x3000, 0x40000040),
            (".reloc", 0x4000, 0x42000040)
        ]
        for (index, section) in sections.enumerated() {
            let header = opt + 240 + index * 40
            let name = Data(section.0.utf8)
            data.replaceSubrange(header..<header + name.count, with: name)
            put(0x200, at: header + 8, width: 4, into: &data)
            put(UInt64(section.1), at: header + 12, width: 4, into: &data)
            put(0x200, at: header + 16, width: 4, into: &data)
            put(UInt64(0x400 + index * 0x200), at: header + 20, width: 4, into: &data)
            put(UInt64(section.2), at: header + 36, width: 4, into: &data)
        }

        // Original RET entry and MOV EAX,imm32; RET delay thunks, never executed.
        data[0x400] = 0xc3
        for index in 0..<delayedCount {
            let code = Data([0xb8, UInt8(42 + index), 0, 0, 0, 0xc3])
            let offset = 0x440 + index * 8
            data.replaceSubrange(offset..<offset + code.count, with: code)
        }

        // Delay descriptor at RVA 0x3000 plus a zero descriptor. Names and INT
        // are read-only; the IAT is independently required to be writable.
        put(0x3000, at: opt + 112 + 13 * 8, width: 4, into: &data)
        put(64, at: opt + 112 + 13 * 8 + 4, width: 4, into: &data)
        put(1, at: 0x800, width: 4, into: &data)
        put(0x3040, at: 0x804, width: 4, into: &data)
        put(UInt64(iatRVA), at: 0x80c, width: 4, into: &data)
        put(0x3060, at: 0x810, width: 4, into: &data)
        string("missing-delay.dll", at: 0x840, into: &data)
        let iatOffset = iatRVA < 0x400 ? Int(iatRVA) : 0x600 + Int(iatRVA) - 0x2000
        for index in 0..<delayedCount {
            put(UInt64(0x3100 + index * 0x20), at: 0x860 + index * 8, width: 8, into: &data)
            string("Delayed\(index)", at: 0x902 + index * 0x20, into: &data)
            put(Self.preferredBase + Self.thunkRVA + UInt64(index * 8),
                at: iatOffset + index * 8, width: 8, into: &data)
        }

        // Optional ordinary native-clock import exercises import-cell overlap
        // and the shared regular/delayed import budget without supplying a DLL.
        if let regularIAT {
            put(0x3080, at: opt + 112 + 8, width: 4, into: &data)
            put(40, at: opt + 112 + 8 + 4, width: 4, into: &data)
            put(0x30c0, at: 0x880, width: 4, into: &data)
            put(0x30b0, at: 0x88c, width: 4, into: &data)
            put(UInt64(regularIAT), at: 0x890, width: 4, into: &data)
            string("ntdll.dll", at: 0x8b0, into: &data)
            put(0x3140, at: 0x8c0, width: 8, into: &data)
            string("NtQueryPerformanceCounter", at: 0x942, into: &data)
        }

        put(0x4000, at: opt + 112 + 5 * 8, width: 4, into: &data)
        put(12, at: opt + 112 + 5 * 8 + 4, width: 4, into: &data)
        put(UInt64(iatRVA & ~UInt32(0xfff)), at: 0xa00, width: 4, into: &data)
        put(12, at: 0xa04, width: 4, into: &data)
        for index in 0..<delayedCount {
            let cell = iatRVA + UInt32(index * 8)
            put(UInt64(0xa000 | (cell & 0xfff)), at: 0xa08 + index * 2, width: 2, into: &data)
        }
        return data
    }

    func testDefaultPolicyRejectsDelayImportsBeforeReadingTheirDLL() throws {
        let source = ModuleSource(fixture())
        XCTAssertThrowsError(try prepare(source)) { error in
            XCTAssertEqual((error as? RuntimeFailure)?.code, "DELAY_IMPORT_NOT_IMPLEMENTED")
        }
        XCTAssertEqual(source.requested, [Self.mainName])
    }

    func testOptInPreservesOriginalThunkWithoutEagerBindingOrDLLReads() throws {
        let data = fixture(delayedCount: 2)
        let source = ModuleSource(data)
        let process = try prepare(source, limits: optInLimits())
        XCTAssertEqual(source.requested, [Self.mainName])
        XCTAssertEqual(process.modules.count, 1)
        let module = process.modules[process.mainIndex]
        XCTAssertTrue(module.bindings.isEmpty)
        XCTAssertEqual(module.image.report.imports.map(\.delayed), [true, true])
        XCTAssertEqual(module.image.report.imports.map(\.library), ["missing-delay.dll", "missing-delay.dll"])
        XCTAssertEqual(module.image.bytes[0x2060..<0x2070], data[0x660..<0x670])
        XCTAssertEqual(module.image.bytes[0x1040..<0x1050], data[0x440..<0x450])
        XCTAssertEqual(word(module.image.bytes, at: 0x2060), Self.preferredBase + Self.thunkRVA)
        XCTAssertEqual(source.data, data)
    }

    func testRelocatedExecutableTargetsArePreservedAtBothHigherAndLowerBases() throws {
        let data = fixture(delayedCount: 2)
        for base: UInt64 in [0x150000000, 0x130000000] {
            let source = ModuleSource(data)
            let process = try prepare(source, base: base, limits: optInLimits())
            let image = process.modules[process.mainIndex].image
            XCTAssertEqual(source.requested, [Self.mainName])
            XCTAssertEqual(image.loadBase, base)
            XCTAssertEqual(image.relocatedFields, 2)
            for index in 0..<2 {
                XCTAssertEqual(word(image.bytes, at: 0x2060 + index * 8),
                               base + Self.thunkRVA + UInt64(index * 8))
                XCTAssertEqual(word(source.data, at: 0x660 + index * 8),
                               Self.preferredBase + Self.thunkRVA + UInt64(index * 8))
            }
            let relocated = try PEInterpreterImageLoader.prepare(data: data, loadBase: base)
            XCTAssertEqual(image.bytes[0x2060..<0x2070], relocated.bytes[0x2060..<0x2070])
        }
    }

    func testHeaderMisalignedReadOnlyAndWriteOnlyIATCellsAreRejected() throws {
        let cases: [(String, UInt32, UInt32)] = [
            ("header cell", 0x300, 0xc0000040),
            ("misaligned cell", Self.iatRVA + 1, 0xc0000040),
            ("read-only cell", Self.iatRVA, 0x40000040),
            ("write-only cell", Self.iatRVA, 0x80000040)
        ]
        for (label, cell, permissions) in cases {
            let source = ModuleSource(fixture(iatRVA: cell, dataFlags: permissions))
            XCTAssertThrowsError(try prepare(source, limits: optInLimits()), label) { error in
                XCTAssertEqual((error as? RuntimeFailure)?.code, "DELAY_IMPORT_CELL", label)
            }
            XCTAssertEqual(source.requested, [Self.mainName], label)
        }
    }

    func testUnbackedCrossSectionAndOutsideImageIATCellsAreRejectedByInspection() throws {
        let cases: [(String, UInt64, String)] = [
            ("unbacked image gap", 0x2800, "UNBACKED_RVA"),
            ("crosses section end", 0x21fc, "UNBACKED_RVA"),
            ("image end", 0x5000, "RVA_BOUNDS"),
            ("integer boundary", 0xfffffff8, "RVA_BOUNDS")
        ]
        for (label, cell, code) in cases {
            var data = fixture()
            put(cell, at: 0x80c, width: 4, into: &data)
            let source = ModuleSource(data)
            XCTAssertThrowsError(try prepare(source, limits: optInLimits()), label) { error in
                XCTAssertEqual((error as? RuntimeFailure)?.code, code, label)
            }
            XCTAssertEqual(source.requested, [Self.mainName], label)
        }
    }

    func testNullNonExecutableAndOutsideModuleTargetsAreRejected() throws {
        let targets: [(String, UInt64)] = [
            ("null", 0),
            ("header", Self.preferredBase + 0x300),
            ("writable data", Self.preferredBase + 0x2060),
            ("read-only data", Self.preferredBase + 0x3000),
            ("unmapped gap", Self.preferredBase + 0x2800),
            ("executable section end", Self.preferredBase + 0x1200),
            ("below module", Self.preferredBase - 1),
            ("module end", Self.preferredBase + 0x5000),
            ("integer boundary", UInt64.max)
        ]
        for (label, target) in targets {
            var data = fixture()
            put(target, at: Self.iatFileOffset, width: 8, into: &data)
            let source = ModuleSource(data)
            XCTAssertThrowsError(try prepare(source, limits: optInLimits()), label) { error in
                XCTAssertEqual((error as? RuntimeFailure)?.code, "DELAY_IMPORT_THUNK", label)
            }
            XCTAssertEqual(source.requested, [Self.mainName], label)
            XCTAssertEqual(source.data, data, label)
        }
    }

    func testRebasingDoesNotAcceptAnUnrelocatedPreferredBaseThunk() throws {
        var data = fixture()
        put(0, at: 0xa08, width: 2, into: &data)
        let source = ModuleSource(data)
        XCTAssertThrowsError(try prepare(source, base: 0x150000000, limits: optInLimits())) { error in
            XCTAssertEqual((error as? RuntimeFailure)?.code, "DELAY_IMPORT_THUNK")
        }
        XCTAssertEqual(source.requested, [Self.mainName])
        XCTAssertEqual(word(source.data, at: Self.iatFileOffset), Self.preferredBase + Self.thunkRVA)
    }

    func testOverlappingRegularAndDelayImportCellsAreRejected() throws {
        let source = ModuleSource(fixture(regularIAT: Self.iatRVA))
        var limits = optInLimits()
        limits.nativeGatesEnabled = true
        XCTAssertThrowsError(try prepare(source, limits: limits)) { error in
            XCTAssertEqual((error as? RuntimeFailure)?.code, "IMPORT_OVERLAP")
        }
        XCTAssertEqual(source.requested, [Self.mainName])
    }

    func testPreservedDelayImportsConsumeTheProcessImportBudget() throws {
        let data = fixture(delayedCount: 2)
        var limits = optInLimits()
        limits.maximumImports = 1
        let rejected = ModuleSource(data)
        XCTAssertThrowsError(try prepare(rejected, limits: limits)) { error in
            XCTAssertEqual((error as? RuntimeFailure)?.code, "PROCESS_IMPORT_LIMIT")
        }
        XCTAssertEqual(rejected.requested, [Self.mainName])
        limits.maximumImports = 2
        let accepted = ModuleSource(data)
        let process = try prepare(accepted, limits: limits)
        XCTAssertEqual(accepted.requested, [Self.mainName])
        XCTAssertEqual(process.modules[0].image.report.imports.count, 2)
        XCTAssertTrue(process.modules[0].bindings.isEmpty)
        XCTAssertEqual(process.modules[0].image.bytes[0x2060..<0x2070], data[0x660..<0x670])
    }

    func testRegularAndDelayedImportsShareTheSameImportBudget() throws {
        let data = fixture(regularIAT: 0x2080)
        var limits = optInLimits()
        limits.nativeGatesEnabled = true
        limits.maximumImports = 1
        let rejected = ModuleSource(data)
        XCTAssertThrowsError(try prepare(rejected, limits: limits)) { error in
            XCTAssertEqual((error as? RuntimeFailure)?.code, "PROCESS_IMPORT_LIMIT")
        }
        XCTAssertEqual(rejected.requested, [Self.mainName])
        limits.maximumImports = 2
        let accepted = ModuleSource(data)
        let process = try prepare(accepted, limits: limits)
        XCTAssertEqual(accepted.requested, [Self.mainName])
        let module = process.modules[0]
        XCTAssertEqual(module.image.report.imports.map(\.delayed), [false, true])
        XCTAssertEqual(module.bindings.count, 1)
        XCTAssertEqual(module.bindings.first?.nativeClock, .performanceCounter)
        XCTAssertEqual(word(module.image.bytes, at: 0x2080), PEInterpreterClockFunction.performanceCounter.gateAddress)
        XCTAssertEqual(word(module.image.bytes, at: 0x2060), Self.preferredBase + Self.thunkRVA)
    }
}
