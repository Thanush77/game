import SwiftUI
import Foundation
import UIKit
import CryptoKit

private enum CheckpointFailure: Error { case failed(String) }
private func digest(_ url: URL) throws -> String {
    let file=try FileHandle(forReadingFrom:url);defer { try? file.close() }
    var hash=SHA256()
    while let data=try file.read(upToCount:1<<20),!data.isEmpty {hash.update(data:data)}
    return hash.finalize().map{String(format:"%02x",$0)}.joined()
}
private func jsonFile(_ value:[String:Any],_ url:URL) throws {
    try JSONSerialization.data(withJSONObject:value,options:[.sortedKeys,.prettyPrinted]).write(to:url,options:.atomic)
}
private func qmp(_ socket:String,_ name:String,_ arguments:[String:Any]=[:]) throws -> [String:Any] {
    let request=String(data:try JSONSerialization.data(withJSONObject:["execute":name,"arguments":arguments]),encoding:.utf8)!
    var reply=[CChar](repeating:0,count:65536)
    let code=socket.withCString { s in request.withCString { c in pc_android_system_qmp(s,c,&reply,reply.count) } }
    let text=String(cString:reply)
    guard code==0,let data=text.data(using:.utf8),let object=try JSONSerialization.jsonObject(with:data) as? [String:Any],object["error"]==nil else {
        throw CheckpointFailure.failed("QMP \(name): \(text.isEmpty ? String(code) : text)")
    }
    return object
}
private func counters(_ text:String) -> [UInt64] {
    let regex=try! NSRegularExpression(pattern:"HALLOW_CHECKPOINT_TICK counter=([0-9]+) checksum=([0-9]+)")
    return regex.matches(in:text,range:NSRange(text.startIndex...,in:text)).compactMap {
        guard let range=Range($0.range(at:1),in:text) else {return nil};return UInt64(text[range])
    }
}
private func record(_ url:URL) throws -> [UInt64] {
    let file=try FileHandle(forReadingFrom:url);defer {try? file.close()}
    let bytes=try file.read(upToCount:32) ?? Data()
    guard bytes.count==32 else {throw CheckpointFailure.failed("Short paired disk record")}
    let values=(0..<4).map { n in (0..<8).reduce(UInt64(0)) {v,i in v | UInt64(bytes[n*8+i]) << (i*8)} }
    guard values[0]==0x48414c4c4f57564d,values[3] == ~values[1] else {throw CheckpointFailure.failed("Paired disk record invalid")}
    return values
}

@main struct AndroidCheckpointProbeApp: App {
    var body:some Scene {WindowGroup {CheckpointView()}}
}
private struct CheckpointView:View {
    @State private var started=false
    @State private var status="Preparing VM checkpoint experiment"
    @State private var detail="Kernel memory/disk continuity only; no Android or GTA performance claim."
    var body:some View {
        VStack(spacing:16) {Text("Android Checkpoint Experiment").font(.title);Text(status).font(.headline);ScrollView {Text(detail).font(.system(.caption,design:.monospaced))}}.padding().task {
            guard !started else {return};started=true
            UIApplication.shared.isIdleTimerDisabled=true
            defer {UIApplication.shared.isIdleTimerDisabled=false}
            let launchStart=Date()
            do {try await run(launchStart:launchStart)} catch {
                status="Checkpoint experiment failed";detail=String(describing:error)
                let docs=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0]
                try? jsonFile(["buildID":Bundle.main.object(forInfoDictionaryKey:"CFBundleVersion") as? String ?? "unknown","stage":"finished","passed":false,"failure":detail,"HALLOWModified":false,"gameplayQualified":false,"fpsQualified":false],docs.appendingPathComponent("android-system-result.json"))
            }
        }
    }
    @MainActor private func run(launchStart:Date) async throws {
        let manager=FileManager.default
        let docs=manager.urls(for:.documentDirectory,in:.userDomainMask)[0],base=Bundle.main.bundleURL
        let build=Bundle.main.object(forInfoDictionaryKey:"CFBundleVersion") as? String ?? "unknown"
        let reportURL=docs.appendingPathComponent("android-system-result.json")
        let progressURL=docs.appendingPathComponent("android-system-progress.json")
        let config=try Data(contentsOf:base.appendingPathComponent("probe-mode.json"))
        let fingerprint=SHA256.hash(data:config).map{String(format:"%02x",$0)}.joined()
        // Each exact signed-engine/configuration generation retains its own
        // immutable state. Updating a diagnostic never overwrites old evidence.
        let owned=docs.appendingPathComponent("AndroidCheckpoints/"+fingerprint)
        try manager.createDirectory(at:owned,withIntermediateDirectories:true)
        let state=owned.appendingPathComponent("state.bin"),partial=owned.appendingPathComponent("state.partial")
        let disk=owned.appendingPathComponent("disk.raw"),paired=owned.appendingPathComponent("paired-disk.raw")
        let sealURL=owned.appendingPathComponent("seal.json")
        let serial=docs.appendingPathComponent("android-kernel-serial.log"),console=docs.appendingPathComponent("android-qemu-console.log")
        let socket=URL(fileURLWithPath:NSTemporaryDirectory()).appendingPathComponent("ck.qmp")
        let restoring=manager.fileExists(atPath:sealURL.path)
        var seal:[String:Any]=[:]
        if restoring {
            seal=try JSONSerialization.jsonObject(with:Data(contentsOf:sealURL)) as? [String:Any] ?? [:]
            guard seal["formatVersion"] as? Int==1,
                  let counter=(seal["savedCounter"] as? NSNumber)?.uint64Value,counter>0,
                  seal["configurationSHA256"] as? String==fingerprint,
                  seal["stateSHA256"] as? String == (try digest(state)),
                  seal["diskSHA256"] as? String == (try digest(paired)) else {throw CheckpointFailure.failed("Checkpoint seal mismatch; refusing incompatible restore")}
            if manager.fileExists(atPath:disk.path) {try manager.removeItem(at:disk)}
            try manager.copyItem(at:paired,to:disk)
        } else {
            guard !manager.fileExists(atPath:state.path),!manager.fileExists(atPath:partial.path),!manager.fileExists(atPath:paired.path) else {
                throw CheckpointFailure.failed("Incomplete checkpoint retained; refusing to overwrite evidence")
            }
            try Data(repeating:0,count:1<<20).write(to:disk,options:.atomic)
        }
        // This bounded kernel-only fixture runs for seconds, not an Android or
        // game workload. Fair pressure is recorded, not hidden; serious/critical
        // pressure still prevents startup and stops an active test below.
        while ProcessInfo.processInfo.thermalState.rawValue>=2 {
            status="Waiting for iPhone to cool; VM stopped"
            try jsonFile(["buildID":build,"stage":"waitingForCooling","thermalState":ProcessInfo.processInfo.thermalState.rawValue,"foreground":UIApplication.shared.applicationState == .active],progressURL)
            try await Task.sleep(nanoseconds:3_000_000_000)
        }
        try? manager.removeItem(at:serial);try? manager.removeItem(at:socket)
        let before=pc_android_system_debugger_state()
        let startThermalState=ProcessInfo.processInfo.thermalState.rawValue
        guard before==0 else {throw CheckpointFailure.failed("Debugger attached; standalone checkpoint test refused")}
        let start=Date()
        var args=["qemu-system-aarch64","-nodefaults","-no-user-config","-machine","virt,gic-version=2","-cpu","cortex-a53",
                  "-accel","tcg,thread=single,tb-size=16","-smp","1","-m","256","-display","none","-monitor","none",
                  "-serial","file:"+serial.path,"-kernel",base.appendingPathComponent("kernel.Image").path,
                  "-initrd",base.appendingPathComponent("initramfs.cpio").path,"-append","console=ttyAMA0 rdinit=/init panic=-1 nokaslr",
                  "-drive","if=none,format=raw,id=checkpointDisk,file="+disk.path,"-device","virtio-blk-pci,drive=checkpointDisk",
                  "-no-reboot","-S","-qmp","unix:"+socket.path+",server=on,wait=off"]
        if restoring {args += ["-incoming","defer"]}
        let framework=base.appendingPathComponent("Frameworks/qemu-aarch64-softmmu.framework/qemu-aarch64-softmmu").path
        let launchArgs=args
        status=restoring ? "Restoring saved VM in a fresh app process" : "Booting memory/disk checkpoint fixture"
        try jsonFile(["buildID":build,"stage":restoring ? "restoring" : "capturing","debuggerBefore":before,"arguments":args,"HALLOWModified":false,"gameplayQualified":false,"fpsQualified":false],reportURL)
        let vm=Task.detached(priority:.userInitiated) {() -> Int32 in
            let storage=launchArgs.map{strdup($0)!};defer {storage.forEach{free($0)}}
            let pointers=storage.map{Optional(UnsafePointer<CChar>($0))}
            return framework.withCString{f in console.path.withCString{c in pointers.withUnsafeBufferPointer{pc_android_system_run(f,UInt32(pointers.count),$0.baseAddress,c)}}}
        }
        var ready=false,finished=false,migrationComplete=false
        var firstTickMS:Double?, firstTickFromLaunchMS:Double?, failure:String?, text=""
        var savedCounter:UInt64=0
        var incoming=false
        while Date().timeIntervalSince(start)<90 {
            try await Task.sleep(nanoseconds:250_000_000)
            text=(try? String(contentsOf:serial,encoding:.utf8)) ?? ""
            detail=String(text.suffix(3500))
            if ProcessInfo.processInfo.thermalState.rawValue>=2 {failure="Thermal guard stopped checkpoint test";break}
            if text.contains("HALLOW_CHECKPOINT_FAIL") {failure="Real guest memory/disk check failed";break}
            if !ready,manager.fileExists(atPath:socket.path) {
                do {
                    _=try qmp(socket.path,"query-status");ready=true
                    if restoring {
                        _=try qmp(socket.path,"migrate-incoming",["uri":"file:"+state.path]);incoming=true
                    } else {_=try qmp(socket.path,"cont")}
                } catch {failure=String(describing:error);break}
            }
            if restoring && incoming {
                do {
                    let reply=try qmp(socket.path,"query-status")["return"] as? [String:Any] ?? [:]
                    if reply["status"] as? String == "paused" {_=try qmp(socket.path,"cont")}
                } catch {failure=String(describing:error);break}
            }
            let ticks=counters(text)
            if !ticks.isEmpty && firstTickMS==nil {
                firstTickMS=Date().timeIntervalSince(start)*1000
                firstTickFromLaunchMS=Date().timeIntervalSince(launchStart)*1000
            }
            if restoring {
                let expected=(seal["savedCounter"] as? NSNumber)?.uint64Value ?? 0
                if ticks.count>=3 {
                    guard !text.contains("HALLOW_CHECKPOINT_BOOT"),let first=ticks.first,first>=expected,
                          zip(ticks,ticks.dropFirst()).allSatisfy({$0.1==$0.0+1}) else {failure="Guest restarted or counter continuity failed";break}
                    finished=true;break
                }
            } else if !migrationComplete,ticks.count>=3 {
                do {
                    _=try qmp(socket.path,"stop")
                    _=try qmp(socket.path,"migrate",["uri":"file:"+partial.path])
                    let deadline=Date().addingTimeInterval(30)
                    while Date()<deadline {
                        let migration=try qmp(socket.path,"query-migrate")["return"] as? [String:Any] ?? [:]
                        if migration["status"] as? String == "completed" {migrationComplete=true;break}
                        if ["failed","cancelled"].contains(migration["status"] as? String ?? "") {throw CheckpointFailure.failed("Migration: \(migration)")}
                        try await Task.sleep(nanoseconds:100_000_000)
                    }
                    guard migrationComplete else {throw CheckpointFailure.failed("Migration completion deadline")}
                    finished=true;break
                } catch {failure=String(describing:error);break}
            }
            try jsonFile(["buildID":build,"stage":restoring ? "restoring" : "capturing","serialBytes":text.utf8.count,"thermalState":ProcessInfo.processInfo.thermalState.rawValue,"foreground":UIApplication.shared.applicationState == .active],progressURL)
        }
        // All guest CPUs remain stopped after migration. qemu_cleanup closes
        // and flushes the owned disk before copying its exact paired bytes.
        socket.path.withCString{_ = pc_android_system_request_stop($0)}
        let code=await vm.value
        let after=pc_android_system_debugger_state()
        text=(try? String(contentsOf:serial,encoding:.utf8)) ?? ""
        if !restoring && finished && code==0 && before==0 && after==0 {
            do {
                savedCounter=try record(disk)[1]
                let handle=try FileHandle(forWritingTo:partial);try handle.synchronize();try handle.close()
                try manager.moveItem(at:partial,to:state)
                try manager.copyItem(at:disk,to:paired)
                seal=["formatVersion":1,"configurationSHA256":fingerprint,"stateSHA256":try digest(state),"diskSHA256":try digest(paired),"savedCounter":savedCounter,"captureBuildID":build]
                try jsonFile(seal,sealURL)
            } catch {failure=String(describing:error);finished=false}
        }
        let passed=finished && failure==nil && code==0 && before==0 && after==0
        let report:[String:Any]=["buildID":build,"stage":"finished","passed":passed,"phase":restoring ? "restore" : "capture","returnCode":code,
            "elapsedMilliseconds":Date().timeIntervalSince(start)*1000,"firstGuestTickMilliseconds":firstTickMS ?? -1,"failure":failure ?? "",
            "firstGuestTickFromLaunchMilliseconds":firstTickFromLaunchMS ?? -1,"totalFromLaunchMilliseconds":Date().timeIntervalSince(launchStart)*1000,
            "debuggerBefore":before,"debuggerAfter":after,"nativeJITSetupRequested":false,"HALLOWModified":false,"androidFrameworkBooted":false,
            "gameplayQualified":false,"fpsQualified":false,"diskPaired":passed,"checkpointBytes":((try? manager.attributesOfItem(atPath:state.path)[.size]) as? NSNumber)?.intValue ?? 0,
            "thermalState":ProcessInfo.processInfo.thermalState.rawValue,"foreground":UIApplication.shared.applicationState == .active,"serial":text,"arguments":args]
        var finalReport=report
        finalReport["startThermalState"]=startThermalState
        try jsonFile(finalReport,reportURL)
        status=passed ? (restoring ? "Saved VM memory/disk continuity passed" : "Checkpoint saved; close and reopen this app to restore") : "Checkpoint experiment stopped"
        detail=failure ?? "Kernel fixture only. Android, Winlator, GPU resources and game startup are not qualified by this result."
    }
}
