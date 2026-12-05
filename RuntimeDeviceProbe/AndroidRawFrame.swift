import Foundation
import CoreGraphics

enum AndroidRawFrame {
    static let maximumBytes=16+4096*2160*4
    static func image(_ data:Data) -> CGImage? {
        guard data.count>=16,data.count<=maximumBytes else { return nil }
        func word(_ offset:Int) -> Int {
            (0..<4).reduce(0) { $0 | Int(data[offset+$1]) << (8*$1) }
        }
        let width=word(0),height=word(4),format=word(8)
        guard width>0,width<=4096,height>0,height<=2160,[1,2,5].contains(format),
              data.count==16+width*height*4 else { return nil }
        // Own immutable bytes; no pointer into a mutable guest/display canvas.
        let pixels=Data(data.dropFirst(16))
        guard let provider=CGDataProvider(data:pixels as CFData) else { return nil }
        let info:CGBitmapInfo = format==5 ?
            [.byteOrder32Little,CGBitmapInfo(rawValue:CGImageAlphaInfo.noneSkipFirst.rawValue)] :
            [.byteOrder32Big,CGBitmapInfo(rawValue:CGImageAlphaInfo.noneSkipLast.rawValue)]
        return CGImage(width:width,height:height,bitsPerComponent:8,bitsPerPixel:32,
            bytesPerRow:width*4,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:info,
            provider:provider,decode:nil,shouldInterpolate:true,intent:.defaultIntent)
    }
}
