// SALTLINE: the player's car lit live (24 December 2026, night). Until now what the car looked like came from pictures of it laid over its shape: what its paint mirrored was what had stood
// round the car in the cloud, and what is seen through its windows was laid flat on the glass, so both slid and tore as it turned. Here every corner has its own material and normal, and
//   the light and what is mirrored come from panoramas of the real surroundings, path traced every six metres of this very road from the car's own middle (playback/envs.py: e*.rze, each as
//   sharp as it was taken and ever softer, to what falls on a matt surface), looked up along the ray that leaves this point of the paint and corrected for where the point is;
//   the sun shines on it where the car itself does not stand in its way (a map of depth from the sun, drawn each frame) and where no palm does (the map of the road's sun);
//   how much of the light round it reaches each corner was worked out by rays (cabin/export.py: car3.bin): under the car, in its gaps, in the cabin behind the glass;
//   the glass is drawn last, over a real cabin with a real driver, whose hands turn the steering wheel with the front wheels, and whose head goes with the bends.
// The wheels turn, steer and stand on the road; at speed their spokes run together as they do for an eye.
//      (on since the film of 19:53, 24 December, was looked at: 119.99 fps)      -car-pictures: the car as before
// Less work for the same car (25 December, second round; made by SaltlineBake/cabin/lod.py: less.bin, less.json beside car3.bin; without them, or if they are not of this very car3.bin, everything as before):
//   -car-full        every triangle in every frame (223,213 of the body, four times 81,197 of the wheels, 10,432 of glass, and 304,410 for the map of the car's own shadow). Now: only those a camera on this side of the
//                    car can see, of a mesh whose surface lies within 0.7 mm of the full one (behind the glass 1.5 mm)
//   -car-sun-each    the map of the car's own shadow is drawn in every frame while it drives (now: when the sun's direction, the springs or the wheels' angle have moved it by half of one of its points)
//   -no-wheel-mark   a fast wheel's four drawings say in the shader which of a pixel's four samples each fills, as before (then the chip cannot leave out what is hidden: each pixel of a wheel was worked out 1.8 to 2.5 times
//                    over in each of the four). Now the samples are marked beforehand, and the wheels are drawn as everything else is
// What the paint mirrors runs along it with the car (25 December, evening; made by SaltlineBake/playback/near.py: car-near.bin beside car3.bin; without it as before):
//   -env-walls       the two panoramas asked as before (one wall on the right up to five metres high, all else forty metres off or more: palms and crowns stood still, faded out in one panorama and in in the other)
//   -car-old         the car as it was until 26 December: car3.bin, less.bin and their shading (now: car4.bin, car4.json, less4.bin, less4.json, made of them by SaltlineBake/cabin/dress.py and lod.py: light on the tyres and under the wing, whole
//                    joints, rounded edges, small parts; rz_made: lamps, mesh, discs, tyre sides). Without the new files it is the old car by itself
//   -wheels-four     wheels that turn fast drawn four times over as before (now, from some 50 km/h on: once, and for their spokes one half open shape turned about the axle, as dense as they cover each circle: RealCar.veiled)
//   -env-panos       the change of 26 December, 01:00, switched off: what stands beside the road is mirrored from one unrolled picture of the whole kilometre (SaltlineBake/playback/world.py: car-world.bin; rz_world), the sky and the hills
//                    from pictures without anything near. Until then from two panoramas mixed, another pair every six metres: each leaf had two pictures that faded into one another, at distances that changed every two metres
//   -env-still       no smear along the way of travel in what is mirrored
//   -car-shade X     how much light the side away from the sun, joints and undersides get back (1; 0: as before 25 December, 22:00; at most 2)
//   -car-lit-all     the sun's shadow is looked up on the side that is turned away from the sun too, where it counts for nothing
import Foundation
import Metal
import simd

final class RealCar {
    static let wanted: Bool = !LaunchArgs.all.contains("-car-pictures")
    /// What went wrong, and how it goes: in the drive's status.
    static var says = wanted ? "not begun" : "off"; private(set) var drawn = 0, late = 0; var heldNow: Int { lock.lock(); defer { lock.unlock() }; return held.count }
    struct Pano { let name: String; let s: Float; let place: SIMD3<Float>; let yaw: Float }
    let corners: MTLBuffer, triangles: MTLBuffer, arms: MTLBuffer, table: MTLBuffer, solid: Int, turning: Int, clear: Int, axles: [SIMD4<Float>], frames: Int, armCount: Int, most: Float
    let wheelAt: SIMD3<Float>, wheelAxis: SIMD3<Float>, head: SIMD3<Float>
    private(set) var panos: [Pano] = []; let folder: URL; let plate: MTLTexture?
    /// What can be seen of the car from each side, of a mesh with fewer triangles (nil: all of it, always).
    private(set) var less: CarLess?; private var sector = -1, sunSector = -1; private(set) var sentTriangles = 0, sunTriangles = 0, sunMaps = 0, wholeFrames = 0
    private static let sunEach: Bool = LaunchArgs.all.contains("-car-sun-each")
    /// Of the way that is drawn now (Playback.Way): the shorter lists; the map of the shadow kept while the car drives.
    var useLess = true, keepSun = true, litAll = false
    /// The same looks for a pass that has marks as well; the marks: one of a pixel's samples after the other gets its number where a wheel can be.
    private let paintMarked: MTLRenderPipelineState?, glassMarked: MTLRenderPipelineState?, marker: MTLRenderPipelineState?, marking: MTLDepthStencilState?, marked: MTLDepthStencilState?
    var canMark: Bool { return paintMarked != nil && glassMarked != nil && marker != nil && marking != nil && marked != nil && !RealCar.noMark }; private static let noMark: Bool = LaunchArgs.all.contains("-no-wheel-mark")
    private let device: MTLDevice; let paint: MTLRenderPipelineState, partly: MTLRenderPipelineState, glass: MTLRenderPipelineState, sunDepth: MTLRenderPipelineState
    let shade: MTLTexture, wrap: MTLSamplerState, look: MTLDepthStencilState
    private var held: [String: MTLTexture] = [:], asked = Set<String>(); private let lock = NSLock(), queue = OperationQueue()
    /// The head's sway: ahead and to the left (radians), turned to the left; set by the game.
    static var sway = SIMD3<Float>(0, 0, 0)
    /// How far the steering wheel is turned (radians, to the left), eased: from the front wheels' angle.
    static func wheelTurn(_ road: Float, most: Float) -> Float { let q: Float = min(abs(road) / 0.42, 1); let a: Float = most * pow(q, 0.72); return road < 0 ? -a : a }

    /// Which car is drawn: "4", the one gone over on 26 December, if its files are there; "3" the one before (-car-old).
    private(set) var which = "3"; private static let oldCar: Bool = LaunchArgs.all.contains("-car-old")
    init?(device: MTLDevice, library: MTLLibrary, folder: URL, format: MTLPixelFormat, body: CarBody) {
        func no(_ w: String) { RealCar.says = w; NSLog("CELLS PLAYBACK real car: %@", w) }
        let files = FileManager.default; var v: String = "4"; for n in ["car4.json", "car4.bin", "less4.json", "less4.bin"] where !files.fileExists(atPath: folder.appendingPathComponent(n).path) { v = "3" }; if RealCar.oldCar { v = "3" }
        guard let d = try? Data(contentsOf: folder.appendingPathComponent("car" + v + ".json")), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any] else { no("car" + v + ".json"); return nil }
        guard let bin = try? Data(contentsOf: folder.appendingPathComponent("car" + v + ".bin")) else { no("car" + v + ".bin"); return nil }
        func whole(_ k: String) -> Int { return (j[k] as? NSNumber)?.intValue ?? 0 }
        let nv = whole("corners"), ns = whole("solid"), nt = whole("turns"), ng = whole("glass"), nf = whole("frames"), na = whole("arms"); let mo: Float = (j["most"] as? NSNumber)?.floatValue ?? 0; let ms: [[NSNumber]] = j["materials"] as? [[NSNumber]] ?? []
        guard nv > 100, ns > 0, nt > 0, ng > 0, nf > 1, na > 0, mo > 0, ms.count > 0, ms.count < 128, ms.allSatisfy({ $0.count == 8 }), bin.count == nv * 24 + (ns + nt + ng) * 4 + nf * na * 16 else { no("numbers: \(nv) \(ns) \(nt) \(ng) \(nf) \(na) \(mo) \(ms.count) in \(bin.count)"); return nil }
        func three(_ a: Any?) -> SIMD3<Float>? { guard let n = a as? [NSNumber], n.count == 3 else { return nil }; return SIMD3<Float>(n[0].floatValue, n[1].floatValue, n[2].floatValue) }
        guard let w = three(j["wheel"]), let x = three(j["axis"]), let h = three(j["head"]), let ax = (j["axles"] as? [Any])?.compactMap(three), ax.count == 4 else { no("places"); return nil }
        self.device = device; self.folder = folder; which = v; solid = ns; turning = nt; clear = ng; frames = nf; armCount = na; most = mo; wheelAt = w; wheelAxis = x; head = h; axles = ax.map { SIMD4<Float>($0, 0) }
        var t = [SIMD4<Float>](); for m in ms { t.append(SIMD4<Float>(m[0].floatValue, m[1].floatValue, m[2].floatValue, m[3].floatValue)); t.append(SIMD4<Float>(m[4].floatValue, m[5].floatValue, m[6].floatValue, m[7].floatValue)) }
        let ni: Int = (ns + nt + ng) * 4
        let made: [MTLBuffer?] = bin.withUnsafeBytes { (raw: UnsafeRawBufferPointer) -> [MTLBuffer?] in
            guard let b = raw.baseAddress else { return [] }
            return [device.makeBuffer(bytes: b, length: nv * 24, options: .storageModeShared), device.makeBuffer(bytes: b + nv * 24, length: ni, options: .storageModeShared), device.makeBuffer(bytes: b + nv * 24 + ni, length: nf * na * 16, options: .storageModeShared)]
        }
        guard made.count == 3, let a = made[0], let b = made[1], let c = made[2], let e = device.makeBuffer(bytes: t, length: t.count * 16, options: .storageModeShared) else { no("buffers"); return nil }; corners = a; triangles = b; arms = c; table = e
        do {
            let q = MTLRenderPipelineDescriptor(); q.vertexFunction = library.makeFunction(name: "rz_vert"); q.fragmentFunction = library.makeFunction(name: "rz_frag"); q.colorAttachments[0].pixelFormat = format; q.depthAttachmentPixelFormat = .depth32Float; q.rasterSampleCount = 4
            paint = try device.makeRenderPipelineState(descriptor: q); q.fragmentFunction = library.makeFunction(name: "rz_frag_part"); partly = try device.makeRenderPipelineState(descriptor: q); q.fragmentFunction = library.makeFunction(name: "rz_glass")
            if let c0 = q.colorAttachments[0] { c0.isBlendingEnabled = true; c0.sourceRGBBlendFactor = .one; c0.destinationRGBBlendFactor = .sourceAlpha; c0.sourceAlphaBlendFactor = .zero; c0.destinationAlphaBlendFactor = .one }
            glass = try device.makeRenderPipelineState(descriptor: q)
            q.stencilAttachmentPixelFormat = .stencil8; glassMarked = try? device.makeRenderPipelineState(descriptor: q); q.colorAttachments[0].isBlendingEnabled = false; q.fragmentFunction = library.makeFunction(name: "rz_frag"); paintMarked = try? device.makeRenderPipelineState(descriptor: q)
            q.vertexFunction = library.makeFunction(name: "rz_box"); q.fragmentFunction = library.makeFunction(name: "rz_mark"); q.colorAttachments[0].writeMask = []; marker = try? device.makeRenderPipelineState(descriptor: q)
            let sa = MTLStencilDescriptor(); sa.stencilCompareFunction = .always; sa.depthStencilPassOperation = .replace; sa.depthFailureOperation = .keep; sa.stencilFailureOperation = .keep; let da = MTLDepthStencilDescriptor(); da.depthCompareFunction = .always; da.isDepthWriteEnabled = false; da.frontFaceStencil = sa; da.backFaceStencil = sa; marking = device.makeDepthStencilState(descriptor: da)
            let sb = MTLStencilDescriptor(); sb.stencilCompareFunction = .equal; let db = MTLDepthStencilDescriptor(); db.depthCompareFunction = .lessEqual; db.isDepthWriteEnabled = true; db.frontFaceStencil = sb; db.backFaceStencil = sb; marked = device.makeDepthStencilState(descriptor: db)
            let m = MTLRenderPipelineDescriptor(); m.vertexFunction = library.makeFunction(name: "rz_shade"); m.depthAttachmentPixelFormat = .depth16Unorm; sunDepth = try device.makeRenderPipelineState(descriptor: m)
        } catch { no("pipelines: \(error)"); return nil }
        let sd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth16Unorm, width: 1024, height: 1024, mipmapped: false); sd.usage = [.renderTarget, .shaderRead]; sd.storageMode = .private
        let wr = MTLSamplerDescriptor(); wr.minFilter = .linear; wr.magFilter = .linear; wr.mipFilter = .linear; wr.sAddressMode = .repeat; wr.tAddressMode = .clampToEdge
        let ld = MTLDepthStencilDescriptor(); ld.depthCompareFunction = .lessEqual; ld.isDepthWriteEnabled = false
        guard let st = device.makeTexture(descriptor: sd), let sw = device.makeSamplerState(descriptor: wr), let lk = device.makeDepthStencilState(descriptor: ld) else { no("textures"); return nil }; shade = st; wrap = sw; look = lk; none3 = RealCar.emptyMap(device, 1, 1); none2 = RealCar.layers(device, .rgba8Unorm, 1, 1, 1, 1)
        if let p = try? Data(contentsOf: folder.appendingPathComponent("plate.rgba")), p.count == 256 * 64 * 4 {
            let pd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm, width: 256, height: 64, mipmapped: false); pd.usage = .shaderRead; let pt = device.makeTexture(descriptor: pd)
            p.withUnsafeBytes { (r: UnsafeRawBufferPointer) in if let b = r.baseAddress { pt?.replace(region: MTLRegionMake2D(0, 0, 256, 64), mipmapLevel: 0, withBytes: b, bytesPerRow: 1024) } }; plate = pt
        } else { plate = nil }
        if let l = try? Data(contentsOf: folder.appendingPathComponent("envs.json")), let q = try? JSONSerialization.jsonObject(with: l) as? [[String: Any]] {
            for v in q { if let n = v["name"] as? String, let s = (v["s"] as? NSNumber)?.floatValue, let p = three(v["car"]), let y = (v["yaw"] as? NSNumber)?.floatValue { panos.append(Pano(name: n, s: s, place: p, yaw: y)) } }
            panos.sort { $0.s < $1.s }
        }
        if panos.count < 2 { no("no panoramas"); return nil }
        readNear(); readWorld(); if !LaunchArgs.all.contains("-car-full") { less = CarLess(device: device, folder: folder, name: v == "4" ? "less4" : "less", car: bin, corners: nv) }
        queue.maxConcurrentOperationCount = 2; queue.qualityOfService = .userInitiated; RealCar.says = "ready"
        NSLog("CELLS PLAYBACK real car: %lld corners, %lld solid, %lld turning and %lld glass triangles, %lld panoramas", Int64(nv), Int64(ns / 3), Int64(nt / 3), Int64(ng / 3), Int64(panos.count))
    }
    private func read(_ n: String) -> MTLTexture? {          // (24 bytes: "RZE1", across, down, levels, block, nought; then the levels)
        guard let a = try? Data(contentsOf: folder.appendingPathComponent(n + ".rze"), options: .mappedIfSafe), a.count > 24 else { return nil }
        return a.withUnsafeBytes { (raw: UnsafeRawBufferPointer) -> MTLTexture? in
            guard let b = raw.baseAddress, raw.load(as: UInt32.self) == 0x31455A52 else { return nil }; func num(_ k: Int) -> Int { return Int(raw.load(fromByteOffset: k * 4, as: UInt32.self)) }
            let w = num(1), h = num(2), l = num(3), bl = num(4); guard w > 0, w <= 4096, h > 0, h <= 4096, l > 0, l < 12, bl == 6 || bl == 4 else { return nil }
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: bl == 6 ? .astc_6x6_ldr : .astc_4x4_ldr, width: w, height: h, mipmapped: true); d.mipmapLevelCount = l; d.usage = .shaderRead; d.storageMode = .shared
            guard let t = device.makeTexture(descriptor: d) else { return nil }; var at = 24
            for k in 0..<l { let x = max(1, w >> k), y = max(1, h >> k), ax = (x + bl - 1) / bl, dn = (y + bl - 1) / bl; guard at + ax * dn * 16 <= raw.count else { return nil }; t.replace(region: MTLRegionMake2D(0, 0, x, y), mipmapLevel: k, slice: 0, withBytes: b + at, bytesPerRow: ax * 16, bytesPerImage: ax * dn * 16); at += ax * dn * 16 }
            return t
        }
    }
    /// Where the car stands against the two panoramas of the last call (rz_way). -env-fixed: both are looked up as if taken where the car is, as before.
    private var offA = SIMD4<Float>(0, 0, 6.5, 0), offB = SIMD4<Float>(0, 0, 0, -1); private static let fixed: Bool = LaunchArgs.all.contains("-env-fixed")
    private func stand(_ p: SIMD3<Float>, _ a: Pano, _ b: Pano, known: Bool, all: Bool = false, _ t: Float = 0) {
        let yaw: Float = near == nil ? a.yaw : a.yaw + (b.yaw - a.yaw) * t; let right = SIMD2<Float>(sin(yaw), -cos(yaw)); func off(_ q: Pano) -> SIMD2<Float> { let d = SIMD2<Float>(p.x - q.place.x, p.y - q.place.y); return simd_length(d) < 12 ? d : SIMD2<Float>(0, 0) }
        let x: SIMD2<Float> = off(a), y: SIMD2<Float> = off(b); let wall: Float = max(2.5, min(12, 6.5 - simd_dot(x, right)))          // (what stands behind the rail is six and a half metres from the lane the panoramas were taken in)
        offA = SIMD4<Float>(x.x, x.y, wall, known && !RealCar.fixed ? (near != nil && all ? 2 : 1) : 0); offB = SIMD4<Float>(y.x, y.y, right.x, right.y)
    }
    // ---- What stands beside the road, unrolled (car-world.bin: world.py says how it is laid out)
    private struct World { let strips: MTLTexture; let far: MTLTexture; let streaks: MTLTexture; let apart: Float; let most: Float }
    private static let panosOnly: Bool = LaunchArgs.all.contains("-env-panos") || LaunchArgs.all.contains("-env-walls") || LaunchArgs.all.contains("-env-fixed")
    static var worldSays = "not asked"; private var world: World?; private let none2: MTLTexture?; private var strip = SIMD4<Float>(0, 0, 0, 0)          // (metres along the panoramas' line; which far picture; the last metre; 1: there is one)
    private static func layers(_ device: MTLDevice, _ f: MTLPixelFormat, _ w: Int, _ h: Int, _ n: Int, _ levels: Int) -> MTLTexture? {
        let d = MTLTextureDescriptor(); d.textureType = .type2DArray; d.pixelFormat = f; d.width = w; d.height = h; d.arrayLength = n; d.mipmapLevelCount = levels; d.usage = .shaderRead; d.storageMode = .shared; return device.makeTexture(descriptor: d)
    }
    private func readWorld() {
        if RealCar.panosOnly { RealCar.worldSays = "off"; return }
        guard near != nil else { RealCar.worldSays = "without car-near.bin"; return }
        guard let a = try? Data(contentsOf: folder.appendingPathComponent("car-world.bin"), options: .mappedIfSafe), a.count > 52 else { RealCar.worldSays = "no car-world.bin"; return }
        world = a.withUnsafeBytes { (raw: UnsafeRawBufferPointer) -> World? in
            guard let b = raw.baseAddress, raw.load(as: UInt32.self) == 0x31575A52 else { return nil }; func num(_ k: Int) -> Int { return Int(raw.load(fromByteOffset: k * 4, as: UInt32.self)) }
            let h: Int = num(2), w: Int = num(3), levels: Int = num(4), slices: Int = num(5) * 3, fw: Int = num(7), fh: Int = num(8), fl: Int = num(9), count: Int = num(10)
            guard num(1) == 24, h == 384, w == 4096, num(5) == 7, num(6) == 160, levels > 0, levels < 9, fw > 0, fw <= 4096, fh > 0, fh <= 4096, fl > 0, fl < 9, count > 1, count < 64, num(11) > 0, num(12) == (panos.count - 1) * 6 else { return nil }
            guard let s = RealCar.layers(device, .astc_6x6_ldr, w, h, slices, levels), let f = RealCar.layers(device, .astc_6x6_ldr, fw, fh, count, fl), let q = RealCar.layers(device, .astc_6x6_ldr, w / 8, h, slices, levels) else { return nil }; var at: Int = 52
            func fill(_ t: MTLTexture, _ w: Int, _ h: Int, _ n: Int, _ levels: Int) -> Bool {
                for k in 0..<levels { let x: Int = w >> k, y: Int = h >> k, row: Int = (x + 5) / 6 * 16, all: Int = row * ((y + 5) / 6); guard at + all * n <= raw.count else { return false }
                    for i in 0..<n { t.replace(region: MTLRegionMake2D(0, 0, x, y), mipmapLevel: k, slice: i, withBytes: b + at, bytesPerRow: row, bytesPerImage: all); at += all } }; return true }
            guard fill(s, w, h, slices, levels), fill(f, fw, fh, count, fl), fill(q, w / 8, h, slices, levels) else { return nil }; return World(strips: s, far: f, streaks: q, apart: Float(num(11)) / 10, most: Float(num(12)))
        }
        RealCar.worldSays = world == nil ? "car-world.bin is not of these panoramas" : "ready"
    }
    // ---- How far off things stand, for every two metres of the road (car-near.bin): "NEA1", panoramas, across, steps between two of them, slices; the slices (a byte: 0.3 / 255 over a metre, sideways of the road); nine numbers of three
    // colours for the light of all sides at each panorama
    private struct Near { let map: MTLTexture; let steps: Int; let slices: Int; let light: [SIMD4<Float>] }
    private static let walls: Bool = LaunchArgs.all.contains("-env-walls") || LaunchArgs.all.contains("-env-fixed"), stillEnv: Bool = LaunchArgs.all.contains("-env-still")
    static var nearSays = "not asked"; private var near: Near?; private let none3: MTLTexture?; private var slice: Float = 0, light = [SIMD4<Float>](repeating: SIMD4<Float>(0, 0, 0, 0), count: 9)
    private static func emptyMap(_ device: MTLDevice, _ across: Int, _ slices: Int) -> MTLTexture? {
        let d = MTLTextureDescriptor(); d.textureType = .type3D; d.pixelFormat = .r8Unorm; d.width = across; d.height = across; d.depth = slices; d.mipmapLevelCount = 1; d.usage = .shaderRead; d.storageMode = .shared; return device.makeTexture(descriptor: d)
    }
    private func readNear() {
        if RealCar.walls { RealCar.nearSays = "off"; return }
        guard let a = try? Data(contentsOf: folder.appendingPathComponent("car-near.bin"), options: .mappedIfSafe), a.count > 20 else { RealCar.nearSays = "no car-near.bin"; return }
        near = a.withUnsafeBytes { (raw: UnsafeRawBufferPointer) -> Near? in
            guard let b = raw.baseAddress, raw.load(as: UInt32.self) == 0x3141454E else { return nil }; func num(_ k: Int) -> Int { return Int(raw.load(fromByteOffset: k * 4, as: UInt32.self)) }
            let count: Int = num(1), n: Int = num(2), steps: Int = num(3), slices: Int = num(4)
            guard count == panos.count, n >= 16, n <= 512, steps > 0, steps < 16, slices == (count - 1) * steps + 1, slices <= 2048 else { return nil }
            let pixels: Int = n * n * slices; guard raw.count == 20 + pixels + count * 108, let t = RealCar.emptyMap(device, n, slices) else { return nil }
            t.replace(region: MTLRegionMake3D(0, 0, 0, n, n, slices), mipmapLevel: 0, slice: 0, withBytes: b + 20, bytesPerRow: n, bytesPerImage: n * n)
            var l: [SIMD4<Float>] = []; l.reserveCapacity(count * 9)
            for k in 0..<(count * 9) { let at: Int = 20 + pixels + k * 12; let x: Float = raw.loadUnaligned(fromByteOffset: at, as: Float.self), y: Float = raw.loadUnaligned(fromByteOffset: at + 4, as: Float.self), z: Float = raw.loadUnaligned(fromByteOffset: at + 8, as: Float.self); l.append(SIMD4<Float>(x, y, z, 0)) }
            return Near(map: t, steps: steps, slices: slices, light: l)
        }
        RealCar.nearSays = near == nil ? "car-near.bin is not of these panoramas" : "ready"
    }
    /// The slice of the map and the light of all sides at the place between the panoramas a and b.
    private func nearAt(_ a: Int, _ b: Int, _ t: Float) {
        guard let q = near else { return }; let place: Float = Float(a) + (Float(b) - Float(a)) * t, at: Float = place * Float(q.steps); slice = (at + 0.5) / Float(q.slices)
        if let w = world { let m: Float = place * 6; strip = SIMD4<Float>(m, min(m / w.apart, Float(w.far.arrayLength) - 1.001), w.most, 1) }
        for k in 0..<9 { let x: SIMD4<Float> = q.light[a * 9 + k], y: SIMD4<Float> = q.light[b * 9 + k]; light[k] = x + (y - x) * t }
    }
    /// Where the panorama of the last call was taken (on the road, metres).
    private(set) var stands = SIMD3<Float>(0, 0, 0)
    /// The two panoramas the car stands between, and how far it is from the one to the other; asks for those ahead and lets go of those far behind.
    func around(_ p: SIMD3<Float>) -> (MTLTexture, MTLTexture, Float)? {
        var best = 0, near: Float = 1e30; for (k, v) in panos.enumerated() { let d: Float = simd_length_squared(SIMD2<Float>(v.place.x - p.x, v.place.y - p.y)); if d < near { near = d; best = k } }
        func along(_ a: Int, _ b: Int) -> Float { let u = SIMD2<Float>(panos[b].place.x - panos[a].place.x, panos[b].place.y - panos[a].place.y), v = SIMD2<Float>(p.x - panos[a].place.x, p.y - panos[a].place.y); return simd_dot(u, v) / max(simd_length_squared(u), 1e-3) }
        var a = best, b = min(best + 1, panos.count - 1); if b == a || (best > 0 && along(best, b) < 0) { b = best; a = max(0, best - 1) }
        let t: Float = a == b ? 0 : max(0, min(1, along(a, b))); 
        let pa: SIMD3<Float> = panos[a].place, pb: SIMD3<Float> = panos[b].place; stands = pa + (pb - pa) * t; lock.lock()
        // (all of them stay, 0.7 MB each: at 300 km/h there is a new one fourteen times a second, and what came too late left the paint without what stands beside the road; the nearest first)
        if asked.isEmpty { for q in panos.sorted(by: { simd_length_squared($0.place - p) < simd_length_squared($1.place - p) }) { let n: String = q.name; asked.insert(n); queue.addOperation { [weak self] in guard let me = self else { return }; let x = me.read(n); if x == nil { RealCar.says = "could not read \(n)" }; me.lock.lock(); if x != nil { me.held[n] = x }; me.lock.unlock() } } }
        let one = held[panos[a].name], two = held[panos[b].name]; let any = held.values.first; lock.unlock()
        if let x = one, let y = two { nearAt(a, b, t); stand(p, panos[a], panos[b], known: true, all: true, t); return (x, y, t) }
        if let x = one ?? two ?? any { let q: Pano = one != nil ? panos[a] : panos[b]; stand(p, q, q, known: one != nil || two != nil); return (x, x, 0) }; return nil
    }

    /// 1: the mirrors show what the driver sees in them (rz_rear). -mirrors-plain: what the glass gives back to the camera, as before.
    private static let rear: Float = LaunchArgs.all.contains("-mirrors-plain") ? 0 : 1
    struct U {
        var body: simd_float4x4; var wheelX, wheelY, wheelZ, wheelAt, headX, headY, headZ, headAt, frame, eye, sun, turn, nowU, nowV, lamp, gives, shadeX, shadeY, shadeZ: SIMD4<Float>; var stand: simd_float4x4; var spin, steer, axle0, axle1, axle2, axle3, offA, offB, run, strip, sh0, sh1, sh2, sh3, sh4, sh5, sh6, sh7, sh8: SIMD4<Float>
    }
    private func turned(_ axis: SIMD3<Float>, _ a: Float) -> [SIMD4<Float>] {          // the rows of a turn about an axis
        let c: Float = cos(a), s: Float = sin(a), t: Float = 1 - c, x: Float = axis.x, y: Float = axis.y, z: Float = axis.z
        return [SIMD4<Float>(t * x * x + c, t * x * y - s * z, t * x * z + s * y, 0), SIMD4<Float>(t * x * y + s * z, t * y * y + c, t * y * z - s * x, 0), SIMD4<Float>(t * x * z - s * y, t * y * z + s * x, t * z * z + c, 0)]
    }
    func say(body: simd_float4x4, stand: simd_float4x4, spin: SIMD4<Float>, eye: SIMD3<Float>, sun: SIMD3<Float>, shines: Bool, yaw: Float, between: Float, road: Playback.PZU, lamps: SIMD4<Float>, speed: Float = 0) -> U {
        let turn: Float = RealCar.wheelTurn(0.5 * (CarBody.steer.x + CarBody.steer.y), most: most); let w = turned(wheelAxis, -turn)
        let at: Float = max(0, min(Float(frames) - 1.001, (turn / most * 0.5 + 0.5) * Float(frames - 1))); let whole: Float = floor(at)
        // the head looks a little into the bend, and goes the other way when the car pushes him
        let mirrorsAndLight: Float = RealCar.rear + (litAll ? 2 : 0)
        let q: SIMD3<Float> = RealCar.sway; let hz = turned(SIMD3<Float>(0, 0, 1), q.z), hy = turned(SIMD3<Float>(0, 1, 0), q.x), hx = turned(SIMD3<Float>(1, 0, 0), -q.y)
        func times(_ a: [SIMD4<Float>], _ b: [SIMD4<Float>]) -> [SIMD4<Float>] { return a.map { r in b[0] * r.x + b[1] * r.y + b[2] * r.z } }; let h = times(times(hy, hx), hz)
        // (what the car drives while a frame stands on the screen: what it mirrors is seen smeared by that much, as an eye or an open shutter sees it)
        let frameWay: Float = RealCar.stillEnv ? 0 : min(abs(speed) / 120, 1.2); let run = SIMD4<Float>(cos(yaw) * frameWay, sin(yaw) * frameWay, frameWay > 0.02 ? 1 : 0, slice)
        var headTurn: SIMD4<Float> = h[0]; headTurn.w = wheels(spin.z)
        // the sun's view of the car: a square of 5.1 m
        let up: SIMD3<Float> = abs(sun.z) > 0.95 ? SIMD3<Float>(1, 0, 0) : SIMD3<Float>(0, 0, 1); let X: SIMD3<Float> = simd_normalize(simd_cross(up, sun)), Y: SIMD3<Float> = simd_cross(sun, X), mid = SIMD3<Float>(0.15, 0, 0.55), e: Float = 1 / 2.55, d: Float = 1 / 5.4
        return U(body: body, wheelX: w[0], wheelY: w[1], wheelZ: w[2], wheelAt: SIMD4<Float>(wheelAt, 0), headX: headTurn, headY: h[1], headZ: h[2], headAt: SIMD4<Float>(head.x, head.y, head.z - 0.03, which == "4" ? 1 : 0), frame: SIMD4<Float>(whole, at - whole, 0, Float(armCount)),
                 eye: SIMD4<Float>(eye, 0), sun: SIMD4<Float>(sun, shines ? 1 - RealCar.cloud : 0), turn: SIMD4<Float>(cos(yaw), sin(yaw), between, 1 - 0.22 * RealCar.cloud), nowU: road.nowU, nowV: road.nowV, lamp: lamps, gives: SIMD4<Float>(2.2, 2.07, 2.0, mirrorsAndLight),
                 shadeX: SIMD4<Float>(X * e, -simd_dot(X, mid) * e), shadeY: SIMD4<Float>(Y * e, -simd_dot(Y, mid) * e), shadeZ: SIMD4<Float>(-sun * d, 0.5 + simd_dot(sun, mid) * d), stand: stand, spin: spin, steer: SIMD4<Float>(cos(CarBody.steer.x), sin(CarBody.steer.x), cos(CarBody.steer.y), sin(CarBody.steer.y)), axle0: axles[0], axle1: axles[1], axle2: axles[2], axle3: axles[3], offA: offA, offB: offB, run: run, strip: strip, sh0: light[0], sh1: light[1], sh2: light[2], sh3: light[3], sh4: light[4], sh5: light[5], sh6: light[6], sh7: light[7], sh8: light[8])
    }
    // ---- The car that stands is not drawn afresh 120 times a second (25 December): what the last picture was drawn from is kept, and as long as nothing in it has changed by more than nobody can see (a
    // twentieth of a pixel, half a hundredth of the sun as a cloud goes over it) that picture is laid in again.
    private var said: U?, saidA: ObjectIdentifier?, saidB: ObjectIdentifier?, shaded: U?
    func remember(_ u: U, from a: MTLTexture, _ b: MTLTexture) { said = u; saidA = ObjectIdentifier(a); saidB = ObjectIdentifier(b) }
    func forget() { said = nil }
    private static func apart(_ a: simd_float4x4, _ b: simd_float4x4) -> Bool {
        for k in 0..<4 { if simd_reduce_max(simd_abs(a[k] - b[k])) > 0.01 { return true } }; return false }
    private static func apart(_ a: SIMD4<Float>, _ b: SIMD4<Float>, _ most: Float) -> Bool { return simd_reduce_max(simd_abs(a - b)) > most }
    private static func parts(_ u: U) -> [SIMD4<Float>] { return [u.wheelX, u.wheelY, u.wheelZ, u.wheelAt, u.headX, u.headY, u.headZ, u.headAt, u.frame, u.shadeX, u.shadeY, u.shadeZ, u.spin, u.steer] }
    func same(_ u: U, from a: MTLTexture, _ b: MTLTexture) -> Bool {
        guard let o = said, saidA == ObjectIdentifier(a), saidB == ObjectIdentifier(b) else { return false }
        if RealCar.apart(o.body, u.body) || RealCar.apart(o.stand, u.stand) { return false }
        if abs(o.sun.w - u.sun.w) > 0.005 || abs(o.turn.w - u.turn.w) > 0.0015 || abs(o.turn.z - u.turn.z) > 0.002 { return false }
        if RealCar.apart(o.eye, u.eye, 0.0008) || RealCar.apart(o.nowU, u.nowU, 1e-5) || RealCar.apart(o.nowV, u.nowV, 2e-6) || RealCar.apart(o.lamp, u.lamp, 0.004) || RealCar.apart(o.gives, u.gives, 0.004) { return false }
        let s = SIMD4<Float>(o.sun.x - u.sun.x, o.sun.y - u.sun.y, o.sun.z - u.sun.z, 0), t = SIMD4<Float>(o.turn.x - u.turn.x, o.turn.y - u.turn.y, 0, 0); if simd_reduce_max(simd_abs(s)) > 2e-4 || simd_reduce_max(simd_abs(t)) > 2e-4 { return false }
        for (p, q) in zip(RealCar.parts(o), RealCar.parts(u)) where RealCar.apart(p, q, 2e-4) { return false }
        return true
    }
    /// The same while the car drives (25 December): moved by less than half of one of its 5 mm points it is not drawn afresh. Wheels that turn fast do not count: from one frame to the next their spokes stand anywhere.
    func nearShade(_ u: U) -> Bool {
        guard let o = shaded, keepSun, !RealCar.sunEach, u.spin.z > 0.05, o.spin.z > 0.05 else { return false }
        let a: [SIMD4<Float>] = [o.shadeX, o.shadeY, o.shadeZ], b: [SIMD4<Float>] = [u.shadeX, u.shadeY, u.shadeZ]; for k in 0..<3 { if RealCar.apart(a[k], b[k], 2e-4) { return false } }
        let c: [SIMD4<Float>] = [o.wheelX, o.wheelY, o.wheelZ, o.headX, o.headY, o.headZ, o.steer], d: [SIMD4<Float>] = [u.wheelX, u.wheelY, u.wheelZ, u.headX, u.headY, u.headZ, u.steer]; for k in 0..<7 { if RealCar.apart(c[k], d[k], 5e-3) { return false } }
        let was: Float = o.frame.x + o.frame.y, now: Float = u.frame.x + u.frame.y; return abs(was - now) < 0.03
    }
    /// (the map of before is looked up as it was drawn)
    func asShaded(_ u: inout U) { if let o = shaded { u.shadeX = o.shadeX; u.shadeY = o.shadeY; u.shadeZ = o.shadeZ } }
    /// Is the map of what the car keeps the sun from still right?
    func sameShade(_ u: U) -> Bool {
        guard let o = shaded else { return false }; for (p, q) in zip(RealCar.parts(o), RealCar.parts(u)) where RealCar.apart(p, q, 2e-4) { return false }; return true
    }
    /// What the car keeps the sun from, seen from the sun: its body, its cabin and driver, its wheels (its glass lets it through).
    func shadow(_ cb: MTLCommandBuffer, _ u: inout U, body: CarBody) {
        let rp = MTLRenderPassDescriptor(); rp.depthAttachment.texture = shade; rp.depthAttachment.loadAction = .clear; rp.depthAttachment.storeAction = .store; rp.depthAttachment.clearDepth = 1
        PassClock.mark(cb, rp, "car, from the sun"); guard let enc = cb.makeRenderCommandEncoder(descriptor: rp) else { return }; shaded = u; enc.label = "car, from the sun"; enc.setDepthStencilState(body.nearer); enc.setCullMode(.none)
        enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1)
        enc.setRenderPipelineState(sunDepth); enc.setVertexBuffer(corners, offset: 0, index: 0); enc.setVertexBuffer(arms, offset: 0, index: 2); sunMaps += 1
        if useLess, let l = less, let q = l.sunList(u.sun) { sunTriangles = q.count / 3; enc.drawIndexedPrimitives(type: .triangle, indexCount: q.count, indexType: .uint32, indexBuffer: q.buffer, indexBufferOffset: 0) }
        else { sunTriangles = (solid + turning) / 3; enc.drawIndexedPrimitives(type: .triangle, indexCount: solid + turning, indexType: .uint32, indexBuffer: triangles, indexBufferOffset: 0) }
        enc.endEncoding()
    }
    private static let fourWheels: Bool = LaunchArgs.all.contains("-wheels-four")
    /// The wheels turn so fast that their spokes are one veil (radians while a frame stands). Told to the shader in headX.w.
    private func wheels(_ spin: Float) -> Float { return which != "4" || RealCar.fourWheels || spin < 0.22 ? -1 : spin > 0.30 ? 1 : 0 }          // (1: no spokes, the veil; 0: both; -1: no veil)
    func veiled(_ u: U) -> Bool { return u.headX.w > 0.5 }
    func draw(_ enc: MTLRenderCommandEncoder, _ said: U, _ a: MTLTexture, _ b: MTLTexture, road: MTLTexture?, body: CarBody, marks: Bool = false) {
        var u = said; let paint: MTLRenderPipelineState = marks ? (paintMarked ?? self.paint) : self.paint, glass: MTLRenderPipelineState = marks ? (glassMarked ?? self.glass) : self.glass
        let veil: Bool = veiled(u)
        let n = MemoryLayout<U>.stride; enc.setVertexBuffer(corners, offset: 0, index: 0); enc.setVertexBytes(&u, length: n, index: 1); enc.setVertexBuffer(arms, offset: 0, index: 2); enc.setFragmentBytes(&u, length: n, index: 1); enc.setFragmentBuffer(table, offset: 0, index: 3)
        enc.setFragmentTexture(a, index: 0); enc.setFragmentTexture(b, index: 1); enc.setFragmentTexture(shade, index: 2); enc.setFragmentTexture(road, index: 3); enc.setFragmentTexture(plate ?? road, index: 4); enc.setFragmentTexture(near?.map ?? none3, index: 5); enc.setFragmentTexture(world?.strips ?? none2, index: 6); enc.setFragmentTexture(world?.far ?? none2, index: 7); enc.setFragmentTexture(world?.streaks ?? none2, index: 8)
        enc.setFragmentSamplerState(body.plain, index: 0); enc.setFragmentSamplerState(body.asks, index: 1); enc.setFragmentSamplerState(wrap, index: 2)
        // (where each kind's triangles are: solid, turning, glass)
        var list: MTLBuffer = triangles, solid0 = solid, turning0 = turning, glassFrom = (solid + turning) * 4, clear0 = clear, glassIn: MTLBuffer = triangles
        if useLess, let l = less { let q: CarLess.List = l.list(u.eye); list = q.buffer; solid0 = q.solid; turning0 = q.turning; glassIn = l.glass; glassFrom = 0; clear0 = l.glassCount; if q.whole { wholeFrames += 1 } }
        enc.setRenderPipelineState(paint); enc.setDepthStencilState(body.nearer); if solid0 > 0 { enc.drawIndexedPrimitives(type: .triangle, indexCount: solid0, indexType: .uint32, indexBuffer: list, indexBufferOffset: 0) }
        // what turns: slowly, as it stands; fast, four times on its way through the open shutter, each time in one of a pixel's four samples
        let wide: Float = u.spin.z
        let once: Bool = wide < 0.05 || veil, times: Int = once ? 1 : 4; let sent: Int = solid0 + turning0 * times + clear0; sentTriangles = sent / 3
        if turning0 == 0 { } else if once { u.frame.z = 0; enc.setVertexBytes(&u, length: n, index: 1); enc.drawIndexedPrimitives(type: .triangle, indexCount: turning0, indexType: .uint32, indexBuffer: list, indexBufferOffset: solid0 * 4) }
        else if marks, let m = marker, let on = marking, let by = marked {          // (in a pixel's sample k stands the wheel k quarters on its way: the samples are marked first, where the four wheels can be, then each drawing fills its own)
            enc.setRenderPipelineState(m); enc.setDepthStencilState(on); for k in 0..<4 { var one = UInt32(1) << UInt32(k); enc.setFragmentBytes(&one, length: 4, index: 4); enc.setStencilReferenceValue(UInt32(k) + 1); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 36, instanceCount: 4) }
            enc.setRenderPipelineState(paint); enc.setDepthStencilState(by)
            for k in 0..<4 { u.frame.z = (Float(k) + 0.5) / 4 - 0.5; enc.setStencilReferenceValue(UInt32(k) + 1); enc.setVertexBytes(&u, length: n, index: 1); enc.drawIndexedPrimitives(type: .triangle, indexCount: turning0, indexType: .uint32, indexBuffer: list, indexBufferOffset: solid0 * 4) }
            u.frame.z = 0; enc.setVertexBytes(&u, length: n, index: 1)
        }
        else {
            enc.setRenderPipelineState(partly)
            for k in 0..<4 { u.frame.z = (Float(k) + 0.5) / 4 - 0.5; var one = UInt32(1) << UInt32(k); enc.setVertexBytes(&u, length: n, index: 1); enc.setFragmentBytes(&one, length: 4, index: 4); enc.drawIndexedPrimitives(type: .triangle, indexCount: turning0, indexType: .uint32, indexBuffer: list, indexBufferOffset: solid0 * 4) }
            u.frame.z = 0; enc.setVertexBytes(&u, length: n, index: 1)
        }
        drawn += 1
        enc.setRenderPipelineState(glass); enc.setDepthStencilState(look); enc.drawIndexedPrimitives(type: .triangle, indexCount: clear0, indexType: .uint32, indexBuffer: glassIn, indexBufferOffset: glassFrom)
    }

    /// (compiled together with Playback.source and CarBody.source). What stands between the marks is compiled for the check in the cloud's machine as well (cabin/look.py): plain arithmetic only.
    static let source = """
    // ---- The car lit live (Real.swift)
    struct RZC { packed_short4 at; packed_short4 n; uchar4 l; uint s; };          // a corner: tenths of a millimetre, which part + 32 times its material; its normal, its number in the arms' frames; how much light reaches it (rgb), how open it lies
    struct RZA { short4 at; short4 n; };
    //<lit>
    // eye: the camera in the leaning body's axes, w: the clock; sun: toward the sun there, w: 1 it shines; turn: from the body's axes to the panorama's (cos, sin of the car's heading), z: the mix of the two panoramas, w: their brightness;
    // nowU, nowV: the map of the road's sun; gives.w: 1: the mirrors as the driver sees them, 2 more: asks for the sun's shadow everywhere (-car-lit-all); lamp: how bright the tail lamps, the rain lamp, how hot the discs in front and behind; what the sun gives (rgb over pi); shadeX, Y, Z: the map of depth from the sun
    struct RZU { float4x4 body; float4 wheelX; float4 wheelY; float4 wheelZ; float4 wheelAt; float4 headX; float4 headY; float4 headZ; float4 headAt; float4 frame; float4 eye; float4 sun; float4 turn; float4 nowU; float4 nowV; float4 lamp; float4 gives; float4 shadeX; float4 shadeY; float4 shadeZ; float4x4 stand; float4 spin; float4 steer; float4 axle[4]; float4 offA; float4 offB; float4 run; float4 strip; float4 sh[9]; };
    struct RZP { float3 at; float3 n; float3 v; float3 light; float open; float lit; float wide; int part; float extra; };          // a point: its place, its normal, toward the camera, the light that reaches it, how open it lies, how much of the sun, how much the mirrored direction turns from pixel to pixel; what dress.py wrote down for it (lamp: how high in it, 0 to 1)
    // (25 December, night: the side away from the sun was at 5 % where its own shadow on the asphalt beside it was at 9.5, joints and the wing's underside at nought: ink, not paint. So much light does reach it, but the pictures' own tone curve takes
    // most of what is darker than 8 % away. A painter's lift, then, not physics: more of the light round it where the sun does not reach, nothing where it does, and in gaps and under edges never quite none. -car-shade X: 1, 0: as before, at most 2)
    #ifndef RZ_LONG
    #define RZ_LONG 2.2
    #endif
    #ifndef CAR_SHADE
    #define CAR_SHADE 1.0
    #endif
    static inline float rz_fresnel(float c) { float m = 1.0 - c; float m2 = m * m; return m2 * m2 * m; }
    static inline float3 rz_split(float3 f0, float rough, float c) {          // (what a rough metal gives back of an even light)
        float4 r = rough * float4(-1.0, -0.0275, -0.572, 0.022) + float4(1.0, 0.0425, 1.04, -0.04); float a = min(r.x * r.x, exp2(-9.28 * c)) * r.x + r.y; return f0 * (-1.04 * a + r.z) + (1.04 * a + r.w); }
    /// Where this ray leads, as the panorama's camera (in the car's middle, 0.75 m up) would look for it; w: how much of the light there the car itself takes away from the road under it.
    // offA, offB (25 December): the car against the places of the two panoramas (metres, xy). Until then the ray was looked up as if both had been taken where the car is: what stands near faded out at one place and in at another, fourteen
    // times a second at 300 km/h, instead of running along the paint. Now each panorama is asked for the place the ray truly meets: the road, or what stands behind the rail on the right (offA.z: how far off, up to some five metres high), and
    // else something far away. (Tried on panoramas 12 m apart against the one between them: the lane's dashes fall where they belong.) Gives the way for the one ahead in `ahead`; offB.zw: to the road's right; offA.w: 0: as before
    static inline float4 rz_way(float3 at, float3 r, constant RZU &u, thread float3 &ahead) {
        float t = 14.0, dark = 1.0;
        if (r.z < -0.01) { float g = max(at.z, 0.02) / -r.z; if (g < t) { t = g; float2 h = at.xy + r.xy * g; float2 q = max(abs(h - float2(0.12, 0.0)) - float2(1.95, 0.72), 0.0); dark = 0.10 + 0.90 * smoothstep(0.0, 0.55, length(q));
            float2 s = max(abs(h + u.sun.xy / max(u.sun.z, 0.2) * 0.45 - float2(0.05, 0.0)) - float2(1.95, 0.85), 0.0); dark *= 1.0 - 0.62 * u.sun.w * (1.0 - smoothstep(0.0, 0.18, length(s))); } }
        if (u.offA.w > 0.5) {
            float2 rw = float2(r.x * u.turn.x - r.y * u.turn.y, r.x * u.turn.y + r.y * u.turn.x); float near = max(-r.z, 0.0) / max(at.z, 0.02), g = max(rw.x * u.offB.z + rw.y * u.offB.w, 0.0) / u.offA.z;
            near = clamp(max(near, g * (1.0 - smoothstep(3.0, 7.0, at.z + r.z / max(g, 1e-3)))), 0.0025, 50.0); float3 x = at + r * (1.0 / near); float2 w = float2(x.x * u.turn.x - x.y * u.turn.y, x.x * u.turn.y + x.y * u.turn.x);
            ahead = normalize(float3(w.x + u.offB.x, w.y + u.offB.y, x.z - 0.75)); float3 back = normalize(float3(w.x + u.offA.x, w.y + u.offA.y, x.z - 0.75)); return float4(back, dark); }
        float3 d = normalize(at + r * t - float3(0.0, 0.0, 0.75)); ahead = float3(d.x * u.turn.x - d.y * u.turn.y, d.x * u.turn.y + d.y * u.turn.x, d.z); return float4(ahead, dark);
    }
    // ---- 25 December, evening. What a ray from the paint meets is looked up in a map of how far off things stand (playback/near.py: car-near.bin, from the panoramas themselves: at which distance four of them agree), for every two metres of the road;
    // both panoramas are asked for that very place of the world, so what they show falls together and runs along the paint with the car. Without the map (offA.w < 1.5) as before: rz_way.
    // a, b: where in the two panoramas; da, db: how far that place runs there while the car drives a frame's way (run.xy, metres of the world); dark: as rz_way's w
    struct RZS { float2 a; float2 b; float2 da; float2 db; float dark; };
    static inline float2 rz_uv(float3 d) { return float2(0.5 - atan2(d.y, d.x) * 0.15915494, acos(clamp(d.z / length(d), -1.0, 1.0)) * 0.31830989); }
    static inline float2 rz_runs(float3 d, float2 m) { float r2 = max(d.x * d.x + d.y * d.y, 1e-4), l2 = r2 + d.z * d.z; return float2((d.y * m.x - d.x * m.y) / r2 * 0.15915494, d.z * (d.x * m.x + d.y * m.y) / (l2 * sqrt(r2)) * 0.31830989); }
    static inline float2 rz_oct(float3 d) { float z = max(d.z / length(d) + 0.1, 0.0) * length(d), s = abs(d.x) + abs(d.y) + z; float2 q = float2(d.x + d.y, d.x - d.y) / s; return q * 0.5 + 0.5; }          // (the half of all directions over a little below the horizon, as a square; what lies along the road is in its corners)
    static inline RZS rz_meet(float3 at, float3 r, constant RZU &u, RZENV) {
        RZS q; q.da = float2(0.0, 0.0); q.db = q.da;
        if (u.offA.w < 1.5) { float3 wb; float4 w = rz_way(at, r, u, wb); q.a = rz_uv(w.xyz); q.b = rz_uv(wb); q.dark = w.w; return q; }
        float down = max(-r.z, 0.0) / max(at.z, 0.02), dark = 1.0;
        if (down > 0.07) { float2 h = at.xy + r.xy / down; float2 k = max(abs(h - float2(0.12, 0.0)) - float2(1.95, 0.72), 0.0); dark = 0.10 + 0.90 * smoothstep(0.0, 0.55, length(k));
            float2 s = max(abs(h + u.sun.xy / max(u.sun.z, 0.2) * 0.45 - float2(0.05, 0.0)) - float2(1.95, 0.85), 0.0); dark *= 1.0 - 0.62 * u.sun.w * (1.0 - smoothstep(0.0, 0.18, length(s))); }
        float3 rw = float3(r.x * u.turn.x - r.y * u.turn.y, r.x * u.turn.y + r.y * u.turn.x, r.z);          // (in the world's axes, from the point over the road where a panorama's camera would stand)
        float2 o = u.offA.xy + (u.offB.xy - u.offA.xy) * u.turn.z; float3 aw = float3(at.x * u.turn.x - at.y * u.turn.y + o.x, at.x * u.turn.y + at.y * u.turn.x + o.y, at.z - 0.75);
        float side = rw.x * u.offB.z + rw.y * u.offB.w, from = aw.x * u.offB.z + aw.y * u.offB.w, s = side < 0.0 ? -1.0 : 1.0; from = from * s; side = side * s;
        // (first as if a wall stood eight metres to the right, twenty to the left: where that is met, seen from the lane's middle, the map is asked)
        float one = s > 0.0 ? 0.125 : 0.05, first = max(max(down, side * one / max(1.0 - from * one, 0.3)), 0.004), far = rz_near(rz_oct(aw + rw * (1.0 / first)), u.run.w, RZTEX);
        float near = clamp(max(down, side * far / max(1.0 - from * far, 0.3)), 2e-4, 50.0); float3 x = aw + rw * (1.0 / near), a = x + float3(u.offA.x - o.x, u.offA.y - o.y, 0.0), b = x + float3(u.offB.x - o.x, u.offB.y - o.y, 0.0);
        q.a = rz_uv(a); q.b = rz_uv(b); q.dark = dark; if (u.run.z > 0.5) { q.da = rz_runs(a, u.run.xy); q.db = rz_runs(b, u.run.xy); } return q;
    }
    /// What both show there, mixed, in light. fast: as an open shutter sees it: four looks along the way it runs in a frame, one after the other from either panorama, each as soft as the way from one to the next is long.
    static inline float3 rz_told(RZS q, float level_, constant RZU &u, RZENV) { return rz_done(rz_two(q.a, q.b, level_, u.turn.z, RZTEX)) * u.turn.w; }
    static inline float3 rz_fast(RZS q, float level_, constant RZU &u, RZENV) {
        float2 g = max(abs(q.da), abs(q.db)) * float2(1536.0, 768.0); float way = min(max(g.x, g.y), 80.0); if (way < 1.5) return rz_told(q, level_, u, RZTEX);
        float k = way / max(max(g.x, g.y), 1.0), l = max(level_, min(way * RZ_STEP, 1.0) + clamp((way - 20.0) * 0.015, 0.0, RZ_SOFT)); float2 da = q.da * k, db = q.db * k;
        return rz_done((rz_two(q.a - da * 0.375, q.b - db * 0.125, l, u.turn.z, RZTEX) + rz_two(q.a + da * 0.125, q.b + db * 0.375, l, u.turn.z, RZTEX)) * RZ_HALF) * u.turn.w;
    }
    /// The light of all sides that falls on a matt surface which looks this way (world's axes): nine numbers for each colour, worked out beforehand; without them the panoramas' softest step is asked.
    static inline float3 rz_fall(float3 n, constant RZU &u, RZENV) {
        if (u.offA.w < 1.5) return rz_env(n, 6.0, u, RZTEX);
        float3 c = u.sh[0].xyz + u.sh[1].xyz * n.y + u.sh[2].xyz * n.z + u.sh[3].xyz * n.x + u.sh[4].xyz * (n.x * n.y) + u.sh[5].xyz * (n.y * n.z) + u.sh[6].xyz * (3.0 * n.z * n.z - 1.0) + u.sh[7].xyz * (n.x * n.z) + u.sh[8].xyz * (n.x * n.x - n.y * n.y);
        return max(c, float3(0.0)) * u.turn.w; }
    // ---- 26 December. The same place of the paint asks one picture for as long as it is near: a ray meets the road, or a slope from nine metres to the left of the lane or five to the right, rising away from it as the jungle does (medians of car-near.bin), on which everything beside the road is drawn once for the whole
    // kilometre (world.py); what is not there, or farther along than some hundred metres, is the sky, the sea and the hills from pictures that have nothing near in them and change over a hundred metres. So all that is mirrored slides along with
    // the car's own way, evenly, and nothing changes its shape or fades. wide: how far the mirrored direction turns from one point of the screen to the next; rough: the same for the metal itself. w: how much light the car leaves there (rz_way's w)
    static inline float4 rz_world(float3 at, float3 r, float wide, constant RZU &u, RZENV) {
        float2 ahead = float2(-u.offB.w, u.offB.z), over = float2(u.offB.z, u.offB.w); float3 rw = float3(r.x * u.turn.x - r.y * u.turn.y, r.x * u.turn.y + r.y * u.turn.x, r.z); float2 o = u.offA.xy + (u.offB.xy - u.offA.xy) * u.turn.z;
        float2 aw = float2(at.x * u.turn.x - at.y * u.turn.y + o.x, at.x * u.turn.y + at.y * u.turn.x + o.y); float px = aw.x * ahead.x + aw.y * ahead.y, py = aw.x * over.x + aw.y * over.y, dx = rw.x * ahead.x + rw.y * ahead.y, dy = rw.x * over.x + rw.y * over.y;
        float tg = max(at.z, 0.02) / max(-r.z, 1e-4), yg = py + dy * tg, dark = 1.0; bool road = r.z < -1e-3 && yg > -6.9 && yg < 3.7;
        if (tg < 14.0) { float2 h = at.xy + r.xy * tg; float2 k = max(abs(h - float2(0.12, 0.0)) - float2(1.95, 0.72), 0.0); dark = 0.10 + 0.90 * smoothstep(0.0, 0.55, length(k));
            float2 s = max(abs(h + u.sun.xy / max(u.sun.z, 0.2) * 0.45 - float2(0.05, 0.0)) - float2(1.95, 0.85), 0.0); dark *= 1.0 - 0.62 * u.sun.w * (1.0 - smoothstep(0.0, 0.18, length(s))); }
        const float lean = dy > 0.0 ? 0.56 : 0.9, facing = max(abs(dy) - lean * r.z, 1e-3); float tw = (dy > 0.0 ? 5.0 + lean * at.z - py : 9.0 + lean * at.z + py) / facing, t = road ? tg : tw, away = t * sqrt(dx * dx + dy * dy), there = 1.0 - smoothstep(45.0, 110.0, away); RZ_T4 c = RZ_T4(0.0);
        if (there > 0.0) {
            float s = clamp(u.strip.x + px + dx * t, 0.0, u.strip.z), i = min(floor(s / 160.0), 6.0), v = road ? (5.5 - yg) / 16.0 : (15.0 - at.z - r.z * t) / 16.0, slice = i + (road ? 7.0 : dy < 0.0 ? 0.0 : 14.0);
            // (smeared by a little over two frames' way: with one alone a trunk still stood in another place in every frame, two of its widths on. From 100 km/h on from the streaks: along the road as long as that, across it as sharp as ever)
            float way = 24.0 * RZ_LONG * sqrt(u.run.x * u.run.x + u.run.y * u.run.y), wide1 = 17.0 * t * wide / sqrt(max(road ? -r.z : facing, 0.06)), q = way * 0.25 / 4096.0, fast = clamp((way - 8.0) * 0.25, 0.0, 1.0); float2 uv = float2((s - 160.0 * i + 5.33333) * 24.0 / 4096.0, v);
            if (fast < 1.0) { float l = clamp(log2(max(max(wide1, way * 0.5), 1.0)), 0.0, 5.0); c = way > 1.5 ? (rz_beside(uv - float2(q, 0.0), slice, l, RZTEX) + rz_beside(uv + float2(q, 0.0), slice, l, RZTEX)) * RZ_T(0.5) : rz_beside(uv, slice, l, RZTEX); }
            if (fast > 0.0) { float l = clamp(log2(max(max(wide1 * 0.4, way * 0.0625), 1.0)), 0.0, 5.0); c = c * RZ_T(1.0 - fast) + (rz_streak(uv - float2(q, 0.0), slice, l, RZTEX) + rz_streak(uv + float2(q, 0.0), slice, l, RZTEX)) * RZ_T(0.5 * fast); }
            c = c * RZ_T(there); }
        RZ_T3 e = c.xyz; if (c.w < RZ_T(0.996)) e = e + rz_beyond(rz_uv(rw), u.strip.y, clamp(log2(max(wide * 171.0, 1.0)), 0.0, 5.0), RZTEX) * (RZ_T(1.0) - c.w);
        return float4(rz_plain(e) * u.turn.w, dark);
    }
    static inline float rz_sharp(float rough) { return rough < 0.1 ? rough * 10.0 : rough < 0.2 ? 1.0 + (rough - 0.1) * 10.0 : rough < 0.35 ? 2.0 + (rough - 0.2) / 0.15 : rough < 0.55 ? 3.0 + (rough - 0.35) * 5.0 : 4.0 + min((rough - 0.55) * 4.0, 1.0); }          // (which level of a panorama is as soft as this)
    static inline float rz_glint(float3 n, float3 h, float a2) { float c = max(dot(n, h), 0.0), d = c * c * (a2 - 1.0) + 1.0; return a2 / max(3.14159 * d * d, 1e-6); }
    static inline float3 rz_high(float3 c) { float p = max(c.x, max(c.y, c.z)); return c * (1.0 + 1.1 * smoothstep(0.55, 1.30, p)); }          // (the panorama's brightest greys stand for more light than they can hold)
    /// The mirrors (25 December): what the driver sees in them. Their glass is set for his eyes, so a camera behind the car would see across the car into it, and until now it saw the hill in the sea side's mirror and the sea in the hill side's, straight through
    /// the body. Now each place of the glass shows what it shows the man at the wheel: the road he has left, the right way round for a mirror, from the panoramas of this place, a little domed (3 m) as such glasses are.
    static inline float3 rz_rear(RZP p, constant RZU &u, RZENV) {
        float side = p.at.y < 0.0 ? -1.0 : 1.0; float3 n = normalize(float3(-0.696, side * -0.711, -0.101) + (p.at - float3(0.3635, side * 0.9885, 0.909)) * 0.33), d = reflect(normalize(p.at - float3(0.40, 0.0, 0.765)), n);
        // (looked up from where the panorama's camera stood, not from the glass: a metre to the side would bend every palm and pole at the horizon; what the car has moved since is taken in as on the paint: the road, or something forty metres off)
        float2 g = float2(d.x * u.turn.x - d.y * u.turn.y, d.x * u.turn.y + d.y * u.turn.x) / max(-d.z / 0.75, 0.025); float up = d.z / max(-d.z / 0.75, 0.025), on = u.offA.w > 0.5 ? 1.0 : 0.0;
        float3 back = normalize(float3(g.x + u.offA.x * on, g.y + u.offA.y * on, up)), wb = normalize(float3(g.x + u.offB.x * on, g.y + u.offB.y * on, up));
        if (u.strip.w > 0.5) return rz_high(rz_world(float3(0.0, 0.0, 0.75), d, p.wide, u, RZTEX).xyz) * float3(0.80, 0.83, 0.84);
        if (u.offA.w > 1.5) { RZS q = rz_meet(float3(0.0, 0.0, 0.75), d, u, RZTEX); float over = p.wide * length(u.eye.xyz - p.at) * 1.7; return rz_high(rz_fast(q, clamp(0.8 * log2(max(over * 244.5, 1.0)), 0.0, 1.3), u, RZTEX)) * float3(0.80, 0.83, 0.84); }
        float over = p.wide * length(u.eye.xyz - p.at) * 1.7; return rz_high(rz_env2(back, wb, clamp(0.8 * log2(max(over * 244.5, 1.0)), 0.0, 1.3), u, RZTEX)) * float3(0.80, 0.83, 0.84);          // (244.5: a panorama's pixels to a radian)
    }
    /// What is too fine for corners and triangles (26 December, cabin/dress.py gives the materials): 7 the lamps in front, 8 the brake discs, 9 the mesh deep in the openings, 10 a tyre's side, 11 the ends of the exhaust.
    static inline float rz_ring(float r, float at, float wide) { float x = (r - at) / wide; return x * exp(-x * x); }
    static inline void rz_made(RZP p, float4 ma, float4 mb, constant RZU &u, thread float3 &base, thread float3 &n, thread float &rough, thread float &glow) {
        if (mb.w > 11.5) return; const float dot1 = length(u.eye.xyz - p.at) * 3.8e-4;          // (one of the screen's points there, metres)
        if (mb.w < 7.5) {          // a dark case, five lenses, a bright line along the upper edge; seen a hand's breadth deep: what lies behind moves against the edge as the camera goes round
            const float side = p.at.y < 0.0 ? -1.0 : 1.0; const float3 along = float3(-0.451, side * 0.891, 0.05), up = normalize(cross(n, along)) * side; const float deep = 0.022 / max(dot(n, p.v), 0.3);
            const float s = (abs(p.at.y) - 0.441) / 0.32 - dot(p.v, along) * deep / 0.359, v = p.extra - dot(p.v, up) * deep / 0.05; const float line = smoothstep(0.80, 0.88, p.extra) + smoothstep(0.965, 0.985, (abs(p.at.y) - 0.441) / 0.32);
            const float k = s * 6.4 - 0.35, i = clamp(floor(k), 0.0, 4.0), q = length(float2((k - i - 0.5) * 1.15, (v - 0.44) * 1.05)) * 2.0;
            base = float3(0.018 + 0.30 * smoothstep(0.80, 0.86, q) * (1.0 - smoothstep(0.93, 0.98, q))); glow = 0.03 + 3.2 * min(line, 1.0) + (1.0 - smoothstep(0.30, 0.52, q)) * 2.4 + (1.0 - smoothstep(0.62, 0.84, q)) * 0.22; return; }
        if (mb.w < 8.5) {          // drilled, a trace of the pads on it
            const int w = p.part & 3; const float2 d = float2(p.at.x - u.axle[w].x, p.at.z - u.axle[w].z); const float r = length(d), still = 1.0 - clamp((u.spin.z - 0.02) * 30.0, 0.0, 1.0); base = float3(0.34, 0.33, 0.32) * (0.90 + 0.14 * sin(r * 2600.0) * clamp(1.0 - dot1 * 900.0, 0.0, 1.0)); float hole = 0.10;
            if (still > 0.0) { const float a = atan2(d.y, d.x) + ((w & 1) == 0 ? u.spin.x : u.spin.y), row = clamp(floor((r - 0.105) / 0.022), 0.0, 3.0), m = 24.0, t = a * m * 0.15915494 + row * 0.33; const float2 h = float2((t - floor(t) - 0.5) * 6.2831853 / m * r, r - (0.116 + 0.022 * row)); hole = mix(0.10, 1.0 - smoothstep(0.0034 - dot1, 0.0034 + dot1, length(h)), still); }
            base = base * (1.0 - 0.9 * hole); return; }
        if (mb.w < 9.5) {          // six-sided holes of 13 mm in black wire; from where a hole is less than three points wide only its mean
            const float3 g = abs(n); float2 q = (g.x > g.y ? float2(p.at.y, p.at.z) : float2(p.at.x, p.at.z)) / 0.013; const float2 b = float2(1.0, 1.7320508), h = b * 0.5; float2 x = q / b, y = (q - h) / b; x = (x - floor(x)) * b - h; y = (y - floor(y)) * b - h; const float2 z = abs(dot(x, x) < dot(y, y) ? x : y);
            const float in = max(z.x, z.x * 0.5 + z.y * 0.8660254), f = dot1 / 0.013, wire = mix(smoothstep(0.40 - f, 0.40 + f, in), 0.36, clamp(f * 4.5 - 0.6, 0.0, 1.0)); base = mix(float3(0.002), float3(0.085, 0.087, 0.092), wire); glow = 0.022 * wire; return; }
        if (mb.w < 10.5) {          // rings pressed into the rubber, a raised band between them, the shoulder's ribs
            const int w = p.part & 3; const float2 d = float2(p.at.x - u.axle[w].x, p.at.z - u.axle[w].z); const float r = length(d), near = clamp(1.6 - dot1 * 500.0, 0.0, 1.0); const float tilt = (rz_ring(r, 0.3035, 0.0016) - rz_ring(r, 0.3085, 0.0020) + rz_ring(r, 0.3300, 0.0022) - rz_ring(r, 0.3345, 0.0014) + rz_ring(r, 0.3375, 0.0014)) * 1.7 * near;
            n = normalize(n + float3(d.x, 0.0, d.y) * (tilt / max(r, 0.05))); const float band = smoothstep(0.3085, 0.3100, r) * (1.0 - smoothstep(0.3285, 0.3300, r)); base = base * (1.0 + 0.30 * band); rough = rough - 0.12 * band; return; }
        const float in = clamp((p.at.x + 1.862) / 0.15, 0.0, 1.0); base = mix(mix(ma.xyz, float3(0.60, 0.44, 0.24), smoothstep(0.10, 0.42, in)), float3(0.26, 0.30, 0.47), smoothstep(0.40, 0.85, in)); rough = mix(rough, 0.30, in);
    }
    static inline float3 rz_lit(RZP p, float4 ma, float4 mb, constant RZU &u, RZENV) {
        float3 n = p.n, v = p.v; if (ma.w < 0.025 && mb.x > 0.95 && (p.part == 2 || p.part == 3) && fmod(u.gives.w, 2.0) > 0.5) return rz_rear(p, u, RZTEX); float c = clamp(dot(n, v), 0.02, 1.0); float rough = ma.w, metal = mb.x, coat = mb.y; bool inside = p.part >= 8 && p.part < 12;
        float3 base = ma.xyz;
        const bool fresh = u.headAt.w > 0.5; if (mb.w > 4.5 && (mb.w < 5.5 || !fresh)) { float3 w = p.at / 0.005; float t = floor(w.x + w.z) + floor(w.y - w.z); t = t - 4.0 * floor(t / 4.0); float far = clamp(p.wide * 12.0, 0.0, 1.0); float k = mix(t < 1.5 ? 1.7 : 0.6, 1.1, far); base = base * k; }          // carbon: a twill of 5 mm tows
        float glow = 0.0; if (fresh && mb.w > 6.5) rz_made(p, ma, mb, u, base, n, rough, glow);
        if (mb.w > 5.5 && mb.w < 6.5) {          // midnight blue: the flakes in it bright blue where they face the eye, near black where they do not; two satin stripes
            float k = pow(c, 0.84); base = fresh ? mix(float3(0.006, 0.014, 0.044), float3(0.040, 0.092, 0.215), k) : mix(float3(0.006, 0.012, 0.034), float3(0.032, 0.066, 0.138), k); float y = abs(p.at.y), st = smoothstep(0.075, 0.085, y) * (1.0 - smoothstep(0.195, 0.205, y)); base = mix(base, float3(0.2, 0.202, 0.21), st); rough = mix(rough, 0.46, st); coat = mix(coat, 0.2, st); }
        float3 r = reflect(-v, n); if (r.z < -0.98) r.z = -0.98;
        // the light round it
        float3 e = inside ? 0.5 * (rz_fall(float3(0.0, 0.0, 1.0), u, RZTEX) + rz_fall(float3(0.0, 0.0, -1.0), u, RZTEX)) : rz_fall(float3(n.x * u.turn.x - n.y * u.turn.y, n.x * u.turn.y + n.y * u.turn.x, n.z), u, RZTEX);
        float3 f0 = mix(float3(0.04), base, metal); float3 colour = base * (1.0 - metal) * e * p.light; const float away = inside ? 0.0 : CAR_SHADE * (1.0 - smoothstep(0.0, 0.30, max(dot(n, u.sun.xyz), 0.0) * p.lit * u.sun.w));
        if (away > 0.0) { const float3 tint = mb.w > 5.5 && mb.w < 6.5 ? float3(0.88, 0.84, 1.30) : float3(0.95, 0.98, 1.10); const float under = clamp(0.75 - 0.45 * n.z, 0.3, 1.0), dark = min(1.0, 0.06 / max(dot(base, float3(0.25, 0.62, 0.13)), 0.06));          // (the paint's a little toward the open sky's blue: thrown back by a green hill alone it was teal; dark: what is light by itself, number plate, grey trim, needs none of it)
            colour += (base * (1.0 - metal) + 0.012 * coat) * e * tint * (away * dark * (4.4 * under * p.light + 0.28 * (1.0 - min(p.light.y, 1.0)))); }
        float hide = clamp(p.open * (inside ? 1.0 : 1.9) + (inside ? 0.0 : 0.04), 0.0, 1.0); float3 dim = inside ? p.light : float3(hide);
        const float ls = max(rz_sharp(rough), rz_sharp(p.wide * 0.5)); const bool one = u.strip.w > 0.5; RZS q; float4 w; float3 soft; q.dark = 1.0;
        if (one) {          // (what is softer still comes from the panoramas' softest steps: two mixed show nothing there)
            if (coat > 0.0) { w = rz_world(p.at, r, max(p.wide, mb.z), u, RZTEX); q.dark = w.w; }
            if (ls <= 3.3) { float4 k = rz_world(p.at, r, max(p.wide, 0.9 * rough), u, RZTEX); soft = k.xyz; q.dark = k.w; } else { float3 b; float4 k = rz_way(p.at, r, u, b); q.a = rz_uv(k.xyz); q.b = rz_uv(b); q.dark = k.w; soft = rz_told(q, ls, u, RZTEX); }
        } else { q = rz_meet(p.at, r, u, RZTEX); soft = rz_told(q, ls, u, RZTEX); }
        if (!inside) soft = soft * q.dark;
        colour += soft * rz_split(f0, rough, c) * dim;
        // the sun
        float s = max(dot(n, u.sun.xyz), 0.0) * p.lit * u.sun.w; float3 h = normalize(v + u.sun.xyz);
        if (s > 0.0) { float a = rough * rough, a2 = max(a * a, 1e-3); float3 f = f0 + (1.0 - f0) * rz_fresnel(max(dot(v, h), 0.0)); float g = 0.25 / mix(max(s * c, 0.05), 1.0, 0.5 * a + 0.5); colour += u.gives.xyz * s * (base * (1.0 - metal) + f * min(rz_glint(n, h, a2) * 3.14159 * g, 24.0)); }
        // the lacquer
        if (coat > 0.0) {
            float f = coat * (0.056 + 0.944 * rz_fresnel(c)); float3 m = rz_high(one ? w.xyz : rz_fast(q, max(rz_sharp(mb.z), rz_sharp(p.wide * 0.5)), u, RZTEX)) * (inside ? 1.0 : q.dark) * dim; colour = colour * (1.0 - f) + m * f;
            if (p.lit * u.sun.w > 0.0 && dot(n, u.sun.xyz) > 0.0) { float q = 2.0 - 2.0 * dot(n, h), s2 = 2.2e-4 + min(p.wide * p.wide * 0.09, 0.02); if (q < 0.12) colour += coat * p.lit * u.sun.w * u.gives.xyz * (30.0 * (2.2e-4 / s2) * exp(-q / s2) + 0.5 * exp(-q / max(0.0030, s2)) + 0.12 * exp(-q / 0.024)); }
        }
        if (mb.w > 2.5 && mb.w < 3.5) { float on = u.lamp.x; colour += fresh ? ma.xyz * (1.5 + 3.4 * on) * (0.40 + 0.80 * c) + float3(0.50, 0.10, 0.04) * ((0.35 + on) * c * c * c) : ma.xyz * (0.9 + 2.6 * on) * (0.45 + 0.75 * c); }          // the light guide and its points
        if (mb.w > 7.5 && mb.w < 8.5) { float t = clamp(((p.part < 18 ? u.lamp.z : u.lamp.w) - 0.55) / 0.45, 0.0, 1.0); colour += float3(1.10, 0.16, 0.02) * t * t * 1.2; }          // a disc glows when the brakes have worked
        else if (mb.w > 6.5) colour += float3(1.0, 1.04, 1.10) * (fresh ? glow : 0.55 + 0.9 * c);          // the lamps in front, lit by day; a little light on the mesh deep in the openings
        return colour;
    }
    /// The glass: what it mirrors, and how much of what lies behind it comes through.
    static inline float4 rz_pane(RZP p, constant RZU &u, RZENV) {
        float3 n = p.n, v = p.v; float c = clamp(dot(n, v), 0.02, 1.0), f = 0.043 + 0.957 * rz_fresnel(c); f = min(f * 1.75, 1.0); float3 r = reflect(-v, n); float hide = clamp(p.open * 1.9 + 0.04, 0.0, 1.0); float3 m;
        if (u.strip.w > 0.5) { float4 w = rz_world(p.at, r, p.wide, u, RZTEX); m = rz_high(w.xyz) * (w.w * hide * f); } else { RZS k = rz_meet(p.at, r, u, RZTEX); m = rz_high(rz_fast(k, rz_sharp(p.wide * 0.5), u, RZTEX)) * k.dark * hide * f; }
         float3 h = normalize(v + u.sun.xyz); float q = 2.0 - 2.0 * dot(n, h), s2 = 2.2e-4 + min(p.wide * p.wide * 0.09, 0.02);
        if (q < 0.12 && dot(n, u.sun.xyz) > 0.0) m += p.lit * u.sun.w * u.gives.xyz * (30.0 * (2.2e-4 / s2) * exp(-q / s2) + 0.4 * exp(-q / max(0.0030, s2)) + 0.08 * exp(-q / 0.024));
        return float4(m, (1.0 - f) * mix(0.62, 0.80, c));
    }
    //</lit>
    struct RZV { float4 position [[position]]; float3 loc [[center_perspective]]; float3 at [[centroid_perspective]]; float3 n [[centroid_perspective]]; float4 l [[centroid_perspective]]; int part [[flat]]; int mat [[flat]]; float extra [[centroid_perspective]]; };
    static inline void rz_place(const device RZC &q, constant RZU &u, const device RZA *arms, thread float3 &at, thread float3 &n, thread int &part) {
        at = float3(float(q.at.x), float(q.at.y), float(q.at.z)) * 1e-4; n = float3(float(q.n.x), float(q.n.y), float(q.n.z)) / 32767.0; part = int(q.at.w) & 31;
        if (part == 9) { float3 d = at - u.wheelAt.xyz; at = u.wheelAt.xyz + float3(dot(u.wheelX.xyz, d), dot(u.wheelY.xyz, d), dot(u.wheelZ.xyz, d)); n = float3(dot(u.wheelX.xyz, n), dot(u.wheelY.xyz, n), dot(u.wheelZ.xyz, n)); }
        else if (part == 11) { float3 d = at - u.headAt.xyz; at = u.headAt.xyz + float3(dot(u.headX.xyz, d), dot(u.headY.xyz, d), dot(u.headZ.xyz, d)); n = float3(dot(u.headX.xyz, n), dot(u.headY.xyz, n), dot(u.headZ.xyz, n)); }
        else if (part >= 12) {          // a wheel: what turns about its axle (frame.z: where in the shutter's time), then all but what is behind it steers
            int k = part & 3; float3 m = float3(u.axle[k].x, 0.0, u.axle[k].z), d = at - m;
            if (part < 20) { float a = (k & 1) == 0 ? u.spin.x : u.spin.y; a += u.spin.z * u.frame.z; float c = cos(a), q = sin(a); d = float3(d.x * c + d.z * q, d.y, d.z * c - d.x * q); n = float3(n.x * c + n.z * q, n.y, n.z * c - n.x * q); }
            if (k < 2) { float2 cs = k == 0 ? u.steer.xy : u.steer.zw; float y = d.y - u.axle[k].y; d = float3(d.x * cs.x - y * cs.y, d.x * cs.y + y * cs.x + u.axle[k].y, d.z); n = float3(n.x * cs.x - n.y * cs.y, n.x * cs.y + n.y * cs.x, n.z); }
            at = m + d;
        }
        else if (part == 10) { int i = int(q.n.w), a = int(u.frame.x), k = int(u.frame.w); const device RZA &p0 = arms[a * k + i], &p1 = arms[(a + 1) * k + i]; at = mix(float3(p0.at.xyz), float3(p1.at.xyz), u.frame.y) * 1e-4; n = mix(float3(p0.n.xyz), float3(p1.n.xyz), u.frame.y) / 32767.0; }
    }
    vertex RZV rz_vert(uint vid [[vertex_id]], const device RZC *c [[buffer(0)]], constant RZU &u [[buffer(1)]], const device RZA *arms [[buffer(2)]]) {
        RZV r; float3 at, n; int part; rz_place(c[vid], u, arms, at, n, part); r.loc = at; r.at = at; r.n = n; r.l = float4(c[vid].l) / 255.0; r.l.xyz = r.l.xyz * r.l.xyz * 2.0;
        if (u.headAt.w > 0.5 && u.headX.w > 0.5 && part >= 12 && part < 16) { float2 e = normalize(float2(at.x - u.axle[part & 3].x, at.z - u.axle[part & 3].z)); float t = r.n.x * e.y - r.n.z * e.x; r.n -= float3(e.y, 0.0, -e.x) * t; }          // (a tread that runs past shows no sides of its blocks)
        r.part = part; r.extra = part == 10 ? 0.0 : float(c[vid].n.w) / 32767.0; r.mat = int(c[vid].at.w) >> 5; r.position = (part == 4 || part >= 12) ? u.stand * float4(at, 1.0) : u.body * float4(at, 1.0); r.position.z = r.position.w - 12.0;
        if (u.headAt.w > 0.5 && part >= 16 && part < 20 && ((u.headX.w > 0.5 && c[vid].n.w > 16000) || (u.headX.w < -0.5 && c[vid].n.w < 0))) r.position.z = 2.0 * r.position.w;          // (RealCar.draw: the spokes of a fast wheel, the veil of a slow one; cut off by depth, so that a triangle that has corners of both only ends early)
        return r; }
    struct RZD { float4 position [[position]]; };
    static inline float4 rz_sunward(float3 at, constant RZU &u) { float4 p = float4(at, 1.0); return float4(dot(u.shadeX, p), dot(u.shadeY, p), dot(u.shadeZ, p), 1.0); }          // (-1 to 1, -1 to 1, 0 to 1: nearer the sun is less)
    vertex RZD rz_shade(uint vid [[vertex_id]], const device RZC *c [[buffer(0)]], constant RZU &u [[buffer(1)]], const device RZA *arms [[buffer(2)]]) { RZD r; float3 at, n; int part; rz_place(c[vid], u, arms, at, n, part); r.position = rz_sunward(at, u); if (u.headAt.w > 0.5 && part >= 16 && part < 20 && ((u.headX.w > 0.5 && c[vid].n.w > 16000) || (u.headX.w < -0.5 && c[vid].n.w < 0))) r.position.z = 2.0 * r.position.w; return r; }
    static inline RZP rz_point(RZV in, constant RZU &u, depth2d<float> shade, texture2d<half> road, sampler s, sampler asks) {
        RZP p; p.at = in.at; p.part = in.part; p.extra = in.extra; float3 e = u.eye.xyz - in.at; float far = length(e); p.v = e / far; float3 g = cross(dfdx(in.loc), dfdy(in.loc)); if (dot(g, u.eye.xyz - in.loc) < 0.0) g = -g; float gl = length(g); g = gl > 1e-14 ? g / gl : p.v;
        float3 n = normalize(in.n + 1e-6); if (dot(n, g) < 0.0) n = -n; float c = dot(n, p.v); if (c < 0.03) n = normalize(n + p.v * (0.03 - c)); p.n = n; p.light = in.l.xyz; p.open = in.l.w;
        float3 r = reflect(-p.v, n), a = dfdx(r), b = dfdy(r); p.wide = sqrt(max(dot(a, a), dot(b, b)));
        // (turned away from the sun its light counts for nothing in rz_lit and rz_pane: five looks at the maps for nothing on half of the car. gives.w: -car-lit-all)
        if (u.gives.w < 1.5 && (u.sun.w <= 0.0 || dot(n, u.sun.xyz) <= 0.0)) { p.lit = 0.0; return p; }
        float3 q = in.at + g * (0.004 + 0.010 * (1.0 - abs(dot(g, u.sun.xyz)))); float4 w = rz_sunward(q, u); float2 uv = float2(0.5 + 0.5 * w.x, 0.5 - 0.5 * w.y); float2 o = float2(1.1 / 1024.0, 0.45 / 1024.0);
        if (in.part >= 12 && in.part < 20 && u.spin.z > 0.2 && u.gives.w < 1.5) p.lit = shade.sample_compare(asks, uv, w.z, level(0.0));          // (a wheel that turns fast, four times over in every pixel: one look, its edge runs together with the next anyway)
        else p.lit = 0.25 * (shade.sample_compare(asks, uv + o, w.z, level(0.0)) + shade.sample_compare(asks, uv - o, w.z, level(0.0)) + shade.sample_compare(asks, uv + float2(-o.y, o.x), w.z, level(0.0)) + shade.sample_compare(asks, uv + float2(o.y, -o.x), w.z, level(0.0)));
        if (u.nowU.x != 0.0 || u.nowU.y != 0.0) { float4 k = float4(in.at, 1.0); p.lit *= float(road.sample(s, float2(dot(u.nowU, k), dot(u.nowV, k)), level(0.0)).r); } return p;
    }
    fragment BZO rz_frag(RZV in [[stage_in]], constant RZU &u [[buffer(1)]], constant float4 *table [[buffer(3)]], texture2d<half> envA [[texture(0)]], texture2d<half> envB [[texture(1)]], texture3d<half> nearMap [[texture(5)]], texture2d_array<half> strips [[texture(6)]], texture2d_array<half> farOff [[texture(7)]], texture2d_array<half> streaks [[texture(8)]], depth2d<float> shade [[texture(2)]], texture2d<half> road [[texture(3)]], texture2d<half> plate [[texture(4)]], sampler s [[sampler(0)]], sampler asks [[sampler(1)]], sampler wrap [[sampler(2)]]) {
        RZP p = rz_point(in, u, shade, road, s, asks); float4 a = table[in.mat * 2], b = table[in.mat * 2 + 1];
        if (b.w > 3.5 && b.w < 4.5) { float2 q = float2(0.5 - in.at.y / 0.3394, 0.5 - (in.at.z - b.z) / 0.0971); float3 c = float3(plate.sample(s, q, level(0.0)).rgb); a.xyz = c * c * 0.75; b.z = 0.05; }
        BZO o; o.colour = half4(pz_shown(half3(min(rz_lit(p, a, b, u, envA, envB, wrap, nearMap, strips, farOff, streaks, s), 8.0))), 1.0h); return o; }
    // where a wheel can be, however it steers and turns: a box round each; which of a pixel's samples it fills (the stencil gets that one's number)
    struct RZB { float4 position [[position]]; };
    vertex RZB rz_box(uint vid [[vertex_id]], uint w [[instance_id]], constant RZU &u [[buffer(1)]]) {
        const uchar corner[36] = { 0, 1, 3, 0, 3, 2, 4, 6, 7, 4, 7, 5, 0, 4, 5, 0, 5, 1, 2, 3, 7, 2, 7, 6, 0, 2, 6, 0, 6, 4, 1, 5, 7, 1, 7, 3 }; uint c = corner[vid]; float wide = w < 2 ? 0.36 : 0.30;
        float3 at = u.axle[w].xyz + float3((c & 4) != 0 ? 0.42 : -0.42, (c & 2) != 0 ? wide : -wide, (c & 1) != 0 ? 0.40 : -0.40); RZB r; r.position = u.stand * float4(at, 1.0); r.position.z = 0.5 * r.position.w; return r; }
    struct RZW { half4 colour [[color(0)]]; uint which [[sample_mask]]; };
    fragment RZW rz_mark(constant uint &one [[buffer(4)]]) { RZW o; o.colour = half4(0.0h); o.which = one; return o; }
    struct RZO { half4 colour [[color(0)]]; uint which [[sample_mask]]; };
    fragment RZO rz_frag_part(RZV in [[stage_in]], constant RZU &u [[buffer(1)]], constant float4 *table [[buffer(3)]], constant uint &one [[buffer(4)]], texture2d<half> envA [[texture(0)]], texture2d<half> envB [[texture(1)]], texture3d<half> nearMap [[texture(5)]], texture2d_array<half> strips [[texture(6)]], texture2d_array<half> farOff [[texture(7)]], texture2d_array<half> streaks [[texture(8)]], depth2d<float> shade [[texture(2)]], texture2d<half> road [[texture(3)]], sampler s [[sampler(0)]], sampler asks [[sampler(1)]], sampler wrap [[sampler(2)]]) {
        RZP p = rz_point(in, u, shade, road, s, asks); RZO o; o.colour = half4(pz_shown(half3(min(rz_lit(p, table[in.mat * 2], table[in.mat * 2 + 1], u, envA, envB, wrap, nearMap, strips, farOff, streaks, s), 8.0))), 1.0h); o.which = one; return o; }
    fragment BZO rz_glass(RZV in [[stage_in]], constant RZU &u [[buffer(1)]], constant float4 *table [[buffer(3)]], texture2d<half> envA [[texture(0)]], texture2d<half> envB [[texture(1)]], texture3d<half> nearMap [[texture(5)]], texture2d_array<half> strips [[texture(6)]], texture2d_array<half> farOff [[texture(7)]], texture2d_array<half> streaks [[texture(8)]], depth2d<float> shade [[texture(2)]], texture2d<half> road [[texture(3)]], sampler s [[sampler(0)]], sampler asks [[sampler(1)]], sampler wrap [[sampler(2)]]) {
        RZP p = rz_point(in, u, shade, road, s, asks); const float4 mb = table[in.mat * 2 + 1];
        if (mb.w > 11.5) { const float a = clamp(-p.extra, 0.0, 1.0) * smoothstep(0.22, 0.30, u.spin.z); BZO o; o.colour = half4(pz_shown(half3(min(rz_lit(p, table[in.mat * 2], mb, u, envA, envB, wrap, nearMap, strips, farOff, streaks, s), 8.0))) * half(a), half(1.0 - a)); return o; }          // (the spokes run together)
        float4 c = rz_pane(p, u, envA, envB, wrap, nearMap, strips, farOff, streaks, s); BZO o; o.colour = half4(pz_shown(half3(min(c.xyz, 8.0))), half(c.w)); return o; }
    """
    /// what `RZENV`, `RZTEX` and rz_env are on the phone (they stand before `source`)
    static var cloud: Float = 0          // how much of the sun a cloud takes where the car is
    static let around = """
    #define RZENV texture2d<half> envA, texture2d<half> envB, sampler wrap, texture3d<half> nearMap, texture2d_array<half> strips, texture2d_array<half> farOff, texture2d_array<half> streaks, sampler edge
    #define RZTEX envA, envB, wrap, nearMap, strips, farOff, streaks, edge
    #define RZ_STEP 0.05          // (how soft for so many pixels of way: the first step of a panorama is 3 pixels soft, the second 14: more than that and trees at 150 km/h were one green)
    #define RZ_SOFT 0.8
    #define RZ_HALF 0.5h
    static inline float rz_near(float2 uv, float at, texture2d<half> envA, texture2d<half> envB, sampler wrap, texture3d<half> nearMap, texture2d_array<half> strips, texture2d_array<half> farOff, texture2d_array<half> streaks, sampler edge) { return float(nearMap.sample(edge, float3(uv, at), level(0.0)).r) * 0.3; }          // (one over so many metres sideways of the road)
    static inline half3 rz_two(float2 a, float2 b, float level_, float mix_, texture2d<half> envA, texture2d<half> envB, sampler wrap, texture3d<half> nearMap, texture2d_array<half> strips, texture2d_array<half> farOff, texture2d_array<half> streaks, sampler edge) { return mix(envA.sample(wrap, a, level(level_)).rgb, envB.sample(wrap, b, level(level_)).rgb, half(mix_)); }
    #define rz_plain rz_done
    #define RZ_T4 half4
    #define RZ_T3 half3
    #define RZ_T half
    static inline half4 rz_beside(float2 uv, float which, float level_, texture2d<half> envA, texture2d<half> envB, sampler wrap, texture3d<half> nearMap, texture2d_array<half> strips, texture2d_array<half> farOff, texture2d_array<half> streaks, sampler edge) { return strips.sample(wrap, uv, uint(which), level(level_)); }
    static inline half4 rz_streak(float2 uv, float which, float level_, texture2d<half> envA, texture2d<half> envB, sampler wrap, texture3d<half> nearMap, texture2d_array<half> strips, texture2d_array<half> farOff, texture2d_array<half> streaks, sampler edge) { return streaks.sample(wrap, uv, uint(which), level(level_)); }
    static inline half3 rz_beyond(float2 uv, float which, float level_, texture2d<half> envA, texture2d<half> envB, sampler wrap, texture3d<half> nearMap, texture2d_array<half> strips, texture2d_array<half> farOff, texture2d_array<half> streaks, sampler edge) { uint k = uint(which); return mix(farOff.sample(wrap, uv, k, level(level_)).rgb, farOff.sample(wrap, uv, k + 1, level(level_)).rgb, half(which - float(k))); }
    static inline float3 rz_done(half3 c) { return float3(pz_light(lf_dark(c))); }
    struct RZU;
    static inline float3 rz_seen(float3 d, float level_, float mix_, texture2d<half> envA, texture2d<half> envB, sampler wrap, texture3d<half> nearMap, texture2d_array<half> strips, texture2d_array<half> farOff, texture2d_array<half> streaks, sampler edge) {
        float2 uv = float2(0.5 - atan2(d.y, d.x) * 0.15915494, acos(clamp(d.z, -1.0, 1.0)) * 0.31830989); half3 a = envA.sample(wrap, uv, level(level_)).rgb, b = envB.sample(wrap, uv, level(level_)).rgb; return float3(pz_light(lf_dark(mix(a, b, half(mix_))))); }
    #define rz_env(d, l, u, ...) (rz_seen(d, l, u.turn.z, __VA_ARGS__) * u.turn.w)
    static inline float3 rz_seen2(float3 d, float3 e, float level_, float mix_, texture2d<half> envA, texture2d<half> envB, sampler wrap, texture3d<half> nearMap, texture2d_array<half> strips, texture2d_array<half> farOff, texture2d_array<half> streaks, sampler edge) {
        float2 uv = float2(0.5 - atan2(d.y, d.x) * 0.15915494, acos(clamp(d.z, -1.0, 1.0)) * 0.31830989), uw = float2(0.5 - atan2(e.y, e.x) * 0.15915494, acos(clamp(e.z, -1.0, 1.0)) * 0.31830989);
        half3 a = envA.sample(wrap, uv, level(level_)).rgb, b = envB.sample(wrap, uw, level(level_)).rgb; return float3(pz_light(lf_dark(mix(a, b, half(mix_))))); }
    #define rz_env2(d, e, l, u, ...) (rz_seen2(d, e, l, u.turn.z, __VA_ARGS__) * u.turn.w)
    """
}

/// Fewer triangles for the same car (SaltlineBake/cabin/lod.py): shorter lists over car3.bin's own corners. For each of 48 directions round the car those that a camera there can see, whatever the wheels, the steering
/// wheel, the arms and the springs do; for each of 24 directions of the sun those that throw the car's shadow on itself. From nearer or farther, higher or lower than they were tried from: all of the shorter mesh.
final class CarLess {
    struct List { let buffer: MTLBuffer; let solid: Int; let turning: Int; let whole: Bool; var count: Int { return solid + turning } }          // (corners, not triangles)
    static var says = "not asked"
    let glass: MTLBuffer, glassCount: Int; private let whole: List, sides: [List], suns: [List], wholeSun: List; private let near: Float, far: Float, low: Float, high: Float, sunHigh: Float
    init?(device: MTLDevice, folder: URL, name: String, car: Data, corners: Int) {
        guard let d = try? Data(contentsOf: folder.appendingPathComponent(name + ".json")), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let bin = try? Data(contentsOf: folder.appendingPathComponent(name + ".bin"), options: .mappedIfSafe) else { CarLess.says = "no \(name).json, \(name).bin"; return nil }
        func n(_ k: String) -> Int { return (j[k] as? NSNumber)?.intValue ?? 0 }; func f(_ k: String) -> Float { return (j[k] as? NSNumber)?.floatValue ?? 0 }
        let ns: Int = n("solid"), nt: Int = n("turns"), ng: Int = n("glass"), nr: Int = n("rough"), ks: Int = n("sectors"), kr: Int = n("suns")
        // (made from this very car3.bin? its size, and the sum of its 32-bit words)
        let words: Int = car.count / 4; let sum: UInt32 = car.withUnsafeBytes { (raw: UnsafeRawBufferPointer) -> UInt32 in
            guard let b = raw.baseAddress else { return 0 }; let w: UnsafePointer<UInt32> = b.assumingMemoryBound(to: UInt32.self); var t: UInt32 = 0; for k in 0..<words { t = t &+ w[k] }; return t }
        guard n("car") == car.count, n("corners") == corners, n("sum") == Int(sum) else { CarLess.says = "of another car3.bin (\(n("car")) bytes, sum \(n("sum")); here \(car.count), \(sum))"; return nil }
        let all0: Int = ns + nt + ng + nr, turned0: Int = ns + nt; let whole0: Int = all0 * 12 + turned0 * 8 + nr * 4
        guard ns > 0, nt > 0, ng > 0, nr > 0, ks > 0, ks <= 64, kr > 0, kr <= 32, bin.count == whole0 else { CarLess.says = "numbers: \(ns) \(nt) \(ng) \(nr) \(ks) \(kr) in \(bin.count)"; return nil }
        near = f("near"); far = f("far"); low = f("low"); high = f("high"); sunHigh = f("sunHigh")
        struct Three { var a: UInt32, b: UInt32, c: UInt32 }
        let made: (MTLBuffer, List, [List], [List], List)? = bin.withUnsafeBytes { (raw: UnsafeRawBufferPointer) -> (MTLBuffer, List, [List], [List], List)? in
            guard let base = raw.baseAddress else { return nil }
            let fine = base.bindMemory(to: Three.self, capacity: ns + nt + ng + nr), rough = fine + (ns + nt + ng); let after: UnsafeRawPointer = base + (ns + nt + ng + nr) * 12          // (the masks follow whole triangles of 12 bytes: read as pairs of 32 bits, whatever the place is a multiple of)
            let mask = after.bindMemory(to: UInt32.self, capacity: (ns + nt) * 2 + nr), sunMask = mask + (ns + nt) * 2
            let last = UInt32(corners); for k in 0..<(ns + nt + ng + nr) { let t: Three = fine[k]; if t.a >= last || t.b >= last || t.c >= last { return nil } }
            guard let g = device.makeBuffer(bytes: fine + (ns + nt), length: ng * 12, options: .storageModeShared), let all = device.makeBuffer(bytes: fine, length: (ns + nt) * 12, options: .storageModeShared), let r = device.makeBuffer(bytes: rough, length: nr * 12, options: .storageModeShared) else { return nil }
            var out: [List] = [], shade: [List] = []; var keep = [Three](); keep.reserveCapacity(ns + nt)
            for k in 0..<ks {
                keep.removeAll(keepingCapacity: true); let word: Int = k / 32, bit = UInt32(1) << UInt32(k % 32); var first = 0
                for i in 0..<(ns + nt) { if i == ns { first = keep.count }; if mask[i * 2 + word] & bit != 0 { keep.append(fine[i]) } }
                guard !keep.isEmpty, let b = device.makeBuffer(bytes: keep, length: keep.count * 12, options: .storageModeShared) else { return nil }
                out.append(List(buffer: b, solid: first * 3, turning: (keep.count - first) * 3, whole: false))
            }
            for k in 0..<kr {
                keep.removeAll(keepingCapacity: true); let bit = UInt32(1) << UInt32(k); for i in 0..<nr where sunMask[i] & bit != 0 { keep.append(rough[i]) }
                guard !keep.isEmpty, let b = device.makeBuffer(bytes: keep, length: keep.count * 12, options: .storageModeShared) else { return nil }; shade.append(List(buffer: b, solid: keep.count * 3, turning: 0, whole: false))
            }
            return (g, List(buffer: all, solid: ns * 3, turning: nt * 3, whole: true), out, shade, List(buffer: r, solid: nr * 3, turning: 0, whole: true))
        }
        guard let m = made else { CarLess.says = "could not be made"; return nil }
        glass = m.0; glassCount = ng * 3; whole = m.1; sides = m.2; suns = m.3; wholeSun = m.4; CarLess.says = "ready"
        var few: Int = Int.max, many: Int = 0; for q in m.2 { few = min(few, q.count / 3); many = max(many, q.count / 3) }
        NSLog("CELLS PLAYBACK the car with less: %lld triangles, %lld to %lld from one side", Int64(ns + nt + ng), Int64(few), Int64(many))
    }
    private static func turn(_ a: Float, _ n: Int) -> Int { let whole: Float = 2 * Float.pi; var x: Float = a.truncatingRemainder(dividingBy: whole); if x < 0 { x += whole }; return max(0, min(n - 1, Int(x / whole * Float(n)))) }
    /// eye: the camera in the car's own axes (metres; x ahead, y to the left).
    func list(_ eye: SIMD4<Float>) -> List {
        let d: Float = simd_length(SIMD2<Float>(eye.x, eye.y)); if d < near || d > far || eye.z < low || eye.z > high { return whole }
        return sides[CarLess.turn(atan2(-eye.y, -eye.x), sides.count)]
    }
    func sunList(_ sun: SIMD4<Float>) -> List? { return abs(sun.z - sunHigh) > 0.07 ? wholeSun : suns[CarLess.turn(atan2(sun.y, sun.x), suns.count)] }
}
