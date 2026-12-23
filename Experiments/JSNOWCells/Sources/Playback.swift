// SALTLINE playback (-playback): the cloud's own path-traced views, shown on the phone (23 December 2026).
// The box (120 frames a second on a fifth of the GPU, cool) has no room for the scenery drawn as geometry: measured 24 ms a
// frame on the iPhone for the daylight kilometre. Here the phone draws no scenery at all. The cloud path-traces the view from
// points along the driving line every few metres (Experiments/SaltlineBake/bake.py PLAYBACK, workflow saltline-playback.yml),
// each with the depth of what every pixel shows. For a frame the phone draws the view just behind its camera as a sheet set
// out by that depth (view A: it covers the whole screen) and mixes the view just ahead over it (view B: sharper the nearer
// the camera comes to it); the car, its shadow, the tyre tracks, the birds and the instruments are drawn live on top.
//   -playback            the level folder's own playback/ (or Documents/playback/) is used where the camera is on its line
//   -playback URL        the views are fetched once from URL/index.json (and kept in Documents/playback/)
//   -playback-one        view A alone (the cheapest frame; softer just before each next view)
//   -playback-offscreen  the frame drawn into the game's own picture and copied to the screen, as the level's frames are (to compare the GPU's time)
// Outside the stretch that has views, or with the camera swung away from the road ahead, the frame is the level's own.
// Files (playback/index.json): per view NAME.astc (the picture, ASTC blocks, sRGB values as stored) and NAME.d16 (one 16-bit
// depth for each corner of the sheet, logarithm of metres: 0 sky, else 0.5 m * 40000^((v-1)/65534)). Metres, the level's axes.

import Foundation
import Metal
import simd

final class Playback {
    static var shared: Playback?
    /// This frame is drawn from stored views (set once a frame, before anything is encoded).
    static var drawing = false
    /// ... and it goes straight into the screen's own pass (no picture in between, no copy to the screen); -playback-offscreen: the usual way.
    static var straight: Bool { return drawing && !offscreen }
    private static let offscreen = LaunchArgs.all.contains("-playback-offscreen")

    struct View { let name: String; let s: Float; let pos: SIMD3<Float>; let right: SIMD3<Float>; let up: SIMD3<Float>; let forward: SIMD3<Float> }
    struct Held { let picture: MTLTexture; let depth: MTLTexture }
    final class FetchCount { var bad = 0; var done = 0 }
    struct U { var vp: simd_float4x4; var pos: SIMD4<Float>; var right: SIMD4<Float>; var up: SIMD4<Float>; var forward: SIMD4<Float>; var p: SIMD4<Float>; var q: SIMD4<Float>; var r: SIMD4<Float> }

    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    // p: tan of half the view across, tan of half the view down, the sheet's corners across, corners down
    // q: the distance multiplied by this (view B a little nearer, so it wins where both show one surface), B's weight, picture width, picture height
    // r: the footprint under which a piece of sheet counts as stretched (picture pixels to a screen pixel), inches to a metre
    struct PBU { float4x4 vp; float4 pos; float4 right; float4 up; float4 forward; float4 p; float4 q; float4 r; };
    struct PBV { float4 position [[position]]; float2 uv; float z; };
    vertex PBV pb_vert(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], texture2d<float> depth [[texture(0)]]) {
        uint gw = uint(u.p.z), gh = uint(u.p.w); uint i = vid % gw, j = vid / gw;
        float d = depth.read(uint2(i, j)).r * 65535.0;
        float z = d < 0.5 ? 20000.0 : 0.5 * exp((d - 1.0) / 65534.0 * 10.596635);
        float2 uv = float2((float(i) * (u.q.z - 1.0) / float(gw - 1) + 0.5) / u.q.z, (float(j) * (u.q.w - 1.0) / float(gh - 1) + 0.5) / u.q.w);
        float3 dir = u.forward.xyz + u.right.xyz * ((uv.x * 2.0 - 1.0) * u.p.x) - u.up.xyz * ((uv.y * 2.0 - 1.0) * u.p.y);
        float3 w = (u.pos.xyz + dir * (z * u.q.x)) * u.r.y;
        PBV o; o.position = u.vp * float4(w, 1.0);
        o.position.z = min(o.position.z, o.position.w * 0.99995);          // the sky and the far hills lie beyond the far plane: kept just inside it
        o.uv = uv; o.z = z; return o;
    }
    // Is this piece of sheet stretched (it bridges a near thing and what lies behind it, and the camera has moved since the view was
    // taken)? Yes where a screen pixel covers under u.r.x picture pixels AND the view's depth changes by over 8% within one square
    // of the sheet (a road seen close up covers few picture pixels too, but its depth hardly changes), or where it covers almost none.
    static inline bool pb_stretched(PBV in, constant PBU &u) {
        float2 px = in.uv * u.q.zw; float dx = length(dfdx(px)), dy = length(dfdy(px)), f = min(dx, dy), cell = u.q.z / (u.p.z - 1.0);
        float slope = max(abs(dfdx(in.z)) / max(dx / cell, 1e-3), abs(dfdy(in.z)) / max(dy / cell, 1e-3)) / max(in.z, 1e-3);
        return (f < u.r.x && slope > 0.08) || f < u.r.x * 0.2;
    }
    struct PBO { float4 colour [[color(0)]]; float depth [[depth(any)]]; };
    // View A, the base: every piece of its sheet is drawn. Where it is stretched the picture is still shown, but the depth is left
    // far and the screen's alpha is left 0, so view B, which sees what is really there, is shown whole in that place.
    fragment PBO pba_frag(PBV in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<float> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        bool st = pb_stretched(in, u);
        PBO o; o.colour = float4(pic.sample(s, in.uv).rgb, st ? 0.0 : 1.0); o.depth = st ? 0.99999 : in.position.z; return o;
    }
    // View B, ahead of the camera: only the sheet that is not stretched, mixed over A (read back from the tile: no blending unit, no
    // copy) by how near the camera has come to it; its border fades out (a line across the road else); where A is stretched, B whole.
    fragment float4 pbb_frag(PBV in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<float> pic [[texture(0)]], sampler s [[sampler(0)]], float4 under [[color(0)]]) {
        if (pb_stretched(in, u)) discard_fragment();
        float edge = smoothstep(0.0, 0.10, in.uv.x) * smoothstep(0.0, 0.10, 1.0 - in.uv.x) * smoothstep(0.0, 0.22, 1.0 - in.uv.y) * smoothstep(0.0, 0.05, in.uv.y);
        float w = under.a < 0.5 ? 1.0 : u.q.y * edge;
        return float4(mix(under.rgb, pic.sample(s, in.uv).rgb, w), 1.0);
    }
    """

    let device: MTLDevice
    private(set) var views: [View] = []
    private var folder: URL?
    private var size = (3840, 1620), grid = (641, 271), block = (6, 6); private var tanH: Float = 1.4826, tanV: Float = 0.6255
    private var held: [Int: Held] = [:]; private var asked = Set<Int>(); private let lock = NSLock()
    private let queue = DispatchQueue(label: "saltline.playback.load", qos: .userInitiated, attributes: .concurrent)
    private var library: MTLLibrary?; private var pipes: [String: MTLRenderPipelineState] = [:]
    private var depthWrite: MTLDepthStencilState?; private var sampler: MTLSamplerState?; private var indices: MTLBuffer?; private var indexCount = 0
    private var last = 0; private var pair: (Int, Int, Float)?
    private let oneView = LaunchArgs.all.contains("-playback-one")
    // what was drawn, for drive-status.json
    private var framesFromViews = 0, framesFromLevel = 0, framesWaiting = 0, gpuFrames = 0; private var gpuSeconds: Double = 0; private var gpuWorst: Double = 0
    private var fetchState = "none"; private var loadErrors = 0; private var why = ""

    init?(device: MTLDevice, levelFolder: URL, documents: URL) {
        guard let k = LaunchArgs.all.lastIndex(of: "-playback") else { return nil }
        self.device = device
        let kept = documents.appendingPathComponent("playback")
        for f in [levelFolder.appendingPathComponent("playback"), kept] where FileManager.default.fileExists(atPath: f.appendingPathComponent("index.json").path) {
            if open(f) { fetchState = "local"; break }
        }
        if views.isEmpty, k + 1 < LaunchArgs.all.count, LaunchArgs.all[k + 1].hasPrefix("http"), let base = URL(string: LaunchArgs.all[k + 1]) { fetch(from: base, to: kept) }
        do {
            library = try device.makeLibrary(source: Playback.source, options: nil)
            let d = MTLDepthStencilDescriptor(); d.depthCompareFunction = .lessEqual; d.isDepthWriteEnabled = true; depthWrite = device.makeDepthStencilState(descriptor: d)
            let sd = MTLSamplerDescriptor(); sd.minFilter = .linear; sd.magFilter = .linear; sd.mipFilter = .notMipmapped; sd.sAddressMode = .clampToEdge; sd.tAddressMode = .clampToEdge
            sampler = device.makeSamplerState(descriptor: sd)
        } catch { NSLog("CELLS PLAYBACK shader: %@", "\(error)"); return nil }
        NSLog("CELLS PLAYBACK views=%lld state=%@", Int64(views.count), fetchState)
    }

    private func vec(_ a: Any?) -> SIMD3<Float>? {
        guard let n = a as? [NSNumber], n.count == 3 else { return nil }
        return SIMD3<Float>(n[0].floatValue, n[1].floatValue, n[2].floatValue)
    }

    /// Reads playback/index.json. False when the folder has no usable views.
    private func open(_ f: URL) -> Bool {
        guard let d = try? Data(contentsOf: f.appendingPathComponent("index.json")), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
              let list = j["views"] as? [[String: Any]], let sz = j["size"] as? [NSNumber], sz.count == 2, let gr = j["grid"] as? [NSNumber], gr.count == 2,
              let th = j["tanH"] as? NSNumber, let tv = j["tanV"] as? NSNumber else { return false }
        var out: [View] = []
        for v in list {
            guard let name = v["name"] as? String, let s = v["s"] as? NSNumber, let p = vec(v["pos"]), let r = vec(v["right"]), let u = vec(v["up"]), let fw = vec(v["forward"]) else { continue }
            out.append(View(name: name, s: s.floatValue, pos: p, right: r, up: u, forward: fw))
        }
        guard out.count >= 2 else { return false }
        if let b = j["block"] as? [NSNumber], b.count == 2 { block = (b[0].intValue, b[1].intValue) }
        size = (sz[0].intValue, sz[1].intValue); grid = (gr[0].intValue, gr[1].intValue); tanH = th.floatValue; tanV = tv.floatValue
        views = out.sorted { $0.s < $1.s }; folder = f
        // one list of corners for every view's sheet: two triangles a square
        let gw = grid.0, gh = grid.1; var ix = [UInt32](); ix.reserveCapacity((gw - 1) * (gh - 1) * 6)
        for j2 in 0..<(gh - 1) { for i2 in 0..<(gw - 1) {
            let a = UInt32(j2 * gw + i2), b = a + 1, c = a + UInt32(gw), e = c + 1
            ix.append(a); ix.append(c); ix.append(b); ix.append(b); ix.append(c); ix.append(e)
        } }
        indexCount = ix.count; indices = device.makeBuffer(bytes: ix, length: ix.count * 4, options: .storageModeShared)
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
            let names: [String] = list.compactMap { $0["name"] as? String }.flatMap { [$0 + ".astc", $0 + ".d16"] }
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

    private func load(_ k: Int) {
        guard let f = folder, k >= 0, k < views.count else { return }
        lock.lock(); if held[k] != nil || asked.contains(k) { lock.unlock(); return }; asked.insert(k); lock.unlock()
        let name = views[k].name, gw = grid.0, gh = grid.1, dev = device
        queue.async { [weak self] in
            var got: Held?
            if let a = try? Data(contentsOf: f.appendingPathComponent(name + ".astc"), options: .mappedIfSafe), a.count > 16,
               let z = try? Data(contentsOf: f.appendingPathComponent(name + ".d16")), z.count == gw * gh * 2 {
                let b0 = a.startIndex; let bw = Int(a[b0 + 4]), bh = Int(a[b0 + 5])
                let w = Int(a[b0 + 7]) | Int(a[b0 + 8]) << 8 | Int(a[b0 + 9]) << 16, h = Int(a[b0 + 10]) | Int(a[b0 + 11]) << 8 | Int(a[b0 + 12]) << 16
                var format: MTLPixelFormat = .invalid
                if bw == 4 && bh == 4 { format = .astc_4x4_ldr } else if bw == 5 && bh == 5 { format = .astc_5x5_ldr } else if bw == 6 && bh == 6 { format = .astc_6x6_ldr } else if bw == 8 && bh == 8 { format = .astc_8x8_ldr }
                let across = (w + max(bw, 1) - 1) / max(bw, 1), down = (h + max(bh, 1) - 1) / max(bh, 1)
                if format != .invalid, a[b0] == 0x13, a[b0 + 1] == 0xAB, a[b0 + 2] == 0xA1, a[b0 + 3] == 0x5C, a.count >= 16 + across * down * 16 {
                    let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: w, height: h, mipmapped: false); td.usage = .shaderRead; td.storageMode = .shared
                    let dd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r16Unorm, width: gw, height: gh, mipmapped: false); dd.usage = .shaderRead; dd.storageMode = .shared
                    if let t = dev.makeTexture(descriptor: td), let dt = dev.makeTexture(descriptor: dd) {
                        a.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
                            if let base = raw.baseAddress { t.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0, slice: 0, withBytes: base + 16, bytesPerRow: across * 16, bytesPerImage: across * down * 16) }
                        }
                        z.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
                            if let base = raw.baseAddress { dt.replace(region: MTLRegionMake2D(0, 0, gw, gh), mipmapLevel: 0, withBytes: base, bytesPerRow: gw * 2) }
                        }
                        got = Held(picture: t, depth: dt)
                    }
                }
            }
            guard let me = self else { return }
            me.lock.lock(); me.asked.remove(k); if let g = got { me.held[k] = g } else { me.loadErrors += 1 }; me.lock.unlock()
        }
    }

    /// Once a frame, before anything is encoded: is the camera (inches, the engine's own) on the views' line and looking along it,
    /// and are the two views it stands between on the GPU? Sets `Playback.drawing`. The views round the camera are asked for.
    func choose(eye e: SIMD3<Float>, forward f: SIMD3<Float>, driving: Bool) {
        Playback.drawing = false; pair = nil
        guard driving, views.count >= 2, indices != nil else { why = views.isEmpty ? "no views (\(fetchState))" : "not driving"; return }
        let p = e / inchesPerMetre
        var best = last, bd = Float.greatestFiniteMagnitude
        let lo = max(0, last - 12), hi = min(views.count - 1, last + 12)
        for k in lo...hi { let d = simd_length_squared(views[k].pos - p); if d < bd { bd = d; best = k } }
        if bd > 60 * 60 { for k in 0..<views.count { let d = simd_length_squared(views[k].pos - p); if d < bd { bd = d; best = k } } }      // far off the line: look along all of it
        last = best
        var a = simd_dot(p - views[best].pos, views[best].forward) >= 0 ? best : best - 1
        if a < 0 || a + 1 >= views.count {
            // just before the first view or just past the last: nothing to stand between
            framesFromLevel += 1; why = a < 0 ? "before the first view" : "past the last view"
            if bd < 40 * 40 { for k in max(0, best - 1)...min(views.count - 1, best + 3) { load(k) } }
            return
        }
        if a + 2 < views.count, simd_dot(p - views[a + 1].pos, views[a + 1].forward) >= 0 { a += 1 }
        let va = views[a], vb = views[a + 1]; let seg = vb.pos - va.pos; let t = max(0, min(1, simd_dot(p - va.pos, seg) / max(simd_length_squared(seg), 1e-6)))
        let on = va.pos + seg * t; let off = p - on; let sideways = abs(simd_dot(off, va.right)), height = abs(off.z)
        let yawOff = abs(atan2(simd_dot(f, va.right), simd_dot(f, va.forward))), pitchOff = abs(asin(max(-1, min(1, simd_dot(f, va.up)))))
        for k in max(0, a - 1)...min(views.count - 1, a + 4) { load(k) }
        lock.lock(); for k in Array(held.keys) where k < a - 3 || k > a + 7 { held[k] = nil }; let ready = held[a] != nil && held[a + 1] != nil; lock.unlock()
        if sideways > 3.6 || height > 1.3 { framesFromLevel += 1; why = "camera off the line"; return }
        if yawOff > 0.115 || pitchOff > 0.075 { framesFromLevel += 1; why = "camera turned away"; return }
        if !ready { framesWaiting += 1; why = "views still loading"; return }
        pair = (a, a + 1, t); Playback.drawing = true; framesFromViews += 1; why = ""
    }

    private func pipe(_ frag: String, _ format: MTLPixelFormat, blend: Bool) -> MTLRenderPipelineState? {
        let key = "\(frag)-\(format.rawValue)"; if let p = pipes[key] { return p }
        guard let lib = library else { return nil }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: "pb_vert"); d.fragmentFunction = lib.makeFunction(name: frag)
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float; d.rasterSampleCount = RenderSamples.count
        if blend {
            let a = d.colorAttachments[0]!; a.isBlendingEnabled = true
            a.sourceRGBBlendFactor = .sourceAlpha; a.destinationRGBBlendFactor = .oneMinusSourceAlpha; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
        }
        guard let p = try? device.makeRenderPipelineState(descriptor: d) else { return nil }
        pipes[key] = p; return p
    }

    /// The frame's scenery from the two views chosen by `choose`. `focal`: the live camera's pixels per unit of tangent.
    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, focal: Float, format: MTLPixelFormat) {
        guard let (a, b, t) = pair, let ib = indices, let ds = depthWrite, let sm = sampler else { return }
        lock.lock(); let ha = held[a], hb = held[b]; lock.unlock()
        guard let A = ha, let B = hb, let pa = pipe("pba_frag", format, blend: false) else { return }
        // a piece of sheet can count as stretched when a screen pixel covers under 0.6 of the picture pixels it would at the view's own place
        let nominal: Float = (Float(size.0) / 2 / tanH) / max(focal, 1); let thr: Float = 0.6 * nominal
        func uniforms(_ v: View, bias: Float, weight: Float) -> U {
            return U(vp: vp, pos: SIMD4(v.pos, 1), right: SIMD4(v.right, 0), up: SIMD4(v.up, 0), forward: SIMD4(v.forward, 0),
                     p: SIMD4(tanH, tanV, Float(grid.0), Float(grid.1)), q: SIMD4(bias, weight, Float(size.0), Float(size.1)), r: SIMD4(thr, inchesPerMetre, 0, 0))
        }
        enc.setCullMode(.none); enc.setDepthStencilState(ds); enc.setFragmentSamplerState(sm, index: 0)
        var ua = uniforms(views[a], bias: 1, weight: 1)
        enc.setRenderPipelineState(pa); enc.setVertexBytes(&ua, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&ua, length: MemoryLayout<U>.stride, index: 1)
        enc.setVertexTexture(A.depth, index: 0); enc.setFragmentTexture(A.picture, index: 0)
        enc.drawIndexedPrimitives(type: .triangle, indexCount: indexCount, indexType: .uint32, indexBuffer: ib, indexBufferOffset: 0)
        var w = max(0, min(1, (t - 0.15) / 0.7)); w = w * w * (3 - 2 * w)
        if !oneView, let pb = pipe("pbb_frag", format, blend: false) {
            var ub = uniforms(views[b], bias: 0.994, weight: w)
            enc.setRenderPipelineState(pb); enc.setVertexBytes(&ub, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&ub, length: MemoryLayout<U>.stride, index: 1)
            enc.setVertexTexture(B.depth, index: 0); enc.setFragmentTexture(B.picture, index: 0)
            enc.drawIndexedPrimitives(type: .triangle, indexCount: indexCount, indexType: .uint32, indexBuffer: ib, indexBufferOffset: 0)
        }
    }

    /// The GPU's time for a frame drawn from views (seconds), from the frame's own command buffer.
    func note(gpu seconds: Double) { guard seconds > 0, seconds < 0.2 else { return }; lock.lock(); gpuSeconds += seconds; gpuFrames += 1; gpuWorst = max(gpuWorst, seconds); lock.unlock() }

    /// For drive-status.json: how many frames came from views, from the level, or waited for views; the GPU's mean time on the
    /// frames from views alone (the figure the box is judged by on the stretch that has views).
    var status: [String: Any] {
        lock.lock(); defer { lock.unlock() }
        let ms: Double = gpuFrames > 0 ? gpuSeconds / Double(gpuFrames) * 1000 : 0
        return ["views": views.count, "state": fetchState, "framesFromViews": framesFromViews, "framesFromLevel": framesFromLevel, "framesWaitingForViews": framesWaiting,
                "gpuMsOnViewFrames": (ms * 1000).rounded() / 1000, "gpuMsWorstViewFrame": (gpuWorst * 1e6).rounded() / 1000, "viewFramesTimed": gpuFrames, "viewsOnGPU": held.count, "loadErrors": loadErrors,
                "lastReasonForLevel": why, "straightToScreen": !Playback.offscreen, "picture": [size.0, size.1], "sheet": [grid.0, grid.1], "oneView": oneView]
    }
}
