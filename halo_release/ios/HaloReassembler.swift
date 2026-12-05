//  HaloReassembler.swift
//  Rebuilds frames from fragments and *abandons* frames that can no longer
//  arrive in time. Waiting for a late frame would add a permanent frame of
//  latency to every frame after it — the wrong trade for an interactive game.

import Foundation

final class HaloReassembler {
    struct Completed {
        let frameID: UInt32
        let data: Data
        let captureNs: UInt64
        let isKey: Bool
    }

    private var parts: [UInt32: [UInt16: Data]] = [:]
    private var meta: [UInt32: (count: UInt16, captureNs: UInt64, isKey: Bool)] = [:]
    private var newestDone: Int64 = -1
    private let lookahead: UInt32

    private(set) var framesOK = 0
    private(set) var framesLost = 0
    private(set) var fragmentsLate = 0

    init(lookahead: UInt32 = 2) { self.lookahead = lookahead }

    func add(_ datagram: Data) -> Completed? {
        guard let h = VideoHeader(datagram) else { return nil }
        if Int64(h.frameID) <= newestDone { fragmentsLate += 1; return nil }

        let payload = datagram.subdata(in: datagram.startIndex + Halo.videoHeaderSize ..< datagram.endIndex)
        parts[h.frameID, default: [:]][h.fragIdx] = payload
        meta[h.frameID] = (h.fragCount, h.captureNs, h.isKey)

        guard let got = parts[h.frameID], got.count == Int(h.fragCount) else { return nil }

        var data = Data()
        data.reserveCapacity(Int(h.fragCount) * Halo.mtuPayload)
        for i in 0..<h.fragCount {
            guard let c = got[i] else { return nil }
            data.append(c)
        }
        parts.removeValue(forKey: h.frameID)
        let m = meta.removeValue(forKey: h.frameID)!
        newestDone = Int64(h.frameID)
        framesOK += 1
        evict()
        return Completed(frameID: h.frameID, data: data,
                         captureNs: m.captureNs, isKey: m.isKey)
    }

    private func evict() {
        let cutoff = newestDone - Int64(lookahead)
        for fid in parts.keys where Int64(fid) < cutoff {
            parts.removeValue(forKey: fid)
            meta.removeValue(forKey: fid)
            framesLost += 1
        }
    }
}
