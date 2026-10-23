import Foundation

public enum PEInterpreterClockFunction: UInt32, Sendable, Codable {
    case performanceCounter = 1, systemTime = 2
    public var gateAddress: UInt64 { 0x71000000+UInt64(rawValue-1)*16 }
}

public enum PEInterpreterMemoryFunction: UInt32, Sendable, Codable, CaseIterable {
    case virtualAlloc = 3, virtualProtect = 4, virtualFree = 5
    case flushInstructionCache = 6, getLastError = 7, setLastError = 8, getCurrentProcess = 9
    public var gateAddress: UInt64 { 0x71000000+UInt64(rawValue-1)*16 }
    public var symbol: String {
        switch self {
        case .virtualAlloc: return "VirtualAlloc"
        case .virtualProtect: return "VirtualProtect"
        case .virtualFree: return "VirtualFree"
        case .flushInstructionCache: return "FlushInstructionCache"
        case .getLastError: return "GetLastError"
        case .setLastError: return "SetLastError"
        case .getCurrentProcess: return "GetCurrentProcess"
        }
    }
}

public struct PEInterpreterImportBinding: Sendable, Codable {
    public let sourceLibrary: String
    public let symbol: PEInterpreterSymbol
    public let iatRVA: UInt32
    public let address: UInt64
    public let nativeClock: PEInterpreterClockFunction?
    public let guestMemory: PEInterpreterMemoryFunction?
}

public struct PEInterpreterModule: Sendable {
    public let name: String
    public var image: PEInterpreterImage
    public let bindings: [PEInterpreterImportBinding]
    public let tlsSlot: UInt32?
}

public struct PEInterpreterProcessImage: Sendable {
    // Dependency initialization order; mainIndex points to the executable.
    public let modules: [PEInterpreterModule]
    public let mainIndex: Int
    public var mappedBytes: Int { modules.reduce(0) { $0+$1.image.bytes.count } }
}

public struct PEInterpreterModuleLimits: Sendable {
    // Real Wine integration resolves every import to the supplied PE DLLs.
    // Original component fixtures may use the bounded native call gates.
    public var nativeGatesEnabled = true
    // Opt-in real-Wine diagnostics may retain a DLL's original executable
    // delay-load thunks. They remain guest code, not eagerly bound imports or
    // native substitutions. Calling them still requires the actual loader.
    public var preserveOriginalDelayLoadThunks = false
    public var maximumModules = 256
    public var maximumMappedBytes = 512*1024*1024
    public var maximumImageBytes = 256*1024*1024
    public var maximumImports = 65_536
    public var maximumForwarderDepth = 64
    public init() {}
}

// Resolves supplied x64 PE modules, two native NT clocks and seven interpreted
// PRIVATE memory/error gates. Missing DLLs/APIs remain explicit errors.
// File access belongs to the caller. All relocations/IAT writes are guest DATA.
public enum PEInterpreterModules {
    public static func prepare(mainName: String, mainLoadBase: UInt64? = nil,
                               limits: PEInterpreterModuleLimits = .init(),
                               moduleData: @escaping (String) throws -> Data) throws -> PEInterpreterProcessImage {
        guard limits.maximumModules > 0, limits.maximumModules <= 256,
              limits.maximumMappedBytes > 0, limits.maximumMappedBytes <= 512*1024*1024,
              limits.maximumImageBytes > 0, limits.maximumImports > 0,
              limits.maximumForwarderDepth > 0, limits.maximumForwarderDepth <= 256 else {
            throw failure("MODULE_LIMITS")
        }
        let builder = Builder(limits:limits,read:moduleData)
        let main = try builder.load(normalizedName(mainName),main:true,requestedBase:mainLoadBase)
        var order: [Int] = [], visiting = Set<Int>(), visited = Set<Int>()
        func visit(_ i: Int) {
            if visited.contains(i) || visiting.contains(i) { return }
            visiting.insert(i)
            for dependency in builder.nodes[i].dependencies.sorted() where dependency != i { visit(dependency) }
            visiting.remove(i); visited.insert(i); order.append(i)
        }
        visit(main)
        for i in builder.nodes.indices { visit(i) }
        var tlsSlot: UInt32 = 0
        let modules = order.map { index -> PEInterpreterModule in
            let node = builder.nodes[index]
            let slot = node.image.tls == nil ? nil : tlsSlot
            if slot != nil { tlsSlot += 1 }
            return PEInterpreterModule(name:node.name,image:node.image,bindings:node.bindings,tlsSlot:slot)
        }
        return PEInterpreterProcessImage(modules:modules,mainIndex:order.firstIndex(of:main)!)
    }

    public static func normalizedName(_ input: String) throws -> String {
        guard !input.isEmpty, input.utf8.count <= 255,
              input.utf8.allSatisfy({ ($0 >= 65 && $0 <= 90) || ($0 >= 97 && $0 <= 122) ||
                  ($0 >= 48 && $0 <= 57) || $0 == 45 || $0 == 95 || $0 == 46 }),
              !input.hasPrefix("."), !input.contains(".."), !input.hasSuffix(".") else {
            throw failure("MODULE_NAME")
        }
        let name = input.lowercased()
        return name.contains(".") ? name : name+".dll"
    }

    fileprivate static func failure(_ code: String) -> RuntimeFailure {
        .init("PE",code,"interpreter-link","Windows DLL dependencies could not be linked for the interpreter.")
    }

    private final class Builder {
        struct Node {
            let name: String
            var image: PEInterpreterImage
            let namedExports: [String: PEInterpreterExportTarget]
            let ordinalExports: [UInt32: PEInterpreterExportTarget]
            var bindings: [PEInterpreterImportBinding] = []
            var dependencies = Set<Int>()
        }
        struct Key: Hashable { let module: String; let symbol: PEInterpreterSymbol }
        struct Resolution {
            let address: UInt64
            let clock: PEInterpreterClockFunction?
            let memory: PEInterpreterMemoryFunction?
            let modules: Set<Int>
        }
        let limits: PEInterpreterModuleLimits
        let read: (String) throws -> Data
        var nodes: [Node] = []
        var indexes = [String:Int](), resolved = [Key:Resolution]()
        var mappedBytes = 0, imports = 0
        var nextBase: UInt64 = 0x200000000
        init(limits: PEInterpreterModuleLimits, read: @escaping (String) throws -> Data) {
            self.limits = limits; self.read = read
        }
        func load(_ name: String, main: Bool = false, requestedBase: UInt64? = nil) throws -> Int {
            if let index = indexes[name] { return index }
            guard nodes.count < limits.maximumModules else { throw failure("MODULE_COUNT") }
            let source = try read(name)
            guard source.count <= 512*1024*1024 else { throw failure("MODULE_FILE_LIMIT") }
            let report = try PEInspector.inspect(data:source)
            guard Int(report.imageSize) <= limits.maximumImageBytes,
                  Int(report.imageSize) <= limits.maximumMappedBytes-mappedBytes else {
                throw failure("MODULE_MEMORY_LIMIT")
            }
            func available(_ base: UInt64) -> Bool {
                guard base >= 0x100000000, base & 0xffff == 0,
                      base <= UInt64.max-UInt64(report.imageSize) else { return false }
                let end = base+UInt64(report.imageSize)
                return !nodes.contains { $0.image.loadBase < end && base < $0.image.loadBase+UInt64($0.image.bytes.count) }
            }
            var base = requestedBase ?? report.imageBase
            if requestedBase != nil && !available(base) { throw failure("MODULE_REQUESTED_BASE") }
            if !available(base) {
                while !available(nextBase) {
                    guard nextBase <= UInt64.max-0x10000 else { throw failure("MODULE_ADDRESS_SPACE") }
                    nextBase += 0x10000
                }
                base = nextBase
                guard base <= UInt64.max-UInt64(report.imageSize)-0xffff else { throw failure("MODULE_ADDRESS_SPACE") }
                nextBase = (base+UInt64(report.imageSize)+0xffff) & ~0xffff
            }
            let image = try PEInterpreterImageLoader.prepare(data:source,loadBase:base,maxBytes:limits.maximumImageBytes)
            guard main ? !image.isDLL : image.isDLL else { throw failure("MODULE_KIND") }
            let index = nodes.count
            let exports = try PEInterpreterExports.read(image)
            let named = Dictionary(uniqueKeysWithValues:exports.flatMap { item in item.names.map { ($0,item.target) } })
            let ordinals = Dictionary(uniqueKeysWithValues:exports.map { ($0.ordinal,$0.target) })
            indexes[name] = index
            nodes.append(Node(name:name,image:image,namedExports:named,ordinalExports:ordinals))
            mappedBytes += image.bytes.count
            var cells = Set<UInt32>()
            for item in image.report.imports {
                if item.delayed && !limits.preserveOriginalDelayLoadThunks {
                    throw failure("DELAY_IMPORT_NOT_IMPLEMENTED")
                }
                guard cells.insert(item.iatRVA).inserted else { throw failure("IMPORT_OVERLAP") }
                imports += 1
                guard imports <= limits.maximumImports else { throw failure("PROCESS_IMPORT_LIMIT") }
                if item.delayed {
                    let cell=UInt64(item.iatRVA),size=UInt64(image.bytes.count)
                    guard cell & 7 == 0,size>=8,cell<=size-8,
                          image.report.sections.contains(where: { section in
                              let start=UInt64(section.virtualAddress),bytes=UInt64(max(section.virtualSize,section.rawSize))
                              return section.characteristics & 0xc0000000 == 0xc0000000 &&
                                  cell>=start && bytes>=8 && cell-start<=bytes-8
                          }) else { throw failure("DELAY_IMPORT_CELL") }
                    let target=(0..<8).reduce(UInt64(0)) { $0 | UInt64(image.bytes[Int(cell)+$1]) << ($1*8) }
                    guard target>=image.loadBase,target-image.loadBase<size,
                          image.report.sections.contains(where: { section in
                              let start=UInt64(section.virtualAddress),bytes=UInt64(max(section.virtualSize,section.rawSize))
                              let relative=target-image.loadBase
                              return section.characteristics & 0x20000000 != 0 && relative>=start && relative-start<bytes
                          }) else { throw failure("DELAY_IMPORT_THUNK") }
                    continue // Preserve the validated original guest thunk exactly.
                }
                let symbol = item.ordinal.map { PEInterpreterSymbol.ordinal(UInt32($0)) } ?? .name(item.symbol)
                let resolution = try resolve(Key(module:normalizedName(item.library),symbol:symbol),path:[])
                nodes[index].dependencies.formUnion(resolution.modules)
                let rva = Int(item.iatRVA)
                guard rva >= 0, rva <= image.bytes.count-8 else { throw failure("IMPORT_CELL") }
                let addressBytes = (0..<8).map { UInt8(truncatingIfNeeded:resolution.address >> ($0*8)) }
                nodes[index].image.bytes.replaceSubrange(rva..<rva+8,with:addressBytes)
                nodes[index].bindings.append(PEInterpreterImportBinding(sourceLibrary:item.library,symbol:symbol,
                    iatRVA:item.iatRVA,address:resolution.address,nativeClock:resolution.clock,guestMemory:resolution.memory))
            }
            return index
        }
        func resolve(_ key: Key, path: Set<Key>) throws -> Resolution {
            guard path.count < limits.maximumForwarderDepth, !path.contains(key) else { throw failure("EXPORT_FORWARDER_CYCLE") }
            if let found = resolved[key] { return found }
            if limits.nativeGatesEnabled, key.module == "ntdll.dll", case let .name(name) = key.symbol {
                let clock: PEInterpreterClockFunction?
                switch name {
                case "NtQueryPerformanceCounter": clock = .performanceCounter
                case "NtQuerySystemTime": clock = .systemTime
                default: clock = nil
                }
                if let clock {
                    let result = Resolution(address:clock.gateAddress,clock:clock,memory:nil,modules:[])
                    resolved[key] = result; return result
                }
            }
            if limits.nativeGatesEnabled, (key.module == "kernel32.dll" || key.module == "kernelbase.dll"), case let .name(name) = key.symbol,
               let memory = PEInterpreterMemoryFunction.allCases.first(where: { $0.symbol == name }) {
                let result = Resolution(address:memory.gateAddress,clock:nil,memory:memory,modules:[])
                resolved[key] = result; return result
            }
            let index = try load(key.module)
            let exported: PEInterpreterExportTarget?
            switch key.symbol {
            case let .name(name): exported = nodes[index].namedExports[name]
            case let .ordinal(ordinal): exported = nodes[index].ordinalExports[ordinal]
            }
            guard let exported else { throw failure("EXPORT_NOT_FOUND") }
            let result: Resolution
            switch exported {
            case let .address(rva):
                result = Resolution(address:nodes[index].image.loadBase+UInt64(rva),clock:nil,memory:nil,modules:[index])
            case let .forwarder(module,symbol):
                var seen = path; seen.insert(key)
                let target = try resolve(Key(module:module,symbol:symbol),path:seen)
                nodes[index].dependencies.formUnion(target.modules.subtracting([index]))
                result = Resolution(address:target.address,clock:target.clock,memory:target.memory,modules:target.modules.union([index]))
            }
            resolved[key] = result; return result
        }
    }
}
