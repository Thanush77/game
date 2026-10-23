// SPDX-License-Identifier: GPL-3.0-or-later
// Mac hardware control, not a Sunshine session or physical iPhone test.
import Foundation
import CoreMedia
import CoreVideo
import VideoToolbox

private enum ProbeFailure: Error { case invalid(String), video(OSStatus) }
private final class Decoder {
    private var session: VTDecompressionSession?
    private var format: CMVideoFormatDescription?
    private var sps = Data(), pps = Data()
    private let lock = NSLock()
    private var completed = 0, failures = 0
    private(set) var hardware = false
    var decoded: Int { lock.lock(); defer { lock.unlock() }; return completed }
    var errors: Int { lock.lock(); defer { lock.unlock() }; return failures }
    deinit { if let session { VTDecompressionSessionInvalidate(session) } }
    func submit(_ data: Data, sps: Data, pps: Data, pts: UInt64) throws {
        if self.sps != sps || self.pps != pps {
            if let session {
                VTDecompressionSessionWaitForAsynchronousFrames(session)
                VTDecompressionSessionInvalidate(session)
            }
            session = nil; format = nil
            self.sps = sps; self.pps = pps
            let status = sps.withUnsafeBytes { a in pps.withUnsafeBytes { b in
                CMVideoFormatDescriptionCreateFromH264ParameterSets(allocator: nil, parameterSetCount: 2,
                    parameterSetPointers: [a.bindMemory(to: UInt8.self).baseAddress!, b.bindMemory(to: UInt8.self).baseAddress!],
                    parameterSetSizes: [sps.count, pps.count], nalUnitHeaderLength: 4, formatDescriptionOut: &format)
            } }
            guard status == noErr, let format else { throw ProbeFailure.video(status) }
            var callback = VTDecompressionOutputCallbackRecord(decompressionOutputCallback: { ref, _, status, _, pixel, _, _ in
                guard let ref else { return }
                let decoder = Unmanaged<Decoder>.fromOpaque(ref).takeUnretainedValue()
                decoder.lock.lock(); defer { decoder.lock.unlock() }
                if status == noErr, pixel != nil { decoder.completed += 1 } else { decoder.failures += 1 }
            }, decompressionOutputRefCon: Unmanaged.passUnretained(self).toOpaque())
            let created = VTDecompressionSessionCreate(allocator: nil, formatDescription: format,
                decoderSpecification: [kVTVideoDecoderSpecification_RequireHardwareAcceleratedVideoDecoder: true] as CFDictionary,
                imageBufferAttributes: [kCVPixelBufferPixelFormatTypeKey: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange,
                    kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary,
                outputCallback: &callback, decompressionSessionOut: &session)
            guard created == noErr, let session else { throw ProbeFailure.video(created) }
            var value: Unmanaged<CFTypeRef>?
            let queried = withUnsafeMutablePointer(to: &value) {
                VTSessionCopyProperty(session, key: kVTDecompressionPropertyKey_UsingHardwareAcceleratedVideoDecoder,
                                      allocator: nil, valueOut: UnsafeMutableRawPointer($0))
            }
            hardware = queried == noErr && (value?.takeRetainedValue() as? NSNumber)?.boolValue == true
            guard hardware else { throw ProbeFailure.invalid("Software decode refused") }
        }
        var block: CMBlockBuffer?
        guard CMBlockBufferCreateWithMemoryBlock(allocator: nil, memoryBlock: nil, blockLength: data.count,
            blockAllocator: nil, customBlockSource: nil, offsetToData: 0, dataLength: data.count, flags: 0,
            blockBufferOut: &block) == noErr, let block else { throw ProbeFailure.invalid("Block allocation") }
        let copied = data.withUnsafeBytes { CMBlockBufferReplaceDataBytes(with: $0.baseAddress!, blockBuffer: block,
            offsetIntoDestination: 0, dataLength: data.count) }
        var timing = CMSampleTimingInfo(duration: .invalid,
            presentationTimeStamp: CMTime(value: Int64(pts), timescale: 1_000_000), decodeTimeStamp: .invalid)
        var size = data.count, sample: CMSampleBuffer?
        guard copied == noErr, let format, let session,
            CMSampleBufferCreateReady(allocator: nil, dataBuffer: block, formatDescription: format, sampleCount: 1,
                sampleTimingEntryCount: 1, sampleTimingArray: &timing, sampleSizeEntryCount: 1,
                sampleSizeArray: &size, sampleBufferOut: &sample) == noErr, let sample else { throw ProbeFailure.invalid("Sample construction") }
        let status = VTDecompressionSessionDecodeFrame(session, sampleBuffer: sample, flags: [._EnableAsynchronousDecompression],
                                                      frameRefcon: nil, infoFlagsOut: nil)
        guard status == noErr else { throw ProbeFailure.video(status) }
        // One outstanding frame for this correctness control; no latency/FPS claim.
        let waited = VTDecompressionSessionWaitForAsynchronousFrames(session)
        guard waited == noErr else { throw ProbeFailure.video(waited) }
    }
}

@main struct H264DecodeProbe {
    static func main() throws {
        guard CommandLine.arguments.count == 2 else { throw ProbeFailure.invalid("Fixture path required") }
        let messages = try JSONDecoder().decode([HallowStreamMessage].self,
            from: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1])))
        guard messages.count >= 30, messages.count <= 240 else { throw ProbeFailure.invalid("Fixture bound") }
        var state = HallowH264State(); HallowH264Initialize(&state)
        var scratch = [UInt8](repeating: 0, count: Int(HALLOW_H264_MAX_FRAME))
        var output = scratch, converted = 0, keyframes = 0
        let decoder = Decoder()
        for message in messages {
            try message.validate()
            guard message.kind == .frame else { throw ProbeFailure.invalid("Only frame fixtures") }
            var nals = [[UInt8]](), index = 0
            let bytes = [UInt8](message.data)
            while index < bytes.count {
                guard bytes.count - index >= 4 else { throw ProbeFailure.invalid("AVCC prefix") }
                let count = (0..<4).reduce(0) { ($0 << 8) | Int(bytes[index + $1]) }; index += 4
                guard count > 0, count <= bytes.count - index else { throw ProbeFailure.invalid("AVCC length") }
                nals.append(Array(bytes[index..<(index + count)])); index += count
            }
            let keyframe = nals.contains { ($0.first! & 0x1f) == 5 }
            if keyframe { keyframes += 1; nals.insert([UInt8](message.pps), at: 0); nals.insert([UInt8](message.sps), at: 0) }
            var annex = [UInt8]()
            for (n, nal) in nals.enumerated() { annex.append(contentsOf: n % 2 == 0 ? [0,0,0,1] : [0,0,1]); annex.append(contentsOf: nal) }
            guard annex.count <= scratch.count else { throw ProbeFailure.invalid("Annex B capacity") }
            // One-byte prefixes followed by bounded packet-like fragments.
            var ranges = [Range<Int>](), cursor = 0
            while cursor < annex.count {
                let end = min(annex.count, cursor + (cursor < 32 ? 1 : 997)); ranges.append(cursor..<end); cursor = end
            }
            var entries = [LENTRY](repeating: LENTRY(), count: ranges.count)
            var unit = DECODE_UNIT(); unit.fullLength = Int32(annex.count)
            unit.frameType = keyframe ? FRAME_TYPE_IDR : FRAME_TYPE_PFRAME
            unit.frameNumber = Int32(truncatingIfNeeded: message.sequence)
            unit.presentationTimeUs = UInt64(message.pts * 1_000_000)
            let values: (Data, Data, Data, UInt64) = try annex.withUnsafeMutableBufferPointer { source in
                try entries.withUnsafeMutableBufferPointer { chain in
                    for (i, range) in ranges.enumerated() {
                        chain[i].data = UnsafeMutableRawPointer(source.baseAddress! + range.lowerBound).assumingMemoryBound(to: CChar.self)
                        chain[i].length = Int32(range.count); chain[i].bufferType = BUFFER_TYPE_PICDATA
                        chain[i].next = i + 1 < chain.count ? chain.baseAddress! + i + 1 : nil
                    }
                    unit.bufferList = chain.baseAddress
                    return try withUnsafeMutablePointer(to: &state) { statePointer in
                        try scratch.withUnsafeMutableBufferPointer { scratchPointer in
                            try output.withUnsafeMutableBufferPointer { outputPointer in
                                var frame = HallowH264Frame()
                                guard HallowH264Convert(statePointer, &unit, scratchPointer.baseAddress, scratchPointer.count,
                                    outputPointer.baseAddress, outputPointer.count, &frame) == DR_OK,
                                    frame.sps != nil, frame.pps != nil else { throw ProbeFailure.invalid("Adapter rejected real H264") }
                                return (Data(bytes: outputPointer.baseAddress!, count: frame.avccLength),
                                        Data(bytes: frame.sps!, count: frame.spsLength), Data(bytes: frame.pps!, count: frame.ppsLength),
                                        frame.presentationTimeUs)
                            }
                        }
                    }
                }
            }
            guard values.0 == message.data, values.1 == message.sps, values.2 == message.pps else {
                throw ProbeFailure.invalid("Converted real frame differs from encoder input")
            }
            try decoder.submit(values.0, sps: values.1, pps: values.2, pts: values.3); converted += 1
        }
        guard decoder.hardware, decoder.errors == 0, decoder.decoded == converted, keyframes > 0 else {
            throw ProbeFailure.invalid("Hardware decode incomplete")
        }
        let result: [String: Any] = ["framesConvertedExactly": converted, "hardwareDecodedFrames": decoder.decoded,
            "hardwareDecoderConfirmed": decoder.hardware, "keyframes": keyframes, "decodeErrors": decoder.errors,
            "executionHardware": "Intel development Mac hardware decoder", "phoneUsed": false,
            "gameStreamSession": false, "gtaGameplay": false]
        print(String(data: try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys]), encoding: .utf8)!)
    }
}
