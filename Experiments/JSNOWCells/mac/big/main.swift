// JSNOW big-scene test (Mac). One large hall lit by ray tracing (bounced light, soft shadows, colour bleeding).
//   bigscene prepare PACK.jsnw [spp] [face]   ray-trace every stored view ONCE (slow) and write a JSNOW package
//   bigscene bench PACK.jsnw OUTDIR           our stored-view engine: GPU time per frame; ray-traced reference at new viewpoints for comparison
//   bigscene view PACK.jsnw                   walk around live: W A S D move, arrow keys turn, Q/E down/up
// The scene is made for this test (boxes only). It is not a game and not AAA content.
import Foundation
import Metal
import MetalKit
import AppKit
import simd
import Compression
import ImageIO

let UNIT: Float = 32                                    // units per metre, so the lattice and 16-unit collision grid fit
struct Box { var mn, mx, albedo, emission: SIMD4<Float> }
func box(_ a: (Float, Float, Float), _ b: (Float, Float, Float), _ c: (Float, Float, Float), _ e: (Float, Float, Float) = (0, 0, 0)) -> Box {
    Box(mn: SIMD4(a.0 * UNIT, a.1 * UNIT, a.2 * UNIT, 0), mx: SIMD4(b.0 * UNIT, b.1 * UNIT, b.2 * UNIT, 0), albedo: SIMD4(c.0, c.1, c.2, 0), emission: SIMD4(e.0, e.1, e.2, 0))
}

/// A 64 x 40 x 10 metre hall. The floor top is at -1.7 m so that eye height is z = 0, on the lattice.
func makeScene() -> [Box] {
    var b: [Box] = []; let f: Float = -1.7, top: Float = 8.3
    b.append(box((-1, -1, f - 1), (65, 41, f), (0.55, 0.53, 0.5)))
    b.append(box((-1, -1, f), (0, 41, top + 1), (0.75, 0.22, 0.18))); b.append(box((64, -1, f), (65, 41, top + 1), (0.18, 0.4, 0.75)))
    b.append(box((-1, -1, f), (65, 0, top + 1), (0.7, 0.7, 0.68))); b.append(box((-1, 40, f), (65, 41, top + 1), (0.78, 0.7, 0.4)))
    for i in 0..<8 { b.append(box((Float(i) * 8 + 1, -1, top), (Float(i) * 8 + 7, 41, top + 1), (0.8, 0.8, 0.8))) }               // roof strips; 2 m skylight slots between them
    for i in 0..<8 { for y in [Float(10), 30] { let x = Float(i) * 8 + 4; b.append(box((x - 0.6, y - 0.6, f), (x + 0.6, y + 0.6, top), (0.78, 0.76, 0.72))) } }
    b.append(box((42, 14, f + 3.6), (58, 26, f + 4), (0.6, 0.45, 0.3)))                                                           // mezzanine, legs, stairs
    for (x, y) in [(42.2, 14.2), (57.8, 14.2), (42.2, 25.8), (57.8, 25.8)] as [(Float, Float)] { b.append(box((x - 0.2, y - 0.2, f), (x + 0.2, y + 0.2, f + 3.6), (0.3, 0.3, 0.32))) }
    for s in 0..<10 { let x = 32 + Float(s); b.append(box((x, 18, f), (x + 1, 22, f + 0.4 * Float(s + 1)), (0.5, 0.5, 0.52))) }
    for (i, w) in [(0, Float(2.2)), (1, 1.5), (2, 0.8)] { b.append(box((16 - w, 20 - w, f + Float(i) * 1.2), (16 + w, 20 + w, f + Float(i + 1) * 1.2), (0.85, 0.8, 0.7))) }
    var seed: UInt32 = 12345; func r() -> Float { seed = seed &* 1664525 &+ 1013904223; return Float(seed >> 8) / Float(1 << 24) }
    let tints: [(Float, Float, Float)] = [(0.8, 0.3, 0.1), (0.15, 0.6, 0.3), (0.8, 0.75, 0.15), (0.5, 0.2, 0.7), (0.2, 0.55, 0.75), (0.85, 0.85, 0.85)]
    var placed = 0
    while placed < 26 {
        let x = 3 + r() * 58, y = 2 + r() * 36, s = 0.5 + r() * 0.7; let t = tints[placed % tints.count]
        if abs(y - 20) < 4 || (abs(y - 10) < 1.8 || abs(y - 30) < 1.8) { continue }                                                 // keep the aisle and pillar rows clear
        b.append(box((x - s, y - s, f), (x + s, y + s, f + 2 * s), t)); placed += 1
    }
    for x in [Float(8), 20, 32, 44, 56] { b.append(box((x - 1, 19, top - 0.6), (x + 1, 21, top - 0.45), (0, 0, 0), (18, 14, 9))) }  // warm ceiling lamps
    b.append(box((4, 0.05, f + 2.5), (60, 0.25, f + 2.8), (0, 0, 0), (6, 1, 5))); b.append(box((4, 39.75, f + 2.5), (60, 39.95, f + 2.8), (0, 0, 0), (1, 5, 6)))   // neon strips
    return b
}

let FWD: [SIMD3<Float>] = [SIMD3(1, 0, 0), SIMD3(0, 1, 0), SIMD3(-1, 0, 0), SIMD3(0, -1, 0), SIMD3(0, 0, 1), SIMD3(0, 0, -1)]
let RGT: [SIMD3<Float>] = [SIMD3(0, -1, 0), SIMD3(1, 0, 0), SIMD3(0, 1, 0), SIMD3(-1, 0, 0), SIMD3(0, -1, 0), SIMD3(0, -1, 0)]
let UPV: [SIMD3<Float>] = [SIMD3(0, 0, 1), SIMD3(0, 0, 1), SIMD3(0, 0, 1), SIMD3(0, 0, 1), SIMD3(-1, 0, 0), SIMD3(1, 0, 0)]

let tracerSource = """
#include <metal_stdlib>
using namespace metal;
struct PT { float4 origin, fwd, right, up, cam, cfg, mode, sky; };
struct PBox { float4 mn, mx, albedo, emission; };
struct PV { float4 position [[position]]; };
struct PHit { float t; int id; float3 n; };
static uint pcg(uint v) { uint s = v * 747796405u + 2891336453u; uint w = ((s >> ((s >> 28u) + 4u)) ^ s) * 277803737u; return (w >> 22u) ^ w; }
#define RND(s) (s = pcg(s), float(s) * (1.0 / 4294967296.0))
static PHit trace(float3 o, float3 d, const device PBox *boxes, int n) {
    PHit h; h.t = 1e9; h.id = -1; h.n = float3(0.0); float3 inv = 1.0 / d;
    for (int i = 0; i < n; i++) {
        float3 t0 = (boxes[i].mn.xyz - o) * inv, t1 = (boxes[i].mx.xyz - o) * inv; float3 tn = min(t0, t1), tf = max(t0, t1);
        float a = max(max(tn.x, tn.y), tn.z), b = min(min(tf.x, tf.y), tf.z);
        if (a < b && b > 1e-3) { float th = a > 1e-3 ? a : b; if (th < h.t) { h.t = th; h.id = i; } }
    }
    if (h.id >= 0) {
        float3 q = ((o + d * h.t) - (boxes[h.id].mn.xyz + boxes[h.id].mx.xyz) * 0.5) / ((boxes[h.id].mx.xyz - boxes[h.id].mn.xyz) * 0.5); float3 aq = abs(q);
        h.n = (aq.x > aq.y && aq.x > aq.z) ? float3(sign(q.x), 0.0, 0.0) : (aq.y > aq.z ? float3(0.0, sign(q.y), 0.0) : float3(0.0, 0.0, sign(q.z)));
    }
    return h;
}
static bool occluded(float3 o, float3 d, float maxT, int ignore, const device PBox *boxes, int n) {
    float3 inv = 1.0 / d;
    for (int i = 0; i < n; i++) {
        if (i == ignore) continue;
        float3 t0 = (boxes[i].mn.xyz - o) * inv, t1 = (boxes[i].mx.xyz - o) * inv; float3 tn = min(t0, t1), tf = max(t0, t1);
        float a = max(max(tn.x, tn.y), tn.z), b = min(min(tf.x, tf.y), tf.z);
        if (a < b && b > 1e-3 && a < maxT) return true;
    }
    return false;
}
vertex PV pt_vertex(uint vid [[vertex_id]]) { PV o; o.position = float4(float((vid << 1) & 2) * 2.0 - 1.0, float(vid & 2) * 2.0 - 1.0, 0.0, 1.0); return o; }
fragment float4 pt_fragment(PV in [[stage_in]], constant PT &u [[buffer(0)]], const device PBox *boxes [[buffer(1)]], const device int *lights [[buffer(2)]]) {
    float2 pix = floor(in.position.xy); int nb = int(u.cfg.x), nl = int(u.cfg.y), spp = int(u.cfg.z);
    if (u.mode.x > 0.5) {                                   // distance of the first surface, along the view axis
        float3 d = normalize(u.fwd.xyz + ((pix.x - u.cam.z) / u.cam.x) * u.right.xyz + ((u.cam.w - pix.y) / u.cam.y) * u.up.xyz);
        PHit h = trace(u.origin.xyz, d, boxes, nb); if (h.id < 0) return float4(0.0);
        float code = h.n.x > 0.5 ? 0.0 : (h.n.x < -0.5 ? 1.0 : (h.n.y > 0.5 ? 2.0 : (h.n.y < -0.5 ? 3.0 : (h.n.z > 0.5 ? 4.0 : 5.0))));
        return float4(1.0 / (h.t * dot(d, u.fwd.xyz)), float(h.id) * 8.0 + code + 1.0, 0.0, 1.0);      // distance, and which flat surface this is
    }
    uint s = pcg(uint(pix.x) + 7919u * uint(pix.y)) ^ pcg(uint(u.cfg.w) * 9781u + 17u); float3 sum = float3(0.0);
    for (int i = 0; i < spp; i++) {
        float jx = RND(s) - 0.5, jy = RND(s) - 0.5;
        float3 d = normalize(u.fwd.xyz + ((pix.x + jx - u.cam.z) / u.cam.x) * u.right.xyz + ((u.cam.w - pix.y - jy) / u.cam.y) * u.up.xyz);
        float3 o = u.origin.xyz, thr = float3(1.0), L = float3(0.0);
        for (int b = 0; b < int(u.mode.y); b++) {
            PHit h = trace(o, d, boxes, nb);
            if (h.id < 0) { L += thr * u.sky.xyz; break; }
            float3 em = boxes[h.id].emission.xyz;
            if (em.x + em.y + em.z > 0.0) { if (b == 0) L += thr * em; break; }
            float3 alb = boxes[h.id].albedo.xyz; float3 p = o + d * h.t + h.n * 0.05;
            if (nl > 0) {                                   // one shadow ray to a random point on a random lamp
                int li = lights[min(int(RND(s) * float(nl)), nl - 1)];
                float3 c = (boxes[li].mn.xyz + boxes[li].mx.xyz) * 0.5, hf = (boxes[li].mx.xyz - boxes[li].mn.xyz) * 0.5;
                float3 fa = float3(hf.y * hf.z, hf.x * hf.z, hf.x * hf.y) * 4.0; float tot = fa.x + fa.y + fa.z; float r = RND(s) * tot; float sg = RND(s) < 0.5 ? -1.0 : 1.0;
                float a1 = RND(s) * 2.0 - 1.0, a2 = RND(s) * 2.0 - 1.0; float3 lp, ln;
                if (r < fa.x) { lp = c + float3(sg * hf.x, a1 * hf.y, a2 * hf.z); ln = float3(sg, 0.0, 0.0); }
                else if (r < fa.x + fa.y) { lp = c + float3(a1 * hf.x, sg * hf.y, a2 * hf.z); ln = float3(0.0, sg, 0.0); }
                else { lp = c + float3(a1 * hf.x, a2 * hf.y, sg * hf.z); ln = float3(0.0, 0.0, sg); }
                float3 w = lp - p; float d2 = dot(w, w); float dist = sqrt(d2); w /= dist; float cs = dot(h.n, w), cl = -dot(ln, w);
                if (cs > 0.0 && cl > 0.0 && !occluded(p, w, dist - 0.1, li, boxes, nb))
                    L += min(thr * alb * (1.0 / 3.14159265) * boxes[li].emission.xyz * (cs * cl / d2) * (2.0 * tot) * float(nl), float3(8.0));   // cap rare huge samples
            }
            thr *= alb; o = p;
            float r1 = RND(s) * 6.2831853, r2 = RND(s); float sr = sqrt(r2);
            float3 t = normalize(abs(h.n.x) > 0.5 ? cross(h.n, float3(0.0, 1.0, 0.0)) : cross(h.n, float3(1.0, 0.0, 0.0))); float3 bt = cross(h.n, t);
            d = normalize(t * (cos(r1) * sr) + bt * (sin(r1) * sr) + h.n * sqrt(1.0 - r2));
        }
        sum += L;
    }
    return float4(sum, float(spp));
}
"""

struct PTUniforms { var origin, fwd, right, up, cam, cfg, mode, sky: SIMD4<Float> }

final class PathTracer {
    let device: MTLDevice; let queue: MTLCommandQueue; let pipeline: MTLRenderPipelineState; let boxes: MTLBuffer; let lights: MTLBuffer; let boxCount: Int; let lightCount: Int
    private var target: MTLTexture?; private var seed: Float = 1; var bounces: Float = 3; let sky = SIMD4<Float>(3.0, 3.45, 4.5, 0)
    init(device: MTLDevice, scene: [Box]) throws {
        self.device = device; queue = device.makeCommandQueue()!; let lib = try device.makeLibrary(source: tracerSource, options: nil)
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: "pt_vertex"); d.fragmentFunction = lib.makeFunction(name: "pt_fragment")
        let a = d.colorAttachments[0]!; a.pixelFormat = .rgba32Float; a.isBlendingEnabled = true; a.rgbBlendOperation = .add; a.alphaBlendOperation = .add
        a.sourceRGBBlendFactor = .one; a.destinationRGBBlendFactor = .one; a.sourceAlphaBlendFactor = .one; a.destinationAlphaBlendFactor = .one
        pipeline = try device.makeRenderPipelineState(descriptor: d)
        let lit = scene.indices.filter { scene[$0].emission.x + scene[$0].emission.y + scene[$0].emission.z > 0 }.map { Int32($0) }
        boxes = scene.withUnsafeBytes { device.makeBuffer(bytes: $0.baseAddress!, length: $0.count, options: [])! }
        lights = lit.withUnsafeBytes { device.makeBuffer(bytes: $0.baseAddress!, length: $0.count, options: [])! }; boxCount = scene.count; lightCount = lit.count
    }
    /// Returns width*height*4 floats: summed light in rgb and the sample count in a (or 1/distance in r when `depth`).
    func render(origin: SIMD3<Float>, fwd: SIMD3<Float>, right: SIMD3<Float>, up: SIMD3<Float>, width: Int, height: Int, xs: Float, ys: Float, xc: Float, yc: Float, spp: Int, depth: Bool) -> [Float] {
        if target == nil || target!.width != width || target!.height != height {
            let t = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba32Float, width: width, height: height, mipmapped: false); t.usage = [.renderTarget, .shaderRead]; target = device.makeTexture(descriptor: t)
        }
        let per = depth ? 1 : max(1, min(16, 524288 / (width * height))); var done = 0; var first = true
        while done < (depth ? 1 : spp) {
            let pass = MTLRenderPassDescriptor(); pass.colorAttachments[0].texture = target; pass.colorAttachments[0].loadAction = first ? .clear : .load; pass.colorAttachments[0].storeAction = .store
            pass.colorAttachments[0].clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0)
            let cb = queue.makeCommandBuffer()!, enc = cb.makeRenderCommandEncoder(descriptor: pass)!; seed += 1
            var u = PTUniforms(origin: SIMD4(origin, 0), fwd: SIMD4(fwd, 0), right: SIMD4(right, 0), up: SIMD4(up, 0), cam: SIMD4(xs, ys, xc, yc),
                               cfg: SIMD4(Float(boxCount), Float(lightCount), Float(per), seed), mode: SIMD4(depth ? 1 : 0, bounces, 0, 0), sky: sky)
            enc.setRenderPipelineState(pipeline); enc.setFragmentBytes(&u, length: MemoryLayout<PTUniforms>.stride, index: 0)
            enc.setFragmentBuffer(boxes, offset: 0, index: 1); enc.setFragmentBuffer(lights, offset: 0, index: 2); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); enc.endEncoding()
            done += per; first = false
            if done >= (depth ? 1 : spp), let blit = cb.makeBlitCommandEncoder() { blit.synchronize(resource: target!); blit.endEncoding() }
            cb.commit(); cb.waitUntilCompleted()
        }
        var out = [Float](repeating: 0, count: width * height * 4)
        target!.getBytes(&out, bytesPerRow: width * 16, from: MTLRegionMake2D(0, 0, width, height), mipmapLevel: 0); return out
    }
}

func tone(_ sum: [Float], exposure: Float, channels: Int) -> [UInt8] {
    var out = [UInt8](repeating: 255, count: sum.count / 4 * channels)
    for i in 0..<(sum.count / 4) { let n = max(sum[4 * i + 3], 1); for c in 0..<3 { out[channels * i + c] = UInt8(max(0, min(255, powf(1 - expf(-exposure * sum[4 * i + c] / n), 1 / 2.2) * 255 + 0.5))) } }
    return out
}
/// Remove isolated bright outlier texels: a texel far brighter than the median of its same-surface neighbours is pulled down to it.
func despeckle(_ rgb: inout [Float], keys: [Int32], n: Int) {
    let src = rgb; func lum(_ i: Int) -> Float { 0.2126 * src[3 * i] + 0.7152 * src[3 * i + 1] + 0.0722 * src[3 * i + 2] }
    for y in 0..<n { for x in 0..<n {
        let i = y * n + x, k = keys[i]; if k == 0 { continue }
        var near: [Float] = []
        for dy in -2...2 { for dx in -2...2 where (dx != 0 || dy != 0) { let xx = x + dx, yy = y + dy; if xx >= 0 && yy >= 0 && xx < n && yy < n && keys[yy * n + xx] == k { near.append(lum(yy * n + xx)) } } }
        if near.count < 4 { continue }
        near.sort(); let median = near[near.count / 2], mine = lum(i)
        if mine > 2.5 * median + 1e-4 { let f = median / mine; rgb[3 * i] *= f; rgb[3 * i + 1] *= f; rgb[3 * i + 2] *= f }
    } }
}
/// Remove ray-tracing grain at preparation time: average each texel with neighbours on the SAME flat surface only, so edges stay sharp.
func denoise(_ rgb: inout [Float], keys: [Int32], n: Int, radius: Int) {
    let sigma = Float(radius) / 2; let w = (0...radius).map { expf(-Float($0 * $0) / (2 * sigma * sigma)) }; var tmp = rgb
    for pass in 0..<2 {
        let src = pass == 0 ? rgb : tmp; var dst = src
        for y in 0..<n { for x in 0..<n {
            let k = keys[y * n + x]; if k == 0 { continue }
            var r: Float = 0, g: Float = 0, b: Float = 0, total: Float = 0
            for d in -radius...radius {
                let xx = pass == 0 ? x + d : x, yy = pass == 0 ? y : y + d
                if xx < 0 || yy < 0 || xx >= n || yy >= n || keys[yy * n + xx] != k { continue }
                let wt = w[abs(d)], j = 3 * (yy * n + xx); r += src[j] * wt; g += src[j + 1] * wt; b += src[j + 2] * wt; total += wt
            }
            let i = 3 * (y * n + x); dst[i] = r / total; dst[i + 1] = g / total; dst[i + 2] = b / total
        } }
        if pass == 0 { tmp = dst } else { rgb = dst }
    }
}
func toneRGB(_ rgb: [Float], exposure: Float) -> [UInt8] {
    var out = [UInt8](repeating: 255, count: rgb.count / 3 * 4)
    for i in 0..<(rgb.count / 3) { for c in 0..<3 { out[4 * i + c] = UInt8(max(0, min(255, powf(1 - expf(-exposure * rgb[3 * i + c]), 1 / 2.2) * 255 + 0.5))) } }
    return out
}
func half(_ f: Float) -> UInt16 {
    if f <= 0 { return 0 }; let b = f.bitPattern; var e = Int((b >> 23) & 0xff) - 112; var m = (b >> 13) & 0x3ff
    if b & 0x1000 != 0 { m += 1; if m == 0x400 { m = 0; e += 1 } }
    return e <= 0 ? 0 : (e >= 31 ? 0x7bff : UInt16(e << 10) | UInt16(m))
}
func deflateRaw(_ src: [UInt8]) -> Data {
    var dst = [UInt8](repeating: 0, count: src.count + src.count / 8 + 4096); let n = compression_encode_buffer(&dst, dst.count, src, src.count, nil, COMPRESSION_ZLIB)
    precondition(n > 0, "deflate failed"); return Data(dst[0..<n])
}
func writePNG(_ rgb: [UInt8], width: Int, height: Int, to url: URL) {
    var rgba = [UInt8](repeating: 255, count: width * height * 4); for i in 0..<(width * height) { for c in 0..<3 { rgba[4 * i + c] = rgb[3 * i + c] } }
    guard let provider = CGDataProvider(data: Data(rgba) as CFData), let image = CGImage(width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: width * 4,
        space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipLast.rawValue), provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent),
        let dest = CGImageDestinationCreateWithURL(url as CFURL, "public.png" as CFString, 1, nil) else { return }
    CGImageDestinationAddImage(dest, image, nil); CGImageDestinationFinalize(dest)
}
func inside(_ p: SIMD3<Float>, _ scene: [Box], grow: Float = 0) -> Bool {
    for b in scene where p.x > b.mn.x - grow && p.x < b.mx.x + grow && p.y > b.mn.y - grow && p.y < b.mx.y + grow && p.z > b.mn.z - grow && p.z < b.mx.z + grow { return true }
    return false
}

func prepare(_ out: URL, spp: Int, face n: Int, device: MTLDevice) throws {
    let scene = makeScene(); let pt = try PathTracer(device: device, scene: scene); let grid: Float = 128; let started = Date()
    var keys: [SIMD3<Int32>] = []
    for kx in 1...15 { for ky in 1...9 { for kz in 0...1 {
        let p = SIMD3<Float>(Float(kx), Float(ky), Float(kz)) * grid
        if kz == 1 && !(p.x >= 44 * UNIT && p.x <= 56 * UNIT && p.y >= 16 * UNIT && p.y <= 24 * UNIT) { continue }
        if !inside(p, scene, grow: 0.3 * UNIT) { keys.append(SIMD3(Int32(kx), Int32(ky), Int32(kz))) }
    } } }
    let origin = SIMD3<Float>(-2, -2, -3) * UNIT; let dims = (136, 88, 26); var bits = [UInt8](repeating: 0, count: (dims.0 * dims.1 * dims.2 + 7) / 8)
    for z in 0..<dims.2 { for y in 0..<dims.1 { for x in 0..<dims.0 where !inside(origin + (SIMD3(Float(x), Float(y), Float(z)) + 0.5) * 16, scene) { let i = x + dims.0 * (y + dims.1 * z); bits[i >> 3] |= UInt8(1 << (i & 7)) } } }
    var mesh: [Float] = []
    for b in scene {
        let c = [b.mn, b.mx]; func v(_ i: Int, _ j: Int, _ k: Int) -> [Float] { [c[i].x, c[j].y, c[k].z] }
        for q in [[(0,0,0),(1,0,0),(1,1,0),(0,1,0)], [(0,0,1),(1,0,1),(1,1,1),(0,1,1)], [(0,0,0),(1,0,0),(1,0,1),(0,0,1)], [(0,1,0),(1,1,0),(1,1,1),(0,1,1)], [(0,0,0),(0,1,0),(0,1,1),(0,0,1)], [(1,0,0),(1,1,0),(1,1,1),(1,0,1)]] {
            for t in [0, 1, 2, 0, 2, 3] { mesh += v(q[t].0, q[t].1, q[t].2) }
        }
    }
    var data = Data(); var cells: [[String: Any]] = []; var exposure: Float = 1
    let occ = deflateRaw(bits); data.append(occ); let mb = deflateRaw(mesh.withUnsafeBytes { [UInt8]($0) }); data.append(mb)
    for (ci, key) in keys.enumerated() {
        let pos = SIMD3<Float>(Float(key.x), Float(key.y), Float(key.z)) * grid; var colour: [UInt8] = []; var depth: [UInt8] = []; var faces: [[Float]] = []
        let h = Float(n) / 2
        for f in 0..<6 { faces.append(pt.render(origin: pos, fwd: FWD[f], right: RGT[f], up: UPV[f], width: n, height: n, xs: h - 1, ys: h - 1, xc: h - 0.5, yc: h - 0.5, spp: spp, depth: false)) }
        if ci == 0 {                                         // one exposure for the whole scene, from the first view
            var total: Float = 0; var count: Float = 0
            for s in faces { for i in 0..<(s.count / 4) { total += (0.2126 * s[4 * i] + 0.7152 * s[4 * i + 1] + 0.0722 * s[4 * i + 2]) / max(s[4 * i + 3], 1); count += 1 } }
            exposure = 0.43 / max(total / count, 1e-6)
        }
        for f in 0..<6 {
            let d = pt.render(origin: pos, fwd: FWD[f], right: RGT[f], up: UPV[f], width: n, height: n, xs: h - 1, ys: h - 1, xc: h - 0.5, yc: h - 0.5, spp: 1, depth: true)
            var lin = [Float](repeating: 0, count: n * n * 3); var keys = [Int32](repeating: 0, count: n * n)
            for i in 0..<(n * n) { let c = max(faces[f][4 * i + 3], 1); for ch in 0..<3 { lin[3 * i + ch] = faces[f][4 * i + ch] / c }; keys[i] = Int32(d[4 * i + 1]) }
            despeckle(&lin, keys: keys, n: n); denoise(&lin, keys: keys, n: n, radius: 6); colour += toneRGB(lin, exposure: exposure)
            for i in 0..<(n * n) { let v = half(d[4 * i]); depth.append(UInt8(v & 0xff)); depth.append(UInt8(v >> 8)) }
        }
        let c = deflateRaw(colour), dd = deflateRaw(depth)
        cells.append(["k": [Int(key.x), Int(key.y), Int(key.z)], "c": [data.count, c.count], "d": [data.count + c.count, dd.count]]); data.append(c); data.append(dd)
        if ci % 10 == 0 { print("cell \(ci + 1)/\(keys.count)  \(Int(Date().timeIntervalSince(started))) s  \(data.count >> 20) MiB"); fflush(stdout) }
    }
    let header: [String: Any] = ["format": "jsnow-cells-1", "level": "bighall", "face": n, "grid": [grid, grid, grid], "eye": [6 * UNIT, 20 * UNIT, 0], "colour": "rgba", "palette": [0, 0],
        "background": [pt.sky.x, pt.sky.y, pt.sky.z].map { Double(powf(1 - expf(-exposure * $0), 1 / 2.2)) },
        "exposure": exposure, "samplesPerPixel": spp, "boxes": scene.count, "prepareSeconds": Date().timeIntervalSince(started),
        "occupancy": ["origin": [origin.x, origin.y, origin.z], "voxel": 16, "dims": [dims.0, dims.1, dims.2], "blob": [0, occ.count]],
        "mesh": ["blob": [occ.count, mb.count], "triangles": mesh.count / 9], "cells": cells]
    let hj = try JSONSerialization.data(withJSONObject: header); var file = Data("JSNW".utf8); var one = UInt32(1), len = UInt32(hj.count)
    file.append(Data(bytes: &one, count: 4)); file.append(Data(bytes: &len, count: 4)); file.append(hj); file.append(data); try file.write(to: out)
    print("package \(out.lastPathComponent): \(keys.count) cells, \(file.count >> 20) MiB, \(mesh.count / 9) triangles, exposure \(exposure), prepared in \(Int(Date().timeIntervalSince(started))) s")
}

func headerOf(_ url: URL) throws -> [String: Any] {
    let d = try Data(contentsOf: url, options: .mappedIfSafe); let n = Int(d.subdata(in: 8..<12).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) })
    return try JSONSerialization.jsonObject(with: d.subdata(in: 12..<(12 + n))) as? [String: Any] ?? [:]
}

func bench(_ url: URL, _ outDir: URL, device: MTLDevice) throws {
    let pack = try Pack(url: url); let renderer = try CellRenderer(device: device, pack: pack); let h = try headerOf(url)
    let exposure = (h["exposure"] as? NSNumber)?.floatValue ?? 1, spp = (h["samplesPerPixel"] as? NSNumber)?.intValue ?? 64
    let pt = try PathTracer(device: device, scene: makeScene()); try FileManager.default.createDirectory(at: outDir, withIntermediateDirectories: true)
    var path: [ViewCamera] = []
    for i in 0..<240 { let a = Float(i) / 240 * 2 * .pi; path.append(ViewCamera(eye: SIMD3((32 + 24 * cos(a)) * UNIT, (20 + 11 * sin(a)) * UNIT, 0), yaw: a + .pi / 2 + 0.5 * sin(3 * a), pitchUp: 0.08 * sin(2 * a))) }
    var speed: [[String: Any]] = []
    for (w, hgt, cells) in [(2868, 1320, 6), (2868, 1320, 4), (2868, 1320, 1), (1434, 660, 6)] {
        var times: [Double] = []; renderer.cellCount = cells
        for pass in 0..<2 { for c in path { let t = try renderer.timeFrame(camera: c, width: w, height: hgt, verticalFOVDegrees: 60); if pass == 1 { times.append(t) } } }
        times.sort(); let mean = times.reduce(0, +) / Double(times.count)
        speed.append(["width": w, "height": hgt, "cells": cells, "frames": times.count, "gpuMsMean": mean * 1000, "gpuMsP95": times[times.count * 95 / 100] * 1000, "framesPerSecondIfGPUOnly": 1 / mean])
    }
    renderer.cellCount = 6; let referenceSpp = 4096           // a reference clean enough that its own grain does not dominate the error
    let w = 717, hgt = 330; let s = Float(hgt) / 2 / tan(Float.pi / 6); var rows: [[String: Any]] = []; var sheet: [UInt8] = []; var traceSeconds = 0.0
    var oursAll = Data(), referenceAll = Data()
    let views: [(Float, Float, Float, Float, Float)] = [(10.5, 13.3, 0, 0.6, 0.0), (25.7, 21.9, 0, 3.4, 0.05), (37.2, 30.4, 0, -1.9, -0.05), (50.3, 20.6, 4, 2.9, -0.25), (58.6, 6.2, 0, 2.2, 0.1), (5.3, 34.1, 0, -0.5, 0.15)]
    for v in views {
        let cam = ViewCamera(eye: SIMD3(v.0 * UNIT, v.1 * UNIT, v.2 * UNIT), yaw: v.3, pitchUp: v.4); let t0 = Date()
        let reference = tone(pt.render(origin: cam.eye, fwd: cam.forward, right: cam.right, up: simd_cross(cam.right, cam.forward), width: w, height: hgt, xs: s, ys: s, xc: Float(w) / 2 - 0.5, yc: Float(hgt) / 2 - 0.5, spp: referenceSpp, depth: false), exposure: exposure, channels: 3)
        let seconds = Date().timeIntervalSince(t0); traceSeconds += seconds
        let ours = try renderer.capture(camera: cam, width: w, height: hgt, xs: s, ys: s, xc: Float(w) / 2 - 0.5, yc: Float(hgt) / 2 - 0.5)
        oursAll.append(contentsOf: ours); referenceAll.append(contentsOf: reference)
        var abs = 0.0, sq = 0.0; for i in 0..<reference.count { let d = Double(reference[i]) - Double(ours[i]); abs += Swift.abs(d); sq += d * d }
        let mae = abs / Double(reference.count), psnr = 10 * log10(255 * 255 / max(sq / Double(reference.count), 1e-9))
        rows.append(["eyeMetres": [v.0, v.1, v.2], "yaw": v.3, "meanAbsoluteError": mae, "psnr": psnr, "rayTraceSeconds": seconds])
        for y in 0..<hgt { sheet += reference[(y * w * 3)..<((y + 1) * w * 3)]; sheet += ours[(y * w * 3)..<((y + 1) * w * 3)] }
    }
    writePNG(sheet, width: 2 * w, height: hgt * views.count, to: outDir.appendingPathComponent("sheet-raytraced_ours.png"))
    try oursAll.write(to: outDir.appendingPathComponent("ours-mac.rgb")); try referenceAll.write(to: outDir.appendingPathComponent("raytraced-reference.rgb"))
    func pose(_ c: ViewCamera) -> [String: Any] { ["origin": [c.eye.x, c.eye.y, c.eye.z], "angles": [-c.pitchUp * 180 / .pi, c.yaw * 180 / .pi, 0]] }
    let posesFile: [String: Any] = ["eyeHeight": 0, "viewRows": 152, "pixelAspect": 1, "capture": ["width": w, "height": hgt, "fov": 60],
        "poses": views.map { pose(ViewCamera(eye: SIMD3($0.0 * UNIT, $0.1 * UNIT, $0.2 * UNIT), yaw: $0.3, pitchUp: $0.4)) }, "path": path.map(pose)]
    try JSONSerialization.data(withJSONObject: posesFile).write(to: outDir.appendingPathComponent("bighall-poses.json"))
    let perFrame = traceSeconds / Double(views.count); let native = perFrame * Double(2868 * 1320) / Double(w * hgt)
    let mae = rows.map { $0["meanAbsoluteError"] as! Double }.reduce(0, +) / Double(rows.count)
    let result: [String: Any] = ["kind": "jsnow-big-scene-mac", "device": device.name, "scene": "synthetic hall, \(pt.boxCount) boxes, \(pt.lightCount) lamps + sky, 3 bounces",
        "cells": pack.cells.count, "packageBytes": (try? FileManager.default.attributesOfItem(atPath: url.path)[.size] as? Int) ?? 0, "samplesPerPixel": spp, "referenceSamplesPerPixel": referenceSpp,
        "prepareSeconds": h["prepareSeconds"] ?? 0, "storedViewSpeed": speed, "comparison": rows, "meanAbsoluteError": mae, "gateMaxMeanAbsoluteError": 6.0, "pictureGatePassed": mae <= 6.0,
        "rayTraceSecondsPerFrameAt717x330": perFrame, "rayTraceSecondsPerFrameAt2868x1320Estimated": native, "rayTraceSecondsPerFrameAt2868x1320At64SamplesEstimated": native * 64 / Double(referenceSpp),
        "scope": "synthetic static scene made for this test; not a game, not AAA content, not the phone; error includes ray-tracing noise in both pictures"]
    try JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys]).write(to: outDir.appendingPathComponent("big-scene.json"))
    print(String(data: try JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys]), encoding: .utf8)!)
}

final class KeyView: MTKView {
    var keys = Set<UInt16>()
    override var acceptsFirstResponder: Bool { true }
    override func keyDown(with event: NSEvent) { keys.insert(event.keyCode) }
    override func keyUp(with event: NSEvent) { keys.remove(event.keyCode) }
}
final class Viewer: NSObject, MTKViewDelegate, NSApplicationDelegate {
    let renderer: CellRenderer; var cam: ViewCamera; var last = CACurrentMediaTime(); var frames = 0; var mark = CACurrentMediaTime(); var gpu = 0.0; let lock = NSLock(); weak var window: NSWindow?
    init(renderer: CellRenderer) { self.renderer = renderer; cam = ViewCamera(eye: renderer.pack.eye, yaw: 0, pitchUp: 0) }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {}
    func draw(in view: MTKView) {
        let now = CACurrentMediaTime(); let dt = Float(min(now - last, 0.05)); last = now; let k = (view as? KeyView)?.keys ?? []
        if k.contains(123) { cam.yaw += 1.8 * dt }; if k.contains(124) { cam.yaw -= 1.8 * dt }
        if k.contains(126) { cam.pitchUp = min(1.2, cam.pitchUp + dt) }; if k.contains(125) { cam.pitchUp = max(-1.2, cam.pitchUp - dt) }
        let f = SIMD3<Float>(cos(cam.yaw), sin(cam.yaw), 0), r = SIMD3<Float>(sin(cam.yaw), -cos(cam.yaw), 0); var step = SIMD3<Float>(0, 0, 0)
        if k.contains(13) { step += f }; if k.contains(1) { step -= f }; if k.contains(2) { step += r }; if k.contains(0) { step -= r }
        if k.contains(14) { step.z += 1 }; if k.contains(12) { step.z -= 1 }
        let next = cam.eye + step * (6 * UNIT * dt); if renderer.pack.isOpen(next) { cam.eye = next }
        renderer.prefetch(around: cam.eye)
        guard let drawable = view.currentDrawable, let pass = view.currentRenderPassDescriptor, let cb = renderer.queue.makeCommandBuffer(), let enc = cb.makeRenderCommandEncoder(descriptor: pass) else { return }
        let w = Float(view.drawableSize.width), h = Float(view.drawableSize.height); let s = (h / 2) / tan(Float.pi / 6)
        try? renderer.encode(enc, vp: cam.matrix(width: w, height: h, xs: s, ys: s, xc: w / 2 - 0.5, yc: h / 2 - 0.5), eye: cam.eye, format: view.colorPixelFormat, wait: false)
        enc.endEncoding(); cb.addCompletedHandler { [weak self] c in self?.lock.lock(); self?.gpu += c.gpuEndTime - c.gpuStartTime; self?.lock.unlock() }
        cb.present(drawable); cb.commit(); frames += 1
        if now - mark >= 1 {
            lock.lock(); let g = gpu; gpu = 0; lock.unlock()
            window?.title = String(format: "JSNOW big scene   %d frames/s   GPU %.2f ms/frame   %d x %d   W A S D move, arrows turn, Q/E down/up", frames, g / Double(max(frames, 1)) * 1000, Int(w), Int(h))
            frames = 0; mark = now
        }
    }
}

let args = CommandLine.arguments
guard args.count >= 3, let device = MTLCreateSystemDefaultDevice() ?? MTLCopyAllDevices().first else { print("usage: bigscene prepare PACK [spp] [face] | bench PACK OUTDIR | view PACK"); exit(2) }
do {
    switch args[1] {
    case "prepare": try prepare(URL(fileURLWithPath: args[2]), spp: args.count > 3 ? Int(args[3]) ?? 64 : 64, face: args.count > 4 ? Int(args[4]) ?? 256 : 256, device: device)
    case "bench": try bench(URL(fileURLWithPath: args[2]), URL(fileURLWithPath: args[3]), device: device)
    case "view":
        let viewer = Viewer(renderer: try CellRenderer(device: device, pack: try Pack(url: URL(fileURLWithPath: args[2])))); let app = NSApplication.shared; app.setActivationPolicy(.regular); app.delegate = viewer
        let window = NSWindow(contentRect: NSRect(x: 60, y: 120, width: 1280, height: 640), styleMask: [.titled, .closable, .resizable, .miniaturizable], backing: .buffered, defer: false)
        let view = KeyView(frame: window.contentView!.bounds, device: device); view.colorPixelFormat = .bgra8Unorm; view.depthStencilPixelFormat = .depth32Float; view.clearDepth = 1
        view.clearColor = viewer.renderer.pack.background
        view.preferredFramesPerSecond = 120; view.delegate = viewer; window.contentView = view; viewer.window = window; window.title = "JSNOW big scene"
        window.makeKeyAndOrderFront(nil); window.makeFirstResponder(view); app.activate(ignoringOtherApps: true); app.run()
    default: print("unknown command"); exit(2)
    }
} catch { print("ERROR \(error)"); exit(1) }
