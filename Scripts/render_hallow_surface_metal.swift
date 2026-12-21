// Offscreen Mac smoke test of HALLOW's production surface renderer.
// The Python runner inserts source bodies verbatim. Mac output is not phone/FPS evidence.
import Foundation
import Metal
import MetalKit
import QuartzCore
import Compression
import simd
import CryptoKit
import Darwin
struct PackError: Error, CustomStringConvertible { let description: String }
enum GPUProbe { static let mode=0 }
#if arch(x86_64)
// Intel Swift cannot convert its imported Float16 spelling to Float. Keep the
// production body intact; provide a 2-byte binary16 adapter for probe loading.
struct Float16 { let bits:UInt16 }
extension Float {
    init(_ half:Float16) {
        let sign=UInt32(half.bits & 0x8000)<<16
        var exponent=Int((half.bits>>10)&31),mantissa=UInt32(half.bits&1023)
        if exponent==0 {
            if mantissa==0 { self.init(bitPattern:sign);return }
            exponent=1
            while mantissa&1024==0 { mantissa<<=1;exponent-=1 }
            mantissa &= 1023
        } else if exponent==31 { self.init(bitPattern:sign|0x7f800000|(mantissa<<13));return }
        self.init(bitPattern:sign|(UInt32(exponent+112)<<23)|(mantissa<<13))
    }
}
#endif
// INSERT_INFLATE
// INSERT_VIEW_CAMERA
// INSERT_REGION_STORE
// INSERT_SURFACE_WORLD

func run() throws {
#if arch(x86_64)
if CommandLine.arguments.count==3,CommandLine.arguments[1]=="--half-table" {
    var words=(0...65535).map { Float(Float16(bits:UInt16($0))).bitPattern.littleEndian }
    try words.withUnsafeMutableBytes { try Data($0).write(to:URL(fileURLWithPath:CommandLine.arguments[2]),options:.atomic) }
    return
}
#endif
guard CommandLine.arguments.count==4 else { throw PackError(description:"usage: surface-metal PACKAGE CAMERAS_JSON OUTPUT") }
let package=URL(fileURLWithPath:CommandLine.arguments[1],isDirectory:true)
let camerasURL=URL(fileURLWithPath:CommandLine.arguments[2]);let output=URL(fileURLWithPath:CommandLine.arguments[3],isDirectory:true)
let raw=try Data(contentsOf:package.appendingPathComponent("base.jsnw"))
guard raw.count>12,raw.prefix(4)==Data("JSNW".utf8) else { throw PackError(description:"invalid package") }
let headerLength=Int(raw.withUnsafeBytes { $0.loadUnaligned(fromByteOffset:8,as:UInt32.self) })
guard headerLength>0,headerLength<=raw.count-12,
      let h=try JSONSerialization.jsonObject(with:raw.subdata(in:12..<12+headerLength)) as? [String:Any],
      let sf=h["surface"] as? [String:Any],let stream=h["streamed"] as? [String:Any],let regions=stream["regions"] as? [String:[String:Any]],
      let cameras=try JSONSerialization.jsonObject(with:Data(contentsOf:camerasURL)) as? [[String:Any]],!cameras.isEmpty,
      let device=MTLCreateSystemDefaultDevice(),let queue=device.makeCommandQueue() else { throw PackError(description:"missing header, cameras or Metal device") }
try FileManager.default.createDirectory(at:output,withIntermediateDirectories:true)
let cold = cameras.first?["coldCache"] as? Bool == true
let store = try RegionStore(folder: cold ? output.appendingPathComponent("cache") : package.appendingPathComponent("regions"), streamed: stream)
if cold {
    store.parallel = 3
    store.fetch = { name, dest, done in
        DispatchQueue.global().asyncAfter(deadline: .now() + 0.01) {
            do { try Data(contentsOf:package.appendingPathComponent("regions/\(name).jsnr")).write(to:dest,options:.atomic);done(true) }
            catch { done(false) }
        }
    }
} else {
    for name in regions.keys { guard store.data(name) != nil else { throw PackError(description:"missing or changed region: \(name)") } }
}
let world=try SurfaceWorld(device:device,header:sf,store:store);world.reach=1e7
var records=[[String:Any]]()
for (i,c) in cameras.enumerated() {
    guard let eye=c["eye"] as? [NSNumber],eye.count==3,let yaw=c["yawDegrees"] as? NSNumber,
          let width=c["width"] as? Int,let height=c["height"] as? Int,let fov=c["fov"] as? NSNumber,
          width>0,height>0,width<=4096,height<=4096 else { throw PackError(description:"invalid camera") }
    let camera=ViewCamera(eye:SIMD3(eye[0].floatValue,eye[1].floatValue,eye[2].floatValue),yaw:yaw.floatValue * .pi/180,pitchUp:0)
    let started=CACurrentMediaTime()
    let complete=world.loadAll(around:camera.eye,timeout:60)
    let loading:[String:Any] = ["complete":complete,"tiles":world.loadedTileCount,"expectedTiles":world.infos.count,
                               "materials":world.loadedMaterialCount,"expectedMaterials":world.materials.count,"uniqueMaterialTextures":world.uniqueMaterialTextureCount,
                               "tileErrors":world.tileLoadErrors,"materialErrors":world.materialLoadErrors,
                               "regionsFetched":store.fetched,"regionRejected":store.loadFailures,
                               "macLoadSeconds":CACurrentMediaTime()-started]
    try JSONSerialization.data(withJSONObject:loading,options:[.prettyPrinted,.sortedKeys]).write(to:output.appendingPathComponent(String(format:"load-%02d.json",i)),options:.atomic)
    guard complete,world.loadedTileCount==world.infos.count,world.tileLoadErrors==0,
          world.loadedMaterialCount==world.materials.count,world.materialLoadErrors==0 else { throw PackError(description:"surface assets incomplete") }
    if c["exerciseEviction"] as? Bool == true {
        let far = camera.eye + SIMD3<Float>(1e9,1e9,0)
        world.prefetch(eye:far,ahead:far)
        guard world.loadedTileCount==0,world.loadedMaterialCount==0,world.uniqueMaterialTextureCount==0 else { throw PackError(description:"surface eviction retained assets") }
        guard world.loadAll(around:camera.eye,timeout:60),world.loadedMaterialCount==world.materials.count else { throw PackError(description:"surface reload incomplete") }
        let eviction:[String:Any] = ["evictedAll":true,"reloadedTiles":world.loadedTileCount,"reloadedMaterials":world.loadedMaterialCount,
                                    "reloadedUniqueTextures":world.uniqueMaterialTextureCount]
        try JSONSerialization.data(withJSONObject:eviction,options:[.prettyPrinted,.sortedKeys]).write(to:output.appendingPathComponent("eviction.json"),options:.atomic)
    }
    let colourDescriptor=MTLTextureDescriptor.texture2DDescriptor(pixelFormat:.rgba8Unorm,width:width,height:height,mipmapped:false)
    colourDescriptor.storageMode = .managed;colourDescriptor.usage = [.renderTarget,.shaderRead]
    let depthDescriptor=MTLTextureDescriptor.texture2DDescriptor(pixelFormat:.depth32Float,width:width,height:height,mipmapped:false)
    depthDescriptor.storageMode = .private;depthDescriptor.usage = .renderTarget
    guard let colour=device.makeTexture(descriptor:colourDescriptor),let depth=device.makeTexture(descriptor:depthDescriptor),let command=queue.makeCommandBuffer() else { throw PackError(description:"target allocation failed") }
    let pass=MTLRenderPassDescriptor();pass.colorAttachments[0].texture=colour;pass.colorAttachments[0].loadAction = .clear;pass.colorAttachments[0].storeAction = .store
    let bg=(h["background"] as? [NSNumber] ?? [0,0,0]).map{$0.doubleValue}
    pass.colorAttachments[0].clearColor=MTLClearColor(red:bg[0],green:bg[1],blue:bg[2],alpha:1)
    pass.depthAttachment.texture=depth;pass.depthAttachment.loadAction = .clear;pass.depthAttachment.storeAction = .dontCare;pass.depthAttachment.clearDepth=1
    guard let encoder=command.makeRenderCommandEncoder(descriptor:pass) else { throw PackError(description:"render encoder") }
    let scale=Float(height)/2/tan(fov.floatValue * .pi/360)
    let far = (c["far"] as? NSNumber)?.floatValue ?? 1e6
    guard far.isFinite, far > 2 else { throw PackError(description:"invalid camera far plane") }
    try world.encode(encoder,vp:camera.matrix(width:Float(width),height:Float(height),xs:scale,ys:scale,xc:Float(width)/2-0.5,yc:Float(height)/2-0.5,far:far),eye:camera.eye,format:.rgba8Unorm,
                     atmo:(.zero,.zero,.zero,.zero,.zero),tintMul:SIMD4(repeating:1),tintAdd:.zero)
    encoder.endEncoding()
    guard let blit=command.makeBlitCommandEncoder() else { throw PackError(description:"blit encoder") }
    blit.synchronize(resource:colour);blit.endEncoding();command.commit();command.waitUntilCompleted()
    guard command.status == .completed else { throw PackError(description:"Metal command failed: \(String(describing:command.error))") }
    var pixels=[UInt8](repeating:0,count:width*height*4)
    colour.getBytes(&pixels,bytesPerRow:width*4,from:MTLRegionMake2D(0,0,width,height),mipmapLevel:0)
    let filename=String(format:"view-%02d.rgba",i);try Data(pixels).write(to:output.appendingPathComponent(filename),options:.atomic)
    records.append(["file":filename,"tiles":world.lastTiles,"triangles":world.lastTriangles,"width":width,"height":height,"camera":c])
}
let result:[String:Any]=["status":"MAC_METAL_SURFACE_SMOKE","device":device.name,"views":records,"phoneRun":false,"gameplay":false,
                        "packageBaseSHA256":SHA256.hash(data:raw).map { String(format:"%02x",$0) }.joined(),
                        "sourceRenderer":"HALLOW SurfaceWorld extracted without changes"]
try JSONSerialization.data(withJSONObject:result,options:[.prettyPrinted,.sortedKeys]).write(to:output.appendingPathComponent("result.json"),options:.atomic)
print(String(data:try JSONSerialization.data(withJSONObject:result,options:.sortedKeys),encoding:.utf8)!)
}
do { try run() } catch { fputs("surface-metal: \(error)\n",stderr);exit(2) }
