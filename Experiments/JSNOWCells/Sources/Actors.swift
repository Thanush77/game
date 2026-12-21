
// MARK: - Proving Ground: the test game's rules (pg_sim.cpp) and its moving things, drawn live over the stored views

/// The test game's rules, run on the phone at 60 steps a second. The camera is the player.
final class ProvingGround {
    let world: OpaquePointer
    private(set) var draws: [PGDraw] = []
    private var buffer = [PGDraw](repeating: PGDraw(), count: 4096)
    private var accumulator = 0.0, last = 0.0, lastShot = 0.0
    private(set) var stepsDone = 0
    private let pack: Pack
    private var lightCache: [Int: SIMD2<Float>] = [:]
    private let toSun = simd_normalize(SIMD3<Float>(-0.25, -0.15, 1))          // the bake's sun shines along (0.25, 0.15, -1)
    private let skyDirections: [SIMD3<Float>] = [SIMD3<Float>(0, 0, 1), simd_normalize(SIMD3<Float>(1, 0, 1)), simd_normalize(SIMD3<Float>(-1, 0, 1)), simd_normalize(SIMD3<Float>(0, 1, 1)), simd_normalize(SIMD3<Float>(0, -1, 1))]

    init(pack: Pack, civilians: Int, soldiersPerTeam: Int, animals: Int, cars: Int, props: Int, seed: UInt32) throws {
        self.pack = pack
        var cfg = PGConfig()
        cfg.nx = pack.occDims.x; cfg.ny = pack.occDims.y; cfg.nz = pack.occDims.z
        cfg.originX = pack.occOrigin.x; cfg.originY = pack.occOrigin.y; cfg.originZ = pack.occOrigin.z; cfg.voxel = 16
        cfg.spawnX = pack.eye.x; cfg.spawnY = pack.eye.y; cfg.spawnZ = pack.eye.z
        cfg.triangleCount = Int32(pack.triangles); cfg.seed = seed
        cfg.civilians = Int32(civilians); cfg.soldiersPerTeam = Int32(soldiersPerTeam); cfg.animals = Int32(animals); cfg.cars = Int32(cars); cfg.props = Int32(props)
        var made: OpaquePointer?
        pack.occ.withUnsafeBufferPointer { occ in
            pack.mesh.withUnsafeBytes { mesh in
                cfg.openBits = occ.baseAddress
                cfg.triangles = mesh.baseAddress?.assumingMemoryBound(to: Float.self)
                made = pg_create(&cfg)
            }
        }
        guard let w = made else { throw PackError(description: "test game rules: " + String(cString: pg_error())) }
        world = w
    }

    deinit { pg_destroy(world) }

    /// Runs the steps due since the last call (60 a second), then collects everything that moves.
    func advance(now: Double, eye: SIMD3<Float>, yawDegrees: Float, pitchDegrees: Float, firing: Bool) {
        if last == 0 { last = now }
        accumulator += min(max(now - last, 0), 0.25); last = now
        let shoot = firing && now - lastShot >= 0.15
        if shoot { lastShot = now }
        var p = PGPlayer(eyeX: eye.x, eyeY: eye.y, eyeZ: eye.z, yawDeg: yawDegrees, pitchDeg: pitchDegrees, firing: shoot ? 1 : 0)
        while accumulator >= 1.0 / 60 { pg_step(world, &p); p.firing = 0; accumulator -= 1.0 / 60; stepsDone += 1 }
        let n = Int(pg_draws(world, &buffer, Int32(buffer.count)))
        draws = Array(buffer[0..<n])
    }

    func stats() -> PGStats { var s = PGStats(); pg_stats(world, &s); return s }

    /// Sun and sky visibility at a point, from the level's open-space grid (cached per 16-inch voxel).
    func light(_ p: SIMD3<Float>) -> SIMD2<Float> {
        let o = pack.occOrigin, d = pack.occDims
        let v = ((p - o) / 16).rounded(.down)
        let key = Int(v.x) + 4096 * (Int(v.y) + 4096 * Int(v.z))
        if let hit = lightCache[key] { return hit }
        func clear(_ from: SIMD3<Float>, _ dir: SIMD3<Float>) -> Bool {
            var q = from
            for _ in 0..<64 {
                q += dir * 16
                let c = (q - o) / 16
                if c.x < 0 || c.y < 0 || c.z < 0 || c.x >= Float(d.x) || c.y >= Float(d.y) || c.z >= Float(d.z) { return true }
                if !pack.isOpen(q) { return false }
            }
            return true
        }
        let start = p + SIMD3<Float>(0, 0, 40)
        let sun: Float = clear(start, toSun) ? 1 : 0
        var sky: Float = 0
        for dir in skyDirections where clear(start, dir) { sky += 1 }
        let r = SIMD2<Float>(sun, sky / Float(skyDirections.count)); lightCache[key] = r; return r
    }
}

struct ActorInstance { var model: simd_float4x4; var tint: SIMD4<Float>; var shade: SIMD4<Float>; var frames: SIMD4<Float> }
struct ActorUniforms { var vp: simd_float4x4; var sun: SIMD4<Float>; var params: SIMD4<Float>
    var sunMul = SIMD4<Float>(1, 1, 1, 0); var skyMul = SIMD4<Float>(1, 1, 1, 0); var fog = SIMD4<Float>(0, 0, 0, 0); var eye = SIMD4<Float>(0, 0, 0, 0) }
/// Day, night and weather for things drawn over the stored views: sun and sky multipliers, fog colour + density per inch, eye.
struct ActorLight { var sunMul = SIMD4<Float>(1, 1, 1, 0); var skyMul = SIMD4<Float>(1, 1, 1, 0); var fog = SIMD4<Float>(0, 0, 0, 0); var eye = SIMD4<Float>(0, 0, 0, 0) }
/// Looks per variant: 0 guard, 1 bandit, 2-4 villagers, 5 swamp monster (the Proving Ground teams use 0 and 1).
let personTints: [SIMD4<Float>] = [SIMD4(0.62, 0.68, 0.82, 1), SIMD4(0.62, 0.36, 0.28, 1), SIMD4(0.95, 0.85, 0.75, 1), SIMD4(0.75, 0.68, 0.55, 1), SIMD4(0.8, 0.9, 0.7, 1), SIMD4(0.36, 0.5, 0.42, 1), SIMD4(0.45, 0.22, 0.18, 1)]
/// Animal variants in the open world, all drawn from the fox: 0 wolf, 1 deer, 2 dog (scale, tint).
let animalLooks: [(Float, SIMD4<Float>)] = [(1.45, SIMD4(0.6, 0.6, 0.64, 1)), (1.9, SIMD4(0.9, 0.62, 0.4, 1)), (1.05, SIMD4(0.7, 0.55, 0.42, 1))]

final class ActorModel {
    struct Level { let vertexFirst: Int; let indexFirst: Int; let indexCount: Int }
    struct Clip { let frames: Int; let fps: Float; let first: Int }
    let joints: Int; let levels: [Level]; let clips: [Clip]; let radius: Float
    let vertices: MTLBuffer; let indices: MTLBuffer; let palettes: MTLBuffer?; let texture: MTLTexture?
    init(joints: Int, levels: [Level], clips: [Clip], radius: Float, vertices: MTLBuffer, indices: MTLBuffer, palettes: MTLBuffer?, texture: MTLTexture?) {
        self.joints = joints; self.levels = levels; self.clips = clips; self.radius = radius
        self.vertices = vertices; self.indices = indices; self.palettes = palettes; self.texture = texture
    }
}

/// Draws the test game's people, animals, cars, loose objects and bullet effects (actors.pga, see ProvingGround/assets).
final class ActorRenderer {
    let device: MTLDevice
    private let library: MTLLibrary; private var pipelines: [UInt: MTLRenderPipelineState] = [:]
    private let depthState: MTLDepthStencilState; private let sampler: MTLSamplerState; private let white: MTLTexture; private let dummyPalette: MTLBuffer
    private var models: [String: ActorModel] = [:]
    private var rings: [MTLBuffer] = []; private var ring = 0; private let capacity = 4096
    private(set) var lastDrawn = 0; private(set) var lastTriangles = 0
    private let order = ["human", "fox", "car", "barrel", "cone", "box"]

    init(device: MTLDevice, url: URL) throws {
        self.device = device
        let raw = try Data(contentsOf: url, options: .alwaysMapped)
        guard raw.count > 8, raw.prefix(4) == Data("PGA1".utf8) else { throw PackError(description: "\(url.lastPathComponent) is not an actors file") }
        let headerLength = Int(raw.subdata(in: 4..<8).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) })
        guard let header = try JSONSerialization.jsonObject(with: raw.subdata(in: 8..<(8 + headerLength))) as? [String: Any],
              let list = header["models"] as? [String: [String: Any]] else { throw PackError(description: "actors header") }
        let base = 8 + headerLength
        func blob(_ any: Any?) throws -> [UInt8]? {
            guard let b = any as? [Int], b.count == 3 else { return nil }
            return try inflateRaw(raw.subdata(in: (base + b[0])..<(base + b[0] + b[1])), expected: b[2])
        }
        func buffer(_ bytes: [UInt8]) throws -> MTLBuffer {
            var padded = bytes; if padded.count < 16 { padded += [UInt8](repeating: 0, count: 16 - padded.count) }
            guard let b = device.makeBuffer(bytes: padded, length: padded.count, options: .storageModeShared) else { throw PackError(description: "actor buffer") }
            return b
        }
        guard let queue = device.makeCommandQueue(), let mips = queue.makeCommandBuffer(), let blit = mips.makeBlitCommandEncoder() else { throw PackError(description: "actor queue") }
        for (name, m) in list {
            guard let vb = try blob(m["vertices"]), let ib = try blob(m["indices"]) else { throw PackError(description: "actor \(name): missing data") }
            let levels = (m["levels"] as? [[String: Any]] ?? []).map { ActorModel.Level(vertexFirst: $0["vertexFirst"] as? Int ?? 0, indexFirst: $0["indexFirst"] as? Int ?? 0, indexCount: $0["indexCount"] as? Int ?? 0) }
            let clips = (m["clips"] as? [[String: Any]] ?? []).map { ActorModel.Clip(frames: max($0["frames"] as? Int ?? 1, 1), fps: Float($0["fps"] as? Double ?? 30), first: $0["first"] as? Int ?? 0) }
            var tex: MTLTexture?
            if let t = m["texture"] as? [String: Any], let w = t["width"] as? Int, let h = t["height"] as? Int, let px = try blob(t["blob"]), px.count >= w * h * 4 {
                let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm_srgb, width: w, height: h, mipmapped: true)
                if let made = device.makeTexture(descriptor: d) {
                    made.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0, withBytes: px, bytesPerRow: w * 4); blit.generateMipmaps(for: made); tex = made
                }
            }
            let pal = try blob(m["palettes"]).map { try buffer($0) }
            models[name] = ActorModel(joints: m["joints"] as? Int ?? 0, levels: levels, clips: clips, radius: Float(m["radius"] as? Double ?? 50),
                                      vertices: try buffer(vb), indices: try buffer(ib), palettes: pal, texture: tex)
        }
        blit.endEncoding(); mips.commit(); mips.waitUntilCompleted()
        let one = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm_srgb, width: 1, height: 1, mipmapped: false)
        guard let w1 = device.makeTexture(descriptor: one) else { throw PackError(description: "white texture") }
        let px: [UInt8] = [255, 255, 255, 255]; w1.replace(region: MTLRegionMake2D(0, 0, 1, 1), mipmapLevel: 0, withBytes: px, bytesPerRow: 4); white = w1
        let sd = MTLSamplerDescriptor(); sd.minFilter = .linear; sd.magFilter = .linear; sd.mipFilter = .linear; sd.sAddressMode = .repeat; sd.tAddressMode = .repeat; sd.maxAnisotropy = 4
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .less; dd.isDepthWriteEnabled = true
        guard let s = device.makeSamplerState(descriptor: sd), let ds = device.makeDepthStencilState(descriptor: dd),
              let dp = device.makeBuffer(length: 64, options: .storageModeShared) else { throw PackError(description: "actor states") }
        sampler = s; depthState = ds; dummyPalette = dp
        for _ in 0..<4 {
            guard let b = device.makeBuffer(length: capacity * MemoryLayout<ActorInstance>.stride, options: .storageModeShared) else { throw PackError(description: "actor instances") }
            rings.append(b)
        }
        library = try device.makeLibrary(source: actorShaderSource, options: nil)
        for name in order where models[name] == nil { throw PackError(description: "actors file has no \(name)") }
    }

    private func pipeline(_ format: MTLPixelFormat) throws -> MTLRenderPipelineState {
        if let p = pipelines[format.rawValue] { return p }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: "a_vertex"); d.fragmentFunction = library.makeFunction(name: "a_fragment")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        let p = try device.makeRenderPipelineState(descriptor: d); pipelines[format.rawValue] = p; return p
    }

    private static func placement(_ x: Float, _ y: Float, _ z: Float, yawDegrees: Float, rollDegrees: Float = 0, scale: SIMD3<Float> = SIMD3(1, 1, 1)) -> simd_float4x4 {
        let a = yawDegrees * .pi / 180, r = rollDegrees * .pi / 180
        let rz = simd_float4x4(columns: (SIMD4(cos(a), sin(a), 0, 0), SIMD4(-sin(a), cos(a), 0, 0), SIMD4(0, 0, 1, 0), SIMD4(x, y, z, 1)))
        let rx = simd_float4x4(columns: (SIMD4(1, 0, 0, 0), SIMD4(0, cos(r), sin(r), 0), SIMD4(0, -sin(r), cos(r), 0), SIMD4(0, 0, 0, 1)))
        let s = simd_float4x4(diagonal: SIMD4(scale.x, scale.y, scale.z, 1))
        return rz * rx * s
    }

    private static func frames(_ m: ActorModel, clip: Int, time: Float, still: Bool) -> SIMD4<Float> {
        guard !m.clips.isEmpty else { return .zero }
        let c = m.clips[min(max(clip, 0), m.clips.count - 1)]
        if still { return SIMD4(Float(c.first), Float(c.first), 0, 0) }
        let f = max(time, 0) * c.fps, whole = floor(f); let a = Int(whole) % c.frames, b = (a + 1) % c.frames
        return SIMD4(Float(c.first + a), Float(c.first + b), f - whole, 0)
    }

    /// Everything the rules report this frame, depth-tested against the stored views already drawn.
    var atmosphere = ActorLight(); var sunDirection = simd_normalize(SIMD3<Float>(-0.25, -0.15, 1))
    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, forward: SIMD3<Float>, draws: [PGDraw], format: MTLPixelFormat, light: (SIMD3<Float>) -> SIMD2<Float>) {
        lastDrawn = 0; lastTriangles = 0
        guard !draws.isEmpty, let state = try? pipeline(format) else { return }
        var groups = [[ActorInstance]](repeating: [], count: order.count * 3)
        let tints = personTints
        func level(_ distance: Float, _ near: Float, _ far: Float) -> Int { distance < near ? 0 : (distance < far ? 1 : 2) }
        for d in draws {
            let centre = SIMD3<Float>(d.x, d.y, d.z)
            switch d.kind {
            case Int32(PG_HUMAN), Int32(PG_ANIMAL):
                let human = d.kind == Int32(PG_HUMAN); guard let m = models[human ? "human" : "fox"] else { continue }
                let v = centre - eye; let dist = simd_length(v); if simd_dot(v, forward) < -m.radius * 1.5 { continue }
                let dead = d.clip == Int32(PG_CLIP_DEATH); let roll = dead ? min(d.time / 0.5, 1) * 90 : 0
                let clip: Int, still: Bool
                if human { clip = 0; still = dead || d.clip == Int32(PG_CLIP_IDLE) || d.clip == Int32(PG_CLIP_AIM) }
                else { clip = dead ? 0 : Int(min(max(d.clip, 0), 2)); still = dead }
                let lit = light(centre)
                let inst = ActorInstance(model: ActorRenderer.placement(d.x, d.y, d.z, yawDegrees: d.yaw, rollDegrees: roll),
                                         tint: human ? tints[Int(min(max(d.variant, 0), 6))] : animalLooks[Int(min(max(d.variant, 0), 2))].1,
                                         shade: SIMD4(lit.x, lit.y, 0, 0), frames: ActorRenderer.frames(m, clip: clip, time: d.time, still: still))
                let l = human ? level(dist, 700, 1800) : level(dist, 500, 1400)
                groups[(human ? 0 : 1) * 3 + min(l, m.levels.count - 1)].append(inst)
            case Int32(PG_CAR):
                guard let m = models["car"] else { continue }
                let v = centre - eye; if simd_dot(v, forward) < -m.radius * 1.5 { continue }
                let lit = light(centre)
                let inst = ActorInstance(model: ActorRenderer.placement(d.x, d.y, d.z, yawDegrees: d.yaw), tint: d.variant == 0 ? SIMD4(1, 1, 1, 1) : SIMD4(0.45, 0.6, 1.0, 1),
                                         shade: SIMD4(lit.x, lit.y, 0, 0), frames: .zero)
                groups[2 * 3 + min(level(simd_length(v), 900, 2400), m.levels.count - 1)].append(inst)
            case Int32(PG_PROP):
                let cone = d.variant == 2; let lit = light(centre)
                let inst = ActorInstance(model: ActorRenderer.placement(d.x, d.y, d.z, yawDegrees: d.yaw), tint: cone ? SIMD4(1, 1, 1, 1) : (d.variant == 0 ? SIMD4(1, 1, 1, 1) : SIMD4(0.35, 0.45, 0.6, 1)),
                                         shade: SIMD4(lit.x, lit.y, 0, 0), frames: .zero)
                groups[(cone ? 4 : 3) * 3].append(inst)
            case Int32(PG_TRACER):
                let a = centre, b = SIMD3<Float>(d.ex, d.ey, d.ez); let seg = b - a; let length = simd_length(seg); if length < 1 { continue }
                let f = seg / length; var side = simd_cross(f, SIMD3(0, 0, 1)); if simd_length(side) < 1e-3 { side = SIMD3(0, 1, 0) }; side = simd_normalize(side); let up = simd_cross(side, f)
                let mid = (a + b) / 2, thick: Float = 0.7
                let model = simd_float4x4(columns: (SIMD4(f * length, 0), SIMD4(side * thick, 0), SIMD4(up * thick, 0), SIMD4(mid, 1)))
                groups[5 * 3].append(ActorInstance(model: model, tint: SIMD4(1.0, 0.8, 0.35, 1), shade: SIMD4(0, 0, 1, 6), frames: .zero))
            case Int32(PG_IMPACT):
                let age = d.extra, size = 2.5 + age * 10, fade = max(0, 1 - age / 0.6)
                let model = ActorRenderer.placement(d.x, d.y, d.z, yawDegrees: age * 300, scale: SIMD3(size, size, size))
                let colour: SIMD4<Float> = d.variant == 0 ? SIMD4(1.0, 0.7, 0.3, 1) : SIMD4(0.8, 0.1, 0.05, 1)
                groups[5 * 3].append(ActorInstance(model: model, tint: colour, shade: SIMD4(0, 0, 1, 4 * fade), frames: .zero))
            default: continue
            }
        }
        let ringBuffer = rings[ring]; ring = (ring + 1) % rings.count
        let instances = ringBuffer.contents().bindMemory(to: ActorInstance.self, capacity: capacity); var used = 0
        enc.setRenderPipelineState(state); enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        enc.setFragmentSamplerState(sampler, index: 0); enc.setVertexBuffer(ringBuffer, offset: 0, index: 1)
        for (g, list) in groups.enumerated() where !list.isEmpty {
            guard let m = models[order[g / 3]], g % 3 < m.levels.count else { continue }
            let n = min(list.count, capacity - used); if n <= 0 { break }
            for k in 0..<n { instances[used + k] = list[k] }
            let lv = m.levels[g % 3]
            var u = ActorUniforms(vp: vp, sun: SIMD4(sunDirection, 5), params: SIMD4(12, 0.9, Float(m.joints), 0.025), sunMul: atmosphere.sunMul, skyMul: atmosphere.skyMul, fog: atmosphere.fog, eye: atmosphere.eye)
            enc.setVertexBuffer(m.vertices, offset: 0, index: 0); enc.setVertexBuffer(m.palettes ?? dummyPalette, offset: 0, index: 2)
            enc.setVertexBytes(&u, length: MemoryLayout<ActorUniforms>.stride, index: 3); enc.setFragmentBytes(&u, length: MemoryLayout<ActorUniforms>.stride, index: 3)
            enc.setFragmentTexture(m.texture ?? white, index: 0)
            enc.drawIndexedPrimitives(type: .triangle, indexCount: lv.indexCount, indexType: .uint32, indexBuffer: m.indices, indexBufferOffset: lv.indexFirst * 4,
                                      instanceCount: n, baseVertex: lv.vertexFirst, baseInstance: used)
            used += n; lastDrawn += n; lastTriangles += n * lv.indexCount / 3
        }
    }
}

let actorShaderSource = """
#include <metal_stdlib>
using namespace metal;
struct Vert { packed_float3 p; packed_float3 n; float2 uv; uchar4 c; uchar4 j; uchar4 w; uint pad; };
struct Inst { float4x4 model; float4 tint; float4 shade; float4 frames; };
struct U { float4x4 vp; float4 sun; float4 params; float4 sunMul; float4 skyMul; float4 fog; float4 eye; };
struct VOut { float4 position [[position]]; float3 n; float2 uv; float4 c; float4 tint; float4 shade; float3 world; };

vertex VOut a_vertex(uint vid [[vertex_id]], uint iid [[instance_id]], const device Vert *v [[buffer(0)]], const device Inst *inst [[buffer(1)]],
                     const device float4x4 *pal [[buffer(2)]], constant U &u [[buffer(3)]]) {
    Vert x = v[vid]; Inst I = inst[iid];
    float4 p = float4(float3(x.p), 1.0); float4 n = float4(float3(x.n), 0.0);
    uint J = uint(u.params.z);
    if (J > 0) {
        uint fa = uint(I.frames.x) * J, fb = uint(I.frames.y) * J; float t = I.frames.z;
        float4 w = float4(x.w) / 255.0;
        float4 c0 = float4(0.0), c1 = float4(0.0), c2 = float4(0.0), c3 = float4(0.0);
        for (int k = 0; k < 4; k++) {
            if (w[k] > 0.0) {
                uint j = uint(x.j[k]); float4x4 a = pal[fa + j], b = pal[fb + j];
                c0 += mix(a[0], b[0], t) * w[k]; c1 += mix(a[1], b[1], t) * w[k]; c2 += mix(a[2], b[2], t) * w[k]; c3 += mix(a[3], b[3], t) * w[k];
            }
        }
        float4x4 m = float4x4(c0, c1, c2, c3);
        p = m * p; n = m * n;
    }
    VOut o; float4 wp = I.model * p;
    o.position = u.vp * wp; o.n = (I.model * n).xyz; o.uv = x.uv; o.c = float4(x.c) / 255.0; o.tint = I.tint; o.shade = I.shade; o.world = wp.xyz;
    return o;
}

static float3 toLinear(float3 c) { return select(pow((c + 0.055) / 1.055, float3(2.4)), c / 12.92, c <= 0.04045); }
static float3 toSrgb(float3 c) { return select(1.055 * pow(c, float3(1.0 / 2.4)) - 0.055, c * 12.92, c <= 0.0031308); }

fragment float4 a_fragment(VOut i [[stage_in]], texture2d<float> tex [[texture(0)]], sampler s [[sampler(0)]], constant U &u [[buffer(3)]]) {
    float3 rad;
    if (i.shade.z > 0.5) {
        rad = i.tint.rgb * i.shade.w;
    } else {
        float3 albedo = toLinear(i.c.rgb) * tex.sample(s, i.uv).rgb * i.tint.rgb;
        float3 n = normalize(i.n);
        float sun = max(dot(n, u.sun.xyz), 0.0) * i.shade.x;
        float sky = (0.55 + 0.45 * n.z) * i.shade.y;
        rad = albedo * (u.params.x * sun / M_PI_F * u.sunMul.rgb + (u.params.y * sky + u.params.w) * u.skyMul.rgb);
    }
    float3 x = rad * u.sun.w;
    x = clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
    if (u.fog.w > 0.0) x = mix(x, u.fog.rgb, 1.0 - exp(-length(i.world - u.eye.xyz) * u.fog.w));
    return float4(toSrgb(x), 1.0);
}
"""

// MARK: - Skins: the moving things as baked pictures (God's Eye for moving things, ProvingGround/assets/bake_skins.py)

struct SkinInstance { var base: SIMD4<Float>; var right: SIMD4<Float>; var toward: SIMD4<Float>; var tint: SIMD4<Float>; var shade: SIMD4<Float> }
struct SkinUniforms { var vp: simd_float4x4; var sun: SIMD4<Float>; var params: SIMD4<Float>
    var sunMul = SIMD4<Float>(1, 1, 1, 0); var skyMul = SIMD4<Float>(1, 1, 1, 0); var fog = SIMD4<Float>(0, 0, 0, 0); var eye = SIMD4<Float>(0, 0, 0, 0) }

/// Each person, animal, car and loose object is one flat card turned to the camera. It shows the baked picture for its animation
/// frame and the direction it is seen from, lit with the baked surface directions, and writes the baked depth so it sits in the
/// stored world correctly. The phone draws two triangles per moving thing, whatever the model's triangle count.
final class SkinRenderer {
    final class Skin {
        let views: Int, frames: Int, radius: Float, cardHeight: Float; let clips: [(first: Int, frames: Int, fps: Float)]
        let colour: MTLTexture, shape: MTLTexture
        init(views: Int, frames: Int, radius: Float, cardHeight: Float, clips: [(first: Int, frames: Int, fps: Float)], colour: MTLTexture, shape: MTLTexture) {
            self.views = views; self.frames = frames; self.radius = radius; self.cardHeight = cardHeight; self.clips = clips; self.colour = colour; self.shape = shape
        }
    }
    let device: MTLDevice
    private let library: MTLLibrary; private var pipelines: [UInt: MTLRenderPipelineState] = [:]
    private let depthState: MTLDepthStencilState; private let sampler: MTLSamplerState
    private var skins: [String: Skin] = [:]
    private var rings: [MTLBuffer] = []; private var ring = 0; private let capacity = 4096
    private(set) var lastDrawn = 0; private(set) var lastTriangles = 0; private(set) var memoryBytes = 0
    private let order = ["human", "fox", "car", "barrel", "cone"]

    init(device: MTLDevice, url: URL) throws {
        self.device = device
        let raw = try Data(contentsOf: url, options: .alwaysMapped)
        guard raw.count > 8, raw.prefix(4) == Data("PGS1".utf8) else { throw PackError(description: "\(url.lastPathComponent) is not a skins file") }
        let headerLength = Int(raw.subdata(in: 4..<8).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) })
        guard let header = try JSONSerialization.jsonObject(with: raw.subdata(in: 8..<(8 + headerLength))) as? [String: Any],
              let list = header["models"] as? [String: [String: Any]] else { throw PackError(description: "skins header") }
        let base = 8 + headerLength
        func blob(_ any: Any?) throws -> [UInt8] {
            guard let b = any as? [Int], b.count == 3 else { throw PackError(description: "skins blob") }
            return try inflateRaw(raw.subdata(in: (base + b[0])..<(base + b[0] + b[1])), expected: b[2])
        }
        guard let queue = device.makeCommandQueue(), let mips = queue.makeCommandBuffer(), let blit = mips.makeBlitCommandEncoder() else { throw PackError(description: "skins queue") }
        var memory = 0
        for (name, m) in list {
            guard let views = m["views"] as? Int, let frames = m["frames"] as? Int, let w = m["width"] as? Int, let h = m["height"] as? Int else { throw PackError(description: "skin \(name)") }
            let slices = views * frames
            func array(_ bytes: [UInt8], _ format: MTLPixelFormat) throws -> MTLTexture {
                guard bytes.count >= slices * w * h * 4 else { throw PackError(description: "skin \(name): short data") }
                let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: w, height: h, mipmapped: true)
                d.textureType = .type2DArray; d.arrayLength = slices; d.usage = [.shaderRead]
                guard let t = device.makeTexture(descriptor: d) else { throw PackError(description: "skin \(name): texture") }
                bytes.withUnsafeBytes { p in
                    for s in 0..<slices { t.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0, slice: s, withBytes: p.baseAddress! + s * w * h * 4, bytesPerRow: w * 4, bytesPerImage: w * h * 4) }
                }
                blit.generateMipmaps(for: t); memory += slices * w * h * 4 * 4 / 3
                return t
            }
            let clips = (m["clips"] as? [[String: Any]] ?? []).map { (first: $0["first"] as? Int ?? 0, frames: max($0["frames"] as? Int ?? 1, 1), fps: Float($0["fps"] as? Double ?? 15)) }
            skins[name] = Skin(views: views, frames: frames, radius: Float(m["radius"] as? Double ?? 20), cardHeight: Float(m["cardHeight"] as? Double ?? 40), clips: clips,
                               colour: try array(try blob(m["colour"]), .rgba8Unorm_srgb), shape: try array(try blob(m["shape"]), .rgba8Unorm))
        }
        blit.endEncoding(); mips.commit(); mips.waitUntilCompleted(); memoryBytes = memory
        let sd = MTLSamplerDescriptor(); sd.minFilter = .linear; sd.magFilter = .linear; sd.mipFilter = .linear; sd.sAddressMode = .clampToEdge; sd.tAddressMode = .clampToEdge
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .less; dd.isDepthWriteEnabled = true
        guard let s = device.makeSamplerState(descriptor: sd), let ds = device.makeDepthStencilState(descriptor: dd) else { throw PackError(description: "skin states") }
        sampler = s; depthState = ds
        for _ in 0..<4 {
            guard let b = device.makeBuffer(length: capacity * MemoryLayout<SkinInstance>.stride, options: .storageModeShared) else { throw PackError(description: "skin instances") }
            rings.append(b)
        }
        library = try device.makeLibrary(source: skinShaderSource, options: nil)
        for name in order where skins[name] == nil { throw PackError(description: "skins file has no \(name)") }
    }

    private func pipeline(_ format: MTLPixelFormat) throws -> MTLRenderPipelineState {
        if let p = pipelines[format.rawValue] { return p }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: "s_vertex"); d.fragmentFunction = library.makeFunction(name: "s_fragment")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        let p = try device.makeRenderPipelineState(descriptor: d); pipelines[format.rawValue] = p; return p
    }

    var atmosphere = ActorLight(); var sunDirection = simd_normalize(SIMD3<Float>(-0.25, -0.15, 1))
    /// People, animals, cars and loose objects from the rules' list; bullet effects are left to the caller.
    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, forward: SIMD3<Float>, draws: [PGDraw], format: MTLPixelFormat, light: (SIMD3<Float>) -> SIMD2<Float>) {
        lastDrawn = 0; lastTriangles = 0
        guard !draws.isEmpty, let state = try? pipeline(format) else { return }
        var groups = [[SkinInstance]](repeating: [], count: order.count)
        let tints = personTints
        for d in draws {
            let g: Int, tint: SIMD4<Float>; var scale: Float = 1
            switch d.kind {
            case Int32(PG_HUMAN): g = 0; tint = tints[Int(min(max(d.variant, 0), 6))]; if d.variant == 5 { scale = 1.06 }; if d.variant == 6 { scale = 4.5 }      // 6: the boss
            case Int32(PG_ANIMAL): g = 1; let look = animalLooks[Int(min(max(d.variant, 0), 2))]; tint = look.1; scale = look.0
            case Int32(PG_CAR): g = 2; tint = d.variant == 0 ? SIMD4(1, 1, 1, 1) : SIMD4(0.45, 0.6, 1.0, 1)
            case Int32(PG_PROP): g = d.variant == 2 ? 4 : 3; tint = d.variant == 1 ? SIMD4(0.35, 0.45, 0.6, 1) : SIMD4(1, 1, 1, 1)
            default: continue
            }
            guard let skin = skins[order[g]] else { continue }
            let p = SIMD3<Float>(d.x, d.y, d.z); var flat = SIMD3<Float>(eye.x - p.x, eye.y - p.y, 0); let dist = simd_length(flat)
            if simd_dot(p - eye, forward) < -skin.radius * scale * 1.5 { continue }
            flat = dist > 1e-3 ? flat / dist : SIMD3(1, 0, 0)
            // the direction it is seen from, in the model's own frame, picks the baked view
            let yaw = d.yaw * .pi / 180, seen = atan2(flat.y, flat.x) - yaw
            var view = Int((seen / (2 * .pi) * Float(skin.views)).rounded()) % skin.views; if view < 0 { view += skin.views }
            var frame = 0
            if !skin.clips.isEmpty {
                let dead = d.clip == Int32(PG_CLIP_DEATH), still = dead || ((d.kind == Int32(PG_HUMAN)) && (d.clip == Int32(PG_CLIP_IDLE) || d.clip == Int32(PG_CLIP_AIM)))
                let ci = d.kind == Int32(PG_ANIMAL) ? (dead ? 0 : Int(min(max(d.clip, 0), 2))) : 0
                let c = skin.clips[min(ci, skin.clips.count - 1)]
                frame = c.first + (still ? 0 : Int(max(d.time, 0) * c.fps) % c.frames)
            }
            let right = simd_normalize(simd_cross(SIMD3<Float>(-flat.x, -flat.y, 0), SIMD3<Float>(0, 0, 1)))
            let dead = d.clip == Int32(PG_CLIP_DEATH) && (d.kind == Int32(PG_HUMAN) || d.kind == Int32(PG_ANIMAL))
            let lit = light(p)
            groups[g].append(SkinInstance(base: SIMD4(p, skin.radius * scale), right: SIMD4(right, dead ? 0.25 : skin.cardHeight * scale), toward: SIMD4(flat, yaw), tint: tint,
                                          shade: SIMD4(lit.x, lit.y, 0, Float(frame * skin.views + view))))
        }
        let buffer = rings[ring]; ring = (ring + 1) % rings.count
        let out = buffer.contents().bindMemory(to: SkinInstance.self, capacity: capacity); var used = 0
        enc.setRenderPipelineState(state); enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        enc.setFragmentSamplerState(sampler, index: 0); enc.setVertexBuffer(buffer, offset: 0, index: 1)
        for (g, list) in groups.enumerated() where !list.isEmpty {
            guard let skin = skins[order[g]] else { continue }
            let n = min(list.count, capacity - used); if n <= 0 { break }
            for k in 0..<n { out[used + k] = list[k] }
            var u = SkinUniforms(vp: vp, sun: SIMD4(sunDirection, 5), params: SIMD4(12, 0.9, 0.025, Float(used)), sunMul: atmosphere.sunMul, skyMul: atmosphere.skyMul, fog: atmosphere.fog, eye: atmosphere.eye)
            enc.setVertexBytes(&u, length: MemoryLayout<SkinUniforms>.stride, index: 3); enc.setFragmentBytes(&u, length: MemoryLayout<SkinUniforms>.stride, index: 3)
            enc.setFragmentTexture(skin.colour, index: 0); enc.setFragmentTexture(skin.shape, index: 1)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: n, baseInstance: used)
            used += n; lastDrawn += n; lastTriangles += 2 * n
        }
    }
}

let skinShaderSource = """
#include <metal_stdlib>
using namespace metal;
struct Inst { float4 base; float4 right; float4 toward; float4 tint; float4 shade; };
struct U { float4x4 vp; float4 sun; float4 params; float4 sunMul; float4 skyMul; float4 fog; float4 eye; };
struct VOut { float4 position [[position]]; float2 uv; float3 world; float3 toward; float radius; float yaw; float4 tint; float4 shade; };

constant float2 corner[6] = { float2(-1, 0), float2(1, 0), float2(1, 1), float2(-1, 0), float2(1, 1), float2(-1, 1) };

vertex VOut s_vertex(uint vid [[vertex_id]], uint iid [[instance_id]], const device Inst *inst [[buffer(1)]], constant U &u [[buffer(3)]]) {
    Inst I = inst[iid]; float2 c = corner[vid];
    float h = I.right.w;
    float3 up = float3(0, 0, 1);
    float3 w = I.base.xyz + I.right.xyz * (c.x * I.base.w) + up * (c.y * h);
    VOut o; o.position = u.vp * float4(w, 1.0); o.uv = float2((c.x + 1.0) * 0.5, 1.0 - c.y);
    o.world = w; o.toward = I.toward.xyz; o.radius = I.base.w; o.yaw = I.toward.w; o.tint = I.tint; o.shade = I.shade;
    return o;
}

struct FOut { float4 colour [[color(0)]]; float depth [[depth(any)]]; };

static float3 toSrgb(float3 c) { return select(1.055 * pow(c, float3(1.0 / 2.4)) - 0.055, c * 12.92, c <= 0.0031308); }

fragment FOut s_fragment(VOut i [[stage_in]], texture2d_array<float> colour [[texture(0)]], texture2d_array<float> shape [[texture(1)]], sampler s [[sampler(0)]], constant U &u [[buffer(3)]]) {
    uint slice = uint(i.shade.w + 0.5);
    float4 a = colour.sample(s, i.uv, slice);
    if (a.a < 0.5) discard_fragment();
    float4 sh = shape.sample(s, i.uv, slice);
    float3 nm = normalize(sh.xyz * 2.0 - 1.0);
    float cy = cos(i.yaw), sy = sin(i.yaw);
    float3 n = float3(cy * nm.x - sy * nm.y, sy * nm.x + cy * nm.y, nm.z);
    float3 albedo = a.rgb * i.tint.rgb;
    float sun = max(dot(n, u.sun.xyz), 0.0) * i.shade.x;
    float sky = (0.55 + 0.45 * n.z) * i.shade.y;
    float3 rad = albedo * (u.params.x * sun / M_PI_F * u.sunMul.rgb + (u.params.y * sky + u.params.z) * u.skyMul.rgb);
    float3 x = rad * u.sun.w;
    x = clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
    float3 p = i.world + i.toward * (i.radius - 2.0 * i.radius * sh.a);
    if (u.fog.w > 0.0) x = mix(x, u.fog.rgb, 1.0 - exp(-length(p - u.eye.xyz) * u.fog.w));
    float4 clip = u.vp * float4(p, 1.0);
    FOut o; o.colour = float4(toSrgb(x), 1.0); o.depth = clip.z / clip.w;
    return o;
}
"""
