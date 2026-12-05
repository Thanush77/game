// SPDX-License-Identifier: GPL-2.0-or-later
// Separate physical integration probe. Creates a pipeline; submits no GPU work.
import SwiftUI
import Foundation
@main struct ComputePipelineProbeApp: App {
    var body: some Scene { WindowGroup { ComputePipelineProbeView() } }
}
private struct ComputePipelineProbeView: View {
    @State private var status="Starting compute-pipeline test"
    @State private var details="Original Windows wrapper → Blink → signed Metal"
    @State private var running=false
    var body: some View {
        VStack(spacing:16) {
            Text("Metal pipeline test").font(.title)
            Text(status).font(.headline)
            ScrollView { Text(details).font(.system(.caption,design:.monospaced)).frame(maxWidth:.infinity,alignment:.leading) }
            Button(running ? "Testing…" : "Run again") { run() }.disabled(running).buttonStyle(.borderedProminent)
        }.padding().task { run() }
    }
    private func run() {
        guard !running else { return };running=true
        Task<Void,Never> { @MainActor in
            let result=await Task.detached(priority:.userInitiated) {
                let out=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0]
                    .appendingPathComponent("jit-free-compute-check.json")
                let began=ProcessInfo.processInfo.systemUptime
                do { _=try JitFreeWineMetalCheck.runReport(output:out,computePipelines:true) }
                catch { /* Original checker writes its explicit failure first. */ }
                if var report=(try? JSONSerialization.jsonObject(with:Data(contentsOf:out))) as? [String:Any] {
                    report["cpuBackend"]="Blink experimental";report["jitEnabled"]=false
                    report["fullWindowsIntegrationQualified"]=false
                    report["standaloneGta60SecondsQualified"]=false
                    report["offlineDisconnectedTested"]=false
                    report["runMilliseconds"]=(ProcessInfo.processInfo.systemUptime-began)*1000
                    if let bytes=try? JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys]) {
                        try? bytes.write(to:out,options:.atomic)
                    }
                    return(report["status"] as? String ?? "FAILED",(try? String(contentsOf:out,encoding:.utf8)) ?? "Report unavailable")
                }
                return("FAILED","Report unavailable")
            }.value
            status=result.0;details=result.1;running=false
        }
    }
}
