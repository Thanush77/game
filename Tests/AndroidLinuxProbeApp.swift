import SwiftUI
import Foundation
import UIKit

@main struct AndroidLinuxProbeApp: App {
    var body: some Scene { WindowGroup { AndroidLinuxProbeView() } }
}

private struct AndroidLinuxProbeView: View {
    @State private var started = false
    @State private var status = "Preparing Winlator CPU experiment"
    @State private var details = "Authored x86 programs through real Box64. This is not Android or GTA."
    var body: some View {
        VStack(spacing: 16) {
            Text("Winlator CPU Experiment").font(.title)
            Text(status).font(.headline)
            ScrollView { Text(details).font(.system(.caption, design: .monospaced)) }
        }.padding().task {
            guard !started else { return }; started = true
            UIApplication.shared.isIdleTimerDisabled = true
            let build = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown"
            let root = Bundle.main.bundleURL.appendingPathComponent("LinuxRoot").path
            let result = await Task.detached(priority: .userInitiated) {
                runLinuxProbe(build: build, root: root)
            }.value
            status = result.0; details = result.1
            UIApplication.shared.isIdleTimerDisabled = false
        }
    }
}

private func runLinuxProbe(build: String, root bundledRoot: String) -> (String, String) {
    let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    var cases: [[String: Any]] = []
    let before = pc_android_linux_debugger_state()
    let start = Date()
    // iOS installation normalizes resource permissions. Guest ELF files are
    // data for our interpreter, so restore their original Linux permissions
    // in the diagnostic's own data directory, never the signed app bundle.
    let preparedRoot = folder.appendingPathComponent("WinlatorCPURoot", isDirectory: true)
    var setupError = ""
    var bundledModes: [String: Int] = [:]
    do {
        let metadata = try Data(contentsOf: Bundle.main.bundleURL.appendingPathComponent("guest-modes.json"))
        guard let modes = try JSONSerialization.jsonObject(with: metadata) as? [String: Int] else {
            throw CocoaError(.fileReadCorruptFile)
        }
        let caseData = try Data(contentsOf: Bundle.main.bundleURL.appendingPathComponent("process-cases.json"))
        guard let decoded = try JSONSerialization.jsonObject(with: caseData) as? [[String: Any]], !decoded.isEmpty else {
            throw CocoaError(.fileReadCorruptFile)
        }
        cases = decoded
        if FileManager.default.fileExists(atPath: preparedRoot.path) {
            try FileManager.default.removeItem(at: preparedRoot)
        }
        try FileManager.default.copyItem(at: URL(fileURLWithPath: bundledRoot), to: preparedRoot)
        for (relative, mode) in modes {
            guard !relative.hasPrefix("/"), !relative.split(separator: "/").contains(".."), mode >= 0, mode <= 0o777 else {
                throw CocoaError(.fileReadCorruptFile)
            }
            let original = URL(fileURLWithPath: bundledRoot).appendingPathComponent(relative)
            bundledModes[relative] = (try FileManager.default.attributesOfItem(atPath: original.path)[.posixPermissions] as? NSNumber)?.intValue
            try FileManager.default.setAttributes([.posixPermissions: mode], ofItemAtPath: preparedRoot.appendingPathComponent(relative).path)
        }
    } catch { setupError = String(describing: error) }
    let preparationMs = Date().timeIntervalSince(start) * 1000
    let root = preparedRoot.path
    var results: [[String: Any]] = []
    for specification in cases {
        let name = specification["name"] as? String ?? "invalid"
        let program = specification["program"] as? String ?? ""
        let arguments = specification["arguments"] as? [String] ?? []
        let raw = folder.appendingPathComponent("winlator-" + name + ".json")
        try? FileManager.default.removeItem(at: raw)
        let storage = arguments.map { strdup($0)! }
        let pointers = storage.map { Optional(UnsafePointer<CChar>($0)) }
        let code: Int32 = before == 0 && setupError.isEmpty ? root.withCString { rootPointer in
            program.withCString { programPointer in
                raw.path.withCString { reportPointer in
                    pointers.withUnsafeBufferPointer { argumentsPointer in
                        pc_android_linux_process_argv(rootPointer, programPointer, UInt32(arguments.count), argumentsPointer.baseAddress, reportPointer)
                    }
                }
            }
        } : -1
        storage.forEach { free($0) }
        var report: [String: Any] = [:]
        if let data = try? Data(contentsOf: raw),
           let parsed = try? JSONSerialization.jsonObject(with: data) as? [String: Any] { report = parsed }
        let output = report["output"] as? String ?? ""
        let completed = specification["expectedCompleted"] as? Bool == true
        var passed = code == (completed ? 0 : 1) && report["completed"] as? Bool == completed
        if let suffix = specification["outputSuffix"] as? String { passed = passed && output.hasSuffix(suffix) }
        if let contains = specification["outputContains"] as? String { passed = passed && output.contains(contains) }
        if let contains = specification["errorContains"] as? String { passed = passed && (report["error"] as? String ?? "").contains(contains) }
        if let expected = specification["expectedCPUError"] as? Int { passed = passed && report["cpuError"] as? Int == expected }
        if let threads = specification["minimumThreads"] as? Int { passed = passed && (report["threadsCreated"] as? Int ?? 0) >= threads }
        if specification["requiresMemorySignal"] as? Bool == true {
            passed = passed && (report["memorySignalsDelivered"] as? Int ?? 0) > 0 && (report["signalReturns"] as? Int ?? 0) > 0
        }
        report["name"] = name; report["program"] = program; report["passed"] = passed; report["probeExitCode"] = code
        results.append(report)
    }
    let after = pc_android_linux_debugger_state()
    let passed = !results.isEmpty && setupError.isEmpty && results.allSatisfy { $0["passed"] as? Bool == true } && before == 0 && after == 0
    let winePassed = results.contains { $0["name"] as? String == "wine-version" && $0["passed"] as? Bool == true }
    let report: [String: Any] = [
        "scope": "Physical iPhone: unchanged Winlator Box64 and authored x86 Linux programs",
        "passed": passed, "probeBuild": build, "physicalIPhoneTested": true,
        "debuggerBefore": before, "debuggerAfter": after,
        "nativeJITSetupRequested": false, "networkRequested": false,
        "HALLOWModified": false, "androidBooted": false, "wineExecuted": winePassed,
        "wineVersionQueryOnly": true, "windowsProgramExecuted": false,
        "guestGPUAccelerationTested": false, "gameplayQualified": false, "fpsQualified": false,
        "winlatorCPUComponentExecuted": results.filter { $0["program"] as? String == "/usr/local/bin/box64" }.allSatisfy { $0["completed"] as? Bool == true },
        "elapsedMs": Date().timeIntervalSince(start) * 1000, "cases": results,
        "preparationMs": preparationMs, "setupError": setupError, "bundledModes": bundledModes,
        "osVersion": ProcessInfo.processInfo.operatingSystemVersionString,
        "recordedAt": ISO8601DateFormatter().string(from: Date())
    ]
    let data = (try? JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys])) ?? Data()
    try? data.write(to: folder.appendingPathComponent("winlator-userland-result.json"), options: .atomic)
    let lines = results.map { row in
        "\(row["name"] ?? "?"): \(row["passed"] as? Bool == true ? "PASS" : "FAIL")  \(row["elapsedMs"] ?? "?") ms\n\(row["error"] ?? "")"
    }.joined(separator: "\n")
    return (passed ? "Box64 CPU cases passed" : "Box64 CPU experiment failed",
            lines + "\n\nAndroid, graphics and game execution remain untested on this backend.")
}
