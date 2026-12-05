// SPDX-License-Identifier: GPL-2.0-or-later
// Builds PCGamesAssets.xcassets from logo-source.png (the user's neon glass
// controller emblem, opaque black background):
//   AppIcon     1024 px opaque square, controller centred.
//   BrandLogo   720 px with alpha = brightness, so the glow composites over
//               any dark background without a black box.
//   BrandLogoBody  720 px white silhouette of the bright glass body only,
//               used to mask the specular sweep in the intro.
//   LaunchBackground  black colour set for UILaunchScreen.
// Run: xcrun swiftc -O Tests/PCGamesBrand/make_assets.swift -o /tmp/make_assets && /tmp/make_assets
import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

let folder = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
let catalog = folder.appendingPathComponent("PCGamesAssets.xcassets")

func load(_ url: URL) -> (pixels: [UInt8], width: Int, height: Int) {
    guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
          let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else { fatalError("cannot read \(url.path)") }
    let width = image.width, height = image.height
    var pixels = [UInt8](repeating: 0, count: width * height * 4)
    let context = CGContext(data: &pixels, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4,
                            space: CGColorSpace(name: CGColorSpace.sRGB)!,
                            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    context.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
    return (pixels, width, height)
}

func write(_ pixels: [UInt8], width: Int, height: Int, opaque: Bool, to url: URL) {
    var copy = pixels
    let info = opaque ? CGImageAlphaInfo.noneSkipLast : CGImageAlphaInfo.premultipliedLast
    let context = CGContext(data: &copy, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4,
                            space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: info.rawValue)!
    let image = context.makeImage()!
    try! FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
    let destination = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(destination, image, nil)
    guard CGImageDestinationFinalize(destination) else { fatalError("cannot write \(url.path)") }
}

// Bilinear square crop of the source, resampled to `size` pixels.
func crop(_ src: (pixels: [UInt8], width: Int, height: Int), centerX: Double, centerY: Double,
          side: Double, size: Int) -> [UInt8] {
    var out = [UInt8](repeating: 0, count: size * size * 4)
    let scale = side / Double(size)
    for y in 0..<size {
        for x in 0..<size {
            let sx = centerX - side / 2 + (Double(x) + 0.5) * scale - 0.5
            let sy = centerY - side / 2 + (Double(y) + 0.5) * scale - 0.5
            let x0 = Int(floor(sx)), y0 = Int(floor(sy))
            let fx = sx - Double(x0), fy = sy - Double(y0)
            for c in 0..<4 {
                func at(_ px: Int, _ py: Int) -> Double {
                    guard px >= 0, py >= 0, px < src.width, py < src.height else { return c == 3 ? 255 : 0 }
                    return Double(src.pixels[(py * src.width + px) * 4 + c])
                }
                let top = at(x0, y0) * (1 - fx) + at(x0 + 1, y0) * fx
                let bottom = at(x0, y0 + 1) * (1 - fx) + at(x0 + 1, y0 + 1) * fx
                out[(y * size + x) * 4 + c] = UInt8(max(0, min(255, (top * (1 - fy) + bottom * fy).rounded())))
            }
        }
    }
    return out
}

func smoothstep(_ edge0: Double, _ edge1: Double, _ x: Double) -> Double {
    let t = max(0, min(1, (x - edge0) / (edge1 - edge0)))
    return t * t * (3 - 2 * t)
}

func json(_ object: Any, _ path: String) {
    let url = catalog.appendingPathComponent(path)
    try! FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
    try! JSONSerialization.data(withJSONObject: object, options: [.prettyPrinted, .sortedKeys]).write(to: url)
}

let source = load(folder.appendingPathComponent("logo-source.png"))

// Locate the bright glass body (brightest channel above 110) so the crops
// centre the controller itself rather than the canvas.
var minX = source.width, minY = source.height, maxX = 0, maxY = 0
for y in 0..<source.height {
    for x in 0..<source.width {
        let i = (y * source.width + x) * 4
        if max(source.pixels[i], source.pixels[i + 1], source.pixels[i + 2]) > 110 {
            minX = min(minX, x); maxX = max(maxX, x); minY = min(minY, y); maxY = max(maxY, y)
        }
    }
}
let bodyWidth = Double(maxX - minX + 1), bodyHeight = Double(maxY - minY + 1)
let centerX = Double(minX + maxX) / 2, centerY = Double(minY + maxY) / 2
print("body bbox x \(minX)...\(maxX) y \(minY)...\(maxY) (\(Int(bodyWidth))x\(Int(bodyHeight))) centre \(centerX),\(centerY)")

try? FileManager.default.removeItem(at: catalog)
json(["info": ["author": "xcode", "version": 1]], "Contents.json")

// App icon: the controller spans about 70% of the icon width, which leaves
// its glow inside iOS's rounded mask.
let icon = crop(source, centerX: centerX, centerY: centerY, side: bodyWidth / 0.70, size: 1024)
write(icon, width: 1024, height: 1024, opaque: true, to: catalog.appendingPathComponent("AppIcon.appiconset/AppIcon-1024.png"))
json(["images": [["filename": "AppIcon-1024.png", "idiom": "universal", "platform": "ios", "size": "1024x1024"]],
      "info": ["author": "xcode", "version": 1]], "AppIcon.appiconset/Contents.json")

// In-app logo: wider crop that keeps the full halo; alpha follows brightness.
let logoSide = bodyWidth / 0.66, logoSize = 720
let logo = crop(source, centerX: centerX, centerY: centerY, side: logoSide, size: logoSize)
var glow = [UInt8](repeating: 0, count: logo.count), body = [UInt8](repeating: 0, count: logo.count)
for p in 0..<(logoSize * logoSize) {
    let i = p * 4
    let r = Double(logo[i]), g = Double(logo[i + 1]), b = Double(logo[i + 2])
    let m = max(r, g, b)
    // Premultiplied storage: keeping the original RGB with alpha = brightest
    // channel reproduces the artwork exactly over black. A small knee drops
    // the near-black noise floor; the crop edge fades out so the halo never
    // ends in a hard line.
    let u = (Double(p % logoSize) + 0.5) / Double(logoSize) - 0.5
    let v = (Double(p / logoSize) + 0.5) / Double(logoSize) - 0.5
    let edge = 1 - smoothstep(0.40, 0.5, max(abs(u), abs(v)))
    let alpha = m < 5 ? 0 : (m - 5) * 255 / 250 * edge
    let k = m > 0 ? alpha / m : 0
    glow[i] = UInt8((r * k).rounded()); glow[i + 1] = UInt8((g * k).rounded())
    glow[i + 2] = UInt8((b * k).rounded()); glow[i + 3] = UInt8(alpha.rounded())
    let solid = UInt8((smoothstep(70, 150, m) * 255 * edge).rounded())
    body[i] = solid; body[i + 1] = solid; body[i + 2] = solid; body[i + 3] = solid
}
write(glow, width: logoSize, height: logoSize, opaque: false, to: catalog.appendingPathComponent("BrandLogo.imageset/BrandLogo.png"))
json(["images": [["filename": "BrandLogo.png", "idiom": "universal"]], "info": ["author": "xcode", "version": 1]],
     "BrandLogo.imageset/Contents.json")
write(body, width: logoSize, height: logoSize, opaque: false, to: catalog.appendingPathComponent("BrandLogoBody.imageset/BrandLogoBody.png"))
json(["images": [["filename": "BrandLogoBody.png", "idiom": "universal"]], "info": ["author": "xcode", "version": 1]],
     "BrandLogoBody.imageset/Contents.json")

json(["colors": [["idiom": "universal", "color": ["color-space": "srgb",
        "components": ["red": "0.000", "green": "0.000", "blue": "0.000", "alpha": "1.000"]]]],
      "info": ["author": "xcode", "version": 1]], "LaunchBackground.colorset/Contents.json")
print("wrote \(catalog.path)")
