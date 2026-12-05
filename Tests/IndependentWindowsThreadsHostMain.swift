// SPDX-License-Identifier: MIT
import Foundation
import RuntimeCore

final class ThreadHostSink: IndependentWindowsSink {
    func present(width: UInt32, height: UInt32, stride: UInt32, data: Data) -> Bool { false }
    func pollInput() -> PCIWMessage? { nil }
    func console(_ data: Data) -> Bool { false }
}
@main struct IndependentWindowsThreadsHostMain {
    static func main() throws {
        let folder=URL(fileURLWithPath:CommandLine.arguments[1])
        var cases=[[String:Any]]()
        for base in [UInt64(0x140000000),0x150000000,0x190000000] {
            for repeatIndex in 0..<5 {
                let executable=try Data(contentsOf:folder.appendingPathComponent("threads.exe"))
                let immutable=executable
                var item=try IndependentWindowsSession.run(executable:executable,sink:ThreadHostSink(),loadBase:base)
                let passed=item["status"] as? Int32 == 0 && item["exitCode"] as? UInt32 == 0 &&
                    item["threadsCreated"] as? UInt32 == 9 && item["threadsExited"] as? UInt32 == 9 &&
                    (item["threadSwitches"] as? UInt32 ?? 0)>7 &&
                    (item["waitCompletions"] as? UInt32 ?? 0)>=7 &&
                    item["nativeGuestExecutablePages"] as? UInt32 == 0 && executable==immutable
                item["case"]="threads"; item["base"]=String(base,radix:16)
                item["repeat"]=repeatIndex; item["passed"]=passed; cases.append(item)
            }
        }
        for (name,status,code,milliseconds,created) in [
            ("invalid-entry",Int32(4),UInt32(0),UInt32(1000),UInt32(1)),
            ("deadlock",Int32(5),UInt32(0),UInt32(30),UInt32(0)),
            ("thread-limit",Int32(0),UInt32(0),UInt32(1000),UInt32(15)),
            ("main-exits",Int32(0),UInt32(45),UInt32(1000),UInt32(1))
        ] {
            let executable=try Data(contentsOf:folder.appendingPathComponent(name+".exe"))
            var item=try IndependentWindowsSession.run(executable:executable,sink:ThreadHostSink(),milliseconds:milliseconds)
            var passed=item["status"] as? Int32 == status && item["exitCode"] as? UInt32 == code &&
                item["threadsCreated"] as? UInt32 == created
            if name=="invalid-entry" { passed = passed && item["faultAddress"] as? String == "1" }
            if name=="deadlock" { passed = passed && (item["runMilliseconds"] as? Double ?? .infinity)<500 }
            item["case"]=name; item["passed"]=passed; cases.append(item)
        }
        for name in ["static-tls", "static-tls-exit", "static-tls-loader"] {
            let executable=try Data(contentsOf:folder.appendingPathComponent(name+".exe"))
            let immutable=executable
            for base in [UInt64(0x140000000),0x150000000,0x190000000] {
                var item=try IndependentWindowsSession.run(executable:executable,sink:ThreadHostSink(),loadBase:base)
                let passed=item["status"] as? Int32 == 0 && item["exitCode"] as? UInt32 == 0 &&
                    item["staticTLSInitializations"] as? UInt32 == 3 && item["staticTLSCallbacks"] as? UInt32 == 12 &&
                    item["threadsCreated"] as? UInt32 == 2 && item["threadsExited"] as? UInt32 == 2 && executable==immutable
                item["case"]=name; item["base"]=String(base,radix:16); item["passed"]=passed; cases.append(item)
            }
        }
        for (name,status,address,milliseconds) in [
            ("static-tls-fault",Int32(4),"123",UInt32(1000)),
            ("static-tls-deadlock",Int32(5),"0",UInt32(30)),
            ("static-tls-retired",Int32(4),"74200000",UInt32(1000))
        ] {
            let executable=try Data(contentsOf:folder.appendingPathComponent(name+".exe"))
            var item=try IndependentWindowsSession.run(executable:executable,sink:ThreadHostSink(),milliseconds:milliseconds)
            var passed=item["status"] as? Int32 == status
            if name=="static-tls-retired" {
                passed=passed && ["74200000","74400000"].contains(item["faultAddress"] as? String ?? "")
            } else if status==4 { passed=passed && item["faultAddress"] as? String == address }
            if status==5 { passed=passed && (item["runMilliseconds"] as? Double ?? .infinity)<500 }
            item["case"]=name; item["passed"]=passed; cases.append(item)
        }
        let passed=cases.allSatisfy { $0["passed"] as? Bool == true }
        let report:[String:Any]=["passed":passed,"cases":cases,
            "scope":"MAC: original Win64 threads/events/TLS through serialized TCI; not GTA or physical iPhone",
            "gtaVTested":false,"physicalIPhoneTested":false,"wineUsed":false,"fexUsed":false]
        try JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys])
            .write(to:folder.appendingPathComponent("thread-report.json"))
        print("Win64 thread workload: \(passed ? "PASS" : "FAIL"), \(cases.count) cases. GTA/iPhone untested.")
        if !passed { exit(1) }
    }
}
