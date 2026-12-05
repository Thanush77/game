// JSNOW neural world probe: runs the Core ML world models on the iPhone and measures them.
// LibreQuake pipeline models (approximation; not GTA, not a PC game). On launch it benchmarks every
// model x compute-unit pair, then a paced 120 Hz sustained run, writes Documents/probe-results.json,
// then switches to touch-controlled play with the one-pass model.
import CoreML
import SwiftUI
import UIKit

let H = 96, W = 160, FRAME = 3 * 96 * 160

@main struct ProbeApp: App {
    var body: some Scene { WindowGroup { ContentView() } }
}

struct Controls { var move = SIMD2<Float>(0, 0); var look = SIMD2<Float>(0, 0); var fire = false; var jump = false }

final class Runner {
    let model: MLModel
    let context: MLMultiArray, action: MLMultiArray
    var noisePool: [MLMultiArray] = []
    var noiseIndex = 0
    let noiseName = "noise"

    init(url: URL, units: MLComputeUnits, seed: [UInt8], noiseChannels: Int) throws {
        let cfg = MLModelConfiguration(); cfg.computeUnits = units
        model = try MLModel(contentsOf: url, configuration: cfg)
        context = try MLMultiArray(shape: [1, 4, 3, NSNumber(value: H), NSNumber(value: W)], dataType: .float16)
        action = try MLMultiArray(shape: [1, 7], dataType: .float16)
        let c = context.dataPointer.bindMemory(to: Float16.self, capacity: 4 * FRAME)
        for t in 0..<4 { for y in 0..<H { for x in 0..<W { for ch in 0..<3 {   // HWC uint8 -> CHW [-1, 1]
            c[t * FRAME + ch * H * W + y * W + x] = Float16(Float(seed[((t * H + y) * W + x) * 3 + ch]) / 127.5 - 1)
        } } } }
        var rng = SystemRandomNumberGenerator()
        for _ in 0..<8 {  // Host-owned Gaussian noise (Box-Muller), rotated; see receipt note.
            let n = try MLMultiArray(shape: [1, NSNumber(value: noiseChannels), NSNumber(value: H), NSNumber(value: W)], dataType: .float16)
            let p = n.dataPointer.bindMemory(to: Float16.self, capacity: noiseChannels * H * W)
            for i in 0..<(noiseChannels * H * W) {
                let u1 = Float.random(in: 1e-7..<1, using: &rng), u2 = Float.random(in: 0..<1, using: &rng)
                p[i] = Float16(sqrt(-2 * log(u1)) * cos(2 * .pi * u2))
            }
            noisePool.append(n)
        }
        setAction(Controls())
    }

    func setAction(_ c: Controls) {
        let a = action.dataPointer.bindMemory(to: Float16.self, capacity: 7)
        let v: [Float] = [c.move.x, c.move.y, c.look.x, c.look.y, c.fire ? 1 : 0, c.jump ? 1 : 0, 0.05]
        for i in 0..<7 { a[i] = Float16(v[i]) }
    }

    /// One autoregressive step: predict the next frame and shift it into the context.
    func step() throws -> MLMultiArray {
        noiseIndex = (noiseIndex + 1) % noisePool.count
        let input = try MLDictionaryFeatureProvider(dictionary: [
            "context": MLFeatureValue(multiArray: context), "action": MLFeatureValue(multiArray: action),
            noiseName: MLFeatureValue(multiArray: noisePool[noiseIndex])])
        guard let out = try model.prediction(from: input).featureValue(for: "frame")?.multiArrayValue,
              out.dataType == .float16 else { throw NSError(domain: "probe", code: 1) }
        let c = context.dataPointer.bindMemory(to: Float16.self, capacity: 4 * FRAME)
        memmove(c, c + FRAME, 3 * FRAME * MemoryLayout<Float16>.size)
        let s = out.strides.map { $0.intValue }
        out.withUnsafeBufferPointer(ofType: Float16.self) { o in
            if s == [FRAME, H * W, W, 1] { memcpy(c + 3 * FRAME, o.baseAddress!, FRAME * MemoryLayout<Float16>.size) }
            else { for ch in 0..<3 { for y in 0..<H { for x in 0..<W {
                c[3 * FRAME + ch * H * W + y * W + x] = o[ch * s[1] + y * s[2] + x * s[3]] } } } }
        }
        return out
    }

    func lastFrameImage() -> UIImage? {
        let c = context.dataPointer.bindMemory(to: Float16.self, capacity: 4 * FRAME)
        var px = [UInt8](repeating: 255, count: H * W * 4)
        for i in 0..<(H * W) { for ch in 0..<3 {
            px[i * 4 + ch] = UInt8(max(0, min(255, (Float(c[3 * FRAME + ch * H * W + i]) + 1) * 127.5)))
        } }
        guard let provider = CGDataProvider(data: Data(px) as CFData),
              let cg = CGImage(width: W, height: H, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: W * 4,
                               space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipLast.rawValue),
                               provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent) else { return nil }
        return UIImage(cgImage: cg)
    }
}

func cpuSeconds() -> Double {
    var u = rusage(); getrusage(RUSAGE_SELF, &u)
    return Double(u.ru_utime.tv_sec + u.ru_stime.tv_sec) + Double(u.ru_utime.tv_usec + u.ru_stime.tv_usec) / 1e6
}

func thermalName() -> String {
    switch ProcessInfo.processInfo.thermalState {
    case .nominal: return "nominal"; case .fair: return "fair"; case .serious: return "serious"; case .critical: return "critical"
    @unknown default: return "unknown" }
}

final class Probe: ObservableObject {
    @Published var lines: [String] = []
    @Published var image: UIImage?
    @Published var playing = false
    @Published var fps = 0.0
    var controls = Controls()
    let seed: [UInt8]
    let cores = ProcessInfo.processInfo.activeProcessorCount

    init() {
        let url = Bundle.main.url(forResource: "context", withExtension: "rgb")!
        seed = [UInt8](try! Data(contentsOf: url))
    }

    func say(_ s: String) { print("PROBE " + s); DispatchQueue.main.async { self.lines.append(s) } }

    func modelURL(_ name: String) -> URL { Bundle.main.url(forResource: name, withExtension: "mlmodelc")! }

    func run() {
        DispatchQueue.global(qos: .userInteractive).async { self.benchmark(); self.play() }
    }

    func benchmark() {
        var results: [[String: Any]] = []
        let units: [(String, MLComputeUnits)] = [("all", .all), ("cpuAndNeuralEngine", .cpuAndNeuralEngine),
                                                  ("cpuAndGPU", .cpuAndGPU), ("cpuOnly", .cpuOnly)]
        say("device \(UIDevice.current.model) iOS \(UIDevice.current.systemVersion) cores \(cores) thermal \(thermalName())")
        for (name, channels, budget) in [("OneStep", 1, 4.0), ("Diffusion", 3, 6.0)] {
            for (unitName, unit) in units {
                do {
                    let t0 = CFAbsoluteTimeGetCurrent()
                    let r = try Runner(url: modelURL(name), units: unit, seed: seed, noiseChannels: channels)
                    let load = CFAbsoluteTimeGetCurrent() - t0
                    for _ in 0..<3 { _ = try r.step() }
                    var times: [Double] = []; let cpu0 = cpuSeconds(); let w0 = CFAbsoluteTimeGetCurrent()
                    while times.count < 300 && (CFAbsoluteTimeGetCurrent() - w0 < budget || times.count < 3) {
                        let t = CFAbsoluteTimeGetCurrent(); _ = try r.step(); times.append(CFAbsoluteTimeGetCurrent() - t)
                    }
                    let wall = CFAbsoluteTimeGetCurrent() - w0, cpu = cpuSeconds() - cpu0
                    times.sort()
                    let med = times[times.count / 2] * 1000, p95 = times[min(times.count - 1, Int(Double(times.count) * 0.95))] * 1000
                    results.append(["model": name, "units": unitName, "frames": times.count, "loadSeconds": load,
                                    "medianMs": med, "p95Ms": p95, "maxFPSUnpaced": 1000 / med,
                                    "cpuCoresBusyAvg": cpu / wall, "thermal": thermalName()])
                    say(String(format: "%@ %@: median %.2f ms p95 %.2f ms (%.0f FPS max) CPU %.2f cores load %.1fs",
                               name, unitName, med, p95, 1000 / med, cpu / wall, load))
                } catch { say("\(name) \(unitName) FAILED \(error)"); results.append(["model": name, "units": unitName, "error": "\(error)"]) }
            }
        }
        var sustained: [[String: Any]] = []
        for (hz, seconds) in [(120.0, 60.0), (60.0, 30.0)] {
            do {
                let r = try Runner(url: modelURL("OneStep"), units: .all, seed: seed, noiseChannels: 1)
                for _ in 0..<3 { _ = try r.step() }
                let thermalStart = thermalName(); let interval = 1 / hz
                var busy = 0.0, frames = 0, late = 0; let cpu0 = cpuSeconds(); let w0 = CFAbsoluteTimeGetCurrent()
                var next = w0
                while CFAbsoluteTimeGetCurrent() - w0 < seconds {
                    let t = CFAbsoluteTimeGetCurrent(); _ = try r.step(); let e = CFAbsoluteTimeGetCurrent()
                    busy += e - t; frames += 1; next += interval
                    if e < next { Thread.sleep(forTimeInterval: next - e) } else { late += 1; next = e }
                }
                let wall = CFAbsoluteTimeGetCurrent() - w0, cpu = cpuSeconds() - cpu0
                sustained.append(["model": "OneStep", "units": "all", "targetHz": hz, "seconds": wall, "achievedFPS": Double(frames) / wall,
                                  "framesLate": late, "inferenceDutyCycle": busy / wall, "cpuCoresBusyAvg": cpu / wall,
                                  "cpuShareOfAllCores": cpu / wall / Double(cores), "thermalStart": thermalStart, "thermalEnd": thermalName()])
                say(String(format: "sustained %.0f Hz %.0fs: %.1f FPS, late %d, inference duty %.1f%%, CPU %.2f cores (%.1f%% of %d), thermal %@->%@",
                           hz, wall, Double(frames) / wall, late, 100 * busy / wall, cpu / wall, 100 * cpu / wall / Double(cores), cores, thermalStart, thermalName()))
            } catch { say("sustained \(hz) FAILED \(error)") }
        }
        let receipt: [String: Any] = [
            "kind": "jsnow-neural-iphone-probe", "createdUTC": ISO8601DateFormatter().string(from: Date()),
            "device": UIDevice.current.model, "systemVersion": UIDevice.current.systemVersion, "cpuCores": cores,
            "weights": "structure-only exports (cost is independent of trained values); LibreQuake approximation, not GTA, not a PC game",
            "notes": "inferenceDutyCycle = wall time inside Core ML predict / wall time; GPU/ANE utilization is not observable from the app. Noise is a rotated pool of 8 host-generated Gaussian arrays.",
            "unpaced": results, "sustained": sustained]
        if let data = try? JSONSerialization.data(withJSONObject: receipt, options: [.prettyPrinted, .sortedKeys]) {
            let url = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("probe-results.json")
            try? data.write(to: url); say("wrote \(url.lastPathComponent)")
        }
    }

    func play() {
        guard let r = try? Runner(url: modelURL("OneStep"), units: .all, seed: seed, noiseChannels: 1) else { say("play load failed"); return }
        DispatchQueue.main.async { self.playing = true }
        var count = 0; var w0 = CFAbsoluteTimeGetCurrent(); var next = w0
        while true {
            r.setAction(controls)
            _ = try? r.step(); count += 1
            if count % 2 == 0, let img = r.lastFrameImage() { DispatchQueue.main.async { self.image = img } }
            let now = CFAbsoluteTimeGetCurrent()
            if now - w0 > 1 { let f = Double(count) / (now - w0); DispatchQueue.main.async { self.fps = f }; count = 0; w0 = now }
            next += 1.0 / 120
            if now < next { Thread.sleep(forTimeInterval: next - now) } else { next = now }
        }
    }
}

struct Pad: View {
    let label: String; let onChange: (SIMD2<Float>) -> Void
    @State private var knob = CGSize.zero
    var body: some View {
        ZStack {
            Circle().fill(.white.opacity(0.12)).frame(width: 130, height: 130)
            Circle().fill(.white.opacity(0.5)).frame(width: 50, height: 50).offset(knob)
            Text(label).font(.caption2).foregroundStyle(.white.opacity(0.6)).offset(y: 78)
        }
        .gesture(DragGesture(minimumDistance: 0).onChanged { g in
            let v = SIMD2<Float>(Float(g.translation.width), Float(g.translation.height)) / 60
            let c = SIMD2<Float>(max(-1, min(1, v.x)), max(-1, min(1, v.y)))
            knob = CGSize(width: CGFloat(c.x) * 40, height: CGFloat(c.y) * 40); onChange(c)
        }.onEnded { _ in knob = .zero; onChange(.zero) })
    }
}

struct ContentView: View {
    @StateObject var probe = Probe()
    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()
            if probe.playing, let img = probe.image {
                Image(uiImage: img).interpolation(.none).resizable().aspectRatio(160.0 / 96.0, contentMode: .fit).ignoresSafeArea()
                VStack {
                    Text(String(format: "JSNOW neural LibreQuake (approximation) — %.0f FPS", probe.fps))
                        .font(.caption.monospaced()).foregroundStyle(.white).padding(6).background(.black.opacity(0.5))
                    Spacer()
                    HStack {
                        Pad(label: "move") { probe.controls.move = SIMD2($0.x, -$0.y) }
                        Spacer()
                        Button("FIRE") { probe.controls.fire = true; DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) { probe.controls.fire = false } }
                            .padding().background(.red.opacity(0.5)).clipShape(Circle()).foregroundStyle(.white)
                        Spacer()
                        Pad(label: "look") { probe.controls.look = $0 }
                    }.padding(30)
                }
            } else {
                ScrollView { VStack(alignment: .leading, spacing: 6) {
                    Text("JSNOW neural probe — measuring…").font(.headline).foregroundStyle(.white)
                    ForEach(probe.lines.indices, id: \.self) { Text(probe.lines[$0]).font(.caption2.monospaced()).foregroundStyle(.green) }
                }.padding() }
            }
        }
        .onAppear { UIApplication.shared.isIdleTimerDisabled = true; probe.run() }
        .persistentSystemOverlays(.hidden)
    }
}
