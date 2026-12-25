// SALTLINE: fewer pixels where the open shutter smears them anyway (25 December 2026, second round).
// At 150 km/h what lies 12 m to the side runs over 28 pixels at the frame's left edge while the shutter is open, and the road at its lower edge over 50: detail finer than that is worked out for every pixel, twice, and then
// averaged away. The chip can draw a pass with fewer columns and rows toward its edges (a rasterization rate map). The scenery of the road's own two views is drawn so, the smear is worked out on the same fewer pixels, and what
// comes out is laid into the frame. Round the place the road runs to, where nothing smears, every pixel stays, and lies where it lay: the columns and rows there are whole ones (`shift`), so that they are not softened.
//   -no-way-rate     every pixel, as before          -way-rate-most X   how much the smear is taken to hide (2; 1: finer, 4: coarser)
import Foundation
import Metal
import simd

final class RoadRate {
    /// One map, made for a shutter's way of at least `open` metres. forward: where each column (then each row) of the frame lies in the small picture; back: which place of the frame each of the small picture's columns (rows) shows.
    struct Step { let open: Float; let map: MTLRasterizationRateMap; let wide: Int; let high: Int; let shift: SIMD2<Float>; let forward: MTLBuffer; let back: MTLBuffer; let share: Float }
    static let opens: [Float] = [0.05, 0.12, 0.22, 0.36]
    /// Where the road runs to in the frame (the pictures look nine degrees to its left and six down), as shares of its width and height from the upper left corner.
    static let middle = SIMD2<Float>(0.605, 0.355)
    static let strong: Float = { if let k = CommandLine.arguments.lastIndex(of: "-way-rate-most"), k + 1 < CommandLine.arguments.count, let v = Float(CommandLine.arguments[k + 1]) { return max(0.2, min(4, v)) }; return 2 }()
    let steps: [Step]; private(set) var says = ""

    /// How many of the pixels a place needs that is `off` of the frame's half (0: the middle of the way) from where the road runs to, with things at least `beside` metres away from the camera's line.
    static func need(_ off: Float, tan: Float, beside: Float, open: Float, half: Float, floor: Float) -> Float {
        let t: Float = off * tan, perTan: Float = half / tan; let way: Float = open * t * t; let smear: Float = way * perTan / beside          // (pixels, while the shutter is open)
        let over: Float = max(0, smear - 1); let hidden: Float = 0.035 * strong * over; let keep: Float = 1 / (1 + hidden); return max(floor, keep)
    }
    /// How far zone i of n begins from the middle of the way, in halves of the frame (0: the middle lies in it).
    private static func away(_ i: Int, _ n: Int, _ m: Float) -> Float { let a: Float = Float(i) / Float(n), b: Float = Float(i + 1) / Float(n); if a > m { return (a - m) * 2 }; if b < m { return (m - b) * 2 }; return 0 }
    init?(device: MTLDevice, wide: Int, high: Int) {
        guard device.supportsRasterizationRateMap(layerCount: 1), wide >= 1200, high >= 600 else { return nil }
        var made: [Step] = [], names: [String] = []; let tanX: Float = 0.7496, tanY: Float = tanX * Float(high) / Float(wide); let halfW: Float = Float(wide) * 0.5, halfH: Float = Float(high) * 0.5
        for o in RoadRate.opens {
            let nx = 12, ny = 12; let layer = MTLRasterizationRateLayerDescriptor(sampleCount: MTLSize(width: nx, height: ny, depth: 1)); let across: UnsafeMutablePointer<Float> = layer.horizontalSampleStorage, down: UnsafeMutablePointer<Float> = layer.verticalSampleStorage          // (plain numbers: what the array beside them takes is not the same in every Xcode)
            for i in 0..<nx {
                let off: Float = RoadRate.away(i, nx, RoadRate.middle.x), right: Bool = Float(i) / Float(nx) > RoadRate.middle.x; let beside: Float = right ? 8 : 14
                let r: Float = RoadRate.need(off, tan: tanX, beside: beside, open: o, half: halfW, floor: 0.5); across[i] = r
            }
            for i in 0..<ny {
                let off: Float = RoadRate.away(i, ny, RoadRate.middle.y), below: Bool = Float(i) / Float(ny) > RoadRate.middle.y; let beside: Float = below ? 1.9 : 7
                let r: Float = RoadRate.need(off, tan: tanY, beside: beside, open: o, half: halfH, floor: 0.55); down[i] = r
            }
            let d = MTLRasterizationRateMapDescriptor(); d.screenSize = MTLSize(width: wide, height: high, depth: 0); d.setLayer(layer, at: 0); d.label = "the way's pixels"
            guard let map = device.makeRasterizationRateMap(descriptor: d) else { return nil }
            let size: MTLSize = map.physicalSize(layer: 0)
            func into(_ x: Float, _ y: Float) -> SIMD2<Float> { let c: MTLCoordinate2D = map.physicalCoordinates(screenCoordinates: MTLCoordinate2D(x: x, y: y), layer: 0); return SIMD2<Float>(c.x, c.y) }
            func out(_ x: Float, _ y: Float) -> SIMD2<Float> { let c: MTLCoordinate2D = map.screenCoordinates(physicalCoordinates: MTLCoordinate2D(x: x, y: y), layer: 0); return SIMD2<Float>(c.x, c.y) }
            // round the middle a column must be a column: the frame is moved by the part of a pixel that is missing to that
            let W = Float(wide), H = Float(high); let midX: Float = (RoadRate.middle.x * W).rounded(.down) + 0.5, midY: Float = (RoadRate.middle.y * H).rounded(.down) + 0.5; let mid = SIMD2<Float>(midX, midY)
            let at: SIMD2<Float> = into(mid.x, mid.y), further: SIMD2<Float> = into(mid.x + 90, mid.y + 40); let offX: Float = further.x - at.x - 90, offY: Float = further.y - at.y - 40; if abs(offX) > 0.02 || abs(offY) > 0.02 { return nil }          // (not whole ones there: better not at all)
            let wholeX: Float = (at.x - 0.5).rounded() + 0.5, wholeY: Float = (at.y - 0.5).rounded() + 0.5; let shift = SIMD2<Float>(wholeX - at.x, wholeY - at.y)
            var f = [Float](), b = [Float](); f.reserveCapacity(wide + high + 2); b.reserveCapacity(size.width + size.height)
            for x in 0...wide { let q: Float = max(0, min(W, Float(x) + shift.x)); f.append(into(q, mid.y).x) }; for y in 0...high { let q: Float = max(0, min(H, Float(y) + shift.y)); f.append(into(mid.x, q).y) }
            for x in 0..<size.width { let q: SIMD2<Float> = out(Float(x) + 0.5, at.y); b.append(q.x - shift.x) }; for y in 0..<size.height { let q: SIMD2<Float> = out(at.x, Float(y) + 0.5); b.append(q.y - shift.y) }
            guard let fb = device.makeBuffer(bytes: f, length: f.count * 4, options: .storageModeShared), let bb = device.makeBuffer(bytes: b, length: b.count * 4, options: .storageModeShared) else { return nil }
            let share: Float = Float(size.width * size.height) / (W * H); made.append(Step(open: o, map: map, wide: size.width, high: size.height, shift: shift, forward: fb, back: bb, share: share)); names.append("\(size.width) x \(size.height)")
        }
        steps = made; says = names.joined(separator: ", ")
    }
    /// The map for this shutter: it changes to a coarser one as soon as that is right, back a little later, so that it does not go to and fro.
    func choose(_ open: Float, before: Int) -> Int {
        var k: Int = -1; for i in 0..<steps.count { let least: Float = i <= before ? steps[i].open * 0.88 : steps[i].open; if open >= least { k = i } }; return k
    }
}
