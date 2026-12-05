// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

enum SnowKind: String, Codable { case vehicle, obstacle }
struct SnowInput: Codable, Equatable {
    var throttle: Double = 0, steer: Double = 0
    func validate() throws {
        guard throttle.isFinite && steer.isFinite && abs(throttle) <= 1 && abs(steer) <= 1 else {
            throw SnowError.invalid("input")
        }
    }
}
struct SnowEntity: Codable, Equatable {
    let id: UInt32
    var kind: SnowKind
    var position: SnowVector, yaw: Double, velocity: SnowVector
    var halfExtents: SnowVector
    var meshID: UInt32, materialID: UInt32, health: Int
    var input = SnowInput()
    func validate() throws {
        try input.validate()
        guard position.finite && position.length <= 1_000_000 && velocity.finite && velocity.length <= 100,
              yaw.isFinite && abs(yaw) <= 1_000_000,
              halfExtents.finite && halfExtents.x > 0 && halfExtents.y > 0 && halfExtents.z > 0 &&
              halfExtents.x <= 100 && halfExtents.y <= 100 && halfExtents.z <= 100,
              (0...100).contains(health) else { throw SnowError.invalid("entity") }
    }
}
struct SnowContact: Codable, Hashable {
    let a: UInt32, b: UInt32
}
struct SnowSnapshot: Codable, Equatable {
    var format = "jsnow-owned-world-v1"
    let fixedDT: Double, tick: UInt64
    var entities: [SnowEntity], contacts: [SnowContact]
}
struct SnowRecordedInput: Codable {
    let tick: UInt64, entity: UInt32, input: SnowInput
}

/// Prototype ground-plane vehicle model, not a reconstruction of GTA physics.
/// One owner steps this world; all ordering is by stable entity ID. Floating
/// point determinism is qualified only on the same build/platform.
final class SnowWorld {
    let fixedDT: Double
    private(set) var tick: UInt64 = 0
    private var entities: [UInt32: SnowEntity] = [:]
    private var contacts = Set<SnowContact>()
    init(fixedDT: Double = 1/60) throws {
        guard fixedDT.isFinite && (1/240...1/30).contains(fixedDT) else { throw SnowError.invalid("timestep") }
        self.fixedDT = fixedDT
    }
    func add(_ entity: SnowEntity) throws {
        try entity.validate()
        guard entities[entity.id] == nil && entities.count < 512 else { throw SnowError.invalid("duplicate-or-full-entity") }
        entities[entity.id] = entity
    }
    func apply(_ id: UInt32, input: SnowInput) throws {
        try input.validate()
        guard var entity = entities[id], entity.kind == .vehicle else { throw SnowError.invalid("input-entity") }
        entity.input = input; entities[id] = entity
    }
    func entity(_ id: UInt32) throws -> SnowEntity {
        guard let entity = entities[id] else { throw SnowError.invalid("unknown-entity") }; return entity
    }
    func orderedEntities() -> [SnowEntity] { entities.values.sorted { $0.id < $1.id } }

    func step() throws {
        guard tick < UInt64.max else { throw SnowError.invalid("tick-overflow") }
        var next = orderedEntities()
        for i in next.indices where next[i].kind == .vehicle {
            var e = next[i]
            e.yaw += e.input.steer * fixedDT * 1.3
            if e.yaw > .pi { e.yaw -= 2 * .pi }; if e.yaw < -.pi { e.yaw += 2 * .pi }
            let forward = SnowVector(x: sin(e.yaw), y: 0, z: cos(e.yaw))
            let speed = max(-15, min(25, e.velocity.dot(forward) + e.input.throttle * 8 * fixedDT)) * (1 - 0.3*fixedDT)
            e.velocity = forward * speed; e.position = e.position + e.velocity * fixedDT
            try e.validate(); next[i] = e
        }
        var nextContacts = Set<SnowContact>()
        if next.count > 1 {
            for i in 0..<(next.count-1) { for j in (i+1)..<next.count {
                if next[i].kind == .obstacle && next[j].kind == .obstacle { continue }
                let delta = next[j].position-next[i].position
                let overlaps = next[i].halfExtents+next[j].halfExtents
                let px = overlaps.x-abs(delta.x), py = overlaps.y-abs(delta.y), pz = overlaps.z-abs(delta.z)
                guard px > 0 && py > 0 && pz > 0 else { continue }
                let pair = SnowContact(a: next[i].id, b: next[j].id); nextContacts.insert(pair)
                let wi: Double = next[i].kind == .vehicle ? 1 : 0
                let wj: Double = next[j].kind == .vehicle ? 1 : 0
                let sum = wi+wj
                let normal = px < pz ? SnowVector(x: delta.x >= 0 ? 1 : -1, y: 0, z: 0)
                                     : SnowVector(x: 0, y: 0, z: delta.z >= 0 ? 1 : -1)
                let penetration = min(px, pz)
                next[i].position = next[i].position-normal*(penetration*wi/sum)
                next[j].position = next[j].position+normal*(penetration*wj/sum)
                let closing = (next[j].velocity-next[i].velocity).dot(normal)
                if closing < 0 {
                    let impulse = -(1.2*closing)/sum
                    next[i].velocity = next[i].velocity-normal*(impulse*wi)
                    next[j].velocity = next[j].velocity+normal*(impulse*wj)
                }
                if !contacts.contains(pair) {
                    if wi > 0 { next[i].health = max(0, next[i].health-1) }
                    if wj > 0 { next[j].health = max(0, next[j].health-1) }
                }
            } }
        }
        for e in next { try e.validate() }
        entities = Dictionary(uniqueKeysWithValues: next.map { ($0.id, $0) })
        contacts = nextContacts; tick += 1
    }
    func snapshot() -> SnowSnapshot {
        SnowSnapshot(fixedDT: fixedDT, tick: tick, entities: orderedEntities(),
            contacts: contacts.sorted { $0.a == $1.a ? $0.b < $1.b : $0.a < $1.a })
    }
    func save() throws -> Data {
        let encoder = JSONEncoder(); encoder.outputFormatting = [.sortedKeys]
        return try encoder.encode(snapshot())
    }
    static func load(_ data: Data) throws -> SnowWorld {
        guard data.count <= 1_048_576 else { throw SnowError.invalid("save-size") }
        let s = try JSONDecoder().decode(SnowSnapshot.self, from: data)
        guard s.format == "jsnow-owned-world-v1" && s.entities.count <= 512 else { throw SnowError.unsupported("save-format") }
        let world = try SnowWorld(fixedDT: s.fixedDT)
        for e in s.entities { try world.add(e) }
        guard Set(s.contacts).count == s.contacts.count && s.contacts.allSatisfy({
            $0.a < $0.b && world.entities[$0.a] != nil && world.entities[$0.b] != nil
        }) else { throw SnowError.invalid("save-contacts") }
        world.tick = s.tick; world.contacts = Set(s.contacts)
        return world
    }
    func replay(_ events: [SnowRecordedInput], until endTick: UInt64) throws {
        guard endTick >= tick && endTick-tick <= 1_000_000 && events.count <= 100_000 else {
            throw SnowError.invalid("replay-limit")
        }
        var previous: (UInt64, UInt32)?
        for e in events {
            try e.input.validate()
            guard try entity(e.entity).kind == .vehicle else { throw SnowError.invalid("replay-entity") }
            guard e.tick >= tick && e.tick < endTick else { throw SnowError.invalid("replay-time") }
            if let p = previous, !(e.tick > p.0 || (e.tick == p.0 && e.entity > p.1)) { throw SnowError.invalid("replay-order") }
            previous = (e.tick, e.entity)
        }
        var i = 0
        while tick < endTick {
            while i < events.count && events[i].tick == tick { try apply(events[i].entity, input: events[i].input); i += 1 }
            try step()
        }
    }
}
