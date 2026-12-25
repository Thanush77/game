// Only for the pictures of the screens made on a cloud Mac's simulator (.github/workflows/saltline-ui.yml): the least of the game that
// Saltline.swift speaks to, and an app that writes every screen as a picture over a frame of the phone.
import AVFoundation
import CoreHaptics
import SwiftUI
import UIKit
import simd

final class DriveLog { static let shared: DriveLog? = nil; func send(_ x: Bool) {} }
final class SLHitch { static func note(_ t: String) {} }
enum LaunchArgs { static var all: [String] = ["-drive", "-ui-shots", "-silent"] }
struct DriveRoute { var points: [SIMD3<Float>]; var yaws: [Float] }
final class DriveCar { var u: Float = 25.6, v: Float = 0, r: Float = 0, yaw: Float = 0, rpm: Float = 6100, speedKmh: Float = 92, throttle: Float = 1; var gear = 3; var absOn = false, escOn = false, tcOn = false }
enum SoundParts { static let old = false; static func heard(_ n: String) -> Bool { return true } }
final class SoundLog { static let shared = SoundLog(); func note(_ what: String, _ level: Float, _ why: String) {} }
final class DriveSound { private let engine = AVAudioEngine(); fileprivate init() {} }
final class AliveSound { private let engine = AVAudioEngine(); fileprivate init() {}; func still() {} }
final class Alive { static var shared: Alive?; private var sound: AliveSound? }
final class DriveHaptics { private var rumble: CHHapticAdvancedPatternPlayer?; private var level: Float = 0; func knock(_ a: Float, _ b: Float) {} }
final class Playback { private let quiet = OperationQueue(); private var allHeld = true; static var shared: Playback?; static var rules = true, drawing = true; var ringOpen: Float = 0; var ring: [Int] = []; static var carBox = SIMD4<Float>(0, 0, 0, 0)
    var ends: (first: SIMD3<Float>, last: SIMD3<Float>, forward: SIMD3<Float>, headFirst: SIMD3<Float>)? }
final class DriveMode { var route: DriveRoute; let car = DriveCar(); var auto = false, waiting = false, gas = false, needsGround = false; var timerText = "", routeIndex = 520; var lookYaw: Float = 0, lookPitch: Float = 0, lookIdle: Float = 0; var looking = false; static let lookStart: Float = 0; let sound: DriveSound? = nil; let haptics: DriveHaptics? = nil
    init(_ r: DriveRoute) { route = r }; func reset(at i: Int) { routeIndex = i }; func soundRests() {}; func startPoint() -> Int { return 0 } }
/// Telegram as the store's screen sees it: says what the picture is to show, sends nothing.
final class TelegramLink: ObservableObject {
    static let shared = TelegramLink(); enum Step { case starting, phone, code, password, ready, failed }; struct Kept { let file: Int, bytes: Int }
    @Published var step: Step = .phone; @Published var status = "Sign in to Telegram"; @Published var account = "Player"
    func start() {}; func sendPhone(_ t: String) {}; func sendCode(_ t: String) {}; func sendPassword(_ t: String) {}
    func kept(prefix: String, completion: @escaping ([String: Kept]?) -> Void) {}; func bring(_ k: Kept, to: URL, completion: @escaping (Bool) -> Void) {}; func uploadOne(file: URL, name: String, completion: @escaping (Bool) -> Void) {}
}
final class Game { static func owGameName(_ a: [String]) -> String { return "saltlinetest" }; var onExit: (() -> Void)?; func exit() {}; func pedal(_ n: String, _ d: Bool) {} }

struct DriveKeysView: View { let game: Game, names: [String]; var middle: CGFloat? = nil; var shown: ((Bool, Bool) -> Void)? = nil; var body: some View { Color.clear } }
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
        store(docs)
        try? ShotsApp.play(d).write(to: docs.appendingPathComponent("test.txt"), atomically: true, encoding: .utf8)
        try? "done".write(to: docs.appendingPathComponent("done.txt"), atomically: true, encoding: .utf8); exit(0)
    }
    /// The store's screen (StoreScreen.swift), in a window of its own: its fields are not drawn otherwise.
    @MainActor static func store(_ docs: URL) {
        guard let scene = UIApplication.shared.connectedScenes.first as? UIWindowScene else { return }
        let st = SLStore.shared, tg = TelegramLink.shared, w = UIWindow(windowScene: scene); w.frame = CGRect(x: 0, y: 0, width: 956, height: 440); let to = docs.appendingPathComponent("store"); try? FileManager.default.createDirectory(at: to, withIntermediateDirectories: true)
        func shot(_ name: String, close: Bool, _ set: () -> Void) {
            st.busy = false; st.note = ""; st.trouble = ""; st.good = ""; st.share = 0; set()
            w.rootViewController = UIHostingController(rootView: SLStoreScreen(store: st, size: CGSize(width: 956, height: 440), side: 62, close: close).ignoresSafeArea()); w.isHidden = false; RunLoop.current.run(until: Date() + 0.7)
            let pic = UIGraphicsImageRenderer(bounds: w.bounds).image { _ in w.drawHierarchy(in: w.bounds, afterScreenUpdates: true) }; try? pic.jpegData(compressionQuality: 0.85)?.write(to: to.appendingPathComponent(name + ".jpg"))
        }
        st.here = false; shot("1-phone", close: false) { tg.step = .phone }; shot("2-code", close: false) { tg.step = .code; tg.status = "Enter the code Telegram sent you" }
        shot("3-fetch", close: false) { tg.step = .ready }; shot("4-fetching", close: false) { st.busy = true; st.note = "From Telegram: 1.24 GB of 5.36 GB, about 11 min left"; st.share = 0.23 }
        shot("5-trouble", close: false) { st.trouble = "This iPhone needs 5.96 GB of free room; it has 3.10 GB." }; st.here = true; shot("6-send", close: true) {}
        shot("7-sent", close: true) { st.good = "All of SALTLINE is in your Telegram, and two packs were fetched back and checked." }; shot("8-nokeys", close: true) { tg.step = .failed; tg.status = "Telegram app keys are missing from this build" }; w.isHidden = true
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
                if flow.phase != was { was = flow.phase; say("phase \(was), camera \(d.lookYaw), rolls out \(flow.rollsOut)") }; if flow.count != n { n = flow.count; say("count \(n), camera \(d.lookYaw)") }
                if clock > 200 { say("too long"); return out }
            }
        }
        if let r = flow.result { say("result: \(r.laps.map { SL.clock($0, 2) }) together \(SL.clock(r.total, 2)) best \(SL.clock(r.best, 2)) top \(r.top) new lap \(r.newLap) new total \(r.newTotal)") } else { say("NO RESULT") }
        say("expected laps: \([36, 44, 40].map { String(format: "%.2f", Double(last - 5) / Double($0)) })"); say("kept: \(SLBest.read())")
        flow.restart(); for _ in 0..<400 { frame() }; say("after restart: \(flow.phase), count \(flow.count), at \(d.routeIndex)")
        flow.pause(); flow.resume(); say("pause in the countdown and back: \(flow.phase)"); for _ in 0..<300 { frame() }; say("then \(flow.phase)")
        d.car.u = 0; d.gas = true; d.car.throttle = 1; d.car.u = 5; for _ in 0..<60 { frame() }; d.car.u = 0; for _ in 0..<260 { frame() }; say("stuck 2 s: \(flow.notice?.text ?? "-")"); for _ in 0..<500 { frame() }; say("stuck 6 s: \(flow.notice?.text ?? "-") [\(flow.notice?.action ?? "")]")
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
