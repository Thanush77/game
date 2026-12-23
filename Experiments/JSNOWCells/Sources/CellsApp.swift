// JSNOW stored-view renderer (shared by the iPhone app and the Mac check tool).
// The phone never renders the game's lighting or textures. It draws the level's plain shape once per frame; each
// pixel takes its colour from the nearest stored view ("cell") that really sees that point (inverse-depth test).
import Foundation
import Metal
import simd
import Compression
import CryptoKit

struct PackError: Error, CustomStringConvertible { let description: String }

func inflateRaw(_ src: Data, expected: Int) throws -> [UInt8] {
    var dst = [UInt8](repeating: 0, count: expected)
    let n = src.withUnsafeBytes { (s: UnsafeRawBufferPointer) -> Int in
        compression_decode_buffer(&dst, expected, s.bindMemory(to: UInt8.self).baseAddress!, src.count, nil, COMPRESSION_ZLIB)
    }
    guard n == expected else { throw PackError(description: "inflate gave \(n) bytes, expected \(expected)") }
    return dst
}

final class Pack {
    /// colour/depth: byte ranges in the package, or, when `region` is set, in that region file of a streamed level.
    struct Cell { let key: SIMD3<Int32>; let pos: SIMD3<Float>; let colour: Range<Int>; let depth: Range<Int>; var region: String? = nil }
    let data: Data; let face: Int; let grid: SIMD3<Float>; let eye: SIMD3<Float>; let cells: [SIMD3<Int32>: Cell]
    /// Set for a level split by regions.py: its stored views live in region files that arrive while playing.
    let regions: RegionStore?
    /// A level piece that moves while playing (door, lift, button): a run of corners in `moverCorners`, drawn at an offset the rules report.
    /// usualPlace: the kinds that stand where the level file puts them until something happens (doors, buttons); lifts and trains start elsewhere.
    struct Mover { let model: Int; let usualPlace: Bool; let rest: SIMD3<Float>; let first: Int; let count: Int }
    let movers: [Mover]; let moverCorners: [UInt8]; let moverFaces: [UInt8]; let moverTextures: (width: Int, height: Int, texels: [UInt8]); let moverLight: (width: Int, height: Int, values: [UInt8])
    let palette: [UInt8]; let occOrigin: SIMD3<Float>; let occDims: SIMD3<Int32>; let occ: [UInt8]; let mesh: [UInt8]; let triangles: Int; let rgba: Bool; let background: MTLClearColor; let lit: Bool; let colormap: [UInt8]
    /// A level baked by surface_bake.py: its tiles, materials and light (no stored views). nil for stored-view levels.
    let surfaceHeader: [String: Any]?

    /// url: a whole package, or the base.jsnw of a streamed level. regionCache: where a streamed level keeps its region files
    /// (default: next to base.jsnw, in regions/).
    init(url: URL, regionCache: URL? = nil) throws {
        let d = try Data(contentsOf: url, options: .mappedIfSafe)
        guard d.count > 12, d.prefix(4) == Data("JSNW".utf8) else { throw PackError(description: "not a JSNW package") }
        let b = 12 + Int(d.subdata(in: 8..<12).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) })
        guard let h = try JSONSerialization.jsonObject(with: d.subdata(in: 12..<b)) as? [String: Any] else { throw PackError(description: "bad header") }
        func floats(_ v: Any?) -> [Float] { (v as? [NSNumber] ?? []).map { $0.floatValue } }
        func ints(_ v: Any?) -> [Int] { (v as? [NSNumber] ?? []).map { $0.intValue } }
        func blob(_ v: Any?) -> Data { let r = ints(v); return d.subdata(in: (b + r[0])..<(b + r[0] + r[1])) }
        guard let o = h["occupancy"] as? [String: Any], let m = h["mesh"] as? [String: Any], let list = h["cells"] as? [[String: Any]],
              let n = (h["face"] as? NSNumber)?.intValue, let tri = (m["triangles"] as? NSNumber)?.intValue else { throw PackError(description: "missing header fields") }
        let g = floats(h["grid"]), e = floats(h["eye"]), oo = floats(o["origin"]), od = ints(o["dims"]); let gv = SIMD3<Float>(g[0], g[1], g[2])
        var cs: [SIMD3<Int32>: Cell] = [:]
        let streamed = h["streamed"] as? [String: Any]
        for c in list {
            let k = ints(c["k"]), cr = ints(c["c"]), dr = ints(c["d"]); let key = SIMD3<Int32>(Int32(k[0]), Int32(k[1]), Int32(k[2]))
            let pos = SIMD3<Float>(Float(k[0]), Float(k[1]), Float(k[2])) * gv
            if streamed != nil {
                let rc = ints(c["rc"]), rd = ints(c["rd"])
                guard let name = c["r"] as? String, rc.count == 2, rd.count == 2 else { throw PackError(description: "streamed level: a stored view has no region") }
                cs[key] = Cell(key: key, pos: pos, colour: rc[0]..<(rc[0] + rc[1]), depth: rd[0]..<(rd[0] + rd[1]), region: name)
            } else {
                cs[key] = Cell(key: key, pos: pos, colour: (b + cr[0])..<(b + cr[0] + cr[1]), depth: (b + dr[0])..<(b + dr[0] + dr[1]))
            }
        }
        regions = try streamed.map { try RegionStore(folder: regionCache ?? url.deletingLastPathComponent().appendingPathComponent("regions"), streamed: $0) }
        var mv: [Mover] = []; var mc: [UInt8] = [], mf: [UInt8] = []; var mt = (width: 0, height: 0, texels: [UInt8]()), ml = (width: 0, height: 0, values: [UInt8]())
        if let sec = h["movers"] as? [String: Any], let listed = sec["list"] as? [[String: Any]], let tx = sec["textures"] as? [String: Any], let lm = sec["lightmaps"] as? [String: Any] {
            let cn = (sec["cornerCount"] as? NSNumber)?.intValue ?? 0, fc = (sec["faceCount"] as? NSNumber)?.intValue ?? 0, ts = ints(tx["size"]), ls = ints(lm["size"])
            guard cn > 0, fc > 0, ts.count == 2, ls.count == 2, ts[0] > 0, ts[1] > 0, ls[0] > 0, ls[1] > 0, ints(sec["corners"]).count == 2, ints(sec["faces"]).count == 2, ints(tx["blob"]).count == 2, ints(lm["blob"]).count == 2
            else { throw PackError(description: "the package's moving pieces are damaged") }
            mc = try inflateRaw(blob(sec["corners"]), expected: cn * 16); mf = try inflateRaw(blob(sec["faces"]), expected: fc * 96)
            mt = (ts[0], ts[1], try inflateRaw(blob(tx["blob"]), expected: ts[0] * ts[1])); ml = (ls[0], ls[1], try inflateRaw(blob(lm["blob"]), expected: ls[0] * ls[1] * 4))
            for e in listed {
                let o = floats(e["origin"])
                guard o.count == 3, let model = (e["model"] as? NSNumber)?.intValue, let first = (e["first"] as? NSNumber)?.intValue, let count = (e["count"] as? NSNumber)?.intValue, first >= 0, count >= 0, first + count <= cn
                else { throw PackError(description: "the package's moving pieces are damaged") }
                mv.append(Mover(model: model, usualPlace: ["func_door", "func_door_secret", "func_button"].contains(e["class"] as? String ?? ""), rest: SIMD3(o[0], o[1], o[2]), first: first, count: count))
            }
        }
        movers = mv; moverCorners = mc; moverFaces = mf; moverTextures = mt; moverLight = ml
        data = d; face = n; grid = gv; eye = SIMD3(e[0], e[1], e[2]); cells = cs; palette = [UInt8](blob(h["palette"]))
        occOrigin = SIMD3(oo[0], oo[1], oo[2]); occDims = SIMD3(Int32(od[0]), Int32(od[1]), Int32(od[2]))
        occ = try inflateRaw(blob(o["blob"]), expected: (od[0] * od[1] * od[2] + 7) / 8)
        mesh = try inflateRaw(blob(m["blob"]), expected: tri * 36); triangles = tri; rgba = (h["colour"] as? String) == "rgba"
        lit = (h["colour"] as? String) == "lit"; colormap = lit ? [UInt8](blob(h["colormap"])) : []
        let bg = (h["background"] as? [NSNumber] ?? []).map { $0.doubleValue }      // colour where no surface exists (sky)
        background = bg.count == 3 ? MTLClearColor(red: bg[0], green: bg[1], blue: bg[2], alpha: 1) : MTLClearColor(red: 0, green: 0, blue: 0, alpha: 1)
        surfaceHeader = h["surface"] as? [String: Any]
    }

    /// The two compressed blobs of a stored view, or nil while its region has not arrived yet.
    func cellData(_ c: Cell) -> (colour: Data, depth: Data)? {
        guard let name = c.region else { return (data.subdata(in: c.colour), data.subdata(in: c.depth)) }
        guard let r = regions?.data(name), c.colour.upperBound <= r.count, c.depth.upperBound <= r.count else { return nil }
        return (r.subdata(in: c.colour), r.subdata(in: c.depth))
    }

    /// Regions of the stored views within `reach` lattice steps of p, nearest first.
    func regionsNear(_ p: SIMD3<Float>, reach: Int) -> [String] {
        let b = (p / grid).rounded(.toNearestOrEven); var found: [(Float, String)] = []
        for dx in -reach...reach { for dy in -reach...reach { for dz in -reach...reach {
            let key = SIMD3<Int32>(Int32(b.x) + Int32(dx), Int32(b.y) + Int32(dy), Int32(b.z) + Int32(dz))
            if let c = cells[key], let r = c.region { found.append((simd_length(c.pos - p), r)) }
        } } }
        var seen = Set<String>(); return found.sorted { $0.0 < $1.0 }.compactMap { seen.insert($0.1).inserted ? $0.1 : nil }
    }

    func isOpen(_ p: SIMD3<Float>) -> Bool {
        let v = ((p - occOrigin) / 16).rounded(.down); let x = Int(v.x), y = Int(v.y), z = Int(v.z)
        guard x >= 0, y >= 0, z >= 0, x < Int(occDims.x), y < Int(occDims.y), z < Int(occDims.z) else { return false }
        let i = x + Int(occDims.x) * (y + Int(occDims.y) * z)
        return (occ[i >> 3] >> UInt8(i & 7)) & 1 == 1
    }

    /// While the nearest stored views have not arrived: the nearest ones within three steps that have (no line-of-sight test,
    /// so it stays cheap). A rougher picture for a moment instead of an empty one.
    func standIns(_ p: SIMD3<Float>, count: Int) -> [Cell] {
        let b = (p / grid).rounded(.toNearestOrEven); var found: [(Float, Cell)] = []
        for dx in -3...3 { for dy in -3...3 { for dz in -3...3 {
            let key = SIMD3<Int32>(Int32(b.x) + Int32(dx), Int32(b.y) + Int32(dy), Int32(b.z) + Int32(dz))
            guard let c = cells[key] else { continue }
            if let r = c.region, !(regions?.has(r) ?? false) { continue }
            found.append((simd_length(c.pos - p), c))
        } } }
        found.sort { $0.0 < $1.0 }
        return found.prefix(count).map { $0.1 }
    }

    /// Nearest lattice cells within two steps, those with an open line to the camera first.
    func choose(_ p: SIMD3<Float>, count: Int) -> [Cell] {
        let b = (p / grid).rounded(.toNearestOrEven); var found: [(Int, Float, Cell)] = []
        for dx in -2...2 { for dy in -2...2 { for dz in -2...2 {
            let key = SIMD3<Int32>(Int32(b.x) + Int32(dx), Int32(b.y) + Int32(dy), Int32(b.z) + Int32(dz))
            guard let c = cells[key] else { continue }
            let d = simd_length(c.pos - p); let steps = max(Int(d / 8), 1); var clear = true
            if steps > 1 { for s in 1..<steps where !isOpen(p + (c.pos - p) * (Float(s) / Float(steps))) { clear = false; break } }
            found.append((clear ? 0 : 1, d, c))
        } } }
        found.sort { $0.0 != $1.0 ? $0.0 < $1.0 : $0.1 < $1.1 }
        return found.prefix(count).map { $0.2 }
    }
}

/// Plan milestone 6: the region files of a streamed level (made by regions.py), kept in a cache folder of at most `budget`
/// bytes. Regions arrive through `fetch` (Telegram in HALLOW; a throttled copy in the test app) and are checked by size and
/// sha256 before use. The least recently used regions leave when the cache is over budget, never one the view needs now.
final class RegionStore {
    struct Info { let bytes: Int; let sha256: String }
    let folder: URL; let infos: [String: Info]
    var budget = 1 << 30
    /// Puts region `name` into `file` and calls `done` (on any thread). Unset: only regions already in the folder are used.
    var fetch: ((_ name: String, _ file: URL, _ done: @escaping (Bool) -> Void) -> Void)?
    private let lock = NSLock()
    private var present: Set<String> = []; private var mapped: [String: Data] = [:]; private var lastUse: [String: UInt64] = [:]; private var clock: UInt64 = 0
    private var fetching: Set<String> = []; private var queue: [String] = []; private var pinned: Set<String> = []
    /// How many regions download at once (Telegram serves several files side by side faster than one after another).
    var parallel = 1
    private(set) var fetched = 0, fetchedBytes = 0, evicted = 0, notYetHere = 0, rejected = 0
    var loadFailures: Int { lock.lock(); defer { lock.unlock() }; return rejected }

    init(folder: URL, streamed: [String: Any]) throws {
        guard let list = streamed["regions"] as? [String: [String: Any]] else { throw PackError(description: "streamed level: no region list") }
        var infos: [String: Info] = [:]
        for (name, v) in list {
            guard !name.isEmpty, name != ".", name != "..", !name.contains("/"), !name.contains("\\"),
                  let n = (v["bytes"] as? NSNumber)?.intValue, n >= 0,
                  let h = v["sha256"] as? String, h.count == 64,
                  h.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) }) else { throw PackError(description: "streamed level: region \(name) incomplete or invalid") }
            infos[name] = Info(bytes: n, sha256: h)
        }
        self.folder = folder; self.infos = infos
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        // Equal length alone cannot establish that a cached region is still intact.
        for name in infos.keys where verify(name, file(name)) { present.insert(name) }
    }

    func file(_ name: String) -> URL { folder.appendingPathComponent(name + ".jsnr") }
    var bytesHere: Int { lock.lock(); defer { lock.unlock() }; return present.reduce(0) { $0 + (infos[$1]?.bytes ?? 0) } }
    func has(_ name: String) -> Bool { lock.lock(); defer { lock.unlock() }; return present.contains(name) }
    var regionsHere: Int { lock.lock(); defer { lock.unlock() }; return present.count }

    /// The region's bytes, mapped from the cache folder; nil while it has not arrived.
    func data(_ name: String) -> Data? {
        lock.lock(); defer { lock.unlock() }
        clock += 1; lastUse[name] = clock
        if let d = mapped[name] { return d }
        guard present.contains(name), let d = try? Data(contentsOf: file(name), options: .alwaysMapped) else { notYetHere += 1; return nil }
        mapped[name] = d; return d
    }

    /// Nearest first. `pinned`: the regions the current view uses; they are never evicted.
    func want(_ names: [String], pinned now: Set<String>) {
        lock.lock()
        pinned = now; var seen = Set<String>()
        queue = names.filter { infos[$0] != nil && !present.contains($0) && !fetching.contains($0) && seen.insert($0).inserted }
        lock.unlock()
        startNext()
    }

    private func startNext() {
        lock.lock()
        guard let fetch = fetch else { lock.unlock(); return }
        var start: [String] = []
        while fetching.count < max(parallel, 1), !queue.isEmpty { let n = queue.removeFirst(); fetching.insert(n); start.append(n) }
        lock.unlock()
        for name in start { begin(name, fetch) }
    }

    private func begin(_ name: String, _ fetch: (String, URL, @escaping (Bool) -> Void) -> Void) {
        let target = file(name)
        fetch(name, target) { [weak self] ok in
            guard let self = self else { return }
            let good = ok && self.verify(name, target)
            if !good { try? FileManager.default.removeItem(at: target) }
            self.lock.lock()
            self.fetching.remove(name)
            if good { self.present.insert(name); self.fetched += 1; self.fetchedBytes += self.infos[name]?.bytes ?? 0; self.clock += 1; self.lastUse[name] = self.clock } else { self.rejected += 1 }
            self.lock.unlock()
            if good { self.evictIfNeeded() }
            self.startNext()
        }
    }

    private func verify(_ name: String, _ url: URL) -> Bool {
        guard let info = infos[name], let d = try? Data(contentsOf: url, options: .alwaysMapped), d.count == info.bytes else { return false }
        return SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined() == info.sha256
    }

    private func evictIfNeeded() {
        lock.lock(); defer { lock.unlock() }
        var used = present.reduce(0) { $0 + (infos[$1]?.bytes ?? 0) }
        for name in present.sorted(by: { (lastUse[$0] ?? 0) < (lastUse[$1] ?? 0) }) {
            if used <= budget { break }
            if pinned.contains(name) || fetching.contains(name) { continue }
            present.remove(name); mapped[name] = nil; try? FileManager.default.removeItem(at: file(name))
            used -= infos[name]?.bytes ?? 0; evicted += 1
        }
    }
}

struct CellUniforms {
    var vp: simd_float4x4
    var cell: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>)
    var params: SIMD4<Float>          // cells in use, colour face size, depth tolerance, depth face size
    var extra: SIMD4<Float>           // x: 0 palette numbers, 1 full colour, 2 texel + light row; y: flash lights in use
    var lights: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>)      // xyz, radius
    var lightMin: SIMD4<Float>
    var tintMul: SIMD4<Float>         // screen tint (damage, pickups, liquids): colour*mul + add
    var tintAdd: SIMD4<Float>
    /// Day, night and weather over the baked light (open world): sun multiplier + wind, sky multiplier + glow, fog colour +
    /// density per inch, eye + time, (wetness, lightning, on, 0). All zero: the stored colours are drawn as baked.
    var atmo: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>) = (.zero, .zero, .zero, .zero, .zero)
}

struct ViewCamera {
    var eye: SIMD3<Float>; var yaw: Float; var pitchUp: Float      // radians
    /// Tilt about the line of sight, the game's own sign (it tilts the view when the player is hit, and lays it on its side when the player dies).
    var roll: Float = 0
    var forward: SIMD3<Float> { SIMD3(cos(yaw) * cos(pitchUp), sin(yaw) * cos(pitchUp), sin(pitchUp)) }
    var right: SIMD3<Float> { SIMD3(sin(yaw), -cos(yaw), 0) }
    /// Pixel (x, y) = (xc + xs*right/forward, yc - ys*up/forward), pixel centres at whole numbers: the game's own convention.
    /// How far the camera sees (inches). The open world raises it: from the air the valley's far side is 2-3 km away.
    static var farPlane: Float = 16384
    func matrix(width: Float, height: Float, xs: Float, ys: Float, xc: Float, yc: Float, near: Float = 2, far: Float = ViewCamera.farPlane) -> simd_float4x4 {
        let f = forward, r0 = right, u0 = simd_cross(r0, f); let r = r0 * cos(roll) - u0 * sin(roll), u = u0 * cos(roll) + r0 * sin(roll)
        let view = simd_float4x4(rows: [SIMD4(r, -simd_dot(r, eye)), SIMD4(u, -simd_dot(u, eye)), SIMD4(f, -simd_dot(f, eye)), SIMD4(0, 0, 0, 1)])
        let proj = simd_float4x4(rows: [SIMD4(2 * xs / width, 0, 2 * (xc + 0.5) / width - 1, 0), SIMD4(0, 2 * ys / height, 1 - 2 * (yc + 0.5) / height, 0),
                                        SIMD4(0, 0, far / (far - near), -far * near / (far - near)), SIMD4(0, 0, 1, 0)])
        return proj * view
    }
}

let shaderSource = """
#include <metal_stdlib>
using namespace metal;
struct U { float4x4 vp; float4 cell[6]; float4 params; float4 extra; float4 lights[4]; float4 lightMin; float4 tintMul; float4 tintAdd; float4 atmo[5]; };
struct V { float4 position [[position]]; float3 world; };
constant float3 F[6] = { float3(1,0,0), float3(0,1,0), float3(-1,0,0), float3(0,-1,0), float3(0,0,1), float3(0,0,-1) };
constant float3 R[6] = { float3(0,-1,0), float3(1,0,0), float3(0,1,0), float3(-1,0,0), float3(0,-1,0), float3(0,-1,0) };
constant float3 Up[6] = { float3(0,0,1), float3(0,0,1), float3(0,0,1), float3(0,0,1), float3(-1,0,0), float3(1,0,0) };
vertex V v_main(uint vid [[vertex_id]], const device packed_float3 *verts [[buffer(0)]], constant U &u [[buffer(1)]]) {
    V o; float3 w = float3(verts[vid]); o.world = w; o.position = u.vp * float4(w, 1.0); return o;
}
fragment float4 f_main(V in [[stage_in]], constant U &u [[buffer(1)]], array<texture2d_array<float>, 6> invDepth [[texture(0)]],
                       array<texture2d_array<float>, 6> colour [[texture(6)]], texture2d<float> palette [[texture(12)]], texture2d<float> litPalette [[texture(13)]], sampler lin [[sampler(0)]]) {
    float3 nrm = float3(0.0, 0.0, 1.0);
    if (u.extra.y > 0.5) nrm = normalize(cross(dfdx(in.world), dfdy(in.world)));      // surface direction, needed only while a flash light is on
    int count = int(u.params.x); float nc = u.params.y, tol = u.params.z, nd = u.params.w; float best = 1e9; int pick = 0;
    // 1. Which stored view really sees this point? One distance sample per candidate; stop at the first that matches.
    for (int k = 0; k < count; k++) {
        float3 rel = in.world - u.cell[k].xyz; float3 ar = abs(rel); int face;
        if (ar.x >= ar.y && ar.x >= ar.z) face = rel.x > 0.0 ? 0 : 2; else if (ar.y >= ar.z) face = rel.y > 0.0 ? 1 : 3; else face = rel.z > 0.0 ? 4 : 5;
        float t = dot(rel, F[face]); float2 ab = float2(dot(rel, R[face]), dot(rel, Up[face])) / t;
        float2 pd = float2(ab.x * (nd * 0.5 - 1.0) + (nd * 0.5 - 0.5), (nd * 0.5 - 0.5) - ab.y * (nd * 0.5 - 1.0));
        float s = invDepth[k].sample(lin, (pd + 0.5) / nd, uint(face), level(0.0)).r;      // linear in screen space: exact on flat surfaces
        float err = s > 0.0 ? abs(1.0 / s - t) / t : 1e8;
        if (err < best) { best = err; pick = k; }          // if no view matches exactly, the closest one is used
        if (err <= tol) break;
    }
    // 2. Colour from that one view only.
    float3 rel = in.world - u.cell[pick].xyz; float3 ar = abs(rel); int face;
    if (ar.x >= ar.y && ar.x >= ar.z) face = rel.x > 0.0 ? 0 : 2; else if (ar.y >= ar.z) face = rel.y > 0.0 ? 1 : 3; else face = rel.z > 0.0 ? 4 : 5;
    float t = dot(rel, F[face]); float2 ab = float2(dot(rel, R[face]), dot(rel, Up[face])) / t;
    float2 pc = float2(ab.x * (nc * 0.5 - 1.0) + (nc * 0.5 - 0.5), (nc * 0.5 - 0.5) - ab.y * (nc * 0.5 - 1.0));
    int2 texel = clamp(int2(round(pc)), int2(0), int2(int(nc) - 1));
    float3 c;
    if (u.extra.x > 1.5) {                                  // the game's own lighting rule: flash lights lower the light row, a table gives the colour
        float2 tr = colour[pick].read(uint2(texel), uint(face)).rg; uint ti = uint(tr.x * 255.0 + 0.5), row = uint(tr.y * 255.0 + 0.5);
        if (row > 63u) c = palette.read(uint2(ti, 0u)).rgb;
        else {
            float add = 0.0;
            for (int l = 0; l < int(u.extra.y); l++) {
                float3 w = u.lights[l].xyz - in.world; float pdist = dot(w, nrm); float rad = u.lights[l].w - abs(pdist); float inpl = length(w - nrm * pdist);
                if (rad - u.lightMin[l] > inpl) add += rad - inpl;
            }
            c = litPalette.read(uint2(ti, uint(max(float(row) * 256.0 + 128.0 - 64.0 * add, 64.0) / 256.0))).rgb;
        }
    } else if (u.extra.x > 0.5 && u.atmo[4].z > 0.5) {
        // Open world: alpha says what the surface is and how much of its light is direct sun (ow_bake.py encode_alpha).
        float a = colour[pick].read(uint2(texel), uint(face)).a * 255.0; float2 uv = (pc + 0.5) / nc; float time = u.atmo[3].w;
        int kind; float share;
        if (a > 254.5) { kind = 3; share = 0.0; } else if (a > 191.5) { kind = 2; share = (a - 192.0) / 62.0; } else if (a > 127.5) { kind = 1; share = (a - 128.0) / 63.0; } else { kind = 0; share = a / 127.0; }
        if (kind == 1) { float ph = time * 2.3 + dot(in.world.xy, float2(0.011, 0.013)); uv += float2(sin(ph) + 0.5 * sin(ph * 2.7 + 1.3), 0.6 * cos(ph * 1.7)) * (u.atmo[0].w * 1.4 / nc); }
        if (kind == 2) { float ph = time * 1.6 + dot(in.world.xy, float2(0.05, 0.037)); uv += float2(sin(ph), cos(ph * 1.3 + 0.7)) * (1.3 / nc); }
        float3 s = colour[pick].sample(lin, uv, uint(face), level(0.0)).rgb; float3 l = s * s;
        l *= mix(u.atmo[1].rgb, u.atmo[0].rgb, share);
        if (kind == 3) l += float3(1.0, 0.6, 0.26) * u.atmo[1].w;
        if (kind == 2) l += u.atmo[2].rgb * 0.22 * (1.0 + 0.3 * sin(time * 3.0 + in.world.x * 0.02));
        else l *= 1.0 - 0.22 * u.atmo[4].x;
        l += u.atmo[4].y * 0.3;
        float f = 1.0 - exp(-length(in.world - u.atmo[3].xyz) * u.atmo[2].w); l = mix(l, u.atmo[2].rgb, f);
        c = sqrt(max(l, 0.0));
    } else if (u.extra.x > 0.5) c = colour[pick].sample(lin, (pc + 0.5) / nc, uint(face), level(0.0)).rgb;
    else c = palette.read(uint2(uint(colour[pick].read(uint2(texel), uint(face)).r * 255.0 + 0.5), 0u)).rgb;
    return float4(c * u.tintMul.rgb + u.tintAdd.rgb, 1.0);
}
"""

let moverShaderSource = """
#include <metal_stdlib>
using namespace metal;
struct MU { float4x4 vp; float4 origin; float4 eye; float4 extra; float4 lights[4]; float4 lightMin; float4 tintMul; float4 tintAdd; };
struct MV { float4 position [[position]]; float3 local; float3 world; uint face [[flat]]; };
vertex MV mv_main(uint vid [[vertex_id]], const device float4 *corners [[buffer(0)]], constant MU &u [[buffer(1)]], const device float *faces [[buffer(2)]]) {
    MV o; float4 c = corners[vid]; uint f = uint(c.w); const device float *F = faces + f * 24;
    o.local = c.xyz; o.world = c.xyz + u.origin.xyz; o.face = f; o.position = u.vp * float4(o.world, 1.0);
    if (dot(float3(F[8], F[9], F[10]), u.eye.xyz - u.origin.xyz) - F[11] <= 0.01) o.position = float4(0.0, 0.0, 2.0, 1.0);      // seen from behind: not drawn
    return o;
}
fragment float4 mf_main(MV in [[stage_in]], constant MU &u [[buffer(1)]], const device float *faces [[buffer(2)]], texture2d<uint> tex [[texture(0)]], texture2d<float> lm [[texture(1)]],
                        texture2d<float> palette [[texture(2)]], texture2d<float> litPalette [[texture(3)]]) {
    const device float *F = faces + in.face * 24; float3 P = in.local;
    float s = dot(P, float3(F[0], F[1], F[2])) + F[3], t = dot(P, float3(F[4], F[5], F[6])) + F[7];
    float tx = F[12], ty = F[13], tw = F[14], th = F[15]; int kind = int(F[22]);
    float fs = floor(s), ft = floor(t); float ms = clamp(fs - tw * floor(fs / tw), 0.0, tw - 1.0), mt = clamp(ft - th * floor(ft / th), 0.0, th - 1.0);
    uint texel = tex.read(uint2(uint(tx + ms), uint(ty + mt))).r; float row = 255.0;
    if (kind == 1) row = 63.0;
    else if (kind == 0) {
        float lx = F[16], ly = F[17], lw = F[18], lh = F[19];
        float a = clamp((s - F[20]) / 16.0, 0.0, lw - 1.0), b = clamp((t - F[21]) / 16.0, 0.0, lh - 1.0);
        float a0 = min(floor(a), max(lw - 2.0, 0.0)), b0 = min(floor(b), max(lh - 2.0, 0.0)); float fa = a - a0, fb = b - b0;
        float a1 = min(a0 + 1.0, lw - 1.0), b1 = min(b0 + 1.0, lh - 1.0);
        float l00 = lm.read(uint2(uint(lx + a0), uint(ly + b0))).r, l10 = lm.read(uint2(uint(lx + a1), uint(ly + b0))).r;
        float l01 = lm.read(uint2(uint(lx + a0), uint(ly + b1))).r, l11 = lm.read(uint2(uint(lx + a1), uint(ly + b1))).r;
        float lightValue = (l00 * (1.0 - fa) * (1.0 - fb) + l10 * fa * (1.0 - fb) + l01 * (1.0 - fa) * fb + l11 * fa * fb) * 264.0;
        row = clamp(floor(max((65280.0 - lightValue) / 4.0, 64.0) / 256.0), 0.0, 63.0);
    }
    float3 c;
    if (row > 63.5) c = palette.read(uint2(texel, 0u)).rgb;
    else {
        float3 nrm = float3(F[8], F[9], F[10]); float add = 0.0;
        for (int l = 0; l < int(u.extra.y); l++) {
            float3 w = u.lights[l].xyz - in.world; float pdist = dot(w, nrm); float rad = u.lights[l].w - abs(pdist); float inpl = length(w - nrm * pdist);
            if (rad - u.lightMin[l] > inpl) add += rad - inpl;
        }
        c = litPalette.read(uint2(texel, uint(max(row * 256.0 + 128.0 - 64.0 * add, 64.0) / 256.0))).rgb;
    }
    return float4(c * u.tintMul.rgb + u.tintAdd.rgb, 1.0);
}
"""
struct MoverUniforms {
    var vp: simd_float4x4; var origin: SIMD4<Float>; var eye: SIMD4<Float>; var extra: SIMD4<Float>
    var lights: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>); var lightMin: SIMD4<Float>; var tintMul: SIMD4<Float>; var tintAdd: SIMD4<Float>
}

final class CellRenderer {
    let device: MTLDevice; let queue: MTLCommandQueue; let pack: Pack
    let vertexBuffer: MTLBuffer; let paletteTexture: MTLTexture; let sampler: MTLSamplerState; let depthState: MTLDepthStencilState
    private let library: MTLLibrary; private var pipelines: [UInt: MTLRenderPipelineState] = [:]
    // Stored views in memory. The least recently USED ones give their textures back to a small pool, and new views are written
    // into pooled textures: no texture is created or freed while playing once the cache is full (creating and freeing stalled frames).
    private var cache: [SIMD3<Int32>: (MTLTexture, MTLTexture)] = [:]; private var used: [SIMD3<Int32>: Int] = [:]; private var tick = 0; private var pool: [(MTLTexture, MTLTexture)] = []
    private var loading: Set<SIMD3<Int32>> = []; private var focus = SIMD3<Float>(0, 0, 0)
    private let lock = NSLock(); private let loader = DispatchQueue(label: "jsnow.cells.loader", qos: .utility)
    // Up to six stored views per pixel; most pixels stop at the first.
    var cellCount = 6; var tolerance: Float = 0.02; private(set) var lastCellsUsed = 0
    /// Frames drawn from stand-in views because the nearest ones had not arrived from Telegram yet.
    private(set) var lastStandIn = false, standInFrames = 0
    private var target: (MTLTexture, MTLTexture)?
    private var timing: (MTLTexture, MTLTexture)?
    private var litPalette: MTLTexture?; var lights: [[Float]] = []        // flash lights for the next frame: x, y, z, radius, minimum
    var tintMul = SIMD4<Float>(1, 1, 1, 1); var tintAdd = SIMD4<Float>(0, 0, 0, 0)
    var atmo: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>) = (.zero, .zero, .zero, .zero, .zero)
    /// Seconds ahead along the camera's movement whose regions are asked for early (galloping needs more).
    var lookahead: Float = 2
    /// Drawn in the same pass after the world, against the same depth: the gun, monsters and other moving things.
    var overlay: ((MTLRenderCommandEncoder, simd_float4x4, MTLPixelFormat) -> Void)?
    /// Set for a level baked by surface_bake.py: it draws the level instead of stored views (Surface.swift).
    var surface: SurfaceWorld?
    /// Where the level's moving pieces are right now: model number -> offset, as the rules report it. A piece that is not listed is not drawn.
    /// nil = nobody is reporting (check views, free walk): doors and buttons are drawn where the level file puts them.
    var moverPlaces: [Int: SIMD3<Float>]?
    /// Things the rules show that are small files in the level format (health and ammunition boxes): which file, and where.
    var boxes: [(model: String, origin: SIMD3<Float>)] = []
    /// Reads such a file and turns it into corners, face records and two sheets. Set by the app, which has the game's files.
    var boxSource: ((String) -> (corners: [Float], faces: [Float], textures: (Int, Int, [UInt8]), light: (Int, Int, [Float]))?)?
    /// Faces in the level's own format, ready to draw: corners, face records, texture sheet, light sheet.
    private struct Piece { let corners: MTLBuffer; let faces: MTLBuffer; let textures: MTLTexture; let light: MTLTexture; let count: Int }
    private var moverPipelines: [UInt: MTLRenderPipelineState] = [:]; private var moverLibrary: MTLLibrary?
    private var moverPiece: Piece?; private var boxPieces: [String: Piece?] = [:]

    init(device: MTLDevice, pack: Pack) throws {
        self.device = device; self.pack = pack
        guard let q = device.makeCommandQueue(), let vb = pack.mesh.withUnsafeBytes({ device.makeBuffer(bytes: $0.baseAddress!, length: $0.count, options: []) })
        else { throw PackError(description: "Metal setup") }
        queue = q; vertexBuffer = vb; library = try device.makeLibrary(source: shaderSource, options: nil)
        let pd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm, width: 256, height: 1, mipmapped: false)
        guard let pt = device.makeTexture(descriptor: pd) else { throw PackError(description: "palette texture") }
        var rgba = [UInt8](repeating: 255, count: 1024); if pack.palette.count >= 768 { for i in 0..<256 { for c in 0..<3 { rgba[4 * i + c] = pack.palette[3 * i + c] } } }
        pt.replace(region: MTLRegionMake2D(0, 0, 256, 1), mipmapLevel: 0, withBytes: rgba, bytesPerRow: 1024); paletteTexture = pt
        if pack.lit, pack.colormap.count >= 16384, let lt = device.makeTexture(descriptor: MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm, width: 256, height: 64, mipmapped: false)) {
            var table = [UInt8](repeating: 255, count: 256 * 64 * 4)
            for i in 0..<16384 { let p = Int(pack.colormap[i]); for c in 0..<3 { table[4 * i + c] = pack.palette[3 * p + c] } }
            lt.replace(region: MTLRegionMake2D(0, 0, 256, 64), mipmapLevel: 0, withBytes: table, bytesPerRow: 1024); litPalette = lt
        }
        let sd = MTLSamplerDescriptor(); sd.minFilter = .linear; sd.magFilter = .linear; sd.sAddressMode = .clampToEdge; sd.tAddressMode = .clampToEdge
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .less; dd.isDepthWriteEnabled = true
        guard let s = device.makeSamplerState(descriptor: sd), let ds = device.makeDepthStencilState(descriptor: dd) else { throw PackError(description: "states") }
        sampler = s; depthState = ds
        fillPool()
        moverLibrary = try device.makeLibrary(source: moverShaderSource, options: nil)
        if !pack.movers.isEmpty {
            moverPiece = try pack.moverCorners.withUnsafeBytes { c in try pack.moverFaces.withUnsafeBytes { f in try pack.moverLight.values.withUnsafeBytes { l in
                try piece(corners: c, faces: f, textures: (pack.moverTextures.width, pack.moverTextures.height, pack.moverTextures.texels), light: (pack.moverLight.width, pack.moverLight.height, l)) } } }
        }
    }

    private func piece(corners: UnsafeRawBufferPointer, faces: UnsafeRawBufferPointer, textures: (Int, Int, [UInt8]), light: (Int, Int, UnsafeRawBufferPointer)) throws -> Piece {
        let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r8Uint, width: textures.0, height: textures.1, mipmapped: false), ld = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r32Float, width: light.0, height: light.1, mipmapped: false)
        guard corners.count >= 48, faces.count >= 96, textures.2.count == textures.0 * textures.1, light.2.count == light.0 * light.1 * 4,
              let cb = device.makeBuffer(bytes: corners.baseAddress!, length: corners.count, options: []), let fb = device.makeBuffer(bytes: faces.baseAddress!, length: faces.count, options: []),
              let tt = device.makeTexture(descriptor: td), let lt = device.makeTexture(descriptor: ld) else { throw PackError(description: "moving pieces: GPU setup") }
        tt.replace(region: MTLRegionMake2D(0, 0, textures.0, textures.1), mipmapLevel: 0, withBytes: textures.2, bytesPerRow: textures.0)
        lt.replace(region: MTLRegionMake2D(0, 0, light.0, light.1), mipmapLevel: 0, withBytes: light.2.baseAddress!, bytesPerRow: light.0 * 4)
        return Piece(corners: cb, faces: fb, textures: tt, light: lt, count: corners.count / 16)
    }

    private func moverPipeline(_ format: MTLPixelFormat) throws -> MTLRenderPipelineState {
        if let p = moverPipelines[format.rawValue] { return p }
        guard let library = moverLibrary else { throw PackError(description: "moving pieces: no shader") }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: "mv_main"); d.fragmentFunction = library.makeFunction(name: "mf_main")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        let p = try device.makeRenderPipelineState(descriptor: d); moverPipelines[format.rawValue] = p; return p
    }

    /// Doors, lifts and buttons, in the same pass as the world and against the same depth.
    private func encodeMovers(_ enc: MTLRenderCommandEncoder, world u: CellUniforms, eye: SIMD3<Float>, format: MTLPixelFormat) throws {
        var started = false; var bound: MTLBuffer?
        func draw(_ p: Piece, first: Int, count: Int, at place: SIMD3<Float>) throws {
            if !started {
                enc.setRenderPipelineState(try moverPipeline(format)); enc.setDepthStencilState(depthState); enc.setCullMode(.none)
                enc.setFragmentTexture(paletteTexture, index: 2); enc.setFragmentTexture(litPalette ?? paletteTexture, index: 3); started = true
            }
            if bound !== p.corners {
                enc.setVertexBuffer(p.corners, offset: 0, index: 0); enc.setVertexBuffer(p.faces, offset: 0, index: 2); enc.setFragmentBuffer(p.faces, offset: 0, index: 2)
                enc.setFragmentTexture(p.textures, index: 0); enc.setFragmentTexture(p.light, index: 1); bound = p.corners
            }
            var mu = MoverUniforms(vp: u.vp, origin: SIMD4(place, 0), eye: SIMD4(eye, 1), extra: SIMD4(2, u.extra.y, 0, 0), lights: u.lights, lightMin: u.lightMin, tintMul: tintMul, tintAdd: tintAdd)
            enc.setVertexBytes(&mu, length: MemoryLayout<MoverUniforms>.stride, index: 1); enc.setFragmentBytes(&mu, length: MemoryLayout<MoverUniforms>.stride, index: 1)
            enc.drawPrimitives(type: .triangle, vertexStart: first, vertexCount: count)
        }
        if let p = moverPiece {
            for m in pack.movers where m.count > 0 {
                if let reported = moverPlaces { if let place = reported[m.model] { try draw(p, first: m.first, count: m.count, at: place) } }
                else if m.usualPlace { try draw(p, first: m.first, count: m.count, at: m.rest) }
            }
        }
        for b in boxes {
            if boxPieces[b.model] == nil {
                // First time this kind of box is seen: read its file once. A file that cannot be used is remembered as such and not tried again.
                var made: Piece?
                if let d = boxSource?(b.model) {
                    made = try? d.corners.withUnsafeBytes { c in try d.faces.withUnsafeBytes { f in try d.light.2.withUnsafeBytes { l in try piece(corners: c, faces: f, textures: d.textures, light: (d.light.0, d.light.1, l)) } } }
                }
                boxPieces[b.model] = .some(made)
            }
            if let p = boxPieces[b.model] ?? nil { try draw(p, first: 0, count: p.count, at: b.origin) }
        }
    }

    /// Every texture pair this renderer will hold is made here, before play, and written once. Making a texture while frames were
    /// being drawn was the last thing that made frames late (first walk through a large level, phone run 20261205-000438).
    private func fillPool() {
        let n = pack.face, zero = [UInt8](repeating: 0, count: n * n * 4)
        func make(_ format: MTLPixelFormat, _ size: Int) -> MTLTexture? {
            let d = MTLTextureDescriptor(); d.textureType = .type2DArray; d.pixelFormat = format; d.width = n; d.height = n; d.arrayLength = 6; d.usage = .shaderRead
            guard let t = device.makeTexture(descriptor: d) else { return nil }
            for slice in 0..<6 { t.replace(region: MTLRegionMake2D(0, 0, n, n), mipmapLevel: 0, slice: slice, withBytes: zero, bytesPerRow: n * size, bytesPerImage: n * n * size) }
            return t
        }
        for _ in 0..<(min(pack.cells.count, 96) + 4) {
            guard let d = make(.r16Float, 2), let c = pack.rgba ? make(.rgba8Unorm, 4) : (pack.lit ? make(.rg8Unorm, 2) : make(.r8Unorm, 1)) else { break }
            pool.append((d, c))
        }
    }

    private func pipeline(_ format: MTLPixelFormat) throws -> MTLRenderPipelineState {
        if let p = pipelines[format.rawValue] { return p }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: "v_main"); d.fragmentFunction = library.makeFunction(name: "f_main")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        let p = try device.makeRenderPipelineState(descriptor: d); pipelines[format.rawValue] = p; return p
    }

    private func makeTextures(_ c: Pack.Cell, reuse: (MTLTexture, MTLTexture)? = nil) throws -> (MTLTexture, MTLTexture) {
        let n = pack.face
        guard let blobs = pack.cellData(c) else { throw PackError(description: "stored view not downloaded yet") }
        let col = try inflateRaw(blobs.colour, expected: (pack.rgba ? 24 : (pack.lit ? 12 : 6)) * n * n), dep = try inflateRaw(blobs.depth, expected: 12 * n * n)
        func make(_ format: MTLPixelFormat, _ bytes: [UInt8], _ size: Int, _ old: MTLTexture?) throws -> MTLTexture {
            var t = old
            if t == nil {
                let d = MTLTextureDescriptor(); d.textureType = .type2DArray; d.pixelFormat = format; d.width = n; d.height = n; d.arrayLength = 6; d.usage = .shaderRead
                t = device.makeTexture(descriptor: d)
            }
            guard let texture = t else { throw PackError(description: "cell texture") }
            bytes.withUnsafeBytes { p in
                for s in 0..<6 { texture.replace(region: MTLRegionMake2D(0, 0, n, n), mipmapLevel: 0, slice: s, withBytes: p.baseAddress! + s * n * n * size, bytesPerRow: n * size, bytesPerImage: n * n * size) }
            }
            return texture
        }
        let d = try make(.r16Float, dep, 2, reuse?.0)
        return (d, pack.rgba ? try make(.rgba8Unorm, col, 4, reuse?.1) : (pack.lit ? try make(.rg8Unorm, col, 2, reuse?.1) : try make(.r8Unorm, col, 1, reuse?.1)))
    }

    /// Textures of a cell if they are ready. Missing ones are decoded in the background (or at once when `wait` is set).
    private func textures(_ c: Pack.Cell, wait: Bool) -> (MTLTexture, MTLTexture)? {
        lock.lock(); defer { lock.unlock() }
        if let t = cache[c.key] { used[c.key] = tick; return t }
        if wait {
            let spare = pool.popLast()
            guard let t = try? makeTextures(c, reuse: spare) else { if let s = spare { pool.append(s) }; return nil }
            store(c.key, t); return t
        }
        if !loading.contains(c.key) {
            loading.insert(c.key)
            loader.async { [weak self] in
                guard let self = self else { return }
                // By the time this job runs the camera may be far away (fast travel): then the view is not loaded at all.
                self.lock.lock(); let near = simd_length(c.pos - self.focus) <= 3 * simd_reduce_max(self.pack.grid); let spare = near ? self.pool.popLast() : nil
                if !near { self.loading.remove(c.key) }
                self.lock.unlock()
                guard near else { return }
                let t = try? self.makeTextures(c, reuse: spare)
                self.lock.lock(); self.loading.remove(c.key)
                if let t = t { self.store(c.key, t) } else if let s = spare { self.pool.append(s) }
                self.lock.unlock()
            }
        }
        return nil
    }

    private func store(_ key: SIMD3<Int32>, _ t: (MTLTexture, MTLTexture)) {       // call with the lock held
        cache[key] = t; used[key] = tick
        while cache.count > 96 {
            guard let old = used.min(by: { $0.value < $1.value })?.key, old != key else { break }
            used[old] = nil; if let freed = cache.removeValue(forKey: old), pool.count < 12 { pool.append(freed) }
        }
    }

    private var lastAsk: (eye: SIMD3<Float>, time: Double)?
    func prefetch(around eye: SIMD3<Float>) {
        if let s = surface {
            let now = ProcessInfo.processInfo.systemUptime; var ahead = eye
            if let last = lastAsk, now > last.time { ahead = eye + (eye - last.eye) / Float(now - last.time) * max(lookahead, 4) }
            lastAsk = (eye, now); s.prefetch(eye: eye, ahead: ahead); return
        }
        lock.lock(); focus = eye; lock.unlock()
        if let store = pack.regions {
            // Plan milestone 6: the regions of the views in reach are needed now; then the ring around them; then the ring
            // two seconds ahead along the way the camera is moving.
            let now = ProcessInfo.processInfo.systemUptime; var ahead = eye
            if let last = lastAsk, now > last.time { ahead = eye + (eye - last.eye) / Float(now - last.time) * lookahead }
            lastAsk = (eye, now)
            let needed = pack.regionsNear(eye, reach: 2)
            let mid = eye + (ahead - eye) * 0.5
            store.want(needed + pack.regionsNear(eye, reach: 3) + pack.regionsNear(mid, reach: 3) + pack.regionsNear(ahead, reach: 3), pinned: Set(needed))
        }
        for c in pack.choose(eye, count: 24) { _ = textures(c, wait: false) }
    }

    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, format: MTLPixelFormat, wait: Bool) throws {
        let probe = GPUProbe.mode
        defer { if probe != 1 { overlay?(enc, vp, format) } }
        if let s = surface {
            lastCellsUsed = 0; lastStandIn = false
            if probe != 2 { for _ in 0..<GPUProbe.copies { try s.encode(enc, vp: vp, eye: eye, format: format, atmo: atmo, tintMul: tintMul, tintAdd: tintAdd) } }
            return
        }
        lock.lock(); tick += 1; focus = eye; lock.unlock()
        var ready: [(Pack.Cell, MTLTexture, MTLTexture)] = []
        for c in pack.choose(eye, count: wait ? cellCount : cellCount + 4) where ready.count < cellCount {
            if let t = textures(c, wait: wait) { ready.append((c, t.0, t.1)) }
        }
        lastCellsUsed = ready.count; lastStandIn = false
        if ready.count < 2, pack.regions != nil {
            for c in pack.standIns(eye, count: cellCount + 4) where ready.count < cellCount && !ready.contains(where: { $0.0.key == c.key }) {
                if let t = textures(c, wait: false) { ready.append((c, t.0, t.1)); lastStandIn = true }
            }
            if lastStandIn { standInFrames += 1 }
        }
        guard !ready.isEmpty else { return }
        var pos = [SIMD4<Float>](repeating: .zero, count: 6); for (i, r) in ready.enumerated() { pos[i] = SIMD4(r.0.pos, 1) }
        var u = CellUniforms(vp: vp, cell: (pos[0], pos[1], pos[2], pos[3], pos[4], pos[5]), params: SIMD4(Float(ready.count), Float(pack.face), tolerance, Float(pack.face)), extra: SIMD4(pack.rgba ? 1 : (pack.lit ? 2 : 0), Float(min(lights.count, 4)), 0, 0), lights: (.zero, .zero, .zero, .zero), lightMin: .zero, tintMul: tintMul, tintAdd: tintAdd, atmo: atmo)
        for (i, l) in lights.prefix(4).enumerated() where l.count >= 5 {
            let v = SIMD4<Float>(l[0], l[1], l[2], l[3]); u.lightMin[i] = l[4]
            switch i { case 0: u.lights.0 = v; case 1: u.lights.1 = v; case 2: u.lights.2 = v; default: u.lights.3 = v }
        }
        enc.setRenderPipelineState(try pipeline(format)); enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        enc.setVertexBuffer(vertexBuffer, offset: 0, index: 0)
        enc.setVertexBytes(&u, length: MemoryLayout<CellUniforms>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<CellUniforms>.stride, index: 1)
        for i in 0..<6 { let r = ready[min(i, ready.count - 1)]; enc.setFragmentTexture(r.1, index: i); enc.setFragmentTexture(r.2, index: 6 + i) }
        enc.setFragmentTexture(paletteTexture, index: 12); enc.setFragmentTexture(litPalette ?? paletteTexture, index: 13); enc.setFragmentSamplerState(sampler, index: 0)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: pack.triangles * 3)
        try encodeMovers(enc, world: u, eye: eye, format: format)
    }

    /// Draw one frame off screen at a display size and return the GPU time it took, in seconds.
    func timeFrame(camera: ViewCamera, width: Int, height: Int, verticalFOVDegrees: Float) throws -> Double {
        if timing == nil || timing!.0.width != width || timing!.0.height != height {
            let c = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .bgra8Unorm, width: width, height: height, mipmapped: false); c.usage = .renderTarget; c.storageMode = .private
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: width, height: height, mipmapped: false); d.usage = .renderTarget; d.storageMode = .private
            guard let ct = device.makeTexture(descriptor: c), let dt = device.makeTexture(descriptor: d) else { throw PackError(description: "timing target") }
            timing = (ct, dt)
        }
        let pass = MTLRenderPassDescriptor(); pass.colorAttachments[0].texture = timing!.0; pass.colorAttachments[0].loadAction = .clear; pass.colorAttachments[0].storeAction = .store
        pass.colorAttachments[0].clearColor = pack.background
        pass.depthAttachment.texture = timing!.1; pass.depthAttachment.loadAction = .clear; pass.depthAttachment.clearDepth = 1; pass.depthAttachment.storeAction = .dontCare
        guard let cb = queue.makeCommandBuffer(), let enc = cb.makeRenderCommandEncoder(descriptor: pass) else { throw PackError(description: "timing encoder") }
        let s = Float(height) / 2 / tan(verticalFOVDegrees * .pi / 360)
        try encode(enc, vp: camera.matrix(width: Float(width), height: Float(height), xs: s, ys: s, xc: Float(width) / 2 - 0.5, yc: Float(height) / 2 - 0.5), eye: camera.eye, format: .bgra8Unorm, wait: true)
        enc.endEncoding(); cb.commit(); cb.waitUntilCompleted()
        guard cb.status == .completed else { throw PackError(description: "frame timing failed: \(cb.error?.localizedDescription ?? "GPU command did not complete")") }
        return cb.gpuEndTime - cb.gpuStartTime
    }

    /// Render one view off screen with the game's own camera model and return its pixels as RGB (for the image gate).
    func capture(camera: ViewCamera, width: Int, height: Int, xs: Float, ys: Float, xc: Float, yc: Float) throws -> [UInt8] {
        if target == nil || target!.0.width != width || target!.0.height != height {
            let c = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .bgra8Unorm, width: width, height: height, mipmapped: false); c.usage = [.renderTarget, .shaderRead]
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: width, height: height, mipmapped: false); d.usage = .renderTarget; d.storageMode = .private
            guard let ct = device.makeTexture(descriptor: c), let dt = device.makeTexture(descriptor: d) else { throw PackError(description: "capture target") }
            target = (ct, dt)
        }
        let pass = MTLRenderPassDescriptor(); pass.colorAttachments[0].texture = target!.0; pass.colorAttachments[0].loadAction = .clear; pass.colorAttachments[0].storeAction = .store
        pass.colorAttachments[0].clearColor = pack.background
        pass.depthAttachment.texture = target!.1; pass.depthAttachment.loadAction = .clear; pass.depthAttachment.clearDepth = 1; pass.depthAttachment.storeAction = .dontCare
        guard let cb = queue.makeCommandBuffer(), let enc = cb.makeRenderCommandEncoder(descriptor: pass) else { throw PackError(description: "capture encoder") }
        try encode(enc, vp: camera.matrix(width: Float(width), height: Float(height), xs: xs, ys: ys, xc: xc, yc: yc), eye: camera.eye, format: .bgra8Unorm, wait: true)
        enc.endEncoding()
        #if os(macOS)
        if let blit = cb.makeBlitCommandEncoder() { blit.synchronize(resource: target!.0); blit.endEncoding() }
        #endif
        cb.commit(); cb.waitUntilCompleted()
        guard cb.status == .completed else { throw PackError(description: "frame capture failed: \(cb.error?.localizedDescription ?? "GPU command did not complete")") }
        var bgra = [UInt8](repeating: 0, count: width * height * 4)
        target!.0.getBytes(&bgra, bytesPerRow: width * 4, from: MTLRegionMake2D(0, 0, width, height), mipmapLevel: 0)
        var rgb = [UInt8](repeating: 0, count: width * height * 3)
        for i in 0..<(width * height) { rgb[3 * i] = bgra[4 * i + 2]; rgb[3 * i + 1] = bgra[4 * i + 1]; rgb[3 * i + 2] = bgra[4 * i] }
        return rgb
    }
}

struct EvalPoses {
    struct Pose { let origin: SIMD3<Float>; let pitch: Float; let yaw: Float; var roll: Float = 0; let lights: [[Float]]; var things: [Thing] = []; var tints: [[Float]] = []; var time: Double = 0 }
    let content: String?; let normals: String?
    let viewRows: Float; let pixelAspect: Float; let eyeHeight: Float; let poses: [Pose]; let path: [Pose]
    let captureWidth: Int; let captureHeight: Int; let captureFOV: Float      // set when the check views use an ordinary camera instead of the game's
    init(url: URL) throws {
        guard let h = try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any] else { throw PackError(description: "poses file") }
        func list(_ v: Any?) -> [Pose] {
            (v as? [[String: Any]] ?? []).compactMap { p in
                guard let o = p["origin"] as? [NSNumber], let a = p["angles"] as? [NSNumber], o.count == 3, a.count == 3 else { return nil }
                let lights = (p["lights"] as? [[NSNumber]] ?? []).map { $0.map { $0.floatValue } }
                func vec(_ v: Any?) -> SIMD3<Float> { let n = (v as? [NSNumber] ?? []).map { $0.floatValue }; return n.count == 3 ? SIMD3(n[0], n[1], n[2]) : .zero }
                let things = (p["things"] as? [[String: Any]] ?? []).map { t in
                    Thing(model: t["model"] as? String ?? "", frame: (t["frame"] as? NSNumber)?.intValue ?? 0, skin: (t["skin"] as? NSNumber)?.intValue ?? 0, origin: vec(t["origin"]), angles: vec(t["angles"]),
                          ambient: (t["ambient"] as? NSNumber)?.floatValue ?? 128, shade: (t["shade"] as? NSNumber)?.floatValue ?? 0)
                }
                let tints = (p["tints"] as? [[NSNumber]] ?? []).map { $0.map { $0.floatValue } }
                return Pose(origin: SIMD3(o[0].floatValue, o[1].floatValue, o[2].floatValue), pitch: a[0].floatValue, yaw: a[1].floatValue, roll: a[2].floatValue, lights: lights, things: things, tints: tints, time: (p["time"] as? NSNumber)?.doubleValue ?? 0)
            }
        }
        content = h["content"] as? String; normals = h["normals"] as? String
        viewRows = (h["viewRows"] as? NSNumber)?.floatValue ?? 152; pixelAspect = (h["pixelAspect"] as? NSNumber)?.floatValue ?? 1
        eyeHeight = (h["eyeHeight"] as? NSNumber)?.floatValue ?? 22; poses = list(h["poses"]); path = list(h["path"])
        let c = h["capture"] as? [String: Any]; captureWidth = (c?["width"] as? NSNumber)?.intValue ?? 0; captureHeight = (c?["height"] as? NSNumber)?.intValue ?? 0
        captureFOV = (c?["fov"] as? NSNumber)?.floatValue ?? 60
    }
    /// One check view as RGB: the game's own camera (320x200) or, when the poses file says so, an ordinary camera.
    func capture(_ renderer: CellRenderer, _ p: Pose, things: ThingRenderer? = nil) throws -> [UInt8] {
        renderer.lights = p.lights; (renderer.tintMul, renderer.tintAdd) = tintPair(p.tints)
        if content != nil {
            var places: [Int: SIMD3<Float>] = [:]
            for t in p.things where t.model.hasPrefix("*") { if let n = Int(t.model.dropFirst()) { places[n] = t.origin } }
            renderer.moverPlaces = places; renderer.boxes = p.things.filter { $0.model.hasSuffix(".bsp") }.map { ($0.model, $0.origin) }
        }
        if let t = things { t.tintMul = renderer.tintMul; t.tintAdd = renderer.tintAdd; renderer.overlay = { enc, vp, format in t.encode(enc, vp: vp, things: p.things, time: p.time, format: format) } }
        defer { renderer.lights = []; renderer.overlay = nil; renderer.moverPlaces = nil; renderer.boxes = []; renderer.tintMul = SIMD4(1, 1, 1, 1); renderer.tintAdd = .zero }
        if captureWidth > 0 {
            let w = Float(captureWidth), h = Float(captureHeight), s = h / 2 / tan(captureFOV * .pi / 360)
            return try renderer.capture(camera: camera(p), width: captureWidth, height: captureHeight, xs: s, ys: s, xc: w / 2 - 0.5, yc: h / 2 - 0.5)
        }
        return try renderer.capture(camera: camera(p), width: 320, height: 200, xs: 160, ys: 160 * pixelAspect, xc: 159.5, yc: viewRows / 2 - 0.5)
    }
    func camera(_ p: Pose) -> ViewCamera { ViewCamera(eye: p.origin + SIMD3(0, 0, eyeHeight), yaw: p.yaw * .pi / 180, pitchUp: -p.pitch * .pi / 180, roll: p.roll * .pi / 180) }
}


// ---------------------------------------------------------------------------------------------------------------------
// Moving things (the gun, monsters, flames): not stored in views. Each is drawn every frame from the game's own model
// file with the game's own rule: light per corner from the floor light where it stands, colour from the light table.

/// One thing to draw this frame, as the rules side reports it.
struct Thing { var model: String; var frame: Int; var skin: Int; var origin: SIMD3<Float>; var angles: SIMD3<Float>; var ambient: Float; var shade: Float }

/// The engine's rule for how bright a model is: floor light where it stands plus nearby flash lights, with the engine's limits.
func thingLight(base: Float, floor: Float, at p: SIMD3<Float>, lights: [[Float]]) -> (ambient: Float, shade: Float) {
    let b = max(base, floor); var amb = b
    for l in lights where l.count >= 4 { amb += max(0, l[3] - simd_length(p - SIMD3(l[0], l[1], l[2]))) }
    amb = min(amb, 128); return (amb, min(b, 192 - amb))
}

/// Screen tints applied one after another (colour += percent*(target - colour)/256) folded into one multiply and one add.
func tintPair(_ tints: [[Float]]) -> (SIMD4<Float>, SIMD4<Float>) {
    var mul = SIMD4<Float>(1, 1, 1, 1), add = SIMD4<Float>(0, 0, 0, 0)
    for t in tints where t.count >= 4 && t[3] > 0 { let a = t[3] / 256; mul *= (1 - a); add = add * (1 - a) + a * SIMD4(t[0], t[1], t[2], 0) / 255 }
    return (mul, add)
}

/// The game's archive files, read in place.
final class PakFiles {
    private var entries: [String: (Data, Int, Int)] = [:]
    init(urls: [URL]) throws {
        for u in urls {                                                    // later archives replace files of earlier ones, as in the game
            let d = try Data(contentsOf: u, options: .mappedIfSafe)
            guard d.count >= 12, d.prefix(4) == Data("PACK".utf8) else { throw PackError(description: "\(u.lastPathComponent) is not a game archive") }
            let (off, len) = d.withUnsafeBytes { (Int($0.loadUnaligned(fromByteOffset: 4, as: UInt32.self)), Int($0.loadUnaligned(fromByteOffset: 8, as: UInt32.self))) }
            guard off + len <= d.count else { throw PackError(description: "\(u.lastPathComponent): file list is cut off") }
            for e in stride(from: off, to: off + len - 63, by: 64) {
                let name = String(decoding: d.subdata(in: e..<(e + 56)).prefix { $0 != 0 }, as: UTF8.self)
                let (o, n) = d.withUnsafeBytes { (Int($0.loadUnaligned(fromByteOffset: e + 56, as: UInt32.self)), Int($0.loadUnaligned(fromByteOffset: e + 60, as: UInt32.self))) }
                if o + n <= d.count { entries[name] = (d, o, n) }
            }
        }
    }
    func read(_ name: String) -> [UInt8]? { entries[name].map { [UInt8]($0.0.subdata(in: $0.1..<($0.1 + $0.2))) } }
}

/// A game model file loaded for the GPU: every animation pose as corners (x, y, z, direction number), texture positions, skins.
final class ThingModel {
    struct Frame { let first: Int; let intervals: [Float] }               // one pose, or a timed group of poses
    let corners: Int; let frames: [Frame]; let positions: MTLBuffer; let st: MTLBuffer; let skins: [MTLTexture]

    init(device: MTLDevice, bytes raw: [UInt8]) throws {
        func i32(_ o: Int) throws -> Int { guard o >= 0, o + 4 <= raw.count else { throw PackError(description: "model file is cut off") }; return Int(raw.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: o, as: Int32.self) }) }
        func f32(_ o: Int) throws -> Float { guard o >= 0, o + 4 <= raw.count else { throw PackError(description: "model file is cut off") }; return raw.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: o, as: Float.self) } }
        guard raw.count >= 84, raw[0] == 0x49, raw[1] == 0x44, raw[2] == 0x50, raw[3] == 0x4F, try i32(4) == 6 else { throw PackError(description: "not a supported model file") }
        let scale = SIMD3<Float>(try f32(8), try f32(12), try f32(16)), origin = SIMD3<Float>(try f32(20), try f32(24), try f32(28))
        let skinCount = try i32(48), sw = try i32(52), sh = try i32(56), nv = try i32(60), nt = try i32(64), nf = try i32(68)
        guard skinCount > 0, sw > 0, sh > 0, sw <= 4096, sh <= 4096, nv > 0, nt > 0, nf > 0, nv <= 65536, nt <= 65536, nf <= 4096 else { throw PackError(description: "model file has impossible sizes") }
        var o = 84; var textures: [MTLTexture] = []
        for _ in 0..<skinCount {
            var count = 1
            if try i32(o) != 0 { count = try i32(o + 4); o += 8 + 4 * count } else { o += 4 }
            guard count > 0, o + sw * sh * count <= raw.count else { throw PackError(description: "model skin is cut off") }
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r8Unorm, width: sw, height: sh, mipmapped: false)
            guard let t = device.makeTexture(descriptor: d) else { throw PackError(description: "skin texture") }
            raw.withUnsafeBytes { t.replace(region: MTLRegionMake2D(0, 0, sw, sh), mipmapLevel: 0, withBytes: $0.baseAddress! + o, bytesPerRow: sw) }
            textures.append(t); o += sw * sh * count
        }
        let stAt = o; o += 12 * nv; let triAt = o; o += 16 * nt
        guard o <= raw.count else { throw PackError(description: "model triangles are cut off") }
        var stData = [Float](); stData.reserveCapacity(nt * 6); var index = [Int](); index.reserveCapacity(nt * 3)
        for t in 0..<nt {
            let front = try i32(triAt + 16 * t)
            for k in 0..<3 {
                let v = try i32(triAt + 16 * t + 4 + 4 * k); guard v >= 0, v < nv else { throw PackError(description: "model triangle points outside the model") }
                let seam = try i32(stAt + 12 * v), s = try i32(stAt + 12 * v + 4), tt = try i32(stAt + 12 * v + 8)
                stData.append(Float(s + (seam != 0 && front == 0 ? sw / 2 : 0))); stData.append(Float(tt)); index.append(v)
            }
        }
        var list: [Frame] = []; var data = [Float]()
        func pose(_ at: Int) throws -> Int {
            let v = at + 24; guard v + 4 * nv <= raw.count else { throw PackError(description: "model pose is cut off") }
            for i in index { data.append(Float(raw[v + 4 * i]) * scale.x + origin.x); data.append(Float(raw[v + 4 * i + 1]) * scale.y + origin.y); data.append(Float(raw[v + 4 * i + 2]) * scale.z + origin.z); data.append(Float(min(raw[v + 4 * i + 3], 161))) }
            return v + 4 * nv
        }
        var poses = 0
        for _ in 0..<nf {
            if try i32(o) == 0 { o = try pose(o + 4); list.append(Frame(first: poses, intervals: [])); poses += 1 }
            else {
                let count = try i32(o + 4); guard count > 0, count <= 1024 else { throw PackError(description: "model pose group has an impossible size") }
                var times: [Float] = []; for k in 0..<count { times.append(try f32(o + 16 + 4 * k)) }
                o += 16 + 4 * count; list.append(Frame(first: poses, intervals: times))
                for _ in 0..<count { o = try pose(o); poses += 1 }
            }
        }
        guard let pb = device.makeBuffer(bytes: data, length: data.count * 4, options: []), let sb = device.makeBuffer(bytes: stData, length: stData.count * 4, options: []) else { throw PackError(description: "model buffers") }
        corners = nt * 3; frames = list; positions = pb; st = sb; skins = textures
    }

    /// Which stored pose to show: the frame the rules side names; a timed group picks by the clock, as the engine does.
    func pose(frame: Int, time: Double) -> Int {
        let f = frames[frame >= 0 && frame < frames.count ? frame : 0]
        guard f.intervals.count > 1, let full = f.intervals.last, full > 0 else { return f.first }
        let t = Float(time - (time / Double(full)).rounded(.down) * Double(full))
        return f.first + (f.intervals.dropLast().firstIndex { $0 > t } ?? f.intervals.count - 1)
    }
}

let thingShaderSource = """
#include <metal_stdlib>
using namespace metal;
struct TU { float4x4 mvp; float4 light; float4 shade; float4 tintMul; float4 tintAdd; };
struct TV { float4 position [[position]]; float2 st [[center_no_perspective]]; float light [[center_no_perspective]]; };
vertex TV t_vertex(uint vid [[vertex_id]], const device float4 *corners [[buffer(0)]], constant TU &u [[buffer(1)]], const device float2 *st [[buffer(2)]], const device packed_float3 *normals [[buffer(3)]]) {
    TV o; float4 v = corners[vid]; o.position = u.mvp * float4(v.xyz, 1.0); o.st = st[vid];
    float c = dot(float3(normals[uint(v.w)]), u.light.xyz); float l = u.light.w;
    if (c < 0.0) l = max(l + trunc(u.shade.x * c), 0.0);
    o.light = l; return o;
}
fragment float4 t_fragment(TV in [[stage_in]], constant TU &u [[buffer(1)]], texture2d<float> skin [[texture(0)]], texture2d<float> litPalette [[texture(1)]]) {
    uint2 size = uint2(skin.get_width(), skin.get_height());
    uint2 texel = min(uint2(max(in.st, float2(0.0))), size - 1u);
    uint ti = uint(skin.read(texel).r * 255.0 + 0.5); uint row = min(uint(max(in.light, 0.0)) >> 8, 63u);
    float3 c = litPalette.read(uint2(ti, row)).rgb;
    return float4(c * u.tintMul.rgb + u.tintAdd.rgb, 1.0);
}
"""

struct ThingUniforms { var mvp: simd_float4x4; var light: SIMD4<Float>; var shade: SIMD4<Float>; var tintMul: SIMD4<Float>; var tintAdd: SIMD4<Float> }

func angleVectors(_ a: SIMD3<Float>) -> (SIMD3<Float>, SIMD3<Float>, SIMD3<Float>) {
    let p = a.x * .pi / 180, y = a.y * .pi / 180, r = a.z * .pi / 180; let sp = sin(p), cp = cos(p), sy = sin(y), cy = cos(y), sr = sin(r), cr = cos(r)
    return (SIMD3(cp * cy, cp * sy, -sp), SIMD3(-sr * sp * cy + cr * sy, -sr * sp * sy - cr * cy, -sr * cp), SIMD3(cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp))
}

final class ThingRenderer {
    let device: MTLDevice; private let files: PakFiles; private let library: MTLLibrary; private var pipelines: [UInt: MTLRenderPipelineState] = [:]
    private let normals: MTLBuffer; private let litPalette: MTLTexture; private let depthState: MTLDepthStencilState
    private var models: [String: ThingModel] = [:]; private var missing: Set<String> = []
    var tintMul = SIMD4<Float>(1, 1, 1, 1); var tintAdd = SIMD4<Float>(0, 0, 0, 0); private(set) var lastDrawn = 0; private(set) var lastTriangles = 0

    /// `normals`: the game's table of 162 directions (x, y, z each), used by its model files.
    init(device: MTLDevice, files: PakFiles, normals table: [Float]) throws {
        guard table.count == 486, let nb = device.makeBuffer(bytes: table, length: 486 * 4, options: []) else { throw PackError(description: "direction table must hold 162 directions") }
        guard let pal = files.read("gfx/palette.lmp"), pal.count >= 768, let map = files.read("gfx/colormap.lmp"), map.count >= 16384 else { throw PackError(description: "the game's colour tables are missing") }
        guard let lt = device.makeTexture(descriptor: MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm, width: 256, height: 64, mipmapped: false)) else { throw PackError(description: "light table texture") }
        var rgba = [UInt8](repeating: 255, count: 256 * 64 * 4)
        for i in 0..<16384 { let p = Int(map[i]); for c in 0..<3 { rgba[4 * i + c] = pal[3 * p + c] } }
        lt.replace(region: MTLRegionMake2D(0, 0, 256, 64), mipmapLevel: 0, withBytes: rgba, bytesPerRow: 1024)
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .less; dd.isDepthWriteEnabled = true
        guard let ds = device.makeDepthStencilState(descriptor: dd) else { throw PackError(description: "thing depth state") }
        self.device = device; self.files = files; normals = nb; litPalette = lt; depthState = ds; library = try device.makeLibrary(source: thingShaderSource, options: nil)
    }

    func model(_ name: String) -> ThingModel? {
        if let m = models[name] { return m }
        if missing.contains(name) { return nil }
        guard name.hasSuffix(".mdl"), let raw = files.read(name), let m = try? ThingModel(device: device, bytes: raw) else { missing.insert(name); return nil }
        models[name] = m; return m
    }

    private func pipeline(_ format: MTLPixelFormat) throws -> MTLRenderPipelineState {
        if let p = pipelines[format.rawValue] { return p }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: "t_vertex"); d.fragmentFunction = library.makeFunction(name: "t_fragment")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        let p = try device.makeRenderPipelineState(descriptor: d); pipelines[format.rawValue] = p; return p
    }

    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, things: [Thing], time: Double, format: MTLPixelFormat) {
        lastDrawn = 0; lastTriangles = 0
        guard !things.isEmpty, let state = try? pipeline(format) else { return }
        enc.setRenderPipelineState(state); enc.setDepthStencilState(depthState); enc.setFrontFacing(.clockwise); enc.setCullMode(.back)      // the engine does not draw triangles facing away
        enc.setVertexBuffer(normals, offset: 0, index: 3); enc.setFragmentTexture(litPalette, index: 1)
        for t in things {
            guard let m = model(t.model) else { continue }
            let (f, r, up) = angleVectors(SIMD3(-t.angles.x, t.angles.y, t.angles.z))                      // the engine turns models with the pitch reversed
            let world = simd_float4x4(columns: (SIMD4(f, 0), SIMD4(-r, 0), SIMD4(up, 0), SIMD4(t.origin, 1)))
            var u = ThingUniforms(mvp: vp * world, light: SIMD4(-f.x, r.x, -up.x, (255 - max(t.ambient, 5)) * 64), shade: SIMD4(max(t.shade, 0) * 64, 0, 0, 0), tintMul: tintMul, tintAdd: tintAdd)
            enc.setVertexBuffer(m.positions, offset: m.pose(frame: t.frame, time: time) * m.corners * 16, index: 0); enc.setVertexBuffer(m.st, offset: 0, index: 2)
            enc.setVertexBytes(&u, length: MemoryLayout<ThingUniforms>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<ThingUniforms>.stride, index: 1)
            enc.setFragmentTexture(m.skins[t.skin >= 0 && t.skin < m.skins.count ? t.skin : 0], index: 0)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: m.corners); lastDrawn += 1; lastTriangles += m.corners / 3
        }
    }
}


/// -gpu-probe: the frame leaves out one part at a time, 10 s each (all, no live overlay, no level, no MetalFX), and
/// App.owSecond logs a CELLS PROBE line each second, so the GPU cost of each part can be read off.
enum GPUProbe {
    static let on = LaunchArgs.all.contains("-gpu-probe") || LaunchArgs.all.contains("-gpu-ramp")
    static let names = ["all", "noOverlay", "noLevel", "noMetalFX", "plainShade"]
    static var mode: Int { on && !ramp ? Int(CACurrentMediaTime() / 10) % 5 : 0 }
    static var name: String { ramp ? "copies=\(copies)" : names[mode] }
    /// -gpu-ramp: the level is drawn 1, 2, 4 ... 128 times a frame, 10 s each, every copy shaded in full (lessEqual depth),
    /// to find how much more work fits in a 120 fps frame. Apple GPUs lower their clock when work is light, so gpuMs
    /// at one copy says little about headroom.
    static let ramp = LaunchArgs.all.contains("-gpu-ramp")
    /// -copies N: the level drawn N times every frame, each copy shaded in full: if the frame rate holds, the level alone takes
    /// at most 1/N of what the GPU can do in a frame (SALTLINE's headroom test).
    static let fixedCopies: Int = { if let i = LaunchArgs.all.lastIndex(of: "-copies"), i + 1 < LaunchArgs.all.count, let n = Int(LaunchArgs.all[i + 1]), n >= 1, n <= 64 { return n }; return 1 }()
    static var copies: Int { ramp ? 1 << (Int(CACurrentMediaTime() / 10) % 8) : fixedCopies }
}
// SPDX-License-Identifier: GPL-2.0-or-later
// The 162 directions the game's model files refer to by number (from the open engine's anorms.h; generated, do not edit).
let modelDirections: [Float] = [
    -0.525731, 0.0, 0.850651,
    -0.442863, 0.238856, 0.864188,
    -0.295242, 0.0, 0.955423,
    -0.309017, 0.5, 0.809017,
    -0.16246, 0.262866, 0.951056,
    0.0, 0.0, 1.0,
    0.0, 0.850651, 0.525731,
    -0.147621, 0.716567, 0.681718,
    0.147621, 0.716567, 0.681718,
    0.0, 0.525731, 0.850651,
    0.309017, 0.5, 0.809017,
    0.525731, 0.0, 0.850651,
    0.295242, 0.0, 0.955423,
    0.442863, 0.238856, 0.864188,
    0.16246, 0.262866, 0.951056,
    -0.681718, 0.147621, 0.716567,
    -0.809017, 0.309017, 0.5,
    -0.587785, 0.425325, 0.688191,
    -0.850651, 0.525731, 0.0,
    -0.864188, 0.442863, 0.238856,
    -0.716567, 0.681718, 0.147621,
    -0.688191, 0.587785, 0.425325,
    -0.5, 0.809017, 0.309017,
    -0.238856, 0.864188, 0.442863,
    -0.425325, 0.688191, 0.587785,
    -0.716567, 0.681718, -0.147621,
    -0.5, 0.809017, -0.309017,
    -0.525731, 0.850651, 0.0,
    0.0, 0.850651, -0.525731,
    -0.238856, 0.864188, -0.442863,
    0.0, 0.955423, -0.295242,
    -0.262866, 0.951056, -0.16246,
    0.0, 1.0, 0.0,
    0.0, 0.955423, 0.295242,
    -0.262866, 0.951056, 0.16246,
    0.238856, 0.864188, 0.442863,
    0.262866, 0.951056, 0.16246,
    0.5, 0.809017, 0.309017,
    0.238856, 0.864188, -0.442863,
    0.262866, 0.951056, -0.16246,
    0.5, 0.809017, -0.309017,
    0.850651, 0.525731, 0.0,
    0.716567, 0.681718, 0.147621,
    0.716567, 0.681718, -0.147621,
    0.525731, 0.850651, 0.0,
    0.425325, 0.688191, 0.587785,
    0.864188, 0.442863, 0.238856,
    0.688191, 0.587785, 0.425325,
    0.809017, 0.309017, 0.5,
    0.681718, 0.147621, 0.716567,
    0.587785, 0.425325, 0.688191,
    0.955423, 0.295242, 0.0,
    1.0, 0.0, 0.0,
    0.951056, 0.16246, 0.262866,
    0.850651, -0.525731, 0.0,
    0.955423, -0.295242, 0.0,
    0.864188, -0.442863, 0.238856,
    0.951056, -0.16246, 0.262866,
    0.809017, -0.309017, 0.5,
    0.681718, -0.147621, 0.716567,
    0.850651, 0.0, 0.525731,
    0.864188, 0.442863, -0.238856,
    0.809017, 0.309017, -0.5,
    0.951056, 0.16246, -0.262866,
    0.525731, 0.0, -0.850651,
    0.681718, 0.147621, -0.716567,
    0.681718, -0.147621, -0.716567,
    0.850651, 0.0, -0.525731,
    0.809017, -0.309017, -0.5,
    0.864188, -0.442863, -0.238856,
    0.951056, -0.16246, -0.262866,
    0.147621, 0.716567, -0.681718,
    0.309017, 0.5, -0.809017,
    0.425325, 0.688191, -0.587785,
    0.442863, 0.238856, -0.864188,
    0.587785, 0.425325, -0.688191,
    0.688191, 0.587785, -0.425325,
    -0.147621, 0.716567, -0.681718,
    -0.309017, 0.5, -0.809017,
    0.0, 0.525731, -0.850651,
    -0.525731, 0.0, -0.850651,
    -0.442863, 0.238856, -0.864188,
    -0.295242, 0.0, -0.955423,
    -0.16246, 0.262866, -0.951056,
    0.0, 0.0, -1.0,
    0.295242, 0.0, -0.955423,
    0.16246, 0.262866, -0.951056,
    -0.442863, -0.238856, -0.864188,
    -0.309017, -0.5, -0.809017,
    -0.16246, -0.262866, -0.951056,
    0.0, -0.850651, -0.525731,
    -0.147621, -0.716567, -0.681718,
    0.147621, -0.716567, -0.681718,
    0.0, -0.525731, -0.850651,
    0.309017, -0.5, -0.809017,
    0.442863, -0.238856, -0.864188,
    0.16246, -0.262866, -0.951056,
    0.238856, -0.864188, -0.442863,
    0.5, -0.809017, -0.309017,
    0.425325, -0.688191, -0.587785,
    0.716567, -0.681718, -0.147621,
    0.688191, -0.587785, -0.425325,
    0.587785, -0.425325, -0.688191,
    0.0, -0.955423, -0.295242,
    0.0, -1.0, 0.0,
    0.262866, -0.951056, -0.16246,
    0.0, -0.850651, 0.525731,
    0.0, -0.955423, 0.295242,
    0.238856, -0.864188, 0.442863,
    0.262866, -0.951056, 0.16246,
    0.5, -0.809017, 0.309017,
    0.716567, -0.681718, 0.147621,
    0.525731, -0.850651, 0.0,
    -0.238856, -0.864188, -0.442863,
    -0.5, -0.809017, -0.309017,
    -0.262866, -0.951056, -0.16246,
    -0.850651, -0.525731, 0.0,
    -0.716567, -0.681718, -0.147621,
    -0.716567, -0.681718, 0.147621,
    -0.525731, -0.850651, 0.0,
    -0.5, -0.809017, 0.309017,
    -0.238856, -0.864188, 0.442863,
    -0.262866, -0.951056, 0.16246,
    -0.864188, -0.442863, 0.238856,
    -0.809017, -0.309017, 0.5,
    -0.688191, -0.587785, 0.425325,
    -0.681718, -0.147621, 0.716567,
    -0.442863, -0.238856, 0.864188,
    -0.587785, -0.425325, 0.688191,
    -0.309017, -0.5, 0.809017,
    -0.147621, -0.716567, 0.681718,
    -0.425325, -0.688191, 0.587785,
    -0.16246, -0.262866, 0.951056,
    0.442863, -0.238856, 0.864188,
    0.16246, -0.262866, 0.951056,
    0.309017, -0.5, 0.809017,
    0.147621, -0.716567, 0.681718,
    0.0, -0.525731, 0.850651,
    0.425325, -0.688191, 0.587785,
    0.587785, -0.425325, 0.688191,
    0.688191, -0.587785, 0.425325,
    -0.955423, 0.295242, 0.0,
    -0.951056, 0.16246, 0.262866,
    -1.0, 0.0, 0.0,
    -0.850651, 0.0, 0.525731,
    -0.955423, -0.295242, 0.0,
    -0.951056, -0.16246, 0.262866,
    -0.864188, 0.442863, -0.238856,
    -0.951056, 0.16246, -0.262866,
    -0.809017, 0.309017, -0.5,
    -0.864188, -0.442863, -0.238856,
    -0.951056, -0.16246, -0.262866,
    -0.809017, -0.309017, -0.5,
    -0.681718, 0.147621, -0.716567,
    -0.681718, -0.147621, -0.716567,
    -0.850651, 0.0, -0.525731,
    -0.688191, 0.587785, -0.425325,
    -0.587785, 0.425325, -0.688191,
    -0.425325, 0.688191, -0.587785,
    -0.425325, -0.688191, -0.587785,
    -0.587785, -0.425325, -0.688191,
    -0.688191, -0.587785, -0.425325
]
// God's Eye inside the app: reads a level straight from the game's files (the game is not run), works out where a
// player can stand, and draws the stored views on the GPU. The output is the same package the Mac tools write, so a
// level can be prepared on the phone itself, seconds after its files arrive. The Python tools (godseye.py, pack.py)
// are the reference this code is checked against.
import Foundation
import Metal
import Compression
import simd

func deflateRaw(_ src: [UInt8]) throws -> Data {
    if src.isEmpty { return Data() }
    var dst = [UInt8](repeating: 0, count: src.count + src.count / 8 + 4096)
    let got = compression_encode_buffer(&dst, dst.count, src, src.count, nil, COMPRESSION_ZLIB)
    guard got > 0 else { throw PackError(description: "compression failed") }
    return Data(dst.prefix(got))
}

/// A level file of the game (format version 29), read without running anything.
final class LevelFile {
    struct Face {
        var v: [SIMD3<Double>]; var n: SIMD3<Double>; var d: Double; var s: SIMD4<Double>; var t: SIMD4<Double>
        var texture: Int; var sky: Bool; var special: Bool; var lo: SIMD2<Double>; var lw: Int; var lh: Int; var light: [Float]?
    }
    struct Texture { let name: String; let w: Int; let h: Int; let texels: [UInt8] }
    private(set) var faces: [Face] = []; private(set) var textures: [Texture] = []; private(set) var entities: [[String: String]] = []
    /// A level piece that moves while playing (door, lift, button, train). Its faces come after the still ones in `faces`, in the piece's own
    /// coordinates; the phone draws them live at the place the rules report. `rest` is where the level file puts the piece.
    struct Mover { let model: Int; let kind: String; let rest: SIMD3<Double>; let faces: Range<Int> }
    private(set) var movers: [Mover] = []; private(set) var stillFaces = 0
    /// Where a player can be carried: for lifts, doors and trains, the ground area (x and y range) the piece covers on its way and
    /// the heights at which someone standing on it has their eyes. The travel is read from the level's own data.
    private var rideAreas: [(lo: SIMD2<Double>, hi: SIMD2<Double>, low: Double, high: Double)] = []
    /// With moving pieces drawn live, places are also found where a player is without standing on the level itself: riding, falling, swimming.
    private var widerReach = false
    /// How many of the found places are of each sort (filled by reachableLattice).
    private(set) var reachCounts: [String: Int] = [:]
    private var planes: [SIMD4<Double>] = []; private var nodePlane: [Int] = []; private var nodeChildren: [SIMD2<Int32>] = []; private var leafContents: [Int32] = []; private var head = 0

    /// liveMovers false = the earlier behaviour: doors and buttons are part of the still world at their rest position (kept to compare with the Python reference).
    init(raw: [UInt8], liveMovers: Bool = true) throws {
        func need(_ o: Int, _ n: Int) throws { guard o >= 0, n >= 0, o + n <= raw.count else { throw PackError(description: "level file is cut off") } }
        func i32(_ o: Int) throws -> Int { try need(o, 4); return Int(raw.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: o, as: Int32.self) }) }
        func i16(_ o: Int) throws -> Int { try need(o, 2); return Int(raw.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: o, as: Int16.self) }) }
        func u16(_ o: Int) throws -> Int { try need(o, 2); return Int(raw.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: o, as: UInt16.self) }) }
        func f32(_ o: Int) throws -> Double { try need(o, 4); return Double(raw.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: o, as: Float.self) }) }
        guard try i32(0) == 29 else { throw PackError(description: "unsupported level version") }
        func lump(_ i: Int) throws -> (Int, Int) { let o = try i32(4 + 8 * i), n = try i32(8 + 8 * i); try need(o, n); return (o, n) }

        // What the level says is in it (text): used for the start point, teleporter exits and walls or doors that are separate pieces.
        let (eo, en) = try lump(0); var current: [String]?; var text: [UInt8]?
        for c in raw[eo..<(eo + en)] {
            if text != nil { if c == 0x22 { current?.append(String(decoding: text!, as: UTF8.self)); text = nil } else { text!.append(c) }; continue }
            if c == 0x7B { current = [] } else if c == 0x22 { if current != nil { text = [] } }
            else if c == 0x7D, let list = current { var e: [String: String] = [:]; for i in stride(from: 0, to: list.count - 1, by: 2) { e[list[i]] = list[i + 1] }; entities.append(e); current = nil }
        }
        let (po, pn) = try lump(1); for i in 0..<(pn / 20) { planes.append(SIMD4(try f32(po + 20 * i), try f32(po + 20 * i + 4), try f32(po + 20 * i + 8), try f32(po + 20 * i + 12))) }
        let (vo, vn) = try lump(3); var verts: [SIMD3<Double>] = []; verts.reserveCapacity(vn / 12)
        for i in 0..<(vn / 12) { verts.append(SIMD3(try f32(vo + 12 * i), try f32(vo + 12 * i + 4), try f32(vo + 12 * i + 8))) }
        let (no, nn) = try lump(5); for i in 0..<(nn / 24) { nodePlane.append(try i32(no + 24 * i)); nodeChildren.append(SIMD2(Int32(try i16(no + 24 * i + 4)), Int32(try i16(no + 24 * i + 6)))) }
        let (lo, ln) = try lump(10); for i in 0..<(ln / 28) { leafContents.append(Int32(try i32(lo + 28 * i))) }
        for i in 0..<nodePlane.count {
            guard nodePlane[i] >= 0, nodePlane[i] < planes.count else { throw PackError(description: "level tree names a missing plane") }
            for c in [nodeChildren[i].x, nodeChildren[i].y] { guard c >= 0 ? Int(c) < nodePlane.count : -1 - Int(c) < leafContents.count else { throw PackError(description: "level tree points outside the level") } }
        }
        let (mo, mn) = try lump(14); guard mn >= 64 else { throw PackError(description: "level has no world") }
        head = try i32(mo + 36); guard head < nodePlane.count, head >= 0 || -1 - head < leafContents.count else { throw PackError(description: "level tree has no root") }

        let (to, tn) = try lump(2); let count = tn >= 4 ? try i32(to) : 0
        for i in 0..<max(0, count) {
            let o = try i32(to + 4 + 4 * i)
            if o < 0 { textures.append(Texture(name: "", w: 16, h: 16, texels: [UInt8](repeating: 0, count: 256))); continue }
            let at = to + o; try need(at, 40); let w = try i32(at + 16), h = try i32(at + 20), first = try i32(at + 24)
            guard w > 0, h > 0, w <= 4096, h <= 4096 else { throw PackError(description: "level texture has an impossible size") }
            try need(at + first, w * h)
            textures.append(Texture(name: String(decoding: raw[at..<(at + 16)].prefix { $0 != 0 }, as: UTF8.self).lowercased(), w: w, h: h, texels: Array(raw[(at + first)..<(at + first + w * h)])))
        }

        let (xo, xn) = try lump(6), (fo, fn) = try lump(7), (go, gn) = try lump(8), (edo, edn) = try lump(12), (so, sn) = try lump(13)
        // The world, plus walls, and doors/buttons at their rest position. The engine's own spawn rule, read from the data:
        // flag 512 = "not in a normal-skill single-player game".
        var drawn: [(Int, SIMD3<Double>)] = [(0, .zero)]; var moving: [(Int, String, SIMD3<Double>)] = []
        let still: Set<String> = ["func_wall", "func_illusionary"], rested: Set<String> = ["func_door", "func_door_secret", "func_button"]
        for e in entities {
            guard let m = e["model"], m.hasPrefix("*"), let index = Int(m.dropFirst()), (Int(e["spawnflags"] ?? "0") ?? 0) & 512 == 0, let kind = e["classname"] else { continue }
            let o = (e["origin"] ?? "0 0 0").split(separator: " ").compactMap { Double($0) }; let origin = o.count == 3 ? SIMD3(o[0], o[1], o[2]) : SIMD3<Double>.zero
            if still.contains(kind) || (!liveMovers && rested.contains(kind)) { drawn.append((index, origin)) }
            else if liveMovers, kind.hasPrefix("func_") { moving.append((index, kind, origin)) }
        }
        func add(_ model: Int, _ shift: SIMD3<Double>) throws {
            guard model >= 0, model < mn / 64 else { return }
            let first = try i32(mo + 64 * model + 56), number = try i32(mo + 64 * model + 60)
            for fi in first..<(first + max(0, number)) {
                guard fi >= 0, fi < fn / 20 else { throw PackError(description: "level model names a missing face") }
                let f = fo + 20 * fi; let plane = try i16(f), side = try i16(f + 2), firstEdge = try i32(f + 4), edges = try i16(f + 8), info = try i16(f + 10), lightAt = try i32(f + 16)
                guard edges >= 3 else { continue }
                guard plane >= 0, plane < planes.count, info >= 0, info < xn / 40, firstEdge >= 0, firstEdge + edges <= sn / 4 else { throw PackError(description: "level face is damaged") }
                let x = xo + 40 * info; let miptex = try i32(x + 32), flags = try i32(x + 36)
                guard miptex >= 0, miptex < textures.count else { throw PackError(description: "level face names a missing texture") }
                var v: [SIMD3<Double>] = []
                for k in 0..<edges {
                    let se = try i32(so + 4 * (firstEdge + k)); let e = abs(se); guard e < edn / 4 else { throw PackError(description: "level face names a missing edge") }
                    let vi = try u16(edo + 4 * e + (se >= 0 ? 0 : 2)); guard vi < verts.count else { throw PackError(description: "level edge names a missing corner") }
                    v.append(verts[vi] + shift)
                }
                let sign: Double = side != 0 ? -1 : 1; let n = SIMD3(planes[plane].x, planes[plane].y, planes[plane].z) * sign; let d = planes[plane].w * sign + simd_dot(n, shift)
                var s = SIMD4(try f32(x), try f32(x + 4), try f32(x + 8), try f32(x + 12)), t = SIMD4(try f32(x + 16), try f32(x + 20), try f32(x + 24), try f32(x + 28))
                s.w -= s.x * shift.x + s.y * shift.y + s.z * shift.z; t.w -= t.x * shift.x + t.y * shift.y + t.z * shift.z
                var lowS = Double.infinity, lowT = Double.infinity, highS = -Double.infinity, highT = -Double.infinity
                for p in v { let a = p.x * s.x + p.y * s.y + p.z * s.z + s.w, b = p.x * t.x + p.y * t.y + p.z * t.z + t.w; lowS = min(lowS, a); highS = max(highS, a); lowT = min(lowT, b); highT = max(highT, b) }
                let loS = (lowS / 16).rounded(.down), loT = (lowT / 16).rounded(.down); let lw = Int((highS / 16).rounded(.up) - loS) + 1, lh = Int((highT / 16).rounded(.up) - loT) + 1
                let tex = textures[miptex]; let sky = tex.name.hasPrefix("sky") && tex.w == 256 && tex.h == 128; let special = flags & 1 != 0 || tex.name.hasPrefix("sky") || tex.name.hasPrefix("*")
                var light: [Float]?
                if !special, lightAt >= 0 {
                    var styles = 0; for k in 0..<4 where raw[f + 12 + k] != 255 { styles += 1 }
                    guard lw > 0, lh > 0, lw <= 4096, lh <= 4096, lightAt + styles * lw * lh <= gn else { throw PackError(description: "level light map runs past the end of the file") }
                    var sum = [Float](repeating: 0, count: lw * lh)
                    for k in 0..<styles { let from = go + lightAt + k * lw * lh; for i in 0..<(lw * lh) { sum[i] += Float(raw[from + i]) } }
                    light = sum
                }
                faces.append(Face(v: v, n: n, d: d, s: s, t: t, texture: miptex, sky: sky, special: special, lo: SIMD2(loS * 16, loT * 16), lw: lw, lh: lh, light: light))
            }
        }
        for (model, shift) in drawn { try add(model, shift) }
        stillFaces = faces.count; widerReach = liveMovers
        var named: [String: [String: String]] = [:]
        for e in entities { if let n = e["targetname"], e["classname"] == "path_corner" { named[n] = e } }
        func numbers(_ t: String?) -> SIMD3<Double>? { let o = (t ?? "").split(separator: " ").compactMap { Double($0) }; return o.count == 3 ? SIMD3(o[0], o[1], o[2]) : nil }
        for (model, kind, origin) in moving where model >= 0 && model < mn / 64 {
            let at = mo + 64 * model
            let lo = SIMD3(try f32(at), try f32(at + 4), try f32(at + 8)) + origin, hi = SIMD3(try f32(at + 12), try f32(at + 16), try f32(at + 20)) + origin
            // A piece narrower than the lattice step is widened to one step, so that at least one lattice column passes through it.
            let size = hi - lo, margin = SIMD2<Double>(max(0, 64 - (hi.x - lo.x) / 2), max(0, 64 - (hi.y - lo.y) / 2)); let e = entities.first(where: { $0["model"] == "*\(model)" }) ?? [:]
            func number(_ key: String, _ otherwise: Double) -> Double { Double(e[key] ?? "") ?? otherwise }
            // A box the piece's top passes through: eyes of someone standing on it are 16 to 96 units above the top.
            func ride(_ low: SIMD3<Double>, _ top: Double, _ topEnd: Double) {
                rideAreas.append((SIMD2(low.x, low.y) - margin, SIMD2(low.x + size.x, low.y + size.y) + margin, min(top, topEnd) + 16, max(top, topEnd) + 96))
            }
            switch kind {
            case "func_plat":                                   // a lift: from where the file puts it down by its height
                ride(lo, hi.z, hi.z - (e["height"] != nil ? number("height", 0) : size.z - 8))
            case "func_door":                                   // a door, or a floor that slides or sinks: along its angle by its own length less the lip
                let angle = number("angle", 0), lip = number("lip", 8)
                if angle == -1 { ride(lo, hi.z, hi.z + size.z - lip) } else if angle == -2 { ride(lo, hi.z, hi.z - (size.z - lip)) }
                else {
                    let c = cos(angle * .pi / 180), sn = sin(angle * .pi / 180); let far = max(0, abs(c) * size.x + abs(sn) * size.y - lip); let parts = max(1, Int((far / 64).rounded(.up)))
                    for i in 0...parts { ride(lo + SIMD3(c, sn, 0) * (far * Double(i) / Double(parts)), hi.z, hi.z) }
                }
            case "func_train":                                  // its low corner goes from one path point to the next
                var next = e["target"]; var last: SIMD3<Double>?
                for _ in 0..<64 {
                    guard let name = next, let corner = named[name], let c = numbers(corner["origin"]) else { break }
                    if let from = last {
                        let parts = max(1, Int((simd_length(c - from) / 64).rounded(.up)))
                        for i in 1...parts { let q = from + (c - from) * (Double(i) / Double(parts)); ride(q, q.z + size.z, q.z + size.z) }
                    } else { ride(c, c.z + size.z, c.z + size.z) }
                    last = c; next = corner["target"]; named[name] = nil
                }
            default: break                                      // buttons and gates carry nobody
            }
        }
        for (model, kind, origin) in moving {
            let first = faces.count; try add(model, .zero)
            if faces.count > first { movers.append(Mover(model: model, kind: kind, rest: origin, faces: first..<faces.count)) }
        }
    }

    /// Is this point in open space (not inside a wall, not in liquid, not outside the level)?
    /// Everything the GPU needs to draw a run of faces: the plain shape, the corner list (x, y, z, face number), 24 numbers per face,
    /// one sheet with the textures those faces use and one with their light maps.
    func gpuData(_ range: Range<Int>, textureWidth: Int, lightWidth: Int) throws -> (mesh: [Float], corners: [Float], records: [Float], textures: (Int, Int, [UInt8]), light: (Int, Int, [Float])) {
        var mesh: [Float] = [], corners: [Float] = []
        for fi in range where faces[fi].v.count >= 3 {
            let f = faces[fi]
            for i in 1..<(f.v.count - 1) { for p in [f.v[0], f.v[i], f.v[i + 1]] { mesh += [Float(p.x), Float(p.y), Float(p.z)]; corners += [Float(p.x), Float(p.y), Float(p.z), Float(fi - range.lowerBound)] } }
        }
        let used = Array(Set(range.map { faces[$0].texture })).sorted(); let sheetWidth = max(textureWidth, used.map { textures[$0].w }.max() ?? 0)
        let (texAt, sheetHeight) = GodsEye.shelves(used.map { (textures[$0].w, textures[$0].h) }, width: sheetWidth)
        var sheet = [UInt8](repeating: 0, count: sheetWidth * sheetHeight); var place: [Int: (Int, Int)] = [:]
        for (i, t) in used.enumerated() {
            let tex = textures[t]; place[t] = texAt[i]
            for y in 0..<tex.h { let to = (texAt[i].1 + y) * sheetWidth + texAt[i].0; sheet.replaceSubrange(to..<(to + tex.w), with: tex.texels[(y * tex.w)..<((y + 1) * tex.w)]) }
        }
        let lit = range.filter { faces[$0].light != nil }; let (lightAt, lightHeight) = GodsEye.shelves(lit.map { (faces[$0].lw, faces[$0].lh) }, width: lightWidth)
        var maps = [Float](repeating: 0, count: lightWidth * lightHeight); var whereLight: [Int: (Int, Int)] = [:]
        for (i, fi) in lit.enumerated() {
            let f = faces[fi]; whereLight[fi] = lightAt[i]; guard f.lw <= lightWidth else { throw PackError(description: "a light map is wider than the sheet") }
            for y in 0..<f.lh { let to = (lightAt[i].1 + y) * lightWidth + lightAt[i].0; maps.replaceSubrange(to..<(to + f.lw), with: f.light![(y * f.lw)..<((y + 1) * f.lw)]) }
        }
        var records = [Float](repeating: 0, count: range.count * 24)
        for fi in range {
            let f = faces[fi], tex = textures[f.texture], tp = place[f.texture]!, lp = whereLight[fi]
            let r: [Double] = [f.s.x, f.s.y, f.s.z, f.s.w, f.t.x, f.t.y, f.t.z, f.t.w, f.n.x, f.n.y, f.n.z, f.d, Double(tp.0), Double(tp.1), Double(tex.w), Double(tex.h),
                               Double(lp?.0 ?? 0), Double(lp?.1 ?? 0), lp == nil ? 1 : Double(f.lw), lp == nil ? 1 : Double(f.lh), f.lo.x, f.lo.y, f.sky ? 3 : (f.special ? 2 : (f.light == nil ? 1 : 0)), 0]
            for (i, x) in r.enumerated() { records[(fi - range.lowerBound) * 24 + i] = Float(x) }
        }
        return (mesh, corners, records, (sheetWidth, sheetHeight, sheet), (lightWidth, lightHeight, maps))
    }

    /// What fills the level at a point: -1 open air, -2 solid, -3 water, -4 slime, -5 lava, -6 sky.
    func contents(_ p: SIMD3<Double>) -> Int32 {
        var n = head
        while n >= 0 { let pl = planes[nodePlane[n]]; n = Int(pl.x * p.x + pl.y * p.y + pl.z * p.z - pl.w >= 0 ? nodeChildren[n].x : nodeChildren[n].y) }
        return leafContents[-1 - n]
    }
    func empty(_ p: SIMD3<Double>) -> Bool { contents(p) == -1 }
    /// Where the camera can be: open air, and with the wider reach also inside water, slime and lava.
    func open(_ p: SIMD3<Double>) -> Bool { let c = contents(p); return c == -1 || (widerReach && c <= -3 && c >= -5) }

    /// Lattice points a player can reach: open, 16 to 96 units above something solid, linked to a neighbour by a clear line.
    /// Starts from the level's start point and from every teleporter exit named in the level data.
    /// With the wider reach, also the points a player passes without standing on the level itself: inside liquid (swimming),
    /// above or below a lift, door or train (riding), and straight down from any reached point or off a ledge (falling).
    func reachableLattice(eye: SIMD3<Double>, grid g: SIMD3<Double>) -> [SIMD3<Int32>] {
        // What a lattice point is for a player: 0 nothing (solid, sky), 1 a place to stand, 2 in water, 3 on something that carries (lift, train),
        // 4 plain air, 5 in slime or lava.
        var kinds: [SIMD3<Int32>: UInt8] = [:]
        func position(_ k: SIMD3<Int32>) -> SIMD3<Double> { SIMD3(Double(k.x), Double(k.y), Double(k.z)) * g }
        func kind(_ k: SIMD3<Int32>) -> UInt8 {
            if let u = kinds[k] { return u }
            let p = position(k), c = contents(p); var u: UInt8 = 0
            if c == -1 {
                for d in stride(from: 16.0, to: 104.0, by: 8.0) where !empty(p - SIMD3(0, 0, d)) { u = 1; break }      // ground, or the surface of a liquid
                if u == 0, widerReach { u = rideAreas.contains { p.x >= $0.lo.x && p.y >= $0.lo.y && p.x <= $0.hi.x && p.y <= $0.hi.y && p.z >= $0.low && p.z <= $0.high } ? 3 : 4 }
            } else if widerReach, c <= -3, c >= -5 { u = c == -3 ? 2 : 5 }
            kinds[k] = u; return u
        }
        func clear(_ a: SIMD3<Int32>, _ b: SIMD3<Int32>) -> Bool {
            let pa = position(a), step = position(b) - pa
            for i in 1...7 where !open(pa + step * (Double(i) * 0.125)) { return false }
            return true
        }
        func before(_ a: SIMD3<Int32>, _ b: SIMD3<Int32>) -> Bool { a.x != b.x ? a.x < b.x : (a.y != b.y ? a.y < b.y : a.z < b.z) }
        var seeds = [eye]
        for e in entities where e["classname"] == "info_teleport_destination" {
            let o = (e["origin"] ?? "").split(separator: " ").compactMap { Double($0) }; if o.count == 3 { seeds.append(SIMD3(o[0], o[1], o[2] + 46)) }
        }
        var seen: Set<SIMD3<Int32>> = []
        for e in seeds {
            let q = e / g; let base = SIMD3<Int32>(Int32(q.x.rounded(.toNearestOrEven)), Int32(q.y.rounded(.toNearestOrEven)), Int32(q.z.rounded(.toNearestOrEven)))
            var near: [(Int32, SIMD3<Int32>)] = []
            for dx in Int32(-2)...2 { for dy in Int32(-2)...2 { for dz in Int32(-2)...2 { near.append((dx * dx + dy * dy + dz * dz, base &+ SIMD3(dx, dy, dz))) } } }
            near.sort { $0.0 != $1.0 ? $0.0 < $1.0 : before($0.1, $1.1) }
            if let k = near.first(where: { kind($0.1) == 1 })?.1 { seen.insert(k) }
        }
        var queue = seen.sorted(by: before); var at = 0
        let steps: [SIMD3<Int32>] = [SIMD3(1, 0, 0), SIMD3(-1, 0, 0), SIMD3(0, 1, 0), SIMD3(0, -1, 0), SIMD3(0, 0, 1), SIMD3(0, 0, -1),
                                     SIMD3(1, 0, 1), SIMD3(1, 0, -1), SIMD3(-1, 0, 1), SIMD3(-1, 0, -1), SIMD3(0, 1, 1), SIMD3(0, 1, -1), SIMD3(0, -1, 1), SIMD3(0, -1, -1)]
        let down = SIMD3<Int32>(0, 0, -1), up = SIMD3<Int32>(0, 0, 1)
        // Every point passed is searched from, but not every one gets stored views: in mid-air and on a lift every second height is enough
        // (the phone looks two steps each way), deep in water every second height and every second column, and in slime or lava only
        // the top layer (a player there does not last).
        var passedOnly: Set<SIMD3<Int32>> = []
        func add(_ q: SIMD3<Int32>) {
            seen.insert(q); queue.append(q); let t = kind(q)
            if t == 4 || t == 3 { if q.z & 1 != 0 { passedOnly.insert(q) } }
            else if t == 2 || t == 5 { let above = kind(q &+ up); let top = above != 2 && above != 5; if !top, t == 5 || q.z & 1 != 0 || (q.x &+ q.y) & 1 != 0 { passedOnly.insert(q) } }
        }
        while at < queue.count {
            let k = queue[at]; at += 1; let from = kind(k)
            if from == 4 {
                // Falling through plain air: the only way on is straight down, until a place to stand, swim or ride is met.
                let q = k &+ down; if !seen.contains(q), kind(q) != 0, clear(k, q) { add(q) }
                continue
            }
            for s in steps {
                let q = k &+ s; guard !seen.contains(q) else { continue }
                let to = kind(q); guard to != 0 else { continue }
                var go = false
                switch (from, to) {
                case (1, 1), (1, 3), (3, 1), (3, 3): go = true               // walking, and onto, on and off something that carries
                case (1, 2), (2, 2), (2, 1), (2, 3), (3, 2): go = true       // into, through and out of water
                case (1, 5), (3, 5), (2, 5), (5, 1), (5, 2): go = true       // into slime or lava, and out again; not along it
                case (1, 4): go = s.z == 0                                   // off a ledge
                case (3, 4): go = s == down                                  // off a lift, straight down
                default: go = false
                }
                if go, clear(k, q) { add(q) }
            }
        }
        seen.subtract(passedOnly)
        var counts = [Int](repeating: 0, count: 6); for k in seen { counts[Int(kind(k))] += 1 }
        reachCounts = ["standing": counts[1], "inWater": counts[2], "riding": counts[3], "falling": counts[4], "inSlimeOrLava": counts[5]]
        return seen.sorted(by: before)
    }
}

/// Draws the six stored views of a lattice point on the GPU: texel number + light row, and inverse distance.
final class ViewPreparer {
    // Per face, 24 numbers: S(4) T(4) plane(4), texture place x,y,w,h, light place x,y,w,h, light origin s,t, kind, spare.
    // kind 0 = lit by its light map, 1 = no light map (darkest row), 2 = liquid or other full-bright, 3 = sky.
    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct U { float4x4 vp; float4 eye; float4 fwd; };
    struct V { float4 position [[position]]; float3 world; uint face [[flat]]; };
    struct O { float4 colour [[color(0)]]; float inv [[color(1)]]; };
    vertex V pv(uint vid [[vertex_id]], const device float4 *corners [[buffer(0)]], constant U &u [[buffer(1)]], const device float *faces [[buffer(2)]]) {
        V o; float4 c = corners[vid]; uint f = uint(c.w); const device float *F = faces + f * 24;
        o.world = c.xyz; o.face = f; o.position = u.vp * float4(c.xyz, 1.0);
        if (dot(float3(F[8], F[9], F[10]), u.eye.xyz) - F[11] <= 0.01) o.position = float4(0.0, 0.0, 2.0, 1.0);      // seen from behind: not drawn
        return o;
    }
    fragment O pf(V in [[stage_in]], constant U &u [[buffer(1)]], const device float *faces [[buffer(2)]], texture2d<uint> tex [[texture(0)]], texture2d<float> lm [[texture(1)]]) {
        const device float *F = faces + in.face * 24; float3 P = in.world; O o;
        float s = dot(P, float3(F[0], F[1], F[2])) + F[3], t = dot(P, float3(F[4], F[5], F[6])) + F[7];
        float tx = F[12], ty = F[13], tw = F[14], th = F[15]; int kind = int(F[22]);
        o.inv = 1.0 / dot(P - u.eye.xyz, u.fwd.xyz);
        uint texel; float row = 255.0;
        if (kind == 3) {                                          // sky: the engine's two moving layers, frozen at time zero
            float3 E = P - u.eye.xyz; E.z *= 3.0; E = normalize(E); int ss = int(378.0 * E.x) & 127, vv = int(378.0 * E.y) & 127;
            uint front = tex.read(uint2(uint(tx) + uint(ss), uint(ty) + uint(vv))).r;
            texel = front != 0u ? front : tex.read(uint2(uint(tx) + 128u + uint(ss), uint(ty) + uint(vv))).r;
        } else {
            float fs = floor(s), ft = floor(t); float ms = clamp(fs - tw * floor(fs / tw), 0.0, tw - 1.0), mt = clamp(ft - th * floor(ft / th), 0.0, th - 1.0);
            texel = tex.read(uint2(uint(tx + ms), uint(ty + mt))).r;
            if (kind == 1) row = 63.0;
            else if (kind == 0) {                                 // the engine's own light-to-shade rule on the blended light map
                float lx = F[16], ly = F[17], lw = F[18], lh = F[19];
                float a = clamp((s - F[20]) / 16.0, 0.0, lw - 1.0), b = clamp((t - F[21]) / 16.0, 0.0, lh - 1.0);
                float a0 = min(floor(a), max(lw - 2.0, 0.0)), b0 = min(floor(b), max(lh - 2.0, 0.0)); float fa = a - a0, fb = b - b0;
                float a1 = min(a0 + 1.0, lw - 1.0), b1 = min(b0 + 1.0, lh - 1.0);
                float l00 = lm.read(uint2(uint(lx + a0), uint(ly + b0))).r, l10 = lm.read(uint2(uint(lx + a1), uint(ly + b0))).r;
                float l01 = lm.read(uint2(uint(lx + a0), uint(ly + b1))).r, l11 = lm.read(uint2(uint(lx + a1), uint(ly + b1))).r;
                float lightValue = (l00 * (1.0 - fa) * (1.0 - fb) + l10 * fa * (1.0 - fb) + l01 * (1.0 - fa) * fb + l11 * fa * fb) * 264.0;
                row = clamp(floor(max((65280.0 - lightValue) / 4.0, 64.0) / 256.0), 0.0, 63.0);
            }
        }
        o.colour = float4(float(texel) / 255.0, row / 255.0, 0.0, 1.0); return o;
    }
    """
    struct Uniforms { var vp: simd_float4x4; var eye: SIMD4<Float>; var fwd: SIMD4<Float> }
    // The six views of a lattice point: forward, right and up directions, as in the package format.
    static let F: [SIMD3<Float>] = [SIMD3(1, 0, 0), SIMD3(0, 1, 0), SIMD3(-1, 0, 0), SIMD3(0, -1, 0), SIMD3(0, 0, 1), SIMD3(0, 0, -1)]
    static let R: [SIMD3<Float>] = [SIMD3(0, -1, 0), SIMD3(1, 0, 0), SIMD3(0, 1, 0), SIMD3(-1, 0, 0), SIMD3(0, -1, 0), SIMD3(0, -1, 0)]
    static let Up: [SIMD3<Float>] = [SIMD3(0, 0, 1), SIMD3(0, 0, 1), SIMD3(0, 0, 1), SIMD3(0, 0, 1), SIMD3(-1, 0, 0), SIMD3(1, 0, 0)]

    let n: Int; let cornerCount: Int; private(set) var gpuSeconds = 0.0
    private let queue: MTLCommandQueue; private let pipeline: MTLRenderPipelineState; private let depthState: MTLDepthStencilState
    private let cornerBuffer: MTLBuffer; private let faceBuffer: MTLBuffer; private let texels: MTLTexture; private let light: MTLTexture
    private let colourTarget: MTLTexture; private let invTarget: MTLTexture; private let depthTarget: MTLTexture; private let proj: simd_float4x4; private var atlas: [UInt8]

    /// corners: x, y, z, face number per triangle corner. faces: 24 numbers per face. Sheets: all textures (texel numbers) and all light maps.
    init(device: MTLDevice, face n: Int, corners: [Float], faces: [Float], textureSheet: (width: Int, height: Int, texels: [UInt8]), lightSheet: (width: Int, height: Int, values: [Float])) throws {
        guard n >= 16, n <= 2048, corners.count >= 12, corners.count % 4 == 0, faces.count % 24 == 0, !faces.isEmpty else { throw PackError(description: "nothing to prepare") }
        guard textureSheet.width > 0, textureSheet.height > 0, textureSheet.width <= 16384, textureSheet.height <= 16384, textureSheet.texels.count == textureSheet.width * textureSheet.height,
              lightSheet.width > 0, lightSheet.height > 0, lightSheet.width <= 16384, lightSheet.height <= 16384, lightSheet.values.count == lightSheet.width * lightSheet.height else { throw PackError(description: "the level's textures do not fit the GPU") }
        self.n = n; cornerCount = corners.count / 4; atlas = [UInt8](repeating: 0, count: 6 * n * n * 2)
        guard let q = device.makeCommandQueue(), let cb = device.makeBuffer(bytes: corners, length: corners.count * 4, options: []), let fb = device.makeBuffer(bytes: faces, length: faces.count * 4, options: []) else { throw PackError(description: "GPU buffers") }
        queue = q; cornerBuffer = cb; faceBuffer = fb
        func sheet(_ format: MTLPixelFormat, _ w: Int, _ h: Int, _ bytes: UnsafeRawPointer, _ size: Int) throws -> MTLTexture {
            guard let t = device.makeTexture(descriptor: MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: w, height: h, mipmapped: false)) else { throw PackError(description: "GPU texture") }
            t.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0, withBytes: bytes, bytesPerRow: w * size); return t
        }
        texels = try textureSheet.texels.withUnsafeBytes { try sheet(.r8Uint, textureSheet.width, textureSheet.height, $0.baseAddress!, 1) }
        light = try lightSheet.values.withUnsafeBytes { try sheet(.r32Float, lightSheet.width, lightSheet.height, $0.baseAddress!, 4) }
        let library = try device.makeLibrary(source: ViewPreparer.source, options: nil)
        let pd = MTLRenderPipelineDescriptor(); pd.vertexFunction = library.makeFunction(name: "pv"); pd.fragmentFunction = library.makeFunction(name: "pf")
        pd.colorAttachments[0].pixelFormat = .rg8Unorm; pd.colorAttachments[1].pixelFormat = .r16Float; pd.depthAttachmentPixelFormat = .depth32Float
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .less; dd.isDepthWriteEnabled = true
        pipeline = try device.makeRenderPipelineState(descriptor: pd)
        guard let ds = device.makeDepthStencilState(descriptor: dd) else { throw PackError(description: "GPU depth state") }
        depthState = ds
        func target(_ format: MTLPixelFormat, read: Bool) throws -> MTLTexture {
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: 6 * n, height: n, mipmapped: false); d.usage = .renderTarget; if !read { d.storageMode = .private }
            guard let t = device.makeTexture(descriptor: d) else { throw PackError(description: "GPU render target") }; return t
        }
        colourTarget = try target(.rg8Unorm, read: true); invTarget = try target(.r16Float, read: true); depthTarget = try target(.depth32Float, read: false)
        let near: Float = 0.5, far: Float = 65536, scale = 2 * (Float(n) / 2 - 1) / Float(n)        // one texel of overlap between neighbouring views
        proj = simd_float4x4(rows: [SIMD4(scale, 0, 0, 0), SIMD4(0, scale, 0, 0), SIMD4(0, 0, far / (far - near), -far * near / (far - near)), SIMD4(0, 0, 1, 0)])
    }

    /// The six views from one point, in stored order (view, row, column), 2 bytes per texel each.
    func views(at eye: SIMD3<Float>) throws -> (colour: [UInt8], inverseDistance: [UInt8]) {
        let pass = MTLRenderPassDescriptor()
        for (i, t) in [colourTarget, invTarget].enumerated() {
            pass.colorAttachments[i].texture = t; pass.colorAttachments[i].loadAction = .clear; pass.colorAttachments[i].clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0); pass.colorAttachments[i].storeAction = .store
        }
        pass.depthAttachment.texture = depthTarget; pass.depthAttachment.loadAction = .clear; pass.depthAttachment.clearDepth = 1; pass.depthAttachment.storeAction = .dontCare
        guard let cb = queue.makeCommandBuffer(), let enc = cb.makeRenderCommandEncoder(descriptor: pass) else { throw PackError(description: "GPU encoder") }
        enc.setRenderPipelineState(pipeline); enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        enc.setVertexBuffer(cornerBuffer, offset: 0, index: 0); enc.setVertexBuffer(faceBuffer, offset: 0, index: 2); enc.setFragmentBuffer(faceBuffer, offset: 0, index: 2)
        enc.setFragmentTexture(texels, index: 0); enc.setFragmentTexture(light, index: 1)
        for k in 0..<6 {
            let r = ViewPreparer.R[k], up = ViewPreparer.Up[k], f = ViewPreparer.F[k]
            let view = simd_float4x4(rows: [SIMD4(r, -simd_dot(r, eye)), SIMD4(up, -simd_dot(up, eye)), SIMD4(f, -simd_dot(f, eye)), SIMD4(0, 0, 0, 1)])
            var u = Uniforms(vp: proj * view, eye: SIMD4(eye, 1), fwd: SIMD4(f, 0))
            enc.setViewport(MTLViewport(originX: Double(k * n), originY: 0, width: Double(n), height: Double(n), znear: 0, zfar: 1))
            enc.setScissorRect(MTLScissorRect(x: k * n, y: 0, width: n, height: n))
            enc.setVertexBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 1)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: cornerCount)
        }
        enc.endEncoding()
        #if os(macOS)
        if let blit = cb.makeBlitCommandEncoder() { blit.synchronize(resource: colourTarget); blit.synchronize(resource: invTarget); blit.endEncoding() }
        #endif
        cb.commit(); cb.waitUntilCompleted(); gpuSeconds += cb.gpuEndTime - cb.gpuStartTime
        if let e = cb.error { throw PackError(description: "GPU preparation: \(e.localizedDescription)") }
        var out: [[UInt8]] = []
        for t in [colourTarget, invTarget] {
            t.getBytes(&atlas, bytesPerRow: 6 * n * 2, from: MTLRegionMake2D(0, 0, 6 * n, n), mipmapLevel: 0)
            var block = [UInt8](repeating: 0, count: 6 * n * n * 2)
            for k in 0..<6 { for y in 0..<n { let from = (y * 6 * n + k * n) * 2, to = (k * n * n + y * n) * 2; block.replaceSubrange(to..<(to + 2 * n), with: atlas[from..<(from + 2 * n)]) } }
            out.append(block)
        }
        return (out[0], out[1])
    }
}

enum GodsEye {
    /// A small file in the level format that the rules show as a thing (a health or ammunition box), as the renderer wants it:
    /// corners, face records, a sheet of its textures and a sheet of its light maps. nil when the file cannot be used.
    static func boxData(_ raw: [UInt8]) -> (corners: [Float], faces: [Float], textures: (Int, Int, [UInt8]), light: (Int, Int, [Float]))? {
        guard let lv = try? LevelFile(raw: raw, liveMovers: false), !lv.faces.isEmpty,
              let d = try? lv.gpuData(0..<lv.faces.count, textureWidth: 256, lightWidth: 256) else { return nil }
        return (d.corners, d.records, d.textures, d.light)
    }

    /// Place rectangles left to right in rows of a sheet of the given width; returns their positions and the sheet's height.
    static func shelves(_ sizes: [(Int, Int)], width: Int) -> ([(Int, Int)], Int) {
        var at = [(Int, Int)](repeating: (0, 0), count: sizes.count); var x = 0, y = 0, row = 0
        for i in sizes.indices.sorted(by: { sizes[$0].1 != sizes[$1].1 ? sizes[$0].1 > sizes[$1].1 : $0 < $1 }) {
            let (w, h) = sizes[i]; if x + w > width { x = 0; y += row; row = 0 }
            at[i] = (x, y); x += w; row = max(row, h)
        }
        return (at, max(y + row, 1))
    }

    /// Prepare one level from the game's files into a package of stored views. The game is not run.
    @discardableResult
    static func prepare(device: MTLDevice, files: PakFiles, level name: String, face n: Int = 256, grid: SIMD3<Double> = SIMD3(128, 128, 32), to url: URL, liveMovers: Bool = true, progress: ((Int, Int) -> Void)? = nil) throws -> [String: Any] {
        let started = Date()
        guard let raw = files.read("maps/\(name).bsp") else { throw PackError(description: "the game's files have no level named \(name)") }
        guard let palette = files.read("gfx/palette.lmp"), palette.count >= 768, let colormap = files.read("gfx/colormap.lmp"), colormap.count >= 16384 else { throw PackError(description: "the game's colour tables are missing") }
        let lv = try LevelFile(raw: raw, liveMovers: liveMovers)
        guard let start = lv.entities.first(where: { $0["classname"] == "info_player_start" }), let so = start["origin"]?.split(separator: " ").compactMap({ Double($0) }), so.count == 3 else { throw PackError(description: "the level has no start point") }
        let eye = SIMD3(so[0], so[1], so[2] + 22); let keys = lv.reachableLattice(eye: eye, grid: grid)
        guard !keys.isEmpty, !lv.faces.isEmpty else { throw PackError(description: "no place to stand was found in the level") }
        let latticeSeconds = Date().timeIntervalSince(started)

        // Which 16-unit boxes are open space: the phone uses this to pick stored views with a clear line to the camera, and to walk.
        var low = SIMD3<Double>(repeating: .infinity), high = SIMD3<Double>(repeating: -.infinity)
        for k in keys { let p = SIMD3(Double(k.x), Double(k.y), Double(k.z)) * grid; low = simd_min(low, p); high = simd_max(high, p) }
        let margin = SIMD3<Double>(160, 160, 96); var lo = (low - margin) / 16; lo = SIMD3(lo.x.rounded(.down), lo.y.rounded(.down), lo.z.rounded(.down)) * 16
        var span = (high + margin - lo) / 16; span = SIMD3(span.x.rounded(.up), span.y.rounded(.up), span.z.rounded(.up)); let dims = (Int(span.x), Int(span.y), Int(span.z))
        guard dims.0 > 0, dims.1 > 0, dims.2 > 0, dims.0 * dims.1 * dims.2 <= 64_000_000 else { throw PackError(description: "the level is too large for the open-space map") }
        var bits = [UInt8](repeating: 0, count: (dims.0 * dims.1 * dims.2 + 7) / 8); var index = 0
        for z in 0..<dims.2 { for y in 0..<dims.1 { for x in 0..<dims.0 {
            if lv.open(lo + SIMD3(Double(x) + 0.5, Double(y) + 0.5, Double(z) + 0.5) * 16) { bits[index >> 3] |= UInt8(1 << (index & 7)) }
            index += 1
        } } }
        let occ = try deflateRaw(bits)

        // The still world: its plain shape goes into the package (the phone draws it once per frame) and its faces into the stored views.
        let world = try lv.gpuData(0..<lv.stillFaces, textureWidth: 4096, lightWidth: 2048); let mesh = world.mesh
        let meshBlob = try deflateRaw(mesh.withUnsafeBytes { Array($0) })
        let preparer = try ViewPreparer(device: device, face: n, corners: world.corners, faces: world.records, textureSheet: world.textures, lightSheet: world.light)
        // Doors, lifts and buttons are not in the stored views. Their faces, textures and light maps go into the package as they are,
        // and the phone draws them where the rules say they are at that moment.
        var moverBlobs: [Data] = []; var moverList: [[String: Any]] = []; var moverSizes: [String: Any] = [:]
        if !lv.movers.isEmpty {
            let m = try lv.gpuData(lv.stillFaces..<lv.faces.count, textureWidth: 1024, lightWidth: 512); var at = 0
            for mv in lv.movers {
                let count = mv.faces.reduce(0) { $0 + max(0, lv.faces[$1].v.count - 2) * 3 }
                moverList.append(["model": mv.model, "class": mv.kind, "origin": [mv.rest.x, mv.rest.y, mv.rest.z], "first": at, "count": count]); at += count
            }
            moverBlobs = [try deflateRaw(m.corners.withUnsafeBytes { Array($0) }), try deflateRaw(m.records.withUnsafeBytes { Array($0) }), try deflateRaw(m.textures.2), try deflateRaw(m.light.2.withUnsafeBytes { Array($0) })]
            moverSizes = ["cornerCount": m.corners.count / 4, "faceCount": m.records.count / 24, "textureSize": [m.textures.0, m.textures.1], "lightSize": [m.light.0, m.light.1]]
        }

        // Views are written as they are made; the header (which lists where each one is) goes in front at the end.
        let fixed = 768 + occ.count + meshBlob.count + 16384; let head = fixed + moverBlobs.reduce(0) { $0 + $1.count }; var offset = head; var cells: [[String: Any]] = []
        let part = url.appendingPathExtension("part"); FileManager.default.createFile(atPath: part.path, contents: nil)
        guard let body = FileHandle(forWritingAtPath: part.path) else { throw PackError(description: "cannot write \(part.lastPathComponent)") }
        defer { try? FileManager.default.removeItem(at: part) }
        body.write(Data(palette.prefix(768))); body.write(occ); body.write(meshBlob); body.write(Data(colormap.prefix(16384)))
        for blob in moverBlobs { body.write(blob) }
        for (i, k) in keys.enumerated() {
            let p = SIMD3(Double(k.x), Double(k.y), Double(k.z)) * grid; let v = try preparer.views(at: SIMD3(Float(p.x), Float(p.y), Float(p.z)))
            let c = try deflateRaw(v.colour), d = try deflateRaw(v.inverseDistance); body.write(c); body.write(d)
            cells.append(["k": [Int(k.x), Int(k.y), Int(k.z)], "c": [offset, c.count], "d": [offset + c.count, d.count]]); offset += c.count + d.count
            if i % 16 == 0 { progress?(i, keys.count) }
        }
        body.closeFile(); progress?(keys.count, keys.count)
        var header: [String: Any] = ["format": "jsnow-cells-1", "level": name, "supersample": 1, "face": n, "grid": [grid.x, grid.y, grid.z], "eye": [eye.x, eye.y, eye.z], "palette": [0, 768], "colour": "lit",
                                     "occupancy": ["origin": [lo.x, lo.y, lo.z], "voxel": 16, "dims": [dims.0, dims.1, dims.2], "blob": [768, occ.count]],
                                     "mesh": ["blob": [768 + occ.count, meshBlob.count], "triangles": mesh.count / 9], "colormap": [768 + occ.count + meshBlob.count, 16384], "cells": cells]
        if !moverBlobs.isEmpty {
            var at = fixed; var places: [[Int]] = []
            for blob in moverBlobs { places.append([at, blob.count]); at += blob.count }
            header["movers"] = ["corners": places[0], "faces": places[1], "textures": ["size": moverSizes["textureSize"]!, "blob": places[2]], "lightmaps": ["size": moverSizes["lightSize"]!, "blob": places[3]],
                                "cornerCount": moverSizes["cornerCount"]!, "faceCount": moverSizes["faceCount"]!, "list": moverList] as [String: Any]
        }
        let hj = try JSONSerialization.data(withJSONObject: header); var front = Data("JSNW".utf8); var numbers = [UInt32(1), UInt32(hj.count)]; front.append(Data(bytes: &numbers, count: 8)); front.append(hj)
        let whole = url.appendingPathExtension("tmp"); FileManager.default.createFile(atPath: whole.path, contents: front)
        guard let out = FileHandle(forWritingAtPath: whole.path), let source = FileHandle(forReadingAtPath: part.path) else { throw PackError(description: "cannot write \(url.lastPathComponent)") }
        out.seekToEndOfFile()
        while true { let chunk = source.readData(ofLength: 8 << 20); if chunk.isEmpty { break }; out.write(chunk) }
        out.closeFile(); source.closeFile(); try? FileManager.default.removeItem(at: url); try FileManager.default.moveItem(at: whole, to: url)
        return ["level": name, "latticePoints": keys.count, "triangles": mesh.count / 9, "face": n, "bytes": front.count + offset, "seconds": Date().timeIntervalSince(started), "latticeSeconds": latticeSeconds,
                "gpuSeconds": preparer.gpuSeconds, "device": device.name, "gameExecuted": false, "movingPieces": lv.movers.count, "places": lv.reachCounts]
    }
}
// JSNOW Cells: iPhone test app. Shows a level from a JSNOW package (stored views made from the game's files),
// lets you walk through it, and can run a measured benchmark: frames shown per second, late frames, GPU time.
import SwiftUI
import MetalKit
import UIKit
import os
import AVFoundation
import GameController

/// Launch options: the command line, or else Data/launch-args.txt inside the app (options separated by spaces or lines), for
/// runs started from Xcode without a terminal.
enum LaunchArgs {
    static var all: [String] = {
        let given = CommandLine.arguments
        guard given.count <= 1, let url = Bundle.main.url(forResource: "Data", withExtension: nil)?.appendingPathComponent("launch-args.txt"),
              let text = try? String(contentsOf: url, encoding: .utf8) else { return given }
        return given + text.split(whereSeparator: { $0 == " " || $0 == "\n" }).map(String.init)
    }()
}

final class RunStats {
    let name: String; let scale: Double; let cells: Int
    var presented: [Double] = []; var drawn: [Double] = []; var gpu: [Double] = []; var cellsUsed: [Int] = []; let lock = NSLock()
    let cpuStart = RunStats.cpuSeconds(); let wallStart = CACurrentMediaTime(); let thermalStart = ProcessInfo.processInfo.thermalState.rawValue
    init(name: String, scale: Double, cells: Int) { self.name = name; self.scale = scale; self.cells = cells }
    static func cpuSeconds() -> Double {
        var u = rusage(); getrusage(RUSAGE_SELF, &u)
        return Double(u.ru_utime.tv_sec + u.ru_stime.tv_sec) + Double(u.ru_utime.tv_usec + u.ru_stime.tv_usec) / 1e6
    }
    func summary(drawable: (Int, Int)) -> [String: Any] {
        let got = lock.try(); if !got { lock.lock() }; let shown = presented.filter { $0 > 0 }.sorted(); let calls = drawn; let g = gpu.sorted(); let used = cellsUsed; lock.unlock()
        // Frame times as the display reports them; if this system gives none, the times at which each frame was drawn (one per display refresh).
        let fromDisplay = shown.count > calls.count / 2; let p = fromDisplay ? shown : calls
        let wall = CACurrentMediaTime() - wallStart; let span = p.count > 1 ? p.last! - p.first! : 0
        var late = 0; var worst = 0.0
        if p.count > 1 { for i in 1..<p.count { let d = p[i] - p[i - 1]; worst = max(worst, d); if d > 0.0125 { late += 1 } } }
        let gsum = g.reduce(0, +)
        return ["name": name, "scale": scale, "cells": cells, "frameTimesFrom": fromDisplay ? "display" : "draw calls", "drawCalls": calls.count, "lockWasBusy": !got, "drawable": [drawable.0, drawable.1], "wallSeconds": wall,
                "framesShown": p.count, "framesPerSecond": span > 0 ? Double(p.count - 1) / span : 0, "lateFrames": late,
                "lateShare": p.count > 1 ? Double(late) / Double(p.count - 1) : 0, "worstIntervalMs": worst * 1000,
                "gpuMsMean": g.isEmpty ? 0 : gsum / Double(g.count) * 1000, "gpuMsP95": g.isEmpty ? 0 : g[min(g.count - 1, g.count * 95 / 100)] * 1000,
                "gpuMsMax": (g.last ?? 0) * 1000, "gpuBusyShare": wall > 0 ? gsum / wall : 0,
                "cpuShareOfAllCores": wall > 0 ? (RunStats.cpuSeconds() - cpuStart) / wall / Double(ProcessInfo.processInfo.activeProcessorCount) : 0,
                "meanCellsUsed": used.isEmpty ? 0 : Double(used.reduce(0, +)) / Double(used.count),
                "thermalStart": thermalStart, "thermalEnd": ProcessInfo.processInfo.thermalState.rawValue]
    }
}

struct BenchStep { let name: String; let seconds: Double; let scale: Double; let cells: Int; var things = 0; var pathRate = 20.0 }

/// Game sound: the rules side produces it step by step; this plays it.
final class SoundOut {
    /// Set before the game starts to produce the sound but play it at no volume (long unattended runs).
    static var quiet = false
    private let engine = AVAudioEngine(); private var ring = [Int16](repeating: 0, count: 1 << 16); private var head = 0; private var tail = 0; private var lock = os_unfair_lock(); private let keep: Int
    init?(sampleRate: Double) {
        keep = (Int(sampleRate * 0.2) * 2) & 0xFFFE                       // never fall more than a fifth of a second behind
        try? AVAudioSession.sharedInstance().setCategory(.ambient); try? AVAudioSession.sharedInstance().setActive(true)
        guard let format = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: sampleRate, channels: 2, interleaved: false) else { return nil }
        let node = AVAudioSourceNode(format: format) { [unowned self] _, _, frames, list in
            let b = UnsafeMutableAudioBufferListPointer(list)
            guard b.count >= 2, let l = b[0].mData?.assumingMemoryBound(to: Float.self), let r = b[1].mData?.assumingMemoryBound(to: Float.self) else { return noErr }
            os_unfair_lock_lock(&self.lock)
            for i in 0..<Int(frames) {
                if self.tail != self.head { l[i] = Float(self.ring[self.tail]) / 32768; r[i] = Float(self.ring[self.tail + 1]) / 32768; self.tail = (self.tail + 2) & 0xFFFF } else { l[i] = 0; r[i] = 0 }
            }
            os_unfair_lock_unlock(&self.lock); return noErr
        }
        engine.attach(node); engine.connect(node, to: engine.mainMixerNode, format: format)
        if SoundOut.quiet { engine.mainMixerNode.outputVolume = 0 }
        do { try engine.start() } catch { return nil }
    }
    func push(_ samples: [Int16], frames: Int) {
        os_unfair_lock_lock(&lock)
        for i in stride(from: 0, to: frames * 2, by: 2) { let next = (head + 2) & 0xFFFF; if next == tail { break }; ring[head] = samples[i]; ring[head + 1] = samples[i + 1]; head = next }
        if (head - tail) & 0xFFFF > keep { tail = (head - keep) & 0xFFFF }
        os_unfair_lock_unlock(&lock)
    }
}

/// What the rules side reported after one step.
struct RulesState {
    var eye = SIMD3<Float>(0, 0, 0); var viewAngles = SIMD3<Float>(0, 0, 0); var look = SIMD2<Float>(0, 0)
    var things: [Thing] = []; var gun: Thing?; var lights: [[Float]] = []; var tints: [[Float]] = []; var time = 0.0; var health = 0; var ammo = 0; var armour = 0
    /// Doors, lifts and buttons the rules side is showing: the level's model number -> where it has moved to.
    var movers: [Int: SIMD3<Float>] = [:]
    /// Health and ammunition boxes (small files in the level format): which file, and where.
    var boxes: [(model: String, origin: SIMD3<Float>)] = []
}

func wrapDegrees(_ d: Float) -> Float { var x = d.truncatingRemainder(dividingBy: 360); if x > 180 { x -= 360 }; if x < -180 { x += 360 }; return x }

/// The rules side on the phone: the real open game engine (LibreQuake in TyrQuake). It only decides what happens; our renderer draws.
/// It runs 30 steps a second. The picture is drawn four times as often: positions are blended between the last two steps,
/// and the look direction is owned by the display side, so turning the view never waits for a step.
final class RulesHost {
    static private(set) var rate = 30
    var view = JNBridgeView(); private(set) var level = ""; private(set) var playing = false
    var look = SIMD2<Float>(0, 0)              // pitch (down is positive) and yaw, degrees
    private(set) var state = RulesState(); private(set) var previous = RulesState(); private(set) var stepMark = 0.0
    private(set) var stepSeconds = 0.0; private(set) var steps = 0; private(set) var soundOn = false
    private var entities = [JNBridgeEntity](repeating: JNBridgeEntity(), count: 256); private var sound: SoundOut?; private var soundTried = false; private var samples = [Int16](repeating: 0, count: 8192 * 2)
    /// The save slot HALLOW's Telegram sync already carries for this title (same name its first player used).
    static let slot = "jsnow_phone_slot"
    private let slotFile: URL
    init?(pak: URL, saves: URL, resume: Bool = false) {
        slotFile = saves.appendingPathComponent("id1/\(RulesHost.slot).sav")
        try? FileManager.default.createDirectory(at: saves, withIntermediateDirectories: true)
        if jn_title_open(pak.path, saves.path, 30) != 0 {              // a host that only knows 60 or 120 refuses 30 before it starts anything: ask again
            guard jn_title_open(pak.path, saves.path, 60) == 0 else { return nil }
            RulesHost.rate = 60
        }
        startedFromSave = resume && FileManager.default.fileExists(atPath: slotFile.path)
        _ = jn_title_command(startedFromSave ? "stopdemo\nload \(RulesHost.slot)" : "stopdemo\nmap start")
    }
    private(set) var startedFromSave = false
    /// Write the player's progress into the game's own save file. False when there is nothing to save (no level running, or the player is dead).
    func save() -> Bool {
        var s = JNTitleSnapshot()
        guard jn_title_snapshot(&s) == 0, s.active != 0, s.health > 0 else { return false }
        guard jn_title_command("save \(RulesHost.slot)") == 0, jn_title_step(0, 0, 0, 0, 0) == 0 else { return false }
        return FileManager.default.fileExists(atPath: slotFile.path)
    }
    /// Coming back from the library: a dead player starts again from the save, or from the first level when there is none.
    func revive() {
        var s = JNTitleSnapshot()
        guard jn_title_snapshot(&s) == 0, s.health <= 0 else { return }
        _ = jn_title_command(FileManager.default.fileExists(atPath: slotFile.path) ? "load \(RulesHost.slot)" : "map start")
    }
    func step(buttons: UInt16, moveX: Float, moveY: Float, now: Double) -> Bool {
        func axis(_ x: Float) -> Int16 { Int16(max(-1, min(1, x)) * 32767) }
        let t0 = CACurrentMediaTime(); look.x = max(-70, min(80, look.x)); let sent = look
        jn_bridge_set_angles(sent.x, sent.y)
        guard jn_title_step(buttons, axis(moveX), axis(moveY), 0, 0) == 0 else { return false }
        _ = jn_bridge_view(&view); var s = JNTitleSnapshot()
        if jn_title_snapshot(&s) == 0 {
            playing = s.active != 0 && s.connected == 4
            level = withUnsafeBytes(of: &s.map) { String(cString: $0.bindMemory(to: CChar.self).baseAddress!) }
        }
        var after = [Float](repeating: 0, count: 3); jn_bridge_get_angles(&after)
        look += SIMD2(after[0] - sent.x, wrapDegrees(after[1] - sent.y))          // the engine turned the player itself (teleporter, level start)
        var st = RulesState(); st.eye = SIMD3(view.vieworg.0, view.vieworg.1, view.vieworg.2); st.viewAngles = SIMD3(view.viewangles.0, view.viewangles.1, view.viewangles.2); st.look = look; st.time = view.time
        for i in 0..<Int(min(view.light_count, 4)) { st.lights.append((0..<5).map { jn_view_light(&view, Int32(i), Int32($0)) }) }
        for i in 0..<4 { st.tints.append((0..<4).map { Float(jn_view_tint(&view, Int32(i), Int32($0))) }) }
        withUnsafeBytes(of: view.stats) { p in st.health = Int(p.load(fromByteOffset: 0, as: Int32.self)); st.ammo = Int(p.load(fromByteOffset: 12, as: Int32.self)); st.armour = Int(p.load(fromByteOffset: 16, as: Int32.self)) }
        let n = Int(jn_bridge_entities(&entities, 256))
        for i in 0..<max(0, min(n, 256)) {
            let e = entities[i]; let name = withUnsafeBytes(of: e.model) { String(cString: $0.bindMemory(to: CChar.self).baseAddress!) }
            let o = SIMD3<Float>(e.origin.0, e.origin.1, e.origin.2)
            if name.hasPrefix("*"), let piece = Int(name.dropFirst()) { st.movers[piece] = o; continue }
            if name.hasSuffix(".bsp") { st.boxes.append((name, o)); continue }
            guard name.hasSuffix(".mdl") else { continue }
            let l = thingLight(base: e.light, floor: 0, at: o, lights: st.lights)
            st.things.append(Thing(model: name, frame: Int(e.frame), skin: Int(e.skin), origin: o, angles: SIMD3(e.angles.0, e.angles.1, e.angles.2), ambient: l.ambient, shade: l.shade))
        }
        let gunName = withUnsafeBytes(of: view.weapon_model) { String(cString: $0.bindMemory(to: CChar.self).baseAddress!) }
        if !gunName.isEmpty, st.health > 0 {
            let o = SIMD3<Float>(view.weapon_origin.0, view.weapon_origin.1, view.weapon_origin.2); let l = thingLight(base: view.weapon_light, floor: 24, at: o, lights: st.lights)
            st.gun = Thing(model: gunName, frame: Int(view.weapon_frame), skin: 0, origin: o, angles: SIMD3(view.weapon_angles.0, view.weapon_angles.1, view.weapon_angles.2), ambient: l.ambient, shade: l.shade)
        }
        previous = steps == 0 ? st : state; state = st; stepMark = now
        let got = Int(jn_title_audio_copy(&samples, 8192))
        if got > 0 {
            if !soundTried { soundTried = true; let guess = Double(got * RulesHost.rate); sound = SoundOut(sampleRate: [22050.0, 44100.0, 48000.0].min { abs($0 - guess) < abs($1 - guess) }!); soundOn = sound != nil }
            sound?.push(samples, frames: got)
        }
        stepSeconds += CACurrentMediaTime() - t0; steps += 1
        return true
    }
    var error: String { jn_title_error().map { String(cString: $0) } ?? "unknown" }
}

/// A thread of its own that wakes every 5 ms. Its own longest gap tells a frozen app (the debugger or the system stopping every
/// thread) from a busy drawing thread: when the drawing thread goes quiet but this thread keeps waking, something on the main
/// thread outside draw(in:) held it, and `inDraw` says whether the hang was inside draw(in:) or between two calls.
final class Watchdog {
    static let shared = Watchdog()
    private let lock = NSLock(); private var started = false
    private var maxGap = 0.0, mainHang = 0.0, hangInDraw = false, lastBeat = 0.0, inDraw = false
    func start() {
        lock.lock(); let go = !started; started = true; lock.unlock()
        guard go else { return }
        let t = Thread { [unowned self] in
            var last = CACurrentMediaTime()
            while true {
                usleep(5_000)
                let now = CACurrentMediaTime()
                self.lock.lock()
                self.maxGap = max(self.maxGap, now - last)
                if self.lastBeat > 0, now - self.lastBeat > self.mainHang { self.mainHang = now - self.lastBeat; self.hangInDraw = self.inDraw }
                self.lock.unlock()
                last = now
            }
        }
        t.name = "hallow.watchdog"; t.qualityOfService = .userInteractive; t.start()
    }
    /// The main thread entering (true) or leaving (false) draw(in:).
    func beat(inDraw d: Bool) { lock.lock(); lastBeat = CACurrentMediaTime(); inDraw = d; lock.unlock() }
    /// Since the last call: this thread's longest gap, the longest time the main thread went without a beat, and where it was.
    func take() -> (gapMs: Double, mainHangMs: Double, inDraw: Bool) {
        lock.lock(); defer { lock.unlock() }
        let r = (maxGap * 1000, mainHang * 1000, hangInDraw); maxGap = 0; mainHang = 0; return r
    }
}

final class Game: NSObject, MTKViewDelegate, ObservableObject {
    @Published var hud = "loading"
    let device = MTLCreateSystemDefaultDevice()!
    var renderer: CellRenderer?; var pack: Pack?; var poses: EvalPoses?; var camera = ViewCamera(eye: .zero, yaw: 0, pitchUp: 0); var move = SIMD2<Float>(0, 0)
    private(set) var packName = ""; private var available: [String] = []; private var eyeAboveFloor: Float = 46
    private var lastTime = CACurrentMediaTime(); private var frame = 0; private weak var view: MTKView?
    private var queue: [String] = []; private var done: [String] = []; private var sustainedMinutes = 10.0; private var benchmarking = false; private var finished = false
    private var steps: [BenchStep] = []; private var stats: RunStats?; private var stepEnd = 0.0; private var pathStart = 0.0; private var following = false
    private var enginePipeline: MTLRenderPipelineState?; private var engineTexture: MTLTexture?
    private var host: RulesHost?; private(set) var gameMode = false; var fire = false; var jump = false; private var lookDelta = SIMD2<Float>(0, 0)
    private var driveWaitingSince: Double = 0; private var probeGpu: [Int: (Double, Int)] = [:]; private var pendingSceneGpu: Double = 0
    private var lapSeen = -1, lapMarkFrames = 0; private var lapMarkTotal: Double = 0; private var lapMeans: [Double] = []
    private var info: [String: Any] = [:]; private var runs: [[String: Any]] = []; private var heartbeat: Timer?; private var hudMark = CACurrentMediaTime(); private var stage = "launch"; private var lastSize = (0, 0); private var playScale: CGFloat = 1
    private var proving: ProvingGround?; private var actors: ActorRenderer?; private var skins: SkinRenderer?
    // the Witcher-profile open world (-ow)
    private var openWorld: OpenWorld?; private var particles: ParticleRenderer?; private var sound: OWSound?
    /// Development mode for the shared test world; does not select a GTA rules provider.
    let manualWorldControls = LaunchArgs.all.contains("-interactive-ow") && LaunchArgs.all.contains("-ow")
    /// Developer-only original-scene inspection. No title rules, population, save transport or Telegram execution.
    let inspectingSurface = LaunchArgs.all.contains("-inspect-surface")
    private var inspectionStats: RunStats?
    private let inspectionRunID = UUID().uuidString
    private var inspectionFinalStats: [String: Any]?
    var playerControlledWorld: Bool { manualWorldControls || freePlay }
    private var owHeldActions: UInt32 = 0, owPressedActions: UInt32 = 0
    private var owPlayStart = 0.0
    func worldAction(_ name: String, held: Bool) {
        guard playerControlledWorld, !paused, !failed else { return }
        let bit: UInt32
        switch name { case "MELEE": bit = UInt32(OW_INPUT_MELEE); case "BOLT": bit = UInt32(OW_INPUT_BOLT)
        case "PUSH": bit = UInt32(OW_INPUT_PUSH); case "BURN": bit = UInt32(OW_INPUT_BURN); default: return }
        if held { owHeldActions |= bit; owPressedActions |= bit } else { owHeldActions &= ~bit }
    }
    func worldJump(_ held: Bool) {
        guard freePlay, !paused, !failed else { return }
        if held && !jump { freeJump = true }
        jump = held
    }
    private func clearInput() { fire = false; jump = false; move = .zero; owHeldActions = 0; owPressedActions = 0; freeJump = false; freeSprint = false; padMoving = false }
    /// -free: walk anywhere in a surface-light level (touch or a game controller), no route; day and night run a 15-minute cycle.
    @Published private(set) var freePlay = false
    private var freeStart = 0.0, freeVz: Float = 0, freeOnGround = false, freeSprint = false, freeJump = false, padMoving = false
    private var freeSafe: SIMD3<Float>?; private var lastLocalSave = 0.0, lastTelegramSave = 0.0
    private var freeLoading = false, freeSaving = false, freeSaveTelegram = false, freeSessionClosed = false
    private var freeNeedsReload = false
    private var freeSaveCallbacks: [(Bool) -> Void] = []
    private var shadows: ContactShadows?; private var upscaler: Upscaler?
    /// SALTLINE (-drive): the car, its camera and its drawing (Drive.swift); nil otherwise.
    var drive: DriveMode?
    @Published private(set) var driving = false
    @Published var speedText = ""
    /// The engine's revs, 0 to 1 of the limiter (the bar under the speed).
    @Published var revBar: Double = 0
    @Published var timeText = ""
    /// The driver's instruments (SALTLINE): their own small model, so a change redraws them and nothing else.
    let driveHUD = DriveHUDModel(); private var shownFps: Double = 120
    /// The debug line over the picture (frame rate, GPU time, tiles): off while driving unless -debug-hud.
    let debugText = LaunchArgs.all.contains("-debug-hud")
    func nextCamera() { if let d = drive { d.camMode = (d.camMode + 1) % DriveMode.cameraNames.count } }
    private var lastSpeedShown = -1, lastDriveStatus = 0.0
    /// Lasting marks on the world from play (scorched ground where fire burned), kept in saves: place (x, y, ground z, radius), strength.
    private var worldMarks: [(place: SIMD4<Float>, strength: Float)] = []
    private var owStretches: [(name: String, from: Int, to: Int)] = []; private var owFootFrom = Int.max; private var owSeconds: [[String: Any]] = []
    private var owModes: [(from: Int, to: Int, mode: Int32)] = []
    /// One pass of the route (s). A soak run (-soak-minutes M) rides it again and again; the day, weather and stretches follow
    /// each pass, while the people, rules and cache carry on.
    private var owRouteSeconds = 0.0
    private func owMode(_ pose: Int) -> Int32 { owModes.first { pose >= $0.from && pose < $0.to }?.mode ?? (pose >= owFootFrom ? 1 : 0) }
    private var owLastSecond = 0.0; private var owLastEye: SIMD3<Float>?; private var owSpeed: Float = 0; private var owThin = 0; private var owFrames = 0
    private var owMark: (shown: Int, late: Int, gpu: Double, gpuFrames: Int, cpu: Double, wall: Double, spawns: Int64, sounds: Int, fetchedBytes: Int) = (0, 0, 0, 0, 0, 0, 0, 0, 0)
    /// The drawing thread's own time per frame (ms), the worst of each part over the last second: to find what makes a frame late
    /// when the GPU is not the cause. gap: the longest time between two frames being started (the thread busy elsewhere).
    private struct MainTimes { var total = 0.0, gap = 0.0, advance = 0.0, particles = 0.0, sound = 0.0, prefetch = 0.0, drawable = 0.0, encode = 0.0, commit = 0.0; var slow = 0 }
    private var mainTimes = MainTimes(); private var lastDrawCall = 0.0
    /// Where the main thread's time goes in a SALTLINE frame (milliseconds, summed since the last status file), the worst frame
    /// and the longest gap between two frames, and how many frames took the CPU longer than a 120 Hz frame lasts (8.33 ms).
    private struct FrameCost { var frames = 0; var update = 0.0, prefetch = 0.0, screenWait = 0.0, cubeSide = 0.0, scene = 0.0, finish = 0.0, total = 0.0, worst = 0.0, worstGap = 0.0; var over8 = 0 }
    private var frameCost = FrameCost()
    /// The status file is put into words and written here, not on the thread that draws.
    private static let statusQueue = DispatchQueue(label: "jsnow.status", qos: .utility)
    /// -encode-threads N: the level's draws of the frame's own pass said on N threads at once (SurfaceWorld.encodeParallel);
    /// 1 (the default): one encoder, as before.
    private static let encodeThreads: Int = { if let i = LaunchArgs.all.lastIndex(of: "-encode-threads"), i + 1 < LaunchArgs.all.count, let v = Int(LaunchArgs.all[i + 1]) { return max(1, min(8, v)) }; return 1 }()
    private static func ms(_ since: Double) -> Double { (CACurrentMediaTime() - since) * 1000 }
    /// The game whose folder (NAME.stream) holds the rules, poses, extras, skins and actors: -game NAME, else the streamed pack's
    /// name (-pack NAME-streamed), else the two test worlds. Any folder written by scene_bake.py stream plays this way.
    static func owGameName(_ args: [String]) -> String {
        if let i = args.firstIndex(of: "-game"), i + 1 < args.count { return args[i + 1] }
        if let i = args.firstIndex(of: "-pack"), i + 1 < args.count, args[i + 1].hasSuffix("-streamed") {
            let n = String(args[i + 1].dropLast(9)); if n != "sponza" { return n }
        }
        return args.contains("-brutal") ? "brutal" : "openworld"
    }
    private var owFolder: URL? {
        let name = Game.owGameName(LaunchArgs.all) + ".stream"
        if LaunchArgs.all.contains("-telegram") { return TelegramLink.shared.playFolder.appendingPathComponent(name) }
        if let own = shipped?.appendingPathComponent("games/" + name), FileManager.default.fileExists(atPath: own.path) { return own }
        return shipped?.appendingPathComponent(name)
    }
    private var thingRenderer: ThingRenderer?; private var frameThings: [Thing] = []; private var rulesTime = 0.0; private var rulesEpoch = 0.0; private var rulesDone = 0
    private var pathRate = 20.0; private var benchThings = 0; private var benchModels: [String] = []
    private var preparing: String?; private var prepareNote = ""; private var prepareFailed: Set<String> = []; private var benchPrepared = false
    private var prepared: URL { documents.appendingPathComponent("packages") }
    private var live: [Double] = []; private var liveShown: [Double] = []; private let liveLock = NSLock()
    private let native: CGSize = { let b = UIScreen.main.nativeBounds.size; return CGSize(width: max(b.width, b.height), height: min(b.width, b.height)) }()
    /// shipped: packages and camera paths that come with the app (may be missing). content: the game's own files, a folder holding id1/pak0.pak.
    /// work: a writable folder for prepared packages, saves and status files. HALLOW passes the folder it filled from Telegram as `content`.
    /// saves: the player's save folder. When given (HALLOW gives the folder it syncs with Telegram), the game starts from the save found there,
    /// and Exit writes the save and pauses instead of closing, because the rules can be opened only once in the life of the app.
    let documents: URL; let shipped: URL?; let content: URL?; let saves: URL?; var onExit: (() -> Void)?
    private(set) var paused = false; private(set) var failed = false; private(set) var savedOnExit = false
    private var attached = false
    private var gameFiles: PakFiles?
    init(shipped: URL? = Bundle.main.url(forResource: "Data", withExtension: nil), content: URL? = nil, work: URL = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0], saves: URL? = nil) {
        self.shipped = shipped; self.content = content ?? shipped; documents = work; self.saves = saves; super.init()
        do { try FileManager.default.createDirectory(at: work, withIntermediateDirectories: true) }
        catch { failed = true; fail("Runtime work folder is not writable: \(error)") }
        NotificationCenter.default.addObserver(self, selector: #selector(leftForeground), name: UIApplication.willResignActiveNotification, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(enteredForeground), name: UIApplication.didBecomeActiveNotification, object: nil)
    }
    /// For checks from outside: frames drawn so far, the level the rules are in, whether this session began from a save, whether the rules are loaded.
    var progress: (frame: Int, level: String, fromSave: Bool, playing: Bool) { (frame, host?.level ?? "", host?.startedFromSave ?? false, gameMode && host != nil) }
    /// True when the rules are not running, so the save files cannot change (HALLOW checks this before it uploads them).
    var quiet: Bool { host == nil || paused || failed }
    // Running totals since the app started, for long runs: pictures shown, pictures shown late (more than 12.5 ms after the one before), graphics time.
    private var shownTotal = 0; private var lateTotal = 0; private var lastShown = 0.0; private var gpuTotal = 0.0; private var gpuFrames = 0
    var totals: (frames: Int, shown: Int, late: Int, gpuSeconds: Double, gpuFrames: Int, rulesSeconds: Double, rulesSteps: Int, health: Int) {
        liveLock.lock(); defer { liveLock.unlock() }
        return (frame, shownTotal, lateTotal, gpuTotal, gpuFrames, host?.stepSeconds ?? 0, host?.steps ?? 0, host?.state.health ?? 0)
    }
    /// Start a named level from its beginning.
    func startLevel(_ name: String) { if host != nil, !paused, !failed { _ = jn_title_command("map \(name)") } }
    /// The app is leaving the screen: keep the progress.
    @objc private func leftForeground() {
        clearInput()
        if freePlay, !paused, !failed {
            let task = UIApplication.shared.beginBackgroundTask(withName: "HALLOW world save")
            saveFree(toTelegram: false) { _ in if task != .invalid { UIApplication.shared.endBackgroundTask(task) } }
        }
        if gameMode, !paused, !failed, saves != nil { _ = host?.save() }
        if playerControlledWorld { view?.isPaused = true; sound?.pause() }
    }
    @objc private func enteredForeground() {
        guard playerControlledWorld, !paused, !failed else { return }
        clearInput(); openWorld?.resetClock(); sound?.resume(); lastTime = CACurrentMediaTime(); view?.isPaused = false
    }
    /// Continue after Exit (HALLOW's library calls this when the player taps the game again).
    func resume() {
        guard paused, !failed else { return }
        freeSessionClosed = false
        if freeNeedsReload, freePlay { freeNeedsReload = false; startFree() }
        clearInput(); openWorld?.resetClock(); host?.revive(); paused = false; rulesEpoch = 0; lastTime = CACurrentMediaTime(); view?.isPaused = false
    }
    /// The Telegram account changed: this session must not go on.
    func stop() { clearInput(); sound?.stop(); failed = true; paused = true; view?.isPaused = true; hud = "this game session is closed" }
    private var dataFolder: URL? { shipped }
    /// Stop the rules side so its save files are complete, then hand control back (HALLOW syncs saves after this).
    func exit() {
        if inspectingSurface { clearInput(); paused = true; view?.isPaused = true; inspectionFinalStats = inspectionStats?.summary(drawable: lastSize); writeStatus(); onExit?(); return }
        freeNeedsReload = freeLoading
        freeSessionClosed = true
        clearInput(); sound?.stop()
        if saves != nil {
            if !paused, !failed { savedOnExit = host?.save() ?? false }
            paused = true; view?.isPaused = true; fire = false; jump = false; move = .zero
        } else {
            gameMode = false; paused = true; view?.isPaused = true
            if host != nil { host = nil; _ = jn_title_close() }
        }
        if freeLoading || failed || !freePlay { onExit?(); return }
        saveFree(toTelegram: true) { [self] saved in
            // A failed disk write keeps the live world paused and its error
            // visible. The player can retry Exit without losing this session.
            if saved { onExit?() }
        }
    }

    func attach(_ v: MTKView) {
        view = v; v.device = device; v.colorPixelFormat = .bgra8Unorm; v.depthStencilPixelFormat = .depth32Float; v.clearDepth = 1
        guard !failed else { return }
        v.clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 1); v.preferredFramesPerSecond = 120
        v.contentScaleFactor = UIScreen.main.nativeScale; v.isMultipleTouchEnabled = true; v.delegate = self
        if LaunchArgs.all.contains("-drive") { v.framebufferOnly = false }       // SALTLINE keeps screenshots of what the phone drew
        // Shown again after a visit to the library: the game is already set up, only the new view is connected.
        if attached { v.isPaused = paused; return }
        attached = true
        UIApplication.shared.isIdleTimerDisabled = true; UIDevice.current.isBatteryMonitoringEnabled = true
        heartbeat = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in self?.beat() }
        if LaunchArgs.all.contains("-bench") { for old in ["finished.json", "error.txt", "timeline.jsonl", "status.json"] { try? FileManager.default.removeItem(at: documents.appendingPathComponent(old)) } }
        let files = (try? FileManager.default.contentsOfDirectory(atPath: dataFolder?.path ?? "")) ?? []
        let made = ((try? FileManager.default.contentsOfDirectory(atPath: prepared.path)) ?? []).filter { $0.hasSuffix(".jsnw") && !files.contains($0) }      // levels prepared on this phone earlier
        available = (files + made).filter { $0.hasSuffix(".jsnw") }.map { String($0.dropLast(5)) }.sorted { ($0 == "bighall" ? 0 : 1, $0) < ($1 == "bighall" ? 0 : 1, $1) }
        available += files.filter { $0.hasSuffix(".stream") }.map { String($0.dropLast(7)) + "-streamed" }.sorted()     // levels split by regions.py (plan milestone 6)
        let own = (try? FileManager.default.contentsOfDirectory(atPath: dataFolder?.appendingPathComponent("games").path ?? "")) ?? []
        available += own.filter { $0.hasSuffix(".stream") }.map { String($0.dropLast(7)) + "-streamed" }.filter { !available.contains($0) }.sorted()   // games from scene_bake.py
        let placedGames = (try? FileManager.default.contentsOfDirectory(atPath: documents.appendingPathComponent("games").path)) ?? []
        available += placedGames.filter { $0.hasSuffix(".stream") && FileManager.default.fileExists(atPath: documents.appendingPathComponent("games/" + $0 + "/base.jsnw").path) }
            .map { String($0.dropLast(7)) + "-streamed" }.filter { !available.contains($0) }.sorted()         // levels copied onto the phone after the build (SALTLINE)
        let args = LaunchArgs.all
        if inspectingSurface {
            for name in ["inspection.json", "inspection.rgb"] { try? FileManager.default.removeItem(at: documents.appendingPathComponent(name)) }
            mark("surface-inspection-loading")
        }
        if inspectingSurface, !Set(args).isDisjoint(with: ["-telegram", "-ow", "-pg", "-bench", "-hallow2"]) {
            failed = true; fail("Surface inspection cannot run a title, test-world simulation or Telegram session."); writeStatus(); return
        }
        // -telegram: the level came down from Telegram before play (TelegramLink.preparePlay), whether or not the app carries a copy
        if args.contains("-telegram"), let i = args.firstIndex(of: "-pack"), i + 1 < args.count, args[i + 1].hasSuffix("-streamed"), !available.contains(args[i + 1]) { available.append(args[i + 1]) }
        if let i = args.firstIndex(of: "-pack"), i + 1 < args.count, available.contains(args[i + 1]) { available = [args[i + 1]] + available.filter { $0 != args[i + 1] } }
        if args.contains("-only"), let first = available.first { available = [first] }          // benchmark just the scene named by -pack
        makeThings()
        guard let first = available.first else {
            if inspectingSurface { failed = true; fail("Surface inspection input is missing."); writeStatus(); return }
            // Nothing prepared yet (the HALLOW case: only the game's files have arrived): God's Eye prepares the first level here, then the game starts.
            guard let c = content, FileManager.default.fileExists(atPath: c.appendingPathComponent("id1/pak0.pak").path) else { fail("no game files and no prepared scenes"); return }
            hud = "preparing the first level on this phone"; let device = self.device, folder = prepared
            DispatchQueue.global(qos: .userInitiated).async { [weak self] in
                do {
                    try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
                    try GodsEye.prepare(device: device, files: PakFiles(urls: ["pak0.pak", "pak1.pak"].map { c.appendingPathComponent("id1/" + $0) }), level: "start", to: folder.appendingPathComponent("start.jsnw"))
                    DispatchQueue.main.async { guard let g = self else { return }; g.available = ["start"]; if g.load("start") { g.startGame() } }
                } catch { DispatchQueue.main.async { self?.fail("the first level could not be prepared: \(error)") } }
            }
            return
        }
        if inspectingSurface {
            guard load(first), let shipped = shipped, let renderer = renderer, let surface = renderer.surface,
                  let poses = poses, let firstPose = poses.path.first,
                  poses.captureWidth == 320, poses.captureHeight == 180,
                  poses.poses.count > 0, poses.poses.count <= 6 else {
                failed = true; fail("Surface inspection requires a prepared surface and one to six 320x180 check views."); writeStatus(); return
            }
            camera = poses.camera(firstPose); freeLoading = true
            let eye = camera.eye, folder = documents, runID = inspectionRunID
            DispatchQueue.global(qos: .userInitiated).async { [weak self] in
              do {
                guard surface.loadAll(around: eye, timeout: 30) else {
                    throw PackError(description: "surface assets did not finish loading")
                }
                // Surface readiness is synchronized internally. Capture and
                // renderer counters stay on their owning drawing thread.
                DispatchQueue.main.async {
                  guard let self = self, !self.paused, !self.failed else { return }
                  do {
                var images = Data()
                for pose in poses.poses { images.append(contentsOf: try poses.capture(renderer, pose)) }
                try images.write(to: folder.appendingPathComponent("inspection.rgb"), options: .atomic)
                let receipt: [String: Any] = ["scope": "original-scene-inspection", "gameplay": false,
                    "runID": runID, "far": ViewCamera.farPlane,
                    "telegramDelivery": false, "titleRules": false, "width": 320, "height": 180,
                    "views": poses.poses.count, "baseSHA256": SHA256.hash(data: try Data(contentsOf: shipped.appendingPathComponent(Game.owGameName(args) + ".stream/base.jsnw"))).map { String(format: "%02x", $0) }.joined(),
                    "tiles": surface.loadedTileCount, "materials": surface.loadedMaterialCount,
                    "uniqueTextures": surface.uniqueMaterialTextureCount, "assetErrors": surface.assetLoadErrors]
                try JSONSerialization.data(withJSONObject: receipt, options: [.prettyPrinted, .sortedKeys]).write(to: folder.appendingPathComponent("inspection.json"), options: .atomic)
                    self.freePlay = true; self.freeStart = CACurrentMediaTime(); self.freeLoading = false
                    self.inspectionStats = RunStats(name: "surface inspection; no title simulation", scale: 1, cells: 0)
                    self.stage = "surface-inspection"; self.hud = "SCENE INSPECTION ONLY: left thumb moves, right thumb looks. GTA rules are not running."
                    self.writeStatus()
                  } catch { self.freeLoading = false; self.failed = true; self.fail("Surface inspection: \(error)"); self.writeStatus() }
                }
              } catch { DispatchQueue.main.async {
                    guard let self = self, !self.paused else { return }
                    self.freeLoading = false; self.failed = true; self.fail("Surface inspection: \(error)"); self.writeStatus()
              } }
            }
        } else if manualWorldControls {
            guard load(first), let ow = openWorld else { fail("interactive world requires its prepared rules and actors"); return }
            if renderer?.surface != nil {
                guard let poses = poses, !poses.path.isEmpty else { fail("interactive surface requires a starting pose"); return }
                startFree()
            } else if eyeAboveFloor < 256 { camera.eye.z += 64 - eyeAboveFloor; eyeAboveFloor = 64 }
            clearInput(); ow.resetClock(); owPlayStart = CACurrentMediaTime(); owLastSecond = owPlayStart
            let s = ow.stats()
            owMark = (shownTotal, lateTotal, gpuTotal, gpuFrames, RunStats.cpuSeconds(), owPlayStart, s.spawns, 0, pack?.regions?.fetchedBytes ?? 0)
            stage = "interactive-shared-world"; hud = "Shared test world: left thumb moves, right thumb aims; buttons control actions"
            NSLog("CELLS OW manual input ready pack=%@; shared test-world rules, not GTA gameplay", packName)
        } else if args.contains("-bench") {
            if let i = args.firstIndex(of: "-minutes"), i + 1 < args.count, let m = Double(args[i + 1]) { sustainedMinutes = m }
            benchmarking = true; queue = args.contains("-prepare-only") ? [] : available; hud = "benchmark starting"
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { [weak self] in self?.beginPack() }       // let the app finish launching first
        } else if args.contains("-drive") {      // after launch has finished: the level's first tiles are waited for, and iOS stops an app that hangs while launching
            if load(first) { DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) { [weak self] in self?.startDrive() } }
        }
        else if load(first) { hud = "scene \(packName)"; startGame() }
    }

    /// Once a second: say what the app is doing, and move the benchmark on even if the draw loop has stalled.
    private func beat() {
        if stats != nil, CACurrentMediaTime() >= stepEnd + 2 { nextStep() }
        writeStatus(); guard benchmarking || finished else { return }
        // One line per second, kept even if a later stage fails: enough to compute frames per second and GPU share from outside.
        liveLock.lock(); let g = live.suffix(120); liveLock.unlock()
        let gpuMs: Double = g.isEmpty ? 0 : Double(g.reduce(0, +)) / Double(g.count) * 1000
        let line = String(format: "{\"t\":%.3f,\"frame\":%lld,\"gpuMs\":%.4f,\"heat\":%lld,\"pack\":\"%@\",\"step\":\"%@\",\"stage\":\"%@\"}\n", Double(CACurrentMediaTime()), Int(frame),
                          gpuMs, Int(ProcessInfo.processInfo.thermalState.rawValue), packName, stats?.name ?? "", stage)
        let url = documents.appendingPathComponent("timeline.jsonl")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); h.closeFile() } else { try? line.write(to: url, atomically: true, encoding: .utf8) }
    }

    /// Leave a trace of where the benchmark is, so a stall can be located from outside.
    private func mark(_ s: String) { stage = s; writeStatus() }

    private func writeStatus() {
        guard benchmarking || finished || gameMode || manualWorldControls || inspectingSurface else { return }
        var s: [String: Any] = ["frame": frame, "gameMode": gameMode, "level": host?.level ?? "", "eye": [camera.eye.x, camera.eye.y, camera.eye.z], "stage": stage, "runsSaved": runs.count, "drawable": [lastSize.0, lastSize.1], "appState": UIApplication.shared.applicationState.rawValue, "pack": packName, "step": stats?.name ?? "",
                                "benchmarking": benchmarking, "finished": finished, "message": hud,
                                "regions": pack?.regions.map { ["here": $0.regionsHere, "bytesHere": $0.bytesHere, "fetched": $0.fetched, "fetchedBytes": $0.fetchedBytes,
                                                                "evicted": $0.evicted, "notYetHere": $0.notYetHere, "rejected": $0.rejected] } ?? [:]]
        if inspectingSurface {
            s["scope"] = "original-scene-inspection"; s["gameplay"] = false; s["titleRules"] = false; s["failed"] = failed; s["runID"] = inspectionRunID; s["paused"] = paused
            if let surface = renderer?.surface { s["surface"] = ["tiles": surface.loadedTileCount, "materials": surface.loadedMaterialCount,
                "uniqueTextures": surface.uniqueMaterialTextureCount, "assetErrors": surface.assetLoadErrors,
                "tilesDrawn": surface.lastTiles, "trianglesDrawn": surface.lastTriangles, "framesMissingTiles": surface.framesMissingTiles] }
            if let stats = inspectionStats { s["inspectionTiming"] = inspectionFinalStats ?? stats.summary(drawable: lastSize) }
        }
        if let d = try? JSONSerialization.data(withJSONObject: s) { try? d.write(to: documents.appendingPathComponent("status.json"), options: .atomic) }
    }

    private func fail(_ message: String) {
        hud = "ERROR " + message; print("CELLS ERROR \(message)")
        let url = documents.appendingPathComponent("error.txt"); let old = (try? String(contentsOf: url)) ?? ""
        try? (old + message + "\n").write(to: url, atomically: true, encoding: .utf8)
    }

    @discardableResult private func load(_ name: String) -> Bool {
        do {
            let own = prepared.appendingPathComponent(name + ".jsnw"), came = dataFolder?.appendingPathComponent(name + ".jsnw")
            let p: Pack
            if name.hasSuffix("-streamed"), let data = dataFolder { p = try openStreamed(String(name.dropLast(9)), data: data) }
            else { p = try Pack(url: came.map { FileManager.default.fileExists(atPath: $0.path) } == true ? came! : own) }
            var q = dataFolder.flatMap { try? EvalPoses(url: $0.appendingPathComponent((name.hasSuffix("-streamed") ? String(name.dropLast(9)) : name) + "-poses.json")) }
            if LaunchArgs.all.contains("-ow"), let f = owFolder { q = try? EvalPoses(url: f.appendingPathComponent("openworld-poses.json")) }
            let r = try CellRenderer(device: device, pack: p); r.boxSource = { [weak self] name in self?.gameFiles?.read(name).flatMap { GodsEye.boxData($0) } }; pack = p; poses = q; renderer = r; packName = name; camera = ViewCamera(eye: p.eye, yaw: 0, pitchUp: 0); view?.clearColor = p.background
            if let sh = p.surfaceHeader, let store = p.regions { r.surface = try SurfaceWorld(device: device, header: sh, store: store) }
            var drop: Float = 0; while drop < 256, p.isOpen(p.eye - SIMD3(0, 0, drop + 2)) { drop += 2 }; eyeAboveFloor = drop < 256 ? drop : 46
            if LaunchArgs.all.contains("-pg") { setupTestGame(p) } else { proving = nil }
            if LaunchArgs.all.contains("-ow") { setupOpenWorld(p) }
            return true
        } catch { fail("scene \(name): \(error)"); return false }
    }

    /// The test game (Experiments/ProvingGround): its rules run on the phone and its people, animals, cars and loose objects are drawn
    /// live over the stored views. -pg turns it on; -civilians, -soldiers (per team), -animals, -cars, -props set the crowd.
    private func setupTestGame(_ p: Pack) {
        let args = LaunchArgs.all
        func count(_ flag: String, _ fallback: Int) -> Int { if let i = args.firstIndex(of: flag), i + 1 < args.count, let v = Int(args[i + 1]) { return v }; return fallback }
        do {
            let g = try ProvingGround(pack: p, civilians: count("-civilians", 60), soldiersPerTeam: count("-soldiers", 8), animals: count("-animals", 15),
                                      cars: count("-cars", 3), props: count("-props", 40), seed: 7)
            if actors == nil, let url = dataFolder?.appendingPathComponent("actors.pga") { actors = try ActorRenderer(device: device, url: url) }
            // skins: the moving things as baked pictures (God's Eye), unless -live asks for their meshes drawn live
            if skins == nil, !args.contains("-live"), let url = dataFolder?.appendingPathComponent("skins.pgs"), FileManager.default.fileExists(atPath: url.path) {
                let sk = try SkinRenderer(device: device, url: url); skins = sk
                NSLog("CELLS TESTGAME skins loaded memoryMB=%.1f", Double(sk.memoryBytes) / 1_048_576)
            }
            proving = g; let s = g.stats()
            NSLog("CELLS TESTGAME ready people=%d animals=%d cars=%d props=%d", s.humans, s.animals, s.cars, s.props)
        } catch { proving = nil; NSLog("CELLS TESTGAME error %@", "\(error)"); fail("test game: \(error)") }
    }

    /// The Witcher-profile test: open-world rules, skins, particles and sound, all from the game's folder (Telegram when -telegram).
    private func setupOpenWorld(_ p: Pack) {
        guard let f = owFolder else { fail("open world: no folder"); return }
        do {
            let ow = try OpenWorld(pack: p, rules: f.appendingPathComponent("openworld.rules"), extras: f.appendingPathComponent("openworld-extras.json"))
            let sk = try SkinRenderer(device: device, url: f.appendingPathComponent("skins.pgs")); sk.sunDirection = ow.toSun
            let ar = try ActorRenderer(device: device, url: f.appendingPathComponent("actors.pga")); ar.sunDirection = ow.toSun
            openWorld = ow; skins = sk; actors = ar; particles = try ParticleRenderer(device: device); sound = OWSound(); shadows = ContactShadows(device: device)
            renderer?.lookahead = 5; ViewCamera.farPlane = 130_000
            if let d = try? Data(contentsOf: f.appendingPathComponent("openworld-poses.json")), let j = try JSONSerialization.jsonObject(with: d) as? [String: Any], let list = j["stretches"] as? [[String: Any]] {
                owStretches = list.map { (name: $0["name"] as? String ?? "", from: $0["from"] as? Int ?? 0, to: $0["to"] as? Int ?? 0) }
                owFootFrom = owStretches.first { $0.name == "dismount" }?.to ?? Int.max
                owModes = owStretches.map { (from: $0.from, to: $0.to, mode: Int32($0.name.hasPrefix("fly") ? 2 : ($0.name.contains("foot") || $0.name.contains("dialogue") || $0.name.contains("roam")) ? 1 : 0)) }
            }
            let s = ow.stats()
            NSLog("CELLS OW ready active=%d villagers=%d guards=%d bandits=%d wolves=%d deer=%d carts=%d skinsMB=%.1f fires=%lld chimneys=%lld sound=%@ %@",
                  s.active, s.villagers, s.guards, s.bandits, s.wolves, s.deer, s.carts, Double(sk.memoryBytes) / 1_048_576, Int64(ow.fires.count), Int64(ow.chimneys.count),
                  (sound?.running ?? false) ? "on" : "off", sound?.error ?? "")
        } catch { openWorld = nil; NSLog("CELLS OW error %@", "\(error)"); fail("open world: \(error)") }
    }

    /// One line a second of what the phone did (and every tenth second to the console), kept in Documents/ow-seconds.json.
    private func owSecond(now: Double, t: Double, elapsed: Double) {
        guard let ow = openWorld, let renderer = renderer else { return }
        owLastSecond = now
        liveLock.lock(); let shown = shownTotal, late = lateTotal, gpu = gpuTotal, gf = gpuFrames; let recent = liveShown.filter { $0 > now - 1.05 }; liveLock.unlock()
        var worst = 0.0; if recent.count > 1 { for k in 1..<recent.count { worst = max(worst, recent[k] - recent[k - 1]) } }
        let cpu = RunStats.cpuSeconds(); let st = ow.stats(); let atmo = Atmosphere.at(t)
        let frames = shown - owMark.shown, lateN = late - owMark.late, gpuMs = gf > owMark.gpuFrames ? (gpu - owMark.gpu) / Double(gf - owMark.gpuFrames) * 1000 : 0
        let cpuShare = (cpu - owMark.cpu) / max(now - owMark.wall, 0.001) / Double(ProcessInfo.processInfo.activeProcessorCount) * 100
        if GPUProbe.on { NSLog("%@", "CELLS PROBE mode=\(GPUProbe.name) gpuMs=\(String(format: "%.2f", gpuMs)) frames=\(frames)" as NSString) }
        let pose = Int(max(0, t) * 20); let stretch = playerControlledWorld ? "player-controlled" : owStretches.first { pose >= $0.from && pose < $0.to }?.name ?? "end"
        let store = renderer.pack.regions; let tg = TelegramLink.shared; let fetchedBytes = store?.fetchedBytes ?? 0
        let rec: [String: Any] = ["t": Int(t), "stretch": stretch, "fps": frames, "late": lateN, "worstMs": worst * 1000, "gpuMs": gpuMs, "gpuBusy": gpuMs * Double(frames) / 10, "cpu": cpuShare,
                                  "heat": ProcessInfo.processInfo.thermalState.rawValue, "memMB": appMemoryMB(), "thinFrames": owThin, "hours": atmo.hours, "weather": atmo.weather,
                                  "active": st.active, "villagers": st.villagers, "guards": st.guards, "bandits": st.bandits, "monsters": st.monsters, "wolves": st.wolves, "deer": st.deer, "dogs": st.dogs,
                                  "carts": st.carts, "burning": st.burning, "newThisSecond": st.spawns - owMark.spawns, "swings": st.swings, "bolts": st.bolts, "igni": st.igni, "aard": st.aard, "kills": st.kills,
                                  "rulesMs": st.meanStepMs, "rulesMaxMs": st.maxStepMs, "bossHealth": st.bossHealth, "bossAttacks": st.bossAttacks, "skins": skins?.lastDrawn ?? 0, "liveMeshes": actors?.lastDrawn ?? 0, "particles": particles?.lastDrawn ?? 0, "sounds": (sound?.played ?? 0) - owMark.sounds,
                                  "regionsHere": store?.regionsHere ?? 0, "cacheMB": Double(store?.bytesHere ?? 0) / 1_048_576, "fetched": store?.fetched ?? 0, "fetchedMBThisSecond": Double(fetchedBytes - owMark.fetchedBytes) / 1_048_576,
                                  "evicted": store?.evicted ?? 0, "notYetHere": store?.notYetHere ?? 0, "telegramDownloads": tg.downloads, "telegramWaitS": tg.downloadSeconds, "standInFrames": renderer.standInFrames]
        let mt = mainTimes; mainTimes = MainTimes(); let batch = ow.takeBatchStats(); let wd = Watchdog.shared.take()
        var rec2 = rec
        let mainRec: [String: Any] = ["maxMs": mt.total, "gapMs": mt.gap, "framesOver6ms": mt.slow, "advance": mt.advance, "particles": mt.particles, "sound": mt.sound, "prefetch": mt.prefetch,
                        "drawable": mt.drawable, "encode": mt.encode, "commit": mt.commit, "rulesBatchMaxMs": batch.maxMs, "rulesDroppedSteps": batch.dropped,
                        "watchdogGapMs": wd.gapMs, "mainHangMs": wd.mainHangMs, "hangInDraw": wd.inDraw]
        rec2["main"] = mainRec; rec2["elapsed"] = Int(elapsed); rec2["inputMode"] = playerControlledWorld ? "manual" : "recorded-benchmark"
        owSeconds.append(rec2)
        if Int(elapsed) % 10 == 0 || frames < 110 || worst > 0.05 || mt.gap > 50 || wd.mainHangMs > 50 {
            if elapsed >= owRouteSeconds, owRouteSeconds > 0 { NSLog("CELLS OW elapsed=%lld pass=%lld battery=%.2f", Int64(elapsed), Int64(elapsed / owRouteSeconds) + 1, UIDevice.current.batteryLevel) }
            NSLog("CELLS OW t=%lld %@ fps=%lld late=%lld worstMs=%.1f gpuMs=%.2f busy=%.0f%% cpu=%.0f%% heat=%lld memMB=%.0f thin=%lld | %02lld:%02lld %@ | active=%d new=%lld swings=%lld bolts=%lld igni=%lld aard=%lld kills=%lld burning=%d | skins=%lld live=%lld particles=%lld sounds=%lld | cacheMB=%.0f fetched=%lld evicted=%lld notYet=%lld tgWait=%.1f standIn=%lld",
                  Int64(t), stretch, Int64(frames), Int64(lateN), worst * 1000, gpuMs, gpuMs * Double(frames) / 10, cpuShare, Int64(ProcessInfo.processInfo.thermalState.rawValue), appMemoryMB(), Int64(owThin),
                  Int64(atmo.hours), Int64((atmo.hours - floor(atmo.hours)) * 60), atmo.weather, st.active, st.spawns - owMark.spawns, st.swings, st.bolts, st.igni, st.aard, st.kills, st.burning,
                  Int64(skins?.lastDrawn ?? 0), Int64(actors?.lastDrawn ?? 0), Int64(particles?.lastDrawn ?? 0), Int64((sound?.played ?? 0) - owMark.sounds),
                  Double(store?.bytesHere ?? 0) / 1_048_576, Int64(store?.fetched ?? 0), Int64(store?.evicted ?? 0), Int64(store?.notYetHere ?? 0), tg.downloadSeconds, Int64(renderer.standInFrames))
            NSLog("CELLS OW t=%lld main maxMs=%.1f gapMs=%.1f over6ms=%lld | advance=%.2f particles=%.2f sound=%.2f prefetch=%.2f drawable=%.2f encode=%.2f commit=%.2f | rulesBatchMaxMs=%.2f droppedSteps=%lld | watchdogGapMs=%.1f mainHangMs=%.1f hangIn=%@",
                  Int64(t), mt.total, mt.gap, Int64(mt.slow), mt.advance, mt.particles, mt.sound, mt.prefetch, mt.drawable, mt.encode, mt.commit, batch.maxMs, Int64(batch.dropped),
                  wd.gapMs, wd.mainHangMs, (wd.inDraw ? "draw" : "between-frames") as NSString)
            if let sf = renderer.surface {
                NSLog("CELLS SURFACE t=%lld tilesLoaded=%lld tilesDrawn=%lld triangles=%lld framesMissingTiles=%lld tileErrors=%lld drawn=%lldx%lld metalfx=%@ free=%@ eye=%.0f,%.0f,%.0f",
                      Int64(t), Int64(sf.loadedTileCount), Int64(sf.lastTiles), Int64(sf.lastTriangles), Int64(sf.framesMissingTiles), Int64(sf.tileLoadErrors),
                      Int64(lastSize.0), Int64(lastSize.1), ((upscaler?.active ?? false) ? "on" : "off") as NSString, (freePlay ? "yes" : "no") as NSString, camera.eye.x, camera.eye.y, camera.eye.z)
            }
        }
        if Int(elapsed) % 10 == 0 { let snapshot = owSeconds, url = documents.appendingPathComponent("ow-seconds.json")      // written off the main thread
            DispatchQueue.global(qos: .utility).async { if let d = try? JSONSerialization.data(withJSONObject: snapshot, options: []) { try? d.write(to: url) } } }
        owMark = (shown, late, gpu, gf, cpu, now, st.spawns, sound?.played ?? 0, fetchedBytes); owThin = 0; owFrames = 0
    }

    /// Plan milestone 6 on the phone: a level split into base.jsnw + region files (regions.py). The regions are copied from the
    /// app's own folder at a set link speed (-link MB/s, default 8), standing in for the Telegram download, into a cache of at
    /// most -cache-mb (default 1024). -cold empties the cache first, as on the first day.
    private func openStreamed(_ base: String, data: URL) throws -> Pack {
        let args = LaunchArgs.all, fromTelegram = args.contains("-telegram")
        // -telegram: the base file came down before play (TelegramLink.preparePlay) and every region comes from Telegram while playing
        let placed = documents.appendingPathComponent("games/" + base + ".stream")   // copied onto the phone after the app was built (SALTLINE)
        let own = FileManager.default.fileExists(atPath: placed.appendingPathComponent("base.jsnw").path) ? placed : data.appendingPathComponent("games/" + base + ".stream")       // a game from scene_bake.py, shipped in Data/games
        let source = fromTelegram ? TelegramLink.shared.playFolder.appendingPathComponent(base + ".stream")
                                  : FileManager.default.fileExists(atPath: own.path) ? own : data.appendingPathComponent(base + ".stream")
        let cache = documents.appendingPathComponent("streamed/" + base)
        func number(_ flag: String, _ fallback: Double) -> Double { if let i = args.firstIndex(of: flag), i + 1 < args.count, let v = Double(args[i + 1]) { return v }; return fallback }
        if args.contains("-cold") { try? FileManager.default.removeItem(at: cache) }
        let p = try Pack(url: source.appendingPathComponent("base.jsnw"), regionCache: cache)
        guard let store = p.regions else { throw PackError(description: "\(base).stream/base.jsnw is not a streamed level") }
        let link = number("-link", 8) * 1_048_576; store.budget = Int(number("-cache-mb", 1024) * 1_048_576)
        if args.contains("-ow") { store.parallel = args.contains("brutal-streamed") || args.contains("-game") ? 6 : 3 }
        if fromTelegram {
            // SALTLINE keeps its regions in a few packs (LevelPacks); other games one Telegram file a region
            let packed = LevelPacks.index(source.appendingPathComponent("packs.json"))
            if packed != nil { store.parallel = 4 }
            store.fetch = { name, file, done in
                if let e = packed?.regions[name] { LevelPacks.one(tg: TelegramLink.shared, game: base, name: name, entry: e, dest: file) { ok in done(ok) }; return }
                // straight into the cache, and TDLib's own copy deleted: the game takes the phone's storage once
                TelegramLink.shared.fetchInto(name: base + ".stream/regions/" + name + ".jsnr", dest: file) { ok in done(ok) }
            }
            return p
        }
        // -http URL: regions not on the phone come straight from that web folder (SALTLINE: the level's own branch on GitHub),
        // so a level larger than the Mac's free space needs only its small files placed on the phone
        if let i = args.firstIndex(of: "-http"), i + 1 < args.count, let root = URL(string: args[i + 1]) {
            store.parallel = 8
            store.fetch = { name, file, done in
                let local = source.appendingPathComponent("regions/" + name + ".jsnr")
                let size = (try? FileManager.default.attributesOfItem(atPath: local.path)[.size] as? NSNumber)?.intValue
                if let size = size, size == store.infos[name]?.bytes {
                    DispatchQueue.global(qos: .utility).async { do { try? FileManager.default.removeItem(at: file); try FileManager.default.copyItem(at: local, to: file); done(true) } catch { done(false) } }
                    return
                }
                URLSession.shared.downloadTask(with: root.appendingPathComponent("regions/" + name + ".jsnr")) { tmp, response, _ in
                    guard let tmp = tmp, (response as? HTTPURLResponse)?.statusCode == 200 else { done(false); return }
                    do { try? FileManager.default.removeItem(at: file); try FileManager.default.moveItem(at: tmp, to: file); done(true) } catch { done(false) }
                }.resume()
            }
            return p
        }
        store.fetch = { name, file, done in
            DispatchQueue.global(qos: .utility).async {
                do {
                    let d = try Data(contentsOf: source.appendingPathComponent("regions/" + name + ".jsnr"))
                    Thread.sleep(forTimeInterval: Double(d.count) / link)
                    try d.write(to: file, options: .atomic); done(true)
                } catch { done(false) }
            }
        }
        return p
    }

    /// Double-tap: switch between the real game and free walking through the other scenes.
    func nextScene() {
        guard !benchmarking, !freePlay, !manualWorldControls, !available.isEmpty else { return }
        if gameMode { gameMode = false; renderer?.lights = []; renderer?.moverPlaces = nil; renderer?.boxes = []; frameThings = []; playScale = 0.7; if load(available[0]) { hud = "scene \(packName): free walk" }; return }
        let i = (available.firstIndex(of: packName) ?? -1) + 1
        if i >= available.count { startGame(); if gameMode { return } }
        if load(available[i % available.count]) { hud = "scene \(packName): free walk" }
    }

    /// God's Eye on the phone: a level with no stored views is prepared here from the game's files, in the background, while the game goes on.
    private func prepareLevel(_ level: String) {
        guard preparing == nil, !prepareFailed.contains(level), let data = content else { return }
        preparing = level; prepareNote = "preparing stored views on this phone"; let device = self.device, folder = prepared, documents = self.documents
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            do {
                try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
                let files = try PakFiles(urls: ["pak0.pak", "pak1.pak"].map { data.appendingPathComponent("id1/" + $0) })
                let report = try GodsEye.prepare(device: device, files: files, level: level, to: folder.appendingPathComponent(level + ".jsnw")) { i, n in
                    DispatchQueue.main.async { self?.prepareNote = "preparing stored views on this phone: \(i) of \(n)" }
                }
                if let d = try? JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("prepared-\(level).json")) }
                DispatchQueue.main.async { self?.available.append(level); self?.preparing = nil; self?.prepareNote = "" }
            } catch {
                DispatchQueue.main.async { self?.prepareFailed.insert(level); self?.preparing = nil; self?.prepareNote = "this level could not be prepared: \(error)" }
            }
        }
    }

    /// The renderer for moving things (gun, monsters, flames), read from the game's own files.
    private func makeThings() {
        guard thingRenderer == nil, let data = content else { return }
        // the open-world tests carry no Quake files (id1/pak0.pak); their moving things come from the game's own folder
        guard FileManager.default.fileExists(atPath: data.appendingPathComponent("id1/pak0.pak").path) else { NSLog("CELLS no id1/pak0.pak here: the Quake test's moving things are off"); return }
        do {
            let files = try PakFiles(urls: ["pak0.pak", "pak1.pak"].map { data.appendingPathComponent("id1/" + $0) }); gameFiles = files
            let t = try ThingRenderer(device: device, files: files, normals: modelDirections); thingRenderer = t
            benchModels = ["soldier", "dog", "ogre", "knight", "demon1", "zombie", "wizard", "hknight", "enforcer", "shambler"].map { "progs/\($0).mdl" }.filter { t.model($0) != nil }
        } catch { fail("moving things: \(error)") }
    }

    /// Start (or return to) the real game: rules from the open engine, picture from stored views.
    private func startGame() {
        guard let data = content, FileManager.default.fileExists(atPath: data.appendingPathComponent("id1/pak0.pak").path) else { return }
        let home = content == shipped ? documents.appendingPathComponent("game") : data          // files that came inside the app are copied once; files HALLOW downloaded are used in place
        if !FileManager.default.fileExists(atPath: home.appendingPathComponent("id1/pak0.pak").path) {
            try? FileManager.default.createDirectory(at: home, withIntermediateDirectories: true); try? FileManager.default.copyItem(at: data.appendingPathComponent("id1"), to: home.appendingPathComponent("id1"))
        }
        if host == nil { host = RulesHost(pak: home.appendingPathComponent("id1/pak0.pak"), saves: saves ?? documents.appendingPathComponent("saves"), resume: saves != nil) }
        guard host != nil else {
            let pak = home.appendingPathComponent("id1/pak0.pak").path; let size = ((try? FileManager.default.attributesOfItem(atPath: pak))?[.size] as? Int) ?? -1
            fail("the game rules did not start: \(jn_title_error().map { String(cString: $0) } ?? "no message"); game file bytes \(size); free memory \(os_proc_available_memory() >> 20) MB")
            failed = true; return
        }
        gameMode = true; if available.contains("start") { load("start") }
        playScale = 0.5        // this level's stored views are far coarser than the screen: half resolution loses nothing
    }

    /// A level with no stored views yet: show the game's own small picture so the game stays playable everywhere.
    private func drawEnginePicture(_ enc: MTLRenderCommandEncoder, format: MTLPixelFormat) {
        if enginePipeline == nil {
            let source = """
            #include <metal_stdlib>
            using namespace metal;
            struct P { float4 position [[position]]; float2 uv; };
            vertex P ev(uint vid [[vertex_id]]) { P o; float2 p = float2(float((vid << 1) & 2), float(vid & 2)); o.position = float4(p * 2.0 - 1.0, 0.0, 1.0); o.uv = float2(p.x, 1.0 - p.y); return o; }
            fragment float4 ef(P in [[stage_in]], texture2d<float> t [[texture(0)]], sampler s [[sampler(0)]]) { return float4(t.sample(s, in.uv).rgb, 1.0); }
            """
            guard let lib = try? device.makeLibrary(source: source, options: nil) else { return }
            let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: "ev"); d.fragmentFunction = lib.makeFunction(name: "ef")
            d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float; enginePipeline = try? device.makeRenderPipelineState(descriptor: d)
            engineTexture = device.makeTexture(descriptor: MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .b5g6r5Unorm, width: 320, height: 200, mipmapped: false))
        }
        guard let pipeline = enginePipeline, let texture = engineTexture, let sampler = renderer?.sampler, let pixels = jn_title_pixels() else { return }
        texture.replace(region: MTLRegionMake2D(0, 0, 320, 200), mipmapLevel: 0, withBytes: pixels, bytesPerRow: 640)
        enc.setRenderPipelineState(pipeline); enc.setFragmentTexture(texture, index: 0); enc.setFragmentSamplerState(sampler, index: 0); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
    }

    private func stepGame(_ now: Double) {
        guard let h = host else { return }
        let rate = Double(RulesHost.rate)
        if rulesEpoch == 0 || Int((now - rulesEpoch) * rate) + 1 - rulesDone > 3 { rulesEpoch = now; rulesDone = 0 }     // after a pause the missed time is not replayed
        var ran = 0
        while rulesDone < Int((now - rulesEpoch) * rate) + 1, ran < 2 {
            let buttons: UInt16 = (fire ? 1 << 13 : 0) | (jump ? 1 : 0)
            guard h.step(buttons: buttons, moveX: move.x, moveY: -move.y, now: now) else { fail("the game rules stopped: \(h.error)"); gameMode = false; failed = true; frameThings = []; return }
            rulesDone += 1; ran += 1
        }
        if !h.level.isEmpty, h.level != packName { if available.contains(h.level) { load(h.level) } else { prepareLevel(h.level) } }
        // The picture between two rule steps: positions blended, look direction as it is right now.
        let s = h.state, p = h.previous; let a = Float(min(1, max(0, (now - h.stepMark) * rate)))
        let jumped = simd_length(s.eye - p.eye) > 64; let eye = jumped ? s.eye : p.eye + (s.eye - p.eye) * a
        let pitch = max(-70, min(80, h.look.x)) + (s.viewAngles.x - s.look.x), yaw = h.look.y + wrapDegrees(s.viewAngles.y - s.look.y)      // plus the engine's view kick
        camera = ViewCamera(eye: eye, yaw: yaw * .pi / 180, pitchUp: -pitch * .pi / 180, roll: s.viewAngles.z * .pi / 180)
        renderer?.lights = s.lights; let tint = tintPair(s.tints); renderer?.tintMul = tint.0; renderer?.tintAdd = tint.1
        // Doors and lifts glide between two rule steps like everything else.
        var places = s.movers
        for (piece, to) in s.movers { if let from = p.movers[piece], simd_length(to - from) <= 64 { places[piece] = from + (to - from) * a } }
        renderer?.moverPlaces = places; renderer?.boxes = s.boxes
        var list: [Thing] = []; list.reserveCapacity(s.things.count + 1)
        for var t in s.things {
            var best: Thing?; var nearest: Float = 64
            for q in p.things where q.model == t.model { let d = simd_length(q.origin - t.origin); if d < nearest { nearest = d; best = q } }
            if let q = best {
                t.origin = q.origin + (t.origin - q.origin) * a
                t.angles = q.angles + SIMD3(wrapDegrees(t.angles.x - q.angles.x), wrapDegrees(t.angles.y - q.angles.y), wrapDegrees(t.angles.z - q.angles.z)) * a
            }
            list.append(t)
        }
        if var g = s.gun { g.origin = eye + (g.origin - s.eye); g.angles.x -= pitch - s.viewAngles.x; g.angles.y += wrapDegrees(yaw - s.viewAngles.y); list.append(g) }
        frameThings = list; rulesTime = s.time
    }

    /// Benchmark of the next scene in the queue: check views first, then timed runs along the recorded path.
    private func beginPack() {
        stats = nil; following = false; mark("scene-loading")
        while let name = queue.first, !load(name) || (poses?.path.count ?? 0) < 2 { queue.removeFirst() }      // scenes without a camera path cannot be timed: skip them
        guard let name = queue.first, let renderer = renderer, let poses = poses, let v = view else { finish(); return }
        info = ["pack": name, "device": machine(), "system": UIDevice.current.systemVersion, "nativePixels": [Int(native.width), Int(native.height)],
                "maximumFramesPerSecond": UIScreen.main.maximumFramesPerSecond, "lowPowerMode": ProcessInfo.processInfo.isLowPowerModeEnabled,
                "batteryStart": UIDevice.current.batteryLevel, "cellsInPackage": renderer.pack.cells.count, "triangles": renderer.pack.triangles]
        if openWorld != nil {                                 // the Witcher-profile ride: one judged run along the whole route, cold
            runs = []; v.contentScaleFactor = UIScreen.main.nativeScale
            NSLog("CELLS PHONE device=%@ system=%@ lowPowerMode=%@ maxFPS=%lld battery=%.2f heat=%lld", machine(), UIDevice.current.systemVersion, ProcessInfo.processInfo.isLowPowerModeEnabled ? "on" : "off",
                  UIScreen.main.maximumFramesPerSecond, UIDevice.current.batteryLevel, ProcessInfo.processInfo.thermalState.rawValue)
            owRouteSeconds = Double(poses.path.count - 1) / 20
            if LaunchArgs.all.contains("-free") { startFree(); return }
            var soak = 0.0; if let i = LaunchArgs.all.firstIndex(of: "-soak-minutes"), i + 1 < LaunchArgs.all.count, let m = Double(LaunchArgs.all[i + 1]) { soak = m * 60 }
            steps = [BenchStep(name: soak > 0 ? "witcher-profile soak" : "witcher-profile ride", seconds: soak > 0 ? soak : owRouteSeconds, scale: 1, cells: 6)]
            if soak > 0 { NSLog("CELLS OW soak minutes=%.0f route=%.1f s passes=%.1f", soak / 60, owRouteSeconds, soak / owRouteSeconds) }
            owMark = (shownTotal, lateTotal, gpuTotal, gpuFrames, RunStats.cpuSeconds(), CACurrentMediaTime(), 0, 0, 0)
            save(); nextStep(); owLastSecond = CACurrentMediaTime(); return
        }
        mark("check-views"); let t0 = CACurrentMediaTime(); var capture = Data()
        do {
            for p in poses.poses { capture.append(contentsOf: try poses.capture(renderer, p)) }
            try capture.write(to: documents.appendingPathComponent("capture-\(name).rgb")); info["captureViews"] = poses.poses.count; info["captureSeconds"] = CACurrentMediaTime() - t0
        } catch { info["captureError"] = "\(error)"; fail("check views of \(name): \(error)") }
        runs = []; v.contentScaleFactor = UIScreen.main.nativeScale
        var off: [String: Any] = [:]                          // the same frames timed off screen, as a cross-check of the on-screen numbers
        for (label, w, h, things) in [("native", Int(native.width), Int(native.height), 0), ("half", Int(native.width) / 2, Int(native.height) / 2, 0), ("native300things", Int(native.width), Int(native.height), 300), ("half300things", Int(native.width) / 2, Int(native.height) / 2, 300)] {
            var t: [Double] = []
            for pass in 0..<2 {
                for i in stride(from: 0, to: min(poses.path.count, 240), by: 2) {
                    if things > 0, let tr = thingRenderer { let list = stressThings(at: i, count: things, now: Double(i) / 20); renderer.overlay = { enc, vp, format in tr.encode(enc, vp: vp, things: list, time: 0, format: format) } } else { renderer.overlay = nil }
                    if let x = try? renderer.timeFrame(camera: poses.camera(poses.path[i]), width: w, height: h, verticalFOVDegrees: 60), pass == 1 { t.append(x) }
                }
            }
            renderer.overlay = nil
            t.sort(); if !t.isEmpty { off[label + "MsMean"] = t.reduce(0, +) / Double(t.count) * 1000; off[label + "MsP95"] = t[t.count * 95 / 100] * 1000 }
        }
        info["offscreenGpu"] = off
        NSLog("CELLS PHONE device=%@ system=%@ lowPowerMode=%@ maxFPS=%lld battery=%.2f heat=%lld", machine(), UIDevice.current.systemVersion, ProcessInfo.processInfo.isLowPowerModeEnabled ? "on" : "off",
              UIScreen.main.maximumFramesPerSecond, UIDevice.current.batteryLevel, ProcessInfo.processInfo.thermalState.rawValue)
        NSLog("CELLS OFFSCREEN pack=%@ %@", name, off.keys.sorted().map { String(format: "%@=%.3f", $0, (off[$0] as? Double) ?? 0) }.joined(separator: " "))
        steps = [BenchStep(name: "warm-up (not judged)", seconds: 15, scale: 1, cells: 6), BenchStep(name: "native-6cells", seconds: 20, scale: 1, cells: 6), BenchStep(name: "half-6cells", seconds: 20, scale: 0.5, cells: 6),
                 BenchStep(name: "native-fast-4x", seconds: 20, scale: 1, cells: 6, pathRate: 80)]
        let stress = thingRenderer != nil && !benchModels.isEmpty && !LaunchArgs.all.contains("-pg")     // the test game brings its own moving things
        if stress { steps += [BenchStep(name: "native-300things", seconds: 20, scale: 1, cells: 6, things: 300), BenchStep(name: "half-300things", seconds: 20, scale: 0.5, cells: 6, things: 300)] }
        steps.append(BenchStep(name: "native-6cells-again", seconds: 20, scale: 1, cells: 6))
        // -sustain-half: the long run at half resolution per side, the setting the 20% target is measured at
        let half = LaunchArgs.all.contains("-sustain-half"), label = half ? "half" : "native"
        if done.isEmpty && sustainedMinutes > 0 { steps.append(BenchStep(name: stress ? "sustained-\(label)-6cells-300things" : "sustained-\(label)-6cells", seconds: sustainedMinutes * 60, scale: half ? 0.5 : 1, cells: 6, things: stress ? 300 : 0)) }
        save(); nextStep()
    }

    /// SALTLINE: drive the level's route in a car (Drive.swift). The level's light is its own (surface light); the car, its
    /// shadow and the far world's backdrop are drawn live over it.
    private func startDrive() {
        // -screen-scale S: the frame shown at S of the screen's own resolution (the display scales it up for free); MetalFX and the
        // camera pass then work on S*S of the pixels
        playScale = 1                                       // the screen's full resolution (graphics first)
        if let k = LaunchArgs.all.firstIndex(of: "-screen-scale"), k + 1 < LaunchArgs.all.count, let v = Double(LaunchArgs.all[k + 1]), v >= 0.4, v <= 1 { playScale = CGFloat(v) }
        guard let renderer = renderer, let surface = renderer.surface else { fail("SALTLINE needs a surface-light level: -pack NAME-streamed"); return }
        let base = packName.hasSuffix("-streamed") ? String(packName.dropLast(9)) : packName
        guard let data = shipped else { fail("SALTLINE: no Data folder"); return }
        let placed = documents.appendingPathComponent("games/" + base + ".stream"), own = data.appendingPathComponent("games/" + base + ".stream")
        let local = FileManager.default.fileExists(atPath: placed.appendingPathComponent("base.jsnw").path) ? placed : FileManager.default.fileExists(atPath: own.path) ? own : data.appendingPathComponent(base + ".stream")
        // -telegram: the route, the backdrop and the car came down from Telegram with the level (TelegramLink.preparePlay)
        let folder = LaunchArgs.all.contains("-telegram") ? TelegramLink.shared.playFolder.appendingPathComponent(base + ".stream") : local
        do {
            let d = try DriveMode(folder: folder, device: device, auto: LaunchArgs.all.contains("-autodrive"))
            drive = d; driving = true; ViewCamera.farPlane = 400_000; renderer.lookahead = 4
            if LaunchArgs.all.contains("-playback") { Playback.shared = Playback(device: device, levelFolder: folder, documents: documents) }      // the cloud's own views where there are any (Playback.swift)
            Alive.shared = Alive(device: device, folder: folder, daylight: d.renderer.skyMap.z > 2.5, quiet: d.sound == nil)      // the place's own life: sound, wind, clouds, surf, leaves (Alive.swift; -no-alive)
            surface.skyTexture = d.renderer.sky; surface.skyMap = SIMD4(d.renderer.skyMap.x, d.renderer.skyMap.y, d.renderer.skyMap.z, 1); surface.wetness = 0.85; surface.glowLevel = 1.6
            if d.renderer.skyMap.z > 2.5 { surface.glowLevel = 0.15; surface.wetness = 0.8; d.renderer.beam = 0 }        // daylight: lamps off, no headlight pool, the road drying
            var cam = camera; d.advance(dt: 0.001, surface: nil, camera: &cam, pad: nil); camera = cam
            surface.reach = 120 * 39.37; surface.loadAll(around: camera.eye, timeout: 6)      // just around the start: the rest streams in while driving
            var far: Float = 350; if let k = LaunchArgs.all.lastIndex(of: "-reach"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]), v > 50 { far = v }
            surface.reach = far * 39.37                 // the stretch ahead (450 m; -reach M): beyond it the haze has met the backdrop
            var plants: Float = 110; if let k = LaunchArgs.all.lastIndex(of: "-plant-reach"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]) { plants = v }
            surface.smallPlantReach = plants > 0 ? plants * 39.37 : .infinity      // grass, ferns, low shrubs drawn to 90 m (0: everywhere)
            var stones: Float = 90                         // roadside rocks, and the small stones on the gravel shoulder
            if let k = LaunchArgs.all.lastIndex(of: "-stone-reach"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]) { stones = v }
            surface.stoneReach = stones > 0 ? stones * 39.37 : .infinity           // stones and pebbles drawn to 110 m
            for k in ["drive-status.json", "error.txt"] { try? FileManager.default.removeItem(at: documents.appendingPathComponent(k)) }
            if let old = try? FileManager.default.contentsOfDirectory(atPath: documents.path) { for f in old where f.hasPrefix("drive-shot-") { try? FileManager.default.removeItem(at: documents.appendingPathComponent(f)) } }
            hud = debugText ? "SALTLINE" : ""
            driveHUD.setRoute(d.route.points.map { SIMD2($0.x, $0.y) })
            NSLog("CELLS DRIVE start level=%@ route=%lld tiles=%lld auto=%@", base, Int64(d.route.points.count), Int64(surface.loadedTileCount), d.auto ? "yes" : "no")
        } catch { fail("SALTLINE: \(error)") }
    }

    /// GAS / BRAKE (SALTLINE).
    func pedal(_ name: String, _ held: Bool) {
        guard let d = drive else { return }
        switch name { case "GAS": d.gas = held; case "BRAKE": d.brakePedal = held; case "LEFT": d.leftHeld = held; case "RIGHT": d.rightHeld = held; default: break }
    }

    /// The frame with the driver's instruments drawn over it (Documents/hud-shot.jpg): the picture comes from the GPU, the
    /// instruments are drawn again by the same SwiftUI view at the screen's size, inside the screen's safe edges.
    @MainActor private func keepHUDShot(over picture: UIImage) {
        guard let w = view?.window else { return }
        let size = w.bounds.size, edge = w.safeAreaInsets
        let overlay = DriveHUDView(model: driveHUD, game: self).padding(EdgeInsets(top: edge.top, leading: edge.left, bottom: edge.bottom, trailing: edge.right)).frame(width: size.width, height: size.height)
        let renderer = ImageRenderer(content: overlay); renderer.scale = w.screen.scale; renderer.isOpaque = false
        guard let hud = renderer.uiImage else { return }
        let format = UIGraphicsImageRendererFormat(); format.scale = w.screen.scale; format.opaque = true
        let whole = CGRect(origin: .zero, size: size)
        let out = UIGraphicsImageRenderer(size: size, format: format).image { _ in picture.draw(in: whole); hud.draw(in: whole) }
        try? out.jpegData(compressionQuality: 0.9)?.write(to: documents.appendingPathComponent("hud-shot.jpg"), options: .atomic)
    }

    /// A screenshot of the frame just drawn, as the phone showed it, into Documents (PNG).
    private func keepShot(_ cb: MTLCommandBuffer, _ t: MTLTexture, name: String) {
        let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: t.pixelFormat, width: t.width, height: t.height, mipmapped: false); d.storageMode = .shared; d.usage = .shaderRead
        guard let copy = device.makeTexture(descriptor: d), let blit = cb.makeBlitCommandEncoder() else { return }
        blit.copy(from: t, sourceSlice: 0, sourceLevel: 0, sourceOrigin: MTLOrigin(x: 0, y: 0, z: 0), sourceSize: MTLSize(width: t.width, height: t.height, depth: 1), to: copy, destinationSlice: 0, destinationLevel: 0, destinationOrigin: MTLOrigin(x: 0, y: 0, z: 0))
        blit.endEncoding()
        let url = documents.appendingPathComponent(name)
        cb.addCompletedHandler { _ in
            let w = copy.width, h = copy.height; var bytes = [UInt8](repeating: 0, count: w * h * 4)
            copy.getBytes(&bytes, bytesPerRow: w * 4, from: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0)
            let info = CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)
            guard let provider = CGDataProvider(data: Data(bytes) as CFData),
                  let img = CGImage(width: w, height: h, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: w * 4, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: info, provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent),
                  let png = UIImage(cgImage: img).pngData() else { return }
            try? png.write(to: url, options: .atomic); NSLog("CELLS DRIVE screenshot %@ %lldx%lld", name, Int64(w), Int64(h))
            // one of them also with the instruments over it, as the player sees the screen
            if name == "drive-shot-3.png" { let picture = UIImage(cgImage: img); Task { @MainActor [weak self] in self?.keepHUDShot(over: picture) } }
        }
    }

    /// Free play: from the route's start (or the newest save, on this phone or in Telegram), walking anywhere the level's
    /// tiles have arrived. The judged ride is not run.
    private func startFree() {
        guard let poses = poses, let first = poses.path.first else { return }
        stats = nil; following = false; freePlay = true; freeStart = CACurrentMediaTime(); camera = poses.camera(first); camera.pitchUp = 0
        freeLoading = true; freeSessionClosed = false
        owMark = (shownTotal, lateTotal, gpuTotal, gpuFrames, RunStats.cpuSeconds(), CACurrentMediaTime(), 0, 0, 0); owLastSecond = CACurrentMediaTime()
        renderer?.surface?.loadAll(around: camera.eye, timeout: 15)
        let game = Game.owGameName(LaunchArgs.all)
        SaveStore.newest(game) { [weak self] result in
            guard let self = self else { return }
            guard !self.freeSessionClosed, !self.failed else { self.freeLoading = false; return }
            switch result {
            case .failure(let error): self.freeLoading = false; self.fail("Save restore: \(error)")
            case .success(nil): self.freeLoading = false; self.freeStart = CACurrentMediaTime(); self.openWorld?.resetClock()
            case .success(.some(let s)):
                let finish: (Result<Void, PackError>) -> Void = { [self] restored in
                    self.freeLoading = false
                    guard !self.freeSessionClosed, !self.failed else { return }
                    if case .failure(let error) = restored { self.fail("World restore: \(error)"); return }
                    self.camera.eye = SIMD3(s.eye[0], s.eye[1], s.eye[2]); self.camera.yaw = s.yaw; self.camera.pitchUp = s.pitch
                    self.freeStart = CACurrentMediaTime() - s.playSeconds * 3; self.freeVz = s.verticalVelocity ?? 0; self.freeOnGround = s.onGround ?? false
                    self.freeSafe = s.safeEye.map { SIMD3($0[0], $0[1], $0[2]) }; self.clearInput()
                    self.worldMarks = (s.marks ?? []).map { (place: SIMD4($0[0], $0[1], $0[2], $0[3]), strength: $0[4]) }
                    self.renderer?.surface?.loadAll(around: self.camera.eye, timeout: 15); self.openWorld?.resetClock()
                    NSLog("CELLS FREE save restored game=%@ state=%@ playSeconds=%.0f", game, s.worldState == nil ? "legacy camera only" : "shared-world checkpoint", s.playSeconds)
                }
                if let data = s.worldState {
                    guard let ow = self.openWorld else { finish(.failure(PackError(description: "save requires missing world runtime"))); return }
                    ow.restoreCheckpoint(data, completion: finish)
                } else { finish(.success(())) }
            }
        }
        NSLog("CELLS FREE start game=%@ surface=%@ tiles=%lld controller=%@", game, (renderer?.surface != nil ? "yes" : "no") as NSString, Int64(renderer?.surface?.loadedTileCount ?? 0), (GamePad.poll() != nil ? "yes" : "no") as NSString)
    }

    private func saveFree(toTelegram: Bool, completion: @escaping (Bool) -> Void = { _ in }) {
        guard freePlay, !inspectingSurface, !freeLoading, !failed else { completion(false); return }
        freeSaveCallbacks.append(completion); freeSaveTelegram = freeSaveTelegram || toTelegram
        guard !freeSaving else { return } // Exit joins an autosave already at its frozen state boundary
        freeSaving = true; let began = CACurrentMediaTime()
        var s = SaveGame(game: Game.owGameName(LaunchArgs.all), eye: [camera.eye.x, camera.eye.y, camera.eye.z], yaw: camera.yaw, pitch: camera.pitchUp,
                         playSeconds: (CACurrentMediaTime() - freeStart) / 3, savedAt: Date().timeIntervalSince1970,
                         marks: worldMarks.map { [$0.place.x, $0.place.y, $0.place.z, $0.place.w, $0.strength] },
                         verticalVelocity: freeVz, onGround: freeOnGround, safeEye: freeSafe.map { [$0.x, $0.y, $0.z] })
        let finish: (Result<Data?, PackError>) -> Void = { [self] result in
            var saved = false
            do {
                guard !failed else { throw PackError(description: "save cancelled: game/account session closed") }
                if let data = try result.get() { s.revision = 1; s.worldState = data; s.worldSHA256 = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined() }
                try SaveStore.write(s, toTelegram: freeSaveTelegram && TelegramLink.shared.step == .ready)
                saved = true
                NSLog("CELLS FREE save local confirmed game=%@ worldBytes=%lld", s.game, Int64(s.worldState?.count ?? 0))
            } catch { hud = "Save failed: \(error)"; NSLog("CELLS FREE save failed %@", "\(error)") }
            freeStart += CACurrentMediaTime() - began; freeSaving = false; freeSaveTelegram = false
            let callbacks = freeSaveCallbacks; freeSaveCallbacks = []; callbacks.forEach { $0(saved) }
        }
        if let ow = openWorld { ow.checkpoint { finish($0.map { Optional($0) }) } }
        else { finish(.success(nil)) }
    }

    /// Walking in a surface-light level: the level's own triangles stop the player (knee, waist and chest height), floors carry
    /// them (steps up to 0.45 m), gravity and jumps; nothing moves until the tiles around the player have arrived.
    private func freeWalk(_ dt: Float) {
        guard let s = renderer?.surface else { walk(dt); return }
        let eyeH: Float = 64; var feet = camera.eye - SIMD3(0, 0, eyeH)
        guard s.ready(at: feet) else { freeVz = 0; return }
        let f = SIMD3<Float>(cos(camera.yaw), sin(camera.yaw), 0), r = SIMD3<Float>(sin(camera.yaw), -cos(camera.yaw), 0)
        let stick = simd_length(move) > 1 ? simd_normalize(move) : move
        let speed: Float = (freeSprint ? 7.0 : 4.2) * 39.37 * dt; let want = (f * stick.y + r * stick.x) * speed
        func clear(_ from: SIMD3<Float>, _ delta: SIMD3<Float>) -> Bool {
            let l = simd_length(delta); if l < 0.001 { return true }; let d = delta / l
            for h: Float in [22, 40, 58] where s.cast(from + SIMD3(0, 0, h), d, maxT: l + 14) != nil { return false }
            return true
        }
        for c in [want, SIMD3(want.x, 0, 0), SIMD3(0, want.y, 0)] where simd_length(c) > 0.001 && clear(feet, c) {
            let next = feet + c
            if s.cast(next + SIMD3(0, 0, 18), SIMD3(0, 0, -1), maxT: 4000) == nil { continue }      // nothing below: the level's edge
            feet.x = next.x; feet.y = next.y; break
        }
        let probe = feet + SIMD3(0, 0, 18); let floor = s.cast(probe, SIMD3(0, 0, -1), maxT: 4000).map { probe.z - $0 }
        if freeJump, freeOnGround { freeVz = 170; freeOnGround = false }; freeJump = false
        freeVz = max(freeVz - 386 * dt, -2000); feet.z += freeVz * dt
        if let fz = floor, feet.z <= fz { feet.z = fz; freeVz = 0; freeOnGround = true; freeSafe = feet } else { freeOnGround = false }
        if floor == nil, freeVz < -1500, let safe = freeSafe { feet = safe; freeVz = 0 }           // fell out of the level: back to the last floor
        camera.eye = feet + SIMD3(0, 0, eyeH)
    }

    private func nextStep() {
        mark("step-end")
        if let s = stats, view != nil { var r = s.summary(drawable: lastSize); r["things"] = benchThings; r["thingsDrawn"] = benchThings > 0 ? thingRenderer?.lastDrawn ?? 0 : 0; r["thingTriangles"] = benchThings > 0 ? thingRenderer?.lastTriangles ?? 0 : 0; r["pathPosesPerSecond"] = pathRate; mark("summary-made"); runs.append(r); info["batteryEnd"] = UIDevice.current.batteryLevel; save(); mark("run-saved"); reportRun(r) }
        guard !steps.isEmpty, let v = view else { stats = nil; following = false; benchThings = 0; pathRate = 20; done.append(queue.removeFirst()); beginPack(); return }
        let step = steps.removeFirst(); v.contentScaleFactor = UIScreen.main.nativeScale * CGFloat(step.scale); renderer?.cellCount = step.cells; benchThings = step.things; pathRate = step.pathRate
        stats = RunStats(name: step.name, scale: step.scale, cells: step.cells); following = true; pathStart = CACurrentMediaTime(); stepEnd = pathStart + step.seconds
        mark("step-running \(step.name)")
    }

    private func finish() {
        if benchmarking, !benchPrepared, !LaunchArgs.all.contains("-skip-prepare"), let data = dataFolder {
            benchPrepared = true; stats = nil; following = false; benchThings = 0; frameThings = []; hud = "benchmark: preparing two levels on this phone"; mark("prepare-on-phone")
            let device = self.device, documents = self.documents, folder = documents.appendingPathComponent("packages-bench")
            DispatchQueue.global(qos: .userInitiated).async { [weak self] in
                var out: [String: Any] = [:]
                do {
                    try? FileManager.default.removeItem(at: folder); try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
                    let files = try PakFiles(urls: ["pak0.pak", "pak1.pak"].map { data.appendingPathComponent("id1/" + $0) })
                    for level in ["start", "lq_e1m1"] { out[level] = try GodsEye.prepare(device: device, files: files, level: level, to: folder.appendingPathComponent(level + ".jsnw")) }
                    // Check views drawn from the package made on the phone, to compare with the real game on the Mac.
                    let pack = try Pack(url: folder.appendingPathComponent("start.jsnw")); let renderer = try CellRenderer(device: device, pack: pack); let poses = try EvalPoses(url: data.appendingPathComponent("start-poses.json"))
                    var capture = Data(); for p in poses.poses { capture.append(contentsOf: try poses.capture(renderer, p)) }
                    try capture.write(to: documents.appendingPathComponent("capture-start-preparedOnPhone.rgb")); out["checkViews"] = poses.poses.count
                } catch { out["error"] = "\(error)" }
                try? FileManager.default.removeItem(at: folder)
                if let d = try? JSONSerialization.data(withJSONObject: out, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("results-prepare.json")) }
                DispatchQueue.main.async { self?.finish() }
            }
            return
        }
        let goesOn = openWorld != nil && renderer?.surface != nil && !freePlay          // free play follows the ride: sound stays on
        if !goesOn { sound?.stop() }
        benchmarking = false; finished = true; stats = nil; following = false; benchThings = 0; pathRate = 20; frameThings = []; view?.contentScaleFactor = UIScreen.main.nativeScale; renderer?.cellCount = 6
        let summary: [String: Any] = ["finished": true, "packs": done, "errors": (try? String(contentsOf: documents.appendingPathComponent("error.txt"))) ?? ""]
        if let d = try? JSONSerialization.data(withJSONObject: summary, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("finished.json")) }
        hud = "benchmark finished"; NSLog("CELLS FINISHED packs=%@ errors=%@", done.joined(separator: ","), ((summary["errors"] as? String) ?? "").replacingOccurrences(of: "\n", with: " | "))
        // a surface-light open world goes on as free play after its judged ride: walk anywhere from where the ride ended
        if goesOn {
            freePlay = true; freeStart = CACurrentMediaTime(); camera.pitchUp = 0; owLastSecond = CACurrentMediaTime()
            owMark = (shownTotal, lateTotal, gpuTotal, gpuFrames, RunStats.cpuSeconds(), CACurrentMediaTime(), 0, 0, 0)
            hud = "free play: left thumb or stick moves, right thumb or stick looks"; NSLog("CELLS FREE start after the ride game=%@", Game.owGameName(LaunchArgs.all))
        }
    }

    /// The numbers that decide the plan's targets, on one line (NSLog reaches the Xcode console and the run's log).
    private func reportRun(_ r: [String: Any]) {
        func d(_ k: String) -> Double { (r[k] as? Double) ?? Double((r[k] as? Int) ?? 0) }
        var line = String(format: "CELLS RUN pack=%@ step=%@ fps=%.1f late=%.2f%% worstMs=%.1f gpuMs=%.3f p95=%.3f max=%.2f gpuBusy=%.1f%% cpu=%.1f%% cells=%.1f heat=%lld>%lld",
                          packName, (r["name"] as? String) ?? "", d("framesPerSecond"), d("lateShare") * 100, d("worstIntervalMs"), d("gpuMsMean"), d("gpuMsP95"), d("gpuMsMax"),
                          d("gpuBusyShare") * 100, d("cpuShareOfAllCores") * 100, d("meanCellsUsed"), (r["thermalStart"] as? Int) ?? -1, (r["thermalEnd"] as? Int) ?? -1)
        if let g = pack?.regions { line += String(format: " regionsHere=%lld MB=%.1f fetched=%lld fetchedMB=%.1f evicted=%lld notYetHere=%lld rejected=%lld", g.regionsHere, Double(g.bytesHere) / 1_048_576, g.fetched, Double(g.fetchedBytes) / 1_048_576, g.evicted, g.notYetHere, g.rejected) }
        if LaunchArgs.all.contains("-telegram") {
            let t = TelegramLink.shared
            line += String(format: " telegram downloads=%lld MB=%.1f secondsWaiting=%.1f speedLimitNotices=%lld standInFrames=%lld", Int64(t.downloads), Double(t.downloadBytes) / 1_048_576, t.downloadSeconds,
                           Int64(t.speedLimitNotices), Int64(renderer?.standInFrames ?? 0))
        }
        if let ow = openWorld {
            let s = ow.stats()
            line += String(format: " openworld spawns=%lld swings=%lld meleeHits=%lld clashes=%lld bolts=%lld igni=%lld aard=%lld kills=%lld playerHits=%lld rulesMs=%.3f rulesMaxMs=%.2f memMB=%.0f sounds=%lld bossHealth=%.0f bossAttacks=%d brutal=%@",
                           s.spawns, s.swings, s.meleeHits, s.clashes, s.bolts, s.igni, s.aard, s.kills, s.playerHits, s.meanStepMs, s.maxStepMs, appMemoryMB(), Int64(sound?.played ?? 0),
                           Double(s.bossHealth), s.bossAttacks, ow.brutal ? "yes" : "no")
            if let d = try? JSONSerialization.data(withJSONObject: owSeconds, options: []) { try? d.write(to: documents.appendingPathComponent("ow-seconds.json")) }
        }
        if let pg = proving {
            let s = pg.stats()
            line += String(format: " testgame people=%d alive=%d animals=%d cars=%d props=%d shots=%lld hits=%lld kills=%lld carHits=%lld rulesMs=%.3f rulesMaxMs=%.2f actorsDrawn=%lld actorTriangles=%lld",
                           s.humans, s.alive, s.animals, s.cars, s.props, s.shots, s.hits, s.kills, s.carHits, s.meanStepMs, s.maxStepMs,
                           (actors?.lastDrawn ?? 0) + (skins?.lastDrawn ?? 0), (actors?.lastTriangles ?? 0) + (skins?.lastTriangles ?? 0))
            line += skins != nil ? " drawnAs=skins" : " drawnAs=live-meshes"
        }
        NSLog("%@", line)
    }

    private func save() {
        var r = info; r["runs"] = runs
        if let d = try? JSONSerialization.data(withJSONObject: r, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("results-\(packName).json")) }
    }

    private func machine() -> String {
        var size = 0; sysctlbyname("hw.machine", nil, &size, nil, 0); var m = [CChar](repeating: 0, count: size); sysctlbyname("hw.machine", &m, &size, nil, 0); return String(cString: m)
    }

    func look(dx: Float, dy: Float) {
        if let d = drive { d.freeLook(dx: dx, dy: dy); return }
        if gameMode, let h = host { h.look.y -= dx * 0.22; h.look.x = max(-70, min(80, h.look.x + dy * 0.22)); return }      // applied to the very next picture
        camera.yaw -= dx * 0.005; camera.pitchUp = max(-1.2, min(1.2, camera.pitchUp - dy * 0.005))
    }

    private func followPath(_ now: Double) {
        guard let poses = poses, poses.path.count > 1 else { return }
        // `now` can be older than the start when a scene was loaded inside this frame: never go before the first pose.
        let f = max(0, (now - pathStart) * pathRate); let n = poses.path.count; let i = Int(f) % (n - 1); let t = Float(f - floor(f)); let a = poses.path[i], b = poses.path[i + 1]
        var dy = b.yaw - a.yaw; while dy > 180 { dy -= 360 }; while dy < -180 { dy += 360 }
        let jump = simd_length(b.origin - a.origin) > 64                   // a teleport in the recorded play: do not glide through walls
        camera = ViewCamera(eye: (jump ? a.origin : a.origin + (b.origin - a.origin) * t) + SIMD3(0, 0, poses.eyeHeight), yaw: (a.yaw + dy * t) * .pi / 180, pitchUp: -(a.pitch + (b.pitch - a.pitch) * t) * .pi / 180)
        frameThings = stressThings(at: i, count: benchThings, now: now); rulesTime = now
    }

    /// Stress test: animated monsters kept just ahead of the camera along its path.
    private func stressThings(at i: Int, count: Int, now: Double) -> [Thing] {
        guard count > 0, !benchModels.isEmpty, let tr = thingRenderer, let poses = poses, poses.path.count > 1 else { return [] }
        var list: [Thing] = []; list.reserveCapacity(count); let n = poses.path.count
        for k in 0..<count {
            let q = poses.path[(i + 3 + k % 50) % n]; let side = Float(k / 50) - Float(count / 50 - 1) / 2; let yaw = q.yaw * .pi / 180
            let name = benchModels[k % benchModels.count]; let frames = max(1, tr.model(name)?.frames.count ?? 1)
            list.append(Thing(model: name, frame: (Int(now * 10) + k) % frames, skin: 0, origin: q.origin + SIMD3(sin(yaw), -cos(yaw), 0) * side * 40, angles: SIMD3(0, Float(k * 37 % 360), 0), ambient: 70, shade: 70))
        }
        return list
    }

    private func walk(_ dt: Float) {
        guard let pack = pack else { return }
        let f = SIMD3<Float>(cos(camera.yaw), sin(camera.yaw), 0), r = SIMD3<Float>(sin(camera.yaw), -cos(camera.yaw), 0); let step = (f * move.y + r * move.x) * 320 * dt
        func fits(_ p: SIMD3<Float>) -> Bool {
            for o in [SIMD3<Float>(0, 0, 0), SIMD3(14, 0, 0), SIMD3(-14, 0, 0), SIMD3(0, 14, 0), SIMD3(0, -14, 0)] where !pack.isOpen(p + o) || !pack.isOpen(p + o - SIMD3(0, 0, 24)) { return false }
            return true
        }
        for c in [step, SIMD3(step.x, 0, 0), SIMD3(0, step.y, 0)] where simd_length(c) > 0 && fits(camera.eye + c) { camera.eye += c; break }
        var drop: Float = 0; while drop < 256, pack.isOpen(camera.eye - SIMD3(0, 0, drop + 2)) { drop += 2 }
        if drop < 256 { camera.eye.z += (eyeAboveFloor - drop) * min(1, dt * 12) }
    }

    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {}

    func draw(in view: MTKView) {
        guard !paused, !failed else { return }
        let now = CACurrentMediaTime(); let dt = Float(min(now - lastTime, 0.05)); lastTime = now; frame += 1
        if frame == 1 { Watchdog.shared.start() }
        Watchdog.shared.beat(inDraw: true); defer { Watchdog.shared.beat(inDraw: false) }
        // Keep the displayed frame while state is transferred. Movement,
        // simulation steps and autosave wait for the restore/save boundary.
        if freeLoading || freeSaving { return }
        if lastDrawCall > 0 { let gapMs: Double = (now - lastDrawCall) * 1000; mainTimes.gap = max(mainTimes.gap, gapMs); frameCost.worstGap = max(frameCost.worstGap, gapMs) }; lastDrawCall = now
        if stats != nil, now >= stepEnd { nextStep() }
        guard let renderer = renderer else { return }
        if let surface = renderer.surface, surface.assetLoadErrors > 0 {
            failed = true; clearInput(); view.isPaused = true; sound?.stop()
            fail("Prepared scene: a surface tile or texture could not be loaded. Reopen after restoring the package assets."); return
        }
        if !benchmarking, abs(view.contentScaleFactor - UIScreen.main.nativeScale * playScale) > 0.01 { view.contentScaleFactor = UIScreen.main.nativeScale * playScale }
        if let pad = GamePad.poll() {                         // a game controller: left stick moves, right stick looks
            if simd_length(pad.move) > 0 { move = pad.move; padMoving = true } else if padMoving { move = .zero; padMoving = false }
            if simd_length(pad.look) > 0 { look(dx: pad.look.x * 900 * dt, dy: -pad.look.y * 600 * dt) }
            freeSprint = pad.sprint; if pad.jump { freeJump = true }
        }
        if let d = drive {
            d.steerIn = -move.x; frameThings = []; d.probing = renderer.surface
            if driveWaitingSince == 0 || d.needsGround { driveWaitingSince = now; d.needsGround = false; d.waiting = true }
            if d.waiting || driveWaitingSince == now {        // until the level round the car is on the GPU (or 90 s), the car waits
                let ok = frame % 10 == 0 ? (renderer.surface?.ready(around: d.groundPoint, radius: 100 * 39.37) ?? true) : false
                d.waiting = !(ok || now - driveWaitingSince > 90)

            }
            d.advance(dt: dt, surface: renderer.surface, camera: &camera, pad: GCController.current?.extendedGamepad ?? GCController.controllers().first?.extendedGamepad)
            Alive.shared?.step(dt: dt, drive: d, surface: renderer.surface)
        } else if following { followPath(now) } else if gameMode { stepGame(now) } else if freePlay { freeWalk(dt) } else { frameThings = []; walk(dt) }
        if freePlay, now - lastLocalSave > 15 { lastLocalSave = now; let tg = now - lastTelegramSave > 300; if tg { lastTelegramSave = now }; saveFree(toTelegram: tg) }
        if let tr = thingRenderer, !frameThings.isEmpty {
            tr.tintMul = renderer.tintMul; tr.tintAdd = renderer.tintAdd; let list = frameThings, clock = rulesTime
            renderer.overlay = { enc, vp, format in tr.encode(enc, vp: vp, things: list, time: clock, format: format) }
        } else { renderer.overlay = nil }
        if let d = drive, let sf = renderer.surface {
            let model = d.model, chassis = d.chassis, steer = d.car.steer, spins = d.car.wheelAngle, blur = d.wheelBlur, eye = camera.eye, ground = d.groundPoint, yaw = d.car.yaw, dr = d.renderer
            let past = Alive.shared?.sunPast(SIMD2(d.car.pos.x, d.car.pos.y)) ?? 1          // a cloud's shadow falls on the car as on the road
            let reach = (sf.light(at: ground + SIMD3(0, 0, 40))?.x ?? 1) * past
            // the sun on the car's nose and on its tail: the shade of the palms passes along the body as it drives through
            let along = SIMD3<Float>(cos(yaw), sin(yaw), 0) * (1.9 * inchesPerMetre)
            let noseLit = sf.light(at: ground + along + SIMD3(0, 0, 40))?.x, tailLit = sf.light(at: ground - along + SIMD3(0, 0, 40))?.x
            let sunNose = noseLit.map { $0 * past } ?? reach, sunTail = tailLit.map { $0 * past } ?? reach
            let was = dr.shadeEnds ?? SIMD2<Float>(sunNose, sunTail); dr.shadeEnds = was + (SIMD2<Float>(sunNose, sunTail) - was) * 0.14
            let sunT = sf.sunTravels, sunI = sf.sunIrradiance, skyR = sf.skyRadiance, ex = sf.exposure
            let showCar = d.probe != 6, showSky = true, showLife = true, birds = d.birds.instances, spd = abs(d.car.u), wetRoad = sf.wetness, marks = d.marks
            // the other cars near enough to be seen (within 330 m)
            var nearCars: [(simd_float4x4, Float, SIMD3<Float>, SIMD3<Float>, Float, Float)] = []
            for o in d.traffic.cars where o.on && o.pos.z != 0 {
                let away = simd_length(SIMD2<Float>(o.pos.x - d.car.pos.x, o.pos.y - d.car.pos.y)); if away > 330 { continue }
                let at = o.pos * inchesPerMetre; let lit: Float = sf.light(at: at + SIMD3<Float>(0, 0, 40))?.x ?? 1
                nearCars.append((DriveTraffic.model(o), o.spin, o.paint, at, o.yaw, lit))
            }
            let others = nearCars; let alive = Alive.shared, routeAt = d.routeIndex
            // how much the camera looks toward the sun (the spray glows with the sun behind it)
            let camF = camera.forward; let sunAhead: Float = pow(max(0, -(camF.x * sunT.x + camF.y * sunT.y + camF.z * sunT.z)), 3)
            renderer.overlay = { enc, vp, format in
                if showSky { dr.encodeSky(enc, vp: vp, eye: eye, format: format) }
                if !Playback.drawing { dr.encodeWires(enc, vp: vp, eye: eye, format: format) }      // (a stored view has the wires in it)
                if showLife { dr.encodeBirds(enc, vp: vp, eye: eye, birds: birds, sunTravels: sunT, sunIrradiance: sunI, sky: skyR, exposure: ex, format: format) }
                if showCar { dr.encodeMarks(enc, vp: vp, eye: eye, marks: marks, format: format) }
                if showLife { alive?.encode(enc, vp: vp, eye: eye, index: routeAt, sunTravels: sunT, sunIrradiance: sunI, sky: skyR, exposure: ex, stored: Playback.drawing, format: format) }
                for o in others {                                        // the other cars on the road
                    dr.encodeOther(enc, vp: vp, model: o.0, spin: o.1, paint: o.2, eye: eye, ground: o.3, yaw: o.4, sunTravels: sunT, sunIrradiance: sunI, sunReach: o.5, sky: skyR, exposure: ex, wetRoad: wetRoad, format: format)
                }
                if showCar { dr.encodeCar(enc, vp: vp, model: model, chassis: chassis, steer: steer, spins: spins, blur: blur, eye: eye, ground: ground, yaw: yaw, sunTravels: sunT, sunIrradiance: sunI, sunReach: reach, sky: skyR, exposure: ex, fog: SIMD4(0, 0, 0, 0), format: format)
                    if showLife { dr.encodeGlows(enc, vp: vp, model: model, eye: eye, groundZ: ground.z, wetRoad: wetRoad, format: format) }
                    dr.encodeSpray(enc, vp: vp, model: chassis, speed: spd, wetness: dr.skyMap.z > 2.5 ? wetRoad * 0.08 : wetRoad,       /* a drying road throws almost no spray */ sunIrradiance: sunI * reach, sky: skyR, exposure: ex, towardSun: sunAhead, format: format) }
            }
            if frame % 12 == 0 {                                         // the instruments: one value, ten times a second
                let kmh = d.car.speedKmh.isFinite ? Int(d.car.speedKmh.rounded()) : 0
                let g = d.car.gear; let gs: String = g < 0 ? "R" : (g == 0 ? "N" : String(g))
                var st = DriveHUDState()
                st.speed = kmh; st.gear = gs; st.rev = (Double(min(1, max(0, d.car.rpm / 8200))) * 50).rounded() / 50
                st.time = d.waiting ? "loading the road…" : (d.auto ? "SELF-DRIVING TEST" : d.timerText)
                let (done, left) = d.sprintProgress; st.progress = (Double(done) * 100).rounded() / 100; st.remaining = Int((left / 10).rounded()) * 10
                st.fps = Int(shownFps.rounded()); st.cam = DriveMode.cameraNames[d.camMode]
                let m = driveHUD.mapFrame
                if m.z > 0 { st.x = Double((d.car.pos.x - m.x) / m.z + m.w); st.y = Double(1 - ((d.car.pos.y - m.y) / m.z + driveHUD.mapOffsetY)); st.x = (st.x * 200).rounded() / 200; st.y = (st.y * 200).rounded() / 200 }
                st.place = String(format: "SALTLINE COAST  ·  km %.1f", driveHUD.kmAtStart + Double(d.routeIndex) / 1000)
                if st != driveHUD.s { driveHUD.s = st }
            }
        }
        if let pg = proving, let ar = actors {
            pg.advance(now: now, eye: camera.eye, yawDegrees: camera.yaw * 180 / .pi, pitchDegrees: -camera.pitchUp * 180 / .pi, firing: now.truncatingRemainder(dividingBy: 4) < 0.6)
            let before = renderer.overlay, list = pg.draws, eye = camera.eye, forward = camera.forward
            if let sk = skins {
                let effects = list.filter { $0.kind == Int32(PG_TRACER) || $0.kind == Int32(PG_IMPACT) }
                renderer.overlay = { enc, vp, format in
                    before?(enc, vp, format)
                    sk.encode(enc, vp: vp, eye: eye, forward: forward, draws: list, format: format, light: pg.light)
                    ar.encode(enc, vp: vp, eye: eye, forward: forward, draws: effects, format: format, light: pg.light)
                }
            } else {
                renderer.overlay = { enc, vp, format in before?(enc, vp, format); ar.encode(enc, vp: vp, eye: eye, forward: forward, draws: list, format: format, light: pg.light) }
            }
        }
        if let ow = openWorld {
            if let error = ow.inputError { clearInput(); failed = true; view.isPaused = true; sound?.stop(); fail("world input rejected: \(error)"); return }
            let tAll = freePlay ? (now - freeStart) / 3 : manualWorldControls ? max(0, now - owPlayStart) : following ? now - pathStart : 0
            let cycle = freePlay ? 303.0 : owRouteSeconds          // free play: the whole day, night and storm (Atmosphere.at runs 0-303 s)
            let t = cycle > 0 ? tAll.truncatingRemainder(dividingBy: cycle) : tAll
            let atmo = Atmosphere.at(t); let eye = camera.eye
            if let l = owLastEye, dt > 0 { owSpeed = owSpeed * 0.9 + simd_length(SIMD2(eye.x - l.x, eye.y - l.y)) / dt * 0.1 }; owLastEye = eye
            let mode: Int32 = (manualWorldControls || freePlay) ? 1 : owMode(Int(max(0, t) * 20))
            let a0 = CACurrentMediaTime()
            let input = playerControlledWorld ? OWInput(actions: owHeldActions | owPressedActions, pitchUpDeg: camera.pitchUp * 180 / .pi) : nil
            if ow.advance(now: now, eye: eye, yawDegrees: camera.yaw * 180 / .pi, dayHours: atmo.hours, mode: mode, input: input) { owPressedActions = 0 }
            mainTimes.advance = max(mainTimes.advance, Game.ms(a0))
            var cu = atmo.cellUniform; cu.3 = SIMD4(eye, Float(t)); renderer.atmo = cu; view.clearColor = atmo.clearColour
            var light = atmo.actorLight; light.eye = SIMD4(eye, 0); skins?.atmosphere = light; actors?.atmosphere = light
            let list = ow.draws; var far: [PGDraw] = []; var near: [PGDraw] = []
            for d in list where d.kind == Int32(PG_HUMAN) || d.kind == Int32(PG_ANIMAL) || d.kind == Int32(PG_CAR) || d.kind == Int32(PG_PROP) {
                if d.kind == Int32(PG_HUMAN), d.variant != 6, simd_length(SIMD3(d.x, d.y, d.z) - eye) < 240 { near.append(d) } else { far.append(d) }      // close-ups: full mesh
            }
            let p0 = CACurrentMediaTime()
            particles?.update(dt: dt, now: now, time: Float(t), eye: eye, atmo: atmo, draws: list, fires: ow.fires, chimneys: ow.chimneys)
            let s0 = CACurrentMediaTime(); mainTimes.particles = max(mainTimes.particles, (s0 - p0) * 1000)
            sound?.update(now: now, eye: eye, forward: camera.forward, atmo: atmo, speed: owSpeed, mode: mode, events: ow.newEvents, draws: list, fires: ow.fires)
            mainTimes.sound = max(mainTimes.sound, Game.ms(s0))
            let right = camera.right, fwd = camera.forward, up = simd_cross(camera.right, camera.forward), sk = skins, ar = actors, pr = particles, tt = Float(t), sh = shadows
            // light for the live characters: the level's light probes where it has them (surface light), else the rules' rays
            let surf = renderer.surface; let lightAt: (SIMD3<Float>) -> SIMD2<Float> = { p in surf?.light(at: p) ?? ow.light(p) }
            if let sf = surf {                                  // fire leaves the ground scorched where it burned (surface-light levels: ground found by the level's triangles)
                for e in ow.newEvents where e.type == Int32(OW_IGNI) || e.type == Int32(OW_BURN) {
                    let top = SIMD3<Float>(e.x, e.y, e.z + 40)
                    if let t = sf.cast(top, SIMD3(0, 0, -1), maxT: 400) { worldMarks.append((place: SIMD4(e.x, e.y, top.z - t, e.type == Int32(OW_IGNI) ? 60 : 34), strength: 0.5)) }
                }
                if worldMarks.count > 256 { worldMarks.removeFirst(worldMarks.count - 256) }
            }
            let marks = worldMarks
            let sunTravels = -ow.toSun, sunStrength = (atmo.sunMul.x + atmo.sunMul.y + atmo.sunMul.z) / 3
            renderer.overlay = { enc, vp, format in
                sh?.encodeMarks(enc, vp: vp, eye: eye, marks: marks, format: format)
                sh?.encode(enc, vp: vp, eye: eye, sunTravels: sunTravels, sunStrength: sunStrength, draws: list, light: lightAt, format: format)
                sk?.encode(enc, vp: vp, eye: eye, forward: fwd, draws: far, format: format, light: lightAt)
                if !near.isEmpty { ar?.encode(enc, vp: vp, eye: eye, forward: fwd, draws: near, format: format, light: lightAt) }
                pr?.encode(enc, vp: vp, eye: eye, right: right, up: up, time: tt, atmo: atmo, format: format)
            }
            owFrames += 1; if renderer.surface == nil, renderer.lastCellsUsed < 4 { owThin += 1 }
            if following || manualWorldControls || freePlay, now - owLastSecond >= 1 { owSecond(now: now, t: t, elapsed: tAll) }
        }
        let f0 = CACurrentMediaTime(); let updateMs: Double = (f0 - now) * 1000        // the car, the camera, the instruments
        if frame % 6 == 0 { renderer.prefetch(around: camera.eye) }
        let d0 = CACurrentMediaTime(); let prefetchMs: Double = (d0 - f0) * 1000; mainTimes.prefetch = max(mainTimes.prefetch, prefetchMs)
        // SALTLINE: every pixel drawn at the screen's own resolution (no MetalFX upscaling: measured 6.2 ms a frame on the phone);
        // -metalfx for the upscaled frame
        // -playback: is this frame drawn from the cloud's stored views? (then no level is drawn, in the frame or in the car's cube, and
        // the frame goes straight into the screen's own pass: no picture in between, no copy; -playback-offscreen keeps the usual way)
        if let pb = Playback.shared { pb.choose(eye: camera.eye, forward: camera.forward, driving: drive != nil) }
        let directFrame = !LaunchArgs.all.contains("-metalfx") && LaunchArgs.all.contains("-drive")
        let wantFX = renderer.surface != nil && (!LaunchArgs.all.contains("-no-metalfx") || directFrame)
        if wantFX, upscaler == nil {
            var scale: Float = 0.7; if let i = LaunchArgs.all.lastIndex(of: "-render-scale"), i + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[i + 1]) { scale = v }
            upscaler = Upscaler(device: device, scale: scale, direct: directFrame)
        }
        // SALTLINE (drive): the scene goes in one command buffer, committed before the drawable is asked for; the last pass into the
        // drawable goes in a second one. The GPU then never stands waiting for the screen inside the frame's own work.
        let splitFrame = drive != nil && wantFX && LaunchArgs.all.contains("-split")      // measured slower (6.75 ms against 5.52): off unless asked
        guard let cb = renderer.queue.makeCommandBuffer() else { return }
        let w0 = CACurrentMediaTime()
        var drawableNow: CAMetalDrawable? = splitFrame ? nil : view.currentDrawable
        let screenWaitMs: Double = (CACurrentMediaTime() - w0) * 1000     // asking for the screen's next picture: long when the GPU or the screen is behind
        if !splitFrame, drawableNow == nil { return }
        let dsz = view.drawableSize; let dw = drawableNow?.texture.width ?? Int(dsz.width), dh = drawableNow?.texture.height ?? Int(dsz.height)
        let fxPass = wantFX && GPUProbe.mode != 3 && !Playback.straight ? upscaler?.scenePass(width: dw, height: dh, format: view.colorPixelFormat, clear: view.clearColor) : nil
        if fxPass == nil, drawableNow == nil { drawableNow = view.currentDrawable; if drawableNow == nil { return } }
        // SALTLINE: the car's surroundings for its reflections, one face of a small cube each frame, before the frame's own pass
        let q0 = CACurrentMediaTime()
        if let d = drive, let sf = renderer.surface, RenderSamples.count == 1, !d.waiting, !LaunchArgs.all.contains("-no-mirror-cube"), !Playback.drawing {
            let c = SIMD3<Float>(d.car.pos.x, d.car.pos.y, d.car.z + 0.9) * inchesPerMetre
            sf.cubeCentre = c
            if sf.roadRays == nil, LaunchArgs.all.contains("-rt") { sf.roadRays = RoadRays(device: device) }      // ray-traced mirror rays on the wet road
            // one side every other frame once the cube is whole (the surroundings change slowly; a tenth of a second for all six)
            if !d.renderer.envReady || frame % 2 == 0 { d.renderer.encodeEnvironment(cb, surface: sf, centre: c, format: view.colorPixelFormat, atmo: renderer.atmo, tintMul: renderer.tintMul, tintAdd: renderer.tintAdd) }
            sf.surroundCube = LaunchArgs.all.contains("-no-road-cube") ? nil : d.renderer.surroundings      // the wet road mirrors the same picture
        } else if let sf = renderer.surface, drive != nil { sf.surroundCube = nil }
        let cubeMs: Double = (CACurrentMediaTime() - q0) * 1000
        guard let pass = fxPass ?? view.currentRenderPassDescriptor else { return }
        // -encode-threads N (SALTLINE): the level's draws said on N threads at once, each into a child of one parallel encoder
        let driveProbe: Int = drive?.probe ?? -1
        let manyEncoders: Bool = Game.encodeThreads > 1 && drive != nil && renderer.surface != nil && !GPUProbe.on && GPUProbe.copies == 1 && driveProbe != 8 && driveProbe != 9 && !Playback.drawing
        let parallel: MTLParallelRenderCommandEncoder? = manyEncoders ? cb.makeParallelRenderCommandEncoder(descriptor: pass) : nil
        let single: MTLRenderCommandEncoder? = parallel == nil ? cb.makeRenderCommandEncoder(descriptor: pass) : nil
        if parallel == nil && single == nil { return }
        let e0 = CACurrentMediaTime(); mainTimes.drawable = max(mainTimes.drawable, (e0 - d0) * 1000)
        lastSize = fxPass != nil ? (upscaler?.inputSize ?? (dw, dh)) : (dw, dh)      // the true size of the frame being drawn
        let w = Float(lastSize.0), h = Float(lastSize.1); let s = (h / 2) / tan((drive?.fov ?? 60) * 0.5 * Float.pi / 180)     // 60 degrees top to bottom (SALTLINE: its own)
        drive?.renderer.pixelAngle = 1 / s
        let vpNow: simd_float4x4 = camera.matrix(width: w, height: h, xs: s, ys: s, xc: w / 2 - 0.5, yc: h / 2 - 0.5)
        if let par = parallel, let sf = renderer.surface {
            do { try sf.encodeParallel(par, threads: Game.encodeThreads, vp: vpNow, eye: camera.eye, format: view.colorPixelFormat, atmo: renderer.atmo, tintMul: renderer.tintMul, tintAdd: renderer.tintAdd) }
            catch { if frame % 600 == 1 { fail("drawing: \(error)") } }
            if let over = par.makeRenderCommandEncoder() { renderer.overlay?(over, vpNow, view.colorPixelFormat); over.endEncoding() }      // the sky, the car and the rest, over the level
            par.endEncoding()
        } else if let enc = single {
            if Playback.drawing, let pb = Playback.shared {                    // the scenery from the cloud's views; the sky's rest, the car and the rest over it
                pb.encode(enc, vp: vpNow, focal: s, format: view.colorPixelFormat); renderer.overlay?(enc, vpNow, view.colorPixelFormat)
                cb.addCompletedHandler { c in pb.note(gpu: c.gpuEndTime - c.gpuStartTime) }
            }
            else if let d = drive, d.probe == 8 || d.probe == 9 { }            // self-driving test: the frame's fixed cost alone (clear, scale, present)
            else if gameMode, let level = host?.level, !level.isEmpty, level != packName { drawEnginePicture(enc, format: view.colorPixelFormat) }
            else {
                do { try renderer.encode(enc, vp: vpNow, eye: camera.eye, format: view.colorPixelFormat, wait: false) }
                catch { if frame % 600 == 1 { fail("drawing: \(error)") } }
            }
            enc.endEncoding()
        }
        let s1 = CACurrentMediaTime(); let sceneMs: Double = (s1 - e0) * 1000
        var outCB = cb
        if fxPass != nil {
            if let sf = renderer.surface, drive != nil {      // where the sun stands on the screen (the camera pass draws its shafts of light from there)
                let far = camera.eye + (-sf.sunTravels) * 4.0e6
                let cl = camera.matrix(width: w, height: h, xs: s, ys: s, xc: w / 2 - 0.5, yc: h / 2 - 0.5) * SIMD4<Float>(far.x, far.y, far.z, 1)
                upscaler?.sunUV = cl.w > 1 ? SIMD2<Float>(cl.x / cl.w * 0.5 + 0.5, 0.5 - cl.y / cl.w * 0.5) : SIMD2<Float>(-10, -10)
            }
            upscaler?.lens = drive?.lensLook ?? 0; upscaler?.dayLight = (drive?.renderer.skyMap.z ?? 0) > 2.5
            upscaler?.post = drive != nil && drive?.probe != 2 && drive?.probe != 9 && !LaunchArgs.all.contains("-no-post") && !Playback.drawing; upscaler?.motionBlur = 0.4 * min(1, max(0, (abs(drive?.car.u ?? 0) - 14) / 30))   // a hint of speed at the edges, not a smear
            if splitFrame {
                upscaler?.prepare(cb)
                cb.addCompletedHandler { [weak self] c in let t = c.gpuEndTime - c.gpuStartTime; if t > 0, t < 0.1, let g = self { g.liveLock.lock(); g.pendingSceneGpu += t; g.liveLock.unlock() } }
                cb.commit()
                guard let d2 = view.currentDrawable, let cb2 = renderer.queue.makeCommandBuffer() else { return }
                drawableNow = d2; outCB = cb2
                upscaler?.present(cb2, into: d2.texture)
            } else if let d = drawableNow { upscaler?.finish(cb, into: d.texture) }
        }
        guard let drawable = drawableNow else { return }
        if let d = drive, d.wantShot, !drawable.texture.isFramebufferOnly { d.wantShot = false; keepShot(outCB, drawable.texture, name: "drive-shot-\(d.shotCount).png"); d.shotCount += 1 }
        let c0 = CACurrentMediaTime(); mainTimes.encode = max(mainTimes.encode, (c0 - e0) * 1000)
        let run = stats ?? inspectionStats; let used = renderer.lastCellsUsed
        if let r = run { r.lock.lock(); r.drawn.append(now); r.lock.unlock() }
        #if targetEnvironment(simulator)
        if let r = run { r.lock.lock(); r.presented.append(now); r.cellsUsed.append(used); r.lock.unlock() }      // the Simulator cannot report real presentation times
        liveLock.lock(); liveShown.append(now); if liveShown.count > 240 { liveShown.removeFirst(120) }; liveLock.unlock()
        #else
        drawable.addPresentedHandler { [weak self] d in
            if let r = run { r.lock.lock(); r.presented.append(d.presentedTime); r.cellsUsed.append(used); r.lock.unlock() }
            if let g = self {
                let t = d.presentedTime; g.liveLock.lock(); g.liveShown.append(t); if g.liveShown.count > 240 { g.liveShown.removeFirst(120) }
                if t > 0 { if g.lastShown > 0, t - g.lastShown > 0.0125 { g.lateTotal += 1 }; g.shownTotal += 1; g.lastShown = max(g.lastShown, t) }
                g.liveLock.unlock()
            }
        }
        #endif
        let probeNow = (drive?.auto ?? false) ? (drive?.probe ?? -1) : -1          // which part was left out in this frame (self-driving test)
        outCB.addCompletedHandler { [weak self] c in
            var t = c.gpuEndTime - c.gpuStartTime
            if let g = self { g.liveLock.lock(); t += g.pendingSceneGpu; g.pendingSceneGpu = 0; g.liveLock.unlock() }
            if probeNow >= 0, t > 0, t < 0.1, let g = self { g.liveLock.lock(); let q = g.probeGpu[probeNow] ?? (0, 0); g.probeGpu[probeNow] = (q.0 + t * 1000, q.1 + 1); g.liveLock.unlock() }
            if let r = run { r.lock.lock(); r.gpu.append(t); r.lock.unlock() }
            if let g = self { g.liveLock.lock(); g.live.append(t); if g.live.count > 240 { g.live.removeFirst(120) }; g.gpuTotal += t; g.gpuFrames += 1; g.liveLock.unlock() }
        }
        outCB.present(drawable); outCB.commit()
        mainTimes.commit = max(mainTimes.commit, Game.ms(c0)); let total = Game.ms(now); mainTimes.total = max(mainTimes.total, total); if total > 6 { mainTimes.slow += 1 }
        if drive != nil {
            frameCost.frames += 1; frameCost.update += updateMs; frameCost.prefetch += prefetchMs; frameCost.screenWait += screenWaitMs; frameCost.cubeSide += cubeMs; frameCost.scene += sceneMs
            frameCost.finish += max(0, total - (s1 - now) * 1000); frameCost.total += total; frameCost.worst = max(frameCost.worst, total); if total > 8.33 { frameCost.over8 += 1 }
        }
        if frame % 60 == 0, !hud.hasPrefix("ERROR") {
            liveLock.lock(); let g = live.suffix(120); let p = liveShown.suffix(120).filter { $0 > 0 }; liveLock.unlock()
            let ms = g.isEmpty ? 0 : g.reduce(0, +) / Double(g.count) * 1000; let fps = p.count > 1 ? Double(p.count - 1) / (p.last! - p.first!) : 60 / max(now - hudMark, 0.001)
            hudMark = now
            let saltline = "SALTLINE: left thumb steers, GAS and BRAKE on the right, swipe the empty screen to look round the car"
            let otherLabel: String = inspectingSurface ? "SCENE INSPECTION ONLY: move/look; GTA rules are not running" : playerControlledWorld ? "Shared test world: left thumb moves, right thumb aims; buttons control actions" : stats.map { "benchmark \(packName) \($0.name), \(Int(max(0, stepEnd - now))) s left" } ?? (gameMode ? "REAL GAME RULES, level \(host?.level ?? "")\((host?.level ?? packName) == packName ? "" : " (the game's own small picture; \(prepareNote))")  left thumb moves, right thumb looks, double-tap here to switch" : "free walk: left thumb moves, right thumb looks, double-tap here to switch")
            let label = drive != nil ? saltline : otherLabel
            var line = String(format: "%@  %d x %d   %.0f frames/s   GPU %.2f ms/frame = %.1f%% busy   views %d   heat %d\n%@", packName, lastSize.0, lastSize.1, fps, ms, ms * fps / 10, used, ProcessInfo.processInfo.thermalState.rawValue, label)
            if gameMode, let h = host {
                let each = h.steps > 0 ? h.stepSeconds / Double(h.steps) * 1000 : 0
                line += String(format: "\nhealth %d   ammo %d   armour %d      rules %d steps/s, %.2f ms each      moving things %d      sound %@", h.state.health, h.state.ammo, h.state.armour, RulesHost.rate, each, thingRenderer?.lastDrawn ?? 0, h.soundOn ? "on" : "off")
                if frame % 600 == 0 {
                    let s: [String: Any] = ["level": h.level, "framesPerSecond": fps, "gpuMs": ms, "gpuBusyPercent": ms * fps / 10, "drawable": [lastSize.0, lastSize.1], "rulesStepsPerSecond": RulesHost.rate, "rulesMsPerStep": each, "rulesSteps": h.steps,
                                            "movingThings": thingRenderer?.lastDrawn ?? 0, "movingTriangles": thingRenderer?.lastTriangles ?? 0, "sound": h.soundOn, "heat": ProcessInfo.processInfo.thermalState.rawValue, "storedViewsUsed": used, "frame": frame]
                    if let d = try? JSONSerialization.data(withJSONObject: s, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("play-status.json")) }
                }
            } else if let d = drive {
                let sf = renderer.surface
                line += String(format: "\ntiles %lld   triangles %lld   car %lld triangles   speed %.0f km/h", Int64(sf?.lastTiles ?? 0), Int64(sf?.lastTriangles ?? 0), Int64(d.renderer.carTriangles), d.car.speedKmh)
                if d.auto { liveLock.lock(); for (k, v) in probeGpu { d.probeSums[k] = (v.0, v.1) }; liveLock.unlock() }
                if d.laps != lapSeen {                                   // a lap ended: its mean GPU time a frame (the same road every lap, so laps and builds compare)
                    liveLock.lock(); let tot = Double(gpuTotal), n = Int(gpuFrames); liveLock.unlock()
                    if lapSeen >= 0, n > lapMarkFrames { lapMeans.append(((tot - lapMarkTotal) / Double(n - lapMarkFrames) * 100_000).rounded() / 100) }
                    lapMarkTotal = tot; lapMarkFrames = n; lapSeen = d.laps
                }
                if now - lastDriveStatus > 2 {
                    lastDriveStatus = now
                    var probes: [String: Double] = [:]
                    for (k, v) in d.probeSums where v.n > 0 && k < DriveMode.probeNames.count { probes[DriveMode.probeNames[k]] = v.ms / Double(v.n) }
                    func fin(_ x: Double) -> Double { x.isFinite ? x : -1 }
                    var st: [String: Any] = ["t": now - d.lapStart, "framesPerSecond": fin(fps), "gpuMs": fin(ms), "gpuBusyPercent": fin(ms * fps / 10), "drawable": [lastSize.0, lastSize.1], "screen": [Int(native.width), Int(native.height)],
                                             "heat": ProcessInfo.processInfo.thermalState.rawValue, "speedKmh": fin(Double(d.car.speedKmh)), "routeIndex": d.routeIndex, "routePoints": d.route.points.count,
                                             "tilesLoaded": sf?.loadedTileCount ?? 0, "tilesDrawn": sf?.lastTiles ?? 0, "trianglesDrawn": sf?.lastTriangles ?? 0, "carTriangles": d.renderer.carTriangles,
                                             "backdrop": d.renderer.sky != nil, "car": d.renderer.hasCar, "metalfx": upscaler?.active ?? false, "rayTracing": sf?.raysTraced ?? false, "rayTiles": sf?.roadRays?.tileCount ?? 0, "rayTriangles": sf?.roadRays?.triangleCount ?? 0, "assetErrors": sf?.assetLoadErrors ?? 0, "memoryMB": appMemoryMB(), "auto": d.auto,
                                             "battery": UIDevice.current.batteryLevel, "lowPower": ProcessInfo.processInfo.isLowPowerModeEnabled, "gpuMsByPart": probes,
                                             "memoryRoomMB": MemoryGauge.read().roomMB.rounded(), "memoryTight": Double(sf?.memoryTight ?? 0), "levelCopies": GPUProbe.copies, "laps": d.laps, "gpuMsLaps": lapMeans, "gear": d.car.gear, "rpm": fin(Double(d.car.rpm)), "mirrorCube": d.renderer.envReady]
                    // where the CPU's share of a frame goes (means over the frames since the last file), and what the passes sent
                    let fc = frameCost; frameCost = FrameCost(); let nf: Double = Double(max(fc.frames, 1))
                    let cpu: [String: Any] = ["frames": fc.frames, "update": fin(fc.update / nf), "prefetch": fin(fc.prefetch / nf), "waitForScreen": fin(fc.screenWait / nf), "cubeSide": fin(fc.cubeSide / nf),
                                              "scene": fin(fc.scene / nf), "finish": fin(fc.finish / nf), "total": fin(fc.total / nf), "worstFrame": fin(fc.worst), "worstGap": fin(fc.worstGap), "framesOver8ms": fc.over8]
                    st["cpuMs"] = cpu; if let pb = Playback.shared { st["playback"] = pb.status }; st["encodeThreads"] = Game.encodeThreads; st["screenHz"] = UIScreen.main.maximumFramesPerSecond
                    let scaleNow: Double = Double(lastSize.0) / Double(max(dw, 1)); st["renderScale"] = fin(scaleNow)      // the drawn picture's width over the screen's (1: every pixel drawn at the screen's own size)
                    if let s2 = sf {
                        let lp = s2.lastPass, mp = s2.lastMirrorPass, lm = s2.memoryMB
                        st["drawCalls"] = lp.draws; st["drawsOutOfView"] = lp.drawsOutOfView; st["sceneEncodeMs"] = fin(lp.cpuMs)
                        let cubePass: [String: Any] = ["tiles": mp.tiles, "draws": mp.draws, "triangles": mp.triangles, "drawsOutOfView": mp.drawsOutOfView, "encodeMs": fin(mp.cpuMs)]
                        let levelMemory: [String: Any] = ["pictures": fin(lm.pictures), "tilesGPU": fin(lm.tilesGPU), "tilesCPU": fin(lm.tilesCPU), "compressedPictures": lm.compressedPictures, "picturesLoaded": s2.uniqueMaterialTextureCount]
                        st["cubeSidePass"] = cubePass; st["levelMemoryMB"] = levelMemory
                    }
                    if JSONSerialization.isValidJSONObject(st) {
                        let url = documents.appendingPathComponent("drive-status.json"), snapshot = st
                        Game.statusQueue.async { if let data = try? JSONSerialization.data(withJSONObject: snapshot, options: [.prettyPrinted, .sortedKeys]) { try? data.write(to: url, options: .atomic) } }
                    }
                    NSLog("CELLS DRIVE fps=%.1f gpuMs=%.2f busy=%.1f%% heat=%lld tiles=%lld tris=%lld speed=%.0f", fps, ms, ms * fps / 10, Int64(ProcessInfo.processInfo.thermalState.rawValue), Int64(sf?.lastTiles ?? 0), Int64(sf?.lastTriangles ?? 0), d.car.speedKmh)
                }
            } else if benchThings > 0 { line += "\nstress test: \(thingRenderer?.lastDrawn ?? 0) animated objects, \(thingRenderer?.lastTriangles ?? 0) triangles" }
            shownFps = fps
            if drive == nil || debugText { hud = line }                  // (SALTLINE's own instruments show what a driver needs)
        }
    }
}

final class TouchView: MTKView {
    weak var game: Game?; private var moveTouch: UITouch?; private var lookTouch: UITouch?; private var origin = CGPoint.zero
    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        for t in touches { let p = t.location(in: self); if p.x < bounds.midX, moveTouch == nil { moveTouch = t; origin = p } else if lookTouch == nil { lookTouch = t; game?.drive?.looking = true } }
    }
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        for t in touches {
            let p = t.location(in: self)
            if t === moveTouch { game?.move = SIMD2(Float(max(-1, min(1, (p.x - origin.x) / 70))), Float(max(-1, min(1, (origin.y - p.y) / 70)))) }
            else if t === lookTouch { let q = t.previousLocation(in: self); game?.look(dx: Float(p.x - q.x), dy: Float(p.y - q.y)) }
        }
    }
    private func end(_ touches: Set<UITouch>) { for t in touches { if t === moveTouch { moveTouch = nil; game?.move = .zero }; if t === lookTouch { lookTouch = nil; game?.drive?.looking = false } } }
    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) { end(touches) }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) { end(touches) }
}

struct GameView: UIViewRepresentable {
    let game: Game
    func makeUIView(context: Context) -> TouchView { let v = TouchView(frame: .zero, device: game.device); v.game = game; game.attach(v); return v }
    func updateUIView(_ uiView: TouchView, context: Context) {}
}

/// What the driver reads on the screen, refreshed in one piece.
struct DriveHUDState: Equatable {
    var speed = 0, gear = "N", rev = 0.0, time = "", progress = 0.0, remaining = 0, fps = 120, x = 0.5, y = 0.5, cam = "CHASE", place = ""
}
final class DriveHUDModel: ObservableObject {
    @Published var s = DriveHUDState()
    /// The road as a line in a unit square (north up), for the small map; mapFrame: least x, least y, the span, the x offset that centres it.
    private(set) var route: [CGPoint] = []; private(set) var mapFrame = SIMD4<Float>(0, 0, 0, 0); private(set) var mapOffsetY: Float = 0
    var kmAtStart = 5.4
    func setRoute(_ pts: [SIMD2<Float>]) {
        guard pts.count > 2 else { return }
        var lo = pts[0], hi = pts[0]; for p in pts { lo = simd_min(lo, p); hi = simd_max(hi, p) }
        let span = max(hi.x - lo.x, hi.y - lo.y, 1); let ox = (1 - (hi.x - lo.x) / span) / 2, oy = (1 - (hi.y - lo.y) / span) / 2
        mapFrame = SIMD4(lo.x, lo.y, span, ox); mapOffsetY = oy
        var out: [CGPoint] = []; let step = max(1, pts.count / 160)
        for k in stride(from: 0, to: pts.count, by: step) { let p = pts[k]; out.append(CGPoint(x: CGFloat((p.x - lo.x) / span + ox), y: CGFloat(1 - ((p.y - lo.y) / span + oy)))) }
        route = out
    }
}
struct RouteShape: Shape {
    let points: [CGPoint]
    func path(in r: CGRect) -> Path {
        var p = Path()
        for (i, q) in points.enumerated() { let at = CGPoint(x: r.minX + q.x * r.width, y: r.minY + q.y * r.height); if i == 0 { p.move(to: at) } else { p.addLine(to: at) } }
        return p
    }
}
/// SALTLINE's instruments and controls: a small map of the road with the car on it, the sprint's clock and how far is left, the
/// real frame rate, the camera button; the speed inside a ring of revs with the gear under it; steering arrows, brake and throttle.
struct DriveHUDView: View {
    @ObservedObject var model: DriveHUDModel
    let game: Game
    private func glass<V: View>(_ size: CGFloat, @ViewBuilder _ label: () -> V) -> some View {
        label().foregroundColor(.white).frame(width: size, height: size)
            .background(Circle().fill(LinearGradient(colors: [Color.white.opacity(0.3), Color.white.opacity(0.08)], startPoint: .top, endPoint: .bottom)))
            .overlay(Circle().stroke(LinearGradient(colors: [Color.white.opacity(0.65), Color.white.opacity(0.15)], startPoint: .top, endPoint: .bottom), lineWidth: 1.2))
            .shadow(color: Color.black.opacity(0.35), radius: 5, y: 2)
    }
    private func held(_ name: String) -> some Gesture { DragGesture(minimumDistance: 0).onChanged { _ in game.pedal(name, true) }.onEnded { _ in game.pedal(name, false) } }
    private func label(_ text: String, _ size: CGFloat, _ weight: Font.Weight = .bold, dim: Double = 1) -> some View {
        Text(text).font(.system(size: size, weight: weight, design: .rounded)).monospacedDigit().foregroundColor(Color.white.opacity(dim)).shadow(radius: 3)
    }
    /// The road on a small map, the car a dot on it; under it, where this is.
    private func map(_ s: DriveHUDState) -> some View {
        let dot = Color(red: 1, green: 0.42, blue: 0.16)
        return VStack(alignment: .leading, spacing: 5) {
            ZStack {
                RoundedRectangle(cornerRadius: 16).fill(Color.black.opacity(0.3))
                RoundedRectangle(cornerRadius: 16).stroke(Color.white.opacity(0.25), lineWidth: 1)
                RouteShape(points: model.route).stroke(Color.white.opacity(0.9), style: StrokeStyle(lineWidth: 2.4, lineCap: .round, lineJoin: .round)).padding(13)
                GeometryReader { g in
                    let px: CGFloat = 13 + CGFloat(s.x) * (g.size.width - 26)
                    let py: CGFloat = 13 + CGFloat(s.y) * (g.size.height - 26)
                    Circle().fill(dot).frame(width: 10, height: 10).overlay(Circle().stroke(Color.white, lineWidth: 1.6)).position(x: px, y: py)
                }
            }.frame(width: 112, height: 112)
            label(s.place, 10, .bold, dim: 0.85)
        }
    }
    /// The sprint's clock, the line of the kilometre filling as it is driven, the metres left.
    private func clock(_ s: DriveHUDState) -> some View {
        let title: String = s.time.isEmpty ? "1 KM SPRINT" : s.time
        let size: CGFloat = title.count > 12 ? 17 : 26
        let filled: CGFloat = max(4, 230 * CGFloat(s.progress))
        return VStack(spacing: 5) {
            label(title, size, .heavy)
            ZStack(alignment: .leading) {
                Capsule().fill(Color.white.opacity(0.22)).frame(width: 230, height: 4)
                Capsule().fill(Color.white).frame(width: filled, height: 4)
            }
            label("\(s.remaining) m to go", 11, .semibold, dim: 0.85)
        }
    }
    /// The real frame rate and the camera button.
    private func corner(_ s: DriveHUDState) -> some View {
        VStack(alignment: .trailing, spacing: 8) {
            label("\(s.fps) fps", 11, .bold, dim: 0.8)
            glass(50) { VStack(spacing: 1) { Image(systemName: "video.fill").font(.system(size: 15, weight: .semibold)); Text(s.cam).font(.system(size: 7, weight: .heavy)) } }
                .onTapGesture { game.nextCamera() }
        }
    }
    /// The speed, the gear, and the revs as a bar under them (bottom left, under the steering arrows: the car keeps the middle of the screen).
    private func speedo(_ s: DriveHUDState) -> some View {
        let barColour: Color = s.rev > 0.92 ? Color.red : Color(red: 0.35, green: 0.92, blue: 0.58)
        let filled: CGFloat = max(5, 204 * CGFloat(s.rev))
        return VStack(alignment: .leading, spacing: 5) {
            HStack(alignment: .firstTextBaseline, spacing: 7) {
                label("\(s.speed)", 36, .heavy); label("km/h", 15, .heavy, dim: 0.9)
                Rectangle().fill(Color.white.opacity(0.6)).frame(width: 1.5, height: 22).padding(.horizontal, 4)
                label(s.gear, 26, .heavy)
            }
            ZStack(alignment: .leading) {
                Capsule().fill(Color.white.opacity(0.22)).frame(width: 204, height: 5)
                Capsule().fill(barColour).frame(width: filled, height: 5)
            }
        }
    }
    private func arrow(_ name: String, _ icon: String) -> some View {
        glass(94) { Image(systemName: icon).font(.system(size: 34, weight: .bold)) }.gesture(held(name))
    }
    private func pedal(_ name: String, _ icon: String) -> some View {
        glass(98) { VStack(spacing: 3) { Image(systemName: icon).font(.system(size: 27, weight: .semibold)); Text(name).font(.system(size: 11, weight: .heavy, design: .rounded)) } }.gesture(held(name))
    }
    var body: some View {
        let s = model.s
        let trailing: CGFloat = game.onExit != nil ? 140 : 66
        return ZStack {
            VStack {
                HStack(alignment: .top) { map(s); Spacer(); clock(s); Spacer(); corner(s) }.padding(.leading, 62).padding(.trailing, trailing).padding(.top, 12)
                Spacer()
            }
            VStack {
                Spacer()
                HStack(alignment: .bottom, spacing: 16) {
                    VStack(alignment: .leading, spacing: 10) {
                        HStack(spacing: 16) { arrow("LEFT", "arrowtriangle.left.fill"); arrow("RIGHT", "arrowtriangle.right.fill") }
                        speedo(s)
                    }
                    Spacer()
                    pedal("BRAKE", "pedal.brake.fill"); pedal("GAS", "pedal.accelerator.fill")
                }.padding(.leading, 62).padding(.trailing, 66).padding(.bottom, 16)
            }
        }
    }
}

struct RootView: View {
    @StateObject private var game: Game
    init(game: @autoclosure @escaping () -> Game = Game(), onExit: (() -> Void)? = nil) { let make = game; _game = StateObject(wrappedValue: { let g = make(); g.onExit = onExit; return g }()) }
    var body: some View {
        ZStack(alignment: .topLeading) {
            GameView(game: game).ignoresSafeArea()
            if !game.hud.isEmpty {
                Text(game.hud).font(.system(size: 12, design: .monospaced)).foregroundColor(.green).padding(6).background(Color.black.opacity(0.45)).padding(.leading, 60).padding(.top, game.driving ? 150 : 8)
                    .onTapGesture(count: 2) { game.nextScene() }
            }
            VStack { Spacer(); HStack { Spacer()
                ForEach(game.driving ? [] : game.inspectingSurface ? [] : game.playerControlledWorld ? (game.freePlay ? ["JUMP", "MELEE", "BOLT", "PUSH", "BURN"] : ["MELEE", "BOLT", "PUSH", "BURN"]) : ["JUMP", "FIRE"], id: \.self) { name in
                    Text(name).font(.system(size: 13, weight: .bold)).foregroundColor(.white).frame(width: game.driving ? 96 : 74, height: game.driving ? 96 : 74).background(Circle().fill(Color.white.opacity(game.driving ? (name == "GAS" ? 0.26 : 0.16) : 0.18)))
                        .gesture(DragGesture(minimumDistance: 0).onChanged { _ in if game.driving { game.pedal(name, true) } else if game.playerControlledWorld && name == "JUMP" { game.worldJump(true) } else if game.playerControlledWorld { game.worldAction(name, held: true) } else if name == "FIRE" { game.fire = true } else { game.jump = true } }
                            .onEnded { _ in if game.driving { game.pedal(name, false) } else if game.playerControlledWorld && name == "JUMP" { game.worldJump(false) } else if game.playerControlledWorld { game.worldAction(name, held: false) } else if name == "FIRE" { game.fire = false } else { game.jump = false } })
                }
            }.padding(.trailing, 70).padding(.bottom, 26) }
            if game.driving { DriveHUDView(model: game.driveHUD, game: game) }
            if game.onExit != nil {
                VStack { HStack { Spacer(); Text("EXIT").font(.system(size: 13, weight: .bold)).foregroundColor(.white).padding(10).background(Capsule().fill(Color.white.opacity(0.18))).onTapGesture { game.exit() } }.padding(.trailing, 70).padding(.top, 10); Spacer() }
            }
        }.statusBarHidden(true)
    }
}
// JSNOW Cells: the test app around the engine (not part of HALLOW). The engine itself is Core, Normals, Prepare and App.

/// Stands in for HALLOW's library around the player: Exit writes the save and pauses, Continue goes on, and the next start of the
/// app begins from the save. Started with -check it does all of this by itself and writes down what happened.
struct LibraryRehearsal: View {
    let game: Game; let work: URL
    @State private var inLibrary = false
    var body: some View {
        ZStack {
            RootView(game: game, onExit: { inLibrary = true })
            if inLibrary {
                Color.black.opacity(0.88).ignoresSafeArea()
                VStack(spacing: 18) {
                    Text("Library").font(.title).foregroundColor(.white)
                    Text(game.savedOnExit ? "Progress saved" : "Nothing new to save").foregroundColor(.white)
                    Text("Continue").font(.headline).foregroundColor(.black).padding(.horizontal, 28).padding(.vertical, 12).background(Capsule().fill(Color.white))
                        .onTapGesture { inLibrary = false; game.resume() }
                }
            }
        }.onAppear { if LaunchArgs.all.contains("-check") { check(started: CACurrentMediaTime()) } }
    }
    private func place() -> [Float] { [game.camera.eye.x, game.camera.eye.y, game.camera.eye.z] }
    private func check(started: Double) {
        let p = game.progress
        // Wait until the rules are running and the player has been put into the level.
        guard p.playing, p.frame > 360, !p.level.isEmpty, simd_length(game.camera.eye) > 0 else {
            if CACurrentMediaTime() - started > 120 { write(["error": "the game did not start within two minutes: \(game.hud)"]); return }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { check(started: started) }
            return
        }
        let r: [String: Any] = ["level": p.level, "startedFromSave": p.fromSave, "placeAtStart": place()]
        game.move = SIMD2<Float>(0, 1)
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) {
            // Let go and stand still before Exit, so the place written into the save is the place read here.
            game.move = .zero
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { leave(r) }
        }
    }
    private func leave(_ start: [String: Any]) {
        var r = start; r["placeAtExit"] = place()
        game.exit()
        let slot = work.appendingPathComponent("home/id1/\(RulesHost.slot).sav")
        r["savedOnExit"] = game.savedOnExit; r["quietAfterExit"] = game.quiet
        r["saveBytes"] = ((try? FileManager.default.attributesOfItem(atPath: slot.path))?[.size] as? Int) ?? 0
        let atPause = game.progress.frame
        DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
            r["framesWhilePaused"] = game.progress.frame - atPause
            inLibrary = false; game.resume()
            DispatchQueue.main.asyncAfter(deadline: .now() + 4) {
                r["framesAfterContinue"] = game.progress.frame - atPause; r["quietWhilePlaying"] = game.quiet; r["levelAfterContinue"] = game.progress.level
                write(r)
            }
        }
    }
    private func write(_ r: [String: Any]) {
        let name = LaunchArgs.all.contains("-fresh") ? "hallow-check-1.json" : "hallow-check-2.json"
        if let d = try? JSONSerialization.data(withJSONObject: r, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: work.appendingPathComponent(name)) }
    }
}

/// Long play without hands, for the five-hour check. The real rules run in one level; a simple automatic player walks, turns, jumps
/// and fires, and starts again when it dies. One line a second records how the phone is doing. The picture is drawn exactly as in
/// normal play. Sound is produced but turned down to nothing, because the run lasts hours.
final class LongPlay {
    private let game: Game; private let minutes: Double; private let level: String; private let folder: URL
    private var timer: Timer?; private var began = 0.0; private var tick = 0; private var seed: UInt64 = 777
    private var lastEye = SIMD3<Float>(0, 0, 0); private var turnLeft: Float = 0; private var jumpTicks = 0; private var deadTicks = 0; private var awayTicks = 0
    private var deaths = 0; private var wasDead = true; private var restarts = 0; private var heatMost = 0; private var batteryStart: Float = -1; private var done = false
    init(game: Game, minutes: Double, level: String, folder: URL) { self.game = game; self.minutes = minutes; self.level = level; self.folder = folder }

    func start() {
        for old in ["longplay-timeline.jsonl", "longplay.json"] { try? FileManager.default.removeItem(at: folder.appendingPathComponent(old)) }
        timer = Timer.scheduledTimer(withTimeInterval: 0.05, repeats: true) { [weak self] _ in self?.beat() }
    }
    private func random() -> Float { seed = seed &* 6364136223846793005 &+ 1442695040888963407; return Float(seed >> 40) / Float(1 << 24) }

    private func beat() {
        guard !done else { return }
        let p = game.progress
        guard p.playing, !p.level.isEmpty else { return }                                  // the rules have not started yet
        // Stay in the chosen level for the whole run: go there at the start, and go back if the player walks out through the exit.
        if p.level != level {
            awayTicks += 1
            if awayTicks % 100 == 1 { game.startLevel(level); if began > 0 { restarts += 1 } }
            if began == 0 { return }
        } else { awayTicks = 0 }
        if began == 0 { began = CACurrentMediaTime(); lastEye = game.camera.eye; batteryStart = UIDevice.current.batteryLevel }
        tick += 1
        let t = game.totals, dead = t.health <= 0
        if dead {
            // Dead: let go, then press fire once a second (the game starts the level again); if that does not help, start the level directly.
            if !wasDead { deaths += 1 }
            deadTicks += 1; game.move = .zero; game.jump = false; game.fire = deadTicks > 40 && deadTicks % 20 < 4
            if deadTicks % 200 == 0 { game.startLevel(level); restarts += 1 }
        } else {
            deadTicks = 0; game.move = SIMD2<Float>(0, 1)
            game.fire = (tick / 20) % 6 == 0                                              // one second of firing in every six
            if jumpTicks > 0 { jumpTicks -= 1 }; game.jump = jumpTicks > 0
            if abs(turnLeft) > 0.01 { let step = max(-9, min(9, turnLeft)); turnLeft -= step; game.look(dx: -step / 0.22, dy: 0) }      // up to 180 degrees a second
        }
        wasDead = dead
        guard tick % 20 == 0 else { return }
        // Once a second: steer, and write one line.
        let eye = game.camera.eye
        if !dead {
            if simd_length(eye - lastEye) < 40 { turnLeft = (90 + random() * 120) * (random() < 0.5 ? -1 : 1); jumpTicks = 6 }       // stuck against something: turn away and hop
            else if random() < 0.25 { turnLeft = (random() - 0.5) * 120 }
        }
        lastEye = eye
        let heat = ProcessInfo.processInfo.thermalState.rawValue; heatMost = max(heatMost, heat)
        let seconds = CACurrentMediaTime() - began
        let line = String(format: "{\"t\":%.2f,\"drawn\":%d,\"shown\":%d,\"late\":%d,\"gpuSeconds\":%.4f,\"gpuFrames\":%d,\"rulesSeconds\":%.4f,\"rulesSteps\":%d,\"heat\":%d,\"battery\":%.2f,\"charging\":%d,\"freeMB\":%d,\"level\":\"%@\",\"health\":%d,\"deaths\":%d,\"restarts\":%d,\"eye\":[%.0f,%.0f,%.0f]}\n",
                          seconds, t.frames, t.shown, t.late, t.gpuSeconds, t.gpuFrames, t.rulesSeconds, t.rulesSteps, heat, UIDevice.current.batteryLevel, UIDevice.current.batteryState.rawValue,
                          Int(os_proc_available_memory() >> 20), p.level, t.health, deaths, restarts, eye.x, eye.y, eye.z)
        let url = folder.appendingPathComponent("longplay-timeline.jsonl")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); h.closeFile() } else { try? line.write(to: url, atomically: true, encoding: .utf8) }
        if seconds >= minutes * 60 {
            done = true; timer?.invalidate(); game.move = .zero; game.fire = false; game.jump = false
            let r: [String: Any] = ["finished": true, "minutesAsked": minutes, "seconds": seconds, "level": level, "deaths": deaths, "levelRestartsByTheTest": restarts, "heatMost": heatMost,
                                    "batteryStart": batteryStart, "batteryEnd": UIDevice.current.batteryLevel, "rulesStepsPerSecond": RulesHost.rate,
                                    "note": "LibreQuake, real rules, automatic player; totals are in the last line of longplay-timeline.jsonl"]
            if let d = try? JSONSerialization.data(withJSONObject: r, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: folder.appendingPathComponent("longplay.json")) }
        }
    }
}

/// The test app. Started with -hallow it opens the player the way HALLOW will: it gets only a folder of game files (as HALLOW downloads
/// them from Telegram) and a work folder; nothing is prepared in advance, so God's Eye prepares each level on the phone.
/// Started with -longplay MINUTES (and -level NAME) it plays by itself and records the phone's state every second.
/// A private developer inbox, separate from the library, Telegram account and game saves.
struct SurfaceInspectionView: View {
    @State private var closed = false
    private static var folder: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("surface-inspection") }
    var body: some View {
        if closed { Text("Scene inspection closed. Open HALLOW normally to return to your library.") }
        else { RootView(game: {
            // CoreDevice's imported inbox is readable but may not be writable by the app.
            // Keep runtime output outside the transferred tree, in an app-created directory.
            let work = Self.folder.deletingLastPathComponent().appendingPathComponent("surface-inspection-results")
            return Game(shipped: Self.folder.appendingPathComponent("input"), work: work)
        }(), onExit: { closed = true }) }
    }
}

@main struct CellsApp: App {
    static let asHallow: (content: URL, work: URL)? = {
        guard LaunchArgs.all.contains("-hallow"), let data = Bundle.main.url(forResource: "Data", withExtension: nil) else { return nil }
        let work = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("hallow-mode"), content = work.appendingPathComponent("downloaded")
        // -fresh: as on the first day. No save, no prepared level, no earlier check result; only the game's files stay.
        if LaunchArgs.all.contains("-fresh") { for old in ["home", "packages", "hallow-check-1.json", "hallow-check-2.json"] { try? FileManager.default.removeItem(at: work.appendingPathComponent(old)) } }
        try? FileManager.default.createDirectory(at: content, withIntermediateDirectories: true)
        if !FileManager.default.fileExists(atPath: content.appendingPathComponent("id1/pak0.pak").path) { try? FileManager.default.copyItem(at: data.appendingPathComponent("id1"), to: content.appendingPathComponent("id1")) }
        return (content, work)
    }()
    static let hallowGame: Game? = asHallow.map { Game(shipped: nil, content: $0.content, work: $0.work, saves: $0.work.appendingPathComponent("home")) }
    static let longPlay: (game: Game, driver: LongPlay)? = {
        let a = LaunchArgs.all
        guard let i = a.firstIndex(of: "-longplay"), i + 1 < a.count, let minutes = Double(a[i + 1]), minutes > 0 else { return nil }
        var level = "lq_e3m1"; if let j = a.firstIndex(of: "-level"), j + 1 < a.count { level = a[j + 1] }
        SoundOut.quiet = !a.contains("-loud")
        let g = Game(); return (g, LongPlay(game: g, minutes: minutes, level: level, folder: g.documents))
    }()
    var body: some Scene {
        WindowGroup {
            if LaunchArgs.all.contains("-inspect-surface") { SurfaceInspectionView() }
            else if LaunchArgs.all.contains("-hallow2") { HallowHome() }
            else if let h = CellsApp.asHallow, let g = CellsApp.hallowGame { LibraryRehearsal(game: g, work: h.work) }
            else if let l = CellsApp.longPlay { RootView(game: l.game).onAppear { l.driver.start() } }
            else { RootView() }
        }
    }
}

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

// MARK: - HALLOW (lean): Telegram as the game's storage. Sign in, upload the game's files, stream them back while playing.
import Security
import TDLibFramework

/// One Telegram account through TDLib's JSON interface. Files go to the account's Saved Messages (private to the user).
final class TelegramLink: ObservableObject {
    static let shared = TelegramLink()
    enum Step { case starting, phone, code, password, ready, failed }
    @Published var step: Step = .starting
    @Published var status = "Connecting to Telegram…"
    @Published var account = ""
    @Published var uploadNote = ""
    @Published var uploading = false
    @Published private(set) var gtaIntakeNote = ""
    @Published private(set) var index: [String: String] = [:]          // file name in the game package -> Telegram remote file id

    private var client: Int32 = 0, started = false, counter = 0, savedChat: Int64 = 0
    private var handlers: [String: ([String: Any]) -> Void] = [:]
    private var pendingUploads: [Int64: String] = [:]                    // temporary message id -> file name
    private var singleUploads: [Int64: (String, (Bool) -> Void)] = [:]    // uploadOne: temporary message id -> file name, completion
    private var rebuiltIndex = false
    /// Each file is sent from a temporary copy that is deleted once Telegram has it, so TDLib cannot later hand the game back from
    /// a local file: every play downloads over the network, as on a phone that never had the game.
    private var uploadCopies: [String: URL] = [:]
    private var uploadQueue: [(name: String, url: URL)] = []
    private var uploadTotal = 0, uploadDoneCount = 0, uploadBytes: Int64 = 0, uploadStarted = 0.0
    private(set) var downloads = 0, downloadBytes: Int64 = 0, downloadSeconds = 0.0
    /// Telegram's notices that it slowed this account's uploads or downloads (non-Premium accounts that move large amounts).
    private(set) var speedLimitNotices = 0
    /// Uploads that went out at once (Telegram takes several files side by side faster than one after another).
    var uploadParallel = 4
    private var uploadsInFlight = 0
    private let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    private var indexURL: URL { documents.appendingPathComponent("telegram-index.json") }
    var playFolder: URL { documents.appendingPathComponent("telegram-play") }

    func start() {
        guard !started else { return }
        started = true
        if let d = try? Data(contentsOf: indexURL), let m = try? JSONSerialization.jsonObject(with: d) as? [String: String] { index = m }
        _ = td_execute("{\"@type\":\"setLogVerbosityLevel\",\"new_verbosity_level\":1}")
        client = td_create_client_id()
        let id = client
        Thread.detachNewThread { [weak self] in
            while true {
                guard let raw = td_receive(1.0) else { continue }
                let text = String(cString: raw)
                guard let data = text.data(using: .utf8), let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { continue }
                if let c = obj["@client_id"] as? Int, c != Int(id) { continue }
                DispatchQueue.main.async { self?.handle(obj) }
            }
        }
        send(["@type": "getOption", "name": "version"])
    }

    func send(_ query: [String: Any], then: (([String: Any]) -> Void)? = nil) {
        var q = query
        if let then { counter += 1; let tag = "q\(counter)"; q["@extra"] = tag; handlers[tag] = then }
        guard let data = try? JSONSerialization.data(withJSONObject: q), let text = String(data: data, encoding: .utf8) else { return }
        td_send(client, text)
    }

    func sendPhone(_ phone: String) { status = "Sending the code…"; send(["@type": "setAuthenticationPhoneNumber", "phone_number": phone.filter { !$0.isWhitespace }], then: failNote) }
    func sendCode(_ code: String) { status = "Checking the code…"; send(["@type": "checkAuthenticationCode", "code": code.filter { $0.isNumber }], then: failNote) }
    func sendPassword(_ password: String) { status = "Checking the password…"; send(["@type": "checkAuthenticationPassword", "password": password], then: failNote) }
    private func failNote(_ r: [String: Any]) { if r["@type"] as? String == "error" { status = "Telegram: " + ((r["message"] as? String) ?? "error") } }

    private func handle(_ o: [String: Any]) {
        if let tag = o["@extra"] as? String, let h = handlers.removeValue(forKey: tag) { h(o); return }
        switch o["@type"] as? String {
        case "updateAuthorizationState":
            if let st = o["authorization_state"] as? [String: Any] { authorization(st) }
        case "updateFile":
            if let f = o["file"] as? [String: Any], let remote = f["remote"] as? [String: Any], uploading {
                let sent = (remote["uploaded_size"] as? Int64) ?? Int64((remote["uploaded_size"] as? Int) ?? 0), size = (f["size"] as? Int64) ?? Int64((f["size"] as? Int) ?? 0)
                if size > 0 { uploadNote = String(format: "Uploading %d of %d: %.1f of %.1f MB", uploadDoneCount + 1, uploadTotal, Double(sent) / 1_048_576, Double(size) / 1_048_576) }
            }
        case "updateSpeedLimitNotification":
            speedLimitNotices += 1
            NSLog("CELLS TELEGRAM speed limit notice upload=%@ count=%lld", (o["is_upload"] as? Bool ?? false) ? "yes" : "no", Int64(speedLimitNotices))
        case "updateMessageSendSucceeded":
            if let old = (o["old_message_id"] as? Int64) ?? (o["old_message_id"] as? Int).map(Int64.init), let single = singleUploads.removeValue(forKey: old) {
                let name = single.0, done = single.1
                if let m = o["message"] as? [String: Any], let c = m["content"] as? [String: Any], let d = c["document"] as? [String: Any], let doc = d["document"] as? [String: Any],
                   let remote = doc["remote"] as? [String: Any], let rid = remote["id"] as? String { index[name] = rid; saveIndex(); NSLog("CELLS TELEGRAM uploaded %@", name) }
                done(true); return
            }
            guard let old = (o["old_message_id"] as? Int64) ?? (o["old_message_id"] as? Int).map(Int64.init), let name = pendingUploads.removeValue(forKey: old) else { return }
            if let m = o["message"] as? [String: Any], let c = m["content"] as? [String: Any], let d = c["document"] as? [String: Any], let doc = d["document"] as? [String: Any],
               let remote = doc["remote"] as? [String: Any], let rid = remote["id"] as? String {
                index[name] = rid; saveIndex(); NSLog("CELLS TELEGRAM uploaded %@", name)
                if let c = uploadCopies.removeValue(forKey: name) { try? FileManager.default.removeItem(at: c) }
                if let s = doc["size"] as? Int { uploadBytes += Int64(s) }
            }
            uploadDoneCount += 1; uploadsInFlight -= 1; uploadNext()
        case "updateMessageSendFailed":
            if let old = (o["old_message_id"] as? Int64) ?? (o["old_message_id"] as? Int).map(Int64.init), let single = singleUploads.removeValue(forKey: old) { single.1(false); return }
            if let old = (o["old_message_id"] as? Int64) ?? (o["old_message_id"] as? Int).map(Int64.init), let name = pendingUploads.removeValue(forKey: old) {
                uploadsInFlight -= 1
                if let c = uploadCopies.removeValue(forKey: name) { try? FileManager.default.removeItem(at: c) }
                uploadNote = "Upload of \(name) failed: \((o["error"] as? [String: Any])?["message"] as? String ?? "error")"; uploading = false; uploadQueue = []
            }
        default: break
        }
    }

    private func authorization(_ st: [String: Any]) {
        switch st["@type"] as? String {
        case "authorizationStateWaitTdlibParameters":
            guard let keys = credentials() else { step = .failed; status = "Telegram app keys are missing from this build"; return }
            let id = keys.0, hash = keys.1
            let root = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("Telegram")
            try? FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
            send(["@type": "setTdlibParameters", "use_test_dc": false, "database_directory": root.appendingPathComponent("database").path, "files_directory": root.appendingPathComponent("files").path,
                  "database_encryption_key": databaseKey().base64EncodedString(), "use_file_database": true, "use_chat_info_database": true, "use_message_database": true,
                  "use_secret_chats": false, "api_id": id, "api_hash": hash, "system_language_code": "en", "device_model": "iPhone",
                  "system_version": ProcessInfo.processInfo.operatingSystemVersionString, "application_version": "1.0"], then: failNote)
        case "authorizationStateWaitPhoneNumber": step = .phone; status = "Sign in to Telegram"
        case "authorizationStateWaitCode": step = .code; status = "Enter the code Telegram sent you"
        case "authorizationStateWaitPassword": step = .password; status = "Enter your two-step verification password"
        case "authorizationStateReady":
            step = .ready; status = "Connected to Telegram"
            NSLog("CELLS TELEGRAM signed in")
            openSaved { [weak self] in
                if LaunchArgs.all.contains("-gta-intake") { self?.beginGTAIntake() }
            }
        case "authorizationStateClosed": step = .failed; status = "Telegram session closed"
        default: break
        }
    }

    /// The account's Saved Messages chat, where the game's files are kept.
    private func openSaved(_ then: @escaping () -> Void) {
        if savedChat != 0 { then(); return }
        send(["@type": "getMe"]) { [weak self] me in
            guard let self else { return }
            guard let uid = (me["id"] as? Int64) ?? (me["id"] as? Int).map(Int64.init) ?? (me["id"] as? NSNumber)?.int64Value else {
                self.uploadNote = "Telegram did not return the account: \(me["message"] as? String ?? "unknown")"; NSLog("CELLS TELEGRAM getMe failed %@", "\(me)"); return
            }
            self.account = [me["first_name"] as? String, me["last_name"] as? String].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " ")
            self.send(["@type": "createPrivateChat", "user_id": uid, "force": false]) { chat in
                self.savedChat = (chat["id"] as? Int64) ?? (chat["id"] as? NSNumber)?.int64Value ?? 0
                NSLog("CELLS TELEGRAM saved messages %@", self.savedChat != 0 ? "open" : "failed: \(chat)")
                if self.savedChat != 0 { then() } else { self.uploadNote = "Could not open Saved Messages" }
            }
        }
    }

    private func credentials() -> (Int32, String)? {
        guard let url = Bundle.main.url(forResource: "Data", withExtension: nil)?.appendingPathComponent("TelegramConfig.plist"), let data = try? Data(contentsOf: url),
              let v = try? PropertyListSerialization.propertyList(from: data, format: nil) as? [String: Any],
              let id = v["api_id"] as? NSNumber, let hash = v["api_hash"] as? String, hash.count == 32 else { return nil }
        return (id.int32Value, hash)
    }

    private func databaseKey() -> Data {
        let base: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "hallow.tdlib", kSecAttrAccount as String: "database"]
        var q = base; q[kSecReturnData as String] = true; var out: CFTypeRef?
        if SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let d = out as? Data { return d }
        var bytes = [UInt8](repeating: 0, count: 32); _ = SecRandomCopyBytes(kSecRandomDefault, bytes.count, &bytes); let d = Data(bytes)
        var add = base; add[kSecValueData as String] = d; add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        SecItemAdd(add as CFDictionary, nil); return d
    }

    /// Forget which files of a game were sent, so the next upload sends them all again (a re-baked game). Done once per launch.
    private var forgotten: Set<String> = []
    func forgetUploads(prefix: String) {
        guard !forgotten.contains(prefix) else { return }
        forgotten.insert(prefix); let n = index.keys.filter { $0.hasPrefix(prefix) }.count
        index = index.filter { !$0.key.hasPrefix(prefix) }; saveIndex(); NSLog("CELLS TELEGRAM forgot %lld uploaded files of %@", Int64(n), prefix)
    }

    private func saveIndex() { if let d = try? JSONSerialization.data(withJSONObject: index, options: [.sortedKeys]) { try? d.write(to: indexURL, options: .atomic) } }

    /// Developer intake only: existing GTA documents are read through this app's
    /// own signed-in account. No upload, deletion or Play readiness is performed.
    private var gtaIntakeStarted = false
    private func beginGTAIntake() {
        guard !gtaIntakeStarted else { return }; gtaIntakeStarted = true
        Task { @MainActor in await recoverGTAInput() }
    }

    @MainActor private func intakeCall(_ query: [String: Any], timeout: Double = 30) async throws -> [String: Any] {
        try await withCheckedThrowingContinuation { continuation in
            counter += 1; let tag = "gta-intake-\(counter)"
            handlers[tag] = { reply in
                if reply["@type"] as? String == "error" {
                    continuation.resume(throwing: GTAIntakeError.invalid("Telegram: \(reply["message"] as? String ?? "request failed")"))
                } else { continuation.resume(returning: reply) }
            }
            var q = query; q["@extra"] = tag; send(q)
            DispatchQueue.main.asyncAfter(deadline: .now() + timeout) { [weak self] in
                guard self?.handlers.removeValue(forKey: tag) != nil else { return }
                continuation.resume(throwing: GTAIntakeError.invalid("Telegram request timed out"))
            }
        }
    }

    @MainActor private func recoverGTAInput() async {
        // Developer copy-to can create an input directory whose owner differs
        // from the app's. Treat that directory as read-only and create all
        // output directly beneath the app-owned Documents directory.
        let inputRoot = documents.appendingPathComponent("GTAIntake", isDirectory: true)
        let root = documents.appendingPathComponent("GTAIntakeOutput", isDirectory: true)
        var result: [String: Any] = ["schema": 1, "status": "INCOMPLETE", "startedUTC": ISO8601DateFormatter().string(from: Date()),
            "game": "GTA5", "messagesSent": 0, "gameplayQualified": false, "gameExecuted": false, "gameAssetsModified": false,
            "scope": "Existing Telegram documents and two bounded source archives for stored-view preparation"]
        func write() { if let data = try? JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys]) { try? data.write(to: root.appendingPathComponent("result.json"), options: .atomic) } }
        do {
            try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
            let requestData = try Data(contentsOf: inputRoot.appendingPathComponent("request.json"))
            let request = try JSONSerialization.jsonObject(with: requestData) as? [String: Any]
            guard let run = request?["runID"] as? String, !run.isEmpty, run.count <= 80,
                  run.utf8.allSatisfy({ (48...57).contains($0) || (65...90).contains($0) || (97...122).contains($0) || $0 == 45 || $0 == 95 }),
                  let request else { throw GTAIntakeError.invalid("Invalid GTA intake request") }
            let mode = request["mode"] as? String ?? "archives"
            guard mode == "archives" || mode == "ranges", !uploading else { throw GTAIntakeError.invalid("Unsupported or busy GTA intake") }
            result["runID"] = run
            let raw = try Data(contentsOf: inputRoot.appendingPathComponent("manifest.json"))
            let digest = SHA256.hash(data: raw).map { String(format: "%02x", $0) }.joined()
            guard request["manifestSHA256"] as? String == digest else { throw GTAIntakeError.invalid("GTA manifest binding changed") }
            let manifest = try GTAStoredManifest.decode(raw)
            result["manifestSHA256"] = digest; result["declaredFiles"] = manifest.files.count
            gtaIntakeNote = "Checking your existing GTA upload in Telegram…"; write()
            let me = try await intakeCall(["@type": "getMe"])
            guard me["@type"] as? String == "user", try GTAIntakeValidation.integer(me["id"]) == manifest.chat,
                  savedChat == manifest.chat else { throw GTAIntakeError.invalid("GTA manifest belongs to a different Telegram account") }
            result["accountMatchesManifest"] = true
            if mode == "ranges" {
                guard let requested = request["ranges"] else { throw GTAIntakeError.invalid("No GTA ranges supplied") }
                let ranges = try JSONDecoder().decode([GTAReadRange].self, from: JSONSerialization.data(withJSONObject: requested))
                try GTAReadRange.validate(ranges, manifest: manifest)
                result["scope"] = "Bounded original archive ranges for actual world-placement and material preparation"
                result["requestedRanges"] = ranges.count; write()
                let output = root.appendingPathComponent(run, isDirectory: true)
                guard !FileManager.default.fileExists(atPath: output.path) else { throw GTAIntakeError.invalid("Use a fresh GTA range run ID") }
                try FileManager.default.createDirectory(at: output, withIntermediateDirectories: false)
                result["recoveredRanges"] = try await recoverGTARanges(ranges, manifest: manifest, output: output)
                result["status"] = "EXISTING_GTA_TELEGRAM_RANGES_RECOVERED_IN_NEW_HALLOW"
                result["finishedUTC"] = ISO8601DateFormatter().string(from: Date()); write()
                gtaIntakeNote = "GTA source ranges recovered for world preparation."
                NSLog("CELLS GTA range intake complete ranges=%lld", Int64(ranges.count))
                return
            }
            guard let hashes = request["selectedArchiveSHA256"] as? [String: String],
                  Set(hashes.keys) == Set(["common.rpf", "x64a.rpf"]) else { throw GTAIntakeError.invalid("Invalid GTA archive request") }
            let parts = manifest.files.flatMap { $0.parts }
            var resolved: [Int64: [String: Any]] = [:]
            for start in stride(from: 0, to: parts.count, by: 100) {
                let group = Array(parts[start..<min(start + 100, parts.count)])
                let reply = try await intakeCall(["@type": "getMessages", "chat_id": manifest.chat, "message_ids": group.map { $0.message }])
                let checked = try GTAIntakeValidation.documents(reply, parts: group, chat: manifest.chat)
                resolved.merge(checked) { first, _ in first }
                result["resolvedParts"] = resolved.count; write()
            }
            let output = root.appendingPathComponent(run, isDirectory: true)
            guard !FileManager.default.fileExists(atPath: output.path) else { throw GTAIntakeError.invalid("Use a fresh GTA intake run ID") }
            try FileManager.default.createDirectory(at: output, withIntermediateDirectories: false)
            var recovered: [[String: Any]] = []
            for name in hashes.keys.sorted() {
                guard let file = manifest.files.first(where: { $0.path == name }), file.size > 0, file.size <= 64 * 1_048_576,
                      file.parts.count == 1, let part = file.parts.first, let document = resolved[part.message] else {
                    throw GTAIntakeError.invalid("Missing bounded GTA archive: \(name)")
                }
                gtaIntakeNote = "Reading \(name) from your GTA upload…"
                let id = try GTAIntakeValidation.integer(document["id"])
                let wasCached = (document["local"] as? [String: Any])?["is_downloading_completed"] as? Bool ?? false
                let downloaded = try await intakeCall(["@type": "downloadFile", "file_id": id, "priority": 8, "offset": 0, "limit": 0, "synchronous": true], timeout: 180)
                guard downloaded["@type"] as? String == "file", try GTAIntakeValidation.integer(downloaded["id"]) == id,
                      try GTAIntakeValidation.integer(downloaded["size"]) == file.size,
                      let local = downloaded["local"] as? [String: Any], local["is_downloading_completed"] as? Bool == true,
                      let path = local["path"] as? String, !path.isEmpty, let expected = hashes[name] else {
                    throw GTAIntakeError.invalid("Telegram did not complete \(name)")
                }
                let destination = output.appendingPathComponent(name), source = URL(fileURLWithPath: path), bytes = file.size
                let actual = try await Task.detached(priority: .utility) {
                    try GTAIntakeValidation.copyArchive(from: source, to: destination, bytes: bytes, expectedSHA256: expected)
                }.value
                recovered.append(["path": name, "bytes": bytes, "sha256": actual, "tdlibAlreadyCached": wasCached])
                result["recoveredArchives"] = recovered; write()
            }
            result["status"] = "EXISTING_GTA_TELEGRAM_INPUT_VERIFIED_IN_NEW_HALLOW"
            result["finishedUTC"] = ISO8601DateFormatter().string(from: Date()); write()
            gtaIntakeNote = "Your GTA upload is connected: \(manifest.files.count) files, \(parts.count) parts. Source archives verified. GTA scene preparation is still required."
            NSLog("CELLS GTA intake complete files=%lld parts=%lld", Int64(manifest.files.count), Int64(parts.count))
        } catch {
            result["error"] = error.localizedDescription; result["finishedUTC"] = ISO8601DateFormatter().string(from: Date()); write()
            gtaIntakeNote = "GTA preparation: \(error.localizedDescription)"; NSLog("CELLS GTA intake stopped %@", error.localizedDescription)
        }
    }

    @MainActor private func recoverGTARanges(_ ranges: [GTAReadRange], manifest: GTAStoredManifest, output: URL) async throws -> [[String: Any]] {
        // Resolve only messages intersecting this request. Retain the exact chat,
        // message and size binding; file IDs alone are session-local references.
        var selected: [Int64: GTAStoredManifest.Part] = [:]
        for range in ranges {
            guard let file = manifest.files.first(where: { $0.path == range.path }) else { throw GTAIntakeError.invalid("Unknown range file") }
            for slice in try range.slices(in: file) { selected[slice.part.message] = slice.part }
        }
        let parts = selected.values.sorted { $0.message < $1.message }
        var resolved: [Int64: [String: Any]] = [:]
        for start in stride(from: 0, to: parts.count, by: 100) {
            let group = Array(parts[start..<min(start + 100, parts.count)])
            let reply = try await intakeCall(["@type": "getMessages", "chat_id": manifest.chat, "message_ids": group.map { $0.message }])
            resolved.merge(try GTAIntakeValidation.documents(reply, parts: group, chat: manifest.chat)) { first, _ in first }
        }
        var recovered: [[String: Any]] = []
        for range in ranges {
            guard let file = manifest.files.first(where: { $0.path == range.path }) else { throw GTAIntakeError.invalid("Unknown range file") }
            gtaIntakeNote = "Reading GTA world data: \(range.path)…"
            var bytes = Data(), sources: [[String: Any]] = []
            for slice in try range.slices(in: file) {
                guard let document = resolved[slice.part.message] else { throw GTAIntakeError.invalid("Unresolved range source") }
                let id = try GTAIntakeValidation.integer(document["id"])
                func available() async throws -> Int64 {
                    let reply = try await intakeCall(["@type": "getFileDownloadedPrefixSize", "file_id": id, "offset": slice.offset])
                    guard reply["@type"] as? String == "fileDownloadedPrefixSize" else { throw GTAIntakeError.invalid("Invalid range availability response") }
                    return try GTAIntakeValidation.integer(reply["size"])
                }
                let before = try await available()
                if before < slice.length {
                    let downloaded = try await intakeCall(["@type": "downloadFile", "file_id": id, "priority": 8,
                        "offset": slice.offset, "limit": slice.length, "synchronous": true], timeout: 180)
                    guard downloaded["@type"] as? String == "file", try GTAIntakeValidation.integer(downloaded["id"]) == id,
                          try GTAIntakeValidation.integer(downloaded["size"]) == slice.part.size else {
                        throw GTAIntakeError.invalid("Range download source changed")
                    }
                }
                guard try await available() >= slice.length else { throw GTAIntakeError.invalid("Requested contiguous GTA range is unavailable") }
                let current = try await intakeCall(["@type": "getFile", "file_id": id])
                guard current["@type"] as? String == "file", try GTAIntakeValidation.integer(current["id"]) == id,
                      try GTAIntakeValidation.integer(current["size"]) == slice.part.size,
                      let local = current["local"] as? [String: Any], let path = local["path"] as? String, !path.isEmpty else {
                    throw GTAIntakeError.invalid("No matching GTA range cache file")
                }
                let initialURL = URL(fileURLWithPath: path)
                let block = try await GTAIntakeValidation.readRangeFollowingMove(
                    from: URL(fileURLWithPath: path), offset: slice.offset, length: slice.length) {
                    // A file can move after getFile; refresh both the source
                    // identity and contiguous-range proof before retrying.
                    let stillAvailable = try await available() >= slice.length
                    let refreshed = try await intakeCall(["@type": "getFile", "file_id": id])
                    guard refreshed["@type"] as? String == "file", try GTAIntakeValidation.integer(refreshed["id"]) == id,
                          try GTAIntakeValidation.integer(refreshed["size"]) == slice.part.size,
                          let local = refreshed["local"] as? [String: Any], let path = local["path"] as? String, !path.isEmpty else {
                        throw GTAIntakeError.invalid("No matching GTA range cache file after move")
                    }
                    if !stillAvailable {
                        guard URL(fileURLWithPath: path) == initialURL, !FileManager.default.fileExists(atPath: path) else {
                            throw GTAIntakeError.invalid("Requested GTA range became unavailable")
                        }
                        return initialURL
                    }
                    return URL(fileURLWithPath: path)
                } repairMissing: {
                    // Reset TDLib's local record only when the same path is
                    // absent and this exact message has a completed remote
                    // copy. The file is confirmed absent immediately before
                    // requesting TDLib's local cache reset.
                    let fresh = try await intakeCall(["@type": "getFile", "file_id": id])
                    guard fresh["@type"] as? String == "file", try GTAIntakeValidation.integer(fresh["id"]) == id,
                          try GTAIntakeValidation.integer(fresh["size"]) == slice.part.size,
                          let local = fresh["local"] as? [String: Any], let latest = local["path"] as? String,
                          URL(fileURLWithPath: latest) == initialURL, latest.hasPrefix("/"),
                          !FileManager.default.fileExists(atPath: latest), local["can_be_downloaded"] as? Bool == true,
                          let remote = fresh["remote"] as? [String: Any], let remoteID = remote["id"] as? String,
                          !remoteID.isEmpty, remote["is_uploading_completed"] as? Bool == true else {
                        throw GTAIntakeError.invalid("Missing GTA cache cannot be safely refreshed")
                    }
                    let cleared = try await intakeCall(["@type": "deleteFile", "file_id": id])
                    guard cleared["@type"] as? String == "ok" else { throw GTAIntakeError.invalid("GTA cache reset failed") }
                    let downloaded = try await intakeCall(["@type": "downloadFile", "file_id": id, "priority": 8,
                        "offset": slice.offset, "limit": slice.length, "synchronous": true], timeout: 180)
                    guard downloaded["@type"] as? String == "file", try GTAIntakeValidation.integer(downloaded["id"]) == id,
                          try GTAIntakeValidation.integer(downloaded["size"]) == slice.part.size,
                          try await available() >= slice.length,
                          let local = downloaded["local"] as? [String: Any], let path = local["path"] as? String, !path.isEmpty else {
                        throw GTAIntakeError.invalid("GTA range could not be downloaded after cache reset")
                    }
                    return URL(fileURLWithPath: path)
                }
                bytes.append(block)
                sources.append(["message": slice.part.message, "partOffset": slice.part.offset, "offset": slice.offset,
                    "length": slice.length, "alreadyAvailable": before >= slice.length])
            }
            guard Int64(bytes.count) == range.length else { throw GTAIntakeError.invalid("Incomplete logical GTA range") }
            let destination = output.appendingPathComponent(range.id + ".bin")
            guard !FileManager.default.fileExists(atPath: destination.path) else { throw GTAIntakeError.invalid("Duplicate GTA range output") }
            try bytes.write(to: destination, options: .atomic)
            let hash = SHA256.hash(data: bytes).map { String(format: "%02x", $0) }.joined()
            recovered.append(["id": range.id, "path": range.path, "offset": range.offset, "length": range.length,
                "sha256": hash, "sources": sources])
            NSLog("CELLS GTA source range %@ bytes=%lld", range.id, range.length)
        }
        return recovered
    }

    /// Every file of a game folder in the app, sent one after another to Saved Messages; names are kept relative to the folder.
    @Published var uploadFinished = false

    func upload(folder: URL, prefix: String) {
        guard step == .ready, !uploading else { NSLog("CELLS TELEGRAM upload refused step=%@ uploading=%@", "\(step)", uploading ? "yes" : "no"); return }
        if savedChat == 0 { uploadNote = "Opening Saved Messages…"; openSaved { [weak self] in self?.upload(folder: folder, prefix: prefix) }; return }
        var files: [(name: String, url: URL)] = []
        if let e = FileManager.default.enumerator(at: folder, includingPropertiesForKeys: [.isRegularFileKey]) {
            for case let u as URL in e where (try? u.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile) == true {
                files.append((name: prefix + u.standardizedFileURL.path.replacingOccurrences(of: folder.standardizedFileURL.path + "/", with: ""), url: u))
            }
        }
        files.sort { $0.name < $1.name }
        uploadQueue = files.filter { index[$0.name] == nil }; uploadTotal = uploadQueue.count; uploadDoneCount = 0; uploadBytes = 0; uploadStarted = CACurrentMediaTime()
        NSLog("CELLS TELEGRAM upload start files=%lld new=%lld folder=%@", Int64(files.count), Int64(uploadQueue.count), folder.path)
        if files.isEmpty, !rebuiltIndex, !index.keys.contains(where: { $0.hasPrefix(prefix) }) {
            // another phone, or this one after a reinstall: the game may already be in Saved Messages
            uploadNote = "Looking for \(folder.lastPathComponent) in Saved Messages…"
            rebuildIndex { [weak self] _ in self?.upload(folder: folder, prefix: prefix) }; return
        }
        if files.isEmpty {
            // the app no longer carries this game (it went to Telegram on an earlier run): play from Telegram
            let have = index.keys.filter { $0.hasPrefix(prefix) }.count
            if have > 0 { uploadNote = "\(have) files of \(folder.lastPathComponent) are already in Telegram"; NSLog("CELLS TELEGRAM upload none here, %lld already in Telegram", Int64(have)); uploadFinished = true; return }
            uploadNote = "No game files found in \(folder.lastPathComponent)"; return
        }
        if uploadQueue.isEmpty { uploadNote = "All \(files.count) files are already in Telegram"; uploadFinished = true; return }
        uploadNote = "Uploading 1 of \(uploadTotal)…"; uploading = true; uploadsInFlight = 0
        for _ in 0..<max(1, uploadParallel) { uploadNext() }
    }

    private func uploadNext() {
        guard !uploadQueue.isEmpty else {
            if uploading, uploadsInFlight <= 0 { uploading = false; uploadFinished = true; let s = CACurrentMediaTime() - uploadStarted
                uploadNote = String(format: "Uploaded %d files, %.1f MB in %.0f s (%.1f MB/s)", uploadDoneCount, Double(uploadBytes) / 1_048_576, s, Double(uploadBytes) / 1_048_576 / max(s, 0.001))
                NSLog("CELLS TELEGRAM upload files=%lld MB=%.1f seconds=%.1f", Int64(uploadDoneCount), Double(uploadBytes) / 1_048_576, s) }
            return
        }
        let (name, original) = uploadQueue.removeFirst()
        let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("hallow-upload", isDirectory: true)
        try? FileManager.default.createDirectory(at: tmp, withIntermediateDirectories: true)
        let copy = tmp.appendingPathComponent(UUID().uuidString + "-" + original.lastPathComponent)
        let url: URL = (try? FileManager.default.copyItem(at: original, to: copy)) != nil ? copy : original
        if url == copy { uploadCopies[name] = copy }
        uploadsInFlight += 1
        send(["@type": "sendMessage", "chat_id": savedChat,
              "input_message_content": ["@type": "inputMessageDocument",
                                        "document": ["@type": "inputDocument", "document": ["@type": "inputFileLocal", "path": url.path], "disable_content_type_detection": true],
                                        "caption": ["@type": "formattedText", "text": "HALLOW · " + name]]]) { [weak self] m in
            guard let self else { return }
            if let id = (m["id"] as? Int64) ?? (m["id"] as? Int).map(Int64.init), m["@type"] as? String == "message" { self.pendingUploads[id] = name }
            else { self.uploadsInFlight -= 1; self.uploadNote = "Upload of \(name) refused: \(m["message"] as? String ?? "error")"; NSLog("CELLS TELEGRAM upload refused %@", "\(m)"); self.uploading = false; self.uploadQueue = [] }
        }
    }

    /// One file sent to Saved Messages outside the game upload (saves). The index learns its name when Telegram confirms it.
    func uploadOne(file: URL, name: String, completion: @escaping (Bool) -> Void) {
        DispatchQueue.main.async {
            guard self.step == .ready else { completion(false); return }
            if self.savedChat == 0 { self.openSaved { [weak self] in self?.uploadOne(file: file, name: name, completion: completion) }; return }
            self.send(["@type": "sendMessage", "chat_id": self.savedChat,
                       "input_message_content": ["@type": "inputMessageDocument",
                                                 "document": ["@type": "inputDocument", "document": ["@type": "inputFileLocal", "path": file.path], "disable_content_type_detection": true],
                                                 "caption": ["@type": "formattedText", "text": "HALLOW · " + name]]]) { [weak self] m in
                if let id = (m["id"] as? Int64) ?? (m["id"] as? Int).map(Int64.init), m["@type"] as? String == "message" { self?.singleUploads[id] = (name, completion) }
                else { NSLog("CELLS TELEGRAM single upload refused %@", name); completion(false) }
            }
        }
    }

    /// Reads Saved Messages back for HALLOW's files (caption "HALLOW · name"), newest first, and adds the ones the index lacks:
    /// a game uploaded from another phone, or saves made there, become playable here. Up to 20 000 messages are read.
    func rebuildIndex(completion: @escaping (Int) -> Void) {
        rebuiltIndex = true
        if savedChat == 0 { openSaved { [weak self] in self?.rebuildIndex(completion: completion) }; return }
        var found = 0, pages = 0
        func page(from: Int64) {
            send(["@type": "getChatHistory", "chat_id": savedChat, "from_message_id": from, "offset": 0, "limit": 100, "only_local": false]) { [weak self] r in
                guard let self = self else { return }
                let list = r["messages"] as? [[String: Any]] ?? []; var last: Int64 = 0
                for m in list {
                    last = (m["id"] as? Int64) ?? (m["id"] as? Int).map(Int64.init) ?? last
                    guard let c = m["content"] as? [String: Any], c["@type"] as? String == "messageDocument", let cap = (c["caption"] as? [String: Any])?["text"] as? String,
                          cap.hasPrefix("HALLOW · "), let doc = (c["document"] as? [String: Any])?["document"] as? [String: Any],
                          let rid = (doc["remote"] as? [String: Any])?["id"] as? String else { continue }
                    let name = String(cap.dropFirst("HALLOW · ".count))
                    if self.index[name] == nil { self.index[name] = rid; found += 1 }
                }
                pages += 1
                if list.isEmpty || last == 0 || pages >= 200 { self.saveIndex(); NSLog("CELLS TELEGRAM index rebuilt found=%lld pages=%lld", Int64(found), Int64(pages)); completion(found) }
                else { page(from: last) }
            }
        }
        page(from: 0)
    }

    /// A file of the game package, downloaded from Telegram (or already in TDLib's cache). Calls back off the main thread.
    func fetch(name: String, completion: @escaping (URL?) -> Void) {
        DispatchQueue.main.async {
            guard let rid = self.index[name] else { DispatchQueue.global().async { completion(nil) }; return }
            let t0 = CACurrentMediaTime()
            self.send(["@type": "getRemoteFile", "remote_file_id": rid, "file_type": ["@type": "fileTypeDocument"]]) { f in
                guard let fid = f["id"] as? Int else { DispatchQueue.global().async { completion(nil) }; return }
                self.send(["@type": "downloadFile", "file_id": fid, "priority": 32, "offset": 0, "limit": 0, "synchronous": true]) { r in
                    let local = r["local"] as? [String: Any]
                    guard let path = local?["path"] as? String, local?["is_downloading_completed"] as? Bool == true else { DispatchQueue.global().async { completion(nil) }; return }
                    self.downloads += 1; self.downloadBytes += Int64((r["size"] as? Int) ?? 0); self.downloadSeconds += CACurrentMediaTime() - t0
                    DispatchQueue.global().async { completion(URL(fileURLWithPath: path)) }
                }
            }
        }
    }

    /// A file of the game package downloaded from Telegram straight into `dest`; TDLib's own copy is then deleted, so the game
    /// takes the phone's storage once (the cache limit counts it once). Calls back off the main thread.
    func fetchInto(name: String, dest: URL, completion: @escaping (Bool) -> Void) {
        DispatchQueue.main.async {
            guard let rid = self.index[name] else { DispatchQueue.global().async { completion(false) }; return }
            let t0 = CACurrentMediaTime()
            self.send(["@type": "getRemoteFile", "remote_file_id": rid, "file_type": ["@type": "fileTypeDocument"]]) { f in
                guard let fid = f["id"] as? Int else { DispatchQueue.global().async { completion(false) }; return }
                self.send(["@type": "downloadFile", "file_id": fid, "priority": 32, "offset": 0, "limit": 0, "synchronous": true]) { r in
                    let local = r["local"] as? [String: Any]
                    guard let path = local?["path"] as? String, local?["is_downloading_completed"] as? Bool == true else { DispatchQueue.global().async { completion(false) }; return }
                    self.downloads += 1; self.downloadBytes += Int64((r["size"] as? Int) ?? 0); self.downloadSeconds += CACurrentMediaTime() - t0
                    DispatchQueue.global().async {
                        try? FileManager.default.removeItem(at: dest)
                        let ok = (try? FileManager.default.copyItem(at: URL(fileURLWithPath: path), to: dest)) != nil
                        DispatchQueue.main.async { self.send(["@type": "deleteFile", "file_id": fid]) }
                        completion(ok)
                    }
                }
            }
        }
    }

    @Published var preloadNote = ""
    /// The loading screen of a streamed level: its regions in the order the route first needs them, into the play cache, until
    /// `budget` bytes, `parallel` at a time. Each region is checked by size and sha256. Regions already in the cache are kept.
    func preloadRegions(game: String, cache: URL, order: [(name: String, bytes: Int, sha256: String)], budget: Int, parallel: Int,
                        completion: @escaping (_ regions: Int, _ bytes: Int, _ alreadyHere: Int, _ failed: Int, _ seconds: Double) -> Void) {
        try? FileManager.default.createDirectory(at: cache, withIntermediateDirectories: true)
        var list: [(name: String, bytes: Int, sha256: String)] = []; var total = 0
        for r in order { if total + r.bytes > budget { break }; list.append(r); total += r.bytes }
        let t0 = CACurrentMediaTime(); var next = 0, running = 0, got = 0, gotBytes = 0, here = 0, failed = 0, finished = false
        NSLog("CELLS TELEGRAM preload start regions=%lld MB=%.1f parallel=%lld", Int64(list.count), Double(total) / 1_048_576, Int64(parallel))
        func finish() {
            guard !finished, next >= list.count, running == 0 else { return }
            finished = true; let s = CACurrentMediaTime() - t0
            NSLog("CELLS TELEGRAM preload regions=%lld MB=%.1f alreadyHere=%lld failed=%lld seconds=%.1f MBps=%.2f speedLimitNotices=%lld", Int64(got), Double(gotBytes) / 1_048_576,
                  Int64(here), Int64(failed), s, Double(gotBytes) / 1_048_576 / max(s, 0.001), Int64(speedLimitNotices))
            completion(got, gotBytes, here, failed, s)
        }
        func pump() {
            while running < max(1, parallel), next < list.count {
                let r = list[next]; next += 1
                let dest = cache.appendingPathComponent(r.name + ".jsnr")
                if let n = (try? FileManager.default.attributesOfItem(atPath: dest.path))?[.size] as? Int, n == r.bytes { here += 1; got += 1; gotBytes += r.bytes; continue }
                running += 1
                fetchInto(name: game + ".stream/regions/" + r.name + ".jsnr", dest: dest) { ok in
                    var good = ok
                    if good, let d = try? Data(contentsOf: dest, options: .alwaysMapped) {
                        good = d.count == r.bytes && SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined() == r.sha256
                    } else { good = false }
                    if !good { try? FileManager.default.removeItem(at: dest) }
                    DispatchQueue.main.async {
                        running -= 1; if good { got += 1; gotBytes += r.bytes } else { failed += 1 }
                        let s = CACurrentMediaTime() - t0
                        self.preloadNote = String(format: "Loading the level from Telegram: %.0f of %.0f MB (%.1f MB/s)", Double(gotBytes) / 1_048_576, Double(total) / 1_048_576, Double(gotBytes) / 1_048_576 / max(s, 0.001))
                        if (got + failed) % 20 == 0 { NSLog("CELLS TELEGRAM preload %lld of %lld MB=%.1f seconds=%.1f", Int64(got + failed), Int64(list.count), Double(gotBytes) / 1_048_576, s) }
                        pump(); finish()
                    }
                }
            }
            finish()
        }
        pump()
    }

    /// The phone that uploaded the files still has them, so TDLib would hand them back without the network. Dropping TDLib's
    /// local copies first makes play download from Telegram for real, as on a phone that never had them.
    func forgetLocalCopies(prefix: String, completion: @escaping () -> Void) {
        let names = index.keys.filter { $0.hasPrefix(prefix) }; var left = names.count; var dropped = 0
        if left == 0 { completion(); return }
        for n in names {
            guard let rid = index[n] else { continue }
            send(["@type": "getRemoteFile", "remote_file_id": rid, "file_type": ["@type": "fileTypeDocument"]]) { f in
                guard let fid = f["id"] as? Int else { left -= 1; if left == 0 { completion() }; return }
                self.send(["@type": "deleteFile", "file_id": fid]) { r in
                    if r["@type"] as? String == "ok" { dropped += 1 }
                    left -= 1; if left == 0 { NSLog("CELLS TELEGRAM local copies dropped %lld of %lld", Int64(dropped), Int64(names.count)); completion() }
                }
            }
        }
    }

    /// Before play: the level's base file and region list come down first (the loading screen); regions follow while playing.
    func preparePlay(game: String, also: [String] = [], completion: @escaping (String?) -> Void) {
        let folder = playFolder.appendingPathComponent(game + ".stream")
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let needed = ["base.jsnw", "manifest.json"] + also; var left = needed.count; var failed: String?
        let t0 = CACurrentMediaTime()
        for n in needed {
            fetch(name: game + ".stream/" + n) { url in
                var problem: String?
                if let url { let dest = folder.appendingPathComponent(n); try? FileManager.default.createDirectory(at: dest.deletingLastPathComponent(), withIntermediateDirectories: true)
                    try? FileManager.default.removeItem(at: dest); do { try FileManager.default.copyItem(at: url, to: dest) } catch { problem = "\(error)" } }
                else { problem = "\(n) is not in Telegram yet" }
                DispatchQueue.main.async { if let problem { failed = problem }; left -= 1
                    if left == 0 { NSLog("CELLS TELEGRAM loading screen files=%lld seconds=%.1f", Int64(needed.count), CACurrentMediaTime() - t0); completion(failed) } }
            }
        }
    }
}

/// SALTLINE's level in Telegram: a few large pack files (the level's regions joined end to end, about 40 MB each) beside its
/// small files, instead of one message for each of 500 regions. packs.json says where each region lies in which pack.
enum LevelPacks {
    struct Entry { let pack: String; let offset: Int; let bytes: Int; let sha256: String }
    static func hex(_ d: Data) -> String { SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined() }

    /// packs.json: the packs in order, and where each region lies.
    static func index(_ url: URL) -> (packs: [String], regions: [String: Entry])? {
        guard let d = try? Data(contentsOf: url), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let list = j["packs"] as? [[String: Any]] else { return nil }
        var packs: [String] = []; var regions: [String: Entry] = [:]
        for p in list {
            guard let name = p["name"] as? String, let rs = p["regions"] as? [[String: Any]] else { return nil }
            packs.append(name)
            for r in rs {
                guard let n = r["name"] as? String, let o = (r["offset"] as? NSNumber)?.intValue, let b = (r["bytes"] as? NSNumber)?.intValue, let h = r["sha256"] as? String else { return nil }
                regions[n] = Entry(pack: name, offset: o, bytes: b, sha256: h)
            }
        }
        return (packs, regions)
    }

    /// A new level, once: every file of the level at `root` (the bake's output on the web) comes to the phone, each region
    /// checked by size and sha256 against the level's manifest; the regions are joined into packs in `folder`, which then
    /// holds exactly what goes to Telegram. Calls back off the main thread with nil, or with what went wrong.
    static func intake(root: URL, folder: URL, progress: @escaping (String) -> Void, completion: @escaping (String?) -> Void) {
        DispatchQueue.global(qos: .userInitiated).async {
            let fm = FileManager.default, tmp = fm.temporaryDirectory.appendingPathComponent("saltline-intake", isDirectory: true)
            try? fm.removeItem(at: folder); try? fm.removeItem(at: tmp)
            do {
                try fm.createDirectory(at: folder.appendingPathComponent("car"), withIntermediateDirectories: true)
                try fm.createDirectory(at: folder.appendingPathComponent("packs"), withIntermediateDirectories: true)
                try fm.createDirectory(at: tmp, withIntermediateDirectories: true)
            } catch { completion("no room for the level: \(error.localizedDescription)"); return }
            func get(_ rel: String, to dest: URL) -> Bool {
                let sem = DispatchSemaphore(value: 0); var ok = false
                URLSession.shared.downloadTask(with: root.appendingPathComponent(rel)) { t, resp, _ in
                    if let t, (resp as? HTTPURLResponse)?.statusCode == 200 { try? fm.removeItem(at: dest); ok = (try? fm.moveItem(at: t, to: dest)) != nil }
                    sem.signal()
                }.resume()
                sem.wait(); return ok
            }
            let small: [(String, Bool)] = [("manifest.json", true), ("base.jsnw", true), ("prefetch-order.json", true), ("openworld-poses.json", true), ("sky.jpg", true), ("sky.json", true),
                                           ("car/car.json", true), ("car/car.bin", true), ("openworld-extras.json", false), ("openworld.rules", false)]
            for (rel, must) in small {
                progress("Fetching the new level: \(rel)")
                if !get(rel, to: folder.appendingPathComponent(rel)), must { completion("\(rel) did not arrive"); return }
            }
            // the car's pictures, named in car.json
            if let text = try? String(contentsOf: folder.appendingPathComponent("car/car.json"), encoding: .utf8), let rx = try? NSRegularExpression(pattern: "\"([A-Za-z0-9_.-]+\\.(?:jpg|png))\"") {
                var seen: Set<String> = []
                for m in rx.matches(in: text, range: NSRange(text.startIndex..., in: text)) {
                    if let r = Range(m.range(at: 1), in: text) { let n = String(text[r]); if seen.insert(n).inserted { _ = get("car/" + n, to: folder.appendingPathComponent("car/" + n)) } }
                }
            }
            guard let md = try? Data(contentsOf: folder.appendingPathComponent("manifest.json")), let mj = try? JSONSerialization.jsonObject(with: md) as? [String: Any],
                  let regs = mj["regions"] as? [String: [String: Any]], !regs.isEmpty,
                  let od = try? Data(contentsOf: folder.appendingPathComponent("prefetch-order.json")), let oj = try? JSONSerialization.jsonObject(with: od) as? [String: Any],
                  let order = oj["order"] as? [[String: Any]] else { completion("the level's manifest cannot be read"); return }
            // in the order the route first needs them, then any that order leaves out
            var names: [String] = order.compactMap { $0["name"] as? String }.filter { regs[$0] != nil }
            let listed = Set(names); names += regs.keys.filter { !listed.contains($0) }.sorted()
            func size(_ n: String) -> Int { (regs[n]?["bytes"] as? NSNumber)?.intValue ?? -1 }
            let total = names.reduce(0) { $0 + max(0, size($1)) }
            let lock = NSLock(); var done = 0, doneBytes = 0; var bad: String?
            let gate = DispatchSemaphore(value: 8), group = DispatchGroup()
            for n in names {
                gate.wait()
                lock.lock(); let stop = bad != nil; lock.unlock()
                if stop { gate.signal(); break }
                group.enter()
                DispatchQueue.global(qos: .userInitiated).async {
                    let want = size(n), sha = regs[n]?["sha256"] as? String ?? "", dest = tmp.appendingPathComponent(n + ".jsnr")
                    var good = false, tries = 0
                    while !good, tries < 3 {
                        tries += 1
                        if get("regions/" + n + ".jsnr", to: dest), let d = try? Data(contentsOf: dest, options: .alwaysMapped) { good = d.count == want && hex(d) == sha }
                    }
                    lock.lock(); if good { done += 1; doneBytes += want } else if bad == nil { bad = n }; let a = done, b = doneBytes; lock.unlock()
                    if a % 10 == 0 { progress(String(format: "Fetching the new level: %d of %d files, %.0f of %.0f MB", a, names.count, Double(b) / 1_048_576, Double(total) / 1_048_576)) }
                    gate.signal(); group.leave()
                }
            }
            group.wait()
            if let bad { completion("region \(bad) did not arrive intact"); return }
            progress("Packing the level for Telegram…")
            var packs: [[String: Any]] = []; var current = Data(); var entries: [[String: Any]] = []; let limit = 40 * 1_048_576
            func flush() -> Bool {
                if entries.isEmpty { return true }
                let name = String(format: "pack%03d.bin", packs.count)
                do { try current.write(to: folder.appendingPathComponent("packs/" + name)) } catch { return false }
                packs.append(["name": name, "bytes": current.count, "regions": entries]); current = Data(); entries = []; return true
            }
            for n in names {
                guard let d = try? Data(contentsOf: tmp.appendingPathComponent(n + ".jsnr")) else { completion("region \(n) was lost while packing"); return }
                if current.count > 0, current.count + d.count > limit, !flush() { completion("no room to pack the level"); return }
                entries.append(["name": n, "offset": current.count, "bytes": d.count, "sha256": regs[n]?["sha256"] as? String ?? ""]); current.append(d)
            }
            if !flush() { completion("no room to pack the level"); return }
            guard let pj = try? JSONSerialization.data(withJSONObject: ["packs": packs], options: [.sortedKeys]), (try? pj.write(to: folder.appendingPathComponent("packs.json"))) != nil else { completion("packs.json could not be written"); return }
            try? fm.removeItem(at: tmp)
            NSLog("CELLS TELEGRAM intake regions=%lld MB=%.1f packs=%lld", Int64(names.count), Double(total) / 1_048_576, Int64(packs.count))
            completion(nil)
        }
    }

    /// The level's regions out of Telegram into the play cache: each pack whose regions are not all in the cache is downloaded,
    /// cut into its regions (each checked by size and sha256) and deleted again. Calls back on the main thread.
    static func unpack(tg: TelegramLink, game: String, index url: URL, cache: URL, note: @escaping (String) -> Void,
                       completion: @escaping (_ failed: Int, _ megabytes: Double, _ seconds: Double) -> Void) {
        guard let ix = index(url) else { completion(-1, 0, 0); return }
        try? FileManager.default.createDirectory(at: cache, withIntermediateDirectories: true)
        let t0 = CACurrentMediaTime()
        DispatchQueue.global(qos: .userInitiated).async {
            let fm = FileManager.default, lock = NSLock(); var failed = 0, bytes = 0, packsDone = 0
            let byPack = Dictionary(grouping: ix.regions, by: { $0.value.pack })
            let gate = DispatchSemaphore(value: 4), group = DispatchGroup()
            for pack in ix.packs {
                let missing = (byPack[pack] ?? []).filter { r in ((try? fm.attributesOfItem(atPath: cache.appendingPathComponent(r.key + ".jsnr").path))?[.size] as? Int) != r.value.bytes }
                if missing.isEmpty { lock.lock(); packsDone += 1; lock.unlock(); continue }
                gate.wait(); group.enter()
                let tmp = fm.temporaryDirectory.appendingPathComponent("saltline-" + UUID().uuidString + "-" + pack)
                tg.fetchInto(name: game + ".stream/packs/" + pack, dest: tmp) { ok in
                    var lost = 0, got = 0
                    if ok, let d = try? Data(contentsOf: tmp, options: .alwaysMapped) {
                        for r in missing {
                            let e = r.value
                            if e.offset >= 0, e.offset + e.bytes <= d.count {
                                let part = d.subdata(in: e.offset..<(e.offset + e.bytes))
                                if hex(part) == e.sha256, (try? part.write(to: cache.appendingPathComponent(r.key + ".jsnr"))) != nil { got += e.bytes } else { lost += 1 }
                            } else { lost += 1 }
                        }
                    } else { lost = missing.count }
                    try? fm.removeItem(at: tmp)
                    lock.lock(); failed += lost; bytes += got; packsDone += 1; let k = packsDone, b = bytes; lock.unlock()
                    let s = CACurrentMediaTime() - t0
                    DispatchQueue.main.async { note(String(format: "Loading the level from Telegram: pack %d of %d, %.0f MB (%.1f MB/s)", k, ix.packs.count, Double(b) / 1_048_576, Double(b) / 1_048_576 / max(s, 0.001))) }
                    gate.signal(); group.leave()
                }
            }
            group.wait()
            let s = CACurrentMediaTime() - t0
            NSLog("CELLS TELEGRAM packs MB=%.1f failed=%lld seconds=%.1f", Double(bytes) / 1_048_576, Int64(failed), s)
            DispatchQueue.main.async { completion(failed, Double(bytes) / 1_048_576, s) }
        }
    }

    /// One region for the play cache while playing (it was pushed out of the cache, or its pack failed on the loading screen).
    static func one(tg: TelegramLink, game: String, name: String, entry e: Entry, dest: URL, done: @escaping (Bool) -> Void) {
        let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("saltline-" + UUID().uuidString + "-" + e.pack)
        tg.fetchInto(name: game + ".stream/packs/" + e.pack, dest: tmp) { ok in
            var good = false
            if ok, let d = try? Data(contentsOf: tmp, options: .alwaysMapped), e.offset >= 0, e.offset + e.bytes <= d.count {
                let part = d.subdata(in: e.offset..<(e.offset + e.bytes))
                try? FileManager.default.removeItem(at: dest); good = hex(part) == e.sha256 && (try? part.write(to: dest)) != nil
            }
            try? FileManager.default.removeItem(at: tmp); done(good)
        }
    }
}

/// HALLOW's first screen in this build: sign in, put the test game into Telegram, play it from Telegram.
struct HallowHome: View {
    @ObservedObject var tg = TelegramLink.shared
    @State private var phone = ""; @State private var code = ""; @State private var password = ""
    @State private var playing = false; @State private var note = ""; @State private var importing = false
    @State private var lookedInSaved = false
    private let statusTick = Timer.publish(every: 2, on: .main, in: .common).autoconnect()
    var body: some View {
        if playing { RootView(onExit: { playing = false }) }
        else {
            ZStack {
                Color.black.ignoresSafeArea()
                ScrollView {
                    VStack(alignment: .leading, spacing: 14) {
                        Text("HALLOW").font(.largeTitle.bold()).foregroundColor(.white)
                        Button("Import a game you own (Witcher 3 from its GOG installer)") { importing = true }.buttonStyle(.bordered)
                        Text(tg.status).foregroundColor(.gray)
                        if !tg.gtaIntakeNote.isEmpty { Text(tg.gtaIntakeNote).foregroundColor(.white) }
                        switch tg.step {
                        case .phone:
                            TextField("Phone number with country code, for example +91 98…", text: $phone).keyboardType(.phonePad).textFieldStyle(.roundedBorder)
                            Button("Send code") { tg.sendPhone(phone) }.buttonStyle(.borderedProminent)
                        case .code:
                            TextField("Code", text: $code).keyboardType(.numberPad).textFieldStyle(.roundedBorder)
                            Button("Sign in") { tg.sendCode(code) }.buttonStyle(.borderedProminent)
                        case .password:
                            SecureField("Two-step verification password", text: $password).textFieldStyle(.roundedBorder)
                            Button("Continue") { tg.sendPassword(password) }.buttonStyle(.borderedProminent)
                        case .ready:
                            Text("Signed in as \(tg.account)").foregroundColor(.white)
                            Text("Test game in Telegram: \(tg.index.keys.filter { $0.hasPrefix(game + ".stream/") }.count) files").foregroundColor(.gray)
                            Button(tg.uploading ? "Uploading…" : "Put the test game into Telegram") { upload() }.buttonStyle(.borderedProminent).disabled(tg.uploading)
                            Text(tg.uploadNote).foregroundColor(.white)
                            Button("Play the test game from Telegram") { play() }.buttonStyle(.bordered).disabled(tg.uploading)
                            Text(note).foregroundColor(.white)
                            if !tg.preloadNote.isEmpty { Text(tg.preloadNote).foregroundColor(.white) }
                        case .starting:
                            ProgressView().tint(.white)
                        case .failed:
                            Text("Telegram is not available in this build.").foregroundColor(.red)
                        }
                    }.padding(28)
                }
            }
            .sheet(isPresented: $importing) { ImportView() }
            .onAppear { if driving { try? FileManager.default.removeItem(at: documentsFolder.appendingPathComponent("drive-status.json")) }; tg.start(); if auto, tg.step == .ready { upload() } }
            .onReceive(statusTick) { _ in if driving { writeStatus() } }
            .onChange(of: tg.step) { step in if auto, step == .ready { upload() } }
            .onChange(of: tg.uploadFinished) { done in if auto, done { play() } }
        }
    }

    private var auto: Bool { LaunchArgs.all.contains("-autoplay") }
    /// -game NAME: any game baked by scene_bake.py (its folder Data/NAME.stream); -brutal: the brutal test; -ow: the
    /// Witcher-profile open world; otherwise the Proving Ground in Sponza.
    private var game: String {
        let a = LaunchArgs.all
        if let i = a.firstIndex(of: "-game"), i + 1 < a.count { return a[i + 1] }
        return a.contains("-brutal") ? "brutal" : a.contains("-ow") ? "openworld" : "sponza"
    }
    /// A game from scene_bake.py, which always writes prefetch-order.json.
    private var named: Bool { LaunchArgs.all.contains("-game") }

    /// SALTLINE (-drive): the level is kept in Telegram and nowhere else.
    private var driving: Bool { LaunchArgs.all.contains("-drive") }
    private var documentsFolder: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0] }
    private var intakeFolder: URL { documentsFolder.appendingPathComponent("telegram-intake/" + game + ".stream") }
    /// Where things stand, for whoever started the app from the Mac (Documents/tg-status.json, every 2 s until play starts).
    private func writeStatus() {
        let prefix = game + ".stream/"
        let st: [String: Any] = ["step": "\(tg.step)", "status": tg.status, "note": note, "upload": tg.uploadNote, "preload": tg.preloadNote, "uploading": tg.uploading,
                                 "filesInTelegram": tg.index.keys.filter { $0.hasPrefix(prefix) }.count, "game": game, "playing": playing]
        if let d = try? JSONSerialization.data(withJSONObject: st, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documentsFolder.appendingPathComponent("tg-status.json")) }
    }
    /// If Saved Messages does not hold all of this level yet, it is brought once from the bake's output (-intake URL), checked,
    /// packed and uploaded; play() then deletes the phone's own copy. Otherwise nothing is fetched from anywhere but Telegram.
    private func saltlineStore() {
        let prefix = game + ".stream/", a = LaunchArgs.all, folder = intakeFolder
        let inTelegram = Set(tg.index.keys.filter { $0.hasPrefix(prefix) }.map { String($0.dropFirst(prefix.count)) })
        if inTelegram.isEmpty, !lookedInSaved { lookedInSaved = true; note = "Looking for this level in Saved Messages…"; tg.rebuildIndex { _ in DispatchQueue.main.async { saltlineStore() } }; return }
        func send() { note = "Putting the level into Telegram…"; tg.upload(folder: folder, prefix: prefix) }
        func bring() {
            if FileManager.default.fileExists(atPath: folder.appendingPathComponent("packs.json").path) { send(); return }     // packed on an earlier run; its upload was cut short
            guard let i = a.firstIndex(of: "-intake"), i + 1 < a.count, let root = URL(string: a[i + 1]) else { note = "This level is not in Telegram yet, and no -intake address was given"; return }
            note = "Fetching the new level…"
            LevelPacks.intake(root: root, folder: folder, progress: { s in DispatchQueue.main.async { note = s } }) { problem in
                DispatchQueue.main.async {
                    if let problem { note = "The level could not be fetched: \(problem)"; NSLog("CELLS TELEGRAM intake failed %@", problem); return }
                    send()
                }
            }
        }
        // all there already? The list of packs is read from Telegram's own packs.json
        if inTelegram.contains("packs.json"), inTelegram.contains("base.jsnw"), inTelegram.contains("manifest.json") {
            tg.fetch(name: prefix + "packs.json") { url in
                let packs = url.flatMap { LevelPacks.index($0) }?.packs ?? []
                DispatchQueue.main.async {
                    if !packs.isEmpty, packs.allSatisfy({ inTelegram.contains("packs/" + $0) }) {
                        note = "This level is in Telegram (\(inTelegram.count) files)"; NSLog("CELLS TELEGRAM level already stored files=%lld", Int64(inTelegram.count))
                        if tg.uploadFinished { play() } else { tg.uploadFinished = true }
                    } else { bring() }
                }
            }
            return
        }
        bring()
    }

    private func upload() {
        if driving { saltlineStore(); return }
        if LaunchArgs.all.contains("-reupload") { tg.forgetUploads(prefix: game + ".stream/") }      // a new bake of the same game: send it again
        // a game baked by scene_bake.py ships in Data/games/NAME.stream (the project copies that whole folder); the test worlds in Data/
        if let data = Bundle.main.url(forResource: "Data", withExtension: nil) {
            let own = data.appendingPathComponent("games/" + game + ".stream")
            tg.upload(folder: FileManager.default.fileExists(atPath: own.path) ? own : data.appendingPathComponent(game + ".stream"), prefix: game + ".stream/")
        }
    }

    private func play() {
        note = "Downloading the start of the level from Telegram…"; NSLog("CELLS TELEGRAM play requested")
        let game = self.game, ow = game != "sponza"
        // the brutal test: a level bigger than the phone's 1 GB cache. The loading screen fills the cache with the regions the
        // route needs first (prefetch-order.json), up to -preload-mb (default 985); the rest stream while playing.
        let preload = game == "brutal" || named
        var extra: [String] = []
        if driving {
            let prefix = game + ".stream/", fm = FileManager.default
            // just uploaded: every file must be in Telegram before the phone's own copy goes
            if let e = fm.enumerator(at: intakeFolder, includingPropertiesForKeys: [.isRegularFileKey]) {
                var missing: [String] = []
                for case let u as URL in e where (try? u.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile) == true {
                    let n = u.standardizedFileURL.path.replacingOccurrences(of: intakeFolder.standardizedFileURL.path + "/", with: ""); if tg.index[prefix + n] == nil { missing.append(n) }
                }
                if !missing.isEmpty { note = "\(missing.count) files did not reach Telegram (\(missing[0])…); open the game again to send them"; NSLog("CELLS TELEGRAM upload incomplete missing=%lld", Int64(missing.count)); return }
                try? fm.removeItem(at: intakeFolder)
            }
            extra = tg.index.keys.filter { $0.hasPrefix(prefix) && !$0.contains("/packs/") && !$0.contains("/regions/") }.map { String($0.dropFirst(prefix.count)) }.filter { $0 != "base.jsnw" && $0 != "manifest.json" }
        } else {
            if ow { extra = ["actors.pga", "skins.pgs", "openworld.rules", "openworld-extras.json", "openworld-poses.json"] }
            if preload { extra.append("prefetch-order.json") }
        }
        let also = extra
        tg.forgetLocalCopies(prefix: game + ".stream/") {
            tg.preparePlay(game: game, also: also) { failed in
                if let failed { note = "Cannot play yet: \(failed)"; NSLog("CELLS TELEGRAM play failed %@", failed); return }
                let given = LaunchArgs.all
                func number(_ flag: String, _ fallback: Double) -> Double { if let i = given.firstIndex(of: flag), i + 1 < given.count, let v = Double(given[i + 1]) { return v }; return fallback }
                let cacheMB = preload ? number("-preload-mb", 985) : (game == "brutal" ? 300 : 150)
                func start() {
                    NSLog("CELLS TELEGRAM play starts")
                    // the long step's length and resolution come from the launch options (-minutes N, -sustain-half), so a test can be chosen without a new build
                    var minutes = "5"
                    if let i = given.firstIndex(of: "-minutes"), i + 1 < given.count { minutes = given[i + 1] }
                    let me: String = CommandLine.arguments.first ?? "app"
                    if driving {
                        var a: [String] = [me, "-drive", "-pack", game + "-streamed", "-only", "-telegram", "-cache-mb", String(Int(cacheMB))]
                        for flag in ["-autodrive", "-no-mirror-cube", "-metalfx", "-no-post", "-split", "-loud", "-silent", "-no-road-cube", "-no-traffic", "-debug-hud", "-no-aa", "-rt"] where given.contains(flag) { a.append(flag) }
                        for flag in ["-crawl", "-start", "-start-m", "-copies", "-cam", "-stone-reach", "-plant-reach", "-reach", "-msaa", "-screen-scale", "-render-scale"] {
                            if let i = given.lastIndex(of: flag), i + 1 < given.count { a += [flag, given[i + 1]] }
                        }
                        for flag in given where flag.hasPrefix("-no-car-") || flag.hasPrefix("-car-") || flag == "-no-wheel-smear" || flag.hasPrefix("-no-alive") { a.append(flag) }      // how the live car is drawn (DriveRenderer.Fx)
                        LaunchArgs.all = a
                    }
                    else if ow {
                        var a: [String] = [me, "-pack", game + "-streamed", "-only"]
                        a.append(given.contains("-interactive-ow") ? "-interactive-ow" : "-bench")
                        if given.contains("-game") { a += ["-game", game] }
                        if !preload { a.append("-cold") }
                        a += ["-telegram", "-ow", "-minutes", "0", "-skip-prepare", "-cache-mb", String(Int(cacheMB))]
                        if let i = given.firstIndex(of: "-soak-minutes"), i + 1 < given.count { a += ["-soak-minutes", given[i + 1]] }      // the long heat test
                        for flag in ["-free", "-no-metalfx", "-gpu-probe", "-gpu-ramp"] where given.contains(flag) { a.append(flag) }                                  // walk anywhere; MetalFX off
                        if let i = given.firstIndex(of: "-render-scale"), i + 1 < given.count { a += ["-render-scale", given[i + 1]] }
                        LaunchArgs.all = a
                    }
                    else {
                        var a: [String] = [me, "-bench", "-pack", "sponza-streamed", "-only", "-cold", "-telegram", "-minutes", minutes, "-skip-prepare", "-pg"]
                        if given.contains("-sustain-half") { a.append("-sustain-half") }
                        LaunchArgs.all = a
                    }
                    playing = true
                }
                guard preload else { start(); return }
                if driving {       // the whole level out of its packs into the play cache (what is there already stays), then drive
                    let cache = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("streamed/" + game)
                    if given.contains("-cold") { try? FileManager.default.removeItem(at: cache) }
                    note = "Loading the level from Telegram…"
                    LevelPacks.unpack(tg: tg, game: game, index: tg.playFolder.appendingPathComponent(game + ".stream/packs.json"), cache: cache, note: { s in tg.preloadNote = s }) { failed, mb, s in
                        if failed != 0 { note = failed < 0 ? "The level's pack list is missing in Telegram" : "\(failed) parts of the level did not arrive; they are fetched while driving"
                            NSLog("CELLS TELEGRAM packs incomplete failed=%lld", Int64(failed)); if failed < 0 { return } }
                        start()
                    }
                    return
                }
                let folder = tg.playFolder.appendingPathComponent(game + ".stream")
                guard let d = try? Data(contentsOf: folder.appendingPathComponent("prefetch-order.json")), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
                      let list = j["order"] as? [[String: Any]] else { note = "Cannot play yet: prefetch-order.json is damaged"; NSLog("CELLS TELEGRAM play failed prefetch order"); return }
                let order = list.compactMap { e -> (name: String, bytes: Int, sha256: String)? in
                    guard let n = e["name"] as? String, let b = (e["bytes"] as? NSNumber)?.intValue, let h = e["sha256"] as? String else { return nil }; return (n, b, h) }
                let cache = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("streamed/" + game)
                if given.contains("-cold") { try? FileManager.default.removeItem(at: cache) }
                note = "Loading the level from Telegram…"
                tg.preloadRegions(game: game, cache: cache, order: order, budget: Int(cacheMB * 1_048_576), parallel: Int(number("-preload-parallel", 8))) { _, _, _, failed, _ in
                    if failed > 0 { NSLog("CELLS TELEGRAM preload had %lld failed regions; they stream while playing", Int64(failed)) }
                    start()
                }
            }
        }
    }
}

// MARK: - Open world: the Witcher-profile test (Experiments/ProvingGround/world, sim/ow_sim.cpp)

/// The open-world rules on the phone, 60 steps a second: the population that comes and goes round the player, fights, animals,
/// carts, signs. Ground, obstacles and road come from openworld.rules; the level mesh from the package.
/// The steps run on their own thread, never on the thread that draws: each frame takes what the last batch of steps produced
/// (people, events, statistics, sun and sky light at their places) and, if that batch is done, starts the next one. A batch
/// is at most 4 steps; when the rules fall behind, time is dropped (the world slows for a moment) instead of piling up.
final class OpenWorld {
    let world: OpaquePointer
    private(set) var draws: [PGDraw] = []
    private(set) var newEvents: [OWEvent] = []
    private var accumulator = 0.0, last = 0.0
    private var transferringState = false // drawing thread; work stays on rulesQueue
    // owned by the rules thread
    private let rulesQueue = DispatchQueue(label: "hallow.openworld.rules", qos: .userInteractive)
    private var buffer = [PGDraw](repeating: PGDraw(), count: 4096)
    private var eventBuffer = [OWEvent](repeating: OWEvent(), count: 512); private var seq: Int64 = 0
    // handed from the rules thread to the drawing thread
    private let shareLock = NSLock()
    private var busy = false, sharedDraws: [PGDraw] = [], sharedEvents: [OWEvent] = [], sharedStats = OWStats(), sharedLight: [Int: SIMD2<Float>] = [:]
    private var sharedSteps = 0, sharedBatchMaxMs = 0.0, sharedDroppedSteps = 0
    private var sharedError: String?
    private var statsSnapshot = OWStats(), lightSnapshot: [Int: SIMD2<Float>] = [:]
    /// Steps done so far (as of the last finished batch).
    var stepsDone: Int { shareLock.lock(); defer { shareLock.unlock() }; return sharedSteps }
    var inputError: String? { shareLock.lock(); defer { shareLock.unlock() }; return sharedError }
    /// Called on the drawing thread when resuming; time away is not simulation debt.
    func resetClock() { last = 0; accumulator = 0 }
    /// The longest batch of steps (ms) since the last call, and the steps dropped because the rules fell behind.
    func takeBatchStats() -> (maxMs: Double, dropped: Int) { shareLock.lock(); defer { shareLock.unlock() }; let r = (sharedBatchMaxMs, sharedDroppedSteps); sharedBatchMaxMs = 0; return r }
    let fires: [SIMD3<Float>]; let chimneys: [SIMD3<Float>]
    let toSun: SIMD3<Float>
    let brutal: Bool
    private var lightCache: [Int: SIMD2<Float>] = [:]

    init(pack: Pack, rules: URL, extras: URL) throws {
        let r = try Data(contentsOf: rules)
        let v2 = r.prefix(4) == Data("OWR2".utf8)          // OWR2: the brutal test, with a boss and a bigger population
        guard r.count > 92, r.prefix(4) == Data("OWR1".utf8) || v2 else { throw PackError(description: "\(rules.lastPathComponent) is not an open-world rules file") }
        brutal = v2
        let x = try JSONSerialization.jsonObject(with: Data(contentsOf: extras)) as? [String: Any] ?? [:]
        func points(_ k: String) -> [SIMD3<Float>] { (x[k] as? [[NSNumber]] ?? []).compactMap { $0.count >= 3 ? SIMD3($0[0].floatValue, $0[1].floatValue, $0[2].floatValue) : nil } }
        fires = points("fires"); chimneys = points("smoke")
        let s = (x["sunTravels"] as? [NSNumber] ?? [0.52, 0.42, -0.74]).map { $0.floatValue }; toSun = simd_normalize(-SIMD3(s[0], s[1], s[2]))
        var made: OpaquePointer?
        r.withUnsafeBytes { raw in
            let n = raw.baseAddress!.advanced(by: 4).assumingMemoryBound(to: Int32.self); let f = raw.baseAddress!.advanced(by: 36).assumingMemoryBound(to: Float.self)
            var c = OWConfig()
            c.hnx = n[1]; c.hny = n[2]; c.obstacleCount = n[3]; c.boxCount = n[4]; c.roadCount = n[5]; c.townFrom = n[6]; c.townTo = n[7]
            c.hox = f[0]; c.hoy = f[1]; c.hstep = f[2]; c.waterLevel = f[3]; c.swampX = f[4]; c.swampY = f[5]; c.swampR = f[6]; c.campX = f[7]; c.campY = f[8]
            c.merchantX = f[9]; c.merchantY = f[10]; c.merchantYaw = f[11]; c.spawnX = f[12]; c.spawnY = f[13]
            if v2 { c.bossX = f[14]; c.bossY = f[15] }
            var a = f.advanced(by: (v2 ? 16 : 14) + Int(n[0]) * 9)
            c.height = UnsafePointer(a); a = a.advanced(by: Int(n[1]) * Int(n[2])); c.obstacles = UnsafePointer(a); a = a.advanced(by: Int(n[3]) * 3)
            c.boxes = UnsafePointer(a); a = a.advanced(by: Int(n[4]) * 6); c.road = UnsafePointer(a)
            c.seed = 7; c.humans = v2 ? 520 : 160; c.animals = v2 ? 120 : 48; c.carts = v2 ? 12 : 6; c.props = v2 ? 60 : 36
            c.triangleCount = Int32(pack.triangles)
            pack.mesh.withUnsafeBytes { mesh in c.triangles = mesh.baseAddress?.assumingMemoryBound(to: Float.self); made = ow_create(&c) }
        }
        guard let w = made else { throw PackError(description: "open-world rules: " + String(cString: pg_error())) }
        world = w
        var st = OWStats(); ow_stats(w, &st); sharedStats = st; statsSnapshot = st      // before any step: the first population
    }

    deinit { ow_destroy(world) }      // a running batch holds the world, so this never runs during one

    /// Queue after any in-flight batch. No later inputs may pass this boundary
    /// until the snapshot/restore callback has returned to the drawing thread.
    func checkpoint(completion: @escaping (Result<Data, PackError>) -> Void) {
        guard !transferringState else { completion(.failure(PackError(description: "world save already in progress"))); return }
        transferringState = true
        rulesQueue.async { [self] in
            let n = ow_checkpoint_size(world)
            var result: Result<Data, PackError>
            if n > 0 && n <= 2 * 1024 * 1024 {
                var data = Data(count: Int(n))
                let written = data.withUnsafeMutableBytes { ow_checkpoint_write(world, $0.bindMemory(to: UInt8.self).baseAddress, n) }
                result = written == n ? .success(data) : .failure(PackError(description: String(cString: pg_error())))
            } else { result = .failure(PackError(description: String(cString: pg_error()))) }
            DispatchQueue.main.async { [self] in transferringState = false; resetClock(); completion(result) }
        }
    }

    func restoreCheckpoint(_ data: Data, completion: @escaping (Result<Void, PackError>) -> Void) {
        guard !transferringState, !data.isEmpty, data.count <= 2 * 1024 * 1024 else {
            completion(.failure(PackError(description: "invalid world checkpoint or transfer in progress"))); return
        }
        transferringState = true
        rulesQueue.async { [self] in
            let status = data.withUnsafeBytes { ow_checkpoint_restore(world, $0.bindMemory(to: UInt8.self).baseAddress, Int32(data.count)) }
            let result: Result<Void, PackError> = status == 0 ? .success(()) : .failure(PackError(description: String(cString: pg_error())))
            if status == 0 {
                // Events already played belong to the save. Do not replay old sounds.
                seq = ow_event_sequence(world); lightCache.removeAll()
                let n = Int(ow_draws(world, &buffer, Int32(buffer.count)))
                var st = OWStats(); ow_stats(world, &st)
                shareLock.lock()
                sharedDraws = Array(buffer[0..<n]); sharedEvents = []; sharedStats = st; sharedLight = [:]
                sharedError = nil; sharedSteps = 0; sharedDroppedSteps = 0; sharedBatchMaxMs = 0
                shareLock.unlock()
            }
            DispatchQueue.main.async { [self] in
                transferringState = false; resetClock()
                if status == 0 { shareLock.lock(); draws = sharedDraws; newEvents = []; statsSnapshot = sharedStats; lightSnapshot = [:]; shareLock.unlock() }
                completion(result)
            }
        }
    }

    /// mode: 0 riding, 1 on foot, 2 flying. Called by the drawing thread once a frame; never waits for the rules.
    /// nil input preserves the recorded benchmark's automatic player. A value,
    /// even with zero buttons, selects the player-controlled test-world rules.
    /// Returns true only when a batch consumed this input snapshot.
    @discardableResult func advance(now: Double, eye: SIMD3<Float>, yawDegrees: Float, dayHours: Float, mode: Int32, input: OWInput? = nil) -> Bool {
        guard !transferringState else { resetClock(); newEvents = []; return false }
        if last == 0 { last = now }
        accumulator += min(max(now - last, 0), 0.1); last = now
        shareLock.lock()
        let ready = !busy, rejected = sharedError != nil
        if ready { draws = sharedDraws; newEvents = sharedEvents; sharedEvents = []; statsSnapshot = sharedStats; lightSnapshot = sharedLight } else { newEvents = [] }
        shareLock.unlock()
        guard !rejected else { return false }
        let step = 1.0 / 60
        guard ready else { if accumulator > 4 * step { shareLock.lock(); sharedDroppedSteps += Int((accumulator - 4 * step) / step); shareLock.unlock(); accumulator = 4 * step }; return false }
        var k = 0; while accumulator >= step && k < 4 { accumulator -= step; k += 1 }
        if accumulator >= step { shareLock.lock(); sharedDroppedSteps += Int(accumulator / step); shareLock.unlock(); accumulator = accumulator.truncatingRemainder(dividingBy: step) }
        guard k > 0 else { return false }
        shareLock.lock(); busy = true; shareLock.unlock()
        var p = OWPlayer(eyeX: eye.x, eyeY: eye.y, eyeZ: eye.z, yawDeg: yawDegrees, dayHours: dayHours, onFoot: mode)
        rulesQueue.async { [self] in
            let t0 = CACurrentMediaTime()
            var completed = 0, failure: String?
            for _ in 0..<k {
                if var action = input {
                    if ow_step_input(world, &p, &action) != 0 { failure = String(cString: pg_error()); break }
                } else { ow_step(world, &p) }
                completed += 1
            }
            let n = Int(ow_draws(world, &buffer, Int32(buffer.count))); let d = Array(buffer[0..<n])
            let e = Int(ow_events(world, &eventBuffer, Int32(eventBuffer.count), &seq)); let ev = Array(eventBuffer[0..<e])
            var st = OWStats(); ow_stats(world, &st)
            var lights: [Int: SIMD2<Float>] = [:]; lights.reserveCapacity(n)
            for x in d { let q = SIMD3<Float>(x.x, x.y, x.z); let key = OpenWorld.lightKey(q); if lights[key] == nil { lights[key] = computeLight(q, key) } }
            let ms = (CACurrentMediaTime() - t0) * 1000
            shareLock.lock()
            sharedDraws = d; sharedEvents += ev; sharedStats = st; sharedLight = lights; sharedSteps += completed; sharedBatchMaxMs = max(sharedBatchMaxMs, ms); sharedError = failure; busy = false
            shareLock.unlock()
        }
        return true
    }

    /// The statistics as of the last finished batch of steps.
    func stats() -> OWStats { shareLock.lock(); defer { shareLock.unlock() }; return statsSnapshot.ticks > 0 ? statsSnapshot : sharedStats }

    static func lightKey(_ p: SIMD3<Float>) -> Int { Int((p.x / 39.37).rounded(.down)) &+ 100_000 &* Int((p.y / 39.37).rounded(.down)) }

    /// Sun visibility (a ray to the sun through the level's triangles) and open sky at a place: worked out on the rules thread
    /// for every drawn thing (cached per metre), read here. A place not worked out yet gets full light for a frame.
    func light(_ p: SIMD3<Float>) -> SIMD2<Float> { lightSnapshot[OpenWorld.lightKey(p)] ?? SIMD2<Float>(1, 1) }

    private func computeLight(_ p: SIMD3<Float>, _ k: Int) -> SIMD2<Float> {      // rules thread only (the ray grid is not shared)
        if let hit = lightCache[k] { return hit }
        let o = p + SIMD3<Float>(0, 0, 50)
        let sun: Float = ow_clear(world, o.x, o.y, o.z, toSun.x, toSun.y, toSun.z, 6000) != 0 ? 1 : 0
        let up: Float = ow_clear(world, o.x, o.y, o.z, 0, 0, 1, 1500) != 0 ? 1 : 0.55
        let r = SIMD2<Float>(sun, up); if lightCache.count > 200_000 { lightCache.removeAll() }; lightCache[k] = r; return r
    }
}

/// The day and the weather over the 5-minute ride: 08:00 to 23:00, a storm with rain and lightning from 1:20 to 2:30, mist at
/// dusk, night in the village at the end. All multipliers apply to the baked daylight (stored views and skins alike).
struct Atmosphere {
    var hours: Float = 12; var sunMul = SIMD3<Float>(1, 1, 1); var skyMul = SIMD3<Float>(1, 1, 1); var glow: Float = 0
    var sky = SIMD3<Float>(0.62, 0.74, 0.88)            // horizon colour as shown on screen
    var fogDensity: Float = 1.0 / 90_000; var rain: Float = 0; var wind: Float = 0.35; var flash: Float = 0; var wet: Float = 0; var storm: Float = 0
    var weather: String = "clear"
    var fogLinear: SIMD3<Float> { sky * sky }

    static func mixv(_ a: SIMD3<Float>, _ b: SIMD3<Float>, _ t: Float) -> SIMD3<Float> { a + (b - a) * max(0, min(1, t)) }
    static func ramp(_ x: Float, _ a: Float, _ b: Float) -> Float { max(0, min(1, (x - a) / (b - a))) }

    static func at(_ t: Double) -> Atmosphere {
        var a = Atmosphere(); let s = Float(t)
        a.hours = 8 + 15 * min(max(s, 0), 303) / 300
        let h = a.hours
        // sun: full by day, red and low from 17:00, gone by 20:00; sky light dims to night by 21:00
        let sunset = ramp(h, 17, 19.2), down = ramp(h, 19.2, 20.0), dusk = ramp(h, 18.8, 21.0)
        a.sunMul = mixv(SIMD3(1, 1, 1), SIMD3(1.0, 0.58, 0.32), sunset) * (1 - down)
        a.skyMul = mixv(mixv(SIMD3(1, 1, 1), SIMD3(0.78, 0.62, 0.72), ramp(h, 17.5, 19.5)), SIMD3(0.07, 0.09, 0.16), dusk)
        a.glow = ramp(h, 18.6, 20.4) * 1.1
        a.sky = mixv(mixv(mixv(SIMD3(0.62, 0.74, 0.88), SIMD3(0.92, 0.58, 0.40), ramp(h, 17.4, 19.0)), SIMD3(0.24, 0.20, 0.34), ramp(h, 19.0, 20.2)), SIMD3(0.025, 0.035, 0.07), ramp(h, 20.2, 21.2))
        // storm: clouds come in from 1:00, rain 1:20 to 2:30, gone by 2:50
        let storm = min(ramp(s, 60, 80), 1 - ramp(s, 150, 170)); a.storm = storm
        a.sunMul *= 1 - 0.82 * storm; a.skyMul = mixv(a.skyMul, a.skyMul * SIMD3(0.62, 0.66, 0.72), storm)
        a.sky = mixv(a.sky, SIMD3(0.40, 0.43, 0.48), storm)
        a.rain = min(ramp(s, 78, 90), 1 - ramp(s, 145, 158)); a.wind = 0.35 + 1.3 * storm
        a.wet = max(a.rain, storm > 0 ? 0 : 1 - ramp(s, 170, 215)) * (s > 80 ? 1 : 0)
        // lightning: a strike every 5-11 s while it rains, fading in a quarter of a second
        if a.rain > 0.3 { var k = 0.0; var strike = 82.0; while strike <= t { k = strike; strike += 5 + 6 * abs(sin(strike * 12.9898)) }; a.flash = Float(exp(-(t - k) * 9)) * (t - k < 0.6 ? 1 : 0) }
        a.sky += SIMD3(repeating: a.flash * 0.5)
        // fog: light haze; thick in the storm; mist at dusk; thin at night
        var fog: Float = 1.0 / 90_000
        fog = fog + (1.0 / 14_000 - fog) * storm
        fog = max(fog, (1.0 / 26_000) * min(ramp(h, 18.4, 19.4), 1 - ramp(h, 21.0, 22.0)))
        fog = max(fog, (1.0 / 45_000) * ramp(h, 21.0, 21.6))
        a.fogDensity = fog
        a.weather = a.rain > 0.05 ? (a.flash > 0.05 ? "storm, lightning" : "rain") : storm > 0.05 ? "clouds" : (h > 18.4 && h < 21.5 ? "mist" : (h >= 21.5 ? "night" : "clear"))
        return a
    }

    var cellUniform: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>) {
        (SIMD4(sunMul, wind), SIMD4(skyMul, glow), SIMD4(fogLinear, fogDensity), .zero, SIMD4(wet, flash, 1, 0))
    }
    var actorLight: ActorLight { ActorLight(sunMul: SIMD4(sunMul, 0), skyMul: SIMD4(skyMul + SIMD3(repeating: flash * 0.6), 0), fog: SIMD4(fogLinear, fogDensity), eye: .zero) }
    var clearColour: MTLClearColor { MTLClearColor(red: Double(sky.x), green: Double(sky.y), blue: Double(sky.z), alpha: 1) }
}

// MARK: - Particles: fire, smoke, rain, sparks, blood, sword arcs, Aard blasts, bolts, birds

struct ParticleGPU { var pos: SIMD4<Float>; var axis: SIMD4<Float>; var colour: SIMD4<Float>; var misc: SIMD4<Float> }
struct ParticleUniforms { var vp: simd_float4x4; var right: SIMD4<Float>; var up: SIMD4<Float>; var eye: SIMD4<Float>; var fog: SIMD4<Float> }

final class ParticleRenderer {
    enum Kind: Int { case fire = 0, smoke = 1, streak = 2, spark = 3, blood = 4, bird = 5, dust = 6, arc = 7 }
    struct Pt { var p: SIMD3<Float>; var v: SIMD3<Float>; var age: Float; var life: Float; var size: Float; var grow: Float; var kind: Kind; var colour: SIMD4<Float>; var seed: Float; var gravity: Float; var drag: Float; var axis = SIMD3<Float>(0, 0, 0) }
    let device: MTLDevice
    private let library: MTLLibrary; private var pipelines: [String: MTLRenderPipelineState] = [:]; private let depthState: MTLDepthStencilState
    private var rings: [MTLBuffer] = []; private var ring = 0; let capacity = 8000
    private var pts: [Pt] = []; private var rain: [SIMD3<Float>] = []; private var seen: [Int: Double] = [:]
    private var flocks: [(anchor: SIMD3<Float>, phase: Float)] = []
    private var rng: UInt64 = 0x9E3779B97F4A7C15
    private var oneOff: [ParticleGPU] = []
    private(set) var lastDrawn = 0
    private var emitCarry: [Int: Float] = [:]

    init(device: MTLDevice) throws {
        self.device = device
        library = try device.makeLibrary(source: particleShaderSource, options: nil)
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .less; dd.isDepthWriteEnabled = false
        guard let ds = device.makeDepthStencilState(descriptor: dd) else { throw PackError(description: "particle depth state") }
        depthState = ds
        for _ in 0..<3 { guard let b = device.makeBuffer(length: capacity * MemoryLayout<ParticleGPU>.stride, options: .storageModeShared) else { throw PackError(description: "particle buffer") }; rings.append(b) }
    }

    private func rand() -> Float { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return Float(rng >> 40) / Float(1 << 24) }
    private func r(_ a: Float, _ b: Float) -> Float { a + (b - a) * rand() }
    private func spread() -> SIMD3<Float> { SIMD3(r(-1, 1), r(-1, 1), r(-1, 1)) }
    /// Emit `rate` a second from a source, carrying the fraction over frames.
    private func count(_ key: Int, rate: Float, dt: Float) -> Int { let c = (emitCarry[key] ?? 0) + rate * dt; let n = Int(c); emitCarry[key] = c - Float(n); return n }
    private func once(_ kind: Int, _ d: PGDraw, now: Double) -> Bool {
        let key = kind &+ 31 &* Int(d.x / 4) &+ 1_000_003 &* Int(d.y / 4) &+ 7919 &* Int(d.z / 4)
        if seen[key] != nil { return false }; seen[key] = now; return true
    }
    private func add(_ p: Pt) { if pts.count < capacity - 600 { pts.append(p) } }
    private func fire(_ at: SIMD3<Float>, size: Float, up: Float = 55) {
        add(Pt(p: at + SIMD3(r(-8, 8), r(-8, 8), r(0, 6)), v: SIMD3(r(-10, 10), r(-10, 10), r(up * 0.7, up * 1.3)), age: 0, life: r(0.45, 0.85), size: size * r(0.8, 1.2), grow: -size * 0.4, kind: .fire, colour: SIMD4(1, 1, 1, 1), seed: rand(), gravity: 0, drag: 0.5))
    }
    private func smoke(_ at: SIMD3<Float>, size: Float, life: Float, alpha: Float, wind: SIMD3<Float>, shade: SIMD3<Float>) {
        add(Pt(p: at + spread() * 6, v: SIMD3(0, 0, r(35, 55)) + wind, age: 0, life: life * r(0.8, 1.2), size: size, grow: size * 3.2 / life, kind: .smoke, colour: SIMD4(shade * r(0.85, 1.1), alpha), seed: rand(), gravity: 0, drag: 0.2))
    }

    /// Advance and emit for one frame. draws: the rules' list (fire, flashes, impacts, bolts); fires and chimneys: the level's own.
    func update(dt: Float, now: Double, time: Float, eye: SIMD3<Float>, atmo: Atmosphere, draws: [PGDraw], fires: [SIMD3<Float>], chimneys: [SIMD3<Float>]) {
        let wind = SIMD3<Float>(1, 0.4, 0) * atmo.wind * 45
        let shade = simd_clamp(atmo.skyMul * 0.42 + atmo.sunMul * 0.12, SIMD3(repeating: 0.03), SIMD3(repeating: 0.75))
        if seen.count > 400 { seen = seen.filter { now - $0.value < 2 } }
        // the level's fires and chimneys near the player
        for (i, f) in fires.enumerated() where simd_length(f - eye) < 6000 {
            for _ in 0..<count(i, rate: 34, dt: dt) { fire(f, size: 13) }
            for _ in 0..<count(10_000 + i, rate: 5, dt: dt) { smoke(f + SIMD3(0, 0, 40), size: 14, life: 4, alpha: 0.3, wind: wind, shade: shade) }
        }
        for (i, c) in chimneys.enumerated() where simd_length(c - eye) < 4800 {
            for _ in 0..<count(20_000 + i, rate: 1.6, dt: dt) { smoke(c, size: 18, life: 6, alpha: 0.22, wind: wind, shade: shade) }
        }
        // burning people, animals and stores, signs, sword arcs, hits
        oneOff.removeAll(keepingCapacity: true)
        for d in draws {
            let p = SIMD3<Float>(d.x, d.y, d.z)
            switch d.kind {
            case Int32(PG_FIRE):
                if d.variant == 2 || d.variant == 3 {
                    if d.time < 0.05, once(PG_FIRE, d, now: now) {
                        let y = d.yaw * .pi / 180; let big = d.variant == 3
                        for _ in 0..<(big ? 220 : 70) { let a = y + r(-0.32, 0.32); let s = big ? r(650, 1000) : r(380, 620)
                            add(Pt(p: p + SIMD3(cos(y), sin(y), 0) * 30, v: SIMD3(cos(a) * s, sin(a) * s, big ? r(-260, 20) : r(-30, 60)), age: 0, life: r(0.45, big ? 1.0 : 0.75), size: big ? r(22, 34) : r(12, 18), grow: big ? 40 : 22, kind: .fire, colour: SIMD4(1, 1, 1, 1.2), seed: rand(), gravity: 0, drag: 1.6)) }
                        if big { for _ in 0..<40 { smoke(p + SIMD3(cos(y), sin(y), 0) * r(100, 500), size: 30, life: 3, alpha: 0.35, wind: wind, shade: shade * 0.5) } }
                    }
                } else {
                    let key = 30_000 + Int(d.x / 16) &* 7 &+ Int(d.y / 16) &* 13
                    for _ in 0..<count(key, rate: 26 * max(d.extra, 0.3), dt: dt) { fire(p, size: d.variant == 1 ? 15 : 11, up: 70) }
                    for _ in 0..<count(key + 1, rate: 4, dt: dt) { smoke(p + SIMD3(0, 0, 30), size: 12, life: 3, alpha: 0.28, wind: wind, shade: shade * 0.6) }
                }
            case Int32(PG_BLAST):
                if d.time < 0.05, once(PG_BLAST, d, now: now) {
                    let y = d.yaw * .pi / 180; let ring = d.variant == 1          // the boss's stomp: a full ring of dust and debris
                    if ring { for _ in 0..<160 { let a = r(0, 6.283); let s = r(500, 900)
                        add(Pt(p: p + SIMD3(cos(a), sin(a), 0) * 60, v: SIMD3(cos(a) * s, sin(a) * s, r(40, 260)), age: 0, life: r(0.8, 1.4), size: r(22, 40), grow: 80, kind: .dust, colour: SIMD4(SIMD3(0.5, 0.46, 0.4) * (shade * 1.6), 0.45), seed: rand(), gravity: 200, drag: 1.8)) }
                        for _ in 0..<40 { add(Pt(p: p, v: spread() * 500 + SIMD3(0, 0, 500), age: 0, life: 1.2, size: r(3, 7), grow: 0, kind: .blood, colour: SIMD4(0.3, 0.28, 0.25, 1), seed: rand(), gravity: 386, drag: 0.2)) } }
                    for _ in 0..<(ring ? 0 : 55) { let a = y + r(-0.6, 0.6); let s = r(300, 520)
                        add(Pt(p: p + SIMD3(0, 0, r(-40, 10)), v: SIMD3(cos(a) * s, sin(a) * s, r(0, 60)), age: 0, life: r(0.6, 1.0), size: r(14, 24), grow: 60, kind: .dust, colour: SIMD4(SIMD3(0.62, 0.6, 0.57) * (shade * 1.6), 0.38), seed: rand(), gravity: 0, drag: 2.5)) }
                    add(Pt(p: p + SIMD3(cos(y), sin(y), 0) * 60, v: SIMD3(cos(y), sin(y), 0) * 300, age: 0, life: 0.4, size: 30, grow: 500, kind: .dust, colour: SIMD4(0.8, 0.85, 1.0, 0.22), seed: rand(), gravity: 0, drag: 1))
                }
            case Int32(PG_SLASH):
                if d.time < 0.05, once(PG_SLASH, d, now: now) {
                    let y = d.yaw * .pi / 180; let side = SIMD3<Float>(-sin(y), cos(y), 0)
                    var q = Pt(p: p + SIMD3(cos(y), sin(y), 0) * 30, v: SIMD3(cos(y), sin(y), 0) * 60, age: 0, life: 0.2, size: 3, grow: 0, kind: .arc, colour: SIMD4(0.75, 0.85, 1.0, 0.9), seed: rand(), gravity: 0, drag: 0)
                    q.axis = side * 70 + SIMD3(0, 0, r(-30, 30)); add(q)
                }
            case Int32(PG_IMPACT):
                if d.extra < 0.05, once(PG_IMPACT, d, now: now) {
                    if d.variant == 3 { for _ in 0..<14 { add(Pt(p: p, v: spread() * 320 + SIMD3(0, 0, 120), age: 0, life: r(0.2, 0.4), size: r(1.2, 2.4), grow: 0, kind: .spark, colour: SIMD4(1, 0.8, 0.4, 1.4), seed: rand(), gravity: 386, drag: 0.5)) } }
                    else if d.variant == 1 || d.variant == 2 { for _ in 0..<10 { add(Pt(p: p, v: spread() * 140 + SIMD3(0, 0, 80), age: 0, life: r(0.35, 0.6), size: r(1.8, 3.5), grow: 0, kind: .blood, colour: SIMD4(0.42, 0.03, 0.02, 0.9), seed: rand(), gravity: 386, drag: 0.3)) } }
                    else { for _ in 0..<4 { add(Pt(p: p, v: spread() * 40 + SIMD3(0, 0, 30), age: 0, life: 0.6, size: 6, grow: 40, kind: .dust, colour: SIMD4(SIMD3(0.55, 0.5, 0.44) * (shade * 1.6), 0.4), seed: rand(), gravity: 0, drag: 1)) } }
                }
            case Int32(PG_TRACER):
                let b = SIMD3<Float>(d.ex, d.ey, d.ez); let seg = b - p; let l = simd_length(seg); if l < 1 { continue }
                let at = p + seg * min(d.extra / 0.12, 1)
                oneOff.append(ParticleGPU(pos: SIMD4(at, 0.7), axis: SIMD4(seg / l * 36, Float(Kind.streak.rawValue)), colour: SIMD4(0.3, 0.22, 0.14, 1), misc: SIMD4(0, 0, 0, 0)))
            default: continue
            }
        }
        // move and age
        var i = 0
        while i < pts.count {
            pts[i].age += dt
            if pts[i].age >= pts[i].life { pts[i] = pts[pts.count - 1]; pts.removeLast(); continue }
            pts[i].v.z -= pts[i].gravity * dt; pts[i].v *= max(0, 1 - pts[i].drag * dt); pts[i].p += pts[i].v * dt; pts[i].size = max(0.5, pts[i].size + pts[i].grow * dt)
            i += 1
        }
        // rain round the camera
        let want = Int(atmo.rain * 2600)
        while rain.count < want { rain.append(eye + SIMD3(r(-1000, 1000), r(-1000, 1000), r(-150, 750))) }
        if rain.count > want { rain.removeLast(rain.count - want) }
        let fall = SIMD3<Float>(wind.x * 1.6, wind.y * 1.6, -380)
        for k in 0..<rain.count {
            var q = rain[k] + fall * dt
            if q.z < eye.z - 150 || abs(q.x - eye.x) > 1000 || abs(q.y - eye.y) > 1000 { q = eye + SIMD3(r(-1000, 1000), r(-1000, 1000), r(500, 750)) }
            rain[k] = q
        }
        // crows over the land by day: three flocks ahead of the player
        if atmo.hours < 19.6 {
            while flocks.count < 3 { flocks.append((anchor: eye + SIMD3(r(-3000, 3000), r(-3000, 3000), r(900, 1500)), phase: rand() * 6)) }
            for k in 0..<flocks.count where simd_length(SIMD2(flocks[k].anchor.x - eye.x, flocks[k].anchor.y - eye.y)) > 5000 { flocks[k].anchor = eye + SIMD3(r(-3500, 3500), r(-3500, 3500), r(900, 1500)) }
        } else { flocks.removeAll() }
        _ = time
    }

    private func pipeline(_ format: MTLPixelFormat, additive: Bool) throws -> MTLRenderPipelineState {
        let key = "\(format.rawValue)-\(additive)"; if let p = pipelines[key] { return p }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: "p_vertex"); d.fragmentFunction = library.makeFunction(name: "p_fragment")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        let c = d.colorAttachments[0]!; c.isBlendingEnabled = true
        if additive { c.sourceRGBBlendFactor = .one; c.destinationRGBBlendFactor = .one; c.sourceAlphaBlendFactor = .zero; c.destinationAlphaBlendFactor = .one }
        else { c.sourceRGBBlendFactor = .sourceAlpha; c.destinationRGBBlendFactor = .oneMinusSourceAlpha; c.sourceAlphaBlendFactor = .zero; c.destinationAlphaBlendFactor = .one }
        let p = try device.makeRenderPipelineState(descriptor: d); pipelines[key] = p; return p
    }

    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, right: SIMD3<Float>, up: SIMD3<Float>, time: Float, atmo: Atmosphere, format: MTLPixelFormat) {
        guard let alpha = try? pipeline(format, additive: false), let add = try? pipeline(format, additive: true) else { return }
        let buffer = rings[ring]; ring = (ring + 1) % rings.count
        let out = buffer.contents().bindMemory(to: ParticleGPU.self, capacity: capacity); var n = 0
        func put(_ g: ParticleGPU) { if n < capacity { out[n] = g; n += 1 } }
        // alpha-blended first: smoke, dust, rain, blood, bolts, birds
        for q in pts where q.kind != .fire && q.kind != .spark && q.kind != .arc {
            let f = q.age / q.life; var c = q.colour
            if q.kind == .smoke || q.kind == .dust { c.w *= min(1, q.age * 4) * (1 - f) }
            put(ParticleGPU(pos: SIMD4(q.p, q.size), axis: SIMD4(q.axis, Float(q.kind.rawValue)), colour: c, misc: SIMD4(f, q.seed, 0, 0)))
        }
        let rainColour = SIMD4<Float>(simd_clamp(atmo.skyMul * 0.7 + SIMD3(repeating: atmo.flash), SIMD3(repeating: 0.2), SIMD3(repeating: 1)), 0.26)
        let fall = simd_normalize(SIMD3<Float>(atmo.wind * 72, atmo.wind * 29, -380)) * 34
        for q in rain { put(ParticleGPU(pos: SIMD4(q, 0.32), axis: SIMD4(fall, Float(Kind.streak.rawValue)), colour: rainColour, misc: .zero)) }
        for g in oneOff { put(g) }
        for (k, f) in flocks.enumerated() {
            for b in 0..<10 {
                let a = time * (0.35 + 0.05 * Float(b % 3)) + Float(b) * 0.63 + f.phase; let rad: Float = 500 + 45 * Float(b)
                let p = f.anchor + SIMD3(cos(a) * rad, sin(a) * rad * 0.8, 60 * sin(a * 2 + Float(b)))
                put(ParticleGPU(pos: SIMD4(p, 11), axis: SIMD4(0, 0, 0, Float(Kind.bird.rawValue)), colour: SIMD4(0.07, 0.07, 0.08, 1), misc: SIMD4(0, Float(k * 10 + b), sin(time * 13 + Float(b) * 1.7), 0)))
            }
        }
        let alphaCount = n
        for q in pts where q.kind == .fire || q.kind == .spark || q.kind == .arc {
            put(ParticleGPU(pos: SIMD4(q.p, q.size), axis: SIMD4(q.axis, Float(q.kind.rawValue)), colour: q.colour, misc: SIMD4(q.age / q.life, q.seed, 0, 0)))
        }
        lastDrawn = n; if n == 0 { return }
        var u = ParticleUniforms(vp: vp, right: SIMD4(right, 0), up: SIMD4(up, 0), eye: SIMD4(eye, time), fog: SIMD4(atmo.sky, atmo.fogDensity))
        enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        enc.setVertexBuffer(buffer, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<ParticleUniforms>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<ParticleUniforms>.stride, index: 1)
        if alphaCount > 0 { enc.setRenderPipelineState(alpha); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: alphaCount, baseInstance: 0) }
        if n > alphaCount { enc.setRenderPipelineState(add); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: n - alphaCount, baseInstance: alphaCount) }
    }
}

let particleShaderSource = """
#include <metal_stdlib>
using namespace metal;
struct P { float4 pos; float4 axis; float4 colour; float4 misc; };
struct U { float4x4 vp; float4 right; float4 up; float4 eye; float4 fog; };
struct O { float4 position [[position]]; float2 uv; float4 colour; float4 misc; float kind; float fogf; };
constant float2 C[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
vertex O p_vertex(uint vid [[vertex_id]], uint iid [[instance_id]], const device P *ps [[buffer(0)]], constant U &u [[buffer(1)]]) {
    P p = ps[iid]; float2 c = C[vid]; float3 w; float3 ax = p.axis.xyz;
    // Close to the camera a puff would cover the screen many times over (the boss's fire breath, the stomp's dust): its size is
    // held to a third of the view's height at its distance, and it fades out within the last 2 m, so the GPU stays in budget.
    float dist = length(p.pos.xyz - u.eye.xyz); float nearFade = smoothstep(30.0, 90.0, dist); float sz = min(p.pos.w, dist * 0.18) * nearFade;
    if (length(ax) > 0.001) { float3 toEye = normalize(u.eye.xyz - p.pos.xyz); float3 side = cross(ax, toEye); float sl = length(side); side = sl > 1e-4 ? side / sl : float3(1, 0, 0); w = p.pos.xyz + ax * (c.y * 0.5) + side * (c.x * sz); }
    else w = p.pos.xyz + (u.right.xyz * c.x + u.up.xyz * c.y) * sz;
    O o; o.position = u.vp * float4(w, 1.0); o.uv = c; o.colour = p.colour; o.colour.a *= nearFade; o.misc = p.misc; o.kind = p.axis.w;
    o.fogf = 1.0 - exp(-length(w - u.eye.xyz) * u.fog.w); return o;
}
static float hash2(float2 p) { return fract(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
static float vnoise(float2 p) { float2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash2(i), hash2(i + float2(1, 0)), f.x), mix(hash2(i + float2(0, 1)), hash2(i + float2(1, 1)), f.x), f.y); }
fragment float4 p_fragment(O i [[stage_in]], constant U &u [[buffer(1)]]) {
    float2 q = i.uv; float r = length(q); int k = int(i.kind + 0.5); float age = i.misc.x, seed = i.misc.y, t = u.eye.w;
    if (k == 0) {
        float n = vnoise(q * 2.5 + float2(seed * 7.0, -t * 3.0 - seed * 3.0));
        float shape = 1.0 - length(q * float2(1.2, 0.75) + float2(0.0, 0.25)) - 0.45 * n * (q.y + 1.0) * 0.5;
        float a = smoothstep(0.0, 0.45, shape) * (1.0 - age);
        if (a * i.colour.a < 0.003) discard_fragment();
        float3 col = mix(float3(1.0, 0.22, 0.03), float3(1.0, 0.86, 0.48), smoothstep(0.2, 0.75, shape));
        return float4(col * a * i.colour.a * (1.0 - i.fogf), 1.0);
    }
    if (k == 3 || k == 7) { float a = (k == 7 ? (1.0 - abs(q.x)) * (1.0 - q.y * q.y) : smoothstep(1.0, 0.0, r)) * i.colour.a * (1.0 - age); return float4(i.colour.rgb * a * (1.0 - i.fogf), 1.0); }
    float a;
    if (k == 1 || k == 6) { float n = vnoise(q * 1.7 + seed * 5.0); a = smoothstep(1.0, 0.2, r + 0.35 * n) * i.colour.a; }
    else if (k == 2) a = (1.0 - abs(q.x)) * i.colour.a;
    else if (k == 4) a = smoothstep(1.0, 0.6, r) * i.colour.a;
    else { float flap = i.misc.z; float wing = abs(q.y - flap * (abs(q.x) - 0.2) * 0.9 + 0.15 * abs(q.x)); a = ((wing < 0.16 && abs(q.x) < 0.95) || r < 0.2) ? i.colour.a : 0.0; }
    if (a < 0.003) discard_fragment();
    return float4(mix(i.colour.rgb, u.fog.rgb, i.fogf), a);
}
"""

// MARK: - Sound: synthesized at start, played in 3D round the listener (AVAudioEngine, HRTF)

final class OWSound {
    private let engine = AVAudioEngine(); private let env = AVAudioEnvironmentNode()
    private let mono = AVAudioFormat(standardFormatWithSampleRate: 44100, channels: 1)!
    private var shots: [AVAudioPlayerNode] = []; private var nextShot = 0
    private var loops: [String: AVAudioPlayerNode] = [:]; private var buffers: [String: AVAudioPCMBuffer] = [:]
    private(set) var played = 0; private(set) var running = false; private(set) var error = ""
    private var seed: UInt32 = 12345
    private var thunderAt: [Double] = []

    init() {
        do { try AVAudioSession.sharedInstance().setCategory(.playback, options: [.mixWithOthers]); try AVAudioSession.sharedInstance().setActive(true) } catch { self.error = "session: \(error)" }
        synthesize()
        engine.attach(env); engine.connect(env, to: engine.mainMixerNode, format: nil)
        env.distanceAttenuationParameters.referenceDistance = 3; env.distanceAttenuationParameters.maximumDistance = 150; env.distanceAttenuationParameters.rolloffFactor = 1.1
        for _ in 0..<16 { let n = AVAudioPlayerNode(); engine.attach(n); engine.connect(n, to: env, format: mono); n.renderingAlgorithm = .HRTF; shots.append(n) }
        for (name, spatial) in [("wind", false), ("rain", false), ("gallop", false), ("steps", false), ("music", false), ("crowd", true), ("fire", true), ("cart", true)] {
            let n = AVAudioPlayerNode(); engine.attach(n); engine.connect(n, to: spatial ? env : engine.mainMixerNode, format: mono)
            if spatial { n.renderingAlgorithm = .HRTF }
            n.volume = 0; loops[name] = n
        }
        do {
            try engine.start(); running = true
            for (name, n) in loops { if let b = buffers[name] { n.scheduleBuffer(b, at: nil, options: .loops); n.play() } }
            for n in shots { n.play() }                 // one-shot voices keep running; a new sound interrupts the old one (no stop() on the main thread)
        } catch { self.error = "engine: \(error)" }
    }

    // -- synthesis ---------------------------------------------------------------------------------------------------------
    private func noise() -> Float { seed = seed &* 1664525 &+ 1013904223; return Float(seed >> 8) / Float(1 << 23) - 1 }
    private func make(_ name: String, _ seconds: Double, _ f: (Int, Float) -> Float) {
        let n = Int(seconds * 44100); guard let b = AVAudioPCMBuffer(pcmFormat: mono, frameCapacity: AVAudioFrameCount(n)) else { return }
        b.frameLength = AVAudioFrameCount(n); let p = b.floatChannelData![0]
        for i in 0..<n { p[i] = max(-1, min(1, f(i, Float(i) / 44100))) }
        if name == "wind" || name == "rain" || name == "crowd" || name == "fire" || name == "music" {         // loops: fade the seam
            let x = min(4410, n / 4); for i in 0..<x { let w = Float(i) / Float(x); p[i] = p[i] * w + p[n - x + i] * (1 - w) }
            b.frameLength = AVAudioFrameCount(n - x)
        }
        buffers[name] = b
    }
    private func synthesize() {
        let tau: Float = 2 * .pi; var lp: Float = 0, lp2: Float = 0, hp: Float = 0, last: Float = 0
        make("swing", 0.3) { _, t in lp += (self.noise() - lp) * (0.05 + 0.5 * t); return lp * pow(sin(.pi * t / 0.3), 2) * 1.6 }
        make("clash", 0.7) { _, t in
            var s: Float = 0; let fs: [Float] = [1870, 2730, 3950, 5310]
            for k in 0..<4 { s += sin(tau * fs[k] * t) * exp(-t * 6 / Float(k + 1)) }
            let n: Float = self.noise() * exp(-t * 60) * 0.5; return s * 0.18 + n }
        make("hit", 0.3) { _, t in lp += (self.noise() - lp) * 0.15; let a: Float = sin(tau * 85 * t) * exp(-t * 18) * 0.8; return a + lp * exp(-t * 22) * 0.9 }
        make("bolt", 0.45) { _, t in let f: Float = 240 - 80 * t; let a: Float = sin(tau * f * t) * exp(-t * 9) * 0.45; let b: Float = self.noise() * exp(-t * 30) * 0.25; return a + b }
        make("igni", 0.9) { _, t in lp += (self.noise() - lp) * 0.25; let pop: Float = self.noise() > 0.995 ? 0.6 : 0; let env: Float = (1 - exp(-t * 20)) * exp(-t * 2.5); return (lp * 1.4 + pop) * env }
        make("aard", 1.0) { _, t in lp += (self.noise() - lp) * 0.04; let a: Float = sin(tau * 48 * t) * exp(-t * 4) * 0.8; return a + lp * exp(-t * 6) * 2.4 }
        make("death", 0.45) { _, t in let f: Float = 120 - 40 * t; let saw = 2 * (f * t - floor(f * t)) - 1; lp += (saw - lp) * 0.08; return lp * sin(.pi * t / 0.45) * 0.9 }
        make("scream", 0.9) { _, t in let f: Float = 700 + 60 * sin(tau * 6 * t); let saw = 2 * (f * t - floor(f * t)) - 1; lp += (saw - lp) * 0.2; return lp * sin(.pi * t / 0.9) * 0.5 }
        var howlPhase: Float = 0
        make("howl", 1.8) { _, t in
            let f: Float = 420 + 260 * sin(Float.pi * t / 1.8) + 8 * sin(tau * 5 * t); howlPhase += tau * f / 44100
            let env: Float = min(1, t / 0.3) * exp(-max(0, t - 1.2) * 5); return sin(howlPhase) * env * 0.4 }
        make("bite", 0.3) { _, t in lp += (self.noise() - lp) * 0.3; return lp * (0.5 + 0.5 * sin(tau * 32 * t)) * sin(.pi * t / 0.3) * 1.2 }
        make("bark", 0.4) { _, t in let b = t < 0.15 ? t : t - 0.2; let saw = 2 * (320 * b - floor(320 * b)) - 1; return (b >= 0 && b < 0.12) ? saw * exp(-b * 25) * 0.5 : 0 }
        make("thunder", 4.0) { _, t in
            lp += (self.noise() - lp) * 0.02; lp2 += (lp - lp2) * 0.05
            let crack: Float = self.noise() * exp(-t * 14) * 0.5; let env: Float = min(1, t / 0.05) * exp(-t * 0.8) * (0.7 + 0.3 * sin(t * 7)); return (lp2 * 6 + crack) * env }
        make("wind", 6.0) { _, t in lp += (self.noise() - lp) * 0.02; return lp * (2.2 + 1.2 * sin(tau * t / 6)) }
        make("rain", 3.0) { _, _ in let x = self.noise(); hp = 0.85 * (hp + x - last); last = x; return hp * 0.25 + (self.noise() > 0.997 ? self.noise() * 0.4 : 0) }
        make("gallop", 0.55) { _, t in
            var s: Float = 0; let starts: [Float] = [0, 0.11, 0.22]
            for o in starts where t >= o { let d: Float = t - o; s += sin(tau * 70 * d) * exp(-d * 35) }
            lp += (self.noise() - lp) * 0.3; return s * 0.7 + lp * s * 0.4 }
        make("steps", 0.7) { _, t in let b = t < 0.35 ? t : t - 0.35; lp += (self.noise() - lp) * 0.5; return lp * exp(-b * 30) * 0.6 }
        make("crowd", 4.0) { _, t in lp += (self.noise() - lp) * 0.3; lp2 += (lp - lp2) * 0.3; let m: Float = 0.6 + 0.4 * sin(tau * 3.1 * t) * sin(tau * 1.7 * t + 1); return (lp - lp2) * m * 1.5 }
        make("fire", 3.0) { _, _ in lp += (self.noise() - lp) * 0.1; return lp * 0.5 + (self.noise() > 0.996 ? self.noise() * 0.7 : 0) }
        make("cart", 1.6) { _, t in
            let b: Float = t.truncatingRemainder(dividingBy: 0.8), c: Float = t.truncatingRemainder(dividingBy: 0.4)
            let creak: Float = sin(tau * 380 * b) * exp(-b * 12) * 0.12; let hoof: Float = sin(tau * 60 * t) * exp(-c * 30) * 0.4; return creak + hoof }
        make("music", 16.0) { _, t in
            let chord: [Float] = t.truncatingRemainder(dividingBy: 16) < 8 ? [110, 220, 261.6, 329.6] : [98, 196, 246.9, 293.7]
            var s: Float = 0; for f in chord { s += sin(tau * f * t) * 0.18 }
            let note: [Float] = [440, 523.3, 587.3, 659.3, 784, 659.3, 587.3, 523.3]; let k = Int(t / 2) % note.count; let nt = t.truncatingRemainder(dividingBy: 2)
            s += sin(tau * note[k] * t) * min(1, nt * 4) * exp(-nt * 1.2) * 0.22
            return s * (0.75 + 0.25 * sin(tau * t / 8))
        }
    }

    // -- playing -----------------------------------------------------------------------------------------------------------
    private func audio(_ p: SIMD3<Float>) -> AVAudio3DPoint { AVAudio3DPoint(x: p.x / 39.37, y: p.z / 39.37, z: -p.y / 39.37) }
    func play(_ name: String, at p: SIMD3<Float>, volume: Float) {
        guard running, let b = buffers[name] else { return }
        let n = shots[nextShot]; nextShot = (nextShot + 1) % shots.count
        n.position = audio(p); n.volume = volume; n.scheduleBuffer(b, at: nil, options: .interrupts, completionHandler: nil); played += 1
    }

    /// Once a frame: listener, loop volumes from what is round the player, and the events of the rules' last steps.
    func update(now: Double, eye: SIMD3<Float>, forward: SIMD3<Float>, atmo: Atmosphere, speed: Float, mode: Int32, events: [OWEvent], draws: [PGDraw], fires: [SIMD3<Float>]) {
        guard running else { return }
        env.listenerPosition = audio(eye)
        env.listenerVectorOrientation = AVAudio3DVectorOrientation(forward: AVAudio3DVector(x: forward.x, y: forward.z, z: -forward.y), up: AVAudio3DVector(x: 0, y: 1, z: 0))
        loops["wind"]?.volume = (mode == 2 ? 0.45 : 0.05) + 0.25 * atmo.wind / 1.65
        loops["rain"]?.volume = 0.7 * atmo.rain
        loops["gallop"]?.volume = mode == 0 && speed > 250 ? 0.55 : 0
        loops["steps"]?.volume = mode == 1 && speed > 30 ? 0.5 : 0
        loops["music"]?.volume = 0.12
        var crowd = 0; var crowdAt = SIMD3<Float>(0, 0, 0); var cart: SIMD3<Float>?; var cartD: Float = 1e9
        for d in draws {
            let p = SIMD3<Float>(d.x, d.y, d.z)
            if d.kind == Int32(PG_HUMAN), d.team == 0, simd_length(p - eye) < 1200 { crowd += 1; crowdAt += p }
            if d.kind == Int32(PG_CAR) { let l = simd_length(p - eye); if l < cartD { cartD = l; cart = p } }
        }
        if let c = loops["crowd"] { c.volume = min(1, Float(crowd) / 25) * 0.8; if crowd > 0 { c.position = audio(crowdAt / Float(crowd)) } }
        if let c = loops["cart"] { c.volume = cart != nil ? 0.8 : 0; if let p = cart { c.position = audio(p) } }
        if let f = loops["fire"] { let near = fires.min { simd_length($0 - eye) < simd_length($1 - eye) }; if let n = near, simd_length(n - eye) < 2400 { f.volume = 0.9; f.position = audio(n) } else { f.volume = 0 } }
        // one-shots: the nearest few of this frame's events
        let names: [Int32: (String, Float)] = [Int32(OW_SWING): ("swing", 0.6), Int32(OW_CLASH): ("clash", 0.7), Int32(OW_HIT): ("hit", 0.8), Int32(OW_BOLT): ("bolt", 0.7), Int32(OW_IGNI): ("igni", 1.0),
                                               Int32(OW_AARD): ("aard", 1.0), Int32(OW_DEATH): ("death", 0.7), Int32(OW_HOWL): ("howl", 0.8), Int32(OW_BURN): ("igni", 0.6), Int32(OW_SCREAM): ("scream", 0.6),
                                               Int32(OW_BITE): ("bite", 0.7), Int32(OW_BARK): ("bark", 0.6)]
        let near = events.filter { simd_length(SIMD3($0.x, $0.y, $0.z) - eye) < 3200 }.sorted { simd_length(SIMD3($0.x, $0.y, $0.z) - eye) < simd_length(SIMD3($1.x, $1.y, $1.z) - eye) }
        for e in near.prefix(6) { if let s = names[e.type] { play(s.0, at: SIMD3(e.x, e.y, e.z), volume: s.1) } }
        // thunder follows the lightning by one to three seconds
        if atmo.flash > 0.9 { if thunderAt.isEmpty || now - (thunderAt.last ?? 0) > 3 { thunderAt.append(now + 1.0 + Double(abs(noise())) * 2) } }
        if let t = thunderAt.first, now >= t { thunderAt.removeFirst(); play("thunder", at: eye + forward * 2000 + SIMD3(0, 0, 1500), volume: 1.0) }
    }

    func pause() { engine.pause(); running = false }
    func resume() {
        guard !running else { return }
        do { try AVAudioSession.sharedInstance().setActive(true); try engine.start(); running = true; error = "" }
        catch { self.error = "resume: \(error)" }
    }
    func stop() { engine.stop(); running = false }
}

/// Memory the app holds right now (what iOS counts against it), in MB.
func appMemoryMB() -> Double {
    var info = task_vm_info_data_t(); var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
    let kr = withUnsafeMutablePointer(to: &info) { $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) { task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count) } }
    return kr == KERN_SUCCESS ? Double(info.phys_footprint) / 1_048_576 : -1
}
// HALLOW / JSNOW: surface light (JSNOW v2), contact shadows, game controllers, saves and MetalFX upscaling.

import Foundation
import CryptoKit
import Metal
import MetalKit
import MetalFX
import GameController
import simd

// MARK: - Surface light: the level's own triangles and textures, lit by light atlases baked onto their surfaces

/// A game baked by surface_bake.py carries no stored views. Each tile of the level brings its triangles (position, normal,
/// texture uv, light-atlas uv), a light atlas (rgb: indirect light, a: how much sun reaches the texel) and light probes for
/// the live people, animals and carts. Materials are the game's own textures. The tiles and materials are regions of the
/// streamed level: they come from Telegram into the 1 GB cache like stored-view regions, nearest first and ahead of the camera.
struct SurfaceUniforms {
    var vp: simd_float4x4
    var eyeTime: SIMD4<Float>        // eye xyz, seconds
    var sun: SIMD4<Float>            // direction the sunlight travels, w: exposure
    var sunIrr: SIMD4<Float>         // sun irradiance x time-of-day multiplier, w: wind
    var skyMul: SIMD4<Float>         // multiplier on the stored indirect light, w: glow at night
    var fog: SIMD4<Float>            // fog colour as shown, w: density per inch
    var weather: SIMD4<Float>        // wet, lightning, 1 when the atlas's sun channel is a distance to the shadow edge, 0
    var skyColour: SIMD4<Float>      // sky radiance (linear): what wet ground and water reflect
    var tintMul: SIMD4<Float>
    var tintAdd: SIMD4<Float>
    var skyMap: SIMD4<Float> = .zero  // the backdrop's sun column (0-1), the sun's azimuth (rad), 1 when a backdrop is bound (SALTLINE)
    var alive: SIMD4<Float> = .zero   // Alive.uniform: wind 0/1, a cloud shadow's darkness, how far the clouds have moved (m)
    var cubeAt: SIMD4<Float> = .zero  // where the surroundings picture was taken from (inches); w: 1 when the road's mirror rays are traced
}
struct SurfaceMaterialUniforms { var kind: Int32; var masked: Int32; var glow: Int32; var sunRed: Int32 = 0; var tint: Int32 = 0; var card: Int32 = 0, pad1: Int32 = 0, pad2: Int32 = 0 }   // sunRed: split light, the sun term is .r of its own texture

let surfaceShaderSource = """
#include <metal_stdlib>
using namespace metal;
struct SU { float4x4 vp; float4 eyeTime; float4 sun; float4 sunIrr; float4 skyMul; float4 fog; float4 weather; float4 skyColour; float4 tintMul; float4 tintAdd; float4 skyMap; float4 alive; float4 cubeAt; };
struct SM { int kind; int masked; int glow; int sunRed; int tint; int card; int pad1; int pad2; };   // card: a plant drawn on flat cards; glow 2: a road sign's reflective face   // tint 1: palm leaves (their colour was a Blender node graph, so they arrived white)
// Two pipelines from one shader: without the cut-out test, solid surfaces keep the GPU's hidden-surface removal (an Apple GPU then
// shades each pixel once); cut-out leaves (masked) are drawn after all of them with the test.
constant bool MASKED_PASS [[function_constant(0)]];
constant bool A2C [[function_constant(1)]];          // multisampled: leaf edges by coverage (smooth), not a hard cut
constant bool RT_ON [[function_constant(2)]];        // the wet road's mirror rays are traced against the level's own triangles (launch flag -rt)
struct SIn { float3 pos [[attribute(0)]]; float3 nrm [[attribute(1)]]; float2 uv [[attribute(2)]]; float2 luv [[attribute(3)]]; };
struct SV { float4 position [[position]]; float3 world; float3 nrm; float2 uv; float2 luv; };
vertex SV s_vert(SIn in [[stage_in]], constant SU &u [[buffer(1)]], constant SM &m [[buffer(2)]]) {
    SV o; float3 w = in.pos;
    if (m.kind == 1 && u.alive.x > 0.5) {        // one wind with gusts that travel (Alive.gust has the same lines): a plant on a card stands on its root and bends; leaves flutter and bob
        float2 p = w.xy / 39.37; float t = u.eyeTime.w, a = dot(p, float2(0.8, 0.6));
        float g = clamp(0.5 + 0.28 * sin(0.42 * t - 0.045 * a) + 0.22 * sin(0.97 * t - 0.021 * a + 1.7), 0.0, 1.0);
        float ph = t * (2.2 + 1.2 * g) + dot(w.xy, float2(0.011, 0.013));
        if (m.card != 0) { float top = 1.0 - clamp(in.uv.y, 0.0, 1.0); float b = (0.8 + 3.6 * g * g) * (0.65 + 0.35 * sin(ph)); w.xy += (float2(0.8, 0.6) * b + float2(-0.6, 0.8) * (0.5 * g * sin(ph * 2.3 + 1.0))) * (top * top); }
        else { float f = 0.35 + 1.5 * g; float q = ph + w.z * 0.021; w += float3(float2(sin(q) + 0.5 * sin(q * 2.7 + 1.3), 0.6 * cos(q * 1.7)) * f, sin(q * 1.3 + 0.7) * f * 0.8); }
    } else if (m.kind == 1) {        // foliage sways in the wind
        float ph = u.eyeTime.w * 2.3 + dot(w.xy, float2(0.011, 0.013));
        w.xy += float2(sin(ph) + 0.5 * sin(ph * 2.7 + 1.3), 0.6 * cos(ph * 1.7)) * (u.sunIrr.w * 1.2);
    }
    o.world = w; o.position = u.vp * float4(w, 1.0); o.nrm = in.nrm; o.uv = in.uv; o.luv = in.luv; return o;
}
static half3 tone(half3 x) {           // the bake's own curve (ow_bake.py tone): ACES fit, then sRGB (half precision: twice the rate on Apple GPUs)
    x = min(x, half3(48.0h));         // (half precision overflows in the curve above about 160: the sun's glint on water lost its red and showed cyan)
    x = clamp((x * (2.51h * x + 0.03h)) / (x * (2.43h * x + 0.59h) + 0.14h), 0.0h, 1.0h);
    return select(1.055h * pow(max(x, half3(0.0031308h)), half3(1.0h / 2.4h)) - 0.055h, 12.92h * x, x <= half3(0.0031308h));
}
static float s_hash(float2 p) { return fract(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
static float s_noise(float2 p) {
    float2 i = floor(p), f = fract(p); float2 w = f * f * (3.0 - 2.0 * f);
    return mix(mix(s_hash(i), s_hash(i + float2(1, 0)), w.x), mix(s_hash(i + float2(0, 1)), s_hash(i + float2(1, 1)), w.x), w.y);
}
fragment half4 s_frag(SV in [[stage_in]], constant SU &u [[buffer(1)]], constant SM &m [[buffer(2)]],
                      texture2d<half> albedo [[texture(0)]], texture2d<half> light [[texture(1)]], texture2d<half> sunTex [[texture(2)]], texture2d<half> skyTex [[texture(3)]], texturecube<half> surround [[texture(4)]], texture2d_array<half> detailTex [[texture(5)]], sampler tex [[sampler(0)]], sampler lin [[sampler(1)]],
                      raytracing::instance_acceleration_structure accel [[buffer(5), function_constant(RT_ON)]]) {
    float3 wdx = dfdx(in.world), wdy = dfdy(in.world); float2 udx = dfdx(in.uv), udy = dfdy(in.uv);    // (taken before the cut-out test)
    half4 a = albedo.sample(tex, in.uv);
    if (MASKED_PASS && a.a < (A2C ? 0.06h : 0.5h)) discard_fragment();
    // m.tint carries more than the tint (SurfaceWorld.init packs it): bits 0-3 the tint itself (1: palm leaves); bit 4: rock (two
    // layings of the detail layer are mixed where a face turns); bits 8-11: which layer of the scanned detail this kind of
    // surface takes, plus one (0: none); bits 12-23: one repeat of that layer, centimetres; bits 24-30: its mean roughness, hundredths
    int tintv = m.tint & 15; int dl = (m.tint >> 8) & 15;
    if (tintv != 0) {                      // the palm's own colours, as its Blender material made them (green leaflets, grey-brown bark)
        float nz = s_noise(in.world.xy / 39.37 * 1.7 + in.world.z / 39.37 * 0.9);
        a.rgb = tintv == 1 ? half3(mix(float3(0.09, 0.15, 0.03), float3(0.24, 0.27, 0.07), nz)) : half3(mix(float3(0.2, 0.17, 0.12), float3(0.34, 0.3, 0.22), nz)) * a.rgb;
    }
    half outA = 1.0h;
    if (A2C && MASKED_PASS) { half wa = max(half(fwidth(float(a.a))), 0.0001h); outA = saturate((a.a - 0.5h) / wa + 0.5h); }
    // a leaf's see-through texels carry no real colour (often white): where a filtered texel is half see-through, it is mostly
    // that, so the cut edge is darkened instead of fringed white (palm fronds against the sunset)
    if (MASKED_PASS && !A2C) a.rgb *= half(saturate((float(a.a) - 0.45) * 2.5));
    float3 v = u.eyeTime.xyz - in.world; float dist = length(v); half3 vd = half3(v / max(dist, 0.001));
    half3 n = half3(normalize(in.nrm)); if (dot(n, vd) < 0.0h) n = -n;
    half3 n0 = n; half puddle = 0.0h; half foam = 0.0h; half shoulder = 0.0h; int fm = int(u.tintAdd.w + 0.5);
    half dampD = 1.0h;                      // daylight: how damp this spot of the road still is (1 everywhere on a road wet from rain)
    // A plant drawn on a flat card is lit as the rounded thing it stands for (SALTLINE): its normal swings round from one edge
    // of the card to the other and leans up toward the top, so each crown has a sunlit side and a side in its own shade.
    half crown = 0.0h;
    if (m.card != 0) {
        float det = udx.x * udy.y - udx.y * udy.x; float sg = det < 0.0 ? -1.0 : 1.0;
        float3 T = (wdx * udy.y - wdy * udx.y) * sg; float3 B = (wdy * udx.x - wdx * udy.x) * sg; float tl = length(T);
        if (tl > 1e-7) {
            float su = in.uv.x * 2.0 - 1.0; float up = B.z >= 0.0 ? in.uv.y : 1.0 - in.uv.y;
            float3 nf = float3(n) * sqrt(max(1.0 - 0.85 * su * su, 0.05)) + (T / tl) * (0.92 * su) + float3(0.0, 0.0, clamp(up * 1.1 - 0.25, -0.2, 0.9));
            n = half3(normalize(nf)); crown = 1.0h;
        }
    }
    // the grain of asphalt and soil close to the eye (the baked colour is one texel every few centimetres): fades out where a
    // pixel covers more than the grain, a few metres from the camera
    half grain = 0.5h; half fine = 0.0h;
    if (m.kind == 3 || m.kind == 4) {
        float2 gp = in.world.xy / 39.37; float pix = max(length(wdx.xy), length(wdy.xy)) / 39.37;
        fine = half(saturate(1.0 - pix / 0.035));
        if (fine > 0.0h) {
            grain = half(s_noise(gp * 90.0) * 0.6 + s_noise(gp * 31.0 + 7.7) * 0.4);
            a.rgb *= 1.0h + fine * (grain - 0.5h) * (m.kind == 3 ? 0.5h : 0.7h) * (dl > 0 ? 0.45h : 1.0h);    // (with a scanned detail layer, most of the grain is its work)
        }
    }
    if (m.kind >= 3 && (fm & 2) == 0) {                     // (uniform per draw, so the derivatives below stay defined)
        // ground and road relief from their own pictures (SALTLINE): the light stones and dark cracks of the baked colour are
        // read as height, and the surface-gradient bump (Mikkelsen 2010) tilts the normal by it; no extra texture, a few
        // instructions, fading out by 60 m where a pixel covers more than a stone
        // (half as strong where a scanned detail layer gives the stones their real shape: the picture keeps the cracks and patches)
        float h = float(dot(a.rgb, half3(0.3h, 0.59h, 0.11h))) * (m.kind == 3 ? 0.9 : 2.2) * saturate(1.0 - dist / 2400.0) * (dl > 0 ? 0.5 : 1.0);
        float3 dpx = dfdx(in.world), dpy = dfdy(in.world); float3 nn = float3(n);
        float3 r1 = cross(dpy, nn), r2 = cross(nn, dpx); float det = dot(dpx, r1);
        float3 g = sign(det) * (dfdx(h) * r1 + dfdy(h) * r2);
        n = half3(normalize(abs(det) * nn - g));
    }
    // The small shape and shine of this kind of surface, from its scan (Experiments/SaltlineBake/detail_pack.py: one tiling layer
    // a kind; r g: the normal's tilt toward +u and +v, b: roughness, a: how open the point is to the sky, b and a relative to
    // their mean so the layer never changes a surface's average look). The layer is laid along the two world directions the
    // face looks along least (ground and road: x and y; a wall, a trunk, a rail: one level direction and straight down), read
    // once near the eye (twice on rock, where a face turns from one laying to the next, so no seam shows), and fades out where
    // a pixel covers more than its stones or the surface is far off: there this costs nothing.
    // nd is the normal the sun's own light meets. On a wet road n, which the mirror below uses, keeps a third of the tilt: the
    // film of water lies smoother than the stones under it.
    half3 nd = n; half dfade = 0.0h; half drel = 1.0h; half dopen = 1.0h;
    if (dl > 0 && (fm & 2) == 0) {
        float pixm = max(length(wdx), length(wdy)) / 39.37;                 // metres a pixel covers, the longer way
        dfade = half(saturate(2.0 - pixm / 0.06) * saturate(1.75 - dist / 1600.0));
        if (dfade > 0.0h) {
            float rep = max(float((m.tint >> 12) & 4095), 1.0) * 0.3937;      // one repeat of the layer, inches
            uint layer = uint(dl - 1); float3 an = abs(float3(n0));
            int ax1 = (m.kind == 3 || m.kind == 4 || (an.z >= an.x && an.z >= an.y)) ? 2 : (an.x >= an.y ? 0 : 1);
            float3 Tu = ax1 == 0 ? float3(0.0, 1.0, 0.0) : float3(1.0, 0.0, 0.0);
            float3 Tv = ax1 == 2 ? float3(0.0, 1.0, 0.0) : float3(0.0, 0.0, -1.0);
            half4 dt = detailTex.sample(tex, float2(dot(in.world, Tu), dot(in.world, Tv)) / rep, layer,
                                        gradient2d(float2(dot(wdx, Tu), dot(wdx, Tv)) / rep, float2(dot(wdy, Tu), dot(wdy, Tv)) / rep));
            float3 tilt = Tu * (float(dt.r) * 2.0 - 1.0) + Tv * (float(dt.g) * 2.0 - 1.0);
            if ((m.tint & 16) != 0) {
                float first = max(an.x, max(an.y, an.z));
                int ax2 = ax1 == 2 ? (an.x >= an.y ? 0 : 1) : (ax1 == 0 ? (an.y >= an.z ? 1 : 2) : (an.x >= an.z ? 0 : 2));
                float second = ax2 == 0 ? an.x : (ax2 == 1 ? an.y : an.z);
                float w2 = saturate((second / max(first, 0.001) - 0.6) / 0.4) * 0.5;
                if (w2 > 0.02) {
                    float3 Su = ax2 == 0 ? float3(0.0, 1.0, 0.0) : float3(1.0, 0.0, 0.0);
                    float3 Sv = ax2 == 2 ? float3(0.0, 1.0, 0.0) : float3(0.0, 0.0, -1.0);
                    half4 dt2 = detailTex.sample(tex, float2(dot(in.world, Su), dot(in.world, Sv)) / rep, layer,
                                                 gradient2d(float2(dot(wdx, Su), dot(wdx, Sv)) / rep, float2(dot(wdy, Su), dot(wdy, Sv)) / rep));
                    tilt = mix(tilt, Su * (float(dt2.r) * 2.0 - 1.0) + Sv * (float(dt2.g) * 2.0 - 1.0), w2); dt = mix(dt, dt2, half(w2));
                }
            }
            float3 nflat = float3(n0); tilt -= nflat * dot(tilt, nflat);     // along the surface (the laying is only nearly so)
            float lean = float(dfade) * (m.kind == 5 ? 1.0 : 0.85);
            nd = half3(normalize(float3(n) + tilt * lean));
            n = m.kind == 3 ? half3(normalize(float3(n) + tilt * (lean * 0.3))) : nd;
            drel = mix(1.0h, dt.b * 2.0h, dfade); dopen = mix(1.0h, clamp(dt.a * 2.0h, 0.45h, 1.3h), dfade);
        }
    }
    if (m.kind == 3 && (fm & 2) == 0) {    // standing water in the road's dips: flat and black, a sharp mirror
        // Water stands where a road holds it: in the ruts the wheels have pressed (1.0 and 2.6 m from the middle, both lanes) and
        // along the edges, in long strips; elsewhere only in the odd dip. (The road's own picture is laid across it: u is the way across.)
        float2 pp = in.world.xy / 39.37;
        float ax = abs(in.uv.x - 0.5) * 10.6, d1 = (ax - 1.0) / 0.4, d2 = (ax - 2.6) / 0.4;
        float rut = max(exp(-d1 * d1), exp(-d2 * d2));
        float nz = s_noise(pp * 0.2) * 0.6 + s_noise(pp * 1.3 + 13.1) * 0.4 + rut * 0.13 + smoothstep(3.2, 3.9, ax) * 0.1;
        // In daylight the road is drying: most of it dry and matt, water left only in the low places, each ringed by a damp margin.
        bool drying = u.skyMap.z > 2.5;
        // (first daylight frames from the iPhone, 23 December 07:15: with the damp margin starting at 0.57 nearly the whole road was
        //  a mirror and lay under white sheets of sky. A dry road: water only in the deepest dips, a narrow damp rim round each.)
        puddle = half(smoothstep(drying ? 0.9 : 0.6, drying ? 0.94 : 0.68, nz)); n = normalize(mix(n, n0, puddle));
        if (drying) dampD = half(smoothstep(0.84, 0.93, nz));
        shoulder = half(smoothstep(3.9, 4.1, ax));
    }
    if (m.kind == 2 && u.skyMap.z > 0.5) {
        // the sea (SALTLINE): long swells and short chop (sums of travelling waves, deep-water speeds), calmer to the eye far off
        float2 p = in.world.xy / 39.37; float tt = u.eyeTime.w; float2 g = float2(0.0);
        const float4 WV[6] = { float4(0.82, 0.57, 0.11, 0.030), float4(0.55, 0.83, 0.19, 0.016), float4(0.97, -0.24, 0.37, 0.007),
                               float4(-0.3, 0.95, 0.71, 0.0035), float4(0.7, -0.71, 1.37, 0.0018), float4(-0.86, -0.5, 2.6, 0.0009) };
        float hw = 0.0;
        for (int i = 0; i < 6; i++) { float k = WV[i].z; float ph = k * dot(WV[i].xy, p) - sqrt(9.81 * k) * tt + float(i) * 1.7; g += WV[i].xy * (WV[i].w * k * cos(ph)); hw += WV[i].w * sin(ph); }
        // white water: crests that break (the tallest summed swells, torn by noise into streaks), thinning out with distance
        float fz = s_noise(p * 0.9 + float2(tt * 0.3, 0.0)) * 0.6 + s_noise(p * 3.7 - float2(0.0, tt * 0.5)) * 0.4;
        foam = half(smoothstep(0.028, 0.05, hw + (fz - 0.5) * 0.03) * saturate(1.0 - dist / (900.0 * 39.37)));
        g *= 3.0 * saturate(1.0 - dist / (1400.0 * 39.37)) + 0.25;
        n = half3(normalize(float3(-g.x, -g.y, 1.0)));
    }
    if (dfade > 0.0h) nd = normalize(mix(nd, n0, puddle)); else nd = n;      // (standing water covers the stones; without a detail layer there is one normal, as before)
    half3 ind = light.sample(lin, in.luv).rgb;                         // indirect light: sky and every bounce
    if (m.kind == 1) ind = max(ind * 1.35h, half3(u.skyColour.rgb) * 0.2h);    // a leaf in deep shade still sees a patch of sky (and the evening sky is most of the light there is)
    if (u.skyMap.z > 2.5) {
        // Daylight shade as a camera records it: under trees and overhangs the baked light falls to a fifth of the open sky's and
        // less, and the picture went black there while the road beside it was exposed for the sun. Light below the open sky's own
        // is drawn up toward it (a fifth becomes two fifths), so shade keeps its shape and its colours; open ground is unchanged.
        half3 e0 = half3(u.skyColour.rgb) * 3.14159h;
        ind = select(ind, e0 * pow(max(ind, half3(0.0001h)) / e0, half3(0.6h)), ind < e0);
    }
    ind *= dopen;                                                      // the scanned detail: hollows between stones and in bark see less of the sky (1 without a layer)
    if (u.weather.w > 0.5) return half4(a.rgb * ind, 1.0h);            // -gpu-probe "plainShade": two texture reads, no lighting maths
    half4 S = sunTex.sample(lin, in.luv); half sunA = m.sunRed != 0 ? S.r : S.a;   // split light: own 8-bit texture; else the atlas's alpha
    if (u.weather.z > 0.5) {               // distance to the shadow edge (0.5 on it): a straight, sharp edge at any texel size, eased over one pixel
        half code = sunA; half w = half(max(fwidth(float(code)), m.kind == 5 ? 0.24 : ((m.kind == 3 || m.kind == 4) && u.skyMap.z > 2.5 ? 0.16 : 0.06)));     // (mid-day road and ground: the shade of palm crowns as soft dapples, not hard blots the size of the light's texels)
        sunA = smoothstep(0.5h - w, 0.5h + w, code);
    }
    if (u.alive.y > 0.0) {                 // clouds' shadows slide over land and sea (Alive.sunPast has the same lines)
        float2 cq = in.world.xy / 39.37 - u.alive.zw; float cv = sin(cq.x * 0.0131 + 1.3 * sin(cq.y * 0.0093)) + sin(cq.y * 0.0117 + 1.1 * sin(cq.x * 0.0071 + 2.0));
        sunA *= half(1.0 - u.alive.y * smoothstep(0.6, 1.3, cv));
    }
    half cosl = max(dot(nd, half3(-u.sun.xyz)), 0.0h) * mix(1.0h, min(dopen, 1.0h), 0.5h);    // (nd: the scanned detail's normal; its hollows are half in their own shade)
    if (m.kind == 1) cosl = crown > 0.5h ? saturate((dot(n, half3(-u.sun.xyz)) + 0.3h) / 1.3h)        // a crown: its sunward side lit, the light wrapping a little way round
                                         : 0.3h + 0.7h * abs(dot(n, half3(-u.sun.xyz)));              // a leaf is lit from either side (thin, it passes and scatters the light)
    half open = saturate(sunA * 1.4h + 0.15h);                          // rain only wets what the sky can reach
    half wet = (u.skyMap.w > 0.5 ? 0.0h : half(u.weather.x)) * smoothstep(0.55h, 0.9h, n.z) * open;   // skyMap.w: only roads get wet (SALTLINE)
    half roadWet = m.kind == 3 ? half(u.weather.x) * dampD : 0.0h;            // rain wets the road in shade as in sun     // a wet road: darker, and a mirror for the sky (SALTLINE)
    if (m.kind == 5 && u.skyMap.z > 2.5) a.rgb = min(a.rgb * 2.2h, half3(1.0h));      // mid-day: the rail's picture was painted for the evening (dark zinc under a bright mirror); weathered zinc in daylight is a pale grey, as in the rendered frames
    if (m.kind == 1 && u.skyMap.z < 2.5) { half la = dot(a.rgb, half3(0.3h, 0.59h, 0.11h)); a.rgb = max(mix(half3(la), a.rgb, 1.15h), half3(0.0h)) * 0.85h; }   // leaves: their own green, not silver (evening; at mid-day their picture's own colour)
    half3 alb = a.rgb * (1.0h - 0.45h * wet) * (1.0h - 0.48h * roadWet) * (1.0h - 0.5h * puddle * roadWet);
    if (shoulder > 0.0h && u.skyMap.z < 2.5) { half sl = dot(alb, half3(0.3h, 0.59h, 0.11h)); alb = mix(alb, mix(half3(sl), alb, 0.6h) * 0.5h, shoulder); }     // wet gravel: dark and grey, not a pale strip
    half3 c = alb * 0.31831h * (ind * half3(u.skyMul.rgb) + half3(u.sunIrr.rgb) * cosl * sunA * (m.kind == 1 ? 0.6h : 1.0h));
    if (m.glow == 1) c += a.rgb * half(u.skyMul.w) * 0.9h;            // windows and lamps at night
    if (m.glow == 2) c += a.rgb * 0.5h;                               // a road sign's reflective sheeting: bright toward the driver in any light
    if (m.kind == 1 && u.skyMap.z > 0.5) {
        // leaves against the low sun glow through (thin leaves pass a warm part of the light), and no two plants are quite the same colour
        half back = half(pow(saturate(dot(-float3(vd), -float3(u.sun.xyz))), 5.0));
        // looking toward the sun we see the shaded side of the leaves (a card's light is baked for its lit side): dark silhouettes
        half toward = half(pow(saturate(dot(-float3(vd), -float3(u.sun.xyz)) * 1.15), 2.0));
        c *= 1.0h - 0.25h * toward;
        c += alb * alb * half3(u.sunIrr.rgb) * sunA * back * 0.22h;
        // wet leaves after the rain: each mirrors a little of what faces it (the bright evening sky, or the dark hill), most where
        // its face lies along the line of sight; the light parts of its own picture are the faces turned outward
        // (a plant drawn on a card has no leaf faces to mirror anything: a faint shine on the light parts of its picture and no more.
        //  Lit by its made-up round normal, a whole card turned pale and read as a paper cut-out.)
        half nv = abs(dot(n, vd)); half fl = crown > 0.5h ? 0.03h : 0.04h + 0.3h * pow(1.0h - nv, 4.0h);
        half3 rl = reflect(-vd, n); half toGlow = saturate(dot(normalize(half3(rl.x, rl.y, 0.25h)), normalize(half3(half(-u.sun.x), half(-u.sun.y), 0.0h))) * 0.5h + 0.5h);
        half3 mir = half3(u.skyColour.rgb) * (0.35h + 2.4h * toGlow * toGlow) * mix(half3(0.8h, 0.9h, 1.15h), half3(1.5h, 1.0h, 0.62h), toGlow);
        // mid-day: a leaf's waxy face mirrors the bright sky it is turned to, about as bright as the light that reaches it. That grey
        // sheen over the green is what a real leaf looks like at noon; without it every plant is one flat saturated green.
        if (u.skyMap.z > 2.5) { mir = ind * half3(u.skyMul.rgb) * (0.31831h * 1.6h); fl = crown > 0.5h ? 0.04h : 0.05h + 0.3h * pow(1.0h - nv, 4.0h); }
        half faceOut = saturate(dot(a.rgb, half3(0.3h, 0.59h, 0.11h)) * 5.0h);
        c += mir * fl * (crown > 0.5h ? faceOut * faceOut : 0.35h + 0.65h * faceOut) * 0.9h;
        half3 hvl = normalize(vd - half3(u.sun.xyz)); c += half3(u.sunIrr.rgb) * sunA * pow(saturate(abs(dot(n, hvl))), 24.0h) * faceOut * (u.skyMap.z > 2.5 ? 0.05h : 0.12h);     // and points of the sun where it reaches them
        float2 cell = floor(in.world.xy / (39.37 * 3.0)); half vary = half(s_hash(cell) - 0.5);
        c *= half3(1.0h + 0.16h * vary, 1.0h + 0.06h * vary, 1.0h - 0.1h * vary);
    }
    if (m.kind >= 3) {                                                   // the low sun glinting on stones, asphalt and damp mud
        half3 hv = normalize(vd - half3(u.sun.xyz)); half nh = saturate(dot(n, hv));
        half shine = m.kind == 3 ? 0.07h + 0.5h * roadWet : 0.035h;
        // (with a scanned detail layer each stone glints by its own tilt and smoothness: gloss is 1 at the layer's mean roughness,
        //  more on its smoother points, less on its rougher; without a layer nd is n and gloss 1, as before)
        half gloss = clamp(2.0h - drel, 0.5h, 1.6h); half nhd = saturate(dot(nd, hv));
        c += half3(u.sunIrr.rgb) * sunA * cosl * shine * gloss * gloss * pow(nhd, (m.kind == 3 ? 90.0h : 40.0h) * gloss) * 6.0h;
        if (m.kind == 3) c += half3(u.sunIrr.rgb) * sunA * roadWet * (pow(nh, 600.0h) * (4.0h + 30.0h * puddle) + pow(nh, 40.0h) * 0.25h);   // the sun's streak on the wet road
    }
    if (m.kind == 0 && dfade > 0.0h) {      // rock and bark, damp after the rain: the low sun on their smoother faces, and the sky's light along their edges
        half3 hv = normalize(vd - half3(u.sun.xyz)); half gloss = clamp(2.0h - drel, 0.5h, 1.6h);
        c += half3(u.sunIrr.rgb) * sunA * cosl * pow(saturate(dot(nd, hv)), 28.0h * gloss) * (0.05h * gloss * gloss * dfade);
        c += ind * half3(u.skyMul.rgb) * (pow(1.0h - saturate(dot(nd, vd)), 4.0h) * 0.06h * gloss * dfade);
    }
    half dayRail = u.skyMap.z > 2.5 ? 1.0h : 0.0h;                       // mid-day: the rail is weathered zinc (the level's daylight picture of it): mostly matt, a dull mirror
    if (m.kind == 5) c *= mix(0.28h, 0.7h, dayRail);                     // steel: little diffuse light, mostly reflection (below)
    half mirror = m.kind == 2 || m.kind == 5 ? 1.0h : max(wet, roadWet);    // water, steel and wet ground reflect the sky
    if (mirror > 0.0h) {
        half fres = 0.04h + 0.96h * pow(1.0h - saturate(dot(n, vd)), 5.0h);
        // wet asphalt: a soft sheen broken up by its stones where the film is thin, a sharp mirror where water stands
        // (rough wet stone throws light back over a wider angle than a smooth film: a floor under the film's own reflectance)
        // (with a scanned detail layer the sheen is broken up by the stones themselves, as far as the layer reaches: its smoother
        //  points and the hollows where the water gathers mirror more, the rough tops that stand out of the film less)
        half grainD = grain; half fineD = fine;
        if (dfade > 0.0h) { grainD = mix(grain, saturate(0.5h + (1.0h - drel) * 0.9h + (1.0h - dopen) * 0.35h), dfade); fineD = max(fine, dfade); }
        if (m.kind == 3) fres = mix((fres * 0.8h + 0.07h) * (0.5h + 0.6h * mix(1.0h, grainD * 1.7h, fineD)), min(fres * 1.3h + 0.02h, 1.0h), puddle);
        if (m.kind == 5) fres = 0.35h + 0.65h * pow(1.0h - saturate(dot(n, vd)), 5.0h);           // zinc: a metal's reflectance
        if (m.kind == 5) fres *= clamp(1.5h - 0.5h * drel, 0.6h, 1.4h);                           // each zinc crystal a little brighter or duller than the next (1 without a layer)
        half3 env = half3(u.skyColour.rgb);
        bool around = m.kind == 3 && u.skyColour.w > 0.5;
        if (u.skyMap.z > 0.5 && !around) {                              // the backdrop itself, seen in the mirror direction
            float3 r = reflect(-float3(vd), float3(n)); r.z = abs(r.z);
            float az = atan2(r.y, r.x); float el = asin(clamp(r.z, -1.0, 1.0));
            float2 suv = float2(fract(u.skyMap.x - (az - u.skyMap.y) / 6.2831853), clamp(u.skyMap.z > 1.5 ? (1.3089969 - el) / 1.5707963 : 0.5 - el / 3.14159265, 0.001, 0.999));
            half3 sk = skyTex.sample(tex, suv, level(m.kind == 2 ? 1.5 : (m.kind == 5 ? 3.5 : 3.0 - 2.7 * float(puddle)))).rgb; if (u.skyMap.z > 2.5 && u.skyMap.z < 3.5) sk = 1.0h - pow(1.0h - saturate(sk), half3(2.2h)); env = pow(sk, half3(2.2h)) * (m.kind == 3 && u.skyMap.z < 2.5 ? half3(1.75h, 1.5h, 1.3h) : half3(1.5h));
            if (m.kind == 3) { half el2 = dot(env, half3(0.3h, 0.59h, 0.11h)); env = mix(half3(el2), env, 0.78h); }
        }
        if (around) {                 // what stands beside the road, seen in the wet: the palms and the hillside as dark shapes against the sky's glow
            float3 r = reflect(-float3(vd), float3(n)); r.z = abs(r.z) + 0.02;      // (the picture of the car's surroundings, drawn one side a frame)
            // Ray tracing (-rt): the mirror ray is followed through the level's solid triangles (ground, rails, posts, trunks, rock,
            // signs). Where it lands, the surroundings picture is read toward that very point, so a post's reflection stands under the
            // post and a trunk's under the trunk. Without it the picture is read along the mirror direction, as from the car.
            float3 look = r; bool struck = false;
            if (RT_ON && u.cubeAt.w > 0.5 && dist < 1400.0) {
                raytracing::ray rr; rr.origin = in.world + float3(n0) * 1.5; rr.direction = normalize(r); rr.min_distance = 2.0; rr.max_distance = 6000.0;
                raytracing::intersector<raytracing::triangle_data, raytracing::instancing> isect;
                isect.force_opacity(raytracing::forced_opacity::opaque);
                auto hit = isect.intersect(rr, accel, 0xFF);
                if (hit.type != raytracing::intersection_type::none) { look = rr.origin + rr.direction * hit.distance - u.cubeAt.xyz; struck = true; }
            }
            // (where a ray struck something solid the picture is read a little softer: its edge there is the ray's own, exact, and
            //  the small picture's texels must not show through it as steps)
            half4 sc4 = surround.sample(tex, look, level((struck ? 3.2 : 2.8) - 2.2 * float(puddle)));          // (a: 1 where the level itself was drawn, 0 where only the far world shows)
            half3 sc = sc4.rgb;
            // that picture is as the screen shows it (after the camera's curve); back to light, so a mirror is never brighter than what it mirrors
            half3 shown = pow(max(sc, half3(0.0h)), half3(2.2h));
            half3 ev = shown / max(half3(1.25h) - shown, half3(0.2h)) * (0.8h / max(half(u.sun.w), 0.2h)) * (u.skyMap.z > 2.5 ? half3(1.0h) : half3(1.08h, 1.0h, 0.94h));
            // what the picture shows of the far world (sky, clouds, sun, far hills) is mirrored from the far world itself, at its own
            // detail: a small cube would blur the clouds away. The level's own shapes (palms, trunks, rails) stay from the picture.
            if (u.skyMap.z > 0.5) {
                float3 rn = normalize(r); float az = atan2(rn.y, rn.x); float el = asin(clamp(rn.z, -1.0, 1.0));
                float2 suv = float2(fract(u.skyMap.x - (az - u.skyMap.y) / 6.2831853), clamp(u.skyMap.z > 1.5 ? (1.3089969 - el) / 1.5707963 : 0.5 - el / 3.14159265, 0.001, 0.999));
                half3 sk = skyTex.sample(tex, suv, level(2.6 - 2.4 * float(puddle))).rgb; if (u.skyMap.z > 2.5 && u.skyMap.z < 3.5) sk = 1.0h - pow(1.0h - saturate(sk), half3(2.2h));
                ev = mix(pow(sk, half3(2.2h)) * (u.skyMap.z < 2.5 ? half3(1.75h, 1.5h, 1.3h) : half3(1.5h)), ev, struck ? 1.0h : saturate(sc4.a));
            }
            // beads of water on the stones near the eye, each a point of that light (they pass under the car, they do not swim)
            // (only where a bead covers more than a pixel, so nothing glitters or crawls: the nearest few metres)
            half nearB = saturate(1.0h - 2.9h * (1.0h - fine));
            if (nearB > 0.0h) { half bead = half(s_noise(in.world.xy / 39.37 * 60.0)); ev *= 1.0h + nearB * smoothstep(0.8h, 0.97h, bead) * 2.5h * (1.0h - puddle); }
            half el3 = dot(ev, half3(0.3h, 0.59h, 0.11h)); env = mix(half3(el3), ev, 0.85h);
        }
        half seen = m.kind == 3 ? (around ? 1.0h : 0.62h + 0.38h * saturate(sunA * 1.2h)) : (m.kind == 4 ? open : 1.0h);
        // steel shows its own picture in what it mirrors (dirt, bolts, rust and seams are duller than clean zinc)
        half3 zinc = m.kind == 5 ? saturate(a.rgb / 0.44h) : half3(1.0h);
        c += mirror * fres * env * half3(u.skyMul.rgb) * seen * (m.kind == 5 ? half3(0.4h, 0.42h, 0.45h) * zinc * mix(1.0h, 0.45h, dayRail) : (m.kind == 2 ? (u.skyMap.z > 2.5 ? half3(0.42h, 0.5h, 0.58h) : half3(0.86h, 0.76h, 0.7h)) : half3(1.0h)));
        if (m.kind == 5) {                                               // the low sun running along the rail
            half nh = saturate(dot(n, normalize(vd - half3(u.sun.xyz))));
            c += half3(u.sunIrr.rgb) * sunA * (dayRail > 0.5h ? pow(nh, 40.0h) * 0.08h : pow(nh, 140.0h) * 0.55h) * zinc;
        }
        if (m.kind == 2) {                                               // the sun's glitter on the water
            half nh = saturate(dot(n, normalize(vd - half3(u.sun.xyz))));
            c += half3(u.sunIrr.rgb) * sunA * (pow(nh, 500.0h) * 12.0h + pow(nh, 70.0h) * 1.1h + pow(nh, 14.0h) * 0.12h);    // glitter, its bright core, the wide golden path
            // the path is made of countless small faces that flash and go: each half-metre of water turns a little, six times a second
            float2 pc = floor(in.world.xy / 39.37 * 2.2); float tw = floor(u.eyeTime.w * 6.0);
            half3 n2 = normalize(n + half3(half(s_hash(pc + tw) - 0.5), half(s_hash(pc + tw + 17.3) - 0.5), 0.0h) * 0.22h);
            c += half3(u.sunIrr.rgb) * sunA * pow(saturate(dot(n2, normalize(vd - half3(u.sun.xyz)))), 260.0h) * 7.0h * half(saturate(1.0 - dist / (140.0 * 39.37)));
        }
    }
    if (m.kind == 3 && u.skyMap.z > 2.5 && roadWet < 0.999h) {
        // Dry asphalt at mid-day, seen along its length: the tops of its stones mirror the sky, faintly underfoot and more and more
        // toward the distance, so a real road pales to a grey-white ribbon far ahead and a shadow lying on it is never black
        // (the sun is shaded there, the sky is not). Without this the dry road was one flat dark grey from bonnet to horizon.
        half graze = pow(1.0h - saturate(dot(n, vd)), 4.0h);
        float3 r = reflect(-float3(vd), float3(n)); r.z = abs(r.z);
        float az = atan2(r.y, r.x); float el = asin(clamp(r.z, -1.0, 1.0));
        float2 suv = float2(fract(u.skyMap.x - (az - u.skyMap.y) / 6.2831853), clamp((1.3089969 - el) / 1.5707963, 0.001, 0.999));
        half3 sk = skyTex.sample(tex, suv, level(5.0)).rgb; if (u.skyMap.z < 3.5) sk = 1.0h - pow(1.0h - saturate(sk), half3(2.2h));
        half3 envd = pow(sk, half3(2.2h)) * 1.5h; envd = mix(half3(dot(envd, half3(0.3h, 0.59h, 0.11h))), envd, 0.6h);
        c += envd * half3(u.skyMul.rgb) * (0.03h + 0.3h * graze) * (1.0h - roadWet) * mix(1.0h, 0.55h + grain * 0.9h, fine);
    }
    if (foam > 0.0h) c = mix(c, half3(0.75h) * 0.31831h * (ind * half3(u.skyMul.rgb) + half3(u.sunIrr.rgb) * max(cosl, 0.35h) * sunA), foam * 0.85h);
    c += a.rgb * half(u.weather.y) * 0.12h;                             // lightning
    half3 s = tone(c * half(u.sun.w));
    if (u.skyMap.z > 0.5 && (fm & 1) == 0) {
        float3 dv = -float3(vd); float az = atan2(dv.y, dv.x);
        float2 huv = float2(fract(u.skyMap.x - (az - u.skyMap.y) / 6.2831853), u.skyMap.z > 1.5 ? (1.3089969 - 0.11) / 1.5707963 : 0.5 - 0.035);
        half3 hz = skyTex.sample(tex, huv, level(5.0)).rgb; if (u.skyMap.z > 2.5 && u.skyMap.z < 3.5) hz = 1.0h - pow(1.0h - saturate(hz), half3(2.2h));
        // the air between: thicker to the eye toward the low sun, where the damp air glows (palms and hills fade into gold)
        float toSun = saturate(dot(dv, -u.sun.xyz)); toSun = toSun * toSun * toSun;
        half fa = half(1.0 - exp(-dist * (1.0 + 1.8 * toSun) / ((u.skyMap.z > 2.5 ? 7000.0 : 1700.0) * 39.37))) * 0.92h;       // (mid-day air is clear: a far hill, not the next bend, takes its colour)
        s = mix(s, hz, fa);
    }
    half f = half(1.0 - exp(-dist * u.fog.w)); s = mix(s, half3(u.fog.rgb), f);
    return half4(s * half3(u.tintMul.rgb) + half3(u.tintAdd.rgb), outA);
}
"""

final class SurfaceWorld {
    struct Material { let region: String; let masked: Bool; let kind: Int32; let glow: Bool; var small = false; var stones = false; var tint: Int32 = 0; var card = false; var sign = false; var lod: Int8 = 0 }      // lod: 1 a tree as real geometry (drawn near), 2 its card (drawn far)
    struct Info { let name: String; let lo: SIMD3<Float>; let hi: SIMD3<Float>; let materials: [Int] }
    /// A tile on the GPU, with its triangles kept on the CPU too (collisions for free walking) and its light probes.
    final class Tile {
        let info: Info; let vertices: MTLBuffer; let indices: MTLBuffer; let light: MTLTexture; let sun: MTLTexture; let sunRed: Bool
        let draws: [(material: Int, first: Int, count: Int)]
        let positions: [SIMD3<Float>]; let triangles: [UInt32]; let buckets: [Int: [Int32]]
        let probePlaces: [SIMD4<Float>]; let probeSky: [Float]      // x y z sun; average indirect light (luminance)
        let probeGrid: [Int: [Int]]; let openSky: Float              // probes by 2 m square; this tile's open-sky light (brightest tenth)
        /// Each draw's own box (30 inches wider than its corners: leaves sway), for the view test draw by draw; empty: no such test.
        var drawLo: [SIMD3<Float>] = []; var drawHi: [SIMD3<Float>] = []
        /// Bytes this tile holds on the GPU (corners, triangles, light) and on the CPU (what collisions need), for the status file.
        var gpuBytes = 0; var cpuBytes = 0
        init(info: Info, vertices: MTLBuffer, indices: MTLBuffer, light: MTLTexture, sun: MTLTexture, sunRed: Bool, draws: [(material: Int, first: Int, count: Int)], positions: [SIMD3<Float>], triangles: [UInt32],
             buckets: [Int: [Int32]], probePlaces: [SIMD4<Float>], probeSky: [Float]) {
            self.info = info; self.vertices = vertices; self.indices = indices; self.light = light; self.sun = sun; self.sunRed = sunRed; self.draws = draws; self.positions = positions; self.triangles = triangles
            self.buckets = buckets; self.probePlaces = probePlaces; self.probeSky = probeSky
            var g: [Int: [Int]] = [:]; for (k, q) in probePlaces.enumerated() { g[Tile.square(q.x, q.y), default: []].append(k) }; probeGrid = g
            let sorted = probeSky.sorted(); openSky = sorted.count >= 10 ? sorted[sorted.count * 9 / 10] : 0
        }
        static func square(_ x: Float, _ y: Float) -> Int { let i = Int((x / 80).rounded(.down)), j = Int((y / 80).rounded(.down)); return (i &* 73_856_093) ^ (j &* 19_349_663) }
    }
    static let cell: Float = 40                       // collision buckets: 1 m squares
    static func bucket(_ x: Float, _ y: Float) -> Int { let i = Int((x / cell).rounded(.down)), j = Int((y / cell).rounded(.down)); return (i &* 73_856_093) ^ (j &* 19_349_663) }

    let device: MTLDevice; let store: RegionStore
    let infos: [Info]; let materials: [Material]
    let sunTravels: SIMD3<Float>; let sunIrradiance: SIMD3<Float>; let skyRadiance: SIMD3<Float>; let exposure: Float
    /// The light atlases' fourth channel holds a distance to the shadow edge (surface_bake.py sun_code), not plain sun reach.
    let sunDistance: Bool
    /// Tiles closer than this (inches, horizontally) are kept on the GPU and drawn; the next ones along the way are fetched early.
    var reach: Float = 180 * 39.37
    private var tiles: [String: Tile] = [:]; private var textures: [Int: MTLTexture] = [:]
    private var loadingTiles: Set<String> = []; private var loadingMaterials: Set<Int> = []; private var badTiles: Set<String> = []
    private var badMaterials: Set<Int> = []
    private var materialContents: [Int: SHA256.Digest] = [:]
    private var pendingContents: [SHA256.Digest: Set<Int>] = [:]
    private let lock = NSLock(); private let loader = DispatchQueue(label: "jsnow.surface.loader", qos: .userInitiated, attributes: .concurrent)
    private let library: MTLLibrary; private var pipelines: [UInt: MTLRenderPipelineState] = [:]
    private let depthState: MTLDepthStencilState; private let textureSampler: MTLSamplerState; private let lightSampler: MTLSamplerState
    private let grey: MTLTexture; private let vertexDescriptor: MTLVertexDescriptor
    /// Reference for the probes' sky light (the open sky of this level), so that 1 means "out in the open" as the actors expect.
    private var openSky: Float = 0
    /// A 360-degree picture of the world beyond the level (SALTLINE's sky.jpg), reflected by water and wet roads; skyMap as SurfaceUniforms.skyMap.
    var skyTexture: MTLTexture?; var skyMap = SIMD4<Float>(0, 0, 0, 0)
    /// The scanned detail of surfaces (Experiments/SaltlineBake/detail_pack.py; the level header's "detail"): one tiling layer a
    /// kind of surface (asphalt, gravel, rock, bark, steel) holding the scan's normal tilt, roughness and openness to the sky,
    /// which the surface shader lays over the baked picture near the eye. The layers are regions of the level like tiles and
    /// materials (fetched and checked against the level's sha256 list). Until they have arrived, and for good in a level without
    /// them, a one-texel neutral layer is bound: no tilt, mean roughness, mean openness, so the picture is exactly as before.
    private struct DetailLayer { let region: String; let kind: String }
    private var detailLayers: [DetailLayer] = []; private var detailSize = 0, detailLevels = 0
    private var detailTexture: MTLTexture?
    /// 0: this level has no detail layers; 1: waiting for them; 2: on the GPU; 3: they could not be had (neutral layer stays).
    private(set) var detailState = 0
    /// What a pass binds at texture 5 of the surface shader.
    var detailForPass: MTLTexture? { lock.lock(); defer { lock.unlock() }; return detailTexture }
    /// A cube picture of what stands round the player's car (SALTLINE draws it one side a frame): the wet road mirrors it, so the
    /// trees beside the road lie dark in it and the sky's glow bright between them. nil: the road mirrors the backdrop alone.
    var surroundCube: MTLTexture?
    /// Ray tracing (launch flag -rt): the level's triangles near the car in the GPU's own structures, for the wet road's mirror rays.
    var roadRays: RoadRays?; var cubeCentre = SIMD3<Float>(0, 0, 0); private(set) var raysTraced = false
    private lazy var cutOutMaterials: Set<Int> = { var s = Set<Int>(); for (i, m) in materials.enumerated() where m.masked { s.insert(i) }; return s }()
    private lazy var noCube: MTLTexture? = device.makeTexture(descriptor: MTLTextureDescriptor.textureCubeDescriptor(pixelFormat: .rgba8Unorm, size: 1, mipmapped: false))
    /// Rain on the ground without the open world's weather (0 dry - 1 soaked), when no open world sets it.
    var wetness: Float = 0
    /// Plants (foliage materials) left out entirely, or drawn only in tiles nearer than this (inches): for measuring and for the GPU budget.
    var skipFoliage = false; var foliageReach: Float = .infinity
    /// How far grass, ferns and low shrubs are drawn (inches); .infinity: everywhere.
    var smallPlantReach: Float = .infinity
    /// Trees as real geometry are drawn in tiles nearer than this (inches); beyond it, and in the car's mirror picture, their cards.
    var treeReach: Float = 110 * 39.37
    /// Parts of the shading left out (self-driving test): 1 haze, 2 relief and puddles.
    var featureMask = 0
    /// Lamps and lit windows when the world is not live (SALTLINE at dusk: the streetlights are on).
    var glowLevel: Float = 0
    /// How far the roadside stones and pebbles are drawn (inches).
    var stoneReach: Float = .infinity
    private(set) var lastTiles = 0, lastTriangles = 0, framesMissingTiles = 0, tileLoadErrors = 0

    init(device: MTLDevice, header h: [String: Any], store: RegionStore) throws {
        self.device = device; self.store = store
        func floats(_ v: Any?) -> [Float] { (v as? [NSNumber] ?? []).map { $0.floatValue } }
        func v3(_ v: Any?) -> SIMD3<Float> { let f = floats(v); return f.count >= 3 ? SIMD3(f[0], f[1], f[2]) : .zero }
        guard let ts = h["tiles"] as? [[String: Any]], let ms = h["materials"] as? [[String: Any]] else { throw PackError(description: "surface level: no tiles or materials") }
        // The scanned detail layers (detail_pack.py; -no-detail leaves them out): which kind of surface takes which layer, how
        // large one repeat of it is, its mean roughness. Packed into the tint of each material of that kind (bits 8 to 30),
        // where the surface shader reads them (see s_frag); the layers themselves are loaded after everything else is set up.
        var layersFound: [DetailLayer] = []; var detailBits: [String: Int32] = [:]; var sizeFound = 0, levelsFound = 0
        if let dh = h["detail"] as? [String: Any], let layerList = dh["layers"] as? [[String: Any]], !LaunchArgs.all.contains("-no-detail") {
            let size: Int = (dh["size"] as? NSNumber)?.intValue ?? 0, levels: Int = (dh["levels"] as? NSNumber)?.intValue ?? 0
            if size >= 64, size <= 2048, size & (size - 1) == 0, levels >= 1, levels <= 12, (size >> (levels - 1)) >= 1 {
                for l in layerList {
                    guard layersFound.count < 15, let region = l["region"] as? String, let cls = l["class"] as? String, store.infos[region] != nil else { continue }
                    let mm: Int = (l["millimetres"] as? NSNumber)?.intValue ?? 2000
                    let cm: Int = min(max(mm / 10, 5), 4095)
                    let rough: Float = (l["roughness"] as? NSNumber)?.floatValue ?? 0.6
                    let r100: Int = rough.isFinite ? min(max(Int((rough * 100).rounded()), 1), 100) : 60
                    let index: Int = layersFound.count
                    if detailBits[cls] == nil { detailBits[cls] = Int32(((index + 1) << 8) | (cm << 12) | (r100 << 24)) }
                    layersFound.append(DetailLayer(region: region, kind: cls))
                }
                sizeFound = size; levelsFound = levels
            }
        }
        var mats: [Material] = []
        for m in ms {
            let k = (m["kind"] as? String) ?? "plain"; let nm = (m["name"] as? String) ?? ""; let road = nm.hasPrefix("road_")
            // 3: a road surface that rain can soak; 4: the ground (both get relief and sun glints) (SALTLINE)
            let steel = nm.contains("steel") || nm.hasSuffix("post")             // 5: galvanised steel (guardrails and their posts)
            let kind: Int32 = k == "foliage" ? 1 : (k == "water" ? 2 : (road ? 3 : (nm.hasPrefix("ground_") ? 4 : (steel ? 5 : 0))))
            // small plants (grass, ferns, low shrubs): a few pixels each beyond a short distance, so not drawn there (SALTLINE)
            let small = kind == 1 && (["grass", "fern", "shrub_03", "shrub_04", "rooibos"].contains { nm.contains($0) }
                                      || (nm.hasPrefix("leaf_") && ["calathea", "anthurium", "shrub_01", "shrub_02"].contains { nm.contains($0) }))
            // a tree carried as real geometry (trunk, limbs, every twig of leaves) is drawn near the camera; its card stands in further off
            let tree = ["island_tree", "tree_small"].contains { nm.contains($0) }
            let lod: Int8 = nm.hasPrefix("card_") ? (nm.contains("_lod_") ? 2 : 0) : (tree ? 1 : 0)
            let stones = nm.contains("rock_07")            // the roadside stones and pebbles (one scanned stone, many sizes)
            var tint: Int32 = nm.contains("palm_leaf") ? 1 : 0
            if !detailBits.isEmpty, !(m["masked"] as? Bool ?? false) {
                // which scanned detail layer this kind of surface takes: the road asphalt, the ground gravel and soil, steel its
                // zinc; of the rest, trunks, limbs and poles bark, and stones, boulders and rock faces rock (bit 4: two layings mixed)
                let woody: Bool = kind == 0 && (tree || ["bark", "trunk", "branch", "pole_wood"].contains { nm.contains($0) })
                let rocky: Bool = kind == 0 && !woody && ["rock", "boulder", "coast_", "cliff", "stone"].contains { nm.contains($0) }
                var cls = ""
                if kind == 3 { cls = "asphalt" } else if kind == 4 { cls = "gravel" } else if kind == 5 { cls = "steel" } else if woody { cls = "bark" } else if rocky { cls = "rock" }
                if let bits = detailBits[cls] { tint |= bits; if rocky { tint |= 16 } }
            }
            mats.append(Material(region: m["region"] as? String ?? "", masked: m["masked"] as? Bool ?? false, kind: kind, glow: m["glow"] as? Bool ?? false, small: small, stones: stones, tint: tint, card: nm.hasPrefix("card_"), sign: nm.contains("chevron") || nm.contains("reflector") || nm.hasPrefix("sign_"), lod: lod))
        }
        materials = mats
        detailLayers = layersFound; detailSize = sizeFound; detailLevels = levelsFound
        var list: [Info] = []
        for t in ts {
            guard let name = t["name"] as? String, let b = t["bounds"] as? [Any], b.count == 2 else { continue }
            list.append(Info(name: name, lo: v3(b[0]), hi: v3(b[1]), materials: (t["materials"] as? [NSNumber] ?? []).map { $0.intValue }))
        }
        infos = list
        sunTravels = simd_normalize(v3(h["sunTravels"]) + SIMD3(0, 0, -1e-6)); sunIrradiance = v3(h["sunIrradiance"]); skyRadiance = v3(h["sky"])
        var levelExposure = (h["exposure"] as? NSNumber)?.floatValue ?? 1
        // -exposure-scale X: the level's exposure times X (to find the right exposure on the phone without baking the level again)
        if let i = LaunchArgs.all.lastIndex(of: "-exposure-scale"), i + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[i + 1]), v > 0 { levelExposure *= v }
        exposure = levelExposure
        sunDistance = (h["sunCode"] as? String) == "distance"
        library = try device.makeLibrary(source: surfaceShaderSource, options: nil)
        let vd = MTLVertexDescriptor()
        let attributes: [(MTLVertexFormat, Int)] = [(.float3, 0), (.float3, 12), (.float2, 24), (.float2, 32)]
        for (i, a) in attributes.enumerated() { vd.attributes[i].format = a.0; vd.attributes[i].offset = a.1; vd.attributes[i].bufferIndex = 0 }
        vd.layouts[0].stride = 40; vd.layouts[0].stepFunction = .perVertex; vertexDescriptor = vd
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .lessEqual; dd.isDepthWriteEnabled = true   // lessEqual: -gpu-ramp's repeated level draws are shaded in full
        let ts0 = MTLSamplerDescriptor(); ts0.minFilter = .linear; ts0.magFilter = .linear; ts0.mipFilter = .linear; ts0.sAddressMode = .repeat; ts0.tAddressMode = .repeat; ts0.maxAnisotropy = 4
        let ls = MTLSamplerDescriptor(); ls.minFilter = .linear; ls.magFilter = .linear; ls.sAddressMode = .clampToEdge; ls.tAddressMode = .clampToEdge
        let gd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm_srgb, width: 1, height: 1, mipmapped: false)
        guard let ds = device.makeDepthStencilState(descriptor: dd), let s0 = device.makeSamplerState(descriptor: ts0), let s1 = device.makeSamplerState(descriptor: ls),
              let g = device.makeTexture(descriptor: gd) else { throw PackError(description: "surface level: Metal states") }
        let mid: [UInt8] = [128, 128, 128, 255]; g.replace(region: MTLRegionMake2D(0, 0, 1, 1), mipmapLevel: 0, withBytes: mid, bytesPerRow: 4)
        depthState = ds; textureSampler = s0; lightSampler = s1; grey = g
        NSLog("CELLS SURFACE level tiles=%lld materials=%lld light=%@", Int64(infos.count), Int64(materials.count), (h["lightFormat"] as? String ?? "rgba16f") as NSString)
        // the scanned detail: a neutral layer now (bound in every pass), the level's own layers as soon as they are here
        detailTexture = SurfaceWorld.neutralDetail(device, layers: max(1, detailLayers.count))
        if !detailLayers.isEmpty {
            detailState = 1
            NSLog("CELLS SURFACE detail layers named=%lld size=%lld levels=%lld", Int64(detailLayers.count), Int64(detailSize), Int64(detailLevels))
            loader.async { [weak self] in self?.detailStep(0, lastAsked: -1000) }
        }
    }

    // MARK: scanned detail layers (detail_pack.py)

    /// A one-texel layer that changes nothing (no tilt, mean roughness, mean openness), one slice for each layer the level names.
    private static func neutralDetail(_ device: MTLDevice, layers: Int) -> MTLTexture? {
        let td = MTLTextureDescriptor(); td.textureType = .type2DArray; td.pixelFormat = .rgba8Unorm; td.width = 1; td.height = 1; td.arrayLength = layers
        td.mipmapLevelCount = 1; td.usage = .shaderRead; td.storageMode = .shared
        guard let t = device.makeTexture(descriptor: td) else { return nil }
        let mid: [UInt8] = [128, 128, 128, 128]
        for k in 0..<layers { t.replace(region: MTLRegionMake2D(0, 0, 1, 1), mipmapLevel: 0, slice: k, withBytes: mid, bytesPerRow: 4, bytesPerImage: 4) }
        return t
    }

    /// A detail layer's bytes: from the level's cache if it is there, else from its file if that is whole (its length and
    /// sha256 checked against the level's list, as the cache checks every region), else nil.
    private func detailData(_ name: String) -> Data? {
        if store.has(name) { return store.data(name) }
        guard let info = store.infos[name], let d = try? Data(contentsOf: store.file(name), options: .alwaysMapped), d.count == info.bytes else { return nil }
        let hex: String = SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined()
        return hex == info.sha256 ? d : nil
    }

    /// Waits for the detail layers, asking the level's source for those not on the phone (again every half minute, for two
    /// minutes), then puts on the GPU what has come. Runs on the loader's queue, never on the frame's.
    private func detailStep(_ tries: Int, lastAsked: Int) {
        var blobs: [Data?] = []; var missing: [String] = []
        for l in detailLayers { let d: Data? = detailData(l.region); blobs.append(d); if d == nil { missing.append(l.region) } }
        if missing.isEmpty || tries >= 240 { buildDetail(blobs); return }
        var asked: Int = lastAsked
        if tries - lastAsked >= 60, let fetch = store.fetch {
            asked = tries
            for name in missing { fetch(name, store.file(name)) { _ in } }
        }
        loader.asyncAfter(deadline: .now() + 0.5) { [weak self] in self?.detailStep(tries + 1, lastAsked: asked) }
    }

    /// One detail layer's texels out of its region file (every level, largest first, four bytes a texel, rows top to bottom), or nil.
    private static func detailPixels(_ d: Data, size: Int, levels: Int) -> [UInt8]? {
        guard d.count > 12, d.prefix(4) == Data("JSND".utf8) else { return nil }
        let n: Int = Int(d.subdata(in: 8..<12).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) }); let base: Int = 12 + n
        guard n > 0, base <= d.count, let h = (try? JSONSerialization.jsonObject(with: d.subdata(in: 12..<base))) as? [String: Any] else { return nil }
        let r: [Int] = (h["blob"] as? [NSNumber] ?? []).map { $0.intValue }
        var want: Int = 0
        for level in 0..<levels { let s: Int = max(1, size >> level); want += s * s * 4 }
        guard r.count == 3, r[0] >= 0, r[1] > 0, base + r[0] + r[1] <= d.count, r[2] == want else { return nil }
        guard (h["size"] as? NSNumber)?.intValue == size, (h["levels"] as? NSNumber)?.intValue == levels else { return nil }
        return try? inflateRaw(d.subdata(in: (base + r[0])..<(base + r[0] + r[1])), expected: want)
    }

    private func buildDetail(_ blobs: [Data?]) {
        let size: Int = detailSize, levels: Int = detailLevels, count: Int = detailLayers.count
        let td = MTLTextureDescriptor(); td.textureType = .type2DArray; td.pixelFormat = .rgba8Unorm; td.width = max(size, 1); td.height = max(size, 1); td.arrayLength = max(count, 1)
        td.mipmapLevelCount = max(levels, 1); td.usage = .shaderRead; td.storageMode = .shared
        guard count > 0, size > 0, levels > 0, let t = device.makeTexture(descriptor: td) else { lock.lock(); detailState = 3; lock.unlock(); return }
        var good = 0
        for k in 0..<count {
            var pixels: [UInt8]? = nil
            if k < blobs.count, let d = blobs[k] { pixels = SurfaceWorld.detailPixels(d, size: size, levels: levels) }
            if pixels != nil { good += 1 }
            else { NSLog("CELLS SURFACE detail layer %@ (%@) is missing or damaged: that kind of surface keeps its plain look", detailLayers[k].region as NSString, detailLayers[k].kind as NSString) }
            var at: Int = 0
            for level in 0..<levels {
                let s: Int = max(1, size >> level); let n: Int = s * s * 4
                let where_ = MTLRegionMake2D(0, 0, s, s)
                if let p = pixels {
                    let start: Int = at
                    p.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
                        if let b = raw.baseAddress { t.replace(region: where_, mipmapLevel: level, slice: k, withBytes: b + start, bytesPerRow: s * 4, bytesPerImage: n) }
                    }
                } else {
                    let flat = [UInt8](repeating: 128, count: n)
                    t.replace(region: where_, mipmapLevel: level, slice: k, withBytes: flat, bytesPerRow: s * 4, bytesPerImage: n)
                }
                at += n
            }
        }
        lock.lock(); if good > 0 { detailTexture = t }; detailState = good > 0 ? 2 : 3; lock.unlock()
        NSLog("CELLS SURFACE detail layers on the GPU=%lld of %lld, %lld x %lld", Int64(good), Int64(count), Int64(size), Int64(size))
    }

    private func pipeline(_ format: MTLPixelFormat, masked: Bool = false, rays: Bool = false) throws -> MTLRenderPipelineState {
        let key = Int(format.rawValue) * 2 + (masked ? 1 : 0) + (rays ? 1_000_000 : 0); if let p = pipelines[UInt(key)] { return p }
        let cv = MTLFunctionConstantValues(); var flag = masked; cv.setConstantValue(&flag, type: .bool, index: 0)
        var a2c = masked && RenderSamples.count > 1; cv.setConstantValue(&a2c, type: .bool, index: 1)
        var rt = rays; cv.setConstantValue(&rt, type: .bool, index: 2)
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: "s_vert"); d.fragmentFunction = try library.makeFunction(name: "s_frag", constantValues: cv)
        d.vertexDescriptor = vertexDescriptor; d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        d.rasterSampleCount = RenderSamples.count; d.isAlphaToCoverageEnabled = a2c
        let p = try device.makeRenderPipelineState(descriptor: d); pipelines[UInt(key)] = p; return p
    }

    private func distance(_ i: Info, _ p: SIMD3<Float>) -> Float {
        let c = simd_clamp(p, i.lo, i.hi); return simd_length(SIMD2(c.x - p.x, c.y - p.y))
    }

    /// How short of memory the app is: 0 with room to spare, 1 when iOS is close to ending it (see MemoryGauge).
    private(set) var memoryTight: Float = 0
    /// The tiles in reach and the ones the camera is heading for: asked of the region store (Telegram), and put on the GPU once here.
    /// A level too large to hold whole: as memory runs short, what lies behind the camera is let go first (the kept circle
    /// slides forward along the way the camera is going and shrinks), so the road ahead is always there.
    /// (From the frame loop this only hands the planning to a queue of its own: it walks every tile of the level, and at twenty
    ///  times a second it was a share of the frame's 8 ms. A plan still running when the next is asked for is left to finish.)
    func prefetch(eye: SIMD3<Float>, ahead: SIMD3<Float>) {
        lock.lock(); if planning { lock.unlock(); return }; planning = true; lock.unlock()
        planner.async { [weak self] in
            guard let s = self else { return }
            s.plan(eye: eye, ahead: ahead)
            s.lock.lock(); s.planning = false; s.lock.unlock()
        }
    }
    private let planner = DispatchQueue(label: "jsnow.surface.planner", qos: .userInitiated)
    private let planLock = NSLock(); private var planning = false
    /// The plan itself, on the caller's thread (the loading screen and the wait for the road round the car need its answer at once).
    private func plan(eye: SIMD3<Float>, ahead: SIMD3<Float>) {
        planLock.lock(); defer { planLock.unlock() }
        let mem = MemoryGauge.read()
        let want: Float = Float(min(1, max(0, (1500 - mem.roomMB) / 800)))          // 0 with 1.5 GB to spare, 1 with 700 MB
        memoryTight = want > memoryTight ? want : max(want, memoryTight - 0.002)     // tightens at once, eases slowly (no loading and letting go in turns)
        let tight = memoryTight
        // (the last resort, with under 500 MB left: less of the road ahead is held too)
        let squeeze = Float(min(1, max(0, (500 - mem.roomMB) / 300))); let reach = self.reach * (1 - 0.25 * squeeze)
        var way = ahead - eye; way.z = 0; let wl = simd_length(way); let fwd: SIMD3<Float> = wl > 1 ? way / wl : SIMD3<Float>(0, 0, 0)
        let centre = eye + fwd * (reach * 0.38 * tight), nearReach = reach * (1 - 0.3 * tight), keep = 1.6 - 0.55 * tight
        let near = infos.filter { distance($0, centre) < nearReach }.sorted { distance($0, eye) < distance($1, eye) }
        let soon = infos.filter { distance($0, ahead) < reach * (1 - 0.25 * tight) && distance($0, centre) >= nearReach }.sorted { distance($0, ahead) < distance($1, ahead) }
        // (each picture is named once, where it is first wanted: a hundred tiles share a few hundred pictures, and naming every
        //  one for every tile was thousands of strings, set insertions and lock takings a call)
        var names: [String] = []; var pinned = Set<String>(); var named = Set<Int>()
        for i in near { names.append(i.name); pinned.insert(i.name); for m in i.materials where m >= 0 && m < materials.count && named.insert(m).inserted { names.append(materials[m].region); pinned.insert(materials[m].region) } }
        for i in soon { names.append(i.name); for m in i.materials where m >= 0 && m < materials.count && named.insert(m).inserted { names.append(materials[m].region) } }
        store.want(names, pinned: pinned)
        var asked = Set<Int>()
        for i in near + soon { loadTile(i); for m in i.materials where m >= 0 && m < materials.count && asked.insert(m).inserted { loadMaterial(m) } }
        // tiles far behind give their GPU memory back
        lock.lock(); let far = tiles.values.filter { distance($0.info, centre) > nearReach * keep && distance($0.info, ahead) > reach * (1 - 0.25 * tight) * keep }.map { $0.info.name }
        for n in far { tiles[n] = nil }
        if !far.isEmpty {                                   // textures that no tile kept or wanted uses give their memory back
            var used = Set<Int>(); for t in tiles.values { used.formUnion(t.info.materials) }; for i in near + soon { used.formUnion(i.materials) }
            for m in Array(textures.keys) where !used.contains(m) { textures[m] = nil; materialContents[m] = nil }
        }
        lock.unlock()
    }

    /// Everything in reach, loaded before play starts (the loading screen's regions are already in the cache).
    /// Everything within `radius` of eye on the GPU, tiles and their pictures (no waiting: asks for what is missing and answers).
    func ready(around eye: SIMD3<Float>, radius: Float) -> Bool {
        plan(eye: eye, ahead: eye)
        lock.lock(); defer { lock.unlock() }
        return infos.filter { distance($0, eye) < radius }.allSatisfy { tiles[$0.name] != nil && $0.materials.allSatisfy { textures[$0] != nil } }
    }

    @discardableResult func loadAll(around eye: SIMD3<Float>, timeout: Double) -> Bool {
        let failures = store.loadFailures
        plan(eye: eye, ahead: eye); let t0 = CACurrentMediaTime()
        while CACurrentMediaTime() - t0 < timeout {
            lock.lock()
            let required = infos.filter { distance($0, eye) < reach }
            let complete = required.allSatisfy { tiles[$0.name] != nil && $0.materials.allSatisfy { textures[$0] != nil } }
            let failed = required.contains { badTiles.contains($0.name) || !$0.materials.allSatisfy { !badMaterials.contains($0) } }
            let busy = !loadingTiles.isEmpty || !loadingMaterials.isEmpty
            lock.unlock()
            if complete { return true }
            if failed || store.loadFailures > failures { return false }
            // A cold region cache can still be downloading even when no GPU
            // upload has started. Try newly arrived regions before deciding.
            if !busy, store.fetch == nil, required.contains(where: { !store.has($0.name) || $0.materials.contains { !store.has(materials[$0].region) } }) { return false }
            plan(eye: eye, ahead: eye)
            Thread.sleep(forTimeInterval: 0.02)
        }
        return false
    }

    private func loadTile(_ info: Info) {
        lock.lock()
        if tiles[info.name] != nil || loadingTiles.contains(info.name) || badTiles.contains(info.name) || !store.has(info.name) { lock.unlock(); return }
        loadingTiles.insert(info.name); lock.unlock()
        loader.async { [weak self] in
            guard let self = self else { return }
            var made: Tile?
            do { if let d = self.store.data(info.name) { made = try self.makeTile(info, d) } }
            catch { NSLog("CELLS SURFACE tile %@ unusable: %@", info.name, "\(error)") }
            self.lock.lock(); self.loadingTiles.remove(info.name)
            if let t = made { self.tiles[info.name] = t; self.openSky = max(self.openSky, t.openSky) } else { self.badTiles.insert(info.name); self.tileLoadErrors += 1 }
            self.lock.unlock()
        }
    }

    private func loadMaterial(_ m: Int) {
        lock.lock()
        if textures[m] != nil || loadingMaterials.contains(m) || badMaterials.contains(m) || !store.has(materials[m].region) { lock.unlock(); return }
        loadingMaterials.insert(m); lock.unlock()
        loader.async { [weak self] in
            guard let self = self else { return }
            guard let d = self.store.data(self.materials[m].region) else {
                self.finishMaterial(m, texture: nil); return
            }
            // Source materials can contain identical image bytes. Share that
            // immutable GPU texture, while retaining each material's own rules.
            // No extra cache owns textures after their live materials evict.
            let content = SHA256.hash(data: d)
            self.lock.lock()
            if let resident = self.materialContents.first(where: { $0.value == content && self.textures[$0.key] != nil }),
               let texture = self.textures[resident.key] {
                self.textures[m] = texture; self.materialContents[m] = content; self.loadingMaterials.remove(m)
                self.lock.unlock(); return
            }
            if self.pendingContents[content] != nil {
                self.pendingContents[content]!.insert(m); self.lock.unlock(); return
            }
            self.pendingContents[content] = [m]; self.lock.unlock()
            if SurfaceWorld.isPacked(d) {          // already in the GPU's own blocks (made by the cloud bake): nothing to decode
                self.deliver(self.packedTexture(d), content: content); return
            }
            let options: [MTKTextureLoader.Option: Any] = [.SRGB: true, .generateMipmaps: true, .textureUsage: NSNumber(value: MTLTextureUsage.shaderRead.rawValue),
                                                           .textureStorageMode: NSNumber(value: MTLStorageMode.private.rawValue)]
            // The synchronous API blocks a dispatch worker waiting for MetalKit.
            // A large material batch can occupy the whole worker pool this way.
            // Return the worker while MetalKit decodes/uploads and finishes below.
            let textureLoader = MTKTextureLoader(device: self.device)
            textureLoader.newTexture(data: d, options: options) { [weak self, textureLoader] texture, _ in
                _ = textureLoader // retain the loader until its completion has run
                self?.deliver(texture, content: content)
            }
        }
    }

    /// A picture has arrived (or could not be made): every material waiting for those same bytes gets it.
    private func deliver(_ texture: MTLTexture?, content: SHA256.Digest) {
        lock.lock(); let waiting: Set<Int> = pendingContents.removeValue(forKey: content) ?? []
        for id in waiting {
            loadingMaterials.remove(id)
            if let t = texture { textures[id] = t; materialContents[id] = content } else { badMaterials.insert(id) }
        }
        lock.unlock()
        if texture == nil { for id in waiting { NSLog("CELLS SURFACE material %@ could not be loaded", materials[id].region) } }
    }

    /// A picture already in the GPU's own compressed blocks (ASTC, written by the cloud bake when it has the encoder:
    /// surface_bake.py material_file): "JSTX", version 1, block width, block height, flags (1: sRGB), width, height, level count
    /// (eight 32-bit words, low byte first), then for each level, largest first, its byte count and its blocks. A sixth to a
    /// ninth of the memory of the same picture decoded to four bytes a pixel, its smaller levels made in the bake, and nothing
    /// to decode on the phone. A level without such pictures loads as before (JPEG and PNG through MetalKit).
    static func isPacked(_ d: Data) -> Bool { return d.count >= 36 && d.prefix(4) == Data("JSTX".utf8) }
    private func packedTexture(_ d: Data) -> MTLTexture? {
        let origin: Int = d.startIndex                    // (a piece of a larger Data keeps the larger one's numbering)
        func word(_ at: Int) -> Int { return Int(d.subdata(in: (origin + at)..<(origin + at + 4)).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) }) }
        let version: Int = word(4), bw: Int = word(8), bh: Int = word(12), flags: Int = word(16), w: Int = word(20), h: Int = word(24), levels: Int = word(28)
        guard version == 1, w > 0, h > 0, w <= 16384, h <= 16384, levels >= 1, levels <= 15 else { return nil }
        var chain: Int = 1; while (max(w, h) >> chain) > 0 { chain += 1 }      // as many levels as the picture can have, down to one texel
        guard levels <= chain else { return nil }
        let srgb: Bool = (flags & 1) != 0
        var format: MTLPixelFormat = .invalid
        if bw == 4 && bh == 4 { format = srgb ? .astc_4x4_srgb : .astc_4x4_ldr }
        else if bw == 5 && bh == 5 { format = srgb ? .astc_5x5_srgb : .astc_5x5_ldr }
        else if bw == 6 && bh == 6 { format = srgb ? .astc_6x6_srgb : .astc_6x6_ldr }
        else if bw == 8 && bh == 8 { format = srgb ? .astc_8x8_srgb : .astc_8x8_ldr }
        if format == .invalid { return nil }
        let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: w, height: h, mipmapped: false)
        td.mipmapLevelCount = levels; td.usage = .shaderRead; td.storageMode = .shared
        guard let t = device.makeTexture(descriptor: td) else { return nil }
        var at: Int = 32
        for level in 0..<levels {
            guard at + 4 <= d.count else { return nil }
            let bytes: Int = word(at); at += 4
            let lw: Int = max(1, w >> level), lh: Int = max(1, h >> level)
            let across: Int = (lw + bw - 1) / bw, down: Int = (lh + bh - 1) / bh
            guard bytes == across * down * 16, at + bytes <= d.count else { return nil }
            let start: Int = at
            d.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
                if let base = raw.baseAddress { t.replace(region: MTLRegionMake2D(0, 0, lw, lh), mipmapLevel: level, slice: 0, withBytes: base + start, bytesPerRow: across * 16, bytesPerImage: bytes) }
            }
            at += bytes
        }
        return t
    }

    private func finishMaterial(_ m: Int, texture: MTLTexture?) {
        lock.lock(); loadingMaterials.remove(m)
        if let t = texture { textures[m] = t } else { badMaterials.insert(m) }
        lock.unlock()
        if texture == nil { NSLog("CELLS SURFACE material %@ could not be loaded", materials[m].region) }
        // Grey is a temporary display fallback, never a successfully loaded asset.
    }

    /// A tile's light: one RGBA16F atlas (sun term in .a), or split light (compact_light.py): RGB9E5 indirect at any size
    /// with the same light uv, plus an 8-bit sun texture. 8 -> 5 bytes a texel on the GPU at full resolution.
    private func lightTextures(_ l: [String: Any], _ blob: (Any?) throws -> [UInt8]) throws -> (MTLTexture, MTLTexture, Bool) {
        func size(_ v: Any?) -> (Int, Int) { let d = v as? [String: Any]; return ((d?["width"] as? NSNumber)?.intValue ?? 0, (d?["height"] as? NSNumber)?.intValue ?? 0) }
        func texture(_ format: MTLPixelFormat, _ w: Int, _ h: Int, _ bytes: [UInt8], _ texel: Int) throws -> MTLTexture {
            guard w > 0, h > 0, bytes.count == w * h * texel else { throw PackError(description: "surface tile light sizes") }
            let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: w, height: h, mipmapped: false); td.usage = .shaderRead
            guard let t = device.makeTexture(descriptor: td) else { throw PackError(description: "surface tile GPU memory") }
            bytes.withUnsafeBytes { t.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0, withBytes: $0.baseAddress!, bytesPerRow: w * texel) }
            return t
        }
        if (l["format"] as? String) == "split-rgb9e5-r8" {
            let (iw, ih) = size(l["indirect"]); let (sw, sh) = size(l["sun"])
            let indirect = try texture(.rgb9e5Float, iw, ih, try blob(l["indirect"]), 4), sun = try texture(.r8Unorm, sw, sh, try blob(l["sun"]), 1)
            return (indirect, sun, true)
        }
        let (w, h) = size(l); let t = try texture(.rgba16Float, w, h, try blob(l), 8)
        return (t, t, false)
    }
    private func makeTile(_ info: Info, _ d: Data) throws -> Tile {
        guard d.count > 12, d.prefix(4) == Data("JSNT".utf8) else { throw PackError(description: "not a surface tile") }
        let n = Int(d.subdata(in: 8..<12).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) }), base = 12 + n
        guard base <= d.count, let h = try JSONSerialization.jsonObject(with: d.subdata(in: 12..<base)) as? [String: Any] else { throw PackError(description: "surface tile header") }
        func blob(_ v: Any?) throws -> [UInt8] {
            let r = ((v as? [String: Any])?["blob"] as? [NSNumber] ?? []).map { $0.intValue }
            guard r.count == 3, base + r[0] + r[1] <= d.count else { throw PackError(description: "surface tile blob") }
            return try inflateRaw(d.subdata(in: (base + r[0])..<(base + r[0] + r[1])), expected: r[2])
        }
        let vb = try blob(h["vertices"]), ib = try blob(h["indices"]), pb = try blob(h["probes"])
        guard vb.count > 0, vb.count % 40 == 0, ib.count > 0, ib.count % 12 == 0 else { throw PackError(description: "surface tile sizes") }
        guard let vbuf = vb.withUnsafeBytes({ device.makeBuffer(bytes: $0.baseAddress!, length: $0.count, options: []) }),
              let ibuf = ib.withUnsafeBytes({ device.makeBuffer(bytes: $0.baseAddress!, length: $0.count, options: []) }) else { throw PackError(description: "surface tile GPU memory") }
        let (lt, st, sunRed) = try lightTextures(h["light"] as? [String: Any] ?? [:], blob)
        let draws = (h["draws"] as? [[String: Any]] ?? []).map { (material: ($0["material"] as? NSNumber)?.intValue ?? 0, first: ($0["first"] as? NSNumber)?.intValue ?? 0, count: ($0["count"] as? NSNumber)?.intValue ?? 0) }
        // CPU copies for collisions: positions, triangles, and which triangles touch each 2.4 m square
        var positions = [SIMD3<Float>](repeating: .zero, count: vb.count / 40)
        vb.withUnsafeBytes { raw in for i in 0..<positions.count { let o = i * 40; positions[i] = SIMD3(raw.loadUnaligned(fromByteOffset: o, as: Float.self), raw.loadUnaligned(fromByteOffset: o + 4, as: Float.self), raw.loadUnaligned(fromByteOffset: o + 8, as: Float.self)) } }
        var triangles = [UInt32](repeating: 0, count: ib.count / 4)
        ib.withUnsafeBytes { raw in for i in 0..<triangles.count { triangles[i] = raw.loadUnaligned(fromByteOffset: i * 4, as: UInt32.self) } }
        // each draw's own box, 30 inches wider than its corners (leaves sway): the view test leaves out what lies off the picture
        var drawLo = [SIMD3<Float>](repeating: SIMD3<Float>(repeating: Float.greatestFiniteMagnitude), count: draws.count)
        var drawHi = [SIMD3<Float>](repeating: SIMD3<Float>(repeating: -Float.greatestFiniteMagnitude), count: draws.count)
        var boxesOK = true
        for k in 0..<draws.count {
            let a: Int = draws[k].first, b: Int = draws[k].first + draws[k].count
            if draws[k].count <= 0 { continue }
            if a < 0 || b > triangles.count { boxesOK = false; break }
            var lo: SIMD3<Float> = drawLo[k], hi: SIMD3<Float> = drawHi[k]
            for i in a..<b { let v = Int(triangles[i]); if v < positions.count { let q: SIMD3<Float> = positions[v]; lo = simd_min(lo, q); hi = simd_max(hi, q) } }
            drawLo[k] = lo - SIMD3<Float>(repeating: 30); drawHi[k] = hi + SIMD3<Float>(repeating: 30)
        }
        if !boxesOK { drawLo = []; drawHi = [] }
        // Collisions (the car's wheels on the ground, walking) need solid things only: leaves and plants on cards (cut-out
        // pictures) are left out. They are most of a jungle level's triangles, and a ray down to the road must not stop on a frond.
        if boxesOK, SurfaceWorld.solidCollisionsOnly {
            var solid: [UInt32] = []; solid.reserveCapacity(triangles.count / 2)
            for dr in draws where dr.count > 0 {
                let leafy: Bool = dr.material >= 0 && dr.material < materials.count ? (materials[dr.material].masked || materials[dr.material].kind == 1) : false
                if leafy { continue }
                solid.append(contentsOf: triangles[dr.first..<(dr.first + dr.count)])
            }
            if solid.count < triangles.count {
                var slot = [Int32](repeating: -1, count: positions.count); var kept: [SIMD3<Float>] = []; kept.reserveCapacity(solid.count / 2)
                for i in 0..<solid.count {
                    let v = Int(solid[i]); if v >= slot.count { solid[i] = 0; continue }
                    if slot[v] < 0 { slot[v] = Int32(kept.count); kept.append(positions[v]) }
                    solid[i] = UInt32(slot[v])
                }
                if kept.isEmpty { kept = [SIMD3<Float>(0, 0, 0)]; solid = [] }
                positions = kept; triangles = solid
            }
        }
        var buckets: [Int: [Int32]] = [:]
        for t in 0..<(triangles.count / 3) {
            let a = positions[Int(triangles[3 * t])], b = positions[Int(triangles[3 * t + 1])], c = positions[Int(triangles[3 * t + 2])]
            let lo = simd_min(a, simd_min(b, c)), hi = simd_max(a, simd_max(b, c))
            let i0 = Int((lo.x / SurfaceWorld.cell).rounded(.down)), i1 = Int((hi.x / SurfaceWorld.cell).rounded(.down)), j0 = Int((lo.y / SurfaceWorld.cell).rounded(.down)), j1 = Int((hi.y / SurfaceWorld.cell).rounded(.down))
            if (i1 - i0 + 1) * (j1 - j0 + 1) > 16384 { continue }         // a huge triangle (sky dome, backdrop): never in the way of walking
            for j in j0...j1 { for i in i0...i1 { buckets[(i &* 73_856_093) ^ (j &* 19_349_663), default: []].append(Int32(t)) } }
        }
        // probes: float16 x y z sun, then six rgb directions; kept as place + sun, and the average indirect light
        var places: [SIMD4<Float>] = []; var glow: [Float] = []
        let count = ((h["probes"] as? [String: Any])?["count"] as? NSNumber)?.intValue ?? 0
        if count > 0, pb.count == count * 22 * 2 {
            pb.withUnsafeBytes { raw in
                for k in 0..<count {
                    func f(_ j: Int) -> Float { Float(raw.loadUnaligned(fromByteOffset: (k * 22 + j) * 2, as: Float16.self)) }
                    // float16 places: a level larger than 65504 inches (1.66 km) from its origin cannot store them (SALTLINE); such probes are skipped
                    let place = SIMD4(f(0), f(1), f(2), f(3)); guard place.x.isFinite, place.y.isFinite, place.z.isFinite, place.w.isFinite else { continue }
                    places.append(place)
                    var s = SIMD3<Float>(0, 0, 0); for dir in 0..<6 { s += SIMD3(f(4 + 3 * dir), f(5 + 3 * dir), f(6 + 3 * dir)) }; let lum = simd_dot(s / 6, SIMD3<Float>(0.2126, 0.7152, 0.0722)); glow.append(lum.isFinite ? lum : 0)
                }
            }
        }
        var bucketEntries = 0; for (_, list) in buckets { bucketEntries += list.count }
        let made = Tile(info: info, vertices: vbuf, indices: ibuf, light: lt, sun: st, sunRed: sunRed, draws: draws, positions: positions, triangles: triangles, buckets: buckets, probePlaces: places, probeSky: glow)
        made.drawLo = drawLo; made.drawHi = drawHi
        made.gpuBytes = vbuf.length + ibuf.length + lt.allocatedSize + (st === lt ? 0 : st.allocatedSize)
        made.cpuBytes = positions.count * 16 + triangles.count * 4 + bucketEntries * 4 + buckets.count * 48
        return made
    }

    /// -all-collisions: leaves and cards stop rays too, as before 22 December (the default keeps solid things only).
    static let solidCollisionsOnly: Bool = !LaunchArgs.all.contains("-all-collisions")
    /// -cull-draws 0: every draw of a tile in view is sent, as before 22 December (the default tests each draw's own box).
    static let cullDraws: Bool = { if let i = LaunchArgs.all.lastIndex(of: "-cull-draws"), i + 1 < LaunchArgs.all.count { return LaunchArgs.all[i + 1] != "0" }; return true }()

    /// What one pass sent to the GPU, and how long the CPU took to say it: the frame's own pass, and a side of the car's surroundings.
    struct PassCount { var tiles = 0, draws = 0, triangles = 0, drawsOutOfView = 0; var cpuMs = 0.0 }
    private(set) var lastPass = PassCount(), lastMirrorPass = PassCount()
    /// What a draw needs to know of its material, without the material's strings (copied for every draw, they cost a retain each).
    private struct DrawRule { var masked: Bool; var kind: Int32; var small: Bool; var stones: Bool; var lod: Int8 }
    private var drawRules: [DrawRule] = []
    /// Every material's uniforms, without and with the split-light flag, made once: a draw sets an offset into this buffer
    /// instead of copying 32 bytes into the encoder twice.
    private var materialUniforms: MTLBuffer?
    private static let uniformStride = 256
    private typealias SeenTile = (tile: Tile, far: Float, whole: Bool)

    /// The one place a material's uniforms are made (the draw loop reads them from the buffer prepareDrawTables fills from here:
    /// a new field of SurfaceMaterialUniforms is set here and nowhere else).
    private func uniforms(of m: Material, sunRed: Bool) -> SurfaceMaterialUniforms {
        return SurfaceMaterialUniforms(kind: m.kind, masked: m.masked ? 1 : 0, glow: m.sign ? 2 : (m.glow ? 1 : 0), sunRed: sunRed ? 1 : 0, tint: m.tint, card: m.card && m.kind == 1 ? 1 : 0)
    }
    private func prepareDrawTables() {
        if drawRules.count == materials.count { return }
        var rules: [DrawRule] = []; rules.reserveCapacity(materials.count)
        let stride: Int = SurfaceWorld.uniformStride, size: Int = MemoryLayout<SurfaceMaterialUniforms>.stride
        let buffer: MTLBuffer? = size <= stride ? device.makeBuffer(length: max(1, materials.count) * 2 * stride, options: [.storageModeShared]) : nil
        for (i, m) in materials.enumerated() {
            rules.append(DrawRule(masked: m.masked, kind: m.kind, small: m.small, stones: m.stones, lod: m.lod))
            if let b = buffer {
                var plain = uniforms(of: m, sunRed: false), split = uniforms(of: m, sunRed: true)
                memcpy(b.contents() + (i * 2) * stride, &plain, size); memcpy(b.contents() + (i * 2 + 1) * stride, &split, size)
            }
        }
        materialUniforms = buffer; drawRules = rules
    }

    /// A box against the view: 0 wholly outside, 1 partly inside, 2 wholly inside (its parts need no test of their own).
    private func inView(_ lo: SIMD3<Float>, _ hi: SIMD3<Float>, _ vp: simd_float4x4) -> Int {
        var o0 = 0, o1 = 0, o2 = 0, o3 = 0, o4 = 0
        for k in 0..<8 {
            let p = SIMD4<Float>(k & 1 == 0 ? lo.x : hi.x, k & 2 == 0 ? lo.y : hi.y, k & 4 == 0 ? lo.z : hi.z, 1); let c: SIMD4<Float> = vp * p
            if c.x < -c.w { o0 += 1 }; if c.x > c.w { o1 += 1 }; if c.y < -c.w { o2 += 1 }; if c.y > c.w { o3 += 1 }; if c.w < 0 { o4 += 1 }
        }
        if o0 == 8 || o1 == 8 || o2 == 8 || o3 == 8 || o4 == 8 { return 0 }
        return o0 + o1 + o2 + o3 + o4 == 0 ? 2 : 1
    }

    /// The frame's uniforms, as the surface shader takes them.
    private func frameUniforms(vp: simd_float4x4, eye: SIMD3<Float>, atmo: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>),
                               tintMul: SIMD4<Float>, tintAdd: SIMD4<Float>, mirror: Bool) -> SurfaceUniforms {
        let live = atmo.4.z > 0.5                         // the open world sets the day, night and weather; otherwise midday, clear
        let sunMul = live ? SIMD3(atmo.0.x, atmo.0.y, atmo.0.z) : SIMD3<Float>(1, 1, 1), skyMul = live ? SIMD3(atmo.1.x, atmo.1.y, atmo.1.z) : SIMD3<Float>(1, 1, 1)
        let fogColour: SIMD3<Float> = live ? simd_max(SIMD3<Float>(atmo.2.x, atmo.2.y, atmo.2.z), SIMD3<Float>(repeating: 0)).squareRoot() : SIMD3<Float>(repeating: 0)
        let probeFlat: Float = GPUProbe.mode == 4 ? 1 : 0
        let sunCodeFlag: Float = sunDistance ? 1 : 0
        var u = SurfaceUniforms(vp: vp, eyeTime: SIMD4(eye, live ? atmo.3.w : (skyTexture != nil ? Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 900)) : 0)), sun: SIMD4(sunTravels, exposure), sunIrr: SIMD4(sunIrradiance * sunMul, live ? atmo.0.w : 0.35),
                                skyMul: SIMD4(skyMul, live ? atmo.1.w : glowLevel), fog: SIMD4(fogColour, live ? atmo.2.w : 0), weather: SIMD4(live ? atmo.4.x : wetness, live ? atmo.4.y : 0, sunCodeFlag, probeFlat),
                                skyColour: SIMD4(skyRadiance, !mirror && surroundCube != nil ? 1 : 0), tintMul: tintMul, tintAdd: SIMD4(tintAdd.x, tintAdd.y, tintAdd.z, Float(featureMask)), skyMap: skyTexture != nil ? skyMap : .zero)
        u.cubeAt = SIMD4(cubeCentre, !mirror && roadRays != nil ? 1 : 0)
        if let al = Alive.shared, skyTexture != nil { u.alive = al.uniform }      // wind and cloud shadows (Alive.swift)
        return u
    }

    /// The tiles in reach (all of them: the road's mirror rays want those behind the camera too), those of them in view, nearest
    /// first (overlapping tile bounds can both contain the eye: their order is kept stable by name instead of depending on
    /// loading order), and every material's picture by its number.
    private func tilesInView(vp: simd_float4x4, eye: SIMD3<Float>, reach: Float, mirror: Bool) -> (inReach: [Tile], seen: [SeenTile], pictures: [MTLTexture?]) {
        lock.lock(); let inReach: [Tile] = tiles.values.filter { distance($0.info, eye) < reach }; let tex: [Int: MTLTexture] = textures; lock.unlock()
        var seen: [SeenTile] = []; seen.reserveCapacity(inReach.count)
        var nearCount = 0
        for t in inReach {
            let far: Float = distance(t.info, eye); if far < reach * 0.5 { nearCount += 1 }
            let v: Int = inView(t.info.lo, t.info.hi, vp); if v > 0 { seen.append((tile: t, far: far, whole: v == 2)) }
        }
        if !mirror { var wanted = 0; for i in infos where distance(i, eye) < reach * 0.5 { wanted += 1 }; if nearCount < wanted { framesMissingTiles += 1 } }
        seen.sort { $0.far == $1.far ? $0.tile.info.name < $1.tile.info.name : $0.far < $1.far }
        var pictures = [MTLTexture?](repeating: nil, count: materials.count)
        for (k, t) in tex where k >= 0 && k < pictures.count { pictures[k] = t }
        return (inReach, seen, pictures)
    }

    /// The road's mirror rays (launch flag -rt): the structures for the tiles near the eye, kept up to date once a frame.
    private func rayStructures(_ inReach: [Tile], eye: SIMD3<Float>) -> (whole: MTLAccelerationStructure?, parts: [MTLAccelerationStructure]) {
        guard let rr = roadRays else { return (nil, []) }
        let rayReach: Float = rr.reach; rr.update(inReach.filter { distance($0.info, eye) < rayReach }, cutOut: cutOutMaterials)
        let now = rr.current(); return (now.0, now.1)
    }

    /// What every encoder of a surface pass starts from.
    private func beginPass(_ enc: MTLRenderCommandEncoder, pipeline p: MTLRenderPipelineState, uniforms u: inout SurfaceUniforms, mirror: Bool,
                           rays: MTLAccelerationStructure?, rayParts: [MTLAccelerationStructure]) {
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        if let acc = rays {
            enc.setFragmentAccelerationStructure(acc, bufferIndex: 5)
            for part in rayParts { enc.useResource(part, usage: .read, stages: .fragment) }
        }
        enc.setVertexBytes(&u, length: MemoryLayout<SurfaceUniforms>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<SurfaceUniforms>.stride, index: 1)
        enc.setFragmentSamplerState(textureSampler, index: 0); enc.setFragmentSamplerState(lightSampler, index: 1); enc.setFragmentTexture(skyTexture ?? grey, index: 3)
        enc.setFragmentTexture(mirror ? noCube : (surroundCube ?? noCube), index: 4)
        enc.setFragmentTexture(detailForPass, index: 5)        // the scanned detail layers (a neutral one-texel layer until they arrive)
        if let b = materialUniforms { enc.setVertexBuffer(b, offset: 0, index: 2); enc.setFragmentBuffer(b, offset: 0, index: 2) }
    }

    /// The draws of a run of tiles: the solid surfaces (masked false) or the cut-out leaves (masked true).
    private func drawTiles(_ enc: MTLRenderCommandEncoder, _ list: ArraySlice<SeenTile>, masked: Bool, mirror: Bool, vp: simd_float4x4, pictures: [MTLTexture?], count: inout PassCount) {
        let rules: [DrawRule] = drawRules, stride: Int = SurfaceWorld.uniformStride, haveBuffer: Bool = materialUniforms != nil, cull: Bool = SurfaceWorld.cullDraws
        var lastPicture: MTLTexture? = nil
        for item in list {
            let t: Tile = item.tile, far: Float = item.far
            let test: Bool = cull && !item.whole && t.drawLo.count == t.draws.count
            var bound = false
            for k in 0..<t.draws.count {
                let d = t.draws[k]
                if d.count <= 0 || d.material < 0 || d.material >= rules.count { continue }
                let m: DrawRule = rules[d.material]
                if m.masked != masked { continue }
                let picture: MTLTexture? = pictures[d.material]
                if m.masked && picture == nil { continue }        // a leaf card whose picture has not arrived: nothing, not a grey board
                if m.kind == 1 && (skipFoliage || far > foliageReach || (m.small && (mirror || far > smallPlantReach))) { continue }
                if m.stones && (mirror || far > stoneReach) { continue }
                if m.lod == 1 && (mirror || far > treeReach) { continue }
                if m.lod == 2 && !mirror && far <= treeReach { continue }
                if test && inView(t.drawLo[k], t.drawHi[k], vp) == 0 { count.drawsOutOfView += 1; continue }
                if !bound { bound = true; enc.setVertexBuffer(t.vertices, offset: 0, index: 0); enc.setFragmentTexture(t.light, index: 1); enc.setFragmentTexture(t.sun, index: 2) }
                if haveBuffer {
                    let at: Int = (d.material * 2 + (t.sunRed ? 1 : 0)) * stride
                    enc.setVertexBufferOffset(at, index: 2); enc.setFragmentBufferOffset(at, index: 2)
                } else {
                    var mu = uniforms(of: materials[d.material], sunRed: t.sunRed)
                    enc.setVertexBytes(&mu, length: MemoryLayout<SurfaceMaterialUniforms>.stride, index: 2); enc.setFragmentBytes(&mu, length: MemoryLayout<SurfaceMaterialUniforms>.stride, index: 2)
                }
                let shown: MTLTexture = picture ?? grey
                if lastPicture !== shown { enc.setFragmentTexture(shown, index: 0); lastPicture = shown }
                enc.drawIndexedPrimitives(type: .triangle, indexCount: d.count, indexType: .uint32, indexBuffer: t.indices, indexBufferOffset: d.first * 4)
                count.draws += 1; count.triangles += d.count / 3
            }
        }
    }

    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, format: MTLPixelFormat,
                atmo: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>), tintMul: SIMD4<Float>, tintAdd: SIMD4<Float>, mirrorReach: Float? = nil) throws {
        // mirrorReach: a side view for something's reflections (the car's surroundings): only that far, no small plants or stones, and
        // the frame's own counts are left alone
        let t0 = CACurrentMediaTime()
        let mirror = mirrorReach != nil, reach = mirrorReach ?? self.reach
        prepareDrawTables()
        var u = frameUniforms(vp: vp, eye: eye, atmo: atmo, tintMul: tintMul, tintAdd: tintAdd, mirror: mirror)
        let view = tilesInView(vp: vp, eye: eye, reach: reach, mirror: mirror)
        var rays: (whole: MTLAccelerationStructure?, parts: [MTLAccelerationStructure]) = (nil, [])
        if !mirror { rays = rayStructures(view.inReach, eye: eye) }
        let rt: Bool = rays.whole != nil; if !mirror { raysTraced = rt }
        let solid = try pipeline(format, masked: false, rays: rt), leaves = try pipeline(format, masked: true, rays: rt)
        var count = PassCount(); count.tiles = view.seen.count
        // solid surfaces first, near to far, then the cut-out leaves (the GPU's hidden-surface removal stays on for the first pass)
        beginPass(enc, pipeline: solid, uniforms: &u, mirror: mirror, rays: rays.whole, rayParts: rays.parts)
        drawTiles(enc, view.seen[...], masked: false, mirror: mirror, vp: vp, pictures: view.pictures, count: &count)
        enc.setRenderPipelineState(leaves)
        drawTiles(enc, view.seen[...], masked: true, mirror: mirror, vp: vp, pictures: view.pictures, count: &count)
        count.cpuMs = (CACurrentMediaTime() - t0) * 1000
        if mirror { lastMirrorPass = count } else { lastPass = count; lastTiles = count.tiles; lastTriangles = count.triangles }
    }

    /// The frame's own pass through several encoders at once (-encode-threads N): the tiles, nearest first, are cut into N runs
    /// of about as many draws each, and each run is encoded on a thread of its own into a child of `par`. The children are made
    /// in the order the single encoder would have drawn (the solid runs, then the leaf runs), so the picture is the same; only
    /// the CPU's time to say it is spread over cores. The caller makes one more child after this for what is drawn over the level.
    func encodeParallel(_ par: MTLParallelRenderCommandEncoder, threads: Int, vp: simd_float4x4, eye: SIMD3<Float>, format: MTLPixelFormat,
                        atmo: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>), tintMul: SIMD4<Float>, tintAdd: SIMD4<Float>) throws {
        let t0 = CACurrentMediaTime()
        prepareDrawTables()
        var u = frameUniforms(vp: vp, eye: eye, atmo: atmo, tintMul: tintMul, tintAdd: tintAdd, mirror: false)
        let view = tilesInView(vp: vp, eye: eye, reach: self.reach, mirror: false)
        let rays = rayStructures(view.inReach, eye: eye)
        let rt: Bool = rays.whole != nil; raysTraced = rt
        let solid = try pipeline(format, masked: false, rays: rt), leaves = try pipeline(format, masked: true, rays: rt)
        let seen: [SeenTile] = view.seen, pictures: [MTLTexture?] = view.pictures
        // runs of about as many draws each
        let n: Int = max(1, min(threads, 8, max(1, seen.count)))
        var total = 0; for s in seen { total += s.tile.draws.count }
        var cuts: [Int] = [0]; var acc = 0
        for (i, s) in seen.enumerated() { acc += s.tile.draws.count; if cuts.count < n && acc * n >= total * cuts.count && i + 1 < seen.count { cuts.append(i + 1) } }
        cuts.append(seen.count)
        let runs: Int = cuts.count - 1
        var encoders: [MTLRenderCommandEncoder] = []
        for pass in 0..<2 {
            for _ in 0..<runs {
                guard let e = par.makeRenderCommandEncoder() else { for made in encoders { made.endEncoding() }; throw PackError(description: "surface level: no encoder for a run of tiles") }
                beginPass(e, pipeline: pass == 0 ? solid : leaves, uniforms: &u, mirror: false, rays: rays.whole, rayParts: rays.parts); encoders.append(e)
            }
        }
        let counts = UnsafeMutablePointer<PassCount>.allocate(capacity: runs * 2); counts.initialize(repeating: PassCount(), count: runs * 2)
        defer { counts.deinitialize(count: runs * 2); counts.deallocate() }
        let list: [MTLRenderCommandEncoder] = encoders, bounds: [Int] = cuts
        DispatchQueue.concurrentPerform(iterations: runs * 2) { j in
            let r: Int = j % runs; var c = PassCount()
            self.drawTiles(list[j], seen[bounds[r]..<bounds[r + 1]], masked: j >= runs, mirror: false, vp: vp, pictures: pictures, count: &c)
            list[j].endEncoding(); counts[j] = c
        }
        var count = PassCount(); count.tiles = seen.count
        for j in 0..<(runs * 2) { count.draws += counts[j].draws; count.triangles += counts[j].triangles; count.drawsOutOfView += counts[j].drawsOutOfView }
        count.cpuMs = (CACurrentMediaTime() - t0) * 1000
        lastPass = count; lastTiles = count.tiles; lastTriangles = count.triangles
    }

    /// Megabytes the level holds right now: its pictures and its tiles on the GPU, the tiles' copies on the CPU, and how many of
    /// the pictures are in the GPU's own compressed blocks.
    var memoryMB: (pictures: Double, tilesGPU: Double, tilesCPU: Double, compressedPictures: Int) {
        lock.lock(); defer { lock.unlock() }
        var seenPictures = Set<ObjectIdentifier>(); var pic = 0, packed = 0
        for (_, t) in textures where seenPictures.insert(ObjectIdentifier(t)).inserted {
            pic += t.allocatedSize
            if t.pixelFormat != .rgba8Unorm_srgb && t.pixelFormat != .rgba8Unorm && t.pixelFormat != .bgra8Unorm_srgb && t.pixelFormat != .bgra8Unorm { packed += 1 }
        }
        var g = 0, c = 0; for (_, t) in tiles { g += t.gpuBytes; c += t.cpuBytes }
        return (Double(pic) / 1_048_576, Double(g) / 1_048_576, Double(c) / 1_048_576, packed)
    }

    // MARK: collisions (free walking) and light for the live characters

    /// Nearest hit of the segment o + d*t (d of unit length), 0 < t < maxT, against the level's triangles in loaded tiles.
    func cast(_ o: SIMD3<Float>, _ d: SIMD3<Float>, maxT: Float) -> Float? {
        let e = o + d * maxT; let lo = simd_min(o, e), hi = simd_max(o, e)
        lock.lock(); let near = tiles.values.filter { $0.info.lo.x <= hi.x + 1 && $0.info.hi.x >= lo.x - 1 && $0.info.lo.y <= hi.y + 1 && $0.info.hi.y >= lo.y - 1 }; lock.unlock()
        var best = maxT; var hit = false
        let i0 = Int((lo.x / SurfaceWorld.cell).rounded(.down)), i1 = Int((hi.x / SurfaceWorld.cell).rounded(.down)), j0 = Int((lo.y / SurfaceWorld.cell).rounded(.down)), j1 = Int((hi.y / SurfaceWorld.cell).rounded(.down))
        guard (i1 - i0 + 1) * (j1 - j0 + 1) <= 400 else { return nil }
        for t in near {
            for j in j0...j1 { for i in i0...i1 {
                guard let list = t.buckets[(i &* 73_856_093) ^ (j &* 19_349_663)] else { continue }
                for k in list {
                    let a = t.positions[Int(t.triangles[Int(k) * 3])], b = t.positions[Int(t.triangles[Int(k) * 3 + 1])], c = t.positions[Int(t.triangles[Int(k) * 3 + 2])]
                    let e1 = b - a, e2 = c - a, p = simd_cross(d, e2), det = simd_dot(e1, p)
                    if abs(det) < 1e-7 { continue }
                    let inv = 1 / det, s = o - a, uu = simd_dot(s, p) * inv; if uu < 0 || uu > 1 { continue }
                    let q = simd_cross(s, e1), vv = simd_dot(d, q) * inv; if vv < 0 || uu + vv > 1 { continue }
                    let tt = simd_dot(e2, q) * inv; if tt > 0.01 && tt < best { best = tt; hit = true }
                }
            } }
        }
        return hit ? best : nil
    }

    /// True when every tile around p is on the GPU (walking is held still at a tile's edge until the next tile has arrived).
    func ready(at p: SIMD3<Float>) -> Bool {
        lock.lock(); defer { lock.unlock() }
        let here = infos.filter { p.x >= $0.lo.x - 40 && p.x <= $0.hi.x + 40 && p.y >= $0.lo.y - 40 && p.y <= $0.hi.y + 40 }
        return here.allSatisfy { tiles[$0.name] != nil }
    }

    /// Sun reach (x) and sky light (y, 1 = open sky) at p from the nearest light probe within 3 m; nil where there is none.
    func light(at p: SIMD3<Float>) -> SIMD2<Float>? {
        lock.lock(); let list = tiles.values.filter { p.x >= $0.info.lo.x - 120 && p.x <= $0.info.hi.x + 120 && p.y >= $0.info.lo.y - 120 && p.y <= $0.info.hi.y + 120 }; let sky = openSky; lock.unlock()
        var best: Float = 120 * 120; var out: SIMD2<Float>?
        let ci = Int((p.x / 80).rounded(.down)), cj = Int((p.y / 80).rounded(.down))
        for t in list {
            for j in (cj - 1)...(cj + 1) { for i in (ci - 1)...(ci + 1) {
                for k in t.probeGrid[(i &* 73_856_093) ^ (j &* 19_349_663)] ?? [] {
                    let q = t.probePlaces[k]; let dx = q.x - p.x, dy = q.y - p.y, dz = q.z - p.z, dd = dx * dx + dy * dy
                    if dd < best, abs(dz) < 120 { best = dd; out = SIMD2(q.w, sky > 0 ? min(max(t.probeSky[k] / sky, 0.05), 1.2) : 1) }
                }
            } }
        }
        return out
    }

    var loadedTileCount: Int { lock.lock(); defer { lock.unlock() }; return tiles.count }
    var loadedMaterialCount: Int { lock.lock(); defer { lock.unlock() }; return textures.count }
    var uniqueMaterialTextureCount: Int { lock.lock(); defer { lock.unlock() }; return Set(textures.values.map { ObjectIdentifier($0) }).count }
    var materialLoadErrors: Int { lock.lock(); defer { lock.unlock() }; return badMaterials.count }
    var assetLoadErrors: Int { lock.lock(); defer { lock.unlock() }; return badTiles.count + badMaterials.count }
}

// MARK: - Contact shadows under the live people, animals and carts

/// A soft dark patch on the ground under each live character, pushed away from the sun by its height and as dark as the sun
/// is strong where it stands. Drawn after the level and before the characters, against the level's depth.
final class ContactShadows {
    struct Instance { var centre: SIMD4<Float>; var size: SIMD4<Float> }     // x y z yaw(rad); half length, half width, strength, height
    struct Uniforms { var vp: simd_float4x4; var sun: SIMD4<Float> }
    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct BI { float4 centre; float4 size; };
    struct BU { float4x4 vp; float4 sun; };
    struct BV { float4 position [[position]]; float2 q; float s; };
    vertex BV b_vert(uint vid [[vertex_id]], uint iid [[instance_id]], const device BI *inst [[buffer(0)]], constant BU &u [[buffer(1)]]) {
        const float2 corners[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        BI b = inst[iid]; float2 q = corners[vid]; float c = cos(b.centre.w), s = sin(b.centre.w);
        float2 off = float2(q.x * b.size.x * c - q.y * b.size.y * s, q.x * b.size.x * s + q.y * b.size.y * c);
        float2 away = u.sun.xy / max(-u.sun.z, 0.35) * b.size.w;
        BV o; o.position = u.vp * float4(b.centre.xy + off + away, b.centre.z + 1.5, 1.0); o.q = q; o.s = b.size.z; return o;
    }
    fragment float4 b_frag(BV in [[stage_in]]) { float r = length(in.q); return float4(0.0, 0.0, 0.0, in.s * (1.0 - smoothstep(0.45, 1.0, r))); }
    """
    let device: MTLDevice; private let library: MTLLibrary; private var pipelines: [UInt: MTLRenderPipelineState] = [:]; private let depthState: MTLDepthStencilState
    private var rings: [MTLBuffer] = []; private var ring = 0; let capacity = 2048

    init?(device: MTLDevice) {
        self.device = device
        guard let lib = try? device.makeLibrary(source: ContactShadows.source, options: nil) else { return nil }
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .lessEqual; dd.isDepthWriteEnabled = false
        guard let ds = device.makeDepthStencilState(descriptor: dd) else { return nil }
        library = lib; depthState = ds
        for _ in 0..<6 { guard let b = device.makeBuffer(length: capacity * MemoryLayout<Instance>.stride, options: .storageModeShared) else { return nil }; rings.append(b) }      // 3 frames in flight x 2 uses
    }

    private func pipeline(_ format: MTLPixelFormat) throws -> MTLRenderPipelineState {
        if let p = pipelines[format.rawValue] { return p }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: "b_vert"); d.fragmentFunction = library.makeFunction(name: "b_frag")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        let a = d.colorAttachments[0]!; a.isBlendingEnabled = true
        a.sourceRGBBlendFactor = .zero; a.destinationRGBBlendFactor = .oneMinusSourceAlpha; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
        let p = try device.makeRenderPipelineState(descriptor: d); pipelines[format.rawValue] = p; return p
    }

    /// sunStrength: how bright the sun is now (0 at night, in a storm low); light(p).x: how much sun reaches p.
    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, sunTravels: SIMD3<Float>, sunStrength: Float, draws: [PGDraw], light: (SIMD3<Float>) -> SIMD2<Float>, format: MTLPixelFormat) {
        guard sunStrength > 0.02, !draws.isEmpty, let p = try? pipeline(format) else { return }
        ring = (ring + 1) % rings.count; let buf = rings[ring]; let out = buf.contents().bindMemory(to: Instance.self, capacity: capacity); var n = 0
        for d in draws where n < capacity {
            let pos = SIMD3<Float>(d.x, d.y, d.z); if simd_length(pos - eye) > 2400 { continue }
            var half = SIMD2<Float>(15, 11), height: Float = 34
            switch d.kind {
            case Int32(PG_HUMAN): if d.clip == Int32(PG_CLIP_DEATH) { half = SIMD2(34, 14); height = 6 }
            case Int32(PG_ANIMAL): half = SIMD2(26, 11); height = 18
            case Int32(PG_CAR): half = SIMD2(95, 44); height = 30
            default: continue
            }
            let strength = min(0.55, 0.55 * sunStrength * light(pos + SIMD3(0, 0, 40)).x)
            if strength < 0.02 { continue }
            out[n] = Instance(centre: SIMD4(pos, d.yaw * .pi / 180), size: SIMD4(half.x, half.y, strength, height)); n += 1
        }
        guard n > 0 else { return }
        var u = Uniforms(vp: vp, sun: SIMD4(sunTravels, 0))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        enc.setVertexBuffer(buf, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 1)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: n)
    }

    /// Lasting marks the play leaves on the world (scorched ground where fire burned): x, y, ground z, radius; w of strength.
    func encodeMarks(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, marks: [(place: SIMD4<Float>, strength: Float)], format: MTLPixelFormat) {
        guard !marks.isEmpty, let p = try? pipeline(format) else { return }
        ring = (ring + 1) % rings.count; let buf = rings[ring]; let out = buf.contents().bindMemory(to: Instance.self, capacity: capacity); var n = 0
        for m in marks where n < capacity && simd_length(SIMD3(m.place.x, m.place.y, m.place.z) - eye) < 4000 {
            out[n] = Instance(centre: SIMD4(m.place.x, m.place.y, m.place.z, 0), size: SIMD4(m.place.w, m.place.w, m.strength, 0)); n += 1
        }
        guard n > 0 else { return }
        var u = Uniforms(vp: vp, sun: SIMD4(0, 0, -1, 0))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        enc.setVertexBuffer(buf, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 1)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: n)
    }
}

// MARK: - Game controllers (Xbox, PlayStation, MFi): move, look, sprint, jump

enum GamePad {
    struct State { var move: SIMD2<Float>; var look: SIMD2<Float>; var sprint: Bool; var jump: Bool }
    static func poll() -> State? {
        guard let p = GCController.current?.extendedGamepad ?? GCController.controllers().first?.extendedGamepad else { return nil }
        func dz(_ v: Float) -> Float { abs(v) < 0.12 ? 0 : (v - (v > 0 ? 0.12 : -0.12)) / 0.88 }
        return State(move: SIMD2(dz(p.leftThumbstick.xAxis.value), dz(p.leftThumbstick.yAxis.value)),
                     look: SIMD2(dz(p.rightThumbstick.xAxis.value), dz(p.rightThumbstick.yAxis.value)),
                     sprint: (p.leftThumbstickButton?.isPressed ?? false) || p.leftTrigger.value > 0.5, jump: p.buttonA.isPressed)
    }
}

// MARK: - Saves: on the phone and in Telegram (Saved Messages), so play goes on from another phone signed in to the same account

struct SaveGame: Codable {
    var game: String; var eye: [Float]; var yaw: Float; var pitch: Float; var playSeconds: Double; var savedAt: Double
    var marks: [[Float]]? = nil
    // Optional fields keep older camera-only saves readable. New saves carry
    // the shared world's state, not original GTA save data.
    var revision: Int? = nil
    var worldState: Data? = nil
    var worldSHA256: String? = nil
    var verticalVelocity: Float? = nil
    var onGround: Bool? = nil
    var safeEye: [Float]? = nil

    func validate(for expectedGame: String) throws {
        func require(_ ok: Bool) throws { if !ok { throw PackError(description: "invalid or mismatched game save") } }
        func point(_ p: [Float]) -> Bool { p.count == 3 && p.allSatisfy { $0.isFinite && abs($0) <= 1e7 } }
        try require(SaveStore.validName(game) && game == expectedGame && point(eye))
        try require(yaw.isFinite && abs(yaw) <= 1e6 && pitch.isFinite && abs(pitch) <= .pi / 2)
        try require(playSeconds.isFinite && playSeconds >= 0 && playSeconds <= 1e9 && savedAt.isFinite && savedAt > 0 && savedAt < 1e12)
        try require((marks?.count ?? 0) <= 4096)
        for m in marks ?? [] { try require(m.count == 5 && m.allSatisfy { $0.isFinite && abs($0) <= 1e7 } && m[3] >= 0 && m[4] >= 0) }
        if let p = safeEye { try require(point(p)) }
        if let v = verticalVelocity { try require(v.isFinite && abs(v) <= 100000) }
        if let state = worldState {
            try require(revision == 1 && !state.isEmpty && state.count <= 2 * 1024 * 1024)
            try require(worldSHA256 == SHA256.hash(data: state).map { String(format: "%02x", $0) }.joined())
        } else { try require(revision == nil && worldSHA256 == nil) }
    }
}

enum SaveStore {
    static let maximumBytes = 4 * 1024 * 1024
    static var folder: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("saves", isDirectory: true) }
    static func validName(_ game: String) -> Bool {
        !game.isEmpty && game.utf8.count <= 128 && game.utf8.allSatisfy { (48...57).contains($0) || (65...90).contains($0) || (97...122).contains($0) || $0 == 45 || $0 == 95 }
    }
    static func decode(_ data: Data, game: String) throws -> SaveGame {
        guard data.count <= maximumBytes else { throw PackError(description: "save exceeds size limit") }
        let s = try JSONDecoder().decode(SaveGame.self, from: data); try s.validate(for: game); return s
    }
    static func read(_ url: URL, game: String) throws -> SaveGame {
        let f = try FileHandle(forReadingFrom: url); defer { try? f.close() }
        return try decode(f.read(upToCount: maximumBytes + 1) ?? Data(), game: game)
    }
    static func local(_ game: String) -> SaveGame? {
        guard validName(game) else { return nil }
        return try? read(folder.appendingPathComponent(game + ".json"), game: game)
    }
    /// Atomic local save first; failed Telegram uploads retain their copy.
    /// Cloud delivery is reported separately from local persistence.
    static func write(_ s: SaveGame, toTelegram: Bool) throws {
        try s.validate(for: s.game)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let d = try JSONEncoder().encode(s)
        guard d.count <= maximumBytes else { throw PackError(description: "save exceeds size limit") }
        let localURL = folder.appendingPathComponent(s.game + ".json")
        if FileManager.default.fileExists(atPath: localURL.path) {
            let current = try read(localURL, game: s.game)
            if current.savedAt > s.savedAt { throw PackError(description: "refusing to replace a newer save") }
        }
        try d.write(to: localURL, options: .atomic)
        if toTelegram {
            let stamp = String(format: "%.6f", locale: Locale(identifier: "en_US_POSIX"), s.savedAt)
            let copy = folder.appendingPathComponent("\(s.game)-\(stamp).json")
            try d.write(to: copy, options: .atomic)
            TelegramLink.shared.uploadOne(file: copy, name: "\(s.game).save/\(stamp).json") { ok in
                if ok { try? FileManager.default.removeItem(at: copy) }
                NSLog("CELLS SAVE telegram=%@ game=%@", ok ? "confirmed" : "failed; local copy retained", s.game)
            }
        }
    }
    static func newest(_ game: String, completion: @escaping (Result<SaveGame?, Error>) -> Void) {
        guard validName(game) else { completion(.failure(PackError(description: "invalid save game name"))); return }
        let localURL = folder.appendingPathComponent(game + ".json")
        var mine: SaveGame?
        do { if FileManager.default.fileExists(atPath: localURL.path) { mine = try read(localURL, game: game) } }
        catch { completion(.failure(error)); return } // never silently overwrite damaged local progress
        let prefix = game + ".save/"
        func timestamp(_ name: String) -> Double? {
            guard name.hasPrefix(prefix), name.hasSuffix(".json"), let n = Double(name.dropFirst(prefix.count).dropLast(5)), n.isFinite, n > 0, n < 1e12 else { return nil }; return n
        }
        let remote = TelegramLink.shared.index.keys.compactMap { n -> (String, Double)? in timestamp(n).map { (n, $0) } }.max { $0.1 < $1.1 }
        guard let entry = remote, entry.1 > (mine?.savedAt ?? 0) + 0.000001 else { completion(.success(mine)); return }
        TelegramLink.shared.fetch(name: entry.0) { url in
            let result: Result<SaveGame?, Error>
            do {
                guard let url = url else { throw PackError(description: "newer Telegram save could not be downloaded") }
                let s = try read(url, game: game)
                guard abs(s.savedAt - entry.1) < 1.000001 else { throw PackError(description: "Telegram save timestamp mismatch") }
                result = .success(s)
            } catch { result = .failure(error) }
            DispatchQueue.main.async { completion(result) }
        }
    }
}

/// SALTLINE -msaa N: the scene drawn with N samples a pixel (edges and leaves smooth; MetalFX's spatial scaler expects an
/// anti-aliased frame), resolved before it is sharpened up. Every pipeline that draws into that pass uses this count.
enum RenderSamples {
    static let count: Int = {
        let a = LaunchArgs.all
        guard a.contains("-drive"), let i = a.lastIndex(of: "-msaa"), i + 1 < a.count, let n = Int(a[i + 1]), n == 2 || n == 4 else { return 1 }
        return n
    }()
}

// MARK: - MetalFX: the frame drawn at a lower resolution and sharpened up to the screen's

final class Upscaler {
    let device: MTLDevice; let scale: Float
    private var scaler: MTLFXSpatialScaler?; private var colour: MTLTexture?; private var depth: MTLTexture?; private var output: MTLTexture?; private var msaa: MTLTexture?
    private var size = (0, 0, 0, 0); private var copyPipelines: [UInt: MTLRenderPipelineState] = [:]; private let library: MTLLibrary?
    private var failed = false
    /// SALTLINE: bloom, vignette and grain in the copy to the screen (off for everything else).
    var post = false
    /// 0 to 1: motion blur at the picture's edges (speed).
    var motionBlur: Float = 0
    /// Where the sun is on the screen (0-1 across and down); far off the screen when it is behind the camera. Shafts of light spread from it.
    var sunUV = SIMD2<Float>(-10, -10)
    /// How much of a small camera's lens the picture shows (0 none, 1 the dash camera): bent lines, colour fringes, a darker rim, more bloom and grain.
    var lens: Float = 0
    /// The level is lit by a daylight sky: the picture is graded as a mid-day photograph (no golden-hour cast).
    var dayLight = false
    /// Edges smoothed in the finished picture (-no-aa turns it off).
    var smoothEdges = !LaunchArgs.all.contains("-no-aa")
    private var bloom: [MTLTexture] = []; private var postPipes: [String: MTLRenderPipelineState] = [:]; private var frameNo: Float = 0
    static let copySource = """
    #include <metal_stdlib>
    using namespace metal;
    struct CV { float4 position [[position]]; float2 uv; };
    vertex CV c_vert(uint vid [[vertex_id]]) { float2 p = float2((vid << 1) & 2, vid & 2); CV o; o.position = float4(p * 2.0 - 1.0, 0.0, 1.0); o.uv = float2(p.x, 1.0 - p.y); return o; }
    fragment float4 c_frag(CV in [[stage_in]], texture2d<float> t [[texture(0)]]) { constexpr sampler s(filter::linear, address::clamp_to_edge); return t.sample(s, in.uv); }
    // SALTLINE's camera: the light that spills round bright things (sun, glitter on the sea, lamps), a soft vignette, fine grain
    fragment float4 bd_frag(CV in [[stage_in]], texture2d<float> t [[texture(0)]], constant float4 &k [[buffer(0)]]) {
        constexpr sampler s(filter::linear, address::clamp_to_edge); float2 o = k.xy;
        float3 c = (t.sample(s, in.uv + float2(-o.x, -o.y)).rgb + t.sample(s, in.uv + float2(o.x, -o.y)).rgb + t.sample(s, in.uv + float2(-o.x, o.y)).rgb + t.sample(s, in.uv + float2(o.x, o.y)).rgb) * 0.25;
        if (k.z > 0.5) { float l = max(c.r, max(c.g, c.b)); float w = saturate((l - 0.66) / 0.34); c *= w * w; }
        return float4(c, 1.0);
    }
    fragment float4 bb_frag(CV in [[stage_in]], texture2d<float> t [[texture(0)]], constant float4 &k [[buffer(0)]]) {
        constexpr sampler s(filter::linear, address::clamp_to_edge); float2 d = k.xy;
        float3 c = t.sample(s, in.uv).rgb * 0.2270270270;
        c += (t.sample(s, in.uv + d * 1.3846153846).rgb + t.sample(s, in.uv - d * 1.3846153846).rgb) * 0.3162162162;
        c += (t.sample(s, in.uv + d * 3.2307692308).rgb + t.sample(s, in.uv - d * 3.2307692308).rgb) * 0.0702702703;
        return float4(c, 1.0);
    }
    struct PK { float4 a; float4 b; };                 // a: frame, speed blur, the sun on the screen; b: how much of a small camera's lens (the dash camera), 1 to smooth edges
    // Edges smoothed in the finished picture (after Lottes' FXAA, the short form): where a pixel and its diagonal neighbours differ
    // enough to be an edge, the colour is taken along the edge's own direction. Stair-steps on rails, lines, trunks and leaves go;
    // flat areas and fine texture are left as they are.
    static float3 smoothEdges(texture2d<float> t, sampler s, float2 uv) {
        float2 px = 1.0 / float2(t.get_width(), t.get_height()); const float3 W = float3(0.299, 0.587, 0.114);
        float3 m = t.sample(s, uv).rgb;
        float3 nw = t.sample(s, uv + float2(-0.5, -0.5) * px).rgb, ne = t.sample(s, uv + float2(0.5, -0.5) * px).rgb;
        float3 sw = t.sample(s, uv + float2(-0.5, 0.5) * px).rgb, se = t.sample(s, uv + float2(0.5, 0.5) * px).rgb;
        float lm = dot(m, W), lnw = dot(nw, W), lne = dot(ne, W), lsw = dot(sw, W), lse = dot(se, W);
        float lo = min(lm, min(min(lnw, lne), min(lsw, lse))), hi = max(lm, max(max(lnw, lne), max(lsw, lse)));
        if (hi - lo < max(0.03, hi * 0.11)) return m;
        float2 dir = float2(-((lnw + lne) - (lsw + lse)), (lnw + lsw) - (lne + lse));
        float shrink = 1.0 / (min(abs(dir.x), abs(dir.y)) + max((lnw + lne + lsw + lse) * 0.03, 0.0078));
        dir = clamp(dir * shrink, float2(-8.0), float2(8.0)) * px;
        float3 a = 0.5 * (t.sample(s, uv + dir * (1.0 / 3.0 - 0.5)).rgb + t.sample(s, uv + dir * (2.0 / 3.0 - 0.5)).rgb);
        float3 b = a * 0.5 + 0.25 * (t.sample(s, uv - dir * 0.5).rgb + t.sample(s, uv + dir * 0.5).rgb);
        float lb = dot(b, W); return (lb < lo || lb > hi) ? a : b;
    }
    fragment float4 p_frag(CV in [[stage_in]], texture2d<float> t [[texture(0)]], texture2d<float> b1 [[texture(1)]], texture2d<float> b2 [[texture(2)]], constant PK &kk [[buffer(0)]]) {
        constexpr sampler s(filter::linear, address::clamp_to_edge);
        float4 k = kk.a; float lens = kk.b.x; float day = kk.b.z; float2 uv = in.uv;
        // a small wide lens bends straight lines outward toward the corners, and splits colours a little at the edges
        float2 d0 = in.uv - 0.5; float2 da0 = d0 * float2(1.0, 0.46); float r2 = dot(da0, da0) * 3.3;       // about 1 in the corners
        if (lens > 0.0) uv = 0.5 + d0 * (1.0 + 0.15 * lens * r2) / (1.0 + 0.15 * lens);
        float3 c = kk.b.y > 0.5 ? smoothEdges(t, s, uv) : t.sample(s, uv).rgb;
        if (lens > 0.0) { float2 fr = (uv - 0.5) * (0.004 * lens * r2); c.r = t.sample(s, uv + fr).r; c.b = t.sample(s, uv - fr).b; }
        // speed: the edges of the picture streak toward the point the car is heading for (the middle stays sharp)
        float2 dir = uv - float2(0.5, 0.47); float amt = k.y * smoothstep(0.3, 0.72, length(dir)) * 0.022;
        if (amt > 0.0006) { float3 acc = c; for (int i = 1; i <= 4; i++) acc += t.sample(s, uv - dir * amt * float(i)).rgb; c = acc * 0.2; }
        float3 g = (b1.sample(s, uv).rgb * 0.5 + b2.sample(s, uv).rgb * 0.65) * (1.0 + 0.35 * lens) * mix(1.0, 0.4, day);          // (a small sensor blooms more round the bright sky; at mid-day the whole sky is bright: less of it, or the clouds wash out and a haze lies over the palms)
        c = saturate(c);                                                          // (above 1 the S-curve below folds colours over: cyan sparks)
        c = 1.0 - (1.0 - c) * (1.0 - saturate(g * 0.85));                        // screen blend: the glow never clips
        if (k.z > -1.0) {       // shafts from the low sun, through the palms and the damp air: the glow smeared along lines from the sun
            float2 dv = uv - k.zw; float2 da = dv * float2(2.17, 1.0); float fall = exp(-dot(da, da) * 2.4);
            if (fall > 0.03) {
                float3 ray = float3(0.0);
                for (int i = 1; i <= 8; i++) ray += b1.sample(s, uv - dv * (float(i) * 0.09), level(0.0)).rgb * (1.0 - float(i) * 0.1);
                c = min(c + ray * (0.07 * fall) * mix(float3(1.0, 0.8, 0.55), float3(0.4, 0.4, 0.38), day), float3(1.0));
            }
            // the lens itself: a soft glare round the sun and a faint streak across it, as much as the sun shows (none when a palm hides it)
            float shows = saturate(dot(b2.sample(s, k.zw).rgb, float3(0.5)));
            float glare = exp(-dot(da, da) * 38.0) * 0.1 + exp(-abs(dv.y) * 150.0) * exp(-abs(dv.x) * 2.8) * 0.13;
            c = min(c + glare * shows * mix(float3(1.0, 0.74, 0.44), float3(0.5, 0.5, 0.48), day), float3(1.0));
        }
        // a film-like grade: a gentle S-curve, warm highlights and cool shadows (golden hour), a touch more colour
        float L = dot(c, float3(0.2126, 0.7152, 0.0722));
        // (daylight: what a camera records at mid-day: a lighter curve, no colour cast, no added colour)
        c = mix(c, c * c * (3.0 - 2.0 * c), mix(0.42, 0.1, day));          // (mid-day: shade must keep its detail; the level's own curve has contrast enough)
        c *= mix(mix(float3(0.93, 0.98, 1.07), float3(1.1, 1.0, 0.84), smoothstep(0.04, 0.5, L)), float3(1.0), day);
        c = mix(float3(dot(c, float3(0.2126, 0.7152, 0.0722))), c, mix(1.06, 1.0, day));
        float2 q = in.uv - 0.5; c *= 1.0 - dot(q, q) * (mix(0.5, 0.3, day) + 0.45 * lens);
        float n = fract(sin(dot(in.position.xy + k.x, float2(12.9898, 78.233))) * 43758.5453) - 0.5; c += n * ((1.6 + 2.2 * lens) / 255.0);
        return float4(c, 1.0);
    }
    """
    /// direct: no MetalFX; the frame is drawn at the drawable's own size (the display scales it to the screen) and only the camera
    /// pass (bloom, grade) runs on it: the cheapest full frame (SALTLINE -no-metalfx).
    let direct: Bool
    init(device: MTLDevice, scale: Float, direct: Bool = false) {
        self.device = device; self.direct = direct; self.scale = direct ? 1 : min(max(scale, 0.4), 1); library = try? device.makeLibrary(source: Upscaler.copySource, options: nil)
    }
    var inputSize: (Int, Int) { (size.0, size.1) }
    var active: Bool { (scaler != nil || (direct && colour != nil)) && !failed }

    /// The offscreen pass at the lower resolution for a screen of (width, height); nil if MetalFX cannot be used here.
    func scenePass(width: Int, height: Int, format: MTLPixelFormat, clear: MTLClearColor) -> MTLRenderPassDescriptor? {
        guard !failed, library != nil, direct || MTLFXSpatialScalerDescriptor.supportsDevice(device) else { return nil }
        let iw = max(16, Int(Float(width) * scale)), ih = max(16, Int(Float(height) * scale))
        if direct, size != (iw, ih, width, height) || colour == nil {
            let cd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: iw, height: ih, mipmapped: false); cd.storageMode = .private; cd.usage = [.renderTarget, .shaderRead]
            let dd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: iw, height: ih, mipmapped: false); dd.storageMode = .memoryless; dd.usage = .renderTarget
            let n = RenderSamples.count; msaa = nil
            if n > 1 {      // smooth edges at full resolution: the samples stay in tile memory, the resolved frame is written out
                dd.textureType = .type2DMultisample; dd.sampleCount = n
                let md = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: iw, height: ih, mipmapped: false)
                md.textureType = .type2DMultisample; md.sampleCount = n; md.storageMode = .memoryless; md.usage = .renderTarget
                msaa = device.makeTexture(descriptor: md); if msaa == nil { failed = true; return nil }
            }
            guard let c = device.makeTexture(descriptor: cd), let d = device.makeTexture(descriptor: dd) else { failed = true; return nil }
            colour = c; depth = d; output = c; size = (iw, ih, width, height)
            NSLog("CELLS DIRECT frame %lldx%lld (no MetalFX)", Int64(iw), Int64(ih))
        }
        if !direct, size != (iw, ih, width, height) || scaler == nil {
            let sd = MTLFXSpatialScalerDescriptor(); sd.inputWidth = iw; sd.inputHeight = ih; sd.outputWidth = width; sd.outputHeight = height
            sd.colorTextureFormat = format; sd.outputTextureFormat = format; sd.colorProcessingMode = .perceptual
            guard let s = sd.makeSpatialScaler(device: device) else { failed = true; NSLog("CELLS METALFX unavailable"); return nil }
            let cd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: iw, height: ih, mipmapped: false); cd.storageMode = .private; cd.usage = [s.colorTextureUsage, .renderTarget]
            let dd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: iw, height: ih, mipmapped: false); dd.storageMode = .private; dd.usage = .renderTarget
            let n = RenderSamples.count; msaa = nil
            if n > 1 {      // samples live only in the GPU's tile memory; only the resolved frame is written out
                dd.textureType = .type2DMultisample; dd.sampleCount = n; dd.storageMode = .memoryless
                let md = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: iw, height: ih, mipmapped: false)
                md.textureType = .type2DMultisample; md.sampleCount = n; md.storageMode = .memoryless; md.usage = .renderTarget
                msaa = device.makeTexture(descriptor: md); if msaa == nil { failed = true; return nil }
            }
            let od = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: width, height: height, mipmapped: false); od.storageMode = .private; od.usage = [s.outputTextureUsage, .shaderRead]
            guard let c = device.makeTexture(descriptor: cd), let d = device.makeTexture(descriptor: dd), let o = device.makeTexture(descriptor: od) else { failed = true; return nil }
            s.colorTexture = c; s.outputTexture = o; s.inputContentWidth = iw; s.inputContentHeight = ih
            scaler = s; colour = c; depth = d; output = o; size = (iw, ih, width, height)
            NSLog("CELLS METALFX spatial %lldx%lld -> %lldx%lld", Int64(iw), Int64(ih), Int64(width), Int64(height))
        }
        let pass = MTLRenderPassDescriptor()
        if let m = msaa {
            pass.colorAttachments[0].texture = m; pass.colorAttachments[0].resolveTexture = colour; pass.colorAttachments[0].loadAction = .clear
            pass.colorAttachments[0].storeAction = .multisampleResolve; pass.colorAttachments[0].clearColor = clear
        } else { pass.colorAttachments[0].texture = colour; pass.colorAttachments[0].loadAction = .clear; pass.colorAttachments[0].storeAction = .store; pass.colorAttachments[0].clearColor = clear }
        pass.depthAttachment.texture = depth; pass.depthAttachment.loadAction = .clear; pass.depthAttachment.clearDepth = 1; pass.depthAttachment.storeAction = .dontCare
        return pass
    }

    /// Sharpens the offscreen frame up to the screen's size and copies it into the drawable.
    func finish(_ cb: MTLCommandBuffer, into drawable: MTLTexture) { prepare(cb); present(cb, into: drawable) }

    /// Everything that needs no drawable: the sharpening up (MetalFX) and the bloom. It can go in a command buffer that is
    /// committed before the drawable is asked for, so the GPU never waits for the screen inside the frame's own work.
    private var prepared = false
    func prepare(_ cb: MTLCommandBuffer) {
        prepared = false
        guard let lib = library else { return }
        if !direct { guard let s = scaler else { return }; s.encode(commandBuffer: cb) }
        if post, let src = colour { prepared = bloomPasses(cb, src: src, lib: lib) }
    }
    /// The last pass, into the drawable: the camera pass (grade, bloom, blur, grain) or a plain copy.
    func present(_ cb: MTLCommandBuffer, into drawable: MTLTexture) {
        guard let lib = library, let up = direct ? colour : output else { return }
        if post, prepared, finalPass(cb, upscaled: up, into: drawable, lib: lib) { return }
        copy(cb, up, into: drawable, lib: lib)
    }

    private func copy(_ cb: MTLCommandBuffer, _ o: MTLTexture, into drawable: MTLTexture, lib: MTLLibrary) {
        let pass = MTLRenderPassDescriptor(); pass.colorAttachments[0].texture = drawable; pass.colorAttachments[0].loadAction = .dontCare; pass.colorAttachments[0].storeAction = .store
        guard let enc = cb.makeRenderCommandEncoder(descriptor: pass) else { return }
        if copyPipelines[drawable.pixelFormat.rawValue] == nil {
            let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: "c_vert"); d.fragmentFunction = lib.makeFunction(name: "c_frag"); d.colorAttachments[0].pixelFormat = drawable.pixelFormat
            copyPipelines[drawable.pixelFormat.rawValue] = try? device.makeRenderPipelineState(descriptor: d)
        }
        if let p = copyPipelines[drawable.pixelFormat.rawValue] { enc.setRenderPipelineState(p); enc.setFragmentTexture(o, index: 0); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3) }
        enc.endEncoding()
    }

    private func postPipe(_ frag: String, _ format: MTLPixelFormat, _ lib: MTLLibrary) -> MTLRenderPipelineState? {
        let key = frag + "\(format.rawValue)"; if let p = postPipes[key] { return p }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: "c_vert"); d.fragmentFunction = lib.makeFunction(name: frag); d.colorAttachments[0].pixelFormat = format
        let p = try? device.makeRenderPipelineState(descriptor: d); postPipes[key] = p; return p
    }
    /// Bright parts of the small frame, blurred at a quarter and an eighth of its size, laid over the sharpened frame.
    private func bloomPasses(_ cb: MTLCommandBuffer, src: MTLTexture, lib: MTLLibrary) -> Bool {
        let w1 = max(8, src.width / 4), h1 = max(8, src.height / 4), w2 = max(4, src.width / 8), h2 = max(4, src.height / 8)
        if bloom.count != 4 || bloom[0].width != w1 || bloom[0].height != h1 {
            bloom = []
            for (w, h) in [(w1, h1), (w1, h1), (w2, h2), (w2, h2)] {
                let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba16Float, width: w, height: h, mipmapped: false); td.storageMode = .private; td.usage = [.renderTarget, .shaderRead]
                guard let t = device.makeTexture(descriptor: td) else { return false }; bloom.append(t)
            }
        }
        guard let down = postPipe("bd_frag", .rgba16Float, lib), let blur = postPipe("bb_frag", .rgba16Float, lib) else { return false }
        func pass(_ target: MTLTexture, _ pipe: MTLRenderPipelineState, _ input: MTLTexture, _ k: SIMD4<Float>) {
            let pd = MTLRenderPassDescriptor(); pd.colorAttachments[0].texture = target; pd.colorAttachments[0].loadAction = .dontCare; pd.colorAttachments[0].storeAction = .store
            guard let e = cb.makeRenderCommandEncoder(descriptor: pd) else { return }
            var kk = k; e.setRenderPipelineState(pipe); e.setFragmentTexture(input, index: 0); e.setFragmentBytes(&kk, length: 16, index: 0)
            e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); e.endEncoding()
        }
        pass(bloom[0], down, src, SIMD4(1 / Float(src.width), 1 / Float(src.height), 1, 0))
        pass(bloom[1], blur, bloom[0], SIMD4(1 / Float(w1), 0, 0, 0)); pass(bloom[0], blur, bloom[1], SIMD4(0, 1 / Float(h1), 0, 0))
        pass(bloom[2], down, bloom[0], SIMD4(1 / Float(w1), 1 / Float(h1), 0, 0))
        pass(bloom[3], blur, bloom[2], SIMD4(1 / Float(w2), 0, 0, 0)); pass(bloom[2], blur, bloom[3], SIMD4(0, 1 / Float(h2), 0, 0))
        return true
    }

    private func finalPass(_ cb: MTLCommandBuffer, upscaled: MTLTexture, into drawable: MTLTexture, lib: MTLLibrary) -> Bool {
        guard bloom.count == 4, let fin = postPipe("p_frag", drawable.pixelFormat, lib) else { return false }
        let pd = MTLRenderPassDescriptor(); pd.colorAttachments[0].texture = drawable; pd.colorAttachments[0].loadAction = .dontCare; pd.colorAttachments[0].storeAction = .store
        guard let e = cb.makeRenderCommandEncoder(descriptor: pd) else { return false }
        frameNo = (frameNo + 1).truncatingRemainder(dividingBy: 997); var k = [SIMD4<Float>(frameNo * 7.31, motionBlur, sunUV.x, sunUV.y), SIMD4<Float>(lens, smoothEdges ? 1 : 0, dayLight ? 1 : 0, 0)]
        e.setRenderPipelineState(fin); e.setFragmentTexture(upscaled, index: 0); e.setFragmentTexture(bloom[0], index: 1); e.setFragmentTexture(bloom[2], index: 2)
        e.setFragmentBytes(&k, length: 32, index: 0); e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); e.endEncoding()
        return true
    }
}


/// How much memory the app holds and how much more iOS will let it take before ending it (read once a second; safe to ask
/// every frame from any thread).
enum MemoryGauge {
    private static var at = 0.0, used = 0.0, room = 8192.0
    private static var lock = os_unfair_lock()
    static func read() -> (usedMB: Double, roomMB: Double) {
        os_unfair_lock_lock(&lock); defer { os_unfair_lock_unlock(&lock) }
        let now = CACurrentMediaTime()
        if now - at > 1 { at = now; used = appMemoryMB(); let r = os_proc_available_memory(); room = r > 0 ? Double(r) / 1_048_576 : 8192 }
        return (used, room)
    }
}


/// Ray tracing on the phone's GPU (launch flag -rt). The level's triangles near the car are kept in Metal's own ray-tracing
/// structures: one for each tile, built once when the tile arrives (on the GPU, off the frame's own queue), joined into one
/// structure whenever the set of tiles changes. The surface shader then follows the wet road's mirror ray through them.
/// Every triangle counts as solid (a leaf card's cut-out is settled by the surroundings picture the shader reads at the hit).
final class RoadRays {
    let device: MTLDevice; private let queue: MTLCommandQueue; private let lock = NSLock()
    private var built: [String: MTLAccelerationStructure] = [:]; private var building: Set<String> = []; private var sizes: [String: Int] = [:]; private var empty: Set<String> = []
    private var whole: MTLAccelerationStructure?; private var wholeParts: [MTLAccelerationStructure] = []; private var wholeNames: [String] = []; private var joining = false
    /// Tiles nearer than this (inches) are traced; further off the road mirrors the surroundings picture as before.
    var reach: Float = 150 * 39.37
    private(set) var tileCount = 0; private(set) var triangleCount = 0

    init?(device: MTLDevice) {
        guard device.supportsRaytracing, device.supportsRaytracingFromRender, let q = device.makeCommandQueue() else { return nil }
        self.device = device; queue = q
    }

    /// The joined structure and the tile structures it stands on (to be marked as used by the pass that reads it).
    func current() -> (MTLAccelerationStructure?, [MTLAccelerationStructure]) { lock.lock(); defer { lock.unlock() }; return (whole, wholeParts) }

    /// Once a frame, with the tiles within reach: starts one missing tile, forgets the far ones, joins them when the set has changed.
    func update(_ tiles: [SurfaceWorld.Tile], cutOut: Set<Int>) {
        lock.lock()
        var names = Set<String>(); for t in tiles { names.insert(t.info.name) }
        for n in Array(built.keys) where !names.contains(n) { built[n] = nil; sizes[n] = nil }
        var next: SurfaceWorld.Tile? = nil
        for t in tiles where built[t.info.name] == nil && !building.contains(t.info.name) && !empty.contains(t.info.name) { next = t; break }
        if let t = next { building.insert(t.info.name) }
        var have: [String] = []; for t in tiles where built[t.info.name] != nil { have.append(t.info.name) }
        have.sort()
        var parts: [MTLAccelerationStructure] = []; var tris = 0
        let mustJoin = !joining && !have.isEmpty && have != wholeNames
        if mustJoin { joining = true; for n in have { if let a = built[n] { parts.append(a); tris += sizes[n] ?? 0 } } }
        lock.unlock()
        if let t = next { start(t, cutOut) }
        if mustJoin { join(have, parts, tris) }
    }

    private func start(_ t: SurfaceWorld.Tile, _ cutOut: Set<Int>) {
        // solid surfaces only: a leaf card is a large four-cornered face mostly of nothing, and thousands of them overlapping made
        // each ray slow (27 ms a frame on the first phone run) and drew their rectangles into the mirror
        let name = t.info.name; var count = 0; var list: [MTLAccelerationStructureGeometryDescriptor] = []
        for dr in t.draws where dr.count >= 3 && !cutOut.contains(dr.material) {
            let g = MTLAccelerationStructureTriangleGeometryDescriptor()
            g.vertexBuffer = t.vertices; g.vertexStride = 40; g.indexBuffer = t.indices; g.indexBufferOffset = dr.first * 4; g.indexType = .uint32; g.triangleCount = dr.count / 3
            list.append(g); count += dr.count / 3
        }
        // (a tile of nothing but leaves has no solid triangle: it is remembered as empty, never asked of Metal)
        if list.isEmpty { lock.lock(); building.remove(name); empty.insert(name); lock.unlock(); return }
        let d = MTLPrimitiveAccelerationStructureDescriptor(); d.geometryDescriptors = list
        let need = device.accelerationStructureSizes(descriptor: d)
        guard count > 0, let acc = device.makeAccelerationStructure(size: need.accelerationStructureSize),
              let scratch = device.makeBuffer(length: max(need.buildScratchBufferSize, 16), options: .storageModePrivate),
              let cb = queue.makeCommandBuffer(), let enc = cb.makeAccelerationStructureCommandEncoder() else {
            lock.lock(); building.remove(name); lock.unlock(); return
        }
        enc.build(accelerationStructure: acc, descriptor: d, scratchBuffer: scratch, scratchBufferOffset: 0); enc.endEncoding()
        cb.addCompletedHandler { [weak self] _ in
            guard let s = self else { return }
            s.lock.lock(); s.building.remove(name); s.built[name] = acc; s.sizes[name] = count; s.lock.unlock()
        }
        cb.commit()
    }

    private func join(_ names: [String], _ parts: [MTLAccelerationStructure], _ tris: Int) {
        let stride = MemoryLayout<MTLAccelerationStructureInstanceDescriptor>.stride
        guard !parts.isEmpty, let ib = device.makeBuffer(length: stride * parts.count, options: .storageModeShared) else { lock.lock(); joining = false; lock.unlock(); return }
        let p = ib.contents().bindMemory(to: MTLAccelerationStructureInstanceDescriptor.self, capacity: parts.count)
        for i in 0..<parts.count {
            var one = MTLAccelerationStructureInstanceDescriptor()
            one.transformationMatrix = MTLPackedFloat4x3(columns: (MTLPackedFloat3Make(1, 0, 0), MTLPackedFloat3Make(0, 1, 0), MTLPackedFloat3Make(0, 0, 1), MTLPackedFloat3Make(0, 0, 0)))
            one.options = .opaque; one.mask = 0xFF; one.intersectionFunctionTableOffset = 0; one.accelerationStructureIndex = UInt32(i)
            p[i] = one
        }
        let d = MTLInstanceAccelerationStructureDescriptor(); d.instancedAccelerationStructures = parts; d.instanceCount = parts.count; d.instanceDescriptorBuffer = ib
        let need = device.accelerationStructureSizes(descriptor: d)
        guard let acc = device.makeAccelerationStructure(size: need.accelerationStructureSize),
              let scratch = device.makeBuffer(length: max(need.buildScratchBufferSize, 16), options: .storageModePrivate),
              let cb = queue.makeCommandBuffer(), let enc = cb.makeAccelerationStructureCommandEncoder() else { lock.lock(); joining = false; lock.unlock(); return }
        enc.build(accelerationStructure: acc, descriptor: d, scratchBuffer: scratch, scratchBufferOffset: 0); enc.endEncoding()
        cb.addCompletedHandler { [weak self] _ in
            guard let s = self else { return }
            s.lock.lock(); s.whole = acc; s.wholeParts = parts; s.wholeNames = names; s.joining = false; s.tileCount = parts.count; s.triangleCount = tris; s.lock.unlock()
            _ = ib
        }
        cb.commit()
    }
}
// MARK: - Importing a game the player owns, on the phone (Experiments/W3Import): the GOG installer is read in place, the
// game's own archives are taken out and checked. First target: The Witcher 3 (GOG offline installer, Inno Setup).
import UniformTypeIdentifiers

/// Reads the player's GOG installer from a folder they pick in the Files app (the .exe and whichever -N.bin parts they have
/// downloaded), lists the game's archives, and takes out the ones asked for into the app's own folder, every checksum checked.
final class GameImport: ObservableObject {
    struct Archive: Identifiable { let id: Int32; let path: String; let size: UInt64; let parts: [UInt32] }
    @Published var lines: [String] = []
    @Published var archives: [Archive] = []
    @Published var busy = false
    @Published var progress = ""
    @Published var folderName = ""
    /// The part the importer is waiting for (downloading one part at a time), or nil.
    @Published var waitingFor: String?
    /// Delete each installer part once everything in it has been taken out (for phones with little free space).
    @Published var deleteAfterUse = false
    fileprivate let partReady = DispatchSemaphore(value: 0); fileprivate var stopWaiting = false
    private var installer: OpaquePointer?
    private var folder: URL?
    private let queue = DispatchQueue(label: "hallow.import", qos: .userInitiated)
    private let bookmarkKey = "hallow.import.folder"
    let output = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("imports/witcher3")

    init() {
        if let d = UserDefaults.standard.data(forKey: bookmarkKey) {
            var stale = false
            if let url = try? URL(resolvingBookmarkData: d, bookmarkDataIsStale: &stale) { open(folder: url, remember: stale) }
        }
    }

    private func say(_ s: String) { DispatchQueue.main.async { self.lines.append(s); if self.lines.count > 60 { self.lines.removeFirst() } }; NSLog("CELLS IMPORT %@", s) }

    /// The folder the player picked (security-scoped: access is asked for while it is read).
    func open(folder url: URL, remember: Bool = true) {
        if remember, url.startAccessingSecurityScopedResource() {
            if let b = try? url.bookmarkData(options: [], includingResourceValuesForKeys: nil, relativeTo: nil) { UserDefaults.standard.set(b, forKey: bookmarkKey) }
            url.stopAccessingSecurityScopedResource()
        }
        folder = url; DispatchQueue.main.async { self.folderName = url.lastPathComponent; self.archives = []; self.lines = [] }
        busy = true
        queue.async { [self] in
            defer { DispatchQueue.main.async { self.busy = false } }
            let scoped = url.startAccessingSecurityScopedResource(); defer { if scoped { url.stopAccessingSecurityScopedResource() } }
            let files = (try? FileManager.default.contentsOfDirectory(at: url, includingPropertiesForKeys: [.fileSizeKey])) ?? []
            guard let exe = files.filter({ $0.pathExtension.lowercased() == "exe" && $0.lastPathComponent.lowercased().hasPrefix("setup") }).sorted(by: { $0.lastPathComponent < $1.lastPathComponent }).first
                    ?? files.first(where: { $0.pathExtension.lowercased() == "exe" }) else {
                say("No setup_*.exe in \(url.lastPathComponent). Pick the folder holding the GOG installer files."); return
            }
            if let old = installer { w3_inno_close(old); installer = nil }
            let t0 = CACurrentMediaTime()
            guard let inst = w3_inno_open(exe.path) else { say("Cannot read \(exe.lastPathComponent): \(String(cString: w3_inno_error()))"); return }
            installer = inst
            let n = w3_inno_file_count(inst); var total: UInt64 = 0; var found: [Archive] = []
            for i in 0..<n {
                var f = W3InnoFile(); guard w3_inno_file(inst, i, &f) == 1 else { continue }
                let path = withUnsafePointer(to: &f.path) { $0.withMemoryRebound(to: CChar.self, capacity: 1024) { String(cString: $0) } }
                total += f.size
                if path.lowercased().hasSuffix(".bundle") || path.lowercased().hasSuffix(".cache") || path.lowercased().hasSuffix("metadata.store") {
                    var idx = Int32(i); var parts = [UInt32](repeating: 0, count: 64)
                    let k = Int(w3_inno_slices_for(inst, &idx, 1, &parts, 64))
                    found.append(Archive(id: Int32(i), path: path, size: f.size, parts: Array(parts.prefix(min(k, 64)))))
                }
            }
            let slices = Int(w3_inno_slice_count(inst))
            let have = (0..<slices).filter { s in var b = [CChar](repeating: 0, count: 512); w3_inno_slice_name(inst, UInt32(s), &b, 512); let name = String(cString: b).lowercased(); return name.isEmpty || files.contains { $0.lastPathComponent.lowercased() == name } }
            say(String(format: "%@ (%@): %lld files, %.1f GB, read in %.2f s", String(cString: w3_inno_app_name(inst)), String(cString: w3_inno_version(inst)), Int64(n), Double(total) / 1_073_741_824, CACurrentMediaTime() - t0))
            say("Installer parts here: \(have.count) of \(slices)" + (have.count < slices ? " (missing: " + (0..<slices).filter { !have.contains($0) }.map { "\($0 + 1)" }.joined(separator: ", ") + ")" : ""))
            let w = String(cString: w3_inno_warnings(inst)); if !w.isEmpty { say("Notes while reading: " + w.split(separator: "\n").prefix(3).joined(separator: " | ")) }
            say("Game archives: \(found.count)")
            DispatchQueue.main.async { self.archives = found.sorted { $0.size < $1.size } }
        }
    }

    /// Takes archives out of the installer and checks each by its own table of contents (Witcher 3 bundles: every entry is
    /// decompressed once and counted).
    func extract(_ chosen: [Archive]) {
        guard let inst = installer, let url = folder, !busy else { return }
        busy = true
        queue.async { [self] in
            defer { DispatchQueue.main.async { self.busy = false; self.progress = "" } }
            let scoped = url.startAccessingSecurityScopedResource(); defer { if scoped { url.stopAccessingSecurityScopedResource() } }
            try? FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
            var ids = chosen.map { $0.id }; let t0 = CACurrentMediaTime()
            let box = ImportProgressBox(); box.owner = self
            w3_inno_set_slice_events(inst, { slice, event, user in
                guard let b = Unmanaged<ImportProgressBox>.fromOpaque(user!).takeUnretainedValue().owner else { return 0 }
                return b.sliceEvent(slice, event) ? 1 : 0
            }, Unmanaged.passUnretained(box).toOpaque())
            let n = w3_inno_extract(inst, &ids, Int32(ids.count), output.path, { done, total, name, user in
                let b = Unmanaged<ImportProgressBox>.fromOpaque(user!).takeUnretainedValue(); let now = CACurrentMediaTime()
                if now - b.last > 0.5 || done == total { b.last = now; let s = String(format: "%.0f of %.0f MB: %@", Double(done) / 1_048_576, Double(total) / 1_048_576, name.map { String(cString: $0) } ?? ""); DispatchQueue.main.async { b.owner?.progress = s } }
                return 1
            }, Unmanaged.passUnretained(box).toOpaque())
            w3_inno_set_slice_events(inst, nil, nil)
            let secs = CACurrentMediaTime() - t0; let mb = Double(chosen.reduce(0) { $0 + $1.size }) / 1_048_576
            if n < 0 { say("Taking out failed: \(String(cString: w3_inno_error()))"); return }
            say(String(format: "Took out %lld file(s), %.1f MB in %.1f s (%.1f MB/s), every checksum matched", Int64(n), mb, secs, mb / max(secs, 0.001)))
            for a in chosen where a.path.lowercased().hasSuffix(".bundle") { checkBundle(output.appendingPathComponent(a.path)) }
        }
    }

    /// Before a part is read: wait until it is in the folder. After: delete it if asked to. (On the import thread.)
    fileprivate func sliceEvent(_ slice: UInt32, _ event: Int32) -> Bool {
        guard let inst = installer, let url = folder else { return false }
        var b = [CChar](repeating: 0, count: 512); w3_inno_slice_name(inst, slice, &b, 512); let name = String(cString: b)
        func find() -> URL? { ((try? FileManager.default.contentsOfDirectory(at: url, includingPropertiesForKeys: nil)) ?? []).first { $0.lastPathComponent.lowercased() == name.lowercased() } }
        if event == 1 {
            if deleteAfterUse, let f = find() { do { try FileManager.default.removeItem(at: f); say("Deleted \(name) (everything needed from it is out)") } catch { say("Could not delete \(name): \(error.localizedDescription)") } }
            return true
        }
        while find() == nil {
            say("Waiting for installer part \(slice + 1): \(name). Download it into \(url.lastPathComponent), then tap Continue.")
            stopWaiting = false; DispatchQueue.main.async { self.waitingFor = name }
            partReady.wait()
            DispatchQueue.main.async { self.waitingFor = nil }
            if stopWaiting { return false }
        }
        return true
    }
    func partArrived() { partReady.signal() }
    func stopImport() { stopWaiting = true; partReady.signal() }

    private func checkBundle(_ url: URL) {
        guard let b = w3_bundle_open(url.path) else { say("\(url.lastPathComponent): not readable: \(String(cString: w3_error()))"); return }
        defer { w3_bundle_close(b) }
        let count = w3_bundle_count(b); var codecs: [UInt32: Int] = [:]; var crc: [Int32: Int] = [:]; var failed = 0, bytes: UInt64 = 0; var samples: [String] = []
        var buf = [UInt8](); let t0 = CACurrentMediaTime()
        var cr2wFiles = 0, cr2wFailed = 0, propsRead = 0, propsFailed = 0; var classes: [String: Int] = [:]
        for i in 0..<count {
            var e = W3BundleEntry(); guard w3_bundle_entry(b, i, &e) == 1 else { continue }
            codecs[e.compression, default: 0] += 1
            if buf.count < Int(e.size) { buf = [UInt8](repeating: 0, count: Int(e.size)) }
            let got = buf.withUnsafeMutableBytes { w3_bundle_extract(b, i, $0.baseAddress, $0.count) }
            if got < 0 { failed += 1; if failed <= 3 { say("  entry \(i): \(String(cString: w3_error()))") } } else {
                bytes += UInt64(got); crc[w3_bundle_last_crc_status(b), default: 0] += 1
                // REDengine resources inside: read their structure (classes and the first object's properties)
                if got >= 4, buf[0] == 0x43, buf[1] == 0x52, buf[2] == 0x32, buf[3] == 0x57 {
                    cr2wFiles += 1
                    if let c = buf.withUnsafeBytes({ w3_cr2w_open($0.baseAddress, Int(got)) }) {
                        for k in 0..<w3_cr2w_export_count(c) { var x = W3Export(); if w3_cr2w_export(c, k, &x) == 1 { classes[String(cString: x.className), default: 0] += 1 } }
                        var x = W3Export(); var props = [W3Property](repeating: W3Property(), count: 64); var end: UInt32 = 0
                        if w3_cr2w_export(c, 0, &x) == 1 {
                            let k = w3_cr2w_properties(c, x.offset, x.size, &props, 64, &end)
                            if k >= 0 { propsRead += 1 } else { propsFailed += 1; if propsFailed <= 3 { say("  properties of \(String(cString: x.className)): \(String(cString: w3_cr2w_error()))") } }
                        }
                        w3_cr2w_close(c)
                    } else { cr2wFailed += 1; if cr2wFailed <= 3 { say("  CR2W entry \(i): \(String(cString: w3_cr2w_error()))") } }
                }
            }
            if samples.count < 4 { samples.append(withUnsafePointer(to: &e.name) { $0.withMemoryRebound(to: CChar.self, capacity: 257) { String(cString: $0) } }) }
        }
        let codecNames = codecs.sorted { $0.key < $1.key }.map { "\(["stored", "zlib", "snappy", "doboz", "lz4", "lz4hc"][min(Int($0.key), 5)])=\($0.value)" }.joined(separator: " ")
        say(String(format: "%@: %lld entries, %lld failed, %.1f MB unpacked in %.1f s | %@ | checksum crc32=%lld crc32c=%lld none=%lld neither=%lld", url.lastPathComponent, Int64(count), Int64(failed), Double(bytes) / 1_048_576, CACurrentMediaTime() - t0,
                   codecNames, Int64(crc[1] ?? 0), Int64(crc[2] ?? 0), Int64(crc[0] ?? 0), Int64(crc[-1] ?? 0)))
        say("  e.g. " + samples.joined(separator: ", "))
        say(String(format: "  REDengine files: %lld read, %lld not readable; first object's properties read in %lld, failed in %lld", Int64(cr2wFiles - cr2wFailed), Int64(cr2wFailed), Int64(propsRead), Int64(propsFailed)))
        say("  classes: " + classes.sorted { $0.value > $1.value }.prefix(10).map { "\($0.key) \($0.value)" }.joined(separator: ", "))
    }
}

/// Carries the importer to the C progress callback (a C function cannot capture Swift values).
final class ImportProgressBox { var last = 0.0; weak var owner: GameImport? }

/// The import screen inside HALLOW.
struct ImportView: View {
    @StateObject var model = GameImport()
    @State private var picking = false
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    HStack { Text("Import a game you own").font(.title2.bold()).foregroundColor(.white); Spacer(); Button("Close") { dismiss() } }
                    Text("Download the GOG offline installer (Windows) in Safari, then pick the folder that holds setup_….exe and its .bin parts. Only your own copy is read; nothing is shared.").foregroundColor(.gray).font(.footnote)
                    Button(model.folderName.isEmpty ? "Pick the installer folder" : "Folder: \(model.folderName) (pick another)") { picking = true }.buttonStyle(.borderedProminent).disabled(model.busy)
                    Toggle("Delete each installer part once it has been read (saves space)", isOn: $model.deleteAfterUse).foregroundColor(.white).font(.footnote)
                    if model.busy { ProgressView().tint(.white) }
                    if let part = model.waitingFor {
                        Text("Download \(part) into the same folder, then continue.").foregroundColor(.yellow).font(.footnote)
                        HStack { Button("Continue") { model.partArrived() }.buttonStyle(.borderedProminent); Button("Stop") { model.stopImport() }.buttonStyle(.bordered) }
                    }
                    if !model.progress.isEmpty { Text(model.progress).foregroundColor(.white).font(.footnote) }
                    ForEach(Array(model.lines.enumerated()), id: \.offset) { Text($0.element).foregroundColor(.white).font(.footnote.monospaced()) }
                    if let small = model.archives.first(where: { $0.path.lowercased().hasSuffix(".bundle") }) {
                        Button("Test: take out the smallest archive (\(String(format: "%.1f MB", Double(small.size) / 1_048_576)), parts \(small.parts.map { "\($0 + 1)" }.joined(separator: ", ")))") { model.extract([small]) }
                            .buttonStyle(.bordered).disabled(model.busy)
                    }
                    ForEach(model.archives.prefix(200)) { a in
                        Text(String(format: "%8.1f MB  %@  (part %@)", Double(a.size) / 1_048_576, a.path, a.parts.map { "\($0 + 1)" }.joined(separator: ","))).foregroundColor(.gray).font(.caption2.monospaced())
                    }
                }.padding(24)
            }
        }
        .fileImporter(isPresented: $picking, allowedContentTypes: [.folder]) { result in if case .success(let url) = result { model.open(folder: url) } }
    }
}
// Read-only bridge from the creator's existing GTA Telegram manifest to the new
// stored-view HALLOW. These checks do not make a title playable.
import Foundation
import CoreFoundation
import CryptoKit

enum GTAIntakeError: Error, LocalizedError {
    case invalid(String)
    var errorDescription: String? { if case let .invalid(s) = self { return s }; return nil }
}

struct GTAStoredManifest: Codable {
    struct Part: Codable { let offset: Int64; let size: Int64; let message: Int64 }
    struct File: Codable { let index: UInt32; let path: String; let size: Int64; let parts: [Part] }
    let version: Int
    let game: String
    let chat: Int64
    let files: [File]

    static func decode(_ data: Data) throws -> GTAStoredManifest {
        guard data.count <= 1_048_576 else { throw GTAIntakeError.invalid("Manifest exceeds 1 MiB") }
        let m = try JSONDecoder().decode(GTAStoredManifest.self, from: data)
        guard m.version == 1, m.game == "GTA5", m.chat > 0,
              !m.files.isEmpty, m.files.count <= 10_000 else { throw GTAIntakeError.invalid("Unsupported GTA manifest") }
        var names = Set<String>(), indices = Set<UInt32>(), messages = Set<Int64>()
        for f in m.files {
            let pieces = f.path.split(separator: "/", omittingEmptySubsequences: false)
            guard !f.path.isEmpty, f.path.utf8.count <= 1024, !f.path.contains("\\"), !f.path.contains(":"),
                  !f.path.unicodeScalars.contains(where: { $0.value < 32 || $0.value == 127 }),
                  pieces.allSatisfy({ !$0.isEmpty && $0 != "." && $0 != ".." }),
                  names.insert(f.path.lowercased()).inserted, indices.insert(f.index).inserted,
                  f.size >= 0, f.size <= 8 * 1_073_741_824, f.parts.count <= 10_000 else {
                throw GTAIntakeError.invalid("Invalid or duplicated GTA file path/size/index")
            }
            var end: Int64 = 0
            for p in f.parts {
                guard p.offset == end, p.size > 0, p.size <= 2_000 * 1_048_576,
                      p.size <= f.size - end, p.message > 0,
                      messages.insert(p.message).inserted, messages.count <= 10_000 else {
                    throw GTAIntakeError.invalid("Invalid, incomplete or overlapping GTA parts")
                }
                end += p.size
            }
            guard end == f.size else { throw GTAIntakeError.invalid("Incomplete GTA upload: \(f.path)") }
        }
        return m
    }
}

/// A small source range, not a whole multi-gigabyte archive download. Offsets
/// refer to the logical game file; slices resolve them to its Telegram parts.
struct GTAReadRange: Codable {
    let id: String
    let path: String
    let offset: Int64
    let length: Int64

    struct Slice {
        let part: GTAStoredManifest.Part
        let offset: Int64
        let length: Int64
    }

    static func validate(_ ranges: [GTAReadRange], manifest: GTAStoredManifest) throws {
        guard !ranges.isEmpty, ranges.count <= 128 else { throw GTAIntakeError.invalid("Range request count exceeds bound") }
        var ids = Set<String>(), total: Int64 = 0
        for r in ranges {
            guard !r.id.isEmpty, r.id.utf8.count <= 64,
                  r.id.utf8.allSatisfy({ (48...57).contains($0) || (65...90).contains($0) || (97...122).contains($0) || $0 == 45 || $0 == 95 }),
                  ids.insert(r.id).inserted,
                  let file = manifest.files.first(where: { $0.path == r.path }),
                  r.offset >= 0, r.offset <= file.size, r.length > 0,
                  r.length <= 8 * 1_048_576, r.length <= file.size - r.offset else {
                throw GTAIntakeError.invalid("Invalid, unknown or oversized GTA source range")
            }
            total += r.length
            guard total <= 32 * 1_048_576 else { throw GTAIntakeError.invalid("Range request exceeds 32 MiB") }
        }
    }

    func slices(in file: GTAStoredManifest.File) throws -> [Slice] {
        guard file.path == path, offset >= 0, offset <= file.size, length > 0,
              length <= 8 * 1_048_576, length <= file.size - offset else {
            throw GTAIntakeError.invalid("Range does not belong to file")
        }
        let end = offset + length
        let result = file.parts.compactMap { part -> Slice? in
            let low = max(offset, part.offset), high = min(end, part.offset + part.size)
            return high > low ? Slice(part: part, offset: low - part.offset, length: high - low) : nil
        }
        guard result.reduce(Int64(0), { $0 + $1.length }) == length else { throw GTAIntakeError.invalid("Range has missing source parts") }
        return result
    }
}

enum GTAIntakeValidation {
    static func integer(_ value: Any?) throws -> Int64 {
        if let n = value as? NSNumber, CFGetTypeID(n) != CFBooleanGetTypeID(),
           !["f", "d"].contains(String(cString: n.objCType)), let v = Int64(n.stringValue) { return v }
        if let s = value as? String, let v = Int64(s), String(v) == s { return v }
        throw GTAIntakeError.invalid("Expected an integer Telegram field")
    }

    static func documents(_ reply: [String: Any], parts: [GTAStoredManifest.Part], chat: Int64) throws -> [Int64: [String: Any]] {
        guard !parts.isEmpty, parts.count <= 100, Set(parts.map { $0.message }).count == parts.count,
              parts.allSatisfy({ $0.message > 0 && $0.size > 0 }),
              reply["@type"] as? String == "messages", let list = reply["messages"] as? [Any], list.count == parts.count else {
            throw GTAIntakeError.invalid("Telegram did not resolve the selected message set")
        }
        let expected = Dictionary(uniqueKeysWithValues: parts.map { ($0.message, $0.size) })
        var result: [Int64: [String: Any]] = [:]
        for value in list {
            guard let message = value as? [String: Any],
                  try integer(message["chat_id"]) == chat,
                  let content = message["content"] as? [String: Any], content["@type"] as? String == "messageDocument",
                  let document = content["document"] as? [String: Any], let file = document["document"] as? [String: Any] else {
                throw GTAIntakeError.invalid("A GTA message is missing or is not the owner's document")
            }
            let id = try integer(message["id"])
            guard let bytes = expected[id], result[id] == nil, try integer(file["size"]) == bytes,
                  try integer(file["id"]) > 0 else { throw GTAIntakeError.invalid("GTA document identity or size changed") }
            result[id] = file
        }
        return result
    }

    /// Only call after TDLib confirms the requested contiguous downloaded prefix.
    /// Sparse file length and aggregate download counters are not availability.
    static func readRange(from source: URL, offset: Int64, length: Int64) throws -> Data {
        guard offset >= 0, length > 0, length <= 8 * 1_048_576,
              offset <= Int64.max - length,
              try source.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile == true,
              try source.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else {
            throw GTAIntakeError.invalid("Invalid GTA local source range")
        }
        let file = try FileHandle(forReadingFrom: source)
        defer { try? file.close() }
        try file.seek(toOffset: UInt64(offset))
        var result = Data()
        while result.count < Int(length) {
            guard let block = try file.read(upToCount: min(65_536, Int(length) - result.count)), !block.isEmpty else {
                throw GTAIntakeError.invalid("Short GTA local source range")
            }
            result.append(block)
        }
        return result
    }

    /// A completed TDLib download can move from a temporary path between
    /// getFile and opening it. Only retry a missing-file error, only once, and
    /// only after the caller revalidates the file identity and available range.
    /// If the path did not move, the caller can repair the missing cache entry.
    /// Every other read error remains an explicit failure.
    static func readRangeFollowingMove(from source: URL, offset: Int64, length: Int64,
                                       refresh: () async throws -> URL,
                                       repairMissing: () async throws -> URL) async throws -> Data {
        do {
            return try await Task.detached(priority: .utility) {
                try readRange(from: source, offset: offset, length: length)
            }.value
        } catch {
            let ns = error as NSError
            guard (ns.domain == NSCocoaErrorDomain && ns.code == NSFileReadNoSuchFileError) ||
                  (ns.domain == NSPOSIXErrorDomain && ns.code == 2) else { throw error }
            var replacement = try await refresh()
            if replacement == source { replacement = try await repairMissing() }
            return try await Task.detached(priority: .utility) {
                try readRange(from: replacement, offset: offset, length: length)
            }.value
        }
    }

    /// Copy to a new destination, count every byte, and hash while streaming.
    /// Expected hashes bind the two selected archives to the earlier own-account recovery.
    static func copyArchive(from source: URL, to destination: URL, bytes: Int64, expectedSHA256: String) throws -> String {
        guard bytes > 0, bytes <= 64 * 1_048_576, expectedSHA256.count == 64,
              !FileManager.default.fileExists(atPath: destination.path),
              try source.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey]).isRegularFile == true,
              try source.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else {
            throw GTAIntakeError.invalid("Invalid GTA recovery source, destination or bound")
        }
        let temporary = destination.deletingLastPathComponent().appendingPathComponent(".\(UUID().uuidString).partial")
        defer { try? FileManager.default.removeItem(at: temporary) }
        guard FileManager.default.createFile(atPath: temporary.path, contents: nil) else { throw GTAIntakeError.invalid("Cannot create recovery file") }
        let input = try FileHandle(forReadingFrom: source), output = try FileHandle(forWritingTo: temporary)
        defer { try? input.close(); try? output.close() }
        var count: Int64 = 0, hash = SHA256()
        while let d = try input.read(upToCount: 65_536), !d.isEmpty {
            guard Int64(d.count) <= bytes - count else { throw GTAIntakeError.invalid("Recovered GTA archive is oversized") }
            count += Int64(d.count); hash.update(data: d); try output.write(contentsOf: d)
        }
        let digest = hash.finalize().map { String(format: "%02x", $0) }.joined()
        guard count == bytes, digest == expectedSHA256 else { throw GTAIntakeError.invalid("Recovered GTA archive differs from the bound source") }
        try output.synchronize(); try output.close()
        try FileManager.default.moveItem(at: temporary, to: destination)
        return digest
    }
}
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
        points = p; yaws = y
    }
    /// The nearest route point to p, searched around a previous answer.
    func nearest(_ p: SIMD2<Float>, near hint: Int) -> Int {
        let lo = max(0, hint - 60), hi = min(points.count - 1, hint + 60); var best = hint; var bd = Float.greatestFiniteMagnitude
        for i in lo...hi { let q = SIMD2(points[i].x, points[i].y); let d = simd_length_squared(q - p); if d < bd { bd = d; best = i } }
        return best
    }
}

/// The car: a planar model on two axles. Load moves fore and aft and from side to side; a tyre grips best at a slip angle of
/// a few degrees and a little less beyond it, less for each newton as it carries more, less in the wet and on gravel; the rear
/// wheels drive through a limited-slip differential; the brakes are split front to rear with anti-lock; traction control and
/// stability control hold the tyres at their limit; aero drag and downforce (a GT3 car: 1320 kg, about 410 kW).
/// Metres, seconds, radians. (Checked against a line-for-line copy in Python, Experiments/SaltlineBake/carsim; the numbers of
/// 23 December are in Docs/SALTLINE-CAR.md: dry, 0-100 km/h in 3.4 s, 100-0 in 27 m, 1.2 to 1.3 g with an arrow held; of 400
/// drives with random arrows and pedals at 30 to 250 km/h, dry, damp and wet, on asphalt and gravel, none spins.)
final class DriveCar {
    var pos = SIMD2<Float>(0, 0); var z: Float = 0; var yaw: Float = 0
    var u: Float = 0, v: Float = 0, r: Float = 0             // forward and leftward speed (body frame), yaw rate
    var steer: Float = 0, ax: Float = 0, ay: Float = 0, pitch: Float = 0, roll: Float = 0, hit: Float = 0, spin: Float = 0
    var throttle: Float = 0, brake: Float = 0, slide: Float = 0
    let m: Float = 1320, iz: Float = 2100, a: Float = 1.30, b: Float = 1.38, h: Float = 0.44, g: Float = 9.81, track: Float = 1.85
    // (23 December: the tyres of a GT3 road car on a dry road, 1.5; they answer the wheel sooner; bigger brakes. In the copy in
    //  Python (Experiments/SaltlineBake/carsim): 0-100 km/h 4.2 -> 3.4 s, 100-0 in 32 -> 27 m, a held arrow 0.94 -> 1.24 g at 100 km/h.)
    let muDry: Float = 1.5, cf: Float = 150_000, cr: Float = 177_000, brakeMax: Float = 24_000
    let cdA: Float = 0.55, clA: Float = 1.9, rollF: Float = 0.62
    /// Set by the game: how wet the road is (0 to 1), the grip of what the wheels stand on (1 on asphalt), the drag of wheels in
    /// gravel (N) and the turning force of gravel under one side only (N m, + turns left).
    var wet: Float = 0.85, surface: Float = 1, dragExtra: Float = 0, pull: Float = 0
    /// 1: the help a thumb on a screen needs (the wheel follows a slide, stability control); 0: none (-no-assist).
    var assist: Float = LaunchArgs.all.contains("-no-assist") ? 0 : 1
    var speedKmh: Float { abs(u) * 3.6 }
    // The drivetrain: six gears and a final drive, a flat-topped torque curve (570 N m, about 410 kW at 7500 rpm), a paddle
    // gearbox that changes up at 7700 rpm and down as the revs fall (sooner under braking, the revs matched with a blip).
    static let ratios: [Float] = [3.15, 2.25, 1.72, 1.36, 1.12, 0.94]; static let finalDrive: Float = 3.65
    var wheelR: Float = 0.345
    private(set) var gearNow = 1; private(set) var rpm: Float = 900; private(set) var shiftT: Float = 0
    private var absT: Float = 0, blipT: Float = 0
    /// Each wheel's own speed (rad/s; front left, front right, rear left, rear right) and the angle it is drawn at.
    var wheelW = [Float](repeating: 0, count: 4); var wheelAngle = [Float](repeating: 0, count: 4)
    /// The electronics at work this step: anti-lock, traction control, stability control.
    private(set) var absOn = false, tcOn = false, escOn = false
    /// How hot the brake discs are, front (x) and rear (y): 0 cold; from about 0.45 they glow.
    private(set) var brakeHeat = SIMD2<Float>(0, 0)
    private(set) var wheelSlip: Float = 0
    /// The engine's torque at this moment (N m): it twists the body on its springs as it is given (a rev rocks a standing car).
    private(set) var engineTorque: Float = 0
    var gear: Int { u < -0.3 ? -1 : (abs(u) < 0.5 && throttle < 0.05 ? 0 : gearNow) }

    /// What an axle's two tyres can hold together: the outer one carries `shift` more, the inner one as much less, and a tyre
    /// gives less for each newton the more it carries.
    private func axleGrip(_ fz: Float, _ shift: Float, _ mu0: Float, _ rest: Float) -> Float {
        let half: Float = fz * 0.5; let d: Float = min(shift, half * 0.95)
        let outer: Float = half + d, inner: Float = half - d; let ref: Float = max(rest * 0.5, 1)
        let mo: Float = mu0 * max(0.7, min(1.12, 1 - 0.14 * (outer / ref - 1)))
        let mi: Float = mu0 * max(0.7, min(1.12, 1 - 0.14 * (inner / ref - 1)))
        return mo * outer + mi * inner
    }
    /// A tyre's side force against its slip (both scaled to 1): rising to a peak, a tenth less far beyond it.
    private func tyre(_ x: Float) -> Float {
        let t: Float = max(0, min(1, (abs(x) - 1.6) / 2.6)); let fall: Float = 1 - 0.1 * t * t * (3 - 2 * t)
        return tanh(x) * fall
    }

    /// How far the front wheels turn at full steering at this speed (radians): full lock at a walk, falling quickly with speed.
    /// (23 December, tried in a line-for-line copy of this model, Experiments/SaltlineBake/carsim: with 0.52 / (1 + u / 16) and
    /// an arrow that reached full lock in a third of a second, a quarter-second tap turned the car 9 to 14 degrees at any speed
    /// and a left-right pair of taps put it 3.5 to 11 m sideways with the nose still 3 to 16 degrees off: into the rail. That
    /// was the "spinning oddly". Now the same taps turn it 3 to 5 degrees and change lane cleanly; held for a second the car
    /// still corners at the tyres' limit, 0.92 to 1.0 g.)
    /// (With the grippier tyres of 23 December the lock falls a little sooner, 10 m/s in place of 12, so a tap still turns the car 3 to 5 degrees.)
    func lock(at au: Float) -> Float { return 0.5 / (1 + pow(au / 10, 1.2)) }

    func step(_ dt: Float, throttleIn: Float, brakeIn: Float, steerIn: Float) {
        throttle = throttleIn; brake = brakeIn
        let L: Float = a + b; let sg: Float = u >= 0 ? 1 : -1; let au: Float = abs(u)
        // Steering: less lock with speed; never far past the angle at which the front tyres grip best (more only scrubs);
        // and when the tail steps out and the driver is not holding full lock, the wheel turns into the slide as a wheel let go does.
        let maxSteer: Float = lock(at: au); let sIn: Float = max(-1, min(1, steerIn)); var target: Float = sIn * maxSteer
        let flow: Float = atan2(v + a * r, max(au, 3))
        let beta: Float = abs(atan2(v, max(au, 3))); var w: Float = max(0, min(1, (beta - 0.05) / 0.09)); w = w * w * (3 - 2 * w)
        if u > 6 {
            let into: Float = max(-0.42, min(0.42, flow))
            target += (1 - abs(sIn)) * w * into * assist
            let lim: Float = 0.10 + 0.10 * (1 - assist)             // (the front tyres held near the angle at which they grip best: 0.16 let them scrub well past it)
            target = max(flow - lim, min(flow + lim, target))
        }
        let rate: Float = 2.4 + 2.6 * w
        steer += max(-rate * dt, min(rate * dt, target - steer))
        // the load on each axle (weight, downforce, what braking and power move between them) and what its tyres can hold
        let down: Float = 0.5 * 1.225 * clA * u * u; let dFz: Float = m * ax * h / L
        let restF: Float = m * g * b / L, restR: Float = m * g * a / L
        let fzf: Float = max(600, restF + down * 0.45 - dFz), fzr: Float = max(600, restR + down * 0.55 + dFz)
        let side: Float = m * abs(ay) * h / track; let mu0: Float = muDry * (1 - 0.22 * wet) * surface
        let capF: Float = axleGrip(fzf, side * rollF, mu0, restF), capR: Float = axleGrip(fzr, side * (1 - rollF), mu0, restR)
        let latF: Float = min(abs(ay) * m * b / L, 0.9 * capF), latR: Float = min(abs(ay) * m * a / L, 0.9 * capR)
        var drive: Float = 0, brakeFront: Float = 0, brakeRear: Float = 0
        absOn = false; tcOn = false
        blipT = max(0, blipT - dt)
        if brakeIn > 0.1 && u < 0.8 && throttleIn < 0.1 {            // held brake at a standstill: reverse
            drive = u > -8 ? -4_500 * brakeIn : 0; wheelSlip = 0; gearNow = 1; rpm += (1800 - rpm) * min(1, dt * 6); engineTorque = 0
        } else {
            let wheelRpm: Float = au / wheelR * 9.5493
            shiftT = max(0, shiftT - dt)
            if shiftT == 0 {
                let fd: Float = DriveCar.finalDrive
                let up: Float = wheelRpm * DriveCar.ratios[gearNow - 1] * fd                       // the revs in this gear,
                let dn: Float = gearNow > 1 ? wheelRpm * DriveCar.ratios[gearNow - 2] * fd : 0      // in the one below,
                let nx: Float = gearNow < 6 ? wheelRpm * DriveCar.ratios[gearNow] * fd : 0          // and in the one above
                let dnAt: Float = brakeIn > 0.1 ? 6200 : 4300
                if gearNow < 6, up > 7700 { gearNow += 1; shiftT = 0.09 }
                else if gearNow > 1, dn < dnAt { gearNow -= 1; shiftT = 0.07; blipT = 0.16 }
                else if gearNow < 6, throttleIn < 0.4, brakeIn < 0.1, up > 5200, nx > 3000 { gearNow += 1; shiftT = 0.09 }     // cruising: a higher gear
                else if gearNow > 1, throttleIn > 0.85, dn < 6800 { gearNow -= 1; shiftT = 0.07; blipT = 0.16 }             // foot down: kick-down
            }
            let ratio: Float = DriveCar.ratios[gearNow - 1] * DriveCar.finalDrive
            let slipRpm: Float = 900 + 2600 * throttleIn * max(0, 1 - au / 9)          // pulling away, the clutch slips
            let rpmWant: Float = max(slipRpm, wheelRpm * ratio)
            let chase: Float = blipT > 0 ? 30 : 14                                      // (a down-change blips the revs up to meet the lower gear)
            rpm += (rpmWant - rpm) * min(1, dt * chase)
            let xr: Float = (rpm - 5900) / 5900; let torque: Float = rpm > 8200 ? 0 : 570 * max(0.4, 1 - 0.55 * xr * xr)
            let cut: Float = shiftT > 0 ? 0.1 : 1
            let asked: Float = throttleIn * torque * ratio * 0.9 / wheelR * cut
            engineTorque = throttleIn * torque * cut
            // traction control: no more drive than the rear tyres have left after cornering
            let roomSq: Float = max(capR * capR - latR * latR, 0.12 * capR * capR)
            let grip: Float = 0.97 * roomSq.squareRoot()
            wheelSlip = max(0, asked / max(grip, 1) - 1); tcOn = asked > grip; drive = min(asked, grip)
            // anti-lock: each axle brakes with what its tyres have left after cornering (62 % of the effort at the front)
            let limFsq: Float = max(capF * capF - latF * latF, 0.2 * capF * capF), limRsq: Float = max(capR * capR - latR * latR, 0.2 * capR * capR)
            let limF: Float = 0.96 * limFsq.squareRoot(), limR: Float = 0.9 * limRsq.squareRoot()
            var eng: Float = 0
            if u > 1 {                                                   // engine braking, easing in as the throttle closes, less in a corner
                let closed: Float = max(0, 1 - throttleIn / 0.15); let inCorner: Float = 1 - 0.8 * min(1, abs(ay) / 8)
                let engBrake: Float = (25 + 0.011 * rpm) * ratio / wheelR * closed * inCorner
                eng = min(engBrake, limR)
            }
            drive -= eng
            let dirB: Float = sg * min(1, au / 0.4)
            // (in a bend the rear brakes do less, as a car's brake-force distribution does: braking hard in a 150 km/h bend the tail
            //  stepped out 8 degrees with the new tyres, 2.6 with this)
            let ebd: Float = 1 - 0.6 * min(1, abs(ay) / 8)
            let askF: Float = brakeIn * brakeMax * 0.62, askR: Float = brakeIn * brakeMax * 0.38 * ebd; let roomR: Float = max(0, limR * ebd - eng)
            absOn = (askF > limF || askR > roomR) && au > 2
            brakeFront = min(askF, limF) * dirB; brakeRear = min(askR, roomR) * dirB
        }
        let brakeF: Float = brakeFront + brakeRear
        let rolling: Float = (190 + dragExtra) * sg * min(1, au / 0.3); let dragF: Float = 0.5 * 1.225 * cdA * u * au
        var fx: Float = drive - brakeF - dragF - rolling
        let denom: Float = max(au, 2.5)
        let af: Float = atan2(v + a * r, denom) - steer * sg; let ar: Float = atan2(v - b * r, denom)
        // a tyre driving or braking has less left for the side (the friction circle)
        let rearX: Float = drive - brakeRear, frontX: Float = -brakeFront
        let fyfRoom: Float = max(capF * capF - frontX * frontX, 0), fyrRoom: Float = max(capR * capR - rearX * rearX, 0)
        let fyfMax: Float = max(fyfRoom.squareRoot(), 0.28 * capF), fyrMax: Float = max(fyrRoom.squareRoot(), 0.28 * capR)
        let fyf: Float = -fyfMax * tyre(cf * af / fyfMax), fyr: Float = -fyrMax * tyre(cr * ar / fyrMax)
        // the differential resists its two wheels turning at different speeds (more under power): a steadying turn
        let dw: Float = r * track / wheelR; let lockM: Float = (260 + 0.22 * abs(rearX)) * tanh(dw / 1.2)
        var mz: Float = -lockM * track * 0.5 + pull
        // stability control: when the rear axle slips well past its grip, the outer front wheel is braked (a turn against the
        // slide, and speed off); none below 30 km/h
        let past: Float = max(0, min(1, (abs(ar) - 0.05) / 0.06)); let fastEnough: Float = max(0, min(1, (au - 8) / 6))
        let e: Float = past * fastEnough * assist; let escF: Float = e * 0.6 * capF
        let against: Float = ar > 0 ? 1 : -1
        mz += against * escF * track * 0.5; fx -= escF * sg; escOn = e > 0.05
        let cs: Float = cos(steer), ss: Float = sin(steer)
        let du: Float = (fx - fyf * ss) / m + v * r
        let dv: Float = (fyf * cs + fyr) / m - u * r
        let dr: Float = (a * fyf * cs - b * fyr + mz) / iz
        u += du * dt; v += dv * dt; r += dr * dt
        if abs(u) < 4 {                                              // slow: the car follows its wheels (no slip maths near zero speed)
            let k: Float = 1 - abs(u) / 4; r = r * (1 - k) + (u * tan(steer) / L) * k; v *= (1 - k * min(1, 10 * dt))
        }
        if abs(u) < 0.25 && throttleIn < 0.05 && brakeIn < 0.05 { u *= max(0, 1 - 3 * dt) }
        ax = ax + ((fx / m) - ax) * min(1, dt * 8); ay = ay + ((dv + u * r) - ay) * min(1, dt * 8)
        let bodySlip: Float = abs(atan2(v, max(abs(u), 1))) * 4; let spinUp: Float = max(0, abs(rearX) / max(capR, 1) - 0.9) * 2
        slide = min(1, bodySlip + spinUp)
        let c: Float = cos(yaw), s: Float = sin(yaw); let vx: Float = c * u - s * v, vy: Float = s * u + c * v
        pos += SIMD2<Float>(vx, vy) * dt; yaw += r * dt
        spin += u / wheelR * dt; if spin > 1000 || spin < -1000 { spin = spin.truncatingRemainder(dividingBy: 2 * .pi) }
        // Each wheel's own speed: the inner wheels of a corner turn slower than the outer; braking at the tyres' limit, the
        // anti-lock lets the wheels slow, lets go, and bites again; with more throttle than the rear tyres carry (a standing
        // start), the rear wheels run ahead of the road before the electronics catch them.
        absT += dt; if absT > 400 { absT -= 400 }
        let half: Float = r * track * 0.5
        let rollL: Float = (u - half) / wheelR, rollR: Float = (u + half) / wheelR
        let ask: Float = abs(brakeF) / max(capF + capR, 1)
        let lock: Float = absOn ? 0.10 + 0.07 * sin(absT * 75) : 0.05 * ask
        let lockR: Float = absOn ? 0.10 + 0.07 * sin(absT * 75 + 1.9) : 0.05 * ask        // (each wheel's valve works on its own: the two sides are not in step)
        let low: Float = max(0, 1 - au / 14); let spinOver: Float = min(0.6, wheelSlip * 0.5) * (0.25 + 0.75 * low)
        let ahead: Float = u >= -0.5 ? 1 : -1
        let extra: Float = ahead * spinOver * max(abs(u) / wheelR, 14)
        let ease: Float = min(1, dt * 30)
        let wantFL: Float = rollL * (1 - lock), wantFR: Float = rollR * (1 - lockR)
        let wantRL: Float = rollL * (1 - 0.5 * lockR) + extra, wantRR: Float = rollR * (1 - 0.5 * lock) + extra
        wheelW[0] += (wantFL - wheelW[0]) * ease; wheelW[1] += (wantFR - wheelW[1]) * ease
        wheelW[2] += (wantRL - wheelW[2]) * ease; wheelW[3] += (wantRR - wheelW[3]) * ease
        // the brakes' heat: what they turn to heat, less what the air carries off (faster at speed)
        let pF: Float = abs(brakeFront * u) / 1_100_000, pR: Float = abs(brakeRear * u) / 1_100_000; let cool: Float = 0.10 + 0.0035 * au
        let hotF: Float = brakeHeat.x + (pF - cool * brakeHeat.x) * dt, hotR: Float = brakeHeat.y + (pR - cool * brakeHeat.y) * dt
        brakeHeat = SIMD2<Float>(max(0, min(1.4, hotF)), max(0, min(1.4, hotR)))
    }

    // The body on its springs. The sprung mass (1180 kg of the 1320) heaves, pitches and rolls on four corners: at each a
    // spring and a damper (the spring's rate taken together with the tyre's, 280 N/mm, which stands under it), an anti-roll
    // bar across the front, a rubber stop 45 mm into the travel. What moves it: the road under each wheel, the car's own
    // acceleration (it dives under the brakes, squats under power, leans out of a corner) and the wing pressing it down.
    // Checked in the Python copy: 1.56 degrees of roll for each g (the outer front tyre 6 mm flatter), 0.99 degrees of dive
    // at 1 g of braking (the nose 24 mm down, the tail 22 mm up), 34 mm lower at 250 km/h, 1.6 Hz with a 17 % overshoot,
    // the same at 30 frames a second as at 120.
    let ms: Float = 1180, ixx: Float = 420, iyy: Float = 1650, kF: Float = 38_800, kR: Float = 43_900, dF: Float = 3_300, dR: Float = 3_450
    let arbF: Float = 45_000, kTyre: Float = 280_000
    /// The body against the chassis plane (the plane through the four wheels): up (m), nose up (rad), left side up (rad).
    var heave: Float = 0, heaveV: Float = 0, pitchB: Float = 0, pitchV: Float = 0, rollB: Float = 0, rollV: Float = 0
    /// Each corner (front left, front right, rear left, rear right): how far its spring is pushed in (m), the load on its
    /// tyre (N), and how much flatter than at rest that tyre stands (m).
    private(set) var travel = [Float](repeating: 0, count: 4), load = [Float](repeating: 3200, count: 4), squash = [Float](repeating: 0, count: 4)
    func settle() { heave = 0; heaveV = 0; pitchB = 0; pitchV = 0; rollB = 0; rollV = 0; for i in 0..<4 { travel[i] = 0; squash[i] = 0 } }
    /// The body for `dt` seconds. `road`: the road under each wheel, above (+) or below the chassis plane (m). (Stepped no
    /// coarser than a hundredth of a second: a frame that took a quarter of a second must not throw the body about.)
    func suspension(_ dt: Float, road: [Float]) {
        guard road.count == 4, dt > 0 else { return }
        let n = max(1, min(40, Int((dt / 0.01).rounded(.up)))); let h: Float = dt / Float(n)
        for _ in 0..<n { suspensionStep(h, road: road) }
    }
    private func suspensionStep(_ dt: Float, road: [Float]) {
        let hw: Float = track * 0.5, L: Float = a + b
        let down: Float = 0.5 * 1.225 * clA * u * u
        var fz: Float = -down
        var my: Float = down * (0.55 * b - 0.45 * a) + ms * ax * h
        var mx: Float = ms * ay * h + engineTorque * 0.9
        let tilt: Float = (road[0] - road[1]) / track; let bar: Float = arbF * (rollB - tilt); mx -= bar
        let restF: Float = m * g * b / L * 0.5, restR: Float = m * g * a / L * 0.5
        for i in 0..<4 {
            let x: Float = i < 2 ? a : -b, y: Float = i % 2 == 0 ? hw : -hw
            let k: Float = i < 2 ? kF : kR, d: Float = i < 2 ? dF : dR, rest: Float = i < 2 ? restF : restR
            let c: Float = road[i] - (heave + x * pitchB + y * rollB)
            let cv: Float = -(heaveV + x * pitchV + y * rollV)
            var f: Float = k * c + d * cv
            if c > 0.045 { f += 3 * k * (c - 0.045) } else if c < -0.06 { f += 3 * k * (c + 0.06) }
            fz += f; my += x * f; mx += y * f
            let barF: Float = i == 0 ? -bar / track : (i == 1 ? bar / track : 0)
            travel[i] = c; load[i] = max(0, rest + f + barF); squash[i] = max(-0.02, min(0.03, (load[i] - rest) / kTyre))
        }
        heaveV += fz / ms * dt; pitchV += my / iyy * dt; rollV += mx / ixx * dt
        heave = max(-0.09, min(0.09, heave + heaveV * dt)); pitchB = max(-0.07, min(0.07, pitchB + pitchV * dt)); rollB = max(-0.09, min(0.09, rollB + rollV * dt))
        if !(heave.isFinite && pitchB.isFinite && rollB.isFinite && heaveV.isFinite && pitchV.isFinite && rollV.isFinite) { settle() }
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
    struct BI { float4 pos; float4 rot; float4 look; };          // pos: inches + scale; rot: yaw, roll, pitch, flap; look: kind (0 gull, 1 crow), fold, hand flap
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

    private func pipe(_ name: String, _ format: MTLPixelFormat, blend: Bool = false, vertexLayout: Bool = false, additive: Bool = false, alpha: Bool = false, shadowStage: Int = 0) throws -> MTLRenderPipelineState {
        let key = "\(name)-\(format.rawValue)"; if let p = pipes[key] { return p }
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
        let p = try device.makeRenderPipelineState(descriptor: d); pipes[key] = p; return p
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

    struct BI { var pos: SIMD4<Float>; var rot: SIMD4<Float>; var look: SIMD4<Float> }
    struct BU { var vp: simd_float4x4; var eye: SIMD4<Float>; var sun: SIMD4<Float>; var sunIrr: SIMD4<Float>; var sky: SIMD4<Float> }
    func encodeBirds(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, birds: [BI], sunTravels: SIMD3<Float>, sunIrradiance: SIMD3<Float>, sky: SIMD3<Float>, exposure: Float, format: MTLPixelFormat) {
        guard !birds.isEmpty, let p = try? pipe("bird", format) else { return }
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
    private var running = false, level: Float = 0, sharpness: Float = 0, quietFor: Float = 0, sinceSent: Float = 1, absClock: Float = 0, lastGear = 1, lastHit: Float = 0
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
        sinceSent += dt
        if level < 0.02 {
            quietFor += dt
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
    /// What the hands feel through the phone (none in the self-driving test).
    let haptics: DriveHaptics?
    /// Other cars on the road (-no-traffic leaves the road empty).
    let traffic: DriveTraffic
    /// The sprint: the clock starts with the car's first metre and stops one kilometre on (or near the road's end, if it is shorter);
    /// then the car is put back at the start. The best time is kept on the phone.
    private(set) var timing = false, lapClock: Double = 0, lastTime: Double? = nil, best: Double? = nil
    private var finishedFor: Double = -1; private var finishIndex = 0; private let bestKey: String
    private var standing: Float = 0
    /// How far along the sprint the car is (0 to 1) and the metres left to its line.
    var sprintProgress: (Float, Float) {
        let start = startPoint(); let total = Float(max(1, finishIndex - start)); let done = Float(routeIndex - start)
        return (max(0, min(1, done / total)), max(0, total - done))
    }
    /// The views the camera button steps through: behind the car, further back and higher, low and close, and from the nose (no car in the picture).
    /// DASH: a camera inside the car, behind the screen, as a dash camera sees the road (the glass is not drawn from inside).
    static let cameraNames = ["CHASE", "FAR", "LOW", "NOSE", "DASH"]
    var camMode: Int = { if let k = LaunchArgs.all.lastIndex(of: "-cam"), k + 1 < LaunchArgs.all.count, let v = Int(LaunchArgs.all[k + 1]), v >= 0, v < 5 { return v }; return 0 }()
    /// How much of a small camera's lens the picture should show (0 none; the dash camera 1): set for the camera pass.
    var lensLook: Float { camMode == 4 ? 1 : (camMode == 3 ? 0.35 : 0) }
    var timerText: String {
        func show(_ t: Double, _ places: Int) -> String { let m = Int(t) / 60; let sec = t - Double(m * 60); return places == 1 ? String(format: "%d:%04.1f", m, sec) : String(format: "%d:%05.2f", m, sec) }
        if timing { return show(lapClock, 1) }
        if let l = lastTime { var out = "FINISH  " + show(l, 2); if let b = best { out += "    BEST  " + show(b, 2) }; return out }
        if let b = best { return "BEST  " + show(b, 2) }
        return ""
    }
    var steerIn: Float = 0, gas = false, brakePedal = false, leftHeld = false, rightHeld = false
    /// The level around the start is still arriving: the car waits (the self-driving test and its clock too).
    var waiting = false
    /// The car was put back at the start (the self-driving test's next lap): it waits there until that part of the level is drawn again.
    var needsGround = false
    private var arrow: Float = 0                                  // the arrows' steering, eased in like a wheel turned by hand
    /// Self-driving test: what each part of the picture costs the GPU (a different part left out every 8 s; probeSummary holds the means).
    weak var probing: SurfaceWorld?
    private(set) var probe = -1; var probeSums: [Int: (ms: Double, n: Int)] = [:]; private var baseSmall: Float?
    /// From 60 s of a self-driving test, each part left out in turn for 1.5 s, round and round (heat drifts out of the comparison).
    static let probeNames = ["everything", "no haze", "no camera pass", "no small plants", "no relief or puddles", "no car mirror", "no car", "no leaves at all",
                             "nothing drawn (sky colour only)", "nothing drawn, no camera pass"]
    var lookYaw: Float = 0, lookPitch: Float = 0, lookIdle: Float = 10, looking = false
    private(set) var routeIndex = 0
    /// The body on its springs is the car's own (DriveCar.suspension, stepped with the physics); these are its names here.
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
    private var camHd: Float = 0, camPos = SIMD3<Float>(0, 0, 0), camLook = SIMD3<Float>(0, 0, 0), camT: Float = 0, kick: Float = 0, started = false
    private var camAx: Float = 0, camAy: Float = 0        // the car's push and side force as the camera feels them: eased, so the far world never twitches
    /// The road's layout across (metres from its centre line): the route runs down the right-hand lane; the asphalt's edge; the rails.
    static let laneOffset: Float = 1.8, asphaltEdge: Float = 4.0, railAt: Float = 5.6
    /// How many of the car's two sides have their wheels on the gravel shoulder (0, 1 or 2), and the road's own lean across (radians).
    private(set) var onGravel: Float = 0; private var roadRoll: Float = 0
    /// What of the ground under the four wheels is not a flat plane (metres): front left and rear right up by this, the other two down.
    private var wheelTwist: Float = 0
    /// How far behind (radians) each wheel's blurred copies trail: 0 while it turns slowly enough to be seen sharp.
    private(set) var wheelBlur = [Float](repeating: 0, count: 4); private var lastGear = 1
    var fov: Float = 52
    var lapStart = CACurrentMediaTime()
    /// Screenshots of what the phone drew (Documents/drive-shot-N.png), a few seconds apart from the start.
    var wantShot = false, shotCount = 0
    let shotTimes: [Double] = [4, 8, 12, 17, 23, 29, 35]             // all within the first lap (a kilometre at 90 km/h takes about 40 s)
    /// Laps the self-driving test has finished.
    private(set) var laps = 0; private var probeClock: Float = 0
    /// -crawl KMH: the self-driving speed (90 by default); 0 parks the car at the start (one scene, perfected frame by frame).
    /// Where the car starts: -start N (a route point), else -start-m METRES along the route; parked, 70 m in, so the road
    /// behind the camera is there too (the route's points are about 1 m apart).
    static let startIndex: Int? = { if let k = LaunchArgs.all.lastIndex(of: "-start"), k + 1 < LaunchArgs.all.count, let v = Int(LaunchArgs.all[k + 1]) { return max(0, v) }; return nil }()
    static let startMetres: Float = { if let k = LaunchArgs.all.lastIndex(of: "-start-m"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]) { return max(0, v) }; return crawlKmh < 0.5 ? 70 : 8 }()
    func startPoint() -> Int {
        if let i = DriveMode.startIndex { return i }
        var d: Float = 0
        for k in 1..<route.points.count { d += simd_length(SIMD2(route.points[k].x - route.points[k - 1].x, route.points[k].y - route.points[k - 1].y)); if d >= DriveMode.startMetres { return k } }
        return 0
    }
    static let crawlKmh: Float = { if let k = LaunchArgs.all.lastIndex(of: "-crawl"), k + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[k + 1]) { return max(0, v) }; return 90 }()

    init(folder: URL, device: MTLDevice, auto: Bool) throws {
        route = try DriveRoute(url: folder.appendingPathComponent("openworld-poses.json")); renderer = try DriveRenderer(device: device, folder: folder); self.auto = auto
        birds = DriveBirds(route: route); marks = DriveMarks(device: device)
        traffic = DriveTraffic(route: route, cars: LaunchArgs.all.contains("-no-traffic") ? 0 : 3)
        bestKey = "saltline-best-\(route.points.count)"; let kept = UserDefaults.standard.double(forKey: bestKey); best = kept > 1 ? kept : nil
        let silent = LaunchArgs.all.contains("-silent") || (auto && !LaunchArgs.all.contains("-loud"))
        sound = silent ? nil : DriveSound()
        haptics = auto ? nil : DriveHaptics()
        car.wheelR = renderer.wheelRadius
        reset(at: startPoint())
    }

    func reset(at i: Int) {
        let k = max(0, min(route.points.count - 2, i)); let p = route.points[k]
        car.pos = SIMD2(p.x, p.y); car.z = p.z - 1.2; car.yaw = route.yaws[k]; car.u = 0; car.v = 0; car.r = 0; car.steer = 0
        routeIndex = k; camHd = car.yaw; started = false; lapStart = CACurrentMediaTime(); marks.lift(); roadRoll = 0; wheelTwist = 0
        car.settle(); dustNow = SIMD4<Float>(0, 0, 0, 0)
        timing = false; lapClock = 0; finishedFor = -1; finishIndex = min(route.points.count - 130, k + 1000)
    }

    /// Ground height (metres) under a point, from the level's own triangles; nil while that tile is not on the GPU yet.
    private func ground(_ s: SurfaceWorld, _ x: Float, _ y: Float, _ zGuess: Float) -> Float? {
        let top = SIMD3<Float>(x, y, zGuess + 3) * inchesPerMetre
        guard let t = s.cast(top, SIMD3(0, 0, -1), maxT: 12 * inchesPerMetre) else { return nil }
        return (top.z - t) / inchesPerMetre
    }

    func freeLook(dx: Float, dy: Float) {
        lookYaw -= dx * 0.0085; lookPitch = max(-0.12, min(1.0, lookPitch + dy * 0.005)); lookIdle = 0
    }

    /// One frame: input, physics (4 sub-steps), the road's edges, the ground, the camera.
    func advance(dt: Float, surface: SurfaceWorld?, camera: inout ViewCamera, pad: GCExtendedGamepad?) {
        let arrowWant: Float = (leftHeld ? 1 : 0) - (rightHeld ? 1 : 0)
        // An arrow is a switch; a steering wheel is turned by hand. The steering eases toward a held arrow (two thirds of the way in
        // 0.4 s, nearly all of it in a second), so a tap is a small correction and a hold is a corner; let go, it runs back to
        // straight in a fifth of a second.
        if abs(arrowWant) > abs(arrow) + 0.0001 && arrowWant * arrow >= 0 { arrow += (arrowWant - arrow) * (1 - exp(-dt / 0.4)) }
        else { arrow += max(-dt * 5, min(dt * 5, arrowWant - arrow)) }
        var steer = max(-1, min(1, steerIn + arrow)), th: Float = gas ? 1 : 0, br: Float = brakePedal ? 1 : 0
        if auto {                                                       // two clean laps (pictures in the first; each lap's mean GPU time), then a part left out every 1.5 s
            if laps >= 2, !waiting { probeClock += dt }
            probe = laps < 2 || waiting ? -1 : (Int(probeClock / 1.5) % DriveMode.probeNames.count)
            if let s = probing {
                if baseSmall == nil { baseSmall = s.smallPlantReach }
                s.skipFoliage = probe == 7; s.featureMask = (probe == 1 ? 1 : 0) | (probe == 4 ? 2 : 0); s.smallPlantReach = probe == 3 ? -1 : (baseSmall ?? .infinity)
            }
            renderer.roadMirror = probe == 5 ? 0 : 0.14 }
        if waiting { lapStart = CACurrentMediaTime() }
        if shotCount < shotTimes.count, !wantShot, !waiting, CACurrentMediaTime() - lapStart > shotTimes[shotCount] { wantShot = true }
        if let p = pad {
            let x = p.leftThumbstick.xAxis.value; if abs(x) > 0.08 { steer = -x }
            th = max(th, p.rightTrigger.value); br = max(br, p.leftTrigger.value)
            let lx = p.rightThumbstick.xAxis.value, ly = p.rightThumbstick.yAxis.value
            if abs(lx) > 0.12 || abs(ly) > 0.12 { freeLook(dx: lx * 900 * dt, dy: -ly * 500 * dt) }
        }
        if auto {                                                       // pure pursuit along the route at a steady 90 km/h
            let ahead = route.points[min(route.points.count - 1, routeIndex + 14)]
            let to = SIMD2(ahead.x, ahead.y) - car.pos; let want = atan2(to.y, to.x); var d = want - car.yaw; d = atan2(sin(d), cos(d))
            // (the wheel angle that carries the car through the point ahead, whatever the steering's range at this speed)
            let lookAhead: Float = max(simd_length(to), 3); let bend: Float = atan(2 * (car.a + car.b) * sin(d) / lookAhead)
            steer = max(-1, min(1, bend * 1.15 / max(car.lock(at: abs(car.u)), 0.01))); let target: Float = DriveMode.crawlKmh / 3.6
            if DriveMode.crawlKmh < 0.5 { th = 0; br = 1; steer = 0 } else {
            th = car.u < target ? min(1, (target - car.u) * 0.4) : 0; br = car.u > target + 3 ? 0.3 : 0 }
            if routeIndex >= route.points.count - 20 { let shots = shotCount; reset(at: startPoint()); shotCount = shots; laps += 1; needsGround = true }
        }
        if waiting { th = 0; br = 1 }
        if !auto {                                                       // the sprint's clock
            let moving = abs(car.u) > 0.5
            if finishedFor >= 0 {                                        // over the line: hard on the brakes, then back to the start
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
        let n = 4; let h = dt / Float(n)
        for _ in 0..<n { car.step(h, throttleIn: th, brakeIn: br, steerIn: steer); car.suspension(h, road: roadUnder) }
        if !(car.u.isFinite && car.v.isFinite && car.r.isFinite && car.pos.x.isFinite && car.pos.y.isFinite && car.yaw.isFinite) { let shots = shotCount; reset(at: routeIndex); shotCount = shots }
        // The road's edges. The route is the middle of the right-hand lane, 1.8 m right of the road's centre line; the asphalt ends
        // 4.0 m from the centre and the guard rails stand 5.6 m from it. (Until 22 December the car was held 4.55 m either side of
        // the route itself: it could pass through the right-hand rail and was stopped short in the left-hand lane.)
        routeIndex = route.nearest(car.pos, near: routeIndex)
        let c = route.points[routeIndex], ry = route.yaws[routeIndex]; let t = SIMD2(cos(ry), sin(ry)), nl = SIMD2(-t.y, t.x)
        let lat = simd_dot(car.pos - SIMD2(c.x, c.y), nl)
        let latC: Float = lat - DriveMode.laneOffset                  // metres left of the road's centre line
        // the room the car's own shape takes toward a rail: half its width going straight, more when it is turned across the road
        var rel: Float = car.yaw - ry; rel = atan2(sin(rel), cos(rel))
        let halfW: Float = renderer.carWidth * 0.5, halfL: Float = renderer.carLength * 0.5
        let reachOut: Float = halfW * abs(cos(rel)) + halfL * abs(sin(rel))
        let limit: Float = max(1.5, DriveMode.railAt - 0.08 - reachOut)
        if abs(latC) > limit {
            let sideSign: Float = latC > 0 ? 1 : -1
            car.pos -= nl * (latC - sideSign * limit)
            // steel on steel: sparks from the corner that touches (the nose if the car points into the rail, else the tail)
            sparkWant = min(1, abs(car.u) / 12); renderer.sparks.x = sideSign; renderer.sparks.y = rel * sideSign > 0 ? 1.3 : -1.3
            let cy: Float = cos(car.yaw), sy: Float = sin(car.yaw); let wx0: Float = cy * car.u - sy * car.v, wy0: Float = sy * car.u + cy * car.v; var vw = SIMD2<Float>(wx0, wy0)
            let vn: Float = simd_dot(vw, nl)
            if vn * sideSign > 0 {
                // going into it: the steel takes the sideways speed (giving a little back), scrubs speed along its length by how
                // hard it was hit, and turns the car along itself
                vw -= nl * vn * 1.2; let k: Float = max(0.55, 1 - abs(vn) * 0.045); vw *= k
                car.u = cy * vw.x + sy * vw.y; car.v = -sy * vw.x + cy * vw.y; car.r *= 0.4; car.hit = max(car.hit, min(1, abs(vn) / 5))
                car.rollV -= sideSign * min(1, abs(vn) / 5) * 0.3          // the wheels are stopped, the body goes on toward the rail and rocks back
                var along: Float = rel; if along > 1.5708 { along -= 3.14159 } else if along < -1.5708 { along += 3.14159 }
                let straighten: Float = min(1, abs(vn) * 0.12 + 0.15); car.yaw -= along * straighten * 0.5
            }
            car.u *= max(0, 1 - 1.6 * dt)                             // and rubbing along it costs speed for as long as it lasts
        }
        // gravel: a wheel past the asphalt's edge grips less and drags; with one side only on it the drag turns the car toward it
        let wheelOut: Float = 0.93
        let onL: Float = latC + wheelOut > DriveMode.asphaltEdge ? 1 : 0, onR: Float = latC - wheelOut < -DriveMode.asphaltEdge ? 1 : 0
        let rolling: Float = min(1, abs(car.u) / 3)
        car.surface = 1 - 0.2 * (onL + onR); car.dragExtra = 650 * (onL + onR) * rolling; car.pull = (onL - onR) * 650 * wheelOut * rolling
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
        // The road under each wheel, for the springs (DriveCar.suspension, stepped with the physics above). What of the ground
        // is not a flat plane; the road's grain (asphalt is never flat: a few millimetres over a car's length, a millimetre
        // over a stride; the shoulder's stones are rough and its ground uneven); and the road's long waves, 6 mm over 15 m,
        // which the wheels follow unseen and the body floats over: at 90 km/h it rises and falls 5 mm and nods a sixth of a
        // degree, at 250 km/h it sits still (tried in the Python copy). The wheels are drawn on the ground and its grain only.
        do {
            let wc = renderer.wheelCentres; let l2 = SIMD2<Float>(-f2.y, f2.x)
            let tw: [Float] = [wheelTwist, -wheelTwist, -wheelTwist, wheelTwist]
            let moving: Float = min(1, abs(car.u) / 15)
            for i in 0..<min(4, wc.count) {
                let p: SIMD2<Float> = car.pos + f2 * wc[i].x + l2 * wc[i].y
                let offRoad: Float = i % 2 == 0 ? onL : onR
                let long: Float = sin(p.x * 0.83 + p.y * 0.31) * sin(p.y * 0.67 - p.x * 0.22)
                let short: Float = sin(p.x * 2.9 + 1.3) * sin(p.y * 3.3 + 0.4)
                var hgt: Float = 0.0025 * long + 0.001 * short
                let w1: Float = sin(p.x * 0.41 + p.y * 0.17) * sin(p.y * 0.37 - p.x * 0.13 + 0.6)
                var wave: Float = 0.006 * w1 + 0.003 * sin(p.x * 1.07 - p.y * 0.52 + 2.1)
                if offRoad > 0 {
                    let stones: Float = sin(p.x * 5.1 + p.y * 2.3) * sin(p.y * 6.7 - p.x * 1.9)
                    hgt += 0.012 * stones + 0.006 * sin(p.x * 13.0 + p.y * 11.0)
                    wave += 0.02 * sin(p.x * 1.7 + p.y * 0.9) * sin(p.y * 1.3 - p.x * 0.6)
                }
                wheelRoad[i] = tw[i] + hgt
                roadUnder[i] = tw[i] + hgt + wave * moving
            }
        }
        // (the nod at a gear change is the springs' own now: the drive is cut for a tenth of a second, the nose drops a third of a
        //  degree and comes back; tried in the Python copy)
        lastGear = car.gearNow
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
            let L: Float = car.a + car.b, half: Float = car.track * 0.5; let tn: Float = tan(car.steer)
            let left: Float = atan(L * tn / max(0.5, L - half * tn)), right: Float = atan(L * tn / max(0.5, L + half * tn))
            let follow: Float = bodyRoll * 0.3
            renderer.wheelSteer = [left, right, 0, 0]
            renderer.wheelLean = [0.03 + follow, -0.03 + follow, 0.022 + follow, -0.022 + follow]      // (1.7 and 1.3 degrees in at the top: at 3 and 2.5 the wheels looked splayed from behind)
            // each wheel stands on its own piece of road, and a loaded tyre stands flatter (the outer ones in a corner, the fronts under braking)
            let sq = car.squash
            renderer.wheelLift = [wheelRoad[0] - sq[0], wheelRoad[1] - sq[1], wheelRoad[2] - sq[2], wheelRoad[3] - sq[3]]
            renderer.discHeat = car.brakeHeat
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
            let locked: Float = car.brake > 0.9 && spNow > 4 ? 0.34 : 0, sliding: Float = max(0, car.slide - 0.45) * 1.6
            let spinning: Float = min(1, car.wheelSlip * 1.2) * max(0, 1 - spNow / 22)
            for i in 0..<4 {
                let c = renderer.wheelCentres[i]; let xy = car.pos + f2 * c.x + left * c.y
                contact.append(SIMD3(xy.x, xy.y, car.z + tan(car.pitch) * c.x))
                let rear = i >= 2; var mostRubber: Float = max(locked, sliding); if rear { mostRubber = max(mostRubber, spinning) }
                let dryness: Float = 1 - 0.45 * wetNow; let rubber: Float = min(0.6, mostRubber) * dryness
                let rolling: Float = min(1, spNow / 6); let water: Float = rear ? wetNow * 0.2 * rolling : 0
                if rubber > water { strength.append(rubber); life.append(50) } else { strength.append(water); life.append(4.5) }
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
            let gather: Float = 0.07 * (onL + onR) + 0.004 * wetNow
            renderer.dirt = min(1, renderer.dirt + dt * rollingNow * gather)
        }
        haptics?.step(dt: dt, speed: spNow, gear: car.gearNow, hit: car.hit, absOn: car.absOn, gravel: onGravel, slide: car.slide, wheelSpin: car.wheelSlip, waiting: waiting)
        if let snd = sound {
            let cut: Float = car.shiftT > 0 ? 0.12 : 1; let load: Float = waiting ? 0 : car.throttle * cut
            let lowSpeed: Float = max(0, 1 - spNow / 22); let spinNoise: Float = min(1, car.wheelSlip) * lowSpeed
            let lockNoise: Float = car.brake > 0.9 && spNow > 4 ? 0.5 : 0
            let gravelNoise: Float = onGravel > 0 && spNow > 3 ? 0.3 : 0          // tyres on the shoulder's stones
            let slideNoise: Float = max(max(car.slide, gravelNoise), max(spinNoise, lockNoise))
            // standing with no foot on a pedal for a quarter of a minute, the engine stops (as a modern car's does) and starts again with the throttle
            if spNow < 0.3, car.throttle < 0.02 { standing += dt } else { standing = 0 }
            snd.set(rpm: car.rpm, load: load, speed: spNow, slide: slideNoise, wet: wetNow, volume: standing > 14 ? 0 : 1)
        }
        birds.step(dt: dt, route: route, car: SIMD3(car.pos.x, car.pos.y, car.z), index: routeIndex) { [weak self] x, y, z in
            guard let self = self, let s = surface else { return nil }; return self.ground(s, x, y, z + 3) }
        // the chase camera: hung on a spring behind the car, led by where the car is going; swipes swing it round the car
        let sp = simd_length(SIMD2(car.u, car.v)); var hd = car.yaw
        if sp > 4 { var dv = atan2(car.v, car.u); dv = atan2(sin(dv), cos(dv)); hd = car.yaw + dv * 0.5
            hd += max(-0.09, min(0.09, car.r * 0.22)) * min(1, sp / 15) }          // and it looks a little into the bend, as a driver does
        var dh = hd - camHd; dh = atan2(sin(dh), cos(dh)); camHd += dh * (1 - exp(-dt * 3.6))
        if !looking { lookIdle += dt
            if lookIdle > 2.2, sp > 3 { let k = 1 - exp(-dt * 1.8); lookYaw = atan2(sin(lookYaw), cos(lookYaw)) * (1 - k); lookPitch *= 1 - k }
        }
        let backs: [Float] = [5.9, 8.4, 4.7, 5.9, 5.9], ups: [Float] = [1.75, 2.6, 1.08, 1.75, 1.75]
        let ease: Float = 1 - exp(-dt * 2.2); camAx += (car.ax - camAx) * ease; camAy += (car.ay - camAy) * ease
        let pull: Float = max(-0.9, min(0.75, camAx * 0.09)); let back: Float = backs[camMode] + pull
        let up: Float = ups[camMode] + max(-0.25, min(0.12, camAx * 0.025))
        let ah: Float = camHd + lookYaw, cp: Float = cos(lookPitch), spi: Float = sin(lookPitch)
        let sideOn: Float = abs(lookYaw) < 0.05 ? 1 : 0; let side: Float = max(-0.6, min(0.6, -camAy * 0.05)) * sideOn
        let ca: Float = cos(ah), sa: Float = sin(ah); let horiz: Float = back * cp
        let wx: Float = car.pos.x - ca * horiz - sa * side, wy: Float = car.pos.y - sa * horiz + ca * side, wz: Float = car.z + up + back * spi
        var want = SIMD3<Float>(wx, wy, wz)
        if let s = surface, let gz = ground(s, want.x, want.y, want.z + 2) { want.z = max(want.z, gz + 0.6) }
        if camPos == .zero || simd_length(camPos - want) > 30 { camPos = want } else { camPos.x = want.x; camPos.y = want.y; camPos.z += (want.z - camPos.z) * (1 - exp(-dt * 3)) }
        let swing: Float = sqrt(lookYaw * lookYaw + lookPitch * lookPitch); let fw: Float = max(0, 1 - swing * 1.5)
        // (the look point leads along the camera's own eased heading: the car's slip angle changes from one physics step to the next)
        let lead: Float = 3.2 * fw; let look = SIMD3<Float>(car.pos.x + cos(camHd) * lead, car.pos.y + sin(camHd) * lead, car.z + 0.75 + 0.25 * fw)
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
        camera.eye = eye * inchesPerMetre; camera.yaw = atan2(d.y, d.x); camera.pitchUp = asin(max(-1, min(1, d.z))); camera.roll = max(-0.03, min(0.03, camAy * 0.0035))
        // a camera on a car shakes a little: faster, more; and the road's bumps come through
        let tt = Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 1000)), sf = min(1, sp / 30)
        kick += ((th) * min(1, sp / 15) - kick) * (1 - exp(-dt * 2))
        fov = 50 + sp * 0.11 + kick * 3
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
    struct Crow { var p = SIMD3<Float>(0, 0, 0); var v = SIMD3<Float>(0, 0, 0); var yaw: Float = 0; var flying = false; var t: Float = 0; var hopT: Float = 1; var hop: Float = 0; var s: Float = 0.68; var ready = false }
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
                c = Crow(p: SIMD3(x, yy, gz), v: .zero, yaw: rnd() * 6.283, flying: false, t: 0, hopT: rnd() * 2, hop: 0, s: 0.62 + rnd() * 0.12, ready: true)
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
                out.append(.init(pos: SIMD4(c.p * k, c.s), rot: SIMD4(c.yaw, 0, climb, flap), look: SIMD4(1, max(0, 1 - c.t * 4), 0.5, 0)))
            } else {
                let lift: Float = c.hop > 0 ? sin(min(1, (0.28 - c.hop) / 0.28) * .pi) * 0.09 : 0
                out.append(.init(pos: SIMD4((c.p + SIMD3(0, 0, 0.13 * c.s + lift)) * k, c.s), rot: SIMD4(c.yaw, 0, 0.35, 0.15), look: SIMD4(1, 1, 0, 0)))
            }
        }
        return out
    }
}


/// Tyre tracks on the road: the two lines a car parts in the water lying on it (they close again in a few seconds), and the
/// darker rubber of a wheel that locked, spun or slid (that stays most of a minute). A ring of short strips; one draw.
final class DriveMarks {
    static let capacity = 1536                                    // strips, two triangles each
    let buffer: MTLBuffer?; private var next = 0; private(set) var laid = 0; private(set) var clock: Float = 0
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
                next = (next + 1) % DriveMarks.capacity; laid = min(DriveMarks.capacity, laid + 1)
            }
            ends[i] = End(l: l, r: r, a: a, born: clock, life: life[i], at: here, on: true)
        }
    }
}

/// The car's sound, made as it plays (no recordings): the flat-six by the orders of its crank, harsher and louder with the
/// throttle, popping on the overrun; the tyres on the wet road, the wind, the squeal of a tyre that slides, the sea beside the
/// road. One small callback on the sound thread; nothing here touches the GPU.
final class DriveSound {
    private let engine = AVAudioEngine()
    /// What the game sets once a frame: 0 revs a minute, 1 load 0-1, 2 speed m/s, 3 slide 0-1, 4 wet 0-1, 5 volume 0-1
    private let want = UnsafeMutablePointer<Float>.allocate(capacity: 8)
    /// The callback's own state (smoothed values, phases, filters)
    private let st = UnsafeMutablePointer<Float>.allocate(capacity: 32)
    private let seed = UnsafeMutablePointer<UInt32>.allocate(capacity: 1)
    private var watchers: [NSObjectProtocol] = []
    init?() {
        want.initialize(repeating: 0, count: 8); st.initialize(repeating: 0, count: 32); seed.initialize(to: 0x2545_F491); want[0] = 900; st[0] = 900
        try? AVAudioSession.sharedInstance().setCategory(.ambient); try? AVAudioSession.sharedInstance().setActive(true)
        let hw = engine.outputNode.outputFormat(forBus: 0).sampleRate; let rate: Double = hw >= 8000 ? hw : 48000
        guard let format = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: rate, channels: 2, interleaved: false) else { return nil }
        let want = self.want, st = self.st, seed = self.seed, sr = Float(rate)
        let node = AVAudioSourceNode(format: format) { _, _, frames, list in
            let b = UnsafeMutableAudioBufferListPointer(list)
            guard b.count >= 2, let l = b[0].mData?.assumingMemoryBound(to: Float.self), let r = b[1].mData?.assumingMemoryBound(to: Float.self) else { return noErr }
            let ease: Float = 1 - exp(-1 / (0.035 * sr)), tau: Float = 2 * .pi
            // this block's filter settings, from where the smoothed values stand
            let load0 = st[1], rpm0 = st[0], speed0 = st[2]
            func pole(_ hz: Float) -> Float { return 1 - exp(-tau * hz / sr) }           // a one-pole low-pass at hz
            let engineHz: Float = 650 + 4300 * load0 + rpm0 * 0.24, windHz: Float = 240 + speed0 * 4
            let kEngine: Float = pole(engineHz), kTyreHi: Float = pole(950), kTyreLo: Float = pole(110), kWind: Float = pole(windHz)
            let kHiss: Float = pole(2600), kSurf: Float = pole(1100), kEx: Float = pole(2400)
            var x = seed.pointee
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
        do { try engine.start() } catch { return nil }
        // a call, a plugged headset, or the app coming back: the sound starts again
        let c = NotificationCenter.default
        watchers.append(c.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main) { [weak self] _ in try? self?.engine.start() })
        watchers.append(c.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) { [weak self] _ in
            guard let self = self, !self.engine.isRunning else { return }; try? AVAudioSession.sharedInstance().setActive(true); try? self.engine.start() })
    }
    deinit { for w in watchers { NotificationCenter.default.removeObserver(w) }; engine.stop(); want.deallocate(); st.deallocate(); seed.deallocate() }
    func set(rpm: Float, load: Float, speed: Float, slide: Float, wet: Float, volume: Float) {
        want[0] = max(600, min(9000, rpm.isFinite ? rpm : 900)); want[1] = max(0, min(1, load)); want[2] = max(0, min(120, speed.isFinite ? speed : 0))
        want[3] = max(0, min(1, slide)); want[4] = max(0, min(1, wet)); want[5] = max(0, min(1, volume))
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
            sound = on && !a.contains("-no-alive-sound"); wind = on && !a.contains("-no-alive-wind"); clouds = on && !a.contains("-no-alive-clouds")
            surf = on && !a.contains("-no-alive-surf"); leaves = on && !a.contains("-no-alive-leaves") }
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
                l.turn = rnd() * 6.28; l.tilt = 0; l.spin = 0; l.size = sand ? 1.4 + rnd() * 1.6 : 0.045 + rnd() * 0.06; l.kind = sand ? 2 : (rnd() < 0.3 ? 1 : 0)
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
        let right = SIMD2<Float>(sin(d.car.yaw), -cos(d.car.yaw)); let pan = simd_dot(seaDirection, right)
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
    private func pipe(_ name: String, _ format: MTLPixelFormat) -> MTLRenderPipelineState? {
        let key = "\(name)-\(format.rawValue)"; if let p = pipes[key] { return p }
        guard let lib = library else { return nil }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: name + "_vert"); d.fragmentFunction = lib.makeFunction(name: name + "_frag")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float; d.rasterSampleCount = RenderSamples.count
        let a = d.colorAttachments[0]!; a.isBlendingEnabled = true; a.sourceRGBBlendFactor = .sourceAlpha; a.destinationRGBBlendFactor = .oneMinusSourceAlpha; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
        do { let p = try device.makeRenderPipelineState(descriptor: d); pipes[key] = p; return p } catch { NSLog("CELLS ALIVE pipeline %@ %@", name, "\(error)"); library = nil; return nil }
    }
    /// Over the level, before the car: the surf (not over the cloud's stored views: theirs is in the picture), then leaves and sand.
    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, index: Int, sunTravels: SIMD3<Float>, sunIrradiance: SIMD3<Float>, sky: SIMD3<Float>, exposure: Float, stored: Bool, format: MTLPixelFormat) {
        guard day, library != nil, let dt = depthTest else { return }
        var u = U(vp: vp, eye: SIMD4<Float>(eye, Alive.clock), sun: SIMD4<Float>(sunIrradiance * max(0.1, -sunTravels.z), exposure), sky: SIMD4<Float>(sky, 1), cloud: uniform, more: SIMD4<Float>(Alive.windTo.x, Alive.windTo.y, 0, 0))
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
            for l in leaves where l.on { list.append(LI(pos: SIMD4<Float>(l.p * inchesPerMetre, l.size * inchesPerMetre), look: SIMD4<Float>(l.turn, l.tilt, l.kind, 0))) }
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
    struct LV { float4 position [[position]]; float2 uv; float kind; float lit; float hue; float gust; };
    vertex LV leaf_vert(uint vid [[vertex_id]], uint iid [[instance_id]], constant AU &u [[buffer(1)]], constant LI *b [[buffer(2)]]) {
        const float2 Q[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        LI l = b[iid]; float2 q = Q[vid]; bool sand = l.look.z > 1.5; float ct = cos(l.look.x), st = sin(l.look.x), cp = sand ? 1.0 : cos(l.look.y), sp = sand ? 0.0 : sin(l.look.y);
        float3 X = float3(ct, st, 0.0), Y = float3(-st * cp, ct * cp, sp), N = cross(X, Y); float2 sz = sand ? float2(1.0, 0.22) : float2(1.0, 0.5);
        float3 w = l.pos.xyz + X * (q.x * sz.x * l.pos.w) + Y * (q.y * sz.y * l.pos.w); LV o; o.uv = q; o.kind = l.look.z; o.lit = (0.35 + 0.65 * abs(N.z)) * al_sun(w.xy / 39.37, u.cloud); o.hue = fract(float(iid) * 0.618); o.gust = l.look.y;
        o.position = u.vp * float4(w, 1.0); return o;
    }
    fragment half4 leaf_frag(LV in [[stage_in]], constant AU &u [[buffer(1)]]) {
        float3 alb; float a;
        if (in.kind > 1.5) {
            float2 p = in.uv; a = (1.0 - p.x * p.x) * (1.0 - p.y * p.y); a *= a * smoothstep(0.45, 0.8, in.gust) * 0.3 * al_noise(p * float2(3.0, 5.0) + in.hue * 40.0 - float2(u.eye.w * 2.0, 0.0)); alb = float3(0.5, 0.43, 0.32);
        } else {
            float half_ = 0.92 * (1.0 - in.uv.x * in.uv.x) * (1.0 - 0.25 * in.uv.x); a = smoothstep(0.0, 0.12, half_ - abs(in.uv.y));
            alb = in.kind > 0.5 ? mix(float3(0.10, 0.16, 0.03), float3(0.2, 0.24, 0.05), in.hue) : mix(float3(0.16, 0.085, 0.035), float3(0.34, 0.22, 0.09), in.hue); alb *= 0.7 + 0.3 * smoothstep(0.0, 0.1, abs(in.uv.y));
        }
        if (a < 0.02) discard_fragment();
        return half4(half3(al_tone(alb * (u.sky.rgb + u.sun.rgb * 0.31831 * in.lit) * u.sun.w)), half(a));
    }
    """
}

// MARK: - The sound of the place

/// The surf, the wind in the palms, birds and insects, the rail and the poles going by, other cars, stones under the tyres: beside
/// the car's own sound (DriveSound), on its own small engine. The same steps, line for line, are in
/// Experiments/SaltlineBake/alive/alive_sound.c, where the mix was measured.
final class AliveSound {
    private let engine = AVAudioEngine(); private let want = UnsafeMutablePointer<Float>.allocate(capacity: 16), st = UnsafeMutablePointer<Float>.allocate(capacity: 128), seed = UnsafeMutablePointer<UInt32>.allocate(capacity: 1)
    private var watchers: [NSObjectProtocol] = []
    init?() {
        want.initialize(repeating: 0, count: 16); st.initialize(repeating: 0, count: 128); seed.initialize(to: 0x1F3D_5B79)
        want[1] = 60; st[1] = 60; want[2] = -1; st[2] = -1; want[9] = 1; st[9] = 1; want[13] = -1; st[60] = 1; st[72] = 3; st[84] = 4; st[20] = 0.3; st[21] = 0.75; st[22] = 0.6; st[23] = 0.6
        try? AVAudioSession.sharedInstance().setCategory(.ambient); try? AVAudioSession.sharedInstance().setActive(true)
        let rate: Double = 24000                          // half the usual rate, half the work: nothing here lives above 12 kHz (the mixer brings it to the phone's own rate)
        guard let format = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: rate, channels: 2, interleaved: false) else { return nil }
        let want = self.want, st = self.st, seed = self.seed, sr = Float(rate)
        let node = AVAudioSourceNode(format: format) { _, _, frames, list in
            let b = UnsafeMutableAudioBufferListPointer(list)
            guard b.count >= 2, let l = b[0].mData?.assumingMemoryBound(to: Float.self), let r = b[1].mData?.assumingMemoryBound(to: Float.self) else { return noErr }
            AliveSound.block(want, st, seed, sr, l, r, Int(frames)); return noErr
        }
        engine.attach(node); engine.connect(node, to: engine.mainMixerNode, format: format)
        do { try engine.start() } catch { return nil }
        let c = NotificationCenter.default
        watchers.append(c.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main) { [weak self] _ in try? self?.engine.start() })
        watchers.append(c.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) { [weak self] _ in
            guard let self = self, !self.engine.isRunning else { return }; try? AVAudioSession.sharedInstance().setActive(true); try? self.engine.start() })
    }
    deinit { for w in watchers { NotificationCenter.default.removeObserver(w) }; engine.stop(); want.deallocate(); st.deallocate(); seed.deallocate() }
    func set(_ v: [Float]) { for k in 0..<min(16, v.count) where v[k].isFinite { want[k] = v[k] } }

    @inline(__always) private static func bits(_ x: inout UInt32) -> UInt32 { x ^= x << 13; x ^= x >> 17; x ^= x << 5; return x }
    @inline(__always) private static func nz(_ x: inout UInt32) -> Float { return Float(Int32(bitPattern: bits(&x))) * (1.0 / 2_147_483_648.0) }
    @inline(__always) private static func uni(_ x: inout UInt32) -> Float { return Float(bits(&x) >> 8) * (1.0 / 16_777_216.0) }

    /// want: 0 speed m/s, 1 metres to the shore, 2 sea pan (-1 left), 3 gust 0-1, 4 forest nearness 0-1, 5 rail gain, 6 rail pan,
    /// 7 other car gain, 8 its pan, 9 its pitch, 10 poles passed (a count), 11 volume, 12 gravel 0-1, 13 pole pan
    static func block(_ want: UnsafeMutablePointer<Float>, _ st: UnsafeMutablePointer<Float>, _ seed: UnsafeMutablePointer<UInt32>, _ sr: Float, _ l: UnsafeMutablePointer<Float>, _ r: UnsafeMutablePointer<Float>, _ n: Int) {
        let tau: Float = 6.2831853; var x: UInt32 = seed.pointee; let one: Float = 1 / sr
        func pole(_ hz: Float) -> Float { return 1 - exp(-tau * hz / sr) }
        let ease: Float = 1 - exp(-1 / (0.03 * sr)); let speed0: Float = st[0], dist: Float = st[1], dt: Float = Float(n) / sr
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
        let near: Float = 1 / (1 + dist / 16), q: Float = 1 - 0.72 * min(1, speed0 / 38)
        let gRoar: Float = 0.9 * roar * near, gCrash: Float = 0.5 * crash * near, gHiss: Float = 0.17 * hiss * near / (1 + dist / 30)
        let kAir: Float = pole(min(sr * 0.4, 14000 / (1 + dist / 25))), kLow: Float = pole(300), kMid: Float = pole(1500), kHi: Float = pole(3600)
        let kRl: Float = pole(6500), kRh: Float = pole(2300), kG: Float = pole(260 + 260 * st[3])
        let kRail: Float = pole(2600), kRailL: Float = pole(420), kPole: Float = pole(900), kStone: Float = pole(1900), kSlow: Float = pole(9)
        // the cicadas swell and die away over a quarter of a minute
        st[24] += dt / 17; if st[24] >= 1 { st[24] -= 1 }; let sw: Float = 0.5 - 0.5 * cos(tau * st[24]); let cic: Float = sw * sw * 0.02 * st[4] * q
        if want[10] != st[25] { st[25] = want[10]; st[26] = 0.0001 }                        // a pole goes by
        let polePan: Float = want[13]
        for i in 0..<n {
            for k in 0..<10 { st[k] += (want[k] - st[k]) * ease }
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
            st[48] += (n2 - st[48]) * kG; st[49] += (n1 - st[49]) * kG
            st[50] += (n1 - st[50]) * kRl; st[51] += (st[50] - st[51]) * kRh; st[52] += (n2 - st[52]) * kRl; st[53] += (st[52] - st[53]) * kRh
            st[54] += (n1 - st[54]) * kSlow; st[55] += (n2 - st[55]) * kSlow
            let gg: Float = g * g, pat: Float = min(1.6, abs(st[54]) * 26), pat2: Float = min(1.6, abs(st[55]) * 26), leafy: Float = 0.012 + 0.085 * gg
            let breathL: Float = st[48] * 0.5 * gg, breathR: Float = st[49] * 0.5 * gg
            let rustL: Float = (st[50] - st[51]) * leafy * (0.4 + pat), rustR: Float = (st[52] - st[53]) * leafy * (0.4 + pat2)
            outL += (breathL + rustL) * q; outR += (breathR + rustR) * q
            // the forest's insects, on its own side
            if cic > 0.0002 {
                st[27] += 4680 * one; if st[27] >= 1 { st[27] -= 1 }; st[28] += 5230 * one; if st[28] >= 1 { st[28] -= 1 }; st[29] += 87 * one; if st[29] >= 1 { st[29] -= 1 }
                let pu: Float = 0.5 + 0.5 * sin(tau * st[29]); let two: Float = sin(tau * st[27]) + 0.7 * sin(tau * st[28]); let c: Float = two * pu * pu * cic; outL += c * sR; outR += c * sL
            }
            // birds: three voices, each a phrase of notes, then a rest. Voices 0 and 1 sing in the forest, 2 is a gull over the water
            for v in 0..<3 {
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
                    let loud: Float = v == 2 ? 0.05 * (0.35 + near) : 0.055 * st[4]; let o: Float = c * e * s[7] * q * loud
                    if v == 2 { outL += o * sL; outR += o * sR } else { outL += o * (sR - s[8] * 0.4); outR += o * (sL + s[8] * 0.4) }
                }
            }
            // the rail beside the car: the car's own rush thrown back, chopped by the posts (one every 4 m)
            st[14] += speed / 4 * one; if st[14] >= 1 { st[14] -= 1 }
            let rush: Float = min(1, speed / 45); st[56] += (n2 - st[56]) * kRail; st[57] += (st[56] - st[57]) * kRailL; let band: Float = st[56] - st[57]
            let chop: Float = 0.55 + 0.45 * cos(tau * st[14]); let rl: Float = band * rush * rush * 0.42 * st[5] * chop
            outL += rl * (0.6 - 0.4 * st[6]); outR += rl * (0.6 + 0.4 * st[6])
            // a power pole goes by: one soft thump of air
            if st[26] > 0 {
                st[26] += one; let t: Float = st[26]; let e: Float = (1 - exp(-t * 60)) * exp(-t * 16); st[58] += (n1 - st[58]) * kPole
                let o: Float = st[58] * e * rush * 1.1; outL += o * (0.6 - 0.4 * polePan); outR += o * (0.6 + 0.4 * polePan); if t > 0.5 { st[26] = 0 }
            }
            // another car: its engine and tyres, higher as it comes and lower as it goes
            if st[7] > 0.0005 {
                st[15] += 92 * st[9] * one; if st[15] >= 1 { st[15] -= 1 }; let ph: Float = tau * st[15]
                var e: Float = 0.5 * sin(ph); e += 0.4 * sin(2 * ph + 0.5); e += 0.3 * sin(3 * ph + 1.1); e += 0.15 * sin(6 * ph)
                let o: Float = (e * 0.35 + band * 1.3) * st[7]; outL += o * (0.6 - 0.4 * st[8]); outR += o * (0.6 + 0.4 * st[8])
            }
            // stones under the tyres: hits, thick with speed, each ringing for a moment in the wheel arch
            if st[12] > 0.01 {
                let ch: Float = min(0.06, (60 + 38 * speed) * one); if abs(n2) > 1 - ch { st[59] = n1 > 0 ? 1 : -1 }; st[59] *= 0.93; st[16] += (st[59] - st[16]) * kStone
                let lv: Float = st[12] * min(1, speed / 14); var o: Float = st[16] * 0.2 * lv; o += st[41] * 0.75 * lv * min(1, speed / 25); outL += o; outR += o
            }
            let vol: Float = st[11]; l[i] = tanh(outL) * vol; r[i] = tanh(outR) * vol
        }
        seed.pointee = x
    }
}
