// SPDX-License-Identifier: GPL-2.0-or-later
#if PC_JIT_FREE_BRIDGE
import Foundation
import CryptoKit
import RuntimeCore

// Opt-in conformance diagnostic. Normal PLAY continues using the installed
// Wine/FEX backend; this bounded interpreter has no full Windows scheduler,
// Direct3D implementation or game-launch support yet.
enum JitFreeWineModuleCheck {
    static func run() throws -> [String:Any] {
        guard let folder = Bundle.main.url(forResource:"jit-free-modules",withExtension:nil) else {
            throw failure("MODULE_FIXTURES_MISSING")
        }
        let hashes = ["module-main.exe":"03e62f66e859d01a59691bfb1facc03c9b91d64d28fa2d43168d660f0b40c73e",
                      "forward.dll":"5bbac5644e8c512a419b1d15c67f9485e0fc7ddef37c744f123e76238844ba65",
                      "math.dll":"c648fb0aa944787a7c2b05790789b41bdce3adba3cd64347bd0ee8e52e45adc5"]
        var source = [String:Data]()
        for (name,hash) in hashes {
            let binary = try Data(contentsOf:folder.appendingPathComponent(name))
            guard SHA256.hash(data:binary).map({ String(format:"%02x",$0) }).joined() == hash else {
                throw failure("MODULE_FIXTURE_HASH")
            }
            source[name] = binary
        }
        let files = source
        var cases: [[String:Any]] = []
        for base: UInt64 in [0x140000000,0x150000000,0x130000000] {
            let began = ProcessInfo.processInfo.systemUptime
            let process = try PEInterpreterModules.prepare(mainName:"MODULE-MAIN.EXE",mainLoadBase:base) { name in
                guard let binary = files[name] else { throw failure("UNEXPECTED_MODULE") }
                return binary
            }
            guard process.modules.map(\.name) == ["math.dll","forward.dll","module-main.exe"],
                  process.mainIndex == 2, process.mappedBytes == 3*0x6000,
                  process.modules[0].bindings.count == 1,
                  process.modules[0].bindings[0].nativeClock == .performanceCounter,
                  process.modules[2].bindings.count == 3 else { throw failure("MODULE_PLAN") }
            let buffers = process.modules.map(OwnedModule.init)
            let descriptors = buffers.map(\.descriptor)
            var result = PCJitFreeResult()
            descriptors.withUnsafeBufferPointer { modules in
                pc_jit_free_wine_run_modules(modules.baseAddress,modules.count,process.mainIndex,&result)
            }
            let elapsed = (ProcessInfo.processInfo.systemUptime-began)*1000
            let math = buffers[0]
            let initializationValid = math.word(0x2000,size:4) == 0 && math.word(0x2004,size:4) == 1 &&
                math.word(0x2008,size:4) == 1 && math.word(0x200c,size:4) == 42 && math.word(0x2010,size:8) > 0
            let passed = result.status == 0 && result.returned == 1 && result.return_value == 0 &&
                result.mapped_modules == 3 && result.dll_attach_calls == 1 && result.dll_detach_calls == 1 &&
                result.counter_calls == 2 && result.system_time_calls == 0 && result.rejected_pointers == 0 &&
                result.failed_module == UInt32.max && initializationValid
            cases.append(["loadBase":base,"passed":passed,"adapterStatus":result.status,
                "engineError":result.engine_error,"mappedModules":result.mapped_modules,
                "moduleOrder":process.modules.map(\.name),"dllAttachCalls":result.dll_attach_calls,
                "dllDetachCalls":result.dll_detach_calls,"counterCalls":result.counter_calls,
                "returned":result.returned != 0,"returnValue":result.return_value,
                "initializationValuesValidated":initializationValid,"prepareAndRunMilliseconds":elapsed])
            // Own all C pointers through the complete synchronous run/readback.
            withExtendedLifetime(buffers) {}
        }
        return ["passed":cases.allSatisfy { $0["passed"] as? Bool == true },"cases":cases,
            "fixtureSHA256":hashes,"scope":"Original x64 EXE/DLL linking and initialization workload only",
            "fullWindowsProcessesIntegrated":false,"direct3DIntegrated":false,"gtaVTested":false]
    }

    private final class Buffer<Element> {
        let pointer: UnsafeMutablePointer<Element>
        let count: Int
        init(_ values: [Element]) {
            count = values.count
            pointer = .allocate(capacity:max(count,1))
            if count > 0 { pointer.initialize(from:values,count:count) }
        }
        deinit { if count > 0 { pointer.deinitialize(count:count) }; pointer.deallocate() }
    }

    final class OwnedModule {
        let image: UnsafeMutableRawPointer
        private let sections: Buffer<PCJitFreeSection>
        private let imports: Buffer<PCJitFreeImport>
        private let callbacks: Buffer<UInt32>
        private let tls: UnsafeMutablePointer<PCJitFreeTLS>?
        let descriptor: PCJitFreeModule
        init(_ module: PEInterpreterModule) {
            // Ordinary heap DATA: these buffers are never mprotect'ed executable.
            image = .allocate(byteCount:module.image.bytes.count,alignment:4096)
            module.image.bytes.copyBytes(to:image.assumingMemoryBound(to:UInt8.self),count:module.image.bytes.count)
            sections = Buffer(module.image.report.sections.map { section in
                let flags = section.characteristics
                let permissions: UInt32 = (flags & 0x40000000 != 0 ? 1 : 0) |
                    (flags & 0x80000000 != 0 ? 2 : 0) | (flags & 0x20000000 != 0 ? 4 : 0)
                return PCJitFreeSection(offset:section.virtualAddress,
                    size:(max(section.virtualSize,section.rawSize)+4095) & ~4095,protection:permissions)
            }.filter { $0.size > 0 })
            imports = Buffer(module.bindings.compactMap { binding in
                (binding.nativeClock?.rawValue ?? binding.guestMemory?.rawValue).map {
                    PCJitFreeImport(iat_rva:binding.iatRVA,function:$0)
                }
            })
            callbacks = Buffer(module.image.tls?.callbackRVAs ?? [])
            if let metadata = module.image.tls, let slot = module.tlsSlot {
                tls = .allocate(capacity:1)
                tls!.initialize(to:PCJitFreeTLS(template_rva:metadata.templateRVA,template_bytes:metadata.templateBytes,
                    zero_fill_bytes:metadata.zeroFillBytes,index_rva:metadata.indexRVA ?? 0,slot_index:slot,
                    callback_reason:1,callback_rvas:callbacks.pointer,callback_count:callbacks.count))
            } else { tls = nil }
            descriptor = PCJitFreeModule(image:image.assumingMemoryBound(to:UInt8.self),length:module.image.bytes.count,
                base:module.image.loadBase,entry_rva:module.image.report.entryPointRVA,is_dll:module.image.isDLL ? 1 : 0,
                api_imports:imports.pointer,api_import_count:imports.count,sections:sections.pointer,
                section_count:sections.count,tls:tls.map { UnsafePointer($0) })
        }
        func word(_ offset: Int, size: Int) -> UInt64 {
            (0..<size).reduce(0) { $0 | UInt64(image.load(fromByteOffset:offset+$1,as:UInt8.self)) << ($1*8) }
        }
        deinit {
            if let tls { tls.deinitialize(count:1); tls.deallocate() }
            image.deallocate()
        }
    }

    private static func failure(_ code: String) -> RuntimeFailure {
        .init("INTERPRETER",code,"module-check","The original DLL interpreter check could not complete.")
    }
}
#endif
