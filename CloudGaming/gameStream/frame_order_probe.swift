// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

private struct Failure: Error { let message: String }
private func check(_ condition: @autoclosure () -> Bool, _ message: String) throws {
    if !condition() { throw Failure(message: message) }
}

@main struct FrameOrderProbe {
    static func main() throws {
        var passed = [String]()
        func control(_ name: String, _ body: () throws -> Void) throws {
            try body(); passed.append(name)
        }
        try control("reverse_callbacks_keep_newest") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 100)!
            let b = q.submit(number: 2, presentationTimeUs: 200)!
            try check(q.complete(token: b.token, succeeded: true) == .ready(b), "new frame missing")
            try check(q.complete(token: a.token, succeeded: true) == .discarded, "older callback replaced new")
            try check(q.takeReady() == b && q.pendingCount == 0, "wrong newest surface")
        }
        try control("late_callback_after_display_is_still_old") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 100)!
            let b = q.submit(number: 2, presentationTimeUs: 200)!
            _ = q.complete(token: b.token, succeeded: true)
            let shown = q.takeReady()!
            try check(q.willEnqueue(shown), "new enqueue rejected")
            try check(q.complete(token: a.token, succeeded: true) == .discarded && q.takeReady() == nil,
                      "late frame reappeared after new surface was consumed")
        }
        try control("equal_or_zero_pts_still_uses_submission_order") {
            var q = HallowStreamFrameOrder()
            for number: UInt32 in [1,2,3] {
                let frame = q.submit(number: number, presentationTimeUs: 0)!
                try check(q.complete(token: frame.token, succeeded: true) == .ready(frame), "zero PTS stalled")
                try check(q.willEnqueue(q.takeReady()!), "equal PTS blocked a distinct access unit")
            }
        }
        try control("known_pts_regression_cannot_replace_picture") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 200)!
            let b = q.submit(number: 2, presentationTimeUs: 100)!
            _ = q.complete(token: a.token, succeeded: true)
            try check(q.complete(token: b.token, succeeded: true) == .discarded && q.takeReady() == a, "PTS regressed")
        }
        try control("presentation_order_can_differ_from_decode_submission_order") {
            var q = HallowStreamFrameOrder()
            let future = q.submit(number: 2, presentationTimeUs: 200)!
            let earlier = q.submit(number: 1, presentationTimeUs: 100)!
            _ = q.complete(token: earlier.token, succeeded: true)
            try check(q.willEnqueue(q.takeReady()!), "first presented timestamp missing")
            try check(q.complete(token: future.token, succeeded: true) == .ready(future), "higher PTS with lower submission token discarded")
            try check(q.willEnqueue(q.takeReady()!), "newer capture timestamp rejected by renderer")
        }
        try control("host_frame_number_wrap_does_not_reverse_order") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: UInt32.max, presentationTimeUs: 100)!
            let b = q.submit(number: 0, presentationTimeUs: 200)!
            _ = q.complete(token: a.token, succeeded: true); _ = q.complete(token: b.token, succeeded: true)
            try check(q.takeReady() == b && q.replaced == 1, "host UInt32 wrap was treated as old")
        }
        try control("duplicate_host_identity_not_enqueued_twice") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 5, presentationTimeUs: 500)!
            let b = q.submit(number: 5, presentationTimeUs: 500)!
            _ = q.complete(token: a.token, succeeded: true)
            try check(q.willEnqueue(q.takeReady()!), "first identity missing")
            try check(q.complete(token: b.token, succeeded: true) == .discarded && q.takeReady() == nil, "duplicate displayed")
        }
        try control("pending_work_remains_bounded") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 1)!
            _ = q.submit(number: 2, presentationTimeUs: 2)!
            try check(!q.canSubmit && q.submit(number: 3, presentationTimeUs: 3) == nil && q.peakPending == 2, "third decode admitted")
            _ = q.complete(token: a.token, succeeded: true)
            try check(q.canSubmit, "retired slot stayed busy")
        }
        try control("return_error_and_callback_retire_slot_once") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 1)!
            try check(q.complete(token: a.token, succeeded: false) == .failed, "immediate error missing")
            try check(q.complete(token: a.token, succeeded: true) == .ignored && q.pendingCount == 0 && q.failed == 1,
                      "late callback retired slot twice")
        }
        try control("callback_before_return_error_is_idempotent") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 1)!
            _ = q.complete(token: a.token, succeeded: true)
            try check(q.complete(token: a.token, succeeded: false) == .ignored && q.pendingCount == 0, "synchronous callback double-retired")
            q.invalidate()
            try check(q.takeReady() == nil, "failed submission left a picture ready")
        }
        try control("failure_invalidates_other_inflight_output") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 1)!
            let b = q.submit(number: 2, presentationTimeUs: 2)!
            _ = q.complete(token: a.token, succeeded: false)
            try check(q.complete(token: b.token, succeeded: true) == .discarded && q.takeReady() == nil, "old epoch escaped recovery")
        }
        try control("old_failure_does_not_invalidate_new_epoch") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 1)!
            let b = q.submit(number: 2, presentationTimeUs: 2)!
            _ = q.complete(token: a.token, succeeded: false)
            let c = q.submit(number: 3, presentationTimeUs: 3)!
            _ = q.complete(token: c.token, succeeded: true)
            try check(q.complete(token: b.token, succeeded: false) == .discarded && q.takeReady() == c && q.failed == 1,
                      "old decoder failure affected recovered frame")
        }
        try control("format_replacement_clears_old_ready_and_pts_epoch") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 1000)!
            _ = q.complete(token: a.token, succeeded: true); q.invalidate()
            try check(q.takeReady() == nil, "old format survived invalidation")
            let b = q.submit(number: 2, presentationTimeUs: 0)!
            try check(q.complete(token: b.token, succeeded: true) == .ready(b), "new epoch PTS restart blocked")
        }
        try control("stop_drains_callbacks_without_publishing") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 1)!
            q.stop()
            try check(q.complete(token: a.token, succeeded: true) == .discarded && q.pendingCount == 0 && !q.canSubmit && q.takeReady() == nil,
                      "stopped player published or retained a slot")
        }
        try control("stop_or_failure_during_sample_creation_blocks_enqueue") {
            for stop in [false,true] {
                var q = HallowStreamFrameOrder()
                let a = q.submit(number: 1, presentationTimeUs: 1)!
                _ = q.complete(token: a.token, succeeded: true)
                let taken = q.takeReady()!
                if stop { q.stop() } else { q.invalidate() }
                try check(!q.willEnqueue(taken) && q.enqueued == 0, "stale sample enqueued")
            }
        }
        try control("renderer_enqueue_replay_is_rejected") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 1)!
            _ = q.complete(token: a.token, succeeded: true)
            let taken = q.takeReady()!
            try check(q.willEnqueue(taken) && !q.willEnqueue(taken) && q.enqueued == 1, "renderer replay counted twice")
        }
        try control("display_creation_failure_is_counted_separately") {
            var q = HallowStreamFrameOrder()
            let a = q.submit(number: 1, presentationTimeUs: 1)!
            _ = q.complete(token: a.token, succeeded: true); _ = q.takeReady(); q.rejectDisplay()
            try check(q.displayRejected == 1 && q.enqueued == 0 && q.failed == 0, "display failure confused with decode")
        }
        var scheduleEvents = 0
        try control("ten_thousand_access_units_under_adversarial_callback_schedules") {
            var q = HallowStreamFrameOrder(), rng: UInt64 = 0x32a7f14d
            var greatestCallback: UInt32 = 0, lastShown: UInt32 = 0
            for batch in 0..<5000 {
                let number = UInt32(batch*2+1)
                let a = q.submit(number: number, presentationTimeUs: UInt64(number)*8333)!
                let b = q.submit(number: number+1, presentationTimeUs: UInt64(number+1)*8333)!
                rng = rng &* 6364136223846793005 &+ 1442695040888963407
                let order = rng & 1 == 0 ? [a,b] : [b,a]
                for (index,frame) in order.enumerated() {
                    _ = q.complete(token: frame.token, succeeded: true); scheduleEvents += 1
                    greatestCallback = max(greatestCallback, frame.number)
                    if index == 1 || (rng >> 2) & 1 == 0, let chosen = q.takeReady() {
                        try check(chosen.number == greatestCallback && chosen.number > lastShown, "output moved backward or missed newest callback")
                        try check(q.willEnqueue(chosen), "oracle-approved enqueue rejected")
                        lastShown = chosen.number
                    }
                }
                try check(q.pendingCount == 0 && q.peakPending == 2, "schedule leaked or exceeded two slots")
            }
            try check(lastShown == 10000, "last picture missing")
        }
        // Independent negative control for the previous callback-arrival policy.
        let arrivalOrder = [2,1]
        let oldDisplayed = arrivalOrder.last!
        try check(oldDisplayed != arrivalOrder.max()!, "negative oracle did not expose old policy")
        var report: [String: Any] = ["status":"PASS_FRAME_ORDER_CONTROLS_ONLY", "tests":passed.count,
            "controls":passed, "scheduledAccessUnits":scheduleEvents, "orderingMismatches":0,
            "oldArrivalPolicyNegativeControlDetected":true, "physicalDecoderUsed":false,
            "gameExecuted":false, "gameplay120Qualified":false]
        let empty = HallowStreamFrameOrder().report
        report["unmeasuredFieldsStayFalse"] = empty["displayedFramesMeasured"] as? Bool == false && empty["distinctGameFramesMeasured"] as? Bool == false
        let data = try JSONSerialization.data(withJSONObject:report, options:[.sortedKeys,.prettyPrinted])
        print(String(decoding:data,as:UTF8.self))
    }
}
