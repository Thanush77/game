// SPDX-License-Identifier: GPL-2.0-or-later
// Separate internal integration test, never presented as a game launcher.
import SwiftUI
import Foundation
import Darwin

@main struct WineThreadsProbeApp: App {
    var body: some Scene { WindowGroup { WineThreadsProbeView() } }
}
private struct WineThreadsProbeView: View {
    @State private var summary="Ready to test Windows threads"
    @State private var running=false
    @State private var details="This test runs original Wine DLLs without debugger preparation. It does not launch GTA."
    var body: some View {
        VStack(spacing:16) {
            Text("Windows runtime test").font(.title)
            Text(summary).font(.headline)
            ScrollView { Text(details).font(.system(.caption,design:.monospaced)).textSelection(.enabled).frame(maxWidth:.infinity,alignment:.leading) }
            Button(running ? "Testing…" : "Run again") { start() }.disabled(running).buttonStyle(.borderedProminent)
        }.padding().task { start() }
    }
    private func start() {
        guard !running else{return}
        running=true;summary="Running real Wine worker threads and DLL loader"
        Task {
            let result=await Task.detached(priority:.userInitiated) { () -> (String,String) in
                let folder=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0]
                let output=folder.appendingPathComponent("jit-free-wine-thread-check.json")
                let began=ProcessInfo.processInfo.systemUptime
                var report:[String:Any]=["schemaVersion":1,"runID":UUID().uuidString,"status":"RUNNING",
                    "scope":"PHYSICAL IPHONE TEST","hardwareModel":String(cString:pc_probe_hardware()),
                    "osVersion":ProcessInfo.processInfo.operatingSystemVersionString,
                    "debuggerState":pc_probe_debugger_attached(),"debuggerPreparationRequested":false,
                    "hostExecutableAllocationRequested":false,"networkRequested":false,"gtaVTested":false,
                    "independentGTAStartupTested":false]
                func save() {
                    report["recordedAt"]=ISO8601DateFormatter().string(from:Date())
                    if let data=try? JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys]) {
                        try? data.write(to:output,options:.atomic)
                    }
                }
                save()
                do {
                    guard pc_probe_debugger_attached()==0 else{throw NSError(domain:"Debugger must be detached",code:1)}
                    let result=try JitFreeWineThreadCheck.run()
                    report["wineThreads"]=result
                    report["passed"]=result["passed"]
                    report["status"]=(result["passed"] as? Bool==true) ? "PASS — original Wine worker and loader test" : "FAILED"
                } catch { report["status"]="FAILED";report["passed"]=false;report["error"]=String(describing:error) }
                report["runMilliseconds"]=(ProcessInfo.processInfo.systemUptime-began)*1000
                report["debuggerStateAfter"]=pc_probe_debugger_attached();save()
                let text=(try? String(contentsOf:output,encoding:.utf8)) ?? "Could not write test report"
                return (report["status"] as? String ?? "FAILED",text)
            }.value
            summary=result.0;details=result.1;running=false
        }
    }
}
