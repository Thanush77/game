// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

struct SnowRasterStats: Codable {
    var inputTriangles = 0, clippedTriangles = 0, rasterTriangles = 0
    var testedPixels = 0, shadedPixels = 0
    var shadeCacheHits = 0, shadeCacheMisses = 0, preparedTexels = 0
}
private struct SnowShadeKey: Hashable { let material: String, shade: UInt64 }
struct SnowScreenVertex {
    var x: Double, y: Double, depth: Double, inverseW: Double, uOverW: Double, vOverW: Double
}
private struct SnowClipVertex {
    var x: Double, y: Double, z: Double, w: Double, u: Double, v: Double
    func distance(_ plane: Int) -> Double {
        switch plane { case 0: return x+w; case 1: return w-x; case 2: return y+w
        case 3: return w-y; case 4: return z; default: return w-z }
    }
    func lerp(_ b: Self, _ t: Double) -> Self {
        Self(x: x+(b.x-x)*t, y: y+(b.y-y)*t, z: z+(b.z-z)*t,
             w: w+(b.w-w)*t, u: u+(b.u-u)*t, v: v+(b.v-v)*t)
    }
}

/// CPU-only opaque triangle rasterizer. No Metal, OpenGL, WebGPU, remote
/// renderer or generated frames. Display composition is a separate adapter.
final class SnowRenderer {
    let width: Int, height: Int
    let reuseShading: Bool
    private(set) var rgba: [UInt8], depth: [Float]
    private(set) var stats = SnowRasterStats()
    private var shading: [SnowShadeKey: [UInt8]] = [:], shadeOrder: [SnowShadeKey] = []
    private(set) var shadingBytes = 0
    init(width: Int, height: Int, reuseShading: Bool = true) throws {
        guard (1...1920).contains(width), (1...1080).contains(height) else { throw SnowError.invalid("framebuffer-size") }
        self.width = width; self.height = height; self.reuseShading = reuseShading
        rgba = [UInt8](repeating: 0, count: width*height*4)
        depth = [Float](repeating: .infinity, count: width*height)
    }
    func clear(_ color: [UInt8] = [92, 151, 193, 255]) throws {
        guard color.count == 4 else { throw SnowError.invalid("clear-color") }
        let pixels = width*height
        rgba.withUnsafeMutableBufferPointer { colors in
            depth.withUnsafeMutableBufferPointer { depths in
                for i in 0..<pixels {
                    let p = i*4
                    colors[p] = color[0]; colors[p+1] = color[1]; colors[p+2] = color[2]; colors[p+3] = color[3]
                    depths[i] = .infinity
                }
            }
        }
        stats = SnowRasterStats()
    }

    func render(entities: [SnowEntity], assets: SnowAssets, camera: SnowCamera) throws {
        try camera.validate()
        guard entities.count <= 512 else { throw SnowError.invalid("scene-size") }
        // Validate the whole input before modifying the framebuffer.
        for e in entities { try e.validate(); try assets.validate(e) }
        let forward = try (camera.target-camera.eye).normalized()
        let right = try SnowVector(x: 0, y: 1, z: 0).cross(forward).normalized()
        let up = forward.cross(right)
        let sy = 1/tan(camera.fov*0.5), sx = sy*Double(height)/Double(width)
        let zz = camera.far/(camera.far-camera.near), zw = -camera.near*zz
        let light = try SnowVector(x: -0.4, y: 1, z: -0.5).normalized()
        try clear()
        for entity in entities {
            let mesh = assets.meshes[entity.meshID]!, material = assets.materials[entity.materialID]!
            let transformed = mesh.vertices.map { vertex -> (SnowClipVertex, SnowVector) in
                let p = SnowVector(x: vertex.position.x*entity.halfExtents.x,
                    y: vertex.position.y*entity.halfExtents.y, z: vertex.position.z*entity.halfExtents.z)
                    .rotated(yaw: entity.yaw)+entity.position
                let relative = p-camera.eye, z = relative.dot(forward)
                return (SnowClipVertex(x: relative.dot(right)*sx, y: relative.dot(up)*sy,
                    z: zz*z+zw, w: z, u: vertex.u, v: vertex.v), p)
            }
            for i in stride(from: 0, to: mesh.indices.count, by: 3) {
                stats.inputTriangles += 1
                let a = transformed[mesh.indices[i]], b = transformed[mesh.indices[i+1]], c = transformed[mesh.indices[i+2]]
                let cross = (b.1-a.1).cross(c.1-a.1), norm = cross.length
                if norm < 1e-12 { continue }
                let shade = 0.25 + 0.75*max(0, (cross*(1/norm)).dot(light))
                var polygon = [a.0, b.0, c.0]
                for plane in 0..<6 {
                    if polygon.isEmpty { break }
                    var clipped: [SnowClipVertex] = []
                    var previous = polygon.last!, pd = previous.distance(plane)
                    for current in polygon {
                        let cd = current.distance(plane)
                        if (pd >= 0) != (cd >= 0) {
                            let t = max(0, min(1, pd/(pd-cd)))
                            clipped.append(previous.lerp(current, t))
                        }
                        if cd >= 0 { clipped.append(current) }
                        previous = current; pd = cd
                    }
                    guard clipped.count <= 12 else { throw SnowError.invalid("clip-bound") }
                    polygon = clipped
                }
                if polygon.count < 3 { continue }
                let projected = polygon.map { v -> SnowScreenVertex in
                    let iw = 1/v.w
                    return SnowScreenVertex(x: (v.x*iw+1)*0.5*Double(width),
                        y: (1-v.y*iw)*0.5*Double(height), depth: v.z*iw,
                        inverseW: iw, uOverW: v.u*iw, vOverW: v.v*iw)
                }
                for j in 1..<(projected.count-1) {
                    stats.clippedTriangles += 1
                    try drawBound(projected[0],projected[j],projected[j+1],material: material,shade: shade,
                        fingerprint: assets.materialFingerprints[material.id]!)
                }
            }
        }
    }

    /// Projected coordinates may be at most one viewport beyond each edge.
    /// Homogeneous clipping above provides normal calls. Exposed for independent
    /// primitive/reference tests; no uploaded shader/code execution is involved.
    func draw(_ first: SnowScreenVertex, _ second: SnowScreenVertex, _ third: SnowScreenVertex,
              material: SnowMaterial, shade: Double = 1) throws {
        try drawBound(first,second,third,material: material,shade: shade,fingerprint: material.fingerprint())
    }

    private func prepare(_ material: SnowMaterial,_ shade: Double,_ fingerprint: String) -> [UInt8]? {
        // Large textures retain direct shading. Preparing every texel of a
        // mostly invisible large image could cost more than its visible work.
        guard reuseShading && material.texture.width*material.texture.height <= 4096 else { return nil }
        let key = SnowShadeKey(material: fingerprint,shade: shade.bitPattern)
        if let result = shading[key] { stats.shadeCacheHits += 1; return result }
        stats.shadeCacheMisses += 1
        var result = material.texture.rgba
        for p in stride(from: 0,to: result.count,by: 4) {
            for k in 0..<3 {
                let value = Double(result[p+k])*Double(material.tint[k])/255*shade
                result[p+k] = UInt8(max(0,min(255,Int(value.rounded()))))
            }
            result[p+3] = 255
        }
        stats.preparedTexels += result.count/4
        while shadingBytes+result.count > 4_194_304 || shadeOrder.count >= 128 {
            let oldest = shadeOrder.removeFirst()
            shadingBytes -= shading.removeValue(forKey: oldest)!.count
        }
        shading[key] = result; shadingBytes += result.count; shadeOrder.append(key)
        return result
    }

    private func drawBound(_ first: SnowScreenVertex,_ second: SnowScreenVertex,_ third: SnowScreenVertex,
                           material: SnowMaterial,shade: Double,fingerprint: String) throws {
        let vertices = [first, second, third]
        guard shade.isFinite && (0...1).contains(shade) && material.tint.count == 4 &&
            vertices.allSatisfy({ v in v.x.isFinite && v.y.isFinite && v.depth.isFinite &&
                v.inverseW.isFinite && v.inverseW > 0 && v.uOverW.isFinite && v.vOverW.isFinite &&
                v.x >= -Double(width) && v.x <= Double(width)*2 &&
                v.y >= -Double(height) && v.y <= Double(height)*2 &&
                v.depth >= -1e-8 && v.depth <= 1.00000001 }) else { throw SnowError.invalid("screen-triangle") }
        let a = first
        var b = second, c = third
        func fixed(_ value: Double) -> Int64 { Int64((value*256).rounded()) }
        func edge(_ ax: Int64, _ ay: Int64, _ bx: Int64, _ by: Int64, _ px: Int64, _ py: Int64) -> Int64 {
            (bx-ax)*(py-ay)-(by-ay)*(px-ax)
        }
        let ax = fixed(a.x), ay = fixed(a.y)
        var bx = fixed(b.x), by = fixed(b.y), cx = fixed(c.x), cy = fixed(c.y)
        var area = edge(ax, ay, bx, by, cx, cy)
        if area == 0 { return }
        if area < 0 { swap(&b, &c); swap(&bx, &cx); swap(&by, &cy); area = -area }
        let minX = max(0, Int(floor(min(a.x, b.x, c.x))))
        let maxX = min(width-1, Int(ceil(max(a.x, b.x, c.x)))-1)
        let minY = max(0, Int(floor(min(a.y, b.y, c.y))))
        let maxY = min(height-1, Int(ceil(max(a.y, b.y, c.y)))-1)
        guard minX <= maxX && minY <= maxY else { return }
        func topLeft(_ ax: Int64, _ ay: Int64, _ bx: Int64, _ by: Int64) -> Bool {
            by < ay || (by == ay && bx > ax)
        }
        let tl0 = topLeft(bx, by, cx, cy), tl1 = topLeft(cx, cy, ax, ay), tl2 = topLeft(ax, ay, bx, by)
        let invArea = 1/Double(area)
        let prepared = prepare(material,shade,fingerprint)
        let source = prepared ?? material.texture.rgba
        let tw = material.texture.width, th = material.texture.height, rowWidth = width
        var tested = 0, shaded = 0
        stats.rasterTriangles += 1
        rgba.withUnsafeMutableBufferPointer { colors in
          depth.withUnsafeMutableBufferPointer { depths in
           for y in minY...maxY { for x in minX...maxX {
            tested += 1
            let fx = Int64(x)*256+128, fy = Int64(y)*256+128
            let e0 = edge(bx, by, cx, cy, fx, fy), e1 = edge(cx, cy, ax, ay, fx, fy), e2 = edge(ax, ay, bx, by, fx, fy)
            if e0 < 0 || (e0 == 0 && !tl0) || e1 < 0 || (e1 == 0 && !tl1) || e2 < 0 || (e2 == 0 && !tl2) { continue }
            let w0 = Double(e0)*invArea, w1 = Double(e1)*invArea, w2 = Double(e2)*invArea
            let z = Float(w0*a.depth+w1*b.depth+w2*c.depth), index = y*rowWidth+x
            if z >= depths[index] { continue }
            let iw = w0*a.inverseW+w1*b.inverseW+w2*c.inverseW
            let u = max(0, min(1, (w0*a.uOverW+w1*b.uOverW+w2*c.uOverW)/iw))
            let v = max(0, min(1, (w0*a.vOverW+w1*b.vOverW+w2*c.vOverW)/iw))
            let tx = min(tw-1, Int(u*Double(tw))), ty = min(th-1, Int(v*Double(th)))
            let texel = (ty*tw+tx)*4, offset = index*4
            if prepared != nil {
                colors[offset] = source[texel]; colors[offset+1] = source[texel+1]; colors[offset+2] = source[texel+2]
            } else {
                for k in 0..<3 {
                    let value = Double(source[texel+k])*Double(material.tint[k])/255*shade
                    colors[offset+k] = UInt8(max(0,min(255,Int(value.rounded()))))
                }
            }
            colors[offset+3] = 255; depths[index] = z; shaded += 1
           } }
          }
        }
        stats.testedPixels += tested; stats.shadedPixels += shaded
    }
}
