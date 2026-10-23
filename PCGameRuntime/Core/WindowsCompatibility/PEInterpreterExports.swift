import Foundation

public enum PEInterpreterSymbol: Hashable, Sendable, Codable {
    case name(String)
    case ordinal(UInt32)
}

public enum PEInterpreterExportTarget: Sendable, Equatable {
    case address(UInt32)
    case forwarder(module: String, symbol: PEInterpreterSymbol)
}

public struct PEInterpreterExport: Sendable, Equatable {
    public let ordinal: UInt32
    public let names: [String]
    public let target: PEInterpreterExportTarget
}

// PE exports can name code, data, or another module's export. The parser
// reads guest data only; it never calls an export or obtains host RX memory.
public enum PEInterpreterExports {
    public static func read(_ image: PEInterpreterImage) throws -> [PEInterpreterExport] {
        let data = image.bytes
        func uint(_ offset: UInt64, _ count: Int) throws -> UInt64 {
            guard offset <= UInt64(data.count), UInt64(count) <= UInt64(data.count)-offset else {
                throw failure("EXPORT_BOUNDS")
            }
            return (0..<count).reduce(0) { $0 | UInt64(data[Int(offset)+$1]) << ($1*8) }
        }
        func readable(_ rva: UInt64, _ count: UInt64) -> Bool {
            guard rva <= UInt64(data.count), count <= UInt64(data.count)-rva else { return false }
            if rva < UInt64(image.report.headersSize) {
                return count <= UInt64(image.report.headersSize)-rva
            }
            return image.report.sections.contains { section in
                let begin = UInt64(section.virtualAddress), size = UInt64(max(section.virtualSize,section.rawSize))
                return section.characteristics & 0x40000000 != 0 && rva >= begin &&
                    rva-begin <= size && count <= size-(rva-begin)
            }
        }
        func checked(_ rva: UInt64, _ count: UInt64) throws {
            guard readable(rva,count) else { throw failure("EXPORT_REGION") }
        }
        func string(_ rva: UInt64, end: UInt64? = nil) throws -> String {
            var bytes: [UInt8] = []
            for i in 0..<1024 {
                let address = rva+UInt64(i)
                if let end, address >= end { throw failure("EXPORT_STRING") }
                try checked(address,1)
                let byte = data[Int(address)]
                if byte == 0 {
                    guard !bytes.isEmpty else { throw failure("EXPORT_STRING") }
                    return String(decoding:bytes,as:UTF8.self)
                }
                guard byte >= 32 && byte < 127 else { throw failure("EXPORT_STRING") }
                bytes.append(byte)
            }
            throw failure("EXPORT_STRING")
        }
        let pe = try uint(0x3c,4), optional = pe+24
        guard try uint(optional+108,4) > 0 else { return [] }
        let start = try uint(optional+112,4), size = try uint(optional+116,4)
        if start == 0 && size == 0 { return [] }
        guard start != 0, size >= 40 else { throw failure("EXPORT_DIRECTORY") }
        try checked(start,size)
        let ordinalBase = try uint(start+16,4)
        let count = try uint(start+20,4), nameCount = try uint(start+24,4)
        guard count <= 65_536, nameCount <= 65_536,
              count == 0 || ordinalBase <= UInt64(UInt32.max)-(count-1) else {
            throw failure("EXPORT_LIMIT")
        }
        let functions = try uint(start+28,4), names = try uint(start+32,4), ordinals = try uint(start+36,4)
        if count > 0 { try checked(functions,count*4) }
        if nameCount > 0 {
            try checked(names,nameCount*4); try checked(ordinals,nameCount*2)
        }
        var aliases = [Int: [String]](), seen = Set<String>()
        for i in 0..<Int(nameCount) {
            let name = try string(uint(names+UInt64(i*4),4))
            let index = try uint(ordinals+UInt64(i*2),2)
            guard index < count, seen.insert(name).inserted else { throw failure("EXPORT_NAME") }
            aliases[Int(index),default:[]].append(name)
        }
        var exports: [PEInterpreterExport] = []
        for i in 0..<Int(count) {
            let rva = try uint(functions+UInt64(i*4),4)
            if rva == 0 {
                guard aliases[i] == nil else { throw failure("EXPORT_HOLE") }
                continue
            }
            let target: PEInterpreterExportTarget
            if rva >= start && rva < start+size {
                let text = try string(rva,end:start+size)
                guard let dot = text.lastIndex(of:"."), dot != text.startIndex else {
                    throw failure("EXPORT_FORWARDER")
                }
                let module = try PEInterpreterModules.normalizedName(String(text[..<dot]))
                let symbol = String(text[text.index(after:dot)...])
                guard !symbol.isEmpty else { throw failure("EXPORT_FORWARDER") }
                if symbol.hasPrefix("#") {
                    let digits = symbol.dropFirst()
                    guard !digits.isEmpty, digits.allSatisfy({ $0 >= "0" && $0 <= "9" }),
                          let value = UInt32(digits) else { throw failure("EXPORT_FORWARDER") }
                    target = .forwarder(module:module,symbol:.ordinal(value))
                } else { target = .forwarder(module:module,symbol:.name(symbol)) }
            } else {
                // Exports may be data, including a zero-initialized writable section.
                try checked(rva,1)
                target = .address(UInt32(rva))
            }
            exports.append(PEInterpreterExport(ordinal:UInt32(ordinalBase+UInt64(i)),
                names:aliases[i] ?? [],target:target))
        }
        return exports
    }

    private static func failure(_ code: String) -> RuntimeFailure {
        .init("PE",code,"interpreter-exports","A guest DLL export table could not be read safely.")
    }
}
