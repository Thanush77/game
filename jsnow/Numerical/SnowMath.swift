// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit

enum SnowError: Error, Equatable { case invalid(String), unsupported(String) }

struct SnowVector: Codable, Equatable {
    var x: Double, y: Double, z: Double
    static let zero = SnowVector(x: 0, y: 0, z: 0)
    var finite: Bool { x.isFinite && y.isFinite && z.isFinite }
    var length: Double { sqrt(x*x + y*y + z*z) }
    static func + (a: Self, b: Self) -> Self { Self(x: a.x+b.x, y: a.y+b.y, z: a.z+b.z) }
    static func - (a: Self, b: Self) -> Self { Self(x: a.x-b.x, y: a.y-b.y, z: a.z-b.z) }
    static func * (a: Self, b: Double) -> Self { Self(x: a.x*b, y: a.y*b, z: a.z*b) }
    func dot(_ b: Self) -> Double { x*b.x + y*b.y + z*b.z }
    func cross(_ b: Self) -> Self { Self(x: y*b.z-z*b.y, y: z*b.x-x*b.z, z: x*b.y-y*b.x) }
    func normalized() throws -> Self {
        let n = length
        guard finite && n.isFinite && n > 1e-12 else { throw SnowError.invalid("zero-or-invalid-vector") }
        return self * (1/n)
    }
    func rotated(yaw: Double) -> Self {
        let c = cos(yaw), s = sin(yaw)
        return Self(x: x*c+z*s, y: y, z: z*c-x*s)
    }
}

struct SnowCamera {
    var eye: SnowVector, target: SnowVector
    var fov: Double = .pi / 3, near: Double = 0.1, far: Double = 200
    func validate() throws {
        guard eye.finite && target.finite && fov.isFinite && (0.1...3).contains(fov),
              near.isFinite && far.isFinite && near >= 0.001 && far > near && far <= 1_000_000 else {
            throw SnowError.invalid("camera")
        }
        let f = try (target-eye).normalized()
        _ = try SnowVector(x: 0, y: 1, z: 0).cross(f).normalized()
    }
}

struct SnowVertex {
    var position: SnowVector
    var u: Double, v: Double
}

struct SnowMesh {
    var id: UInt32, vertices: [SnowVertex], indices: [Int]
}

struct SnowTexture {
    let width: Int, height: Int, rgba: [UInt8]
    init(width: Int, height: Int, rgba: [UInt8]) throws {
        guard (1...1024).contains(width), (1...1024).contains(height), rgba.count == width*height*4 else {
            throw SnowError.invalid("texture")
        }
        self.width = width; self.height = height; self.rgba = rgba
    }
}

struct SnowMaterial {
    var id: UInt32, tint: [UInt8], texture: SnowTexture
    func fingerprint() -> String {
        var hash = SHA256()
        hash.update(data: Data("jsnow-opaque-material-v1".utf8))
        for dimension in [texture.width,texture.height] {
            var value = UInt32(dimension).littleEndian
            withUnsafeBytes(of: &value) { hash.update(data: Data($0)) }
        }
        hash.update(data: Data(tint)); hash.update(data: Data(texture.rgba))
        return hash.finalize().map { String(format: "%02x",$0) }.joined()
    }
}

/// Owned scene assets only. Imported formats must be implemented and checked
/// explicitly; this repository does not identify opaque AAA assets automatically.
struct SnowAssets {
    let meshes: [UInt32: SnowMesh], materials: [UInt32: SnowMaterial]
    let materialFingerprints: [UInt32: String]
    init(meshes: [SnowMesh], materials: [SnowMaterial]) throws {
        guard !meshes.isEmpty && meshes.count <= 128 && !materials.isEmpty && materials.count <= 128,
              Set(meshes.map(\.id)).count == meshes.count, Set(materials.map(\.id)).count == materials.count else {
            throw SnowError.invalid("asset-identities")
        }
        for m in meshes {
            guard !m.vertices.isEmpty && m.vertices.count <= 100_000 && m.indices.count <= 300_000,
                  m.indices.count % 3 == 0, m.indices.allSatisfy({ m.vertices.indices.contains($0) }),
                  m.vertices.allSatisfy({ $0.position.finite && $0.position.length <= 1_000_000 &&
                      $0.u.isFinite && $0.v.isFinite && abs($0.u) <= 1_000_000 && abs($0.v) <= 1_000_000 }) else {
                throw SnowError.invalid("mesh")
            }
        }
        guard materials.allSatisfy({ material in material.tint.count == 4 && material.tint[3] == 255 &&
            stride(from: 3, to: material.texture.rgba.count, by: 4).allSatisfy({ material.texture.rgba[$0] == 255 }) }) else {
            throw SnowError.unsupported("only-opaque-materials")
        }
        self.meshes = Dictionary(uniqueKeysWithValues: meshes.map { ($0.id, $0) })
        self.materials = Dictionary(uniqueKeysWithValues: materials.map { ($0.id, $0) })
        self.materialFingerprints = Dictionary(uniqueKeysWithValues: materials.map { ($0.id,$0.fingerprint()) })
    }
    func validate(_ entity: SnowEntity) throws {
        guard meshes[entity.meshID] != nil && materials[entity.materialID] != nil else {
            throw SnowError.unsupported("missing-mesh-or-material")
        }
    }
}
