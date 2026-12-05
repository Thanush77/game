// SPDX-License-Identifier: GPL-2.0-or-later
// Real AMD64 DXMT diagnostic: records faults and cannot qualify rendered pixels.
import SwiftUI
import Foundation
import CryptoKit
import Darwin
@main struct D3DProcessProbeApp: App {
    var body: some Scene { WindowGroup { D3DProcessProbeView() } }
}
private struct D3DProcessProbeView: View {
    @State private var status="Starting original Direct3D device test"
    @State private var details="Diagnostic only; no GTA or rendering claim"
    @State private var running=false
    var body: some View {
        VStack(spacing:16) {
            Text("Direct3D device diagnostic").font(.title)
            Text(status).font(.headline)
            ScrollView { Text(details).font(.system(.caption,design:.monospaced)).frame(maxWidth:.infinity,alignment:.leading) }
            Button(running ? "Testing…" : "Show result") { run() }.disabled(running).buttonStyle(.borderedProminent)
        }.padding().task { run() }
    }
    private func run() {
        guard !running else { return };running=true
        Task<Void,Never> { @MainActor in
            let result=await Task.detached(priority:.userInitiated) { D3DProcessRunner.execute() }.value
            status=result.0;details=result.1;running=false
        }
    }
}
private enum D3DProcessRunner {
    // UIKit can recreate this view during landscape setup. Its detached task
    // must not start a second Windows session against global native Wine state.
    private static let sessionLock=NSLock()
    private static var completedResult:(String,String)?
    static func execute() -> (String,String) {
        sessionLock.lock();defer { sessionLock.unlock() }
        if let completedResult { return completedResult }
        let documents=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0]
        let out=documents.appendingPathComponent("jit-free-d3d-check.json")
        let raw=documents.appendingPathComponent("jit-free-d3d-runtime.json")
        let began=ProcessInfo.processInfo.systemUptime
        var report:[String:Any]=["schemaVersion":1,"runID":UUID().uuidString,"scope":"PHYSICAL IPHONE TEST",
            "hardwareModel":String(cString:pc_probe_hardware()),"osVersion":ProcessInfo.processInfo.operatingSystemVersionString,
            "status":"RUNNING","cpuBackend":"Blink experimental","jitEnabled":false,
            "debuggerState":pc_probe_debugger_attached(),"debuggerPreparationRequested":false,
            "hostExecutableAllocationRequested":false,"networkRequested":false,"gtaVTested":false,
            "fullDirect3DQualified":false,"renderedPixelsVerified":false,"fullWindowsIntegrationQualified":false,
            "standaloneGta60SecondsQualified":false,"offlineDisconnectedTested":false]
        func persist() {
            let formatter=ISO8601DateFormatter();formatter.formatOptions=[.withInternetDateTime,.withFractionalSeconds]
            report["recordedAt"]=formatter.string(from:Date())
            if let bytes=try? JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys]) {
                try? bytes.write(to:out,options:.atomic)
            }
        }
        persist()
        do {
            guard pc_probe_debugger_attached()==0,
                  let folder=Bundle.main.url(forResource:"jit-free-wine-d3d",withExtension:nil),
                  let nls=Bundle.main.url(forResource:"nls",withExtension:nil) else {
                throw NSError(domain:"D3D diagnostic preconditions",code:1)
            }
            guard let expected=try JSONSerialization.jsonObject(with:Data(contentsOf:folder.appendingPathComponent("expected.json"))) as? [String:Any],
                  let hashes=expected["sha256"] as? [String:String],hashes.count==18 else {
                throw NSError(domain:"Original DXMT metadata",code:2)
            }
            for (name,digest) in hashes {
                let bytes=try Data(contentsOf:folder.appendingPathComponent(name))
                guard SHA256.hash(data:bytes).map({String(format:"%02x",$0)}).joined()==digest else {
                    throw NSError(domain:"Original DXMT identity",code:3)
                }
            }
            let strings=["probe",folder.path,nls.path,raw.path]
            let pointers:[UnsafeMutablePointer<CChar>?]=strings.map { $0.withCString { Darwin.strdup($0) } }
            var args=pointers
            let code=args.withUnsafeMutableBufferPointer { pc_d3d_probe(Int32($0.count),$0.baseAddress) }
            pointers.forEach { Darwin.free($0) }
            guard code==0 else { throw NSError(domain:"D3D harness",code:Int(code)) }
            let diagnostic=try JSONSerialization.jsonObject(with:Data(contentsOf:raw)) as? [String:Any] ?? [:]
            report["diagnostic"]=diagnostic;report["moduleSHA256"]=hashes
            // The evidence is diagnostic even if the authored device checks pass.
            // No returned device alone proves pipeline/resource/render validity.
            let completed=(diagnostic["adapterStatus"] as? NSNumber)?.intValue==0 &&
                (diagnostic["engineError"] as? NSNumber)?.intValue==0 &&
                (diagnostic["returned"] as? NSNumber)?.intValue==1
            let deviceCreated=completed && (diagnostic["returnValue"] as? NSNumber)?.intValue==0 &&
                (diagnostic["D3DProcessStage"] as? NSNumber)?.intValue==5 &&
                (diagnostic["D3DProcessChecks"] as? NSNumber)?.intValue==31 &&
                (diagnostic["D3DProcessFeatureLevel"] as? NSNumber)?.intValue==0xa000
            report["diagnosticCompleted"]=completed;report["deviceFixtureChecksPassed"]=deviceCreated
            report["status"]=deviceCreated ? "DEVICE FIXTURE COMPLETED — rendering unqualified" : "DIAGNOSTIC — device integration incomplete"
        } catch { report["status"]="FAILED";report["error"]=String(describing:error) }
        report["runMilliseconds"]=(ProcessInfo.processInfo.systemUptime-began)*1000
        report["debuggerStateAfter"]=pc_probe_debugger_attached();persist()
        let result=(report["status"] as? String ?? "FAILED",(try? String(contentsOf:out,encoding:.utf8)) ?? "Report unavailable")
        completedResult=result;return result
    }
}
