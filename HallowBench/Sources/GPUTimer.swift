// Measures GPU time of every command buffer from the GPU's own clock, grouped by kind.
import Foundation
import Metal

final class GPUTimer {
    enum Kind: String, CaseIterable { case real, upscale, paint }
    private let lock = NSLock()
    private var samples: [Kind: [Double]] = [:]
    private var spans: [(Double, Double)] = []           // GPU busy intervals (host seconds) in the current window
    private var windowStart = ProcessInfo.processInfo.systemUptime
    private(set) var lastShare = 0.0
    private(set) var last: [Kind: Double] = [:]

    func track(_ cb: MTLCommandBuffer, as kind: Kind) {
        cb.addCompletedHandler { [weak self] done in
            guard let self, done.status == .completed else { return }
            let ms = (done.gpuEndTime - done.gpuStartTime) * 1000
            self.lock.lock(); defer { self.lock.unlock() }
            self.samples[kind, default: []].append(ms)
            self.last[kind] = ms
            self.spans.append((done.gpuStartTime, done.gpuEndTime))
            let now = ProcessInfo.processInfo.systemUptime
            if now - self.windowStart >= 1.0 {
                self.lastShare = Self.union(self.spans, from: self.windowStart, to: now) / (now - self.windowStart)
                self.spans.removeAll(keepingCapacity: true); self.windowStart = now
            }
        }
    }

    /// Time the GPU was busy with at least one of our command buffers inside [from, to]. Command buffers overlap on the
    /// GPU (real frame, upscale and painted frames run side by side), so adding their durations overcounts.
    static func union(_ spans: [(Double, Double)], from: Double, to: Double) -> Double {
        var total = 0.0, curS = from, curE = from
        for (s0, e0) in spans.sorted(by: { $0.0 < $1.0 }) {
            let s = max(s0, from), e = min(e0, to)
            if e <= s { continue }
            if s > curE { total += max(0, curE - curS); curS = s; curE = e } else { curE = max(curE, e) }
        }
        return total + max(0, curE - curS)
    }

    /// Median of the samples since the last reset (0 if none).
    func median(_ kind: Kind) -> Double {
        lock.lock(); defer { lock.unlock() }
        guard let s = samples[kind], !s.isEmpty else { return 0 }
        let sorted = s.sorted()
        return sorted[sorted.count / 2]
    }

    func count(_ kind: Kind) -> Int { lock.lock(); defer { lock.unlock() }; return samples[kind]?.count ?? 0 }

    func lastMs(_ kind: Kind) -> Double { lock.lock(); defer { lock.unlock() }; return last[kind] ?? 0 }

    func reset() { lock.lock(); samples = [:]; lock.unlock() }
}
