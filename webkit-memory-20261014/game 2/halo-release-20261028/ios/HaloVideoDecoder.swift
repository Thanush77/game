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

    private(set) var sampleBuffersSubmitted = 0
    private(set) var framesDecoded = 0
    private(set) var compressedFramesDropped = 0
    private(set) var hardwareDecoderVerified = false
    private(set) var lastError:OSStatus = noErr
    private var session:VTDecompressionSession?
    private var generation:UInt64=0,sequence:UInt64=0
    private var inFlight=Set<UInt64>()
    private var awaitingKey=true
    private var latestPixel:CVPixelBuffer?
    private var latestPTS=CMTime.zero
    private var lastOutputTicket:UInt64=0
    private var bootstrapped=false
    private(set) var decodeErrors = 0
    /// Requests an actual keyframe after loss, saturation or a decode failure.
    var onNeedsRefresh: (() -> Void)?

    init(codec: Codec, layer: AVSampleBufferDisplayLayer) {
        self.codec = codec
        self.layer = layer
        layer.videoGravity = .resizeAspect
    }

    /// Main-thread input. At most two decodes and one newest decoded surface.
    func submit(_ annexB:Data) {
        dispatchPrecondition(condition:.onQueue(.main))
        guard annexB.count<=Halo.maxFrameBytes else { discontinuity();return }
        let nals=Self.splitAnnexB(annexB)
        guard nals.count<=1024 else { discontinuity();return }
        var vcl=[Data](),picture=false,key=false
        for nal in nals {
            guard let first=nal.first else { continue }
            switch codec {
            case .h264:
                let type=first & 0x1f
                switch type {
                case 7:if sps != nal { sps=nal;formatDesc=nil;resetDecoder() }
                case 8:if pps != nal { pps=nal;formatDesc=nil;resetDecoder() }
                default:vcl.append(nal)
                }
                if (1...5).contains(type) { picture=true;if type==5 { key=true } }
            case .hevc:
                guard nal.count>=2 else { continue }
                let type=(first>>1)&0x3f
                switch type {
                case 32:if vps != nal { vps=nal;formatDesc=nil;resetDecoder() }
                case 33:if sps != nal { sps=nal;formatDesc=nil;resetDecoder() }
                case 34:if pps != nal { pps=nal;formatDesc=nil;resetDecoder() }
                default:vcl.append(nal)
                }
                if type<32 { picture=true;if (16...21).contains(type) { key=true } }
            }
        }
        guard picture,!vcl.isEmpty else { return }
        if awaitingKey && !key { onNeedsRefresh?();return }
        if formatDesc==nil { formatDesc=makeFormatDescription() }
        guard let fd=formatDesc else { discontinuity();return }
        guard inFlight.count<2 else { compressedFramesDropped+=1;discontinuity();return }
        if session==nil && !openDecoder(fd) { discontinuity();return }
        guard let session else { return }
        var avcc=Data();avcc.reserveCapacity(annexB.count+vcl.count*4)
        for nal in vcl {
            withUnsafeBytes(of:UInt32(nal.count).bigEndian) { avcc.append(contentsOf:$0) }
            avcc.append(nal)
        }
        guard let sample=makeSampleBuffer(avcc,fd) else { decodeErrors+=1;discontinuity();return }
        sequence &+= 1
        let ticket=sequence,epoch=generation
        inFlight.insert(ticket);awaitingKey=false
        let handler:VTDecompressionOutputHandler = { [weak self] status,_,image,pts,_ in
                DispatchQueue.main.async { self?.decoded(ticket,epoch,status,image,pts) }
            }
        let result=VTDecompressionSessionDecodeFrame(session,sampleBuffer:sample,
            flags:[._EnableAsynchronousDecompression],infoFlagsOut:nil,outputHandler:handler)
        if result != noErr {
            inFlight.remove(ticket);lastError=result;decodeErrors+=1;discontinuity()
        }
    }
    private func openDecoder(_ format:CMVideoFormatDescription)->Bool {
        var value:VTDecompressionSession?
        let spec=[kVTVideoDecoderSpecification_RequireHardwareAcceleratedVideoDecoder:true] as CFDictionary
        let attributes=[kCVPixelBufferPixelFormatTypeKey:kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange,
            kCVPixelBufferIOSurfacePropertiesKey:[:] as [String:Any]] as CFDictionary
        let opened=VTDecompressionSessionCreate(allocator:kCFAllocatorDefault,formatDescription:format,
            decoderSpecification:spec,imageBufferAttributes:attributes,outputCallback:nil,decompressionSessionOut:&value)
        guard opened==noErr,
            let value else { lastError=opened;decodeErrors+=1;return false }
        var used:Unmanaged<CFTypeRef>?
        let queried=withUnsafeMutablePointer(to:&used) {
            VTSessionCopyProperty(value,key:kVTDecompressionPropertyKey_UsingHardwareAcceleratedVideoDecoder,
                allocator:nil,valueOut:UnsafeMutableRawPointer($0))
        }
        let hardware=(used?.takeRetainedValue() as? NSNumber)?.boolValue==true
        guard queried==noErr,hardware else {
                VTDecompressionSessionInvalidate(value);lastError=queried==noErr ? -1:queried;decodeErrors+=1;return false
            }
        _=VTSessionSetProperty(value,key:kVTDecompressionPropertyKey_RealTime,value:kCFBooleanTrue)
        session=value;hardwareDecoderVerified=true;return true
    }
    private func decoded(_ ticket:UInt64,_ epoch:UInt64,_ status:OSStatus,_ pixel:CVPixelBuffer?,_ pts:CMTime) {
        guard epoch==generation,inFlight.remove(ticket) != nil else { return }
        guard status==noErr,let pixel else { lastError=status;decodeErrors+=1;discontinuity();return }
        framesDecoded+=1
        guard ticket>=lastOutputTicket else { return }
        lastOutputTicket=ticket;latestPTS=pts;latestPixel=pixel;drain()
    }
    /// Called by the display link as well as decode callbacks. No polling loop.
    func drain() {
        guard let pixel=latestPixel else { return }
        let ready:Bool
        if #available(iOS 17.0,macOS 14.0,*) { ready=layer.sampleBufferRenderer.isReadyForMoreMediaData }
        else { ready=layer.isReadyForMoreMediaData }
        guard ready || !bootstrapped else { return }
        var fd:CMVideoFormatDescription?
        guard CMVideoFormatDescriptionCreateForImageBuffer(allocator:kCFAllocatorDefault,imageBuffer:pixel,
            formatDescriptionOut:&fd)==noErr,let fd else { decodeErrors+=1;latestPixel=nil;return }
        var timing=CMSampleTimingInfo(duration:.invalid,presentationTimeStamp:latestPTS,decodeTimeStamp:.invalid)
        var sample:CMSampleBuffer?
        guard CMSampleBufferCreateReadyWithImageBuffer(allocator:kCFAllocatorDefault,imageBuffer:pixel,
            formatDescription:fd,sampleTiming:&timing,sampleBufferOut:&sample)==noErr,let sample else {
                decodeErrors+=1;latestPixel=nil;return
            }
        Self.immediate(sample)
        if #available(iOS 17.0,macOS 14.0,*) { layer.sampleBufferRenderer.enqueue(sample) }
        else { layer.enqueue(sample) }
        latestPixel=nil;bootstrapped=true;sampleBuffersSubmitted+=1
        if layer.status == .failed { decodeErrors+=1;resetDecoder();discontinuity() }
    }
    func discontinuity() { awaitingKey=true;onNeedsRefresh?() }
    private func resetDecoder() {
        generation &+= 1
        if let session { VTDecompressionSessionWaitForAsynchronousFrames(session);VTDecompressionSessionInvalidate(session) }
        session=nil;inFlight.removeAll();latestPixel=nil;awaitingKey=true;hardwareDecoderVerified=false
        layer.flush();bootstrapped=false
    }
    func stop() { onNeedsRefresh=nil;resetDecoder() }
    deinit { if let session { VTDecompressionSessionInvalidate(session) } }
    private static func immediate(_ sample:CMSampleBuffer) {
        if let array=CMSampleBufferGetSampleAttachmentsArray(sample,createIfNecessary:true) {
            let entry=unsafeBitCast(CFArrayGetValueAtIndex(array,0),to:CFMutableDictionary.self)
            CFDictionarySetValue(entry,Unmanaged.passUnretained(kCMSampleAttachmentKey_DisplayImmediately).toOpaque(),
                Unmanaged.passUnretained(kCFBooleanTrue).toOpaque())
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

    private func makeSampleBuffer(_ avcc:Data,_ fd:CMVideoFormatDescription)->CMSampleBuffer? {
        var block:CMBlockBuffer?
        guard CMBlockBufferCreateWithMemoryBlock(allocator:kCFAllocatorDefault,memoryBlock:nil,
            blockLength:avcc.count,blockAllocator:kCFAllocatorDefault,customBlockSource:nil,
            offsetToData:0,dataLength:avcc.count,flags:0,blockBufferOut:&block)==noErr,let block else { return nil }
        let status=avcc.withUnsafeBytes { raw in
            CMBlockBufferReplaceDataBytes(with:raw.baseAddress!,blockBuffer:block,offsetIntoDestination:0,dataLength:avcc.count)
        }
        guard status==noErr else { return nil }
        var sample:CMSampleBuffer?,size=avcc.count
        var timing=CMSampleTimingInfo(duration:.invalid,
            presentationTimeStamp:CMTime(value:Int64(sequence & 0x7fffffffffffffff),timescale:120),decodeTimeStamp:.invalid)
        guard CMSampleBufferCreateReady(allocator:kCFAllocatorDefault,dataBuffer:block,formatDescription:fd,
            sampleCount:1,sampleTimingEntryCount:1,sampleTimingArray:&timing,sampleSizeEntryCount:1,
            sampleSizeArray:&size,sampleBufferOut:&sample)==noErr else { return nil }
        return sample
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
