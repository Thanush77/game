// SPDX-License-Identifier: GPL-3.0-or-later
import SwiftUI
import CoreGraphics
import Darwin
import RuntimeCore

/// Development acceptance screen. The normal library and account remain intact.
@MainActor final class HaloPhase3Model: ObservableObject {
    @Published var status = "Preparing original guest…"
    @Published var image: CGImage?
    @Published var frames = 0
    @Published var paused = false
    @Published var finished = false
    private var machine: HaloTinyMachine?
    private var timer: Timer?
    private var start = 0.0, initialCPU = 0.0
    private var times: [Double] = []
    private var x = 0, y = 0, touches = 0
    private var transfer: [String: Any] = [:]
    private var runStarted = false
    private let id = UUID().uuidString
    private var firstPosition: [Int32] = [], finalPosition: [Int32] = []
    private static func cpuSeconds() -> Double {
        var usage = rusage()
        guard getrusage(RUSAGE_SELF, &usage) == 0 else { return 0 }
        return Double(usage.ru_utime.tv_sec + usage.ru_stime.tv_sec)
            + Double(usage.ru_utime.tv_usec + usage.ru_stime.tv_usec) / 1_000_000
    }
    private var folder: URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("HallowLab")
    }
    func prepare(telegram: Bool) async {
        guard !runStarted else { return }; runStarted = true
        do {
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            let encoder = JSONEncoder(); encoder.outputFormatting = [.sortedKeys]
            var capsule = try encoder.encode(HaloGuestCapsule(program: .originalGame))
            if telegram {
                status = "Restoring original guest from your Telegram storage…"
                let url = folder.appendingPathComponent("phase3-original-capsule.json")
                try capsule.write(to: url, options: .atomic)
                (capsule, transfer) = try await HallowArenaTelegram.roundTrip(artifactURL: url, capsule: true)
            }
            try Task.checkCancellation()
            machine = try HaloTinyMachine(program: HaloGuestCapsule.open(capsule))
            firstPosition = Array(machine!.registers.prefix(2))
            status = "Original software guest · touch to move"
            start = ProcessInfo.processInfo.systemUptime; initialCPU = Self.cpuSeconds()
            timer = Timer.scheduledTimer(withTimeInterval: 1.0 / 60, repeats: true) { [weak self] _ in
                Task { @MainActor in self?.tick() }
            }
        } catch { status = "Guest preparation failed"; finish("preparation-failed") }
    }
    func steer(x: Double, y: Double, release: Bool = false) {
        guard !finished, !paused else { return }
        self.x = release ? 0 : (x > 0.15 ? 1 : x < -0.15 ? -1 : 0)
        self.y = release ? 0 : (y > 0.15 ? 1 : y < -0.15 ? -1 : 0)
        touches += 1
    }
    func pause() { paused.toggle(); x = 0; y = 0 }
    private func tick() {
        guard !finished, machine != nil else { return }
        let now = ProcessInfo.processInfo.systemUptime
        if ProcessInfo.processInfo.thermalState.rawValue >= 2 { finish("thermal-stop"); return }
        if now - start >= 16 { finish("validation-complete"); return }
        guard !paused else { return }
        do {
            let began = ProcessInfo.processInfo.systemUptime
            let scripted = touches == 0
            try machine!.frame(x: scripted ? (frames % 180 < 90 ? 1 : -1) : x,
                               y: scripted ? (frames % 240 < 120 ? 1 : -1) : y)
            times.append((ProcessInfo.processInfo.systemUptime - began) * 1000)
            let p = machine!.program
            let data = Data(machine!.pixels)
            if let provider = CGDataProvider(data: data as CFData) {
                image = CGImage(width: p.width, height: p.height, bitsPerComponent: 8, bitsPerPixel: 32,
                    bytesPerRow: p.width * 4, space: CGColorSpaceCreateDeviceRGB(),
                    bitmapInfo: [.byteOrder32Little, CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedFirst.rawValue)],
                    provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent)
            }
            frames += 1; finalPosition = Array(machine!.registers.prefix(2))
        } catch { finish("guest-fault") }
    }
    func finish(_ reason: String) {
        guard !finished else { return }; finished = true; timer?.invalidate(); timer = nil
        let elapsed = start > 0 ? ProcessInfo.processInfo.systemUptime - start : 0
        let sorted = times.sorted()
        let maximumMS: Double = sorted.last ?? 0
        func q(_ f: Double) -> Double { sorted.isEmpty ? 0 : sorted[min(sorted.count-1, Int(Double(sorted.count-1)*f))] }
        let cpu = start > 0 ? max(0, Self.cpuSeconds() - initialCPU) : 0
        let report: [String: Any] = [
            "schema": "halo.phase3.ios/1", "sessionID": id, "reason": reason,
            "buildID": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown",
            "executionHardware": "iPhone CPU: interpreted original guest and software rasterizer; system display compositor",
            "guestISA": "halo-tiny-vm (not Windows/x64/AAA)", "jitRequired": false,
            "framesComputed": frames, "wallSeconds": elapsed, "computeCadenceHz": elapsed > 0 ? Double(frames)/elapsed : 0,
            "guestFrameMedianMs": q(0.5), "guestFrameP95Ms": q(0.95), "guestFrameMaxMs": maximumMS,
            "processCPUSeconds": cpu, "processCPUPercentOneCore": elapsed > 0 ? 100*cpu/elapsed : 0,
            "logicalProcessors": ProcessInfo.processInfo.activeProcessorCount,
            "touchEvents": touches, "scriptedControls": touches == 0,
            "initialPosition": firstPosition.map(Int.init), "finalPosition": finalPosition.map(Int.init),
            "footprintBytes": HostMetrics.sample().physicalFootprintBytes ?? 0,
            "thermalAtEnd": HostMetrics.sample().thermalState,
            "telegramTransfer": transfer, "gpuUtilizationMeasured": false, "batteryEnergyMeasured": false,
            "physicalDisplayFPSMeasured": false, "gtaGameplay": false]
        // JSONSerialization raises an Objective-C exception for unsupported
        // boxed Swift values; Swift's try? cannot catch that exception.
        let serializable: [String: Any] = JSONSerialization.isValidJSONObject(report) ? report : [
            "schema": "halo.phase3.ios/1", "reason": "invalid-report-values", "sessionID": id,
            "invalidFields": report.keys.filter { !JSONSerialization.isValidJSONObject(["value": report[$0]!]) }.sorted()]
        if let data = try? JSONSerialization.data(withJSONObject: serializable, options: [.sortedKeys, .prettyPrinted]) {
            try? data.write(to: folder.appendingPathComponent("phase3-local-\(id).json"), options: .atomic)
            try? data.write(to: folder.appendingPathComponent("latest-phase3-local.json"), options: .atomic)
        }
        if reason == "validation-complete" { status = "Guest validation complete" }
    }
}

struct HaloPhase3View: View {
    let telegram: Bool
    let onExit: () -> Void
    @StateObject private var model = HaloPhase3Model()
    var body: some View {
        VStack(spacing: 18) {
            Text("HALLOW Engine Lab").font(.title2.bold())
            Text(model.status).font(.callout).multilineTextAlignment(.center)
            GeometryReader { geometry in
                Group {
                    if let image = model.image {
                        Image(decorative: image, scale: 1).resizable().interpolation(.none)
                    } else { Color.black }
                }.contentShape(Rectangle()).gesture(DragGesture(minimumDistance: 0)
                    .onChanged { v in model.steer(x: Double(2*v.location.x/max(1,geometry.size.width)-1),
                                                  y: Double(2*v.location.y/max(1,geometry.size.height)-1)) }
                    .onEnded { _ in model.steer(x: 0, y: 0, release: true) })
            }.aspectRatio(16/9, contentMode: .fit)
            HStack(spacing: 35) {
                Button(model.paused ? "Resume" : "Pause") { model.pause() }.disabled(model.finished)
                Button("Exit") { model.finish("user-exit"); onExit() }
            }.buttonStyle(.borderedProminent)
        }.padding().preferredColorScheme(.dark)
            .task { await model.prepare(telegram: telegram) }
            .onDisappear { model.finish("view-disappeared") }
    }
}
