// SALTLINE: what makes the place alive (23 December 2026). One wind with gusts, the sound of the shore, the forest and what the
// car passes, surf that rolls in and runs up the sand, cloud shadows that slide over road and sea, leaves and blown sand on the
// road that the car stirs up. Everything is made on the phone as it plays: no recordings, no pictures.
// Off switches (launch arguments): -no-alive (all of it), -no-alive-sound, -no-alive-wind, -no-alive-clouds, -no-alive-surf, -no-alive-leaves.
// Docs/SALTLINE-ALIVE.md says what each costs and how it was checked.
import AVFoundation
import Foundation
import Metal
import QuartzCore
import simd
import UIKit

final class Alive {
    static var shared: Alive?
    struct Parts { var sound = true, wind = true, clouds = true, surf = true, leaves = true
        init() { let a = LaunchArgs.all; let on = !a.contains("-no-alive")
            sound = on && !a.contains("-no-alive-sound"); wind = on && Playback.plantsBlow && !a.contains("-no-alive-wind"); clouds = on && !a.contains("-no-alive-clouds")
            surf = on && !a.contains("-no-alive-surf"); leaves = on && Playback.plantsBlow && !a.contains("-no-alive-leaves") }          // (no leaves and sand blown over the road without a wind)
        var any: Bool { return sound || wind || clouds || surf || leaves }
    }
    let parts = Parts()
    /// Where the wind blows (along the ground, unit): off the sea and up the road.
    static let windTo = SIMD2<Float>(0.8, 0.6)
    private let device: MTLDevice; private var library: MTLLibrary?; private var pipes: [String: MTLRenderPipelineState] = [:]; private var depthTest: MTLDepthStencilState?
    private let points: [SIMD3<Float>]; private let yaws: [Float]; private var poles: [(at: Int, side: Float)] = []
    private var sound: AliveSound?; private let day: Bool
    private var cloudAt = SIMD2<Float>(0, 0); private var seed: UInt32 = 90_210

    init?(device: MTLDevice, folder: URL, daylight: Bool, quiet: Bool) {
        guard parts.any, let route = try? DriveRoute(url: folder.appendingPathComponent("openworld-poses.json")), route.points.count > 60 else { return nil }
        self.device = device; points = route.points; yaws = route.yaws; day = daylight
        if parts.surf || parts.leaves {
            do { library = try device.makeLibrary(source: Alive.source, options: nil) } catch { NSLog("CELLS ALIVE shader error %@", "\(error)") }
            let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .lessEqual; dd.isDepthWriteEnabled = false; depthTest = device.makeDepthStencilState(descriptor: dd)
        }
        if let d = try? Data(contentsOf: folder.appendingPathComponent("sky.json")), let j = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any], let list = j["poles"] as? [[NSNumber]] {
            for q in list where q.count >= 2 {                              // the route point each pole stands beside, and on which side (+1 left)
                let x = q[0].floatValue, y = q[1].floatValue; var best = 0; var bd = Float.greatestFiniteMagnitude
                for i in 0..<points.count { let dx = points[i].x - x, dy = points[i].y - y; let e = dx * dx + dy * dy; if e < bd { bd = e; best = i } }
                if bd < 400 { let h = yaws[best]; poles.append((at: best, side: (x - points[best].x) * -sin(h) + (y - points[best].y) * cos(h) > 0 ? 1 : -1)) }
            }
        }
        if parts.leaves { for _ in 0..<Alive.leafCount { leaves.append(Leaf()) } }
        if parts.sound, !quiet { sound = AliveSound() }
        NSLog("CELLS ALIVE sound=%@ wind=%@ clouds=%@ surf=%@ leaves=%@ poles=%lld", sound != nil ? "on" : "off", parts.wind ? "on" : "off", parts.clouds ? "on" : "off", parts.surf ? "on" : "off", parts.leaves ? "on" : "off", Int64(poles.count))
    }
    private func rnd() -> Float { seed = seed &* 1_664_525 &+ 1_013_904_223; return Float(seed >> 8) / Float(1 << 24) }
    /// The clock the level's shader uses (SurfaceWorld.frameUniforms), so that sound, leaves and palms feel the same gust.
    static var clock: Float { return Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 900)) }
    /// How hard it blows at a place (metres), 0 to 1: gusts travel with the wind. The same lines stand in Surface.swift (alive_gust).
    static func gust(_ p: SIMD2<Float>, _ t: Float) -> Float {
        let a: Float = simd_dot(p, windTo)
        let g: Float = 0.5 + 0.28 * sin(0.42 * t - 0.045 * a) + 0.22 * sin(0.97 * t - 0.021 * a + 1.7)
        return max(0, min(1, g))
    }
    /// What the level's shader takes: wind 0/1, how dark a cloud's shadow is, and how far the clouds have moved (metres).
    var uniform: SIMD4<Float> { return SIMD4<Float>(parts.wind ? 1 : 0, parts.clouds && day ? Alive.cloudDark : 0, cloudAt.x, cloudAt.y) }
    static let cloudDark: Float = 0.5
    /// How much of the sun reaches a place (metres) past the clouds. The same lines stand in Surface.swift.
    func sunPast(_ p: SIMD2<Float>) -> Float {
        guard parts.clouds, day else { return 1 }
        let c = p - cloudAt
        let v: Float = sin(c.x * 0.0131 + 1.3 * sin(c.y * 0.0093)) + sin(c.y * 0.0117 + 1.1 * sin(c.x * 0.0071 + 2))
        let s: Float = max(0, min(1, (v - 0.6) / 0.7)); return 1 - Alive.cloudDark * s * s * (3 - 2 * s)
    }

    // MARK: the shore, found from the level's own ground a little at a time while driving

    struct Shore { var at = SIMD2<Float>(0, 0); var out = SIMD2<Float>(0, 0); var up = SIMD2<Float>(0, 0); var along: Float = 0; var ok = false; var done = false }     // up: the sand's height 4 m and 8 m in from the water
    static let every = 5; private var shores: [Int: Shore] = [:]; private var looking = 0; private var probe: Float = 0; private var lastLand: Float = 0; private var fine = false
    private(set) var shoreDistance: Float = 60; private(set) var seaDirection = SIMD2<Float>(0, 1); private var seaSide: Float = 1

    private func height(_ s: SurfaceWorld, _ x: Float, _ y: Float, _ top: Float) -> Float? {
        let o = SIMD3<Float>(x, y, top) * inchesPerMetre
        guard let t = s.cast(o, SIMD3<Float>(0, 0, -1), maxT: (top + 4) * inchesPerMetre) else { return nil }
        return (o.z - t) / inchesPerMetre
    }
    /// A few rays a frame: from the road toward the sea until the ground is under water; then finer, and the sand's slope there.
    private func findShore(_ s: SurfaceWorld, index: Int) {
        var rays = 2; var k = max(0, (index - 40) / Alive.every); let last = min(points.count - 2, index + 380) / Alive.every
        while k <= last, rays > 0 {
            if let h = shores[k], h.done { k += 1; continue }
            let i = min(points.count - 2, k * Alive.every); let p = points[i]; let n = SIMD2<Float>(-sin(yaws[i]), cos(yaws[i])) * seaSide
            if looking != k { looking = k; probe = 8; lastLand = 6; fine = false }
            guard s.ready(at: SIMD3<Float>(p.x + n.x * probe, p.y + n.y * probe, 1) * inchesPerMetre) else { return }      // that ground has not arrived yet
            let q = SIMD2<Float>(p.x, p.y) + n * probe; let z = height(s, q.x, q.y, p.z + 6) ?? -1; rays -= 1
            if z > 0.02 {
                lastLand = probe; probe += fine ? 1 : 4
                if probe > 96 { var none = Shore(); none.done = true; shores[k] = none; k += 1 }
            } else if !fine { fine = true; probe = max(6, lastLand + 1) }
            else {
                var h = Shore(); h.at = q; h.out = n; h.done = true; h.ok = true; h.along = Float(k * Alive.every)
                let a = q - n * 4, b = q - n * 8
                h.up = SIMD2<Float>(height(s, a.x, a.y, p.z + 6) ?? 0.2, height(s, b.x, b.y, p.z + 6) ?? 0.5); rays -= 2
                if h.up.x > 1.6 { h.up = SIMD2<Float>(0.1, 0.1) }       // rock or a wall at the water: nothing runs up it
                shores[k] = h; k += 1
            }
        }
    }

    // MARK: leaves and blown sand

    struct Leaf { var p = SIMD3<Float>(0, 0, 0); var v = SIMD3<Float>(0, 0, 0); var turn: Float = 0; var tilt: Float = 0; var spin: Float = 0; var size: Float = 0.06; var kind: Float = 0; var on = false }
    static let leafCount = 60; static let sandCount = 6
    private var leaves: [Leaf] = []; private var floorZ: Float = 0

    private func moveLeaves(dt: Float, t: Float, car: SIMD2<Float>, yaw: Float, speed: Float, index: Int) {
        let f = SIMD2<Float>(cos(yaw), sin(yaw)), side = SIMD2<Float>(-sin(yaw), cos(yaw))
        for k in leaves.indices {
            var l = leaves[k]; let sand = k < Alive.sandCount
            let d = SIMD2<Float>(l.p.x, l.p.y) - car; let ahead = simd_dot(d, f), off = simd_dot(d, side)
            if !l.on || ahead < -28 || ahead > 95 || abs(off) > 40 {
                let first = !l.on; let i = min(points.count - 2, max(0, index + Int(first ? rnd() * 80 : 45 + rnd() * 40)))
                let y = yaws[i], w = (rnd() * 2 - 1) * 6.2 + 1.8           // across the road and its shoulders (the route is the middle of the right lane)
                l.p = SIMD3<Float>(points[i].x - sin(y) * w, points[i].y + cos(y) * w, points[i].z - 1.2 + 0.015); l.v = SIMD3<Float>(0, 0, 0); l.on = true
                l.turn = rnd() * 6.28; l.tilt = 0; l.spin = 0; l.size = sand ? 1.4 + rnd() * 1.6 : 0.03 + rnd() * 0.032; l.kind = sand ? 2 : (rnd() < 0.3 ? 1 : 0)
                leaves[k] = l; continue
            }
            let i = min(points.count - 2, max(0, index + Int(ahead))); let floor = points[i].z - 1.2 + 0.015
            let g = Alive.gust(SIMD2<Float>(l.p.x, l.p.y), t); let blow = Alive.windTo * (0.5 + 4.2 * g * g)
            if sand { l.p.x += blow.x * dt * 1.2; l.p.y += blow.y * dt * 1.2; l.p.z = floor + 0.02; l.turn = atan2(Alive.windTo.y, Alive.windTo.x); l.tilt = g; leaves[k] = l; continue }
            let low = l.p.z - floor < 0.03
            // the air the car drags along: behind it and beside its tail
            let wake: Float = max(0, min(1, (speed - 4) / 22)) * max(0, 1 - abs(off) / 1.9) * (ahead < 0.5 && ahead > -9 ? 1 + ahead / 9.5 : 0)
            if wake > 0.02 {
                let swirl: Float = sin(t * 9 + Float(k) * 2.1); let drag = f * (speed * 0.45 * wake) + side * (swirl * 3.2 * wake)
                l.v.x += (drag.x - l.v.x) * min(1, dt * 7); l.v.y += (drag.y - l.v.y) * min(1, dt * 7); l.v.z += dt * wake * (16 + 10 * swirl); l.spin = 14 * wake
            }
            if low, wake <= 0.02 {
                // lying: a gust above what holds it lifts it and sets it tumbling
                let hold: Float = 0.55 + 0.35 * fract(Float(k) * 0.618)
                if g > hold { l.v.x = blow.x * 0.7; l.v.y = blow.y * 0.7; l.v.z = 0.5 + rnd() * 0.9; l.spin = 6 + 6 * g } else { let s = max(0, 1 - dt * 7); l.v.x *= s; l.v.y *= s; l.v.z = 0; l.spin *= s; l.tilt *= s }
            } else {
                let s = min(1, dt * 1.6); l.v.x += (blow.x - l.v.x) * s; l.v.y += (blow.y - l.v.y) * s
                l.v.z += (-0.9 + 0.5 * sin(t * 3.1 + Float(k)) - l.v.z) * min(1, dt * 3)            // a leaf falls slowly and rocks as it falls
            }
            l.p += l.v * dt; if l.p.z < floor { l.p.z = floor; l.v.z = 0 }
            l.turn += l.spin * dt * 0.6; if !low { l.tilt += l.spin * dt }
            leaves[k] = l
        }
    }
    private func fract(_ x: Float) -> Float { return x - x.rounded(.down) }

    // MARK: one step a frame

    private var passed = 0; private var polePan: Float = -1; private var lastIndex = 0
    func step(dt dtIn: Float, drive d: DriveMode, surface: SurfaceWorld?) {
        let dt = max(0, min(0.05, dtIn)), t = Alive.clock; cloudAt += Alive.windTo * (7.5 * dt); if simd_length(cloudAt) > 40_000 { cloudAt = SIMD2<Float>(0, 0) }
        let i = max(0, min(points.count - 2, d.routeIndex)); let car = SIMD2<Float>(d.car.pos.x, d.car.pos.y), speed = abs(d.car.u); guard car.x.isFinite, car.y.isFinite else { return }
        if parts.surf || parts.sound, let s = surface, !d.waiting { findShore(s, index: i) }
        let kNow = i / Alive.every
        if let h = shores[kNow], h.ok {
            let to = h.at - car; let away = simd_length(to); shoreDistance += (away - shoreDistance) * min(1, dt * 2); if away > 0.5 { seaDirection = to / away }
        }
        if parts.leaves, !d.waiting { moveLeaves(dt: dt, t: t, car: car, yaw: d.car.yaw, speed: speed, index: i) }
        guard let snd = sound else { return }
        let right = SIMD2<Float>(sin(d.car.yaw), -cos(d.car.yaw)); let seen: Float = SoundParts.old ? 0 : d.lookYaw          // (the ears turn with the camera)
        let hearRight = SIMD2<Float>(sin(d.car.yaw + seen), -cos(d.car.yaw + seen)); let pan = simd_dot(seaDirection, hearRight)
        // poles passed since the last frame
        if abs(i - lastIndex) < 30, i > lastIndex { for p in poles where p.at > lastIndex && p.at <= i { passed += 1; polePan = -p.side } }; lastIndex = i
        // how far the car stands from the two rails (5.5 m either side of the road's middle; the route is the right lane's middle, 1.8 m from it)
        let h = yaws[i]; let lat: Float = (car.x - points[i].x) * -sin(h) + (car.y - points[i].y) * cos(h); let leftGap: Float = max(0.4, 7.3 - lat), rightGap: Float = max(0.4, 3.7 + lat)
        let near = min(leftGap, rightGap); let rail: Float = 1 / (0.45 + near * 0.38)
        // the nearest of the other cars
        var gain: Float = 0, carPan: Float = 0, pitch: Float = 1
        for o in d.traffic.cars where o.on && o.pos.z != 0 {
            let to = SIMD2<Float>(o.pos.x, o.pos.y) - car; let away = max(1.5, simd_length(to)); if away > 160 { continue }
            let g: Float = 3.2 / (3.2 + away); if g <= gain { continue }
            let v = SIMD2<Float>(cos(o.yaw), sin(o.yaw)) * o.speed - SIMD2<Float>(cos(d.car.yaw), sin(d.car.yaw)) * speed
            gain = g; carPan = simd_dot(to / away, right); pitch = 340 / (340 + max(-90, min(90, simd_dot(v, to / away))))
        }
        let g = Alive.gust(car, t)
        snd.set([d.waiting ? 0 : speed, shoreDistance, pan, g, 0.8, min(1.3, rail), leftGap < rightGap ? -1 : 1, gain * 0.9, carPan, pitch, Float(passed), 1, d.onGravel > 0 ? 1 : 0, polePan])
    }

    // MARK: drawing

    struct U { var vp: simd_float4x4; var eye: SIMD4<Float>; var sun: SIMD4<Float>; var sky: SIMD4<Float>; var cloud: SIMD4<Float>; var more: SIMD4<Float> }
    struct LI { var pos: SIMD4<Float>; var look: SIMD4<Float> }
    struct SI { var a: SIMD4<Float>; var b: SIMD4<Float>; var c: SIMD4<Float> }          // shore x y, seaward x y; next shore x y, seaward x y; heights 4 and 8 m in, here and next
    static let columns = 44
    private let pipesLock = NSLock()
    /// Made while the game loads, off the drawing thread (Drive.swift, warm).
    func warm(_ format: MTLPixelFormat) { DispatchQueue.global(qos: .userInitiated).async { [weak self] in for j in [true, false] { for n in ["surf", "leaf"] { _ = self?.pipe(n, format, joined: j) } } } }
    private func pipe(_ name: String, _ format: MTLPixelFormat, joined: Bool? = nil) -> MTLRenderPipelineState? {
        let joining: Bool = joined ?? Playback.joining; let key = "\(name)-\(format.rawValue)" + (joining ? "-j" : ""); pipesLock.lock(); let have = pipes[key]; pipesLock.unlock(); if let p = have { return p }
        SLHitch.note("shader \(key)")
        guard let lib = library else { return nil }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: name + "_vert"); d.fragmentFunction = lib.makeFunction(name: name + "_frag")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float; d.rasterSampleCount = RenderSamples.count
        let a = d.colorAttachments[0]!; a.isBlendingEnabled = true; a.sourceRGBBlendFactor = .sourceAlpha; a.destinationRGBBlendFactor = .oneMinusSourceAlpha; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
        if joining { d.colorAttachments[1].pixelFormat = format; d.colorAttachments[1].writeMask = [] }
        do { let p = try device.makeRenderPipelineState(descriptor: d); pipesLock.lock(); pipes[key] = p; pipesLock.unlock(); return p } catch { NSLog("CELLS ALIVE pipeline %@ %@", name, "\(error)"); library = nil; return nil }
    }
    /// Over the level, before the car: the surf (not over the cloud's stored views: theirs is in the picture), then leaves and sand.
    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, index: Int, sunTravels: SIMD3<Float>, sunIrradiance: SIMD3<Float>, sky: SIMD3<Float>, exposure: Float, stored: Bool, format: MTLPixelFormat, part: Int = 0) {      // part: 0 all; 1 what lies beyond `near`, in the pictures' own depth (Life.swift, Playback.amid); 2 the rest
        guard day, library != nil, let dt = depthTest else { return }
        var u = U(vp: vp, eye: SIMD4<Float>(eye, Alive.clock), sun: SIMD4<Float>(sunIrradiance * max(0.1, -sunTravels.z), exposure), sky: SIMD4<Float>(sky, 1), cloud: stored ? SIMD4<Float>(0, 0, 0, 0) : uniform, more: SIMD4<Float>(Alive.windTo.x, Alive.windTo.y, part == 1 ? 1 : 0, atan2(sunTravels.y, sunTravels.x)))
        if parts.surf, !stored {
            var list: [SI] = []; list.reserveCapacity(90); var k = max(0, (index - 40) / Alive.every); let last = min(points.count - 2, index + 380) / Alive.every
            while k < last, list.count < 84 {                              // (48 bytes each: 4 kB is the most setVertexBytes takes)
                if let a = shores[k], let b = shores[k + 1], a.ok, b.ok, simd_length(a.at - b.at) < 14 {
                    list.append(SI(a: SIMD4<Float>(a.at.x, a.at.y, a.out.x, a.out.y), b: SIMD4<Float>(b.at.x, b.at.y, b.out.x, b.out.y), c: SIMD4<Float>(a.up.x, a.up.y, b.up.x, b.up.y)))
                }
                k += 1
            }
            if !list.isEmpty, let p = pipe("surf", format) {
                enc.setRenderPipelineState(p); enc.setDepthStencilState(dt); enc.setCullMode(.none)
                enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setVertexBytes(&list, length: MemoryLayout<SI>.stride * list.count, index: 2)
                enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: Alive.columns * 6, instanceCount: list.count)
            }
        }
        if parts.leaves, let p = pipe("leaf", format) {
            var list: [LI] = []; list.reserveCapacity(leaves.count)
            let cut: Float = 11.5 * inchesPerMetre             // (as far from the camera as the car's nose)
            for l in leaves where l.on && (part == 0 || (simd_length(l.p * inchesPerMetre - eye) > cut) == (part == 1)) { list.append(LI(pos: SIMD4<Float>(l.p * inchesPerMetre, l.size * inchesPerMetre), look: SIMD4<Float>(l.turn, l.tilt, l.kind, 0))) }
            if !list.isEmpty {
                enc.setRenderPipelineState(p); enc.setDepthStencilState(dt); enc.setCullMode(.none)
                enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setVertexBytes(&list, length: MemoryLayout<LI>.stride * list.count, index: 2)
                enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: list.count)
            }
        }
    }

    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct AU { float4x4 vp; float4 eye; float4 sun; float4 sky; float4 cloud; float4 more; };      // eye.w: seconds; sun.w: exposure; cloud: as Alive.uniform; more.xy: where the wind blows
    struct LI { float4 pos; float4 look; };
    struct SI { float4 a; float4 b; float4 c; };
    static float3 al_tone(float3 x) { x = clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0); return select(1.055 * pow(max(x, 0.0031308), 1.0 / 2.4) - 0.055, 12.92 * x, x <= 0.0031308); }
    static float al_hash(float2 p) { float3 q = fract(float3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
    static float al_noise(float2 p) { float2 i = floor(p), f = fract(p), w = f * f * (3.0 - 2.0 * f);
        return mix(mix(al_hash(i), al_hash(i + float2(1, 0)), w.x), mix(al_hash(i + float2(0, 1)), al_hash(i + float2(1, 1)), w.x), w.y); }
    static float al_sun(float2 p, float4 cloud) { if (cloud.y <= 0.0) return 1.0; float2 c = p - cloud.zw;
        float v = sin(c.x * 0.0131 + 1.3 * sin(c.y * 0.0093)) + sin(c.y * 0.0117 + 1.1 * sin(c.x * 0.0071 + 2.0)); return 1.0 - cloud.y * smoothstep(0.6, 1.3, v); }

    // The surf: a strip from 8 m up the sand to 40 m out, bent along the shore. Swells come in 13 m apart at 2 m/s, steepen, topple
    // where the water is shallow, run in as white water and slide up the sand as a thin sheet with a lace edge.
    struct SV { float4 position [[position]]; float out; float2 world; float wave; float height; float sunny; float front; };
    static float al_phase(float x, float2 w, float t) { return x / 13.0 + t / 6.5 + 0.55 * al_noise(w * 0.021) + 0.18 * al_noise(w * 0.09 + 7.0); }
    static float al_height(float x, float f) {      // f: 0 at a trough, the crest at 0.72, a steep face toward the land
        float up = f < 0.4 ? 1.0 - smoothstep(0.72, 1.25, f + 1.0) : (f < 0.72 ? smoothstep(0.54, 0.72, f) : 1.0 - smoothstep(0.72, 1.25, f));
        float shoal = smoothstep(40.0, 14.0, x) * smoothstep(-0.5, 9.0, x); return 0.55 * up * up * shoal; }
    vertex SV surf_vert(uint vid [[vertex_id]], uint iid [[instance_id]], constant AU &u [[buffer(1)]], constant SI *s [[buffer(2)]]) {
        const float2 Q[6] = { float2(0, 0), float2(1, 0), float2(1, 1), float2(0, 0), float2(1, 1), float2(0, 1) };
        SI q = s[iid]; float2 c = Q[vid % 6]; float col = float(vid / 6) + c.x;
        float x = col < 4.0 ? -8.0 + col * 2.0 : (col - 4.0) * 0.975;
        float4 e = mix(q.a, q.b, c.y); float2 h = mix(q.c.xy, q.c.zw, c.y); float2 w = e.xy + e.zw * x;
        float t = u.eye.w, ph = al_phase(x, w, t), f = fract(ph);
        SV o; o.out = x; o.world = w; o.wave = ph; o.height = al_height(x, f); o.front = al_height(x + 0.6, fract(ph + 0.6 / 13.0)) - o.height;
        float away = distance(float3(w, 0.0), u.eye.xyz / 39.37);
        float ground = x >= 0.0 ? 0.0 : (x > -4.0 ? h.x * -x / 4.0 : mix(h.x, h.y, (-x - 4.0) / 4.0));
        o.position = u.vp * float4(float3(w, ground + o.height + 0.03 + away * 0.0014) * 39.37, 1.0); o.sunny = al_sun(w, u.cloud); return o;
    }
    fragment half4 surf_frag(SV in [[stage_in]], constant AU &u [[buffer(1)]]) {
        float x = in.out, t = u.eye.w, k = floor(in.wave + 0.45), f = fract(in.wave);
        float2 lp = in.world; float n = al_noise(lp * 1.7 + float2(t * 0.25, -t * 0.18)) * 0.62 + al_noise(lp * 5.3 - float2(t * 0.4, 0.0)) * 0.38;
        n = mix(n, 0.5, saturate((fwidth(lp.x) + fwidth(lp.y)) * 0.5 - 0.25));      // far off a pixel covers more than the lace: its mean, no sparkle
        float brk = al_noise(lp * 0.055 + k * 7.31);                      // each wave breaks along some lengths before others
        float broke = smoothstep(mix(9.0, 20.0, brk), mix(6.0, 14.0, brk), x);
        // white at the crest and down its face where it has broken; behind it the foam tears into lace and thins
        float age = f > 0.72 ? f - 0.72 : (f < 0.5 ? f + 0.28 : 0.0);      // 0 on the crest, growing seaward behind it
        float face = smoothstep(0.55, 0.62, f) * smoothstep(0.8, 0.72, f);
        float foam = max(face * smoothstep(0.12, 0.42, n + 0.25), smoothstep(0.3 + age * 1.05, 0.52 + age * 1.05, n)) * broke;
        // the last of it: a sheet that slides up the sand and drains back
        float a = 0.0; float3 alb = float3(0.86, 0.88, 0.87);
        if (x < 1.0) {
            float s = fract(al_phase(0.0, lp, t) + 0.28), reach = 0.6 + (3.2 + 2.6 * brk) * sin(3.14159 * pow(s, 0.62)) + 0.5 * (n - 0.5);
            float in_ = -x, edge = reach - in_; if (edge < 0.0) discard_fragment();
            float lace = smoothstep(0.42, 0.62, n) * exp(-edge * 0.7) + smoothstep(0.28, 0.06, edge) * smoothstep(0.2, 0.45, n + 0.12);
            a = saturate(lace) * 0.85; float film = 0.32 * smoothstep(0.0, 0.3, edge);          // wet sand under it, darker
            alb = mix(float3(0.07, 0.075, 0.07), alb, a / max(a + film * (1.0 - a), 0.001)); a = a + film * (1.0 - a);
        } else {
            float body = saturate(in.front * 7.0) * 0.5 + in.height * 0.55;                  // the green light through a rising face
            a = saturate(foam) * 0.92; float shallow = 0.6 * (1.0 - smoothstep(2.0, 37.0, x));      // sand under shallow water: turquoise, deepening outward
            float g = max(saturate(body), shallow) * (1.0 - a); alb = mix(mix(float3(0.075, 0.33, 0.33), float3(0.03, 0.2, 0.19), saturate(body)), alb, a / max(a + g, 0.001)); a = a + g;
            a *= smoothstep(39.0, 30.0, x);
        }
        if (a < 0.01) discard_fragment();
        float3 c = alb * (u.sky.rgb + u.sun.rgb * 0.31831 * in.sunny * (0.8 + 0.2 * saturate(1.0 - in.front * 3.0)));
        return half4(half3(al_tone(c * u.sun.w)), half(a));
    }

    // Leaves (a pointed oval with a fold along its rib) and the thin sheets of sand a gust drags over the asphalt.
    struct LV { float4 position [[position]]; float2 uv; float kind; float lit; float hue; float gust; float2 cast; };
    vertex LV leaf_vert(uint vid [[vertex_id]], uint iid [[instance_id]], constant AU &u [[buffer(1)]], constant LI *b [[buffer(2)]]) {
        const float2 Q[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        LI l = b[iid]; float2 q = Q[vid]; bool sand = l.look.z > 1.5; float ct = cos(l.look.x), st = sin(l.look.x), cp = sand ? 1.0 : cos(l.look.y), sp = sand ? 0.0 : sin(l.look.y);
        float3 X = float3(ct, st, 0.0), Y = float3(-st * cp, ct * cp, sp), N = cross(X, Y); float2 sz = sand ? float2(1.0, 0.22) : float2(1.0, 0.5);
        if (!sand) q *= 1.45;                      // room round the leaf for the shadow it casts on the road
        float3 w = l.pos.xyz + X * (q.x * sz.x * l.pos.w) + Y * (q.y * sz.y * l.pos.w); LV o; o.uv = q; o.kind = l.look.z; o.lit = (0.35 + 0.65 * abs(N.z)) * al_sun(w.xy / 39.37, u.cloud); o.hue = fract(float(iid) * 0.618); o.gust = l.look.y;
        float sh = u.more.w - l.look.x; o.cast = float2(cos(sh), 2.0 * sin(sh)) * 0.2 * step(abs(l.look.y), 0.02);
        o.position = u.vp * float4(w, 1.0); if (u.more.z > 0.5) o.position.z = o.position.w - 9.6; return o;
    }
    static float leaf_edge(float2 q) { return 0.92 * (1.0 - q.x * q.x) * (1.0 - 0.25 * q.x) - abs(q.y); }
    fragment half4 leaf_frag(LV in [[stage_in]], constant AU &u [[buffer(1)]]) {
        float3 alb; float a;
        if (in.kind > 1.5) {
            float2 p = in.uv; a = (1.0 - p.x * p.x) * (1.0 - p.y * p.y); a *= a * smoothstep(0.45, 0.8, in.gust) * 0.3 * al_noise(p * float2(3.0, 5.0) + in.hue * 40.0 - float2(u.eye.w * 2.0, 0.0)); alb = float3(0.5, 0.43, 0.32);
        } else {
            float e = leaf_edge(in.uv), soft = max(fwidth(in.uv.x), fwidth(in.uv.y)) + 0.02; a = saturate(e / soft + 0.5);
            float dark = length(in.cast) > 0.001 ? 0.42 * smoothstep(-0.12, 0.3, leaf_edge(in.uv - in.cast)) : 0.0;
            alb = in.kind > 0.5 ? mix(float3(0.075, 0.105, 0.025), float3(0.15, 0.165, 0.045), in.hue) : mix(float3(0.10, 0.062, 0.03), float3(0.235, 0.165, 0.08), in.hue); alb *= 0.72 + 0.28 * smoothstep(0.0, 0.1, abs(in.uv.y));
            float both = a + dark * (1.0 - a); if (both < 0.02) discard_fragment(); alb *= a / both; a = both;
        }
        if (a < 0.02) discard_fragment();
        return half4(half3(al_tone(alb * (u.sky.rgb + u.sun.rgb * 0.31831 * in.lit) * u.sun.w)), half(a));
    }
    """
}

// MARK: - The sound of the place

/// The surf, the wind in the palms, birds and insects, the rail and the poles going by, other cars, stones under the tyres: beside
/// the car's own sound (DriveSound), on its own small engine. The same steps, line for line, are in
/// Experiments/SaltlineBake/alive/alive_sound.c, where the mix was measured (as it was until 25 December: -old-noise). tools/drive_noise.py runs the lines below themselves.
final class AliveSound {
    private let engine = AVAudioEngine(); private let want = UnsafeMutablePointer<Float>.allocate(capacity: 16), st = UnsafeMutablePointer<Float>.allocate(capacity: 128), seed = UnsafeMutablePointer<UInt32>.allocate(capacity: 1)
    private var watchers: [NSObjectProtocol] = []
    init?() {
        want.initialize(repeating: 0, count: 16); st.initialize(repeating: 0, count: 128); seed.initialize(to: 0x1F3D_5B79)
        want[14] = SoundParts.old ? 0 : (SoundParts.oldHum ? 1 : 2); want[15] = SoundParts.mask; want[1] = 60; st[1] = 60; want[2] = -1; st[2] = -1; want[9] = 1; st[9] = 1; want[13] = -1; st[60] = 1; st[72] = 3; st[84] = 4; st[20] = 0.3; st[21] = 0.75; st[22] = 0.6; st[23] = 0.6
        try? AVAudioSession.sharedInstance().setCategory(.ambient); try? AVAudioSession.sharedInstance().setActive(true)
        let rate: Double = 24000                          // half the usual rate, half the work: nothing here lives above 12 kHz (the mixer brings it to the phone's own rate)
        guard let format = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: rate, channels: 2, interleaved: false) else { return nil }
        let want = self.want, st = self.st, seed = self.seed, sr = Float(rate)
        let node = AVAudioSourceNode(format: format) { _, _, frames, list in
            let b = UnsafeMutableAudioBufferListPointer(list)
            guard b.count >= 2, let l = b[0].mData?.assumingMemoryBound(to: Float.self), let r = b[1].mData?.assumingMemoryBound(to: Float.self) else { return noErr }
            AliveVoice.block(want, st, seed, sr, l, r, Int(frames)); return noErr
        }
        engine.attach(node); engine.connect(node, to: engine.mainMixerNode, format: format)
        if SL.menu, !SoundParts.old { engine.mainMixerNode.outputVolume = 0 }          // (the start screen brings it up)
        do { try engine.start() } catch { return nil }
        let c = NotificationCenter.default
        watchers.append(c.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main) { [weak self] _ in self?.st[11] = 0; try? self?.engine.start() })
        watchers.append(c.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) { [weak self] _ in
            guard let self = self, !self.engine.isRunning else { return }; try? AVAudioSession.sharedInstance().setActive(true); self.st[11] = 0; try? self.engine.start() })
    }
    deinit { for w in watchers { NotificationCenter.default.removeObserver(w) }; engine.stop(); want.deallocate(); st.deallocate(); seed.deallocate() }
    /// A menu is open or the car was put away: what comes from driving past things stops (until 25 December the rail's rush of the last speed went on behind the start screen).
    func still() { want[0] = 0; want[5] = 0; want[7] = 0; want[12] = 0 }
    func set(_ v: [Float]) { for k in 0..<min(16, v.count) where v[k].isFinite { want[k] = v[k] } }

}

/// What AliveSound plays, a block at a time: numbers in, samples out (tools/drive_noise.py runs these very lines on a computer).
/// want[15]: 0 everything, else the parts to be heard, one bit each (SoundParts).
/// want[14]: 2 since the afternoon of 25 December: no rush off the rail either (1: -old-hum); 1 since noon (0: -old-noise). Standing, the place was 13 to 16 dB louder than the idling engine: waves that broke at a stroke, palms rustling in gusts though
/// nothing moves in them any more, birds and insects of pure tones that nobody sees; and at speed the rail's rush chopped by its posts and a thump at every pole. Now: a soft sea that
/// swells and ebbs, a very soft steady air, the rail's rush without the chopping, stones under a wheel on the shoulder. Nothing else begins by itself.
final class AliveVoice {
    static func bits(_ x: inout UInt32) -> UInt32 { x ^= x << 13; x ^= x >> 17; x ^= x << 5; return x }
    static func nz(_ x: inout UInt32) -> Float { return Float(Int32(bitPattern: bits(&x))) * (1.0 / 2_147_483_648.0) }
    static func uni(_ x: inout UInt32) -> Float { return Float(bits(&x) >> 8) * (1.0 / 16_777_216.0) }

    /// want: 0 speed m/s, 1 metres to the shore, 2 sea pan (-1 left), 3 gust 0-1, 4 forest nearness 0-1, 5 rail gain, 6 rail pan,
    /// 7 other car gain, 8 its pan, 9 its pitch, 10 poles passed (a count), 11 volume, 12 gravel 0-1, 13 pole pan
    static func block(_ want: UnsafeMutablePointer<Float>, _ st: UnsafeMutablePointer<Float>, _ seed: UnsafeMutablePointer<UInt32>, _ sr: Float, _ l: UnsafeMutablePointer<Float>, _ r: UnsafeMutablePointer<Float>, _ n: Int) {
        let tau: Float = 6.2831853; var x: UInt32 = seed.pointee; let one: Float = 1 / sr
        let o: Float = want[15]; let pShore: Float = DriveVoice.part(o, 12), pLeaves: Float = DriveVoice.part(o, 13), pInsects: Float = DriveVoice.part(o, 14), pBirds: Float = DriveVoice.part(o, 15), pGulls: Float = DriveVoice.part(o, 16)
        let pRush: Float = DriveVoice.part(o, 17), pPole: Float = DriveVoice.part(o, 18), pStones: Float = DriveVoice.part(o, 19), pCars: Float = DriveVoice.part(o, 20)
        let ease: Float = 1 - exp(-1 / (0.03 * sr)), easeFar: Float = 1 - exp(-1 / (0.5 * sr)); let speed0: Float = st[0], dist: Float = st[1], dt: Float = Float(n) / sr
        // two trains of breakers: each swells, topples, and runs out hissing
        var roar: Float = 0, crash: Float = 0, hiss: Float = 0
        for j in 0..<2 {
            let period: Float = j == 0 ? 8.3 : 11.9
            var p: Float = st[20 + j] + dt / period * (0.85 + 0.3 * st[22 + j]); if p >= 1 { p -= 1; st[22 + j] = uni(&x) }; st[20 + j] = p
            let big: Float = 0.55 + 0.45 * st[22 + j]; let b: Float = min(1, p / 0.46)
            roar += big * (p < 0.5 ? b * b * b : exp(-(p - 0.5) * 7))
            if p > 0.44 { let c: Float = p - 0.44; let on: Float = 1 - exp(-c * 60); crash += big * on * exp(-c * 9) }
            if p > 0.5 { let c: Float = p - 0.5; let on: Float = 1 - exp(-c * 18); hiss += big * on * exp(-c * 5) }
        }
        let calm: Bool = want[14] > 0.5
        if calm {                                                                            // (the same two trains, each wave coming and going in seconds)
            roar = 0; crash = 0; hiss = 0
            for j in 0..<2 {
                let big: Float = 0.55 + 0.45 * st[22 + j], at: Float = tau * st[20 + j]; let turn: Float = 0.5 - 0.5 * cos(at), later: Float = 0.5 - 0.5 * cos(at - 1.0)
                let up: Float = big * turn * turn, down: Float = big * later * later
                roar += 0.07 + 0.13 * up; crash += 0.026 * down; hiss += 0.052 * down * later
            }
        }
        let near: Float = 1 / (1 + dist / 16), q: Float = 1 - 0.72 * min(1, speed0 / 38)
        let gRoar: Float = 0.9 * roar * near * pShore, gCrash: Float = 0.5 * crash * near * pShore, gHiss: Float = 0.17 * hiss * near / (1 + dist / 30) * pShore
        let kAir: Float = DriveVoice.pole(min(sr * 0.4, 14000 / (1 + dist / 25)), sr), kLow: Float = DriveVoice.pole(300, sr), kMid: Float = DriveVoice.pole(1500, sr), kHi: Float = DriveVoice.pole(3600, sr)
        let kRl: Float = DriveVoice.pole(6500, sr), kRh: Float = DriveVoice.pole(2300, sr), kG: Float = DriveVoice.pole(260 + 260 * st[3], sr)
        let kRail: Float = DriveVoice.pole(2600, sr), kRailL: Float = DriveVoice.pole(420, sr), kPole: Float = DriveVoice.pole(900, sr), kStone: Float = DriveVoice.pole(1900, sr), kSlow: Float = DriveVoice.pole(9, sr)
        // the cicadas swell and die away over a quarter of a minute
        st[24] += dt / 17; if st[24] >= 1 { st[24] -= 1 }; let sw: Float = 0.5 - 0.5 * cos(tau * st[24]); let cic: Float = calm ? 0 : sw * sw * 0.02 * st[4] * q * pInsects
        if want[10] != st[25] { st[25] = want[10]; st[26] = 0.0001 }                        // a pole goes by
        let polePan: Float = want[13]; let chopped: Float = calm ? 0 : 0.45, rushLoud: Float = want[14] > 1.5 ? 0 : (calm ? 0.16 : 0.42), kAirG: Float = DriveVoice.pole(330, sr); if calm { st[26] = 0 }
        for i in 0..<n {
            for k in 0..<10 { let e: Float = calm && k < 7 ? easeFar : ease; st[k] += (want[k] - st[k]) * e }          // (what is far off never jumps)
            st[11] += (want[11] - st[11]) * ease * 0.3; st[12] += (want[12] - st[12]) * ease
            st[30] += (gRoar - st[30]) * ease * 0.3; st[31] += (gCrash - st[31]) * ease; st[32] += (gHiss - st[32]) * ease * 0.5
            let speed: Float = st[0], g: Float = st[3]; let n1: Float = nz(&x); let n2: Float = nz(&x)
            let sL: Float = 0.62 - 0.38 * st[2], sR: Float = 0.62 + 0.38 * st[2]              // the sea's side; the forest is the other
            // the surf
            st[40] += (n1 - st[40]) * kLow; st[41] += (n2 - st[41]) * kLow; st[42] += (n1 - st[42]) * kMid; st[43] += (n2 - st[43]) * kMid
            st[44] += (n1 - st[44]) * kHi; st[45] += (n2 - st[45]) * kHi
            var a: Float = st[40] * 2.2 * st[30]; a += st[42] * st[31]; a += (n1 - st[44]) * st[32]
            var b: Float = st[41] * 2.2 * st[30]; b += st[43] * st[31]; b += (n2 - st[45]) * st[32]
            st[46] += (a - st[46]) * kAir; st[47] += (b - st[47]) * kAir
            var outL: Float = st[46] * sL * q, outR: Float = st[47] * sR * q
            // the wind in the palms: a breath underneath, the leaflets' dry patter over it, both with the gust
            let kBreath: Float = calm ? kAirG : kG; st[48] += (n2 - st[48]) * kBreath; st[49] += (n1 - st[49]) * kBreath
            st[50] += (n1 - st[50]) * kRl; st[51] += (st[50] - st[51]) * kRh; st[52] += (n2 - st[52]) * kRl; st[53] += (st[52] - st[53]) * kRh
            st[54] += (n1 - st[54]) * kSlow; st[55] += (n2 - st[55]) * kSlow
            let gg: Float = g * g, pat: Float = min(1.6, abs(st[54]) * 26), pat2: Float = min(1.6, abs(st[55]) * 26), leafy: Float = calm ? 0 : 0.012 + 0.085 * gg
            let breath: Float = calm ? 0.010 : 0.5 * gg; let breathL: Float = st[48] * breath, breathR: Float = st[49] * breath
            let rustL: Float = (st[50] - st[51]) * leafy * (0.4 + pat), rustR: Float = (st[52] - st[53]) * leafy * (0.4 + pat2)
            outL += (breathL + rustL) * q * pLeaves; outR += (breathR + rustR) * q * pLeaves
            // the forest's insects, on its own side
            if cic > 0.0002 {
                st[27] += 4680 * one; if st[27] >= 1 { st[27] -= 1 }; st[28] += 5230 * one; if st[28] >= 1 { st[28] -= 1 }; st[29] += 87 * one; if st[29] >= 1 { st[29] -= 1 }
                let pu: Float = 0.5 + 0.5 * sin(tau * st[29]); let two: Float = sin(tau * st[27]) + 0.7 * sin(tau * st[28]); let c: Float = two * pu * pu * cic; outL += c * sR; outR += c * sL
            }
            // birds: three voices, each a phrase of notes, then a rest. Voices 0 and 1 sing in the forest, 2 is a gull over the water
            for v in 0..<3 {
                if calm { break }
                let s = st + (60 + v * 12)       // 0 rest left (s), 1 notes left, 2 time in note, 3 note's length, 4 from Hz, 5 to Hz, 6 phase, 7 loudness, 8 pan, 9 gap, 10 kind
                if s[0] > 0 {
                    s[0] -= one
                    if s[0] <= 0 {
                        s[10] = (uni(&x) * 3).rounded(.down); s[7] = 0.25 + 0.75 * uni(&x); s[8] = v == 2 ? 0 : uni(&x) * 0.5; s[2] = 0
                        if v == 2 { s[1] = 3 + (uni(&x) * 5).rounded(.down); s[3] = 0.34; s[4] = 1650 + 250 * uni(&x); s[5] = s[4] * 0.62; s[9] = 0.14 }
                        else if s[10] < 1 { s[1] = 6 + (uni(&x) * 9).rounded(.down); s[3] = 0.055; s[4] = 3900 + 900 * uni(&x); s[5] = s[4] * 0.78; s[9] = 0.035 }      // a trill
                        else if s[10] < 2 { s[1] = 2 + (uni(&x) * 2).rounded(.down); s[3] = 0.26; s[4] = 2300 + 500 * uni(&x); s[5] = s[4] * 1.22; s[9] = 0.09 }        // a whistle that rises
                        else { s[1] = 4 + (uni(&x) * 4).rounded(.down); s[3] = 0.11; s[4] = 2900 + 1200 * uni(&x); s[5] = s[4] * (0.7 + 0.6 * uni(&x)); s[9] = 0.06 }    // a warble
                    }
                    continue
                }
                if s[1] <= 0 { s[0] = (v == 2 ? 6 : 2.5) + uni(&x) * (v == 2 ? 14 : 7); continue }
                s[2] += one
                if s[2] > s[3] + s[9] { s[2] = 0; s[1] -= 1; if s[10] >= 2 && v < 2 { let w: Float = s[4]; s[4] = s[5]; s[5] = w * (0.9 + 0.2 * uni(&x)) }; continue }
                if s[2] < s[3] {
                    let u: Float = s[2] / s[3], hz: Float = s[4] + (s[5] - s[4]) * u; s[6] += hz * one; if s[6] >= 1 { s[6] -= 1 }
                    var e: Float = sin(3.14159265 * u); e *= e; let p: Float = tau * s[6]; var c: Float = sin(p)
                    if v == 2 { c = 0.6 * c; c += 0.5 * sin(2 * p); c += 0.35 * sin(3 * p); c *= 0.75 + 0.25 * sin(tau * 38 * s[2]) }
                    let loud: Float = v == 2 ? 0.05 * (0.35 + near) * pGulls : 0.055 * st[4] * pBirds; let o: Float = c * e * s[7] * q * loud
                    if v == 2 { outL += o * sL; outR += o * sR } else { outL += o * (sR - s[8] * 0.4); outR += o * (sL + s[8] * 0.4) }
                }
            }
            // the rail beside the car: the car's own rush thrown back, chopped by the posts (one every 4 m)
            st[14] += speed / 4 * one; if st[14] >= 1 { st[14] -= 1 }
            let rush: Float = min(1, speed / 45); st[56] += (n2 - st[56]) * kRail; st[57] += (st[56] - st[57]) * kRailL; let band: Float = st[56] - st[57]
            let chop: Float = 0.55 + chopped * cos(tau * st[14]); let rl: Float = band * rush * rush * rushLoud * st[5] * chop * pRush
            outL += rl * (0.6 - 0.4 * st[6]); outR += rl * (0.6 + 0.4 * st[6])
            // a power pole goes by: one soft thump of air
            if st[26] > 0 {
                st[26] += one; let t: Float = st[26]; let e: Float = (1 - exp(-t * 60)) * exp(-t * 16); st[58] += (n1 - st[58]) * kPole
                let o: Float = st[58] * e * rush * 1.1 * pPole; outL += o * (0.6 - 0.4 * polePan); outR += o * (0.6 + 0.4 * polePan); if t > 0.5 { st[26] = 0 }
            }
            // another car: its engine and tyres, higher as it comes and lower as it goes
            if st[7] > 0.0005 {
                st[15] += 92 * st[9] * one; if st[15] >= 1 { st[15] -= 1 }; let ph: Float = tau * st[15]
                var e: Float = 0.5 * sin(ph); e += 0.4 * sin(2 * ph + 0.5); e += 0.3 * sin(3 * ph + 1.1); e += 0.15 * sin(6 * ph)
                let o: Float = (e * 0.35 + band * 1.3) * st[7] * pCars; outL += o * (0.6 - 0.4 * st[8]); outR += o * (0.6 + 0.4 * st[8])
            }
            // stones under the tyres: hits, thick with speed, each ringing for a moment in the wheel arch
            if st[12] > 0.01 {
                let ch: Float = min(0.06, (60 + 38 * speed) * one); if abs(n2) > 1 - ch { st[59] = n1 > 0 ? 1 : -1 }; st[59] *= 0.93; st[16] += (st[59] - st[16]) * kStone
                let lv: Float = st[12] * min(1, speed / 14) * pStones; var o: Float = st[16] * 0.2 * lv; o += st[41] * 0.75 * lv * min(1, speed / 25); outL += o; outR += o
            }
            let vol: Float = st[11]; l[i] = tanh(outL) * vol; r[i] = tanh(outR) * vol
        }
        seed.pointee = x
    }
}
