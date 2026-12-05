// SPDX-License-Identifier: GPL-3.0-or-later
// Owned control fixtures. No original game, phone or performance qualification.
import Foundation
import RuntimeCore

private enum WorkerCheckError: Error { case failed(String), unavailable }
private func expect(_ value: Bool, _ label: String) throws {
    if !value { throw WorkerCheckError.failed(label) }
}
private func rejection(_ body: () throws -> Void) throws {
    do { try body() } catch is WorldFailure { return }
    throw WorkerCheckError.failed("expected rejection")
}
private final class Clock {
    private let lock = NSLock()
    private var now = 0.0, cpu = 0.0
    func set(_ time: Double, _ used: Double = 0) { lock.lock(); now = time; cpu = used; lock.unlock() }
    func sample() throws -> WorldCPUSample {
        lock.lock(); defer { lock.unlock() }
        return WorldCPUSample(uptimeSeconds: now, processCPUSeconds: cpu, logicalCPUCount: 6)
    }
}
private func engine(fails: Bool = false) throws -> SharedWorld {
    let module = WorldModule(identifier: "input", reads: ["count"], writes: ["count", "buttons"], after: []) { state, input in
        if fails { throw WorldFailure.invalid("owned-module-failure") }
        return WorldProposal(writes: ["count": .integer(try state.integer("count") + 1),
            "buttons": input.controls["pad/buttons"] ?? .integer(0)],
            effects: [WorldEffect(kind: "input", payload: Data([1]))])
    }
    return try SharedWorld(schema: ["count": "i64", "buttons": "i64"],
        initial: ["count": .integer(0), "buttons": .integer(0)], modules: [module],
        programHash: String(repeating: "c", count: 64))
}
private func committed(_ result: WorldPumpResult) throws -> WorldReceipt {
    guard case let .committed(receipt) = result else { throw WorkerCheckError.failed("expected commit: \(result)") }
    return receipt
}

@main struct WorldInputWorkerChecks {
    @MainActor static func main() async throws {
        var checks: [String] = []
        func test(_ label: String, _ body: () throws -> Void) throws { try body(); checks.append(label) }

        try test("warmup-retains-head-and-sequence") {
            let clock = Clock(), world = try engine()
            let worker = try WorldInputWorker(world: world, sample: clock.sample)
            try worker.offer(["pad/buttons": .integer(1)])
            try expect(worker.pump() == .deferred("cpu-warming-up") && world.currentSequence() == 0, "warmup")
            clock.set(1.1)
            let result = try committed(worker.pump())
            try expect(result.sequence == 1 && result.budgetChecked && worker.pendingCount == 1, "head retained until ack")
        }
        try test("over-budget-defers-without-dropping-release") {
            let clock = Clock(), world = try engine(), worker = try WorldInputWorker(world: world, sample: clock.sample)
            try worker.offer(["pad/buttons": .integer(0)]); _ = worker.pump()
            clock.set(1.1, 1)
            try expect(worker.pump() == .deferred("cpu-over-budget") && worker.pendingCount == 1, "denied")
            clock.set(2.1, 1)
            _ = try committed(worker.pump())
            try expect(world.currentSequence() == 1, "same input eventually commits")
        }
        try test("unavailable-accounting-blocks-work") {
            let world = try engine(), worker = try WorldInputWorker(world: world, sample: { throw WorkerCheckError.unavailable })
            try worker.offer([:])
            try expect(worker.pump() == .deferred("cpu-unavailable") && world.currentSequence() == 0 && worker.pendingCount == 1,
                       "fail closed")
        }
        try test("full-inbox-rejects-without-consuming-sequence") {
            let clock = Clock(), world = try engine(), worker = try WorldInputWorker(world: world, capacity: 1, sample: clock.sample)
            try worker.offer([:]); try rejection { try worker.offer([:]) }; _ = worker.pump(); clock.set(1.1)
            let receipt = try committed(worker.pump())
            try worker.acknowledge(sequence: receipt.sequence, afterHash: receipt.afterHash)
            try expect(try worker.offer([:]) == 2, "rejected input did not consume sequence")
        }
        try test("outbox-bounds-commit-and-checks-acknowledgement") {
            let clock = Clock(), world = try engine(), worker = try WorldInputWorker(world: world, sample: clock.sample)
            try worker.offer([:]); try worker.offer([:]); _ = worker.pump(); clock.set(1.1)
            let receipt = try committed(worker.pump())
            try expect(worker.pump() == .waitingForAcknowledgement && world.currentSequence() == 1, "one outbox")
            try rejection { try worker.acknowledge(sequence: receipt.sequence, afterHash: "wrong") }
            try expect(worker.pendingCount == 2 && worker.unacknowledgedReceipt() == receipt, "bad ack preserved")
            try worker.acknowledge(sequence: receipt.sequence, afterHash: receipt.afterHash)
            try expect(try committed(worker.pump()).sequence == 2, "second input follows ack")
        }
        try test("press-release-remain-distinct-in-order") {
            let clock = Clock(), world = try engine(), worker = try WorldInputWorker(world: world, sample: clock.sample)
            try worker.offer(["pad/buttons": .integer(1)]); try worker.offer(["pad/buttons": .integer(0)])
            _ = worker.pump(); clock.set(1.1)
            let first = try committed(worker.pump())
            try expect(world.currentValues()["buttons"] == .integer(1), "press")
            try worker.acknowledge(sequence: first.sequence, afterHash: first.afterHash)
            _ = try committed(worker.pump())
            try expect(world.currentValues()["buttons"] == .integer(0), "release")
        }
        try test("stop-retains-pending-and-unacknowledged-data") {
            let clock = Clock(), world = try engine(), worker = try WorldInputWorker(world: world, sample: clock.sample)
            try worker.offer([:]); _ = worker.pump(); clock.set(1.1)
            let receipt = try committed(worker.pump()); worker.stop()
            try expect(worker.pump() == .stopped && worker.pendingInputs().count == 1 &&
                worker.unacknowledgedReceipt() == receipt, "recovery data retained")
            try rejection { try worker.offer([:]) }
        }
        try test("module-failure-retains-input-and-stops") {
            let clock = Clock(), world = try engine(fails: true), worker = try WorldInputWorker(world: world, sample: clock.sample)
            try worker.offer([:]); _ = worker.pump(); clock.set(1.1)
            guard case .failed = worker.pump() else { throw WorkerCheckError.failed("expected failure") }
            try expect(worker.hasStopped && worker.pendingCount == 1 && world.currentSequence() == 0, "not dropped or committed")
        }
        try test("invalid-control-rejected-at-admission") {
            let worker = try WorldInputWorker(world: engine())
            try rejection { try worker.offer(["bad": .bytes(Data())]) }
            try expect(try worker.offer([:]) == 1, "unchanged sequence")
        }
        try test("rolling-cpu-stale-regressed-and-core-changes-block") {
            let window = try WorldCPUWindow()
            _ = window.allows(WorldCPUSample(uptimeSeconds: 0, processCPUSeconds: 0, logicalCPUCount: 6))
            try expect(window.allows(WorldCPUSample(uptimeSeconds: 1.1, processCPUSeconds: 0.1, logicalCPUCount: 6)), "ready")
            try expect(!window.allows(WorldCPUSample(uptimeSeconds: 4, processCPUSeconds: 0.2, logicalCPUCount: 6)), "stale")
            try expect(!window.allows(WorldCPUSample(uptimeSeconds: 3, processCPUSeconds: 0.2, logicalCPUCount: 6)), "regressed")
            try expect(window.invalidSamples == 1, "regression retained")
            try expect(!window.allows(WorldCPUSample(uptimeSeconds: 5, processCPUSeconds: 0.3, logicalCPUCount: 4)), "new baseline")
        }
        try test("active-idle-sampling-avoids-new-input-warmup-without-world-work") {
            let clock = Clock(), world = try engine(), worker = try WorldInputWorker(world: world, sample: clock.sample)
            for tick in 0...24 {
                clock.set(Double(tick) * 0.5)
                worker.observeCPU()
                try expect(world.currentSequence() == 0 && worker.pendingCount == 0, "sampling not a world transition")
            }
            try worker.offer(["pad/buttons": .integer(1)])
            try expect(try committed(worker.pump()).sequence == 1, "first control after idle has current accounting")
        }
        try test("stopped-worker-never-invokes-sampler") {
            var samples = 0
            let worker = try WorldInputWorker(world: engine(), sample: {
                samples += 1
                return WorldCPUSample(uptimeSeconds: 0, processCPUSeconds: 0, logicalCPUCount: 6)
            })
            worker.stop()
            try expect(!worker.observeCPU() && worker.pump() == .stopped && samples == 0, "stopped accounting")
        }
        try test("actual-xinput-fields-map-without-loss") {
            var pad = XInputState(); pad.buttons = .max; pad.leftX = .min; pad.rightY = .max; pad.rightTrigger = .max
            let packet = try HallowWorldControlPacket.make(pad, keys: [0, 255], uptimeMicroseconds: 123)
            try expect(packet["pad/buttons"] == .integer(65535) && packet["pad/left_x"] == .integer(-32768) &&
                packet["pad/right_y"] == .integer(32767) && packet["pad/right_trigger"] == .integer(255) &&
                packet["key/255"] == .flag(true) && packet["input/uptime_us"] == .integer(123), "exact controls")
            try rejection { _ = try HallowWorldControlPacket.make(pad, keys: [-1], uptimeMicroseconds: 0) }
        }
        try test("bridge-deduplicates-unchanged-but-retains-edges-and-reset") {
            let clock = Clock(), world = try engine()
            let bridge = try HallowWorldInputBridge(world: world, capacity: 8, sample: clock.sample,
                onCommit: { _ in }, onFailure: { _ in })
            var pad = XInputState(); pad.buttons = 1
            bridge.controller(pad); bridge.controller(pad); bridge.key(9, down: true); bridge.reset()
            let pending = bridge.worker.pendingInputs()
            try expect(pending.count == 3 && pending[0].controls["pad/buttons"] == .integer(1) &&
                pending[1].controls["key/9"] == .flag(true) && pending[2].controls["key/9"] == nil &&
                pending[2].controls["pad/buttons"] == .integer(0), "edge/reset ordering")
            bridge.stop()
        }
        try test("bridge-backpressure-is-visible-and-fail-closed") {
            let clock = Clock(); var failure: String?
            let bridge = try HallowWorldInputBridge(world: engine(), capacity: 1, sample: clock.sample,
                onCommit: { _ in }, onFailure: { failure = $0 })
            var pad = XInputState(); pad.buttons = 1
            bridge.controller(pad); bridge.reset()
            try expect(bridge.stopped && failure != nil && bridge.worker.pendingCount == 1 &&
                bridge.rejectedPacket?["pad/buttons"] == .integer(0), "overflow not silently dropped")
        }

        // Actual asynchronous scheduler: no sleeps or guessed completion times.
        let clock = Clock(), world = try engine(), worker = try WorldInputWorker(world: world, sample: clock.sample)
        try worker.offer([:]); try worker.offer([:]); _ = worker.pump(); clock.set(1.1)
        final class Holder { var scheduler: WorldWorkerScheduler?; var sequences: [UInt64] = [] }
        let holder = Holder()
        let delivered: [UInt64] = await withCheckedContinuation { continuation in
            holder.scheduler = WorldWorkerScheduler(worker: worker, delivery: DispatchQueue(label: "jsnow.fixture.delivery"),
                onCommit: { receipt in
                    holder.sequences.append(receipt.sequence)
                    if holder.sequences.count == 2 {
                        holder.scheduler?.stop { holder.scheduler = nil; continuation.resume(returning: holder.sequences) }
                    }
                }, onFailure: { _ in holder.scheduler = nil; continuation.resume(returning: []) })
            holder.scheduler?.wake()
        }
        try expect(delivered == [1, 2] && worker.pendingCount == 0 && world.currentSequence() == 2, "scheduler/ack/barrier")
        checks.append("async-scheduler-delivery-ack-and-stop-barrier")
        let report: [String: Any] = ["status": "INPUT_WORKER_AND_ACTUAL_CONTROL_TYPES_CHECKED_NOT_PHONE_GAMEPLAY",
            "checks": checks, "checkCount": checks.count, "phoneUsed": false,
            "phone10PercentQualified": false, "fps120Qualified": false, "fiveHourHeatQualified": false]
        print(String(data: try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys]), encoding: .utf8)!)
    }
}
