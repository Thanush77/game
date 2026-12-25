// SALTLINE: the road by itself (24 December 2026, night). When the camera swung round the car, what it saw of the road was put together from some eight pictures: patches of different sharpness and
// brightness, and, where none of them had looked (the far lane, close to the camera), a grey plate. All that the ring's pictures saw of the road is now one picture of it from above, 6 mm to a pixel,
// 1 km long (Experiments/SaltlineBake/playback/road.py makes it: road.json, road.bin). It is laid down first, under everything; what stands before it goes over it (Playback.source, rd_*, sh_lay).
import Foundation
import Metal
import simd

final class RoadSheet {
    private let sheet: MTLTexture, corners: MTLBuffer; private let rows: Int, from: Float, step: Float, long: Float, right: Float, wide: Float, first: Float, apart: Float
    private var ready = 0, all = 0; private let lock = NSLock(); private(set) var drawn = 0; private var centre: [SIMD2<Float>] = []
    var says: String { lock.lock(); defer { lock.unlock() }; return "\(ready) of \(all) pieces, drawn \(drawn)" }
    /// -road-sheet-near: shown up to 26 m from the camera and without the air's light, as until 25 December, 11:00. Beyond it the single pictures lay bare: each time one gave way to the next the whole road from there on
    /// went 10 levels lighter or darker in one frame, and a border of warm and bluish grey ran along with the camera.
    static let near: Bool = LaunchArgs.all.contains("-road-sheet-near")
    init?(device: MTLDevice, folder: URL) {
        guard let j = try? Data(contentsOf: folder.appendingPathComponent("road.json")), let o = (try? JSONSerialization.jsonObject(with: j)) as? [String: Any], let data = try? Data(contentsOf: folder.appendingPathComponent("road.bin"), options: .alwaysMapped) else { return nil }
        func n(_ k: String) -> Float { return (o[k] as? NSNumber)?.floatValue ?? 0 }
        let w: Int = Int(n("across")), h: Int = Int(n("along")), levels: Int = Int(n("levels")), slices: Int = Int(n("slices")); guard w > 0, h > 0, levels > 0, slices > 0, let places = o["places"] as? [NSNumber], places.count >= 16 else { return nil }
        from = n("from"); step = n("step"); long = n("long"); right = n("right"); wide = n("wide"); first = n("first"); apart = n("apart")
        let d = MTLTextureDescriptor(); d.textureType = .type2DArray; d.pixelFormat = .astc_8x8_ldr; d.width = w; d.height = h; d.arrayLength = slices; d.mipmapLevelCount = levels; d.usage = .shaderRead; d.storageMode = .shared
        // a row of the road every `apart` metres: x, y, z of the lane's middle, the way to its left (x, y)
        let row: Int = places.count / 5; var at = [Float](); at.reserveCapacity(row * 14); var mids: [SIMD2<Float>] = []
        for k in 0..<row {
            let p: [Float] = (0..<5).map { places[k * 5 + $0].floatValue }; let s: Float = first + Float(k) * apart; mids.append(SIMD2<Float>(p[0], p[1]))
            for l: Float in [right, right + wide] { at += [p[0] + p[3] * l, p[1] + p[4] * l, p[2], s, l, p[4], -p[3]] }
        }
        guard let t = device.makeTexture(descriptor: d), let c = device.makeBuffer(bytes: at, length: at.count * 4, options: .storageModeShared) else { return nil }
        sheet = t; corners = c; rows = row; centre = mids; all = slices
        var size = 0; for l in 0..<levels { size += ((max(1, w >> l) + 7) / 8) * ((max(1, h >> l) + 7) / 8) * 16 }; // (the sheet may lie in several files, each of so many slices: road.bin, road-1.bin ...)
        let each: Int = o["perFile"] == nil ? slices : max(1, Int(n("perFile"))); var files: [Data] = [data]
        for f in 1..<max(2, (slices + each - 1) / each) where f * each < slices { guard let more = try? Data(contentsOf: folder.appendingPathComponent("road-\(f).bin"), options: .alwaysMapped) else { return nil }; files.append(more) }
        for (f, d) in files.enumerated() where d.count < size * min(each, slices - f * each) { return nil }
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            for k in 0..<slices {
                files[k / each].withUnsafeBytes { (raw: UnsafeRawBufferPointer) in guard let b = raw.baseAddress else { return }; var o: Int = (k % each) * size
                    for l in 0..<levels { let x: Int = max(1, w >> l), y: Int = max(1, h >> l), a: Int = (x + 7) / 8, dn: Int = (y + 7) / 8; t.replace(region: MTLRegionMake2D(0, 0, x, y), mipmapLevel: l, slice: k, withBytes: b + o, bytesPerRow: a * 16, bytesPerImage: a * dn * 16); o += a * dn * 16 } }
                guard let me = self else { return }; me.lock.lock(); me.ready += 1; me.lock.unlock()
            }
        }
    }
    func draw(_ enc: MTLRenderCommandEncoder, _ pipe: MTLRenderPipelineState, _ depth: MTLDepthStencilState, vp: simd_float4x4, eye: SIMD3<Float>, far: Float, clock: Float, cloud: Float) {
        lock.lock(); let there: Bool = ready == all; lock.unlock(); if !there { return }
        var best = 0, near: Float = 1e30; for (k, c) in centre.enumerated() { let q: Float = simd_length_squared(c - SIMD2<Float>(eye.x, eye.y)); if q < near { near = q; best = k } }; if near > 400 { return }
        let reach: Int = Int(far / apart) + 2, a: Int = max(0, best - reach), b: Int = min(rows - 1, best + reach); if b <= a { return }
        struct RDU { var vp: simd_float4x4; var eye, a, b: SIMD4<Float> }
        var u = RDU(vp: vp, eye: SIMD4<Float>(eye, RoadSheet.near ? 1 : 2), a: SIMD4<Float>(from, step, long, right), b: SIMD4<Float>(wide, far, clock, cloud))
        enc.setRenderPipelineState(pipe); enc.setDepthStencilState(depth); enc.setVertexBuffer(corners, offset: a * 2 * 28, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<RDU>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<RDU>.stride, index: 1)
        enc.setFragmentTexture(sheet, index: 0); enc.drawPrimitives(type: .triangleStrip, vertexStart: 0, vertexCount: (b - a + 1) * 2); drawn += 1
    }
}
