import SwiftUI
import Foundation
import UIKit

@main struct AndroidGraphicsProbeApp:App {
    var body:some Scene {WindowGroup{GraphicsView()}}
}
private struct GraphicsView:View {
    @State private var started=false
    @State private var status="Checking native Metal graphics"
    @State private var detail="Real GPU pixels and context recreation; no Android or GTA frame yet."
    var body:some View {
        VStack(spacing:16){Text("Android Graphics Experiment").font(.title);Text(status).font(.headline);ScrollView{Text(detail).font(.system(.caption,design:.monospaced))}}.padding().task {
            guard !started else{return};started=true;UIApplication.shared.isIdleTimerDisabled=true
            defer{UIApplication.shared.isIdleTimerDisabled=false}
            let docs=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0]
            let start=Date(),before=pc_android_system_debugger_state()
            let framework=Bundle.main.bundleURL.appendingPathComponent("Frameworks").path
            let config=(try? JSONSerialization.jsonObject(with:Data(contentsOf:Bundle.main.bundleURL.appendingPathComponent("probe-mode.json")))) as? [String:Any] ?? [:]
            let result=await Task.detached(priority:.userInitiated){() -> (Int32,String) in
                var bytes=[CChar](repeating:0,count:8192)
                let code=framework.withCString{pc_android_metal_graphics($0,&bytes,bytes.count)}
                return(code,String(cString:bytes))
            }.value
            let after=pc_android_system_debugger_state()
            var report=((try? JSONSerialization.jsonObject(with:Data(result.1.utf8))) as? [String:Any]) ?? ["passed":false,"failure":result.1]
            report["passed"]=result.0==0 && before==0 && after==0 && report["passed"] as? Bool==true
            report["nativeMetalPassed"]=report["passed"]
            report["buildID"]=Bundle.main.object(forInfoDictionaryKey:"CFBundleVersion") as? String ?? "unknown"
            report["stage"]="finished";report["debuggerBefore"]=before;report["debuggerAfter"]=after
            report["elapsedMilliseconds"]=Date().timeIntervalSince(start)*1000
            report["nativeJITSetupRequested"]=false;report["HALLOWModified"]=false
            report["androidFrameQualified"]=false;report["gameplayQualified"]=false;report["fpsQualified"]=false
            report["thermalState"]=ProcessInfo.processInfo.thermalState.rawValue
            if config["guestBufferProbe"] as? Bool==true,report["passed"] as? Bool==true {
                status="Checking guest-to-Metal GPU buffer transfers"
                report["stage"]="guestGraphicsRunning"
                report["passed"]=false
                if let bytes=try? JSONSerialization.data(withJSONObject:report,options:.sortedKeys){try? bytes.write(to:docs.appendingPathComponent("android-system-result.json"),options:.atomic)}
                let guest=await runGuest(docs:docs,framework:framework)
                report["guestGPUBufferPassed"]=guest.0
                report["guestVMReturnCode"]=guest.3
                report["passed"]=guest.0 && pc_android_system_debugger_state()==0
                if !guest.0 {report["failure"]=guest.1.split(separator:"\n").last(where:{$0.contains("HALLOW_GUEST_GPU_FAIL")}).map(String.init) ?? "Guest GPU transfer did not complete"}
                report["serial"]=guest.1;report["console"]=guest.2;report["stage"]="finished"
                report["elapsedMilliseconds"]=Date().timeIntervalSince(start)*1000
                report["debuggerAfter"]=pc_android_system_debugger_state()
                report["thermalState"]=ProcessInfo.processInfo.thermalState.rawValue
            }
            if let data=try? JSONSerialization.data(withJSONObject:report,options:[.sortedKeys,.prettyPrinted]) {
                try? data.write(to:docs.appendingPathComponent("android-system-result.json"),options:.atomic)
                detail=String(data:data,encoding:.utf8) ?? result.1
            }
            status=report["passed"] as? Bool==true ? (config["guestBufferProbe"] as? Bool==true ? "Guest GPU buffer transfer passed" : "Native Metal rendering and recreation passed") : "Graphics check failed"
        }
    }
    @MainActor private func runGuest(docs:URL,framework:String) async -> (Bool,String,String,Int32) {
        let manager=FileManager.default,base=Bundle.main.bundleURL
        let serial=docs.appendingPathComponent("android-kernel-serial.log"),console=docs.appendingPathComponent("android-qemu-console.log")
        let socket=URL(fileURLWithPath:NSTemporaryDirectory()).appendingPathComponent("gp.qmp")
        let spice=URL(fileURLWithPath:NSTemporaryDirectory()).appendingPathComponent("gp.spice")
        try? manager.removeItem(at:serial);try? manager.removeItem(at:socket);try? manager.removeItem(at:spice)
        setenv("ANGLE_DEFAULT_PLATFORM","metal",1)
        let args=["qemu-system-aarch64","-nodefaults","-no-user-config","-machine","virt,gic-version=2","-cpu","cortex-a53",
                  "-accel","tcg,thread=single,tb-size=16","-smp","1","-m","384","-display","none","-monitor","none",
                  "-spice","unix=on,addr="+spice.path+",disable-ticketing=on,gl=es,image-compression=off",
                  "-device","virtio-gpu-gl-pci,id=hallowGPU","-serial","file:"+serial.path,
                  "-kernel",base.appendingPathComponent("kernel.Image").path,"-initrd",base.appendingPathComponent("initramfs.cpio").path,
                  "-append","console=ttyAMA0 rdinit=/init panic=-1 nokaslr","-no-reboot","-qmp","unix:"+socket.path+",server=on,wait=off"]
        let engine=framework+"/qemu-aarch64-softmmu.framework/qemu-aarch64-softmmu"
        let vm=Task.detached(priority:.userInitiated){() -> Int32 in
            let values=args.map{strdup($0)!};defer{values.forEach{free($0)}}
            let pointers=values.map{Optional(UnsafePointer<CChar>($0))}
            return engine.withCString{e in console.path.withCString{c in pointers.withUnsafeBufferPointer{pc_android_system_run(e,UInt32(pointers.count),$0.baseAddress,c)}}}
        }
        let deadline=Date().addingTimeInterval(75)
        while Date()<deadline {
            try? await Task.sleep(nanoseconds:500_000_000)
            let text=(try? String(contentsOf:serial,encoding:.utf8)) ?? ""
            detail=String(text.suffix(3000))
            if text.contains("HALLOW_GUEST_GPU_BUFFER_PASS") || text.contains("HALLOW_GUEST_GPU_FAIL") ||
                text.contains("Kernel panic") || ProcessInfo.processInfo.thermalState.rawValue>=2 {break}
        }
        socket.path.withCString{_ = pc_android_system_request_stop($0)}
        let code=await vm.value
        let text=(try? String(contentsOf:serial,encoding:.utf8)) ?? "",errors=(try? String(contentsOf:console,encoding:.utf8)) ?? ""
        return (code==0 && text.contains("HALLOW_GUEST_GPU_BUFFER_PASS bytes=256") && !text.contains("HALLOW_GUEST_GPU_FAIL"),text,errors,code)
    }
}
