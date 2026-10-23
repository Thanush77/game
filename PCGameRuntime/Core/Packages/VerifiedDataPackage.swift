import Foundation
import CryptoKit

public struct HallowDataManifest: Codable, Equatable, Sendable {
    public static let maximumChunk = 65_536
    public struct Chunk: Codable, Equatable, Sendable { public let sha256: String; public let bytes: Int }
    public struct Resource: Codable, Equatable, Sendable {
        public let path: String
        public let bytes: Int
        public let sha256: String
        public let chunks: [Chunk]
    }
    public let schema: Int
    public let packageID, version, engine: String
    public let resources: [Resource]
    public init(packageID: String, version: String, engine: String = "hallow.arena.native.1", resources: [Resource]) {
        schema = 1; self.packageID = packageID; self.version = version; self.engine = engine; self.resources = resources
    }
    public func validate() throws {
        guard schema == 1, engine == "hallow.arena.native.1", Self.identifier(packageID), Self.identifier(version),
              !resources.isEmpty, resources.count <= 256 else { throw DataPackageError.invalidManifest }
        var paths = Set<String>(), total = 0
        for resource in resources {
            let parts = resource.path.split(separator: "/", omittingEmptySubsequences: false)
            guard resource.path.utf8.count <= 240, !parts.isEmpty,
                  parts.allSatisfy({ Self.identifier(String($0)) }),
                  ["json", "bin", "png", "wav"].contains((resource.path as NSString).pathExtension),
                  paths.insert(resource.path).inserted, (0...16_777_216).contains(resource.bytes),
                  Self.digest(resource.sha256), resource.chunks.count <= 256 else { throw DataPackageError.invalidManifest }
            var count = 0
            for chunk in resource.chunks {
                guard Self.digest(chunk.sha256), (1...Self.maximumChunk).contains(chunk.bytes) else { throw DataPackageError.invalidManifest }
                count += chunk.bytes
            }
            guard count == resource.bytes else { throw DataPackageError.invalidManifest }
            total += count
        }
        guard total <= 33_554_432 else { throw DataPackageError.invalidManifest }
        // Reject a file that is an ancestor of another file, before any writes.
        for path in paths { for other in paths where other != path {
            guard !other.hasPrefix(path + "/") else { throw DataPackageError.invalidManifest }
        } }
    }
    static func identifier(_ s: String) -> Bool {
        !s.isEmpty && s.count <= 100 && s != "." && s != ".." &&
        s.utf8.allSatisfy { (48...57).contains($0) || (97...122).contains($0) || $0 == 45 || $0 == 46 || $0 == 95 }
    }
    static func digest(_ s: String) -> Bool { s.utf8.count == 64 && s.utf8.allSatisfy { (48...57).contains($0) || (97...102).contains($0) } }
    public static func hash(_ data: Data) -> String { SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined() }
    public static func make(packageID: String, version: String, files: [String: Data]) throws -> (HallowDataManifest, [String: Data]) {
        var chunks: [String: Data] = [:], resources: [Resource] = []
        for path in files.keys.sorted() {
            let data = files[path]!
            guard data.count <= 16_777_216 else { throw DataPackageError.invalidManifest }
            var references: [Chunk] = []
            for offset in stride(from: 0, to: data.count, by: maximumChunk) {
                let chunk = data.subdata(in: offset..<min(data.count, offset + maximumChunk))
                let digest = hash(chunk); chunks[digest] = chunk
                references.append(.init(sha256: digest, bytes: chunk.count))
            }
            resources.append(.init(path: path, bytes: data.count, sha256: hash(data), chunks: references))
        }
        let manifest = Self(packageID: packageID, version: version, resources: resources)
        try manifest.validate(); return (manifest, chunks)
    }
}
public enum DataPackageError: Error { case invalidManifest, corruptChunk, corruptResource, versionConflict, noActiveVersion, notEnoughSpace }

/// A bounded data-only engine-resource installer. Completed chunks survive errors;
/// the active version changes only after every resource has been verified.
/// Hashes verify integrity against the supplied manifest, not publisher identity.
public actor VerifiedDataPackageStore {
    public struct Receipt: Codable, Sendable {
        public let packageID, version: String
        public let fetchedBytes, reusedBytes, resourceBytes: Int
    }
    public let root: URL
    public init(root: URL) { self.root = root }
    public func install(_ manifest: HallowDataManifest,
                        fetch: @Sendable (HallowDataManifest.Chunk) async throws -> Data) async throws -> Receipt {
        try manifest.validate(); try Task.checkCancellation()
        let fm = FileManager.default
        try fm.createDirectory(at: root, withIntermediateDirectories: true)
        let total = manifest.resources.reduce(0) { $0 + $1.bytes }
        if let available = try root.resourceValues(forKeys: [.volumeAvailableCapacityKey]).volumeAvailableCapacity,
           available < total * 2 + 1_048_576 { throw DataPackageError.notEnoughSpace }
        let chunkRoot = root.appendingPathComponent("chunks", isDirectory: true)
        try fm.createDirectory(at: chunkRoot, withIntermediateDirectories: true)
        let staging = root.appendingPathComponent("staging-" + UUID().uuidString, isDirectory: true)
        try fm.createDirectory(at: staging, withIntermediateDirectories: false)
        defer { try? fm.removeItem(at: staging) }
        var fetched = 0, reused = 0
        for resource in manifest.resources {
            var data = Data(); data.reserveCapacity(resource.bytes)
            for reference in resource.chunks {
                try Task.checkCancellation()
                let cache = chunkRoot.appendingPathComponent(reference.sha256)
                let chunk: Data
                if let found = try? Data(contentsOf: cache), found.count == reference.bytes,
                   HallowDataManifest.hash(found) == reference.sha256 {
                    chunk = found; reused += found.count
                } else {
                    chunk = try await fetch(reference)
                    try Task.checkCancellation()
                    guard chunk.count == reference.bytes, HallowDataManifest.hash(chunk) == reference.sha256 else { throw DataPackageError.corruptChunk }
                    try chunk.write(to: cache, options: .atomic); fetched += chunk.count
                }
                data.append(chunk)
            }
            guard data.count == resource.bytes, HallowDataManifest.hash(data) == resource.sha256 else { throw DataPackageError.corruptResource }
            let destination = staging.appendingPathComponent(resource.path)
            try fm.createDirectory(at: destination.deletingLastPathComponent(), withIntermediateDirectories: true)
            try data.write(to: destination, options: .atomic)
        }
        let encoder = JSONEncoder(); encoder.outputFormatting = [.sortedKeys]
        let encoded = try encoder.encode(manifest)
        try encoded.write(to: staging.appendingPathComponent("manifest.receipt"), options: .atomic)
        let versions = root.appendingPathComponent("installed/" + manifest.packageID, isDirectory: true)
        let destination = versions.appendingPathComponent(manifest.version, isDirectory: true)
        try fm.createDirectory(at: versions, withIntermediateDirectories: true)
        // Actor reentrancy permits another installation while a fetch is awaited.
        // Existing versions are immutable, and activation has no await boundary.
        if fm.fileExists(atPath: destination.path) {
            guard (try? Data(contentsOf: destination.appendingPathComponent("manifest.receipt"))) == encoded else { throw DataPackageError.versionConflict }
            // Repair corrupted installed resources only from the fully verified stage.
            for resource in manifest.resources {
                let path = destination.appendingPathComponent(resource.path)
                if (try? Data(contentsOf: path)).map(HallowDataManifest.hash) != resource.sha256 {
                    try fm.createDirectory(at: path.deletingLastPathComponent(), withIntermediateDirectories: true)
                    try Data(contentsOf: staging.appendingPathComponent(resource.path)).write(to: path, options: .atomic)
                }
            }
        } else { try fm.moveItem(at: staging, to: destination) }
        try Task.checkCancellation()
        try encoded.write(to: root.appendingPathComponent("active-" + manifest.packageID + ".json"), options: .atomic)
        return .init(packageID: manifest.packageID, version: manifest.version,
                     fetchedBytes: fetched, reusedBytes: reused, resourceBytes: total)
    }
    public func active(_ packageID: String) throws -> HallowDataManifest {
        guard HallowDataManifest.identifier(packageID) else { throw DataPackageError.invalidManifest }
        guard let data = try? Data(contentsOf: root.appendingPathComponent("active-" + packageID + ".json")) else { throw DataPackageError.noActiveVersion }
        let manifest = try JSONDecoder().decode(HallowDataManifest.self, from: data)
        try manifest.validate()
        guard manifest.packageID == packageID else { throw DataPackageError.invalidManifest }
        return manifest
    }
    public func resource(_ path: String, packageID: String) throws -> Data {
        let manifest = try active(packageID)
        guard let resource = manifest.resources.first(where: { $0.path == path }) else { throw DataPackageError.invalidManifest }
        let url = root.appendingPathComponent("installed/\(packageID)/\(manifest.version)/\(path)")
        let data = try Data(contentsOf: url)
        guard data.count == resource.bytes, HallowDataManifest.hash(data) == resource.sha256 else { throw DataPackageError.corruptResource }
        return data
    }
    public func activate(packageID: String, version: String) throws {
        guard HallowDataManifest.identifier(packageID), HallowDataManifest.identifier(version) else { throw DataPackageError.invalidManifest }
        let base = root.appendingPathComponent("installed/\(packageID)/\(version)")
        let encoded = try Data(contentsOf: base.appendingPathComponent("manifest.receipt"))
        let manifest = try JSONDecoder().decode(HallowDataManifest.self, from: encoded)
        try manifest.validate()
        guard manifest.packageID == packageID, manifest.version == version else { throw DataPackageError.invalidManifest }
        for r in manifest.resources {
            let data = try Data(contentsOf: base.appendingPathComponent(r.path))
            guard data.count == r.bytes, HallowDataManifest.hash(data) == r.sha256 else { throw DataPackageError.corruptResource }
        }
        try encoded.write(to: root.appendingPathComponent("active-" + packageID + ".json"), options: .atomic)
    }
}
