// SPDX-License-Identifier: GPL-2.0-or-later
#if PC_JIT_FREE_BRIDGE
import Foundation
import CryptoKit
import RuntimeCore

// Original Windows reads and mapped views through real kernel32/kernelbase/ntdll.
// The supplied C: root is read-only. This is not a GTA or full Wine backend.
enum JitFreeWineFileCheck {
    static let hashes=["file-main.exe":"3a34f7bb6a01059b161ff7bf78856cc11d6d7be384364beafe7d18c2512025ee",
        "assets/image.dll":"8dad6ec811fc8771d0ef7272a38e8667eb218d66b7dc111c3a6163f65bb094af",
        "assets/sample.bin":"15e2b0d3c33891ebb0f1ef609ec419420c20e320ce94c65fbc8c3312448eb225",
        "assets/旅行🎮.bin":"15e2b0d3c33891ebb0f1ef609ec419420c20e320ce94c65fbc8c3312448eb225"]
    static func run(folder explicit:URL?=nil,dllFolder explicitDLLs:URL?=nil,nlsFolder explicitNls:URL?=nil) throws -> [String:Any] {
        guard let folder=explicit ?? Bundle.main.url(forResource:"jit-free-wine-files",withExtension:nil),
              let dllFolder=explicitDLLs ?? Bundle.main.url(forResource:"jit-free-wine-process",withExtension:nil),
              let nls=explicitNls ?? Bundle.main.url(forResource:"nls",withExtension:nil) else { throw failure("FILE_FIXTURES_MISSING") }
        var files=[String:Data]()
        for (name,hash) in hashes {
            let data=try Data(contentsOf:folder.appendingPathComponent(name))
            guard digest(data)==hash else { throw failure("FILE_FIXTURE_HASH") }
            if name.hasSuffix(".exe") { files[name]=data }
        }
        let dllHashes=JitFreeWineProcessCheck.hashes.filter { $0.key.hasSuffix(".dll") }
        for (name,hash) in dllHashes {
            let data=try Data(contentsOf:dllFolder.appendingPathComponent(name))
            guard digest(data)==hash else { throw failure("FILE_WINE_HASH") };files[name]=data
        }
        let source=files;var cases=[[String:Any]]()
        let expectedImageSize=try PEInspector.inspect(data:Data(contentsOf:folder.appendingPathComponent("assets/image.dll"))).imageSize
        for base:UInt64 in [0x140000000,0x150000000,0x174000000] {
            let began=ProcessInfo.processInfo.systemUptime
            var limits=PEInterpreterModuleLimits();limits.nativeGatesEnabled=false
            let process=try PEInterpreterModules.prepare(mainName:"file-main.exe",mainLoadBase:base,limits:limits) { name in
                guard let data=source[name] else { throw failure("FILE_DEPENDENCY") };return data
            }
            guard process.modules.map(\.name)==["ntdll.dll","kernelbase.dll","kernel32.dll","file-main.exe"],
                  process.mainIndex==3,process.modules.allSatisfy({ $0.bindings.allSatisfy({ $0.nativeClock==nil && $0.guestMemory==nil }) })
            else { throw failure("FILE_LINK_PLAN") }
            let buffers=process.modules.map(JitFreeWineModuleCheck.OwnedModule.init),descriptors=buffers.map(\.descriptor)
            let context=try JitFreeWineProcessContext(moduleNames:process.modules.map(\.name),
                imagePath:"C:\\file-main.exe",commandLine:"file-main.exe --offline",currentDirectory:"C:\\",
                environmentStrings:["PCGAME_MODE=offline"],nlsFolder:nls,fileRoot:folder.appendingPathComponent("assets",isDirectory:true))
            let exports=try PEInterpreterExports.read(process.modules[process.mainIndex].image)
            func exportRVA(_ name:String) throws -> UInt32 {
                guard let item=exports.first(where:{ $0.names.contains(name) }),case let .address(rva)=item.target
                else { throw failure("FILE_EXPORT") };return rva
            }
            // version_init is an internal function in this exact pinned DLL.
            // Its COFF symbol/RVA is checked when generating the fixture; the
            // entire DLL hash is checked above. Execute its real body so that
            // GetVersion sees initialized Wine state, without patching that state.
            let versionAddress=process.modules[0].image.loadBase+0x69a60
            buffers[process.mainIndex].image.storeBytes(of:versionAddress.littleEndian,
                toByteOffset:Int(try exportRVA("WineVersionInitialize")),as:UInt64.self)
            context.config.bootstrap_entry=base+UInt64(try exportRVA("ProcessBootstrap"))
            var result=PCJitFreeResult()
            descriptors.withUnsafeBufferPointer { p in
                pc_jit_free_wine_run_process(p.baseAddress,p.count,process.mainIndex,&context.config,&result)
            }
            let checks=buffers[process.mainIndex].word(Int(try exportRVA("FileChecks")),size:4)
            let sectionChecks=buffers[process.mainIndex].word(Int(try exportRVA("SectionChecks")),size:4)
            let imageChecks=buffers[process.mainIndex].word(Int(try exportRVA("ImageChecks")),size:4)
            let imageSize=buffers[process.mainIndex].word(Int(try exportRVA("ImageMappedSize")),size:4)
            let passed=result.status==0 && result.engine_error==0 && result.returned==1 && result.return_value==0 &&
                result.failed_module==UInt32.max && result.dll_attach_calls==3 && result.dll_detach_calls==3 &&
                result.process_bootstrap_calls==1 && result.process_bootstrap_value==0 && checks==63 &&
                result.file_opens==5 && result.file_closes==5 && result.file_bytes_read==14 && result.outstanding_file_handles==0 &&
                sectionChecks==255 && result.section_creates==2 && result.section_closes==2 &&
                result.section_maps==4 && result.section_unmaps==4 && result.section_bytes_loaded==18 &&
                result.outstanding_section_handles==0 && result.outstanding_section_views==0 &&
                imageChecks==511 && imageSize==UInt64(expectedImageSize) && result.image_sections_created==1 &&
                result.image_views_mapped==2 && result.image_information_queries==1 &&
                result.peak_guest_mapped_bytes==max(8192,2*UInt64(expectedImageSize)) &&
                result.file_api_calls>=16 && result.fault_instruction_pointer==0 && result.fault_address==0 && result.fault_access_type==0
            cases.append(["passed":passed,"mainLoadBase":base,"moduleOrder":process.modules.map(\.name),
                "moduleBases":process.modules.map { $0.image.loadBase },"moduleRelocatedFields":process.modules.map { $0.image.relocatedFields },
                "allImportsUseRealWineDLLs":true,"adapterStatus":result.status,"engineError":result.engine_error,
                "failedModule":result.failed_module,"returned":result.returned != 0,"returnValue":result.return_value,
                "dllAttachCalls":result.dll_attach_calls,"dllDetachCalls":result.dll_detach_calls,
                "bootstrapCalls":result.process_bootstrap_calls,"bootstrapValue":result.process_bootstrap_value,"fileChecks":checks,
                "fileAPICalls":result.file_api_calls,"fileOpens":result.file_opens,"fileCloses":result.file_closes,
                "fileBytesRead":result.file_bytes_read,"outstandingFileHandles":result.outstanding_file_handles,
                "sectionChecks":sectionChecks,"sectionAPICalls":result.section_api_calls,
                "sectionCreates":result.section_creates,"sectionCloses":result.section_closes,
                "sectionMaps":result.section_maps,"sectionUnmaps":result.section_unmaps,
                "sectionBytesLoaded":result.section_bytes_loaded,"peakGuestMappedBytes":result.peak_guest_mapped_bytes,
                "outstandingSectionHandles":result.outstanding_section_handles,"outstandingSectionViews":result.outstanding_section_views,
                "imageChecks":imageChecks,"imageMappedSize":imageSize,"imageSectionsCreated":result.image_sections_created,
                "imageViewsMapped":result.image_views_mapped,"imageInformationQueries":result.image_information_queries,
                "ntSyscallCalls":result.nt_syscall_calls,"ntUnimplementedCalls":result.nt_unimplemented_calls,
                "lastNtSyscall":result.last_nt_syscall,"lastNtStatus":result.last_nt_status,"faultInstructionPointer":result.fault_instruction_pointer,
                "faultAddress":result.fault_address,"faultAccessType":result.fault_access_type,
                "prepareAndRunMilliseconds":(ProcessInfo.processInfo.systemUptime-began)*1000])
            withExtendedLifetime((buffers,context)) {}
        }
        return ["passed":cases.allSatisfy({ $0["passed"] as? Bool==true }),"cases":cases,
            "fixtureSHA256":hashes,"wineDLLSHA256":dllHashes,"wineVersionInitRVA":0x69a60,
            "readOnlyLocalDrive":true,"asynchronousIOIntegrated":false,
            "fileBackedViewsIntegrated":true,"privateCopyViewsIntegrated":true,"imageSectionsIntegrated":true,
            "dynamicWineLoaderIntegrated":false,"loaderImportsAndRelocationsIntegrated":false,
            "sharedWritableViewsIntegrated":false,"externalFileMutationCoherenceIntegrated":false,
            "scope":"Original Win32 reads, mapped data and AMD64 image mappings through actual Wine DLLs; complete dynamic loading is not integrated",
            "unsupportedNTServicesRemain":true,"fullWindowsProcessesIntegrated":false,"direct3DIntegrated":false,
            "hostExecutableAllocationRequested":false,"gtaVTested":false]
    }
    private static func digest(_ data:Data)->String { SHA256.hash(data:data).map { String(format:"%02x",$0) }.joined() }
    private static func failure(_ code:String)->RuntimeFailure {
        .init("INTERPRETER",code,"file-check","The Windows interpreter file check could not complete.")
    }
}
#endif
