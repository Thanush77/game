// SALTLINE: the street's asphalt from near by (25 December 2026). Andrew, 10:59: "make the road a little realistic, because it's too smooth now". The cloud's pictures give the road's light and its large marks; at the screen's size, and most of
// all once the car moves, one even grey was left of it. Over the finished scenery, before the tyre marks, the car's shadow and the car, one strip along the road is multiplied with two maps in road metres
// (Experiments/SaltlineBake/playback/asphalt.py: asphalt.bin): stones of 5 to 12 mm, lit by the scene's sun, some of them throwing it into the eye, paint worn off where stones stand out; and 82 m of repairs, bitumen seams, cracks and tracks.
// It lies fixed on the road, whichever way the scenery is drawn. What is thinner than a pixel, or passes while the shutter is open, is only there as its mean (Playback.source, as_*).
// -no-asphalt: without it, as before; -asphalt X: X times as strong (usual 1).
import Foundation
import Metal
import simd

final class Asphalt {
    private let fine: MTLTexture, broad: MTLTexture; private(set) var drawn = 0
    static let much: Float = { let a: [String] = LaunchArgs.all; if a.contains("-no-asphalt") { return 0 }; if let k = a.lastIndex(of: "-asphalt"), k + 1 < a.count, let x = Float(a[k + 1]) { return max(0, min(2, x)) }; return 1 }()
    var says: String { return "drawn \(drawn), \(Asphalt.much)" }
    struct U { var vp: simd_float4x4; var eye: SIMD4<Float>; var way: SIMD4<Float> }
    init?(device: MTLDevice, folder: URL) {
        guard Asphalt.much > 0 else { return nil }
        guard let data = try? Data(contentsOf: folder.appendingPathComponent("asphalt.bin"), options: .alwaysMapped), data.count > 48 else { return nil }
        let b = [UInt8](data.prefix(48)); guard b[0] == 0x41, b[1] == 0x53, b[2] == 0x50, b[3] == 0x31 else { return nil }
        func n(_ k: Int) -> Int { let o: Int = k * 4; return Int(b[o]) | Int(b[o + 1]) << 8 | Int(b[o + 2]) << 16 | Int(b[o + 3]) << 24 }
        guard n(1) == 2 else { return nil }
        var made: [MTLTexture] = [], at: Int = 48
        for m in 0..<2 {
            let w: Int = n(2 + m * 5), h: Int = n(3 + m * 5), levels: Int = n(4 + m * 5), block: Int = n(5 + m * 5), bytes: Int = n(6 + m * 5)
            guard w > 0, h > 0, w <= 16384, h <= 16384, levels > 0, levels < 15, block == 5 || block == 6, bytes > 0, at + bytes <= data.count else { NSLog("CELLS PLAYBACK asphalt.bin cannot be read"); return nil }
            var size: Int = 0; for l in 0..<levels { size += ((max(1, w >> l) + block - 1) / block) * ((max(1, h >> l) + block - 1) / block) * 16 }; guard size == bytes else { NSLog("CELLS PLAYBACK asphalt.bin has another size"); return nil }
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: block == 5 ? .astc_5x5_ldr : .astc_6x6_ldr, width: w, height: h, mipmapped: true); d.mipmapLevelCount = levels; d.usage = .shaderRead; d.storageMode = .shared
            guard let t = device.makeTexture(descriptor: d) else { return nil }
            data.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
                guard let p = raw.baseAddress else { return }; var o: Int = at
                for l in 0..<levels {
                    let x: Int = max(1, w >> l), y: Int = max(1, h >> l), a: Int = (x + block - 1) / block, c: Int = (y + block - 1) / block
                    t.replace(region: MTLRegionMake2D(0, 0, x, y), mipmapLevel: l, slice: 0, withBytes: p + o, bytesPerRow: a * 16, bytesPerImage: a * c * 16); o += a * c * 16
                }
            }
            made.append(t); at += bytes
        }
        fine = made[0]; broad = made[1]
    }
    /// at: the strip's corners, seven numbers each: place (metres), metres to the left of the pictures' line and along it, which way it runs. open: how far the car goes while the shutter is open (m).
    func draw(_ enc: MTLRenderCommandEncoder, _ pipe: MTLRenderPipelineState, _ depth: MTLDepthStencilState, vp: simd_float4x4, eye: SIMD3<Float>, corners at: [Float], open: Float, share: Float = 1) {
        let n: Int = at.count / 7; if n < 4 || at.count * 4 > 4000 { return }
        var u = U(vp: vp, eye: SIMD4<Float>(eye, 1), way: SIMD4<Float>(open, Asphalt.much, share, 0)); enc.setRenderPipelineState(pipe); enc.setDepthStencilState(depth)
        enc.setVertexBytes(at, length: at.count * 4, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<U>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<U>.stride, index: 1)
        enc.setFragmentTexture(fine, index: 0); enc.setFragmentTexture(broad, index: 1); enc.drawPrimitives(type: .triangleStrip, vertexStart: 0, vertexCount: n); drawn += 1
    }
}
