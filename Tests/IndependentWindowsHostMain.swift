import Foundation
import RuntimeCore

final class HostWindowsSink: IndependentWindowsSink {
    private(set) var frames = 0
    private(set) var firstPixels = Data()
    private(set) var output = Data()
    var input: [PCIWMessage] = []
    var rejectFrames = false
    func present(width: UInt32, height: UInt32, stride: UInt32, data: Data) -> Bool {
        guard width == 160, height == 90, stride == 640, data.count == 57_600, !rejectFrames else { return false }
        if frames == 0 { firstPixels = data }
        frames += 1
        return true
    }
    func pollInput() -> PCIWMessage? { input.isEmpty ? nil : input.removeFirst() }
    func console(_ data: Data) -> Bool { output.append(data); return output.count <= 4096 }
    func pixel(_ x: Int, _ y: Int) -> UInt32 {
        let offset = (y * 160 + x) * 4
        guard offset >= 0, offset <= firstPixels.count-4 else { return 0 }
        return (0..<4).reduce(0) { $0 | UInt32(firstPixels[offset+$1]) << ($1*8) }
    }
}

@main struct IndependentWindowsHostMain {
    static func main() throws {
        let arguments = CommandLine.arguments
        let data = try Data(contentsOf: URL(fileURLWithPath: arguments[1]))
        if arguments.contains("--preflight") {
            let report = try PEWindowsLauncher.preflight(data: data)
            try JSONEncoder().encode(report).write(to: URL(fileURLWithPath: arguments[2]))
            print("Preflight: \(report.bindings.count) supported imports; \(report.unsupportedImports.count) unsupported imports.")
            return
        }
        var cases: [[String: Any]] = []
        for (index, base) in [UInt64(0x140000000), 0x150000000, 0x190000000].enumerated() {
            let sink = HostWindowsSink()
            var down = PCIWMessage(); down.message = 0x100; down.w_param = 0x27
            sink.input = [down]
            let result = try IndependentWindowsSession.run(executable: data, sink: sink, loadBase: base)
            let expected = "INDEPENDENT_WINDOWS_GAME_STARTED\nINDEPENDENT_WINDOWS_GAME_FINISHED\n"
            let valid = result["status"] as? Int32 == 0 && result["exitCode"] as? UInt32 == 0 &&
                sink.frames >= 2 && result["frames"] as? UInt64 == UInt64(sink.frames) &&
                String(data: sink.output, encoding: .utf8) == expected &&
                sink.pixel(69, 80) == 0xff65eeac && sink.pixel(66, 80) == 0xff101b2b &&
                sink.pixel(42, 31) == 0xffffdb6e && sink.pixel(2, 50) == 0xff7cd4de
            var item = result; item["case"] = index; item["base"] = String(base, radix: 16)
            let hasTLS = arguments[1].hasSuffix("threaded-game.exe")
            let validTLS = !hasTLS || (result["staticTLSInitializations"] as? UInt32 == 2 &&
                result["staticTLSCallbacks"] as? UInt32 == 4 && result["threadsCreated"] as? UInt32 == 1 &&
                result["threadsExited"] as? UInt32 == 1)
            item["passed"] = valid && validTLS; cases.append(item)
        }
        let rejecting = HostWindowsSink(); rejecting.rejectFrames = true
        let rejected = try IndependentWindowsSession.run(executable: data, sink: rejecting)
        let hostFailurePreserved = rejected["status"] as? Int32 == 6 && rejecting.frames == 0 &&
            rejected["engineError"] as? Int32 == 0
        let budgetSink = HostWindowsSink()
        let budget = try IndependentWindowsSession.run(executable: data, sink: budgetSink, milliseconds: 20)
        let budgetStops = budget["status"] as? Int32 == 5
        let passed = cases.allSatisfy { $0["passed"] as? Bool == true } && hostFailurePreserved && budgetStops
        let report: [String: Any] = ["passed": passed, "cases": cases,
            "hostFrameRejectionPreserved": hostFailurePreserved, "wallBudgetStopsGuest": budgetStops,
            "physicalIPhoneTested": false, "gtaVTested": false,
            "scope": "MAC: complete original Windows mini-game, independent API/TCI backend"]
        let json = try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys])
        try json.write(to: URL(fileURLWithPath: arguments[2]))
        print("Independent Windows game: \(passed ? "PASS" : "FAIL"); Wine/FEX absent; iPhone/GTA untested.")
        if !passed { exit(1) }
    }
}
