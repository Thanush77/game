import SwiftUI
import UIKit
import Foundation

// The same allowed temperatures apply at start and after a cooling pause.
// Serious/critical states never qualify; the runtime monitor still enforces
// its pause/abort rules after starting. Fair starts are recorded explicitly.
private func androidThermalStartAllowed(_ state:Int,waited:Double,stableFair:Double) -> Bool {
    state==0 || (state==1 && waited>=30 && stableFair>=15)
}

// Only documented local QMP. A thermal pause is accepted after the emulator
// confirms its CPUs are stopped; failures and critical pressure still quit.
private func setDiagnosticVMPaused(_ paused:Bool,socket:String) async -> Bool {
    await Task.detached(priority:.utility) {
        func request(_ command:String) -> [String:Any]? {
            var buffer=[CChar](repeating:0,count:16384)
            let code=socket.withCString { p in command.withCString { c in
                pc_android_system_qmp(p,c,&buffer,buffer.count)
            }}
            guard code==0,let data=String(cString:buffer).data(using:.utf8),
                  let value=try? JSONSerialization.jsonObject(with:data) as? [String:Any],
                  value["error"]==nil else {return nil}
            return value
        }
        let command=paused ? "stop" : "cont"
        guard request("{\"execute\":\"\(command)\"}") != nil,
              let state=request("{\"execute\":\"query-status\"}")?["return"] as? [String:Any]
        else {return false}
        return state["status"] as? String == (paused ? "paused" : "running") &&
            state["running"] as? Bool == !paused
    }.value
}

@main struct AndroidSystemProbeApp: App {
    var body: some Scene { WindowGroup { AndroidSystemProbeView() } }
}

private struct AndroidSystemProbeView: View {
    @State private var started = false
    @State private var status = "Starting AOSP kernel experiment"
    @State private var detail = "Full-system ARM64 interpretation; no Android framework or game yet."
    @State private var displayEnabled = false
    var body: some View {
        VStack(spacing: 16) {
            Text("Android System Experiment").font(.title)
            Text(status).font(.headline)
            #if HALLOW_ANDROID_DISPLAY
            if displayEnabled { AndroidLiveDisplay().frame(minHeight:160,maxHeight:300) }
            #endif
            #if HALLOW_ANDROID_RAW_DISPLAY
            if displayEnabled { AndroidRawDisplay().frame(minHeight:160,maxHeight:300) }
            #endif
            ScrollView { Text(detail).font(.system(.caption, design: .monospaced)) }
        }.padding().task {
            guard !started else { return }; started = true
            UIApplication.shared.isIdleTimerDisabled = true
            let coolingWaitBegan=Date()
            var initialFairBegan:Date?
            while true {
                let state=ProcessInfo.processInfo.thermalState.rawValue
                if state==1 {if initialFairBegan==nil {initialFairBegan=Date()}}
                else {initialFairBegan=nil}
                if androidThermalStartAllowed(state,waited:Date().timeIntervalSince(coolingWaitBegan),
                    stableFair:initialFairBegan.map{Date().timeIntervalSince($0)} ?? 0) {break}
                status="Waiting for the iPhone to cool"
                detail="The virtual machine is stopped. It starts at normal or stable fair temperature."
                let docs=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0]
                let build=Bundle.main.object(forInfoDictionaryKey:"CFBundleVersion") as? String ?? "unknown"
                let waiting:[String:Any]=["buildID":build,"stage":"waitingForCooling",
                    "thermalState":ProcessInfo.processInfo.thermalState.rawValue,
                    "foreground":UIApplication.shared.applicationState == .active,"virtualMachineRunning":false]
                if let bytes=try? JSONSerialization.data(withJSONObject:waiting,options:[.sortedKeys]) {
                    try? bytes.write(to:docs.appendingPathComponent("android-system-progress.json"),options:.atomic)
                }
                try? await Task.sleep(nanoseconds:5_000_000_000)
                if Task.isCancelled { return }
            }
            status="Starting Android system experiment"
            let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            let build = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown"
            let base = Bundle.main.bundleURL
            let kernel = base.appendingPathComponent("kernel.Image").path
            let initrd = base.appendingPathComponent("initramfs.cpio").path
            let framework = base.appendingPathComponent("Frameworks/qemu-aarch64-softmmu.framework/qemu-aarch64-softmmu").path
            let configuration = (try? Data(contentsOf: base.appendingPathComponent("probe-mode.json"))) ?? Data()
            let mode = ((try? JSONSerialization.jsonObject(with: configuration)) as? [String:Any])?["mode"] as? String ?? "kernel"
            let settings=(try? JSONSerialization.jsonObject(with:configuration)) as? [String:Any] ?? [:]
            let deadline=min(900,max(30,settings["timeoutSeconds"] as? Int ?? 180))
            let cacheMiB=min(128,max(16,settings["translationCacheMiB"] as? Int ?? 64))
            let systemImageFilename=settings["systemImageFilename"] as? String ?? "system.img"
            let virtualCPUs=settings["virtualCPUs"] as? Int ?? 1
            let graphicsEnabled=settings["virglGraphics"] as? Bool ?? false
            let sharedDisplay=settings["sharedDisplay"] as? Bool ?? false
            let reducedBootObserver=settings["reducedBootObserver"] as? Bool ?? false
            #if HALLOW_ANDROID_RAW_DISPLAY
            if sharedDisplay {
                let share=docs.appendingPathComponent("AndroidDisplayBridge")
                try? FileManager.default.createDirectory(at:share,withIntermediateDirectories:true)
                for name in ["frame.raw","frame.partial","guest-ready","capture-error.txt"] {
                    try? FileManager.default.removeItem(at:share.appendingPathComponent(name))
                }
                try? FileManager.default.removeItem(at:docs.appendingPathComponent("android-display-result.json"))
                try? Data("hallow-local-display-v1\n".utf8).write(to:share.appendingPathComponent("host-ready"),options:.atomic)
                displayEnabled=true
            }
            #endif
            #if HALLOW_ANDROID_DISPLAY
            if graphicsEnabled {
                // A prior VM leaves a socket pathname after closing it. Start
                // the client only after cooling and with that stale name gone.
                let socket=URL(fileURLWithPath:NSTemporaryDirectory()).appendingPathComponent("as.spice")
                try? FileManager.default.removeItem(at:socket)
                displayEnabled=true
            }
            #endif
            let monitor = Task { @MainActor in
                var fatalObservedAt: Date?
                var thermalPauseBegan:Date?
                var fairCoolingBegan:Date?
                var totalPausedSeconds:Double=0
                var thermalEvents:[[String:Any]]=[]
                let socket=URL(fileURLWithPath:NSTemporaryDirectory()).appendingPathComponent("as.qmp").path
                func recordThermalEvent(_ stage:String,_ thermal:Int) {
                    thermalEvents.append(["stage":stage,"time":Date().timeIntervalSince1970,"thermalState":thermal])
                    let value:[String:Any]=["buildID":build,"events":thermalEvents,
                        "pausedSeconds":totalPausedSeconds,"pauseActive":thermalPauseBegan != nil,
                        "gameplayQualified":false,"fpsQualified":false]
                    if let bytes=try? JSONSerialization.data(withJSONObject:value,options:[.sortedKeys]) {
                        try? bytes.write(to:docs.appendingPathComponent("android-thermal-control.json"),options:.atomic)
                    }
                }
                try? FileManager.default.removeItem(at:docs.appendingPathComponent("android-thermal-control.json"))
                var nextObservation = Date().addingTimeInterval(60)
                while !Task.isCancelled {
                    try? await Task.sleep(nanoseconds: 3_000_000_000)
                    if Task.isCancelled {break}
                    if let text=try? String(contentsOf: docs.appendingPathComponent("android-kernel-serial.log"),encoding: .utf8) {
                        detail=String(text.suffix(6500))
                        let thermal=ProcessInfo.processInfo.thermalState.rawValue
                        if thermalPauseBegan != nil && thermal<=1 {
                            if fairCoolingBegan == nil {fairCoolingBegan=Date()}
                        } else {fairCoolingBegan=nil}
                        let progress:[String:Any]=["buildID":build,"serialBytes":text.utf8.count,
                            "thermalState":thermal,"virtualCPUsPausedForCooling":thermalPauseBegan != nil,
                            "pausedSeconds":totalPausedSeconds + (thermalPauseBegan.map{Date().timeIntervalSince($0)} ?? 0),
                            "foreground":UIApplication.shared.applicationState == .active,
                            "lastSerialLine":String((text.split(whereSeparator:{$0.isNewline}).last ?? "").suffix(512))]
                        if let bytes=try? JSONSerialization.data(withJSONObject:progress,options:[.sortedKeys]) {
                            try? bytes.write(to:docs.appendingPathComponent("android-system-progress.json"),options:.atomic)
                        }
                        if Date() >= nextObservation {
                            nextObservation=Date().addingTimeInterval(60)
                            Task.detached(priority:.utility) {
                                socket.withCString { _ = pc_android_system_observe($0) }
                            }
                        }
                        if (text.contains("Fatal signal") || text.contains("FATAL EXCEPTION IN SYSTEM PROCESS")) && fatalObservedAt == nil { fatalObservedAt=Date() }
                        let fatalCollectionFinished=fatalObservedAt.map { Date().timeIntervalSince($0)>=100 } ?? false
                        let coolingExpired=thermalPauseBegan.map{Date().timeIntervalSince($0)>=300} ?? false
                        if thermal >= 3 || coolingExpired || fatalCollectionFinished || text.contains("HALLOW_ARM64_SYSTEM_CPU_FAIL") {
                            if thermal>=3 || coolingExpired {recordThermalEvent("thermalAbort",thermal)}
                            Task.detached(priority:.utility) {
                                socket.withCString { _ = pc_android_system_request_stop($0) }
                            }
                        } else if thermal>=2 && thermalPauseBegan == nil {
                            if await setDiagnosticVMPaused(true,socket:socket) {
                                thermalPauseBegan=Date();fairCoolingBegan=nil;recordThermalEvent("cpusPausedForCooling",thermal)
                                status="Android paused while the iPhone cools"
                            } else {
                                recordThermalEvent("pauseFailedAbort",thermal)
                                Task.detached(priority:.utility) {socket.withCString{_ = pc_android_system_request_stop($0)}}
                            }
                        } else if let began=thermalPauseBegan,
                                  thermal==0 || (thermal==1 && Date().timeIntervalSince(began)>=30 &&
                                    (fairCoolingBegan.map{Date().timeIntervalSince($0)>=15} ?? false)) {
                            if await setDiagnosticVMPaused(false,socket:socket) {
                                totalPausedSeconds+=Date().timeIntervalSince(began);thermalPauseBegan=nil;fairCoolingBegan=nil
                                recordThermalEvent(thermal==0 ? "cpusResumedAtNominal" : "cpusResumedAtStableFair",thermal)
                                status="Android resumed after cooling"
                            } else {
                                recordThermalEvent("resumeFailedAbort",thermal)
                                Task.detached(priority:.utility) {socket.withCString{_ = pc_android_system_request_stop($0)}}
                            }
                        }
                    }
                }
            }
            let result = await Task.detached(priority: .userInitiated) {
                runSystemProbe(build: build, docs: docs, kernel: kernel, initrd: initrd, framework: framework, mode: mode, deadline: deadline, cacheMiB: cacheMiB, systemImageFilename: systemImageFilename, virtualCPUs: virtualCPUs, graphicsEnabled: graphicsEnabled,sharedDisplay:sharedDisplay,reducedBootObserver:reducedBootObserver)
            }.value
            monitor.cancel()
            status = result.0; detail = result.1
            UIApplication.shared.isIdleTimerDisabled = false
        }
    }
}

private func runSystemProbe(build: String, docs: URL, kernel: String, initrd: String, framework: String, mode: String, deadline: Int, cacheMiB: Int, systemImageFilename: String, virtualCPUs: Int, graphicsEnabled: Bool,sharedDisplay:Bool,reducedBootObserver:Bool) -> (String,String) {
    let serial = docs.appendingPathComponent("android-kernel-serial.log")
    let console = docs.appendingPathComponent("android-qemu-console.log")
    let reportURL = docs.appendingPathComponent("android-system-result.json")
    try? FileManager.default.removeItem(at: serial)
    let before = pc_android_system_debugger_state()
    let initialThermalState = ProcessInfo.processInfo.thermalState.rawValue
    let start = Date()
    let android = mode == "android"
    guard [1,2].contains(virtualCPUs) else {
        return ("Invalid diagnostic CPU count", "One or two virtual CPUs required")
    }
    let qmp = URL(fileURLWithPath: NSTemporaryDirectory()).appendingPathComponent("as.qmp")
    try? FileManager.default.removeItem(at: qmp)
    var args = ["qemu-system-aarch64", "-nodefaults", "-no-user-config", "-machine", "virt,gic-version=2",
                "-cpu", "cortex-a53", "-accel", "tcg,thread=\(virtualCPUs == 2 ? "multi" : "single"),tb-size=\(cacheMiB)", "-smp", String(virtualCPUs), "-m", "384",
                "-display", "none", "-monitor", "none", "-serial", "file:" + serial.path,
                "-kernel", kernel, "-initrd", initrd, "-append",
                "console=ttyAMA0 earlycon=pl011,0x09000000 rdinit=/init panic=-1 nokaslr" +
                // Redroid targets a container host without an active SELinux
                // policy. Select that guest LSM configuration explicitly;
                // this does not change the native iPhone's security settings.
                (android ? " enforcing=0 lsm=landlock,yama,bpf printk.devkmsg=on loglevel=\(reducedBootObserver ? 4 : 8) androidboot.hardware=redroid" : ""), "-no-reboot", "-qmp", "unix:"+qmp.path+",server=on,wait=off"]
    func save(_ value: [String: Any]) {
        if let bytes=try? JSONSerialization.data(withJSONObject: value, options: [.prettyPrinted,.sortedKeys]) {
            try? bytes.write(to: reportURL,options: .atomic)
        }
    }
    if graphicsEnabled {
        let directory=Bundle.main.bundleURL.appendingPathComponent("Frameworks").path
        guard directory.withCString({pc_android_system_prepare_graphics($0)})==0 else {
            save(["buildID":build,"stage":"graphicsFrameworkLoadFailed","passed":false])
            return ("Native graphics framework load failed", "")
        }
        let spice=URL(fileURLWithPath:NSTemporaryDirectory()).appendingPathComponent("as.spice")
        try? FileManager.default.removeItem(at:spice)
        args += ["-spice","unix=on,addr="+spice.path+",disable-ticketing=on,gl=es,image-compression=off",
                 "-device","virtio-gpu-gl-pci,id=hallowGPU"]
    }
    if sharedDisplay {
        let path=docs.appendingPathComponent("AndroidDisplayBridge").path
        args += ["-fsdev","local,id=hallowDisplay,path="+path+",security_model=mapped-file",
                 "-device","virtio-9p-pci,fsdev=hallowDisplay,mount_tag=hallowDisplay"]
    }
    if android {
        guard ["system.img","system-preinstalled-v1.img","system-winlator-aot-v1.img",
               "system-app-aot-v2.img"].contains(systemImageFilename) else {
            save(["buildID":build,"stage":"invalidSystemImageConfiguration","passed":false])
            return ("Invalid diagnostic image selection", "")
        }
        guard let index=args.firstIndex(of:"-m") else { return ("Invalid VM configuration", "") }
        args[index+1]="1536"
        for (i,name) in [systemImageFilename,"data.img"].enumerated() {
            let image=docs.appendingPathComponent("AndroidData/"+name)
            guard FileManager.default.fileExists(atPath:image.path) else {
                save(["buildID":build,"stage":"missingAndroidDisk","file":name,"passed":false])
                return ("Android system transfer required",name)
            }
            args += ["-drive","if=none,format=raw,id=disk\(i),file="+image.path,
                     "-device","virtio-blk-pci,drive=disk\(i)"]
        }
    }
    save(["buildID": build, "stage": "kernelStarting", "debuggerBefore": before,
          "initialThermalState":initialThermalState,"initialThermalPolicy":"nominalOrStableFair",
          "nativeJITSetupRequested": false, "HALLOWModified": false, "translationCacheMiB":cacheMiB,"arguments": args])
    DispatchQueue.global(qos:.utility).asyncAfter(deadline:.now()+Double(deadline)) {
        if FileManager.default.fileExists(atPath:qmp.path) {
            qmp.path.withCString { _ = pc_android_system_request_stop($0) }
        }
    }
    let storage = args.map { strdup($0)! }
    let pointers = storage.map { Optional(UnsafePointer<CChar>($0)) }
    let code: Int32 = before == 0 ? framework.withCString { frameworkPointer in
        console.path.withCString { consolePointer in
            pointers.withUnsafeBufferPointer { pointer in
                pc_android_system_run(frameworkPointer, UInt32(args.count), pointer.baseAddress, consolePointer)
            }
        }
    } : -100
    storage.forEach { free($0) }
    try? FileManager.default.removeItem(at: qmp)
    let output = (try? String(contentsOf: serial,encoding: .utf8)) ?? ""
    let errors = (try? String(contentsOf: console,encoding: .utf8)) ?? ""
    let after = pc_android_system_debugger_state()
    let kernelPassed = code == 0 && before == 0 && after == 0 &&
        output.contains("HALLOW_AOSP_KERNEL_PASS") && output.contains("BINDER_PROTOCOL_VERSION=8") &&
        !output.contains("HALLOW_ANDROID_KERNEL_FAIL")
    let androidBooted=android && output.contains("HALLOW_ANDROID_BOOT_COMPLETED")
    let winlatorRequested=androidBooted && output.contains("HALLOW_WINLATOR_ACTIVITY_REQUESTED")
    let winlatorObserved=winlatorRequested && output.contains("HALLOW_WINLATOR_PROCESS_OBSERVED pid=")
    let smpPassed=output.contains("HALLOW_KERNEL_SMP_ATOMICS_PASS cpus=2 count=10000")
    let systemServerCrashed=output.contains("FATAL EXCEPTION IN SYSTEM PROCESS")
    let thermalControl=(try? Data(contentsOf:docs.appendingPathComponent("android-thermal-control.json")))
        .flatMap{try? JSONSerialization.jsonObject(with:$0) as? [String:Any]} ?? [:]
    let thermalAborted=(thermalControl["events"] as? [[String:Any]] ?? []).contains {
        ($0["stage"] as? String ?? "").hasSuffix("Abort")
    }
    let passed=android ? code==0 && before==0 && after==0 && winlatorObserved && !systemServerCrashed && !thermalAborted && (virtualCPUs==1 || smpPassed) : kernelPassed
    let report: [String: Any] = ["buildID": build, "stage": "finished", "passed": passed,
        "initialThermalState":initialThermalState,"initialThermalPolicy":"nominalOrStableFair",
        "returnCode": code, "elapsedMilliseconds": Date().timeIntervalSince(start)*1000,
        "diagnosticDeadlineSeconds":deadline,"translationCacheMiB":cacheMiB,"thermalState":ProcessInfo.processInfo.thermalState.rawValue,
        "virtualCPUs":virtualCPUs,"multiprocessorQualified":virtualCPUs==2 && smpPassed,
        "virglGraphicsRequested":graphicsEnabled,
        "sharedDisplayRequested":sharedDisplay,
        "reducedBootObserver":reducedBootObserver,
        "thermalControl":thermalControl,"elapsedIncludesCooling":true,
        "systemServerCrashed":systemServerCrashed,
        "debuggerBefore": before, "debuggerAfter": after, "serial": output, "console": errors,
        "nativeJITSetupRequested": false, "networkRequested": false, "HALLOWModified": false,
        "aospKernelQualified": kernelPassed, "androidFrameworkBooted": androidBooted,
        "kernelCapabilitiesPassed":output.contains("HALLOW_KERNEL_CAPABILITIES_PASS"),
        "winlatorActivityRequested":winlatorRequested, "winlatorAppExecuted":winlatorObserved,
        "gameplayQualified": false, "fpsQualified": false, "arguments": args]
    save(report)
    return (passed ? (android ? "Android boot and Winlator process observed" : "AOSP kernel and Binder passed") : "Android experiment stopped", output + "\n" + errors)
}
