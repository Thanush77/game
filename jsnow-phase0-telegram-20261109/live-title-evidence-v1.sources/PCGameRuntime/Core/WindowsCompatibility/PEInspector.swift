import Foundation

public struct PESection: Codable, Sendable, Equatable {
    public let name: String
    public let virtualAddress: UInt32
    public let virtualSize: UInt32
    public let rawOffset: UInt32
    public let rawSize: UInt32
    public let characteristics: UInt32
}

public struct PEImport: Codable, Sendable, Equatable {
    public let library: String
    public let symbol: String
    public let ordinal: UInt16?
    public let iatRVA: UInt32
    public let delayed: Bool
}

public struct PEReport: Codable, Sendable, Equatable {
    public let machine: UInt16
    public let architecture: String
    public let format: String
    public let subsystem: UInt16
    public let imageBase: UInt64
    public let imageSize: UInt32
    public let headersSize: UInt32
    public let entryPointRVA: UInt32
    public let sections: [PESection]
    public let imports: [PEImport]
    public let hasTLS: Bool
    public let hasRelocations: Bool
    public let warnings: [String]
    public var libraries: [String] { Array(Set(imports.map(\.library))).sorted() }
}

// All integers are read bytewise: unaligned and hostile input never becomes a typed pointer.
private struct PEBytes {
    let data: Data
    func checked(_ offset: Int, _ count: Int) throws {
        guard offset >= 0, count >= 0, offset <= data.count, count <= data.count - offset else {
            throw RuntimeFailure("PE", "TRUNCATED", "inspect", "A field extends beyond the executable.")
        }
    }
    func uint(_ offset: Int, _ count: Int) throws -> UInt64 {
        try checked(offset, count)
        return (0..<count).reduce(0) { $0 | (UInt64(data[offset + $1]) << ($1 * 8)) }
    }
    func u16(_ o: Int) throws -> UInt16 { UInt16(try uint(o, 2)) }
    func u32(_ o: Int) throws -> UInt32 { UInt32(try uint(o, 4)) }
    func string(_ offset: Int, limit: Int) throws -> String {
        try checked(offset, 1)
        let end = min(data.count, offset + limit)
        guard let zero = data[offset..<end].firstIndex(of: 0) else {
            throw RuntimeFailure("PE", "UNTERMINATED_STRING", "inspect", "Import name has no bounded terminator.")
        }
        guard let string = String(data: data[offset..<zero], encoding: .ascii), !string.isEmpty,
              string.utf8.allSatisfy({ $0 >= 32 && $0 < 127 }) else {
            throw RuntimeFailure("PE", "INVALID_NAME", "inspect", "Invalid import name.")
        }
        return string
    }
}

public enum PEInspector {
    public static func inspect(url: URL) throws -> PEReport {
        let size = try url.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
        guard size <= 512 * 1024 * 1024 else {
            throw RuntimeFailure("PE", "INSPECTION_LIMIT", "inspect", "Executable exceeds the 512 MiB inspection limit.")
        }
        return try inspect(data: Data(contentsOf: url, options: .mappedIfSafe))
    }

    public static func inspect(data: Data) throws -> PEReport {
        let b = PEBytes(data: data)
        guard try b.u16(0) == 0x5a4d else { throw invalid("DOS_SIGNATURE") }
        let pe = Int(try b.u32(0x3c))
        guard pe >= 64, try b.u32(pe) == 0x4550 else { throw invalid("PE_SIGNATURE") }
        let machine = try b.u16(pe + 4)
        let count = Int(try b.u16(pe + 6))
        guard (1...96).contains(count) else { throw invalid("SECTION_COUNT") }
        let optionalSize = Int(try b.u16(pe + 20))
        let opt = pe + 24
        try b.checked(opt, optionalSize)
        let magic = try b.u16(opt)
        guard magic == 0x20b || magic == 0x10b else { throw invalid("OPTIONAL_MAGIC") }
        let is64 = magic == 0x20b
        let dirStart = is64 ? 112 : 96
        guard optionalSize >= dirStart else { throw invalid("OPTIONAL_SIZE") }
        let imageBase = try b.uint(opt + (is64 ? 24 : 28), is64 ? 8 : 4)
        let imageSize = try b.u32(opt + 56)
        let headersSize = try b.u32(opt + 60)
        let entry = try b.u32(opt + 16)
        guard imageSize > 0, imageSize <= 2_147_483_648,
              headersSize > 0, headersSize <= imageSize, Int(headersSize) <= data.count,
              entry < imageSize else { throw invalid("IMAGE_BOUNDS") }
        let numberDirs = Int(try b.u32(opt + dirStart - 4))
        guard numberDirs <= (optionalSize - dirStart) / 8 else { throw invalid("DIRECTORY_COUNT") }
        func directory(_ index: Int) throws -> (UInt32, UInt32) {
            guard index < numberDirs else { return (0, 0) }
            return (try b.u32(opt + dirStart + index * 8), try b.u32(opt + dirStart + index * 8 + 4))
        }
        var sections: [PESection] = []
        let table = opt + optionalSize
        guard table + count * 40 <= Int(headersSize) else { throw invalid("SECTION_TABLE") }
        for i in 0..<count {
            let s = table + i * 40
            try b.checked(s, 40)
            let nameData = data[s..<s + 8].prefix { $0 != 0 }
            let section = PESection(name: String(decoding: nameData, as: UTF8.self),
                virtualAddress: try b.u32(s + 12), virtualSize: try b.u32(s + 8),
                rawOffset: try b.u32(s + 20), rawSize: try b.u32(s + 16), characteristics: try b.u32(s + 36))
            try b.checked(Int(section.rawOffset), Int(section.rawSize))
            let end = UInt64(section.virtualAddress) + UInt64(max(section.virtualSize, section.rawSize))
            guard end <= UInt64(imageSize), section.virtualAddress >= headersSize,
                  section.rawSize == 0 || section.rawOffset >= headersSize else { throw invalid("SECTION_BOUNDS") }
            for prior in sections {
                let v1 = UInt64(section.virtualAddress)..<end
                let v2 = UInt64(prior.virtualAddress)..<(UInt64(prior.virtualAddress) + UInt64(max(prior.virtualSize, prior.rawSize)))
                let r1 = UInt64(section.rawOffset)..<(UInt64(section.rawOffset) + UInt64(section.rawSize))
                let r2 = UInt64(prior.rawOffset)..<(UInt64(prior.rawOffset) + UInt64(prior.rawSize))
                guard !v1.overlaps(v2), !r1.overlaps(r2) else { throw invalid("OVERLAPPING_SECTIONS") }
            }
            sections.append(section)
        }
        func offset(_ rva: UInt64, size: Int = 1) throws -> Int {
            guard size >= 0, rva <= UInt64(UInt32.max), rva + UInt64(size) <= UInt64(imageSize) else { throw invalid("RVA_BOUNDS") }
            if rva < UInt64(headersSize), rva + UInt64(size) <= UInt64(headersSize) {
                try b.checked(Int(rva), size); return Int(rva)
            }
            for section in sections where rva >= UInt64(section.virtualAddress) {
                let delta = rva - UInt64(section.virtualAddress)
                if delta + UInt64(size) <= UInt64(section.rawSize) {
                    let result = Int(section.rawOffset) + Int(delta)
                    try b.checked(result, size); return result
                }
            }
            throw invalid("UNBACKED_RVA")
        }
        func name(_ rva: UInt64) throws -> String {
            // Bound strings to their file-backed region, including the terminator.
            let start = try offset(rva)
            let result = try b.string(start, limit: 1024)
            _ = try offset(rva, size: result.utf8.count + 1)
            return result
        }
        var imports: [PEImport] = []
        func thunks(library: String, lookup: UInt32, iat: UInt32, delayed: Bool) throws {
            let width = is64 ? 8 : 4
            let ordinalMask: UInt64 = is64 ? 0x8000_0000_0000_0000 : 0x8000_0000
            for i in 0..<8192 {
                let value = try b.uint(offset(UInt64(lookup) + UInt64(i * width), size: width), width)
                if value == 0 { return }
                let iatRVA = UInt64(iat) + UInt64(i * width)
                _ = try offset(iatRVA, size: width)
                guard imports.count < 65536 else { throw invalid("IMPORT_LIMIT") }
                let ordinal = value & ordinalMask != 0 ? UInt16(value & 0xffff) : nil
                let symbol = try ordinal.map { "#\($0)" } ?? name(value + 2)
                imports.append(PEImport(library: library, symbol: symbol, ordinal: ordinal,
                    iatRVA: UInt32(iatRVA), delayed: delayed))
            }
            throw invalid("THUNK_LIMIT")
        }
        for (index, stride, delayed) in [(1, 20, false), (13, 32, true)] {
            let (rva, size) = try directory(index)
            if rva == 0 && size == 0 { continue }
            guard rva != 0, size >= stride, size / UInt32(stride) <= 4096 else { throw invalid("IMPORT_DIRECTORY") }
            var terminated = false
            for i in 0..<(Int(size) / stride) {
                let d = try offset(UInt64(rva) + UInt64(i * stride), size: stride)
                let fields = try (0..<(stride / 4)).map { try b.u32(d + $0 * 4) }
                if fields.allSatisfy({ $0 == 0 }) { terminated = true; break }
                if delayed {
                    guard fields[0] == 1 else { throw invalid("DELAY_IMPORT_VA_UNSUPPORTED") }
                    try thunks(library: name(UInt64(fields[1])), lookup: fields[4] == 0 ? fields[3] : fields[4], iat: fields[3], delayed: true)
                } else {
                    try thunks(library: name(UInt64(fields[3])), lookup: fields[0] == 0 ? fields[4] : fields[0], iat: fields[4], delayed: false)
                }
            }
            guard terminated else { throw invalid("IMPORT_TERMINATOR") }
        }
        let architecture = [UInt16(0x8664): "x86-64", 0x14c: "x86", 0xaa64: "ARM64", 0xa641: "ARM64EC"][machine] ?? "unknown"
        return PEReport(machine: machine, architecture: architecture, format: is64 ? "PE32+" : "PE32",
            subsystem: try b.u16(opt + 68), imageBase: imageBase, imageSize: imageSize, headersSize: headersSize,
            entryPointRVA: entry, sections: sections, imports: imports,
            hasTLS: try directory(9).0 != 0, hasRelocations: try directory(5).0 != 0,
            warnings: ["Static imports do not reveal all dynamically loaded APIs, launcher requirements, or DRM behavior."])
    }
    private static func invalid(_ code: String) -> RuntimeFailure {
        RuntimeFailure("PE", code, "inspect", "Malformed or unsupported PE structure.", cause: "Verify the executable is complete and supported.")
    }
}
