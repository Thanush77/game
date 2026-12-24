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

    /// SALTLINE from the cloud's pictures: the level's light-rays mesh (347 MB unpacked, and as much again on the GPU) is not unpacked, for
    /// a surface-light level never draws it (it was only ever carried along). Set by the app before the level is opened; -keep-level: as before.
    static var skipMesh = false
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
        let bare: Bool = Pack.skipMesh && h["surface"] != nil
        mesh = try bare ? [UInt8](repeating: 0, count: 36) : inflateRaw(blob(m["blob"]), expected: tri * 36); triangles = bare ? 1 : tri; rgba = (h["colour"] as? String) == "rgba"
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
    static var lazy = false; private var summed: Set<String> = []          // summed: the regions whose sum has been checked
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
        // (with lazy: by its length now and by its sum when it is first read: summing 1.3 GB at every start took seconds)
        if RegionStore.lazy {
            for name in infos.keys where ((try? FileManager.default.attributesOfItem(atPath: file(name).path)[.size] as? NSNumber)?.intValue ?? -1) == (infos[name]?.bytes ?? 0) { present.insert(name) }
        } else { for name in infos.keys where verify(name, file(name)) { present.insert(name); summed.insert(name) } }
    }

    func file(_ name: String) -> URL { folder.appendingPathComponent(name + ".jsnr") }
    var bytesHere: Int { lock.lock(); defer { lock.unlock() }; return present.reduce(0) { $0 + (infos[$1]?.bytes ?? 0) } }
    func has(_ name: String) -> Bool { lock.lock(); defer { lock.unlock() }; return present.contains(name) }
    var regionsHere: Int { lock.lock(); defer { lock.unlock() }; return present.count }

    /// The region's bytes, mapped from the cache folder; nil while it has not arrived.
    func data(_ name: String) -> Data? {
        lock.lock(); let unsure: Bool = present.contains(name) && !summed.contains(name); lock.unlock()
        if unsure {
            let good: Bool = verify(name, file(name)); lock.lock()
            if good { summed.insert(name) } else { present.remove(name); rejected += 1; try? FileManager.default.removeItem(at: file(name)) }
            lock.unlock()
        }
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
            if good { self.present.insert(name); self.summed.insert(name); self.fetched += 1; self.fetchedBytes += self.infos[name]?.bytes ?? 0; self.clock += 1; self.lastUse[name] = self.clock } else { self.rejected += 1 }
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
