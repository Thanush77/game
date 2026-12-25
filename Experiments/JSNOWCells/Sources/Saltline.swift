// SALTLINE's screens (24 December 2026): the start screen, loading, the countdown, the instruments and controls, the pause menu, the settings,
// the results, laps with three sectors and best times, and the dissolve that hides the place where the kilometre begins again.
// SwiftUI over the Metal view. What it may cost: the instruments change ten times a second at most, each in a small model of its own, so a new
// speed redraws the speed and nothing else; no blur, no shadows, no group opacity (each of them makes the phone draw the screen a second time).
// While a menu is open the game stands still and the GPU draws nothing.
// Launch options: -no-menu (straight onto the road, as before), -old-hud (the instruments before 24 December; no menus either), -no-laps (the old
// sprint clock), -no-dissolve (a hard cut where the kilometre begins again), -fps (the frame rate on the screen), -ui-shots (with -autodrive: every
// screen as a picture in Documents, ui-*.jpg, 17 s after the start), -no-intro (the camera waits behind the car during the countdown), -old-finish (full
// brakes at the last line, the lap's time instead of the whole drive's), -old-touch (the buttons' place and size as before 25 December, no tick).
import AVFoundation
import CoreHaptics
import CoreMotion
import GameController
import Metal
import QuartzCore
import simd
import SwiftUI
import UIKit

enum SL {
    static let hud: Bool = LaunchArgs.all.contains("-drive") && !LaunchArgs.all.contains("-old-hud")
    /// Menus only for a player: never in a measured run (-crawl and -rhythm do nothing without -autodrive, so left over in a play run they do no harm).
    static let menu: Bool = hud && !LaunchArgs.all.contains("-no-menu") && !LaunchArgs.all.contains("-autodrive") && !LaunchArgs.all.contains("-playback-cost") && !LaunchArgs.all.contains("-gpu-measure")
    static let laps: Bool = hud && !LaunchArgs.all.contains("-no-laps")
    static let dissolve: Bool = !LaunchArgs.all.contains("-no-dissolve")
    static let film: Bool = !LaunchArgs.all.contains("-no-film")
    static let askedFps: Bool = LaunchArgs.all.contains("-fps")
    // the colours: the car's midnight blue as ink, the road's white line, the shallow water, the brake lamp
    static let ink = Color(red: 9.0 / 255, green: 20.0 / 255, blue: 36.0 / 255)
    static let line = Color(red: 245.0 / 255, green: 247.0 / 255, blue: 244.0 / 255)
    static let sea = Color(red: 69.0 / 255, green: 221.0 / 255, blue: 210.0 / 255)
    static let lamp = Color(red: 255.0 / 255, green: 74.0 / 255, blue: 56.0 / 255)
    static func font(_ size: CGFloat, _ weight: Font.Weight = .bold) -> Font {
        let f: Font = Font.system(size: size, weight: weight)
        return f.width(.expanded).monospacedDigit()
    }
    /// 0:31.4 (places 1, cut off) or 0:31.44 (places 2, rounded).
    static func clock(_ t: Double, _ places: Int) -> String {
        let unit: Int = places == 1 ? 10 : 100
        let x: Double = max(0, t) * Double(unit)
        let n: Int = places == 1 ? Int(x) : Int(x.rounded())
        let minute: Int = 60 * unit
        let m: Int = n / minute, rest: Int = n % minute
        return String(format: places == 1 ? "%d:%02d.%d" : "%d:%02d.%02d", m, rest / unit, rest % unit)
    }
    /// Ink from the left, thinning to the right: (how dark, where) pairs.
    static func shade(_ at: [(Double, Double)]) -> LinearGradient {
        let stops: [Gradient.Stop] = at.map { q in Gradient.Stop(color: ink.opacity(q.0), location: CGFloat(q.1)) }
        return LinearGradient(stops: stops, startPoint: .leading, endPoint: .trailing)
    }
    /// A difference: +0.42 or -0.42 (with the true minus sign).
    static func apart(_ d: Double) -> String { return (d < 0 ? "\u{2212}" : "+") + String(format: "%.2f", abs(d)) }
}

// MARK: - What the player has chosen (kept on the phone)

final class SLSettings: ObservableObject {
    static let shared = SLSettings()
    private static func kept(_ key: String, _ usual: Int) -> Int { return (UserDefaults.standard.object(forKey: "saltline-set-" + key) as? Int) ?? usual }
    private func keep(_ key: String, _ v: Int) { UserDefaults.standard.set(v, forKey: "saltline-set-" + key) }
    /// 0 arrows, 1 a pad the thumb slides on, 2 the phone turned like a wheel
    @Published var steer: Int { didSet { keep("steer", steer) } }
    /// 0 full, 1 light, 2 off: DriveCar.wheel.
    @Published var help: Int { didSet { keep("help", help) } }
    @Published var strength: Int { didSet { keep("strength", strength) } }        // the rest: 0 to 10, or 0 and 1
    @Published var camera: Int { didSet { keep("camera", camera) } }
    @Published var size: Int { didSet { keep("size", size) } }
    @Published var light: Int { didSet { keep("light", light) } }
    @Published var pedalsLeft: Int { didSet { keep("pedals", pedalsLeft) } }
    @Published var car: Int { didSet { keep("car", car); SLFlow.shared.mix() } }
    @Published var coast: Int { didSet { keep("coast", coast); SLFlow.shared.mix() } }
    @Published var buzz: Int { didSet { keep("buzz", buzz) } }
    @Published var mph: Int { didSet { keep("mph", mph) } }
    @Published var fps: Int { didSet { keep("fps", fps) } }
    private init() {
        steer = SLSettings.kept("steer", 0); help = SLSettings.kept("help", 0); strength = SLSettings.kept("strength", 5); camera = SLSettings.kept("camera", 5)
        size = SLSettings.kept("size", 5); light = SLSettings.kept("light", 6); pedalsLeft = SLSettings.kept("pedals", 0)
        car = SLSettings.kept("car", 10); coast = SLSettings.kept("coast", 10); buzz = SLSettings.kept("buzz", 1)
        mph = SLSettings.kept("mph", 0); fps = SLSettings.kept("fps", 0)
    }
    /// The steering help in a word and in a sentence: what an arrow does with it, and what the car does by itself.
    static let helpNames = ["FULL", "LIGHT", "OFF"]
    var helpShort: String { let k: Int = max(0, min(2, help)); let word: String = SLSettings.helpNames[k].lowercased(); return "Steering help: " + word }
    var helpSays: String {
        let moves: [String] = ["The arrows move you", "The pad moves you", "Tilting moves you"], turns: [String] = ["The arrows turn", "The pad turns", "Tilting turns"]; let way: Int = max(0, min(2, steer))
        switch help {
        case 0: return moves[way] + " across the road. The car takes the bends by itself."
        case 1: return turns[way] + " the car and the bends are yours. Let go, and it lines up with the road. More wheelspin at the start."
        default: return turns[way] + " the car, and nothing else does. The most wheelspin."
        }
    }
    var scale: CGFloat { return 0.8 + 0.04 * CGFloat(size) }
    /// How strongly the controls are drawn (1 is the usual).
    var strongness: Double { return 0.4 + 0.1 * Double(light) }
    var cameraScale: Float { return 0.4 + 0.12 * Float(camera) }
    var steerScale: Float { return 0.5 + 0.1 * Float(strength) }
}

// MARK: - Best times (kept on the phone)

struct SLBest {
    var lap: Double = 0; var splits: [Double] = []; var trial: Double = 0
    static func read() -> SLBest {
        let u = UserDefaults.standard; var b = SLBest()
        b.lap = u.double(forKey: "saltline-lap"); b.trial = u.double(forKey: "saltline-trial")
        b.splits = (u.array(forKey: "saltline-lap-splits") as? [Double]) ?? []
        return b
    }
    func write() {
        let u = UserDefaults.standard
        u.set(lap, forKey: "saltline-lap"); u.set(trial, forKey: "saltline-trial"); u.set(splits, forKey: "saltline-lap-splits")
    }
}
struct SLResult: Equatable {
    var laps: [Double] = []; var total: Double = 0; var top: Double = 0; var before: Double = 0; var totalBefore: Double = 0
    var best: Double { return laps.min() ?? 0 }
    var newLap: Bool { return best > 0 && (before <= 0 || best < before) }
    var newTotal: Bool { return total > 0 && (totalBefore <= 0 || total < totalBefore) }
}

// MARK: - The instruments' small models (each redraws one thing)

final class SLSpeed: ObservableObject { struct V: Equatable { var speed = 0; var gear = "N"; var fps = 0; var abs = false; var grip = false }; @Published var v = V() }
final class SLRev: ObservableObject { @Published var lit = 0 }
final class SLClock: ObservableObject { struct V: Equatable { var time = "0:00.0"; var under = ""; var apart = ""; var good = true }; @Published var v = V() }
final class SLPlace: ObservableObject {
    @Published var along: Double = 0                                       // 0 to 1 of the lap
    /// The lap's road in a unit square, the way ahead pointing up.
    var road: [CGPoint] = []
    func at(_ f: Double) -> CGPoint {
        guard road.count > 1 else { return CGPoint(x: 0.5, y: 0.5) }
        let x: Double = max(0, min(1, f)) * Double(road.count - 1); let i: Int = min(road.count - 2, Int(x)); let t: CGFloat = CGFloat(x - Double(i))
        let a = road[i], b = road[i + 1]
        return CGPoint(x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t)
    }
}
struct SLNotice: Equatable { var text: String; var action: String = "" }
struct SLFlash: Equatable { var title: String; var under: String; var good: Bool }

// MARK: - The course of the game

final class SLFlow: ObservableObject {
    static var roadLoadedAfter: Double = 0                                 // seconds the start screen waited for the whole road (drive-status.json)
    static let shared = SLFlow()
    enum Phase { case title, countdown, driving, paused, results, photo }
    enum Mode { case trial, free }
    static let trialLaps = 3
    @Published private(set) var phase: Phase = SL.menu ? .title : .driving
    @Published private(set) var ready = false                              // the coast is there: START may be touched
    @Published private(set) var loaded: Double = 0.03                      // how far the line on the start screen has come
    @Published private(set) var trouble = ""                               // what to say when loading takes too long
    @Published private(set) var count = 0
    @Published var showSettings = false
    @Published private(set) var result: SLResult?
    @Published private(set) var notice: SLNotice?
    @Published private(set) var flash: SLFlash?
    @Published private(set) var hints = false
    @Published private(set) var pad = false                                // a game controller is connected: no buttons on the screen
    @Published private(set) var best = SLBest.read()
    @Published var hidden = false                                          // (while -playback-cost measures what the instruments cost)
    private(set) var mode: Mode = .trial
    private(set) var frozen = false
    /// The car stands at the line with its brakes on, whatever the player presses.
    var holding: Bool { return SL.menu && (phase != .driving || finishing) }
    /// Over the last line: the car rolls out on half its brakes, and does not stand on its nose with the line still under it.
    var rollsOut: Bool { return finishing && phase == .driving && !SLFlow.oldFinish }
    private static let oldFinish: Bool = LaunchArgs.all.contains("-old-finish"), intro: Bool = !LaunchArgs.all.contains("-no-intro")
    private var introOver = false
    /// A tick or a blow in the hands, if the settings allow it.
    func knock(_ strength: Float, _ sharp: Float) { if SLSettings.shared.buzz == 1 { drive?.haptics?.knock(strength, sharp) } }
    let speed = SLSpeed(), rev = SLRev(), clock = SLClock(), place = SLPlace()

    private var absFor: Double = 0, gripFor: Double = 0
    private weak var drive: DriveMode?
    private var freezer: ((Bool) -> Void)?
    private var tick = 0, steady = 0, waited: Double = 0, leaving = false, fresh = true, countClock: Double = 0, flashFor: Double = 0, hintFor: Double = 0
    private var filming = false, filmFor: Double = 0
    private var pending: (() -> Void)?; private var moving: SIMD3<Float>?, leavingPhoto: Double = 0          // (photo: the speeds the car had; how long until the camera is back behind it)
    // the lap
    private var firstIndex = 0, lastIndex = 0
    private var running = false, whole = true, lapClock: Double = 0, splits: [Double] = [], times: [Double] = [], top: Double = 0, total: Double = 0
    private var crossedLate: Double?, finishing = false, finishClock: Double = 0, apartFor: Double = 0, apartText = "", apartGood = true
    private var charge: Float = -1, roadMost = 0, clean = true, watching = false, stuckFor: Double = 0, wrongFor: Double = 0, said: Set<String> = [], noticeFor: Double = 0
    private var bestBefore: Double = 0, trialBefore: Double = 0
    private var mixNow: (car: Float, coast: Float) = (0, 0), mixing = false

    /// Laps are counted where the cloud's pictures are driven round and round.
    static var lapsOn: Bool { return SL.laps && Playback.rules && Playback.shared?.ends != nil }

    private static func ahead(_ route: DriveRoute, _ p: SIMD2<Float>, _ metres: Float) -> Int {
        var k = 0, least = Float.greatestFiniteMagnitude
        for (i, q) in route.points.enumerated() { let d: Float = simd_length_squared(SIMD2<Float>(q.x, q.y) - p); if d < least { least = d; k = i } }
        var gone: Float = 0
        while k < route.points.count - 2, gone < metres {
            let a = route.points[k], b = route.points[k + 1]
            gone += simd_length(SIMD2<Float>(b.x - a.x, b.y - a.y)); k += 1
        }
        return k
    }

    /// The car and the road are there (Game.startDrive).
    func attach(_ d: DriveMode, freeze: @escaping (Bool) -> Void) {
        drive = d; freezer = freeze; loaded = 0.14
        if let e = Playback.shared?.ends {
            firstIndex = SLFlow.ahead(d.route, SIMD2<Float>(e.first.x, e.first.y), 6.8)
            lastIndex = SLFlow.ahead(d.route, SIMD2<Float>(e.last.x, e.last.y), 6.0)
        } else { firstIndex = d.routeIndex; lastIndex = min(d.route.points.count - 1, d.routeIndex + 1000) }
        layRoad(d.route)
        whole = d.routeIndex <= firstIndex + 30
        mixNow = (0, 0); mix()
        if !SL.menu { hints = false }
    }
    private func layRoad(_ route: DriveRoute) {
        guard lastIndex > firstIndex + 10 else { return }
        let a = route.points[firstIndex], b = route.points[lastIndex]
        let whole2 = SIMD2<Float>(b.x - a.x, b.y - a.y); let long: Float = max(1, simd_length(whole2)); let up = whole2 / long; let right = SIMD2<Float>(up.y, -up.x)
        var pts: [SIMD2<Float>] = []; let n = 60
        for i in 0...n {
            let q = route.points[firstIndex + (lastIndex - firstIndex) * i / n]; let v = SIMD2<Float>(q.x - a.x, q.y - a.y)
            pts.append(SIMD2<Float>(simd_dot(v, right), simd_dot(v, up)))
        }
        var lo: Float = 0, hi: Float = 0; for p in pts { lo = min(lo, p.x); hi = max(hi, p.x) }
        let middle: Float = (lo + hi) * 0.5
        place.road = pts.map { p in CGPoint(x: CGFloat(0.5 + (p.x - middle) / long), y: CGFloat(1 - p.y / long)) }
    }

    // MARK: what the buttons do

    func start(_ m: Mode) {
        guard ready, let d = drive else { return }
        mode = m; clearLaps(); result = nil; notice = nil; showSettings = false; finishing = false
        if phase == .title {
            if !fresh { putAtStart(d) }
            steady = 0; leaving = true; setFrozen(false)                    // (the picture stays until the road behind it is drawn again)
        } else {
            SLDissolve.shared.grab = true
            pending = { [weak self, weak d] in guard let s = self, let car = d else { return }; s.putAtStart(car); s.steady = -30 }      // (the camera is back behind the car before the held picture goes)
            begin(); setFrozen(false)
        }
        fresh = false; SLBeep.tap()
    }
    private func putAtStart(_ d: DriveMode) { d.lookYaw = DriveMode.lookStart; d.lookPitch = 0; filming = false; d.reset(at: d.startPoint()); d.needsGround = true; whole = d.routeIndex <= firstIndex + 30 }
    private func begin() {
        countClock = 0; count = 0; leaving = false; introOver = !SLFlow.intro
        phase = mode == .trial ? .countdown : .driving
        if !UserDefaults.standard.bool(forKey: "saltline-hints-seen") { hints = true; hintFor = 0 }
        mix()
    }
    func pause() {
        if phase == .photo || (phase == .paused && leavingPhoto > 0), let d = drive { goOn(d); phase = .paused; setFrozen(true); mix(); return }
        guard SL.menu, phase == .driving || phase == .countdown else { return }
        if finishing { finishing = false; finish(); return }                // (left just after the line: the result waits)
        phase = .paused; setFrozen(true); drive?.haptics?.hush(); DriveLog.shared?.send(false); mix()
    }
    func resume() {
        guard phase == .paused else { return }
        if let d = drive, moving != nil { goOn(d) }
        showSettings = false; phase = countClock < 2.4 && mode == .trial ? .countdown : .driving; setFrozen(false); mix(); SLBeep.tap()
    }
    func restart() { if let d = drive, moving != nil { goOn(d) }; start(mode) }
    /// Photo: from the pause menu. The car stands still where it is, nothing is on the screen, a finger turns the camera round the car.
    func photo() {
        guard phase == .paused, let d = drive else { return }
        if moving == nil { moving = SIMD3<Float>(d.car.u, d.car.v, d.car.r) }
        d.car.u = 0; d.car.v = 0; d.car.r = 0; leavingPhoto = 0; phase = .photo; setFrozen(false); mix(); SLBeep.tap()
    }
    func endPhoto() {
        guard phase == .photo, let d = drive else { return }
        d.lookYaw = atan2(sin(d.lookYaw), cos(d.lookYaw)); d.lookIdle = 10; phase = .paused; leavingPhoto = 0.7; mix(); SLBeep.tap()
    }
    /// Back from another app or a call: the screen behind an open menu is drawn once more (iOS may have thrown its last picture away).
    func again() {
        guard frozen, phase == .paused || phase == .results, let d = drive else { return }
        if moving == nil { moving = SIMD3<Float>(d.car.u, d.car.v, d.car.r) }
        d.car.u = 0; d.car.v = 0; d.car.r = 0; leavingPhoto = 0.12; setFrozen(false)
    }
    /// The speeds the car had come back.
    private func goOn(_ d: DriveMode) {
        if let m = moving { d.car.u = m.x; d.car.v = m.y; d.car.r = m.z }; moving = nil; leavingPhoto = 0; d.lookYaw = 0; d.lookPitch = 0
    }
    func toTitle() {
        guard phase == .paused || phase == .results else { return }
        if let d = drive, moving != nil { goOn(d); setFrozen(true) }
        filming = false; pending = nil; SLDissolve.shared.grab = false; setFrozen(true)
        showSettings = false; phase = .title; result = nil; notice = nil; hints = false; SLBeep.tap(); mix()
    }
    /// The car is set down in its lane where it stands (after a knock, or turned round). The lap no longer counts.
    func backOnRoad() {
        guard let d = drive else { return }
        SLDissolve.shared.grab = true; notice = nil; stuckFor = 0; wrongFor = 0; whole = false
        let k: Int = max(firstIndex, d.routeIndex)
        pending = { [weak self, weak d] in guard let s = self, let car = d else { return }; car.reset(at: k); s.steady = 0 }
        if phase == .paused { resume() }
    }
    func eraseTimes() { best = SLBest(); best.write(); bestBefore = 0; trialBefore = 0; SLBeep.tap() }
    /// A game controller's menu button and its A and B.
    func menuButton() { if phase == .photo { endPhoto() } else if phase == .paused { resume() } else { pause() } }
    func primary() {
        if showSettings { return }
        if phase == .title { start(.trial) } else if phase == .paused { resume() } else if phase == .results { restart() }
    }
    func back() { if phase == .photo { endPhoto() } else if showSettings { showSettings = false } else if phase == .paused { resume() } else if phase == .results { toTitle() } }

    private func setFrozen(_ on: Bool) { guard frozen != on else { return }; frozen = on; freezer?(on); if !SoundParts.old { if on { Alive.shared?.still() } else { drive?.soundRests() } } }

    // MARK: sound: the car only while it is driven, the coast also on the start screen

    func mix() {
        guard SL.menu else { return }
        if !mixing { mixing = true; mixStep() }
    }
    private func mixStep() {
        let s = SLSettings.shared; let drivingNow: Bool = phase == .driving || phase == .countdown
        let carWant: Float = drivingNow ? Float(s.car) / 10 : 0
        let coastWant: Float = phase == .paused ? 0 : Float(s.coast) / 10
        func toward(_ a: Float, _ b: Float, _ by: Float) -> Float { return abs(b - a) < by ? b : a + (b > a ? by : -by) }
        let slow: Float = SoundParts.old ? 0.12 : 0.03          // (the coast comes and goes in a second, the car in a quarter)
        mixNow = (toward(mixNow.car, carWant, 0.12), toward(mixNow.coast, coastWant, slow))
        drive?.sound?.level(mixNow.car); Alive.shared?.level(mixNow.coast)
        if mixNow.car == carWant, mixNow.coast == coastWant { mixing = false; return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.03) { [weak self] in self?.mixStep() }
    }

    // MARK: laps

    private func clearLaps() {
        running = false; lapClock = 0; splits = []; times = []; top = 0; total = 0; crossedLate = nil; apartFor = 0; apartText = ""
        bestBefore = best.lap; trialBefore = best.trial; flash = nil; clean = true; stuckFor = 0; wrongFor = 0; finishClock = 0
    }
    /// The car has been carried from the last of the pictures to the first (DriveMode.advance): a lap. late: seconds since it crossed the line.
    func crossed(late: Double) { guard SLFlow.lapsOn else { return }; crossedLate = max(0, min(0.2, late)) }
    private func lapDone(_ time: Double, counts: Bool) {
        let honest: Bool = whole && counts; whole = true; if !honest { clean = false }
        guard time > 5 else { splits = []; return }
        let before: Double = best.lap; times.append(time); total += time
        let isBest: Bool = honest && (before <= 0 || time < before)
        if isBest { best.lap = time; best.splits = splits; best.write() }
        var under: String = isBest ? "NEW BEST LAP" : (before > 0 ? SL.apart(time - before) : ""); let left: Int = mode == .trial && SL.menu ? SLFlow.trialLaps - times.count : 9
        if left == 1, !SLFlow.oldFinish { under += (under.isEmpty ? "" : "   ") + "LAST LAP" }
        flash = SLFlash(title: SL.clock(time, 2), under: under, good: isBest); flashFor = 2.6
        if SoundParts.old || isBest || mode == .trial { SLBeep.line(isBest) }          // (driving about freely, a lap that is no record passes without a tone: nothing on the road marks the line)
        knock(left <= 0 ? 0.9 : 0.6, 0.4); splits = []
        if mode == .trial, SL.menu, times.count >= SLFlow.trialLaps {
            finishing = true; finishClock = 0
            let record: Bool = clean && (best.trial <= 0 || total < best.trial); if record { best.trial = total; best.write() }
            if !SLFlow.oldFinish {
                var said: String = "FINISH"; if record { said = "FINISH   NEW BEST TIME" } else if trialBefore > 0 { said = "FINISH   " + SL.apart(total - trialBefore) }
                flash = SLFlash(title: SL.clock(total, 2), under: said, good: record || isBest); flashFor = 3; if record, !isBest { SLBeep.line(true) }
            }
        }
    }

    // MARK: one step a frame (Game.draw, after the car has moved)

    func step(dt: Float, drive d: DriveMode, fps: Double, battery: Float) {
        let s: Double = Double(dt); tick += 1; if battery > -1.5 { charge = battery }        // (asked once in sixty frames)
        if let p = pending, !SLDissolve.shared.grab { pending = nil; p() }
        let pictures: Bool = !Playback.rules || Playback.drawing
        steady = !d.waiting && pictures ? steady + 1 : 0
        if steady > 3 { SLDissolve.shared.release() }
        if !ready { loading(d, s, pictures) }
        if phase == .title {
            if leaving, steady > 6 { begin() }
            else if ready, !leaving, steady > 40 { setFrozen(true) }        // nothing to draw behind the picture
        }
        if phase == .results, filming, steady > 3 {
            filmFor += s; let round: Bool = (Playback.shared?.ringOpen ?? 0) > 0.9
            if round { d.lookYaw += dt * 0.17 * min(1, Float(filmFor) * 0.7); d.lookIdle = 0 } else if filmFor > 4 { filming = false; setFrozen(true) }          // (one round in 37 s)
            if filmFor > 120 { filming = false; setFrozen(true) }                    // (nobody is looking any more: the phone rests)
        }
        if leavingPhoto > 0 {                                             // the camera goes back behind the car, then all stands still again
            leavingPhoto -= s; d.lookYaw *= 1 - min(1, dt * 9); d.lookPitch *= 1 - min(1, dt * 9)
            if leavingPhoto <= 0 { goOn(d); setFrozen(true) }
        }
        if phase == .countdown { swingIn(d) }
        if phase == .countdown, steady > 3 || countClock > 0 { counting(s) }
        if hints { hintFor += s; if hintFor > 9 || (phase == .driving && hintFor > 5 && abs(d.car.u) > 12) { hints = false; UserDefaults.standard.set(true, forKey: "saltline-hints-seen") } }
        if flash != nil { flashFor -= s; if flashFor <= 0 { flash = nil } }
        if phase == .driving || !SL.menu { lap(d, s) }
        if finishing {
            finishClock += s
            if finishClock > (SLFlow.oldFinish ? 1.8 : 2.5) { finishing = false; finish() }
        }
        // (the helps' lamps: lit while one works, and for a third of a second after, so that they do not flicker)
        absFor = d.car.absOn && abs(d.car.u) > 3 ? 0.34 : max(0, absFor - s); gripFor = (d.car.escOn || (d.car.tcOn && d.car.throttle > 0.1)) && abs(d.car.u) > 1.5 ? 0.34 : max(0, gripFor - s)
        if tick % 12 == 0 { show(d, fps) }
        if tick % 6 == 0 {
            let r: Float = d.car.rpm.isFinite ? d.car.rpm / 8200 : 0; let lit: Int = max(0, min(12, Int((r * 12.6).rounded(.down))))
            if lit != rev.lit { rev.lit = lit }
        }
        if tick % 30 == 0 { watch(d, charge) }
    }
    private func loading(_ d: DriveMode, _ s: Double, _ pictures: Bool) {
        waited += s
        let want: Double = steady > 12 ? 0.4 : min(0.36, 0.1 + waited * 0.05)
        if want > loaded + 0.02 { loaded = want }
        if steady > 12 {
            // (nobody drives off before the whole road is in memory: at speed he would overtake the loading. Not longer than 75 s, and not where the phone has no room for all of it.)
            let left: Int = Playback.shared?.roadLeft ?? 0
            if SL.menu, left > 0, waited < 75, !LaunchArgs.all.contains("-start-early") {
                line(left); let part: Int = Int((loaded * 100).rounded(.down)); say("Loading the road: \(part) %"); return
            }
            loaded = 1; SLFlow.roadLoadedAfter = waited; ready = true; trouble = ""; mix(); return
        }
        if waited > 40 { say("The coast did not load. Close SALTLINE and open it again.") } else if waited > 12 { say("Still loading. The first start takes longer.") }
    }
    /// The rest of the line: the kilometre's pictures coming into memory behind the start screen (all there: 1). Asked twice a second by the start screen.
    func road() {
        guard ready else { return }
        line(Playback.shared?.roadLeft ?? 0)
    }
    private func line(_ left: Int) {
        roadMost = max(roadMost, left)
        let share: Double = left == 0 ? 1 : 1 - Double(left) / Double(max(1, roadMost)); let to: Double = 0.4 + 0.6 * share
        if to > loaded + 0.004 { loaded = to }
    }
    private func say(_ t: String) { if trouble != t { trouble = t } }
    /// While the lights count, the camera comes from beside the car's tail round behind it, and is there before GO. A finger on the picture takes it over at once.
    private func swingIn(_ d: DriveMode) {
        if introOver { return }; if d.looking { introOver = true; return }
        let t: Double = max(0, min(1, countClock / 1.9)), left: Double = 1 - t * t * (3 - 2 * t)
        d.lookYaw = DriveMode.lookStart - 0.62 * Float(left); d.lookPitch = 0; d.lookIdle = 0; if t >= 1 { introOver = true; d.lookIdle = 10 }
    }
    private func counting(_ s: Double) {
        countClock += s; let n: Int = 3 - Int(countClock / 0.8)
        if n >= 1 { if n != count { count = n; SLBeep.count(false); knock(0.42, 0.5) } }
        else { count = 0; phase = .driving; flash = SLFlash(title: "GO", under: "", good: false); flashFor = 0.9; SLBeep.count(true); knock(0.95, 0.35) }
    }
    private func lap(_ d: DriveMode, _ s: Double) {
        if !running { if !d.waiting, !finishing, abs(d.car.u) > 0.3 { running = true; lapClock = 0 }; crossedLate = nil; return }
        if let late = crossedLate {
            crossedLate = nil
            if !finishing { lapDone(lapClock + s - late, counts: !d.auto) }
            lapClock = late
        } else { lapClock += s }
        let kmh: Double = d.car.speedKmh.isFinite ? Double(d.car.speedKmh) : 0; if !finishing { top = max(top, kmh) }
        let f: Double = Double(d.routeIndex - firstIndex) / Double(max(1, lastIndex - firstIndex))
        if splits.count < 2, f >= Double(splits.count + 1) / 3, f < 0.98 {
            splits.append(lapClock); let i = splits.count - 1
            if whole, best.splits.count > i { let a: Double = lapClock - best.splits[i]; apartText = SL.apart(a); apartGood = a < 0; apartFor = 2.5 }
        }
        if apartFor > 0 { apartFor -= s; if apartFor <= 0 { apartText = "" } }
    }
    private func finish() {
        result = SLResult(laps: times, total: total, top: top, before: bestBefore, totalBefore: trialBefore)
        flash = nil; notice = nil; phase = .results; drive?.haptics?.hush(); mix()
        // behind the results the car stands at the line and the camera goes slowly round it, where there are pictures from every side (-no-film: the last picture)
        guard SL.film, let d = drive, let pb = Playback.shared, pb.hasRing else { setFrozen(true); return }
        SLDissolve.shared.grab = true; filming = false; filmFor = 0
        pending = { [weak self, weak d] in guard let s = self, let car = d else { return }; s.putAtStart(car); s.steady = 0; s.filming = true }
    }

    private func show(_ d: DriveMode, _ fps: Double) {
        let set = SLSettings.shared
        var v = SLSpeed.V(); let kmh: Double = d.car.speedKmh.isFinite ? abs(Double(d.car.speedKmh)) : 0
        // (a number changes only when the speed has really left it: held at 322 the last digit went to and fro ten times a second)
        let exact: Double = set.mph == 1 ? kmh * 0.621371 : kmh; let before: Int = speed.v.speed; v.speed = abs(exact - Double(before)) < 0.8 && kmh > 1 ? before : Int(exact.rounded())
        v.abs = absFor > 0; v.grip = gripFor > 0
        let g: Int = d.car.gear; v.gear = d.car.u < -0.3 ? "R" : (g == 0 ? "N" : String(max(1, g)))
        v.fps = set.fps == 1 || SL.askedFps ? Int(fps.rounded()) : 0
        if v != speed.v { speed.v = v }
        var c = SLClock.V()
        if SLFlow.lapsOn {
            c.time = SL.clock(finishing ? (times.last ?? lapClock) : lapClock, 1); let n: Int = times.count + 1
            let which: String = mode == .trial && SL.menu ? "LAP \(min(n, SLFlow.trialLaps)) OF \(SLFlow.trialLaps)" : "LAP \(n)"
            c.under = best.lap > 0 ? which + "   BEST " + SL.clock(best.lap, 2) : which
        } else { c.time = d.timerText.isEmpty ? "0:00.0" : d.timerText }
        c.apart = apartText; c.good = apartGood
        if c != clock.v { clock.v = c }
        let f: Double = Double(d.routeIndex - firstIndex) / Double(max(1, lastIndex - firstIndex)); let r: Double = (max(0, min(1, f)) * 250).rounded() / 250
        if r != place.along { place.along = r }
    }

    /// Twice or four times a second: is the car stuck, turned round, is the phone hot or its battery nearly empty? One line, not in the way.
    private func watch(_ d: DriveMode, _ battery: Float) {
        guard SL.menu, phase == .driving, !finishing else { return }
        let step: Double = 0.25; noticeFor -= step
        let yaw: Float = d.route.yaws[max(0, min(d.route.yaws.count - 1, d.routeIndex))]
        wrongFor = cos(d.car.yaw - yaw) < -0.2 ? wrongFor + step : 0
        stuckFor = running && abs(d.car.u) < 0.8 && (d.gas || d.car.throttle > 0.5) ? stuckFor + step : (abs(d.car.u) > 3 ? 0 : stuckFor)
        if wrongFor > 1.2 { put("Wrong way", "TURN ME ROUND"); noticeFor = 1; return }
        if stuckFor > 5 { put("Stuck?", "BACK ON THE ROAD"); noticeFor = 1; return }
        if stuckFor > 1.5 { put("Hold BRAKE to back up"); noticeFor = 2; return }
        if noticeFor <= 0, notice != nil { notice = nil }
        let heat: Int = ProcessInfo.processInfo.thermalState.rawValue
        if heat >= 2, said.insert("hot\(heat)").inserted { put(heat >= 3 ? "Your iPhone is very hot. Take a break and let it cool." : "Your iPhone is getting hot. A break keeps the game smooth."); noticeFor = 6; return }
        if battery >= 0, battery <= 0.1, said.insert("battery").inserted { put("Battery at \(Int((battery * 100).rounded())) percent"); noticeFor = 5; return }
        if ProcessInfo.processInfo.isLowPowerModeEnabled, said.insert("power").inserted { put("Low Power Mode is on: it holds the picture at 60 frames a second"); noticeFor = 6 }
    }
    private func put(_ text: String, _ action: String = "") { let n = SLNotice(text: text, action: action); if notice != n { notice = n } }

    // MARK: a game controller

    func watchPads() {
        if watching { return }; watching = true
        let c = NotificationCenter.default
        _ = c.addObserver(forName: .GCControllerDidConnect, object: nil, queue: .main) { [weak self] _ in self?.takePad() }
        _ = c.addObserver(forName: .GCControllerDidDisconnect, object: nil, queue: .main) { [weak self] _ in self?.takePad(); self?.pause() }
        takePad()
    }
    private func takePad() {
        let p = GCController.controllers().first { $0.extendedGamepad != nil }?.extendedGamepad
        if pad != (p != nil) { pad = p != nil }
        p?.buttonMenu.pressedChangedHandler = { [weak self] _, _, down in if down { self?.menuButton() } }
        p?.buttonA.pressedChangedHandler = { [weak self] _, _, down in if down { self?.primary() } }
        p?.buttonB.pressedChangedHandler = { [weak self] _, _, down in if down { self?.back() } }
    }
    /// For the pictures of the screens (SLShots): every screen filled with plain sample values, then all as it was.
    func pose(_ what: String) {
        phase = what == "title" ? .title : what == "pause" ? .paused : what == "results" ? .results : what == "count" ? .countdown : .driving
        ready = true; loaded = 1; showSettings = what == "settings"; if what == "settings" { phase = .paused }; count = what == "count" ? 3 : 0; hints = what == "hints"
        result = what == "results" ? SLResult(laps: [36.12, 31.44, 31.90], total: 99.46, top: 187, before: 31.86, totalBefore: 0) : nil
        flash = nil; notice = nil
    }
}

// The members used here are the classes' own; this file is joined with theirs into one (assemble_sources.py).
extension DriveSound { func level(_ v: Float) { engine.mainMixerNode.outputVolume = v } }
extension AliveSound { func level(_ v: Float) { engine.mainMixerNode.outputVolume = v } }
extension Playback { var roadLeft: Int { return allHeld ? quiet.operationCount : 0 }; var hasRing: Bool { return !ring.isEmpty } }
extension Alive { func level(_ v: Float) { sound?.level(v) }; func still() { sound?.still() } }
extension DriveHaptics { func hush() { if let r = rumble { try? r.stop(atTime: CHHapticTimeImmediate) }; rumble = nil; level = 0 } }

/// The game's few signals (the countdown, the line, a touch): short tones made once, no recordings.
enum SLBeep {
    private static var players: [String: AVAudioPlayer] = [:]
    private static func wave(_ notes: [Double], _ seconds: Double, _ loud: Double) -> Data {
        let rate = 22_050; let n: Int = Int(seconds * Double(rate)); var pcm = Data(capacity: n * 2 + 44)
        func put32(_ v: Int) { var x = UInt32(v).littleEndian; pcm.append(Data(bytes: &x, count: 4)) }
        func put16(_ v: Int) { var x = UInt16(v).littleEndian; pcm.append(Data(bytes: &x, count: 2)) }
        pcm.append(contentsOf: Array("RIFF".utf8)); put32(36 + n * 2); pcm.append(contentsOf: Array("WAVEfmt ".utf8)); put32(16); put16(1); put16(1); put32(rate); put32(rate * 2); put16(2); put16(16)
        pcm.append(contentsOf: Array("data".utf8)); put32(n * 2)
        for i in 0..<n {
            let t: Double = Double(i) / Double(rate); let each: Double = seconds / Double(notes.count); let k: Int = min(notes.count - 1, Int(t / each))
            let own: Double = t - Double(k) * each; let swell: Double = min(1, own / 0.006) * exp(-own * 9)
            let a: Double = 2 * Double.pi * notes[k] * t; let v: Double = (sin(a) + 0.25 * sin(2 * a)) * swell * loud
            var x = Int16(max(-1, min(1, v)) * 32_000).littleEndian; pcm.append(Data(bytes: &x, count: 2))
        }
        return pcm
    }
    private static func play(_ name: String, _ notes: [Double], _ seconds: Double, _ loud: Double) {
        guard SL.menu, SLSettings.shared.car > 0, !LaunchArgs.all.contains("-silent"), SoundParts.heard("beeps") else { return }
        SoundLog.shared.note("beep", Float(loud), name)
        if players[name] == nil { players[name] = try? AVAudioPlayer(data: wave(notes, seconds, loud)) }
        guard let p = players[name] else { return }
        p.volume = Float(SLSettings.shared.car) / 10; p.currentTime = 0; p.play()
    }
    static func count(_ go: Bool) { if go { play("go", [1046.5], 0.5, 0.5) } else { play("count", [523.25], 0.22, 0.5) } }
    static func line(_ best: Bool) { if best { play("best", [783.99, 987.77, 1318.5], 0.6, 0.4) } else { play("line", [783.99], 0.3, 0.35) } }
    static func tap() { play("tap", [1318.5], 0.06, 0.18) }
}

// MARK: - Steering by sliding a thumb or turning the phone

final class SLSteer {
    static let shared = SLSteer()
    /// Where the thumb is on the sliding pad: -1 (left) to 1 (right).
    var thumb: Float = 0
    private let motion = CMMotionManager(); private var now: Float = 0
    static let quick: Bool = DriveCar.feel("-feel-old")
    /// Steering for this frame, 1 full left to -1 full right (as DriveMode takes it).
    func step(_ dt: Float) -> Float {
        let s = SLSettings.shared; let flow = SLFlow.shared
        guard SL.hud, s.steer > 0, flow.phase == .driving || flow.phase == .countdown else {
            if motion.isDeviceMotionActive { motion.stopDeviceMotionUpdates() }; now = 0; return 0
        }
        var want: Float = 0
        if s.steer == 1 {
            if motion.isDeviceMotionActive { motion.stopDeviceMotionUpdates() }
            let x: Float = max(-1, min(1, thumb * s.steerScale)); want = x * (0.45 + 0.55 * abs(x))
        } else {
            if !motion.isDeviceMotionActive, motion.isDeviceMotionAvailable { motion.deviceMotionUpdateInterval = 1.0 / 60; motion.startDeviceMotionUpdates() }
            if let g = motion.deviceMotion?.gravity {
                // held across, gravity pulls along the phone's short side (x); which of the two ways up it is held gives the sign
                let side: Double = g.x < 0 ? 1 : -1
                let turn: Double = atan2(-g.y * side, max(0.2, abs(g.x)))
                let most: Double = 0.55 / Double(s.steerScale); let still: Double = 0.035          // (two degrees: a phone in two hands is never quite level, and the wheel is not to move by itself)
                let free: Double = abs(turn) < still ? 0 : (abs(turn) - still) * (turn < 0 ? -1 : 1)
                want = Float(max(-1, min(1, free / most)))
            }
        }
        // (the pad: the wheel is where the thumb is within three frames; let go, it runs back to the middle as a wheel does, in a fifth of a second. Until 25 December 18 both ways.)
        let byPad: Bool = s.steer == 1 && SLSteer.quick, outward: Bool = abs(want) > abs(now) || want * now < 0; let pace: Float = byPad ? (outward ? 45 : 20) : 18
        now += (want - now) * (1 - exp(-dt * pace)); if byPad, want == 0, abs(now) < 0.004 { now = 0 }
        return -now
    }
}

// MARK: - The dissolve: the last frame of one place over the first frames of the next

final class SLDissolve {
    static let shared = SLDissolve()
    /// near: the car is a few frames before the place where the kilometre begins again; every frame is kept. grab: keep the next frame and hold it.
    var near = false, grab = false
    private var kept: MTLTexture?, have = false, alpha: Float = 0, rate: Float = 3, held = false, pipe: MTLRenderPipelineState?, broken = false
    /// The screen's picture must be open for a copy (it is closed to all but the GPU otherwise: Game.draw).
    var open: Bool { return SL.dissolve && (near || grab) }
    private var tries = 0
    func begin(_ seconds: Float) { guard SL.dissolve, have else { return }; alpha = 1; rate = 1 / max(0.05, seconds); held = false; near = false }
    /// The new place is drawn: let the held picture go.
    func release() { if held { held = false; rate = 1 / 0.45 } }
    /// At the end of every frame, before it is shown: `t` is the finished picture.
    func finish(_ cb: MTLCommandBuffer, _ t: MTLTexture, dt: Float) {
        guard SL.hud, SL.dissolve, !broken else { grab = false; return }
        if alpha > 0 {
            if !held { alpha = max(0, alpha - rate * dt) }
            if alpha > 0 { draw(cb, t) } else { have = false }
        }
        if grab || (near && alpha <= 0) {
            if grab, t.isFramebufferOnly, tries < 12 { tries += 1; near = false; return }      // (opened a frame or two after it is asked for)
            tries = 0; copy(cb, t)
            if grab { grab = false; alpha = have ? 1 : 0; held = have }
        }
        near = false
    }
    /// Its picture is made while the game loads, off the main thread (its shader: prepare).
    func warm(_ device: MTLDevice, width: Int, height: Int, format: MTLPixelFormat) {
        guard SL.hud, SL.dissolve, kept == nil else { return }
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: max(1, width), height: max(1, height), mipmapped: false); d.storageMode = .private; d.usage = .shaderRead
            let picture: MTLTexture? = device.makeTexture(descriptor: d)
            DispatchQueue.main.async { guard let me = self else { return }; if me.kept == nil { me.kept = picture } }
        }
    }
    private func copy(_ cb: MTLCommandBuffer, _ t: MTLTexture) {
        guard !t.isFramebufferOnly else { return }
        if kept == nil || kept?.width != t.width || kept?.height != t.height || kept?.pixelFormat != t.pixelFormat {
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: t.pixelFormat, width: t.width, height: t.height, mipmapped: false)
            d.storageMode = .private; d.usage = .shaderRead; kept = t.device.makeTexture(descriptor: d)
        }
        guard let k = kept, let blit = cb.makeBlitCommandEncoder() else { return }
        blit.copy(from: t, to: k); blit.endEncoding(); have = true; boxThen = Playback.carBox
    }
    private func draw(_ cb: MTLCommandBuffer, _ t: MTLTexture) {
        guard have, let k = kept else { return }
        if made != t.pixelFormat { prepare(t.device, t.pixelFormat) }
        let p = MTLRenderPassDescriptor(); p.colorAttachments[0].texture = t; p.colorAttachments[0].loadAction = .load; p.colorAttachments[0].storeAction = .store
        guard let pi = pipe, let enc = cb.makeRenderCommandEncoder(descriptor: p) else { return }
        // The car stands a little elsewhere on the two pictures (the road climbs differently): the old picture is drawn so that its car lies over the new one,
        // or two number plates would show for a third of a second (seen on the film of 24 December). -no-dissolve-fit: without.
        var a: Float = alpha * alpha * (3 - 2 * alpha); let now: SIMD4<Float> = Playback.carBox; var fit: [SIMD4<Float>] = [SIMD4<Float>(0, 0, 1, 1), SIMD4<Float>(0, 0, 1, 1)]
        let wide0: Float = boxThen.z - boxThen.x, tall0: Float = boxThen.w - boxThen.y, wide1: Float = now.z - now.x, tall1: Float = now.w - now.y
        if SLDissolve.fits, wide0 > 0.05, wide1 > 0.05, tall0 > 0.05, tall1 > 0.05, abs(wide0 / wide1 - 1) < 0.12, abs(tall0 / tall1 - 1) < 0.2, abs(boxThen.x - now.x) < 0.08, abs(boxThen.y - now.y) < 0.12 { fit = [boxThen, now] }
        else if SLDissolve.fits, wide0 > 0.05 || wide1 > 0.05 { rate = max(rate, 10) }          // (the camera swings round the car as it crosses the line: two cars were seen, one through the other, for four tenths of a second, film of 24 December, 22:13: then the old picture goes in one tenth)
        enc.setRenderPipelineState(pi); enc.setFragmentTexture(k, index: 0); enc.setFragmentBytes(&a, length: 4, index: 0); enc.setFragmentBytes(&fit, length: 32, index: 1)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); enc.endEncoding()
    }
    private var made: MTLPixelFormat = .invalid, boxThen = SIMD4<Float>(0, 0, 0, 0); private static let fits: Bool = !LaunchArgs.all.contains("-no-dissolve-fit")
    /// Made while the game loads: made at the first lap line, it held the picture for a seventh of a second there.
    func prepare(_ device: MTLDevice, _ format: MTLPixelFormat) {
        guard SL.dissolve, !broken, made != format else { return }; SLHitch.note("dissolve's shader")
        do {
            let lib = try device.makeLibrary(source: SLDissolve.source, options: nil)
            let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: "sl_vert"); d.fragmentFunction = lib.makeFunction(name: "sl_frag")
            let c = d.colorAttachments[0]!; c.pixelFormat = format; c.isBlendingEnabled = true
            c.sourceRGBBlendFactor = .sourceAlpha; c.destinationRGBBlendFactor = .oneMinusSourceAlpha; c.sourceAlphaBlendFactor = .zero; c.destinationAlphaBlendFactor = .one
            pipe = try device.makeRenderPipelineState(descriptor: d); made = format
        } catch { broken = true; NSLog("CELLS SALTLINE dissolve %@", "\(error)") }
    }
    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct SLV { float4 position [[position]]; };
    vertex SLV sl_vert(uint vid [[vertex_id]]) { float2 p = float2(vid == 1 ? 3.0 : -1.0, vid == 2 ? 3.0 : -1.0); SLV o; o.position = float4(p, 0.0, 1.0); return o; }
    // fit: the car's box on the kept picture and on this one (0 to 1): inside it the kept picture is moved by what the car moved, less and less round it
    fragment half4 sl_frag(SLV in [[stage_in]], constant float &a [[buffer(0)]], constant float4 *fit [[buffer(1)]], texture2d<half> last [[texture(0)]]) {
        constexpr sampler smooth(filter::linear, address::clamp_to_edge);
        float2 p = in.position.xy / float2(last.get_width(), last.get_height()); float2 lo = fit[1].xy, size = fit[1].zw - lo;
        float2 was = fit[0].xy + (p - lo) / size * (fit[0].zw - fit[0].xy); float2 e = max(lo - p, p - fit[1].zw) / (size * 0.15);
        float w = 1.0 - smoothstep(0.0, 1.0, max(max(e.x, e.y), 0.0));
        return half4(last.sample(smooth, p + (was - p) * w).rgb, half(a)); }
    """
}

/// The picture on the screen, as a photo: into the phone's Photos (iOS asks once), or into the app's own folder where that is not allowed for.
final class SLPhoto: ObservableObject {
    static let shared = SLPhoto()
    @Published var said = ""; var want = false; private var number = 0
    /// At the end of a frame, before it is shown.
    func take(_ cb: MTLCommandBuffer, _ t: MTLTexture) {
        guard want, !t.isFramebufferOnly else { return }
        want = false; let w: Int = t.width, h: Int = t.height
        let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: t.pixelFormat, width: w, height: h, mipmapped: false); d.storageMode = .shared; d.usage = .shaderRead
        guard let copy = t.device.makeTexture(descriptor: d), let blit = cb.makeBlitCommandEncoder() else { return }
        blit.copy(from: t, to: copy); blit.endEncoding()
        cb.addCompletedHandler { [weak self] _ in
            var bytes = [UInt8](repeating: 0, count: w * h * 4)
            copy.getBytes(&bytes, bytesPerRow: w * 4, from: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0)
            let info = CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)
            guard let from = CGDataProvider(data: Data(bytes) as CFData), let img = CGImage(width: w, height: h, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: w * 4, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: info,
                                                                                            provider: from, decode: nil, shouldInterpolate: false, intent: .defaultIntent) else { return }
            let picture = UIImage(cgImage: img)
            DispatchQueue.main.async { self?.keep(picture) }
        }
    }
    private func keep(_ p: UIImage) {
        if Bundle.main.object(forInfoDictionaryKey: "NSPhotoLibraryAddUsageDescription") != nil { UIImageWriteToSavedPhotosAlbum(p, nil, nil, nil); said = "Saved to Photos" }
        else {
            number += 1; let to = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("photo-\(Int(Date().timeIntervalSince1970))-\(number).jpg")
            try? p.jpegData(compressionQuality: 0.95)?.write(to: to, options: .atomic); said = "Saved in SALTLINE's folder in Files"
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 2.5) { [weak self] in self?.said = "" }
    }
}

// MARK: - Shapes

/// A plate with cut corners (the lettering's own corner).
struct SLCut: Shape {
    var c: CGFloat = 12; var tl = true, tr = true, br = true, bl = true
    func path(in r: CGRect) -> Path {
        let a: CGFloat = tl ? c : 0, b: CGFloat = tr ? c : 0, d: CGFloat = br ? c : 0, e: CGFloat = bl ? c : 0
        var p = Path()
        p.move(to: CGPoint(x: r.minX + a, y: r.minY)); p.addLine(to: CGPoint(x: r.maxX - b, y: r.minY)); p.addLine(to: CGPoint(x: r.maxX, y: r.minY + b))
        p.addLine(to: CGPoint(x: r.maxX, y: r.maxY - d)); p.addLine(to: CGPoint(x: r.maxX - d, y: r.maxY)); p.addLine(to: CGPoint(x: r.minX + e, y: r.maxY))
        p.addLine(to: CGPoint(x: r.minX, y: r.maxY - e)); p.addLine(to: CGPoint(x: r.minX, y: r.minY + a)); p.closeSubpath()
        return p
    }
}

/// The game's own lettering: squared letters of one stroke with cut corners; the last E's middle bar runs on as the salt line (the horizon
/// behind the car). Drawn from the rectangle's top left, `tall` high; the line ends at `to` (points from the left; 0: no line).
struct SLWord: Shape {
    var tall: CGFloat = 44; var to: CGFloat = 0
    var animatableData: CGFloat { get { return to } set { to = newValue } }
    private static let wide: [Character: CGFloat] = ["S": 0.98, "A": 1.16, "L": 0.78, "T": 1.0, "I": 0, "N": 1.02, "E": 0.86]
    private static let closer: [String: CGFloat] = ["LT": -0.2, "TL": 0.02, "LI": -0.02]
    /// Where the lettering ends (without the line).
    static func width(_ tall: CGFloat) -> CGFloat {
        let t: CGFloat = tall * 0.15, h: CGFloat = tall - t; var x: CGFloat = 0, before = ""
        for ch in "SALTLINE" { x += (closer[before + String(ch)] ?? 0) * tall; x += (wide[ch] ?? 0) * h + t + 0.34 * tall; before = String(ch) }
        return x - 0.34 * tall
    }
    private func strokes(_ ch: Character, _ w: CGFloat, _ e: CGFloat) -> [[CGPoint]] {
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { return CGPoint(x: x, y: y) }
        let q: CGFloat = 0.3, z: CGFloat = 0.24
        switch ch {
        case "S": return [[p(w + e, 0), p(q, 0), p(0, z), p(0, 0.5), p(w, 0.5), p(w, 1 - z), p(w - q, 1), p(-e, 1)]]
        case "A": return [[p(0, 1 + e), p(0, q), p(q, 0), p(w - q, 0), p(w, q), p(w, 1 + e)], [p(0, 0.62), p(w, 0.62)]]
        case "L": return [[p(0, -e), p(0, 1), p(w + e, 1)]]
        case "T": return [[p(-e, 0), p(w + e, 0)], [p(w / 2, 0), p(w / 2, 1 + e)]]
        case "I": return [[p(0, -e), p(0, 1 + e)]]
        case "N": return [[p(0, 1 + e), p(0, 0), p(w - q, 0), p(w, q), p(w, 1 + e)]]
        default: return [[p(w + e, 0), p(0, 0), p(0, 1), p(w + e, 1)], [p(0, 0.5), p(w + e, 0.5)]]
        }
    }
    func path(in r: CGRect) -> Path {
        let t: CGFloat = tall * 0.15, k: CGFloat = t / 2, h: CGFloat = tall - t
        var line = Path(); var x: CGFloat = r.minX, before = ""
        for ch in "SALTLINE" {
            let w: CGFloat = SLWord.wide[ch] ?? 0; x += (SLWord.closer[before + String(ch)] ?? 0) * tall
            for s in strokes(ch, w, k / h) {
                for (i, q) in s.enumerated() {
                    let at = CGPoint(x: x + k + q.x * h, y: r.minY + k + q.y * h)
                    if i == 0 { line.move(to: at) } else { line.addLine(to: at) }
                }
            }
            x += w * h + t + 0.34 * tall; before = String(ch)
        }
        let end: CGFloat = x - 0.34 * tall
        if to > end { let y: CGFloat = r.minY + k + 0.5 * h; line.move(to: CGPoint(x: end - 1, y: y)); line.addLine(to: CGPoint(x: to, y: y)) }
        return line.strokedPath(StrokeStyle(lineWidth: t, lineCap: .butt, lineJoin: .miter, miterLimit: 4))
    }
}

/// A row of slanted dashes, as a road's broken line: `of` of them, the first `lit` bright.
struct SLDashes: Shape {
    var from: Int; var upTo: Int; var of: Int; var gap: CGFloat = 3; var lean: CGFloat = 3
    func path(in r: CGRect) -> Path {
        var p = Path(); let each: CGFloat = (r.width - lean + gap) / CGFloat(of)
        var i = from
        while i < upTo {
            let x: CGFloat = r.minX + CGFloat(i) * each, w: CGFloat = each - gap
            p.move(to: CGPoint(x: x + lean, y: r.minY)); p.addLine(to: CGPoint(x: x + lean + w, y: r.minY))
            p.addLine(to: CGPoint(x: x + w, y: r.maxY)); p.addLine(to: CGPoint(x: x, y: r.maxY)); p.closeSubpath(); i += 1
        }
        return p
    }
}
struct SLRoad: Shape {
    let points: [CGPoint]
    func path(in r: CGRect) -> Path {
        var p = Path()
        for (i, q) in points.enumerated() {
            let at = CGPoint(x: r.midX + (q.x - 0.5) * r.height, y: r.minY + q.y * r.height)
            if i == 0 { p.move(to: at) } else { p.addLine(to: at) }
        }
        return p
    }
}
struct SLChevron: Shape {
    var right: Bool
    func path(in r: CGRect) -> Path {
        var p = Path(); let tip: CGFloat = right ? r.maxX : r.minX, tail: CGFloat = right ? r.minX : r.maxX
        p.move(to: CGPoint(x: tail, y: r.minY)); p.addLine(to: CGPoint(x: tip, y: r.midY)); p.addLine(to: CGPoint(x: tail, y: r.maxY))
        return p
    }
}

// MARK: - The instruments

struct SLRevStrip: View {
    @ObservedObject var rev: SLRev
    var body: some View {
        let n: Int = rev.lit
        return ZStack {
            SLDashes(from: 0, upTo: 12, of: 12).fill(SL.line.opacity(0.2))
            SLDashes(from: 0, upTo: min(n, 8), of: 12).fill(SL.line)
            SLDashes(from: 8, upTo: max(8, min(n, 10)), of: 12).fill(SL.sea)
            SLDashes(from: 10, upTo: max(10, n), of: 12).fill(SL.lamp)
        }.frame(width: 146, height: 5)
    }
}
struct SLSpeedTab: View {
    @ObservedObject var speed: SLSpeed
    let rev: SLRev; let mph: Bool
    var body: some View {
        let v = speed.v
        return ZStack(alignment: .topLeading) {
            SLCut(c: 14, br: false, bl: false).fill(SL.ink.opacity(0.66))
            SLRevStrip(rev: rev).offset(x: 15, y: 9)
            Text(String(v.speed)).font(SL.font(37, .heavy)).foregroundColor(SL.line).lineLimit(1).minimumScaleFactor(0.7).frame(width: 90, height: 42, alignment: .trailing).offset(x: 4, y: 16)
            Text(mph ? "MPH" : "KM/H").font(SL.font(9, .bold)).foregroundColor(SL.line.opacity(0.8)).offset(x: 99, y: 41)
            HStack(spacing: 4) { lamp("ABS", v.abs); lamp("TC", v.grip) }.offset(x: 99, y: 27)
            Rectangle().fill(SL.line.opacity(0.25)).frame(width: 1, height: 28).offset(x: 137, y: 24)
            Text(v.gear).font(SL.font(24, .heavy)).foregroundColor(SL.line).frame(width: 34, height: 40).offset(x: 139, y: 17)
        }.frame(width: 176, height: 66)
            .accessibilityElement(children: .ignore).accessibilityLabel("\(v.speed) \(mph ? "miles" : "kilometres") per hour, gear \(v.gear)")
    }
}
/// A help's lamp: a small word that is hardly there, and lights while the help works.
private func lamp(_ word: String, _ on: Bool) -> some View { Text(word).font(SL.font(6.5, .heavy)).foregroundColor(on ? SL.lamp : SL.line.opacity(0.22)).fixedSize() }
struct SLFpsText: View {
    @ObservedObject var speed: SLSpeed
    var body: some View { Text(speed.v.fps > 0 ? "\(speed.v.fps) FPS" : "").font(SL.font(9, .semibold)).foregroundColor(SL.line.opacity(0.85)) }
}
struct SLClockTab: View {
    @ObservedObject var clock: SLClock
    var body: some View {
        let c = clock.v
        return VStack(spacing: 4) {
            VStack(spacing: 1) {
                Text(c.time).font(SL.font(24, .bold)).foregroundColor(SL.line).lineLimit(1).minimumScaleFactor(0.5)
                Text(c.under).font(SL.font(8.5, .semibold)).foregroundColor(SL.line.opacity(0.82)).lineLimit(1)
            }.frame(width: 196, height: 50).background(SLCut(c: 12, tl: false, tr: false).fill(SL.ink.opacity(0.62)))
            if !c.apart.isEmpty {
                Text(c.apart).font(SL.font(13, .bold)).foregroundColor(c.good ? SL.sea : SL.lamp).frame(width: 82, height: 22)
                    .background(SLCut(c: 6, tl: false, tr: false).fill(SL.ink.opacity(0.7)))
            }
        }
    }
}
struct SLMapTab: View {
    @ObservedObject var place: SLPlace
    var body: some View {
        let tall: CGFloat = 88
        let done: [CGPoint] = Array(place.road.prefix(1 + Int(place.along * Double(max(0, place.road.count - 1)))))
        let at: CGPoint = place.at(place.along)
        return ZStack(alignment: .topLeading) {
            SLCut(c: 12, tl: false, tr: false).fill(SL.ink.opacity(0.55))
            SLRoad(points: place.road).stroke(SL.line.opacity(0.38), style: StrokeStyle(lineWidth: 3, lineCap: .round, lineJoin: .round)).frame(width: 60, height: tall).offset(y: 14)
            SLRoad(points: done + [at]).stroke(SL.line, style: StrokeStyle(lineWidth: 3, lineCap: .round, lineJoin: .round)).frame(width: 60, height: tall).offset(y: 14)
            ForEach(0..<4, id: \.self) { k in tick(Double(k) / 3, tall) }
            Circle().fill(SL.sea).overlay(Circle().stroke(SL.line, lineWidth: 1.6)).frame(width: 10, height: 10)
                .position(x: 30 + (at.x - 0.5) * tall, y: 14 + at.y * tall)
        }.frame(width: 60, height: 116).accessibilityHidden(true)
    }
    private func tick(_ f: Double, _ tall: CGFloat) -> some View {
        let p: CGPoint = place.at(f); let ends: Bool = f < 0.01 || f > 0.99
        return Rectangle().fill(SL.line.opacity(ends ? 1 : 0.7)).frame(width: ends ? 14 : 9, height: 1.5).position(x: 30 + (p.x - 0.5) * tall, y: 14 + p.y * tall)
    }
}

// MARK: - The controls

/// One key's look: ink inside, a white edge; pressed, it fills with light.
struct SLKey<Inside: View>: View {
    var w: CGFloat; var h: CGFloat; var cut: SLCut; var down: Bool; var k: Double; @ViewBuilder var inside: () -> Inside
    var body: some View {
        ZStack {
            cut.fill(down ? SL.line.opacity(0.42) : SL.ink.opacity(min(0.8, 0.3 * k)))
            cut.stroke(SL.line.opacity(down ? 1 : min(1, 0.55 * k)), lineWidth: 1.5)
            inside()
        }.frame(width: w, height: h).scaleEffect(down && !SLPlaceOf.old ? 0.95 : 1)
    }
}
/// Where the buttons are and how large (points; the screen is 956 x 440 of them, one is a sixth of a millimetre). Two hands hold the phone, the thumbs lie 15 to 25 mm in from its ends and as far up:
/// until 25 December the arrows' middle was 10 mm above the edge, where a thumb has to be bent, and beside the home bar. What answers to a thumb reaches from there to the screen's edges.
enum SLPlaceOf {
    static let old: Bool = LaunchArgs.all.contains("-old-touch")
    static let arrow: CGSize = old ? CGSize(width: 80, height: 78) : CGSize(width: 88, height: 88), gas: CGSize = old ? CGSize(width: 80, height: 124) : CGSize(width: 88, height: 138), brake: CGSize = old ? CGSize(width: 76, height: 78) : CGSize(width: 88, height: 92)
    /// How far the arrows and the pedals stand above the screen's lower edge.
    static let arrowsUp: CGFloat = old ? 24 : 54, pedalsUp: CGFloat = old ? 24 : 40
    /// How far beyond the drawn buttons a touch still counts: upward, inward; outward it is all there is.
    static let above: CGFloat = 36, inward: CGFloat = 30
}
/// Left and right: one touch piece over both (DriveKeys), so a thumb may roll from one to the other without letting go.
struct SLArrows: View {
    let game: Game; let k: Double; let z: CGFloat; let touch: Bool; var reach = EdgeInsets()
    @State private var left = false; @State private var right = false
    var body: some View {
        let w: CGFloat = SLPlaceOf.arrow.width * z, h: CGFloat = SLPlaceOf.arrow.height * z; let at: CGFloat = reach.leading + w + 3, line: CGFloat? = SLPlaceOf.old ? nil : at
        return HStack(spacing: 6) {
            SLKey(w: w, h: h, cut: SLCut(c: 14 * z, tr: false, br: false), down: left, k: k) { mark(false) }
            SLKey(w: w, h: h, cut: SLCut(c: 14 * z, tl: false, bl: false), down: right, k: k) { mark(true) }
        }.accessibilityHidden(true)
            .overlay { if touch { DriveKeysView(game: game, names: ["LEFT", "RIGHT"], middle: line) { l, r in if l != left { left = l }; if r != right { right = r } }.padding(reach.outside).accessibilityElement().accessibilityLabel("Steering arrows, left and right").accessibilityAddTraits(.allowsDirectInteraction) } }
            .onDisappear { game.pedal("LEFT", false); game.pedal("RIGHT", false) }
    }
    private func mark(_ toRight: Bool) -> some View {
        SLChevron(right: toRight).stroke(SL.line.opacity(min(1, 0.95 * k)), style: StrokeStyle(lineWidth: 5 * z, lineCap: .butt, lineJoin: .miter)).frame(width: 14 * z, height: 28 * z)
    }
}
/// A pad the thumb slides on: the further from where it was put down, the more the wheels turn.
struct SLSlide: View {
    let k: Double; let z: CGFloat; var touch: Bool = true
    @GestureState private var dragged: CGFloat? = nil
    @State private var under: CGFloat? = nil
    private var at: CGFloat? { return SLSteer.quick ? under : dragged }
    var body: some View {
        if SLSteer.quick {
            pad.overlay { if touch { SLSlideTouch(reach: 62 * z) { x in under = x }.accessibilityElement().accessibilityLabel("Steering pad, slide left or right").accessibilityAddTraits(.allowsDirectInteraction) } }
                .onDisappear { SLSteer.shared.thumb = 0 }.padding(-18)
        } else { slow }
    }
    private var pad: some View {
        let w: CGFloat = 170 * z, h: CGFloat = 70 * z; let knob: CGFloat = (at ?? 0) * (w / 2 - 34 * z)
        return ZStack {
            SLKey(w: w, h: h, cut: SLCut(c: 14 * z), down: false, k: k) {
                HStack {
                    SLChevron(right: false).stroke(SL.line.opacity(0.6 * k), lineWidth: 3).frame(width: 8 * z, height: 16 * z); Spacer()
                    SLChevron(right: true).stroke(SL.line.opacity(0.6 * k), lineWidth: 3).frame(width: 8 * z, height: 16 * z)
                }.padding(.horizontal, 14 * z)
            }
            SLKey(w: 54 * z, h: h - 12, cut: SLCut(c: 10 * z), down: at != nil, k: k * 1.4) { Rectangle().fill(SL.line).frame(width: 3, height: 24 * z) }.offset(x: knob)
        }.padding(18).contentShape(Rectangle())
    }
    /// As it was until 25 December (-feel-old): the thumb's place came by way of the screen's own next drawing, a frame later.
    private var slow: some View {
        pad.gesture(DragGesture(minimumDistance: 0).updating($dragged) { v, s, _ in s = max(-1, min(1, v.translation.width / (62 * z))) })
            .onChange(of: dragged) { _, now in SLSteer.shared.thumb = Float(now ?? 0) }
            .onDisappear { SLSteer.shared.thumb = 0 }
            .accessibilityElement().accessibilityLabel("Steering pad, slide left or right").accessibilityAddTraits(.allowsDirectInteraction)
            .padding(-18)
    }
}
/// The pad's own touch piece: where the thumb is goes to the wheel in the touch itself, and the next frame drives by it.
final class SLSlideView: UIView {
    var reach: CGFloat = 62; var shown: ((CGFloat?) -> Void)?; private var finger: UITouch?; private var from: CGFloat = 0
    override init(frame: CGRect) { super.init(frame: frame); isMultipleTouchEnabled = false; backgroundColor = .clear }
    required init?(coder: NSCoder) { super.init(coder: coder) }
    private func put(_ x: CGFloat?) { SLSteer.shared.thumb = Float(x ?? 0); shown?(x) }
    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) { guard finger == nil, let t = touches.first else { return }; finger = t; from = t.location(in: self).x; put(0) }
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard let t = finger, touches.contains(t) else { return }
        let gone: CGFloat = t.location(in: self).x - from; put(max(-1, min(1, gone / max(1, reach))))
    }
    private func done(_ touches: Set<UITouch>) { guard let t = finger, touches.contains(t) else { return }; finger = nil; put(nil) }
    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) { done(touches) }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) { done(touches) }
}
struct SLSlideTouch: UIViewRepresentable {
    let reach: CGFloat; let shown: (CGFloat?) -> Void
    func makeUIView(context: Context) -> SLSlideView { let v = SLSlideView(frame: .zero); v.reach = reach; v.shown = shown; return v }
    func updateUIView(_ v: SLSlideView, context: Context) { v.reach = reach; v.shown = shown }
}
/// Brake and throttle, under one touch piece (DriveKeys). first: the one on the left ("BRAKE", or "GAS" when the pedals are on the left side).
struct SLPedals: View {
    let game: Game; let gasFirst: Bool; let k: Double; let z: CGFloat; let touch: Bool; var reach = EdgeInsets()
    @State private var one = false; @State private var two = false
    private var line: CGFloat? { if SLPlaceOf.old { return nil }; let first: CGFloat = gasFirst ? SLPlaceOf.gas.width : SLPlaceOf.brake.width; return reach.leading + (first + 4) * z }          // (where the one ends and the other begins)
    var body: some View {
        HStack(alignment: .bottom, spacing: 8 * z) {
            if gasFirst { gas(one); brake(two) } else { brake(one); gas(two) }
        }.accessibilityHidden(true)
            .overlay { if touch { DriveKeysView(game: game, names: gasFirst ? ["GAS", "BRAKE"] : ["BRAKE", "GAS"], middle: line) { a, b in if a != one { one = a }; if b != two { two = b } }.padding(reach.outside).accessibilityElement().accessibilityLabel(gasFirst ? "Throttle on the left, brake on the right" : "Brake on the left, throttle on the right").accessibilityAddTraits(.allowsDirectInteraction) } }
            .onDisappear { game.pedal("GAS", false); game.pedal("BRAKE", false) }
    }
    private func gas(_ down: Bool) -> some View { pedal("GAS", SLPlaceOf.gas.width, SLPlaceOf.gas.height, 6, down) }
    private func brake(_ down: Bool) -> some View { pedal("BRAKE", SLPlaceOf.brake.width, SLPlaceOf.brake.height, 3, down) }
    private func pedal(_ name: String, _ w: CGFloat, _ h: CGFloat, _ bars: Int, _ down: Bool) -> some View {
        SLKey(w: w * z, h: h * z, cut: SLCut(c: 14 * z), down: down, k: k) {
            VStack(spacing: 10 * z) {
                VStack(spacing: 4.5 * z) { ForEach(0..<bars, id: \.self) { _ in Rectangle().fill(SL.line.opacity(min(1, 0.95 * k))).frame(width: 31 * z, height: 3.5 * z) } }
                Text(name).font(SL.font(9 * z, .bold)).foregroundColor(SL.line.opacity(min(1, 0.95 * k)))
            }
        }
    }
}

private extension EdgeInsets { var outside: EdgeInsets { return EdgeInsets(top: -top, leading: -leading, bottom: -bottom, trailing: -trailing) } }
/// Everything on the glass while driving. size: the whole screen; edge: what the phone's corners and island take.
struct SLHud: View {
    @ObservedObject var flow: SLFlow; @ObservedObject var set: SLSettings; let game: Game; let size: CGSize; let edge: EdgeInsets; var touch = true
    private var side: CGFloat { return max(20, max(edge.leading, edge.trailing)) }
    var body: some View {
        let z: CGFloat = set.scale, k: Double = set.strongness, steerLow: CGFloat = size.height - SLPlaceOf.arrowsUp, pedalLow: CGFloat = size.height - SLPlaceOf.pedalsUp
        let both: CGFloat = SLPlaceOf.gas.width + SLPlaceOf.brake.width + 8; let steerWide: CGFloat = SLPlaceOf.arrow.width * 2 * z + 6, pedalWide: CGFloat = both * z
        let left: Bool = set.pedalsLeft == 1, old: Bool = SLPlaceOf.old, up: CGFloat = old ? 0 : SLPlaceOf.above, on: CGFloat = old ? 0 : SLPlaceOf.inward, out: CGFloat = old ? 0 : side
        let a: CGFloat = left ? on : out, b: CGFloat = left ? out : on, under1: CGFloat = old ? 0 : SLPlaceOf.arrowsUp, under2: CGFloat = old ? 0 : SLPlaceOf.pedalsUp
        let steerReach: EdgeInsets = EdgeInsets(top: up, leading: a, bottom: under1, trailing: b), pedalReach: EdgeInsets = EdgeInsets(top: up, leading: b, bottom: under2, trailing: a)
        let steerY: CGFloat = steerLow - SLPlaceOf.arrow.height * z, slideY: CGFloat = steerLow - 74 * z, pedalY: CGFloat = pedalLow - SLPlaceOf.gas.height * z
        let steerX: CGFloat = set.pedalsLeft == 1 ? size.width - side - steerWide : side
        let pedalX: CGFloat = set.pedalsLeft == 1 ? side : size.width - side - pedalWide
        let larger: Bool = z > 1.01; let gap: CGFloat = old ? (larger ? 10 : 20) : (larger ? 3 : 8); let speedX: CGFloat = side + max(steerWide, pedalWide) + gap          // (it ends before the car's left side begins)
        return ZStack(alignment: .topLeading) {
            SLMapTab(place: flow.place).offset(x: side).allowsHitTesting(false)
            SLClockTab(clock: flow.clock).frame(width: size.width).allowsHitTesting(false)
            SLSpeedTab(speed: flow.speed, rev: flow.rev, mph: set.mph == 1).offset(x: speedX, y: size.height - 66).allowsHitTesting(false)
            SLFpsText(speed: flow.speed).offset(x: side + 70, y: 8).allowsHitTesting(false)
            pauseKey.offset(x: size.width - side - 52, y: 0)
            if !flow.pad {
                if set.steer == 0 { SLArrows(game: game, k: k, z: z, touch: touch, reach: steerReach).offset(x: steerX, y: steerY) }
                else if set.steer == 1 { SLSlide(k: k, z: z, touch: touch).offset(x: steerX, y: slideY) }
                SLPedals(game: game, gasFirst: set.pedalsLeft == 1, k: k, z: z, touch: touch, reach: pedalReach).offset(x: pedalX, y: pedalY)
            }
            SLMessages(flow: flow, size: size, side: side)
        }.frame(width: size.width, height: size.height, alignment: .topLeading)
    }
    private var pauseKey: some View {
        Button { flow.pause() } label: {
            ZStack(alignment: .top) {
                Rectangle().fill(Color.white.opacity(0.001)).frame(width: 60, height: 60)
                SLCut(c: 10, tl: false, tr: false).fill(SL.ink.opacity(0.55)).frame(width: 44, height: 44)
                HStack(spacing: 7) { Rectangle().fill(SL.line).frame(width: 4, height: 16); Rectangle().fill(SL.line).frame(width: 4, height: 16) }.padding(.top, 14)
            }
        }.buttonStyle(SLPress()).accessibilityLabel("Pause")
    }
}

/// What the game says while driving: the lap just driven, the countdown, one line of advice, the first-time hints.
struct SLMessages: View {
    @ObservedObject var flow: SLFlow; let size: CGSize; let side: CGFloat
    var body: some View {
        ZStack(alignment: .topLeading) {
            if flow.phase == .countdown, flow.count > 0 { countdown.frame(width: size.width).offset(y: size.height * 0.27) }
            if let f = flow.flash { banner(f).frame(width: size.width).offset(y: 84).transition(.opacity) }
            if let n = flow.notice { advice(n).frame(width: size.width).offset(y: flow.flash == nil ? 88 : 150) }
            if flow.hints { hints }
        }.animation(.easeOut(duration: 0.18), value: flow.flash)
    }
    private var countdown: some View {
        VStack(spacing: 8) {
            Text(String(flow.count)).font(SL.font(52, .heavy)).foregroundColor(SL.line)
            ZStack {
                SLDashes(from: 0, upTo: 3, of: 3, gap: 5, lean: 4).fill(SL.line.opacity(0.22))
                SLDashes(from: 0, upTo: 4 - flow.count, of: 3, gap: 5, lean: 4).fill(SL.lamp)
            }.frame(width: 130, height: 8)
        }.frame(width: 172, height: 98).background(SLCut(c: 16).fill(SL.ink.opacity(0.66))).allowsHitTesting(false)
    }
    private func banner(_ f: SLFlash) -> some View {
        VStack(spacing: 2) {
            Text(f.title).font(SL.font(f.under.isEmpty ? 34 : 28, .heavy)).foregroundColor(f.good ? SL.sea : SL.line)
            if !f.under.isEmpty { Text(f.under).font(SL.font(11, .bold)).foregroundColor(SL.line.opacity(0.9)) }
        }.padding(.horizontal, 24).padding(.vertical, 8).background(SLCut(c: 12).fill(SL.ink.opacity(0.7))).allowsHitTesting(false)
    }
    private func advice(_ n: SLNotice) -> some View {
        HStack(spacing: 14) {
            Text(n.text).font(SL.font(12, .semibold)).foregroundColor(SL.line)
            if !n.action.isEmpty {
                Button { flow.backOnRoad() } label: {
                    Text(n.action).font(SL.font(12, .heavy)).foregroundColor(SL.ink).padding(.horizontal, 14).frame(height: 36).background(SLCut(c: 8, tr: false, bl: false).fill(SL.line))
                }.buttonStyle(SLPress())
            }
        }.padding(.horizontal, 16).padding(.vertical, 8).background(SLCut(c: 10).fill(SL.ink.opacity(0.74)))
    }
    private var hints: some View {
        let left: Bool = SLSettings.shared.pedalsLeft == 1; let way: Int = SLSettings.shared.steer
        let arrowText: String = SLSettings.shared.help == 0 ? "Hold to move across the road" : "Hold to steer"; let steerText: String = [arrowText, "Slide to steer", "Turn the phone to steer"][max(0, min(2, way))]
        let z: CGFloat = SLSettings.shared.scale, arrowTall: CGFloat = SLPlaceOf.arrow.height * z, gasTall: CGFloat = SLPlaceOf.gas.height * z; let y1: CGFloat = size.height - SLPlaceOf.arrowsUp - arrowTall - 44, y2: CGFloat = size.height - SLPlaceOf.pedalsUp - gasTall - 38
        return ZStack(alignment: .topLeading) {
            tip(steerText).frame(width: size.width - side * 2, alignment: left ? .trailing : .leading).offset(x: side, y: y1)
            tip("Brake, then reverse").frame(width: size.width - side * 2, alignment: left ? .leading : .trailing).offset(x: side, y: y2)
            tip("Drag the open picture to look round the car").frame(width: size.width).offset(y: 92)
        }.allowsHitTesting(false)
    }
    private func tip(_ t: String) -> some View {
        Text(t).font(SL.font(11.5, .semibold)).foregroundColor(SL.ink).padding(.horizontal, 12).frame(height: 28).background(SLCut(c: 7, tr: false, bl: false).fill(SL.line.opacity(0.94)))
    }
}

// MARK: - The menus

struct SLPress: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View { configuration.label.opacity(configuration.isPressed ? 0.6 : 1).scaleEffect(configuration.isPressed ? 0.97 : 1) }
}
struct SLButton: View {
    let title: String; var under = ""; var main = false; var w: CGFloat = 240; var h: CGFloat = 50; let act: () -> Void
    var body: some View {
        let cut = SLCut(c: 12, tr: false, bl: false)
        return Button(action: act) {
            ZStack(alignment: .leading) {
                if main { cut.fill(SL.line) } else { cut.fill(SL.ink.opacity(0.45)); cut.stroke(SL.line.opacity(0.45), lineWidth: 1.2) }
                VStack(alignment: .leading, spacing: 2) {
                    Text(title).font(SL.font(main ? 18 : 15, .heavy)).foregroundColor(main ? SL.ink : SL.line)
                    if !under.isEmpty { Text(under).font(SL.font(10.5, .semibold)).foregroundColor((main ? SL.ink : SL.line).opacity(0.75)) }
                }.padding(.leading, 18)
            }.frame(width: w, height: h).contentShape(Rectangle())
        }.buttonStyle(SLPress())
    }
}
/// The start screen: a cloud picture of the car on the coast; the name, whose line is the sea's horizon and fills as the coast loads.
struct SLTitle: View {
    @ObservedObject var flow: SLFlow; let size: CGSize; let side: CGFloat
    private static func art(_ name: String) -> UIImage? {
        guard let data = Bundle.main.url(forResource: "Data", withExtension: nil) else { return nil }
        return UIImage(contentsOfFile: data.appendingPathComponent("games/art/" + name).path)
    }
    /// The cloud's picture (2868 x 1320; its horizon at row 569), and from it alone what stands before the horizon (palms, a pole, the car's wing;
    /// from column 1368, rows 547 to 591): laid over the line, so that the line runs behind them as the sea does.
    private let twice = Timer.publish(every: 0.5, on: .main, in: .common).autoconnect()
    static let picture: UIImage? = art("title.jpg"), front: UIImage? = art("title-front.png")
    var body: some View {
        let tall: CGFloat = 44; let end: CGFloat = SLWord.width(tall); let room: CGFloat = size.width - side - 4 - end
        let line: CGFloat = end + room * CGFloat(flow.loaded)
        // the picture fills the screen; where its horizon comes to lie
        let zoom: CGFloat = max(size.width / 2868, size.height / 1320); let ox: CGFloat = (size.width - 2868 * zoom) / 2, oy: CGFloat = (size.height - 1320 * zoom) / 2
        let sea: CGFloat = oy + 569 * zoom
        return ZStack(alignment: .topLeading) {
            SL.ink
            if let p = SLTitle.picture { Image(uiImage: p).resizable().scaledToFill().frame(width: size.width, height: size.height).clipped() }
            SL.shade([(0.82, 0), (0.62, 0.28), (0.3, 0.46), (0, 0.62)])
            SLWord(tall: tall, to: line).fill(SL.line).frame(width: size.width, height: tall).offset(x: side + 4, y: sea - tall / 2)
                .animation(.easeOut(duration: 0.9), value: flow.loaded).accessibilityElement().accessibilityLabel("SALTLINE")
            if let f = SLTitle.front { Image(uiImage: f).resizable().frame(width: 1500 * zoom, height: 44 * zoom).offset(x: ox + 1368 * zoom, y: oy + 547 * zoom).accessibilityHidden(true) }
            if flow.ready { menu.offset(x: side + 4, y: sea + 44).transition(.opacity) }
            else { Text(flow.trouble.isEmpty ? "Loading the coast" : flow.trouble).font(SL.font(11, .semibold)).foregroundColor(SL.line.opacity(0.92)).offset(x: side + 4, y: sea + 48) }
        }.frame(width: size.width, height: size.height).contentShape(Rectangle()).animation(.easeOut(duration: 0.35), value: flow.ready).onReceive(twice) { _ in flow.road() }
    }
    private var menu: some View {
        let under: String = flow.best.lap > 0 ? "\(SLFlow.trialLaps) laps, best lap " + SL.clock(flow.best.lap, 2) : "\(SLFlow.trialLaps) laps against the clock"
        return VStack(alignment: .leading, spacing: 8) {
            SLButton(title: "TIME TRIAL", under: under, main: true, h: 58) { flow.start(.trial) }
            SLButton(title: "FREE DRIVE", h: 48) { flow.start(.free) }
            SLButton(title: "SETTINGS", h: 48) { flow.showSettings = true; SLBeep.tap() }
        }
    }
}
struct SLHeading: View {
    let text: String; var colour: Color = SL.line; var w: CGFloat = 240
    var body: some View { VStack(alignment: .leading, spacing: 10) { Text(text).font(SL.font(29, .heavy)).foregroundColor(colour).fixedSize(); Rectangle().fill(SL.line).frame(width: w, height: 3) } }
}
struct SLPause: View {
    @ObservedObject var home = SLHome.shared; @ObservedObject var flow: SLFlow; @ObservedObject var clock: SLClock; let game: Game; let size: CGSize; let side: CGFloat
    var body: some View {
        ZStack(alignment: .topLeading) {
            SL.shade([(0.88, 0), (0.64, 0.34), (0.12, 0.7)])
            VStack(alignment: .leading, spacing: 10) {
                SLHeading(text: "PAUSED").padding(.bottom, 8)
                SLButton(title: "RESUME", main: true, h: 58) { flow.resume() }
                SLButton(title: "RESTART") { flow.restart() }
                SLButton(title: "SETTINGS", under: SLSettings.shared.helpShort) { flow.showSettings = true; SLBeep.tap() }
                SLButton(title: "PHOTO") { flow.photo() }
                HStack(spacing: 10) {
                    SLButton(title: "START SCREEN") { flow.toTitle() }
                    if game.onExit != nil { SLButton(title: "LIBRARY", w: 150) { game.exit() } } else if home.fromHallow { SLButton(title: "LIBRARY", w: 150) { home.leave() } }
                }
            }.offset(x: side + 4, y: 34)
            VStack(alignment: .trailing, spacing: 4) {
                Text(clock.v.under).font(SL.font(11, .bold)).foregroundColor(SL.line.opacity(0.85))
                Text(clock.v.time).font(SL.font(28, .heavy)).foregroundColor(SL.line)
            }.padding(.horizontal, 16).padding(.vertical, 10).background(SLCut(c: 12).fill(SL.ink.opacity(0.6))).frame(width: size.width - side * 2, alignment: .trailing).offset(x: side, y: 34)
        }.frame(width: size.width, height: size.height).contentShape(Rectangle())
    }
}
struct SLPhotoScreen: View {
    @ObservedObject var flow: SLFlow; @ObservedObject var photo: SLPhoto; let size: CGSize; let side: CGFloat
    var body: some View {
        ZStack(alignment: .topLeading) {
            HStack(spacing: 10) {
                SLButton(title: "SAVE", main: true, w: 104, h: 46) { photo.want = true }
                SLButton(title: "DONE", w: 104, h: 46) { flow.endPhoto() }
            }.frame(width: size.width - side * 2, alignment: .trailing).offset(x: side, y: 18)
            Text(photo.said.isEmpty ? "Drag to turn the camera round the car" : photo.said).font(SL.font(11.5, .semibold)).foregroundColor(SL.line).padding(.horizontal, 14).frame(height: 30)
                .background(SLCut(c: 7, tr: false, bl: false).fill(SL.ink.opacity(0.62))).offset(x: side + 4, y: 26).allowsHitTesting(false)
        }.frame(width: size.width, height: size.height, alignment: .topLeading)
    }
}
struct SLResults: View {
    @ObservedObject var flow: SLFlow; let r: SLResult; let mph: Bool; let size: CGSize; let side: CGFloat
    var body: some View {
        let title: String = r.newLap ? "NEW BEST LAP" : (r.newTotal ? "NEW BEST TIME" : "FINISH")
        let good: Bool = r.newLap || r.newTotal
        return ZStack(alignment: .topLeading) {
            SL.shade([(0.9, 0), (0.76, 0.5), (0.35, 1)])
            VStack(alignment: .leading, spacing: 0) {
                SLHeading(text: title, colour: good ? SL.sea : SL.line, w: 560).padding(.bottom, 14)
                ForEach(r.laps.indices, id: \.self) { i in row(i) }
                HStack(spacing: 44) {
                    fact(r.laps.count == 3 ? "ALL THREE" : "TOGETHER", SL.clock(r.total, 2), r.newTotal)
                    fact("TOP SPEED", "\(Int((mph ? r.top * 0.621371 : r.top).rounded())) " + (mph ? "mph" : "km/h"), false)
                    if r.before > 0 { fact("BEST LAP BEFORE", SL.clock(r.before, 2), false) }
                }.padding(.top, 16).padding(.bottom, 22)
                HStack(spacing: 12) {
                    SLButton(title: "DRIVE AGAIN", main: true, h: 56) { flow.restart() }
                    SLButton(title: "START SCREEN", w: 210, h: 56) { flow.toTitle() }
                }
            }.offset(x: side + 4, y: 34)
        }.frame(width: size.width, height: size.height).contentShape(Rectangle())
    }
    private func row(_ i: Int) -> some View {
        let t: Double = r.laps[i], isBest: Bool = t == r.best; let colour: Color = isBest && r.newLap ? SL.sea : SL.line
        let note: String = isBest ? "BEST" : SL.apart(t - r.best)
        return HStack(alignment: .firstTextBaseline, spacing: 0) {
            Text("LAP \(i + 1)").font(SL.font(12, .bold)).foregroundColor(SL.line.opacity(0.78)).frame(width: 92, alignment: .leading)
            Text(SL.clock(t, 2)).font(SL.font(25, .heavy)).foregroundColor(colour).frame(width: 170, alignment: .leading)
            Text(note).font(SL.font(13, .bold)).foregroundColor(isBest ? colour : SL.line.opacity(0.78))
        }.frame(height: 40)
    }
    private func fact(_ name: String, _ v: String, _ good: Bool) -> some View {
        VStack(alignment: .leading, spacing: 4) { Text(name).font(SL.font(10.5, .bold)).foregroundColor(SL.line.opacity(0.78)); Text(v).font(SL.font(22, .heavy)).foregroundColor(good ? SL.sea : SL.line) }
    }
}

/// Eleven steps, set by touching or sliding along the dashes.
struct SLSteps: View {
    @Binding var v: Int; let name: String
    var body: some View {
        let w: CGFloat = 200
        return ZStack(alignment: .leading) {
            SLDashes(from: 0, upTo: 10, of: 10, gap: 4, lean: 4).fill(SL.line.opacity(0.22))
            SLDashes(from: 0, upTo: v, of: 10, gap: 4, lean: 4).fill(SL.line)
        }.frame(width: w, height: 18).padding(.vertical, 11).contentShape(Rectangle())
            .gesture(DragGesture(minimumDistance: 0).onChanged { g in let n: Int = max(0, min(10, Int((g.location.x / w * 10 + 0.6).rounded(.down)))); if n != v { v = n } })
            .accessibilityElement().accessibilityLabel(name).accessibilityValue("\(v) of 10")
            .accessibilityAdjustableAction { d in if d == .increment { v = min(10, v + 1) } else if d == .decrement { v = max(0, v - 1) } }
    }
}
struct SLChoice: View {
    @Binding var v: Int; let names: [String]
    var body: some View {
        HStack(spacing: 4) { ForEach(names.indices, id: \.self) { i in one(i) } }.frame(width: 204)
    }
    private func one(_ i: Int) -> some View {
        let on: Bool = i == v; let cut = SLCut(c: 6, tr: false, bl: false)
        return Button { v = i; SLBeep.tap() } label: {
            ZStack { cut.fill(on ? SL.line : SL.ink.opacity(0.5)); cut.stroke(SL.line.opacity(on ? 1 : 0.35), lineWidth: 1); Text(names[i]).font(SL.font(10.5, .bold)).foregroundColor(on ? SL.ink : SL.line) }
                .frame(height: 30).padding(.vertical, 6).contentShape(Rectangle())
        }.buttonStyle(SLPress()).accessibilityAddTraits(on ? .isSelected : [])
    }
}
struct SLSettingsScreen: View {
    @ObservedObject var flow: SLFlow; @ObservedObject var set: SLSettings; let size: CGSize; let side: CGFloat
    @State private var sure = false
    var body: some View {
        let w: CGFloat = size.width - side * 2 - 8
        return ZStack(alignment: .topLeading) {
            SL.ink.opacity(0.95)
            VStack(alignment: .leading, spacing: 8) {
                HStack(alignment: .bottom) {
                    Text("SETTINGS").font(SL.font(24, .heavy)).foregroundColor(SL.line); Spacer()
                    SLButton(title: "DONE", main: true, w: 112, h: 44) { flow.showSettings = false; SLBeep.tap() }
                }
                Rectangle().fill(SL.line).frame(height: 3).padding(.bottom, 2)
                HStack(alignment: .top, spacing: 0) { left.frame(width: 404); Spacer(); right.frame(width: 394) }
            }.frame(width: w).offset(x: side + 4, y: 16)
        }.frame(width: size.width, height: size.height).contentShape(Rectangle())
    }
    private func row<C: View>(_ name: String, @ViewBuilder _ control: () -> C) -> some View {
        HStack { Text(name).font(SL.font(12.5, .semibold)).foregroundColor(SL.line); Spacer(); control() }.frame(height: 38)
    }
    private var left: some View {
        VStack(spacing: 4) {
            row("Steering") { SLChoice(v: $set.steer, names: ["ARROWS", "SLIDE", "TILT"]) }
            row("Steering help") { SLChoice(v: $set.help, names: SLSettings.helpNames) }
            Text(set.helpSays).font(SL.font(10, .medium)).foregroundColor(SL.line.opacity(0.85)).lineLimit(2).minimumScaleFactor(0.8).frame(maxWidth: .infinity, minHeight: 28, maxHeight: 28, alignment: .topLeading)
            if set.steer != 0 { row("Steering strength") { SLSteps(v: $set.strength, name: "Steering strength") } }
            row("Camera swipe") { SLSteps(v: $set.camera, name: "Camera swipe") }
            row("Button size") { SLSteps(v: $set.size, name: "Button size") }
            row("Button brightness") { SLSteps(v: $set.light, name: "Button brightness") }
            row("Pedals on the") { SLChoice(v: $set.pedalsLeft, names: ["RIGHT", "LEFT"]) }
        }
    }
    private var right: some View {
        VStack(spacing: 4) {
            row("Car sound") { SLSteps(v: $set.car, name: "Car sound") }
            row("Coast sound") { SLSteps(v: $set.coast, name: "Coast sound") }
            row("Vibration") { SLChoice(v: Binding(get: { 1 - set.buzz }, set: { set.buzz = 1 - $0 }), names: ["ON", "OFF"]) }
            row("Speed in") { SLChoice(v: $set.mph, names: ["KM/H", "MPH"]) }
            row("Frame rate") { SLChoice(v: $set.fps, names: ["HIDE", "SHOW"]) }
            row("Best times") { erase }
            if SLWhere.on { row("Files") { files } }
        }
    }
    private var files: some View {
        let cut = SLCut(c: 6, tr: false, bl: false)
        return Button { SLStore.shared.open = true; SLBeep.tap() } label: {
            ZStack { cut.fill(SL.ink.opacity(0.5)); cut.stroke(SL.line.opacity(0.35), lineWidth: 1); Text("TELEGRAM").font(SL.font(10.5, .bold)).foregroundColor(SL.line) }.frame(width: 204, height: 30).padding(.vertical, 6).contentShape(Rectangle())
        }.buttonStyle(SLPress())
    }
    private var erase: some View {
        let cut = SLCut(c: 6, tr: false, bl: false); let none: Bool = flow.best.lap <= 0
        return Button { if sure { flow.eraseTimes(); sure = false } else { sure = true } } label: {
            ZStack { cut.fill(sure ? SL.lamp : SL.ink.opacity(0.5)); cut.stroke(SL.line.opacity(0.35), lineWidth: 1); Text(none ? "NONE YET" : (sure ? "TOUCH AGAIN TO ERASE" : "ERASE")).font(SL.font(10.5, .bold)).foregroundColor(sure ? SL.ink : SL.line) }
                .frame(width: 204, height: 30).padding(.vertical, 6).contentShape(Rectangle())
        }.buttonStyle(SLPress()).disabled(none)
    }
}
/// A fault in plain words (the exact text, small, for whoever repairs it).
struct SLTrouble: View {
    let text: String; let size: CGSize; let side: CGFloat
    private var plain: String {
        if text.contains("surface-light") || text.contains("no game files") || text.contains("no Data folder") || text.contains("scene ") { return "The coast is not on this iPhone yet. Connect it to the Mac and install the level." }
        if text.contains("tile or texture") { return "Part of the coast could not be read. Close SALTLINE and open it again. If this comes back, install the level once more." }
        return "SALTLINE had to stop. Close it and open it again."
    }
    var body: some View {
        ZStack(alignment: .topLeading) {
            SL.ink
            VStack(alignment: .leading, spacing: 16) {
                SLWord(tall: 30).fill(SL.line).frame(width: 300, height: 30)
                Text(plain).font(SL.font(16, .bold)).foregroundColor(SL.line).frame(width: min(560, size.width - side * 2 - 8), alignment: .leading)
                Text(text).font(.system(size: 10, design: .monospaced)).foregroundColor(SL.line.opacity(0.6)).frame(width: min(640, size.width - side * 2 - 8), alignment: .leading)
            }.offset(x: side + 4, y: 90)
        }.frame(width: size.width, height: size.height)
    }
}

// MARK: - All of it over the game

struct SLRoot: View {
    @ObservedObject var flow: SLFlow; @ObservedObject var set: SLSettings; let game: Game; let fault: String
    var body: some View {
        GeometryReader { g in
            let e: EdgeInsets = g.safeAreaInsets
            let whole = CGSize(width: g.size.width + e.leading + e.trailing, height: g.size.height + e.top + e.bottom)
            SLScreens(flow: flow, set: set, game: game, fault: fault, size: whole, edge: e).offset(x: -e.leading, y: -e.top)
        }
        .onAppear { flow.watchPads() }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.willResignActiveNotification)) { _ in flow.pause() }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.didBecomeActiveNotification)) { _ in flow.again() }
    }
}
struct SLScreens: View {
    @ObservedObject var store = SLStore.shared; @ObservedObject var flow: SLFlow; @ObservedObject var set: SLSettings; let game: Game; let fault: String; let size: CGSize; let edge: EdgeInsets; var touch = true
    var body: some View {
        let side: CGFloat = max(20, max(edge.leading, edge.trailing))
        return ZStack(alignment: .topLeading) {
            if !fault.isEmpty { SLTrouble(text: fault, size: size, side: side) }
            else if !flow.hidden {
                if flow.phase == .driving || flow.phase == .countdown { SLHud(flow: flow, set: set, game: game, size: size, edge: edge, touch: touch) }
                if flow.phase == .paused, !flow.showSettings { SLPause(flow: flow, clock: flow.clock, game: game, size: size, side: side) }
                if flow.phase == .photo { SLPhotoScreen(flow: flow, photo: SLPhoto.shared, size: size, side: side) }
                if flow.phase == .results, let r = flow.result { SLResults(flow: flow, r: r, mph: set.mph == 1, size: size, side: side).transition(.opacity) }
                if flow.phase == .title { SLTitle(flow: flow, size: size, side: side).transition(.opacity) }
                if flow.showSettings { SLSettingsScreen(flow: flow, set: set, size: size, side: side) }
                if store.open { SLStoreScreen(store: store, size: size, side: side) }
            }
        }.frame(width: size.width, height: size.height).animation(.easeInOut(duration: 0.5), value: flow.phase == .title).animation(.easeOut(duration: 0.25), value: flow.phase == .results)
    }
}

/// Every screen as a picture (Documents/hud-shot.jpg and ui-*.jpg), drawn over a frame the GPU made: looked at without touching the phone.
@MainActor enum SLShots {
    static func keep(over picture: UIImage, game: Game, size: CGSize, edge: UIEdgeInsets, scale: CGFloat, to folder: URL) {
        let flow = SLFlow.shared; let e = EdgeInsets(top: edge.top, leading: edge.left, bottom: edge.bottom, trailing: edge.right)
        func save(_ name: String) {
            let view = SLScreens(flow: flow, set: SLSettings.shared, game: game, fault: "", size: size, edge: e, touch: false)
            let r = ImageRenderer(content: view); r.scale = scale; r.isOpaque = false
            guard let over = r.uiImage else { return }
            let format = UIGraphicsImageRendererFormat(); format.scale = scale; format.opaque = true; let whole = CGRect(origin: .zero, size: size)
            let out = UIGraphicsImageRenderer(size: size, format: format).image { _ in picture.draw(in: whole); over.draw(in: whole) }
            try? out.jpegData(compressionQuality: 0.88)?.write(to: folder.appendingPathComponent(name), options: .atomic)
        }
        save("hud-shot.jpg")
        guard LaunchArgs.all.contains("-ui-shots") else { return }
        for what in ["title", "count", "hints", "pause", "settings", "results"] { flow.pose(what); save("ui-\(what).jpg") }
        flow.pose("driving")
    }
}
