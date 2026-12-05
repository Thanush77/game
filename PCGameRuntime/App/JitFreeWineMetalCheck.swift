// SPDX-License-Identifier: GPL-2.0-or-later
#if PC_JIT_FREE_BRIDGE
import Foundation
import CryptoKit
import RuntimeCore

/// Original AMD64 Wine/DXMT wrappers reaching a real native Metal device.
/// Enumeration/lifetime only. This does not launch GTA or implement Direct3D.
enum JitFreeWineMetalCheck {
    static func runReport(output:URL, queueSubmission:Bool=false, libraryLoading:Bool=false,
                          computePipelines:Bool=false) throws -> Bool {
        var report:[String:Any]=["schemaVersion":1,"runID":UUID().uuidString,"status":"RUNNING",
            "scope":HostMetrics.testEnvironment,"hardwareModel":String(cString:pc_probe_hardware()),
            "osVersion":ProcessInfo.processInfo.operatingSystemVersionString,
            "debuggerState":pc_probe_debugger_attached(),"gtaVTested":false,"independentGTAStartupTested":false,
            "debuggerPreparationRequested":false,"networkRequested":false,"hostExecutableAllocationRequested":false]
        func persist() throws {
            report["recordedAt"]=ISO8601DateFormatter().string(from:Date())
            try JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys]).write(to:output,options:.atomic)
        }
        try persist()
        do {
            guard pc_probe_debugger_attached()==0 else { throw failure("METAL_DEBUGGER_ATTACHED") }
            let result=try run(queueSubmission:queueSubmission,libraryLoading:libraryLoading,computePipelines:computePipelines)
            report["wineMetal"]=result
            let passed=result["passed"] as? Bool==true
            report["passed"]=passed
            report["debuggerStateAfter"]=pc_probe_debugger_attached()
            report["status"]=passed ? (computePipelines ? "PASS — original Wine/DXMT Metal compute pipeline creation only" : libraryLoading ? "PASS — original Wine/DXMT Metal library loading only" : queueSubmission ? "PASS — original Wine/DXMT Metal command submission only" : "PASS — original Wine/DXMT Metal device enumeration only") : "FAILED"
            try persist();return passed
        } catch {
            report["passed"]=false;report["status"]="FAILED"
            report["errorCode"]=(error as? RuntimeFailure)?.code ?? "OS_\((error as NSError).code)"
            try? persist();throw error
        }
    }
    // Filled from reproducibly built, audited original DLLs, never a caller's
    // mutable manifest. Complete hashes pin the private NTDLL symbol offsets.
    static let hashes: [String: String] = [
        "ntdll.dll":"2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b",
        "kernelbase.dll":"acb4bdc3f3c66c1649499d266aab0999feb90c19bc0b828287815d5bceebc129",
        "kernel32.dll":"9945c365c703447cc283dc35afe9ae16bec80d67862f1368c984282e664519b5",
        "ucrtbase.dll":"045b3fb34e8293e40b9dc7dcd48c39cfebfb52345c0bb98239085fa97598aa52",
        "winemetal.dll":"57ad153bddba19a7afbcafb3ae0771db6266876fa72e9182c35d2873036cf2f1",
        "metal-main.exe":"28ad6f978197034926bde6412534994c369a95cf1634f7a9dfbb8c79625cb7a4"]
    static func run(folder explicit: URL? = nil, nlsFolder explicitNLS: URL? = nil,
                    provider explicitProvider: PCJitFreeMetalProvider? = nil,
                    queueSubmission:Bool=false,libraryLoading:Bool=false,computePipelines:Bool=false) throws -> [String: Any] {
        let libraryWorkload=libraryLoading || computePipelines
        guard !(queueSubmission && libraryWorkload),
              let folder=explicit ?? Bundle.main.url(forResource:computePipelines ? "jit-free-wine-compute" : libraryLoading ? "jit-free-wine-shader" : "jit-free-wine-metal",withExtension:nil),
              let nls=explicitNLS ?? Bundle.main.url(forResource:"nls",withExtension:nil),
              hashes.count==6 else { throw failure("METAL_FIXTURES_MISSING") }
        let provider: PCJitFreeMetalProvider
        if let explicitProvider { provider=explicitProvider }
        else {
            #if os(iOS)
            provider=pc_jf_metal_ios_provider()
            #else
            throw failure("METAL_HOST_PROVIDER_MISSING")
            #endif
        }
        var selectedHashes=hashes
        let mainName=computePipelines ? "metal-compute.exe" : libraryLoading ? "metal-shader.exe" : queueSubmission ? "metal-queue.exe" : "metal-main.exe"
        if queueSubmission {
            selectedHashes.removeValue(forKey:"metal-main.exe")
            selectedHashes[mainName]="e584bfbcd9e769fd9a59384eba05580acaef9b5e5fe43ddd9960b2a8dd72b24e"
        }
        if libraryLoading {
            selectedHashes.removeValue(forKey:"metal-main.exe")
            #if os(iOS)
            selectedHashes[mainName]="b3b3e0d2deb2cd85c6641a5bf9b688d975aaec2b333933707e71a711c21d7c73"
            #else
            selectedHashes[mainName]="c4bf5505f7ae3f349772b7d451578ac26a4c2c07269980e61dc9a231822d2cfc"
            #endif
        }
        if computePipelines {
            selectedHashes.removeValue(forKey:"metal-main.exe")
            #if os(iOS)
            selectedHashes[mainName]="ecd823897893ceb9f3c10624d514c55a9cb1c46c235e8958a967619ddcad0825"
            #else
            selectedHashes[mainName]="27f959657ce02ec841b22ece1d1b580bff6cf7ae85f6fce953528ff03c1496ca"
            #endif
        }
        var loaded=[String:Data]()
        for (name,hash) in selectedHashes {
            let data=try Data(contentsOf:folder.appendingPathComponent(name))
            guard digest(data)==hash else { throw failure("METAL_FIXTURE_HASH") }
            loaded[name]=data
        }
        let files=loaded
        var cases=[[String:Any]]()
        for base: UInt64 in [0x140000000,0x150000000,0x190000000] {
            let began=ProcessInfo.processInfo.systemUptime
            var limits=PEInterpreterModuleLimits(); limits.nativeGatesEnabled=false
            limits.preserveOriginalDelayLoadThunks=true
            let process=try PEInterpreterModules.prepare(mainName:mainName,mainLoadBase:base,limits:limits) { name in
                guard let data=files[name] else { throw failure("METAL_DEPENDENCY_"+name) }; return data
            }
            guard process.modules.map(\.name)==["ntdll.dll","kernelbase.dll","kernel32.dll","ucrtbase.dll","winemetal.dll",mainName],
                  process.mainIndex==5,
                  let metal=process.modules.firstIndex(where:{$0.name=="winemetal.dll"}),
                  process.modules.allSatisfy({$0.bindings.allSatisfy({$0.nativeClock==nil && $0.guestMemory==nil})})
            else { throw failure("METAL_LINK_PLAN") }
            let buffers=process.modules.map(JitFreeWineModuleCheck.OwnedModule.init), descriptors=buffers.map(\.descriptor)
            let context=try JitFreeWineProcessContext(moduleNames:process.modules.map(\.name),
                imagePath:"C:\\"+mainName,commandLine:mainName+" --offline",currentDirectory:"C:\\",
                environmentStrings:["PCGAME_MODE=offline"],nlsFolder:nls)
            let exports=try PEInterpreterExports.read(process.modules[process.mainIndex].image)
            func rva(_ name:String) throws -> Int {
                guard let item=exports.first(where:{$0.names.contains(name)}),case let .address(value)=item.target
                else { throw failure("METAL_EXPORT") }; return Int(value)
            }
            let original=process.modules[0].image.loadBase
            for (name,offset): (String,UInt64) in [("WineVersionInitialize",0x69a60),("WineAllocateModule",0x35f20),
                ("WineModuleHash",0x9e420),("WineKernel32Node",0x9e628),("WineNtdllNode",0x9e640)] {
                buffers[process.mainIndex].image.storeBytes(of:(original+offset).littleEndian,toByteOffset:try rva(name),as:UInt64.self)
            }
            let ntdllExports=try PEInterpreterExports.read(process.modules[0].image)
            guard let dispatcher=ntdllExports.first(where:{$0.names.contains("__wine_unix_call_dispatcher")}),
                  case let .address(dispatcherRVA)=dispatcher.target,dispatcherRVA==0x9cb80
            else { throw failure("METAL_DISPATCHER_EXPORT") }
            let bootstrap=base+UInt64(try rva("ProcessBootstrap"))
            var nativeProvider=provider
            guard let bridge=pc_jf_metal_create(&nativeProvider,PC_JF_METAL_MODULE_TOKEN,128) else { throw failure("METAL_BRIDGE_ALLOCATION") }
            if queueSubmission && pc_jf_metal_enable_command_submission(bridge) != 1 {
                pc_jf_metal_destroy(bridge,nil)
                throw failure("METAL_QUEUE_ENABLE")
            }
            if libraryWorkload && pc_jf_metal_enable_library_loading(bridge) != 1 {
                pc_jf_metal_destroy(bridge,nil)
                throw failure("METAL_LIBRARY_ENABLE")
            }
            if computePipelines && pc_jf_metal_enable_compute_pipelines(bridge) != 1 {
                pc_jf_metal_destroy(bridge,nil)
                throw failure("METAL_COMPUTE_ENABLE")
            }
            context.config.bootstrap_entry=bootstrap
            context.config.metal_bridge=bridge
            context.config.metal_module_base=process.modules[metal].image.loadBase
            context.config.unix_dispatcher_rva=dispatcherRVA
            // Real native shader compilation can exceed the older two-second
            // enumeration budget on its first call. Keep this explicit probe
            // bounded and report its actual duration; normal defaults stay put.
            if computePipelines { context.config.execution_timeout_ms=10000 }
            var result=PCJitFreeResult()
            descriptors.withUnsafeBufferPointer { p in
                pc_jit_free_wine_run_process(p.baseAddress,p.count,process.mainIndex,&context.config,&result)
            }
            var before=PCJitFreeMetalStats(),after=PCJitFreeMetalStats()
            pc_jf_metal_stats(bridge,&before)
            pc_jf_metal_destroy(bridge,&after)
            context.config.metal_bridge=nil
            let checks=buffers[process.mainIndex].word(try rva("MetalChecks"),size:4)
            let queryChecks=buffers[process.mainIndex].word(try rva("MetalQueryChecks"),size:4)
            let devices=buffers[process.mainIndex].word(try rva("MetalDeviceCount"),size:8)
            let array=buffers[process.mainIndex].word(try rva("MetalArrayHandle"),size:8)
            let device=buffers[process.mainIndex].word(try rva("MetalDeviceHandle"),size:8)
            let queueChecks=queueSubmission ? buffers[process.mainIndex].word(try rva("QueueChecks"),size:4) : 0
            let queuePolls=queueSubmission ? buffers[process.mainIndex].word(try rva("QueuePolls"),size:4) : 0
            let queueStatus=queueSubmission ? buffers[process.mainIndex].word(try rva("QueueStatus"),size:4) : 0
            let shaderChecks=libraryWorkload ? buffers[process.mainIndex].word(try rva("ShaderChecks"),size:4) : 0
            let shaderError=libraryWorkload ? buffers[process.mainIndex].word(try rva("ShaderError"),size:4) : 0
            let computeChecks=computePipelines ? buffers[process.mainIndex].word(try rva("ComputeChecks"),size:4) : 0
            let computeError=computePipelines ? buffers[process.mainIndex].word(try rva("ComputeError"),size:4) : 0
            let computeHandle=computePipelines ? buffers[process.mainIndex].word(try rva("ComputePipelineHandle"),size:8) : 0
            let operations=computePipelines ? 25 : libraryLoading ? 19 : queueSubmission ? 16+queuePolls : 7
            let passed=result.status==0 && result.engine_error==0 && result.returned==1 && result.return_value==0 &&
                result.mapped_modules==6 && result.process_bootstrap_calls==1 && result.process_bootstrap_value==0 &&
                result.failed_module==UInt32.max && after.native_calls==(computePipelines ? 31 : libraryLoading ? 25 : queueSubmission ? 22+queuePolls : 10) &&
                result.dll_attach_calls==5 && result.dll_detach_calls==5 && result.unix_library_bindings==3 &&
                result.unix_library_calls==operations && result.fault_instruction_pointer==0 && result.fault_address==0 &&
                checks==31 && queryChecks==15 && devices>0 && devices<=128 && array>>56==0x4d && device>>56==0x4d &&
                before.total_calls==operations && before.copy_calls==((queueSubmission || libraryWorkload) ? 2 : 1) && before.array_count_calls==((queueSubmission || libraryWorkload) ? 2 : 1) &&
                before.array_item_calls==((queueSubmission || libraryWorkload) ? 3 : 2) && before.retain_calls==(computePipelines ? 3 : 1) && before.release_calls==(computePipelines ? 10 : libraryLoading ? 7 : queueSubmission ? 5 : 2) &&
                (!libraryWorkload || (shaderChecks==63 && shaderError==0 && before.dispatch_data_calls==1 &&
                    before.library_create_calls==1 && before.function_create_calls==2 && before.native_library_errors==0 && before.library_data_bytes==0)) &&
                (!computePipelines || (computeChecks==511 && computeError==0 && computeHandle>>56==0x4d &&
                    before.compute_pipeline_create_calls==1 && before.native_compute_pipeline_errors==0)) &&
                (!queueSubmission || (queueChecks==31 && queuePolls>0 && queuePolls<=3000 && queueStatus==4)) &&
                before.queue_create_calls==(queueSubmission ? 1 : 0) && before.command_buffer_calls==(queueSubmission ? 1 : 0) &&
                before.commit_calls==(queueSubmission ? 1 : 0) && before.status_calls==queuePolls && before.queue_budget_failures==0 &&
                before.live_handles==0 && before.native_references==0 &&
                after.provider_failures==0 && after.rejected_handles==0 && after.rejected_codes==0 &&
                after.rejected_pointers==0 && after.cleanup_failures==0 && after.native_references==0 && after.live_handles==0
            cases.append(["passed":passed,"mainLoadBase":base,"metalLoadBase":process.modules[metal].image.loadBase,
                "ucrtTLSIndex":buffers[3].word(0xc9740,size:4),"ucrtLocale":buffers[3].word(0xc8af0,size:8),
                "moduleOrder":process.modules.map(\.name),"metalChecks":checks,"deviceCount":devices,
                "metalQueryChecks":queryChecks,
                "queueSubmissionTested":queueSubmission,"queueChecks":queueChecks,"queuePolls":queuePolls,"queueStatus":queueStatus,
                "libraryLoadingTested":libraryWorkload,"shaderChecks":shaderChecks,"shaderError":shaderError,
                "computePipelineCreationTested":computePipelines,"computeChecks":computeChecks,"computeError":computeError,
                "computePipelineHandle":computeHandle,"computePipelinesCreated":before.compute_pipeline_create_calls,
                "nativeComputePipelineErrors":before.native_compute_pipeline_errors,
                "dispatchDataCalls":before.dispatch_data_calls,"librariesCreated":before.library_create_calls,
                "functionsCreated":before.function_create_calls,"nativeLibraryErrors":before.native_library_errors,
                "libraryDataBytesAfterCleanup":after.library_data_bytes,
                "queueCreateCalls":before.queue_create_calls,"commandBufferCalls":before.command_buffer_calls,
                "commitCalls":before.commit_calls,"statusCalls":before.status_calls,"queueBudgetFailures":before.queue_budget_failures,
                "adapterStatus":result.status,"engineError":result.engine_error,"returned":result.returned != 0,
                "returnValue":result.return_value,"failedModule":result.failed_module,"bootstrapValue":result.process_bootstrap_value,
                "mappedModules":result.mapped_modules,"bootstrapCalls":result.process_bootstrap_calls,
                "unixLibraryBindings":result.unix_library_bindings,"unixLibraryCalls":result.unix_library_calls,
                "unixUnimplementedCalls":result.unix_unimplemented_calls,
                "ntUnimplementedCalls":result.nt_unimplemented_calls,"lastNtSyscall":result.last_nt_syscall,"lastNtStatus":result.last_nt_status,
                "faultInstructionPointer":result.fault_instruction_pointer,"faultAddress":result.fault_address,
                "dllAttachCalls":result.dll_attach_calls,"dllDetachCalls":result.dll_detach_calls,
                "nativeCalls":after.native_calls,"providerFailures":after.provider_failures,"cleanupFailures":after.cleanup_failures,
                "nativeReferences":after.native_references,"liveHandles":after.live_handles,
                "prepareAndRunMilliseconds":(ProcessInfo.processInfo.systemUptime-began)*1000])
            withExtendedLifetime(buffers) {}
        }
        let passed=cases.allSatisfy({$0["passed"] as? Bool==true})
        return ["passed":passed,"cases":cases,
                "originalWineDXMTWrappersExecuted":passed,
                "nativeMetalEnumerationIntegrated":passed && explicitProvider==nil,
                "nativeProvider":explicitProvider==nil ? "signed original DXMT iOS table" : "caller-supplied; hardware provenance requires harness evidence",
                "hostExecutableAllocationRequested":false,"direct3DIntegrated":false,"graphicsRenderingTested":false,
                "windowsThreadsIntegrated":false,"gtaVTested":false,"independentGTAStartupTested":false,
                "ucrtDelayImportsResolved":false,
                "nativeCommandSubmissionTested":queueSubmission && passed,
                "nativeLibraryLoadingTested":libraryWorkload && passed,
                "nativeComputePipelineCreationTested":computePipelines && passed,"gpuDispatchTested":false,
                "moduleSHA256":selectedHashes]
    }
    private static func digest(_ data:Data) -> String { SHA256.hash(data:data).map {String(format:"%02x",$0)}.joined() }
    private static func failure(_ code:String) -> RuntimeFailure {
        .init("INTERPRETER",code,"wine-metal","The original Windows Metal device workload could not complete.")
    }
}
#endif
