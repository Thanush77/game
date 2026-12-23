//  HaloProtocol.swift
//  Wire format — must stay byte-identical to halo_stream/protocol.py.
//  All multi-byte fields are network byte order (big-endian).

import Foundation

enum Halo {
    static let magic: UInt8 = 0xA1
    static let tVideo: UInt8 = 0, tInput: UInt8 = 1, tCtrl: UInt8 = 2, tFEC: UInt8 = 3
    static let fLast: UInt8 = 1 << 0, fKey: UInt8 = 1 << 1
    static let cHello: UInt8 = 0, cIntraReq: UInt8 = 1, cStats: UInt8 = 2, cBye: UInt8 = 3
    static let videoHeaderSize = 20
    static let fecHeaderSize = 24
    static let fecGroup = 7
    static let mtuPayload = 1180
    static let maxDatagramSize = fecHeaderSize + mtuPayload // 1204, not 1200
    static let maxFrameBytes = 4 * 1024 * 1024
    static let maxFragments = (maxFrameBytes + mtuPayload - 1) / mtuPayload
    static let maxPendingFrames = 8
}

struct FECHeader {
    let flags:UInt8, frameID:UInt32, groupIdx:UInt16, groupSize:UInt16, captureNs:UInt64, frameLen:UInt32
    init?(_ d:Data) {
        guard d.count>=Halo.fecHeaderSize,d[d.startIndex]==Halo.magic,d[d.startIndex+1]==Halo.tFEC else { return nil }
        func be<T:FixedWidthInteger>(_ offset:Int,_ type:T.Type)->T {
            var value:T=0
            for i in 0..<MemoryLayout<T>.size { value=(value<<8)|T(d[d.startIndex+offset+i]) }
            return value
        }
        flags=d[d.startIndex+2];frameID=be(4,UInt32.self);groupIdx=be(8,UInt16.self)
        groupSize=be(10,UInt16.self);captureNs=be(12,UInt64.self);frameLen=be(20,UInt32.self)
    }
}

/// magic | type | flags | rsv | frameID(4) | fragIdx(2) | fragCount(2) | captureNs(8)
struct VideoHeader {
    let flags: UInt8
    let frameID: UInt32
    let fragIdx: UInt16
    let fragCount: UInt16
    let captureNs: UInt64

    var isLast: Bool { flags & Halo.fLast != 0 }
    var isKey: Bool  { flags & Halo.fKey  != 0 }

    init?(_ d: Data) {
        guard d.count >= Halo.videoHeaderSize,
              d[d.startIndex] == Halo.magic,
              d[d.startIndex + 1] == Halo.tVideo else { return nil }
        func be<T: FixedWidthInteger>(_ off: Int, _ : T.Type) -> T {
            var v: T = 0
            let s = d.startIndex + off
            for i in 0..<MemoryLayout<T>.size { v = (v << 8) | T(d[s + i]) }
            return v
        }
        flags     = d[d.startIndex + 2]
        frameID   = be(4,  UInt32.self)
        fragIdx   = be(8,  UInt16.self)
        fragCount = be(10, UInt16.self)
        captureNs = be(12, UInt64.self)
    }
}

/// Fixed-size input *state*, not an event log: a lost packet is superseded by
/// the next one 4 ms later, so input is never retransmitted.
struct InputState {
    var buttons: UInt32 = 0
    var lx: Int16 = 0, ly: Int16 = 0
    var rx: Int16 = 0, ry: Int16 = 0

    func encode(seq: UInt32, clientNs: UInt64) -> Data {
        var d = Data(capacity: 28)
        d.append(contentsOf: [Halo.magic, Halo.tInput, 0, 0])
        func put<T: FixedWidthInteger>(_ v: T) {
            withUnsafeBytes(of: v.bigEndian) { d.append(contentsOf: $0) }
        }
        put(seq); put(clientNs); put(buttons)
        put(lx); put(ly); put(rx); put(ry)
        return d
    }
}

func haloControl(_ subtype: UInt8, payload: Data = Data()) -> Data {
    var d = Data([Halo.magic, Halo.tCtrl, subtype, 0])
    d.append(payload)
    return d
}

func haloPacketType(_ d: Data) -> UInt8? {
    guard d.count >= 4, d[d.startIndex] == Halo.magic else { return nil }
    return d[d.startIndex + 1]
}
