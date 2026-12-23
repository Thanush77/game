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
// Outside the stretch that has views, or with the camera swung away from the road ahead, the frame is the level's own.
// Files (playback/index.json, version 2): per view NAME.astc, NAME-b.astc (what lies behind) and NAME.q (the pieces, front ones
// first); per place of the car NAME.astc (cut out, alpha), NAME-s.astc (what its shadow leaves of the road's light), NAME.q.

import Foundation
import Metal
import simd
import QuartzCore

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
    struct CarView { let view: View; let car: SIMD3<Float>; let yaw: Float }
    struct Held { let picture: MTLTexture; let behind: MTLTexture; let pieces: MTLBuffer; let front: Int; let back: Int }
    final class FetchCount { var bad = 0; var done = 0 }
    // vp: the live camera's; pos (inches), right, up, forward: the stored view's (a row each); size: the picture's pixels across, down, tan of
    // half of it across, down; p: a piece is drawn this much larger (pixels), the depth range's start, its length, the nearest inches
    struct U { var vp: simd_float4x4; var pos: SIMD4<Float>; var right: SIMD4<Float>; var up: SIMD4<Float>; var forward: SIMD4<Float>; var size: SIMD4<Float>; var p: SIMD4<Float>; var q: SIMD4<Float>; var r = SIMD4<Float>(0, 0, 0, 0) }      // r: the time (s), the road's height here (m), wind and water on

    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct PBU { float4x4 vp; float4 pos; float4 right; float4 up; float4 forward; float4 size; float4 p; float4 q; float4 r; };
    struct PBQ { packed_ushort4 at; packed_float3 w; };          // corner x, y, side, kind; 1/depth (metres) at the middle, its slope a pixel across and down
    struct PBV { float4 position [[position]]; float2 uv; float trust [[flat]]; float side [[flat]]; float4 box [[flat]]; float4 sea; };
    vertex PBV pb_vert(uint vid [[vertex_id]], constant PBU &u [[buffer(1)]], const device PBQ *quads [[buffer(0)]]) {
        const device PBQ &q = quads[vid >> 2]; uint c = vid & 3; float s = float(q.at.z), g = u.p.x;
        float2 o = float2((c == 1 || c == 2) ? s + g : -g, c >= 2 ? s + g : -g), px = float2(q.at.xy) + o;
        float h = max(q.w.x + q.w.y * (o.x - s * 0.5) + q.w.z * (o.y - s * 0.5), 0.0);
        float2 uv = px / u.size.xy;
        float3 dir = u.forward.xyz + u.right.xyz * ((uv.x * 2.0 - 1.0) * u.size.z) - u.up.xyz * ((uv.y * 2.0 - 1.0) * u.size.w);
        uint k = q.at.w & 7, made = q.at.w >> 3; float3 move = float3(0.0); PBV r; r.sea = float4(0.0);
        if (made > 0 && u.r.z > 0.5 && h > 2e-3) {
            float3 at = u.pos.xyz / 39.3700787 + dir / h; float t = u.r.x;
            if (made == 1) {          // the wind: gusts that travel along the road; what stands high bends, leaves tremble a little. One field for everything, so nothing tears
                float a = dot(at.xy, float2(0.8, 0.6)), g = clamp(0.5 + 0.28 * sin(0.42 * t - 0.045 * a) + 0.22 * sin(0.97 * t - 0.021 * a + 1.7), 0.0, 1.0);
                float up = clamp((at.z - u.r.y) / 7.0, 0.0, 1.25), ph = t * 1.25 + dot(at.xy, float2(0.31, 0.22));
                float bend = up * up * (0.030 + 0.075 * g * (0.6 + 0.4 * sin(ph))), q1 = t * 2.9 + dot(at, float3(1.9, 1.5, 2.1)), lift = min(1.0, max(at.z - u.r.y, 0.0) / 1.2);
                move = float3(float2(0.8, 0.6) * bend, 0.0) + float3(sin(q1), 0.7 * cos(q1 * 0.83 + 0.6), 0.6 * sin(q1 * 1.21 + 1.1)) * (0.004 + 0.011 * g) * lift;
            } else r.sea = float4(at.xy, h, 1.0);
        }
        r.position = u.vp * float4((u.pos.xyz + move * 39.3700787) * h + dir * 39.3700787, h);          // all of it times 1/depth: the sky (0) lies at infinity
        r.position.z = u.p.y * r.position.w + u.p.z * (r.position.w - u.p.w * h);
        // kind 0: a whole square; 1, 2: a square an edge runs through, its nearer and its farther half (the picture's alpha tells which
        // pixel is which); 3, 4: behind, seen by another view or made up. trust: whose colour goes first where the two views differ
        r.trust = k == 3 ? 0.004 : (k == 4 ? 0.0005 : 1.0); r.side = k == 1 ? 1.0 : -1.0; r.uv = uv;
        r.box = (float4(float2(q.at.xy) + 0.5, float2(q.at.xy) + s - 0.5)) / u.size.xyxy; return r;          // a cut-out piece keeps to its own pixels: the next one may call the same pixel by another name
    }
    static inline float pb_rim(float2 uv) { float2 a = smoothstep(0.0, 0.04, uv) * smoothstep(0.0, 0.04, 1.0 - uv); return max(a.x * a.y, 0.002); }
    struct PBA { float4 colour [[color(0)]]; };
    struct PBB { float4 colour [[color(1)]]; };
    // water: the picture slides over itself by a pixel or two in slow swells that run toward the shore
    static inline float2 pb_water(PBV in, constant PBU &u) {
        if (in.sea.w < 0.5) return in.uv;
        float2 p = in.sea.xy; float t = u.r.x; float s = sin(dot(p, float2(0.55, 0.23)) + t * 0.9) + 0.6 * sin(dot(p, float2(-0.31, 0.83)) + t * 1.27 + 1.3) + 0.4 * sin(dot(p, float2(1.37, 0.71)) + t * 1.9);
        return in.uv + float2(0.35, 1.0) * (s * 0.018 * min(in.sea.z, 0.05) * 0.5 / u.size.zw);
    }
    // (alpha: the square root of the trust, so that eight bits hold the small ones)
    fragment PBA pba_frag(PBV in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { PBA o; o.colour = float4(float3(pic.sample(s, pb_water(in, u)).rgb), sqrt(in.trust * pb_rim(in.uv))); return o; }
    fragment PBB pbb_frag(PBV in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { PBB o; o.colour = float4(float3(pic.sample(s, pb_water(in, u)).rgb), sqrt(in.trust * pb_rim(in.uv))); return o; }
    fragment PBA pba_cut(PBV in [[stage_in]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); if ((float(c.a) - 0.5) * in.side < 0.0) discard_fragment(); PBA o; o.colour = float4(float3(c.rgb), sqrt(pb_rim(in.uv))); return o; }
    fragment PBB pbb_cut(PBV in [[stage_in]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) { half4 c = pic.sample(s, clamp(in.uv, in.box.xy, in.box.zw)); if ((float(c.a) - 0.5) * in.side < 0.0) discard_fragment(); PBB o; o.colour = float4(float3(c.rgb), sqrt(pb_rim(in.uv))); return o; }
    struct PBF { float4 position [[position]]; };
    vertex PBF pb_full(uint v [[vertex_id]]) { PBF o; o.position = float4(v == 1 ? 3.0 : -1.0, v == 2 ? 3.0 : -1.0, 0.0, 1.0); return o; }
    // the two views, read back from the tile and mixed (no copy, no second pass)
    fragment PBA pb_mix(PBF in [[stage_in]], constant float4 &m [[buffer(1)]], float4 a [[color(0)]], float4 b [[color(1)]]) {
        float wa = (1.0 - m.x + 0.03) * a.a * a.a, wb = (m.x + 0.03) * b.a * b.a; PBA o; o.colour = float4((a.rgb * wa + b.rgb * wb) / max(wa + wb, 1e-9), 1.0); return o;
    }
    // the car: its picture over the road; its shadow: what it leaves of the road's light
    fragment PBA pbc_frag(PBV in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float4 c = float4(pic.sample(s, (in.uv - u.q.yz) * float2(u.right.w, u.up.w))); if (c.a < 0.02) discard_fragment(); PBA o; o.colour = float4(c.rgb, c.a * u.q.x); return o; }
    fragment PBA pbs_frag(PBV in [[stage_in]], constant PBU &u [[buffer(1)]], texture2d<half> pic [[texture(0)]], sampler s [[sampler(0)]]) {
        float3 c = float3(pic.sample(s, (in.uv - u.q.yz) * float2(u.right.w, u.up.w)).rgb); PBA o; o.colour = float4(pow(max(c, 0.004), float3(u.q.x)), 1.0); return o; }
    """

    let device: MTLDevice
    private(set) var views: [View] = []; private var cars: [CarView] = []
    private var folder: URL?
    private var size = (3264, 1536), tanH: Float = 0.86, tanV: Float = 0.4047, grow: Float = 0.75
    private var carCrop = SIMD4<Float>(0, 0, 1, 1)                           // the car's picture in the view's: left, top, across, down (of 1)
    private var held: [String: Held] = [:]; private var asked = Set<String>(); private let lock = NSLock()
    private let queue = DispatchQueue(label: "saltline.playback.load", qos: .userInitiated, attributes: .concurrent)
    private var library: MTLLibrary?; private var pipes: [String: MTLRenderPipelineState] = [:]
    private var depthWrite: MTLDepthStencilState?; private var depthNone: MTLDepthStencilState?; private var sampler: MTLSamplerState?; private var indices: MTLBuffer?; private var maxPieces = 0
    private var other: MTLTexture?; private var depth: MTLTexture?
    private var allAsked = false
    /// The stretch's ends (metres), for driving it round and round: nil when it is not to be repeated.
    var ends: (first: SIMD3<Float>, last: SIMD3<Float>, forward: SIMD3<Float>)? { return views.count >= 4 && !LaunchArgs.all.contains("-playback-once") ? (views[0].pos, views[views.count - 1].pos, views[views.count - 1].forward) : nil }
    private var last = 0; private var pair: (Int, Int, Float)?; private var carPair: (Int, Int, Float)?
    private let stillAir = LaunchArgs.all.contains("-playback-still"), noOver = LaunchArgs.all.contains("-playback-bare")
    /// Nothing drawn over the pictures (to measure what the second pass costs).
    static var bare: Bool { return drawing && (shared?.noOver ?? false) }
    private let liveCar = LaunchArgs.all.contains("-playback-live-car")
    var carReady: Bool { return carPair != nil }
    // what was drawn, for drive-status.json
    private var framesFromViews = 0, framesFromLevel = 0, framesWaiting = 0, framesCar = 0, gpuFrames = 0; private var gpuSeconds: Double = 0; private var gpuWorst: Double = 0; private var gpuAll: [Float] = []
    private var fetchState = "none"; private var loadErrors = 0; private var why = ""; private var piecesDrawn = 0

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
            let n = MTLDepthStencilDescriptor(); n.depthCompareFunction = .always; n.isDepthWriteEnabled = false; depthNone = device.makeDepthStencilState(descriptor: n)
            let sd = MTLSamplerDescriptor(); sd.minFilter = .linear; sd.magFilter = .linear; sd.mipFilter = .notMipmapped; sd.sAddressMode = .clampToEdge; sd.tAddressMode = .clampToEdge
            sampler = device.makeSamplerState(descriptor: sd)
        } catch { NSLog("CELLS PLAYBACK shader: %@", "\(error)"); return nil }
        NSLog("CELLS PLAYBACK views=%lld cars=%lld state=%@", Int64(views.count), Int64(cars.count), fetchState)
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
        size = (sz[0].intValue, sz[1].intValue); tanH = th.floatValue; tanV = tv.floatValue; if let g = j["grow"] as? NSNumber { grow = g.floatValue }
        views = out.sorted { $0.s < $1.s }; folder = f
        if let c = j["car"] as? [String: Any], let cl = c["views"] as? [[String: Any]], let cr = c["crop"] as? [NSNumber], cr.count == 4 {
            carCrop = SIMD4<Float>(cr[0].floatValue, cr[1].floatValue, cr[2].floatValue, cr[3].floatValue)
            var made: [CarView] = []
            for x in cl { if let v = view(x), let at = vec(x["car"]), let yw = x["yaw"] as? NSNumber { made.append(CarView(view: v, car: at, yaw: yw.floatValue)) } }
            cars = made.sorted { $0.view.s < $1.view.s }
        }
        // one list of corners for every view: four corners and two triangles a piece
        var most = 1; for v in views { most = max(most, max(v.front, v.back)) }; for c in cars { most = max(most, max(c.view.front, c.view.back)) }
        var ix = [UInt32](); ix.reserveCapacity(most * 6)
        for q in 0..<UInt32(most) { let a: UInt32 = q * 4; ix.append(a); ix.append(a + 1); ix.append(a + 2); ix.append(a); ix.append(a + 2); ix.append(a + 3) }
        maxPieces = most; indices = device.makeBuffer(bytes: ix, length: ix.count * 4, options: .storageModeShared)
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
            let names: [String] = list.compactMap { $0["name"] as? String }.flatMap { [$0 + ".astc", $0 + "-b.astc", $0 + ".q"] } + ((j["car"] as? [String: Any])?["views"] as? [[String: Any]] ?? []).compactMap { $0["name"] as? String }.flatMap { [$0 + ".astc", $0 + "-s.astc", $0 + ".q"] }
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
        guard let t = device.makeTexture(descriptor: td) else { return nil }
        a.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in if let base = raw.baseAddress { t.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0, slice: 0, withBytes: base + 16, bytesPerRow: across * 16, bytesPerImage: across * down * 16) } }
        return t
    }
    private func load(_ v: View, behind: String) {
        guard let f = folder else { return }; let name = v.name
        lock.lock(); if held[name] != nil || asked.contains(name) { lock.unlock(); return }; asked.insert(name); lock.unlock()
        queue.async { [weak self] in
            guard let me = self else { return }; var got: Held?
            if let p = me.picture(f.appendingPathComponent(name + ".astc")), let b = me.picture(f.appendingPathComponent(name + behind + ".astc")), let q = try? Data(contentsOf: f.appendingPathComponent(name + ".q")), q.count == (v.front + v.back) * 20, q.count > 0,
               let buf = q.withUnsafeBytes({ (raw: UnsafeRawBufferPointer) -> MTLBuffer? in raw.baseAddress.flatMap { me.device.makeBuffer(bytes: $0, length: q.count, options: .storageModeShared) } }) { got = Held(picture: p, behind: b, pieces: buf, front: v.front, back: v.back) }
            me.lock.lock(); if let g = got { me.held[name] = g; me.asked.remove(name) } else { me.loadErrors += 1 }; me.lock.unlock()       // (a file that cannot be read is not asked for again)
        }
    }

    /// Between which two of `list` does p stand (nil: not between any), and how far along.
    private func stand(_ p: SIMD3<Float>, _ list: [View], near: Int) -> (Int, Int, Float)? {
        guard list.count >= 2 else { return nil }
        var a = max(0, min(list.count - 1, near)); if simd_dot(p - list[a].pos, list[a].forward) < 0 { a -= 1 }
        while a >= 0, a + 1 < list.count, simd_dot(p - list[a + 1].pos, list[a + 1].forward) >= 0 { a += 1 }
        if a < 0 || a + 1 >= list.count { return nil }
        let seg = list[a + 1].pos - list[a].pos; return (a, a + 1, max(0, min(1, simd_dot(p - list[a].pos, seg) / max(simd_length_squared(seg), 1e-6))))
    }

    /// Once a frame, before anything is encoded: is the camera (inches, the engine's own) on the views' line and looking along it,
    /// and are the two views it stands between on the GPU? Sets `Playback.drawing`. The views round the camera are asked for.
    func choose(eye e: SIMD3<Float>, forward f: SIMD3<Float>, fov: Float, driving: Bool) {
        Playback.drawing = false; pair = nil; carPair = nil
        guard driving, views.count >= 2, indices != nil else { why = views.isEmpty ? "no views (\(fetchState))" : "not driving"; return }
        let p = e / inchesPerMetre
        var best = last, bd = Float.greatestFiniteMagnitude
        let lo = max(0, last - 12), hi = min(views.count - 1, last + 12)
        for k in lo...hi { let d = simd_length_squared(views[k].pos - p); if d < bd { bd = d; best = k } }
        if bd > 60 * 60 { for k in 0..<views.count { let d = simd_length_squared(views[k].pos - p); if d < bd { bd = d; best = k } } }      // far off the line: look along all of it
        last = best
        if views.count <= 60, !allAsked, bd < 80 * 80 { allAsked = true; for v in views { load(v, behind: "-b") }; for c in cars { load(c.view, behind: "-s") } }          // a short stretch: all of it at once, so no picture is late
        guard let (a, b, t) = stand(p, views, near: best) else {              // just before the first view or just past the last: nothing to stand between
            framesFromLevel += 1; why = best == 0 ? "before the first view" : "past the last view"
            if bd < 40 * 40 { for k in max(0, best - 1)...min(views.count - 1, best + 3) { load(views[k], behind: "-b") }; for c in cars where abs(c.view.s - views[best].s) < 10 { load(c.view, behind: "-s") } }
            return
        }
        let va = views[a], vb = views[b], on = va.pos + (vb.pos - va.pos) * t, off = p - on; let sideways = abs(simd_dot(off, va.right)), height = abs(off.z)
        let yawOff = abs(atan2(simd_dot(f, va.right), simd_dot(f, va.forward))), pitchOff = abs(asin(max(-1, min(1, simd_dot(f, va.up)))))
        for k in max(0, a - 1)...min(views.count - 1, a + 4) { load(views[k], behind: "-b") }
        for c in cars where c.view.s > va.s - 4 && c.view.s < va.s + 14 { load(c.view, behind: "-s") }
        lock.lock()
        if views.count > 60 { for v in views where v.s < va.s - 10 || v.s > va.s + 22 { held[v.name] = nil }
        for c in cars where c.view.s < va.s - 10 || c.view.s > va.s + 22 { held[c.view.name] = nil } }
        let ready = held[va.name] != nil && held[vb.name] != nil; lock.unlock()
        if sideways > 3.6 || height > 1.3 { framesFromLevel += 1; why = "camera off the line"; return }
        // the frame must lie inside the stored picture (a little may be missing at its rim: the pieces there are drawn on)
        let hv = tan(fov * 0.5 * Float.pi / 180); let room: Float = max(0.03, atan(tanV) - atan(hv) + 0.02)
        if yawOff > max(0.05, atan(tanH) - atan(hv * 2868 / 1320) + 0.03) || pitchOff > room { framesFromLevel += 1; why = "camera turned away"; return }
        if !ready { framesWaiting += 1; why = "views still loading"; return }
        pair = (a, b, t); Playback.drawing = true; framesFromViews += 1; why = ""
        if !liveCar, let c = stand(p, cars.map { $0.view }, near: a) {
            lock.lock(); let both = held[cars[c.0].view.name] != nil && held[cars[c.1].view.name] != nil; lock.unlock(); if both { carPair = c; framesCar += 1 }
        }
    }

    private func pipe(_ vert: String, _ frag: String, _ format: MTLPixelFormat, blend: Int = 0) -> MTLRenderPipelineState? {
        let key = "\(frag)-\(format.rawValue)"; if let p = pipes[key] { return p }
        guard let lib = library else { return nil }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: vert); d.fragmentFunction = lib.makeFunction(name: frag)
        d.colorAttachments[0].pixelFormat = format; d.colorAttachments[1].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        if frag.hasPrefix("pbb") { d.colorAttachments[0].writeMask = [] } else { d.colorAttachments[1].writeMask = [] }
        if blend > 0, let a = d.colorAttachments[0] {
            a.isBlendingEnabled = true; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
            if blend == 1 { a.sourceRGBBlendFactor = .sourceAlpha; a.destinationRGBBlendFactor = .oneMinusSourceAlpha } else { a.sourceRGBBlendFactor = .zero; a.destinationRGBBlendFactor = .sourceColor }
        }
        do { let p = try device.makeRenderPipelineState(descriptor: d); pipes[key] = p; return p } catch { why = "pipeline \(frag): \(error)"; return nil }
    }

    /// The whole frame's scenery and the car, into `target`, from what `choose` chose. `carNow`: the car's place (metres), heading,
    /// and how its body leans now (pitch, roll). False: nothing was drawn.
    func encode(_ cb: MTLCommandBuffer, into target: MTLTexture, vp: simd_float4x4, carNow: (SIMD3<Float>, Float, Float, Float)) -> Bool {
        guard let (a, b, t) = pair, let ib = indices, let dw = depthWrite, let dn = depthNone, let sm = sampler else { return false }
        lock.lock(); let ha = held[views[a].name], hb = held[views[b].name]; lock.unlock()
        let format = target.pixelFormat
        guard let A = ha, let B = hb, let pa = pipe("pb_vert", "pba_frag", format), let pb = pipe("pb_vert", "pbb_frag", format), let mix = pipe("pb_full", "pb_mix", format), let pac = pipe("pb_vert", "pba_cut", format), let pbc = pipe("pb_vert", "pbb_cut", format) else { return false }
        if other == nil || other!.width != target.width || other!.height != target.height || other!.pixelFormat != format {
            let o = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: target.width, height: target.height, mipmapped: false); o.usage = .renderTarget; o.storageMode = .memoryless
            let z = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: target.width, height: target.height, mipmapped: false); z.usage = .renderTarget; z.storageMode = .memoryless
            other = device.makeTexture(descriptor: o); depth = device.makeTexture(descriptor: z)
        }
        let rp = MTLRenderPassDescriptor()
        rp.colorAttachments[0].texture = target; rp.colorAttachments[0].loadAction = .clear; rp.colorAttachments[0].storeAction = .store; rp.colorAttachments[0].clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0)
        rp.colorAttachments[1].texture = other; rp.colorAttachments[1].loadAction = .clear; rp.colorAttachments[1].storeAction = .dontCare; rp.colorAttachments[1].clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0)
        rp.depthAttachment.texture = depth; rp.depthAttachment.loadAction = .clear; rp.depthAttachment.storeAction = .dontCare; rp.depthAttachment.clearDepth = 1
        guard let enc = cb.makeRenderCommandEncoder(descriptor: rp) else { return false }
        enc.label = "cloud views"; enc.setCullMode(.none); enc.setFragmentSamplerState(sm, index: 0); piecesDrawn = 0
        func uniforms(_ v: View, vp m: simd_float4x4, from z0: Float, over z1: Float) -> U {
            return U(vp: m, pos: SIMD4<Float>(v.pos * inchesPerMetre, 1), right: SIMD4<Float>(v.right, 0), up: SIMD4<Float>(v.up, 0), forward: SIMD4<Float>(v.forward, 0),
                     size: SIMD4<Float>(Float(size.0), Float(size.1), tanH, tanV), p: SIMD4<Float>(grow, z0, z1, 12), q: SIMD4<Float>(1, 0, 0, 0), r: SIMD4<Float>(Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 3600)), v.pos.z - 1.9, stillAir ? 0 : 1, 0))
        }
        func say(_ u: inout U) { enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 1) }
        func pieces(_ first: Int, _ n: Int) { if n > 0 { enc.drawIndexedPrimitives(type: .triangle, indexCount: n * 6, indexType: .uint32, indexBuffer: ib, indexBufferOffset: 0, instanceCount: 1, baseVertex: first * 4, baseInstance: 0); piecesDrawn += n } }
        // Each view into its own colour of the tile. The view behind first, what it sees; then the one ahead, all of it, 12% nearer in the
        // depth test: where the first saw something clearly nearer, that is there for certain and the second is left out; last what lies
        // behind things in the first, where nothing else was drawn.
        enc.setDepthStencilState(dw)
        var ua = uniforms(views[a], vp: vp, from: 0.2, over: 0.8), ub = uniforms(views[b], vp: vp, from: 0.2, over: 0.8); ub.p.w = 12 * 1.12
        let va = views[a], vb = views[b]
        say(&ua); enc.setVertexBuffer(A.pieces, offset: 0, index: 0); enc.setFragmentTexture(A.picture, index: 0)
        enc.setRenderPipelineState(pa); pieces(0, va.front - va.edge); enc.setRenderPipelineState(pac); pieces(va.front - va.edge, va.edge)
        say(&ub); enc.setVertexBuffer(B.pieces, offset: 0, index: 0); enc.setFragmentTexture(B.picture, index: 0)
        enc.setRenderPipelineState(pb); pieces(0, vb.front - vb.edge); enc.setRenderPipelineState(pbc); pieces(vb.front - vb.edge, vb.edge)
        enc.setRenderPipelineState(pb); enc.setFragmentTexture(B.behind, index: 0); pieces(vb.front, vb.back)
        say(&ua); enc.setVertexBuffer(A.pieces, offset: 0, index: 0); enc.setRenderPipelineState(pa); enc.setFragmentTexture(A.behind, index: 0); pieces(va.front, va.back)
        var w = max(0, min(1, t / 0.6)); w = w * w * (3 - 2 * w); var m = SIMD4<Float>(w, 0, 0, 0)
        enc.setDepthStencilState(dn); enc.setRenderPipelineState(mix); enc.setFragmentBytes(&m, length: 16, index: 1); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        // the car: the picture taken at the place behind, then the one ahead over it as the camera comes to it; first what their shadows leave of the road's light
        if let (ca, cb2, ct) = carPair, let ps = pipe("pb_vert", "pbs_frag", format, blend: 2), let pc = pipe("pb_vert", "pbc_frag", format, blend: 1) {
            lock.lock(); let two: [(CarView, Held?, Float)] = [(cars[ca], held[cars[ca].view.name], ct), (cars[cb2], held[cars[cb2].view.name], ct)]; lock.unlock()
            for pass in 0..<2 {
                enc.setRenderPipelineState(pass == 0 ? ps : pc); enc.setDepthStencilState(pass == 0 ? dn : dw)
                for (k, c) in two.enumerated() {
                    guard let h = c.1 else { continue }
                    var u = uniforms(c.0.view, vp: vp * move(c.0, carNow, lean: pass == 1), from: k == 0 ? 0.1 : 0.0, over: 0.1)
                    u.q = SIMD4<Float>(pass == 0 ? (k == 0 ? 1 - ct : ct) : (k == 0 ? 1 : ct), carCrop.x, carCrop.y, 0); u.right.w = 1 / max(carCrop.z, 1e-4); u.up.w = 1 / max(carCrop.w, 1e-4); if pass == 0 { u.p.x = 0 }          // (its shadow multiplies: pieces must not lie over one another)
                    enc.setVertexBuffer(h.pieces, offset: 0, index: 0); say(&u)
                    enc.setFragmentTexture(pass == 0 ? h.behind : h.picture, index: 0); if pass == 0 { pieces(h.front, h.back) } else { pieces(0, h.front) }
                }
            }
        }
        enc.endEncoding(); return true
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

    /// The GPU's time for a frame drawn from views (seconds), from the frame's own command buffer.
    func note(gpu seconds: Double) { guard seconds > 0, seconds < 0.2 else { return }; lock.lock(); gpuSeconds += seconds; gpuFrames += 1; gpuWorst = max(gpuWorst, seconds); if gpuAll.count < 60000 { gpuAll.append(Float(seconds * 1000)) }; lock.unlock() }

    /// For drive-status.json: how many frames came from views, from the level, or waited for views; the GPU's time on the frames
    /// from views alone (the figure the box is judged by on the stretch that has views).
    var status: [String: Any] {
        lock.lock(); defer { lock.unlock() }
        let ms: Double = gpuFrames > 0 ? gpuSeconds / Double(gpuFrames) * 1000 : 0; let sorted = gpuAll.sorted()
        func at(_ q: Double) -> Double { return sorted.isEmpty ? 0 : (Double(sorted[min(sorted.count - 1, Int(Double(sorted.count) * q))]) * 1000).rounded() / 1000 }
        return ["version": 2, "views": views.count, "cars": cars.count, "state": fetchState, "framesFromViews": framesFromViews, "framesFromLevel": framesFromLevel, "framesWaitingForViews": framesWaiting, "framesWithCloudCar": framesCar,
                "gpuMsOnViewFrames": (ms * 1000).rounded() / 1000, "gpuMsMedian": at(0.5), "gpuMs95": at(0.95), "gpuMsWorstViewFrame": (gpuWorst * 1e6).rounded() / 1000, "viewFramesTimed": gpuFrames, "viewsOnGPU": held.count, "loadErrors": loadErrors,
                "lastReasonForLevel": why, "picture": [size.0, size.1], "piecesDrawn": piecesDrawn, "liveCar": liveCar]
    }
}
