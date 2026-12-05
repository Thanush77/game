// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// Original fixture content. No commercial game file is read or reproduced.
enum SnowScene {
    static func assets() throws -> SnowAssets {
        let faces: [[SnowVector]] = [
            [.init(x: -1,y: -1,z: -1), .init(x: -1,y: 1,z: -1), .init(x: 1,y: 1,z: -1), .init(x: 1,y: -1,z: -1)],
            [.init(x: 1,y: -1,z: 1), .init(x: 1,y: 1,z: 1), .init(x: -1,y: 1,z: 1), .init(x: -1,y: -1,z: 1)],
            [.init(x: -1,y: -1,z: 1), .init(x: -1,y: 1,z: 1), .init(x: -1,y: 1,z: -1), .init(x: -1,y: -1,z: -1)],
            [.init(x: 1,y: -1,z: -1), .init(x: 1,y: 1,z: -1), .init(x: 1,y: 1,z: 1), .init(x: 1,y: -1,z: 1)],
            [.init(x: -1,y: 1,z: -1), .init(x: -1,y: 1,z: 1), .init(x: 1,y: 1,z: 1), .init(x: 1,y: 1,z: -1)],
            [.init(x: -1,y: -1,z: 1), .init(x: -1,y: -1,z: -1), .init(x: 1,y: -1,z: -1), .init(x: 1,y: -1,z: 1)]]
        var vertices: [SnowVertex] = [], indices: [Int] = []
        for face in faces {
            let base = vertices.count
            for (i,p) in face.enumerated() { vertices.append(SnowVertex(position: p, u: i >= 2 ? 1 : 0, v: i == 1 || i == 2 ? 1 : 0)) }
            indices += [base,base+1,base+2,base,base+2,base+3]
        }
        var checks: [UInt8] = []
        for y in 0..<16 { for x in 0..<16 {
            let c: UInt8 = (x/4+y/4)%2 == 0 ? 230 : 180; checks += [c,c,c,255]
        } }
        let checker = try SnowTexture(width: 16,height: 16,rgba: checks)
        let white = try SnowTexture(width: 1,height: 1,rgba: [255,255,255,255])
        let colors: [[UInt8]] = [[105,150,90,255],[75,82,90,255],[242,135,58,255],
            [69,163,207,255],[219,207,169,255],[111,131,163,255],[36,42,55,255]]
        return try SnowAssets(meshes: [SnowMesh(id: 1,vertices: vertices,indices: indices)],
            materials: colors.enumerated().map { SnowMaterial(id: UInt32($0.offset+1),tint: $0.element,
                texture: $0.offset == 0 || $0.offset >= 4 ? checker : white) })
    }
    static func entity(_ id: UInt32, _ kind: SnowKind, _ position: SnowVector,
                       _ extents: SnowVector, _ material: UInt32) -> SnowEntity {
        SnowEntity(id: id,kind: kind,position: position,yaw: 0,velocity: .zero,
            halfExtents: extents,meshID: 1,materialID: material,health: 100)
    }
    static func world() throws -> SnowWorld {
        let w = try SnowWorld()
        try w.add(entity(45,.vehicle,.init(x: -1.8,y: 0.65,z: 0),.init(x: 0.8,y: 0.55,z: 1.5),3))
        try w.add(entity(34,.vehicle,.init(x: 1.8,y: 0.65,z: 8),.init(x: 0.8,y: 0.55,z: 1.5),4))
        for i in 0..<8 {
            let x: Double = i%2 == 0 ? -9 : 9
            let h = Double(2+i%3)
            try w.add(entity(UInt32(100+i),.obstacle,.init(x: x,y: h,z: Double(i/2)*10-4),
                .init(x: 2.5,y: h,z: 2.8),UInt32(5+i%2)))
        }
        return w
    }
    static func renderEntities(_ world: SnowWorld) throws -> [SnowEntity] {
        var entities = world.orderedEntities()
        var used = Set(entities.map(\.id)), candidate = UInt32.max
        func visualID() throws -> UInt32 {
            while used.contains(candidate) {
                guard candidate > 0 else { throw SnowError.invalid("visual-ids-exhausted") }
                candidate -= 1
            }
            used.insert(candidate); return candidate
        }
        entities.append(entity(try visualID(),.obstacle,.init(x: 0,y: -0.15,z: 12),.init(x: 35,y: 0.1,z: 45),1))
        entities.append(entity(try visualID(),.obstacle,.init(x: 0,y: 0,z: 12),.init(x: 4.5,y: 0.03,z: 45),2))
        for e in world.orderedEntities() where e.kind == .vehicle {
            var cabin = entity(try visualID(),.obstacle,e.position+SnowVector(x: 0,y: 0.7,z: -0.2).rotated(yaw: e.yaw),
                .init(x: 0.65,y: 0.35,z: 0.7),7)
            cabin.yaw = e.yaw; entities.append(cabin)
        }
        return entities
    }
    static func camera(_ world: SnowWorld) throws -> SnowCamera {
        let p = try world.entity(45).position
        return SnowCamera(eye: p+SnowVector(x: 13,y: 10,z: -18),target: p+SnowVector(x: 0,y: 0,z: 6))
    }
}
