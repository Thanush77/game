import XCTest
@testable import RuntimeCore

final class PEInterpreterModulesTests: XCTestCase {
    private func sources() throws -> [String:Data] {
        let root = URL(fileURLWithPath:#filePath).deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("Fixtures/jit-free-modules")
        return try Dictionary(uniqueKeysWithValues:["module-main.exe","forward.dll","math.dll"].map {
            ($0,try Data(contentsOf:root.appendingPathComponent($0)))
        })
    }
    private func prepare(_ files: [String:Data], limits: PEInterpreterModuleLimits = .init()) throws -> PEInterpreterProcessImage {
        try PEInterpreterModules.prepare(mainName:"MODULE-MAIN.EXE",limits:limits) { name in
            guard let data = files[name] else { throw RuntimeFailure("PE","MISSING_MODULE","test","Missing module") }
            return data
        }
    }
    private func put(_ value: UInt64, _ offset: Int, _ size: Int, _ data: inout Data) {
        for i in 0..<size { data[offset+i] = UInt8(truncatingIfNeeded:value >> (8*i)) }
    }
    private func word(_ data: Data, _ offset: Int) -> UInt64 {
        data.withUnsafeBytes { UInt64(littleEndian:$0.loadUnaligned(fromByteOffset:offset,as:UInt64.self)) }
    }
    func testDLLCodeDataAliasesAndForwardedExports() throws {
        let files = try sources()
        let math = try PEInterpreterImageLoader.prepare(data:files["math.dll"]!)
        XCTAssertTrue(math.isDLL)
        let exports = try PEInterpreterExports.read(math)
        XCTAssertEqual(exports.count,2)
        XCTAssertEqual(exports[0].ordinal,7)
        XCTAssertEqual(Set(exports[0].names),["Add","Sum"])
        XCTAssertEqual(exports[0].target,.address(0x1100))
        XCTAssertEqual(exports[1].target,.address(0x2000))
        let forward = try PEInterpreterImageLoader.prepare(data:files["forward.dll"]!)
        XCTAssertTrue(forward.isDLL); XCTAssertEqual(forward.report.entryPointRVA,0)
        let forwarded = try PEInterpreterExports.read(forward)
        XCTAssertEqual(forwarded.map(\.target),[.forwarder(module:"math.dll",symbol:.name("Add")),
            .forwarder(module:"math.dll",symbol:.ordinal(7)),.forwarder(module:"math.dll",symbol:.ordinal(8))])
    }
    func testTransitiveBindingRebaseAndDependencyInitializationOrder() throws {
        let files = try sources(), process = try prepare(files)
        XCTAssertEqual(process.modules.map(\.name),["math.dll","forward.dll","module-main.exe"])
        XCTAssertEqual(process.mainIndex,2); XCTAssertEqual(process.mappedBytes,3*0x6000)
        let math = process.modules[0], forward = process.modules[1], main = process.modules[2]
        XCTAssertNotEqual(math.image.loadBase,forward.image.loadBase)
        XCTAssertNotEqual(main.image.loadBase,math.image.loadBase)
        XCTAssertEqual(main.image.loadBase,0x140000000)
        XCTAssertEqual(math.image.relocatedFields,1)
        XCTAssertEqual(forward.image.relocatedFields,1)
        XCTAssertEqual(word(math.image.bytes,0x2080),math.image.loadBase+0x2000)
        XCTAssertEqual(word(main.image.bytes,0x3060),math.image.loadBase+0x1100)
        XCTAssertEqual(word(main.image.bytes,0x3068),math.image.loadBase+0x1100)
        XCTAssertEqual(word(main.image.bytes,0x3070),math.image.loadBase+0x2000)
        XCTAssertEqual(word(math.image.bytes,0x3060),PEInterpreterClockFunction.performanceCounter.gateAddress)
        XCTAssertEqual(math.bindings.map(\.nativeClock),[.performanceCounter])
        XCTAssertTrue(main.bindings.allSatisfy { $0.nativeClock == nil })
        // No IAT/relocation writes reach the supplied source files.
        XCTAssertEqual(word(files["math.dll"]!,0x880),0x140002000)
        XCTAssertEqual(word(files["module-main.exe"]!,0xa60),0x30b0)
    }
    func testModuleNamesAreCaseInsensitiveButSymbolsAreExact() throws {
        XCTAssertEqual(try PEInterpreterModules.normalizedName("MATH"),"math.dll")
        for name in ["../math.dll","a/b.dll","a\\b.dll","C:math.dll",".dll","math..dll","math.dll."] {
            XCTAssertThrowsError(try PEInterpreterModules.normalizedName(name))
        }
        var files = try sources()
        files["module-main.exe"]![0xab2] = Character("v").asciiValue!
        XCTAssertThrowsError(try prepare(files))
    }
    func testMissingModulesAndExportsAreErrors() throws {
        var files = try sources(); files["math.dll"] = nil
        XCTAssertThrowsError(try prepare(files))
        files = try sources(); put(0,0xca0,4,&files["math.dll"]!)
        XCTAssertThrowsError(try prepare(files))
    }
    func testRealLibraryModeDoesNotSubstituteMissingDLLs() throws {
        let files=try sources()
        var limits=PEInterpreterModuleLimits(); limits.nativeGatesEnabled=false
        XCTAssertThrowsError(try prepare(files,limits:limits)) { error in
            XCTAssertEqual((error as? RuntimeFailure)?.code,"MISSING_MODULE")
        }
    }
    func testForwarderCyclesAndMalformedTargetsAreRejected() throws {
        for text in ["forward.ViaName","math.#bad","math.#4294967296","../math.Add","math."] {
            var files = try sources(), forward = files["forward.dll"]!
            put(0x4280,0xca0,4,&forward)
            let encoded = Data((text+"\0").utf8)
            forward.replaceSubrange(0xe80..<0xe80+encoded.count,with:encoded)
            files["forward.dll"] = forward
            XCTAssertThrowsError(try prepare(files),text)
        }
    }
    func testMalformedExportTablesAndOrdinalArraysAreRejected() throws {
        let source = try sources()["math.dll"]!
        for (offset,value,size) in [(0xc14,UInt64.max,4),(0xc18,UInt64.max,4),(0xc20,UInt64.max,4),
                                    (0xcd0,2,2),(0xca0,0x6000,4),(0xca0,0,4),(0xc10,UInt64(UInt32.max),4)] {
            var data = source; put(value,offset,size,&data)
            XCTAssertThrowsError(try PEInterpreterExports.read(PEInterpreterImageLoader.prepare(data:data)))
        }
    }
    func testModuleMemoryAndImportBudgets() throws {
        let files = try sources()
        var limits = PEInterpreterModuleLimits(); limits.maximumModules = 2
        XCTAssertThrowsError(try prepare(files,limits:limits))
        limits = .init(); limits.maximumMappedBytes = 2*0x6000
        XCTAssertThrowsError(try prepare(files,limits:limits))
        limits = .init(); limits.maximumImports = 3
        XCTAssertThrowsError(try prepare(files,limits:limits))
        limits = .init(); limits.maximumImageBytes = 4096
        XCTAssertThrowsError(try prepare(files,limits:limits))
    }
    func testOnlyDLLsMayHaveNoEntryPointOrBeLoadedAsDependencies() throws {
        var files = try sources(); put(0,0x98+16,4,&files["module-main.exe"]!)
        XCTAssertThrowsError(try prepare(files))
        files = try sources(); put(0x22,0x96,2,&files["math.dll"]!)
        XCTAssertThrowsError(try prepare(files))
    }
    func testExplicitMainRebasingAndInvalidBases() throws {
        let files = try sources()
        for base: UInt64 in [0x150000000,0x130000000] {
            let process = try PEInterpreterModules.prepare(mainName:"module-main.exe",mainLoadBase:base) { files[$0]! }
            XCTAssertEqual(process.modules[process.mainIndex].image.loadBase,base)
            XCTAssertEqual(process.modules[process.mainIndex].image.relocatedFields,1)
            XCTAssertEqual(Set(process.modules.map { $0.image.loadBase }).count,3)
        }
        for base: UInt64 in [0x140000001,UInt64.max,0x70000000] {
            XCTAssertThrowsError(try PEInterpreterModules.prepare(mainName:"module-main.exe",mainLoadBase:base) { files[$0]! })
        }
    }
    func testPrivateMemoryImportsLinkWithoutLoadingHostCode() throws {
        let root = URL(fileURLWithPath:#filePath).deletingLastPathComponent().deletingLastPathComponent()
        let binary = try Data(contentsOf:root.appendingPathComponent("Fixtures/jit-free-memory/memory-main.exe"))
        var requested: [String] = []
        let process = try PEInterpreterModules.prepare(mainName:"memory-main.exe",mainLoadBase:0x150000000) { name in
            requested.append(name)
            guard name == "memory-main.exe" else { throw RuntimeFailure("PE","UNEXPECTED_DLL","test","Missing DLL") }
            return binary
        }
        XCTAssertEqual(requested,["memory-main.exe"])
        XCTAssertEqual(process.modules.count,1)
        XCTAssertEqual(process.modules[0].image.relocatedFields,1)
        let bindings = process.modules[0].bindings
        XCTAssertEqual(bindings.count,7)
        XCTAssertEqual(Set(bindings.compactMap(\.guestMemory)),Set(PEInterpreterMemoryFunction.allCases))
        XCTAssertTrue(bindings.allSatisfy { $0.nativeClock == nil })
        for binding in bindings {
            XCTAssertEqual(word(process.modules[0].image.bytes,Int(binding.iatRVA)),binding.guestMemory!.gateAddress)
        }
        var unknown = binary
        unknown[0xae2] = Character("v").asciiValue!
        XCTAssertThrowsError(try PEInterpreterModules.prepare(mainName:"memory-main.exe") { name in
            guard name == "memory-main.exe" else { throw RuntimeFailure("PE","UNKNOWN_IMPORT","test","Unknown API") }
            return unknown
        })
    }
}
