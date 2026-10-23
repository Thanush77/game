import Foundation

/// Baseline-bound snapshot deltas for a future hybrid renderer. This is a codec,
/// not an encrypted transport or a claim of remote execution.
public enum ArenaDelta {
    public enum Failure: Error { case incompatible, truncated, corrupt }
    public static func encode(base: ArenaSnapshot, next: ArenaSnapshot) throws -> Data {
        guard base.bodies.count == next.bodies.count, base.bodies.count <= 100_000 else { throw Failure.incompatible }
        var data = Data("HAD1".utf8)
        data.append(contentsOf: base.digest.utf8); data.append(contentsOf: next.digest.utf8)
        func put(_ n: Int) throws {
            guard let value = Int32(exactly: n) else { throw Failure.incompatible }
            var le = value.littleEndian
            Swift.withUnsafeBytes(of: &le) { data.append(contentsOf: $0) }
        }
        for n in [next.tick, next.playerX, next.playerY, next.score, next.hits, next.invulnerableUntil, next.bodies.count] { try put(n) }
        let changed = base.bodies.indices.filter { base.bodies[$0] != next.bodies[$0] }
        try put(changed.count)
        for i in changed {
            let b = next.bodies[i]
            for n in [i, b.x, b.y, b.vx, b.vy] { try put(n) }
            data.append((b.active ? 1 : 0) | (b.collectible ? 2 : 0))
        }
        return data
    }
    public static func apply(_ data: Data, to base: ArenaSnapshot) throws -> ArenaSnapshot {
        guard data.count >= 164, data.count <= 2_100_164, data.prefix(4) == Data("HAD1".utf8),
              String(data: data[4..<68], encoding: .utf8) == base.digest else { throw Failure.incompatible }
        let expected = String(data: data[68..<132], encoding: .utf8)
        var offset = 132
        func get() throws -> Int {
            guard offset <= data.count - 4 else { throw Failure.truncated }
            let bits = (0..<4).reduce(UInt32(0)) { $0 | UInt32(data[offset + $1]) << ($1 * 8) }
            offset += 4; return Int(Int32(bitPattern: bits))
        }
        let tick = try get(), x = try get(), y = try get(), score = try get(), hits = try get(), until = try get()
        let count = try get(), changed = try get()
        guard tick >= base.tick, score >= 0, hits >= 0, until >= 0,
              (0...1_048_576).contains(x), (0...1_048_576).contains(y),
              count == base.bodies.count, count <= 100_000, changed >= 0, changed <= count,
              data.count - offset == changed * 21 else { throw Failure.corrupt }
        var bodies = base.bodies, previous = -1
        for _ in 0..<changed {
            let index = try get(), bx = try get(), by = try get(), vx = try get(), vy = try get()
            let flags = data[offset]; offset += 1
            guard index > previous, index < count, flags <= 3,
                  (0...1_048_576).contains(bx), (0...1_048_576).contains(by),
                  (-192...192).contains(vx), (-192...192).contains(vy) else { throw Failure.corrupt }
            bodies[index] = .init(x: bx, y: by, vx: vx, vy: vy, active: flags & 1 != 0, collectible: flags & 2 != 0)
            previous = index
        }
        let result = ArenaSnapshot(tick: tick, playerX: x, playerY: y, score: score, hits: hits,
                                   invulnerableUntil: until, bodies: bodies)
        guard result.digest == expected else { throw Failure.corrupt }
        return result
    }
}
