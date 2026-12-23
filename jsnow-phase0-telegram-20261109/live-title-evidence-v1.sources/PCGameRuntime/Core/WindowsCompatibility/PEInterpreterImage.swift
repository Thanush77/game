import Foundation

public struct PEStaticTLS: Codable, Sendable, Equatable {
    public let templateRVA: UInt32
    public let templateBytes: UInt32
    public let zeroFillBytes: UInt32
    public let indexRVA: UInt32?
    public let alignment: UInt32
    public let callbackRVAs: [UInt32]
    public var totalBytes: UInt64 { UInt64(templateBytes) + UInt64(zeroFillBytes) }
}

public struct PEInterpreterImage: Sendable {
    public let report: PEReport
    public let loadBase: UInt64
    public internal(set) var bytes: Data
    public let tls: PEStaticTLS?
    public let relocationEntries: Int
    public let relocatedFields: Int
    public let isDLL: Bool
}

// Prepares x64 guest DATA only. Loading/TLS metadata never executes callbacks,
// resolves DLL imports, starts Wine or grants native executable permission.
// PE32+ DIR64 relocation and static TLS follow Microsoft's PE format:
// https://learn.microsoft.com/en-us/windows/win32/debug/pe-format
public enum PEInterpreterImageLoader {
    public static func prepare(data: Data, loadBase requestedBase: UInt64? = nil,
                               maxBytes: Int = 256 * 1024 * 1024,
                               maxTLSBytes: Int = 1024 * 1024) throws -> PEInterpreterImage {
        let report = try PEInspector.inspect(data: data)
        guard report.architecture == "x86-64", report.format == "PE32+" else {
            throw failure("ARCHITECTURE_OR_ENTRY")
        }
        guard maxBytes > 0, Int(report.imageSize) <= maxBytes, maxTLSBytes >= 0 else {
            throw failure("IMAGE_LIMIT")
        }
        let base = requestedBase ?? report.imageBase
        guard base >= 0x100000000, base & 0xffff == 0,
              base <= UInt64.max - UInt64(report.imageSize) else { throw failure("BASE_ADDRESS") }
        let metadata = try data.withUnsafeBytes { (bytes: UnsafeRawBufferPointer) -> (Int, UInt16, [(UInt32, UInt32)]) in
            let file = GuestPEBytes(bytes)
            let pe = Int(try file.uint(0x3c, 4))
            let optional = pe + 24
            let count = Int(try file.uint(optional + 108, 4))
            func directory(_ index: Int) throws -> (UInt32, UInt32) {
                if index >= count { return (0, 0) }
                let p = optional + 112 + index * 8
                return (UInt32(try file.uint(p, 4)), UInt32(try file.uint(p+4, 4)))
            }
            return (optional, UInt16(try file.uint(pe+22, 2)), [try directory(5), try directory(9), try directory(10)])
        }
        let relocated = base != report.imageBase
        let isDLL = metadata.1 & 0x2000 != 0
        guard (isDLL && report.entryPointRVA == 0) ||
              (report.entryPointRVA != 0 && report.sections.contains(where: {
                  $0.characteristics & 0x20000000 != 0 && report.entryPointRVA >= $0.virtualAddress &&
                  UInt64(report.entryPointRVA) < UInt64($0.virtualAddress) + UInt64($0.rawSize)
              })) else { throw failure("ARCHITECTURE_OR_ENTRY") }
        if relocated && (metadata.1 & 1 != 0 || metadata.2[0].0 == 0 || metadata.2[0].1 == 0) {
            throw failure("RELOCATION_REQUIRED")
        }
        var image = Data(count: Int(report.imageSize))
        image.replaceSubrange(0..<Int(report.headersSize), with: data.prefix(Int(report.headersSize)))
        for section in report.sections where section.rawSize > 0 {
            image.replaceSubrange(Int(section.virtualAddress)..<Int(section.virtualAddress)+Int(section.rawSize),
                with: data[Int(section.rawOffset)..<Int(section.rawOffset)+Int(section.rawSize)])
        }
        var tls: PEStaticTLS?
        var relocationCount = 0
        try image.withUnsafeMutableBytes { (bytes: UnsafeMutableRawBufferPointer) in
            let read = GuestPEBytes(UnsafeRawBufferPointer(bytes))
            func region(_ rva: UInt64, _ length: UInt64, _ permission: UInt32) throws {
                guard rva <= UInt64(bytes.count), length <= UInt64(bytes.count) - rva,
                      report.sections.contains(where: {
                          let begin = UInt64($0.virtualAddress), size = UInt64(max($0.virtualSize, $0.rawSize))
                          return $0.characteristics & permission == permission && rva >= begin &&
                              rva - begin <= size && length <= size - (rva - begin)
                      }) else { throw failure("GUEST_REGION") }
            }
            // ARM64EC hybrid files can carry an AMD64 machine header. TCI's
            // x64 engine cannot execute their native ARM code or entry thunks.
            let (configRVA,configSize)=metadata.2[2]
            if configRVA != 0 || configSize != 0 {
                guard configRVA != 0, configSize >= 4 else { throw failure("LOAD_CONFIG_DIRECTORY") }
                try region(UInt64(configRVA),UInt64(configSize),0x40000000)
                let declared=try read.uint(Int(configRVA),4)
                guard declared >= 4, declared <= UInt64(configSize) else { throw failure("LOAD_CONFIG_DIRECTORY") }
                if declared >= 208, try read.uint(Int(configRVA)+200,8) != 0 {
                    throw failure("HYBRID_CODE_NOT_SUPPORTED")
                }
            }
            let delta = base &- report.imageBase
            let (relocRVA, relocSize) = metadata.2[0]
            if relocRVA != 0 || relocSize != 0 {
                guard relocRVA != 0, relocSize >= 8 else { throw failure("RELOCATION_DIRECTORY") }
                try region(UInt64(relocRVA), UInt64(relocSize), 0x40000000)
                var position = Int(relocRVA)
                let end = position + Int(relocSize)
                while position < end {
                    guard end - position >= 8 else { throw failure("RELOCATION_BLOCK") }
                    let page = try read.uint(position, 4)
                    let size = Int(try read.uint(position+4, 4))
                    guard page & 4095 == 0, size >= 8, size & 3 == 0, size <= end-position else {
                        throw failure("RELOCATION_BLOCK")
                    }
                    for p in stride(from: position+8, to: position+size, by: 2) {
                        let entry = try read.uint(p, 2)
                        if entry >> 12 == 0 { continue }
                        guard entry >> 12 == 10 else { throw failure("RELOCATION_TYPE") }
                        let target = page + (entry & 0xfff)
                        try read.range(target, 8)
                        relocationCount += 1
                        guard relocationCount <= 1_000_000 else { throw failure("RELOCATION_LIMIT") }
                        if relocated {
                            let value = try read.uint(Int(target), 8) &+ delta
                            for byte in 0..<8 { bytes[Int(target)+byte] = UInt8(truncatingIfNeeded: value >> (byte*8)) }
                        }
                    }
                    position += size
                }
                // Only the guest copy is updated; the supplied file remains untouched.
                if relocated {
                    for byte in 0..<8 { bytes[metadata.0+24+byte] = UInt8(truncatingIfNeeded: base >> (byte*8)) }
                }
            }
            let (tlsRVA, tlsSize) = metadata.2[1]
            if tlsRVA != 0 || tlsSize != 0 {
                guard tlsRVA != 0, tlsSize >= 40 else { throw failure("TLS_DIRECTORY") }
                try region(UInt64(tlsRVA), 40, 0x40000000)
                let p = Int(tlsRVA)
                let start = try read.uint(p, 8), end = try read.uint(p+8, 8)
                let index = try read.uint(p+16, 8), callbacks = try read.uint(p+24, 8)
                let zeroFill = try read.uint(p+32, 4), characteristics = try read.uint(p+36, 4)
                let alignmentBits = UInt32((characteristics >> 20) & 15)
                guard alignmentBits <= 14 else { throw failure("TLS_ALIGNMENT") }
                let alignment: UInt32 = alignmentBits == 0 ? 16 : (1 << (alignmentBits-1))
                let empty = start == 0 && end == 0
                guard empty || (start >= base && end >= start && end-base <= UInt64(bytes.count)) else {
                    throw failure("TLS_TEMPLATE")
                }
                let rawBytes = empty ? 0 : end-start
                guard rawBytes <= UInt64(maxTLSBytes), zeroFill <= UInt64(maxTLSBytes)-rawBytes else {
                    throw failure("TLS_LIMIT")
                }
                let templateRVA = empty ? 0 : start-base
                if rawBytes > 0 { try region(templateRVA, rawBytes, 0x40000000) }
                var indexRVA: UInt32?
                if index != 0 {
                    guard index >= base else { throw failure("TLS_INDEX") }
                    try region(index-base, 4, 0x80000000)
                    indexRVA = UInt32(index-base)
                } else if rawBytes+zeroFill != 0 { throw failure("TLS_INDEX_REQUIRED") }
                var callbackRVAs: [UInt32] = []
                if callbacks != 0 {
                    guard callbacks >= base else { throw failure("TLS_CALLBACK_ARRAY") }
                    var terminated = false
                    for i in 0...128 {
                        let offset = callbacks-base + UInt64(i*8)
                        try region(offset, 8, 0x40000000)
                        let callback = try read.uint(Int(offset), 8)
                        if callback == 0 { terminated = true; break }
                        guard i < 128, callback >= base else { throw failure("TLS_CALLBACK_LIMIT") }
                        try region(callback-base, 1, 0x20000000)
                        callbackRVAs.append(UInt32(callback-base))
                    }
                    guard terminated else { throw failure("TLS_CALLBACK_LIMIT") }
                }
                tls = PEStaticTLS(templateRVA: UInt32(templateRVA), templateBytes: UInt32(rawBytes),
                    zeroFillBytes: UInt32(zeroFill), indexRVA: indexRVA, alignment: alignment, callbackRVAs: callbackRVAs)
            }
        }
        return PEInterpreterImage(report: report, loadBase: base, bytes: image, tls: tls,
            relocationEntries: relocationCount, relocatedFields: relocated ? relocationCount : 0, isDLL: isDLL)
    }

    private static func failure(_ code: String) -> RuntimeFailure {
        RuntimeFailure("PE", code, "interpreter-prepare", "The x64 guest image could not be prepared safely.")
    }
}

private struct GuestPEBytes {
    let bytes: UnsafeRawBufferPointer
    init(_ bytes: UnsafeRawBufferPointer) { self.bytes = bytes }
    func range(_ offset: UInt64, _ count: UInt64) throws {
        guard offset <= UInt64(bytes.count), count <= UInt64(bytes.count)-offset else {
            throw RuntimeFailure("PE", "GUEST_BOUNDS", "interpreter-prepare", "A guest field extends outside the mapped image.")
        }
    }
    func uint(_ offset: Int, _ count: Int) throws -> UInt64 {
        guard offset >= 0, count > 0, count <= 8 else {
            throw RuntimeFailure("PE", "GUEST_FIELD", "interpreter-prepare", "Invalid guest field size.")
        }
        try range(UInt64(offset), UInt64(count))
        return (0..<count).reduce(0) { $0 | UInt64(bytes[offset+$1]) << ($1*8) }
    }
}
