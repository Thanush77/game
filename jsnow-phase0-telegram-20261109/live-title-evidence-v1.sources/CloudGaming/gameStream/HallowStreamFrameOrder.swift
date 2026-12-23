// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// Metadata only. The player holds its lock around every call; this owns no
/// surfaces, timers, game data or disk log. Encoded frames are not game frames.
struct HallowStreamFrameOrder {
    struct Frame: Equatable {
        let token: UInt
        let epoch: UInt64
        let number: UInt32
        let presentationTimeUs: UInt64
    }
    enum Completion: Equatable {
        case ready(Frame), discarded, failed, ignored
    }
    let capacity: Int
    private var nextToken: UInt = 1, epoch: UInt64 = 1
    private var pending: [UInt: Frame] = [:]
    private var newest: Frame?, ready: Frame?, lastEnqueued: Frame?
    private var stopped = false
    private(set) var submitted = 0, decoded = 0, enqueued = 0, failed = 0
    private(set) var stale = 0, replaced = 0, invalidated = 0, displayRejected = 0
    private(set) var unknownCompletions = 0, peakPending = 0

    init(capacity: Int = 2) {
        precondition((1...8).contains(capacity))
        self.capacity = capacity
    }
    var pendingCount: Int { pending.count }
    var canSubmit: Bool { !stopped && pending.count < capacity && nextToken < UInt(Int.max) }
    var discarded: Int { stale + replaced + invalidated + displayRejected }

    mutating func submit(number: UInt32, presentationTimeUs: UInt64) -> Frame? {
        guard canSubmit else { return nil }
        let frame = Frame(token: nextToken, epoch: epoch, number: number, presentationTimeUs: presentationTimeUs)
        nextToken += 1; pending[frame.token] = frame; submitted += 1
        peakPending = max(peakPending, pending.count)
        return frame
    }

    mutating func complete(token: UInt, succeeded: Bool) -> Completion {
        // An immediate return error and a callback must never retire a slot
        // twice. Tokens are never reused, including across decoder replacement.
        guard let frame = pending.removeValue(forKey: token) else {
            unknownCompletions += 1; return .ignored
        }
        if succeeded { decoded += 1 }
        guard !stopped, frame.epoch == epoch else { invalidated += 1; return .discarded }
        guard succeeded else {
            failed += 1; invalidate(); return .failed
        }
        if let newest {
            // Capture PTS defines picture order, including streams whose decode
            // order differs. Submission ordinal breaks zero/equal timestamp ties
            // and does not depend on the host's wrapping UInt32 frame number.
            let duplicate = frame.number == newest.number && frame.presentationTimeUs == newest.presentationTimeUs
            if !Self.isNewer(frame, than: newest) || duplicate {
                stale += 1; return .discarded
            }
        }
        if ready != nil { replaced += 1 }
        ready = frame; newest = frame
        return .ready(frame)
    }

    mutating func takeReady() -> Frame? {
        defer { ready = nil }
        return ready
    }

    /// Called under the same player lock immediately before renderer enqueue.
    /// A stop/decoder failure during sample creation must cancel that enqueue.
    mutating func willEnqueue(_ frame: Frame) -> Bool {
        let advances = lastEnqueued.map { $0.epoch != epoch || Self.isNewer(frame, than: $0) } ?? true
        guard !stopped, frame.epoch == epoch, advances else {
            displayRejected += 1; return false
        }
        lastEnqueued = frame; enqueued += 1; return true
    }

    mutating func rejectDisplay() { displayRejected += 1 }

    mutating func invalidate() {
        // Pending callbacks keep their slots until retirement; old epochs can
        // drain without publishing or affecting the new decoder's recovery.
        precondition(epoch < UInt64.max)
        epoch += 1; newest = nil
        if ready != nil { invalidated += 1 }
        ready = nil
    }

    mutating func stop() { stopped = true; invalidate() }

    private static func isNewer(_ frame: Frame, than other: Frame) -> Bool {
        frame.presentationTimeUs > other.presentationTimeUs ||
            (frame.presentationTimeUs == other.presentationTimeUs && frame.token > other.token)
    }

    var report: [String: Any] {
        ["submittedAccessUnits": submitted, "successfulDecodeCallbacks": decoded,
         "rendererEnqueues": enqueued, "decodeFailures": failed,
         "staleOrDuplicateOutputsDiscarded": stale, "replacedBeforeEnqueue": replaced,
         "invalidatedOutputsDiscarded": invalidated, "displayRejected": displayRejected,
         "unknownOrDuplicateCompletions": unknownCompletions,
         "pendingDecodes": pending.count, "peakPendingDecodes": peakPending,
         "pendingDecodeLimit": capacity, "surfaceQueueLimit": 1,
         "lastEnqueuedHostFrameNumber": lastEnqueued.map { $0.number as Any } ?? NSNull(),
         "lastEnqueuedHostPTSUs": lastEnqueued.map { $0.presentationTimeUs as Any } ?? NSNull(),
         "displayedFramesMeasured": false, "distinctGameFramesMeasured": false,
         "hostClientClockSynchronized": false,
         "scope": "local decode ordering and renderer submission; not presentation, network loss, game FPS or motion-to-photon"]
    }
}
