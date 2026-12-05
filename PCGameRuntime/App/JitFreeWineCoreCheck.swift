// SPDX-License-Identifier: GPL-2.0-or-later
#if PC_JIT_FREE_BRIDGE
import Foundation
import CryptoKit
import RuntimeCore

// Executes the real compiled Wine DLL, including its DLL entry point.
// This is bounded library integration, not a complete Windows process or GTA.
enum JitFreeWineCoreCheck {
    static func run(folder explicitFolder: URL? = nil) throws -> [String:Any] {
        guard let folder=explicitFolder ?? Bundle.main.url(forResource:"jit-free-wine-core",withExtension:nil) else {
            throw RuntimeFailure("PE","WINE_CORE_MISSING","interpreter-core","Wine core test files are missing.")
        }
        let hashes=["wine-core-main.exe":"faa90d62c314236454ccd141e53ead2f9e37bb550cd5f92ea137a51744379e38",
                    "nt-memory-main.exe":"6d32e41a765f7f55c483aa93c01eaaddd6d5423da8127766f12738189dbdfcda",
                    "ntdll.dll":"2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b"]
        var files=[String:Data]()
        for (name,hash) in hashes {
            let data=try Data(contentsOf:folder.appendingPathComponent(name))
            guard SHA256.hash(data:data).map({ String(format:"%02x",$0) }).joined()==hash else {
                throw RuntimeFailure("PE","WINE_CORE_HASH","interpreter-core","Wine core test files do not match the reviewed build.")
            }
            files[name]=data
        }
        let source=files
        var cases=[[String:Any]]()
        // The third base collides with NTDLL's preferred base and relocates it.
        for mainName in ["wine-core-main.exe","nt-memory-main.exe"] {
          for base: UInt64 in [0x140000000,0x150000000,0x170000000] {
            let began=ProcessInfo.processInfo.systemUptime
            let process=try PEInterpreterModules.prepare(mainName:mainName,mainLoadBase:base) { name in
                guard let data=source[name] else {
                    throw RuntimeFailure("PE","WINE_CORE_DEPENDENCY","interpreter-core","A Wine core dependency is unavailable.")
                }
                return data
            }
            guard process.modules.map(\.name)==["ntdll.dll",mainName],
                  process.mainIndex==1,process.modules[1].bindings.count==3,
                  process.modules[1].bindings.allSatisfy({ $0.nativeClock==nil && $0.guestMemory==nil }) else {
                throw RuntimeFailure("PE","WINE_CORE_LINK","interpreter-core","Wine exports were not linked to the real DLL.")
            }
            let buffers=process.modules.map(JitFreeWineModuleCheck.OwnedModule.init)
            let descriptors=buffers.map(\.descriptor)
            var result=PCJitFreeResult()
            descriptors.withUnsafeBufferPointer { modules in
                pc_jit_free_wine_run_modules(modules.baseAddress,modules.count,process.mainIndex,&result)
            }
            let main=buffers[process.mainIndex]
            let memory=mainName=="nt-memory-main.exe"
            let outputs: Bool
            if memory {
                outputs=main.word(0x2000,size:8)==0 && main.word(0x2008,size:8)==4096 &&
                    main.word(0x2010,size:4)==4 && main.word(0x2018,size:4)==42 &&
                    main.word(0x2020,size:8)>0 && main.word(0x2028,size:8)==10000000 &&
                    main.word(0x2030,size:8)>0 && result.nt_syscall_calls==7 &&
                    result.nt_unimplemented_calls==1 && result.counter_calls==1 && result.system_time_calls==1 &&
                    result.memory_allocations==1 && result.memory_releases==1 &&
                    result.peak_guest_reserved_bytes==8192 && result.outstanding_guest_reserved_bytes==0
            } else {
                outputs=main.word(0x2000,size:4)==0xcbf43926 && main.word(0x2008,size:8)==4 &&
                    main.word(0x2010,size:2)==14 && main.word(0x2012,size:2)==16 &&
                    main.word(0x2018,size:8)==base+0x2120 && result.nt_syscall_calls==0
            }
            let passed=result.status==0 && result.returned==1 && result.return_value==0 &&
                result.mapped_modules==2 && result.dll_attach_calls==1 && result.dll_detach_calls==1 &&
                result.failed_module==UInt32.max && outputs
            cases.append(["passed":passed,"workload":mainName,"mainLoadBase":base,"wineLoadBase":process.modules[0].image.loadBase,
                "wineRelocatedFields":process.modules[0].image.relocatedFields,
                "adapterStatus":result.status,"engineError":result.engine_error,"failedModule":result.failed_module,
                "faultInstructionPointer":result.fault_instruction_pointer,"faultAddress":result.fault_address,
                "faultAccessType":result.fault_access_type,"returned":result.returned != 0,
                "returnValue":result.return_value,"dllAttachCalls":result.dll_attach_calls,
                "dllDetachCalls":result.dll_detach_calls,"outputsValidated":outputs,
                "ntSyscallCalls":result.nt_syscall_calls,"ntUnimplementedCalls":result.nt_unimplemented_calls,
                "lastNtSyscall":result.last_nt_syscall,"counterCalls":result.counter_calls,
                "systemTimeCalls":result.system_time_calls,"memoryAllocations":result.memory_allocations,
                "memoryReleases":result.memory_releases,"peakGuestReservedBytes":result.peak_guest_reserved_bytes,
                "outstandingGuestReservedBytes":result.outstanding_guest_reserved_bytes,
                "prepareAndRunMilliseconds":(ProcessInfo.processInfo.systemUptime-began)*1000])
            withExtendedLifetime(buffers) {}
          }
        }
        return ["passed":cases.allSatisfy({ $0["passed"] as? Bool==true }),"cases":cases,
            "fixtureSHA256":hashes,"scope":"Real x64 Wine NTDLL attach/exports/PRIVATE NT memory/detach through TCI only",
            "hostExecutableAllocationRequested":false,"fullWindowsProcessesIntegrated":false,
            "direct3DIntegrated":false,"gtaVTested":false]
    }
}
#endif
