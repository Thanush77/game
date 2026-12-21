// Runs the measurements one after another and saves the results.
// Documents/results.txt  - summary to paste into the results table
// Documents/gpu_log.csv  - one row per second during the governor runs
// (Both are visible in the Files app under "On My iPhone > HallowBench".)
import UIKit
import MetalKit

final class BenchRunner: NSObject {
    // Settings
    static let targetNativeMs = 70.0        // full-screen max-settings AAA frame on A19 Pro, from the simulation
    var governorMinutes = 2.0               // chosen on the start screen: 2 (quick) or 30 (heat run)
    static let sweepShares: [Float] = [1.0, 0.5, 0.25, 0.11, 0.06]

    private var renderer: Renderer?
    private weak var label: UILabel?
    private var tick: Timer?
    private var gov = hl_governor()
    private var lines: [String] = []
    private var phase = "starting"
    private var phaseStart = 0.0
    private var step = 0
    private var govSamples: [(share: Double, scale: Float)] = []
    let logURL = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("gpu_log.csv")
    let resultURL = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("results.txt")

    func start(view: MTKView, label: UILabel) {
        UIApplication.shared.isIdleTimerDisabled = true
        guard let r = Renderer(view: view) else { label.text = "Metal setup failed"; return }
        renderer = r
        view.delegate = r
        self.label = label
        r.realOnly = true; r.pixelShare = 0.06                 // light idle scene until a test is chosen
        label.text = "HallowBench is ready.\nTap Quick test (about 5 minutes) or Heat test (about 1 hour).\nKeep the phone plugged in and don't lock it until it says DONE."
        // Started from the Mac with "-auto quick" or "-auto heat": no tap needed.
        let a = CommandLine.arguments
        if let i = a.firstIndex(of: "-auto"), i + 1 < a.count { run(governorMinutes: a[i + 1] == "heat" ? 30 : 2) }
    }

    /// Called by the start-screen buttons.
    func run(governorMinutes minutes: Double) {
        guard renderer != nil, tick == nil else { return }
        governorMinutes = minutes
        onStarted?()
        try? "time,phase,target,gpu_share,pixel_share,real_ms,upscale_ms,paint_ms,thermal\n".write(to: logURL, atomically: true, encoding: .utf8)
        var info = utsname(); uname(&info)
        let model = withUnsafePointer(to: &info.machine) { $0.withMemoryRebound(to: CChar.self, capacity: 256) { String(cString: $0) } }
        note("HallowBench results, device \(model), iOS \(UIDevice.current.systemVersion), \(Date()), governor runs of \(Int(minutes)) min")
        begin("calibrate")
        tick = Timer.scheduledTimer(withTimeInterval: 0.25, repeats: true) { [weak self] _ in self?.update() }
    }

    /// Set by the view: hides the start buttons once a run starts, shows the Share button when it is done.
    var onStarted: (() -> Void)?
    var onFinished: (() -> Void)?

    /// Add a result line and save the file at once, so an interrupted run still leaves its numbers.
    private func note(_ line: String) {
        lines.append(line)
        try? (lines.joined(separator: "\n") + "\n").write(to: resultURL, atomically: true, encoding: .utf8)
    }

    private var now: Double { ProcessInfo.processInfo.systemUptime }
    private func begin(_ p: String) { phase = p; phaseStart = now; step = 0; renderer?.timer.reset() }
    private func thermal() -> String {
        switch ProcessInfo.processInfo.thermalState {
        case .nominal: return "nominal"; case .fair: return "fair"; case .serious: return "serious"
        case .critical: return "critical"; @unknown default: return "unknown"
        }
    }

    private func update() {
        guard let r = renderer else { return }
        let t = now - phaseStart, tm = r.timer
        switch phase {
        case "calibrate":                                   // tune the scene to an AAA-sized frame
            r.realOnly = true; r.pixelShare = 1
            if t > 1.5 {
                let m = tm.median(.real)
                if m > 0 {
                    if abs(m - Self.targetNativeMs) / Self.targetNativeMs < 0.1 || step >= 14 {
                        note(String(format: "Calibration: %u lights, %u detail octaves -> full-screen real frame %.1f ms (target %.0f ms)",
                                            r.lightCount, r.octaves, m, Self.targetNativeMs))
                        begin("sweep"); return
                    }
                    let ratio = Self.targetNativeMs / m
                    let next = UInt32(min(Double(Renderer.maxLights), max(1, Double(r.lightCount) * ratio)))
                    if next == r.lightCount && ratio > 1 && r.octaves < 8 { r.octaves += 1 } else { r.lightCount = next }
                }
                step += 1; phaseStart = now; tm.reset()
            }
        case "sweep":                                       // real frames at each pixel share
            let share = Self.sweepShares[step]
            r.realOnly = true; r.pixelShare = share
            if t > 0.5 && t < 0.75 { tm.reset() }
            if t > 3.5 {
                note(String(format: "Real frame at %5.1f%% of the pixels: %6.2f ms   (upscale + present %5.2f ms, %@)",
                                    share * 100, tm.median(.real), tm.median(.upscale), r.scalerNote))
                step += 1; phaseStart = now; tm.reset()
                if step >= Self.sweepShares.count { begin("paint") }
            }
        case "paint":                                       // cost of one painted frame
            r.realOnly = false; r.pixelShare = 0.25
            if t > 1 && t < 1.25 { tm.reset() }
            if t > 7 {
                note(String(format: "Painted frame: %.2f ms   Upscale + present: %.2f ms   Real frame at 25%%: %.2f ms",
                                    tm.median(.paint), tm.median(.upscale), tm.median(.real)))
                startGovernor(0.20)
            }
        case "gov":
            logRow()
            if t > governorMinutes * 60 { finishGovernor() }
        default: break
        }
        label?.text = String(format: "%@  %.0f s\nGPU %.0f%%   pixels %.1f%%   real %.1f ms   paint %.2f ms   lights %u   heat %@\n",
                             phase, t, tm.lastShare * 100, r.pixelShare * 100, tm.lastMs(.real), tm.lastMs(.paint),
                             r.lightCount, thermal()) + lines.suffix(8).joined(separator: "\n")
    }

    private var govTarget = 0.2
    private var lastLog = 0.0
    private func startGovernor(_ target: Double) {
        guard let r = renderer else { return }
        govTarget = target; govSamples = []
        hl_gov_init(&gov, target, 30, 3)
        r.realOnly = false; r.pixelShare = gov.scale
        r.onCycle = { [weak self] realMs, paintMs in
            guard let self, let r = self.renderer else { return }
            hl_gov_report(&self.gov, realMs, paintMs, 0)
            r.pixelShare = self.gov.scale
        }
        begin("gov")
    }

    private func logRow() {
        guard let r = renderer, now - lastLog >= 1 else { return }
        lastLog = now
        let tm = r.timer
        govSamples.append((tm.lastShare, r.pixelShare))
        let row = String(format: "%.0f,gov%.0f,%.2f,%.3f,%.4f,%.3f,%.3f,%.3f,%@\n", Date().timeIntervalSince1970, govTarget * 100,
                         govTarget, tm.lastShare, r.pixelShare, tm.lastMs(.real), tm.lastMs(.upscale), tm.lastMs(.paint), thermal())
        if let h = try? FileHandle(forWritingTo: logURL) { h.seekToEndOfFile(); h.write(Data(row.utf8)); try? h.close() }
    }

    private func finishGovernor() {
        let s = govSamples.dropFirst(10)
        let avgShare = s.map(\.share).reduce(0, +) / Double(max(1, s.count))
        let scales = s.map(\.scale).sorted()
        let median = scales.isEmpty ? 0 : scales[scales.count / 2]
        note(String(format: "Governor at %.0f%%: average GPU %.1f%%, pixels drawn median %.1f%% (min %.1f%%, max %.1f%%), heat at end: %@%@",
                            govTarget * 100, avgShare * 100, median * 100, (scales.first ?? 0) * 100, (scales.last ?? 0) * 100,
                            thermal(), gov.over_budget != 0 ? ", OVER BUDGET: painted frames alone exceed the target" : ""))
        renderer?.onCycle = nil
        if govTarget < 0.3 { startGovernor(0.40) } else { finish() }
    }

    private func finish() {
        phase = "done"
        tick?.invalidate()
        note("DONE")
        let text = lines.joined(separator: "\n") + "\n"
        try? text.write(to: resultURL, atomically: true, encoding: .utf8)
        label?.text = "DONE - tap Share results to send them (also in Files > On My iPhone > HallowBench)\n" + text
        print(text)
        onFinished?()
    }
}
