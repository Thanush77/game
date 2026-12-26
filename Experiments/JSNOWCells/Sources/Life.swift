// SALTLINE: what flies and falls beside the road (24 December 2026): birds over the beach and the sea (new since 25 December, 22:00: SLBird, bd_vert; at most
// 33 on the whole kilometre (-few-birds: nine), never nearer than 40 m; -no-birds: none, -birds-old: those of 24 December), butterflies along the green verge, leaves sinking out of the trees. In place of the birds of DriveBirds (-old-birds for those): they were
// flat and black and had no soft edges. Every wing, body and leaf is a ribbon drawn at its true width, a pixel wide at least, its edge fading over a pixel:
// a bird far off grows faint instead of breaking into dots. Drawn in the pictures' own pass, before their depth is let go, so palms and rails stand in front.
// One draw, 132 corners each, seldom more than 45 of them. Colours are set for the cloud's pictures (their sun, their haze), not for the old level's light.
// -no-life: none of it.
import Foundation
import Metal
import QuartzCore
import simd

final class SLLife {
    /// Andrew, 25 December, 19:37: "the birds are looking fake". -birds-old: those of 24 December again (and their gull across the road); -no-birds: none at all.
    static let gullsShown: Bool = LaunchArgs.all.contains("-birds-old")
    static let birdsShown: Bool = !LaunchArgs.all.contains("-no-birds") && !LaunchArgs.all.contains("-birds-old")
    /// Toward the sun of the pictures (124 degrees round, 47.9 up, as in Shadow.swift): most birds are seen against it, their wings dark from below.
    private static let sun: SIMD3<Float> = SIMD3<Float>(-0.3749, 0.5558, 0.7420)
    private var birds: [SLBird] = [], flock: [LfI] = [], birdTest: MTLDepthStencilState?
    static var shared: SLLife?
    static let on: Bool = !LaunchArgs.all.contains("-no-life") && !LaunchArgs.all.contains("-old-birds") && !LaunchArgs.all.contains("-old-hud")
    struct LfI { var pos: SIMD4<Float>; var rot: SIMD4<Float>; var look: SIMD4<Float> }      // pos: inches, scale (m); rot: heading, roll, pitch, flap; look: kind, colour, how much the hand follows the flap, strength
    struct LfU { var vp: simd_float4x4; var eye: SIMD4<Float>; var sun: SIMD4<Float>; var view: SIMD4<Float> }      // eye.w: 1 the pictures' own depth; view: half the frame (px), focal length (px), 0
    private struct Gull { var middle: SIMD3<Float>; var round: Float; var turn: Float; var phase: Float; var size: Float; var kind: Float }
    private let device: MTLDevice; private var library: MTLLibrary?; private var pipes: [String: MTLRenderPipelineState] = [:]; private var test: MTLDepthStencilState?
    private let route: DriveRoute; private var gulls: [Gull] = []; private var t: Float = 0; private var seed: UInt32 = 77_031
    private var crossing: (from: SIMD3<Float>, way: SIMD3<Float>, born: Float, life: Float)?; private var nextCrossing: Float = 9
    private var list: [LfI] = []

    init?(device: MTLDevice, route: DriveRoute) {
        guard SLLife.on, route.points.count > 60 else { return nil }
        self.device = device; self.route = route
        do { library = try device.makeLibrary(source: SLLife.source, options: nil) } catch { NSLog("CELLS LIFE shader %@", "\(error)"); return nil }
        let d = MTLDepthStencilDescriptor(); d.depthCompareFunction = .lessEqual; d.isDepthWriteEnabled = false; test = device.makeDepthStencilState(descriptor: d)
        // (the birds write their depth: what moves a frame on and what smears it at speed go by it, and took a bird for a part of the far sky)
        d.isDepthWriteEnabled = true; birdTest = device.makeDepthStencilState(descriptor: d)
        if SLLife.gullsShown { settle() }
        if SLLife.birdsShown { settleBirds() }
    }
    private func rnd() -> Float { seed = seed &* 1_664_525 &+ 1_013_904_223; return Float(seed >> 8) / Float(1 << 24) }
    /// A number between 0 and 1 that belongs to a place (the same every time the car comes by).
    private func own(_ k: Int, _ j: Int) -> Float { var x = UInt32(truncatingIfNeeded: k &* 73_856_093 ^ j &* 19_349_663); x ^= x >> 13; x = x &* 1_274_126_177; x ^= x >> 16; return Float(x & 0xFFFFFF) / Float(0x1000000) }
    /// A place beside the road: point k, metres to the left of the lane's middle, metres over the road.
    private func beside(_ k: Int, _ left: Float, _ up: Float) -> SIMD3<Float> {
        let i: Int = max(0, min(route.points.count - 1, k)); let p = route.points[i], y: Float = route.yaws[i]
        return SIMD3<Float>(p.x - sin(y) * left, p.y + cos(y) * left, p.z - 1.2 + up)
    }
    private func settle() {
        var k = 60
        while k < route.points.count {                                      // every eighty metres or so a few gulls over the beach
            let left: Float = 17 + rnd() * 27, up: Float = 3.5 + rnd() * 6; let n: Int = 3 + Int(rnd() * 3.4); let dir: Float = rnd() < 0.5 ? 1 : -1
            for _ in 0..<n {
                let r: Float = 8 + rnd() * 13, v: Float = 7.5 + rnd() * 2
                let m = beside(k + Int(rnd() * 24), left + (rnd() - 0.5) * 12, max(2.6, up + (rnd() - 0.5) * 5))
                gulls.append(Gull(middle: m, round: r, turn: dir * v / r, phase: rnd() * 6.283, size: 1.05 + rnd() * 0.25, kind: 0))
            }
            if rnd() < 0.4 {
                let m = beside(k + 60, 120 + rnd() * 160, 55 + rnd() * 35), r: Float = 40 + rnd() * 35
                gulls.append(Gull(middle: m, round: r, turn: dir * 10 / r, phase: rnd() * 6.283, size: 1.55, kind: 1))
            }
            k += 62 + Int(rnd() * 36)
        }
    }

    /// One frame. car: the car's place on the road (point) and its speed.
    func step(dt: Float, index: Int, speed: Float) {
        t += dt; list.removeAll(keepingCapacity: true); let inch: Float = 39.3700787
        guard index >= 0, index < route.points.count else { return }
        let here = route.points[index]; let yaw: Float = route.yaws[index]; let ahead = SIMD2<Float>(cos(yaw), sin(yaw))
        for g in (SLLife.gullsShown ? gulls : []) {
            let away = SIMD2<Float>(g.middle.x - here.x, g.middle.y - here.y); let reach: Float = g.kind > 0.5 ? 700 : 340
            if simd_length(away) > reach || simd_dot(away, ahead) < -30 { continue }
            let a: Float = g.phase + g.turn * t; let wander: Float = 1 + 0.25 * sin(t * 0.11 + g.phase * 3); let r: Float = g.round * wander
            let up: Float = 1.1 * sin(t * 0.31 + g.phase * 5) + 0.5 * sin(t * 0.83 + g.phase)
            let p = SIMD3<Float>(g.middle.x + r * cos(a), g.middle.y + r * sin(a), g.middle.z + up)
            let v: Float = abs(g.turn) * r; let bank: Float = atan(v * v / (r * 9.81)) * (g.turn > 0 ? -1 : 1)
            // a few strokes, then a long glide on wings held a little up at the wrist
            let beat: Float = (t * 0.13 + g.phase).truncatingRemainder(dividingBy: 1); let work: Float = g.kind > 0.5 ? 0 : soft(0, 0.05, beat) * (1 - soft(0.2, 0.27, beat))
            let flap: Float = 0.12 + 0.03 * sin(t * 1.3 + g.phase * 9) + work * 0.5 * sin(t * 18.5 + g.phase * 20)
            let hand: Float = work > 0.01 ? 0.75 - 0.55 * cos(t * 18.5 + g.phase * 20) * work : -0.35
            let heading: Float = a + (g.turn > 0 ? Float.pi / 2 : -Float.pi / 2)
            list.append(LfI(pos: SIMD4<Float>(p * inch, g.size), rot: SIMD4<Float>(heading, bank, 0.05, flap), look: SIMD4<Float>(g.kind, 0, hand, 1)))
        }
        if SLLife.gullsShown { cross(index, inch) }
        fly(dt)
        butterflies(index, inch)
        leaves(index, inch)
    }
    /// A few small loose groups along the shore, each with its own stretch, distance and height; one bird low over the water, one frigate bird high and far out.
    private func settleBirds() {
        struct Group { let many: Int, kind: Int, at: Int; let reach: Float, lane: Float, up: Float }
        var groups: [Group] = [Group(many: 2, kind: 0, at: 195, reach: 110, lane: 64, up: 24), Group(many: 2, kind: 1, at: 490, reach: 85, lane: 64, up: 17),
                               Group(many: 1, kind: 0, at: 360, reach: 150, lane: 130, up: 2), Group(many: 2, kind: 0, at: 740, reach: 110, lane: 64, up: 30),
                               Group(many: 1, kind: 1, at: 900, reach: 100, lane: 65, up: 22), Group(many: 1, kind: 2, at: 560, reach: 240, lane: 230, up: 70)]
        // (Andrew, 26 December: the beach "so dead, not even alive". Nine birds on a kilometre: most of the time none was in sight. Now a loose flock over the breakers every eighty to a hundred metres. -few-birds: the nine)
        if !LaunchArgs.all.contains("-few-birds") {
            groups += [Group(many: 4, kind: 1, at: 70, reach: 60, lane: 92, up: 13), Group(many: 3, kind: 0, at: 270, reach: 70, lane: 84, up: 19), Group(many: 4, kind: 1, at: 420, reach: 60, lane: 104, up: 11), Group(many: 3, kind: 0, at: 610, reach: 75, lane: 82, up: 21),
                       Group(many: 4, kind: 1, at: 680, reach: 60, lane: 98, up: 12), Group(many: 3, kind: 0, at: 820, reach: 70, lane: 80, up: 18), Group(many: 3, kind: 1, at: 950, reach: 55, lane: 94, up: 14)]
        }
        for g in groups {
            let way: Float = rnd() < 0.5 ? 1 : -1
            for _ in 0..<g.many {
                let at: Int = g.at + Int((rnd() - 0.5) * 60), reach: Float = g.reach * (0.85 + 0.3 * rnd())
                let lane: Float = g.lane * (0.95 + 0.4 * rnd()), up: Float = g.up * (0.75 + 0.5 * rnd())
                let dice: [Float] = [rnd(), rnd(), rnd(), rnd(), rnd(), rnd(), rnd()]
                birds.append(SLBird(kind: g.kind, at: at, reach: reach, lane: lane, up: up, way: way, dice: dice, route: route))
            }
        }
    }
    private func fly(_ dt: Float) {
        flock.removeAll(keepingCapacity: true); if birds.isEmpty { return }
        let inch: Float = 39.3700787; let whole: Float = max(0, min(dt, 0.2)); let parts: Int = max(1, Int((whole * 40).rounded(.up))); let step: Float = whole / Float(parts)
        for k in birds.indices {
            for _ in 0..<parts { birds[k].step(step, route, rnd) }
            let b: SLBird = birds[k]; let wing: (arm: Float, hand: Float, fold: Float, heave: Float) = b.wing
            let high: Float = b.z + wing.heave; let p: SIMD3<Float> = SIMD3<Float>(b.place.x, b.place.y, high) * inch; let pitch: Float = 0.02 + b.rise * 0.08 + 0.03 * b.work
            let pos: SIMD4<Float> = SIMD4<Float>(p, b.span * 0.5), rot: SIMD4<Float> = SIMD4<Float>(b.heading, b.bank, pitch, wing.arm), look: SIMD4<Float> = SIMD4<Float>(Float(b.kind), wing.hand, wing.fold, 1)
            flock.append(LfI(pos: pos, rot: rot, look: look))
        }
    }
    private func soft(_ a: Float, _ b: Float, _ x: Float) -> Float { let q: Float = max(0, min(1, (x - a) / (b - a))); return q * q * (3 - 2 * q) }
    /// Now and then a gull comes over the road from the trees to the sea, a good way ahead.
    private func cross(_ index: Int, _ inch: Float) {
        if crossing == nil {
            if t < nextCrossing { return }
            let k: Int = index + 62 + Int(rnd() * 34); if k > route.points.count - 10 { nextCrossing = t + 3; return }
            let a = beside(k, -26, 13 + rnd() * 4), b = beside(k + 14 + Int(rnd() * 20), 60, 9 + rnd() * 5)
            let v: Float = 10.5; let d = b - a; crossing = (from: a, way: simd_normalize(d) * v, born: t, life: simd_length(d) / v)
        }
        guard let c = crossing else { return }
        let age: Float = t - c.born; if age > c.life { crossing = nil; nextCrossing = t + 9 + rnd() * 12; return }
        let p: SIMD3<Float> = c.from + c.way * age; let beat: Float = (age * 0.3).truncatingRemainder(dividingBy: 1); let work: Float = soft(0, 0.08, beat) * (1 - soft(0.5, 0.62, beat))
        let flap: Float = 0.12 + work * 0.55 * sin(age * 19), hand: Float = work > 0.01 ? 0.75 - 0.55 * cos(age * 19) * work : -0.3
        list.append(LfI(pos: SIMD4<Float>(p * inch, 1.2), rot: SIMD4<Float>(atan2(c.way.y, c.way.x), 0.1 * sin(age * 0.9), 0.02, flap), look: SIMD4<Float>(0, 0, hand, min(1, min(age, c.life - age) * 1.5))))
    }
    /// Butterflies over the verge on the side of the trees (and a few on the other).
    private func butterflies(_ index: Int, _ inch: Float) {
        let first: Int = (index + 2) / 9, last: Int = (index + 52) / 9
        for k in first...max(first, last) {
            if own(k, 1) > 0.8 { continue }
            let o: Float = own(k, 2) * 60, w: Float = t * 0.6 + o; let right: Bool = own(k, 3) < 0.75
            let side: Float = right ? -4.3 - own(k, 4) * 1.6 : 8.0 + own(k, 4) * 1.6
            let wayX: Float = 1.3 * sin(w * 0.9) + 0.5 * sin(w * 2.7 + 1), wayY: Float = 0.7 * sin(w * 1.3 + 2) + 0.25 * sin(w * 3.9)
            let up: Float = 1.15 + own(k, 5) * 0.8 + 0.35 * sin(w * 1.7) + 0.12 * sin(w * 5.3)
            var p = beside(k * 9 + Int(own(k, 6) * 6), side + wayY, up); let y: Float = route.yaws[max(0, min(route.yaws.count - 1, k * 9))]
            p.x += cos(y) * wayX; p.y += sin(y) * wayX
            let stroke: Float = (t * 0.9 + o).truncatingRemainder(dividingBy: 1); let glide: Float = soft(0.72, 0.8, stroke) * (1 - soft(0.94, 1, stroke))
            let flap: Float = (0.35 + 0.85 * sin(t * 52 + o)) * (1 - glide) + 0.45 * glide
            list.append(LfI(pos: SIMD4<Float>(p * inch, 0.036 + 0.012 * own(k, 7)), rot: SIMD4<Float>(y + w + sin(w * 1.1) * 2, 0.2 * sin(w * 2), 0.35, flap), look: SIMD4<Float>(2, own(k, 8), 1, 1)))
        }
    }
    /// Leaves sinking out of the crowns on the right, rocking as they fall; each place sheds one every few seconds.
    private func leaves(_ index: Int, _ inch: Float) {
        let first: Int = (index + 3) / 7, last: Int = (index + 72) / 7
        for k in first...max(first, last) {
            if own(k, 11) > 0.78 { continue }
            let long: Float = 6.5 + own(k, 12) * 5, age: Float = (t + own(k, 13) * 40).truncatingRemainder(dividingBy: long); let n: Int = Int((t + own(k, 13) * 40) / long)
            let fall: Float = 0.95 + own(k, 14) * 0.35, from: Float = 5.2; let up: Float = from - fall * age; if up < 0.03 { continue }
            let q: Int = k &+ n &* 131; let rock: Float = age * (2.1 + own(q, 15)); let drift: Float = age * (0.35 + 0.35 * own(q, 16))
            let side: Float = -3.1 - own(q, 17) * 3.4 + drift + 0.28 * sin(rock)
            let p = beside(k * 7 + Int(own(q, 18) * 7), side, up + 0.05 * cos(rock * 2))
            let seen: Float = min(1, min(age * 1.5, up * 4))
            list.append(LfI(pos: SIMD4<Float>(p * inch, 0.10 + 0.06 * own(q, 19)), rot: SIMD4<Float>(own(q, 20) * 6.28 + age * 0.9, 0.75 * cos(rock), 0.35 * sin(rock * 0.8), 0), look: SIMD4<Float>(3, own(q, 21), 0, seen)))
        }
    }

    private let pipesLock = NSLock()
    /// Made while the game loads, off the drawing thread (Drive.swift, warm).
    func warm(_ format: MTLPixelFormat) { DispatchQueue.global(qos: .userInitiated).async { [weak self] in for j in [true, false] { _ = self?.pipe(format, joined: j); if SLLife.birdsShown { _ = self?.pipe(format, joined: j, bird: true) } } } }
    private func pipe(_ format: MTLPixelFormat, joined: Bool? = nil, bird: Bool = false) -> MTLRenderPipelineState? {
        let joining: Bool = joined ?? Playback.joining; let key: String = "\(format.rawValue)" + (joining ? "-j" : "") + (bird ? "-b" : ""); pipesLock.lock(); let have = pipes[key]; pipesLock.unlock(); if let p = have { return p }
        SLHitch.note("shader life-\(key)")
        guard let lib = library else { return nil }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: bird ? "bd_vert" : "life_vert"); d.fragmentFunction = lib.makeFunction(name: bird ? "bd_frag" : "life_frag")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float; d.rasterSampleCount = joining ? 1 : RenderSamples.count
        let a = d.colorAttachments[0]!; a.isBlendingEnabled = true; a.sourceRGBBlendFactor = .sourceAlpha; a.destinationRGBBlendFactor = .oneMinusSourceAlpha; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
        if joining { d.colorAttachments[1].pixelFormat = format; d.colorAttachments[1].writeMask = [] }
        do { let p = try device.makeRenderPipelineState(descriptor: d); pipesLock.lock(); pipes[key] = p; pipesLock.unlock(); return p } catch { NSLog("CELLS LIFE pipeline %@", "\(error)"); library = nil; return nil }
    }
    /// scenery: the depth in the tile is the cloud's pictures' (Playback.scene: 1 - 9.6 / distance in inches).
    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, sunTravels: SIMD3<Float>, size: SIMD2<Float>, focal: Float, scenery: Bool, format: MTLPixelFormat) {
        if list.isEmpty && flock.isEmpty { return }
        var u = LfU(vp: vp, eye: SIMD4<Float>(eye, scenery ? 1 : 0), sun: SIMD4<Float>(-sunTravels, 0), view: SIMD4<Float>(size.x * 0.5, size.y * 0.5, focal, 0))
        let each: Int = MemoryLayout<LfI>.stride                    // (48 bytes each: 4 kB is the most setVertexBytes takes)
        enc.setCullMode(.none)
        if !flock.isEmpty, let deep = birdTest, let p = pipe(format, bird: true) {
            var lit: LfU = u; lit.sun = SIMD4<Float>(SLLife.sun, 0); enc.setVertexBytes(&lit, length: MemoryLayout<LfU>.stride, index: 1)
            enc.setRenderPipelineState(p); enc.setDepthStencilState(deep); enc.setVertexBytes(flock, length: each * flock.count, index: 2)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 228, instanceCount: flock.count)
        }
        guard !list.isEmpty, let dt = test, let p = pipe(format) else { return }
        enc.setVertexBytes(&u, length: MemoryLayout<LfU>.stride, index: 1)
        var some = Array(list.prefix(84)); enc.setRenderPipelineState(p); enc.setDepthStencilState(dt)
        enc.setVertexBytes(&some, length: each * some.count, index: 2)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 132, instanceCount: some.count)
    }

    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct LfI { float4 pos; float4 rot; float4 look; };
    struct LfU { float4x4 vp; float4 eye; float4 sun; float4 view; };
    struct LfV { float4 position [[position]]; float across; float half_; float seen; float3 colour; float3 under; };
    struct LfP { float3 c; float3 h; float r; };                       // a point of a ribbon in the creature's own axes (x ahead, y left, z up): its middle, half its width as it lies, half its thickness
    static float lf_soft(float a, float b, float x) { float q = clamp((x - a) / (b - a), 0.0, 1.0); return q * q * (3.0 - 2.0 * q); }
    static float lf_bump(float x, float at, float wide) { float q = (x - at) / wide; return exp(-q * q); }
    static LfP lf_at(int kind, int part, float t, float flap, float hand) {
        LfP o; o.c = float3(0.0, 0.0, 0.0); o.h = float3(0.0, 0.0, 0.0); o.r = 0.0; float sd = part == 1 ? 1.0 : -1.0;
        if (kind == 2) {                                               // a butterfly: 1 is half its span
            if (part == 0) { o.c = float3(0.32 - 0.7 * t, 0.0, 0.0); o.r = 0.055 * sin(3.14159 * (0.12 + 0.8 * t)); return o; }
            float y = 0.95 * t + 0.02; o.c = float3(0.06 + 0.16 * t, sd * y * cos(flap), y * sin(flap)); o.h = float3(0.10 + 0.42 * sin(3.14159 * (0.16 + 0.72 * t)), 0.0, 0.0); o.r = 0.004; return o;
        }
        if (kind == 3) {                                               // a leaf, 1 long
            if (part == 1) { float q = 1.0 - t; o.c = float3(t - 0.5, 0.0, 0.10 * t * q); o.h = float3(0.0, 0.62 * sqrt(max(t * q, 0.0)) * (1.12 - 0.5 * t), 0.0); o.r = 0.004; }
            return o;
        }
        bool fr = kind == 1;                                           // a gull (0), a frigate bird (1): metres at a span of 1.35
        if (part == 0) {
            float len = fr ? 0.52 : 0.42; o.c = float3(0.2 - len * t, 0.0, 0.0); float tail = lf_soft(0.78, 1.0, t);
            o.r = 0.05 * lf_bump(t, 0.44, 0.2) + 0.026 * lf_bump(t, 0.17, 0.075) + 0.007; o.h = float3(0.0, (fr ? 0.035 : 0.05) * tail, 0.0); return o;
        }
        float arm = fr ? 0.26 : 0.28, whole = 0.64, s = t * whole, a2 = flap * hand; float yy, zz, x, half_;
        if (s < arm) { float q = s / arm; yy = s * cos(flap); zz = s * sin(flap); x = 0.05 + 0.065 * q * (2.0 - q); half_ = (fr ? 0.05 : 0.072) * (1.0 - 0.12 * q); }
        else { float q = (s - arm) / (whole - arm); yy = arm * cos(flap) + (s - arm) * cos(a2); zz = arm * sin(flap) + (s - arm) * sin(a2); x = 0.115 - (fr ? 0.24 : 0.2) * q * sqrt(q); half_ = (fr ? 0.044 : 0.063) * (1.0 - q * q) + 0.007; }
        o.c = float3(x - half_, sd * (0.03 + yy), zz + 0.012); o.h = float3(half_, 0.0, 0.0); o.r = 0.004; return o;
    }
    static float3 lf_turn(float3 p, float4 r) {
        float cy = cos(r.x), sy = sin(r.x), cr = cos(r.y), sr = sin(r.y), cp = cos(r.z), sp = sin(r.z);
        p = float3(p.x, p.y * cr - p.z * sr, p.y * sr + p.z * cr); p = float3(p.x * cp - p.z * sp, p.y, p.x * sp + p.z * cp);
        return float3(p.x * cy - p.y * sy, p.x * sy + p.y * cy, p.z);
    }
    static float3 lf_show(float3 c) { c = c / (1.0 + 0.28 * c); c = clamp(c, 0.0, 1.0); return select(1.055 * pow(max(c, float3(0.0031308)), float3(1.0 / 2.4)) - 0.055, 12.92 * c, c <= float3(0.0031308)); }
    static float3 lf_light(float3 alb, float3 n, float3 l, float thin) {     // the cloud's pictures' sun, sky and the bright ground's return
        float d = dot(n, l); return alb * (float3(1.25, 1.17, 1.02) * (max(d, 0.0) + thin * max(-d, 0.0)) + mix(float3(0.24, 0.24, 0.21), float3(0.30, 0.38, 0.50), 0.5 + 0.5 * n.z)); }
    vertex LfV life_vert(uint vid [[vertex_id]], uint iid [[instance_id]], constant LfU &u [[buffer(1)]], constant LfI *b [[buffer(2)]]) {
        LfI q = b[iid]; int kind = int(q.look.x + 0.5); int part = vid < 48u ? 0 : (vid < 90u ? 1 : 2); uint k = part == 0 ? vid : (part == 1 ? vid - 48u : vid - 90u);
        uint seg = k / 6u, c = k % 6u; float side = (c == 0u || c == 3u || c == 5u) ? -1.0 : 1.0, end = (c == 2u || c == 4u || c == 5u) ? 1.0 : 0.0;
        float t = (float(seg) + end) / (part == 0 ? 8.0 : 7.0), k0 = q.pos.w * 39.3700787;
        LfP p0 = lf_at(kind, part, t, q.rot.w, q.look.z), p1 = lf_at(kind, part, min(t + 0.03, 1.0), q.rot.w, q.look.z), p2 = lf_at(kind, part, max(t - 0.03, 0.0), q.rot.w, q.look.z);
        float3 C = q.pos.xyz + lf_turn(p0.c, q.rot) * k0, T = lf_turn(p1.c - p2.c, q.rot) * k0, H = lf_turn(p0.h, q.rot) * k0;
        LfV o; float4 at = u.vp * float4(C, 1.0); float2 s0 = at.xy / at.w * u.view.xy;
        float4 e1 = u.vp * float4(C + T, 1.0), e2 = u.vp * float4(C + H, 1.0); float2 way = e1.xy / e1.w * u.view.xy - s0, across = e2.xy / e2.w * u.view.xy - s0;
        float wl = length(way); way = wl > 0.0001 ? way / wl : float2(1.0, 0.0); float2 nrm = float2(-way.y, way.x); if (nrm.y < 0.0) nrm = -nrm;      // nrm: to the ribbon's upper side on the screen
        float flat_ = abs(dot(across, nrm)), px = u.view.z / max(at.w, 1.0), true_ = max(flat_, p0.r * k0 * px), wide = max(true_, 0.55), grow = wide + 0.8;
        o.across = side * grow; o.half_ = wide; o.seen = min(1.0, true_ / 0.55) * q.look.w; if (p0.r <= 0.0 || at.w < 12.0) o.seen = 0.0;
        // its light: a wing by its own plane, both faces; a body from above and from below, mixed over its width
        float3 l = normalize(u.sun.xyz), v = normalize(u.eye.xyz - C); float3 alb, low; float hue = q.look.y;
        if (kind == 0) { alb = part == 0 ? float3(0.84, 0.84, 0.82) : mix(float3(0.42, 0.44, 0.47), float3(0.05, 0.05, 0.055), lf_soft(0.80, 0.90, t)); low = part == 0 ? alb : mix(float3(0.80, 0.80, 0.79), float3(0.07, 0.07, 0.075), lf_soft(0.86, 0.93, t));
            if (part == 0 && t < 0.075) { alb = float3(0.72, 0.45, 0.06); low = alb; } }
        else if (kind == 1) { alb = float3(0.035, 0.032, 0.032); low = alb; }
        else if (kind == 2) { alb = hue < 0.35 ? float3(0.64, 0.50, 0.09) : (hue < 0.6 ? float3(0.55, 0.20, 0.03) : (hue < 0.85 ? float3(0.70, 0.71, 0.66) : float3(0.08, 0.21, 0.42))); if (part == 0) alb = float3(0.05, 0.04, 0.03); else alb = mix(alb, alb * 0.25, lf_soft(0.82, 1.0, t)); low = alb * 0.85; }
        else { alb = mix(float3(0.24, 0.18, 0.05), hue < 0.5 ? float3(0.13, 0.18, 0.04) : float3(0.17, 0.09, 0.035), clamp(hue * 1.7 - 0.2, 0.0, 1.0)); low = alb * 1.1; }
        float3 up, down;
        if (part == 0) { up = lf_light(alb, normalize(float3(0.0, 0.0, 1.0) + v * 0.5), l, 0.0); down = lf_light(low, normalize(float3(0.0, 0.0, -1.0) + v * 0.8), l, 0.0); }
        else { float3 n = cross(H, T); float nn = length(n); n = nn > 0.000001 ? n / nn : float3(0.0, 0.0, 1.0); float3 top = lf_turn(float3(0.0, 0.0, 1.0), q.rot); if (dot(n, top) < 0.0) n = -n;
            bool above = dot(n, v) > 0.0; up = lf_light(above ? alb : low, above ? n : -n, l, kind >= 2 ? 0.55 : 0.3); down = up; }
        float far_ = 1.0 - exp(-distance(u.eye.xyz, C) / 39.37 / 1500.0); float3 haze = float3(0.50, 0.61, 0.74);
        o.colour = mix(up, haze, far_); o.under = mix(down, haze, far_);
        at.xy += side * grow * nrm / u.view.xy * at.w; if (u.eye.w > 0.5) at.z = at.w - 9.6; o.position = at; return o;
    }
    fragment half4 life_frag(LfV in [[stage_in]]) {
        float a = clamp(in.half_ + 0.5 - abs(in.across), 0.0, 1.0) * in.seen; if (a < 0.004) discard_fragment();
        float h = clamp(0.5 + 0.5 * in.across / max(in.half_, 0.001), 0.0, 1.0); return half4(half3(lf_show(mix(in.under, in.colour, lf_soft(0.15, 0.75, h)))), half(a));
    }
    // ---- The birds since 25 December, 22:00 (pos: inches, half its span in metres; rot: heading, bank, pitch, the arm's angle; look: 0 gull, 1 tern, 2 frigate bird, the hand's angle, how far it is folded, strength).
    // One bird is three ribbons: a body like a drop, two wings that bend smoothly at the wrist. Lengths are in halves of its span. Its edge is the ribbon's true cover of the pixel (the chip's own, where the
    // scenery has fewer of them), so a wing thinner than a pixel is fainter, not wider; far off the whole bird goes. The whole bird stands in one depth, two pixels beyond its edge too.
    struct BdV { float4 position [[position]]; float across; float half_; float seen; float3 up; float3 under; };
    static float bd_hinge(float s, float at, float w) { float a = s - at; return 0.5 * (sqrt(a * a + w * w) + a); }
    static LfP bd_at(int kind, int part, float t, float arm, float hand, float fold) {
        LfP o; float sd = part == 1 ? 1.0 : -1.0; bool fr = kind == 2;
        if (part == 0) {
            float len = fr ? 0.86 : (kind == 1 ? 0.80 : 0.72), tail = lf_soft(0.70, 1.0, t); o.c = float3(0.36 - len * t, 0.0, -0.006);
            float r = (fr ? 0.058 : 0.076) * lf_bump(t, 0.40, 0.21) + 0.036 * lf_bump(t, 0.15, 0.075) + 0.012; o.r = r * lf_soft(-0.02, 0.13, t) * (1.0 - 0.55 * tail);
            o.h = float3(0.0, (fr ? 0.05 : 0.095) * tail, 0.0); return o;
        }
        float wrist = fr ? 0.40 : 0.42, H = bd_hinge(t, wrist, 0.10) - bd_hinge(0.0, wrist, 0.10), s = t - H;
        float3 d1 = normalize(float3(fr ? 0.26 : 0.20, cos(arm), sin(arm))), d2 = normalize(float3((fr ? -0.50 : (kind == 1 ? -0.46 : -0.34)) - 0.55 * fold, cos(hand), sin(hand))) * (1.0 - 0.14 * fold), c = d1 * s + d2 * H;
        float full = (fr ? 0.215 : (kind == 1 ? 0.185 : 0.235)) * (1.0 - 0.12 * t) * pow(clamp(1.0 - t * t * t, 0.0, 1.0), 0.75) * (1.0 - 0.22 * (1.0 - lf_soft(0.0, 0.16, t))), half_ = 0.5 * full;
        o.c = float3(c.x + 0.055, sd * (0.03 + 0.97 * c.y), 0.97 * c.z + 0.014); o.h = float3(half_, 0.0, half_ * (0.15 - 0.08 * t)); o.r = 0.085 * full; return o;
    }
    // the pictures' sun and sky, and what sea and sand send back from below; through: how much of the sun a wing lets by
    static float3 bd_light(float3 alb, float3 n, float3 l, float through) { float d = dot(n, l);
        return alb * (float3(1.22, 1.17, 1.07) * (max(d, 0.0) + through * max(-d, 0.0)) + mix(float3(0.25, 0.275, 0.285), float3(0.30, 0.38, 0.50), 0.5 + 0.5 * n.z)); }
    vertex BdV bd_vert(uint vid [[vertex_id]], uint iid [[instance_id]], constant LfU &u [[buffer(1)]], constant LfI *b [[buffer(2)]]) {
        LfI q = b[iid]; int kind = int(q.look.x + 0.5); int part = vid < 60u ? 0 : (vid < 144u ? 1 : 2); uint k = part == 0 ? vid : (part == 1 ? vid - 60u : vid - 144u);
        uint seg = k / 6u, c = k % 6u; float side = (c == 0u || c == 3u || c == 5u) ? -1.0 : 1.0, end = (c == 2u || c == 4u || c == 5u) ? 1.0 : 0.0;
        float t = (float(seg) + end) / (part == 0 ? 10.0 : 14.0), k0 = q.pos.w * 39.3700787, arm = q.rot.w, hand = q.look.y, fold = q.look.z;
        LfP p0 = bd_at(kind, part, t, arm, hand, fold), p1 = bd_at(kind, part, min(t + 0.03, 1.0), arm, hand, fold), p2 = bd_at(kind, part, max(t - 0.03, 0.0), arm, hand, fold);
        float3 C = q.pos.xyz + lf_turn(p0.c, q.rot) * k0, T = lf_turn(p1.c - p2.c, q.rot) * k0, H = lf_turn(p0.h, q.rot) * k0;
        BdV o; float4 mid = u.vp * float4(q.pos.xyz, 1.0), at = u.vp * float4(C, 1.0); if (mid.w < 400.0) { o.position = float4(0.0, 0.0, -2.0, 1.0); o.across = 0.0; o.half_ = 0.0; o.seen = 0.0; o.up = float3(0.0); o.under = float3(0.0); return o; }      // (behind the camera, or within ten metres)
        float2 s0 = at.xy / at.w * u.view.xy; float4 e1 = u.vp * float4(C + T, 1.0), e2 = u.vp * float4(C + H, 1.0);
        float2 way = e1.xy / e1.w * u.view.xy - s0, across = e2.xy / e2.w * u.view.xy - s0;
        float wl = length(way); way = wl > 0.0001 ? way / wl : float2(1.0, 0.0); float2 nrm = float2(-way.y, way.x); if (nrm.y < 0.0) nrm = -nrm;
        float px = u.view.z / at.w, wide = length(float2(dot(across, nrm), p0.r * k0 * px)), grow = wide + 3.2;
        o.across = side * grow; o.half_ = wide; o.seen = q.look.w * lf_soft(3.6, 6.8, 2.0 * k0 * u.view.z / mid.w);
        float3 l = normalize(u.sun.xyz), v = normalize(u.eye.xyz - C), alb, low;
        if (kind == 2) { alb = float3(0.035, 0.032, 0.032); low = alb; }
        else if (part == 0) { alb = float3(0.78, 0.78, 0.76); low = float3(0.76, 0.76, 0.75); }
        else { float tip = lf_soft(0.74, 0.95, t), m = kind == 1 ? 0.52 : 0.36; alb = mix(float3(m, m * 1.03, m * 1.08), float3(0.06, 0.06, 0.065), tip * (kind == 1 ? 0.6 : 1.0)); low = mix(float3(0.70, 0.70, 0.69), float3(0.12, 0.12, 0.125), tip * (kind == 1 ? 0.55 : 0.9)); }
        float3 up, under;
        if (part == 0) { up = bd_light(alb, normalize(float3(0.0, 0.0, 1.0) + v * 0.5), l, 0.0); under = bd_light(low, normalize(float3(0.0, 0.0, -1.0) + v * 0.6), l, 0.10); }
        else { float3 n = cross(H, T); float nn = length(n); n = nn > 0.000001 ? n / nn : float3(0.0, 0.0, 1.0); if (dot(n, lf_turn(float3(0.0, 0.0, 1.0), q.rot)) < 0.0) n = -n;
            up = mix(bd_light(low, -n, l, kind == 2 ? 0.03 : 0.18), bd_light(alb, n, l, 0.12), lf_soft(-0.06, 0.06, dot(n, v))); under = up; }
        float far_ = 1.0 - exp(-distance(u.eye.xyz, C) / 39.37 / 1500.0); float3 haze = float3(0.50, 0.61, 0.74); o.up = mix(up, haze, far_); o.under = mix(under, haze, far_);
        at.xy += side * grow * nrm / u.view.xy * at.w; float deep = u.eye.w > 0.5 ? 1.0 - 9.6 / mid.w : mid.z / mid.w; at.z = (deep - 6.0e-7 * float(part)) * at.w; o.position = at; return o;
    }
    static float bd_cover(float x) { float q = clamp(x * 0.5 + 0.5, 0.0, 1.0); return q * q * (3.0 - 2.0 * q); }
    fragment half4 bd_frag(BdV in [[stage_in]]) {
        float cell = clamp(length(float2(dfdx(in.across), dfdy(in.across))), 0.8, 2.2), r = 1.2 * cell; if (in.seen < 0.01 || abs(in.across) > in.half_ + 1.4 * cell) discard_fragment();
        float a = (bd_cover((in.across + in.half_) / r) - bd_cover((in.across - in.half_) / r)) * in.seen, h = clamp(0.5 + 0.5 * in.across / max(in.half_, 0.3), 0.0, 1.0);
        return half4(half3(lf_show(mix(in.under, in.up, lf_soft(0.1, 0.9, h)))), half(a));
    }
    """
}

/// One bird (25 December 2026): it flies up and down a stretch of the shore, on the wind most of the time, a few unhurried beats now and then, each to its own measure. It leans before it turns, and turns
/// about over the sea, never toward the road. Metres; heights over the sea's level (the sea stands at 0.1).
struct SLBird {
    let kind: Int, centre: Float, reach: Float, lane: Float, up: Float, span: Float, speed: Float, rate: Float, own: Float
    private(set) var place: SIMD2<Float>, z: Float, heading: Float, bank: Float = 0, rise: Float = 0, work: Float = 0
    private var i: Int, way: Float, roll: Float = 0, t: Float, beat: Float, left: Float = 0, rest: Float
    private static let wind: Float = 1.8                          // (along the shore, m/s: with it they pass quicker than against it)

    init(kind: Int, at: Int, reach: Float, lane: Float, up: Float, way: Float, dice: [Float], route: DriveRoute) {
        self.kind = kind; centre = Float(at); self.reach = reach; self.lane = lane; self.up = up; self.way = way
        let spans: [Float] = [1.28 + 0.2 * dice[0], 0.92 + 0.12 * dice[0], 2.25]; span = spans[kind]
        let speeds: [Float] = [9.6, 9.0, 11.0]; speed = speeds[kind] + 1.6 * dice[1]
        let rates: [Float] = [2.6, 2.95, 1.9]; rate = rates[kind] + 0.35 * dice[2]
        own = dice[3] * 6.283; t = dice[4] * 20; beat = dice[5]; rest = 2 + dice[6] * 9
        let k: Int = max(5, min(route.points.count - 6, at)); i = k; let y: Float = route.yaws[k], p: SIMD3<Float> = route.points[k]
        place = SIMD2<Float>(p.x - sin(y) * lane, p.y + cos(y) * lane); z = up; heading = way > 0 ? y : y + Float.pi
    }
    mutating func step(_ dt: Float, _ route: DriveRoute, _ rnd: () -> Float) {
        t += dt; var ahead: Float = 0, yaw: Float = 0, aside: Float = 0
        for _ in 0..<6 {                                          // where it is beside the road
            yaw = route.yaws[i]; let p: SIMD3<Float> = route.points[i]; let dx: Float = place.x - p.x, dy: Float = place.y - p.y
            ahead = dx * cos(yaw) + dy * sin(yaw); aside = dy * cos(yaw) - dx * sin(yaw)
            if ahead > 1 && i < route.points.count - 2 { i += 1 } else if ahead < -1 && i > 1 { i -= 1 } else { break }
        }
        let past: Float = (Float(i) + ahead - centre) * way; if past > reach { way = -way }
        // the way it would like to go: along the shore, back toward its own distance from it, never quite straight
        let want: Float = lane + 6 * sin(t * 0.13 + own); let near: Float = max(0, 56 - aside) * 0.05; let out: Float = max(-0.45, min(0.6, (want - aside) * 0.016 + near))
        var goal: Float = way > 0 ? yaw + out : yaw + Float.pi - out; goal += 0.22 * sin(t * 0.31 + own * 2)
        var turn: Float = atan2(sin(goal - heading), cos(goal - heading)); if abs(turn) > 1.9 { turn = way < 0 ? 1.9 : -1.9 }          // (turning about: by the sea's side)
        let mosts: [Float] = [0.42, 0.45, 0.2]; let most: Float = mosts[kind]; let rock: Float = 0.11 * sin(t * 0.62 + own) + 0.07 * sin(t * 1.13 + own * 3)          // (the wind rocks it)
        let lean: Float = max(-most, min(most, 0.42 * turn + rock))
        let pull: Float = (lean - bank) * 3.2; roll += (pull - 3.5 * roll) * dt; bank += roll * dt
        let around: Float = 9.81 * tan(bank) / speed; heading += around * dt
        // a few beats, then a long glide
        let low: Bool = up < 6
        if left > 0 {
            beat += rate * dt; left -= rate * dt; work += (1 - work) * min(1, dt * 5)
            if left <= 0 { let least: [Float] = [4, 3, 40], more: [Float] = [9, 6, 60]; rest = least[kind] + more[kind] * rnd() }
        } else {
            if work > 0.02 { beat += rate * dt }
            work -= work * min(1, dt * 4); rest -= dt; let sunk: Bool = z < up - (up > 8 ? 2.6 : 0.4)
            if (rest < 0 || sunk) && abs(bank) < 0.3 { left = 3 + (rnd() * 5).rounded(.down) }
        }
        if beat > 64 { beat -= 64 }
        let air: Float = 0.45 * sin(t * 0.17 + own * 3) + 0.25 * sin(t * 0.41 + own)
        let hold: Float = low ? 0.5 : 0.06, give: Float = low ? 0.12 : 1, push: Float = low ? 0.15 : 0.7
        var climb: Float = (up - z) * hold; climb += give * air; climb += work * push - 0.12
        let soon: Float = min(1, dt * 0.9), wanted: Float = max(-1.2, min(1.2, climb)); rise += (wanted - rise) * soon; z += rise * dt
        let blow: Float = SLBird.wind; let vx: Float = cos(heading) * speed + cos(yaw) * blow, vy: Float = sin(heading) * speed + sin(yaw) * blow
        place += SIMD2<Float>(vx, vy) * dt
    }
    /// How its wings stand: held a little up to the wrist and a little down beyond it; in a beat the hand comes after the arm and folds on the way up.
    var wing: (arm: Float, hand: Float, fold: Float, heave: Float) {
        let a: Float = 6.2831853 * beat; let arms: [Float] = [0.17, 0.13, 0.20], hands: [Float] = [-0.07, -0.10, -0.12]
        let quiver: Float = 0.02 * sin(t * 0.9 + own), quiver2: Float = 0.02 * sin(t * 1.3 + own * 2)
        let stroke: Float = 0.44 * sin(a) - 0.02, after: Float = 0.60 * sin(a - 0.75) + 0.02, upward: Float = max(0, cos(a))
        let arm: Float = arms[kind] + quiver + work * stroke, hand: Float = hands[kind] + quiver2 + work * after
        let fold: Float = 0.8 * work * upward + 0.10 * abs(bank)
        return (arm, hand, fold, -0.03 * work * sin(a))
    }
}
