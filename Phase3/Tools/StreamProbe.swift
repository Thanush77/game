// SPDX-License-Identifier: GPL-3.0-or-later
// Real loopback TLS / Metal / hardware H264 probe. This runs on Mac, not iPhone.
import Foundation
import VideoToolbox
import CoreMedia
import CoreVideo
import Darwin

private final class ProbeFrame {
    let message: HallowStreamMessage
    init(_ m: HallowStreamMessage) { message = m }
}
@main final class StreamProbe {
    private var decoder: VTDecompressionSession?, format: CMVideoFormatDescription?
    private let lock = NSLock()
    private var decoded = 0, mismatches = 0, failures = 0, audioPackets = 0
    private var polls = 0, sent = 0, suppressed = 0, lastAck: UInt64 = 0
    private var echoTimes: [Double] = []
    private var firstPixel: Double?, lastPixel: Double?
    private var hardware = false
    private let started = ProcessInfo.processInfo.systemUptime
    private let adaptive: Bool
    private let reportURL: URL
    init(adaptive: Bool, reportURL: URL) { self.adaptive = adaptive; self.reportURL = reportURL }
    static func main() {
        guard CommandLine.arguments.count == 3 else { exit(2) }
        let probe = StreamProbe(adaptive: CommandLine.arguments[1] == "adaptive", reportURL: URL(fileURLWithPath: CommandLine.arguments[2]))
        do { try probe.run() } catch { fputs("Probe rejected stream; inspect its JSON receipt.\n", stderr); exit(2) }
    }
    private func readExact(_ count: Int) throws -> Data? {
        var data = Data()
        while data.count < count {
            guard let part = try FileHandle.standardInput.read(upToCount: count-data.count), !part.isEmpty else {
                if data.isEmpty { return nil }; throw HallowStreamFailure.invalidLength
            }
            data.append(part)
        }
        return data
    }
    private func run() throws {
        let inputQueue = DispatchQueue(label: "halo-probe-input")
        let timer = DispatchSource.makeTimerSource(queue: inputQueue)
        var pacer = HaloInputPacer()
        timer.schedule(deadline: .now(), repeating: 1.0/30)
        timer.setEventHandler { [self] in
            let now = ProcessInfo.processInfo.systemUptime, t = now-started
            let x = t < 5 || (t >= 15 && t < 20) || t >= 35 ? 0 : t < 20 ? 900 : -900
            let y = x == 0 ? 0 : t < 25 ? 700 : -700
            lock.lock(); polls += 1; lock.unlock()
            if adaptive && !pacer.shouldSend(x: x, y: y, now: now) {
                lock.lock(); suppressed += 1; lock.unlock(); return
            }
            lock.lock(); sent += 1; let sequence = sent; lock.unlock()
            var message = HallowStreamMessage(kind: .input)
            message.sequence = UInt64(sequence); message.sentAt = now; message.x = x; message.y = y
            if let packet = try? HallowStreamFramer.encode(message) { try? FileHandle.standardOutput.write(contentsOf: packet) }
        }
        timer.resume()
        var thrown: Error?
        do {
            while let header = try readExact(4) {
                let count = header.reduce(0) { $0*256+Int($1) }
                guard (1...HallowStreamFramer.maximumPacket).contains(count), let data = try readExact(count) else { throw HallowStreamFailure.invalidLength }
                let message = try JSONDecoder().decode(HallowStreamMessage.self, from: data)
                try message.validate()
                if message.kind == .bye { break }
                if message.kind == .audio { audioPackets += 1; continue }
                guard message.kind == .frame else { throw HallowStreamFailure.invalidMessage }
                try decode(message)
            }
        } catch { thrown = error }
        timer.cancel()
        // Drain the serial input queue before sampling final counters.
        inputQueue.sync {}
        if let decoder { VTDecompressionSessionWaitForAsynchronousFrames(decoder); VTDecompressionSessionInvalidate(decoder) }
        lock.lock(); defer { lock.unlock() }
        let timing = HallowStreamTimingSummary(echoTimes)
        let pixelSpan = max(0, (lastPixel ?? started)-(firstPixel ?? started))
        let report: [String: Any] = ["schema":"halo.phase3.mac-stream/1", "environment":"Mac loopback TLS; not iPhone / Internet / GTA",
            "adaptive":adaptive, "decodedFrames":decoded, "hardwareDecoderConfirmed":hardware,
            "pixelWitnessChecked":decoded, "pixelWitnessMismatches":mismatches, "decodeFailures":failures,
            "audioPacketsReceived":audioPackets, "inputPolls":polls, "inputPackets":sent, "inputSuppressed":suppressed,
            "decodeSpanSeconds":pixelSpan, "decodeCallbackCadenceHz":pixelSpan > 0 ? Double(max(0,decoded-1))/pixelSpan : 0,
            "firstDecodeSeconds":(firstPixel ?? started)-started, "wallSeconds":ProcessInfo.processInfo.systemUptime-started,
            "inputEchoMedianMs":timing.median, "inputEchoP95Ms":timing.p95,
            "physicalDisplayFPSMeasured":false, "energyReductionMeasured":false, "gtaGameplay":false,
            "passed":thrown == nil && decoded > 100 && mismatches == 0 && failures == 0 && hardware]
        try JSONSerialization.data(withJSONObject: report, options:[.prettyPrinted,.sortedKeys]).write(to:reportURL,options:.atomic)
        if let thrown { throw thrown }
        if mismatches > 0 || decoded <= 100 || failures > 0 || !hardware { throw HallowStreamFailure.invalidMessage }
    }
    private func decode(_ message: HallowStreamMessage) throws {
        if decoder == nil {
            let result = message.sps.withUnsafeBytes { a in message.pps.withUnsafeBytes { b in
                let pointers = [a.bindMemory(to:UInt8.self).baseAddress!, b.bindMemory(to:UInt8.self).baseAddress!]
                return CMVideoFormatDescriptionCreateFromH264ParameterSets(allocator:nil, parameterSetCount:2,
                    parameterSetPointers:pointers, parameterSetSizes:[message.sps.count,message.pps.count], nalUnitHeaderLength:4, formatDescriptionOut:&format)
            } }
            guard result == noErr, let format else { throw HallowStreamFailure.invalidMessage }
            var callback = VTDecompressionOutputCallbackRecord(decompressionOutputCallback: { ref, frame, status, _, pixel, _, _ in
                guard let ref, let frame else { return }
                let probe = Unmanaged<StreamProbe>.fromOpaque(ref).takeUnretainedValue()
                let context = Unmanaged<ProbeFrame>.fromOpaque(frame).takeRetainedValue()
                probe.received(pixel, status:status, message:context.message)
            }, decompressionOutputRefCon:Unmanaged.passUnretained(self).toOpaque())
            let status = VTDecompressionSessionCreate(allocator:nil, formatDescription:format,
                decoderSpecification:[kVTVideoDecoderSpecification_RequireHardwareAcceleratedVideoDecoder:true] as CFDictionary,
                imageBufferAttributes:[kCVPixelBufferPixelFormatTypeKey:kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange] as CFDictionary,
                outputCallback:&callback,decompressionSessionOut:&decoder)
            guard status == noErr, let decoder else { throw HallowStreamFailure.invalidMessage }
            var raw: Unmanaged<CFTypeRef>?
            let copied = withUnsafeMutablePointer(to:&raw) { VTSessionCopyProperty(decoder,
                key:kVTDecompressionPropertyKey_UsingHardwareAcceleratedVideoDecoder,allocator:nil,valueOut:UnsafeMutableRawPointer($0)) }
            hardware = copied == noErr && (raw?.takeRetainedValue() as? NSNumber)?.boolValue == true
        }
        var block: CMBlockBuffer?
        guard CMBlockBufferCreateWithMemoryBlock(allocator:nil,memoryBlock:nil,blockLength:message.data.count,blockAllocator:nil,
            customBlockSource:nil,offsetToData:0,dataLength:message.data.count,flags:0,blockBufferOut:&block) == noErr, let block else { throw HallowStreamFailure.invalidMessage }
        let copied = message.data.withUnsafeBytes { CMBlockBufferReplaceDataBytes(with:$0.baseAddress!,blockBuffer:block,offsetIntoDestination:0,dataLength:message.data.count) }
        var sample: CMSampleBuffer?
        guard copied == noErr, CMSampleBufferCreateReady(allocator:nil,dataBuffer:block,formatDescription:format,sampleCount:1,
            sampleTimingEntryCount:0,sampleTimingArray:nil,sampleSizeEntryCount:1,sampleSizeArray:[message.data.count],sampleBufferOut:&sample) == noErr,
            let sample, let decoder else { throw HallowStreamFailure.invalidMessage }
        let context = Unmanaged.passRetained(ProbeFrame(message)).toOpaque()
        let status = VTDecompressionSessionDecodeFrame(decoder,sampleBuffer:sample,flags:[],frameRefcon:context,infoFlagsOut:nil)
        if status != noErr { Unmanaged<ProbeFrame>.fromOpaque(context).release(); throw HallowStreamFailure.invalidMessage }
    }
    private func received(_ pixel: CVPixelBuffer?, status: OSStatus, message: HallowStreamMessage) {
        lock.lock(); defer { lock.unlock() }
        guard status == noErr, let pixel else { failures += 1; return }
        var stamp: HaloPixelWitness.Stamp?
        if CVPixelBufferGetPlaneCount(pixel) > 0, CVPixelBufferLockBaseAddress(pixel,.readOnly) == kCVReturnSuccess {
            if let base = CVPixelBufferGetBaseAddressOfPlane(pixel,0) {
                let rowBytes = CVPixelBufferGetBytesPerRowOfPlane(pixel,0)
                stamp = HaloPixelWitness.decode(width:CVPixelBufferGetWidthOfPlane(pixel,0),height:CVPixelBufferGetHeightOfPlane(pixel,0)) {
                    x,y in base.load(fromByteOffset:y*rowBytes+x,as:UInt8.self)
                }
            }
            CVPixelBufferUnlockBaseAddress(pixel,.readOnly)
        }
        decoded += 1
        if stamp?.frame != UInt16(truncatingIfNeeded:message.sequence) || stamp?.input != UInt16(truncatingIfNeeded:message.inputSequence) { mismatches += 1 }
        let now = ProcessInfo.processInfo.systemUptime
        if firstPixel == nil { firstPixel = now }; lastPixel = now
        if message.inputSequence > lastAck, message.sentAt > 0, now >= message.sentAt {
            echoTimes.append((now-message.sentAt)*1000); lastAck = message.inputSequence
        }
    }
}
