// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit

/// Native, bounded coordination of trusted JSNOW modules. This is actual local
/// CPU work. It supplies no game parser, physics, rendering or remote executor.
enum WorldFailure: Error, Equatable {
    case invalid(String), moduleFailed(String), budgetExhausted
}

private func worldRequire(_ condition: Bool, _ code: String) throws {
    if !condition { throw WorldFailure.invalid(code) }
}

private func validWorldName(_ text: String) -> Bool {
    let bytes = Array(text.utf8)
    return !bytes.isEmpty && bytes.count <= 96 && (97...122).contains(bytes[0]) &&
        bytes.allSatisfy { (97...122).contains($0) || (48...57).contains($0) ||
            [UInt8(95), 46, 47, 45].contains($0) }
}

private func worldEncode<T: Encodable>(_ value: T) throws -> Data {
    let encoder = JSONEncoder()
    encoder.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
    return try encoder.encode(value)
}

private func worldHash(_ data: Data) -> String {
    SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
}

enum WorldValue: Codable, Equatable {
    case integer(Int64), flag(Bool), bytes(Data)
    var kind: String {
        switch self { case .integer: return "i64"; case .flag: return "bool"; case .bytes: return "bytes" }
    }
}

struct WorldLimits {
    var fields = 256, modules = 32, controls = 32
    var blobBytes = 65_536, stateBytes = 1_048_576
    var effects = 64, effectBytes = 65_536, duplicateWindow = 64
    fileprivate func validate() throws {
        try worldRequire((1...4096).contains(fields) && (1...128).contains(modules) &&
            (1...256).contains(controls) && (1...1_048_576).contains(blobBytes) &&
            (256...16_777_216).contains(stateBytes) && (1...256).contains(effects) &&
            (1...1_048_576).contains(effectBytes) && (1...256).contains(duplicateWindow), "limits")
    }
}

struct WorldInput: Codable {
    let sequence: UInt64
    let controls: [String: WorldValue]
}

struct WorldEffect: Codable, Equatable {
    let kind: String
    let payload: Data
}

struct WorldProposal {
    let writes: [String: WorldValue]
    var effects: [WorldEffect] = []
}

struct WorldReadView {
    fileprivate let values: [String: WorldValue]
    fileprivate let allowed: Set<String>
    func read(_ key: String) throws -> WorldValue {
        try worldRequire(allowed.contains(key), "undeclared-read")
        guard let value = values[key] else { throw WorldFailure.invalid("unknown-field") }
        return value
    }
    func integer(_ key: String) throws -> Int64 {
        guard case let .integer(value) = try read(key) else { throw WorldFailure.invalid("not-i64") }
        return value
    }
}

/// Pure kernels cannot inspect input sequence numbers or undeclared controls.
/// They remain trusted Swift code: captures, I/O and hidden mutable dependencies
/// cannot be sandboxed by this view and must not be used by a pure kernel.
struct WorldControlView {
    fileprivate let values: [String: WorldValue]
    fileprivate let allowed: Set<String>
    func read(_ key: String) throws -> WorldValue? {
        try worldRequire(allowed.contains(key), "undeclared-control-read")
        return values[key]
    }
}

fileprivate struct WorldPureKernel {
    let binding: String, controls: Set<String>
    let evaluate: (WorldReadView, WorldControlView) throws -> [String: WorldValue]
}

struct WorldModule {
    let identifier: String
    let reads: Set<String>, writes: Set<String>, after: Set<String>
    // Trusted, deterministic proposal producer only. No I/O, clock reads or
    // external effects: only the returned proposal participates in rollback.
    let run: (WorldReadView, WorldInput) throws -> WorldProposal
    fileprivate let pureKernel: WorldPureKernel?

    init(identifier: String, reads: Set<String>, writes: Set<String>, after: Set<String>,
         run: @escaping (WorldReadView, WorldInput) throws -> WorldProposal) {
        self.identifier = identifier; self.reads = reads; self.writes = writes
        self.after = after; self.run = run; self.pureKernel = nil
    }

    /// Opt-in only for a deterministic function of the supplied views. Binding
    /// identifies its implementation, constants and version; this is caller
    /// provenance, not proof of purity. Effects/time/RNG belong in normal modules.
    static func pure(identifier: String, reads: Set<String>, writes: Set<String>,
                     after: Set<String>, controls: Set<String>, binding: String,
                     evaluate: @escaping (WorldReadView, WorldControlView) throws -> [String: WorldValue]) -> Self {
        Self(identifier: identifier, reads: reads, writes: writes, after: after,
             kernel: WorldPureKernel(binding: binding, controls: controls, evaluate: evaluate))
    }

    private init(identifier: String, reads: Set<String>, writes: Set<String>,
                 after: Set<String>, kernel: WorldPureKernel) {
        self.identifier = identifier; self.reads = reads; self.writes = writes
        self.after = after; self.pureKernel = kernel
        self.run = { state, input in
            let controls = input.controls.filter { kernel.controls.contains($0.key) }
            return WorldProposal(writes: try kernel.evaluate(state,
                WorldControlView(values: controls, allowed: kernel.controls)))
        }
    }
}

struct WorldReuseLimits {
    var entries = 32, payloadBytes = 1_048_576
    fileprivate func validate() throws {
        try worldRequire((0...128).contains(entries) && (0...16_777_216).contains(payloadBytes), "reuse-limits")
    }
}

struct WorldReuseStats: Codable, Equatable {
    var hits: UInt64 = 0, evaluations: UInt64 = 0, evictions: UInt64 = 0, uncacheable: UInt64 = 0
    var entries = 0, payloadBytes = 0
}

private struct WorldReuseEntry {
    let state: [String: WorldValue], controls: [String: WorldValue], writes: [String: WorldValue]
    let payloadBytes: Int
}

struct WorldEffectRecord: Codable, Equatable {
    let id: String
    let effect: WorldEffect
}

struct WorldReceipt: Equatable {
    let sequence: UInt64
    let inputHash: String, beforeHash: String, afterHash: String, effectHash: String
    let newEffects: [WorldEffectRecord]
    let replayed: Bool
    let budgetChecked: Bool
}

private struct WorldModuleDescription: Codable {
    let identifier: String
    let reads: [String], writes: [String], after: [String]
    let pure: WorldPureDescription?
}

private struct WorldPureDescription: Codable {
    let binding: String, controls: [String]
}

private struct WorldCheckpointBody: Codable {
    let format: String, program: String, schema: String, plan: String
    let sequence: UInt64
    let values: [String: WorldValue]
}

private struct WorldCheckpoint: Codable {
    let body: WorldCheckpointBody
    let sha256: String
}

final class SharedWorld {
    private let lock = NSRecursiveLock()
    private let schema: [String: String], limits: WorldLimits
    private let layers: [[WorldModule]]
    private let programHash: String, schemaHash: String, planHash: String
    private var values: [String: WorldValue]
    private var sequence: UInt64 = 0
    private var history: [UInt64: WorldReceipt] = [:]
    private var retryOrder: [UInt64] = []
    private var running = false
    private let reuseLimits: WorldReuseLimits
    private var reused: [String: WorldReuseEntry] = [:], reuseOrder: [String] = []
    private var reuseCounters = WorldReuseStats()

    init(schema: [String: String], initial: [String: WorldValue], modules: [WorldModule],
         programHash: String, limits: WorldLimits = WorldLimits(),
         reuseLimits: WorldReuseLimits = WorldReuseLimits()) throws {
        try limits.validate(); try reuseLimits.validate()
        try worldRequire(!schema.isEmpty && schema.count <= limits.fields &&
            Set(schema.keys) == Set(initial.keys), "schema")
        try worldRequire(schema.allSatisfy { validWorldName($0.key) &&
            ["i64", "bool", "bytes"].contains($0.value) }, "schema-type")
        try worldRequire(programHash.utf8.count == 64 && programHash.utf8.allSatisfy {
            (48...57).contains($0) || (97...102).contains($0) }, "program-hash")
        self.schema = schema; self.values = initial; self.limits = limits; self.reuseLimits = reuseLimits
        self.programHash = programHash
        self.schemaHash = worldHash(try worldEncode(schema))
        self.layers = try Self.plan(modules, fields: Set(schema.keys), limits: limits)
        self.planHash = worldHash(try worldEncode(layers.flatMap { $0 }.map {
            WorldModuleDescription(identifier: $0.identifier, reads: $0.reads.sorted(),
                writes: $0.writes.sorted(), after: $0.after.sorted(),
                pure: $0.pureKernel.map { WorldPureDescription(binding: $0.binding, controls: $0.controls.sorted()) }) }))
        _ = try body(initial, sequence: 0)
    }

    private static func plan(_ modules: [WorldModule], fields: Set<String>,
                             limits: WorldLimits) throws -> [[WorldModule]] {
        try worldRequire(!modules.isEmpty && modules.count <= limits.modules, "module-count")
        var nodes: [String: WorldModule] = [:]
        for module in modules {
            try worldRequire(validWorldName(module.identifier) && nodes[module.identifier] == nil,
                             "module-name")
            try worldRequire(module.reads.union(module.writes).isSubset(of: fields) &&
                module.after.allSatisfy(validWorldName), "declarations")
            if let kernel = module.pureKernel {
                try worldRequire(kernel.controls.count <= limits.controls && kernel.controls.allSatisfy(validWorldName) &&
                    kernel.binding.utf8.count == 64 && kernel.binding.utf8.allSatisfy {
                        (48...57).contains($0) || (97...102).contains($0)
                    }, "pure-declarations")
            }
            nodes[module.identifier] = module
        }
        let names = Set(nodes.keys)
        try worldRequire(modules.allSatisfy { $0.after.isSubset(of: names) &&
            !$0.after.contains($0.identifier) }, "dependency")
        var pending = names, ancestors: [String: Set<String>] = [:], result: [[WorldModule]] = []
        while !pending.isEmpty {
            let ready = pending.filter { nodes[$0]!.after.isSubset(of: Set(ancestors.keys)) }.sorted()
            try worldRequire(!ready.isEmpty, "dependency-cycle")
            var layer: [WorldModule] = []
            for key in ready {
                let module = nodes[key]!
                var all = module.after
                for parent in module.after { all.formUnion(ancestors[parent]!) }
                ancestors[key] = all; layer.append(module)
            }
            result.append(layer); pending.subtract(ready)
        }
        let ordered = names.sorted()
        for i in ordered.indices {
            for j in ordered.indices where j > i {
                let a = nodes[ordered[i]]!, b = nodes[ordered[j]]!
                let hazard = !a.writes.isDisjoint(with: b.reads.union(b.writes)) ||
                    !b.writes.isDisjoint(with: a.reads)
                try worldRequire(!hazard || ancestors[b.identifier]!.contains(a.identifier) ||
                    ancestors[a.identifier]!.contains(b.identifier), "unordered-state-hazard")
            }
        }
        return result
    }

    private func validate(_ value: WorldValue, field: String) throws {
        try worldRequire(schema[field] == value.kind, "field-type")
        if case let .bytes(data) = value { try worldRequire(data.count <= limits.blobBytes, "blob-limit") }
    }

    private func body(_ data: [String: WorldValue], sequence: UInt64) throws -> WorldCheckpointBody {
        for (key, value) in data { try validate(value, field: key) }
        let body = WorldCheckpointBody(format: "jsnow-world-v1", program: programHash,
            schema: schemaHash, plan: planHash, sequence: sequence, values: data)
        try worldRequire(try worldEncode(body).count <= limits.stateBytes, "state-limit")
        return body
    }

    func currentValues() -> [String: WorldValue] {
        lock.lock(); defer { lock.unlock() }; return values
    }

    func currentSequence() -> UInt64 {
        lock.lock(); defer { lock.unlock() }; return sequence
    }

    func reuseStats() -> WorldReuseStats {
        lock.lock(); defer { lock.unlock() }; return reuseCounters
    }

    /// Counts encoded names and value payloads, not allocator/RAM overhead.
    /// Each module retains at most one exact input/result tuple in this world.
    private func payloadSize(_ values: [String: WorldValue]) -> Int {
        values.reduce(0) { sum, pair in
            let bytes: Int
            switch pair.value {
            case .integer: bytes = 8
            case .flag: bytes = 1
            case .bytes(let data): bytes = data.count
            }
            return sum + pair.key.utf8.count + bytes + 1
        }
    }

    private func retain(_ entry: WorldReuseEntry, for identifier: String) {
        if let old = reused.removeValue(forKey: identifier) {
            reuseCounters.payloadBytes -= old.payloadBytes
            reuseOrder.removeAll { $0 == identifier }
        }
        guard reuseLimits.entries > 0 && entry.payloadBytes <= reuseLimits.payloadBytes else {
            reuseCounters.uncacheable &+= 1; reuseCounters.entries = reused.count; return
        }
        while reused.count >= reuseLimits.entries || reuseCounters.payloadBytes + entry.payloadBytes > reuseLimits.payloadBytes {
            let oldest = reuseOrder.removeFirst()
            reuseCounters.payloadBytes -= reused.removeValue(forKey: oldest)!.payloadBytes
            reuseCounters.evictions &+= 1
        }
        reused[identifier] = entry; reuseOrder.append(identifier)
        reuseCounters.payloadBytes += entry.payloadBytes; reuseCounters.entries = reused.count
    }

    func stateHash() throws -> String {
        lock.lock(); defer { lock.unlock() }
        return worldHash(try worldEncode(body(values, sequence: sequence)))
    }

    func validateControls(_ controls: [String: WorldValue]) throws {
        try worldRequire(controls.count <= limits.controls, "control-limit")
        for (key, value) in controls {
            try worldRequire(validWorldName(key) && value.kind != "bytes", "control-type")
        }
    }

    /// Budget callback is sampled before each module and before commit. It may
    /// defer/abort this update; it cannot preempt a callback or cap device load.
    /// Missing budget callback means unqualified, not a 10% utilization pass.
    func step(_ input: WorldInput, budget: (() throws -> Bool)? = nil) throws -> WorldReceipt {
        lock.lock(); defer { lock.unlock() }
        try worldRequire(!running, "reentrant-step")
        try worldRequire(input.sequence > 0, "input")
        try validateControls(input.controls)
        let inputHash = worldHash(try worldEncode(input))
        if input.sequence <= sequence {
            guard let prior = history[input.sequence] else { throw WorldFailure.invalid("retry-window") }
            try worldRequire(inputHash == prior.inputHash, "changed-retry")
            return WorldReceipt(sequence: prior.sequence, inputHash: prior.inputHash,
                beforeHash: prior.beforeHash, afterHash: prior.afterHash, effectHash: prior.effectHash,
                newEffects: [], replayed: true, budgetChecked: prior.budgetChecked)
        }
        let (next, overflow) = sequence.addingReportingOverflow(1)
        try worldRequire(!overflow && input.sequence == next, "sequence-gap")
        let beforeHash = try stateHash()
        var candidate = values, effects: [WorldEffectRecord] = [], effectBytes = 0
        running = true; defer { running = false }
        for layer in layers {
            let previousLayer = candidate
            var pending: [String: WorldValue] = [:]
            for module in layer {
                if let budget = budget, try !budget() { throw WorldFailure.budgetExhausted }
                let proposal: WorldProposal
                var freshReuse: WorldReuseEntry?
                do {
                    if let kernel = module.pureKernel {
                        let state = Dictionary(uniqueKeysWithValues: module.reads.map { ($0, previousLayer[$0]!) })
                        let controls = input.controls.filter { kernel.controls.contains($0.key) }
                        if let prior = reused[module.identifier], prior.state == state && prior.controls == controls {
                            reuseCounters.hits &+= 1
                            reuseOrder.removeAll { $0 == module.identifier }; reuseOrder.append(module.identifier)
                            proposal = WorldProposal(writes: prior.writes)
                        } else {
                            reuseCounters.evaluations &+= 1
                            let writes = try kernel.evaluate(WorldReadView(values: state, allowed: module.reads),
                                WorldControlView(values: controls, allowed: kernel.controls))
                            proposal = WorldProposal(writes: writes)
                            freshReuse = WorldReuseEntry(state: state, controls: controls, writes: writes,
                                payloadBytes: payloadSize(state) + payloadSize(controls) + payloadSize(writes))
                        }
                    } else {
                        proposal = try module.run(WorldReadView(values: previousLayer, allowed: module.reads), input)
                    }
                }
                catch let error as WorldFailure { throw error }
                catch { throw WorldFailure.moduleFailed(module.identifier) }
                try worldRequire(Set(proposal.writes.keys).isSubset(of: module.writes), "undeclared-write")
                for (key, value) in proposal.writes {
                    try validate(value, field: key)
                    try worldRequire(pending[key] == nil, "layer-write-conflict")
                    pending[key] = value
                }
                if let fresh = freshReuse { retain(fresh, for: module.identifier) }
                for (index, effect) in proposal.effects.enumerated() {
                    try worldRequire(validWorldName(effect.kind) && effects.count < limits.effects &&
                        effect.payload.count <= limits.effectBytes - effectBytes, "effect-limit")
                    effectBytes += effect.payload.count
                    effects.append(WorldEffectRecord(id: "\(programHash):\(next):\(module.identifier):\(index)", effect: effect))
                }
            }
            candidate.merge(pending) { _, new in new }
            _ = try body(candidate, sequence: next)
        }
        if let budget = budget, try !budget() { throw WorldFailure.budgetExhausted }
        let afterHash = worldHash(try worldEncode(body(candidate, sequence: next)))
        let receipt = WorldReceipt(sequence: next, inputHash: inputHash, beforeHash: beforeHash,
            afterHash: afterHash, effectHash: worldHash(try worldEncode(effects)), newEffects: effects,
            replayed: false, budgetChecked: budget != nil)
        values = candidate; sequence = next; history[next] = receipt; retryOrder.append(next)
        if retryOrder.count > limits.duplicateWindow { history.removeValue(forKey: retryOrder.removeFirst()) }
        return receipt
    }

    func checkpoint() throws -> Data {
        lock.lock(); defer { lock.unlock() }
        let payload = try body(values, sequence: sequence)
        return try worldEncode(WorldCheckpoint(body: payload, sha256: worldHash(try worldEncode(payload))))
    }

    static func restore(_ data: Data, schema: [String: String], modules: [WorldModule],
                        programHash: String, limits: WorldLimits = WorldLimits(),
                        reuseLimits: WorldReuseLimits = WorldReuseLimits()) throws -> SharedWorld {
        try limits.validate()
        try worldRequire(data.count <= limits.stateBytes + 128, "checkpoint-limit")
        let checkpoint: WorldCheckpoint
        do { checkpoint = try JSONDecoder().decode(WorldCheckpoint.self, from: data) }
        catch { throw WorldFailure.invalid("checkpoint-format") }
        // Require our exact canonical format: rejects duplicate/unknown keys,
        // alternate scalar encodings and noncanonical bytes after bounded decode.
        try worldRequire(try worldEncode(checkpoint) == data, "noncanonical-checkpoint")
        try worldRequire(checkpoint.sha256 == worldHash(try worldEncode(checkpoint.body)), "checkpoint-hash")
        let p = checkpoint.body
        try worldRequire(p.format == "jsnow-world-v1" && Set(p.values.keys) == Set(schema.keys), "checkpoint-state")
        let world = try SharedWorld(schema: schema, initial: p.values, modules: modules,
                                    programHash: programHash, limits: limits, reuseLimits: reuseLimits)
        try worldRequire(p.program == world.programHash && p.schema == world.schemaHash &&
            p.plan == world.planHash, "checkpoint-binding")
        world.sequence = p.sequence
        return world
    }
}
