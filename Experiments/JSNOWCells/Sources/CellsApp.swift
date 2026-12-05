// JSNOW stored-view renderer (shared by the iPhone app and the Mac check tool).
// The phone never renders the game's lighting or textures. It draws the level's plain shape once per frame; each
// pixel takes its colour from the nearest stored view ("cell") that really sees that point (inverse-depth test).
import Foundation
import Metal
import simd
import Compression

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
    struct Cell { let key: SIMD3<Int32>; let pos: SIMD3<Float>; let colour: Range<Int>; let depth: Range<Int> }
    let data: Data; let face: Int; let grid: SIMD3<Float>; let eye: SIMD3<Float>; let cells: [SIMD3<Int32>: Cell]
    /// A level piece that moves while playing (door, lift, button): a run of corners in `moverCorners`, drawn at an offset the rules report.
    /// usualPlace: the kinds that stand where the level file puts them until something happens (doors, buttons); lifts and trains start elsewhere.
    struct Mover { let model: Int; let usualPlace: Bool; let rest: SIMD3<Float>; let first: Int; let count: Int }
    let movers: [Mover]; let moverCorners: [UInt8]; let moverFaces: [UInt8]; let moverTextures: (width: Int, height: Int, texels: [UInt8]); let moverLight: (width: Int, height: Int, values: [UInt8])
    let palette: [UInt8]; let occOrigin: SIMD3<Float>; let occDims: SIMD3<Int32>; let occ: [UInt8]; let mesh: [UInt8]; let triangles: Int; let rgba: Bool; let background: MTLClearColor; let lit: Bool; let colormap: [UInt8]

    init(url: URL) throws {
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
        for c in list {
            let k = ints(c["k"]), cr = ints(c["c"]), dr = ints(c["d"]); let key = SIMD3<Int32>(Int32(k[0]), Int32(k[1]), Int32(k[2]))
            cs[key] = Cell(key: key, pos: SIMD3<Float>(Float(k[0]), Float(k[1]), Float(k[2])) * gv, colour: (b + cr[0])..<(b + cr[0] + cr[1]), depth: (b + dr[0])..<(b + dr[0] + dr[1]))
        }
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
    }

    func isOpen(_ p: SIMD3<Float>) -> Bool {
        let v = ((p - occOrigin) / 16).rounded(.down); let x = Int(v.x), y = Int(v.y), z = Int(v.z)
        guard x >= 0, y >= 0, z >= 0, x < Int(occDims.x), y < Int(occDims.y), z < Int(occDims.z) else { return false }
        let i = x + Int(occDims.x) * (y + Int(occDims.y) * z)
        return (occ[i >> 3] >> UInt8(i & 7)) & 1 == 1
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

struct CellUniforms {
    var vp: simd_float4x4
    var cell: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>)
    var params: SIMD4<Float>          // cells in use, colour face size, depth tolerance, depth face size
    var extra: SIMD4<Float>           // x: 0 palette numbers, 1 full colour, 2 texel + light row; y: flash lights in use
    var lights: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>)      // xyz, radius
    var lightMin: SIMD4<Float>
    var tintMul: SIMD4<Float>         // screen tint (damage, pickups, liquids): colour*mul + add
    var tintAdd: SIMD4<Float>
}

struct ViewCamera {
    var eye: SIMD3<Float>; var yaw: Float; var pitchUp: Float      // radians
    /// Tilt about the line of sight, the game's own sign (it tilts the view when the player is hit, and lays it on its side when the player dies).
    var roll: Float = 0
    var forward: SIMD3<Float> { SIMD3(cos(yaw) * cos(pitchUp), sin(yaw) * cos(pitchUp), sin(pitchUp)) }
    var right: SIMD3<Float> { SIMD3(sin(yaw), -cos(yaw), 0) }
    /// Pixel (x, y) = (xc + xs*right/forward, yc - ys*up/forward), pixel centres at whole numbers: the game's own convention.
    func matrix(width: Float, height: Float, xs: Float, ys: Float, xc: Float, yc: Float, near: Float = 2, far: Float = 16384) -> simd_float4x4 {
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
struct U { float4x4 vp; float4 cell[6]; float4 params; float4 extra; float4 lights[4]; float4 lightMin; float4 tintMul; float4 tintAdd; };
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
    private var target: (MTLTexture, MTLTexture)?
    private var timing: (MTLTexture, MTLTexture)?
    private var litPalette: MTLTexture?; var lights: [[Float]] = []        // flash lights for the next frame: x, y, z, radius, minimum
    var tintMul = SIMD4<Float>(1, 1, 1, 1); var tintAdd = SIMD4<Float>(0, 0, 0, 0)
    /// Drawn in the same pass after the world, against the same depth: the gun, monsters and other moving things.
    var overlay: ((MTLRenderCommandEncoder, simd_float4x4, MTLPixelFormat) -> Void)?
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
        let col = try inflateRaw(pack.data.subdata(in: c.colour), expected: (pack.rgba ? 24 : (pack.lit ? 12 : 6)) * n * n), dep = try inflateRaw(pack.data.subdata(in: c.depth), expected: 12 * n * n)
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

    func prefetch(around eye: SIMD3<Float>) {
        lock.lock(); focus = eye; lock.unlock()
        for c in pack.choose(eye, count: 24) { _ = textures(c, wait: false) }
    }

    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, format: MTLPixelFormat, wait: Bool) throws {
        defer { overlay?(enc, vp, format) }
        lock.lock(); tick += 1; focus = eye; lock.unlock()
        var ready: [(Pack.Cell, MTLTexture, MTLTexture)] = []
        for c in pack.choose(eye, count: wait ? cellCount : cellCount + 4) where ready.count < cellCount {
            if let t = textures(c, wait: wait) { ready.append((c, t.0, t.1)) }
        }
        lastCellsUsed = ready.count
        guard !ready.isEmpty else { return }
        var pos = [SIMD4<Float>](repeating: .zero, count: 6); for (i, r) in ready.enumerated() { pos[i] = SIMD4(r.0.pos, 1) }
        var u = CellUniforms(vp: vp, cell: (pos[0], pos[1], pos[2], pos[3], pos[4], pos[5]), params: SIMD4(Float(ready.count), Float(pack.face), tolerance, Float(pack.face)), extra: SIMD4(pack.rgba ? 1 : (pack.lit ? 2 : 0), Float(min(lights.count, 4)), 0, 0), lights: (.zero, .zero, .zero, .zero), lightMin: .zero, tintMul: tintMul, tintAdd: tintAdd)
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
        let got = lock.try(); let shown = presented.filter { $0 > 0 }.sorted(); let calls = drawn; let g = gpu.sorted(); let used = cellsUsed; if got { lock.unlock() }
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
    private var info: [String: Any] = [:]; private var runs: [[String: Any]] = []; private var heartbeat: Timer?; private var hudMark = CACurrentMediaTime(); private var stage = "launch"; private var lastSize = (0, 0); private var playScale: CGFloat = 1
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
        if saves != nil { NotificationCenter.default.addObserver(self, selector: #selector(leftForeground), name: UIApplication.willResignActiveNotification, object: nil) }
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
    @objc private func leftForeground() { if gameMode, !paused, !failed { _ = host?.save() } }
    /// Continue after Exit (HALLOW's library calls this when the player taps the game again).
    func resume() {
        guard paused, !failed else { return }
        host?.revive(); paused = false; rulesEpoch = 0; lastTime = CACurrentMediaTime(); view?.isPaused = false
    }
    /// The Telegram account changed: this session must not go on.
    func stop() { failed = true; paused = true; view?.isPaused = true; hud = "this game session is closed" }
    private var dataFolder: URL? { shipped }
    /// Stop the rules side so its save files are complete, then hand control back (HALLOW syncs saves after this).
    func exit() {
        if saves != nil {
            if !paused, !failed { savedOnExit = host?.save() ?? false }
            paused = true; view?.isPaused = true; fire = false; jump = false; move = .zero
        } else {
            gameMode = false; view?.isPaused = true
            if host != nil { host = nil; _ = jn_title_close() }
        }
        onExit?()
    }

    func attach(_ v: MTKView) {
        view = v; v.device = device; v.colorPixelFormat = .bgra8Unorm; v.depthStencilPixelFormat = .depth32Float; v.clearDepth = 1
        v.clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 1); v.preferredFramesPerSecond = 120
        v.contentScaleFactor = UIScreen.main.nativeScale; v.isMultipleTouchEnabled = true; v.delegate = self
        // Shown again after a visit to the library: the game is already set up, only the new view is connected.
        if attached { v.isPaused = paused; return }
        attached = true
        UIApplication.shared.isIdleTimerDisabled = true; UIDevice.current.isBatteryMonitoringEnabled = true
        heartbeat = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in self?.beat() }
        if CommandLine.arguments.contains("-bench") { for old in ["finished.json", "error.txt", "timeline.jsonl", "status.json"] { try? FileManager.default.removeItem(at: documents.appendingPathComponent(old)) } }
        let files = (try? FileManager.default.contentsOfDirectory(atPath: dataFolder?.path ?? "")) ?? []
        let made = ((try? FileManager.default.contentsOfDirectory(atPath: prepared.path)) ?? []).filter { $0.hasSuffix(".jsnw") && !files.contains($0) }      // levels prepared on this phone earlier
        available = (files + made).filter { $0.hasSuffix(".jsnw") }.map { String($0.dropLast(5)) }.sorted { ($0 == "bighall" ? 0 : 1, $0) < ($1 == "bighall" ? 0 : 1, $1) }
        let args = CommandLine.arguments
        if let i = args.firstIndex(of: "-pack"), i + 1 < args.count, available.contains(args[i + 1]) { available = [args[i + 1]] + available.filter { $0 != args[i + 1] } }
        if args.contains("-only"), let first = available.first { available = [first] }          // benchmark just the scene named by -pack
        makeThings()
        guard let first = available.first else {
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
        if args.contains("-bench") {
            if let i = args.firstIndex(of: "-minutes"), i + 1 < args.count, let m = Double(args[i + 1]) { sustainedMinutes = m }
            benchmarking = true; queue = args.contains("-prepare-only") ? [] : available; hud = "benchmark starting"
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { [weak self] in self?.beginPack() }       // let the app finish launching first
        } else if load(first) { hud = "scene \(packName)"; startGame() }
    }

    /// Once a second: say what the app is doing, and move the benchmark on even if the draw loop has stalled.
    private func beat() {
        if stats != nil, CACurrentMediaTime() >= stepEnd + 2 { nextStep() }
        writeStatus(); guard benchmarking || finished else { return }
        // One line per second, kept even if a later stage fails: enough to compute frames per second and GPU share from outside.
        liveLock.lock(); let g = live.suffix(120); liveLock.unlock()
        let line = String(format: "{\"t\":%.3f,\"frame\":%d,\"gpuMs\":%.4f,\"heat\":%d,\"pack\":\"%@\",\"step\":\"%@\",\"stage\":\"%@\"}\n", CACurrentMediaTime(), frame,
                          g.isEmpty ? 0 : g.reduce(0, +) / Double(g.count) * 1000, ProcessInfo.processInfo.thermalState.rawValue, packName, stats?.name ?? "", stage)
        let url = documents.appendingPathComponent("timeline.jsonl")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); h.closeFile() } else { try? line.write(to: url, atomically: true, encoding: .utf8) }
    }

    /// Leave a trace of where the benchmark is, so a stall can be located from outside.
    private func mark(_ s: String) { stage = s; writeStatus() }

    private func writeStatus() {
        guard benchmarking || finished || gameMode else { return }
        let s: [String: Any] = ["frame": frame, "gameMode": gameMode, "level": host?.level ?? "", "eye": [camera.eye.x, camera.eye.y, camera.eye.z], "stage": stage, "runsSaved": runs.count, "drawable": [lastSize.0, lastSize.1], "appState": UIApplication.shared.applicationState.rawValue, "pack": packName, "step": stats?.name ?? "",
                                "benchmarking": benchmarking, "finished": finished, "message": hud]
        if let d = try? JSONSerialization.data(withJSONObject: s) { try? d.write(to: documents.appendingPathComponent("status.json")) }
    }

    private func fail(_ message: String) {
        hud = "ERROR " + message; print("CELLS ERROR \(message)")
        let url = documents.appendingPathComponent("error.txt"); let old = (try? String(contentsOf: url)) ?? ""
        try? (old + message + "\n").write(to: url, atomically: true, encoding: .utf8)
    }

    @discardableResult private func load(_ name: String) -> Bool {
        do {
            let own = prepared.appendingPathComponent(name + ".jsnw"), came = dataFolder?.appendingPathComponent(name + ".jsnw")
            let p = try Pack(url: came.map { FileManager.default.fileExists(atPath: $0.path) } == true ? came! : own); let q = dataFolder.flatMap { try? EvalPoses(url: $0.appendingPathComponent(name + "-poses.json")) }
            let r = try CellRenderer(device: device, pack: p); r.boxSource = { [weak self] name in self?.gameFiles?.read(name).flatMap { GodsEye.boxData($0) } }; pack = p; poses = q; renderer = r; packName = name; camera = ViewCamera(eye: p.eye, yaw: 0, pitchUp: 0); view?.clearColor = p.background
            var drop: Float = 0; while drop < 256, p.isOpen(p.eye - SIMD3(0, 0, drop + 2)) { drop += 2 }; eyeAboveFloor = drop < 256 ? drop : 46
            return true
        } catch { fail("scene \(name): \(error)"); return false }
    }

    /// Double-tap: switch between the real game and free walking through the other scenes.
    func nextScene() {
        guard !benchmarking, !available.isEmpty else { return }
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
        steps = [BenchStep(name: "warm-up (not judged)", seconds: 15, scale: 1, cells: 6), BenchStep(name: "native-6cells", seconds: 20, scale: 1, cells: 6), BenchStep(name: "half-6cells", seconds: 20, scale: 0.5, cells: 6),
                 BenchStep(name: "native-fast-4x", seconds: 20, scale: 1, cells: 6, pathRate: 80)]
        let stress = thingRenderer != nil && !benchModels.isEmpty
        if stress { steps += [BenchStep(name: "native-300things", seconds: 20, scale: 1, cells: 6, things: 300), BenchStep(name: "half-300things", seconds: 20, scale: 0.5, cells: 6, things: 300)] }
        steps.append(BenchStep(name: "native-6cells-again", seconds: 20, scale: 1, cells: 6))
        if done.isEmpty && sustainedMinutes > 0 { steps.append(BenchStep(name: stress ? "sustained-native-6cells-300things" : "sustained-native-6cells", seconds: sustainedMinutes * 60, scale: 1, cells: 6, things: stress ? 300 : 0)) }
        save(); nextStep()
    }

    private func nextStep() {
        mark("step-end")
        if let s = stats, view != nil { var r = s.summary(drawable: lastSize); r["things"] = benchThings; r["thingsDrawn"] = benchThings > 0 ? thingRenderer?.lastDrawn ?? 0 : 0; r["thingTriangles"] = benchThings > 0 ? thingRenderer?.lastTriangles ?? 0 : 0; r["pathPosesPerSecond"] = pathRate; mark("summary-made"); runs.append(r); info["batteryEnd"] = UIDevice.current.batteryLevel; save(); mark("run-saved") }
        guard !steps.isEmpty, let v = view else { stats = nil; following = false; benchThings = 0; pathRate = 20; done.append(queue.removeFirst()); beginPack(); return }
        let step = steps.removeFirst(); v.contentScaleFactor = UIScreen.main.nativeScale * CGFloat(step.scale); renderer?.cellCount = step.cells; benchThings = step.things; pathRate = step.pathRate
        stats = RunStats(name: step.name, scale: step.scale, cells: step.cells); following = true; pathStart = CACurrentMediaTime(); stepEnd = pathStart + step.seconds
        mark("step-running \(step.name)")
    }

    private func finish() {
        if benchmarking, !benchPrepared, let data = dataFolder {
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
        benchmarking = false; finished = true; stats = nil; following = false; benchThings = 0; pathRate = 20; frameThings = []; view?.contentScaleFactor = UIScreen.main.nativeScale; renderer?.cellCount = 6
        let summary: [String: Any] = ["finished": true, "packs": done, "errors": (try? String(contentsOf: documents.appendingPathComponent("error.txt"))) ?? ""]
        if let d = try? JSONSerialization.data(withJSONObject: summary, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("finished.json")) }
        hud = "benchmark finished"; print("CELLS FINISHED \(done)")
    }

    private func save() {
        var r = info; r["runs"] = runs
        if let d = try? JSONSerialization.data(withJSONObject: r, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("results-\(packName).json")) }
    }

    private func machine() -> String {
        var size = 0; sysctlbyname("hw.machine", nil, &size, nil, 0); var m = [CChar](repeating: 0, count: size); sysctlbyname("hw.machine", &m, &size, nil, 0); return String(cString: m)
    }

    func look(dx: Float, dy: Float) {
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
        let now = CACurrentMediaTime(); let dt = Float(min(now - lastTime, 0.05)); lastTime = now; frame += 1
        if stats != nil, now >= stepEnd { nextStep() }
        guard let renderer = renderer else { return }
        if !benchmarking, abs(view.contentScaleFactor - UIScreen.main.nativeScale * playScale) > 0.01 { view.contentScaleFactor = UIScreen.main.nativeScale * playScale }
        if following { followPath(now) } else if gameMode { stepGame(now) } else { frameThings = []; walk(dt) }
        if let tr = thingRenderer, !frameThings.isEmpty {
            tr.tintMul = renderer.tintMul; tr.tintAdd = renderer.tintAdd; let list = frameThings, clock = rulesTime
            renderer.overlay = { enc, vp, format in tr.encode(enc, vp: vp, things: list, time: clock, format: format) }
        } else { renderer.overlay = nil }
        if frame % 6 == 0 { renderer.prefetch(around: camera.eye) }
        guard let drawable = view.currentDrawable, let pass = view.currentRenderPassDescriptor, let cb = renderer.queue.makeCommandBuffer(),
              let enc = cb.makeRenderCommandEncoder(descriptor: pass) else { return }
        lastSize = (drawable.texture.width, drawable.texture.height)            // the true size of the frame being drawn
        let w = Float(lastSize.0), h = Float(lastSize.1); let s = (h / 2) / tan(30 * Float.pi / 180)     // 60 degrees top to bottom
        if gameMode, let level = host?.level, !level.isEmpty, level != packName { drawEnginePicture(enc, format: view.colorPixelFormat) }
        else {
            do { try renderer.encode(enc, vp: camera.matrix(width: w, height: h, xs: s, ys: s, xc: w / 2 - 0.5, yc: h / 2 - 0.5), eye: camera.eye, format: view.colorPixelFormat, wait: false) }
            catch { if frame % 600 == 1 { fail("drawing: \(error)") } }
        }
        enc.endEncoding()
        let run = stats; let used = renderer.lastCellsUsed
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
        cb.addCompletedHandler { [weak self] c in
            let t = c.gpuEndTime - c.gpuStartTime
            if let r = run { r.lock.lock(); r.gpu.append(t); r.lock.unlock() }
            if let g = self { g.liveLock.lock(); g.live.append(t); if g.live.count > 240 { g.live.removeFirst(120) }; g.gpuTotal += t; g.gpuFrames += 1; g.liveLock.unlock() }
        }
        cb.present(drawable); cb.commit()
        if frame % 60 == 0, !hud.hasPrefix("ERROR") {
            liveLock.lock(); let g = live.suffix(120); let p = liveShown.suffix(120).filter { $0 > 0 }; liveLock.unlock()
            let ms = g.isEmpty ? 0 : g.reduce(0, +) / Double(g.count) * 1000; let fps = p.count > 1 ? Double(p.count - 1) / (p.last! - p.first!) : 60 / max(now - hudMark, 0.001)
            hudMark = now
            let label = stats.map { "benchmark \(packName) \($0.name), \(Int(max(0, stepEnd - now))) s left" } ?? (gameMode ? "REAL GAME RULES, level \(host?.level ?? "")\((host?.level ?? packName) == packName ? "" : " (the game's own small picture; \(prepareNote))")  left thumb moves, right thumb looks, double-tap here to switch" : "free walk: left thumb moves, right thumb looks, double-tap here to switch")
            var line = String(format: "%@  %d x %d   %.0f frames/s   GPU %.2f ms/frame = %.1f%% busy   views %d   heat %d\n%@", packName, lastSize.0, lastSize.1, fps, ms, ms * fps / 10, used, ProcessInfo.processInfo.thermalState.rawValue, label)
            if gameMode, let h = host {
                let each = h.steps > 0 ? h.stepSeconds / Double(h.steps) * 1000 : 0
                line += String(format: "\nhealth %d   ammo %d   armour %d      rules %d steps/s, %.2f ms each      moving things %d      sound %@", h.state.health, h.state.ammo, h.state.armour, RulesHost.rate, each, thingRenderer?.lastDrawn ?? 0, h.soundOn ? "on" : "off")
                if frame % 600 == 0 {
                    let s: [String: Any] = ["level": h.level, "framesPerSecond": fps, "gpuMs": ms, "gpuBusyPercent": ms * fps / 10, "drawable": [lastSize.0, lastSize.1], "rulesStepsPerSecond": RulesHost.rate, "rulesMsPerStep": each, "rulesSteps": h.steps,
                                            "movingThings": thingRenderer?.lastDrawn ?? 0, "movingTriangles": thingRenderer?.lastTriangles ?? 0, "sound": h.soundOn, "heat": ProcessInfo.processInfo.thermalState.rawValue, "storedViewsUsed": used, "frame": frame]
                    if let d = try? JSONSerialization.data(withJSONObject: s, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: documents.appendingPathComponent("play-status.json")) }
                }
            } else if benchThings > 0 { line += "\nstress test: \(thingRenderer?.lastDrawn ?? 0) animated objects, \(thingRenderer?.lastTriangles ?? 0) triangles" }
            hud = line
        }
    }
}

final class TouchView: MTKView {
    weak var game: Game?; private var moveTouch: UITouch?; private var lookTouch: UITouch?; private var origin = CGPoint.zero
    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        for t in touches { let p = t.location(in: self); if p.x < bounds.midX, moveTouch == nil { moveTouch = t; origin = p } else if lookTouch == nil { lookTouch = t } }
    }
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        for t in touches {
            let p = t.location(in: self)
            if t === moveTouch { game?.move = SIMD2(Float(max(-1, min(1, (p.x - origin.x) / 70))), Float(max(-1, min(1, (origin.y - p.y) / 70)))) }
            else if t === lookTouch { let q = t.previousLocation(in: self); game?.look(dx: Float(p.x - q.x), dy: Float(p.y - q.y)) }
        }
    }
    private func end(_ touches: Set<UITouch>) { for t in touches { if t === moveTouch { moveTouch = nil; game?.move = .zero }; if t === lookTouch { lookTouch = nil } } }
    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) { end(touches) }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) { end(touches) }
}

struct GameView: UIViewRepresentable {
    let game: Game
    func makeUIView(context: Context) -> TouchView { let v = TouchView(frame: .zero, device: game.device); v.game = game; game.attach(v); return v }
    func updateUIView(_ uiView: TouchView, context: Context) {}
}

struct RootView: View {
    @StateObject private var game: Game
    init(game: @autoclosure @escaping () -> Game = Game(), onExit: (() -> Void)? = nil) { let make = game; _game = StateObject(wrappedValue: { let g = make(); g.onExit = onExit; return g }()) }
    var body: some View {
        ZStack(alignment: .topLeading) {
            GameView(game: game).ignoresSafeArea()
            Text(game.hud).font(.system(size: 12, design: .monospaced)).foregroundColor(.green).padding(6).background(Color.black.opacity(0.45)).padding(.leading, 60).padding(.top, 8)
                .onTapGesture(count: 2) { game.nextScene() }
            VStack { Spacer(); HStack { Spacer()
                ForEach(["JUMP", "FIRE"], id: \.self) { name in
                    Text(name).font(.system(size: 13, weight: .bold)).foregroundColor(.white).frame(width: 74, height: 74).background(Circle().fill(Color.white.opacity(0.18)))
                        .gesture(DragGesture(minimumDistance: 0).onChanged { _ in if name == "FIRE" { game.fire = true } else { game.jump = true } }
                            .onEnded { _ in if name == "FIRE" { game.fire = false } else { game.jump = false } })
                }
            }.padding(.trailing, 70).padding(.bottom, 26) }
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
        }.onAppear { if CommandLine.arguments.contains("-check") { check(started: CACurrentMediaTime()) } }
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
        let name = CommandLine.arguments.contains("-fresh") ? "hallow-check-1.json" : "hallow-check-2.json"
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
@main struct CellsApp: App {
    static let asHallow: (content: URL, work: URL)? = {
        guard CommandLine.arguments.contains("-hallow"), let data = Bundle.main.url(forResource: "Data", withExtension: nil) else { return nil }
        let work = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("hallow-mode"), content = work.appendingPathComponent("downloaded")
        // -fresh: as on the first day. No save, no prepared level, no earlier check result; only the game's files stay.
        if CommandLine.arguments.contains("-fresh") { for old in ["home", "packages", "hallow-check-1.json", "hallow-check-2.json"] { try? FileManager.default.removeItem(at: work.appendingPathComponent(old)) } }
        try? FileManager.default.createDirectory(at: content, withIntermediateDirectories: true)
        if !FileManager.default.fileExists(atPath: content.appendingPathComponent("id1/pak0.pak").path) { try? FileManager.default.copyItem(at: data.appendingPathComponent("id1"), to: content.appendingPathComponent("id1")) }
        return (content, work)
    }()
    static let hallowGame: Game? = asHallow.map { Game(shipped: nil, content: $0.content, work: $0.work, saves: $0.work.appendingPathComponent("home")) }
    static let longPlay: (game: Game, driver: LongPlay)? = {
        let a = CommandLine.arguments
        guard let i = a.firstIndex(of: "-longplay"), i + 1 < a.count, let minutes = Double(a[i + 1]), minutes > 0 else { return nil }
        var level = "lq_e3m1"; if let j = a.firstIndex(of: "-level"), j + 1 < a.count { level = a[j + 1] }
        SoundOut.quiet = !a.contains("-loud")
        let g = Game(); return (g, LongPlay(game: g, minutes: minutes, level: level, folder: g.documents))
    }()
    var body: some Scene {
        WindowGroup {
            if let h = CellsApp.asHallow, let g = CellsApp.hallowGame { LibraryRehearsal(game: g, work: h.work) }
            else if let l = CellsApp.longPlay { RootView(game: l.game).onAppear { l.driver.start() } }
            else { RootView() }
        }
    }
}
