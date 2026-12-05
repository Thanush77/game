// SPDX-License-Identifier: GPL-2.0-or-later
#if PC_JIT_FREE_BRIDGE
import Foundation
import CryptoKit
import RuntimeCore

enum JitFreeWineBridgeCheck {
    struct Outcome: Sendable {
        let passed: Bool
        let reportURL: URL
    }

    // Run off the UI thread. This diagnostic never starts the game runtime.
    static func run(output: URL) throws -> Outcome {
        let attached = pc_probe_debugger_attached()
        var record: [String: Any] = [
            "schemaVersion": 1, "runID": UUID().uuidString,
            "scope": HostMetrics.testEnvironment,
            "hardwareModel": String(cString: pc_probe_hardware()),
            "osVersion": ProcessInfo.processInfo.operatingSystemVersionString,
            "debuggerState": Int(attached), "status": "RUNNING",
            "engine": "Unicorn TCI",
            "engineCommit": "e3f075a62742913bb734a55a474aec65c9e5745e",
            "method": "Interpret x64 programs and real Wine DLL initialization as data; signed native Wine clocks, PRIVATE memory, process metadata, NLS and file-backed data views",
            "supportedImports": ["ntdll!NtQueryPerformanceCounter", "ntdll!NtQuerySystemTime"],
            "fullWineIntegrated": false, "direct3DIntegrated": false, "gtaVTested": false,
            "debuggerPreparationRequested": false, "networkRequested": false,
            "hostExecutableAllocationRequestedByBridge": false,
            "offlineConditionsAutomaticallyAttested": false
        ]
        func persist() throws {
            record["recordedAt"] = ISO8601DateFormatter().string(from: Date())
            let data = try JSONSerialization.data(withJSONObject: record, options: [.prettyPrinted, .sortedKeys])
            try data.write(to: output, options: .atomic)
        }
        try persist()
        do {
            guard attached == 0 else {
                throw RuntimeFailure("INTERPRETER", "DEBUGGER_STATE", "clock-bridge", "Run this diagnostic without a debugger attached.")
            }
            guard let url = Bundle.main.url(forResource: "jit-free-clocks-x64", withExtension: "exe") else {
                throw RuntimeFailure("INTERPRETER", "FIXTURE_MISSING", "clock-bridge", "Original clock fixture is missing.")
            }
            let binary = try Data(contentsOf: url)
            let hash = SHA256.hash(data: binary).map { String(format: "%02x", $0) }.joined()
            guard hash == "8f7c897706c68ce346df02bfa82450cb428b68fcab30a56925214c597d450ed0" else {
                throw RuntimeFailure("INTERPRETER", "FIXTURE_HASH", "clock-bridge", "Original clock fixture differs from the reviewed binary.")
            }
            let mapped = try PEImageLoader.load(data: binary)
            let functions: [String: UInt32] = ["NtQueryPerformanceCounter": 1, "NtQuerySystemTime": 2]
            guard mapped.report.imports.count == 2,
                  Set(mapped.report.imports.map(\.symbol)) == Set(functions.keys),
                  mapped.report.imports.allSatisfy({ $0.library.lowercased() == "ntdll.dll" && !$0.delayed && $0.ordinal == nil }) else {
                throw RuntimeFailure("INTERPRETER", "UNSUPPORTED_IMPORT", "clock-bridge", "The bridge supports only the two original NT clock imports.")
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
            let start = ProcessInfo.processInfo.systemUptime
            image.withUnsafeMutableBytes { bytes in
                imports.withUnsafeBufferPointer { imports in
                    sections.withUnsafeBufferPointer { sections in
                        pc_jit_free_wine_run(bytes.bindMemory(to: UInt8.self).baseAddress,
                            bytes.count, mapped.report.imageBase, mapped.report.entryPointRVA,
                            imports.baseAddress, imports.count, sections.baseAddress, sections.count, &result)
                    }
                }
            }
            let elapsed = (ProcessInfo.processInfo.systemUptime-start)*1000
            func word(_ offset: Int) -> UInt64 {
                image.withUnsafeBytes { UInt64(littleEndian: $0.loadUnaligned(fromByteOffset: offset, as: UInt64.self)) }
            }
            let firstCounter = word(0x2000), frequency = word(0x2008), secondCounter = word(0x2010)
            let firstTime = word(0x2018), secondTime = word(0x2020)
            let expectedTime = (Date().timeIntervalSince1970+11_644_473_600)*10_000_000
            let clocksValid = firstCounter > 0 && secondCounter >= firstCounter && frequency == 10_000_000 &&
                firstTime > 0 && secondTime >= firstTime && abs(Double(secondTime)-expectedTime) < 50_000_000
            let clockPassed = result.status == 0 && result.returned == 1 && result.return_value == 0 &&
                result.counter_calls == 2 && result.system_time_calls == 2 && result.rejected_pointers == 0 && clocksValid
            let tls = try JitFreeWineTLSCheck.run()
            let modules = try JitFreeWineModuleCheck.run()
            let memory = try JitFreeWineMemoryCheck.run()
            let wineCore = try JitFreeWineCoreCheck.run()
            let wineProcess = try JitFreeWineProcessCheck.run()
            let wineFiles = try JitFreeWineFileCheck.run()
            let wineLoader = try JitFreeWineLoaderCheck.run()
            let passed = clockPassed && (tls["passed"] as? Bool == true) && (modules["passed"] as? Bool == true) &&
                (memory["passed"] as? Bool == true) && (wineCore["passed"] as? Bool == true) &&
                (wineProcess["passed"] as? Bool == true) && (wineFiles["passed"] as? Bool == true) &&
                (wineLoader["passed"] as? Bool == true)
            record["staticTLS"] = tls
            record["moduleLinking"] = modules
            record["guestMemory"] = memory
            record["wineCore"] = wineCore
            record["wineProcess"] = wineProcess
            record["wineFiles"] = wineFiles
            record["wineLoader"] = wineLoader
            record["fixtureSHA256"] = hash
            record["status"] = passed ? "PASS — interpreter components and original Wine process/file/loader workloads only" : "FAILED"
            record["passed"] = passed
            record["adapterStatus"] = result.status
            record["engineError"] = result.engine_error
            record["returned"] = result.returned != 0
            record["returnValue"] = result.return_value
            record["counterCalls"] = result.counter_calls
            record["systemTimeCalls"] = result.system_time_calls
            record["rejectedPointers"] = result.rejected_pointers
            record["counterValues"] = [firstCounter, secondCounter]
            record["frequency"] = frequency
            record["systemTimeValues"] = [firstTime, secondTime]
            record["clockValuesValidated"] = clocksValid
            record["executionMilliseconds"] = elapsed
            try persist()
            return Outcome(passed: passed, reportURL: output)
        } catch {
            record["status"] = "FAILED"
            record["passed"] = false
            record["errorCode"] = (error as? RuntimeFailure)?.code ?? "OS_\((error as NSError).code)"
            try? persist()
            throw error
        }
    }
}
#endif
