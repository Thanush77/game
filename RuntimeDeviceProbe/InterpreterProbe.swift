// SPDX-License-Identifier: GPL-2.0-or-later
import SwiftUI
import CryptoKit
import RuntimeCore

final class InterpreterProbeModel: ObservableObject {
    @Published var summary = "INTERPRETER NOT TESTED"
    @Published var reportURL: URL?
    private var started = false

    func runIfRequested() {
        guard !started, CommandLine.arguments.contains("--run-x64-interpreter-probe") else { return }
        started = true
        run()
    }

    func run() {
        let runID = UUID().uuidString
        let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let url = documents.appendingPathComponent("interpreter-probe-\(runID).json")
        var record: [String: Any] = [
            "schemaVersion": 1, "runID": runID, "scope": HostMetrics.testEnvironment,
            "hardwareModel": String(cString: pc_probe_hardware()),
            "architecture": HostMetrics.architecture,
            "osVersion": ProcessInfo.processInfo.operatingSystemVersionString,
            "engine": "Unicorn TCI", "engineCommit": "e3f075a62742913bb734a55a474aec65c9e5745e",
            "debuggerState": Int(pc_probe_debugger_attached()),
            "method": "PE mapped as guest data; interpreter bytecode in RW memory; three bounded console API handlers",
            "wineIntegrated": false, "direct3DIntegrated": false, "gtaVTested": false,
            "status": "RUNNING", "stage": "loading original fixture"
        ]
        func persist() throws {
            record["recordedAt"] = ISO8601DateFormatter().string(from: Date())
            let data = try JSONSerialization.data(withJSONObject: record, options: [.prettyPrinted, .sortedKeys])
            try data.write(to: url, options: .atomic)
            try data.write(to: documents.appendingPathComponent("last-interpreter-probe.json"), options: .atomic)
            reportURL = url
        }
        do {
            try persist()
            guard let fixture = Bundle.main.url(forResource: "hello-x64", withExtension: "exe") else {
                throw RuntimeFailure("FIXTURE", "MISSING", "load", "Original fixture missing.")
            }
            let data = try Data(contentsOf: fixture)
            let hash = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
            guard hash == "b00f9cf21cfeb646000ad55e0e912a80f48bc615315b9f867942c10309403d1e" else {
                throw RuntimeFailure("FIXTURE", "HASH_MISMATCH", "load", "Only the reviewed original fixture is permitted.")
            }
            let mapped = try PEImageLoader.load(data: data)
            let names = ["GetStdHandle", "WriteFile", "ExitProcess"]
            guard mapped.report.imports.count == 3,
                  Set(mapped.report.imports.map(\.symbol)) == Set(names),
                  mapped.report.imports.allSatisfy({ $0.library.lowercased() == "kernel32.dll" && !$0.delayed && $0.ordinal == nil }) else {
                throw RuntimeFailure("ABI", "IMPORT_UNSUPPORTED", "load", "Only the fixture's console imports are supported.")
            }
            let iat = names.map { name in mapped.report.imports.first { $0.symbol == name }!.iatRVA }
            let sections = mapped.report.sections.map { section in
                let flags = section.characteristics
                let protection: UInt32 = (flags & 0x40000000 != 0 ? 1 : 0) |
                    (flags & 0x80000000 != 0 ? 2 : 0) | (flags & 0x20000000 != 0 ? 4 : 0)
                let size = (max(section.virtualSize, section.rawSize) + 4095) & ~4095
                return PCGuestSection(offset: section.virtualAddress, size: size, protection: protection)
            }.filter { $0.size > 0 }
            record["fixtureSHA256"] = hash
            record["stage"] = "interpreting x86-64"
            try persist()
            var result = PCInterpreterResult()
            let start = ProcessInfo.processInfo.systemUptime
            mapped.bytes.withUnsafeBytes { bytes in
                iat.withUnsafeBufferPointer { imports in
                    sections.withUnsafeBufferPointer { regions in
                        pc_interpret_console(bytes.bindMemory(to: UInt8.self).baseAddress,
                            bytes.count, mapped.report.imageBase, mapped.report.entryPointRVA,
                            imports.baseAddress, regions.baseAddress, regions.count, 8320, 8324, &result)
                    }
                }
            }
            let elapsed = (ProcessInfo.processInfo.systemUptime - start) * 1000
            let output = String(cString: pc_interpreter_output(&result))
            let pass = result.status == 0 && result.exit_code == 0 && result.computed == 42 &&
                result.written == 28 && result.calls == 3 && output == "PCGameRuntime x64 guest: 42\n"
            record["stage"] = "complete"
            record["status"] = pass ? "PASS — original x64 console fixture only" : "FAILED"
            record["passed"] = pass
            record["adapterStatus"] = result.status
            record["engineError"] = result.engine_error
            record["exitCode"] = result.exit_code
            record["computedResult"] = result.computed
            record["writtenBytes"] = result.written
            record["stdout"] = output
            record["consoleCallCount"] = result.calls
            record["instructionHookCount"] = result.instructions
            record["executionMilliseconds"] = elapsed
            try persist()
            summary = record["status"] as? String ?? "FAILED"
        } catch {
            record["status"] = "FAILED"
            record["errorCode"] = (error as? RuntimeFailure)?.code ?? "OS_\((error as NSError).code)"
            summary = "FAILED — \(record["errorCode"] ?? "unknown")"
            try? persist()
        }
    }
}
