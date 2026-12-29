// SALTLINE playback (-playback): the cloud's own path-traced pictures, shown on the phone (23 December 2026; layers since 18:30).
// The box (120 frames a second on a fifth of the GPU, cool) has no room for the scenery drawn as geometry: measured 18 to 24 ms a
// frame on the iPhone for the daylight kilometre. Here the phone draws no scenery at all. The cloud path-traces the view from
// points along the driving line every few metres (Experiments/SaltlineBake/bake.py PLAYBACK), each with the depth of what every
// pixel shows; layers.py cuts each view into flat pieces standing at their depth (a road is a few big ones, leaves many small
// ones). A piece never bridges a near thing and what lies behind it: what lies behind has a picture of its own, so nothing is
// stretched when the camera has moved on. For a frame the phone draws the view just behind its camera and the one just ahead, and
// mixes them by how near the camera is to each. The player's car comes from the cloud too: cut out in the light of the same places
// with its shadow, set on the live car's own place and heading.
//   -playback            the level folder's own playback/ (or Documents/playback/) is used where the camera is on its line
//   -playback URL        the files are fetched once from URL/index.json (and kept in Documents/playback/)
//   -playback-live-car   the phone's own car instead of the cloud's
//   -playback-level-car  the car stands level on the hill too, as the cloud stood it (since 24 December it follows the road)
//   -playback-no-car-shade  the car keeps the light its picture was taken in when it passes under a palm's shadow (since 24 December it darkens in step with it)
//   -playback-old-shadow the car's shadow as a multiplied picture (since 24 December it is thrown from the car's own shape: Shadow.swift)
//   -playback-old-car    the cloud's car in square pieces (until 24 December, 10:30) instead of whole surfaces (playback/recar.py)
// What a frame costs (24 December). On unless said otherwise, for they draw the same picture:
//   -pb-old-shaders      the shaders of 23 December (now: one small shader for each kind of piece, half precision, one matrix a view)
//   -pb-no-cull          pieces outside the frame are sent too (now: left out in blocks of 128 x 128 picture pixels: about one
//                        piece in eight; tried on six real views from 30 places, none that would be seen is left out)
//   -pb-file-order       everything as on 23 December: the pieces in the file's order, all of them, the old shaders
// Off unless asked for, for they change the picture a little (tried on the views of 6060 to 6090 m, layers.py's arithmetic):
//   -pb-one              where the mix has come to one of the two views, the other is drawn only where that one shows nothing: 66 to 95 % of
//                        its pixels fall away in the last two fifths of each step (0.13 of 255 on average, 7 at most, against the mix)
//   -pb-fade A B         the mix goes from the view behind to the view ahead between A and B of the way (0 0.6); with -pb-one, 0.2 0.6 or
//                        0.35 0.65 leave more of the way to one view
//                        (24 December, later: on by itself, with the mix from 0 to 0.45 of the way, -pb-settle and -pb-soft: -pb-mix-old for the morning's)
//   -pb-near-leaves      the branches that hang over the road are drawn right up to the lens, as before 24 December, 13:00 (now they end 2.8 m before it)
//   -pb-no-fill          the camera to the side of the pictures' line looks at road and rail near its corner that neither view saw: black there, as before
//                        24 December, noon (now: from the two pictures before them)
//   -pb-no-sheen         without the road's sheen carried over: the road is brighter or darker by up to a sixth by the angle it is seen and lit at, so the view
//                        ahead showed it darker than the view behind, with a border where the one ended (now: each is brought to the angle of the moment)
//   -pb-back-over        what lies behind may cover what the same view sees in front, by its rough depth, as before 24 December, 11:00
//   -pb-soft             the view ahead, seen from behind its own place, is read with two samples as wide as a screen pixel covers of it: read with one, the
//                        road's grain and the leaves glittered, and sharpness rose and fell by a third with every picture passed (-pb-mix-old: without)
//   -old-wind            the wind and the water of the morning: palms swayed 5 to 9 pixels, trunks with them (now: a breath in the leaves while the
//                        car stands, a third as far and half as fast, nothing while it drives; the water slides two thirds as far)
//   -no-join-sky         ... and behind the gaps of the first picture the last ones' sky as it is, eight degrees off, in blocks (now: turned: pj_far)
//   -no-join-sea         ... with the first picture's own still sea and shore (now: the live ones, in its part of the world: ws_next)
//   -no-join             where the kilometre begins again the last frame dissolves into the first within 0.4 s, as before 26 December (now the first picture stands beyond the end from 170 m before it on, and the road runs into it: beyond)
//   -no-join-rim         ... with a dark bar across the road from 11 m before the line on, along the rim of the first picture, as before 26 December, noon (pj_lay)
//   -no-join-shore       ... with the first picture's dark guesses hung over the sand beside its shelter, in blocks, from 25 m before the line on
//   -no-rest             looking round the camera goes evenly and stays wherever the finger leaves it, also half-way between two pictures' places, where plants fall apart into pieces of both (now: rest)
//   -shot-join           (off: not proven yet) with the camera turned, where the kilometre begins again, the places of the beginning stand beyond the end and those of the end before the beginning, and one side gives way to the other (hop). Without it the
//                        last frame before the line lies over the first ones after it for up to 0.4 s, two cars one through the other. In the cloud's films of 26 December, 14:37, squares of the beginning's palms stood in the end's sky for a third of a second
//   -fills-soft          (off: not proven yet) standing or below 29 km/h, looking round, pictures come into the choice and fall out of it over a fifth of a second instead of in one frame (come, glideSaw)
//   -edge-glass          things beside the road that stand outside the picture ahead go to glass in the mix within each three metres and come back, as before 26 December (now they stay whole until they have left the frame: pk_keep)
//   -no-lead             in a swipe at speed every frame is drawn, as before 26 December (now each drawn one reaches beyond its edges as far as the next one needs, and every second one is moved: leading)
//   -swipe-soft          in a swipe at speed the scenery's sharpness goes down with the chip's milliseconds, to 36 of a hundred columns, as before 26 December (now with frames that come late, and no further than to 0.85 for what runs sideways)
//   -no-soften           the scenery snaps from soft to sharp in one frame when the pictures round the car give way to the road's own, as before 26 December (now over 1.3 s: dullRoad)
//   -pb-settle           standing, the mix goes on to the nearer view within 1.2 s (sharper, and with -pb-one cheaper)
//   -pb-depth16          16-bit depth in the tile
//   -playback-cost       each of these in turn, 4 s each, round and round while the car stands or drives; drive-status.json, playback.cost
//                        (24 December, 11:00: the ways that are still in question, each alone and four or eight times over in one frame: with eight the
//                        chip runs at its full clock, and the difference between eight and four, divided by four, is what one drawing truly costs)
//   -playback-mb N       the most the views may hold, MB (300)
// Less work for the same picture (25 December), each of them by itself; what is left out can be seen by nobody (worked out on the pictures themselves, pixel by pixel, from 48 places round the car):
//   -no-gpu-plain        the all-round frame's scenery is laid into the screen by the shutter's shader at a standstill too, and its depth written out for it (now: one sample a pixel, no depth)
//   -no-gpu-box          after each picture the whole frame is gone over to take it into the mean (now: only the box its pieces fill)
//   -no-gpu-behind       what lies behind things is shaded at its own depth and thrown away where the picture sees something in front (now: it stands far behind in the depth test)
//   -no-gpu-car          a standing car is drawn afresh in every frame (now: only when it, the camera or the clouds' shade on it have changed)
//   -no-gpu-tight        the car is drawn into a picture as large as the screen, four samples a pixel (now: as large as the car is on it)
//   -no-gpu-shade        the wind in the palms' shadows is worked out on the whole road (now: where there is a shadow within its reach)
//   -gpu-old             all of these as before
// These change the picture a little and are off until their films have been looked at:
//   -gpu-hold N          the car and the camera at rest: the scenery (sea, wind, clouds' shadows) is drawn afresh in every Nth frame, 2: 60 times a second; car, shadows and instruments in every one
//   -gpu-rank            where the nearest picture does not see a place, the next nearest that does is shown, not five of them mixed evenly: sharper, and the farther ones are shaded where nobody else sees
// At speed (25 December, second round); each by itself, -gpu2-old: all of these as before:
//   -no-few-car, -no-kept-sun, -no-half-lit   the live car: every triangle; its own shadow's map in every frame; the sun's shadow looked up on its dark side too (Real.swift; there -car-full, -car-sun-each, -no-wheel-mark)
//   -look X              the finished picture's film (lk_frag: deeper shade, softer clouds, warm sun against cool shade): 1, 0 without, as before 25 December, 21:00
//   -lay-plain           looking round, standing or slow: the scenery stretched over the screen by plain mixing, as before 25 December, 21:00 (now by a curve that keeps its fine contrast: sm_lay)
//   -near-old            the depth the smear and the moved frame go by as before 25 December, 21:30: 12 % too near after 45 % of the way between two pictures, a third too far at the frame's right edge, none where a picture guesses behind things
//   -move-once           a moved frame is looked up in the old one and smeared in one go: hairs beside trunks, dotted crowns, as before 25 December, 21:00 (now one after the other: sm_move, sm_smear2; the smear looks twice as often where it crosses edges)
//   -no-small-smear      the shutter's smear is worked out for every pixel of the screen (now: on as many as the scenery was drawn with, then laid in: sm_smear, sm_lay). Without it neither of the next two
//   -no-way-rate         the scenery of the road's two views with every pixel at the frame's edges too, where the smear hides them (Rate.swift)
//   -no-glide            the scenery's sharpness steps when this way of drawing takes over from that (now: it glides, shotRoom)
//   -no-even-plain       from 11 to 72 km/h, where nothing smears, the smear's shader and the kept depth all the same
//   -no-lean-shots       the camera swung round above 108 km/h: every picture brings what it guesses behind things (now: only one that shows a part of the frame no better one does), and each is asked at every place whether
//                        a better picture could have seen it (sh_seen; what that saves, thin posts near a picture's rim, is a smear at that speed)
//   -no-squeeze          the camera swung round and fast: as many columns as ever, though everything runs sideways over 60 to 115 of them (now: down to 55 in 100; rows stay)
//   -gpu-cost2           each of them in turn, 0.7 s each, round and round while the car drives, the frame four times over: playback.cost and playback.gpu.ways
//   -old-cull            blocks of pieces outside the frame are left out as if the wind moved nothing by more than 20 cm (it moves crowns by up to 2.5 m: they were missing at the frame's edge)
//   -gpu-cost            each of them in turn, 4 s each, the whole frame four times over so that the chip runs at its full clock: drive-status.json, playback.cost and playback.gpu.ways
//   -ease-at K           the scenery's size stays at step K (0 to 4: 1, 0.9, 0.81, 0.73, 0.66), so that two runs can be compared (-gpu-cost: 3)
//   -gpu-measure         the vertex and the fragment stage timed apart, and ten times a second a small piece of fixed work (sums; reads of memory)
//                        timed after the frame: its time against its best under full load (1.2 s at the start) says how fast the chip runs at that
//                        moment. drive-status.json, playback.gpu; the plain figures stay beside it. On with -playback-cost
//   -pb-two-passes       what is drawn over the pictures in a second pass, as before (now: in the same pass, so that the frame is neither
//                        written out nor read back in between)
//   -pb-no-residency     the pictures are not made ready for the GPU off the main thread
//   -keep-level          the old level's tiles, pictures and mesh are loaded and kept, as before 24 December (App.swift, Surface.swift, Core.swift)
// The picture while driving (25 December); each flag gives back what was before:
//   -pb-no-even          the mix of two pictures is softer in its middle than at its ends (dull)
//   -shots-near          swung round below some 65 km/h, whatever was taken nearest to the camera leads, as before 25 December, 20:00 (now: the pictures taken round the car's nearest place, wherever the camera looks: chooseShots)
//   -shots-mixed         two pictures that disagree how far off a thing is are mixed there all the same, as before (now: the one that counts more alone: sh_lay)
//   -shots-nearest       swung round at speed, the nearest picture alone counts and gives way within a frame or two (chooseShots)
//   -old-load            pictures are read, sorted and put on the GPU as before 25 December, 20:10 (files mapped, keys compared, new buffers, the GPU's list renewed for each); -check-load: each is sorted both ways and compared (playback.loading.unlike)
//   -car-pictures        the car's own pictures along the road are read though the car is lit live (they were a quarter of the road's bytes, for nothing); without them the whole road stays in memory again
//   -ring-dense          the camera swung above 160 km/h: every three metres' pictures, not every six
//   -ring-rate N         at most N MB a second for looking round while driving (150 looking ahead, 300 while the camera is swung); -ring-all: as many of them looking ahead as when swung
//   -ring-fifo           the pictures round the car are read in the order they were asked for, all at once (swingRoom)
//   -sea-before          the live water as on 25 December, 20:00 (hard stripes before the horizon, far waves along the wind); -sea-apart-only: at speed not laid over the open sea (ws_over)
//   -beach-old           the shore as the pictures have it, in blocks, and the sea before it (now: a beach of its own, live: coast.bin, co_*)
//   -sea-short           down the coast the live sea ends where coast.bin's map ends (y = 4700), and behind it the pictures' own pale, still sea stands, with a straight edge: as until 26 December, noon
//   -old-fringe          leaves, trunks and signs before the shore keep the thin pale blue rim of the water that their own picture had behind them (since 26 December, 14:15 it is taken off in the driving pictures: pf_dry)
//   -beach-noon          the shader's beach as until 26 December, noon: even sand, a brown stripe at the water, white bars with straight ends and teeth for rollers (the waterline itself is coast.bin's)
//   -sea-slow-only       the live sea only below 40 km/h and with the camera swung round (choose, SeaSheet.lay); -sea-over-boats: waves run over boats and buoys
//   -sky-old             behind palms and huts, where no picture sees the sky: the pictures' own guesses or a plain blue (now: one clean sky, sky.bin)
//   -env-fixed           what the paint mirrors fades from one panorama to the next where it is (Real.swift, rz_way)
// Outside the stretch that has views, or with the camera swung away from the road ahead, the frame is the level's own.
// Files (playback/index.json, version 2): per view NAME.astc, NAME-b.astc (what lies behind) and NAME.q (the pieces, front ones
// first); per place of the car NAME.astc (cut out, alpha), NAME-s.astc (what its shadow leaves of the road's light), NAME.q.
// With car.mesh in index.json: NAME-c.astc and NAME.m, the car in surfaces (README.md, 'The car in surfaces'); of NAME.q the shadow's pieces are used.

import Foundation
import Metal
import simd
import QuartzCore
import UIKit
import os

final class Playback {
    static var shared: Playback?
    /// This frame is drawn from stored views (set once a frame, before anything is encoded).
    static var drawing = false { didSet { if drawing { drawnOnce = true } } }
    /// Views have been on the screen since the start.
    private(set) static var drawnOnce = false
    /// ... and it goes straight into the screen's own picture (no picture in between, no copy to the screen).
    static var straight: Bool { return drawing }
    /// The car in this frame is the cloud's picture of it.
    static var carDrawn: Bool { return drawing && (shared?.carReady ?? false) }

    struct View { let name: String; let s: Float; let pos: SIMD3<Float>; let right: SIMD3<Float>; let up: SIMD3<Float>; let forward: SIMD3<Float>; let front: Int; let edge: Int; let back: Int }
    /// at, face: where the picture was really taken, when it stands in for another place's (onTheHill).
    struct CarView { let view: View; let car: SIMD3<Float>; let yaw: Float; var at: SIMD3<Float>? = nil; var face: Float = 0 }
    /// Pieces of one kind in one block of the picture, next to one another in the buffer: where the block lies (pixels from the picture's middle)
    /// and between which 1/depth.
    struct Part { let group: Int; let first: Int; var count: Int; var x0: Float; var x1: Float; var y0: Float; var y1: Float; var h0: Float; var h1: Float }
    /// pieces: sorted by kind, block and nearness (parts, and where each kind's parts begin: starts); file: in the file's own order (only when asked for).
    struct Held { let picture: MTLTexture; let behind: MTLTexture; let pieces: MTLBuffer; let file: MTLBuffer?; let parts: [Part]; let starts: [Int]; let front: Int; let back: Int; let bytes: Int; var mesh: CarMesh? = nil; var born: Double = 0; var wood: (pieces: MTLBuffer, parts: [Part], starts: [Int])? = nil }          // (born: when it came into memory)
    /// The car in surfaces (playback/recar.py): corners in the car's own axes, triangles in the order they are drawn, one over the size of the picture of all surfaces.
    struct CarMesh { let corners: MTLBuffer; let triangles: MTLBuffer; let count: Int; let one: SIMD4<Float>; var offs: [Int: SIMD2<Float>] = [:] }          // (offs: Body.swift, where each part of the car lies in the picture)
    /// How a frame is drawn (the launch flags; -playback-cost goes through several).
    struct Way {
        var name = "as set"; var sorted = true, shaders = true, cull = true, one = false, settle = false, depth16 = false, still = false, bare = false
        var soft = false; var joined = true, open = false, noHUD = false, copies = 1, oldShadow = false          // joined: what is drawn over it in the same pass; open: the screen's pictures readable; copies: the whole drawing again and again (to measure)
        var from: Float = 0, to: Float = 0.6
        // (25 December: less work for the same picture)
        var fewCar = true, keptSun = true, halfLit = true, wayRate = true, smearSmall = true, evenPlain = true, wheelMark = true, leanShots = true, squeeze = true          // (25 December, second round: less work at speed)
        var plain = true, boxed = true, behind = true, keepCar = true, smallCar = true, shadeAsked = true, hold = 1, rank = false
        mutating func asBefore() { plain = false; boxed = false; behind = false; keepCar = false; smallCar = false; shadeAsked = false; hold = 1; rank = false; asBefore2() }
        mutating func asBefore2() { fewCar = false; keptSun = false; halfLit = false; wayRate = false; smearSmall = false; evenPlain = false; wheelMark = false; leanShots = false; squeeze = false }
    }
    /// Milliseconds counted in hundredths (up to 25): the middle and the 95th of a hundred without keeping every frame.
    struct Tally {
        private var bins = [Int32](repeating: 0, count: 6000); private(set) var n = 0; private var sum: Double = 0; var mean: Double { return n > 0 ? sum / Double(n) : 0 }
        mutating func add(_ ms: Double) { let k: Int = max(0, min(5999, Int(ms * 100))); bins[k] += 1; n += 1; sum += ms }
        func at(_ q: Double) -> Double {
            if n == 0 { return 0 }
            let want: Int = Int(Double(n) * q); var seen = 0
            for k in 0..<6000 { seen += Int(bins[k]); if seen > want { return Double(k) / 100 + 0.005 } }
            return 60
        }
    }
    /// What the car does at this moment, set by the game before the frame is drawn: its body on the springs (nose up, left side up, rad; up, m), how
    /// far each rear wheel has turned (rad) and turns while a frame stands on the screen, the brakes (0 to 1), the rain lamp (0 to 1).
    struct Motion { var pitch: Float = 0, roll: Float = 0, heave: Float = 0, turnL: Float = 0, turnR: Float = 0, rateL: Float = 0, rateR: Float = 0, brake: Float = 0, rain: Float = 0 }
    static var motion = Motion()
    /// Where the body of the cloud's car stands in this frame (its own metres to the engine's inches): flames and halos hang on it, not on the live car's body.
    private(set) static var bodyNow: simd_float4x4? = nil
    struct KU { var body: simd_float4x4; var frame: simd_float4x4; var eye: SIMD4<Float>; var right: SIMD4<Float>; var up: SIMD4<Float>; var forward: SIMD4<Float>; var a: SIMD4<Float>; var b: SIMD4<Float> }
    /// -playback-stiff-car: the cloud's car as one stiff picture, as before 24 December.
    private let stiffCar = LaunchArgs.all.contains("-playback-stiff-car")
    /// index.json, car.mesh: the car's pictures are cut into surfaces (NAME-c.astc, NAME.m). -playback-old-car: in square pieces, as in the morning of 24 December (needs NAME.astc).
    private var carMesh = false; private let oldCar: Bool = LaunchArgs.all.contains("-playback-old-car") || LaunchArgs.all.contains("-playback-stiff-car")
    /// The springs' pitch as it is shown: the nose goes down by 1.3 degrees at most, softly; further, and the wing would rise over the side mirrors (-deep-dive: 2.6).
    private static let deepDive: Bool = LaunchArgs.all.contains("-deep-dive")
    private static func shownPitch(_ x: Float) -> Float {
        let p: Float = x * 1.05; if p >= 0 { return min(0.045, p) }
        if deepDive { return max(-0.045, p) }; let most: Float = 0.022; return -most * tanh(-p / most)
    }
    /// The car's own uniforms: the stored picture's camera in the car's axes, and where body and wheels stand now on the screen.
    private func alive(_ c: CarView, vp: simd_float4x4, now: (SIMD3<Float>, Float, Float, Float)) -> KU {
        let m: Motion = Playback.motion; let ck: Float = cos(c.yaw), sk: Float = sin(c.yaw)
        func own(_ v: SIMD3<Float>) -> SIMD4<Float> { let x: Float = v.x * ck + v.y * sk; let y: Float = v.y * ck - v.x * sk; return SIMD4<Float>(x, y, v.z, 0) }
        func own2(_ v: SIMD3<Float>, _ yaw: Float) -> SIMD4<Float> { let cy: Float = cos(yaw), sy: Float = sin(yaw); return SIMD4<Float>(v.x * cy + v.y * sy, v.y * cy - v.x * sy, v.z, 0) }
        let cn: Float = cos(now.1) * inchesPerMetre, sn: Float = sin(now.1) * inchesPerMetre
        let place = simd_float4x4(SIMD4<Float>(cn, sn, riseNow.x * inchesPerMetre, 0), SIMD4<Float>(-sn, cn, riseNow.y * inchesPerMetre, 0), SIMD4<Float>(0, 0, inchesPerMetre, 0), SIMD4<Float>(now.0 * inchesPerMetre, 1))
        // (the springs' own angles, the lean a little more than it is: in a bend taken at 1.2 g the body stands over by two degrees and a half)
        let p: Float = Playback.shownPitch(m.pitch), r: Float = max(-0.06, min(0.06, m.roll * 1.3)), up: Float = max(-0.05, min(0.05, m.heave * 1.3))
        let cp: Float = cos(p), sp: Float = sin(p), cr: Float = cos(r), sr: Float = sin(r); let axis: Float = 0.28          // (it rolls about a line this high)
        let nose = simd_float4x4(SIMD4<Float>(cp, 0, sp, 0), SIMD4<Float>(0, 1, 0, 0), SIMD4<Float>(-sp, 0, cp, 0), SIMD4<Float>(0, 0, axis + up, 1))
        let lean = simd_float4x4(SIMD4<Float>(1, 0, 0, 0), SIMD4<Float>(0, cr, sr, 0), SIMD4<Float>(0, -sr, cr, 0), SIMD4<Float>(0, 0, 0, 1))
        let down = simd_float4x4(SIMD4<Float>(1, 0, 0, 0), SIMD4<Float>(0, 1, 0, 0), SIMD4<Float>(0, 0, 1, 0), SIMD4<Float>(0, 0, -axis, 1))
        let frame: simd_float4x4 = vp * place; let tilt: simd_float4x4 = nose * lean * down; Playback.bodyNow = place * tilt
        // the tread: turned by what is left over whole blocks, taken from below (rolling ahead, the tail of a tyre climbs)
        let block: Float = 2 * Float.pi / 60
        func rolled(_ t: Float) -> Float { var x: Float = t.truncatingRemainder(dividingBy: block); if x < 0 { x += block }; if x > block * 0.5 { x -= block }; return -x }
        func blur(_ w: Float) -> Float { return min(1, abs(w) / block * 1.3) }
        // the sides come in as the car is seen from another side than its picture was taken from (from one degree to three)
        let seen: SIMD4<Float> = own2(lastPlace - now.0, now.1), taken: SIMD4<Float> = own(c.view.pos - c.car); let apart: Float = atan2(seen.y, -seen.x) - atan2(taken.y, -taken.x)
        let turned: Float = abs(atan2(sin(apart), cos(apart))) * 180 / Float.pi; let s0: Float = max(0, min(1, (turned - 1) / 2)); let sides: Float = s0 * s0 * (3 - 2 * s0)
        return KU(body: frame * tilt, frame: frame, eye: own(c.view.pos - c.car), right: own(c.view.right), up: own(c.view.up), forward: own(c.view.forward),
                  a: SIMD4<Float>(rolled(m.turnL), blur(m.rateL), rolled(m.turnR), blur(m.rateR)), b: SIMD4<Float>(m.brake, m.rain, 1, sides))
    }
    final class FetchCount { var bad = 0; var done = 0 }
    // vp: the live camera's; pos (inches), right, up, forward: the stored view's (a row each); size: the picture's pixels across, down, tan of
    // half of it across, down; p: a piece is drawn this much larger (pixels), the depth range's start, its length, the nearest inches
    struct U { var vp: simd_float4x4; var pos: SIMD4<Float>; var right: SIMD4<Float>; var up: SIMD4<Float>; var forward: SIMD4<Float>; var size: SIMD4<Float>; var p: SIMD4<Float>; var q: SIMD4<Float>; var r = SIMD4<Float>(0, 0, 0, 0); var clip = matrix_identity_float4x4; var eye = SIMD4<Float>(0, 0, 0, 0) }      // r: the time (s), the road's height here (m), wind and water on; clip: see pf_at

    /// -leaves X: how much darker leaves are (0.30; 0: as the pictures are).
    private static let leaves: String = leavesSay + rimSay + (LaunchArgs.all.contains("-sea-loose") ? "#define SEA_LOOSE true\n" : "") + carShade + (LaunchArgs.all.contains("-sea-before") || LaunchArgs.all.contains("-sea-old") ? "#define SEA_BEFORE\n" : "") + (LaunchArgs.all.contains("-edge-water") ? "#define EDGE_WATER\n" : "") + (LaunchArgs.all.contains("-beach-old") ? "#define BEACH_OLD\n" : "") + (LaunchArgs.all.contains("-beach-noon") ? "#define BEACH_NOON\n" : "") + (LaunchArgs.all.contains("-sea-short") ? "#define SEA_SHORT\n" : "") + (LaunchArgs.all.contains("-old-fringe") ? "#define FRINGE_OLD\n" : "")
    /// -car-shade X: how much light the live car's side away from the sun gets back (1; 0: as before 25 December, 22:00; Real.swift, rz_lit).
    private static let carShade: String = { let a: [String] = LaunchArgs.all; guard let k = a.lastIndex(of: "-car-shade"), k + 1 < a.count, let x = Double(a[k + 1]), x >= 0, x <= 2 else { return "" }; return String(format: "#define CAR_SHADE %.3f\n", x) }()
    private static let rimSay: String = (LaunchArgs.all.contains("-no-join-rim") ? "#define PJ_OPEN false\n" : "") + (LaunchArgs.all.contains("-no-join-shore") ? "#define PJ_GUESS false\n" : "")
    private static let leavesSay: String = { let a: [String] = LaunchArgs.all; guard let k = a.lastIndex(of: "-leaves"), k + 1 < a.count, let x = Double(a[k + 1]), x >= 0, x <= 0.8 else { return "" }; return String(format: "#define LEAF_DARK %.3fh\n", x) }()
    /// -look X: how much of the film's curve and colours (lk_frag) the finished picture gets (0, as the pictures are; 1: as from 25 December to the 26th).
    private static let look: Float = { let a: [String] = LaunchArgs.all; guard let k = a.lastIndex(of: "-look"), k + 1 < a.count, let x = Float(a[k + 1]) else { return 0 }; return max(0, min(1.5, x)) }()          // (0 since 26 December, 17:00, Andrew: "before 25 dec everything was nice, please remove them". It made shade deeper and leaves darker)
    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct PBU { float4x4 vp; float4 pos; float4 right; float4 up; float4 forward; float4 size; float4 p; float4 q; float4 r; float4x4 clip; float4 eye; };          // eye: the live camera (m), 1: the road's sheen is carried over
    struct PBQ { packed_ushort4 at; packed_float3 w; };          // corner x, y, side, kind; 1/depth (metres) at the middle, its slope a pixel across and down
    struct PBV { float4 position [[position]]; float2 uv; float trust [[flat]]; float side [[flat]]; float4 box [[flat]]; float4 sea; };
    vertex PBV pb_vert(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], const device PBQ *quads [[buffer(0)]]) {
        const device PBQ &q = quads[vid >> 2]; uint c = vid & 3; float s = float(q.at.z), g = u.p.x;
        float2 o = float2((c == 1 || c == 2) ? s + g : -g, c >= 2 ? s + g : -g), px = float2(q.at.xy) + o;
        float h = max(q.w.x + q.w.y * (o.x - s * 0.5) + q.w.z * (o.y - s * 0.5), 0.0);
        float2 uv = px / u.size.xy;
        float3 dir = u.forward.xyz + u.right.xyz * ((uv.x * 2.0 - 1.0) * u.size.z) - u.up.xyz * ((uv.y * 2.0 - 1.0) * u.size.w);
        uint k = q.at.w & 7, made = q.at.w >> 3; float3 move = float3(0.0); PBV r; r.sea = float4(0.0);
        if (made > 0 && u.r.z + u.r.w > 0.01 && h > 2e-3) {
            float3 at = u.pos.xyz / 39.3700787 + dir / h; float t = u.r.x;
            if (made == 1) {          // the wind: gusts that travel along the road; what stands high bends, leaves tremble a little. One field for everything, so nothing tears
                float a = dot(at.xy, float2(0.8, 0.6)), g = clamp(0.5 + 0.28 * sin(0.42 * t - 0.045 * a) + 0.22 * sin(0.97 * t - 0.021 * a + 1.7), 0.0, 1.0);
                float up = clamp((at.z - u.r.y) / 7.0, 0.0, 1.25), ph = t * 1.25 + dot(at.xy, float2(0.31, 0.22));
                float bend = up * up * (0.030 + 0.075 * g * (0.6 + 0.4 * sin(ph))), q1 = t * 2.9 * u.q.w + dot(at, float3(1.9, 1.5, 2.1)), lift = min(1.0, max(at.z - u.r.y, 0.0) / 1.2);
                move = (float3(float2(0.8, 0.6) * bend * u.q.y, 0.0) + float3(sin(q1), 0.7 * cos(q1 * 0.83 + 0.6), 0.6 * sin(q1 * 1.21 + 1.1)) * (0.004 + 0.011 * g) * lift * u.q.z) * u.r.z;
            } else r.sea = float4(at.xy, h, 1.0);
        }
        r.position = u.vp * float4((u.pos.xyz + move * 39.3700787) * h + dir * 39.3700787, h);          // all of it times 1/depth: the sky (0) lies at infinity
        r.position.z = u.p.y * r.position.w + u.p.z * (r.position.w - u.p.w * h);
        // kind 0: a whole square; 1, 2: a square an edge runs through, its nearer and its farther half (the picture's alpha tells which
        // pixel is which); 3, 4: behind, seen by another view or made up. trust: whose colour goes first where the two views differ
        r.trust = k == 3 ? 0.004 : (k == 4 ? 0.0005 : 1.0); r.side = k == 1 ? 1.0 : -1.0; r.uv = uv;
        r.box = (float4(float2(q.at.xy) + 0.5, float2(q.at.xy) + s - 0.5)) / u.size.xyxy; return r;          // a cut-out piece keeps to its own pixels: the next one may call the same pixel by another name
    }
    static inline float pb_rim(float2 uv) { float2 a = smoothstep(0.0, 0.09, uv) * smoothstep(0.0, 0.09, 1.0 - uv); return max(a.x * a.y, 0.002); }
    struct PBA { float4 colour [[color(0)]]; };
    struct PBB { float4 colour [[color(1)]]; };
    // water: the picture slides over itself by a pixel or two in slow swells that run toward the shore
    static inline float2 pb_water(PBV in, constant PBU &u) {
        if (in.sea.w < 0.5) return in.uv;
        float2 p = in.sea.xy; float t = u.r.x; float s = sin(dot(p, float2(0.55, 0.23)) + t * 0.9) + 0.6 * sin(dot(p, float2(-0.31, 0.83)) + t * 1.27 + 1.3) + 0.4 * sin(dot(p, float2(1.37, 0.71)) + t * 1.9);
        return in.uv + float2(0.35, 1.0) * (s * u.r.w * 0.018 * min(in.sea.z, 0.05) * 0.5 / u.size.zw);
    }
    // The clouds' shadows go over land, road and sea with the wind (24 December, 21:20): how much of the sun a cloud takes there; and a colour under it: what the sun lit goes dark and a little blue, what lay in the shade stays
    static inline float cl_cloud(float2 p, float t) { p -= float2(6.2, 4.4) * t; float n = sin(0.023 * p.x + 1.4 * sin(0.017 * p.y + 0.6)) + sin(0.027 * p.y - 1.2 * sin(0.019 * p.x + 1.9)) + 0.45 * sin(0.071 * p.x + 0.053 * p.y + 1.1 * sin(0.041 * p.y)); return smoothstep(0.35, 1.25, n); }
    // (Andrew, 25 December, 10:59: "unwanted shadows on the street". No cloud that throws them can be seen from the road, and at 300 km/h the car ran through a dark patch every second. So they lie only on what is far: the hills and the open sea; far: metres from the camera, k: how much they take, 2 more: everywhere, as before)
    static inline float cl_take(float2 p, float far, float k, float t) { float a = k >= 2.0 ? k - 2.0 : k * smoothstep(80.0, 260.0, far); return a > 0.0 ? a * cl_cloud(p, t) : 0.0; }
    static inline half3 cl_on(half3 c, half k) { half m = max(c.r, max(c.g, c.b)); return c * mix(half3(1.0h), half3(0.60h, 0.635h, 0.69h), k * smoothstep(0.10h, 0.40h, m)); }
    static inline half cl_at(float2 uv, float h, constant PBU &u) { if (u.q.y < 1.5 || u.q.w <= 0.0 || h < 8e-4) return 0.0h; float3 dir = u.forward.xyz + u.right.xyz * ((uv.x * 2.0 - 1.0) * u.size.z) - u.up.xyz * ((uv.y * 2.0 - 1.0) * u.size.w); return half(cl_take(u.pos.xy / 39.3700787 + dir.xy / h, length(dir) / h, u.q.w, u.r.x)); }
    // The sea lives (24 December, 21:00; before it moved by less than a pixel): the picture's own waves and foam roll toward the shore, twice over and fading into one another, so that they never jump back;
    // swells of five lengths run through it at the speed water gives them, each only where a pixel is fine enough to show it. What is not water in the picture (boats, buoys, grass before it) stays. u.r.w: how strong
    static inline float pb_wet(float3 c) { return max(smoothstep(0.03, 0.10, c.b - c.r), smoothstep(0.70, 0.85, min(c.r, min(c.g, c.b)))); }
    // (21:15: every place of the water is found on the sea's own level, where the ray through the picture meets it, not by the pieces' rough depth: the waves run through from piece to piece;
    // the swells wander in height and direction, come in groups, and break into white where they are high)
    static inline half3 pb_sea(float2 uv, float4 sea, constant PBU &u, texture2d<half> pic, sampler s) {
        half3 c0 = pic.sample(s, uv).rgb; if (u.r.w < 0.01) return c0; float3 d = u.forward.xyz + u.right.xyz * ((uv.x * 2.0 - 1.0) * u.size.z) - u.up.xyz * ((uv.y * 2.0 - 1.0) * u.size.w);
        float far = (u.pos.z / 39.3700787 - 0.1) / max(-d.z, 1e-4); float2 p = u.pos.xy / 39.3700787 + d.xy * far, dx = dfdx(p), dy = dfdy(p); if (sea.w < 0.5 || u.r.w < 0.01 || d.z > -1e-3) return c0;
        float foot = sqrt(max(dot(dx, dx), dot(dy, dy))), wet = pb_wet(float3(c0)); if (wet <= 0.0) return c0;
        const float2 to = float2(0.951, 0.310); float t = u.r.x, much = min(u.r.w, 1.25);
        float a = fract(t * 0.2 + 0.16 * sin(0.031 * p.x + 0.047 * p.y) + 0.12 * sin(0.083 * p.y - 0.061 * p.x + 1.0)), b = fract(a + 0.5), wa = 1.0 - abs(2.0 * a - 1.0);
        float3 q = d * far, way = float3(to, 0.0) * (6.0 * min(much, 1.0));
        float3 qa = q - way * (a - 0.5), qb = q - way * (b - 0.5); float za = max(dot(qa, u.forward.xyz), 0.1), zb = max(dot(qb, u.forward.xyz), 0.1);
        float2 ua = float2(0.5 + 0.5 * dot(qa, u.right.xyz) / (za * u.size.z), 0.5 - 0.5 * dot(qa, u.up.xyz) / (za * u.size.w)), ub = float2(0.5 + 0.5 * dot(qb, u.right.xyz) / (zb * u.size.z), 0.5 - 0.5 * dot(qb, u.up.xyz) / (zb * u.size.w));
        float3 ca = float3(pic.sample(s, ua).rgb), cb = float3(pic.sample(s, ub).rgb); float ka = wa * pb_wet(ca), kb = (1.0 - wa) * pb_wet(cb);
        float3 c = mix(float3(c0), (ca * ka + cb * kb) / max(ka + kb, 1e-4), wet * min(1.5 * (ka + kb), 1.0));
        const float4 w[5] = { float4(5.3, 0.5, 0.55, 0.0), float4(9.0, 0.7, -0.42, 1.7), float4(17.0, 0.9, 0.22, 3.1), float4(38.0, 0.8, -0.15, 4.4), float4(83.0, 0.5, 0.20, 0.6) }; float sum = 0.0;          // (length, height, turned from the way to the shore, beginning)
        float r0 = sin(0.013 * p.x - 0.021 * p.y + 0.9) + 0.6 * sin(0.047 * p.y + 0.019 * p.x + 0.11 * t);
        for (int k = 0; k < 5; k++) { float shows = 1.0 - smoothstep(0.22, 0.5, foot / w[k].x); if (shows <= 0.0) continue; float kk = 6.2831853 / w[k].x, cs = cos(w[k].z), sn = sin(w[k].z), sp = sqrt(9.81 * kk) * t; float2 r = float2(to.x * cs - to.y * sn, to.x * sn + to.y * cs);
            float al = dot(p, float2(-r.y, r.x)), on = kk * dot(p, r), th = on - sp + w[k].w + 1.1 * sin(0.23 * kk * al + 1.3 * r0 + w[k].w) + 0.9 * r0;
            float group = 0.5 + 0.5 * sin(0.31 * kk * al + 0.17 * th - 1.7 * r0 + w[k].w) * sin(0.13 * on - 0.35 * sp + 2.0 * r0); sum += w[k].y * shows * (0.25 + 1.1 * group) * (2.1 * exp(1.5 * (sin(th) - 1.0)) - 0.75); }
        c *= 1.0 + 0.15 * much * wet * clamp(sum, -1.5, 2.2); c = mix(c, float3(0.93, 0.96, 0.97), 0.45 * min(much, 1.0) * wet * smoothstep(1.45, 2.4, sum));
        return half3(clamp(c, 0.0, 1.0)) * mix(half3(1.0h), half3(0.70h, 0.74h, 0.80h), half(u.q.y > 1.5 ? cl_take(p, far * length(d), u.q.w, t) : 0.0));
    }
    // (alpha: the square root of the trust, so that eight bits hold the small ones)
    fragment PBA pba_frag(PBV in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { PBA o; o.colour = float4(float3(pb_sea(in.uv, in.sea, u, pic, s)), sqrt(in.trust * pb_rim(in.uv))); return o; }
    fragment PBB pbb_frag(PBV in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { PBB o; o.colour = float4(float3(pb_sea(in.uv, in.sea, u, pic, s)), sqrt(in.trust * pb_rim(in.uv))); return o; }
    fragment PBA pba_cut(PBV in [[stage_in]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); if ((float(c.a) - 0.5) * in.side < 0.0) discard_fragment(); PBA o; o.colour = float4(float3(c.rgb), sqrt(pb_rim(in.uv))); return o; }
    fragment PBB pbb_cut(PBV in [[stage_in]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); if ((float(c.a) - 0.5) * in.side < 0.0) discard_fragment(); PBB o; o.colour = float4(float3(c.rgb), sqrt(pb_rim(in.uv))); return o; }
    struct PBF { float4 position [[position]]; };
    vertex PBF pb_full(uint v [[vertex_id]]) { PBF o; o.position = float4(v == 1 ? 3.0 : -1.0, v == 2 ? 3.0 : -1.0, 0.0, 1.0); return o; }
    vertex PBF pb_farthest(uint v [[vertex_id]]) { PBF o; o.position = float4(v == 1 ? 3.0 : -1.0, v == 2 ? 3.0 : -1.0, 1.0, 1.0); return o; }
    // ---- The leaves a little darker and quieter (Andrew, 25 December, 13:18: "little darker, not full light green, it looks fake"), in the last step alone, so every leaf in every picture, however it was drawn: what is greener
    // than it is blue and at least as green as red, light leaves more than those in the shade. Road, sea (as blue as green), wood, flowers and the car (drawn later) keep their colour. LEAF_DARK: -leaves X (0: as the pictures are)
    #ifndef LEAF_DARK
    #define LEAF_DARK 0.0h          // (Andrew, 26 December, 16:43: "the lighter green one, remove the new dark green". -leaves 0.3: as on 25 December)
    #endif
    static inline half3 lf_dark(half3 c) {
        half g = max(c.g, 0.02h), leaf = smoothstep(0.04h, 0.22h, (c.g - c.b) / g) * smoothstep(-0.06h, 0.06h, (c.g - c.r) / g); half3 o = c * (1.0h - leaf * LEAF_DARK * (0.45h + 0.55h * smoothstep(0.10h, 0.55h, c.g)));
        o = mix(o, half3(dot(o, half3(0.25h, 0.60h, 0.15h))), leaf * LEAF_DARK * 0.5h); return o; }
    // ---- The film the finished picture is laid on (25 December, evening: Andrew, 19:52, "a more massive upgrade for the graphics"). One look at the pixel in the tile, when scenery, asphalt, shadows, smoke and car are there and before the instruments: all of
    // them, however they were drawn, get the same. Against a photograph of such a road ours was milky: asphalt in the sun at 52 % grey, the sky at 68 %, the jungle's inside lit like its leaves. Now: shade deeper but not black (0.20 -> 0.165; below 0.07 as it was),
    // asphalt a little darker, the lightest tenth of the clouds held back so that they keep their folds, sunlit things a touch warmer, shade a touch cooler, blue sky and water deeper, leaves no greener than they were. What was white stays white.
    // k: the curve over its own brightness (y (1-y) (y - 0.62) y y / (y y + 0.035) less a small dent under the clouds' light), as six products. In half precision off by less than half a step of the screen. -look X (0: as before)
    struct LKO { half4 colour [[color(0)]]; };
    fragment LKO lk_frag(PBF in [[stage_in]], constant float4 &much [[buffer(1)]], half4 now [[color(0)]]) {
        half3 c = now.rgb; half y = dot(c, half3(0.25h, 0.62h, 0.13h)), u = 2.0h * y - 1.0h, k = (((((-0.3174h * u - 0.0553h) * u + 0.7041h) * u - 0.1833h) * u - 0.3117h) * u + 0.2160h) * u + 0.9453h, br = c.b - c.r;
        half shade = saturate(1.125h - 2.5h * y), lit = saturate(2.2h * y - 0.65h) * saturate(0.4h - 5.0h * br) * (1.0h - 0.5h * saturate(6.0h * y - 4.9h)), sky = saturate(6.0h * br - 0.35h) * saturate(4.0h * y - 1.4h), leaf = saturate(6.0h * (c.g - max(c.r, c.b))); shade *= shade;
        half3 o = c * (k * (1.0h - 0.05h * sky)) * (half3(1.0h) + shade * half3(-0.045h, -0.005h, 0.05h) + lit * half3(0.035h, 0.0h, -0.05h)); half l = dot(o, half3(0.25h, 0.62h, 0.13h));
        o = saturate(l + (o - l) * (1.10h + 0.12h * sky - 0.20h * leaf)); half grain = half((fract(52.9829189 * fract(dot(floor(in.position.xy), float2(0.06711056, 0.00583715)))) - 0.5) / 255.0);          // (half a step of the screen to and fro: no bands in the sky)
        LKO r; r.colour = half4(c + half(much.x) * (o + grain - c), 1.0h); return r; }
    // the two views, read back from the tile and mixed (no copy, no second pass; m.y below 0: straight onto the screen, nothing comes after)
    fragment PBA pb_mix(PBF in [[stage_in]], constant float4 &m [[buffer(1)]], float4 a [[color(0)]], float4 b [[color(1)]]) {
        float wa = (1.0 - m.x + 0.03) * a.a * a.a, wb = (m.x + 0.03) * b.a * b.a; PBA o; o.colour = float4((a.rgb * wa + b.rgb * wb) / max(wa + wb, 1e-9), 1.0); if (m.y < 0.0) o.colour.rgb = float3(lf_dark(half3(o.colour.rgb))); return o;
    }
    // ---- What an open shutter sees at speed: each pixel smeared along the way it moves on the screen while the shutter is open. How far off it is comes from
    // the pictures' own depth; what stands near and a little further along the same way smears too, so that a post is soft at its edges and not only inside.
    // The car and the instruments are drawn afterwards: sharp.
    struct PMB { float4 ahead; float4 right; float4 up; float4 way; float4 size; };          // the camera's axes (right and up as long as half the picture is wide and high), .w of right, up: 1 / that length squared; way: how far the camera goes while the shutter is open (m), .w: its height over the road; size: pixels, longest smear, the depth's scale
    static inline float2 mb_at(float3 d, constant PMB &m) { float w = max(dot(d, m.ahead.xyz), 0.25); return float2(dot(d, m.right.xyz) * m.right.w, dot(d, m.up.xyz) * m.up.w) / w; }
    static inline float mb_near(depth2d<float> far, float2 e, constant PMB &m) { float2 z = float2(far.get_width(), far.get_height()), q = clamp((float2(e.x, -e.y) * 0.5 + 0.5) * z, float2(0.0), z - 1.0); float d = (far.read(uint2(q)) - 0.2) * 1.25; return d > 0.9995 ? 0.0 : (1.0 - d) * m.size.w; }          // 1 / metres; the sky: 0
    fragment PBA pb_blur(PBF in [[stage_in]], constant PMB &m [[buffer(1)]], texture2d<half> pic [[texture(0)]], depth2d<float> far [[texture(1)]], sampler s [[sampler(0)]]) {
        float2 uv = in.position.xy / m.size.xy, e = float2(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0); float3 d = m.ahead.xyz + m.right.xyz * e.x + m.up.xyz * e.y; PBA o;
        // (the way a thing 6 m off at the side, the road, or the crowns over it would go: where to look for something nearer)
        float up = m.way.w, guess = clamp(max(max(-d.z / up, d.z / 7.0), length(d - m.ahead.xyz) / 9.0), 0.004, 0.30); float2 g = (mb_at(d + m.way.xyz * guess, m) - mb_at(d - m.way.xyz * guess, m)) * 0.5;
        float h = mb_near(far, e, m), h1 = max(mb_near(far, e + g * 0.45, m), mb_near(far, e - g * 0.45, m)), h2 = max(mb_near(far, e + g * 0.9, m), mb_near(far, e - g * 0.9, m));
        h = min(max(h, max(h1 * 0.85, h2 * 0.55)), 0.35);
        float2 a = mb_at(d + m.way.xyz * (h * 0.5), m), b = mb_at(d - m.way.xyz * (h * 0.5), m), v = (b - a) * float2(0.5, -0.5), px = v * m.size.xy; float len = length(px);
        // (m.ahead.w: two pictures laid half over one another are softer than either alone, by up to 13 % of the fine contrast: 18 times a second at 200 km/h the far road and its palms went dull and sharp again.
        // What the mix takes is given back, so that it stays the same all the way from one picture to the next: Playback.evenNow)
        half3 crisp = half3(0.0h); if (m.ahead.w > 0.001 && len < 4.0) { float2 r = 1.0 / float2(pic.get_width(), pic.get_height()); half3 mid = pic.sample(s, uv).rgb, round4 = (pic.sample(s, uv + r).rgb + pic.sample(s, uv - r).rgb + pic.sample(s, uv + float2(r.x, -r.y)).rgb + pic.sample(s, uv + float2(-r.x, r.y)).rgb) * 0.25h;
            crisp = (mid - round4) * half(m.ahead.w * (1.0 - smoothstep(0.8, 4.0, len))); if (len < 0.8) { o.colour = float4(float3(lf_dark(clamp(mid + crisp, 0.0h, 1.0h))), 1.0); return o; } }
        if (len < 0.8) { o.colour = float4(float3(lf_dark(pic.sample(s, uv).rgb)), 1.0); return o; }
        if (len > m.size.z) { v *= m.size.z / len; len = m.size.z; }
        int n = clamp(int(len / 7.0) + 3, 3, 12); float grain = fract(52.9829189 * fract(dot(floor(in.position.xy), float2(0.06711056, 0.00583715)))); half3 c = half3(0.0h);
        for (int i = 0; i < n; i++) c += pic.sample(s, uv + v * ((float(i) + grain) / float(n) - 0.5)).rgb;
        o.colour = float4(float3(lf_dark(clamp(c / half(n) + crisp, 0.0h, 1.0h))), 1.0); return o;
    }
    // (nothing moves while the shutter is open: the scenery's picture as it is. pb_blur comes to the same, after five looks at the depth)
    fragment PBA pb_lay(PBF in [[stage_in]], constant PMB &m [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { PBA o; float2 uv = in.position.xy / m.size.xy; half3 c = pic.sample(s, uv).rgb;
        if (m.ahead.w > 0.001) { float2 r = 1.0 / float2(pic.get_width(), pic.get_height()); half3 round4 = (pic.sample(s, uv + r).rgb + pic.sample(s, uv - r).rgb + pic.sample(s, uv + float2(r.x, -r.y)).rgb + pic.sample(s, uv + float2(-r.x, r.y)).rgb) * 0.25h; c = clamp(c + (c - round4) * half(m.ahead.w), 0.0h, 1.0h); }          // (the mix's sharpness given back, as pb_blur does it, or it would jump at 3 m/s)
        o.colour = float4(float3(lf_dark(c)), 1.0); return o; }
    // ---- The same smear on just as many pixels as the scenery was drawn with, into a small picture, which is then laid into the frame (25 December, second round). Until now it was worked out for every pixel of the screen, though
    // the scenery had been drawn with half of them (swung round) or with fewer toward the edges (Rate.swift). m.size stays the frame's own size: all lengths are the screen's.
    // used: how much of the small picture is in use (columns, rows), one over the whole texture's size; even: its scale against the frame (across, down), z: 1 the same everywhere, 0 by the tables; w: 1 sm_lay sharpens (no smear was worked out)
    struct SMU { float4 used; float4 even; };
    static inline float2 sm_into(float2 at, constant SMU &q, constant PMB &m, constant float *to) { if (q.even.z > 0.5) return at * q.even.xy;
        float2 c = clamp(at, float2(0.0), m.size.xy - 0.01); int2 i = int2(c); float2 t = c - float2(i); constant float *down = to + int(m.size.x) + 1; return float2(mix(to[i.x], to[i.x + 1], t.x), mix(down[i.y], down[i.y + 1], t.y)); }
    static inline float sm_near(depth2d<float> far, float2 e, constant SMU &q, constant PMB &m, constant float *to) { float2 p = clamp(sm_into((float2(e.x, -e.y) * 0.5 + 0.5) * m.size.xy, q, m, to), float2(0.0), q.used.xy - 1.0); float d = (far.read(uint2(p)) - 0.2) * 1.25; return d > 0.9995 ? 0.0 : (1.0 - d) * m.size.w; }
    // (never its outermost two columns and rows: with fewer pixels toward the edges the scenery ends inside them, and black cells stood along the frame's right rim: drive-shot-3 of 25 December, 18:43)
    static inline half3 sm_read(texture2d<half> pic, sampler s, float2 p, constant SMU &q) { return pic.sample(s, clamp(p, float2(1.5), q.used.xy - 2.5) * q.used.zw, level(0.0)).rgb; }
    static inline half3 sm_round(texture2d<half> pic, sampler s, float2 p, constant SMU &q) { return (sm_read(pic, s, p + 1.0, q) + sm_read(pic, s, p - 1.0, q) + sm_read(pic, s, p + float2(1.0, -1.0), q) + sm_read(pic, s, p + float2(-1.0, 1.0), q)) * 0.25h; }
    struct SMO { half4 colour [[color(0)]]; };
    // Every second frame the scenery is not drawn anew: the one of the frame before is moved to where the camera is now (25 December, 10:30; a 120th of a second is 70 cm of road at 300 km/h). For each pixel: which place of the world lies there, by
    // the depth the scenery was drawn with (three steps: what is guessed to be there, where that stood in the old picture, what the depth there says), and what the old picture showed of it. The car, its shadow, smoke and instruments are drawn every frame.
    // a, b, c: ahead, right, up of this frame in the old one's own axes (x, y, how far); t: how far the camera has come since (m); a.w: 1: moved
    struct SMV { float4 a; float4 b; float4 c; float4 t; };
    // (read between the pixels without going soft: Catmull and Rom's curve in five looks)
    static inline half3 sm_cubic(texture2d<half> pic, sampler s, float2 p, constant SMU &q) { float2 c = floor(p - 0.5) + 0.5, f = p - c; float2 w0 = f * (-0.5 + f * (1.0 - 0.5 * f)), w1 = 1.0 + f * f * (-2.5 + 1.5 * f), w2 = f * (0.5 + f * (2.0 - 1.5 * f)), w3 = f * f * (-0.5 + 0.5 * f), w12 = w1 + w2, m = c + w2 / w12;
        float a = w12.x * w0.y, b = w0.x * w12.y, e = w12.x * w12.y, g = w3.x * w12.y, h = w12.x * w3.y; float3 k = float3(sm_read(pic, s, float2(m.x, c.y - 1.0), q)) * a + float3(sm_read(pic, s, float2(c.x - 1.0, m.y), q)) * b + float3(sm_read(pic, s, m, q)) * e + float3(sm_read(pic, s, float2(c.x + 2.0, m.y), q)) * g + float3(sm_read(pic, s, float2(m.x, c.y + 2.0), q)) * h;
        return half3(clamp(k / (a + b + e + g + h), 0.0, 1.0)); }
    fragment SMO sm_smear(PBF in [[stage_in]], constant PMB &m [[buffer(1)]], constant SMU &q [[buffer(2)]], constant float *to [[buffer(3)]], constant float *back [[buffer(4)]], constant SMV &mv [[buffer(5)]], texture2d<half> pic [[texture(0)]], depth2d<float> far [[texture(1)]], sampler s [[sampler(0)]]) {
        float2 mine = in.position.xy, at = mine; if (q.even.z > 0.5) at = mine / q.even.xy; else { int2 i = int2(mine); at = float2(back[i.x], back[int(q.used.x) + i.y]); }
        float2 e = float2(at.x / m.size.x * 2.0 - 1.0, 1.0 - at.y / m.size.y * 2.0); const bool moved = mv.a.w > 0.5;
        if (moved) { float3 k = mv.a.xyz + mv.b.xyz * e.x + mv.c.xyz * e.y; float2 there = k.xy / max(k.z, 0.1); float old = sm_near(far, there, q, m, to);
            // (a trunk that has come before the sea here since: from the far place alone it is never found. Along the line on which everything lies that this pixel can show, out to three metres off: the nearest thing that agrees with its own place)
            float best = 0.0; for (int i = 1; i <= 12; i++) { float x = 0.33 * (float(i) / 12.0) * (float(i) / 12.0); float3 r = k + mv.t.xyz * x; float n = sm_near(far, r.xy / max(r.z, 0.1), q, m, to), now = n * k.z / max(1.0 - n * mv.t.z, 0.2); if (n <= old * 1.15) continue;
                float3 r2 = k + mv.t.xyz * now; float n2 = sm_near(far, r2.xy / max(r2.z, 0.1), q, m, to); if (abs(n2 - n) < 0.12 * n && n > best) best = n; }
            old = max(old, best);
            float used = old;
            for (int i = 0; i < 4; i++) { if (i == 3 && old <= used * 1.25) break; used = old; float now = old * k.z / max(1.0 - old * mv.t.z, 0.2); float3 r = k + mv.t.xyz * now; there = r.xy / max(r.z, 0.1); old = sm_near(far, there, q, m, to); }          // (a fourth time where it came down on something nearer than was thought: what a trunk has just uncovered)
            // (sky or sea right beside something near: its last pixel is half the trunk's colour, and stayed behind as a thin dark hair where the trunk had been. One pixel further from it)
            if (old < 0.03) { float2 px = float2(2.0, 2.0) / (m.size.xy * (q.even.z > 0.5 ? q.even.xy : float2(1.0))) * 1.15, g = float2(0.0); const float lim = max(old * 2.5, 0.02);
                if (sm_near(far, there + float2(px.x, 0.0), q, m, to) > lim) g.x -= 1.0; if (sm_near(far, there - float2(px.x, 0.0), q, m, to) > lim) g.x += 1.0; if (sm_near(far, there + float2(0.0, px.y), q, m, to) > lim) g.y -= 1.0; if (sm_near(far, there - float2(0.0, px.y), q, m, to) > lim) g.y += 1.0;
                there += g * px; }
            e = there; at = (float2(e.x, -e.y) * 0.5 + 0.5) * m.size.xy; mine = sm_into(at, q, m, to); }
        float3 d = m.ahead.xyz + m.right.xyz * e.x + m.up.xyz * e.y; SMO o;
        float up = m.way.w, guess = clamp(max(max(-d.z / up, d.z / 7.0), length(d - m.ahead.xyz) / 9.0), 0.004, 0.30); float2 g = (mb_at(d + m.way.xyz * guess, m) - mb_at(d - m.way.xyz * guess, m)) * 0.5;
        float h = sm_near(far, e, q, m, to), h1 = max(sm_near(far, e + g * 0.45, q, m, to), sm_near(far, e - g * 0.45, q, m, to)), h2 = max(sm_near(far, e + g * 0.9, q, m, to), sm_near(far, e - g * 0.9, q, m, to)); h = min(max(h, max(h1 * 0.85, h2 * 0.55)), 0.35);
        float2 v = (mb_at(d - m.way.xyz * (h * 0.5), m) - mb_at(d + m.way.xyz * (h * 0.5), m)) * float2(0.5, -0.5) * m.size.xy; float len = length(v);          // (in the frame's pixels)
        half3 crisp = half3(0.0h); if (m.ahead.w > 0.001 && len < 4.0) { half3 mid = moved ? sm_cubic(pic, s, mine, q) : sm_read(pic, s, mine, q); crisp = (mid - sm_round(pic, s, mine, q)) * half(m.ahead.w * (1.0 - smoothstep(0.8, 4.0, len))); if (len < 0.8) { o.colour = half4(clamp(mid + crisp, 0.0h, 1.0h), 1.0h); return o; } }
        if (len < 0.8) { o.colour = half4(moved ? sm_cubic(pic, s, mine, q) : sm_read(pic, s, mine, q), 1.0h); return o; }
        if (len > m.size.z) { v *= m.size.z / len; len = m.size.z; }
        // (along the way in the small picture: bent where its columns change their width, so in two halves; as many looks as it has pixels to pass over there)
        float2 a = sm_into(at - v * 0.5, q, m, to) - mine, b = sm_into(at + v * 0.5, q, m, to) - mine; float small = length(b - a);
        int n = clamp(int(small / 7.0) + 3, 3, 12); float grain = fract(52.9829189 * fract(dot(floor(mine), float2(0.06711056, 0.00583715)))); half3 c = half3(0.0h);
        for (int i = 0; i < n; i++) { float t = (float(i) + grain) / float(n) * 2.0 - 1.0; c += sm_read(pic, s, mine + (t < 0.0 ? a * -t : b * t), q); }
        o.colour = half4(clamp(c / half(n) + crisp, 0.0h, 1.0h), 1.0h); return o;
    }
    // ---- The two done one after the other (25 December, evening). Until now a moved frame looked for its place in the old picture and smeared there: the old picture has a trunk's soft edge where the trunk was, not where it is, so its new edges were hard,
    // crowns fell apart into dots, and a dotted hair stood where each trunk and pole had been. Now sm_move makes the frame as it would have been drawn, with how near each pixel is in its alpha (its root: eight bits are plenty), and sm_smear2 smears that as it
    // does a drawn one. At five places of the road, straight ahead and swung round, 70 cm further on (worked out on the CPU): hairs and dots against a frame really drawn there on 2.4 % of the pixels instead of 5.2. -move-once: as before
    // (the nearest of the four pixels round a place, for the price of one look: a leaf thinner than the looks are apart is found)
    static inline float sm_most(float4 d) { float n = min(min(d.x, d.y), min(d.z, d.w)); n = (n - 0.2) * 1.25; return n > 0.9995 ? 0.0 : 1.0 - n; }
    static inline float2 sm_uv(float2 e, constant SMU &q, constant PMB &m, constant float *to) { return clamp(sm_into((float2(e.x, -e.y) * 0.5 + 0.5) * m.size.xy, q, m, to), float2(1.0), q.used.xy - 1.0) * q.used.zw; }
    static inline float sm_four(depth2d<float> far, sampler s, float2 e, constant SMU &q, constant PMB &m, constant float *to) { return sm_most(far.gather(s, sm_uv(e, q, m, to))) * m.size.w; }
    static inline float sm_four(texture2d<half> pic, sampler s, float2 e, constant SMU &q, constant PMB &m, constant float *to) { half4 a = pic.gather(s, sm_uv(e, q, m, to), int2(0), component::w); half h = max(max(a.x, a.y), max(a.z, a.w)); return float(h * h) * 0.35; }
    static inline float sm_at(depth2d<float> far, float2 p, constant SMU &q, constant PMB &m) { float d = (far.read(uint2(clamp(p, float2(0.0), q.used.xy - 1.0))) - 0.2) * 1.25; return d > 0.9995 ? 0.0 : (1.0 - d) * m.size.w; }
    // (the same curve a little keener, -0.75 for -0.5: a moved frame is a drawn one read between its pixels, and kept 94 % of its fine contrast in the middle of the frame and 89 to 92 on the road; so 97 and 93 to 96, at the sides, where all is smeared, 102 to 104)
    static inline half3 sm_keen(texture2d<half> pic, sampler s, float2 p, constant SMU &q) { float2 c = floor(p - 0.5) + 0.5, f = p - c; float2 w0 = f * (-0.75 + f * (1.5 - 0.75 * f)), w1 = 1.0 + f * f * (-2.25 + 1.25 * f), w2 = f * (0.75 + f * (1.5 - 1.25 * f)), w3 = f * f * (-0.75 + 0.75 * f), w12 = w1 + w2, m = c + w2 / w12;
        float a = w12.x * w0.y, b = w0.x * w12.y, e = w12.x * w12.y, g = w3.x * w12.y, h = w12.x * w3.y; float3 k = float3(sm_read(pic, s, float2(m.x, c.y - 1.0), q)) * a + float3(sm_read(pic, s, float2(c.x - 1.0, m.y), q)) * b + float3(sm_read(pic, s, m, q)) * e + float3(sm_read(pic, s, float2(c.x + 2.0, m.y), q)) * g + float3(sm_read(pic, s, float2(m.x, c.y + 2.0), q)) * h;
        return half3(clamp(k / (a + b + e + g + h), 0.0, 1.0)); }
    // How near the nearest thing is in each block of 32 x 32 of the old frame's pixels, and then in that block and the eight round it (27 December, the box): where nothing along a pixel's line is nearer than what the pixel shows,
    // the ten looks below cannot find anything, and are left out. The same picture to the last bit. Measured at night: no gain, so off unless -tiles
    struct SMT { float near [[color(0)]]; };
    fragment SMT sm_tile(PBF in [[stage_in]], constant SMU &q [[buffer(2)]], depth2d<float> far [[texture(0)]], sampler s [[sampler(0)]]) {
        const float2 from = floor(in.position.xy) * 32.0; float n = 1.0; for (int y = 0; y < 16; y++) for (int x = 0; x < 16; x++) { const float2 p = min(from + float2(x, y) * 2.0 + 1.0, q.used.xy - 1.0); const float4 d = far.gather(s, p * q.used.zw); n = min(n, min(min(d.x, d.y), min(d.z, d.w))); }
        n = (n - 0.2) * 1.25; SMT o; o.near = n > 0.9995 ? 0.0 : 1.0 - n; return o; }
    fragment SMT sm_wide(PBF in [[stage_in]], texture2d<float> t [[texture(0)]]) { const int2 p = int2(in.position.xy), most = int2(t.get_width(), t.get_height()) - 1; float n = 0.0; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) n = max(n, t.read(uint2(clamp(p + int2(x, y), int2(0), most))).r); SMT o; o.near = n; return o; }
    static inline float sm_about(texture2d<float> wide, float2 p, constant SMU &q, constant PMB &m) { return wide.read(uint2(clamp(p, float2(0.0), q.used.xy - 1.0) / 32.0)).r * m.size.w * 1.001; }
    // mv.b.w: 1 nothing smears, this is all there is (the mix's sharpness is given back here)
    fragment SMO sm_move(PBF in [[stage_in]], constant PMB &m [[buffer(1)]], constant SMU &q [[buffer(2)]], constant float *to [[buffer(3)]], constant float *back [[buffer(4)]], constant SMV &mv [[buffer(5)]], texture2d<half> pic [[texture(0)]], depth2d<float> far [[texture(1)]], texture2d<float> wide [[texture(2)]], sampler s [[sampler(0)]]) {
        float2 mine = in.position.xy, at = mine; if (q.even.z > 0.5) at = mine / q.even.xy; else { int2 i = int2(mine); at = float2(back[i.x], back[int(q.used.x) + i.y]); }
        float2 e = float2(at.x / m.size.x * 2.0 - 1.0, 1.0 - at.y / m.size.y * 2.0); float3 k = mv.a.xyz + mv.b.xyz * e.x + mv.c.xyz * e.y; const float3 t = mv.t.xyz; float2 there = k.xy / max(k.z, 0.1); float old = sm_near(far, there, q, m, to), best = 0.0, best2 = 0.0;
        #define SM_NOW(o) ((o) * k.z / max(1.0 - (o) * t.z, 0.2))
        if (dot(t, t) > 1e-8) {
            // (the nearest thing that agrees with its own place, along the line on which everything lies that this pixel can show, out to three metres off)
            const bool tiles = wide.get_width() > 1; bool look = !tiles;
            if (tiles) { const float3 r1 = k + t * 0.33; const float2 z = r1.xy / max(r1.z, 0.1), a = sm_into((float2(there.x, -there.y) * 0.5 + 0.5) * m.size.xy, q, m, to), b = sm_into((float2(z.x, -z.y) * 0.5 + 0.5) * m.size.xy, q, m, to); const float far2 = length(b - a);
                if (far2 > 150.0) look = true; else { const int c = int(far2 / 40.0) + 1; for (int i = 0; i <= c && !look; i++) look = sm_about(wide, mix(a, b, float(i) / float(c)), q, m) > old * 1.15; } }
            if (look) for (int i = 1; i <= 10; i++) { float x = 0.33 * (float(i) / 10.0) * (float(i) / 10.0); float3 r = k + t * x; float n = sm_four(far, s, r.xy / max(r.z, 0.1), q, m, to); if (n <= old * 1.15 || n <= best) continue;
                r = k + t * SM_NOW(n); float n2 = sm_near(far, r.xy / max(r.z, 0.1), q, m, to); if (abs(n2 - n) < 0.12 * n) { best = n; best2 = n2; } }
            // (it stays with what it found: once more by that thing's own depth, if it is still there)
            if (best > 0.0) { float3 r = k + t * SM_NOW(best2); there = r.xy / max(r.z, 0.1); old = sm_near(far, there, q, m, to); if (abs(old - best2) > 0.12 * best2) { r = k + t * SM_NOW(best); there = r.xy / max(r.z, 0.1); old = best2; } }
            else { float used = old; for (int i = 0; i < 4; i++) { if (i == 3 && old <= used * 1.25) break; used = old; float3 r = k + t * SM_NOW(old); there = r.xy / max(r.z, 0.1); old = sm_near(far, there, q, m, to); } }
        }
        mine = sm_into((float2(there.x, -there.y) * 0.5 + 0.5) * m.size.xy, q, m, to);
        // (sky or sea right beside something near is half the trunk's colour, up to three pixels wide where two pictures were laid over one another, and stayed behind as a hair where the trunk had been: that far away from it, in this picture's own pixels)
        if (old < 0.03 && (wide.get_width() < 2 || sm_about(wide, mine, q, m) > max(old * 2.5, 0.02))) { const float lim = max(old * 2.5, 0.02); float2 g = float2(0.0);
            if (max(sm_at(far, mine - float2(3.0, 0.0), q, m), sm_at(far, mine - float2(1.2, 0.0), q, m)) > lim) g.x += 3.0; if (max(sm_at(far, mine + float2(3.0, 0.0), q, m), sm_at(far, mine + float2(1.2, 0.0), q, m)) > lim) g.x -= 3.0;
            if (max(sm_at(far, mine - float2(0.0, 3.0), q, m), sm_at(far, mine - float2(0.0, 1.2), q, m)) > lim) g.y += 3.0; if (max(sm_at(far, mine + float2(0.0, 3.0), q, m), sm_at(far, mine + float2(0.0, 1.2), q, m)) > lim) g.y -= 3.0;
            if (any(g != 0.0) && sm_at(far, mine + g, q, m) <= lim) mine += g; }
        half3 c = sm_keen(pic, s, mine, q); if (mv.b.w > 0.5 && abs(m.ahead.w) > 0.001) c = clamp(c + (c - sm_round(pic, s, mine, q)) * half(m.ahead.w), 0.0h, 1.0h);
        SMO o; o.colour = half4(c, half(sqrt(clamp(SM_NOW(old), 0.0, 0.35) / 0.35))); return o;
    }
    // Along the way the pixel ran while the shutter was open: as many looks as it needs, and as many again, half a step beside them, where they were not alike (leaves before the sky, a trunk's edge: with one in seven pixels they were seen as dots). The looks lie to and fro by a quarter of their distance from pixel to pixel, not by all of it: against sixty looks
    // off by 0.9 of 255 instead of 2.7, by more than 6 on 0.24 % of the pixels instead of 3.7, for 10.5 looks a pixel instead of 7.7 (at 300 km/h, five places)
    static inline half3 sm_along(texture2d<half> pic, sampler s, float2 mine, float2 a, float2 b, float small, constant SMU &q) {
        int n = clamp(int(small / 7.0) + 3, 3, 12); float grain = 0.125 + 0.25 * fract(52.9829189 * fract(dot(floor(mine), float2(0.06711056, 0.00583715)))); half3 c = half3(0.0h); half lo = 9.0h, hi = 0.0h;
        for (int i = 0; i < n; i++) { float t = (float(i) + grain) / float(n) * 2.0 - 1.0; half3 x = sm_read(pic, s, mine + (t < 0.0 ? a * -t : b * t), q); c += x; lo = min(lo, x.g); hi = max(hi, x.g); }
        if (hi - lo < 0.08h) return c / half(n);
        grain += 0.5; for (int i = 0; i < n; i++) { float t = (float(i) + grain) / float(n) * 2.0 - 1.0; c += sm_read(pic, s, mine + (t < 0.0 ? a * -t : b * t), q); }
        return c / half(2 * n);
    }
    template <typename Near> static inline half3 sm_open(float2 mine, constant PMB &m, constant SMU &q, constant float *to, constant float *back, texture2d<half> pic, sampler s, Near near, thread half &took) {
        float2 at = mine; if (q.even.z > 0.5) at = mine / q.even.xy; else { int2 i = int2(mine); at = float2(back[i.x], back[int(q.used.x) + i.y]); }
        float2 e = float2(at.x / m.size.x * 2.0 - 1.0, 1.0 - at.y / m.size.y * 2.0); float3 d = m.ahead.xyz + m.right.xyz * e.x + m.up.xyz * e.y;
        float up = m.way.w, guess = clamp(max(max(-d.z / up, d.z / 7.0), length(d - m.ahead.xyz) / 9.0), 0.004, 0.30); float2 g = (mb_at(d + m.way.xyz * guess, m) - mb_at(d - m.way.xyz * guess, m)) * 0.5;
        float h = sm_four(near, s, e, q, m, to), h1 = max(sm_four(near, s, e + g * 0.45, q, m, to), sm_four(near, s, e - g * 0.45, q, m, to)), h2 = max(sm_four(near, s, e + g * 0.9, q, m, to), sm_four(near, s, e - g * 0.9, q, m, to)); h = min(max(h, max(h1 * 0.85, h2 * 0.55)), 0.35); took = half(sqrt(h / 0.35));
        float2 v = (mb_at(d - m.way.xyz * (h * 0.5), m) - mb_at(d + m.way.xyz * (h * 0.5), m)) * float2(0.5, -0.5) * m.size.xy; float len = length(v);          // (in the frame's pixels)
        half3 crisp = half3(0.0h); if (abs(m.ahead.w) > 0.001 && len < 4.0) { half3 mid = sm_read(pic, s, mine, q); crisp = (mid - sm_round(pic, s, mine, q)) * half(m.ahead.w * (1.0 - smoothstep(0.8, 4.0, len))); if (len < 0.8) return clamp(mid + crisp, 0.0h, 1.0h); }
        if (len < 0.8) return sm_read(pic, s, mine, q);
        if (len > m.size.z) { v *= m.size.z / len; len = m.size.z; }
        float2 a = sm_into(at - v * 0.5, q, m, to) - mine, b = sm_into(at + v * 0.5, q, m, to) - mine;          // (in two halves: bent where the small picture's columns change their width)
        return clamp(sm_along(pic, s, mine, a, b, length(b - a), q) + crisp, 0.0h, 1.0h);
    }
    fragment SMO sm_smear1(PBF in [[stage_in]], constant PMB &m [[buffer(1)]], constant SMU &q [[buffer(2)]], constant float *to [[buffer(3)]], constant float *back [[buffer(4)]], texture2d<half> pic [[texture(0)]], depth2d<float> far [[texture(1)]], sampler s [[sampler(0)]]) { SMO o; half n = 0.0h; const half3 c = sm_open(in.position.xy, m, q, to, back, pic, s, far, n); o.colour = half4(c, n); return o; }
    fragment SMO sm_smear2(PBF in [[stage_in]], constant PMB &m [[buffer(1)]], constant SMU &q [[buffer(2)]], constant float *to [[buffer(3)]], constant float *back [[buffer(4)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { SMO o; half n = 0.0h; const half3 c = sm_open(in.position.xy, m, q, to, back, pic, s, pic, n); o.colour = half4(c, n); return o; }
    // ---- One finished picture for up to four frames (27 December, 23:50, the box). A moved frame looked for every pixel's place in the drawn one and then smeared anew: 5 ms, as much as half a drawn frame, and only one frame was moved out of each drawn one. Now the drawn
    // frame's picture is smeared once and carried along, smear and all: sw_guide works out on a quarter of the pixels which thing of the old picture each place shows (how near it was there), sw_lay asks the four of them round a pixel, takes the nearest one that is really there, and
    // reads the finished picture once. The smear's alpha says how near the smear itself took a pixel for: a trunk's soft rim runs with the trunk. The scenery is drawn anew when the camera has come 0.7 m on, looks past the old picture's rim, or after the fourth frame. Only with -carry: for every second frame (-hold 2) up to a third less work and 120 frames a second for 40 to 80 seconds, but then the chip can fall into a clock at which every second frame is late (carryResting); without it a whole drive stays at 120. More frames out of one picture (-hold 3, 4) are less work still, but the chip answers uneven work with a clock so low that the dear frame comes late: 74 to 93 frames a second. -hold N
    // (28 December, 02:00: how near each pixel is, the smear's own rims with it, lies in a picture of its own (sm_smear3, sw_full), and once more on a quarter of the pixels, the nearest of four (sw_half): made once for each drawn picture, one look instead of two and four in every frame moved out of it)
    static inline float sw_at(texture2d<float> near, float2 p, constant SMU &q) { return near.read(uint2(clamp(p, float2(0.0), q.used.xy - 1.0))).r; }
    static inline float sw_near(texture2d<float> near, float2 e, constant SMU &q, constant PMB &m, constant float *to) { return sw_at(near, sm_into((float2(e.x, -e.y) * 0.5 + 0.5) * m.size.xy, q, m, to), q); }
    struct SWG { float near [[color(0)]]; };
    struct SM3 { half4 colour [[color(0)]]; float near [[color(1)]]; };
    fragment SM3 sm_smear3(PBF in [[stage_in]], constant PMB &m [[buffer(1)]], constant SMU &q [[buffer(2)]], constant float *to [[buffer(3)]], constant float *back [[buffer(4)]], texture2d<half> pic [[texture(0)]], depth2d<float> far [[texture(1)]], sampler s [[sampler(0)]]) {
        SM3 o; half n = 0.0h; const half3 c = sm_open(in.position.xy, m, q, to, back, pic, s, far, n); o.colour = half4(c, n); const float z = sm_at(far, in.position.xy, q, m), h = float(n) * float(n) * 0.35; o.near = h > z * 1.25 + 0.003 ? h : z; return o; }
    fragment SWG sw_full(PBF in [[stage_in]], constant PMB &m [[buffer(1)]], constant SMU &q [[buffer(2)]], depth2d<float> far [[texture(1)]]) { SWG o; o.near = sm_at(far, in.position.xy, q, m); return o; }
    fragment SWG sw_half(PBF in [[stage_in]], constant SMU &q [[buffer(2)]], texture2d<float> near [[texture(0)]]) { const float2 p = floor(in.position.xy) * 2.0; SWG o; o.near = max(max(sw_at(near, p, q), sw_at(near, p + float2(1.0, 0.0), q)), max(sw_at(near, p + float2(0.0, 1.0), q), sw_at(near, p + 1.0, q))); return o; }
    fragment SWG sw_guide(PBF in [[stage_in]], constant PMB &m [[buffer(1)]], constant SMU &q [[buffer(2)]], constant float *to [[buffer(3)]], constant float *back [[buffer(4)]], constant SMV &mv [[buffer(5)]], texture2d<float> near [[texture(0)]], texture2d<float> quarter [[texture(1)]]) {
        const float2 mine = min(in.position.xy * 2.0, q.used.xy - 1.0); float2 at = mine; if (q.even.z > 0.5) at = mine / q.even.xy; else { int2 i = int2(mine); at = float2(back[i.x], back[int(q.used.x) + i.y]); }
        const float2 e = float2(at.x / m.size.x * 2.0 - 1.0, 1.0 - at.y / m.size.y * 2.0); const float3 k = mv.a.xyz + mv.b.xyz * e.x + mv.c.xyz * e.y, t = mv.t.xyz; float old = sw_near(near, k.xy / max(k.z, 0.1), q, m, to), best = 0.0;
        if (dot(t, t) > 1e-8) {
            // (how far the line runs in the old picture: down the road a pixel or two, there is nothing to look for along it; a look for every four pixels, ten at most)
            const float3 r1 = k + t * 0.33; const float2 z0 = k.xy / max(k.z, 0.1), z1 = r1.xy / max(r1.z, 0.1); const float run = length((z1 - z0) * 0.5 * m.size.xy); const int looks = run < 1.2 ? 0 : clamp(int(run / 4.0) + 1, 2, 10);
            for (int i = 1; i <= looks; i++) { const float x = 0.33 * (float(i) / float(looks)) * (float(i) / float(looks)); float3 r = k + t * x; const float2 there = r.xy / max(r.z, 0.1);
                const float n = sw_at(quarter, sm_into((float2(there.x, -there.y) * 0.5 + 0.5) * m.size.xy, q, m, to) * 0.5, q); if (n <= old * 1.15 || n <= best) continue;
                r = k + t * SM_NOW(n); const float n2 = sw_near(near, r.xy / max(r.z, 0.1), q, m, to); if (abs(n2 - n) < 0.12 * n) best = n2; }
            if (best > 0.0) old = best;
            else { float used = old; for (int i = 0; i < 4; i++) { if (i == 3 && old <= used * 1.25) break; used = old; const float3 r = k + t * SM_NOW(old); old = sw_near(near, r.xy / max(r.z, 0.1), q, m, to); if (abs(old - used) <= 0.01 * used + 2e-5) break; }
                if (abs(old - used) > 0.12 * max(old, used)) old = min(old, used); }          // (to and fro between a trunk that stood here and what is behind it: it has gone, so what is behind it)
        }
        SWG o; o.near = old; return o; }
    fragment PBA sw_lay(PBF in [[stage_in]], constant PMB &m [[buffer(1)]], constant SMU &q [[buffer(2)]], constant float *to [[buffer(3)]], constant SMV &mv [[buffer(5)]], texture2d<half> pic [[texture(0)]], texture2d<float> near [[texture(1)]], texture2d<float> guide [[texture(2)]], sampler s [[sampler(0)]]) {
        const float2 p = in.position.xy, e = float2(p.x / m.size.x * 2.0 - 1.0, 1.0 - p.y / m.size.y * 2.0), size = 1.0 / float2(guide.get_width(), guide.get_height()), g0 = clamp(sm_into(p, q, m, to) * 0.5, float2(1.0), q.used.xy * 0.5 - 1.0);
        const float3 k = mv.a.xyz + mv.b.xyz * e.x + mv.c.xyz * e.y, t = mv.t.xyz; const float4 g = guide.gather(s, g0 * size); const float hi = max(max(g.x, g.y), max(g.z, g.w)), lo = min(min(g.x, g.y), min(g.z, g.w));
        #define SW_TO(n) (sm_into((float2((k.x + t.x * SM_NOW(n)), -(k.y + t.y * SM_NOW(n))) / max(k.z + t.z * SM_NOW(n), 0.1) * 0.5 + 0.5) * m.size.xy, q, m, to))
        float n = hi; float2 mine = SW_TO(n); float is = sw_at(near, mine, q); bool good = abs(is - n) < 0.12 * n + 0.0015;
        if (!good && hi - lo > 0.06 * hi + 0.001) for (int i = 0; i < 3 && !good; i++) { float4 u = select(float4(-1.0), g, g < n * 0.96); const float c = max(max(u.x, u.y), max(u.z, u.w)); if (c < 0.0) break; n = c; mine = SW_TO(n); is = sw_at(near, mine, q); good = abs(is - n) < 0.12 * n + 0.0015; }
        if (good) { if (abs(is - n) > 0.004 * n) mine = SW_TO(is); n = is; } else { n = lo; mine = SW_TO(n); }
        // (what is here now was hidden in the old picture, or lies under the soft rim of what stood before it: a dark double line ran beside every towel and leaf. Back along the way that thing has gone, until the old picture shows what is behind it)
        if (!good) { const float was = max(hi, sw_at(near, mine, q)); if (was > n * 1.2 + 0.0015) {
            const float2 gone = SW_TO(was) - sm_into(p, q, m, to); const float way = length(gone);
            if (way > 0.25) for (int j = 0; j < 6; j++) { const float2 w = clamp(mine + gone / way * (1.5 + (way + 5.0) * float(j) / 5.0), float2(0.0), q.used.xy - 1.0); if (sw_at(near, w, q) <= n * 1.3 + 0.002) { mine = w; break; } } } }
        // (sky or sea right beside something near: a trunk's half-coloured last pixels, as in sm_move; asked only where the guide has something near close by)
        if (n < 0.03) { const float lim = max(n * 2.5, 0.02); const float4 a = guide.gather(s, (g0 + float2(-1.7, -1.7)) * size), b = guide.gather(s, (g0 + float2(1.7, 1.7)) * size); if (max(max(max(a.x, a.y), max(a.z, a.w)), max(max(b.x, b.y), max(b.z, b.w))) > lim) { float2 w = float2(0.0);
            if (max(sw_at(near, mine - float2(3.0, 0.0), q), sw_at(near, mine - float2(1.2, 0.0), q)) > lim) w.x += 3.0; if (max(sw_at(near, mine + float2(3.0, 0.0), q), sw_at(near, mine + float2(1.2, 0.0), q)) > lim) w.x -= 3.0;
            if (max(sw_at(near, mine - float2(0.0, 3.0), q), sw_at(near, mine - float2(0.0, 1.2), q)) > lim) w.y += 3.0; if (max(sw_at(near, mine + float2(0.0, 3.0), q), sw_at(near, mine + float2(0.0, 1.2), q)) > lim) w.y -= 3.0;
            if (any(w != 0.0) && sw_at(near, mine + w, q) <= lim) mine += w; } }
        half3 c = sm_keen(pic, s, mine, q); if (mv.b.w > 0.5 && abs(m.ahead.w) > 0.001) c = clamp(c + (c - sm_round(pic, s, mine, q)) * half(m.ahead.w), 0.0h, 1.0h);
        PBA o; o.colour = float4(float3(lf_dark(c)), 1.0); return o; }
    fragment PBA sm_lay(PBF in [[stage_in]], constant PMB &m [[buffer(1)]], constant SMU &q [[buffer(2)]], constant float *to [[buffer(3)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        PBA o; float2 p = in.position.xy; if (q.even.z > 0.5) p *= q.even.xy; else { int2 i = int2(p); constant float *down = to + int(m.size.x) + 1; p = 0.5 * float2(to[i.x] + to[i.x + 1], down[i.y] + down[i.y + 1]); }
        // (looking round, the scenery is made with 66 to 100 of a hundred columns and rows, and was stretched over the screen by plain mixing: a seventh of its fine contrast was lost. By Catmull and Rom's curve it is kept, and the mix's sharpness is given back
        // from the same five looks. Only while nothing smears: it goes over into plain mixing as the shutter opens. even.z: 1 and how much of it. -lay-plain: as before)
        if (q.even.z > 1.01) { float2 z = floor(p - 0.5) + 0.5, f = p - z, w0 = f * (-0.5 + f * (1.0 - 0.5 * f)), w1 = 1.0 + f * f * (-2.5 + 1.5 * f), w2 = f * (0.5 + f * (2.0 - 1.5 * f)), w3 = f * f * (-0.5 + 0.5 * f), both = w1 + w2, at = z + w2 / both;
            half3 A = sm_read(pic, s, float2(at.x, z.y - 1.0), q), B = sm_read(pic, s, float2(z.x - 1.0, at.y), q), E = sm_read(pic, s, at, q), G = sm_read(pic, s, float2(z.x + 2.0, at.y), q), K = sm_read(pic, s, float2(at.x, z.y + 2.0), q);
            float a = both.x * w0.y, b = w0.x * both.y, e = both.x * both.y, g = w3.x * both.y, k = both.x * w3.y; half3 c = (A * half(a) + B * half(b) + E * half(e) + G * half(g) + K * half(k)) / half(a + b + e + g + k); if (q.even.z < 1.99) c = mix(sm_read(pic, s, p, q), c, half(q.even.z - 1.0));
            if (q.even.w > 0.5) c += (E - (A + B + G + K) * 0.25h) * half(m.ahead.w); o.colour = float4(float3(lf_dark(clamp(c, 0.0h, 1.0h))), 1.0); return o; }
        half3 c = sm_read(pic, s, p, q); if (q.even.w > 0.5 && abs(m.ahead.w) > 0.001) c = clamp(c + (c - sm_round(pic, s, p, q)) * half(m.ahead.w), 0.0h, 1.0h); o.colour = float4(float3(lf_dark(c)), 1.0); return o; }
    // ---- The same pieces, a small shader for each kind of them (24 December). pf_rim: the piece touches the picture's rim, where the trust falls
    // off; pf_alone: nothing of the other view is under it yet (or it is to go): its colour is cleared, so the piece hides all that is behind it.
    constant bool pf_rim [[function_constant(0)]];
    constant bool pf_alone [[function_constant(1)]];
    constant bool pf_soft [[function_constant(2)]];          // the view ahead: the picture is finer than the screen there, so it is read twice, as wide as a screen pixel covers of it
    constant bool pf_over [[function_constant(3)]];          // -pb-back-over: what lies behind is laid over by its depth alone, as before
    static inline float2 pf_wide(float2 uv, constant PBU &u) { float2 e = fwidth(uv), one = 1.0 / u.size.xy; return max(e - one, 0.0) * 0.75 + one * 0.18; }
    struct PF0 { float4 position [[position]]; float2 uv; half gain; half cloud; };
    struct PF1 { float4 position [[position]]; float2 uv; half trust [[flat]]; half wet [[flat]]; };
    struct PF2 { float4 position [[position]]; float2 uv; float4 box [[flat]]; half side [[flat]]; half gain; half cloud; half wet [[flat]]; };
    struct PF3 { float4 position [[position]]; float2 uv; float4 sea; };
    // The road's sheen, ln: how much brighter it is than straight from above, seen along d under this sun (fitted to 73,000 places of road that two views
    // show, in eleven pairs of views with the road heading 87 to 109 degrees; on stretches left out of the fit 4 % of difference became 1.5 %)
    static inline float pf_sheen(float3 d) {
        const float3 sun = float3(-0.37489, 0.55580, 0.74198); float g = 1.0 - clamp(-d.z, 0.0, 1.0), n = clamp(normalize(sun - d).z, 0.0, 1.0), s = dot(d, sun);
        float g2 = g * g, n4 = n * n; n4 *= n4; float n16 = n4 * n4; n16 *= n16; float n64 = n16 * n16; n64 *= n64;
        return 0.4523 * g2 - 0.2659 * g2 * g2 * g + 0.1771 * n4 + 0.3415 * n16 - 0.0947 * n64 - 0.1492 * s + 0.4567 * s * s + 0.9262 * s * s * s;
    }
    // ... and seen in every direction, for the pictures right round the car (fitted to 117,000 pairs of the same place of road in two of them, playback/README.md:
    // on places left out of the fit 5.2 % of difference in the middle became 1.3 %; the one above, made for looking down the road, makes it 6.9 % there)
    static inline float rg_sheen(float3 d) {
        const float3 sun = float3(-0.37489, 0.55580, 0.74198); float g = 1.0 - clamp(-d.z, 0.0, 1.0), n = clamp(normalize(sun - d).z, 0.0, 1.0), s = dot(d, sun);
        float g2 = g * g, n2 = n * n, n4 = n2 * n2, n8 = n4 * n4, n16 = n8 * n8, n32 = n16 * n16, n64 = n32 * n32, s2 = s * s;
        float a = 0.1425 * g + 0.0265 * g2 - 0.0111 * g2 * g2 * g + 0.2953 * n8 + 0.0431 * n32 - 0.0248 * n64 * n64;
        float b = 0.0277 * s + 0.2125 * s2 + 0.3071 * s2 * s + 0.1069 * s2 * s2 + 0.0215 * s * g;
        return a + b + 0.0594 * d.x - 0.1002 * d.y - 0.0033 * d.x * d.x + 0.0023 * d.x * d.y - 0.0936 * d.x * g + 0.1304 * d.y * g;
    }
    static inline half pf_gain(float2 uv, float h, constant PBU &u) {
        if (u.eye.w < 0.5 || h < 0.03) return 1.0h;
        float3 dir = u.forward.xyz + u.right.xyz * ((uv.x * 2.0 - 1.0) * u.size.z) - u.up.xyz * ((uv.y * 2.0 - 1.0) * u.size.w), at = u.pos.xyz / 39.3700787 + dir / h;
        float w = (1.0 - smoothstep(0.35, 0.6, abs(at.z - u.r.y))) * smoothstep(0.03, 0.06, h); if (w <= 0.0) return 1.0h;
        float3 now = normalize(at - u.eye.xyz), then = normalize(dir);
        float e = pf_sheen(now) - pf_sheen(then); if (u.eye.w > 1.001) e = mix(e, rg_sheen(now) - rg_sheen(then), min(u.eye.w - 1.0, 1.0));          // (1 to 2: a frame of the ring, the further the camera is swung)
        return half(clamp(exp(e * w), 0.7, 1.4));
    }
    // The wind as it blows on a coast (24 December, evening; -wind-noon: one direction for everything, three centimetres at a palm's crown). at: a place (metres), z: over the road, t: seconds.
    // Its direction veers by some 45 degrees either way over a minute or so and is not the same everywhere; gusts travel with it as fronts, with lulls between them. Every plant answers in its
    // own way: how stiff it is, how it sways across the wind, and when, changes from place to place (three rhythms that never change, weighed differently: so that it stays one
    // smooth field however long it blows, and nothing tears). High crowns swing slowly and far, bushes quickly and little, single leaves flutter.
    // (24 December, 21:10: twice as far at the crowns, a palm's fronds bend each by themselves; the rhythms change more slowly from place to place, so that the pieces of one crown go together and nothing opens between them)
    static inline float3 pw_wind(float3 at, float z, float t) {
        float turn = 0.64 + 0.50 * sin(0.105 * t + 0.011 * at.x + 0.007 * at.y) + 0.30 * sin(0.231 * t - 0.019 * at.x + 0.013 * at.y + 2.1); float2 w = float2(cos(turn), sin(turn)), side = float2(-w.y, w.x);
        float a = dot(at.xy, float2(0.8, 0.6)), b = dot(at.xy, float2(-0.6, 0.8));
        float front = 0.46 + 0.30 * sin(0.71 * t - 0.098 * a + 0.03 * b) + 0.22 * sin(1.33 * t - 0.181 * a - 0.05 * b + 1.7) + 0.20 * sin(0.23 * t - 0.02 * a + 4.0); float gust = clamp(front, 0.05, 1.15); gust = 0.24 + gust * gust * (2.4 - 1.3 * gust);          // (squalls run through the trees along the road; between them it nearly rests)
        float own = sin(0.21 * at.x + 1.2 * sin(0.17 * at.y + 1.0)), own2 = sin(0.19 * at.y - 1.1 * sin(0.16 * at.x + 2.0)), shift = 1.7 * own + 1.3 * own2;          // (this plant's own ways)
        float high = clamp(z / 6.5, 0.0, 1.35), soft = 0.75 + 0.25 * own;
        float swing = (0.55 + 0.25 * own) * sin(1.75 * t + shift) + (0.40 - 0.2 * own2) * sin(2.9 * t + 1.7 * shift + 0.6) + 0.22 * sin(4.7 * t - shift + 2.2);
        float cross = 0.6 * sin(2.2 * t + 1.3 * shift + 1.1) + 0.4 * sin(3.6 * t - 0.8 * shift);
        float2 crown = (w * (0.34 + 0.40 * swing) + side * 0.24 * cross) * (gust * high * high * soft);
        float low = clamp(z / 1.3, 0.0, 1.0) * (1.0 - 0.45 * clamp((z - 2.0) / 4.0, 0.0, 1.0)), q = 2.4 * own2 + 0.8 * at.x - 0.65 * at.y;          // (bushes, ferns, banana leaves)
        float2 bush = (w * (0.55 + 0.75 * sin(4.3 * t + q) + 0.40 * sin(6.9 * t - 0.7 * q + 0.8)) + side * 0.55 * sin(5.2 * t + 0.6 * q + 2.0)) * (0.085 * gust * low * (1.25 - 0.45 * own));
        float lift = min(1.0, max(z, 0.0) / 0.5), f = dot(at, float3(2.7, 2.2, 3.1)), p = dot(at, float3(0.9, -0.7, 0.8));
        float3 leaf = float3(sin(9.1 * t + f), 0.7 * cos(7.7 * t + 0.9 * f + 0.6), 0.8 * sin(10.6 * t - 0.8 * f + 1.1)) * (0.016 * lift * gust * (0.5 + 0.5 * sin(1.3 * t + 0.6 * at.x - 0.4 * at.y)) + 0.0010 * lift);
        float3 frond = float3(sin(3.9 * t + p), 0.8 * sin(4.4 * t - 0.9 * p + 1.0), sin(4.9 * t + 1.1 * p + 2.0)) * (0.05 * gust * high);
        return float3(crown + bush, -dot(crown, crown) * 0.45 + 0.012 * gust * low * sin(3.4 * t + q + 1.0)) + leaf + frond;
    }
    // The breath that is left of it (Andrew, 25 December, 09:41: "a really soft wind, at the edges of the plants"): stems and bushes stand, only what is thin and stands free stirs, by a centimetre, a palm's tips high up by two or three, slowly
    static inline float3 pw_soft(float3 at, float z, float t) {
        float g = 0.55 + 0.45 * sin(0.31 * t - 0.050 * at.x - 0.037 * at.y) * sin(0.17 * t + 0.021 * at.y + 1.3), lift = clamp((z - 0.25) / 1.5, 0.0, 1.0), high = clamp((z - 3.0) / 5.0, 0.0, 1.0), f = dot(at, float3(1.9, 1.6, 2.3)), p = dot(at, float3(0.5, -0.4, 0.3));
        return float3(sin(2.3 * t + f), 0.7 * cos(1.9 * t + 0.9 * f + 0.6), 0.8 * sin(2.7 * t - 0.8 * f + 1.1)) * (0.010 * lift * (0.4 + 0.6 * g)) + float3(0.8 * sin(1.1 * t + p), 0.6 * sin(0.9 * t - 1.1 * p), 0.5 * sin(1.3 * t + 0.7 * p)) * (0.022 * high * g);
    }
    // clip: the corner in the picture (pixels from its middle), 1/depth, 1 -> the screen; everything in pb_vert is linear in these
    static inline float4 pf_at(const device PBQ &q, uint vid, constant PBU &u, bool wind, thread float2 &uv, thread float &h) {
        uint c = vid & 3; float s = float(q.at.z), g = u.p.x;
        float2 o = float2((c == 1 || c == 2) ? s + g : -g, c >= 2 ? s + g : -g), px = float2(q.at.xy) + o;
        h = max(q.w.x + q.w.y * (o.x - s * 0.5) + q.w.z * (o.y - s * 0.5), 0.0); uv = px / u.size.xy;
        float4 p = u.clip * float4(px - 0.5 * u.size.xy, h, 1.0);
        if (wind && (q.at.w >> 3) == 1 && h > 2e-3) {
            float3 dir = u.forward.xyz + u.right.xyz * ((uv.x * 2.0 - 1.0) * u.size.z) - u.up.xyz * ((uv.y * 2.0 - 1.0) * u.size.w);
            float3 at = u.pos.xyz / 39.3700787 + dir / h; float t = u.r.x;
            float a = dot(at.xy, float2(0.8, 0.6)), gust = clamp(0.5 + 0.28 * sin(0.42 * t - 0.045 * a) + 0.22 * sin(0.97 * t - 0.021 * a + 1.7), 0.0, 1.0);
            float up = clamp((at.z - u.r.y) / 7.0, 0.0, 1.25), ph = t * 1.25 + dot(at.xy, float2(0.31, 0.22));
            float bend = up * up * (0.030 + 0.075 * gust * (0.6 + 0.4 * sin(ph))), q1 = t * 2.9 * u.q.w + dot(at, float3(1.9, 1.5, 2.1)), lift = min(1.0, max(at.z - u.r.y, 0.0) / 1.2);
            float3 move = (float3(float2(0.8, 0.6) * bend * u.q.y, 0.0) + float3(sin(q1), 0.7 * cos(q1 * 0.83 + 0.6), 0.6 * sin(q1 * 1.21 + 1.1)) * (0.004 + 0.011 * gust) * lift * u.q.z) * u.r.z;          // q: how far the crowns lean, how far leaves tremble, how fast; r.z: how much wind there is now
            if (u.q.y > 1.5) move = (u.q.y > 2.5 ? pw_soft(at, at.z - u.r.y, t) : pw_wind(at, at.z - u.r.y, t)) * u.r.z;
            float4 m = u.vp * float4(move * (39.3700787 * h), 0.0); p += float4(m.xy, (u.p.y + u.p.z) * m.w, m.w);
        }
        return p;
    }
    // A branch that hangs over the road, as it passes the lens: its pieces were taken from three metres off, here they would be torn sheets across the frame.
    // What stands more than a metre over the road and nearer than forward.w metres before the camera is left out (rails and signs never come so near)
    static inline float4 pf_open(float4 p, const device PBQ &q, constant PBU &u) {
        float s = float(q.at.z), h = q.w.x + (abs(q.w.y) + abs(q.w.z)) * s * 0.5; if (u.forward.w <= 0.0 || h < 0.09) return p;
        float2 m = float2(q.at.xy) + s * 0.5 - 0.5 * u.size.xy; float w = (u.clip * float4(m, h, 1.0)).w; if (w > u.forward.w * 39.3700787 * h) return p;
        float2 e = m / u.size.xy * 2.0; float up = u.pos.z / 39.3700787 + (u.forward.z + u.right.z * e.x * u.size.z - u.up.z * e.y * u.size.w) / h - u.r.y; return up > 1.0 ? float4(0.0, 0.0, -1.0, 1.0) : p; }
    // Water lies level: a piece of the sea stands where the ray through each of its corners meets the sea, not at the rough depth it was cut to. From the far lane, four metres beside the pictures' line, the pieces stood
    // apart like torn paper (24 December, 21:50). What is more than half a metre out of the water near by (beach, rocks, boats) keeps its own depth
    static inline float4 pf_level(float4 p, const device PBQ &q, uint vid, constant PBU &u, float2 uv, thread float &h) {
        float3 dir = u.forward.xyz + u.right.xyz * ((uv.x * 2.0 - 1.0) * u.size.z) - u.up.xyz * ((uv.y * 2.0 - 1.0) * u.size.w); float at = -dir.z / max(u.pos.z / 39.3700787 - 0.1, 0.5);
        if (at <= 0.0) { if (h > 1.5e-3) return p; at = 0.0; }
        float mid = max(q.w.x, 1e-6), s = float(q.at.z); float2 cm = (float2(q.at.xy) + 0.5 * s) / u.size.xy; float level = -(u.forward.z + u.right.z * ((cm.x * 2.0 - 1.0) * u.size.z) - u.up.z * ((cm.y * 2.0 - 1.0) * u.size.w)) / max(u.pos.z / 39.3700787 - 0.1, 0.5);
        float off = abs(mid / max(level, 1e-6) - 1.0), w = level < 6e-3 ? 1.0 - smoothstep(0.35, 0.60, off) : 1.0 - smoothstep(0.05, 0.10, off); if (level < 1.5e-3) w = mid < 3e-3 ? 1.0 : 0.0; if (w <= 0.0) return p;
        uint c = vid & 3; float g = u.p.x; float2 o = float2((c == 1 || c == 2) ? s + g : -g, c >= 2 ? s + g : -g); h = mix(h, at, w); return u.clip * float4(float2(q.at.xy) + o - 0.5 * u.size.xy, h, 1.0); }
    vertex PF0 pf_still(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], const device PBQ *quads [[buffer(0)]]) { PF0 r; float2 uv; float h; r.position = pf_open(pf_at(quads[vid >> 2], vid, u, false, uv, h), quads[vid >> 2], u); r.uv = uv; r.gain = (quads[vid >> 2].at.w >> 3) == 4 ? -1.0h : pf_gain(uv, h, u); r.cloud = cl_at(uv, h, u); return r; }          // (under nought: a veil, sh_plain_f)
    vertex PF0 pf_wind(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], const device PBQ *quads [[buffer(0)]]) { PF0 r; float2 uv; float h; r.position = pf_open(pf_at(quads[vid >> 2], vid, u, true, uv, h), quads[vid >> 2], u); r.uv = uv; r.gain = 1.0h; r.cloud = cl_at(uv, h, u); return r; }
    // (u.up.w: what a picture guesses behind something lies three hundredths deeper than the sea's level, so that water it does see is never hidden by a guess at the same place)
    static inline PF1 pf_backs(const device PBQ &q, uint vid, constant PBU &u) {
        PF1 r; float2 uv; float h; r.position = pf_at(q, vid, u, true, uv, h); if ((q.at.w >> 3) == 2) { r.position = pf_level(r.position, q, vid, u, uv, h); r.position.z += 0.03 * u.up.w * u.p.z * u.p.w * h; } r.uv = uv; uint k = q.at.w & 7; r.trust = k == 3 ? 0.004h : (k == 4 ? 0.0005h : 1.0h); r.wet = (q.at.w >> 3) == 2 ? 1.0h : 0.0h; return r; }
    vertex PF1 pf_back(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], const device PBQ *quads [[buffer(0)]]) { return pf_backs(quads[vid >> 2], vid, u); }
    // (the same, 64 times as far off in the depth test: whatever this picture sees in front hides it before it is shaded; sh_far_f takes the 64 out again)
    vertex PF1 pf_farback(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], const device PBQ *quads [[buffer(0)]]) { PF1 r = pf_backs(quads[vid >> 2], vid, u); r.position.z = r.position.w - (r.position.w - r.position.z) * 0.015625; return r; }
    static inline PF2 pf_edge(const device PBQ &q, uint vid, constant PBU &u, bool wind) {
        PF2 r; float2 uv; float h; bool wet = (q.at.w >> 3) == 2; float4 at = pf_at(q, vid, u, wind, uv, h); if (wet) at = pf_level(at, q, vid, u, uv, h); r.position = pf_open(at, q, u); r.uv = uv; r.gain = wind ? 1.0h : pf_gain(uv, h, u); r.cloud = cl_at(uv, h, u); r.wet = (q.at.w >> 3) == 2 ? 1.0h : 0.0h; r.side = (q.at.w & 7) == 1 ? 1.0h : -1.0h;
        r.box = float4(float2(q.at.xy) + 0.5, float2(q.at.xy) + float(q.at.z) - 0.5) / u.size.xyxy; return r; }
    vertex PF2 pf_cut(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], const device PBQ *quads [[buffer(0)]]) { return pf_edge(quads[vid >> 2], vid, u, false); }
    vertex PF2 pf_cutwind(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], const device PBQ *quads [[buffer(0)]]) { return pf_edge(quads[vid >> 2], vid, u, true); }
    static inline PF3 pf_seas(const device PBQ &q, uint vid, constant PBU &u) {
        PF3 r; float2 uv; float h; r.position = pf_level(pf_at(q, vid, u, false, uv, h), q, vid, u, uv, h); r.uv = uv; r.sea = float4(0.0);
        { float3 dir = u.forward.xyz + u.right.xyz * ((uv.x * 2.0 - 1.0) * u.size.z) - u.up.xyz * ((uv.y * 2.0 - 1.0) * u.size.w); r.sea = float4(u.pos.xy / 39.3700787 + dir.xy / max(h, 1e-5), h, 1.0); }
        return r; }
    vertex PF3 pf_sea(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], const device PBQ *quads [[buffer(0)]]) { return pf_seas(quads[vid >> 2], vid, u); }
    struct PFO { half4 a [[color(0)]]; half4 b [[color(1)]]; };          // (the pipeline's masks say which of the two is written)
    static inline PFO pf_out(half3 c, half t) { PFO o; o.a = half4(c, t); o.b = pf_alone ? half4(0.0h) : o.a; return o; }
    // (white paint is dull from every side: the sheen is the asphalt's alone)
    static inline half3 pf_road(half3 c, half gain) { return c * mix(gain, 1.0h, smoothstep(0.50h, 0.80h, c.g)); }
    static inline PFO pf_plain_c(PF0 in, constant PBU &u, texture2d<half> pic, sampler s) {
        half t = 1.0h; if (pf_rim) t = half(sqrt(pb_rim(in.uv)));
        if (pf_soft) { float2 r = pf_wide(in.uv, u); return pf_out(cl_on(pf_road((pic.sample(s, in.uv - r).rgb + pic.sample(s, in.uv + r).rgb) * 0.5h, in.gain), in.cloud), t); }
        return pf_out(cl_on(pf_road(pic.sample(s, in.uv).rgb, in.gain), in.cloud), t); }
    fragment PFO pf_plain_f(PF0 in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { return pf_plain_c(in, u, pic, s); }
    // (what lies behind never goes over what the same view sees in front: laid on by its rough depth it did, on 8 pixels in 100: stubs of white line on the
    // road, grey blots between far palms. For what lies behind, pf_soft says that it goes into the view behind's colour)
    fragment PFO pf_back_f(PF1 in [[stage_in]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { if (!pf_over && (pf_soft ? da.a : db.a) > 0.3h) discard_fragment(); float t = in.trust; if (pf_rim) t *= pb_rim(in.uv); return pf_out(pic.sample(s, in.uv).rgb, half(sqrt(t))); }
    static inline PFO pf_cut_c(PF2 in, constant PBU &u, texture2d<half> pic, sampler s) {
        float2 r = float2(0.0); if (pf_soft) r = pf_wide(in.uv, u);
        half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); if ((c.a - half(u.q.x)) * in.side < 0.0h) discard_fragment();          // (q.x: a half; in a soft pack a fiftieth, for all that is covered at all belongs to the nearer half)
        if (pf_soft) {          // (each of the two samples only where it shows the same half: else threads of the other's colour stay along its old outline)
            half4 p = pic.sample(s, clamp(in.uv - r, in.box.xy, in.box.zw)), q = pic.sample(s, clamp(in.uv + r, in.box.xy, in.box.zw)); half lim = half(u.q.x);
            if ((p.a - lim) * in.side < 0.0h) p = c; if ((q.a - lim) * in.side < 0.0h) q = c; c.rgb = (p.rgb + q.rgb) * 0.5h; }
        half t = 1.0h; if (pf_rim) t = half(sqrt(pb_rim(in.uv))); return pf_out(in.wet > 0.5h ? pb_sea(in.uv, float4(1.0), u, pic, s) : cl_on(pf_road(c.rgb, in.gain), in.cloud), t); }
    fragment PFO pf_cut_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { return pf_cut_c(in, u, pic, s); }
    // The pictures' own water stood right behind the palms, where the sand is now: their outlines kept two points of its pale blue. Below the horizon, within two points of an outline, what is as blue as only that water is counts as not covered.
    // (inside a thing nothing is touched: a blue boat stays blue)
    static inline half pf_dry(half3 c, half all, float2 uv, float4 box, constant PBU &u, texture2d<half> pic, sampler s) {
        const half blue = min(c.g, c.b) - c.r; if (blue < 0.03h) return 1.0h;
        if (u.forward.z + u.right.z * ((uv.x * 2.0 - 1.0) * u.size.z) - u.up.z * ((uv.y * 2.0 - 1.0) * u.size.w) > -0.002) return 1.0h;
        half least = all; const float2 r = 2.2 / u.size.xy;
        for (int k = 0; k < 4; k++) least = min(least, pic.sample(s, clamp(uv + float2((k & 1) ? r.x : -r.x, (k & 2) ? r.y : -r.y), box.xy, box.zw), level(0.0)).a);
        return 1.0h - smoothstep(0.03h, 0.09h, blue) * smoothstep(0.18h, 0.30h, dot(c, half3(0.3h, 0.6h, 0.1h))) * (1.0h - smoothstep(0.60h, 0.95h, least)); }
    // The nearer half of a square with an edge in it, laid over what this view has already there by how much of each pixel it covers
    static inline PFO pf_edge_c(PF2 in, constant PBU &u, half4 da, half4 db, texture2d<half> pic, sampler s, thread half &e) {
        half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); e = clamp((c.a - 0.06h) * 1.13636h, 0.0h, 1.0h); if (e < 0.03h) discard_fragment();
        float2 pixel = 0.5 / u.size.xy, low = in.box.xy - pixel, high = in.box.zw + pixel;          // (outside its own square only what covers wholly: two pieces side by side must not lay the same thin pixel on twice)
        if (e < 0.9h && (in.uv.x < low.x || in.uv.y < low.y || in.uv.x >= high.x || in.uv.y >= high.y)) discard_fragment();
        #if !defined(BEACH_OLD) && !defined(EDGE_WATER)
        // (a square on the sea's level with a blade or a leaf's edge in it comes after the live beach, and laid the pictures' old water over the new sand again: pale blue patches between the poles, on two fifths of what was water there. 26 December, 06:50. The blade stays)
        if (in.wet > 0.5h && u.up.w > 0.0) { half l = dot(c.rgb, half3(0.3h, 0.6h, 0.1h)); e *= 1.0h - smoothstep(0.26h, 0.38h, l) * smoothstep(-0.04h, 0.0h, c.b - c.r); if (e < 0.03h) discard_fragment(); }
        #endif
        if (pf_soft) {
            float2 r = pf_wide(in.uv, u); half4 p = pic.sample(s, clamp(in.uv - r, in.box.xy, in.box.zw)), q = pic.sample(s, clamp(in.uv + r, in.box.xy, in.box.zw));
            if (p.a < c.a * 0.6h) p = c; if (q.a < c.a * 0.6h) q = c; c.rgb = (p.rgb + q.rgb) * 0.5h; }
        #if !defined(FRINGE_OLD)
        if (in.wet < 0.5h) { e *= pf_dry(c.rgb, c.a, in.uv, in.box, u, pic, s); if (e < 0.03h) discard_fragment(); }
        #endif
        half t = 1.0h; if (pf_rim) t = half(sqrt(pb_rim(in.uv))); half4 on = half4(cl_on(pf_road(c.rgb, in.gain), in.wet > 0.5h && u.up.w > 0.0 ? 0.0h : in.cloud), t);          // (water: its clouds' shadows are ws_frag's, as in sh_edge_f; the water's other pieces have none of their own either)
        PFO o; o.a = mix(da, on, e); o.b = pf_alone ? db * (1.0h - e) : mix(db, on, e); return o;
    }
    fragment PFO pf_edge_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { half e; return pf_edge_c(in, u, da, db, pic, s, e); }
    fragment PFO pf_sea_f(PF3 in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        PBV w; w.uv = in.uv; w.sea = in.sea; half t = 1.0h; if (pf_rim) t = half(sqrt(pb_rim(in.uv))); return pf_out(pb_sea(w.uv, w.sea, u, pic, s), t); }
    // The view behind, where it shows a thing that stands outside the picture ahead (26 December): a hut, a sign, a bush beside the road, metres before that picture was taken. That picture has only the hills behind it there, and was as sure of them
    // as of anything: the thing went to glass within every three metres and was whole again as the pair changed, 28 times a second at 300 km/h (Andrew: 'I can still see the assets loading while I drive'). So: the picture ahead counts there only as
    // much as it does at the place where that thing would lie in it, nothing outside its rim. h: the thing's 1/depth from the view behind, out of the depth test's own number (scene: z = 1 - over * near * h / w; position.w is 1/w)
    static inline half4 pk_keep(half4 db, float4 at, float2 uv, constant PBU &u, constant float4x4 &frame) {
        float h = max(1.0 - at.z, 0.0) / max(u.p.z * u.p.w * at.w, 1e-9); float4 q = frame * float4((uv - 0.5) * u.size.xy, h, 1.0); if (q.w <= 0.0) return half4(db.rgb, min(db.a, 0.045h));
        float x = 0.5 - 0.5 * abs(q.x) / q.w, y = 0.5 - 0.5 * q.y / q.w; return half4(db.rgb, min(db.a, half(sqrt(max(smoothstep(0.0, 0.09, x) * smoothstep(0.0, 0.09, y), 0.002))))); }
    fragment PFO pk_plain_f(PF0 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4x4 &frame [[buffer(2)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { PFO o = pf_plain_c(in, u, pic, s); o.b = pk_keep(db, in.position, in.uv, u, frame); return o; }
    fragment PFO pk_cut_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4x4 &frame [[buffer(2)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { PFO o = pf_cut_c(in, u, pic, s); o.b = pk_keep(db, in.position, in.uv, u, frame); return o; }
    fragment PFO pk_edge_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4x4 &frame [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { half e; PFO o = pf_edge_c(in, u, da, db, pic, s, e); half4 k = pk_keep(db, in.position, in.uv, u, frame); o.b = half4(db.rgb, mix(db.a, k.a, e)); return o; }
    // Two pictures do not see everything: 9 % of the frame's upper left was a guess in both (behind poles and trunks: leaves' tips hung there in the air, Andrew, 26 December: "in the left side I can see a lot of glitches, glitchy images, like trees").
    // The picture before them and the one after them see two thirds of that. Where both only guess, what those two see for certain far off goes in (above the horizon: below it lies the live sea). -no-third: as before
    static inline PFO pt_put(PF2 in, constant PBU &u, half3 c) { PFO o; o.a = half4(cl_on(c, in.cloud), 0.6h); o.b = o.a; return o; }
    static inline bool pt_not(PF2 in, constant PBU &u, half4 da, half4 db) { return da.a > 0.3h || db.a > 0.3h || (pf_rim && pb_rim(in.uv) < 0.3) || u.forward.z + u.right.z * ((in.uv.x * 2.0 - 1.0) * u.size.z) - u.up.z * ((in.uv.y * 2.0 - 1.0) * u.size.w) < -0.0012; }
    fragment PFO pt_plain_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { if (pt_not(in, u, da, db)) discard_fragment(); return pt_put(in, u, pic.sample(s, in.uv).rgb); }
    fragment PFO pt_cut_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { if (pt_not(in, u, da, db)) discard_fragment();
        half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); if ((c.a - half(u.q.x)) * in.side < 0.0h) discard_fragment(); return pt_put(in, u, c.rgb); }
    // One picture sees a trunk, the other the sky past it, and both are right: from where that one was taken a pole stood before the trunk. The mean of the two was a trunk of glass. The world stands still, so what is clearly nearer is there: the other picture's
    // say is brought down there (its alpha), over the first or last third of the way between the two. m.x: how much; m.y: 1: the view ahead gives way, 0: the view behind. -no-nearer: as before
    static inline PFO pn_put(half4 da, half4 db, half3 own, half e, float2 uv, constant float2 &m) { half k = half(m.x) * e;
        // (a wire's square has a light rim of the sky it was cut from: taken for the wire it drew a white line along it. What stands before the sky or the sea is darker than they are)
        const half3 l = half3(0.3h, 0.6h, 0.1h); k *= 1.0h - smoothstep(-0.02h, 0.05h, dot(own, l) - dot(m.y > 0.5 ? db.rgb : da.rgb, l)); if (pf_rim) k *= half(smoothstep(0.0, 0.5, pb_rim(uv))); const half most = mix(1.0h, 0.12h, k); PFO o; o.a = da; o.b = db; if (m.y > 0.5) { if (db.a > 0.3h) o.b.a = min(db.a, most); } else if (da.a > 0.3h) o.a.a = min(da.a, most); return o; }
    fragment PFO pn_plain_f(PF2 in [[stage_in]], constant float2 &m [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { return pn_put(da, db, pic.sample(s, in.uv).rgb, 1.0h, in.uv, m); }
    fragment PFO pn_cut_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float2 &m [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { const half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); if ((c.a - half(u.q.x)) * in.side < 0.0h) discard_fragment(); return pn_put(da, db, c.rgb, 1.0h, in.uv, m); }
    fragment PFO pn_edge_f(PF2 in [[stage_in]], constant float2 &m [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { const half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); const half e = clamp((c.a - 0.06h) * 1.13636h, 0.0h, 1.0h); if (e < 0.8h) discard_fragment(); return pn_put(da, db, c.rgb, smoothstep(0.8h, 1.0h, e), in.uv, m); }          // (what it covers wholly. A pixel half wire and half a guess, taken for the wire, was a white line beside it and a pale one under the rail: v41 on the phone)
    // Where the kilometre begins again (26 December). Until then the whole country changed within four tenths of a second, every twelve seconds at 294 km/h: a shelter, palms and a beach came out of nothing beside the road.
    // Now the road goes on: the first picture, set down at the last one's place (Playback.beyond), is there beyond the end from 170 m before it. pj_far: what the last pictures show inside the frame of that one steps back behind all it shows
    // (26 December, 06:00: frame[1]: this picture's own sky, turned as the sky of the first picture is as it stands there. The road runs eight degrees otherwise at the two ends, and every gap behind a palm of the first picture showed other clouds, in blocks and white rims)
    // How far over the horizon a place of a picture lies (pixels from its middle)
    static inline float pj_up(float2 m, constant PBU &u) { float2 e = m / u.size.xy * 2.0; return u.forward.z + u.right.z * e.x * u.size.z - u.up.z * e.y * u.size.w; }
    static inline float4 pj_far(float4 p, const device PBQ &q, constant PBU &u, constant float4x4 *frame, float2 uv, float at) {
        float2 m = float2(q.at.xy) + 0.5 * float(q.at.z) - 0.5 * u.size.xy; float h = max(q.w.x, 0.0); float4 c = frame[0] * float4(m, h, 1.0); bool whole = c.z > 0.5, turned = frame[1][3].w != 0.0, sky = whole && h <= 0.0025;
        // (c.z: 1: that picture is there wholly by now: things well within its frame are left out, the sky and the hills stay behind its gaps; 2: the same for the view ahead, whose far sea stays where it is, for the strip at the left that neither the turned one nor the first picture has)
        if (sky && turned && !(c.z > 1.5 && pj_up(m, u) < -0.004)) p = frame[1] * float4((uv - 0.5) * u.size.xy, at, 1.0);
        float off = max(abs(c.x), abs(c.y)); if ((sky && turned) || (off < c.w && c.w > 3.0 * h)) { if (whole && !sky && off < (turned ? 0.9 : 1.0) * c.w) return float4(0.0, 0.0, -1.0, 1.0); p.z = p.w - max(p.w - p.z, 0.0) * 0.000244140625 - 1.5e-6 * p.w; } return p; }
    vertex PF0 pj_still(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], constant float4x4 *frame [[buffer(3)]], const device PBQ *quads [[buffer(0)]]) { const device PBQ &q = quads[vid >> 2]; PF0 r; float2 uv; float h; r.position = pj_far(pf_open(pf_at(q, vid, u, false, uv, h), q, u), q, u, frame, uv, h); r.uv = uv; r.gain = pf_gain(uv, h, u); r.cloud = cl_at(uv, h, u); return r; }
    vertex PF0 pj_wind(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], constant float4x4 *frame [[buffer(3)]], const device PBQ *quads [[buffer(0)]]) { const device PBQ &q = quads[vid >> 2]; PF0 r; float2 uv; float h; r.position = pj_far(pf_open(pf_at(q, vid, u, true, uv, h), q, u), q, u, frame, uv, h); r.uv = uv; r.gain = 1.0h; r.cloud = cl_at(uv, h, u); return r; }
    vertex PF1 pj_back(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], constant float4x4 *frame [[buffer(3)]], const device PBQ *quads [[buffer(0)]]) { PF1 r = pf_backs(quads[vid >> 2], vid, u); r.position = pj_far(r.position, quads[vid >> 2], u, frame, r.uv, max(quads[vid >> 2].w.x, 0.0)); if (frame[1][3].w != 0.0 && quads[vid >> 2].w.x <= 0.0025 && r.position.z >= 0.0) r.position.z = r.position.w * (1.0 - ((quads[vid >> 2].at.w & 7) == 3 ? 1e-6 : 5e-7)); return r; }
    vertex PF2 pj_cut(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], constant float4x4 *frame [[buffer(3)]], const device PBQ *quads [[buffer(0)]]) { PF2 r = pf_edge(quads[vid >> 2], vid, u, false); r.position = pj_far(r.position, quads[vid >> 2], u, frame, r.uv, max(quads[vid >> 2].w.x, 0.0)); return r; }
    vertex PF2 pj_cutwind(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], constant float4x4 *frame [[buffer(3)]], const device PBQ *quads [[buffer(0)]]) { PF2 r = pf_edge(quads[vid >> 2], vid, u, true); r.position = pj_far(r.position, quads[vid >> 2], u, frame, r.uv, max(quads[vid >> 2].w.x, 0.0)); return r; }
    vertex PF3 pj_sea(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], constant float4x4 *frame [[buffer(3)]], const device PBQ *quads [[buffer(0)]]) { PF3 r = pf_seas(quads[vid >> 2], vid, u); r.position = pj_far(r.position, quads[vid >> 2], u, frame, r.uv, max(quads[vid >> 2].w.x, 0.0)); return r; }
    // (what lies behind that picture's own things: what another view saw of the sky, the hills and the sea stands where it is; its mere guesses, leaves smeared over the sky when seen from so far before it, only where nothing else is)
    vertex PF1 pj_backfar(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], const device PBQ *quads [[buffer(0)]]) { const device PBQ &q = quads[vid >> 2]; PF1 r = pf_backs(q, vid, u); if ((q.at.w & 7) != 3 || q.w.x > 0.008) r.position.z = r.position.w * (1.0 - 6e-7); return r; }
    // (now that the last pictures' sky stands as this one's does, what they saw of it goes before anything this one has behind its things: that was made for a camera at its own place, and hung as smears of leaves among the clouds)
    vertex PF1 pj_backlast(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], const device PBQ *quads [[buffer(0)]]) { const device PBQ &q = quads[vid >> 2]; PF1 r = pf_backs(q, vid, u); if ((q.at.w & 7) != 3 || q.w.x > 0.008) r.position.z = r.position.w * (1.0 - 6e-7); else r.position.z = r.position.w * (1.0 - (pj_up(float2(q.at.xy) + 0.5 * float(q.at.z) - 0.5 * u.size.xy, u) > -0.012 ? 8e-7 : 1.2e-6)); return r; }
    // ... and that first picture, laid over both views' colours by how much of it there is by now (much)
    // (where the last pictures show nothing any more, the first one's rim was mixed with the black of the empty frame: a dark bar across the road, along the lower edge of its frame, from 11 m before the line on. 26 December, noon; -no-join-rim: as before)
    #ifndef PJ_OPEN
    #define PJ_OPEN true
    #endif
    #ifndef PJ_GUESS
    #define PJ_GUESS true
    #endif
    static inline PFO pj_lay(half3 c, half t, half4 da, half4 db, float much, half sure = 1.0h) {
        half k = half(much) * smoothstep(0.0h, 0.5h, t); half3 a = da.a < 0.02h ? db.rgb : da.rgb, b = db.a < 0.02h ? da.rgb : db.rgb; if (PJ_OPEN && da.a < 0.02h && db.a < 0.02h) a = b = c; PFO o; o.a = half4(mix(a, c, k), max(da.a, k * sure)); o.b = half4(mix(b, c, k), max(db.a, k * sure)); return o; }
    fragment PFO pj_plain_f(PF0 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float &much [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { PFO o = pf_plain_c(in, u, pic, s); return pj_lay(o.a.rgb, o.a.a, da, db, much); }
    fragment PFO pj_back_f(PF1 in [[stage_in]], constant float &much [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { half t = 1.0h; if (pf_rim) t = half(sqrt(pb_rim(in.uv))); return pj_lay(pic.sample(s, in.uv).rgb, t, da, db, much, PJ_GUESS && in.trust < 0.5h ? 0.2h : 1.0h); }          // (what it merely guesses behind its shelter says so: the live beach goes over it, below)
    fragment PFO pj_cut_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float &much [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { PFO o = pf_cut_c(in, u, pic, s); return pj_lay(o.a.rgb, o.a.a, da, db, much); }
    fragment PFO pj_sea_f(PF3 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float &much [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { half t = 1.0h; if (pf_rim) t = half(sqrt(pb_rim(in.uv))); return pj_lay(pb_sea(in.uv, in.sea, u, pic, s), t, da, db, much); }
    fragment PFO pj_edge_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float &much [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { half e; PFO o = pf_edge_c(in, u, da, db, pic, s, e); half k = half(much); if (pf_rim) k *= smoothstep(0.0h, 0.5h, half(sqrt(pb_rim(in.uv)))); if (PJ_OPEN && da.a < 0.02h && db.a < 0.02h) { da.rgb = o.a.rgb; db.rgb = o.b.rgb; } o.a = half4(mix(da.rgb, o.a.rgb, k), max(da.a, o.a.a * k)); o.b = half4(mix(db.rgb, o.b.rgb, k), max(db.a, o.b.a * k)); return o; }
    // What lies past the rim of both views (the camera stands to the side of the pictures' line, so its near corner looks at road and rail that neither saw):
    // the pictures taken before them saw it from further back. Only where nothing is shown yet; mine: this picture's own mark, for its nearer pieces go over its farther ones.
    // (mine.y: what is shown no more surely than this gives way: a guess at what lies behind)
    // seen: the place in the frame of the view behind. What stands outside it that view cannot know of: a hut, a trunk nearer than what is shown goes over it (else half a hut vanished as the pair changed)
    static inline void pf_empty(half4 da, half4 db, float2 mine, float3 seen) { if (seen.z <= 0.0 || max(abs(seen.x), abs(seen.y)) > seen.z) return; half t = max(da.a, db.a); if (t > half(mine.y) && abs(t - half(mine.x)) > 0.008h) discard_fragment(); }
    // (only what stands in front, though: the farther half of a square with an edge in it, the wood behind a trunk, gives way everywhere; it left dark dashes beside the palms' trunks)
    struct PFG { half4 colour [[color(0)]]; half4 other [[color(1)]]; };
    struct PFF { float4 position [[position]]; float2 uv; half gain; float3 seen; };
    struct PFC { float4 position [[position]]; float2 uv; float4 box [[flat]]; half side [[flat]]; half gain; float3 seen; };
    static inline float3 pf_seen(const device PBQ &q, uint vid, constant PBU &u, constant float4x4 &frame) {
        uint c = vid & 3; float s = float(q.at.z), g = u.p.x; float2 o = float2((c == 1 || c == 2) ? s + g : -g, c >= 2 ? s + g : -g), px = float2(q.at.xy) + o;
        float h = max(q.w.x + q.w.y * (o.x - s * 0.5) + q.w.z * (o.y - s * 0.5), 0.0); return (frame * float4(px - 0.5 * u.size.xy, h, 1.0)).xyw; }
    // (nearer than 3.7 m before that picture's lens there is no road and no rail, only a leaf it brushed past: left out)
    static inline float4 pf_far(float4 p, const device PBQ &q) { return q.w.x > 0.27 ? float4(0.0, 0.0, -1.0, 1.0) : p; }
    vertex PFF pf_fill_v(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], constant float4x4 &frame [[buffer(3)]], const device PBQ *quads [[buffer(0)]]) {
        const device PBQ &q = quads[vid >> 2]; PFF r; float2 uv; float h; float4 at = pf_at(q, vid, u, false, uv, h); r.position = pf_far(pf_open(at, q, u), q); r.uv = uv; r.gain = pf_gain(uv, h, u); r.seen = pf_seen(q, vid, u, frame); return r; }
    vertex PFC pf_fillcut_v(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], constant float4x4 &frame [[buffer(3)]], const device PBQ *quads [[buffer(0)]]) {
        const device PBQ &q = quads[vid >> 2]; PF2 e = pf_edge(q, vid, u, false); PFC r; r.position = pf_far(e.position, q); r.uv = e.uv; r.box = e.box; r.side = e.side; r.gain = e.gain; r.seen = pf_seen(q, vid, u, frame); return r; }
    fragment PFG pf_fill_f(PFF in [[stage_in]], constant float2 &mine [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        pf_empty(da, db, mine, in.seen); PFG o; o.colour = half4(pf_road(pic.sample(s, in.uv).rgb, in.gain), half(mine.x)); o.other = half4(0.0h); return o; }
    fragment PFG pf_fillcut_f(PFC in [[stage_in]], constant PBU &u [[buffer(1)]], constant float2 &mine [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); if ((c.a - (in.side > 0.0h ? 0.5h : half(u.q.x))) * in.side < 0.0h) discard_fragment(); pf_empty(da, db, mine, in.side > 0.0h ? in.seen : float3(0.0, 0.0, 1.0)); PFG o; o.colour = half4(pf_road(c.rgb, in.gain), half(mine.x)); o.other = half4(0.0h); return o; }
    fragment PFG pf_fillback_f(PF1 in [[stage_in]], constant float2 &mine [[buffer(2)]], half4 da [[color(0)]], half4 db [[color(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        pf_empty(da, db, mine, float3(0.0, 0.0, 1.0)); PFG o; o.colour = half4(pic.sample(s, in.uv).rgb, half(mine.x)); o.other = half4(0.0h); return o; }
    // m: how far the mix is, what is left of the view behind and of the view ahead where the other shows a surface for certain, and elsewhere
    struct PFM { half4 colour [[color(0)]]; };
    fragment PFM pf_mix(PBF in [[stage_in]], constant float4 &m [[buffer(1)]], half4 a [[color(0)]], half4 b [[color(1)]]) {
        float ta = a.a, tb = b.a, wa = (1.0 - m.x + (b.a > 0.998h ? abs(m.y) : m.w)) * ta * ta, wb = (m.x + (a.a > 0.998h ? m.z : m.w)) * tb * tb;
        half k = half(wb / max(wa + wb, 1e-9)); PFM o; o.colour = half4(max(a.a, b.a) < 0.004h ? half3(0.17h, 0.20h, 0.14h) : mix(a.rgb, b.rgb, k), 1.0h); if (m.y < 0.0) o.colour.rgb = lf_dark(o.colour.rgb); return o;          // (what no picture ever saw, behind the rail: the shade under the plants, not black)
    }
    // ---- The cloud's car, alive (24 December): its body leans, dives and squats on the car's own springs while the tyres stay on the road; the rear
    // tyres' tread rolls (sixty blocks round a tyre: turned by less than one block the picture is the tyre turned by any angle) and blurs with
    // speed; the tail lamps burn low and flare under the brakes. All in the car's own axes (metres; x ahead, y left, z up). Tried on the pictures in Python.
    struct PKU { float4x4 body; float4x4 frame; float4 eye; float4 right; float4 up; float4 forward; float4 a; float4 b; };          // a: left tyre's turn (rad), its blur (0-1), the right one's; b: brake, rain lamp, moving, how far the car's sides show
    struct PKV { float4 position [[position]]; float2 uv; float3 loc; };
    vertex PKV pk_vert(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], constant PKU &k [[buffer(2)]], const device PBQ *quads [[buffer(0)]]) {
        const device PBQ &q = quads[vid >> 2]; uint c = vid & 3; float s = float(q.at.z), g = u.p.x;
        float2 o = float2((c == 1 || c == 2) ? s + g : -g, c >= 2 ? s + g : -g), px = float2(q.at.xy) + o;
        float h = max(q.w.x + q.w.y * (o.x - s * 0.5) + q.w.z * (o.y - s * 0.5), 0.02); float2 uv = px / u.size.xy;
        float3 dir = k.forward.xyz + k.right.xyz * ((uv.x * 2.0 - 1.0) * u.size.z) - k.up.xyz * ((uv.y * 2.0 - 1.0) * u.size.w);
        float3 at = k.eye.xyz + dir / h;
        float side = abs(at.y), wheel = smoothstep(0.56, 0.66, side) * (1.0 - smoothstep(0.42, 0.62, at.z)) * smoothstep(-1.72, -1.66, at.x);
        float4 p = mix(k.body * float4(at, 1.0), k.frame * float4(at, 1.0), wheel) * h;
        PKV r; r.position = p; r.position.z = u.p.y * p.w + u.p.z * (p.w - u.p.w * h); r.uv = uv; r.loc = at; return r;
    }
    static inline float2 pk_uv(float3 at, constant PBU &u, constant PKU &k) {
        float3 d = at - k.eye.xyz; float z = dot(d, k.forward.xyz);
        float2 uv = float2(0.5 + 0.5 * dot(d, k.right.xyz) / z / u.size.z, 0.5 - 0.5 * dot(d, k.up.xyz) / z / u.size.w);
        return (uv - u.q.yz) * float2(u.right.w, u.up.w);
    }
    fragment PBA pk_frag(PKV in [[stage_in]], constant PBU &u [[buffer(1)]], constant PKU &k [[buffer(2)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float4 c = float4(pic.sample(s, (in.uv - u.q.yz) * float2(u.right.w, u.up.w))); if (c.a < 0.02) discard_fragment();
        float side = abs(in.loc.y);
        if (side > 0.62 && in.loc.z < 0.5 && in.loc.x < -1.15 && k.b.z > 0.0) {          // a rear tyre: where this pixel's ray meets it, and the tread that has rolled there
            const float cx = -1.2533, cz = 0.36, R = 0.35, block = 0.104720;
            float3 e = k.eye.xyz, d = normalize(in.loc - e); float A = d.x * d.x + d.z * d.z, B = (e.x - cx) * d.x + (e.z - cz) * d.z, D = B * B - A * ((e.x - cx) * (e.x - cx) + (e.z - cz) * (e.z - cz) - R * R);
            if (D > 0.0) {
                float3 at = e + d * ((-B - sqrt(D)) / A); float th = atan2(at.z - cz, cx - at.x);
                float on = smoothstep(-1.25, -1.12, th) * (1.0 - smoothstep(0.02, 0.16, th)) * (1.0 - smoothstep(0.03, 0.05, abs(at.x - in.loc.x))) * smoothstep(0.66, 0.68, abs(at.y)) * (1.0 - smoothstep(0.985, 1.0, abs(at.y)));
                if (on > 0.001) {
                    float2 w = in.loc.y > 0.0 ? k.a.xy : k.a.zw; float3 sum = float3(0.0); int n = w.y > 0.08 ? 5 : 1;
                    for (int i = 0; i < n; i++) {
                        float t = clamp(th + w.x + (n > 1 ? (float(i) / 4.0 - 0.5) * w.y * block * 0.8 : 0.0), -1.32, 0.2);
                        sum += float3(pic.sample(s, pk_uv(float3(cx - R * cos(t), at.y, cz + R * sin(t)), u, k), level(0.0)).rgb);
                    }
                    c.rgb = mix(c.rgb, sum / float(n) * 1.25 + 0.006, on * k.b.z);
                }
            }
        } else if (in.loc.x < -1.36 && c.r > 0.25) {          // what glows red at the tail: the two lamps, their light on the wing's edge, the rain lamp low in the middle
            float red = smoothstep(1.6, 2.4, c.r / (max(c.g, c.b) + 0.024)) * smoothstep(0.27, 0.5, c.r); float z = in.loc.z, lamp = 0.0, on = k.b.x;
            if (side > 0.27 && side < 0.62 && ((z > 0.86 && z < 0.975) || (z > 1.10 && z < 1.19 && in.loc.x < -1.7))) lamp = red;
            else if (side < 0.07 && z > 0.14 && z < 0.23 && in.loc.x < -1.78) { lamp = red; on = k.b.y; }
            float3 lit = c.rgb * (0.62 + 1.5 * on) + float3(0.24, 0.15, 0.12) * on * smoothstep(0.59, 0.9, c.r); c.rgb = mix(c.rgb, min(lit, 1.0), lamp);
        }
        PBA o; o.colour = float4(c.rgb, c.a * u.q.x); return o;
    }
    // Under the car's pieces, first: the same picture laid on a smooth hull of the car (its tail upright, then the slope of the rear glass and roof),
    // so that where the wing, a strut or an arch moves against what stands behind it, the car's own dark colours show there and not the road.
    vertex PKV pu_vert(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], constant PKU &k [[buffer(2)]], const device PBQ *quads [[buffer(0)]]) {
        const device PBQ &q = quads[vid >> 2]; uint c = vid & 3; float s = float(q.at.z), g = 1.0;
        float2 o = float2((c == 1 || c == 2) ? s + g : -g, c >= 2 ? s + g : -g), uv = (float2(q.at.xy) + o) / u.size.xy;
        float3 e = k.eye.xyz, d = k.forward.xyz + k.right.xyz * ((uv.x * 2.0 - 1.0) * u.size.z) - k.up.xyz * ((uv.y * 2.0 - 1.0) * u.size.w);
        // (which part of the hull a piece lies on is settled at its middle, so that none is torn between two: tail, glass and roof, or a mirror)
        float2 mid = (float2(q.at.xy) + s * 0.5) / u.size.xy; float3 dm = k.forward.xyz + k.right.xyz * ((mid.x * 2.0 - 1.0) * u.size.z) - k.up.xyz * ((mid.y * 2.0 - 1.0) * u.size.w);
        float tail = (-1.70 - e.x) / d.x, fall = d.z - 0.21 * d.x, roof = fall < -0.02 ? min((0.93 + 0.21 * (e.x + 1.70) - e.z) / fall, 12.0) : 12.0;
        float2 far = e.yz + dm.yz * ((0.42 - e.x) / dm.x); float3 own = e + dm / max(q.w.x, 0.02); bool mirror = own.x > -0.5 && abs(far.x) > 0.80 && abs(far.x) < 1.12 && far.y > 0.80 && far.y < 1.12;
        float3 at = e + d * (mirror ? (0.42 - e.x) / d.x : ((e + dm * ((-1.70 - e.x) / dm.x)).z > 0.93 ? roof : tail));
        // (a piece of the wing or of its struts leaves the glass beside it on the hull, not a second wing)
        float3 from = at; if (own.x < -1.6 && at.x > -1.69) { if (own.z > 1.07) from = at - float3(0.30, 0.0, 0.063); else if (own.z > 0.97) from.y += at.y > 0.0 ? 0.07 : -0.07; }
        float3 to = from - e; float deep = dot(to, k.forward.xyz); if (from.x != at.x || from.y != at.y) uv = float2(0.5 + 0.5 * dot(to, k.right.xyz) / deep / u.size.z, 0.5 - 0.5 * dot(to, k.up.xyz) / deep / u.size.w);
        PKV r; r.position = k.body * float4(at, 1.0); r.uv = uv; r.loc = at; return r;
    }
    fragment PBA pu_frag(PKV in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float4 c = float4(pic.sample(s, (in.uv - u.q.yz) * float2(u.right.w, u.up.w))); float side = abs(in.loc.y), z = in.loc.z;
        bool keep = in.loc.x > 0.40 ? in.loc.x < 0.44 : z > 0.935 ? (side < 0.60 && in.loc.x < -0.35) : (side < 0.98 && z > (side > 0.6 ? 0.24 : 0.36));
        if (c.a < 0.9 || !keep) discard_fragment();
        PBA o; o.colour = float4(c.rgb * 0.85, 1.0); return o;
    }
    // ---- The car in surfaces (24 December, later: playback/recar.py): far things (mirrors, front wings), wheels, body, wing, each whole behind the next
    // one, drawn in this order as meshes in the car's own axes. at: a tenth of a millimetre; kind: 0 the body, 1 and 2 the left and the right wheel
    // (they stay on the road), + 4 a side of it, shown when it turns, + 8 mirrors and doors from a picture taken higher up; uv: 1/32 pixel of the picture of all surfaces; off: from the stored view's pixels to its pixels.
    struct PMI { packed_short4 at; packed_ushort2 uv; packed_short2 off; };
    struct PMV { float4 position [[position]]; float2 uv; float3 loc; float2 off [[flat]]; int kind [[flat]]; };
    vertex PMV pm_vert(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], constant PKU &k [[buffer(2)]], const device PMI *corners [[buffer(0)]], constant float4 &m [[buffer(3)]]) {
        const device PMI &q = corners[vid]; float3 at = float3(float(q.at.x), float(q.at.y), float(q.at.z)) * 1e-4; int kind = int(q.at.w);
        float4 p = (kind & 3) != 0 ? k.frame * float4(at, 1.0) : k.body * float4(at, 1.0);
        PMV r; r.position = p; float far = p.w + ((kind & 4) != 0 ? 2.0 : (kind & 8) != 0 ? 1.0 : 0.0); r.position.z = p.w * (u.p.y + u.p.z * (1.0 - u.p.w / far));          // (the sides give way to all that the picture from behind shows)
        r.uv = float2(float(q.uv.x), float(q.uv.y)) * m.xy / 32.0; r.loc = at; r.off = float2(float(q.off.x), float(q.off.y)); r.kind = kind; return r;
    }
    static inline float2 pm_uv(float3 at, float2 off, constant PBU &u, constant PKU &k, constant float4 &m) {
        float3 d = at - k.eye.xyz; float z = dot(d, k.forward.xyz);
        float2 uv = float2(0.5 + 0.5 * dot(d, k.right.xyz) / z / u.size.z, 0.5 - 0.5 * dot(d, k.up.xyz) / z / u.size.w);
        return (uv * u.size.xy + off) * m.xy;
    }
    static inline float4 pm_look(PMV in, constant PBU &u, constant PKU &k, constant float4 &m, texture2d<half> pic, sampler s) {
        float4 c = float4(pic.sample(s, in.uv)); if (c.a < 0.004) discard_fragment(); float side = abs(in.loc.y);
        if ((in.kind & 4) != 0) { c.a *= k.b.w; if (c.a < 0.004) discard_fragment(); return c; }
        // the car's sides are seen from behind at a flat angle: turned toward the eye they would be drawn out like rubber, and the picture taken from the side stands under them
        if (side > 0.70 && in.loc.x > -1.3 && in.loc.z < 1.0 && (in.kind & 3) == 0) { float2 q = in.uv / m.xy, a = dfdx(q), b = dfdy(q); c.a *= mix(1.0, smoothstep(0.22, 0.45, abs(a.x * b.y - a.y * b.x)), k.b.w); if (c.a < 0.004) discard_fragment(); }
        if ((in.kind & 3) != 0) {          // a rear tyre: where this pixel's ray meets it, and the tread that has rolled there
            if (side < 0.64 || in.loc.x > -1.15) return c;
            const float cx = -1.2533, cz = 0.36, R = 0.35, block = 0.104720;
            float3 e = k.eye.xyz, d = normalize(in.loc - e); float A = d.x * d.x + d.z * d.z, B = (e.x - cx) * d.x + (e.z - cz) * d.z, D = B * B - A * ((e.x - cx) * (e.x - cx) + (e.z - cz) * (e.z - cz) - R * R);
            if (D <= 0.0) return c;
            float3 at = e + d * ((-B - sqrt(D)) / A); float th = atan2(at.z - cz, cx - at.x);
            float on = smoothstep(-1.25, -1.12, th) * (1.0 - smoothstep(0.03, 0.05, abs(at.x - in.loc.x))) * smoothstep(0.66, 0.68, abs(at.y)) * (1.0 - smoothstep(0.985, 1.0, abs(at.y)));
            if (on <= 0.001) return c;
            float2 w = in.loc.y > 0.0 ? k.a.xy : k.a.zw; float3 sum = float3(0.0); int n = w.y > 0.08 ? 5 : 1;
            for (int i = 0; i < n; i++) {
                float t = clamp(th + w.x + (n > 1 ? (float(i) / 4.0 - 0.5) * w.y * block * 0.8 : 0.0), -1.32, 0.45);
                sum += float3(pic.sample(s, pm_uv(float3(cx - R * cos(t), at.y, cz + R * sin(t)), in.off, u, k, m), level(0.0)).rgb);
            }
            c.rgb = mix(c.rgb, sum / float(n), on); return c;
        }
        if (in.loc.x < -1.36 && c.r > 0.25) {          // what glows red at the tail: the two lamps, their light on the wing's edge, the rain lamp low in the middle
            float red = smoothstep(1.6, 2.4, c.r / (max(c.g, c.b) + 0.024)) * smoothstep(0.27, 0.5, c.r); float z = in.loc.z, lamp = 0.0, on = k.b.x;
            if (side > 0.27 && side < 0.62 && ((z > 0.86 && z < 0.975) || (z > 1.10 && z < 1.19 && in.loc.x < -1.7))) lamp = red;
            else if (side < 0.07 && z > 0.14 && z < 0.23 && in.loc.x < -1.78) { lamp = red; on = k.b.y; }
            float3 lit = c.rgb * (0.62 + 1.5 * on) + float3(0.24, 0.15, 0.12) * on * smoothstep(0.59, 0.9, c.r); c.rgb = mix(c.rgb, min(lit, 1.0), lamp);
        }
        return c;
    }
    // ---- The car in and out of the shade (24 December): z.nowU, nowV: where on the map of the road's sun a place of the car's (its own axes, metres) looks
    // up along the sun's ray, now; wasU, wasV: the same where its picture was taken; crop: the car's picture in the view's; on: 1 something of it is in the
    // shade, 1 the picture is taken from behind (then the map of the sun's share fits it); on2: toward the sun
    struct PZU { float4 nowU; float4 nowV; float4 wasU; float4 wasV; float4 crop; float4 on; float4 on2; };
    static inline half3 pz_light(half3 c) {          // (undoes the cloud's grade: see Shadow.swift)
        c = select(pow((c + 0.055h) / 1.055h, half3(2.4h)), c / 12.92h, c <= 0.04045h); half p = max(c.r, max(c.g, c.b));
        if (p > 0.76h) { half p0 = 0.0576h / max(1.0h - p, 0.075h) + 0.52h, g = 1.0h - 1.0h / (0.15h * (p0 - p) + 1.0h); c = max((c - p * g) / (1.0h - g), 0.0h) * (p0 / p); }
        half m = min(c.r, min(c.g, c.b)); return c + ((m < 0.04h ? 0.4h * sqrt(max(m, 0.0h)) : m + 0.04h) - m);
    }
    static inline half3 pz_shown(half3 c) {
        half m = min(c.r, min(c.g, c.b)); c -= m < 0.08h ? m - 6.25h * m * m : 0.04h; half p = max(c.r, max(c.g, c.b));
        if (p > 0.76h) { half q = 1.0h - 0.0576h / (p - 0.52h), g = 1.0h - 1.0h / (0.15h * (p - q) + 1.0h); c = mix(c * (q / p), half3(q), g); }
        c = max(c, 0.0h); return select(1.055h * pow(c, half3(1.0h / 2.4h)) - 0.055h, c * 12.92h, c <= 0.0031308h);
    }
    // The palms' shadows on the road go with the wind as their crowns do: the light a place has against what the picture gave it, by the map of the road's sun looked up where the
    // crown's shadow has gone. sun: toward the sun, w: the clock; way: the map's cells a metre (across, along), how much, w: how high the crowns that throw it stand
    struct PYU { float4x4 vp; float4 sun; float4 way; };
    struct PYC { packed_float3 at; packed_float2 uv; packed_float2 dir; };
    struct PYV { float4 position [[position]]; float3 at; float2 uv; float2 dir; };
    vertex PYV py_vert(uint vid [[vertex_id]], const device PYC *c [[buffer(0)]], constant PYU &u [[buffer(1)]]) { PYV r; r.at = float3(c[vid].at); r.uv = float2(c[vid].uv); r.dir = float2(c[vid].dir); r.position = u.vp * float4(r.at * 39.3700787, 1.0); r.position.z = r.position.w - 0.8 * 14.8; return r; }
    struct PYO { half4 colour [[color(0)]]; };
    fragment PYO py_frag(PYV in [[stage_in]], constant PYU &u [[buffer(1)]], texture2d<half> road [[texture(0)]], texture2d<half> busy [[texture(1)]], sampler s [[sampler(0)]], half4 now [[color(0)]]) {
        PYO o; o.colour = now; if (busy.sample(s, in.uv, level(0.0)).r <= 0.0h) return o;          // (busy: whether anything within the wind's reach is lit otherwise than here; two thirds of the road: no)
        float h = u.way.w; float3 top = in.at + u.sun.xyz * (h / max(u.sun.z, 0.3)); float2 d = pw_wind(top, h, u.sun.w).xy * u.way.z; float2 g = float2(dot(d, float2(-in.dir.y, in.dir.x)) * u.way.x, dot(d, in.dir) * u.way.y);
        half was = road.sample(s, in.uv, level(0.0)).r, is = road.sample(s, in.uv - g, level(0.0)).r; if (abs(is - was) < 0.004h) return o;
        const half3 S = half3(0.8469h, 0.8164h, 0.7617h), A = half3(0.1531h, 0.1836h, 0.2383h); half3 k = clamp((A + S * is) / (A + S * was), 0.45h, 2.2h);
        o.colour.rgb = pz_shown(pz_light(now.rgb) * pow(k, half3(0.8h))); return o;
    }
    // ---- The street's asphalt from near by (Asphalt.swift; asphalt.py says what lies in the two maps)
    struct ASU { float4x4 vp; float4 eye; float4 way; };          // (way: how far the car goes while the shutter is open, how strong)
    struct ASV { float4 position [[position]]; float3 v; float2 g; float2 dir; };
    vertex ASV as_vert(uint vid [[vertex_id]], const device PYC *c [[buffer(0)]], constant ASU &u [[buffer(1)]]) { ASV r; float3 at = float3(c[vid].at); r.v = at - u.eye.xyz; r.g = float2(c[vid].uv); r.dir = float2(c[vid].dir); r.position = u.vp * float4(at * 39.3700787, 1.0); r.position.z = r.position.w - 0.8 * 14.8; return r; }
    // now: what the picture shows there; g: metres (to the left of the pictures' line, along the road); dx, dy: how far one pixel goes there; v: from the eye to it (metres); way: which way the road runs; open: how far the car goes while the shutter is open (m); much: how strong
    static inline half3 as_road(half3 now, float2 g, float2 dx, float2 dy, float3 v, float2 way, float open, half much, texture2d<half> fine, texture2d<half> broad, float share = 1.0) {
        constexpr sampler fs(filter::linear, mip_filter::linear, address::repeat, max_anisotropy(16)), bs(filter::linear, mip_filter::linear, s_address::clamp_to_edge, t_address::repeat, max_anisotropy(16));
        // (the shutter: the pixel's print on the road drawn out by the way the car goes meanwhile; the chip's own long filter then takes the mean along it: nothing flickers however fast the stones pass)
        // (share: laid into the scenery before the shutter's smear, a third of the way is enough: the smear looks at three places along it or more, and these prints close the gaps between them)
        const float2 dx0 = dx, dy0 = dy; const bool across0 = abs(dx.y) > abs(dy.y); if (across0) { dx.y += dx.y < 0.0 ? -open * share : open * share; } else { dy.y += dy.y < 0.0 ? -open * share : open * share; }
        half low = min(now.r, min(now.g, now.b)), high = max(now.r, max(now.g, now.b)); half grey = 1.0h - smoothstep(0.10h, 0.20h, high - low), far = half(1.0 - smoothstep(55.0, 85.0, length(v))), rim = half(smoothstep(-3.36, -3.10, g.x) * (1.0 - smoothstep(6.45, 6.80, g.x)));
        much *= grey * far * rim; if (much < 0.01h) return now;
        half3 b = half3(broad.sample(bs, float2((g.x + 3.39) / 10.24, g.y / 81.92), gradient2d(dx / float2(10.24, 81.92), dy / float2(10.24, 81.92))).rgb);
        half paint = smoothstep(0.70h, 0.84h, low), sun = smoothstep(0.24h, 0.42h, now.g); half light = b.r * 2.0h, wear = 0.095h; float3 more = float3(0.0);
        const float2 dx1 = across0 ? float2(dx0.x, dx0.y + (dx0.y < 0.0 ? -open : open)) : dx0, dy1 = across0 ? dy0 : float2(dy0.x, dy0.y + (dy0.y < 0.0 ? -open : open)); float foot = max(length(dx1), length(dy1));
        if (foot < 0.30) {          // (beyond that the stones are gone in their mean, and are not even looked up: from some 160 km/h on, everywhere)
            half near = half(1.0 - smoothstep(0.18, 0.30, foot));
            half4 f = half4(fine.sample(fs, g / 2.048, gradient2d(dx / 2.048, dy / 2.048))); half stones = (f.r * 2.0h - 1.0h) * (b.g * 1.6h) * near * mix(0.55h, 1.0h, sun); light *= 1.0h + stones * mix(0.42h, 0.12h, paint); wear = mix(0.095h, f.a, near);
            // a stone's face that throws the sun into the eye: against how the picture has the level road there
            float2 sl = (float2(f.gb) - 0.50196) / 0.8, left = float2(-way.y, way.x), slope = left * sl.x + way * sl.y; float3 h = normalize(float3(-0.37489, 0.55580, 0.74198) - normalize(v)); float2 need = -h.xy / max(h.z, 0.1) - slope, flat0 = h.xy / max(h.z, 0.1); float glint = exp(-14.0 * dot(need, need)) - exp(-14.0 * dot(flat0, flat0));
            light *= 1.0h + half(0.22 * glint) * near * sun * (1.0h - paint) * b.g; }
        half gone = clamp(wear * (0.15h + 1.7h * b.b), 0.0h, 0.90h) * smoothstep(0.66h, 0.80h, low);          // (worn paint: the road shows)
        half3 c = now * mix(1.0h, light, much * mix(1.0h, 0.45h, paint)); c = mix(c, c * half3(0.56h, 0.555h, 0.54h), gone * much);
        return c; }
    fragment PYO as_frag(ASV in [[stage_in]], constant ASU &u [[buffer(1)]], texture2d<half> fine [[texture(0)]], texture2d<half> broad [[texture(1)]], half4 now [[color(0)]]) {
        PYO o; o.colour = half4(as_road(now.rgb, in.g, dfdx(in.g), dfdy(in.g), in.v, normalize(in.dir), u.way.x, half(u.way.y), fine, broad, u.way.z), now.a); return o; }
    static inline float4 pz_sun(float4 c, float3 loc, bool rear, constant PBU &u, constant PKU &k, constant PZU &z, texture2d<half> road, texture2d<half> part, sampler s) {
        if (z.on.x < 0.5) return c;
        float4 at = float4(loc, 1.0); half now = road.sample(s, float2(dot(z.nowU, at), dot(z.nowV, at))).r, was = road.sample(s, float2(dot(z.wasU, at), dot(z.wasV, at))).r;
        float3 n = cross(dfdx(loc), dfdy(loc)), e = k.eye.xyz - loc; half sun;
        if (rear && z.on.y > 0.5) {
            float3 d = -e; float deep = dot(d, k.forward.xyz); float2 uv = float2(0.5 + 0.5 * dot(d, k.right.xyz) / deep / u.size.z, 0.5 - 0.5 * dot(d, k.up.xyz) / deep / u.size.w);
            sun = part.sample(s, (uv - z.crop.xy) * z.crop.zw).r;
        } else { n = normalize(n + 1e-9); if (dot(n, e) < 0.0) n = -n; sun = 0.7h * half(smoothstep(0.0, 0.5, dot(n, z.on2.xyz))); }
        if (abs(now - was) < 0.012h) return c;
        half3 S = min(sun * half3(1.06h, 1.0h, 0.93h), 0.97h); half a = 0.9h + 0.1h * now, b = 0.9h + 0.1h * was;
        half3 light = pz_light(half3(c.rgb)) * pow(((1.0h - S) * a + S * now) / max((1.0h - S) * b + S * was, 0.02h), half3(0.8h)); c.rgb = float3(pz_shown(light)); return c;
    }
    fragment PBA pm_a(PMV in [[stage_in]], constant PBU &u [[buffer(1)]], constant PKU &k [[buffer(2)]], constant float4 &m [[buffer(3)]], constant PZU &z [[buffer(4)]], texture2d<half> pic [[texture(0)]], texture2d<half> road [[texture(1)]], texture2d<half> part [[texture(2)]], sampler s [[sampler(0)]]) { PBA o; o.colour = pz_sun(pm_look(in, u, k, m, pic, s), in.loc, (in.kind & 4) == 0, u, k, z, road, part, s); return o; }
    fragment PBB pm_b(PMV in [[stage_in]], constant PBU &u [[buffer(1)]], constant PKU &k [[buffer(2)]], constant float4 &m [[buffer(3)]], constant PZU &z [[buffer(4)]], texture2d<half> pic [[texture(0)]], texture2d<half> road [[texture(1)]], texture2d<half> part [[texture(2)]], sampler s [[sampler(0)]]) { PBB o; o.colour = pz_sun(pm_look(in, u, k, m, pic, s), in.loc, (in.kind & 4) == 0, u, k, z, road, part, s); return o; }
    // two places' cars: the scene as it is goes into the other colour of the tile, each car is drawn whole into its own, then the two are mixed
    fragment PBB pm_copy(PBF in [[stage_in]], float4 a [[color(0)]]) { PBB o; o.colour = a; return o; }
    fragment PBA pm_mix(PBF in [[stage_in]], constant float4 &m [[buffer(1)]], float4 a [[color(0)]], float4 b [[color(1)]]) { PBA o; o.colour = float4(mix(a.rgb, b.rgb, m.x), 1.0); return o; }
    // the car: its picture over the road; its shadow: what it leaves of the road's light
    fragment PBA pbc_frag(PBV in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float4 c = float4(pic.sample(s, (in.uv - u.q.yz) * float2(u.right.w, u.up.w))); if (c.a < 0.02) discard_fragment(); PBA o; o.colour = float4(c.rgb, c.a * u.q.x); return o; }
    fragment PBA pbs_frag(PBV in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float3 c = float3(pic.sample(s, (in.uv - u.q.yz) * float2(u.right.w, u.up.w)).rgb); PBA o; o.colour = float4(pow(max(c, 0.004), float3(u.q.x)), 1.0); return o; }
    // ---- Right round the car (24 December, "the ring"): the frame is put together from pictures that look different ways, taken along the same road. The
    // two colours of the tile are the picture taken behind and the one ahead, as down the road; in each of them the ways' pictures lie over one another and
    // melt together along their rims. A colour's alpha is the square root of its trust times its share of the mix.
    constant bool rg_rim [[function_constant(4)]];
    constant bool rg_second [[function_constant(5)]];
    struct RGO { half4 a [[color(0)]]; half4 b [[color(1)]]; };
    static inline RGO rg_out(half3 c, float t, float r, bool front, half4 oa, half4 ob) {          // t: the trust times the share; r: 0 at the picture's rim, 1 within
        RGO o; half4 old = rg_second ? ob : oa; float was = float(old.a) * float(old.a); half4 n;
        if (was > 0.0) { float q = front ? r : r * t / (t + was); n = half4(mix(old.rgb, c, half(q)), half(sqrt(mix(was, t, q)))); }
        else n = half4(c, half(sqrt(t * max(r, 0.02))));
        n.a = max(n.a, 0.004h); o.a = n; o.b = n; return o;
    }
    static inline half3 rg_road(half3 c, half gain) { return c * mix(gain, 1.0h, smoothstep(0.50h, 0.80h, c.g)); }          // (as pf_road: white paint is dull from every side)
    static inline float rg_rimmed(float2 uv) { float2 a = smoothstep(0.0, 0.09, uv) * smoothstep(0.0, 0.09, 1.0 - uv); return a.x * a.y; }          // (0.09: as wide as arrange() sorts the rim apart)
    fragment RGO rg_plain_f(PF0 in [[stage_in]], constant float4 &g [[buffer(2)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]], half4 oa [[color(0)]], half4 ob [[color(1)]]) {
        float r = rg_rim ? rg_rimmed(in.uv) : 1.0; return rg_out(cl_on(rg_road(pic.sample(s, in.uv).rgb, in.gain), in.cloud), g.x, r, true, oa, ob); }
    fragment RGO rg_cut_f(PF2 in [[stage_in]], constant float4 &g [[buffer(2)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]], half4 oa [[color(0)]], half4 ob [[color(1)]]) {
        half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); if ((c.a - half(g.y)) * in.side < 0.0h) discard_fragment();          // (g.y: as u.q.x in pf_cut_f)
        float r = rg_rim ? rg_rimmed(in.uv) : 1.0; return rg_out(cl_on(rg_road(c.rgb, in.gain), in.cloud), g.x, r, true, oa, ob); }
    // (the nearer half of an edge out of a soft pack: as pf_edge_f)
    fragment RGO rg_edge_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4 &g [[buffer(2)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]], half4 oa [[color(0)]], half4 ob [[color(1)]]) {
        half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); float e = clamp((float(c.a) - 0.06) * 1.13636, 0.0, 1.0); if (e < 0.03) discard_fragment();
        float2 pixel = 0.5 / u.size.xy, low = in.box.xy - pixel, high = in.box.zw + pixel; if (e < 0.9 && (in.uv.x < low.x || in.uv.y < low.y || in.uv.x >= high.x || in.uv.y >= high.y)) discard_fragment();
        float r = rg_rim ? rg_rimmed(in.uv) : 1.0; return rg_out(cl_on(rg_road(c.rgb, in.gain), in.cloud), g.x, r * e, true, oa, ob); }
    fragment RGO rg_sea_f(PF3 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4 &g [[buffer(2)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]], half4 oa [[color(0)]], half4 ob [[color(1)]]) {
        PBV w; w.uv = in.uv; w.sea = in.sea; float r = rg_rim ? rg_rimmed(in.uv) : 1.0; return rg_out(pb_sea(w.uv, w.sea, u, pic, s), g.x, r, true, oa, ob); }
    fragment RGO rg_back_f(PF1 in [[stage_in]], constant float4 &g [[buffer(2)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]], half4 oa [[color(0)]], half4 ob [[color(1)]]) {
        // (never over what a picture sees in front: its own depth is only rough)
        float t = in.trust > 0.002h ? 0.01 : 0.002, there = rg_second ? float(ob.a) : float(oa.a); if (there * there > t * g.x * 2.5) discard_fragment(); float r = rg_rim ? rg_rimmed(in.uv) : 1.0; return rg_out(pic.sample(s, in.uv).rgb, t * g.x, r, false, oa, ob); }
    // (a place that no picture shows: over the horizon the sky, as bright and as blue as the pictures have it in that direction, five numbers for each colour
    // fitted to 121 places; under it a quiet grey, never black. d: the camera's axes as in PMB, .w of the first two: the frame's size in pixels)
    struct RGM { half4 colour [[color(0)]]; };
    struct RGD { float4 ahead; float4 right; float4 up; };
    static inline half3 rg_sky(float2 at, constant RGD &d) {
        float2 e = float2(at.x / d.ahead.w * 2.0 - 1.0, 1.0 - at.y / d.right.w * 2.0); float3 l = normalize(d.ahead.xyz + d.right.xyz * e.x + d.up.xyz * e.y);
        float s = dot(l, float3(-0.37489, 0.55580, 0.74198)), z = clamp(l.z, 0.12, 0.36);
        float3 sky = float3(0.6712, 0.7039, 0.7488) - float3(0.9857, 0.8707, 0.5718) * z + float3(-0.0539, -0.0038, 0.0471) * s + float3(0.2803, 0.2597, 0.2241) * (s * s) + float3(0.1472, 0.1523, 0.1650) * (s * s * s);
        return half3(mix(float3(0.27, 0.28, 0.27), clamp(sky, 0.0, 1.0), smoothstep(0.02, 0.10, l.z))); }
    fragment RGM rg_mix(PBF in [[stage_in]], constant RGD &d [[buffer(2)]], half4 a [[color(0)]], half4 b [[color(1)]]) {
        float wa = float(a.a) * float(a.a), wb = float(b.a) * float(b.a), w = wa + wb; RGM o; o.colour = half4(w > 0.0 ? mix(a.rgb, b.rgb, half(wb / w)) : rg_sky(in.position.xy, d), 1.0h); return o; }
    // ---- The same frame, each picture weighed by itself (24 December, evening). Laid over one another by depth, a picture taken eight metres away put its drawn-out
    // leaves before the clean ones of the picture two metres away. Now each picture is drawn alone into colours of the tile (sh_*: its colour; how much it counts there:
    // less towards its rim, less where one of its pixels is drawn out over more than two of the screen's; how near the thing is), then taken into the mean of all (sh_lay)
    // by that times its share: the nearer it was taken, the more. The best comes first; what has less than SH_LEAST of the weight already there counts nought (and all others
    // that much less, so that nothing steps), and where the next pictures cannot have more the depth is shut: their pieces are not even shaded there. The tile's colours: 0 the
    // frame, 1 the mean, with the sum of the weights, 2 one picture's colour, with the fourth root of its weight, 3 the mean's 1/z, one picture's 1/z (under nought: what lies
    // behind). g: x its share, y the cut-out, z how much drawn-out spots lose (0 to 1), w the largest share of those still to come
    constant float SH_LEAST = 0.04;
    struct SHO { half4 c [[color(2)]]; half2 w [[color(3)]]; };          // (of color(3) only the second is written: the pipelines' masks)
    static inline half sh_root(float w) { return half(sqrt(sqrt(max(w, 1e-9)))); }
    static inline half sh_near(float z) { return half(clamp((1.0 - (z - 0.2) * 1.25) * 3.28084, 4e-5, 8.0)); }          // (1 / metres out of the depth: 39.37 / 12)
    // (g.z: 0 to 1, and 2 more for a picture that leads (chooseShots): then it counts by how near its middle it has the thing, at its edge a fifth as much as in the middle, so that of two leaders each keeps its own part of the circle
    // and a trunk that both see is one's alone; not less towards the rim itself: the others come in there only where it shows nothing)
    static inline float sh_plain(float2 uv, float2 dx, float2 dy, constant float4 &g) {
        float p = dot(dx, dx), q = dot(dy, dy), c = dot(dx, dy), m = 0.5 * (p + q), least = m - sqrt(max(m * m - (p * q - c * c), 0.0));          // (the picture's pixels to one of the screen's, along the way where they are fewest, squared)
        const bool leads = g.z > 1.5; const float loss = leads ? g.z - 2.0 : g.z, t = 2.0 * uv.x - 1.0;
        return mix(1.0, clamp(least * 4.84, 5e-4, 1.0), loss) * (rg_rim ? max(rg_rimmed(uv), leads ? max(0.5 * loss, 1e-4) : 1e-4) : 1.0) * (leads ? 1.0 - 0.6 * loss * t * t : 1.0); }
    static inline SHO sh_put(half3 c, float w, half near) { SHO o; o.c = half4(c, sh_root(w)); o.w = half2(0.0h, near); return o; }
    fragment SHO sh_plain_f(PF0 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4 &g [[buffer(2)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        if (in.gain < -0.5h) { SHO o; o.c = half4(0.0h); o.w = half2(0.0h); return o; }          // (a veil: here a bend sign was taken out. What it hid this picture does not know: it shows nothing, and lets nothing of its own behind it through. clean.py, mark 4; -no-veil)
        return sh_put(cl_on(rg_road(pic.sample(s, in.uv).rgb, in.gain), in.cloud), sh_plain(in.uv, dfdx(in.uv) * u.size.xy, dfdy(in.uv) * u.size.xy, g), sh_near(in.position.z)); }
    fragment SHO sh_sea_f(PF3 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4 &g [[buffer(2)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float2 dx = dfdx(in.uv) * u.size.xy, dy = dfdy(in.uv) * u.size.xy; PBV w; w.uv = in.uv; w.sea = in.sea;
        return sh_put(pb_sea(w.uv, w.sea, u, pic, s), sh_plain(in.uv, dx, dy, g), sh_near(in.position.z)); }
    fragment SHO sh_cut_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4 &g [[buffer(2)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float2 dx = dfdx(in.uv) * u.size.xy, dy = dfdy(in.uv) * u.size.xy; half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); if ((c.a - half(g.y)) * in.side < 0.0h) discard_fragment();
        return sh_put(in.wet > 0.5h ? pb_sea(in.uv, float4(1.0), u, pic, s) : cl_on(rg_road(c.rgb, in.gain), in.cloud), sh_plain(in.uv, dx, dy, g), sh_near(in.position.z)); }
    // The same for the further half of a square with an edge in it, and also where the nearer half hides it: as it is nine pixels beside, with little weight. (A wire runs along the road as the camera does: every picture has it before the
    // same strip of a crown, none ever saw that strip, and the sky shone through it: white slashes beside wires and poles. Measured on pictures left out: nearer to them in 8 of 9. -no-under: as before)
    fragment SHO sh_under_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4 &g [[buffer(2)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float2 dx = dfdx(in.uv) * u.size.xy, dy = dfdy(in.uv) * u.size.xy; half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); float much = 1.0;
        if ((c.a - half(g.y)) * in.side < 0.0h) {
            if (in.side > 0.0h) discard_fragment(); float2 r = 9.0 / u.size.xy; half4 sum = half4(0.0h); much = 0.05;
            for (int k = 0; k < 4; k++) { float2 o = k == 0 ? float2(r.x, 0.0) : k == 1 ? float2(-r.x, 0.0) : k == 2 ? float2(0.0, r.y) : float2(0.0, -r.y); half4 b = pic.sample(s, clamp(in.uv + o, in.box.xy, in.box.zw), level(0.0)); if (b.a <= half(g.y)) sum += half4(b.rgb, 1.0h); }
            if (sum.a < 0.5h) discard_fragment(); c.rgb = sum.rgb / max(sum.a, 1.0h); }          // (water hidden by a trunk: from beside it too. Until 26 December, 09:50 the moving water was read at the trunk itself: its dark side and its sunny side stood in the sea as a black bar and a pale one)
        return sh_put(in.wet > 0.5h && much > 0.5 ? pb_sea(in.uv, float4(1.0), u, pic, s) : cl_on(rg_road(c.rgb, in.gain), in.cloud), sh_plain(in.uv, dx, dy, g) * much, sh_near(in.position.z)); }
    fragment SHO sh_back_f(PF1 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4 &g [[buffer(2)]], half2 tw [[color(3)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float2 dx = dfdx(in.uv) * u.size.xy, dy = dfdy(in.uv) * u.size.xy; if (tw.y > 0.0h) discard_fragment();          // (never over what the picture sees in front)
        return sh_put(in.wet > 0.5h ? pb_sea(in.uv, float4(1.0), u, pic, s) : pic.sample(s, in.uv).rgb, sh_plain(in.uv, dx, dy, g) * u.q.x * (in.trust > 0.002h ? 2e-5 : 4e-6), -sh_near(in.position.z)); }
    fragment SHO sh_far_f(PF1 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4 &g [[buffer(2)]], half2 tw [[color(3)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float2 dx = dfdx(in.uv) * u.size.xy, dy = dfdy(in.uv) * u.size.xy; if (tw.y > 0.0h) discard_fragment();
        return sh_put(in.wet > 0.5h ? pb_sea(in.uv, float4(1.0), u, pic, s) : pic.sample(s, in.uv).rgb, sh_plain(in.uv, dx, dy, g) * u.q.x * (in.trust > 0.002h ? 2e-5 : 4e-6), -sh_near(1.0 - (1.0 - in.position.z) * 64.0)); }
    fragment SHO sh_edge_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4 &g [[buffer(2)]], half4 tc [[color(2)]], half2 tw [[color(3)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float2 dx = dfdx(in.uv) * u.size.xy, dy = dfdy(in.uv) * u.size.xy;
        half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); float e = clamp((float(c.a) - 0.06) * 1.13636, 0.0, 1.0); if (e < 0.03) discard_fragment();
        float2 pixel = 0.5 / u.size.xy, low = in.box.xy - pixel, high = in.box.zw + pixel; if (e < 0.9 && (in.uv.x < low.x || in.uv.y < low.y || in.uv.x >= high.x || in.uv.y >= high.y)) discard_fragment();
        float w = sh_plain(in.uv, dx, dy, g), was = float(tc.a); was *= was; was *= was; half3 on = cl_on(rg_road(c.rgb, in.gain), in.wet > 0.5h && u.up.w > 0.5 ? 0.0h : in.cloud); half near = sh_near(in.position.z);          // (water: its clouds' shadows are wt_frag's; laid on here too, piece by piece, they were dark squares)
        #if !defined(BEACH_OLD)
        if (in.wet > 0.5h && c.b - c.r > 0.02h && dot(c.rgb, half3(0.3h, 0.6h, 0.1h)) > 0.26h) near = 0.002h;          // (a square among leaves that shows only the sea behind them: it stood as near as they do, and before the beach every blade had a fringe of the old water)
        #endif
        if (tc.a <= 0.0h) return sh_put(on, w * e, near);
        return sh_put(mix(tc.rgb, on, half(e)), mix(was, w, e), e > 0.5 ? near : tw.y); }
    // (a breaking wave stands up to a metre over the sea's level: it was taken for land and stayed in the pictures' own still water as bars and dark green faces. What is as turquoise as only water is may stand that high. -sea-before: as it was)
    #if defined(SEA_BEFORE)
    #define SEA_HIGH(c) 0.0
    #else
    #define SEA_HIGH(c) (0.065 * smoothstep(0.10, 0.18, float(min(c.g, c.b) - c.r)))
    #endif
    struct SHL { half4 sea [[color(0)]]; half4 mean [[color(1)]]; half4 c [[color(2)]]; half2 w [[color(3)]]; float depth [[depth(any)]]; };
    vertex PBF sh_all(uint v [[vertex_id]]) { PBF o; o.position = float4(v == 1 ? 3.0 : -1.0, v == 2 ? 3.0 : -1.0, 1.0, 1.0); return o; }
    // ---- The road by itself (24 December, 21:30): one picture of it from above for the whole kilometre, 6 mm to a pixel, put together from all that the ring's pictures saw of it (playback/road.py). Where the camera is
    // swung round the car it lies under everything: no hole in it, no patches of other pictures. u.a: where it begins, metres from slice to slice, a slice's length, its right edge (metres left of the lane's middle); u.b: how wide it is, how far from the camera it is shown, the clock, the clouds
    struct RDU { float4x4 vp; float4 eye; float4 a; float4 b; };
    struct RDC { packed_float3 at; packed_float2 sl; packed_float2 dir; };
    struct RDV { float4 position [[position]]; float3 at; float2 sl; float2 dir; };
    static inline float rd_depth(float near) { return clamp(0.2 + 0.8 * (1.0 - (near * 1.03 + 0.003) * 0.3048), 0.0, 1.0); }
    vertex RDV rd_vert(uint vid [[vertex_id]], const device RDC *c [[buffer(0)]], constant RDU &u [[buffer(1)]]) { RDV r; r.at = float3(c[vid].at); r.sl = float2(c[vid].sl); r.dir = float2(c[vid].dir); r.position = u.vp * float4(r.at * 39.3700787, 1.0); r.position.z = r.position.w - 9.6; return r; }
    struct SHR { half4 mean [[color(1)]]; half2 w [[color(3)]]; float depth [[depth(any)]]; };
    fragment SHR rd_frag(RDV in [[stage_in]], constant RDU &u [[buffer(1)]], texture2d_array<half> road [[texture(0)]]) {
        constexpr sampler sm(filter::linear, mip_filter::linear, max_anisotropy(16), address::clamp_to_edge);
        float3 d = in.at - u.eye.xyz; float far = length(d), grain = fract(52.9829189 * fract(dot(in.position.xy, float2(0.06711056, 0.00583715))));
        float2 uv = float2((in.sl.y - u.a.w) / u.b.x, (in.sl.x - u.a.x) / u.a.z), dx = dfdx(uv), dy = dfdy(uv);
        if (far > u.b.y * mix(0.6, 1.0, grain) || in.sl.y < -3.18 || in.sl.y > 6.85) discard_fragment();
        float k = clamp(floor((in.sl.x - u.a.x - 0.5 * (u.a.z - u.a.y)) / u.a.y), 0.0, float(road.get_array_size() - 1)); uv.y -= k * u.a.y / u.a.z; if (uv.y < 0.0 || uv.y > 1.0) discard_fragment();
        half3 c = road.sample(sm, uv, uint(k), gradient2d(dx, dy)).rgb; if (c.g < 0.02h) discard_fragment(); float2 way = normalize(in.dir);
        float e = rg_sheen(d / far) - rg_sheen(float3(way * 0.943858, -0.330350));
        // (the air before it, and what the sheen leaves over far out, so that the sheet and the pictures beyond it are one road: fitted to 330,000 places of road in 310 pictures; without it the sheet was 2 to 9 % darker there and less blue)
        if (u.eye.w > 1.5) { float a = smoothstep(8.0, 30.0, far); e += a * (0.017 + d.x / far * (d.y < 0.0 ? 0.12 : 0.05) * d.y / far); c.b *= half(1.0 + 0.04 * a); }
        c *= mix(half(clamp(exp(e), 0.7, 1.4)), 1.0h, smoothstep(0.50h, 0.80h, c.g)); if (u.b.w > 0.0) c = cl_on(c, half(cl_take(in.at.xy, far, u.b.w, u.b.z)));
        SHR o; o.mean = half4(c, 1024.0h); half near = sh_near(in.position.z); o.w = half2(near, 0.0h); o.depth = rd_depth(float(near)); return o; }
    // Who could not have seen a thing has no say about it (25 December). The nearest picture looks past a pole that stands just outside its own frame and shows the sea there; the pole, seen by one taken
    // further off, counted nought beside it: poles, trunks and posts were half see-through or gone while the camera was swung. So: what stands nearer than what is shown, at a place that no better picture has
    // in its frame, comes over it whole; and a picture's part near its rim stays open for that. b: the pictures of this frame, best first (where it was taken, 1: it has a say, 0: it looks steeply down; its way; its right and
    // up over the tangents of half its view); e: the camera, and how many-th picture this is (under nought: all have a say, -all-say)
    struct SHF { float4 pos; float4 way; float4 right; float4 up; };
    static inline bool sh_seen(constant SHF *b, int n, float3 p) { for (int i = 0; i < n; i++) { if (b[i].pos.w < 0.5) continue; float3 q = p - b[i].pos.xyz; float z = dot(q, b[i].way.xyz); if (z > 0.05 && max(abs(dot(q, b[i].right.xyz)), abs(dot(q, b[i].up.xyz))) < 0.97 * z) return true; } return false; }
    // (is there still room before what is shown for something that none of the pictures so far has in its frame? Asked at 3.6, 6.7 and 12 m: at 6.7 alone a pole 11 m off fell into the wedge between two frames and was cut in two, 25 December, 14:00)
    static inline bool sh_lack(float shown, constant SHF *b, int n, float3 e, float3 v) { return (shown < 0.068 && !sh_seen(b, n, e + v / 0.085)) || (shown < 0.12 && !sh_seen(b, n, e + v / 0.15)) || (shown < 0.224 && !sh_seen(b, n, e + v / 0.28)); }
    // ... and what a pole or a trunk hid from it (26 December, 11:30). A palm hung in the air beside a pole: the nearest picture has the palm's place in its frame, but from there the pole stood before it, so it said "sea" with all its weight, and the two
    // beside it, which see the trunk, were outvoted. o: the poles and trunks round here (o[0].x: how many; each: where it stands, how thick it is and a hand more; measured in the pictures themselves: Playback.columns). -no-columns: as before
    static inline bool sh_hid(constant float4 *o, float2 q, float2 p) { const int n = int(o[0].x); const float2 d = p - q; const float ll = max(dot(d, d), 1e-6), l = sqrt(ll);
        for (int j = 1; j <= n; j++) { const float2 c = o[j].xy - q; const float t = dot(c, d) / ll; if (t > 0.05 && (1.0 - t) * l > 0.6 && abs(c.x * d.y - c.y * d.x) < o[j].z * l) return true; } return false; }
    // (of the first n pictures: 0: none has this place in its frame, 1: one sees it, 2: something stands before it in each that has it)
    static inline int sh_who(constant SHF *b, constant float4 *o, int n, float3 p) { int r = 0; for (int i = 0; i < n; i++) { if (b[i].pos.w < 0.5) continue; const float3 q = p - b[i].pos.xyz; const float z = dot(q, b[i].way.xyz);
        if (z > 0.05 && max(abs(dot(q, b[i].right.xyz)), abs(dot(q, b[i].up.xyz))) < 0.97 * z) { if (o[0].x < 0.5 || !sh_hid(o, b[i].pos.xy, p.xy)) return 1; r = 2; } } return r; }
    // (does this look cross, before what is shown, the narrow strip that such a thing hides from the pictures so far? There the depth stays open for the others)
    static inline bool sh_strip(float shown, constant SHF *b, constant float4 *o, int n, float3 e, float3 v) { const int m = int(o[0].x);
        for (int j = 1; j <= m; j++) for (int i = 0; i < min(n, 2); i++) { const float2 q = b[i].pos.xy - e.xy, c = o[j].xy - b[i].pos.xy; const float x = v.x * c.y - v.y * c.x; if (abs(x) < 1e-5) continue; const float t = (q.x * c.y - q.y * c.x) / x, s = (q.x * v.y - q.y * v.x) / x;
            if (s > 1.02 && t > 4.0 && t < 55.0 && t * shown * 1.12 < 1.0 && sh_who(b, o, n, e + v * t) == 2) return true; } return false; }
    fragment SHL sh_lay(PBF in [[stage_in]], constant float4 &g [[buffer(2)]], constant SHF *b [[buffer(4)]], constant float4 *e2 [[buffer(5)]], constant RGD &d [[buffer(6)]], constant float4 *poles [[buffer(7)]], half4 sea [[color(0)]], half4 mean [[color(1)]], half4 c [[color(2)]], half2 w [[color(3)]]) {
        const float4 e = e2[0]; const float least = e2[1].x, hard = e2[1].y, close = e2[1].z; float k = float(c.a), sum = float(mean.a); k *= k; k *= k; SHL o; o.c = half4(0.0h); int nth = int(e.w); float3 v = d.ahead.xyz + d.right.xyz * (in.position.x / d.ahead.w * 2.0 - 1.0) + d.up.xyz * (1.0 - in.position.y / d.right.w * 2.0); o.sea = sea;
        if (c.a <= 0.0h || (e2[2].z > 0.0 && sum <= 0.0)) { o.mean = mean; o.w = half2(w.x, 0.0h); bool shut = g.w <= close * sum; if (shut && sum <= 512.0 && nth >= 0 && g.w > 0.0 && (sh_lack(float(w.x), b, nth + 1, e.xyz, v) || sh_strip(float(w.x), b, poles, nth + 1, e.xyz, v))) shut = false; o.depth = sum > 512.0 ? rd_depth(float(w.x)) : (shut ? 0.0 : 1.0); return o; }          // (this picture shows nothing here, as in most of the frame: what comes out below, without working it out)
        // (is it water that THIS picture shows here? Asked of the mean of all, a pixel half leaf, half sea was neither: it kept the pictures' dark old water, specks and dashes all round the leaves before the live sea. 25 December. sea: the water's
        // own colour as the pictures have it, and how much of the pixel is water; what stands before it is in mean, by its own part: wt_frag puts the two together)
        half wet = 0.0h; if (d.up.w > 0.5 && v.z < -1.2e-3) { float far = (e.z - 0.1) / -v.z, near = abs(float(w.y)), off = abs(near * far - 1.0), is = far < 150.0 ? 1.0 - smoothstep(0.045 + SEA_HIGH(c), 0.09 + SEA_HIGH(c), off) : (far < 400.0 ? 1.0 - smoothstep(0.25, 0.45, off) : 1.0 - smoothstep(0.0025, 0.0040, near)); if (is > 0.0) wet = half(is * pb_wet(float3(c.rgb))); }
        const half3 water = c.rgb; c.rgb *= 1.0h - wet;
        const int who = nth > 0 && sum > 0.0 && k > 0.02 && w.y > 0.018h && w.y > w.x * 1.12h ? sh_who(b, poles, nth, e.xyz + v / float(w.y)) : 1;
        // (e2[1].w: how far a picture that only fills has still to come in, or has gone out: laid over the others at the end, as much as it would have here, and no more than it is there)
        if (e2[1].w > 0.0 && sum > 0.0) { const float all1 = k * g.x; // (over 96: a piece that one of the others put before all, for no picture so far had its place in its frame: this one has, if it leads and looks there, and then that piece is gone when it is whole)
            const int me = int(e2[2].y); const float4 at = float4(e.xyz + v / max(float(w.x), 1e-3) - b[me].pos.xyz, 0.0); const float z1 = dot(at.xyz, b[me].way.xyz); const bool sees = z1 > 0.05 && max(abs(dot(at.xyz, b[me].right.xyz)), abs(dot(at.xyz, b[me].up.xyz))) < 0.97 * z1;
            const half q1 = half((1.0 - e2[1].w) * (who == 2 || (who == 0 && w.y > 0.05h) ? 1.0 : (sum > 512.0 ? (all1 > 1.5 && w.y > w.x * 1.02h ? 1.0 : 0.0) : (sum > 96.0 ? (g.z > 1.5 && sees ? 1.0 : 0.0) : smoothstep(0.4, 0.6, all1 / (all1 + sum))))));
            const half wet1 = mix(sea.a, wet, q1); o.sea = half4(wet1 > 0.002h ? (sea.rgb * (sea.a * (1.0h - q1)) + water * (wet * q1)) / wet1 : water, wet1); o.mean = half4(mix(mean.rgb, c.rgb, q1), max(mean.a, half(min(all1, 64.0)) * q1));          // (its weight too: what counts next to nothing is taken for a guess, and sea and sand are laid over it)
            o.w = half2(q1 > 0.5h ? w.y : w.x, 0.0h); o.depth = sum > 512.0 ? (q1 > 0.5h ? 1.0 : rd_depth(float(w.x))) : (g.w <= close * sum ? 0.0 : 1.0); return o; }
        if (who == 2 || (who == 0 && w.y > 0.05h)) { o.sea = half4(water, wet); const float all0 = 64.0 * k * e2[2].x; o.mean = half4(c.rgb, half(all0)); o.w = half2(w.y, 0.0h); o.depth = g.w <= close * all0 ? 0.0 : 1.0; return o; }          // (e2[2].x: 1; where the kilometre begins again, how much of this world is on the screen)
        if (sum > 512.0) {          // the road's own sheet lies here: only what stands before it comes over it (Road: rd_frag); everything behind is not even shaded
            if (k * g.x > 1.5 && w.y > w.x * 1.02h) { o.sea = half4(water, wet); o.mean = half4(c.rgb, half(k * g.x)); o.w = half2(w.y, 0.0h); o.depth = 1.0; } else { o.mean = mean; o.w = half2(w.x, 0.0h); o.depth = rd_depth(float(w.x)); } return o; }
        const float whole = k * g.x; k = max(whole - least * sum, 0.0); float n = sum + k; half q = k > 0.0 ? half(k / n) : 0.0h;
        // (One thing is one picture's, 25 December, evening: two pictures' rough depths put the same leaf at two places a hand apart, and mixed it was two leaves, each half there. So where they do not agree how far off the thing is, the one that counts more
        // (close, e2[1].z: from where on the depth is shut. A leader that has a thing in the middle three fifths of its picture has it alone: no other leader sees there, and no filler may count more. That is a seventh less to shade than before)
        // is shown alone (softly where they count alike: a leaf's rim, half covered, was a row of dots); they are mixed only where they show the same surface: hard, e2[1].y, 0 with the camera down the road and fast)
        if (hard > 0.0 && q > 0.0h && sum > 0.0) { const float a = abs(float(w.y)), m = float(w.x), apart = hard * smoothstep(0.04, 0.08, abs(a - m) / max(max(a, m), 0.004)); q = mix(q, half(smoothstep(0.4, 0.6, whole / (whole + sum))), half(apart)); n = mix(n, max(whole, sum), apart); }
        const half wetNow = mix(sea.a, wet, q); o.sea = half4(wetNow > 0.002h ? (sea.rgb * (sea.a * (1.0h - q)) + water * (wet * q)) / wetNow : water, wetNow);
        o.mean = half4(mix(mean.rgb, c.rgb, q), half(n)); o.w = half2(mix(w.x, abs(w.y), q), 0.0h); bool shut = g.w <= close * n; if (shut && nth >= 0 && g.w > 0.0 && (sh_lack(float(o.w.x), b, nth + 1, e.xyz, v) || sh_strip(float(o.w.x), b, poles, nth + 1, e.xyz, v))) shut = false; o.depth = shut ? 0.0 : 1.0; return o; }          // (1: free for the next picture; 0: shut)
    // ---- The sea, live (Sea.swift): after all pictures are taken together, wherever what they show lies on the sea's own level
    #ifndef SEA_LOOSE
    #define SEA_LOOSE false
    #endif
    struct WTU { float4 eye; float4 place; float4 live; };
    struct WTO { half4 mean [[color(1)]]; };
    // (the eight waves of wt_frag: which way each runs, 2 pi over its length, its speed's root: until 25 December worked out again for every pixel)
    constant float4 WT_WAY[8] = { float4(0.348319738, 0.937642981, 4.83321946, 6.88577395), float4(0.927072403, -0.375549943, 2.991993, 5.41769797), float4(0.721485879, 0.692790825, 1.84799568, 4.25779727), float4(0.99964177, -0.0348902739, 1.12199738, 3.3176489), float4(0.844740486, 0.535644016, 0.661387926, 2.54719759), float4(0.99113452, 0.13473442, 0.369599135, 1.90414483), float4(0.907050228, 0.421616986, 0.174532925, 1.30849837), float4(0.96530504, 0.262082391, 0.0785398163, 0.877767394) };
    // (the sea beyond the map's edge, 330 m out and more, where only a guess is there: as bright and as blue as the pictures have it in that direction; fitted to 149,000 places of it, off by 3 to 6 of 255 in the middle)
    static inline float3 wt_far(float3 l) { const float s = dot(l, float3(-0.37489, 0.55580, 0.74198)), e = clamp(-l.z, 0.0, 0.12);
        return float3(0.5572, 0.5855, 0.6297) + float3(2.5679, 0.5341, -1.3978) * e + float3(-1.2749, -0.4510, 0.1713) * sqrt(e) + float3(0.0675, 0.0634, 0.0744) * s + float3(0.3253, 0.2437, 0.2073) * (s * s) + float3(-0.0478, 0.0317, 0.0608) * (s * s * s); }
    // (within some 150 m the pictures' own colour, not the map's: the map has the shallows brighter than they look from the road, and seen through the grass under the rail, where most pixels are half blade, half water, that
    // was a strip of bright turquoise and white specks. Measured on pictures left out: nearer to them, and calmer. -sea-map-near: the map's everywhere)
    static inline float wt_own(float far, constant WTU &u) { return fmod(u.live.w, 8.0) > 3.5 ? 0.85 * (1.0 - smoothstep(120.0, 240.0, far)) : 0.0; }
    // ---- The water of 25 December. An ocean's own spectrum as a tile (waves.bin, Experiments/SaltlineBake/playback/waves.py), looked at in four sizes that run at the speed of their waves, and far out, where a single wave is thinner than a line
    // of the picture, once more in the size that still shows. Its slope says how much sky each little face mirrors and how much of the water's own colour is seen into. Before, eight sines tinted a flat colour, and beyond 100 m they were gone:
    // a smooth blue sheet (Andrew: "the sea part is still fucked up"). -sea-old: that one.
    static inline float sw_hash(float2 p) { float3 q = fract(float3(p.x, p.y, p.x) * 0.1031); q += dot(q, float3(q.y, q.z, q.x) + 33.33); return fract((q.x + q.y) * q.z); }
    static inline float sw_noise(float2 p) { float2 i = floor(p), f = p - i, w = f * f * (3.0 - 2.0 * f); i = i - 512.0 * floor(i / 512.0);
        return 2.0 * mix(mix(sw_hash(i), sw_hash(i + float2(1.0, 0.0)), w.x), mix(sw_hash(i + float2(0.0, 1.0)), sw_hash(i + float2(1.0, 1.0)), w.x), w.y) - 1.0; }
    static inline float3 sw_sky(float z) { float e = clamp(z, 0.0, 1.0); return mix(float3(0.80, 0.87, 0.94), float3(0.27, 0.47, 0.74), smoothstep(0.0, 1.0, sqrt(e) * 1.15)); }
    #if defined(SEA_BEFORE)
    #define SW_SHARP 0.62
    #else
    #define SW_SHARP 0.85          // (0.62: sharper than a pixel can show, and it glimmered as the car drove)
    #endif
    // one look at the tile of waves: turned by (c, s), `size` metres across, running with the speed of its own waves
    static inline float3 sw_tile(float2 p, float2 dx, float2 dy, float2 r, float size, float run, float t, float2 off, texture2d<half> waves) {
        constexpr sampler ws(filter::linear, mip_filter::linear, address::repeat, max_anisotropy(8)); float k = 1.0 / size, sharp = SW_SHARP * k; float2 q = float2(dot(p, r) - run * t, dot(p, float2(-r.y, r.x))) * k + off;
        float2 gx = float2(dot(dx, r), dot(dx, float2(-r.y, r.x))) * sharp, gy = float2(dot(dy, r), dot(dy, float2(-r.y, r.x))) * sharp;
        float3 a = (float3(waves.sample(ws, q, gradient2d(gx, gy)).rgb) - 0.501961) * 8.0; return float3(r * a.x + float2(-r.y, r.x) * a.y, a.z); }
    #if defined(SEA_BEFORE)
    // what the waves do at p (metres): their slope (x, y), how high the crest is (z), how much of them is too small to be seen from here (w)
    static inline float4 sw_waves(float2 p, float2 dx, float2 dy, float t, texture2d<half> waves) {
        const float2 to = float2(0.951, 0.310), al = float2(-0.310, 0.951); float foot = max(length(dx), length(dy));
        float2 b = float2(dot(p, to), dot(p, al)) * 0.011; float n0 = sw_noise(b + float2(-0.012 * t, 5.0)), n1 = sw_noise(b * 2.7 + float2(-0.03 * t, 1.0)); float2 w = p + 5.0 * float2(n0, n1);
        float blow = 1.0 + 0.45 * n0 + 0.30 * n1;          // (cat's paws: rougher here, calmer there)
        float3 A = sw_tile(w, dx, dy, float2(0.951, 0.310), 118.0, 3.6, t, float2(0.0), waves), B = sw_tile(w, dx, dy, float2(0.990, -0.139), 43.0, 2.3, t, float2(0.37, 0.61), waves), C = sw_tile(p, dx, dy, float2(0.788, 0.616), 15.7, 1.35, t, float2(0.11, 0.83), waves), D = sw_tile(p, dx, dy, float2(0.978, 0.208), 5.3, 0.8, t, float2(0.71, 0.29), waves);
        float2 s = 0.085 * A.xy + 0.110 * B.xy + 0.115 * C.xy + 0.095 * D.xy; float h = 0.42 * A.z + 0.34 * B.z + 0.24 * C.z;
        // far out, where the single wave is thinner than a line of the picture: the same tile, larger the further away, drawn together across
        float far = smoothstep(0.8, 5.0, foot); if (far > 0.0) {
            float lod = log2(max(foot * 60.0, 64.0)), l0 = floor(lod), f = lod - l0; float3 g = float3(0.0);
            for (int k = 0; k < 2; k++) { float M = exp2(l0 + float(k)), narrow = clamp(pow(M / 90.0, 0.45), 1.0, 6.0); float2 q = float2(dot(w, to), dot(w, al) * narrow), qx = float2(dot(dx, to), dot(dx, al) * narrow), qy = float2(dot(dy, to), dot(dy, al) * narrow);
                float3 a = sw_tile(q, qx, qy, float2(1.0, 0.0), M, 0.33 * sqrt(M), t, float2(0.13, 0.57) * (l0 + float(k)), waves); g += (k == 0 ? 1.0 - f : f) * a; }
            s += to * ((SEA_LOOSE ? 0.150 : 0.110) * far * g.x); h += 0.5 * far * g.z; }
        s *= blow; float seen = clamp(1.2 - 0.33 * log2(1.0 + foot * 3.0), 0.0, 1.0); return float4(s, h * blow, 0.004 + 0.020 * (1.0 - seen) * blow); }
    // base: the mean colour of the water here (the pictures', or the map's); v: from the eye to it; shade: what the clouds take
    static inline float3 sw_colour(float3 v, float4 w, float3 base, float shade) {
        float3 V = -normalize(v), sun = float3(-0.37489, 0.55580, 0.74198), n = normalize(float3(-w.xy, 1.0)); float ruff = sqrt(w.w);
        float nv = max(dot(n, V), 0.0), a = sqrt(nv * nv + 0.5 * w.w), b = sqrt(V.z * V.z + 0.5 * w.w + 0.006), f1 = 1.0 - a, f0 = 1.0 - b, q1 = f1 * f1, q0 = f0 * f0; f1 = 0.02 + 0.98 * q1 * q1 * f1; f0 = 0.02 + 0.98 * q0 * q0 * f0;
        float3 R = n * (2.0 * dot(n, V)) - V, body = base * float3(0.45, 0.78, 0.88), s1 = sw_sky(abs(R.z) + 0.5 * ruff), s0 = sw_sky(V.z + 0.5 * ruff + 0.05);
        float3 c = base + (f1 * s1 - f0 * s0) - body * (f1 - f0); c *= 1.0 + clamp(0.055 * w.z, -0.12, 0.16); c = max(c, base * 0.42);          // (a crest lets light through, a trough lies in its own shade)
        float3 H = normalize(sun + V); float2 need = -H.xy / max(H.z, 0.05) - w.xy; float s2 = 0.006 + 0.7 * w.w, pr = 0.006 / s2 * exp(-dot(need, need) / (2.0 * s2)); c += (1.0 - shade) * float3(1.0, 0.97, 0.90) * min(1.1 * pr, 0.6);
        float cap = smoothstep(1.55, 2.3, w.z); c = mix(c, float3(0.90, 0.94, 0.96) * (1.0 - 0.3 * shade), 0.75 * cap);          // (here and there a crest breaks)
        return c; }
    // what the water shows at p (metres), seen along v; D: how far it is from the shore (m), seen: what the pictures show there
    static inline float3 wt_water(float3 v, float2 p, float2 dx, float2 dy, float D, float3 seen, constant WTU &u, texture2d<half> map, texture2d<half> waves) {
        constexpr sampler sm(filter::linear, mip_filter::linear, address::clamp_to_edge); float t = u.eye.w;
        float foot = 0.5 * sqrt(max(dot(dx, dx), dot(dy, dy))); const float2 to = float2(0.951, 0.310); float2 h = v.xy / max(length(v.xy), 1e-6);
        float r0 = sin(0.013 * p.x - 0.021 * p.y + 0.9) + 0.6 * sin(0.047 * p.y + 0.019 * p.x + 0.11 * t), r1 = sin(0.19 * p.x + 0.11 * p.y + 1.3 * r0 + 0.35 * t) + 0.7 * sin(-0.13 * p.x + 0.23 * p.y - 0.27 * t + 2.0);
        const float4 W[8] = { float4(1.3, 0.075, 0.9, 0.3), float4(2.1, 0.08, -0.7, 2.0), float4(3.4, 0.085, 0.45, 1.1), float4(5.6, 0.085, -0.35, 4.0), float4(9.5, 0.08, 0.25, 0.7), float4(17.0, 0.07, -0.18, 3.1), float4(36.0, 0.055, 0.12, 4.4), float4(80.0, 0.035, -0.05, 0.6) }; float2 slope = float2(0.0); float crest = 0.0; const bool live2 = u.live.w > 7.5;          // (length, slope, turned from the way to the shore, beginning)
        if (!live2) for (int k = 0; k < 8; k++) { float shows = 1.0 - smoothstep(0.25, 0.6, foot / W[k].x); if (shows <= 0.0) continue; float kk = WT_WAY[k].z, sp = WT_WAY[k].w * t; float2 r = WT_WAY[k].xy;
            float al = dot(p, float2(-r.y, r.x)), on = kk * dot(p, r), th = on - sp + W[k].w + sin(0.21 * kk * al + 2.0 * W[k].w + 0.8 * r1) + 0.8 * r1, g = sin(0.17 * kk * al - 0.11 * on + 0.4 * sp + 1.7 * r0 + W[k].w); g = (0.35 + 0.65 * g * g) * W[k].y * shows;
            float si = sin(th); slope += r * (g * cos(th) * (1.0 + 0.6 * si)); crest += g * si; }
        // its colour: the map's, drifting to the shore, twice over and fading into one another; far out what the pictures show
        float a = fract(t * 0.2 + 0.16 * sin(0.031 * p.x + 0.047 * p.y) + 0.12 * sin(0.083 * p.y - 0.061 * p.x + 1.0)), b = fract(a + 0.5), wa = 1.0 - abs(2.0 * a - 1.0); float2 gx = dx * u.place.zw, gy = dy * u.place.zw;
        float3 base = mix(float3(map.sample(sm, (p - to * (5.0 * (b - 0.5)) - u.place.xy) * u.place.zw, gradient2d(gx, gy)).rgb), float3(map.sample(sm, (p - to * (5.0 * (a - 0.5)) - u.place.xy) * u.place.zw, gradient2d(gx, gy)).rgb), wa);
        float known = smoothstep(-212.0, -180.0, p.x) * smoothstep(3442.0, 3455.0, p.y) * (1.0 - smoothstep(4540.0, 4558.0, p.y)); 
        // (what the pictures show there, but no further from the sea's one colour than a shade: every picture has its water a little lighter or darker, and at their borders the live sea stood in rectangles, 25 December, 19:40. -sea-loose: as it was)
        { const float out = (u.eye.z - 0.1) / max(-v.z, 1e-5), d = SEA_LOOSE ? 1.0 : mix(0.14, 0.025, smoothstep(35.0, 110.0, out) * smoothstep(6.0, 20.0, D)); const float3 one = mix(wt_far(normalize(v)), base, known); base = mix(clamp(seen, one - d, one + d), base, known * (1.0 - wt_own(out, u))); }
        float shade = u.live.y > 0.0 ? cl_take(p, length(p - u.eye.xy), u.live.y, t) : 0.0; float m = clamp(dot(slope, h) * 3.2, -1.0, 1.0); float3 c = live2 ? sw_colour(v, sw_waves(p, dx, dy, t, waves), base, shade) : m > 0.0 ? base * (1.0 - float3(0.45, 0.26, 0.20) * (0.75 * m)) : mix(base, float3(0.80, 0.87, 0.93), -0.42 * m);
        // the breakers: crests that run in, higher and whiter the nearer the shore; behind each a sheet of foam
        if (D < 36.0) { float n = sin(0.055 * p.y + 0.7 * sin(0.021 * p.y + 1.0)) + 0.5 * sin(0.17 * p.y + 0.09 * p.x + 0.2 * t), ph = 6.2831853 * (D / 15.0 + t / 6.2) + 1.3 * n, cr = exp(5.0 * (cos(ph) - 1.0)), grow = (1.0 - smoothstep(6.0, 34.0, D)) * smoothstep(-1.0, 4.0, D);
            float tear = 0.5 + 0.5 * sin(1.9 * p.y + 2.3 * sin(0.8 * p.x + t) + 1.1 * r1) * sin(0.63 * p.y - 1.4 * sin(1.3 * p.x - 0.6 * t) + 3.0 * r0), foam = cr * grow * smoothstep(0.12, 0.75, tear * 0.75 + 0.45 * cr * (1.0 - smoothstep(4.0, 24.0, D))), trail = exp(1.6 * (cos(ph - 0.9) - 1.0)) * grow * 0.35 * smoothstep(0.45, 0.8, tear);
            c *= 1.0 - 0.38 * exp(6.0 * (cos(ph + 0.55) - 1.0)) * grow * float3(1.0, 0.70, 0.75); c = mix(c, float3(0.93, 0.95, 0.96), min(foam + trail, 0.95)); }
        c = mix(c, float3(0.93, 0.95, 0.96), 0.55 * known * smoothstep(0.17, 0.30, crest));
        if (live2) return clamp(c, 0.0, 1.0) * mix(float3(1.0), float3(0.70, 0.74, 0.80), shade); float3 hv = normalize(float3(-0.37489, 0.55580, 0.74198) - normalize(v)); float gl = max(dot(normalize(float3(-1.7 * slope, 1.0)), hv), 0.0); gl *= gl; gl *= gl; gl *= gl; gl *= gl; gl *= gl; gl = gl * gl * gl; gl *= gl; c += 0.8 * gl * (1.0 - shade);          // (the sun's glitter: to the power of 192)
        c = clamp(c, 0.0, 1.0) * mix(float3(1.0), float3(0.70, 0.74, 0.80), shade); return c; }
    #else
    // ---- 25 December, night: near the camera four sizes of waves, each only as long as one of its waves is wider than a pixel is deep (beyond 300 m not one of them is looked up); far out what an eye there has: fine short crests, that lie across the way it
    // looks, a few pixels long, and less and less of them, until in the haze before the horizon the water is one soft colour. Before, the far waves lay across the WIND: seen along them they were hard stripes over the whole frame, seen across them nothing.
    // -sea-before: the water as it was on 25 December, 20:00
    static inline float4 sw_waves(float2 p, float2 dx, float2 dy, float2 way, float out, float t, texture2d<half> waves) {
        const float2 to = float2(0.951, 0.310), al = float2(-0.310, 0.951); const float foot = max(length(dx), length(dy));
        const float2 b = float2(dot(p, to), dot(p, al)) * 0.011; const float n0 = sw_noise(b + float2(-0.012 * t, 5.0)) * (1.0 - smoothstep(14.0, 40.0, foot)), n1 = foot < 14.0 ? sw_noise(b * 2.7 + float2(-0.03 * t, 1.0)) * (1.0 - smoothstep(5.0, 14.0, foot)) : 0.0; const float2 w = p + 5.0 * float2(n0, n1);
        const float blow = 1.0 + 0.45 * n0 + 0.30 * n1;          // (cat's paws: rougher here, calmer there)
        const float ka = 1.0 - smoothstep(6.0, 16.0, foot), kb = 1.0 - smoothstep(3.0, 7.0, foot), kc = 1.0 - smoothstep(1.4, 3.6, foot), kd = 1.0 - smoothstep(0.6, 1.5, foot);
        float2 s = float2(0.0); float h = 0.0, lost = 0.0;
        if (ka > 0.0) { const float3 A = sw_tile(w, dx, dy, float2(0.951, 0.310), 118.0, 3.6, t, float2(0.0), waves); s += 0.080 * ka * A.xy; h += 0.42 * ka * A.z; }
        if (kb > 0.0) { const float3 B = sw_tile(w, dx, dy, float2(0.990, -0.139), 43.0, 2.3, t, float2(0.37, 0.61), waves); s += 0.100 * kb * B.xy; h += 0.34 * kb * B.z; }
        if (kc > 0.0) { const float3 C = sw_tile(p, dx, dy, float2(0.788, 0.616), 15.7, 1.35, t, float2(0.11, 0.83), waves); s += 0.110 * kc * C.xy; h += 0.24 * kc * C.z; }
        if (kd > 0.0) { const float3 E = sw_tile(p, dx, dy, float2(0.978, 0.208), 5.3, 0.8, t, float2(0.71, 0.29), waves); s += 0.095 * kd * E.xy; }
        const float far = smoothstep(70.0, 220.0, out), calm = 1.0 - smoothstep(500.0, 2600.0, out); if (far * calm > 0.0) {
            // (its own axes: along the look and across it, in steps of a sixteenth of the round, one fading into the next; as deep as the footprint of a pixel grows, as wide as the distance)
            const float turn = atan2(-way.y, -way.x) * 5.0929582 + 64.0, i0 = floor(turn), f0 = smoothstep(0.34, 0.66, turn - i0), lod = 2.0 * log2(out * 0.01), l0 = floor(lod), f1 = smoothstep(0.34, 0.66, lod - l0); const float2 q = p - to * (5.0 * t); float g = 0.0, u0 = 0.0, sum = 0.0;
            for (int k = 0; k < 4; k++) { const float i = i0 + float(k & 1), l = l0 + float(k >> 1), kk = ((k & 1) != 0 ? f0 : 1.0 - f0) * ((k & 2) != 0 ? f1 : 1.0 - f1); if (kk < 0.02) continue; const float an = (i - 64.0) * 0.19634954; const float2 r = float2(cos(an), sin(an)), c = float2(-r.y, r.x), size = float2(1.0 / (38.0 * exp2(l)), 1.0 / (17.0 * exp2(0.5 * l)));
                constexpr sampler ws(filter::linear, mip_filter::linear, address::repeat, max_anisotropy(4)); const float2 at = float2(dot(q, r), dot(q, c)) * size + float2(0.37 * i, 0.61 * i + 0.23 * l); const float2 gx = float2(dot(dx, r), dot(dx, c)) * size, gy = float2(dot(dy, r), dot(dy, c)) * size;
                const float3 a = (float3(waves.sample(ws, at, gradient2d(gx, gy)).rgb) - 0.501961) * 8.0; g += kk * a.x; u0 += kk * a.z; sum += kk * kk; }
            sum = far * calm / sqrt(max(sum, 0.05)); s += way * (0.105 * sum * g); h += 0.40 * sum * u0; lost = far * (1.0 - calm); }
        s *= blow; const float seen = clamp(1.2 - 0.33 * log2(1.0 + foot * 3.0), 0.0, 1.0); return float4(s, h * blow, 0.004 + 0.020 * (1.0 - seen) * blow + 0.010 * lost); }
    // the haze over the sea, where it meets the sky: the sky's own colour just above the horizon (measured over 40 places of the pictures; h: the way of the look, level)
    static inline float3 sw_haze(float2 h) { return float3(0.612, 0.625, 0.668) + float3(0.050, 0.072, 0.084) * dot(h, float2(-0.5592, 0.8290)); }
    static inline float3 sw_colour(float3 v, float2 way, float out, float4 w, float3 base, float shade) {
        float3 V = -normalize(v), sun = float3(-0.37489, 0.55580, 0.74198), n = normalize(float3(-w.xy, 1.0)); float ruff = sqrt(w.w);
        float nv = max(dot(n, V), 0.0), a = sqrt(nv * nv + 0.5 * w.w), b = sqrt(V.z * V.z + 0.5 * w.w + 0.006), f1 = 1.0 - a, f0 = 1.0 - b, q1 = f1 * f1, q0 = f0 * f0; f1 = 0.02 + 0.98 * q1 * q1 * f1; f0 = 0.02 + 0.98 * q0 * q0 * f0;
        float3 R = n * (2.0 * dot(n, V)) - V, body = base * float3(0.45, 0.78, 0.88), s1 = sw_sky(abs(R.z) + 0.5 * ruff), s0 = sw_sky(V.z + 0.5 * ruff + 0.05);
        float3 c = base + (f1 * s1 - f0 * s0) - body * (f1 - f0); c *= 1.0 + clamp(0.055 * w.z, -0.12, 0.16); c = max(c, base * 0.42);          // (a crest lets light through, a trough lies in its own shade)
        c = mix(c, sw_haze(way), 0.85 * (1.0 - exp(-out * out / 6.0e6 - out / 9000.0)));
        float3 H = normalize(sun + V); const float2 tilt = -H.xy / max(H.z, 0.05), need = tilt - 2.4 * w.xy; c += (1.0 - shade) * float3(1.0, 0.97, 0.90) * (0.07 * exp(-dot(tilt, tilt) / 0.085) + 0.62 * exp(-dot(need, need) / 0.022) * exp(-out / 1500.0));          // (the sun's glitter: a soft light on the water under the sun, and sparks on what stands just as steep as it must there)
        float cap = smoothstep(1.55, 2.3, w.z); c = mix(c, float3(0.90, 0.94, 0.96) * (1.0 - 0.3 * shade), 0.75 * cap * (1.0 - smoothstep(300.0, 700.0, out)));          // (here and there a crest breaks)
        return c; }
    static inline float3 wt_water(float3 v, float2 p, float2 dx, float2 dy, float D, float3 seen, constant WTU &u, texture2d<half> map, texture2d<half> waves) {
        constexpr sampler sm(filter::linear, mip_filter::linear, address::clamp_to_edge); const float t = u.eye.w, len = max(length(v.xy), 1e-6), out = length(p - u.eye.xy); const float2 way = v.xy / len;
        // its colour: near by the pictures', further out the map's; beyond the map the one the pictures have in that direction, which hides the borders of the single pictures
        const float known = smoothstep(-212.0, -180.0, p.x) * smoothstep(3442.0, 3455.0, p.y) * (1.0 - smoothstep(4540.0, 4558.0, p.y)), own = known * (1.0 - wt_own(out, u)); float3 one = known < 1.0 ? wt_far(normalize(v)) : float3(0.0), base = seen;
        if (known > 0.0) { const float3 m = float3(map.sample(sm, (p - u.place.xy) * u.place.zw, gradient2d(dx * u.place.zw, dy * u.place.zw)).rgb); one = known < 1.0 ? mix(one, m, known) : m; }
        { const float d = SEA_LOOSE ? 1.0 : mix(0.12, 0.012, smoothstep(35.0, 110.0, out) * smoothstep(6.0, 20.0, D)); base = mix(clamp(seen, one - (SEA_LOOSE ? 1.0 : 0.6 * d), one + d), one, own); base = mix(float3(dot(base, float3(0.3, 0.6, 0.1))), base, 1.0 + 0.16 * smoothstep(8.0, 40.0, D)); }
        const float shade = 0.0; float3 c = sw_colour(v, way, out, u.live.w > 7.5 ? sw_waves(p, dx, dy, way, out, t, waves) : float4(0.0, 0.0, 0.0, 0.012), base, shade);
        // (no clouds' shadows here: two hundred metres across, they are one to five lines of the picture high from 500 m on. They were the hard dark stripes before the horizon, and lay under no cloud that could be seen)
        // the breakers: crests that run in, higher and whiter the nearer the shore; behind each a sheet of foam
        if (D < 36.0) { const float r0 = sin(0.013 * p.x - 0.021 * p.y + 0.9) + 0.6 * sin(0.047 * p.y + 0.019 * p.x + 0.11 * t), r1 = sin(0.19 * p.x + 0.11 * p.y + 1.3 * r0 + 0.35 * t) + 0.7 * sin(-0.13 * p.x + 0.23 * p.y - 0.27 * t + 2.0);
            float n = sin(0.055 * p.y + 0.7 * sin(0.021 * p.y + 1.0)) + 0.5 * sin(0.17 * p.y + 0.09 * p.x + 0.2 * t), ph = 6.2831853 * (D / 15.0 + t / 6.2) + 1.3 * n, cr = exp(5.0 * (cos(ph) - 1.0)), grow = (1.0 - smoothstep(6.0, 34.0, D)) * smoothstep(-1.0, 4.0, D);
            float tear = 0.5 + 0.5 * sin(1.9 * p.y + 2.3 * sin(0.8 * p.x + t) + 1.1 * r1) * sin(0.63 * p.y - 1.4 * sin(1.3 * p.x - 0.6 * t) + 3.0 * r0), foam = cr * grow * smoothstep(0.12, 0.75, tear * 0.75 + 0.45 * cr * (1.0 - smoothstep(4.0, 24.0, D))), trail = exp(1.6 * (cos(ph - 0.9) - 1.0)) * grow * 0.35 * smoothstep(0.45, 0.8, tear);
            c *= 1.0 - 0.38 * exp(6.0 * (cos(ph + 0.55) - 1.0)) * grow * float3(1.0, 0.70, 0.75); c = mix(c, float3(0.93, 0.95, 0.96), min(foam + trail, 0.95));
            // (and at the very edge the water runs up and falls back over the wet sand, a thin white line before it)
            if (D < 7.0) { const float up = 2.6 + 1.7 * sin(1.0134 * t + 0.09 * p.y + 1.3 * n) + 0.5 * r1, thin = 1.0 - smoothstep(up - 0.4, up + 1.6, D), line = exp(-3.0 * abs(D - up)); c = mix(c, float3(0.56, 0.56, 0.50), 0.22 * thin); c = mix(c, float3(0.94, 0.95, 0.95), 0.75 * line * (0.4 + 0.6 * tear)); } }
        return clamp(c, 0.0, 1.0) * mix(float3(1.0), float3(0.70, 0.74, 0.80), shade); }
    #endif
    // Boats and buoys (their hulls are blue enough to be taken for water, and the waves ran over them: they were gone as the car stopped): clearly darker or redder than the map's sea at that place, or white far from the shore where the map has no foam
    static inline float wt_sea_only(float3 seen, float2 p, float2 dx, float2 dy, float D, constant WTU &u, texture2d<half> map) {
        if (fmod(u.live.w, 2.0) < 0.5) return 1.0; constexpr sampler sm(filter::linear, mip_filter::linear, address::clamp_to_edge); float known = smoothstep(-212.0, -180.0, p.x) * smoothstep(3442.0, 3455.0, p.y) * (1.0 - smoothstep(4540.0, 4558.0, p.y)); if (known <= 0.0) return 1.0;
        float3 b = float3(map.sample(sm, (p - u.place.xy) * u.place.zw, gradient2d(dx * u.place.zw, dy * u.place.zw)).rgb), off = seen - b; float dark = -(off.x + off.y + off.z) / 3.0, red = off.x - off.z, white = D > 30.0 ? min(off.x, min(off.y, off.z)) : 0.0;
        #if defined(SEA_BEFORE)
        const float hull = 1.0;
        #else
        const float hull = 1.0 - smoothstep(-0.02, 0.03, seen.y - seen.z) * smoothstep(0.10, 0.20, seen.y - seen.x); dark *= hull;          // (green, and nowhere near red: a wave's own steep face, frozen in the pictures. Not a hull)
        #endif
        // (far from the shore only what no water looks like: a dark hull, wood, white paint. A piece merely lighter or darker than the map stayed the picture's own, a still rectangle in the live sea)
        const float strict = max(max(hull * (1.0 - smoothstep(0.32, 0.40, (seen.x + seen.y + seen.z) / 3.0)), smoothstep(0.10, 0.18, red)), smoothstep(0.80, 0.88, min(seen.x, min(seen.y, seen.z)))), old = max(max(smoothstep(0.11, 0.18, dark), smoothstep(0.10, 0.18, red)), smoothstep(0.20, 0.30, white));
        return 1.0 - known * (SEA_LOOSE ? old : mix(old, strict, smoothstep(12.0, 24.0, D))); }
    // is it water, by its colour? Well out from the shore a pixel with a little of a leaf in it is water too: it kept the picture's own, a grey or white speck beside every leaf before the live sea
    static inline float sw_wet(float3 seen, float D) {
        #if defined(SEA_BEFORE)
        return pb_wet(seen);
        #else
        return max(pb_wet(seen), smoothstep(0.0, 0.06, seen.z - seen.x) * smoothstep(20.0, 40.0, D));
        #endif
    }
    // (coast:)
    // ---- The beach and the sea's edge, live (26 December 2026, playback/coast.py: coast.bin). Andrew, 25 December, 23:48: "The beach is not good ... It's not like a real beach, sea or something." The pictures' shore was a slab of sand three
    // metres high that hid the water's edge; in blocks at that where they are rough. So its shape is laid anew: sand that runs down to a line (coast: how far seaward of it, how much of the shore the road sees there), a shelf with a bar under
    // the water, a swell whose crests rise, break here and not there, and run up the sand as thin sheets with a rim of lace; the sand they leave is dark and mirrors the sky until it dries. All of it is worked out in the world, at the place
    // where the look meets it, so it stands still while the camera turns. What stands before it stays the pictures'. -beach-old: as before
    static inline float2 co_map(float2 p, texture2d<float> coast) { constexpr sampler cs(filter::linear, address::clamp_to_edge); 
        #if defined(SEA_SHORT)
        float2 m = coast.sample(cs, (p - float2(-210.0, 3300.0)) * float2(0.0026315789, 0.00051020408), level(0.0)).rg; return float2(m.x * 320.0 - 64.0, m.y); }
        #else
        const float y = clamp(p.y, 3300.5, 4699.5); const float2 m = coast.sample(cs, float2(p.x + 210.0, y - 3300.0) * float2(0.0026315789, 0.00051020408), level(0.0)).rg; const float s = m.x * 320.0 - 64.0;
        return float2(s, m.y * (1.0 - clamp(abs(p.y - y) * 0.025, 0.0, 1.0) * (1.0 - smoothstep(110.0, 170.0, s)))); }          // (beyond the map's ends: the open sea goes on, a shore does not. Until 26 December the slab's picture under the map was read there: no sea; so from some 900 m on the pictures' own still, pale sea stood below the horizon, with a hard edge)
        #endif
    // the pictures' own slab of sand: is what they show at p, z high, that sand? (a stone on it is not: it stays)
    static inline float co_slab(float2 p, float z, texture2d<float> coast) { if (p.y < 3441.0 || p.y > 3999.0 || z > 5.2) return 0.0; constexpr sampler cs(filter::linear, address::clamp_to_edge); const float2 h = coast.sample(cs, (p - float2(-210.0, 2040.0)) * float2(0.0026315789, 0.00051020408), level(0.0)).rg; return h.y * (1.0 - smoothstep(0.30, 0.55, z - 8.0 * h.x)); }
    static inline float co_land(float s) { return 0.1 + 3.2 * (1.0 - exp(0.0115 * min(s, 0.0))); }
    static inline float co_deep(float s) { float a = max(s, 0.0), o = max(a - 62.0, 0.0), b = (a - 47.0) / 12.0; return min(1.7 * (1.0 - exp(-0.050 * a)) - 0.65 * exp(-b * b) + 0.00065 * o * o, 30.0); }
    // the swell: at which part of its way the wave is (whole numbers: crests), one every 7.5 seconds, 2 m a second near the sand, 3 to 4 further out
    #define CO_T 7.5
    static inline float co_out(float s) { return log(1.0 + 0.0114 * max(s, -20.0)) / 0.16; }
    static inline float co_way(float2 p, float s, float t) { return t / CO_T + co_out(s) + 0.34 * sin(0.041 * p.y + 1.3 * sin(0.017 * p.y)) + 0.13 * sin(0.13 * p.y + 0.05 * p.x + 1.0) + 0.30 * sw_noise(float2(p.y * 0.031, 0.013 * t)); }
    static inline float co_much(float2 p, float m, float wide) { float k = m - 512.0 * floor(m / 512.0); return 0.5 + 0.5 * sw_noise(float2(p.y / wide + 13.7 * k, 0.37 + 5.3 * k)); }
    static inline float co_size(float s) { float a = (s - 48.0) / 20.0, b = (s - 16.0) / 9.0; return (0.24 + 0.90 * exp(-a * a) + 0.78 * exp(-b * b)) * (1.0 - smoothstep(95.0, 170.0, s)) * smoothstep(-1.0, 4.0, s); }
    // how white a breaker is: its roll, from the foot of its front to a little behind its crest; the carpet it leaves; the dark hollow before it
    static inline float3 co_break(float2 p, float s, float f, float m, float torn) { const float far0 = 3.0 + 80.0 * smoothstep(0.06, 0.72, co_much(p, m, 31.0)) + 20.0 * torn, far1 = 3.0 + 80.0 * smoothstep(0.06, 0.72, co_much(p, m + 1.0, 31.0)) + 20.0 * torn, all = 0.10 + 0.90 * (1.0 - smoothstep(2.0, 9.0, s)), b0 = (1.0 - smoothstep(far0 - 3.0, far0 + 2.0, s)) * max(all, smoothstep(0.26, 0.50, co_much(p, m + 7.0, 13.0) + 0.9 * torn)), b1 = (1.0 - smoothstep(far1 - 3.0, far1 + 2.0, s)) * max(all, smoothstep(0.26, 0.50, co_much(p, m + 8.0, 13.0) + 0.9 * torn));          // (and in between it holds here and there: gaps of some metres)
        #if !defined(BEACH_NOON)
        // (where a wave has only begun to break its white is thin, at the very crest; it grows down the front and behind over the next eleven metres: until 26 December, noon, each roller began and ended with a straight cut, a white bar)
        const float g0 = clamp((far0 + 2.0 - s) / 11.0, 0.0, 1.0), g1 = clamp((far1 + 2.0 - s) / 11.0, 0.0, 1.0), foot1 = mix(0.985, 0.865, g1) - 0.18 * torn;
        return float3(max(b0 * (1.0 - smoothstep(0.10 * g0, 0.02 + 0.22 * g0, f + 0.16 * torn)), b1 * smoothstep(foot1, foot1 + 0.030, f + 0.08 * torn)), b0 * g0 * exp(-max(f - 0.14, 0.0) / 0.34), b1 * smoothstep(foot1 - 0.105, foot1 - 0.005, f) * (1.0 - smoothstep(foot1, foot1 + 0.04, f))); }
        #else
        return float3(max(b0 * (1.0 - smoothstep(0.10, 0.24, f + 0.16 * torn)), b1 * smoothstep(0.865, 0.905, f + 0.08 * torn)), b0 * exp(-max(f - 0.14, 0.0) / 0.34), b1 * smoothstep(0.76, 0.86, f) * (1.0 - smoothstep(0.865, 0.905, f))); }
        #endif

    static inline float3 co_sand(float2 p, float2 dx, float2 dy, float s, texture2d<half> grit) {
        constexpr sampler gs(filter::linear, mip_filter::linear, address::repeat, max_anisotropy(8)); const float2 fine = float2(0.047, 0.061);          // (26 December, 16:50: not drawn out toward the sea any more: 0.017 to 0.083 looked smudged)
        const float4 a = float4(grit.sample(gs, p * fine, gradient2d(dx * fine, dy * fine))), b = float4(grit.sample(gs, float2(p.y, -p.x) * 0.021, gradient2d(float2(dx.y, -dx.x) * 0.021, float2(dy.y, -dy.x) * 0.021)));
        const float near1 = 1.0 - 0.72 * smoothstep(0.03, 0.30, length(dy) + length(dx)); float3 c = mix(float3(0.772, 0.730, 0.660), float3(0.872, 0.842, 0.782), 0.60 * b.g + 0.40 * a.g); c *= 1.0 + near1 * (0.40 * (a.b - 0.502) + 0.30 * (b.b - 0.502));          // (far off, where a hollow is thinner than a line of the picture, its light and shade smeared into stripes)
        { const float2 r1 = float2(0.8 * p.x + 0.6 * p.y, 0.8 * p.y - 0.6 * p.x) * 0.23, rx = float2(0.8 * dx.x + 0.6 * dx.y, 0.8 * dx.y - 0.6 * dx.x) * 0.23, ry = float2(0.8 * dy.x + 0.6 * dy.y, 0.8 * dy.y - 0.6 * dy.x) * 0.23; const float4 g = float4(grit.sample(gs, r1, gradient2d(rx, ry))); c *= 1.0 + 0.42 * (g.b - 0.502) + 0.10 * (g.g - 0.5); }          // (footprints and ripples close by)
        #if !defined(BEACH_NOON)
        // (what high water left: a line of weed and driftwood, an older and paler one above it, shells and pebbles between them; each at least as wide as the pixel, and paler for it: thinner than that they glimmer as the car drives. Above the damp
        // sand the ridge that high water throws up: the side toward the sea and the sun light, the one behind it in its own shade; and the horns and bays between them)
        const float n = 1.6 * (b.g - 0.5) + 0.7 * sin(0.21 * p.y + 1.3 * sin(0.083 * p.y)), foot = 0.7 * max(length(dx), length(dy)), w1 = sqrt(1.44 + foot * foot), w2 = sqrt(2.56 + foot * foot), l1 = (s + 20.5 + 2.6 * n) / w1, l2 = (s + 36.0 + 4.0 * n) / w2, r1 = (s + 24.5 + 2.6 * n) / 5.0, r2 = (s + 15.0 + 3.0 * n) / 5.0;
        // (broad patches: damp pans the last high tide left, pale dry drift between them; and where a truck went along the beach, two ruts, a track's width apart)
        const float wide = float(grit.sample(gs, p * 0.0113, gradient2d(dx * 0.0113, dy * 0.0113)).g), pan = smoothstep(0.52, 0.86, 0.75 * wide + 0.25 * a.g) * smoothstep(-78.0, -50.0, s) * (1.0 - smoothstep(-30.0, -20.0, s)); c *= mix(float3(1.03), float3(0.90, 0.885, 0.86), pan);
        const float at = s + 41.0 + 5.5 * sin(0.0230 * p.y + 0.8) + 2.0 * sin(0.061 * p.y), rut = abs(abs(at) - 0.82), rw = sqrt(0.030 + 0.30 * foot * foot), dent = (0.173 / rw) * exp(-rut * rut / (rw * rw)) * (0.55 + 0.45 * smoothstep(0.25, 0.6, b.r)); c *= 1.0 - 0.42 * dent;
        c *= 1.0 + (0.45 + 0.75 * a.g) * (0.085 * exp(-r2 * r2) - 0.150 * exp(-r1 * r1)) + 0.055 * sin(0.33 * p.y + 1.9 * n) * smoothstep(-48.0, -30.0, s) * (1.0 - smoothstep(-26.0, -14.0, s));
        const float weed = exp(-l1 * l1) * (1.2 / w1) * smoothstep(0.42, 0.66, 0.5 * a.r + 0.5 * b.r) + 0.60 * exp(-l2 * l2) * (1.6 / w2) * smoothstep(0.50, 0.72, 0.4 * a.r + 0.6 * b.r);
        #else
        // (what high water left: a line of weed and driftwood, an older and paler one above it, shells and pebbles between them)
        const float n = 1.6 * (b.g - 0.5) + 0.7 * sin(0.21 * p.y + 1.3 * sin(0.083 * p.y)), l1 = (s + 20.5 + 2.6 * n) / 1.2, l2 = (s + 36.0 + 4.0 * n) / 1.6; const float weed = exp(-l1 * l1) * smoothstep(0.35, 0.75, a.r) + 0.55 * exp(-l2 * l2) * smoothstep(0.5, 0.85, a.r);
        #endif
        c = mix(c, float3(0.235, 0.185, 0.120), min(0.85 * weed, 0.9)); const float grain = (a.a - 0.502) * (0.6 + 0.9 * smoothstep(-40.0, -14.0, s)); c = mix(c, float3(0.30, 0.245, 0.175), 0.85 * smoothstep(0.10, 0.34, 0.502 - b.a) * smoothstep(-75.0, -45.0, s) * (1.0 - smoothstep(-16.0, -10.0, s))); return c + (grain > 0.0 ? float3(0.30, 0.30, 0.30) : float3(0.95, 0.92, 0.85)) * grain; }
    // the light that comes back out of the water: the sand under it, which the water takes the red from, and the water itself
    static inline float3 co_under(float deep, float dark) { const float3 sand = float3(0.80, 0.74, 0.62) * mix(1.0, 0.42, dark), take = exp(-2.3 * deep * float3(0.40, 0.066, 0.052)); return sand * take + mix(float3(0.010, 0.285, 0.325), float3(0.012, 0.135, 0.300), smoothstep(1.5, 11.0, deep)) * (1.0 - exp(-0.46 * deep)); }
    // the water at s metres from the sand: near it what the bottom gives it, far out the open sea as the pictures have it. zone comes back less where a boat lies
    static inline float3 co_open(float3 v, float2 p, float2 dx, float2 dy, float2 way, float out, float s, float broad, float3 seen, thread float &zone, constant WTU &u, texture2d<half> map, texture2d<half> waves) {
        constexpr sampler sm(filter::linear, mip_filter::linear, address::clamp_to_edge); const float open = max(smoothstep(80.0, 330.0, s), smoothstep(300.0, 900.0, out)), graze = 1.0 + v.z / length(v), g2 = graze * graze; float3 base = float3(0.0), one = base;
        if (open < 1.0) { const float weed = smoothstep(0.62, 0.80, broad) * smoothstep(14.0, 26.0, s) * (1.0 - smoothstep(110.0, 160.0, s)); base = mix(co_under(co_deep(s) * (0.85 + 0.35 * broad), weed), float3(0.655, 0.735, 0.820), 0.42 * (0.02 + 0.98 * g2 * g2 * graze)); }
        if (open > 0.0) { const float known = smoothstep(-212.0, -180.0, p.x) * smoothstep(3442.0, 3455.0, p.y) * (1.0 - smoothstep(4540.0, 4558.0, p.y)); one = wt_far(normalize(v));
            if (known > 0.0) { const float3 m = float3(map.sample(sm, (p - u.place.xy) * u.place.zw, gradient2d(dx * u.place.zw, dy * u.place.zw)).rgb), off = seen - m; one = mix(one, m, known); const float light = (seen.x + seen.y + seen.z) / 3.0, green = smoothstep(-0.02, 0.03, seen.y - seen.z) * smoothstep(0.10, 0.20, seen.y - seen.x);
                zone *= 1.0 - known * smoothstep(95.0, 125.0, s) * max(max((1.0 - green) * (1.0 - smoothstep(0.32, 0.40, light)), smoothstep(0.10, 0.18, off.x - off.z)), smoothstep(0.80, 0.88, min(seen.x, min(seen.y, seen.z)))); }
            one = mix(one, float3(0.215, 0.400, 0.590), 0.92 * smoothstep(250.0, 900.0, out)); one = mix(float3(dot(one, float3(0.3, 0.6, 0.1))), one, 1.24); base = mix(base, one, open); }
        return sw_colour(v, way, out, sw_waves(p, dx, dy, way, out, u.eye.w, waves), base, 0.0); }
    // what the shore shows along v from the eye. shade: how much sun the pictures leave there; seen: the pictures' water there (a boat's hull is blue enough to be taken for it). Out: its colour, and how much of it is shore that the road sees (0: the bank before it)
    static inline float4 co_shore(float3 v, float2 dx0, float2 dy0, float shade, float3 seen, constant WTU &u, texture2d<half> map, texture2d<half> waves, texture2d<float> coast, texture2d<half> grit) {
        const float t = u.eye.w, down = max(-v.z, 1e-5), far0 = (u.eye.z - 0.1) / down, len = max(length(v.xy), 1e-6); const float2 way = v.xy / len; float2 p = u.eye.xy + v.xy * far0; const float2 m0 = co_map(p, coast); float s = m0.x, zone = m0.y, far = far0;
        // where the look meets it: the map read a second time where the sand's height would stand there, and between the two the way is taken for straight
        const float up = s < 0.0 ? co_land(s) - 0.1 : (s < 120.0 && far0 * len < 560.0 ? 1.5 : 0.0); float edge1 = 0.0, back1 = 0.0, s1 = s; float2 p1 = p;          // (edge1: how much of the pixel a crest just touches that the look passes over)
        if (s > 170.0) { const float3 o = co_open(v, p, dx0, dy0, way, far0 * len, s, 0.0, seen, zone, u, map, waves); return float4(clamp(o, 0.0, 1.0), zone); }
        if (up > 0.02) { const float back = min(up / down, 0.75 * far0); const float2 m1 = co_map(p - v.xy * back, coast); const float ds = (s - m1.x) / back, dz = (zone - m1.y) / back; float b = 0.0;
            if (s < 0.0) { for (int k = 0; k < 4; k++) b = min((co_land(s - ds * b) - 0.1) / down, back); }
            else {          // (down from a metre and a half until a wave stands in the way; how high each of the four waves is that can, and how the shore wanders, are asked once)
                const float B = 1.5 / down, step1 = B / 9.0, pix = max(length(dx0), length(dy0)) * down; const float2 pb = p - v.xy * B; const float sb = s - ds * B, wa = co_way(p, s, t) - co_out(s), wb = co_way(pb, sb, t) - co_out(sb), tame = 1.0 - smoothstep(220.0, 560.0, far0 * len), za = tame * co_size(s), zb = tame * co_size(sb), low = floor(min(wa + co_out(s), wb + co_out(sb)));
                const float2 pm = p - v.xy * (0.35 * B); const float4 tall = float4(0.30 + co_much(pm, low, 26.0), 0.30 + co_much(pm, low + 1.0, 26.0), 0.30 + co_much(pm, low + 2.0, 26.0), 0.30 + co_much(pm, low + 3.0, 26.0));
                #if !defined(BEACH_NOON)
                // (nine steps are five metres and more apart where the look lies flat, a crest is two metres thick: it was met here and missed there, and the rollers seen from the side had teeth. So between two steps the crest itself is asked, and where its front is met is reckoned)
                b = B; float over = 1.5, wl = wb + co_out(sb);
                for (int k = 0; k < 9; k++) { const float nb = b - step1, e = nb / B, wn = mix(wa, wb, e) + co_out(s - ds * nb), m = floor(wn), f = wn - m; const int j = clamp(int(m - low), 0, 2);
                    if (m > wl) { const float q = (m - wl) / (wn - wl), cb = b - step1 * q, h = mix(za, zb, cb / B) * tall[j], z = max(cb * down, 1e-3); if (z < h) { b = min(cb + 0.075 * sqrt(log(h / z)) * step1 / (wn - wl), b); break; } if (z - h < pix) { edge1 = 1.0 - (z - h) / pix; back1 = cb; } b = cb; over = z - h; }
                    const float a1 = f / 0.15, a2 = (1.0 - f) / 0.075, o = nb * down - mix(za, zb, e) * (tall[j] * exp(-a1 * a1) + tall[j + 1] * exp(-a2 * a2)); if (o <= 0.0) { b = nb + (b - nb) * clamp(-o / max(over - o, 1e-4), 0.0, 1.0); break; } b = nb; over = o; wl = wn; }
                #else
                b = B; float over = 1.5, before = 9.0;
                for (int k = 0; k < 9; k++) { const float nb = b - step1, e = nb / B, wn = mix(wa, wb, e) + co_out(s - ds * nb), m = floor(wn), f = wn - m, a1 = f / 0.15, a2 = (1.0 - f) / 0.075; const int j = clamp(int(m - low), 0, 2); const float h = mix(za, zb, e) * (tall[j] * exp(-a1 * a1) + tall[j + 1] * exp(-a2 * a2)), o = nb * down - h;
                    if (over < pix && over <= before && over <= o) { edge1 = 1.0 - over / pix; back1 = b; } if (o <= 0.0) { b = nb + step1 * clamp(-o / max(over - o, 1e-4), 0.0, 1.0); break; } before = over; b = nb; over = o; }
                #endif
                b = max(b, 0.0); if (edge1 > 0.0) { p1 = p - v.xy * back1; s1 = s - ds * back1; } }
            s -= ds * b; zone -= dz * b; far -= b; p -= v.xy * b; }
        const float2 dx = dx0 * (far / far0), dy = dy0 * (far / far0); const float out = far * len, foot = max(length(dx), length(dy)); if (zone <= 0.004) return float4(0.0);
        constexpr sampler gs(filter::linear, mip_filter::linear, address::repeat, max_anisotropy(8)); const float3 sky = float3(0.655, 0.735, 0.820); const float graze = 1.0 - down / length(v), g2 = graze * graze, mirror = 0.02 + 0.98 * g2 * g2 * graze;
        float3 c; const float w = co_way(p, s, t), m = floor(w), f = w - m;
        // the thin sheet that runs up and falls back
        const float w0 = co_way(p, 0.0, t), n0 = floor(w0), f0 = w0 - n0, lobe = 0.9 * sw_noise(float2(0.31 * p.y, 3.1 * (n0 - 64.0 * floor(n0 / 64.0)))) + 0.35 * sw_noise(float2(1.1 * p.y, 1.7 * (n0 - 64.0 * floor(n0 / 64.0)) + 40.0)), lobe1 = 0.9 * sw_noise(float2(0.31 * p.y, 3.1 * (n0 - 1.0 - 64.0 * floor((n0 - 1.0) / 64.0))));
        const float reach = 4.0 + 9.0 * co_much(p, n0, 17.0) + lobe, reach1 = 4.0 + 9.0 * co_much(p, n0 - 1.0, 17.0) + lobe1, run = f0 < 0.30 ? sin(5.2359878 * f0) : cos(2.2439948 * (f0 - 0.30)), edge = reach * run - 0.35, behind = s + edge;          // (behind: how far inside the sheet's rim)
        const float2 q = p + float2(0.35 * t, 0.1 * t) * smoothstep(0.0, 6.0, s); float lace1 = 0.5, lace2 = 0.5; if (s > -15.0 && s < 105.0) { lace1 = float(grit.sample(gs, q * 0.21, gradient2d(dx * 0.21, dy * 0.21)).r); lace2 = float(grit.sample(gs, float2(q.x * 0.8 + q.y * 0.6, q.y * 0.8 - q.x * 0.6) * 0.067, gradient2d(float2(dx.x * 0.8 + dx.y * 0.6, dx.y * 0.8 - dx.x * 0.6) * 0.067, float2(dy.x * 0.8 + dy.y * 0.6, dy.y * 0.8 - dy.x * 0.6) * 0.067)).r); }          // (dry sand and the deep have no foam: they do not ask)
        const float lace = 0.55 * lace1 + 0.45 * lace2, soft1 = 0.10 + 0.10 * smoothstep(0.1, 1.0, foot);
        float white = 0.0;
        if (behind < 0.0 || s < 0.0) {          // sand, dry, damp or under a hand of water
            c = co_sand(p, dx, dy, s, grit); const float left = smoothstep(-0.25, 0.25, s + reach) * step(0.30, f0), left1 = smoothstep(-0.25, 0.25, s + reach1), film = max(left * exp(-2.0 * (f0 - 0.30)), left1 * exp(-2.0 * (f0 + 0.70)));
            #if !defined(BEACH_NOON)
            // (from dry sand to wet over ten metres and more, in tongues; dark only where a wave has just been, and there the sky lies in it: looked at so flatly wet sand is a mirror, not a brown stripe)
            const float damp = max(max(left, 0.92 * left1), 0.62 * smoothstep(-21.0, -8.0, s + 2.2 * lobe)), gloss = damp * smoothstep(-15.0, -4.0, s + lobe);
            c *= mix(float3(1.0), float3(0.54, 0.50, 0.455), damp); c *= mix(float3(0.50, 0.545, 0.63), float3(1.0), shade); c = mix(c, sky, mirror * min(0.10 * damp + 0.62 * gloss + 0.55 * film, 0.93));
            #else
            const float damp = max(max(left, 0.92 * left1), 0.80 * smoothstep(-17.0, -13.0, s + lobe));
            c *= mix(float3(1.0), float3(0.50, 0.465, 0.43), damp); c *= mix(float3(0.50, 0.545, 0.63), float3(1.0), shade); c = mix(c, sky, mirror * min(0.12 * damp + 0.80 * film + 0.45 * damp * smoothstep(-13.0, -3.0, s), 0.90));
            #endif
            if (behind > 0.0) { const float thin = 0.04 + 0.03 * behind; c = mix(c, co_under(thin, 0.35) * mix(float3(0.62, 0.68, 0.76), float3(1.0), shade), smoothstep(0.0, 1.2, behind) * 0.8); c = mix(c, sky, mirror * 0.45); }
            #if !defined(BEACH_NOON)
            // (and the line of bubbles each wave leaves where it turned back)
            const float rw = 0.8 + 0.5 * foot, rim = behind > 0.0 ? exp(-behind / (1.1 + 0.4 * foot)) : exp(behind / (0.12 + 0.35 * foot)), late = smoothstep(0.0, 0.06, f0) * (1.0 - 0.75 * smoothstep(0.35, 1.0, f0)), e0 = (s + reach) / rw, e1 = (s + reach1) / rw;
            white = (0.8 / rw) * smoothstep(0.30, 0.62, lace) * max(0.75 * step(0.30, f0) * exp(-e0 * e0) * (1.0 - 0.6 * f0), 0.45 * (1.0 - f0) * exp(-e1 * e1));
            white = max(max(white, rim * late * (0.55 + 0.45 * smoothstep(0.2, 0.6, lace))), behind > 0.0 ? late * smoothstep(-soft1, soft1, lace - 1.0 + 0.80 * (1.0 - 0.55 * f0) * exp(-behind / 9.0)) : 0.0);
            #else
            const float rim = behind > 0.0 ? exp(-behind / 1.1) : exp(behind / 0.12), late = smoothstep(0.0, 0.06, f0) * (1.0 - 0.75 * smoothstep(0.35, 1.0, f0)); white = max(rim * late * (0.55 + 0.45 * smoothstep(0.2, 0.6, lace)), behind > 0.0 ? late * smoothstep(-soft1, soft1, lace - 1.0 + 0.80 * (1.0 - 0.55 * f0) * exp(-behind / 9.0)) : 0.0);
            #endif
            }
        else {
            const float broad = float(grit.sample(gs, p * 0.0113, gradient2d(dx * 0.0113, dy * 0.0113)).g);
            c = co_open(v, p, dx, dy, way, out, s, broad, seen, zone, u, map, waves);
            // the swell: the side it shows the road lies away from the sun, green where the light comes through, its crest pale
            const float size = co_size(s), h1 = 0.30 + co_much(p, m + 1.0, 26.0), h0 = 0.30 + co_much(p, m, 26.0), front = exp(-(1.0 - f) / 0.060) * h1 * size, crest = (exp(-f / 0.05) * h0 + exp(-(1.0 - f) / 0.02) * h1) * size;
            c = mix(c, float3(0.045, 0.375, 0.375) + 0.20 * c, clamp(1.5 * front, 0.0, 0.80)); c += float3(0.16, 0.20, 0.18) * clamp(crest, 0.0, 0.6);
            // where it breaks: here far out, there only on the sand; what it leaves is torn into lace and drifts until the next one comes
            const float torn = 0.35 * (lace2 - 0.5); const float3 br = co_break(p, s, f, m, torn); const float old = 0.52 * smoothstep(0.40, 0.80, broad) * (1.0 - smoothstep(55.0, 100.0, s)) + 0.34 * (1.0 - smoothstep(0.0, 7.0, s)), cover = max(max(br.x * 1.12, br.y), old);
            white = smoothstep(-soft1, soft1, lace - 1.0 + cover) * smoothstep(0.02, 0.14, cover); c *= 1.0 - 0.22 * br.z; if (br.x > 0.02) white *= 1.0 - 0.42 * smoothstep(0.86, 0.95, f) * (1.15 - lace);
            if (edge1 > 0.0) { const float w1 = co_way(p1, s1, t), m1 = floor(w1); const float3 b1 = co_break(p1, s1, w1 - m1, m1, torn); c = mix(c, float3(0.42, 0.70, 0.69), 0.6 * edge1); white = max(white, edge1 * b1.x); } }
        if (out > 300.0) white = mix(white, 0.42 * smoothstep(0.0, 6.0, s) * (1.0 - smoothstep(30.0, 85.0, s)), smoothstep(300.0, 750.0, out));          // (from there on a breaker is thinner than a line of the picture)
        #if !defined(BEACH_NOON)
        // (a roller has a body: its front, away from the sun, is bluer and darker than its crest, and in its white are hollows)
        const float body = s > 6.0 ? smoothstep(6.0, 16.0, s) * smoothstep(0.80, 0.90, f) * (1.0 - smoothstep(0.955, 1.0, f)) * (1.0 - smoothstep(300.0, 600.0, out)) : 0.0; const float3 snow = float3(0.950, 0.960, 0.962) * (1.0 - (0.07 + 0.10 * body) * smoothstep(0.75, 0.25, lace1)) * mix(float3(1.0), float3(0.74, 0.85, 0.88), 0.12 * body);
        #else
        const float3 snow = float3(0.945, 0.958, 0.962);
        #endif
        c = mix(c, snow * mix(float3(0.62, 0.67, 0.75), float3(1.0), shade), clamp(white, 0.0, 0.96));
        return float4(clamp(c, 0.0, 1.0), zone); }
    // is it the pictures' own sand? (warm, never green; a shadow on it is still sand, a stone's dark side or a stalk is not)
    static inline float co_sandy(float3 c) { const float l = dot(c, float3(0.3, 0.6, 0.1)); return smoothstep(-0.030, 0.005, c.r - c.b) * smoothstep(-0.035, -0.005, c.r - c.g) * (1.0 - smoothstep(0.13, 0.20, c.r - c.g)) * smoothstep(0.21, 0.30, l); }
    // (old foam, too grey for water and too cold for sand: it stayed half there over both. No leaf, no warm stone)
    static inline float co_foam(float3 c) {
        #if defined(EDGE_WATER)
        return 0.0;
        #else
        return smoothstep(0.36, 0.50, dot(c, float3(0.3, 0.6, 0.1))) * (1.0 - smoothstep(0.02, 0.06, c.r - c.b)) * (1.0 - smoothstep(0.05, 0.10, c.g - max(c.r, c.b)));
        #endif
    }
    static inline float co_sun(float3 c) { return smoothstep(0.36, 0.60, dot(c, float3(0.3, 0.6, 0.1))); }
    // looking round: over what the pictures left. sea: the water they show and how much of the pixel it is; mean: what stands before it (by its own part), its trust; near: one over how far that is
    static inline float4 co_round(float3 v, float2 dx, float2 dy, float4 sea, float4 mean, float near, constant WTU &u, texture2d<half> map, texture2d<half> waves, texture2d<float> coast, texture2d<half> grit) {
        const bool open = mean.w <= 0.0 || mean.w < u.live.z; const float part = sea.w;
        // (a hole on the land's side, looking back along the road: the shade under the plants, not the sea's haze: until 26 December, 18:00 pale blocks stood in the jungle where a bend sign had been taken out. 84: the bank, at the first metre of the map)
        if (open && part <= 0.004 && v.y < 0.0 && v.z < 0.0 && u.eye.y > 3441.0 && u.eye.x + v.x / v.y * (3441.0 - u.eye.y) > 84.0) { const float2 g = u.eye.xy + v.xy * (1.9 / max(-v.z, 1e-2)); const float n = 0.5 + 0.5 * (0.6 * sw_noise(g * float2(3.1, 2.3)) + 0.4 * sw_noise(g * float2(11.0, 7.0))); return float4(mix(float3(0.13, 0.15, 0.09), float3(0.31, 0.32, 0.17), n), 1.0); }          // (26 December, 21:45: grass in patches; one even colour stood there as a slab)
        const float3 seen = mean.xyz / max(1.0 - part, 0.05); const float z = u.eye.z + v.z / max(near, 1e-5);
        float k = open ? 1.0 - smoothstep(0.040, 0.055, near) : 0.0; if (!open && part < 0.99 && near < 0.065 && z < 5.2) k = max(z < 1.2 ? 0.0 : co_sandy(seen) * (1.0 - smoothstep(0.050, 0.065, near)) * co_slab(u.eye.xy + v.xy / max(near, 1e-5), z, coast), max(pb_wet(seen), co_foam(seen)) * (1.0 - smoothstep(0.8, 1.3, z)) * (1.0 - smoothstep(0.029, 0.034, near)));
        // (and what is seen through leaves close by: blades and the old water in one pixel. As much of it as is turquoise is the water; the rail, which mirrors the sky, is less so: 0.039 at most)
        if (!open && part < 0.99 && k < 0.99 && near < 0.13) { const float blue = min(seen.y, seen.z) - seen.x; k = max(k, smoothstep(0.042, 0.10, blue) * smoothstep(0.22, 0.32, dot(seen, float3(0.3, 0.6, 0.1)))); const float low = 1.0 - smoothstep(-2.4, -2.1, z - u.eye.z); k = max(k, max(smoothstep(0.70, 0.85, min(seen.x, min(seen.y, seen.z))) * (1.0 - smoothstep(0.045, 0.055, near)), low * smoothstep(0.0, 0.035, seen.z - seen.x) * smoothstep(-0.03, 0.02, seen.z - seen.y + 0.02) * smoothstep(0.32, 0.46, dot(seen, float3(0.3, 0.6, 0.1))))); }
        // (foam is bluer than it is red. From -0.035 on, until 26 December, 20:10, grey concrete counted too: the beach ran through the middle of the pipe at 261 m)
        if (near < 0.0115 && near > 0.0055) k = max(k, 1.0 - smoothstep(2.0, 2.6, z));          // (what floated where the sand is now)
        if (z < -3.0 && near < 0.0035) k = 1.0;          // (under the water: a leaf's square that holds only sea: sh_edge_f)
        if (part + k <= 0.004) return mean; const float a = part + (1.0 - part) * k, sun = open || z < 1.3 ? 1.0 : mix(1.0, co_sun(seen), k * (1.0 - part)); const float4 r = co_shore(v, dx, dy, sun, part > 0.02 ? sea.xyz : float3(0.3, 0.5, 0.6), u, map, waves, coast, grit) * float4(1.0, 1.0, 1.0, u.live.x); if (r.w <= 0.0) return float4(mean.xyz + sea.xyz * part, mean.w);
        const float3 was = mean.xyz + sea.xyz * part, now = mean.xyz * (1.0 - k) + r.xyz * a; return float4(mix(was, now, mean.w <= 0.0 ? 1.0 : r.w), mean.w > 0.0 ? mean.w : 1.0); }
    // at speed: over the pictures' own shore, told by its colour alone (what stands before it, by the depth test). other: how much of the second view shows it too
    static inline float4 co_over(float3 v, float2 dx, float2 dy, float3 seen, float other, constant WTU &u, texture2d<half> map, texture2d<half> waves, texture2d<float> coast, texture2d<half> grit) {
        const float along = u.eye.y + v.y * ((u.eye.z - 3.0) / max(-v.z, 1e-5)), sand = along > 3990.0 ? 0.0 : co_sandy(seen) * smoothstep(0.0, 0.03, seen.x - seen.z), wet = max(pb_wet(seen), co_foam(seen)), k = max(sand, wet) * other * u.live.x; if (k <= 0.004) return float4(0.0);
        const float4 c = co_shore(v, dx, dy, mix(1.0, co_sun(seen), sand * (1.0 - wet)), seen, u, map, waves, coast, grit); return float4(c.xyz, c.w * k); }
    // (:coast)
    fragment WTO wt_frag(PBF in [[stage_in]], constant RGD &d [[buffer(2)]], constant WTU &u [[buffer(3)]], texture2d<half> map [[texture(0)]], texture2d<half> shore [[texture(1)]], texture2d<half> waves [[texture(2)]], texture2d<float> coast [[texture(3)]], texture2d<half> grit [[texture(4)]], half4 sea [[color(0)]], half4 mean [[color(1)]], half2 w [[color(3)]]) {
        constexpr sampler sm(filter::linear, mip_filter::linear, address::clamp_to_edge), ss(filter::linear, address::clamp_to_edge);
        float2 e = float2(in.position.x / d.ahead.w * 2.0 - 1.0, 1.0 - in.position.y / d.right.w * 2.0); float3 v = d.ahead.xyz + d.right.xyz * e.x + d.up.xyz * e.y; float far = (u.eye.z - 0.1) / max(-v.z, 1e-5);
        float2 p = u.eye.xy + v.xy * far, dx = dfdx(p), dy = dfdy(p); WTO o; o.mean = mean; if (v.z > -1.2e-3) return o;
        if (d.up.w > 0.5 && u.live.w > 15.5) { o.mean = half4(co_round(v, dx, dy, float4(sea), float4(mean), float(w.x), u, map, waves, coast, grit)); return o; }          // (the beach and the sea of 26 December; what follows is the one before it: -beach-old)
        if (d.up.w > 0.5) {          // (sh_lay has said, picture by picture, how much of the pixel is water and what stands before it)
            const float part = float(sea.a); const bool open = mean.a <= 0.0h || float(mean.a) < u.live.z; if (part <= 0.004 && !open) return o; float2 at = (p - u.place.xy) * u.place.zw; float D = float(shore.sample(ss, at).r) * 80.0; float3 seen = float3(sea.rgb), both = float3(mean.rgb) + seen * part;
            if (open && (mean.a <= 0.0h || (D > 8.0 && pb_wet(both) * wt_own(far, u) < 0.5))) { const float is = smoothstep(0.0, 1.5, D) * u.live.x; if (is <= 0.004) { o.mean.rgb = half3(both); return o; } float3 base = float3(map.sample(sm, at, level(2.0)).rgb); const float known = smoothstep(-212.0, -180.0, p.x) * smoothstep(3442.0, 3455.0, p.y) * (1.0 - smoothstep(4540.0, 4558.0, p.y)); if (known < 1.0) base = mix(wt_far(normalize(v)), base, known);
                o.mean = half4(half3(mix(mean.a > 0.0h ? both : base, wt_water(v, p, dx, dy, D, base, u, map, waves), is)), mean.a > 0.0h ? mean.a : 1.0h); return o; }
            const float is = part <= 0.004 ? 0.0 : wt_sea_only(seen, p, dx, dy, D, u, map) * smoothstep(0.0, 1.5, D) * u.live.x; float3 c = seen; if (is > 0.004) c = mix(seen, wt_water(v, p, dx, dy, D, seen, u, map, waves), is); o.mean.rgb = half3(float3(mean.rgb) + c * part); return o; }
        // is it water that is seen there? What stands before the sea is nearer than its level; the further out, the rougher that is known
        float near = float(w.x), off = abs(near * far - 1.0), is = far < 150.0 ? 1.0 - smoothstep(0.030, 0.065, off) : (far < 400.0 ? 1.0 - (u.live.w > 7.5 ? smoothstep(0.25, 0.45, off) : smoothstep(0.12, 0.25, off)) : 1.0 - smoothstep(0.0025, 0.0040, near)); if (is <= 0.004 && float(mean.a) >= u.live.z) return o; float2 at = (p - u.place.xy) * u.place.zw;          // (most of the frame: road, plants, sky)
        float D = float(shore.sample(ss, at).r) * 80.0; float3 seen = float3(mean.rgb);
        if (mean.a <= 0.0h || (float(mean.a) < u.live.z && D > 8.0 && pb_wet(seen) * wt_own(far, u) < 0.5)) { is = 1.0; seen = float3(map.sample(sm, at, level(2.0)).rgb); const float known = smoothstep(-212.0, -180.0, p.x) * smoothstep(3442.0, 3455.0, p.y) * (1.0 - smoothstep(4540.0, 4558.0, p.y)); if (fmod(u.live.w, 4.0) > 1.5 && known < 1.0) seen = mix(wt_far(normalize(v)), seen, known); }
        else is *= pb_wet(seen) * wt_sea_only(seen, p, dx, dy, D, u, map);          // (a guess at what lies behind something, over water: water)
        is *= smoothstep(0.0, 1.5, D) * u.live.x; if (is <= 0.004) return o;
        float3 c = wt_water(v, p, dx, dy, D, seen, u, map, waves); o.mean = half4(half3(mix(seen, c, is)), mean.a > 0.0h ? mean.a : 1.0h); return o; }
    // The same water at speed, where the frame is mixed of the road's own two views (25 December: until then the waves stood still from 40 km/h on, and stopped or began in one frame). The sea is laid in as what it is, a level sheet: the depth
    // the pictures left tells what stands before it (palms, rail, land: the chip does not even work those pixels out), their colour that it is water that is seen there. live.z: how much nearer than it is
    // it stands in the depth test (the view ahead lies 12 % nearer than it is); it reaches ten kilometres out
    struct WSV { float4 position [[position]]; float3 clip; };          // (clip: the place in the frame by the corners, not by the pixel's number, which under a rate map is another)
    vertex WSV ws_vert(uint i [[vertex_id]], constant float4x4 &vp [[buffer(1)]], constant WTU &u [[buffer(3)]]) {
        float2 c = float2((i & 1) ? 10000.0 : -10000.0, (i & 2) ? 10000.0 : -10000.0); WSV r; r.position = vp * float4(float3(u.eye.xy + c, 0.1) * 39.3700787, 1.0); r.clip = r.position.xyw; r.position.z = r.position.w * (1.0 - (u.live.w > 7.5 ? 4.25e-4 : 0.0)) - 9.6 * u.live.z * (SEA_LOOSE ? 1.0 : (u.live.w > 15.5 ? 1.50 : 1.10)); return r; }          // (4.25e-4: the further out the more it is put before the pictures' own water, whose depth is rough there: it came through in pale blocks along the horizon)
    // (where the kilometre begins again: the live sea and the beach of its beginning, in the first picture's own part of the world alone. w: the picture's place, the way it looks, the way to its right times how wide it sees)
    vertex WSV ws_next(uint i [[vertex_id]], constant float4x4 &vp [[buffer(1)]], constant WTU &u [[buffer(3)]], constant float4 *w [[buffer(4)]]) {
        float on = (i & 2) ? 10000.0 : 6.0; float2 c = w[0].xy + w[1].xy * on + w[2].xy * ((i & 1) ? on : -on); WSV r; r.position = vp * float4(float3(c, 0.1) * 39.3700787, 1.0); r.clip = r.position.xyw; r.position.z = r.position.w * (1.0 - (u.live.w > 7.5 ? 4.25e-4 : 0.0)) - 9.6 * u.live.z * (SEA_LOOSE ? 1.0 : (u.live.w > 15.5 ? 1.50 : 1.10)) - 0.002 * r.position.w; return r; }
    fragment PFM ws_frag(WSV in [[stage_in]], constant RGD &d [[buffer(2)]], constant WTU &u [[buffer(3)]], texture2d<half> map [[texture(0)]], texture2d<half> shore [[texture(1)]], texture2d<half> waves [[texture(2)]], texture2d<float> coast [[texture(3)]], texture2d<half> grit [[texture(4)]], half4 was [[color(0)]]) {
        constexpr sampler ss(filter::linear, address::clamp_to_edge); float2 e = in.clip.xy / in.clip.z; float3 v = d.ahead.xyz + d.right.xyz * e.x + d.up.xyz * e.y;
        float2 p = u.eye.xy + v.xy * ((u.eye.z - 0.1) / max(-v.z, 1e-5)), dx = dfdx(p), dy = dfdy(p); PFM o; o.colour = was; if (v.z > -1.2e-3) return o; if (u.live.w > 15.5) { const float4 c = co_over(v, dx, dy, float3(was.rgb), 1.0, u, map, waves, coast, grit); if (c.w > 0.004) o.colour = half4(half3(mix(float3(was.rgb), c.xyz, c.w)), was.a); return o; }
        float D = float(shore.sample(ss, (p - u.place.xy) * u.place.zw).r) * 80.0; float3 seen = float3(was.rgb); float is = sw_wet(seen, D) * smoothstep(0.0, 1.5, D) * u.live.x; if (is <= 0.004) return o; is *= wt_sea_only(seen, p, dx, dy, D, u, map);
        o.colour = half4(half3(mix(seen, wt_water(v, p, dx, dy, D, seen, u, map, waves), is)), was.a); return o; }
    // Once more over the mix of the two views. Laid into each view by itself the sheet shows only beside leaves; on the open water the pictures' own came out over it, flat and still, with live rectangles in it (cloud films of 25 December,
    // 21:00, with the sheet painted red; why is not known yet). Only where both views show the sea: b is still the view ahead alone. -sea-apart-only: not done
    fragment PFM ws_over(WSV in [[stage_in]], constant RGD &d [[buffer(2)]], constant WTU &u [[buffer(3)]], texture2d<half> map [[texture(0)]], texture2d<half> shore [[texture(1)]], texture2d<half> waves [[texture(2)]], texture2d<float> coast [[texture(3)]], texture2d<half> grit [[texture(4)]], half4 was [[color(0)]], half4 b [[color(1)]]) {
        constexpr sampler ss(filter::linear, address::clamp_to_edge); float2 e = in.clip.xy / in.clip.z; float3 v = d.ahead.xyz + d.right.xyz * e.x + d.up.xyz * e.y;
        float2 p = u.eye.xy + v.xy * ((u.eye.z - 0.1) / max(-v.z, 1e-5)), dx = dfdx(p), dy = dfdy(p); PFM o; o.colour = was; if (v.z > -1.2e-3) return o; float3 seen = float3(was.rgb), other = float3(b.rgb), off = abs(seen - other);
        const float both = b.a < 0.1h ? 1.0 : (u.live.w > 15.5 ? max(max(pb_wet(other), co_foam(other)), co_sandy(other)) : pb_wet(other)) * (1.0 - smoothstep(0.12, 0.24, max(off.x, max(off.y, off.z)))); if (both <= 0.004) return o; if (u.live.w > 15.5) { const float4 c = co_over(v, dx, dy, float3(was.rgb), both, u, map, waves, coast, grit); if (c.w > 0.004) o.colour = half4(half3(mix(float3(was.rgb), c.xyz, c.w)), was.a); return o; }
        float D = float(shore.sample(ss, (p - u.place.xy) * u.place.zw).r) * 80.0; float is = both * pb_wet(seen) * smoothstep(0.0, 1.5, D) * u.live.x; if (is <= 0.004) return o; is *= wt_sea_only(seen, p, dx, dy, D, u, map);
        o.colour = half4(half3(mix(seen, wt_water(v, p, dx, dy, D, seen, u, map, waves), is)), was.a); return o; }
    // Where neither view sees anything for certain and the look goes out to the shore, there is the shore: the sea and the beach themselves, whatever was guessed (thin black scraps stood in the water beside every pole: 26 December, 07:22, on the phone)
    fragment PFO ws_guess(WSV in [[stage_in]], constant RGD &d [[buffer(2)]], constant WTU &u [[buffer(3)]], texture2d<half> map [[texture(0)]], texture2d<half> shore [[texture(1)]], texture2d<half> waves [[texture(2)]], texture2d<float> coast [[texture(3)]], texture2d<half> grit [[texture(4)]], half4 da [[color(0)]], half4 db [[color(1)]]) {
        float2 e = in.clip.xy / in.clip.z; float3 v = d.ahead.xyz + d.right.xyz * e.x + d.up.xyz * e.y; float2 p = u.eye.xy + v.xy * ((u.eye.z - 0.1) / max(-v.z, 1e-5)), dx = dfdx(p), dy = dfdy(p);
        if (da.a > 0.3h || db.a > 0.3h || v.z > -1.2e-3 || u.live.w < 15.5) discard_fragment();
        const float4 c = co_shore(v, dx, dy, 1.0, float3(0.3, 0.5, 0.6), u, map, waves, coast, grit); const half k = half(c.w * u.live.x); if (k < 0.5h) discard_fragment(); PFO o;
        o.a = half4(half3(mix(wt_far(normalize(v)), c.xyz, smoothstep(0.012, 0.035, -v.z / length(v)))), 0.6h);          // (toward the horizon the sea as the pictures have it: others' squares of it, or the live one alone, were blocks there)
        o.b = o.a; return o; }
    struct PFB { half4 colour [[color(1)]]; };          // (the same into the view ahead's colour)
    fragment PFB ws_other(WSV in [[stage_in]], constant RGD &d [[buffer(2)]], constant WTU &u [[buffer(3)]], texture2d<half> map [[texture(0)]], texture2d<half> shore [[texture(1)]], texture2d<half> waves [[texture(2)]], texture2d<float> coast [[texture(3)]], texture2d<half> grit [[texture(4)]], half4 was [[color(1)]]) {
        constexpr sampler ss(filter::linear, address::clamp_to_edge); float2 e = in.clip.xy / in.clip.z; float3 v = d.ahead.xyz + d.right.xyz * e.x + d.up.xyz * e.y;
        float2 p = u.eye.xy + v.xy * ((u.eye.z - 0.1) / max(-v.z, 1e-5)), dx = dfdx(p), dy = dfdy(p); PFB o; o.colour = was; if (v.z > -1.2e-3) return o; if (u.live.w > 15.5) { const float4 c = co_over(v, dx, dy, float3(was.rgb), 1.0, u, map, waves, coast, grit); if (c.w > 0.004) o.colour = half4(half3(mix(float3(was.rgb), c.xyz, c.w)), was.a); return o; }
        float D = float(shore.sample(ss, (p - u.place.xy) * u.place.zw).r) * 80.0; float3 seen = float3(was.rgb); float is = sw_wet(seen, D) * smoothstep(0.0, 1.5, D) * u.live.x; if (is <= 0.004) return o; is *= wt_sea_only(seen, p, dx, dy, D, u, map);
        o.colour = half4(half3(mix(seen, wt_water(v, p, dx, dy, D, seen, u, map, waves), is)), was.a); return o; }
    struct SHE { half4 colour [[color(0)]]; float depth [[depth(any)]]; };
    // (hole: the camera against the panorama's own place, metres, w: how far it is from the one panorama to the next, below nought: there is none)
    static inline half3 sh_hole(float2 at, constant RGD &d, float4 hole, texture2d<half> a, texture2d<half> b, sampler s) {
        if (hole.w < 0.0) return rg_sky(at, d); float2 e = float2(at.x / d.ahead.w * 2.0 - 1.0, 1.0 - at.y / d.right.w * 2.0); float3 l = normalize(d.ahead.xyz + d.right.xyz * e.x + d.up.xyz * e.y);
        float t = 9.0; if (l.z < -0.02) t = min(t, max(hole.z + 0.75, 0.3) / -l.z); float3 r = normalize(hole.xyz + l * t); float2 uv = float2(0.5 - atan2(r.y, r.x) * 0.15915494, acos(clamp(r.z, -1.0, 1.0)) * 0.31830989);
        return mix(a.sample(s, uv, level(0.0)).rgb, b.sample(s, uv, level(0.0)).rgb, half(hole.w)); }
    // Over the horizon the one clean sky (26 December, 21:00: playback/sky_pano.py: of each direction the middle one of what thirteen pictures saw there): the scraps behind palms, the hut and the water tank were each picture's own guess at what
    // it could not see, and where none had one, a plain blue without clouds. a: how surely it is known there (nought where no picture ever saw the sky: the jungle, the hill: as before). From -1 to 41 degrees up. -sky-old: as before
    // (road: the road's own right there, level, w: 1. The jungle stands nine metres to the right of the camera as a wall some seven metres higher than it: a gap in it is more leaves, in the shade of those before them, not a pale piece of sky. 26 December, 21:45)
    static inline half3 sh_leaves(float3 l) { const float2 q = float2(atan2(l.y, l.x) * 57.3, l.z * 57.3); const float n = 0.5 + 0.5 * (0.5 * sw_noise(q * float2(0.55, 0.45) + 40.0) + 0.3 * sw_noise(q * float2(1.7, 1.3) + 90.0) + 0.2 * sw_noise(q * float2(5.0, 3.1) + 10.0)); return half3(mix(float3(0.085, 0.115, 0.055), float3(0.27, 0.35, 0.13), n * n)); }
    static inline half3 sh_sky(half3 was, float2 at, constant RGD &d, texture2d<half> sky, float4 road) {
        if (sky.get_width() < 2) return was; const float2 e = float2(at.x / d.ahead.w * 2.0 - 1.0, 1.0 - at.y / d.right.w * 2.0); const float3 l = normalize(d.ahead.xyz + d.right.xyz * e.x + d.up.xyz * e.y);
        constexpr sampler ss(filter::linear, s_address::repeat, t_address::clamp_to_edge); if (road.w > 0.5) { const float s = dot(l.xy, road.xy); if (s > 0.07 && l.z > -0.02 && l.z < 0.62 * s) return sh_leaves(l); if (l.z <= -0.02 && s * 1.9 > -4.5 * l.z) return sh_leaves(l) * 0.75h + half3(0.055h, 0.05h, 0.025h); }
        const float round = atan2(l.y, l.x) * 0.15915494 + 1.0, up = asin(clamp(l.z, -1.0, 1.0)) * 57.2957795; const half4 c = sky.sample(ss, float2(round, (41.0 - up) / 42.0)); half known = c.a;
        // (28 December, 05:05: in the last degree over the sea hardly a picture was sure of the sky, for the squares there hold the sea's edge too; so a grey guess was mixed in: faint grey blocks along the horizon. The map's colour is right down to the sea: where the sky is known a little higher up, it is known here. -sky-old: neither)
        if (up > -0.15 && up < 1.3) known = max(known, sky.sample(ss, float2(round, (41.0 - 1.3) / 42.0)).a); return mix(was, c.rgb, smoothstep(0.0h, 1.0h, known)); }
    fragment SHE sh_end(PBF in [[stage_in]], constant RGD &d [[buffer(2)]], constant float4 &hole [[buffer(3)]], constant float4 &road [[buffer(4)]], texture2d<half> pa [[texture(1)]], texture2d<half> pb [[texture(2)]], texture2d<half> sky [[texture(3)]], sampler ps [[sampler(1)]], half4 mean [[color(1)]], half2 w [[color(3)]]) {
        SHE o; if (mean.a > 0.0h) { o.colour = half4(mean.rgb, 1.0h); o.depth = clamp(0.2 + 0.8 * (1.0 - float(w.x) * 0.3048), 0.0, 1.0); } else { o.colour = half4(sh_sky(sh_hole(in.position.xy, d, hole, pa, pb, ps), in.position.xy, d, sky, road), 1.0h); o.depth = 1.0; } return o; }
    // What stands before it counts (26 December, 09:00). A palm hung in the air beside a pole, its trunk gone: the nearest picture was taken where the pole hides the trunk, so it says "sea" there, for certain and with all the weight; the two
    // beside it, which see the whole trunk, were outvoted. sh_seen asks only whether a thing was in a picture's frame, not whether something stood before it there. So at the very end, against the finished frame's own depth: whatever any of the
    // pictures sees for certain a ninth nearer than what is shown stands before it. No picture can see THROUGH a thing. -no-front: as before
    struct SHN { half4 colour [[color(0)]]; };
    // (not what is drawn out over more than four of the screen's points: nor what a square on the picture's rim has beyond it, its last row drawn out: a pale slab stood beside the pole)
    static inline bool sn_long(float2 uv, constant PBU &u) { if (any(uv < 0.003) || any(uv > 0.997)) return true; const float2 dx = dfdx(uv) * u.size.xy, dy = dfdy(uv) * u.size.xy; const float p = dot(dx, dx), q = dot(dy, dy), c = dot(dx, dy), m = 0.5 * (p + q); return (m - sqrt(max(m * m - (p * q - c * c), 0.0))) * 4.84 < 0.25; }
    fragment SHN sn_plain_f(PF0 in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        if (sn_long(in.uv, u) || in.gain < -0.5h) discard_fragment(); SHN o; o.colour = half4(cl_on(rg_road(pic.sample(s, in.uv).rgb, in.gain), in.cloud), 1.0h); return o; }
    fragment SHN sn_cut_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], constant float4 &g [[buffer(2)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        const half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); if (sn_long(in.uv, u) || in.wet > 0.5h || (c.a - half(g.y)) * in.side < 0.0h) discard_fragment(); SHN o; o.colour = half4(cl_on(rg_road(c.rgb, in.gain), in.cloud), 1.0h); return o; }
    fragment SHN sn_edge_f(PF2 in [[stage_in]], constant PBU &u [[buffer(1)]], half4 was [[color(0)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        const half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); const half e = clamp((c.a - 0.06h) * 1.13636h, 0.0h, 1.0h); if (sn_long(in.uv, u) || in.wet > 0.5h || e < 0.8h) discard_fragment(); SHN o; o.colour = half4(mix(was.rgb, cl_on(rg_road(c.rgb, in.gain), in.cloud), smoothstep(0.6h, 1.0h, e)), 1.0h); return o; }
    // The car from any side: one of the pictures taken round it, laid on the car's own axes as pk_vert does it. g: how much of it shows; the wheels' turn
    // (rad) on the left and on the right, how far they turn while a frame stands (rad)
    constant float RK_FRONT = 1.41, RK_REAR = -1.245, RK_UP = 0.362, RK_RIM = 0.272;          // (the axles and the rims' size in the car's axes, metres)
    static inline float4 rk_look(PKV in, constant PBU &u, constant PKU &k, constant float4 &g, texture2d<half> pic, sampler s) {
        float4 c = float4(pic.sample(s, (in.uv - u.q.yz) * float2(u.right.w, u.up.w))); if (c.a < 0.02) discard_fragment();
        float side = abs(in.loc.y);
        if (side > 0.70 && k.eye.y * in.loc.y > 0.0 && g.w > 0.0) {          // a wheel's face, seen from its own side: the picture turned about the axle, and smeared as the eye sees it
            float2 mid = float2(in.loc.x > 0.0 ? RK_FRONT : RK_REAR, 0.0), at = float2(in.loc.x - mid.x, in.loc.z - RK_UP); float far = length(at);
            float on = 1.0 - smoothstep(RK_RIM - 0.012, RK_RIM + 0.004, far);
            if (on > 0.001) {
                float turn = in.loc.y > 0.0 ? g.y : g.z, wide = min(g.w, 1.2566); float3 sum = float3(0.0); int n = wide > 0.04 ? 9 : 1; float had = 0.0;
                for (int i = 0; i < n; i++) {
                    float a = turn + (n > 1 ? (float(i) / 8.0 - 0.5) * wide : 0.0), ca = cos(a), sa = sin(a);
                    float2 p = float2(at.x * ca - at.y * sa, at.y * ca + at.x * sa); float4 q = float4(pic.sample(s, pk_uv(float3(mid.x + p.x, in.loc.y, RK_UP + p.y), u, k), level(0.0))); sum += q.rgb * q.a; had += q.a;
                }
                if (had > 0.5) c.rgb = mix(c.rgb, sum / had, on);
            }
        }
        if (in.loc.x < -1.36 && c.r > 0.25) {          // the tail lamps, as in pk_frag
            float red = smoothstep(1.6, 2.4, c.r / (max(c.g, c.b) + 0.024)) * smoothstep(0.27, 0.5, c.r); float z = in.loc.z, lamp = 0.0, on = k.b.x;
            if (side > 0.27 && side < 0.75 && ((z > 0.86 && z < 0.975) || (z > 1.10 && z < 1.19 && in.loc.x < -1.7))) lamp = red;
            else if (side < 0.07 && z > 0.14 && z < 0.23 && in.loc.x < -1.78) { lamp = red; on = k.b.y; }
            float3 lit = c.rgb * (0.62 + 1.5 * on) + float3(0.24, 0.15, 0.12) * on * smoothstep(0.59, 0.9, c.r); c.rgb = mix(c.rgb, min(lit, 1.0), lamp);
        }
        return float4(c.rgb, c.a * g.x);
    }
    fragment PBA rk_a(PKV in [[stage_in]], constant PBU &u [[buffer(1)]], constant PKU &k [[buffer(2)]], constant float4 &g [[buffer(3)]], constant PZU &z [[buffer(4)]], texture2d<half> pic [[texture(0)]], texture2d<half> road [[texture(1)]], texture2d<half> part [[texture(2)]], sampler s [[sampler(0)]]) { PBA o; o.colour = pz_sun(rk_look(in, u, k, g, pic, s), in.loc, false, u, k, z, road, part, s); return o; }
    fragment PBB rk_b(PKV in [[stage_in]], constant PBU &u [[buffer(1)]], constant PKU &k [[buffer(2)]], constant float4 &g [[buffer(3)]], constant PZU &z [[buffer(4)]], texture2d<half> pic [[texture(0)]], texture2d<half> road [[texture(1)]], texture2d<half> part [[texture(2)]], sampler s [[sampler(0)]]) { PBB o; o.colour = pz_sun(rk_look(in, u, k, g, pic, s), in.loc, false, u, k, z, road, part, s); return o; }
    """

    let device: MTLDevice
    private(set) var views: [View] = []; private var cars: [CarView] = []
    private var folder: URL?
    private var size = (3264, 1536), tanH: Float = 0.86, tanV: Float = 0.4047, grow: Float = 0.75
    private var carCrop = SIMD4<Float>(0, 0, 1, 1)                           // the car's picture in the view's: left, top, across, down (of 1)
    private var held: [String: Held] = [:]; private var asked = Set<String>(); private var keep = Set<String>(); private var heldBytes = 0; private let lock = NSLock()
    private let queue: OperationQueue = { let q = OperationQueue(); q.name = "saltline.playback.load"; q.maxConcurrentOperationCount = 3; q.qualityOfService = .userInitiated; return q }()
    private var carViews: [View] = [], carHome: [Int] = []                    // the car's places as views; the view each stands nearest to
    private var keptAt = -1, keptFor = 0, lastPlace = SIMD3<Float>(0, 0, 0), lastTime: Double = 0, speed: Float = 0
    private let mostBytes: Int = { if let k = LaunchArgs.all.lastIndex(of: "-playback-mb"), k + 1 < LaunchArgs.all.count, let v = Int(LaunchArgs.all[k + 1]), v >= 60 { return v * 1_000_000 }; return 300_000_000 }()
    private var library: MTLLibrary?; private var pipes: [String: MTLRenderPipelineState] = [:]
    private var fast: [Int: MTLRenderPipelineState] = [:], fastReady = false, fastFormat = MTLPixelFormat.bgra8Unorm          // (made off the main thread; until they are there the old ones draw)
    private var way = Way(), ways: [Way] = [], tallies: [Tally] = [], wayNow = -1, wayClock: Double = 0
    private var mixNow: Float = 0, mixPair = (-1, -1), stoodFor: Double = 0
    private var depthWrite: MTLDepthStencilState?; private var depthNone: MTLDepthStencilState?; private var sampler: MTLSamplerState?; private var indices: MTLBuffer?; private var maxPieces = 0
    private var other: MTLTexture?; private var depth: MTLTexture?
    private var allAsked = false
    /// The whole road in memory: where the phone has room for all of its pictures (and 900 MB more), every one is read at the start, while the start
    /// screen stands, and none while the car drives. -playback-stream: only those near the car, as before; so too after a memory warning.
    private var roadAsked = false, allHeld = false, allWanted = !LaunchArgs.all.contains("-playback-stream") && !LaunchArgs.all.contains("-playback-mb"), roadBytes = 0
    private let ringQueue: OperationQueue = { let q = OperationQueue(); q.name = "saltline.playback.ring"; q.maxConcurrentOperationCount = 3; q.qualityOfService = .userInitiated; return q }()          // (for looking round: apart from the road's own pictures, which no longer wait behind them)
    private let quiet: OperationQueue = { let q = OperationQueue(); q.name = "saltline.playback.road"; q.maxConcurrentOperationCount = 5; q.qualityOfService = .userInitiated; return q }()          // (read while the start screen stands: as fast as the phone can)
    private var warned: NSObjectProtocol?
    private var warnings = 0, ringCap = LaunchArgs.all.contains("-ring-850") ? 850_000_000 : 520_000_000          // (how often iOS asked for memory, and the most the pictures round the car may take while the whole road is here)
    /// The car is lit live (Real.swift) and asks for none of its own pictures, 23 of every 100 MB of the road: they are neither read nor held, and so the whole road fits into memory again. (Four seconds without a panorama: they are.) -car-pictures: as before
    private var litLive: Bool { if carPictures || liveCar || way.oldShadow || carShadow == nil { return false }; guard let r = real else { return false }; return drawnFor < 4 || r.heldNow > 0 }
    private let carPictures = LaunchArgs.all.contains("-car-pictures"); private var litAsked = false, roomFound = -1          // (roomFound: MB free as it was decided whether the whole road stays)
    private func room() -> Bool {
        if !allWanted || views.count < 2 { return false }
        roomFound = Int(os_proc_available_memory()) / 1_000_000
        if roadBytes == 0, let f = folder {
            var sum = 0; let names: [String] = (try? FileManager.default.contentsOfDirectory(atPath: f.path)) ?? []
            let lit: Bool = litLive; for n in names where n.hasPrefix("v") || (!lit && n.hasPrefix("k")) { let a = try? FileManager.default.attributesOfItem(atPath: f.appendingPathComponent(n).path); sum += (a?[.size] as? NSNumber)?.intValue ?? 0 }
            roadBytes = max(1, sum)
            warned = NotificationCenter.default.addObserver(forName: UIApplication.didReceiveMemoryWarningNotification, object: nil, queue: .main) { [weak self] _ in
                self?.letGo(); guard let me = self, me.allHeld else { return }
                // (26 December, 15:50: at the first warning the whole road went out of memory, for good: from then on some 130 pictures a second were read, unpacked and sorted while he drove; the phone grew hot, half the frames came late, what the
                // camera swung to came later still. In the logs of this day: 24 of 31 drives after noon. Now the pictures round the car give way first, twice; only a third warning takes the road. -old-warning: as before)
                if !LaunchArgs.all.contains("-old-warning"), me.warnings < 2 { me.warnings += 1; me.ringCap = me.warnings == 1 ? (LaunchArgs.all.contains("-ring-850") ? 520_000_000 : 430_000_000) : 340_000_000; return }          // (28 December, 04:55: with 850 MB at the start nearly every drive was warned some 18 seconds after it began and went on with 520; around then the chip itself stood still for 50 to 110 ms, again and again, in half of the drives. Now 520 from the start. -ring-850: as before)
                me.allHeld = false; me.allWanted = false; me.quiet.cancelAllOperations(); me.lock.lock(); me.asked.removeAll(); me.lock.unlock(); me.keptAt = -1; me.roadAsked = false
            }
        }
        return Int(os_proc_available_memory()) > roadBytes + 900_000_000
    }

    /// The stretch's ends (metres), for driving it round and round: nil when it is not to be repeated.
    var ends: (first: SIMD3<Float>, last: SIMD3<Float>, forward: SIMD3<Float>, headFirst: SIMD3<Float>)? { return views.count >= 4 && !LaunchArgs.all.contains("-playback-once") ? (views[0].pos, views[views.count - 1].pos, views[views.count - 1].forward, views[0].forward) : nil }
    private var last = 0; private var pair: (Int, Int, Float)?; private var lone = 0          // lone: only the view behind (-1) or ahead (1) is on the GPU
    private var carPair: (Int, Int, Float)?
    // ---- Steady at speed. The pictures stand three metres apart: at 300 km/h that is 27 of them a second, and the car's own, nine metres apart, nine.
    /// -pb-short-mix: one picture gives way to the next over the first 45 % of the way at any speed, as before; -pb-no-blur: no shutter; -pb-car-by-place: the car's pictures change by the place alone.
    private let shortMix = LaunchArgs.all.contains("-pb-short-mix"), noBlur = LaunchArgs.all.contains("-pb-no-blur"), carByPlace = LaunchArgs.all.contains("-pb-car-by-place")
    /// How long the shutter is open (s): half a frame of a 60 a second film is 1/120. -pb-shutter X: X times that.
    private let shutter: Float = { if let k = LaunchArgs.all.lastIndex(of: "-pb-shutter"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]) { return max(0, min(3, v)) / 120 }; return 0.8 / 120 }()
    private var carMix: (Int, Int, Float)?, wayAhead = SIMD3<Float>(1, 0, 0), sceneColour: MTLTexture?, sceneDepth: MTLTexture?
    private var carTurn = true, carSame = false, shadeSame = false, carKept = 0          // (Body.swift: a standing car's picture is used again)
    private(set) var framesBlurred = 0; private var laidIn: Double = 0, laidOf: Double = 0          // (how much of the frame the boxes of the pictures take, on average)
    struct MB { var ahead: SIMD4<Float>; var right: SIMD4<Float>; var up: SIMD4<Float>; var way: SIMD4<Float>; var size: SIMD4<Float> }
    /// 0 up to 55 km/h, 1 from 125 km/h on.
    private var haste: Float { let q: Float = max(0, min(1, (speed - 15) / 20)); return q * q * (3 - 2 * q) }
    /// The car's pictures: from one place's to a later one's over six tenths of a second at least, however fast the places go by. Slowly driven it is the place that counts, as before.
    private func steadyCar(_ c: (Int, Int, Float), _ dt: Double, jumped: Bool) -> (Int, Int, Float) {
        guard !carByPlace else { return c }
        guard !jumped, let m = carMix, m.1 < carViews.count, abs(m.1 - c.0) < 14 else { carMix = c; return c }
        let step: Float = Float(dt) / 0.6; var n: (Int, Int, Float) = m
        if m.0 == c.0 && m.1 == c.1 { n.2 += max(-step, min(step, c.2 - m.2)) }
        else {
            n.2 = min(1, m.2 + step)
            if n.2 >= 1 { n = m.1 == c.0 ? (c.0, c.1, 0) : (m.1, c.2 < 0.5 ? c.0 : c.1, 0); if n.0 == n.1 { n = (c.0, c.1, n.0 == c.0 ? 0 : 1) } }
        }
        carMix = n; return n
    }
    /// How much wind there is now: a breath while the car stands (it comes up in two or three seconds), none while it drives.
    /// Andrew, 25 December, 09:28: the wind in the trees was too big and looked fake. Now only what is thin stirs a little while he stands or rolls (pw_soft), nothing from 32 km/h on; the sea lives on. -wind: the wind of 24 December.
    static let plantsBlow: Bool = LaunchArgs.all.contains("-wind") || LaunchArgs.all.contains("-old-wind")
    private var breath: Float { if oldWind { return 1 }; if Playback.plantsBlow { return air }; return max(0, min(1, (9 - abs(speed)) / 7)) }
    private var air: Float = 0; private let oldWind = LaunchArgs.all.contains("-old-wind"), noonWind = LaunchArgs.all.contains("-wind-noon")
    private var swellNow: Float { if oldWind { return 1 }; let more: Float = noonWind ? 0.3 : 1.35; return 0.35 + more * air }
    /// The clouds' shadows: how much of the sun they take (-no-clouds: none), and the same field as cl_cloud, for the car. They lie on the far hills and the open sea only (cl_take); -road-clouds: on the street and the car too, as until 25 December, 11:00.
    private static let clouds: Float = LaunchArgs.all.contains("-no-clouds") ? 0 : 0.8, cloudsNear: Bool = LaunchArgs.all.contains("-road-clouds")
    private static let cloudsSay: Float = { if clouds <= 0 { return 0 }; return cloudsNear ? clouds + 2 : clouds }()
    static func cloud(_ x: Float, _ y: Float, _ t: Float) -> Float {
        if clouds <= 0 || !cloudsNear || LaunchArgs.all.contains("-old-wind") || LaunchArgs.all.contains("-wind-noon") { return 0 }
        let px: Float = x - 6.2 * t, py: Float = y - 4.4 * t; let a: Float = sin(0.023 * px + 1.4 * sin(0.017 * py + 0.6)), b: Float = sin(0.027 * py - 1.2 * sin(0.019 * px + 1.9)), c: Float = 0.45 * sin(0.071 * px + 0.053 * py + 1.1 * sin(0.041 * py))
        let q: Float = max(0, min(1, (a + b + c - 0.35) / 0.9)); return clouds * q * q * (3 - 2 * q)
    }
    /// The road's own sheet (Road.swift); -no-road-sheet: none, -road-far M: how far from the camera it is shown, -road-always: also when the camera looks straight ahead.
    private var seaSheet: SeaSheet?, seaFirst = false, seaIn: Float = 0; private static let shotsAlways: Bool = LaunchArgs.all.contains("-shots-always")
    private let seaFast: Bool = !LaunchArgs.all.contains("-sea-slow-only")
    private var roadSheet: RoadSheet?; private static let roadAlways: Bool = LaunchArgs.all.contains("-road-always")
    /// -sea-squares: the pictures' own cloud shadows and guesses on the live sea, as until 25 December, 07:00 (dark squares).
    static let seaSquares: Bool = LaunchArgs.all.contains("-sea-squares")
    private static let roadFar: Float = { let a: [String] = LaunchArgs.all; if let k = a.firstIndex(of: "-road-far"), k + 1 < a.count, let x = Float(a[k + 1]) { return x }; return RoadSheet.near ? 26 : 50 }()
    /// What the wind moves and what is sea, by picture (playback/tags.py -> playback-car/tags.bin); -old-tags: the packs' own marks.
    private var tagAt: [String: [(set: Int, from: Int, count: Int)]] = [:], tagSets: [Data] = []          // (a picture that was cut anew has marks in two sets: those with as many marks as the picture has pieces are its own)
    /// (tags.json with tags.bin, and tags-1 to tags-9, each with what came later)
    private var tagsMissing = 0          // pictures loaded without marks of their own
    /// -no-tags tags-8,tags-9: these sets of marks are not read (which of them took pieces out of the plants).
    private static let tagsLeft: [String] = { let a: [String] = LaunchArgs.all; guard let k = a.lastIndex(of: "-no-tags"), k + 1 < a.count else { return [] }; return a[k + 1].components(separatedBy: ",") }()
    /// The one clean sky (sky_pano.py): "SKY1", its two sizes, then its points, 4 bytes each.
    private var oneSky: MTLTexture?
    private static func readSky(_ device: MTLDevice, _ file: URL) -> MTLTexture? {
        if LaunchArgs.all.contains("-sky-old") { return nil }; guard let b = try? Data(contentsOf: file), b.count > 12 else { return nil }; let h: [UInt8] = [UInt8](b.prefix(12)); guard h[0] == 0x53, h[1] == 0x4B, h[2] == 0x59, h[3] == 0x31 else { return nil }
        let w: Int = Int(h[4]) | Int(h[5]) << 8 | Int(h[6]) << 16, k: Int = Int(h[8]) | Int(h[9]) << 8 | Int(h[10]) << 16; guard w > 1, k > 1, w <= 8192, k <= 8192, b.count == 12 + w * k * 4 else { return nil }
        let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm, width: w, height: k, mipmapped: false); d.usage = .shaderRead; d.storageMode = .shared; guard let t = device.makeTexture(descriptor: d) else { return nil }
        b.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in if let p = raw.baseAddress { t.replace(region: MTLRegionMake2D(0, 0, w, k), mipmapLevel: 0, withBytes: p + 12, bytesPerRow: w * 4) } }; return t }
    private func openTags(_ folder: URL) {
        if LaunchArgs.all.contains("-old-tags") { return }
        for name in ["tags", "tags-1", "tags-2", "tags-3", "tags-4", "tags-5", "tags-6", "tags-7", "tags-8", "tags-9", "tags-10"] where !Playback.tagsLeft.contains(name) {
            guard let j = try? Data(contentsOf: folder.appendingPathComponent(name + ".json")), let o = (try? JSONSerialization.jsonObject(with: j)) as? [String: [Int]], let b = try? Data(contentsOf: folder.appendingPathComponent(name + ".bin"), options: .alwaysMapped) else { continue }
            lock.lock(); let at: Int = tagSets.count; tagSets.append(b); for (k, v) in o where v.count == 2 && v[0] >= 0 && v[1] >= 0 && v[0] + v[1] <= b.count { tagAt[k, default: []].append((set: at, from: v[0], count: v[1])) }; lock.unlock()
        }
    }
    private var windSays: SIMD4<Float> { if oldWind { return SIMD4<Float>(1, 1, 1, 1) }; if noonWind { return SIMD4<Float>(1, 0.3, 0.4, 0.5) }; return SIMD4<Float>(1, Playback.plantsBlow ? 2 : 3, 1, Playback.cloudsSay) }          // (u.q in pf_at; 2: pw_wind)
    private let stillAir = LaunchArgs.all.contains("-playback-still"), noOver = LaunchArgs.all.contains("-playback-bare"), costRun = LaunchArgs.all.contains("-playback-cost"), gpuCost = Playback.gpuCostAsked, gpuCost2 = LaunchArgs.all.contains("-gpu-cost2"); private static let gpuCostAsked: Bool = LaunchArgs.all.contains("-gpu-cost") || LaunchArgs.all.contains("-gpu-cost2")
    private let keepFile = LaunchArgs.all.contains("-pb-file-order")
    /// What is drawn over the pictures is being said into their own pass (its pipelines must know the second colour: Drive.swift, Alive.swift).
    static var joining = false
    static var carBox = SIMD4<Float>(0, 0, 0, 0)          // the car on the screen, from its left upper to its right lower corner, 0 to 1 (nought: turned away from, or not drawn): the dissolve at the lap line
    /// Drawn over the pictures while their depth is still in the tile (1 - 9.6 / distance in inches): what flies and falls beside the road stands behind its palms and rails (Life.swift).
    static var amid: ((MTLRenderCommandEncoder, simd_float4x4) -> Void)?
    static var amidDone = false
    /// The instruments hidden, the screen's pictures readable (only while -playback-cost measures them).
    var hideHUD: Bool { return Playback.drawing && way.noHUD }
    var openScreen: Bool { return way.open }
    /// This frame is to be finished in one pass.
    var joins: Bool { return way.joined && !way.depth16 }
    private(set) var freshNow = false; private var shownOnce = Set<String>()          // a picture is on the screen for the first time in this frame
    private var gpuFresh = Tally(), worstFresh: Double = 0, worstLater: Double = 0
    private var meter: GPUMeasure?; private var ready1: MTLResidencySet?; private var queueKnows = false; private let readyLock = NSLock()
    private var pool: [String: [MTLTexture]] = [:]          // pictures let go, to be written over with the next ones: nothing is made or freed on the GPU while driving
    /// Nothing drawn over the pictures (to measure what the second pass costs).
    static var bare: Bool { return drawing && (shared?.way.bare ?? false) }
    private let liveCar = LaunchArgs.all.contains("-playback-live-car")
    var carReady: Bool { return carPair != nil || turnNow != nil }
    /// For the film (Film.swift): which pictures this frame is made of.
    var filmFacts: [Double] { return [Double(pair?.0 ?? -1), Double(pair?.1 ?? -1), Double(mixNow), Double(lone), Playback.drawing ? 1 : 0, Double(carPair?.0 ?? -1), Double(carPair?.2 ?? 0)] }
    /// The car's own shadow, thrown and laid afresh each frame (Shadow.swift); nil: the old multiplied picture.
    private var carShadow: CarShadow?
    /// How the road rises under the car, a metre ahead and a metre to its left: the cloud stood its car level, so on the hill its rear tyres hung 4 cm over the
    /// road; now it stands along the road (-playback-level-car: as before).
    private var riseNow = SIMD2<Float>(0, 0); private let levelCar: Bool = LaunchArgs.all.contains("-playback-level-car")
    // what was drawn, for drive-status.json
    private static let longest = 16383; private var drawsSent = 0
    private var framesFromRing = 0, framesFromViews = 0, framesFromLevel = 0, framesWaiting = 0, framesLone = 0, framesCar = 0, gpuFrames = 0; private var gpuSeconds: Double = 0; private var gpuWorst: Double = 0; private var gpuAll = Tally()
    private var fetchState = "none"; private var loadErrors = 0; private var why = ""; private var piecesDrawn = 0

    init?(device: MTLDevice, levelFolder: URL, documents: URL) {
        guard let k = LaunchArgs.all.lastIndex(of: "-playback") else { return nil }
        self.device = device; setWays()
        if !LaunchArgs.all.contains("-pb-no-residency") { let rd = MTLResidencySetDescriptor(); rd.label = "cloud views"; rd.initialCapacity = 256; ready1 = try? device.makeResidencySet(descriptor: rd) }
        if GPUMeasure.wanted { meter = GPUMeasure(device: device); meter?.burst() }
        let kept = documents.appendingPathComponent("playback")
        for f in [levelFolder.appendingPathComponent("playback"), kept] where FileManager.default.fileExists(atPath: f.appendingPathComponent("index.json").path) {
            if open(f) { fetchState = "local"; break }
        }
        if !LaunchArgs.all.contains("-no-ring") {
            for f in [levelFolder.appendingPathComponent("playback-ring"), documents.appendingPathComponent("playback-ring")] where ring.isEmpty { openRing(f) }
        }
        for f in [levelFolder.appendingPathComponent("playback-car"), documents.appendingPathComponent("playback-car")] where tagAt.isEmpty { openTags(f) }
        for f in [levelFolder.appendingPathComponent("playback-car"), documents.appendingPathComponent("playback-car")] where oneSky == nil { oneSky = Playback.readSky(device, f.appendingPathComponent("sky.bin")) }
        if views.isEmpty, k + 1 < LaunchArgs.all.count, LaunchArgs.all[k + 1].hasPrefix("http"), let base = URL(string: LaunchArgs.all[k + 1]) { fetch(from: base, to: kept) }
        do {
            if CarBody.wanted, let f = ringFolder, FileManager.default.fileExists(atPath: f.appendingPathComponent("body.json").path) {          // (the car as one solid body: Body.swift)
                let carFolder: URL? = [levelFolder.appendingPathComponent("playback-car"), documents.appendingPathComponent("playback-car")].first { FileManager.default.fileExists(atPath: $0.appendingPathComponent("car3.json").path) }
                if RealCar.wanted, carFolder != nil { do { library = try device.makeLibrary(source: [Playback.leaves + Playback.source, CarBody.source, RealCar.around, RealCar.source].joined(separator: "\n"), options: nil) } catch { RealCar.says = "shader: " + String("\(error)".prefix(600)); NSLog("CELLS PLAYBACK real car, shader: %@", "\(error)") } }
                let realLibrary: MTLLibrary? = library
                if library == nil { do { library = try device.makeLibrary(source: Playback.leaves + Playback.source + CarBody.source, options: nil) } catch { NSLog("CELLS PLAYBACK solid car, shader: %@", "\(error)") } }
                if let l = library { solid = CarBody(device: device, library: l, folder: f, format: .bgra8Unorm, deepFormat: way.depth16 ? .depth16Unorm : .depth32Float) }
                if let l = realLibrary, let b = solid, let c = carFolder { real = RealCar(device: device, library: l, folder: c, format: .bgra8Unorm, body: b) }
            }
            if library == nil { library = try device.makeLibrary(source: Playback.leaves + Playback.source, options: nil) }
            let d = MTLDepthStencilDescriptor(); d.depthCompareFunction = .lessEqual; d.isDepthWriteEnabled = true; depthWrite = device.makeDepthStencilState(descriptor: d)
            let n = MTLDepthStencilDescriptor(); n.depthCompareFunction = .always; n.isDepthWriteEnabled = false; depthNone = device.makeDepthStencilState(descriptor: n)
            let l = MTLDepthStencilDescriptor(); l.depthCompareFunction = .lessEqual; l.isDepthWriteEnabled = false; depthLook = device.makeDepthStencilState(descriptor: l)
            let sd = MTLSamplerDescriptor(); sd.minFilter = .linear; sd.magFilter = .linear; sd.mipFilter = .notMipmapped; sd.sAddressMode = .clampToEdge; sd.tAddressMode = .clampToEdge
            sampler = device.makeSamplerState(descriptor: sd); warm(.bgra8Unorm); warmRest(.bgra8Unorm); if !ring.isEmpty { warmRing(.bgra8Unorm) }
            if !LaunchArgs.all.contains("-no-sea-sheet") { for f in [levelFolder.appendingPathComponent("playback-car"), documents.appendingPathComponent("playback-car")] where seaSheet == nil { seaSheet = SeaSheet(device: device, folder: f) } }
            if !LaunchArgs.all.contains("-no-road-sheet") { for f in [levelFolder.appendingPathComponent("playback-car"), documents.appendingPathComponent("playback-car")] where roadSheet == nil { roadSheet = RoadSheet(device: device, folder: f) } }
            for f in [levelFolder.appendingPathComponent("playback-car"), documents.appendingPathComponent("playback-car")] where asphalt == nil { asphalt = Asphalt(device: device, folder: f) }
            if !LaunchArgs.all.contains("-playback-old-shadow") || costRun { carShadow = CarShadow(device: device, levelFolder: levelFolder) }
        } catch { NSLog("CELLS PLAYBACK shader: %@", "\(error)"); return nil }
        NSLog("CELLS PLAYBACK views=%lld cars=%lld state=%@", Int64(views.count), Int64(cars.count), fetchState)
    }

    /// The flags, and for -playback-cost the list of ways it goes through.
    private func setWays() {
        let all: [String] = LaunchArgs.all; var w = Way()
        w.sorted = !all.contains("-pb-file-order"); w.shaders = w.sorted && !all.contains("-pb-old-shaders"); w.cull = w.sorted && !all.contains("-pb-no-cull")
        let old: Bool = all.contains("-pb-mix-old") || !w.shaders; w.one = !old || all.contains("-pb-one"); w.settle = !old || all.contains("-pb-settle"); w.soft = !old || all.contains("-pb-soft"); if !old { w.to = all.contains("-pb-short") ? 0.45 : 1 }; w.depth16 = all.contains("-pb-depth16"); w.still = stillAir; w.bare = noOver; w.joined = !all.contains("-pb-two-passes"); w.oldShadow = all.contains("-playback-old-shadow")
        if let k = all.lastIndex(of: "-pb-fade"), k + 2 < all.count, let a = Float(all[k + 1]), let b = Float(all[k + 2]), a >= 0, b <= 1, b - a >= 0.05 { w.from = a; w.to = b }
        w.rank = all.contains("-gpu-rank"); if let k = all.lastIndex(of: "-gpu-hold"), k + 1 < all.count, let v = Int(all[k + 1]) { w.hold = max(1, min(4, v)) }
        if all.contains("-gpu2-old") { w.asBefore2() }; if all.contains("-no-few-car") { w.fewCar = false }; if all.contains("-no-kept-sun") { w.keptSun = false }; if all.contains("-no-half-lit") { w.halfLit = false }
        if all.contains("-no-small-smear") { w.smearSmall = false }; if all.contains("-no-way-rate") { w.wayRate = false }; if all.contains("-no-even-plain") { w.evenPlain = false }; if all.contains("-no-wheel-mark") { w.wheelMark = false }
        if all.contains("-no-lean-shots") { w.leanShots = false }; if all.contains("-no-squeeze") { w.squeeze = false }
        if all.contains("-gpu-old") { w.asBefore() }; if all.contains("-no-gpu-plain") { w.plain = false }; if all.contains("-no-gpu-box") { w.boxed = false }; if all.contains("-no-gpu-behind") { w.behind = false }; if all.contains("-no-gpu-car") { w.keepCar = false }; if all.contains("-no-gpu-tight") { w.smallCar = false }; if all.contains("-no-gpu-shade") { w.shadeAsked = false }
        way = w; if gpuCost2 { setGpuWays2(w); return }; if gpuCost { setGpuWays(w); return }; if !costRun { return }
        var base = Way(); base.still = stillAir; base.one = w.one; base.settle = w.settle; base.soft = w.soft; base.from = w.from; base.to = w.to
        var list: [Way] = []
        func put(_ name: String, _ change: (inout Way) -> Void) { var x = base; x.name = name; change(&x); list.append(x) }
        put("the default") { _ in }
        put("two passes, as before") { $0.joined = false }
        put("nothing drawn over it") { $0.bare = true }
        put("the instruments hidden") { $0.noHUD = true }
        put("the screen's pictures readable, as before") { $0.open = true }
        put("both views all the way, as this morning") { $0.one = false; $0.settle = false; $0.soft = false; $0.from = 0; $0.to = 0.6 }
        put("4 times: the default") { $0.copies = 4 }
        put("8 times: the default") { $0.copies = 8 }
        put("8 times: the car's old shadow") { $0.copies = 8; $0.oldShadow = true }
        put("4 times: both views, as this morning") { $0.copies = 4; $0.one = false; $0.settle = false; $0.soft = false; $0.from = 0; $0.to = 0.6 }
        put("8 times: both views, as this morning") { $0.copies = 8; $0.one = false; $0.settle = false; $0.soft = false; $0.from = 0; $0.to = 0.6 }
        put("8 times: one sample") { $0.copies = 8; $0.soft = false }
        put("8 times: no wind or water") { $0.copies = 8; $0.still = true }
        put("8 times: nothing drawn over it") { $0.copies = 8; $0.bare = true }
        put("8 times: no culling") { $0.copies = 8; $0.cull = false }
        ways = list; tallies = [Tally](repeating: Tally(), count: list.count)
    }
    /// -gpu-cost: the frame as before 25 December, each saving alone on top of that, all of them; four times over (GPUMeasure tells the clock beside it), then the first and the last as they are played.
    private func setGpuWays(_ w: Way) {
        var old = w; old.asBefore(); var list: [Way] = []
        func put(_ name: String, _ from: Way, _ copies: Int, _ change: (inout Way) -> Void) { var x = from; x.name = name; x.copies = copies; change(&x); list.append(x) }
        put("4 times: as before", old, 4) { _ in }
        put("4 times: laid in plainly", old, 4) { $0.plain = true }
        put("4 times: only the box of each picture", old, 4) { $0.boxed = true }
        put("4 times: what lies behind, far behind", old, 4) { $0.behind = true }
        put("4 times: the car's picture kept", old, 4) { $0.keepCar = true }
        put("4 times: the car's picture no larger than it", old, 4) { $0.smallCar = true }
        put("4 times: shadows in the wind only where there are any", old, 4) { $0.shadeAsked = true }
        put("4 times: all that keep the picture", w, 4) { _ in }
        put("4 times: the next nearest alone", old, 4) { $0.rank = true }
        put("4 times: scenery every second frame", old, 4) { $0.hold = 2 }
        put("4 times: everything", w, 4) { $0.rank = true; $0.hold = 2 }
        put("once: as before", old, 1) { _ in }
        put("once: everything", w, 1) { $0.rank = true; $0.hold = 2 }
        ways = list; tallies = [Tally](repeating: Tally(), count: list.count)
    }
    /// -gpu-cost2: the same for the savings at speed. The ways take turns quickly, so that each is measured on the whole road and not on a piece of it.
    private func setGpuWays2(_ w: Way) {
        var old = w; old.asBefore2(); var list: [Way] = []
        func put(_ name: String, _ from: Way, _ copies: Int, _ change: (inout Way) -> Void) { var x = from; x.name = name; x.copies = copies; change(&x); list.append(x) }
        put("4 times: as before", old, 4) { _ in }
        put("4 times: the car with less", old, 4) { $0.fewCar = true }
        put("4 times: the car's own shadow kept", old, 4) { $0.keptSun = true }
        put("4 times: the sun's shadow on the lit side alone", old, 4) { $0.halfLit = true }
        put("4 times: the wheels' samples marked", old, 4) { $0.wheelMark = true }
        put("4 times: the smear on the scenery's own pixels", old, 4) { $0.smearSmall = true }
        put("4 times: that, and fewer pixels at the edges", old, 4) { $0.smearSmall = true; $0.wayRate = true }
        put("4 times: swung round, leaner pictures", old, 4) { $0.leanShots = true }
        put("4 times: swung round, fewer columns (with the small smear)", old, 4) { $0.smearSmall = true; $0.squeeze = true }
        put("4 times: laid in plainly where nothing smears", old, 4) { $0.evenPlain = true }
        put("4 times: all of them", w, 4) { _ in }
        put("once: as before", old, 1) { _ in }
        put("once: all of them", w, 1) { _ in }
        ways = list; tallies = [Tally](repeating: Tally(), count: list.count)
    }
    /// -playback-cost: 4 seconds of drawn frames for each way in turn (from 5 s after the first), the first 0.7 s of each left out.
    private func turnWays(_ dt: Double) {
        if ways.isEmpty { return }
        wayClock += dt; let on: Double = wayClock - 5
        if on < 0 { wayNow = -1; return }
        let long: Double = gpuCost2 ? 0.7 : (gpuCost ? 3.4 : 4), k: Int = Int(on / long); let into: Double = on - Double(k) * long; let which: Int = k % ways.count
        if way.name != ways[which].name { way = ways[which]; if which == 0 && k > 0 && (!gpuCost2 || k / ways.count % 6 == 0) { sayCost() } }
        wayNow = into > (gpuCost2 ? 0.2 : 0.7) ? which : -1
    }
    private func sayCost() {
        lock.lock(); let t = tallies; lock.unlock()
        for k in 0..<min(t.count, ways.count) { NSLog("CELLS PLAYBACK COST %@: median %.2f ms, 95%% %.2f ms, frames %lld", ways[k].name, t[k].at(0.5), t[k].at(0.95), Int64(t[k].n)) }
    }

    private func vec(_ a: Any?) -> SIMD3<Float>? {
        guard let n = a as? [NSNumber], n.count == 3 else { return nil }
        return SIMD3<Float>(n[0].floatValue, n[1].floatValue, n[2].floatValue)
    }
    private func view(_ v: [String: Any]) -> View? {
        guard let name = v["name"] as? String, let s = v["s"] as? NSNumber, let p = vec(v["pos"]), let r = vec(v["right"]), let u = vec(v["up"]), let fw = vec(v["forward"]), let a = v["front"] as? NSNumber, let b = v["back"] as? NSNumber else { return nil }
        return View(name: name, s: s.floatValue, pos: p, right: r, up: u, forward: fw, front: a.intValue, edge: (v["edge"] as? NSNumber)?.intValue ?? 0, back: b.intValue)
    }

    /// Reads playback/index.json. False when the folder has no usable views.
    private func open(_ f: URL) -> Bool {
        guard let d = try? Data(contentsOf: f.appendingPathComponent("index.json")), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any], (j["version"] as? NSNumber)?.intValue == 2,
              let list = j["views"] as? [[String: Any]], let sz = j["size"] as? [NSNumber], sz.count == 2, let th = j["tanH"] as? NSNumber, let tv = j["tanV"] as? NSNumber else { return false }
        let out: [View] = list.compactMap { view($0) }
        guard out.count >= 2 else { return false }
        size = (sz[0].intValue, sz[1].intValue); tanH = th.floatValue; tanV = tv.floatValue; if let g = j["grow"] as? NSNumber { grow = g.floatValue }; softPack = ((j["soft"] as? NSNumber)?.intValue ?? 0) > 0
        views = out.sorted { $0.s < $1.s }; folder = f
        if let c = j["car"] as? [String: Any], let cl = c["views"] as? [[String: Any]], let cr = c["crop"] as? [NSNumber], cr.count == 4 {
            carCrop = SIMD4<Float>(cr[0].floatValue, cr[1].floatValue, cr[2].floatValue, cr[3].floatValue)
            var made: [CarView] = []
            for x in cl { if let v = view(x), let at = vec(x["car"]), let yw = x["yaw"] as? NSNumber { made.append(CarView(view: v, car: at, yaw: yw.floatValue)) } }
            cars = onTheHill(made.sorted { $0.view.s < $1.view.s }); carMesh = !oldCar && ((c["mesh"] as? NSNumber)?.intValue ?? 0) > 0
        }
        carViews = cars.map { $0.view }; carHome = []
        for c in cars {
            var best = 0, bd = Float.greatestFiniteMagnitude
            for k in 0..<views.count { let d: Float = abs(views[k].s - c.view.s); if d < bd { bd = d; best = k } }
            carHome.append(best)
        }
        // one list of corners for every view: four corners and two triangles a piece
        var most = 1; for v in views { most = max(most, max(v.front, v.back)) }; for c in cars { most = max(most, max(c.view.front, c.view.back)) }
        // (16 bits a corner: longer runs go in several draws)
        let run: Int = min(most, Playback.longest); var ix = [UInt16](); ix.reserveCapacity(run * 6)
        for q in 0..<run { let a = UInt16(q * 4); ix.append(a); ix.append(a + 1); ix.append(a + 2); ix.append(a); ix.append(a + 2); ix.append(a + 3) }
        maxPieces = most; indices = device.makeBuffer(bytes: ix, length: ix.count * 2, options: .storageModeShared)
        return indices != nil
    }

    /// Fetches index.json and every view from `base` into `to`, four at a time; the views open when all are there.
    private func fetch(from base: URL, to: URL) {
        fetchState = "fetching"
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            try? FileManager.default.createDirectory(at: to, withIntermediateDirectories: true)
            func get(_ name: String) -> Bool {
                let dst = to.appendingPathComponent(name); if FileManager.default.fileExists(atPath: dst.path) { return true }
                for _ in 0..<3 { if let d = try? Data(contentsOf: base.appendingPathComponent(name)), d.count > 16, (try? d.write(to: dst, options: .atomic)) != nil { return true } }
                return false
            }
            let tmp = to.appendingPathComponent("index.fetching.json"); try? FileManager.default.removeItem(at: tmp)
            guard let d = try? Data(contentsOf: base.appendingPathComponent("index.json")), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
                  let list = j["views"] as? [[String: Any]] else { self?.lock.lock(); self?.fetchState = "no index at the address"; self?.lock.unlock(); return }
            let cut: Bool = (((j["car"] as? [String: Any])?["mesh"] as? NSNumber)?.intValue ?? 0) > 0
            func carFiles(_ n: String) -> [String] { if cut { return [n + "-c.astc", n + ".m", n + "-s.astc", n + ".q"] }; return [n + ".astc", n + "-s.astc", n + ".q"] }
            let listed: [String] = list.compactMap { $0["name"] as? String }.flatMap { [$0 + ".astc", $0 + "-b.astc", $0 + ".q"] } + ((j["car"] as? [String: Any])?["views"] as? [[String: Any]] ?? []).compactMap { $0["name"] as? String }.flatMap { carFiles($0) }
            let names: [String] = Array(Set(listed)).sorted()          // (several places may share one picture of the car)
            let failed = NSLock(); let count = FetchCount(); let group = DispatchGroup(); let gate = DispatchSemaphore(value: 4)
            for n in names {
                gate.wait(); group.enter()
                DispatchQueue.global(qos: .utility).async {
                    let ok = get(n); failed.lock(); if !ok { count.bad += 1 }; count.done += 1; let dn = count.done; failed.unlock()
                    if dn % 8 == 0 { self?.lock.lock(); self?.fetchState = "fetching \(dn) of \(names.count)"; self?.lock.unlock() }
                    gate.signal(); group.leave()
                }
            }
            group.wait(); let bad = count.bad
            if bad == 0, (try? d.write(to: to.appendingPathComponent("index.json"), options: .atomic)) != nil {
                DispatchQueue.main.async { if let me = self, me.open(to) { me.lock.lock(); me.fetchState = "fetched"; me.lock.unlock(); NSLog("CELLS PLAYBACK fetched views=%lld", Int64(me.views.count)) } }
            } else { self?.lock.lock(); self?.fetchState = "\(bad) of \(names.count) files could not be fetched"; self?.lock.unlock() }
        }
    }

    private func picture(_ u: URL) -> MTLTexture? {
        guard let a = try? Data(contentsOf: u, options: .mappedIfSafe), a.count > 16 else { return nil }
        let b0 = a.startIndex; guard a[b0] == 0x13, a[b0 + 1] == 0xAB, a[b0 + 2] == 0xA1, a[b0 + 3] == 0x5C else { return nil }
        let bw = Int(a[b0 + 4]), bh = Int(a[b0 + 5]); guard bw > 0, bh > 0 else { return nil }
        let w = Int(a[b0 + 7]) | Int(a[b0 + 8]) << 8 | Int(a[b0 + 9]) << 16, h = Int(a[b0 + 10]) | Int(a[b0 + 11]) << 8 | Int(a[b0 + 12]) << 16
        let formats: [Int: MTLPixelFormat] = [44: .astc_4x4_ldr, 55: .astc_5x5_ldr, 66: .astc_6x6_ldr, 88: .astc_8x8_ldr]; guard let format = formats[bw * 10 + bh] else { return nil }
        let across = (w + bw - 1) / bw, down = (h + bh - 1) / bh; guard a.count >= 16 + across * down * 16 else { return nil }
        let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: w, height: h, mipmapped: false); td.usage = .shaderRead; td.storageMode = .shared
        lock.lock(); var spare: MTLTexture?; let key = "\(format.rawValue)-\(w)-\(h)"; if let have = pool[key], !have.isEmpty { spare = pool[key]?.removeLast() }; lock.unlock()
        guard let t = spare ?? device.makeTexture(descriptor: td) else { return nil }
        a.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in if let base = raw.baseAddress { t.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0, slice: 0, withBytes: base + 16, bytesPerRow: across * 16, bytesPerImage: across * down * 16) } }
        return t
    }
    /// The pieces sorted: by kind (what lies in front, plain: still, in the wind, water; cut out: still, in the wind; what lies behind; each apart
    /// from those at the picture's rim), then by block of the picture, then near to far. Off the main thread.
    private func arrange(_ file: MTLBuffer, _ v: View, _ size: (Int, Int), soft: Bool, nearFirst: Bool = false) -> (MTLBuffer, [Part], [Int])? {          // (nearFirst: what lies behind things nearest first too: right where the pieces write their depth, wrong where they only ask it, as down the road)

        let n: Int = v.front + v.back; let src: UnsafeMutableRawPointer = file.contents()
        guard n > 0, n < 1 << 20, let out = device.makeBuffer(length: n * 20, options: .storageModeShared) else { return nil }
        let dst: UnsafeMutableRawPointer = out.contents(); let W = Float(size.0), H = Float(size.1), across: Int = (size.0 + 127) / 128
        let rimX: Float = 0.09 * W + 2, rimY: Float = 0.09 * H + 2
        var keys = [UInt64](); keys.reserveCapacity(n); lock.lock(); let mine: [(set: Int, from: Int, count: Int)] = tagAt[v.name] ?? [], tag = mine.last { $0.count == n }, tags: Data = tag.map { tagSets[$0.set] } ?? Data(); if tag == nil && !tagAt.isEmpty { tagsMissing += 1 }; lock.unlock()
        if let from = tag?.from { tags.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in for i in 0..<n { let o: Int = i * 20 + 6; let f: UInt16 = src.load(fromByteOffset: o, as: UInt16.self); src.storeBytes(of: (f & 7) | (UInt16(raw[from + i] & 7) << 3), toByteOffset: o, as: UInt16.self) } } }
        for i in 0..<n {
            let at: Int = i * 20
            let xi: Int = Int(src.load(fromByteOffset: at, as: UInt16.self)), yi: Int = Int(src.load(fromByteOffset: at + 2, as: UInt16.self))
            let si: Int = Int(src.load(fromByteOffset: at + 4, as: UInt16.self)), flag: Int = Int(src.load(fromByteOffset: at + 6, as: UInt16.self))
            let kind: Int = flag & 7, made: Int = flag >> 3; var cls = 0
            if made == 3 || (made == 4 && Playback.noVeil) { continue }          // (gone: a bend sign. They stood somewhere else in every group of pictures: playback/signs.py)
            if i >= v.front { cls = 5 } else if made == 4 { cls = 0 } else if kind == 1 && soft { cls = made == 1 ? 7 : 6 } else if kind == 1 || kind == 2 { cls = made == 1 ? 4 : 3 } else if made == 1 || made == 2 { cls = made }
            let x = Float(xi), y = Float(yi), s = Float(si)
            let inX: Bool = x > rimX && x + s < W - rimX, inY: Bool = y > rimY && y + s < H - rimY; let rim: Int = inX && inY ? 0 : 1
            let block: Int = min(4095, (yi / 128) * across + xi / 128)
            let h: Float = max(0, src.load(fromByteOffset: at + 8, as: Float.self)); let near: UInt64 = UInt64(h.bitPattern >> 3); let far: UInt64 = soft && cls >= (nearFirst ? 6 : 5) ? near : 0x0FFF_FFFF - near          // (what is laid over: far to near)
            let kindBits: UInt64 = UInt64(cls * 2 + rim) << 60, blockBits: UInt64 = UInt64(block) << 48, farBits: UInt64 = far << 20
            let key: UInt64 = kindBits | blockBits | farBits | UInt64(i); keys.append(key)
        }
        keys.sort()
        var parts: [Part] = [], starts = [Int](repeating: 0, count: 17), before: UInt64 = .max
        for j in 0..<keys.count {
            let key: UInt64 = keys[j]; let i: Int = Int(key & 0xF_FFFF), place: UInt64 = key >> 48; let at: Int = i * 20
            dst.advanced(by: j * 20).copyMemory(from: src.advanced(by: at), byteCount: 20)
            let x = Float(src.load(fromByteOffset: at, as: UInt16.self)) - W * 0.5, y = Float(src.load(fromByteOffset: at + 2, as: UInt16.self)) - H * 0.5
            let s = Float(src.load(fromByteOffset: at + 4, as: UInt16.self)); let h: Float = src.load(fromByteOffset: at + 8, as: Float.self)
            let wx: Float = src.load(fromByteOffset: at + 12, as: Float.self), wy: Float = src.load(fromByteOffset: at + 16, as: Float.self)
            let tilt: Float = (abs(wx) + abs(wy)) * (s * 0.5 + grow); let lo: Float = max(0, h - tilt), hi: Float = max(0, h + tilt)
            let x1: Float = x + s + grow, y1: Float = y + s + grow
            if place != before {
                before = place; parts.append(Part(group: Int(key >> 60), first: j, count: 1, x0: x - grow, x1: x1, y0: y - grow, y1: y1, h0: lo, h1: hi))
            } else {
                let k: Int = parts.count - 1
                parts[k].count += 1; parts[k].x0 = min(parts[k].x0, x - grow); parts[k].x1 = max(parts[k].x1, x1)
                parts[k].y0 = min(parts[k].y0, y - grow); parts[k].y1 = max(parts[k].y1, y1); parts[k].h0 = min(parts[k].h0, lo); parts[k].h1 = max(parts[k].h1, hi)
            }
        }
        for g in 0..<17 { starts[g] = parts.firstIndex { $0.group >= g } ?? parts.count }
        return (out, parts, starts)
    }

    // ---- Reading a picture costs next to nothing (25 December, 20:10; -old-load: as before). Before: two files mapped and unmapped, a third copied twice, two buffers made and let go, the pieces' keys sorted by comparing, and the GPU's
    // list of memory renewed, for each of up to 190 pictures a second at 300 km/h. Now: the files are read into memory that stays (Desk), the keys sorted digit by digit (the same order, to the last piece: -check-load compares),
    // the pieces laid into a buffer that an earlier picture has left, and the GPU's list renewed only when something new was made. drive-status.json, playback.loading: what each part cost
    /// Where one picture is read and sorted; as many as read at once, and they stay.
    private final class Desk {
        private(set) var file: UnsafeMutableRawPointer = UnsafeMutableRawPointer.allocate(byteCount: 4 << 20, alignment: 16384); private var room: Int = 4 << 20
        private(set) var keys: UnsafeMutablePointer<UInt64> = UnsafeMutablePointer<UInt64>.allocate(capacity: 2 << 16); private var most: Int = 1 << 16          // (twice as many: from one half into the other)
        let digits: UnsafeMutablePointer<UInt32> = UnsafeMutablePointer<UInt32>.allocate(capacity: 4 * 2048)
        func need(_ n: Int) { if n > room { file.deallocate(); room = (n + 0xF_FFFF) & ~0xF_FFFF; file = UnsafeMutableRawPointer.allocate(byteCount: room, alignment: 16384) } }
        func sort(_ n: Int) { if n > most { keys.deallocate(); most = n + 4096; keys = UnsafeMutablePointer<UInt64>.allocate(capacity: 2 * most) } }
        var half: Int { return most }
        var wood: [Int] = []          // (which of the picture just arranged are trunks and poles: mark 8)
        /// The whole file; how many bytes, 0: it cannot be read.
        func read(_ u: URL) -> Int {
            let f: Int32 = Darwin.open(u.path, O_RDONLY); if f < 0 { return 0 }; defer { _ = Darwin.close(f) }
            var st = stat(); if fstat(f, &st) != 0 || st.st_size <= 0 { return 0 }; let n = Int(st.st_size); need(n); var at = 0
            while at < n { let got: Int = pread(f, file + at, n - at, off_t(at)); if got <= 0 { return 0 }; at += got }
            return n
        }
        deinit { file.deallocate(); keys.deallocate(); digits.deallocate() }
    }
    private let oldLoad = LaunchArgs.all.contains("-old-load"), checkLoad = LaunchArgs.all.contains("-check-load")
    private var desks: [Desk] = [], grounds: [Int: [MTLBuffer]] = [:], known = Set<ObjectIdentifier>()          // (grounds: buffers let go, by length; known: what the GPU's list holds, with readyLock)
    struct Loads { var n = 0, bytes = 0, made = 0, told = 0, unlike = 0; var read: Double = 0, laid: Double = 0, sorted: Double = 0, all: Double = 0; var second = 0, inSecond = 0, bytesInSecond = 0, most = 0, mostBytes = 0, moving = 0, movingBytes = 0; var movingFor: Double = 0 }
    private var loads = Loads(), loadsAt: Double = 0
    private static func spent() -> Double { return Double(clock_gettime_nsec_np(CLOCK_THREAD_CPUTIME_ID)) * 1e-6 }          // (what this thread has worked, ms: waiting for the disk is not in it)
    private func desk() -> Desk { lock.lock(); let d: Desk? = desks.popLast(); lock.unlock(); return d ?? Desk() }
    private func away(_ d: Desk) { lock.lock(); if desks.count < 8 { desks.append(d) }; lock.unlock() }
    /// Memory for n bytes of pieces: some that an earlier picture has left, or new.
    private func ground(_ n: Int) -> MTLBuffer? {
        let k: Int = (n + 0xFFFF) >> 16; lock.lock(); for q in k...(k + 2) { if let b = grounds[q]?.popLast() { lock.unlock(); return b } }; loads.made += 1; lock.unlock()
        return device.makeBuffer(length: k << 16, options: .storageModeShared)
    }
    private func count(_ bytes: Int, _ t: (Double, Double, Double, Double)) {
        let sec = Int(CACurrentMediaTime()), quick: Bool = abs(speed) > 8; lock.lock(); defer { lock.unlock() }
        loads.n += 1; loads.bytes += bytes; loads.read += t.0; loads.laid += t.1; loads.sorted += t.2; loads.all += t.3; if quick { loads.moving += 1; loads.movingBytes += bytes }
        if sec != loads.second { loads.second = sec; loads.inSecond = 0; loads.bytesInSecond = 0 }; loads.inSecond += 1; loads.bytesInSecond += bytes; if quick { loads.most = max(loads.most, loads.inSecond); loads.mostBytes = max(loads.mostBytes, loads.bytesInSecond) }
    }
    private var loadSays: [String: Any] {
        lock.lock(); let l: Loads = loads, spare: Int = grounds.values.reduce(0) { $0 + $1.count }; lock.unlock(); let n: Double = Double(max(l.n, 1)), sec: Double = max(l.movingFor, 0.01)
        let each: [String: Double] = ["all": l.all / n, "read": l.read / n, "texture": l.laid / n, "sort": l.sorted / n]
        return ["old": oldLoad, "pictures": l.n, "MB": l.bytes / 1_000_000, "cpuMsEach": each, "made": l.made, "toldTheGPU": l.told, "buffersSpare": spare, "unlike": checkLoad ? l.unlike : -1, "mostInASecond": l.most, "mostMBInASecond": l.mostBytes / 1_000_000,
                "movingSeconds": l.movingFor, "movingPicturesASecond": Double(l.moving) / sec, "movingMBASecond": Double(l.movingBytes) / sec / 1e6, "litLive": litLive, "roomAtStart": roomFound, "warnings": warnings] as [String: Any]
    }
    /// The phone is short of memory: what lies ready to be written over goes.
    private func letGo() {
        lock.lock(); var all: [MTLAllocation] = []; for l in pool.values { for t in l { all.append(t) } }; for l in grounds.values { for b in l { all.append(b) } }; pool = [:]; grounds = [:]; lock.unlock()
        if let r = ready1, !all.isEmpty { readyLock.lock(); for a in all { r.removeAllocation(a); known.remove(ObjectIdentifier(a)) }; r.commit(); readyLock.unlock() }
    }
    /// One .astc file into a texture that an earlier picture has left, or a new one.
    private func picture(_ u: URL, _ d: Desk, _ t: inout (Double, Double)) -> (MTLTexture, Int)? {
        let t0: Double = Playback.spent(), n: Int = d.read(u), t1: Double = Playback.spent(); t.0 += t1 - t0; guard n > 16 else { return nil }; let a: UnsafeMutablePointer<UInt8> = d.file.assumingMemoryBound(to: UInt8.self)
        guard a[0] == 0x13, a[1] == 0xAB, a[2] == 0xA1, a[3] == 0x5C else { return nil }; let bw = Int(a[4]), bh = Int(a[5]); guard bw > 0, bh > 0 else { return nil }
        let w: Int = Int(a[7]) | Int(a[8]) << 8 | Int(a[9]) << 16, h: Int = Int(a[10]) | Int(a[11]) << 8 | Int(a[12]) << 16
        let formats: [Int: MTLPixelFormat] = [44: .astc_4x4_ldr, 55: .astc_5x5_ldr, 66: .astc_6x6_ldr, 88: .astc_8x8_ldr]; guard let format = formats[bw * 10 + bh] else { return nil }
        let across: Int = (w + bw - 1) / bw, down: Int = (h + bh - 1) / bh; guard n >= 16 + across * down * 16 else { return nil }
        let key = "\(format.rawValue)-\(w)-\(h)"; lock.lock(); var tex: MTLTexture? = pool[key]?.popLast(); if tex == nil { loads.made += 1 }; lock.unlock()
        if tex == nil { let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: w, height: h, mipmapped: false); td.usage = .shaderRead; td.storageMode = .shared; tex = device.makeTexture(descriptor: td) }
        guard let x = tex else { return nil }
        x.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0, slice: 0, withBytes: d.file + 16, bytesPerRow: across * 16, bytesPerImage: across * down * 16); t.1 += Playback.spent() - t1; return (x, n)
    }
    /// A picture with its pieces sorted (the road's own or one of those round the car).
    private func sortedPicture(_ f: URL, _ v: View, _ sz: (Int, Int), soft: Bool, nearFirst: Bool) -> Held? {
        let d: Desk = desk(); defer { away(d) }; let n: Int = v.front + v.back, t0: Double = Playback.spent(); var t: (Double, Double) = (0, 0)
        guard n > 0, n < 1 << 20, let p = picture(f.appendingPathComponent(v.name + ".astc"), d, &t), let b = picture(f.appendingPathComponent(v.name + "-b.astc"), d, &t) else { return nil }
        let t1: Double = Playback.spent(); guard d.read(f.appendingPathComponent(v.name + ".q")) == n * 20 else { return nil }; let t2: Double = Playback.spent(); t.0 += t2 - t1
        guard let out = ground(n * 20) else { return nil }; let a: ([Part], [Int]) = arrange(d, into: out.contents(), v, sz, soft: soft, nearFirst: nearFirst); let t3: Double = Playback.spent()
        if checkLoad, d.read(f.appendingPathComponent(v.name + ".q")) == n * 20, let raw = device.makeBuffer(bytes: d.file, length: n * 20, options: .storageModeShared), let was = arrange(raw, v, sz, soft: soft, nearFirst: nearFirst) {
            let shown: Int = was.1.reduce(0) { $0 + $1.count }; var same: Bool = was.2 == a.1 && was.1.count == a.0.count && memcmp(was.0.contents(), out.contents(), shown * 20) == 0
            if same { for k in was.1.indices { let x: Part = was.1[k], y: Part = a.0[k]; if x.group != y.group || x.first != y.first || x.count != y.count || x.x0 != y.x0 || x.x1 != y.x1 || x.y0 != y.y0 || x.y1 != y.y1 || x.h0 != y.h0 || x.h1 != y.h1 { same = false; break } } }
            if !same { lock.lock(); loads.unlike += 1; lock.unlock() }
        }
        count(p.1 + b.1 + n * 20, (t.0, t.1, t3 - t2, t3 - t0))
        var h = Held(picture: p.0, behind: b.0, pieces: out, file: nil, parts: a.0, starts: a.1, front: v.front, back: v.back, bytes: p.0.allocatedSize + b.0.allocatedSize + out.length)
        if !Playback.noFront, d.wood.count > 0 {          // (its trunks and poles once more by themselves: sn_*)
            let m: Int = d.wood.count; if let raw = device.makeBuffer(length: m * 20, options: .storageModeShared) {
                let to: UnsafeMutableRawPointer = raw.contents(); for (k, i) in d.wood.enumerated() { memcpy(to + k * 20, d.file + i * 20, 20) }
                let few = View(name: v.name + "-wood", s: v.s, pos: v.pos, right: v.right, up: v.up, forward: v.forward, front: m, edge: 0, back: 0); if let w = arrange(raw, few, sz, soft: soft) { h.wood = (pieces: w.0, parts: w.1, starts: w.2) } } }
        return h
    }
    /// As `arrange` above, the same result: the keys are sorted eleven bits at a time (four times over 44 of their bits; the last twenty are the piece's number and are in order from the start).
    private func arrange(_ d: Desk, into dst: UnsafeMutableRawPointer, _ v: View, _ size: (Int, Int), soft: Bool, nearFirst: Bool) -> ([Part], [Int]) {
        d.wood.removeAll(keepingCapacity: true)
        let n: Int = v.front + v.back, front: Int = v.front; let src: UnsafeMutableRawPointer = d.file; let W = Float(size.0), H = Float(size.1); let across: Int = (size.0 + 127) / 128; let rimX: Float = 0.09 * W + 2, rimY: Float = 0.09 * H + 2, farX: Float = W - rimX, farY: Float = H - rimY
        lock.lock(); let mine: [(set: Int, from: Int, count: Int)] = tagAt[v.name] ?? [], tag = mine.last { $0.count == n }, tags: Data = tag.map { tagSets[$0.set] } ?? Data(); if tag == nil && !tagAt.isEmpty { tagsMissing += 1 }; lock.unlock()
        if let from = tag?.from { tags.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
            guard let marks = raw.baseAddress?.advanced(by: from).assumingMemoryBound(to: UInt8.self) else { return }
            for i in 0..<n { let at: UnsafeMutableRawPointer = src + (i &* 20 &+ 6); let f: UInt16 = at.load(as: UInt16.self), mark: UInt16 = UInt16(marks[i]); if mark & 8 != 0, i < front { d.wood.append(i) }; at.storeBytes(of: (f & 7) | ((mark & 7) << 3), as: UInt16.self) }
        } }
        d.sort(n); var a: UnsafeMutablePointer<UInt64> = d.keys, b: UnsafeMutablePointer<UInt64> = d.keys + d.half; let tally: UnsafeMutablePointer<UInt32> = d.digits; tally.initialize(repeating: 0, count: 4 * 2048); var m = 0
        let turned: Int = nearFirst ? 6 : 5
        for i in 0..<n {
            let q: UnsafeMutableRawPointer = src + i &* 20; let flag = Int(q.load(fromByteOffset: 6, as: UInt16.self)); let kind: Int = flag & 7, made: Int = flag >> 3; if made == 3 || (made == 4 && Playback.noVeil) { continue }          // (gone: a bend sign)
            let xi = Int(q.load(as: UInt16.self)), yi = Int(q.load(fromByteOffset: 2, as: UInt16.self)); let x = Float(xi), y = Float(yi), s = Float(q.load(fromByteOffset: 4, as: UInt16.self)); var cls = 0
            if i >= front { cls = 5 } else if made == 4 { cls = 0 } else if kind == 1 && soft { cls = made == 1 ? 7 : 6 } else if kind == 1 || kind == 2 { cls = made == 1 ? 4 : 3 } else if made == 1 || made == 2 { cls = made }
            let inside: Bool = x > rimX && x + s < farX && y > rimY && y + s < farY; let block: Int = min(4095, (yi / 128) &* across &+ xi / 128), kindRim: Int = cls &* 2 &+ (inside ? 0 : 1)
            let h: Float = q.load(fromByteOffset: 8, as: Float.self); let near: UInt64 = UInt64((h > 0 ? h : 0).bitPattern >> 3); let far: UInt64 = soft && cls >= turned ? near : 0x0FFF_FFFF &- near
            let kindBits: UInt64 = UInt64(kindRim) << 60, blockBits: UInt64 = UInt64(block) << 48, farBits: UInt64 = far << 20; let key: UInt64 = kindBits | blockBits | farBits | UInt64(i); a[m] = key; m &+= 1
            tally[Int(key >> 20 & 2047)] &+= 1; tally[2048 &+ Int(key >> 31 & 2047)] &+= 1; tally[4096 &+ Int(key >> 42 & 2047)] &+= 1; tally[6144 &+ Int(key >> 53)] &+= 1
        }
        if m == 0 { return ([], [Int](repeating: 0, count: 17)) }
        for pass in 0..<4 {
            let t: UnsafeMutablePointer<UInt32> = tally + pass &* 2048; let shift = UInt64(20 &+ 11 &* pass); if Int(t[Int(a[0] >> shift & 2047)]) == m { continue }          // (all alike here)
            var sum: UInt32 = 0; for k in 0..<2048 { let c: UInt32 = t[k]; t[k] = sum; sum &+= c }
            for j in 0..<m { let key: UInt64 = a[j]; let k = Int(key >> shift & 2047); let to = Int(t[k]); t[k] = UInt32(to &+ 1); b[to] = key }
            swap(&a, &b)
        }
        var parts: [Part] = [], starts = [Int](repeating: 0, count: 17); parts.reserveCapacity(512); let midX: Float = W * 0.5, midY: Float = H * 0.5, wider: Float = grow; var j = 0
        while j < m {
            let place: UInt64 = a[j] >> 48; let first: Int = j; var x0 = Float.greatestFiniteMagnitude, x1 = -x0, y0 = x0, y1 = -x0, h0 = x0, h1 = -x0
            while j < m, a[j] >> 48 == place {
                let q: UnsafeMutableRawPointer = src + Int(a[j] & 0xF_FFFF) &* 20, to: UnsafeMutableRawPointer = dst + j &* 20
                let one: UInt64 = q.loadUnaligned(as: UInt64.self), two: UInt64 = q.loadUnaligned(fromByteOffset: 8, as: UInt64.self), wy: Float = q.load(fromByteOffset: 16, as: Float.self)
                to.storeBytes(of: one, as: UInt64.self); to.storeBytes(of: two, toByteOffset: 8, as: UInt64.self); to.storeBytes(of: wy, toByteOffset: 16, as: Float.self)
                let x: Float = Float(one & 0xFFFF) - midX, y: Float = Float(one >> 16 & 0xFFFF) - midY, s: Float = Float(one >> 32 & 0xFFFF), h = Float(bitPattern: UInt32(truncatingIfNeeded: two)), wx = Float(bitPattern: UInt32(truncatingIfNeeded: two >> 32))
                let tilt: Float = (abs(wx) + abs(wy)) * (s * 0.5 + wider); let l: Float = h - tilt, t: Float = h + tilt, lo: Float = l > 0 ? l : 0, hi: Float = t > 0 ? t : 0, xa: Float = x - wider, xb: Float = x + s + wider, ya: Float = y - wider, yb: Float = y + s + wider
                if xa < x0 { x0 = xa }; if xb > x1 { x1 = xb }; if ya < y0 { y0 = ya }; if yb > y1 { y1 = yb }; if lo < h0 { h0 = lo }; if hi > h1 { h1 = hi }; j &+= 1
            }
            parts.append(Part(group: Int(place >> 12), first: first, count: j - first, x0: x0, x1: x1, y0: y0, y1: y1, h0: h0, h1: h1))
        }
        var g = 0; for (k, p) in parts.enumerated() { while g <= p.group { starts[g] = k; g += 1 } }; while g < 17 { starts[g] = parts.count; g += 1 }
        return (parts, starts)
    }

    /// NAME.m: "CUT1", how many corners, how many numbers in the triangles, how many parts; the parts (16 bytes each: name, first, count); the corners (16 bytes each); the triangles (16 bits).
    private func surfaces(_ f: URL, _ name: String) -> CarMesh? {
        guard let d = try? Data(contentsOf: f.appendingPathComponent(name + ".m")), d.count > 32, let head = try? FileHandle(forReadingFrom: f.appendingPathComponent(name + "-c.astc")) else { return nil }
        defer { try? head.close() }
        guard let a = try? head.read(upToCount: 16), a.count == 16 else { return nil }
        let h: [UInt8] = [UInt8](a); let across: Int = Int(h[7]) | Int(h[8]) << 8 | Int(h[9]) << 16, down: Int = Int(h[10]) | Int(h[11]) << 8 | Int(h[12]) << 16
        return d.withUnsafeBytes { (raw: UnsafeRawBufferPointer) -> CarMesh? in
            guard let base = raw.baseAddress, raw[0] == 0x43, raw[1] == 0x55, raw[2] == 0x54, raw[3] == 0x31, across > 0, down > 0 else { return nil }
            let nv: Int = Int(raw.load(fromByteOffset: 4, as: UInt32.self)), ni: Int = Int(raw.load(fromByteOffset: 8, as: UInt32.self)), np: Int = Int(raw.load(fromByteOffset: 12, as: UInt32.self))
            let from: Int = 16 + np * 16, mid: Int = from + nv * 16; guard nv > 2, nv < 65536, ni > 2, np < 64, raw.count == mid + ni * 2 else { return nil }
            guard let v = device.makeBuffer(bytes: base + from, length: nv * 16, options: .storageModeShared), let t = device.makeBuffer(bytes: base + mid, length: ni * 2, options: .storageModeShared) else { return nil }
            var offs: [Int: SIMD2<Float>] = [:]; let which: [String: [Int]] = ["body": [0], "wing": [1], "far0": [2], "far1": [3], "left": [4, 10], "right": [5, 11]]
            for k in 0..<np {
                var name = ""; for i in 0..<8 { let ch: UInt8 = raw[16 + k * 16 + i]; if ch == 0 { break }; name.append(Character(UnicodeScalar(ch))) }
                guard let parts = which[name] else { continue }; let first: Int = Int(raw.load(fromByteOffset: 24 + k * 16, as: UInt32.self)); if first >= ni { continue }
                let c: Int = from + Int(raw.load(fromByteOffset: mid + first * 2, as: UInt16.self)) * 16; let off = SIMD2<Float>(Float(raw.load(fromByteOffset: c + 12, as: Int16.self)), Float(raw.load(fromByteOffset: c + 14, as: Int16.self)))
                for q in parts where offs[q] == nil { offs[q] = off }
            }
            return CarMesh(corners: v, triangles: t, count: ni, one: SIMD4<Float>(1 / Float(across), 1 / Float(down), 0, 0), offs: offs)
        }
    }
    /// One view, or one picture of the car, from storage onto the GPU: read, unpacked and sorted off the main thread, three at a time.
    private func load(_ v: View, behind: String, later: Bool = false) {
        guard let f = folder else { return }; let name = v.name, isView: Bool = behind == "-b"
        lock.lock(); if held[name] != nil || asked.contains(name) { lock.unlock(); return }; asked.insert(name); lock.unlock()
        (later ? quiet : queue).addOperation { [weak self] in
            guard let me = self else { return }
            me.lock.lock(); let late: Bool = !me.keep.isEmpty && !me.keep.contains(name); if late { me.asked.remove(name) }; me.lock.unlock()
            if late { return }                                                       // (the car has gone past it already)
            autoreleasepool {
                var got: Held?; let n: Int = v.front + v.back
                let cut: CarMesh? = !isView && me.carMesh ? me.surfaces(f, name) : nil; let t0: Double = Playback.spent()
                if isView, !me.oldLoad, !me.keepFile { got = me.sortedPicture(f, v, me.size, soft: me.softPack, nearFirst: false) }
                else if let p = me.picture(f.appendingPathComponent(name + (cut != nil ? "-c.astc" : ".astc"))), let b = me.picture(f.appendingPathComponent(name + behind + ".astc")), let q = try? Data(contentsOf: f.appendingPathComponent(name + ".q")), q.count == n * 20, n > 0,
                   let buf = q.withUnsafeBytes({ (raw: UnsafeRawBufferPointer) -> MTLBuffer? in raw.baseAddress.flatMap { me.device.makeBuffer(bytes: $0, length: q.count, options: .storageModeShared) } }) {
                    let pictures: Int = p.allocatedSize + b.allocatedSize; var meshBytes = 0; if let c = cut { meshBytes = c.corners.length + c.triangles.length }
                    if isView, let a = me.arrange(buf, v, me.size, soft: me.softPack) {
                        let both: Bool = me.keepFile
                        got = Held(picture: p, behind: b, pieces: a.0, file: both ? buf : nil, parts: a.1, starts: a.2, front: v.front, back: v.back, bytes: pictures + (both ? 2 : 1) * n * 20)
                    } else if !isView { got = Held(picture: p, behind: b, pieces: buf, file: buf, parts: [], starts: [], front: v.front, back: v.back, bytes: pictures + n * 20 + meshBytes, mesh: cut) }
                    me.count(pictures + n * 20, (0, 0, 0, Playback.spent() - t0))
                }
                if let g = got { me.announce(g) }
                me.lock.lock()
                if var g = got { g.born = CACurrentMediaTime(); me.held[name] = g; me.heldBytes += g.bytes; me.asked.remove(name) } else { me.loadErrors += 1 }       // (a file that cannot be read is not asked for again)
                me.lock.unlock()
            }
        }
    }

    /// The views the car will need soon are asked for, nearest first, and those it has left are let go. Ahead: as far as it comes in 1.1 s and
    /// 14 m more (90 m at 250 km/h: thirty views); past the stretch's end the first views again, for the car goes on from there. Looked at
    /// again when the camera has passed a view, and every tenth frame.
    private func keepRound(_ a: Int, whole: Bool) {
        let lit: Bool = litLive; if allHeld, roadAsked { if lit || !litAsked { return }; roadAsked = false; keptAt = -1 }; litAsked = lit                                              // (all of it is here or on its way)
        keptFor += 1; if a == keptAt && keptFor < 10 { return }
        keptAt = a; keptFor = 0
        let n: Int = views.count
        if whole { for v in views { load(v, behind: "-b") }; if !lit { for c in cars { load(c.view, behind: "-s") } }; return }
        let ahead: Float = min(110, 14 + speed * 1.1), round: Bool = ends != nil
        lock.lock(); let count: Int = held.count, each: Int = count > 4 ? heldBytes / count : 4_000_000; lock.unlock()
        let most: Int = max(8, mostBytes / max(each, 1) / (cars.isEmpty || lit ? 1 : 2))
        var soon: [Int] = [], names = Set<String>(), near = [Bool](repeating: false, count: n)
        var gone: Float = 0, k = a, before: Float = views[a].s
        for back in 1...3 where a - back >= 0 { names.insert(views[a - back].name); near[a - back] = true }
        while soon.count < most && soon.count < n && gone < ahead + 25 {
            if gone <= ahead { soon.append(k) }
            names.insert(views[k].name); near[k] = true
            k += 1; if k >= n { if !round { break }; k = 0; before = views[0].s - 3 }
            gone += max(0.1, views[k].s - before); before = views[k].s
        }
        if !allHeld, allWanted, !allAsked { allAsked = true; allHeld = room() }
        if allHeld { for v in views { names.insert(v.name) }; for i in 0..<n { near[i] = true } }
        var carNames: [Int] = []
        for c in 0..<cars.count where !lit && near[carHome[c]] { names.insert(cars[c].view.name); carNames.append(c) }
        lock.lock(); keep = names
        var dead: [Held] = []
        for name in Array(held.keys) where !names.contains(name) { if let h = held.removeValue(forKey: name) { heldBytes -= h.bytes; dead.append(h) } }
        lock.unlock()
        if !dead.isEmpty {                    // (half a second later, when no frame on its way shows them any more, their pictures are there to be written over)
            let gone2 = dead; dead = []
            DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + 0.5) { [weak self] in self?.reuse(gone2) }
        }
        if a > 0 { load(views[a - 1], behind: "-b") }
        for i in soon {
            load(views[i], behind: "-b")
            for c in carNames where carHome[c] == i { load(cars[c].view, behind: "-s") }
        }
        if allHeld, !roadAsked {                                                      // (the rest of the road behind them, in the order the car comes to it)
            roadAsked = true; let first: Int = a
            for d in 0..<n { let i: Int = (first + d) % n; load(views[i], behind: "-b", later: true); for c in 0..<cars.count where !lit && carHome[c] == i { load(cars[c].view, behind: "-s", later: true) } }
        }
    }

    private func reuse(_ old: [Held]) {
        var spare: [MTLAllocation] = []
        lock.lock()
        for h in old {
            for t in [h.picture, h.behind] {
                let key = "\(t.pixelFormat.rawValue)-\(t.width)-\(t.height)"
                if (pool[key]?.count ?? 0) < (oldLoad ? 12 : 14) { pool[key, default: []].append(t) } else { spare.append(t) }
            }
            let k: Int = h.pieces.length >> 16; if !oldLoad, h.file == nil, h.pieces.length == k << 16, (grounds[k]?.count ?? 0) < 8 { grounds[k, default: []].append(h.pieces) } else { spare.append(h.pieces) }
            if let f = h.file { spare.append(f) }; if let m = h.mesh { spare.append(m.corners); spare.append(m.triangles) }
        }
        lock.unlock()
        if let r = ready1, oldLoad || !spare.isEmpty { readyLock.lock(); for s in spare { r.removeAllocation(s); known.remove(ObjectIdentifier(s)) }; r.commit(); readyLock.unlock() }
    }
    /// The GPU is told of a view's memory before the frame that first shows it, and not by that frame (off the main thread).
    private func announce(_ h: Held) {
        guard let r = ready1 else { return }
        if !oldLoad {          // (what an earlier picture has left is in the list already)
            readyLock.lock(); defer { readyLock.unlock() }; var new = false; var all: [MTLAllocation] = [h.picture, h.behind, h.pieces]; if let m = h.mesh { all.append(m.corners); all.append(m.triangles) }
            for a in all where known.insert(ObjectIdentifier(a)).inserted { r.addAllocation(a); new = true }
            if new { r.commit(); r.requestResidency(); lock.lock(); loads.told += 1; lock.unlock() }; return
        }
        readyLock.lock(); r.addAllocation(h.picture); r.addAllocation(h.behind); r.addAllocation(h.pieces); if let m = h.mesh { r.addAllocation(m.corners); r.addAllocation(m.triangles) }; r.commit(); r.requestResidency(); readyLock.unlock()
    }

    /// Between which two of `list` does p stand (nil: not between any), and how far along.
    private func stand(_ p: SIMD3<Float>, _ list: [View], near: Int) -> (Int, Int, Float)? {
        guard list.count >= 2 else { return nil }
        var a = max(0, min(list.count - 1, near)); if simd_dot(p - list[a].pos, list[a].forward) < 0 { a -= 1 }
        while a >= 0, a + 1 < list.count, simd_dot(p - list[a + 1].pos, list[a + 1].forward) >= 0 { a += 1 }
        if a < 0 || a + 1 >= list.count { return nil }
        let seg = list[a + 1].pos - list[a].pos; return (a, a + 1, max(0, min(1, simd_dot(p - list[a].pos, seg) / max(simd_length_squared(seg), 1e-6))))
    }

    /// How far to the side (m), up or down (m), round and up (radians) the camera may be from the views' line before the frame is not drawn from them.
    private static let mostSide: Float = 3.6, mostUp: Float = 1.3
    private func turnRoom(_ fov: Float) -> (Float, Float) {
        let hv: Float = tan(fov * 0.5 * Float.pi / 180); let up: Float = max(0.03, atan(tanV) - atan(hv) + 0.02)
        let round: Float = max(0.05, atan(tanH) - atan(hv * 2868 / 1320) + 0.03)
        return (round, up)
    }
    /// The cloud's pictures are what the game looks like: nothing drawn from the level's own scenery is ever shown beside them.
    static var rules: Bool { return (shared?.views.count ?? 0) >= 2 && !LaunchArgs.all.contains("-playback-mixed") }
    /// How far a swipe may turn the camera round the car and up (radians) while there are only pictures looking down the road.
    static let swipe: (round: Float, up: Float) = (0.11, 0.05)
    /// Are the first pictures of the stretch in memory (the car goes round from its last to its first)?
    var firstReady: Bool { guard views.count > 1 else { return true }; lock.lock(); defer { lock.unlock() }; return held[views[0].name] != nil && held[views[1].name] != nil }
    /// x as it is while small, then ever less, never past `most`.
    static func lean(_ x: Float, _ free: Float, _ most: Float) -> Float {
        let a: Float = abs(x); if a <= free { return x }
        let rest: Float = most - free; let y: Float = free + rest * tanh((a - free) / rest)
        return x < 0 ? -y : y
    }
    private func nearest(_ p: SIMD3<Float>) -> (Int, Float) {
        var best = min(last, views.count - 1), bd = Float.greatestFiniteMagnitude
        let lo = max(0, best - 12), hi = min(views.count - 1, best + 12)
        for k in lo...hi { let d = simd_length_squared(views[k].pos - p); if d < bd { bd = d; best = k } }
        if bd > 60 * 60 { for k in 0..<views.count { let d = simd_length_squared(views[k].pos - p); if d < bd { bd = d; best = k } } }      // far off the line: look along all of it
        return (best, bd)
    }
    /// The chase camera's wish (metres, radians) brought softly within what the views can show: where it may stand, and what to add to its heading and pitch.
    /// How much the camera has to turn back (rad) so that its frame stays within the road's own two pictures at speed: they are twice as cheap and whole (ringWants: beyond that the all-round drawing takes over). Softly from half of the way on.
    func inside(eye: SIMD3<Float>, yaw: Float, fov: Float) -> Float {
        guard !Playback.rimWide, views.count >= 2 else { return 0 }; let (best, bd) = nearest(eye); guard bd < 30 * 30, let (a, b, t) = stand(eye, views, near: best) else { return 0 }
        let fw: SIMD3<Float> = views[a].forward + (views[b].forward - views[a].forward) * t; let off: Float = yaw - atan2(fw.y, fw.x); let dy: Float = atan2(sin(off), cos(off)), most: Float = max(0.012, turnRoom(fov).0 - 0.044)
        return Playback.lean(dy, most * 0.5, most) - dy
    }
    func hold(eye: SIMD3<Float>, yaw: Float, pitch: Float, fov: Float) -> (eye: SIMD3<Float>, yaw: Float, pitch: Float) {
        guard views.count >= 2 else { return (eye, 0, 0) }
        var eye = eye
        // (before the first picture or past the last the camera waits at that picture's place)
        let v0 = views[0], v9 = views[views.count - 1]; let before: Float = simd_dot(eye - v0.pos, v0.forward), past: Float = simd_dot(eye - v9.pos, v9.forward)
        if before < 0.05, simd_length(eye - v0.pos) < 60 { eye += v0.forward * (0.05 - before) } else if past > -0.05, simd_length(eye - v9.pos) < 60 { eye -= v9.forward * (past + 0.05) }
        let (best, bd) = nearest(eye); guard bd < 30 * 30, let (a, b, t) = stand(eye, views, near: best) else { return (eye, 0, 0) }
        let va = views[a], vb = views[b]; let on: SIMD3<Float> = va.pos + (vb.pos - va.pos) * t, off0: SIMD3<Float> = eye - on
        // (across the road as it lies between the two views, not as the one behind lies: that stepped by up to 9 cm from picture to picture, thirty times a second at speed)
        let along: SIMD3<Float> = simd_normalize(vb.pos - va.pos), off: SIMD3<Float> = off0 - along * simd_dot(off0, along); let across: SIMD3<Float> = simd_normalize(va.right + (vb.right - va.right) * t)
        let side: Float = simd_dot(off, across); let sideNow: Float = noFill ? Playback.lean(side, 2.6, Playback.mostSide - 0.1) : (side > 0 ? Playback.lean(side, 1.1, 1.8) : Playback.lean(side, 2.2, 3.2))          // (to the right the plants stand close behind the rail: nearer than this the pictures have never seen what is there)
        let upNow: Float = Playback.lean(off.z, 0.7, Playback.mostUp - 0.1)
        // (where there are pictures that look every way the camera follows the car itself, wherever it heads and in the far lane too, not the road: they show what the views down the road do not)
        let x: Float = byRoad ? 0 : ringOpen, free: Float = x * x * (3 - 2 * x); let sideFree: Float = side < 0 ? Playback.lean(side, 3.4, 5.5) : sideNow, sideHeld: Float = sideNow + (sideFree - sideNow) * free
        var e: SIMD3<Float> = eye + across * (sideHeld - side); e.z += upNow - off.z
        let fw: SIMD3<Float> = va.forward + (vb.forward - va.forward) * t; let room = turnRoom(fov)
        var dy: Float = yaw - atan2(fw.y, fw.x); dy = atan2(sin(dy), cos(dy))
        let dp: Float = pitch - asin(max(-1, min(1, fw.z)))
        let most: Float = room.0 - 0.012, mostP: Float = max(0.02, room.1 - (!Playback.rimWide && abs(speed) > 15 ? 0.024 : 0.006))
        let turned: Float = Playback.lean(dy, most * 0.5, most) - dy
        return (e, turned * (1 - free), Playback.lean(dp, mostP * 0.5, mostP) - dp)
    }

    /// The camera's axes out of its matrix: ahead, right and up (as long as half the frame is wide and high, a metre before it); the frame's size in the first two's last numbers.
    private static func axes(_ vp: simd_float4x4, _ wide: Float, _ high: Float) -> [SIMD4<Float>] {
        func row(_ k: Int) -> SIMD3<Float> { return SIMD3<Float>(vp.columns.0[k], vp.columns.1[k], vp.columns.2[k]) }
        let w: SIMD3<Float> = row(3), x: SIMD3<Float> = row(0), y: SIMD3<Float> = row(1); let long: Float = max(simd_length(w), 1e-9)
        let f: SIMD3<Float> = w / long
        if abs(simd_dot(x, f)) + abs(simd_dot(y, f)) > 1e-5 {          // (a frame drawn further on one side than on the other: leading)
            let m: simd_float3x3 = simd_float3x3(rows: [x, y, f]).inverse; return [SIMD4<Float>(m.columns.2, wide), SIMD4<Float>(m.columns.0 * long, high), SIMD4<Float>(m.columns.1 * long, 0)]
        }
        let r: SIMD3<Float> = x * (long / max(simd_length_squared(x), 1e-9)), u: SIMD3<Float> = y * (long / max(simd_length_squared(y), 1e-9))
        return [SIMD4<Float>(f, wide), SIMD4<Float>(r, high), SIMD4<Float>(u, 0)]
    }
    /// How far (radians) the camera must look lower so that the frame's upper edge does not pass the upper edge of the pictures round it: all but nought where there is room. -ring-tip: not done.
    func overTop(car: SIMD3<Float>, yaw: Float, pitch: Float, fov: Float) -> Float {
        guard ringOpen > 0, !ring.isEmpty, views.count >= 2, !freeTip else { return 0 }
        let k: Int = ringPlace(car).0;
        var seen: [(SIMD3<Float>, SIMD3<Float>, SIMD3<Float>, Float, Float)] = []          // ahead, right, up, half across, half up
        for line in ring where k < line.count && line[k].v.forward.z > -0.6 { let q: RingView = line[k]; seen.append((q.v.forward, q.v.right, q.v.up, q.tan.0, q.tan.1)) }
        let v: View = views[nearest(car - SIMD3<Float>(cos(yaw), sin(yaw), 0) * 5).0]; seen.append((v.forward, v.right, v.up, tanH, tanV))
        var off: Float = yaw - atan2(v.forward.y, v.forward.x); off = abs(atan2(sin(off), cos(off))); let share: Float = max(0, min(1, (off - 0.06) / 0.16)) * ringOpen; if share <= 0 { return 0 }          // (looking down the road: hold does it)
        let high: Float = tan(fov * 0.5 * Float.pi / 180), wide: Float = high * 2868 / 1320; var lower: Float = 0
        for _ in 0..<2 {
            let p: Float = pitch - lower, cp: Float = cos(p), sp: Float = sin(p), cy: Float = cos(yaw), sy: Float = sin(yaw)
            let f = SIMD3<Float>(cy * cp, sy * cp, sp), r = SIMD3<Float>(sy, -cy, 0), u = SIMD3<Float>(-cy * sp, -sy * sp, cp); var least: Float = 1
            for i in 0...12 {
                let x: Float = Float(i) / 6 - 1; let d: SIMD3<Float> = f + r * (x * wide) + u * high; var room: Float = -0.3
                for q in seen {
                    let z: Float = simd_dot(d, q.0); if z < 0.05 { continue }
                    let a: Float = abs(simd_dot(d, q.1)) / z, b: Float = simd_dot(d, q.2) / z; if a < q.3 { room = max(room, q.4 - b) }
                }
                least = min(least, room)
            }
            let need: Float = 0.028 - least; lower += 0.5 * (need + (need * need + 0.00006).squareRoot()) * 0.85          // (softly: nothing sets in at once)
        }
        return min(lower, 0.3) * share
    }

    /// Once a frame, before anything is encoded: is the camera (inches, the engine's own) on the views' line and looking along it,
    /// and are the two views it stands between on the GPU? Sets `Playback.drawing`. The views round the camera are asked for.
    func choose(eye e: SIMD3<Float>, forward f: SIMD3<Float>, fov: Float, driving: Bool) {
        Playback.drawing = false; pair = nil; carPair = nil; lone = 0; ringNow = nil; shotsNow = []; turnNow = nil; eyeNow = SIMD4<Float>(e / inchesPerMetre, noSheen ? 0 : 1)
        chooseTurn(eye: e / inchesPerMetre)
        guard driving, views.count >= 2, indices != nil else { why = views.isEmpty ? "no views (\(fetchState))" : "not driving"; return }
        camAhead = f; let p = e / inchesPerMetre; let now: Double = CACurrentMediaTime(); let dt: Double = max(0.001, min(0.1, now - lastTime))
        let wasAt: SIMD3<Float> = lastPlace; let went: Float = simd_length(p - lastPlace); lastTime = now; lastPlace = p
        func flat(_ a: SIMD2<Float>) -> SIMD2<Float> { let q: SIMD3<Float> = hop(SIMD3<Float>(a.x, a.y, wasAt.z - 1.9), -1); return SIMD2<Float>(q.x, q.y) }
        let jumped: Bool = went >= 8
        if went < 8 { speed += (went / Float(dt) - speed) * 0.15 }                 // (a jump, back to the start, is no speed)
        else if lineNear(p) < 0, lineNear(wasAt) > 0 { if let o = onePlace { onePlace = (at: flat(o.at), left: o.left) }; if oneAt.x < 9e5 { oneAt = flat(oneAt) } }          // (over the line: the place that leads goes on leading: hop)
        // (the wind: all of it when he stands, less at speed; before every way out of this function: until 24 December, 20:40 a camera swung round the car left it as it was, often at nought)
        let blows: Float = speed < 0.4 ? 1 : max(0.35, 0.8 - abs(speed) * 0.02); air += max(-Float(dt) * 0.8, min(Float(dt) * 0.8, blows - air))
        let (best, bd) = nearest(p); last = best
        let small: Bool = views.count <= 60                                       // a short stretch: all of it at once, so no picture is late
        if small, !allAsked, bd < 80 * 80 { allAsked = true; keepRound(best, whole: true) }
        /// The frame put together from pictures that look every way (the camera is swung round the car; or the views down the road alone would not do).
        func round() -> Bool {
            guard !ring.isEmpty, ringReady, !way.depth16, bd < 60 * 60 else { return false }
            // (the views down the road are kept where the camera will be when it is back behind the car)
            if !small { keepRound(max(0, nearest(Playback.around.car).0 - 2), whole: false) }
            if gpuCost { turnWays(dt) }
            shotsNow = []; if !(shotsReady && !ringOld && chooseShots(eye: p, forward: f, fov: fov, near: best, dt: dt)) { if !chooseRing(eye: p, forward: f, fov: fov) { return false } }
            let n: Int = min(best, views.count - 2); pair = (n, n + 1, 0); Playback.drawing = true; framesFromViews += 1; framesFromRing += 1; why = ""
            if !liveCar, let c = stand(p, carViews, near: best) {
                lock.lock(); let both = held[carViews[c.0].name] != nil && held[carViews[c.1].name] != nil; lock.unlock(); if both || litLive { carPair = steadyCar(c, dt, jumped: jumped); framesCar += 1 }
            }
            return true
        }
        // (slow or standing the frame is always put together from single pictures, for there the live sea can be laid in: Sea.swift; -shots-always: at every speed, -no-sea-sheet: the pictures' own sea)
        // (25 December: the live sea is laid into the frames of the road's own two views too, at every speed: SeaSheet.lay. -sea-slow-only: only into the others, as before; then it fades out before they give way, and does not stop in one frame)
        // (26 December, 10:45, Andrew's picture of palms in rags, standing: slow or standing, looking down the road, he was shown the pictures taken round the car, 1434 points wide, drawn twice as large, though the road's own, 3264 wide, were there.
        // The live sea lies in those too since yesterday, so they are shown at every speed; the others only when the camera is turned. -slow-ring: as before.
        // But only where they were taken from where the camera is: those of 24 December were taken 0.72 m beside it, and slowly past them everything had scraps of the wrong picture round it: 11:32, Andrew: "messed up images around it")
        let besideThem: Float = abs(simd_dot(p - views[best].pos, views[best].right)); apartNow = besideThem > (apartNow ? 0.75 : 1.0) * Playback.apartMost
        if seaSheet != nil { seaFirst = Playback.shotsAlways || ((!seaFast || Playback.slowRing || apartNow) && speed < (seaFirst ? 11 : 8)) } else { seaFirst = false }
        let others: Bool = seaFirst || ringWanted(eye: p, forward: f, fov: fov, near: best), leaving: Bool = !others && !seaFast && seaIn > 0
        if others || leaving, round() { seaIn = max(0, min(1, seaIn + Float(dt) * (leaving ? -2.5 : 2))); return }; seaIn = seaFast && seaSheet != nil ? min(1, seaIn + Float(dt) * 2) : 0
        guard let (a, b, t) = stand(p, views, near: best) else {              // just before the first view or just past the last: nothing to stand between
            if round() { return }                                               // (never a frame without the cloud's pictures while there are any)
            framesFromLevel += 1; why = best == 0 ? "before the first view" : "past the last view"
            if !small, bd < 60 * 60 { keepRound(best, whole: false) }
            return
        }
        if !small { keepRound(a, whole: false) }
        let va = views[a], vb = views[b], on = va.pos + (vb.pos - va.pos) * t, off = p - on; let sideways = abs(simd_dot(off, va.right)), height = abs(off.z)
        let yawOff = abs(atan2(simd_dot(f, va.right), simd_dot(f, va.forward))), pitchOff = abs(asin(max(-1, min(1, simd_dot(f, va.up)))))
        yawOffNow = yawOff
        lock.lock(); let hasA: Bool = held[va.name] != nil, hasB: Bool = held[vb.name] != nil; lock.unlock()
        if sideways > Playback.mostSide || height > Playback.mostUp { if round() { return }; framesFromLevel += 1; why = "camera off the line"; return }
        // the frame must lie inside the stored picture (a little may be missing at its rim: the pieces there are drawn on)
        let room = turnRoom(fov)
        if yawOff > room.0 || pitchOff > room.1 { if round() { return }; framesFromLevel += 1; why = "camera turned away"; return }
        if !hasA && !hasB { if round() { return }; framesWaiting += 1; why = "views still loading"; return }
        if !hasA || !hasB { lone = hasA ? -1 : 1; framesLone += 1 }                // (one late picture: the other alone for as long, not the level's own scenery)
        pair = (a, b, t); Playback.drawing = true; framesFromViews += 1; why = ""
        turnWays(dt); setMix(a, b, t, dt)
        if !liveCar, let c = stand(p, carViews, near: a) {
            lock.lock(); let both = held[carViews[c.0].name] != nil && held[carViews[c.1].name] != nil; lock.unlock(); if both || litLive { carPair = steadyCar(c, dt, jumped: jumped); framesCar += 1 }
        }
    }
    /// How far the mix is from the view behind (0) to the view ahead (1). With settle, a car that stands is not left between two: the mix goes on
    /// to the nearer one, and comes back into step as the car moves.
    private func setMix(_ a: Int, _ b: Int, _ t: Float, _ dt: Double) {
        wayAhead = simd_normalize(views[b].pos - views[a].pos); let long: Float = shortMix ? 0 : haste          // (at speed the whole way from one to the next, evenly: nothing steps)
        var w: Float = max(0, min(1, (t - way.from) / max(way.to - way.from, 0.05))); w = w * w * (3 - 2 * w); w += (t - w) * long
        if !way.settle { mixNow = w; mixPair = (a, b); return }
        if mixPair.0 != a || mixPair.1 != b {
            if a == mixPair.1 { mixNow = 0 } else if b == mixPair.0 { mixNow = 1 } else { mixNow = w }
            mixPair = (a, b)
        }
        stoodFor = speed < 0.3 ? stoodFor + dt : 0
        let parked: Bool = stoodFor > 0.5; let goal: Float = parked ? (w >= 0.5 ? 1 : 0) : w
        let quick: Float = costRun ? 4 : 0.83; let rate: Float = parked ? quick : max(1.5, speed * 1.2); let most: Float = rate * Float(dt)
        mixNow += max(-most, min(most, goal - mixNow))
    }

    private func pipe(_ vert: String, _ frag: String, _ format: MTLPixelFormat, blend: Int = 0) -> MTLRenderPipelineState? {
        let deep: MTLPixelFormat = way.depth16 ? .depth16Unorm : .depth32Float; let own: String = vert == "ws_next" ? "next-" : ""; let key = "\(own)\(frag)-\(format.rawValue)-\(deep.rawValue)"; lock.lock(); let have = pipes[key]; lock.unlock(); if let p = have { return p }
        guard let lib = library else { return nil }; SLHitch.note("shader \(key)")
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: vert); d.fragmentFunction = lib.makeFunction(name: frag)
        d.colorAttachments[0].pixelFormat = format; d.colorAttachments[1].pixelFormat = format; d.depthAttachmentPixelFormat = deep
        let other: Bool = frag == "ws_other" || frag.hasPrefix("pbb") || frag == "pm_b" || frag == "rk_b" || frag == "pm_copy"
        if other { d.colorAttachments[0].writeMask = [] } else if frag != "ws_guess" { d.colorAttachments[1].writeMask = [] }          // (ws_guess: into both)
        if blend > 0, let a = d.colorAttachments[other ? 1 : 0] {
            a.isBlendingEnabled = true; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
            if blend == 1 { a.sourceRGBBlendFactor = .sourceAlpha; a.destinationRGBBlendFactor = .oneMinusSourceAlpha } else { a.sourceRGBBlendFactor = .zero; a.destinationRGBBlendFactor = .sourceColor }
        }
        do { let p = try device.makeRenderPipelineState(descriptor: d); lock.lock(); pipes[key] = p; lock.unlock(); return p } catch { why = "pipeline \(frag): \(error)"; return nil }
    }
    /// The rest of them ahead of time, off the drawing thread: the car's surfaces, the car while the camera goes round it, the old mixes (each held the picture
    /// for a moment the first time it was needed).
    private func warmRest(_ format: MTLPixelFormat) {
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            self?.smearWarm(format)
            let plain: [(String, String)] = [("pb_vert", "pba_frag"), ("pb_vert", "pbb_frag"), ("pb_full", "pb_mix"), ("pb_vert", "pba_cut"), ("pb_vert", "pbb_cut"), ("pb_full", "pb_blur"), ("pb_full", "pb_lay"), ("pb_full", "rg_mix"), ("pb_full", "pm_copy"), ("pb_full", "pm_mix"), ("py_vert", "py_frag"), ("as_vert", "as_frag"), ("ws_vert", "ws_frag"), ("ws_vert", "ws_other"), ("ws_vert", "ws_guess"), ("ws_vert", "ws_over"), ("ws_next", "ws_frag"), ("ws_next", "ws_other"), ("ws_next", "ws_over"), ("ws_next", "ws_guess"), ("pb_full", "lk_frag")]
            let laid: [(String, String)] = [("pm_vert", "pm_a"), ("pm_vert", "pm_b"), ("pk_vert", "rk_a"), ("pk_vert", "rk_b"), ("pk_vert", "pk_frag"), ("pu_vert", "pu_frag")]
            for n in plain { _ = self?.pipe(n.0, n.1, format) }
            for n in laid { _ = self?.pipe(n.0, n.1, format, blend: 1) }
            _ = self?.pipe("pb_vert", "pbs_frag", format, blend: 2); _ = self?.farthest(format)
        }
    }

    // The new shaders' pipelines. Kinds: 0 still, 1 in the wind, 2 water, 3 cut out, 4 cut out in the wind, 5 behind; `to`: 0 the view behind's colour
    // (and the other's cleared: such a piece hides everything under it), 1 the view ahead's colour alone, 2 the view behind's alone.
    private static let kinds: [(String, String)] = [("pf_still", "pf_plain_f"), ("pf_wind", "pf_plain_f"), ("pf_sea", "pf_sea_f"), ("pf_cut", "pf_cut_f"), ("pf_cutwind", "pf_cut_f"), ("pf_back", "pf_back_f"), ("", ""), ("", ""), ("pf_cut", "pf_edge_f"), ("pf_cutwind", "pf_edge_f")]
    // (soft packs, index.json "soft": 1, layers.py PB_SOFT=1: alpha is how much of a pixel the nearer thing covers, its colour is that thing's alone, and the
    // nearer halves are laid over what lies behind them, last and far to near, instead of being cut out: kinds 6 and 7, in the table 8 and 9)
    private static func fastKey(_ kind: Int, _ rim: Bool, _ to: Int, _ deep16: Bool) -> Int { return kind * 16 + (rim ? 8 : 0) + to * 2 + (deep16 ? 1 : 0) }
    /// The live sea goes into every picture by itself, not over their mix. -sea-over-mix: as before
    private static let seaApart: Bool = !LaunchArgs.all.contains("-sea-over-mix") && !LaunchArgs.all.contains("-sea-old")
    private static let nearOld: Bool = LaunchArgs.all.contains("-near-old")
    /// ... and once more over the mix, where both views show the sea (ws_over). -sea-apart-only: not
    private static let seaTwice: Bool = !LaunchArgs.all.contains("-sea-apart-only")
    private static let handOver: Bool = !LaunchArgs.all.contains("-hand-hard")
    /// Where both of the road's two views only guess, the one before and the one after them are asked. -no-third: not
    private static let thirds: Bool = !LaunchArgs.all.contains("-no-third")
    private static let thirdAll: Bool = LaunchArgs.all.contains("-third-all")
    /// Where one of the two views sees a thing and the other what lies behind it, the thing counts. -no-nearer: the mean of both
    private static let nearer1: Bool = !LaunchArgs.all.contains("-no-nearer")
    private static let thirdKey = 32768, nearKey = 32800
    /// Of a third picture (askThirds) only the pieces that something hides in both of the two on the screen: whatever either of them sees it shows for certain, and there the third was thrown away in every pixel. The world stands still, so this is found out once for each three pictures,
    /// beside the drawing. 29 December, the box: a third of all pieces sent, 0.2 ms of 1.9, for a few leaves' tips. Until it is ready, and with -third-all: all of them, as before.
    struct ThirdLean { let pieces: MTLBuffer; let runs: [(Int, Int)]; let kept: Int; let of: Int
        static let bands: [(Float, Float)] = [(0.012, 0.045), (0.003, 0.012), (-1, 0.003)]          // (1/depth, the nearer things first)
        static let groups: [Int] = [0, 1, 2, 3, 6, 7, 8, 9] }          // (kinds 0, 1, 3, 4, without and with the picture's rim)
    private var thirdLeans: [String: ThirdLean] = [:], thirdWork: Set<String> = [], thirdSays: (Int, Int, Double) = (0, 0, 0); private let thirdQueue = DispatchQueue(label: "saltline.thirds", qos: .userInitiated)
    private func leanThird(_ j: Int, _ a: Int, _ b: Int) -> ThirdLean? {
        if Playback.thirdAll || min(j, a, b) < 0 || max(j, a, b) >= views.count || a == b { return nil }
        let key: String = views[j].name + "|" + views[a].name + "|" + views[b].name
        lock.lock(); if let t = thirdLeans[key] { lock.unlock(); return t }
        guard !thirdWork.contains(key), thirdWork.count < 6, let h = held[views[j].name], let ha = held[views[a].name], let hb = held[views[b].name], h.starts.count == 17, ha.starts.count == 17, hb.starts.count == 17 else { lock.unlock(); return nil }
        thirdWork.insert(key); if thirdLeans.count > 24 { thirdLeans.removeAll(keepingCapacity: true) }; lock.unlock()
        let v: View = views[j], va: View = views[a], vb: View = views[b]
        thirdQueue.async { [weak self] in
            guard let me = self else { return }; let t: Double = CACurrentMediaTime(); let made: ThirdLean? = me.thinOut(h, v, (ha, va), (hb, vb)); me.lock.lock(); me.thirdWork.remove(key)
            // (the store of a picture that has gone is filled with the next one: had that begun meanwhile, what was read is worth nothing)
            let still: Bool = me.held[v.name]?.pieces === h.pieces && me.held[va.name]?.pieces === ha.pieces && me.held[vb.name]?.pieces === hb.pieces
            if still, let m = made { me.thirdLeans[key] = m; me.thirdSays = (m.kept, m.of, (CACurrentMediaTime() - t) * 1000) }; me.lock.unlock()
        }
        return nil
    }
    /// ... for the pair after this one and the one before it too, so that they are there when the car is.
    private func leanThird(ahead a: Int, _ b: Int) { let d: Int = b - a; if d == 0 { return }; for k in [d, 2 * d, -d] { _ = leanThird(a + k - 1, a + k, b + k); _ = leanThird(b + k + 1, a + k, b + k) } }
    private func thinOut(_ h: Held, _ v: View, _ one: (Held, View), _ two: (Held, View)) -> ThirdLean? {
        let W = Float(size.0), H = Float(size.1), cell: Float = 8, nx: Int = size.0 / 8 + 1, ny: Int = size.1 / 8 + 1, kx: Float = 2 * tanH / W, ky: Float = 2 * tanV / H, wide: Float = grow
        // how near the nearest thing is in each cell of 8 x 8 points of a picture
        func nearest(_ q: Held) -> [Float] {
            var out = [Float](repeating: 0, count: nx * ny); let src = UnsafeRawPointer(q.pieces.contents())
            out.withUnsafeMutableBufferPointer { o in
                for g in 0..<16 where g != 10 && g != 11 { for p in q.starts[g]..<q.starts[g + 1] { let part: Part = q.parts[p]; for i in part.first..<(part.first + part.count) {
                    let at: Int = i &* 20; let x = Float(src.load(fromByteOffset: at, as: UInt16.self)), y = Float(src.load(fromByteOffset: at &+ 2, as: UInt16.self)), s = Float(src.load(fromByteOffset: at &+ 4, as: UInt16.self))
                    let n: Float = src.load(fromByteOffset: at &+ 8, as: Float.self), a: Float = src.load(fromByteOffset: at &+ 12, as: Float.self), b: Float = src.load(fromByteOffset: at &+ 16, as: Float.self), most: Float = n + (abs(a) + abs(b)) * s * 0.5
                    let x0: Int = max(0, Int((x - wide) / cell)), x1: Int = min(nx - 1, Int((x + s + wide) / cell)), y0: Int = max(0, Int((y - wide) / cell)), y1: Int = min(ny - 1, Int((y + s + wide) / cell)); if x0 > x1 || y0 > y1 { continue }
                    for cy in y0...y1 { for cx in x0...x1 { let k: Int = cy &* nx &+ cx; if o[k] < most { o[k] = most } } }
                } } }
            }
            return out
        }
        let grids: [([Float], View)] = [(nearest(one.0), one.1), (nearest(two.0), two.1)]; let src = UnsafeRawPointer(h.pieces.contents())
        var lists = [[Int32]](repeating: [], count: 24), of = 0; let z0: Float = v.forward.z, zx: Float = v.right.z * kx, zy: Float = v.up.z * ky, spare: Float = 24
        // the third picture's rays in the axes of each of the two: (x, y, how far) = off * h + base + right * x + up * y
        let turns: [(SIMD3<Float>, SIMD3<Float>, SIMD3<Float>, SIMD3<Float>)] = grids.map { (g: ([Float], View)) -> (SIMD3<Float>, SIMD3<Float>, SIMD3<Float>, SIMD3<Float>) in
            let o: View = g.1; func into(_ d: SIMD3<Float>) -> SIMD3<Float> { return SIMD3<Float>(simd_dot(d, o.right) / kx, -simd_dot(d, o.up) / ky, simd_dot(d, o.forward)) }
            return (into(v.pos - o.pos), into(v.forward), into(v.right * kx), into(v.up * -ky)) }
        func seen(_ n: Int, _ x: Float, _ y: Float, _ s: Float, _ mid: Float, _ a: Float, _ b: Float, _ grid: UnsafeBufferPointer<Float>) -> Bool {
            let t = turns[n]; var lo = SIMD2<Float>(repeating: 1e9), hi = SIMD2<Float>(repeating: -1e9), far: Float = 1e9; let r: Float = s * 0.5 + wide
            for c in 0..<4 {
                let cx: Float = c & 1 == 0 ? -r : r, cy: Float = c & 2 == 0 ? -r : r; let d: Float = max(0, mid + a * cx + b * cy), p: SIMD3<Float> = t.0 * d + t.1 + t.2 * (x + cx) + t.3 * (y + cy); if p.z < 0.05 { return false }
                let e = SIMD2<Float>(p.x / p.z, p.y / p.z); lo = simd_min(lo, e); hi = simd_max(hi, e); far = min(far, d / p.z)
            }
            if lo.x < -0.46 * W || lo.y < -0.46 * H || hi.x > 0.46 * W || hi.y > 0.46 * H || hi.x - lo.x > 400 || hi.y - lo.y > 400 { return false }          // (at that picture's rim it is not sure of itself)
            let x0 = Int((lo.x + W * 0.5) / cell), x1 = Int((hi.x + W * 0.5) / cell), y0 = Int((lo.y + H * 0.5) / cell), y1 = Int((hi.y + H * 0.5) / cell), most: Float = far * 1.12 + 0.0008
            for cy in max(0, y0)...min(ny - 1, y1) { for cx in max(0, x0)...min(nx - 1, x1) { if grid[cy &* nx &+ cx] > most { return false } } }
            return true
        }
        grids[0].0.withUnsafeBufferPointer { ga in grids[1].0.withUnsafeBufferPointer { gb in
            for (n, g) in ThirdLean.groups.enumerated() { for p in h.starts[g]..<h.starts[g + 1] {
                let q: Part = h.parts[p]; guard let band = ThirdLean.bands.firstIndex(where: { (r: (Float, Float)) -> Bool in return q.h1 > r.0 && q.h1 <= r.1 }) else { continue }
                if z0 + max(zx * q.x0, zx * q.x1) + abs(zx) * spare - min(zy * (q.y0 - spare), zy * (q.y1 + spare)) < -0.0012 { continue }          // (under the horizon: aboveSea)
                of += q.count
                for i in q.first..<(q.first + q.count) {
                    let at: Int = i &* 20, s = Float(src.load(fromByteOffset: at &+ 4, as: UInt16.self)); let x: Float = Float(src.load(fromByteOffset: at, as: UInt16.self)) + s * 0.5 - W * 0.5, y: Float = Float(src.load(fromByteOffset: at &+ 2, as: UInt16.self)) + s * 0.5 - H * 0.5
                    let mid: Float = src.load(fromByteOffset: at &+ 8, as: Float.self), a: Float = src.load(fromByteOffset: at &+ 12, as: Float.self), b: Float = src.load(fromByteOffset: at &+ 16, as: Float.self)
                    if seen(0, x, y, s, mid, a, b, ga) || seen(1, x, y, s, mid, a, b, gb) { continue }
                    lists[band * 8 + n].append(Int32(i))
                }
            } }
        } }
        let kept: Int = lists.reduce(0) { (n: Int, l: [Int32]) -> Int in return n + l.count }
        guard let out = device.makeBuffer(length: max(1, kept) * 20, options: .storageModeShared) else { return nil }; let dst: UnsafeMutableRawPointer = out.contents(); var runs: [(Int, Int)] = [], k = 0
        for l in lists { runs.append((k, l.count)); for i in l { dst.advanced(by: k &* 20).copyMemory(from: src.advanced(by: Int(i) &* 20), byteCount: 20); k &+= 1 } }
        return ThirdLean(pieces: out, runs: runs, kept: kept, of: of)
    }
    /// The poles and the palms' trunks beside this kilometre (where they stand, metres; half as thick as they are and 12 cm more), found in the 334 driving pictures: whatever stands alone from 0.9 to 4.5 m over the road
    private static let columns: [Float] = [99.66, 3534.27, 0.28, 93.5, 3545.65, 0.36, 103.92, 3553.75, 0.27, 106.22, 3585.55, 0.35, 106.61, 3589.21, 0.33, 112.21, 3592.72, 0.28, 119.67, 3631.87, 0.27, 125.85, 3671.15, 0.28, 120.62, 3678.78, 0.33, 122.45, 3688.34, 0.36, 130.63, 3710.6, 0.28, 125.36, 3720.17, 0.33, 133.29, 3750.1, 0.27, 127, 3752.11, 0.34, 133.42, 3789.63, 0.27, 127.81, 3797.3, 0.37, 131.19, 3829.16, 0.28, 129.24, 3848.97, 0.28, 124.2, 3888.32, 0.29, 110.71, 3911.27, 0.36, 110.94, 3914.51, 0.37, 117.85, 3927.64, 0.28, 106.72, 3944.89, 0.38, 106.47, 3946.64, 0.33, 110.71, 3966.85, 0.28, 103.15, 4006.23, 0.28, 95.88, 4045.57, 0.28, 89.33, 4085.25, 0.29, 84.06, 4125.14, 0.28, 82.13, 4145.19, 0.29, 71.02, 4162.42, 0.34, 80.04, 4185.58, 0.28, 81.02, 4226.21, 0.28, 77.41, 4255.24, 0.39, 82.32, 4266.09, 0.27, 85.45, 4266.43, 0.28, 82.2, 4287.09, 0.38, 92.24, 4306.17, 0.28, 100.75, 4345.54, 0.29, 104.66, 4371.2, 0.32, 110.78, 4384.54, 0.27, 106.25, 4409.04, 0.36, 122.29, 4423.09, 0.28, 128.54, 4442.2, 0.27, 134.72, 4478, 0.4, 141.91, 4480.11, 0.3]
    /// The four of them nearest to a place, within 40 m; before them how many they are.
    private static func columnsNear(_ x: Float, _ y: Float) -> [SIMD4<Float>] {
        var out: [SIMD4<Float>] = [SIMD4<Float>(0, 0, 0, 0)]; if noColumns { return out }
        var near: [(d: Float, k: Int)] = []; var k = 0
        while k + 2 < columns.count { let dx: Float = columns[k] - x, dy: Float = columns[k + 1] - y; let d: Float = dx * dx + dy * dy; if d < 1600 { near.append((d: d, k: k)) }; k += 3 }
        near.sort { (a: (d: Float, k: Int), b: (d: Float, k: Int)) -> Bool in return a.d < b.d }
        for c in near.prefix(4) { out.append(SIMD4<Float>(columns[c.k], columns[c.k + 1], columns[c.k + 2], 0)) }
        out[0].x = Float(out.count - 1); return out
    }
    /// -front: while the camera is swung, what a picture sees nearer than the frame shows comes over it (sn_*). Off since 26 December, 10:45: trunks were whole with it, but every crown full of holes and white scraps at the phone's full size
    /// (12:30: and on again for trunks and poles alone, those that three other pictures have at the very same place: mark 8 in tags-9.bin, playback/clean.py. -front: all pieces, as this morning)
    private static let noFront: Bool = LaunchArgs.all.contains("-no-front"), allFront: Bool = LaunchArgs.all.contains("-front"), frontKey = 40, noColumns: Bool = LaunchArgs.all.contains("-no-columns"), slowRing: Bool = LaunchArgs.all.contains("-slow-ring")
    private static let fillKey = 4096, keepKey = 1024, joinKey = 8192, nextKey = 16384, keepers: [String: String] = ["pf_plain_f": "pk_plain_f", "pf_cut_f": "pk_cut_f", "pf_edge_f": "pk_edge_f"]
    /// The road goes on where the kilometre begins again. -no-join: the last frame dissolves into the first within 0.4 s, as before 26 December
    static let joins: Bool = !LaunchArgs.all.contains("-no-join")
    /// ... with the last pictures' sky turned as its own is, behind its gaps. -no-join-sky: as it was
    private static let joinSky: Bool = !LaunchArgs.all.contains("-no-join-sky")
    /// ... with its own live sea and beach. -no-join-sea: with the picture's
    private static let joinSea: Bool = !LaunchArgs.all.contains("-no-join-sea")
    private var joinNow: Float = 0, joinAt: Double = 0, joinSeen: Double = -9
    /// The last frame showed what lies beyond the end already: nothing has to be hidden as the car is set back to the start (Drive.swift).
    var joined: Bool { return CACurrentMediaTime() - joinSeen < 0.05 }
    /// The first picture as it stands beyond the end of the last: turned the way the road runs there, 0.75 m before the last picture's place (so far ahead of the first the car is set down: Drive.swift), and tilted by and by as the road climbs there
    /// (0.093 m to the left, 0.036 m down, 0.16 degrees to the left: so the camera goes on from one frame to the next, by the cloud film of the jump, film-0.json, 26 December)
    /// (4.8 % at the end, level at the start: at once that would be a step of 87 pixels at the horizon). back: metres to go.
    private func beyond(_ back: Float) -> View {
        let e: View = views[views.count - 1], o: View = views[0]; let flat0: SIMD3<Float> = simd_normalize(SIMD3<Float>(e.forward.x, e.forward.y, 0)), flat: SIMD3<Float> = simd_normalize(flat0 + SIMD3<Float>(-flat0.y, flat0.x, 0) * 0.0028); let pe: Float = asin(max(-1, min(1, e.forward.z))), po: Float = asin(max(-1, min(1, o.forward.z)))
        let q: Float = max(0, min(1, (100 - back) / 98)), tilt: Float = q * q * (3 - 2 * q), p: Float = po + (pe - po) * tilt; let f: SIMD3<Float> = flat * cos(p) + SIMD3<Float>(0, 0, sin(p)); let right: SIMD3<Float> = SIMD3<Float>(flat.y, -flat.x, 0)
        return View(name: o.name, s: o.s, pos: e.pos - flat0 * 0.75 - right * 0.093 - SIMD3<Float>(0, 0, 0.036), right: right, up: simd_cross(right, f), forward: f, front: o.front, edge: o.edge, back: o.back)
    }
    /// The same for the pictures round the car (26 December, noon: with the camera turned, the last frame dissolved into the first over up to 0.4 s: a car with eight wheels, a bent rail. The largest change of picture in the phone's films). Taken there, the
    /// places go on without a gap: the last stands 2.96 m past the last view, the first 5.27 m. Held against five phone films of the jump: the camera goes on to a centimetre. Only with -shot-join; without: the dissolve, as before
    private static let shotJoins: Bool = joins && LaunchArgs.all.contains("-shot-join")
    private lazy var hopTurn: (turn: simd_float3x3, from: SIMD3<Float>, to: SIMD3<Float>, yaw: Float) = {
        let o: View = views[0], n: View = beyond(0); let there: simd_float3x3 = simd_float3x3(columns: (n.right, n.up, n.forward)), here: simd_float3x3 = simd_float3x3(columns: (o.right, o.up, o.forward))
        return (turn: there * here.transpose, from: o.pos, to: n.pos, yaw: atan2(n.forward.y, n.forward.x) - atan2(o.forward.y, o.forward.x))
    }()
    /// A place of the beginning as it lies beyond the end (side 1), one of the end as it lies before the beginning (-1).
    private func hop(_ p: SIMD3<Float>, _ side: Int) -> SIMD3<Float> { let h = hopTurn; return side > 0 ? h.to + h.turn * (p - h.from) : h.from + h.turn.transpose * (p - h.to) }
    private func hop(_ v: View, _ side: Int) -> View {
        let h = hopTurn; let m: simd_float3x3 = side > 0 ? h.turn : h.turn.transpose; return View(name: v.name, s: v.s, pos: hop(v.pos, side), right: m * v.right, up: m * v.up, forward: m * v.forward, front: v.front, edge: v.edge, back: v.back)
    }
    private func hop(_ q: RingView, _ side: Int) -> RingView { return RingView(v: hop(q.v, side), car: hop(q.car, side), yaw: q.yaw + hopTurn.yaw * Float(side), size: q.size, tan: q.tan) }
    /// Is the line near: 1: the end is, -1: the beginning is, 0: neither.
    private func lineNear(_ p: SIMD3<Float>) -> Int {
        guard Playback.shotJoins, ends != nil else { return 0 }; if simd_distance(p, views[views.count - 1].pos) < 30 { return 1 }; return simd_distance(p, views[0].pos) < 30 ? -1 : 0
    }
    private lazy var farEnds: ([RingView], [RingView]) = {          // (the far lane's first and last places)
        let lo: Float = farRow.map { $0.v.s }.min() ?? 0, hi: Float = farRow.map { $0.v.s }.max() ?? 0; return (farRow.filter { $0.v.s < lo + 12 }, farRow.filter { $0.v.s > hi - 12 })
    }()
    /// How much of it is to be seen now (0 to 1: from 170 to 100 m before the end), and how far it is to the end.
    private func joinWish(_ a: Int, _ b: Int) -> (Float, Float) {
        guard Playback.joins, ends != nil, let p = pair else { return (0, 0) }
        let at: Float = views[a].s + (views[b].s - views[a].s) * p.2, back: Float = views[views.count - 1].s - at; if back > 170 { return (0, back) }
        let q: Float = max(0, min(1, (170 - back) / 70)); return (q * q * (3 - 2 * q), back)
    }
    /// What the view behind shows of things outside the frame of the view ahead stays whole until it has left the frame (pk_keep). -edge-glass: as before 26 December
    private static let keepNear: Bool = !LaunchArgs.all.contains("-edge-glass")
    /// Makes them off the main thread (some thirty; the phone keeps them for the next start).
    private func warm(_ format: MTLPixelFormat) {
        lock.lock(); fastReady = false; fastFormat = format; lock.unlock()
        guard let lib = library else { return }
        let device = self.device, depths: [Bool] = costRun ? [false, true] : [way.depth16]
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            var made: [Int: MTLRenderPipelineState] = [:]
            do {
                for deep16 in depths {
                    let deep: MTLPixelFormat = deep16 ? .depth16Unorm : .depth32Float
                    for kind in [0, 1, 2, 3, 4, 5, 8, 9] {
                        let targets: [Int] = kind == 5 ? [1, 2] : [0, 1, 3]          // (3: into the view behind's colour, the other left as it is)
                        for rimNo in 0..<2 {
                            for to in targets { for softNo in 0..<(kind != 2 && kind != 5 ? 2 : 1) {
                                var rim: Bool = rimNo == 1, alone: Bool = to == 0, soft: Bool = softNo == 1 || kind == 5 && to == 2 && Playback.backBehind, way2: Bool = kind == 5 && !Playback.backBehind; let cv = MTLFunctionConstantValues()
                                cv.setConstantValue(&rim, type: .bool, index: 0); cv.setConstantValue(&alone, type: .bool, index: 1); cv.setConstantValue(&soft, type: .bool, index: 2); cv.setConstantValue(&way2, type: .bool, index: 3)
                                let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: Playback.kinds[kind].0)
                                d.fragmentFunction = try lib.makeFunction(name: Playback.kinds[kind].1, constantValues: cv)
                                d.colorAttachments[0].pixelFormat = format; d.colorAttachments[1].pixelFormat = format; d.depthAttachmentPixelFormat = deep
                                if to == 1 { d.colorAttachments[0].writeMask = [] }
                                if to == 2 || to == 3 { d.colorAttachments[1].writeMask = [] }
                                made[Playback.fastKey(kind, rimNo == 1, to, deep16) + (softNo == 1 ? 512 : 0)] = try device.makeRenderPipelineState(descriptor: d)
                                if to == 3, let own: String = Playback.keepers[Playback.kinds[kind].1] {          // (near the frame of the view ahead: that one's say is brought down as well)
                                    d.fragmentFunction = try lib.makeFunction(name: own, constantValues: cv); d.colorAttachments[1].writeMask = .all
                                    made[Playback.fastKey(kind, rimNo == 1, to, deep16) + (softNo == 1 ? 512 : 0) + Playback.keepKey] = try device.makeRenderPipelineState(descriptor: d)
                                }
                            } }
                        }
                    }
                    if Playback.joins, !deep16 {          // (where the kilometre begins again: joinKey: the last pictures' pieces, which step back; nextKey: the first picture's, laid over them)
                        for kind in [0, 1, 2, 3, 4, 5, 8, 9] { for rimNo in 0..<2 {
                            let targets: [Int] = kind == 5 ? [1, 2] : [1, 3], name: String = Playback.kinds[kind].0.replacingOccurrences(of: "pf_", with: "pj_"), frag: String = Playback.kinds[kind].1
                            func wish(_ alone0: Bool, _ soft0: Bool) -> MTLFunctionConstantValues { var rim: Bool = rimNo == 1, alone: Bool = alone0, soft: Bool = soft0, over: Bool = kind == 5 && !Playback.backBehind; let cv = MTLFunctionConstantValues()
                                cv.setConstantValue(&rim, type: .bool, index: 0); cv.setConstantValue(&alone, type: .bool, index: 1); cv.setConstantValue(&soft, type: .bool, index: 2); cv.setConstantValue(&over, type: .bool, index: 3); return cv }
                            func make(_ vert: String, _ fragment: String, _ cv: MTLFunctionConstantValues, _ a: Bool, _ b: Bool) throws -> MTLRenderPipelineState {
                                let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: vert); d.fragmentFunction = try lib.makeFunction(name: fragment, constantValues: cv)
                                d.colorAttachments[0].pixelFormat = format; d.colorAttachments[1].pixelFormat = format; d.depthAttachmentPixelFormat = deep; if !a { d.colorAttachments[0].writeMask = [] }; if !b { d.colorAttachments[1].writeMask = [] }
                                return try device.makeRenderPipelineState(descriptor: d) }
                            for to in targets { for softNo in 0..<(kind != 2 && kind != 5 ? 2 : 1) {
                                let soft: Bool = softNo == 1 || kind == 5 && to == 2 && Playback.backBehind, key: Int = Playback.fastKey(kind, rimNo == 1, to, false) + (softNo == 1 ? 512 : 0) + Playback.joinKey
                                made[key] = try make(name, frag, wish(false, soft), to != 1, to == 1)
                                if to == 3, let own: String = Playback.keepers[frag] { made[key + Playback.keepKey] = try make(name, own, wish(false, soft), true, true) }
                            } }
                            do { made[Playback.fastKey(kind, rimNo == 1, 0, false) + Playback.nextKey] = try make(kind == 5 ? (Playback.joinSky ? "pj_backlast" : "pj_backfar") : Playback.kinds[kind].0, frag.replacingOccurrences(of: "pf_", with: "pj_"), wish(false, kind != 2), true, true) }
                        } }
                    }
                    if !deep16 {          // (thirdKey: what a third picture sees; nearKey: the nearer thing counts. By kind and rim)
                        for (kind, vert, third, near) in [(0, "pf_cut", "pt_plain_f", "pn_plain_f"), (1, "pf_cutwind", "pt_plain_f", "pn_plain_f"), (3, "pf_cut", "pt_cut_f", "pn_cut_f"), (4, "pf_cutwind", "pt_cut_f", "pn_cut_f"), (6, "pf_cut", "", "pn_edge_f"), (7, "pf_cutwind", "", "pn_edge_f")] { for rimNo in 0..<2 {
                            var rim: Bool = rimNo == 1, no: Bool = false; let cv = MTLFunctionConstantValues(); cv.setConstantValue(&rim, type: .bool, index: 0); for i in 1..<4 { cv.setConstantValue(&no, type: .bool, index: i) }
                            for (key, frag) in [(Playback.thirdKey, third), (Playback.nearKey, near)] where !frag.isEmpty {
                                let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: vert); d.fragmentFunction = try lib.makeFunction(name: frag, constantValues: cv)
                                d.colorAttachments[0].pixelFormat = format; d.colorAttachments[1].pixelFormat = format; d.depthAttachmentPixelFormat = deep; made[key + kind * 2 + rimNo] = try device.makeRenderPipelineState(descriptor: d)
                            }
                        } }
                    }
                    let m = MTLRenderPipelineDescriptor(); m.vertexFunction = lib.makeFunction(name: "pb_full"); m.fragmentFunction = lib.makeFunction(name: "pf_mix")
                    m.colorAttachments[0].pixelFormat = format; m.colorAttachments[1].pixelFormat = format; m.colorAttachments[1].writeMask = []; m.depthAttachmentPixelFormat = deep
                    made[Playback.fastKey(6, false, 0, deep16)] = try device.makeRenderPipelineState(descriptor: m)
                    for (n, names) in [("pf_fill_v", "pf_fill_f"), ("pf_fillcut_v", "pf_fillcut_f"), ("pf_back", "pf_fillback_f")].enumerated() {
                        let f = MTLRenderPipelineDescriptor(); f.vertexFunction = lib.makeFunction(name: names.0); f.fragmentFunction = lib.makeFunction(name: names.1)
                        f.colorAttachments[0].pixelFormat = format; f.colorAttachments[1].pixelFormat = format; f.depthAttachmentPixelFormat = deep
                        made[Playback.fillKey + n * 2 + (deep16 ? 1 : 0)] = try device.makeRenderPipelineState(descriptor: f)
                    }
                }
            } catch {
                NSLog("CELLS PLAYBACK new shaders: %@ (the old ones go on)", "\(error)")
                if let me = self { me.lock.lock(); me.why = "new shaders: \(error)"; me.lock.unlock() }
                return
            }
            guard let me = self else { return }
            me.lock.lock(); if me.fastFormat == format { me.fast = made; me.fastReady = true }; me.lock.unlock()
            NSLog("CELLS PLAYBACK new shaders ready: %lld", Int64(made.count))
        }
    }

    /// How far the wind can carry a block's pieces (pw_wind: a crown nine metres up goes 2.5 m in the strongest gust; until 25 December 19 cm were allowed for, and what swung in over the frame's edge was
    /// missing for as long), by how high the block stands; and between which 1/depth water can come to lie when it is laid level (pf_level). -old-cull: 20 cm for everything.
    private struct Bend {
        static let off: Bool = LaunchArgs.all.contains("-old-cull"); let strong: Bool, up: Float, f: Float, x: Float, y: Float
        init(_ u: U) { strong = u.q.y > 1.5; up = u.pos.z / 39.3700787 - u.r.y; f = u.forward.z; x = u.right.z * 2 * u.size.z / u.size.x; y = -u.up.z * 2 * u.size.w / u.size.y }
        func metres(_ q: Part) -> Float {
            if !strong { return 0.2 }; let d: Float = f + max(x * q.x0, x * q.x1) + max(y * q.y0, y * q.y1); let z: Float = up + (d > 0 ? d / max(q.h0, 0.002) : d / max(q.h1, 0.002)), k: Float = max(0, min(1.35, z / 6.5)); return 0.2 + 1.42 * k * k
        }
        static func wet(_ q: Part) -> Part { if q.group < 4 { return q }; var p: Part = q; p.h0 = max(0, q.h0 * 0.88 - 0.006); p.h1 = q.h1 * 1.12 + 0.006; return p }
    }
    /// The five planes the frame is bounded by, for a view's corners (pixels from its middle, 1/depth, 1): inside where all are above nought.
    private struct Frame {
        var planes: [SIMD4<Float>] = [], sway: [Float] = []          // sway: how much a plane may be crossed by the wind, for each 1/depth
        private var bend: Bend? = nil
        init(_ c: simd_float4x4, _ vp: simd_float4x4, bend b: Bend? = nil) {
            bend = b
            func row(_ k: Int) -> SIMD4<Float> { return SIMD4<Float>(c.columns.0[k], c.columns.1[k], c.columns.2[k], c.columns.3[k]) }
            func reach(_ s: SIMD3<Float>) -> Float { return simd_length(s) * 39.37 }          // (for each metre the wind can move it: Bend)
            func seen(_ k: Int) -> SIMD3<Float> { return SIMD3<Float>(vp.columns.0[k], vp.columns.1[k], vp.columns.2[k]) }
            let x: SIMD4<Float> = row(0), y: SIMD4<Float> = row(1), w: SIMD4<Float> = row(3); let vx: SIMD3<Float> = seen(0), vy: SIMD3<Float> = seen(1), vw: SIMD3<Float> = seen(3)
            planes = [w - x, w + x, w - y, w + y, w]
            sway = [reach(vw - vx), reach(vw + vx), reach(vw - vy), reach(vw + vy), reach(vw)]
        }
        /// Does all of it lie inside (the planes of another view's own frame)?
        func holds(_ q: Part, _ first: Int = 5) -> Bool {          // (first: 3: left, right and above alone)
            for k in 0..<first {
                let n: SIMD4<Float> = planes[k]
                let px: Float = n.x > 0 ? n.x * q.x0 : n.x * q.x1, py: Float = n.y > 0 ? n.y * q.y0 : n.y * q.y1, ph: Float = n.z > 0 ? n.z * q.h0 : n.z * q.h1
                if px + py + ph + n.w < 0 { return false }
            }
            return true
        }
        func shows(_ p: Part) -> Bool {
            let windy: Bool = p.group == 2 || p.group == 3 || (p.group >= 8 && p.group <= 11) || p.group >= 14, q: Part = bend == nil ? p : Bend.wet(p), far: Float = windy ? (bend?.metres(p) ?? 0.2) : 0
            for k in 0..<5 {
                let n: SIMD4<Float> = planes[k]
                let px: Float = n.x > 0 ? n.x * q.x1 : n.x * q.x0, py: Float = n.y > 0 ? n.y * q.y1 : n.y * q.y0, ph: Float = n.z > 0 ? n.z * q.h1 : n.z * q.h0
                var most: Float = px + py + ph + n.w; if windy { most += sway[k] * far * q.h1 }
                if most < 0 { return false }
            }
            return true
        }
    }

    // ---- At rest (-gpu-hold N): the camera where it was, the car standing: the scenery of the frame before serves once more.
    private var restVP = matrix_identity_float4x4, restEye = SIMD3<Float>(0, 0, 0), restRuns = 0, restKept = 0, restNow = false, restAt: Double = 0, restTex: MTLTexture?
    private func rests(_ vp: simd_float4x4) -> Bool {
        let t: Double = CACurrentMediaTime(), gone: Double = t - restAt; restAt = t
        guard way.hold > 1, !shotsNow.isEmpty, speed < 0.25, gone < 0.06 else { restRuns = 0; restTex = nil; return false }
        let eye = SIMD3<Float>(eyeNow.x, eyeNow.y, eyeNow.z); var turned: Float = 0; for k in 0..<3 { turned = max(turned, simd_reduce_max(simd_abs(vp[k] - restVP[k]))) }          // (a twentieth of a pixel; half a millimetre)
        if restTex != nil, turned < 3e-5, simd_length(eye - restEye) < 6e-4, restRuns < way.hold - 1 { restRuns += 1; return true }
        restRuns = 0; restVP = vp; restEye = eye; return false
    }
    /// The box on the screen that a picture's pieces can fill (pixels), from the blocks that are sent: the corners of each block, and round what the wind moves as far as it can go.
    private struct Reach {
        var all = false; private var lo: SIMD2<Float>, hi = SIMD2<Float>(0, 0); private let wide: Float, high: Float, c0: SIMD4<Float>, c1: SIMD4<Float>, c2: SIMD4<Float>, c3: SIMD4<Float>, air: SIMD4<Float>, bend: Bend
        init(_ said: U, _ vp: simd_float4x4, _ w: Float, _ h: Float) {
            let c: simd_float4x4 = said.clip; bend = Bend(said); wide = w; high = h; lo = SIMD2<Float>(w, h); c0 = c.columns.0; c1 = c.columns.1; c2 = c.columns.2; c3 = c.columns.3; let far: Float = 39.37          // (for each metre)
            func long(_ k: Int) -> Float { return simd_length(SIMD3<Float>(vp.columns.0[k], vp.columns.1[k], vp.columns.2[k])) * far }
            air = SIMD4<Float>(long(0), long(1), 0, long(3))
        }
        mutating func add(_ p0: Part) {
            let q: Part = Bend.wet(p0), moves: Bool = q.group == 2 || q.group == 3 || (q.group >= 8 && q.group <= 11) || q.group >= 14, far0: Float = moves ? bend.metres(p0) : 0
            for h in [q.h0, q.h1] {
                let base: SIMD4<Float> = c3 + c2 * h, a: SIMD4<Float> = base + c0 * q.x0, b: SIMD4<Float> = base + c0 * q.x1, u: SIMD4<Float> = c1 * q.y0, d: SIMD4<Float> = c1 * q.y1; let by: SIMD4<Float> = air * (h * far0)
                for p in [a + u, a + d, b + u, b + d] {
                    let w: Float = p.w - by.w; if w < 1 { all = true; return }          // (it reaches behind the camera)
                    let x0: Float = p.x - by.x, x1: Float = p.x + by.x, y0: Float = p.y - by.y, y1: Float = p.y + by.y, far: Float = p.w + by.w
                    let l: Float = min(x0 / w, x0 / far), r: Float = max(x1 / w, x1 / far), low: Float = min(y0 / w, y0 / far), top: Float = max(y1 / w, y1 / far)
                    lo = simd_min(lo, SIMD2<Float>((l * 0.5 + 0.5) * wide, (0.5 - top * 0.5) * high)); hi = simd_max(hi, SIMD2<Float>((r * 0.5 + 0.5) * wide, (0.5 - low * 0.5) * high))
                }
            }
            if lo.x <= 2, lo.y <= 2, hi.x >= wide - 2, hi.y >= high - 2 { all = true }
        }
        /// nil: the whole frame.
        var rect: MTLScissorRect? {
            if all { return nil }; let x0: Int = max(0, Int(max(0, lo.x)) - 2), y0: Int = max(0, Int(max(0, lo.y)) - 2), x1: Int = min(Int(wide), Int(max(0, min(hi.x, wide))) + 3), y1: Int = min(Int(high), Int(max(0, min(hi.y, high))) + 3)
            return x1 > x0 && y1 > y0 ? MTLScissorRect(x: x0, y: y0, width: x1 - x0, height: y1 - y0) : MTLScissorRect(x: 0, y: 0, width: 1, height: 1)
        }
    }

    /// The whole frame's scenery and the car, into `target`, from what `choose` chose. `carNow`: the car's place (metres), heading,
    /// and how its body leans now (pitch, roll). False: nothing was drawn.
    /// over: what is to be drawn over it in the same pass (nil: the pass ends with the car).
    func encode(_ cb: MTLCommandBuffer, into target: MTLTexture, vp: simd_float4x4, carNow: (SIMD3<Float>, Float, Float, Float), over: ((MTLRenderCommandEncoder) -> Void)? = nil) -> Bool {
        Playback.carBox = SIMD4<Float>(0, 0, 0, 0)
        if !queueKnows, let r = ready1 { queueKnows = true; cb.commandQueue.addResidencySet(r) }
        restNow = rests(vp)
        for k in 0..<max(1, way.copies) {          // (more than once only to measure: at full clock)
            let last: Bool = k == max(1, way.copies) - 1; carTurn = k == 0          // (what is kept from the frame before is settled once, for all the copies)
            if !drawOnce(cb, into: target, vp: vp, carNow: carNow, over: last ? over : nil, last: last) { return false }
        }
        return true
    }
    private func drawOnce(_ cb: MTLCommandBuffer, into target: MTLTexture, vp: simd_float4x4, carNow: (SIMD3<Float>, Float, Float, Float), over: ((MTLRenderCommandEncoder) -> Void)?, last lastOne: Bool, key: Bool = false) -> Bool {
        func turnOver() { swap(&sceneColour, &sceneColour2); swap(&sceneDepth, &sceneDepth2); swap(&smearColour, &smearColour2) }
        if key { turnOver() } else { keyWanted = nil; if lastOne { goesOn(vp) } }          // (key: only the scenery, for the frames to come: keyAhead, plan)
        defer { if key, strip != nil { turnOver() } }
        // (this frame's own work begins with the end of a scenery drawn in strips: from here on that is the one carried along)
        if !key, lastOne, slices.count == 1, slices[0] === cb, let d = sliceDone { sliceDone = nil; var now: Drawn = d; now.at = CACurrentMediaTime() - 0.0083; drawnLast = now; turnOver() }
        guard let (a, b, _) = pair, let ib = indices, let dw = depthWrite, let dn = depthNone, let sm = sampler else { return false }
        let format = target.pixelFormat
        lock.lock(); let ha = held[views[a].name], hb = held[views[b].name]; let ready: Bool = fastReady && fastFormat == format, rewarm: Bool = fastFormat != format, quick = fast; lock.unlock()
        if rewarm { warm(format) }
        let new: Bool = way.shaders && ready && way.sorted                           // the new shaders draw this frame
        guard let pa = pipe("pb_vert", "pba_frag", format), let pb = pipe("pb_vert", "pbb_frag", format), let oldMix = pipe("pb_full", "pb_mix", format), let pac = pipe("pb_vert", "pba_cut", format), let pbc = pipe("pb_vert", "pbb_cut", format) else { return false }
        guard ha != nil || hb != nil || ringNow != nil else { return false }
        let deep: MTLPixelFormat = way.depth16 ? .depth16Unorm : .depth32Float
        if other == nil || other!.width != target.width || other!.height != target.height || other!.pixelFormat != format || depth?.pixelFormat != deep {
            let o = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: target.width, height: target.height, mipmapped: false); o.usage = .renderTarget; o.storageMode = .memoryless
            let z = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: deep, width: target.width, height: target.height, mipmapped: false); z.usage = .renderTarget; z.storageMode = .memoryless
            other = device.makeTexture(descriptor: o); depth = device.makeTexture(descriptor: z)
        }
        let rp = MTLRenderPassDescriptor()
        rp.colorAttachments[0].texture = target; rp.colorAttachments[0].loadAction = .clear; rp.colorAttachments[0].storeAction = .store; rp.colorAttachments[0].clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0)
        // at speed: the scenery into a picture of its own, that and its depth kept, and smeared into the frame before the car is drawn
        var open: Float = 0; if !noBlur, new { open = shutter * speed * haste; if open <= 0.02 { open = noEven || speed < 3 ? 0 : 1e-5 } }          // (slower than 70 km/h nothing smears; the pass is still there to keep the picture evenly sharp: evenNow)
        if open > 0, blurRoom(target), let sc = sceneColour { rp.colorAttachments[0].texture = sc } else { open = 0 }
        let small: Bool = way.smearSmall && new, hush0: Bool = small && way.evenPlain && open <= 1e-4          // (small: the smear in a small picture of its own; hush: nothing smears, the scenery is only laid in, its fine contrast given back)
        let halves: Bool = Playback.halfRate && small && way.copies <= 1 && !costRun && lastOne && (ringNow == nil || !shotsNow.isEmpty) && (open > 0 || !shotsNow.isEmpty)
        var moved: SMV? = nil; let was: Drawn? = key ? nil : drawnLast; if !key { drawnLast = nil }          // (a moved frame is always followed by one that is drawn)
        let runs: Int = was != nil && !was!.shot && Playback.spreads ? 6 : (was == nil || was!.shot || !Playback.keyAhead ? Playback.holdMost - 1 : Playback.holdMost)
        if halves, let h = was, h.colour.pixelFormat == format, h.shot == !shotsNow.isEmpty, h.count == 0 || h.count < runs { moved = mover(vp, from: h, target) }
        // (carried: sw_guide, sw_lay)
        lock.lock(); let guidePipe: MTLRenderPipelineState? = smearFormat == format && smearPipes?.count == 9 ? smearPipes?[5] : nil; lock.unlock()
        let carryOff: Bool = Playback.noCarry || (!key && carryResting())
        var carryPipe: MTLRenderPipelineState? = nil; if !carryOff, let h = was, moved != nil, !h.led, h.near != nil, h.quarter != nil, guidePipe != nil { carryPipe = pipe("pb_full", "sw_lay", format) }
        if carryPipe == nil, let h = was, h.count > 0 { moved = nil }
        var turnedBy: Float = 1; if moved != nil, let h = was { turnedBy = 0; for k in 0..<3 { turnedBy = max(turnedBy, simd_reduce_max(simd_abs(vp[k] - h.vp[k]))) }; if simd_length(lastPlace - h.eye) > 6e-4 { turnedBy = 1 } }
        let same: Bool = moved != nil && !shotsNow.isEmpty && hush0 && turnedBy < 3e-5          // (nothing has moved at all: laid in as it is)
        if same { carryPipe = nil }; var carrySays: (SMV, MTLTexture)? = nil
        let hush: Bool = moved == nil ? hush0 : same
        let rate: RoadRate.Step? = moved == nil && shotsNow.isEmpty && small && way.wayRate && open > 1e-4 ? rateFor(open, target) : nil, layRate: RoadRate.Step? = moved == nil ? rate : was!.rate
        rp.colorAttachments[1].texture = other; rp.colorAttachments[1].loadAction = .clear; rp.colorAttachments[1].storeAction = .dontCare; rp.colorAttachments[1].clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0)
        let keepDeep: Bool = open > 0 && (!hush || halves); rp.depthAttachment.texture = keepDeep ? sceneDepth : depth; rp.depthAttachment.loadAction = .clear; rp.depthAttachment.storeAction = keepDeep ? .store : .dontCare; if let r = rate { rp.rasterizationRateMap = r.map }; rp.depthAttachment.clearDepth = 1; if key, let t = strip, t.0 > 0 { rp.colorAttachments[0].loadAction = .load; rp.depthAttachment.loadAction = .load }
        let rateSize: (Int, Int) = rate == nil ? (target.width, target.height) : (rate!.wide, rate!.high)
        // (a frame of pictures right round the car: its scenery is made in a pass before this one, which goes on from there)
        if !shotsNow.isEmpty, shotGrain > 0 { softFrom = max(0, min(0.85, (1 - shotGrain) * 1.9)); softAt = CACurrentMediaTime() }
        if !key, lastOne { from = halves && shotsNow.isEmpty ? Key(target: target, vp: vp, car: carNow, over: over) : nil }
        var nearNow: (MTLTexture, MTLTexture)? = nil; let carries: Bool = !carryOff && guidePipe != nil && small
        var shot = false, roadIn = false          // (roadIn: the street's grain is in the scenery's picture already)
        var drawnBy: simd_float4x4? = nil          // (the camera it was drawn with, when that shows more than the screen does)
        if let v = moved, let h = was {
            shot = true; movedFrames += 1
            if carryPipe != nil, let gp = guidePipe {
                var v2: SMV = v; let from: MTLTexture = h.soft ?? h.colour; v2.b.w = h.soft != nil ? 0 : 1; let mb: MB = smearSays(vp, target, 0, h.dull, ground: carNow.0.z); if !guided(cb, gp, from, h, mb, v2) { return false }; carrySays = (v2, from); carried += 1; var next: Drawn = h; next.count += 1; drawnLast = next
                // (its last frame, or the next one would be too far on: the new scenery is drawn right after this frame's own work, for the next one)
                if Playback.keyAhead, !h.shot, next.count >= runs || simd_length(lastPlace - h.eye) + speed / 120 * 1.2 > Playback.halfStep { keyWanted = Key(target: target, vp: vp, car: carNow, over: over) }
            } else if !same { let mb: MB = smearSays(vp, target, open > 1e-4 ? open : 0, h.dull, ground: carNow.0.z); if !smear(cb, from: h.colour, h.depth, used: h.used, h.rate, mb, moved: v) { return false } }
            rp.colorAttachments[0].texture = target; rp.colorAttachments[0].loadAction = .dontCare; rp.depthAttachment.texture = depth; rp.depthAttachment.loadAction = .clear; rp.depthAttachment.storeAction = .dontCare
        } else if !shotsNow.isEmpty {
            guard shotRoom(target), let sd = shotDepth, let into = shotColour else { return false }
            let time = Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 3600)), blow: Float = way.still ? 0 : breath, swell: Float = way.still ? 0 : swellNow
            if lastOne, halves, !hush, let w = leading(vp, target) { drawnBy = w; ledFrames += 1 }
            if restNow, let r = restTex, r === into, restSize == shotSize { shot = true; if lastOne { restKept += 1 } } else {
            piecesDrawn = 0; drawsSent = 0; shot = encodeShots(cb, colour: into, far: sd, vp: drawnBy ?? vp, ground: carNow.0.z, clock: time, gust: windSays, breeze: blow, tide: swell, keepFar: small ? open > 1e-4 || halves : open > 0 || !way.plain); restSize = shotSize; restTex = shot ? into : nil }
            if !shot { return false }
            // (swung round at speed: the street's grain here too before the shutter, on the scenery's own pixels, and not once more for the moved frame)
            if small, !hush, !Playback.roadLate, asphalt != nil, let two = other, let far1 = depth {
                let r3 = MTLRenderPassDescriptor(); r3.colorAttachments[0].texture = into; r3.colorAttachments[0].loadAction = .load; r3.colorAttachments[0].storeAction = .store; r3.colorAttachments[1].texture = two; r3.colorAttachments[1].loadAction = .clear; r3.colorAttachments[1].storeAction = .dontCare
                r3.depthAttachment.texture = far1; r3.depthAttachment.loadAction = .clear; r3.depthAttachment.storeAction = .dontCare; r3.depthAttachment.clearDepth = 1; r3.renderTargetWidth = shotSize.0; r3.renderTargetHeight = shotSize.1; PassClock.mark(cb, r3, "street, round")
                if into.width == two.width, into.height == two.height, let e3 = cb.makeRenderCommandEncoder(descriptor: r3) { e3.label = "street"; e3.setCullMode(.none); e3.setViewport(MTLViewport(originX: 0, originY: 0, width: Double(shotSize.0), height: Double(shotSize.1), znear: 0, zfar: 1)); layAsphalt(e3, drawnBy ?? vp, format, open: open > 1e-4 ? open : 0, early: true); e3.endEncoding(); roadIn = true; restTex = nil }
            }
            if small, !hush { let mb: MB = smearSays(vp, target, open, shotDull, ground: carNow.0.z); var lead = SMV()
                if let w = drawnBy { let h = Drawn(colour: into, depth: sd, used: shotSize, rate: nil, vp: w, eye: lastPlace, shot: true, dull: shotDull, at: CACurrentMediaTime()); lead = mover(vp, from: h, target) ?? SMV() }
                if !smear(cb, from: into, sd, used: shotSize, nil, mb, moved: lead) { return false } }
            // (it was made a little coarser than the screen; the shutter's drawing lays it into the frame, then come shadow, car and instruments, sharp)
            rp.colorAttachments[0].texture = target; rp.colorAttachments[0].loadAction = .dontCare; rp.depthAttachment.texture = depth; rp.depthAttachment.loadAction = .clear; rp.depthAttachment.storeAction = .dontCare
        }
        if lastOne { let t: Double = CACurrentMediaTime(); if let b = shownLast { let late: Float = t - b.at > 0.0115 ? 1 : 0; if t - b.at < 0.1 { behindBy += (late - behindBy) * 0.06 } }; shownLast = (vp, lastPlace, t) }
        // (the car's shadow is thrown before the frame's own pass, and laid in it, below)
        var stood: CarShadow.Stand? = nil, thrown: CarShadow.CLU? = nil
        if !key, carPair != nil || turnNow != nil {
            let st: CarShadow.Stand = standing(carNow); riseNow = st.tilt
            if !way.oldShadow, let cs = carShadow { stood = st; thrown = cs.cast(cb, st) }
        }
        let solidNow: Bool = thrown != nil && target.pixelFormat == .bgra8Unorm && solidCar(cb, like: target, vp: vp, now: carNow, hold: halves && way.copies <= 1 && (moved == nil || (carryPipe != nil && was!.count % 2 == 1)))
        let stamp: Int = lastOne && !key ? (meter?.begin(rp) ?? -1) : -1
        if stamp < 0 { PassClock.mark(cb, rp, moved != nil ? "frame, moved" : (shot ? "frame, round" : "frame, drawn")) }
        guard var enc = cb.makeRenderCommandEncoder(descriptor: rp) else { return false }
        enc.label = "cloud views"; enc.setCullMode(.none); enc.setFragmentSamplerState(sm, index: 0); if let r = rate { enc.setViewport(MTLViewport(originX: Double(r.shift.x), originY: Double(r.shift.y), width: Double(target.width), height: Double(target.height), znear: 0, zfar: 1)) }          // (that much moved, a column in the middle is a whole one: Rate.swift)
        if key, let t = strip { let x0: Int = target.width * t.0 / t.1, x1: Int = target.width * (t.0 + 1) / t.1; enc.setScissorRect(MTLScissorRect(x: x0, y: 0, width: x1 - x0, height: target.height)) }
        if lastOne { rateShown = rate == nil ? -1 : rateNow }
        if !shot { piecesDrawn = 0; drawsSent = 0 }
        if lastOne {
            freshNow = false; for k in [a, b] { if shownOnce.insert(views[k].name).inserted { freshNow = true } }
            if shownOnce.count > 60 { shownOnce = [views[a].name, views[b].name] }
        }
        let clock = Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 3600))
        let breeze: Float = way.still ? 0 : breath, tide: Float = way.still ? 0 : swellNow; let calm: Bool = breeze < 0.01, flat: Bool = tide < 0.01
        let gust: SIMD4<Float> = windSays          // (u.q in pf_at)
        let laid: Bool = seaFast && seaIn > 0 && !shot && !flat && seaSheet != nil && !way.depth16 && ringNow == nil          // (the live sea comes over the pictures' own, which then lies still)
        let unclouded: Float = Playback.seaSquares ? 0 : 1e-6          // (pf_edge_f)
        func uniforms(_ v: View, vp m: simd_float4x4, from z0: Float, over z1: Float) -> U {
            return U(vp: m, pos: SIMD4<Float>(v.pos * inchesPerMetre, 1), right: SIMD4<Float>(v.right, 0), up: SIMD4<Float>(v.up, unclouded), forward: SIMD4<Float>(v.forward, 0),
                     size: SIMD4<Float>(Float(size.0), Float(size.1), tanH, tanV), p: SIMD4<Float>(grow, z0, z1, 12), q: SIMD4<Float>(1, 0, 0, 0), r: SIMD4<Float>(clock, v.pos.z - 1.9, breeze, laid ? tide * (1 - seaIn) : tide))
        }
        func say(_ u: inout U) { enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 1) }
        func pieces(_ first: Int, _ n: Int) {
            var at: Int = first, left: Int = n
            while left > 0 {
                let k: Int = min(left, Playback.longest)
                enc.drawIndexedPrimitives(type: .triangle, indexCount: k * 6, indexType: .uint16, indexBuffer: ib, indexBufferOffset: 0, instanceCount: 1, baseVertex: at * 4, baseInstance: 0)
                at += k; left -= k; piecesDrawn += k; drawsSent += 1
            }
        }
        /// A view at the scenery's depths (0.2 to 1), `nearer` times as near in the depth test as it is.
        func scene(_ v: View, _ nearer: Float, by other: simd_float4x4? = nil) -> U {          // (by: seen by another camera than the frame's)
            let vp: simd_float4x4 = other ?? vp; var u = uniforms(v, vp: vp, from: 0.2, over: 0.8); u.p.w = 12 * nearer; u.q = gust; u.q.x = softPack ? 0.02 : 0.5; u.eye = eyeNow; u.forward.w = noNear ? 0 : 2.8
            let k: Float = 39.3700787, W = Float(size.0), H = Float(size.1)
            let sx: SIMD3<Float> = v.right * (2 * tanH / W * k), sy: SIMD3<Float> = v.up * (-2 * tanV / H * k)
            var c0: SIMD4<Float> = vp * SIMD4<Float>(sx, 0), c1: SIMD4<Float> = vp * SIMD4<Float>(sy, 0), c2: SIMD4<Float> = vp * u.pos, c3: SIMD4<Float> = vp * SIMD4<Float>(v.forward * k, 0)
            let z: Float = u.p.y + u.p.z                                             // depth = z0 w + z1 (w - near h): linear too
            c0.z = z * c0.w; c1.z = z * c1.w; c2.z = z * c2.w - u.p.z * u.p.w; c3.z = z * c3.w
            u.clip = simd_float4x4(columns: (c0, c1, c2, c3)); return u
        }
        var seaFrom: Float = 1e9          // (the row of the picture, from its middle, where the sea begins)
        var skyFrame: Frame? = nil          // (the last pictures' sky, turned)
        var joining: (View, Frame, simd_float4x4)? = nil          // (the first picture beyond the end, its frame for the view being drawn)
        /// The kinds `from` to `upTo` of a sorted view that the frame can show; rims: 0 without the picture's rim, 1 the rim alone, 2 both.
        func sorted(_ h: Held, _ u: U, _ frame: Frame?, _ from: Int, _ upTo: Int, rims: Int, to: Int, keep: Frame? = nil) {
            if let s = keep {          // (first the blocks that lie well within the picture ahead, or far off, then the others)
                sortedRuns(h, frame, from, upTo, rims: rims, to: to, own: 0) { (q: Part) -> Bool in return q.h1 < 0.012 || s.holds(q, 3) }
                sortedRuns(h, frame, from, upTo, rims: rims, to: to, own: Playback.keepKey) { (q: Part) -> Bool in return !(q.h1 < 0.012 || s.holds(q, 3)) }
            } else { sortedRuns(h, frame, from, upTo, rims: rims, to: to, own: 0, nil) }
        }
        func sortedRuns(_ h: Held, _ frame: Frame?, _ from: Int, _ upTo: Int, rims: Int, to: Int, own: Int, _ only: ((Part) -> Bool)?) {
            let bare: Bool = own == Playback.nextKey || joining == nil, also: Int = bare ? 0 : Playback.joinKey, gone: Frame? = !bare && joinNow >= 1 && to == 1 ? joining!.1 : nil          // (gone: of the view ahead what the first picture covers is not drawn any more)
            enc.setVertexBuffer(h.pieces, offset: 0, index: 0); var bound = -1
            for g in (from * 2)..<(upTo * 2 + 2) {
                let rim: Bool = g % 2 == 1; if rims == 0 && rim || rims == 1 && !rim { continue }
                let lo: Int = h.starts[g], hi: Int = h.starts[g + 1]; if lo == hi { continue }
                var kind: Int = g / 2; if calm { kind = kind == 1 ? 0 : (kind == 4 ? 3 : (kind == 7 ? 6 : kind)) }; if flat && kind == 2 { kind = 0 }
                var key: Int = Playback.fastKey(kind >= 6 ? kind + 2 : kind, rim, to, way.depth16) + ((way.soft && to == 1 || rate != nil) && kind != 2 && kind != 5 ? 512 : 0); if own == Playback.nextKey { key = Playback.fastKey(kind >= 6 ? kind + 2 : kind, rim, 0, false) }; if own != 0, quick[key + also + own] != nil { key += own }; if also != 0, quick[key + also] != nil { key += also }; var run = -1, runEnd = 0, begun = false
                func send() {
                    if run < 0 { return }
                    if !begun {
                        begun = true
                        if bound != key {
                            bound = key; let cut: Bool = kind == 3 || kind == 4 || kind >= 6; let was: MTLRenderPipelineState = to == 1 ? (cut ? pbc : pb) : (cut ? pac : pa)
                            enc.setRenderPipelineState(new ? (quick[key] ?? was) : was)
                        }
                    }
                    pieces(run, runEnd - run)
                }
                for k in lo..<hi {
                    let q: Part = h.parts[k]; if let f = frame, !f.shows(q) { if !bare, q.h0 <= 0.0025, let t = skyFrame, t.shows(q) {} else { continue } }; if let o = only, !o(q) { continue }; if let g = gone, g.holds(q), !(q.h0 <= 0.0025 && q.y1 > seaFrom && kind != 5) { continue }
                    if run >= 0 && q.first - runEnd <= (only == nil ? 40 : 0) { runEnd = q.first + q.count; continue }          // (a few hidden pieces between two seen blocks cost less than another draw)
                    send(); run = q.first; runEnd = q.first + q.count
                }
                send()
            }
        }
        // Each view into its own colour of the tile. The view behind first, what it sees; then the one ahead, all of it, 12% nearer in the
        // depth test: where the first saw something clearly nearer, that is there for certain and the second is left out; last what lies
        // behind things in the first, where nothing else was drawn.
        enc.setDepthStencilState(dw)
        let va = views[a], vb = views[b]; var w: Float = mixNow; if lone != 0 { w = lone < 0 ? 0 : 1 }
        var next: (View, Held)? = nil; let wish: (Float, Float) = lastOne && !shot && ringNow == nil && lone == 0 && new && softPack && Playback.handOver && !way.depth16 ? joinWish(a, b) : (0, 0)
        if wish.0 > 0 {
            lock.lock(); let h0: Held? = held[views[0].name]; lock.unlock(); let t: Double = CACurrentMediaTime(), dt: Float = Float(min(0.1, t - joinAt)); joinAt = t
            if let h = h0, h.starts.count == 17, quick[Playback.nextKey] != nil { joinNow = min(wish.0, joinNow + dt * 2.5); if joinNow > 0 { next = (beyond(wish.1), h); if joinNow >= 1 { joinSeen = t } } } else { joinNow = 0 }
        } else if lastOne, moved == nil { joinNow = 0; joinAt = CACurrentMediaTime() }
        /// The camera as it stands in the beginning's own part of the world (v: the first picture as it stands beyond the end), and its place there (m). In that world its wind blows and its clouds go, so that nothing jumps as the car is set back.
        func thither(_ v: View) -> (simd_float4x4, SIMD3<Float>) {
            let o: View = views[0], k: Float = 39.3700787; let there: simd_float3x3 = simd_float3x3(columns: (v.right, v.up, v.forward)), here: simd_float3x3 = simd_float3x3(columns: (o.right, o.up, o.forward)); let turn: simd_float3x3 = there * here.transpose
            let from: SIMD3<Float> = v.pos * k - turn * (o.pos * k); let m: simd_float4x4 = vp * simd_float4x4(columns: (SIMD4<Float>(turn.columns.0, 0), SIMD4<Float>(turn.columns.1, 0), SIMD4<Float>(turn.columns.2, 0), SIMD4<Float>(from, 1)))
            return (m, turn.transpose * (lastPlace - v.pos) + o.pos)
        }
        /// The live sea and beach of the kilometre's beginning, as that lies beyond the end.
        func seaBeyond(_ v: View, _ frag: String, _ state: MTLDepthStencilState? = nil) {
            guard let s = seaSheet, let look = state ?? depthLook, let p = pipe("ws_next", frag, format) else { return }
            let o: View = views[0], to: (simd_float4x4, SIMD3<Float>) = thither(v), m: simd_float4x4 = to.0, eye: SIMD3<Float> = to.1; let wide: Float = tanH * 0.97, f: SIMD2<Float> = simd_normalize(SIMD2<Float>(o.forward.x, o.forward.y)); let within: [SIMD4<Float>] = [SIMD4<Float>(o.pos, 0), SIMD4<Float>(f.x, f.y, 0, 0), SIMD4<Float>(o.right * wide, 0)]
            s.lay(enc, p, look, vp: m, axes: Playback.axes(m, Float(target.width), Float(target.height)), eye: eye, clock: clock, live: seaIn * joinNow, cloud: gust.y > 1.5 ? gust.w : 0, nearer: 1.22, within: within); enc.setDepthStencilState(dw)
        }
        let one: Bool = next == nil && (new && way.one || new && lone != 0)
        var seaDone = false; let nearOld: Bool = Playback.nearOld; var whole1: Float = 1, seaNear: Float = 1.22          // (whole1: how near the view behind, and with it the fills, stand in the depth test)
        if shot { }
        else if ringNow != nil { drawRing(enc, vp: vp, ground: carNow.0.z, clock: clock, gust: gust, breeze: breeze, tide: tide) }
        else if !way.sorted, let A = ha, let B = hb, let fileA = A.file, let fileB = B.file {
            var ua = uniforms(va, vp: vp, from: 0.2, over: 0.8), ub = uniforms(vb, vp: vp, from: 0.2, over: 0.8); ub.p.w = 12 * 1.12; ua.q = gust; ub.q = gust
            say(&ua); enc.setVertexBuffer(fileA, offset: 0, index: 0); enc.setFragmentTexture(A.picture, index: 0)
            enc.setRenderPipelineState(pa); pieces(0, va.front - va.edge); enc.setRenderPipelineState(pac); pieces(va.front - va.edge, va.edge)
            say(&ub); enc.setVertexBuffer(fileB, offset: 0, index: 0); enc.setFragmentTexture(B.picture, index: 0)
            enc.setRenderPipelineState(pb); pieces(0, vb.front - vb.edge); enc.setRenderPipelineState(pbc); pieces(vb.front - vb.edge, vb.edge)
            enc.setRenderPipelineState(pb); enc.setFragmentTexture(B.behind, index: 0); pieces(vb.front, vb.back)
            say(&ua); enc.setVertexBuffer(fileA, offset: 0, index: 0); enc.setRenderPipelineState(pa); enc.setFragmentTexture(A.behind, index: 0); pieces(va.front, va.back)
        } else {
            /// The pixels (from its middle) and 1/depth of the view behind in the frame of the view ahead; its frame less the rim, where it is sure of what it shows.
            func ahead(_ v: View, in vb: View, _ less: Float = 0.80) -> (simd_float4x4, Frame) {
                let k: Float = 1 / 39.3700787, ku: Float = 39.3700787, W = Float(size.0), H = Float(size.1); let at: SIMD3<Float> = vb.pos * ku
                func seenBy(_ wide: Float) -> simd_float4x4 {
                    let r: SIMD3<Float> = vb.right * (k / (tanH * wide)), up: SIMD3<Float> = vb.up * (k / (tanV * wide)), f: SIMD3<Float> = vb.forward * k
                    return simd_float4x4(columns: (SIMD4<Float>(r.x, up.x, 0, f.x), SIMD4<Float>(r.y, up.y, 0, f.y), SIMD4<Float>(r.z, up.z, 0, f.z), SIMD4<Float>(-simd_dot(r, at), -simd_dot(up, at), 0, -simd_dot(f, at)))) }
                let sx: SIMD3<Float> = v.right * (2 * tanH / W * ku), sy: SIMD3<Float> = v.up * (-2 * tanV / H * ku)
                func from(_ m: simd_float4x4) -> simd_float4x4 { let c0: SIMD4<Float> = m * SIMD4<Float>(sx, 0), c1: SIMD4<Float> = m * SIMD4<Float>(sy, 0), c2: SIMD4<Float> = m * SIMD4<Float>(v.pos * ku, 1), c3: SIMD4<Float> = m * SIMD4<Float>(v.forward * ku, 0); return simd_float4x4(columns: (c0, c1, c2, c3)) }
                let safe: simd_float4x4 = seenBy(less); return (from(seenBy(1)), Frame(from(safe), safe))
            }
            func pass(_ h: Held?, _ v: View, _ nearer: Float, _ from: Int, _ upTo: Int, _ rims: Int, _ to: Int) {
                guard let h = h, h.starts.count == 17 else { return }
                var u = scene(v, nearer); if from == 5 && softPack { u.p.x = grow * 2.5 }; say(&u); enc.setFragmentTexture(from == 5 ? h.behind : h.picture, index: 0)
                var safe: Frame? = nil; if to == 3, from != 5, Playback.keepNear, new { let x: (simd_float4x4, Frame) = ahead(v, in: vb); var m: simd_float4x4 = x.0; enc.setFragmentBytes(&m, length: MemoryLayout<simd_float4x4>.stride, index: 2); safe = x.1 }
                if let j = joining { let x: (simd_float4x4, Frame) = ahead(v, in: j.0, 0.96); joining = (j.0, x.1, x.0); var m: [simd_float4x4] = [x.0, simd_float4x4()]; let whole: Bool = joinNow >= 1; m[0].columns.3.z = whole ? (to == 1 && Playback.joinSky ? 2 : 1) : 0; skyFrame = nil; seaFrom = Playback.joinSky ? (v.forward.z + 0.004) * Float(size.1) / (2 * tanV * v.up.z) : 1e9
                    if whole, Playback.joinSky {          // (this view as it would see its sky if it were turned the way the first picture is)
                        let o: View = views[0]; let there: simd_float3x3 = simd_float3x3(columns: (j.0.right, j.0.up, j.0.forward)), here: simd_float3x3 = simd_float3x3(columns: (o.right, o.up, o.forward)); let turn: simd_float3x3 = there * here.transpose
                        let w: View = View(name: v.name, s: v.s, pos: v.pos, right: turn * v.right, up: turn * v.up, forward: turn * v.forward, front: v.front, edge: v.edge, back: v.back); m[1] = scene(w, nearer).clip; skyFrame = Frame(m[1], vp) }
                    enc.setVertexBytes(&m, length: 128, index: 3) }
                sorted(h, u, way.cull ? Frame(u.clip, vp, bend: Bend.off ? nil : Bend(u)) : nil, from, upTo, rims: rims, to: to, keep: safe)
            }
            /// Past the rim of both views: from the two pictures before them, the parts that the view behind does not hold.
            func fill(behind: Bool = false) {
                let near1: Float = nearOld ? 0.7 : 0.95 * whole1, near2: Float = nearOld ? 0.6 : 0.81 * whole1          // (as near as they are, all but a little: with 0.7 and 0.6 the frame's right edge was smeared and moved as if it stood a third further off)
                guard new, !noFill, let pf = quick[Playback.fillKey + (way.depth16 ? 1 : 0)], let pc = quick[Playback.fillKey + 2 + (way.depth16 ? 1 : 0)], let pk = quick[Playback.fillKey + 4 + (way.depth16 ? 1 : 0)] else { return }
                let off: Float = simd_dot(lastPlace - va.pos, va.right); if abs(off) < 0.25 && abs(yawOffNow) < 0.03 { return }
                // the view behind as a camera (inches): inside its frame is what it shows
                let k: Float = 1 / 39.3700787; let r: SIMD3<Float> = va.right * (k / tanH * 1.02), up: SIMD3<Float> = va.up * (k / tanV * 1.02), f: SIMD3<Float> = va.forward * k; let at: SIMD3<Float> = va.pos * 39.3700787
                let seenBy = simd_float4x4(columns: (SIMD4<Float>(r.x, up.x, 0, f.x), SIMD4<Float>(r.y, up.y, 0, f.y), SIMD4<Float>(r.z, up.z, 0, f.z), SIMD4<Float>(-simd_dot(r, at), -simd_dot(up, at), 0, -simd_dot(f, at))))
                for (n, j) in [a - 1, a - 2].enumerated() where j >= 0 {
                    lock.lock(); let held1: Held? = held[views[j].name]; lock.unlock(); guard let h = held1, h.starts.count == 17 else { continue }
                    let v: View = views[j]; var u: U = scene(v, n == 0 ? near1 : near2); say(&u); var mine = SIMD2<Float>(behind ? 0.5 - 0.1 * Float(n) : (n == 0 ? 0.9 : 0.8), behind ? 0.004 : 0.07); enc.setFragmentBytes(&mine, length: 8, index: 2)
                    enc.setFragmentTexture(behind ? h.behind : h.picture, index: 0); enc.setVertexBuffer(h.pieces, offset: 0, index: 0); let shown = Frame(u.clip, vp, bend: Bend.off ? nil : Bend(u))
                    let W = Float(size.0), H = Float(size.1); let ku: Float = 39.3700787; let sx: SIMD3<Float> = v.right * (2 * tanH / W * ku), sy: SIMD3<Float> = v.up * (-2 * tanV / H * ku)
                    let c0: SIMD4<Float> = seenBy * SIMD4<Float>(sx, 0), c1: SIMD4<Float> = seenBy * SIMD4<Float>(sy, 0), c2: SIMD4<Float> = seenBy * SIMD4<Float>(v.pos * ku, 1), c3: SIMD4<Float> = seenBy * SIMD4<Float>(v.forward * ku, 0)
                    var toFrame = simd_float4x4(columns: (c0, c1, c2, c3)); let inside = Frame(toFrame, seenBy); enc.setVertexBytes(&toFrame, length: MemoryLayout<simd_float4x4>.stride, index: 3)
                    for cut in (behind ? 2..<3 : 0..<2) {
                        var bound = false
                        for g in (cut == 0 ? [0, 1, 2, 3, 4, 5] : (cut == 1 ? [6, 7, 8, 9, 12, 13, 14, 15] : [10, 11])) { for i in h.starts[g]..<h.starts[g + 1] {
                            let q: Part = h.parts[i]; if q.h1 < 0.02 || !shown.shows(q) || inside.holds(q) { continue }
                            if !bound { bound = true; enc.setRenderPipelineState(cut == 0 ? pf : (cut == 1 ? pc : pk)) }
                            pieces(q.first, q.count)
                        } }
                    }
                }
            }
            /// A whole view of a soft pack: what it sees, what lies behind that where it sees nothing (into the colour alone, not into the depth), then the soft edges.
            // (guess: what lies behind leaves its depth too, a tenth further off than it is, so that edges and fills still go over it. Without, one pixel in twenty was sky for the smear and for the moved frame, and stayed behind as a crumb among leaves that ran)
            func whole(_ h: Held?, _ v: View, _ nearer: Float, _ rims: Int, _ to: Int, behind: Bool, rimsAt: Float? = nil, wet: Bool = false, guess: Bool = false) {
                pass(h, v, nearer, 0, 4, rims, to); if let r = rimsAt { pass(h, v, r, 0, 4, 1, to) }
                if behind { if !guess { enc.setDepthStencilState(depthLook) }; pass(h, v, guess ? nearer * 0.9 : nearer, 5, 5, 2, to == 0 || to == 3 ? 2 : to); enc.setDepthStencilState(dw) }
                if wet, h != nil { seaInto(to) }
                pass(h, v, nearer, 6, 7, rims, to); if let r = rimsAt { pass(h, v, r, 6, 7, 1, to) }
            }
            /// The live sea laid into one view's colour before the two are mixed and before its leaves' soft edges come over it (25 December: over the mix, a pixel where one view has a leaf and the other the sea kept the picture's dark water).
            func seaInto(_ to: Int) {
                guard let s = seaSheet, let look = depthLook, let p = pipe("ws_vert", to == 1 ? "ws_other" : "ws_frag", format) else { return }
                s.lay(enc, p, look, vp: vp, axes: Playback.axes(vp, Float(target.width), Float(target.height)), eye: lastPlace, clock: clock, live: seaIn, cloud: gust.y > 1.5 ? gust.w : 0, nearer: 1.22); enc.setDepthStencilState(dw)
            }
            /// Of a view's things: runs of its pieces that the frame can show and that `wish` asks for, with the pipelines from `key` on.
            func runs(_ h: Held, _ u: U, _ key: Int, _ kinds: [Int], _ wish: (Part) -> Bool) {
                let shown = Frame(u.clip, vp, bend: Bend.off ? nil : Bend(u)); enc.setVertexBuffer(h.pieces, offset: 0, index: 0); enc.setFragmentTexture(h.picture, index: 0)
                for kind in kinds { for rim in 0..<2 {
                    let g: Int = kind * 2 + rim, lo: Int = h.starts[g], hi: Int = h.starts[g + 1]; if lo == hi { continue }; guard let p = quick[key + g] else { continue }; var bound = false, run = -1, runEnd = 0
                    func send() { if run < 0 { return }; if !bound { bound = true; enc.setRenderPipelineState(p) }; pieces(run, runEnd - run) }
                    for k in lo..<hi { let q: Part = h.parts[k]; if !wish(q) || !shown.shows(q) { continue }; if run >= 0 && q.first == runEnd { runEnd += q.count; continue }; send(); run = q.first; runEnd = q.first + q.count }
                    send()
                } }
            }
            /// What this view has clearly nearer (a ninth) than the depth in the tile says the other one has: that one gives way there. On the sea's side of the road, where one looks past the things into the distance.
            func nearerCounts(_ h: Held?, _ v: View, _ much: Float, aheadGivesWay: Bool, _ state: MTLDepthStencilState?) {
                guard Playback.nearer1, much > 0.02, let h = h, h.starts.count == 17, let look = state else { return }
                var u: U = scene(v, 0.89); say(&u); var m = SIMD2<Float>(much, aheadGivesWay ? 1 : 0); enc.setFragmentBytes(&m, length: 8, index: 2); enc.setDepthStencilState(look); let right: Float = Float(size.0) * 0.04
                runs(h, u, Playback.nearKey, [0, 1, 3, 4, 6, 7]) { (q: Part) -> Bool in return q.h1 > 0.012 && q.x0 < right }; enc.setDepthStencilState(dw)
            }
            /// What the view before the two and the one after them see for certain, more than some 22 m away, where both of these only guess: the nearer things first.
            /// Whether any of a block lies above that picture's horizon: what lies below it pt_not throws away in every pixel, after the chip has read and worked it out (29 December: road, sand and verge of two pictures more in every drawn frame, for nothing). -third-all: as before
            func aboveSea(_ u: U) -> (Part) -> Bool {
                if Playback.thirdAll { return { (_: Part) -> Bool in return true } }
                let kx: Float = 2 * u.size.z / u.size.x, ky: Float = 2 * u.size.w / u.size.y, z0: Float = u.forward.z, zx: Float = u.right.z * kx, zy: Float = u.up.z * ky, spare: Float = 24          // (points of the picture: what the wind and the pieces' growing may add)
                return { (q: Part) -> Bool in return z0 + max(zx * q.x0, zx * q.x1) + abs(zx) * spare - min(zy * (q.y0 - spare), zy * (q.y1 + spare)) >= -0.0012 }
            }
            func askThirds() {
                guard Playback.thirds, let always = depthFar else { return }
                var asked: [(Held, U, ThirdLean?)] = []; for j in [a - 1, b + 1] where j >= 0 && j < views.count && j != a && j != b { lock.lock(); let h1: Held? = held[views[j].name]; lock.unlock(); if let h = h1, h.starts.count == 17 { asked.append((h, scene(views[j], 1), leanThird(j, a, b))) } }; leanThird(ahead: a, b)
                enc.setDepthStencilState(always)
                for (band, (lo, hi)) in ThirdLean.bands.enumerated() { for (h, u0, thin) in asked { var u: U = u0; say(&u)
                    if let t = thin {          // (only what neither of the two sees)
                        enc.setVertexBuffer(t.pieces, offset: 0, index: 0); enc.setFragmentTexture(h.picture, index: 0)
                        for (n, g) in ThirdLean.groups.enumerated() { let r: (Int, Int) = t.runs[band * 8 + n]; if r.1 > 0, let p = quick[Playback.thirdKey + g] { enc.setRenderPipelineState(p); pieces(r.0, r.1) } }
                        continue
                    }
                    let over: (Part) -> Bool = aboveSea(u0); runs(h, u, Playback.thirdKey, [0, 1, 3, 4]) { (q: Part) -> Bool in return q.h1 > lo && q.h1 <= hi && over(q) } } }
                if laid, let s = seaSheet, let p = pipe("ws_vert", "ws_guess", format) { s.lay(enc, p, always, vp: vp, axes: Playback.axes(vp, Float(target.width), Float(target.height)), eye: lastPlace, clock: clock, live: seaIn, cloud: gust.y > 1.5 ? gust.w : 0, nearer: 1.22) }
                enc.setDepthStencilState(dw)
            }
            if let n = next, let x = depthFar, farthest(format) != nil { _ = x; joining = (n.0, Frame(vp, vp), vp) }
            if softPack && new {
                if one && w <= 0.0005 { whole1 = 0.9; whole(ha, va, 1, 0, 0, behind: true, rimsAt: 0.8036); whole(hb, vb, 0.9, 2, 1, behind: true) }
                else if one && w >= 0.9995 {
                    // (the view ahead 12 % before the view behind, as ever; but it is the one that is shown, so it stands where it is and the other 12 % behind. Until 25 December, 21:30 it was the other way about, and whatever the frame showed after 45 % of the way
                    // was smeared, and moved in every second frame, as if it were 12 % nearer than it is. The same tests, the same picture. -near-old: as before)
                    if nearOld { whole(hb, vb, 1.12, 0, 1, behind: true); whole(ha, va, 1, 2, 0, behind: true); whole(hb, vb, 1.12, 1, 1, behind: false) }
                    else { whole1 = 1 / 1.12; seaNear = 1.22 / 1.12; whole(hb, vb, 1, 0, 1, behind: true); whole(ha, va, whole1, 2, 0, behind: true); whole(hb, vb, 1, 1, 1, behind: false) }
                }
                else if Playback.handOver, !way.depth16, ha != nil, hb != nil, let f = farthest(format), let far = depthFar {
                    // (Andrew, 25 December: trees and plants blink at speed. Both views shared one depth: a leaf of the one before the sky of the other hid that sky, so it stood there whole however little its view counted, and was gone in one
                    // frame as the pair changed: at 300 km/h 28 times a second. Now each view is drawn by itself, whole, the depth emptied between them, and the one goes over into the other. -hand-hard: as before)
                    let wet: Bool = laid && Playback.seaApart; seaDone = wet; whole(hb, vb, 1, 2, 1, behind: true, wet: wet); let ramp: (Float) -> Float = { (x: Float) -> Float in let q: Float = max(0, min(1, x)); return q * q * (3 - 2 * q) }
                    if next == nil { nearerCounts(ha, va, 1 - ramp((w - 0.7) / 0.3), aheadGivesWay: true, depthLook) }
                    enc.setRenderPipelineState(f); enc.setDepthStencilState(far); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); enc.setDepthStencilState(dw)
                    whole(ha, va, 1, 2, 3, behind: true, wet: wet, guess: !nearOld)
                    if next == nil { let much: Float = ramp(w / 0.3); nearerCounts(hb, vb, much, aheadGivesWay: false, much > 0.5 ? dw : depthLook); askThirds() }
                }
                else { whole(ha, va, 1, 2, 0, behind: true); whole(hb, vb, 1.12, 2, 1, behind: true) }
                fill()          // (what lies behind is only a guess there: it gives way)
            } else if softPack {
                // (the first frames, until the new shaders are made: cut out at the half)
                pass(ha, va, 1, 0, 4, 2, 0); pass(ha, va, 1, 6, 7, 2, 0); pass(hb, vb, 1.12, 0, 4, 2, 1); pass(hb, vb, 1.12, 6, 7, 2, 1); pass(hb, vb, 1.12, 5, 5, 2, 1); pass(ha, va, 1, 5, 5, 2, 2)
            } else if one && w <= 0.0005 {
                // The view behind alone; the one ahead only where it shows nothing: there it is put behind in the depth test (its rim, whose
                // trust falls off, a step further back, so that the other still comes in there as it does in the mix).
                pass(ha, va, 1, 0, 4, 0, 0); pass(ha, va, 0.8036, 0, 4, 1, 0)
                pass(hb, vb, 0.9, 0, 4, 2, 1); fill(); pass(hb, vb, 0.9, 5, 5, 2, 1); pass(ha, va, 0.8036, 5, 5, 2, 2)
            } else if one && w >= 0.9995 {
                // The view ahead alone, all but its rim, first; the one behind only where that shows nothing, or where it shows something clearly nearer itself
                pass(hb, vb, 1.12, 0, 4, 0, 1); pass(ha, va, 1, 0, 4, 2, 0)
                pass(hb, vb, 1.12, 0, 4, 1, 1); fill(); pass(hb, vb, 1.12, 5, 5, 2, 1); pass(ha, va, 1, 5, 5, 2, 2)
            } else {
                pass(ha, va, 1, 0, 4, 2, 0); pass(hb, vb, 1.12, 0, 4, 2, 1); fill(); pass(hb, vb, 1.12, 5, 5, 2, 1); pass(ha, va, 1, 5, 5, 2, 2)
            }
            fill(behind: true)
            if let n = next, joining != nil {
                joining = nil; let to: (simd_float4x4, SIMD3<Float>) = thither(n.0); var u = scene(views[0], 1, by: to.0); u.eye = SIMD4<Float>(to.1, eyeNow.w); let lift: Float = 0.002; u.p.y -= lift; u.clip.columns.0.z -= lift * u.clip.columns.0.w; u.clip.columns.1.z -= lift * u.clip.columns.1.w; u.clip.columns.2.z -= lift * u.clip.columns.2.w; u.clip.columns.3.z -= lift * u.clip.columns.3.w
                enc.setDepthStencilState(dw); say(&u); var much: Float = joinNow; enc.setFragmentBytes(&much, length: 4, index: 2); enc.setFragmentTexture(n.1.picture, index: 0); let shown = Frame(u.clip, to.0, bend: Bend.off ? nil : Bend(u))
                sortedRuns(n.1, shown, 0, 4, rims: 2, to: 0, own: Playback.nextKey, nil); enc.setFragmentTexture(n.1.behind, index: 0); sortedRuns(n.1, shown, 5, 5, rims: 2, to: 0, own: Playback.nextKey, nil); enc.setFragmentTexture(n.1.picture, index: 0); sortedRuns(n.1, shown, 6, 7, rims: 2, to: 0, own: Playback.nextKey, nil)
                // (left of the shelter, from 25 m before the line on, one looks past it on to sand and sea that the first picture never saw: dark green blocks hung there, its guess. There is the live shore itself. -no-join-shore: as before)
                if laid, seaDone, Playback.joinSea, joinNow >= 1, !LaunchArgs.all.contains("-no-join-shore"), let far = depthFar { seaBeyond(n.0, "ws_guess", far) }
                if laid, seaDone, Playback.joinSea { seaBeyond(n.0, "ws_frag"); seaBeyond(n.0, "ws_other") }
            }
        }
        // (with one: what is left of the other view under a certain surface goes to nothing over the last tenth, so that leaving it out is no step)
        func soft(_ x: Float) -> Float { let q: Float = max(0, min(1, x)); return q * q * (3 - 2 * q) }
        let rest: Float = 0.03; var m = SIMD4<Float>(w, !shot && open <= 0 ? -rest : rest, rest, rest)
        if one { m.y = rest * (1 - soft((w - 0.9) * 10)); m.z = rest * soft(w * 10) }
        let newMix: MTLRenderPipelineState? = new ? quick[Playback.fastKey(6, false, 0, way.depth16)] : nil
        if !shot {
        enc.setDepthStencilState(dn); enc.setRenderPipelineState((ringNow != nil ? pipe("pb_full", "rg_mix", format) : nil) ?? newMix ?? oldMix); enc.setFragmentBytes(&m, length: 16, index: 1)
        if ringNow != nil { var ways: [SIMD4<Float>] = Playback.axes(vp, Float(target.width), Float(target.height)); enc.setFragmentBytes(&ways, length: 48, index: 2) }
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        if laid, seaDone, Playback.seaTwice, Playback.joinSea, let n = next { seaBeyond(n.0, "ws_over") }
        if laid, !seaDone || Playback.seaTwice, let s = seaSheet, let look = depthLook, let p = pipe("ws_vert", seaDone ? "ws_over" : "ws_frag", format) { s.lay(enc, p, look, vp: vp, axes: Playback.axes(vp, Float(target.width), Float(target.height)), eye: lastPlace, clock: clock, live: seaIn, cloud: gust.y > 1.5 ? gust.w : 0, nearer: next == nil ? seaNear : seaNear * 0.9) }
        }
        if shot || open > 0 {
            if !shot {
            // (the street's grain goes into the scenery's own picture, before the shutter: 27 December, the box. Its long filter, sixteen looks at two maps in every pixel, was the dearest thing in the frame, 3.5 of 14 ms, and was worked out anew for every moved frame too; now those
            // take it along with the road it lies on. It is drawn out by the shutter already, the smear goes the same way over it. -road-late: as before)
            if small, !Playback.roadLate { layAsphalt(enc, vp, format, open: open > 1e-4 ? open : 0, early: true); roadIn = true }
            if over != nil, let life = Playback.amid { Playback.joining = true; life(enc, vp); Playback.joining = false; Playback.amidDone = true }          // (birds and leaves stand in the scenery's depth)
            enc.endEncoding()
            if key, let t = strip, t.0 < t.1 - 1 { return true }
            let cbS: MTLCommandBuffer = key ? (stripEnd ?? cb) : cb          // (the last strip's frame draws it, the next one smears it)
            if small, !hush, let sc = sceneColour, let sz = sceneDepth {
                let mb: MB = smearSays(vp, target, open, dullRoad(w), ground: carNow.0.z); if halves, carries { nearNow = nearRoom(sc) }; if !smear(cbS, from: sc, sz, used: rateSize, rate, mb, near: nearNow?.0) { return false }
            }
            if halves, carries, let sc = sceneColour, let sz = sceneDepth { let made: Bool = nearNow != nil; if nearNow == nil { nearNow = nearRoom(sc) }; if let n = nearNow, !nearFor(cbS, n, sz, sc, rateSize, rate, smearSays(vp, target, 0, 0, ground: carNow.0.z), full: !made) { nearNow = nil } }
            if key {
                guard halves, let c = sceneColour, let z = sceneDepth else { return false }
                let made = Drawn(colour: c, depth: z, used: rateSize, rate: rate, vp: vp, eye: lastPlace, shot: false, dull: dullRoad(w), at: CACurrentMediaTime(), road: roadIn, soft: small && !hush ? smearColour : nil, near: nearNow?.0, quarter: nearNow?.1); if strip != nil { sliceDone = made } else { drawnLast = made }; keysMade += 1; return true
            }
            rp.colorAttachments[0].texture = target; rp.colorAttachments[0].loadAction = .dontCare; rp.depthAttachment.texture = depth; rp.depthAttachment.loadAction = .clear; rp.depthAttachment.storeAction = .dontCare          // (cleared: there is no scenery's depth in it for the car to fail against)
            let r2: MTLRenderPassDescriptor = MTLRenderPassDescriptor(); r2.colorAttachments[0] = rp.colorAttachments[0]; r2.colorAttachments[1] = rp.colorAttachments[1]; r2.depthAttachment = rp.depthAttachment          // (without the meter's marks: those are the first pass's)
            PassClock.mark(cb, r2, "car, own picture"); guard let e2 = cb.makeRenderCommandEncoder(descriptor: r2) else { return false }
            enc = e2; enc.label = "shutter, car, instruments"; enc.setCullMode(.none); enc.setFragmentSamplerState(sm, index: 0)
            }
            let scenery: MTLTexture? = shot ? shotColour : sceneColour, laidFrom: MTLTexture? = hush ? (moved == nil ? scenery : was!.colour) : smearColour, dullNow: Float = moved != nil ? was!.dull : (shot ? shotDull : dullRoad(w))
            if let (v0, from) = carrySays, let pf = carryPipe, let h = was, let guide = guideTex {
                var v: SMV = v0, mb: MB = smearSays(vp, target, 0, h.dull, ground: carNow.0.z), q: SMU = smearPlace(h.used, from, target, h.rate, sharpen: false, fine: 0)
                enc.setDepthStencilState(dn); enc.setRenderPipelineState(pf); enc.setFragmentBytes(&mb, length: MemoryLayout<MB>.stride, index: 1); enc.setFragmentBytes(&q, length: MemoryLayout<SMU>.stride, index: 2); sayRate(enc, h.rate); enc.setFragmentBytes(&v, length: MemoryLayout<SMV>.stride, index: 5)
                enc.setFragmentTexture(from, index: 0); enc.setFragmentTexture(h.near, index: 1); enc.setFragmentTexture(guide, index: 2); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); if lastOne { framesBlurred += 1 }
            } else if small, let pf = pipe("pb_full", "sm_lay", format), let from = laidFrom {
                let used: (Int, Int) = moved != nil ? was!.used : (shot ? shotSize : rateSize); var mb: MB = smearSays(vp, target, 0, dullNow, ground: carNow.0.z), q: SMU = smearPlace(used, from, target, layRate, sharpen: hush, fine: 1 - (open - 0.02) / 0.06)
                enc.setDepthStencilState(dn); enc.setRenderPipelineState(pf); enc.setFragmentBytes(&mb, length: MemoryLayout<MB>.stride, index: 1); enc.setFragmentBytes(&q, length: MemoryLayout<SMU>.stride, index: 2); sayRate(enc, layRate)
                enc.setFragmentTexture(from, index: 0); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); if lastOne { framesBlurred += 1 }
            } else if let pf = (shot && open <= 0 && way.plain ? pipe("pb_full", "pb_lay", format) : nil) ?? pipe("pb_full", "pb_blur", format) {
                var mb: MB = smearSays(vp, target, open, dullNow, ground: carNow.0.z)
                enc.setDepthStencilState(dn); enc.setRenderPipelineState(pf); enc.setFragmentBytes(&mb, length: MemoryLayout<MB>.stride, index: 1)
                enc.setFragmentTexture(scenery, index: 0); enc.setFragmentTexture(shot ? shotDepth : sceneDepth, index: 1); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); if lastOne { framesBlurred += 1 }
            }
            if moved != nil, !was!.shot { Playback.amidDone = true }          // (birds are in the scenery that was moved)
            else if shot, over != nil, let life = Playback.amid { Playback.joining = true; life(enc, vp); Playback.joining = false; Playback.amidDone = true }
            if halves, moved == nil {          // (kept for the next frame)
                if shot, let c = shotColour, let z = shotDepth { drawnLast = Drawn(colour: c, depth: z, used: shotSize, rate: nil, vp: drawnBy ?? vp, eye: lastPlace, shot: true, dull: shotDull, at: CACurrentMediaTime(), road: roadIn, soft: small && !hush ? smearColour : nil, led: drawnBy != nil) }
                else if !shot, let c = sceneColour, let z = sceneDepth { drawnLast = Drawn(colour: c, depth: z, used: rateSize, rate: rate, vp: vp, eye: lastPlace, shot: false, dull: dullRoad(w), at: CACurrentMediaTime(), road: roadIn, soft: small && !hush ? smearColour : nil, near: nearNow?.0, quarter: nearNow?.1) }
            }
        }
        // the car: the picture taken at the place behind, then the one ahead over it as the camera comes to it; first what their shadows leave of the road's light
        // (seen from another side than behind, the pictures taken round the car take over: encodeTurn; its rear pictures come down to one, then go)
        // (Andrew's picture of 24 December, 17:09: the car standing, seen from the side, had no shadow. The all-round pictures lie over one another up to a third nearer than they
        // are, and the road hid the shadow from the depth test. While driving the shutter's pass had emptied the depth. So: here too, once birds and leaves are in it)
        var livedIn: Bool = shot || open > 0
        if !shot, open <= 0, ringNow != nil, let f = farthest(format) {
            if over != nil, let life = Playback.amid { Playback.joining = true; life(enc, vp); Playback.joining = false; Playback.amidDone = true }
            livedIn = true; enc.setRenderPipelineState(f); enc.setDepthStencilState(depthFar); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        }
        swayShade(enc, vp, format)
        if !(moved != nil ? was!.road : roadIn) { layAsphalt(enc, vp, format, open: open > 1e-4 ? open : 0) }
        // (what sliding tyres leave: Smoke.swift. The marks on the road, the car's shadow over them, the smoke the car hides, the car, the smoke before it)
        let traces: TyreTraces? = target.pixelFormat == .bgra8Unorm && !Playback.bare ? TyreTraces.shared : nil; traces?.road(enc, vp: vp, eye: lastPlace, deep: deep)
        if let st = stood, let c = thrown, let cs = carShadow { cs.lay(enc, c, st, vp: vp, eye: lastPlace, format: format, deep: deep, sampler: sm) }
        if let t = traces, t.smoke.count > 0 { t.air(enc, vp: vp, eye: lastPlace, car: carNow.0, yaw: carNow.1, sun: carShadow?.sun ?? SIMD3<Float>(0, 0, 1), front: false, deep: deep, light: sunThere(carNow.0)) }
        if solidNow { laySolid(enc, target) }
        let rear: Float = turnNow.map { rearShare($0) } ?? 1
        if !solidNow, rear > 0, let (ca, cb2, cPlain) = carPair, let ps = pipe("pb_vert", "pbs_frag", format, blend: 2), let pc = stiffCar ? pipe("pb_vert", "pbc_frag", format, blend: 1) : pipe("pk_vert", "pk_frag", format, blend: 1) {
            lock.lock(); let two: [(CarView, Held?, Float)] = [(cars[ca], held[cars[ca].view.name], cPlain), (cars[cb2], held[cars[cb2].view.name], cPlain)]; lock.unlock()
            let ct: Float = cPlain < 0.5 ? cPlain * rear : 1 - (1 - cPlain) * rear
            let cut: Bool = carMesh && two[0].1?.mesh != nil && two[1].1?.mesh != nil
            for pass in (thrown != nil ? 1 : 0)..<2 {
                if pass == 1 && cut { drawSurfaces(enc, two, ct, vp: vp, carNow, format, target, dw, dn) { v, z in uniforms(v, vp: vp, from: z, over: 0.1) }; continue }
                enc.setRenderPipelineState(pass == 0 ? ps : pc); enc.setDepthStencilState(pass == 0 ? dn : dw)
                for (k, c) in two.enumerated() {
                    guard let h = c.1 else { continue }
                    var u = uniforms(c.0.view, vp: vp * move(c.0, carNow, lean: pass == 1), from: k == 0 ? 0.1 : 0.0, over: 0.1)
                    u.q = SIMD4<Float>(pass == 0 ? (k == 0 ? 1 - ct : ct) : (k == 0 ? 1 : ct), carCrop.x, carCrop.y, 0); u.right.w = 1 / max(carCrop.z, 1e-4); u.up.w = 1 / max(carCrop.w, 1e-4); if pass == 0 { u.p.x = 0 }          // (its shadow multiplies: pieces must not lie over one another)
                    enc.setVertexBuffer(h.pieces, offset: 0, index: 0); say(&u)
                    if pass == 1, !stiffCar {
                        var ku: KU = alive(c.0, vp: vp, now: carNow); enc.setVertexBytes(&ku, length: MemoryLayout<KU>.stride, index: 2); enc.setFragmentBytes(&ku, length: MemoryLayout<KU>.stride, index: 2)
                        if k == 0, let under = pipe("pu_vert", "pu_frag", format, blend: 1) {
                            enc.setFragmentTexture(h.picture, index: 0); enc.setRenderPipelineState(under); enc.setDepthStencilState(dn); pieces(0, h.front)
                            enc.setRenderPipelineState(pc); enc.setDepthStencilState(dw)
                        }
                    }
                    enc.setFragmentTexture(pass == 0 ? h.behind : h.picture, index: 0); if pass == 0 { pieces(h.front, h.back) } else { pieces(0, h.front) }
                }
            }
        }
        if !solidNow, turnNow != nil { encodeTurn(enc, vp: vp, carNow: carNow, format: format) }
        if let t = traces, t.smoke.count > 0 { t.air(enc, vp: vp, eye: lastPlace, car: carNow.0, yaw: carNow.1, sun: carShadow?.sun ?? SIMD3<Float>(0, 0, 1), front: true, deep: deep, light: sunThere(carNow.0)) }
        if !livedIn, over != nil, let life = Playback.amid { Playback.joining = true; life(enc, vp); Playback.joining = false; Playback.amidDone = true }
        if Playback.look > 0, let p = pipe("pb_full", "lk_frag", format) {          // (scenery and car together, before the instruments)
            var much = SIMD4<Float>(Playback.look, 0, 0, 0); enc.setRenderPipelineState(p); enc.setDepthStencilState(dn); enc.setFragmentBytes(&much, length: 16, index: 1); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        }
        if let more = over, let f = farthest(format) {
            // the rest of the frame in the same pass: the depth is put back to the farthest first, as a pass of its own would have it
            enc.setRenderPipelineState(f); enc.setDepthStencilState(depthFar); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
            Playback.joining = true; more(enc); Playback.joining = false
        }
        if let m = meter { enc.updateFence(m.fence, after: .fragment) }
        enc.endEncoding()
        if stamp >= 0, let m = meter { m.end(cb, stamp, way: wayNow) }
        if wayNow >= 0, lastOne {
            let which: Int = wayNow
            cb.addCompletedHandler { [weak self] c in
                let ms: Double = (c.gpuEndTime - c.gpuStartTime) * 1000; guard let me = self, ms > 0, ms < 200 else { return }
                me.lock.lock(); if which < me.tallies.count { me.tallies[which].add(ms) }; me.lock.unlock()
            }
        }
        return true
    }
    // ---- Every second frame the scenery of the frame before, moved to where the camera is now (sm_smear, SMV). -full-rate: drawn anew for every frame, as before
    struct SMV { var a = SIMD4<Float>(0, 0, 0, 0), b = SIMD4<Float>(0, 0, 0, 0), c = SIMD4<Float>(0, 0, 0, 0), t = SIMD4<Float>(0, 0, 0, 0) }
    private struct Drawn { let colour: MTLTexture, depth: MTLTexture; let used: (Int, Int); let rate: RoadRate.Step?; let vp: simd_float4x4; let eye: SIMD3<Float>; let shot: Bool; let dull: Float; var at: Double; var road: Bool = false; var soft: MTLTexture? = nil; var led: Bool = false; var count: Int = 0; var near: MTLTexture? = nil, quarter: MTLTexture? = nil }          // (soft: smeared; led: drawn beyond the screen's edges; count: frames moved out of it so far)
    private static let noCarry: Bool = LaunchArgs.all.contains("-no-carry"), carryAlways: Bool = LaunchArgs.all.contains("-carry") || Playback.box, holdMost: Int = { let a: [String] = LaunchArgs.all; if let k = a.lastIndex(of: "-hold"), k + 1 < a.count, let x = Int(a[k + 1]) { return max(2, min(6, x)) }; return 2 }()
    private var guideTex: MTLTexture?, carried = 0
    /// Carrying rests when the frames come late: after 40 to 80 seconds of it the chip can take its clock down to where every second frame is late, and stays there, 80 frames a second to the end of the drive (28 December, 03:40, in long
    /// drives; the tests of 42 seconds had ended before). Then the frames are drawn the usual way for 2 seconds, twice as long each time it comes back within a minute, a minute at most.
    private var carryAt: Double = 0, carryLate: Double = 0, carryRest: Double = 0, carryRestFor: Double = 2, carryRests = 0
    /// 28 December, 05:25: half an hour on the wire without a stop, and at heat 2 the chip, whose clock iOS then holds down, gave 102 frames a second instead of 120. There the cheaper way belongs: so the usual one as long as it is on time, and
    /// carrying once some 5 of 100 frames have come late over the last seconds, for as long as that is on time (at most ten minutes, then the usual way is asked again). -carry: always; -no-carry: never.
    /// The box, the usual way since 29 December: a frame of 60 of a hundred of the screen's width and height (App.swift), given its fine contrast back (scaleCrisp), and the scenery drawn anew for every second frame only (every fourth, -hold 4: less work still, 1.5 ms, but 97 to 120 frames a second; every second: 120 from half a minute on. Run 20261229-083535). -no-box: the full frame, carried along only when frames come late.
    static let box: Bool = !LaunchArgs.all.contains("-no-box") && !LaunchArgs.all.contains("-no-carry")
    /// The brake counts the frames of whole seconds: with four frames out of one drawn one the calls come unevenly (a drawn frame is longer), and the old brake, which looked at single gaps, held although 118 to 120 frames a second were shown (29 December, 00:50).
    private var carrySecond: Double = 0, carryFrames = 0, carryPoor = 0
    private func carryBrakes(_ now: Double) -> Bool {
        carryFrames += 1; let gone: Double = now - carrySecond; if gone < 1 { return false }
        let rate: Double = Double(carryFrames) / gone, whole: Bool = gone < 1.5; carrySecond = now; carryFrames = 0; if !whole { carryPoor = 0; return false }
        carryPoor = rate < 106 ? carryPoor + 1 : 0; if carryPoor >= 3 { carryPoor = 0; return true }
        return false
    }
    private static let noBrake: Bool = LaunchArgs.all.contains("-no-brake") || (box && !LaunchArgs.all.contains("-brake"))          // (the box, 29 December: the rests are dearer than carrying on, and brought the very clock they were to save it from: 81 frames a second with, 120 without)          // (the test of 29 December, 01:10: does a lighter frame still fall into the low clock?)
    private var carryOn = false, carrySlow: Double = 0, carryOnAt: Double = 0, carryTurns = 0
    private func carryResting() -> Bool {
        let now: Double = CACurrentMediaTime(), dt: Double = now - carryAt; carryAt = now
        if dt < 0.1 { let late: Double = dt > 0.0115 ? 1 : 0; carryLate += (late - carryLate) * 0.08; carrySlow += (late - carrySlow) * 0.0025 }
        if now < carryRest { carryLate = 0; return true }
        if !Playback.carryAlways {
            if !carryOn { if carrySlow > 0.05, speed > 3, shotsNow.isEmpty { carryOn = true; carryOnAt = now; carryLate = 0; carrySlow = 0; carryTurns += 1; NSLog("CELLS carry on (%d)", carryTurns) } else { return true } }
            else if now - carryOnAt > 600 { carryOn = false; carrySlow = 0; return true }
        }
        let brakes: Bool = Playback.box ? carryBrakes(now) : carryLate > 0.28
        if brakes, !Playback.noBrake { carryRestFor = now - carryRest < 60 ? min(60, carryRestFor * 2) : 2; carryRest = now + carryRestFor; carryLate = 0; carryRests += 1; NSLog("CELLS carry rests %.0f s (%d)", carryRestFor, carryRests); return true }
        return false
    }
    // (28 December, 01:30, the box: the chip takes its clock down until it is busy all the time, and then the one dear frame in four came late: 80 frames a second at 45 km/h. Now the scenery is not drawn in the frame that shows it: the last frame moved out of the old picture is
    // finished and handed to the screen, then the new scenery is drawn, for where the camera will be one frame later, with two frames' time to do it in. -key-ahead: tried, worse: 74 to 89 frames a second, for the chip's clock goes by the frames that are shown)
    private static let keyAhead: Bool = LaunchArgs.all.contains("-key-ahead") && LaunchArgs.all.contains("-carry")
    private struct Key { let target: MTLTexture; let vp: simd_float4x4; let car: (SIMD3<Float>, Float, Float, Float); let over: ((MTLRenderCommandEncoder) -> Void)? }
    private var keyWanted: Key? = nil, keysMade = 0, sceneColour2: MTLTexture?, sceneDepth2: MTLTexture?, smearColour2: MTLTexture?, keyGpu: Double = 0, keyGpuApp: Double = 0
    /// The time of the sceneries drawn between two frames since it was last asked for (seconds): it belongs to the frames.
    func takeKeyGpu() -> Double { lock.lock(); defer { keyGpuApp = 0; lock.unlock() }; return keyGpuApp }
    // ---- The scenery in strips (28 December, 02:30, the box). The chip's clock goes by the frames that are shown, so every frame must cost alike. The new scenery is said all at once, for where the camera will be when it is first shown, but into the command buffers of the next
    // frames: its left half into the next one, its right half into the one after, its smear into the third, whose own work then begins with it. Each frame: a strip, and the old picture carried along. Only with -spread: 97 to 120 frames a second, and the strips cost what they save
    private static let spreads: Bool = LaunchArgs.all.contains("-spread") && LaunchArgs.all.contains("-carry") && !LaunchArgs.all.contains("-key-ahead"), strips: Int = { let a: [String] = LaunchArgs.all; if let k = a.lastIndex(of: "-strips"), k + 1 < a.count, let x = Int(a[k + 1]) { return max(1, min(4, x)) }; return 2 }()
    private var slices: [MTLCommandBuffer] = [], sliceDone: Drawn?, strip: (Int, Int)?, stripEnd: MTLCommandBuffer?, planned = 0, notPlanned = 0, from: Key?
    private var wentAt: Double = 0, wentYaw: Float = 0, wentPlace = SIMD3<Float>(0, 0, 0), goesTurn: Float = 0, goesStep = SIMD3<Float>(0, 0, 0)
    /// The buffer that the next frame's work goes into, when a strip lies in it already.
    func sliceBuffer() -> MTLCommandBuffer? { return slices.first }
    /// How the camera goes from frame to frame (metres, radians about the upright).
    private func goesOn(_ vp: simd_float4x4) {
        let now: Double = CACurrentMediaTime(), yaw: Float = atan2(vp.columns.1.w, vp.columns.0.w), d: Float = yaw - wentYaw, turn: Float = atan2(sin(d), cos(d)), step: SIMD3<Float> = lastPlace - wentPlace, gone: Double = now - wentAt; wentAt = now; wentYaw = yaw; wentPlace = lastPlace
        if gone > 0.05 || abs(turn) > 0.06 || simd_length(step) > 1.2 { goesTurn = 0; goesStep = SIMD3<Float>(0, 0, 0); return }
        let frames: Float = max(1, Float((gone / 0.00833).rounded())); goesTurn += (turn / frames - goesTurn) * 0.3; goesStep += (step / frames - goesStep) * 0.5
    }
    /// The camera that many frames from now, showing a hundredth more on every side.
    private func ahead(_ vp: simd_float4x4, _ frames: Float) -> simd_float4x4 {
        let a: Double = Double(goesTurn * frames), c: Double = cos(a), n: Double = sin(a), k: Double = 39.3700787, e = SIMD3<Double>(Double(lastPlace.x), Double(lastPlace.y), Double(lastPlace.z)) * k, d = SIMD3<Double>(Double(goesStep.x), Double(goesStep.y), Double(goesStep.z)) * (k * Double(frames))
        let r = simd_double3x3(SIMD3<Double>(c, -n, 0), SIMD3<Double>(n, c, 0), SIMD3<Double>(0, 0, 1)), t: SIMD3<Double> = e - r * (e + d)          // (a place of the world, as it would have to lie for today's camera to see it as that one will)
        func wide(_ v: SIMD4<Float>) -> SIMD4<Double> { return SIMD4<Double>(Double(v.x), Double(v.y), Double(v.z), Double(v.w)) }
        let m = simd_double4x4(SIMD4<Double>(r.columns.0, 0), SIMD4<Double>(r.columns.1, 0), SIMD4<Double>(r.columns.2, 0), SIMD4<Double>(t, 1)), q: simd_double4x4 = simd_double4x4(wide(vp.columns.0), wide(vp.columns.1), wide(vp.columns.2), wide(vp.columns.3)) * m, s: Double = 1 / 1.012
        func low(_ v: SIMD4<Double>) -> SIMD4<Float> { return SIMD4<Float>(Float(v.x * s), Float(v.y * s), Float(v.z), Float(v.w)) }
        return simd_float4x4(low(q.columns.0), low(q.columns.1), low(q.columns.2), low(q.columns.3))
    }
    private func plan(_ queue: MTLCommandQueue) {
        guard slices.isEmpty, let k = from, shotsNow.isEmpty, let now = pair, lone == 0, speed > 2, joinNow <= 0, now.0 > 1, now.1 + 2 < views.count, let d = drawnLast, !d.shot, d.near != nil else { if slices.isEmpty { notPlanned += 1; sliceDone = nil }; return }; from = nil
        let n: Int = Playback.strips, on = Float(n + 1); var made: [MTLCommandBuffer] = []; for _ in 0...n { guard let cb = queue.makeCommandBuffer() else { return }; made.append(cb) }
        // (which two pictures, and how much of each, by then)
        let wasPair = pair, wasMix: Float = mixNow, wasPlace: SIMD3<Float> = lastPlace, gap: Float = max(0.5, simd_length(views[now.1].pos - views[now.0].pos)); var a: Int = now.0, b: Int = now.1, w: Float = mixNow + simd_length(goesStep) * on / gap
        if w > 1 { lock.lock(); let there: Bool = held[views[b + 1].name] != nil; lock.unlock(); if there { a = b; b += 1; w = min(1, w - 1) } else { w = 1 } }
        pair = (a, b, w); mixNow = w; let vp: simd_float4x4 = ahead(k.vp, on); lastPlace = wasPlace + goesStep * on; sliceDone = nil; stripEnd = made[n]; var good = true
        for i in 0..<n where good { strip = (i, n); good = drawOnce(made[i], into: k.target, vp: vp, carNow: k.car, over: k.over, last: true, key: true) }
        strip = nil; stripEnd = nil; pair = wasPair; mixNow = wasMix; lastPlace = wasPlace
        if good, sliceDone != nil { slices = made; planned += 1 } else { sliceDone = nil }
    }
    private func drawKey(_ queue: MTLCommandQueue) {
        guard let k = keyWanted, shotsNow.isEmpty, let cb = queue.makeCommandBuffer() else { keyWanted = nil; return }; keyWanted = nil; cb.label = "scenery ahead"
        let on: SIMD3<Float> = wayAhead * (speed / 120), was: SIMD3<Float> = lastPlace, inches: SIMD3<Float> = on * 39.3700787; var vp: simd_float4x4 = k.vp; vp.columns.3 -= vp.columns.0 * inches.x + vp.columns.1 * inches.y + vp.columns.2 * inches.z
        lastPlace = was + on; let before: Drawn? = drawnLast, done: Bool = drawOnce(cb, into: k.target, vp: vp, carNow: k.car, over: k.over, last: true, key: true); lastPlace = was; if !done { drawnLast = before }
        cb.addCompletedHandler { [weak self] c in let t: Double = c.gpuEndTime - c.gpuStartTime; guard let me = self, t > 0, t < 0.1 else { return }; me.lock.lock(); me.keyGpu += t; me.keyGpuApp += t; me.lock.unlock() }
        cb.commit()
    }
    private static let halfRate: Bool = !LaunchArgs.all.contains("-full-rate") && !LaunchArgs.all.contains("-gpu-old") && !LaunchArgs.all.contains("-gpu-cost")
    /// Up to this many metres a frame the scenery is moved (0.75: 324 km/h; until 25 December, 15:15: 0.17, 73 km/h, for thin trunks broke up; found by twelve looks they do not: filmed on a cloud Mac at 200 km/h, moved and drawn
    /// frames are equally far from their neighbours, 5.01 and 5.00 % straight ahead, 2.49 and 2.41 % swung). -half-to M.
    private static let halfStep: Float = { let a: [String] = LaunchArgs.all; if let k = a.firstIndex(of: "-half-to"), k + 1 < a.count, let x = Float(a[k + 1]) { return x }; return 0.75 }()
    private var drawnLast: Drawn?, movedFrames = 0, notMoved: (Int, Int) = (0, 0)
    /// How this frame's camera stands to the one the scenery was last drawn for; nil: too far from it (a quick swing looks past the old picture's rim), or that was not the frame just before.
    private func mover(_ vp: simd_float4x4, from h: Drawn, _ target: MTLTexture) -> SMV? {
        let gone: Double = CACurrentMediaTime() - h.at; if gone > 0.0125 + Double(h.count) * 0.0084 { notMoved.0 += 1; return nil }
        let step: SIMD3<Float> = lastPlace - h.eye; if simd_length(step) > Playback.halfStep { return nil }          // (further than that a frame, thin trunks beside the road broke up in every second frame: the film of 25 December, 10:50)
        let says: MB = smearSays(vp, target, 0, 0, ground: lastPlace.z - 1.9); let f = SIMD3<Float>(says.ahead.x, says.ahead.y, says.ahead.z), r = SIMD3<Float>(says.right.x, says.right.y, says.right.z), u = SIMD3<Float>(says.up.x, says.up.y, says.up.z)
        func old(_ d: SIMD3<Float>) -> SIMD4<Float> { let k: SIMD4<Float> = h.vp * SIMD4<Float>(d, 0); return SIMD4<Float>(k.x, k.y, k.w, 0) }
        var v = SMV(); v.a = old(f); v.b = old(r); v.c = old(u); v.t = old(step)
        for x: Float in [-1, 1] { for y: Float in [-1, 1] { for near: Float in [0, 0.12] {
            let k: SIMD4<Float> = v.a + v.b * x + v.c * y + v.t * near; if k.z < 0.1 { return nil }; if max(abs(k.x), abs(k.y)) > 1.008 * k.z { notMoved.1 += 1; return nil }
        } } }
        v.a.w = 1; return v
    }
    // (26 December: in a swipe at speed every frame was drawn, for what the next one shows at its leading edge the last one had not drawn, and to keep up the scenery went down to 36 of a hundred columns within a second: Andrew's drive-log.csv. Now a frame that is drawn
    // while the camera turns is drawn as far beyond its edges as the next one will need, reckoned from how the camera went since the frame before, and the next one is moved out of it, as it is when he looks down the road. It is then taken into the screen the
    // same way as the moved one: the two look alike. -no-lead: as before)
    private static let leads: Bool = !LaunchArgs.all.contains("-no-lead"); private var shownLast: (vp: simd_float4x4, eye: SIMD3<Float>, at: Double)? = nil; private var ledFrames = 0
    /// In a swipe at speed the scenery's sharpness goes by whether frames come late (behindBy: the share of them lately), not by the chip's milliseconds, which are counted twice where one frame is begun before the last is done (Andrew's log: frames in time,
    /// 9 to 12 ms a frame, and the scenery at 0.36), and no fewer than 85 of a hundred columns are left out for what runs sideways: hills, sea and palms far off do not run. -swipe-soft: as before
    private static let swipeSoft: Bool = LaunchArgs.all.contains("-swipe-soft"); private var behindBy: Float = 0
    private func leading(_ vp: simd_float4x4, _ target: MTLTexture) -> simd_float4x4? {
        guard Playback.leads, let b = shownLast, speed > 8 else { return nil }
        let gone: Double = CACurrentMediaTime() - b.at, step: SIMD3<Float> = lastPlace - b.eye; if gone > 0.0125 || simd_length(step) > Playback.halfStep { return nil }
        let says: MB = smearSays(vp, target, 0, 0, ground: lastPlace.z - 1.9); let f = SIMD3<Float>(says.ahead.x, says.ahead.y, says.ahead.z), r = SIMD3<Float>(says.right.x, says.right.y, says.right.z), u = SIMD3<Float>(says.up.x, says.up.y, says.up.z)
        var x0: Float = -1, x1: Float = 1, y0: Float = -1, y1: Float = 1
        for x: Float in [-1, 1] { for y: Float in [-1, 1] { for near: Float in [0, 0.12] {
            let d: SIMD3<Float> = f + r * x + u * y + step * near; let k: SIMD4<Float> = b.vp * SIMD4<Float>(d, 0); if k.w < 0.1 { return nil }
            x0 = min(x0, k.x / k.w); x1 = max(x1, k.x / k.w); y0 = min(y0, k.y / k.w); y1 = max(y1, k.y / k.w)
        } } }
        if x0 > -1.004, x1 < 1.004, y0 > -1.004, y1 < 1.004 { return nil }                 // (the next frame lies within this one: nothing to add)
        x0 = -1 - (-1 - x0) * 1.25 - 0.006; x1 = 1 + (x1 - 1) * 1.25 + 0.006; y0 = -1 - (-1 - y0) * 1.25 - 0.006; y1 = 1 + (y1 - 1) * 1.25 + 0.006
        if x1 - x0 > 2.5 || y1 - y0 > 2.4 { return nil }
        var m: simd_float4x4 = vp; let gx: Float = 2 / (x1 - x0), gy: Float = 2 / (y1 - y0), sx: Float = (x0 + x1) / 2, sy: Float = (y0 + y1) / 2
        for c in 0..<4 { m[c].x = (vp[c].x - sx * vp[c].w) * gx; m[c].y = (vp[c].y - sy * vp[c].w) * gy }; return m
    }
    // ---- The smear in a small picture of its own (25 December, second round; sm_smear, sm_lay)
    struct SMU { var used: SIMD4<Float>; var even: SIMD4<Float> }
    private static let moveOnce: Bool = LaunchArgs.all.contains("-move-once")          // (a moved frame is looked up and smeared in one go, and the smear takes one in seven pixels everywhere: as before 25 December, 21:00)
    private var smearColour: MTLTexture?, movedColour: MTLTexture?, smearPipe: MTLRenderPipelineState?, smearPipes: [MTLRenderPipelineState]? = nil, nothing: MTLBuffer?, rates: RoadRate?, ratesAsked = false, rateNow = -1; private(set) var rateShown = -1
    static func crispFor(_ wide: Int) -> Float { return wide < 2800 && wide > 1000 ? scaleCrisp * min(1.2, (1 - Float(wide) / 2868) / 0.35) : 0 }
    private static let scaleCrisp: Float = { if let i = LaunchArgs.all.lastIndex(of: "-scale-crisp"), i + 1 < LaunchArgs.all.count, let n = Float(LaunchArgs.all[i + 1]), n >= 0, n <= 2 { return n }; return 0.6 }()
    private func smearSays(_ vp: simd_float4x4, _ target: MTLTexture, _ open: Float, _ dull: Float, ground: Float) -> MB {
        func row(_ k: Int) -> SIMD3<Float> { return SIMD3<Float>(vp.columns.0[k], vp.columns.1[k], vp.columns.2[k]) }
        let f: SIMD3<Float> = simd_normalize(row(3)), r0: SIMD3<Float> = row(0), u0: SIMD3<Float> = row(1); let r: SIMD3<Float> = r0 / max(simd_length_squared(r0), 1e-6), u: SIMD3<Float> = u0 / max(simd_length_squared(u0), 1e-6)
        let oneR: Float = 1 / max(simd_length_squared(r), 1e-6), oneU: Float = 1 / max(simd_length_squared(u), 1e-6), up: Float = max(0.8, lastPlace.z - ground), give: Float = noEven ? 0 : dull, wide = Float(target.width)
        // (29 December, 01:00, the box: a smaller frame, -screen-scale, is stretched over the screen by the display and loses fine contrast by it. Given back before: at 65 of a hundred with 0.6 the phone's own frame is as crisp as the full one, 4.71 against 4.69, and 1.3 of 255 off it on average; without it 3.99 and 2.0. -scale-crisp X: another strength)
        let crisp: Float = Playback.crispFor(target.width)
        return MB(ahead: SIMD4<Float>(f, give + crisp), right: SIMD4<Float>(r, oneR), up: SIMD4<Float>(u, oneU), way: SIMD4<Float>(wayAhead * open, up), size: SIMD4<Float>(wide, Float(target.height), wide * 0.04, 39.3700787 / 12))
    }
    private static let layPlain: Bool = LaunchArgs.all.contains("-lay-plain")
    private func smearPlace(_ used: (Int, Int), _ of: MTLTexture, _ target: MTLTexture, _ rate: RoadRate.Step?, sharpen: Bool, fine: Float) -> SMU {
        let a = Float(used.0), b = Float(used.1), oneW: Float = 1 / Float(of.width), oneH: Float = 1 / Float(of.height), x: Float = a / Float(target.width), y: Float = b / Float(target.height), much: Float = Playback.layPlain || x > 0.97 ? 0 : max(0, min(1, fine)), even: Float = rate == nil ? 1 + much : 0, crisp: Float = sharpen ? 1 : 0
        return SMU(used: SIMD4<Float>(a, b, oneW, oneH), even: SIMD4<Float>(x, y, even, crisp))
    }
    private func sayRate(_ enc: MTLRenderCommandEncoder, _ rate: RoadRate.Step?) {
        if nothing == nil { nothing = device.makeBuffer(length: 64, options: .storageModeShared) }
        enc.setFragmentBuffer(rate?.forward ?? nothing, offset: 0, index: 3); enc.setFragmentBuffer(rate?.back ?? nothing, offset: 0, index: 4)
    }
    private var smearFormat = MTLPixelFormat.invalid
    private static let roadLate: Bool = LaunchArgs.all.contains("-road-late"); static let carEach: Bool = LaunchArgs.all.contains("-car-each"); var carWas: simd_float4x4? = nil, carHeld = 0, carRun = 0
    static let carHolds: Int = { if let i = LaunchArgs.all.lastIndex(of: "-car-hold"), i + 1 < LaunchArgs.all.count, let n = Int(LaunchArgs.all[i + 1]), n >= 1, n <= 7 { return n }; return Playback.box ? 3 : 1 }()
    private static let noTiles: Bool = !LaunchArgs.all.contains("-tiles")          // (measured: the blocks cost as much as they save)
    private var tileA: MTLTexture?, tileB: MTLTexture?
    private func smearWarm(_ format: MTLPixelFormat) {
        func made(_ name: String) -> MTLRenderPipelineState? {
            guard let lib = library else { return nil }; let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: "pb_full"); d.fragmentFunction = lib.makeFunction(name: name); d.colorAttachments[0].pixelFormat = name == "sm_tile" || name == "sm_wide" ? .r32Float : (name.hasPrefix("sw_") ? .r16Float : format); if name == "sm_smear3" { d.colorAttachments[1].pixelFormat = .r16Float }
            do { return try device.makeRenderPipelineState(descriptor: d) } catch { let says: String = "pipeline \(name): \(error)"; NSLog("CELLS PLAYBACK %@", says); why = says; return nil }
        }
        if Playback.moveOnce || format != .bgra8Unorm { let p = made("sm_smear"); lock.lock(); smearPipe = p; smearPipes = nil; smearFormat = format; lock.unlock(); return }
        let all: [MTLRenderPipelineState] = ["sm_move", "sm_smear1", "sm_smear2", "sm_tile", "sm_wide", "sw_guide", "sm_smear3", "sw_full", "sw_half"].compactMap { (n: String) -> MTLRenderPipelineState? in made(n) }; lock.lock(); smearPipes = all.count == 9 ? all : nil; smearFormat = format; lock.unlock()
    }
    /// The smear, on `used` pixels of `from`: into smearColour, the same ones. moved: `from` is the frame before; it is moved to where the camera is now first.
    private func smear(_ cb: MTLCommandBuffer, from: MTLTexture, _ far: MTLTexture, used: (Int, Int), _ rate: RoadRate.Step?, _ says: MB, moved: SMV = SMV(), near: MTLTexture? = nil) -> Bool {
        func like(_ t: MTLTexture?) -> MTLTexture? {
            if let t = t, t.width == from.width, t.height == from.height, t.pixelFormat == from.pixelFormat { return t }
            let o = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: from.pixelFormat, width: from.width, height: from.height, mipmapped: false); o.usage = [.renderTarget, .shaderRead]; o.storageMode = .private; return device.makeTexture(descriptor: o)
        }
        smearColour = like(smearColour); let once: Bool = Playback.moveOnce || from.pixelFormat != .bgra8Unorm          // (how near a pixel is lies in the alpha)
        lock.lock(); let there: Bool = smearFormat == from.pixelFormat; lock.unlock(); if !there { smearWarm(from.pixelFormat) }; lock.lock(); let onePipe = smearPipe, pipes3 = smearPipes; lock.unlock()
        guard let to = smearColour, let sm = sampler else { return false }
        let a = Float(used.0), b = Float(used.1), oneW: Float = 1 / Float(from.width), oneH: Float = 1 / Float(from.height), even: Float = rate == nil ? 1 : 0; let x: Float = a / says.size.x, y: Float = b / says.size.y
        var wideNow: MTLTexture? = blank
        func pass(_ p: MTLRenderPipelineState, _ from: MTLTexture, _ to: MTLTexture, _ mv0: SMV, _ name: String) -> Bool {
            let rp = MTLRenderPassDescriptor(); rp.colorAttachments[0].texture = to; rp.colorAttachments[0].loadAction = .dontCare; rp.colorAttachments[0].storeAction = .store; rp.renderTargetWidth = used.0; rp.renderTargetHeight = used.1; if name == "shutter", let n = near { rp.colorAttachments[1].texture = n; rp.colorAttachments[1].loadAction = .dontCare; rp.colorAttachments[1].storeAction = .store }
            PassClock.mark(cb, rp, name); guard let enc = cb.makeRenderCommandEncoder(descriptor: rp) else { return false }
            var mb: MB = says, q = SMU(used: SIMD4<Float>(a, b, oneW, oneH), even: SIMD4<Float>(x, y, even, 0)), mv: SMV = mv0
            enc.label = name; enc.setViewport(MTLViewport(originX: 0, originY: 0, width: Double(used.0), height: Double(used.1), znear: 0, zfar: 1)); enc.setRenderPipelineState(p); enc.setFragmentBytes(&mb, length: MemoryLayout<MB>.stride, index: 1); enc.setFragmentBytes(&q, length: MemoryLayout<SMU>.stride, index: 2)
            sayRate(enc, rate); enc.setFragmentBytes(&mv, length: MemoryLayout<SMV>.stride, index: 5)
            enc.setFragmentTexture(from, index: 0); enc.setFragmentTexture(far, index: 1); enc.setFragmentTexture(wideNow, index: 2); enc.setFragmentSamplerState(sm, index: 0); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); enc.endEncoding(); return true
        }
        if once { guard let p = onePipe else { return false }; return pass(p, from, to, moved, "shutter") }
        guard let p = pipes3 else { return false }; if moved.a.w < 0.5 { return pass(near != nil ? p[6] : p[1], from, to, moved, "shutter") }
        // (the blocks: two small passes, only for a frame that is moved)
        if !Playback.noTiles {
            let tw: Int = (used.0 + 31) / 32, th: Int = (used.1 + 31) / 32
            func block(_ t: MTLTexture?) -> MTLTexture? { if let t = t, t.width == tw, t.height == th { return t }; let o = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r32Float, width: tw, height: th, mipmapped: false); o.usage = [.renderTarget, .shaderRead]; o.storageMode = .private; return device.makeTexture(descriptor: o) }
            tileA = block(tileA); tileB = block(tileB)
            if let ta = tileA, let tb = tileB {
                var q = SMU(used: SIMD4<Float>(a, b, oneW, oneH), even: SIMD4<Float>(x, y, even, 0)), did = 0
                for (k, into) in [ta, tb].enumerated() {
                    let rp = MTLRenderPassDescriptor(); rp.colorAttachments[0].texture = into; rp.colorAttachments[0].loadAction = .dontCare; rp.colorAttachments[0].storeAction = .store; PassClock.mark(cb, rp, "blocks")
                    guard let enc = cb.makeRenderCommandEncoder(descriptor: rp) else { break }; enc.label = "blocks"; enc.setRenderPipelineState(p[3 + k]); enc.setFragmentBytes(&q, length: MemoryLayout<SMU>.stride, index: 2); enc.setFragmentTexture(k == 0 ? far : ta, index: 0); enc.setFragmentSamplerState(sm, index: 0)
                    enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); enc.endEncoding(); did += 1
                }
                if did == 2 { wideNow = tb }
            }
        }
        let still: Bool = simd_length(SIMD3<Float>(says.way.x, says.way.y, says.way.z)) < 1e-4; if still { var v: SMV = moved; v.b.w = 1; return pass(p[0], from, to, v, "moved") }          // (nothing smears)
        movedColour = like(movedColour); guard let mid = movedColour else { return false }
        return pass(p[0], from, mid, moved, "moved") && pass(p[2], mid, to, moved, "shutter")
    }
    private var nears: [(MTLTexture, MTLTexture)] = [], nearAt = 0
    /// Two sets, by turns: one is read while the other is made.
    private func nearRoom(_ like: MTLTexture) -> (MTLTexture, MTLTexture)? {
        func made(_ w: Int, _ h: Int) -> MTLTexture? { let o = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r16Float, width: w, height: h, mipmapped: false); o.usage = [.renderTarget, .shaderRead]; o.storageMode = .private; return device.makeTexture(descriptor: o) }
        if nears.count < 2 || nears[0].0.width != like.width || nears[0].0.height != like.height { nears = []; for _ in 0..<2 { guard let a = made(like.width, like.height), let b = made((like.width + 1) / 2, (like.height + 1) / 2) else { return nil }; nears.append((a, b)) } }
        if let n = drawnLast?.near { nearAt = nears[0].0 === n ? 1 : 0 } else { nearAt = 1 - nearAt }; return nears[nearAt]
    }
    /// full: from the scenery's depth (nothing was smeared); then the quarter.
    private func nearFor(_ cb: MTLCommandBuffer, _ n: (MTLTexture, MTLTexture), _ far: MTLTexture, _ from: MTLTexture, _ used: (Int, Int), _ rate: RoadRate.Step?, _ says: MB, full: Bool) -> Bool {
        lock.lock(); let p: [MTLRenderPipelineState]? = smearPipes; lock.unlock(); guard let pipes = p, pipes.count == 9 else { return false }
        var mb: MB = says, q = SMU(used: SIMD4<Float>(Float(used.0), Float(used.1), 1 / Float(from.width), 1 / Float(from.height)), even: SIMD4<Float>(1, 1, 1, 0))
        for k in (full ? 0 : 1)..<2 {
            let rp = MTLRenderPassDescriptor(), w: Int = k == 0 ? used.0 : max(1, used.0 / 2), h: Int = k == 0 ? used.1 : max(1, used.1 / 2); rp.colorAttachments[0].texture = k == 0 ? n.0 : n.1; rp.colorAttachments[0].loadAction = .dontCare; rp.colorAttachments[0].storeAction = .store; rp.renderTargetWidth = w; rp.renderTargetHeight = h; PassClock.mark(cb, rp, "near")
            guard let enc = cb.makeRenderCommandEncoder(descriptor: rp) else { return false }; enc.label = "near"; enc.setViewport(MTLViewport(originX: 0, originY: 0, width: Double(w), height: Double(h), znear: 0, zfar: 1)); enc.setRenderPipelineState(pipes[7 + k])
            enc.setFragmentBytes(&mb, length: MemoryLayout<MB>.stride, index: 1); enc.setFragmentBytes(&q, length: MemoryLayout<SMU>.stride, index: 2); if k == 0 { enc.setFragmentTexture(far, index: 1) } else { enc.setFragmentTexture(n.0, index: 0) }; enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); enc.endEncoding()
        }
        return true
    }
    /// Which thing of the drawn picture each place of this frame shows, on a quarter of its pixels (sw_guide): into guideTex.
    private func guided(_ cb: MTLCommandBuffer, _ p: MTLRenderPipelineState, _ from: MTLTexture, _ h: Drawn, _ says: MB, _ mv0: SMV) -> Bool {
        let tw: Int = (from.width + 1) / 2, th: Int = (from.height + 1) / 2, uw: Int = max(1, h.used.0 / 2), uh: Int = max(1, h.used.1 / 2)
        if guideTex == nil || guideTex!.width != tw || guideTex!.height != th { let o = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r16Float, width: tw, height: th, mipmapped: false); o.usage = [.renderTarget, .shaderRead]; o.storageMode = .private; guideTex = device.makeTexture(descriptor: o) }
        guard let to = guideTex, let sm = sampler else { return false }; let a = Float(h.used.0), b = Float(h.used.1)
        let rp = MTLRenderPassDescriptor(); rp.colorAttachments[0].texture = to; rp.colorAttachments[0].loadAction = .dontCare; rp.colorAttachments[0].storeAction = .store; rp.renderTargetWidth = uw; rp.renderTargetHeight = uh; PassClock.mark(cb, rp, "guide")
        guard let enc = cb.makeRenderCommandEncoder(descriptor: rp) else { return false }; enc.label = "guide"
        var mb: MB = says, q = SMU(used: SIMD4<Float>(a, b, 1 / Float(from.width), 1 / Float(from.height)), even: SIMD4<Float>(a / says.size.x, b / says.size.y, h.rate == nil ? 1 : 0, 0)), mv: SMV = mv0
        enc.setViewport(MTLViewport(originX: 0, originY: 0, width: Double(uw), height: Double(uh), znear: 0, zfar: 1)); enc.setRenderPipelineState(p); enc.setFragmentBytes(&mb, length: MemoryLayout<MB>.stride, index: 1); enc.setFragmentBytes(&q, length: MemoryLayout<SMU>.stride, index: 2)
        sayRate(enc, h.rate); enc.setFragmentBytes(&mv, length: MemoryLayout<SMV>.stride, index: 5); enc.setFragmentTexture(h.near, index: 0); enc.setFragmentTexture(h.quarter, index: 1); enc.setFragmentSamplerState(sm, index: 0); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); enc.endEncoding(); return true
    }
    /// Which columns and rows the scenery is drawn with at this speed (nil: all; the maps are made off the drawing thread).
    private func rateFor(_ open: Float, _ target: MTLTexture) -> RoadRate.Step? {
        if !ratesAsked { ratesAsked = true; let w: Int = target.width, h: Int = target.height, d: MTLDevice = device; DispatchQueue.global(qos: .utility).async { [weak self] in let r = RoadRate(device: d, wide: w, high: h); guard let me = self else { return }; me.lock.lock(); me.rates = r; me.lock.unlock() } }
        lock.lock(); let have: RoadRate? = rates; lock.unlock(); guard let r = have else { rateNow = -1; return nil }
        rateNow = r.choose(open * warmWay(), before: rateNow); return rateNow >= 0 ? r.steps[rateNow] : nil
    }
    /// 120 frames a second straight ahead on a warm phone (26 December): after a minute at 294 km/h the iPhone takes its chip's clock down, a frame rose from 8.4 to 12 ms and one in seven came late. Looking round the scenery then gets a step coarser (ease);
    /// straight ahead nothing gave way. Now the frame's edges do, where the shutter smears: the smaller maps are taken sooner. The middle, where the road runs to, keeps every pixel. -no-warm-way: as before
    private static let warms: [Float] = [1, 1.65, 2.6, 4.2]; private var warmNow = 0, warmOver: Double = 0, warmUnder: Double = 0, warmAt: Double = 0, warmBad: Double = 0; private let noWarm: Bool = LaunchArgs.all.contains("-no-warm-way")
    private func warmWay() -> Float {
        if noWarm || costRun || gpuCost { return 1 }
        let now: Double = CACurrentMediaTime(), dt: Double = min(0.1, now - warmAt); warmAt = now; lock.lock(); let ms: Double = gpuLately; lock.unlock(); if ms <= 0 || dt <= 0 { return Playback.warms[warmNow] }
        warmOver = ms > 8.6 ? warmOver + dt : 0; warmUnder = ms < 6.4 ? warmUnder + dt : 0
        if warmOver > 0.5, warmNow < Playback.warms.count - 1 { warmNow += 1; warmOver = -0.5; warmBad = now } else if warmUnder > 4, warmNow > 0, now - warmBad > 20 { warmNow -= 1; warmUnder = 0 }
        return Playback.warms[warmNow]
    }
    /// The scenery's own picture and depth, as large as the frame: made once, the first time the car is fast.
    private func blurRoom(_ target: MTLTexture) -> Bool {
        if way.depth16 { return false }
        if let c = sceneColour, c.width == target.width, c.height == target.height, c.pixelFormat == target.pixelFormat { return sceneDepth != nil }
        SLHitch.note("the shutter's pictures")
        let o = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: target.pixelFormat, width: target.width, height: target.height, mipmapped: false); o.usage = [.renderTarget, .shaderRead]; o.storageMode = .private
        let z = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: target.width, height: target.height, mipmapped: false); z.usage = [.renderTarget, .shaderRead]; z.storageMode = .private
        sceneColour = device.makeTexture(descriptor: o); sceneDepth = device.makeTexture(descriptor: z); return sceneColour != nil && sceneDepth != nil
    }
    /// How much of the fine contrast is to be given back where the mix of two pictures stands at w (tried on three places of the road, both pictures laid over one another at 2868 x 1320: with 0.14
    /// the contrast stays within 5 % of what each picture has by itself; without, it fell by up to 13 %). -pb-no-even: nothing.
    /// ... and for a second and a third after the pictures round the car gave way to the road's own: they are drawn with 55 to 70 of a hundred columns and rows (drive-log.csv, sharp), the road's with all, and the whole scenery snapped from soft to sharp
    /// in one frame, five times a minute in Andrew's drive of 25 December. It begins as soft as it was and grows sharp. -no-soften: at once, as before
    private var softFrom: Float = 0, softAt: Double = -9; private static let noSoften: Bool = LaunchArgs.all.contains("-no-soften")
    private func dullRoad(_ w: Float) -> Float {
        let gone: Float = Float(CACurrentMediaTime() - softAt) / 1.3; if gone >= 1 || Playback.noSoften { return Playback.dull(w) }
        let q: Float = max(0, gone), left: Float = 1 - q * q * (3 - 2 * q); return Playback.dull(w) * (1 - left) - softFrom * left
    }
    private static func dull(_ w: Float) -> Float { return 0.14 * max(0, 4 * w * (1 - w)).squareRoot() }
    private let noEven = LaunchArgs.all.contains("-pb-no-even"); private var shotDull: Float = 0
    private var shotColour: MTLTexture?, shotDepth: MTLTexture?
    /// How large the scenery of an all-round frame is made, against the screen: -ring-scale X (0.75).
    private let shotScale: Float = { if let k = LaunchArgs.all.lastIndex(of: "-ring-scale"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]) { return max(0.4, min(1, v)) }; return 0.75 }()
    /// How far the camera is turned from where the road's own views look (rad), and the pictures' grain: the screen's own while it looks down the road, so that nothing changes when this way of drawing takes over
    /// from the other (on Andrew's drive of 24 December it did fifty times in 45 seconds, each time to three quarters of the sharpness: blinking); nearly that when the car stands.
    private var shotTurned: Float = 0, shotFull = true, shotSets: [Int: (MTLTexture, MTLTexture)] = [:], shotTileSets: [Int: [MTLTexture]] = [:]
    /// 120 frames a second come first: when the graphics chip needs longer than 7.6 ms for these frames, they are drawn a step coarser; when it has had time to spare for three seconds, a step finer again (not back to one that was
    /// too much within half a minute). -no-ease: never.
    private static let eases: [Float] = [1, 0.9, 0.81, 0.73, 0.66] + (LaunchArgs.all.contains("-no-hot-ease") ? [] : [0.58, 0.51]); private var easeNow = 0, easeOver: Double = 0, easeUnder: Double = 0, easeAt: Double = 0, easeBad: [Double] = [0, 0, 0, 0, 0, 0, 0],          // (the last two are for a hot phone only: at heat 2 the chip's clock is so low that the same frame took 13 ms instead of 9, and half of them came late: 26 December, 06:05)
        gpuLately: Double = 0
    private let easeFixed: Int? = { if let k = LaunchArgs.all.lastIndex(of: "-ease-at"), k + 1 < LaunchArgs.all.count, let v = Int(LaunchArgs.all[k + 1]) { return max(0, min(4, v)) }; return Playback.gpuCostAsked ? 3 : nil }()
    private static let easeAny: Bool = LaunchArgs.all.contains("-ease-any")
    private func ease() {
        if let k = easeFixed { easeNow = k; return }; if LaunchArgs.all.contains("-no-ease") { return }
        let now: Double = CACurrentMediaTime(), dt: Double = min(0.1, now - easeAt); easeAt = now; lock.lock(); let ms: Double = gpuLately; lock.unlock(); if ms <= 0 || dt <= 0 { return }
        let byLate: Bool = speed > 8 && !Playback.swipeSoft; let busy: Bool = ms > 7.8 || Playback.easeAny          // (27 December: a frame that came late while the chip had time to spare was late for another reason, a picture being read; the turned view then went down to half its sharpness and stayed there for half a minute: 0.49 at 5.2 ms. -ease-any: as before)
        let light: Bool = byLate && ms < 6.8 && !Playback.easeAny
        easeOver = (byLate ? (behindBy > 0.15 && busy) || ms > 12 : ms > 7.6) ? easeOver + dt : 0; easeUnder = (byLate ? (behindBy < 0.03 || light) && ms < 9.5 : ms < 6.3) ? easeUnder + dt : 0
        if easeNow >= 4, !(ms > 10 && behindBy > 0.15) { easeOver = 0 }
        if easeOver > (easeNow >= 4 ? 1 : 0.35), easeNow < Playback.eases.count - 1 { easeBad[easeNow] = now; easeNow += 1; easeOver = -0.3 }
        else if easeUnder > (speed < 3 ? 0.8 : (light ? 1 : 3)), easeNow > 0, now - easeBad[easeNow - 1] > (speed < 3 ? 4 : (light ? 6 : 30)) {          // (standing, one quick turn of the camera left him with half the sharpness for half a minute)
            easeNow -= 1; easeUnder = 0 }
    }
    private func shotRoom(_ target: MTLTexture) -> Bool {
        ease()
        shotFull = shotTurned < (shotFull ? 0.24 : 0.18); let grain0: Float = (shotFull ? 0.88 : (speed < 0.25 ? max(shotScale, 0.8) : (speed > 8 && !Playback.swipeSoft ? max(shotScale, 0.66) : shotScale)))          // (the pictures themselves hold 0.4 to 0.57 of the screen's pixels: finer than this shows nothing more)
            * Playback.eases[easeNow]
        let grain: Float = target.width < 2800 && target.width > 1000 ? min(1, grain0 * 2868 / Float(target.width)) : grain0          // (a smaller frame, -screen-scale: the look round keeps the pixels it has)
        if way.smearSmall, way.shaders { return glideRoom(target, grain) }
        let w: Int = Int(Float(target.width) * grain) / 2 * 2, h: Int = Int(Float(target.height) * grain) / 2 * 2; shotSize = (w, h)
        if let c = shotColour, c.width == w, c.height == h, c.pixelFormat == target.pixelFormat { return shotDepth != nil }
        if let q = shotSets[w], q.0.height == h, q.0.pixelFormat == target.pixelFormat { shotColour = q.0; shotDepth = q.1; return true }
        SLHitch.note("the all-round frame's pictures")
        let o = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: target.pixelFormat, width: w, height: h, mipmapped: false); o.usage = [.renderTarget, .shaderRead]; o.storageMode = .private
        let z = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: w, height: h, mipmapped: false); z.usage = [.renderTarget, .shaderRead]; z.storageMode = .private
        shotColour = device.makeTexture(descriptor: o); shotDepth = device.makeTexture(descriptor: z); if let a = shotColour, let b = shotDepth { shotSets[w] = (a, b); return true }; return false
    }
    private var roundAt = 0
    /// For the drive's log: the graphics chip's milliseconds a frame (lately), the scenery's width over the screen's, 1 when it was drawn from the pictures round the car since the last line, the frames moved so far.
    var standing: [Float] {
        lock.lock(); let ms: Float = Float(gpuLately); lock.unlock(); let ring: Bool = framesFromRing != roundAt; roundAt = framesFromRing
        let wide: Float = ring ? Float(shotSize.0) / 2868 : 1; return [ms, wide, ring ? 1 : 0, Float(movedFrames)]          // (of the drawn ones, how many reached beyond their edges: playback.led)
    }
    /// The scenery's picture as large as the screen, and only a part of it used, as much as it is to be sharp: so that this can change by a little in every frame. When this way of drawing takes over from the road's own two views
    /// (every pixel in the middle) it begins as sharp as those were, if the chip has the time, and comes down to its own measure over a second or so; before it gives back it goes up again. -no-glide: at once, as before.
    private var shotsLean = false, shotSize = (0, 0), restSize = (0, 0), shotGrain: Float = 0, shotGrainAt: Double = 0; private let noGlide = LaunchArgs.all.contains("-no-glide")
    private static let easeQuick: Bool = LaunchArgs.all.contains("-ease-quick")          // (the scenery's sharpness follows its measure within a second, as before 25 December, 20:20; now over three, unless frames are late: nobody sees it go)
    private func glideRoom(_ target: MTLTexture, _ grain: Float) -> Bool {
        let now: Double = CACurrentMediaTime(), gone: Double = now - shotGrainAt; shotGrainAt = now; lock.lock(); let ms: Double = gpuLately; lock.unlock()
        if noGlide || costRun || gpuCost { shotGrain = grain }
        else {
            let goal: Float = ringLeaving && speed > 11 && easeNow == 0 && ms < 6 ? 1 : grain
            if gone > 0.1 { let first: Float = ms < 5.2 ? 1 : min(1, goal + 0.1); let still: Bool = speed < 3 || shotGrain == 0; shotGrain = still ? goal : max(goal, first) }
            else { let t = Float(gone); let hot: Bool = (speed > 8 && !Playback.swipeSoft ? (behindBy > 0.15 && (ms > 7.8 || Playback.easeAny)) || ms > 12 : ms > 8.6) || Playback.easeQuick, slow: Bool = !ringLeaving && !Playback.easeQuick; let down: Float = (hot ? -0.30 : -0.10) * t, up: Float = (slow ? 0.10 : 0.45) * t, off: Float = goal - shotGrain; shotGrain += max(down, min(up, off)) }
        }
        // (what runs sideways: the shutter's way in metres, as far as the camera looks across it)
        let cross: Float = abs(camAhead.x * wayAhead.y - camAhead.y * wayAhead.x), across0: Float = max(0, min(1, (cross - 0.4) / 0.6)); let ran: Float = noBlur ? 0 : shutter * abs(speed) * haste * across0
        let narrow: Float = way.squeeze ? max(Playback.swipeSoft ? 0.55 : 0.85, 1 - 1.1 * max(0, ran - 0.06)) : 1; let columns: Float = Float(target.width) * shotGrain * narrow
        let across: Int = Int(columns) / 2 * 2, down: Int = Int(Float(target.height) * shotGrain) / 2 * 2; shotSize = (max(2, across), max(2, down))
        if let c = shotColour, c.width == target.width, c.height == target.height, c.pixelFormat == target.pixelFormat { return shotDepth != nil }
        if let q = shotSets[target.width], q.0.height == target.height, q.0.pixelFormat == target.pixelFormat { shotColour = q.0; shotDepth = q.1; return true }
        SLHitch.note("the all-round frame's picture")
        let o = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: target.pixelFormat, width: target.width, height: target.height, mipmapped: false); o.usage = [.renderTarget, .shaderRead]; o.storageMode = .private
        let z = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: target.width, height: target.height, mipmapped: false); z.usage = [.renderTarget, .shaderRead]; z.storageMode = .private
        shotColour = device.makeTexture(descriptor: o); shotDepth = device.makeTexture(descriptor: z); if let a = shotColour, let b = shotDepth { shotSets[target.width] = (a, b); return true }; return false
    }
    private static let backBehind = !LaunchArgs.all.contains("-pb-back-over")
    private var softPack = false; private var depthLook: MTLDepthStencilState?          // (depthLook: tested, not written)
    private var yawOffNow: Float = 0; private let noFill = LaunchArgs.all.contains("-pb-no-fill"), noNear = LaunchArgs.all.contains("-pb-near-leaves")
    private var eyeNow = SIMD4<Float>(0, 0, 0, 0); private let noSheen = LaunchArgs.all.contains("-pb-no-sheen")
    private var depthFar: MTLDepthStencilState?
    private func farthest(_ format: MTLPixelFormat) -> MTLRenderPipelineState? {
        if depthFar == nil, Thread.isMainThread { let z = MTLDepthStencilDescriptor(); z.depthCompareFunction = .always; z.isDepthWriteEnabled = true; depthFar = device.makeDepthStencilState(descriptor: z) }
        let key = "farthest-\(format.rawValue)"; lock.lock(); let have = pipes[key]; lock.unlock(); if let p = have { return p }
        guard let lib = library else { return nil }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: "pb_farthest"); d.fragmentFunction = nil
        d.colorAttachments[0].pixelFormat = format; d.colorAttachments[1].pixelFormat = format; d.colorAttachments[0].writeMask = []; d.colorAttachments[1].writeMask = []; d.depthAttachmentPixelFormat = .depth32Float
        do { let p = try device.makeRenderPipelineState(descriptor: d); lock.lock(); pipes[key] = p; lock.unlock(); return p } catch { why = "pipeline farthest: \(error)"; return nil }
    }
    /// The car in surfaces, each place's car whole in a colour of the tile of its own (a car half there over another would let its glass show through its wing), then the two mixed.
    private func drawSurfaces(_ enc: MTLRenderCommandEncoder, _ two: [(CarView, Held?, Float)], _ t: Float, vp: simd_float4x4, _ now: (SIMD3<Float>, Float, Float, Float), _ format: MTLPixelFormat, _ target: MTLTexture,
                              _ dw: MTLDepthStencilState, _ dn: MTLDepthStencilState, _ uniforms: (View, Float) -> U) {
        guard let pa = pipe("pm_vert", "pm_a", format, blend: 1), let pb = pipe("pm_vert", "pm_b", format, blend: 1), let copy = pipe("pb_full", "pm_copy", format), let mixed = pipe("pb_full", "pm_mix", format) else { return }
        let both: Bool = t > 0.004 && t < 0.996; let W = Float(target.width), H = Float(target.height)
        // the part of the screen the car can cover: the corners of its box and a little more
        var lo = SIMD2<Float>(W, H), hi = SIMD2<Float>(0, 0), behind = false; let ku0: KU = alive(two[0].0, vp: vp, now: now)
        for i in 0..<8 {
            let c = SIMD4<Float>(i & 1 == 0 ? -2.3 : 2.3, i & 2 == 0 ? -1.3 : 1.3, i & 4 == 0 ? -0.1 : 1.5, 1); let p: SIMD4<Float> = ku0.frame * c
            if p.w < 1 { behind = true; continue }
            let q = SIMD2<Float>((p.x / p.w * 0.5 + 0.5) * W, (0.5 - p.y / p.w * 0.5) * H); lo = simd_min(lo, q); hi = simd_max(hi, q)
        }
        if behind { lo = SIMD2<Float>(0, 0); hi = SIMD2<Float>(W, H) } else { Playback.carBox = SIMD4<Float>(lo.x / W, lo.y / H, hi.x / W, hi.y / H) }
        let x0: Int = max(0, Int(max(0, lo.x)) - 4), y0: Int = max(0, Int(max(0, lo.y)) - 4), x1: Int = min(target.width, Int(max(0, hi.x)) + 5), y1: Int = min(target.height, Int(max(0, hi.y)) + 5)
        if x1 <= x0 || y1 <= y0 { return }
        enc.setScissorRect(MTLScissorRect(x: x0, y: y0, width: x1 - x0, height: y1 - y0))
        if both { enc.setDepthStencilState(dn); enc.setRenderPipelineState(copy); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3) }
        enc.setDepthStencilState(dw)
        for k in 0..<2 {
            if !both && (k == 0) != (t < 0.5) { continue }
            guard let h = two[k].1, let mesh = h.mesh else { continue }
            enc.setRenderPipelineState(k == 1 && both ? pb : pa)
            var u: U = uniforms(two[k].0.view, k == 0 ? 0.1 : 0.0), ku: KU = alive(two[k].0, vp: vp, now: now), one: SIMD4<Float> = mesh.one
            enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 1)
            enc.setVertexBytes(&ku, length: MemoryLayout<KU>.stride, index: 2); enc.setFragmentBytes(&ku, length: MemoryLayout<KU>.stride, index: 2)
            enc.setVertexBytes(&one, length: 16, index: 3); enc.setFragmentBytes(&one, length: 16, index: 3); saySun(enc, two[k].0, now, rear: true)
            enc.setVertexBuffer(mesh.corners, offset: 0, index: 0); enc.setFragmentTexture(h.picture, index: 0)
            enc.drawIndexedPrimitives(type: .triangle, indexCount: mesh.count, indexType: .uint16, indexBuffer: mesh.triangles, indexBufferOffset: 0); piecesDrawn += mesh.count / 6
        }
        if both { var m = SIMD4<Float>(t, 0, 0, 0); enc.setDepthStencilState(dn); enc.setRenderPipelineState(mixed); enc.setFragmentBytes(&m, length: 16, index: 1); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3) }
        enc.setScissorRect(MTLScissorRect(x: 0, y: 0, width: target.width, height: target.height))
    }
    /// Where the road climbs, the cloud's car was left level: its camera sees it from up to three degrees lower than the game's, whose car stands on the road.
    /// What it had not seen was drawn out of a few pixels: a smeared roof, side mirrors without their arms (films of 24 December, from 700 m on). There the car
    /// takes the pictures of a level place where it faced the same way (the sun on it is the same); only what is mirrored in the paint is another stretch's.
    /// -playback-hill-car: the pictures as they were taken.
    private func onTheHill(_ all: [CarView]) -> [CarView] {
        guard views.count > 20, !LaunchArgs.all.contains("-playback-hill-car") else { return all }
        func climb(_ c: CarView) -> Float {
            var best = 0, bd = Float.greatestFiniteMagnitude
            for k in 0..<views.count { let x: Float = views[k].pos.x - c.car.x, y: Float = views[k].pos.y - c.car.y; let d: Float = x * x + y * y; if d < bd { bd = d; best = k } }
            let k0: Int = max(0, best - 1), k1: Int = min(views.count - 1, best + 1); let g: SIMD3<Float> = views[k1].pos - views[k0].pos; return g.z / max(simd_length(SIMD2<Float>(g.x, g.y)), 0.5)
        }
        func apart(_ a: Float, _ b: Float) -> Float { let d: Float = a - b; return abs(atan2(sin(d), cos(d))) }
        var level: [CarView] = [], names = Set<String>(); let climbs: [Float] = all.map { climb($0) }
        for (k, c) in all.enumerated() where abs(climbs[k]) < 0.003 && !names.contains(c.view.name) { names.insert(c.view.name); level.append(c) }
        guard level.count >= 8 else { return all }
        var out: [CarView] = [], stand: [String: CarView] = [:], before: [String] = [], changed = 0
        for (k, c) in all.enumerated() {
            if abs(climbs[k]) < 0.01 && stand[c.view.name] == nil { out.append(c); continue }
            var from: CarView? = stand[c.view.name]
            if from == nil {                          // the nearest in direction, and none of the last five again: the paint goes on living
                var bd = Float.greatestFiniteMagnitude
                for q in level { let d: Float = apart(q.yaw, c.yaw) + (before.contains(q.view.name) ? 0.5 : 0); if d < bd { bd = d; from = q } }
                if let f = from { stand[c.view.name] = f; before.append(f.view.name); if before.count > 5 { before.removeFirst() } }
            }
            guard let q = from else { out.append(c); continue }
            let turn: Float = c.yaw - q.yaw, ct: Float = cos(turn), st: Float = sin(turn)
            func turned(_ v: SIMD3<Float>) -> SIMD3<Float> { return SIMD3<Float>(v.x * ct - v.y * st, v.x * st + v.y * ct, v.z) }
            let v: View = View(name: q.view.name, s: c.view.s, pos: c.car + turned(q.view.pos - q.car), right: turned(q.view.right), up: turned(q.view.up), forward: turned(q.view.forward), front: q.view.front, edge: q.view.edge, back: q.view.back)
            out.append(CarView(view: v, car: c.car, yaw: c.yaw, at: q.car, face: q.yaw)); changed += 1
        }
        NSLog("CELLS PLAYBACK the car on the hill: %lld of %lld places from the level", Int64(changed), Int64(all.count)); return out
    }
    // ---- The car in and out of the shade. shade.sls (made by SaltlineBake/shadow/shade.py and sls.py, put into the app by run_saltline.sh): how much of the sun
    // reaches the road, every 25 cm along it and across it, read off the cloud's own pictures; and how much of what the car's picture shows is the sun's.
    // A place on the car sees what the road sees where the sun's ray through it ends. -playback-no-car-shade: without it.
    struct PZU { var nowU: SIMD4<Float>; var nowV: SIMD4<Float>; var wasU: SIMD4<Float>; var wasV: SIMD4<Float>; var crop: SIMD4<Float>; var on: SIMD4<Float>; var on2: SIMD4<Float> }
    private var sunBusy: MTLTexture?, sunRoad: MTLTexture?, sunPart: MTLTexture?, sunBytes: [UInt8] = [], sunRows = 0, sunAcross = 0, sunFrom: Float = -5, sunStep: Float = 0.25, blank: MTLTexture?
    func readSun(_ f: URL) {
        func made(_ w: Int, _ h: Int, _ b: [UInt8]) -> MTLTexture? {
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r8Unorm, width: w, height: h, mipmapped: false); d.usage = .shaderRead; d.storageMode = .shared
            guard let t = device.makeTexture(descriptor: d) else { return nil }; t.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0, withBytes: b, bytesPerRow: w); return t
        }
        blank = made(1, 1, [255])
        guard !LaunchArgs.all.contains("-playback-no-car-shade"), let d = try? Data(contentsOf: f), d.count > 36 else { NSLog("CELLS PLAYBACK no map of the shade"); return }
        let b = [UInt8](d); guard b[0] == 0x53, b[1] == 0x4C, b[2] == 0x53, b[3] == 0x31 else { return }
        func whole(_ k: Int) -> Int { return Int(b[k]) | Int(b[k + 1]) << 8 | Int(b[k + 2]) << 16 | Int(b[k + 3]) << 24 }
        func number(_ k: Int) -> Float { return Float(bitPattern: UInt32(whole(k))) }
        let w: Int = whole(4), h: Int = whole(8), pw: Int = whole(12), ph: Int = whole(16); guard w > 1, h > 1, h <= 16384, pw > 1, ph > 1, b.count == 36 + w * h + pw * ph else { return }
        sunStep = number(20); sunFrom = number(24); sunBytes = Array(b[36..<(36 + w * h)]); sunRows = h; sunAcross = w
        // (where the sun lies the same as far round as the wind can carry a crown's shadow, 2.1 m, no shadow can move: those places are not asked. A cell more on every side, for the map is read between its cells)
        let map: [UInt8] = sunBytes, far: Int = Int((2.1 / max(sunStep, 0.05)).rounded(.up)) + 1
        DispatchQueue.global(qos: .utility).async { [weak self] in
            var lo = map, hi = map, a = map, b = map
            for y in 0..<h { for x in 0..<w { var l: UInt8 = 255, m: UInt8 = 0; for k in max(0, x - far)...min(w - 1, x + far) { let v: UInt8 = map[y * w + k]; l = min(l, v); m = max(m, v) }; a[y * w + x] = l; b[y * w + x] = m } }
            for y in 0..<h { for x in 0..<w { var l: UInt8 = 255, m: UInt8 = 0; for k in max(0, y - far)...min(h - 1, y + far) { l = min(l, a[k * w + x]); m = max(m, b[k * w + x]) }; lo[y * w + x] = l; hi[y * w + x] = m } }
            for k in 0..<(w * h) { lo[k] = Int(hi[k]) - Int(lo[k]) > 1 ? 255 : 0 }          // (the shader itself leaves alone what differs by less than 1.02 of 255)
            guard let t = made(w, h, lo), let me = self else { return }; me.lock.lock(); me.sunBusy = t; me.lock.unlock()
        }
        sunRoad = made(w, h, sunBytes); sunPart = made(pw, ph, Array(b[(36 + w * h)...]))
    }
    /// Where a place lies on the road of the pictures: metres along it (index.json's s), metres to the left of the pictures' line, which way the road runs.
    private func onRoad(_ p: SIMD3<Float>) -> (along: Float, left: Float, yaw: Float) {
        var best = 0, bd = Float.greatestFiniteMagnitude
        for k in 0..<views.count { let x: Float = views[k].pos.x - p.x, y: Float = views[k].pos.y - p.y; let d: Float = x * x + y * y; if d < bd { bd = d; best = k } }
        let k0: Int = max(0, best - 1), k1: Int = min(views.count - 1, best + 1); let g = SIMD2<Float>(views[k1].pos.x - views[k0].pos.x, views[k1].pos.y - views[k0].pos.y)
        let long: Float = max(simd_length(g), 0.01); let way = g / long, e = SIMD2<Float>(p.x - views[best].pos.x, p.y - views[best].pos.y)
        return (views[best].s + simd_dot(way, e), way.x * e.y - way.y * e.x, atan2(way.y, way.x))
    }
    private func saySun(_ enc: MTLRenderCommandEncoder, _ c: CarView, _ now: (SIMD3<Float>, Float, Float, Float), rear: Bool) {
        var z: PZU = sunOf(c, now, rear: rear); enc.setFragmentBytes(&z, length: MemoryLayout<PZU>.stride, index: 4); enc.setFragmentTexture(sunRoad ?? blank, index: 1); enc.setFragmentTexture(sunPart ?? blank, index: 2)
    }
    func sunOf(_ view: CarView?, _ now: (SIMD3<Float>, Float, Float, Float), rear: Bool, live: Bool = false) -> PZU {          // (live: the car lit live has no picture: only where it stands now)
        let none = SIMD4<Float>(0, 0, 0, 0); var z = PZU(nowU: none, nowV: none, wasU: none, wasV: none, crop: SIMD4<Float>(carCrop.x, carCrop.y, 1 / max(carCrop.z, 1e-4), 1 / max(carCrop.w, 1e-4)), on: none, on2: none)
        if sunRows > 0, view != nil || live, let sun = carShadow?.sun {
            func rows(_ p: SIMD3<Float>, _ yaw: Float) -> (SIMD4<Float>, SIMD4<Float>, Bool) {
                let r = onRoad(p); let rel: Float = yaw - r.yaw, c: Float = cos(rel), n: Float = sin(rel); let cy: Float = cos(yaw), sy: Float = sin(yaw)
                let sx: Float = (sun.x * cy + sun.y * sy) / sun.z, sl: Float = (sun.y * cy - sun.x * sy) / sun.z          // (how far a ray goes ahead and to the left for a metre of height)
                let kv: Float = 1 / (sunStep * Float(sunRows)), ku: Float = 1 / (sunStep * Float(sunAcross))
                let vz: Float = n * sl - c * sx, uz: Float = -n * sx - c * sl
                let v = SIMD4<Float>(c * kv, -n * kv, vz * kv, r.along * kv)
                let u = SIMD4<Float>(n * ku, c * ku, uz * ku, (r.left - sunFrom + 0.5 * sunStep) * ku)
                let j: Int = Int(r.along / sunStep), i: Int = Int((r.left - sunFrom) / sunStep); var shaded = false
                let y0: Int = max(0, min(sunRows - 1, j - 16)), y1: Int = max(0, min(sunRows - 1, j + 12)), x0: Int = max(0, min(sunAcross - 1, i - 9)), x1: Int = max(0, min(sunAcross - 1, i + 7))
                for y in y0...y1 where !shaded { for x in x0...x1 { if sunBytes[y * sunAcross + x] < 240 { shaded = true; break } } }
                return (u, v, shaded)
            }
            let a = rows(now.0, now.1); var b = a; if let c = view { b = rows(c.at ?? c.car, c.at == nil ? c.yaw : c.face) }; z.nowU = a.0; z.nowV = a.1; z.wasU = b.0; z.wasV = b.1; z.on = SIMD4<Float>(a.2 || b.2 ? 1 : 0, rear ? 1 : 0, 0, 0)
            let cy: Float = cos(now.1), sy: Float = sin(now.1); z.on2 = SIMD4<Float>(sun.x * cy + sun.y * sy, sun.y * cy - sun.x * sy, sun.z, 0)
        }
        return z
    }
    /// How much of the sun reaches a place near the car (0 to 1): the palms' and poles' shadows on the road there, and the clouds'.
    private func sunThere(_ car: SIMD3<Float>) -> ((SIMD3<Float>) -> Float) {
        let r = onRoad(car), c: Float = cos(r.yaw), n: Float = sin(r.yaw), sun: SIMD3<Float> = carShadow?.sun ?? SIMD3<Float>(0, 0, 1), t = Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 3600))
        let rows: Int = sunRows, wide: Int = sunAcross, step: Float = max(sunStep, 0.001), from: Float = sunFrom, map: [UInt8] = sunBytes, open: Float = 1 - Playback.cloud(car.x, car.y, t)
        return { (p: SIMD3<Float>) -> Float in
            var lit: Float = 1
            if rows > 0, map.count >= rows * wide {          // (a place in the air: where its ray would have come down)
                let h: Float = max(0, p.z - car.z) / max(sun.z, 0.3); let dx: Float = p.x - sun.x * h - car.x, dy: Float = p.y - sun.y * h - car.y
                let metres: Float = r.along + dx * c + dy * n, side: Float = r.left + dy * c - dx * n - from; let j: Int = Int(metres / step), i: Int = Int((side / step).rounded())
                if j >= 2, j < rows - 2, i >= 2, i < wide - 2 { let k: Int = j * wide + i, w2: Int = wide * 2; let mid: Int = Int(map[k]) * 2, beside: Int = Int(map[k - 2]) + Int(map[k + 2]), along: Int = Int(map[k - w2]) + Int(map[k + w2]); let all: Int = mid + beside + along; lit = Float(all) / 1530 }          // (a puff is a metre across)
            }
            return lit * open
        }
    }
    /// The shadows of the palms on the road round the camera move with the wind; not at speed, where nobody could see it. Off: -still-shade
    private static let stillShade: Bool = LaunchArgs.all.contains("-still-shade")
    private(set) var shadeSwayed = 0
    private func swayShade(_ enc: MTLRenderCommandEncoder, _ vp: simd_float4x4, _ format: MTLPixelFormat) {
        guard !Playback.stillShade, Playback.plantsBlow, !oldWind, !way.still, sunRows > 0, let road = sunRoad, let sun = carShadow?.sun, let sm = sampler, let look = depthLook, views.count > 2, let p = pipe("py_vert", "py_frag", format) else { return }
        let much: Float = max(0, min(1, (17 - abs(Playback.around.speed)) / 8)); if much <= 0 { return }
        let r = onRoad(lastPlace); var a = 0, b = views.count; while a < b { let m = (a + b) / 2; if views[m].s < r.along - 22 { a = m + 1 } else { b = m } }
        var at = [Float](), k = max(0, a - 1), n = 0; at.reserveCapacity(26 * 14); let ku: Float = 1 / (sunStep * Float(sunAcross)), kv: Float = 1 / (sunStep * Float(sunRows))
        while k < views.count, n < 26, views[k].s < r.along + 46 {
            let v = views[k], q0 = views[max(0, k - 1)].pos, q1 = views[min(views.count - 1, k + 1)].pos; let g = SIMD2<Float>(q1.x - q0.x, q1.y - q0.y); let w: SIMD2<Float> = g / max(simd_length(g), 0.01)
            for l: Float in [4.6, -4.6] { at += [v.pos.x - w.y * l, v.pos.y + w.x * l, v.pos.z - 1.9, (l - sunFrom + 0.5 * sunStep) * ku, v.s * kv, w.x, w.y] }
            n += 1; k += 1
        }
        if n < 2 || at.count * 4 > 4000 { return }
        struct PYU { var vp: simd_float4x4; var sun: SIMD4<Float>; var way: SIMD4<Float> }
        var u = PYU(vp: vp, sun: SIMD4<Float>(sun, Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 3600))), way: SIMD4<Float>(ku, kv, much, 7))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(look); enc.setVertexBytes(at, length: at.count * 4, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<PYU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<PYU>.stride, index: 1)
        lock.lock(); let busy: MTLTexture? = way.shadeAsked ? sunBusy : nil; lock.unlock(); enc.setFragmentTexture(busy ?? blank, index: 1)
        enc.setFragmentTexture(road, index: 0); enc.setFragmentSamplerState(sm, index: 0); enc.drawPrimitives(type: .triangleStrip, vertexStart: 0, vertexCount: n * 2); shadeSwayed += 1
    }
    /// The asphalt's stones, repairs and worn paint over the road within some 85 m of the camera (Asphalt.swift): a strip along the pictures' line, further that way where the camera looks. It reaches from the one rail's foot to the other's and no further.
    private var asphalt: Asphalt?
    private func layAsphalt(_ enc: MTLRenderCommandEncoder, _ vp: simd_float4x4, _ format: MTLPixelFormat, open: Float, early: Bool = false) {
        guard let a = asphalt, let look = depthLook, views.count > 2, let p = pipe("as_vert", "as_frag", format) else { return }
        let r = onRoad(lastPlace); let ahead: Float = camAhead.x * cos(r.yaw) + camAhead.y * sin(r.yaw); let from: Float = r.along - 48 + 36 * ahead, upTo: Float = r.along + 48 + 36 * ahead
        var lo = 0, hi = views.count; while lo < hi { let m: Int = (lo + hi) / 2; if views[m].s < from { lo = m + 1 } else { hi = m } }
        var at = [Float](), k: Int = max(0, lo - 1), n = 0; at.reserveCapacity(70 * 7); let base: Float = (r.along / 81.92).rounded(.down) * 81.92          // (small numbers: a pixel's step on the road is a millimetre)
        while k < views.count, n < 35 {
            let v: View = views[k], q0: SIMD3<Float> = views[max(0, k - 1)].pos, q1: SIMD3<Float> = views[min(views.count - 1, k + 1)].pos; let g = SIMD2<Float>(q1.x - q0.x, q1.y - q0.y); let w: SIMD2<Float> = g / max(simd_length(g), 0.01)
            for l: Float in [6.80, -3.36] { at += [v.pos.x - w.y * l, v.pos.y + w.x * l, v.pos.z - 1.9, l, v.s - base, w.x, w.y] }
            n += 1; if v.s > upTo { break }; k += 1
        }
        a.draw(enc, p, look, vp: vp, eye: lastPlace, corners: at, open: open, share: early ? 0.34 : 1)
    }
    /// How the car stands on the road the pictures show: its body as `alive` leans it (the same numbers: change them together), and the road's height
    /// and rise under it, from the pictures' own places (they were taken 1.9 m over the road, every 3 m along it).
    private func standing(_ now: (SIMD3<Float>, Float, Float, Float)) -> CarShadow.Stand {
        var body = matrix_identity_float4x4
        if !stiffCar {
            let m: Motion = Playback.motion; let p: Float = Playback.shownPitch(m.pitch), r: Float = max(-0.06, min(0.06, m.roll * 1.3)), up: Float = max(-0.05, min(0.05, m.heave * 1.3))
            let cp: Float = cos(p), sp: Float = sin(p), cr: Float = cos(r), sr: Float = sin(r); let axis: Float = 0.28
            let nose = simd_float4x4(SIMD4<Float>(cp, 0, sp, 0), SIMD4<Float>(0, 1, 0, 0), SIMD4<Float>(-sp, 0, cp, 0), SIMD4<Float>(0, 0, axis + up, 1))
            let lean = simd_float4x4(SIMD4<Float>(1, 0, 0, 0), SIMD4<Float>(0, cr, sr, 0), SIMD4<Float>(0, -sr, cr, 0), SIMD4<Float>(0, 0, 0, 1))
            let down = simd_float4x4(SIMD4<Float>(1, 0, 0, 0), SIMD4<Float>(0, 1, 0, 0), SIMD4<Float>(0, 0, 1, 0), SIMD4<Float>(0, 0, -axis, 1))
            body = nose * lean * down
        }
        var roadZ: Float = now.0.z, rise = SIMD2<Float>(0, 0), across: Float = 0, roadYaw: Float = now.1, metres: Float = -1
        do {          // (the car stands some six metres ahead of its camera: about the second picture from the one behind it; seen from in front, behind it)
            let near: Int = max(0, min(views.count - 1, pair?.0 ?? last)); var best: Int = near, bd = Float.greatestFiniteMagnitude
            for k in max(0, near - 7)..<min(views.count, near + 9) { let ex: Float = views[k].pos.x - now.0.x, ey: Float = views[k].pos.y - now.0.y; let d: Float = ex * ex + ey * ey; if d < bd { bd = d; best = k } }
            let k0: Int = max(0, best - 1), k1: Int = min(views.count - 1, best + 1)
            let a: SIMD3<Float> = views[k0].pos, along: SIMD3<Float> = views[k1].pos - a; let flat = SIMD2<Float>(along.x, along.y); let long: Float = simd_length_squared(flat)
            if k1 > k0, long > 1, long < 200, bd < 60 {
                rise = flat * (along.z / long)
                let z: Float = a.z + (now.0.x - a.x) * rise.x + (now.0.y - a.y) * rise.y - 1.9
                if abs(z - now.0.z) < 0.25 { roadZ = z }
                let one: Float = 1 / long.squareRoot(); let way2 = flat * one; let e = SIMD2<Float>(now.0.x - views[best].pos.x, now.0.y - views[best].pos.y)
                across = way2.x * e.y - way2.y * e.x; roadYaw = atan2(way2.y, way2.x); metres = max(0, views[best].s + simd_dot(way2, e))
            }
        }
        let c: Float = cos(now.1), n: Float = sin(now.1); let along = SIMD2<Float>(rise.x * c + rise.y * n, rise.y * c - rise.x * n)
        return CarShadow.Stand(place: now.0, yaw: now.1, body: body, tilt: levelCar ? SIMD2<Float>(0, 0) : along, roadZ: roadZ, rise: rise, across: across, roadYaw: roadYaw, along: metres)
    }
    /// From where the car stood when its picture was taken to where it stands now (inches): moved, turned, and leaning with its springs.
    private func move(_ c: CarView, _ now: (SIMD3<Float>, Float, Float, Float), lean: Bool) -> simd_float4x4 {
        func turn(_ yaw: Float) -> simd_float4x4 { let k = cos(yaw), s = sin(yaw); return simd_float4x4(SIMD4<Float>(k, s, 0, 0), SIMD4<Float>(-s, k, 0, 0), SIMD4<Float>(0, 0, 1, 0), SIMD4<Float>(0, 0, 0, 1)) }
        func shift(_ v: SIMD3<Float>) -> simd_float4x4 { return simd_float4x4(SIMD4<Float>(1, 0, 0, 0), SIMD4<Float>(0, 1, 0, 0), SIMD4<Float>(0, 0, 1, 0), SIMD4<Float>(v * inchesPerMetre, 1)) }
        var l = matrix_identity_float4x4
        if lean {
            let p = max(-0.03, min(0.03, now.2)), r = max(-0.04, min(0.04, now.3)); let cp = cos(p), sp = sin(p), cr = cos(r), sr = sin(r)
            l = simd_float4x4(SIMD4<Float>(cp, 0, sp, 0), SIMD4<Float>(0, 1, 0, 0), SIMD4<Float>(-sp, 0, cp, 0), SIMD4<Float>(0, 0, 0, 1)) * simd_float4x4(SIMD4<Float>(1, 0, 0, 0), SIMD4<Float>(0, cr, sr, 0), SIMD4<Float>(0, -sr, cr, 0), SIMD4<Float>(0, 0, 0, 1))
        }
        return shift(now.0) * turn(now.1) * l * turn(-c.yaw) * shift(-c.car)
    }

    // MARK: - Right round the car (24 December, "the ring"; playback/README.md)
    // The player swipes the camera round the car. Pictures that look to the left, the right and back, taken every few metres of the road from where that
    // camera stands (playback-ring/index.json: a line for each way), close the circle with the views down the road (face 0). The car itself: a picture of it every few
    // degrees, cut out, with its depth. Where the ring has no pictures the swipe is held to a small turn, and the limit opens and closes softly.
    //   -no-ring    without all this: the small turn only, the car's rear pictures alone
    //   -ring-late  the pictures come when the finger is laid down (as until 24 December, 15:00), not read ahead all the time; the circle closes before the lap line
    //   -ring-mb N  how much memory they may take with the car's own (500)
    //   -camera-by-road  behind the car the camera keeps to the road's direction (five degrees to either side at most), as before; usual: it follows the car wherever that heads
    //   -ring-tip   the camera may tip up past the upper edge of the pictures, as before
    //   -no-far-row  without the road's own views from the far lane
    //   -ring-double  a camera that stands is left between two places' pictures (as before); usual: the mix goes on to the nearer one
    /// One picture of the ring: v.s is the road's metre the car stands on.
    struct RingView { let v: View; let car: SIMD3<Float>; let yaw: Float; let size: (Int, Int); let tan: (Float, Float) }          // (size, tan: its picture's pixels and half its view across and down)
    /// The car from one side: deg, the way the camera looks (degrees to the left of the car's own heading).
    struct TurnView { let c: CarView; let deg: Float; let crop: SIMD4<Float> }
    struct RingLook { let face: Int; let a: Int; let b: Int; let w: Float }          // which view behind, which ahead (-1: none), and how far the mix is
    private var ring: [[RingView]] = [], ringLow = 0, ringSoft = false, ringFolder: URL?          // (a line for each way; the last ringLow of them look from either side steeply down at the road before the camera's feet)
    private var turns: [TurnView] = [], turnSize = (3000, 1500), turnTan: (Float, Float) = (1, 0.5)
    private var ringHeld: [String: Held] = [:], ringAsked = Set<String>(), ringKeep = Set<String>(), ringBytes = 0, ringErrors = 0, ringTick = 0, turnsAsked = false
    private var ringPipes: [Int: MTLRenderPipelineState] = [:], ringReady = false, ringFormat = MTLPixelFormat.bgra8Unorm
    private var ringNow: [RingLook]?, turnNow: Float?
    /// The car as one solid body (Body.swift), where the pictures' folder has it.
    var solid: CarBody? = nil; private(set) var real: RealCar? = nil
    /// How far the circle is open just now (0: the small turn, 1: all of it).
    private(set) var ringOpen: Float = 0
    private let freeTip = LaunchArgs.all.contains("-ring-tip"), byRoad = LaunchArgs.all.contains("-camera-by-road"), ringLate = LaunchArgs.all.contains("-ring-late"), ringDouble = LaunchArgs.all.contains("-ring-double")
    /// How many bytes of these pictures may lie in memory: half a gigabyte, and as much more as the phone has free once the road is in (700 MB are left to it), up to 1.4 (Andrew, 25 December: "we have the advantage of storage: store everything").
    private var ringMost: Int { if ringGiven > 0 { return ringGiven }; if allHeld, !LaunchArgs.all.contains("-old-warning") { return max(300_000_000, min(ringCap, ringSpare - 250_000_000)) }; return max(500_000_000, min(1_400_000_000, ringSpare)) }
    private var ringSpare = 0, ringSpareAt: Double = 0
    private func lookForRoom() {
        let t: Double = CACurrentMediaTime(); if t - ringSpareAt < 1 { return }; ringSpareAt = t; lock.lock(); let mine: Int = ringBytes; lock.unlock()
        let free: Int = Int(os_proc_available_memory()); ringSpare = free <= 0 ? 0 : mine + free - 700_000_000
    }
    private let ringGiven: Int = { if let k = LaunchArgs.all.lastIndex(of: "-ring-mb"), k + 1 < LaunchArgs.all.count, let v = Int(LaunchArgs.all[k + 1]), v >= 150 { return v * 1_000_000 }; return 0 }()
    private let ringDense = LaunchArgs.all.contains("-ring-dense"); private var ringEased = 0, ringPurse: Float = 0, farMain: [Bool] = []; private let ringRate: Float = { if let k = LaunchArgs.all.lastIndex(of: "-ring-rate"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]), v >= 20 { return v }; return 0 }()
    private var ringCalm = false, ringSix: [Bool] = [], ringHalf: [Bool] = [], ringHalfOut = false; private let ringEasy: Bool = !LaunchArgs.all.contains("-ring-all")
    private var ringMain: [Bool] = [], ringFine = true          // every place, or while driving those about 12 m apart (ringMain); changed only while no picture of the ring is in the frame
    private var ringMix: [Int: (a: Int, b: Int, now: Float)] = [:], ringStood: Double = 0, ringSaw: Double = 0, ringSwing: Float = 1, ringMiss = 0, ringMissing = false
    /// The car's place, heading and speed, and how far the camera is swung (radians): set by the game before the frame is drawn.
    struct Around { var car = SIMD3<Float>(0, 0, 0); var yaw: Float = 0; var speed: Float = 0; var swing: Float = 0; var wheels = SIMD3<Float>(0, 0, 0) }
    static var around = Around()

    private func openRing(_ f: URL) {
        guard let d = try? Data(contentsOf: f.appendingPathComponent("index.json")), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let list = j["views"] as? [[String: Any]] else { return }
        var lines = [[RingView]](repeating: [], count: 18)
        for x in list {
            guard let v = view(x), let face = (x["face"] as? NSNumber)?.intValue, face >= 1, face <= 18, let at = vec(x["car"]), let yw = x["yaw"] as? NSNumber,
                  let sz = x["size"] as? [NSNumber], sz.count == 2, let tn = x["tan"] as? [NSNumber], tn.count == 2 else { continue }
            lines[face - 1].append(RingView(v: v, car: at, yaw: yw.floatValue, size: (sz[0].intValue, sz[1].intValue), tan: (tn[0].floatValue, tn[1].floatValue)))
        }
        for k in 0..<18 { lines[k].sort { $0.v.s < $1.v.s } }
        farRow = lines[8]; for k in 10..<18 { farRow += lines[k]; lines[k] = [] }; let own: [RingView] = lines[8]; farMain = [Bool](repeating: false, count: own.count); var had: Float = -1000; for j in 0..<own.count { let next: Float = j + 1 < own.count ? own[j + 1].v.s : 1e9; if next - had > 12.5 { farMain[j] = true; had = own[j].v.s } }; lines[8] = []          // (9: the road's own views from the far lane; 11 to 18: round a car standing there)
        let low: [[RingView]] = lines.filter { ($0.first?.v.forward.z ?? 0) < -0.6 }, main: [[RingView]] = lines.filter { ($0.first?.v.forward.z ?? -1) >= -0.6 }
        guard let one = main.first, one.count >= 2, main.count >= 3, main.allSatisfy({ $0.count == one.count }) else { return }          // (every place has all its ways)
        let feet: [[RingView]] = low.filter { $0.count == one.count }; lines = main + feet; ringLow = feet.count; ringSoft = ((j["soft"] as? NSNumber)?.intValue ?? 0) > 0
        ring = lines; ringFolder = f
        // (the places to drive by: from one to the next as far as it goes without a gap of more than 12 m)
        ringHalf = one.map { $0.v.name.hasSuffix("50") }; let by: [Int] = one.indices.filter { !ringHalf[$0] }          // (26 December: places every 1.5 m; those between are for standing and rolling slowly only)
        func every(_ m: Float) -> [Bool] { var on = [Bool](repeating: false, count: one.count), taken: Float = -1000; for (n, j) in by.enumerated() { let next: Float = n + 1 < by.count ? one[by[n + 1]].v.s : 1e9; if next - taken > m { on[j] = true; taken = one[j].v.s } }; return on }
        ringMain = every(12.5); ringSix = every(6.5)
        if let ts = j["turnSize"] as? [NSNumber], ts.count == 2, let tt = j["turnTan"] as? [NSNumber], tt.count == 2, let tl = j["turn"] as? [[String: Any]] {
            turnSize = (ts[0].intValue, ts[1].intValue); turnTan = (tt[0].floatValue, tt[1].floatValue)
            for x in tl {
                guard let v = view(x), let at = vec(x["car"]), let yw = x["yaw"] as? NSNumber, let dg = x["deg"] as? NSNumber, let cr = x["crop"] as? [NSNumber], cr.count == 4 else { continue }
                turns.append(TurnView(c: CarView(view: v, car: at, yaw: yw.floatValue), deg: dg.floatValue, crop: SIMD4<Float>(cr[0].floatValue, cr[1].floatValue, cr[2].floatValue, cr[3].floatValue)))
            }
            turns.sort { $0.deg < $1.deg }; if turns.count < 8 { turns = [] }
        }
        NSLog("CELLS PLAYBACK ring: %lld places, %lld pictures of the car", Int64(ring[0].count), Int64(turns.count))
    }

    /// One picture of the ring or of the car's round, off the main thread.
    /// Where on the road the car is, in centimetres along it, as the pictures round it are named: for what fetches them from Telegram (Store.swift).
    static var placeNow = 0
    /// How far beside the driving pictures' own way the camera may be, slow or standing, before the pictures round the car take over (m). 0.4 until 26 December, 17:00: those are drawn twice as large, and a car a little beside the middle of its lane stood
    /// among ragged palms; the driving pictures of the 26th were taken from the camera's own way and have what lies behind things. -apart X
    private static let besideOld: Bool = LaunchArgs.all.contains("-beside-old")
    private static let apartMost: Float = { let a = LaunchArgs.all; if let i = a.firstIndex(of: "-apart"), i + 1 < a.count, let x = Float(a[i + 1]) { return x }; return 1.3 }()
    private var apartNow = false; private var ringAbsent: [String: Double] = [:]          // (not here yet, still on its way from Telegram: looked for again after a second and a half)
    private func loadRing(_ v: View, turn: Bool, size sz: (Int, Int) = (0, 0)) {
        guard let f = ringFolder else { return }; let name: String = v.name
        lock.lock(); if ringHeld[name] != nil || ringAsked.contains(name) { lock.unlock(); return }; ringAsked.insert(name); lock.unlock()
        ringQueue.addOperation { [weak self] in
            guard let me = self else { return }
            me.lock.lock(); let late: Bool = !turn && !me.ringKeep.contains(name); if late { me.ringAsked.remove(name) }; me.lock.unlock()
            if late { return }
            if !turn, !["-b.astc", ".astc", ".q"].allSatisfy({ FileManager.default.fileExists(atPath: f.appendingPathComponent(name + $0).path) }) {
                me.lock.lock(); me.ringAsked.remove(name); me.ringAbsent[name] = CACurrentMediaTime() + 1.5; me.lock.unlock(); return }
            autoreleasepool {
                var got: Held?; let n: Int = v.front + v.back
                let t0: Double = Playback.spent()
                if !turn, !me.oldLoad { got = me.sortedPicture(f, v, sz, soft: me.ringSoft, nearFirst: me.behindFirst) }
                else if let p = me.picture(f.appendingPathComponent(name + ".astc")), let q = try? Data(contentsOf: f.appendingPathComponent(name + ".q")), q.count == n * 20, n > 0,
                   let buf = q.withUnsafeBytes({ (raw: UnsafeRawBufferPointer) -> MTLBuffer? in raw.baseAddress.flatMap { me.device.makeBuffer(bytes: $0, length: q.count, options: .storageModeShared) } }) {
                    if turn { got = Held(picture: p, behind: p, pieces: buf, file: nil, parts: [], starts: [], front: v.front, back: v.back, bytes: p.allocatedSize + n * 20) }
                    else if let b = me.picture(f.appendingPathComponent(name + "-b.astc")), let a = me.arrange(buf, v, sz, soft: me.ringSoft, nearFirst: me.behindFirst) {
                        got = Held(picture: p, behind: b, pieces: a.0, file: nil, parts: a.1, starts: a.2, front: v.front, back: v.back, bytes: p.allocatedSize + b.allocatedSize + n * 20)
                    }
                    if let g = got { me.count(g.bytes, (0, 0, 0, Playback.spent() - t0)) }
                }
                if let g = got { me.announce(g) }
                me.lock.lock()
                if var g = got { g.born = CACurrentMediaTime(); me.ringHeld[name] = g; me.ringBytes += g.bytes; me.ringAsked.remove(name) } else { me.ringErrors += 1 }
                me.lock.unlock()
            }
        }
    }
    /// The place of the ring nearest to the car (its number in every line), and how far off along the road it is (m).
    private var ringLast = 0; private let ringFifo = LaunchArgs.all.contains("-ring-fifo"); private var ringGap: Float = 0
    private func ringPlace(_ car: SIMD3<Float>) -> (Int, Float) {
        let l: [RingView] = ring[0]; var best = min(ringLast, l.count - 1), bd = Float.greatestFiniteMagnitude
        func far(_ k: Int) -> Float { let x: Float = l[k].car.x - car.x, y: Float = l[k].car.y - car.y; return x * x + y * y }
        for k in max(0, best - 6)...min(l.count - 1, best + 6) { let d: Float = far(k); if d < bd { bd = d; best = k } }
        if bd > 40 * 40 { for k in 0..<l.count { let d: Float = far(k); if d < bd { bd = d; best = k } } }
        ringLast = best; let c: Float = cos(l[best].yaw), s: Float = sin(l[best].yaw)
        return (best, (car.x - l[best].car.x) * c + (car.y - l[best].car.y) * s)
    }
    /// One of the two ways that look past the road's own views on either side (they fill the frame's rim when the car turns): at speed they are kept from every place.
    private func besideRoad(_ q: RingView) -> Bool { let a: Float = atan2(q.v.forward.y, q.v.forward.x) - q.yaw; return cos(a) > 0.2 && q.v.forward.z > -0.6 }
    /// He swings the camera round at 300 km/h (his drive of 24 December, 21:05): what it looks at then comes from every place as well, not from every second one (six metres off, leaves were drawn out to smears).
    private var camAhead = SIMD3<Float>(1, 0, 0)
    private func camSees(_ q: RingView) -> Bool { let a: Float = atan2(q.v.forward.y, q.v.forward.x) - atan2(camAhead.y, camAhead.x); return cos(a) > 0.36 || q.v.forward.z < -0.6 && cos(a) > -0.2 }
    /// Asks for the pictures round the car, opens and closes the circle; called once a frame, before the camera is set. Gives the most the camera
    /// may be swung to either side (radians; over pi: all the way round).
    func swingRoom(car: SIMD3<Float>, speed: Float, swung: Float, dt: Float) -> Float {
        guard !ring.isEmpty, views.count >= 2 else { return Playback.swipe.round }
        let (k, off) = ringPlace(car); let l: [RingView] = ring[0]; Playback.placeNow = Int(l[k].v.s * 100); let widest: Float = 19, loops: Bool = !ringLate && ends != nil
        // how far the pictures go on, ahead and back from here (a gap of more than eighteen metres ends them; past the last place the road goes on at the first)
        var ahead: Float = -off, behind: Float = off, i = k
        while ahead < 300 {
            if i + 1 < l.count { let g: Float = l[i + 1].v.s - l[i].v.s; if g > widest { break }; ahead += g; i += 1 } else if loops { ahead += 6; i = 0 } else { break }
        }
        i = k; while i > 0, behind < 40 { let g: Float = l[i].v.s - l[i - 1].v.s; if g > widest { break }; behind += g; i -= 1 }
        let spare: Float = loops ? 10 : 3; let rest: Float = speed >= 0 ? ahead + spare : behind + spare, other: Float = speed >= 0 ? behind + spare : ahead + spare
        let time: Float = rest / max(abs(speed), 1.5); var want: Float = max(0, min(1, (time - 0.35) / 1.5)); if other < 0 || rest < 0 { want = 0 }
        // Which pictures: those round here and ahead as far as the car comes in two and a half seconds, all the time, so that they are there the moment the finger moves.
        let idle: Bool = ringLate && abs(swung) < 0.02 && abs(speed) > 8
        // every place's pictures below 120 km/h, every second place's above (and all of the two ways beside the road). To every place it may go at any time, back only while the camera looks ahead. (Until 24 December, 20:50
        // neither changed while the camera was swung round: he braked from 300 km/h with a finger on the screen, stood by the water tower, and the pictures of that very place were never asked for)
        if abs(speed) < 30 { ringFine = true } else if abs(swung) < 0.02 && abs(speed) > 34 { ringFine = ringLate }
        ringTick += 1; if abs(speed) > 8 { lock.lock(); loads.movingFor += Double(dt); lock.unlock() }
        if ringTick % 6 == 1 {
            var names = Set<String>(), ask: [(Float, RingView)] = []; let fore: Float = max(0, speed), aft: Float = max(0, -speed)
            // Fast and looking ahead (from 80 km/h, 25 December, 19:40): with every three metres' places there twice as many pictures were read, sorted and put on the GPU as in the morning, 190 a second at 300 km/h, for a look round that he mostly
            // does not take. It took three cores, the chip grew hot and slowed down: 58 to 93 frames a second and 15 to 29 ms where the same frames without them took 5.5. So then: places 12 m apart, 6 m for the ways beside the road, a sixth of the
            // far lane's row while he keeps to the near one. The moment he looks round or slows down, all of them. -ring-all: always all
            // (it begins half a second after he has let go and ends at once: a finger that trembles does not throw pictures out and fetch them again)
            let looks: Bool = abs(swung) < 0.04 && abs(speed) > (ringCalm ? 20 : 23); ringEased = looks ? ringEased + 1 : 0; let easy: Bool = ringEasy && looks && (oldLoad || ringCalm || ringEased > 10)
            if easy != ringCalm { ringCalm = easy; ringQueue.maxConcurrentOperationCount = easy ? 2 : 3; ringQueue.qualityOfService = easy ? .utility : .userInitiated }
            lookForRoom(); let much: Bool = !easy && ringMost > 900_000_000 && !ringFifo; var on: Float = min(much ? 260 : 150, (much ? 40 : 26) + fore * (much ? 3.2 : 2.5)), back: Float = min(60, (much ? 34 : 14) + aft * 2.5)          // (looking back, what he has just passed is what he sees)
            if ringLate { on = min(60, 10 + fore * 1.5); back = min(20, 10 + aft * 1.5) }
            let around: Float = l[l.count - 1].v.s - l[0].v.s + 6
            let every: Bool = oldLoad || ringDense || abs(speed) < 45          // (above 160 km/h with the camera swung every six metres: a picture has its part for a quarter of a second at least, and at 300 km/h those three metres apart were past after a thirtieth)
            if !idle, want > 0 || abs(rest) < 40 {
                for j in 0..<l.count {
                    var d: Float = l[j].v.s - l[k].v.s - off; if loops, d < -around * 0.5 { d += around } else if loops, Playback.shotJoins, d > around * 0.5, d - around > -12 { d -= around }          // (what lies before the beginning: hop)
                    if d > on + 14 || d < -back - 8 { continue }
                    if abs(speed) > (ringHalfOut ? 17 : 20) || Playback.noHalf { ringHalfOut = true; if ringHalf[j] { continue } } else { ringHalfOut = false }          // (the places between, every 1.5 m: for standing and rolling slowly, where one place leads. Faster, the pictures come in evenly along the road and three metres are past in a twentieth. -no-half)
                    let some: Bool = (ringFine && !easy) || ringMain[j]          // (one that is here and near is not taken out of a frame)
                    for line in ring where j < line.count {
                        let sees: Bool = camSees(line[j]), wanted: Bool = some || (besideRoad(line[j]) && (!easy && every || ringSix[j])) || (abs(swung) > (ringFifo ? 0.15 : 0.04) && sees && (every || ringSix[j])); if !wanted && abs(d) > 20 { continue }
                        names.insert(line[j].v.name); if wanted && d <= on && d >= -back { ask.append(((d >= 0 ? d : -d * 1.3) + (ringFifo || sees || abs(swung) < 0.04 || d >= 0 && d < 14 ? 0 : 25), line[j])) }
                    }
                }
            }
            if !noFarRow, !ringOld, !farRow.isEmpty {          // (the far lane's row, as far ahead; fast, every other one of them)
                let here: Float = l[k].v.s + off; var askFar: [(Float, RingView)] = []; let toLeft: Float = -(car.x - l[k].car.x) * sin(l[k].yaw) + (car.y - l[k].car.y) * cos(l[k].yaw), later: Float = ringFifo || toLeft > 0.8 ? 0 : 40          // (from the near lane they are not looked at yet: after those that are)
                let some: Bool = (easy || !every) && toLeft <= 0.8          // (of the far lane only its own view of the road, every 12 m, so that it is there the moment he pulls over)
                for (n, q) in farRow.enumerated() {
                    if Playback.between(q) {          // (the six ways between the six, of the places close by, while he stands or drives slowly: they are looked at the moment he swipes)
                        if abs(speed) > 20 || Playback.noTwelve { continue }; var d: Float = q.v.s - here; if loops, d < -around * 0.5 { d += around } else if loops, Playback.shotJoins, d > around * 0.5, d - around > -8 { d -= around }; let wide: Float = abs(speed) < 3 ? 10 : 16
                        if abs(d) > wide + 4 { continue }; names.insert(q.v.name); if abs(d) <= wide { askFar.append((abs(d) + (abs(swung) > 0.04 ? 0.5 : 6), q)) }; continue
                    }
                    if some, !oldLoad, !(n < farMain.count && farMain[n]) { if ringNow != nil, q.v.s - here < 20, q.v.s - here > -20 { names.insert(q.v.name) }; continue }
                    var d: Float = q.v.s - here; if loops, d < -around * 0.5 { d += around } else if loops, Playback.shotJoins, d > around * 0.5, d - around > -8 { d -= around }; if d > on + 8 || d < -back - 4 { continue }
                    names.insert(q.v.name); if d > on || d < -back || (abs(speed) > 45 && n % 2 == 1 && d > 12 && (oldLoad || !some)) || (oldLoad && easy && toLeft <= 0.8 && n % 6 != 0) { continue }; askFar.append(((d >= 0 ? d : -d * 1.3) + later, q))
                }
                ask += askFar
            }
            lock.lock(); ringKeep = names; var dead: [Held] = []
            for name in Array(ringHeld.keys) where name.hasPrefix("r") && !names.contains(name) { if let h = ringHeld.removeValue(forKey: name) { ringBytes -= h.bytes; dead.append(h) } }
            let have: Int = ringBytes; lock.unlock()
            if !dead.isEmpty { let gone = dead; dead = []; DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + 0.5) { [weak self] in self?.reuse(gone) } }
            ask.sort { $0.0 < $1.0 }; let near: Float = 14
            // (No more than thirty wait at a time, the nearest first, asked for anew every twentieth of a second: all at once they were read in the order they had been asked in, and what the camera swung to waited behind a hundred pictures
            // of the road far ahead. Reckoned with the packs' own sizes at 300 km/h, each picture four times as slow as usual: 31 % of what the camera looked at came too late, now 1 %. -ring-fifo: as before)
            lock.lock(); var waits: Int = max(0, ringAsked.count - ringErrors); lock.unlock()          // (one that could not be read stays among them)
            // (and never more than so many megabytes a second while he drives, but for what is wanted within the next moment: what lies farther off is fetched evenly, not all at once when he lays a finger down. -ring-rate N: N MB a second)
            var rate: Float = easy ? 150 : 300; if abs(speed) < 1 { rate = 600 }; if ringRate > 0 { rate = ringRate }; let more: Float = rate * 6 * dt; ringPurse = min(rate * 0.25, ringPurse + more); let paced: Bool = !oldLoad && !ringFifo, soon: Float = max(near, abs(speed) * 0.35)
            for q in ask where q.0 < near || have < ringMost { if paced, ringPurse <= 0, q.0 > soon { break }; if !ringFifo { lock.lock(); let known: Bool = ringHeld[q.1.v.name] != nil || ringAsked.contains(q.1.v.name) || (ringAbsent[q.1.v.name] ?? 0) > CACurrentMediaTime(); lock.unlock(); if known { continue }; if waits >= 30 { break }; waits += 1 }; let px: Int = q.1.size.0 * q.1.size.1, cut: Int = (q.1.v.front + q.1.v.back) * 20; ringPurse -= Float(px / 2 + cut) * 1e-6; loadRing(q.1.v, turn: false, size: q.1.size) }
            if !turnsAsked, roadAsked || drawnFor > 1.5 { turnsAsked = true; if real == nil { for q in turns { loadRing(q.c.view, turn: true) } } }          // (the car's own pictures stay, all of them; the car lit live asks for none)
        }
        // are the pictures here on the GPU? Every way needs one within reach before the circle opens
        let reach: Int = oldLoad ? 2 : 6          // (13 m to either side, however close the places stand: two places were six metres when they stood every three, and at speed only every fourth is read)
        lock.lock(); var there: Bool = ringReady && (turns.isEmpty || real != nil || turns.allSatisfy { ringHeld[$0.c.view.name] != nil })
        if there { for line in ring { var some = false; for j in max(0, k - reach)..<min(line.count, k + reach + 1) where abs(line[j].v.s - l[k].v.s - off) < 13 { if ringHeld[line[j].v.name] != nil { some = true; break } }; if !some { there = false; break } } }
        lock.unlock()
        // (a picture that is a moment late does not pull a camera back that is swung round already: only when it has been missing for a quarter of a second. Reckoned at 300 km/h with a slow phone the circle was shut an eighth of the time)
        ringGap = there ? 0 : ringGap + dt
        if !there, ringFifo || ringOpen < 0.5 || ringGap > 0.25 { if turnsAsked, abs(speed) > 3, want > 0.5, !ringMissing { ringMiss += 1 }; want = 0 }; ringMissing = !there          // (how often they came too late, for the status)
        let most: Float = 2.6 * dt; ringOpen += max(-most, min(most, want - ringOpen))          // (four tenths of a second from the small turn to the whole circle)
        let x: Float = ringOpen; let eased: Float = x * x * (3 - 2 * x)
        return Playback.swipe.round + (3.3 - Playback.swipe.round) * eased
    }
    /// Seconds since the first frame drawn from pictures (the car's round is fetched after the road's own first pictures).
    private var drawnFor: Double { return Double(framesFromViews) / 120 }

    /// Looking round: the pictures round the car were taken from seven places on the oval, some forty-seven degrees apart. Half-way between two of them the camera stands two metres from either, and what is near (plants, palms, a fence) falls apart there into
    /// pieces of both; at such a place itself every leaf is whole. So the camera passes quickly from one to the next and slowly by them, and comes to rest at one (Andrew, 26 December, 16:07: "glitchy patches, multiple images in a single plant,
    /// whole 360 degree swipe"). -no-rest: evenly, wherever the finger leaves it, as before
    private static let rests: [Float] = ([0, 72, 119, 166, 213, 260, 307, 360] as [Float]).map { $0 * Float.pi / 180 }, noRest: Bool = !LaunchArgs.all.contains("-rests")          // (26 December, 17:33, Andrew: "camera movement is not smooth, it was sticking and moving fast in position for no reason while I was swiping": the finger's way and the camera's are the same again. -rests: as from 16:09 to then)
    static func rest(_ x: Float) -> Float {
        if noRest { return x }; let turn: Float = 2 * Float.pi, whole: Float = (x / turn).rounded(.down) * turn, y: Float = x - whole
        for k in 1..<rests.count where y <= rests[k] { let a: Float = rests[k - 1], b: Float = rests[k]; let u: Float = max(0, min(1, (y - a) / (b - a))), s: Float = u * u * u * (u * (6 * u - 15) + 10); return whole + a + (b - a) * (0.25 * u + 0.75 * s) }
        return x
    }
    static func nearestRest(_ x: Float) -> Float {
        if noRest { return x }; let turn: Float = 2 * Float.pi, whole: Float = (x / turn).rounded(.down) * turn, y: Float = x - whole; var best: Float = y, d: Float = 99
        for r in rests where abs(r - y) < d { d = abs(r - y); best = r }; return whole + best
    }
    /// The camera on its oval round the car (bake.py, ring_at): how far behind the car's middle, how much lower than behind it, how much lower it looks,
    /// half of the frame across (tangent). left, right: the room to the rails on either side of the car's middle (m).
    static func oval(_ swing: Float, back: Float, left: Float, right: Float) -> (far: Float, down: Float, look: Float, tan: Float, over: Float) {
        let c: Float = cos(swing), s: Float = sin(swing), n: Float = s * s
        let room: Float = s > 0 ? right : left; let wide: Float = max(3.0, min(4.6, room)), near: Float = (4.6 - wide) / 1.15          // near: 1 with the rail 3.45 m from the car's middle
        let x: Float = c / back, y: Float = s / wide; let far: Float = 1 / sqrt(x * x + y * y); let tight: Float = min(1.2, near)
        return (far, (0.2 + 0.2 * tight) * n, 0.08 * n, 0.75 + (0.07 + 0.18 * tight) * n, max(0, 3.0 - room) * 0.7 * n)          // over: with less room still it goes over the rail
    }

    /// Does the frame need more than the pictures down the road?
    private func ringWanted(eye p: SIMD3<Float>, forward f: SIMD3<Float>, fov: Float, near best: Int) -> Bool {
        guard !ring.isEmpty, ringReady, !way.depth16 else { return false }
        let t: Double = CACurrentMediaTime(); ringLeaving = false; if ringWants(eye: p, forward: f, fov: fov, near: best) { if t - ringUntil > 0 { ringTurns += 1 }; ringUntil = t + 1.2; return true }; ringLeaving = !seaFirst; return t < ringUntil && shotsReady && !ringOld          // (once taken this way of drawing is kept for a while: it does not come and go with every touch of the wheel)
    }
    static let rimWide: Bool = LaunchArgs.all.contains("-rim-wide"); private var whyRing: (Int, Int, Int, Int) = (0, 0, 0, 0)          // (why the all-round drawing was taken: turned, tipped, beside the line, off it)
    private var ringLeaving = false, ringUntil: Double = 0; private(set) var ringTurns = 0
    private func ringWants(eye p: SIMD3<Float>, forward f: SIMD3<Float>, fov: Float, near best: Int) -> Bool {
        let v: View = views[best]; let room = turnRoom(fov); let yawOff: Float = abs(atan2(simd_dot(f, v.right), simd_dot(f, v.forward))), pitchOff: Float = abs(asin(max(-1, min(1, simd_dot(f, v.up)))))
        // (a little before the frame leaves the picture: there its rim is still empty. At speed, looking down the road, almost up to it: the lens opens with speed and the camera turns into the bends, and the dear way was taken for four
        // frames of five at 300 km/h. 25 December. -rim-wide: as before)
        let tight: Bool = !Playback.rimWide && abs(speed) > 15; let rimX: Float = tight ? 0.033 : 0.045, rimY: Float = tight ? 0.022 : 0.03
        if yawOff > room.0 - rimX { whyRing.0 += 1; return true }; if pitchOff > room.1 - rimY { whyRing.1 += 1; return true }
        let d: SIMD3<Float> = p - v.pos; if shotsReady && !ringOld && beside(p, best) > 0 { whyRing.2 += 1; return true }
        if abs(simd_dot(d, v.right)) > Playback.mostSide || abs(d.z) > Playback.mostUp { whyRing.3 += 1; return true }
        return false
    }
    /// Of one line of views the last held one the camera has passed (or is at) and the next, how far between; ways: the road's direction.
    private func among(_ list: [(Int, SIMD3<Float>)], _ p: SIMD3<Float>, _ way: SIMD2<Float>, shift: Float) -> (Int, Int, Float)? {
        var a = -1, b = -1; var da: Float = -20, db: Float = 20
        for (k, at) in list { let d: Float = (at.x - p.x) * way.x + (at.y - p.y) * way.y - shift; if d <= 0 { if d > da { da = d; a = k } } else if d < db { db = d; b = k } }
        if a < 0 && b < 0 { return nil }
        if a < 0 { return (b, -1, 0) }; if b < 0 { return (a, -1, 0) }
        return (a, b, -da / max(db - da, 0.01))
    }
    /// Which pictures show this frame: for every way that comes into it, the one behind and the one ahead, of those on the GPU.
    private func chooseRing(eye p: SIMD3<Float>, forward f: SIMD3<Float>, fov: Float) -> Bool {
        let now: Double = CACurrentMediaTime(), gone: Double = now - ringSaw; let dt: Float = Float(max(0.001, min(0.1, gone))); ringSaw = now
        if gone > 0.2 { ringMix = [:] }
        ringStood = speed < 0.25 ? ringStood + Double(dt) : 0; let parked: Bool = ringStood > 0.35 && !ringDouble
        /// The mix of one way's two places, softly: where the camera stands still it goes on to the nearer of them, so that nothing is seen double.
        func settled(_ key: Int, _ a: Int, _ b: Int, _ w: Float) -> Float {
            if ringDouble || b < 0 { ringMix[key] = nil; return b < 0 ? 0 : w }
            var from: Float = w
            if let m = ringMix[key] { if m.a == a && m.b == b { from = m.now } else if m.b == a { from = 0 } else if m.a == b { from = 1 } }
            let goal: Float = parked ? (w >= 0.5 ? 1 : 0) : w, most: Float = (parked ? 0.9 : max(1.5, speed * 1.2)) * dt
            let to: Float = from + max(-most, min(most, goal - from)); ringMix[key] = (a, b, to); return to
        }
        let (k, _) = ringPlace(Playback.around.car); let yaw: Float = ring[0][k].yaw; let way = SIMD2<Float>(cos(yaw), sin(yaw))
        let half: Float = atan(tan(fov * 0.5 * Float.pi / 180) * 2868 / 1320) + 0.035, heading: Float = atan2(f.y, f.x), swing: Float = heading - yaw; var out: [RingLook] = []
        wayAhead = SIMD3<Float>(way.x, way.y, 0)          // (the shutter's blur goes along the road here too)
        let round: Float = max(0, min(1, (abs(atan2(sin(swing), cos(swing))) - 0.12) / 0.45)); ringSwing = round * round * (3 - 2 * round)
        if ringMix[102] == nil, mixPair.0 >= 0 { ringMix[102] = (mixPair.0, mixPair.1, mixNow) }          // (the road ahead goes on as it was shown until now ...)
        func apart(_ a: Float, _ b: Float) -> Float { let d: Float = a - b; return abs(atan2(sin(d), cos(d))) }
        func mixed(_ t: Float, _ from: Float, _ to: Float) -> Float { let x: Float = max(0, min(1, (t - from) / max(to - from, 0.05))); return x * x * (3 - 2 * x) }
        lock.lock(); defer { lock.unlock() }
        for n in Array((ring.count - ringLow)..<ring.count) + Array(0..<(ring.count - ringLow)) {          // (in the order they are drawn: a later one lies over an earlier one)
            let line: [RingView] = ring[n]; let j0: Int = min(k, line.count - 1); if j0 < 0 { continue }
            let fw: SIMD3<Float> = line[j0].v.forward; if apart(heading, atan2(fw.y, fw.x)) > atan(line[j0].tan.0) + half { continue }
            var held2: [(Int, SIMD3<Float>)] = []; for j in max(0, k - 5)..<min(line.count, k + 6) where ringHeld[line[j].v.name] != nil { held2.append((j, line[j].v.pos)) }
            if let (a, b, t) = among(held2, p, way, shift: 0) { out.append(RingLook(face: n + 1, a: a, b: b, w: settled(n + 1, a, b, mixed(t, 0.3, 0.7)))) }
        }
        // the views down the road lie on top
        let near: Int = nearest(p).0, ahead: SIMD3<Float> = views[near].forward
        if apart(heading, atan2(ahead.y, ahead.x)) < atan(tanH) + half {
            var held2: [(Int, SIMD3<Float>)] = []; for j in max(0, near - 5)...min(views.count - 1, near + 5) where held[views[j].name] != nil { held2.append((j, views[j].pos)) }
            // (three times: under all the other ways those from 3 and 7 m further back, which reach nearer to the camera's feet)
            var under: Int = out.filter { $0.face > ring.count - ringLow }.count
            for back: Float in [-7, -3] where abs(atan2(sin(swing), cos(swing))) > 0.1 {
                if let (a, b, t) = among(held2, p, way, shift: back) { out.insert(RingLook(face: 0, a: a, b: b, w: settled(back < -5 ? 100 : 101, a, b, mixed(t, self.way.from, self.way.to))), at: under); under += 1 }
            }
            if let (a, b, t) = among(held2, p, way, shift: 0) { let w: Float = settled(102, a, b, mixed(t, self.way.from, self.way.to)); out.append(RingLook(face: 0, a: a, b: b, w: w)); if b >= 0 { mixNow = w; mixPair = (a, b) } }          // (... and back)
        }
        if out.isEmpty { return false }
        ringNow = out; return true
    }
    /// From which side is the car seen (degrees, 0: from behind)? Nothing where its rear pictures alone will do.
    private func chooseTurn(eye p: SIMD3<Float>) {
        guard !turns.isEmpty, !liveCar else { return }
        let a = Playback.around; let to: Float = atan2(a.car.y - p.y, a.car.x - p.x); var d: Float = (to - a.yaw) * 180 / Float.pi; d = d.truncatingRemainder(dividingBy: 360); if d < 0 { d += 360 }
        let off: Float = min(d, 360 - d); if off < 5 { return }
        lock.lock(); let there: Bool = turns.allSatisfy { ringHeld[$0.c.view.name] != nil }; lock.unlock()
        if there || real != nil { turnNow = d }
    }
    /// How far the rear pictures are still both there (from 5 to 8 degrees they come down to the nearer one, at 14 it goes), and how far the others are over them.
    private func rearShare(_ d: Float) -> Float { let off: Float = min(d, 360 - d); return off >= 14 ? 0 : max(0.001, min(1, (8 - off) / 3)) }
    private func roundShare(_ d: Float) -> Float { let off: Float = min(d, 360 - d); return max(0, min(1, (off - 8) / 6)) }

    // ---- Each picture weighed by itself (sh_* in the shaders). -ring-new: on; without it they are laid over one another by depth, as before; -ring-most N: at most so many pictures a frame (8)
    /// One picture of this frame: v, its pixels and tangents, on the GPU; share: how much it counts; loss: how much its drawn-out spots lose (0 to 1).
    private struct Shot { let v: View; let h: Held; let size: (Int, Int); let tan: (Float, Float); var share: Float; let loss: Float; var leads: Bool = false; var side = 0; var come: Float = 1 }          // (side: 0 this world, 1 the beginning beyond the end, -1 the end before the beginning: hop)
    private var farRow: [RingView] = []          // the road's own views once more, 3.2 m further to the left: -no-far-row
    private let behindFirst: Bool = !LaunchArgs.all.contains("-gpu-old") && !LaunchArgs.all.contains("-no-gpu-behind") && !LaunchArgs.all.contains("-ring-old")
    private let noFarRow = LaunchArgs.all.contains("-no-far-row")
    private var shotsNow: [Shot] = [], shotPipes: [Int: MTLRenderPipelineState] = [:], shotsReady = false, shotSeen: [String: Double] = [:], shotSharp: Float = 4, shotTiles: [MTLTexture] = []
    private let shotsNearest = LaunchArgs.all.contains("-shots-nearest")
    private let allSay = LaunchArgs.all.contains("-all-say")          // (a picture that could not see a thing hides it all the same, as until 25 December, 07:00: sh_seen)
    private let evenRest = LaunchArgs.all.contains("-even-rest")          // (where the nearest picture sees nothing all others count alike, as until 25 December, 07:00)
    private let ringOld = LaunchArgs.all.contains("-ring-old")          // (the new drawing is on since its films of 24 December, 17:33: 120 frames a second, 95 of 100 under 6.6 ms)
    private let shotMost: Int = { if let k = LaunchArgs.all.lastIndex(of: "-ring-most"), k + 1 < LaunchArgs.all.count, let v = Int(LaunchArgs.all[k + 1]), v >= 3 { return v }; return 5 }()
    /// Which pictures show this frame and how much each counts: the nearer to the camera it was taken the more, with the fourth power; the first one left out counts nought, so
    /// that none comes or goes at once. A camera that stands comes to rest on the nearest ones, so that nothing is seen double.
    private func chooseShots(eye p: SIMD3<Float>, forward f: SIMD3<Float>, fov: Float, near best: Int, dt: Double) -> Bool {
        guard softPack, ringSoft, ring.count > ringLow else { return false }
        let now: Double = CACurrentMediaTime(), gone: Double = now - ringSaw; ringSaw = now; if gone > 0.2 { shotSeen = [:]; shotSharp = 4 }
        ringStood = speed < 0.25 ? ringStood + dt : 0; let sharp: Float = ringDouble ? 4 : (Playback.shotsGlide ? (ringStood > 0.35 ? 12 : 5) : (ringStood > 0.35 ? 24 : 8)), step: Float = Float(dt) * (Playback.shotsGlide ? 5 : 24);          // (two pictures taken equally far off show a post at two places a hand apart: the nearer one alone, but for a moment between them)
        shotSharp += max(-step * 3, min(step, sharp - shotSharp))
        let half: Float = atan(tan(fov * 0.5 * Float.pi / 180) * 2868 / 1320) + 0.035, heading: Float = atan2(f.y, f.x); let k: Int = ringPlace(Playback.around.car).0; let yaw: Float = ring[0][k].yaw; wayAhead = SIMD3<Float>(cos(yaw), sin(yaw), 0)
        func apart(_ a: Float, _ b: Float) -> Float { let d: Float = a - b; return abs(atan2(sin(d), cos(d))) }
        func soft(_ x: Float) -> Float { let q: Float = max(0, min(1, x)); return q * q * (3 - 2 * q) }
        let own: SIMD3<Float> = views[best].forward; let swung: Float = apart(heading, atan2(own.y, own.x)); ringSwing = soft((swung - 0.12) / 0.45); shotTurned = swung          // (from where the road's own views look, nine degrees to the left of the road: until 24 December, 21:00 it was measured from the road, and a camera looking straight ahead was taken for one turned a third of the way)
        // (a camera that looks down the road sees the two views down the road, mixed as ever; the others only fill what those do not show, and come in as it turns)
        let turned: Float = max(soft((swung - 0.10) / 0.25), beside(p, best)); let reach: Float = 13
        struct One { var place: SIMD2<Float>? = nil; var turn: Float = 9; var aside: Bool = false; var side: Int = 0; let v: View; let h: Held; let size: (Int, Int); let tan: (Float, Float); let far: Float; let low: Bool; let road: Int; let gap: Float; var count: Float = 0 }
        var all: [One] = []; let more: Float = Playback.shotsNear ? 0 : 0.45          // (one that looks a little past the frame's edge, taken from beside, may have what is close by there: a leader is asked)
        lock.lock()
        let few: Int = ringHalf.contains(true) ? 10 : 5, line0: Int = lineNear(p); for line in ring { for j0 in (k - few)..<(k + few + 1) {
            let side: Int = j0 < 0 ? -1 : (j0 >= line.count ? 1 : 0); if side != 0 && (side != line0 || line.count < 12) { continue }; let j: Int = j0 - side * line.count
            let before: Float = j > 0 ? line[j].v.s - line[j - 1].v.s : 0, after: Float = j + 1 < line.count ? line[j + 1].v.s - line[j].v.s : 0; let gap: Float = max(3, min(6, max(before, after)))          // (since the evening of 25 December every three metres, where the pictures between have come)
            let q: RingView = side == 0 ? line[j] : hop(line[j], side); let d: Float = simd_length(q.v.pos - p); if d >= reach { continue }
            let off1: Float = apart(heading, atan2(q.v.forward.y, q.v.forward.x)) - atan(q.tan.0) - half; if off1 > more { continue }
            guard let h = ringHeld[q.v.name], h.starts.count == 17 else { continue }; all.append(One(place: SIMD2<Float>(q.car.x, q.car.y), aside: off1 > 0, side: side, v: q.v, h: h, size: q.size, tan: q.tan, far: d, low: q.v.forward.z < -0.6, road: -1, gap: gap))
        } }
        var row: [(q: RingView, side: Int)] = []; if !noFarRow { for q in farRow where abs(q.v.pos.x - p.x) < reach && abs(q.v.pos.y - p.y) < reach { row.append((q: q, side: 0)) }; if line0 != 0 { for q in line0 > 0 ? farEnds.0 : farEnds.1 { row.append((q: hop(q, line0), side: line0)) } } }
        if !noFarRow { for (q, side) in row {
            let d: Float = simd_length(q.v.pos - p), off1: Float = apart(heading, atan2(q.v.forward.y, q.v.forward.x)) - atan(q.tan.0) - half; if d >= reach || off1 > more { continue }
            guard let h = ringHeld[q.v.name], h.starts.count == 17 else { continue }; let side0: Float = atan2(q.v.forward.y, q.v.forward.x) - q.yaw, side1: Float = atan2(sin(side0), cos(side0))          // (which way it looks, from the road's)
            all.append(One(place: SIMD2<Float>(q.car.x, q.car.y), turn: side1, aside: off1 > 0, side: side, v: q.v, h: h, size: q.size, tan: q.tan, far: d, low: q.v.forward.z < -0.6, road: -1, gap: 6))
        } }
        for j in max(0, best - 5)...min(views.count - 1, best + 5) {
            let v: View = views[j]; let d: Float = simd_length(v.pos - p); if d >= reach || apart(heading, atan2(v.forward.y, v.forward.x)) > atan(tanH) + half { continue }
            guard let h = held[v.name], h.starts.count == 17 else { continue }; all.append(One(v: v, h: h, size: size, tan: (tanH, tanV), far: d, low: false, road: j, gap: 3))
        }
        // (the beginning's own views beyond the end: numbered on from the last)
        if line0 > 0 { for j in 0..<4 {
            let v: View = hop(views[j], 1); let d: Float = simd_length(v.pos - p); if d >= reach || apart(heading, atan2(v.forward.y, v.forward.x)) > atan(tanH) + half { continue }
            guard let h = held[v.name], h.starts.count == 17 else { continue }; all.append(One(side: 1, v: v, h: h, size: size, tan: (tanH, tanV), far: d, low: false, road: views.count + j, gap: 3))
        } }
        if line0 != 0, lineHeld() { joinSeen = now }          // (nothing has to be hidden at the line: Drive.swift)
        let lead: (at: SIMD2<Float>, left: Bool)? = Playback.shotsNear ? nil : leadingPlace(k)
        lock.unlock()
        var beyond: [One] = []; if more > 0 { beyond = all.filter { $0.aside && !$0.low }; all.removeAll { $0.aside } }
        all.sort { $0.far < $1.far }; if all.count < 2 { return false }
        let e: Float = shotSharp
        func close(_ d: Float) -> Float { return pow(0.8 / (d + 0.4), e) }; func wide(_ d: Float) -> Float { return pow(0.8 / (d + 0.4), 4) }          // (wide: what the others keep in any case, so that where the nearest has a hole the next one that sees the place is shown, never the filler)
        // How much each counts, 0 to 1: the nearer the more. Fast, that made the pictures change places within one or two frames, fourteen times a second at 300 km/h: up to nine tenths of what is seen in a single
        // frame (reckoned over the kilometre, the camera swung to 40, 90, 150 and -90 degrees). So from 30 to 100 km/h on it goes over to what the road's own views always did: along the road each picture comes in evenly from the place
        // before it to its own and goes out evenly to the next (at most 18 hundredths a frame at 300 km/h); across it still the nearest. Where a place is missing its neighbours reach over the gap. -shots-nearest: as before
        let quick: Float = shotsNearest ? 0 : soft((speed - 8) / 20); let along: SIMD3<Float> = wayAhead
        func passing(_ q: One) -> Float {
            let to: SIMD3<Float> = q.v.pos - p; let a: Float = abs(simd_dot(to, along)), side2: Float = max(0, simd_length_squared(to) - a * a), gap: Float = q.gap          // (the road's own views stand every three metres, all others every six: the far lane's row too. Taken for three, it gave way to the near lane's views between any two of its places)
            let s: Float = 1 + side2 / 2.56; return (max(0, 1 - a / gap) + 0.06 * max(0, 1 - a / (2.1 * gap))) / (s * s)
        }
        if quick > 0 {
            var most: Float = 1e-6; for q in all where !q.low { most = max(most, passing(q)) }
            let first: Float = all.first { !$0.low }?.far ?? all[0].far; let c0: Float = max(close(first), 1e-20), w0: Float = max(wide(first), 1e-20)
            for k in all.indices { let q: One = all[k]; let still: Float = e > 4 ? 0.97 * close(q.far) / c0 + 0.03 * wide(q.far) / w0 : wide(q.far) / w0; all[k].count = q.low ? 0 : still * (1 - quick) + quick * passing(q) / most }
            all.sort { a, b in a.low != b.low ? a.low : (a.low ? a.far < b.far : a.count > b.count) }
        }
        // The nearest ones, and as many more as it takes until every part of the frame, from its left edge to its right, is looked at by two of them. (24 December, 22:00: the five nearest often looked all to one side:
        // the frame's edge was a grey wall, though a picture of that place lay in memory.)
        // (Fast, the pictures come in evenly along the road, none is hidden by a nearer one, and every one of them costs its whole frame: four in all, and two looks at each part of the frame; with one look, as this morning, a rail 4 m off was gone for one to three frames wherever one picture's frame ended and the next one's began: the films of 25 December, 10:06. -shots-many: as before)
        let lean: Bool = quick > 0.5 && !Playback.shotsMany; let enough: Int = 2, cap: Int = lean ? 7 : 8, lowMost: Int = lean ? 1 : 2
        let every: [One] = all
        // One place leads (25 December, evening: "the same tree with three or four images keeps on building up and one disappearing"). Until now whatever was taken nearest to the CAMERA led, and the camera runs five metres to and fro on its oval as he swipes:
        // within one swing a plant was shown by three or four pictures taken metres apart, one after the other. Now the pictures taken round the CAR's nearest place lead, wherever the camera looks, each in its own part of the circle, and they change only
        // when the car goes on to the next place. All others show only what those do not see (or see drawn out to more than some three times its size), the nearest first. -shots-near: as before
        var leadNames = Set<String>(); var first1: [String: Float] = [:], also: [One] = [], seesAll: Int = 0          // (the leaders' and the fillers' shares)
        if let one = lead, quick < 0.5 {
            let car: SIMD2<Float> = SIMD2<Float>(Playback.around.car.x, Playback.around.car.y), home: SIMD2<Float> = car - SIMD2<Float>(wayAhead.x, wayAhead.y) * 6          // (home: where the camera is when it looks down the road)
            var ahead: String = "", ad: Float = 3.3
            for q in every where !q.low && q.side == oneSide { let isLeft: Bool = q.v.name.hasPrefix("r9"); if one.left ? !isLeft : q.road < 0 { continue }; let d: Float = one.left ? simd_distance(q.place ?? home, car) : simd_distance(SIMD2<Float>(q.v.pos.x, q.v.pos.y), home); if d < ad { ad = d; ahead = q.v.name } }
            var sees = [Int](repeating: 0, count: 72), fills: Float = 0.15, spots: [SIMD2<Float>] = []
            for r: Float in [4.5, 9, 10000] { for b in 0..<24 { let to: Float = heading + half * (Float(b) / 11.5 - 1); spots.append(SIMD2<Float>(p.x + cos(to) * r, p.y + sin(to) * r)) } }
            func brings(_ q: One) -> Bool {          // (at 4.5 m, at 9 m and far off, each part of the frame by two pictures)
                let looks: Float = atan2(q.v.forward.y, q.v.forward.x), c: Float = cos(looks), sn: Float = sin(looks), edge: Float = tan(atan(q.tan.0) - 0.02); var new = false
                for b in 0..<72 {
                    let x: Float = spots[b].x - q.v.pos.x, y: Float = spots[b].y - q.v.pos.y; let on: Float = x * c + y * sn, off: Float = y * c - x * sn
                    if on > 0.5, abs(off) < on * edge { if sees[b] < 2 { new = true }; sees[b] += 1; seesAll += 1 }
                }
                return new
            }
            // (between the road's own view and the first of the six ways to either side the pictures of the frame's outer edges lead, 35 degrees off the road, where one was taken near by)
            var edgeL: String = "", edgeR: String = "", el: Float = 3.4, er: Float = 3.4
            for q in every + beyond where !q.low && q.side == oneSide && abs(q.turn) > 0.35 && abs(q.turn) < 0.78 && !q.v.name.hasPrefix("r9") { guard let at = q.place else { continue }; let d: Float = simd_distance(at, car); if q.turn > 0 { if d < el { el = d; edgeL = q.v.name } } else if d < er { er = d; edgeR = q.v.name } }
            // (26 December, evening: twelve ways round the car, twenty-three degrees apart, where the six between have come (RING 43d50964). There the one nearest to the camera counts most and gives way evenly to the next as it swings on;
            // of the others only those are taken that look where not yet two do. With six alone each kept its own part of the circle, and half way between two what stands close by was drawn out over two metres)
            let twelve: Bool = !Playback.noTwelve && every.contains { !$0.low && ($0.v.name.hasSuffix("01") || $0.v.name.hasSuffix("02")) && simd_distance($0.place ?? home, one.at) < 0.3 }; var nearest1: Float = 1e9
            
            // (27 December, 23:20, Andrew: "the torn strip, it is happening with everything". Only the pictures of the one place the car is nearest to led, and half way between two places the camera stood a hand from a picture of the other one, which
            // was laid under one taken a metre and a half away: the tank's ladder and braces in shreds, specks beside every crown, white dashes along the rail. And every second picture of the two corners, 0.2 m left of the middle, just missed the
            // 0.2 m asked for. So the one nearest to the camera leads, whichever place it belongs to, and gives way evenly to the next; the pictures of the frame's edges and the road's own view count by their nearness too. -leads-by-place: as before)
            let anyPlace: Bool = twelve && !Playback.leadsByPlace, atPlace: Float = anyPlace ? 0.3 : 0.2
            func leads1(_ q: One) -> Bool { guard let at = q.place, !q.v.name.hasPrefix("r9"), q.side == oneSide else { return false }; let d: Float = simd_distance(at, one.at); return d < atPlace || (anyPlace && d < 4.2) }
            func byNear(_ q: One) -> Float { let n: Float = min(1, (nearest1 + 0.25) / (q.far + 0.25)); return 0.2 + 0.8 * n * n * n * n }
            if twelve { for q in every where !q.low && leads1(q) { nearest1 = min(nearest1, q.far) } }
            for q in every + beyond where !q.low {
                if twelve, leads1(q), let at = q.place, q.v.name != edgeL, q.v.name != edgeR {
                    if simd_distance(at, one.at) >= atPlace && q.far > nearest1 + 0.6 { continue }          // (of the other places only what is as near as that)
                    let fresh: Bool = brings(q); if !fresh && q.far > nearest1 + 0.6 { continue }; first1[q.v.name] = byNear(q); leadNames.insert(q.v.name); if q.aside { also.append(q) }; continue
                }
                if q.v.name == edgeL || q.v.name == edgeR { let before: Int = seesAll; _ = brings(q); if q.aside && seesAll == before { continue }; first1[q.v.name] = anyPlace ? byNear(q) : 0.94; if anyPlace { leadNames.insert(q.v.name) }; if q.aside { also.append(q) } } else if q.v.name == ahead { first1[q.v.name] = anyPlace ? min(0.9, byNear(q)) : 0.9; if anyPlace { leadNames.insert(q.v.name) }; _ = brings(q) } else if let at = q.place, simd_distance(at, one.at) < 0.2, !q.v.name.hasPrefix("r9") {
                    let face: Float = Float(Int(q.v.name.dropFirst().prefix(1)) ?? 0); let before: Int = seesAll; _ = brings(q); if q.aside && seesAll == before { continue }; first1[q.v.name] = 1 - 0.005 * face; if q.aside { also.append(q) } }          // (never two of them alike: which of two comes first must not turn on where the camera is)
            }
            if Playback.shotsFixed > 0 {
                // (26 December: "multiple images disappearing and appearing, teleporting". The fillers were asked in the order in which they lie from the CAMERA, and so many as this very frame needed: in the middle of a swipe two of them changed places and rocks,
                // leaves and posts came or went in one frame. Now their order and their share hang on the car's place alone: the places before and behind it, the nearer first; the frame only leaves out those that look elsewhere. Measured on the phone's own
                // pictures, a degree of swipe at a time: changes that no movement explains 1.07 -> 0.012 % of the picture, the worst 12.8 -> 0.11 %. -shots-choose: as before)
                var fixed: [(String, Float)] = []; let way2 = SIMD2<Float>(wayAhead.x, wayAhead.y)
                for q in every where !q.low && (q.side == oneSide || oneSide == 1 || line0 < 0) && first1[q.v.name] == nil {          // (where the end leads, the beginning fills nothing: it stood in the end's sky in squares; the other way round it must, for the beginning's first place has nothing taken behind it)
                    guard let at = q.place else { continue }; let to: SIMD2<Float> = at - one.at; let d: Float = simd_length(to); if d > 6.6 { continue }
                    let ahead2: Bool = simd_dot(to, way2) > 0; let side: Float = d < 0.5 ? 0 : (ahead2 ? 0 : -1); let main: Bool = q.v.name.hasSuffix("00") || q.v.name.hasSuffix("50"), edge: Bool = abs(q.turn) > 0.35 && abs(q.turn) < 0.78
                    let rank: Float = max(0, 2 * d / 3 + side) + (q.side == oneSide ? 0 : 3) + (main ? 0 : (edge ? 0.5 : 1)) + 0.02 * Float(Int(q.v.name.dropFirst().prefix(1)) ?? 0); fixed.append((q.v.name, 0.15 * pow(0.45, rank)))
                }
                fixed.sort { $0.1 != $1.1 ? $0.1 > $1.1 : $0.0 < $1.0 }; let room: Int = max(0, min(Playback.shotsFixed, easeNow >= 5 ? 7 : 99) - first1.count, twelve ? 1 : 0); var taken1: [(String, Float)] = Array(fixed.prefix(room))
                // (the picture down the road is the only one that sees a wedge right beside straight ahead: with nine it fell off the list at some places, and 4.5 % of the frame was empty there. Counted over 33 m, ten looks each: 0.75 -> 0.10 %, with ten pictures 0.04 %)
                if room > 0, let far1 = fixed.first(where: { $0.0.dropFirst().hasPrefix("9") }), !taken1.contains(where: { $0.0 == far1.0 }) { taken1[taken1.count - 1] = far1 }
                for f in taken1 { first1[f.0] = f.1 }
            } else { for q in every where !q.low && first1[q.v.name] == nil { if first1.count >= 8 { break }; if brings(q) { first1[q.v.name] = fills; fills *= 0.4 } } }
        }
        let ones: Bool = !first1.isEmpty; if ones != oneWas { oneWas = ones; oneUntil = now + 0.5 }
        // (Andrew, 25 December: assets vanish as he looks round. Two pictures side by side see everything far off, but the camera stands beside where they were taken, and between them, close by, is a wedge that neither looks into: a rail had
        // a gap there and a pole was cut off, while the pictures of the next place, which show both, were left out because the direction was counted as seen twice. So each direction is also asked for at 4.5 m, where the rails stand. -near-any: as before)
        let nearBy: [Float] = Playback.nearAny ? [] : [4.5, 9]; var nearSeen = [Bool](repeating: false, count: 48)          // (4.5 m: the near side's rail; 9 m: the far side's rail and its poles)
        var seenBy = [Int](repeating: 0, count: 24), taken = 0; let mostNow: Int = lean ? min(4, shotMost) : shotMost; var lows = 0
        if ones { all = all.filter { q in if q.low { lows += 1; return lows <= lowMost }; return first1[q.v.name] != nil || (turned < 1 && q.road >= 0 && abs(q.road - best) <= 1) }; all += also } else { all = all.filter { q in
            if q.low { lows += 1; return lows <= lowMost }          // (the road itself comes from its own sheet: two of them for the verge at the car's feet are enough)
            let dir: Float = heading - atan2(q.v.forward.y, q.v.forward.x), az: Float = atan2(sin(dir), cos(dir)), wide: Float = atan(q.tan.0) - 0.07; var news = false, sees = [Int]()
            for b in 0..<24 { let at: Float = half * (Float(b) / 11.5 - 1); if abs(at + az) < wide { sees.append(b); if seenBy[b] < enough { news = true } } }
            var close = [Int]()
            if !nearBy.isEmpty {
                let looks: Float = atan2(q.v.forward.y, q.v.forward.x), c: Float = cos(looks), sn: Float = sin(looks), edge: Float = tan(atan(q.tan.0) - 0.02), dx: Float = p.x - q.v.pos.x, dy: Float = p.y - q.v.pos.y
                for b in 0..<48 where b / 24 < nearBy.count && !nearSeen[b] {
                    let way: Float = heading + half * (Float(b % 24) / 11.5 - 1), r: Float = nearBy[b / 24], x: Float = dx + cos(way) * r, y: Float = dy + sin(way) * r
                    let on: Float = x * c + y * sn, off: Float = y * c - x * sn; if on > 0.5, abs(off) < on * edge { close.append(b) }
                }
            }
            if taken >= mostNow { if (!news && close.isEmpty) || taken >= cap + (nearBy.isEmpty ? 0 : 1) { return false } }
            taken += 1; for b in sees { seenBy[b] += 1 }; for b in close { nearSeen[b] = true }; return true
        } }
        let main: [Float] = all.filter { !$0.low }.map { $0.far }.sorted(); let most: Int = shotMost, cut: Float = main.count > most ? main[most] : reach
        let counts: [Float] = all.filter { !$0.low }.map { $0.count }; let countLeast: Float = counts.count > most ? counts[most] : 0, countFull: Float = max((counts.first ?? 1) - countLeast, 1e-6)
        let wideLeast: Float = wide(cut), wideFull: Float = max(wide(main.first ?? 0), 1e-20)
        let next: Float = main.count > 1 ? main[1] : (main.first ?? 0); func floor0(_ d: Float) -> Float { return way.rank ? max(4e-5, 3e-3 * min(1, pow((next + 0.4) / (d + 0.4), e))) : (evenRest ? 3e-3 : max(1e-3, 0.035 * min(1, pow((next + 0.4) / (d + 0.4), e)))) }          // (rank: beyond the second nearest it falls as the nearness does)
        let least: Float = close(cut), full: Float = max(close(main.first ?? 0), 1e-20); var pairA = -1, pairB = -1
        if let (a, b, t) = stand(p, views, near: best) { pairA = a; pairB = b; if turned < 1 { setMix(a, b, t, dt) } }
        var out: [Shot] = [], seen: [String: Double] = [:]
        for q in all {
            let steady: Float = max(0, wide(q.far) - wideLeast) / wideFull
            var s: Float = q.low ? min(1, steady) * 0.05 : (e > 4 ? 0.97 * max(0, close(q.far) - least) / full + 0.03 * steady : steady); if quick > 0, !q.low { s = max(0, q.count - countLeast) / countFull }; if ones, !q.low { s = first1[q.v.name] ?? 1e-3 } else if !q.low { s = max(s, floor0(q.far)) }          // (whoever sees a place counts more than the filler; beside a nearer one it counts nought: under SH_LEAST. Where the nearest picture does not look, the next nearest alone: four of them, each as much as the other, made poles and trunks see-through, laid sea over the rail and smeared the flowers)
           
            // (one that has just come from the disk comes in over a fifth of a second)
            let since: Double = shotSeen[q.v.name] ?? (shotSeen.isEmpty ? now - 1 : now); seen[q.v.name] = since; s *= max(0.001, soft(Float(now - (quick > 0.5 || ones ? q.h.born : since)) * 5))          // (fast, all come in by their place: only one that came too late from the disk has to fade in; counted from when it was first chosen, a picture at 300 km/h was behind the camera before it was whole)
            if turned < 1 {
                var plain: Float = 2e-2 * s; if q.road >= 0 && q.road == pairA { let w: Float = 1.03 - mixNow; plain = shotsNearest ? w * w : w } else if q.road >= 0 && q.road == pairB { let w: Float = 0.03 + mixNow; plain = shotsNearest ? w * w : w }          // (as pf_mix has it, so that nothing jumps when the one way of drawing takes over from the other)
                if line0 > 0 { let back: Float = simd_dot(views[views.count - 1].pos - p, wayAhead), over: Float = soft((5 - back) / 4.2); if q.road == views.count { plain = max(plain, over) } else if q.side == 0 { plain *= 1 - over } }          // (hop)
                s = plain + (s - plain) * turned
            }
            if s <= 1e-9 { continue }
            out.append(Shot(v: q.v, h: q.h, size: q.size, tan: q.tan, share: s, loss: turned, leads: (first1[q.v.name] ?? 0) > 0.5 || leadNames.contains(q.v.name), side: q.side))
        }
        shotSeen = seen; if out.isEmpty { return false }
        // (Andrew, 25 December: parked, as he swipes, a plant "is one image and becomes another". Where both pictures see a leaf they agree; what only one of them saw changed within three frames as the camera went by. Now no picture's part
        // in the frame changes faster than in about a quarter of a second, and one that is no longer chosen goes out as softly. -shots-snap: as before)
        let step1: Float = Float(dt) * 4; shotOne = max(0, min(1, shotOne + max(-step1, min(step1, (ones ? 1 : 0) - shotOne)))); if turned < shotOne { shotOne = turned }
        // (a leader that comes into the frame as the camera turns is there whole at its rim: it did not take another one's place)
        let same: Bool = ones && simd_distance(lead?.at ?? SIMD2<Float>(1e6, 0), oneAt) < 0.2; if !same { oneAt = lead?.at ?? SIMD2<Float>(1e6, 0); oneFrom = now }; let calm1: Bool = ones && now - oneFrom > 0.6 && now > oneUntil
        if Playback.shotsGlide, quick < 0.5 || now < oneUntil {
            let late1: Double = now - 0.3, k: Float = gone > 0.2 || glide.isEmpty ? 1 : 1 - exp(-Float(dt) / 0.12); var top: Float = 1e-9; for q in out where q.v.forward.z > -0.6 { top = max(top, q.share) }
            var next: [String: Float] = [:]; for i in out.indices { let want: Float = out[i].share / top, was: Float = glide[out[i].v.name] ?? (calm1 && (want > 0.5 ? Playback.leadsAtOnce || (!glideSaw.contains(out[i].v.name) && out[i].h.born < late1) : Playback.shotsFixed > 0) ? want : 0); let now: Float = max(was + (want - was) * k, min(want, 3e-3)); out[i].share = now; next[out[i].v.name] = now }
            var more: Int = 0; for q in every where !q.low && (more < 2 || q.side != oneSide) { let was: Float = (glide[q.v.name] ?? 0) * (1 - k); if was < 0.02 || next[q.v.name] != nil { continue }; next[q.v.name] = was; more += 1; out.append(Shot(v: q.v, h: q.h, size: q.size, tan: q.tan, share: was, loss: turned, leads: q.side != oneSide, side: q.side)) }
            glide = next
        } else if !Playback.shotsNear { glide = [:]; var top: Float = 1e-9; for q in out where q.v.forward.z > -0.6 { top = max(top, q.share) }; for q in out { glide[q.v.name] = q.share / top } } else if !glide.isEmpty { glide = [:] }
        // (Standing or rolling, 26 December, noon: as the camera turns, a picture that leads comes in or falls out while it still stands beside the frame, and with it the last of the nine that fill: a rail went from white to grey, leaves came and
        // went under a crown, in one frame. The largest changes in the standing films of 10:36; drawn again from the same camera with the pictures of the frame before, all of it is theirs. So each comes in and goes out over a fifth of a second, laid
        // over the others: come. Where the car comes to another place the glide above does it. Only with -fills-soft)
        if !Playback.fillsAtOnce, ones, same, speed < 8, gone < 0.2, line0 == 0 {
            let step3: Float = Float(dt) * 5; var next3: [String: Shot] = [:], gone3: Int = 0; let chosen = Set(all.map { $0.v.name })          // (with the camera down the road also its own two views, which are mixed as ever)
            out.removeAll { $0.v.forward.z > -0.6 && !chosen.contains($0.v.name) && fading[$0.v.name] != nil }          // (those that go: below)
            for i in out.indices where out[i].v.forward.z > -0.6 && chosen.contains(out[i].v.name) {
                let n: String = out[i].v.name; out[i].come = min(1, (fading[n]?.come ?? (fading.isEmpty || first1[n] == nil ? 1 : 0)) + step3); next3[n] = out[i]
            }
            let going: [Shot] = fading.values.filter { !chosen.contains($0.v.name) && $0.come > step3 }.sorted { $0.share > $1.share }; lock.lock()
            for q in going where gone3 < 3 && (ringHeld[q.v.name] ?? held[q.v.name]) != nil { var x: Shot = q; x.come -= step3; gone3 += 1; next3[q.v.name] = x; out.append(x) }
            lock.unlock(); fading = next3
        } else { fading = [:]; if !Playback.fillsAtOnce, ones { for q in out where q.v.forward.z > -0.6 && all.contains(where: { $0.v.name == q.v.name }) { fading[q.v.name] = q } } }
        glideSaw = Set(every.map { $0.v.name })
        // (how soft the mix is: of the pictures that look one way, and all the ways together; pb_blur)
        var ways: [String: (Float, Float)] = [:]; for q in out where q.v.forward.z > -0.6 { let key: String = String(q.v.name.prefix(q.v.name.hasPrefix("r") ? 2 : 1)); let had = ways[key] ?? (0, 0); let part: Float = (q.leads ? q.share : q.share * (1 - shotOne)) * q.come; ways[key] = (had.0 + part, had.1 + part * part) }          // (the fillers are not mixed with a leader, so they make nothing softer)
        var sum: Float = 0, soft2: Float = 0; for (_, x) in ways where x.0 > 0 { sum += x.0; soft2 += x.0 * max(0, 2 * (1 - x.1 / (x.0 * x.0))).squareRoot() }; shotDull = sum > 0 ? 0.14 * min(1, soft2 / sum) : 0
        out.sort { $0.share > $1.share }; oneWorld = true; oneSea = 1; oneFirst = 0; oneTop = 1
        if line0 != 0 {          // (the two worlds are not the same: one goes over into the other as a whole (encodeShots), this one's own live sea with it)
            var tops: [Int: Float] = [:]; for q in out where q.v.forward.z > -0.6 { tops[q.side] = max(tops[q.side] ?? 0, q.share) }          // (how much of the one, how much of the other; the larger first, by all its own rules, then the other over it)
            oneFirst = tops.max { $0.value < $1.value }?.key ?? oneSide; oneTop = tops[oneFirst] ?? 1; let own = out.filter { $0.side == oneFirst }, other = out.filter { $0.side != oneFirst }
            oneWorld = !other.contains { $0.v.forward.z > -0.6 && $0.share > 0.04 }; out = own + other
            var here1: Float = 0, all1: Float = 1e-9; for q in out where q.v.forward.z > -0.6 && q.share > 0.04 { all1 += q.share; if q.side == 0 { here1 += q.share } }; oneSea = here1 / all1
        }
        shotsNow = out; ringNow = []; return true
    }
    /// How much the far lane's row counts for a camera there: 0 up to 0.3 m left of the road's own row, 1 from 1.2 m on; 0 where its pictures are not in memory.
    private static let shotsNear: Bool = LaunchArgs.all.contains("-shots-near"), shotsMixed: Bool = LaunchArgs.all.contains("-shots-mixed")
    private var shotOne: Float = 0, oneWas = false, oneUntil: Double = 0, oneAt = SIMD2<Float>(1e6, 0), oneFrom: Double = 0, onePlace: (at: SIMD2<Float>, left: Bool)? = nil          // (shotOne: 1 while one place leads, 0 with the camera down the road and fast)
    private lazy var leftPlaces: [(at: SIMD2<Float>, names: [String])] = {          // (the far lane's places that were taken all the way round)
        var o: [(at: SIMD2<Float>, names: [String])] = []
        for q in farRow where !q.v.name.hasPrefix("r9") && !Playback.between(q) && q.v.forward.z > -0.6 { let at = SIMD2<Float>(q.car.x, q.car.y); if let i = o.firstIndex(where: { simd_distance($0.at, at) < 0.2 }) { o[i].names.append(q.v.name) } else { o.append((at: at, names: [q.v.name])) } }
        return o.filter { $0.names.count >= 6 }
    }()
    /// The place whose pictures lead: the one nearest to the car that is in memory all the way round; another only when it is nearer by a third of a metre. (With the lock held.) k: the near lane's nearest place.
    private func leadingPlace(_ k: Int) -> (at: SIMD2<Float>, left: Bool)? {
        let car = SIMD2<Float>(Playback.around.car.x, Playback.around.car.y); var best: (at: SIMD2<Float>, left: Bool)? = nil, bd: Float = 7; let ways: Int = ring.count - ringLow
        func look(_ at: SIMD2<Float>, _ left: Bool, _ whole: () -> Bool) {
            var d: Float = simd_distance(at, car); if let o = onePlace, simd_distance(o.at, at) < 0.2 { d -= 0.35 }; if d < bd, whole() { bd = d; best = (at: at, left: left) }
        }
        for j in max(0, k - 2)..<min(ring[0].count, k + 3) { look(SIMD2<Float>(ring[0][j].car.x, ring[0][j].car.y), false) { for i in 0..<ways where ringHeld[ring[i][j].v.name] == nil { return false }; return true } }
        oneSide = 0; let line0: Int = lineNear(lastPlace), n: Int = ring[0].count          // (over the line: hop)
        if line0 != 0, n > 12 { for i0 in 0..<4 { let j: Int = line0 > 0 ? i0 : n - 1 - i0; let at: SIMD3<Float> = hop(ring[0][j].car, line0), was: Float = bd; look(SIMD2<Float>(at.x, at.y), false) { for i in 0..<ways where ringHeld[ring[i][j].v.name] == nil { return false }; return true }; if bd < was { oneSide = line0 } } }
        if !noFarRow { for q in leftPlaces where abs(q.at.x - car.x) < 7 && abs(q.at.y - car.y) < 7 { let was: Float = bd; look(q.at, true) { for n in q.names where ringHeld[n] == nil { return false }; return true }; if bd < was { oneSide = 0 } } }
        onePlace = best; return best
    }
    /// Where the leading place's picture nearest to `eye` was taken (Drive.swift, snapEye); nil: none within three metres, or at the lap line.
    func spot(eye: SIMD3<Float>) -> SIMD3<Float>? {
        guard !ring.isEmpty, ringReady, !ringOld else { return nil }; let k: Int = ringPlace(Playback.around.car).0; lock.lock(); defer { lock.unlock() }
        guard let one = onePlace, oneSide == 0 else { return nil }; var best: SIMD3<Float>? = nil, bd: Float = 3.0
        func look(_ q: RingView) { let d: Float = simd_distance(SIMD2<Float>(q.v.pos.x, q.v.pos.y), SIMD2<Float>(eye.x, eye.y)); if d < bd { bd = d; best = q.v.pos } }
        if one.left { for q in farRow where !q.v.name.hasPrefix("r9") && q.v.forward.z > -0.6 && simd_distance(SIMD2<Float>(q.car.x, q.car.y), one.at) < 0.2 { look(q) } }
        else { for j in max(0, k - 2)..<min(ring[0].count, k + 3) where simd_distance(SIMD2<Float>(ring[0][j].car.x, ring[0][j].car.y), one.at) < 0.2 { for i in 0..<(ring.count - ringLow) where j < ring[i].count { look(ring[i][j]) } } }
        if !one.left, !Playback.noTwelve { for q in farRow where Playback.between(q) && ringHeld[q.v.name] != nil && simd_distance(SIMD2<Float>(q.car.x, q.car.y), one.at) < 0.3 { look(q) } }
        return best
    }
    /// One of the six ways between the six, a hand to the left of the lane's middle: their names end in 01.   -no-twelve: they are left out
    private static func between(_ q: RingView) -> Bool { return q.v.name.hasSuffix("01") || q.v.name.hasSuffix("02") }          // (02: the two corners ahead, 18 and 333.5 degrees)
    private static let noTwelve: Bool = LaunchArgs.all.contains("-no-twelve"); private static let leadsByPlace: Bool = LaunchArgs.all.contains("-leads-by-place")
    private var oneWorld = true, oneFirst = 0, oneTop: Float = 1, oneSea: Float = 1          // (is only one side of the line on the screen, and how much of what is there is this side's)
    private var oneSide = 0          // (which side of the line the leading place lies on: hop)
    /// Are the last place and the first one here all the way round? (With the lock held.)
    private func lineHeld() -> Bool {
        let n: Int = ring[0].count; for i in 0..<(ring.count - ringLow) { if ringHeld[ring[i][0].v.name] == nil || ringHeld[ring[i][n - 1].v.name] == nil { return false } }; return true
    }
    // (what the last frame looked into: one of these that comes to lead takes another one's place, and one just read from the disk was not there: they come in softly; only what the turning camera brings into the frame is whole at once.
    // Until 26 December, noon the pictures of the frame's outer edges, which go from place to place at other moments than the one that leads, changed in one frame below some 18 km/h. Only with -fills-soft)
    private static let fillsAtOnce: Bool = LaunchArgs.all.contains("-fills-hard"); private var fading: [String: Shot] = [:]          // (the pictures of the last frame, and how far each has come in)
    private var glideSaw: Set<String> = []; private static let leadsAtOnce: Bool = LaunchArgs.all.contains("-fills-hard")          // (soft since 26 December, 18:00: the whole circle filmed on the phone at 325 m: the largest change in one frame 8.5 % of the picture at once, 1.4 % softly)
    private static let nearAny: Bool = LaunchArgs.all.contains("-near-any")
    /// So many pictures a frame while the car stands or rolls slowly, chosen by the car's place alone (-shots-fixed N; -shots-choose or 0: as until 26 December)
    private static let noHalf: Bool = LaunchArgs.all.contains("-no-half")
    private static let noVeil: Bool = LaunchArgs.all.contains("-no-veil")
    private static let shotsFixed: Int = { let a: [String] = LaunchArgs.all; if a.contains("-shots-choose") { return 0 }; if let k = a.lastIndex(of: "-shots-fixed"), k + 1 < a.count, let n = Int(a[k + 1]) { return max(0, min(16, n)) }; return 7 }()
    private static let shotsGlide: Bool = !LaunchArgs.all.contains("-shots-snap"); private var glide: [String: Float] = [:]          // (each picture's part in the last frame)
    private static let besideNear: Bool = LaunchArgs.all.contains("-beside-near"), shotsMany: Bool = LaunchArgs.all.contains("-shots-many")
    /// (over a third of a second: when the far lane's pictures came off the disk while the car stood there, the whole road changed its tint in one frame, 25 December, 11:30; -shots-snap: at once)
    private var besideNow: (Float, Double, SIMD3<Float>) = (0, 0, SIMD3<Float>(repeating: 1e9))
    private func beside(_ p: SIMD3<Float>, _ best: Int) -> Float {
        let want: Float = besideWant(p, best); if !Playback.shotsGlide { return want }
        let now: Double = CACurrentMediaTime(), gone: Float = Float(now - besideNow.1), far: Bool = simd_distance(p, besideNow.2) > 8 || gone > 0.5
        let most: Float = gone * 3, x: Float = far ? want : besideNow.0 + max(-most, min(most, want - besideNow.0)); besideNow = (x, now, p); return x
    }
    private func besideWant(_ p: SIMD3<Float>, _ best: Int) -> Float {
        guard !farRow.isEmpty, !noFarRow else { return 0 }
        let v: View = views[best]; let left: Float = -simd_dot(p - v.pos, v.right)
        // (at speed only from 1.3 m on: the road's own two views bear that much and cost a third. Since the far lane has its pictures everywhere, a hand's breadth to the left was enough for the dear way of drawing: 82 frames a second at 300 km/h, 25 December, 08:58. -beside-near: as before)
        let quick: Float = Playback.besideNear ? 0 : max(0, min(1, (abs(speed) - 8) / 12)); let from: Float = Playback.besideOld ? 0.3 + 1.0 * quick : 1.0 + 1.3 * quick; if left < from { return 0 }          // (26 December, 17:00: 0.3 and 1.3. From 234 to 302 km/h a car 1.2 m to the left of its lane was shown the older pictures of the far row at 58 % sharpness, and then the new ones again: like pictures that load late. -beside-old)
        lock.lock(); let there: Bool = farRow.contains { $0.v.name.hasPrefix("r9") && abs($0.v.pos.x - p.x) < 7 && abs($0.v.pos.y - p.y) < 7 && ringHeld[$0.v.name] != nil }; lock.unlock(); if !there { return 0 }
        let x: Float = min(1, (left - from) / 0.9); return x * x * (3 - 2 * x)
    }
    private func warmShots(_ format: MTLPixelFormat) {
        guard !ringOld, let lib = library else { return }
        let cut: String = LaunchArgs.all.contains("-no-under") ? "sh_cut_f" : "sh_under_f"
        let kinds: [(String, String)] = [("pf_still", "sh_plain_f"), ("pf_wind", "sh_plain_f"), ("pf_sea", "sh_sea_f"), ("pf_cut", cut), ("pf_cutwind", cut), ("pf_back", "sh_back_f"), ("pf_cut", "sh_edge_f"), ("pf_cutwind", "sh_edge_f")]
        let tile: [MTLPixelFormat] = [format, .rgba16Float, .rgba8Unorm, .rg16Float]; var made: [Int: MTLRenderPipelineState] = [:]
        func build(_ vert: String, _ frag: String, rim: Bool, writes: [Int]) throws -> MTLRenderPipelineState {
            var r: Bool = rim, no: Bool = false; let cv = MTLFunctionConstantValues(); cv.setConstantValue(&r, type: .bool, index: 4); cv.setConstantValue(&no, type: .bool, index: 5)
            let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: vert); d.fragmentFunction = try lib.makeFunction(name: frag, constantValues: cv); d.depthAttachmentPixelFormat = .depth32Float
            for i in 0..<4 { d.colorAttachments[i].pixelFormat = tile[i]; let part: MTLColorWriteMask = i == 3 && !frag.hasSuffix("lay") && !frag.hasPrefix("rd") ? .green : .all; d.colorAttachments[i].writeMask = writes.contains(i) ? part : [] }
            return try device.makeRenderPipelineState(descriptor: d)
        }
        do {
            for kind in 0..<8 { for rim in [false, true] { made[kind * 2 + (rim ? 1 : 0)] = try build(kinds[kind].0, kinds[kind].1, rim: rim, writes: [2, 3]) } }
            made[16] = try build("sh_all", "sh_lay", rim: false, writes: [0, 1, 2, 3]); made[17] = try build("sh_all", "sh_end", rim: false, writes: [0]); made[18] = try build("rd_vert", "rd_frag", rim: false, writes: [1, 3]); made[19] = try build("sh_all", "wt_frag", rim: false, writes: [1])
            for rim in [false, true] { made[rim ? 21 : 20] = try build("pf_farback", "sh_far_f", rim: rim, writes: [2, 3]) }
            if !Playback.noFront { for (k, vert, frag) in [(0, "pf_still", "sn_plain_f"), (1, "pf_wind", "sn_plain_f"), (3, "pf_cut", "sn_cut_f"), (4, "pf_cutwind", "sn_cut_f"), (6, "pf_cut", "sn_edge_f"), (7, "pf_cutwind", "sn_edge_f")] { for rim in [false, true] { made[Playback.frontKey + k * 2 + (rim ? 1 : 0)] = try build(vert, frag, rim: rim, writes: [0]) } } }
        } catch {
            NSLog("CELLS PLAYBACK ring shots: %@", "\(error)"); lock.lock(); why = "ring shots: \(error)"; ringErrors += 1; lock.unlock(); return
        }
        lock.lock(); shotPipes = made; shotsReady = true; lock.unlock()
    }
    /// The scenery of such a frame, in a pass of its own: `colour` gets it, `far` its depth (as the other passes have it).
    private func encodeShots(_ cb: MTLCommandBuffer, colour: MTLTexture, far: MTLTexture, vp: simd_float4x4, ground: Float, clock: Float, gust: SIMD4<Float>, breeze: Float, tide: Float, keepFar: Bool) -> Bool {
        lock.lock(); let pipes2 = shotPipes; lock.unlock(); guard !shotsNow.isEmpty, let ib = indices, let sm = sampler, let lay = pipes2[16], let end = pipes2[17], let dw = depthWrite else { return false }
        if let q = shotTileSets[colour.width], q.count == 3, q[0].height == colour.height { shotTiles = q }
        if shotTiles.count != 3 || shotTiles[0].width != colour.width || shotTiles[0].height != colour.height {
            shotTiles = []
            for f: MTLPixelFormat in [.rgba16Float, .rgba8Unorm, .rg16Float] {
                let o = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: f, width: colour.width, height: colour.height, mipmapped: false); o.usage = .renderTarget; o.storageMode = .memoryless
                guard let x = device.makeTexture(descriptor: o) else { return false }; shotTiles.append(x)
            }
            shotTileSets[colour.width] = shotTiles
        }
        if depthFar == nil { let z = MTLDepthStencilDescriptor(); z.depthCompareFunction = .always; z.isDepthWriteEnabled = true; depthFar = device.makeDepthStencilState(descriptor: z) }
        guard let free = depthFar, let look = depthLook else { return false }
        let rp = MTLRenderPassDescriptor(); rp.colorAttachments[0].texture = colour; rp.colorAttachments[0].loadAction = .clear; rp.colorAttachments[0].clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0); rp.colorAttachments[0].storeAction = .store
        for i in 0..<3 { let c: MTLRenderPassColorAttachmentDescriptor = rp.colorAttachments[i + 1]; c.texture = shotTiles[i]; c.loadAction = .clear; c.storeAction = .dontCare; c.clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0) }
        rp.depthAttachment.texture = far; rp.depthAttachment.loadAction = .clear; rp.depthAttachment.storeAction = keepFar ? .store : .dontCare;          // (only the shutter asks for it)
        rp.depthAttachment.clearDepth = 1
        let wide: Int = shotSize.0, high: Int = shotSize.1; rp.renderTargetWidth = wide; rp.renderTargetHeight = high          // (the part of the picture that is in use: glideRoom)
        PassClock.mark(cb, rp, "scenery, round"); guard let enc = cb.makeRenderCommandEncoder(descriptor: rp) else { return false }; enc.setViewport(MTLViewport(originX: 0, originY: 0, width: Double(wide), height: Double(high), znear: 0, zfar: 1)); enc.setScissorRect(MTLScissorRect(x: 0, y: 0, width: wide, height: high))
        enc.label = "round the car"; enc.setCullMode(.none); enc.setFragmentSamplerState(sm, index: 0); let calm: Bool = breeze < 0.01, still0: Bool = tide < 0.01, flat: Bool = still0 && seaSheet == nil          // (with the live sea the pictures' water only lies level: Sea.swift does the rest)
        if let r = roadSheet, let first = pipes2[18], shotTurned > 0.10 || Playback.roadAlways { r.draw(enc, first, free, vp: vp, eye: SIMD3<Float>(eyeNow.x, eyeNow.y, eyeNow.z), far: Playback.roadFar * max(shotsNearest ? 0.25 : 0.1, min(1, (shotTurned - 0.10) / 0.35)), clock: clock, cloud: gust.y > 1.5 ? gust.w : 0) }
        var ways: [SIMD4<Float>] = Playback.axes(vp, Float(wide), Float(high)); let apart: Bool = Playback.seaApart && seaSheet != nil && pipes2[19] != nil && !still0; ways[2].w = apart ? 1 : 0
        var frames: [SIMD4<Float>] = []; for q in shotsNow.prefix(16) { frames.append(SIMD4<Float>(q.v.pos, q.v.forward.z < -0.6 || q.side != oneFirst || q.come < 1 ? 0 : 1)); frames.append(SIMD4<Float>(q.v.forward, 0)); frames.append(SIMD4<Float>(q.v.right / q.tan.0, 0)); frames.append(SIMD4<Float>(q.v.up / q.tan.1, 0)) }
        enc.setFragmentBytes(&frames, length: frames.count * 16, index: 4); enc.setFragmentBytes(&ways, length: 48, index: 6)
        var poles: [SIMD4<Float>] = oneSide == 0 ? Playback.columnsNear(eyeNow.x, eyeNow.y) : [SIMD4<Float>(0, 0, 0, 0)]          // (the other side of the line has other poles: hop)
        enc.setFragmentBytes(&poles, length: poles.count * 16, index: 7)
        shotsLean = way.leanShots && speed > (shotsLean ? 26 : 30); let lean: Bool = shotsLean; var shown = [Bool](repeating: false, count: 24)          // (which parts of the frame, from its left edge to its right, a better picture shows already)
        let headed: Float = atan2(ways[0].y, ways[0].x), halfFrame: Float = atan(simd_length(SIMD3<Float>(ways[1].x, ways[1].y, ways[1].z)))
        func brings(_ q: Shot) -> Bool {
            if q.v.forward.z < -0.6 { return false }; let off: Float = headed - atan2(q.v.forward.y, q.v.forward.x); let az: Float = atan2(sin(off), cos(off)), reach: Float = atan(q.tan.0) - 0.07; var news = false
            for b in 0..<24 { let at: Float = halfFrame * (Float(b) / 11.5 - 1); if abs(at + az) < reach { if !shown[b] { news = true }; shown[b] = true } }; return news
        }
        let turnOf: [Int] = shotsNow.indices.filter { shotsNow[$0].come >= 1 } + shotsNow.indices.filter { shotsNow[$0].come < 1 }          // (what is still coming in, or going, last: over the others)
        let whole: Int = shotsNow.reduce(0) { $0 + ($1.come >= 1 ? 1 : 0) }
        for (place, n) in turnOf.enumerated() {
            let q: Shot = shotsNow[n]
            let guesses: Bool = !lean || brings(q); let eye = SIMD4<Float>(eyeNow.x, eyeNow.y, eyeNow.z, allSay || lean || n > 14 || q.side != oneFirst ? -1 : Float(n)), whole1: Bool = q.side != oneFirst          // (the other world's: no thing in it is one of this one's, so it is mixed in as it is: hop)
            var says: [SIMD4<Float>] = [eye, SIMD4<Float>(whole1 && !oneWorld ? 0.04 : 0.04 + 0.46 * shotOne, Playback.shotsMixed || whole1 ? 0 : shotOne, oneWorld ? 0.04 + 1.21 * shotOne : 0.04, 1 - q.come), SIMD4<Float>(oneWorld ? (whole == shotsNow.count ? 1 : 2) : oneTop, Float(min(n, 15)), whole1 && !oneWorld ? 1 : 0, 0)]; enc.setFragmentBytes(&says, length: 48, index: 5)          // (z: the other world shows nothing where this one has a gap: hop)
            var u: U = ringUniforms(q.v, vp, q.size, q.tan, nearer: 1); u.q = gust; u.eye = SIMD4<Float>(eyeNow.x, eyeNow.y, eyeNow.z, eyeNow.w * (1 + ringSwing)); u.r = SIMD4<Float>(clock, ground, breeze, seaSheet == nil ? tide : tide * (1 - seaIn * oneSea)); u.up.w = Playback.seaSquares || seaSheet == nil || still0 ? 0 : 1; u.q.x = way.rank ? 0.2 : 1          // (the filler's weight: under the least that a picture has which sees the place)
            let frame: Frame? = way.cull ? Frame(u.clip, vp, bend: Bend.off ? nil : Bend(u)) : nil; var g = SIMD4<Float>(q.share * 64, 0.02, q.leads ? 2 + q.loss : q.loss, turnOf[(place + 1)...].reduce(Float(0)) { max($0, shotsNow[$1].share) } * 64)          // (64: so that sixteen bits hold the filler's small weights too)
            enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&g, length: 16, index: 2)
            enc.setVertexBuffer(q.h.pieces, offset: 0, index: 0); enc.setDepthStencilState(dw); var drawn = false, box = Reach(u, vp, Float(wide), Float(high)); box.all = !way.boxed
            for (from, upTo) in [(0, 4), (5, 5), (6, 7)] {
                if from == 5 && !guesses { continue }
                enc.setFragmentTexture(from == 5 ? q.h.behind : q.h.picture, index: 0)
                for grp in (from * 2)..<(upTo * 2 + 2) {
                    let lo: Int = q.h.starts[grp], hi: Int = q.h.starts[grp + 1]; if lo == hi { continue }
                    var kind: Int = grp / 2; if calm { kind = kind == 1 ? 0 : (kind == 4 ? 3 : (kind == 7 ? 6 : kind)) }; if flat && kind == 2 { kind = 0 }
                    guard let pipe2 = pipes2[(kind == 5 && way.behind ? 20 : kind * 2) + grp % 2] else { continue }
                    var run = -1, runEnd = 0, begun = false
                    func send() { if run < 0 { return }; if !begun { begun = true; enc.setRenderPipelineState(pipe2) }; drawPieces(enc, ib, run, runEnd - run); drawn = true }
                    for k in lo..<hi {
                        let part: Part = q.h.parts[k]; if let f = frame, !f.shows(part) { continue }; if !box.all { box.add(part) }
                        if run >= 0 && part.first - runEnd <= 40 { runEnd = part.first + part.count; continue }
                        send(); run = part.first; runEnd = part.first + part.count
                    }
                    send()
                }
            }
            if drawn {          // (outside the box nothing was drawn, and there taking it in would change nothing)
                let part: MTLScissorRect? = box.rect; if let r = part { enc.setScissorRect(r) }; let share: Double = part.map { Double($0.width * $0.height) / Double(wide * high) } ?? 1; laidIn += share; laidOf += 1
                enc.setDepthStencilState(free); enc.setRenderPipelineState(lay); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
                if part != nil { enc.setScissorRect(MTLScissorRect(x: 0, y: 0, width: wide, height: high)) }
            }
        }
        // (tested against nothing: where one good picture had shut the depth the live sea was never drawn, and the pictures' own flat one stayed: until 25 December, 10:55)
        if let s = seaSheet, let wet = pipes2[19], !still0 { s.draw(enc, wet, apart ? free : look, axes: ways, eye: SIMD3<Float>(eyeNow.x, eyeNow.y, eyeNow.z), clock: clock, live: seaIn * oneSea, cloud: gust.y > 1.5 ? gust.w : 0, guess: way.rank ? 4e-4 : 0.012) }
        enc.setFragmentBytes(&ways, length: 48, index: 2)
        var hole = SIMD4<Float>(0, 0, 0, -1), pa: MTLTexture? = blank, pb: MTLTexture? = blank; if let r = real, let (a, b, t) = r.around(SIMD3<Float>(eyeNow.x, eyeNow.y, eyeNow.z)) { let at: SIMD3<Float> = r.stands; hole = SIMD4<Float>(eyeNow.x - at.x, eyeNow.y - at.y, eyeNow.z - at.z - 0.75, t); pa = a; pb = b; enc.setFragmentSamplerState(r.wrap, index: 1) } else { enc.setFragmentSamplerState(sm, index: 1) }
        enc.setFragmentBytes(&hole, length: 16, index: 3); enc.setFragmentTexture(pa, index: 1); enc.setFragmentTexture(pb, index: 2); enc.setFragmentTexture(oneSky ?? blank, index: 3)
        var roadRight = SIMD4<Float>(0, 0, 0, 0); let nearest: Int = pair?.0 ?? last; if nearest >= 0, nearest < views.count { let q: SIMD3<Float> = views[nearest].right, n: Float = (q.x * q.x + q.y * q.y).squareRoot(); if n > 0.5 { roadRight = SIMD4<Float>(q.x / n, q.y / n, 0, 1) } }; enc.setFragmentBytes(&roadRight, length: 16, index: 4)
        enc.setDepthStencilState(free); enc.setRenderPipelineState(end); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        if !Playback.noFront, !lean, oneWorld, shotsNow.count > 1 {          // (what stands before it: sn_*)
            enc.setDepthStencilState(dw)
            for q in shotsNow where q.side == oneFirst {
                guard let own: (pieces: MTLBuffer, parts: [Part], starts: [Int]) = Playback.allFront ? (pieces: q.h.pieces, parts: q.h.parts, starts: q.h.starts) : q.h.wood else { continue }
                var u: U = ringUniforms(q.v, vp, q.size, q.tan, nearer: 0.89); u.q = gust; u.eye = SIMD4<Float>(eyeNow.x, eyeNow.y, eyeNow.z, eyeNow.w * (1 + ringSwing)); u.r = SIMD4<Float>(clock, ground, breeze, seaSheet == nil ? tide : tide * (1 - seaIn * oneSea)); u.up.w = Playback.seaSquares || seaSheet == nil || still0 ? 0 : 1
                let frame = Frame(u.clip, vp, bend: Bend.off ? nil : Bend(u)); var g = SIMD4<Float>(0, 0.02, 0, 0)
                enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&g, length: 16, index: 2); enc.setVertexBuffer(own.pieces, offset: 0, index: 0); enc.setFragmentTexture(q.h.picture, index: 0)
                for kind0 in [0, 1, 3, 4, 6, 7] { for rim in 0..<2 {
                    let lo: Int = own.starts[kind0 * 2 + rim], hi: Int = own.starts[kind0 * 2 + rim + 1]; if lo == hi { continue }; let kind: Int = calm ? (kind0 == 1 ? 0 : (kind0 == 4 ? 3 : (kind0 == 7 ? 6 : kind0))) : kind0
                    guard let p = pipes2[Playback.frontKey + kind * 2 + rim] else { continue }; var run = -1, runEnd = 0, begun = false
                    func send() { if run < 0 { return }; if !begun { begun = true; enc.setRenderPipelineState(p) }; drawPieces(enc, ib, run, runEnd - run) }
                    for k in lo..<hi { let part: Part = own.parts[k]; if part.h1 <= 0.012 || !frame.shows(part) { continue }; if run >= 0 && part.first == runEnd { runEnd += part.count; continue }; send(); run = part.first; runEnd = part.first + part.count }
                    send()
                } }
            }
        }
        enc.endEncoding(); return true
    }
    private static func ringKey(_ kind: Int, _ rim: Bool, _ second: Bool) -> Int { return kind * 4 + (rim ? 2 : 0) + (second ? 1 : 0) }
    private func warmRing(_ format: MTLPixelFormat) {
        lock.lock(); ringReady = false; shotsReady = false; ringFormat = format; lock.unlock()
        guard let lib = library else { return }; let device = self.device
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            let kinds: [(String, String)] = [("pf_still", "rg_plain_f"), ("pf_wind", "rg_plain_f"), ("pf_sea", "rg_sea_f"), ("pf_cut", "rg_cut_f"), ("pf_cutwind", "rg_cut_f"), ("pf_back", "rg_back_f"), ("pf_cut", "rg_edge_f"), ("pf_cutwind", "rg_edge_f")]
            var made: [Int: MTLRenderPipelineState] = [:]
            do {
                for kind in 0..<8 { for rimNo in 0..<2 { for toNo in 0..<2 {
                    var rim: Bool = rimNo == 1, second: Bool = toNo == 1; let cv = MTLFunctionConstantValues()
                    cv.setConstantValue(&rim, type: .bool, index: 4); cv.setConstantValue(&second, type: .bool, index: 5)
                    let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: kinds[kind].0); d.fragmentFunction = try lib.makeFunction(name: kinds[kind].1, constantValues: cv)
                    d.colorAttachments[0].pixelFormat = format; d.colorAttachments[1].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
                    if second { d.colorAttachments[0].writeMask = [] } else { d.colorAttachments[1].writeMask = [] }
                    made[Playback.ringKey(kind, rim, second)] = try device.makeRenderPipelineState(descriptor: d)
                } } }
            } catch {
                NSLog("CELLS PLAYBACK ring shaders: %@", "\(error)")
                if let me = self { me.lock.lock(); me.why = "ring shaders: \(error)"; me.ringErrors += 1; me.lock.unlock() }
                return
            }
            guard let me = self else { return }
            me.lock.lock(); if me.ringFormat == format { me.ringPipes = made; me.ringReady = true }; me.lock.unlock(); me.warmShots(format)
        }
    }

    /// A stored view's uniforms (as scene() in encode), for a picture of any size.
    private func ringUniforms(_ v: View, _ vp: simd_float4x4, _ sz: (Int, Int), _ tn: (Float, Float), nearer: Float) -> U {
        let k: Float = 39.3700787, W = Float(sz.0), H = Float(sz.1); let z0: Float = 0.2, z1: Float = 0.8
        var u = U(vp: vp, pos: SIMD4<Float>(v.pos * k, 1), right: SIMD4<Float>(v.right, 0), up: SIMD4<Float>(v.up, 0), forward: SIMD4<Float>(v.forward, 0),
                  size: SIMD4<Float>(W, H, tn.0, tn.1), p: SIMD4<Float>(grow, z0, z1, 12 * nearer), q: SIMD4<Float>(1, 0, 0, 0), r: SIMD4<Float>(0, 0, 0, 0))
        let sx: SIMD3<Float> = v.right * (2 * tn.0 / W * k), sy: SIMD3<Float> = v.up * (-2 * tn.1 / H * k)
        var c0: SIMD4<Float> = vp * SIMD4<Float>(sx, 0), c1: SIMD4<Float> = vp * SIMD4<Float>(sy, 0), c2: SIMD4<Float> = vp * u.pos, c3: SIMD4<Float> = vp * SIMD4<Float>(v.forward * k, 0)
        let z: Float = z0 + z1
        c0.z = z * c0.w; c1.z = z * c1.w; c2.z = z * c2.w - z1 * u.p.w; c3.z = z * c3.w
        u.clip = simd_float4x4(columns: (c0, c1, c2, c3)); return u
    }
    /// The scenery with the camera swung round the car, from every way that comes into the frame, into the tile's two colours.
    private func drawRing(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, ground: Float, clock: Float, gust: SIMD4<Float>, breeze: Float, tide: Float) {
        let calm: Bool = breeze < 0.01, flat: Bool = tide < 0.01
        guard let looks = ringNow, let ib = indices else { return }
        // the pictures of this frame: (view, its picture's size and tangents, on the GPU, order, share)
        struct Part2 { let v: View; let h: Held; let sz: (Int, Int); let tn: (Float, Float); let nearer: Float; let share: Float; let soft: Bool }
        var first: [Part2] = [], second: [Part2] = []; lock.lock(); let pipes2 = ringPipes
        for (n, l) in looks.enumerated() {
            let more: Float = pow(1.03, Float(n)); let down: Bool = l.face == 0
            let feet: Float = l.face > ring.count - ringLow ? 0.05 : 1          // (what the others see of the road counts for more)
            func one(_ k: Int) -> (View, Held)? {
                if k < 0 { return nil }
                let v: View = down ? views[k] : ring[l.face - 1][k].v; guard let h = down ? held[v.name] : ringHeld[v.name], h.starts.count == 17 else { return nil }
                return (v, h)
            }
            func sized(_ k: Int) -> (Int, Int) { return down ? size : ring[l.face - 1][k].size }
            func wide(_ k: Int) -> (Float, Float) { return down ? (tanH, tanV) : ring[l.face - 1][k].tan }
            if let (v, h) = one(l.a) { first.append(Part2(v: v, h: h, sz: sized(l.a), tn: wide(l.a), nearer: more, share: (1.03 - l.w) * feet, soft: down ? softPack : ringSoft)) }
            if let (v, h) = one(l.b) { second.append(Part2(v: v, h: h, sz: sized(l.b), tn: wide(l.b), nearer: 1.15 * more, share: (l.w + 0.03) * feet, soft: down ? softPack : ringSoft)) }
        }
        lock.unlock()
        /// The pieces of the kinds `from` to `upTo` of one picture that the frame can show.
        func draw(_ q: Part2, _ from: Int, _ upTo: Int, to second: Bool) {
            var u: U = ringUniforms(q.v, vp, q.sz, q.tn, nearer: q.nearer); u.q = gust; u.eye = SIMD4<Float>(eyeNow.x, eyeNow.y, eyeNow.z, eyeNow.w * (1 + ringSwing)); u.r = SIMD4<Float>(clock, ground, breeze, tide); let frame: Frame? = way.cull ? Frame(u.clip, vp) : nil
            enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 1)
            var g = SIMD4<Float>(q.share, q.soft ? 0.02 : 0.5, 0, 0); enc.setFragmentBytes(&g, length: 16, index: 2)
            enc.setFragmentTexture(from == 5 ? q.h.behind : q.h.picture, index: 0); enc.setVertexBuffer(q.h.pieces, offset: 0, index: 0)
            for grp in (from * 2)..<(upTo * 2 + 2) {
                let lo: Int = q.h.starts[grp], hi: Int = q.h.starts[grp + 1]; if lo == hi { continue }
                var kind: Int = grp / 2; if calm { kind = kind == 1 ? 0 : (kind == 4 ? 3 : (kind == 7 ? 6 : kind)) }; if flat && kind == 2 { kind = 0 }
                guard let p = pipes2[Playback.ringKey(kind, grp % 2 == 1, second)] else { continue }
                var run = -1, runEnd = 0, begun = false
                func send() {
                    if run < 0 { return }
                    if !begun { begun = true; enc.setRenderPipelineState(p) }
                    drawPieces(enc, ib, run, runEnd - run)
                }
                for k in lo..<hi {
                    let part: Part = q.h.parts[k]; if let f = frame, !f.shows(part) { continue }
                    if run >= 0 && part.first - runEnd <= 40 { runEnd = part.first + part.count; continue }
                    send(); run = part.first; runEnd = part.first + part.count
                }
                send()
            }
        }
        /// All that a picture sees; of a soft pack also what lies behind it (colour alone) and then its soft edges over that.
        func seen(_ q: Part2, to second: Bool) {
            draw(q, 0, 4, to: second); if !q.soft { return }
            enc.setDepthStencilState(depthLook); draw(q, 5, 5, to: second); enc.setDepthStencilState(depthWrite); draw(q, 6, 7, to: second)
        }
        for q in first { seen(q, to: false) }
        for q in second { seen(q, to: true) }
        for q in second where !q.soft { draw(q, 5, 5, to: true) }
        for q in first where !q.soft { draw(q, 5, 5, to: false) }
    }
    private func drawPieces(_ enc: MTLRenderCommandEncoder, _ ib: MTLBuffer, _ first: Int, _ n: Int) {
        var at: Int = first, left: Int = n
        while left > 0 {
            let k: Int = min(left, Playback.longest)
            enc.drawIndexedPrimitives(type: .triangle, indexCount: k * 6, indexType: .uint16, indexBuffer: ib, indexBufferOffset: 0, instanceCount: 1, baseVertex: at * 4, baseInstance: 0)
            at += k; left -= k; piecesDrawn += k; drawsSent += 1
        }
    }
    private func carUniforms(_ v: View, vp m: simd_float4x4, _ sz: (Int, Int), _ tn: (Float, Float), _ crop: SIMD4<Float>, from z0: Float, over z1: Float, share: Float) -> U {
        return U(vp: m, pos: SIMD4<Float>(v.pos * inchesPerMetre, 1), right: SIMD4<Float>(v.right, 1 / max(crop.z, 1e-4)), up: SIMD4<Float>(v.up, 1 / max(crop.w, 1e-4)), forward: SIMD4<Float>(v.forward, 0),
                 size: SIMD4<Float>(Float(sz.0), Float(sz.1), tn.0, tn.1), p: SIMD4<Float>(grow, z0, z1, 12), q: SIMD4<Float>(share, crop.x, crop.y, 0), r: SIMD4<Float>(0, 0, 0, 0))
    }
    /// The car from the side it is seen from: the two pictures on either side of that angle, each whole over the scene in a colour of the tile of its own, then
    /// mixed. While the rear pictures are still there (8 to 14 degrees) both go over the scene in the second colour and come over the rear ones together.
    private func encodeTurn(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, carNow: (SIMD3<Float>, Float, Float, Float), format: MTLPixelFormat) {
        guard let d = turnNow, turns.count >= 2, let pa = pipe("pk_vert", "rk_a", format, blend: 1), let pb = pipe("pk_vert", "rk_b", format, blend: 1), let copy = pipe("pb_full", "pm_copy", format), let mixed = pipe("pb_full", "pm_mix", format),
              let dw = depthWrite, let dn = depthNone, let ib = indices else { return }
        let all: Float = roundShare(d); if all <= 0 { return }
        var a: Int = turns.count - 1; for (k, t) in turns.enumerated() where t.deg <= d { a = k }
        let b: Int = (a + 1) % turns.count; var gap: Float = turns[b].deg - turns[a].deg; if gap <= 0 { gap += 360 }
        var into: Float = d - turns[a].deg; if into < 0 { into += 360 }
        let t: Float = max(0, min(1, into / gap)); let mix: Float = t * t * (3 - 2 * t)
        lock.lock(); let ha = ringHeld[turns[a].c.view.name], hb = ringHeld[turns[b].c.view.name]; lock.unlock()
        let w = Playback.around.wheels
        func one(_ q: TurnView, _ h: Held?, _ p: MTLRenderPipelineState, from z: Float, share: Float) {
            guard let h = h, share > 0.002 else { return }
            var u: U = carUniforms(q.c.view, vp: vp, turnSize, turnTan, q.crop, from: z + 0.025, over: 0.025, share: share), ku: KU = alive(q.c, vp: vp, now: carNow), g = SIMD4<Float>(share, w.x, w.y, w.z)
            enc.setRenderPipelineState(p); enc.setVertexBuffer(h.pieces, offset: 0, index: 0)
            enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 1)
            enc.setVertexBytes(&ku, length: MemoryLayout<KU>.stride, index: 2); enc.setFragmentBytes(&ku, length: MemoryLayout<KU>.stride, index: 2)
            enc.setFragmentBytes(&g, length: 16, index: 3); enc.setFragmentTexture(h.picture, index: 0); saySun(enc, q.c, carNow, rear: false)
            // (first its smooth skin, a little deeper: where the pieces part at an edge the car's own colour shows, not the road)
            drawPieces(enc, ib, h.front, h.back)
            u.p.y = z; enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1); drawPieces(enc, ib, 0, h.front)
        }
        func screen(_ p: MTLRenderPipelineState) { enc.setDepthStencilState(dn); enc.setRenderPipelineState(p); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); enc.setDepthStencilState(dw) }
        if all < 1 {
            // (the scene with its rear picture stays in the first colour; the second gets it too and the others over it as they come: half of the way for one, half for the other)
            screen(copy); let up: Float = min(1, t * 2), down: Float = min(1, 2 - t * 2)
            one(turns[a], ha, pb, from: 0.05, share: down); one(turns[b], hb, pb, from: 0, share: up)
            var m = SIMD4<Float>(all, 0, 0, 0); enc.setFragmentBytes(&m, length: 16, index: 1); screen(mixed)
        } else if mix < 0.004 { one(turns[a], ha, pa, from: 0.05, share: 1) } else if mix > 0.996 { one(turns[b], hb, pa, from: 0.05, share: 1) } else {
            screen(copy); one(turns[a], ha, pa, from: 0.05, share: 1); one(turns[b], hb, pb, from: 0, share: 1)
            var m = SIMD4<Float>(mix, 0, 0, 0); enc.setFragmentBytes(&m, length: 16, index: 1); screen(mixed)
        }
    }

    /// The GPU's time for a frame drawn from views (seconds), from the frame's own command buffer.
    func note(gpu seconds: Double, fresh: Bool) {
        guard seconds > 0, seconds < 0.2 else { return }; lock.lock(); let seconds: Double = seconds + keyGpu; keyGpu = 0; lock.unlock()          // (what was drawn between the frames counts with them)
        lock.lock(); gpuSeconds += seconds; gpuFrames += 1; gpuWorst = max(gpuWorst, seconds); gpuAll.add(seconds * 1000); gpuLately += (seconds * 1000 - gpuLately) * 0.15
        if gpuFrames > 240 { worstLater = max(worstLater, seconds * 1000); if fresh { gpuFresh.add(seconds * 1000); worstFresh = max(worstFresh, seconds * 1000) } }
        lock.unlock()
    }
    /// After the frame's own command buffer: now and then the fixed work that tells the chip's clock.
    func after(_ queue: MTLCommandQueue) {
        if let f = slices.first, f.status.rawValue >= MTLCommandBufferStatus.committed.rawValue { slices.removeFirst() }
        if Playback.drawing { if Playback.spreads { plan(queue) } else { drawKey(queue) }; meter?.probe(queue, way: wayNow) }
    }

    /// For drive-status.json: how many frames came from views, from the level, or waited for views; the GPU's time on the frames
    /// from views alone (the figure the box is judged by on the stretch that has views).
    var status: [String: Any] {
        let loading: [String: Any] = loadSays          // (it takes the lock itself: before this function does)
        lock.lock(); defer { lock.unlock() }
        let ms: Double = gpuFrames > 0 ? gpuSeconds / Double(gpuFrames) * 1000 : 0
        func at(_ q: Double) -> Double { return gpuAll.at(q) }
        var cost: [[String: Any]] = []
        for k in 0..<min(ways.count, tallies.count) where tallies[k].n > 0 { cost.append(["way": ways[k].name, "gpuMsMedian": tallies[k].at(0.5), "gpuMs95": tallies[k].at(0.95), "gpuMsMean": tallies[k].mean, "frames": tallies[k].n]) }
        var out: [String: Any] = ["version": 2, "views": views.count, "cars": cars.count, "state": fetchState, "framesFromViews": framesFromViews, "framesFromLevel": framesFromLevel, "framesWaitingForViews": framesWaiting, "framesWithCloudCar": framesCar,
                "gpuMsOnViewFrames": (ms * 1000).rounded() / 1000, "gpuMsMedian": at(0.5), "gpuMs95": at(0.95), "gpuMsWorstViewFrame": (gpuWorst * 1e6).rounded() / 1000, "viewFramesTimed": gpuFrames, "viewsOnGPU": held.count, "loadErrors": loadErrors,
                "lastReasonForLevel": why, "picture": [size.0, size.1], "piecesDrawn": piecesDrawn, "liveCar": liveCar]
        out["gpuMsWorstAfterStart"] = worstLater; out["gpuMsMedianNewPicture"] = gpuFresh.at(0.5); out["gpuMsWorstNewPicture"] = worstFresh; out["framesWithNewPicture"] = gpuFresh.n; out["draws"] = drawsSent; out["onePass"] = joins; out["softPack"] = softPack
        out["gpuAllocatedMB"] = device.currentAllocatedSize / 1_000_000; if let m = meter { out["gpu"] = m.status(ways.map { $0.name }, plain: gpuAll.at(0.5)) }
        if !ring.isEmpty { out["ring"] = ["views": ring.reduce(0) { $0 + $1.count }, "carPictures": turns.count, "framesRoundTheCar": framesFromRing, "why": ["turned": whyRing.0, "tipped": whyRing.1, "beside": whyRing.2, "off": whyRing.3] as [String: Int], "framesBlurred": framesBlurred, "heldMB": ringBytes / 1_000_000, "open": Double(ringOpen), "errors": ringErrors, "tooLate": ringMiss, "picturesNow": shotsNow.count, "farRow": farRow.count, "ready": ringReady] as [String: Any] }
        if let r = real { out["carWork"] = ["lists": CarLess.says, "trianglesNow": r.sentTriangles, "forItsShadow": r.sunTriangles, "shadowMaps": r.sunMaps, "framesOfTheWhole": r.wholeFrames] as [String: Any] }
        let maps: String = rates?.says ?? "none"; out["thirds"] = ["kept": thirdSays.0, "of": thirdSays.1, "ms": thirdSays.2, "ready": thirdLeans.count]; out["wayWork"] = ["maps": maps, "mapNow": rateShown, "warm": warmNow, "sceneryNow": "\(shotSize.0) x \(shotSize.1)"] as [String: Any]
        out["led"] = ledFrames; out["roadSheet"] = roadSheet?.says ?? "none"; out["asphalt"] = asphalt?.says ?? "none"; out["less"] = ["boxShare": laidOf > 0 ? laidIn / laidOf : 0, "carKept": carKept, "carHeld": carHeld, "carHolds": Playback.carHolds, "carried": carried, "keys": keysMade, "planned": planned, "notPlanned": notPlanned, "sceneryKept": restKept] as [String: Any]; out["ease"] = Double(Playback.eases[easeNow]); out["seaSheet"] = seaSheet?.says ?? "none"; out["tags"] = tagAt.count; out["tagsMissing"] = tagsMissing; out["shadeSwayed"] = shadeSwayed; out["ringTurns"] = ringTurns; out["sceneryMoved"] = ["frames": movedFrames, "late": notMoved.0, "pastTheRim": notMoved.1] as [String: Int]
        out["loading"] = loading; if let c = PassClock.shared { out["passes"] = c.says() }
        out["tyres"] = TyreTraces.shared?.status ?? ["says": "off"]
        out["realCar"] = ["says": RealCar.says, "car": real?.which ?? "", "less": CarLess.says, "near": RealCar.nearSays, "world": RealCar.worldSays, "frames": real?.drawn ?? 0, "held": real?.heldNow ?? 0, "panoramas": real?.panos.count ?? 0] as [String: Any]
        if let b = solid { out["solidCar"] = ["frames": b.frames, "maps": b.mapsDrawn, "above": b.highHeld.count] as [String: Any] }
        out["carry"] = ["on": carryOn || Playback.carryAlways, "turns": carryTurns, "rests": carryRests, "frames": carried, "late": carrySlow] as [String: Any]
        out["wind"] = Double(air); out["framesWithOneViewLate"] = framesLone; out["heldMB"] = heldBytes / 1_000_000; out["wholeRoad"] = allHeld; out["heldCount"] = held.count; out["roadMB"] = roadBytes / 1_000_000; out["way"] = way.name; out["newShaders"] = fastReady; out["mix"] = Double(mixNow); if !cost.isEmpty { out["cost"] = cost }
        return out
    }
}

/// What the GPU truly does (24 December). The chip lowers its clock when there is little to do, so milliseconds are not work: the same frame reads
/// 4.8 ms whether much or little of it is drawn. Here: the vertex and the fragment stage of the pictures' pass timed apart (the GPU's own stamps
/// between the stages), and after every twelfth frame two small pieces of work that never change, one all sums, one all reads of memory. Each one's
/// best time ever under full load (1.2 s of nothing else at the start, off the drawing thread) divided by its time now is how fast the chip runs now.
/// A frame's milliseconds times that share: what it would take at full clock. Two shares, because a frame is partly sums and partly memory.
/// -pass-clock: how long the chip works at each pass of a frame (its fragment and its vertex stage, medians, in milliseconds as the chip's clock stands; playback.passes). Not with -gpu-measure, which stamps the frame's own pass.
final class PassClock {
    static var shared: PassClock? = nil; private static let wanted: Bool = LaunchArgs.all.contains("-pass-clock"); private static var asked = false
    private let buffer: MTLCounterSampleBuffer, lock = NSLock(); private var at = 0, frag: [String: [Double]] = [:], vert: [String: [Double]] = [:], seen: [String: Int] = [:]; private static let most = 256
    private init?(_ device: MTLDevice) {
        guard device.supportsCounterSampling(.atStageBoundary), let set = device.counterSets?.first(where: { $0.name == MTLCommonCounterSet.timestamp.rawValue }) else { return nil }
        let d = MTLCounterSampleBufferDescriptor(); d.counterSet = set; d.storageMode = .shared; d.sampleCount = PassClock.most * 4; d.label = "passes"; guard let b = try? device.makeCounterSampleBuffer(descriptor: d) else { return nil }; buffer = b
    }
    static func mark(_ cb: MTLCommandBuffer, _ rp: MTLRenderPassDescriptor, _ name: String) {
        if !wanted { return }; if !asked { asked = true; shared = PassClock(cb.device) }; guard let me = shared, let a = rp.sampleBufferAttachments[0], a.sampleBuffer == nil else { return }
        me.lock.lock(); me.at = (me.at + 1) % most; let k: Int = me.at * 4; me.lock.unlock()
        a.sampleBuffer = me.buffer; a.startOfVertexSampleIndex = k; a.endOfVertexSampleIndex = k + 1; a.startOfFragmentSampleIndex = k + 2; a.endOfFragmentSampleIndex = k + 3
        cb.addCompletedHandler { _ in
            guard let d = try? me.buffer.resolveCounterRange(k..<(k + 4)), d.count >= 32 else { return }; var t = [UInt64](repeating: 0, count: 4)
            for i in 0..<4 { t[i] = d.withUnsafeBytes { (raw: UnsafeRawBufferPointer) -> UInt64 in raw.loadUnaligned(fromByteOffset: i * 8, as: UInt64.self) }; if t[i] == 0 || t[i] == UInt64.max { return } }
            if t[1] < t[0] || t[3] < t[2] { return }; me.lock.lock(); defer { me.lock.unlock() }; me.seen[name, default: 0] += 1
            if me.frag[name, default: []].count > 1500 { me.frag[name] = []; me.vert[name] = [] }; me.frag[name, default: []].append(Double(t[3] - t[2]) / 1e6); me.vert[name, default: []].append(Double(t[1] - t[0]) / 1e6)
        }
    }
    func says() -> [String: [Double]] { lock.lock(); defer { lock.unlock() }; var o: [String: [Double]] = [:]; for (n, f) in frag where !f.isEmpty { let v: [Double] = (vert[n] ?? [0]).sorted(), g: [Double] = f.sorted(); o[n] = [g[g.count / 2], v[v.count / 2], Double(seen[n] ?? 0)] }; return o }
}
final class GPUMeasure {
    static let wanted: Bool = LaunchArgs.all.contains("-gpu-measure") || LaunchArgs.all.contains("-playback-cost") || LaunchArgs.all.contains("-gpu-cost")
    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    kernel void pm_sums(uint i [[thread_position_in_grid]], device float4 *out [[buffer(0)]], constant uint &n [[buffer(1)]]) {
        float4 a = float4(float(i) * 1e-5) + float4(0.1, 0.2, 0.3, 0.4), b = float4(1.0001, 0.9999, 1.0002, 0.9998);
        for (uint k = 0; k < n; k++) a = fma(a, b, a.yzwx * 1e-4);
        out[i & 255u] = a;
    }
    kernel void pm_reads(uint i [[thread_position_in_grid]], device float4 *out [[buffer(0)]], constant uint &from [[buffer(1)]], const device float4 *field [[buffer(2)]]) {
        float4 a = float4(0.0); uint at = from + i * 64u;
        for (uint k = 0; k < 64u; k++) a += field[(at + k) & 4194303u];
        out[i & 255u] = a;
    }
    """
    let fence: MTLFence
    private let device: MTLDevice, own: MTLCommandQueue, stamps: MTLCounterSampleBuffer?, sums: MTLComputePipelineState, reads: MTLComputePipelineState, out: MTLBuffer, field: MTLBuffer
    private static let slots = 16, each = 4, probeAt = 64, probeEach = 6          // stamps: 16 frames of 4, then 4 probes of 6
    private let lock = NSLock(); private var slot = 0, frame = 0, probeNo = 0
    private var firstGpu: Double = 0, firstTick: UInt64 = 0, perMs: Double = 0          // the stamps' own unit, found from the command buffers' times
    private var fullSums: Double = 0, fullReads: Double = 0, burstSums: Double = 0, burstReads: Double = 0
    private struct Set1 { var vertex = Playback.Tally(), fragment = Playback.Tally(), whole = Playback.Tally(), sums = Playback.Tally(), reads = Playback.Tally() }
    private var all = Set1(), byWay: [Int: Set1] = [:]
    private var trouble = ""

    init?(device: MTLDevice) {
        guard let f = device.makeFence(), let q = device.makeCommandQueue(), let lib = try? device.makeLibrary(source: GPUMeasure.source, options: nil),
              let k1 = lib.makeFunction(name: "pm_sums"), let k2 = lib.makeFunction(name: "pm_reads"), let p1 = try? device.makeComputePipelineState(function: k1), let p2 = try? device.makeComputePipelineState(function: k2),
              let o = device.makeBuffer(length: 4096, options: .storageModePrivate), let m = device.makeBuffer(length: 64 << 20, options: .storageModePrivate) else { NSLog("CELLS GPU MEASURE could not be set up"); return nil }
        self.device = device; fence = f; own = q; sums = p1; reads = p2; out = o; field = m
        var made: MTLCounterSampleBuffer?
        if device.supportsCounterSampling(.atStageBoundary), let set = device.counterSets?.first(where: { $0.name == MTLCommonCounterSet.timestamp.rawValue }) {
            let d = MTLCounterSampleBufferDescriptor(); d.counterSet = set; d.storageMode = .shared; d.sampleCount = GPUMeasure.probeAt + 4 * GPUMeasure.probeEach; d.label = "stages"
            made = try? device.makeCounterSampleBuffer(descriptor: d)
        }
        stamps = made; if made == nil { trouble = "no stamps between the stages on this GPU" }
    }
    /// The stamps of this frame's pass; -1: none.
    func begin(_ rp: MTLRenderPassDescriptor) -> Int {
        guard let s = stamps, let a = rp.sampleBufferAttachments[0] else { return -1 }
        slot = (slot + 1) % GPUMeasure.slots; let k: Int = slot * GPUMeasure.each
        a.sampleBuffer = s; a.startOfVertexSampleIndex = k; a.endOfVertexSampleIndex = k + 1; a.startOfFragmentSampleIndex = k + 2; a.endOfFragmentSampleIndex = k + 3
        return k
    }
    private func times(_ from: Int, _ n: Int) -> [UInt64]? {
        guard let s = stamps, let d = try? s.resolveCounterRange(from..<(from + n)), d.count >= n * 8 else { return nil }
        var t = [UInt64](repeating: 0, count: n); for k in 0..<n { t[k] = d.withUnsafeBytes { (raw: UnsafeRawBufferPointer) -> UInt64 in raw.loadUnaligned(fromByteOffset: k * 8, as: UInt64.self) } }
        for x in t where x == 0 || x == UInt64.max { return nil }
        return t
    }
    func end(_ cb: MTLCommandBuffer, _ k: Int, way: Int) {
        cb.addCompletedHandler { [weak self] c in
            guard let me = self, let t = me.times(k, 4) else { return }
            me.lock.lock(); defer { me.lock.unlock() }
            if me.firstTick == 0 || c.gpuStartTime < me.firstGpu { me.firstTick = t[0]; me.firstGpu = c.gpuStartTime; return }
            if t[0] > me.firstTick, c.gpuStartTime - me.firstGpu > 0.5 { me.perMs = Double(t[0] - me.firstTick) / ((c.gpuStartTime - me.firstGpu) * 1000) }
            if me.perMs <= 0 || t[1] < t[0] || t[3] < t[2] || t[3] < t[0] { return }
            let v: Double = Double(t[1] - t[0]) / me.perMs, f: Double = Double(t[3] - t[2]) / me.perMs, w: Double = Double(t[3] - t[0]) / me.perMs
            me.all.vertex.add(v); me.all.fragment.add(f); me.all.whole.add(w)
            if way >= 0 { me.byWay[way, default: Set1()].vertex.add(v); me.byWay[way, default: Set1()].fragment.add(f); me.byWay[way, default: Set1()].whole.add(w) }
        }
    }
    private func work(_ e: MTLComputeCommandEncoder, sum: Bool, _ turn: Int) {
        if sum {
            var n: UInt32 = 1500; e.setComputePipelineState(sums); e.setBuffer(out, offset: 0, index: 0); e.setBytes(&n, length: 4, index: 1)
            e.dispatchThreads(MTLSize(width: 16384, height: 1, depth: 1), threadsPerThreadgroup: MTLSize(width: 64, height: 1, depth: 1))
        } else {
            var from = UInt32((turn % 5) * 786_432); e.setComputePipelineState(reads); e.setBuffer(out, offset: 0, index: 0); e.setBytes(&from, length: 4, index: 1); e.setBuffer(field, offset: 0, index: 2)
            e.dispatchThreads(MTLSize(width: 12288, height: 1, depth: 1), threadsPerThreadgroup: MTLSize(width: 64, height: 1, depth: 1))
        }
    }
    /// Three passes one after another, each waiting for the one before (the first for the frame): the second's and the third's time, from end to end.
    func probe(_ queue: MTLCommandQueue, way: Int) {
        frame += 1; guard frame % 12 == 0, let s = stamps, let cb = queue.makeCommandBuffer() else { return }
        probeNo = (probeNo + 1) % 4; let base: Int = GPUMeasure.probeAt + probeNo * GPUMeasure.probeEach
        for k in 0..<3 {
            let d = MTLComputePassDescriptor(); if let a = d.sampleBufferAttachments[0] { a.sampleBuffer = s; a.startOfEncoderSampleIndex = base + k * 2; a.endOfEncoderSampleIndex = base + k * 2 + 1 }
            guard let e = cb.makeComputeCommandEncoder(descriptor: d) else { return }
            e.waitForFence(fence); work(e, sum: k < 2, frame / 12); e.updateFence(fence); e.endEncoding()
        }
        cb.addCompletedHandler { [weak self] _ in
            guard let me = self, let t = me.times(base, 6) else { return }
            me.lock.lock(); defer { me.lock.unlock() }
            if me.perMs <= 0 || t[3] <= t[1] || t[5] <= t[3] { return }
            let a: Double = Double(t[3] - t[1]) / me.perMs, b: Double = Double(t[5] - t[3]) / me.perMs; if a > 20 || b > 20 { return }
            if me.fullSums == 0 || a < me.fullSums { me.fullSums = a }
            if me.fullReads == 0 || b < me.fullReads { me.fullReads = b }
            me.all.sums.add(a * 10); me.all.reads.add(b * 10)                    // (ten times, for the tally counts in hundredths)
            if way >= 0 { me.byWay[way, default: Set1()].sums.add(a * 10); me.byWay[way, default: Set1()].reads.add(b * 10) }
        }
        cb.commit()
    }
    /// 1.2 s of the same work and nothing else: the chip goes to its full clock; its best time there is what the others are held against.
    func burst() {
        DispatchQueue.global(qos: .userInitiated).async { [self] in
            let t0 = CACurrentMediaTime(); var a: Double = 0, b: Double = 0, turn = 0
            while CACurrentMediaTime() - t0 < 1.2 {
                for sum in [true, false] {
                    guard let cb = own.makeCommandBuffer(), let e = cb.makeComputeCommandEncoder() else { return }
                    for k in 0..<30 { work(e, sum: sum, k) }
                    e.endEncoding(); cb.commit(); cb.waitUntilCompleted(); turn += 1
                    let ms: Double = (cb.gpuEndTime - cb.gpuStartTime) * 1000 / 30; if ms <= 0 { continue }
                    if sum { a = a == 0 ? ms : min(a, ms) } else { b = b == 0 ? ms : min(b, ms) }
                }
            }
            lock.lock(); burstSums = a; burstReads = b; lock.unlock()
            NSLog("CELLS GPU MEASURE full clock: sums %.4f ms, reads %.4f ms (%lld rounds)", a, b, Int64(turn))
        }
    }
    /// plain: the frame's median time as the command buffers give it.
    func status(_ names: [String], plain: Double) -> [String: Any] {
        lock.lock(); defer { lock.unlock() }
        func least(_ x: Double, _ y: Double) -> Double { return x <= 0 ? y : (y <= 0 ? x : min(x, y)) }
        let bestSums: Double = least(burstSums, fullSums), bestReads: Double = least(burstReads, fullReads)
        func say(_ s: Set1) -> [String: Any] {
            let a: Double = s.sums.at(0.5) / 10, b: Double = s.reads.at(0.5) / 10; let ka: Double = a > 0 ? min(1, bestSums / a) : 0, kb: Double = b > 0 ? min(1, bestReads / b) : 0
            return ["vertexMs": s.vertex.at(0.5), "fragmentMs": s.fragment.at(0.5), "startToEndMs": s.whole.at(0.5), "sumsMs": a, "readsMs": b, "clockShareBySums": ka, "clockShareByReads": kb, "probes": s.sums.n]
        }
        var o = say(all); let ka: Double = (o["clockShareBySums"] as? Double) ?? 0, kb: Double = (o["clockShareByReads"] as? Double) ?? 0
        o["bestSumsMs"] = bestSums; o["bestReadsMs"] = bestReads; o["burstSumsMs"] = burstSums; o["burstReadsMs"] = burstReads
        o["atFullClockMsBySums"] = plain * ka; o["atFullClockMsByReads"] = plain * kb; o["stampsPerMs"] = perMs; o["trouble"] = trouble
        var list: [[String: Any]] = []
        for (k, s) in byWay.sorted(by: { $0.key < $1.key }) where k < names.count { var x = say(s); x["way"] = names[k]; list.append(x) }
        if !list.isEmpty { o["ways"] = list }
        return o
    }
}
