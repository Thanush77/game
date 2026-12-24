// Only for the pictures of the screens made on a cloud Mac's simulator (.github/workflows/saltline-ui.yml): the least of the game that
// Saltline.swift speaks to, and an app that writes every screen as a picture over a frame of the phone.
import AVFoundation
import CoreHaptics
import SwiftUI
import UIKit
import simd

final class SLHitch { static func note(_ t: String) {} }
enum LaunchArgs { static var all: [String] = ["-drive", "-ui-shots", "-silent"] }
struct DriveRoute { var points: [SIMD3<Float>]; var yaws: [Float] }
final class DriveCar { var u: Float = 25.6, v: Float = 0, r: Float = 0, yaw: Float = 0, rpm: Float = 6100, speedKmh: Float = 92, throttle: Float = 1; var gear = 3 }
final class DriveSound { private let engine = AVAudioEngine(); fileprivate init() {} }
final class AliveSound { private let engine = AVAudioEngine(); fileprivate init() {} }
final class Alive { static var shared: Alive?; private var sound: AliveSound? }
final class DriveHaptics { private var rumble: CHHapticAdvancedPatternPlayer?; private var level: Float = 0 }
final class Playback { private let quiet = OperationQueue(); private var allHeld = true; static var shared: Playback?; static var rules = true, drawing = true; var ringOpen: Float = 0; var ring: [Int] = []; static var carBox = SIMD4<Float>(0, 0, 0, 0)
    var ends: (first: SIMD3<Float>, last: SIMD3<Float>, forward: SIMD3<Float>, headFirst: SIMD3<Float>)? }
final class DriveMode { var route: DriveRoute; let car = DriveCar(); var auto = false, waiting = false, gas = false, needsGround = false; var timerText = "", routeIndex = 520; var lookYaw: Float = 0, lookPitch: Float = 0, lookIdle: Float = 0; let sound: DriveSound? = nil; let haptics: DriveHaptics? = nil
    init(_ r: DriveRoute) { route = r }; func reset(at i: Int) { routeIndex = i }; func startPoint() -> Int { return 0 } }
final class Game { var onExit: (() -> Void)?; func exit() {}; func pedal(_ n: String, _ d: Bool) {} }

struct DriveKeysView: View { let game: Game, names: [String]; var shown: ((Bool, Bool) -> Void)? = nil; var body: some View { Color.clear } }
@main struct ShotsApp: App {
    var body: some Scene { WindowGroup { Color.black.onAppear { DispatchQueue.main.asyncAfter(deadline: .now() + 1) { ShotsApp.run() } } } }
    @MainActor static func run() {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]; var pts: [SIMD3<Float>] = [], ys: [Float] = []
        if let d = try? Data(contentsOf: Bundle.main.url(forResource: "route", withExtension: "json")!), let j = try? JSONSerialization.jsonObject(with: d) as? [[Double]] { for q in j { pts.append(SIMD3<Float>(Float(q[0]), Float(q[1]), 0)); ys.append(Float(q[2])) } }
        let d = DriveMode(DriveRoute(points: pts, yaws: ys)), pb = Playback(); Playback.shared = pb
        pb.ends = (first: pts[0], last: pts[pts.count - 8], forward: SIMD3<Float>(0, 1, 0), headFirst: SIMD3<Float>(0, 1, 0)); d.routeIndex = 5; d.car.yaw = ys[5]
        let flow = SLFlow.shared, set = SLSettings.shared; flow.attach(d) { _ in }
        for _ in 0..<60 { flow.step(dt: 1.0 / 120, drive: d, fps: 119, battery: 0.8) }                 // loaded
        flow.start(.free); for k in 0..<2570 { d.routeIndex = 5 + k / 4; d.car.yaw = d.route.yaws[d.routeIndex]; flow.step(dt: 1.0 / 120, drive: d, fps: 119, battery: 0.8) }
        let game = Game(), bg = UIImage(contentsOfFile: Bundle.main.url(forResource: "frame", withExtension: "jpg")!.path)!
        let size = CGSize(width: 956, height: 440), edge = UIEdgeInsets(top: 0, left: 62, bottom: 21, right: 62)
        func keep(_ prefix: String) { let to = docs.appendingPathComponent(prefix); try? FileManager.default.createDirectory(at: to, withIntermediateDirectories: true); SLShots.keep(over: bg, game: game, size: size, edge: edge, scale: 3, to: to) }
        keep("arrows"); set.steer = 1; set.pedalsLeft = 1; set.size = 8; keep("slide")
        try? ShotsApp.play(d).write(to: docs.appendingPathComponent("test.txt"), atomically: true, encoding: .utf8)
        try? "done".write(to: docs.appendingPathComponent("done.txt"), atomically: true, encoding: .utf8); exit(0)
    }
    /// A whole time trial, played by numbers: what the game says at each step (read test.txt).
    static func play(_ d: DriveMode) -> String {
        let flow = SLFlow.shared; var out = "", clock = 0.0; let last = d.route.points.count - 8
        func say(_ t: String) { out += String(format: "%7.2f s  ", clock) + t + "\n" }
        func frame() { flow.step(dt: 1.0 / 120, drive: d, fps: 120, battery: 0.8); if d.needsGround { d.needsGround = false }; SLDissolve.shared.grab = false; clock += 1.0 / 120 }
        flow.eraseTimes(); d.car.u = 0; flow.pose("driving"); flow.pause(); say("paused: \(flow.phase == .paused), frozen \(flow.frozen)"); flow.toTitle(); say("title: \(flow.phase == .title)")
        flow.start(.trial); var was = flow.phase, n = -1
        for speed in [Float(36), 44, 40, 40] {
            var s: Float = 5; var began = false
            while true {
                if flow.phase == .results { break }
                if flow.phase == .driving, !flow.holding { d.car.u = speed; began = true } else if flow.holding { d.car.u = max(0, d.car.u - 0.1) }
                d.car.speedKmh = d.car.u * 3.6; s += d.car.u / 120
                if Int(s) >= last { flow.crossed(late: Double((s - Float(last)) / max(1, d.car.u))); s = 5 + (s - Float(last)); d.routeIndex = Int(s); frame(); if flow.phase != .results { say("line: \(flow.clock.v.under) \(flow.flash?.title ?? "") \(flow.flash?.under ?? "")") }; if began { break } }
                d.routeIndex = Int(s); d.car.yaw = d.route.yaws[min(d.routeIndex, d.route.yaws.count - 1)]; let apart = flow.clock.v.apart; frame()
                if flow.clock.v.apart != apart, !flow.clock.v.apart.isEmpty { say("sector: \(flow.clock.v.time) \(flow.clock.v.apart)") }
                if flow.phase != was { was = flow.phase; say("phase \(was)") }; if flow.count != n { n = flow.count; say("count \(n)") }
                if clock > 200 { say("too long"); return out }
            }
        }
        if let r = flow.result { say("result: \(r.laps.map { SL.clock($0, 2) }) together \(SL.clock(r.total, 2)) best \(SL.clock(r.best, 2)) top \(r.top) new lap \(r.newLap) new total \(r.newTotal)") } else { say("NO RESULT") }
        say("expected laps: \([36, 44, 40].map { String(format: "%.2f", Double(last - 5) / Double($0)) })"); say("kept: \(SLBest.read())")
        flow.restart(); for _ in 0..<400 { frame() }; say("after restart: \(flow.phase), count \(flow.count), at \(d.routeIndex)")
        flow.pause(); flow.resume(); say("pause in the countdown and back: \(flow.phase)"); for _ in 0..<300 { frame() }; say("then \(flow.phase)")
        d.car.u = 0; d.gas = true; d.car.throttle = 1; d.car.u = 5; for _ in 0..<60 { frame() }; d.car.u = 0; for _ in 0..<260 { frame() }; say("stuck 2 s: \(flow.notice?.text ?? "-")"); for _ in 0..<500 { frame() }; say("stuck 6 s: \(flow.notice?.text ?? "-") [\(flow.notice?.action ?? "")]")
        // the black box (the phone's own DriveLog, taken out of Drive.swift): a drive by hand, paused, gone on, ended, left
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        func lines(_ n: String) -> Int { Thread.sleep(forTimeInterval: 0.3); return ((try? String(contentsOf: docs.appendingPathComponent(n), encoding: .utf8)) ?? "").split(separator: "\n").count }
        func log(_ n: Int) { for _ in 0..<n { usleep(1000); if flow.phase == .driving || flow.phase == .countdown, let b = DriveLog.shared, b.wants(1.0 / 120, moving: d.car.u > 0.1, joined: false) { for _ in 0..<44 { b.put(1) }; b.endLine() } } }
        d.gas = false; d.car.throttle = 0; d.car.u = 40; log(240); say("box, 2 s driven, nothing asked yet: \(lines("drive-log-hand.csv")) lines")
        flow.pause(); say("paused: \(lines("drive-log-hand.csv")) lines (121 expected: 120 and the names)"); usleep(1_500_000); flow.resume(); DriveLog.shared?.goOn(); log(120)
        NotificationCenter.default.post(name: UIApplication.willResignActiveNotification, object: nil); say("1 s more, then the app is left: \(lines("drive-log-hand.csv")) lines (181)")
        let text = (try? String(contentsOf: docs.appendingPathComponent("drive-log-hand.csv"), encoding: .utf8)) ?? ""; let gaps = text.split(separator: "\n").dropFirst().compactMap { Double($0.split(separator: ",")[1]) }
        say("longest gap written \(gaps.max() ?? -1) ms (the pause of 1500 ms must not be in it); the self-driven file: \(lines("drive-log.csv")) lines")
        log(600); say("5 s more without a pause: \(lines("drive-log-hand.csv")) lines (more than 400: written every 4 s)")
        if flow.phase == .paused { flow.resume() }
        // photo: the car stands, the camera turns, all comes back as it was
        d.gas = false; d.car.throttle = 0; d.car.u = 40; for _ in 0..<30 { frame() }; flow.pause(); flow.photo(); say("photo: \(flow.phase), car \(d.car.u) m/s, frozen \(flow.frozen)")
        d.lookYaw = 2; for _ in 0..<60 { frame() }; flow.endPhoto(); for _ in 0..<140 { frame() }; say("photo done: \(flow.phase), frozen \(flow.frozen), car \(d.car.u) m/s, camera \(d.lookYaw)")
        flow.photo(); d.lookYaw = 1; frame(); flow.pause(); say("a call during a photo: \(flow.phase), frozen \(flow.frozen), car \(d.car.u) m/s, camera \(d.lookYaw)")
        flow.again(); say("back in the game: drawing \(!flow.frozen), car \(d.car.u)"); for _ in 0..<30 { frame() }; say("then \(flow.phase), frozen \(flow.frozen), car \(d.car.u) m/s")
        flow.again(); flow.resume(); frame(); say("resume at once: \(flow.phase), frozen \(flow.frozen), car \(d.car.u) m/s")
        // results with pictures from every side: the camera goes round; without them it stands
        for rings in [[1], [Int]()] {
            Playback.shared?.ring = rings; Playback.shared?.ringOpen = rings.isEmpty ? 0 : 1; flow.pause(); flow.restart(); var s: Float = 5; var n = 0
            while flow.phase != .results, n < 20_000 { n += 1; if flow.phase == .driving, !flow.holding { d.car.u = 60 } else { d.car.u = 0 }
                s += d.car.u / 120; if Int(s) >= last { flow.crossed(late: 0.002); s = 5 }; d.routeIndex = Int(s); d.car.yaw = d.route.yaws[d.routeIndex]; frame() }
            d.car.u = 0; for _ in 0..<600 { frame() }; say("results, ring \(!rings.isEmpty): \(flow.phase), frozen \(flow.frozen), camera after 5 s \(d.lookYaw)")
        }
        flow.toTitle(); say("start screen: \(flow.phase), frozen \(flow.frozen)")
        return out
    }
}
