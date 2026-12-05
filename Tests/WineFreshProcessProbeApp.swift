// SPDX-License-Identifier: GPL-2.0-or-later
import SwiftUI
import Foundation
import CryptoKit
import Darwin
@main struct WineFreshProcessProbeApp: App {
    var body: some Scene { WindowGroup { FreshProcessProbeView() } }
}
private struct FreshProcessProbeView: View {
    @State private var running=false
    @State private var status="Ready"
    @State private var details="Original Wine normal process initialization test"
    var body: some View {
        VStack(spacing:16) {
            Text("Windows process test").font(.title)
            Text(status).font(.headline)
            ScrollView { Text(details).font(.system(.caption,design:.monospaced)).frame(maxWidth:.infinity,alignment:.leading) }
            Button(running ? "Testing…" : "Run again") { run() }.disabled(running).buttonStyle(.borderedProminent)
        }.padding().task { run() }
    }
    private func run() {
        guard !running else{return}
        running=true;status="Starting original Wine process"
        Task<Void,Never> { @MainActor in
            let result=await Task.detached(priority:.userInitiated) { FreshProcessProbeRunner.execute() }.value
            status=result.0;details=result.1;running=false
        }
    }
}
private enum FreshProcessProbeRunner {
    static func execute() -> (String,String) {
                let documents=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0]
#if PC_JF_WINDOW_PROBE
                let folderName="jit-free-wine-window"
                let executableNames=["window-main.exe"]
                let hashCount=15
                let output=documents.appendingPathComponent("jit-free-wine-window-check.json")
#elseif PC_JF_RENDER_PROBE
                let folderName="jit-free-wine-render"
                let executableNames=["render-main.exe"]
                let hashCount=7
                let output=documents.appendingPathComponent("jit-free-wine-render-check.json")
#else
                let folderName="jit-free-wine-fresh"
                let executableNames=["fresh-main.exe","fresh-exit.exe","fresh-nt-exit.exe"]
                let hashCount=8
                let output=documents.appendingPathComponent("jit-free-wine-fresh-check.json")
#endif
                let raw=documents.appendingPathComponent("jit-free-wine-fresh-runtime.json")
                var report:[String:Any]=["schemaVersion":1,"runID":UUID().uuidString,"status":"RUNNING",
                    "scope":"PHYSICAL IPHONE TEST","hardwareModel":String(cString:pc_probe_hardware()),
                    "osVersion":ProcessInfo.processInfo.operatingSystemVersionString,
                    "debuggerState":pc_probe_debugger_attached(),"debuggerPreparationRequested":false,
                    "hostExecutableAllocationRequested":false,"networkRequested":false,
                    "gtaVTested":false,"independentGTAStartupTested":false]
#if PC_JF_WINDOW_PROBE
                report["windowDisplayPresented"]=false
                report["headlessWindowLifecycleOnly"]=true
#endif
                let began=ProcessInfo.processInfo.systemUptime
                func save() {
                    report["recordedAt"]=ISO8601DateFormatter().string(from:Date())
                    if let data=try? JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys]) {
                        try? data.write(to:output,options:.atomic)
                    }
                }
                save()
                do {
                    guard pc_probe_debugger_attached()==0,
                          let root=Bundle.main.url(forResource:folderName,withExtension:nil),
                          let nls=Bundle.main.url(forResource:"nls",withExtension:nil) else {
                        throw NSError(domain:"Fresh process preconditions",code:1)
                    }
                    let expected=try JSONSerialization.jsonObject(with:Data(contentsOf:root.appendingPathComponent("expected.json"))) as? [String:Any]
                    guard let hashes=expected?["sha256"] as? [String:String],hashes.count==hashCount else {
                        throw NSError(domain:"Fixture metadata",code:2)
                    }
                    for (name,hash) in hashes {
                        let data=try Data(contentsOf:root.appendingPathComponent(name))
                        guard SHA256.hash(data:data).map({String(format:"%02x",$0)}).joined()==hash else {
                            throw NSError(domain:"Fixture hash",code:3)
                        }
                    }
                    var processes:[[String:Any]]=[]
                    for executable in executableNames {
                        let strings:[String]=["probe",root.path,nls.path,raw.path,executable]
                        let pointers:[UnsafeMutablePointer<CChar>?]=strings.map { value in value.withCString { Darwin.strdup($0) } }
                        var arguments=pointers
                        let code=arguments.withUnsafeMutableBufferPointer { pc_wine_fresh_probe(Int32($0.count),$0.baseAddress) }
                        for pointer in pointers { Darwin.free(pointer) }
                        guard code==0 else { throw NSError(domain:"Fresh process harness",code:Int(code)) }
                        var result=try JSONSerialization.jsonObject(with:Data(contentsOf:raw)) as? [String:Any] ?? [:]
#if PC_JF_WINDOW_PROBE
                        guard let success=expected?["success"] as? [String:Any] else {
                            throw NSError(domain:"Window fixture expectations",code:4)
                        }
                        var matches=true
                        for (key,value) in success where key.hasPrefix("WindowProcess") || key=="returnValue" {
                            let actualKey=key=="WindowProcessChecks" ? "checks" : key
                            guard let want=value as? NSNumber,let actual=result[actualKey] as? NSNumber,
                                  want.stringValue==actual.stringValue else { matches=false;continue }
                        }
                        for key in ["WindowProcessScreenWidth","WindowProcessScreenHeight","WindowProcessClientWidth","WindowProcessClientHeight"] {
                            if ((result[key] as? NSNumber)?.intValue ?? 0) <= 0 { matches=false }
                        }
                        matches=matches && result["windowDisplayPresented"] as? Bool==false &&
                            (result["outstandingUserWindows"] as? NSNumber)?.intValue==0 &&
                            (result["outstandingUserClasses"] as? NSNumber)?.intValue==0 &&
                            ((result["userCallbacksCompleted"] as? NSNumber)?.intValue ?? 0)>0
                        result["expectedLifecycleFieldsMatched"]=matches
                        result["passed"]=(result["passed"] as? Bool==true) && matches
#endif
                        processes.append(result)
                    }
                    let passed=processes.count==executableNames.count && processes.allSatisfy { $0["passed"] as? Bool==true }
                    report["wineProcesses"]=processes;report["passed"]=passed
                    report["moduleSHA256"]=hashes
                    report["status"]=passed ? "PASS — normal Wine \(folderName == "jit-free-wine-render" ? "render clear" : "processes")" : "FAILED"
                } catch { report["status"]="FAILED";report["passed"]=false;report["error"]=String(describing:error) }
                report["runMilliseconds"]=(ProcessInfo.processInfo.systemUptime-began)*1000
                report["debuggerStateAfter"]=pc_probe_debugger_attached();save()
                return(report["status"] as? String ?? "FAILED",(try? String(contentsOf:output,encoding:.utf8)) ?? "Report unavailable")
    }
}
