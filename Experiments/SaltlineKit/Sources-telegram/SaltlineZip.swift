// Reads a .zip without having it locally: the file list comes from the zip's tail, and each file's bytes are asked for
// by offset (here: byte ranges of the zip in Telegram). Stored or deflate entries, ZIP64, CRC-checked, Windows paths.
import Foundation
import Compression

enum SaltlineZip {
    struct Entry { let method: UInt16; let crc: UInt32; let compressed: UInt64; let size: UInt64; let localOffset: UInt64 }
    typealias Reader = (_ offset: UInt64, _ count: Int) async throws -> Data

    /// How many bytes from the end of the zip to read first (end record, its ZIP64 locator and record).
    static func tailLength(fileSize: UInt64) -> UInt64 { min(fileSize, 65_557 + 20 + 56) }

    /// File list keyed by path ("index.html", "drive/manifest.json"). One wrapping top-level folder is removed.
    static func directory(fileSize: UInt64, read: Reader) async throws -> [String: Entry] {
        let tailStart = fileSize - tailLength(fileSize: fileSize)
        let tail = try await read(tailStart, Int(fileSize - tailStart))
        guard tail.count >= 22, let eocd = stride(from: tail.count - 22, through: 0, by: -1).first(where: { u32(tail, $0) == 0x06054b50 }) else {
            throw SaltlineError.archive("SALTLINE-car-game.zip in Telegram isn't a complete zip.")
        }
        var count = UInt64(u16(tail, eocd + 10)), cdSize = UInt64(u32(tail, eocd + 12)), cdOffset = UInt64(u32(tail, eocd + 16))
        if count == 0xFFFF || cdSize == 0xFFFF_FFFF || cdOffset == 0xFFFF_FFFF {
            guard eocd >= 20, u32(tail, eocd - 20) == 0x07064b50 else { throw SaltlineError.archive("The zip's ZIP64 record is missing.") }
            let z64 = u64(tail, eocd - 20 + 8)
            let z = z64 >= tailStart && z64 + 56 <= fileSize
                ? tail.subdata(in: Int(z64 - tailStart)..<Int(z64 - tailStart + 56)) : try await read(z64, 56)
            guard u32(z, 0) == 0x06064b50 else { throw SaltlineError.archive("The zip's ZIP64 record is damaged.") }
            count = u64(z, 32); cdSize = u64(z, 40); cdOffset = u64(z, 48)
        }
        guard cdOffset + cdSize <= fileSize, cdSize < 256 << 20 else { throw SaltlineError.archive("The zip's file list is damaged.") }
        let cd = cdOffset >= tailStart ? tail.subdata(in: Int(cdOffset - tailStart)..<Int(cdOffset - tailStart + cdSize))
                                       : try await read(cdOffset, Int(cdSize))
        return try parse(cd, count: count)
    }

    static func parse(_ cd: Data, count: UInt64) throws -> [String: Entry] {
        var list: [([String], Entry)] = [], p = 0
        for _ in 0..<count {
            guard p + 46 <= cd.count, u32(cd, p) == 0x02014b50 else { throw SaltlineError.archive("The zip's file list is damaged.") }
            let flags = u16(cd, p + 8), method = u16(cd, p + 10), crc = u32(cd, p + 16)
            var compressed = UInt64(u32(cd, p + 20)), size = UInt64(u32(cd, p + 24))
            let nameLength = Int(u16(cd, p + 28)), extraLength = Int(u16(cd, p + 30)), commentLength = Int(u16(cd, p + 32))
            var offset = UInt64(u32(cd, p + 42))
            guard p + 46 + nameLength + extraLength <= cd.count else { throw SaltlineError.archive("The zip's file list is damaged.") }
            let nameData = cd.subdata(in: (p + 46)..<(p + 46 + nameLength))
            var e = p + 46 + nameLength; let extraEnd = e + extraLength
            while e + 4 <= extraEnd {
                let id = u16(cd, e), length = Int(u16(cd, e + 2)), end = e + 4 + length; var q = e + 4
                if id == 0x0001 {
                    if size == 0xFFFF_FFFF, q + 8 <= end { size = u64(cd, q); q += 8 }
                    if compressed == 0xFFFF_FFFF, q + 8 <= end { compressed = u64(cd, q); q += 8 }
                    if offset == 0xFFFF_FFFF, q + 8 <= end { offset = u64(cd, q) }
                }
                e = end
            }
            p += 46 + nameLength + extraLength + commentLength
            let raw = String(data: nameData, encoding: .utf8) ?? String(data: nameData, encoding: .isoLatin1) ?? ""
            let normalized = raw.replacingOccurrences(of: "\\", with: "/")
            let parts = normalized.split(separator: "/").map(String.init).filter { $0 != "." && !$0.isEmpty }
            guard !parts.isEmpty, !normalized.hasSuffix("/"), parts.first != "__MACOSX", !parts.contains("..") else { continue }
            guard flags & 1 == 0 else { throw SaltlineError.archive("The zip is password-protected.") }
            list.append((parts, Entry(method: method, crc: crc, compressed: compressed, size: size, localOffset: offset)))
        }
        if !list.contains(where: { $0.0 == ["index.html"] }), let first = list.first?.0.first,
           list.allSatisfy({ $0.0.count > 1 && $0.0.first == first }), list.contains(where: { $0.0 == [first, "index.html"] }) {
            list = list.map { (Array($0.0.dropFirst()), $0.1) }
        }
        let map = Dictionary(list.map { ($0.0.joined(separator: "/"), $0.1) }, uniquingKeysWith: { a, _ in a })
        guard map["index.html"] != nil else { throw SaltlineError.archive("The zip has no index.html, so it isn't the SALTLINE car game.") }
        return map
    }

    /// Offset of the entry's data, from its local header (30 bytes + name + extra).
    static func dataOffset(_ entry: Entry, header: Data) throws -> UInt64 {
        guard header.count >= 30, u32(header, 0) == 0x04034b50 else { throw SaltlineError.archive("The zip is damaged (local header).") }
        return entry.localOffset + 30 + UInt64(u16(header, 26)) + UInt64(u16(header, 28))
    }

    /// The entry's file bytes from its stored/compressed bytes, checked against its size and CRC-32.
    static func contents(_ entry: Entry, raw: Data, path: String) throws -> Data {
        var out: Data
        switch entry.method {
        case 0: out = raw
        case 8:
            out = Data(count: Int(entry.size))
            let n = entry.size == 0 ? 0 : out.withUnsafeMutableBytes { dst in
                raw.withUnsafeBytes { src in
                    compression_decode_buffer(dst.bindMemory(to: UInt8.self).baseAddress!, Int(entry.size),
                                              src.bindMemory(to: UInt8.self).baseAddress!, raw.count, nil, COMPRESSION_ZLIB)
                }
            }
            guard n == Int(entry.size) else { throw SaltlineError.archive("\(path) could not be decompressed.") }
        default: throw SaltlineError.archive("\(path) uses a compression method SALTLINE can't read (\(entry.method)).")
        }
        let crc = out.withUnsafeBytes { crc32(0, $0.bindMemory(to: UInt8.self).baseAddress, uInt($0.count)) }
        guard UInt64(out.count) == entry.size, UInt32(truncatingIfNeeded: crc) == entry.crc else {
            throw SaltlineError.archive("\(path) failed its check (size or CRC).")
        }
        return out
    }

    static func u16(_ d: Data, _ i: Int) -> UInt16 { d.withUnsafeBytes { UInt16(littleEndian: $0.loadUnaligned(fromByteOffset: i, as: UInt16.self)) } }
    static func u32(_ d: Data, _ i: Int) -> UInt32 { d.withUnsafeBytes { UInt32(littleEndian: $0.loadUnaligned(fromByteOffset: i, as: UInt32.self)) } }
    static func u64(_ d: Data, _ i: Int) -> UInt64 { d.withUnsafeBytes { UInt64(littleEndian: $0.loadUnaligned(fromByteOffset: i, as: UInt64.self)) } }
}
