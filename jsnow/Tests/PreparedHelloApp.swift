import SwiftUI
import Foundation
import CryptoKit
import Darwin

@main struct PreparedHelloApp: App {
    var body: some Scene { WindowGroup { PreparedHelloView() } }
}

private struct PreparedHelloView: View {
    @State private var started = false
    @State private var output = "Preparing the Windows hello-world demonstration…"
    var body: some View {
        VStack(spacing: 18) {
            Text("JSNOW · M3").font(.title)
            Text(output).font(.system(.body, design: .monospaced))
            Text("Windows x64 → prepared ARM64").font(.caption)
        }.padding().task {
            guard !started else { return }
            started = true
            output = await Task.detached(priority: .userInitiated) { PreparedHelloRun.run() }.value
        }
    }
}

private enum PreparedHelloRun {
    static func execute(_ data: Data) -> (Int32, JNPreparedResult, String) {
        var result = JNPreparedResult()
        let status = data.withUnsafeBytes { raw in
            jn_prepared_run(raw.baseAddress?.assumingMemoryBound(to: UInt8.self), raw.count, &result)
        }
        let count = min(Int(result.output_bytes), MemoryLayout.size(ofValue: result.output))
        let output = withUnsafeBytes(of: &result.output) { String(decoding: $0.prefix(count), as: UTF8.self) }
        return (status, result, output)
    }

    static func run() -> String {
        let reportURL = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("jsnow-prepared-hello.json")
        let before = jn_cpu_debugger_state()
        var report: [String: Any] = ["schema": "jsnow.prepared-hello-device/1", "runID": UUID().uuidString,
            "build": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") ?? "unknown",
            "preparedCase": Bundle.main.object(forInfoDictionaryKey: "JSnowPreparedCase") ?? "hello",
            "processID": ProcessInfo.processInfo.processIdentifier, "debuggerBefore": before,
            "scope": "Owned Windows console PE prepared before signing; no GTA or gameplay measurement",
            "runtimeCodeGeneration": false, "gameplayQualified": false, "fpsQualified": false]
        var hardware = utsname(); uname(&hardware)
        let hardwareCount = MemoryLayout.size(ofValue: hardware.machine)
        report["hardwareModel"] = withUnsafePointer(to: &hardware.machine) {
            $0.withMemoryRebound(to: CChar.self, capacity: hardwareCount) { String(cString: $0) }
        }
        func persist() {
            if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys, .prettyPrinted]) {
                try? data.write(to: reportURL, options: .atomic)
            }
        }
        do {
            guard before == 0, let inputURL = Bundle.main.url(forResource: "hello", withExtension: "exe"),
                  let manifestURL = Bundle.main.url(forResource: "preparation", withExtension: "json") else {
                throw NSError(domain: "JSnowM3", code: 1)
            }
            let original = try Data(contentsOf: inputURL)
            let manifest = try JSONSerialization.jsonObject(with: Data(contentsOf: manifestURL)) as? [String: Any]
            let inputSHA = SHA256.hash(data: original).map { String(format: "%02x", $0) }.joined()
            guard manifest?["inputSHA256"] as? String == inputSHA else { throw NSError(domain: "JSnowM3", code: 2) }
            report["inputSHA256"] = inputSHA
            let began = ProcessInfo.processInfo.systemUptime
            let (status, result, text) = execute(original)
            report["milliseconds"] = (ProcessInfo.processInfo.systemUptime - began) * 1000
            report["nativeInstructions"] = result.native_instructions
            report["interpreterInstructions"] = result.interpreter_instructions
            report["apiCalls"] = result.api_calls
            report["windowsExitCode"] = result.exit_code
            report["windowsExited"] = result.exited
            report["runtimeStatus"] = status
            report["output"] = text
            let (secondStatus, secondResult, secondText) = execute(original)
            let repeated = secondStatus == status && secondText == text && secondResult.native_instructions == result.native_instructions
                && secondResult.api_calls == result.api_calls && secondResult.exit_code == result.exit_code
            report["freshContextRepeatMatched"] = repeated
            var changed = original; changed[changed.count - 1] ^= 1
            let (changedStatus, rejected, _) = execute(changed)
            let mutationRejected = changedStatus == Int32(JN_PREPARED_INPUT) && rejected.native_instructions == 0 && rejected.api_calls == 0
            report["changedInputRejectedBeforeExecution"] = mutationRejected
            report["debuggerAfter"] = jn_cpu_debugger_state()
            let passed = status == 0 && result.exited == 1 && result.exit_code == 0 && result.native_instructions > 0
                && result.interpreter_instructions == 0 && result.api_calls == 3 && text == "JSNOW: hello from Windows x64!\r\n"
                && repeated && mutationRejected && jn_cpu_debugger_state() == 0
            report["passed"] = passed; report["status"] = passed ? "PREPARED_ARM64_WINDOWS_HELLO_PASS" : "PREPARED_ARM64_WINDOWS_HELLO_FAILED"
            persist()
            return passed ? text + "\nNative instructions: \(result.native_instructions)\nInterpreter instructions: \(result.interpreter_instructions)\nWindows exit: \(result.exit_code)" : "Prepared Windows program failed. Report saved."
        } catch {
            report["passed"] = false; report["status"] = "PREPARATION_DEMONSTRATION_ERROR"
            report["error"] = String(describing: error); persist()
            return "Preparation demonstration stopped. Report saved."
        }
    }
}
