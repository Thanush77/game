// Read-only synchronous NT file adapter. All paths stay beneath an owned fd;
// all guest pointers are copied data, never native addresses. Unsupported
// sharing, event/APC and write requests return failing NTSTATUS. Directory
// enumeration is read-only, bounded and keeps its own per-handle cursor.
import Foundation
import Darwin

final class WebKitNTFileHost {
    private struct DirectoryEntry { let name: String; let info: stat }
    private struct DirectoryScan { let pattern: String; let entries: [DirectoryEntry]; var index = 0 }
    private struct File {
        let fd: Int32; let name: String; let access: UInt32; let options: UInt32
        let directory: Bool; let insensitive: Bool
        var position: Int64 = 0; var scan: DirectoryScan?
    }
    private let root: Int32
    private let gameRoot: Int32?
    private let fileAccessOwner: AnyObject?
    // Called on the host's serial I/O queue, after guest/path validation.
    // A cloud provider prepares and copies these bytes atomically against
    // cache eviction. This buffer belongs to the host, never to the guest.
    private let readFile: ((Int32, UInt64, UnsafeMutableRawBufferPointer) -> (UInt32, Int))?
    let maximumOpenFiles: Int
    private var files: [UInt64: File] = [:]
    private var nextHandle: UInt64 = 0x100000000
    private let ownedDirectory: URL?
    private(set) var requests = 0
    private(set) var opens = 0
    private(set) var reads = 0
    private(set) var closes = 0
    private(set) var bytesRead = 0
    private(set) var preparationCalls = 0
    private(set) var preparationFailures = 0
    private(set) var informationQueries = 0
    private(set) var positionChanges = 0
    private(set) var directoryQueries = 0
    private(set) var peakHandles = 0
    private(set) var handleLimitFailures = 0
    var liveHandles: Int { files.count }
    init(directory: URL, owned: Bool = false, gameDirectory: URL? = nil, fileAccessOwner: AnyObject? = nil,
         maximumOpenFiles: Int = 1024,
         readFile: ((Int32, UInt64, UnsafeMutableRawBufferPointer) -> (UInt32, Int))? = nil) throws {
        guard (1...4096).contains(maximumOpenFiles) else { throw NSError(domain: "WebKitNTFileHost.InvalidBudget", code: 1) }
        let descriptor = Darwin.open(directory.path, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW)
        guard descriptor >= 0 else { throw NSError(domain: NSPOSIXErrorDomain, code: Int(errno)) }
        if let gameDirectory {
            let game = Darwin.open(gameDirectory.path, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW)
            guard game >= 0 else { let code = errno; Darwin.close(descriptor); throw NSError(domain: NSPOSIXErrorDomain, code: Int(code)) }
            gameRoot = game
        } else { gameRoot = nil }
        root = descriptor; self.readFile = readFile
        self.maximumOpenFiles = maximumOpenFiles
        self.fileAccessOwner = fileAccessOwner
        ownedDirectory = owned ? directory : nil
    }
    deinit {
        for file in files.values { Darwin.close(file.fd) }; Darwin.close(root)
        if let gameRoot { Darwin.close(gameRoot) }
        if let directory = ownedDirectory { try? FileManager.default.removeItem(at: directory) }
    }
    static func diagnosticFixture() throws -> WebKitNTFileHost {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent("WebKitNT-" + UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: false)
        do {
            try Data("123456789".utf8).write(to: directory.appendingPathComponent("sample.bin"))
            try Data("unicode".utf8).write(to: directory.appendingPathComponent("旅行🎮.bin"))
            try FileManager.default.createSymbolicLink(atPath: directory.appendingPathComponent("escape.bin").path,
                                                       withDestinationPath: "/etc/passwd")
            return try WebKitNTFileHost(directory: directory, owned: true, maximumOpenFiles: 64)
        } catch { try? FileManager.default.removeItem(at: directory); throw error }
    }
    private struct Transfer {
        let address: UInt64
        let bytes: [UInt8]
        let size: Int
        let partial: Bool
    }
    private func transfers(_ value: Any?, input: Bool) throws -> [Transfer] {
        guard let ranges = value as? [[String: Any]], ranges.count <= 16 else { throw protocolError() }
        var total = 0
        return try ranges.map { range in
            guard let text = range["address"] as? String, text.count == 16, let address = UInt64(text, radix: 16) else { throw protocolError() }
            let bytes: [UInt8], size: Int
            if input {
                guard let values = range["bytes"] as? [Int], values.allSatisfy({ (0...255).contains($0) }) else { throw protocolError() }
                bytes = values.map(UInt8.init); size = bytes.count
            } else {
                guard let capacity = range["size"] as? Int, capacity >= 0 else { throw protocolError() }
                bytes = []; size = capacity
            }
            let maximum = input ? 65536 : 8 * 1024 * 1024 + 16
            guard size <= maximum, total <= maximum - size, !address.addingReportingOverflow(UInt64(size)).overflow else { throw protocolError() }
            total += size
            return Transfer(address: address, bytes: bytes, size: size, partial: range["partial"] as? Bool == true)
        }
    }
    private func protocolError() -> NSError { NSError(domain: "WebKitNTFile", code: 1) }
    private func bytes(_ inputs: [Transfer], at address: UInt64, count: Int) throws -> [UInt8] {
        guard count >= 0, count <= 65536, !address.addingReportingOverflow(UInt64(count)).overflow else { throw protocolError() }
        guard let range = inputs.first(where: { address >= $0.address && address - $0.address <= UInt64($0.size) &&
            UInt64(count) <= UInt64($0.size) - (address - $0.address) }) else { throw protocolError() }
        let start = Int(address - range.address); return Array(range.bytes[start..<start + count])
    }
    private func word(_ data: [UInt8], _ at: Int = 0, _ count: Int = 8) -> UInt64 {
        data[at..<at + count].enumerated().reduce(0) { $0 | UInt64($1.element) << ($1.offset * 8) }
    }
    private func encoded(_ value: UInt64) -> [Int] { (0..<8).map { Int(value >> ($0 * 8) & 255) } }
    private func matchingName(_ fd: Int32, _ requested: String, insensitive: Bool) -> String? {
        // Even a case-sensitive NT lookup must enumerate: the host volume
        // may be case-insensitive and openat alone would accept a wrong case.
        let copy = openat(fd, ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW); guard copy >= 0 else { return nil }
        guard let directory = fdopendir(copy) else { Darwin.close(copy); return nil }
        defer { closedir(directory) }
        var found: String?
        while let entry = readdir(directory) {
            let name = withUnsafePointer(to: &entry.pointee.d_name) {
                $0.withMemoryRebound(to: CChar.self, capacity: Int(entry.pointee.d_namlen) + 1) { String(cString: $0) }
            }
            if name == requested { return name }
            if insensitive && name.compare(requested, options: [.caseInsensitive], locale: Locale(identifier: "en_US_POSIX")) == .orderedSame {
                // Ambiguous case-folded names are rejected instead of selecting
                // a different host file unpredictably.
                if found != nil { return nil }; found = name
            }
        }
        return found
    }
    private func openPath(_ name: String, insensitive: Bool, attributesOnly: Bool = false, directoryOnly: Bool = false) -> (UInt32, Int32) {
        guard name.hasPrefix("\\??\\C:\\"), !name.contains("\0"), !name.contains("/") else { return (0xc0000033, -1) }
        if (attributesOnly || directoryOnly) && name == "\\??\\C:\\" {
            let fd = dup(root); return fd < 0 ? (0xc000009a, -1) : (0, fd)
        }
        var components = name.dropFirst(7).split(separator: "\\", omittingEmptySubsequences: false).map(String.init)
        if directoryOnly && components.last == "" { components.removeLast() }
        guard !components.isEmpty, components.count <= 32,
              components.allSatisfy({ !$0.isEmpty && $0 != "." && $0 != ".." && !$0.contains(":") }) else { return (0xc0000033, -1) }
        let mountedGame = gameRoot != nil && (insensitive ? components[0].lowercased() == "game" : components[0] == "game")
        if mountedGame { components.removeFirst() }
        var directory = dup(mountedGame ? gameRoot! : root); guard directory >= 0 else { return (0xc000009a, -1) }
        defer { Darwin.close(directory) }
        if components.isEmpty {
            guard attributesOnly || directoryOnly else { return (0xc00000ba, -1) }
            let fd = dup(directory); return fd < 0 ? (0xc000009a, -1) : (0, fd)
        }
        for (i, component) in components.enumerated() {
            guard let actual = matchingName(directory, component, insensitive: insensitive) else { return (0xc0000034, -1) }
            let last = i == components.count - 1
            if attributesOnly {
                var entry = stat()
                if fstatat(directory, actual, &entry, AT_SYMLINK_NOFOLLOW) == 0,
                    entry.st_mode & S_IFMT == S_IFLNK { return (0xc0000022, -1) }
            }
            let fd = openat(directory, actual, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK | (last ? 0 : O_DIRECTORY))
            guard fd >= 0 else {
                return (errno == ENOENT ? 0xc0000034 : errno == ENOTDIR ? 0xc000003a : 0xc0000022, -1)
            }
            if last {
                var info = stat()
                guard fstat(fd, &info) == 0,
                    directoryOnly ? info.st_mode & S_IFMT == S_IFDIR :
                    info.st_mode & S_IFMT == S_IFREG || (attributesOnly && info.st_mode & S_IFMT == S_IFDIR)
                else { Darwin.close(fd); return (directoryOnly ? 0xc0000103 : 0xc00000ba, -1) }
                return (0, fd)
            }
            Darwin.close(directory); directory = fd
        }
        return (0xc0000033, -1)
    }
    // Pinned Wine DOS wildcard semantics, restricted to ASCII directory names
    // and masks. Unsupported Unicode/case tables fail explicitly rather than
    // silently selecting a different host file or claiming an empty directory.
    private func directoryMatch(_ name: String, _ pattern: String, insensitive: Bool) -> Bool {
        var n = Array((name == ".." ? "." : name).utf8), p = Array(pattern.utf8)
        if insensitive {
            n = n.map { (97...122).contains($0) ? $0 - 32 : $0 }
            p = p.map { (97...122).contains($0) ? $0 - 32 : $0 }
        }
        var memo: [Int: Bool] = [:]
        func match(_ a: Int, _ b: Int) -> Bool {
            let key = a * (p.count + 1) + b
            if let known = memo[key] { return known }
            let result: Bool
            if b == p.count { result = a == n.count }
            else if a == n.count { result = p[b...].allSatisfy { [42,60,62,34].contains($0) } }
            else {
                switch p[b] {
                case 42: result = match(a,b+1) || match(a+1,b)
                case 63: result = match(a+1,b+1)
                case 62:
                    if n[a] == 46 {
                        var next = b+1; while next < p.count && p[next] == 62 { next += 1 }
                        result = match(next == p.count ? a+1 : a,next)
                    } else { result = match(a+1,b+1) }
                case 60:
                    // DOS_STAR consumes through the final dot, but not a
                    // following extension. Try every permitted boundary.
                    let lastDot = n[a...].lastIndex(of:46), end = lastDot.map { $0+1 } ?? n.count
                    result = (a...end).contains { match($0,b+1) }
                default: result = (p[b] == 34 ? 46 : p[b]) == n[a] && match(a+1,b+1)
                }
            }
            memo[key] = result; return result
        }
        return match(0,0)
    }
    private func directorySnapshot(_ file: File, pattern: String) -> (UInt32, [DirectoryEntry]) {
        guard pattern.utf8.count <= 255, pattern.utf8.allSatisfy({ $0 > 0 && $0 < 128 && $0 != 47 && $0 != 92 && $0 != 58 })
        else { return (0xc00000bb,[]) }
        let descriptor = openat(file.fd,".",O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW)
        guard descriptor >= 0 else { return (0xc0000185,[]) }
        guard let stream = fdopendir(descriptor) else { Darwin.close(descriptor); return (0xc0000185,[]) }
        defer { closedir(stream) }
        var entries: [DirectoryEntry] = [], visited = 0
        if directoryMatch(".",pattern,insensitive:file.insensitive) {
            var own = stat(); guard fstat(file.fd,&own) == 0 else { return (0xc0000185,[]) }
            entries.append(DirectoryEntry(name:".",info:own))
        }
        if directoryMatch("..",pattern,insensitive:file.insensitive) {
            // Resolve the logical Windows parent beneath our owned mounts;
            // never enumerate or stat the selected folder's host-side '..'.
            var bare = file.name
            while bare.hasSuffix("\\") && bare.count > 7 { bare.removeLast() }
            let parent = bare == "\\??\\C:\\" ? bare : String(bare[...bare.lastIndex(of:"\\")!]),
                (status,fd) = openPath(parent,insensitive:file.insensitive,directoryOnly:true)
            guard status == 0 else { return (status,[]) }; defer { Darwin.close(fd) }
            var info = stat(); guard fstat(fd,&info) == 0 else { return (0xc0000185,[]) }
            entries.append(DirectoryEntry(name:"..",info:info))
        }
        while true {
            errno = 0
            guard let entry = readdir(stream) else { return errno == 0 ? (0,entries) : (0xc0000185,[]) }
            let name = withUnsafePointer(to: &entry.pointee.d_name) {
                $0.withMemoryRebound(to: CChar.self,capacity: Int(entry.pointee.d_namlen)+1) { String(cString:$0) }
            }
            if name == "." || name == ".." { continue }
            visited += 1; if visited > 4096 { return (0xc000009a,[]) }
            guard name.utf8.allSatisfy({ $0 > 0 && $0 < 128 }) else { return (0xc00000bb,[]) }
            if !directoryMatch(name,pattern,insensitive:file.insensitive) { continue }
            var info = stat()
            guard fstatat(file.fd,name,&info,AT_SYMLINK_NOFOLLOW) == 0 else { return (0xc0000185,[]) }
            guard [S_IFREG,S_IFDIR].contains(info.st_mode & S_IFMT) else { return (0xc00000bb,[]) }
            entries.append(DirectoryEntry(name:name,info:info))
        }
    }
    // FILE_BASIC_INFORMATION contains four signed NT timestamps, a DWORD
    // attribute mask and four zero padding bytes (AMD64 pack(8), 40 bytes).
    private func basicInformation(_ info: stat, name: String) -> [Int]? {
        var result: [Int] = []
        for time in [info.st_birthtimespec, info.st_atimespec, info.st_mtimespec, info.st_ctimespec] {
            guard (0..<1_000_000_000).contains(time.tv_nsec) else { return nil }
            let seconds = Int64(time.tv_sec).addingReportingOverflow(11_644_473_600)
            guard !seconds.overflow else { return nil }
            let ticks = seconds.partialValue.multipliedReportingOverflow(by: 10_000_000)
            guard !ticks.overflow else { return nil }
            let timestamp = ticks.partialValue.addingReportingOverflow(Int64(time.tv_nsec / 100))
            guard !timestamp.overflow else { return nil }
            result += encoded(UInt64(bitPattern: timestamp.partialValue))
        }
        var attributes: UInt64 = 0
        if info.st_mode & (S_IWUSR | S_IWGRP | S_IWOTH) == 0 { attributes |= 1 }
        let component = name.split(separator: "\\").last.map(String.init) ?? ""
        if component.hasPrefix(".") && component != "." && component != ".." || info.st_flags & UInt32(UF_HIDDEN) != 0 { attributes |= 2 }
        if info.st_mode & S_IFMT == S_IFDIR { attributes |= 0x10 }
        if attributes == 0 { attributes = 0x80 }
        result += encoded(attributes); return result
    }
    private func queryAttributes(_ input: [Transfer], _ output: [Transfer], objectAddress: UInt64,
                                 informationAddress: UInt64, full: Bool = false,
                                 reply: (UInt32, [[Int]]) throws -> [String: Any]) throws -> [String: Any] {
        let outputBytes = full ? 56 : 40
        guard informationAddress != 0, informationAddress % 8 == 0, output.count == 1,
              output[0].address == informationAddress, output[0].size == outputBytes, output[0].partial,
              objectAddress != 0, objectAddress % 8 == 0, input.count == 3,
              input.allSatisfy({ !$0.partial && $0.address != 0 }) else { throw protocolError() }
        let end = informationAddress.addingReportingOverflow(UInt64(outputBytes))
        guard !end.overflow, input.allSatisfy({ $0.address + UInt64($0.size) <= informationAddress ||
            end.partialValue <= $0.address }) else { throw protocolError() }
        guard input[0].address == objectAddress, input[0].size == 48 else { throw protocolError() }
        let object = input[0].bytes
        guard word(object, 0, 4) == 48, word(object, 8) == 0,
              word(object, 24, 4) & ~UInt64(0x40) == 0,
              word(object, 32) == 0, word(object, 40) == 0 else { return try reply(0xc00000bb, [[]]) }
        guard input[1].address == word(object, 16), input[1].address % 8 == 0,
              input[1].size == 16 else { throw protocolError() }
        let string = input[1].bytes, length = Int(word(string, 0, 2))
        guard length > 0, length <= 2048, length % 2 == 0, length <= Int(word(string, 2, 2))
        else { return try reply(0xc0000033, [[]]) }
        guard input[2].address == word(string, 8), input[2].address % 2 == 0,
              input[2].size == length else { throw protocolError() }
        // Distinct exact snapshots cannot ambiguously describe the same guest
        // bytes, and the native reply cannot overwrite a copied path record.
        for i in input.indices { for j in input.indices where j > i {
            guard input[i].address + UInt64(input[i].size) <= input[j].address ||
                  input[j].address + UInt64(input[j].size) <= input[i].address else { throw protocolError() }
        } }
        guard let name = String(data: Data(input[2].bytes), encoding: .utf16LittleEndian)
        else { return try reply(0xc0000033, [[]]) }
        let (status, fd) = openPath(name, insensitive: word(object, 24, 4) & 0x40 != 0, attributesOnly: true)
        guard status == 0 else { return try reply(status, [[]]) }
        defer { Darwin.close(fd) }
        var info = stat()
        guard fstat(fd, &info) == 0, let data = basicInformation(info, name: name)
        else { return try reply(0xc0000185, [[]]) }
        if full {
            guard info.st_size >= 0, info.st_blocks >= 0 else { return try reply(0xc0000185,[[]]) }
            let directory = info.st_mode & S_IFMT == S_IFDIR
            let allocation = UInt64(info.st_blocks).multipliedReportingOverflow(by:512)
            guard !allocation.overflow, allocation.partialValue <= UInt64(Int64.max) else { return try reply(0xc0000185,[[]]) }
            // Exact FILE_NETWORK_OPEN_INFORMATION (56 bytes). Wine exposes
            // zero file sizes for directories, retaining truthful attributes.
            let fullData = Array(data.prefix(32)) + encoded(directory ? 0 : allocation.partialValue) +
                encoded(directory ? 0 : UInt64(info.st_size)) + Array(data.suffix(8))
            return try reply(0,[fullData])
        }
        return try reply(0, [data])
    }
    // Caller owns one serial queue for this process's file table and callbacks.
    func handle(_ request: [String: Any], registers: [UInt64]) throws -> [String: Any] {
        guard registers.count == 16 else { throw protocolError() }
        requests += 1
        let number = registers[0], input = try transfers(request["input"], input: true), output = try transfers(request["output"], input: false)
        let kind = request["kind"] as? String
        guard let id = request["id"] as? Int, id > 0, request["version"] as? Int == 1,
              ["syscall", "wine-nt"].contains(kind ?? ""), [6, 15, 17,39, 51,53, 61, 85,190].contains(number) else { throw protocolError() }
        func reply(_ status: UInt32, _ data: [[Int]]) throws -> [String: Any] {
            guard data.count == output.count, data.enumerated().allSatisfy({ $0.element.count <= output[$0.offset].size &&
                (output[$0.offset].partial || $0.element.count == output[$0.offset].size) }) else { throw protocolError() }
            return ["version": 1, "id": id, "handled": true, "result": String(format: "%016llx", UInt64(status)),
                "output": data.enumerated().map { ["address": String(format: "%016llx", output[$0.offset].address), "bytes": $0.element] }]
        }
        if number == 15 {
            guard input.isEmpty, output.isEmpty else { throw protocolError() }
            guard let file = files.removeValue(forKey: registers[10]) else { return try reply(0xc0000008, []) }
            Darwin.close(file.fd); closes += 1; return try reply(0, [])
        }
        // JS has preflighted all guest pointer ranges before any native file I/O.
        if input.isEmpty && output.isEmpty { return try reply(0xc0000005, []) }
        if number == 61 || number == 190 {
            guard request["version"] as? Int == 1, id > 0 else { throw protocolError() }
            return try queryAttributes(input, output, objectAddress: registers[10], informationAddress: registers[2], full:number == 190, reply: reply)
        }
        let count = number == 17 || number == 39 ? 5 : number == 51 ? 6 : number == 85 || number == 53 ? 11 : 9
        var args = [registers[10], registers[2], registers[8], registers[9]]
        let stack = registers[4].addingReportingOverflow(kind == "wine-nt" ? 48 : 40)
        guard !stack.overflow else { throw protocolError() }
        let stackBytes = try bytes(input, at: stack.partialValue, count: (count - 4) * 8)
        for i in 0..<count - 4 { args.append(word(stackBytes, i * 8)) }
        // The AMD64 slots are eight bytes, but ACCESS_MASK and ULONG are
        // four-byte parameters. Only the low32 bits belong to these values;
        // real callers leave arbitrary upper stack padding. Pointers/HANDLEs
        // retain all64 bits, including AllocationSize and EaBuffer.
        if number == 51 || number == 85 {
            for i in number == 85 ? [1, 5, 6, 7, 8, 10] : [1, 4, 5] {
                args[i] &= 0xffffffff
            }
        }
        func checkOutputs(_ expected: [(UInt64, Int)]) throws {
            guard expected.count == output.count, expected.enumerated().allSatisfy({ i, e in
                output[i].address == e.0 && output[i].size == e.1 && output[i].partial }) else { throw protocolError() }
            guard expected[0].0 != 0, expected[0].0 % 8 == 0 else { throw protocolError() }
            if expected.count > 1 && expected.allSatisfy({ $0.1 > 0 }) {
                let a = expected[0], b = expected[1]
                guard a.0 + UInt64(a.1) <= b.0 || b.0 + UInt64(b.1) <= a.0 else { throw protocolError() }
            }
        }
        func iosb(_ status: UInt32, _ information: UInt64 = 0) -> [Int] { encoded(UInt64(status)) + encoded(information) }
        if number == 53 {
            args[6] &= 0xffffffff; args[7] &= 0xffffffff; args[8] &= 0xff; args[10] &= 0xff
            let length = Int(args[6]), kind = args[7], offsets: [UInt64:Int] = [1:64,2:68,3:94,12:12]
            guard length <= 60000 else { throw protocolError() }
            try checkOutputs([(args[4],16),(args[5],length)])
            for i in input.indices {
                guard !input[i].partial else { throw protocolError() }
                for other in Array(input.prefix(i)) + output where input[i].size > 0 && other.size > 0 {
                    guard input[i].address + UInt64(input[i].size) <= other.address ||
                          other.address + UInt64(other.size) <= input[i].address else { throw protocolError() }
                }
            }
            func failed(_ status: UInt32) throws -> [String:Any] { try reply(status,[iosb(status),[]]) }
            guard args[1] == 0, args[2] == 0 else { return try failed(0xc00000bb) }
            guard let fixed = offsets[kind] else { return try failed(0xc0000003) }
            guard length >= ((fixed+2+7) & ~7) else { return try failed(0xc0000004) }
            guard var file = files[args[0]] else { return try failed(0xc0000008) }
            guard file.directory else { return try failed(0xc000000d) }
            guard file.access & 1 != 0 else { return try failed(0xc0000022) }
            var pattern: String?
            if args[9] != 0 {
                guard args[9] % 8 == 0 else { throw protocolError() }
                let string = try bytes(input,at:args[9],count:16), size = Int(word(string,0,2))
                guard size <= 510, size % 2 == 0, size <= Int(word(string,2,2)) else { return try failed(0xc000000d) }
                if size > 0 {
                    guard word(string,8) != 0, word(string,8) % 2 == 0 else { throw protocolError() }
                    guard let value = String(data:Data(try bytes(input,at:word(string,8),count:size)),encoding:.utf16LittleEndian)
                    else { return try failed(0xc000000d) }; pattern = value
                }
                guard input.count == (size > 0 ? 3 : 2) else { throw protocolError() }
            } else {
                guard input.count == 1 else { throw protocolError() }
            }
            let fresh = file.scan == nil
            if fresh || args[10] != 0 && pattern != nil && pattern != file.scan?.pattern {
                let chosen = pattern ?? "*", (status,entries) = directorySnapshot(file,pattern:chosen)
                guard status == 0 else { return try failed(status) }
                file.scan = DirectoryScan(pattern:chosen,entries:entries)
            }
            if args[10] != 0 { file.scan!.index = 0 }
            var scan = file.scan!, data: [Int] = [], previous: Int?
            var status: UInt32 = 0
            while scan.index < scan.entries.count {
                let entry = scan.entries[scan.index], name = Array(entry.name.utf16).flatMap { [Int($0 & 255),Int($0 >> 8)] },
                    start = (data.count+7) & ~7, capacity = length-start-fixed
                if !data.isEmpty && capacity < name.count { break }
                guard capacity >= 0 else { break }
                var record = [Int](repeating:0,count:fixed)
                func put(_ at:Int,_ value:UInt64,_ count:Int = 4) { record.replaceSubrange(at..<at+count,with:encoded(value).prefix(count)) }
                if kind == 12 { put(8,UInt64(name.count)) }
                else {
                    guard entry.info.st_size >= 0, entry.info.st_blocks >= 0,
                          let basic = basicInformation(entry.info,name:entry.name) else { return try failed(0xc0000185) }
                    record.replaceSubrange(8..<40,with:basic.prefix(32))
                    let directory = entry.info.st_mode & S_IFMT == S_IFDIR,
                        allocation = UInt64(entry.info.st_blocks).multipliedReportingOverflow(by:512)
                    guard !allocation.overflow, allocation.partialValue <= UInt64(Int64.max) else { return try failed(0xc0000185) }
                    put(40,directory ? 0 : UInt64(entry.info.st_size),8); put(48,directory ? 0 : allocation.partialValue,8)
                    record.replaceSubrange(56..<60,with:basic[32..<36]); put(60,UInt64(name.count))
                    // This virtual volume has no DOS8.3 aliases or EAs. All
                    // short-name and EA fields are therefore truthfully zero.
                }
                if let prior = previous { data.replaceSubrange(prior..<prior+4,with:encoded(UInt64(start-prior)).prefix(4)) }
                data += [Int](repeating:0,count:start-data.count); previous = start
                data += record + name.prefix(capacity); scan.index += 1
                if capacity < name.count { status = 0x80000005; break }
                if args[8] != 0 { break }
            }
            file.scan = scan; files[args[0]] = file; directoryQueries += 1
            if data.isEmpty { return try failed(fresh && scan.entries.isEmpty ? 0xc000000f : 0x80000006) }
            return try reply(status,[iosb(status,UInt64(data.count)),data])
        }
        if number == 39 {
            let length = Int(args[3] & 0xffffffff), infoClass = UInt32(truncatingIfNeeded:args[4])
            guard length <= 60000 else { throw protocolError() }
            try checkOutputs([(args[1],16)])
            guard input.count == (infoClass == 14 && length >= 8 ? 2 : 1) else { throw protocolError() }
            for range in input where range.size > 0 {
                guard range.address + UInt64(range.size) <= args[1] || args[1] + 16 <= range.address else { throw protocolError() }
            }
            func failed(_ status:UInt32) throws -> [String:Any] { try reply(status,[iosb(status)]) }
            guard var file = files[args[0]] else { return try failed(0xc0000008) }
            guard !file.directory else { return try failed(0xc000000d) }
            guard infoClass == 14 else { return try failed(0xc00000bb) }
            guard length >= 8 else { return try failed(0xc00000f1) }
            guard args[2] != 0, input[1].address == args[2], input[1].size == 8, !input[1].partial else { throw protocolError() }
            let position = Int64(bitPattern:word(try bytes(input,at:args[2],count:8)))
            guard position >= 0 else { return try failed(0xc000000d) }
            // All read-only I/O uses pread and this shared per-handle cursor.
            // Seeking changes only the owned cursor, never file contents.
            file.position = position; files[args[0]] = file; positionChanges += 1
            return try reply(0,[iosb(0)])
        }
        if number == 17 {
            let length = Int(args[3] & 0xffffffff), infoClass = UInt32(truncatingIfNeeded: args[4])
            guard length <= 60000 else { throw protocolError() }
            try checkOutputs([(args[1],16),(args[2],length)])
            guard length == 0 || args[2] != 0 else { throw protocolError() }
            for range in input { for dest in output where range.size > 0 && dest.size > 0 {
                guard range.address + UInt64(range.size) <= dest.address || dest.address + UInt64(dest.size) <= range.address else { throw protocolError() }
            }}
            func failed(_ status: UInt32) throws -> [String: Any] { try reply(status,[iosb(status),[]]) }
            guard let file = files[args[0]] else { return try failed(0xc0000008) }
            let needed: Int
            switch infoClass {
            case 4: needed = 40
            case 5: needed = 24
            case 6,14,20: needed = 8
            case 8,16,17: needed = 4
            default: return try failed(0xc00000bb)
            }
            guard length >= needed else { return try failed(0xc0000004) }
            if infoClass == 4 && file.access & 0x80 == 0 { return try failed(0xc0000022) }
            var st = stat()
            guard fstat(file.fd,&st) == 0, st.st_size >= 0, st.st_blocks >= 0 else { return try failed(0xc0000185) }
            let data: [Int]
            switch infoClass {
            case 4:
                guard let basic = basicInformation(st,name:file.name) else { return try failed(0xc0000185) }
                data = basic
            case 5:
                let allocation = UInt64(st.st_blocks).multipliedReportingOverflow(by:512)
                guard !allocation.overflow, allocation.partialValue <= UInt64(Int64.max) else { return try failed(0xc0000185) }
                data = encoded(file.directory ? 0 : allocation.partialValue) + encoded(file.directory ? 0 : UInt64(st.st_size)) +
                    Array(encoded(UInt64(st.st_nlink)).prefix(4)) + [st.st_nlink == 0 ? 1 : 0,file.directory ? 1 : 0,0,0]
            case 6: data = encoded(UInt64(st.st_ino))
            case 8: data = Array(encoded(UInt64(file.access)).prefix(4))
            case 14: data = encoded(UInt64(file.position))
            case 16: data = Array(encoded(UInt64(file.options & 0x3e)).prefix(4))
            case 17: data = [0,0,0,0] // Buffered read handles support byte alignment.
            case 20: data = encoded(UInt64(st.st_size))
            default: throw protocolError()
            }
            informationQueries += 1
            return try reply(0,[iosb(0,UInt64(data.count)),data])
        }
        if number == 51 || number == 85 {
            try checkOutputs([(args[0], 8), (args[3], 16)])
            func failed(_ status: UInt32) throws -> [String: Any] { try reply(status, [[], iosb(status)]) }
            let object = try bytes(input, at: args[2], count: 48)
            guard word(object, 0, 4) == 48, word(object, 8) == 0, word(object, 24, 4) & ~UInt64(0x40) == 0,
                  word(object, 32) == 0, word(object, 40) == 0 else { return try failed(0xc00000bb) }
            let string = try bytes(input, at: word(object, 16), count: 16), length = Int(word(string, 0, 2))
            guard length > 0, length <= 2048, length % 2 == 0, length <= Int(word(string, 2, 2)) else { return try failed(0xc0000033) }
            let path = try bytes(input, at: word(string, 8), count: length)
            guard let name = String(data: Data(path), encoding: .utf16LittleEndian) else { return try failed(0xc0000033) }
            // NtCreateFile with FILE_OPEN is the normal Win32 CreateFileW
            // read path. No create/truncate/write/EA operation is implemented.
            let sharing = args[number == 51 ? 4 : 6], options = args[number == 51 ? 5 : 8]
            if number == 85 {
                guard args[4] == 0, args[5] & ~UInt64(0x80) == 0, args[7] == 1,
                      args[9] == 0, args[10] == 0 else { return try failed(0xc00000bb) }
            }
            guard args[1] & ~UInt64(0x80120089) == 0, args[1] & 0x80000001 != 0,
                  args[1] & 0x100000 != 0, sharing > 0, sharing & ~UInt64(7) == 0,
                  [0x60,0x21,0x4021].contains(options) else { return try failed(0xc00000bb) }
            guard files.count < maximumOpenFiles else { handleLimitFailures += 1; return try failed(0xc000011f) }
            let directory = options == 0x21 || options == 0x4021,
                insensitive = word(object,24,4) & 0x40 != 0
            let (status, fd) = openPath(name, insensitive: insensitive,directoryOnly:directory)
            guard status == 0 else { return try failed(status) }
            var access = UInt32(truncatingIfNeeded:args[1])
            if access & 0x80000000 != 0 { access = (access & ~0x80000000) | 0x120089 }
            let handle = nextHandle; nextHandle += 4
            files[handle] = File(fd: fd,name:name,access:access,options:UInt32(options),directory:directory,insensitive:insensitive); opens += 1
            peakHandles = max(peakHandles, files.count)
            return try reply(0, [encoded(handle), iosb(0, 1)]) // FILE_OPENED
        }
        let length = Int(args[6] & 0xffffffff)
        guard length <= 8 * 1024 * 1024 else { throw protocolError() }
        try checkOutputs([(args[4], 16), (args[5], length)])
        func failed(_ status: UInt32) throws -> [String: Any] { try reply(status, [iosb(status), []]) }
        // These owned handles are synchronous and have no completion port.
        // An APC context is an opaque value, not a guest pointer to inspect.
        // Wine's synchronous regular-file path only uses it when queuing an
        // actual APC; a null callback therefore permits any context value.
        guard args[1] == 0, args[2] == 0, args[8] == 0 else { return try failed(0xc00000bb) }
        guard var file = files[args[0]] else { return try failed(0xc0000008) }
        guard !file.directory else { return try failed(0xc00000ba) }
        let offsetWord = args[7] == 0 ? UInt64.max - 1 : word(try bytes(input, at: args[7], count: 8))
        let offset = offsetWord == UInt64.max - 1 ? file.position : Int64(bitPattern: offsetWord)
        guard offset >= 0, offset <= Int64.max - Int64(length) else { return try failed(0xc000000d) }
        if length == 0 { return try reply(0, [iosb(0), []]) }
        var data = [UInt8](repeating: 0, count: length), countRead: Int
        if let readFile {
            preparationCalls += 1
            let (status, count) = data.withUnsafeMutableBytes { readFile(file.fd, UInt64(offset), $0) }
            guard status == 0 else { preparationFailures += 1; return try failed(status) }
            guard (0...length).contains(count) else { throw protocolError() }; countRead = count
        } else {
            repeat { countRead = data.withUnsafeMutableBytes { pread(file.fd, $0.baseAddress, length, off_t(offset)) } } while countRead < 0 && errno == EINTR
        }
        guard countRead >= 0 else { return try failed(0xc0000185) }
        reads += 1
        // Like Wine's synchronous pread+lseek path, explicit EOF reads still
        // move the shared file position to the requested offset.
        file.position = offset + Int64(countRead); files[args[0]] = file
        guard countRead > 0 else { return try failed(0xc0000011) }
        bytesRead += countRead
        return try reply(0, [iosb(0, UInt64(countRead)), data.prefix(countRead).map(Int.init)])
    }
}
