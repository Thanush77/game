// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit

struct SnowPackageIndex: Codable {
    let supportedFormat: String, sourceSHA256: String, bytes: Int, entityIDs: [UInt32]
    let meshIDs: [UInt32], materialIDs: [UInt32]
}
enum SnowIngestion {
    /// The sole supported package is the original fixture's bounded world JSON,
    /// referring to its built-in assets. Arbitrary Windows/AAA formats are stops.
    static func inspect(_ data: Data, assets: SnowAssets) throws -> (SnowWorld, SnowPackageIndex) {
        let world = try SnowWorld.load(data)
        let entities = world.orderedEntities()
        for e in entities { try assets.validate(e) }
        return (world, SnowPackageIndex(supportedFormat: "jsnow-owned-world-v1",
            sourceSHA256: SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined(),
            bytes: data.count, entityIDs: entities.map(\.id), meshIDs: Set(entities.map(\.meshID)).sorted(),
            materialIDs: Set(entities.map(\.materialID)).sorted()))
    }
}

protocol SnowStorageAdapter {
    func put(_ data: Data, key: String) throws
    func get(_ key: String) throws -> Data
}
final class SnowMemoryStorage: SnowStorageAdapter {
    private var blobs: [String: Data] = [:]
    func put(_ data: Data, key: String) throws {
        guard !key.isEmpty && key.utf8.count <= 64 && data.count <= 1_048_576 &&
            (blobs[key] != nil || blobs.count < 8) else { throw SnowError.invalid("storage-limit") }
        blobs[key] = data
    }
    func get(_ key: String) throws -> Data {
        guard let value = blobs[key] else { throw SnowError.invalid("storage-key") }; return value
    }
}
protocol SnowInputTransport { func receive() throws -> [SnowRecordedInput] }
protocol SnowOutputTransport { func present(width: Int, height: Int, rgba: [UInt8]) throws }
