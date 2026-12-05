// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// Used only on the worker's serialized pump lane. Retains at most 128 anchors;
/// does not turn missing samples into a permission to run.
final class WorldCPUWindow {
    private var anchors: [WorldCPUSample] = []
    private var last: WorldCPUSample?
    private(set) var reason = "cpu-warming-up"
    private(set) var lastPercent: Double?
    private(set) var peakPercent: Double?
    private(set) var invalidSamples: UInt64 = 0
    private let maximumPercent: Double

    init(maximumPercent: Double = 10) throws {
        guard maximumPercent.isFinite && maximumPercent > 0 && maximumPercent <= 100 else {
            throw WorldFailure.invalid("cpu-policy")
        }
        self.maximumPercent = maximumPercent
    }

    func unavailable() {
        anchors.removeAll(); last = nil; lastPercent = nil
        invalidSamples += 1; reason = "cpu-unavailable"
    }

    func allows(_ sample: WorldCPUSample) -> Bool {
        guard sample.uptimeSeconds.isFinite && sample.processCPUSeconds.isFinite &&
                sample.uptimeSeconds >= 0 && sample.processCPUSeconds >= 0 &&
                (1...256).contains(sample.logicalCPUCount) else {
            unavailable(); return false
        }
        if let last = last {
            guard sample.uptimeSeconds >= last.uptimeSeconds && sample.processCPUSeconds >= last.processCPUSeconds &&
                    sample.logicalCPUCount == last.logicalCPUCount &&
                    (sample.uptimeSeconds != last.uptimeSeconds || sample.processCPUSeconds == last.processCPUSeconds) else {
                unavailable(); return false
            }
        }
        last = sample
        anchors.removeAll { sample.uptimeSeconds - $0.uptimeSeconds > 2 }
        let anchor = anchors.last { sample.uptimeSeconds - $0.uptimeSeconds >= 1 }
        if anchors.last.map({ sample.uptimeSeconds - $0.uptimeSeconds >= 0.02 }) ?? true {
            anchors.append(sample)
            if anchors.count > 128 { anchors.removeFirst(anchors.count - 128) }
        }
        guard let anchor = anchor else { reason = "cpu-warming-up"; lastPercent = nil; return false }
        do {
            let usage = try WorldCPUUsage.evaluate(start: anchor, end: sample, maximumPercent: maximumPercent)
            lastPercent = usage.percentOfLogicalCPUTime
            peakPercent = max(peakPercent ?? 0, usage.percentOfLogicalCPUTime)
            reason = usage.allowsWork ? "cpu-within-budget" : "cpu-over-budget"
            return usage.allowsWork
        } catch { unavailable(); return false }
    }
}

enum WorldPumpResult: Equatable {
    case idle, stopped, waitingForAcknowledgement
    case deferred(String), failed(String), committed(WorldReceipt)
}

/// A bounded inbox and one-at-a-time pump. The scheduling adapter must call
/// pump off the UI thread, and explicitly acknowledge delivery. No input is
/// silently coalesced or removed on a budget deferral/error/stop.
final class WorldInputWorker {
    private let lock = NSLock(), pumpLock = NSLock()
    private let world: SharedWorld, capacity: Int
    private let sample: () throws -> WorldCPUSample
    private let cpu: WorldCPUWindow
    private var pending: [WorldInput] = []
    private var assigned: UInt64
    private var outstanding: WorldReceipt?
    private var stopped = false
    private var failure: String?

    init(world: SharedWorld, capacity: Int = 64,
         maximumCPUPercent: Double = 10,
         sample: @escaping () throws -> WorldCPUSample = WorldCPUSample.capture) throws {
        guard (1...256).contains(capacity) else { throw WorldFailure.invalid("input-capacity") }
        self.world = world; self.capacity = capacity; self.sample = sample
        self.assigned = world.currentSequence()
        self.cpu = try WorldCPUWindow(maximumPercent: maximumCPUPercent)
    }

    @discardableResult func offer(_ controls: [String: WorldValue]) throws -> UInt64 {
        try world.validateControls(controls)
        lock.lock(); defer { lock.unlock() }
        guard !stopped else { throw WorldFailure.invalid("worker-stopped") }
        guard pending.count < capacity else { throw WorldFailure.invalid("input-backpressure") }
        let (next, overflow) = assigned.addingReportingOverflow(1)
        guard !overflow else { throw WorldFailure.invalid("input-sequence-exhausted") }
        pending.append(WorldInput(sequence: next, controls: controls)); assigned = next
        return next
    }

    var pendingCount: Int { lock.lock(); defer { lock.unlock() }; return pending.count }
    var hasStopped: Bool { lock.lock(); defer { lock.unlock() }; return stopped }

    func stop() { lock.lock(); stopped = true; lock.unlock() }

    /// A copy retained for explicit recovery, including an unacknowledged head.
    /// Callers must not treat it as a durable save or drop it during reconnect.
    func pendingInputs() -> [WorldInput] { lock.lock(); defer { lock.unlock() }; return pending }

    func unacknowledgedReceipt() -> WorldReceipt? {
        lock.lock(); defer { lock.unlock() }; return outstanding
    }

    /// Sampling only: does not advance the world or consume an input. The
    /// active-session scheduler uses this to keep accounting fresh while idle.
    @discardableResult func observeCPU() -> Bool {
        guard pumpLock.try() else { return false }
        defer { pumpLock.unlock() }
        return sampleBudget()
    }

    private func sampleBudget() -> Bool {
        lock.lock(); let active = !stopped; lock.unlock()
        guard active else { return false }
        do { return cpu.allows(try sample()) }
        catch { cpu.unavailable(); return false }
    }

    func acknowledge(sequence: UInt64, afterHash: String) throws {
        lock.lock(); defer { lock.unlock() }
        guard let receipt = outstanding, receipt.sequence == sequence,
              receipt.afterHash == afterHash, pending.first?.sequence == sequence else {
            throw WorldFailure.invalid("acknowledgement-mismatch")
        }
        pending.removeFirst(); outstanding = nil
    }

    func pump() -> WorldPumpResult {
        guard pumpLock.try() else { return .deferred("worker-busy") }
        defer { pumpLock.unlock() }
        lock.lock()
        if let failure = failure { lock.unlock(); return .failed(failure) }
        if stopped { lock.unlock(); return .stopped }
        if outstanding != nil { lock.unlock(); return .waitingForAcknowledgement }
        guard let input = pending.first else { lock.unlock(); return .idle }
        lock.unlock()
        do {
            let receipt = try world.step(input, budget: { [self] in sampleBudget() })
            lock.lock(); outstanding = receipt; lock.unlock()
            return .committed(receipt)
        } catch WorldFailure.budgetExhausted {
            return hasStopped ? .stopped : .deferred(cpu.reason)
        } catch {
            let description = String(describing: error)
            lock.lock(); failure = description; stopped = true; lock.unlock()
            return .failed(description)
        }
    }
}

/// At most one delayed wake and one delivered-but-unacknowledged receipt are
/// retained. An active-session timer samples CPU twice per second even while
/// idle; it never updates the world. Start at session attachment, stop on exit.
final class WorldWorkerScheduler {
    private let worker: WorldInputWorker
    private let lane = DispatchQueue(label: "jsnow.world.input", qos: .userInitiated)
    private let lock = NSLock()
    private let delivery: DispatchQueue
    private let onCommit: (WorldReceipt) throws -> Void
    private let onFailure: (String) -> Void
    private var scheduled = false, stopped = false
    private var meter: DispatchSourceTimer?

    init(worker: WorldInputWorker, delivery: DispatchQueue = .main,
         onCommit: @escaping (WorldReceipt) throws -> Void,
         onFailure: @escaping (String) -> Void) {
        self.worker = worker; self.delivery = delivery
        self.onCommit = onCommit; self.onFailure = onFailure
    }

    /// Starts accounting before the first control. Repeated starts are harmless.
    /// The timer is separate from input wakes, so its period does not delay them.
    func start() {
        lock.lock(); defer { lock.unlock() }
        guard !stopped && meter == nil else { return }
        let timer = DispatchSource.makeTimerSource(queue: lane)
        timer.setEventHandler { [weak self] in
            guard let self = self, self.active else { return }
            self.worker.observeCPU()
        }
        timer.schedule(deadline: .now(), repeating: .milliseconds(500), leeway: .milliseconds(50))
        meter = timer; timer.resume()
    }

    func wake() { start(); schedule(after: 0) }

    private func schedule(after delay: Double) {
        lock.lock()
        guard !stopped && !scheduled else { lock.unlock(); return }
        scheduled = true; lock.unlock()
        lane.asyncAfter(deadline: .now() + delay) { [weak self] in self?.drain() }
    }

    private var active: Bool { lock.lock(); defer { lock.unlock() }; return !stopped }

    private func drain() {
        lock.lock(); scheduled = false; let active = !stopped; lock.unlock()
        guard active else { return }
        switch worker.pump() {
        case .committed(let receipt):
            delivery.async { [weak self] in
                guard let self = self, self.active else { return }
                do {
                    try self.onCommit(receipt)
                    try self.worker.acknowledge(sequence: receipt.sequence, afterHash: receipt.afterHash)
                    self.wake()
                } catch {
                    self.stop(); self.onFailure("world-delivery-failed")
                }
            }
        case .deferred:
            schedule(after: 0.1)
        case .failed(let reason):
            stop()
            delivery.async { [weak self] in self?.onFailure(reason) }
        case .idle, .stopped, .waitingForAcknowledgement:
            break
        }
    }

    /// Completion runs after an already-running pump has returned. A pump
    /// which crossed its final check may commit before that barrier. Pending
    /// inputs/outbox are retained for explicit recovery, never silently erased.
    func stop(completion: (() -> Void)? = nil) {
        lock.lock(); stopped = true; let timer = meter; meter = nil; lock.unlock()
        timer?.cancel(); worker.stop()
        if let completion = completion { lane.async { [delivery] in delivery.async(execute: completion) } }
    }

    deinit { meter?.cancel() }
}
