// Native diagnostic only. This is not HALLOW's Play backend.
import SwiftUI
import UIKit
import CryptoKit

@main
struct jsnowCPUProbe: App {
    var body: some Scene { WindowGroup { CPUView() } }
}

private struct CPUView: View {
    @State private var title = "jsnow runtime prototype"
    @State private var detail = "Checking native runtime integration"
    @State private var started = false

    var body: some View {
        VStack(spacing: 18) {
            Text(title).font(.title2.bold())
            Text(detail).multilineTextAlignment(.center)
            Text("Runtime component only · no game or FPS qualification").font(.footnote)
        }
        .padding(28).frame(maxWidth: .infinity, maxHeight: .infinity)
        .task {
            guard !started else { return }; started = true
            UIApplication.shared.isIdleTimerDisabled = true
            let message = await Task.detached(priority: .userInitiated) { checkCPU() }.value
            title = message.0; detail = message.1
            UIApplication.shared.isIdleTimerDisabled = false
        }
    }
}

private func checkCPU() -> (String, String) {
    let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    let reportURL = docs.appendingPathComponent("jsnow-cpu-result.json")
    let rowsURL = docs.appendingPathComponent("jsnow-cpu-cases.jsonl")
    let build = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown"
    var report: [String: Any] = ["buildID": build, "engine": "jsnow", "stage": "preparing",
        "passed": false, "guestJITCompiled": false, "androidBooted": false,
        "windowsProcessQualified": false, "gameplayQualified": false, "fpsQualified": false]
    func save() {
        if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys, .prettyPrinted]) {
            try? data.write(to: reportURL, options: .atomic)
        }
    }
    save()
    do {
        let configURL = Bundle.main.bundleURL.appendingPathComponent("cpu-config.json")
        let config = try JSONSerialization.jsonObject(with: Data(contentsOf: configURL)) as? [String: Any]
        let image = Bundle.main.bundleURL.appendingPathComponent("original-wine-image.bin")
        guard let config, let crc = config["crcEntry"] as? UInt32,
              let compare = config["compareEntry"] as? UInt32,
              let expected = config["imageSHA256"] as? String else { throw ProbeError.configuration }
        let imageHash = SHA256.hash(data: try Data(contentsOf: image)).map { String(format: "%02x", $0) }.joined()
        guard imageHash == expected else { throw ProbeError.imageChanged }
        let windows = config["verification"] as? String == "windows"
        let fixture = Bundle.main.bundleURL.appendingPathComponent("authored-windows-tls.exe")
        if windows {
            let hash = SHA256.hash(data: try Data(contentsOf: fixture)).map { String(format: "%02x", $0) }.joined()
            guard hash == config["windowsFixtureSHA256"] as? String else { throw ProbeError.imageChanged }
        }
        report["verification"] = windows ? "authoredWindowsPE" : "cpu"
        let thermal = ProcessInfo.processInfo.thermalState.rawValue
        report["initialThermalState"] = thermal
        guard thermal < 2 else {
            report["stage"] = "waitingForCooling"; save()
            return ("Phone needs to cool", "Close and reopen this diagnostic after it cools.")
        }
        report["stage"] = "running"; report["debuggerBefore"] = Int(jn_cpu_debugger_state()); save()
        let start = Date()
        let status: Int32
        if windows {
            status = fixture.path.withCString { src in rowsURL.path.withCString { dst in jn_windows_verify(src, dst) }}
        } else {
            status = image.path.withCString { src in rowsURL.path.withCString { dst in jn_cpu_verify(src, crc, compare, dst) }}
        }
        report["elapsedMilliseconds"] = Date().timeIntervalSince(start) * 1000
        report["debuggerAfter"] = Int(jn_cpu_debugger_state())
        report["finalThermalState"] = ProcessInfo.processInfo.thermalState.rawValue
        report["returncode"] = status
        let text = try String(contentsOf: rowsURL, encoding: .utf8)
        let rows = try text.split(separator: "\n").map {
            try JSONSerialization.jsonObject(with: Data($0.utf8)) as? [String: Any] ?? [:]
        }
        let cases = rows.filter { $0["case"] is String }
        let summaries = rows.filter { $0["summary"] as? Bool == true }
        let passed = status == 0 && cases.count == (windows ? 18 : 15) && cases.allSatisfy { $0["passed"] as? Bool == true }
            && summaries.count == 1 && summaries[0]["failures"] as? Int == 0
            && report["debuggerBefore"] as? Int == 0 && report["debuggerAfter"] as? Int == 0
        report["passed"] = passed; report["cases"] = cases
        if passed && config["compareBackends"] as? Bool == true {
            report["stage"] = "comparingCPUBackends"; save()
            let comparisonURL = docs.appendingPathComponent("jsnow-cpu-comparison.json")
            let code = comparisonURL.path.withCString { jn_backend_compare($0) }
            report["comparisonReturncode"] = Int(code)
            report["comparisonPassed"] = code == 0
            report["debuggerAfter"] = Int(jn_cpu_debugger_state())
            report["finalThermalState"] = ProcessInfo.processInfo.thermalState.rawValue
        }
        report["stage"] = "finished"; save()
        return (passed ? (windows ? "jsnow Windows checks passed" : "jsnow CPU checks passed") : "jsnow checks failed",
                "\(cases.count) groups completed. This diagnostic has not launched GTA.")
    } catch {
        report["stage"] = "failed"; report["error"] = String(describing: error); save()
        return ("jsnow CPU check failed", String(describing: error))
    }
}

private enum ProbeError: Error { case configuration, imageChanged }
