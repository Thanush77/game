import Foundation
import Metal
import CoreVideo
import VideoToolbox
import CoreMedia
import Darwin
#if canImport(RuntimeCore)
import RuntimeCore
#endif

private struct HostQuad { var rect: SIMD4<Float>; var color: SIMD4<Float> }
private struct RemoteInput {
    var sequence: UInt64 = 0; var sentAt = 0.0; var x = 0; var y = 0
    var paused = false; var pauseCount = 0; var resumeCount = 0
}
private final class InputMailbox {
    private let lock = NSLock()
    private var value = RemoteInput()
    private var receivedAt = 0.0
    private let leaseEnabled = ProcessInfo.processInfo.environment["HALO_PIXEL_WITNESS"] == "1"
    private(set) var rejected = 0
    func accept(_ message: HallowStreamMessage) {
        lock.lock(); defer { lock.unlock() }
        guard [.input, .pause, .resume].contains(message.kind), message.sequence > value.sequence else { rejected += 1; return }
        if message.kind == .pause, !value.paused { value.paused = true; value.pauseCount += 1 }
        if message.kind == .resume, value.paused { value.paused = false; value.resumeCount += 1 }
        value.sequence = message.sequence; value.sentAt = message.sentAt
        receivedAt = ProcessInfo.processInfo.systemUptime
        value.x = value.paused ? 0 : message.x; value.y = value.paused ? 0 : message.y
    }
    func sample() -> RemoteInput {
        lock.lock(); defer { lock.unlock() }
        var sample = value
        if leaseEnabled, ProcessInfo.processInfo.systemUptime - receivedAt > 0.8 { sample.x = 0; sample.y = 0 }
        return sample
    }
}
private final class FrameContext {
    let sequence: UInt64, input: RemoteInput, pts: Double, pixel: CVPixelBuffer
    init(sequence: UInt64, input: RemoteInput, pts: Double, pixel: CVPixelBuffer) {
        self.sequence = sequence; self.input = input; self.pts = pts; self.pixel = pixel
    }
}
private enum VideoFailure: Error { case metal, pixels, video(OSStatus) }

private final class ArenaVideoHost {
    let width: Int, height: Int, fps: Int, duration: Double, reportURL: URL
    let mailbox = InputMailbox()
    private let device: MTLDevice, queue: MTLCommandQueue, pipeline: MTLRenderPipelineState
    private var textureCache: CVMetalTextureCache!
    private var pool: CVPixelBufferPool!
    private var encoder: VTCompressionSession!
    private var sim = try! ArenaSimulation()
    private var clock = ArenaClock()
    private let inflight = DispatchSemaphore(value: 3)
    private let outputLock = NSLock(), statsLock = NSLock()
    private var frames = 0, encoded = 0, skipped = 0, failures = 0, outputBytes = 0
    private var activeInputSteps = 0
    private var pausedFrames = 0
    private var encodeTimes: [Double] = []
    private var encoderHardware = false
    private var start = 0.0, previous = 0.0
    private var timer: DispatchSourceTimer?
    private var lastCommand: MTLCommandBuffer?
    private let pixelWitness = ProcessInfo.processInfo.environment["HALO_PIXEL_WITNESS"] == "1"

    init(width: Int, fps: Int, duration: Double, reportURL: URL) throws {
        self.width = width; height = width * 9 / 16; self.fps = fps; self.duration = duration; self.reportURL = reportURL
        guard let device = MTLCreateSystemDefaultDevice(), let queue = device.makeCommandQueue() else { throw VideoFailure.metal }
        self.device = device; self.queue = queue
        let source = """
        #include <metal_stdlib>
        using namespace metal;
        struct Q { float4 rect; float4 color; };
        struct V { float4 position [[position]]; float4 color; };
        vertex V vs(uint v [[vertex_id]], uint i [[instance_id]], constant Q *q [[buffer(0)]]) {
          const float2 p[6]={float2(0,0),float2(1,0),float2(0,1),float2(0,1),float2(1,0),float2(1,1)};
          float2 xy=q[i].rect.xy+p[v]*q[i].rect.zw;
          V out;out.position=float4(xy.x/640-1,1-xy.y/360,0,1);out.color=q[i].color;return out;
        }
        fragment float4 fs(V in [[stage_in]]) {return in.color;}
        """
        let library = try device.makeLibrary(source: source, options: nil)
        let descriptor = MTLRenderPipelineDescriptor()
        descriptor.vertexFunction = library.makeFunction(name: "vs"); descriptor.fragmentFunction = library.makeFunction(name: "fs")
        descriptor.colorAttachments[0].pixelFormat = .bgra8Unorm
        pipeline = try device.makeRenderPipelineState(descriptor: descriptor)
        guard CVMetalTextureCacheCreate(nil, nil, device, nil, &textureCache) == kCVReturnSuccess,
              CVPixelBufferPoolCreate(nil, [kCVPixelBufferPoolMinimumBufferCountKey: 3] as CFDictionary,
                                      [kCVPixelBufferWidthKey: width, kCVPixelBufferHeightKey: height,
                                       kCVPixelBufferPixelFormatTypeKey: kCVPixelFormatType_32BGRA,
                                       kCVPixelBufferMetalCompatibilityKey: true,
                                       kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary, &pool) == kCVReturnSuccess else { throw VideoFailure.pixels }
        let pointer = Unmanaged.passUnretained(self).toOpaque()
        let status = VTCompressionSessionCreate(allocator: nil, width: Int32(width), height: Int32(height), codecType: kCMVideoCodecType_H264,
            encoderSpecification: [kVTVideoEncoderSpecification_RequireHardwareAcceleratedVideoEncoder: true] as CFDictionary,
            imageBufferAttributes: nil, compressedDataAllocator: nil,
            outputCallback: { ref, frameRef, status, _, sample in
                guard let ref, let frameRef else { return }
                let host = Unmanaged<ArenaVideoHost>.fromOpaque(ref).takeUnretainedValue()
                let frame = Unmanaged<FrameContext>.fromOpaque(frameRef).takeRetainedValue()
                host.compressed(frame: frame, status: status, sample: sample)
            }, refcon: pointer, compressionSessionOut: &encoder)
        guard status == noErr else { throw VideoFailure.video(status) }
        for (key, value): (CFString, CFTypeRef) in [
            (kVTCompressionPropertyKey_RealTime, kCFBooleanTrue!),
            (kVTCompressionPropertyKey_AllowFrameReordering, kCFBooleanFalse!),
            (kVTCompressionPropertyKey_ExpectedFrameRate, NSNumber(value: fps)),
            (kVTCompressionPropertyKey_MaxKeyFrameInterval, NSNumber(value: fps)),
            (kVTCompressionPropertyKey_AverageBitRate, NSNumber(value: max(500_000, width * height * 4)))
        ] {
            let result = VTSessionSetProperty(encoder, key: key, value: value)
            guard result == noErr else { throw VideoFailure.video(result) }
        }
        let prepared = VTCompressionSessionPrepareToEncodeFrames(encoder)
        guard prepared == noErr else { throw VideoFailure.video(prepared) }
        var hardware: Unmanaged<CFTypeRef>?
        let propertyStatus = withUnsafeMutablePointer(to: &hardware) {
            VTSessionCopyProperty(encoder, key: kVTCompressionPropertyKey_UsingHardwareAcceleratedVideoEncoder,
                                  allocator: nil, valueOut: UnsafeMutableRawPointer($0))
        }
        if propertyStatus == noErr {
            encoderHardware = (hardware?.takeRetainedValue() as? NSNumber)?.boolValue == true
        }
        guard encoderHardware else { throw VideoFailure.video(-1) }
    }
    func run() {
        DispatchQueue.global(qos: .userInitiated).async { [self] in
            var parser = HallowStreamFramer()
            var bytes = [UInt8](repeating: 0, count: 65_536)
            do {
                // Foundation can fill a requested pipe read before returning.
                // POSIX read delivers each available input batch immediately.
                while true {
                    let count = bytes.withUnsafeMutableBytes { Darwin.read(STDIN_FILENO, $0.baseAddress!, $0.count) }
                    if count < 0, errno == EINTR { continue }
                    if count <= 0 { break }
                    let data = Data(bytes.prefix(count))
                    for message in try parser.receive(data) { mailbox.accept(message) }
                }
            } catch { /* Invalid/closed input ends this research session. */ }
            DispatchQueue.main.async { [self] in finish() }
        }
        start = ProcessInfo.processInfo.systemUptime; previous = start
        let timer = DispatchSource.makeTimerSource(queue: .main); self.timer = timer
        timer.schedule(deadline: .now(), repeating: 1.0 / Double(fps), leeway: .milliseconds(1))
        timer.setEventHandler { [self] in
            let now = ProcessInfo.processInfo.systemUptime
            if now - start >= duration { finish() }
            render(now: now)
        }
        timer.resume(); dispatchMain()
    }
    private func send(_ message: HallowStreamMessage) throws {
        let packet = try HallowStreamFramer.encode(message)
        outputLock.lock(); defer { outputLock.unlock() }
        try FileHandle.standardOutput.write(contentsOf: packet)
        statsLock.lock(); outputBytes += packet.count; statsLock.unlock()
    }
    private func render(now: Double) {
        let input = mailbox.sample()
        let oldScore = sim.score, oldHits = sim.hits
        if input.paused { clock.reset(); pausedFrames += 1 }
        for _ in 0..<(input.paused ? 0 : clock.consume(seconds: now - previous)) {
            let oldX = sim.playerX, oldY = sim.playerY
            sim.step(.init(x: input.x, y: input.y))
            if (input.x != 0 || input.y != 0), oldX != sim.playerX || oldY != sim.playerY { activeInputSteps += 1 }
        }
        previous = now
        guard inflight.wait(timeout: .now()) == .success else { skipped += 1; return }
        var pixel: CVPixelBuffer?
        guard CVPixelBufferPoolCreatePixelBufferWithAuxAttributes(nil, pool,
            [kCVPixelBufferPoolAllocationThresholdKey: 3] as CFDictionary, &pixel) == kCVReturnSuccess, let pixel else {
            skipped += 1; inflight.signal(); return
        }
        var cvTexture: CVMetalTexture?
        guard CVMetalTextureCacheCreateTextureFromImage(nil, textureCache, pixel, nil, .bgra8Unorm, width, height, 0, &cvTexture) == kCVReturnSuccess,
              let cvTexture, let texture = CVMetalTextureGetTexture(cvTexture), let command = queue.makeCommandBuffer() else {
            inflight.signal(); recordFailure(); return
        }
        let descriptor = MTLRenderPassDescriptor()
        descriptor.colorAttachments[0].texture = texture; descriptor.colorAttachments[0].loadAction = .clear
        descriptor.colorAttachments[0].storeAction = .store; descriptor.colorAttachments[0].clearColor = .init(red: 0.02, green: 0.03, blue: 0.06, alpha: 1)
        var quads: [HostQuad] = []
        func quad(_ x: Float, _ y: Float, _ w: Float, _ h: Float, _ color: SIMD4<Float>) {
            quads.append(.init(rect: .init(x, y, w, h), color: color))
        }
        for r in sim.level.obstacles { quad(Float(r.x), Float(r.y), Float(r.width), Float(r.height), .init(0.14, 0.2, 0.3, 1)) }
        for body in sim.bodies where body.active {
            quad(Float(body.x) / 256 - 5, Float(body.y) / 256 - 5, 10, 10,
                 body.collectible ? .init(0.55, 0.95, 0.74, 1) : .init(0.95, 0.35, 0.38, 1))
        }
        quad(Float(sim.playerX) / 256 - 12, Float(sim.playerY) / 256 - 12, 24, 24, .init(0.4, 0.7, 1, 1))
        if pixelWitness {
            let bits = HaloPixelWitness.bits(frame: UInt64(frames + 1), input: input.sequence)
            for i in 0..<64 {
                let v: Float = bits & (1 << i) == 0 ? 0.04 : 0.96
                quad(Float(16 + (i % 8) * 8), Float(16 + (i / 8) * 8), 8, 8, .init(v,v,v,1))
            }
        }
        guard let vertices = device.makeBuffer(bytes: quads, length: quads.count * MemoryLayout<HostQuad>.stride, options: .storageModeShared),
              let render = command.makeRenderCommandEncoder(descriptor: descriptor) else { inflight.signal(); recordFailure(); return }
        render.setRenderPipelineState(pipeline); render.setVertexBuffer(vertices, offset: 0, index: 0)
        render.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: quads.count); render.endEncoding()
        frames += 1
        let frame = FrameContext(sequence: UInt64(frames), input: input, pts: now - start, pixel: pixel)
        let audioEvent = oldScore != sim.score || oldHits != sim.hits
        command.addCompletedHandler { [self, cvTexture] command in
            _ = cvTexture
            guard command.status == .completed else { statsLock.lock(); failures += 1; statsLock.unlock(); inflight.signal(); return }
            let retained = Unmanaged.passRetained(frame).toOpaque()
            let result = VTCompressionSessionEncodeFrame(encoder, imageBuffer: frame.pixel,
                presentationTimeStamp: CMTime(seconds: frame.pts, preferredTimescale: 60_000),
                duration: CMTime(value: 1, timescale: Int32(fps)), frameProperties: nil,
                sourceFrameRefcon: retained, infoFlagsOut: nil)
            if result != noErr {
                Unmanaged<FrameContext>.fromOpaque(retained).release(); inflight.signal()
                statsLock.lock(); failures += 1; statsLock.unlock()
            }
            if audioEvent { sendTone(frame: frame) }
        }
        lastCommand = command; command.commit()
    }
    private func sendTone(frame: FrameContext) {
        var audio = HallowStreamMessage(kind: .audio); audio.sequence = frame.sequence; audio.pts = frame.pts
        var samples = [Float](repeating: 0, count: 3840)
        for i in samples.indices {
            let phase = Double(i) * 880.0 * 2.0 * Double.pi / 48_000.0
            let envelope = Float(1.0 - Double(i) / 3840.0)
            samples[i] = Float(sin(phase)) * 0.12 * envelope
        }
        audio.data = samples.withUnsafeBufferPointer { Data(bytes: $0.baseAddress!, count: $0.count * MemoryLayout<Float>.stride) }
        try? send(audio)
    }
    private func compressed(frame: FrameContext, status: OSStatus, sample: CMSampleBuffer?) {
        defer { inflight.signal() }
        guard status == noErr, let sample, let block = CMSampleBufferGetDataBuffer(sample),
              let format = CMSampleBufferGetFormatDescription(sample) else { statsLock.lock(); failures += 1; statsLock.unlock(); return }
        var message = HallowStreamMessage(kind: .frame)
        message.sequence = frame.sequence; message.inputSequence = frame.input.sequence
        message.sentAt = frame.input.sentAt; message.pts = frame.pts; message.width = width; message.height = height
        let length = CMBlockBufferGetDataLength(block)
        guard length > 0, length <= 2_097_152 else { recordFailure(); return }
        message.data = Data(count: length)
        let copied = message.data.withUnsafeMutableBytes { bytes in
            CMBlockBufferCopyDataBytes(block, atOffset: 0, dataLength: length, destination: bytes.baseAddress!)
        }
        guard copied == noErr else { recordFailure(); return }
        for index in 0..<2 {
            var pointer: UnsafePointer<UInt8>?, size = 0, count = 0
            guard CMVideoFormatDescriptionGetH264ParameterSetAtIndex(format, parameterSetIndex: index,
                parameterSetPointerOut: &pointer, parameterSetSizeOut: &size, parameterSetCountOut: &count, nalUnitHeaderLengthOut: nil) == noErr,
                let pointer, (1...1024).contains(size) else { recordFailure(); return }
            if index == 0 { message.sps = Data(bytes: pointer, count: size) } else { message.pps = Data(bytes: pointer, count: size) }
        }
        do {
            try send(message)
            statsLock.lock(); encoded += 1
            encodeTimes.append((ProcessInfo.processInfo.systemUptime - start - frame.pts) * 1000); statsLock.unlock()
        } catch { statsLock.lock(); failures += 1; statsLock.unlock() }
    }
    private func recordFailure() { statsLock.lock(); failures += 1; statsLock.unlock() }
    private func finish() -> Never {
        timer?.cancel()
        // Wait for all GPU/encoder work before invalidating the session.
        lastCommand?.waitUntilCompleted()
        VTCompressionSessionCompleteFrames(encoder, untilPresentationTimeStamp: .invalid)
        for _ in 0..<3 {
            if inflight.wait(timeout: .now() + 10) != .success { recordFailure() }
        }
        VTCompressionSessionInvalidate(encoder)
        statsLock.lock()
        let sorted = encodeTimes.sorted()
        let report: [String: Any] = ["scope": "Real Metal rendering and required hardware H264 encoding on the Intel Mac; no GTA compatibility claim",
            "pixelWitnessEnabled": pixelWitness, "inputLeaseSeconds": pixelWitness ? 0.8 : 0,
            "width": width, "height": height, "targetFPS": fps, "durationSeconds": duration,
            "renderSubmissions": frames, "encodedFrames": encoded, "skippedBusyFrames": skipped, "failures": failures,
            "hardwareEncoderConfirmed": encoderHardware, "gpu": device.name, "cpu": HostMetrics.architecture,
            "outputFramedBytes": outputBytes, "simulationTicks": sim.tick, "simulationSHA256": sim.snapshot.digest,
            "encodeMedianMs": sorted.isEmpty ? 0 : sorted[sorted.count / 2],
            "encodeP95Ms": sorted.isEmpty ? 0 : sorted[Int(Double(sorted.count - 1) * 0.95)],
            "inputSequence": mailbox.sample().sequence, "droppedSimulationSteps": clock.droppedSteps,
            "inputMovementSteps": activeInputSteps, "playerX": sim.playerX, "playerY": sim.playerY,
            "pauseCount": mailbox.sample().pauseCount, "resumeCount": mailbox.sample().resumeCount, "pausedFrames": pausedFrames,
            "footprintBytes": HostMetrics.sample().physicalFootprintBytes ?? 0, "thermal": HostMetrics.sample().thermalState]
        statsLock.unlock()
        if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys, .prettyPrinted]) { try? data.write(to: reportURL, options: .atomic) }
        try? send(HallowStreamMessage(kind: .bye))
        exit(failures == 0 && encoded > 0 ? 0 : 1)
    }
}

@main private struct NativeArenaHost {
    static func main() {
        do {
            let args = Array(CommandLine.arguments.dropFirst())
            guard args.count == 4, let width = Int(args[0]), [320, 640, 1280, 1920].contains(width),
                  let fps = Int(args[1]), [30, 60].contains(fps), let duration = Double(args[2]), (1...120).contains(duration) else {
                throw VideoFailure.video(-1)
            }
            try ArenaVideoHost(width: width, fps: fps, duration: duration, reportURL: URL(fileURLWithPath: args[3])).run()
        } catch {
            FileHandle.standardError.write(Data("Arena video host failed: \(error)\n".utf8)); exit(1)
        }
    }
}
