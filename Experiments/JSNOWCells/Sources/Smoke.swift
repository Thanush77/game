// SALTLINE: what a sliding tyre leaves (25 December 2026): thin white smoke and dark marks on the road. The start with full gas, a wheel that locks, a car that slides; never dust,
// never dirt. How much: by how fast each tyre rubs over the road (DriveCar.rub), nothing below a metre a second.
//   TyreSmoke   the puffs themselves, worked out here and not in a shader: each is let go where the tyre rubs, keeps its place in the world, is carried by the game's own wind, rises,
//               spreads, thins and is gone in a second or two. (Drive.swift's older ones hung on the car and came out of nowhere.) Plain numbers only: tools/drive_smoke.py runs it as C++.
//   TyreTraces  draws them, in the pictures' own pass (Playback.drawOnce): the marks on the road before the car's shadow and the car; the puffs behind the car before it, those between
//               the car and the camera after it (a puff that passes from one side to the other goes over bit by bit); where a puff meets the road it thins out, and never a hard edge.
//               The light: the sun as it falls at that place (the road's own map of palms' shadows, the clouds) from its true side, shining through when it stands behind.
// What it costs while there is any: at most 48 squares with one look into a small picture each; nothing at all when there is none.
//   -no-smoke   neither smoke nor marks     -old-smoke   the ones before 25 December (dust from the shoulder too, marks drawn over the car)     -launch   (with -autodrive) see DriveMode
import Foundation
import Metal
import QuartzCore
import simd

final class TyreSmoke {
    static let most: Int = 48, wide: Int = 14
    /// Each puff: 0-2 its middle (m), 3 half its width (m), 4-6 how it moves (m/s), 7 age, 8 life (s), 9 how thick, 10 its own number (0 to 1), 11 the sun on it (0 to 1), 12 the road's height under it, 13 how fast it was rubbed off (m/s).
    private(set) var puff = [Float](repeating: 0, count: 48 * 14)
    private(set) var count: Int = 0
    private var due = [Float](repeating: 0, count: 4), was = [Float](repeating: 0, count: 12), seed: UInt32 = 4711, had = false
    private func dice() -> Float { seed = seed &* 1_664_525 &+ 1_013_904_223; return Float(seed >> 8) / Float(16_777_216) }
    static func soft(_ x: Float, _ a: Float, _ b: Float) -> Float { let q: Float = max(0, min(1, (x - a) / (b - a))); return q * q * (3 - 2 * q) }
    func clear() { count = 0; had = false; for i in 0..<4 { due[i] = 0 } }
    /// The car was carried from the road's end to its beginning: what hangs in the air goes with it. from, to: the car's place before and after; turn (rad).
    func carry(_ fx: Float, _ fy: Float, _ fz: Float, _ tx: Float, _ ty: Float, _ tz: Float, _ turn: Float) {
        let c: Float = cos(turn), s: Float = sin(turn); had = false
        for i in 0..<count {
            let k: Int = i * 14; let x: Float = puff[k] - fx, y: Float = puff[k + 1] - fy, vx: Float = puff[k + 4], vy: Float = puff[k + 5]
            puff[k] = tx + x * c - y * s; puff[k + 1] = ty + x * s + y * c; puff[k + 2] += tz - fz; puff[k + 12] += tz - fz; puff[k + 4] = vx * c - vy * s; puff[k + 5] = vx * s + vy * c
        }
    }
    /// One frame. contact: where each tyre meets the road (x, y, z; front left, front right, rear left, rear right); rub: how fast it rubs (m/s); yaw and speed of the car (m/s, along and across);
    /// spinning: the rear wheels run ahead of the road (they throw their smoke back); wind (m/s).
    func step(_ dt: Float, _ contact: [Float], _ rub: [Float], _ yaw: Float, _ u: Float, _ v: Float, _ spinning: Bool, _ windX: Float, _ windY: Float) {
        let c: Float = cos(yaw), s: Float = sin(yaw); let vx: Float = c * u - s * v, vy: Float = s * u + c * v
        for w in 0..<4 {
            let much: Float = TyreSmoke.soft(rub[w], 0.3, 4.6); if much <= 0.01 { due[w] = 0.6; continue }
            due[w] += dt * (13 + 11 * much); let rear: Bool = w >= 2, out: Float = w % 2 == 0 ? 1 : -1; let back: Float = rear && spinning ? min(2.6, 0.55 * rub[w]) : 0
            while due[w] >= 1 {
                due[w] -= 1; if count >= 48 { continue }          // (none is taken away before its time)
                let k: Int = count * 14; count += 1; let late: Float = had ? dice() : 0, own: Float = dice(), side: Float = dice() - 0.5
                // (at speed they come in a row along the way the tyre went in this frame, not in heaps)
                let px: Float = contact[w * 3] + (was[w * 3] - contact[w * 3]) * late, py: Float = contact[w * 3 + 1] + (was[w * 3 + 1] - contact[w * 3 + 1]) * late, pz: Float = contact[w * 3 + 2]
                let behind: Float = rear ? 0.30 : 0.22, aside: Float = 0.10 * out + 0.24 * side
                puff[k] = px - c * behind - s * aside; puff[k + 1] = py - s * behind + c * aside; puff[k + 2] = pz + 0.10; puff[k + 3] = 0.15 + 0.06 * own
                let push: Float = 1.15 * out + 1.0 * side; puff[k + 4] = vx * 0.72 - c * back - s * push; puff[k + 5] = vy * 0.72 - s * back + c * push; puff[k + 6] = 0.75 + 0.9 * dice()          // (the air behind and beside a car goes with it for a while)
                puff[k + 7] = 0; puff[k + 8] = 1.15 + 0.75 * own; puff[k + 9] = 0.24 + 0.46 * much; puff[k + 10] = own; puff[k + 11] = -1; puff[k + 12] = pz; puff[k + 13] = rub[w]
            }
        }
        for i in 0..<12 { was[i] = contact[i] }
        had = true
        // what hangs in the air: slowed to the wind's pace (less wind close to the road), rising, spreading fast at first
        let slow: Float = 1 - exp(-dt * 1.5); var i: Int = 0
        while i < count {
            let k: Int = i * 14; puff[k + 7] += dt
            if puff[k + 7] >= puff[k + 8] {          // (gone: by then nothing of it is left to be seen)
                count -= 1; if i < count { for q in 0..<14 { puff[k + q] = puff[count * 14 + q] } }
                continue
            }
            let high: Float = 0.45 + 0.55 * TyreSmoke.soft(puff[k + 2] - puff[k + 12], 0.1, 1.2)
            puff[k + 4] += (windX * high - puff[k + 4]) * slow; puff[k + 5] += (windY * high - puff[k + 5]) * slow; puff[k + 6] += (0.40 - puff[k + 6]) * slow
            puff[k] += puff[k + 4] * dt; puff[k + 1] += puff[k + 5] * dt; puff[k + 2] += puff[k + 6] * dt; puff[k + 3] += dt * 1.35 * exp(-puff[k + 7] * 1.5)
            i += 1
        }
    }
    /// How thick puff i is now (0 to 1): there at once but not suddenly, thinner as it spreads, nothing at its end.
    func thick(_ i: Int) -> Float {
        let k: Int = i * 14; let t: Float = puff[k + 7], left: Float = 1 - t / puff[k + 8]; let r: Float = 0.2 / max(0.2, puff[k + 3])
        let comes: Float = TyreSmoke.soft(t, -0.02, 0.17), goes: Float = TyreSmoke.soft(left, 0, 0.75), spread: Float = 0.42 + 0.58 * r; return puff[k + 9] * comes * goes * spread
    }
    /// How much of a puff lies between the car and the camera (0: it is behind the car or beside it; 1: before it). Both places in the car's own metres, ahead and to the left: the car is a box, and what is
    /// on the camera's side of one of its faces cannot be hidden by it.
    static func before(_ x: Float, _ y: Float, _ z: Float, _ r: Float, _ ex: Float, _ ey: Float, _ ez: Float) -> Float {
        var most: Float = 0; let a: Float = 0.25 * r
        if ex < -1.95 { most = max(most, TyreSmoke.soft(-1.78 - x, -a, a + 0.12)) }          // (behind: from the rear tyres' own back edge on)
        if ex > 2.35 { most = max(most, TyreSmoke.soft(x - 2.1, -a, a + 0.12)) }
        if ey > 1.05 { most = max(most, TyreSmoke.soft(y - 0.98, -a, a + 0.12)) }
        if ey < -1.05 { most = max(most, TyreSmoke.soft(-0.98 - y, -a, a + 0.12)) }
        if ez > 1.35 { most = max(most, TyreSmoke.soft(z - 1.25, -a, a + 0.12)) }
        return most
    }
}

final class TyreTraces {
    static var shared: TyreTraces?
    static let wanted: Bool = !LaunchArgs.all.contains("-no-smoke") && !LaunchArgs.all.contains("-old-smoke")
    /// Not the older ones: those are drawn only with -old-smoke, or where the cloud's pictures are not shown.
    static let old: Bool = LaunchArgs.all.contains("-old-smoke")
    let smoke: TyreSmoke, marks: DriveMarks; private(set) var drawnPuffs = 0, drawnMarks = 0, mostPuffs = 0, says = "not ready"
    private var puffs: [MTLPixelFormat: MTLRenderPipelineState] = [:], strips: [MTLPixelFormat: MTLRenderPipelineState] = [:], shapes: MTLTexture?, always: MTLDepthStencilState?, look: MTLDepthStencilState?, sampler: MTLSamplerState?; private let lock = NSLock()
    struct One { var at: SIMD4<Float>; var how: SIMD4<Float> }          // at: middle and half width (inches); how: how thick, turned by, the sun on it, the road's height under it (inches)
    struct PSU { var vp: simd_float4x4; var eye, right, up, sun: SIMD4<Float> }
    struct MSU { var vp: simd_float4x4; var a: SIMD4<Float> }
    private var list: [One] = []

    init(device: MTLDevice, smoke: TyreSmoke, marks: DriveMarks) {
        self.smoke = smoke; self.marks = marks; list.reserveCapacity(TyreSmoke.most)
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in          // (all of it before the first start: nothing is made while the car drives)
            do {
                let lib = try device.makeLibrary(source: TyreTraces.source, options: nil); var a: [MTLPixelFormat: MTLRenderPipelineState] = [:], b: [MTLPixelFormat: MTLRenderPipelineState] = [:]
                for deep: MTLPixelFormat in [.depth32Float, .depth16Unorm] {
                    let d = MTLRenderPipelineDescriptor(); d.colorAttachments[0].pixelFormat = .bgra8Unorm; d.colorAttachments[1].pixelFormat = .bgra8Unorm; d.colorAttachments[1].writeMask = []; d.depthAttachmentPixelFormat = deep
                    let c = d.colorAttachments[0]!; c.isBlendingEnabled = true; c.sourceAlphaBlendFactor = .zero; c.destinationAlphaBlendFactor = .one
                    c.sourceRGBBlendFactor = .sourceAlpha; c.destinationRGBBlendFactor = .oneMinusSourceAlpha; d.vertexFunction = lib.makeFunction(name: "ts_vert"); d.fragmentFunction = lib.makeFunction(name: "ts_frag"); a[deep] = try device.makeRenderPipelineState(descriptor: d)
                    c.sourceRGBBlendFactor = .zero; d.vertexFunction = lib.makeFunction(name: "tm_vert"); d.fragmentFunction = lib.makeFunction(name: "tm_frag"); b[deep] = try device.makeRenderPipelineState(descriptor: d)
                }
                let z = MTLDepthStencilDescriptor(); z.depthCompareFunction = .always; z.isDepthWriteEnabled = false; let z1 = device.makeDepthStencilState(descriptor: z); z.depthCompareFunction = .lessEqual; let z2 = device.makeDepthStencilState(descriptor: z)
                let sd = MTLSamplerDescriptor(); sd.minFilter = .linear; sd.magFilter = .linear; sd.mipFilter = .linear; sd.sAddressMode = .clampToEdge; sd.tAddressMode = .clampToEdge; let sm = device.makeSamplerState(descriptor: sd)
                let t = MTLTextureDescriptor(); t.textureType = .type2DArray; t.pixelFormat = .rgba8Unorm; t.width = 128; t.height = 128; t.arrayLength = 4; t.mipmapLevelCount = 5; t.usage = .shaderRead; t.storageMode = .shared
                guard let tex = device.makeTexture(descriptor: t) else { return }
                for k in 0..<4 {
                    var p: [UInt8] = TyreTraces.shape(128, Float(k)), n: Int = 128
                    for l in 0..<5 {
                        p.withUnsafeBytes { raw in if let base = raw.baseAddress { tex.replace(region: MTLRegionMake2D(0, 0, n, n), mipmapLevel: l, slice: k, withBytes: base, bytesPerRow: n * 4, bytesPerImage: n * n * 4) } }
                        let h: Int = n / 2; var q = [UInt8](repeating: 0, count: h * h * 4)
                        for y in 0..<h { for x in 0..<h { for c in 0..<4 { let i: Int = (y * 2 * n + x * 2) * 4 + c; let low: Int = i + n * 4; let s0: Int = Int(p[i]) + Int(p[i + 4]), s1: Int = Int(p[low]) + Int(p[low + 4]); let sum: Int = s0 + s1; q[(y * h + x) * 4 + c] = UInt8((sum + 2) / 4) } } }
                        p = q; n = h
                    }
                }
                guard let me = self else { return }; me.lock.lock(); me.puffs = a; me.strips = b; me.shapes = tex; me.always = z1; me.look = z2; me.sampler = sm; me.says = "ready"; me.lock.unlock()
            } catch { NSLog("CELLS SMOKE %@", "\(error)"); self?.lock.lock(); self?.says = "shader: " + String("\(error)".prefix(300)); self?.lock.unlock() }
        }
    }
    /// One of the four pictures of a puff: which way its surface looks (red, green, blue) and how thick it is there (alpha): a soft ball, eaten into by a cloud's noise. tools/drive_smoke.py makes the same ones.
    static func shape(_ n: Int, _ which: Float) -> [UInt8] {
        func at(_ i: Float, _ j: Float, _ o: Float) -> Float { let a: Float = i * 127.1 + j * 311.7, b: Float = o * 74.7 + which * 53.9; let x: Float = sin(a + b) * 43.7585; return x - x.rounded(.down) }          // (a number of its own for every corner of a grid)
        func noise(_ x: Float, _ y: Float, _ o: Float) -> Float {
            let i: Float = x.rounded(.down), j: Float = y.rounded(.down); let p: Float = x - i, q: Float = y - j; let pp: Float = p * (p * 6 - 15) + 10, qq: Float = q * (q * 6 - 15) + 10; let a: Float = p * p * p * pp, b: Float = q * q * q * qq
            let v0: Float = at(i, j, o), v1: Float = at(i + 1, j, o), v2: Float = at(i, j + 1, o), v3: Float = at(i + 1, j + 1, o); let top: Float = v0 + (v1 - v0) * a, low: Float = v2 + (v3 - v2) * a; return top + (low - top) * b
        }
        var h = [Float](repeating: 0, count: n * n), thick = [Float](repeating: 0, count: n * n); let half: Float = Float(n) * 0.5
        for y in 0..<n { for x in 0..<n {
            let a: Float = (Float(x) + 0.5 - half) / half, b: Float = (Float(y) + 0.5 - half) / half; let big: Float = noise(a * 1.9 + 9, b * 1.9 + 9, 0), mid: Float = noise(a * 4.1 + 9, b * 4.1 + 9, 1), fine: Float = noise(a * 8.7 + 20, b * 8.7 + 20, 2)
            let r2: Float = a * a + b * b, ball: Float = max(0, 1 - r2); let eaten: Float = 0.52 * big + 0.31 * mid + 0.17 * fine
            let rise: Float = ball.squareRoot() * 0.55; h[y * n + x] = rise + 0.42 * big + 0.16 * mid; let d: Float = max(0, ball * 1.45 - 0.72 * (1 - eaten)); let full: Float = 1 - exp(-1.5 * d), rim: Float = min(1, ball * 4); thick[y * n + x] = full * rim
        } }
        var out = [UInt8](repeating: 0, count: n * n * 4)
        for y in 0..<n { for x in 0..<n {
            let l: Float = h[y * n + max(0, x - 1)], r: Float = h[y * n + min(n - 1, x + 1)], d: Float = h[max(0, y - 1) * n + x], u: Float = h[min(n - 1, y + 1) * n + x]
            let gx: Float = max(-1.5, min(1.5, (l - r) * half * 0.5)), gy: Float = max(-1.5, min(1.5, (d - u) * half * 0.5)); let long: Float = (gx * gx + gy * gy + 1).squareRoot(); let k: Int = (y * n + x) * 4
            let r0: Float = (gx / long * 0.5 + 0.5) * 255, g0: Float = (gy / long * 0.5 + 0.5) * 255, b0: Float = (0.5 / long + 0.5) * 255, a0: Float = max(0, min(1, thick[y * n + x])) * 255
            out[k] = UInt8(r0); out[k + 1] = UInt8(g0); out[k + 2] = UInt8(b0); out[k + 3] = UInt8(a0)
        } }
        return out
    }
    /// The marks: under the car's shadow and the car.
    func road(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, deep: MTLPixelFormat) {
        guard let buffer = marks.buffer, marks.laid > 0, marks.clock < marks.until else { return }
        lock.lock(); let p = strips[deep], z = look; lock.unlock(); guard let pipe = p, let test = z else { return }
        var u = MSU(vp: vp, a: SIMD4<Float>(marks.clock, eye.x * inchesPerMetre, eye.y * inchesPerMetre, Float(marks.next)))
        enc.setRenderPipelineState(pipe); enc.setDepthStencilState(test); enc.setVertexBuffer(buffer, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<MSU>.stride, index: 1)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: min(marks.laid, DriveMarks.capacity) * 6); drawnMarks += 1
    }
    /// The puffs: front false, those the car may hide (before it is drawn); front true, those before it. car: its place and heading; light: how much of the sun reaches a place.
    func air(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, car: SIMD3<Float>, yaw: Float, sun: SIMD3<Float>, front: Bool, deep: MTLPixelFormat, light: ((SIMD3<Float>) -> Float)?) {
        let n: Int = smoke.count; if n == 0 { return }
        lock.lock(); let p = puffs[deep], z = always, t = shapes, sm = sampler; lock.unlock(); guard let pipe = p, let test = z, let picture = t else { return }
        let c: Float = cos(yaw), s: Float = sin(yaw), k: Float = inchesPerMetre; let e = eye - car; let ex: Float = e.x * c + e.y * s, ey: Float = e.y * c - e.x * s
        list.removeAll(keepingCapacity: true); let ahead = simd_normalize(SIMD3<Float>(vp.columns.0.w, vp.columns.1.w, vp.columns.2.w))
        for i in 0..<n {
            let q: Int = i * 14; let at = SIMD3<Float>(smoke.puff[q], smoke.puff[q + 1], smoke.puff[q + 2]), r: Float = smoke.puff[q + 3]; let d = at - car; let x: Float = d.x * c + d.y * s, y: Float = d.y * c - d.x * s
            var a: Float = smoke.thick(i); let mine: Float = TyreSmoke.before(x, y, d.z, r, ex, ey, e.z); a *= front ? mine : 1 - mine
            // (the camera drives through what hangs there: a puff thins to nothing as it comes near and never fills the glass)
            let far: Float = simd_dot(at - eye, ahead); a *= TyreSmoke.soft(far - r * 0.5, 0.9, 3.0); if a < 0.004 { continue }
            let own: Float = smoke.puff[q + 10], age: Float = smoke.puff[q + 7]; let turn: Float = own * 40 + age * (own - 0.5) * 0.9, lit: Float = light?(at) ?? 1, half: Float = r * 1.25 * k, low: Float = smoke.puff[q + 12] * k; let middle: SIMD3<Float> = at * k
            list.append(One(at: SIMD4<Float>(middle, half), how: SIMD4<Float>(a, turn, lit, low)))
        }
        mostPuffs = max(mostPuffs, list.count); if list.isEmpty { return }
        let r = simd_normalize(SIMD3<Float>(vp.columns.0.x, vp.columns.1.x, vp.columns.2.x)), up = simd_normalize(SIMD3<Float>(vp.columns.0.y, vp.columns.1.y, vp.columns.2.y))
        let seen: SIMD4<Float> = SIMD4<Float>(simd_dot(sun, r), simd_dot(sun, up), -simd_dot(sun, ahead), 0); var u = PSU(vp: vp, eye: SIMD4<Float>(eye * k, 0), right: SIMD4<Float>(r, 0), up: SIMD4<Float>(up, 0), sun: seen)
        enc.setRenderPipelineState(pipe); enc.setDepthStencilState(test); enc.setVertexBytes(list, length: list.count * MemoryLayout<One>.stride, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<PSU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<PSU>.stride, index: 1)
        enc.setFragmentTexture(picture, index: 0); if let x = sm { enc.setFragmentSamplerState(x, index: 0) }
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: list.count); drawnPuffs += list.count
    }
    var status: [String: Any] { lock.lock(); defer { lock.unlock() }; return ["says": says, "puffsDrawn": drawnPuffs, "mostPuffs": mostPuffs, "marksFrames": drawnMarks, "strips": marks.laid] }

    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct TSO { float4 at; float4 how; };
    struct TSU { float4x4 vp; float4 eye; float4 right; float4 up; float4 sun; };
    struct TSV { float4 position [[position]]; float2 q; float2 turn [[flat]]; float high; half thick [[flat]]; half lit [[flat]]; ushort which [[flat]]; };
    vertex TSV ts_vert(uint vid [[vertex_id]], uint iid [[instance_id]], const device TSO *list [[buffer(0)]], constant TSU &u [[buffer(1)]]) {
        const float2 corners[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        TSO o = list[iid]; float2 k = corners[vid]; float3 at = o.at.xyz + (u.right.xyz * k.x + u.up.xyz * k.y) * o.at.w; TSV r;
        r.position = u.vp * float4(at, 1.0); r.position.z = r.position.w * 0.5; r.q = k; r.turn = float2(cos(o.how.y), sin(o.how.y)); r.high = (at.z - o.how.w) / 39.3700787;
        r.thick = half(o.how.x); r.lit = half(o.how.z); r.which = ushort(iid & 3); return r;
    }
    // the pictures' own grade (Playback.swift, pz_shown)
    static inline half3 ts_shown(half3 c) {
        half m = min(c.r, min(c.g, c.b)); c -= m < 0.08h ? m - 6.25h * m * m : 0.04h; half p = max(c.r, max(c.g, c.b));
        if (p > 0.76h) { half q = 1.0h - 0.0576h / (p - 0.52h), g = 1.0h - 1.0h / (0.15h * (p - q) + 1.0h); c = mix(c * (q / p), half3(q), g); }
        c = max(c, 0.0h); return select(1.055h * pow(c, half3(1.0h / 2.4h)) - 0.055h, c * 12.92h, c <= 0.0031308h);
    }
    //<look>
    static inline half4 ts_look(half4 g, float2 turn, half thick, half lit, float high, float3 sun) {
        half a = g.a * thick * half(smoothstep(-0.02, 0.20, high));          // (it thins out where it meets the road)
        float2 n0 = float2(g.xy) * 2.0 - 1.0; float3 n = float3(n0.x * turn.x + n0.y * turn.y, n0.y * turn.x - n0.x * turn.y, float(g.z) * 2.0 - 1.0);
        float side = clamp(dot(n, sun) * 0.62 + 0.38, 0.0, 1.0), through = pow(max(-sun.z, 0.0), 3.0) * (1.0 - 0.7 * float(g.a));          // (the side to the sun; and the sun behind it shining through where it is thin)
        half3 S = half3(0.847h, 0.816h, 0.762h), A = half3(0.153h, 0.184h, 0.238h);          // (what sun and sky give the road in the pictures)
        half3 c = (S * (lit * half(0.40 + 0.75 * side + 0.9 * through)) + A * half(0.95 + 0.35 * n.y)) * 0.62h; return half4(c, a);
    }
    //</look>
    fragment half4 ts_frag(TSV in [[stage_in]], constant TSU &u [[buffer(1)]], texture2d_array<half> shape [[texture(0)]], sampler s [[sampler(0)]]) {
        float2 q = float2(in.q.x * in.turn.x - in.q.y * in.turn.y, in.q.x * in.turn.y + in.q.y * in.turn.x); half4 g = shape.sample(s, q * 0.5 + 0.5, uint(in.which));
        half4 c = ts_look(g, in.turn, in.thick, in.lit, in.high, u.sun.xyz); return half4(ts_shown(c.rgb), c.a);
    }
    // the marks: strips laid by DriveMarks. Each corner: place (inches), strength; when it was laid (s), across the mark (-1 to 1), how long it stays (s)
    struct TMU { float4x4 vp; float4 a; };          // a: now (s), the camera's place (inches), the next strip to be laid anew
    struct TMV { float4 position [[position]]; float2 q; float dark; };
    vertex TMV tm_vert(uint vid [[vertex_id]], constant TMU &u [[buffer(1)]], const device float4 *v [[buffer(0)]]) {
        float4 p = v[vid * 2], q = v[vid * 2 + 1]; TMV r; r.position = u.vp * float4(p.xyz, 1.0); r.position.z = r.position.w - 0.8 * 14.8;          // (a little nearer than the road in the pictures' depth, as their shade on it: py_vert)
        float age = saturate((u.a.x - q.x) / max(q.z, 0.1)), far = length(p.xy - u.a.yz) / 39.3700787, behind = 1535.0 - fmod(u.a.w - 1.0 - float(vid / 6) + 3072.0, 1536.0);          // (behind: how many strips are laid before this one's place is needed: DriveMarks.capacity)
        r.dark = p.w * (1.0 - smoothstep(0.7, 1.0, age)) * (1.0 - smoothstep(70.0, 110.0, far)) * smoothstep(0.0, 120.0, behind); r.q = float2(q.y, (p.x + p.y) / 39.3700787); return r;
    }
    fragment half4 tm_frag(TMV in [[stage_in]]) {
        float e = abs(in.q.x), tread = 0.80 + 0.20 * cos(in.q.x * 15.7), patchy = 0.86 + 0.14 * sin(in.q.y * 3.1) * sin(in.q.y * 7.7 + in.q.x * 2.0); return half4(0.0h, 0.0h, 0.0h, half(in.dark * (1.0 - smoothstep(0.62, 1.0, e)) * tread * patchy));
    }
    """
}
