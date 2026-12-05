// SPDX-License-Identifier: GPL-3.0-or-later
#if JSNOW_SHARED_WORLD
import Foundation
import RuntimeCore

/// Reuses HALLOW's actual XInputState. No key binding or game rule is inferred.
enum HallowWorldControlPacket {
    static func make(_ pad: XInputState, keys: Set<Int32>, uptimeMicroseconds: Int64) throws -> [String: WorldValue] {
        guard keys.count <= 24 && keys.allSatisfy({ (0...255).contains($0) }) && uptimeMicroseconds >= 0 else {
            throw WorldFailure.invalid("world-control-packet")
        }
        var packet: [String: WorldValue] = ["pad/buttons": .integer(Int64(pad.buttons)),
            "pad/left_trigger": .integer(Int64(pad.leftTrigger)), "pad/right_trigger": .integer(Int64(pad.rightTrigger)),
            "pad/left_x": .integer(Int64(pad.leftX)), "pad/left_y": .integer(Int64(pad.leftY)),
            "pad/right_x": .integer(Int64(pad.rightX)), "pad/right_y": .integer(Int64(pad.rightY)),
            "input/uptime_us": .integer(uptimeMicroseconds)]
        for key in keys { packet["key/\(key)"] = .flag(true) }
        return packet
    }
}

@MainActor final class HallowWorldInputBridge {
    let worker: WorldInputWorker
    private let onCommit: (WorldReceipt) throws -> Void
    private let onFailure: (String) -> Void
    private var pad = XInputState(), keys = Set<Int32>()
    private var previousPacket: [String: WorldValue]?
    private(set) var rejectedPacket: [String: WorldValue]?
    private(set) var stopped = false
#if canImport(UIKit)
    private weak var monitor: ControllerMonitor?
    private var routeToken: UUID?
#endif
    private lazy var scheduler = WorldWorkerScheduler(worker: worker, onCommit: { [weak self] receipt in
        try MainActor.assumeIsolated {
            guard let self = self, !self.stopped else { throw WorldFailure.invalid("world-input-stopped") }
            try self.onCommit(receipt)
        }
    }, onFailure: { [weak self] reason in
        MainActor.assumeIsolated { self?.fail(reason) }
    })

    init(world: SharedWorld, capacity: Int = 64,
         sample: @escaping () throws -> WorldCPUSample = WorldCPUSample.capture,
         onCommit: @escaping (WorldReceipt) throws -> Void,
         onFailure: @escaping (String) -> Void) throws {
        worker = try WorldInputWorker(world: world, capacity: capacity, sample: sample)
        self.onCommit = onCommit; self.onFailure = onFailure
    }

    func controller(_ value: XInputState) { offer(value, keys: keys) }
    func key(_ key: Int32, down: Bool) {
        guard (0...255).contains(key) else { fail("world-key-range"); return }
        var next = keys
        if down { next.insert(key) } else { next.remove(key) }
        offer(pad, keys: next)
    }
    func reset() { offer(XInputState(), keys: []) }

    private func offer(_ nextPad: XInputState, keys nextKeys: Set<Int32>) {
        guard !stopped else { return }
        do {
            // Detect unchanged snapshots before adding a timestamp, retaining
            // every actual press/release/axis change in order.
            let identity = try HallowWorldControlPacket.make(nextPad, keys: nextKeys, uptimeMicroseconds: 0)
            guard identity != previousPacket else { return }
            let micros = ProcessInfo.processInfo.systemUptime * 1_000_000
            guard micros.isFinite && micros >= 0 && micros < Double(Int64.max) else {
                throw WorldFailure.invalid("world-input-clock")
            }
            let packet = try HallowWorldControlPacket.make(nextPad, keys: nextKeys, uptimeMicroseconds: Int64(micros))
            do { try worker.offer(packet) }
            catch { rejectedPacket = packet; throw error }
            pad = nextPad; keys = nextKeys; previousPacket = identity
            scheduler.wake()
        } catch { fail(String(describing: error)) }
    }

    private func fail(_ reason: String) {
        guard !stopped else { return }
        stop(); onFailure(reason)
    }

    func stop(completion: (() -> Void)? = nil) {
        stopped = true
#if canImport(UIKit)
        if let routeToken = routeToken { monitor?.removeWorldInput(token: routeToken) }
        routeToken = nil; monitor = nil
#endif
        scheduler.stop(completion: completion)
    }

#if canImport(UIKit)
    /// Explicit opt-in only. The production library does not instantiate this
    /// bridge for an unsupported title or substitute owned fixture rules.
    func attach(to monitor: ControllerMonitor) {
        guard !stopped && !worker.hasStopped else { return }
        if let routeToken = routeToken { self.monitor?.removeWorldInput(token: routeToken) }
        self.monitor = monitor
        scheduler.start()
        routeToken = monitor.installWorldInput(controller: { [weak self] in self?.controller($0) },
            key: { [weak self] in self?.key($0, down: $1) }, reset: { [weak self] in self?.reset() })
    }
#endif
}
#endif
