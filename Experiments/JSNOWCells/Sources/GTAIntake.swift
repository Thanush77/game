// Read-only bridge from the creator's existing GTA Telegram manifest to the new
// stored-view HALLOW. These checks do not make a title playable.
import Foundation
import CoreFoundation
import CryptoKit

enum GTAIntakeError: Error, LocalizedError {
    case invalid(String)
    var errorDescription: String? { if case let .invalid(s) = self { return s }; return nil }
}

struct GTAStoredManifest: Codable {
    struct Part: Codable { let offset: Int64; let size: Int64; let message: Int64 }
    struct File: Codable { let index: UInt32; let path: String; let size: Int64; let parts: [Part] }
    let version: Int
    let game: String
    let chat: Int64
    let files: [File]

    static func decode(_ data: Data) throws -> GTAStoredManifest {
        guard data.count <= 1_048_576 else { throw GTAIntakeError.invalid("Manifest exceeds 1 MiB") }
        let m = try JSONDecoder().decode(GTAStoredManifest.self, from: data)
        guard m.version == 1, m.game == "GTA5", m.chat > 0,
              !m.files.isEmpty, m.files.count <= 10_000 else { throw GTAIntakeError.invalid("Unsupported GTA manifest") }
        var names = Set<String>(), indices = Set<UInt32>(), messages = Set<Int64>()
        for f in m.files {
            let pieces = f.path.split(separator: "/", omittingEmptySubsequences: false)
            guard !f.path.isEmpty, f.path.utf8.count <= 1024, !f.path.contains("\\"), !f.path.contains(":"),
                  !f.path.unicodeScalars.contains(where: { $0.value < 32 || $0.value == 127 }),
                  pieces.allSatisfy({ !$0.isEmpty && $0 != "." && $0 != ".." }),
                  names.insert(f.path.lowercased()).inserted, indices.insert(f.index).inserted,
                  f.size >= 0, f.size <= 8 * 1_073_741_824, f.parts.count <= 10_000 else {
                throw GTAIntakeError.invalid("Invalid or duplicated GTA file path/size/index")
            }
            var end: Int64 = 0
            for p in f.parts {
                guard p.offset == end, p.size > 0, p.size <= 2_000 * 1_048_576,
                      p.size <= f.size - end, p.message > 0,
                      messages.insert(p.message).inserted, messages.count <= 10_000 else {
                    throw GTAIntakeError.invalid("Invalid, incomplete or overlapping GTA parts")
                }
                end += p.size
            }
            guard end == f.size else { throw GTAIntakeError.invalid("Incomplete GTA upload: \(f.path)") }
        }
        return m
    }
}

/// A small source range, not a whole multi-gigabyte archive download. Offsets
/// refer to the logical game file; slices resolve them to its Telegram parts.
struct GTAReadRange: Codable {
    let id: String
    let path: String
    let offset: Int64
    let length: Int64

    struct Slice {
        let part: GTAStoredManifest.Part
        let offset: Int64
        let length: Int64
    }

    static func validate(_ ranges: [GTAReadRange], manifest: GTAStoredManifest) throws {
        guard !ranges.isEmpty, ranges.count <= 128 else { throw GTAIntakeError.invalid("Range request count exceeds bound") }
        var ids = Set<String>(), total: Int64 = 0
        for r in ranges {
            guard !r.id.isEmpty, r.id.utf8.count <= 64,
                  r.id.utf8.allSatisfy({ (48...57).contains($0) || (65...90).contains($0) || (97...122).contains($0) || $0 == 45 || $0 == 95 }),
                  ids.insert(r.id).inserted,
                  let file = manifest.files.first(where: { $0.path == r.path }),
                  r.offset >= 0, r.offset <= file.size, r.length > 0,
                  r.length <= 8 * 1_048_576, r.length <= file.size - r.offset else {
                throw GTAIntakeError.invalid("Invalid, unknown or oversized GTA source range")
            }
            total += r.length
            guard total <= 32 * 1_048_576 else { throw GTAIntakeError.invalid("Range request exceeds 32 MiB") }
        }
    }

    func slices(in file: GTAStoredManifest.File) throws -> [Slice] {
        guard file.path == path, offset >= 0, offset <= file.size, length > 0,
              length <= 8 * 1_048_576, length <= file.size - offset else {
            throw GTAIntakeError.invalid("Range does not belong to file")
        }
        let end = offset + length
        let result = file.parts.compactMap { part -> Slice? in
            let low = max(offset, part.offset), high = min(end, part.offset + part.size)
            return high > low ? Slice(part: part, offset: low - part.offset, length: high - low) : nil
        }
        guard result.reduce(Int64(0), { $0 + $1.length }) == length else { throw GTAIntakeError.invalid("Range has missing source parts") }
        return result
    }
}

enum GTAIntakeValidation {
    static func integer(_ value: Any?) throws -> Int64 {
        if let n = value as? NSNumber, CFGetTypeID(n) != CFBooleanGetTypeID(),
           !["f", "d"].contains(String(cString: n.objCType)), let v = Int64(n.stringValue) { return v }
        if let s = value as? String, let v = Int64(s), String(v) == s { return v }
        throw GTAIntakeError.invalid("Expected an integer Telegram field")
    }

    static func documents(_ reply: [String: Any], parts: [GTAStoredManifest.Part], chat: Int64) throws -> [Int64: [String: Any]] {
        guard !parts.isEmpty, parts.count <= 100, Set(parts.map { $0.message }).count == parts.count,
              parts.allSatisfy({ $0.message > 0 && $0.size > 0 }),
              reply["@type"] as? String == "messages", let list = reply["messages"] as? [Any], list.count == parts.count else {
            throw GTAIntakeError.invalid("Telegram did not resolve the selected message set")
        }
        let expected = Dictionary(uniqueKeysWithValues: parts.map { ($0.message, $0.size) })
        var result: [Int64: [String: Any]] = [:]
        for value in list {
            guard let message = value as? [String: Any],
                  try integer(message["chat_id"]) == chat,
                  let content = message["content"] as? [String: Any], content["@type"] as? String == "messageDocument",
                  let document = content["document"] as? [String: Any], let file = document["document"] as? [String: Any] else {
                throw GTAIntakeError.invalid("A GTA message is missing or is not the owner's document")
            }
            let id = try integer(message["id"])
            guard let bytes = expected[id], result[id] == nil, try integer(file["size"]) == bytes,
                  try integer(file["id"]) > 0 else { throw GTAIntakeError.invalid("GTA document identity or size changed") }
            result[id] = file
        }
        return result
    }

    /// Only call after TDLib confirms the requested contiguous downloaded prefix.
    /// Sparse file length and aggregate download counters are not availability.
    static func readRange(from source: URL, offset: Int64, length: Int64) throws -> Data {
        guard offset >= 0, length > 0, length <= 8 * 1_048_576,
              offset <= Int64.max - length,
              try source.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile == true,
              try source.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else {
            throw GTAIntakeError.invalid("Invalid GTA local source range")
        }
        let file = try FileHandle(forReadingFrom: source)
        defer { try? file.close() }
        try file.seek(toOffset: UInt64(offset))
        var result = Data()
        while result.count < Int(length) {
            guard let block = try file.read(upToCount: min(65_536, Int(length) - result.count)), !block.isEmpty else {
                throw GTAIntakeError.invalid("Short GTA local source range")
            }
            result.append(block)
        }
        return result
    }

    /// A completed TDLib download can move from a temporary path between
    /// getFile and opening it. Only retry a missing-file error, only once, and
    /// only after the caller revalidates the file identity and available range.
    /// If the path did not move, the caller can repair the missing cache entry.
    /// Every other read error remains an explicit failure.
    static func readRangeFollowingMove(from source: URL, offset: Int64, length: Int64,
                                       refresh: () async throws -> URL,
                                       repairMissing: () async throws -> URL) async throws -> Data {
        do {
            return try await Task.detached(priority: .utility) {
                try readRange(from: source, offset: offset, length: length)
            }.value
        } catch {
            let ns = error as NSError
            guard (ns.domain == NSCocoaErrorDomain && ns.code == NSFileReadNoSuchFileError) ||
                  (ns.domain == NSPOSIXErrorDomain && ns.code == 2) else { throw error }
            var replacement = try await refresh()
            if replacement == source { replacement = try await repairMissing() }
            return try await Task.detached(priority: .utility) {
                try readRange(from: replacement, offset: offset, length: length)
            }.value
        }
    }

    /// Copy to a new destination, count every byte, and hash while streaming.
    /// Expected hashes bind the two selected archives to the earlier own-account recovery.
    static func copyArchive(from source: URL, to destination: URL, bytes: Int64, expectedSHA256: String) throws -> String {
        guard bytes > 0, bytes <= 64 * 1_048_576, expectedSHA256.count == 64,
              !FileManager.default.fileExists(atPath: destination.path),
              try source.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey]).isRegularFile == true,
              try source.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else {
            throw GTAIntakeError.invalid("Invalid GTA recovery source, destination or bound")
        }
        let temporary = destination.deletingLastPathComponent().appendingPathComponent(".\(UUID().uuidString).partial")
        defer { try? FileManager.default.removeItem(at: temporary) }
        guard FileManager.default.createFile(atPath: temporary.path, contents: nil) else { throw GTAIntakeError.invalid("Cannot create recovery file") }
        let input = try FileHandle(forReadingFrom: source), output = try FileHandle(forWritingTo: temporary)
        defer { try? input.close(); try? output.close() }
        var count: Int64 = 0, hash = SHA256()
        while let d = try input.read(upToCount: 65_536), !d.isEmpty {
            guard Int64(d.count) <= bytes - count else { throw GTAIntakeError.invalid("Recovered GTA archive is oversized") }
            count += Int64(d.count); hash.update(data: d); try output.write(contentsOf: d)
        }
        let digest = hash.finalize().map { String(format: "%02x", $0) }.joined()
        guard count == bytes, digest == expectedSHA256 else { throw GTAIntakeError.invalid("Recovered GTA archive differs from the bound source") }
        try output.synchronize(); try output.close()
        try FileManager.default.moveItem(at: temporary, to: destination)
        return digest
    }
}
