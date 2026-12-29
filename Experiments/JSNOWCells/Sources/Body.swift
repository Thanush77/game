// SALTLINE: the player's car as one solid body (24 December 2026, evening).
// Until now the cloud's car was its pictures cut into pieces and set out in space by their depth: seen from a little higher, lower or further round than a picture was taken
// from, the pieces parted (the wing in shreds), and while it braked the sills and arches between the leaning body and the standing wheels were drawn out like rubber.
// Now it is the cloud's own model, the very triangles its pictures were taken of (playback/carmesh.py: outline and depth agree with the pictures to a fifth of a
// millimetre): the body with its wing, glass, mirrors and lamps moves as one rigid thing on its springs, the four wheels stand on the road, turn about their axles and steer.
// What it looks like comes from the pictures still: each point of the metal asks the pictures taken nearest to the camera's own direction what they saw there
//   rear    the two places' pictures from behind (NAME-c.astc, as the road was round the car there), where the camera is behind it
//   round   the two of the 72 pictures round it on either side of the camera
//   above   the two of 36 taken a metre higher, for what those did not see (the wing's upper side, the bonnet)
// and takes only what a picture truly saw: whether something stood before that point is settled by the depth of the same triangles from the picture's place, drawn once a picture
// ("map"). What none of them saw has a colour of its own at every corner, one for each of six directions, worked out beforehand from all the pictures.
// The car is drawn with four samples a pixel into a picture of its own (the tile's memory; only the finished picture is kept) and laid over the road.
//   -old-car-way   the car in pieces, as before
//   -car-high      with the pictures from above (off until its films have been looked at)
//   -car-live      with all of the second stage (the same; needs body2.json, body2.bin, e*.astc, i*.astc in the folder, which is read in place of body.*, d*, h*): the pictures from above, real rims that turn
//                  while the calipers stand, the sun's own image in the lacquer worked out for each frame (its pictures have been rid of theirs), discs that glow after hard braking, colours that change as much
//                  in every degree. -no-high, -no-glint: without these two
import Foundation
import Metal
import simd

final class CarBody {
    /// One picture of the car: the camera in the car's own axes (metres; x ahead, y left, z up), the part of its frame that is stored (pixels), the frame's size and half its view (tangents).
    struct Pic { let name: String; let deg: Float; let eye: SIMD3<Float>; let right: SIMD3<Float>; let up: SIMD3<Float>; let forward: SIMD3<Float>; let rect: SIMD4<Float>; let size: SIMD2<Float>; let tan: SIMD2<Float> }
    /// A map of depth from one picture's place, and which picture it is of.
    final class Map { let texture: MTLTexture; var name = ""; var used = 0; var part = SIMD2<Float>(1, 1); var texels: Float = 1; init(_ t: MTLTexture) { texture = t } }
    /// The front wheels' own angles (left, right; radians, + to the left): set by the game.
    static var steer = SIMD2<Float>(0, 0)
    /// How hot the brake discs are (front, rear; 1 is hot): set by the game.
    static var heat = SIMD2<Float>(0, 0)
    static let wanted: Bool = !LaunchArgs.all.contains("-old-car-way") && !LaunchArgs.all.contains("-playback-old-car") && !LaunchArgs.all.contains("-playback-stiff-car")
    static let live: Bool = !LaunchArgs.all.contains("-car-plain")          // (on since its films of 24 December, 17:02, were looked at; -car-plain: as in the films of 15:59)
    let second: Bool          // (the second stage's files are read)
    let corners: MTLBuffer, triangles: MTLBuffer, most: Int, wing: Int, slow: Int, fast: Int          // (triangle numbers in this order: all the rest, the wing, rims and calipers, the discs that stand for the rims of wheels that turn fast)
    let glint: Bool; let axles: [SIMD4<Float>], low: [Pic], high: [Pic]
    var highHeld: [String: MTLTexture] = [:], highAsked = false
    private(set) var round: [Map] = [], rear: [Map] = []; private var tick = 0
    private let colour: MTLRenderPipelineState, part: MTLRenderPipelineState, depth: MTLRenderPipelineState; let lay: MTLRenderPipelineState, slid: MTLRenderPipelineState; var slide: (SIMD4<Float>, SIMD4<Float>)? = nil
    let nearer: MTLDepthStencilState, asks: MTLSamplerState, plain: MTLSamplerState
    private var many: MTLTexture?, deep: MTLTexture?, marks: MTLTexture?; private(set) var picture: MTLTexture?
    /// tight: only the part of the frame the car fills is drawn and kept, not the whole frame four samples a pixel; from: where that part begins (even numbers: a pattern of two pixels stays where it was).
    var tight = false, from = SIMD2<UInt32>(0, 0)
    var share: Float = 1, box = MTLScissorRect(x: 0, y: 0, width: 1, height: 1), frames = 0, mapsDrawn = 0
    private let device: MTLDevice

    init?(device: MTLDevice, library: MTLLibrary, folder: URL, format: MTLPixelFormat, deepFormat: MTLPixelFormat) {
        let stage: String = CarBody.live && FileManager.default.fileExists(atPath: folder.appendingPathComponent("body2.json").path) ? "body2" : "body"; second = stage == "body2"
        guard let d = try? Data(contentsOf: folder.appendingPathComponent(stage + ".json")), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let bin = try? Data(contentsOf: folder.appendingPathComponent(stage + ".bin")),
              let nv = (j["corners"] as? NSNumber)?.intValue, let n0 = (j["most"] as? NSNumber)?.intValue, let n1 = (j["wing"] as? NSNumber)?.intValue, nv > 100, nv < 65536, n0 > 0, n1 > 0, let n2 = Optional((j["slow"] as? NSNumber)?.intValue ?? 0), let n3 = Optional((j["fast"] as? NSNumber)?.intValue ?? 0), bin.count == nv * 32 + (n0 + n1 + n2 + n3) * 2,
              let ax = j["axles"] as? [[NSNumber]], ax.count == 4, let lw = j["low"] as? [[String: Any]], let hg = j["high"] as? [[String: Any]] else { return nil }
        func three(_ a: Any?) -> SIMD3<Float>? { guard let n = a as? [NSNumber], n.count == 3 else { return nil }; return SIMD3<Float>(n[0].floatValue, n[1].floatValue, n[2].floatValue) }
        func pic(_ q: [String: Any]) -> Pic? {
            guard let name = q["name"] as? String, let dg = q["deg"] as? NSNumber, let e = three(q["eye"]), let r = three(q["right"]), let u = three(q["up"]), let f = three(q["forward"]), let c = q["rect"] as? [NSNumber], c.count == 4,
                  let s = q["size"] as? [NSNumber], s.count == 2, let t = q["tan"] as? [NSNumber], t.count == 2 else { return nil }
            return Pic(name: name, deg: dg.floatValue, eye: e, right: r, up: u, forward: f, rect: SIMD4<Float>(c[0].floatValue, c[1].floatValue, c[2].floatValue, c[3].floatValue), size: SIMD2<Float>(s[0].floatValue, s[1].floatValue), tan: SIMD2<Float>(t[0].floatValue, t[1].floatValue))
        }
        self.device = device; glint = ((j["clean"] as? NSNumber)?.intValue ?? 0) > 0 && !LaunchArgs.all.contains("-no-glint"); most = n0; wing = n1; slow = n2; fast = n3; axles = ax.map { SIMD4<Float>($0[0].floatValue, $0[1].floatValue, $0[2].floatValue, 0) }
        low = lw.compactMap(pic).sorted { $0.deg < $1.deg }; high = LaunchArgs.all.contains("-no-high") || !(CarBody.live || LaunchArgs.all.contains("-car-high")) ? [] : hg.compactMap(pic).sorted { $0.deg < $1.deg }
        let made: (MTLBuffer?, MTLBuffer?) = bin.withUnsafeBytes { (raw: UnsafeRawBufferPointer) -> (MTLBuffer?, MTLBuffer?) in
            guard let b = raw.baseAddress else { return (nil, nil) }
            return (device.makeBuffer(bytes: b, length: nv * 32, options: .storageModeShared), device.makeBuffer(bytes: b + nv * 32, length: (n0 + n1 + n2 + n3) * 2, options: .storageModeShared))
        }
        guard let v = made.0, let t = made.1, low.count >= 8 else { return nil }; corners = v; triangles = t
        // the maps: half the pictures' size; eight for those round the car, four (the body above, the wing below) for those behind it
        var w = 64, h = 64; for p in low + high { w = max(w, Int(p.rect.z) / 2 + 1); h = max(h, Int(p.rect.w) / 2 + 1) }
        func map(_ w: Int, _ h: Int) -> Map? {
            let m = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth16Unorm, width: w, height: h, mipmapped: false); m.usage = [.renderTarget, .shaderRead]; m.storageMode = .private
            return device.makeTexture(descriptor: m).map { Map($0) }
        }
        for _ in 0..<10 { if let m = map(w, h) { round.append(m) } }; for _ in 0..<4 { if let m = map(640, 1024) { rear.append(m) } }
        guard round.count == 10, rear.count == 4 else { return nil }
        do {
            let c = MTLRenderPipelineDescriptor(); c.vertexFunction = library.makeFunction(name: "bz_vert"); c.fragmentFunction = library.makeFunction(name: "bz_frag"); c.colorAttachments[0].pixelFormat = format; c.depthAttachmentPixelFormat = .depth32Float; c.rasterSampleCount = 4
            colour = try device.makeRenderPipelineState(descriptor: c); c.fragmentFunction = library.makeFunction(name: "bz_frag_part"); part = try device.makeRenderPipelineState(descriptor: c)
            let m = MTLRenderPipelineDescriptor(); m.vertexFunction = library.makeFunction(name: "bz_map"); m.depthAttachmentPixelFormat = .depth16Unorm; depth = try device.makeRenderPipelineState(descriptor: m)
            let l = MTLRenderPipelineDescriptor(); l.vertexFunction = library.makeFunction(name: "bz_full"); l.fragmentFunction = library.makeFunction(name: "bz_lay"); l.colorAttachments[0].pixelFormat = format; l.colorAttachments[1].pixelFormat = format; l.colorAttachments[1].writeMask = []; l.depthAttachmentPixelFormat = deepFormat
            if let a = l.colorAttachments[0] { a.isBlendingEnabled = true; a.sourceRGBBlendFactor = .one; a.destinationRGBBlendFactor = .oneMinusSourceAlpha; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one }
            lay = try device.makeRenderPipelineState(descriptor: l); l.fragmentFunction = library.makeFunction(name: "bz_slide"); slid = try device.makeRenderPipelineState(descriptor: l)
        } catch { NSLog("CELLS PLAYBACK solid car: %@", "\(error)"); return nil }
        let z = MTLDepthStencilDescriptor(); z.depthCompareFunction = .lessEqual; z.isDepthWriteEnabled = true
        let a = MTLSamplerDescriptor(); a.minFilter = .linear; a.magFilter = .linear; a.sAddressMode = .clampToEdge; a.tAddressMode = .clampToEdge; a.compareFunction = .lessEqual
        let b = MTLSamplerDescriptor(); b.minFilter = .linear; b.magFilter = .linear; b.sAddressMode = .clampToEdge; b.tAddressMode = .clampToEdge
        guard let zs = device.makeDepthStencilState(descriptor: z), let sa = device.makeSamplerState(descriptor: a), let sb = device.makeSamplerState(descriptor: b) else { return nil }
        nearer = zs; asks = sa; plain = sb
        NSLog("CELLS PLAYBACK solid car: %lld corners, %lld triangles, %lld and %lld pictures", Int64(nv), Int64((n0 + n1 + n2 + n3) / 3), Int64(low.count), Int64(high.count))
    }

    /// Where on the old screen a point of the car lies that is seen here now, as one even map of the screen (two rows of three numbers); nil when no such map comes within half a pixel for all of the car (the camera swings, the car turns).
    static func slides(from old: simd_float4x4, to new: simd_float4x4, _ W: Float, _ H: Float) -> (SIMD4<Float>, SIMD4<Float>)? {
        var a = matrix_identity_double3x3 * 0, bx = SIMD3<Double>(0, 0, 0), by = SIMD3<Double>(0, 0, 0), all: [(SIMD3<Double>, SIMD2<Double>)] = []
        for x: Float in [-1.95, 0.0, 2.2] { for y: Float in [-0.95, 0.95] { for z: Float in [0.05, 1.2] {
            let p = SIMD4<Float>(x, y, x == 0 ? z : min(z, 0.8), 1), n: SIMD4<Float> = new * p, o: SIMD4<Float> = old * p; if n.w < 8 || o.w < 8 { return nil }
            let q = SIMD3<Double>(Double((n.x / n.w * 0.5 + 0.5) * W), Double((0.5 - n.y / n.w * 0.5) * H), 1), t = SIMD2<Double>(Double((o.x / o.w * 0.5 + 0.5) * W), Double((0.5 - o.y / o.w * 0.5) * H)); all.append((q, t))
            a.columns.0 += q * q.x; a.columns.1 += q * q.y; a.columns.2 += q; bx += q * t.x; by += q * t.y
        } } }
        if abs(a.determinant) < 1 { return nil }; let i: simd_double3x3 = a.inverse, mx: SIMD3<Double> = i * bx, my: SIMD3<Double> = i * by
        for (q, t) in all where abs(simd_dot(mx, q) - t.x) > 0.5 || abs(simd_dot(my, q) - t.y) > 0.5 { return nil }
        return (SIMD4<Float>(Float(mx.x), Float(mx.y), Float(mx.z), 0), SIMD4<Float>(Float(my.x), Float(my.y), Float(my.z), 0))
    }
    var boxDrawn = MTLScissorRect(x: 0, y: 0, width: 1, height: 1)
    func isLike(_ t: MTLTexture) -> Bool { return picture != nil && picture!.width == t.width && picture!.height == t.height && picture!.pixelFormat == t.pixelFormat }
    private func room(_ target: MTLTexture) -> Bool {
        if let p = picture, p.width == target.width, p.height == target.height, p.pixelFormat == target.pixelFormat { return many != nil && deep != nil }
        func made(_ f: MTLPixelFormat, _ samples: Int, _ kept: Bool) -> MTLTexture? {
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: f, width: target.width, height: target.height, mipmapped: false); d.usage = kept ? [.renderTarget, .shaderRead] : .renderTarget; d.storageMode = kept ? .private : .memoryless
            if samples > 1 { d.textureType = .type2DMultisample; d.sampleCount = samples }; return device.makeTexture(descriptor: d)
        }
        marks = nil; picture = made(target.pixelFormat, 1, true); many = made(target.pixelFormat, 4, false); deep = made(.depth32Float, 4, false); return picture != nil && many != nil && deep != nil
    }
    private func marksRoom() -> MTLTexture? {          // (a number for each of a pixel's samples, in the tile only)
        if let m = marks { return m }; guard let p = picture else { return nil }; let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .stencil8, width: p.width, height: p.height, mipmapped: false); d.usage = .renderTarget; d.storageMode = .memoryless; d.textureType = .type2DMultisample; d.sampleCount = 4; marks = device.makeTexture(descriptor: d); return marks
    }
    /// Seven numbers of four that say how a point of the car is found in a picture: the camera (and the picture's share), across, down, ahead (and how wide a texel of the map is, a metre away),
    /// the map's part, the picture's scale, the place of the stored part in the whole frame.
    static func say(_ p: Pic, _ m: Map, share: Float, scale: SIMD2<Float>) -> [SIMD4<Float>] {
        let fx: Float = p.size.x * 0.5 / p.tan.x, fy: Float = p.size.y * 0.5 / p.tan.y
        let sx: Float = fx / p.rect.z, sy: Float = -fy / p.rect.w
        let cx: Float = (p.size.x * 0.5 - p.rect.x) / p.rect.z, cy: Float = (p.size.y * 0.5 - p.rect.y) / p.rect.w
        let tw = Float(m.texture.width), th = Float(m.texture.height)
        return [SIMD4<Float>(p.eye, share), SIMD4<Float>(p.right * sx, cx), SIMD4<Float>(p.up * sy, cy), SIMD4<Float>(p.forward, 1 / max(fx * m.texels, 1)),
                SIMD4<Float>(m.part.x, m.part.y, 1 / tw, 1 / th), SIMD4<Float>(scale.x, scale.y, 0, 0), SIMD4<Float>(p.rect.x / p.size.x, p.rect.y / p.size.y, p.rect.z / p.size.x, p.rect.w / p.size.y)]
    }
    /// The map of the car's depth from this picture's place: kept from before, or drawn now.
    func map(_ cb: MTLCommandBuffer, _ p: Pic, behind: Bool) -> Map? {
        let pool: [Map] = behind ? rear : round; tick += 1
        if let m = pool.first(where: { $0.name == p.name }) { m.used = tick; return m }
        guard let m = pool.min(by: { $0.used < $1.used }) else { return nil }; m.used = tick; m.name = p.name
        let across: Int = m.texture.width, down: Int = behind ? m.texture.height / 2 : m.texture.height
        let k: Float = min(0.5, min(Float(across) / p.rect.z, Float(down) / p.rect.w)); let w: Float = p.rect.z * k, h: Float = p.rect.w * k
        m.texels = k; m.part = SIMD2<Float>(w / Float(across), h / Float(m.texture.height))
        let rp = MTLRenderPassDescriptor(); rp.depthAttachment.texture = m.texture; rp.depthAttachment.loadAction = .clear; rp.depthAttachment.storeAction = .store; rp.depthAttachment.clearDepth = 1
        guard let enc = cb.makeRenderCommandEncoder(descriptor: rp) else { m.name = ""; return nil }
        enc.label = "car's depth"; enc.setRenderPipelineState(depth); enc.setDepthStencilState(nearer); enc.setCullMode(.none); enc.setVertexBuffer(corners, offset: 0, index: 0)
        var s: [SIMD4<Float>] = CarBody.say(p, m, share: 1, scale: SIMD2<Float>(1, 1)); enc.setVertexBytes(&s, length: s.count * 16, index: 1)
        enc.setViewport(MTLViewport(originX: 0, originY: 0, width: Double(w), height: Double(h), znear: 0, zfar: 1))
        enc.drawIndexedPrimitives(type: .triangle, indexCount: behind ? most : most + wing + slow, indexType: .uint16, indexBuffer: triangles, indexBufferOffset: 0)
        if behind {
            if slow > 0 { enc.drawIndexedPrimitives(type: .triangle, indexCount: slow, indexType: .uint16, indexBuffer: triangles, indexBufferOffset: (most + wing) * 2) }
            enc.setViewport(MTLViewport(originX: 0, originY: Double(down), width: Double(w), height: Double(h), znear: 0, zfar: 1))
            enc.drawIndexedPrimitives(type: .triangle, indexCount: wing, indexType: .uint16, indexBuffer: triangles, indexBufferOffset: most * 2)
        }
        enc.endEncoding(); mapsDrawn += 1; return m
    }
    /// The car into its own picture. says: the numbers of BZU; pictures: rear, rear, round, round, above, above; maps: the same.
    func draw(_ cb: MTLCommandBuffer, like target: MTLTexture, says: [SIMD4<Float>], pictures: [MTLTexture?], maps: [Map?], sunRoad: MTLTexture?, sunPart: MTLTexture?, mark: Bool = false, real: ((MTLRenderCommandEncoder, Bool) -> Void)? = nil) -> Bool {
        guard room(target) else { return false }
        let rp = MTLRenderPassDescriptor(); rp.colorAttachments[0].texture = many; rp.colorAttachments[0].resolveTexture = picture; rp.colorAttachments[0].loadAction = .clear; rp.colorAttachments[0].storeAction = .multisampleResolve
        rp.colorAttachments[0].clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0)
        rp.depthAttachment.texture = deep; rp.depthAttachment.loadAction = .clear; rp.depthAttachment.storeAction = .dontCare; rp.depthAttachment.clearDepth = 1
        var withMarks = false; if mark, let m = marksRoom() { rp.stencilAttachment.texture = m; rp.stencilAttachment.loadAction = .clear; rp.stencilAttachment.storeAction = .dontCare; rp.stencilAttachment.clearStencil = 0; withMarks = true }
        let x0: Int = tight ? box.x / 2 * 2 : 0, y0: Int = tight ? box.y / 2 * 2 : 0; from = SIMD2<UInt32>(UInt32(x0), UInt32(y0)); if tight { rp.renderTargetWidth = box.x - x0 + box.width; rp.renderTargetHeight = box.y - y0 + box.height }
        PassClock.mark(cb, rp, "the car"); guard let enc = cb.makeRenderCommandEncoder(descriptor: rp) else { return false }
        enc.setViewport(MTLViewport(originX: -Double(x0), originY: -Double(y0), width: Double(target.width), height: Double(target.height), znear: 0, zfar: 1))
        enc.label = "car"; if real == nil { enc.setRenderPipelineState(colour) }; enc.setDepthStencilState(nearer); enc.setCullMode(.none); enc.setScissorRect(MTLScissorRect(x: box.x - x0, y: box.y - y0, width: box.width, height: box.height)); enc.setVertexBuffer(corners, offset: 0, index: 0)
        if let r = real { r(enc, withMarks); enc.endEncoding(); frames += 1; return true }          // (Real.swift draws all of it)
        var s = says; enc.setVertexBytes(&s, length: s.count * 16, index: 1); enc.setFragmentBytes(&s, length: s.count * 16, index: 1)
        for k in 0..<6 { enc.setFragmentTexture(pictures[k] ?? sunPart, index: k); enc.setFragmentTexture((maps[k] ?? round[0]).texture, index: 6 + k) }
        enc.setFragmentTexture(sunRoad, index: 12); enc.setFragmentTexture(sunPart, index: 13); enc.setFragmentSamplerState(plain, index: 0); enc.setFragmentSamplerState(asks, index: 1)
        enc.drawIndexedPrimitives(type: .triangle, indexCount: most + wing, indexType: .uint16, indexBuffer: triangles, indexBufferOffset: 0)
        // the rims themselves while the wheels turn slowly, their smeared discs when they turn fast; in between some samples of a pixel show the one, the others the other
        let quick: Float = says[10].w; let of: [(Int, Int, Float)] = [(slow, most + wing, 1 - quick), (fast, most + wing + slow, quick)]
        for (k, q) in of.enumerated() where q.0 > 0 && q.2 > 0.01 {
            var much = SIMD4<Float>(quick, Float(k), 0, 0); enc.setRenderPipelineState(q.2 > 0.99 ? colour : part); enc.setFragmentBytes(&much, length: 16, index: 2)
            enc.drawIndexedPrimitives(type: .triangle, indexCount: q.0, indexType: .uint16, indexBuffer: triangles, indexBufferOffset: q.1 * 2)
        }
        enc.endEncoding(); frames += 1; return true
    }

    /// (compiled together with Playback.source: PBA, PZU, pz_light and pz_shown are its)
    static let source = """
    // ---- The car as one solid body (Body.swift)
    struct BZC { packed_short4 at; packed_char4 n; uchar tint[20]; };          // a corner: a tenth of a millimetre, which part (0 body, 1 wing, 2 3 mirrors, 4 5 what holds the wheels; front left, front right, rear left, rear right: 8 to 11 tyres, 12 to 15 their faces as one disc, 16 to 19 rims and brake discs, 20 to 23 calipers); its normal, w: how much of a mirror it is (0 to 100; -100 a brake disc); six colours
    struct BZS { float4 eye; float4 right; float4 up; float4 forward; float4 map; float4 pic; float4 full; };
    struct BZU { float4x4 body; float4x4 frame; float4 eye; float4 roll; float4 spin; float4 steer; float4 lamp; float4 sun; float4 heat; float4 axle[4]; BZS s[6]; float4 off[12]; PZU z[3]; };          // eye: the camera in the car's axes, the direction it looks from in sixths; roll: the treads' turn and blur (left, right); sun: toward the sun, w: how strong its image is; heat: the brake discs in front, behind; spin: the wheels' turn left, right, in a frame, how far the discs stand for the rims; off: where a part lies in the two rear pictures
    struct BZV { float4 position [[position]]; float3 loc [[center_perspective]]; float3 at [[centroid_perspective]]; float3 tint [[centroid_perspective]]; float4 n [[center_perspective]]; int part [[flat]]; };
    vertex BZV bz_vert(uint vid [[vertex_id]], const device BZC *c [[buffer(0)]], constant BZU &u [[buffer(1)]]) {
        const device BZC &q = c[vid]; float3 at = float3(float(q.at.x), float(q.at.y), float(q.at.z)) * 1e-4; int k = int(q.at.w); BZV r; r.loc = at; r.at = at; r.part = k; r.n = float4(float(q.n.x) / 127.0, float(q.n.y) / 127.0, float(q.n.z) / 127.0, float(q.n.w) / 100.0);
        int wheel = k >= 8 ? (k & 3) : -1;
        if (k >= 16 && k < 20) { float2 m = u.axle[wheel].xz, d = at.xz - m; float a = at.y > 0.0 ? u.spin.x : u.spin.y, c2 = cos(a), s2 = sin(a); at.xz = m + float2(d.x * c2 + d.y * s2, d.y * c2 - d.x * s2); }          // (a rim turned about its axle: the metal turns, its colour goes with it)
        if (wheel == 0 || wheel == 1) { float2 cs = wheel == 0 ? u.steer.xy : u.steer.zw, m = u.axle[wheel].xy, d = at.xy - m; at.xy = m + float2(d.x * cs.x - d.y * cs.y, d.x * cs.y + d.y * cs.x); }
        r.position = k >= 4 ? u.frame * float4(at, 1.0) : u.body * float4(at, 1.0); r.position.z = r.position.w - 12.0;          // (rigid: every corner of the body by one matrix, every corner of a wheel by another)
        float s = u.eye.w; int a = int(s) % 6, b = (a + 1) % 6; float t = s - floor(s);
        r.tint = mix(float3(float(q.tint[a * 3]), float(q.tint[a * 3 + 1]), float(q.tint[a * 3 + 2])), float3(float(q.tint[b * 3]), float(q.tint[b * 3 + 1]), float(q.tint[b * 3 + 2])), t) / 255.0; return r;
    }
    struct BZM { float4 position [[position]]; };
    constant float BZ_NEAR = 0.8333333, BZ_ALL = 0.7708333;          // (a map holds 1 / 1.2 m less 1 / depth, over what that is at 16 m)
    vertex BZM bz_map(uint vid [[vertex_id]], const device BZC *c [[buffer(0)]], constant BZS &s [[buffer(1)]]) {
        const device BZC &q = c[vid]; float3 d = float3(float(q.at.x), float(q.at.y), float(q.at.z)) * 1e-4 - s.eye.xyz; float z = dot(d, s.forward.xyz), x = dot(d, s.right.xyz) + s.right.w * z, y = dot(d, s.up.xyz) + s.up.w * z;
        BZM r; r.position = float4(2.0 * x - z, z - 2.0 * y, (z * BZ_NEAR - 1.0) / BZ_ALL, z); return r;
    }
    static inline float2 bz_uv(float3 at, constant BZS &s) { float3 d = at - s.eye.xyz; float z = dot(d, s.forward.xyz); return float2(dot(d, s.right.xyz), dot(d, s.up.xyz)) / z + float2(s.right.w, s.up.w); }
    /// How well this picture saw the point: 0 not at all (something stood before it, or it lies turned away), 1 as well as the camera sees it now.
    static inline float bz_sees(float3 at, float3 n, float now, bool below, constant BZS &s, depth2d<float> map, sampler asks, thread float2 &uv) {
        float3 d = at - s.eye.xyz; float z = dot(d, s.forward.xyz); uv = float2(0.0); if (z < 1.3) return 0.0;
        uv = float2(dot(d, s.right.xyz), dot(d, s.up.xyz)) / z + float2(s.right.w, s.up.w); if (min(uv.x, uv.y) < 0.0 || max(uv.x, uv.y) > 1.0) return 0.0;
        float c = -dot(d, n) / length(d), g = smoothstep(0.0, 0.03, c) * smoothstep(0.2, 0.5, c / max(now, 0.02)); if (g < 0.002) return 0.0;
        float steep = sqrt(max(0.0, 1.0 - c * c)) / max(c, 0.08), spare = min(0.010 + 0.9 * s.forward.w * z * steep, 0.09), far = (BZ_NEAR - 1.0 / (z - spare)) / BZ_ALL;
        float2 m = uv * s.map.xy + float2(0.0, below ? 0.5 : 0.0), o = 0.75 * s.map.zw;
        float v = min(min(map.sample_compare(asks, m - o, far, level(0.0)), map.sample_compare(asks, m + o, far, level(0.0))), min(map.sample_compare(asks, m + float2(o.x, -o.y), far, level(0.0)), map.sample_compare(asks, m + float2(-o.x, o.y), far, level(0.0))));
        return v * g;
    }
    /// The car in and out of the shade: as pz_sun.
    static inline half3 bz_sun(half3 c, float3 at, float3 n, bool rear, float2 whole, constant PZU &z, texture2d<half> road, texture2d<half> part, sampler s) {
        if (z.on.x < 0.5) return c;
        float4 p = float4(at, 1.0); half now = road.sample(s, float2(dot(z.nowU, p), dot(z.nowV, p)), level(0.0)).r, was = road.sample(s, float2(dot(z.wasU, p), dot(z.wasV, p)), level(0.0)).r; if (abs(now - was) < 0.012h) return c;
        half sun = rear && z.on.y > 0.5 ? part.sample(s, (whole - z.crop.xy) * z.crop.zw, level(0.0)).r : 0.7h * half(smoothstep(0.0, 0.5, dot(n, z.on2.xyz)));
        half3 S = min(sun * half3(1.06h, 1.0h, 0.93h), 0.97h); half a = 0.9h + 0.1h * now, b = 0.9h + 0.1h * was;
        return pz_shown(pz_light(c) * pow(((1.0h - S) * a + S * now) / max((1.0h - S) * b + S * was, 0.02h), half3(0.8h)));
    }
    struct BZO { half4 colour [[color(0)]]; };
    static inline half4 bz_look(BZV in, constant BZU &u, array<texture2d<half>, 6> pic, array<depth2d<float>, 6> map, texture2d<half> road, texture2d<half> part, sampler s, sampler asks) {
        float3 at = in.at, e = u.eye.xyz - at, n = cross(dfdx(in.loc), dfdy(in.loc)); float size = length(n), far = length(e); n = size > 1e-12 ? n / size : e / far; if (dot(n, e) < 0.0) n = -n;
        float now = dot(n, e) / far; int k = in.part; half3 c = half3(0.0h); float w = 0.0; float3 look = at; float2 hub = float2(0.0); float r = 1.0; int taps = 1; float each = 0.0, turn = 0.0; bool face = false;
        if (k >= 8) {          // a wheel: its face is the picture turned about the axle and smeared as the eye sees it; its tread rolls on by what is left over whole blocks
            float4 a = u.axle[k & 3]; hub = float2(at.x - a.x, at.z - a.z); r = length(hub); face = (k >= 12 && k < 16) || (k < 12 && r < 0.276 && abs(at.y) > 0.93 && u.spin.z > 0.0);
            if (k < 12 && r > 0.335 && !face) { float2 t = in.at.y > 0.0 ? u.roll.xy : u.roll.zw; turn = -t.x; if (t.y > 0.08) { taps = 3; each = t.y * 0.0419; } }
        }
        for (int i = 0; i < taps; i++) {
            if (turn != 0.0 || taps > 1) { float q = turn + (float(i) - float(taps / 2)) * each, cq = cos(q), sq = sin(q); look = at + float3(hub.x * cq - hub.y * sq - hub.x, 0.0, hub.y * cq + hub.x * sq - hub.y); }
            for (int j = 0; j < 2; j++) {          // the pictures from behind, as the road was round the car there
                float share = u.s[j].eye.w; if (share < 0.002) continue; if (k > 11) continue; float2 off = j == 0 ? u.off[k].xy : u.off[k].zw; if (off.x < -8.0) continue; float2 uv;
                float v = bz_sees(look, n, now, k == 1, u.s[j], map[j], asks, uv); if (v <= 0.0) continue;
                half4 q = pic[j].sample(s, uv * u.s[j].pic.xy + off, level(0.0)); v *= share * float(smoothstep(0.16h, 0.8h, q.a)); if (v <= 0.0) continue;
                c += half(v) * bz_sun(q.rgb, at, n, true, u.s[j].full.xy + uv * u.s[j].full.zw, u.z[j], road, part, s); w += v;
            }
        }
        c /= half(taps); w /= float(taps);
        half3 d = half3(0.0h); float dw = 0.0;
        if (!face) {
            for (int j = 2; j < 4; j++) {          // the two on either side of the camera
                float share = u.s[j].eye.w * mix(1.0, 1.0 - smoothstep(0.1, 0.4, w), u.lamp.w); if (share < 0.002) continue; float2 uv; float v = bz_sees(at, n, now, false, u.s[j], map[j], asks, uv); if (v <= 0.0) continue;          // (straight behind they only fill in)
                half4 q = pic[j].sample(s, uv, level(0.0)); v *= share * float(smoothstep(0.16h, 0.8h, q.a)); d += half(v) * q.rgb; dw += v;
            }
            float left = 1.0 - smoothstep(0.1, 0.4, w + dw);
            for (int j = 4; j < 6; j++) {          // what those did not see: from above
                float share = u.s[j].eye.w * max(left, u.lamp.z); if (share < 0.002) continue; float2 uv; float v = bz_sees(at, n, now, false, u.s[j], map[j], asks, uv); if (v <= 0.0) continue;
                half4 q = pic[j].sample(s, uv, level(0.0)); v *= share * float(smoothstep(0.16h, 0.8h, q.a)); d += half(v) * q.rgb; dw += v;
            }
        } else {
            // (the caliper does not turn: a place of the picture that shows it is read two spokes further on, where the same spoke stands before the disc, and the caliper is seen between the spokes where it is)
            float middle = in.at.y > 0.0 ? u.spin.x : u.spin.y, wide = min(u.spin.z, 1.2566); int m = wide > 0.3 && k >= 12 ? 17 : (wide > 0.04 ? 9 : 1); float2 brake = (k & 2) != 0 ? float2(0.7193, 0.6947) : float2(-0.7826, 0.6225);
            for (int j = 2; j < 4; j++) {
                float share = u.s[j].eye.w; if (share < 0.002) continue; half4 sum = half4(0.0h);
                for (int i = 0; i < m; i++) {
                    float q = middle + (m > 1 ? (float(i) / float(m - 1) - 0.5) * wide : 0.0), cq = cos(q), sq = sin(q); float2 f = float2(hub.x * cq - hub.y * sq, hub.y * cq + hub.x * sq);
                    if (k >= 12 && r > 0.105 && dot(f, brake) > 0.62 * r) f = float2(-0.809017 * f.x - 0.587785 * f.y, 0.587785 * f.x - 0.809017 * f.y);
                    float3 p = float3(at.x - hub.x + f.x, at.y, at.z - hub.y + f.y); half4 g = pic[j].sample(s, bz_uv(p, u.s[j]), level(0.0)); sum += half4(g.rgb * g.a, g.a);
                }
                if (sum.a > 0.5h) { d += half(share) * sum.rgb / sum.a; dw += share; }
            }
            float3 to = at - u.eye.xyz; float deep = ((at.y > 0.0 ? 0.915 : -0.915) - at.y) / to.y; float2 q2 = hub + to.xz * deep; float r2 = length(q2);
            float red = smoothstep(0.108, 0.140, r2) * (1.0 - smoothstep(0.200, 0.228, r2)) * smoothstep(0.62, 0.80, dot(q2, brake) / max(r2, 0.01)); d = mix(d, half3(0.17h, 0.016h, 0.012h) * half(max(dw, 0.001)), half(k >= 12 ? 0.42 * red : 0.0)); if (dw <= 0.0 && k >= 12) dw = red > 0.0 ? 0.001 : 0.0;
        }
        d += half(0.002) * half3(in.tint); dw += 0.002; d /= half(dw);
        c = (c + half(dw) * bz_sun(d, at, n, false, float2(0.0), u.z[2], road, part, s)) / half(w + dw);
        if (in.n.w < -0.5 || face) {          // a brake disc glows when it has been used hard: dull red, then orange; through the spokes of a wheel that turns fast half of it is seen
            float h = clamp(((k & 2) != 0 ? u.heat.y : u.heat.x) * 1.35 - 0.6, 0.0, 1.0); if (h > 0.0 && k >= 12) { float ring = smoothstep(0.110, 0.135, r) * (1.0 - smoothstep(0.195, 0.222, r)) * (face ? 0.13 : 0.30); c += half3(0.95h, 0.05h + 0.30h * half(h), 0.03h * half(h)) * half(h * ring); }
        }
        if (u.sun.w > 0.0 && in.n.w > 0.05) {          // the sun's own image in the lacquer and the glass, where it stands for this camera: as sharp as the curve of the metal allows, with its glow
            float3 m = normalize(in.n.xyz), v = e / far; if (dot(m, v) < 0.0) m = -m; float up = dot(m, u.sun.xyz);
            if (up > 0.0) {
                float a = 2.0 - 2.0 * dot(m, normalize(v + u.sun.xyz));          // (the square of the angle between the metal's own direction and the one that would mirror the sun straight into the eye)
                if (a < 0.12) {
                    float3 nx = dfdx(in.n.xyz), ny = dfdy(in.n.xyz); float s2 = 2.2e-4 + min(0.35 * (dot(nx, nx) + dot(ny, ny)), 0.02);
                    float shine = 40.0 * (2.2e-4 / s2) * exp(-a / s2) + 0.75 * exp(-a / max(0.0030, s2)) + 0.32 * exp(-a / 0.024); constant PZU &z = u.z[2]; float4 p = float4(at, 1.0);
                    if (z.on.x > 0.5) shine *= float(road.sample(s, float2(dot(z.nowU, p), dot(z.nowV, p)), level(0.0)).r);
                    half3 g = half3(min(float3(1.0, 0.97, 0.90) * shine * in.n.w * u.sun.w * smoothstep(0.0, 0.12, up), 1.0)); c = 1.0h - (1.0h - min(c, 1.0h)) * (1.0h - g);
                }
            }
        }
        if (at.x < -1.36 && c.r > 0.25h && k < 4) {          // the tail lamps, as in pk_frag
            float3 g = float3(c); float red = smoothstep(1.6, 2.4, g.r / (max(g.g, g.b) + 0.024)) * smoothstep(0.27, 0.5, g.r); float side = abs(at.y), z = at.z, lamp = 0.0, on = u.lamp.x;
            if (side > 0.27 && side < 0.75 && ((z > 0.86 && z < 0.975) || (z > 1.10 && z < 1.19 && at.x < -1.7))) lamp = red; else if (side < 0.07 && z > 0.14 && z < 0.23 && at.x < -1.78) { lamp = red; on = u.lamp.y; }
            float3 lit = g * (0.62 + 1.5 * on) + float3(0.24, 0.15, 0.12) * on * smoothstep(0.59, 0.9, g.r); c = half3(mix(g, min(lit, 1.0), lamp));
        }
        return half4(c, 1.0h);
    }
    fragment BZO bz_frag(BZV in [[stage_in]], constant BZU &u [[buffer(1)]], array<texture2d<half>, 6> pic [[texture(0)]], array<depth2d<float>, 6> map [[texture(6)]], texture2d<half> road [[texture(12)]], texture2d<half> part [[texture(13)]], sampler s [[sampler(0)]], sampler asks [[sampler(1)]]) {
        BZO o; o.colour = bz_look(in, u, pic, map, road, part, s, asks); return o; }
    // between a wheel that turns slowly (its rim, much.y 0) and one that turns fast (its disc, 1): each has its share of a pixel's samples, another choice of them from pixel to pixel
    struct BZP { half4 colour [[color(0)]]; uint which [[sample_mask]]; };
    fragment BZP bz_frag_part(BZV in [[stage_in]], constant BZU &u [[buffer(1)]], constant float4 &much [[buffer(2)]], array<texture2d<half>, 6> pic [[texture(0)]], array<depth2d<float>, 6> map [[texture(6)]], texture2d<half> road [[texture(12)]], texture2d<half> part [[texture(13)]], sampler s [[sampler(0)]], sampler asks [[sampler(1)]]) {
        uint2 q = uint2(in.position.xy) & 1; uint n = uint(clamp(much.x * 4.0 + 0.25 * float((q.x * 2 + q.y * 3) & 3), 0.0, 4.0)), turn = (q.x + q.y * 2) & 3, mask = (1u << n) - 1u; mask = ((mask << turn) | (mask >> (4 - turn))) & 15u;
        BZP o; o.colour = bz_look(in, u, pic, map, road, part, s, asks); o.which = much.y > 0.5 ? mask : (~mask & 15u); return o; }
    // the finished picture of the car over the road
    vertex BZM bz_full(uint v [[vertex_id]]) { BZM r; r.position = float4(v == 1 ? 3.0 : -1.0, v == 2 ? 3.0 : -1.0, 0.1, 1.0); return r; }
    fragment BZO bz_lay(BZM in [[stage_in]], constant uint4 &from [[buffer(0)]], texture2d<half> car [[texture(0)]]) { const uint2 p = uint2(in.position.xy) - from.xy; half4 c = car.read(p);          // (from: where the car's picture begins on the screen)
        if (c.a + c.r + c.g + c.b < 0.004h) discard_fragment();
        // (from.z: thousandths of the fine contrast that a smaller frame loses to the screen, given back inside the car, never at its outline)
        if (from.z > 0u && c.a > 0.99h && all(p > uint2(0u))) { const half4 a = car.read(p - uint2(0u, 1u)), b = car.read(p - uint2(1u, 0u)), g = car.read(p + uint2(1u, 0u)), k = car.read(p + uint2(0u, 1u)); if (min(min(a.a, b.a), min(g.a, k.a)) > 0.99h) c.rgb = clamp(c.rgb + (c.rgb - (a.rgb + b.rgb + g.rgb + k.rgb) * 0.25h) * half(float(from.z) * 0.001), 0.0h, 1.0h); }
        BZO o; o.colour = c; return o; }
    // (the car's picture of the frame before, shifted: m: where a pixel of now was then; the part of the screen it filled; where the picture begins. By Catmull and Rom's curve, so that it stays as sharp as it was)
    fragment BZO bz_slide(BZM in [[stage_in]], constant float4 *m [[buffer(0)]], texture2d<half> car [[texture(0)]], sampler s [[sampler(0)]]) {
        const float3 at = float3(in.position.xy, 1.0); const float2 p = float2(dot(m[0].xyz, at), dot(m[1].xyz, at)); if (any(p < m[2].xy + 1.0) || any(p > m[2].zw - 1.0)) discard_fragment();
        const float2 q = p - m[3].xy, z = floor(q - 0.5) + 0.5, f = q - z, w0 = f * (-0.5 + f * (1.0 - 0.5 * f)), w1 = 1.0 + f * f * (-2.5 + 1.5 * f), w2 = f * (0.5 + f * (2.0 - 1.5 * f)), w3 = f * f * (-0.5 + 0.5 * f), both = w1 + w2, c0 = z + w2 / both, one = m[3].zw;
        const float a = both.x * w0.y, b = w0.x * both.y, e = both.x * both.y, g = w3.x * both.y, k = both.x * w3.y;
        const half4 A = car.sample(s, float2(c0.x, z.y - 1.0) * one, level(0.0)), B = car.sample(s, float2(z.x - 1.0, c0.y) * one, level(0.0)), E = car.sample(s, c0 * one, level(0.0)), G = car.sample(s, float2(z.x + 2.0, c0.y) * one, level(0.0)), K = car.sample(s, float2(c0.x, z.y + 2.0) * one, level(0.0));
        half4 c = clamp((A * half(a) + B * half(b) + E * half(e) + G * half(g) + K * half(k)) / half(a + b + e + g + k), 0.0h, 1.0h); if (m[0].w > 0.001 && min(min(min(A.a, B.a), min(G.a, K.a)), c.a) > 0.99h) c.rgb = clamp(c.rgb + (E.rgb - (A.rgb + B.rgb + G.rgb + K.rgb) * 0.25h) * half(m[0].w) * 0.7h, 0.0h, 1.0h);
        if (c.a + c.r + c.g + c.b < 0.004h) discard_fragment(); BZO o; o.colour = c; return o; }
    """
}

extension Playback {
    /// The rear pictures' maps need the part of the frame the car fills there, and where each part of it lies in the picture of all surfaces (NAME.m, "off").
    private func rearPic(_ c: CarView) -> CarBody.Pic {
        let ck: Float = cos(c.yaw), sk: Float = sin(c.yaw); func own(_ v: SIMD3<Float>) -> SIMD3<Float> { return SIMD3<Float>(v.x * ck + v.y * sk, v.y * ck - v.x * sk, v.z) }
        let e: SIMD3<Float> = own(c.view.pos - c.car), r: SIMD3<Float> = own(c.view.right), u: SIMD3<Float> = own(c.view.up), f: SIMD3<Float> = own(c.view.forward)
        let W = Float(size.0), H = Float(size.1); var lo = SIMD2<Float>(1e9, 1e9), hi = SIMD2<Float>(-1e9, -1e9)
        for x: Float in [-1.95, 2.32] { for y: Float in [-1.13, 1.13] { for z: Float in [0, 1.26] {
            let d: SIMD3<Float> = SIMD3<Float>(x, y, z) - e; let far: Float = max(simd_dot(d, f), 0.5)
            let p = SIMD2<Float>((0.5 + 0.5 * simd_dot(d, r) / far / tanH) * W, (0.5 - 0.5 * simd_dot(d, u) / far / tanV) * H); lo = simd_min(lo, p); hi = simd_max(hi, p)
        } } }
        let x0: Float = floor(lo.x) - 8, y0: Float = floor(lo.y) - 8
        return CarBody.Pic(name: c.view.name, deg: 0, eye: e, right: r, up: u, forward: f, rect: SIMD4<Float>(x0, y0, ceil(hi.x) + 8 - x0, ceil(hi.y) + 8 - y0), size: SIMD2<Float>(W, H), tan: SIMD2<Float>(tanH, tanV))
    }
    private func askHigh(_ b: CarBody) {
        guard !b.highAsked, let f = ringFolder else { return }; b.highAsked = true
        for p in b.high + (b.second ? b.low : []) {
            queue.addOperation { [weak self] in
                guard let me = self, let t = me.picture(f.appendingPathComponent(p.name + ".astc")) else { return }
                me.announce(Held(picture: t, behind: t, pieces: b.corners, file: nil, parts: [], starts: [], front: 0, back: 0, bytes: t.allocatedSize)); me.lock.lock(); b.highHeld[p.name] = t; me.lock.unlock()
            }
        }
    }
    /// Before the frame's own pass: the car into its picture. false: the old way draws it.
    func solidCar(_ cb: MTLCommandBuffer, like target: MTLTexture, vp: simd_float4x4, now: (SIMD3<Float>, Float, Float, Float), hold: Bool = false) -> Bool {
        guard let b = solid, !liveCar else { return false }; b.slide = nil
        let c: Float = cos(now.1), n: Float = sin(now.1); let to: SIMD3<Float> = lastPlace - now.0; let eye = SIMD3<Float>(to.x * c + to.y * n, to.y * c - to.x * n, to.z)
        var d: Float = atan2(-eye.y, -eye.x) * 180 / Float.pi; if d < 0 { d += 360 }; let off: Float = min(d, 360 - d)
        func soft(_ x: Float) -> Float { let q: Float = max(0, min(1, x)); return q * q * (3 - 2 * q) }
        /// Of pictures all the way round the two on either side of the camera, and how far it is from the one to the other.
        func beside(_ l: [CarBody.Pic]) -> (Int, Int, Float)? {
            if l.count < 2 { return nil }; var a: Int = l.count - 1; for (k, p) in l.enumerated() where p.deg <= d { a = k }
            let e: Int = (a + 1) % l.count; var gap: Float = l[e].deg - l[a].deg; if gap <= 0 { gap += 360 }; var into: Float = d - l[a].deg; if into < 0 { into += 360 }; return (a, e, b.second ? max(0, min(1, into / gap)) : soft(into / gap))          // (evenly: the paint changes as much in every degree)
        }
        var pictures = [MTLTexture?](repeating: nil, count: 6), maps = [CarBody.Map?](repeating: nil, count: 6), says = [[SIMD4<Float>]](repeating: [SIMD4<Float>](repeating: SIMD4<Float>(0, 0, 0, 0), count: 7), count: 6)
        var offs = [SIMD4<Float>](repeating: SIMD4<Float>(-9, -9, -9, -9), count: 12), suns = [PZU](), first: CarView? = nil
        // from behind: the two places' pictures, all of it to 6 degrees, nothing from 16 on
        lock.lock(); var two: [(CarView, Held)] = []; if let (x, y, _) = carPair, let hx = held[cars[x].view.name], let hy = held[cars[y].view.name], hx.mesh != nil, hy.mesh != nil { two = [(cars[x], hx), (cars[y], hy)] }
        let there: Bool = turns.count >= 8 && turns.allSatisfy { ringHeld[$0.c.view.name] != nil } && (!b.second || b.low.allSatisfy { b.highHeld[$0.name] != nil }); lock.unlock()
        RealCar.cloud = Playback.cloud(now.0.x, now.0.y, Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 3600))); let around = real?.around(now.0); let live: Bool = around != nil          // (lit live, none of the pictures is asked: Real.swift)
        if b.second && !there && !live { askHigh(b) }
        if two.isEmpty && !there && !live { return false }
        let rear: Float = two.isEmpty && !(live && carPair != nil) ? 0 : (there ? 1 - soft((off - 6) / 10) : 1); let mix: Float = carPair?.2 ?? 0; let empty = sunOf(nil, now, rear: false)
        for k in 0..<2 {
            guard !live, two.count == 2, let m = two[k].1.mesh else { suns.append(empty); continue }; let share: Float = rear * (k == 0 ? 1 - mix : mix); suns.append(sunOf(two[k].0, now, rear: true)); if share < 0.002 { continue }
            let p = rearPic(two[k].0); guard let map = b.map(cb, p, behind: true) else { return false }; maps[k] = map; pictures[k] = two[k].1.picture; first = first ?? two[k].0
            says[k] = CarBody.say(p, map, share: share, scale: SIMD2<Float>(p.rect.z * m.one.x, p.rect.w * m.one.y))
            for part in 0..<12 {
                guard let o = m.offs[part] else { continue }; let at = SIMD2<Float>((p.rect.x + o.x) * m.one.x, (p.rect.y + o.y) * m.one.y)
                if k == 0 { offs[part].x = at.x; offs[part].y = at.y } else { offs[part].z = at.x; offs[part].w = at.y }
            }
        }
        // round it, and from above
        let fill: Float = 0.02, side: Float = max(fill, 1 - rear)
        if there && !live {
            askHigh(b)
            for (group, list) in [b.low, b.high].enumerated() {
                guard let (x, y, t) = beside(list) else { continue }
                for (k, i) in [x, y].enumerated() {
                    let p: CarBody.Pic = list[i], share: Float = side * (k == 0 ? 1 - t : t); if share < 0.002 { continue }
                    lock.lock(); let tex: MTLTexture? = group == 0 && !b.second ? ringHeld[p.name]?.picture : b.highHeld[p.name]; lock.unlock()
                    guard let q = tex, let map = b.map(cb, p, behind: false) else { continue }; let at: Int = 2 + group * 2 + k
                    pictures[at] = q; maps[at] = map; says[at] = CarBody.say(p, map, share: share, scale: SIMD2<Float>(1, 1))
                }
            }
            if first == nil { first = turns[0].c }
        }
        if first == nil { first = turns.first?.c ?? two.first?.0 }
        suns.append(live ? sunOf(nil, now, rear: false, live: true) : (first != nil && there ? sunOf(first, now, rear: false) : empty))          // (the palms' and poles' shadows go over the car: until 24 December, 22:15 the car lit live was given none)
        guard let one = first else { return false }
        // where it stands: the body by one matrix, the wheels by another, both without any shear; the road's rise under it is a turn, not a slant
        let ku: KU = alive(one, vp: vp, now: now); let k: Float = inchesPerMetre
        let ahead: SIMD3<Float> = simd_normalize(SIMD3<Float>(c, n, riseNow.x)), over: SIMD3<Float> = simd_normalize(simd_cross(ahead, SIMD3<Float>(-n, c, riseNow.y))), left: SIMD3<Float> = simd_cross(over, ahead)
        let place = simd_float4x4(SIMD4<Float>(ahead * k, 0), SIMD4<Float>(left * k, 0), SIMD4<Float>(over * k, 0), SIMD4<Float>(now.0 * k, 1)); let frame: simd_float4x4 = vp * place; let body: simd_float4x4 = frame * leaning()
        let w: SIMD3<Float> = Playback.around.wheels, st: SIMD2<Float> = CarBody.steer
        var all: [SIMD4<Float>] = [body.columns.0, body.columns.1, body.columns.2, body.columns.3, frame.columns.0, frame.columns.1, frame.columns.2, frame.columns.3]
        let still: simd_float4x4 = leaning().inverse; let from: SIMD4<Float> = still * SIMD4<Float>(eye, 1); all.append(SIMD4<Float>(from.x, from.y, from.z, d / 60));          // (the camera and the sun as the leaning body sees them)
        all.append(ku.a); all.append(SIMD4<Float>(w.x, w.y, w.z, soft((w.z - 0.05) / 0.07))); all.append(SIMD4<Float>(cos(st.x), sin(st.x), cos(st.y), sin(st.y))); all.append(SIMD4<Float>(ku.b.x, ku.b.y, 0, side <= fill ? 1 : 0))
        let sun: SIMD4<Float> = still * SIMD4<Float>(carShadow.map { q in SIMD3<Float>(q.sun.x * c + q.sun.y * n, q.sun.y * c - q.sun.x * n, q.sun.z) } ?? SIMD3<Float>(0, 0, 1), 0); let hot: SIMD2<Float> = CarBody.heat
        all.append(SIMD4<Float>(sun.x, sun.y, sun.z, carShadow != nil && b.glint ? 1 : 0)); all.append(SIMD4<Float>(hot.x, hot.y, 0, 0)); all += b.axles; for q in says { all += q }; all += offs; for z in suns { all += [z.nowU, z.nowV, z.wasU, z.wasV, z.crop, z.on, z.on2] }
        // the part of the frame it fills
        var lo = SIMD2<Float>(1e9, 1e9), hi = SIMD2<Float>(-1e9, -1e9), behind = false; let W = Float(target.width), H = Float(target.height)
        for x: Float in [-2.0, 2.38] { for y: Float in [-1.2, 1.2] { for z: Float in [-0.05, 1.32] {
            let p: SIMD4<Float> = frame * SIMD4<Float>(x, y, z, 1); if p.w < 4 { behind = true; continue }
            let q = SIMD2<Float>((p.x / p.w * 0.5 + 0.5) * W, (0.5 - p.y / p.w * 0.5) * H); lo = simd_min(lo, q); hi = simd_max(hi, q)
        } } }
        if behind { lo = SIMD2<Float>(0, 0); hi = SIMD2<Float>(W, H) } else { Playback.carBox = SIMD4<Float>(lo.x / W, lo.y / H, hi.x / W, hi.y / H) }
        let x0: Int = max(0, Int(max(0, lo.x)) - 4), y0: Int = max(0, Int(max(0, lo.y)) - 4), x1: Int = min(target.width, Int(max(0, min(hi.x, W))) + 5), y1: Int = min(target.height, Int(max(0, min(hi.y, H))) + 5)
        if x1 <= x0 || y1 <= y0 { b.box = MTLScissorRect(x: 0, y: 0, width: 1, height: 1) } else { b.box = MTLScissorRect(x: x0, y: y0, width: x1 - x0, height: y1 - y0) }
        if let r = real, let env = around {          // (lit live: Real.swift)
            r.useLess = way.fewCar; r.keepSun = way.keptSun; r.litAll = !way.halfLit
            var u = r.say(body: body, stand: frame, spin: SIMD4<Float>(w.x, w.y, min(w.z, 0.63), 0), eye: SIMD3<Float>(from.x, from.y, from.z), sun: SIMD3<Float>(sun.x, sun.y, sun.z), shines: carShadow != nil, yaw: now.1, between: env.2, road: suns[2], lamps: SIMD4<Float>(ku.b.x, ku.b.y, hot.x, hot.y), speed: speed)
            // (nothing about it has changed since it was drawn: the same picture once more. Its own shadow map also when only the camera moves)
            if carTurn { let still: Bool = speed < 0.25 && way.keepCar; carSame = still && r.same(u, from: env.0, env.1) && b.isLike(target); shadeSame = still && r.sameShade(u) || r.nearShade(u) }
            if carSame { b.box = b.boxDrawn; carKept += 1; return true }
            // (the frame that draws the scenery takes the car from the frame before, shifted to where it stands now; the moved frame after it draws the car afresh: 27 December, the box. -car-each: in every frame, as before)
            // (the box, 29 December: for three frames out of four, as long as the shift stands to half a pixel, and the new drawing never in a frame that draws the scenery: the car stands all but still before the camera that follows it. -car-hold N: another number, 1 as before)
            if hold || carRun < Playback.carHolds, !Playback.carEach, let old = carWas, b.isLike(target), let m = CarBody.slides(from: old, to: body, Float(target.width), Float(target.height)) { b.slide = m; carRun += 1; if carRun >= Playback.carHolds + (Playback.carHolds > 1 ? 1 : 0) || Playback.carHolds == 1 { carWas = nil }; carHeld += 1; return true }
            carRun = 0
            carWas = body
            if !shadeSame { r.shadow(cb, &u, body: b) } else { r.asShaded(&u) }; r.remember(u, from: env.0, env.1); b.boxDrawn = b.box; b.tight = way.smallCar
            return b.draw(cb, like: target, says: all, pictures: pictures, maps: maps, sunRoad: nil, sunPart: nil, mark: way.wheelMark && r.canMark && u.spin.z >= 0.05 && !r.veiled(u)) { enc, marks in r.draw(enc, u, env.0, env.1, road: self.sunRoad ?? self.blank, body: b, marks: marks) }
        }
        b.tight = way.smallCar; real?.forget(); return b.draw(cb, like: target, says: all, pictures: pictures, maps: maps, sunRoad: sunRoad ?? blank, sunPart: sunPart ?? blank)
    }
    /// In the frame's pass, when the road and the car's shadow are there.
    func laySolid(_ enc: MTLRenderCommandEncoder, _ target: MTLTexture) {
        guard let b = solid, let p = b.picture, let dw = depthWrite else { return }
        if let m = b.slide, let sm = sampler {
            let crisp: Float = Playback.crispFor(target.width); var q: [SIMD4<Float>] = [SIMD4<Float>(m.0.x, m.0.y, m.0.z, crisp), m.1, SIMD4<Float>(Float(b.boxDrawn.x), Float(b.boxDrawn.y), Float(b.boxDrawn.x + b.boxDrawn.width), Float(b.boxDrawn.y + b.boxDrawn.height)), SIMD4<Float>(Float(b.from.x), Float(b.from.y), 1 / Float(p.width), 1 / Float(p.height))]
            enc.setRenderPipelineState(b.slid); enc.setDepthStencilState(dw); enc.setFragmentTexture(p, index: 0); enc.setFragmentSamplerState(sm, index: 0); enc.setFragmentBytes(&q, length: 64, index: 0); enc.setScissorRect(b.box); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
            enc.setScissorRect(MTLScissorRect(x: 0, y: 0, width: target.width, height: target.height)); return
        }
        enc.setRenderPipelineState(b.lay); enc.setDepthStencilState(dw); enc.setFragmentTexture(p, index: 0); var from = SIMD4<UInt32>(b.from.x, b.from.y, UInt32(Playback.crispFor(target.width) * 1000), 0); enc.setFragmentBytes(&from, length: 16, index: 0); enc.setScissorRect(b.box); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        enc.setScissorRect(MTLScissorRect(x: 0, y: 0, width: target.width, height: target.height))
    }
    /// The body on its springs: a turn and a rise, nothing else (the numbers of `alive`: change them together).
    private func leaning() -> simd_float4x4 {
        let m: Motion = Playback.motion; let p: Float = Playback.shownPitch(m.pitch), r: Float = max(-0.06, min(0.06, m.roll * 1.3)), up: Float = max(-0.05, min(0.05, m.heave * 1.3))
        let cp: Float = cos(p), sp: Float = sin(p), cr: Float = cos(r), sr: Float = sin(r); let axis: Float = 0.28
        let nose = simd_float4x4(SIMD4<Float>(cp, 0, sp, 0), SIMD4<Float>(0, 1, 0, 0), SIMD4<Float>(-sp, 0, cp, 0), SIMD4<Float>(0, 0, axis + up, 1))
        let lean = simd_float4x4(SIMD4<Float>(1, 0, 0, 0), SIMD4<Float>(0, cr, sr, 0), SIMD4<Float>(0, -sr, cr, 0), SIMD4<Float>(0, 0, 0, 1))
        let down = simd_float4x4(SIMD4<Float>(1, 0, 0, 0), SIMD4<Float>(0, 1, 0, 0), SIMD4<Float>(0, 0, 1, 0), SIMD4<Float>(0, 0, -axis, 1)); return nose * lean * down
    }
}
