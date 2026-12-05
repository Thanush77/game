//  HaloVideoDecoder.swift
//  Hardware decode + display with the lowest latency iOS allows.
//
//  THE THREE THINGS THAT USUALLY GO WRONG HERE:
//
//  1. Annex-B vs AVCC. ffmpeg/x264 emit NAL units separated by start codes
//     (00 00 01 / 00 00 00 01). VideoToolbox wants AVCC: each NAL prefixed by
//     its 4-byte big-endian length, with no start codes. Feeding Annex-B
//     straight in fails with kVTVideoDecoderMalfunctionErr (-12911).
//
//  2. Parameter sets. SPS/PPS (H.264) or VPS/SPS/PPS (HEVC) are not pictures —
//     they build the CMVideoFormatDescription. They must be pulled out and fed
//     to CMVideoFormatDescriptionCreateFromH264ParameterSets, not enqueued.
//
//  3. Display timing. AVSampleBufferDisplayLayer queues to a timebase by
//     default, which adds latency you cannot see in a profiler. Setting
//     kCMSampleAttachmentKey_DisplayImmediately on every sample makes it
//     present on the next vsync instead.

import Foundation
import AVFoundation
import CoreMedia
import VideoToolbox

final class HaloVideoDecoder {
    enum Codec { case h264, hevc }

    private let codec: Codec
    private let layer: AVSampleBufferDisplayLayer
    private var formatDesc: CMVideoFormatDescription?
    private var sps: Data?, pps: Data?, vps: Data?

    private(set) var framesDisplayed = 0
    private(set) var decodeErrors = 0
    /// Set by the caller when a frame is dropped; triggers an intra-refresh request.
    var onNeedsRefresh: (() -> Void)?

    init(codec: Codec, layer: AVSampleBufferDisplayLayer) {
        self.codec = codec
        self.layer = layer
        layer.videoGravity = .resizeAspect
        if #available(iOS 17.0, *) {
            layer.sampleBufferRenderer.requestMediaDataWhenReady(on: .main) {}
        }
    }

    /// Feed one complete, reassembled access unit (Annex-B byte stream).
    func submit(_ annexB: Data) {
        let nals = Self.splitAnnexB(annexB)
        var vcl: [Data] = []

        for nal in nals {
            guard let first = nal.first else { continue }
            switch codec {
            case .h264:
                switch first & 0x1F {
                case 7:  sps = nal; formatDesc = nil
                case 8:  pps = nal; formatDesc = nil
                default: vcl.append(nal)
                }
            case .hevc:
                switch (first >> 1) & 0x3F {
                case 32: vps = nal; formatDesc = nil
                case 33: sps = nal; formatDesc = nil
                case 34: pps = nal; formatDesc = nil
                default: vcl.append(nal)
                }
            }
        }

        if formatDesc == nil { formatDesc = makeFormatDescription() }
        guard let fd = formatDesc, !vcl.isEmpty else { return }

        // Annex-B -> AVCC
        var avcc = Data()
        avcc.reserveCapacity(annexB.count + 4 * vcl.count)
        for nal in vcl {
            withUnsafeBytes(of: UInt32(nal.count).bigEndian) { avcc.append(contentsOf: $0) }
            avcc.append(nal)
        }

        guard let sample = makeSampleBuffer(avcc, fd) else { decodeErrors += 1; return }
        if #available(iOS 17.0, *) {
            layer.sampleBufferRenderer.enqueue(sample)
        } else {
            layer.enqueue(sample)
        }
        framesDisplayed += 1

        if layer.status == .failed {
            layer.flush()
            formatDesc = nil
            onNeedsRefresh?()
        }
    }

    private func makeFormatDescription() -> CMVideoFormatDescription? {
        var fd: CMVideoFormatDescription?
        switch codec {
        case .h264:
            guard let s = sps, let p = pps else { return nil }
            return s.withUnsafeBytes { sb in p.withUnsafeBytes { pb -> CMVideoFormatDescription? in
                let ptrs = [sb.baseAddress!.assumingMemoryBound(to: UInt8.self),
                            pb.baseAddress!.assumingMemoryBound(to: UInt8.self)]
                let sizes = [s.count, p.count]
                let st = ptrs.withUnsafeBufferPointer { pp in
                    sizes.withUnsafeBufferPointer { ss in
                        CMVideoFormatDescriptionCreateFromH264ParameterSets(
                            allocator: kCFAllocatorDefault, parameterSetCount: 2,
                            parameterSetPointers: pp.baseAddress!,
                            parameterSetSizes: ss.baseAddress!,
                            nalUnitHeaderLength: 4, formatDescriptionOut: &fd)
                    }
                }
                return st == noErr ? fd : nil
            }}
        case .hevc:
            guard let v = vps, let s = sps, let p = pps else { return nil }
            return v.withUnsafeBytes { vb in s.withUnsafeBytes { sb in p.withUnsafeBytes { pb -> CMVideoFormatDescription? in
                let ptrs = [vb.baseAddress!.assumingMemoryBound(to: UInt8.self),
                            sb.baseAddress!.assumingMemoryBound(to: UInt8.self),
                            pb.baseAddress!.assumingMemoryBound(to: UInt8.self)]
                let sizes = [v.count, s.count, p.count]
                let st = ptrs.withUnsafeBufferPointer { pp in
                    sizes.withUnsafeBufferPointer { ss in
                        CMVideoFormatDescriptionCreateFromHEVCParameterSets(
                            allocator: kCFAllocatorDefault, parameterSetCount: 3,
                            parameterSetPointers: pp.baseAddress!,
                            parameterSetSizes: ss.baseAddress!,
                            nalUnitHeaderLength: 4, extensions: nil,
                            formatDescriptionOut: &fd)
                    }
                }
                return st == noErr ? fd : nil
            }}}
        }
    }

    private func makeSampleBuffer(_ avcc: Data,
                                  _ fd: CMVideoFormatDescription) -> CMSampleBuffer? {
        var block: CMBlockBuffer?
        var bytes = [UInt8](avcc)
        guard CMBlockBufferCreateWithMemoryBlock(
                allocator: kCFAllocatorDefault, memoryBlock: nil,
                blockLength: bytes.count, blockAllocator: kCFAllocatorDefault,
                customBlockSource: nil, offsetToData: 0, dataLength: bytes.count,
                flags: 0, blockBufferOut: &block) == noErr, let bb = block,
              CMBlockBufferReplaceDataBytes(with: &bytes, blockBuffer: bb,
                offsetIntoDestination: 0, dataLength: bytes.count) == noErr
        else { return nil }

        var sample: CMSampleBuffer?
        var size = bytes.count
        guard CMSampleBufferCreateReady(
                allocator: kCFAllocatorDefault, dataBuffer: bb, formatDescription: fd,
                sampleCount: 1, sampleTimingEntryCount: 0, sampleTimingArray: nil,
                sampleSizeEntryCount: 1, sampleSizeArray: &size,
                sampleBufferOut: &sample) == noErr, let sb = sample
        else { return nil }

        // Present on the next vsync instead of queueing against a timebase.
        if let attach = CMSampleBufferGetSampleAttachmentsArray(sb, createIfNecessary: true) {
            let d = unsafeBitCast(CFArrayGetValueAtIndex(attach, 0), to: CFMutableDictionary.self)
            CFDictionarySetValue(d,
                Unmanaged.passUnretained(kCMSampleAttachmentKey_DisplayImmediately).toOpaque(),
                Unmanaged.passUnretained(kCFBooleanTrue).toOpaque())
        }
        return sb
    }

    /// Split an Annex-B byte stream into NAL units (start codes removed).
    static func splitAnnexB(_ d: Data) -> [Data] {
        var out: [Data] = []
        let b = [UInt8](d)
        var starts: [(Int, Int)] = []        // (offset of start code, its length)
        var i = 0
        while i + 2 < b.count {
            if b[i] == 0 && b[i+1] == 0 {
                if b[i+2] == 1 { starts.append((i, 3)); i += 3; continue }
                if i + 3 < b.count && b[i+2] == 0 && b[i+3] == 1 {
                    starts.append((i, 4)); i += 4; continue
                }
            }
            i += 1
        }
        for (k, (off, len)) in starts.enumerated() {
            let begin = off + len
            let end = k + 1 < starts.count ? starts[k+1].0 : b.count
            if end > begin { out.append(Data(b[begin..<end])) }
        }
        return out
    }
}
