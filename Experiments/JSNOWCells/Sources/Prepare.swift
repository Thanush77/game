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
