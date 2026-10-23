import Foundation
import CryptoKit

/// Original HALLOW test game. All authoritative motion uses integer 1/256 pixels.
/// The signed native app executes this code; a downloaded level contains data only.
public struct ArenaLevel: Codable, Equatable, Sendable {
    public var schema = 1
    public var seed: UInt64 = 0x48414c4c4f57
    public var width = 1280
    public var height = 720
    public var objectCount = 180
    public var obstacles: [ArenaRect] = [
        .init(x: 280, y: 170, width: 110, height: 260),
        .init(x: 700, y: 350, width: 220, height: 60),
        .init(x: 960, y: 110, width: 70, height: 180)
    ]
    public init() {}
    public func validate() throws {
        guard schema == 1, (320...4096).contains(width), (180...4096).contains(height),
              (0...100_000).contains(objectCount), obstacles.count <= 256 else { throw ArenaError.invalidLevel }
        for r in obstacles {
            guard r.x >= 0, r.y >= 0, r.width >= 8, r.height >= 8,
                  r.x <= width - r.width, r.y <= height - r.height else { throw ArenaError.invalidLevel }
            // Keep the fixed player spawn clear.
            guard !r.intersects(x: 80, y: 80, radius: 12) else { throw ArenaError.invalidLevel }
        }
    }
}
public enum ArenaError: Error { case invalidLevel, incompatibleSnapshot }
public struct ArenaRect: Codable, Equatable, Sendable {
    public let x, y, width, height: Int
    public init(x: Int, y: Int, width: Int, height: Int) { self.x = x; self.y = y; self.width = width; self.height = height }
    public func intersects(x px: Int, y py: Int, radius: Int) -> Bool {
        px + radius > x && px - radius < x + width && py + radius > y && py - radius < y + height
    }
}
public struct ArenaInput: Codable, Equatable, Sendable {
    public let x, y: Int
    public init(x: Int = 0, y: Int = 0) { self.x = min(1000, max(-1000, x)); self.y = min(1000, max(-1000, y)) }
}
public struct ArenaBody: Codable, Equatable, Sendable {
    public var x, y, vx, vy: Int
    public var active: Bool
    public let collectible: Bool
}
public struct ArenaSnapshot: Codable, Equatable, Sendable {
    public let tick, playerX, playerY, score, hits, invulnerableUntil: Int
    public let bodies: [ArenaBody]
    public var digest: String {
        // Field order is explicit and independent of JSON encoder dictionary order.
        var data = Data()
        for value in [tick, playerX, playerY, score, hits, invulnerableUntil, bodies.count] { data.appendLE(value) }
        for b in bodies { for value in [b.x, b.y, b.vx, b.vy, b.active ? 1 : 0, b.collectible ? 1 : 0] { data.appendLE(value) } }
        return SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }
}
private extension Data {
    mutating func appendLE(_ value: Int) {
        var le = Int64(value).littleEndian
        Swift.withUnsafeBytes(of: &le) { append(contentsOf: $0) }
    }
}
public struct ArenaSimulation: Sendable {
    public static let unit = 256
    public let level: ArenaLevel
    public private(set) var tick = 0
    public private(set) var playerX = 80 * unit
    public private(set) var playerY = 80 * unit
    public private(set) var score = 0
    public private(set) var hits = 0
    public private(set) var bodies: [ArenaBody] = []
    private var invulnerableUntil = 0
    public init(level: ArenaLevel = .init()) throws {
        try level.validate(); self.level = level
        var rng = level.seed
        func next(_ max: Int) -> Int {
            rng = rng &* 6364136223846793005 &+ 1442695040888963407
            return Int((rng >> 32) % UInt64(max))
        }
        bodies.reserveCapacity(level.objectCount)
        for i in 0..<level.objectCount {
            bodies.append(.init(x: (20 + next(level.width - 40)) * Self.unit,
                                y: (20 + next(level.height - 40)) * Self.unit,
                                vx: next(385) - 192, vy: next(385) - 192,
                                active: true, collectible: i % 3 == 0))
        }
    }
    public var snapshot: ArenaSnapshot {
        .init(tick: tick, playerX: playerX, playerY: playerY, score: score, hits: hits,
              invulnerableUntil: invulnerableUntil, bodies: bodies)
    }
    public mutating func step(_ input: ArenaInput) {
        // Clamp again because synthesized Codable decoding does not call init.
        let dx = min(1000, max(-1000, input.x)) * 1280 / 1000
        let dy = min(1000, max(-1000, input.y)) * 1280 / 1000
        let radius = 12 * Self.unit
        let nx = min(level.width * Self.unit - radius, max(radius, playerX + dx))
        if !blocked(x: nx, y: playerY, radius: radius) { playerX = nx }
        let ny = min(level.height * Self.unit - radius, max(radius, playerY + dy))
        if !blocked(x: playerX, y: ny, radius: radius) { playerY = ny }
        tick += 1
        for i in bodies.indices where bodies[i].active {
            var b = bodies[i]
            b.x += b.vx; b.y += b.vy
            if b.x < 5 * Self.unit { b.x = 5 * Self.unit; b.vx = abs(b.vx) }
            if b.x > (level.width - 5) * Self.unit { b.x = (level.width - 5) * Self.unit; b.vx = -abs(b.vx) }
            if b.y < 5 * Self.unit { b.y = 5 * Self.unit; b.vy = abs(b.vy) }
            if b.y > (level.height - 5) * Self.unit { b.y = (level.height - 5) * Self.unit; b.vy = -abs(b.vy) }
            let x = b.x - playerX, y = b.y - playerY
            if x * x + y * y <= 17 * 17 * Self.unit * Self.unit {
                if b.collectible { b.active = false; score += 1 }
                else if tick >= invulnerableUntil { hits += 1; invulnerableUntil = tick + 60 }
            }
            bodies[i] = b
        }
    }
    private func blocked(x: Int, y: Int, radius: Int) -> Bool {
        level.obstacles.contains {
            x + radius > $0.x * Self.unit && x - radius < ($0.x + $0.width) * Self.unit &&
            y + radius > $0.y * Self.unit && y - radius < ($0.y + $0.height) * Self.unit
        }
    }
}

/// Fixed-step clock bounds catch-up after stalls and reports discarded time.
/// A pause discards its wall time; it never advances a game in the background.
public struct ArenaClock: Sendable {
    public private(set) var droppedSteps = 0
    private var accumulator = 0.0
    public init() {}
    public mutating func reset() { accumulator = 0 }
    public mutating func consume(seconds: Double) -> Int {
        guard seconds.isFinite, seconds > 0 else { return 0 }
        let safe = min(seconds, 3600)
        accumulator += safe * 60
        let whole = Int(accumulator + 1e-9)
        accumulator -= Double(whole)
        let count = min(4, whole)
        droppedSteps += whole - count
        return count
    }
}

/// A compact deterministic broad phase for repeated neighborhood queries.
/// Built once per state, it uses an array of cell heads and stable body links.
public struct ArenaNeighborhood: Sendable {
    private let columns, rows, cell: Int
    private var heads: [Int]
    private var links: [Int]
    private let bodies: [ArenaBody]
    public init(bodies: [ArenaBody], width: Int, height: Int) {
        cell = 64 * ArenaSimulation.unit
        columns = max(1, (width * ArenaSimulation.unit + cell - 1) / cell)
        rows = max(1, (height * ArenaSimulation.unit + cell - 1) / cell)
        self.bodies = bodies
        heads = Array(repeating: -1, count: columns * rows)
        links = Array(repeating: -1, count: bodies.count)
        for i in bodies.indices.reversed() where bodies[i].active {
            let c = min(columns - 1, max(0, bodies[i].x / cell))
            let r = min(rows - 1, max(0, bodies[i].y / cell))
            links[i] = heads[r * columns + c]; heads[r * columns + c] = i
        }
    }
    public func neighbors(x: Int, y: Int, radius: Int) -> [Int] {
        guard radius >= 0, radius <= 4096 * ArenaSimulation.unit,
              x >= 0, y >= 0, x <= columns * cell, y <= rows * cell else { return [] }
        let left = max(0, (x - radius) / cell), right = min(columns - 1, (x + radius) / cell)
        let top = max(0, (y - radius) / cell), bottom = min(rows - 1, (y + radius) / cell)
        guard left <= right, top <= bottom else { return [] }
        var result: [Int] = []
        for row in top...bottom { for col in left...right {
            var i = heads[row * columns + col]
            while i >= 0 {
                let dx = bodies[i].x - x, dy = bodies[i].y - y
                if dx * dx + dy * dy <= radius * radius { result.append(i) }
                i = links[i]
            }
        } }
        return result.sorted()
    }
}
