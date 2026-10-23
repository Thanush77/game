import XCTest
@testable import RuntimeCore

final class ArenaTests: XCTestCase {
    func testReplayIsExactAcrossSeedsAndObjectCounts() throws {
        for count in [0, 1, 180, 1000] {
            var level = ArenaLevel(); level.objectCount = count; level.seed = UInt64(count)
            var first = try ArenaSimulation(level: level), replay = try ArenaSimulation(level: level)
            for tick in 0..<600 {
                let input = ArenaInput(x: (tick * 37) % 2001 - 1000, y: (tick * 73) % 2001 - 1000)
                first.step(input); replay.step(input)
            }
            XCTAssertEqual(first.snapshot, replay.snapshot); XCTAssertEqual(first.snapshot.digest, replay.snapshot.digest)
        }
    }
    func testIndependentMovementAndCollisionReference() throws {
        var level = ArenaLevel(); level.objectCount = 0
        level.obstacles = [.init(x: 120, y: 30, width: 30, height: 150)]
        var sim = try ArenaSimulation(level: level)
        for _ in 0..<60 { sim.step(.init(x: 1000)) }
        XCTAssertEqual(sim.playerX, 105 * 256) // Next step at 110 would overlap wall at 120.
        XCTAssertEqual(sim.playerY, 80 * 256)
        for _ in 0..<100 { sim.step(.init(x: -1000, y: -1000)) }
        XCTAssertEqual(sim.playerX, 12 * 256); XCTAssertEqual(sim.playerY, 12 * 256)
    }
    func testCollectingAndHazardCooldownUseActualState() throws {
        var level = ArenaLevel(); level.objectCount = 1000; level.obstacles = []
        var sim = try ArenaSimulation(level: level)
        for tick in 0..<1800 { sim.step(.init(x: tick % 300 < 150 ? 1000 : -1000, y: tick % 600 < 300 ? 500 : -500)) }
        XCTAssertGreaterThan(sim.score, 0); XCTAssertGreaterThan(sim.hits, 0)
        XCTAssertLessThanOrEqual(sim.hits, 30)
        XCTAssertEqual(sim.bodies.filter { $0.collectible && !$0.active }.count, sim.score)
    }
    func testUntrustedLevelAndInputAreBounded() throws {
        for value in [-1, 100_001, Int.max] {
            var level = ArenaLevel(); level.objectCount = value; XCTAssertThrowsError(try ArenaSimulation(level: level))
        }
        var level = ArenaLevel(); level.obstacles = [.init(x: Int.max, y: 1, width: Int.max, height: 8)]
        XCTAssertThrowsError(try level.validate())
        let input = try JSONDecoder().decode(ArenaInput.self, from: Data("{\"x\":9223372036854775807,\"y\":-9223372036854775808}".utf8))
        var sim = try ArenaSimulation(); sim.step(input)
        XCTAssertEqual(sim.playerX, 85 * 256); XCTAssertEqual(sim.playerY, 75 * 256)
    }
    func testClockDoesNotRunUnboundedCatchupOrPausedTime() {
        var clock = ArenaClock()
        XCTAssertEqual(clock.consume(seconds: 1.0 / 120), 0)
        XCTAssertEqual(clock.consume(seconds: 1.0 / 120), 1)
        XCTAssertEqual(clock.consume(seconds: 10), 4); XCTAssertEqual(clock.droppedSteps, 596)
        clock.reset(); XCTAssertEqual(clock.consume(seconds: .nan), 0)
        XCTAssertEqual(clock.consume(seconds: .infinity), 0); XCTAssertEqual(clock.consume(seconds: -1), 0)
    }
    func testCellIndexMatchesIndependentBruteForceAtEdgesAndAcrossSeeds() throws {
        for seed in [0, 1, 42, 65_535] {
            var level = ArenaLevel(); level.objectCount = 3000; level.seed = UInt64(seed)
            let bodies = try ArenaSimulation(level: level).bodies
            let index = ArenaNeighborhood(bodies: bodies, width: level.width, height: level.height)
            for i in 0..<80 {
                let x = ((i * 97) % level.width) * 256, y = ((i * 37) % level.height) * 256, r = (i % 90) * 256
                let reference = bodies.indices.filter { j in
                    let dx = bodies[j].x - x, dy = bodies[j].y - y
                    return bodies[j].active && dx * dx + dy * dy <= r * r
                }
                XCTAssertEqual(index.neighbors(x: x, y: y, radius: r), reference)
            }
        }
    }
    func testDeltaRoundTripRejectsWrongBaselineAndCorruption() throws {
        var sim = try ArenaSimulation()
        for _ in 0..<20 {
            let base = sim.snapshot; sim.step(.init(x: 1000, y: -500)); let next = sim.snapshot
            let delta = try ArenaDelta.encode(base: base, next: next)
            XCTAssertEqual(try ArenaDelta.apply(delta, to: base), next)
            XCTAssertThrowsError(try ArenaDelta.apply(delta, to: next))
            var bad = delta; bad[bad.count - 1] ^= 1
            XCTAssertThrowsError(try ArenaDelta.apply(bad, to: base))
            for count in [0, 4, 131, 163, delta.count - 1] {
                XCTAssertThrowsError(try ArenaDelta.apply(Data(delta.prefix(count)), to: base))
            }
        }
    }
    func testDeltaNeutralFrameAndShapeMismatch() throws {
        let base = try ArenaSimulation().snapshot
        XCTAssertEqual(try ArenaDelta.apply(ArenaDelta.encode(base: base, next: base), to: base), base)
        var level = ArenaLevel(); level.objectCount = 0
        XCTAssertThrowsError(try ArenaDelta.encode(base: base, next: ArenaSimulation(level: level).snapshot))
    }
}
