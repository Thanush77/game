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

/// The car: a planar bicycle model with load transfer, tyre forces that saturate at the grip limit, rear-wheel drive sharing
/// the rear tyres' grip, aero drag and downforce (a GT3 car: 1320 kg, about 400 kW). Metres, seconds, radians.
final class DriveCar {
    var pos = SIMD2<Float>(0, 0); var z: Float = 0; var yaw: Float = 0
    var u: Float = 0, v: Float = 0, r: Float = 0             // forward and leftward speed (body frame), yaw rate
    var steer: Float = 0, ax: Float = 0, ay: Float = 0, pitch: Float = 0, roll: Float = 0, hit: Float = 0, spin: Float = 0
    var throttle: Float = 0, brake: Float = 0, slide: Float = 0
    let m: Float = 1320, iz: Float = 2100, a: Float = 1.30, b: Float = 1.38, h: Float = 0.44, g: Float = 9.81
    let mu: Float = 1.02, cf: Float = 95_000, cr: Float = 112_000, power: Float = 410_000, driveMax: Float = 9_200, brakeMax: Float = 13_500
    let cdA: Float = 0.55, clA: Float = 1.9
    var speedKmh: Float { abs(u) * 3.6 }
    var gear: Int { let s = abs(u); return u < -0.3 ? -1 : s < 0.5 ? 0 : min(6, 1 + Int(s / 13)) }

    func step(_ dt: Float, throttleIn: Float, brakeIn: Float, steerIn: Float) {
        throttle = throttleIn; brake = brakeIn
        let L = a + b
        let maxSteer: Float = 0.52 / (1 + abs(u) / 16)
        let target = max(-1, min(1, steerIn)) * maxSteer
        steer += max(-2.4 * dt, min(2.4 * dt, target - steer))
        let down = 0.5 * 1.225 * clA * u * u
        let dFz = m * ax * h / L
        let fzf0: Float = m * g * b / L + down * 0.45 - dFz, fzr0: Float = m * g * a / L + down * 0.55 + dFz
        let fzf: Float = max(600, fzf0), fzr: Float = max(600, fzr0)
        var drive: Float = 0, brakeF: Float = 0
        if brakeIn > 0.1 && u < 0.8 && throttleIn < 0.1 {            // held brake at a standstill: reverse
            drive = u > -8 ? -4_500 * brakeIn : 0
        } else {
            drive = throttleIn * min(driveMax, power / max(abs(u), 3))
            brakeF = brakeIn * brakeMax * (u >= 0 ? 1 : -1) * min(1, abs(u) / 0.4)
        }
        let rolling: Float = 190 * (u >= 0 ? 1 : -1) * min(1, abs(u) / 0.3)
        let dragF: Float = 0.5 * 1.225 * cdA * u * abs(u); let fx: Float = drive - brakeF - dragF - rolling
        let denom = max(abs(u), 2.5)
        let dir: Float = u >= 0 ? 1 : -1
        let af: Float = atan2(v + a * r, denom) - steer * dir; let ar: Float = atan2(v - b * r, denom)
        let fyfMax = mu * fzf, fyrBase = mu * fzr
        let rearX = drive + brakeF * 0.38
        let left: Float = max(fyrBase * fyrBase - rearX * rearX, 0); let fyrMax: Float = max(sqrt(left), 0.25 * fyrBase)
        let fyf: Float = -fyfMax * tanh(cf * af / fyfMax); let fyr: Float = -fyrMax * tanh(cr * ar / fyrMax)
        let du: Float = (fx - fyf * sin(steer)) / m + v * r
        let dv: Float = (fyf * cos(steer) + fyr) / m - u * r
        let dr: Float = (a * fyf * cos(steer) - b * fyr) / iz
        u += du * dt; v += dv * dt; r += dr * dt
        if abs(u) < 4 {                                              // slow: the car follows its wheels (no slip maths near zero speed)
            let w = 1 - abs(u) / 4; r = r * (1 - w) + (u * tan(steer) / L) * w; v *= (1 - w * min(1, 10 * dt))
        }
        if abs(u) < 0.25 && throttleIn < 0.05 && brakeIn < 0.05 { u *= max(0, 1 - 3 * dt) }
        ax = ax + ((fx / m) - ax) * min(1, dt * 8); ay = ay + ((dv + u * r) - ay) * min(1, dt * 8)
        let slip: Float = abs(atan2(v, max(abs(u), 1))) * 4; let spinUp: Float = max(0, abs(rearX) / max(fyrBase, 1) - 0.9) * 2; slide = min(1, slip + spinUp)
        let c: Float = cos(yaw), s: Float = sin(yaw); let vx: Float = c * u - s * v, vy: Float = s * u + c * v
        pos += SIMD2<Float>(vx, vy) * dt; yaw += r * dt
        spin += u / 0.384 * dt; if spin > 1000 || spin < -1000 { spin = spin.truncatingRemainder(dividingBy: 2 * .pi) }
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
    struct CU { var vp: simd_float4x4; var model: simd_float4x4; var eye: SIMD4<Float>; var sun: SIMD4<Float>; var sunIrr: SIMD4<Float>; var sky: SIMD4<Float>; var skyMap: SIMD4<Float>; var fog: SIMD4<Float> }
    struct SkyU { var inv: simd_float4x4; var eye: SIMD4<Float>; var skyMap: SIMD4<Float> }
    struct ShadowU { var vp: simd_float4x4; var centre: SIMD4<Float>; var size: SIMD4<Float> }
    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct CU { float4x4 vp; float4x4 model; float4 eye; float4 sun; float4 sunIrr; float4 sky; float4 skyMap; float4 fog; };
    struct CM { float4 base; float4 emit; float4 params; };
    struct CIn { float3 pos [[attribute(0)]]; float3 nrm [[attribute(1)]]; float2 uv [[attribute(2)]]; };
    struct CV { float4 position [[position]]; float3 world; float3 nrm; float2 uv; };
    vertex CV car_vert(CIn in [[stage_in]], constant CU &u [[buffer(1)]]) {
        CV o; float4 w = u.model * float4(in.pos, 1.0); o.world = w.xyz; o.position = u.vp * w;
        o.nrm = normalize((u.model * float4(in.nrm, 0.0)).xyz); o.uv = in.uv; return o;
    }
    static float3 tone(float3 x) {
        x = clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
        return select(1.055 * pow(max(x, float3(0.0031308)), float3(1.0 / 2.4)) - 0.055, 12.92 * x, x <= float3(0.0031308));
    }
    static float3 skyAt(texture2d<float> sky, sampler s, float3 d, float4 map, float lod) {
        float az = atan2(d.y, d.x); float el = asin(clamp(d.z, -1.0, 1.0));
        float2 uv = float2(fract(map.x - (az - map.y) / 6.2831853), clamp(0.5 - el / 3.14159265, 0.001, 0.999));
        float3 c = sky.sample(s, uv, level(lod)).rgb; return pow(c, float3(2.2)) * 1.5;
    }
    fragment half4 car_frag(CV in [[stage_in]], constant CU &u [[buffer(1)]], constant CM &m [[buffer(2)]],
                            texture2d<float> tex [[texture(0)]], texture2d<float> sky [[texture(1)]], sampler s [[sampler(0)]]) {
        float4 a = m.base; if (m.params.w > 0.5) a *= tex.sample(s, in.uv);
        float metal = m.params.x, rough = clamp(m.params.y, 0.03, 1.0); int kind = int(m.params.z + 0.5);
        float3 n = normalize(in.nrm); float3 v = normalize(u.eye.xyz - in.world); if (dot(n, v) < 0.0) n = -n;
        float3 l = -u.sun.xyz; float ndl = max(dot(n, l), 0.0); float ndv = max(dot(n, v), 0.001); float shade = u.sunIrr.w;
        float3 h = normalize(l + v); float ndh = max(dot(n, h), 0.0);
        float3 amb = mix(float3(0.05, 0.045, 0.04), u.sky.rgb, n.z * 0.5 + 0.5);
        float3 r = reflect(-v, n); r.z = max(r.z, 0.02);
        bool haveSky = u.skyMap.z > 0.5;
        float3 env = haveSky ? skyAt(sky, s, normalize(r), u.skyMap, rough * 7.0) : u.sky.rgb;
        float3 f0 = mix(float3(0.04), a.rgb, metal);
        float3 F = f0 + (1.0 - f0) * pow(1.0 - ndv, 5.0);
        float al = rough * rough; float d = al * al / (3.14159 * pow(ndh * ndh * (al * al - 1.0) + 1.0, 2.0));
        float3 c = a.rgb * (1.0 - metal) * (amb + u.sunIrr.rgb * ndl * shade / 3.14159);
        c += F * env * (1.0 - rough * 0.6) + F * min(d, 60.0) * u.sunIrr.rgb * ndl * shade * 0.25;
        if (kind == 1) {          // paint: a clear coat over the base, sharp reflections of the sky and sun
            float fc = 0.04 + 0.96 * pow(1.0 - ndv, 5.0);
            float3 envc = haveSky ? skyAt(sky, s, normalize(r), u.skyMap, 0.0) : u.sky.rgb;
            float ac = 0.0009; float dc = ac / (3.14159 * pow(ndh * ndh * (ac - 1.0) + 1.0, 2.0));
            c = c * (1.0 - fc) + fc * envc + fc * min(dc, 400.0) * u.sunIrr.rgb * ndl * shade * 0.25;
        } else if (kind == 2) {   // glass: dark cabin seen through, the sky in it
            c = float3(0.012, 0.012, 0.014) * (1.0 - F.x) + max(F.x, 0.06) * env;
        }
        if (kind == 3) c += m.emit.rgb * 9.0;                      // lights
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
        float2 uv = float2(fract(u.skyMap.x - (az - u.skyMap.y) / 6.2831853), clamp(0.5 - el / 3.14159265, 0.001, 0.999));
        return half4(half3(sky.sample(s, uv, level(0.0)).rgb), 1.0h);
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
    """
    let device: MTLDevice; private let library: MTLLibrary
    private var vertices: MTLBuffer?; private var indices: MTLBuffer?; private var parts: [Part] = []; private var mats: [Mat] = []; private var brakeMats: Set<Int> = []; private var textures: [Int: MTLTexture] = [:]
    private(set) var sky: MTLTexture?; private(set) var skyMap = SIMD4<Float>(0, 0, 0, 0)
    private var pipes: [String: MTLRenderPipelineState] = [:]
    private let depthOn: MTLDepthStencilState, depthTest: MTLDepthStencilState, sampler: MTLSamplerState, white: MTLTexture
    private(set) var carTriangles = 0; private(set) var hasCar = false
    /// 0 to 1: how hard the brake is pressed; the brake lights flare with it.
    var brakeGlow: Float = 0
    var carLength: Float = 4.4, carWidth: Float = 2.0

    init(device: MTLDevice, folder: URL) throws {
        self.device = device; library = try device.makeLibrary(source: DriveRenderer.source, options: nil)
        let d1 = MTLDepthStencilDescriptor(); d1.depthCompareFunction = .lessEqual; d1.isDepthWriteEnabled = true
        let d2 = MTLDepthStencilDescriptor(); d2.depthCompareFunction = .lessEqual; d2.isDepthWriteEnabled = false
        let sd = MTLSamplerDescriptor(); sd.minFilter = .linear; sd.magFilter = .linear; sd.mipFilter = .linear; sd.sAddressMode = .repeat; sd.tAddressMode = .clampToEdge; sd.maxAnisotropy = 4
        let wd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm, width: 1, height: 1, mipmapped: false)
        guard let a = device.makeDepthStencilState(descriptor: d1), let b = device.makeDepthStencilState(descriptor: d2), let s = device.makeSamplerState(descriptor: sd), let w = device.makeTexture(descriptor: wd) else { throw PackError(description: "drive: Metal states") }
        let one: [UInt8] = [255, 255, 255, 255]; w.replace(region: MTLRegionMake2D(0, 0, 1, 1), mipmapLevel: 0, withBytes: one, bytesPerRow: 4)
        depthOn = a; depthTest = b; sampler = s; white = w
        let loader = MTKTextureLoader(device: device)
        // the backdrop: kept as it was saved (sRGB values), so the sky shader writes it straight to the screen
        let skyURL = folder.appendingPathComponent("sky.jpg"), skyJSON = folder.appendingPathComponent("sky.json")
        if FileManager.default.fileExists(atPath: skyURL.path), let jd = try? Data(contentsOf: skyJSON), let j = try? JSONSerialization.jsonObject(with: jd) as? [String: Any] {
            let size = (j["size"] as? [NSNumber] ?? []).map { $0.floatValue }; let px = (j["sunPixel"] as? [NSNumber] ?? []).map { $0.floatValue }
            let az = ((j["sunAzimuthDeg"] as? NSNumber)?.floatValue ?? 0) * .pi / 180
            if size.count == 2, px.count == 2, size[0] > 0 {
                sky = try? loader.newTexture(URL: skyURL, options: [.SRGB: false, .generateMipmaps: true, .textureStorageMode: NSNumber(value: MTLStorageMode.private.rawValue)])
                if sky != nil { skyMap = SIMD4((px[0] + 0.5) / size[0], az, 1, 0) }
            }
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
                if let ws = j["wheels"] as? [[String: Any]], ws.count == 4 {
                    var cs: [SIMD3<Float>] = []
                    for w in ws { let c = (w["centre"] as? [NSNumber] ?? []).map { $0.floatValue }; if c.count == 3 { cs.append(SIMD3(c[0], c[1], c[2])) } }
                    if cs.count == 4 { wheelCentres = cs }; wheelRadius = (ws[0]["radius"] as? NSNumber)?.floatValue ?? wheelRadius
                }
                for (k, mj) in (j["materials"] as? [[String: Any]] ?? []).enumerated() {
                    let base = (mj["base"] as? [NSNumber] ?? []).map { $0.floatValue }, emit = (mj["emit"] as? [NSNumber] ?? []).map { $0.floatValue }
                    let kindName = mj["kind"] as? String ?? "plain"
                    let kind: Float = kindName == "paint" ? 1 : kindName == "glass" ? 2 : kindName == "light" ? 3 : kindName == "tyre" ? 4 : 0
                    var hasTex: Float = 0
                    if let tn = mj["texture"] as? String, let t = try? loader.newTexture(URL: folder.appendingPathComponent("car/" + tn), options: [.SRGB: true, .generateMipmaps: true, .textureStorageMode: NSNumber(value: MTLStorageMode.private.rawValue)]) { textures[k] = t; hasTex = 1 }
                    var rough = (mj["rough"] as? NSNumber)?.floatValue ?? 0.5
                    if kind == 4 { rough = max(rough, 0.82) }
                    var bc = SIMD3<Float>(base.count > 0 ? base[0] : 0.5, base.count > 1 ? base[1] : 0.5, base.count > 2 ? base[2] : 0.5)
                    var metal = (mj["metal"] as? NSNumber)?.floatValue ?? 0
                    if kind == 1 { bc = SIMD3(0.006, 0.006, 0.007); metal = 0; rough = 0.35 }       // SALTLINE GT3: deep black under the clear coat, not chrome
                    if kind == 3, ((mj["name"] as? String) ?? "").lowercased().contains("brake") { brakeMats.insert(k) }
                    mats.append(Mat(base: SIMD4(bc, 1),
                                    emit: SIMD4(emit.count > 0 ? emit[0] : 0, emit.count > 1 ? emit[1] : 0, emit.count > 2 ? emit[2] : 0, 0),
                                    params: SIMD4(metal, rough, kind, hasTex)))
                }
                if let bnd = j["bounds"] as? [[NSNumber]], bnd.count == 2, bnd[0].count == 3, bnd[1].count == 3 {
                    carLength = bnd[1][0].floatValue - bnd[0][0].floatValue; carWidth = min(2.1, bnd[1][1].floatValue - bnd[0][1].floatValue)
                }
                hasCar = vertices != nil && indices != nil && !mats.isEmpty; carTriangles = ni / 3
            }
        }
        NSLog("CELLS DRIVE car=%@ triangles=%lld materials=%lld", hasCar ? "yes" : "no", Int64(carTriangles), Int64(mats.count))
    }

    private func pipe(_ name: String, _ format: MTLPixelFormat, blend: Bool = false, vertexLayout: Bool = false) throws -> MTLRenderPipelineState {
        let key = "\(name)-\(format.rawValue)"; if let p = pipes[key] { return p }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: name + "_vert"); d.fragmentFunction = library.makeFunction(name: name + "_frag")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        if vertexLayout {
            let vd = MTLVertexDescriptor()
            vd.attributes[0].format = .float3; vd.attributes[0].offset = 0; vd.attributes[0].bufferIndex = 0
            vd.attributes[1].format = .float3; vd.attributes[1].offset = 12; vd.attributes[1].bufferIndex = 0
            vd.attributes[2].format = .float2; vd.attributes[2].offset = 24; vd.attributes[2].bufferIndex = 0
            vd.layouts[0].stride = 32; vd.layouts[0].stepFunction = .perVertex; d.vertexDescriptor = vd
        }
        if blend {
            let a = d.colorAttachments[0]!; a.isBlendingEnabled = true
            a.sourceRGBBlendFactor = .zero; a.destinationRGBBlendFactor = .oneMinusSourceAlpha; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
        }
        let p = try device.makeRenderPipelineState(descriptor: d); pipes[key] = p; return p
    }

    /// The backdrop where the level left the screen empty (depth still at the far plane).
    func encodeSky(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, format: MTLPixelFormat) {
        guard let sky = sky, let p = try? pipe("sky", format) else { return }
        var u = SkyU(inv: vp.inverse, eye: SIMD4(eye, 1), skyMap: skyMap)
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
        enc.setFragmentBytes(&u, length: MemoryLayout<SkyU>.stride, index: 1); enc.setFragmentTexture(sky, index: 0); enc.setFragmentSamplerState(sampler, index: 0)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
    }

    /// The car's soft shadow on the road, then the car.
    func encodeCar(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, model: simd_float4x4, chassis: simd_float4x4, steer: Float, spin: Float, eye: SIMD3<Float>, ground: SIMD3<Float>, yaw: Float,
                   sunTravels: SIMD3<Float>, sunIrradiance: SIMD3<Float>, sunReach: Float, sky: SIMD3<Float>, exposure: Float, fog: SIMD4<Float>, format: MTLPixelFormat) {
        if let sp = try? pipe("shadow", format, blend: true) {
            let shift = SIMD2(sunTravels.x, sunTravels.y) / max(-sunTravels.z, 0.25) * 0.25 * inchesPerMetre        // a little away from the sun
            var su = ShadowU(vp: vp, centre: SIMD4(ground.x + shift.x, ground.y + shift.y, ground.z + 1.2, yaw), size: SIMD4(carLength * 0.56 * inchesPerMetre, carWidth * 0.6 * inchesPerMetre, 0.72, 0))
            enc.setRenderPipelineState(sp); enc.setDepthStencilState(depthTest); enc.setCullMode(.none)
            enc.setVertexBytes(&su, length: MemoryLayout<ShadowU>.stride, index: 1); enc.setFragmentBytes(&su, length: MemoryLayout<ShadowU>.stride, index: 1)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
        }
        guard hasCar, let vb = vertices, let ib = indices, let cp = try? pipe("car", format, vertexLayout: true) else { return }
        var u = CU(vp: vp, model: model, eye: SIMD4(eye, 1), sun: SIMD4(sunTravels, exposure), sunIrr: SIMD4(sunIrradiance, sunReach), sky: SIMD4(sky, 1), skyMap: skyMap, fog: fog)
        enc.setRenderPipelineState(cp); enc.setDepthStencilState(depthOn); enc.setCullMode(.none)
        enc.setVertexBuffer(vb, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<CU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<CU>.stride, index: 1)
        enc.setFragmentTexture(self.sky ?? white, index: 1); enc.setFragmentSamplerState(sampler, index: 0)
        // each wheel turns about its own centre: the front ones by the steering, the rolling parts by the distance driven
        func wheelModel(_ w: Int, _ rolls: Bool) -> simd_float4x4 {
            let c = wheelCentres[w]; let a: Float = w < 2 ? steer : 0; let r: Float = rolls ? spin : 0
            let ca = cos(a), sa = sin(a), cr = cos(r), sr = sin(r)
            let turn = simd_float4x4(rows: [SIMD4<Float>(ca, -sa, 0, 0), SIMD4<Float>(sa, ca, 0, 0), SIMD4<Float>(0, 0, 1, 0), SIMD4<Float>(0, 0, 0, 1)])
            let roll = simd_float4x4(rows: [SIMD4<Float>(cr, 0, sr, 0), SIMD4<Float>(0, 1, 0, 0), SIMD4<Float>(-sr, 0, cr, 0), SIMD4<Float>(0, 0, 0, 1)])
            let to = simd_float4x4(rows: [SIMD4<Float>(1, 0, 0, c.x), SIMD4<Float>(0, 1, 0, c.y), SIMD4<Float>(0, 0, 1, c.z), SIMD4<Float>(0, 0, 0, 1)])
            let back = simd_float4x4(rows: [SIMD4<Float>(1, 0, 0, -c.x), SIMD4<Float>(0, 1, 0, -c.y), SIMD4<Float>(0, 0, 1, -c.z), SIMD4<Float>(0, 0, 0, 1)])
            return chassis * to * turn * roll * back
        }
        var current = -2; var currentSpin = false
        for p in parts where p.count > 0 && p.material < mats.count {
            if p.wheel != current || p.spin != currentSpin {
                current = p.wheel; currentSpin = p.spin
                u.model = p.wheel >= 0 && p.wheel < 4 ? wheelModel(p.wheel, p.spin) : model
                enc.setVertexBytes(&u, length: MemoryLayout<CU>.stride, index: 1)
            }
            var m = mats[p.material]
            if brakeMats.contains(p.material) { m.emit *= 1 + 4 * brakeGlow }
            enc.setFragmentBytes(&m, length: MemoryLayout<Mat>.stride, index: 2); enc.setFragmentTexture(textures[p.material] ?? white, index: 0)
            enc.drawIndexedPrimitives(type: .triangle, indexCount: p.count, indexType: .uint32, indexBuffer: ib, indexBufferOffset: p.first * 4)
        }
    }
}

/// Driving: the car on the level's route, the chase camera with free look, the input.
final class DriveMode {
    let route: DriveRoute; let car = DriveCar(); let renderer: DriveRenderer; let auto: Bool
    var steerIn: Float = 0, gas = false, brakePedal = false, leftHeld = false, rightHeld = false
    private var arrow: Float = 0                                  // the arrows' steering, eased in like a wheel turned by hand
    /// Self-driving test: what each part of the picture costs the GPU (a different part left out every 8 s; probeSummary holds the means).
    weak var probing: SurfaceWorld?
    private(set) var probe = 0; var probeSums: [Int: (ms: Double, n: Int)] = [:]
    static let probeNames = ["everything", "no plants", "no car", "plants within 120 m", "no backdrop", "no plants beyond 60 m"]
    var lookYaw: Float = 0, lookPitch: Float = 0, lookIdle: Float = 10, looking = false
    private(set) var routeIndex = 0
    private var bodyPitch: Float = 0, bodyPitchV: Float = 0, bodyRoll: Float = 0, bodyRollV: Float = 0, heave: Float = 0, heaveV: Float = 0, lastGround: Float = 0
    private var camHd: Float = 0, camPos = SIMD3<Float>(0, 0, 0), camLook = SIMD3<Float>(0, 0, 0), camT: Float = 0, kick: Float = 0, started = false
    var fov: Float = 52
    var lapStart = CACurrentMediaTime()
    /// Screenshots of what the phone drew (Documents/drive-shot-N.png), a few seconds apart from the start.
    var wantShot = false, shotCount = 0
    let shotTimes: [Double] = [5, 9, 14, 20, 28, 38, 50]

    init(folder: URL, device: MTLDevice, auto: Bool) throws {
        route = try DriveRoute(url: folder.appendingPathComponent("openworld-poses.json")); renderer = try DriveRenderer(device: device, folder: folder); self.auto = auto
        reset(at: 8)
    }

    func reset(at i: Int) {
        let k = max(0, min(route.points.count - 2, i)); let p = route.points[k]
        car.pos = SIMD2(p.x, p.y); car.z = p.z - 1.2; car.yaw = route.yaws[k]; car.u = 0; car.v = 0; car.r = 0; car.steer = 0
        routeIndex = k; camHd = car.yaw; started = false; lapStart = CACurrentMediaTime()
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
        arrow += max(-dt * 3.2, min(dt * 3.2, arrowWant - arrow))      // full lock in about a third of a second, back to straight as fast
        var steer = max(-1, min(1, steerIn + arrow)), th: Float = gas ? 1 : 0, br: Float = brakePedal ? 1 : 0
        if auto { let t = CACurrentMediaTime() - lapStart; probe = t < 10 ? 0 : (Int((t - 10) / 8) % DriveMode.probeNames.count)
            if let s = probing { s.skipFoliage = probe == 1; s.foliageReach = probe == 3 ? 120 * inchesPerMetre : probe == 5 ? 60 * inchesPerMetre : .infinity } }
        if shotCount < shotTimes.count, !wantShot, CACurrentMediaTime() - lapStart > shotTimes[shotCount] { wantShot = true }
        if let p = pad {
            let x = p.leftThumbstick.xAxis.value; if abs(x) > 0.08 { steer = -x }
            th = max(th, p.rightTrigger.value); br = max(br, p.leftTrigger.value)
            let lx = p.rightThumbstick.xAxis.value, ly = p.rightThumbstick.yAxis.value
            if abs(lx) > 0.12 || abs(ly) > 0.12 { freeLook(dx: lx * 900 * dt, dy: -ly * 500 * dt) }
        }
        if auto {                                                       // pure pursuit along the route at a steady 90 km/h
            let ahead = route.points[min(route.points.count - 1, routeIndex + 14)]
            let to = SIMD2(ahead.x, ahead.y) - car.pos; let want = atan2(to.y, to.x); var d = want - car.yaw; d = atan2(sin(d), cos(d))
            steer = max(-1, min(1, d * 2.2)); let target: Float = 25
            th = car.u < target ? min(1, (target - car.u) * 0.4) : 0; br = car.u > target + 3 ? 0.3 : 0
            if routeIndex >= route.points.count - 20 { let shots = shotCount; reset(at: 8); shotCount = shots; lapStart = CACurrentMediaTime() - 60 }
        }
        if !started, abs(car.u) < 0.01 { started = th > 0 || auto }
        let n = 4; let h = dt / Float(n)
        for _ in 0..<n { car.step(h, throttleIn: th, brakeIn: br, steerIn: steer) }
        if !(car.u.isFinite && car.v.isFinite && car.r.isFinite && car.pos.x.isFinite && car.pos.y.isFinite && car.yaw.isFinite) { let shots = shotCount; reset(at: routeIndex); shotCount = shots }
        // the road's edges: guard rails a little beyond the shoulders; the route's ends are closed
        routeIndex = route.nearest(car.pos, near: routeIndex)
        let c = route.points[routeIndex], ry = route.yaws[routeIndex]; let t = SIMD2(cos(ry), sin(ry)), nl = SIMD2(-t.y, t.x)
        let lat = simd_dot(car.pos - SIMD2(c.x, c.y), nl); let limit: Float = 4.55
        if abs(lat) > limit {
            car.pos -= nl * (lat - (lat > 0 ? limit : -limit))
            let cy: Float = cos(car.yaw), sy: Float = sin(car.yaw); let wx0: Float = cy * car.u - sy * car.v, wy0: Float = sy * car.u + cy * car.v; var vw = SIMD2<Float>(wx0, wy0)
            let vn = simd_dot(vw, nl)
            if vn * (lat > 0 ? 1 : -1) > 0 {
                vw -= nl * vn * 1.3; let k = max(0.6, 1 - abs(vn) * 0.03); vw *= k
                car.u = cy * vw.x + sy * vw.y; car.v = -sy * vw.x + cy * vw.y; car.r *= 0.5; car.hit = max(car.hit, min(1, abs(vn) / 6))
            }
        }
        if routeIndex <= 1 || routeIndex >= route.points.count - 2 {
            let along = simd_dot(car.pos - SIMD2(c.x, c.y), t)
            if (routeIndex <= 1 && along < 0) || (routeIndex >= route.points.count - 2 && along > 0) { car.pos -= t * along; car.u *= -0.2; car.hit = 1 }
        }
        car.hit = max(0, car.hit - dt * 2)
        // the ground under the car, its pitch and a little body roll
        let f2 = SIMD2(cos(car.yaw), sin(car.yaw))
        if let s = surface {
            let fo = f2 * 1.35
            let zc = ground(s, car.pos.x, car.pos.y, car.z), zf = ground(s, car.pos.x + fo.x, car.pos.y + fo.y, car.z), zb = ground(s, car.pos.x - fo.x, car.pos.y - fo.y, car.z)
            if let z = zc { car.z += (z - car.z) * min(1, dt * 25) } else { car.z += (c.z - 1.2 - car.z) * min(1, dt * 5) }
            if let a = zf, let b = zb { car.pitch += (atan2(a - b, 2.7) - car.pitch) * min(1, dt * 12) }
        } else { car.z += (c.z - 1.2 - car.z) * min(1, dt * 5) }
        // the body on its springs: it dives under braking, squats under power, leans out of corners, and bounces over bumps
        let wantPitch: Float = max(-0.05, min(0.05, car.ax * 0.0042)), wantRoll: Float = max(-0.06, min(0.06, car.ay * 0.0055))
        let bump: Float = (car.z - lastGround) / max(dt, 0.001); lastGround = car.z
        bodyPitchV += (95 * (wantPitch - bodyPitch) - 11 * bodyPitchV) * dt; bodyPitch += bodyPitchV * dt
        bodyRollV += (80 * (wantRoll - bodyRoll) - 10 * bodyRollV) * dt; bodyRoll += bodyRollV * dt
        heaveV += (-140 * heave - 13 * heaveV - max(-3, min(3, bump)) * 4) * dt; heave = max(-0.05, min(0.05, heave + heaveV * dt))
        car.roll = bodyRoll
        renderer.brakeGlow += ((car.brake > 0.05 && car.u > 0.5 ? 1 : 0) - renderer.brakeGlow) * min(1, dt * 18)
        // the chase camera: hung on a spring behind the car, led by where the car is going; swipes swing it round the car
        let sp = simd_length(SIMD2(car.u, car.v)); var hd = car.yaw
        if sp > 4 { var dv = atan2(car.v, car.u); dv = atan2(sin(dv), cos(dv)); hd = car.yaw + dv * 0.5 }
        var dh = hd - camHd; dh = atan2(sin(dh), cos(dh)); camHd += dh * (1 - exp(-dt * 3.6))
        if !looking { lookIdle += dt
            if lookIdle > 2.2, sp > 3 { let k = 1 - exp(-dt * 1.8); lookYaw = atan2(sin(lookYaw), cos(lookYaw)) * (1 - k); lookPitch *= 1 - k }
        }
        let pull: Float = max(-0.9, min(0.75, car.ax * 0.09)); let back: Float = 5.9 + pull
        let up: Float = 1.75 + max(-0.25, min(0.12, car.ax * 0.025))
        let ah: Float = camHd + lookYaw, cp: Float = cos(lookPitch), spi: Float = sin(lookPitch)
        let sideOn: Float = abs(lookYaw) < 0.05 ? 1 : 0; let side: Float = max(-0.6, min(0.6, -car.ay * 0.05)) * sideOn
        let ca: Float = cos(ah), sa: Float = sin(ah); let horiz: Float = back * cp
        let wx: Float = car.pos.x - ca * horiz - sa * side, wy: Float = car.pos.y - sa * horiz + ca * side, wz: Float = car.z + up + back * spi
        var want = SIMD3<Float>(wx, wy, wz)
        if let s = surface, let gz = ground(s, want.x, want.y, want.z + 2) { want.z = max(want.z, gz + 0.6) }
        if camPos == .zero || simd_length(camPos - want) > 30 { camPos = want } else { camPos.x = want.x; camPos.y = want.y; camPos.z += (want.z - camPos.z) * (1 - exp(-dt * 6)) }
        let swing: Float = sqrt(lookYaw * lookYaw + lookPitch * lookPitch); let fw: Float = max(0, 1 - swing * 1.5)
        let lead: Float = 3.2 * fw; let look = SIMD3<Float>(car.pos.x + cos(hd) * lead, car.pos.y + sin(hd) * lead, car.z + 0.75 + 0.25 * fw)
        if camLook == .zero || simd_length(camLook - look) > 20 { camLook = look } else { camLook += (look - camLook) * (1 - exp(-dt * 12)) }
        camT += dt; let fast: Float = min(1, sp / 75); let shake: Float = car.hit * 0.10 + fast * fast * 0.025
        let jx: Float = sin(camT * 17.3) * 0.6 + sin(camT * 31.7 + 1.3) * 0.4, jz: Float = sin(camT * 23.1 + 0.7) * 0.6 + sin(camT * 41.9) * 0.4
        var eye = camPos; eye.x += shake * jx; eye.z += shake * jz
        let d = simd_normalize(camLook - eye)
        camera.eye = eye * inchesPerMetre; camera.yaw = atan2(d.y, d.x); camera.pitchUp = asin(max(-1, min(1, d.z))); camera.roll = max(-0.03, min(0.03, car.ay * 0.0035))
        kick += ((th) * min(1, sp / 15) - kick) * (1 - exp(-dt * 2))
        fov = 50 + sp * 0.11 + kick * 3
    }

    /// The chassis: on the road, following its slope (the wheels are drawn with it).
    var chassis: simd_float4x4 { place(pitch: car.pitch, roll: 0, lift: 0) }
    /// The body: the chassis plus the springs' pitch, roll and heave.
    var model: simd_float4x4 { place(pitch: car.pitch + bodyPitch, roll: bodyRoll, lift: heave) }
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
