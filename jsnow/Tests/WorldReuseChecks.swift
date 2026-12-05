// SPDX-License-Identifier: GPL-3.0-or-later
// Owned correctness fixtures; no GTA behavior or phone-performance claim.
import Foundation

private enum ReuseCheckError: Error { case assertion(String), fixture }
private func check(_ value: Bool, _ message: String) throws {
    if !value { throw ReuseCheckError.assertion(message) }
}
private func rejects(_ expected: WorldFailure, _ action: () throws -> Void) throws {
    do { try action() }
    catch let failure as WorldFailure {
        try check(failure == expected, "wrong failure: \(failure)"); return
    }
    throw ReuseCheckError.assertion("missing failure: \(expected)")
}
private let program = String(repeating: "a", count: 64)
private let implementation = String(repeating: "b", count: 64)
private let schema = ["seed": "i64", "result": "i64"]
private let initial: [String: WorldValue] = ["seed": .integer(2), "result": .integer(0)]
private func world(_ modules: [WorldModule], reuse: WorldReuseLimits = WorldReuseLimits()) throws -> SharedWorld {
    try SharedWorld(schema: schema, initial: initial, modules: modules, programHash: program, reuseLimits: reuse)
}
private func input(_ n: UInt64, _ controls: [String: WorldValue] = [:]) -> WorldInput {
    WorldInput(sequence: n, controls: controls)
}
private func kernel(after: Set<String> = [], binding: String = implementation,
                    called: (() -> Void)? = nil) -> WorldModule {
    WorldModule.pure(identifier: "multiply", reads: ["seed"], writes: ["result"],
        after: after, controls: ["factor"], binding: binding) { state, controls in
        // Call-count instrumentation is test-only and never affects the result.
        called?()
        let factor: Int64
        if let value = try controls.read("factor") {
            guard case .integer(let number) = value else { throw WorldFailure.invalid("factor-kind") }
            factor = number
        } else { factor = 1 }
        let (value, overflow) = try state.integer("seed").multipliedReportingOverflow(by: factor)
        if overflow { throw WorldFailure.invalid("multiply-overflow") }
        return ["result": .integer(value)]
    }
}

@main struct WorldReuseChecks {
    static func main() throws {
        var checked: [String] = []
        var comparison: [String: Int] = [:]
        func test(_ name: String, _ body: () throws -> Void) throws {
            try body(); checked.append(name)
        }
        try test("cached-and-direct-traces-and-effects-match-on-changing-inputs") {
            var cachedCalls = 0, directCalls = 0
            let source = WorldModule(identifier: "source", reads: [], writes: ["seed"], after: []) { _, input in
                guard let value = input.controls["source"] else { throw WorldFailure.invalid("source-required") }
                return WorldProposal(writes: ["seed": value])
            }
            let events = WorldModule(identifier: "events", reads: ["result"], writes: [], after: ["multiply"]) { state, _ in
                WorldProposal(writes: [:], effects: [WorldEffect(kind: "event",
                    payload: Data(String(try state.integer("result")).utf8))])
            }
            var disabled = WorldReuseLimits(); disabled.entries = 0
            let cached = try world([source, kernel(after: ["source"], called: { cachedCalls += 1 }), events])
            let direct = try world([source, kernel(after: ["source"], called: { directCalls += 1 }), events], reuse: disabled)
            let sources: [Int64] = [2, 2, 2, 3, 3, 3, 3], factors: [Int64] = [4, 4, 4, 4, 4, 5, 5]
            var effectIDs = Set<String>()
            for index in sources.indices {
                let controls: [String: WorldValue] = ["source": .integer(sources[index]),
                    "factor": .integer(factors[index]), "unrelated": .integer(Int64(index))]
                let a = try cached.step(input(UInt64(index + 1), controls))
                let b = try direct.step(input(UInt64(index + 1), controls))
                try check(a == b, "same complete receipt including fresh effects")
                try check(cached.currentValues() == direct.currentValues(), "same complete state")
                try check(cached.currentValues()["result"] == .integer(sources[index] * factors[index]), "independent result")
                try check(a.newEffects.count == 1 && effectIDs.insert(a.newEffects[0].id).inserted, "effects never memoized")
            }
            try check(cachedCalls == 3 && directCalls == 7, "actual kernel invocations: 3 versus 7")
            try check(cached.reuseStats().hits == 4, "four exact hits")
            try check(try cached.checkpoint() == direct.checkpoint(), "same checkpoint bytes")
            comparison = ["cachedKernelInvocations": cachedCalls, "directKernelInvocations": directCalls,
                "transitionsCompared": sources.count, "freshEffects": effectIDs.count]
        }
        try test("missing-false-and-true-controls-have-distinct-keys") {
            let module = WorldModule.pure(identifier: "flag", reads: [], writes: ["result"],
                after: [], controls: ["flag"], binding: implementation) { _, view in
                let result: Int64
                switch try view.read("flag") {
                case nil: result = 0
                case .flag(false)?: result = 1
                case .flag(true)?: result = 2
                default: throw WorldFailure.invalid("flag-kind")
                }
                return ["result": .integer(result)]
            }
            let w = try world([module])
            let inputs: [[String: WorldValue]] = [[:], ["flag": .flag(false)], ["flag": .flag(true)], [:], [:]]
            let expected: [Int64] = [0, 1, 2, 0, 0]
            for index in inputs.indices {
                _ = try w.step(input(UInt64(index + 1), inputs[index]))
                try check(w.currentValues()["result"] == .integer(expected[index]), "control presence")
            }
            try check(w.reuseStats().evaluations == 4 && w.reuseStats().hits == 1, "presence invalidates")
        }
        try test("same-length-bytes-invalidate-and-output-writes-are-reapplied") {
            let source = WorldModule(identifier: "source", reads: [], writes: ["bytes"], after: []) { _, input in
                let changed = input.controls["changed"] == .flag(true)
                return WorldProposal(writes: ["bytes": .bytes(Data(changed ? [9, 8] : [1, 2])), "result": .integer(0)])
            }
            // Declare the reset above, so the cached result must overwrite it on every hit.
            let reset = WorldModule(identifier: "source", reads: source.reads, writes: ["bytes", "result"],
                after: [], run: source.run)
            let count = WorldModule.pure(identifier: "bytes", reads: ["bytes"], writes: ["result"],
                after: ["source"], controls: [], binding: implementation) { state, _ in
                guard case .bytes(let data) = try state.read("bytes") else { throw WorldFailure.invalid("bytes-required") }
                return ["result": .integer(data.reduce(Int64(0)) { $0 + Int64($1) })]
            }
            let w = try SharedWorld(schema: ["bytes": "bytes", "result": "i64"],
                initial: ["bytes": .bytes(Data()), "result": .integer(0)], modules: [reset, count], programHash: program)
            for (index, changed) in [false, false, true, true].enumerated() {
                _ = try w.step(input(UInt64(index + 1), ["changed": .flag(changed)]))
                try check(w.currentValues()["result"] == .integer(changed ? 17 : 3), "fresh exact bytes, reapplied result")
            }
            try check(w.reuseStats().evaluations == 2 && w.reuseStats().hits == 2, "byte-content keys")
        }
        try test("undeclared-state-or-control-access-rejects-without-commit") {
            let state = WorldModule.pure(identifier: "bad", reads: [], writes: [], after: [],
                controls: [], binding: implementation) { view, _ in _ = try view.read("seed"); return [:] }
            let controls = WorldModule.pure(identifier: "bad", reads: [], writes: [], after: [],
                controls: [], binding: implementation) { _, view in _ = try view.read("factor"); return [:] }
            for (module, error) in [(state, "undeclared-read"), (controls, "undeclared-control-read")] {
                let w = try world([module]); let before = try w.checkpoint()
                try rejects(.invalid(error)) { _ = try w.step(input(1, ["factor": .integer(4)])) }
                try check(try w.checkpoint() == before, "rollback")
                try check(w.reuseStats().entries == 0, "failed work is not cached")
            }
        }
        try test("undeclared-or-wrong-type-result-is-never-cached") {
            for (writes, error) in [(["seed": WorldValue.integer(7)], "undeclared-write"),
                                    (["result": WorldValue.flag(true)], "field-type")] {
                let module = WorldModule.pure(identifier: "bad", reads: [], writes: ["result"],
                    after: [], controls: [], binding: implementation) { _, _ in writes }
                let w = try world([module])
                try rejects(.invalid(error)) { _ = try w.step(input(1)) }
                try rejects(.invalid(error)) { _ = try w.step(input(1)) }
                try check(w.currentValues() == initial && w.reuseStats().entries == 0, "bad outputs not admitted")
            }
        }
        try test("throwing-kernels-remain-explicit-failures") {
            let module = WorldModule.pure(identifier: "fail", reads: [], writes: [], after: [],
                controls: [], binding: implementation) { _, _ in throw ReuseCheckError.fixture }
            let w = try world([module])
            for _ in 0..<2 { try rejects(.moduleFailed("fail")) { _ = try w.step(input(1)) } }
            try check(w.reuseStats().evaluations == 2 && w.reuseStats().entries == 0, "no failure entry")
        }
        try test("precommit-budget-abort-retains-safe-reuse-but-no-world-mutation") {
            var calls = 0, budgetChecks = 0
            let w = try world([kernel(called: { calls += 1 })]); let before = try w.checkpoint()
            try rejects(.budgetExhausted) {
                _ = try w.step(input(1), budget: { budgetChecks += 1; return budgetChecks == 1 })
            }
            try check(try w.checkpoint() == before, "no committed state or sequence")
            let receipt = try w.step(input(1), budget: { true })
            try check(calls == 1 && w.reuseStats().hits == 1 && receipt.budgetChecked, "retry reuses only pure work")
            try check(w.currentValues()["result"] == .integer(2), "retry applies result")
        }
        try test("warm-hits-still-obey-budget-before-execution") {
            let w = try world([kernel()]); _ = try w.step(input(1)); let before = try w.checkpoint()
            try rejects(.budgetExhausted) { _ = try w.step(input(2), budget: { false }) }
            try check(try w.checkpoint() == before, "no bypass on cached work")
            try check(w.reuseStats().hits == 0, "admission precedes lookup")
        }
        try test("capacity-eviction-and-oversize-fallback-preserve-results") {
            let a = WorldModule.pure(identifier: "a", reads: [], writes: ["seed"], after: [],
                controls: [], binding: implementation) { _, _ in ["seed": .integer(7)] }
            var one = WorldReuseLimits(); one.entries = 1
            let w = try world([a, kernel(after: ["a"])], reuse: one)
            for n in 1...2 { _ = try w.step(input(UInt64(n))) }
            try check(w.currentValues()["result"] == .integer(7), "evicted result recomputed")
            try check(w.reuseStats().entries == 1 && w.reuseStats().evictions == 3, "bounded LRU")
            var small = WorldReuseLimits(); small.payloadBytes = 1
            let oversized = try world([kernel()], reuse: small)
            for n in 1...2 { _ = try oversized.step(input(UInt64(n))) }
            try check(oversized.reuseStats().uncacheable == 2 && oversized.reuseStats().entries == 0, "no retained oversize entry")
            try check(oversized.currentValues()["result"] == .integer(2), "direct fallback still correct")
        }
        try test("each-world-owns-its-cache-and-restored-world-starts-cold") {
            let modules = [kernel()]; let a = try world(modules), b = try world(modules)
            _ = try a.step(input(1)); _ = try b.step(input(1))
            try check(a.reuseStats().hits == 0 && b.reuseStats().hits == 0, "no cross-world cache")
            let saved = try a.checkpoint()
            let restored = try SharedWorld.restore(saved, schema: schema, modules: modules, programHash: program)
            try check(restored.reuseStats() == WorldReuseStats(), "no cache or diagnostics in save")
            try check(try restored.step(input(2)) == a.step(input(2)), "cold restore matches warm world")
        }
        try test("kernel-binding-and-declared-controls-bind-checkpoint") {
            let w = try world([kernel()]); let saved = try w.checkpoint()
            try rejects(.invalid("checkpoint-binding")) {
                _ = try SharedWorld.restore(saved, schema: schema,
                    modules: [kernel(binding: String(repeating: "c", count: 64))], programHash: program)
            }
            let changed = WorldModule.pure(identifier: "multiply", reads: ["seed"], writes: ["result"],
                after: [], controls: ["factor", "new"], binding: implementation) { _, _ in [:] }
            try rejects(.invalid("checkpoint-binding")) {
                _ = try SharedWorld.restore(saved, schema: schema, modules: [changed], programHash: program)
            }
        }
        try test("normal-modules-always-run-even-when-input-values-repeat") {
            var calls = 0
            let module = WorldModule(identifier: "ordinary", reads: [], writes: ["result"], after: []) { _, input in
                calls += 1; return WorldProposal(writes: ["result": .integer(Int64(input.sequence))])
            }
            let w = try world([module]); _ = try w.step(input(1)); _ = try w.step(input(2))
            try check(calls == 2 && w.currentValues()["result"] == .integer(2), "sequence-dependent work retained")
            try check(w.reuseStats() == WorldReuseStats(), "no implicit purity")
        }
        try test("duplicate-input-does-not-execute-or-lookup-again") {
            let w = try world([kernel()]); _ = try w.step(input(1)); let stats = w.reuseStats()
            try check(try w.step(input(1)).replayed, "receipt replay")
            try check(w.reuseStats() == stats, "retry counters unchanged")
            try rejects(.invalid("changed-retry")) { _ = try w.step(input(1, ["factor": .integer(8)])) }
        }
        try test("invalid-configuration-and-overflow-remain-rejected") {
            let bad = kernel(binding: "not-a-hash")
            try rejects(.invalid("pure-declarations")) { _ = try world([bad]) }
            var limit = WorldReuseLimits(); limit.entries = -1
            try rejects(.invalid("reuse-limits")) { _ = try world([kernel()], reuse: limit) }
            let w = try world([kernel()])
            try rejects(.invalid("multiply-overflow")) { _ = try w.step(input(1, ["factor": .integer(Int64.max)])) }
            try check(w.reuseStats().entries == 0 && w.currentSequence() == 0, "overflow not cached or committed")
        }
        let output: [String: Any] = ["status": "PURE_REUSE_CORRECTNESS_ONLY", "checks": checked, "comparison": comparison,
            "passed": checked.count, "gameplayQualified": false, "phone10PercentQualified": false,
            "fps120Qualified": false, "fiveHourHeatQualified": false]
        let data = try JSONSerialization.data(withJSONObject: output, options: [.sortedKeys, .prettyPrinted])
        print(String(data: data, encoding: .utf8)!)
    }
}
