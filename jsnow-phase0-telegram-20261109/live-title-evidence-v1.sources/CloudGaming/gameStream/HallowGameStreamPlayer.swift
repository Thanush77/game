// SPDX-License-Identifier: GPL-3.0-or-later
// Native media/control receiver. No game simulation, asset cache or 3D renderer.
#if canImport(UIKit)
import AVFoundation
import CoreMedia
import CoreVideo
import Darwin
import QuartzCore
import SwiftUI
import UIKit
import VideoToolbox

private enum StreamPlayerError: Error { case display, audio, video(OSStatus), format, session, hardwareDecoder }

final class HallowGameStreamPlayer: NSObject, ObservableObject {
    @Published private(set) var status = "Ready"
    @Published private(set) var hasStopped = false
    let videoLayer = AVSampleBufferDisplayLayer()
    private let lane = DispatchQueue(label: "hallow.gamestream.lifecycle", qos: .userInitiated)
    private let lock = NSLock()
    private var core: OpaquePointer?
    private var decoder: VTDecompressionSession?, format: CMVideoFormatDescription?
    private var sps = Data(), pps = Data(), hardwareDecoder = false
    private var latest: (CVPixelBuffer, CMTime, HallowStreamFrameOrder.Frame)?
    private var frameOrder = HallowStreamFrameOrder()
    private var audioQueued = 0, dropped = 0, decodeErrors = 0
    private var needsIDR = true, stopped = true, requestedFPS = 120
    private var requestedWidth = 0, requestedHeight = 0
    private var displayLink: CADisplayLink?, observations = [NSObjectProtocol]()
    private var displayBootstrapped = false
    private let displayFormat = HallowStreamDisplayFormat()
    private let audioEngine = AVAudioEngine(), audioNode = AVAudioPlayerNode()
    private let audioFormat = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 48000, channels: 2, interleaved: true)!
    private var priorAudioCategory: AVAudioSession.Category?, priorAudioMode: AVAudioSession.Mode?
    private var priorAudioOptions: AVAudioSession.CategoryOptions = []
    private var startedAt = 0.0, endedAt = 0.0
    private var cpuUsage: HallowStreamCPUUsage?
    private var finalCPUReport: [String: Any]?

    override init() {
        super.init()
        videoLayer.videoGravity = .resizeAspect
        audioEngine.attach(audioNode)
        audioEngine.connect(audioNode, to: audioEngine.mainMixerNode, format: audioFormat)
    }
    // Call only after authenticated allocation/pairing/launch. No caller config,
    // credentials or game payload is written to disk. One player is one session.
    func start(address: String, launch: HallowGameStreamLaunch, bitrateKbps: Int = 20000,
               screen: UIScreen) throws {
        precondition(Thread.isMainThread)
        guard core == nil, stopped, [30,60,90,120].contains(launch.fps),
              screen.maximumFramesPerSecond >= launch.fps,
              ProcessInfo.processInfo.thermalState != .serious,
              ProcessInfo.processInfo.thermalState != .critical,
              !ProcessInfo.processInfo.isLowPowerModeEnabled,
              (1000...80000).contains(bitrateKbps), launch.inputKey.count == 16, launch.inputIV.count == 16,
              !address.isEmpty, address.utf8.count <= 253,
              !address.unicodeScalars.contains(where: { CharacterSet.controlCharacters.contains($0) }),
              [640,1280,1920].contains(launch.width), launch.height == launch.width * 9 / 16 else { throw StreamPlayerError.display }
        // A high-refresh display link additionally requires this application key.
        guard launch.fps <= 60 || Bundle.main.object(forInfoDictionaryKey: "CADisableMinimumFrameDurationOnPhone") as? Bool == true else { throw StreamPlayerError.display }
        let audioSession = AVAudioSession.sharedInstance()
        priorAudioCategory = audioSession.category; priorAudioMode = audioSession.mode; priorAudioOptions = audioSession.categoryOptions
        do {
            try audioSession.setCategory(.playback, mode: .default, options: [.mixWithOthers])
            try audioSession.setActive(true)
            try audioEngine.start(); audioNode.play()
        } catch { restoreAudio(); throw StreamPlayerError.audio }
        var callbacks = HallowStreamCallbacks()
        callbacks.context = Unmanaged.passUnretained(self).toOpaque()
        callbacks.video = { ref, bytes, frame in
            guard let ref, let bytes, let frame else { return DR_NEED_IDR }
            return Unmanaged<HallowGameStreamPlayer>.fromOpaque(ref).takeUnretainedValue().video(bytes, frame.pointee)
        }
        callbacks.audio = { ref, pcm, count in
            guard let ref, let pcm else { return }
            Unmanaged<HallowGameStreamPlayer>.fromOpaque(ref).takeUnretainedValue().audio(pcm, Int(count))
        }
        callbacks.event = { ref, event, value in
            guard let ref else { return }
            let owner = Unmanaged<HallowGameStreamPlayer>.fromOpaque(ref).takeUnretainedValue()
            DispatchQueue.main.async { [weak owner] in
                guard let owner, !owner.isStopped else { return }
                switch Int(event) {
                case HALLOW_STREAM_CONNECTED: owner.status = "Connected · requesting \(owner.requestedFPS) fps"
                case HALLOW_STREAM_TERMINATED, HALLOW_STREAM_STAGE_FAILED: owner.stop(reason: "Stream ended (\(value))")
                case HALLOW_STREAM_POOR_NETWORK: owner.status = value == 0 ? "Connected" : "Network quality is poor"
                default: break
                }
            }
        }
        guard let created = HallowStreamCreate(&callbacks) else { restoreAudio(); throw StreamPlayerError.session }
        guard let link = screen.displayLink(withTarget: self, selector: #selector(displayTick)) else {
            HallowStreamDestroy(created); restoreAudio(); throw StreamPlayerError.display
        }
        core = created; requestedFPS = launch.fps
        requestedWidth = launch.width; requestedHeight = launch.height
        lock.lock(); stopped = false; lock.unlock()
        startedAt = CACurrentMediaTime()
        cpuUsage = HallowStreamCPUUsage(time: startedAt, cpuSeconds: HallowStreamCPUUsage.processSeconds(),
            logicalCores: max(1, ProcessInfo.processInfo.activeProcessorCount))
        link.preferredFrameRateRange = CAFrameRateRange(minimum: Float(launch.fps), maximum: Float(launch.fps), preferred: Float(launch.fps))
        link.add(to: .main, forMode: .common); displayLink = link
        observations.append(NotificationCenter.default.addObserver(forName: UIApplication.didEnterBackgroundNotification, object: nil, queue: .main) { [weak self] _ in self?.stop(reason: "Paused in background") })
        observations.append(NotificationCenter.default.addObserver(forName: ProcessInfo.thermalStateDidChangeNotification, object: nil, queue: .main) { [weak self] _ in
            if ProcessInfo.processInfo.thermalState == .serious || ProcessInfo.processInfo.thermalState == .critical {
                self?.stop(reason: "Paused to cool the phone")
            }
        })
        observations.append(NotificationCenter.default.addObserver(forName: .NSProcessInfoPowerStateDidChange, object: nil, queue: .main) { [weak self] _ in
            if ProcessInfo.processInfo.isLowPowerModeEnabled { self?.stop(reason: "Paused for Low Power Mode") }
        })
        status = "Connecting · requesting \(launch.fps) fps"
        // Retain the player through setup and until stop joins core callbacks.
        lane.async { [self] in
            guard let session = core else { return }
            var parameters = HallowStreamParameters()
            parameters.width = Int32(launch.width); parameters.height = Int32(launch.height)
            parameters.fps = Int32(launch.fps); parameters.bitrateKbps = Int32(bitrateKbps)
            withUnsafeMutableBytes(of: &parameters.inputKey) { _ = launch.inputKey.copyBytes(to: $0) }
            withUnsafeMutableBytes(of: &parameters.inputIV) { _ = launch.inputIV.copyBytes(to: $0) }
            let result = address.withCString { host in launch.appVersion.withCString { version in launch.rtspURL.withCString { url in
                parameters.address = host; parameters.version = version; parameters.rtspURL = url
                return HallowStreamStart(session, &parameters)
            } } }
            if result != 0 { DispatchQueue.main.async { [self] in stop(reason: "Connection failed (\(result))") } }
        }
    }
    private var isStopped: Bool { lock.lock(); defer { lock.unlock() }; return stopped }
    private func video(_ bytes: UnsafePointer<UInt8>, _ frame: HallowH264Frame) -> Int32 {
        lock.lock()
        let refuse = stopped || !frameOrder.canSubmit || (needsIDR && !frame.keyframe)
        if refuse { dropped += 1; lock.unlock(); return DR_NEED_IDR }
        lock.unlock()
        var submittedToken: UInt?
        do {
            guard let a = frame.sps, let b = frame.pps, frame.avccLength > 0,
                  frame.avccLength <= HALLOW_H264_MAX_FRAME else { throw StreamPlayerError.format }
            let newSPS = Data(bytes: a, count: frame.spsLength), newPPS = Data(bytes: b, count: frame.ppsLength)
            if sps != newSPS || pps != newPPS {
                lock.lock(); frameOrder.invalidate(); latest = nil; lock.unlock()
                if let decoder { VTDecompressionSessionWaitForAsynchronousFrames(decoder); VTDecompressionSessionInvalidate(decoder) }
                decoder = nil; format = nil
                let made = CMVideoFormatDescriptionCreateFromH264ParameterSets(allocator: nil, parameterSetCount: 2,
                    parameterSetPointers: [a,b], parameterSetSizes: [frame.spsLength,frame.ppsLength], nalUnitHeaderLength: 4, formatDescriptionOut: &format)
                guard made == noErr, let format else { throw StreamPlayerError.video(made) }
                let dims = CMVideoFormatDescriptionGetDimensions(format)
                guard dims.width == requestedWidth, dims.height == requestedHeight else { throw StreamPlayerError.format }
                var callback = VTDecompressionOutputCallbackRecord(decompressionOutputCallback: { ref, frameRef, status, flags, pixel, pts, _ in
                    guard let ref, let frameRef else { return }
                    let owner = Unmanaged<HallowGameStreamPlayer>.fromOpaque(ref).takeUnretainedValue()
                    owner.lock.lock(); defer { owner.lock.unlock() }
                    let success = status == noErr && !flags.contains(.frameDropped) && pixel != nil
                    switch owner.frameOrder.complete(token: UInt(bitPattern: frameRef), succeeded: success) {
                    case .ready(let identity):
                        if let pixel { owner.latest = (pixel,pts,identity) }
                    case .failed: owner.latest = nil; owner.needsIDR = true
                    case .discarded, .ignored: break
                    }
                }, decompressionOutputRefCon: Unmanaged.passUnretained(self).toOpaque())
                let created = VTDecompressionSessionCreate(allocator: nil, formatDescription: format,
                    decoderSpecification: [kVTVideoDecoderSpecification_RequireHardwareAcceleratedVideoDecoder: true] as CFDictionary,
                    imageBufferAttributes: [kCVPixelBufferPixelFormatTypeKey: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange,
                        kCVPixelBufferIOSurfacePropertiesKey: [:], kCVPixelBufferIOSurfaceCoreAnimationCompatibilityKey: true] as CFDictionary,
                    outputCallback: &callback, decompressionSessionOut: &decoder)
                guard created == noErr, let decoder else { throw StreamPlayerError.hardwareDecoder }
                var value: Unmanaged<CFTypeRef>?
                let queried = withUnsafeMutablePointer(to: &value) {
                    VTSessionCopyProperty(decoder, key: kVTDecompressionPropertyKey_UsingHardwareAcceleratedVideoDecoder,
                        allocator: nil, valueOut: UnsafeMutableRawPointer($0))
                }
                let hardware = (value?.takeRetainedValue() as? NSNumber)?.boolValue == true
                guard queried == noErr, hardware else { throw StreamPlayerError.hardwareDecoder }
                lock.lock(); hardwareDecoder = true; lock.unlock()
                _ = VTSessionSetProperty(decoder, key: kVTDecompressionPropertyKey_RealTime, value: kCFBooleanTrue)
                sps = newSPS; pps = newPPS
            }
            guard let format, let decoder else { throw StreamPlayerError.format }
            var block: CMBlockBuffer?
            let allocated = CMBlockBufferCreateWithMemoryBlock(allocator: nil, memoryBlock: nil, blockLength: frame.avccLength,
                blockAllocator: nil, customBlockSource: nil, offsetToData: 0, dataLength: frame.avccLength, flags: 0, blockBufferOut: &block)
            guard allocated == noErr, let block else { throw StreamPlayerError.video(allocated) }
            let copied = CMBlockBufferReplaceDataBytes(with: bytes, blockBuffer: block, offsetIntoDestination: 0, dataLength: frame.avccLength)
            guard copied == noErr else { throw StreamPlayerError.video(copied) }
            var timing = CMSampleTimingInfo(duration: CMTime(value: 1,timescale: Int32(requestedFPS)),
                presentationTimeStamp: CMTime(value: Int64(frame.presentationTimeUs),timescale: 1_000_000), decodeTimeStamp: .invalid)
            var length = frame.avccLength, sample: CMSampleBuffer?
            let made = CMSampleBufferCreateReady(allocator: nil, dataBuffer: block, formatDescription: format, sampleCount: 1,
                sampleTimingEntryCount: 1, sampleTimingArray: &timing, sampleSizeEntryCount: 1, sampleSizeArray: &length, sampleBufferOut: &sample)
            guard made == noErr, let sample else { throw StreamPlayerError.video(made) }
            lock.lock()
            // A decoder failure may arrive while this access unit's sample is
            // being built. Recheck recovery at admission under the same lock.
            guard !stopped, (!needsIDR || frame.keyframe),
                  let identity = frameOrder.submit(number: frame.frameNumber, presentationTimeUs: frame.presentationTimeUs) else {
                dropped += 1; lock.unlock(); return DR_NEED_IDR
            }
            submittedToken = identity.token; needsIDR = false; lock.unlock()
            var info = VTDecodeInfoFlags()
            let result = VTDecompressionSessionDecodeFrame(decoder, sampleBuffer: sample,
                flags: [._EnableAsynchronousDecompression], frameRefcon: UnsafeMutableRawPointer(bitPattern: identity.token), infoFlagsOut: &info)
            guard result == noErr, !info.contains(.frameDropped) else { throw StreamPlayerError.video(result) }
            return DR_OK
        } catch {
            lock.lock()
            if let submittedToken {
                let completion = frameOrder.complete(token: submittedToken, succeeded: false)
                // A failed retirement already invalidates its epoch. If the
                // callback retired it first, still invalidate on return error.
                if completion != .failed { frameOrder.invalidate() }
            } else { decodeErrors += 1; frameOrder.invalidate() }
            latest = nil; needsIDR = true; lock.unlock()
            if case StreamPlayerError.hardwareDecoder = error {
                DispatchQueue.main.async { [weak self] in self?.stop(reason: "Hardware video decoding unavailable") }
            }
            return DR_NEED_IDR
        }
    }
    @objc private func displayTick() {
        guard !isStopped else { return }
        if videoLayer.sampleBufferRenderer.status == .failed { stop(reason: "Video display failed"); return }
        // Do not feed a FIFO of stale decoded frames. Keep only newest surface.
        // Bootstrap once, as required by the already tested native Arena path.
        guard !displayBootstrapped || videoLayer.sampleBufferRenderer.isReadyForMoreMediaData else { return }
        lock.lock()
        let next = latest; latest = nil
        let identity = frameOrder.takeReady()
        lock.unlock()
        guard let (pixel,pts,frame) = next, identity == frame else { return }
        var sample: CMSampleBuffer?
        guard let format = displayFormat.description(for: pixel) else {
            lock.lock(); frameOrder.rejectDisplay(); lock.unlock(); return
        }
        var timing = CMSampleTimingInfo(duration: .invalid, presentationTimeStamp: pts, decodeTimeStamp: .invalid)
        guard CMSampleBufferCreateReadyWithImageBuffer(allocator: nil, imageBuffer: pixel, formatDescription: format, sampleTiming: &timing, sampleBufferOut: &sample) == noErr, let sample else {
            lock.lock(); frameOrder.rejectDisplay(); lock.unlock(); return
        }
        if let values = CMSampleBufferGetSampleAttachmentsArray(sample, createIfNecessary: true), CFArrayGetCount(values) > 0 {
            let first = unsafeBitCast(CFArrayGetValueAtIndex(values, 0), to: CFMutableDictionary.self)
            CFDictionarySetValue(first, Unmanaged.passUnretained(kCMSampleAttachmentKey_DisplayImmediately).toOpaque(), Unmanaged.passUnretained(kCFBooleanTrue).toOpaque())
        }
        lock.lock()
        if frameOrder.willEnqueue(frame) {
            videoLayer.sampleBufferRenderer.enqueue(sample); displayBootstrapped = true
        }
        lock.unlock()
    }
    private func audio(_ pcm: UnsafePointer<Float>, _ count: Int) {
        guard count > 0, count <= HALLOW_OPUS_MAX_SAMPLES else { return }
        lock.lock()
        guard !stopped, audioQueued + count <= max(1920,count) else { lock.unlock(); return }
        audioQueued += count; lock.unlock()
        guard let buffer = AVAudioPCMBuffer(pcmFormat: audioFormat, frameCapacity: AVAudioFrameCount(count)),
              let output = buffer.mutableAudioBufferList.pointee.mBuffers.mData else {
            lock.lock(); audioQueued -= count; lock.unlock(); return
        }
        buffer.frameLength = AVAudioFrameCount(count)
        memcpy(output, pcm, count * 2 * MemoryLayout<Float>.stride)
        audioNode.scheduleBuffer(buffer, completionCallbackType: .dataPlayedBack) { [weak self] _ in
            guard let self else { return }
            self.lock.lock(); self.audioQueued -= count; self.lock.unlock()
        }
    }
    func controller(buttons: UInt32, leftTrigger: UInt8 = 0, rightTrigger: UInt8 = 0,
                    leftX: Int16 = 0, leftY: Int16 = 0, rightX: Int16 = 0, rightY: Int16 = 0) {
        precondition(Thread.isMainThread)
        guard let core, !isStopped else { return }
        _ = HallowStreamController(core, buttons, leftTrigger, rightTrigger, leftX, leftY, rightX, rightY)
    }
    func stop(reason: String = "Disconnected") {
        precondition(Thread.isMainThread)
        lock.lock(); guard !stopped else { lock.unlock(); return }; stopped = true; latest = nil; frameOrder.stop(); lock.unlock()
        hasStopped = true
        endedAt = CACurrentMediaTime()
        finalCPUReport = cpuUsage?.observe(time: endedAt, cpuSeconds: HallowStreamCPUUsage.processSeconds())
        if let core {
            _ = HallowStreamController(core, 0,0,0,0,0,0,0)
            HallowStreamInterrupt(core)
        }
        displayLink?.invalidate(); displayLink = nil
        for observer in observations { NotificationCenter.default.removeObserver(observer) }; observations.removeAll()
        videoLayer.flushAndRemoveImage(); displayFormat.reset(); status = reason
        lane.async { [self] in
            if let core { HallowStreamDestroy(core) }
            if let decoder { VTDecompressionSessionWaitForAsynchronousFrames(decoder); VTDecompressionSessionInvalidate(decoder) }
            decoder = nil
            DispatchQueue.main.async { [self] in restoreAudio() }
        }
    }
    private func restoreAudio() {
        audioNode.stop(); audioEngine.stop()
        let session = AVAudioSession.sharedInstance()
        try? session.setActive(false, options: .notifyOthersOnDeactivation)
        if let category = priorAudioCategory, let mode = priorAudioMode {
            try? session.setCategory(category, mode: mode, options: priorAudioOptions)
        }
    }
    // Snapshot only. Enqueue/decoder callbacks are NOT measured photons or FPS.
    func metrics() -> [String: Any] {
        precondition(Thread.isMainThread)
        let elapsed = startedAt == 0 ? 0 : (endedAt == 0 ? CACurrentMediaTime() : endedAt) - startedAt
        let cpu = finalCPUReport ?? cpuUsage?.observe(time: CACurrentMediaTime(),
            cpuSeconds: HallowStreamCPUUsage.processSeconds()) ?? HallowStreamCPUUsage(time: .nan,
                cpuSeconds: nil, logicalCores: max(1, ProcessInfo.processInfo.activeProcessorCount)).report
        lock.lock(); defer { lock.unlock() }
        var result: [String: Any] = ["requestedFPS": requestedFPS, "seconds": elapsed, "hardwareDecoderConfirmed": hardwareDecoder,
            "submittedFrames": frameOrder.submitted, "decodedFrames": frameOrder.decoded, "displayEnqueues": frameOrder.enqueued,
            "discardedFrames": dropped + frameOrder.discarded, "decodeErrors": decodeErrors + frameOrder.failed, "pendingDecodes": frameOrder.pendingCount,
            "frameOrdering": frameOrder.report,
            "gpuUtilizationMeasured": false, "displayedFPSMeasured": false, "gameplayQualified": false,
            "phoneBudgetQualified": false, "surfaceTemperatureMeasured": false,
            "displayFormatDescriptionsCreated": displayFormat.creationCount,
            "thermalState": ProcessInfo.processInfo.thermalState.rawValue,
            "phoneRole": "network, input, hardware video decode, system display and audio; no game execution"]
        result.merge(cpu) { _, new in new }
        return result
    }
}

private final class HallowGameStreamVideoSurface: UIView {
    override func layoutSubviews() { super.layoutSubviews(); layer.sublayers?.first?.frame = bounds }
}
struct HallowGameStreamVideo: UIViewRepresentable {
    let player: HallowGameStreamPlayer
    final class Coordinator {
        var player: HallowGameStreamPlayer
        init(_ player: HallowGameStreamPlayer) { self.player = player }
    }
    func makeCoordinator() -> Coordinator { Coordinator(player) }
    func makeUIView(context: Context) -> UIView {
        let view = HallowGameStreamVideoSurface(); view.backgroundColor = .black
        view.layer.addSublayer(player.videoLayer); return view
    }
    func updateUIView(_ view: UIView, context: Context) {
        if context.coordinator.player !== player {
            context.coordinator.player.stop(reason: "Replaced by a new session")
            context.coordinator.player.videoLayer.removeFromSuperlayer()
            context.coordinator.player = player; view.layer.addSublayer(player.videoLayer)
        }
        player.videoLayer.frame = view.bounds
    }
    static func dismantleUIView(_ view: UIView, coordinator: Coordinator) {
        coordinator.player.stop()
        view.layer.sublayers?.first?.removeFromSuperlayer()
    }
}
#endif
