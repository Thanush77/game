// SPDX-License-Identifier: GPL-2.0-or-later
import SwiftUI
import Foundation
import CryptoKit
import Darwin

@main struct ChildProcessProbeApp: App {
    var body: some Scene { WindowGroup { ChildProcessProbeView() } }
}
private struct ChildProcessProbeView: View {
    @State private var running = false
    @State private var status = "Ready"
    @State private var details = "Original Wine parent–child test; no GTA or startup-time qualification"
    var body: some View {
        VStack(spacing: 12) {
            Text("Windows child-process test").font(.title)
            Text(status).font(.headline)
            ScrollView { Text(details).font(.system(.caption, design: .monospaced)).frame(maxWidth: .infinity, alignment: .leading) }
            Button("Run again") { run() }.disabled(running).buttonStyle(.borderedProminent)
        }.padding().task { run() }
    }
    private func run() {
        guard !running else { return }
        running = true
        status = "Running original Windows parent and child"
        Task { @MainActor in
            let result = await Task.detached(priority: .userInitiated) { ChildProcessRunner.execute() }.value
            status = result.0; details = result.1; running = false
        }
    }
}
private enum ChildProcessRunner {
    static func execute() -> (String, String) {
        let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let output = documents.appendingPathComponent("child-process-check.json")
        let raw = documents.appendingPathComponent("child-process-runtime.json")
        let began = ProcessInfo.processInfo.systemUptime
        var report: [String: Any] = [
            "schemaVersion": 1, "runID": UUID().uuidString, "status": "RUNNING",
            "scope": "PHYSICAL IPHONE: original Wine CreateProcess, suspended child, rights, wait and exit",
            "hardwareModel": String(cString: pc_probe_hardware()),
            "osVersion": ProcessInfo.processInfo.operatingSystemVersionString,
            "debuggerState": pc_probe_debugger_attached(), "debuggerPreparationRequested": false,
            "cpuJitEnabled": false, "hostExecutableAllocationRequested": false, "networkRequested": false,
            "gtaVTested": false, "offlineDisconnectedTested": false, "standaloneGta60SecondsQualified": false
        ]
        func save() {
            report["recordedAt"] = ISO8601DateFormatter().string(from: Date())
            if let data = try? JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys]) {
                try? data.write(to: output, options: .atomic)
            }
        }
        save()
        do {
            guard pc_probe_debugger_attached() == 0,
                  let root = Bundle.main.url(forResource: "child-root", withExtension: nil),
                  let nls = Bundle.main.url(forResource: "nls", withExtension: nil) else {
                throw NSError(domain: "Child process preconditions", code: 1)
            }
            let expected = try JSONSerialization.jsonObject(with: Data(contentsOf: root.appendingPathComponent("child-expected.json"))) as? [String: String]
            guard let expected, !expected.isEmpty else { throw NSError(domain: "Fixture manifest", code: 2) }
            for (name, hash) in expected {
                let data = try Data(contentsOf: root.appendingPathComponent(name))
                guard SHA256.hash(data: data).map({ String(format: "%02x", $0) }).joined() == hash else {
                    throw NSError(domain: "Child fixture hash", code: 3)
                }
            }
            let strings = ["probe", root.path, nls.path, raw.path]
            let pointers: [UnsafeMutablePointer<CChar>?] = strings.map { $0.withCString { Darwin.strdup($0) } }
            var arguments = pointers
            let code = arguments.withUnsafeMutableBufferPointer { pc_child_process_probe(Int32($0.count), $0.baseAddress) }
            for pointer in pointers { Darwin.free(pointer) }
            guard code == 0 else { throw NSError(domain: "Child process harness", code: Int(code)) }
            let result = try JSONSerialization.jsonObject(with: Data(contentsOf: raw)) as? [String: Any] ?? [:]
            let detached = pc_probe_debugger_attached() == 0
            let passed = result["passed"] as? Bool == true && result["originalWineCreateProcessTested"] as? Bool == true &&
                result["nativeSandboxChildLoaderTested"] as? Bool == true && result["physicalIPhoneTested"] as? Bool == true && detached
            report["result"] = result; report["passed"] = passed
            report["status"] = passed ? "PASS — original Wine child processes" : "FAILED"
            report["inputSHA256"] = expected
        } catch {
            report["passed"] = false; report["status"] = "FAILED"; report["error"] = String(describing: error)
        }
        report["runMilliseconds"] = (ProcessInfo.processInfo.systemUptime - began) * 1000
        report["debuggerStateAfter"] = pc_probe_debugger_attached()
        save()
        return (report["status"] as? String ?? "FAILED", (try? String(contentsOf: output, encoding: .utf8)) ?? "No saved result")
    }
}
