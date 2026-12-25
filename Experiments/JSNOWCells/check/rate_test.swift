// Tries Rate.swift and the smear's shaders (Playback.source: sm_smear, sm_lay against pb_blur) on this machine's own graphics chip. usage: rate_test PLAYBACK.metal
import Foundation
import Metal
import simd

struct MB { var ahead, right, up, way, size: SIMD4<Float> }
struct SMU { var used, even: SIMD4<Float> }
func end(_ s: String) -> Never { print(s); exit(0) }
guard let dev = MTLCreateSystemDefaultDevice(), let q = dev.makeCommandQueue() else { end("no graphics chip") }
print("chip:", dev.name, "apple4 to 9:", [MTLGPUFamily.apple4, .apple5, .apple6, .apple7, .apple8, .apple9].map { dev.supportsFamily($0) }, "rate maps:", dev.supportsRasterizationRateMap(layerCount: 1))
let W = 2868, H = 1320
let mine = """

struct TV { float4 position [[position]]; float2 e; };
vertex TV t_vert(uint v [[vertex_id]]) { TV o; o.position = float4(v == 1 ? 3.0 : -1.0, v == 2 ? 3.0 : -1.0, 0.5, 1.0); o.e = o.position.xy; return o; }
fragment float4 t_where(TV in [[stage_in]]) { return float4(in.e, in.position.xy); }
struct TD { half4 c [[color(0)]]; float d [[depth(any)]]; };
// (a road below, a wall on the right, sky: with fine stripes and spots on them)
static float4 t_scene(float2 e) { float3 d = float3(1.0, -e.x * 0.7496, e.y * 0.345); float h = d.z < 0.0 ? -d.z / 1.9 : 0.0; if (d.y < 0.0) h = max(h, -d.y / 6.0); else h = max(h, d.y / 14.0); float3 p = h > 0.0 ? d / h : d * 1000.0;
    float s = 0.5 + 0.25 * sin(p.x * 9.0) * sin(p.y * 11.0 + p.z * 13.0) + 0.2 * sin(e.x * 900.0) * sin(e.y * 400.0); return float4(s, 0.5 * s + 0.2, 0.7 - 0.5 * s, h); }
fragment TD t_draw(TV in [[stage_in]]) { float4 c = t_scene(in.e); TD o; o.c = half4(half3(c.rgb), 1.0h); float z = 1.0 - c.a * 0.3048; o.d = 0.2 + 0.8 * z; return o; }
"""
let text = (try? String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8)) ?? ""
let lib: MTLLibrary; do { lib = try dev.makeLibrary(source: text + mine, options: nil) } catch { end("shaders: \(error)") }
func tex(_ f: MTLPixelFormat, _ w: Int, _ h: Int) -> MTLTexture { let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: f, width: w, height: h, mipmapped: false); d.usage = [.renderTarget, .shaderRead]; d.storageMode = .shared; if f == .depth32Float { d.storageMode = .private }; return dev.makeTexture(descriptor: d)! }
func pipe(_ v: String, _ f: String, _ c: MTLPixelFormat, deep: Bool = false) -> MTLRenderPipelineState { let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: v); d.fragmentFunction = lib.makeFunction(name: f); d.colorAttachments[0].pixelFormat = c; if deep { d.depthAttachmentPixelFormat = .depth32Float }; do { return try dev.makeRenderPipelineState(descriptor: d) } catch { end("pipeline \(f): \(error)") } }
let always: MTLDepthStencilState = { let d = MTLDepthStencilDescriptor(); d.depthCompareFunction = .always; d.isDepthWriteEnabled = true; return dev.makeDepthStencilState(descriptor: d)! }()
let sampler: MTLSamplerState = { let d = MTLSamplerDescriptor(); d.minFilter = .linear; d.magFilter = .linear; d.sAddressMode = .clampToEdge; d.tAddressMode = .clampToEdge; return dev.makeSamplerState(descriptor: d)! }()
func run(_ name: String, _ work: (MTLCommandBuffer) -> Void) { let d = MTLCommandBufferDescriptor(); d.errorOptions = .encoderExecutionStatus; let cb = q.makeCommandBuffer(descriptor: d)!; work(cb); cb.commit(); cb.waitUntilCompleted(); if cb.status != .completed { print(name, "FAILED:", cb.error.map { "\($0)" } ?? "?") } }
let rate: RoadRate? = RoadRate(device: dev, wide: W, high: H); if rate == nil { print("no maps here: only the even way is tried") }
print("maps:", rate?.says ?? "none", rate?.steps.map { String(format: "%.3f of the pixels, moved %.3f %.3f", $0.share, $0.shift.x, $0.shift.y) } ?? [])
func pass(_ cb: MTLCommandBuffer, _ to: MTLTexture, _ deep: MTLTexture?, _ step: RoadRate.Step?, _ use: (Int, Int)?, _ p: MTLRenderPipelineState, _ more: (MTLRenderCommandEncoder) -> Void) {
    let rp = MTLRenderPassDescriptor(); rp.colorAttachments[0].texture = to; rp.colorAttachments[0].loadAction = .clear; rp.colorAttachments[0].storeAction = .store; rp.colorAttachments[0].clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0)
    if let d = deep { rp.depthAttachment.texture = d; rp.depthAttachment.loadAction = .clear; rp.depthAttachment.storeAction = .store }
    if let s = step { rp.rasterizationRateMap = s.map }; if let u = use { rp.renderTargetWidth = u.0; rp.renderTargetHeight = u.1 }
    guard let e = cb.makeRenderCommandEncoder(descriptor: rp) else { print("no encoder"); return }; e.setCullMode(.none); if deep != nil { e.setDepthStencilState(always) }
    if let s = step { e.setViewport(MTLViewport(originX: Double(s.shift.x), originY: Double(s.shift.y), width: Double(W), height: Double(H), znear: 0, zfar: 1)) } else if let u = use { e.setViewport(MTLViewport(originX: 0, originY: 0, width: Double(u.0), height: Double(u.1), znear: 0, zfar: 1)) }
    e.setRenderPipelineState(p); more(e); e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); e.endEncoding()
}
func bytes(_ t: MTLTexture) -> [UInt8] { var b = [UInt8](repeating: 0, count: t.width * t.height * 4); t.getBytes(&b, bytesPerRow: t.width * 4, from: MTLRegionMake2D(0, 0, t.width, t.height), mipmapLevel: 0); return b }
func apart(_ a: [UInt8], _ b: [UInt8], _ x: Range<Int>, _ y: Range<Int>) -> String { var sum = 0, most = 0, n = 0; for j in y { for i in x { for c in 0..<3 { let d = abs(Int(a[(j * W + i) * 4 + c]) - Int(b[(j * W + i) * 4 + c])); sum += d; most = max(most, d); n += 1 } } }; return String(format: "mean %.3f most %d", Double(sum) / Double(max(n, 1)), most) }
// 1. where things come to lie, in a texture larger than the small picture
if let s = rate?.steps.last {
    let t = tex(.rgba32Float, W, H), p = pipe("t_vert", "t_where", .rgba32Float)
    for (name, use) in [("a larger texture", nil as (Int, Int)?), ("a larger texture, its part named", (s.wide, s.high))] {
        run(name) { cb in pass(cb, t, nil, s, use, p) { _ in } }
        var v = [SIMD4<Float>](repeating: .zero, count: W * H); t.getBytes(&v, bytesPerRow: W * 16, from: MTLRegionMake2D(0, 0, W, H), mipmapLevel: 0)
        let back = s.back.contents().bindMemory(to: Float.self, capacity: s.wide + s.high); var worst: Float = 0, worstAt = (0, 0), logical: Float = 0, physical: Float = 0, outside = 0
        for y in stride(from: 0, to: s.high, by: 7) { for x in stride(from: 0, to: s.wide, by: 5) { let c = v[y * W + x]; let lx: Float = (c.x * 0.5 + 0.5) * Float(W), ly: Float = (0.5 - c.y * 0.5) * Float(H); let d: Float = max(abs(lx - back[x]), abs(ly - back[s.wide + y])); if d > worst { worst = d; worstAt = (x, y) }
            logical = max(logical, max(abs(c.z - lx - s.shift.x), abs(c.w - ly - s.shift.y))); physical = max(physical, max(abs(c.z - Float(x) - 0.5), abs(c.w - Float(y) - 0.5))) } }
        for y in stride(from: 0, to: H, by: 9) { for x in stride(from: 0, to: W, by: 9) where x >= s.wide || y >= s.high { if v[y * W + x] != .zero { outside += 1 } } }
        print("\(name): the table is off by \(worst) of the frame's pixels at most (at \(worstAt)); [[position]] is off the frame's own by \(logical), off the small picture's by \(physical); written outside: \(outside)")
    }
}
// 2. the smear: the old way for every pixel against the new one
let straight = tex(.bgra8Unorm, W, H), deepA = tex(.depth32Float, W, H), small = tex(.bgra8Unorm, W, H), deepB = tex(.depth32Float, W, H), smeared = tex(.bgra8Unorm, W, H), out1 = tex(.bgra8Unorm, W, H), out2 = tex(.bgra8Unorm, W, H)
let draw = pipe("t_vert", "t_draw", .bgra8Unorm, deep: true), old = pipe("pb_full", "pb_blur", .bgra8Unorm), smear = pipe("pb_full", "sm_smear", .bgra8Unorm), lay = pipe("pb_full", "sm_lay", .bgra8Unorm)
run("whole") { cb in pass(cb, straight, deepA, nil, nil, draw) { _ in } }
for (open, k, scale) in [(Float(0), -1, Float(1)), (0.27, -1, 1), (0.27, 2, 1), (0.05, 0, 1), (0.5, 3, 1), (0, 3, 1), (0.27, -1, 0.62)] {
    let s: RoadRate.Step? = k >= 0 ? rate?.steps[k] : nil; if k >= 0 && s == nil { continue }
    let r = SIMD3<Float>(0, -0.7496, 0), u = SIMD3<Float>(0, 0, 0.345); var mb = MB(ahead: SIMD4<Float>(1, 0, 0, 0.1), right: SIMD4<Float>(r, 1 / simd_length_squared(r)), up: SIMD4<Float>(u, 1 / simd_length_squared(u)), way: SIMD4<Float>(open, 0, 0, 1.9), size: SIMD4<Float>(Float(W), Float(H), Float(W) * 0.04, 3.28084))
    let use: (Int, Int) = s.map { ($0.wide, $0.high) } ?? (Int(Float(W) * scale) / 2 * 2, Int(Float(H) * scale) / 2 * 2)
    var sm = SMU(used: SIMD4<Float>(Float(use.0), Float(use.1), 1 / Float(W), 1 / Float(H)), even: SIMD4<Float>(Float(use.0) / Float(W), Float(use.1) / Float(H), s == nil ? 1 : 0, 0)); let none = dev.makeBuffer(length: 64)!
    run("old") { cb in pass(cb, out1, nil, nil, nil, old) { e in e.setFragmentBytes(&mb, length: MemoryLayout<MB>.stride, index: 1); e.setFragmentTexture(straight, index: 0); e.setFragmentTexture(deepA, index: 1); e.setFragmentSamplerState(sampler, index: 0) } }
    run("new") { cb in
        pass(cb, small, deepB, s, s == nil ? use : nil, draw) { _ in }
        pass(cb, smeared, nil, nil, use, smear) { e in e.setFragmentBytes(&mb, length: MemoryLayout<MB>.stride, index: 1); e.setFragmentBytes(&sm, length: 32, index: 2); var still = [Float](repeating: 0, count: 16); e.setFragmentBytes(&still, length: 64, index: 5); e.setFragmentBuffer(s?.forward ?? none, offset: 0, index: 3); e.setFragmentBuffer(s?.back ?? none, offset: 0, index: 4); e.setFragmentTexture(small, index: 0); e.setFragmentTexture(deepB, index: 1); e.setFragmentSamplerState(sampler, index: 0) }
        pass(cb, out2, nil, nil, nil, lay) { e in e.setFragmentBytes(&mb, length: MemoryLayout<MB>.stride, index: 1); e.setFragmentBytes(&sm, length: 32, index: 2); e.setFragmentBuffer(s?.forward ?? none, offset: 0, index: 3); e.setFragmentTexture(smeared, index: 0); e.setFragmentSamplerState(sampler, index: 0) } }
    let a = bytes(out1), b = bytes(out2); print("shutter \(open) m, map \(k), scale \(scale): middle", apart(a, b, 1450..<2000, 330..<620), "| left edge", apart(a, b, 0..<400, 300..<900), "| road at the bottom", apart(a, b, 900..<1900, 1000..<1320), "| all", apart(a, b, 0..<W, 0..<H))
}
