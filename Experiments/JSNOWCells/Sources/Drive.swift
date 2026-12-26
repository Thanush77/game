// SALTLINE: driving a car through a surface-light level (-drive). The level is JSNOW's own (baked light read from its
// surfaces); the car, its shadow and the far world's backdrop are drawn live here.
//   -drive              drive the level's route: left thumb steers, GAS and BRAKE on the right, swipe the empty screen to look round the car
//   -autodrive          the car drives itself along the route (measurements and screenshots without a player)
// The level folder (Data/games/NAME.stream) may carry sky.jpg + sky.json (a 360-degree picture of everything beyond the level)
// and car/car.json + car/car.bin (+ textures): Experiments/SaltlineBake/car_pack.py.

import Foundation
import Metal
import MetalKit
import UIKit
import GameController
import CoreHaptics
import simd

let inchesPerMetre: Float = 39.37

/// The drive line: the level's route (openworld-poses.json "path", 20 poses a second), in metres.
struct DriveRoute {
    let points: [SIMD3<Float>]; let yaws: [Float]
    /// The road's shape at each point, smoothed: how it bends (1/m, to the left +), how it climbs (m a metre), how that changes (1/m: a crest is below 0).
    let bends: [Float], climbs: [Float], crests: [Float]
    /// How far along the road each point stands (m).
    let along: [Float]
    /// The points themselves with their scatter (up to 9 mm) taken out: the rails stand along these.
    let line: [SIMD2<Float>]
    /// The road's direction smoothed over 25 m either way (rad): the camera goes by it (the road's own goes from one bend into the next within a few metres).
    let calm: [Float]
    init(url: URL) throws {
        let d = try Data(contentsOf: url)
        guard let j = try JSONSerialization.jsonObject(with: d) as? [String: Any], let path = j["path"] as? [[String: Any]], path.count > 2 else { throw PackError(description: "drive: no route in \(url.lastPathComponent)") }
        var p: [SIMD3<Float>] = []; var y: [Float] = []
        for q in path {
            let o = (q["origin"] as? [NSNumber] ?? []).map { $0.floatValue }; let a = (q["angles"] as? [NSNumber] ?? []).map { $0.floatValue }
            guard o.count == 3 else { continue }
            p.append(SIMD3(o[0], o[1], o[2]) / inchesPerMetre); y.append((a.count > 1 ? a[1] : 0) * .pi / 180)
        }
        guard p.count > 2 else { throw PackError(description: "drive: route too short") }
        points = p; yaws = y; let shape = DriveRoute.shape(p, y); bends = shape.0; climbs = shape.1; crests = shape.2; line = shape.3; along = shape.4; calm = shape.5
    }
    /// The points' heights stand in steps (whole inches); fitted here over 20 m either way, the climb and the crest come out smooth.
    private static func shape(_ p: [SIMD3<Float>], _ y: [Float]) -> ([Float], [Float], [Float], [SIMD2<Float>], [Float], [Float]) {
        let n: Int = p.count; var s = [Float](repeating: 0, count: n)
        for k in 1..<n { let dx: Float = p[k].x - p[k - 1].x, dy: Float = p[k].y - p[k - 1].y; s[k] = s[k - 1] + (dx * dx + dy * dy).squareRoot() }
        /// The slope of `v` along the road round each point (the straight line that fits it best, near points counting most), or that line's own value there.
        func slope(_ v: [Float], _ reach: Float, value: Bool = false) -> [Float] {
            var out = [Float](repeating: 0, count: n)
            for k in 0..<n {
                var sw: Float = 0, sx: Float = 0, sv: Float = 0, sxx: Float = 0, sxv: Float = 0
                var i: Int = k; while i > 0 && s[k] - s[i] < reach { i -= 1 }
                while i < n && s[i] - s[k] < reach {
                    let x: Float = s[i] - s[k], q: Float = x / reach; let w: Float = max(0, 1 - q * q), d: Float = v[i] - v[k]
                    sw += w; sx += w * x; sv += w * d; sxx += w * x * x; sxv += w * x * d; i += 1
                }
                let under: Float = sw * sxx - sx * sx
                if value { out[k] = v[k] + (under > 0.0001 ? (sv * sxx - sx * sxv) / under : 0) } else { out[k] = under > 0.0001 ? (sw * sxv - sx * sv) / under : 0 }
            }
            return out
        }
        var turn: [Float] = y; for k in 1..<n { let d: Float = y[k] - y[k - 1]; turn[k] = turn[k - 1] + atan2(sin(d), cos(d)) }
        let climb: [Float] = slope(p.map { $0.z }, 20); let mx: [Float] = slope(p.map { $0.x }, 6, value: true), my: [Float] = slope(p.map { $0.y }, 6, value: true)
        var middle: [SIMD2<Float>] = []; for k in 0..<n { middle.append(SIMD2<Float>(mx[k], my[k])) }
        return (slope(turn, 12), climb, slope(climb, 20), middle, s, slope(turn, 25, value: true))
    }
    /// The road at a place near point `i`, between the points: its direction, bend, climb and crest there.
    func road(at p: SIMD2<Float>, near i: Int) -> (yaw: Float, bend: Float, climb: Float, crest: Float, line: SIMD2<Float>) {
        let k: Int = max(0, min(points.count - 1, i)); let y: Float = yaws[k]
        let along: Float = (p.x - points[k].x) * cos(y) + (p.y - points[k].y) * sin(y); let j: Int = max(0, min(points.count - 1, along > 0 ? k + 1 : k - 1))
        let step: Float = simd_length(SIMD2<Float>(points[j].x - points[k].x, points[j].y - points[k].y)); let t: Float = step > 0.01 ? max(0, min(1, abs(along) / step)) : 0
        let d: Float = yaws[j] - y; let turn: Float = atan2(sin(d), cos(d))
        return (y + turn * t, bends[k] + (bends[j] - bends[k]) * t, climbs[k] + (climbs[j] - climbs[k]) * t, crests[k] + (crests[j] - crests[k]) * t, line[k] + (line[j] - line[k]) * t)
    }
    /// The smoothed direction (`calm`) this far along the road.
    func calmYaw(at s: Float) -> Float {
        var lo: Int = 0, hi: Int = points.count - 1; while hi - lo > 1 { let mid: Int = (lo + hi) / 2; if along[mid] <= s { lo = mid } else { hi = mid } }
        let t: Float = max(0, min(1, (s - along[lo]) / max(0.01, along[hi] - along[lo]))); return calm[lo] + (calm[hi] - calm[lo]) * t
    }
    /// The road's height (the route's own: 1.2 m above the asphalt) this far along it (m).
    func height(at s: Float) -> Float {
        var lo: Int = 0, hi: Int = points.count - 1; while hi - lo > 1 { let mid: Int = (lo + hi) / 2; if along[mid] <= s { lo = mid } else { hi = mid } }
        let t: Float = (s - along[lo]) / max(0.01, along[hi] - along[lo]); return points[lo].z + (points[hi].z - points[lo].z) * t
    }
    /// The road's bend this far along it (1/m, left +).
    func bend(at s: Float) -> Float {
        var lo: Int = 0, hi: Int = points.count - 1; while hi - lo > 1 { let mid: Int = (lo + hi) / 2; if along[mid] <= s { lo = mid } else { hi = mid } }
        let t: Float = max(0, min(1, (s - along[lo]) / max(0.01, along[hi] - along[lo]))); return bends[lo] + (bends[hi] - bends[lo]) * t
    }
    /// The nearest route point to p, searched around a previous answer.
    func nearest(_ p: SIMD2<Float>, near hint: Int) -> Int {
        let lo = max(0, hint - 60), hi = min(points.count - 1, hint + 60); var best = hint; var bd = Float.greatestFiniteMagnitude
        for i in lo...hi { let q = SIMD2(points[i].x, points[i].y); let d = simd_length_squared(q - p); if d < bd { bd = d; best = i } }
        return best
    }
}

/// The car: four tyres, each carrying what its own spring puts on it, on a body that heaves, pitches and rolls. A tyre pulls by how far
/// it slips, along and sideways together (one curve for both: rising to a peak at a few degrees, a tenth to a quarter less well beyond
/// it), less for each newton the more it carries, less in the wet and on gravel. The engine's torque goes through six gears and a
/// limited-slip differential to the rear wheels, which turn at their own speeds; the brakes are split front to rear. Traction control,
/// a gentle anti-lock and stability control hold the tyres near their limit; each can be turned down. Air: drag and downforce
/// (a GT3 car: 1320 kg, about 410 kW). Metres, seconds, radians; the world moves in fixed steps of 1/120 s, the tyres in quarters of that.
/// Measured on this very code, turned into C++ (tools/drive_test.py, 24 December; the game's daylight road): 0-100 km/h in 3.7 s, 100-0 in
/// 30 m, 1.2 to 1.5 g with an arrow held; none of 300 drives with random arrows and pedals at 0 to 250 km/h spins.
///   -no-assist       no help at all (-no-tc, -no-abs, -no-esc: one of them)
///   -tc X, -abs X, -esc X   how much of each, 0 to 1
final class DriveCar {
    var pos = SIMD2<Float>(0, 0); var z: Float = 0; var yaw: Float = 0
    var u: Float = 0, v: Float = 0, r: Float = 0             // forward and leftward speed (body frame), yaw rate
    var steer: Float = 0, ax: Float = 0, ay: Float = 0, pitch: Float = 0, roll: Float = 0, hit: Float = 0, spin: Float = 0
    var throttle: Float = 0, brake: Float = 0, slide: Float = 0
    let m: Float = 1320, iz: Float = 2100, a: Float = 1.38, b: Float = 1.30, h: Float = 0.44, g: Float = 9.81, track: Float = 1.85
    let muRear: Float = 1.06, sens: Float = 0.12
    /// Set against real GT3 cars since the evening of 24 December (Docs/SALTLINE-COMPARE.md; -soft-car: as before): springs three times as stiff, brakes that reach the
    /// tyres' grip from any speed, the drag of a real wing, pedals let go at a foot's pace, slicks on a dry road.
    var racing: Bool = DriveCar.feel("-soft-car") && DriveCar.feel("-noon-car")
    var muDry: Float { return racing ? 1.55 : 1.48 }
    /// What the water takes off the grip: nothing on the daylight road, whose 0.3 lies in its low places only.
    private var damp: Float { return racing ? 1 - 0.22 * DriveCar.clamp((wet - 0.3) / 0.7, 0, 1) : 1 - 0.22 * wet }
    var brakeMax: Float { return racing ? 36_000 : 24_000 }
    var cdA: Float { return racing ? 0.64 : 0.55 }
    /// How hard the engine really pulls (0 to 1): the foot, less the gear change, the brake and the easing before a bend (not traction control). The sound goes by it.
    private(set) var enginePull: Float = 0
    /// What wing and floor press the car down with (m2): 3.0 gives 890 kg at 250 km/h, as a GT3 car has it. The road's tightest bend (radius 413 m) asks 2.0 g at
    /// 324 km/h; measured, the tyres give 2.2 g there now (drive_compare.py).
    var clA: Float { return newGuide ? 3.0 : 1.9 }
    /// The slip at which a tyre pulls most: along (share of the speed), sideways at the front and at the rear (radians).
    let slipX: Float = 0.09, slipF: Float = 0.125, slipR: Float = 0.108
    private static let tyreC: Float = 1.45, tyreB: Float = 1.8862            // (tyreB = tan(90 degrees / tyreC): the peak stands at a slip of 1)
    /// Set by the game: how wet the road is (0 to 1), and whether the left and the right wheels stand on the gravel (0 or 1).
    var wet: Float = 0.85, gravelL: Float = 0, gravelR: Float = 0
    /// Set by the game: the car is to stand (waiting for the level, over the line): a held brake does not become reverse.
    var parked = false
    /// Set by the game: the throttle pressed while the car is held at the line (0 to 1): the engine revs freely, no wheel turns. (Until 25 December GAS did nothing in the countdown.)
    var revs: Float = 0; private var revFoot: Float = 0
    /// The change down is heard as it is made: the throttle opened for a moment. (-old-blip: the revs jumped, but as silently as with a shut throttle.)
    var newBlip: Bool = DriveCar.feel("-old-blip")
    /// The rails: two lines `railGap` metres either side of a point of the road's middle, across its left-hand normal; the car's own half sizes.
    var railOn = false, railPoint = SIMD2<Float>(0, 0), railNormal = SIMD2<Float>(0, 1), railGap: Float = 5.5, halfLong: Float = 2.3, halfWide: Float = 1
    /// How hard a rail pushes at this moment (m/s2; 0: not touched), which one (+1 left), and with which end of the car.
    private(set) var railPush: Float = 0, railSide: Float = 1, railFront = true
    /// How hard the car scrapes along a rail (0 to 1), eased over a few hundredths of a second: sparks, sound and hands go by it.
    private(set) var scrape: Float = 0; private var grind: Float = 0, nosed: Float = 0
    /// The help a thumb on a screen needs, 0 (none) to 1: stability control and a wheel that follows a slide; traction control; anti-lock.
    var assist: Float = DriveCar.help("-esc", off: "-no-esc"), tcHelp: Float = DriveCar.help("-tc", off: "-no-tc"), absHelp: Float = DriveCar.help("-abs", off: "-no-abs")
    private static func help(_ flag: String, off: String) -> Float {
        let all: [String] = LaunchArgs.all
        if all.contains("-no-assist") || all.contains(off) { return 0 }
        guard let k = all.lastIndex(of: flag), k + 1 < all.count, let x = Float(all[k + 1]) else { return 1 }
        return clamp(x, 0, 1)
    }
    static func clamp(_ x: Float, _ lo: Float, _ hi: Float) -> Float { return x < lo ? lo : (x > hi ? hi : x) }
    /// The feel of 24 December, afternoon, part by part (-old-feel: all as it was that morning; -old-steer, -old-feet, -old-gears, -old-rail, -old-springs: one).
    var newSteer: Bool = DriveCar.feel("-old-steer"), newFeet: Bool = DriveCar.feel("-old-feet"), newGears: Bool = DriveCar.feel("-old-gears")
    var newRail: Bool = DriveCar.feel("-old-rail"), newSprings: Bool = DriveCar.feel("-old-springs")
    /// The evening of 25 December (helper "feel"; -feel-old: all of it as before): without the full help the thumb's change of side goes straight through the middle; the drawn wheel follows the hand
    /// a third sooner; the brake is squeezed instead of thrown on; the foot off the gas holds the car back as a real wing does; between 30 and 120 km/h the tyres may give all they have.
    var newFeel: Bool = DriveCar.feel("-feel-old")
    static func feel(_ old: String) -> Bool { let all: [String] = LaunchArgs.all; return !all.contains("-old-feel") && !all.contains(old) }
    /// The steering, the wing and the top speed since the afternoon of 24 December, made after Andrew's first drive by hand (-noon-car: as at noon).
    var newGuide: Bool = DriveCar.feel("-noon-car")
    /// Set by the game: the road's direction and bend here (rad; 1/m, to the left +), and its crest (1/m, below 0 on a hump).
    var roadYaw: Float = 0, roadBend: Float = 0, roadCrest: Float = 0
    /// Set by the game: the road's bend a tenth of a second ahead (what the wheel is turned for now), and the tightest of the next second and a half (1/m, no sign).
    var roadSoon: Float = 0, roadTight: Float = 0
    /// What the full help steers by: the place across the road it holds (m, left +), how fast it is to go across (m/s) and how that changes (m/s2); is it holding.
    private var lineAt: Float = 0, lineV: Float = 0, lineA: Float = 0, lineSum: Float = 0, lineOn = false
    /// How much of what the tyres can give sideways the road ahead will take at this speed (1: all).
    private(set) var roadNeeds: Float = 0
    /// What the hands ask at this moment (-1 to 1, left +).
    private var handNow: Float = 0
    /// The steering help: 1 full, 0.5 light, 0 none (DriveCar.wheel; the settings, or -lane-help X / -no-lane-help).
    var laneHelp: Float = DriveCar.help("-lane-help", off: "-no-lane-help")
    var speedKmh: Float { abs(u) * 3.6 }
    // The drivetrain: six gears and a final drive, the engine's torque at 0, 1000 ... 8000 revs a minute (575 N m, about 410 kW at
    // 7500), a paddle gearbox that changes up at 7700 rpm and down as the revs fall (sooner under braking, with a blip).
    static let ratios: [Float] = [3.15, 2.25, 1.72, 1.36, 1.12, 0.94]; static let finalDrive: Float = 3.65
    static let torqueAt: [Float] = [260, 330, 420, 500, 545, 570, 575, 550, 480]
    var wheelR: Float = 0.345
    private(set) var gearNow = 1; private(set) var rpm: Float = 900; private(set) var shiftT: Float = 0
    private var absT: Float = 0, blipT: Float = 0, bank: Float = 0, stillT: Float = 0; private(set) var thFoot: Float = 0, brFoot: Float = 0
    /// What the lane help asks at this moment, as a share of the tyres' side force (left +): the black box writes it down.
    private(set) var helped: Float = 0
    private var axNow: Float = 0, ayNow: Float = 0, sinceShift: Float = 9, gasFor: Float = 0, liftFor: Float = 0, letGo: Float = 9, sideWant: Float = 0, brakeUp = true
    /// The place in full (a Float holds a place 4 km from nought to half a millimetre only: at a walk the car would move by jerks). `pos` is it, rounded.
    private(set) var exact = SIMD2<Double>(0, 0); private var shown = SIMD2<Float>(0, 0)
    /// Each wheel's own speed (rad/s; front left, front right, rear left, rear right) and the angle it is drawn at.
    private(set) var wheelW = SIMD4<Float>(0, 0, 0, 0); var wheelAngle = [Float](repeating: 0, count: 4)
    /// The electronics at work this step: anti-lock, traction control, stability control.
    private(set) var absOn = false, tcOn = false, escOn = false
    /// How hot the brake discs are, front (x) and rear (y): 0 cold; from about 0.45 they glow.
    private(set) var brakeHeat = SIMD2<Float>(0, 0)
    private(set) var wheelSlip: Float = 0
    /// How fast each tyre rubs over the road (m/s; 0 while it grips): smoke, marks, squeal and the hands go by it.
    private(set) var rub = SIMD4<Float>(0, 0, 0, 0)
    /// The start as a powerful car makes it: full gas from a stand spins the rear wheels for a moment, by as much as the traction help lets them (the full steering help: a metre
    /// or two a second, "light" twice, "off" three times that). -old-launch: no wheel ever spins (as until 25 December).
    var bites: Bool = DriveCar.feel("-old-launch")
    /// The clutch as it comes in: 1 let in with the engine revving at the line, less from idle; 0 once the car rolls.
    private var clutch: Float = 0
    /// The engine's torque at this moment (N m): it twists the body on its springs as it is given (a rev rocks a standing car).
    private(set) var engineTorque: Float = 0
    var gear: Int { u < -0.3 ? -1 : (abs(u) < 0.5 && throttle < 0.05 ? 0 : gearNow) }

    init() { let w = restLoad; load = w }
    /// What each tyre carries when the car stands (N).
    private var restLoad: SIMD4<Float> {
        let f: Float = m * g * b / (a + b) * 0.5, q: Float = m * g * a / (a + b) * 0.5
        return SIMD4<Float>(f, f, q, q)
    }
    /// A tyre's pull against its slip, both scaled to 1.
    private static func shape(_ rho: Float) -> Float { return sin(tyreC * atan(tyreB * rho)) }
    private static func torque(_ revs: Float) -> Float {
        if revs > 8200 { return 0 }
        let k: Float = clamp(revs / 1000, 0, 7.999); let i: Int = Int(k); let part: Float = k - Float(i)
        return torqueAt[i] + (torqueAt[i + 1] - torqueAt[i]) * part
    }
    /// How far the rear tyres are past their grip (0 to 1) at this slip angle, as the help counts it.
    private func sliding(_ tail: Float, _ au: Float) -> Float {
        let past: Float = DriveCar.clamp((abs(tail) - 0.06) / 0.06, 0, 1), fast: Float = DriveCar.clamp((au - 6) / 5, 0, 1)
        return past * fast * assist
    }
    /// How far the front wheels turn at full steering at this speed (radians): full lock at a walk, falling quickly with speed, so that a
    /// tap of an arrow turns the car 3 to 5 degrees at any speed.
    func lock(at au: Float) -> Float { return 0.5 / (1 + pow(au / 10, 1.2)) }

    /// The wheel for what the hands ask (-1 to 1, left +), in three ways (laneHelp; "Steering help" in the settings):
    /// Off: `ask` is a share of the side force the tyres can give, so half an arrow is half a corner at any speed.
    /// Light: the same, less of it the faster the car; let go, the wheel lines the car up with the road, gently.
    /// Full (what one starts with): an arrow says how fast to move across the road. The car takes an angle to the road that brings it over at up to
    /// 5.5 m/s, follows the road's bend with that angle, and is along the road again as soon as the thumb is lifted. Close to a rail it comes in
    /// slower and slower. Below 15 km/h, and turned far from the road, it is the plain wheel of `off`.
    /// In all three the side force builds up no faster than a hand turns a wheel, whatever it comes from (an arrow, a stick, a tilt), and the angle follows
    /// from the bend that force makes at this speed and how far each axle has to slip for it; the car's own turning is brought to that bend.
    private func wheel(_ ask: Float, _ au: Float, _ dt: Float) -> Float {
        let down: Float = 0.5 * 1.225 * clA * u * u / m; let most: Float = muDry * damp * (g + down) * 0.93          // m/s2
        let share: Float = abs(ask); let v2: Float = max(au * au, 4); let full: Bool = laneHelp > 0.75, light: Bool = laneHelp > 0.01 && !full
        let raw: Float = ask * (light ? min(most, max(9.5, most * (1.1 - au / 60))) : most); var want: Float = raw, plain: Float = raw
        letGo = share < 0.02 ? letGo + dt : 0
        if full || light {
            let course: Float = yaw + atan2(v, max(u, 1)) - roadYaw; let off: Float = atan2(sin(course), cos(course))
            let turned: Float = DriveCar.clamp((1.15 - abs(off)) / 0.35, 0, 1), moving: Float = DriveCar.clamp((u - 3) / 3, 0, 1); let near: Float = turned * moving
            if full && railOn && abs(off) < 1.2 {                   // (at a walk too: the plain wheel does not turn the nose into a rail that is close)
                let place: Float = simd_dot(pos - railPoint, railNormal), nose: Float = halfLong * abs(sin(off)); let room: Float = railGap - halfWide - nose - (ask > 0 ? place : -place)
                plain = raw * DriveCar.clamp(room / 1.2, 0, 1); want = plain
            }
            if full && near > 0 {
                var over: Float = ask * min(5.2, 0.6 * u)                                                            // m/s across the road
                if railOn {
                    let place: Float = simd_dot(pos - railPoint, railNormal), room: Float = railGap - halfWide - 0.12; let toLeft: Float = room - place, toRight: Float = room + place
                    let away: Float = -1.2 * (1 - share); over = min(over, max(away, toLeft * 1.05 + 0.15 * share)); over = max(over, -max(away, toRight * 1.05 + 0.15 * share))
                }
                let angle: Float = asin(DriveCar.clamp(over / max(u, 3), -0.6, 0.6)); let firm: Float = min(8.5, 0.85 * u); let push: Float = DriveCar.clamp((angle - off) * u / 0.30, -firm, firm)
                let follow: Float = DriveCar.clamp(0.9 * roadBend * u * u, -7.5, 7.5); want = plain + (push + follow - plain) * near
            } else if light && near > 0 {
                let since: Float = DriveCar.clamp((letGo - 0.12) / 0.5, 0, 1); let line: Float = DriveCar.clamp(-off * u / 0.9, -2.2, 2.2), follow: Float = DriveCar.clamp(0.5 * roadBend * u * u, -2.5, 2.5)
                want += (line * since + follow * (1 - share)) * near
            }
        }
        helped = (want - raw) / most
        // no jerk, from no source: a firm hand's 42 m/s3 going in, 70 coming back
        let going: Float = want * sideWant >= 0 && abs(want) > abs(sideWant) ? 42 : 70; sideWant += DriveCar.clamp(want - sideWant, -going * dt, going * dt)
        let part: Float = DriveCar.clamp(sideWant / most, -0.94, 0.94)
        let bent: Float = DriveCar.clamp(part * most / v2, -0.2, 0.2)
        let front: Float = slipF * DriveCar.slipFor(part), rear: Float = slipR * DriveCar.slipFor(part * 0.94); let rolling: Float = DriveCar.clamp((au - 2) / 6, 0, 1)
        let late: Float = DriveCar.clamp(bent * u - r, -0.6, 0.6) * 0.12 * rolling
        return DriveCar.clamp(atan((a + b) * bent) + (front - rear) * rolling + late, -0.5, 0.5)
    }
    /// What the tyres can give sideways at this speed (m/s2): the wing's push with it, a tyre's lesser grip under more load, the stones under one side.
    private var sideMost: Float {
        let down: Float = 0.5 * 1.225 * clA * u * u / m; let tired: Float = DriveCar.clamp(1 - sens * down / g, 0.75, 1), stones: Float = 1 - 0.175 * (gravelL + gravelR)
        return muDry * damp * (g + down) * tired * stones * 0.95
    }

    /// The wheel since the afternoon of 24 December. The three ways of `wheel` are the same; new are
    /// - at a walk: the car turns by at most 30 degrees a second at any speed under 60 km/h, and the wheel is turned at a hand's pace (30 degrees of the road
    ///   wheels a second at a walk, quicker as the angles get smaller with speed), in every way;
    /// - full: the car holds a place across the road, not only a direction along it. An arrow moves that place, as softly as a car can follow; let go, it stays.
    ///   The road's bend is steered from a tenth of a second ahead and in full, up to all the tyres can give, so no thumb is needed in a bend.
    private func guide(_ ask: Float, _ au: Float, _ dt: Float) -> Float {
        let brave: Float = newFeel ? 0.20 * DriveCar.clamp((au - 8) / 12, 0, 1) : 0; let most: Float = sideMost, calm: Float = (0.52 + brave) * au + 0.25; let firm: Float = min(most, calm); let v2: Float = max(au * au, 4), share: Float = abs(ask)
        let full: Bool = laneHelp > 0.75, light: Bool = laneHelp > 0.01 && !full
        // (light: the arrow's share is on top of what a bend to that side takes; it was not, and at 300 km/h the outer rail of a bend could not be left)
        let into: Float = max(0, roadSoon * u * u * (ask > 0 ? 0.8 : -0.8)); let raw: Float = ask * (light ? min(firm, max(9.5, most * (1.1 - au / 60)) + into) : firm); var want: Float = raw, led: Float = 0
        letGo = share < 0.02 ? letGo + dt : 0
        let course: Float = yaw + atan2(v, max(u, 1)) - roadYaw; let off: Float = atan2(sin(course), cos(course))
        let turned: Float = DriveCar.clamp((1.15 - abs(off)) / 0.35, 0, 1), moving: Float = DriveCar.clamp((u - 2.5) / 3, 0, 1); let near: Float = turned * moving
        let place: Float = railOn ? simd_dot(pos - railPoint, railNormal) : lineAt; let room: Float = railGap - halfWide - halfLong * abs(sin(yaw - roadYaw)) - 0.15          // (its corners stay off the steel)
        if full && railOn && abs(off) < 1.2 {                       // (at a walk: the plain wheel does not turn the nose into a rail that is close)
            let nose: Float = halfLong * abs(sin(off)); let left: Float = railGap - halfWide - nose - (ask > 0 ? place : -place); want = raw * DriveCar.clamp(left / 1.2, 0, 1)
        }
        if full && near > 0 {
            let across: Float = u * sin(yaw - roadYaw) + v * cos(yaw - roadYaw); let bend: Float = roadSoon * u * u
            if !lineOn { lineOn = true; lineAt = place; lineV = across; lineA = 0; lineSum = 0 }
            // how fast it is to go across: 5 m/s at most (4 at 290 km/h and more: a slant of 2.8 degrees), less at a walk (13 degrees), and slower and slower toward a rail
            let quickest: Float = 5.0 - 1.0 * DriveCar.clamp((au - 40) / 40, 0, 1); var over: Float = ask * min(quickest, 0.22 * u)
            if railOn {
                // (held, an arrow takes the car over the stones up to a hand's breadth from the steel; let go there, it comes back onto the asphalt)
                // (never faster than it can be stopped again before the steel, on the stones and in the bend to come)
                let away: Float = -min(1.2, 0.05 * u + 0.1) * (1 - share), wide: Float = room - max(0.35, room - 3.0) * (1 - share), toLeft: Float = wide - place, toRight: Float = wide + place; let stop: Float = min(6, max(1, 0.8 * most - roadTight * u * u))
                let fastL: Float = min(toLeft * 1.05, (stop * max(0, toLeft)).squareRoot()), fastR: Float = min(toRight * 1.05, (stop * max(0, toRight)).squareRoot())
                over = min(over, max(away, fastL + 0.05 * share)); over = max(over, -max(away, fastR + 0.05 * share))
            }
            // the held place goes there with a push that swells and ebbs, never more than the tyres have left beside the bend
            let brisk: Float = DriveCar.clamp((au - 15) / 45, 0, 1); let spare: Float = min(8.5 - 2 * brisk, firm * 0.9); let low: Float = max(-spare, min(-1.5, -most - bend)), high: Float = min(spare, max(1.5, most - bend)); let w: Float = share < 0.6 ? 9 - 1.5 * brisk : 10 - brisk
            let jerk: Float = DriveCar.clamp(w * w * (over - lineV) - 2 * w * lineA, -120, 120); lineA = DriveCar.clamp(lineA + jerk * dt, low, high); lineV += lineA * dt
            // (while an arrow is down, and until the car goes along the road again, the place goes with it; from then on it is held)
            if railOn && (share > 0.02 || (abs(across) > 0.4 && letGo < 1)) { lineAt = place + 0.08 * lineV; lineSum *= 1 - min(1, 3 * dt) } else { lineAt += lineV * dt }
            if railOn { lineAt = DriveCar.clamp(lineAt, -room, room); lineAt = DriveCar.clamp(lineAt, place - 0.7, place + 0.7) }
            let astray: Float = railOn ? lineAt - place : 0; lineV = DriveCar.clamp(lineV, across - 2.5, across + 2.5)
            lineSum = DriveCar.clamp(lineSum + 3 * astray * dt, -2, 2)          // (what pulls all the time: stones under one side, the road's lean)
            let hold: Float = DriveCar.clamp(lineSum + 3.4 * astray + 3.5 * (lineV - across), -8.5, 8.5) * min(1, firm / 8)
            led = DriveCar.clamp(lineA + hold + bend, -most, most)
            // (at a walk the car lines up with the road again unhurried: the wheel does not swing over to the other side when the thumb lets go; beside a rail it does what it must)
            if share < 0.6 && au < 16 {
                let clear: Float = DriveCar.clamp((across > 0 ? room - place : room + place) - 0.4, 0, 1); let soft: Float = firm * (1 - 0.65 * clear * DriveCar.clamp((16 - au) / 9, 0, 1))
                if led * across < 0 { led = DriveCar.clamp(led, -soft, soft) }
            }
            want += (led - want) * near
        } else { lineOn = false }
        if light && near > 0 {
            let since: Float = DriveCar.clamp((letGo - 0.12) / 0.5, 0, 1); let line: Float = DriveCar.clamp(-off * u / 0.9, -2.2, 2.2), follow: Float = DriveCar.clamp(0.8 * roadSoon * u * u, -0.8 * most, 0.8 * most)
            want += (line * since + follow * (1 - share)) * near
        }
        helped = (want - raw) / most
        let goingIn: Float = newFeel ? 56 : 42, comingBack: Float = newFeel ? 95 : 70, going: Float = want * sideWant >= 0 && abs(want) > abs(sideWant) ? goingIn : comingBack; let extra: Float = newFeel ? 26 : 40; let quick: Float = min(going + (full ? extra * near : 0), 3 * au + 5)          // (at a walk slower: the car's turning would snap from nothing to 27 degrees a second within a tenth)
        sideWant += DriveCar.clamp(want - sideWant, -quick * dt, quick * dt)
        let part: Float = DriveCar.clamp(sideWant / most, -0.95, 0.95); let bent: Float = DriveCar.clamp(part * most / v2, -0.2, 0.2)
        let front: Float = slipF * DriveCar.slipFor(part), rear: Float = slipR * DriveCar.slipFor(part * 0.94); let rolling: Float = DriveCar.clamp((au - 2) / 8, 0, 1)
        let late: Float = DriveCar.clamp(bent * u - r, -0.6, 0.6) * 0.12 * rolling
        return DriveCar.clamp(atan((a + b) * bent) + (front - rear) * rolling + late, -0.5, 0.5)
    }
    /// What to ask of the wheel (-1 to 1) for a bend of this many 1/m at the speed the car has.
    func ask(for bend: Float) -> Float {
        if !newSteer { return clampOne(atan((a + b) * bend) / max(lock(at: abs(u)), 0.01)) }
        if newGuide { let brave: Float = newFeel ? 0.20 * DriveCar.clamp((abs(u) - 8) / 12, 0, 1) : 0; let calm: Float = (0.52 + brave) * abs(u) + 0.25; return clampOne(bend * max(u * u, 4) / min(sideMost, calm)) }
        let down: Float = 0.5 * 1.225 * clA * u * u / m; let most: Float = muDry * damp * (g + down) * 0.93
        return clampOne(bend * max(u * u, 4) / most)
    }
    private func clampOne(_ x: Float) -> Float { return max(-1, min(1, x)) }
    /// The slip (1: at its peak) at which a tyre gives this share of its peak.
    private static func slipFor(_ part: Float) -> Float { return tan(asin(clamp(part, -0.985, 0.985)) / tyreC) / tyreB }

    /// The car stands: all that moves in it comes to rest.
    func rest() {
        u = 0; v = 0; r = 0; steer = 0; ax = 0; ay = 0; axNow = 0; ayNow = 0; thFoot = 0; brFoot = 0; stillT = 0; bank = 0; gearNow = 1; rpm = 900; shiftT = 0; blipT = 0; sinceShift = 9; gasFor = 0; liftFor = 0; letGo = 9; sideWant = 0; brakeUp = true; helped = 0; lineOn = false; roadNeeds = 0
        wheelW = SIMD4<Float>(0, 0, 0, 0); railPush = 0; scrape = 0; grind = 0; nosed = 0; wheelSlip = 0; engineTorque = 0; slide = 0; rub = SIMD4<Float>(0, 0, 0, 0); clutch = 0.55; settle()
    }

    /// The game has put the car somewhere (`pos` was set): the full place follows.
    func placed() { if pos != shown { exact = SIMD2<Double>(Double(pos.x), Double(pos.y)); shown = pos } }

    /// `dt` seconds of driving, in fixed steps of 1/120 s (what is left over waits for the next frame). `road`: the road under each
    /// wheel, above (+) or below the chassis plane (m).
    func advance(_ dt: Float, throttleIn: Float, brakeIn: Float, steerIn: Float, road: [Float]) {
        throttle = throttleIn; brake = brakeIn
        guard road.count == 4, dt > 0 else { return }
        let under = SIMD4<Float>(road[0], road[1], road[2], road[3])
        bank += dt; let whole: Float = (bank * 120 + 0.01).rounded(.down); let n: Int = min(12, max(0, Int(whole)))
        bank = max(0, bank - Float(n) / 120); if bank > 1.0 / 120 { bank = 0 }
        if n == 0 { return }
        placed()
        for _ in 0..<(n * 4) { step(1.0 / 480, throttleIn, brakeIn, steerIn, under) }
    }

    private func step(_ dt: Float, _ thIn: Float, _ brIn: Float, _ steerIn: Float, _ road: SIMD4<Float>) {
        let L: Float = a + b, half: Float = track * 0.5; let sg: Float = u >= 0 ? 1 : -1; let au: Float = abs(u); let R: Float = wheelR
        // a foot takes a tenth of a second to press a pedal
        // (a good driver's: the first half at once, the rest squeezed; and just before the car stands the brake is eased, so that it stops without a jerk)
        let gasRate: Float = !newFeet ? 10 : (thFoot < 0.5 ? 12 : 4.5), squeeze: Float = brFoot < 0.35 ? 14 : 5, brakeRate: Float = !newFeet ? 8 : (newFeel ? squeeze : (brFoot < 0.6 ? 14 : 6))
        let gasOff: Float = racing ? 9 : 14, brakeOff: Float = racing ? 6.5 : 14
        thFoot += DriveCar.clamp(thIn - thFoot, -gasOff * dt, gasRate * dt); brFoot += DriveCar.clamp(brIn - brFoot, -brakeOff * dt, brakeRate * dt)
        var th: Float = thFoot; let br: Float = newFeet && u > 0 && stillT < 0.1 ? brFoot * DriveCar.clamp((0.3 + 0.3 * au) * (racing ? 0.62 : 1), 0, 1) : brFoot
        if newFeet && br > 0.05 && u > 0.3 { th *= 1 - br }                      // (both pedals: the brake wins)
        if newGuide {
            // The game's road goes on turning between two frames: at 324 km/h by a tenth of a degree.
            roadYaw += roadBend * u * dt
            // Full help: where the road ahead will take more than the tyres can give at this speed, the foot comes off, gently. And no faster than 325 km/h.
            roadNeeds = roadTight * u * u / max(sideMost, 1)
            if laneHelp > 0.75 && u > 15 { th *= DriveCar.clamp((1.04 - roadNeeds) / 0.12, 0, 1) }
            th *= DriveCar.clamp((90.6 - u) / 1.0, 0, 1)
        }

        // Steering: less lock with speed; never far past the angle at which the front tyres grip best (more only scrubs); when the
        // tail steps out and the driver is not holding full lock, the wheel turns into the slide as a wheel let go does; and while
        // the tail slides, the wheel is not let turn it further round.
        let sIn: Float = DriveCar.clamp(steerIn, -1, 1); handNow = sIn; var target: Float = newSteer ? (newGuide ? guide(sIn, au, dt) : wheel(sIn, au, dt)) : sIn * lock(at: au)
        let flow: Float = atan2(v + a * r, max(au, 3)); let beta: Float = abs(atan2(v, max(au, 3)))
        let tail: Float = atan2(v - b * r, max(au, 2.5)); let slip: Float = sliding(tail, au); escOn = slip > 0.05
        var w: Float = DriveCar.clamp((beta - 0.05) / 0.09, 0, 1); w = w * w * (3 - 2 * w)
        if u > 6 {
            let into: Float = DriveCar.clamp(flow, -0.42, 0.42)
            target += (1 - abs(sIn)) * w * into * assist
            let lim: Float = slipF * (0.95 + 0.7 * (1 - assist)); let held: Float = lim * (1 - 1.4 * slip)
            let low: Float = flow - (tail > 0 ? held : lim), high: Float = flow + (tail < 0 ? held : lim)
            target = DriveCar.clamp(target, low, high)
        }
        let hand: Float = newGuide ? 0.75 + 3.25 * DriveCar.clamp((au - 4) / 14, 0, 1) : (newSteer ? 4.0 : 2.4); let rate: Float = (hand + 2.6 * w) * dt
        steer += DriveCar.clamp(target - steer, -rate, rate)

        // What each tyre carries: its spring's push, and what the wheels and axles themselves move over; and what it can hold with it.
        let un: Float = m - ms; let dLong: Float = un * axNow * h / L * 0.5, dSide: Float = un * ayNow * h / track * 0.5
        let rest0: SIMD4<Float> = restLoad; let base: Float = muDry * damp
        var cap = SIMD4<Float>(0, 0, 0, 0)
        for i in 0..<4 {
            let ahead: Float = i < 2 ? -dLong : dLong, aside: Float = i % 2 == 0 ? -dSide : dSide
            let fz: Float = max(0, load[i] + ahead + aside)
            let ground: Float = 1 - 0.35 * (i % 2 == 0 ? gravelL : gravelR), wide: Float = i < 2 ? 1 : muRear
            let tired: Float = DriveCar.clamp(1 - sens * (fz / rest0[i] - 1), 0.7, 1.12)
            cap[i] = base * ground * wide * tired * fz
        }

        // How each tyre moves over the road: its slip along and sideways (1: where it pulls most), and what is left of its grip along
        // the road beside what the corner takes.
        let cs: Float = cos(steer), sn: Float = sin(steer)
        var vl = SIMD4<Float>(0, 0, 0, 0), den = SIMD4<Float>(1, 1, 1, 1), nx = SIMD4<Float>(0, 0, 0, 0), ny = SIMD4<Float>(0, 0, 0, 0), room = SIMD4<Float>(0, 0, 0, 0)
        for i in 0..<4 {
            let px: Float = i < 2 ? a : -b, py: Float = i % 2 == 0 ? half : -half
            let vx: Float = u - py * r, vy: Float = v + px * r
            let along: Float = i < 2 ? vx * cs + vy * sn : vx, across: Float = i < 2 ? vy * cs - vx * sn : vy
            let d: Float = max(abs(along), 2.5); vl[i] = along; den[i] = d
            nx[i] = (wheelW[i] * R - along) / d / slipX; ny[i] = -across / d / (i < 2 ? slipF : slipR)
            let q: Float = DriveCar.shape(min(abs(ny[i]), 1)); let left: Float = max(1 - q * q, 0.03)
            room[i] = cap[i] * left.squareRoot()
        }
        // (going straight, or with one side on gravel, both wheels of an axle get what the weaker one can hold: the car stays straight)
        let bend: Float = min(1, abs(ayNow) / 3) * (1 - abs(gravelL - gravelR))
        let weakF: Float = min(room[0], room[1]), weakR: Float = min(room[2], room[3])
        var hold = SIMD4<Float>(0, 0, 0, 0)
        for i in 0..<4 { let weak: Float = i < 2 ? weakF : weakR; hold[i] = weak + (room[i] - weak) * bend }

        // The engine and the gearbox; the brakes.
        var drive: Float = 0, frontBrake: Float = 0, rearBrake: Float = 0
        absOn = false; tcOn = false; wheelSlip = 0; blipT = max(0, blipT - dt)
        let atRest: Bool = (au < 0.3 || u < 0) && br > 0.1 && th < 0.1
        stillT = atRest ? stillT + dt : 0
        // reverse: the brake pressed anew at a stand (0.15 s), or simply kept down a second and a half; a car braked to a stop does not start backwards
        if brIn < 0.1 { brakeUp = true } else if u > 0.5 { brakeUp = false }
        // (standing, the clutch is ready to bite, harder the higher the engine is held at the line; the first half second of gas spends it)
        if au < 0.4 && th < 0.1 { clutch = max(0.55 + 0.45 * revFoot, clutch - 0.5 * dt) } else if th > 0.5 || au > 4 { clutch = max(0, clutch - 1.1 * dt) }
        let fullHelp: Bool = laneHelp > 0.75; let byHelp: Float = fullHelp ? 2.4 : (laneHelp > 0.01 ? 4.2 : 6.5), kept: Float = 0.35 + 0.65 * tcHelp; let spins: Float = bites ? byHelp * kept : 0          // (m/s the tyres may run ahead of the road at the start)
        let slowly: Float = DriveCar.clamp((13 - au) / 9, 0, 1), bite: Float = 0.45 + 0.55 * min(1, clutch * 1.6), less: Float = fullHelp ? 0.8 : 0.35; let straight: Float = 1 - less * abs(sIn)
        var launch: Float = spins * th; launch *= slowly * bite; launch *= straight          // (turning, less of it: the tail stays behind the car)
        let reversing: Bool = stillT > (newFeet ? (brakeUp ? 0.15 : 1.5) : 0.45) && !parked
        if reversing {
            drive = u > -8 ? -4_500 * R * br : 0; gearNow = 1; rpm += (1800 - rpm) * min(1, dt * 6); engineTorque = 0; enginePull = 0.3 * br
        } else {
            let roadRpm: Float = au / R * 9.5493
            shiftT = max(0, shiftT - dt)
            if shiftT == 0 { changeGear(roadRpm, th, br) }
            let gearing: Float = DriveCar.ratios[gearNow - 1] * DriveCar.finalDrive
            let turning: Float = max(0, (wheelW[2] + wheelW[3]) * 0.5) * 9.5493
            let slipRpm: Float = 900 + 2600 * th * max(0, 1 - au / 9)          // pulling away, the clutch slips
            // held at the line the engine is free: up in a third of a second, down in one
            let free: Bool = parked && au < 0.5 && newBlip; revFoot += DriveCar.clamp((free ? revs : 0) - revFoot, -7 * dt, 9 * dt)
            let rpmWant: Float = free ? 900 + 5900 * revFoot : max(slipRpm, turning * gearing); let chase: Float = free ? (rpmWant > rpm ? 9 : 3.2) : (blipT > 0 ? 30 : 14)
            rpm += (rpmWant - rpm) * min(1, dt * (newGears && shiftT > 0 ? 32 : chase))       // (the revs fall to the next gear's within the change)
            let cut: Float = shiftT > 0 ? 0.1 : 1
            engineTorque = th * DriveCar.torque(rpm) * cut * (1 - 0.6 * slip); enginePull = th * cut
            drive = engineTorque * gearing * 0.9
            if bites && gearNow == 1 && u > -0.5 { drive *= 1 + 0.85 * clutch * th }          // (what the turning engine itself gives as the clutch bites)
            let lean: Float = min(1, abs(ayNow) / 8)
            if newBlip && blipT > 0 && th < 0.5 { enginePull = max(enginePull, 0.62 * min(1, blipT / 0.05)) }
            if free { enginePull = max(enginePull, 0.75 * revFoot); engineTorque = 0.35 * revFoot * DriveCar.torque(rpm) }          // (it rocks the standing car a little)
            if u > 1 {                                                         // engine braking, easing in as the throttle closes, less in a corner
                let closed: Float = max(0, 1 - th / 0.15); let inner: Float = 1 - 0.8 * lean
                drive -= (25 + 0.011 * rpm) * gearing * closed * inner
            }
            let press: Float = br * brakeMax * 0.5 * R
            frontBrake = press * 0.62; rearBrake = press * 0.38 * (1 - 0.5 * lean)
        }
        absT += dt; if absT > 400 { absT -= 400 }
        let gearing: Float = DriveCar.ratios[gearNow - 1] * DriveCar.finalDrive
        let rearInertia: Float = 1.6 + 0.06 * gearing * gearing                 // (a rear wheel turns half the engine with it)
        let lockMost: Float = 60 + 0.2 * abs(drive); let lockT: Float = DriveCar.clamp(150 * (wheelW[2] - wheelW[3]), -lockMost, lockMost)

        // The tyres' forces, and each wheel's own turning (solved with the force it causes, so that it is steady at any speed).
        var sumX: Float = 0, sumY: Float = 0, sumTurn: Float = 0, heatF: Float = 0, heatR: Float = 0, worst: Float = 0
        for i in 0..<4 {
            let rear: Bool = i >= 2, left: Bool = i % 2 == 0
            let px: Float = rear ? -b : a, py: Float = left ? half : -half
            var push: Float = 0, stop: Float = rear ? rearBrake : frontBrake
            if rear {
                push = drive * 0.5
                if tcHelp > 0 || drive < 0 {
                    let free: Float = launch / (den[i] * slipX)                  // (as a slip, like nx)
                    let over: Float = DriveCar.clamp((abs(nx[i]) - 1.2 - free) * 1.5, 0, 0.95)
                    let more: Float = 1 + 0.35 * min(1, launch); let grip: Float = 0.98 * hold[i] * more * (1 - over) + 40; let most: Float = grip * R * (1 + 4 * (1 - tcHelp))
                    if push > most { wheelSlip = max(wheelSlip, push / max(most, 1) - 1); push = most; tcOn = true }
                    else if push < -most { push = -most }
                }
                push += left ? -lockT : lockT
            }
            if stop > 0 {
                let way: Float = vl[i] >= 0 ? 1 : -1; let over: Float = DriveCar.clamp((-nx[i] * way - 1.2) * 2, 0, 0.9)
                let beat: Float = left ? absT * 75 : absT * 75 + 1.9               // (the two sides' valves are not in step)
                let share: Float = (newFeet ? (racing ? 0.965 : 0.93) : 0.80) + 0.03 * sin(beat); let most: Float = share * hold[i] * (1 - over) * R * (1 + 4 * (1 - absHelp))
                if stop > most && au > 2 { stop = most; absOn = true }
            }
            // stability control brakes the front wheel that turns the car against its slide
            if slip > 0 && i == (tail < 0 ? 0 : 1) { stop += slip * 0.6 * cap[i] * R }
            let rho: Float = (nx[i] * nx[i] + ny[i] * ny[i]).squareRoot() + 1e-4
            let stiff: Float = cap[i] * DriveCar.shape(rho) / rho; let kx: Float = stiff / slipX / den[i]
            let own: Float = rear ? rearInertia : 1.5; let soft: Float = own + dt * R * R * kx
            var turn: Float = (own * wheelW[i] + dt * (push + R * kx * vl[i])) / soft
            if stop > 0 { let d: Float = dt * stop / soft; turn = turn > 0 ? max(0, turn - d) : min(0, turn + d) }
            wheelW[i] = turn
            var fx: Float = kx * (turn * R - vl[i]), fy: Float = stiff * ny[i]
            let all: Float = (fx * fx + fy * fy).squareRoot()
            if all > cap[i] && all > 0 { fx *= cap[i] / all; fy *= cap[i] / all }
            var bx: Float = rear ? fx : fx * cs - fy * sn; let by: Float = rear ? fy : fx * sn + fy * cs
            let stones: Float = left ? gravelL : gravelR
            bx -= (47 + 340 * stones) * sg * min(1, au / 0.3)                    // rolling, and the drag of stones
            sumX += bx; sumY += by; sumTurn += px * by - py * bx
            if rear { heatR += stop * abs(turn); worst = max(worst, rho) } else { heatF += stop * abs(turn) }
            // (past its peak it rubs; before it the tread only bends)
            let rubX: Float = turn * R - vl[i], rubY: Float = ny[i] * den[i] * (rear ? slipR : slipF); let past: Float = DriveCar.clamp((rho - 1.05) / 0.6, 0, 1) * min(1, cap[i] / 900)
            let rubs2: Float = rubX * rubX + rubY * rubY; let rubsNow: Float = rubs2.squareRoot() * past; rub[i] += (rubsNow - rub[i]) * min(1, dt * 70)
        }
        if bites { let turns: Float = abs(wheelW[2] + wheelW[3]) * R * 0.5, most: Float = max(rub[2], rub[3]); wheelSlip = turns > 1.05 * max(au, 0.5) ? min(1, most / 4) : 0 }
        // (foot off the gas a real wing and floor hold the car back harder than this car's usual drag, which is kept low for the top speed he likes)
        let lifted: Float = newFeel && racing ? 0.24 * DriveCar.clamp(1 - th / 0.35, 0, 1) : 0; sumX -= 0.5 * 1.225 * (cdA + lifted) * u * au
        axNow = sumX / m; ayNow = sumY / m
        u += (axNow + v * r) * dt; v += (ayNow - u * r) * dt; r += sumTurn / iz * dt
        rail(dt, th)
        if railPush > 0 { grind = min(1, 0.3 + railPush / 45) * min(1, au / 5) } else { grind = max(0, grind - dt * 12) }
        scrape += (grind - scrape) * min(1, dt * (grind > scrape ? 45 : 11))
        if au < 0.25 && th < 0.02 && !reversing {                                  // standing: every part of it comes to rest and stays there
            let k: Float = max(0, 1 - 12 * dt); u *= k; v *= k; r *= k
            if abs(u) < 0.004 && abs(v) < 0.004 && abs(r) < 0.004 { u = 0; v = 0; r = 0; wheelW = SIMD4<Float>(0, 0, 0, 0); axNow = 0; ayNow = 0 }
        }
        let ease: Float = min(1, dt * 8); ax += (axNow - ax) * ease; ay += (ayNow - ay) * ease
        let bodySlip: Float = abs(atan2(v, max(abs(u), 1))) * 4; let past: Float = u > 1 ? max(0, worst - 1) * 0.5 : 0
        slide = min(1, bodySlip + past)
        let c: Float = cos(yaw), s: Float = sin(yaw); let wx: Float = c * u - s * v, wy: Float = s * u + c * v
        if newSteer { exact.x += Double(wx) * Double(dt); exact.y += Double(wy) * Double(dt); pos = SIMD2<Float>(Float(exact.x), Float(exact.y)) } else { pos += SIMD2<Float>(wx, wy) * dt; exact = SIMD2<Double>(Double(pos.x), Double(pos.y)) }
        shown = pos; yaw += r * dt
        spin += u / R * dt; if spin > 1000 || spin < -1000 { spin = spin.truncatingRemainder(dividingBy: 2 * .pi) }
        // the brakes' heat: what they turn to heat, less what the air carries off (faster at speed)
        let cool: Float = 0.10 + 0.0035 * au
        let hotF: Float = brakeHeat.x + (heatF / 1_100_000 - cool * brakeHeat.x) * dt, hotR: Float = brakeHeat.y + (heatR / 1_100_000 - cool * brakeHeat.y) * dt
        brakeHeat = SIMD2<Float>(DriveCar.clamp(hotF, 0, 1.4), DriveCar.clamp(hotR, 0, 1.4))
        springs(dt, road)
    }

    private func changeGear(_ roadRpm: Float, _ th: Float, _ br: Float) {
        let fd: Float = DriveCar.finalDrive
        let up: Float = roadRpm * DriveCar.ratios[gearNow - 1] * fd                       // the revs in this gear,
        let dn: Float = gearNow > 1 ? roadRpm * DriveCar.ratios[gearNow - 2] * fd : 0      // in the one below,
        let nx: Float = gearNow < 6 ? roadRpm * DriveCar.ratios[gearNow] * fd : 0          // and in the one above
        let dnAt: Float = br > 0.1 ? 6200 : 4300
        if newGears { pickGear(up, dn, nx, th, br); return }
        if gearNow < 6, up > 7700 { gearNow += 1; shiftT = 0.09 }
        else if gearNow > 1, dn < dnAt { gearNow -= 1; shiftT = 0.07; blipT = 0.16 }
        else if gearNow < 6, th < 0.4, br < 0.1, up > 5200, nx > 3000 { gearNow += 1; shiftT = 0.09 }     // cruising: a higher gear
        else if gearNow > 1, th > 0.85, dn < 6800 { gearNow -= 1; shiftT = 0.07; blipT = 0.16 }             // foot down: kick-down
    }

    /// The gears as a good automatic of a sports car picks them. It changes up at 7700 and, under the brakes, down as soon as the lower gear
    /// is in reach, one at a time, each with time to be heard. A throttle let go keeps its gear (the engine holds the car back); only after a
    /// second and a half without either pedal does it settle into a higher one. A throttle on and off to hold a speed changes nothing: it
    /// kicks down only when the foot stays down and the revs are low.
    private func pickGear(_ up: Float, _ dn: Float, _ nx: Float, _ th: Float, _ br: Float) {
        let tick: Float = 1.0 / 480; sinceShift += tick; gasFor = th > 0.8 ? gasFor + tick : 0; liftFor = th < 0.3 && br < 0.1 ? liftFor + tick : 0
        var next: Int = 0
        if up > 7700 { next = 1 }
        else if br > 0.1 && dn < 6400 && dn > 0 && sinceShift > 0.24 { next = -1 }
        else if br <= 0.1 && dn < 3700 && dn > 0 && sinceShift > 0.3 { next = -1 }
        else if gasFor > 0.3 && dn < 6000 && dn > 0 && sinceShift > 0.22 { next = -1 }
        else if liftFor > 1.5 && up > 5000 && nx > 3000 && sinceShift > 0.7 { next = 1 }
        if next == 0 || gearNow + next < 1 || gearNow + next > 6 { return }
        gearNow += next; sinceShift = 0; shiftT = next > 0 ? (racing ? 0.06 : 0.08) : 0.07; if next < 0 { blipT = 0.16 }
    }

    /// The rails. A corner of the car that nears one is braked so that it comes to rest just at the steel, over 60 ms whatever its speed
    /// (a rail gives a little; nothing jumps); the push at that corner turns the car along the rail, and rubbing on it costs speed.
    private func rail(_ dt: Float, _ th: Float) {
        railPush = 0; if !railOn { return }
        let cy: Float = cos(yaw), sy: Float = sin(yaw)
        let mx: Float = railNormal.x * cy + railNormal.y * sy, my: Float = railNormal.y * cy - railNormal.x * sy          // the normal in the car's own axes
        let reach: Float = newRail ? 0.045 : 0.03, farthest: Float = newRail ? 0.6 : 0.45, steel: Float = newRail ? 0.4 : 0.28          // (rubbing along steel, tyre walls and all, costs more than 0.28)
        let tx: Float = my, ty: Float = -mx; let middle: Float = simd_dot(pos - railPoint, railNormal)
        for i in 0..<4 {
            let px: Float = i < 2 ? halfLong : -halfLong, py: Float = i % 2 == 0 ? halfWide : -halfWide
            let at: Float = middle + px * mx + py * my; let side: Float = at > 0 ? 1 : -1; let gap: Float = railGap - at * side
            let vx: Float = u - py * r, vy: Float = v + px * r; let out: Float = (vx * mx + vy * my) * side
            if gap > DriveCar.clamp(reach * out, 0, farthest) { continue }
            var acc: Float = 0
            if out > 0 { acc = min(out / dt, out * out / (2 * max(gap, 0.0001))) }
            if gap < 0 && out > (newRail ? -0.25 - DriveCar.clamp((-gap - 0.06) * 7, 0, 2.6) : -0.25) {                                               // leaning on it: eased back off, never thrown
                // (deeper than a hand's breadth, faster out: at 200 km/h the nose could be pressed half a metre through the steel and stay there)
                let deep: Float = newRail ? DriveCar.clamp((-gap - 0.06) * 7, 0, 2.6) : 0
                let back: Float = 0.25 * min(1, -gap / 0.05) + deep; acc += DriveCar.clamp((back + out) / dt, 0, 40 + deep * 60)
            }
            // (the thumb steers away from the steel: it springs the car off with a metre a second, and does not hold its tail or drag its nose round, which kept
            //  a fast car against the outer rail of a bend)
            let leaving: Bool = newGuide && u > 2 && handNow * side < -0.15; if leaving && gap < 0.05 && out > -1 { acc = max(acc, min((1 + out) / dt, 16)) }
            if acc <= 0 { continue }
            let arm: Float = (px * my - py * mx) * side; let heavy: Float = 1 / (1 / m + arm * arm / iz)
            let armT: Float = px * ty - py * tx; let heavyT: Float = 1 / (1 / m + armT * armT / iz)
            let j: Float = heavy * acc * dt; let along: Float = vx * tx + vy * ty
            let rub: Float = DriveCar.clamp(-along * heavyT * 0.5, -steel * j, steel * j)
            let jx: Float = -side * mx * j + tx * rub, jy: Float = -side * my * j + ty * rub
            let twist: Float = leaving ? 0.1 : 1
            u += jx / m; v += jy / m; r += (px * jy - py * jx) / iz * twist
            axNow += jx / m / dt * 0.3; ayNow += jy / m / dt * 0.3                      // (the wheels are stopped, the body goes on toward the rail and rocks back)
            if acc > railPush { railPush = acc; railSide = side; railFront = i < 2 }
            if out > 0.4 { hit = max(hit, min(1, out / 5)) }
        }
        // nose against the steel and foot on the gas: the car works itself round along the road instead of standing there pushing
        nosed = railPush > 0 && th > 0.1 && abs(u) < 7 ? 0.25 : max(0, nosed - dt)
        if newRail && nosed > 0 {
            let ahead: Float = atan2(-railNormal.x, railNormal.y) - yaw; let off: Float = atan2(sin(ahead), cos(ahead))
            if abs(off) > 0.06 && abs(off) < 2.3 {
                let want: Float = DriveCar.clamp(off * 2.5, -1.1, 1.1); r += (want - r) * min(1, dt * (racing ? 24 : 12))
                let toward: Float = (u * mx + v * my) * railSide
                if abs(off) > 0.9 && toward > -0.5 { let back: Float = (toward + 0.5) * min(1, dt * 12) * railSide; u -= back * mx; v -= back * my }          // (square on: a little room to turn in)
            }
        }
    }

    // The body on its springs. The sprung mass (1180 kg of the 1320) heaves, pitches and rolls on four corners: at each a
    // spring and a damper (the spring's rate taken together with the tyre's, 280 N/mm, which stands under it), an anti-roll
    // bar across the front, a rubber stop 45 mm into the travel. What moves it: the road under each wheel, the car's own
    // acceleration (it dives under the brakes, squats under power, leans out of a corner) and the wing pressing it down.
    // What the springs then carry is what the tyres stand on the road with: the weight moves over as the body does.
    let ms: Float = 1180, ixx: Float = 420, iyy: Float = 1650, kF: Float = 38_800, kR: Float = 43_900, dF: Float = 3_300, dR: Float = 3_450
    let arbF: Float = 45_000, kTyre: Float = 280_000
    /// The body against the chassis plane (the plane through the four wheels): up (m), nose up (rad), left side up (rad).
    var heave: Float = 0, heaveV: Float = 0, pitchB: Float = 0, pitchV: Float = 0, rollB: Float = 0, rollV: Float = 0
    /// Each corner (front left, front right, rear left, rear right): how far its spring is pushed in (m), the load on its
    /// tyre (N), and how much flatter than at rest that tyre stands (m).
    private(set) var travel = SIMD4<Float>(0, 0, 0, 0), load = SIMD4<Float>(3200, 3200, 3200, 3200), squash = SIMD4<Float>(0, 0, 0, 0)
    func settle() {
        heave = 0; heaveV = 0; pitchB = 0; pitchV = 0; rollB = 0; rollV = 0
        travel = SIMD4<Float>(0, 0, 0, 0); squash = SIMD4<Float>(0, 0, 0, 0); load = restLoad
    }
    private func springs(_ dt: Float, _ road: SIMD4<Float>) {
        let hw: Float = track * 0.5; let axs: Float = DriveCar.clamp(axNow, -25, 25), ays: Float = DriveCar.clamp(ayNow, -25, 25)
        let down: Float = 0.5 * 1.225 * 1.9 * u * u, floor: Float = 0.5 * 1.225 * (clA - 1.9) * u * u          // (what is more than 1.9 a stiff spring in the middle of each axle takes, as winged cars have it: the body does not sink further)
        let lift: Float = newSprings ? DriveCar.clamp(roadCrest * u * u, -9, 12) : 0          // the road's own rise and fall: pressed down in a dip, light over a crest
        var fz: Float = -down - ms * lift
        var my: Float = down * (0.55 * b - 0.45 * a) + ms * axs * h
        var mx: Float = ms * ays * h + engineTorque * 0.9
        let twist: Float = engineTorque * 0.9 / track          // (the engine rocks the body; the axle it drives hangs on the same body, so the tyres do not feel it)
        // (stiff: 3.2 bounces a second, half a degree of lean and a third of a degree of nod for each g. Before 1.9 a second, 1.6 and 1.0 degrees: a road car's)
        let hard: Float = racing ? 2.9 : 1, calm: Float = racing ? 1.75 : 1
        let tilt: Float = (road[0] - road[1]) / track; let bar: Float = arbF * (racing ? 2.2 : 1) * (rollB - tilt); mx -= bar
        let rest0: SIMD4<Float> = restLoad
        for i in 0..<4 {
            let x: Float = i < 2 ? a : -b, y: Float = i % 2 == 0 ? hw : -hw
            let k: Float = (i < 2 ? kF : kR) * hard, d: Float = (i < 2 ? dF : dR) * (newSprings ? 1.4 : 1) * calm
            let c: Float = road[i] - (heave + x * pitchB + y * rollB)
            let cv: Float = -(heaveV + x * pitchV + y * rollV)
            var f: Float = k * c + d * cv
            if c > 0.045 { f += 3 * k * (c - 0.045) } else if c < -0.06 { f += 3 * k * (c + 0.06) }
            fz += f; my += x * f; mx += y * f
            let barF: Float = i == 0 ? -bar / track : (i == 1 ? bar / track : 0)
            let back: Float = twist * (i < 2 ? 0.597 : 0.403) * (i % 2 == 0 ? 1 : -1)
            travel[i] = c; load[i] = max(0, rest0[i] + f + barF + back + (m - ms) * 0.25 * lift + floor * (i < 2 ? 0.225 : 0.275)); squash[i] = DriveCar.clamp((load[i] - rest0[i]) / kTyre, -0.02, 0.03)
        }
        heaveV += fz / ms * dt; pitchV += my / iyy * dt; rollV += mx / ixx * dt
        heave = DriveCar.clamp(heave + heaveV * dt, -0.09, 0.09); pitchB = DriveCar.clamp(pitchB + pitchV * dt, -0.07, 0.07); rollB = DriveCar.clamp(rollB + rollV * dt, -0.09, 0.09)
        let fine: Bool = heave.isFinite && pitchB.isFinite && rollB.isFinite && heaveV.isFinite && pitchV.isFinite && rollV.isFinite
        if !fine { settle() }
    }
}

/// What a thumb on an arrow becomes at the wheel. An arrow is on or off; a hand is not. Pressed, the wheel takes its first bite at once (a
/// third of a corner at a walk, a fifth at 200 km/h: a touch turns the car within a tenth of a second) and then goes on, slower the faster
/// the car, to all the tyres can give: how long the thumb stays is how much the car turns. Let go, it runs back in a tenth of a second, fast
/// at first and soft at the end. The other arrow pressed: straight through the middle into the other bite.
final class DriveHands {
    var turn: Float = 0
    var old: Bool = !DriveCar.feel("-old-steer"), full: Bool = false, newFeel: Bool = DriveCar.feel("-feel-old")
    func steer(_ want: Float, _ speed: Float, _ dt: Float) -> Float {
        let quick: Float = min(1, abs(speed) / 55)
        if old {
            // (until 24 December: eased toward a held arrow, two thirds of the way in 0.35 to 0.45 s; let go, straight in a fifth of a second)
            let turnTime: Float = 0.35 + 0.1 * quick, backRate: Float = dt * (5 - quick)
            if abs(want) > abs(turn) + 0.0001 && want * turn >= 0 { turn += (want - turn) * (1 - exp(-dt / turnTime)) } else { turn += max(-backRate, min(backRate, want - turn)) }
            return turn
        }
        // (with the full steering help an arrow is a speed across the road, the same at any speed: a larger first bite)
        let bite: Float = full ? 0.6 : 0.34 - 0.14 * quick, grow: Float = full ? 2.4 : 1.9 - 0.4 * quick
        // (the other arrow: through the middle at a hand's full pace. Until 25 December it crept up to the middle for a tenth of a second and stood there.
        //  With the full help it still does: there an arrow is a move across the road, and tried with the quick way a lane change went 78 cm too far instead of 59)
        if newFeel && !full && want * turn < 0 {
            let toward: Float = turn > 0 ? -1 : 1, reach: Float = 13 * dt; let next: Float = turn + toward * reach; let past: Float = max(0, reach - abs(turn)); turn = next * turn > 0 ? next : toward * min(past * 0.55, abs(want))
        } else if abs(want) < 0.01 || want * turn < 0 {
            let fast: Float = abs(want) < 0.01 ? 0.055 : 0.03; turn *= exp(-dt / fast); let rest: Float = 0.35 * dt
            turn = abs(turn) <= rest ? 0 : turn - (turn > 0 ? rest : -rest)
        } else {
            let way: Float = want > 0 ? 1 : -1; var a: Float = abs(turn)
            a += (a < bite ? 7 : grow) * dt; turn = way * min(a, abs(want))
        }
        return turn
    }
}

/// What is SEEN of the steering: the front tyres, the steering wheel and the driver's hands, all three by this one angle. It is made of the player's own asking and
/// of nothing else: the wheel the car really drives by (the steering help holding the lane, the road's bend and lean, a tyre's own pull, a slide caught, reversing)
/// is not handed to it at all, so it cannot show. No arrow: straight ahead, to the last bit, driving, standing or going backwards.
///   shown: up to 24 degrees standing, 10 at 100 km/h, 6 at 300 (a real car's 2 or 3 degrees at 100 nobody would see).
final class DriveShown {
    /// Now: the angle of the front wheels as drawn (radians, to the left +).
    private(set) var angle: Float = 0
    private var part: Float = 0, letGo: Float = 9; var newFeel: Bool = DriveCar.feel("-feel-old")
    /// For drive-status.json ("steering"): the largest angle seen with nothing pressed for half a second (must be nought), the largest while something was, and for how long something was.
    private(set) var alone: Float = 0, held: Float = 0, pressed: Float = 0
    static func most(_ speed: Float) -> Float { return 0.09 + 0.33 / (1 + pow(abs(speed) / 14, 1.3)) }
    /// ask: what the player's hands ask (-1 to 1, left +); a hand resting on a stick or a phone held not quite level is no steering (under 2 %).
    func step(_ ask: Float, _ speed: Float, _ dt: Float) -> Float {
        let still: Bool = abs(ask) < 0.02; let want: Float = still ? 0 : max(-1, min(1, ask))
        // (a hand's pace: with the easing of the arrow before it, half the turn is there in an eighth of a second; let go, all of it is gone in a third, and then nothing moves any more)
        let pace: Float = newFeel ? (still ? 26 : 42) : 18; part += (want - part) * (1 - exp(-dt * pace)); if still { let last: Float = 0.5 * dt; part = abs(part) <= last ? 0 : part - (part > 0 ? last : -last) }
        angle = part * DriveShown.most(speed); letGo = still ? letGo + dt : 0
        if still { if letGo > 0.5 { alone = max(alone, abs(angle)) } } else { held = max(held, abs(angle)); pressed += dt }
        return angle
    }
}

/// How the body is seen to carry its weight. The springs themselves are a racing car's (DriveCar: a third of a degree of nod and half a degree of lean for each g), which from
/// the chase camera is next to nothing: braking, gas and bends looked weightless. Shown on top is what the push of the car does to a softer body: about as much again and a
/// bit, on a spring of its own (two swings a second, well damped: it goes over, settles, and never trembles). It goes by the car's push alone, never by the road's bumps, which
/// therefore stay as small as they were. And no corner of the body comes down so far that a tyre would stand through its arch (29 mm of air over the front tyres).
///   -stiff-look: as before
final class DriveLean {
    private(set) var pitch: Float = 0, roll: Float = 0, heave: Float = 0
    private var p: Float = 0, pV: Float = 0, q: Float = 0, qV: Float = 0
    var soft: Bool = DriveCar.feel("-stiff-look")
    func rest() { p = 0; pV = 0; q = 0; qV = 0 }
    /// ax, ay: the car's push ahead and to the left (m/s2); nod (nose up +), lean (left side up +), sunk (up +): what its springs do.
    func step(_ ax: Float, _ ay: Float, _ nod: Float, _ lean: Float, _ up: Float, _ dt: Float) {
        let toP: Float = 0.0086 * max(-1.8, min(1.2, ax / 9.81)), toQ: Float = 0.0100 * max(-2.2, min(2.2, ay / 9.81)); let w: Float = 13, d: Float = 0.8
        let n: Int = max(1, min(6, Int(dt * 240 + 0.5))); let h: Float = dt / Float(n)
        for _ in 0..<n { pV += (w * w * (toP - p) - 2 * d * w * pV) * h; p += pV * h; qV += (w * w * (toQ - q) - 2 * d * w * qV) * h; q += qV * h }
        pitch = nod + (soft ? p : 0); roll = lean + (soft ? q : 0); heave = up
        if !soft { return }
        // the lowest corner: the front ones 1.38 m before the middle, the rear ones 1.55 m behind it, 0.93 m to the side
        let ends: Float = pitch < 0 ? -1.38 * pitch : 1.55 * pitch, side: Float = 0.93 * abs(roll); let down: Float = ends + side - heave
        if down > 0.016 { let k: Float = (0.016 + 0.011 * tanh((down - 0.016) / 0.011)) / down; pitch *= k; roll *= k; heave *= k }
    }
}

/// The chase camera. It hangs behind the car on soft, critically damped springs: it swings into a bend after the car and never past it, draws
/// away a little with speed and push, comes nearer under the brakes, and follows the road's climb without sinking behind. Nothing shakes it:
/// no road, no speed, no knock (the car's body shows those); standing, it stands still to the last bit. All of it is reckoned from the car's
/// own place, where a Float is good to a tenth of a micrometre: 4 km from the level's nought it is good to half a millimetre only, and a
/// camera reckoned out there trembles.
final class DriveEye {
    /// The answer: the eye from the car's ground point (m), its heading and pitch (rad), the lens (degrees up and down).
    var eye = SIMD3<Float>(0, 0, 0); var yaw: Float = 0, pitch: Float = 0, fov: Float = 38.07
    var ready: Bool = false; var hd: Float = 0
    /// Since the afternoon of 24 December (-noon-car, -noon-camera: as before): the camera hangs behind the car itself, by the car's own place across the road and its own
    /// heading, as far as the cloud's pictures go (3.4 m to the left of their line, 1.8 m to the right, 3 degrees round; all the way round where there are pictures from
    /// every side), and comes softly to those ends. Before, it began to stay behind at a third of that, by jumps of 9 cm, 30 times a second. What looks into the bend is
    /// the road's bend, not the car's every twitch.
    var steady: Bool = DriveCar.feel("-noon-car") && DriveCar.feel("-noon-camera")
    /// Set by the game: is there a road, its direction and bend at the car, how far left of the pictures' own line the car stands (m), and how far the
    /// camera may go all round with a car that stands across the road, where there are pictures from every side (0 to 1).
    var roadOn: Bool = false, roadYaw: Float = 0, roadBend: Float = 0, place: Float = 0, open: Float = 0
    /// And the road's smoothed direction where the camera hangs.
    var roadBack: Float = 0
    /// How far the lens opens from a stand to 250 km/h (degrees); since the evening of 25 December it goes on opening up to 317 km/h (1.9 there; -feel-old: it stopped at 250). -lens-open X (0.5 to 2.4), to be compared on the phone; the road's pictures are 3 degrees higher than the usual lens above and below.
    var lens: Float = 1.3
    private var swayNow: Float = 0
    var newFeel: Bool = DriveCar.feel("-feel-old")
    /// Andrew, 25 December, 19:39: "bring the car to the centre of the screen". It stood a fifth of the half width to the right, by the pedals. The pictures look 9 degrees to the left of the road, 2.5 more or less is all they have: so the camera
    /// turns that far to the right and stands 0.76 m further right, and the car is in the middle. -car-right: as before.
    static let middle: Bool = !LaunchArgs.all.contains("-car-right")
    /// x as it is while small, then less and less, never past `most`.
    static func soft(_ x: Float, _ free: Float, _ most: Float) -> Float {
        let a: Float = abs(x); if a <= free { return x }; let y: Float = free + (most - free) * tanh((a - free) / (most - free)); return x > 0 ? y : -y
    }
    private var hdV: Float = 0, pushNow: Float = 0, push: Float = 0, sway: Float = 0, kick: Float = 0, wide: Float = 0, far: Float = 0, ground: Float = 0, groundV: Float = 0, slope: Float = 0
    /// The car was put elsewhere: turned by `turn` and lifted by `rise` with it (the road's end joined to its start), the camera goes along and nothing is felt.
    func carry(_ turn: Float, _ rise: Float, _ tilt: Float) { hd += turn; ground += rise; slope += tilt }
    /// One frame. `back`, `up`, `lead`, `aside`, `height`: where it hangs and what it looks at (m); `film`: the cloud's own camera, whose lens opens by two degrees at most.
    func step(_ dt: Float, _ carYaw: Float, _ u: Float, _ v: Float, _ r: Float, _ ax: Float, _ ay: Float, _ z: Float, _ climb: Float, _ gas: Float,
              _ lookYaw: Float, _ lookPitch: Float, _ back: Float, _ up: Float, _ lead: Float, _ aside: Float, _ height: Float, _ film: Bool) {
        let sp: Float = (u * u + v * v).squareRoot(), going: Float = DriveCar.clamp((u - 2) / 4, 0, 1)
        let byRoad: Bool = steady && roadOn; let ahead0: Float = byRoad ? roadBend * max(u, 0) * 0.26 : r * 0.22, sideways: Float = byRoad ? roadBend * u * abs(u) : ay
        var want: Float = carYaw + 0.5 * going * atan2(v, max(u, 2)); want += DriveCar.clamp(ahead0, -0.09, 0.09) * going * min(1, sp / 15)
        if !ready { ready = true; swayNow = 0; hd = want; hdV = 0; pushNow = 0; push = 0; sway = 0; kick = 0; wide = 0; far = 0; ground = z; groundV = 0; slope = climb }
        let off: Float = want - hd, err: Float = atan2(sin(off), cos(off)); let w: Float = 6.4
        hdV += (w * w * err - 2 * w * hdV) * dt; hd += hdV * dt
        var hs: Float = hd          // the heading as the pictures allow it
        if byRoad && film {
            let gone: Float = hd - roadBack; let rel: Float = atan2(sin(gone), cos(gone)); hs = hd + (DriveEye.soft(rel, 0.015, 0.046) - rel) * (1 - open)          // (the road's direction where the camera is)
        }
        let slow: Float = 1 - exp(-dt * 2.4), calm: Float = 1 - exp(-dt * 4); pushNow += (ax - pushNow) * calm; push += (pushNow - push) * calm;          // (twice eased: a gear change does not reach it)
        swayNow += (sideways - swayNow) * (byRoad ? slow * 1.6 : 1); sway += (swayNow - sway) * slow; kick += (gas * min(1, sp / 15) - kick) * (1 - exp(-dt * 2))
        let topped: Float = min(1, sp / 88); let grows: Float = pow(topped, 1.2) * 1.45; let speedy: Float = min(1, sp / 70), opened: Float = newFeel ? grows : speedy; far += (speedy - far) * slow; let opens: Float = byRoad ? min(2.4, lens * opened) + 0.1 * kick : 1.6 * speedy + 0.3 * kick; wide += (opens - wide) * (1 - exp(-dt * 0.9))
        slope += (climb - slope) * (1 - exp(-dt * 4))
        // (its own height: the road's climb is given to it, so that only the ground's roughness has to be smoothed)
        let g: Float = 5; groundV += (g * g * (z - ground) - 2 * g * groundV) * dt; ground += (groundV + climb * u) * dt
        if abs(z - ground) > 3 { ground = z; groundV = 0 }
        // (Andrew, 24 December: under the brakes the car grew by a fifth on the screen, as if it stretched. Now by less than two per cent of the distance: only felt)
        let drawn: Float = newFeel && push > 0 ? min(0.17, push * 0.02) : DriveCar.clamp(push * 0.012, -0.11, 0.11)          // (under gas a hand's breadth more: the car pulls away and the camera comes after)
        let pull: Float = film ? drawn : DriveCar.clamp(push * 0.09, -0.9, 0.75)
        let reach: Float = back + pull + (film ? (byRoad ? 0.1 : 0.38) * far : 0), swing: Float = (lookYaw * lookYaw + lookPitch * lookPitch).squareRoot(), fw: Float = max(0, 1 - swing * 1.5)
        let behind: Float = DriveCar.clamp(1 - (abs(lookYaw) - 0.03) / 0.1, 0, 1), swung: Float = DriveCar.clamp(sway * (film ? (byRoad ? -0.012 : -0.02) : -0.05), -0.6, 0.6) * behind, side: Float = byRoad && film ? 0 : swung
        let ah: Float = hs + lookYaw; let ca: Float = cos(ah), sa: Float = sin(ah), flat: Float = reach * cos(lookPitch), low: Float = ground - z
        // (the cloud's camera a little higher, and higher still under the brakes: lower, the wing's edge covers the side mirrors as the body dives)
        let lifted: Float = film ? 0.06 + DriveCar.clamp(-push * 0.010, -0.02, 0.10) : DriveCar.clamp(push * 0.012, -0.12, 0.06)
        let rise: Float = up + lifted + reach * sin(lookPitch)
        eye = SIMD3<Float>(-ca * flat - sa * side, -sa * flat + ca * side, low + rise - slope * flat * cos(lookYaw))
        let ch: Float = cos(hs), sh: Float = sin(hs), ahead: Float = lead * fw, over: Float = aside * fw
        let to = SIMD3<Float>(ch * ahead - sh * over - eye.x, sh * ahead + ch * over - eye.y, low + 0.75 + height * fw + slope * ahead - eye.z)
        yaw = atan2(to.y, to.x); pitch = atan2(to.z, (to.x * to.x + to.y * to.y).squareRoot())
        if byRoad && film {          // (beside the pictures' line: as far as they go; where it looks stays)
            let lx: Float = -sin(roadYaw), ly: Float = cos(roadYaw); let there: Float = place + eye.x * lx + eye.y * ly + swung
            var kept: Float = there > 0 ? DriveEye.soft(there, 2.2, 3.35) : DriveEye.soft(there, 1.0, 1.7)
            if open > 0 { let rails: Float = there > 0 ? DriveEye.soft(there, 4.5, 6.6) : DriveEye.soft(there, 1.8, 3.0); kept += (rails - kept) * open }          // (all round: between the rails)
            // (let go over some 45 degrees of a look round, not over six: in the left lane the camera stood up to a metre and a half further in and leapt out as the finger began to move. Andrew, 19:38: "like it's teleporting")
            let g0: Float = DriveCar.clamp((abs(lookYaw) - 0.02) / 0.8, 0, 1), gently: Float = DriveEye.middle ? 1 - g0 * g0 * (3 - 2 * g0) : behind
            let over: Float = (kept - there) * gently + swung          // (in a bend it swings out by a hand's breadth or two, and looks on where it looked)
            eye.x += lx * over; eye.y += ly * over
            // (the pictures look 9 degrees to the left of the road, 3.8 either side of that is all there is)
            let turnedBy: Float = yaw - (roadBack + 0.158); let rel: Float = atan2(sin(turnedBy), cos(turnedBy)); let quick: Float = Playback.rimWide ? 0 : DriveCar.clamp((sp - 12) / 12, 0, 1); let from: Float = 0.036 - 0.014 * quick, most: Float = 0.053 - 0.011 * quick - 0.013 * max(0, wide - 1.4)          // (at speed a little less: beyond that the dear all-round drawing took over)
            yaw += (DriveEye.soft(rel, from, most) - rel) * behind * (1 - open)
            // The car in the middle, and one even way round it (Andrew, 25 December, 19:38 and 19:49: "like it's teleporting"; "they will be standing in any place and we can see a smooth 360 degree"). Measured in a film: in the first 40
            // degrees of a swipe the car slid 6 degrees out of the middle, and then the camera turned back by 0.9 degrees in one frame. Now the way it looks is the way down the road and the finger's turn, nothing else, and it always stands
            // straight behind the car along that line; only near a rail, looking down the road, the pictures' end holds it back, and that is given up evenly over 50 degrees.
            if DriveEye.middle {
                var ahead0: Float = hs + atan2(aside, 6.4 + lead); let far0: Float = ahead0 - (roadBack + 0.158); let rel0: Float = atan2(sin(far0), cos(far0)); ahead0 += (DriveEye.soft(rel0, from, most) - rel0) * (1 - open)
                yaw = ahead0 + lookYaw; let gx: Float = cos(yaw), gy: Float = sin(yaw); eye.x = -gx * flat; eye.y = -gy * flat
                let e: Float = DriveCar.clamp(abs(lookYaw) / 0.9, 0, 1), hold: Float = 1 - e * e * (3 - 2 * e)
                let at: Float = place + eye.x * lx + eye.y * ly, may: Float = at > 0 ? DriveEye.soft(at, 2.4, 3.35) : DriveEye.soft(at, 1.0, 1.7); let pushed: Float = (may - at) * (1 - open) * hold; eye.x += lx * pushed; eye.y += ly * pushed
                let still: Float = DriveCar.clamp(swing / 0.9, 0, 1), fs: Float = 1 - still * still * (3 - 2 * still); let on: Float = lead * fs
                pitch = atan2(low + 0.75 + height * fs + slope * on - eye.z, flat + on)
            }
        }
        fov = film ? 38.07 + wide : 50 + sp * 0.11 + kick * 3
    }
}

/// The live car on screen: its own mesh (car_pack.py), shaded with the level's sun and sky and the backdrop's reflections,
/// a soft shadow under it, and the backdrop itself behind the level.
final class DriveRenderer {
    struct Part { let first: Int; let count: Int; let material: Int; var wheel: Int = -1; var spin: Bool = false }
    /// Wheel centres (car space, metres): front-left, front-right, rear-left, rear-right.
    private(set) var wheelCentres: [SIMD3<Float>] = [SIMD3(1.25, 0.98, 0.38), SIMD3(1.25, -0.98, 0.38), SIMD3(-1.55, 0.98, 0.38), SIMD3(-1.55, -0.98, 0.38)]
    private(set) var wheelRadius: Float = 0.38
    struct Mat { var base: SIMD4<Float>; var emit: SIMD4<Float>; var params: SIMD4<Float> }     // params: metal, rough, kind, has texture
    struct CU { var vp: simd_float4x4; var model: simd_float4x4; var eye: SIMD4<Float>; var sun: SIMD4<Float>; var sunIrr: SIMD4<Float>; var sky: SIMD4<Float>; var skyMap: SIMD4<Float>; var fog: SIMD4<Float>; var extra = SIMD4<Float>(0, 0, 0, 0); var more = SIMD4<Float>(0, 0, 0, 0)
                var wheel = SIMD4<Float>(0, 0, 0, 0); var wheelAt = SIMD4<Float>(0, 0, 0, 0); var heat = SIMD4<Float>(0, 0, 0, 0) }
    struct SkyU { var inv: simd_float4x4; var eye: SIMD4<Float>; var skyMap: SIMD4<Float> }
    struct ShadowU { var vp: simd_float4x4; var centre: SIMD4<Float>; var size: SIMD4<Float> }
    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct CU { float4x4 vp; float4x4 model; float4 eye; float4 sun; float4 sunIrr; float4 sky; float4 skyMap; float4 fog; float4 extra; float4 more; float4 wheel; float4 wheelAt; float4 heat; };   // extra: road height (inches), mirror strength, wet, a blurred copy's opacity; more: 1 with the surroundings' cube, sun reaching the nose, the tail, 1 when those two are given; wheel: for a wheel's parts its centre in the world (inches) and its radius (0: the body); wheelAt: its centre in the car (metres), how fast it turns (0 to 1); heat: spare
    struct CM { float4 base; float4 emit; float4 params; };
    struct CIn { float3 pos [[attribute(0)]]; float3 nrm [[attribute(1)]]; float2 uv [[attribute(2)]]; };
    struct CV { float4 position [[position]]; float3 world; float3 nrm; float2 uv; float hgt; float3 local; };
    vertex CV car_vert(CIn in [[stage_in]], constant CU &u [[buffer(1)]]) {
        CV o; float4 w = u.model * float4(in.pos, 1.0); o.world = w.xyz; o.position = u.vp * w;
        o.nrm = normalize((u.model * float4(in.nrm, 0.0)).xyz); o.uv = in.uv; o.hgt = 0.0; o.local = in.pos; return o;
    }
    // the car in the wet road: drawn upside down under the road (stretched a little, as wet asphalt smears it), shaded as seen from the mirrored eye
    vertex CV carm_vert(CIn in [[stage_in]], constant CU &u [[buffer(1)]]) {
        CV o; float4 w = u.model * float4(in.pos, 1.0); o.world = w.xyz; float h = w.z - u.extra.x;
        o.position = u.vp * float4(w.x, w.y, u.extra.x - h * 1.35, 1.0);
        o.nrm = normalize((u.model * float4(in.nrm, 0.0)).xyz); o.uv = in.uv; o.hgt = h; o.local = in.pos; return o;
    }
    static float3 tone(float3 x) {
        x = clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
        return select(1.055 * pow(max(x, float3(0.0031308)), float3(1.0 / 2.4)) - 0.055, 12.92 * x, x <= float3(0.0031308));
    }
    // the backdrop's row for a height above the horizon: the whole sphere (map.z = 1), or only the band a driver sees, from 15
    // degrees below the horizon to 75 above (map.z = 2: more pixels a degree for the same memory)
    static float skyRow(float el, float kind) { return clamp(kind > 1.5 ? (1.3089969 - el) / 1.5707963 : 0.5 - el / 3.14159265, 0.001, 0.999); }
    static float3 skyAt(texture2d<float> sky, sampler s, float3 d, float4 map, float lod) {
        float az = atan2(d.y, d.x); float el = asin(clamp(d.z, -1.0, 1.0));
        float2 uv = float2(fract(map.x - (az - map.y) / 6.2831853), skyRow(el, map.z));
        float3 c = sky.sample(s, uv, level(lod)).rgb; if (map.z > 2.5 && map.z < 3.5) c = 1.0 - pow(1.0 - saturate(c), float3(2.2)); return pow(c, float3(2.2)) * 1.5;
    }
    static half4 car_shade(CV in, constant CU &u, constant CM &m, texture2d<float> tex, texture2d<float> sky, texturecube<float> cube, sampler s);
    fragment half4 car_frag(CV in [[stage_in]], constant CU &u [[buffer(1)]], constant CM &m [[buffer(2)]],
                            texture2d<float> tex [[texture(0)]], texture2d<float> sky [[texture(1)]], texturecube<float> cube [[texture(2)]], sampler s [[sampler(0)]]) { return car_shade(in, u, m, tex, sky, cube, s); }
    fragment half4 carm_frag(CV in [[stage_in]], constant CU &u [[buffer(1)]], constant CM &m [[buffer(2)]],
                             texture2d<float> tex [[texture(0)]], texture2d<float> sky [[texture(1)]], texturecube<float> cube [[texture(2)]], sampler s [[sampler(0)]]) {
        half4 c = car_shade(in, u, m, tex, sky, cube, s); c.a = half(u.extra.y * saturate(1.0 - in.hgt / (1.4 * 39.37))); return c;
    }
    static half4 car_shade(CV in, constant CU &u, constant CM &m, texture2d<float> tex, texture2d<float> sky, texturecube<float> cube, sampler s) {
        float4 a = m.base; if (m.params.w > 0.5) a *= tex.sample(s, in.uv);
        float metal = m.params.x, rough = clamp(m.params.y, 0.03, 1.0); int kind = int(m.params.z + 0.5);
        float3 n = normalize(in.nrm); float3 v = normalize(u.eye.xyz - in.world); if (dot(n, v) < 0.0) n = -n;
        float3 lpd = fwidth(in.local);                               // how much of the car one pixel covers here (metres)
        bool isWheel = u.wheel.w > 0.5; bool wetCar = u.extra.z > 0.5;
        int fxm = int(u.heat.z + 0.5); float smear = isWheel ? u.heat.w : 0.0;      // (23 Dec) fxm: 1 the paint as retuned, 2 the roadside in the mirror; smear: how far a fast wheel's turning parts run together (0 to 1)
        if (smear > 0.0) {
            // A wheel turning fast, as the eye and a camera see it: the spokes run together into a grey disc one can half see through
            // (to the brake behind), the tyre's lettering and the disc's face into even rings. The wheel is drawn once: of the
            // spokes' pixels a share is left out, in a fine fixed pattern, and what is kept is lit as a smooth disc would be.
            if (kind == 4) { if (m.params.w > 0.5) a.rgb = mix(a.rgb, float3(0.014), smear * 0.85); }
            else if (m.params.w > 0.5) a.rgb = mix(a.rgb, m.base.rgb * tex.sample(s, in.uv, level(6.0)).rgb, smear);
            else {
                float ign = fract(52.9829189 * fract(dot(in.position.xy, float2(0.06711056, 0.00583715))));
                if (ign > mix(1.0, 0.25, smear)) discard_fragment();        // (what is left out is given back, evenly round the wheel, by the disc drawn over it: carw)
                float3 ax = normalize(u.model[1].xyz); if (dot(ax, v) < 0.0) ax = -ax;
                n = normalize(mix(n, ax, smear * 0.75));
            }
        }
        // Road dirt (heat.x: 0 clean to 1): a dull film of dust thick along the sills and over the tail where the wheels throw
        // it, thinning upward, none on the glass or the lamps; the wheels and tyres take it all over. Speckled, where a pixel
        // is small enough to show a speck.
        float film = 0.0;
        if (u.heat.x > 0.002 && kind != 2 && kind != 3) {
            float low = 1.0 - smoothstep(0.10, 0.60, in.local.z);
            float tail = (1.0 - smoothstep(-1.9, 0.6, in.local.x)) * 0.35;
            float3 dcell = floor(in.local * 70.0);
            float sp1 = fract(sin(dot(dcell, float3(12.9898, 78.233, 37.719))) * 43758.5453);
            float speck = mix(0.5, sp1, saturate(1.5 - max(lpd.x, max(lpd.y, lpd.z)) * 70.0));
            film = saturate(u.heat.x * (low + tail * (1.0 - low)) * (0.45 + 0.9 * speck));
            if (isWheel) film = saturate(u.heat.x * 1.2 * (0.5 + 0.5 * speck));
            a.rgb = mix(a.rgb, float3(0.33, 0.28, 0.21), film * 0.8); rough = mix(rough, 0.92, film); metal *= 1.0 - film;
        }
        // How open to the sky this point is. The sills and the underside see the road, not the sky; the top of a wheel is up
        // inside its arch. (Without this a car is lit the same all over and seems to float.)
        float openness = mix(0.5, 1.0, smoothstep(0.03, 0.45, in.local.z));
        if (isWheel) { float up = (in.world.z - u.wheel.z) / u.wheel.w; openness = mix(1.0, 0.3, smoothstep(0.05, 0.95, up)); }
        if (kind == 4) {
            // a tyre: on the band, three grooves round it and cuts across it (the cuts blur away as it turns fast); wet rubber
            // shines dully on the blocks and not in the grooves
            float groove = 0.0;
            if (m.params.w < 0.5 && isWheel) {
                float3 d0 = in.local - u.wheelAt.xyz; float ang = atan2(d0.z, d0.x); float across = d0.y / 0.14;
                float rings = smoothstep(0.07, 0.025, abs(abs(across) - 0.42)) + smoothstep(0.06, 0.02, abs(across));
                float cuts = smoothstep(0.72, 0.94, sin(ang * 44.0 + abs(across) * 5.0) * 0.5 + 0.5) * (1.0 - u.wheelAt.w);
                float seen = saturate(1.5 - max(lpd.x, max(lpd.y, lpd.z)) * 90.0);          // too small to see: plain rubber
                groove = saturate(rings + cuts * 0.8) * seen;
                a.rgb *= mix(1.0, 0.3, groove);
            }
            if (wetCar) rough = mix(0.5, 0.95, groove);
        }
        float3 bn = n; float bead = 0.0;
        if (kind == 1 && wetCar) {
            // Rain on the paint: beads of water standing on it, each a little dome that shows a point of the sky and, in the sun,
            // a hot point of sun. On the tops and the slopes; the upright sides shed the water. A bead smaller than a pixel is
            // not drawn (nothing glitters or crawls as the car moves).
            float3 lp = in.local * 42.0; float3 cell = floor(lp); float3 f = fract(lp) - 0.5;
            float h1 = fract(sin(dot(cell, float3(12.9898, 78.233, 37.719))) * 43758.5453);
            float keep = saturate((0.4 - max(lpd.x, max(lpd.y, lpd.z)) * 42.0) / 0.15) * smoothstep(0.28, 0.5, n.z);
            if (h1 > 0.74 && keep > 0.0) {
                float3 off = float3(fract(h1 * 7.1), fract(h1 * 13.7), fract(h1 * 29.3)) - 0.5;
                float3 d = f - off * 0.4; float rad = 0.12 + 0.18 * fract(h1 * 3.3); float dd = length(d);
                if (dd < rad) { bn = normalize(n + (d / rad) * 1.4); bead = (1.0 - smoothstep(rad * 0.6, rad, dd)) * keep; }
            }
        }
        float3 l = -u.sun.xyz; float ndl = max(dot(n, l), 0.0); float ndv = max(dot(n, v), 0.001);
        float shade = u.more.w > 0.5 ? mix(u.more.z, u.more.y, smoothstep(0.1, 0.9, in.local.x / 4.2 + 0.5)) : u.sunIrr.w;      // the shade of trees passes along the car, nose to tail
        if (kind == 5) { shade *= 0.6; openness *= 0.5; }             // (23 Dec) the cabin: under its roof and behind tinted glass, less of the sun and much less of the sky reach it
        float3 h = normalize(l + v); float ndh = max(dot(n, h), 0.0);
        float3 amb = mix(float3(0.05, 0.045, 0.04), u.sky.rgb, n.z * 0.5 + 0.5) * openness;
        float3 r0 = reflect(-v, n); float3 r = r0; r.z = max(r.z, 0.02);
        bool haveSky = u.skyMap.z > 0.5;
        // below the horizon the car mirrors the road and the verge, not the sky: the dark lower half and the bright horizon line on its flanks
        // (23 Dec, fxm 1, daylight) The noon road beside the car is a bright grey sheet: it lights the shaded flanks and tail from below
        // and shows in them. Before, the shaded side got a fixed trace of light from below and the whole tail read as one black mass.
        bool lit = (fxm & 1) != 0 && u.skyMap.z > 2.5;
        float3 groundRad = (lit ? float3(0.125, 0.12, 0.11) : float3(0.075, 0.07, 0.062)) * (u.sunIrr.rgb * shade * max(-u.sun.z, 0.1) + u.sky.rgb * 2.0) / 3.14159;
        if (lit) amb += groundRad * 3.14159 * 0.55 * (0.5 - 0.5 * n.z) * openness;
        float below = smoothstep(0.03, -0.08, r0.z);
        bool haveCube = u.more.x > 0.5;
        // (23 Dec, fxm 2) With no cube of the surroundings the car mirrored sky down to the horizon line on every side. What stands
        // beside a road, seen from a car, is a dark broken band of verge, palms and trees: on the flanks it lies between the road's
        // grey and the sky, and it slides along the body as the car drives. Not ahead or behind: the road runs there, open.
        float tl = 0.0; float3 treeRad = float3(0.0);
        if ((fxm & 2) != 0 && !haveCube && !isWheel) {
            float3 fw = normalize(u.model[0].xyz); float rl = max(length(r0.xy), 0.001);
            float sd = abs(r0.x * fw.y - r0.y * fw.x) / rl;                 // 1: the mirror looks out sideways; 0: along the road
            float az = abs(r0.x) + abs(r0.y) > 0.00001 ? atan2(r0.y, r0.x) : 0.0; float trav = dot(in.world.xy, fw.xy) / 39.37 * 0.3;
            float top = (0.07 + 0.2 * (0.5 + 0.5 * sin(az * 7.0 + trav)) * (0.55 + 0.45 * sin(az * 23.0 + trav * 2.3))) * smoothstep(0.2, 0.75, sd);
            tl = smoothstep(top, top * 0.7 - 0.005, r0.z) * step(0.004, top);
            treeRad = float3(0.036, 0.06, 0.022) * (u.sunIrr.rgb * shade * 0.5 + u.sky.rgb * 3.0) / 3.14159;
        }
        float3 env = mix(mix(haveSky ? skyAt(sky, s, normalize(r), u.skyMap, rough * 7.0) : u.sky.rgb, treeRad, tl), groundRad, below);
        if (haveCube) env = pow(cube.sample(s, r0, level(rough * 6.0)).rgb, float3(2.2)) * 1.5;
        env *= mix(0.45, 1.0, openness);                                 // what is shut in mirrors less of the world
        float3 f0 = mix(float3(0.04), a.rgb, metal);
        float3 F = f0 + (1.0 - f0) * pow(1.0 - ndv, 5.0);
        float al = rough * rough; float d = al * al / (3.14159 * pow(ndh * ndh * (al * al - 1.0) + 1.0, 2.0));
        float3 c = a.rgb * (1.0 - metal) * (amb + u.sunIrr.rgb * ndl * shade / 3.14159);
        c += F * env * (1.0 - rough * 0.6) * (kind == 1 ? 0.2 : 1.0) + F * min(d, 60.0) * u.sunIrr.rgb * ndl * shade * (kind == 1 && (fxm & 1) != 0 ? 0.18 : 0.25);   // paint: its reflection is the clear coat's, below (23 Dec: the base's own sheen in the sun at 0.72, the share the path-traced paint mirrors of what this one did: 0.029 against 0.04; the nose stood silver-grey in the sun)
        if (kind == 1) {
            // paint: a clear coat (and the film of rain on it) over the base. A sharp mirror of the surroundings, stronger at a
            // glancing angle; the sun's own sharp point, and round it the coat's soft, broad highlight
            float fc = (0.055 + 0.945 * pow(1.0 - ndv, 5.0)) * (1.0 - film);       // (dirt on the coat mirrors nothing)
            float3 envc = mix(mix(haveSky ? skyAt(sky, s, normalize(r), u.skyMap, 0.0) : u.sky.rgb, treeRad, tl), groundRad, below);
            if (haveCube) envc = pow(cube.sample(s, r0, level((fxm & 1) != 0 ? 1.0 : 0.0)).rgb, float3(2.2)) * 1.5;      // (one level down: at the cube's own 256 pixels a side the coat glittered with the leaves it mirrored)
            float ac = 0.0009; float dc = ac / (3.14159 * pow(ndh * ndh * (ac - 1.0) + 1.0, 2.0));
            float ab = 0.09; float db = ab / (3.14159 * pow(ndh * ndh * (ab - 1.0) + 1.0, 2.0));
            float3 sunC = u.sunIrr.rgb * ndl * shade;
            // the metal flakes under the coat: a soft, broad, dark grey mirror of what lies round the car (this is what draws a dark
            // car's form in its own shade; the coat alone mirrors a twentieth and leaves it black)
            if (lit) {
                float3 soft = mix(haveSky ? skyAt(sky, s, normalize(r), u.skyMap, 5.0) : u.sky.rgb, groundRad, smoothstep(0.35, -0.35, r0.z));
                soft = mix(soft, float3(dot(soft, float3(0.2126, 0.7152, 0.0722))), 0.65);      // (the flakes are grey: only a trace of the sky's blue)
                c += float3(0.052, 0.052, 0.053) * soft * mix(0.45, 1.0, openness) * (1.0 - film);
            }
            c = c * (1.0 - fc) + fc * envc * 0.8 * mix(0.55, 1.0, openness) + fc * (min(dc, 400.0) * 0.25 + min(db, 6.0) * 0.05) * sunC;
        } else if (kind == 2) {   // glass: dark cabin seen through, the sky in it, the sun's point on it
            float ag = 0.0016; float dg = ag / (3.14159 * pow(ndh * ndh * (ag - 1.0) + 1.0, 2.0));
            c = float3(0.012, 0.012, 0.014) * (1.0 - F.x) + max(F.x, 0.06) * (env + min(dg, 250.0) * 0.2 * u.sunIrr.rgb * ndl * shade);
            // (23 Dec) glass one can see through (drawn last, laid over the cabin by its alpha, extra.w): what it mirrors must not
            // fade with what it lets through, so the mirrored part is carried at full strength
            if ((fxm & 4) != 0 && u.extra.w > 0.01) {
                float through = saturate(u.extra.w + (1.0 - u.extra.w) * F.x * 1.5);
                c = float3(0.012, 0.012, 0.014) * (1.0 - F.x) + max(F.x, 0.06) * (env + min(dg, 250.0) * 0.2 * u.sunIrr.rgb * ndl * shade) / through;
            }
        }
        if (bead > 0.0) {                                           // each bead: a bright point of sky and a hot point of sun on the black paint
            float3 rb = reflect(-v, bn); rb.z = max(rb.z, 0.02);
            float3 eb = haveSky ? skyAt(sky, s, normalize(rb), u.skyMap, 0.0) : u.sky.rgb;
            float sb = pow(max(dot(bn, h), 0.0), 900.0);
            c += bead * (eb * 0.1 * smoothstep(-0.05, 0.25, rb.z) + sb * u.sunIrr.rgb * shade * 0.8);
        }
        if (kind == 3) {
            if (u.heat.y > 0.5 && m.emit.w > 0.5) {
                // (23 Dec) In daylight a lamp is a lit lens, not a light in the picture: its own colour at a set brightness on the screen
                // (whatever the level's exposure); the tail lamps and the light bar flare as the brakes come on (heat.y from 1 to 2). Before, every
                // lamp was nine times its own light at any hour: the red bar across the tail burnt out to white at noon.
                int lamp = int(m.emit.w + 0.5); float3 e = m.emit.rgb / max(max(m.emit.r, max(m.emit.g, m.emit.b)), 0.0001);
                float lv = lamp == 1 ? 0.5 : (lamp == 3 ? 0.2 : 0.36 + 3.0 * saturate(u.heat.y - 1.0));
                if (lamp == 2 || lamp == 4) e = float3(1.0, 0.02, 0.012);      // (a red lamp stays red when it flares: with the bar's own trace of green it went orange under the brakes)
                c += e * lv / max(u.sun.w, 0.05);
            } else c += m.emit.rgb * 9.0;                          // lights
        }
        else c += m.emit.rgb;                                      // what glows of itself without being a lamp (a brake disc, hot)
        float3 t = tone(c * u.sun.w);
        float dist = length(u.eye.xyz - in.world); float f = 1.0 - exp(-dist * u.fog.w); t = mix(t, u.fog.rgb, f);
        return half4(half3(t), 1.0h);
    }
    struct SV { float4 position [[position]]; float2 ndc; };
    struct SkyU { float4x4 inv; float4 eye; float4 skyMap; };
    vertex SV sky_vert(uint vid [[vertex_id]]) { float2 p = float2(float((vid << 1) & 2), float(vid & 2)) * 2.0 - 1.0; SV o; o.position = float4(p, 1.0, 1.0); o.ndc = p; return o; }
    fragment half4 sky_frag(SV in [[stage_in]], constant SkyU &u [[buffer(1)]], texture2d<float> sky [[texture(0)]], sampler s [[sampler(0)]]) {
        float4 w = u.inv * float4(in.ndc, 1.0, 1.0); float3 d = normalize(w.xyz / w.w - u.eye.xyz);
        float az = atan2(d.y, d.x); float el = asin(clamp(d.z, -1.0, 1.0));
        float2 uv = float2(fract(u.skyMap.x - (az - u.skyMap.y) / 6.2831853), skyRow(el, u.skyMap.z));
        float3 c = sky.sample(s, uv, level(0.0)).rgb;
        // (a daylight backdrop saved too dark, third value 3: lifted here to a mid-day exposure; 4: saved at the right exposure)
        if (u.skyMap.z > 2.5 && u.skyMap.z < 3.5) c = 1.0 - pow(1.0 - saturate(c), float3(2.2));
        // the sunset's own glow, warmer and brighter round the sun low on the horizon (the backdrop's sun is at azimuth skyMap.y)
        float da = atan2(sin(az - u.skyMap.y), cos(az - u.skyMap.y)); float glow = exp(-da * da * 2.2) * exp(-max(el, 0.0) * 3.5);
        if (u.skyMap.z > 2.5) glow = 0.0;                // daylight: no sunset glow laid over the photograph
        // A photographed sky exposed for itself (the band backdrop, skyMap.z = 2) carries its own colour, its own air and its own
        // contrast: it is shown nearly as it is. The older painted backdrops are graded as before.
        float photo = u.skyMap.z > 1.5 ? 1.0 : 0.0; float g1 = 1.0 - 0.6 * photo;
        c = saturate(c * (1.0 + glow * g1 * float3(0.42, 0.14, -0.18)) + glow * g1 * float3(0.05, 0.02, 0.0));
        float up = smoothstep(0.08, 0.7, el) * (1.0 - glow * 0.6) * (1.0 - 0.75 * photo);                       // higher up: cooler, blue-grey
        if (u.skyMap.z < 2.5) c = mix(c, c * float3(0.74, 0.88, 1.16), up);
        float hz = smoothstep(0.16, 0.0, abs(el - 0.01)); float lum0 = dot(c, float3(0.2126, 0.7152, 0.0722));
        float3 hcol = mix(float3(0.42, 0.44, 0.58), float3(1.0, 0.62, 0.36), saturate(glow * 1.6));
        c = mix(c, hcol, hz * 0.38 * saturate(1.0 - lum0 * 1.4) * (1.0 - photo));      // dark land near the horizon takes the air's colour (distance), the bright sky does not
        // (no scatter of lights on the far shore: with the sun still up they read as glitter over the water, not as a town)
        // (a daylight backdrop was rendered through the same camera curve as the frames the level is judged by: shown as saved,
        //  no more contrast or colour laid over it)
        bool asSaved = u.skyMap.z > 2.5;
        if (!asSaved) c = saturate(mix(c, c * c * (3.0 - 2.0 * c), 0.45 - 0.25 * photo));
        float sl = dot(c, float3(0.2126, 0.7152, 0.0722)); if (!asSaved) c = saturate(mix(float3(sl), c, mix(0.8 + 0.14 * glow, 1.06 + 0.08 * glow, photo))) * mix(0.84 + 0.08 * glow, 1.0, photo);     // away from the sun the cloud is grey-blue, not orange
        return half4(half3(c), half(1.0 - u.skyMap.w));
    }
    // birds: gulls wheeling over the coast, crows on the verge (DriveBirds); 42 corners each, shaped and flapped here
    struct BI { float4 pos; float4 rot; float4 look; };          // pos: inches + scale; rot: yaw, roll, pitch, flap; look: kind (0 gull, 1 crow), fold, hand flap, 1 + its height over the ground (m; 0: too high for a shadow)
    struct BU { float4x4 vp; float4 eye; float4 sun; float4 sunIrr; float4 sky; };
    struct BV { float4 position [[position]]; float3 world; float3 alb; };
    constant float3 BIRD[42] = {
        float3(0.26, 0.0, 0), float3(0.0, 0.055, 0), float3(-0.2, 0.0, 0),   float3(0.26, 0.0, 0), float3(-0.2, 0.0, 0), float3(0.0, -0.055, 0),
        float3(-0.16, 0.045, 0), float3(-0.30, 0.05, 0), float3(-0.30, -0.05, 0),   float3(-0.16, 0.045, 0), float3(-0.30, -0.05, 0), float3(-0.16, -0.045, 0),
        float3(0.07, 0.04, 1), float3(-0.07, 0.04, 1), float3(-0.06, 0.34, 1),   float3(0.07, 0.04, 1), float3(-0.06, 0.34, 1), float3(0.05, 0.34, 1),
        float3(0.05, 0.34, 1), float3(-0.06, 0.34, 1), float3(-0.09, 0.52, 1),   float3(0.05, 0.34, 1), float3(-0.09, 0.52, 1), float3(0.0, 0.54, 1),
        float3(0.0, 0.54, 1), float3(-0.09, 0.52, 1), float3(-0.13, 0.67, 1),
        float3(0.07, -0.04, 1), float3(-0.07, -0.04, 1), float3(-0.06, -0.34, 1),   float3(0.07, -0.04, 1), float3(-0.06, -0.34, 1), float3(0.05, -0.34, 1),
        float3(0.05, -0.34, 1), float3(-0.06, -0.34, 1), float3(-0.09, -0.52, 1),   float3(0.05, -0.34, 1), float3(-0.09, -0.52, 1), float3(0.0, -0.54, 1),
        float3(0.0, -0.54, 1), float3(-0.09, -0.52, 1), float3(-0.13, -0.67, 1) };
    vertex BV bird_vert(uint vid [[vertex_id]], uint iid [[instance_id]], constant BU &u [[buffer(1)]], constant BI *b [[buffer(2)]]) {
        BI q = b[iid]; float3 c = BIRD[vid]; float3 p = float3(c.x, c.y, 0.0); float ay = abs(c.y), sd = c.y < 0.0 ? -1.0 : 1.0;
        float fold = q.look.y;
        if (c.z > 0.5) {                                         // a wing: the arm lifts by the flap at the shoulder, the hand bends at the wrist
            const float r0 = 0.04, e = 0.34; float a1 = q.rot.w, a2 = q.rot.w * q.look.z;
            float yr = min(ay, e) - r0, zr = 0.0;
            if (ay > e) { float d = ay - e; yr += d * cos(a2); zr = d * sin(a2); }
            yr *= 1.0 - 0.8 * fold; p.x -= fold * (ay - r0) * 0.35;
            p.y = sd * (r0 + yr * cos(a1) - zr * sin(a1)); p.z = yr * sin(a1) + zr * cos(a1) + fold * 0.02;
        }
        if (q.look.x > 0.5 && c.z < 0.5) p.z += 0.03 * (1.0 - abs(c.y) * 12.0);   // a crow's body has some depth
        float cy = cos(q.rot.x), sy = sin(q.rot.x), cr = cos(q.rot.y), sr = sin(q.rot.y), cp = cos(q.rot.z), sp = sin(q.rot.z);
        p = float3(p.x, p.y * cr - p.z * sr, p.y * sr + p.z * cr);                 // roll (about forward)
        p = float3(p.x * cp - p.z * sp, p.y, p.x * sp + p.z * cp);                 // pitch (nose up positive)
        p = float3(p.x * cy - p.y * sy, p.x * sy + p.y * cy, p.z);                 // heading
        float3 w = q.pos.xyz + p * (q.pos.w * 39.37);
        BV o; o.world = w; o.position = u.vp * float4(w, 1.0);
        if (q.look.x > 0.5) o.alb = float3(0.022, 0.022, 0.026);                  // crow
        else o.alb = c.z < 0.5 ? float3(0.82, 0.82, 0.8) : (ay > 0.52 ? float3(0.04, 0.04, 0.045) : float3(0.44, 0.47, 0.5));   // gull: white body, grey wings, black tips
        return o;
    }
    fragment half4 bird_frag(BV in [[stage_in]], constant BU &u [[buffer(1)]]) {
        float3 n = normalize(cross(dfdx(in.world), dfdy(in.world))); float3 v = normalize(u.eye.xyz - in.world); if (dot(n, v) < 0.0) n = -n;
        float3 l = -u.sun.xyz; float ndl = dot(n, l);
        float3 amb = mix(float3(0.05, 0.045, 0.04), u.sky.rgb, n.z * 0.5 + 0.5);
        float3 c = in.alb * (amb + u.sunIrr.rgb * (max(ndl, 0.0) + 0.25 * max(-ndl, 0.0)) / 3.14159);   // thin feathers let some sun through
        return half4(half3(tone(c * u.sun.w)), 1.0h);
    }
    // the lamps' glow: a soft halo in front of each headlight and tail light, brightest seen head-on; the tail lights flare under braking
    struct GU { float4x4 vp; float4x4 model; float4 eye; float4 params; };
    struct GI { float4 pos; float4 colour; float4 dir; };
    struct GV { float4 position [[position]]; float2 q; float3 colour; };
    vertex GV glow_vert(uint vid [[vertex_id]], uint iid [[instance_id]], constant GU &u [[buffer(1)]], constant GI *g [[buffer(2)]]) {
        const float2 corners[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        GI q = g[iid]; float3 c = (u.model * float4(q.pos.xyz, 1.0)).xyz;
        float3 fdir = normalize((u.model * float4(q.dir.xyz, 0.0)).xyz); float3 v = normalize(u.eye.xyz - c);
        float facing = saturate(dot(fdir, v) * 1.4 + 0.1);
        float brake = q.colour.w > 0.5 && q.colour.w < 1.5 ? u.params.x : 0.0;
        float dk = u.eye.w;                                         // (23 Dec) 1 at dusk; small in daylight: a lamp's halo shows in the sun only when the brakes are on
        float strength = q.colour.w < 0.5 ? 0.9 * dk : (q.colour.w < 1.5 ? 0.26 * dk + 0.8 * brake * mix(0.5, 1.0, dk) : 0.5 * dk);
        float size = q.pos.w * 39.37 * (1.3 + 1.5 * facing) * (1.0 + 0.3 * brake);
        float3 right = normalize(float3(u.vp[0][0], u.vp[1][0], u.vp[2][0])), up = normalize(float3(u.vp[0][1], u.vp[1][1], u.vp[2][1]));
        float2 k = corners[vid];
        if (u.params.z > 0.5) {               // the lamp mirrored in the wet road: below the road, drawn out long toward the viewer, dimmer
            c.z = 2.0 * u.params.w - c.z; size *= 0.8;
            float3 w = c + (right * k.x * size + up * k.y * size * 4.5);
            GV o; o.position = u.vp * float4(w, 1.0); o.q = k; o.colour = q.colour.rgb * strength * facing * u.params.y * 0.55; return o;
        }
        float3 w = c + v * 4.0 + (right * k.x + up * k.y) * size;
        GV o; o.position = u.vp * float4(w, 1.0); o.q = k; o.colour = q.colour.rgb * strength * facing * u.params.y; return o;
    }
    fragment half4 glow_frag(GV in [[stage_in]]) {
        float r2 = dot(in.q, in.q); float a = exp(-r2 * 6.0) * 0.55 + exp(-r2 * 45.0) * 1.1;
        return half4(half3(in.colour * a), 0.0h);
    }
    // (24 December) flame at the exhausts for a moment, at a gear change and when the throttle shuts at high revs: a blue-white heart in an orange ball
    vertex GV flame_vert(uint vid [[vertex_id]], uint iid [[instance_id]], constant GU &u [[buffer(1)]]) {
        const float2 corners[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        float a = u.params.x, wob = sin(u.params.y * 91.0 + float(iid) * 2.4) * 0.18; float2 k = corners[vid];
        float3 c = (u.model * float4(-1.87 - 0.04 * a, iid == 0 ? 0.295 : -0.295, 0.287, 1.0)).xyz, v = normalize(u.eye.xyz - c);
        float3 right = normalize(float3(u.vp[0][0], u.vp[1][0], u.vp[2][0])), up = normalize(float3(u.vp[0][1], u.vp[1][1], u.vp[2][1])); float size = 39.37 * (0.06 + 0.15 * a) * (1.0 + wob);
        GV o; o.position = u.vp * float4(c + v * 2.0 + (right * k.x + up * k.y) * size, 1.0); o.q = k; o.colour = float3(a, u.params.y, float(iid)); return o;
    }
    fragment half4 flame_frag(GV in [[stage_in]]) {
        float r2 = dot(in.q, in.q), an = atan2(in.q.y, in.q.x), t = in.colour.y * 60.0 + in.colour.z * 1.7;
        float rag = 1.0 + 0.35 * sin(an * 3.0 + t) + 0.2 * sin(an * 7.0 - t * 1.6); float ball = exp(-r2 * 6.5 * rag), heart = exp(-r2 * 42.0), edge = 1.0 - smoothstep(0.7, 1.0, r2);
        return half4(half3((float3(1.0, 0.40, 0.08) * ball + float3(0.75, 0.85, 1.0) * heart * 1.3) * in.colour.x * edge), 0.0h);
    }
    // the cloud's car is a picture in the pass before this one: here four plain blocks inside its outline stand for it in the depth alone, so that
    // smoke, birds and tyre marks beyond it stay behind it
    struct OcV { float4 position [[position]]; };
    vertex OcV stand_vert(uint vid [[vertex_id]], uint iid [[instance_id]], constant GU &u [[buffer(1)]]) {
        const float3 lo[4] = { float3(-1.62, -0.92, 0.36), float3(-1.30, -0.60, 0.80), float3(-1.50, 0.70, 0.04), float3(-1.50, -0.98, 0.04) }, hi[4] = { float3(1.45, 0.92, 0.80), float3(0.55, 0.60, 1.12), float3(-1.05, 0.98, 0.50), float3(-1.05, -0.70, 0.50) };
        const uchar f[36] = { 0,1,3, 0,3,2, 4,6,7, 4,7,5, 0,4,5, 0,5,1, 2,3,7, 2,7,6, 0,2,6, 0,6,4, 1,5,7, 1,7,3 }; uint c = f[vid];
        float3 p = mix(lo[iid], hi[iid], float3(float(c & 1), float((c >> 1) & 1), float((c >> 2) & 1))); OcV o; o.position = u.vp * (u.model * float4(p, 1.0)); return o;
    }
    fragment half4 stand_frag(OcV in [[stage_in]]) { return half4(0.0h); }
    // the headlights on the road ahead: a pool of light on the ground in front of the car, brightest near it, wider and fainter
    // further on (added to what is there; from behind, the car's own body hides most of it)
    struct BmV { float4 position [[position]]; float2 q; };
    vertex BmV beam_vert(uint vid [[vertex_id]], constant GU &u [[buffer(1)]]) {
        const float2 corners[6] = { float2(0, -1), float2(1, -1), float2(1, 1), float2(0, -1), float2(1, 1), float2(0, 1) };
        float2 k = corners[vid]; float x = mix(2.3, 24.0, k.x); float halfw = mix(1.0, 5.5, k.x);
        BmV o; o.position = u.vp * (u.model * float4(x, k.y * halfw, 0.04, 1.0)); o.q = k; return o;
    }
    fragment half4 beam_frag(BmV in [[stage_in]], constant GU &u [[buffer(1)]]) {
        float along = in.q.x; float side = in.q.y;
        float a = smoothstep(0.0, 0.06, along) * pow(1.0 - along, 2.2) * exp(-side * side * 2.6);
        return half4(half3(float3(1.0, 0.9, 0.76) * (a * u.params.y)), 0.0h);
    }
    // water thrown up by the rear tyres on the wet road: soft puffs that leave the tyre, rise, spread and fade
    struct PU { float4x4 vp; float4x4 model; float4 params; float4 sunIrr; float4 sky; float4 wheels[4]; float4 dust; float4 kind; };   // params: time, speed m/s, wetness, exposure; sunIrr.w: 1 draws what the wheels raise (dust, smoke) in place of the water; wheels: front left, front right, rear left, rear right
    struct PV { float4 position [[position]]; float2 q; float a; float3 col; float soft; };     // soft: 0 water (grainy); above 1 dust or smoke (soft lobes, a different set for each puff)
    vertex PV spray_vert(uint vid [[vertex_id]], uint iid [[instance_id]], constant PU &u [[buffer(1)]]) {
        const float2 corners[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        uint side = iid & 1u; float seed = float(iid) * 0.6180339;
        float sp = u.params.y; bool bead = iid >= 72u;                           // the last of them are beads of water, the rest mist
        if (u.sunIrr.w > 0.5) {
            // Dust off the shoulder's stones, or the smoke of a sliding tyre: raised at the tyre, it hangs in the air where it
            // was raised (the car leaves it behind), rising, spreading and thinning for about a second.
            uint wi = iid & 3u; float strength = u.dust[wi]; float smoke = u.kind[wi];
            float seed2 = float(iid) * 0.7548777; float life = mix(0.9, 1.3, smoke);
            float age2 = fract(u.params.x / life + fract(seed2 * 5.37));
            float3 w2 = u.wheels[wi].xyz; float side2 = (wi & 1u) == 0u ? 1.0 : -1.0;
            float back = age2 * life * sp * 0.82;
            float3 p2 = float3(w2.x - w2.z * 0.7 - back, w2.y + side2 * 0.15 * age2 + (fract(seed2 * 3.7) - 0.5) * (0.25 + 1.5 * age2),
                               0.06 + age2 * (0.5 + 0.9 * fract(seed2 * 9.1)) * mix(1.0, 1.5, smoke));
            float size2 = (0.16 + age2 * (1.1 + 0.6 * fract(seed2 * 2.9))) * 39.37;
            float3 c2 = (u.model * float4(p2, 1.0)).xyz;
            float3 right2 = normalize(float3(u.vp[0][0], u.vp[1][0], u.vp[2][0])), up2 = normalize(float3(u.vp[0][1], u.vp[1][1], u.vp[2][1]));
            float2 k2 = corners[vid];
            PV o2; o2.position = u.vp * float4(c2 + (right2 * k2.x + up2 * k2.y) * size2, 1.0); o2.q = k2; o2.soft = 1.0 + fract(seed2 * 1.37);
            o2.a = strength * (1.0 - age2) * smoothstep(0.0, 0.08, age2) * mix(0.34, 0.22, smoke);
            o2.a *= smoothstep(50.0, 180.0, o2.position.w);          // (thinning to nothing just in front of the camera's glass: a puff a metre across must not flash over the whole picture)
            float3 alb = mix(float3(0.42, 0.35, 0.26), float3(0.78, 0.78, 0.8), smoke);
            o2.col = tone(alb * (u.sky.rgb + u.sunIrr.rgb * 0.2) * u.params.w);
            return o2;
        }
        float age = fract(u.params.x * (bead ? 3.4 : 2.4) + fract(seed * 7.13));
        float3 w = u.wheels[2u + side].xyz; float sideSign = side == 0 ? 1.0 : -1.0; float fast = saturate((sp - 6.0) / 30.0);
        float3 p = float3(w.x - w.z * 0.9 - age * (0.6 + sp * 0.09), w.y + sideSign * (0.1 + 0.5 * age) + (fract(seed * 3.7) - 0.5) * 0.5 * age,
                          0.08 + age * (0.3 + 0.35 * fract(seed * 5.1) + 0.5 * fast) - age * age * 0.25);
        float size = (0.08 + age * (0.32 + sp * 0.016)) * 39.37;
        if (bead) {                                                             // thrown up and back off the tread, falling again
            float up0 = 1.6 + 2.6 * fract(seed * 5.1), t = age * 0.5;
            p = float3(w.x - w.z * 0.6 - t * (1.5 + sp * 0.22) * (0.6 + 0.4 * fract(seed * 9.7)), w.y + sideSign * 0.05 + (fract(seed * 3.7) - 0.5) * (0.3 + 1.2 * t), 0.05 + up0 * t - 4.9 * t * t);
            size = (0.008 + 0.009 * fract(seed * 2.3)) * 39.37; if (p.z < 0.0) size = 0.0;
        }
        float3 c = (u.model * float4(p, 1.0)).xyz;
        float3 right = normalize(float3(u.vp[0][0], u.vp[1][0], u.vp[2][0])), up = normalize(float3(u.vp[0][1], u.vp[1][1], u.vp[2][1]));
        float2 k = corners[vid];
        PV o; o.position = u.vp * float4(c + (right * k.x + up * k.y) * size, 1.0); o.q = k; o.soft = 0.0;
        // the low sun shining through the water from behind it: bright when the eye looks toward the sun (sky.w, set by the game)
        float lit = u.sky.w;
        o.a = bead ? (1.0 - age) * saturate((sp - 4.0) / 10.0) * u.params.z * 0.42
                   : (1.0 - age) * (1.0 - age) * saturate((sp - 6.0) / 14.0) * u.params.z * (0.13 + 0.08 * fast);
        o.col = tone((u.sky.rgb * (bead ? 1.6 : 0.75) + u.sunIrr.rgb * (0.04 + (bead ? 0.5 : 0.16) * lit)) * u.params.w);
        return o;
    }
    fragment half4 spray_frag(PV in [[stage_in]]) {
        float r2 = dot(in.q, in.q); float grain = 0.75 + 0.25 * fract(sin(dot(floor(in.q * 6.0), float2(12.9, 78.2))) * 43758.5);
        if (in.soft > 0.5) grain = 0.78 + 0.22 * sin(in.q.x * 4.0 + in.soft * 40.0) * sin(in.q.y * 3.5 - in.soft * 23.0);
        float a = in.a * exp(-r2 * 4.0) * step(r2, 1.0) * grain;
        return half4(half3(in.col), half(a));
    }
    // Sparks where the car's flank rubs the steel rail: bright grains torn off at the place of contact, thrown back along the flank and
    // a little up, falling, gone in a third of a second (kind: which flank (+1 left), where along the car (m), half the car's
    // width (m), how strongly). Light is added to the picture: they show at noon and glare at dusk.
    vertex PV spark_vert(uint vid [[vertex_id]], uint iid [[instance_id]], constant PU &u [[buffer(1)]]) {
        const float2 corners[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        float seed = float(iid) * 0.6180339; float sp = u.params.y; float side = u.kind.x;
        float life = 0.2 + 0.25 * fract(seed * 3.1); float age = fract(u.params.x / life + fract(seed * 7.13)); float t = age * life;
        float3 v0 = float3(-(0.3 + 0.5 * fract(seed * 5.3)) * sp, side * (0.1 + 0.6 * fract(seed * 9.7)), 0.5 + 2.8 * fract(seed * 2.3));       // back along the flank, a little out toward the rail, up
        float3 p = float3(u.kind.y + (fract(seed * 4.1) - 0.5) * 1.4, side * (u.kind.z + 0.03), 0.3 + 0.35 * fract(seed * 6.7)) + v0 * t + float3(0.0, 0.0, -4.9 * t * t);
        p.z = max(p.z, 0.02);
        float size = (0.007 + 0.006 * fract(seed * 8.9)) * (1.0 - 0.5 * age) * 39.37;
        float3 c = (u.model * float4(p, 1.0)).xyz;
        float3 right = normalize(float3(u.vp[0][0], u.vp[1][0], u.vp[2][0])), up = normalize(float3(u.vp[0][1], u.vp[1][1], u.vp[2][1]));
        float2 k = corners[vid];
        PV o; o.position = u.vp * float4(c + (right * k.x + up * k.y) * size, 1.0); o.q = k; o.soft = 0.0;
        o.a = u.kind.w * (1.0 - age) * (1.0 - age);
        o.col = float3(1.0, 0.6, 0.2) * (1.0 + 2.5 * (1.0 - age));
        return o;
    }
    fragment half4 spark_frag(PV in [[stage_in]]) {
        float r2 = dot(in.q, in.q); float k = exp(-r2 * 3.0) * step(r2, 1.0);
        return half4(half3(in.col * (in.a * k)), 0.0h);
    }
    // (23 Dec) A fast wheel's spokes, run together: one flat disc in the rim's mouth, lit as the rim's metal, clear in the measure
    // spokes leave gaps (thick at the hub and at the rim's lip, thin between). extra: the rim's radius (m), the disc's place across
    // the car (m), -, how far the wheel's parts have run together (0 to 1). The brake behind it shows through, standing still.
    vertex CV carw_vert(uint vid [[vertex_id]], constant CU &u [[buffer(1)]]) {
        const float2 corners[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        float2 k = corners[vid]; float3 lp = float3(u.wheelAt.x + k.x * u.extra.x, u.extra.y, u.wheelAt.z + k.y * u.extra.x);
        CV o; float4 w = u.model * float4(lp, 1.0); o.world = w.xyz; o.position = u.vp * w;
        o.nrm = normalize((u.model * float4(0.0, u.extra.y > u.wheelAt.y ? 1.0 : -1.0, 0.0, 0.0)).xyz); o.uv = k; o.hgt = 0.0; o.local = lp; return o;
    }
    fragment half4 carw_frag(CV in [[stage_in]], constant CU &u [[buffer(1)]], constant CM &m [[buffer(2)]],
                             texture2d<float> tex [[texture(0)]], texture2d<float> sky [[texture(1)]], texturecube<float> cube [[texture(2)]], sampler s [[sampler(0)]]) {
        float r = length(in.uv); if (r > 1.0) discard_fragment();
        half4 c = car_shade(in, u, m, tex, sky, cube, s);
        float hub = 1.0 - smoothstep(0.16, 0.24, r); float lip = smoothstep(0.84, 0.9, r);
        c.a = half(min(0.38 + 0.5 * hub + 0.45 * lip, 0.9) * (1.0 - smoothstep(0.975, 1.0, r)) * u.extra.w); return c;
    }
    // (23 Dec) the glass, drawn after the rest of the car and laid over it: tinted, more of a mirror the flatter one looks along it
    vertex CV carx_vert(CIn in [[stage_in]], constant CU &u [[buffer(1)]]) {
        CV o; float4 w = u.model * float4(in.pos, 1.0); o.world = w.xyz; o.position = u.vp * w;
        o.nrm = normalize((u.model * float4(in.nrm, 0.0)).xyz); o.uv = in.uv; o.hgt = 0.0; o.local = in.pos; return o;
    }
    fragment half4 carx_frag(CV in [[stage_in]], constant CU &u [[buffer(1)]], constant CM &m [[buffer(2)]],
                             texture2d<float> tex [[texture(0)]], texture2d<float> sky [[texture(1)]], texturecube<float> cube [[texture(2)]], sampler s [[sampler(0)]]) {
        half4 c = car_shade(in, u, m, tex, sky, cube, s);
        float ndv = max(abs(dot(normalize(in.nrm), normalize(u.eye.xyz - in.world))), 0.001); float F = 0.04 + 0.96 * pow(1.0 - ndv, 5.0);
        c.a = half(saturate(u.extra.w + (1.0 - u.extra.w) * F * 1.5)); return c;
    }
    // a fast wheel's blur: the turning parts drawn again, fainter, a little behind in their turn
    vertex CV carg_vert(CIn in [[stage_in]], constant CU &u [[buffer(1)]]) {
        CV o; float4 w = u.model * float4(in.pos, 1.0); o.world = w.xyz; o.position = u.vp * w;
        o.nrm = normalize((u.model * float4(in.nrm, 0.0)).xyz); o.uv = in.uv; o.hgt = 0.0; o.local = in.pos; return o;
    }
    fragment half4 carg_frag(CV in [[stage_in]], constant CU &u [[buffer(1)]], constant CM &m [[buffer(2)]],
                             texture2d<float> tex [[texture(0)]], texture2d<float> sky [[texture(1)]], texturecube<float> cube [[texture(2)]], sampler s [[sampler(0)]]) {
        half4 c = car_shade(in, u, m, tex, sky, cube, s); c.a = half(u.extra.w); return c;
    }
    struct ShU { float4x4 vp; float4 centre; float4 size; };
    struct ShV { float4 position [[position]]; float2 q; };
    vertex ShV shadow_vert(uint vid [[vertex_id]], constant ShU &u [[buffer(1)]]) {
        const float2 corners[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        float2 q = corners[vid]; float c = cos(u.centre.w), s = sin(u.centre.w);
        float2 off = float2(q.x * u.size.x * c - q.y * u.size.y * s, q.x * u.size.x * s + q.y * u.size.y * c);
        ShV o; o.position = u.vp * float4(u.centre.xy + off, u.centre.z, 1.0); o.q = q; return o;
    }
    fragment float4 shadow_frag(ShV in [[stage_in]], constant ShU &u [[buffer(1)]]) {
        float2 e = max(abs(in.q) - float2(0.55, 0.35), 0.0) / float2(0.45, 0.65); float k = 1.0 - smoothstep(0.0, 1.0, length(e));
        return float4(0.0, 0.0, 0.0, u.size.z * k);
    }
    // (23 Dec) The car's own shadow in the sun: every corner of the car slid along the sun's ray down to the road's plane under the
    // wheels (wheel: a point of that plane; wheelAt: its normal). What is left of the road's light there goes to alpha (extra.w);
    // then one square multiplies the picture by that alpha and sets it back to 1, so a place under many triangles is darkened once.
    struct ShP { float4 position [[position]]; };
    vertex ShP carsh_vert(CIn in [[stage_in]], constant CU &u [[buffer(1)]]) {
        float3 w = (u.model * float4(in.pos, 1.0)).xyz; float3 N = u.wheelAt.xyz; float3 L = u.sun.xyz;
        float3 g = w - L * (dot(w - u.wheel.xyz, N) / min(dot(L, N), -0.15));
        ShP o; o.position = u.vp * float4(g, 1.0); return o;
    }
    fragment float4 carsh_frag(ShP in [[stage_in]], constant CU &u [[buffer(1)]]) { return float4(0.0, 0.0, 0.0, u.extra.w); }
    vertex ShV carshq_vert(uint vid [[vertex_id]], constant ShU &u [[buffer(1)]]) {
        const float2 corners[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        float2 q = corners[vid]; float c = cos(u.centre.w), s = sin(u.centre.w);
        float2 off = float2(q.x * u.size.x * c - q.y * u.size.y * s, q.x * u.size.x * s + q.y * u.size.y * c);
        ShV o; o.position = u.vp * float4(u.centre.xy + off, u.centre.z, 1.0); o.q = q; return o;
    }
    fragment float4 carshq_frag(ShV in [[stage_in]]) { return float4(0.0, 0.0, 0.0, 1.0); }
    // power lines: each wire a ribbon turned to the eye, never thinner on the screen than most of a pixel (thinner, a line breaks up
    // and flickers as the camera moves): past that distance it keeps its width and fades instead
    struct WU { float4x4 vp; float4 eye; float4 params; float4 colour; };       // params: what one pixel covers at one inch (inches), how far they are drawn (inches)
    struct WV { float4 position [[position]]; float a; };
    vertex WV wire_vert(uint vid [[vertex_id]], constant WU &u [[buffer(1)]], const device float4 *v [[buffer(0)]]) {
        float4 p = v[vid * 2], q = v[vid * 2 + 1];                   // p: a point on the wire (inches), which edge; q: the wire's direction there, half its thickness (inches)
        float3 toEye = u.eye.xyz - p.xyz; float dist = max(length(toEye), 1.0);
        float3 across = normalize(cross(q.xyz, toEye)); float pixel = dist * u.params.x * 0.6;
        WV o; o.position = u.vp * float4(p.xyz + across * (p.w * max(q.w, pixel)), 1.0);
        o.a = saturate(q.w / pixel) * saturate(2.0 - 2.0 * dist / u.params.y); return o;
    }
    fragment float4 wire_frag(WV in [[stage_in]], constant WU &u [[buffer(1)]]) { return float4(u.colour.rgb, in.a * u.colour.a); }
    // tyre tracks: the two lines the wheels part in the water on the road (they close again in seconds), and the rubber a locked,
    // spinning or sliding wheel leaves. Each vertex: place (inches) and strength; when it was laid (s), across the track (-1..1), how long it lasts (s)
    struct MkU { float4x4 vp; float4 params; };                   // params: now (s), eye x, eye y (inches)
    struct MkV { float4 position [[position]]; float a; float across; };
    vertex MkV mark_vert(uint vid [[vertex_id]], constant MkU &u [[buffer(1)]], const device float4 *v [[buffer(0)]]) {
        float4 p = v[vid * 2], q = v[vid * 2 + 1];
        MkV o; o.position = u.vp * float4(p.xyz, 1.0);
        float age = saturate((u.params.x - q.x) / max(q.z, 0.1)), away = length(p.xy - u.params.yz) / (120.0 * 39.37);
        o.a = p.w * (1.0 - age) * (1.0 - age) * saturate(1.5 - away * 1.5); o.across = q.y; return o;
    }
    fragment float4 mark_frag(MkV in [[stage_in]]) {
        float e = abs(in.across), tread = 0.82 + 0.18 * cos(in.across * 15.7);
        return float4(0.0, 0.0, 0.0, in.a * (1.0 - smoothstep(0.5, 1.0, e)) * tread);
    }
    """
    let device: MTLDevice; private let library: MTLLibrary
    private var vertices: MTLBuffer?; private var indices: MTLBuffer?; private var parts: [Part] = []; private var mats: [Mat] = []; private var brakeMats: Set<Int> = []; private var matNames: [String] = []
    private var cabinMats: Set<Int> = [], casterMats: Set<Int> = []       // (23 Dec) what of the car is behind its glass (not drawn from outside); what throws the car's shadow
    /// How the live car is drawn since 23 December. Each part can be switched off at launch; -no-car-fx switches all of them off
    /// (the car as it was drawn that morning). lamps: lamps as lit lenses in daylight, halos only with the brakes; dryDay: no rain
    /// beads, no picture of the car in the road and no lamp streaks in daylight; shadow: the car's own shape as its sun shadow;
    /// smear: fast wheels drawn once and smeared (not three fainter copies); coat: the paint retuned; treeline: the roadside in the
    /// car's mirror when there is no cube of the surroundings; skipCabin: the cabin behind the dark glass is not drawn from outside.
    struct Fx {
        let lamps: Bool, dryDay: Bool, shadow: Bool, smear: Bool, coat: Bool, treeline: Bool, skipCabin: Bool, glass: Bool      // glass: one sees the cabin through the glass (-no-car-glass: solid dark glass, and then the cabin is not drawn from outside)
        init() {
            let a = LaunchArgs.all; let on = !a.contains("-no-car-fx")
            lamps = on && !a.contains("-no-car-lamps"); dryDay = on && !a.contains("-no-car-dry"); shadow = on && !a.contains("-no-car-shadow")
            smear = on && !a.contains("-no-wheel-smear"); coat = on && !a.contains("-no-car-coat"); treeline = on && !a.contains("-no-car-treeline")
            glass = on && !a.contains("-no-car-glass"); skipCabin = on && !glass && !a.contains("-car-interior")
        }
    }
    let fx = Fx()
    private var depthAlways: MTLDepthStencilState?
    private var rimRadius = [Float](repeating: 0, count: 4), rimFace = [Float](repeating: 0, count: 4), rimMat = -1      // each wheel's rim: its radius, how far out across the car its outer edge lies (m), its metal
    private var day: Bool { return skyMap.z > 2.5 }
    private var discMats: Set<Int> = [], ghostMats: Set<Int> = []         // the brake discs (they glow when hot); what of a wheel smears when it turns fast (rims, discs, the tyre's lettering)
    /// Set by the game each frame for the player's car: each wheel's own steering angle (the inner front wheel of a corner turns
    /// more than the outer), each wheel's lean (+: its top toward the car's right), and how hot the discs are (front, rear).
    var wheelSteer: [Float] = [], wheelLean: [Float] = [], discHeat = SIMD2<Float>(0, 0)
    /// Each wheel's own height above the flat chassis (metres): the ground is not flat under four wheels.
    var wheelLift: [Float] = []
    /// The headlights' pool of light on the road (0: none; -no-beam).
    var beam: Float = LaunchArgs.all.contains("-no-beam") ? 0 : 0.07
    private var lastChassis: simd_float4x4?
    struct GI { var pos: SIMD4<Float>; var colour: SIMD4<Float>; var dir: SIMD4<Float> }
    struct GU { var vp: simd_float4x4; var model: simd_float4x4; var eye: SIMD4<Float>; var params: SIMD4<Float> }
    private var glows: [GI] = []; private var textures: [Int: MTLTexture] = [:]
    private(set) var sky: MTLTexture?; private(set) var skyMap = SIMD4<Float>(0, 0, 0, 0)
    private var pipes: [String: MTLRenderPipelineState] = [:]
    private let depthOn: MTLDepthStencilState, depthTest: MTLDepthStencilState, sampler: MTLSamplerState, white: MTLTexture
    // The car's surroundings for its reflections: a small cube of the level and the sky round the car, one face redrawn each
    // frame (all six in a twentieth of a second), blurred down its mip levels for the duller surfaces.
    private var envCube: MTLTexture?, envDepth: MTLTexture?, noCube: MTLTexture?; private var envFace = 0, envFilled = 0
    private(set) var envReady = false
    /// The camera is inside the car: its glass is left out (seen from inside it is clear).
    var seenFromInside = false
    /// While another car is drawn: its paint (the player's own is the level's black).
    private var paintOverride: SIMD3<Float>?
    /// Another car on the road: the same build in its own colour, lamps lit, with its shadow and its picture in the wet road.
    func encodeOther(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, model: simd_float4x4, spin: Float, paint: SIMD3<Float>, eye: SIMD3<Float>, ground: SIMD3<Float>, yaw: Float,
                     sunTravels: SIMD3<Float>, sunIrradiance: SIMD3<Float>, sunReach: Float, sky: SIMD3<Float>, exposure: Float, wetRoad: Float, format: MTLPixelFormat) {
        let keep = (shadeEnds, brakeGlow, seenFromInside); shadeEnds = nil; brakeGlow = 0; seenFromInside = false; paintOverride = paint
        let keepWheels = (wheelSteer, wheelLean, discHeat); wheelSteer = []; wheelLean = []; discHeat = SIMD2<Float>(0, 0)
        let keepLift = wheelLift; wheelLift = []
        encodeCar(enc, vp: vp, model: model, chassis: model, steer: 0, spins: [spin, spin, spin, spin], blur: [0, 0, 0, 0], eye: eye, ground: ground, yaw: yaw,
                  sunTravels: sunTravels, sunIrradiance: sunIrradiance, sunReach: sunReach, sky: sky, exposure: exposure, fog: SIMD4(0, 0, 0, 0), format: format)
        encodeGlows(enc, vp: vp, model: model, eye: eye, groundZ: ground.z, wetRoad: wetRoad, format: format)
        paintOverride = nil; shadeEnds = keep.0; brakeGlow = keep.1; seenFromInside = keep.2
        wheelSteer = keepWheels.0; wheelLean = keepWheels.1; discHeat = keepWheels.2; wheelLift = keepLift
    }
    /// The finished cube of the car's surroundings (nil until all six sides were drawn once).
    var surroundings: MTLTexture? { envReady ? envCube : nil }
    /// How much sun reaches the car's nose and its tail (0 to 1): tree shadows pass along the body.
    var shadeEnds: SIMD2<Float>?
    private var behindRoad: MTLDepthStencilState?
    /// How strongly the wet road mirrors the car (0: dry).
    var roadMirror: Float = 0.14
    /// Rain beads on the paint.
    var carWet = true
    private(set) var carTriangles = 0; private(set) var hasCar = false
    /// 0 to 1: how hard the brake is pressed; the brake lights flare with it.
    var brakeGlow: Float = 0
    /// What each wheel raises (front left, front right, rear left, rear right; 0 to 1), of what kind (0 dust off the shoulder,
    /// 1 the smoke of a sliding tyre), and the dirt on the car's skirt and wheels (0 clean; a car that has been driven is never 0).
    var dust = SIMD4<Float>(0, 0, 0, 0), dustKind = SIMD4<Float>(0, 0, 0, 0); var dirt: Float = 0.1
    /// Sparks off the rail: which flank rubs it (+1 the left), where along the car (m), how strongly (0 to 1).
    var sparks = SIMD3<Float>(1, 1.2, 0)
    var carLength: Float = 4.4, carWidth: Float = 2.0

    init(device: MTLDevice, folder: URL) throws {
        self.device = device; library = try device.makeLibrary(source: DriveRenderer.source, options: nil)
        let d1 = MTLDepthStencilDescriptor(); d1.depthCompareFunction = .lessEqual; d1.isDepthWriteEnabled = true
        let d2 = MTLDepthStencilDescriptor(); d2.depthCompareFunction = .lessEqual; d2.isDepthWriteEnabled = false
        let d3 = MTLDepthStencilDescriptor(); d3.depthCompareFunction = .greater; d3.isDepthWriteEnabled = false; behindRoad = device.makeDepthStencilState(descriptor: d3)
        let d4 = MTLDepthStencilDescriptor(); d4.depthCompareFunction = .always; d4.isDepthWriteEnabled = false; depthAlways = device.makeDepthStencilState(descriptor: d4)
        let sd = MTLSamplerDescriptor(); sd.minFilter = .linear; sd.magFilter = .linear; sd.mipFilter = .linear; sd.sAddressMode = .repeat; sd.tAddressMode = .clampToEdge; sd.maxAnisotropy = 4
        let wd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm, width: 1, height: 1, mipmapped: false)
        guard let a = device.makeDepthStencilState(descriptor: d1), let b = device.makeDepthStencilState(descriptor: d2), let s = device.makeSamplerState(descriptor: sd), let w = device.makeTexture(descriptor: wd) else { throw PackError(description: "drive: Metal states") }
        let one: [UInt8] = [255, 255, 255, 255]; w.replace(region: MTLRegionMake2D(0, 0, 1, 1), mipmapLevel: 0, withBytes: one, bytesPerRow: 4)
        depthOn = a; depthTest = b; sampler = s; white = w
        noCube = device.makeTexture(descriptor: MTLTextureDescriptor.textureCubeDescriptor(pixelFormat: .rgba8Unorm, size: 1, mipmapped: false))     // bound until the real cube is drawn (never read)
        let loader = MTKTextureLoader(device: device)
        // the backdrop: kept as it was saved (sRGB values), so the sky shader writes it straight to the screen
        let skyURL = folder.appendingPathComponent("sky.jpg"), skyJSON = folder.appendingPathComponent("sky.json")
        if FileManager.default.fileExists(atPath: skyURL.path), let jd = try? Data(contentsOf: skyJSON), let j = try? JSONSerialization.jsonObject(with: jd) as? [String: Any] {
            let size = (j["size"] as? [NSNumber] ?? []).map { $0.floatValue }; let px = (j["sunPixel"] as? [NSNumber] ?? []).map { $0.floatValue }
            let az = ((j["sunAzimuthDeg"] as? NSNumber)?.floatValue ?? 0) * .pi / 180
            if size.count == 2, px.count == 2, size[0] > 0 {
                sky = try? loader.newTexture(URL: skyURL, options: [.SRGB: false, .generateMipmaps: true, .textureStorageMode: NSNumber(value: MTLStorageMode.private.rawValue)])
                let band = (j["band"] as? [NSNumber] ?? []).map { $0.floatValue }                  // [-15, 75]: a band round the horizon; absent: the whole sphere
                // (third value: 1 the whole sphere, 2 a band round the horizon, 3 a band photographed in daylight: shown and mirrored with no sunset colouring)
                let dayLight = (j["day"] as? Bool) ?? false
                if sky != nil { skyMap = SIMD4((px[0] + 0.5) / size[0], az, band.count == 2 && band[1] - band[0] < 179 ? (dayLight ? (((j["exposed"] as? Bool) ?? false) ? 4 : 3) : 2) : 1, 0) }
            }
            if let poles = j["poles"] as? [[NSNumber]] { buildWires(poles.map { $0.map { $0.floatValue } }) }
        }
        NSLog("CELLS DRIVE backdrop=%@", sky != nil ? "yes" : "no")
        // the car
        let cj = folder.appendingPathComponent("car/car.json"), cb = folder.appendingPathComponent("car/car.bin")
        if let jd = try? Data(contentsOf: cj), let j = try? JSONSerialization.jsonObject(with: jd) as? [String: Any], let bin = try? Data(contentsOf: cb) {
            let nv = (j["vertexCount"] as? NSNumber)?.intValue ?? 0, ni = (j["indexCount"] as? NSNumber)?.intValue ?? 0
            if nv > 0, ni > 0, bin.count == nv * 32 + ni * 4 {
                vertices = bin.withUnsafeBytes { device.makeBuffer(bytes: $0.baseAddress!, length: nv * 32, options: []) }
                indices = bin.withUnsafeBytes { device.makeBuffer(bytes: $0.baseAddress!.advanced(by: nv * 32), length: ni * 4, options: []) }
                parts = (j["parts"] as? [[String: Any]] ?? []).map { Part(first: ($0["first"] as? NSNumber)?.intValue ?? 0, count: ($0["count"] as? NSNumber)?.intValue ?? 0, material: ($0["material"] as? NSNumber)?.intValue ?? 0,
                                                                          wheel: ($0["wheel"] as? NSNumber)?.intValue ?? -1, spin: ($0["spin"] as? Bool) ?? false) }
                // The model's tail reaches almost to the road and, seen from the chase camera, hides the rear tyres. Raise the outer
                // corners of the tail over the wheels (as a real GT car's are cut) and set the rear wheels a little wider.
                if let vp = vertices?.contents().assumingMemoryBound(to: Float.self) {
                    var isWheel = [Bool](repeating: false, count: nv)
                    bin.withUnsafeBytes { raw in
                        let ix = raw.baseAddress!.advanced(by: nv * 32).assumingMemoryBound(to: UInt32.self)
                        for pt in parts where pt.wheel >= 0 && pt.first + pt.count <= ni { for t in pt.first..<(pt.first + pt.count) { isWheel[Int(ix[t])] = true } }
                    }
                    func smooth(_ a: Float, _ b: Float, _ x: Float) -> Float { let t = min(1, max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) }
                    for v in 0..<nv {
                        let x = vp[v * 8], y = vp[v * 8 + 1], z = vp[v * 8 + 2]
                        if isWheel[v] { continue }                       // (23 Dec: the rear wheels' corners were still moved 4 cm outward here, after their centres had been put back: they stood out past the body)
                        let w = smooth(-1.25, -1.75, x) * smooth(0.48, 0.64, abs(y)), floorZ: Float = 0.5
                        if z < floorZ { vp[v * 8 + 2] = z + (floorZ - (floorZ - z) * 0.12 - z) * w }
                    }
                }
                if let ws = j["wheels"] as? [[String: Any]], ws.count == 4 {
                    var cs: [SIMD3<Float>] = []
                    for w in ws { let c = (w["centre"] as? [NSNumber] ?? []).map { $0.floatValue }; if c.count == 3 { cs.append(SIMD3(c[0], c[1], c[2])) } }
                    if cs.count == 4 { wheelCentres = cs }      /* (the rear wheels were set 4 cm wider each side: on the iPhone they stood out past the body) */; wheelRadius = (ws[0]["radius"] as? NSNumber)?.floatValue ?? wheelRadius
                }
                for (k, mj) in (j["materials"] as? [[String: Any]] ?? []).enumerated() {
                    let base = (mj["base"] as? [NSNumber] ?? []).map { $0.floatValue }, emit = (mj["emit"] as? [NSNumber] ?? []).map { $0.floatValue }
                    let kindName = mj["kind"] as? String ?? "plain"
                    let kind: Float = kindName == "paint" ? 1 : kindName == "glass" ? 2 : kindName == "light" ? 3 : kindName == "tyre" ? 4 : 0
                    var hasTex: Float = 0
                    if let tn = mj["texture"] as? String, let t = try? loader.newTexture(URL: folder.appendingPathComponent("car/" + tn), options: [.SRGB: true, .generateMipmaps: true, .textureStorageMode: NSNumber(value: MTLStorageMode.private.rawValue)]) { textures[k] = t; hasTex = 1 }
                    var rough = (mj["rough"] as? NSNumber)?.floatValue ?? 0.5
                    if kind == 4 { rough = max(rough, 0.82) }
                    // carbon (the wing, the splitter): a satin weave, not a mirror: seen flat-on from the chase camera its top face showed only pale sky
                    if kindName == "plain", ((mj["name"] as? String) ?? "").lowercased() == "carbon" { rough = 0.6 }
                    var bc = SIMD3<Float>(base.count > 0 ? base[0] : 0.5, base.count > 1 ? base[1] : 0.5, base.count > 2 ? base[2] : 0.5)
                    var metal = (mj["metal"] as? NSNumber)?.floatValue ?? 0
                    if kind == 1 { bc = SIMD3(0.006, 0.006, 0.007); metal = 0; rough = 0.35 }       // SALTLINE GT3: deep black under the clear coat, not chrome
                    // the cabin's trim arrived pure black (it would be a hole in the picture from the dash camera): dark leather and carpet
                    let trim = ((mj["name"] as? String) ?? "").lowercased()
                    if kind == 0, simd_reduce_max(bc) < 0.02, trim.contains("interior") || trim.contains("dashboard") || trim.contains("panel") || trim.contains("floormat") {
                        bc = SIMD3(0.032, 0.029, 0.027); metal = 0; rough = 0.78
                    }
                    if kind == 3, ((mj["name"] as? String) ?? "").lowercased().contains("brake") { brakeMats.insert(k) }
                    let lowName = ((mj["name"] as? String) ?? "").lowercased()
                    if kind == 0, lowName.contains("disc") { discMats.insert(k) }
                    if lowName.contains("rim") || lowName.contains("disc") || lowName.contains("tireside") || lowName.contains("tyreside") { ghostMats.insert(k) }
                    // (23 Dec) which lamp this is (the shader lights each as a lamp of its kind in daylight); a red light bar goes with the brakes;
                    // what is behind the glass; what throws the car's shadow (the outer shapes: paint, glass, tyres, the wing)
                    var lampClass: Float = 0
                    if kind == 3 { if lowName.contains("headlight") { lampClass = 1 } else if lowName.contains("brakelight") { lampClass = 2 } else if lowName.contains("signal") { lampClass = 3 } else if lowName.contains("led") { lampClass = 4 } }
                    if kind == 3, lowName.contains("led"), emit.count > 2, emit[0] > 2 * emit[2] { brakeMats.insert(k) }
                    if lowName.contains("interior") || lowName.contains("dashboard") || lowName.contains("floormat") || lowName.contains("panel") { cabinMats.insert(k) }
                    if kind == 1 || kind == 2 || kind == 4 || lowName == "carbon" || lowName.contains("rim2") || lowName.contains("mechanical") { casterMats.insert(k) }
                    matNames.append((mj["name"] as? String) ?? "")
                    mats.append(Mat(base: SIMD4(bc, 1),
                                    emit: SIMD4(emit.count > 0 ? emit[0] : 0, emit.count > 1 ? emit[1] : 0, emit.count > 2 ? emit[2] : 0, lampClass),
                                    params: SIMD4(metal, rough, cabinMats.contains(k) && kind == 0 ? 5 : kind, hasTex)))      // (kind 5: plain, in the cabin)
                }
                if let bnd = j["bounds"] as? [[NSNumber]], bnd.count == 2, bnd[0].count == 3, bnd[1].count == 3 {
                    carLength = bnd[1][0].floatValue - bnd[0][0].floatValue; carWidth = min(2.1, bnd[1][1].floatValue - bnd[0][1].floatValue)
                }
                hasCar = vertices != nil && indices != nil && !mats.isEmpty; carTriangles = ni / 3
                // where the lamps are: the middle of each lamp's lens, left and right, and its size
                bin.withUnsafeBytes { raw in
                    for p in parts where p.material < matNames.count && p.count > 0 {
                        let nm = matNames[p.material].lowercased()
                        let redLed = nm.contains("led") && p.material < mats.count && mats[p.material].emit.x > 2 * mats[p.material].emit.z      // (the light bar across the tail is red: its halo was a white one)
                        let kind: Float = nm.contains("headlight") ? 0 : ((nm.contains("brakelight") || redLed) ? 1 : (nm.contains("led") ? 2 : -1)); if kind < 0 { continue }
                        var lo = [SIMD3<Float>](repeating: SIMD3(repeating: 1e9), count: 2), hi = [SIMD3<Float>](repeating: SIMD3(repeating: -1e9), count: 2), n: [Int] = [0, 0]
                        for k in p.first..<min(ni, p.first + p.count) {
                            let vi = Int(raw.loadUnaligned(fromByteOffset: nv * 32 + k * 4, as: UInt32.self)); if vi >= nv { continue }
                            let q = SIMD3<Float>(raw.loadUnaligned(fromByteOffset: vi * 32, as: Float.self), raw.loadUnaligned(fromByteOffset: vi * 32 + 4, as: Float.self), raw.loadUnaligned(fromByteOffset: vi * 32 + 8, as: Float.self))
                            let side = q.y >= 0 ? 0 : 1; lo[side] = simd_min(lo[side], q); hi[side] = simd_max(hi[side], q); n[side] += 1
                        }
                        for side in 0..<2 where n[side] > 0 {
                            let c = (lo[side] + hi[side]) / 2, e = hi[side] - lo[side]; let size = max(0.05, min(0.35, max(e.y, e.z) * 0.5)) * (redLed ? 0.4 : 1)
                            let col: SIMD3<Float> = kind == 0 ? SIMD3(1.0, 0.9, 0.78) : (kind == 1 ? SIMD3(1.0, 0.06, 0.03) : SIMD3(0.85, 0.92, 1.0))
                            glows.append(GI(pos: SIMD4(c, size), colour: SIMD4(col, kind), dir: SIMD4<Float>(c.x >= 0 ? 1 : -1, 0, 0, 0)))
                        }
                    }
                }
            }
        }
        if hasCar, let vbuf = vertices, let ibuf = indices {
            let vp = vbuf.contents().assumingMemoryBound(to: Float.self), ix = ibuf.contents().assumingMemoryBound(to: UInt32.self)
            let nv = vbuf.length / 32, ni = ibuf.length / 4
            for p in parts where p.spin && p.wheel >= 0 && p.wheel < 4 && p.wheel < wheelCentres.count && p.material < matNames.count && matNames[p.material].lowercased().contains("rim") && p.first + p.count <= ni {
                let c = wheelCentres[p.wheel]; let out: Float = c.y >= 0 ? 1 : -1; if rimMat < 0 { rimMat = p.material }
                for t in p.first..<(p.first + p.count) {
                    let vi = Int(ix[t]); if vi >= nv { continue }
                    let dx: Float = vp[vi * 8] - c.x, dy: Float = (vp[vi * 8 + 1] - c.y) * out, dz: Float = vp[vi * 8 + 2] - c.z
                    rimRadius[p.wheel] = max(rimRadius[p.wheel], (dx * dx + dz * dz).squareRoot()); rimFace[p.wheel] = max(rimFace[p.wheel], dy)
                }
            }
            NSLog("CELLS DRIVE rims radius %.3f %.3f %.3f %.3f face %.3f %.3f %.3f %.3f", rimRadius[0], rimRadius[1], rimRadius[2], rimRadius[3], rimFace[0], rimFace[1], rimFace[2], rimFace[3])
        }
        NSLog("CELLS DRIVE car=%@ triangles=%lld materials=%lld", hasCar ? "yes" : "no", Int64(carTriangles), Int64(mats.count))
        NSLog("CELLS DRIVE carfx %@ cabin=%lld casters=%lld", "\(fx)", Int64(cabinMats.count), Int64(casterMats.count))
    }

    private func pipe(_ name: String, _ format: MTLPixelFormat, blend: Bool = false, vertexLayout: Bool = false, additive: Bool = false, alpha: Bool = false, shadowStage: Int = 0, joined: Bool? = nil) throws -> MTLRenderPipelineState {
        let joining: Bool = joined ?? Playback.joining; let key = "\(name)-\(format.rawValue)" + (joining ? "-j" : ""); pipesLock.lock(); let have = pipes[key]; pipesLock.unlock(); if let p = have { return p }
        SLHitch.note("shader \(key)")
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: name + "_vert"); d.fragmentFunction = library.makeFunction(name: name + "_frag")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float; d.rasterSampleCount = RenderSamples.count
        if vertexLayout {
            let vd = MTLVertexDescriptor()
            vd.attributes[0].format = .float3; vd.attributes[0].offset = 0; vd.attributes[0].bufferIndex = 0
            vd.attributes[1].format = .float3; vd.attributes[1].offset = 12; vd.attributes[1].bufferIndex = 0
            vd.attributes[2].format = .float2; vd.attributes[2].offset = 24; vd.attributes[2].bufferIndex = 0
            vd.layouts[0].stride = 32; vd.layouts[0].stepFunction = .perVertex; d.vertexDescriptor = vd
        }
        if alpha {
            let a = d.colorAttachments[0]!; a.isBlendingEnabled = true
            a.sourceRGBBlendFactor = .sourceAlpha; a.destinationRGBBlendFactor = .oneMinusSourceAlpha; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
        }
        if additive {
            let a = d.colorAttachments[0]!; a.isBlendingEnabled = true
            a.sourceRGBBlendFactor = .one; a.destinationRGBBlendFactor = .one; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
        }
        if shadowStage == 1 {         // the car's shadow, first step: the picture untouched, alpha the least of what is there and what the shadow leaves
            let a = d.colorAttachments[0]!; a.isBlendingEnabled = true
            a.sourceRGBBlendFactor = .zero; a.destinationRGBBlendFactor = .one; a.alphaBlendOperation = .min; a.sourceAlphaBlendFactor = .one; a.destinationAlphaBlendFactor = .one
        }
        if shadowStage == 2 {         // second step: the picture times its alpha, alpha back to 1
            let a = d.colorAttachments[0]!; a.isBlendingEnabled = true
            a.sourceRGBBlendFactor = .zero; a.destinationRGBBlendFactor = .destinationAlpha; a.sourceAlphaBlendFactor = .one; a.destinationAlphaBlendFactor = .zero
        }
        if blend {
            let a = d.colorAttachments[0]!; a.isBlendingEnabled = true
            a.sourceRGBBlendFactor = .zero; a.destinationRGBBlendFactor = .oneMinusSourceAlpha; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
        }
        if joining { d.colorAttachments[1].pixelFormat = format; d.colorAttachments[1].writeMask = [] }          // (drawn in the pictures' own pass, which has a second colour: Playback.swift)
        let p = try device.makeRenderPipelineState(descriptor: d); pipesLock.lock(); pipes[key] = p; pipesLock.unlock(); return p
    }
    private let pipesLock = NSLock()
    /// All of them, made while the game loads and off the drawing thread: made when first needed (the first flame, the first spray, the first tyre mark),
    /// each held the picture for up to a sixth of a second in the middle of the drive.
    func warm(_ format: MTLPixelFormat) {
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            for j in [true, false] {
                guard let me = self else { return }
                do {
                    _ = try me.pipe("sky", format, joined: j); _ = try me.pipe("bird", format, joined: j); _ = try me.pipe("shadow", format, blend: true, joined: j)
                    _ = try me.pipe("spray", format, alpha: true, joined: j); _ = try me.pipe("spark", format, additive: true, joined: j); _ = try me.pipe("flame", format, additive: true, joined: j)
                    _ = try me.pipe("stand", format, alpha: true, joined: j); _ = try me.pipe("glow", format, additive: true, joined: j); _ = try me.pipe("beam", format, additive: true, joined: j)
                    _ = try me.pipe("wire", format, alpha: true, joined: j); _ = try me.pipe("mark", format, blend: true, joined: j); _ = try me.pipe("car", format, vertexLayout: true, joined: j)
                    _ = try me.pipe("carm", format, vertexLayout: true, alpha: true, joined: j); _ = try me.pipe("carw", format, alpha: true, joined: j)
                    _ = try me.pipe("carsh", format, vertexLayout: true, shadowStage: 1, joined: j); _ = try me.pipe("carshq", format, shadowStage: 2, joined: j); _ = try me.pipe("carx", format, vertexLayout: true, alpha: true, joined: j)
                } catch { NSLog("CELLS DRIVE shaders ahead: %@", "\(error)") }
            }
            NSLog("CELLS DRIVE shaders ready")
        }
    }

    /// The backdrop where the level left the screen empty (depth still at the far plane).
    /// matte: for the picture of the car's surroundings: the far world is written with alpha 0, so a mirror can tell it from the level's own shapes
    func encodeSky(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, format: MTLPixelFormat, matte: Bool = false) {
        guard let sky = sky, let p = try? pipe("sky", format) else { return }
        var u = SkyU(inv: vp.inverse, eye: SIMD4(eye, 1), skyMap: SIMD4(skyMap.x, skyMap.y, skyMap.z, matte ? 1 : 0))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
        enc.setFragmentBytes(&u, length: MemoryLayout<SkyU>.stride, index: 1); enc.setFragmentTexture(sky, index: 0); enc.setFragmentSamplerState(sampler, index: 0)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
    }

    /// One face of the cube of the car's surroundings (the level near the car and the backdrop), in its own small pass before
    /// the frame's main pass. `centre`: the middle of the car, inches. Six calls fill the cube; its blurred levels follow.
    func encodeEnvironment(_ cb: MTLCommandBuffer, surface: SurfaceWorld, centre: SIMD3<Float>, format: MTLPixelFormat,
                           atmo: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>), tintMul: SIMD4<Float>, tintAdd: SIMD4<Float>) {
        if envCube == nil || envCube?.pixelFormat != format {
            let cd = MTLTextureDescriptor.textureCubeDescriptor(pixelFormat: format, size: 256, mipmapped: true); cd.usage = [.renderTarget, .shaderRead]; cd.storageMode = .private
            let dd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: 256, height: 256, mipmapped: false); dd.usage = .renderTarget; dd.storageMode = .private
            envCube = device.makeTexture(descriptor: cd); envDepth = device.makeTexture(descriptor: dd); envFace = 0; envFilled = 0; envReady = false
        }
        guard let cube = envCube, let depth = envDepth else { return }
        // forward, up, right of each face, as Metal lays a cube out (+x, -x, +y, -y, +z, -z)
        let fwd: [SIMD3<Float>] = [SIMD3<Float>(1, 0, 0), SIMD3<Float>(-1, 0, 0), SIMD3<Float>(0, 1, 0), SIMD3<Float>(0, -1, 0), SIMD3<Float>(0, 0, 1), SIMD3<Float>(0, 0, -1)]
        let ups: [SIMD3<Float>] = [SIMD3<Float>(0, 1, 0), SIMD3<Float>(0, 1, 0), SIMD3<Float>(0, 0, -1), SIMD3<Float>(0, 0, 1), SIMD3<Float>(0, 1, 0), SIMD3<Float>(0, 1, 0)]
        let rgt: [SIMD3<Float>] = [SIMD3<Float>(0, 0, -1), SIMD3<Float>(0, 0, 1), SIMD3<Float>(1, 0, 0), SIMD3<Float>(1, 0, 0), SIMD3<Float>(1, 0, 0), SIMD3<Float>(-1, 0, 0)]
        let f = fwd[envFace], up = ups[envFace], r = rgt[envFace]
        let near: Float = 8, far: Float = ViewCamera.farPlane
        let view = simd_float4x4(rows: [SIMD4<Float>(r, -simd_dot(r, centre)), SIMD4<Float>(up, -simd_dot(up, centre)), SIMD4<Float>(f, -simd_dot(f, centre)), SIMD4<Float>(0, 0, 0, 1)])
        let proj = simd_float4x4(rows: [SIMD4<Float>(1, 0, 0, 0), SIMD4<Float>(0, 1, 0, 0), SIMD4<Float>(0, 0, far / (far - near), -far * near / (far - near)), SIMD4<Float>(0, 0, 1, 0)])
        let vp = proj * view
        let pass = MTLRenderPassDescriptor()
        pass.colorAttachments[0].texture = cube; pass.colorAttachments[0].slice = envFace; pass.colorAttachments[0].level = 0
        pass.colorAttachments[0].loadAction = .clear; pass.colorAttachments[0].storeAction = .store; pass.colorAttachments[0].clearColor = MTLClearColor(red: 0.2, green: 0.17, blue: 0.16, alpha: 1)
        pass.depthAttachment.texture = depth; pass.depthAttachment.loadAction = .clear; pass.depthAttachment.clearDepth = 1; pass.depthAttachment.storeAction = .dontCare
        guard let enc = cb.makeRenderCommandEncoder(descriptor: pass) else { return }
        do { try surface.encode(enc, vp: vp, eye: centre, format: format, atmo: atmo, tintMul: tintMul, tintAdd: tintAdd, mirrorReach: 90 * inchesPerMetre) } catch { }
        encodeSky(enc, vp: vp, eye: centre, format: format, matte: true)
        enc.endEncoding()
        envFace = (envFace + 1) % 6; envFilled += 1
        if envFace == 0, let blit = cb.makeBlitCommandEncoder() { blit.generateMipmaps(for: cube); blit.endEncoding(); if envFilled >= 6 { envReady = true } }
    }

    private let birdShadow: Bool = !LaunchArgs.all.contains("-no-bird-shadow")
    struct BI { var pos: SIMD4<Float>; var rot: SIMD4<Float>; var look: SIMD4<Float> }
    struct BU { var vp: simd_float4x4; var eye: SIMD4<Float>; var sun: SIMD4<Float>; var sunIrr: SIMD4<Float>; var sky: SIMD4<Float> }
    func encodeBirds(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, birds: [BI], sunTravels: SIMD3<Float>, sunIrradiance: SIMD3<Float>, sky: SIMD3<Float>, exposure: Float, format: MTLPixelFormat) {
        guard !birds.isEmpty, let p = try? pipe("bird", format) else { return }
        // a crow on the verge stands on its shadow, and leaves it behind as it flies up (24 December; -no-bird-shadow)
        if birdShadow, sunTravels.z < -0.3, let sp = try? pipe("shadow", format, blend: true) {
            var begun = false
            for b in birds where b.look.w > 0 {
                let high: Float = b.look.w - 1; if high > 3 { continue }
                let slide = SIMD2<Float>(sunTravels.x, sunTravels.y) / -sunTravels.z * (high * inchesPerMetre)
                let long: Float = (b.look.y > 0.5 ? 0.17 : 0.30) * b.pos.w + 0.02 * high, dark: Float = 0.8 * (1 - high / 3)
                var su = ShadowU(vp: vp, centre: SIMD4<Float>(b.pos.x + slide.x, b.pos.y + slide.y, b.pos.z - high * inchesPerMetre + 0.6, b.rot.x), size: SIMD4<Float>(long * inchesPerMetre, long * 0.6 * inchesPerMetre, dark, 0))
                if !begun { begun = true; enc.setRenderPipelineState(sp); enc.setDepthStencilState(depthTest); enc.setCullMode(.none) }
                enc.setVertexBytes(&su, length: MemoryLayout<ShadowU>.stride, index: 1); enc.setFragmentBytes(&su, length: MemoryLayout<ShadowU>.stride, index: 1)
                enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
            }
        }
        var u = BU(vp: vp, eye: SIMD4(eye, 1), sun: SIMD4(sunTravels, exposure), sunIrr: SIMD4(sunIrradiance, 1), sky: SIMD4(sky, 1)); var list = Array(birds.prefix(80))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthOn); enc.setCullMode(.none)
        enc.setVertexBytes(&u, length: MemoryLayout<BU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<BU>.stride, index: 1)
        enc.setVertexBytes(&list, length: MemoryLayout<BI>.stride * list.count, index: 2)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 42, instanceCount: list.count)
    }

    struct PU { var vp: simd_float4x4; var model: simd_float4x4; var params: SIMD4<Float>; var sunIrr: SIMD4<Float>; var sky: SIMD4<Float>
                var w0: SIMD4<Float>; var w1: SIMD4<Float>; var w2: SIMD4<Float>; var w3: SIMD4<Float>; var dust: SIMD4<Float>; var kind: SIMD4<Float> }
    /// Spray from the rear tyres on the wet road (time, speed m/s, wetness 0-1, exposure); and what any wheel raises on its own:
    /// dust off the shoulder, the smoke of a sliding tyre (`dust`, `dustKind`, set by the game each frame).
    func encodeSpray(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, model: simd_float4x4, speed: Float, wetness: Float, sunIrradiance: SIMD3<Float>, sky: SIMD3<Float>, exposure: Float, towardSun: Float = 0, format: MTLPixelFormat) {
        let water = speed > 4 && wetness > 0.05, raised = max(max(dust.x, dust.y), max(dust.z, dust.w)) > 0.01
        let sparking = sparks.z > 0.02 && speed > 1
        guard hasCar, water || raised || sparking, wheelCentres.count >= 4, let p = try? pipe("spray", format, alpha: true) else { return }
        let r = wheelRadius, c = wheelCentres
        var u = PU(vp: vp, model: model, params: SIMD4(Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 1000)), speed, wetness, exposure),
                   sunIrr: SIMD4(sunIrradiance, 0), sky: SIMD4(sky, towardSun), w0: SIMD4(c[0].x, c[0].y, r, 0), w1: SIMD4(c[1].x, c[1].y, r, 0),
                   w2: SIMD4(c[2].x, c[2].y, r, 0), w3: SIMD4(c[3].x, c[3].y, r, 0), dust: dust, kind: dustKind)
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
        if water {
            enc.setVertexBytes(&u, length: MemoryLayout<PU>.stride, index: 1)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: 112)      // 72 puffs of mist, 40 beads
        }
        if raised {
            u.sunIrr.w = 1                                               // the same puffs, as dust or smoke: 24 to a wheel
            enc.setVertexBytes(&u, length: MemoryLayout<PU>.stride, index: 1)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: 96)
        }
        if sparking, let sp = try? pipe("spark", format, additive: true) {
            u.kind = SIMD4<Float>(sparks.x, sparks.y, carWidth * 0.5, min(1, sparks.z))
            enc.setRenderPipelineState(sp); enc.setVertexBytes(&u, length: MemoryLayout<PU>.stride, index: 1)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: 48)
        }
    }

    /// How strongly the exhausts flame at this moment (0 to 1), set by the game.
    var flame: Float = 0
    func encodeFlame(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, model: simd_float4x4, eye: SIMD3<Float>, format: MTLPixelFormat) {
        guard flame > 0.03, let p = try? pipe("flame", format, additive: true) else { return }
        let t = Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 100))
        var u = GU(vp: vp, model: model, eye: SIMD4<Float>(eye, 1), params: SIMD4<Float>(min(1, flame), t, 0, 0))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
        enc.setVertexBytes(&u, length: MemoryLayout<GU>.stride, index: 1); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: 2)
    }
    /// The cloud's car in the depth alone (nothing is painted).
    func encodeStand(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, model: simd_float4x4, format: MTLPixelFormat) {
        guard let p = try? pipe("stand", format, alpha: true) else { return }
        var u = GU(vp: vp, model: model, eye: SIMD4<Float>(0, 0, 0, 1), params: SIMD4<Float>(0, 0, 0, 0))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthOn); enc.setCullMode(.none)
        enc.setVertexBytes(&u, length: MemoryLayout<GU>.stride, index: 1); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 36, instanceCount: 4)
    }

    /// The lamps' halos (after the car; they add light, so their order does not matter).
    func encodeGlows(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, model: simd_float4x4, eye: SIMD3<Float>, groundZ: Float = 0, wetRoad: Float = 0, format: MTLPixelFormat) {
        guard hasCar, !glows.isEmpty, let p = try? pipe("glow", format, additive: true) else { return }
        let dayDim: Float = fx.lamps && day ? 0.1 : 1                    // (23 Dec) in the sun a lamp has no halo unless the brakes are on, and throws no pool of light on the road
        if beam > 0, dayDim > 0.5, let road = lastChassis, let bp = try? pipe("beam", format, additive: true) {      // the headlights on the road ahead
            var bu = GU(vp: vp, model: road, eye: SIMD4(eye, 1), params: SIMD4(0, beam, 0, 0))
            enc.setRenderPipelineState(bp); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
            enc.setVertexBytes(&bu, length: MemoryLayout<GU>.stride, index: 1); enc.setFragmentBytes(&bu, length: MemoryLayout<GU>.stride, index: 1)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
        }
        var u = GU(vp: vp, model: model, eye: SIMD4(eye, dayDim), params: SIMD4(brakeGlow, 1, 0, groundZ)); var list = Array(glows.prefix(16))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
        enc.setVertexBytes(&u, length: MemoryLayout<GU>.stride, index: 1); enc.setVertexBytes(&list, length: MemoryLayout<GI>.stride * list.count, index: 2)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: list.count)
        if wetRoad * (fx.dryDay && day ? 0.08 : 1) > 0.05, let br = behindRoad {          // the lamps' long streaks in the wet road (as in a photograph of a wet road at dusk)
            u.params = SIMD4(brakeGlow, wetRoad, 1, groundZ)
            enc.setDepthStencilState(br); enc.setVertexBytes(&u, length: MemoryLayout<GU>.stride, index: 1)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: list.count)
        }
    }

    struct WU { var vp: simd_float4x4; var eye: SIMD4<Float>; var params: SIMD4<Float>; var colour: SIMD4<Float> }
    /// The power lines along the road, from the level's list of poles (sky.json "poles": x, y, the pole's top, the road's heading
    /// there; metres, radians). Three wires on the crossarm and a telephone cable lower down, each sagging between its poles.
    private func buildWires(_ poles: [[Float]]) {
        guard poles.count > 1 else { return }
        var v: [SIMD4<Float>] = []; let k = inchesPerMetre
        // where a wire hangs on its pole: metres across, metres below the top, its sag as a share of the span, half its thickness (m)
        let hang: [(Float, Float, Float, Float)] = [(-0.95, 0.06, 0.022, 0.007), (0, -0.2, 0.02, 0.007), (0.95, 0.06, 0.024, 0.007), (0.16, 2.4, 0.034, 0.013)]
        for i in 0..<(poles.count - 1) {
            let a = poles[i], b = poles[i + 1]; guard a.count >= 4, b.count >= 4 else { continue }
            let span = hypot(b[0] - a[0], b[1] - a[1]); if span > 95 || span < 5 { continue }      // a gap in the line where poles are missing
            for h in hang {
                let pa = SIMD3<Float>(a[0] - sin(a[3]) * h.0, a[1] + cos(a[3]) * h.0, a[2] - h.1), pb = SIMD3<Float>(b[0] - sin(b[3]) * h.0, b[1] + cos(b[3]) * h.0, b[2] - h.1)
                let n = 14; var pts: [SIMD3<Float>] = []
                for j in 0...n { let t = Float(j) / Float(n); var q = pa + (pb - pa) * t; q.z -= 4 * h.2 * span * t * (1 - t); pts.append(q * k) }
                for j in 0..<n {
                    let d0 = simd_normalize(pts[min(n, j + 1)] - pts[max(0, j - 1)]), d1 = simd_normalize(pts[min(n, j + 2)] - pts[j])
                    let corners: [(SIMD3<Float>, Float, SIMD3<Float>)] = [(pts[j], -1, d0), (pts[j], 1, d0), (pts[j + 1], 1, d1), (pts[j], -1, d0), (pts[j + 1], 1, d1), (pts[j + 1], -1, d1)]
                    for c in corners { v.append(SIMD4<Float>(c.0, c.1)); v.append(SIMD4<Float>(c.2, h.3 * k)) }
                }
            }
        }
        guard !v.isEmpty else { return }
        wireBuffer = device.makeBuffer(bytes: v, length: v.count * MemoryLayout<SIMD4<Float>>.stride, options: .storageModeShared); wireVertices = v.count / 2
        NSLog("CELLS DRIVE power lines: %lld poles, %lld strips", Int64(poles.count), Int64(wireVertices / 6))
    }
    private var wireBuffer: MTLBuffer?; private var wireVertices = 0
    /// What one pixel covers at a distance of one (set every frame from the view's angle and the frame's height).
    var pixelAngle: Float = 0.0007
    func encodeWires(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, format: MTLPixelFormat) {
        guard let buf = wireBuffer, wireVertices > 0, let p = try? pipe("wire", format, alpha: true) else { return }
        var u = WU(vp: vp, eye: SIMD4(eye, 1), params: SIMD4(pixelAngle, 420 * inchesPerMetre, 0, 0), colour: SIMD4(0.035, 0.032, 0.036, 0.94))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
        enc.setVertexBuffer(buf, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<WU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<WU>.stride, index: 1)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: wireVertices)
    }

    struct MkU { var vp: simd_float4x4; var params: SIMD4<Float> }
    /// Tyre tracks on the road (DriveMarks): after the level, before the car and its shadow.
    func encodeMarks(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, marks: DriveMarks, format: MTLPixelFormat) {
        guard let buf = marks.buffer, marks.laid > 0, let p = try? pipe("mark", format, blend: true) else { return }
        var u = MkU(vp: vp, params: SIMD4(marks.clock, eye.x, eye.y, 0))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
        enc.setVertexBuffer(buf, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<MkU>.stride, index: 1)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: min(marks.laid, DriveMarks.capacity) * 6)
    }

    /// The car's soft shadow on the road, then the car.
    func encodeCar(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, model: simd_float4x4, chassis: simd_float4x4, steer: Float, spins: [Float], blur: [Float], eye: SIMD3<Float>, ground: SIMD3<Float>, yaw: Float,
                   sunTravels: SIMD3<Float>, sunIrradiance: SIMD3<Float>, sunReach: Float, sky: SIMD3<Float>, exposure: Float, fog: SIMD4<Float>, format: MTLPixelFormat) {
        if let sp = try? pipe("shadow", format, blend: true) {
            let shift = SIMD2(sunTravels.x, sunTravels.y) / max(-sunTravels.z, 0.25) * 0.25 * inchesPerMetre        // a little away from the sun
            var su = ShadowU(vp: vp, centre: SIMD4(ground.x + shift.x, ground.y + shift.y, ground.z + 1.2, yaw), size: SIMD4(carLength * 0.56 * inchesPerMetre, carWidth * 0.62 * inchesPerMetre, 0.88, 0))
            enc.setRenderPipelineState(sp); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
            enc.setVertexBytes(&su, length: MemoryLayout<ShadowU>.stride, index: 1); enc.setFragmentBytes(&su, length: MemoryLayout<ShadowU>.stride, index: 1)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
            // each tyre's own dark patch where it meets the road (what makes a car stand on its wheels and not hover)
            for w in 0..<min(4, wheelCentres.count) {
                let wc = wheelCentres[w]; let up: Float = w < wheelLift.count ? wheelLift[w] : 0; let at = chassis * SIMD4<Float>(wc.x, wc.y, up, 1)
                var tu = ShadowU(vp: vp, centre: SIMD4<Float>(at.x, at.y, at.z + 0.9, yaw), size: SIMD4<Float>(0.44 * inchesPerMetre, 0.25 * inchesPerMetre, 0.6, 0))
                enc.setVertexBytes(&tu, length: MemoryLayout<ShadowU>.stride, index: 1); enc.setFragmentBytes(&tu, length: MemoryLayout<ShadowU>.stride, index: 1)
                enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
            }
            // the low sun's long shadow of the car, lying away from the sun and softening along its length (faint where trees
            // already shade the road)
            let flat: Float = simd_length(SIMD2<Float>(sunTravels.x, sunTravels.y)); let lit: Float = shadeEnds.map { ($0.x + $0.y) * 0.5 } ?? sunReach
            if flat > 0.2, lit > 0.15, !(fx.shadow && hasCar && paintOverride == nil) {      // (the player's car throws its own shape now, below)
                let dir = SIMD2<Float>(sunTravels.x, sunTravels.y) / flat; let len: Float = min(7.5, 1.15 * flat / max(-sunTravels.z, 0.05)) * inchesPerMetre
                let ys: Float = atan2(dir.y, dir.x); let rel: Float = ys - yaw
                let halfW: Float = (abs(cos(rel)) * carWidth + abs(sin(rel)) * carLength) * 0.45 * inchesPerMetre
                var lu = ShadowU(vp: vp, centre: SIMD4(ground.x + dir.x * len * 0.5, ground.y + dir.y * len * 0.5, ground.z + 1.0, ys),
                                 size: SIMD4(len * 0.5 + carLength * 0.3 * inchesPerMetre, halfW, 0.5 * min(1, lit), 0))
                enc.setVertexBytes(&lu, length: MemoryLayout<ShadowU>.stride, index: 1); enc.setFragmentBytes(&lu, length: MemoryLayout<ShadowU>.stride, index: 1)
                enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
            }
        }
        lastChassis = chassis
        guard hasCar, let vb = vertices, let ib = indices, let cp = try? pipe("car", format, vertexLayout: true) else { return }
        if roadMirror > 0, !(fx.dryDay && day), let mp = try? pipe("carm", format, vertexLayout: true, alpha: true), let br = behindRoad {      // (a dry road at noon holds no picture of the car)
            // the paint, the glass, the lamps and the tyres only: the small parts would not show in a smeared reflection
            var mu = CU(vp: vp, model: model, eye: SIMD4(eye.x, eye.y, 2 * ground.z - eye.z, 1), sun: SIMD4(sunTravels, exposure), sunIrr: SIMD4(sunIrradiance, sunReach), sky: SIMD4(sky, 1), skyMap: skyMap, fog: fog,
                        extra: SIMD4(ground.z, roadMirror, 0, 0))
            enc.setRenderPipelineState(mp); enc.setDepthStencilState(br); enc.setCullMode(.none)
            enc.setVertexBuffer(vb, offset: 0, index: 0); enc.setVertexBytes(&mu, length: MemoryLayout<CU>.stride, index: 1); enc.setFragmentBytes(&mu, length: MemoryLayout<CU>.stride, index: 1)
            enc.setFragmentTexture(self.sky ?? white, index: 1); enc.setFragmentTexture(envReady ? envCube : noCube, index: 2); enc.setFragmentSamplerState(sampler, index: 0)
            for p in parts where p.count > 0 && p.material < mats.count && (mats[p.material].params.z == 1 || mats[p.material].params.z == 3) {
                var m = mats[p.material]
                if let pc = paintOverride, m.params.z == 1 { m.base = SIMD4(pc, 1) }
                if brakeMats.contains(p.material) { let lw = m.emit.w; m.emit *= 1 + 4 * brakeGlow; m.emit.w = lw }
                enc.setFragmentBytes(&m, length: MemoryLayout<Mat>.stride, index: 2); enc.setFragmentTexture(textures[p.material] ?? white, index: 0)
                enc.drawIndexedPrimitives(type: .triangle, indexCount: p.count, indexType: .uint32, indexBuffer: ib, indexBufferOffset: p.first * 4)
            }
        }
        var u = CU(vp: vp, model: model, eye: SIMD4(eye, 1), sun: SIMD4(sunTravels, exposure), sunIrr: SIMD4(sunIrradiance, sunReach), sky: SIMD4(sky, 1), skyMap: skyMap, fog: fog,
                   extra: SIMD4(0, 0, carWet && !(fx.dryDay && day) ? 1 : 0, 0), more: SIMD4(envReady ? 1 : 0, shadeEnds?.x ?? 1, shadeEnds?.y ?? 1, shadeEnds == nil ? 0 : 1))
        u.heat = SIMD4<Float>(dirt, 0, 0, 0)
        let dayLamps: Float = fx.lamps && day ? 1 + brakeGlow : 0; let fxMask: Float = (fx.coat ? 1 : 0) + (fx.treeline ? 2 : 0) + (fx.glass ? 4 : 0)
        u.heat.y = dayLamps; u.heat.z = fxMask; u.heat.w = 0      // (23 Dec) y: 0 the lamps as at dusk, 1 daylight lamps, up to 2 as the brakes come on; z: which of the new shading is on; w: a wheel's smear (set for each part below)
        enc.setRenderPipelineState(cp); enc.setDepthStencilState(depthOn); enc.setCullMode(.none)
        enc.setVertexBuffer(vb, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<CU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<CU>.stride, index: 1)
        enc.setFragmentTexture(self.sky ?? white, index: 1); enc.setFragmentTexture(envReady ? envCube : noCube, index: 2); enc.setFragmentSamplerState(sampler, index: 0)
        // each wheel turns about its own centre: the front ones by the steering, the rolling parts by the distance driven
        // (its own steering angle where the game gives one: the inner wheel of a corner turns more; a lean: a racing car's wheels
        //  stand a few degrees in at the top, and lean a little with the body in a corner)
        func wheelModel(_ w: Int, _ rolls: Bool, behind: Float = 0) -> simd_float4x4 {
            let c = wheelCentres[w]; let a: Float = w < wheelSteer.count ? wheelSteer[w] : (w < 2 ? steer : 0)
            let r: Float = rolls ? (w < spins.count ? spins[w] : 0) - behind : 0
            let lean: Float = w < wheelLean.count ? wheelLean[w] : 0, lift: Float = w < wheelLift.count ? wheelLift[w] : 0
            let ca = cos(a), sa = sin(a), cr = cos(r), sr = sin(r), cl = cos(lean), sl = sin(lean)
            let turn = simd_float4x4(rows: [SIMD4<Float>(ca, -sa, 0, 0), SIMD4<Float>(sa, ca, 0, 0), SIMD4<Float>(0, 0, 1, 0), SIMD4<Float>(0, 0, 0, 1)])
            let tilt = simd_float4x4(rows: [SIMD4<Float>(1, 0, 0, 0), SIMD4<Float>(0, cl, -sl, 0), SIMD4<Float>(0, sl, cl, 0), SIMD4<Float>(0, 0, 0, 1)])
            let roll = simd_float4x4(rows: [SIMD4<Float>(cr, 0, sr, 0), SIMD4<Float>(0, 1, 0, 0), SIMD4<Float>(-sr, 0, cr, 0), SIMD4<Float>(0, 0, 0, 1)])
            let to = simd_float4x4(rows: [SIMD4<Float>(1, 0, 0, c.x), SIMD4<Float>(0, 1, 0, c.y), SIMD4<Float>(0, 0, 1, c.z + lift), SIMD4<Float>(0, 0, 0, 1)])
            let back = simd_float4x4(rows: [SIMD4<Float>(1, 0, 0, -c.x), SIMD4<Float>(0, 1, 0, -c.y), SIMD4<Float>(0, 0, 1, -c.z), SIMD4<Float>(0, 0, 0, 1)])
            return chassis * to * turn * tilt * roll * back
        }
        // what the shader knows of a wheel: where its middle is (its top is up in the arch; the tread runs round it) and how fast it turns
        func wheelFacts(_ w: Int) {
            let lift: Float = w < wheelLift.count ? wheelLift[w] : 0
            let c = wheelCentres[w]; let cw = chassis * SIMD4<Float>(c.x, c.y, c.z + lift, 1)
            let fast: Float = w < blur.count ? min(1, abs(blur[w]) / 0.3) : 0
            u.wheel = SIMD4<Float>(cw.x, cw.y, cw.z, wheelRadius * inchesPerMetre); u.wheelAt = SIMD4<Float>(c.x, c.y, c.z, fast)
        }
        var current = -2; var currentSpin = false
        for p in parts where p.count > 0 && p.material < mats.count {
            if p.wheel != current || p.spin != currentSpin {
                current = p.wheel; currentSpin = p.spin
                if p.wheel >= 0 && p.wheel < 4 { u.model = wheelModel(p.wheel, p.spin); wheelFacts(p.wheel) }
                else { u.model = model; u.wheel = SIMD4<Float>(0, 0, 0, 0); u.wheelAt = SIMD4<Float>(0, 0, 0, 0) }
                enc.setVertexBytes(&u, length: MemoryLayout<CU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<CU>.stride, index: 1)
            }
            if !seenFromInside, fx.skipCabin, cabinMats.contains(p.material) { continue }      // (23 Dec) the glass is drawn dark and solid: the cabin behind it cannot be seen from outside
            let sm: Float = fx.smear && p.spin && p.wheel >= 0 && p.wheel < blur.count && ghostMats.contains(p.material) ? min(1, abs(blur[p.wheel]) / 0.3) : 0
            if sm != u.heat.w { u.heat.w = sm; enc.setVertexBytes(&u, length: MemoryLayout<CU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<CU>.stride, index: 1) }
            var m = mats[p.material]
            if seenFromInside, m.params.z == 2 { continue }
            if fx.glass, m.params.z == 2 { continue }                 // (23 Dec) the glass is laid over the finished car, at the end of this function
            if let pc = paintOverride, m.params.z == 1 { m.base = SIMD4(pc, 1) }
            if brakeMats.contains(p.material) { let lw = m.emit.w; m.emit *= 1 + 4 * brakeGlow; m.emit.w = lw }
            if p.wheel >= 0, discMats.contains(p.material) {         // a disc after hard braking from speed: dull red, then orange
                let heatNow: Float = p.wheel < 2 ? discHeat.x : discHeat.y; let t: Float = max(0, min(1, (heatNow - 0.45) / 0.75))
                if t > 0 { let k: Float = t * (0.5 + 3.0 * t); m.emit = SIMD4<Float>(k, (0.2 + 0.5 * t) * k, (0.02 + 0.22 * t * t) * k, 0) }
            }
            enc.setFragmentBytes(&m, length: MemoryLayout<Mat>.stride, index: 2); enc.setFragmentTexture(textures[p.material] ?? white, index: 0)
            enc.drawIndexedPrimitives(type: .triangle, indexCount: p.count, indexType: .uint32, indexBuffer: ib, indexBufferOffset: p.first * 4)
        }
        // spokes at speed: two fainter copies of each wheel's turning parts, a little behind in their turn (what the eye and a
        // camera see of a fast wheel); nothing extra is drawn while the wheels turn slowly
        u.heat.w = 0
        if fx.smear, rimMat >= 0, rimMat < mats.count, paintOverride == nil, blur.contains(where: { abs($0) > 0.02 }), let wp = try? pipe("carw", format, alpha: true) {
            enc.setRenderPipelineState(wp); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
            var rm = mats[rimMat]; enc.setFragmentBytes(&rm, length: MemoryLayout<Mat>.stride, index: 2); enc.setFragmentTexture(white, index: 0)
            for w in 0..<min(4, wheelCentres.count) where w < blur.count && rimRadius[w] > 0.05 {
                let sm: Float = min(1, abs(blur[w]) / 0.3); if sm < 0.03 { continue }
                let c = wheelCentres[w]; let face: Float = c.y + (c.y >= 0 ? 1 : -1) * max(0, rimFace[w] - 0.02)
                u.model = wheelModel(w, false); wheelFacts(w); u.extra = SIMD4<Float>(rimRadius[w], face, u.extra.z, sm)
                enc.setVertexBytes(&u, length: MemoryLayout<CU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<CU>.stride, index: 1)
                enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
            }
            u.extra.x = 0; u.extra.y = 0; u.extra.w = 0
        }
        if !fx.smear, blur.contains(where: { abs($0) > 0.02 }), let gp = try? pipe("carg", format, vertexLayout: true, alpha: true) {      // (23 Dec: by default a fast wheel is smeared in its one drawing, above; -no-wheel-smear brings these copies back)
            enc.setRenderPipelineState(gp); enc.setDepthStencilState(depthTest)
            for (back, alpha) in [(Float(0.34), Float(0.5)), (Float(0.67), Float(0.36)), (Float(1.0), Float(0.24))] {
                for p in parts where p.count > 0 && p.material < mats.count && p.spin && p.wheel >= 0 && p.wheel < 4 && p.wheel < blur.count && abs(blur[p.wheel]) > 0.02 {
                    if !ghostMats.isEmpty, !ghostMats.contains(p.material) { continue }
                    u.model = wheelModel(p.wheel, true, behind: blur[p.wheel] * back); u.extra.w = alpha; wheelFacts(p.wheel)
                    enc.setVertexBytes(&u, length: MemoryLayout<CU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<CU>.stride, index: 1)
                    var m = mats[p.material]
                    enc.setFragmentBytes(&m, length: MemoryLayout<Mat>.stride, index: 2); enc.setFragmentTexture(textures[p.material] ?? white, index: 0)
                    enc.drawIndexedPrimitives(type: .triangle, indexCount: p.count, indexType: .uint32, indexBuffer: ib, indexBufferOffset: p.first * 4)
                }
            }
        }
        // (23 Dec) The car's own shadow in the sun: its shape laid flat on the road along the sun's rays, as dark as the sun's share of
        // the road's light (the soft patches at the top of this function are what the body hides of the sky). Two steps, so that a
        // place under many of the car's triangles is darkened once: the shape writes what is left of the light into the frame's
        // alpha (the least of what is there and its own), then one square over the place multiplies the picture by that alpha
        // and sets it back to 1. Drawn after the car: the car's own depth keeps the shadow off the car.
        let litNow: Float = shadeEnds.map { ($0.x + $0.y) * 0.5 } ?? sunReach
        if fx.shadow, paintOverride == nil, sunTravels.z < -0.15, litNow > 0.08, let dAll = depthAlways,
           let pa = try? pipe("carsh", format, vertexLayout: true, shadowStage: 1), let pb = try? pipe("carshq", format, shadowStage: 2) {
            let up = simd_normalize(SIMD3<Float>(chassis.columns.2.x, chassis.columns.2.y, chassis.columns.2.z))
            let p0 = chassis * SIMD4<Float>(0, 0, 0.025, 1)                 // (an inch over the road under the wheels, as the soft patches are)
            let strength: Float = (day ? 0.7 : 0.45) * min(1, litNow)
            let leftOver: Float = 1 - strength
            var su = CU(vp: vp, model: model, eye: SIMD4(eye, 1), sun: SIMD4(sunTravels, exposure), sunIrr: SIMD4(sunIrradiance, sunReach), sky: SIMD4(sky, 1), skyMap: skyMap, fog: fog,
                        extra: SIMD4<Float>(0, 0, 0, leftOver))
            su.wheel = SIMD4<Float>(p0.x, p0.y, p0.z, 0); su.wheelAt = SIMD4<Float>(up, 0)
            enc.setRenderPipelineState(pa); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
            enc.setVertexBuffer(vb, offset: 0, index: 0)
            var cur = -2; var started = false
            for p in parts where p.count > 0 && p.material < mats.count && casterMats.contains(p.material) {
                if !started || p.wheel != cur {
                    started = true; cur = p.wheel
                    su.model = p.wheel >= 0 && p.wheel < 4 ? wheelModel(p.wheel, false) : model
                    enc.setVertexBytes(&su, length: MemoryLayout<CU>.stride, index: 1); enc.setFragmentBytes(&su, length: MemoryLayout<CU>.stride, index: 1)
                }
                enc.drawIndexedPrimitives(type: .triangle, indexCount: p.count, indexType: .uint32, indexBuffer: ib, indexBufferOffset: p.first * 4)
            }
            let throwM = SIMD2<Float>(sunTravels.x, sunTravels.y) / max(-sunTravels.z, 0.15)          // metres of shadow for each metre of height
            let reachM: Float = min(6, simd_length(throwM) * 1.4)
            let qx: Float = ground.x + throwM.x * 0.7 * inchesPerMetre, qy: Float = ground.y + throwM.y * 0.7 * inchesPerMetre
            let hx: Float = (carLength * 0.5 + reachM + 0.6) * inchesPerMetre, hy: Float = (carWidth * 0.5 + reachM + 0.6) * inchesPerMetre
            var qu = ShadowU(vp: vp, centre: SIMD4<Float>(qx, qy, ground.z + 1.0, yaw), size: SIMD4<Float>(hx, hy, 0, 0))
            enc.setRenderPipelineState(pb); enc.setDepthStencilState(dAll)
            enc.setVertexBytes(&qu, length: MemoryLayout<ShadowU>.stride, index: 1); enc.setFragmentBytes(&qu, length: MemoryLayout<ShadowU>.stride, index: 1)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
        }
        // (23 Dec) The glass last, laid over the cabin: half of what is behind it comes through (less where one looks flat along it).
        if fx.glass, !seenFromInside, let xp = try? pipe("carx", format, vertexLayout: true, alpha: true) {
            u.model = model; u.wheel = SIMD4<Float>(0, 0, 0, 0); u.wheelAt = SIMD4<Float>(0, 0, 0, 0); u.heat.w = 0; u.extra.w = 0.5
            enc.setRenderPipelineState(xp); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
            enc.setVertexBuffer(vb, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<CU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<CU>.stride, index: 1)
            enc.setFragmentTexture(self.sky ?? white, index: 1); enc.setFragmentTexture(envReady ? envCube : noCube, index: 2); enc.setFragmentSamplerState(sampler, index: 0)
            for p in parts where p.count > 0 && p.material < mats.count && mats[p.material].params.z == 2 {
                var m = mats[p.material]
                enc.setFragmentBytes(&m, length: MemoryLayout<Mat>.stride, index: 2); enc.setFragmentTexture(textures[p.material] ?? white, index: 0)
                enc.drawIndexedPrimitives(type: .triangle, indexCount: p.count, indexType: .uint32, indexBuffer: ib, indexBufferOffset: p.first * 4)
            }
            u.extra.w = 0
        }
    }
}

/// What the driver's hands feel through the phone (its Taptic Engine; nothing on a device without one, in the self-driving
/// test, or with -no-haptics): a tick for each gear, a knock when the car meets the rail or another car, the anti-lock
/// brakes' pulse under the fingers, and a rumble that follows the tyres: coarse on the shoulder's stones, a buzz when they
/// slide or spin, a hard grind along the rail. Nothing on smooth asphalt (a good road is quiet in the hands).
final class DriveHaptics {
    private let engine: CHHapticEngine
    private var rumble: CHHapticAdvancedPatternPlayer?
    /// The anti-lock's pulse is felt and no longer rattles (every full press of the brake sets it off); -feel-old: as before.
    private let soft: Bool = DriveCar.feel("-feel-old")
    private var running = false, level: Float = 0, sharpness: Float = 0, quietFor: Float = 0, sinceSent: Float = 1, absClock: Float = 0, lastGear = 1, lastHit: Float = 0, clock: Float = 0, secondTick: Float = 0
    init?() {
        guard !LaunchArgs.all.contains("-no-haptics"), CHHapticEngine.capabilitiesForHardware().supportsHaptics, let e = try? CHHapticEngine() else { return nil }
        engine = e; e.playsHapticsOnly = true; e.isAutoShutdownEnabled = false
        e.stoppedHandler = { [weak self] _ in DispatchQueue.main.async { self?.running = false; self?.rumble = nil } }
        e.resetHandler = { [weak self] in DispatchQueue.main.async { self?.running = false; self?.rumble = nil } }
        _ = awake()                                                   // started with the game: the first gear change must not wait for it
    }
    private func awake() -> Bool {
        if running { return true }
        do { try engine.start(); running = true } catch { running = false }
        return running
    }
    /// One knock (0 to 1 strong; 0 dull to 1 sharp).
    func knock(_ strength: Float, _ sharp: Float) {
        guard strength > 0.02, awake() else { return }
        let ev = CHHapticEvent(eventType: .hapticTransient, parameters: [CHHapticEventParameter(parameterID: .hapticIntensity, value: min(1, strength)),
                                                                         CHHapticEventParameter(parameterID: .hapticSharpness, value: min(1, max(0, sharp)))], relativeTime: 0)
        guard let pattern = try? CHHapticPattern(events: [ev], parameters: []), let pl = try? engine.makePlayer(with: pattern) else { return }
        try? pl.start(atTime: CHHapticTimeImmediate)
    }
    /// One frame of the car, as it is felt since 24 December, afternoon (-old-haptics: `step` below). Up a gear: one firm tick; down: two light ones, close
    /// together. The tyres near their limit: a low hum under the fingers that grows into a flutter as they slide. Steel on steel: a blow by its
    /// strength, then a hard, uneven grind for as long as the car scrapes. The anti-lock's pulse, the shoulder's stones, a bump. A good road: nothing.
    func feel(dt: Float, speed: Float, gear: Int, struck: Float, bumped: Float, scrape: Float, absOn: Bool, gravel: Float, slide: Float, edge: Float, wheelSpin: Float, waiting: Bool, revving: Float = 0) {
        clock += dt; if clock > 1000 { clock = 0 }
        if gear != lastGear {
            if !waiting, speed > 1 { if gear > lastGear { knock(0.5, 0.6) } else { knock(0.26, 0.45); secondTick = 0.045 } }
            lastGear = gear
        }
        if secondTick > 0 { secondTick -= dt; if secondTick <= 0 { knock(0.3, 0.7) } }
        if struck > 0 { knock(0.35 + 0.65 * struck, 0.55 - 0.3 * struck) } else if bumped > 0, !waiting { knock(bumped, 0.2) }
        if absOn, speed > 3, !waiting { absClock += dt; if absClock > 0.083 { absClock = 0; if soft { knock(0.24, 0.5) } else { knock(0.4, 0.85) } } } else { absClock = 0.083 }
        var want: Float = 0, sharp: Float = 0.3
        let uneven: Float = 0.75 + 0.25 * sin(clock * 37); let stones: Float = min(1, gravel) * min(1, speed / 10) * uneven * 0.5
        if stones > want { want = stones; sharp = 0.55 }
        let hum: Float = 0.2 * edge; if hum > want { want = hum; sharp = 0.1 }
        let past: Float = max(0, min(1, (slide - 0.35) * 2)), flutter: Float = 0.42 + 0.14 * sin(clock * 52); let sliding: Float = past * min(1, speed / 8) * flutter; if sliding > want { want = sliding; sharp = 0.2 }
        let spinning: Float = 0.45 * min(1, wheelSpin) * max(0, 1 - speed / 22); if spinning > want { want = spinning; sharp = 0.25 }
        let engine: Float = 0.26 * revving; if engine > want { want = engine; sharp = 0.15 + 0.35 * revving }          // (held at the line, the throttle open)
        let grit: Float = sin(clock * 61) * sin(clock * 23); let grinding: Float = scrape * (0.68 + 0.2 * grit); if grinding > want { want = grinding; sharp = 0.85 }
        if waiting { want = 0 }
        level += (want - level) * min(1, dt * 22); sharpness += (sharp - sharpness) * min(1, dt * 14)
        play(dt)
    }
    /// One frame of the car.
    func step(dt: Float, speed: Float, gear: Int, hit: Float, absOn: Bool, gravel: Float, slide: Float, wheelSpin: Float, waiting: Bool) {
        if gear != lastGear { if !waiting, speed > 1 { knock(gear > lastGear ? 0.42 : 0.3, 0.55) }; lastGear = gear }
        if hit > lastHit + 0.25 { knock(0.5 + 0.5 * hit, 0.35) }           // metal on metal: a heavy, dull knock
        lastHit = hit
        if absOn, speed > 3, !waiting { absClock += dt; if absClock > 0.085 { absClock = 0; knock(0.4, 0.85) } } else { absClock = 0.085 }
        // the rumble: the strongest of what the tyres are doing
        var want: Float = 0, sharp: Float = 0.3
        let stones: Float = 0.5 * min(1, gravel) * min(1, speed / 10)
        if stones > want { want = stones; sharp = 0.55 }
        let sliding: Float = 0.55 * max(0, min(1, (slide - 0.35) * 2)) * min(1, speed / 8)
        if sliding > want { want = sliding; sharp = 0.2 }
        let spinning: Float = 0.45 * min(1, wheelSpin) * max(0, 1 - speed / 22)
        if spinning > want { want = spinning; sharp = 0.25 }
        let grinding: Float = hit > 0.05 && speed > 2 ? 0.85 : 0
        if grinding > want { want = grinding; sharp = 0.9 }
        if waiting { want = 0 }
        level += (want - level) * min(1, dt * 14); sharpness += (sharp - sharpness) * min(1, dt * 14)
        play(dt)
    }
    /// The rumble at the strength and sharpness reached: started when there is something to feel, stopped after a while of nothing.
    private func play(_ dt: Float) {
        sinceSent += dt
        if level < 0.02 {
            quietFor += dt
            if quietFor == dt, let r = rumble { try? r.sendParameters([CHHapticDynamicParameter(parameterID: .hapticIntensityControl, value: 0, relativeTime: 0)], atTime: CHHapticTimeImmediate) }          // (the last strength sent stayed under the fingers for a second and a half)
            if quietFor > 1.5, let r = rumble { try? r.stop(atTime: CHHapticTimeImmediate); rumble = nil }
            return
        }
        quietFor = 0
        if rumble == nil {
            guard awake() else { return }
            let ev = CHHapticEvent(eventType: .hapticContinuous, parameters: [CHHapticEventParameter(parameterID: .hapticIntensity, value: 1),
                                                                             CHHapticEventParameter(parameterID: .hapticSharpness, value: 0.5)], relativeTime: 0, duration: 30)
            guard let pattern = try? CHHapticPattern(events: [ev], parameters: []), let pl = try? engine.makeAdvancedPlayer(with: pattern) else { return }
            pl.loopEnabled = true
            do { try pl.start(atTime: CHHapticTimeImmediate); rumble = pl; sinceSent = 1 } catch { return }
        }
        if sinceSent > 0.033, let r = rumble {                              // thirty times a second is as fast as a hand can tell
            sinceSent = 0
            try? r.sendParameters([CHHapticDynamicParameter(parameterID: .hapticIntensityControl, value: min(1, level), relativeTime: 0),
                                   CHHapticDynamicParameter(parameterID: .hapticSharpnessControl, value: (sharpness - 0.5) * 2, relativeTime: 0)], atTime: CHHapticTimeImmediate)
        }
    }
}

/// Driving: the car on the level's route, the chase camera with free look, the input.
final class DriveMode {
    let route: DriveRoute; let car = DriveCar(); let renderer: DriveRenderer; let auto: Bool; let birds: DriveBirds
    /// The car's sound (made as it plays) and the tracks its tyres leave. The self-driving test is silent unless -loud; -silent turns sound off.
    let sound: DriveSound?; let marks: DriveMarks
    /// The smoke of its sliding tyres (Smoke.swift).
    let smoke = TyreSmoke()
    /// What the hands feel through the phone (none in the self-driving test).
    let haptics: DriveHaptics?
    /// Other cars on the road (-no-traffic leaves the road empty).
    let traffic: DriveTraffic
    /// The sprint: the clock starts with the car's first metre and stops one kilometre on (or near the road's end, if it is shorter);
    /// then the car is put back at the start. The best time is kept on the phone.
    private(set) var timing = false, lapClock: Double = 0, lastTime: Double? = nil, best: Double? = nil
    /// The painted kilometre joins its end to its start: laps, one after another, without a stop (a time stays on the screen for five seconds).
    private var joinedNow = false; private var carSeen: SIMD3<Float>? = nil, joinGap = SIMD3<Float>(0, 0, 0); private static let joinHold: Bool = !LaunchArgs.all.contains("-no-join-hold")          // (carSeen: the car as the camera saw it, metres: right, up, ahead)
    /// Where along the road the lap line is for the car, and how far it is taken back there (m); nil: not known yet.
    private var loopBack: Float? = nil, loopLine: Float = 0
    /// How far the car's nose points away from the road where the pictures reach all round (rad): the camera follows it there.
    private var turnedOff: Float = 0
    private var lineRevs = false; private var lapShown: Double = 0, wholeLap = false, placed = false
    private var finishedFor: Double = -1; private var finishIndex = 0; private let bestKey: String
    private var standing: Float = 0
    /// How far along the sprint the car is (0 to 1) and the metres left to its line.
    var sprintProgress: (Float, Float) {
        let start = startPoint(); let last: Int = max(start + 1, min(route.points.count - 1, finishIndex)); let total: Float = max(1, route.along[last] - route.along[start]); let done: Float = route.along[routeIndex] - route.along[start]
        return (max(0, min(1, done / total)), max(0, total - done))
    }
    /// The views the camera button steps through: behind the car, further back and higher, low and close, and from the nose (no car in the picture).
    /// DASH: a camera inside the car, behind the screen, as a dash camera sees the road (the glass is not drawn from inside).
    static let cameraNames = ["CHASE", "FAR", "LOW", "NOSE", "DASH"]
    var camMode: Int = { if let k = LaunchArgs.all.lastIndex(of: "-cam"), k + 1 < LaunchArgs.all.count, let v = Int(LaunchArgs.all[k + 1]), v >= 0, v < 5 { return v }; return 0 }()
    /// For drive-status.json: what hands, wheel and front tyres did (degrees): with nothing pressed for half a second (must be 0), while something was, and for how many seconds.
    var steeringSeen: [String: Double] { return ["aloneDeg": Double(shown.alone) * 57.29578, "heldDeg": Double(shown.held) * 57.29578, "pressedSeconds": Double(shown.pressed)] }
    /// How much of a small camera's lens the picture should show (0 none; the dash camera 1): set for the camera pass.
    var lensLook: Float { camMode == 4 ? 1 : (camMode == 3 ? 0.35 : 0) }
    var timerText: String {
        func show(_ t: Double, _ places: Int) -> String { let m = Int(t) / 60; let sec = t - Double(m * 60); return places == 1 ? String(format: "%d:%04.1f", m, sec) : String(format: "%d:%05.2f", m, sec) }
        if timing { if lapShown > 0, let l = lastTime { var out = "LAP  " + show(l, 2); if let b = best { out += "    BEST  " + show(b, 2) }; return out }; return show(lapClock, 1) }
        if let l = lastTime { var out = "FINISH  " + show(l, 2); if let b = best { out += "    BEST  " + show(b, 2) }; return out }
        if let b = best { return "BEST  " + show(b, 2) }
        return ""
    }
    var steerIn: Float = 0, gas = false, brakePedal = false, leftHeld = false, rightHeld = false
    /// How far the held pedals are down (1 but for -slide-pedals: DriveKeys).
    var gasDepth: Float = 1, brakeDepth: Float = 1
    /// The level around the start is still arriving: the car waits (the self-driving test and its clock too).
    var waiting = false
    /// The car was put back at the start (the self-driving test's next lap): it waits there until that part of the level is drawn again.
    var needsGround = false
    private static let helpGiven: Bool = LaunchArgs.all.contains("-lane-help") || LaunchArgs.all.contains("-no-lane-help") || LaunchArgs.all.contains("-no-assist")
    /// What is seen of the steering (DriveShown) and of the weight (DriveLean).
    let shown = DriveShown(), weight = DriveLean()
    /// -arrows: with -autodrive, a thumb by the clock: left for 0.6 s, nothing, right for 0.6 s, nothing, six seconds round. The car holds its lane by the steering help in between, as in
    /// a player's drive, and hands, wheel and front tyres are shown by the player's own rule: they may move in those two moments only. Standing too (-crawl 0).
    private static let slowReturn = LaunchArgs.all.contains("-slow-return")
    /// -turned-old: the camera behind a car that stands across the road goes over the rail, as before 26 December, 08:40
    private static let turnedOld = LaunchArgs.all.contains("-turned-old")
    /// Parked, the camera beside the car goes the last step to where a picture was really taken: from there it is seen as it was taken, whole; from in between two it is put together out of both (a plant twice over, fences in splinters). -no-snap: as before
    static let snapEye = !LaunchArgs.all.contains("-no-snap")
    /// -stand-turned DEG: wherever the car is put it stands turned so far to the left of the road (for films: -crawl 0)
    private static let standTurned: Float = { let a: [String] = LaunchArgs.all; if let k = a.lastIndex(of: "-stand-turned"), k + 1 < a.count, let x = Float(a[k + 1]) { return x * Float.pi / 180 }; return 0 }()
    private static let arrows = LaunchArgs.all.contains("-arrows"); private var arrowClock: Float = 0
    private var askSeen: Float = 0; private static let showSteer = LaunchArgs.all.contains("-show-steer"); private static let realWheels = LaunchArgs.all.contains("-real-wheels")
    private let hands = DriveHands()                              // the arrows' steering, eased in like a wheel turned by hand
    /// Self-driving test: what each part of the picture costs the GPU (a different part left out every 8 s; probeSummary holds the means).
    weak var probing: SurfaceWorld?
    private(set) var probe = -1; var probeSums: [Int: (ms: Double, n: Int)] = [:]; private var baseSmall: Float?
    /// From 60 s of a self-driving test, each part left out in turn for 1.5 s, round and round (heat drifts out of the comparison).
    static let probeNames = ["everything", "no haze", "no camera pass", "no small plants", "no relief or puddles", "no car mirror", "no car", "no leaves at all",
                             "nothing drawn (sky colour only)", "nothing drawn, no camera pass"]
    /// -look-deg D: the camera begins swung round the car by D degrees; -park-at M: the car M metres into the pictures' stretch (with -crawl 0 it stands there): for measuring (25 December).
    private static func given(_ flag: String) -> Float? { if let k = LaunchArgs.all.lastIndex(of: flag), k + 1 < LaunchArgs.all.count { return Float(LaunchArgs.all[k + 1]) }; return nil }
    /// -look-hold: ... and stays swung while the car drives (it does not come back behind it): for measuring that way of drawing at speed.
    static let lookHold: Bool = LaunchArgs.all.contains("-look-hold")
    static let lookStart: Float = (DriveMode.given("-look-deg") ?? 0) * Float.pi / 180
    var lookYaw: Float = DriveMode.lookStart, lookPitch: Float = 0, lookIdle: Float = 10, looking = false
    /// -ring-high: a finger lifts the camera by 0.9 m, as before; usual: by 0.4 m, as far as the pictures (all taken from 1.5 to 1.9 m up) show it cleanly.
    static let highLook: Bool = LaunchArgs.all.contains("-ring-high")
    private(set) var routeIndex = 0
    /// The body on its springs is the car's own (DriveCar.springs, stepped with the physics); these are its names here.
    private var bodyPitch: Float { car.pitchB }
    private var bodyRoll: Float { car.rollB }
    private var heave: Float { car.heave }
    private var heaveV: Float { car.heaveV }
    /// The road under each wheel against the chassis plane (m): what of the ground is not flat, and the road's own grain.
    private var roadUnder = [Float](repeating: 0, count: 4)
    /// The same without the road's long waves: where each wheel is drawn.
    private var wheelRoad = [Float](repeating: 0, count: 4)
    /// What each wheel raises (0 to 1) and of what kind (0 dust off the shoulder, 1 the smoke of a sliding tyre).
    private var dustNow = SIMD4<Float>(0, 0, 0, 0), dustKindNow = SIMD4<Float>(0, 0, 0, 0)
    /// Sparks off the rail: asked for this frame (the car is against it), and as shown.
    private var sparkWant: Float = 0, sparkNow: Float = 0
    private var lookSeen: Float = 0, lookPush: Float = 0, lookBefore: Float = 0, lookBack: Float = 0          // the swipe as the camera follows it, how fast it goes on by itself, how fast the camera comes back
    private var spotGap = SIMD3<Float>(repeating: 0), spotSpeed = SIMD3<Float>(repeating: 0), spotRest: Float = 0          // (how far the parked camera is moved to the place of the nearest picture, how fast it goes there, how long nobody has touched it)
    private var camHd: Float = 0, camPos = SIMD3<Float>(0, 0, 0), camLook = SIMD3<Float>(0, 0, 0), camT: Float = 0, kick: Float = 0, fovSoft: Float = 0, started = false
    /// The chase camera since 24 December, afternoon (-old-camera: the one before).
    private let chase = DriveEye(), newCamera: Bool = DriveCar.feel("-old-camera")
    private var camAx: Float = 0, camAy: Float = 0        // the car's push and side force as the camera feels them: eased, so the far world never twitches
    /// The road's layout across (metres from its centre line): the route runs down the right-hand lane; the asphalt's edge; the rails.
    static let laneOffset: Float = 1.8, asphaltEdge: Float = 4.0, railAt: Float = 5.6
    /// How many of the car's two sides have their wheels on the gravel shoulder (0, 1 or 2), and the road's own lean across (radians).
    private(set) var onGravel: Float = 0; private var roadRoll: Float = 0
    /// What of the ground under the four wheels is not a flat plane (metres): front left and rear right up by this, the other two down.
    private var wheelTwist: Float = 0
    /// How far behind (radians) each wheel's blurred copies trail: 0 while it turns slowly enough to be seen sharp.
    private(set) var wheelBlur = [Float](repeating: 0, count: 4); private var lastGear = 1; private var rhythmClock: Float = 0, rhythmBrakes = false; private static let rhythm: Bool = LaunchArgs.all.contains("-rhythm"); private var popSeed: UInt32 = 77
    private var gearHeard = 1
    /// When the exhaust cracks; how loud the car is altogether (0 to 1: it comes up from nothing when the car is set down somewhere, and idles softer once it has stood for a while); what is sounding.
    private let afterfire = DriveAfterfire(); private var carLoud: Float = 0; private var criedFor = 0, scraped = false, onStones = false
    /// The game comes back from a menu: the gas was let go by the menu, not by the player.
    func soundRests() { afterfire.rest(); carLoud = 0 }          // (and the car comes up again from nothing)
    private let newTouch: Bool = DriveCar.feel("-old-haptics"); private var lastHit: Float = 0, lastGravel: Float = 0, lastPressed: Float = 0
    var fov: Float = 52
    var lapStart = CACurrentMediaTime()
    /// Screenshots of what the phone drew (Documents/drive-shot-N.png), a few seconds apart from the start.
    var wantShot = false, shotCount = 0
    let shotTimes: [Double] = [4, 8, 12, 17, 23, 29, 35]             // all within the first lap (a kilometre at 90 km/h takes about 40 s)  (never while a player drives: opening the screen for one stopped the picture for 20 to 50 ms, seven times in the first 35 s)
    private static let wantsShots = LaunchArgs.all.contains("-shots")
    /// Laps the self-driving test has finished.
    private(set) var laps = 0; private var probeClock: Float = 0
    /// -crawl KMH: the self-driving speed (90 by default); 0 parks the car at the start (one scene, perfected frame by frame).
    /// Where the car starts: -start N (a route point), else -start-m METRES along the route; parked, 70 m in, so the road
    /// behind the camera is there too (the route's points are about 1 m apart).
    static let startIndex: Int? = { if let k = LaunchArgs.all.lastIndex(of: "-start"), k + 1 < LaunchArgs.all.count, let v = Int(LaunchArgs.all[k + 1]) { return max(0, v) }; return nil }()
    static let startMetres: Float = { if let k = LaunchArgs.all.lastIndex(of: "-start-m"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]) { return max(0, v) }; return crawlKmh < 0.5 ? 70 : 8 }()
    /// How far along the road a place stands (m).
    private func alongOf(_ p: SIMD3<Float>) -> Float {
        let i: Int = pointPast(p, 0); let q: SIMD3<Float> = route.points[i], y: Float = route.yaws[i]
        return route.along[i] + (p.x - q.x) * cos(y) + (p.y - q.y) * sin(y)
    }
    /// The route point this many metres past the one nearest to a place.
    private func pointPast(_ p: SIMD3<Float>, _ metres: Float) -> Int {
        var k = 0, bd = Float.greatestFiniteMagnitude; for (i, q) in route.points.enumerated() { let d: Float = simd_length_squared(SIMD2<Float>(q.x - p.x, q.y - p.y)); if d < bd { bd = d; k = i } }
        let from: Float = route.along[k]; while k < route.points.count - 2, route.along[k] - from < metres { k += 1 }
        return k
    }
    func startPoint() -> Int {
        if let i = DriveMode.startIndex { return i }
        if !LaunchArgs.all.contains("-start-m"), let e = Playback.shared?.ends { return min(route.points.count - 2, pointPast(e.first, DriveMode.given("-park-at").map { max(18, 6.8 + $0) } ?? 18)) }       // (past the first of the cloud's pictures: a camera swung round finds pictures behind it too)
        var d: Float = 0
        for k in 1..<route.points.count { d += simd_length(SIMD2(route.points[k].x - route.points[k - 1].x, route.points[k].y - route.points[k - 1].y)); if d >= DriveMode.startMetres { return k } }
        return 0
    }
    /// -weave: the self-driving car goes from side to side as a player does (Andrew's drive of 24 December: the camera turns up to six degrees), to see what the pictures do then.
    static let weave = LaunchArgs.all.contains("-weave")
    /// -launch: the self-driving car starts as a player does, again and again: it stands for a second and a half, full gas to 100 km/h, brakes to a stand; the engine held up at the line every
    /// second time. For films of the wheelspin, the smoke and the marks; with -lane-help 0.5 or 0 they are stronger.
    static let launches = LaunchArgs.all.contains("-launch"); private var launchClock: Float = 0, launchStop = false, launchCount = 0
    static let crawlKmh: Float = { if let k = LaunchArgs.all.lastIndex(of: "-crawl"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]) { return max(0, v) }; return 90 }()

    init(folder: URL, device: MTLDevice, auto: Bool) throws {
        route = try DriveRoute(url: folder.appendingPathComponent("openworld-poses.json")); renderer = try DriveRenderer(device: device, folder: folder); self.auto = auto
        birds = DriveBirds(route: route); marks = DriveMarks(device: device)
        traffic = DriveTraffic(route: route, cars: LaunchArgs.all.contains("-traffic") ? 3 : 0)          // (no other cars: Andrew, 23 December)
        bestKey = "saltline-best-\(route.points.count)"; let kept = UserDefaults.standard.double(forKey: bestKey); best = kept > 1 ? kept : nil
        let silent = LaunchArgs.all.contains("-silent") || (auto && !LaunchArgs.all.contains("-loud"))
        sound = silent ? nil : DriveSound(folder: folder)
        haptics = auto ? nil : DriveHaptics()
        car.wheelR = renderer.wheelRadius; TyreTraces.shared = TyreTraces.wanted ? TyreTraces(device: device, smoke: smoke, marks: marks) : nil
        if let k = LaunchArgs.all.lastIndex(of: "-lens-open"), k + 1 < LaunchArgs.all.count, let x = Float(LaunchArgs.all[k + 1]) { chase.lens = max(0.5, min(2.4, x)) }
        reset(at: startPoint())
    }

    /// For the film: the car put this many metres after the pictures' start; how far it is from there now.
    func film(at metres: Float) { guard let e = Playback.shared?.ends else { return }; let shots = shotCount; reset(at: min(route.points.count - 2, pointPast(e.first, 6.8 + metres))); shotCount = shots; needsGround = true }
    var filmMetres: Float { guard let e = Playback.shared?.ends else { return 0 }; return route.along[routeIndex] - alongOf(e.first) - 6.8 }
    func reset(at i: Int) {
        let k = max(0, min(route.points.count - 2, i)); let p = route.points[k]
        car.pos = SIMD2(p.x, p.y); car.z = p.z - 1.2; car.yaw = route.yaws[k] + DriveMode.standTurned; car.rest()
        routeIndex = k; camHd = car.yaw; chase.ready = false; car.pitch = route.climbs[k]; started = false; lapStart = CACurrentMediaTime(); marks.lift(); smoke.clear(); roadRoll = 0; wheelTwist = 0
        dustNow = SIMD4<Float>(0, 0, 0, 0); weight.rest(); launchClock = 0; launchStop = false
        afterfire.rest(); if !SoundParts.old { carLoud = 0 }
        timing = false; lapClock = 0; finishedFor = -1; finishIndex = min(route.points.count - 130, k + 1000)
        if newCamera, let e = Playback.shared?.ends { finishIndex = max(k + 1, pointPast(e.last, 5)) }
    }

    /// Ground height (metres) under a point, from the level's own triangles; nil while that tile is not on the GPU yet.
    private func ground(_ s: SurfaceWorld, _ x: Float, _ y: Float, _ zGuess: Float) -> Float? {
        let top = SIMD3<Float>(x, y, zGuess + 3) * inchesPerMetre
        guard let t = s.cast(top, SIMD3(0, 0, -1), maxT: 12 * inchesPerMetre) else { return nil }
        return (top.z - t) / inchesPerMetre
    }

    func freeLook(dx: Float, dy: Float) {
        lookIdle = 0
        if Playback.rules {          // (the cloud's pictures look down the road: a swipe turns the camera as far as they reach, softly, and lets it back)
            let open: Float = Playback.shared?.ringOpen ?? 0          // (right round the car where there are pictures from every side: the ring)
            let turnBy: Float = 0.0016 + 0.0069 * open, tipBy: Float = 0.0012 + 0.0008 * open; let most: Float = open > 0.9 ? 1000 : max(0.6, abs(lookYaw))
            lookYaw = max(-most, min(most, lookYaw - dx * turnBy)); lookPitch = max(-0.3, min(0.3, lookPitch + dy * tipBy)); return
        }
        lookYaw -= dx * 0.0085; lookPitch = max(-0.12, min(1.0, lookPitch + dy * 0.005))
    }

    /// The sounds that go on for a while: their beginnings, for the log.
    private func hear(_ cry: Float, spin: Float, edge: Float, speed: Float) {
        if cry > 0.34, speed > 1 { if criedFor == 0 { let why: String = car.slide >= cry ? "the tyres slide" : (spin >= cry ? "the wheels spin" : (edge >= cry ? "near the tyres' limit in a bend" : "the brakes' anti-lock")); SoundLog.shared.note("squeal", cry, why + ", \(Int(speed * 3.6)) km/h") }; criedFor = 60 } else if criedFor > 0 { criedFor -= 1 }
        let along: Bool = car.scrape > 0.05; if along, !scraped { SoundLog.shared.note("scrape", car.scrape, "along a rail") }; scraped = along
        let stones: Bool = onGravel > 0 && speed > 2; if stones, !onStones { SoundLog.shared.note("stones", 1, "a wheel on the shoulder") }; onStones = stones
    }

    /// One frame: input, physics (4 sub-steps), the road's edges, the ground, the camera.
    func advance(dt: Float, surface: SurfaceWorld?, camera: inout ViewCamera, pad: GCExtendedGamepad?) {
        var arrowWant: Float = (leftHeld ? 1 : 0) - (rightHeld ? 1 : 0)
        if auto, DriveMode.arrows, !waiting { arrowClock += dt; if arrowClock >= 6 { arrowClock -= 6 }; arrowWant = arrowClock < 1 || arrowClock >= 4.6 ? 0 : (arrowClock < 1.6 ? 1 : (arrowClock >= 4 ? -1 : 0)) }
        // An arrow is a switch; a steering wheel is turned by hand: DriveHands.
        // the steering help of the settings (0 full, 1 light, 2 off), unless a launch option says it
        if !DriveMode.helpGiven { car.laneHelp = SLSettings.shared.help == 0 ? 1 : (SLSettings.shared.help == 1 ? 0.5 : 0) }
        hands.full = car.newSteer && car.laneHelp > 0.75
        let arrow: Float = hands.steer(arrowWant, car.u, dt)
        var steer = max(-1, min(1, steerIn + arrow)), th: Float = gas ? gasDepth : 0, br: Float = brakePedal ? brakeDepth : 0
        if auto {                                                       // two clean laps (pictures in the first; each lap's mean GPU time), then a part left out every 1.5 s
            if laps >= 2, !waiting { probeClock += dt }
            probe = laps < 2 || waiting ? -1 : (Int(probeClock / 1.5) % DriveMode.probeNames.count)
            if let s = probing {
                if baseSmall == nil { baseSmall = s.smallPlantReach }
                s.skipFoliage = probe == 7; s.featureMask = (probe == 1 ? 1 : 0) | (probe == 4 ? 2 : 0); s.smallPlantReach = probe == 3 ? -1 : (baseSmall ?? .infinity)
            }
            renderer.roadMirror = probe == 5 ? 0 : 0.14 }
        if waiting { lapStart = CACurrentMediaTime() }
        if auto || DriveMode.wantsShots, shotCount < shotTimes.count, !wantShot, !waiting, CACurrentMediaTime() - lapStart > shotTimes[shotCount] { wantShot = true }
        if let p = pad {
            // (a stick is finer near its middle; its play, 0.08 to either side, is taken off, so that the wheel begins from nought and does not jump)
            let x: Float = p.leftThumbstick.xAxis.value, past: Float = max(0, abs(x) - 0.08) / 0.92; if past > 0 { let way: Float = x > 0 ? -1 : 1; steer = way * (car.newSteer ? past * (0.45 + 0.55 * past) : past) }
            th = max(th, p.rightTrigger.value); br = max(br, p.leftTrigger.value)
            let lx = p.rightThumbstick.xAxis.value, ly = p.rightThumbstick.yAxis.value
            if abs(lx) > 0.12 || abs(ly) > 0.12 { freeLook(dx: lx * 900 * dt, dy: -ly * 500 * dt) }
        }
        askSeen = auto ? (DriveMode.showSteer ? sin(Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 628.3185)) * 2) : (DriveMode.arrows ? arrow : 0)) : steer          // (-show-steer: the self-driving car shows its front wheels turning, for a film)
        if auto {                                                       // pure pursuit along the route at a steady 90 km/h
            let ahead = route.points[min(route.points.count - 1, routeIndex + max(14, Int(car.u * 0.45)))]
            let toSide: Float = SLFilm.shared.across + (DriveMode.weave ? 1.5 * sin(Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 628.3185)) * 1.3) : 0), aheadYaw: Float = route.yaws[min(route.points.count - 1, routeIndex + max(14, Int(car.u * 0.45)))]          // (-film-at: so far to the left of the lane's middle)
            let to = SIMD2(ahead.x, ahead.y) + SIMD2<Float>(-sin(aheadYaw), cos(aheadYaw)) * toSide - car.pos; let want = atan2(to.y, to.x); var d = want - car.yaw; d = atan2(sin(d), cos(d))
            // (the wheel angle that carries the car through the point ahead, whatever the steering's range at this speed)
            let lookAhead: Float = max(simd_length(to), 3); let bend: Float = 2 * sin(d) / lookAhead
            if car.newGuide {                                            // (as with the full steering help: at 300 km/h it keeps its line to a hand's breadth; the pursuit above weaved by a metre)
                let at = route.road(at: car.pos, near: routeIndex); let off: Float = simd_dot(car.pos - at.line, SIMD2<Float>(-sin(at.yaw), cos(at.yaw)))
                car.laneHelp = DriveMode.launches && DriveMode.helpGiven ? car.laneHelp : 1; steer = DriveMode.arrows ? arrow : max(-0.6, min(0.6, (toSide - off) * 0.35))
            } else { car.laneHelp = 0; steer = car.ask(for: bend * 1.15) }
            let target: Float = DriveMode.crawlKmh / 3.6
            if DriveMode.crawlKmh < 0.5 { th = 0; br = 1; steer = 0 } else {
            th = car.u < target ? min(1, (target - car.u) * 0.4) : 0; br = car.u > target + 3 ? 0.3 : 0
            if DriveMode.launches {
                launchClock += dt
                if launchStop { th = 0; br = 1; if car.u < 0.2 { launchStop = false; launchClock = 0; launchCount += 1 } }
                else if launchClock < 1.5 { th = 0; br = 1; lineRevs = launchCount % 2 == 1 && launchClock > 0.4 } else { lineRevs = false; th = 1; br = 0; if car.u > 27.8 { launchStop = true } }
            } else if DriveMode.rhythm {                                        // -rhythm: full throttle for five seconds, hard on the brakes down to 45 km/h, and again: gears, lamps, springs and flames all have their turn
                if rhythmBrakes { th = 0; br = 1; if car.u < 12.5 { rhythmBrakes = false; rhythmClock = 0 } }
                else { th = 1; br = 0; rhythmClock += dt; if rhythmClock > 5 || car.u > 50 { rhythmBrakes = true } }
            } }
            if routeIndex >= route.points.count - 20 { let shots = shotCount; reset(at: startPoint()); shotCount = shots; laps += 1; needsGround = true }
        }
        let atLine: Bool = !waiting && SL.menu && SLFlow.shared.holding && SLFlow.shared.phase == .countdown; car.revs = lineRevs ? 1 : (atLine ? th : 0)
        if waiting || (SL.menu && SLFlow.shared.holding) { th = 0; br = !waiting && SLFlow.shared.rollsOut ? 0.42 : 1 }
        let rounds: Bool = Playback.shared?.ends != nil && Playback.drawnOnce && !LaunchArgs.all.contains("-sprint")          // (-sprint: a stop at the line, as before)
        if !auto, !placed, Playback.shared?.ends != nil { placed = true; if abs(car.u) < 0.5, DriveMode.startIndex == nil, !LaunchArgs.all.contains("-start-m") { reset(at: startPoint()); needsGround = true } }
        if lapShown > 0 { lapShown -= Double(dt) }
        if !auto, car.u < 0, let e = Playback.shared?.ends, route.along[routeIndex] < route.along[pointPast(e.first, 13)] { car.u *= exp(-dt * 9); if car.u > -0.05 { car.u = 0 } }          // (backwards no further than the pictures reach)
        if !auto {                                                       // the sprint's clock
            let moving = abs(car.u) > 0.5
            if rounds {
                if timing { lapClock += Double(dt) } else if !waiting, moving { timing = true; lapClock = 0; lastTime = nil; wholeLap = abs(route.along[routeIndex] - route.along[startPoint()]) < 25 }
            } else if finishedFor >= 0 {                                        // over the line: hard on the brakes, then back to the start
                th = 0; br = 1; finishedFor += Double(dt)
                if finishedFor > 2.2 { let keep = lastTime; reset(at: startPoint()); lastTime = keep; needsGround = true }
            } else if timing {
                lapClock += Double(dt)
                if routeIndex >= finishIndex {
                    timing = false; lastTime = lapClock; finishedFor = 0
                    if best == nil || lapClock < (best ?? 0) { best = lapClock; UserDefaults.standard.set(lapClock, forKey: bestKey) }
                }
            } else if !waiting, moving, finishIndex > routeIndex + 200 { timing = true; lapClock = 0; lastTime = nil }
        }
        if !started, abs(car.u) < 0.01 { started = th > 0 || auto }
        // (in daylight the road is drying: water lies only in its low places, and the tyres run on dry asphalt nearly everywhere)
        let wetRoadNow: Float = surface?.wetness ?? 0.85
        car.wet = renderer.skyMap.z > 2.5 ? min(wetRoadNow, 0.3) : wetRoadNow
        // The rails (steel 5.6 m either side of the road's middle, which lies 1.8 m left of the route) are the car's own to meet, corner by
        // corner, inside its steps: DriveCar.rail.
        let here = route.road(at: car.pos, near: routeIndex); let r0: SIMD3<Float> = route.points[routeIndex], a0: Float = car.newRail ? here.yaw : route.yaws[routeIndex]; let across0 = SIMD2<Float>(-sin(a0), cos(a0))
        car.roadYaw = here.yaw; car.roadBend = here.bend; car.roadCrest = here.crest
        if car.newGuide {
            // the bend a tenth of a second ahead, and the tightest of the next second and a half; past the lap line the road goes on from its beginning
            let fast: Float = max(car.u, 0), from: Float = route.along[routeIndex] + (car.pos.x - r0.x) * cos(here.yaw) + (car.pos.y - r0.y) * sin(here.yaw)
            if loopBack == nil, let e = Playback.shared?.ends, Playback.drawnOnce { let f: Float = alongOf(e.first), l: Float = alongOf(e.last); loopLine = l + 6.4; loopBack = l - f - 0.75 }
            func bendAt(_ m: Float) -> Float { if let b = loopBack, rounds, m > loopLine { return route.bend(at: m - b) }; return route.bend(at: m) }
            car.roadSoon = bendAt(from + fast * 0.1); var tight: Float = 0
            for q in 0..<7 { tight = max(tight, abs(bendAt(from + fast * 0.25 * Float(q)))) }
            car.roadTight = tight
        }
        car.railOn = true; car.railNormal = across0; car.railPoint = (car.newRail ? here.line : SIMD2<Float>(r0.x, r0.y)) + across0 * DriveMode.laneOffset
        car.railGap = DriveMode.railAt - 0.08; car.halfLong = renderer.carLength * 0.5; car.halfWide = renderer.carWidth * 0.5
        car.parked = waiting || (SL.menu && SLFlow.shared.holding) || finishedFor >= 0 || lineRevs || (auto && DriveMode.crawlKmh < 0.5)
        car.advance(dt, throttleIn: th, brakeIn: br, steerIn: steer, road: roadUnder)
        if !(car.u.isFinite && car.v.isFinite && car.r.isFinite && car.pos.x.isFinite && car.pos.y.isFinite && car.yaw.isFinite) { let shots = shotCount; reset(at: routeIndex); shotCount = shots }
        // The road's edges. The route is the middle of the right-hand lane, 1.8 m right of the road's centre line; the asphalt ends
        // 4.0 m from the centre and the guard rails stand 5.6 m from it. (Until 22 December the car was held 4.55 m either side of
        // the route itself: it could pass through the right-hand rail and was stopped short in the left-hand lane.)
        routeIndex = route.nearest(car.pos, near: routeIndex)
        // the stretch the cloud has painted, round and round: past its last picture the car goes on from the first, at the same speed and place across the road
        if let e = Playback.shared?.ends, Playback.drawnOnce, camMode < 3 {
            let fwd = SIMD2<Float>(e.forward.x, e.forward.y), fwdFirst = SIMD2<Float>(e.headFirst.x, e.headFirst.y), gap = SIMD2<Float>(camPos.x - e.last.x, camPos.y - e.last.y)
            if car.u < 0, simd_dot(car.pos - SIMD2(e.first.x, e.first.y), fwdFirst) < 6.4 { car.u = 0 }          // (backwards past the first picture: it stops there)
            let past: Float = simd_dot(gap, fwd), away: Float = simd_length(gap)
            if past > -2 - car.u * 0.1, past < 1, away < 45 { SLDissolve.shared.near = true }      // (the last frames before it are kept, one after the other: Saltline.swift)
            if newCamera, past > -0.6, away < 45, away > 30 || (Playback.shared?.firstReady ?? true) {
                // The camera has reached the last picture: the car and the camera behind it are taken, as they stand to the road, to where the first
                // begins: the place across it, the angle to it, the speeds, the springs, the height over it and the camera's lag all stay.
                let was = route.road(at: car.pos, near: routeIndex); let place: Float = route.along[routeIndex] + (car.pos.x - route.points[routeIndex].x) * cos(was.yaw) + (car.pos.y - route.points[routeIndex].y) * sin(was.yaw)
                let first: Float = alongOf(e.first), to: Float = first + (place - alongOf(e.last)) + 0.75
                var k: Int = pointPast(e.first, 0); while k < route.points.count - 2, route.along[k + 1] <= to { k += 1 }
                let part: Float = max(0, min(1, (to - route.along[k]) / max(0.1, route.along[k + 1] - route.along[k])))
                joinedNow = true                                       // (for the black box)
                func between(_ v: [Float]) -> Float { return v[k] + (v[k + 1] - v[k]) * part }
                let yaw1: Float = between(route.yaws), climb1: Float = between(route.climbs), turn: Float = atan2(sin(yaw1 - was.yaw), cos(yaw1 - was.yaw))
                let across: Float = simd_dot(car.pos - was.line, SIMD2<Float>(-sin(was.yaw), cos(was.yaw))); let mid: SIMD2<Float> = route.line[k] + (route.line[k + 1] - route.line[k]) * part
                let z0: Float = car.z - route.height(at: place); var z1: Float = route.height(at: to) + z0
                if chase.steady { let there: SIMD2<Float> = mid + SIMD2<Float>(-sin(yaw1), cos(yaw1)) * across; if let s = surface, let g = ground(s, there.x, there.y, z1) { z1 = g } }
                let rise: Float = z1 - car.z; let toLeft: SIMD2<Float> = SIMD2<Float>(-sin(yaw1), cos(yaw1)); let spot: SIMD2<Float> = mid + toLeft * across; smoke.carry(car.pos.x, car.pos.y, car.z, spot.x, spot.y, z1, turn)
                car.pos = mid + SIMD2<Float>(-sin(yaw1), cos(yaw1)) * across; car.yaw += turn; car.z = z1; car.pitch += climb1 - was.climb; routeIndex = k
                chase.carry(turn, rise, climb1 - was.climb); camHd += turn; camPos = .zero; camLook = .zero; marks.lift()
                SLFlow.shared.crossed(late: Double((past + 0.6) / max(car.u, 1))); if !(Playback.shared?.joined ?? false) { SLDissolve.shared.begin(0.4) }      // the lap line; the old place dissolves into the new
                if !auto, rounds, timing {                                 // a lap: its time, and on without a pause
                    lastTime = lapClock; lapShown = 5; if wholeLap, best == nil || lapClock < (best ?? 0) { best = lapClock; UserDefaults.standard.set(lapClock, forKey: bestKey) }
                    lapClock = 0; wholeLap = true
                }
            } else if !newCamera, simd_dot(gap, fwd) > -0.6, simd_length(gap) < 12, Playback.shared?.firstReady ?? true {
                let c0 = route.points[routeIndex], y0 = route.yaws[routeIndex]; let off: Float = simd_dot(car.pos - SIMD2(c0.x, c0.y), SIMD2(-sin(y0), cos(y0)))
                var k = 0, bd = Float.greatestFiniteMagnitude; for (i, q) in route.points.enumerated() { let d = simd_length_squared(SIMD2(q.x - e.first.x, q.y - e.first.y)); if d < bd { bd = d; k = i } }
                var gone: Float = 0; while k < route.points.count - 2, gone < 6.6 { gone += simd_length(SIMD2(route.points[k + 1].x - route.points[k].x, route.points[k + 1].y - route.points[k].y)); k += 1 }
                let c1 = route.points[k], y1 = route.yaws[k]; let turn: Float = y1 - y0
                car.pos = SIMD2(c1.x, c1.y) + SIMD2(-sin(y1), cos(y1)) * off; car.yaw += turn; camHd += turn; car.z = c1.z - 1.2; routeIndex = k; camPos = .zero; camLook = .zero; marks.lift()
                SLFlow.shared.crossed(late: Double((simd_dot(gap, fwd) + 0.6) / max(car.u, 1))); SLDissolve.shared.begin(0.4)      // the lap line; the old place dissolves into the new
            }
        }
        let c = route.points[routeIndex], ry = route.yaws[routeIndex]; let t = SIMD2(cos(ry), sin(ry)), nl = SIMD2(-t.y, t.x)
        let lat = simd_dot(car.pos - SIMD2(c.x, c.y), nl)
        let latC: Float = lat - DriveMode.laneOffset                  // metres left of the road's centre line
        // against a rail: sparks from the corner that touches; and should the car ever stand beyond one, it is put back
        if car.newRail { if car.scrape > 0.08 { sparkWant = min(1, abs(car.u) / 12) * min(1, car.scrape * 2); renderer.sparks.x = car.railSide; renderer.sparks.y = car.railFront ? 1.3 : -1.3 } }
        else if car.railPush > 1.5 {
            sparkWant = min(1, abs(car.u) / 12); renderer.sparks.x = car.railSide; renderer.sparks.y = car.railFront ? 1.3 : -1.3
        }
        let beyond: Float = abs(latC) - (DriveMode.railAt - renderer.carWidth * 0.5)
        if beyond > 0.4 { car.pos -= nl * (latC > 0 ? beyond : -beyond); car.v = 0; car.r = 0 }
        // gravel: a wheel past the asphalt's edge grips less and drags; with one side only on it the drag turns the car toward it
        let wheelOut: Float = 0.93
        let onL: Float = latC + wheelOut > DriveMode.asphaltEdge ? 1 : 0, onR: Float = latC - wheelOut < -DriveMode.asphaltEdge ? 1 : 0
        car.gravelL = onL; car.gravelR = onR
        onGravel = onL + onR
        if routeIndex <= 1 || routeIndex >= route.points.count - 2 {
            let along = simd_dot(car.pos - SIMD2(c.x, c.y), t)
            if (routeIndex <= 1 && along < 0) || (routeIndex >= route.points.count - 2 && along > 0) { car.pos -= t * along; car.u *= -0.2; car.hit = 1 }
        }
        car.hit = max(0, car.hit - dt * 2)
        sparkNow += (sparkWant - sparkNow) * min(1, dt * (sparkWant > sparkNow ? 30 : 7)); sparkWant = 0; renderer.sparks.z = sparkNow
        // the ground under the car, its pitch and a little body roll
        let f2 = SIMD2(cos(car.yaw), sin(car.yaw))
        if let s = surface {
            let zc = ground(s, car.pos.x, car.pos.y, car.z)
            if chase.steady { car.z += route.road(at: car.pos, near: routeIndex).climb * car.u * dt }          // (the road's climb is given to it: at 320 km/h up the last hill the car ran 18 cm deep in the road, and hopped at the lap line)
            if let z = zc { car.z += (z - car.z) * min(1, dt * 25) } else { car.z += (c.z - 1.2 - car.z) * min(1, dt * 5) }
            // The ground under each wheel. From the four: the slope along the car (its pitch), the lean across (the road's camber,
            // a banked bend, one side down on the shoulder), and what is left over, which no flat car can follow: one pair of
            // opposite wheels up, the other down. Each wheel is drawn at its own height; the body rides above on its springs.
            let wc = renderer.wheelCentres
            if wc.count >= 4 {
                let l2 = SIMD2<Float>(-f2.y, f2.x)
                let p0: SIMD2<Float> = car.pos + f2 * wc[0].x + l2 * wc[0].y, p1: SIMD2<Float> = car.pos + f2 * wc[1].x + l2 * wc[1].y
                let p2: SIMD2<Float> = car.pos + f2 * wc[2].x + l2 * wc[2].y, p3: SIMD2<Float> = car.pos + f2 * wc[3].x + l2 * wc[3].y
                let g0 = ground(s, p0.x, p0.y, car.z), g1 = ground(s, p1.x, p1.y, car.z), g2 = ground(s, p2.x, p2.y, car.z), g3 = ground(s, p3.x, p3.y, car.z)
                if let fl = g0, let fr = g1, let rl = g2, let rr = g3, abs(fl - car.z) < 0.5, abs(fr - car.z) < 0.5, abs(rl - car.z) < 0.5, abs(rr - car.z) < 0.5 {
                    let front: Float = (fl + fr) * 0.5, rear: Float = (rl + rr) * 0.5, leftZ: Float = (fl + rl) * 0.5, rightZ: Float = (fr + rr) * 0.5
                    let base: Float = max(1, wc[0].x - wc[2].x), across: Float = max(1, wc[0].y - wc[1].y)
                    car.pitch += (atan2(front - rear, base) - car.pitch) * min(1, dt * 12)
                    let lean: Float = max(-0.12, min(0.12, atan2(leftZ - rightZ, across))); roadRoll += (lean - roadRoll) * min(1, dt * 10)
                    let twist: Float = max(-0.06, min(0.06, (fl - fr - rl + rr) * 0.25)); wheelTwist += (twist - wheelTwist) * min(1, dt * 18)
                }
            }
        } else { car.z += (c.z - 1.2 - car.z) * min(1, dt * 5) }
        // The road under each wheel, for the springs (DriveCar.springs, stepped with the physics above). What of the ground
        // is not a flat plane; the road's grain (asphalt is never flat: a few millimetres over a car's length, a millimetre
        // over a stride; the shoulder's stones are rough and its ground uneven); and the road's long waves, 6 mm over 15 m,
        // which the wheels follow unseen and the body floats over: at 90 km/h it rises and falls 5 mm and nods a sixth of a
        // degree, at 250 km/h it sits still (tried in the Python copy). The wheels are drawn on the ground and its grain only.
        do {
            let wc = renderer.wheelCentres; let l2 = SIMD2<Float>(-f2.y, f2.x)
            let tw: [Float] = [wheelTwist, -wheelTwist, -wheelTwist, wheelTwist]
            let calmer: Float = car.newGuide ? 1 - 0.8 * DriveCar.clamp((abs(car.u) - 15) / 40, 0, 1) : 1
            let moving: Float = min(1, abs(car.u) / 15) * (car.newSprings ? 0.4 : 1) * calmer, rough: Float = (car.newSprings ? 0.5 : 1) * calmer       // (a good road: the body floats over it, it does not wag)
            for i in 0..<min(4, wc.count) {
                let p: SIMD2<Float> = car.pos + f2 * wc[i].x + l2 * wc[i].y
                let offRoad: Float = i % 2 == 0 ? onL : onR
                let long: Float = sin(p.x * 0.83 + p.y * 0.31) * sin(p.y * 0.67 - p.x * 0.22)
                let short: Float = sin(p.x * 2.9 + 1.3) * sin(p.y * 3.3 + 0.4)
                var hgt: Float = (0.0025 * long + 0.001 * short) * rough
                let w1: Float = sin(p.x * 0.41 + p.y * 0.17) * sin(p.y * 0.37 - p.x * 0.13 + 0.6)
                var wave: Float = 0.006 * w1 + 0.003 * sin(p.x * 1.07 - p.y * 0.52 + 2.1)
                if offRoad > 0 {
                    let stones: Float = sin(p.x * 5.1 + p.y * 2.3) * sin(p.y * 6.7 - p.x * 1.9)
                    hgt += 0.012 * stones + 0.006 * sin(p.x * 13.0 + p.y * 11.0)
                    wave += (car.newSprings ? 0.045 : 0.02) * sin(p.x * 1.7 + p.y * 0.9) * sin(p.y * 1.3 - p.x * 0.6)
                }
                wheelRoad[i] = tw[i] + hgt
                roadUnder[i] = tw[i] + hgt + wave * moving
            }
        }
        // (the nod at a gear change is the springs' own now: the drive is cut for a tenth of a second, the nose drops a third of a
        //  degree and comes back; tried in the Python copy)
        // The exhausts: a flame and a crack at a change up under power and at a change down with its blip; and while the engine runs down from
        // high revs with the throttle shut, single pops, five a second at most.
        do {
            var bang: Float = 0; let quickNow: Bool = !waiting && abs(car.u) > 4
            if !SoundParts.old {
                let away: Int = waiting || car.parked ? 1 : 0, up: Bool = car.gearNow > lastGear; bang = afterfire.step(car.throttle, car.rpm, car.u, car.gearNow, lastGear, away, dt)
                if bang > 0 { SoundLog.shared.note("crack", bang, up ? "change up at full gas, \(Int(car.rpm)) rpm" : "gas let go at high revs, \(Int(car.rpm)) rpm") }
            } else if quickNow && car.gearNow > lastGear && car.rpm > 5800 && car.throttle > 0.6 { bang = 1 }
            else if quickNow && car.gearNow < lastGear && car.rpm > 4200 { bang = 0.6 }
            else if quickNow && car.throttle < 0.05 && car.rpm > 4600 {
                popSeed = popSeed &* 1_664_525 &+ 1_013_904_223; let dice: Float = Float(popSeed >> 8) / Float(1 << 24)
                if dice < dt * 5 * min(1, (car.rpm - 4600) / 1500) { bang = 0.45 + 0.35 * dice / max(dt * 5, 0.0001) }
            }
            if bang > 0 { renderer.flame = max(renderer.flame, SoundParts.old ? bang : min(1, bang * 5)); sound?.pop(bang); if SoundParts.old { SoundLog.shared.note("crack", bang, "as before: gas \(car.throttle), \(Int(car.rpm)) rpm, gear \(lastGear) to \(car.gearNow)") } }
            else { renderer.flame *= exp(-dt * 13); if renderer.flame < 0.02 { renderer.flame = 0 } }
        }
        lastGear = car.gearNow
        // The cloud's car (Playback.swift) moves with the springs, its rear tyres roll with the wheels' own speeds (each side its own: a locked or
        // spinning wheel shows), its lamps follow the brakes, and the rain lamp flashes four times a second under hard braking.
        do {
            weight.step(car.ax, car.ay, car.pitchB, car.rollB, car.heave, dt)
            var m = Playback.motion; m.pitch = Playback.lean(weight.pitch, 0.03, 0.0425); m.roll = Playback.lean(weight.roll, 0.03, 0.0455); m.heave = Playback.lean(weight.heave, 0.026, 0.038); if car.racing { m.roll /= 1.3; m.heave /= 1.3 }          // (what draws the body makes both 1.3 times larger: a stiff body is shown as it is)
                 // (the picture can lean 0.045, 0.06, 0.05: softly up to that, never against it)
            let wl: Float = car.wheelW[2], wr: Float = car.wheelW[3]; let turn: Float = 2 * Float.pi
            m.turnL = (m.turnL + wl * dt).truncatingRemainder(dividingBy: turn); m.turnR = (m.turnR + wr * dt).truncatingRemainder(dividingBy: turn)
            let one: Float = 1.0 / 120; m.rateL = wl * one; m.rateR = wr * one
            m.brake = renderer.brakeGlow
            let flash: Float = sin(camT * 25) > 0 ? 1 : 0; m.rain = car.absOn || (car.brake > 0.8 && abs(car.u) > 12) ? flash : renderer.brakeGlow * 0.6
            Playback.motion = m
        }
        // The wheels as drawn. A 120 Hz screen shows a wheel 120 times a second: turning faster than about a fifth of a radian a
        // frame, its spokes seem to stand still or run backwards. So the drawn turn per frame eases off toward that limit
        // (always forward, always moving), and the spokes blur by how much faster the wheel really turns.
        let capW: Float = 0.2 / max(dt, 1.0 / 240)
        for i in 0..<4 {
            let w = car.wheelW[i]; var a = car.wheelAngle[i] + capW * tanh(w / capW) * dt
            if abs(a) > 500 { a = a.truncatingRemainder(dividingBy: 2 * .pi) }
            car.wheelAngle[i] = a
            let real = abs(w) * dt; wheelBlur[i] = real > 0.1 ? min(0.5, (real - 0.1) * 0.9) * (w >= 0 ? 1 : -1) : 0
        }
        // Each wheel as it stands. The inner front wheel of a corner turns more than the outer (both roll round one centre); a
        // racing car's wheels stand a few degrees in at the top, and lean a little with the body as it rolls.
        do {
            // (what is seen goes by the player's asking alone: DriveShown. -real-wheels: the angle the car really drives by, for a test)
            let byHand: Float = shown.step(askSeen, car.u, dt); let seenAngle: Float = DriveMode.realWheels ? max(-0.42, min(0.42, car.steer)) : byHand
            let L: Float = car.a + car.b, half: Float = car.track * 0.5; let tn: Float = tan(seenAngle)
            let left: Float = atan(L * tn / max(0.5, L - half * tn)), right: Float = atan(L * tn / max(0.5, L + half * tn))
            let follow: Float = bodyRoll * 0.3
            renderer.wheelSteer = [left, right, 0, 0]; CarBody.steer = SIMD2<Float>(left, right)
            // the driver's head: into the bend, ahead when the car brakes, outward as it corners; it follows a little late
            let want = SIMD3<Float>(max(-0.12, min(0.16, -3.2 * weight.pitch)), max(-0.12, min(0.12, -3.0 * weight.roll)), max(-0.35, min(0.35, seenAngle * 1.1))); RealCar.sway += (want - RealCar.sway) * (1 - exp(-dt * 7))
            renderer.wheelLean = [0.03 + follow, -0.03 + follow, 0.022 + follow, -0.022 + follow]      // (1.7 and 1.3 degrees in at the top: at 3 and 2.5 the wheels looked splayed from behind)
            // each wheel stands on its own piece of road, and a loaded tyre stands flatter (the outer ones in a corner, the fronts under braking)
            let sq = car.squash
            renderer.wheelLift = [wheelRoad[0] - sq[0], wheelRoad[1] - sq[1], wheelRoad[2] - sq[2], wheelRoad[3] - sq[3]]
            renderer.discHeat = car.brakeHeat; CarBody.heat = car.brakeHeat
        }
        car.roll = bodyRoll
        renderer.brakeGlow += ((car.brake > 0.05 && car.u > 0.5 ? 1 : 0) - renderer.brakeGlow) * min(1, dt * 18)
        // the other cars: each keeps its lane; touching one costs speed and shakes the camera
        traffic.step(dt: dt, route: route, player: car.pos, playerIndex: routeIndex) { [weak self] x, y, z in
            guard let self = self, let s = surface else { return nil }; return self.ground(s, x, y, z) }
        for k in traffic.cars.indices where traffic.cars[k].on {
            let o = traffic.cars[k]; let gap = car.pos - SIMD2<Float>(o.pos.x, o.pos.y); let dist = simd_length(gap)
            if dist < 2.5, dist > 0.01 {
                car.pos += gap / dist * (2.5 - dist); car.u *= 0.35; car.v *= 0.35; car.r *= 0.3; car.hit = 1; traffic.struck(k)
                car.pitchV -= 0.25                                      // the nose dips with the blow
            }
        }
        // what the tyres leave on the road, and what the car sounds like
        // (how wet the tyres run: in daylight nearly dry, so they leave no wet tracks and hiss little)
        let wetNow: Float = car.wet, spNow: Float = simd_length(SIMD2(car.u, car.v))
        do {
            let left = SIMD2<Float>(-f2.y, f2.x); var contact: [SIMD3<Float>] = [], strength: [Float] = [], life: [Float] = []
            let cloudRoad: Bool = Playback.rules && !TyreTraces.old, dt4: Float = min(dt, 0.05)          // (the pictures' road is dry: rubber alone marks it, and it stays for the lap: two and a half minutes)
            var where3: [Float] = [], rubs: [Float] = []
            let locked: Float = car.brake > 0.9 && spNow > 4 ? 0.34 : 0, sliding: Float = max(0, car.slide - 0.45) * 1.6
            let spinning: Float = min(1, car.wheelSlip * 1.2) * max(0, 1 - spNow / 22)
            for i in 0..<4 {
                let c = renderer.wheelCentres[i]; let xy = car.pos + f2 * c.x + left * c.y
                contact.append(SIMD3(xy.x, xy.y, car.z + tan(car.pitch) * c.x))
                if cloudRoad {
                    let stones: Float = i % 2 == 0 ? onL : onR, rubbing: Float = stones > 0 ? 0 : car.rub[i], z: Float = car.z + tan(car.pitch) * c.x; where3 += [xy.x, xy.y, z]; rubs.append(waiting ? 0 : rubbing)
                    // (brakes held hard with the anti-lock at work: a faint grey line of each tyre, no more)
                    let braked: Float = car.brFoot > 0.7 && spNow > 9 && stones == 0 ? 0.13 : 0, rubbed: Float = 0.62 * TyreSmoke.soft(rubbing, 0.4, 3.6); let dark: Float = waiting ? 0 : max(braked, rubbed); strength.append(dark); life.append(150); continue
                }
                let rear = i >= 2; var mostRubber: Float = max(locked, sliding); if rear { mostRubber = max(mostRubber, spinning) }
                let dryness: Float = 1 - 0.45 * wetNow; let rubber: Float = min(0.6, mostRubber) * dryness
                let rolling: Float = min(1, spNow / 6); let water: Float = rear ? wetNow * 0.2 * rolling : 0
                if rubber > water { strength.append(rubber); life.append(50) } else { strength.append(water); life.append(4.5) }
            }
            if cloudRoad, TyreTraces.shared != nil {
                let calm: Bool = Alive.shared?.parts.wind == false; let blow: Float = Alive.gust(car.pos, Alive.clock); let hard: Float = calm ? 0 : 0.35 + 2.4 * blow * blow; let wind: SIMD2<Float> = Alive.windTo * hard          // (the leaves' own wind: Alive.swift)
                let tread: Float = car.wheelW[2] * car.wheelR; let ahead: Bool = car.u >= 0 && tread > car.u + 0.5; smoke.step(dt4, where3, rubs, car.yaw, car.u, car.v, ahead, wind.x, wind.y)
            }
            marks.step(dt: dt, contact: contact, left: left, strength: strength, life: life) { [weak self] x, y, z in
                guard let self = self, let s = surface else { return nil }; return self.ground(s, x, y, z) }
        }
        // What the wheels raise. On the shoulder: dust and grit, more the faster the car and the harder the wheel works. On the
        // asphalt: the smoke of a tyre that slides or spins on a dry road. And the car's own skirt of dirt, which builds while
        // it runs on the shoulder (slowly, through the wet) and stays.
        do {
            let dry: Float = 1 - 0.7 * car.wet; let sliding: Float = max(0, car.slide - 0.45) * 1.6
            let spinning: Float = min(1, car.wheelSlip * 1.2) * max(0, 1 - spNow / 22)
            for i in 0..<4 {
                if Playback.rules && !TyreTraces.old { dustNow[i] = 0; continue }          // (no dust and no dirt; the smoke is Smoke.swift's)
                let off: Float = i % 2 == 0 ? onL : onR; let rear = i >= 2; let kindWant: Float = off > 0 ? 0 : 1
                var want: Float = 0
                if off > 0 {
                    let power: Float = rear ? car.throttle * 0.5 : 0
                    let work: Float = min(1, car.slide * 2 + power + car.brake * 0.4)
                    want = min(1, spNow / 10) * (0.55 + 0.45 * work) * (1 - 0.5 * car.wet)
                } else {
                    let most: Float = rear ? max(sliding, spinning) : sliding
                    want = min(1, most * dry)
                }
                // (dust already in the air does not turn to smoke when the wheel comes back onto the road: it thins out first)
                if dustKindNow[i] != kindWant { if dustNow[i] < 0.05 { dustKindNow[i] = kindWant } else { want = 0 } }
                let k: Float = want > dustNow[i] ? 9 : 2.5
                dustNow[i] += (want - dustNow[i]) * min(1, dt * k)
            }
            renderer.dust = dustNow; renderer.dustKind = dustKindNow
            let rollingNow: Float = min(1, spNow / 8)
            let gather: Float = Playback.rules && !TyreTraces.old ? 0 : 0.07 * (onL + onR) + 0.004 * wetNow
            renderer.dirt = min(1, renderer.dirt + dt * rollingNow * gather)
        }
        // how near the tyres are to all they can give (0 well inside, 1 there): one hears and feels it before the car slides
        let sideG: Float = abs(car.ay) / 9.81; let nearLimit: Float = max(0, min(1, (sideG - 0.9) / 0.35)); let edge: Float = nearLimit * min(1, spNow / 12)
        // a blow against the rail; a bump: a wheel off the asphalt's edge or back onto it, the springs run onto their rubber
        let struck: Float = car.hit > lastHit + 0.08 ? car.hit : 0; lastHit = car.hit; var bumped: Float = 0
        if onGravel != lastGravel { if spNow > 5 { bumped = 0.45 }; lastGravel = onGravel }
        let pressed: Float = max(max(car.travel[0], car.travel[1]), max(car.travel[2], car.travel[3])); if pressed > 0.052 && lastPressed <= 0.052 && spNow > 10 { bumped = max(bumped, 0.5) }; lastPressed = pressed
        if SLSettings.shared.buzz == 0 { }                              // (vibration off in the settings)
        else if newTouch { haptics?.feel(dt: dt, speed: spNow, gear: car.gearNow, struck: struck, bumped: bumped, scrape: car.scrape, absOn: car.absOn, gravel: onGravel, slide: car.slide, edge: edge, wheelSpin: car.wheelSlip, waiting: waiting, revving: car.revs * min(1, max(0, car.rpm - 1500) / 4500)) }
        else { haptics?.step(dt: dt, speed: spNow, gear: car.gearNow, hit: car.hit, absOn: car.absOn, gravel: onGravel, slide: car.slide, wheelSpin: car.wheelSlip, waiting: waiting) }
        if let snd = sound {
            let cut: Float = car.shiftT > 0 ? 0.12 : 1; let asked: Float = car.racing ? car.enginePull : car.throttle * cut; let load: Float = waiting ? 0 : asked
            let lowSpeed: Float = max(0, 1 - spNow / 22); let spinNoise: Float = min(1, car.wheelSlip) * lowSpeed
            let lockNoise: Float = car.brake > 0.9 && spNow > 4 ? 0.5 : 0
            let gravelNoise: Float = onGravel > 0 && spNow > 3 ? 0.3 : 0          // tyres on the shoulder's stones
            let slideNoise: Float = max(max(car.slide, gravelNoise), max(spinNoise, lockNoise))
            // standing with no foot on a pedal for a quarter of a minute, the engine stops (as a modern car's does) and starts again with the throttle
            if spNow < 0.3, car.throttle < 0.02, car.revs < 0.02 { standing += dt } else { standing = 0 }
            if snd.fresh {
                let edgeCry: Float = edge * (SoundParts.old ? 0.7 : 0.3); let cry: Float = max(max(car.slide, edgeCry), max(spinNoise, car.absOn && spNow > 4 ? 0.5 : 0))
                let loudWant: Float = standing > 14 ? 0.6 : 1; carLoud += max(-dt / 6, min(dt / 0.4, loudWant - carLoud))          // (until 25 December the engine was gone at a stroke after 14 s)
                snd.set(rpm: car.rpm, load: load, speed: spNow, slide: cry, wet: wetNow, volume: SoundParts.old ? (standing > 14 ? 0 : 1) : carLoud)
                let wheelTurns: Float = abs(car.u) / car.wheelR / 6.2831853
                snd.more(scrape: car.scrape, side: car.railSide, shaft: wheelTurns * DriveCar.finalDrive, antiLock: car.absOn, sea: Alive.shared == nil ? 1 : 0)
                let changed: Bool = car.gearNow != gearHeard; gearHeard = car.gearNow
                snd.car(brakes: car.brFoot * min(1, spNow / 4), place: SoundParts.oldHum ? (SoundParts.old ? 0.85 : 0.45) : 0, gear: changed && spNow > 1 && !waiting ? (SoundParts.old ? 0.7 : 0.45) : 0)
                if changed, spNow > 1, !waiting { SoundLog.shared.note("clack", 0.45, "gear \(car.gearNow)") }
                hear(cry, spin: spinNoise, edge: edgeCry, speed: spNow)
                let acrossNow: Float = car.railOn ? simd_dot(car.pos - car.railPoint, car.railNormal) : 0; let toRight: Float = car.railOn ? car.railGap + acrossNow : 0, toLeft: Float = car.railOn ? car.railGap - acrossNow : 0
                snd.place(inside: camMode == 4 ? 1 : (camMode == 3 ? 0.35 : 0), right: toRight, left: toLeft)
                if struck > 0 { snd.blow(struck); SoundLog.shared.note("blow", struck, "against a rail, \(Int(spNow * 3.6)) km/h") }; if bumped > 0 { snd.bump(bumped); SoundLog.shared.note("bump", bumped, onGravel > 0 ? "a wheel over the asphalt's edge" : "the springs at their end") }
            } else { snd.set(rpm: car.rpm, load: load, speed: spNow, slide: slideNoise, wet: wetNow, volume: standing > 14 ? 0 : 1) }
        }
        if !SLLife.on { birds.step(dt: dt, route: route, car: SIMD3(car.pos.x, car.pos.y, car.z), index: routeIndex) { [weak self] x, y, z in
            guard let self = self, let s = surface else { return nil }; return self.ground(s, x, y, z + 3) } }
        let chasing: Bool = newCamera && camMode < 3
        // the chase camera: hung on a spring behind the car, led by where the car is going; swipes swing it round the car
        let sp = simd_length(SIMD2(car.u, car.v)); var hd = car.yaw
        if sp > 4 { var dv = atan2(car.v, car.u); dv = atan2(sin(dv), cos(dv)); hd = car.yaw + dv * 0.5
            hd += max(-0.09, min(0.09, car.r * 0.22)) * min(1, sp / 15) }          // and it looks a little into the bend, as a driver does
        var dh = hd - camHd; dh = atan2(sin(dh), cos(dh)); camHd += dh * (1 - exp(-dt * 3.6))
        if !looking { lookIdle = DriveMode.lookHold ? 0 : lookIdle + dt
            // (where the camera can go all the way round it stays where the finger left it while the car stands, a small turn too)
            let whole: Bool = (Playback.shared?.ringOpen ?? 0) > 0.9 && !LaunchArgs.all.contains("-ring-late")
            if Playback.rules, whole { if lookIdle > 1.4, sp > 3, abs(lookYaw) <= 0.0005 { lookPitch *= exp(-dt * 1.8) } }
            else if Playback.rules, abs(lookSeen) < 0.16, abs(lookYaw) < 0.62 { let k: Float = 1 - exp(-dt * 3.5); lookYaw *= 1 - k; lookPitch *= 1 - k }
            else if Playback.rules { }                                            // (swung round the car: below)
            else if lookIdle > 2.2, sp > 3 { let k = 1 - exp(-dt * 1.8); lookYaw = atan2(sin(lookYaw), cos(lookYaw)) * (1 - k); lookPitch *= 1 - k }
        }
        // the chase camera is the one the cloud's pictures are taken with (bake.py, LOOK): 6 m behind the car, 1.9 m up, looking at a point
        // 4 m ahead of it, 0.95 m up and 1.6 m toward the sea, 74 degrees across; -wide-camera for the wider one before 23 December
        let filmCam = camMode == 0 && !LaunchArgs.all.contains("-wide-camera")
        let backs: [Float] = [filmCam ? 5.98 : 5.9, 8.4, 4.7, 5.9, 5.9], ups: [Float] = [filmCam ? 1.9 : 1.75, 2.6, 1.08, 1.75, 1.75]
        let ease: Float = 1 - exp(-dt * 2.2); camAx += (car.ax - camAx) * ease; camAy += (car.ay - camAy) * ease
        let pull: Float = filmCam ? max(-0.4, min(0.4, camAx * 0.036)) : max(-0.9, min(0.75, camAx * 0.09)); let stretch: Float = filmCam ? 0.25 * min(1, sp / 70) : 0          // (at speed the car draws away a hand's breadth or two)
        let back: Float = backs[camMode] + pull + stretch
        let up: Float = ups[camMode] + max(-0.25, min(0.12, camAx * 0.025))
        let seenOnly: Bool = Playback.rules; if seenOnly, camMode != 0 { camMode = 0 }
        // Right round the car (the ring, Playback.swift): the camera follows the finger softly, goes on a little when it is let go, stays where it was put while the
        // car stands, and once the car drives comes back behind it: slow at first, slow at the end, about two seconds and a half.
        let nose: Float = car.yaw - route.road(at: car.pos, near: routeIndex).yaw; turnedOff = abs(atan2(sin(nose), cos(nose)))
        var room: Float = Playback.swipe.round, back2: Float = 5.98, ovalDown: Float = 0, ovalLook: Float = 0, ovalTan: Float = 0.75, ovalOver: Float = 0
        if seenOnly, let pb = Playback.shared {
            var swungNow: Float = looking ? max(0.05, abs(lookSeen)) : lookSeen; if chase.steady, turnedOff > 0.12 { swungNow = max(abs(swungNow), turnedOff) }          // (a car across the road: the pictures round it are fetched too)
            room = pb.swingRoom(car: SIMD3<Float>(car.pos.x, car.pos.y, car.z), speed: car.u, swung: swungNow, dt: dt); let round: Bool = room > 3.2
            if !round { self.lookYaw = atan2(sin(self.lookYaw), cos(self.lookYaw)); let w: Float = atan2(sin(lookSeen), cos(lookSeen)); lookSeen = w }
            if looking { let v: Float = (self.lookYaw - lookBefore) / max(dt, 0.001); lookPush += (max(-9, min(9, v)) - lookPush) * (1 - exp(-dt * 20)); lookBack = 0 }
            else if round, abs(self.lookYaw) > 0.1 || abs(lookPush) > 0.2 { self.lookYaw += lookPush * dt; lookPush *= exp(-dt * 5) } else { lookPush = 0 }
            // (the faster the car, the sooner and quicker it is behind it again: at 300 km/h he drove 330 m looking aside. -slow-return: always as at a walk)
            let hurry: Float = DriveMode.slowReturn ? 0 : DriveCar.clamp((sp - 14) / 28, 0, 1), waits: Float = 1.4 - 0.7 * hurry, spring: Float = 2.1 + 0.9 * hurry
            if !looking, lookIdle > waits, sp > 3, abs(self.lookYaw) > 0.0005, round || abs(lookSeen) >= 0.16 {
                let near: Float = atan2(sin(self.lookYaw), cos(self.lookYaw)); lookSeen += near - self.lookYaw; let pull: Float = -spring * spring * near - 2 * spring * lookBack          // (the short way round)
                lookBack += pull * dt; self.lookYaw = near + lookBack * dt; self.lookPitch *= exp(-dt * 1.8)
            } else if !looking { lookBack = 0 }
            // (let go beside the car: it comes to rest where a picture was taken, not between two of them)
            if round, !looking, abs(self.lookYaw) > 0.25, abs(lookPush) < 1.2, sp <= 3 || lookIdle <= waits { self.lookYaw += (Playback.nearestRest(self.lookYaw) - self.lookYaw) * (1 - exp(-dt * 5)) }
            lookBefore = self.lookYaw
            let wish: Float = round ? Playback.rest(self.lookYaw) : Playback.lean(self.lookYaw, room * (0.27 + 0.7 * max(0, room - 0.11) / 3.19), room); lookSeen += (wish - lookSeen) * (1 - exp(-dt * 18))
        }
        let lookYaw: Float = seenOnly ? lookSeen : self.lookYaw; let openNow: Float = max(0, min(1, (room - 0.11) / 0.6))
        let lookPitch: Float = seenOnly ? Playback.lean(self.lookPitch, 0.01 + 0.04 * openNow, self.lookPitch > 0 ? Playback.swipe.up + (DriveMode.highLook ? 0.10 : 0.02) * openNow : Playback.swipe.up) : self.lookPitch
        if seenOnly {
            let c0 = route.points[routeIndex], y0: Float = route.yaws[routeIndex]; let lat: Float = simd_dot(car.pos - SIMD2(c0.x, c0.y), SIMD2(-sin(y0), cos(y0)))
            // (the pictures round the car stand on an oval laid along the ROAD, between its rails. Until 26 December, 08:40 the finger's turn alone said where on it the camera is: with the car itself turned round it hung six metres straight behind it,
            // over the rail and the lawn, where no picture was ever taken: a fence and the grass in shreds at a house, and so at every place (Andrew's picture of 08:24). Now the whole turn against the road counts. -turned-old: as before)
            let camTo: Float = camHd + lookYaw - y0; let round1: Float = DriveMode.turnedOld || !chase.steady ? lookYaw : atan2(sin(camTo), cos(camTo))
            let o = Playback.oval(round1, back: 5.98, left: 5.25 + DriveMode.laneOffset - lat, right: 5.25 - DriveMode.laneOffset + lat); back2 = o.far; ovalDown = o.down - o.over; ovalLook = o.look; ovalTan = o.tan
            ovalOver = abs(sin(round1))
        }
        let turned: Float = atan2(sin(lookYaw), cos(lookYaw))
        let ah: Float = camHd + lookYaw, cp: Float = cos(lookPitch), spi: Float = sin(lookPitch)
        let sideOn: Float = seenOnly ? max(0, 1 - abs(lookYaw) * 4) : (abs(lookYaw) < 0.05 ? 1 : 0); let side: Float = max(-0.6, min(0.6, -camAy * (filmCam ? 0.02 : 0.05))) * sideOn
        let ca: Float = cos(ah), sa: Float = sin(ah); let horiz: Float = (back + back2 - 5.98) * cp
        let wx: Float = car.pos.x - ca * horiz - sa * side, wy: Float = car.pos.y - sa * horiz + ca * side, wz: Float = car.z + up - ovalDown + back * spi
        var want = SIMD3<Float>(wx, wy, wz)
        if let s = surface, let gz = ground(s, want.x, want.y, want.z + 2) { want.z = max(want.z, gz + 0.6) }
        if camPos == .zero || simd_length(camPos - want) > 30 { camPos = want } else { camPos.x = want.x; camPos.y = want.y; camPos.z += (want.z - camPos.z) * (1 - exp(-dt * (3 + 5 * ovalOver))) }
        if chasing {
            if chase.steady {
                let at = route.road(at: car.pos, near: routeIndex); chase.roadOn = true; chase.roadYaw = at.yaw; chase.roadBend = at.bend; let o: SIMD3<Float> = route.points[routeIndex]
                let onward: Float = (car.pos.x - o.x) * cos(at.yaw) + (car.pos.y - o.y) * sin(at.yaw); let behindIt: Float = route.along[routeIndex] + onward - 6.4; chase.roadBack = route.calmYaw(at: behindIt)
                chase.open = (seenOnly ? openNow : 1) * max(0, min(1, (turnedOff - 0.05) / 0.25))
                chase.place = simd_dot(car.pos - at.line, SIMD2<Float>(-sin(at.yaw), cos(at.yaw)))
            }
            chase.step(dt, car.yaw, car.u, car.v, car.r, car.ax, car.ay, car.z, route.road(at: car.pos, near: routeIndex).climb, th, seenOnly ? turned : lookYaw, lookPitch, backs[camMode] + back2 - 5.98, ups[camMode] - ovalDown, filmCam ? 4.0 : 3.2, filmCam ? (DriveEye.middle ? 0.6 : 1.6) : 0, filmCam ? 0.2 : 0.25, filmCam)
            if let s = surface, abs(lookYaw) > 0.3 || abs(lookPitch) > 0.1, let gz = ground(s, car.pos.x + chase.eye.x, car.pos.y + chase.eye.y, car.z + chase.eye.z + 2) { chase.eye.z = max(chase.eye.z, gz + 0.6 - car.z) }
            camPos = SIMD3<Float>(car.pos.x + chase.eye.x, car.pos.y + chase.eye.y, car.z + chase.eye.z); camHd = chase.hd
        }
        let swing: Float = sqrt(turned * turned + lookPitch * lookPitch); let fw: Float = max(0, 1 - swing * 1.5)
        // (the look point leads along the camera's own eased heading: the car's slip angle changes from one physics step to the next)
        let lead: Float = (filmCam ? 4.0 : 3.2) * fw, aside: Float = filmCam ? 1.6 * fw : 0
        let look = SIMD3<Float>(car.pos.x + cos(camHd) * lead - sin(camHd) * aside, car.pos.y + sin(camHd) * lead + cos(camHd) * aside, car.z + 0.75 - ovalLook + (filmCam ? 0.2 : 0.25) * fw)
        if camLook == .zero || simd_length(camLook - look) > 20 { camLook = look } else {
            camLook.x = look.x; camLook.y = look.y; camLook.z += (look.z - camLook.z) * (1 - exp(-dt * 2.5))
        }
        camT += dt; let shake: Float = car.hit * 0.06                 // only a knock moves the camera; speed alone does not
        let jx: Float = sin(camT * 17.3) * 0.6 + sin(camT * 31.7 + 1.3) * 0.4, jz: Float = sin(camT * 23.1 + 0.7) * 0.6 + sin(camT * 41.9) * 0.4
        var eye = camPos; eye.x += shake * jx; eye.z += shake * jz
        // the road comes through at speed (a millimetre or two from 150 km/h up), and plainly with wheels on the shoulder's stones
        let fastPart: Float = max(0, min(1, (sp - 40) / 40)), stonePart: Float = min(1, onGravel) * min(1, sp / 15)
        let roadShake: Float = 0.002 * fastPart + 0.009 * stonePart
        eye.z += roadShake * (sin(camT * 61.0) * 0.6 + sin(camT * 87.0 + 1.1) * 0.4); eye.x += roadShake * 0.5 * sin(camT * 73.0 + 0.5)
        let d = simd_normalize(camLook - eye)
        camera.eye = eye * inchesPerMetre; camera.yaw = atan2(d.y, d.x); camera.pitchUp = asin(max(-1, min(1, d.z))); camera.roll = filmCam ? 0 : max(-0.03, min(0.03, camAy * 0.0035))
        // a camera on a car shakes a little: faster, more; and the road's bumps come through
        let tt = Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 1000)), sf = min(1, sp / 30)
        kick += ((th) * min(1, sp / 15) - kick) * (1 - exp(-dt * 2))
        // the film camera opens by at most two degrees with speed and with the throttle, slowly, so that it is felt and not seen
        let wideWant: Float = 1.3 * min(1, sp / 70) + 0.6 * max(0, kick); fovSoft += (wideWant - fovSoft) * (1 - exp(-dt * 1.6))
        fov = filmCam ? 2 * atan(ovalTan * 1320 / 2868) * 180 / Float.pi + fovSoft : 50 + sp * 0.11 + kick * 3          // (38.07 degrees behind the car)
        // the cloud's pictures reach only so far to the side and so far round: the camera leans on those limits softly, and in the far
        // lane or in a slide the car moves across the picture instead (without this the frame fell back to the level's own scenery)
        if chasing {
            eye = camPos; camera.yaw = chase.yaw; camera.pitchUp = chase.pitch + tremble(sp); fov = chase.fov + (seenOnly ? 2 * atan(ovalTan * 1320 / 2868) * 180 / Float.pi - 38.09 : 0); camera.eye = placeOf(chase.eye)
        }
        if filmCam, let pb = Playback.shared {
            let turnedBy: Float = chase.steady ? max(swing, turnedOff) : swing; let free: Float = max(0, min(1, (turnedBy - 0.05) / 0.25))
            let near: Float = seenOnly ? 1 - openNow * free : max(0, 1 - swing * 8)                      // (a swipe round the car is free of it)
            var held = pb.hold(eye: eye, yaw: camera.yaw, pitch: camera.pitchUp, fov: fov)
            if chasing, chase.steady {
                // The chase camera keeps within the pictures by itself (DriveEye); of these limits it needs only the road's two ends. A swipe needs all of them.
                let t2 = SIMD3<Float>(cos(chase.roadYaw), sin(chase.roadYaw), 0); let ends: SIMD3<Float> = t2 * simd_dot(held.eye - eye, t2); let w: Float = max(0, min(1, (swing - 0.01) / 0.04)) * (DriveEye.middle ? 1 - openNow : 1)          // (with pictures for every side the camera needs none of these limits: they pulled it in and let it go again within a few degrees)
                let part: SIMD3<Float> = eye + ends; held = (part + (held.eye - part) * w, held.yaw * w, held.pitch)
            }
            if near > 0 {
                camera.eye = chasing ? placeOf(chase.eye + (held.eye - eye) * near) : (eye + (held.eye - eye) * near) * inchesPerMetre
                camera.yaw += held.yaw * near; camera.pitchUp += held.pitch * near
            }
            if chasing, chase.steady {          // (at speed and looking down the road the camera turns no further than the road's own pictures reach)
                let quick: Float = DriveCar.clamp((sp - 12) / 12, 0, 1) * max(0, 1 - swing / 0.06) * (1 - free); if quick > 0 { camera.yaw += pb.inside(eye: eye, yaw: camera.yaw, fov: fov) * quick }
            }
            if seenOnly { camera.pitchUp -= pb.overTop(car: SIMD3<Float>(car.pos.x, car.pos.y, car.z), yaw: camera.yaw, pitch: camera.pitchUp, fov: fov) }          // (never past the upper edge of the pictures round the car)
        }
        if chasing, seenOnly, DriveMode.snapEye, let pb = Playback.shared {
            let at: SIMD3<Float> = camera.eye * (1 / inchesPerMetre); let away: Float = DriveCar.clamp((abs(turned) - 0.35) / 0.35, 0, 1), still: Float = 1 - DriveCar.clamp((sp - 0.5) / 2.5, 0, 1), calm: Float = 1 - DriveCar.clamp((abs(lookPush) - 0.4) / 1.4, 0, 1)
            // (only once the finger is off the screen and the camera has come to rest by itself: then it glides there, slowly at first, in about a second and a half. While he swipes the camera is where the finger puts it, and the way back is as soft)
            spotRest = looking || calm < 0.9 ? 0 : spotRest + dt; let much: Float = spotRest > 0.12 ? away * still : 0; var goal = SIMD3<Float>(repeating: 0); if much > 0.001, let spot = pb.spot(eye: at) { goal = (spot - at) * much }
            let w: Float = 3.2; spotSpeed += ((goal - spotGap) * (w * w) - spotSpeed * (2 * w)) * dt; spotGap += spotSpeed * dt
            if looking, simd_length(spotGap) > 0 { spotSpeed = SIMD3<Float>(repeating: 0); spotGap *= exp(-dt * 2.2) }
            if simd_length(spotGap) > 0.002 {
                let c = SIMD3<Float>(car.pos.x, car.pos.y, car.z + 0.5), a: SIMD3<Float> = c - at, b: SIMD3<Float> = a - spotGap
                let ya: Float = atan2(a.y, a.x), yb: Float = atan2(b.y, b.x), la: Float = max(0.5, sqrt(a.x * a.x + a.y * a.y)), lb: Float = max(0.5, sqrt(b.x * b.x + b.y * b.y))
                camera.yaw += atan2(sin(yb - ya), cos(yb - ya)); camera.pitchUp += atan2(b.z, lb) - atan2(a.z, la); camera.eye += spotGap * inchesPerMetre
            }
        }
        // (26 December: where the kilometre begins again the road runs on without a dissolve; there the camera hung nine centimetres further behind the car from one frame to the next, for the road lies a little differently under them, and the car twitched by ten pixels.
        // The camera stays to the car as it was and takes that up within half a second. -no-join-hold: as it comes)
        if chasing, camMode < 3 {
            let f: SIMD3<Float> = camera.forward, r: SIMD3<Float> = SIMD3<Float>(sin(camera.yaw), -cos(camera.yaw), 0), u: SIMD3<Float> = simd_cross(r, f)
            func seen() -> SIMD3<Float> { let d: SIMD3<Float> = (placeOf(.zero) - camera.eye) / inchesPerMetre; return SIMD3<Float>(simd_dot(d, r), simd_dot(d, u), simd_dot(d, f)) }
            if joinedNow, DriveMode.joinHold, Playback.shared?.joined ?? false, let was = carSeen { let gap: SIMD3<Float> = seen() - was; joinGap = simd_length(gap) < 0.4 ? gap : .zero }
            if simd_length(joinGap) > 1e-4 { joinGap *= exp(-dt * 5); camera.eye += (r * joinGap.x + u * joinGap.y + f * joinGap.z) * inchesPerMetre }
            carSeen = seen()
        } else { carSeen = nil; joinGap = .zero }
        if filmCam {                                                     // (for the pictures of the car from every side)
            let spoke: Float = 2 * Float.pi / 5; func part(_ t: Float) -> Float { var x: Float = t.truncatingRemainder(dividingBy: spoke); if x > spoke / 2 { x -= spoke } else if x < -spoke / 2 { x += spoke }; return x }
            let m = Playback.motion; let fast: Float = max(abs(m.rateL), abs(m.rateR))
            Playback.around = Playback.Around(car: SIMD3<Float>(car.pos.x, car.pos.y, car.z), yaw: car.yaw, speed: car.u, swing: lookYaw, wheels: SIMD3<Float>(part(m.turnL), part(m.turnR), max(fast * 1.2, 0.0001)))
        }
        if camMode == 3 {                                                // from the nose: the road alone, low and fast
            let nose = SIMD3<Float>(car.pos.x + f2.x * 2.5, car.pos.y + f2.y * 2.5, car.z + 0.62 + heave)
            camera.eye = nose * inchesPerMetre; camera.yaw = car.yaw + lookYaw; camera.pitchUp = car.pitch + bodyPitch * 0.6 + lookPitch
            camera.roll = bodyRoll * 0.7; fov = 58 + sp * 0.12
        }
        renderer.seenFromInside = camMode == 4
        if camMode == 4 {                                                // inside, on the middle of the screen's lower edge, looking over the dash
            let m = model; let e = m * SIMD4<Float>(0.45, 0, 0.93, 1)
            camera.eye = SIMD3<Float>(e.x, e.y, e.z); camera.yaw = car.yaw + max(-1.2, min(1.2, lookYaw))
            camera.pitchUp = car.pitch + bodyPitch - 0.035 + max(-0.3, min(0.3, lookPitch)); camera.roll = bodyRoll
            // the car's own shake reaches a camera fixed to it
            camera.pitchUp += (sin(tt * 43.0) * sin(tt * 19.3) * 0.0016 + max(-0.006, min(0.006, heaveV * 0.014))) * sf
            fov = 62
        }
        if let box = DriveLog.shared { writeDown(box, dt: dt, steer: steer, arrow: arrow, camera: camera) }
        joinedNow = false
    }

    /// One line for the black box (DriveLog), in the order of DriveLog.names.
    private func writeDown(_ box: DriveLog, dt: Float, steer: Float, arrow: Float, camera: ViewCamera) {
        let phase: Int = SL.menu ? (SLFlow.shared.phase == .driving ? 1 : (SLFlow.shared.phase == .countdown ? 2 : 0)) : 1
        let pressed: Bool = leftHeld || rightHeld || gas || brakePedal || abs(steerIn) > 0.02
        guard phase > 0, box.wants(dt, moving: abs(car.u) > 0.1 || pressed, joined: joinedNow) else { return }
        let at = route.road(at: car.pos, near: routeIndex); let left = SIMD2<Float>(-sin(at.yaw), cos(at.yaw)); let side: Float = simd_dot(car.pos - at.line, left)
        let h: Float = car.yaw - at.yaw, heading: Float = atan2(sin(h), cos(h)); let au: Float = max(abs(car.u), 2.5), deg: Float = 57.29578
        let slipF: Float = car.steer - atan2(car.v + car.a * car.r, au), slipR: Float = -atan2(car.v - car.b * car.r, au)
        let ce: Float = camera.yaw - car.yaw, cameraTurn: Float = atan2(sin(ce), cos(ce)); let k: Float = 1 / inchesPerMetre
        let ex: Float = camera.eye.x * k - car.pos.x, ey: Float = camera.eye.y * k - car.pos.y; let cy: Float = cos(car.yaw), sy: Float = sin(car.yaw)
        let f0: Float = (leftHeld ? 1 : 0) + (rightHeld ? 2 : 0) + (gas ? 4 : 0) + (brakePedal ? 8 : 0) + (looking ? 16 : 0)
        let f1: Float = (car.absOn ? 1 : 0) + (car.tcOn ? 2 : 0) + (car.escOn ? 4 : 0)
        let f2: Float = (waiting ? 1 : 0) + (car.parked ? 2 : 0) + (Playback.drawing ? 4 : 0) + (auto ? 8 : 0)
        box.put(f0); box.put(steerIn); box.put(arrow); box.put(steer); box.put(car.helped); box.put(car.steer * deg)
        box.put(car.u * 3.6); box.put(car.v); box.put(car.r * deg); box.put(slipF * deg); box.put(slipR * deg); box.put(side); box.put(heading * deg); box.put(route.along[routeIndex])
        box.put(car.thFoot); box.put(car.brFoot); box.put(Float(car.gear)); box.put(car.rpm); box.put(car.ax); box.put(car.ay)
        box.put(car.railPush); box.put(car.hit); box.put(car.scrape); box.put(onGravel); box.put(f1); box.put(car.slide); box.put(car.wheelSlip)
        box.put(car.pitchB * deg); box.put(car.rollB * deg); box.put(car.heave * 1000); box.put(car.z); box.put(car.pitch * deg)
        box.put(cameraTurn * deg); box.put(camera.pitchUp * deg); box.put(ex * cy + ey * sy); box.put(ey * cy - ex * sy); box.put(camera.eye.z * k - car.z); box.put(fov); box.put(lookYaw * deg); box.put(lookPitch * deg)
        box.put(Float(camMode)); box.put(f2); box.put(at.bend * 1000); box.put(at.climb * 100); box.put(shown.angle * deg)
        // (since 25 December, 23:30: how the phone stands, so that every drive is a measurement: the graphics chip's time, heat 0 to 3, the scenery's sharpness, drawn from the pictures round the car, frames moved so far)
        let says: [Float] = Playback.shared?.standing ?? [0, 0, 0, 0]; box.put(says[0]); box.put(Float(ProcessInfo.processInfo.thermalState.rawValue)); box.put(says[1]); box.put(says[2]); box.put(says[3])
        box.endLine()
    }

    /// -road-shake X (1: 0.7 of a pixel up and down at 300 km/h, none under 90): the road felt through the camera, as other racing games have it. Off as a rule: "nothing may wiggle or shake" (Andrew).
    /// Made of slow swings that never step, so it cannot blink.
    private static let shakes: Float = { let all: [String] = LaunchArgs.all; guard let k = all.lastIndex(of: "-road-shake") else { return 0 }; let x: Float = k + 1 < all.count ? (Float(all[k + 1]) ?? 1) : 1; return max(0, min(3, x)) }()
    private func tremble(_ sp: Float) -> Float {
        if DriveMode.shakes <= 0 { return 0 }
        let fast: Float = max(0, min(1, (sp - 25) / 58)); let a: Float = sin(camT * 55) * 0.5, b: Float = sin(camT * 81 + 1.3) * 0.3, c: Float = sin(camT * 34 + 0.6) * 0.2
        return (a + b + c) * fast * fast * 0.00037 * DriveMode.shakes
    }
    /// A place given from the car's ground point (m), in the level's inches, rounded once only.
    private func placeOf(_ p: SIMD3<Float>) -> SIMD3<Float> {
        car.placed(); let k: Double = Double(inchesPerMetre), x: Double = (car.exact.x + Double(p.x)) * k, y: Double = (car.exact.y + Double(p.y)) * k, z: Double = (Double(car.z) + Double(p.z)) * k
        return SIMD3<Float>(Float(x), Float(y), Float(z))
    }

    /// The chassis: on the road, following its slope (the wheels are drawn with it).
    var chassis: simd_float4x4 { place(pitch: car.pitch, roll: roadRoll, lift: 0) }
    /// The body: the chassis plus the springs' pitch, roll and heave.
    var model: simd_float4x4 { place(pitch: car.pitch + bodyPitch, roll: roadRoll + bodyRoll, lift: heave) }
    private func place(pitch: Float, roll: Float, lift: Float) -> simd_float4x4 {
        let p = SIMD3(car.pos.x, car.pos.y, car.z + lift) * inchesPerMetre
        let cz = cos(car.yaw), sz = sin(car.yaw), cpt = cos(-pitch), spt = sin(-pitch), cr = cos(roll), sr = sin(roll)
        let rz = simd_float3x3(rows: [SIMD3<Float>(cz, -sz, 0), SIMD3<Float>(sz, cz, 0), SIMD3<Float>(0, 0, 1)])
        let ry = simd_float3x3(rows: [SIMD3<Float>(cpt, 0, spt), SIMD3<Float>(0, 1, 0), SIMD3<Float>(-spt, 0, cpt)])
        let rx = simd_float3x3(rows: [SIMD3<Float>(1, 0, 0), SIMD3<Float>(0, cr, -sr), SIMD3<Float>(0, sr, cr)])
        let r = rz * ry * rx; let k = inchesPerMetre
        return simd_float4x4(columns: (SIMD4<Float>(r.columns.0 * k, 0), SIMD4<Float>(r.columns.1 * k, 0), SIMD4<Float>(r.columns.2 * k, 0), SIMD4<Float>(p, 1)))
    }
    var groundPoint: SIMD3<Float> { SIMD3(car.pos.x, car.pos.y, car.z) * inchesPerMetre }
}


/// Life on the coast: gulls wheeling in small groups over the sea side, flapping and gliding; crows on the verge ahead of the car
/// that hop about and take off, away from the road, as it comes near. Positions in metres; drawn by DriveRenderer.encodeBirds.
final class DriveBirds {
    struct Gull { var c: SIMD3<Float>; var r: Float; var w: Float; var th: Float; var ph: Float; var s: Float }
    struct Crow { var p = SIMD3<Float>(0, 0, 0); var v = SIMD3<Float>(0, 0, 0); var yaw: Float = 0; var flying = false; var t: Float = 0; var hopT: Float = 1; var hop: Float = 0; var s: Float = 0.68; var ready = false; var ground: Float = 0 }
    private var gulls: [Gull] = []; private var crows: [Crow] = []; private var seed: UInt32 = 12345; private var t: Float = 0
    private func rnd() -> Float { seed = seed &* 1_664_525 &+ 1_013_904_223; return Float(seed >> 8) / Float(1 << 24) }
    init(route: DriveRoute) {
        let n = route.points.count; guard n > 10 else { return }
        for f in 0..<7 {                                            // groups along the stretch, most of them on the sea side (left)
            let i = min(n - 2, Int(rnd() * Float(n - 2))); let d = simd_normalize(SIMD2(route.points[i + 1].x - route.points[i].x, route.points[i + 1].y - route.points[i].y) + 1e-6)
            let side: Float = f < 5 ? 1 : -1; let off = 50 + rnd() * 170; let l = SIMD2(-d.y, d.x) * side * off
            let base = SIMD3(route.points[i].x + l.x, route.points[i].y + l.y, route.points[i].z + 12 + rnd() * 36)
            let dir: Float = rnd() < 0.5 ? 1 : -1
            for _ in 0..<(4 + Int(rnd() * 6)) {
                let r = 22 + rnd() * 50, sp = 8 + rnd() * 4
                gulls.append(Gull(c: base + SIMD3((rnd() - 0.5) * 30, (rnd() - 0.5) * 30, (rnd() - 0.5) * 10), r: r, w: dir * sp / r, th: rnd() * 6.283, ph: rnd(), s: 0.9 + rnd() * 0.25))
            }
        }
        crows = Array(repeating: Crow(), count: 9)
    }
    /// One frame. `car`: the car (metres); `index`: its place on the route; `ground`: the level's height under a point, if known.
    func step(dt: Float, route: DriveRoute, car: SIMD3<Float>, index: Int, ground: (Float, Float, Float) -> Float?) {
        t += dt; let n = route.points.count; guard n > 10 else { return }
        for k in gulls.indices { gulls[k].th += gulls[k].w * dt }
        for k in crows.indices {
            var c = crows[k]
            if !c.ready || (!c.flying && simd_dot(SIMD2(c.p.x - car.x, c.p.y - car.y), SIMD2(cos(route.yaws[min(n - 1, index)]), sin(route.yaws[min(n - 1, index)]))) < -40) || (c.flying && c.t > 9) {
                // a new crow somewhere 150 to 400 m ahead, on one of the verges (the route is the right-hand lane; the road's centre is 1.8 m left of it)
                let i = min(n - 2, index + 120 + Int(rnd() * 200)); let q = route.points[i]; let y = route.yaws[i]
                let l = SIMD2<Float>(-sin(y), cos(y)); let lat: Float = rnd() < 0.5 ? -(3.1 + rnd() * 1.6) : (6.7 + rnd() * 1.8)
                let x = q.x + l.x * lat + (rnd() - 0.5) * 3, yy = q.y + l.y * lat + (rnd() - 0.5) * 3
                guard let gz = ground(x, yy, q.z) else { c.ready = false; crows[k] = c; continue }
                c = Crow(p: SIMD3(x, yy, gz), v: .zero, yaw: rnd() * 6.283, flying: false, t: 0, hopT: rnd() * 2, hop: 0, s: 0.62 + rnd() * 0.12, ready: true, ground: gz)
            }
            c.t += dt
            if !c.flying {
                c.hopT -= dt
                if c.hopT < 0 { c.hopT = 0.5 + rnd() * 2.2; c.hop = 0.28; c.yaw += (rnd() - 0.5) * 1.6 }
                if c.hop > 0 { c.hop -= dt; c.p.x += cos(c.yaw) * 0.6 * dt; c.p.y += sin(c.yaw) * 0.6 * dt }
                let d = simd_length(SIMD2(c.p.x - car.x, c.p.y - car.y))
                if d < 24 + rnd() * 6 {                                  // the car is close: up and away from the road
                    let y = route.yaws[min(n - 1, index)]; let l = SIMD2<Float>(-sin(y), cos(y))
                    let away: Float = simd_dot(SIMD2(c.p.x - car.x, c.p.y - car.y), l) >= 0 ? 1 : -1
                    c.flying = true; c.t = 0; c.v = SIMD3(l.x * away * 7 + cos(y) * (2 + rnd() * 3), l.y * away * 7 + sin(y) * (2 + rnd() * 3), 3.2 + rnd())
                }
            } else {
                c.v.z += (0.8 - c.v.z) * min(1, dt * 0.6); c.p += c.v * dt; c.yaw = atan2(c.v.y, c.v.x)
            }
            crows[k] = c
        }
    }
    var instances: [DriveRenderer.BI] {
        var out: [DriveRenderer.BI] = []; let k = inchesPerMetre; out.reserveCapacity(gulls.count + crows.count)
        for g in gulls {
            let p = g.c + SIMD3(g.r * cos(g.th), g.r * sin(g.th), 1.5 * sin(t * 0.4 + g.ph * 6))
            let sp = abs(g.w) * g.r; let bank = atan(sp * sp / (g.r * 9.81)) * (g.w > 0 ? -1 : 1)
            let cyc = (t * 0.16 + g.ph).truncatingRemainder(dividingBy: 1); let flapping: Float = cyc < 0.35 ? 1 : 0
            let flap = flapping * sin(t * 2 * .pi * 3.1 + g.ph * 20) * 0.55 + (1 - flapping) * (0.1 + 0.04 * sin(t * 0.9 + g.ph * 9))
            out.append(.init(pos: SIMD4(p * k, g.s), rot: SIMD4(g.th + (g.w > 0 ? .pi / 2 : -.pi / 2), bank, 0.04, flap), look: SIMD4(0, 0, flapping > 0 ? 0.6 : -0.5, 0)))
        }
        for c in crows where c.ready {
            if c.flying {
                let flap = sin(c.t * 2 * .pi * 6.5) * 0.75; let climb = atan2(c.v.z, max(1, simd_length(SIMD2(c.v.x, c.v.y))))
                out.append(.init(pos: SIMD4(c.p * k, c.s), rot: SIMD4(c.yaw, 0, climb, flap), look: SIMD4(1, max(0, 1 - c.t * 4), 0.5, 1 + max(0, c.p.z - c.ground))))
            } else {
                let lift: Float = c.hop > 0 ? sin(min(1, (0.28 - c.hop) / 0.28) * .pi) * 0.09 : 0
                out.append(.init(pos: SIMD4((c.p + SIMD3(0, 0, 0.13 * c.s + lift)) * k, c.s), rot: SIMD4(c.yaw, 0, 0.35, 0.15), look: SIMD4(1, 1, 0, 1 + 0.13 * c.s + lift)))
            }
        }
        return out
    }
}


/// Tyre tracks on the road: the two lines a car parts in the water lying on it (they close again in a few seconds), and the
/// darker rubber of a wheel that locked, spun or slid (that stays most of a minute). A ring of short strips; one draw.
final class DriveMarks {
    static let capacity = 1536                                    // strips, two triangles each
    let buffer: MTLBuffer?; private(set) var next = 0; private(set) var laid = 0; private(set) var clock: Float = 0, until: Float = 0          // (until: when the last of them will be gone)
    private struct End { var l = SIMD3<Float>(0, 0, 0); var r = SIMD3<Float>(0, 0, 0); var a: Float = 0; var born: Float = 0; var life: Float = 1; var at = SIMD2<Float>(0, 0); var on = false }
    private var ends = [End](repeating: End(), count: 4)
    init(device: MTLDevice) {
        buffer = device.makeBuffer(length: DriveMarks.capacity * 12 * MemoryLayout<SIMD4<Float>>.stride, options: .storageModeShared)
        if let b = buffer { memset(b.contents(), 0, b.length) }
    }
    /// The car was moved by hand (a restart): the tracks do not follow it across the map.
    func lift() { for i in 0..<4 { ends[i].on = false } }
    /// One frame. `contact`: where each wheel meets the road (metres; front left, front right, rear left, rear right); `left`: the
    /// car's left; `strength` 0 to 1 and `life` (s) for each wheel; `ground`: the road's height under a point, if known.
    func step(dt: Float, contact: [SIMD3<Float>], left: SIMD2<Float>, strength: [Float], life: [Float], ground: (Float, Float, Float) -> Float?) {
        clock += dt; guard let b = buffer, contact.count == 4 else { return }
        let v = b.contents().bindMemory(to: SIMD4<Float>.self, capacity: DriveMarks.capacity * 12); let k = inchesPerMetre, half: Float = 0.15
        for i in 0..<4 {
            let a = strength[i], p = contact[i]; let here = SIMD2<Float>(p.x, p.y)
            if a < 0.02 { ends[i].on = false; continue }
            let moved = simd_length(here - ends[i].at)
            if ends[i].on, moved < 0.5 { continue }
            let z = (ground(p.x, p.y, p.z + 1.5) ?? p.z) + 0.02
            let l = SIMD3<Float>(p.x + left.x * half, p.y + left.y * half, z) * k, r = SIMD3<Float>(p.x - left.x * half, p.y - left.y * half, z) * k
            if ends[i].on, moved < 3 {
                let e = ends[i]; let o = next * 12
                let pts: [(SIMD3<Float>, Float, Float, Float, Float)] = [(e.l, e.a, e.born, 1, e.life), (e.r, e.a, e.born, -1, e.life), (l, a, clock, 1, life[i]),
                                                                           (e.r, e.a, e.born, -1, e.life), (r, a, clock, -1, life[i]), (l, a, clock, 1, life[i])]
                for (n, q) in pts.enumerated() { v[o + n * 2] = SIMD4(q.0, q.1); v[o + n * 2 + 1] = SIMD4(q.2, q.3, q.4, 0) }
                next = (next + 1) % DriveMarks.capacity; laid = min(DriveMarks.capacity, laid + 1); until = max(until, clock + max(e.life, life[i]))
            }
            ends[i] = End(l: l, r: r, a: a, born: clock, life: life[i], at: here, on: true)
        }
    }
}

/// The parts of the sound by name, to find one on the phone:
///   -sound-only NAME[,NAME...]      only these are heard; -sound-without NAME[,NAME...]: all but these
///   -sound-log                      each single sound (a crack, a gear going in, a blow, a squeal's beginning ...) in the log with its moment and its cause; the last forty and the
///                                   number of each stand in drive-status.json, "sound", with or without it
///   -engine-old                     the engine as until the evening of 25 December (DriveBaked.colour)
///   -old-hum                        the tyres' rush, the wind, the gears' whine, the rail's rush, the echo and the brakes as until noon of 25 December
///   -old-noise                      as on the morning of 25 December: cracks by chance whenever the gas is off, birds, insects, wind in the palms, breaking waves, poles, a loud echo
enum SoundParts {
    static let names: [String] = ["engine", "cracks", "whine", "clack", "road", "squeal", "wind", "water", "rail", "bump", "brakes", "echo", "shore", "leaves", "insects", "birds", "gulls", "rush", "poles", "stones", "cars", "beeps"]
    private static let groups: [String: [String]] = ["afterfire": ["cracks"], "gears": ["whine", "clack"], "tyres": ["road", "squeal", "stones"], "tires": ["road", "squeal", "stones"], "sea": ["shore"], "forest": ["leaves", "insects", "birds"],
                                                     "coast": ["shore", "leaves", "insects", "birds", "gulls", "rush", "poles", "stones", "cars"], "car": ["engine", "cracks", "whine", "clack", "road", "squeal", "wind", "water", "rail", "bump", "brakes", "echo"]]
    static let old: Bool = LaunchArgs.all.contains("-old-noise")
    /// -old-hum: tyres, wind, the gears' whine, the rail's rush, the echo and the brakes as they were until noon of 25 December (-old-noise has them too).
    static let oldHum: Bool = old || LaunchArgs.all.contains("-old-hum")
    private static func bits(_ flag: String) -> Int {
        let all: [String] = LaunchArgs.all; guard let k = all.lastIndex(of: flag), k + 1 < all.count else { return 0 }
        var out: Int = 0
        for q in all[k + 1].split(separator: ",") { let one: String = String(q); let list: [String] = groups[one] ?? [one]
            for n in list { if let i = names.firstIndex(of: n) { out |= 1 << i } else { NSLog("CELLS SOUND there is no part called %@", n) } } }
        return out
    }
    /// One bit for each part to be heard; 0: all of them (DriveVoice.part reads it).
    static let mask: Float = {
        let only: Int = bits("-sound-only"), without: Int = bits("-sound-without"); if only == 0 && without == 0 { return 0 }
        let every: Int = (1 << names.count) - 1; let from: Int = only == 0 ? every : only; let left: Int = from & ~without
        return Float(left == 0 ? 1 << names.count : left)                        // (nothing left: a bit no part has)
    }()
    static func heard(_ name: String) -> Bool { guard let i = names.firstIndex(of: name) else { return true }; return DriveVoice.part(mask, i) > 0.5 }
}

/// Every sound that begins at one moment, with its cause (main thread only).
final class SoundLog {
    static let shared = SoundLog(); private static let spoken: Bool = LaunchArgs.all.contains("-sound-log")
    private var counts: [String: Int] = [:], last: [String] = []; private let from: Double = CACurrentMediaTime()
    func note(_ what: String, _ level: Float, _ why: String) {
        let at: Double = CACurrentMediaTime() - from; counts[what, default: 0] += 1; let line: String = String(format: "%.2f s %@ %.2f: %@", at, what, Double(level), why)
        last.append(line); if last.count > 40 { last.removeFirst() }
        if SoundLog.spoken { NSLog("CELLS SOUND-LOG %@", line) }
    }
    var status: [String: Any] { return ["counts": counts, "last": last, "old": SoundParts.old, "mask": Double(SoundParts.mask)] }
}

/// When the exhaust cracks (since 25 December, noon; before: by chance, up to five times a second, all the while the gas was off above 4,600 revs, and at every change down;
/// -old-noise). A steady speed is held here by letting go of a button again and again, so that was one crack after another, louder than the engine. Now: one or two, soft, just after
/// the gas is let go when the engine had pulled hard at high revs for a second and more, and then none for eight seconds; and a dull one under the noise of a change up at full gas.
/// step() gives how hard it cracks in this frame (0: not).
final class DriveAfterfire {
    private var pulled: Float = 0, calm: Float = 0, wait: Float = 0, left: Int = 0, before: Float = 0; private var seed: UInt32 = 77
    /// The car was put somewhere, or the game comes back from a menu.
    func rest() { pulled = 0; left = 0; wait = 0; before = 0 }
    private func dice() -> Float { seed = seed &* 1_664_525 &+ 1_013_904_223; let k: UInt32 = seed >> 8; return Float(k) / 16_777_216.0 }
    func step(_ gas: Float, _ rpm: Float, _ speed: Float, _ gear: Int, _ was: Int, _ waiting: Int, _ dt: Float) -> Float {
        calm = max(0, calm - dt); if waiting != 0 || abs(speed) < 8 { rest(); return 0 }
        let letGo: Bool = gas < 0.05 && before >= 0.05; before = gas
        if gas > 0.7 && rpm > 5400 { pulled = min(1.6, pulled + dt) } else if gas >= 0.05 { pulled = max(0, pulled - dt * 0.5) }
        if gear > was && gas > 0.6 && rpm > 5800 { left = 0; return 0.18 }
        if letGo { let ripe: Bool = pulled > 1 && rpm > 6000 && calm <= 0; if ripe { left = dice() < 0.5 ? 1 : 2; wait = 0.10 + 0.14 * dice(); calm = 8 }; pulled = 0 }
        if gas >= 0.05 || rpm < 5000 { left = 0 }
        if left > 0 { wait -= dt; if wait <= 0 { left -= 1; wait = 0.16 + 0.25 * dice(); return 0.06 + 0.10 * dice() } }
        return 0
    }
}

/// The car's voice of 24 December, afternoon (-old-sound; also when sound.bin is not there), made as it plays, no recordings. Since 25 December the engine, the tyres and the
/// wind come from DriveBaked below, laid in here (`given`); the rail, blows, brakes, the gears' whine, water and the echo are still made here.
/// The engine: six cylinders fire one after another, each a push of gas (up in a third of a millisecond, down in one or two, none quite like the
/// last); three go into the left pipe and three into the right, of unequal length, whose ends throw a part of each push back; the pipes and
/// the silencer ring at their own notes, more and harsher the more gas is given; under it the breath of the intake; over it the whine of the
/// straight-cut gears, which goes with the wheels and not with the engine. The throttle shut at high revs: the pushes stumble, and unburnt fuel
/// cracks in the pipes. Then the tyres (the road's rush, the squeal of a sliding one), the wind, the steel of the rail, blows and bumps.
/// One block at a time on the sound thread: no memory asked for, no locks.
/// want[20]: 0 everything, else the parts to be heard, one bit each (SoundParts: -sound-only, -sound-without). want[21]: 1 since 25 December, noon: no cracks by chance, no hiss of
/// water on a road that is dry in the pictures, a softer and steadier echo (0: -old-noise). want[22]: 1 since 25 December, afternoon (0: -old-hum): beside the engine only a low, even murmur
/// of tyres and air, made here sample by sample, so that nothing in it whistles, hisses, swells or goes round. (The rush before it lay near 1,000 Hz and was 3 to 5 dB louder than the
/// engine at a steady 150 to 200 km/h; the gears' whine was two whistles that climbed with the speed.)
final class DriveVoice {
    /// Is this part to be heard? 1 or 0.
    static func part(_ only: Float, _ bit: Int) -> Float { let o: Int = Int(only); if o == 0 { return 1 }; let q: Int = (o >> bit) & 1; return Float(q) }
    static let room: Int = 12800                     // floats of memory: 0 to 15 what is wanted, eased; then the voices' own; from 512 the pipes, from 4096 the echo
    static func bits(_ x: inout UInt32) -> UInt32 { x ^= x << 13; x ^= x >> 17; x ^= x << 5; return x }
    static func noise(_ x: inout UInt32) -> Float { return Float(Int32(bitPattern: bits(&x))) * (1.0 / 2_147_483_648.0) }
    static func pole(_ hz: Float, _ sr: Float) -> Float { return 1 - exp(-6.2831853 * hz / sr) }
    /// The setting of `ring` for a note (below a sixth of the sampling rate).
    static func note(_ hz: Float, _ sr: Float) -> Float { return 2 * sin(3.14159265 * min(hz, sr * 0.15) / sr) }
    /// Something that rings at one note: s[0], s[1] its state, f its setting, q how soon it dies away (0.02 long, 1 at once).
    static func ring(_ s: UnsafeMutablePointer<Float>, _ x: Float, _ f: Float, _ q: Float) -> Float {
        s[0] += f * s[1]; let high: Float = x - s[0] - q * s[1]; s[1] += f * high; return s[1]
    }
    /// want: 0 revs a minute, 1 load 0-1, 2 speed m/s, 3 slide 0-1, 4 wet 0-1, 5 volume 0-1, 7 scrape along a rail 0-1, 8 on which side (+1 left), 9 turns a second of
    /// the drive shaft, 10 anti-lock at work 0-1, 11 the sea 0-1 (when nothing else sounds it); asked for once and taken: 6 a crack in the exhaust, 12 a blow, 13 a bump, 15 a gear going in;
    /// 14 how hard the brakes rub 0-1, 16 how much the place throws back 0-1 (trees and the slope on the right, the rail), 17 inside the car 0-1, 18 and 19 metres to the rail on the right and the left (0: none)
    /// given: DriveBaked's three numbers a sample (the engine; the rest left; right), when `have`.
    static func block(_ want: UnsafeMutablePointer<Float>, _ st: UnsafeMutablePointer<Float>, _ seed: UnsafeMutablePointer<UInt32>, _ sr: Float, _ l: UnsafeMutablePointer<Float>, _ r: UnsafeMutablePointer<Float>, _ n: Int,
                      _ given: UnsafePointer<Float>, _ have: Bool) {
        let one: Float = 1 / sr, tau: Float = 6.2831853; var x: UInt32 = seed.pointee
        let o: Float = want[20]; let pWhine: Float = part(o, 2), pClack: Float = part(o, 3), pRoad: Float = part(o, 4), pSqueal: Float = part(o, 5), pWind: Float = part(o, 6), pWater: Float = part(o, 7), pRail: Float = part(o, 8), pBump: Float = part(o, 9), pBrakes: Float = part(o, 10), pEcho: Float = part(o, 11)
        let now21: Bool = want[21] > 0.5, murmur: Bool = want[22] > 0.5
        let pOwn: Float = max(max(part(o, 0), part(o, 1)), pWhine)                          // (the engine itself, not only its echo)
        if st[0] < 100 { st[0] = 900 }                                               // the first block
        let ease: Float = 1 - exp(-one / 0.022), easeLoad: Float = 1 - exp(-one / 0.014), easeSlow: Float = 1 - exp(-one / 0.09)
        let rpm0: Float = st[0], load0: Float = st[1], speed0: Float = st[2], slide0: Float = st[3], quiet: Float = 1 - load0
        // the pushes' shape and the pipes' notes for this block (off: the engine held back by its own weight, the throttle shut)
        let shut: Float = max(0, min(1, (0.12 - load0) * 10)), spinning: Float = max(0, min(1, (rpm0 - 2600) / 2200)); let off: Float = shut * spinning
        let rough: Float = 0.05 + 0.10 * quiet + 0.30 * off
        let k1: Float = 1 / 0.00034, k2: Float = 1 / (0.0021 - 0.0000001 * min(rpm0, 8000)); let d1: Float = exp(-k1 * one), d2: Float = exp(-k2 * one)
        let f0: Float = note(84 + rpm0 * 0.004, sr), f1: Float = note(176 + rpm0 * 0.006, sr), f2: Float = note(455 + rpm0 * 0.012, sr), f3: Float = note(1140 + rpm0 * 0.02, sr), f4: Float = note(2350 + rpm0 * 0.03, sr), f5: Float = note(330 + rpm0 * 0.034, sr)
        let kEnd: Float = pole(1500 + 1600 * load0, sr), kOut: Float = pole(620 + 5200 * load0 + rpm0 * 0.22 + 900 * off, sr), kDC: Float = pole(24, sr)
        let long1: Int = Int(0.0098 * sr), long2: Int = Int(0.0083 * sr); let pipe1 = st + 512, pipe2 = st + 1536
        // the road, the wind
        let kBed: Float = pole(230, sr), kBedLow: Float = pole(60, sr), kAir: Float = pole(120, sr); let pace: Float = min(1.4, speed0 / 60); let bedLoud: Float = murmur ? 0.95 * pace * pRoad : 0, airLoud: Float = murmur ? 1.2 * pace * pace * pWind : 0
        let kLow: Float = pole(95, sr), kRoad: Float = pole(430 + speed0 * 11, sr), kHiss: Float = pole(2600, sr), kWind: Float = pole(170 + speed0 * 6.5, sr), kWind2: Float = pole(75, sr), kSlow: Float = pole(1.3, sr), kFlutter: Float = pole(17, sr)
        let roll: Float = min(1.3, speed0 / 55), blow: Float = min(1.35, speed0 / 70); let made: Float = have || murmur ? 0 : 1; let roadLoud: Float = 0.30 * roll * roll.squareRoot() * made * pRoad, windLoud: Float = 0.62 * blow * blow * made * pWind, splash: Float = min(1, speed0 / 38)
        // the squeal's two notes wander with the load on the tyre; the rail's steel rings at notes that do not belong together
        let rubberMade: Float = max(0, min(1, (slide0 - 0.26) / 0.5)) * min(1, speed0 / 7); let rubber: Float = have ? 0 : rubberMade * pSqueal; let g1: Float = note(430, sr), g2: Float = note(1170, sr), g3: Float = note(2290, sr), g4: Float = note(3650, sr), kGrit: Float = pole(46, sr)
        // what was asked for once
        if want[6] > 0 { st[60] = max(st[60], want[6]); want[6] = 0; st[61] = 0 }
        if want[12] > 0 { st[62] = max(st[62], want[12]); want[12] = 0; st[63] = 0 }
        if want[13] > 0 { st[64] = max(st[64], want[13]); want[13] = 0; st[65] = 0 }
        if want[15] > 0 { st[84] = want[15]; want[15] = 0; st[85] = 0 }
        // the echo: from the trees and the slope 7 and 16 m to the right (there and back 42 and 94 ms), duller, and a little of it round again; the sea's side throws nothing back
        let space: Int = 8192, far1: Int = min(space - 1, Int(0.0415 * sr)), far2: Int = min(space - 1, Int(0.0937 * sr)), again: Int = min(space - 1, Int(0.1310 * sr)); let kFar: Float = pole(1500, sr), kNear: Float = pole(2600, sr); let echoes = st + 4096; let thrown: Float = want[16]
        // every tree and bank throws back its own share: the car runs past them, so the echo comes and goes (one share every 6 m of road, always the same place the same); and each rail
        // gives the sound back by itself, sooner and louder the nearer it is
        var share: Float = 1, back1: Float = 0, back2: Float = 0, loud1: Float = 0, loud2: Float = 0
        if have {
            let gone: Float = speed0 * Float(n) * one / 6; var along: Float = st[100] + gone; if along >= 4096 { along -= 4096 }; st[100] = along
            let at: Int = Int(along); let part: Float = along - Float(at); let ha: Int = (at * 7919 + 13) % 101; let hb: Int = (at * 7919 + 7932) % 101; let a: Float = Float(ha) * 0.01, b: Float = Float(hb) * 0.01; let soft: Float = part * part * (3 - 2 * part); let here: Float = a + (b - a) * soft; share = now21 ? 0.8 + 0.4 * here : 0.35 + 1.3 * here
            let d1: Float = want[18], d2: Float = want[19]
            if d1 > 0 { let far: Float = 25 + 4 * d1 * d1; let way: Float = far.squareRoot() - 5; back1 = way * sr / 343; let near: Float = 0.5 / (1 + d1 * 0.45); loud1 = near * thrown }
            if d2 > 0 { let far: Float = 25 + 4 * d2 * d2; let way: Float = far.squareRoot() - 5; back2 = way * sr / 343; let near: Float = 0.5 / (1 + d2 * 0.45); loud2 = near * thrown }
            if st[106] < 0.5 { st[106] = 1; st[101] = share; st[102] = back1; st[103] = back2 }
        }
        let whineLoud: Float = murmur ? 0 : 1, rubLoud: Float = murmur ? 0.35 : 1
        let kRail: Float = pole(520, sr), kStill: Float = pole(9, sr)
        let rubHz: Float = note(620 + speed0 * 7, sr), rubHigh: Float = note(1850 + speed0 * 9, sr), clack1: Float = note(1240, sr), clack2: Float = note(310, sr)
        for i in 0..<n {
            st[0] += (want[0] - st[0]) * ease; st[1] += (want[1] - st[1]) * easeLoad; st[2] += (want[2] - st[2]) * ease; st[3] += (want[3] - st[3]) * ease; st[4] += (want[4] - st[4]) * easeSlow
            st[5] += (want[5] - st[5]) * easeSlow; st[7] += (want[7] - st[7]) * ease; st[8] += (want[8] - st[8]) * ease; st[9] += (want[9] - st[9]) * ease; st[10] += (want[10] - st[10]) * ease; st[11] += (want[11] - st[11]) * easeSlow
            let rpm: Float = st[0], load: Float = st[1], speed: Float = st[2]
            let n1: Float = noise(&x), n2: Float = noise(&x)
            var exhaust: Float = 0, intake: Float = 0
            if !have {
            // the cylinders: at each firing a push begins, at its own moment between two samples
            let rate: Float = rpm * 0.05; var f: Float = st[16] + rate * one
            st[18] *= d1; st[19] *= d2; st[20] *= d1; st[21] *= d2
            if f >= 1 {
                f -= 1; let since: Float = f / rate; var c: Float = st[17] + 1; if c > 5.5 { c = 0 }; st[17] = c
                let own: Float = 1 + 0.07 * sin(c * 2.4 + 1), luck: Float = Float(bits(&x) >> 8) * (1.0 / 16_777_216.0)
                let a: Float = max(0.1, own + (luck - 0.5) * 2 * rough); let e1: Float = exp(-k1 * since), e2: Float = exp(-k2 * since)
                if c == 0 || c == 2 || c == 4 { st[18] += a * e1; st[19] += a * e2 } else { st[20] += a * e1 * 0.84; st[21] += a * e2 * 0.84 }
            }
            st[16] = f
            // fuel cracking in the pipes: asked for by the game with its flame, and by itself while the engine is held back at high revs
            if off > 0.2 && !now21 { let chance: Float = off * 9 * one; if abs(n2) > 1 - chance { st[60] = max(st[60], 0.12 + 0.3 * abs(n1)); st[61] = 0 } }
            var crack: Float = 0
            if st[60] > 0.004 { st[61] += one; let up: Float = 1 - exp(-st[61] * 1300); crack = st[60] * up; st[60] *= 1 - one * (st[61] < 0.012 ? 14 : 55); st[22] += (n1 - st[22]) * kHiss; crack *= st[22] * 1.7 + sin(tau * 118 * st[61]) * 0.5 }
            // each three into its own pipe; the pipe's open end throws a part of it back, turned over and duller
            var w: Int = Int(st[23]) + 1; if w >= 1024 { w = 0 }; st[23] = Float(w)
            let b1: Float = pipe1[(w + 1024 - long1) % 1024], b2: Float = pipe2[(w + 1024 - long2) % 1024]
            st[24] += (b1 - st[24]) * kEnd; st[25] += (b2 - st[25]) * kEnd
            let p1: Float = st[19] - st[18] + crack * 1.5 - 0.46 * st[24], p2: Float = st[21] - st[20] + crack * 1.1 - 0.46 * st[25]; pipe1[w] = p1; pipe2[w] = p2
            let snap: Float = st[18] + st[20] - 0.25
            var e: Float = p1 + p2; st[26] += (e - st[26]) * kDC; e -= st[26]
            var body: Float = e * 0.42; body += ring(st + 78, e, f0, 0.5) * 0.45; body += ring(st + 30, e, f1, 0.55) * 0.62; body += ring(st + 32, e, f2, 0.42) * (0.34 + 0.28 * load)
            body += ring(st + 34, e + snap * 0.5 * load, f3, 0.36) * (0.10 + 0.42 * load); body += ring(st + 36, e + snap * load, f4, 0.40) * 0.34 * load * load
            let push: Float = 0.7 + 1.9 * load; body = tanh(body * push) / (0.6 + 0.62 * push)
            st[27] += (body - st[27]) * kOut; st[28] += (st[27] - st[28]) * kOut
            let revs: Float = 0.5 + 0.5 * min(1, rpm / 7000); exhaust = (st[27] * 0.4 + st[28] * 0.6) * (0.46 + 0.46 * load + 0.14 * off) * revs
            let breath: Float = ring(st + 38, e * 0.30 + n1 * 0.55 * (0.3 + max(0, e)), f5, 0.30); intake = breath * load * (0.05 + 0.13 * min(1, rpm / 7000))
            }
            // the gears' whine
            var t1: Float = st[40] + st[9] * 24 * one; if t1 >= 1 { t1 -= 1 }; st[40] = t1; var t2: Float = st[41] + st[9] * 37 * one; if t2 >= 1 { t2 -= 1 }; st[41] = t2
            let gear: Float = min(1, st[9] / 60); let twoNotes: Float = sin(tau * t1) + 0.45 * sin(tau * t2), hard: Float = 0.0022 + 0.0075 * load + 0.0035 * off, shiver: Float = 1 + st[53] * 3; let whineAll: Float = twoNotes * gear * hard * shiver; let whine: Float = whineAll * pWhine * whineLoud
            // the road under the tyres, and the water on it
            st[42] += (n1 - st[42]) * kRoad; st[43] += (st[42] - st[43]) * kLow; st[44] += (n2 - st[44]) * kRoad; st[45] += (st[44] - st[45]) * kLow
            st[46] += (n1 - st[46]) * kHiss; st[47] += (n2 - st[47]) * kHiss
            let wetHere: Float = now21 ? max(0, st[4] - 0.3) : st[4]; let water: Float = wetHere * splash * splash * 0.045 * pWater; let rushL: Float = st[42] - st[43], rushR: Float = st[44] - st[45]
            var outL: Float = rushL * roadLoud + (n1 - st[46]) * water, outR: Float = rushR * roadLoud + (n2 - st[47]) * water
            if murmur {
                // (each through two soft filters: nothing above a few hundred Hz is left; the speed's own easing is `st[2]`, so the loudness follows it without steps)
                st[110] += (n1 - st[110]) * kBed; st[111] += (st[110] - st[111]) * kBed; st[112] += (st[111] - st[112]) * kBedLow
                st[113] += (n2 - st[113]) * kBed; st[114] += (st[113] - st[114]) * kBed; st[115] += (st[114] - st[115]) * kBedLow
                st[116] += (bedLoud - st[116]) * easeSlow; st[117] += (airLoud - st[117]) * easeSlow
                st[118] += (st[110] - st[118]) * kAir; st[119] += (st[113] - st[119]) * kAir
                let bedL: Float = st[111] - st[112], bedR: Float = st[114] - st[115]
                let airL: Float = st[118] * 0.8 + st[119] * 0.3, airR: Float = st[119] * 0.8 + st[118] * 0.3; let tyresL: Float = bedL * st[116], tyresR: Float = bedR * st[116]
                outL += tyresL + airL * st[117]; outR += tyresR + airR * st[117]
            }
            // the wind, which comes and goes a little
            st[48] += (n2 - st[48]) * kWind; st[49] += (st[48] - st[49]) * kWind2; st[50] += (n1 - st[50]) * kWind; st[51] += (st[50] - st[51]) * kWind2; st[52] += (n1 - st[52]) * kSlow
            let gust: Float = max(0.5, 1 + st[52] * 14) * windLoud; outL += (st[48] - st[49]) * gust; outR += (st[50] - st[51]) * gust
            // a tyre that slides: it sticks and lets go many hundred times a second, never quite evenly
            st[53] += (n2 - st[53]) * kFlutter
            if rubber > 0.001 || st[56] > 0.001 {
                st[56] += (rubber - st[56]) * ease * 0.6; let sg: Float = st[56], bend: Float = 1 + st[53] * 1.6
                var s1: Float = st[54] + (690 + 210 * sg) * bend * one; if s1 >= 1 { s1 -= 1 }; st[54] = s1; var s2: Float = st[55] + (905 + 260 * sg) * (2 - bend) * one; if s2 >= 1 { s2 -= 1 }; st[55] = s2
                var cry: Float = tanh(1.7 * sin(tau * s1) + 0.5) - 0.3; cry += 0.7 * (tanh(1.6 * sin(tau * s2) + 0.4) - 0.26)
                let dry: Float = 1 - 0.75 * st[4], shiver: Float = 0.72 + 5 * abs(st[53]); let beat: Float = 1 - 0.55 * st[10] * (0.5 + 0.5 * sin(tau * st[57])); st[57] += 13 * one; if st[57] >= 1 { st[57] -= 1 }
                let cryNow: Float = cry * sg * sg * 0.12 * dry * shiver * beat, scrub: Float = sg * beat * (0.30 + 0.2 * sg); outL += cryNow + rushL * scrub; outR += cryNow * 0.92 + rushR * scrub
            }
            // steel on steel
            if st[7] > 0.002 || st[62] > 0.002 {
                st[58] += (abs(n2) - st[58]) * kGrit; let grit: Float = max(0, st[58] - 0.42) * 7; let fast: Float = min(1, speed / 25)
                var knock: Float = 0; if st[62] > 0.002 { st[63] += one; let up: Float = 1 - exp(-st[63] * 1500); knock = st[62] * up * exp(-st[63] * 22); if st[63] > 0.4 { st[62] = 0 } }
                let hard: Float = st[7] * (0.25 + grit) * (0.35 + 0.65 * fast); let rub: Float = n1 * (hard + knock * 1.4)
                var steel: Float = ring(st + 70, rub, g1, 0.10) * 0.5; steel += ring(st + 72, rub, g2, 0.07) * 0.6; steel += ring(st + 74, rub, g3, 0.06) * 0.5; steel += ring(st + 76, rub, g4, 0.07) * 0.32
                let kt: Float = st[63], falls: Float = 74 * kt - 36 * kt * kt; let deep: Float = knock * sin(tau * falls) * 0.9; let o: Float = tanh(steel * 0.55) * 0.42 * pRail
                outL += o * (0.65 + 0.35 * st[8]) + deep * 0.5 * pRail; outR += o * (0.65 - 0.35 * st[8]) + deep * 0.5 * pRail
            }
            // the springs run to their end, or a kerb
            if st[64] > 0.002 { st[65] += one; let t: Float = st[65]; let up: Float = 1 - exp(-t * 500); let turns: Float = 58 * t - 40 * t * t; let thud: Float = sin(tau * turns) + rushL * 0.8; let o: Float = st[64] * up * exp(-t * 19) * thud * 0.5 * pBump; outL += o; outR += o; if t > 0.35 { st[64] = 0 } }
            // the sea, when nothing else sounds it
            if st[11] > 0.001 { var sp: Float = st[66] + 0.105 * one; if sp >= 1 { sp -= 1 }; st[66] = sp; st[67] += (n2 - st[67]) * kHiss; let swell: Float = 0.5 + 0.5 * sin(tau * sp); let under: Float = 1 - 0.7 * min(1, speed / 40); let surf: Float = st[67] * swell * swell * under * st[11] * 0.04; outL += surf; outR += surf * 0.5 }
            // the pads on their discs: a dry rush that goes round with the wheels, only while the pedal is down
            st[86] += (want[14] - st[86]) * easeLoad
            if st[86] > 0.004 {
                var t: Float = st[87] + speed * 0.46 * one; if t >= 1 { t -= 1 }; st[87] = t; let round: Float = 0.8 + 0.2 * sin(tau * t); let grip: Float = st[86] * min(1, speed / 9) * round
                var rub: Float = ring(st + 88, n2 * 0.30, rubHz, 0.55); rub += ring(st + 90, n1 * 0.16, rubHigh, 0.30) * 0.6; let fast: Float = 0.10 + 0.10 * min(1, speed / 60); let rubAll: Float = rub * grip * fast; let o: Float = rubAll * pBrakes * rubLoud; outL += o; outR += o * 0.94
            }
            // a gear going in: the dogs' short clack, dull in the box and bright on its case
            if st[84] > 0.002 {
                st[85] += one; let t: Float = st[85]; let hit: Float = t < 0.0025 ? 1 : 0; let bright: Float = ring(st + 92, n1 * hit, clack1, 0.16) * 0.10, knock: Float = 0.5 + 0.5 * n2; let dull: Float = ring(st + 94, knock * hit, clack2, 0.22) * 0.34; let o: Float = (bright + dull) * st[84] * pClack; outL += o; outR += o; if t > 0.12 { st[84] = 0; st[92] = 0; st[93] = 0; st[94] = 0; st[95] = 0 }
            }
            // the two pipes stand half a metre apart
            let wideNow: Float = (st[19] - st[21]) * 0.018 * (0.4 + load); let engineNow: Float = have ? given[3 * i] : exhaust + intake; let middle: Float = engineNow + whine; if have { outL += given[3 * i + 1]; outR += given[3 * i + 2] }
            if thrown > 0.001 {
                var w: Int = Int(st[96]) + 1; if w >= space { w = 0 }; st[96] = Float(w)
                let e1: Float = echoes[(w + space - far1) % space], e2: Float = echoes[(w + space - far2) % space], e3: Float = echoes[(w + space - again) % space]
                st[97] += (e1 - st[97]) * kNear; st[98] += (e2 - st[98]) * kFar; st[99] += (e3 - st[99]) * kFar; echoes[w] = middle - 0.34 * st[99]
                let thrownNow: Float = (have ? thrown * st[101] : thrown) * pEcho; outR += (st[97] * 0.20 + st[98] * 0.17) * thrownNow; outL += (st[97] * 0.05 + st[98] * 0.10) * thrownNow
                if have {
                    st[101] += (share - st[101]) * easeSlow; st[102] += (back1 - st[102]) * easeSlow; st[103] += (back2 - st[103]) * easeSlow
                    let i1: Int = Int(st[102]), i2: Int = Int(st[103]); let u1: Float = st[102] - Float(i1), u2: Float = st[103] - Float(i2)
                    let p1: Int = (w + space - i1) % space, p2: Int = (w + space - i2) % space; let q1: Int = (p1 + space - 1) % space, q2: Int = (p2 + space - 1) % space; let a1: Float = echoes[p1], b1: Float = echoes[q1], a2: Float = echoes[p2], b2: Float = echoes[q2]
                    let r1: Float = a1 + (b1 - a1) * u1, r2: Float = a2 + (b2 - a2) * u2; st[104] += (r1 - st[104]) * kRail; st[105] += (r2 - st[105]) * kRail          // (a rail is a hand high: it gives back only the bright part)
                    let o1: Float = (r1 - st[104]) * loud1 * pEcho, o2: Float = (r2 - st[105]) * loud2 * pEcho; outR += o1 + o2 * 0.4; outL += o2 + o1 * 0.4
                }
            }
            outL += (middle + wideNow) * pOwn; outR += (middle - wideNow) * pOwn
            let vol: Float = st[5] * 0.76; var lOut: Float = tanh(outL * 1.25), rOut: Float = tanh(outR * 1.25)
            if have { st[107] += (lOut - st[107]) * kStill; st[108] += (rOut - st[108]) * kStill; lOut -= st[107]; rOut -= st[108] }          // (hard pushes are not even above and below: rounded off, they would press the speaker out)
            l[i] = lOut * vol; r[i] = rOut * vol
        }
        for k in 16..<120 { if !st[k].isFinite { st[k] = 0 } }
        if !st[24].isFinite || !(pipe1[Int(st[23])]).isFinite { for k in 512..<2560 { st[k] = 0 } }
        if !(echoes[Int(st[96])]).isFinite { for k in 4096..<room { st[k] = 0 } }
        seed.pointee = x
    }
}

/// The car's sound since 25 December (-old-sound: DriveVoice alone): an engine, tyres and wind worked out beforehand in the cloud, gas pulse by gas pulse (SaltlineBake/sound: engine.c,
/// tyre.c, bake.py; arithmetic only, no recording), kept in playback-car/sound.bin and laid over each other here.
/// The engine is kept at 28 revs and three loads as loops of whole cycles that all start at the same place of the crank. What plays is the crank itself: it turns at the car's revs, and the two
/// loops nearest in revs, times the two nearest in load, are read at its angle, so that they lie in step and one becomes the other without a beat. Twice a second or so the reading
/// jumps to another cycle, or one would hear a loop go round. The cracks of the exhaust are ten different ones.
/// No memory asked for, no locks; reading four loops costs less than making the sound did (tools/drive_sound.py prints it).
final class DriveBaked {
    static let head: Int = 1024, room: Int = 256, few: Int = 32           // floats before the samples; floats of memory; samples worked out at a time
    static func soft(_ x: Float) -> Float { let k: Float = max(0, min(1, x)); return k * k * (3 - 2 * k) }
    /// Two sounds laid over each other are neither quite in step nor quite strangers: half way between the two rules for keeping the loudness.
    static func even(_ f: Float) -> Float { let g: Float = 1 - f; let both: Float = f * f + g * g + f * g; return 1 / both.squareRoot() }
    /// One loop, `few` samples of it from `place` on, added to `to`, its loudness going from g0 to g1.
    static func lay(_ pcm: UnsafePointer<Int16>, _ start: Int, _ whole: Double, _ place: Double, _ step: Float, _ g0: Float, _ g1: Float, _ to: UnsafeMutablePointer<Float>, _ n: Int) {
        var i0: Int = start + Int(place); var u: Float = Float(place - Double(Int(place))); var left: Float = Float(whole - Double(Int(place))); let dg: Float = (g1 - g0) / Float(n); var g: Float = g0
        for k in 0..<n {
            if u >= left { u -= left; i0 = start; left = Float(whole) }
            let j: Int = Int(u); let t: Float = u - Float(j); let q = pcm + (i0 + j)
            let a: Float = Float(q[0]), b: Float = Float(q[1]), c: Float = Float(q[2]), d: Float = Float(q[3])
            let e2: Float = c - a; var e3: Float = 2 * a - 5 * b; e3 += 4 * c - d; let e4: Float = 3 * (b - c) + d - a; let in3: Float = e3 + t * e4; let in2: Float = e2 + t * in3; let v: Float = b + 0.5 * t * in2
            to[k] += v * g; g += dg; u += step
        }
    }
    /// A loop of two channels (the road, the wind, a sliding tyre), at its own pace.
    static func roll(_ pcm: UnsafePointer<Int16>, _ start: Int, _ whole: Int, _ at: UnsafeMutablePointer<Float>, _ step: Float, _ g0: Float, _ g1: Float, _ l: UnsafeMutablePointer<Float>, _ r: UnsafeMutablePointer<Float>, _ n: Int) {
        let dg: Float = (g1 - g0) / Float(n); var g: Float = g0, p: Float = at[0]; let end: Float = Float(whole)
        for k in 0..<n {
            if p >= end { p -= end }; let j: Int = Int(p); let t: Float = p - Float(j); let q = pcm + (start + 2 * j); let a: Float = Float(q[0]), b: Float = Float(q[1]), c: Float = Float(q[2]), d: Float = Float(q[3])
            l[k] += (a + (c - a) * t) * g; r[k] += (b + (d - b) * t) * g; g += dg; p += step
        }
        at[0] = p
    }
    /// What the kept loops lack beside a real engine (want[23]; -engine-old: without). Measured (tools/drive_engine.py): with the foot off at 6,000 to 8,500 revs it was 3 to 5 dB louder than with a
    /// third of the gas, so a touch of gas made it quieter; and below 4,500 revs next to nothing lay above 1,000 Hz, at full gas too. Now it is softest with the foot off, louder with every
    /// bit of gas; the part above 900 Hz comes up at low revs and with little gas; and under load the intake's growl stands out, a broad band that climbs with the revs.
    /// own[232]: the low part; 233 to 235: the three gains as they stand; 236, 237: the growl.
    static func colour(_ own: UnsafeMutablePointer<Float>, _ mono: UnsafeMutablePointer<Float>, _ rpm: Float, _ load: Float, _ sr: Float, _ kCut: Float, _ m: Int) {
        let high: Float = soft((rpm - 3800) / 2400), running: Float = soft((rpm - 1300) / 1200); let little: Float = load < 0.35 ? load / 0.35 : (1 - load) / 0.65, none: Float = max(0, 1 - load / 0.35), much: Float = max(0, (load - 0.35) / 0.65)
        let part: Float = 1.5 * little * (1 - own[5]); let all: Float = (part - 5.0 * none) * high                          // decibels (in the seat a little gas was loud enough)
        let atFull: Float = 6.5 - 5.5 * high, atThird: Float = 8.0 - 3.5 * high, atNone: Float = 2.0 - 2.0 * high
        let up: Float = (atFull * much + atThird * little + atNone * none) * running
        let gLow: Float = pow(10, all / 20), gHigh: Float = pow(10, (all + up) / 20), gGrowl: Float = 0.38 * load * running * (1 - 0.45 * high) * gLow
        if own[233] <= 0 { own[233] = gLow; own[234] = gHigh; own[235] = gGrowl }
        let one: Float = 1 / Float(m); let dLow: Float = (gLow - own[233]) * one, dHigh: Float = (gHigh - own[234]) * one, dGrowl: Float = (gGrowl - own[235]) * one
        let note: Float = DriveVoice.note(330 + 0.045 * rpm, sr)
        for k in 0..<m {
            let x: Float = mono[k]; own[232] += (x - own[232]) * kCut; let low: Float = own[232]; let growl: Float = DriveVoice.ring(own + 236, x, note, 0.55)
            own[233] += dLow; own[234] += dHigh; own[235] += dGrowl
            mono[k] = low * own[233] + (x - low) * own[234] + growl * own[235]
        }
        for k in 232..<238 { if !own[k].isFinite { own[k] = 0 } }
    }
    /// want: as DriveVoice.block (6, the crack, is taken here). own: this voice's memory: 0 revs, 1 load, 2 speed, 3 slide, 4 wet, 5 inside, 6 the crank (part of a cycle), 7 cycles gone by, 8 and 9 the cycle
    /// read from and the one before the jump, 10 how far the jump has come, 11 seconds to the next, 12 wander of the revs, 13 the anti-lock's beat, 14 to 25 three cracks, 26 filters, 32 the road loops' places,
    /// 40 their loudness, 48 the engine loops' loudness (84), 136 scratch.
    static func block(_ want: UnsafeMutablePointer<Float>, _ own: UnsafeMutablePointer<Float>, _ seed: UnsafeMutablePointer<UInt32>, _ tab: UnsafePointer<Float>, _ pcm: UnsafePointer<Int16>, _ sr: Float, _ out: UnsafeMutablePointer<Float>, _ n: Int) {
        let o: Float = want[20]; let pEngine: Float = max(DriveVoice.part(o, 0), DriveVoice.part(o, 11)), pCrack: Float = DriveVoice.part(o, 1), pWide: Float = max(DriveVoice.part(o, 0), DriveVoice.part(o, 1)), pRoad: Float = DriveVoice.part(o, 4), pSqueal: Float = DriveVoice.part(o, 5), pWind: Float = DriveVoice.part(o, 6)
        var x: UInt32 = seed.pointee; let revs: Int = Int(tab[1]), first: Float = tab[4], apart: Float = tab[5], mid: Float = tab[7]
        let loudOut: Float = tab[11] / 32767 * 0.92, loudIn: Float = tab[12] / 32767 * 0.86, loudPop: Float = tab[13] / 32767 * 2.8, loudRoad: Float = tab[14] / 32767
        let mono = own + 136, left = own + 168, right = own + 200; let kDull: Float = 1 - exp(-6.2831853 * 700 / sr), kSide: Float = 1 - exp(-6.2831853 * 900 / sr)
        let fuller: Bool = want[23] > 0.5; let kCut: Float = 1 - exp(-6.2831853 * 900 / sr)
        if own[0] < 100 { own[0] = max(600, want[0]); own[11] = 0.4; own[10] = 1; own[5] = want[17] }
        if want[6] > 0 {                                                                    // a crack: one of ten, into an empty place or that of the oldest
            for c in 0..<3 { if own[14 + 3 * c] < 0.5 { own[15 + 3 * c] = 1_000_000 } }
            var k: Int = 0; if own[17 + 1] > own[14 + 1] { k = 1 }; if own[20 + 1] > max(own[14 + 1], own[17 + 1]) { k = 2 }; let v = own + (14 + 3 * k)
            let dice: Int = Int(DriveVoice.bits(&x) >> 8), kinds: Int = Int(tab[9]); v[0] = Float(dice % kinds) + 1; v[1] = 0; let softer: Float = fuller ? 0.62 : 1; v[2] = (0.15 + 0.95 * min(1, want[6])) * softer; want[6] = 0          // (the engine with the foot off is softer now, and the crack stays under it)
        }
        var done: Int = 0
        while done < n {
            let m: Int = min(few, n - done); let dt: Float = Float(m) / sr; let ease: Float = 1 - exp(-dt / 0.022), easeLoad: Float = 1 - exp(-dt / 0.014), easeSlow: Float = 1 - exp(-dt / 0.08)
            own[0] += (want[0] - own[0]) * ease; own[1] += (want[1] - own[1]) * easeLoad; own[2] += (want[2] - own[2]) * ease; own[3] += (want[3] - own[3]) * ease; own[4] += (want[4] - own[4]) * easeSlow; own[5] += (want[17] - own[5]) * easeSlow
            // the crank: its revs are never quite even, least of all idling
            let push: Float = DriveVoice.noise(&x) * dt.squareRoot() * 0.13; own[12] += push - own[12] * dt * 7; let slow: Float = (1500 - own[0]) / 600; let idle: Float = max(0, min(1, slow)); let shake: Float = own[12] * (0.10 + 0.32 * idle); let rpm: Float = own[0] * (1 + shake), load: Float = max(0, min(1, own[1]))
            let turn: Float = rpm / 120 / sr                                                 // cycles a sample
            // which loops, how loud
            let over: Float = max(300, rpm) / first; let steps: Float = log(over) / apart; let on: Float = max(0, min(Float(revs) - 1.0001, steps)); let i: Int = Int(on); let f: Float = soft((on - Float(i) - 0.2) / 0.6)
            let low: Bool = load < mid; let t0: Float = low ? load / mid : (load - mid) / (1 - mid); let t: Float = low && fuller && rpm > 1600 ? 0.3 * soft((rpm - 1600) / 900) * (1 - t0) + t0 : t0; let j: Int = low ? 0 : 1; let ef: Float = even(f), et: Float = even(t)
            let w0: Float = (1 - f) * ef, w1: Float = f * ef, v0: Float = (1 - t) * et, v1: Float = t * et
            // the reading jumps to another cycle now and then
            own[11] -= dt; if own[11] <= 0 && own[10] >= 1 { own[9] = own[8]; let dice: Int = Int(DriveVoice.bits(&x) >> 8); own[8] = Float(dice % 4096); own[10] = 0; own[11] = 0.3 + 0.5 * abs(DriveVoice.noise(&x)) }
            let s0: Float = own[10]; let s1: Float = min(1, s0 + dt * rpm / 120); own[10] = s1; let es0: Float = even(s0), es1: Float = even(s1)
            let inNow: Float = own[5], outNow: Float = 1 - inNow
            for k in 0..<m { mono[k] = 0; left[k] = 0; right[k] = 0 }
            for k in 0..<(revs * 3) {
                let was: Float = own[48 + k]; let a: Int = k / 3 - i, b: Int = k % 3 - j; var now: Float = 0
                let near: Bool = a == 0 || a == 1, held: Bool = b == 0 || b == 1; if near && held { let wa: Float = a == 0 ? w0 : w1, vb: Float = b == 0 ? v0 : v1; now = wa * vb }
                if was < 0.0005 && now < 0.0005 { own[48 + k] = 0; continue }
                own[48 + k] = now; let e = tab + (32 + 8 * k); let cycles: Int = Int(e[1]); if pEngine < 0.5 { continue }
                for h in 0..<2 {
                    if h == 1 && s0 >= 1 { continue }
                    let part0: Float = h == 0 ? s0 : 1 - s0, part1: Float = h == 0 ? s1 : 1 - s1; let c0: Float = part0 * es0, c1: Float = part1 * es1; let g0: Float = was * c0, g1: Float = now * c1; if g0 < 0.0005 && g1 < 0.0005 { continue }
                    let read: Int = Int(own[7]) + Int(own[8 + h]); let which: Int = read % cycles; let part: Double = Double(own[6]) + Double(e[2]); var at: Double = part + Double(which); if at >= Double(cycles) { at -= Double(cycles) }
                    if outNow > 0.002 { let whole: Double = Double(e[3]); let per: Double = whole / Double(cycles); let loud: Float = loudOut * outNow; let step: Float = turn * Float(per); let start: Int = Int(e[4]); let place: Double = at * per; lay(pcm, start, whole, place, step, g0 * loud, g1 * loud, mono, m) }
                    if inNow > 0.002 { let whole: Double = Double(e[5]); let per: Double = whole / Double(cycles); let loud: Float = loudIn * inNow; let step: Float = turn * Float(per); let start: Int = Int(e[6]); let place: Double = at * per; lay(pcm, start, whole, place, step, g0 * loud, g1 * loud, mono, m) }
                }
            }
            var crank: Float = own[6] + turn * Float(m); if crank >= 1 { crank -= 1; own[7] += 1; if own[7] > 1_000_000 { own[7] = 0 } }; own[6] = crank
            if fuller { colour(own, mono, rpm, load, sr, kCut, m) }
            // the exhaust's cracks
            for c in 0..<3 {
                let v = own + (14 + 3 * c); if v[0] < 0.5 { continue }
                let kind: Int = Int(v[0]) - 1; let e = tab + (720 + 2 * kind); let start: Int = Int(e[0]); let size: Float = e[1]; let step: Float = 48000 / sr; var p: Float = v[1]; let g: Float = v[2] * loudPop * pCrack
                for k in 0..<m { if p >= size - 2 { v[0] = 0; break }; let q: Int = Int(p); let u: Float = p - Float(q); let y0: Float = Float(pcm[start + q]), y1: Float = Float(pcm[start + q + 1]); let y: Float = (y0 + (y1 - y0) * u) * g; own[26] += (y - own[26]) * kDull; let dull: Float = own[26] * inNow * 0.7; mono[k] += y * outNow + dull; p += step }
                v[1] = v[0] < 0.5 ? 0 : p
            }
            // a little width: the two ends of the exhaust do not reach both ears alike (what one side has more, the other has less)
            for k in 0..<m { own[27] += (mono[k] - own[27]) * kSide; let side: Float = (own[27] - own[28]) * 0.16; own[28] = own[27]; own[29] += (side * 6 - own[29]) * 0.5; left[k] += own[29] * pWide; right[k] -= own[29] * pWide }
            // the road under the tyres, the wind; a tyre that slides: first single chirps, then the howl, then rubber tearing over the stones
            let speed: Float = own[2], pace: Float = 0.5 * 48000 / sr; let run: Float = min(1.5, speed / 55), blow: Float = min(1.5, speed / 70)
            let loops: Float = want[22] > 0.5 ? 0 : 1          // (since the afternoon of 25 December DriveVoice makes the murmur of road and air)
            let road: Float = 0.075 * run * run.squareRoot() * pRoad * loops, wind: Float = 0.105 * blow * blow * blow.squareRoot() * pWind * loops
            let slip: Float = (own[3] - 0.26) / 0.5; let rubber: Float = max(0, min(1, slip)) * min(1, speed / 7), dry: Float = 1 - 0.75 * own[4]
            own[13] += 13 * dt; if own[13] >= 1 { own[13] -= 1 }; let saw: Float = abs(own[13] * 2 - 1) * 1.6 - 0.3; let beat: Float = 1 - 0.6 * want[10] * soft(saw)
            let first1: Float = max(0, 1 - abs(rubber - 0.3) / 0.35); let some: Float = soft(rubber / 0.15); let chirp: Float = first1 * some * 0.050 * dry; let less: Float = 1 - 0.35 * soft((rubber - 0.8) / 0.2); let howl: Float = soft((rubber - 0.35) / 0.4) * 0.085 * dry * less; let wetToo: Float = 0.6 + 0.4 * dry; let tear: Float = soft((rubber - 0.45) / 0.55) * 0.085 * wetToo
            let muff: Float = (1 - 0.45 * inNow) * pSqueal
            for c in 0..<7 {
                var g: Float = 0, step: Float = pace
                if c == 0 { g = road * outNow * (1 + rubber * 0.7); step = pace * (0.72 + 0.34 * min(2, speed / 45)) } else if c == 1 { g = road * 1.7 * inNow; step = pace * (0.9 + 0.12 * min(2, speed / 45)) }
                else if c == 2 { g = wind * outNow; step = pace * (0.8 + 0.3 * blow) } else if c == 3 { g = wind * 0.9 * inNow; step = pace * (0.85 + 0.2 * blow) }
                else if c == 4 { g = chirp * beat * muff; step = pace * (0.94 + 0.16 * rubber) } else if c == 5 { g = howl * beat * muff; step = pace * (0.93 + 0.15 * rubber) } else { g = tear * beat * muff; step = pace * (0.9 + 0.12 * run) }
                let was: Float = own[40 + c]; let quick: Float = min(1, ease * 1.6); let now: Float = was + (g - was) * quick; own[40 + c] = now; if now < 0.00005 && was < 0.00005 { continue }
                let e = tab + (760 + 2 * c); roll(pcm, Int(e[0]), Int(e[1]), own + (32 + c), step, was * loudRoad, now * loudRoad, left, right, m)
            }
            for k in 0..<m { let o = out + 3 * (done + k); o[0] = mono[k]; o[1] = left[k]; o[2] = right[k] }
            done += m
        }
        for k in 0..<48 { if !own[k].isFinite { own[k] = 0 } }
        seed.pointee = x
    }
}

/// The car's sound, made as it plays (no recordings): the flat-six by the orders of its crank, harsher and louder with the
/// throttle, popping on the overrun; the tyres on the wet road, the wind, the squeal of a tyre that slides, the sea beside the
/// road. One small callback on the sound thread; nothing here touches the GPU.
final class DriveSound {
    private let engine = AVAudioEngine()
    /// The voice of 24 December, afternoon (DriveVoice); -older-sound: the one below (that was -old-sound until 25 December).
    let fresh: Bool = DriveCar.feel("-older-sound")
    /// Since 25 December: playback-car/sound.bin (DriveBaked), read whole into memory on another thread; until it is there, when it is not there or not whole, and with -old-sound, DriveVoice makes everything as before.
    private let bank = UnsafeMutablePointer<UnsafePointer<Float>?>.allocate(capacity: 1), own = UnsafeMutablePointer<Float>.allocate(capacity: DriveBaked.room)
    private static let chunk = 1024; private let given = UnsafeMutablePointer<Float>.allocate(capacity: 3 * DriveSound.chunk)
    /// What the sound costs: seconds of work and seconds of sound (written by the sound thread, only read elsewhere).
    private let spent = UnsafeMutablePointer<Double>.allocate(capacity: 2); private var told: Double = 0
    private var bankFree: UnsafeMutableRawPointer?
    /// What the game sets once a frame: 0 revs a minute, 1 load 0-1, 2 speed m/s, 3 slide 0-1, 4 wet 0-1, 5 volume 0-1
    private let want = UnsafeMutablePointer<Float>.allocate(capacity: 24)
    /// The callback's own state (smoothed values, phases, filters)
    private let st = UnsafeMutablePointer<Float>.allocate(capacity: DriveVoice.room)
    private let seed = UnsafeMutablePointer<UInt32>.allocate(capacity: 1)
    private var watchers: [NSObjectProtocol] = []
    init?(folder: URL) {
        bank.initialize(to: nil); own.initialize(repeating: 0, count: DriveBaked.room); given.initialize(repeating: 0, count: 3 * DriveSound.chunk); spent.initialize(repeating: 0, count: 2)
        want.initialize(repeating: 0, count: 24); st.initialize(repeating: 0, count: DriveVoice.room); seed.initialize(to: 0x2545_F491); want[0] = 900; st[0] = 900
        want[20] = SoundParts.mask; want[21] = SoundParts.old ? 0 : 1; want[22] = SoundParts.oldHum ? 0 : 1; want[23] = SoundParts.old || LaunchArgs.all.contains("-engine-old") ? 0 : 1; if SoundParts.mask != 0 { NSLog("CELLS SOUND only some parts are heard (%.0f)", Double(SoundParts.mask)) }
        try? AVAudioSession.sharedInstance().setCategory(.ambient); try? AVAudioSession.sharedInstance().setActive(true)
        let hw = engine.outputNode.outputFormat(forBus: 0).sampleRate; let rate: Double = hw >= 8000 ? hw : 48000
        guard let format = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: rate, channels: 2, interleaved: false) else { return nil }
        let want = self.want, st = self.st, seed = self.seed, sr = Float(rate), fresh = self.fresh, bank = self.bank, own = self.own, given = self.given, spent = self.spent, chunk = DriveSound.chunk
        let node = AVAudioSourceNode(format: format) { _, _, frames, list in
            let b = UnsafeMutableAudioBufferListPointer(list)
            guard b.count >= 2, let l = b[0].mData?.assumingMemoryBound(to: Float.self), let r = b[1].mData?.assumingMemoryBound(to: Float.self) else { return noErr }
            if fresh {
                let from: Double = CACurrentMediaTime(); var done: Int = 0
                while done < Int(frames) {
                    let n: Int = min(chunk, Int(frames) - done)
                    if let tab = bank.pointee {
                        let pcm = UnsafeRawPointer(tab + DriveBaked.head).assumingMemoryBound(to: Int16.self)
                        if own[0] < 100 { st[5] = 0 }                      // (the change from the voice made on the spot: from silence, in a tenth of a second)
                        DriveBaked.block(want, own, seed, tab, pcm, sr, given, n); DriveVoice.block(want, st, seed, sr, l + done, r + done, n, given, true)
                    } else { DriveVoice.block(want, st, seed, sr, l + done, r + done, n, given, false) }
                    done += n
                }
                spent[0] += CACurrentMediaTime() - from; spent[1] += Double(frames) / Double(sr); return noErr
            }
            let ease: Float = 1 - exp(-1 / (0.035 * sr)), tau: Float = 2 * .pi
            // this block's filter settings, from where the smoothed values stand
            let load0 = st[1], rpm0 = st[0], speed0 = st[2]
            func pole(_ hz: Float) -> Float { return 1 - exp(-tau * hz / sr) }           // a one-pole low-pass at hz
            let engineHz: Float = 650 + 4300 * load0 + rpm0 * 0.24, windHz: Float = 240 + speed0 * 4
            let kEngine: Float = pole(engineHz), kTyreHi: Float = pole(950), kTyreLo: Float = pole(110), kWind: Float = pole(windHz)
            let kHiss: Float = pole(2600), kSurf: Float = pole(1100), kEx: Float = pole(2400)
            var x = seed.pointee
            if want[6] > 0 { st[20] = max(st[20], 1 + 1.6 * want[6]); want[6] = 0 }          // (a crack in the exhaust, asked for by the game: with its flame)
            for i in 0..<Int(frames) {
                st[0] += (want[0] - st[0]) * ease; st[1] += (want[1] - st[1]) * ease; st[2] += (want[2] - st[2]) * ease
                st[3] += (want[3] - st[3]) * ease; st[4] += (want[4] - st[4]) * ease; st[5] += (want[5] - st[5]) * ease * 0.2
                let rpm = st[0], load = st[1], speed = st[2], slide = st[3], wet = st[4]
                x ^= x << 13; x ^= x >> 17; x ^= x << 5; let n1 = Float(Int32(bitPattern: x)) * (1.0 / 2_147_483_648.0)
                x ^= x << 13; x ^= x >> 17; x ^= x << 5; let n2 = Float(Int32(bitPattern: x)) * (1.0 / 2_147_483_648.0)
                // the engine: one turn of the crank is one cycle; a flat-six fires three times a turn
                var ph = st[6] + rpm / 60 / sr; if ph >= 2 { ph -= 2 }; st[6] = ph
                let a = tau * ph; let bite: Float = 0.3 + 0.7 * load
                let fire: Float = sin(3 * a)
                var e: Float = 0.50 * fire
                e += 0.10 * sin(0.5 * a); e += 0.20 * sin(a); e += 0.12 * sin(1.5 * a + 0.6); e += 0.16 * sin(2 * a + 1.1)
                var high: Float = 0.14 * sin(4.5 * a + 0.4)
                high += 0.30 * sin(6 * a + 0.9); high += 0.14 * sin(9 * a + 2.0); high += 0.08 * sin(12 * a + 0.3)
                e += high * bite
                let pulse: Float = max(0, fire); let p2: Float = pulse * pulse; let p4: Float = p2 * p2
                st[19] += (n1 - st[19]) * kEx
                let thump: Float = 0.22 + 0.5 * load, breath: Float = 0.10 + 0.5 * load
                e += (p4 - 0.27) * thump; e += st[19] * p4 * breath
                let push: Float = 1.1 + 2.3 * load; e = tanh(e * push) / tanh(push)
                // the overrun: off the throttle at high revs, unburnt fuel pops in the exhaust (up to a dozen a second)
                if load < 0.06, rpm > 4300 { let chance: Float = (rpm - 4300) / 3900 * 12 / sr; if abs(n2) > 1 - chance { st[20] = 1 } }
                st[20] *= 0.9990; e += n1 * st[20] * 0.3
                st[7] += (e - st[7]) * kEngine
                let revs: Float = 0.5 + 0.5 * min(1, rpm / 7000); let eng: Float = st[7] * (0.15 + 0.5 * load) * revs
                // tyres: a band of rushing noise that grows with speed; on a wet road, the hiss of the water as well
                let roll: Float = min(1, speed / 55); let tyreGain: Float = roll * sqrt(roll) * 0.2
                let splash: Float = min(1, speed / 38); let hissGain: Float = wet * splash * splash * 0.085
                st[8] += (n1 - st[8]) * kTyreHi; st[9] += (st[8] - st[9]) * kTyreLo; st[10] += (n2 - st[10]) * kTyreHi; st[11] += (st[10] - st[11]) * kTyreLo
                st[21] += (n1 - st[21]) * kHiss; st[22] += (n2 - st[22]) * kHiss
                var outL: Float = (st[8] - st[9]) * tyreGain + (n1 - st[21]) * hissGain, outR: Float = (st[10] - st[11]) * tyreGain + (n2 - st[22]) * hissGain
                // wind round the car
                let blow: Float = min(1.3, speed / 75); let windGain: Float = blow * blow * 0.22
                st[12] += (n2 - st[12]) * kWind; st[13] += (n1 - st[13]) * kWind; outL += st[12] * windGain; outR += st[13] * windGain
                // a sliding tyre: two close notes that wander, a scrubbing rush under them (duller on a wet road)
                if slide > 0.3 {
                    let sg: Float = (slide - 0.3) / 0.7 * min(1, speed / 10)
                    st[16] += (n1 - st[16]) * 0.002
                    var s1 = st[14] + (820 + 240 * slide + 900 * st[16]) / sr; if s1 >= 1 { s1 -= 1 }; st[14] = s1
                    var s2 = st[15] + (1130 + 310 * slide - 700 * st[16]) / sr; if s2 >= 1 { s2 -= 1 }; st[15] = s2
                    var note: Float = sin(tau * s1); note += 0.3 * sin(2 * tau * s1); note += 0.7 * sin(tau * s2)
                    let dry: Float = 1 - 0.7 * wet; let scrub: Float = (st[8] - st[9]) * sg * 0.5
                    let squeal: Float = note * sg * 0.075 * dry + scrub
                    outL += squeal; outR += squeal
                }
                // the sea beside the road: slow surf, more on the left, lost under the car's own noise at speed
                var sp = st[18] + 0.105 / sr; if sp >= 1 { sp -= 1 }; st[18] = sp
                st[17] += (n2 - st[17]) * kSurf; let swell: Float = 0.5 + 0.5 * sin(tau * sp)
                let masked: Float = 1 - 0.7 * min(1, speed / 40); let surf: Float = st[17] * swell * swell * 0.05 * masked
                outL += eng + surf; outR += eng + surf * 0.5
                let vol: Float = st[5] * 0.85
                l[i] = tanh(outL * 1.15) * vol; r[i] = tanh(outR * 1.15) * vol
            }
            seed.pointee = x
            return noErr
        }
        engine.attach(node); engine.connect(node, to: engine.mainMixerNode, format: format)
        if SL.menu, !SoundParts.old { engine.mainMixerNode.outputVolume = 0 }          // (the start screen brings it up: until 25 December the engine was heard for a moment while the app loaded)
        do { try engine.start() } catch { return nil }
        if fresh, DriveCar.feel("-old-sound") { fetch(folder) } else { NSLog("CELLS SOUND the older voice (asked for)") }
        // a call, a plugged headset, or the app coming back: the sound starts again, from nothing
        let c = NotificationCenter.default
        watchers.append(c.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main) { [weak self] _ in self?.st[5] = 0; try? self?.engine.start() })
        watchers.append(c.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) { [weak self] _ in
            guard let self = self, !self.engine.isRunning else { return }; try? AVAudioSession.sharedInstance().setActive(true); self.st[5] = 0; try? self.engine.start() })
    }
    deinit { for w in watchers { NotificationCenter.default.removeObserver(w) }; engine.stop(); want.deallocate(); st.deallocate(); seed.deallocate(); bank.deallocate(); own.deallocate(); given.deallocate(); spent.deallocate(); bankFree?.deallocate() }
    private func fetch(_ folder: URL) {
        let home = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            let from: Double = CACurrentMediaTime(), head: Int = DriveBaked.head * 4
            var at: URL = folder.appendingPathComponent("playback-car/sound.bin"); if !FileManager.default.fileExists(atPath: at.path) { at = home.appendingPathComponent("playback-car/sound.bin") }
            guard let d: Data = try? Data(contentsOf: at), d.count > head + 4096 else { NSLog("CELLS SOUND no sound.bin: the car's sound is made on the spot"); return }
            let size: Int = d.count, raw: UnsafeMutableRawPointer = UnsafeMutableRawPointer.allocate(byteCount: size + 64, alignment: 16); raw.initializeMemory(as: UInt8.self, repeating: 0, count: size + 64)
            d.copyBytes(to: raw.assumingMemoryBound(to: UInt8.self), count: size); let tab: UnsafeMutablePointer<Float> = raw.assumingMemoryBound(to: Float.self)
            let mark: Bool = tab[0] == 2512.25, revsFit: Bool = tab[1] >= 2 && tab[1] <= 28 && tab[2] == 3, restFit: Bool = tab[9] >= 1 && tab[10] == 7; let should: Int = mark ? Int(tab[3]) * 2 + head : 0
            guard mark, revsFit, restFit, should == size else { NSLog("CELLS SOUND sound.bin is of another make or not whole: the car's sound is made on the spot"); raw.deallocate(); return }
            DispatchQueue.main.async {
                guard let self = self else { raw.deallocate(); return }
                self.bankFree = raw; self.bank.pointee = UnsafePointer(tab); let ms: Double = (CACurrentMediaTime() - from) * 1000, mb: Double = Double(size) / 1e6; NSLog("CELLS SOUND baked engine: %.1f MB in %.0f ms", mb, ms)
            }
        }
    }
    /// What only the new voice takes: scraping along a rail and on which side (+1 left), the drive shaft's turns a second, the anti-lock, the sea.
    func more(scrape: Float, side: Float, shaft: Float, antiLock: Bool, sea: Float) {
        want[7] = max(0, min(1, scrape)); want[8] = side; want[9] = max(0, min(200, shaft)); want[10] = antiLock ? 1 : 0; want[11] = sea
    }
    /// A blow (0 to 1): the car against steel. A bump: a kerb, the springs at their end.
    func blow(_ strength: Float) { want[12] = max(0, min(1, strength)) }
    func bump(_ strength: Float) { want[13] = max(0, min(1, strength)) }
    /// The pads on the discs (0 to 1), the echo of the place (0 to 1), a gear going in (once). -no-echo, -no-clack, -no-brake-sound: without one of them.
    private let echo: Bool = DriveCar.feel("-no-echo"), clacks: Bool = DriveCar.feel("-no-clack"), rubs: Bool = DriveCar.feel("-no-brake-sound")
    func car(brakes: Float, place: Float, gear: Float) { want[14] = rubs ? max(0, min(1, brakes)) : 0; want[16] = echo ? max(0, min(1, place)) : 0; if gear > 0 && clacks { want[15] = min(1, gear) } }
    /// Where one hears it from (0 behind the car, 1 in its seat) and how far the rails are on the right and the left (m; 0: none).
    func place(inside: Float, right: Float, left: Float) { want[17] = max(0, min(1, inside)); want[18] = right > 0 ? max(1, min(12, right)) : 0; want[19] = left > 0 ? max(1, min(12, left)) : 0 }
    func pop(_ strength: Float) { want[6] = max(0, min(1, strength)) }
    func set(rpm: Float, load: Float, speed: Float, slide: Float, wet: Float, volume: Float) {
        want[0] = max(600, min(9000, rpm.isFinite ? rpm : 900)); want[1] = max(0, min(1, load)); want[2] = max(0, min(120, speed.isFinite ? speed : 0))
        want[3] = max(0, min(1, slide)); want[4] = max(0, min(1, wet)); want[5] = max(0, min(1, volume))
        if spent[1] > told + 30 { told = spent[1]; let share: Double = spent[0] / spent[1] * 100; let kind: String = bank.pointee == nil ? "made on the spot" : "baked"; NSLog("CELLS SOUND %@ costs %.2f%% of one core", kind, share) }
    }
}


/// Other cars on the road: the same GT in other colours, each holding the oncoming lane at its own steady speed with its
/// lamps lit. They come into being far ahead, beyond what the camera draws, and are taken away once well behind the player.
final class DriveTraffic {
    struct Car { var s: Float = 0; var speed: Float = 24; var paint = SIMD3<Float>(0.5, 0.5, 0.5); var pos = SIMD3<Float>(0, 0, 0); var yaw: Float = 0; var spin: Float = 0; var on = false; var held: Float = 0; var wait: Float = 0 }
    private(set) var cars: [Car] = []; private var seed: UInt32 = 77_123
    private func rnd() -> Float { seed = seed &* 1_664_525 &+ 1_013_904_223; return Float(seed >> 8) / Float(1 << 24) }
    /// The oncoming lane's middle lies 3.6 m to the left of the route (the route is the middle of the player's lane).
    static let lane: Float = 3.6
    init(route: DriveRoute, cars n: Int) {
        let paints: [SIMD3<Float>] = [SIMD3(0.55, 0.56, 0.58), SIMD3(0.36, 0.012, 0.014), SIMD3(0.035, 0.05, 0.085), SIMD3(0.62, 0.6, 0.55)]
        for k in 0..<max(0, n) { var c = Car(); c.paint = paints[k % paints.count]; c.speed = 21 + 5 * rnd(); c.wait = Float(k) * 4.5 + 1; cars.append(c) }
    }
    /// A car that was run into stands a moment, then drives on.
    func struck(_ k: Int) { if k < cars.count { cars[k].held = 2.5 } }
    func step(dt: Float, route: DriveRoute, player: SIMD2<Float>, playerIndex: Int, ground: (Float, Float, Float) -> Float?) {
        let n = route.points.count; guard n > 400 else { return }
        for k in cars.indices {
            var c = cars[k]
            if !c.on {
                c.wait -= dt
                // far ahead of the player, past what is drawn; never closer than 340 m (near the road's end no more set out)
                let from = playerIndex + 430 + Int(rnd() * 180)
                if c.wait <= 0, from < n - 12 { c.s = Float(from); c.on = true; c.held = 0; c.speed = 21 + 5 * rnd(); c.pos = SIMD3<Float>(0, 0, 0) } else if c.wait <= 0 { c.wait = 2 }
                cars[k] = c; if !c.on { continue }
            }
            if c.held > 0 { c.held -= dt } else { c.s -= c.speed * dt; c.spin += min(c.speed / 0.36, 24) * dt }
            if c.s < 3 || c.s < Float(playerIndex) - 130 { c.on = false; c.wait = 3 + 6 * rnd(); cars[k] = c; continue }
            let i = max(0, min(n - 2, Int(c.s))); let f = c.s - Float(i); let a = route.points[i], b = route.points[i + 1]
            let y = route.yaws[i]; let left = SIMD2<Float>(-sin(y), cos(y))
            let x = a.x + (b.x - a.x) * f + left.x * DriveTraffic.lane, yy = a.y + (b.y - a.y) * f + left.y * DriveTraffic.lane
            let flat = a.z + (b.z - a.z) * f - 1.2
            let z = ground(x, yy, flat + 1.5) ?? flat
            c.pos = SIMD3(x, yy, c.pos.z == 0 ? z : c.pos.z + (z - c.pos.z) * min(1, dt * 12)); c.yaw = y + .pi
            cars[k] = c
        }
    }
    /// Where a car stands, for the renderer (car space to inches).
    static func model(_ c: Car) -> simd_float4x4 {
        let cz = cos(c.yaw), sz = sin(c.yaw), k = inchesPerMetre
        return simd_float4x4(columns: (SIMD4<Float>(cz * k, sz * k, 0, 0), SIMD4<Float>(-sz * k, cz * k, 0, 0), SIMD4<Float>(0, 0, k, 0), SIMD4<Float>(c.pos * k, 1)))
    }
}

/// The black box: what the thumbs did and what the car made of it, 60 times a second, the last three minutes and more, in Documents/drive-log.csv, so
/// that a drive somebody complains about can be looked at afterwards. The drive before it is kept as drive-log-prev.csv. Written every ten seconds and
/// when the game is left, away from the drawing thread, about 15 KB a second. Lines are written only while somebody (or the self-drive) drives. -no-log.
/// buttons: left 1, right 2, gas 4, brake 8, a finger on the empty screen 16; helps: anti-lock 1, traction 2, stability 4; state: waiting 1, held at the line 2,
/// the cloud's pictures on the screen 4, self-driving 8. tools/drive_log.py reads it.
final class DriveLog {
    static let shared: DriveLog? = LaunchArgs.all.contains("-no-log") ? nil : DriveLog()
    static let names = "t,dtmax_ms,steps,frames,join,buttons,screen_steer,arrow,ask,lane_help,wheel_deg,kmh,v,yawrate_dps,slip_f_deg,slip_r_deg,side_m,heading_deg,along_m,gas,brake,gear,rpm,ax,ay,rail,hit,scrape,gravel,helps,slide,wheelspin,nod_deg,lean_deg,heave_mm,z,road_pitch_deg,cam_yaw_deg,cam_pitch_deg,cam_x,cam_y,cam_z,fov,look_yaw_deg,look_pitch_deg,cam_mode,state,bend_per_km,climb_pct,shown_deg,gpu_ms,heat,sharp,round,moved"
    private let queue = DispatchQueue(label: "saltline.drive-log", qos: .utility)
    private var rows: [Float] = []; private var ends: [Int32] = []; private let began = CACurrentMediaTime(); private var last: Double = 0, longest: Double = 0
    private var due: Float = 0, stood: Float = 9, sinceSent: Float = 0, steps: Float = 0, frames: Float = 0, joinSeen = false, started = false; private var bytes = 0
    private let file: URL, before: URL; private var watchers: [NSObjectProtocol] = []
    private init() {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]; file = docs.appendingPathComponent("drive-log.csv"); before = docs.appendingPathComponent("drive-log-prev.csv")
        rows.reserveCapacity(40_000); ends.reserveCapacity(800)
        for name in [UIApplication.willResignActiveNotification, UIApplication.didEnterBackgroundNotification, UIApplication.willTerminateNotification] {
            watchers.append(NotificationCenter.default.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in self?.send(true) })
        }
    }
    /// Once a frame: is a line due? (A minute of standing about is not written down, only the first five seconds of it.)
    func wants(_ dt: Float, moving: Bool, joined: Bool) -> Bool {
        let now: Double = CACurrentMediaTime(); if last > 0 { longest = max(longest, now - last) }; last = now
        stood = moving ? 0 : stood + dt; due += dt; steps += dt * 120; frames += 1; sinceSent += dt; if joined { joinSeen = true }
        if sinceSent > 10 { send(false) }
        if stood > 5 { due = 0; steps = 0; frames = 0; longest = 0; return false }
        if due < 0.0155 && !joined { return false }
        due = 0; put(Float(now - began)); put(Float(longest * 1000)); put(steps); put(frames); put(joinSeen ? 1 : 0); longest = 0; steps = 0; frames = 0; joinSeen = false
        return true
    }
    func put(_ x: Float) { rows.append(x) }
    func endLine() { ends.append(Int32(rows.count)) }
    /// What has come together goes to the file. `now`: the game is being left; wait for it (a few milliseconds).
    func send(_ now: Bool) {
        sinceSent = 0; let r = rows, e = ends; rows.removeAll(keepingCapacity: true); ends.removeAll(keepingCapacity: true)
        if !e.isEmpty { queue.async { [weak self] in self?.write(r, e) } }
        if now { queue.sync { } }
    }
    private func write(_ r: [Float], _ e: [Int32]) {
        let fm = FileManager.default; var out: [UInt8] = []; out.reserveCapacity(r.count * 7)
        if !started {                                                      // the first line of this run: the last run's file makes room
            started = true; try? fm.removeItem(at: before); try? fm.moveItem(at: file, to: before); out.append(contentsOf: Array((DriveLog.names + "\n").utf8)); fm.createFile(atPath: file.path, contents: nil)
        }
        var i: Int = 0
        for end in e {
            let stop: Int = Int(end); var first = true
            while i < stop { if !first { out.append(44) }; first = false; DriveLog.number(r[i], &out); i += 1 }
            out.append(10)
        }
        guard let h = try? FileHandle(forWritingTo: file) else { return }
        _ = try? h.seekToEnd(); try? h.write(contentsOf: Data(out)); try? h.close(); bytes += out.count
        if bytes > 6_500_000 { shorten() }                                 // over six minutes: the last three stay
    }
    private func shorten() {
        guard let all = try? Data(contentsOf: file) else { return }
        let from: Int = all.count / 2; guard let cut = all[from...].firstIndex(of: 10) else { return }
        var kept = Data((DriveLog.names + "\n").utf8); kept.append(all[(cut + 1)...]); try? kept.write(to: file, options: .atomic); bytes = kept.count
    }
    /// A number with four places, without the slow road through String(format:).
    private static func number(_ x: Float, _ out: inout [UInt8]) {
        if !x.isFinite { out.append(contentsOf: [110, 97, 110]); return }
        var v: Int = Int((Double(max(-1e9, min(1e9, x))) * 10_000).rounded()); if v < 0 { out.append(45); v = -v }
        var part: Int = v % 10_000; let whole: Int = v / 10_000; out.append(contentsOf: Array(String(whole).utf8)); if part == 0 { return }
        out.append(46); var place: Int = 1000
        while part > 0 && place > 0 { out.append(UInt8(48 + part / place)); part %= place; place /= 10 }
    }
}
