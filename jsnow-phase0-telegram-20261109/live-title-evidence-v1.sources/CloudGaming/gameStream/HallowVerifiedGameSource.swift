// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit

/// A checksum-bound view of an existing Saved Messages upload. This is a
/// storage primitive, not a title adapter, translated program or Play permit.
///
/// The v1 index has whole-part hashes rather than block proofs. A subrange can
/// therefore be released only after reading and hashing every touched part.
/// Keep only the requested window in RAM; never assemble a whole game on disk.
/// TDLib may still keep its own downloaded file cache, outside this component.
@MainActor final class HallowVerifiedGameSource {
    enum Failure: Error, Equatable {
        case invalid, missingIntegrity, conflict, busy, shortRead
        case verificationLimit(required: Int64, allowed: Int64)
        case fileLimit(required: Int64, allowed: Int64)
    }

    struct Binding: Codable, Equatable, Sendable {
        let version: Int
        let owner: Int64
        let upload: String
        let game: String
        let catalogSHA256: String
        let indexSHA256: String
        let fileIndex: UInt32
        let path: String
        let fileSize: Int64
        let fileSHA256: String

        /// Stable preparation key. It binds the original descriptor and exact
        /// catalog/index, including the immutable Telegram part-message map.
        func identifier() throws -> String {
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.sortedKeys]
            return HallowGameIntegrity.hash(try encoder.encode(self))
        }
    }

    struct Receipt: Codable, Equatable, Sendable {
        let binding: Binding
        let offset: Int64
        let length: Int
        let verifiedPartIndices: [Int]
        let verifiedBytes: Int64
        let readCalls: Int
        /// True only when every part AND their concatenated file hash passed.
        let wholeFileSHA256Verified: Bool
    }

    struct VerifiedRange: Sendable {
        let bytes: Data
        let receipt: Receipt
    }

    nonisolated static let maximumRangeBytes = 8 * 1_048_576
    nonisolated static let defaultVerificationBytes: Int64 = 64 * 1_048_576
    nonisolated static let maximumVerificationBytes: Int64 = 512 * 1_048_576
    nonisolated static let maximumFileBytes = 64 * 1_048_576
    nonisolated private static let readBytes = 65_536

    // Fixture injection does not weaken the production entry point: open(client:)
    // always uses the existing authenticated TDLib metadata/range path. These
    // callbacks must preserve its current-account and exact-length guarantees.
    typealias LoadIntegrity = (HallowCatalogCommit) async throws -> HallowGameIntegrity
    typealias ReadRange = (HallowCatalogCommit, UInt32, Int64, Int) async throws -> Data
    private let commit: HallowCatalogCommit
    private let integrity: HallowGameIntegrity
    private let readRange: ReadRange
    private var reading = false

    static func open(commit: HallowCatalogCommit, client: HallowSavedCatalogClient) async throws -> HallowVerifiedGameSource {
        try await open(commit: commit, loadIntegrity: { try await client.loadIntegrity($0) },
                       readRange: { try await client.runtimeRange($0, file: $1, offset: $2, length: $3) })
    }

    static func open(commit: HallowCatalogCommit, loadIntegrity: LoadIntegrity,
                     readRange: @escaping ReadRange) async throws -> HallowVerifiedGameSource {
        try Task.checkCancellation()
        guard !commit.isSaveSnapshot, let reference = commit.integrity else { throw Failure.missingIntegrity }
        try reference.validate()
        let integrity = try await loadIntegrity(commit)
        try Task.checkCancellation()
        try integrity.matches(commit.inventory.value, uploadID: commit.id)
        let encoded = try integrity.encoded()
        guard encoded.count == reference.bytes,
              HallowGameIntegrity.hash(encoded) == reference.sha256 else { throw Failure.conflict }
        return HallowVerifiedGameSource(commit: commit, integrity: integrity, readRange: readRange)
    }

    private init(commit: HallowCatalogCommit, integrity: HallowGameIntegrity, readRange: @escaping ReadRange) {
        self.commit = commit
        self.integrity = integrity
        self.readRange = readRange
    }

    func binding(file index: UInt32, expectedFileSHA256: String) throws -> Binding {
        guard HallowGameIntegrity.digest(expectedFileSHA256),
              let file = integrity.files.first(where: { $0.index == index }) else { throw Failure.invalid }
        guard file.sha256 == expectedFileSHA256 else { throw Failure.conflict }
        return Binding(version: 1, owner: commit.owner, upload: commit.id, game: integrity.game,
                       catalogSHA256: commit.digest, indexSHA256: commit.integrity!.sha256,
                       fileIndex: index, path: file.path, fileSize: file.size, fileSHA256: file.sha256)
    }

    /// Caller supplies its expected original hash, normally from a supported
    /// title/profile or the bound intake descriptor. An unknown title can be
    /// inspected, but this method never makes it a supported or playable one.
    ///
    /// Limits are checked BEFORE payload reads. Larger parts require a deliberate
    /// larger cap or a future independently verified block-proof schema. Never
    /// bypass hashes by treating a downloaded prefix as a verified original.
    func verifiedRange(file index: UInt32, expectedFileSHA256: String, offset: Int64, length: Int,
                       verificationByteLimit: Int64 = HallowVerifiedGameSource.defaultVerificationBytes) async throws -> VerifiedRange {
        guard length > 0, length <= Self.maximumRangeBytes else { throw Failure.invalid }
        return try await readVerified(file: index, expectedFileSHA256: expectedFileSHA256,
            offset: offset, length: length, verificationByteLimit: verificationByteLimit)
    }

    /// Single-pass intake for a bounded original executable or other small
    /// file. Preparation can then parse the immutable bytes without repeatedly
    /// hashing its large Telegram part for each tiny PE metadata lookup.
    /// This is temporary RAM, not a persistent whole-game installation.
    func verifiedFile(file index: UInt32, expectedFileSHA256: String,
                      maximumFileBytes: Int = HallowVerifiedGameSource.maximumFileBytes,
                      verificationByteLimit: Int64 = HallowVerifiedGameSource.defaultVerificationBytes) async throws -> VerifiedRange {
        try Task.checkCancellation()
        let bound = try binding(file: index, expectedFileSHA256: expectedFileSHA256)
        guard maximumFileBytes > 0, maximumFileBytes <= Self.maximumFileBytes, bound.fileSize > 0 else { throw Failure.invalid }
        guard bound.fileSize <= Int64(maximumFileBytes) else {
            throw Failure.fileLimit(required: bound.fileSize, allowed: Int64(maximumFileBytes))
        }
        return try await readVerified(file: index, expectedFileSHA256: expectedFileSHA256,
            offset: 0, length: Int(bound.fileSize), verificationByteLimit: verificationByteLimit)
    }

    private func readVerified(file index: UInt32, expectedFileSHA256: String, offset: Int64, length: Int,
                              verificationByteLimit: Int64) async throws -> VerifiedRange {
        try Task.checkCancellation()
        let binding = try binding(file: index, expectedFileSHA256: expectedFileSHA256)
        guard offset >= 0, length > 0, length <= Self.maximumFileBytes,
              offset <= binding.fileSize, Int64(length) <= binding.fileSize - offset,
              verificationByteLimit > 0, verificationByteLimit <= Self.maximumVerificationBytes,
              let file = integrity.files.first(where: { $0.index == index }) else { throw Failure.invalid }
        guard !reading else { throw Failure.busy }

        let end = offset + Int64(length)
        let selected = file.parts.enumerated().filter { _, part in part.offset < end && part.offset + part.size > offset }
        let required = selected.reduce(Int64(0)) { $0 + $1.element.size }
        guard required <= verificationByteLimit else {
            throw Failure.verificationLimit(required: required, allowed: verificationByteLimit)
        }
        guard !selected.isEmpty else { throw Failure.invalid }

        reading = true
        defer { reading = false }
        let wholeFile = selected.count == file.parts.count
        var fileHash = SHA256(), result = Data(), verifiedBytes: Int64 = 0, calls = 0
        result.reserveCapacity(length)
        for (_, part) in selected {
            var partHash = SHA256(), at: Int64 = 0
            while at < part.size {
                try Task.checkCancellation()
                let count = Int(min(Int64(Self.readBytes), part.size - at))
                let logicalOffset = part.offset + at
                let bytes = try await readRange(commit, index, logicalOffset, count)
                try Task.checkCancellation()
                guard bytes.count == count else { throw Failure.shortRead }
                calls += 1
                partHash.update(data: bytes)
                if wholeFile { fileHash.update(data: bytes) }
                let lower = max(offset, logicalOffset), upper = min(end, logicalOffset + Int64(count))
                if lower < upper {
                    result.append(bytes.subdata(in: Int(lower - logicalOffset)..<Int(upper - logicalOffset)))
                }
                at += Int64(count)
                verifiedBytes += Int64(count)
            }
            guard Self.hex(partHash.finalize()) == part.sha256 else { throw Failure.conflict }
        }
        if wholeFile {
            guard Self.hex(fileHash.finalize()) == file.sha256 else { throw Failure.conflict }
        }
        try Task.checkCancellation()
        guard result.count == length else { throw Failure.shortRead }
        return VerifiedRange(bytes: result, receipt: Receipt(binding: binding, offset: offset, length: length,
            verifiedPartIndices: selected.map(\.offset), verifiedBytes: verifiedBytes, readCalls: calls,
            wholeFileSHA256Verified: wholeFile))
    }

    private static func hex(_ digest: SHA256.Digest) -> String {
        digest.map { String(format: "%02x", $0) }.joined()
    }
}
