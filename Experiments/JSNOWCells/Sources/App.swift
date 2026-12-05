// JSNOW Cells: iPhone test app. Shows a level from a JSNOW package (stored views made from the game's files),
// lets you walk through it, and can run a measured benchmark: frames shown per second, late frames, GPU time.
import SwiftUI
import MetalKit
import UIKit
import os
import AVFoundation

final class RunStats {
    let name: String; let scale: Double; let cells: Int
    var presented: [Double] = []; var drawn: [Double] = []; var gpu: [Double] = []; var cellsUsed: [Int] = []; let lock = NSLock()
    let cpuStart = RunStats.cpuSeconds(); let wallStart = CACurrentMediaTime(); let thermalStart = ProcessInfo.processInfo.thermalState.rawValue
    init(name: String, scale: Double, cells: Int) { self.name = name; self.scale = scale; self.cells = cells }
    static func cpuSeconds() -> Double {
        var u = rusage(); getrusage(RUSAGE_SELF, &u)
        return Double(u.ru_utime.tv_sec + u.ru_stime.tv_sec) + Double(u.ru_utime.tv_usec + u.ru_stime.tv_usec) / 1e6
    }
    func summary(drawable: (Int, Int)) -> [String: Any] {
        let got = lock.try(); let shown = presented.filter { $0 > 0 }.sorted(); let calls = drawn; let g = gpu.sorted(); let used = cellsUsed; if got { lock.unlock() }
        // Frame times as the display reports them; if this system gives none, the times at which each frame was drawn (one per display refresh).
        let fromDisplay = shown.count > calls.count / 2; let p = fromDisplay ? shown : calls
        let wall = CACurrentMediaTime() - wallStart; let span = p.count > 1 ? p.last! - p.first! : 0
        var late = 0; var worst = 0.0
        if p.count > 1 { for i in 1..<p.count { let d = p[i] - p[i - 1]; worst = max(worst, d); if d > 0.0125 { late += 1 } } }
        let gsum = g.reduce(0, +)
        return ["name": name, "scale": scale, "cells": cells, "frameTimesFrom": fromDisplay ? "display" : "draw calls", "drawCalls": calls.count, "lockWasBusy": !got, "drawable": [drawable.0, drawable.1], "wallSeconds": wall,
                "framesShown": p.count, "framesPerSecond": span > 0 ? Double(p.count - 1) / span : 0, "lateFrames": late,
                "lateShare": p.count > 1 ? Double(late) / Double(p.count - 1) : 0, "worstIntervalMs": worst * 1000,
                "gpuMsMean": g.isEmpty ? 0 : gsum / Double(g.count) * 1000, "gpuMsP95": g.isEmpty ? 0 : g[min(g.count - 1, g.count * 95 / 100)] * 1000,
                "gpuMsMax": (g.last ?? 0) * 1000, "gpuBusyShare": wall > 0 ? gsum / wall : 0,
                "cpuShareOfAllCores": wall > 0 ? (RunStats.cpuSeconds() - cpuStart) / wall / Double(ProcessInfo.processInfo.activeProcessorCount) : 0,
                "meanCellsUsed": used.isEmpty ? 0 : Double(used.reduce(0, +)) / Double(used.count),
                "thermalStart": thermalStart, "thermalEnd": ProcessInfo.processInfo.thermalState.rawValue]
    }
}

struct BenchStep { let name: String; let seconds: Double; let scale: Double; let cells: Int; var things = 0; var pathRate = 20.0 }

/// Game sound: the rules side produces it step by step; this plays it.
final class SoundOut {
    /// Set before the game starts to produce the sound but play it at no volume (long unattended runs).
    static var quiet = false
    private let engine = AVAudioEngine(); private var ring = [Int16](repeating: 0, count: 1 << 16); private var head = 0; private var tail = 0; private var lock = os_unfair_lock(); private let keep: Int
    init?(sampleRate: Double) {
        keep = (Int(sampleRate * 0.2) * 2) & 0xFFFE                       // never fall more than a fifth of a second behind
        try? AVAudioSession.sharedInstance().setCategory(.ambient); try? AVAudioSession.sharedInstance().setActive(true)
        guard let format = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: sampleRate, channels: 2, interleaved: false) else { return nil }
        let node = AVAudioSourceNode(format: format) { [unowned self] _, _, frames, list in
            let b = UnsafeMutableAudioBufferListPointer(list)
            guard b.count >= 2, let l = b[0].mData?.assumingMemoryBound(to: Float.self), let r = b[1].mData?.assumingMemoryBound(to: Float.self) else { return noErr }
            os_unfair_lock_lock(&self.lock)
            for i in 0..<Int(frames) {
                if self.tail != self.head { l[i] = Float(self.ring[self.tail]) / 32768; r[i] = Float(self.ring[self.tail + 1]) / 32768; self.tail = (self.tail + 2) & 0xFFFF } else { l[i] = 0; r[i] = 0 }
            }
            os_unfair_lock_unlock(&self.lock); return noErr
        }
        engine.attach(node); engine.connect(node, to: engine.mainMixerNode, format: format)
        if SoundOut.quiet { engine.mainMixerNode.outputVolume = 0 }
        do { try engine.start() } catch { return nil }
    }
    func push(_ samples: [Int16], frames: Int) {
        os_unfair_lock_lock(&lock)
        for i in stride(from: 0, to: frames * 2, by: 2) { let next = (head + 2) & 0xFFFF; if next == tail { break }; ring[head] = samples[i]; ring[head + 1] = samples[i + 1]; head = next }
        if (head - tail) & 0xFFFF > keep { tail = (head - keep) & 0xFFFF }
        os_unfair_lock_unlock(&lock)
    }
}

/// What the rules side reported after one step.
struct RulesState {
    var eye = SIMD3<Float>(0, 0, 0); var viewAngles = SIMD3<Float>(0, 0, 0); var look = SIMD2<Float>(0, 0)
    var things: [Thing] = []; var gun: Thing?; var lights: [[Float]] = []; var tints: [[Float]] = []; var time = 0.0; var health = 0; var ammo = 0; var armour = 0
    /// Doors, lifts and buttons the rules side is showing: the level's model number -> where it has moved to.
    var movers: [Int: SIMD3<Float>] = [:]
    /// Health and ammunition boxes (small files in the level format): which file, and where.
    var boxes: [(model: String, origin: SIMD3<Float>)] = []
}

func wrapDegrees(_ d: Float) -> Float { var x = d.truncatingRemainder(dividingBy: 360); if x > 180 { x -= 360 }; if x < -180 { x += 360 }; return x }

/// The rules side on the phone: the real open game engine (LibreQuake in TyrQuake). It only decides what happens; our renderer draws.
/// It runs 30 steps a second. The picture is drawn four times as often: positions are blended between the last two steps,
/// and the look direction is owned by the display side, so turning the view never waits for a step.
final class RulesHost {
    static private(set) var rate = 30
    var view = JNBridgeView(); private(set) var level = ""; private(set) var playing = false
    var look = SIMD2<Float>(0, 0)              // pitch (down is positive) and yaw, degrees
    private(set) var state = RulesState(); private(set) var previous = RulesState(); private(set) var stepMark = 0.0
    private(set) var stepSeconds = 0.0; private(set) var steps = 0; private(set) var soundOn = false
    private var entities = [JNBridgeEntity](repeating: JNBridgeEntity(), count: 256); private var sound: SoundOut?; private var soundTried = false; private var samples = [Int16](repeating: 0, count: 8192 * 2)
    /// The save slot HALLOW's Telegram sync already carries for this title (same name its first player used).
    static let slot = "jsnow_phone_slot"
    private let slotFile: URL
    init?(pak: URL, saves: URL, resume: Bool = false) {
        slotFile = saves.appendingPathComponent("id1/\(RulesHost.slot).sav")
        try? FileManager.default.createDirectory(at: saves, withIntermediateDirectories: true)
        if jn_title_open(pak.path, saves.path, 30) != 0 {              // a host that only knows 60 or 120 refuses 30 before it starts anything: ask again
            guard jn_title_open(pak.path, saves.path, 60) == 0 else { return nil }
            RulesHost.rate = 60
        }
        startedFromSave = resume && FileManager.default.fileExists(atPath: slotFile.path)
        _ = jn_title_command(startedFromSave ? "stopdemo\nload \(RulesHost.slot)" : "stopdemo\nmap start")
    }
    private(set) var startedFromSave = false
    /// Write the player's progress into the game's own save file. False when there is nothing to save (no level running, or the player is dead).
    func save() -> Bool {
        var s = JNTitleSnapshot()
        guard jn_title_snapshot(&s) == 0, s.active != 0, s.health > 0 else { return false }
        guard jn_title_command("save \(RulesHost.slot)") == 0, jn_title_step(0, 0, 0, 0, 0) == 0 else { return false }
        return FileManager.default.fileExists(atPath: slotFile.path)
    }
    /// Coming back from the library: a dead player starts again from the save, or from the first level when there is none.
    func revive() {
        var s = JNTitleSnapshot()
        guard jn_title_snapshot(&s) == 0, s.health <= 0 else { return }
        _ = jn_title_command(FileManager.default.fileExists(atPath: slotFile.path) ? "load \(RulesHost.slot)" : "map start")
    }
    func step(buttons: UInt16, moveX: Float, moveY: Float, now: Double) -> Bool {
        func axis(_ x: Float) -> Int16 { Int16(max(-1, min(1, x)) * 32767) }
        let t0 = CACurrentMediaTime(); look.x = max(-70, min(80, look.x)); let sent = look
        jn_bridge_set_angles(sent.x, sent.y)
        guard jn_title_step(buttons, axis(moveX), axis(moveY), 0, 0) == 0 else { return false }
        _ = jn_bridge_view(&view); var s = JNTitleSnapshot()
        if jn_title_snapshot(&s) == 0 {
            playing = s.active != 0 && s.connected == 4
            level = withUnsafeBytes(of: &s.map) { String(cString: $0.bindMemory(to: CChar.self).baseAddress!) }
        }
        var after = [Float](repeating: 0, count: 3); jn_bridge_get_angles(&after)
        look += SIMD2(after[0] - sent.x, wrapDegrees(after[1] - sent.y))          // the engine turned the player itself (teleporter, level start)
        var st = RulesState(); st.eye = SIMD3(view.vieworg.0, view.vieworg.1, view.vieworg.2); st.viewAngles = SIMD3(view.viewangles.0, view.viewangles.1, view.viewangles.2); st.look = look; st.time = view.time
        for i in 0..<Int(min(view.light_count, 4)) { st.lights.append((0..<5).map { jn_view_light(&view, Int32(i), Int32($0)) }) }
        for i in 0..<4 { st.tints.append((0..<4).map { Float(jn_view_tint(&view, Int32(i), Int32($0))) }) }
        withUnsafeBytes(of: view.stats) { p in st.health = Int(p.load(fromByteOffset: 0, as: Int32.self)); st.ammo = Int(p.load(fromByteOffset: 12, as: Int32.self)); st.armour = Int(p.load(fromByteOffset: 16, as: Int32.self)) }
        let n = Int(jn_bridge_entities(&entities, 256))
        for i in 0..<max(0, min(n, 256)) {
            let e = entities[i]; let name = withUnsafeBytes(of: e.model) { String(cString: $0.bindMemory(to: CChar.self).baseAddress!) }
            let o = SIMD3<Float>(e.origin.0, e.origin.1, e.origin.2)
            if name.hasPrefix("*"), let piece = Int(name.dropFirst()) { st.movers[piece] = o; continue }
            if name.hasSuffix(".bsp") { st.boxes.append((name, o)); continue }
            guard name.hasSuffix(".mdl") else { continue }
            let l = thingLight(base: e.light, floor: 0, at: o, lights: st.lights)
            st.things.append(Thing(model: name, frame: Int(e.frame), skin: Int(e.skin), origin: o, angles: SIMD3(e.angles.0, e.angles.1, e.angles.2), ambient: l.ambient, shade: l.shade))
        }
        let gunName = withUnsafeBytes(of: view.weapon_model) { String(cString: $0.bindMemory(to: CChar.self).baseAddress!) }
        if !gunName.isEmpty, st.health > 0 {
            let o = SIMD3<Float>(view.weapon_origin.0, view.weapon_origin.1, view.weapon_origin.2); let l = thingLight(base: view.weapon_light, floor: 24, at: o, lights: st.lights)
            st.gun = Thing(model: gunName, frame: Int(view.weapon_frame), skin: 0, origin: o, angles: SIMD3(view.weapon_angles.0, view.weapon_angles.1, view.weapon_angles.2), ambient: l.ambient, shade: l.shade)
        }
        previous = steps == 0 ? st : state; state = st; stepMark = now
        let got = Int(jn_title_audio_copy(&samples, 8192))
        if got > 0 {
            if !soundTried { soundTried = true; let guess = Double(got * RulesHost.rate); sound = SoundOut(sampleRate: [22050.0, 44100.0, 48000.0].min { abs($0 - guess) < abs($1 - guess) }!); soundOn = sound != nil }
            sound?.push(samples, frames: got)
        }
        stepSeconds += CACurrentMediaTime() - t0; steps += 1
        return true
    }
    var error: String { jn_title_error().map { String(cString: $0) } ?? "unknown" }
}

final class Game: NSObject, MTKViewDelegate, ObservableObject {
    @Published var hud = "loading"
    let device = MTLCreateSystemDefaultDevice()!
    var renderer: CellRenderer?; var pack: Pack?; var poses: EvalPoses?; var camera = ViewCamera(eye: .zero, yaw: 0, pitchUp: 0); var move = SIMD2<Float>(0, 0)
    private(set) var packName = ""; private var available: [String] = []; private var eyeAboveFloor: Float = 46
    private var lastTime = CACurrentMediaTime(); private var frame = 0; private weak var view: MTKView?
    private var queue: [String] = []; private var done: [String] = []; private var sustainedMinutes = 10.0; private var benchmarking = false; private var finished = false
    private var steps: [BenchStep] = []; private var stats: RunStats?; private var stepEnd = 0.0; private var pathStart = 0.0; private var following = false
    private var enginePipeline: MTLRenderPipelineState?; private var engineTexture: MTLTexture?
    private var host: RulesHost?; private(set) var gameMode = false; var fire = false; var jump = false; private var lookDelta = SIMD2<Float>(0, 0)
    private var info: [String: Any] = [:]; private var runs: [[String: Any]] = []; private var heartbeat: Timer?; private var hudMark = CACurrentMediaTime(); private var stage = "launch"; private var lastSize = (0, 0); private var playScale: CGFloat = 1
    private var thingRenderer: ThingRenderer?; private var frameThings: [Thing] = []; private var rulesTime = 0.0; private var rulesEpoch = 0.0; private var rulesDone = 0
    private var pathRate = 20.0; private var benchThings = 0; private var benchModels: [String] = []
    private var preparing: String?; private var prepareNote = ""; private var prepareFailed: Set<String> = []; private var benchPrepared = false
    private var prepared: URL { documents.appendingPathComponent("packages") }
    private var live: [Double] = []; private var liveShown: [Double] = []; private let liveLock = NSLock()
    private let native: CGSize = { let b = UIScreen.main.nativeBounds.size; return CGSize(width: max(b.width, b.height), height: min(b.width, b.height)) }()
    /// shipped: packages and camera paths that come with the app (may be missing). content: the game's own files, a folder holding id1/pak0.pak.
    /// work: a writable folder for prepared packages, saves and status files. HALLOW passes the folder it filled from Telegram as `content`.
    /// saves: the player's save folder. When given (HALLOW gives the folder it syncs with Telegram), the game starts from the save found there,
    /// and Exit writes the save and pauses instead of closing, because the rules can be opened only once in the life of the app.
    let documents: URL; let shipped: URL?; let content: URL?; let saves: URL?; var onExit: (() -> Void)?
    private(set) var paused = false; private(set) var failed = false; private(set) var savedOnExit = false
    private var attached = false
    private var gameFiles: PakFiles?
    init(shipped: URL? = Bundle.main.url(forResource: "Data", withExtension: nil), content: URL? = nil, work: URL = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0], saves: URL? = nil) {
        self.shipped = shipped; self.content = content ?? shipped; documents = work; self.saves = saves; super.init()
        if saves != nil { NotificationCenter.default.addObserver(self, selector: #selector(leftForeground), name: UIApplication.willResignActiveNotification, object: nil) }
    }
    /// For checks from outside: frames drawn so far, the level the rules are in, whether this session began from a save, whether the rules are loaded.
    var progress: (frame: Int, level: String, fromSave: Bool, playing: Bool) { (frame, host?.level ?? "", host?.startedFromSave ?? false, gameMode && host != nil) }
    /// True when the rules are not running, so the save files cannot change (HALLOW checks this before it uploads them).
    var quiet: Bool { host == nil || paused || failed }
    // Running totals since the app started, for long runs: pictures shown, pictures shown late (more than 12.5 ms after the one before), graphics time.
    private var shownTotal = 0; private var lateTotal = 0; private var lastShown = 0.0; private var gpuTotal = 0.0; private var gpuFrames = 0
    var totals: (frames: Int, shown: Int, late: Int, gpuSeconds: Double, gpuFrames: Int, rulesSeconds: Double, rulesSteps: Int, health: Int) {
        liveLock.lock(); defer { liveLock.unlock() }
        return (frame, shownTotal, lateTotal, gpuTotal, gpuFrames, host?.stepSeconds ?? 0, host?.steps ?? 0, host?.state.health ?? 0)
    }
    /// Start a named level from its beginning.
    func startLevel(_ name: String) { if host != nil, !paused, !failed { _ = jn_title_command("map \(name)") } }
    /// The app is leaving the screen: keep the progress.
    @objc private func leftForeground() { if gameMode, !paused, !failed { _ = host?.save() } }
    /// Continue after Exit (HALLOW's library calls this when the player taps the game again).
    func resume() {
        guard paused, !failed else { return }
        host?.revive(); paused = false; rulesEpoch = 0; lastTime = CACurrentMediaTime(); view?.isPaused = false
    }
    /// The Telegram account changed: this session must not go on.
    func stop() { failed = true; paused = true; view?.isPaused = true; hud = "this game session is closed" }
    private var dataFolder: URL? { shipped }
    /// Stop the rules side so its save files are complete, then hand control back (HALLOW syncs saves after this).
    func exit() {
        if saves != nil {
            if !paused, !failed { savedOnExit = host?.save() ?? false }
            paused = true; view?.isPaused = true; fire = false; jump = false; move = .zero
        } else {
            gameMode = false; view?.isPaused = true
            if host != nil { host = nil; _ = jn_title_close() }
        }
        onExit?()
    }

    func attach(_ v: MTKView) {
        view = v; v.device = device; v.colorPixelFormat = .bgra8Unorm; v.depthStencilPixelFormat = .depth32Float; v.clearDepth = 1
        v.clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 1); v.preferredFramesPerSecond = 120
        v.contentScaleFactor = UIScreen.main.nativeScale; v.isMultipleTouchEnabled = true; v.delegate = self
        // Shown again after a visit to the library: the game is already set up, only the new view is connected.
        if attached { v.isPaused = paused; return }
        attached = true
        UIApplication.shared.isIdleTimerDisabled = true; UIDevice.current.isBatteryMonitoringEnabled = true
        heartbeat = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in self?.beat() }
        if CommandLine.arguments.contains("-bench") { for old in ["finished.json", "error.txt", "timeline.jsonl", "status.json"] { try? FileManager.default.removeItem(at: documents.appendingPathComponent(old)) } }
        let files = (try? FileManager.default.contentsOfDirectory(atPath: dataFolder?.path ?? "")) ?? []
        let made = ((try? FileManager.default.contentsOfDirectory(atPath: prepared.path)) ?? []).filter { $0.hasSuffix(".jsnw") && !files.contains($0) }      // levels prepared on this phone earlier
        available = (files + made).filter { $0.hasSuffix(".jsnw") }.map { String($0.dropLast(5)) }.sorted { ($0 == "bighall" ? 0 : 1, $0) < ($1 == "bighall" ? 0 : 1, $1) }
        let args = CommandLine.arguments
        if let i = args.firstIndex(of: "-pack"), i + 1 < args.count, available.contains(args[i + 1]) { available = [args[i + 1]] + available.filter { $0 != args[i + 1] } }
        if args.contains("-only"), let first = available.first { available = [first] }          // benchmark just the scene named by -pack
        makeThings()
        guard let first = available.first else {
            // Nothing prepared yet (the HALLOW case: only the game's files have arrived): God's Eye prepares the first level here, then the game starts.
            guard let c = content, FileManager.default.fileExists(atPath: c.appendingPathComponent("id1/pak0.pak").path) else { fail("no game files and no prepared scenes"); return }
            hud = "preparing the first level on this phone"; let device = self.device, folder = prepared
            DispatchQueue.global(qos: .userInitiated).async { [weak self] in
                do {
                    try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
                    try GodsEye.prepare(device: device, files: PakFiles(urls: ["pak0.pak", "pak1.pak"].map { c.appendingPathComponent("id1/" + $0) }), level: "start", to: folder.appendingPathComponent("start.jsnw"))
                    DispatchQueue.main.async { guard let g = self else { return }; g.available = ["start"]; if g.load("start") { g.startGame() } }
                } catch { DispatchQueue.main.async { self?.fail("the first level could not be prepared: \(error)") } }
            }
            return
        }
        if args.contains("-bench") {
            if let i = args.firstIndex(of: "-minutes"), i + 1 < args.count, let m = Double(args[i + 1]) { sustainedMinutes = m }
            benchmarking = true; queue = args.contains("-prepare-only") ? [] : available; hud = "benchmark starting"
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { [weak self] in self?.beginPack() }       // let the app finish launching first
        } else if load(first) { hud = "scene \(packName)"; startGame() }
    }

    /// Once a second: say what the app is doing, and move the benchmark on even if the draw loop has stalled.
    private func beat() {
        if stats != nil, CACurrentMediaTime() >= stepEnd + 2 { nextStep() }
        writeStatus(); guard benchmarking || finished else { return }
        // One line per second, kept even if a later stage fails: enough to compute frames per second and GPU share from outside.
        liveLock.lock(); let g = live.suffix(120); liveLock.unlock()
        let line = String(format: "{\"t\":%.3f,\"frame\":%d,\"gpuMs\":%.4f,\"heat\":%d,\"pack\":\"%@\",\"step\":\"%@\",\"stage\":\"%@\"}\n", CACurrentMediaTime(), frame,
                          g.isEmpty ? 0 : g.reduce(0, +) / Double(g.count) * 1000, ProcessInfo.processInfo.thermalState.rawValue, packName, stats?.name ?? "", stage)
        let url = documents.appendingPathComponent("timeline.jsonl")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); h.closeFile() } else { try? line.write(to: url, atomically: true, encoding: .utf8) }
    }

    /// Leave a trace of where the benchmark is, so a stall can be located from outside.
    private func mark(_ s: String) { stage = s; writeStatus() }

    private func writeStatus() {
        guard benchmarking || finished || gameMode else { return }
        let s: [String: Any] = ["frame": frame, "gameMode": gameMode, "level": host?.level ?? "", "eye": [camera.eye.x, camera.eye.y, camera.eye.z], "stage": stage, "runsSaved": runs.count, "drawable": [lastSize.0, lastSize.1], "appState": UIApplication.shared.applicationState.rawValue, "pack": packName, "step": stats?.name ?? "",
                                "benchmarking": benchmarking, "finished": finished, "message": hud]
        if let d = try? JSONSerialization.data(withJSONObject: s) { try? d.write(to: documents.appendingPathComponent("status.json")) }
    }

    private func fail(_ message: String) {
        hud = "ERROR " + message; print("CELLS ERROR \(message)")
        let url = documents.appendingPathComponent("error.txt"); let old = (try? String(contentsOf: url)) ?? ""
        try? (old + message + "\n").write(to: url, atomically: true, encoding: .utf8)
    }

    @discardableResult private func load(_ name: String) -> Bool {
        do {
            let own = prepared.appendingPathComponent(name + ".jsnw"), came = dataFolder?.appendingPathComponent(name + ".jsnw")
            let p = try Pack(url: came.map { FileManager.default.fileExists(atPath: $0.path) } == true ? came! : own); let q = dataFolder.flatMap { try? EvalPoses(url: $0.appendingPathComponent(name + "-poses.json")) }
            let r = try CellRenderer(device: device, pack: p); r.boxSource = { [weak self] name in self?.gameFiles?.read(name).flatMap { GodsEye.boxData($0) } }; pack = p; poses = q; renderer = r; packName = name; camera = ViewCamera(eye: p.eye, yaw: 0, pitchUp: 0); view?.clearColor = p.background
            var drop: Float = 0; while drop < 256, p.isOpen(p.eye - SIMD3(0, 0, drop + 2)) { drop += 2 }; eyeAboveFloor = drop < 256 ? drop : 46
            return true
        } catch { fail("scene \(name): \(error)"); return false }
    }

    /// Double-tap: switch between the real game and free walking through the other scenes.
    func nextScene() {
        guard !benchmarking, !available.isEmpty else { return }
        if gameMode { gameMode = false; renderer?.lights = []; renderer?.moverPlaces = nil; renderer?.boxes = []; frameThings = []; playScale = 0.7; if load(available[0]) { hud = "scene \(packName): free walk" }; return }
        let i = (available.firstIndex(of: packName) ?? -1) + 1
        if i >= available.count { startGame(); if gameMode { return } }
        if load(available[i % available.count]) { hud = "scene \(packName): free walk" }
    }

    /// God's Eye on the phone: a level with no stored views is prepared here from the game's files, in the background, while the game goes on.
    private func prepareLevel(_ level: String) {
        guard preparing == nil, !prepareFailed.contains(level), let data = content else { return }
        preparing = level; prepareNote = "preparing stored views on this phone"; let device = self.device, folder = prepared, documents = self.documents
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            do {
                try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
                let files = try PakFiles(urls: ["pak0.pak", "pak1.pak"].map { data.appendingPathComponent("id1/" + $0) })
                let report = try GodsEye.prepare(device: device, files: files, level: level, to: folder.appendingPathComponent(level + ".jsnw")) { i, n in
                    DispatchQueue.main.async { self?.prepareNote = "preparing stored views on this phone: \(i) of \(n)" }
                }
                if let d = try? JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("prepared-\(level).json")) }
                DispatchQueue.main.async { self?.available.append(level); self?.preparing = nil; self?.prepareNote = "" }
            } catch {
                DispatchQueue.main.async { self?.prepareFailed.insert(level); self?.preparing = nil; self?.prepareNote = "this level could not be prepared: \(error)" }
            }
        }
    }

    /// The renderer for moving things (gun, monsters, flames), read from the game's own files.
    private func makeThings() {
        guard thingRenderer == nil, let data = content else { return }
        do {
            let files = try PakFiles(urls: ["pak0.pak", "pak1.pak"].map { data.appendingPathComponent("id1/" + $0) }); gameFiles = files
            let t = try ThingRenderer(device: device, files: files, normals: modelDirections); thingRenderer = t
            benchModels = ["soldier", "dog", "ogre", "knight", "demon1", "zombie", "wizard", "hknight", "enforcer", "shambler"].map { "progs/\($0).mdl" }.filter { t.model($0) != nil }
        } catch { fail("moving things: \(error)") }
    }

    /// Start (or return to) the real game: rules from the open engine, picture from stored views.
    private func startGame() {
        guard let data = content, FileManager.default.fileExists(atPath: data.appendingPathComponent("id1/pak0.pak").path) else { return }
        let home = content == shipped ? documents.appendingPathComponent("game") : data          // files that came inside the app are copied once; files HALLOW downloaded are used in place
        if !FileManager.default.fileExists(atPath: home.appendingPathComponent("id1/pak0.pak").path) {
            try? FileManager.default.createDirectory(at: home, withIntermediateDirectories: true); try? FileManager.default.copyItem(at: data.appendingPathComponent("id1"), to: home.appendingPathComponent("id1"))
        }
        if host == nil { host = RulesHost(pak: home.appendingPathComponent("id1/pak0.pak"), saves: saves ?? documents.appendingPathComponent("saves"), resume: saves != nil) }
        guard host != nil else {
            let pak = home.appendingPathComponent("id1/pak0.pak").path; let size = ((try? FileManager.default.attributesOfItem(atPath: pak))?[.size] as? Int) ?? -1
            fail("the game rules did not start: \(jn_title_error().map { String(cString: $0) } ?? "no message"); game file bytes \(size); free memory \(os_proc_available_memory() >> 20) MB")
            failed = true; return
        }
        gameMode = true; if available.contains("start") { load("start") }
        playScale = 0.5        // this level's stored views are far coarser than the screen: half resolution loses nothing
    }

    /// A level with no stored views yet: show the game's own small picture so the game stays playable everywhere.
    private func drawEnginePicture(_ enc: MTLRenderCommandEncoder, format: MTLPixelFormat) {
        if enginePipeline == nil {
            let source = """
            #include <metal_stdlib>
            using namespace metal;
            struct P { float4 position [[position]]; float2 uv; };
            vertex P ev(uint vid [[vertex_id]]) { P o; float2 p = float2(float((vid << 1) & 2), float(vid & 2)); o.position = float4(p * 2.0 - 1.0, 0.0, 1.0); o.uv = float2(p.x, 1.0 - p.y); return o; }
            fragment float4 ef(P in [[stage_in]], texture2d<float> t [[texture(0)]], sampler s [[sampler(0)]]) { return float4(t.sample(s, in.uv).rgb, 1.0); }
            """
            guard let lib = try? device.makeLibrary(source: source, options: nil) else { return }
            let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: "ev"); d.fragmentFunction = lib.makeFunction(name: "ef")
            d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float; enginePipeline = try? device.makeRenderPipelineState(descriptor: d)
            engineTexture = device.makeTexture(descriptor: MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .b5g6r5Unorm, width: 320, height: 200, mipmapped: false))
        }
        guard let pipeline = enginePipeline, let texture = engineTexture, let sampler = renderer?.sampler, let pixels = jn_title_pixels() else { return }
        texture.replace(region: MTLRegionMake2D(0, 0, 320, 200), mipmapLevel: 0, withBytes: pixels, bytesPerRow: 640)
        enc.setRenderPipelineState(pipeline); enc.setFragmentTexture(texture, index: 0); enc.setFragmentSamplerState(sampler, index: 0); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
    }

    private func stepGame(_ now: Double) {
        guard let h = host else { return }
        let rate = Double(RulesHost.rate)
        if rulesEpoch == 0 || Int((now - rulesEpoch) * rate) + 1 - rulesDone > 3 { rulesEpoch = now; rulesDone = 0 }     // after a pause the missed time is not replayed
        var ran = 0
        while rulesDone < Int((now - rulesEpoch) * rate) + 1, ran < 2 {
            let buttons: UInt16 = (fire ? 1 << 13 : 0) | (jump ? 1 : 0)
            guard h.step(buttons: buttons, moveX: move.x, moveY: -move.y, now: now) else { fail("the game rules stopped: \(h.error)"); gameMode = false; failed = true; frameThings = []; return }
            rulesDone += 1; ran += 1
        }
        if !h.level.isEmpty, h.level != packName { if available.contains(h.level) { load(h.level) } else { prepareLevel(h.level) } }
        // The picture between two rule steps: positions blended, look direction as it is right now.
        let s = h.state, p = h.previous; let a = Float(min(1, max(0, (now - h.stepMark) * rate)))
        let jumped = simd_length(s.eye - p.eye) > 64; let eye = jumped ? s.eye : p.eye + (s.eye - p.eye) * a
        let pitch = max(-70, min(80, h.look.x)) + (s.viewAngles.x - s.look.x), yaw = h.look.y + wrapDegrees(s.viewAngles.y - s.look.y)      // plus the engine's view kick
        camera = ViewCamera(eye: eye, yaw: yaw * .pi / 180, pitchUp: -pitch * .pi / 180, roll: s.viewAngles.z * .pi / 180)
        renderer?.lights = s.lights; let tint = tintPair(s.tints); renderer?.tintMul = tint.0; renderer?.tintAdd = tint.1
        // Doors and lifts glide between two rule steps like everything else.
        var places = s.movers
        for (piece, to) in s.movers { if let from = p.movers[piece], simd_length(to - from) <= 64 { places[piece] = from + (to - from) * a } }
        renderer?.moverPlaces = places; renderer?.boxes = s.boxes
        var list: [Thing] = []; list.reserveCapacity(s.things.count + 1)
        for var t in s.things {
            var best: Thing?; var nearest: Float = 64
            for q in p.things where q.model == t.model { let d = simd_length(q.origin - t.origin); if d < nearest { nearest = d; best = q } }
            if let q = best {
                t.origin = q.origin + (t.origin - q.origin) * a
                t.angles = q.angles + SIMD3(wrapDegrees(t.angles.x - q.angles.x), wrapDegrees(t.angles.y - q.angles.y), wrapDegrees(t.angles.z - q.angles.z)) * a
            }
            list.append(t)
        }
        if var g = s.gun { g.origin = eye + (g.origin - s.eye); g.angles.x -= pitch - s.viewAngles.x; g.angles.y += wrapDegrees(yaw - s.viewAngles.y); list.append(g) }
        frameThings = list; rulesTime = s.time
    }

    /// Benchmark of the next scene in the queue: check views first, then timed runs along the recorded path.
    private func beginPack() {
        stats = nil; following = false; mark("scene-loading")
        while let name = queue.first, !load(name) || (poses?.path.count ?? 0) < 2 { queue.removeFirst() }      // scenes without a camera path cannot be timed: skip them
        guard let name = queue.first, let renderer = renderer, let poses = poses, let v = view else { finish(); return }
        info = ["pack": name, "device": machine(), "system": UIDevice.current.systemVersion, "nativePixels": [Int(native.width), Int(native.height)],
                "maximumFramesPerSecond": UIScreen.main.maximumFramesPerSecond, "lowPowerMode": ProcessInfo.processInfo.isLowPowerModeEnabled,
                "batteryStart": UIDevice.current.batteryLevel, "cellsInPackage": renderer.pack.cells.count, "triangles": renderer.pack.triangles]
        mark("check-views"); let t0 = CACurrentMediaTime(); var capture = Data()
        do {
            for p in poses.poses { capture.append(contentsOf: try poses.capture(renderer, p)) }
            try capture.write(to: documents.appendingPathComponent("capture-\(name).rgb")); info["captureViews"] = poses.poses.count; info["captureSeconds"] = CACurrentMediaTime() - t0
        } catch { info["captureError"] = "\(error)"; fail("check views of \(name): \(error)") }
        runs = []; v.contentScaleFactor = UIScreen.main.nativeScale
        var off: [String: Any] = [:]                          // the same frames timed off screen, as a cross-check of the on-screen numbers
        for (label, w, h, things) in [("native", Int(native.width), Int(native.height), 0), ("half", Int(native.width) / 2, Int(native.height) / 2, 0), ("native300things", Int(native.width), Int(native.height), 300), ("half300things", Int(native.width) / 2, Int(native.height) / 2, 300)] {
            var t: [Double] = []
            for pass in 0..<2 {
                for i in stride(from: 0, to: min(poses.path.count, 240), by: 2) {
                    if things > 0, let tr = thingRenderer { let list = stressThings(at: i, count: things, now: Double(i) / 20); renderer.overlay = { enc, vp, format in tr.encode(enc, vp: vp, things: list, time: 0, format: format) } } else { renderer.overlay = nil }
                    if let x = try? renderer.timeFrame(camera: poses.camera(poses.path[i]), width: w, height: h, verticalFOVDegrees: 60), pass == 1 { t.append(x) }
                }
            }
            renderer.overlay = nil
            t.sort(); if !t.isEmpty { off[label + "MsMean"] = t.reduce(0, +) / Double(t.count) * 1000; off[label + "MsP95"] = t[t.count * 95 / 100] * 1000 }
        }
        info["offscreenGpu"] = off
        steps = [BenchStep(name: "warm-up (not judged)", seconds: 15, scale: 1, cells: 6), BenchStep(name: "native-6cells", seconds: 20, scale: 1, cells: 6), BenchStep(name: "half-6cells", seconds: 20, scale: 0.5, cells: 6),
                 BenchStep(name: "native-fast-4x", seconds: 20, scale: 1, cells: 6, pathRate: 80)]
        let stress = thingRenderer != nil && !benchModels.isEmpty
        if stress { steps += [BenchStep(name: "native-300things", seconds: 20, scale: 1, cells: 6, things: 300), BenchStep(name: "half-300things", seconds: 20, scale: 0.5, cells: 6, things: 300)] }
        steps.append(BenchStep(name: "native-6cells-again", seconds: 20, scale: 1, cells: 6))
        if done.isEmpty && sustainedMinutes > 0 { steps.append(BenchStep(name: stress ? "sustained-native-6cells-300things" : "sustained-native-6cells", seconds: sustainedMinutes * 60, scale: 1, cells: 6, things: stress ? 300 : 0)) }
        save(); nextStep()
    }

    private func nextStep() {
        mark("step-end")
        if let s = stats, view != nil { var r = s.summary(drawable: lastSize); r["things"] = benchThings; r["thingsDrawn"] = benchThings > 0 ? thingRenderer?.lastDrawn ?? 0 : 0; r["thingTriangles"] = benchThings > 0 ? thingRenderer?.lastTriangles ?? 0 : 0; r["pathPosesPerSecond"] = pathRate; mark("summary-made"); runs.append(r); info["batteryEnd"] = UIDevice.current.batteryLevel; save(); mark("run-saved") }
        guard !steps.isEmpty, let v = view else { stats = nil; following = false; benchThings = 0; pathRate = 20; done.append(queue.removeFirst()); beginPack(); return }
        let step = steps.removeFirst(); v.contentScaleFactor = UIScreen.main.nativeScale * CGFloat(step.scale); renderer?.cellCount = step.cells; benchThings = step.things; pathRate = step.pathRate
        stats = RunStats(name: step.name, scale: step.scale, cells: step.cells); following = true; pathStart = CACurrentMediaTime(); stepEnd = pathStart + step.seconds
        mark("step-running \(step.name)")
    }

    private func finish() {
        if benchmarking, !benchPrepared, let data = dataFolder {
            benchPrepared = true; stats = nil; following = false; benchThings = 0; frameThings = []; hud = "benchmark: preparing two levels on this phone"; mark("prepare-on-phone")
            let device = self.device, documents = self.documents, folder = documents.appendingPathComponent("packages-bench")
            DispatchQueue.global(qos: .userInitiated).async { [weak self] in
                var out: [String: Any] = [:]
                do {
                    try? FileManager.default.removeItem(at: folder); try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
                    let files = try PakFiles(urls: ["pak0.pak", "pak1.pak"].map { data.appendingPathComponent("id1/" + $0) })
                    for level in ["start", "lq_e1m1"] { out[level] = try GodsEye.prepare(device: device, files: files, level: level, to: folder.appendingPathComponent(level + ".jsnw")) }
                    // Check views drawn from the package made on the phone, to compare with the real game on the Mac.
                    let pack = try Pack(url: folder.appendingPathComponent("start.jsnw")); let renderer = try CellRenderer(device: device, pack: pack); let poses = try EvalPoses(url: data.appendingPathComponent("start-poses.json"))
                    var capture = Data(); for p in poses.poses { capture.append(contentsOf: try poses.capture(renderer, p)) }
                    try capture.write(to: documents.appendingPathComponent("capture-start-preparedOnPhone.rgb")); out["checkViews"] = poses.poses.count
                } catch { out["error"] = "\(error)" }
                try? FileManager.default.removeItem(at: folder)
                if let d = try? JSONSerialization.data(withJSONObject: out, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("results-prepare.json")) }
                DispatchQueue.main.async { self?.finish() }
            }
            return
        }
        benchmarking = false; finished = true; stats = nil; following = false; benchThings = 0; pathRate = 20; frameThings = []; view?.contentScaleFactor = UIScreen.main.nativeScale; renderer?.cellCount = 6
        let summary: [String: Any] = ["finished": true, "packs": done, "errors": (try? String(contentsOf: documents.appendingPathComponent("error.txt"))) ?? ""]
        if let d = try? JSONSerialization.data(withJSONObject: summary, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("finished.json")) }
        hud = "benchmark finished"; print("CELLS FINISHED \(done)")
    }

    private func save() {
        var r = info; r["runs"] = runs
        if let d = try? JSONSerialization.data(withJSONObject: r, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("results-\(packName).json")) }
    }

    private func machine() -> String {
        var size = 0; sysctlbyname("hw.machine", nil, &size, nil, 0); var m = [CChar](repeating: 0, count: size); sysctlbyname("hw.machine", &m, &size, nil, 0); return String(cString: m)
    }

    func look(dx: Float, dy: Float) {
        if gameMode, let h = host { h.look.y -= dx * 0.22; h.look.x = max(-70, min(80, h.look.x + dy * 0.22)); return }      // applied to the very next picture
        camera.yaw -= dx * 0.005; camera.pitchUp = max(-1.2, min(1.2, camera.pitchUp - dy * 0.005))
    }

    private func followPath(_ now: Double) {
        guard let poses = poses, poses.path.count > 1 else { return }
        // `now` can be older than the start when a scene was loaded inside this frame: never go before the first pose.
        let f = max(0, (now - pathStart) * pathRate); let n = poses.path.count; let i = Int(f) % (n - 1); let t = Float(f - floor(f)); let a = poses.path[i], b = poses.path[i + 1]
        var dy = b.yaw - a.yaw; while dy > 180 { dy -= 360 }; while dy < -180 { dy += 360 }
        let jump = simd_length(b.origin - a.origin) > 64                   // a teleport in the recorded play: do not glide through walls
        camera = ViewCamera(eye: (jump ? a.origin : a.origin + (b.origin - a.origin) * t) + SIMD3(0, 0, poses.eyeHeight), yaw: (a.yaw + dy * t) * .pi / 180, pitchUp: -(a.pitch + (b.pitch - a.pitch) * t) * .pi / 180)
        frameThings = stressThings(at: i, count: benchThings, now: now); rulesTime = now
    }

    /// Stress test: animated monsters kept just ahead of the camera along its path.
    private func stressThings(at i: Int, count: Int, now: Double) -> [Thing] {
        guard count > 0, !benchModels.isEmpty, let tr = thingRenderer, let poses = poses, poses.path.count > 1 else { return [] }
        var list: [Thing] = []; list.reserveCapacity(count); let n = poses.path.count
        for k in 0..<count {
            let q = poses.path[(i + 3 + k % 50) % n]; let side = Float(k / 50) - Float(count / 50 - 1) / 2; let yaw = q.yaw * .pi / 180
            let name = benchModels[k % benchModels.count]; let frames = max(1, tr.model(name)?.frames.count ?? 1)
            list.append(Thing(model: name, frame: (Int(now * 10) + k) % frames, skin: 0, origin: q.origin + SIMD3(sin(yaw), -cos(yaw), 0) * side * 40, angles: SIMD3(0, Float(k * 37 % 360), 0), ambient: 70, shade: 70))
        }
        return list
    }

    private func walk(_ dt: Float) {
        guard let pack = pack else { return }
        let f = SIMD3<Float>(cos(camera.yaw), sin(camera.yaw), 0), r = SIMD3<Float>(sin(camera.yaw), -cos(camera.yaw), 0); let step = (f * move.y + r * move.x) * 320 * dt
        func fits(_ p: SIMD3<Float>) -> Bool {
            for o in [SIMD3<Float>(0, 0, 0), SIMD3(14, 0, 0), SIMD3(-14, 0, 0), SIMD3(0, 14, 0), SIMD3(0, -14, 0)] where !pack.isOpen(p + o) || !pack.isOpen(p + o - SIMD3(0, 0, 24)) { return false }
            return true
        }
        for c in [step, SIMD3(step.x, 0, 0), SIMD3(0, step.y, 0)] where simd_length(c) > 0 && fits(camera.eye + c) { camera.eye += c; break }
        var drop: Float = 0; while drop < 256, pack.isOpen(camera.eye - SIMD3(0, 0, drop + 2)) { drop += 2 }
        if drop < 256 { camera.eye.z += (eyeAboveFloor - drop) * min(1, dt * 12) }
    }

    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {}

    func draw(in view: MTKView) {
        let now = CACurrentMediaTime(); let dt = Float(min(now - lastTime, 0.05)); lastTime = now; frame += 1
        if stats != nil, now >= stepEnd { nextStep() }
        guard let renderer = renderer else { return }
        if !benchmarking, abs(view.contentScaleFactor - UIScreen.main.nativeScale * playScale) > 0.01 { view.contentScaleFactor = UIScreen.main.nativeScale * playScale }
        if following { followPath(now) } else if gameMode { stepGame(now) } else { frameThings = []; walk(dt) }
        if let tr = thingRenderer, !frameThings.isEmpty {
            tr.tintMul = renderer.tintMul; tr.tintAdd = renderer.tintAdd; let list = frameThings, clock = rulesTime
            renderer.overlay = { enc, vp, format in tr.encode(enc, vp: vp, things: list, time: clock, format: format) }
        } else { renderer.overlay = nil }
        if frame % 6 == 0 { renderer.prefetch(around: camera.eye) }
        guard let drawable = view.currentDrawable, let pass = view.currentRenderPassDescriptor, let cb = renderer.queue.makeCommandBuffer(),
              let enc = cb.makeRenderCommandEncoder(descriptor: pass) else { return }
        lastSize = (drawable.texture.width, drawable.texture.height)            // the true size of the frame being drawn
        let w = Float(lastSize.0), h = Float(lastSize.1); let s = (h / 2) / tan(30 * Float.pi / 180)     // 60 degrees top to bottom
        if gameMode, let level = host?.level, !level.isEmpty, level != packName { drawEnginePicture(enc, format: view.colorPixelFormat) }
        else {
            do { try renderer.encode(enc, vp: camera.matrix(width: w, height: h, xs: s, ys: s, xc: w / 2 - 0.5, yc: h / 2 - 0.5), eye: camera.eye, format: view.colorPixelFormat, wait: false) }
            catch { if frame % 600 == 1 { fail("drawing: \(error)") } }
        }
        enc.endEncoding()
        let run = stats; let used = renderer.lastCellsUsed
        if let r = run { r.lock.lock(); r.drawn.append(now); r.lock.unlock() }
        #if targetEnvironment(simulator)
        if let r = run { r.lock.lock(); r.presented.append(now); r.cellsUsed.append(used); r.lock.unlock() }      // the Simulator cannot report real presentation times
        liveLock.lock(); liveShown.append(now); if liveShown.count > 240 { liveShown.removeFirst(120) }; liveLock.unlock()
        #else
        drawable.addPresentedHandler { [weak self] d in
            if let r = run { r.lock.lock(); r.presented.append(d.presentedTime); r.cellsUsed.append(used); r.lock.unlock() }
            if let g = self {
                let t = d.presentedTime; g.liveLock.lock(); g.liveShown.append(t); if g.liveShown.count > 240 { g.liveShown.removeFirst(120) }
                if t > 0 { if g.lastShown > 0, t - g.lastShown > 0.0125 { g.lateTotal += 1 }; g.shownTotal += 1; g.lastShown = max(g.lastShown, t) }
                g.liveLock.unlock()
            }
        }
        #endif
        cb.addCompletedHandler { [weak self] c in
            let t = c.gpuEndTime - c.gpuStartTime
            if let r = run { r.lock.lock(); r.gpu.append(t); r.lock.unlock() }
            if let g = self { g.liveLock.lock(); g.live.append(t); if g.live.count > 240 { g.live.removeFirst(120) }; g.gpuTotal += t; g.gpuFrames += 1; g.liveLock.unlock() }
        }
        cb.present(drawable); cb.commit()
        if frame % 60 == 0, !hud.hasPrefix("ERROR") {
            liveLock.lock(); let g = live.suffix(120); let p = liveShown.suffix(120).filter { $0 > 0 }; liveLock.unlock()
            let ms = g.isEmpty ? 0 : g.reduce(0, +) / Double(g.count) * 1000; let fps = p.count > 1 ? Double(p.count - 1) / (p.last! - p.first!) : 60 / max(now - hudMark, 0.001)
            hudMark = now
            let label = stats.map { "benchmark \(packName) \($0.name), \(Int(max(0, stepEnd - now))) s left" } ?? (gameMode ? "REAL GAME RULES, level \(host?.level ?? "")\((host?.level ?? packName) == packName ? "" : " (the game's own small picture; \(prepareNote))")  left thumb moves, right thumb looks, double-tap here to switch" : "free walk: left thumb moves, right thumb looks, double-tap here to switch")
            var line = String(format: "%@  %d x %d   %.0f frames/s   GPU %.2f ms/frame = %.1f%% busy   views %d   heat %d\n%@", packName, lastSize.0, lastSize.1, fps, ms, ms * fps / 10, used, ProcessInfo.processInfo.thermalState.rawValue, label)
            if gameMode, let h = host {
                let each = h.steps > 0 ? h.stepSeconds / Double(h.steps) * 1000 : 0
                line += String(format: "\nhealth %d   ammo %d   armour %d      rules %d steps/s, %.2f ms each      moving things %d      sound %@", h.state.health, h.state.ammo, h.state.armour, RulesHost.rate, each, thingRenderer?.lastDrawn ?? 0, h.soundOn ? "on" : "off")
                if frame % 600 == 0 {
                    let s: [String: Any] = ["level": h.level, "framesPerSecond": fps, "gpuMs": ms, "gpuBusyPercent": ms * fps / 10, "drawable": [lastSize.0, lastSize.1], "rulesStepsPerSecond": RulesHost.rate, "rulesMsPerStep": each, "rulesSteps": h.steps,
                                            "movingThings": thingRenderer?.lastDrawn ?? 0, "movingTriangles": thingRenderer?.lastTriangles ?? 0, "sound": h.soundOn, "heat": ProcessInfo.processInfo.thermalState.rawValue, "storedViewsUsed": used, "frame": frame]
                    if let d = try? JSONSerialization.data(withJSONObject: s, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("play-status.json")) }
                }
            } else if benchThings > 0 { line += "\nstress test: \(thingRenderer?.lastDrawn ?? 0) animated objects, \(thingRenderer?.lastTriangles ?? 0) triangles" }
            hud = line
        }
    }
}

final class TouchView: MTKView {
    weak var game: Game?; private var moveTouch: UITouch?; private var lookTouch: UITouch?; private var origin = CGPoint.zero
    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        for t in touches { let p = t.location(in: self); if p.x < bounds.midX, moveTouch == nil { moveTouch = t; origin = p } else if lookTouch == nil { lookTouch = t } }
    }
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        for t in touches {
            let p = t.location(in: self)
            if t === moveTouch { game?.move = SIMD2(Float(max(-1, min(1, (p.x - origin.x) / 70))), Float(max(-1, min(1, (origin.y - p.y) / 70)))) }
            else if t === lookTouch { let q = t.previousLocation(in: self); game?.look(dx: Float(p.x - q.x), dy: Float(p.y - q.y)) }
        }
    }
    private func end(_ touches: Set<UITouch>) { for t in touches { if t === moveTouch { moveTouch = nil; game?.move = .zero }; if t === lookTouch { lookTouch = nil } } }
    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) { end(touches) }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) { end(touches) }
}

struct GameView: UIViewRepresentable {
    let game: Game
    func makeUIView(context: Context) -> TouchView { let v = TouchView(frame: .zero, device: game.device); v.game = game; game.attach(v); return v }
    func updateUIView(_ uiView: TouchView, context: Context) {}
}

struct RootView: View {
    @StateObject private var game: Game
    init(game: @autoclosure @escaping () -> Game = Game(), onExit: (() -> Void)? = nil) { let make = game; _game = StateObject(wrappedValue: { let g = make(); g.onExit = onExit; return g }()) }
    var body: some View {
        ZStack(alignment: .topLeading) {
            GameView(game: game).ignoresSafeArea()
            Text(game.hud).font(.system(size: 12, design: .monospaced)).foregroundColor(.green).padding(6).background(Color.black.opacity(0.45)).padding(.leading, 60).padding(.top, 8)
                .onTapGesture(count: 2) { game.nextScene() }
            VStack { Spacer(); HStack { Spacer()
                ForEach(["JUMP", "FIRE"], id: \.self) { name in
                    Text(name).font(.system(size: 13, weight: .bold)).foregroundColor(.white).frame(width: 74, height: 74).background(Circle().fill(Color.white.opacity(0.18)))
                        .gesture(DragGesture(minimumDistance: 0).onChanged { _ in if name == "FIRE" { game.fire = true } else { game.jump = true } }
                            .onEnded { _ in if name == "FIRE" { game.fire = false } else { game.jump = false } })
                }
            }.padding(.trailing, 70).padding(.bottom, 26) }
            if game.onExit != nil {
                VStack { HStack { Spacer(); Text("EXIT").font(.system(size: 13, weight: .bold)).foregroundColor(.white).padding(10).background(Capsule().fill(Color.white.opacity(0.18))).onTapGesture { game.exit() } }.padding(.trailing, 70).padding(.top, 10); Spacer() }
            }
        }.statusBarHidden(true)
    }
}
