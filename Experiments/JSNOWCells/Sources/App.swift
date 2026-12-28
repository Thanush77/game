// JSNOW Cells: iPhone test app. Shows a level from a JSNOW package (stored views made from the game's files),
// lets you walk through it, and can run a measured benchmark: frames shown per second, late frames, GPU time.
import SwiftUI
import MetalKit
import UIKit
import os
import AVFoundation
import GameController

/// Launch options: the command line, or else Data/launch-args.txt inside the app (options separated by spaces or lines), for
/// runs started from Xcode without a terminal.
enum LaunchArgs {
    /// What a player's game is started with. Whatever else the last test run was built with (measuring, filming, a speed, a place) is left out unless the car drives
    /// itself: on 24 December the game opened by its icon went on running the GPU measurement, at 51 to 66 frames a second and with the old ways of drawing in turn.
    /// -keep-args: all of them, for looking at a flag by hand.
    private static let forPlay: [String: Int] = ["-drive": 0, "-pack": 1, "-only": 0, "-link": 1, "-cache-mb": 1, "-http": 1, "-loud": 0, "-playback": 0, "-hallow2": 0, "-autoplay": 0, "-ow": 0, "-game": 1, "-intake": 1, "-preload-mb": 1, "-no-store": 0, "-store": 0, "-store-send": 0, "-store-fetch": 0, "-store-telegram": 0]
    private static func played(_ a: [String]) -> [String] {
        guard a.contains("-drive"), !a.contains("-autodrive"), !a.contains("-keep-args") else { return a }
        var out: [String] = Array(a.prefix(1)), k = 1
        while k < a.count { if let n = forPlay[a[k]] { out += a[k..<min(a.count, k + 1 + n)]; k += 1 + n } else { k += 1 } }
        return out
    }
    static var all: [String] = {
        let given = CommandLine.arguments
        guard given.count <= 1, let url = Bundle.main.url(forResource: "Data", withExtension: nil)?.appendingPathComponent("launch-args.txt"),
              let text = try? String(contentsOf: url, encoding: .utf8) else { return played(given) }
        let words: [Substring] = text.split(whereSeparator: { (c: Character) -> Bool in return c == " " || c == "\n" })
        let kept: [String] = words.map { String($0) }.filter { (w: String) -> Bool in return w != "-store-send" && w != "-store-fetch" }
        return played(given + kept)          // (opened by its icon the game never sends or fetches by itself: only a run started from the Mac may)
    }()
}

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
        let got = lock.try(); if !got { lock.lock() }; let shown = presented.filter { $0 > 0 }.sorted(); let calls = drawn; let g = gpu.sorted(); let used = cellsUsed; lock.unlock()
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

/// A thread of its own that wakes every 5 ms. Its own longest gap tells a frozen app (the debugger or the system stopping every
/// thread) from a busy drawing thread: when the drawing thread goes quiet but this thread keeps waking, something on the main
/// thread outside draw(in:) held it, and `inDraw` says whether the hang was inside draw(in:) or between two calls.
final class Watchdog {
    static let shared = Watchdog()
    private let lock = NSLock(); private var started = false
    private var maxGap = 0.0, mainHang = 0.0, hangInDraw = false, lastBeat = 0.0, inDraw = false
    func start() {
        lock.lock(); let go = !started; started = true; lock.unlock()
        guard go else { return }
        let t = Thread { [unowned self] in
            var last = CACurrentMediaTime()
            while true {
                usleep(5_000)
                let now = CACurrentMediaTime()
                self.lock.lock()
                self.maxGap = max(self.maxGap, now - last)
                if self.lastBeat > 0, now - self.lastBeat > self.mainHang { self.mainHang = now - self.lastBeat; self.hangInDraw = self.inDraw }
                self.lock.unlock()
                last = now
            }
        }
        t.name = "hallow.watchdog"; t.qualityOfService = .userInteractive; t.start()
    }
    /// The main thread entering (true) or leaving (false) draw(in:).
    func beat(inDraw d: Bool) { lock.lock(); lastBeat = CACurrentMediaTime(); inDraw = d; lock.unlock() }
    /// Since the last call: this thread's longest gap, the longest time the main thread went without a beat, and where it was.
    func take() -> (gapMs: Double, mainHangMs: Double, inDraw: Bool) {
        lock.lock(); defer { lock.unlock() }
        let r = (maxGap * 1000, mainHang * 1000, hangInDraw); maxGap = 0; mainHang = 0; return r
    }
}

final class Game: NSObject, MTKViewDelegate, ObservableObject {
    @Published var hud = "loading"
    let device = MTLCreateSystemDefaultDevice()!
    var renderer: CellRenderer?; var pack: Pack?; var poses: EvalPoses?; var camera = ViewCamera(eye: .zero, yaw: 0, pitchUp: 0); var move = SIMD2<Float>(0, 0)
    private(set) var packName = ""; private var available: [String] = []; private var eyeAboveFloor: Float = 46
    private var tickDebt: Double = 0
    private var lastTime = CACurrentMediaTime(); private var frame = 0; private weak var view: MTKView?
    private var queue: [String] = []; private var done: [String] = []; private var sustainedMinutes = 10.0; private var benchmarking = false; private var finished = false
    private var steps: [BenchStep] = []; private var stats: RunStats?; private var stepEnd = 0.0; private var pathStart = 0.0; private var following = false
    private var enginePipeline: MTLRenderPipelineState?; private var engineTexture: MTLTexture?
    private var host: RulesHost?; private(set) var gameMode = false; var fire = false; var jump = false; private var lookDelta = SIMD2<Float>(0, 0)
    private var driveWaitingSince: Double = 0; private var probeGpu: [Int: (Double, Int)] = [:]; private var pendingSceneGpu: Double = 0
    private var lapSeen = -1, lapMarkFrames = 0; private var lapMarkTotal: Double = 0; private var lapMeans: [Double] = []
    private var info: [String: Any] = [:]; private var runs: [[String: Any]] = []; private var heartbeat: Timer?; private var hudMark = CACurrentMediaTime(); private var stage = "launch"; private var lastSize = (0, 0); private var playScale: CGFloat = 1, sizeAsked = 0, sizeWrong = 0
    private var proving: ProvingGround?; private var actors: ActorRenderer?; private var skins: SkinRenderer?
    // the Witcher-profile open world (-ow)
    private var openWorld: OpenWorld?; private var particles: ParticleRenderer?; private var sound: OWSound?
    /// Development mode for the shared test world; does not select a GTA rules provider.
    let manualWorldControls = LaunchArgs.all.contains("-interactive-ow") && LaunchArgs.all.contains("-ow")
    /// Developer-only original-scene inspection. No title rules, population, save transport or Telegram execution.
    let inspectingSurface = LaunchArgs.all.contains("-inspect-surface")
    private var inspectionStats: RunStats?
    private let inspectionRunID = UUID().uuidString
    private var inspectionFinalStats: [String: Any]?
    var playerControlledWorld: Bool { manualWorldControls || freePlay }
    private var owHeldActions: UInt32 = 0, owPressedActions: UInt32 = 0
    private var owPlayStart = 0.0
    func worldAction(_ name: String, held: Bool) {
        guard playerControlledWorld, !paused, !failed else { return }
        let bit: UInt32
        switch name { case "MELEE": bit = UInt32(OW_INPUT_MELEE); case "BOLT": bit = UInt32(OW_INPUT_BOLT)
        case "PUSH": bit = UInt32(OW_INPUT_PUSH); case "BURN": bit = UInt32(OW_INPUT_BURN); default: return }
        if held { owHeldActions |= bit; owPressedActions |= bit } else { owHeldActions &= ~bit }
    }
    func worldJump(_ held: Bool) {
        guard freePlay, !paused, !failed else { return }
        if held && !jump { freeJump = true }
        jump = held
    }
    private func clearInput() { fire = false; jump = false; move = .zero; owHeldActions = 0; owPressedActions = 0; freeJump = false; freeSprint = false; padMoving = false }
    /// -free: walk anywhere in a surface-light level (touch or a game controller), no route; day and night run a 15-minute cycle.
    @Published private(set) var freePlay = false
    private var freeStart = 0.0, freeVz: Float = 0, freeOnGround = false, freeSprint = false, freeJump = false, padMoving = false
    private var freeSafe: SIMD3<Float>?; private var lastLocalSave = 0.0, lastTelegramSave = 0.0
    private var freeLoading = false, freeSaving = false, freeSaveTelegram = false, freeSessionClosed = false
    private var freeNeedsReload = false
    private var freeSaveCallbacks: [(Bool) -> Void] = []
    private var shadows: ContactShadows?; private var upscaler: Upscaler?
    /// SALTLINE (-drive): the car, its camera and its drawing (Drive.swift); nil otherwise.
    var drive: DriveMode?
    @Published private(set) var driving = false
    @Published var speedText = ""
    /// The engine's revs, 0 to 1 of the limiter (the bar under the speed).
    @Published var revBar: Double = 0
    @Published var timeText = ""
    /// The driver's instruments (SALTLINE): their own small model, so a change redraws them and nothing else.
    let driveHUD = DriveHUDModel(); private var shownFps: Double = 120
    /// The debug line over the picture (frame rate, GPU time, tiles): off while driving unless -debug-hud.
    let debugText = LaunchArgs.all.contains("-debug-hud")
    func nextCamera() { if Playback.rules { return }; if let d = drive { d.camMode = (d.camMode + 1) % DriveMode.cameraNames.count } }
    private var lastSpeedShown = -1, lastDriveStatus = 0.0
    /// Lasting marks on the world from play (scorched ground where fire burned), kept in saves: place (x, y, ground z, radius), strength.
    private var worldMarks: [(place: SIMD4<Float>, strength: Float)] = []
    private var owStretches: [(name: String, from: Int, to: Int)] = []; private var owFootFrom = Int.max; private var owSeconds: [[String: Any]] = []
    private var owModes: [(from: Int, to: Int, mode: Int32)] = []
    /// One pass of the route (s). A soak run (-soak-minutes M) rides it again and again; the day, weather and stretches follow
    /// each pass, while the people, rules and cache carry on.
    private var owRouteSeconds = 0.0
    private func owMode(_ pose: Int) -> Int32 { owModes.first { pose >= $0.from && pose < $0.to }?.mode ?? (pose >= owFootFrom ? 1 : 0) }
    private var owLastSecond = 0.0; private var owLastEye: SIMD3<Float>?; private var owSpeed: Float = 0; private var owThin = 0; private var owFrames = 0
    private var owMark: (shown: Int, late: Int, gpu: Double, gpuFrames: Int, cpu: Double, wall: Double, spawns: Int64, sounds: Int, fetchedBytes: Int) = (0, 0, 0, 0, 0, 0, 0, 0, 0)
    /// The drawing thread's own time per frame (ms), the worst of each part over the last second: to find what makes a frame late
    /// when the GPU is not the cause. gap: the longest time between two frames being started (the thread busy elsewhere).
    private struct MainTimes { var total = 0.0, gap = 0.0, advance = 0.0, particles = 0.0, sound = 0.0, prefetch = 0.0, drawable = 0.0, encode = 0.0, commit = 0.0; var slow = 0 }
    private var mainTimes = MainTimes(); private var lastDrawCall = 0.0
    /// Where the main thread's time goes in a SALTLINE frame (milliseconds, summed since the last status file), the worst frame
    /// and the longest gap between two frames, and how many frames took the CPU longer than a 120 Hz frame lasts (8.33 ms).
    private struct FrameCost { var frames = 0; var update = 0.0, prefetch = 0.0, screenWait = 0.0, cubeSide = 0.0, scene = 0.0, finish = 0.0, total = 0.0, worst = 0.0, worstGap = 0.0; var over8 = 0 }
    private var frameCost = FrameCost()
    /// The status file is put into words and written here, not on the thread that draws.
    private static let statusQueue = DispatchQueue(label: "jsnow.status", qos: .utility)
    /// -encode-threads N: the level's draws of the frame's own pass said on N threads at once (SurfaceWorld.encodeParallel);
    /// 1 (the default): one encoder, as before.
    private static let encodeThreads: Int = { if let i = LaunchArgs.all.lastIndex(of: "-encode-threads"), i + 1 < LaunchArgs.all.count, let v = Int(LaunchArgs.all[i + 1]) { return max(1, min(8, v)) }; return 1 }()
    private static func ms(_ since: Double) -> Double { (CACurrentMediaTime() - since) * 1000 }
    /// The game whose folder (NAME.stream) holds the rules, poses, extras, skins and actors: -game NAME, else the streamed pack's
    /// name (-pack NAME-streamed), else the two test worlds. Any folder written by scene_bake.py stream plays this way.
    static func owGameName(_ args: [String]) -> String {
        if let i = args.firstIndex(of: "-game"), i + 1 < args.count { return args[i + 1] }
        if let i = args.firstIndex(of: "-pack"), i + 1 < args.count, args[i + 1].hasSuffix("-streamed") {
            let n = String(args[i + 1].dropLast(9)); if n != "sponza" { return n }
        }
        return args.contains("-brutal") ? "brutal" : "openworld"
    }
    private var owFolder: URL? {
        let name = Game.owGameName(LaunchArgs.all) + ".stream"
        if LaunchArgs.all.contains("-telegram") { return TelegramLink.shared.playFolder.appendingPathComponent(name) }
        if let own = shipped?.appendingPathComponent("games/" + name), FileManager.default.fileExists(atPath: own.path) { return own }
        return shipped?.appendingPathComponent(name)
    }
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
        do { try FileManager.default.createDirectory(at: work, withIntermediateDirectories: true) }
        catch { failed = true; fail("Runtime work folder is not writable: \(error)") }
        NotificationCenter.default.addObserver(self, selector: #selector(leftForeground), name: UIApplication.willResignActiveNotification, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(enteredForeground), name: UIApplication.didBecomeActiveNotification, object: nil)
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
    @objc private func leftForeground() {
        clearInput()
        if freePlay, !paused, !failed {
            let task = UIApplication.shared.beginBackgroundTask(withName: "HALLOW world save")
            saveFree(toTelegram: false) { _ in if task != .invalid { UIApplication.shared.endBackgroundTask(task) } }
        }
        if gameMode, !paused, !failed, saves != nil { _ = host?.save() }
        if playerControlledWorld { view?.isPaused = true; sound?.pause() }
    }
    @objc private func enteredForeground() {
        guard playerControlledWorld, !paused, !failed else { return }
        clearInput(); openWorld?.resetClock(); sound?.resume(); lastTime = CACurrentMediaTime(); view?.isPaused = false
    }
    /// Continue after Exit (HALLOW's library calls this when the player taps the game again).
    func resume() {
        guard paused, !failed else { return }
        freeSessionClosed = false
        if freeNeedsReload, freePlay { freeNeedsReload = false; startFree() }
        clearInput(); openWorld?.resetClock(); host?.revive(); paused = false; rulesEpoch = 0; lastTime = CACurrentMediaTime(); view?.isPaused = false
    }
    /// SALTLINE's menus are open: the car stands still in the last picture and nothing is drawn (Saltline.swift); false: on again.
    func freeze(_ on: Bool) {
        guard drive != nil else { return }
        clearInput(); drive?.gas = false; drive?.brakePedal = false; drive?.leftHeld = false; drive?.rightHeld = false
        lastTime = CACurrentMediaTime(); lastDrawCall = 0; view?.isPaused = on; UIApplication.shared.isIdleTimerDisabled = !on
    }
    /// The Telegram account changed: this session must not go on.
    func stop() { clearInput(); sound?.stop(); failed = true; paused = true; view?.isPaused = true; hud = "this game session is closed" }
    private var dataFolder: URL? { shipped }
    /// Stop the rules side so its save files are complete, then hand control back (HALLOW syncs saves after this).
    func exit() {
        if inspectingSurface { clearInput(); paused = true; view?.isPaused = true; inspectionFinalStats = inspectionStats?.summary(drawable: lastSize); writeStatus(); onExit?(); return }
        freeNeedsReload = freeLoading
        freeSessionClosed = true
        clearInput(); sound?.stop()
        if saves != nil {
            if !paused, !failed { savedOnExit = host?.save() ?? false }
            paused = true; view?.isPaused = true; fire = false; jump = false; move = .zero
        } else {
            gameMode = false; paused = true; view?.isPaused = true
            if host != nil { host = nil; _ = jn_title_close() }
        }
        if freeLoading || failed || !freePlay { onExit?(); return }
        saveFree(toTelegram: true) { [self] saved in
            // A failed disk write keeps the live world paused and its error
            // visible. The player can retry Exit without losing this session.
            if saved { onExit?() }
        }
    }

    func attach(_ v: MTKView) {
        view = v; v.device = device; v.colorPixelFormat = .bgra8Unorm; v.depthStencilPixelFormat = .depth32Float; v.clearDepth = 1
        guard !failed else { return }
        v.clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 1); v.preferredFramesPerSecond = 120
        v.contentScaleFactor = UIScreen.main.nativeScale; v.isMultipleTouchEnabled = true; v.delegate = self
        if LaunchArgs.all.contains("-drive") { v.framebufferOnly = false; v.depthStencilStorageMode = .memoryless }       // SALTLINE keeps screenshots of what the phone drew
        if !LaunchArgs.all.contains("-no-metal-link"), LaunchArgs.all.contains("-drive"), let t = v as? TouchView { t.drive120() }
        // Shown again after a visit to the library: the game is already set up, only the new view is connected.
        if attached { v.isPaused = paused; return }
        attached = true
        UIApplication.shared.isIdleTimerDisabled = true; UIDevice.current.isBatteryMonitoringEnabled = true
        heartbeat = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in self?.beat() }
        if LaunchArgs.all.contains("-bench") { for old in ["finished.json", "error.txt", "timeline.jsonl", "status.json"] { try? FileManager.default.removeItem(at: documents.appendingPathComponent(old)) } }
        let files = (try? FileManager.default.contentsOfDirectory(atPath: dataFolder?.path ?? "")) ?? []
        let made = ((try? FileManager.default.contentsOfDirectory(atPath: prepared.path)) ?? []).filter { $0.hasSuffix(".jsnw") && !files.contains($0) }      // levels prepared on this phone earlier
        available = (files + made).filter { $0.hasSuffix(".jsnw") }.map { String($0.dropLast(5)) }.sorted { ($0 == "bighall" ? 0 : 1, $0) < ($1 == "bighall" ? 0 : 1, $1) }
        available += files.filter { $0.hasSuffix(".stream") }.map { String($0.dropLast(7)) + "-streamed" }.sorted()     // levels split by regions.py (plan milestone 6)
        let own = (try? FileManager.default.contentsOfDirectory(atPath: dataFolder?.appendingPathComponent("games").path ?? "")) ?? []
        available += own.filter { $0.hasSuffix(".stream") }.map { String($0.dropLast(7)) + "-streamed" }.filter { !available.contains($0) }.sorted()   // games from scene_bake.py
        let placedGames = (try? FileManager.default.contentsOfDirectory(atPath: documents.appendingPathComponent("games").path)) ?? []
        available += placedGames.filter { $0.hasSuffix(".stream") && FileManager.default.fileExists(atPath: documents.appendingPathComponent("games/" + $0 + "/base.jsnw").path) }
            .map { String($0.dropLast(7)) + "-streamed" }.filter { !available.contains($0) }.sorted()         // levels copied onto the phone after the build (SALTLINE)
        let args = LaunchArgs.all
        if inspectingSurface {
            for name in ["inspection.json", "inspection.rgb"] { try? FileManager.default.removeItem(at: documents.appendingPathComponent(name)) }
            mark("surface-inspection-loading")
        }
        if inspectingSurface, !Set(args).isDisjoint(with: ["-telegram", "-ow", "-pg", "-bench", "-hallow2"]) {
            failed = true; fail("Surface inspection cannot run a title, test-world simulation or Telegram session."); writeStatus(); return
        }
        // -telegram: the level came down from Telegram before play (TelegramLink.preparePlay), whether or not the app carries a copy
        if args.contains("-telegram"), let i = args.firstIndex(of: "-pack"), i + 1 < args.count, args[i + 1].hasSuffix("-streamed"), !available.contains(args[i + 1]) { available.append(args[i + 1]) }
        if let i = args.firstIndex(of: "-pack"), i + 1 < args.count, available.contains(args[i + 1]) { available = [args[i + 1]] + available.filter { $0 != args[i + 1] } }
        if args.contains("-only"), let first = available.first { available = [first] }          // benchmark just the scene named by -pack
        makeThings()
        guard let first = available.first else {
            if inspectingSurface { failed = true; fail("Surface inspection input is missing."); writeStatus(); return }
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
        if inspectingSurface {
            guard load(first), let shipped = shipped, let renderer = renderer, let surface = renderer.surface,
                  let poses = poses, let firstPose = poses.path.first,
                  poses.captureWidth == 320, poses.captureHeight == 180,
                  poses.poses.count > 0, poses.poses.count <= 6 else {
                failed = true; fail("Surface inspection requires a prepared surface and one to six 320x180 check views."); writeStatus(); return
            }
            camera = poses.camera(firstPose); freeLoading = true
            let eye = camera.eye, folder = documents, runID = inspectionRunID
            DispatchQueue.global(qos: .userInitiated).async { [weak self] in
              do {
                guard surface.loadAll(around: eye, timeout: 30) else {
                    throw PackError(description: "surface assets did not finish loading")
                }
                // Surface readiness is synchronized internally. Capture and
                // renderer counters stay on their owning drawing thread.
                DispatchQueue.main.async {
                  guard let self = self, !self.paused, !self.failed else { return }
                  do {
                var images = Data()
                for pose in poses.poses { images.append(contentsOf: try poses.capture(renderer, pose)) }
                try images.write(to: folder.appendingPathComponent("inspection.rgb"), options: .atomic)
                let receipt: [String: Any] = ["scope": "original-scene-inspection", "gameplay": false,
                    "runID": runID, "far": ViewCamera.farPlane,
                    "telegramDelivery": false, "titleRules": false, "width": 320, "height": 180,
                    "views": poses.poses.count, "baseSHA256": SHA256.hash(data: try Data(contentsOf: shipped.appendingPathComponent(Game.owGameName(args) + ".stream/base.jsnw"))).map { String(format: "%02x", $0) }.joined(),
                    "tiles": surface.loadedTileCount, "materials": surface.loadedMaterialCount,
                    "uniqueTextures": surface.uniqueMaterialTextureCount, "assetErrors": surface.assetLoadErrors]
                try JSONSerialization.data(withJSONObject: receipt, options: [.prettyPrinted, .sortedKeys]).write(to: folder.appendingPathComponent("inspection.json"), options: .atomic)
                    self.freePlay = true; self.freeStart = CACurrentMediaTime(); self.freeLoading = false
                    self.inspectionStats = RunStats(name: "surface inspection; no title simulation", scale: 1, cells: 0)
                    self.stage = "surface-inspection"; self.hud = "SCENE INSPECTION ONLY: left thumb moves, right thumb looks. GTA rules are not running."
                    self.writeStatus()
                  } catch { self.freeLoading = false; self.failed = true; self.fail("Surface inspection: \(error)"); self.writeStatus() }
                }
              } catch { DispatchQueue.main.async {
                    guard let self = self, !self.paused else { return }
                    self.freeLoading = false; self.failed = true; self.fail("Surface inspection: \(error)"); self.writeStatus()
              } }
            }
        } else if manualWorldControls {
            guard load(first), let ow = openWorld else { fail("interactive world requires its prepared rules and actors"); return }
            if renderer?.surface != nil {
                guard let poses = poses, !poses.path.isEmpty else { fail("interactive surface requires a starting pose"); return }
                startFree()
            } else if eyeAboveFloor < 256 { camera.eye.z += 64 - eyeAboveFloor; eyeAboveFloor = 64 }
            clearInput(); ow.resetClock(); owPlayStart = CACurrentMediaTime(); owLastSecond = owPlayStart
            let s = ow.stats()
            owMark = (shownTotal, lateTotal, gpuTotal, gpuFrames, RunStats.cpuSeconds(), owPlayStart, s.spawns, 0, pack?.regions?.fetchedBytes ?? 0)
            stage = "interactive-shared-world"; hud = "Shared test world: left thumb moves, right thumb aims; buttons control actions"
            NSLog("CELLS OW manual input ready pack=%@; shared test-world rules, not GTA gameplay", packName)
        } else if args.contains("-bench") {
            if let i = args.firstIndex(of: "-minutes"), i + 1 < args.count, let m = Double(args[i + 1]) { sustainedMinutes = m }
            benchmarking = true; queue = args.contains("-prepare-only") ? [] : available; hud = "benchmark starting"
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { [weak self] in self?.beginPack() }       // let the app finish launching first
        } else if args.contains("-drive") {      // after launch has finished: the level's first tiles are waited for, and iOS stops an app that hangs while launching
            if load(first) { DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) { [weak self] in self?.startDrive() } }
        }
        else if load(first) { hud = "scene \(packName)"; startGame() }
    }

    /// Once a second: say what the app is doing, and move the benchmark on even if the draw loop has stalled.
    private func beat() {
        if stats != nil, CACurrentMediaTime() >= stepEnd + 2 { nextStep() }
        writeStatus(); guard benchmarking || finished else { return }
        // One line per second, kept even if a later stage fails: enough to compute frames per second and GPU share from outside.
        liveLock.lock(); let g = live.suffix(120); liveLock.unlock()
        let gpuMs: Double = g.isEmpty ? 0 : Double(g.reduce(0, +)) / Double(g.count) * 1000
        let line = String(format: "{\"t\":%.3f,\"frame\":%lld,\"gpuMs\":%.4f,\"heat\":%lld,\"pack\":\"%@\",\"step\":\"%@\",\"stage\":\"%@\"}\n", Double(CACurrentMediaTime()), Int(frame),
                          gpuMs, Int(ProcessInfo.processInfo.thermalState.rawValue), packName, stats?.name ?? "", stage)
        let url = documents.appendingPathComponent("timeline.jsonl")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); h.closeFile() } else { try? line.write(to: url, atomically: true, encoding: .utf8) }
    }

    /// Leave a trace of where the benchmark is, so a stall can be located from outside.
    private func mark(_ s: String) { stage = s; writeStatus() }

    private func writeStatus() {
        guard benchmarking || finished || gameMode || manualWorldControls || inspectingSurface else { return }
        var s: [String: Any] = ["frame": frame, "gameMode": gameMode, "level": host?.level ?? "", "eye": [camera.eye.x, camera.eye.y, camera.eye.z], "stage": stage, "runsSaved": runs.count, "drawable": [lastSize.0, lastSize.1], "appState": UIApplication.shared.applicationState.rawValue, "pack": packName, "step": stats?.name ?? "",
                                "benchmarking": benchmarking, "finished": finished, "message": hud,
                                "regions": pack?.regions.map { ["here": $0.regionsHere, "bytesHere": $0.bytesHere, "fetched": $0.fetched, "fetchedBytes": $0.fetchedBytes,
                                                                "evicted": $0.evicted, "notYetHere": $0.notYetHere, "rejected": $0.rejected] } ?? [:]]
        if inspectingSurface {
            s["scope"] = "original-scene-inspection"; s["gameplay"] = false; s["titleRules"] = false; s["failed"] = failed; s["runID"] = inspectionRunID; s["paused"] = paused
            if let surface = renderer?.surface { s["surface"] = ["tiles": surface.loadedTileCount, "materials": surface.loadedMaterialCount,
                "uniqueTextures": surface.uniqueMaterialTextureCount, "assetErrors": surface.assetLoadErrors,
                "tilesDrawn": surface.lastTiles, "trianglesDrawn": surface.lastTriangles, "framesMissingTiles": surface.framesMissingTiles] }
            if let stats = inspectionStats { s["inspectionTiming"] = inspectionFinalStats ?? stats.summary(drawable: lastSize) }
        }
        if let d = try? JSONSerialization.data(withJSONObject: s) { try? d.write(to: documents.appendingPathComponent("status.json"), options: .atomic) }
    }

    private func fail(_ message: String) {
        hud = "ERROR " + message; print("CELLS ERROR \(message)")
        let url = documents.appendingPathComponent("error.txt"); let old = (try? String(contentsOf: url)) ?? ""
        try? (old + message + "\n").write(to: url, atomically: true, encoding: .utf8)
    }

    /// Do the cloud's pictures lie in this level's own folder?
    private func playbackHere(_ name: String) -> Bool {
        let base: String = name.hasSuffix("-streamed") ? String(name.dropLast(9)) : name
        if SLWhere.folder(base) != nil { return true }          // (from the Mac, or from the player's own Telegram: StoreScreen.swift)
        var at: [URL] = [documents.appendingPathComponent("games/" + base + ".stream"), documents]
        if let d = dataFolder { at.append(d.appendingPathComponent("games/" + base + ".stream")); at.append(d.appendingPathComponent(base + ".stream")) }
        return at.contains { FileManager.default.fileExists(atPath: $0.appendingPathComponent("playback/index.json").path) }
    }
    @discardableResult private func load(_ name: String) -> Bool {
        do {
            let own = prepared.appendingPathComponent(name + ".jsnw"), came = dataFolder?.appendingPathComponent(name + ".jsnw")
            let p: Pack
            // SALTLINE with the cloud's pictures: of the level only the ground under the car (-keep-level: all of it, as before 24 December)
            let args = LaunchArgs.all, lean: Bool = args.contains("-drive") && args.contains("-playback") && !args.contains("-keep-level") && !args.contains("-playback-mixed") && playbackHere(name)
            Pack.skipMesh = lean; RegionStore.lazy = lean; SurfaceWorld.groundOnly = lean
            if name.hasSuffix("-streamed"), let data = dataFolder { p = try openStreamed(String(name.dropLast(9)), data: data) }
            else { p = try Pack(url: came.map { FileManager.default.fileExists(atPath: $0.path) } == true ? came! : own) }
            var q = dataFolder.flatMap { try? EvalPoses(url: $0.appendingPathComponent((name.hasSuffix("-streamed") ? String(name.dropLast(9)) : name) + "-poses.json")) }
            if LaunchArgs.all.contains("-ow"), let f = owFolder { q = try? EvalPoses(url: f.appendingPathComponent("openworld-poses.json")) }
            let r = try CellRenderer(device: device, pack: p); r.boxSource = { [weak self] name in self?.gameFiles?.read(name).flatMap { GodsEye.boxData($0) } }; pack = p; poses = q; renderer = r; packName = name; camera = ViewCamera(eye: p.eye, yaw: 0, pitchUp: 0); view?.clearColor = p.background
            if let sh = p.surfaceHeader, let store = p.regions { r.surface = try SurfaceWorld(device: device, header: sh, store: store) }
            var drop: Float = 0; while drop < 256, p.isOpen(p.eye - SIMD3(0, 0, drop + 2)) { drop += 2 }; eyeAboveFloor = drop < 256 ? drop : 46
            if LaunchArgs.all.contains("-pg") { setupTestGame(p) } else { proving = nil }
            if LaunchArgs.all.contains("-ow") { setupOpenWorld(p) }
            return true
        } catch { fail("scene \(name): \(error)"); return false }
    }

    /// The test game (Experiments/ProvingGround): its rules run on the phone and its people, animals, cars and loose objects are drawn
    /// live over the stored views. -pg turns it on; -civilians, -soldiers (per team), -animals, -cars, -props set the crowd.
    private func setupTestGame(_ p: Pack) {
        let args = LaunchArgs.all
        func count(_ flag: String, _ fallback: Int) -> Int { if let i = args.firstIndex(of: flag), i + 1 < args.count, let v = Int(args[i + 1]) { return v }; return fallback }
        do {
            let g = try ProvingGround(pack: p, civilians: count("-civilians", 60), soldiersPerTeam: count("-soldiers", 8), animals: count("-animals", 15),
                                      cars: count("-cars", 3), props: count("-props", 40), seed: 7)
            if actors == nil, let url = dataFolder?.appendingPathComponent("actors.pga") { actors = try ActorRenderer(device: device, url: url) }
            // skins: the moving things as baked pictures (God's Eye), unless -live asks for their meshes drawn live
            if skins == nil, !args.contains("-live"), let url = dataFolder?.appendingPathComponent("skins.pgs"), FileManager.default.fileExists(atPath: url.path) {
                let sk = try SkinRenderer(device: device, url: url); skins = sk
                NSLog("CELLS TESTGAME skins loaded memoryMB=%.1f", Double(sk.memoryBytes) / 1_048_576)
            }
            proving = g; let s = g.stats()
            NSLog("CELLS TESTGAME ready people=%d animals=%d cars=%d props=%d", s.humans, s.animals, s.cars, s.props)
        } catch { proving = nil; NSLog("CELLS TESTGAME error %@", "\(error)"); fail("test game: \(error)") }
    }

    /// The Witcher-profile test: open-world rules, skins, particles and sound, all from the game's folder (Telegram when -telegram).
    private func setupOpenWorld(_ p: Pack) {
        guard let f = owFolder else { fail("open world: no folder"); return }
        do {
            let ow = try OpenWorld(pack: p, rules: f.appendingPathComponent("openworld.rules"), extras: f.appendingPathComponent("openworld-extras.json"))
            let sk = try SkinRenderer(device: device, url: f.appendingPathComponent("skins.pgs")); sk.sunDirection = ow.toSun
            let ar = try ActorRenderer(device: device, url: f.appendingPathComponent("actors.pga")); ar.sunDirection = ow.toSun
            openWorld = ow; skins = sk; actors = ar; particles = try ParticleRenderer(device: device); sound = OWSound(); shadows = ContactShadows(device: device)
            renderer?.lookahead = 5; ViewCamera.farPlane = 130_000
            if let d = try? Data(contentsOf: f.appendingPathComponent("openworld-poses.json")), let j = try JSONSerialization.jsonObject(with: d) as? [String: Any], let list = j["stretches"] as? [[String: Any]] {
                owStretches = list.map { (name: $0["name"] as? String ?? "", from: $0["from"] as? Int ?? 0, to: $0["to"] as? Int ?? 0) }
                owFootFrom = owStretches.first { $0.name == "dismount" }?.to ?? Int.max
                owModes = owStretches.map { (from: $0.from, to: $0.to, mode: Int32($0.name.hasPrefix("fly") ? 2 : ($0.name.contains("foot") || $0.name.contains("dialogue") || $0.name.contains("roam")) ? 1 : 0)) }
            }
            let s = ow.stats()
            NSLog("CELLS OW ready active=%d villagers=%d guards=%d bandits=%d wolves=%d deer=%d carts=%d skinsMB=%.1f fires=%lld chimneys=%lld sound=%@ %@",
                  s.active, s.villagers, s.guards, s.bandits, s.wolves, s.deer, s.carts, Double(sk.memoryBytes) / 1_048_576, Int64(ow.fires.count), Int64(ow.chimneys.count),
                  (sound?.running ?? false) ? "on" : "off", sound?.error ?? "")
        } catch { openWorld = nil; NSLog("CELLS OW error %@", "\(error)"); fail("open world: \(error)") }
    }

    /// One line a second of what the phone did (and every tenth second to the console), kept in Documents/ow-seconds.json.
    private func owSecond(now: Double, t: Double, elapsed: Double) {
        guard let ow = openWorld, let renderer = renderer else { return }
        owLastSecond = now
        liveLock.lock(); let shown = shownTotal, late = lateTotal, gpu = gpuTotal, gf = gpuFrames; let recent = liveShown.filter { $0 > now - 1.05 }; liveLock.unlock()
        var worst = 0.0; if recent.count > 1 { for k in 1..<recent.count { worst = max(worst, recent[k] - recent[k - 1]) } }
        let cpu = RunStats.cpuSeconds(); let st = ow.stats(); let atmo = Atmosphere.at(t)
        let frames = shown - owMark.shown, lateN = late - owMark.late, gpuMs = gf > owMark.gpuFrames ? (gpu - owMark.gpu) / Double(gf - owMark.gpuFrames) * 1000 : 0
        let cpuShare = (cpu - owMark.cpu) / max(now - owMark.wall, 0.001) / Double(ProcessInfo.processInfo.activeProcessorCount) * 100
        if GPUProbe.on { NSLog("%@", "CELLS PROBE mode=\(GPUProbe.name) gpuMs=\(String(format: "%.2f", gpuMs)) frames=\(frames)" as NSString) }
        let pose = Int(max(0, t) * 20); let stretch = playerControlledWorld ? "player-controlled" : owStretches.first { pose >= $0.from && pose < $0.to }?.name ?? "end"
        let store = renderer.pack.regions; let tg = TelegramLink.shared; let fetchedBytes = store?.fetchedBytes ?? 0
        let rec: [String: Any] = ["t": Int(t), "stretch": stretch, "fps": frames, "late": lateN, "worstMs": worst * 1000, "gpuMs": gpuMs, "gpuBusy": gpuMs * Double(frames) / 10, "cpu": cpuShare,
                                  "heat": ProcessInfo.processInfo.thermalState.rawValue, "memMB": appMemoryMB(), "thinFrames": owThin, "hours": atmo.hours, "weather": atmo.weather,
                                  "active": st.active, "villagers": st.villagers, "guards": st.guards, "bandits": st.bandits, "monsters": st.monsters, "wolves": st.wolves, "deer": st.deer, "dogs": st.dogs,
                                  "carts": st.carts, "burning": st.burning, "newThisSecond": st.spawns - owMark.spawns, "swings": st.swings, "bolts": st.bolts, "igni": st.igni, "aard": st.aard, "kills": st.kills,
                                  "rulesMs": st.meanStepMs, "rulesMaxMs": st.maxStepMs, "bossHealth": st.bossHealth, "bossAttacks": st.bossAttacks, "skins": skins?.lastDrawn ?? 0, "liveMeshes": actors?.lastDrawn ?? 0, "particles": particles?.lastDrawn ?? 0, "sounds": (sound?.played ?? 0) - owMark.sounds,
                                  "regionsHere": store?.regionsHere ?? 0, "cacheMB": Double(store?.bytesHere ?? 0) / 1_048_576, "fetched": store?.fetched ?? 0, "fetchedMBThisSecond": Double(fetchedBytes - owMark.fetchedBytes) / 1_048_576,
                                  "evicted": store?.evicted ?? 0, "notYetHere": store?.notYetHere ?? 0, "telegramDownloads": tg.downloads, "telegramWaitS": tg.downloadSeconds, "standInFrames": renderer.standInFrames]
        let mt = mainTimes; mainTimes = MainTimes(); let batch = ow.takeBatchStats(); let wd = Watchdog.shared.take()
        var rec2 = rec
        let mainRec: [String: Any] = ["maxMs": mt.total, "gapMs": mt.gap, "framesOver6ms": mt.slow, "advance": mt.advance, "particles": mt.particles, "sound": mt.sound, "prefetch": mt.prefetch,
                        "drawable": mt.drawable, "encode": mt.encode, "commit": mt.commit, "rulesBatchMaxMs": batch.maxMs, "rulesDroppedSteps": batch.dropped,
                        "watchdogGapMs": wd.gapMs, "mainHangMs": wd.mainHangMs, "hangInDraw": wd.inDraw]
        rec2["main"] = mainRec; rec2["elapsed"] = Int(elapsed); rec2["inputMode"] = playerControlledWorld ? "manual" : "recorded-benchmark"
        owSeconds.append(rec2)
        if Int(elapsed) % 10 == 0 || frames < 110 || worst > 0.05 || mt.gap > 50 || wd.mainHangMs > 50 {
            if elapsed >= owRouteSeconds, owRouteSeconds > 0 { NSLog("CELLS OW elapsed=%lld pass=%lld battery=%.2f", Int64(elapsed), Int64(elapsed / owRouteSeconds) + 1, UIDevice.current.batteryLevel) }
            NSLog("CELLS OW t=%lld %@ fps=%lld late=%lld worstMs=%.1f gpuMs=%.2f busy=%.0f%% cpu=%.0f%% heat=%lld memMB=%.0f thin=%lld | %02lld:%02lld %@ | active=%d new=%lld swings=%lld bolts=%lld igni=%lld aard=%lld kills=%lld burning=%d | skins=%lld live=%lld particles=%lld sounds=%lld | cacheMB=%.0f fetched=%lld evicted=%lld notYet=%lld tgWait=%.1f standIn=%lld",
                  Int64(t), stretch, Int64(frames), Int64(lateN), worst * 1000, gpuMs, gpuMs * Double(frames) / 10, cpuShare, Int64(ProcessInfo.processInfo.thermalState.rawValue), appMemoryMB(), Int64(owThin),
                  Int64(atmo.hours), Int64((atmo.hours - floor(atmo.hours)) * 60), atmo.weather, st.active, st.spawns - owMark.spawns, st.swings, st.bolts, st.igni, st.aard, st.kills, st.burning,
                  Int64(skins?.lastDrawn ?? 0), Int64(actors?.lastDrawn ?? 0), Int64(particles?.lastDrawn ?? 0), Int64((sound?.played ?? 0) - owMark.sounds),
                  Double(store?.bytesHere ?? 0) / 1_048_576, Int64(store?.fetched ?? 0), Int64(store?.evicted ?? 0), Int64(store?.notYetHere ?? 0), tg.downloadSeconds, Int64(renderer.standInFrames))
            NSLog("CELLS OW t=%lld main maxMs=%.1f gapMs=%.1f over6ms=%lld | advance=%.2f particles=%.2f sound=%.2f prefetch=%.2f drawable=%.2f encode=%.2f commit=%.2f | rulesBatchMaxMs=%.2f droppedSteps=%lld | watchdogGapMs=%.1f mainHangMs=%.1f hangIn=%@",
                  Int64(t), mt.total, mt.gap, Int64(mt.slow), mt.advance, mt.particles, mt.sound, mt.prefetch, mt.drawable, mt.encode, mt.commit, batch.maxMs, Int64(batch.dropped),
                  wd.gapMs, wd.mainHangMs, (wd.inDraw ? "draw" : "between-frames") as NSString)
            if let sf = renderer.surface {
                NSLog("CELLS SURFACE t=%lld tilesLoaded=%lld tilesDrawn=%lld triangles=%lld framesMissingTiles=%lld tileErrors=%lld drawn=%lldx%lld metalfx=%@ free=%@ eye=%.0f,%.0f,%.0f",
                      Int64(t), Int64(sf.loadedTileCount), Int64(sf.lastTiles), Int64(sf.lastTriangles), Int64(sf.framesMissingTiles), Int64(sf.tileLoadErrors),
                      Int64(lastSize.0), Int64(lastSize.1), ((upscaler?.active ?? false) ? "on" : "off") as NSString, (freePlay ? "yes" : "no") as NSString, camera.eye.x, camera.eye.y, camera.eye.z)
            }
        }
        if Int(elapsed) % 10 == 0 { let snapshot = owSeconds, url = documents.appendingPathComponent("ow-seconds.json")      // written off the main thread
            DispatchQueue.global(qos: .utility).async { if let d = try? JSONSerialization.data(withJSONObject: snapshot, options: []) { try? d.write(to: url) } } }
        owMark = (shown, late, gpu, gf, cpu, now, st.spawns, sound?.played ?? 0, fetchedBytes); owThin = 0; owFrames = 0
    }

    /// Plan milestone 6 on the phone: a level split into base.jsnw + region files (regions.py). The regions are copied from the
    /// app's own folder at a set link speed (-link MB/s, default 8), standing in for the Telegram download, into a cache of at
    /// most -cache-mb (default 1024). -cold empties the cache first, as on the first day.
    private func openStreamed(_ base: String, data: URL) throws -> Pack {
        let args = LaunchArgs.all, fromTelegram = args.contains("-telegram")
        // -telegram: the base file came down before play (TelegramLink.preparePlay) and every region comes from Telegram while playing
        let placed = SLWhere.folder(base) ?? documents.appendingPathComponent("games/" + base + ".stream")   // copied onto the phone after the app was built (SALTLINE)
        let own = FileManager.default.fileExists(atPath: placed.appendingPathComponent("base.jsnw").path) ? placed : data.appendingPathComponent("games/" + base + ".stream")       // a game from scene_bake.py, shipped in Data/games
        let source = fromTelegram ? TelegramLink.shared.playFolder.appendingPathComponent(base + ".stream")
                                  : FileManager.default.fileExists(atPath: own.path) ? own : data.appendingPathComponent(base + ".stream")
        let cache = documents.appendingPathComponent("streamed/" + base)
        func number(_ flag: String, _ fallback: Double) -> Double { if let i = args.firstIndex(of: flag), i + 1 < args.count, let v = Double(args[i + 1]) { return v }; return fallback }
        if args.contains("-cold") { try? FileManager.default.removeItem(at: cache) }
        let p = try Pack(url: source.appendingPathComponent("base.jsnw"), regionCache: cache)
        guard let store = p.regions else { throw PackError(description: "\(base).stream/base.jsnw is not a streamed level") }
        let link = number("-link", 8) * 1_048_576; store.budget = Int(number("-cache-mb", 1024) * 1_048_576)
        if args.contains("-ow") { store.parallel = args.contains("brutal-streamed") || args.contains("-game") ? 6 : 3 }
        if fromTelegram {
            // SALTLINE keeps its regions in a few packs (LevelPacks); other games one Telegram file a region
            let packed = LevelPacks.index(source.appendingPathComponent("packs.json"))
            if packed != nil { store.parallel = 4 }
            store.fetch = { name, file, done in
                if let e = packed?.regions[name] { LevelPacks.one(tg: TelegramLink.shared, game: base, name: name, entry: e, dest: file) { ok in done(ok) }; return }
                // straight into the cache, and TDLib's own copy deleted: the game takes the phone's storage once
                TelegramLink.shared.fetchInto(name: base + ".stream/regions/" + name + ".jsnr", dest: file) { ok in done(ok) }
            }
            return p
        }
        // -http URL: regions not on the phone come straight from that web folder (SALTLINE: the level's own branch on GitHub),
        // so a level larger than the Mac's free space needs only its small files placed on the phone
        if let i = args.firstIndex(of: "-http"), i + 1 < args.count, let root = URL(string: args[i + 1]) {
            store.parallel = 8
            store.fetch = { name, file, done in
                let local = source.appendingPathComponent("regions/" + name + ".jsnr")
                let size = (try? FileManager.default.attributesOfItem(atPath: local.path)[.size] as? NSNumber)?.intValue
                if let size = size, size == store.infos[name]?.bytes {
                    DispatchQueue.global(qos: .utility).async { do { try? FileManager.default.removeItem(at: file); try FileManager.default.copyItem(at: local, to: file); done(true) } catch { done(false) } }
                    return
                }
                URLSession.shared.downloadTask(with: root.appendingPathComponent("regions/" + name + ".jsnr")) { tmp, response, _ in
                    guard let tmp = tmp, (response as? HTTPURLResponse)?.statusCode == 200 else { done(false); return }
                    do { try? FileManager.default.removeItem(at: file); try FileManager.default.moveItem(at: tmp, to: file); done(true) } catch { done(false) }
                }.resume()
            }
            return p
        }
        store.fetch = { name, file, done in
            DispatchQueue.global(qos: .utility).async {
                do {
                    let d = try Data(contentsOf: source.appendingPathComponent("regions/" + name + ".jsnr"))
                    Thread.sleep(forTimeInterval: Double(d.count) / link)
                    try d.write(to: file, options: .atomic); done(true)
                } catch { done(false) }
            }
        }
        return p
    }

    /// Double-tap: switch between the real game and free walking through the other scenes.
    func nextScene() {
        guard !benchmarking, !freePlay, !manualWorldControls, !available.isEmpty else { return }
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
        // the open-world tests carry no Quake files (id1/pak0.pak); their moving things come from the game's own folder
        guard FileManager.default.fileExists(atPath: data.appendingPathComponent("id1/pak0.pak").path) else { NSLog("CELLS no id1/pak0.pak here: the Quake test's moving things are off"); return }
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
        if openWorld != nil {                                 // the Witcher-profile ride: one judged run along the whole route, cold
            runs = []; v.contentScaleFactor = UIScreen.main.nativeScale
            NSLog("CELLS PHONE device=%@ system=%@ lowPowerMode=%@ maxFPS=%lld battery=%.2f heat=%lld", machine(), UIDevice.current.systemVersion, ProcessInfo.processInfo.isLowPowerModeEnabled ? "on" : "off",
                  UIScreen.main.maximumFramesPerSecond, UIDevice.current.batteryLevel, ProcessInfo.processInfo.thermalState.rawValue)
            owRouteSeconds = Double(poses.path.count - 1) / 20
            if LaunchArgs.all.contains("-free") { startFree(); return }
            var soak = 0.0; if let i = LaunchArgs.all.firstIndex(of: "-soak-minutes"), i + 1 < LaunchArgs.all.count, let m = Double(LaunchArgs.all[i + 1]) { soak = m * 60 }
            steps = [BenchStep(name: soak > 0 ? "witcher-profile soak" : "witcher-profile ride", seconds: soak > 0 ? soak : owRouteSeconds, scale: 1, cells: 6)]
            if soak > 0 { NSLog("CELLS OW soak minutes=%.0f route=%.1f s passes=%.1f", soak / 60, owRouteSeconds, soak / owRouteSeconds) }
            owMark = (shownTotal, lateTotal, gpuTotal, gpuFrames, RunStats.cpuSeconds(), CACurrentMediaTime(), 0, 0, 0)
            save(); nextStep(); owLastSecond = CACurrentMediaTime(); return
        }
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
        NSLog("CELLS PHONE device=%@ system=%@ lowPowerMode=%@ maxFPS=%lld battery=%.2f heat=%lld", machine(), UIDevice.current.systemVersion, ProcessInfo.processInfo.isLowPowerModeEnabled ? "on" : "off",
              UIScreen.main.maximumFramesPerSecond, UIDevice.current.batteryLevel, ProcessInfo.processInfo.thermalState.rawValue)
        NSLog("CELLS OFFSCREEN pack=%@ %@", name, off.keys.sorted().map { String(format: "%@=%.3f", $0, (off[$0] as? Double) ?? 0) }.joined(separator: " "))
        steps = [BenchStep(name: "warm-up (not judged)", seconds: 15, scale: 1, cells: 6), BenchStep(name: "native-6cells", seconds: 20, scale: 1, cells: 6), BenchStep(name: "half-6cells", seconds: 20, scale: 0.5, cells: 6),
                 BenchStep(name: "native-fast-4x", seconds: 20, scale: 1, cells: 6, pathRate: 80)]
        let stress = thingRenderer != nil && !benchModels.isEmpty && !LaunchArgs.all.contains("-pg")     // the test game brings its own moving things
        if stress { steps += [BenchStep(name: "native-300things", seconds: 20, scale: 1, cells: 6, things: 300), BenchStep(name: "half-300things", seconds: 20, scale: 0.5, cells: 6, things: 300)] }
        steps.append(BenchStep(name: "native-6cells-again", seconds: 20, scale: 1, cells: 6))
        // -sustain-half: the long run at half resolution per side, the setting the 20% target is measured at
        let half = LaunchArgs.all.contains("-sustain-half"), label = half ? "half" : "native"
        if done.isEmpty && sustainedMinutes > 0 { steps.append(BenchStep(name: stress ? "sustained-\(label)-6cells-300things" : "sustained-\(label)-6cells", seconds: sustainedMinutes * 60, scale: half ? 0.5 : 1, cells: 6, things: stress ? 300 : 0)) }
        save(); nextStep()
    }

    /// SALTLINE: drive the level's route in a car (Drive.swift). The level's light is its own (surface light); the car, its
    /// shadow and the far world's backdrop are drawn live over it.
    private func startDrive() {
        // -screen-scale S: the frame shown at S of the screen's own resolution (the display scales it up for free); MetalFX and the
        // camera pass then work on S*S of the pixels
        playScale = 1                                       // the screen's full resolution (graphics first)
        if let k = LaunchArgs.all.firstIndex(of: "-screen-scale"), k + 1 < LaunchArgs.all.count, let v = Double(LaunchArgs.all[k + 1]), v >= 0.4, v <= 1 { playScale = CGFloat(v) }
        else if Playback.box, LaunchArgs.all.contains("-playback") { playScale = 0.65 }          // (the box, 29 December: 300 pixels to the inch; the pictures themselves hold no more. -no-box: the full frame)
        guard let renderer = renderer, let surface = renderer.surface else { fail("SALTLINE needs a surface-light level: -pack NAME-streamed"); return }
        let base = packName.hasSuffix("-streamed") ? String(packName.dropLast(9)) : packName
        guard let data = shipped else { fail("SALTLINE: no Data folder"); return }
        let placed = SLWhere.folder(base) ?? documents.appendingPathComponent("games/" + base + ".stream"), own = data.appendingPathComponent("games/" + base + ".stream")
        let local = FileManager.default.fileExists(atPath: placed.appendingPathComponent("base.jsnw").path) ? placed : FileManager.default.fileExists(atPath: own.path) ? own : data.appendingPathComponent(base + ".stream")
        // -telegram: the route, the backdrop and the car came down from Telegram with the level (TelegramLink.preparePlay)
        let folder = LaunchArgs.all.contains("-telegram") ? TelegramLink.shared.playFolder.appendingPathComponent(base + ".stream") : local
        do {
            let d = try DriveMode(folder: folder, device: device, auto: LaunchArgs.all.contains("-autodrive"))
            drive = d; driving = true; ViewCamera.farPlane = 400_000; renderer.lookahead = 4
            if LaunchArgs.all.contains("-playback") { Playback.shared = Playback(device: device, levelFolder: folder, documents: documents) }      // the cloud's own views where there are any (Playback.swift)
            Playback.shared?.readSun(data.appendingPathComponent("games/shade.sls"))
            if SurfaceWorld.groundOnly {
                if Playback.rules { let sha: String = base.hasPrefix("saltline") ? String(base.dropFirst(8)) : base; surface.fixed = LaunchArgs.all.contains("-ground-tiles") ? nil : (RoadGround(data.appendingPathComponent("games/ground-" + sha + ".sgr")) ?? RoadGround(data.appendingPathComponent("ground-" + sha + ".sgr")) ?? RoadGround(folder.appendingPathComponent("ground.sgr"))) } else { SurfaceWorld.groundOnly = false }          // (no pictures after all: the level as it was)
                NSLog("CELLS DRIVE ground alone: %@", surface.fixed.map { "one file, \($0.bytes / 1_000_000) MB" } ?? "the level's tiles near the car")
            }
            Alive.shared = Alive(device: device, folder: folder, daylight: d.renderer.skyMap.z > 2.5, quiet: d.sound == nil)      // the place's own life: sound, wind, clouds, surf, leaves (Alive.swift; -no-alive)
            surface.skyTexture = d.renderer.sky; surface.skyMap = SIMD4(d.renderer.skyMap.x, d.renderer.skyMap.y, d.renderer.skyMap.z, 1); surface.wetness = 0.85; surface.glowLevel = 1.6
            if d.renderer.skyMap.z > 2.5 { surface.glowLevel = 0.15; surface.wetness = 0.8; d.renderer.beam = 0 }        // daylight: lamps off, no headlight pool, the road drying
            if SL.hud, Playback.rules { d.reset(at: d.startPoint()) }      // (now that the pictures are known: on the first of them)
            var cam = camera; d.advance(dt: 0.001, surface: nil, camera: &cam, pad: nil); camera = cam
            surface.reach = 120 * 39.37; surface.loadAll(around: camera.eye, timeout: SL.hud && Playback.rules ? 0.05 : 6)      // (behind the start screen it comes by itself) just around the start: the rest streams in while driving
            var far: Float = 350; if let k = LaunchArgs.all.lastIndex(of: "-reach"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]), v > 50 { far = v }
            surface.reach = far * 39.37                 // the stretch ahead (450 m; -reach M): beyond it the haze has met the backdrop
            var plants: Float = 110; if let k = LaunchArgs.all.lastIndex(of: "-plant-reach"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]) { plants = v }
            surface.smallPlantReach = plants > 0 ? plants * 39.37 : .infinity      // grass, ferns, low shrubs drawn to 90 m (0: everywhere)
            var stones: Float = 90                         // roadside rocks, and the small stones on the gravel shoulder
            if let k = LaunchArgs.all.lastIndex(of: "-stone-reach"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]) { stones = v }
            surface.stoneReach = stones > 0 ? stones * 39.37 : .infinity           // stones and pebbles drawn to 110 m
            for k in ["drive-status.json", "error.txt"] { try? FileManager.default.removeItem(at: documents.appendingPathComponent(k)) }
            if let old = try? FileManager.default.contentsOfDirectory(atPath: documents.path) { for f in old where f.hasPrefix("drive-shot-") { try? FileManager.default.removeItem(at: documents.appendingPathComponent(f)) } }
            hud = debugText ? "SALTLINE" : ""
            driveHUD.setRoute(d.route.points.map { SIMD2($0.x, $0.y) })
            SLLife.shared = SLLife(device: device, route: d.route)
            d.renderer.warm(.bgra8Unorm); Alive.shared?.warm(.bgra8Unorm); SLLife.shared?.warm(.bgra8Unorm); SLDissolve.shared.prepare(device, .bgra8Unorm); SLFilm.shared.prepare(device)
            if SL.hud { SLFlow.shared.attach(d) { [weak self] on in self?.freeze(on) }; SLDissolve.shared.warm(device, width: Int(native.width * playScale), height: Int(native.height * playScale), format: .bgra8Unorm) }
            NSLog("CELLS DRIVE start level=%@ route=%lld tiles=%lld auto=%@", base, Int64(d.route.points.count), Int64(surface.loadedTileCount), d.auto ? "yes" : "no")
        } catch { fail("SALTLINE: \(error)") }
    }

    /// GAS / BRAKE (SALTLINE).
    func pedal(_ name: String, _ held: Bool) {
        guard let d = drive else { return }
        switch name { case "GAS": d.gas = held; case "BRAKE": d.brakePedal = held; case "LEFT": d.leftHeld = held; case "RIGHT": d.rightHeld = held; default: break }
    }

    /// The frame with the driver's instruments drawn over it (Documents/hud-shot.jpg): the picture comes from the GPU, the
    /// instruments are drawn again by the same SwiftUI view at the screen's size, inside the screen's safe edges.
    @MainActor private func keepHUDShot(over picture: UIImage) {
        guard let w = view?.window else { return }
        let size = w.bounds.size, edge = w.safeAreaInsets
        if SL.hud { SLShots.keep(over: picture, game: self, size: size, edge: edge, scale: w.screen.scale, to: documents); return }
        let overlay = DriveHUDView(model: driveHUD, game: self, touch: false).padding(EdgeInsets(top: edge.top, leading: edge.left, bottom: edge.bottom, trailing: edge.right)).frame(width: size.width, height: size.height)
        let renderer = ImageRenderer(content: overlay); renderer.scale = w.screen.scale; renderer.isOpaque = false
        guard let hud = renderer.uiImage else { return }
        let format = UIGraphicsImageRendererFormat(); format.scale = w.screen.scale; format.opaque = true
        let whole = CGRect(origin: .zero, size: size)
        let out = UIGraphicsImageRenderer(size: size, format: format).image { _ in picture.draw(in: whole); hud.draw(in: whole) }
        try? out.jpegData(compressionQuality: 0.9)?.write(to: documents.appendingPathComponent("hud-shot.jpg"), options: .atomic)
    }

    /// -metal-link: the picture the screen has given this frame (CAMetalDisplayLink), and the pass into it.
    var linkTime: Double = 0; private var linkLast: Double = 0
    var linkPicture: CAMetalDrawable?; private var linkDepth: MTLTexture?
    private func linkPass(_ view: MTKView, _ d: CAMetalDrawable?) -> MTLRenderPassDescriptor? {
        guard let t = d?.texture else { return nil }
        if linkDepth == nil || linkDepth!.width != t.width || linkDepth!.height != t.height {
            let z = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: t.width, height: t.height, mipmapped: false); z.usage = .renderTarget; z.storageMode = .memoryless; linkDepth = device.makeTexture(descriptor: z)
        }
        let p = MTLRenderPassDescriptor(); p.colorAttachments[0].texture = t; p.colorAttachments[0].loadAction = .clear; p.colorAttachments[0].storeAction = .store; p.colorAttachments[0].clearColor = view.clearColor
        p.depthAttachment.texture = linkDepth; p.depthAttachment.loadAction = .clear; p.depthAttachment.storeAction = .dontCare; p.depthAttachment.clearDepth = 1; return p
    }
    /// A screenshot of the frame just drawn, as the phone showed it, into Documents (PNG).
    private func keepShot(_ cb: MTLCommandBuffer, _ t: MTLTexture, name: String) {
        let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: t.pixelFormat, width: t.width, height: t.height, mipmapped: false); d.storageMode = .shared; d.usage = .shaderRead
        guard let copy = device.makeTexture(descriptor: d), let blit = cb.makeBlitCommandEncoder() else { return }
        blit.copy(from: t, sourceSlice: 0, sourceLevel: 0, sourceOrigin: MTLOrigin(x: 0, y: 0, z: 0), sourceSize: MTLSize(width: t.width, height: t.height, depth: 1), to: copy, destinationSlice: 0, destinationLevel: 0, destinationOrigin: MTLOrigin(x: 0, y: 0, z: 0))
        blit.endEncoding()
        let url = documents.appendingPathComponent(name)
        // (the picture is packed on a queue of its own: done in the completion handler, it held up the next frames for a fifth of a second, seven times in every self-drive)
        cb.addCompletedHandler { _ in DispatchQueue.global(qos: .utility).async {
            let w = copy.width, h = copy.height; var bytes = [UInt8](repeating: 0, count: w * h * 4)
            copy.getBytes(&bytes, bytesPerRow: w * 4, from: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0)
            let info = CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)
            guard let provider = CGDataProvider(data: Data(bytes) as CFData),
                  let img = CGImage(width: w, height: h, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: w * 4, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: info, provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent),
                  let png = UIImage(cgImage: img).pngData() else { return }
            try? png.write(to: url, options: .atomic); NSLog("CELLS DRIVE screenshot %@ %lldx%lld", name, Int64(w), Int64(h))
            // one of them also with the instruments over it, as the player sees the screen
            if name == "drive-shot-3.png" { let picture = UIImage(cgImage: img); Task { @MainActor [weak self] in self?.keepHUDShot(over: picture) } }
        } }
    }

    /// Free play: from the route's start (or the newest save, on this phone or in Telegram), walking anywhere the level's
    /// tiles have arrived. The judged ride is not run.
    private func startFree() {
        guard let poses = poses, let first = poses.path.first else { return }
        stats = nil; following = false; freePlay = true; freeStart = CACurrentMediaTime(); camera = poses.camera(first); camera.pitchUp = 0
        freeLoading = true; freeSessionClosed = false
        owMark = (shownTotal, lateTotal, gpuTotal, gpuFrames, RunStats.cpuSeconds(), CACurrentMediaTime(), 0, 0, 0); owLastSecond = CACurrentMediaTime()
        renderer?.surface?.loadAll(around: camera.eye, timeout: 15)
        let game = Game.owGameName(LaunchArgs.all)
        SaveStore.newest(game) { [weak self] result in
            guard let self = self else { return }
            guard !self.freeSessionClosed, !self.failed else { self.freeLoading = false; return }
            switch result {
            case .failure(let error): self.freeLoading = false; self.fail("Save restore: \(error)")
            case .success(nil): self.freeLoading = false; self.freeStart = CACurrentMediaTime(); self.openWorld?.resetClock()
            case .success(.some(let s)):
                let finish: (Result<Void, PackError>) -> Void = { [self] restored in
                    self.freeLoading = false
                    guard !self.freeSessionClosed, !self.failed else { return }
                    if case .failure(let error) = restored { self.fail("World restore: \(error)"); return }
                    self.camera.eye = SIMD3(s.eye[0], s.eye[1], s.eye[2]); self.camera.yaw = s.yaw; self.camera.pitchUp = s.pitch
                    self.freeStart = CACurrentMediaTime() - s.playSeconds * 3; self.freeVz = s.verticalVelocity ?? 0; self.freeOnGround = s.onGround ?? false
                    self.freeSafe = s.safeEye.map { SIMD3($0[0], $0[1], $0[2]) }; self.clearInput()
                    self.worldMarks = (s.marks ?? []).map { (place: SIMD4($0[0], $0[1], $0[2], $0[3]), strength: $0[4]) }
                    self.renderer?.surface?.loadAll(around: self.camera.eye, timeout: 15); self.openWorld?.resetClock()
                    NSLog("CELLS FREE save restored game=%@ state=%@ playSeconds=%.0f", game, s.worldState == nil ? "legacy camera only" : "shared-world checkpoint", s.playSeconds)
                }
                if let data = s.worldState {
                    guard let ow = self.openWorld else { finish(.failure(PackError(description: "save requires missing world runtime"))); return }
                    ow.restoreCheckpoint(data, completion: finish)
                } else { finish(.success(())) }
            }
        }
        NSLog("CELLS FREE start game=%@ surface=%@ tiles=%lld controller=%@", game, (renderer?.surface != nil ? "yes" : "no") as NSString, Int64(renderer?.surface?.loadedTileCount ?? 0), (GamePad.poll() != nil ? "yes" : "no") as NSString)
    }

    private func saveFree(toTelegram: Bool, completion: @escaping (Bool) -> Void = { _ in }) {
        guard freePlay, !inspectingSurface, !freeLoading, !failed else { completion(false); return }
        freeSaveCallbacks.append(completion); freeSaveTelegram = freeSaveTelegram || toTelegram
        guard !freeSaving else { return } // Exit joins an autosave already at its frozen state boundary
        freeSaving = true; let began = CACurrentMediaTime()
        var s = SaveGame(game: Game.owGameName(LaunchArgs.all), eye: [camera.eye.x, camera.eye.y, camera.eye.z], yaw: camera.yaw, pitch: camera.pitchUp,
                         playSeconds: (CACurrentMediaTime() - freeStart) / 3, savedAt: Date().timeIntervalSince1970,
                         marks: worldMarks.map { [$0.place.x, $0.place.y, $0.place.z, $0.place.w, $0.strength] },
                         verticalVelocity: freeVz, onGround: freeOnGround, safeEye: freeSafe.map { [$0.x, $0.y, $0.z] })
        let finish: (Result<Data?, PackError>) -> Void = { [self] result in
            var saved = false
            do {
                guard !failed else { throw PackError(description: "save cancelled: game/account session closed") }
                if let data = try result.get() { s.revision = 1; s.worldState = data; s.worldSHA256 = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined() }
                try SaveStore.write(s, toTelegram: freeSaveTelegram && TelegramLink.shared.step == .ready)
                saved = true
                NSLog("CELLS FREE save local confirmed game=%@ worldBytes=%lld", s.game, Int64(s.worldState?.count ?? 0))
            } catch { hud = "Save failed: \(error)"; NSLog("CELLS FREE save failed %@", "\(error)") }
            freeStart += CACurrentMediaTime() - began; freeSaving = false; freeSaveTelegram = false
            let callbacks = freeSaveCallbacks; freeSaveCallbacks = []; callbacks.forEach { $0(saved) }
        }
        if let ow = openWorld { ow.checkpoint { finish($0.map { Optional($0) }) } }
        else { finish(.success(nil)) }
    }

    /// Walking in a surface-light level: the level's own triangles stop the player (knee, waist and chest height), floors carry
    /// them (steps up to 0.45 m), gravity and jumps; nothing moves until the tiles around the player have arrived.
    private func freeWalk(_ dt: Float) {
        guard let s = renderer?.surface else { walk(dt); return }
        let eyeH: Float = 64; var feet = camera.eye - SIMD3(0, 0, eyeH)
        guard s.ready(at: feet) else { freeVz = 0; return }
        let f = SIMD3<Float>(cos(camera.yaw), sin(camera.yaw), 0), r = SIMD3<Float>(sin(camera.yaw), -cos(camera.yaw), 0)
        let stick = simd_length(move) > 1 ? simd_normalize(move) : move
        let speed: Float = (freeSprint ? 7.0 : 4.2) * 39.37 * dt; let want = (f * stick.y + r * stick.x) * speed
        func clear(_ from: SIMD3<Float>, _ delta: SIMD3<Float>) -> Bool {
            let l = simd_length(delta); if l < 0.001 { return true }; let d = delta / l
            for h: Float in [22, 40, 58] where s.cast(from + SIMD3(0, 0, h), d, maxT: l + 14) != nil { return false }
            return true
        }
        for c in [want, SIMD3(want.x, 0, 0), SIMD3(0, want.y, 0)] where simd_length(c) > 0.001 && clear(feet, c) {
            let next = feet + c
            if s.cast(next + SIMD3(0, 0, 18), SIMD3(0, 0, -1), maxT: 4000) == nil { continue }      // nothing below: the level's edge
            feet.x = next.x; feet.y = next.y; break
        }
        let probe = feet + SIMD3(0, 0, 18); let floor = s.cast(probe, SIMD3(0, 0, -1), maxT: 4000).map { probe.z - $0 }
        if freeJump, freeOnGround { freeVz = 170; freeOnGround = false }; freeJump = false
        freeVz = max(freeVz - 386 * dt, -2000); feet.z += freeVz * dt
        if let fz = floor, feet.z <= fz { feet.z = fz; freeVz = 0; freeOnGround = true; freeSafe = feet } else { freeOnGround = false }
        if floor == nil, freeVz < -1500, let safe = freeSafe { feet = safe; freeVz = 0 }           // fell out of the level: back to the last floor
        camera.eye = feet + SIMD3(0, 0, eyeH)
    }

    private func nextStep() {
        mark("step-end")
        if let s = stats, view != nil { var r = s.summary(drawable: lastSize); r["things"] = benchThings; r["thingsDrawn"] = benchThings > 0 ? thingRenderer?.lastDrawn ?? 0 : 0; r["thingTriangles"] = benchThings > 0 ? thingRenderer?.lastTriangles ?? 0 : 0; r["pathPosesPerSecond"] = pathRate; mark("summary-made"); runs.append(r); info["batteryEnd"] = UIDevice.current.batteryLevel; save(); mark("run-saved"); reportRun(r) }
        guard !steps.isEmpty, let v = view else { stats = nil; following = false; benchThings = 0; pathRate = 20; done.append(queue.removeFirst()); beginPack(); return }
        let step = steps.removeFirst(); v.contentScaleFactor = UIScreen.main.nativeScale * CGFloat(step.scale); renderer?.cellCount = step.cells; benchThings = step.things; pathRate = step.pathRate
        stats = RunStats(name: step.name, scale: step.scale, cells: step.cells); following = true; pathStart = CACurrentMediaTime(); stepEnd = pathStart + step.seconds
        mark("step-running \(step.name)")
    }

    private func finish() {
        if benchmarking, !benchPrepared, !LaunchArgs.all.contains("-skip-prepare"), let data = dataFolder {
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
        let goesOn = openWorld != nil && renderer?.surface != nil && !freePlay          // free play follows the ride: sound stays on
        if !goesOn { sound?.stop() }
        benchmarking = false; finished = true; stats = nil; following = false; benchThings = 0; pathRate = 20; frameThings = []; view?.contentScaleFactor = UIScreen.main.nativeScale; renderer?.cellCount = 6
        let summary: [String: Any] = ["finished": true, "packs": done, "errors": (try? String(contentsOf: documents.appendingPathComponent("error.txt"))) ?? ""]
        if let d = try? JSONSerialization.data(withJSONObject: summary, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("finished.json")) }
        hud = "benchmark finished"; NSLog("CELLS FINISHED packs=%@ errors=%@", done.joined(separator: ","), ((summary["errors"] as? String) ?? "").replacingOccurrences(of: "\n", with: " | "))
        // a surface-light open world goes on as free play after its judged ride: walk anywhere from where the ride ended
        if goesOn {
            freePlay = true; freeStart = CACurrentMediaTime(); camera.pitchUp = 0; owLastSecond = CACurrentMediaTime()
            owMark = (shownTotal, lateTotal, gpuTotal, gpuFrames, RunStats.cpuSeconds(), CACurrentMediaTime(), 0, 0, 0)
            hud = "free play: left thumb or stick moves, right thumb or stick looks"; NSLog("CELLS FREE start after the ride game=%@", Game.owGameName(LaunchArgs.all))
        }
    }

    /// The numbers that decide the plan's targets, on one line (NSLog reaches the Xcode console and the run's log).
    private func reportRun(_ r: [String: Any]) {
        func d(_ k: String) -> Double { (r[k] as? Double) ?? Double((r[k] as? Int) ?? 0) }
        var line = String(format: "CELLS RUN pack=%@ step=%@ fps=%.1f late=%.2f%% worstMs=%.1f gpuMs=%.3f p95=%.3f max=%.2f gpuBusy=%.1f%% cpu=%.1f%% cells=%.1f heat=%lld>%lld",
                          packName, (r["name"] as? String) ?? "", d("framesPerSecond"), d("lateShare") * 100, d("worstIntervalMs"), d("gpuMsMean"), d("gpuMsP95"), d("gpuMsMax"),
                          d("gpuBusyShare") * 100, d("cpuShareOfAllCores") * 100, d("meanCellsUsed"), (r["thermalStart"] as? Int) ?? -1, (r["thermalEnd"] as? Int) ?? -1)
        if let g = pack?.regions { line += String(format: " regionsHere=%lld MB=%.1f fetched=%lld fetchedMB=%.1f evicted=%lld notYetHere=%lld rejected=%lld", g.regionsHere, Double(g.bytesHere) / 1_048_576, g.fetched, Double(g.fetchedBytes) / 1_048_576, g.evicted, g.notYetHere, g.rejected) }
        if LaunchArgs.all.contains("-telegram") {
            let t = TelegramLink.shared
            line += String(format: " telegram downloads=%lld MB=%.1f secondsWaiting=%.1f speedLimitNotices=%lld standInFrames=%lld", Int64(t.downloads), Double(t.downloadBytes) / 1_048_576, t.downloadSeconds,
                           Int64(t.speedLimitNotices), Int64(renderer?.standInFrames ?? 0))
        }
        if let ow = openWorld {
            let s = ow.stats()
            line += String(format: " openworld spawns=%lld swings=%lld meleeHits=%lld clashes=%lld bolts=%lld igni=%lld aard=%lld kills=%lld playerHits=%lld rulesMs=%.3f rulesMaxMs=%.2f memMB=%.0f sounds=%lld bossHealth=%.0f bossAttacks=%d brutal=%@",
                           s.spawns, s.swings, s.meleeHits, s.clashes, s.bolts, s.igni, s.aard, s.kills, s.playerHits, s.meanStepMs, s.maxStepMs, appMemoryMB(), Int64(sound?.played ?? 0),
                           Double(s.bossHealth), s.bossAttacks, ow.brutal ? "yes" : "no")
            if let d = try? JSONSerialization.data(withJSONObject: owSeconds, options: []) { try? d.write(to: documents.appendingPathComponent("ow-seconds.json")) }
        }
        if let pg = proving {
            let s = pg.stats()
            line += String(format: " testgame people=%d alive=%d animals=%d cars=%d props=%d shots=%lld hits=%lld kills=%lld carHits=%lld rulesMs=%.3f rulesMaxMs=%.2f actorsDrawn=%lld actorTriangles=%lld",
                           s.humans, s.alive, s.animals, s.cars, s.props, s.shots, s.hits, s.kills, s.carHits, s.meanStepMs, s.maxStepMs,
                           (actors?.lastDrawn ?? 0) + (skins?.lastDrawn ?? 0), (actors?.lastTriangles ?? 0) + (skins?.lastTriangles ?? 0))
            line += skins != nil ? " drawnAs=skins" : " drawnAs=live-meshes"
        }
        NSLog("%@", line)
    }

    private func save() {
        var r = info; r["runs"] = runs
        if let d = try? JSONSerialization.data(withJSONObject: r, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("results-\(packName).json")) }
    }

    private func machine() -> String {
        var size = 0; sysctlbyname("hw.machine", nil, &size, nil, 0); var m = [CChar](repeating: 0, count: size); sysctlbyname("hw.machine", &m, &size, nil, 0); return String(cString: m)
    }

    func look(dx: Float, dy: Float) {
        if let d = drive { let k: Float = SL.hud ? SLSettings.shared.cameraScale : 1; d.freeLook(dx: dx * k, dy: dy * k); return }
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
        guard !paused, !failed else { return }
        let now = CACurrentMediaTime(); let raw: Double = min(now - lastTime, 0.05); lastTime = now; frame += 1
        // The world moves in whole steps of the screen (1/120 s), as many as this frame stays on it. The time between two calls wavers by
        // some milliseconds although the pictures come out evenly: moved by that time, everything shook a little (seen 23 December).
        tickDebt = max(-0.02, min(0.03, tickDebt + raw)); var ticks: Double = max(1, (tickDebt * 120).rounded()); tickDebt -= ticks / 120
        if linkPicture != nil {                   // (-metal-link: the screen says itself when this picture will stand on it)
            if linkLast > 0 { ticks = max(1, min(6, ((linkTime - linkLast) * 120).rounded())) }; linkLast = linkTime; tickDebt = 0
        }
        let dt = Float(ticks / 120)
        if frame == 1 { Watchdog.shared.start() }
        Watchdog.shared.beat(inDraw: true); defer { Watchdog.shared.beat(inDraw: false) }
        // Keep the displayed frame while state is transferred. Movement,
        // simulation steps and autosave wait for the restore/save boundary.
        if freeLoading || freeSaving { return }
        if lastDrawCall > 0 { let gapMs: Double = (now - lastDrawCall) * 1000; mainTimes.gap = max(mainTimes.gap, gapMs); frameCost.worstGap = max(frameCost.worstGap, gapMs); if drive != nil { SLHitch.shared.start(gap: gapMs, metres: drive?.filmMetres ?? -1) } }; lastDrawCall = now
        if stats != nil, now >= stepEnd { nextStep() }
        guard let renderer = renderer else { return }
        if let surface = renderer.surface, surface.assetLoadErrors > 0 {
            failed = true; clearInput(); view.isPaused = true; sound?.stop()
            fail("Prepared scene: a surface tile or texture could not be loaded. Reopen after restoring the package assets."); return
        }
        if !benchmarking, abs(view.contentScaleFactor - UIScreen.main.nativeScale * playScale) > 0.01 { view.contentScaleFactor = UIScreen.main.nativeScale * playScale }
        // (28 December, 12:50: with the screen calling for the frames the view no longer sizes its pictures after its scale: -screen-scale did nothing. So by hand, the next picture has it)
        if !benchmarking, playScale < 0.999, let layer = view.layer as? CAMetalLayer {
            let want = CGSize(width: (view.bounds.width * UIScreen.main.nativeScale * playScale / 2).rounded() * 2, height: (view.bounds.height * UIScreen.main.nativeScale * playScale / 2).rounded() * 2)
            if want.width > 64, abs(layer.drawableSize.width - want.width) > 1 || abs(layer.drawableSize.height - want.height) > 1 { view.autoResizeDrawable = false; view.drawableSize = want; layer.drawableSize = want; sizeAsked += 1 }
            // (the layer has the size and its pictures still have not: the link is made anew, three times at most)
            if let t = linkPicture?.texture, want.width > 64, abs(CGFloat(t.width) - want.width) > 2 { sizeWrong += 1; if sizeWrong % 60 == 0, sizeWrong <= 180, let v = view as? TouchView { DispatchQueue.main.async { v.relink() } } }
        }
        if let pad = GamePad.poll() {                         // a game controller: left stick moves, right stick looks
            if simd_length(pad.move) > 0 { move = pad.move; padMoving = true } else if padMoving { move = .zero; padMoving = false }
            if simd_length(pad.look) > 0 { look(dx: pad.look.x * 900 * dt, dy: -pad.look.y * 600 * dt) }
            freeSprint = pad.sprint; if pad.jump { freeJump = true }
        }
        if let d = drive {
            d.steerIn = -move.x + SLSteer.shared.step(dt); frameThings = []; d.probing = renderer.surface
            if driveWaitingSince == 0 || d.needsGround { driveWaitingSince = now; d.needsGround = false; d.waiting = true }
            if d.waiting || driveWaitingSince == now {        // until the level round the car is on the GPU (or 90 s), the car waits
                let ok = frame % 10 == 0 ? (renderer.surface?.ready(around: d.groundPoint, radius: 100 * 39.37) ?? true) : false
                let seen: Bool = !Playback.rules || Playback.drawing || now - driveWaitingSince > 8          // (and until the first pictures are there)
                d.waiting = !(ok && seen || now - driveWaitingSince > 90)

            }
            SLFilm.shared.step(dt: dt, drive: d, documents: documents)
            d.advance(dt: dt, surface: renderer.surface, camera: &camera, pad: GCController.current?.extendedGamepad ?? GCController.controllers().first?.extendedGamepad)
            Alive.shared?.step(dt: dt, drive: d, surface: renderer.surface)
            SLLife.shared?.step(dt: dt, index: d.routeIndex, speed: abs(d.car.u))
            if SL.hud { SLFlow.shared.step(dt: dt, drive: d, fps: shownFps, battery: frame % 60 == 0 ? UIDevice.current.batteryLevel : -2) }      // laps, countdown, instruments (Saltline.swift)
        } else if following { followPath(now) } else if gameMode { stepGame(now) } else if freePlay { freeWalk(dt) } else { frameThings = []; walk(dt) }
        if freePlay, now - lastLocalSave > 15 { lastLocalSave = now; let tg = now - lastTelegramSave > 300; if tg { lastTelegramSave = now }; saveFree(toTelegram: tg) }
        if let tr = thingRenderer, !frameThings.isEmpty {
            tr.tintMul = renderer.tintMul; tr.tintAdd = renderer.tintAdd; let list = frameThings, clock = rulesTime
            renderer.overlay = { enc, vp, format in tr.encode(enc, vp: vp, things: list, time: clock, format: format) }
        } else { renderer.overlay = nil }
        if let d = drive, let sf = renderer.surface {
            let model = d.model, chassis = d.chassis, steer = d.car.steer, spins = d.car.wheelAngle, blur = d.wheelBlur, eye = camera.eye, ground = d.groundPoint, yaw = d.car.yaw, dr = d.renderer
            let past = Alive.shared?.sunPast(SIMD2(d.car.pos.x, d.car.pos.y)) ?? 1          // a cloud's shadow falls on the car as on the road
            let reach = (sf.light(at: ground + SIMD3(0, 0, 40))?.x ?? 1) * past
            // the sun on the car's nose and on its tail: the shade of the palms passes along the body as it drives through
            let along = SIMD3<Float>(cos(yaw), sin(yaw), 0) * (1.9 * inchesPerMetre)
            let noseLit = sf.light(at: ground + along + SIMD3(0, 0, 40))?.x, tailLit = sf.light(at: ground - along + SIMD3(0, 0, 40))?.x
            let sunNose = noseLit.map { $0 * past } ?? reach, sunTail = tailLit.map { $0 * past } ?? reach
            let was = dr.shadeEnds ?? SIMD2<Float>(sunNose, sunTail); dr.shadeEnds = was + (SIMD2<Float>(sunNose, sunTail) - was) * 0.14
            let sunT = sf.sunTravels, sunI = sf.sunIrradiance, skyR = sf.skyRadiance, ex = sf.exposure
            let cloudCar: Bool = d.probe != 6 && Playback.carDrawn
            let showCar = d.probe != 6 && !Playback.carDrawn, showSky = !Playback.drawing, showLife = true, birds = SLLife.on ? [] : d.birds.instances, spd = abs(d.car.u), wetRoad = sf.wetness, marks = d.marks
            // the other cars near enough to be seen (within 330 m)
            var nearCars: [(simd_float4x4, Float, SIMD3<Float>, SIMD3<Float>, Float, Float)] = []
            for o in d.traffic.cars where o.on && o.pos.z != 0 {
                let away = simd_length(SIMD2<Float>(o.pos.x - d.car.pos.x, o.pos.y - d.car.pos.y)); if away > 330 { continue }
                let at = o.pos * inchesPerMetre; let lit: Float = sf.light(at: at + SIMD3<Float>(0, 0, 40))?.x ?? 1
                nearCars.append((DriveTraffic.model(o), o.spin, o.paint, at, o.yaw, lit))
            }
            let others = nearCars; let alive = Alive.shared, routeAt = d.routeIndex
            // how much the camera looks toward the sun (the spray glows with the sun behind it)
            let camF = camera.forward; let sunAhead: Float = pow(max(0, -(camF.x * sunT.x + camF.y * sunT.y + camF.z * sunT.z)), 3)
            // birds, butterflies and leaves: in the pictures' own depth where the frame is one pass (Playback.amid), else over everything as before
            let life = SLLife.shared, colourNow = view.colorPixelFormat; Playback.amidDone = false
            Playback.amid = { [weak self] enc, vp in
                if Playback.bare { return }; let seen = SIMD2<Float>(Float(self?.lastSize.0 ?? 2868), Float(self?.lastSize.1 ?? 1320))
                life?.encode(enc, vp: vp, eye: eye, sunTravels: sunT, size: seen, focal: 1 / max(dr.pixelAngle, 1e-6), scenery: true, format: colourNow)
                alive?.encode(enc, vp: vp, eye: eye, index: routeAt, sunTravels: sunT, sunIrradiance: sunI, sky: skyR, exposure: ex, stored: true, format: colourNow, part: 1)
            }
            renderer.overlay = { [weak self] enc, vp, format in
                if Playback.bare { return }
                if !Playback.amidDone { life?.encode(enc, vp: vp, eye: eye, sunTravels: sunT, size: SIMD2<Float>(Float(self?.lastSize.0 ?? 2868), Float(self?.lastSize.1 ?? 1320)), focal: 1 / max(dr.pixelAngle, 1e-6), scenery: false, format: format) }
                if showSky { dr.encodeSky(enc, vp: vp, eye: eye, format: format) }
                if !Playback.drawing { dr.encodeWires(enc, vp: vp, eye: eye, format: format) }      // (a stored view has the wires in it)
                if cloudCar { dr.encodeStand(enc, vp: vp, model: chassis, format: format) }
                if showLife { dr.encodeBirds(enc, vp: vp, eye: eye, birds: birds, sunTravels: sunT, sunIrradiance: sunI, sky: skyR, exposure: ex, format: format) }
                if d.probe != 6, !Playback.drawing || TyreTraces.old { dr.encodeMarks(enc, vp: vp, eye: eye, marks: marks, format: format) }
                if showLife { alive?.encode(enc, vp: vp, eye: eye, index: routeAt, sunTravels: sunT, sunIrradiance: sunI, sky: skyR, exposure: ex, stored: Playback.drawing, format: format, part: Playback.amidDone ? 2 : 0) }
                for o in others {                                        // the other cars on the road
                    dr.encodeOther(enc, vp: vp, model: o.0, spin: o.1, paint: o.2, eye: eye, ground: o.3, yaw: o.4, sunTravels: sunT, sunIrradiance: sunI, sunReach: o.5, sky: skyR, exposure: ex, wetRoad: wetRoad, format: format)
                }
                if showCar { dr.encodeCar(enc, vp: vp, model: model, chassis: chassis, steer: steer, spins: spins, blur: blur, eye: eye, ground: ground, yaw: yaw, sunTravels: sunT, sunIrradiance: sunI, sunReach: reach, sky: skyR, exposure: ex, fog: SIMD4(0, 0, 0, 0), format: format)
                }
                if showCar || cloudCar {
                    if showLife { let hung: simd_float4x4 = Playback.bodyNow ?? model; dr.encodeGlows(enc, vp: vp, model: hung, eye: eye, groundZ: ground.z, wetRoad: wetRoad, format: format); dr.encodeFlame(enc, vp: vp, model: hung, eye: eye, format: format) }
                    dr.encodeSpray(enc, vp: vp, model: chassis, speed: spd, wetness: cloudCar ? 0 : (dr.skyMap.z > 2.5 ? wetRoad * 0.08 : wetRoad),       /* a drying road throws almost no spray */ sunIrradiance: sunI * reach, sky: skyR, exposure: ex, towardSun: sunAhead, format: format) }
            }
            if frame % 12 == 0 {                                         // the instruments: one value, ten times a second
                let kmh = d.car.speedKmh.isFinite ? Int(d.car.speedKmh.rounded()) : 0
                let g = d.car.gear; let gs: String = g < 0 ? "R" : (g == 0 ? "N" : String(g))
                var st = DriveHUDState()
                st.speed = kmh; st.gear = gs; st.rev = (Double(min(1, max(0, d.car.rpm / 8200))) * 50).rounded() / 50
                st.time = d.waiting ? "loading the road…" : (d.auto ? "SELF-DRIVING TEST" : d.timerText)
                let (done, left) = d.sprintProgress; st.progress = (Double(done) * 100).rounded() / 100; st.remaining = Int((left / 10).rounded()) * 10
                st.fps = Int(shownFps.rounded()); st.cam = DriveMode.cameraNames[d.camMode]
                let m = driveHUD.mapFrame
                if m.z > 0 { st.x = Double((d.car.pos.x - m.x) / m.z + m.w); st.y = Double(1 - ((d.car.pos.y - m.y) / m.z + driveHUD.mapOffsetY)); st.x = (st.x * 200).rounded() / 200; st.y = (st.y * 200).rounded() / 200 }
                st.place = String(format: "SALTLINE COAST  ·  km %.1f", driveHUD.kmAtStart + Double(d.routeIndex) / 1000)
                if st != driveHUD.s { driveHUD.s = st }
            }
        }
        if let pg = proving, let ar = actors {
            pg.advance(now: now, eye: camera.eye, yawDegrees: camera.yaw * 180 / .pi, pitchDegrees: -camera.pitchUp * 180 / .pi, firing: now.truncatingRemainder(dividingBy: 4) < 0.6)
            let before = renderer.overlay, list = pg.draws, eye = camera.eye, forward = camera.forward
            if let sk = skins {
                let effects = list.filter { $0.kind == Int32(PG_TRACER) || $0.kind == Int32(PG_IMPACT) }
                renderer.overlay = { enc, vp, format in
                    before?(enc, vp, format)
                    sk.encode(enc, vp: vp, eye: eye, forward: forward, draws: list, format: format, light: pg.light)
                    ar.encode(enc, vp: vp, eye: eye, forward: forward, draws: effects, format: format, light: pg.light)
                }
            } else {
                renderer.overlay = { enc, vp, format in before?(enc, vp, format); ar.encode(enc, vp: vp, eye: eye, forward: forward, draws: list, format: format, light: pg.light) }
            }
        }
        if let ow = openWorld {
            if let error = ow.inputError { clearInput(); failed = true; view.isPaused = true; sound?.stop(); fail("world input rejected: \(error)"); return }
            let tAll = freePlay ? (now - freeStart) / 3 : manualWorldControls ? max(0, now - owPlayStart) : following ? now - pathStart : 0
            let cycle = freePlay ? 303.0 : owRouteSeconds          // free play: the whole day, night and storm (Atmosphere.at runs 0-303 s)
            let t = cycle > 0 ? tAll.truncatingRemainder(dividingBy: cycle) : tAll
            let atmo = Atmosphere.at(t); let eye = camera.eye
            if let l = owLastEye, dt > 0 { owSpeed = owSpeed * 0.9 + simd_length(SIMD2(eye.x - l.x, eye.y - l.y)) / dt * 0.1 }; owLastEye = eye
            let mode: Int32 = (manualWorldControls || freePlay) ? 1 : owMode(Int(max(0, t) * 20))
            let a0 = CACurrentMediaTime()
            let input = playerControlledWorld ? OWInput(actions: owHeldActions | owPressedActions, pitchUpDeg: camera.pitchUp * 180 / .pi) : nil
            if ow.advance(now: now, eye: eye, yawDegrees: camera.yaw * 180 / .pi, dayHours: atmo.hours, mode: mode, input: input) { owPressedActions = 0 }
            mainTimes.advance = max(mainTimes.advance, Game.ms(a0))
            var cu = atmo.cellUniform; cu.3 = SIMD4(eye, Float(t)); renderer.atmo = cu; view.clearColor = atmo.clearColour
            var light = atmo.actorLight; light.eye = SIMD4(eye, 0); skins?.atmosphere = light; actors?.atmosphere = light
            let list = ow.draws; var far: [PGDraw] = []; var near: [PGDraw] = []
            for d in list where d.kind == Int32(PG_HUMAN) || d.kind == Int32(PG_ANIMAL) || d.kind == Int32(PG_CAR) || d.kind == Int32(PG_PROP) {
                if d.kind == Int32(PG_HUMAN), d.variant != 6, simd_length(SIMD3(d.x, d.y, d.z) - eye) < 240 { near.append(d) } else { far.append(d) }      // close-ups: full mesh
            }
            let p0 = CACurrentMediaTime()
            particles?.update(dt: dt, now: now, time: Float(t), eye: eye, atmo: atmo, draws: list, fires: ow.fires, chimneys: ow.chimneys)
            let s0 = CACurrentMediaTime(); mainTimes.particles = max(mainTimes.particles, (s0 - p0) * 1000)
            sound?.update(now: now, eye: eye, forward: camera.forward, atmo: atmo, speed: owSpeed, mode: mode, events: ow.newEvents, draws: list, fires: ow.fires)
            mainTimes.sound = max(mainTimes.sound, Game.ms(s0))
            let right = camera.right, fwd = camera.forward, up = simd_cross(camera.right, camera.forward), sk = skins, ar = actors, pr = particles, tt = Float(t), sh = shadows
            // light for the live characters: the level's light probes where it has them (surface light), else the rules' rays
            let surf = renderer.surface; let lightAt: (SIMD3<Float>) -> SIMD2<Float> = { p in surf?.light(at: p) ?? ow.light(p) }
            if let sf = surf {                                  // fire leaves the ground scorched where it burned (surface-light levels: ground found by the level's triangles)
                for e in ow.newEvents where e.type == Int32(OW_IGNI) || e.type == Int32(OW_BURN) {
                    let top = SIMD3<Float>(e.x, e.y, e.z + 40)
                    if let t = sf.cast(top, SIMD3(0, 0, -1), maxT: 400) { worldMarks.append((place: SIMD4(e.x, e.y, top.z - t, e.type == Int32(OW_IGNI) ? 60 : 34), strength: 0.5)) }
                }
                if worldMarks.count > 256 { worldMarks.removeFirst(worldMarks.count - 256) }
            }
            let marks = worldMarks
            let sunTravels = -ow.toSun, sunStrength = (atmo.sunMul.x + atmo.sunMul.y + atmo.sunMul.z) / 3
            renderer.overlay = { enc, vp, format in
                sh?.encodeMarks(enc, vp: vp, eye: eye, marks: marks, format: format)
                sh?.encode(enc, vp: vp, eye: eye, sunTravels: sunTravels, sunStrength: sunStrength, draws: list, light: lightAt, format: format)
                sk?.encode(enc, vp: vp, eye: eye, forward: fwd, draws: far, format: format, light: lightAt)
                if !near.isEmpty { ar?.encode(enc, vp: vp, eye: eye, forward: fwd, draws: near, format: format, light: lightAt) }
                pr?.encode(enc, vp: vp, eye: eye, right: right, up: up, time: tt, atmo: atmo, format: format)
            }
            owFrames += 1; if renderer.surface == nil, renderer.lastCellsUsed < 4 { owThin += 1 }
            if following || manualWorldControls || freePlay, now - owLastSecond >= 1 { owSecond(now: now, t: t, elapsed: tAll) }
        }
        let f0 = CACurrentMediaTime(); let updateMs: Double = (f0 - now) * 1000        // the car, the camera, the instruments
        if frame % 6 == 0 { renderer.prefetch(around: camera.eye) }
        let d0 = CACurrentMediaTime(); let prefetchMs: Double = (d0 - f0) * 1000; mainTimes.prefetch = max(mainTimes.prefetch, prefetchMs)
        // SALTLINE: every pixel drawn at the screen's own resolution (no MetalFX upscaling: measured 6.2 ms a frame on the phone);
        // -metalfx for the upscaled frame
        // -playback: is this frame drawn from the cloud's stored views? (then no level is drawn, in the frame or in the car's cube, and
        // the frame goes straight into the screen's own picture: nothing in between, no copy)
        if drive != nil, Playback.rules, let pb = Playback.shared {      // the screen's own pictures are closed to all but the GPU, so that it may pack them as it likes; open for the frame of a screenshot
            let open: Bool = (drive?.wantShot ?? false) || pb.openScreen || SLFilm.on || SLDissolve.shared.open || SLPhoto.shared.want || LaunchArgs.all.contains("-screen-open"); if view.framebufferOnly == open { view.framebufferOnly = !open }
            if driveHUD.hidden != pb.hideHUD { driveHUD.hidden = pb.hideHUD }; if SLFlow.shared.hidden != pb.hideHUD { SLFlow.shared.hidden = pb.hideHUD }
        }
        if let pb = Playback.shared { pb.choose(eye: camera.eye, forward: camera.forward, fov: drive?.fov ?? 60, driving: drive != nil && (drive?.camMode ?? 9) < 3 && RenderSamples.count == 1) }
        let directFrame = !LaunchArgs.all.contains("-metalfx") && LaunchArgs.all.contains("-drive")
        let wantFX = renderer.surface != nil && (!LaunchArgs.all.contains("-no-metalfx") || directFrame)
        if wantFX, upscaler == nil {
            var scale: Float = 0.7; if let i = LaunchArgs.all.lastIndex(of: "-render-scale"), i + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[i + 1]) { scale = v }
            upscaler = Upscaler(device: device, scale: scale, direct: directFrame)
        }
        // SALTLINE (drive): the scene goes in one command buffer, committed before the drawable is asked for; the last pass into the
        // drawable goes in a second one. The GPU then never stands waiting for the screen inside the frame's own work.
        let splitFrame = drive != nil && wantFX && LaunchArgs.all.contains("-split")      // measured slower (6.75 ms against 5.52): off unless asked
        guard let cb = Playback.shared?.sliceBuffer() ?? renderer.queue.makeCommandBuffer() else { return }          // (a strip of the scenery to come may lie in it already)
        let w0 = CACurrentMediaTime()
        var drawableNow: CAMetalDrawable? = linkPicture ?? (splitFrame ? nil : view.currentDrawable)
        let screenWaitMs: Double = (CACurrentMediaTime() - w0) * 1000     // asking for the screen's next picture: long when the GPU or the screen is behind
        if !splitFrame, drawableNow == nil { return }
        let dsz = view.drawableSize; let dw = drawableNow?.texture.width ?? Int(dsz.width), dh = drawableNow?.texture.height ?? Int(dsz.height)
        let fxPass = wantFX && GPUProbe.mode != 3 && !Playback.straight && !(drive != nil && Playback.rules) ? upscaler?.scenePass(width: dw, height: dh, format: view.colorPixelFormat, clear: view.clearColor) : nil
        if fxPass == nil, drawableNow == nil { drawableNow = view.currentDrawable; if drawableNow == nil { return } }
        // SALTLINE: the car's surroundings for its reflections, one face of a small cube each frame, before the frame's own pass
        let q0 = CACurrentMediaTime()
        if let d = drive, let sf = renderer.surface, RenderSamples.count == 1, !d.waiting, !LaunchArgs.all.contains("-no-mirror-cube"), !Playback.drawing, !SurfaceWorld.groundOnly {
            let c = SIMD3<Float>(d.car.pos.x, d.car.pos.y, d.car.z + 0.9) * inchesPerMetre
            sf.cubeCentre = c
            if sf.roadRays == nil, LaunchArgs.all.contains("-rt") { sf.roadRays = RoadRays(device: device) }      // ray-traced mirror rays on the wet road
            // one side every other frame once the cube is whole (the surroundings change slowly; a tenth of a second for all six)
            if !d.renderer.envReady || frame % 2 == 0 { d.renderer.encodeEnvironment(cb, surface: sf, centre: c, format: view.colorPixelFormat, atmo: renderer.atmo, tintMul: renderer.tintMul, tintAdd: renderer.tintAdd) }
            sf.surroundCube = LaunchArgs.all.contains("-no-road-cube") ? nil : d.renderer.surroundings      // the wet road mirrors the same picture
        } else if let sf = renderer.surface, drive != nil { sf.surroundCube = nil }
        let cubeMs: Double = (CACurrentMediaTime() - q0) * 1000
        guard let pass = fxPass ?? (linkPicture != nil ? linkPass(view, drawableNow) : view.currentRenderPassDescriptor) else { return }
        var whole = false                                                      // the frame is finished in the pictures' own pass
        if Playback.drawing, let pb = Playback.shared, let d = drive, let into = pass.colorAttachments[0].texture {      // the scenery and the car from the cloud's pictures, in a pass of their own
            let pw = Float(into.width), ph = Float(into.height); let ps: Float = (ph / 2) / tan(d.fov * 0.5 * Float.pi / 180)
            let pvp: simd_float4x4 = camera.matrix(width: pw, height: ph, xs: ps, ys: ps, xc: pw / 2 - 0.5, yc: ph / 2 - 0.5)
            let join: Bool = pb.joins && fxPass == nil && RenderSamples.count == 1; var over: ((MTLRenderCommandEncoder) -> Void)?
            if join { lastSize = (into.width, into.height); d.renderer.pixelAngle = 1 / ps; let more = renderer.overlay, colour = view.colorPixelFormat; over = { enc in more?(enc, pvp, colour) } }
            if pb.encode(cb, into: into, vp: pvp, carNow: (SIMD3<Float>(d.car.pos.x, d.car.pos.y, d.car.z), d.car.yaw, d.car.pitchB, d.car.rollB), over: over) { pass.colorAttachments[0].loadAction = .load; whole = join }
        }
        // -encode-threads N (SALTLINE): the level's draws said on N threads at once, each into a child of one parallel encoder
        let driveProbe: Int = drive?.probe ?? -1
        let manyEncoders: Bool = Game.encodeThreads > 1 && drive != nil && renderer.surface != nil && !GPUProbe.on && GPUProbe.copies == 1 && driveProbe != 8 && driveProbe != 9 && !Playback.drawing
        let parallel: MTLParallelRenderCommandEncoder? = manyEncoders ? cb.makeParallelRenderCommandEncoder(descriptor: pass) : nil
        let single: MTLRenderCommandEncoder? = parallel == nil && !whole ? cb.makeRenderCommandEncoder(descriptor: pass) : nil
        if parallel == nil && single == nil && !whole { return }
        if whole, let pb = Playback.shared { let fresh = pb.freshNow; cb.addCompletedHandler { c in pb.note(gpu: c.gpuEndTime - c.gpuStartTime, fresh: fresh) } }
        let e0 = CACurrentMediaTime(); mainTimes.drawable = max(mainTimes.drawable, (e0 - d0) * 1000)
        lastSize = fxPass != nil ? (upscaler?.inputSize ?? (dw, dh)) : (dw, dh)      // the true size of the frame being drawn
        let w = Float(lastSize.0), h = Float(lastSize.1); let s = (h / 2) / tan((drive?.fov ?? 60) * 0.5 * Float.pi / 180)     // 60 degrees top to bottom (SALTLINE: its own)
        drive?.renderer.pixelAngle = 1 / s
        let vpNow: simd_float4x4 = camera.matrix(width: w, height: h, xs: s, ys: s, xc: w / 2 - 0.5, yc: h / 2 - 0.5)
        if let par = parallel, let sf = renderer.surface {
            do { try sf.encodeParallel(par, threads: Game.encodeThreads, vp: vpNow, eye: camera.eye, format: view.colorPixelFormat, atmo: renderer.atmo, tintMul: renderer.tintMul, tintAdd: renderer.tintAdd) }
            catch { if frame % 600 == 1 { fail("drawing: \(error)") } }
            if let over = par.makeRenderCommandEncoder() { renderer.overlay?(over, vpNow, view.colorPixelFormat); over.endEncoding() }      // the sky, the car and the rest, over the level
            par.endEncoding()
        } else if let enc = single {
            if Playback.drawing, let pb = Playback.shared {                    // the scenery from the cloud's views; the sky's rest, the car and the rest over it
                renderer.overlay?(enc, vpNow, view.colorPixelFormat)
                let fresh = pb.freshNow; cb.addCompletedHandler { c in pb.note(gpu: c.gpuEndTime - c.gpuStartTime, fresh: fresh) }
            }
            else if drive != nil, Playback.rules { }                             // (a picture not there yet: a dark frame, never the level's own scenery)
            else if let d = drive, d.probe == 8 || d.probe == 9 { }            // self-driving test: the frame's fixed cost alone (clear, scale, present)
            else if gameMode, let level = host?.level, !level.isEmpty, level != packName { drawEnginePicture(enc, format: view.colorPixelFormat) }
            else {
                do { try renderer.encode(enc, vp: vpNow, eye: camera.eye, format: view.colorPixelFormat, wait: false) }
                catch { if frame % 600 == 1 { fail("drawing: \(error)") } }
            }
            enc.endEncoding()
        }
        let s1 = CACurrentMediaTime(); let sceneMs: Double = (s1 - e0) * 1000
        var outCB = cb
        if fxPass != nil {
            if let sf = renderer.surface, drive != nil {      // where the sun stands on the screen (the camera pass draws its shafts of light from there)
                let far = camera.eye + (-sf.sunTravels) * 4.0e6
                let cl = camera.matrix(width: w, height: h, xs: s, ys: s, xc: w / 2 - 0.5, yc: h / 2 - 0.5) * SIMD4<Float>(far.x, far.y, far.z, 1)
                upscaler?.sunUV = cl.w > 1 ? SIMD2<Float>(cl.x / cl.w * 0.5 + 0.5, 0.5 - cl.y / cl.w * 0.5) : SIMD2<Float>(-10, -10)
            }
            upscaler?.lens = drive?.lensLook ?? 0; upscaler?.dayLight = (drive?.renderer.skyMap.z ?? 0) > 2.5
            upscaler?.post = drive != nil && drive?.probe != 2 && drive?.probe != 9 && !LaunchArgs.all.contains("-no-post") && !Playback.drawing; upscaler?.motionBlur = 0.4 * min(1, max(0, (abs(drive?.car.u ?? 0) - 14) / 30))   // a hint of speed at the edges, not a smear
            if splitFrame {
                upscaler?.prepare(cb)
                cb.addCompletedHandler { [weak self] c in let t = c.gpuEndTime - c.gpuStartTime; if t > 0, t < 0.1, let g = self { g.liveLock.lock(); g.pendingSceneGpu += t; g.liveLock.unlock() } }
                cb.commit()
                guard let d2 = view.currentDrawable, let cb2 = renderer.queue.makeCommandBuffer() else { return }
                drawableNow = d2; outCB = cb2
                upscaler?.present(cb2, into: d2.texture)
            } else if let d = drawableNow { upscaler?.finish(cb, into: d.texture) }
        }
        guard let drawable = drawableNow else { return }
        if drive != nil { SLDissolve.shared.finish(outCB, drawable.texture, dt: dt); SLPhoto.shared.take(outCB, drawable.texture) }
        if SLFilm.on, let d = drive {
            let e: SIMD3<Float> = camera.eye / inchesPerMetre, f: SIMD3<Float> = camera.forward
            var facts: [Double] = [now, Double(dt), Double(e.x), Double(e.y), Double(e.z), Double(f.x), Double(f.y), Double(f.z), Double(d.fov)]
            facts += [Double(d.car.pos.x), Double(d.car.pos.y), Double(d.car.z), Double(d.car.yaw), Double(d.filmMetres)]; facts += Playback.shared?.filmFacts ?? []
            SLFilm.shared.take(outCB, drawable.texture, facts: facts)
        }
        if let d = drive, d.wantShot, !drawable.texture.isFramebufferOnly { d.wantShot = false; SLHitch.note("shot"); keepShot(outCB, drawable.texture, name: "drive-shot-\(d.shotCount).png"); d.shotCount += 1 }
        let c0 = CACurrentMediaTime(); mainTimes.encode = max(mainTimes.encode, (c0 - e0) * 1000)
        let run = stats ?? inspectionStats; let used = renderer.lastCellsUsed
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
        let probeNow = (drive?.auto ?? false) ? (drive?.probe ?? -1) : -1          // which part was left out in this frame (self-driving test)
        outCB.addCompletedHandler { [weak self] c in
            var t = c.gpuEndTime - c.gpuStartTime
            if let g = self { g.liveLock.lock(); t += g.pendingSceneGpu; g.pendingSceneGpu = 0; g.liveLock.unlock() }
            t += Playback.shared?.takeKeyGpu() ?? 0          // (the scenery drawn between the frames)
            if probeNow >= 0, t > 0, t < 0.1, let g = self { g.liveLock.lock(); let q = g.probeGpu[probeNow] ?? (0, 0); g.probeGpu[probeNow] = (q.0 + t * 1000, q.1 + 1); g.liveLock.unlock() }
            if let r = run { r.lock.lock(); r.gpu.append(t); r.lock.unlock() }
            if let g = self { g.liveLock.lock(); g.live.append(t); if g.live.count > 240 { g.live.removeFirst(120) }; g.gpuTotal += t; g.gpuFrames += 1; g.liveLock.unlock() }
        }
        outCB.present(drawable); outCB.commit(); Playback.shared?.after(renderer.queue)
        mainTimes.commit = max(mainTimes.commit, Game.ms(c0)); let total = Game.ms(now); mainTimes.total = max(mainTimes.total, total); if total > 6 { mainTimes.slow += 1 }
        if drive != nil {
            SLHitch.shared.end(total: total, screen: screenWaitMs); frameCost.frames += 1; frameCost.update += updateMs; frameCost.prefetch += prefetchMs; frameCost.screenWait += screenWaitMs; frameCost.cubeSide += cubeMs; frameCost.scene += sceneMs
            frameCost.finish += max(0, total - (s1 - now) * 1000); frameCost.total += total; frameCost.worst = max(frameCost.worst, total); if total > 8.33 { frameCost.over8 += 1 }
        }
        if frame % 60 == 0, !hud.hasPrefix("ERROR") {
            liveLock.lock(); let g = live.suffix(120); let p = liveShown.suffix(120).filter { $0 > 0 }; liveLock.unlock()
            let ms = g.isEmpty ? 0 : g.reduce(0, +) / Double(g.count) * 1000; let fps = p.count > 1 ? Double(p.count - 1) / (p.last! - p.first!) : 60 / max(now - hudMark, 0.001)
            hudMark = now
            if let proof = SLProof.shared, let d = drive {
                var lateN: Int = 0; if p.count > 1 { let q = Array(p); for i in 1..<q.count where q[i] - q[i - 1] > 0.0095 { lateN += 1 } }
                proof.note(over: view, fps: fps, ms: ms, late: p.count > 1 ? Double(lateN) * 100 / Double(p.count - 1) : 0, kmh: Double(d.car.speedKmh), metres: Double(d.filmMetres))
            }
            let saltline = "SALTLINE: left thumb steers, GAS and BRAKE on the right, swipe the empty screen to look round the car"
            let otherLabel: String = inspectingSurface ? "SCENE INSPECTION ONLY: move/look; GTA rules are not running" : playerControlledWorld ? "Shared test world: left thumb moves, right thumb aims; buttons control actions" : stats.map { "benchmark \(packName) \($0.name), \(Int(max(0, stepEnd - now))) s left" } ?? (gameMode ? "REAL GAME RULES, level \(host?.level ?? "")\((host?.level ?? packName) == packName ? "" : " (the game's own small picture; \(prepareNote))")  left thumb moves, right thumb looks, double-tap here to switch" : "free walk: left thumb moves, right thumb looks, double-tap here to switch")
            let label = drive != nil ? saltline : otherLabel
            var line = String(format: "%@  %d x %d   %.0f frames/s   GPU %.2f ms/frame = %.1f%% busy   views %d   heat %d\n%@", packName, lastSize.0, lastSize.1, fps, ms, ms * fps / 10, used, ProcessInfo.processInfo.thermalState.rawValue, label)
            if gameMode, let h = host {
                let each = h.steps > 0 ? h.stepSeconds / Double(h.steps) * 1000 : 0
                line += String(format: "\nhealth %d   ammo %d   armour %d      rules %d steps/s, %.2f ms each      moving things %d      sound %@", h.state.health, h.state.ammo, h.state.armour, RulesHost.rate, each, thingRenderer?.lastDrawn ?? 0, h.soundOn ? "on" : "off")
                if frame % 600 == 0 {
                    let s: [String: Any] = ["level": h.level, "framesPerSecond": fps, "gpuMs": ms, "gpuBusyPercent": ms * fps / 10, "drawable": [lastSize.0, lastSize.1], "rulesStepsPerSecond": RulesHost.rate, "rulesMsPerStep": each, "rulesSteps": h.steps,
                                            "movingThings": thingRenderer?.lastDrawn ?? 0, "movingTriangles": thingRenderer?.lastTriangles ?? 0, "sound": h.soundOn, "heat": ProcessInfo.processInfo.thermalState.rawValue, "storedViewsUsed": used, "frame": frame]
                    if let d = try? JSONSerialization.data(withJSONObject: s, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("play-status.json")) }
                }
            } else if let d = drive {
                let sf = renderer.surface
                line += String(format: "\ntiles %lld   triangles %lld   car %lld triangles   speed %.0f km/h", Int64(sf?.lastTiles ?? 0), Int64(sf?.lastTriangles ?? 0), Int64(d.renderer.carTriangles), d.car.speedKmh)
                if d.auto { liveLock.lock(); for (k, v) in probeGpu { d.probeSums[k] = (v.0, v.1) }; liveLock.unlock() }
                if d.laps != lapSeen {                                   // a lap ended: its mean GPU time a frame (the same road every lap, so laps and builds compare)
                    liveLock.lock(); let tot = Double(gpuTotal), n = Int(gpuFrames); liveLock.unlock()
                    if lapSeen >= 0, n > lapMarkFrames { lapMeans.append(((tot - lapMarkTotal) / Double(n - lapMarkFrames) * 100_000).rounded() / 100) }
                    lapMarkTotal = tot; lapMarkFrames = n; lapSeen = d.laps
                }
                if now - lastDriveStatus > 2 {
                    lastDriveStatus = now
                    var probes: [String: Double] = [:]
                    for (k, v) in d.probeSums where v.n > 0 && k < DriveMode.probeNames.count { probes[DriveMode.probeNames[k]] = v.ms / Double(v.n) }
                    func fin(_ x: Double) -> Double { x.isFinite ? x : -1 }
                    var st: [String: Any] = ["t": now - d.lapStart, "sizeAsked": [sizeAsked, sizeWrong, Int((view.layer as? CAMetalLayer)?.drawableSize.width ?? 0), Int(Double(playScale) * 100)], "framesPerSecond": fin(fps), "gpuMs": fin(ms), "gpuBusyPercent": fin(ms * fps / 10), "drawable": [lastSize.0, lastSize.1], "screen": [Int(native.width), Int(native.height)],
                                             "heat": ProcessInfo.processInfo.thermalState.rawValue, "speedKmh": fin(Double(d.car.speedKmh)), "routeIndex": d.routeIndex, "routePoints": d.route.points.count,
                                             "tilesLoaded": sf?.loadedTileCount ?? 0, "tilesDrawn": sf?.lastTiles ?? 0, "trianglesDrawn": sf?.lastTriangles ?? 0, "carTriangles": d.renderer.carTriangles,
                                             "backdrop": d.renderer.sky != nil, "car": d.renderer.hasCar, "metalfx": upscaler?.active ?? false, "rayTracing": sf?.raysTraced ?? false, "rayTiles": sf?.roadRays?.tileCount ?? 0, "rayTriangles": sf?.roadRays?.triangleCount ?? 0, "assetErrors": sf?.assetLoadErrors ?? 0, "memoryMB": appMemoryMB(), "auto": d.auto,
                                             "battery": UIDevice.current.batteryLevel, "lowPower": ProcessInfo.processInfo.isLowPowerModeEnabled, "gpuMsByPart": probes,
                                             "memoryRoomMB": MemoryGauge.read().roomMB.rounded(), "memoryTight": Double(sf?.memoryTight ?? 0), "levelCopies": GPUProbe.copies, "laps": d.laps, "gpuMsLaps": lapMeans, "gear": d.car.gear, "rpm": fin(Double(d.car.rpm)), "mirrorCube": d.renderer.envReady]
                    let groundMB: Double = Double(sf?.fixed?.bytes ?? 0) / 1_000_000; st["groundAlone"] = SurfaceWorld.groundOnly; st["roadLoadedAfter"] = SLFlow.roadLoadedAfter; st["groundFileMB"] = groundMB; st["metalLink"] = linkPicture != nil
                    // where the CPU's share of a frame goes (means over the frames since the last file), and what the passes sent
                    let fc = frameCost; frameCost = FrameCost(); let nf: Double = Double(max(fc.frames, 1))
                    let cpu: [String: Any] = ["frames": fc.frames, "update": fin(fc.update / nf), "prefetch": fin(fc.prefetch / nf), "waitForScreen": fin(fc.screenWait / nf), "cubeSide": fin(fc.cubeSide / nf),
                                              "scene": fin(fc.scene / nf), "finish": fin(fc.finish / nf), "total": fin(fc.total / nf), "worstFrame": fin(fc.worst), "worstGap": fin(fc.worstGap), "framesOver8ms": fc.over8]
                    st["cpuMs"] = cpu; st["hitches"] = SLHitch.shared.status; if let pb = Playback.shared { st["playback"] = pb.status }; st["encodeThreads"] = Game.encodeThreads; st["sound"] = SoundLog.shared.status; st["steering"] = d.steeringSeen; st["screenHz"] = UIScreen.main.maximumFramesPerSecond
                    let scaleNow: Double = Double(lastSize.0) / Double(max(dw, 1)); st["renderScale"] = fin(scaleNow)      // the drawn picture's width over the screen's (1: every pixel drawn at the screen's own size)
                    if let s2 = sf {
                        let lp = s2.lastPass, mp = s2.lastMirrorPass, lm = s2.memoryMB
                        st["drawCalls"] = lp.draws; st["drawsOutOfView"] = lp.drawsOutOfView; st["sceneEncodeMs"] = fin(lp.cpuMs)
                        let cubePass: [String: Any] = ["tiles": mp.tiles, "draws": mp.draws, "triangles": mp.triangles, "drawsOutOfView": mp.drawsOutOfView, "encodeMs": fin(mp.cpuMs)]
                        let levelMemory: [String: Any] = ["pictures": fin(lm.pictures), "tilesGPU": fin(lm.tilesGPU), "tilesCPU": fin(lm.tilesCPU), "compressedPictures": lm.compressedPictures, "picturesLoaded": s2.uniqueMaterialTextureCount]
                        st["cubeSidePass"] = cubePass; st["levelMemoryMB"] = levelMemory
                    }
                    st["filesFrom"] = SLWhere.from          // (the Mac's copy, or what came from Telegram: StoreScreen.swift)
                    if JSONSerialization.isValidJSONObject(st) {
                        let url = documents.appendingPathComponent("drive-status.json"), snapshot = st
                        Game.statusQueue.async { if let data = try? JSONSerialization.data(withJSONObject: snapshot, options: [.prettyPrinted, .sortedKeys]) { try? data.write(to: url, options: .atomic) } }
                    }
                    NSLog("CELLS DRIVE fps=%.1f gpuMs=%.2f busy=%.1f%% heat=%lld tiles=%lld tris=%lld speed=%.0f", fps, ms, ms * fps / 10, Int64(ProcessInfo.processInfo.thermalState.rawValue), Int64(sf?.lastTiles ?? 0), Int64(sf?.lastTriangles ?? 0), d.car.speedKmh)
                }
            } else if benchThings > 0 { line += "\nstress test: \(thingRenderer?.lastDrawn ?? 0) animated objects, \(thingRenderer?.lastTriangles ?? 0) triangles" }
            shownFps = fps
            if drive == nil || debugText { hud = line }                  // (SALTLINE's own instruments show what a driver needs)
        }
    }
}

/// The usual way since 28 December (-no-metal-link: the view's own calls): the screen itself calls for every frame and hands the picture to draw into with it, so the drawing thread never stands waiting for
/// one (measured on 24 December: 4.6 ms of waiting a frame on average, and 118 frames a second instead of 120). Off unless asked for until it is measured.
final class ScreenCaller: NSObject, CAMetalDisplayLinkDelegate {
    weak var view: TouchView?
    func metalDisplayLink(_ link: CAMetalDisplayLink, needsUpdate update: CAMetalDisplayLink.Update) {
        guard let v = view, let g = v.game else { return }
        g.linkPicture = update.drawable; g.linkTime = update.targetPresentationTimestamp; g.draw(in: v); g.linkPicture = nil
    }
}

final class TouchView: MTKView {
    private var link: CAMetalDisplayLink?; private let caller = ScreenCaller()
    func drive120() {
        guard link == nil, let layer = self.layer as? CAMetalLayer else { return }
        super.isPaused = true; enableSetNeedsDisplay = false; caller.view = self
        let l = CAMetalDisplayLink(metalLayer: layer); l.delegate = caller; l.preferredFrameLatency = { if let i = LaunchArgs.all.lastIndex(of: "-latency"), i + 1 < LaunchArgs.all.count, let n = Float(LaunchArgs.all[i + 1]), n >= 1, n <= 3 { return n }; return 2 }(); l.preferredFrameRateRange = CAFrameRateRange(minimum: 120, maximum: 120, preferred: 120); l.add(to: .main, forMode: .common); link = l
    }
    func relink() { guard let l = link else { return }; l.invalidate(); link = nil; drive120() }
    override var isPaused: Bool { get { return link?.isPaused ?? super.isPaused } set { if let l = link { l.isPaused = newValue } else { super.isPaused = newValue } } }
    weak var game: Game?; private var moveTouch: UITouch?; private var lookTouch: UITouch?; private var origin = CGPoint.zero
    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        for t in touches { let p = t.location(in: self); if p.x < bounds.midX, moveTouch == nil, !SL.hud { moveTouch = t; origin = p } else if lookTouch == nil { lookTouch = t; game?.drive?.looking = true } }
    }
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        for t in touches {
            let p = t.location(in: self)
            if t === moveTouch { game?.move = SIMD2(Float(max(-1, min(1, (p.x - origin.x) / 70))), Float(max(-1, min(1, (origin.y - p.y) / 70)))) }
            else if t === lookTouch { let q = t.previousLocation(in: self); game?.look(dx: Float(p.x - q.x), dy: Float(p.y - q.y)) }
        }
    }
    private func end(_ touches: Set<UITouch>) { for t in touches { if t === moveTouch { moveTouch = nil; game?.move = .zero }; if t === lookTouch { lookTouch = nil; game?.drive?.looking = false } } }
    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) { end(touches) }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) { end(touches) }
}

struct GameView: UIViewRepresentable {
    let game: Game
    func makeUIView(context: Context) -> TouchView { let v = TouchView(frame: .zero, device: game.device); v.game = game; game.attach(v); return v }
    func updateUIView(_ uiView: TouchView, context: Context) {}
}

/// Two buttons side by side as the fingers feel them (the arrows; brake and gas): one touch-sensitive piece over both. A thumb may land between them or
/// a little beside them, and roll from one to the other without being lifted; a touch the system takes away (a call, a swipe from the edge) lets the
/// button go. It answers in the frame the finger lands. -old-buttons: each button for itself, as before 24 December, afternoon.
final class DriveKeys: UIView {
    weak var game: Game?; var names: [String] = ["", ""]; var shown: ((Bool, Bool) -> Void)?; private var down: [ObjectIdentifier: Bool] = [:]          // (true: on the right-hand one)
    /// Where the one ends and the other begins (points from this piece's left edge; nil: its middle). The piece reaches further than the buttons are drawn: to the screen's own edges.
    var middle: CGFloat? = nil; private var was = (false, false)
    override init(frame: CGRect) { super.init(frame: frame); isMultipleTouchEnabled = true; backgroundColor = .clear }
    required init?(coder: NSCoder) { super.init(coder: coder); isMultipleTouchEnabled = true }
    override func point(inside point: CGPoint, with event: UIEvent?) -> Bool { let more: CGFloat = middle == nil ? -16 : 0; return bounds.insetBy(dx: more, dy: more).contains(point) }
    /// -slide-pedals (to be tried, not the usual): a pedal gives all of itself wherever the thumb is put down; the thumb drawn down from there eases it, to a third of it 70 points lower.
    static let slides: Bool = LaunchArgs.all.contains("-slide-pedals"); private var from: [ObjectIdentifier: CGFloat] = [:]
    private func ease(_ t: UITouch, _ id: ObjectIdentifier, _ onRight: Bool) {
        let name: String = onRight ? names[1] : names[0]; guard name == "GAS" || name == "BRAKE" else { return }
        let y: CGFloat = t.location(in: self).y; if from[id] == nil { from[id] = y }
        let down: CGFloat = y - (from[id] ?? y), part: CGFloat = max(0, min(1, (down - 14) / 56)); let depth: Float = 1 - 0.67 * Float(part)
        if name == "GAS" { game?.drive?.gasDepth = depth } else { game?.drive?.brakeDepth = depth }
    }
    private func tell() {
        var left = false, right = false
        for onRight in down.values { if onRight { right = true } else { left = true } }
        let freshLeft: Bool = left && !was.0, freshRight: Bool = right && !was.1; if middle != nil, freshLeft || freshRight { SLFlow.shared.knock(0.3, 0.75) }          // (a small tick as a button goes down: the thumb need not be looked for)
        was = (left, right); game?.pedal(names[0], left); game?.pedal(names[1], right); shown?(left, right)
    }
    private func keep(_ touches: Set<UITouch>) {
        // (a thumb that lies near the line between them does not flicker from one to the other: it must go 7 points past it)
        let line: CGFloat = middle ?? bounds.midX, give: CGFloat = middle == nil ? 0 : 7
        for t in touches {
            let id: ObjectIdentifier = ObjectIdentifier(t); let x: CGFloat = t.location(in: self).x - line; var edge: CGFloat = 0; if let now = down[id] { edge = now ? -give : give }
            down[id] = x >= edge; if DriveKeys.slides { ease(t, id, x >= edge) }
        }
        tell()
    }
    private func drop(_ touches: Set<UITouch>) { for t in touches { down[ObjectIdentifier(t)] = nil; from[ObjectIdentifier(t)] = nil }; tell() }
    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) { keep(touches) }
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) { keep(touches) }
    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) { drop(touches) }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) { drop(touches) }
}
struct DriveKeysView: UIViewRepresentable {
    let game: Game, names: [String]; var middle: CGFloat? = nil; var shown: ((Bool, Bool) -> Void)? = nil          // shown: which of the two is held, for their look
    func makeUIView(context: Context) -> DriveKeys { let v = DriveKeys(frame: .zero); v.game = game; v.names = names; v.middle = middle; v.shown = shown; return v }
    func updateUIView(_ v: DriveKeys, context: Context) { v.game = game; v.names = names; v.middle = middle; v.shown = shown }
}

/// What the driver reads on the screen, refreshed in one piece.
struct DriveHUDState: Equatable {
    var speed = 0, gear = "N", rev = 0.0, time = "", progress = 0.0, remaining = 0, fps = 120, x = 0.5, y = 0.5, cam = "CHASE", place = ""
}
final class DriveHUDModel: ObservableObject {
    @Published var s = DriveHUDState()
    @Published var hidden = false          // (while -playback-cost measures what they cost)
    /// The road as a line in a unit square (north up), for the small map; mapFrame: least x, least y, the span, the x offset that centres it.
    private(set) var route: [CGPoint] = []; private(set) var mapFrame = SIMD4<Float>(0, 0, 0, 0); private(set) var mapOffsetY: Float = 0
    var kmAtStart = 5.4
    func setRoute(_ pts: [SIMD2<Float>]) {
        guard pts.count > 2 else { return }
        var lo = pts[0], hi = pts[0]; for p in pts { lo = simd_min(lo, p); hi = simd_max(hi, p) }
        let span = max(hi.x - lo.x, hi.y - lo.y, 1); let ox = (1 - (hi.x - lo.x) / span) / 2, oy = (1 - (hi.y - lo.y) / span) / 2
        mapFrame = SIMD4(lo.x, lo.y, span, ox); mapOffsetY = oy
        var out: [CGPoint] = []; let step = max(1, pts.count / 160)
        for k in stride(from: 0, to: pts.count, by: step) { let p = pts[k]; out.append(CGPoint(x: CGFloat((p.x - lo.x) / span + ox), y: CGFloat(1 - ((p.y - lo.y) / span + oy)))) }
        route = out
    }
}
struct RouteShape: Shape {
    let points: [CGPoint]
    func path(in r: CGRect) -> Path {
        var p = Path()
        for (i, q) in points.enumerated() { let at = CGPoint(x: r.minX + q.x * r.width, y: r.minY + q.y * r.height); if i == 0 { p.move(to: at) } else { p.addLine(to: at) } }
        return p
    }
}
/// SALTLINE's instruments and controls: a small map of the road with the car on it, the sprint's clock and how far is left, the
/// real frame rate, the camera button; the speed inside a ring of revs with the gear under it; steering arrows, brake and throttle.
struct DriveHUDView: View {
    @ObservedObject var model: DriveHUDModel
    let game: Game
    /// Off for the drawing of a screenshot (it cannot draw the touch pieces).
    var touch = true
    private static let keys: Bool = !LaunchArgs.all.contains("-old-buttons") && !LaunchArgs.all.contains("-old-feel")
    @ViewBuilder private func keys(_ a: String, _ b: String) -> some View { if touch && DriveHUDView.keys { DriveKeysView(game: game, names: [a, b]) } }
    private func glass<V: View>(_ size: CGFloat, @ViewBuilder _ label: () -> V) -> some View {
        label().foregroundColor(.white).frame(width: size, height: size)
            .background(Circle().fill(LinearGradient(colors: [Color.white.opacity(0.3), Color.white.opacity(0.08)], startPoint: .top, endPoint: .bottom)))
            .overlay(Circle().stroke(LinearGradient(colors: [Color.white.opacity(0.65), Color.white.opacity(0.15)], startPoint: .top, endPoint: .bottom), lineWidth: 1.2))
            .shadow(color: Color.black.opacity(0.35), radius: 5, y: 2)
    }
    private func held(_ name: String) -> some Gesture { DragGesture(minimumDistance: 0).onChanged { _ in game.pedal(name, true) }.onEnded { _ in game.pedal(name, false) } }
    private func label(_ text: String, _ size: CGFloat, _ weight: Font.Weight = .bold, dim: Double = 1) -> some View {
        Text(text).font(.system(size: size, weight: weight, design: .rounded)).monospacedDigit().foregroundColor(Color.white.opacity(dim)).shadow(radius: 3)
    }
    /// The road on a small map, the car a dot on it; under it, where this is.
    private func map(_ s: DriveHUDState) -> some View {
        let dot = Color(red: 1, green: 0.42, blue: 0.16)
        return VStack(alignment: .leading, spacing: 5) {
            ZStack {
                RoundedRectangle(cornerRadius: 16).fill(Color.black.opacity(0.3))
                RoundedRectangle(cornerRadius: 16).stroke(Color.white.opacity(0.25), lineWidth: 1)
                RouteShape(points: model.route).stroke(Color.white.opacity(0.9), style: StrokeStyle(lineWidth: 2.4, lineCap: .round, lineJoin: .round)).padding(13)
                GeometryReader { g in
                    let px: CGFloat = 13 + CGFloat(s.x) * (g.size.width - 26)
                    let py: CGFloat = 13 + CGFloat(s.y) * (g.size.height - 26)
                    Circle().fill(dot).frame(width: 10, height: 10).overlay(Circle().stroke(Color.white, lineWidth: 1.6)).position(x: px, y: py)
                }
            }.frame(width: 112, height: 112)
            label(s.place, 10, .bold, dim: 0.85)
        }
    }
    /// The sprint's clock, the line of the kilometre filling as it is driven, the metres left.
    private func clock(_ s: DriveHUDState) -> some View {
        let title: String = s.time.isEmpty ? "1 KM SPRINT" : s.time
        let size: CGFloat = title.count > 12 ? 17 : 26
        let filled: CGFloat = max(4, 230 * CGFloat(s.progress))
        return VStack(spacing: 5) {
            label(title, size, .heavy)
            ZStack(alignment: .leading) {
                Capsule().fill(Color.white.opacity(0.22)).frame(width: 230, height: 4)
                Capsule().fill(Color.white).frame(width: filled, height: 4)
            }
            label("\(s.remaining) m to go", 11, .semibold, dim: 0.85)
        }
    }
    /// The real frame rate and the camera button.
    private func corner(_ s: DriveHUDState) -> some View {
        VStack(alignment: .trailing, spacing: 8) {
            label("\(s.fps) fps", 11, .bold, dim: 0.8)
            glass(50) { VStack(spacing: 1) { Image(systemName: "video.fill").font(.system(size: 15, weight: .semibold)); Text(s.cam).font(.system(size: 7, weight: .heavy)) } }
                .onTapGesture { game.nextCamera() }
        }
    }
    /// The speed, the gear, and the revs as a bar under them (bottom left, under the steering arrows: the car keeps the middle of the screen).
    private func speedo(_ s: DriveHUDState) -> some View {
        let barColour: Color = s.rev > 0.92 ? Color.red : Color(red: 0.35, green: 0.92, blue: 0.58)
        let filled: CGFloat = max(5, 204 * CGFloat(s.rev))
        return VStack(alignment: .leading, spacing: 5) {
            HStack(alignment: .firstTextBaseline, spacing: 7) {
                label("\(s.speed)", 36, .heavy); label("km/h", 15, .heavy, dim: 0.9)
                Rectangle().fill(Color.white.opacity(0.6)).frame(width: 1.5, height: 22).padding(.horizontal, 4)
                label(s.gear, 26, .heavy)
            }
            ZStack(alignment: .leading) {
                Capsule().fill(Color.white.opacity(0.22)).frame(width: 204, height: 5)
                Capsule().fill(barColour).frame(width: filled, height: 5)
            }
        }
    }
    private func arrow(_ name: String, _ icon: String) -> some View {
        glass(94) { Image(systemName: icon).font(.system(size: 34, weight: .bold)) }.gesture(held(name))
    }
    private func pedal(_ name: String, _ icon: String) -> some View {
        glass(98) { VStack(spacing: 3) { Image(systemName: icon).font(.system(size: 27, weight: .semibold)); Text(name).font(.system(size: 11, weight: .heavy, design: .rounded)) } }.gesture(held(name))
    }
    var body: some View {
        let s = model.s
        let trailing: CGFloat = game.onExit != nil ? 140 : 66
        return ZStack {
            VStack {
                HStack(alignment: .top) { map(s); Spacer(); clock(s); Spacer(); corner(s) }.padding(.leading, 62).padding(.trailing, trailing).padding(.top, 12)
                Spacer()
            }
            VStack {
                Spacer()
                HStack(alignment: .bottom, spacing: 16) {
                    VStack(alignment: .leading, spacing: 10) {
                        HStack(spacing: 16) { arrow("LEFT", "arrowtriangle.left.fill"); arrow("RIGHT", "arrowtriangle.right.fill") }.overlay(keys("LEFT", "RIGHT"))
                        speedo(s)
                    }
                    Spacer()
                    HStack(alignment: .bottom, spacing: 16) { pedal("BRAKE", "pedal.brake.fill"); pedal("GAS", "pedal.accelerator.fill") }.overlay(keys("BRAKE", "GAS"))
                }.padding(.leading, 62).padding(.trailing, 66).padding(.bottom, 16)
            }
        }.opacity(model.hidden ? 0 : 1)
    }
}

struct RootView: View {
    @StateObject private var game: Game
    init(game: @autoclosure @escaping () -> Game = Game(), onExit: (() -> Void)? = nil) { let make = game; _game = StateObject(wrappedValue: { let g = make(); g.onExit = onExit; return g }()) }
    var body: some View {
        ZStack(alignment: .topLeading) {
            GameView(game: game).ignoresSafeArea()
            if !game.hud.isEmpty, !SL.hud {
                Text(game.hud).font(.system(size: 12, design: .monospaced)).foregroundColor(.green).padding(6).background(Color.black.opacity(0.45)).padding(.leading, 60).padding(.top, game.driving ? 150 : 8)
                    .onTapGesture(count: 2) { game.nextScene() }
            }
            VStack { Spacer(); HStack { Spacer()
                ForEach(game.driving || SL.hud ? [] : game.inspectingSurface ? [] : game.playerControlledWorld ? (game.freePlay ? ["JUMP", "MELEE", "BOLT", "PUSH", "BURN"] : ["MELEE", "BOLT", "PUSH", "BURN"]) : ["JUMP", "FIRE"], id: \.self) { name in
                    Text(name).font(.system(size: 13, weight: .bold)).foregroundColor(.white).frame(width: game.driving ? 96 : 74, height: game.driving ? 96 : 74).background(Circle().fill(Color.white.opacity(game.driving ? (name == "GAS" ? 0.26 : 0.16) : 0.18)))
                        .gesture(DragGesture(minimumDistance: 0).onChanged { _ in if game.driving { game.pedal(name, true) } else if game.playerControlledWorld && name == "JUMP" { game.worldJump(true) } else if game.playerControlledWorld { game.worldAction(name, held: true) } else if name == "FIRE" { game.fire = true } else { game.jump = true } }
                            .onEnded { _ in if game.driving { game.pedal(name, false) } else if game.playerControlledWorld && name == "JUMP" { game.worldJump(false) } else if game.playerControlledWorld { game.worldAction(name, held: false) } else if name == "FIRE" { game.fire = false } else { game.jump = false } })
                }
            }.padding(.trailing, 70).padding(.bottom, 26) }
            if SL.hud { SLRoot(flow: SLFlow.shared, set: SLSettings.shared, game: game, fault: game.hud.hasPrefix("ERROR") ? game.hud : "") }
            else if game.driving { DriveHUDView(model: game.driveHUD, game: game) }
            if game.onExit != nil, !SL.menu {
                VStack { HStack { Spacer(); Text("EXIT").font(.system(size: 13, weight: .bold)).foregroundColor(.white).padding(10).background(Capsule().fill(Color.white.opacity(0.18))).onTapGesture { game.exit() } }.padding(.trailing, 70).padding(.top, 10); Spacer() }
            }
        }.statusBarHidden(true).defersSystemGestures(on: SL.hud ? .all : [])          // (a thumb on a button near the edge must not take the player out of the game: the home bar asks for a second swipe)
    }
}
