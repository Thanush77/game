// Builds HallowSilhouette: a solid white mask of the controller's filled outline,
// framed exactly like HallowMark, used as the eclipse occluder before the logo lights up.
// Run from the repo root:
//   xcrun swiftc -O PCGameRuntime/IntroTools/MakeSilhouette/main.swift -o /tmp/make_silhouette && /tmp/make_silhouette
import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

let catalog = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
    .deletingLastPathComponent().appendingPathComponent("Assets.xcassets")
guard let source = CGImageSourceCreateWithURL(catalog.appendingPathComponent("HallowLogo.imageset/HallowLogo.png") as CFURL, nil),
      let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else { fatalError("cannot read logo") }
let w = image.width, h = image.height
var rgba = [UInt8](repeating: 0, count: w * h * 4)
CGContext(data: &rgba, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!,
          bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))

// Felzenszwalb exact Euclidean distance transform.
func edt1d(_ f: [Double]) -> [Double] {
    let n = f.count
    var d = [Double](repeating: 0, count: n), v = [Int](repeating: 0, count: n), z = [Double](repeating: 0, count: n + 1)
    var k = 0
    z[0] = -.infinity; z[1] = .infinity
    func s(_ q: Int, _ p: Int) -> Double { ((f[q] + Double(q * q)) - (f[p] + Double(p * p))) / Double(2 * q - 2 * p) }
    for q in 1..<n {
        var x = s(q, v[k])
        while x <= z[k] { k -= 1; x = s(q, v[k]) }
        k += 1; v[k] = q; z[k] = x; z[k + 1] = .infinity
    }
    k = 0
    for q in 0..<n {
        while z[k + 1] < Double(q) { k += 1 }
        d[q] = Double((q - v[k]) * (q - v[k])) + f[v[k]]
    }
    return d
}
func distance(to target: [Bool]) -> [Double] {
    var g = target.map { $0 ? 0.0 : 1e12 }
    for y in 0..<h {
        let row = edt1d(Array(g[(y * w)..<(y * w + w)]))
        for x in 0..<w { g[y * w + x] = row[x] }
    }
    for x in 0..<w {
        let col = edt1d((0..<h).map { g[$0 * w + x] })
        for y in 0..<h { g[y * w + x] = col[y] }
    }
    return g.map { sqrt($0) }
}

// The bright glass rim has thin gaps; close them (grow 60 px, fill from outside, shrink back).
let closing = 60.0
let bright = (0..<(w * h)).map { Int(max(rgba[$0 * 4], rgba[$0 * 4 + 1], rgba[$0 * 4 + 2])) > 95 }
let grown = distance(to: bright).map { $0 <= closing }
var outside = [Bool](repeating: false, count: w * h)
var stack: [Int] = []
for x in 0..<w { stack.append(x); stack.append((h - 1) * w + x) }
for y in 0..<h { stack.append(y * w); stack.append(y * w + w - 1) }
while let i = stack.popLast() {
    if outside[i] || grown[i] { continue }
    outside[i] = true
    let x = i % w, y = i / w
    if x > 0 { stack.append(i - 1) }
    if x < w - 1 { stack.append(i + 1) }
    if y > 0 { stack.append(i - w) }
    if y < h - 1 { stack.append(i + w) }
}
let depth = distance(to: outside)   // distance from each pixel to the outside region
var out = [UInt8](repeating: 0, count: w * h * 4)
for i in 0..<(w * h) {
    // Shrink back by the closing radius with a 3 px soft edge.
    let a = UInt8(max(0, min(255, (depth[i] - closing + 1.5) / 3 * 255)))
    out[i * 4] = a; out[i * 4 + 1] = a; out[i * 4 + 2] = a; out[i * 4 + 3] = a
}
let folder = catalog.appendingPathComponent("HallowSilhouette.imageset")
try! FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
let ctx = CGContext(data: &out, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                    bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
let dest = CGImageDestinationCreateWithURL(folder.appendingPathComponent("HallowSilhouette.png") as CFURL, UTType.png.identifier as CFString, 1, nil)!
CGImageDestinationAddImage(dest, ctx.makeImage()!, nil)
guard CGImageDestinationFinalize(dest) else { fatalError("cannot write silhouette") }
try! """
{
  "images" : [ { "filename" : "HallowSilhouette.png", "idiom" : "universal" } ],
  "info" : { "author" : "xcode", "version" : 1 }
}

""".write(to: folder.appendingPathComponent("Contents.json"), atomically: true, encoding: .utf8)
print("wrote HallowSilhouette \(w)x\(h), inside \(depth.filter { $0 > closing }.count) px")
