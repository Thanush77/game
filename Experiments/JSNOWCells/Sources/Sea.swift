// SALTLINE: the sea, live (24 December 2026, night). The cloud's pictures hold the sea as it stood at one moment; moved piece by piece it tore. Now the pictures say only where water is seen (its pieces lie on
// the sea's level) and what its colours are: one map of it from above, made from all of them (Experiments/SaltlineBake/playback/sea.py: sea.json, sea.bin; 15 cm to a pixel, and how far every place is from the shore).
// What the eye sees there is worked out for every pixel of every frame (Playback.source, wt_*): waves of eight lengths at the speed water gives them, mirroring the sky where they fall away and dark where they
// rise, breakers that run in and go white, foam left behind, the sun's glitter, the clouds' shadows.
// 25 December, night: far out short crests across the way one looks, fading into the haze before the horizon; no clouds' shadows on it (they were the hard stripes there); sparks under the sun; a moving edge on the sand. -sea-before: as it was.
// 26 December, night: a beach of its own and the sea that runs up on it (playback/coast.py: coast.bin; Playback.source, co_*). -beach-old, or without coast.bin: as it was.
import Foundation
import Metal
import simd

final class SeaSheet {
    let map: MTLTexture, shore: MTLTexture; private(set) var waves: MTLTexture?; let place: SIMD4<Float>          // (x0, y0, one over its size in x and in y)
    private(set) var drawn = 0, laid = 0; var says: String { return "drawn \(drawn), laid \(laid), waves \(waves == nil ? "old" : "new"), beach \(coast == nil ? "old" : "new")" }
    struct U { var eye, place, live: SIMD4<Float> }
    /// The waves' tile (512 x 512, slopes and height, all its levels: playback/waves.py). Without it, or with -sea-old: the eight sines of 24 December.
    private static let old: Bool = LaunchArgs.all.contains("-sea-old")
    private static func tile(_ device: MTLDevice, _ file: URL) -> MTLTexture? {
        guard let data = try? Data(contentsOf: file), data.count >= 1_398_100 else { NSLog("CELLS PLAYBACK sea: no waves.bin"); return nil }
        let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm, width: 512, height: 512, mipmapped: true); d.usage = .shaderRead; d.storageMode = .shared
        guard let t = device.makeTexture(descriptor: d) else { return nil }
        data.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in guard let b = raw.baseAddress else { return }; var at: Int = 0, n: Int = 512, l: Int = 0
            while n >= 1 && l < d.mipmapLevelCount { t.replace(region: MTLRegionMake2D(0, 0, n, n), mipmapLevel: l, withBytes: b + at, bytesPerRow: n * 4); at += n * n * 4; n /= 2; l += 1 } }
        return t
    }
    /// The beach: how far each place lies seaward of the water's edge, and the tile of foam and sand (coast.py). Its place is written into the shader (co_map): another is not taken.
    private(set) var coast: MTLTexture?, grit: MTLTexture?
    private static let beach: Bool = !LaunchArgs.all.contains("-beach-old") && !LaunchArgs.all.contains("-sea-old") && !LaunchArgs.all.contains("-sea-over-mix")
    private static func shore(_ device: MTLDevice, _ file: URL) -> (MTLTexture, MTLTexture)? {
        guard let data = try? Data(contentsOf: file), data.count > 32 else { NSLog("CELLS PLAYBACK sea: no coast.bin"); return nil }
        let head: [UInt8] = [UInt8](data.prefix(32)); guard head[0] == 0x43, head[1] == 0x53, head[2] == 0x54, head[3] == 0x31 else { return nil }
        func n(_ k: Int) -> Int { let o: Int = k * 4; return Int(head[o]) | Int(head[o + 1]) << 8 | Int(head[o + 2]) << 16 | Int(head[o + 3]) << 24 }
        let w: Int = n(1), h: Int = n(2), t: Int = n(3), x0: Int32 = Int32(bitPattern: UInt32(n(4))), y0: Int32 = Int32(bitPattern: UInt32(n(5)))
        guard w == 380, h == 1400, t == 512, Float(bitPattern: UInt32(bitPattern: x0)) == -210, Float(bitPattern: UInt32(bitPattern: y0)) == 3300, data.count >= 32 + w * h * 4 + 1_398_100 else { NSLog("CELLS PLAYBACK sea: coast.bin is of another shore"); return nil }
        let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rg16Unorm, width: w, height: h, mipmapped: false); d.usage = .shaderRead; d.storageMode = .shared
        let e = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm, width: t, height: t, mipmapped: true); e.usage = .shaderRead; e.storageMode = .shared
        guard let a = device.makeTexture(descriptor: d), let b = device.makeTexture(descriptor: e) else { return nil }
        data.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in guard let p = raw.baseAddress else { return }
            a.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0, withBytes: p + 32, bytesPerRow: w * 4)
            var at: Int = 32 + w * h * 4, m: Int = t, l: Int = 0
            while m >= 1 && l < e.mipmapLevelCount { b.replace(region: MTLRegionMake2D(0, 0, m, m), mipmapLevel: l, withBytes: p + at, bytesPerRow: m * 4); at += m * m * 4; m /= 2; l += 1 } }
        return (a, b)
    }
    /// 8: the water of 25 December (sw_colour); 16: the beach of 26 December (co_shore).
    private var fresh: Float { if waves == nil { return 0 }; return coast == nil ? 8 : 24 }
    /// The beach's two pictures; where there are none, any others, that are never asked.
    private func bind(_ enc: MTLRenderCommandEncoder) { enc.setFragmentTexture(coast ?? shore, index: 3); enc.setFragmentTexture(grit ?? map, index: 4) }
    /// 1: boats and buoys stay (-sea-over-boats: the waves run over them, as before).
    private static let boats: Float = LaunchArgs.all.contains("-sea-over-boats") ? 0 : 1
    /// 4: near by the water keeps the pictures' own colour (wt_own). -sea-map-near: the map's, as before.
    private static let own: Float = { let off: Bool = LaunchArgs.all.contains("-sea-map-near"); if off || Playback.seaSquares { return 0 }; return 4 }()
    init?(device: MTLDevice, folder: URL) {
        guard let j = try? Data(contentsOf: folder.appendingPathComponent("sea.json")), let o = (try? JSONSerialization.jsonObject(with: j)) as? [String: NSNumber], let data = try? Data(contentsOf: folder.appendingPathComponent("sea.bin"), options: .alwaysMapped) else { return nil }
        func n(_ k: String) -> Int { return o[k]?.intValue ?? 0 }
        let w: Int = n("w"), h: Int = n("h"), levels: Int = n("levels"), sw: Int = n("sw"), sh: Int = n("sh"); guard w > 0, h > 0, levels > 0, sw > 0, sh > 0, let x0 = o["x0"]?.floatValue, let y0 = o["y0"]?.floatValue, let dx = o["dx"]?.floatValue else { return nil }
        let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .astc_6x6_ldr, width: w, height: h, mipmapped: true); d.mipmapLevelCount = levels; d.usage = .shaderRead; d.storageMode = .shared
        let e = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r8Unorm, width: sw, height: sh, mipmapped: false); e.usage = .shaderRead; e.storageMode = .shared
        guard let t = device.makeTexture(descriptor: d), let s = device.makeTexture(descriptor: e) else { return nil }
        var size = sw * sh; for l in 0..<levels { size += ((max(1, w >> l) + 5) / 6) * ((max(1, h >> l) + 5) / 6) * 16 }; guard data.count >= size else { return nil }
        data.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in guard let b = raw.baseAddress else { return }; var at = 0
            for l in 0..<levels { let x: Int = max(1, w >> l), y: Int = max(1, h >> l), a: Int = (x + 5) / 6, dn: Int = (y + 5) / 6; t.replace(region: MTLRegionMake2D(0, 0, x, y), mipmapLevel: l, slice: 0, withBytes: b + at, bytesPerRow: a * 16, bytesPerImage: a * dn * 16); at += a * dn * 16 }
            s.replace(region: MTLRegionMake2D(0, 0, sw, sh), mipmapLevel: 0, withBytes: b + at, bytesPerRow: sw) }
        waves = SeaSheet.old ? nil : SeaSheet.tile(device, folder.appendingPathComponent("waves.bin"))
        if SeaSheet.beach, waves != nil, let c = SeaSheet.shore(device, folder.appendingPathComponent("coast.bin")) { coast = c.0; grit = c.1 }
        map = t; shore = s; place = SIMD4<Float>(x0, y0, 1 / (dx * Float(w)), 1 / (dx * Float(h)))
    }
    /// The sea as a level sheet over the frame of the road's own two views, tested against the depth they left (Playback.source, ws_*).
    func lay(_ enc: MTLRenderCommandEncoder, _ pipe: MTLRenderPipelineState, _ depth: MTLDepthStencilState, vp: simd_float4x4, axes: [SIMD4<Float>], eye: SIMD3<Float>, clock: Float, live: Float, cloud: Float, nearer: Float, within: [SIMD4<Float>]? = nil) {          // (within: only in the wedge from this place, that way, so wide: ws_next)
        let ways: Float = SeaSheet.boats + SeaSheet.own + fresh
        var u = U(eye: SIMD4<Float>(eye, clock), place: place, live: SIMD4<Float>(live, cloud, nearer, ways)); var m = vp, a = axes; enc.setFragmentBytes(&a, length: 48, index: 2)
        enc.setRenderPipelineState(pipe); enc.setDepthStencilState(depth); enc.setVertexBytes(&m, length: MemoryLayout<simd_float4x4>.stride, index: 1); enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 3); if var w = within { enc.setVertexBytes(&w, length: 48, index: 4) }; enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 3)
        enc.setFragmentTexture(map, index: 0); enc.setFragmentTexture(shore, index: 1); enc.setFragmentTexture(waves ?? map, index: 2); bind(enc); enc.drawPrimitives(type: .triangleStrip, vertexStart: 0, vertexCount: 4); laid += 1
    }
    /// live: how much it lives (0 to 1), how much the clouds take; guess: what weighs less than this in the mean is only a guess at what lies behind something.
    func draw(_ enc: MTLRenderCommandEncoder, _ pipe: MTLRenderPipelineState, _ depth: MTLDepthStencilState, axes: [SIMD4<Float>], eye: SIMD3<Float>, clock: Float, live: Float, cloud: Float, guess: Float = 0.012) {
        let level: Float = Playback.seaSquares ? 0 : 2; let ways: Float = SeaSheet.boats + level + SeaSheet.own + fresh
        var u = U(eye: SIMD4<Float>(eye, clock), place: place, live: SIMD4<Float>(live, cloud, guess, ways)); var a = axes
        enc.setRenderPipelineState(pipe); enc.setDepthStencilState(depth); enc.setFragmentBytes(&a, length: 48, index: 2); enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 3); enc.setFragmentTexture(map, index: 0); enc.setFragmentTexture(shore, index: 1); enc.setFragmentTexture(waves ?? map, index: 2); bind(enc)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); drawn += 1
    }
}
