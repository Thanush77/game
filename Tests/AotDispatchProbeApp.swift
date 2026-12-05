// Separate CPU validation only. No GTA loading-screen/gameplay claim.
import SwiftUI
import Foundation
import UIKit
import Darwin

@main struct AotDispatchProbeApp: App {
    var body: some Scene { WindowGroup { AotDispatchProbeView() } }
}
private struct AotDispatchProbeView: View {
    @Environment(\.scenePhase) private var phase
    @State private var started = false
    @State private var status = "Ready to check compiled CPU execution"
    var body: some View {
        VStack(spacing: 16) {
            Text("Compiled CPU test").font(.title)
            Text(status).font(.headline)
            Text("This checks CPU correctness and timing, not GTA startup.").font(.caption)
        }.padding().onAppear { UIApplication.shared.isIdleTimerDisabled = true }
            .task(id: phase) {
                guard phase == .active, !started else { return }
                started = true
                status = "Comparing compiled blocks with the interpreter"
                status = await Task.detached(priority: .userInitiated) { AotDispatchProbe.run() }.value
            }
    }
}
private enum AotDispatchProbe {
    static func run() -> String {
        let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let id = UUID().uuidString
        let result = folder.appendingPathComponent("aot-dispatch-\(id).json")
        let check = folder.appendingPathComponent("aot-dispatch-check.json")
        var info: utsname = utsname(); uname(&info)
        let machineBytes = MemoryLayout.size(ofValue: info.machine)
        let hardware = withUnsafePointer(to: &info.machine) {
            $0.withMemoryRebound(to: CChar.self, capacity: machineBytes) { String(cString: $0) }
        }
        var report: [String: Any] = ["runID": id, "scope": "PHYSICAL LIVE CPU ADAPTER TEST WITH AUTHORED INPUTS",
            "hardwareModel": hardware, "osVersion": ProcessInfo.processInfo.operatingSystemVersionString,
            "status": "RUNNING", "debuggerState": pc_aot_dispatch_debugger_attached(),
            "runtimeCodeGeneration": false, "debuggerPreparationRequested": false,
            "gtaLoadingScreenTested": false, "standaloneGta60SecondsQualified": false]
        func persist() {
            if let bytes = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys, .prettyPrinted]) {
                try? bytes.write(to: check, options: .atomic)
            }
        }
        persist()
        guard report["debuggerState"] as? Int32 == 0 else {
            report["status"] = "DEBUGGER_PRECONDITION_FAILED"; persist(); return "Detach the debugger before testing"
        }
        let began = ProcessInfo.processInfo.systemUptime
        let exitCode: Int32 = result.path.withCString { path in
            "aot-dispatch-check".withCString { name in
                var args: [UnsafeMutablePointer<CChar>?] = [UnsafeMutablePointer(mutating: name), UnsafeMutablePointer(mutating: path)]
                return args.withUnsafeMutableBufferPointer { pc_blink_aot_dispatch_test_main(2, $0.baseAddress) }
            }
        }
        report["runMilliseconds"] = (ProcessInfo.processInfo.systemUptime - began) * 1000
        report["debuggerStateAfter"] = pc_aot_dispatch_debugger_attached()
        report["exitCode"] = exitCode
        if let bytes = try? Data(contentsOf: result), let output = try? JSONSerialization.jsonObject(with: bytes) {
            report["cpuResult"] = output
        }
        let success = exitCode == 0 && report["debuggerStateAfter"] as? Int32 == 0
        report["status"] = success ? "CPU_ADAPTER_PASS" : "CPU_ADAPTER_FAILED"
        persist(); return success ? "CPU comparison passed" : "CPU comparison failed"
    }
}
