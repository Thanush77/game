// SPDX-License-Identifier: GPL-2.0-or-later
#if PC_JIT_FREE_BRIDGE
import Foundation
import CryptoKit
import RuntimeCore

enum JitFreeWineTLSCheck {
    // Original fixture only: static TLS for one module/context, not a Wine
    // thread scheduler, arbitrary DLL loader or interpreted GTA execution.
    static func run() throws -> [String: Any] {
        guard let url = Bundle.main.url(forResource: "jit-free-tls-x64", withExtension: "exe") else {
            throw failure("TLS_FIXTURE_MISSING")
        }
        let binary = try Data(contentsOf: url)
        let hash = SHA256.hash(data: binary).map { String(format: "%02x", $0) }.joined()
        guard hash == "b34e1533acd883920ca5f89522cd1be6cdc5b5782335e4bad37fe4b58be34f61" else {
            throw failure("TLS_FIXTURE_HASH")
        }
        var cases: [[String: Any]] = []
        for (base, slot, reason) in [(UInt64(0x140000000), UInt32(0), UInt32(1)),
                                    (0x150000000, 17, 1), (0x130000000, 7, 2)] {
            let mapped = try PEInterpreterImageLoader.prepare(data: binary, loadBase: base)
            guard let metadata = mapped.tls, metadata.templateBytes == 16, metadata.zeroFillBytes == 16,
                  metadata.alignment == 16, metadata.indexRVA == 0x2040,
                  metadata.callbackRVAs == [0x1100], mapped.relocationEntries == 5 else {
                throw failure("TLS_METADATA")
            }
            let functions: [String: UInt32] = ["NtQueryPerformanceCounter": 1, "NtQuerySystemTime": 2]
            guard mapped.report.imports.count == 2,
                  Set(mapped.report.imports.map(\.symbol)) == Set(functions.keys),
                  mapped.report.imports.allSatisfy({ $0.library.lowercased() == "ntdll.dll" && !$0.delayed && $0.ordinal == nil }) else {
                throw failure("TLS_IMPORTS")
            }
            let imports = mapped.report.imports.map {
                PCJitFreeImport(iat_rva: $0.iatRVA, function: functions[$0.symbol]!)
            }
            let sections = mapped.report.sections.map { section in
                let flags = section.characteristics
                let permission: UInt32 = (flags & 0x40000000 != 0 ? 1 : 0) |
                    (flags & 0x80000000 != 0 ? 2 : 0) | (flags & 0x20000000 != 0 ? 4 : 0)
                return PCJitFreeSection(offset: section.virtualAddress,
                    size: (max(section.virtualSize, section.rawSize)+4095) & ~4095,
                    protection: permission)
            }.filter { $0.size > 0 }
            var image = mapped.bytes
            var result = PCJitFreeResult()
            let started = ProcessInfo.processInfo.systemUptime
            metadata.callbackRVAs.withUnsafeBufferPointer { callbacks in
                var tls = PCJitFreeTLS(template_rva: metadata.templateRVA, template_bytes: metadata.templateBytes,
                    zero_fill_bytes: metadata.zeroFillBytes, index_rva: metadata.indexRVA!,
                    slot_index: slot, callback_reason: reason, callback_rvas: callbacks.baseAddress,
                    callback_count: callbacks.count)
                image.withUnsafeMutableBytes { bytes in
                    imports.withUnsafeBufferPointer { imports in
                        sections.withUnsafeBufferPointer { sections in
                            pc_jit_free_wine_run_with_tls(bytes.bindMemory(to: UInt8.self).baseAddress,
                                bytes.count, mapped.loadBase, mapped.report.entryPointRVA,
                                imports.baseAddress, imports.count, sections.baseAddress, sections.count, &tls, &result)
                        }
                    }
                }
            }
            func word(_ offset: Int) -> UInt64 {
                image.withUnsafeBytes { UInt64(littleEndian: $0.loadUnaligned(fromByteOffset: offset, as: UInt64.self)) }
            }
            func dword(_ offset: Int) -> UInt32 {
                image.withUnsafeBytes { UInt32(littleEndian: $0.loadUnaligned(fromByteOffset: offset, as: UInt32.self)) }
            }
            let expectedTime = (Date().timeIntervalSince1970+11_644_473_600)*10_000_000
            let clocksValid = word(0x2000) > 0 && word(0x2010) >= word(0x2000) && word(0x2008) == 10_000_000 &&
                word(0x2018) > 0 && word(0x2020) >= word(0x2018) && abs(Double(word(0x2020))-expectedTime) < 50_000_000
            let tlsValid = result.tls_initialized == 1 && result.tls_bytes == 32 && result.tls_slot == slot &&
                result.tls_callbacks_executed == 1 && result.tls_detach_callbacks_executed == 1 &&
                word(0x2028) == 42 && word(0x2030) == 8 && word(0x2038) == 0x5566778899aabbcc &&
                dword(0x2040) == slot && word(0x2048) == base && dword(0x2050) == reason &&
                dword(0x2054) == 1 && dword(0x2058) == 1 && word(0x2060) == 0 &&
                dword(0x2068) == (reason == 1 ? 0 : 3) && dword(0x206c) == 1 && dword(0x2070) == 42 &&
                word(0x4100) == 7 && word(0x4108) == 0x5566778899aabbcc && word(0x4110) == 0
            let passed = result.status == 0 && result.returned == 1 && result.return_value == 0 &&
                result.counter_calls == 2 && result.system_time_calls == 2 && result.rejected_pointers == 0 &&
                tlsValid && clocksValid
            cases.append(["loadBase": base, "slot": slot, "attachReason": reason,
                "passed": passed, "adapterStatus": result.status, "engineError": result.engine_error,
                "returned": result.returned != 0, "returnValue": result.return_value,
                "tlsValuesValidated": tlsValid, "clockValuesValidated": clocksValid,
                "attachCallbacks": result.tls_callbacks_executed, "detachCallbacks": result.tls_detach_callbacks_executed,
                "counterCalls": result.counter_calls, "systemTimeCalls": result.system_time_calls,
                "relocatedFields": mapped.relocatedFields,
                "executionMilliseconds": (ProcessInfo.processInfo.systemUptime-started)*1000])
        }
        return ["passed": cases.allSatisfy { $0["passed"] as? Bool == true }, "cases": cases,
            "fixtureSHA256": hash, "scope": "Original static TLS, callback ABI and relocation fixture only",
            "fullWindowsThreadsIntegrated": false, "gtaVTested": false]
    }

    private static func failure(_ code: String) -> RuntimeFailure {
        RuntimeFailure("INTERPRETER", code, "tls-bridge", "Original static TLS bridge check could not complete.")
    }
}
#endif
