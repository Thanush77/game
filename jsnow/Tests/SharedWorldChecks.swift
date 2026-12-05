// SPDX-License-Identifier: GPL-3.0-or-later
// Owned development fixtures: not game-derived rules, gameplay or FPS tests.
import Foundation
import CryptoKit

private enum CheckError: Error { case assertion(String), fixture }
private func check(_ value: Bool, _ message: String) throws {
    if !value { throw CheckError.assertion(message) }
}
private func rejects(_ expected: WorldFailure? = nil, _ action: () throws -> Void) throws {
    do { try action() }
    catch let failure as WorldFailure {
        if let expected = expected { try check(expected == failure, "wrong failure: \(failure)") }
        return
    }
    throw CheckError.assertion("expected explicit failure")
}
private let program = String(repeating: "a", count: 64)
private let schema = ["car/x": "i64", "npc/health": "i64", "weather/wet": "bool", "save/opaque": "bytes"]
private let initial: [String: WorldValue] = ["car/x": .integer(0), "npc/health": .integer(100),
    "weather/wet": .flag(false), "save/opaque": .bytes(Data([0, 255]))]

private func modules(failCollision: Bool = false) -> [WorldModule] {
    [WorldModule(identifier: "car", reads: ["car/x"], writes: ["car/x"], after: []) { state, input in
        guard case let .integer(delta) = input.controls["move"] else { throw WorldFailure.invalid("move-required") }
        let (x, overflow) = try state.integer("car/x").addingReportingOverflow(delta)
        if overflow { throw WorldFailure.invalid("fixture-coordinate-overflow") }
        return WorldProposal(writes: ["car/x": .integer(x)])
    }, WorldModule(identifier: "collision", reads: ["car/x", "npc/health"], writes: ["npc/health"], after: ["car"]) { state, _ in
        if failCollision { throw CheckError.fixture }
        if try state.integer("car/x") == 3 {
            return WorldProposal(writes: ["npc/health": .integer(max(0, try state.integer("npc/health") - 10))],
                effects: [WorldEffect(kind: "contact", payload: Data([3]))])
        }
        return WorldProposal(writes: [:])
    }, WorldModule(identifier: "weather", reads: [], writes: ["weather/wet"], after: []) { _, input in
        WorldProposal(writes: ["weather/wet": .flag(input.sequence % 2 == 0)])
    }]
}
private func world(_ configured: [WorldModule]? = nil, limits: WorldLimits = WorldLimits()) throws -> SharedWorld {
    try SharedWorld(schema: schema, initial: initial, modules: configured ?? modules(), programHash: program, limits: limits)
}
private func input(_ n: UInt64, _ delta: Int64 = 1) -> WorldInput {
    WorldInput(sequence: n, controls: ["move": .integer(delta)])
}

@main struct SharedWorldChecks {
    static func main() throws {
        var checked: [String] = []
        func test(_ label: String, _ body: () throws -> Void) throws {
            try body(); checked.append(label)
        }
        try test("ordered-modules-read-updated-state") {
            let w = try world()
            _ = try w.step(input(1)); _ = try w.step(input(2))
            let r = try w.step(input(3))
            try check(w.currentValues()["car/x"] == .integer(3), "position")
            try check(w.currentValues()["npc/health"] == .integer(90), "collision sees new position")
            try check(r.newEffects.count == 1 && !r.budgetChecked, "effect and honest budget flag")
        }
        try test("duplicate-input-is-not-applied-or-emitted-again") {
            let w = try world(); let r = try w.step(input(1, 3)); let repeated = try w.step(input(1, 3))
            try check(repeated.replayed && repeated.newEffects.isEmpty && repeated.afterHash == r.afterHash,
                      "deduplicated state/effects")
            try check(w.currentValues()["npc/health"] == .integer(90), "no repeated damage")
            try rejects(.invalid("changed-retry")) { _ = try w.step(input(1, 4)) }
        }
        try test("failed-dependent-module-rolls-back-earlier-writes") {
            let w = try world(modules(failCollision: true)); let hash = try w.stateHash()
            try rejects(.moduleFailed("collision")) { _ = try w.step(input(1, 3)) }
            try check(w.currentSequence() == 0 && (try w.stateHash()) == hash, "atomic rollback")
        }
        try test("unrelated-module-order-is-deterministic") {
            let a = try world(), b = try world(Array(modules().reversed()))
            for n in 1...6 { try check(try a.step(input(UInt64(n))) == b.step(input(UInt64(n))), "same trace") }
        }
        try test("unsequenced-read-write-conflict-is-rejected") {
            let m = WorldModule(identifier: "read", reads: ["car/x"], writes: [], after: []) { _, _ in WorldProposal(writes: [:]) }
            try rejects(.invalid("unordered-state-hazard")) { _ = try world(modules() + [m]) }
        }
        try test("double-writer-needs-explicit-order") {
            let m = WorldModule(identifier: "write", reads: [], writes: ["car/x"], after: []) { _, _ in WorldProposal(writes: [:]) }
            try rejects(.invalid("unordered-state-hazard")) { _ = try world(modules() + [m]) }
        }
        try test("cycles-and-unknown-dependencies-stop") {
            let a = WorldModule(identifier: "a", reads: [], writes: [], after: ["b"]) { _, _ in WorldProposal(writes: [:]) }
            let b = WorldModule(identifier: "b", reads: [], writes: [], after: ["a"]) { _, _ in WorldProposal(writes: [:]) }
            try rejects(.invalid("dependency-cycle")) { _ = try world([a, b]) }
            try rejects(.invalid("dependency")) { _ = try world([a]) }
        }
        try test("undeclared-read-and-write-rollback") {
            let a = WorldModule(identifier: "bad", reads: [], writes: [], after: []) { view, _ in
                _ = try view.read("car/x"); return WorldProposal(writes: [:])
            }
            let b = WorldModule(identifier: "bad", reads: [], writes: [], after: []) { _, _ in
                WorldProposal(writes: ["car/x": .integer(4)])
            }
            for (m, code) in [(a, "undeclared-read"), (b, "undeclared-write")] {
                let w = try world([m]); let hash = try w.stateHash()
                try rejects(.invalid(code)) { _ = try w.step(input(1)) }
                try check(try w.stateHash() == hash, "unchanged")
            }
        }
        try test("field-types-and-control-types-are-exact") {
            let m = WorldModule(identifier: "bad", reads: [], writes: ["car/x"], after: []) { _, _ in
                WorldProposal(writes: ["car/x": .flag(true)])
            }
            let w = try world([m])
            try rejects(.invalid("field-type")) { _ = try w.step(input(1)) }
            try rejects(.invalid("control-type")) { _ = try w.step(WorldInput(sequence: 1, controls: ["blob": .bytes(Data())])) }
        }
        try test("missing-and-out-of-order-controls-stop") {
            let w = try world()
            try rejects(.invalid("input")) { _ = try w.step(input(0)) }
            try rejects(.invalid("sequence-gap")) { _ = try w.step(input(2)) }
            try rejects(.invalid("move-required")) { _ = try w.step(WorldInput(sequence: 1, controls: [:])) }
        }
        try test("checkpoint-restores-original-state-and-next-transition") {
            let w = try world(); _ = try w.step(input(1, 2))
            let data = try w.checkpoint()
            let restored = try SharedWorld.restore(data, schema: schema, modules: modules(), programHash: program)
            try check(restored.currentValues() == w.currentValues(), "all scalar kinds")
            try check(try restored.step(input(2)) == w.step(input(2)), "same successor")
            try rejects(.invalid("retry-window")) { _ = try restored.step(input(1, 2)) }
        }
        try test("checkpoint-corruption-and-unknown-fields-stop") {
            let data = try world().checkpoint()
            var bytes = Array(data); bytes[bytes.count / 2] ^= 1
            try rejects { _ = try SharedWorld.restore(Data(bytes), schema: schema, modules: modules(), programHash: program) }
            var object = try JSONSerialization.jsonObject(with: data) as! [String: Any]
            object["unknown"] = true
            let bad = try JSONSerialization.data(withJSONObject: object, options: [.sortedKeys, .withoutEscapingSlashes])
            try rejects(.invalid("noncanonical-checkpoint")) { _ = try SharedWorld.restore(bad, schema: schema, modules: modules(), programHash: program) }
        }
        try test("checkpoint-binding-and-duplicate-json-keys-stop") {
            let data = try world().checkpoint()
            try rejects(.invalid("checkpoint-binding")) { _ = try SharedWorld.restore(data, schema: schema,
                modules: modules(), programHash: String(repeating: "b", count: 64)) }
            var text = String(data: data, encoding: .utf8)!
            text.insert(contentsOf: "\"sha256\":\"duplicate\",", at: text.index(after: text.startIndex))
            try rejects { _ = try SharedWorld.restore(Data(text.utf8), schema: schema, modules: modules(), programHash: program) }
        }
        try test("bounded-retry-history") {
            var limits = WorldLimits(); limits.duplicateWindow = 2
            let w = try world(limits: limits)
            for n in 1...3 { _ = try w.step(input(UInt64(n))) }
            try rejects(.invalid("retry-window")) { _ = try w.step(input(1)) }
            try check(try w.step(input(2)).replayed, "recent retry")
        }
        try test("blob-and-effect-limits-rollback") {
            var limits = WorldLimits(); limits.blobBytes = 2; limits.effectBytes = 1
            let blob = WorldModule(identifier: "blob", reads: [], writes: ["save/opaque"], after: []) { _, _ in
                WorldProposal(writes: ["save/opaque": .bytes(Data([1, 2, 3]))])
            }
            let fx = WorldModule(identifier: "fx", reads: [], writes: ["car/x"], after: []) { _, _ in
                WorldProposal(writes: ["car/x": .integer(7)], effects: [WorldEffect(kind: "sound", payload: Data([1, 2]))])
            }
            for (m, code) in [(blob, "blob-limit"), (fx, "effect-limit")] {
                let w = try world([m], limits: limits)
                try rejects(.invalid(code)) { _ = try w.step(input(1)) }
                try check(w.currentValues() == initial, "no partial writes")
            }
        }
        try test("budget-abort-retains-input-for-retry") {
            let w = try world(); var checks = 0
            try rejects(.budgetExhausted) { _ = try w.step(input(1, 3), budget: { checks += 1; return checks < 2 }) }
            try check(w.currentValues() == initial && w.currentSequence() == 0, "deferred input unchanged")
            let r = try w.step(input(1, 3), budget: { true })
            try check(r.budgetChecked && !r.replayed && r.newEffects.count == 1, "fresh successful retry")
        }
        try test("final-budget-check-can-reject-computed-proposals") {
            let w = try world(); var checks = 0
            try rejects(.budgetExhausted) { _ = try w.step(input(1), budget: { checks += 1; return checks <= 3 }) }
            try check(w.currentValues() == initial, "precommit budget rollback")
        }
        try test("cpu-policy-distinguishes-whole-logical-cpu-from-one-core") {
            let s = WorldCPUSample(uptimeSeconds: 10, processCPUSeconds: 1, logicalCPUCount: 6)
            let low = try WorldCPUUsage.evaluate(start: s, end: WorldCPUSample(uptimeSeconds: 11,
                processCPUSeconds: 1.5, logicalCPUCount: 6))
            let high = try WorldCPUUsage.evaluate(start: s, end: WorldCPUSample(uptimeSeconds: 11,
                processCPUSeconds: 1.7, logicalCPUCount: 6))
            try check(low.allowsWork && abs(low.percentOfLogicalCPUTime - 8.333333333) < 0.00001, "normalized CPU")
            try check(!high.allowsWork, "over 10 percent")
        }
        try test("cpu-missing-regressed-stale-or-nonfinite-samples-stop") {
            let s = WorldCPUSample(uptimeSeconds: 10, processCPUSeconds: 1, logicalCPUCount: 6)
            let bad = [WorldCPUSample(uptimeSeconds: 10, processCPUSeconds: 1, logicalCPUCount: 6),
                WorldCPUSample(uptimeSeconds: 13, processCPUSeconds: 1, logicalCPUCount: 6),
                WorldCPUSample(uptimeSeconds: 11, processCPUSeconds: 0, logicalCPUCount: 6),
                WorldCPUSample(uptimeSeconds: 11, processCPUSeconds: 1, logicalCPUCount: 4),
                WorldCPUSample(uptimeSeconds: .nan, processCPUSeconds: 1, logicalCPUCount: 6)]
            for sample in bad { try rejects { _ = try WorldCPUUsage.evaluate(start: s, end: sample) } }
        }
        try test("public-process-cpu-accounting-is-available-on-test-host") {
            let sample = try WorldCPUSample.capture()
            try check(sample.uptimeSeconds > 0 && sample.processCPUSeconds >= 0 && sample.logicalCPUCount > 0, "host sample")
        }
        let report: [String: Any] = ["status": "NATIVE_SHARED_WORLD_COMPONENT_CHECKED_NOT_GAMEPLAY",
            "checks": checked, "checkCount": checked.count, "executedOn": "development Mac CPU",
            "phoneUsed": false, "gamePayloadUsed": false, "rendererImplemented": false,
            "phone10PercentQualified": false, "fps120Qualified": false, "fiveHourHeatQualified": false]
        print(String(data: try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys]), encoding: .utf8)!)
    }
}
