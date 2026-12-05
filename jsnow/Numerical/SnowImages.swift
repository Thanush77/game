// SPDX-License-Identifier: GPL-3.0-or-later
// Developer output adapter; core rendering does not import these frameworks.
import Foundation
import CoreGraphics
import ImageIO

enum SnowImages {
    static func image(_ rgba: [UInt8], width: Int, height: Int) throws -> CGImage {
        guard width > 0 && height > 0 && width <= 1920 && height <= 1080 && rgba.count == width*height*4,
              let provider = CGDataProvider(data: Data(rgba) as CFData),
              let space = CGColorSpace(name: CGColorSpace.sRGB),
              let image = CGImage(width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 32,
                bytesPerRow: width*4, space: space,
                bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.last.rawValue).union(.byteOrder32Big),
                provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent) else {
            throw SnowError.invalid("image-output")
        }
        return image
    }
    static func png(_ rgba: [UInt8], width: Int, height: Int, url: URL) throws {
        let image = try image(rgba, width: width, height: height)
        guard let destination = CGImageDestinationCreateWithURL(url as CFURL, "public.png" as CFString, 1, nil) else {
            throw SnowError.invalid("png-output")
        }
        CGImageDestinationAddImage(destination, image, nil)
        guard CGImageDestinationFinalize(destination) else { throw SnowError.invalid("png-finalize") }
    }
}
