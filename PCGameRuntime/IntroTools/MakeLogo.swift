// Builds HallowMark (alpha = brightness, so the glow composites over any dark
// background without a black box) at the source's full resolution, with a
// light unsharp mask for clarity.
// Run: xcrun swiftc -O PCGameRuntime/IntroTools/MakeLogo.swift -o /tmp/make_logo && /tmp/make_logo
import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
let catalog = root.appendingPathComponent("Assets.xcassets")
let sourceURL = catalog.appendingPathComponent("HallowLogo.imageset/HallowLogo.png")

func load(_ url: URL) -> (pixels: [Float], width: Int, height: Int) {
    guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
          let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else { fatalError("cannot read \(url.path)") }
    let width = image.width, height = image.height
    var bytes = [UInt8](repeating: 0, count: width * height * 4)
    let context = CGContext(data: &bytes, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4,
                            space: CGColorSpace(name: CGColorSpace.sRGB)!,
                            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    context.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
    return (bytes.map { Float($0) }, width, height)
}

func write(_ pixels: [Float], width: Int, height: Int, to url: URL) {
    var bytes = pixels.map { UInt8(max(0, min(255, $0.rounded()))) }
    let context = CGContext(data: &bytes, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4,
                            space: CGColorSpace(name: CGColorSpace.sRGB)!,
                            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    let destination = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(destination, context.makeImage()!, nil)
    guard CGImageDestinationFinalize(destination) else { fatalError("cannot write \(url.path)") }
}

/// Separable Gaussian blur of the RGB channels.
func blur(_ src: [Float], width: Int, height: Int, sigma: Float) -> [Float] {
    let radius = Int((sigma * 3).rounded(.up))
    var kernel = (-radius...radius).map { exp(-Float($0 * $0) / (2 * sigma * sigma)) }
    let sum = kernel.reduce(0, +)
    kernel = kernel.map { $0 / sum }
    var tmp = src, out = src
    for y in 0..<height {
        for x in 0..<width {
            for c in 0..<3 {
                var acc: Float = 0
                for k in -radius...radius {
                    let sx = min(max(x + k, 0), width - 1)
                    acc += src[(y * width + sx) * 4 + c] * kernel[k + radius]
                }
                tmp[(y * width + x) * 4 + c] = acc
            }
        }
    }
    for y in 0..<height {
        for x in 0..<width {
            for c in 0..<3 {
                var acc: Float = 0
                for k in -radius...radius {
                    let sy = min(max(y + k, 0), height - 1)
                    acc += tmp[(sy * width + x) * 4 + c] * kernel[k + radius]
                }
                out[(y * width + x) * 4 + c] = acc
            }
        }
    }
    return out
}

func smoothstep(_ a: Float, _ b: Float, _ x: Float) -> Float {
    let t = max(0, min(1, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)
}

let src = load(sourceURL)
var minX = src.width, minY = src.height, maxX = 0, maxY = 0
for y in 0..<src.height {
    for x in 0..<src.width {
        let i = (y * src.width + x) * 4
        if max(src.pixels[i], src.pixels[i + 1], src.pixels[i + 2]) > 110 {
            minX = min(minX, x); maxX = max(maxX, x); minY = min(minY, y); maxY = max(maxY, y)
        }
    }
}
let bodyWidth = maxX - minX + 1
let side = min(Int(Double(bodyWidth) / 0.66), src.width, src.height)
let originX = min(max((minX + maxX) / 2 - side / 2, 0), src.width - side)
let originY = min(max((minY + maxY) / 2 - side / 2, 0), src.height - side)
print("body \(bodyWidth)px, crop \(side)px at \(originX),\(originY)")

var crop = [Float](repeating: 0, count: side * side * 4)
for y in 0..<side {
    for x in 0..<side {
        for c in 0..<4 { crop[(y * side + x) * 4 + c] = src.pixels[((originY + y) * src.width + originX + x) * 4 + c] }
    }
}

// Unsharp mask: sharpen fine detail (sigma 1.4 px, amount 0.55).
let soft = blur(crop, width: side, height: side, sigma: 1.4)
var sharp = crop
for i in stride(from: 0, to: crop.count, by: 4) {
    for c in 0..<3 { sharp[i + c] = max(0, min(255, crop[i + c] + 0.55 * (crop[i + c] - soft[i + c]))) }
}

var mark = [Float](repeating: 0, count: crop.count)
for p in 0..<(side * side) {
    let i = p * 4
    let r = sharp[i], g = sharp[i + 1], b = sharp[i + 2]
    let m = max(r, g, b)
    let u = (Float(p % side) + 0.5) / Float(side) - 0.5
    let v = (Float(p / side) + 0.5) / Float(side) - 0.5
    let edge = 1 - smoothstep(0.42, 0.5, max(abs(u), abs(v)))
    let alpha = m < 6 ? 0 : (m - 6) * 255 / 249 * edge
    let k = m > 0 ? alpha / m : 0
    mark[i] = r * k; mark[i + 1] = g * k; mark[i + 2] = b * k; mark[i + 3] = alpha
}
write(mark, width: side, height: side, to: catalog.appendingPathComponent("HallowMark.imageset/HallowMark.png"))
print("wrote HallowMark at \(side)px")
