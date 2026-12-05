// SPDX-License-Identifier: GPL-2.0-or-later
#if PC_JIT_FREE_BRIDGE
import Foundation
import CryptoKit
import RuntimeCore

/// Real Wine CreateThread, TLS, heap, loader, waits and worker teardown on TCI.
/// Bounded integration workload; not a complete game or Direct3D backend.
enum JitFreeWineThreadCheck {
    static let hashes: [String: String] = [
        "threads-main.exe": "0353039c82dfdb806d5943b75829feeade76788d77f028eeb28cea006a1128ea",
        "assets/image.dll": "9d067d70bc965b29bc8af585ee890688080352a3d5784d923cb91aa3b8ae80d4",
        "assets/thread-tls.dll": "c7ded6ed1975c650f326a492465248cd0acbcc5baaca53a91ee90e4c2e247f17"
]
    static func run(folder explicit: URL? = nil, dllFolder explicitDLLs: URL? = nil,
                    nlsFolder explicitNLS: URL? = nil) throws -> [String: Any] {
        guard let folder = explicit ?? Bundle.main.url(forResource: "jit-free-wine-threads", withExtension: nil),
              let dlls = explicitDLLs ?? Bundle.main.url(forResource: "jit-free-wine-process", withExtension: nil),
              let nls = explicitNLS ?? Bundle.main.url(forResource: "nls", withExtension: nil) else { throw failure("LOADER_FIXTURES_MISSING") }
        var files = [String: Data]()
        for (name, expected) in hashes {
            let data = try Data(contentsOf: folder.appendingPathComponent(name))
            guard digest(data) == expected else { throw failure("LOADER_FIXTURE_HASH") }
            if name.hasSuffix(".exe") { files[name] = data }
        }
        guard hashes.count == 3, files.count == 1 else { throw failure("LOADER_FIXTURE_METADATA") }
        for (name, expected) in JitFreeWineProcessCheck.hashes where name.hasSuffix(".dll") {
            let data = try Data(contentsOf: dlls.appendingPathComponent(name))
            guard digest(data) == expected else { throw failure("LOADER_WINE_HASH") }; files[name] = data
        }
        var cases = [[String: Any]]()
        for base: UInt64 in [0x140000000, 0x150000000, 0x174000000] {
            let began = ProcessInfo.processInfo.systemUptime
            var limits = PEInterpreterModuleLimits(); limits.nativeGatesEnabled = false
            let process = try PEInterpreterModules.prepare(mainName: "threads-main.exe", mainLoadBase: base, limits: limits) { name in
                guard let data = files[name] else { throw failure("LOADER_DEPENDENCY") }; return data
            }
            guard process.modules.map(\.name) == ["ntdll.dll", "kernelbase.dll", "kernel32.dll", "threads-main.exe"],
                  process.mainIndex == 3, process.modules.allSatisfy({ $0.bindings.allSatisfy({ $0.nativeClock == nil && $0.guestMemory == nil }) })
            else { throw failure("LOADER_LINK_PLAN") }
            let buffers = process.modules.map(JitFreeWineModuleCheck.OwnedModule.init), descriptors = buffers.map(\.descriptor)
            let context = try JitFreeWineProcessContext(moduleNames: process.modules.map(\.name),
                imagePath: "C:\\threads-main.exe", commandLine: "threads-main.exe --offline", currentDirectory: "C:\\",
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
                ("WineModuleHash", 0x9e420), ("WineKernel32Node", 0x9e628), ("WineNtdllNode", 0x9e640), ("PCWineTLSDirectories", 0x9e410), ("PCWineTLSModuleCount", 0x9c2b8)]
            for (name, offset) in internalSymbols {
                buffers[3].image.storeBytes(of: (original + offset).littleEndian, toByteOffset: try rva(name), as: UInt64.self)
            }
            buffers[3].image.storeBytes(of: UInt32(1).littleEndian, toByteOffset: try rva("LoaderForceRelocation"), as: UInt32.self)
            context.config.bootstrap_entry = base + UInt64(try rva("ProcessBootstrap"))
            context.config.thread_start_thunk = base + UInt64(try rva("PCWineThreadStart"))
            context.config.unix_dispatcher_rva = 0x9cb80
            context.config.thread_tls_slots = 32
            context.config.execution_timeout_ms = 10000
            var result = PCJitFreeResult()
            descriptors.withUnsafeBufferPointer { p in
                pc_jit_free_wine_run_process(p.baseAddress, p.count, process.mainIndex, &context.config, &result)
            }
            let checks = buffers[3].word(try rva("ThreadChecks"), size: 4)
            let imageBase = buffers[3].word(try rva("LoaderImageBase"), size: 8)
            let tlsAttach = buffers[3].word(try rva("StaticTLSAttach"), size: 4)
            let tlsDetach = buffers[3].word(try rva("StaticTLSDetach"), size: 4)
            let tlsErrors = buffers[3].word(try rva("StaticTLSErrors"), size: 4)
            let passed = result.status == 0 && result.engine_error == 0 && result.returned == 1 && result.return_value == 0 &&
                tlsAttach == 3 && tlsDetach == 2 && tlsErrors == 0 &&
                checks == 63 && result.threads_created == 2 && result.threads_exited == 2 && result.outstanding_threads == 0 && result.outstanding_kernel_handles == 0 && result.kernel_handles_created > 128 && imageBase != 0 && imageBase != 0x190000000 && result.image_sections_created == 47 &&
                result.image_views_mapped == 47 && result.outstanding_section_views == 0 &&
                result.outstanding_section_handles == 0 && result.outstanding_file_handles == 0 &&
                result.fault_instruction_pointer == 0 && result.fault_address == 0
            cases.append(["passed": passed, "mainLoadBase": base, "dynamicImageBase": imageBase,
                "staticTLSAttach": tlsAttach, "staticTLSDetach": tlsDetach, "staticTLSErrors": tlsErrors,
                "threadChecks": checks, "workerFailure": buffers[3].word(try rva("ThreadFailure"), size: 4),
                "threadsCreated": result.threads_created, "threadsExited": result.threads_exited,
                "threadContextSwitches": result.thread_context_switches, "threadWaits": result.thread_waits,
                "outstandingThreads": result.outstanding_threads, "outstandingKernelHandles": result.outstanding_kernel_handles,
                "kernelHandlesCreated": result.kernel_handles_created,
                "threadAttachCalls": buffers[3].word(try rva("PCWineThreadAttachCalls"), size: 4), "adapterStatus": result.status, "engineError": result.engine_error,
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
                "hostExecutableAllocationRequested": false, "fullWindowsProcessesIntegrated": false, "staticModuleTLSIntegrated": true,
                "boundedWineThreadsTested": true, "graphicsIntegrated": false, "gtaVTested": false,
                "executionTimeoutMilliseconds": 10000, "moduleSHA256": hashes.merging(JitFreeWineProcessCheck.hashes.filter { $0.key.hasSuffix(".dll") }) { current, _ in current }]
    }
    private static func digest(_ data: Data) -> String { SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined() }
    private static func failure(_ code: String) -> RuntimeFailure {
        .init("INTERPRETER", code, "wine-loader", "The original Windows loader workload could not complete.")
    }
}
#endif
