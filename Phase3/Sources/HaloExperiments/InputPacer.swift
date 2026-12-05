// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// Coalesces identical held controls; a bounded heartbeat refreshes the host lease.
/// This saves packets/serialization, not proof of lower phone energy or fewer timers.
public struct HaloInputPacer: Sendable {
    public let heartbeatSeconds: Double
    public private(set) var emitted = 0, suppressed = 0
    private var last: (Int, Int)?
    private var sentAt: Double?
    public init(heartbeatSeconds: Double = 0.5) {
        self.heartbeatSeconds = heartbeatSeconds.isFinite ? min(1, max(0.05, heartbeatSeconds)) : 0.5
    }
    public mutating func shouldSend(x: Int, y: Int, now: Double) -> Bool {
        guard now.isFinite, now >= 0, sentAt.map({ now >= $0 }) ?? true else { return false }
        let axes = (min(1000,max(-1000,x)), min(1000,max(-1000,y)))
        if last?.0 != axes.0 || last?.1 != axes.1 || sentAt.map({ now - $0 >= heartbeatSeconds - 1e-9 }) ?? true {
            last = axes; sentAt = now; emitted += 1; return true
        }
        suppressed += 1; return false
    }
    public mutating func reset() { last = nil; sentAt = nil }
}
