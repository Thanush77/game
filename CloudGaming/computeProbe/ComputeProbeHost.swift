// SPDX-License-Identifier: GPL-3.0-or-later
// Mac development control only. No phone or Cocoon/provider access.
import Foundation
import Metal
import CoreMedia
import CoreVideo
import VideoToolbox

private enum Failure: Error { case invalid(String), status(OSStatus) }
private func check(_ value: OSStatus) throws { if value != noErr { throw Failure.status(value) } }
private func percentile(_ values: [Double], _ p: Double) -> Double {
    let a=values.sorted(); return a.isEmpty ? 0 : a[Int(Double(a.count-1)*p)]
}
private struct Sample { var bgra: UInt32; var depth: UInt32 }
private final class ComputeRenderer {
    let device: MTLDevice
    private let queue: MTLCommandQueue, pipeline: MTLComputePipelineState, buffer: MTLBuffer
    init() throws {
        guard let d=MTLCreateSystemDefaultDevice(), let q=d.makeCommandQueue(),
              let b=d.makeBuffer(length: 1280*720*8, options: .storageModeShared) else { throw Failure.invalid("Metal unavailable") }
        device=d; queue=q; buffer=b
        let source=hallowProbeRasterSource + """
        \n#include <metal_stdlib>
        using namespace metal;
        kernel void raster(device HP_Sample *out [[buffer(0)]], constant int *p [[buffer(1)]], uint2 xy [[thread_position_in_grid]]) {
            if (xy.x>=uint(p[0]) || xy.y>=uint(p[1])) return;
            out[xy.y*uint(p[0])+xy.x]=hpPixel(int(xy.x),int(xy.y),p[0],p[1],p[2],p[3]);
        }
        """
        let library=try d.makeLibrary(source: source, options: nil)
        guard let function=library.makeFunction(name: "raster") else { throw Failure.invalid("Compute kernel missing") }
        pipeline=try d.makeComputePipelineState(function: function)
    }
    func render(width: Int, shift: Int, reverse: Bool=false) throws -> (UnsafePointer<Sample>, Double, Double) {
        guard [64,640,1280].contains(width), abs(shift)<=width/4 else { throw Failure.invalid("Scene bounds") }
        let height=width*9/16, start=ProcessInfo.processInfo.systemUptime
        guard let command=queue.makeCommandBuffer(), let encoder=command.makeComputeCommandEncoder() else { throw Failure.invalid("Compute command unavailable") }
        let parameters=[Int32(width),Int32(height),Int32(shift),reverse ? Int32(1) : Int32(0)]
        encoder.setComputePipelineState(pipeline); encoder.setBuffer(buffer,offset: 0,index: 0)
        parameters.withUnsafeBytes { encoder.setBytes($0.baseAddress!,length: $0.count,index: 1) }
        encoder.dispatchThreads(.init(width: width,height: height,depth: 1),threadsPerThreadgroup: .init(width: 8,height: 8,depth: 1))
        encoder.endEncoding(); command.commit(); command.waitUntilCompleted()
        guard command.status == .completed else { throw Failure.invalid("GPU compute failed") }
        return (UnsafePointer(buffer.contents().assumingMemoryBound(to: Sample.self)),
                (ProcessInfo.processInfo.systemUptime-start)*1000,
                max(0,command.gpuEndTime-command.gpuStartTime)*1000)
    }
}

private final class HardwareEncoder {
    private var session: VTCompressionSession?
    private var result: CMSampleBuffer?, callbackStatus: OSStatus=0
    private let lock=NSLock()
    let width: Int, height: Int
    private(set) var hardware=false
    init(width: Int) throws {
        self.width=width; height=width*9/16
        try check(VTCompressionSessionCreate(allocator: nil,width: Int32(width),height: Int32(height),codecType: kCMVideoCodecType_H264,
            encoderSpecification: [kVTVideoEncoderSpecification_RequireHardwareAcceleratedVideoEncoder:true] as CFDictionary,
            imageBufferAttributes: nil,compressedDataAllocator: nil,outputCallback: { ref,_,status,_,sample in
                guard let ref else { return }; let object=Unmanaged<HardwareEncoder>.fromOpaque(ref).takeUnretainedValue()
                object.lock.lock(); object.callbackStatus=status; object.result=sample; object.lock.unlock()
            },refcon: Unmanaged.passUnretained(self).toOpaque(),compressionSessionOut: &session))
        guard let session else { throw Failure.invalid("Encoder unavailable") }
        for (key,value):(CFString,CFTypeRef) in [
            (kVTCompressionPropertyKey_RealTime,kCFBooleanTrue!),
            (kVTCompressionPropertyKey_AllowFrameReordering,kCFBooleanFalse!),
            (kVTCompressionPropertyKey_ExpectedFrameRate,NSNumber(value:30)),
            (kVTCompressionPropertyKey_MaxKeyFrameInterval,NSNumber(value:30)),
            (kVTCompressionPropertyKey_AverageBitRate,NSNumber(value:2_000_000))] {
            try check(VTSessionSetProperty(session,key:key,value:value))
        }
        try check(VTCompressionSessionPrepareToEncodeFrames(session))
        var value:Unmanaged<CFTypeRef>?
        try check(withUnsafeMutablePointer(to:&value){VTSessionCopyProperty(session,key:kVTCompressionPropertyKey_UsingHardwareAcceleratedVideoEncoder,allocator:nil,valueOut:UnsafeMutableRawPointer($0))})
        hardware=(value?.takeRetainedValue() as? NSNumber)?.boolValue == true
        guard hardware else { throw Failure.invalid("Software encoder refused") }
    }
    deinit { if let session { VTCompressionSessionInvalidate(session) } }
    func encode(_ pixel: CVPixelBuffer, sequence: Int) throws -> HallowStreamMessage {
        guard let session else { throw Failure.invalid("Encoder missing") }
        lock.lock(); result=nil; callbackStatus=0; lock.unlock()
        try check(VTCompressionSessionEncodeFrame(session,imageBuffer:pixel,presentationTimeStamp:CMTime(value:Int64(sequence),timescale:30),
            duration:CMTime(value:1,timescale:30),frameProperties:nil,sourceFrameRefcon:nil,infoFlagsOut:nil))
        // One frame in flight: bounded queue; timing includes callback completion.
        try check(VTCompressionSessionCompleteFrames(session,untilPresentationTimeStamp:.invalid))
        lock.lock(); let sample=result, status=callbackStatus; lock.unlock()
        try check(status)
        guard let sample, let block=CMSampleBufferGetDataBuffer(sample), let format=CMSampleBufferGetFormatDescription(sample) else { throw Failure.invalid("No encoded frame") }
        let size=CMBlockBufferGetDataLength(block)
        guard (1...2_097_152).contains(size) else { throw Failure.invalid("Encoded frame bound") }
        var message=HallowStreamMessage(kind:.frame); message.sequence=UInt64(sequence+1)
        message.width=width; message.height=height; message.pts=Double(sequence)/30
        message.data=Data(count:size)
        try check(message.data.withUnsafeMutableBytes{CMBlockBufferCopyDataBytes(block,atOffset:0,dataLength:size,destination:$0.baseAddress!)})
        for index in 0..<2 {
            var bytes:UnsafePointer<UInt8>?, count=0, total=0
            try check(CMVideoFormatDescriptionGetH264ParameterSetAtIndex(format,parameterSetIndex:index,parameterSetPointerOut:&bytes,
                parameterSetSizeOut:&count,parameterSetCountOut:&total,nalUnitHeaderLengthOut:nil))
            guard let bytes,(1...1024).contains(count) else { throw Failure.invalid("H264 parameters") }
            if index==0 { message.sps=Data(bytes:bytes,count:count) } else { message.pps=Data(bytes:bytes,count:count) }
        }
        return message
    }
}

@main private struct ComputeProbeHost {
    static func main() {
        do { try run() } catch { FileHandle.standardError.write(Data("Compute probe failed: \(error)\n".utf8)); exit(1) }
    }
    private static func run() throws {
        let args=Array(CommandLine.arguments.dropFirst())
        // Existing TLS bridge invokes producer(width,fps,duration,report).
        // Benchmark mode remains width,seconds,fresh-folder; optional stdin controls.
        let bridge=args.count==4 && args.last != "--stdin-controls"
        let interactive=bridge || args.last == "--stdin-controls"
        guard (args.count==3 || args.count==4),let width=Int(args[0]),[640,1280].contains(width),
              let duration=Double(args[bridge ? 2 : 1]),duration.isFinite,(1...30).contains(duration),
              duration.rounded(.down)==duration,(!bridge || args[1]=="30"),
              (args.count==3 || bridge || args.last == "--stdin-controls") else { throw Failure.invalid("Expected bounded width/seconds/output or TLS producer arguments") }
        let seconds=Int(duration)
        let folder=URL(fileURLWithPath:bridge ? args[3]+".compute" : args[2],isDirectory:true)
        let reportURL=bridge ? URL(fileURLWithPath:args[3]) : folder.appendingPathComponent("host.json")
        guard !FileManager.default.fileExists(atPath:reportURL.path) else { throw Failure.invalid("Report already exists") }
        guard !FileManager.default.fileExists(atPath:folder.path) else { throw Failure.invalid("Output already exists") }
        try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
        let renderer=try ComputeRenderer()
        for shift in [-16,0,16] { for reverse in [false,true] {
            let (pixels,_,_)=try renderer.render(width:64,shift:shift,reverse:reverse)
            try Data(bytes:pixels,count:64*36*8).write(to:folder.appendingPathComponent("pixels-\(shift)-\(reverse ? 1 : 0).raw"))
        } }
        let encoder=try HardwareEncoder(width:width),height=width*9/16
        var pixel:CVPixelBuffer?
        try check(CVPixelBufferCreate(nil,width,height,kCVPixelFormatType_32BGRA,[kCVPixelBufferIOSurfacePropertiesKey:[:]] as CFDictionary,&pixel))
        guard let pixel else { throw Failure.invalid("Pixel allocation") }
        var compute=[Double](),gpu=[Double](),copy=[Double](),encode=[Double](),service=[Double](),cadence=[Double]()
        var images=Set<UInt64>(), frames=0, previous=0.0,thermal=Set<String>()
        let controls=ComputeControl()
        if interactive { controls.start() }
        var positionFixed=0, movementFrames=0, pausedFrames=0
        var trace=[[String:Any]]()
        let start=ProcessInfo.processInfo.systemUptime
        for index in 0..<(seconds*30) {
            let deadline=start+Double(index)/30, now=ProcessInfo.processInfo.systemUptime
            if now<deadline { Thread.sleep(forTimeInterval:deadline-now) }
            let input=controls.snapshot()
            if interactive && input.finished { break }
            let state=ProcessInfo.processInfo.thermalState
            guard state != .serious && state != .critical else { throw Failure.invalid("Thermal stop") }
            thermal.insert(String(state.rawValue))
            let t0=ProcessInfo.processInfo.systemUptime
            if index>=10 { cadence.append((t0-previous)*1000) }; previous=t0
            let previousPosition=positionFixed
            if interactive && !input.paused {
                positionFixed=max(-width/4*1000,min(width/4*1000,positionFixed+input.x*width/128))
            }
            if positionFixed != previousPosition { movementFrames+=1 }
            if interactive && input.paused { pausedFrames+=1 }
            let shift=interactive ? positionFixed/1000 : ((index/10)%17-8)*width/64
            let (pixels,computeMs,gpuMs)=try renderer.render(width:width,shift:shift)
            let t1=ProcessInfo.processInfo.systemUptime
            try check(CVPixelBufferLockBaseAddress(pixel,[]))
            guard let address=CVPixelBufferGetBaseAddress(pixel) else { throw Failure.invalid("Pixel address") }
            let row=CVPixelBufferGetBytesPerRow(pixel)
            var hash:UInt64=14695981039346656037
            for y in 0..<height {
                let dest=address.advanced(by:y*row).assumingMemoryBound(to:UInt32.self)
                for x in 0..<width {
                    let value=pixels[y*width+x].bgra; dest[x]=value
                    if x%32==0 && y%16==0 { hash=(hash^UInt64(value)) &* 1099511628211 }
                }
            }
            CVPixelBufferUnlockBaseAddress(pixel,[]); images.insert(hash)
            let t2=ProcessInfo.processInfo.systemUptime
            var message=try encoder.encode(pixel,sequence:index)
            message.inputSequence=interactive ? input.sequence : UInt64(index/10+1)
            message.sentAt=interactive ? input.sentAt : 0
            message.x=shift;message.y=input.paused ? 1 : 0
            if interactive { trace.append(["frame":index+1,"inputSequence":input.sequence,"shift":shift,"paused":input.paused,"gpuImageHash":String(hash)]) }
            let t3=ProcessInfo.processInfo.systemUptime
            let packet=try HallowStreamFramer.encode(message)
            try FileHandle.standardOutput.write(contentsOf:packet)
            if index>=10 {
                compute.append(computeMs); gpu.append(gpuMs); copy.append((t2-t1)*1000)
                encode.append((t3-t2)*1000); service.append((t3-t0)*1000)
            }
            frames+=1
        }
        let elapsed=ProcessInfo.processInfo.systemUptime-start
        func summary(_ a:[Double])->[String:Double] { ["p50":percentile(a,0.5),"p95":percentile(a,0.95),"p99":percentile(a,0.99),"max":a.max() ?? 0] }
        let finalInput=controls.snapshot()
        let report:[String:Any]=["scope":"Actual Intel Mac Metal compute and required hardware H264; not CUDA/Cocoon/GTA",
            "gpu":renderer.device.name,"gpuRegistryID":String(renderer.device.registryID),"width":width,"height":height,"targetFPS":30,
            "requestedSeconds":seconds,"frames":frames,"elapsedSeconds":elapsed,"hardwareEncoder":encoder.hardware,
            "computeDispatchWallMs":summary(compute),"gpuExecutionMs":summary(gpu),"pixelCopyMs":summary(copy),
            "encodeCallbackMs":summary(encode),"frameServiceMs":summary(service),"frameStartIntervalMs":summary(cadence),
            "framesOverServiceBudget":service.filter{$0>1000.0/30}.count,"measuredFramesAfterWarmup":service.count,
            "distinctSampledImages":images.count,"syntheticInput":!interactive,"thermalRawStates":Array(thermal).sorted(),
            "inputEvents":finalInput.accepted,"rejectedInputEvents":finalInput.rejected,"pauseCount":finalInput.pauses,"resumeCount":finalInput.resumes,
            "inputMovementFrames":movementFrames,"pausedFrames":pausedFrames,"controlTrace":trace,"finishReason":finalInput.finishReason,
            "maxFramesInFlight":1,"pixelOracleCases":6,"phoneUsed":false,"cocoonExecution":false,"cudaExecution":false,"gtaGameplay":false]
        try JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys]).write(to:reportURL)
        try FileHandle.standardOutput.write(contentsOf:HallowStreamFramer.encode(HallowStreamMessage(kind:.bye)))
    }
}
