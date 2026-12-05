// SPDX-License-Identifier: GPL-2.0-or-later
#if PC_JIT_FREE_BRIDGE
import Foundation
import CryptoKit
import RuntimeCore

enum JitFreeWineMemoryCheck {
    static func run() throws -> [String:Any] {
        guard let folder = Bundle.main.url(forResource:"jit-free-memory",withExtension:nil) else {
            throw failure("MEMORY_FIXTURE_MISSING")
        }
        let binary = try Data(contentsOf:folder.appendingPathComponent("memory-main.exe"))
        let hash = SHA256.hash(data:binary).map { String(format:"%02x",$0) }.joined()
        guard hash == "f19746d7ce99e1e4bd80f3e906f26071dee79eeedaa075ecd5252056bc74c74e" else {
            throw failure("MEMORY_FIXTURE_HASH")
        }
        var cases: [[String:Any]] = []
        for base: UInt64 in [0x140000000,0x150000000,0x130000000] {
            let began = ProcessInfo.processInfo.systemUptime
            let process = try PEInterpreterModules.prepare(mainName:"memory-main.exe",mainLoadBase:base) { name in
                guard name == "memory-main.exe" else { throw failure("UNEXPECTED_MEMORY_MODULE") }
                return binary
            }
            guard process.modules.count == 1, process.mainIndex == 0,
                  process.modules[0].bindings.count == 7,
                  Set(process.modules[0].bindings.compactMap(\.guestMemory)) == Set(PEInterpreterMemoryFunction.allCases) else {
                throw failure("MEMORY_PLAN")
            }
            let owned = JitFreeWineModuleCheck.OwnedModule(process.modules[0])
            var descriptor = owned.descriptor, result = PCJitFreeResult()
            pc_jit_free_wine_run_modules(&descriptor,1,0,&result)
            let first = owned.word(0x2008,size:4), second = owned.word(0x200c,size:4)
            let valuesValid = first == 42 && second == 43 && owned.word(0x2010,size:4) == 4 &&
                owned.word(0x2014,size:4) == 1 && owned.word(0x2018,size:4) == 87
            let passed = result.status == 0 && result.returned == 1 && result.return_value == 0 &&
                result.mapped_modules == 1 && result.memory_api_calls == 15 && result.memory_allocations == 1 &&
                result.memory_releases == 1 && result.instruction_cache_flushes == 2 &&
                result.peak_guest_reserved_bytes == 4096 && result.outstanding_guest_reserved_bytes == 0 && valuesValid
            cases.append(["loadBase":base,"passed":passed,"adapterStatus":result.status,
                "engineError":result.engine_error,"returned":result.returned != 0,"returnValue":result.return_value,
                "mappedModules":result.mapped_modules,"memoryAPICalls":result.memory_api_calls,
                "allocations":result.memory_allocations,"releases":result.memory_releases,
                "instructionCacheFlushes":result.instruction_cache_flushes,
                "peakGuestReservedBytes":result.peak_guest_reserved_bytes,
                "outstandingGuestReservedBytes":result.outstanding_guest_reserved_bytes,
                "guestFunctionValues":[first,second],"memoryValuesValidated":valuesValid,
                "prepareAndRunMilliseconds":(ProcessInfo.processInfo.systemUptime-began)*1000])
            withExtendedLifetime(owned) {}
        }
        return ["passed":cases.allSatisfy { $0["passed"] as? Bool == true },"cases":cases,
            "fixtureSHA256":hash,"scope":"Original x64 PRIVATE memory and runtime code workload only",
            "hostExecutableAllocationRequested":false,"fullWindowsMemoryIntegrated":false,
            "direct3DIntegrated":false,"gtaVTested":false]
    }
    private static func failure(_ code: String) -> RuntimeFailure {
        .init("INTERPRETER",code,"memory-check","The original memory interpreter check could not complete.")
    }
}
#endif
