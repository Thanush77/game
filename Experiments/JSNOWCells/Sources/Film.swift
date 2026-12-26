// SALTLINE: the game films itself (24 December 2026), so that every frame can be looked at one by one and by machine. Not for measuring: the copy and the
// film chip's work are in the frames.
//   -film SECONDS          with -autodrive: films that long, every frame, to Documents/film-0.mov (HEVC; run_saltline.sh fetches it); film-0.json beside it
//                          says for each frame where the camera and the car stood and which pictures were on the screen
//   -film-at LIST          several films, one after the other: metres from the start of the pictures, optionally :across (metres left of the lane's middle)
//                          and :swipe (points a second of a finger that turns the camera): 0,300:3,500:-3,700:0:400. Without it: 0
//   -film-scale N          1: the screen's own size, 2 (usual): half, 3: a third
// -crawl KMH sets the speed as always (90).
import Foundation
import AVFoundation
import CoreMedia
import CoreVideo
import Metal
import QuartzCore
import simd

final class SLFilm {
    static let shared = SLFilm()
    private static func after(_ flag: String) -> String? { let a: [String] = LaunchArgs.all; if let k = a.lastIndex(of: flag), k + 1 < a.count { return a[k + 1] }; return nil }
    static let seconds: Double = Double(SLFilm.after("-film") ?? "") ?? 0
    /// -film-mbit N: a long film for showing (a whole lap at full size) in N million bits a second; without it as much as the picture can take
    static let megabits: Int = Int(SLFilm.after("-film-mbit") ?? "") ?? 0
    static var on: Bool { return seconds > 0 }
    private struct Shot { var at: Float = 0, across: Float = 0, swipe: Float = 0, tip: Float = 0, passing = false }          // passing (a minus before the metres): not put there, filmed as the car comes by at its full speed
    private enum State { case idle, coming, rolling, done }
    private let shots: [Shot] = {
        var out: [Shot] = []
        for part in (SLFilm.after("-film-at") ?? "0").split(separator: ",") {
            let n: [Float] = part.split(separator: ":").map { Float($0) ?? 0 }; var s = Shot()
            if n.count > 0 { s.at = abs(n[0]); s.passing = part.hasPrefix("-") }; if n.count > 1 { s.across = n[1] }; if n.count > 2 { s.swipe = n[2] }; if n.count > 3 { s.tip = n[3] }          // (tip: the finger's points a second downwards)
            out.append(s)
        }
        return out
    }()
    private let scale: Int = max(1, min(4, Int(SLFilm.after("-film-scale") ?? "") ?? 2))
    private var lastMetres: Float = 0; private var state = State.idle, number = -1, left: Double = 0, came: Double = 0, reel: Reel?, cleared = false
    private var pipe: MTLRenderPipelineState?, cache: CVMetalTextureCache?, sampler: MTLSamplerState?

    /// How far to the left of its lane the self-driving car keeps in this film (m).
    var across: Float { return number >= 0 && number < shots.count && state != .done ? shots[number].across : 0 }

    /// Once a frame, before the car moves.
    func step(dt: Float, drive: DriveMode, documents: URL) {
        guard SLFilm.on, state != .done else { return }
        if !cleared {
            cleared = true
            for f in (try? FileManager.default.contentsOfDirectory(atPath: documents.path)) ?? [] where f.hasPrefix("film-") { try? FileManager.default.removeItem(at: documents.appendingPathComponent(f)) }
        }
        switch state {
        case .idle:
            guard Playback.drawnOnce, !drive.waiting else { return }
            number += 1
            if number >= shots.count { state = .done; try? "\(shots.count)".write(to: documents.appendingPathComponent("film-done.txt"), atomically: true, encoding: .utf8); NSLog("CELLS FILM all done"); return }
            came = 0; state = .coming; lastMetres = Float.greatestFiniteMagnitude; if shots[number].passing { return }
            drive.film(at: max(0, shots[number].at - (DriveMode.crawlKmh < 1 ? 0 : 45)))          // (a run-up of 45 m, so that it is at speed)
        case .coming:
            if drive.waiting { return }
            came += Double(dt); let wait: Double = shots[number].at < 45 ? 0.3 : 0.6
            if shots[number].passing {
                let m: Float = drive.filmMetres, here: Bool = lastMetres < shots[number].at && m >= shots[number].at && m - shots[number].at < 20; lastMetres = m
                if !(here && drive.car.u * 3.6 > DriveMode.crawlKmh * 0.93) && came < 60 { return }; came = 100
            }
            if came > wait, drive.filmMetres >= shots[number].at - 0.5 || came > 20 || DriveMode.crawlKmh < 1 {          // (-crawl 0: standing there)
                SLHitch.note("film"); reel = Reel(documents.appendingPathComponent("film-\(number).mov")); left = SLFilm.seconds; state = .rolling
            }
        case .rolling:
            left -= Double(dt); let s: Float = shots[number].swipe, tip: Float = shots[number].tip
            if s != 0 || tip != 0 { drive.looking = true; drive.freeLook(dx: s * dt, dy: tip * dt) }          // (a finger that lies on the screen: DriveMode's resting places do not pull it back)
            if left <= 0 { if s != 0 || tip != 0 { drive.looking = false }; reel?.end(); reel = nil; state = .idle }
        case .done: return
        }
    }

    /// Its own shader, made before the first film (made in it, the first frame took a seventh of a second).
    func prepare(_ device: MTLDevice) {
        if pipe != nil || !SLFilm.on { return }
        do {
            let lib = try device.makeLibrary(source: SLFilm.source, options: nil); let d = MTLRenderPipelineDescriptor()
            d.vertexFunction = lib.makeFunction(name: "film_vert"); d.fragmentFunction = lib.makeFunction(name: "film_frag"); d.colorAttachments[0].pixelFormat = .bgra8Unorm
            pipe = try device.makeRenderPipelineState(descriptor: d)
        } catch { NSLog("CELLS FILM %@", "\(error)"); state = .done; return }
        let s = MTLSamplerDescriptor(); s.minFilter = .linear; s.magFilter = .linear; s.sAddressMode = .clampToEdge; s.tAddressMode = .clampToEdge; sampler = device.makeSamplerState(descriptor: s)
    }

    /// At the end of a frame, before it is shown: `t` is the finished picture, `facts` what is written down about it.
    func take(_ cb: MTLCommandBuffer, _ t: MTLTexture, facts: [Double]) {
        guard state == .rolling, let r = reel, !t.isFramebufferOnly else { return }
        let w: Int = t.width / scale / 2 * 2, h: Int = t.height / scale / 2 * 2
        if cache == nil { CVMetalTextureCacheCreate(kCFAllocatorDefault, nil, t.device, nil, &cache) }
        prepare(t.device); if state == .done { return }
        guard let pi = pipe, let sm = sampler, let ca = cache, let (buffer, held, into) = r.next(w, h, ca) else { return }
        let p = MTLRenderPassDescriptor(); p.colorAttachments[0].texture = into; p.colorAttachments[0].loadAction = .dontCare; p.colorAttachments[0].storeAction = .store
        guard let enc = cb.makeRenderCommandEncoder(descriptor: p) else { r.lost(); return }
        var step = SIMD4<Float>(Float(scale) * 0.25 / Float(t.width), Float(scale) * 0.25 / Float(t.height), 0, 0)
        enc.setRenderPipelineState(pi); enc.setFragmentTexture(t, index: 0); enc.setFragmentSamplerState(sm, index: 0); enc.setFragmentBytes(&step, length: 16, index: 0)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); enc.endEncoding()
        r.keep(cb, buffer, held, facts)
    }

    /// One film. Its frames go to the film chip in the order they were drawn; the game waits for it rather than leave one out.
    private final class Reel {
        private let url: URL; private var writer: AVAssetWriter?, input: AVAssetWriterInput?, adaptor: AVAssetWriterInputPixelBufferAdaptor?
        private let queue = DispatchQueue(label: "saltline.film"), room = DispatchSemaphore(value: 12), group = DispatchGroup()
        private var count = 0, missed = 0, lines: [[Double]] = [], failed = false
        init(_ url: URL) { self.url = url }
        private func open(_ w: Int, _ h: Int) {
            do {
                let a = try AVAssetWriter(outputURL: url, fileType: .mov)
                let how: [String: Any] = [AVVideoAverageBitRateKey: SLFilm.megabits > 0 ? SLFilm.megabits * 1_000_000 : 45_000_000 * w * h / (1434 * 660), AVVideoExpectedSourceFrameRateKey: 120, AVVideoMaxKeyFrameIntervalKey: 60, AVVideoAllowFrameReorderingKey: false]
                let settings: [String: Any] = [AVVideoCodecKey: AVVideoCodecType.hevc, AVVideoWidthKey: w, AVVideoHeightKey: h, AVVideoCompressionPropertiesKey: how,
                                               AVVideoColorPropertiesKey: [AVVideoColorPrimariesKey: AVVideoColorPrimaries_ITU_R_709_2, AVVideoTransferFunctionKey: AVVideoTransferFunction_ITU_R_709_2, AVVideoYCbCrMatrixKey: AVVideoYCbCrMatrix_ITU_R_709_2]]
                let i = AVAssetWriterInput(mediaType: .video, outputSettings: settings); i.expectsMediaDataInRealTime = true; i.mediaTimeScale = 120
                let b: [String: Any] = [kCVPixelBufferPixelFormatTypeKey as String: Int(kCVPixelFormatType_32BGRA), kCVPixelBufferWidthKey as String: w, kCVPixelBufferHeightKey as String: h,
                                        kCVPixelBufferMetalCompatibilityKey as String: true, kCVPixelBufferIOSurfacePropertiesKey as String: [String: Any]()]
                let ad = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: i, sourcePixelBufferAttributes: b)
                a.add(i); if !a.startWriting() { throw a.error ?? CocoaError(.fileWriteUnknown) }; a.startSession(atSourceTime: .zero)
                writer = a; input = i; adaptor = ad
            } catch { failed = true; NSLog("CELLS FILM writer: %@", "\(error)") }
        }
        /// A picture to draw the next frame into.
        func next(_ w: Int, _ h: Int, _ cache: CVMetalTextureCache) -> (CVPixelBuffer, CVMetalTexture, MTLTexture)? {
            if writer == nil, !failed { open(w, h) }
            guard !failed, let pool = adaptor?.pixelBufferPool else { return nil }
            if room.wait(timeout: .now() + 0.5) == .timedOut { missed += 1; return nil }
            var pb: CVPixelBuffer?, ct: CVMetalTexture?
            CVPixelBufferPoolCreatePixelBuffer(kCFAllocatorDefault, pool, &pb); guard let b = pb else { room.signal(); missed += 1; return nil }
            CVMetalTextureCacheCreateTextureFromImage(kCFAllocatorDefault, cache, b, nil, .bgra8Unorm, w, h, 0, &ct)
            guard let c = ct, let t = CVMetalTextureGetTexture(c) else { room.signal(); missed += 1; return nil }
            return (b, c, t)
        }
        func lost() { room.signal(); missed += 1 }
        func keep(_ cb: MTLCommandBuffer, _ b: CVPixelBuffer, _ held: CVMetalTexture, _ facts: [Double]) {
            let n: Int = count; count += 1; lines.append(facts); group.enter()
            cb.addCompletedHandler { _ in
                self.queue.async {
                    withExtendedLifetime(held) {
                        var tries = 0; while let i = self.input, !i.isReadyForMoreMediaData, tries < 20000 { usleep(1000); tries += 1 }
                        if self.adaptor?.append(b, withPresentationTime: CMTime(value: CMTimeValue(n), timescale: 120)) != true { NSLog("CELLS FILM frame %lld not written: %@", Int64(n), "\(String(describing: self.writer?.error))") }
                    }
                    self.room.signal(); self.group.leave()
                }
            }
        }
        func end() {
            let list = lines, lostNow = missed, file = url
            group.notify(queue: queue) {
                self.input?.markAsFinished()
                self.writer?.finishWriting {
                    let out: [String: Any] = ["what": Playback.filmNames, "frames": list, "missed": lostNow]
                    if let d = try? JSONSerialization.data(withJSONObject: out) { try? d.write(to: file.deletingPathExtension().appendingPathExtension("json")) }
                    NSLog("CELLS FILM %@: %lld frames, %lld missed", file.lastPathComponent, Int64(list.count), Int64(lostNow)); withExtendedLifetime(self) { }
                }
            }
        }
    }
    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct FilmV { float4 position [[position]]; float2 uv; };
    vertex FilmV film_vert(uint vid [[vertex_id]]) { float2 p = float2(vid == 1 ? 3.0 : -1.0, vid == 2 ? 3.0 : -1.0); FilmV o; o.position = float4(p, 0.0, 1.0); o.uv = float2(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5); return o; }
    fragment float4 film_frag(FilmV in [[stage_in]], constant float4 &d [[buffer(0)]], texture2d<float> t [[texture(0)]], sampler s [[sampler(0)]]) {
        return float4((t.sample(s, in.uv + d.xy).rgb + t.sample(s, in.uv - d.xy).rgb + t.sample(s, in.uv + float2(d.x, -d.y)).rgb + t.sample(s, in.uv + float2(-d.x, d.y)).rgb) * 0.25, 1.0); }
    """
}

extension Playback {
    /// What the numbers of a frame in film-N.json are (metres, radians).
    static let filmNames: [String] = ["time", "dt", "eyeX", "eyeY", "eyeZ", "forwardX", "forwardY", "forwardZ", "fov", "carX", "carY", "carZ", "carYaw", "metres", "viewBehind", "viewAhead", "mix", "lone", "drawing", "carPlaceBehind", "carMix"]
}

/// Every frame that came late while the game runs, and what was done in the frame before it, so that a stutter can be traced to its cause:
/// drive-status.json, "hitches" (the last 40). note(): something slow was done just now, on the drawing thread.
final class SLHitch {
    static let shared = SLHitch()
    private let lock = NSLock(); private var notes: [(Int, String)] = [], frame: Int = 0, list: [[String: Any]] = [], before: Double = 0, waited: Double = 0, began: Double = 0
    private(set) var count = 0
    static func note(_ s: String) {
        if !Thread.isMainThread { return }; let h = SLHitch.shared; h.lock.lock(); if h.notes.count < 24 { h.notes.append((h.frame, s)) }; h.lock.unlock()
    }
    /// At the start of a frame: `gap` ms after the last one began.
    func start(gap: Double, metres: Float) {
        let now: Double = CACurrentMediaTime(); if began == 0 { began = now }; let clock: Double = now - began
        lock.lock(); defer { lock.unlock() }
        frame += 1; notes.removeAll { frame - $0.0 > 30 }                  // (what was done in the last quarter of a second)
        if gap > 14 {
            count += 1; let ours: Double = (before * 100).rounded() / 100, screen: Double = (waited * 100).rounded() / 100, all: Double = (gap * 10).rounded() / 10, at: Double = (clock * 100).rounded() / 100
            let one: [String: Any] = ["t": at, "gapMs": all, "metres": Double(metres.isFinite ? metres.rounded() : -1), "frameBeforeMs": ours, "waitedForScreenMs": screen, "did": notes.map { $0.1 }]
            list.append(one); if list.count > 40 { list.removeFirst() }
            NSLog("CELLS LATE %.1f ms, the frame before took %.1f (screen %.1f) %@", gap, before, waited, notes.map { $0.1 }.joined(separator: " "))
        }
    }
    /// At its end: how long it took on the processor, and how much of that was waiting for the screen's next picture.
    func end(total: Double, screen: Double) { lock.lock(); before = total; waited = screen; lock.unlock() }
    var status: [String: Any] { lock.lock(); defer { lock.unlock() }; return ["count": count, "last": list] }
}

// ---- The box, for the video (26 December 2026, evening): what the game measures, once a second, on the screen and in Documents/proof.csv. -proof: both; -proof-quiet: the file alone.
// frames: as they were shown (presentedTime); late: the share of them that came more than 9.5 ms after the one before; chip: the graphics chip's own time for a frame times the frames, as a share of the second (its clock may be low then: a cool phone
// gives the same work more milliseconds, so this is never too small a number); heat: iOS's own word, 0 to 3; battery: in steps of 1 or 5 per cent, as iOS gives it.
final class SLProof {
    static let on: Bool = LaunchArgs.all.contains("-proof") || LaunchArgs.all.contains("-proof-quiet"), quiet: Bool = LaunchArgs.all.contains("-proof-quiet")
    static let shared: SLProof? = on ? SLProof() : nil
    private let began = CACurrentMediaTime(); private var file: FileHandle?; private weak var label: UILabel?; private var rows = 0, worst = 0, sumFps = 0.0, sumChip = 0.0; private let first: Float = UIDevice.current.batteryLevel
    init() {
        let u = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("proof.csv"); try? "seconds,frames,gpu_ms,gpu_percent,late_percent,heat,battery,kmh,metres\n".write(to: u, atomically: true, encoding: .utf8)
        file = try? FileHandle(forWritingTo: u); _ = try? file?.seekToEnd()
    }
    func note(over view: UIView?, fps: Double, ms: Double, late: Double, kmh: Double, metres: Double) {
        let t: Double = CACurrentMediaTime() - began, heat: Int = ProcessInfo.processInfo.thermalState.rawValue, chip: Double = min(100, ms * fps / 10), battery: Float = UIDevice.current.batteryLevel
        rows += 1; sumFps += fps; sumChip += chip; worst = max(worst, heat)
        if let d = String(format: "%.0f,%.1f,%.2f,%.1f,%.1f,%d,%.2f,%.0f,%.0f\n", t, fps, ms, chip, late, heat, battery, kmh, metres).data(using: .utf8) { try? file?.write(contentsOf: d) }
        guard !SLProof.quiet, let v = view else { return }
        let l: UILabel = label ?? { let l = UILabel(); l.numberOfLines = 0; l.font = .monospacedDigitSystemFont(ofSize: 13, weight: .semibold); l.textColor = .white; l.backgroundColor = UIColor(white: 0, alpha: 0.45); l.isUserInteractionEnabled = false; l.textAlignment = .left; v.addSubview(l); label = l; return l }()
        let word: String = ["cool", "warm", "hot", "critical"][max(0, min(3, heat))], n = Double(rows)
        l.text = String(format: "  %.0f frames/s   chip %.0f %%   %@  \n  since start %02d:%02d   mean %.0f   chip %.0f %%  \n  battery %.0f %% (began %.0f %%)  ", fps, chip, word, Int(t) / 60, Int(t) % 60, sumFps / n, sumChip / n, Double(battery) * 100, Double(first) * 100)
        l.sizeToFit(); l.frame.origin = CGPoint(x: max(12, v.safeAreaInsets.left + 8), y: v.bounds.height * 0.42)
    }
}
