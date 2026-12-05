import Foundation
import CoreGraphics

@main struct AndroidRawFrameTests {
    static func main() {
        func packet(_ width:UInt32,_ height:UInt32,_ format:UInt32,_ pixels:[UInt8]) -> Data {
            var data=Data()
            for value in [width,height,format,UInt32(0)] {
                var word=value.littleEndian
                withUnsafeBytes(of:&word) { data.append(contentsOf:$0) }
            }
            data.append(contentsOf:pixels);return data
        }
        var checks=0
        func check(_ value:Bool) { precondition(value);checks+=1 }
        for format:UInt32 in [1,2,5] {
            let colors:[UInt8]=format==5 ? [30,20,10,255,60,50,40,255] : [10,20,30,255,40,50,60,255]
            var bytes=packet(2,1,format,colors)
            guard let image=AndroidRawFrame.image(bytes) else { fatalError("valid Android frame rejected") }
            check(image.width==2 && image.height==1)
            bytes[16]=0
            let retained=image.dataProvider!.data! as Data
            check(retained.first==colors.first) // owned data survives source mutation
            var rgba=[UInt8](repeating:0,count:8)
            rgba.withUnsafeMutableBytes { pixels in
                let context=CGContext(data:pixels.baseAddress,width:2,height:1,bitsPerComponent:8,bytesPerRow:8,
                    space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGBitmapInfo.byteOrder32Big.rawValue|CGImageAlphaInfo.premultipliedLast.rawValue)!
                context.draw(image,in:CGRect(x:0,y:0,width:2,height:1))
            }
            check(Array(rgba[0..<3])==[10,20,30] && Array(rgba[4..<7])==[40,50,60])
        }
        for bad in [Data(),Data(repeating:0,count:15),packet(0,1,1,[]),packet(1,0,1,[]),
                    packet(UInt32.max,1,1,[]),packet(1,UInt32.max,1,[]),packet(1,1,3,[0,0,0,0]),
                    packet(1,1,1,[0,0,0]),packet(1,1,1,[0,0,0,0,0])] {
            check(AndroidRawFrame.image(bad)==nil)
        }
        print("Android framebuffer colors, ownership and malformed packets: \(checks) checks PASS")
    }
}
