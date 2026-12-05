// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation
import RuntimeCore

protocol IndependentWindowsSink: AnyObject {
    func present(width: UInt32, height: UInt32, stride: UInt32, data: Data) -> Bool
    func pollInput() -> PCIWMessage?
    func console(_ data: Data) -> Bool
}

private final class IndependentWindowsCallbacks {
    let sink: IndependentWindowsSink
    init(_ sink: IndependentWindowsSink) { self.sink = sink }
}

enum IndependentWindowsSession {
    static func run(executable: Data, sink: IndependentWindowsSink,
                    loadBase: UInt64? = nil, milliseconds: UInt32 = 10_000) throws -> [String: Any] {
        let started = ProcessInfo.processInfo.systemUptime
        let prepared = try PEWindowsLauncher.prepare(data: executable, loadBase: loadBase)
        let prepareMilliseconds = (ProcessInfo.processInfo.systemUptime - started) * 1000
        let sections = prepared.image.report.sections.map { section -> PCIWSection in
            var permissions: UInt32 = 0
            if section.characteristics & 0x40000000 != 0 { permissions |= 1 }
            if section.characteristics & 0x80000000 != 0 { permissions |= 2 }
            if section.characteristics & 0x20000000 != 0 { permissions |= 4 }
            let size = (max(section.virtualSize, section.rawSize) + 4095) & ~UInt32(4095)
            return PCIWSection(offset: section.virtualAddress, size: size, protection: permissions)
        }.filter { $0.size != 0 }
        let imports = prepared.bindings.map {
            PCIWImport(iat_rva: $0.iatRVA, function: $0.function.rawValue)
        }
        let callbacks = IndependentWindowsCallbacks(sink)
        let retained = Unmanaged.passRetained(callbacks)
        defer { retained.release() }
        var provider = PCIWProvider(context: retained.toOpaque(), present: { context, width, height, stride, bytes, count in
            guard let context, let bytes, count > 0, count <= 32 * 1024 * 1024 else { return 0 }
            let owner = Unmanaged<IndependentWindowsCallbacks>.fromOpaque(context).takeUnretainedValue()
            return owner.sink.present(width: width, height: height, stride: stride,
                                      data: Data(bytes: bytes, count: count)) ? 1 : 0
        }, poll_input: { context, destination in
            guard let context, let destination else { return -1 }
            let owner = Unmanaged<IndependentWindowsCallbacks>.fromOpaque(context).takeUnretainedValue()
            guard let message = owner.sink.pollInput() else { return 0 }
            destination.pointee = message
            return 1
        }, console_write: { context, bytes, count in
            guard let context, let bytes, count <= 65_536 else { return 0 }
            let owner = Unmanaged<IndependentWindowsCallbacks>.fromOpaque(context).takeUnretainedValue()
            return owner.sink.console(Data(bytes: bytes, count: count)) ? 1 : 0
        })
        var options = PCIWOptions(instruction_limit: 500_000_000, wall_limit_ms: milliseconds)
        var result = PCIWResult()
        let status = prepared.image.bytes.withUnsafeBytes { bytes in
            sections.withUnsafeBufferPointer { sectionPointer in
                imports.withUnsafeBufferPointer { importPointer in
                    let tlsCallbacks = prepared.image.tls?.callbackRVAs ?? []
                    return tlsCallbacks.withUnsafeBufferPointer { tlsPointer in
                        var tls = PCIWStaticTLS(template_rva: prepared.image.tls?.templateRVA ?? 0,
                            template_bytes: prepared.image.tls?.templateBytes ?? 0,
                            zero_fill_bytes: prepared.image.tls?.zeroFillBytes ?? 0,
                            index_rva: prepared.image.tls?.indexRVA ?? 0,
                            alignment: prepared.image.tls?.alignment ?? 16,
                            callback_rvas: tlsPointer.baseAddress, callback_count: tlsPointer.count)
                        return withUnsafePointer(to: &tls) { tlsAddress in
                            var image = PCIWImage(bytes: bytes.baseAddress?.assumingMemoryBound(to: UInt8.self),
                                size: bytes.count, base: prepared.image.loadBase,
                                entry_rva: prepared.image.report.entryPointRVA,
                                sections: sectionPointer.baseAddress, section_count: sectionPointer.count,
                                imports: importPointer.baseAddress, import_count: importPointer.count,
                                static_tls: prepared.image.tls == nil ? nil : tlsAddress)
                            return pc_independent_windows_run(&image, &provider, &options, &result)
                        }
                    }
                }
            }
        }
        return [
            "schemaVersion": result.schema_version,
            "status": status, "exitCode": result.exit_code,
            "engineError": result.engine_error, "lastAPI": result.last_api,
            "lastError": result.last_error, "apiCalls": result.api_calls,
            "frames": result.frames, "callbacks": result.callbacks,
            "faultAddress": String(result.fault_address, radix: 16),
            "faultPC": String(result.fault_pc, radix: 16),
            "prepareMilliseconds": prepareMilliseconds,
            "runMilliseconds": Double(result.elapsed_us) / 1000,
            "firstAcceptedFrameMilliseconds": Double(result.first_frame_us) / 1000,
            "prepareToFirstAcceptedFrameMilliseconds": result.first_frame_us == 0 ? NSNull() :
                prepareMilliseconds + Double(result.first_frame_us) / 1000,
            "nativeGuestExecutablePages": result.native_guest_executable_pages,
            "threadsCreated": result.threads_created, "threadsExited": result.threads_exited,
            "threadSwitches": result.thread_switches, "waitCompletions": result.wait_completions,
            "waitTimeouts": result.wait_timeouts,
            "staticTLSInitializations": result.tls_initializations, "staticTLSCallbacks": result.tls_callbacks,
            "wineUsed": false, "fexUsed": false, "requiresDebuggerPreparation": false,
            "gtaVTested": false,
            "scope": "Independent Windows prototype: one EXE and bounded Win32/GDI APIs"
        ]
    }
}
