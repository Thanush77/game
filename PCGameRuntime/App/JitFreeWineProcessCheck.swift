// SPDX-License-Identifier: GPL-2.0-or-later
#if PC_JIT_FREE_BRIDGE
import Foundation
import CryptoKit
import RuntimeCore

// Real Wine DLL initialization and an original Windows client, interpreted
// entirely as data. Not a complete Windows environment or a GTA backend.
enum JitFreeWineProcessCheck {
    static let hashes=["process-main.exe":"cb7f625faebcedbd04b1294d44bd80c9a18b27b602a788e490a137baaeb61d92",
        "ntdll.dll":"2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b",
        "kernelbase.dll":"acb4bdc3f3c66c1649499d266aab0999feb90c19bc0b828287815d5bceebc129",
        "kernel32.dll":"9945c365c703447cc283dc35afe9ae16bec80d67862f1368c984282e664519b5"]

    static func run(folder explicit: URL? = nil,nlsFolder explicitNls: URL? = nil) throws -> [String:Any] {
        guard let folder=explicit ?? Bundle.main.url(forResource:"jit-free-wine-process",withExtension:nil),
              let nls=explicitNls ?? Bundle.main.url(forResource:"nls",withExtension:nil) else {
            throw failure("PROCESS_FIXTURES_MISSING")
        }
        var files=[String:Data]()
        for (name,hash) in hashes {
            let data=try Data(contentsOf:folder.appendingPathComponent(name))
            guard SHA256.hash(data:data).map({ String(format:"%02x",$0) }).joined()==hash else {
                throw failure("PROCESS_FIXTURE_HASH")
            }
            files[name]=data
        }
        let source=files
        var cases=[[String:Any]]()
        for base: UInt64 in [0x140000000,0x150000000,0x174000000] {
            let began=ProcessInfo.processInfo.systemUptime
            var limits=PEInterpreterModuleLimits(); limits.nativeGatesEnabled=false
            let process=try PEInterpreterModules.prepare(mainName:"process-main.exe",mainLoadBase:base,limits:limits) { name in
                guard let data=source[name] else { throw failure("PROCESS_DEPENDENCY") }
                return data
            }
            guard process.modules.map(\.name)==["ntdll.dll","kernelbase.dll","kernel32.dll","process-main.exe"],
                  process.mainIndex==3,process.modules.allSatisfy({ module in
                      module.bindings.allSatisfy({ $0.nativeClock==nil && $0.guestMemory==nil })
                  }) else { throw failure("PROCESS_LINK_PLAN") }
            let buffers=process.modules.map(JitFreeWineModuleCheck.OwnedModule.init)
            let descriptors=buffers.map(\.descriptor)
            let context=try JitFreeWineProcessContext(moduleNames:process.modules.map(\.name),
                imagePath:"C:\\pcg\\process-main.exe",commandLine:"process-main.exe --offline",
                currentDirectory:"C:\\pcg\\",environmentStrings:["PCGAME_MODE=offline"],nlsFolder:nls)
            let main=process.modules[process.mainIndex]
            let exports=try PEInterpreterExports.read(main.image)
            func exportRVA(_ name: String) throws -> UInt32 {
                guard let item=exports.first(where:{ $0.names.contains(name) }),case let .address(rva)=item.target else {
                    throw failure("PROCESS_EXPORT")
                }
                return rva
            }
            context.config.bootstrap_entry=base+UInt64(try exportRVA("ProcessBootstrap"))
            var result=PCJitFreeResult()
            descriptors.withUnsafeBufferPointer { p in
                pc_jit_free_wine_run_process(p.baseAddress,p.count,process.mainIndex,&context.config,&result)
            }
            let checks=buffers[process.mainIndex].word(Int(try exportRVA("ProcessChecks")),size:4)
            let heap=buffers[process.mainIndex].word(Int(try exportRVA("ProcessHeapAddress")),size:8)
            let passed=result.status==0 && result.engine_error==0 && result.returned==1 && result.return_value==0 &&
                result.failed_module==UInt32.max && result.dll_attach_calls==3 && result.dll_detach_calls==3 &&
                result.process_bootstrap_calls==1 && result.process_bootstrap_value==0 && checks==31 && heap>0 &&
                result.fault_instruction_pointer==0 && result.fault_address==0 && result.fault_access_type==0
            cases.append(["passed":passed,"mainLoadBase":base,"moduleOrder":process.modules.map(\.name),
                "moduleBases":process.modules.map { $0.image.loadBase },
                "moduleRelocatedFields":process.modules.map { $0.image.relocatedFields },
                "allImportsUseRealWineDLLs":true,"adapterStatus":result.status,"engineError":result.engine_error,
                "failedModule":result.failed_module,"returned":result.returned != 0,"returnValue":result.return_value,
                "dllAttachCalls":result.dll_attach_calls,"dllDetachCalls":result.dll_detach_calls,
                "bootstrapCalls":result.process_bootstrap_calls,"bootstrapValue":result.process_bootstrap_value,
                "processChecks":checks,"processHeapAddress":heap,"ntSyscallCalls":result.nt_syscall_calls,
                "ntUnimplementedCalls":result.nt_unimplemented_calls,"lastNtSyscall":result.last_nt_syscall,
                "faultInstructionPointer":result.fault_instruction_pointer,"faultAddress":result.fault_address,
                "faultAccessType":result.fault_access_type,"peakGuestReservedBytes":result.peak_guest_reserved_bytes,
                "outstandingGuestReservedBytes":result.outstanding_guest_reserved_bytes,
                "prepareAndRunMilliseconds":(ProcessInfo.processInfo.systemUptime-began)*1000])
            withExtendedLifetime((buffers,context)) {}
        }
        return ["passed":cases.allSatisfy({ $0["passed"] as? Bool==true }),"cases":cases,
            "fixtureSHA256":hashes,"nlsSHA256":Dictionary(uniqueKeysWithValues:JitFreeWineProcessContext.resources.map { ($0.name,$0.hash) }),
            "scope":"Original Windows client with real Wine DLL initialization, process metadata, NLS and heap only",
            "unsupportedNTServicesRemain":true,"fullWindowsProcessesIntegrated":false,"direct3DIntegrated":false,
            "hostExecutableAllocationRequested":false,"gtaVTested":false]
    }
    private static func failure(_ code:String)->RuntimeFailure {
        .init("INTERPRETER",code,"process-check","The Windows interpreter startup check could not complete.")
    }
}
#endif
