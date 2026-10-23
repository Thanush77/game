import Foundation
import RuntimeCore

enum HallowLabBenchmarks {
    static func measure<T>(_ body: () throws -> T) rethrows -> (T, Double) {
        let before = ProcessInfo.processInfo.systemUptime
        let result = try body()
        return (result, (ProcessInfo.processInfo.systemUptime - before) * 1000)
    }
    static func median(_ values: [Double]) -> Double { values.sorted()[values.count / 2] }
    static func run() async throws -> Data {
        var simulation: [[String: Any]] = []
        for count in [180, 1_000, 10_000, 50_000, 100_000] {
            var level = ArenaLevel(); level.objectCount = count
            var sim = try ArenaSimulation(level: level), replay = try ArenaSimulation(level: level)
            var durations: [Double] = []
            for tick in 0..<180 {
                let input = ArenaInput(x: tick % 60 < 30 ? 1000 : -1000, y: 500)
                let (_, ms) = measure { sim.step(input) }; replay.step(input)
                if tick >= 60 { durations.append(ms) }
            }
            guard sim.snapshot == replay.snapshot else { throw ArenaError.incompatibleSnapshot }
            simulation.append(["objects": count, "measuredTicks": durations.count, "medianMs": median(durations),
                               "p95Ms": durations.sorted()[Int(Double(durations.count - 1) * 0.95)],
                               "worstMs": durations.max()!, "correct": true, "stateSHA256": sim.snapshot.digest])
        }
        var level = ArenaLevel(); level.objectCount = 10_000; level.width = 4096; level.height = 4096
        let bodies = try ArenaSimulation(level: level).bodies
        let queries = (0..<512).map { (x: ($0 * 97 % 4096) * 256, y: ($0 * 37 % 4096) * 256) }
        var bruteTimes: [Double] = [], indexedTimes: [Double] = []
        for sample in 0..<5 {
            func reference() -> [[Int]] {
                queries.map { q in bodies.indices.filter { i in
                    let dx = bodies[i].x - q.x, dy = bodies[i].y - q.y
                    return bodies[i].active && dx * dx + dy * dy <= 64 * 64 * 256 * 256
                } }
            }
            func indexed() -> [[Int]] {
                let index = ArenaNeighborhood(bodies: bodies, width: 4096, height: 4096)
                return queries.map { index.neighbors(x: $0.x, y: $0.y, radius: 64 * 256) }
            }
            let brute: ([[Int]], Double), fast: ([[Int]], Double)
            if sample % 2 == 0 { brute = measure(reference); fast = measure(indexed) }
            else { fast = measure(indexed); brute = measure(reference) }
            guard brute.0 == fast.0 else { throw ArenaError.incompatibleSnapshot }
            bruteTimes.append(brute.1); indexedTimes.append(fast.1)
        }
        var deltaResults: [[String: Any]] = []
        for count in [180, 10_000] {
            var level = ArenaLevel(); level.objectCount = count
            var sim = try ArenaSimulation(level: level); let base = sim.snapshot; sim.step(.init(x: 1000))
            let next = sim.snapshot
            let (json, jsonMs) = try measure { try JSONEncoder().encode(next) }
            let (delta, deltaMs) = try measure { try ArenaDelta.encode(base: base, next: next) }
            let (decoded, applyMs) = try measure { try ArenaDelta.apply(delta, to: base) }
            guard decoded == next else { throw ArenaError.incompatibleSnapshot }
            deltaResults.append(["objects": count, "jsonBytes": json.count, "deltaBytes": delta.count,
                                 "jsonEncodeMs": jsonMs, "deltaEncodeMs": deltaMs, "deltaApplyMs": applyMs,
                                 "bytesReductionRatio": Double(json.count) / Double(delta.count), "correct": true])
        }
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent("HallowBench-" + UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: directory) }
        let store = VerifiedDataPackageStore(root: directory)
        var files: [String: Data] = [:]
        for i in 0..<16 { files["asset\(i).bin"] = Data(repeating: UInt8(i), count: 262_144) }
        let (manifest, chunks) = try HallowDataManifest.make(packageID: "arena.bench", version: "1", files: files)
        let firstStart = ProcessInfo.processInfo.systemUptime
        let initial = try await store.install(manifest) { chunks[$0.sha256]! }
        let initialMs = (ProcessInfo.processInfo.systemUptime - firstStart) * 1000
        files["asset0.bin"]![0] = 99
        let (updated, patchChunks) = try HallowDataManifest.make(packageID: "arena.bench", version: "2", files: files)
        let patchStart = ProcessInfo.processInfo.systemUptime
        let patch = try await store.install(updated) { patchChunks[$0.sha256]! }
        let patchMs = (ProcessInfo.processInfo.systemUptime - patchStart) * 1000
        for path in files.keys {
            guard try await store.resource(path, packageID: "arena.bench") == files[path] else { throw DataPackageError.corruptResource }
        }
        let report: [String: Any] = [
            "schema": 1, "environment": HostMetrics.testEnvironment, "architecture": HostMetrics.architecture,
            "timestamp": ISO8601DateFormatter().string(from: Date()),
            "physicalMachines": 1, "scope": "Original native Swift CPU and local disk experiments; not iPhone/GTA/Telegram network measurements",
            "simulation": simulation,
            "neighborhood": ["objects": 10_000, "queries": 512, "pairedSamples": 5,
                             "bruteForceMs": bruteTimes, "indexBuildAndQueriesMs": indexedTimes,
                             "medianSpeedRatio": median(bruteTimes) / median(indexedTimes), "correct": true,
                             "integration": "Reusable prototype; default one-player loop retains the simpler linear scan"],
            "deltaSnapshots": deltaResults,
            "storage": ["fullResourceBytes": initial.resourceBytes, "initialFetchedBytes": initial.fetchedBytes,
                        "initialReusedBytes": initial.reusedBytes, "patchFetchedBytes": patch.fetchedBytes,
                        "patchReusedBytes": patch.reusedBytes, "initialInstallMs": initialMs, "patchInstallMs": patchMs,
                        "patchTrafficReductionRatio": Double(initial.resourceBytes) / Double(patch.fetchedBytes),
                        "correct": true, "transport": "In-memory fetch provider; verified local disk cache"],
            "metrics": ["footprintBytes": HostMetrics.sample().physicalFootprintBytes ?? 0, "thermal": HostMetrics.sample().thermalState]
        ]
        return try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys])
    }
}
