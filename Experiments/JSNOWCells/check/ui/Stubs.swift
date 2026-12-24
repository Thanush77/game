// Only for the pictures of the screens made on a cloud Mac's simulator (.github/workflows/saltline-ui.yml): the least of the game that
// Saltline.swift speaks to, and an app that writes every screen as a picture over a frame of the phone.
import AVFoundation
import CoreHaptics
import SwiftUI
import UIKit
import simd

enum LaunchArgs { static var all: [String] = ["-drive", "-ui-shots", "-silent"] }
struct DriveRoute { var points: [SIMD3<Float>]; var yaws: [Float] }
final class DriveCar { var u: Float = 25.6, yaw: Float = 0, rpm: Float = 6100, speedKmh: Float = 92, throttle: Float = 1; var gear = 3 }
final class DriveSound { private let engine = AVAudioEngine(); fileprivate init() {} }
final class AliveSound { private let engine = AVAudioEngine(); fileprivate init() {} }
final class Alive { static var shared: Alive?; private var sound: AliveSound? }
final class DriveHaptics { private var rumble: CHHapticAdvancedPatternPlayer?; private var level: Float = 0 }
final class Playback { static var shared: Playback?; static var rules = true, drawing = true
    var ends: (first: SIMD3<Float>, last: SIMD3<Float>, forward: SIMD3<Float>, headFirst: SIMD3<Float>)? }
final class DriveMode { var route: DriveRoute; let car = DriveCar(); var auto = false, waiting = false, gas = false, needsGround = false; var timerText = "", routeIndex = 520; let sound: DriveSound? = nil; let haptics: DriveHaptics? = nil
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
        try? "done".write(to: docs.appendingPathComponent("done.txt"), atomically: true, encoding: .utf8); exit(0)
    }
}
