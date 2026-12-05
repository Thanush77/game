import SwiftUI
import Foundation
import UIKit

@main struct AndroidArm64ProbeApp: App {
    var body: some Scene { WindowGroup { AndroidArm64ProbeView() } }
}
private struct AndroidArm64ProbeView: View {
    @State private var started = false
    @State private var status = "Preparing ARM64 process experiment"
    @State private var details = "This tests the CPU foundation. Android and Winlator are not running yet."
    var body: some View {
        VStack(spacing: 16) {
            Text("ARM64 Runtime Experiment").font(.title)
            Text(status).font(.headline)
            ScrollView { Text(details).font(.system(.caption, design: .monospaced)) }
        }.padding().task {
            guard !started else { return }; started = true
            UIApplication.shared.isIdleTimerDisabled = true
            let build = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown"
            let result = await Task.detached(priority: .userInitiated) { runProbe(build: build) }.value
            status = result.0; details = result.1
            UIApplication.shared.isIdleTimerDisabled = false
        }
    }
}
private func runProbe(build: String) -> (String, String) {
    let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    let raw = folder.appendingPathComponent("android-arm64-raw.json")
    let result = folder.appendingPathComponent("android-arm64-result.json")
    let before = pc_android_arm64_debugger_state()
    let code = before == 0 ? raw.path.withCString { pc_android_arm64_probe_path($0) } : -1
    let after = pc_android_arm64_debugger_state()
    var report: [String: Any] = [:]
    if code >= 0, let data = try? Data(contentsOf: raw),
       let parsed = try? JSONSerialization.jsonObject(with: data) as? [String: Any] { report = parsed }
    let passed = code == 0 && report["passed"] as? Bool == true && before == 0 && after == 0
    report["passed"] = passed; report["probeBuild"] = build; report["physicalIPhoneTested"] = true
    report["debuggerBefore"] = before; report["debuggerAfter"] = after
    report["nativeJITSetupRequested"] = false; report["networkRequested"] = false
    report["HALLOWModified"] = false; report["osVersion"] = ProcessInfo.processInfo.operatingSystemVersionString
    report["recordedAt"] = ISO8601DateFormatter().string(from: Date())
    report["probeExitCode"] = code
    let data = (try? JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys])) ?? Data()
    try? data.write(to: result, options: .atomic)
    return (passed ? "ARM64 CPU cases passed" : "ARM64 CPU experiment failed",
            String(data: data, encoding: .utf8) ?? "Result unavailable")
}
