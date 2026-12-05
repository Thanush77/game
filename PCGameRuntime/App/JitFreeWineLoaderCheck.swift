// SPDX-License-Identifier: GPL-2.0-or-later
#if PC_JIT_FREE_BRIDGE
import Foundation
import CryptoKit
import RuntimeCore

/// Genuine LoadLibrary/GetProcAddress/FreeLibrary through pinned AMD64 Wine.
/// This diagnostic does not implement Windows threads or a game backend.
enum JitFreeWineLoaderCheck {
    static let hashes = ["loader-main.exe": "eaeafcdc7dc232506070d8c2bdbdf9c2a5d02c215974ac5546763dcdfb0e4a42",
                         "assets/image.dll": "e09c7cb076bd7edf85e524fa2fd79294bb7a7b225794a252369e08fdfca093cf"]
    static func run(folder explicit: URL? = nil, dllFolder explicitDLLs: URL? = nil,
                    nlsFolder explicitNLS: URL? = nil) throws -> [String: Any] {
        guard let folder = explicit ?? Bundle.main.url(forResource: "jit-free-wine-loader", withExtension: nil),
              let dlls = explicitDLLs ?? Bundle.main.url(forResource: "jit-free-wine-process", withExtension: nil),
              let nls = explicitNLS ?? Bundle.main.url(forResource: "nls", withExtension: nil) else { throw failure("LOADER_FIXTURES_MISSING") }
        var files = [String: Data]()
        for (name, expected) in hashes {
            let data = try Data(contentsOf: folder.appendingPathComponent(name))
            guard digest(data) == expected else { throw failure("LOADER_FIXTURE_HASH") }
            if name.hasSuffix(".exe") { files[name] = data }
        }
        guard hashes.count == 2, files.count == 1 else { throw failure("LOADER_FIXTURE_METADATA") }
        for (name, expected) in JitFreeWineProcessCheck.hashes where name.hasSuffix(".dll") {
            let data = try Data(contentsOf: dlls.appendingPathComponent(name))
            guard digest(data) == expected else { throw failure("LOADER_WINE_HASH") }; files[name] = data
        }
        var cases = [[String: Any]]()
        for base: UInt64 in [0x140000000, 0x150000000, 0x174000000] {
            let began = ProcessInfo.processInfo.systemUptime
            var limits = PEInterpreterModuleLimits(); limits.nativeGatesEnabled = false
            let process = try PEInterpreterModules.prepare(mainName: "loader-main.exe", mainLoadBase: base, limits: limits) { name in
                guard let data = files[name] else { throw failure("LOADER_DEPENDENCY") }; return data
            }
            guard process.modules.map(\.name) == ["ntdll.dll", "kernelbase.dll", "kernel32.dll", "loader-main.exe"],
                  process.mainIndex == 3, process.modules.allSatisfy({ $0.bindings.allSatisfy({ $0.nativeClock == nil && $0.guestMemory == nil }) })
            else { throw failure("LOADER_LINK_PLAN") }
            let buffers = process.modules.map(JitFreeWineModuleCheck.OwnedModule.init), descriptors = buffers.map(\.descriptor)
            let context = try JitFreeWineProcessContext(moduleNames: process.modules.map(\.name),
                imagePath: "C:\\loader-main.exe", commandLine: "loader-main.exe --offline", currentDirectory: "C:\\",
                environmentStrings: ["PCGAME_MODE=offline"], nlsFolder: nls, fileRoot: folder.appendingPathComponent("assets", isDirectory: true))
            let exports = try PEInterpreterExports.read(process.modules[3].image)
            func rva(_ name: String) throws -> Int {
                guard let item = exports.first(where: { $0.names.contains(name) }), case let .address(value) = item.target
                else { throw failure("LOADER_EXPORT") }; return Int(value)
            }
            // The complete original NTDLL hash is checked above; these internal
            // COFF symbols are checked by make_jit_free_wine_loader_fixture.py.
            let original = process.modules[0].image.loadBase
            let internalSymbols: [(String, UInt64)] = [("WineVersionInitialize", 0x69a60), ("WineAllocateModule", 0x35f20),
                ("WineModuleHash", 0x9e420), ("WineKernel32Node", 0x9e628), ("WineNtdllNode", 0x9e640)]
            for (name, offset) in internalSymbols {
                buffers[3].image.storeBytes(of: (original + offset).littleEndian, toByteOffset: try rva(name), as: UInt64.self)
            }
            buffers[3].image.storeBytes(of: UInt32(1).littleEndian, toByteOffset: try rva("LoaderForceRelocation"), as: UInt32.self)
            context.config.bootstrap_entry = base + UInt64(try rva("ProcessBootstrap"))
            var result = PCJitFreeResult()
            descriptors.withUnsafeBufferPointer { p in
                pc_jit_free_wine_run_process(p.baseAddress, p.count, process.mainIndex, &context.config, &result)
            }
            let checks = buffers[3].word(try rva("LoaderChecks"), size: 4)
            let imageBase = buffers[3].word(try rva("LoaderImageBase"), size: 8)
            let passed = result.status == 0 && result.engine_error == 0 && result.returned == 1 && result.return_value == 0 &&
                checks == 15 && imageBase != 0 && imageBase != 0x190000000 && result.image_sections_created == 1 &&
                result.image_views_mapped == 1 && result.outstanding_section_views == 0 &&
                result.outstanding_section_handles == 0 && result.outstanding_file_handles == 0 &&
                result.fault_instruction_pointer == 0 && result.fault_address == 0
            cases.append(["passed": passed, "mainLoadBase": base, "dynamicImageBase": imageBase,
                "loaderChecks": checks, "adapterStatus": result.status, "engineError": result.engine_error,
                "returned": result.returned != 0, "returnValue": result.return_value,
                "ntUnimplementedCalls": result.nt_unimplemented_calls, "lastNtSyscall": result.last_nt_syscall,
                "lastNtStatus": result.last_nt_status, "imageViewsMapped": result.image_views_mapped,
                "outstandingSectionViews": result.outstanding_section_views,
                "outstandingSectionHandles": result.outstanding_section_handles,
                "outstandingFileHandles": result.outstanding_file_handles,
                "faultInstructionPointer": result.fault_instruction_pointer, "faultAddress": result.fault_address,
                "prepareAndRunMilliseconds": (ProcessInfo.processInfo.systemUptime - began) * 1000])
        }
        return ["passed": cases.allSatisfy({ $0["passed"] as? Bool == true }), "cases": cases,
                "originalWineDynamicLoaderExecuted": true, "dynamicImportsAndRelocations": true,
                "hostExecutableAllocationRequested": false, "fullWindowsProcessesIntegrated": false,
                "windowsThreadsIntegrated": false, "graphicsIntegrated": false, "gtaVTested": false,
                "guestInstructionBudgetPerPhase": 2_000_000, "moduleSHA256": hashes]
    }
    private static func digest(_ data: Data) -> String { SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined() }
    private static func failure(_ code: String) -> RuntimeFailure {
        .init("INTERPRETER", code, "wine-loader", "The original Windows loader workload could not complete.")
    }
}
#endif
