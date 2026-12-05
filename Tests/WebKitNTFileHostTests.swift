// Independent native adapter checks; no browser, game or user file involved.
import Foundation
import Darwin

#if !PC_WEBKIT_CLOUD_FILES_TEST
@main
#endif
struct NTFileHostTests {
    static var checks = 0
    static func check(_ value: Bool, _ message: String) throws {
        checks += 1
        if !value { throw NSError(domain: "NTFileHostTests: " + message, code: checks) }
    }
    static func hex(_ value: UInt64) -> String { String(format: "%016llx", value) }
    static func encoded(_ value: UInt64) -> [Int] { (0..<8).map { Int(value >> ($0 * 8) & 255) } }
    static func word(_ data: [Int], _ offset: Int = 0) -> UInt64 {
        data[offset..<offset + 8].enumerated().reduce(0) { $0 | UInt64($1.element) << ($1.offset * 8) }
    }
    static func status(_ reply: [String: Any]) -> UInt64 { UInt64(reply["result"] as! String, radix: 16)! }
    static func outputs(_ reply: [String: Any]) -> [[Int]] { (reply["output"] as! [[String: Any]]).map { $0["bytes"] as! [Int] } }
    static func request(_ number: UInt64, _ args: [UInt64], wine: Bool = false,
                        input: [[String: Any]] = [], output: [[String: Any]] = []) -> ([String: Any], [UInt64]) {
        var regs = [UInt64](repeating: 0, count: 16); regs[0] = number; regs[4] = 0x8000
        for (i, index) in [10,2,8,9].enumerated() where i < args.count { regs[index] = args[i] }
        var inputs = input
        if args.count > 4 { inputs.insert(["address": hex(wine ? 0x8030 : 0x8028), "bytes": args.dropFirst(4).flatMap(encoded)], at: 0) }
        return (["version": 1, "id": 1, "kind": wine ? "wine-nt" : "syscall", "input": inputs, "output": output], regs)
    }
    static func range(_ address: UInt64, _ size: Int) -> [String: Any] { ["address": hex(address), "size": size, "partial": true] }
    static func open(_ host: WebKitNTFileHost, path: String = "\\??\\C:\\SAMPLE.BIN", access: UInt64 = 0x100001,
                     options: UInt64 = 0x60, attributes: UInt64 = 0x40, root: UInt64 = 0, wine: Bool = false,
                     create: Bool = false, disposition:UInt64 = 1, allocation:UInt64 = 0, ea:UInt64 = 0, sharing:UInt64? = nil,
                     upperScalarBits: UInt64 = 0, scalarOverrides: [Int: UInt64] = [:]) throws -> [String: Any] {
        let name = Array(path.utf16).flatMap { [Int($0 & 255), Int($0 >> 8)] }
        let object = encoded(48) + encoded(root) + encoded(0x2100) + encoded(attributes) + encoded(0) + encoded(0)
        let string = [name.count & 255, name.count >> 8, name.count & 255, name.count >> 8, 0,0,0,0] + encoded(0x2200)
        var args:[UInt64] = create ? [0x3000,access,0x2000,0x3010,allocation,0x80,sharing ?? 3,disposition,options,ea,0] :
            [0x3000,access,0x2000,0x3010,sharing ?? 1,options]
        for i in create ? [1,5,6,7,8,10] : [1,4,5] { args[i] |= upperScalarBits & 0xffffffff00000000 }
        for (i,value) in scalarOverrides { args[i] = value }
        let (req, regs) = request(create ? 85 : 51, args, wine: wine,
            input: [["address": hex(0x2000), "bytes": object], ["address": hex(0x2100), "bytes": string], ["address": hex(0x2200), "bytes": name]],
            output: [range(0x3000,8), range(0x3010,16)])
        return try host.handle(req, registers: regs)
    }
    static func read(_ host: WebKitNTFileHost, handle: UInt64, length: UInt64, offset: UInt64? = nil,
                     event: UInt64 = 0, routine: UInt64 = 0, context: UInt64 = 0, wine: Bool = false) throws -> [String: Any] {
        let input: [[String: Any]] = offset.map { [["address": hex(0x2500), "bytes": encoded($0)]] } ?? []
        let (req, regs) = request(6,[handle,event,routine,context,0x3000,0x4000,length,offset == nil ? 0 : 0x2500,0], wine: wine,
                                 input: input,output:[range(0x3000,16),range(0x4000,Int(length))])
        return try host.handle(req, registers: regs)
    }
    static func readContextTests() throws {
        let host = try WebKitNTFileHost.diagnosticFixture()
        for wine in [false,true] {
            let opened = try open(host,wine:wine), handle = word(outputs(opened)[0])
            for context:UInt64 in [0,0x7ffff0f240,0x12345678ffffffff,UInt64.max] {
                let reply = try read(host,handle:handle,length:3,offset:0,context:context,wine:wine)
                try check(status(reply)==0 && outputs(reply)[1]==[49,50,51] && word(outputs(reply)[0],8)==3,
                          "Synchronous read does not dereference or reject an opaque APC context without a callback")
                try check(word(outputs(try information(host,handle:handle,infoClass:14,length:8,wine:wine))[1])==3,
                          "Opaque context preserves normal explicit-read cursor updates")
            }
            let before = host.reads
            for (event,routine):(UInt64,UInt64) in [(1,0),(0,1)] {
                let reply = try read(host,handle:handle,length:3,event:event,routine:routine,context:UInt64.max,wine:wine)
                try check(status(reply)==0xc00000bb && outputs(reply)[1].isEmpty && host.reads==before,
                          "Unsupported completion event or callback never causes I/O")
            }
            let continued = try read(host,handle:handle,length:2,context:UInt64.max,wine:wine)
            try check(status(continued)==0 && outputs(continued)[1]==[52,53],"Rejected callback leaves the sequential cursor intact")
            let eof = try read(host,handle:handle,length:3,offset:20,context:UInt64.max,wine:wine)
            try check(status(eof)==0xc0000011 && outputs(eof)[1].isEmpty && word(outputs(eof)[0],8)==0,
                      "Opaque context does not invent data beyond the actual EOF")
            try check(word(outputs(try information(host,handle:handle,infoClass:14,length:8,wine:wine))[1])==20,
                      "Synchronous explicit EOF read retains its requested file position")
            _ = try close(host,handle)
        }
        try check(host.liveHandles==0,"Read-context checks release all handles")
    }
    static func close(_ host: WebKitNTFileHost, _ handle: UInt64) throws -> [String: Any] {
        let (req, regs) = request(15,[handle]); return try host.handle(req, registers: regs)
    }
    static func directory(_ host: WebKitNTFileHost, _ handle: UInt64, pattern: String? = nil,
                          restart: Bool = false, single: Bool = false, length: Int = 8192,
                          kind: UInt64 = 3, event: UInt64 = 0, routine: UInt64 = 0,
                          wine: Bool = false, padding: UInt64 = 0) throws -> [String:Any] {
        var copied: [[String:Any]] = []
        if let pattern {
            let text = Array(pattern.utf16).flatMap { [Int($0 & 255),Int($0 >> 8)] },
                descriptor = [text.count & 255,text.count >> 8,text.count & 255,text.count >> 8,0,0,0,0] + encoded(0x2200)
            copied = [["address":hex(0x2100),"bytes":descriptor]]
            if !text.isEmpty { copied.append(["address":hex(0x2200),"bytes":text]) }
        }
        let (r,regs) = request(53,[handle,event,routine,UInt64.max,0x3000,0x4000,
            padding | UInt64(length),padding | kind,padding | (single ? 1 : 0),pattern == nil ? 0 : 0x2100,
            padding | (restart ? 1 : 0)],wine:wine,input:copied,output:[range(0x3000,16),range(0x4000,length)])
        return try host.handle(r,registers:regs)
    }
    static func directoryNames(_ data: [Int], kind: UInt64 = 3) throws -> [String] {
        let fixed = [UInt64(1):64,2:68,3:94,12:12][kind]!, field = kind == 12 ? 8 : 60
        var at = 0, result: [String] = []
        func dword(_ i:Int) -> Int { (0..<4).reduce(0) { $0 | data[i+$1] << ($1*8) } }
        while at < data.count {
            try check(at % 8 == 0 && at+fixed <= data.count,"Directory record starts at a valid eight-byte boundary")
            let length = dword(at+field), next = dword(at)
            try check(length % 2 == 0 && at+fixed+length <= data.count,"Directory filename occupies its exact bounded UTF16 span")
            result.append(String(data:Data(data[at+fixed..<at+fixed+length].map(UInt8.init)),encoding:.utf16LittleEndian)!)
            if next == 0 { break }
            try check(next % 8 == 0 && next >= fixed+length && at+next < data.count,"NextEntryOffset links owned distinct records")
            at += next
        }
        return result
    }
    static func directoryTests() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent("Directory-"+UUID().uuidString),
            game = root.appendingPathComponent("game")
        try FileManager.default.createDirectory(at:game,withIntermediateDirectories:true)
        defer { try? FileManager.default.removeItem(at:root) }
        try Data("alpha".utf8).write(to:game.appendingPathComponent("Alpha.asi"))
        try Data("beta-data".utf8).write(to:game.appendingPathComponent("beta.ASI"))
        try Data().write(to:game.appendingPathComponent("plain.bin"))
        try FileManager.default.createDirectory(at:game.appendingPathComponent("sub"),withIntermediateDirectories:false)
        let host = try WebKitNTFileHost(directory:root,gameDirectory:game)
        for wine in [false,true] {
            let opened = try open(host,path:"\\??\\C:\\game\\",options:0x4021,wine:wine),h = word(outputs(opened)[0])
            try check(status(opened)==0,"Wine FindFirstFile's directory/access/backup-intent open succeeds beneath the mounted root")
            let standard = outputs(try information(host,handle:h,wine:wine))[1]
            try check(standard[21]==1 && word(standard)==0 && word(standard,8)==0,"Directory standard information reports a directory with no file-data size")
            for kind:UInt64 in [1,2,3,12] {
                let r = try directory(host,h,pattern:"*.asi",restart:true,kind:kind,wine:wine,padding:0x7f00000000000000),o = outputs(r)
                try check(status(r)==0 && word(o[0],8)==UInt64(o[1].count),"Directory IOSB describes exactly the returned records")
                try check(Set(try directoryNames(o[1],kind:kind))==Set(["Alpha.asi","beta.ASI"]),"Original mask uses case-insensitive extension matching and excludes unrelated files")
                try check(status(try directory(host,h,kind:kind,wine:wine))==0x80000006,"Completed enumeration reports NO_MORE_FILES")
            }
            let first = try directory(host,h,pattern:"*.asi",restart:true,single:true,wine:wine),
                firstName = try directoryNames(outputs(first)[1])[0],
                next = try directory(host,h,pattern:"plain.bin",single:true,wine:wine),nextName = try directoryNames(outputs(next)[1])[0]
            try check(firstName != nextName && Set([firstName,nextName])==Set(["Alpha.asi","beta.ASI"]),"Independent enumeration cursor retains its first mask until restart")
            try check(status(try directory(host,h,single:true,wine:wine))==0x80000006,"Single-entry exhaustion does not duplicate a record")
            try check(try directoryNames(outputs(directory(host,h,pattern:"plain.bin",restart:true,wine:wine))[1])==["plain.bin"],"Explicit restart can select a new pinned-Wine search mask")
            let missing = try directory(host,h,pattern:"*.absent",restart:true,wine:wine)
            try check(status(missing)==0x80000006 && outputs(missing)[1].isEmpty,"Restarted missing search reports no more entries")
            let short = try directory(host,h,pattern:"*.asi",restart:true,single:true,length:96,wine:wine),s = outputs(short)
            try check(status(short)==0x80000005 && s[1].count==96 && word(s[0],8)==96,"First oversized name returns the truthful truncated record and BUFFER_OVERFLOW")
            let continued = try directory(host,h,single:true,wine:wine)
            try check(status(continued)==0 && (try directoryNames(outputs(continued)[1])).count==1,"Truncated first entry advances only its own enumeration cursor")
            let before = host.directoryQueries
            for (length,kind,event,routine,expected):(Int,UInt64,UInt64,UInt64,UInt64) in [
                (95,3,0,0,0xc0000004),(8192,55,0,0,0xc0000003),(8192,3,1,0,0xc00000bb),(8192,3,0,1,0xc00000bb)] {
                let r = try directory(host,h,pattern:"*.asi",restart:true,length:length,kind:kind,event:event,routine:routine,wine:wine)
                try check(status(r)==expected && outputs(r)[1].isEmpty && host.directoryQueries==before,"Rejected directory query does not enumerate or advance state")
            }
            try check(status(try read(host,handle:h,length:1,wine:wine))==0xc00000ba,"Byte reads do not treat a directory as a regular file")
            let (seek,seekRegs) = seekRequest(handle:h,position:1,wine:wine)
            try check(status(try host.handle(seek,registers:seekRegs))==0xc000000d,"Directory enumeration has no writable byte cursor")
            _ = try close(host,h)
            try check(status(try directory(host,h,wine:wine))==0xc0000008,"Closed directory handle cannot be reused")
            let emptyOpen = try open(host,path:"\\??\\C:\\game\\sub\\",options:0x21,wine:wine),empty = word(outputs(emptyOpen)[0])
            try check(status(try directory(host,empty,pattern:"*.asi",wine:wine))==0xc000000f,"Fresh unmatched search reports NO_SUCH_FILE")
            let dots = try directory(host,empty,pattern:"*",restart:true,wine:wine)
            try check(Set(try directoryNames(outputs(dots)[1]))==Set([".",".."]),"Dot entries describe the owned logical Windows directory and parent")
            try check(Array(outputs(dots)[1][56..<60])==[16,0,0,0],"Logical dot entries retain directory attributes without inventing a hidden bit")
            _ = try close(host,empty)
        }
        try check(host.liveHandles==0,"Directory handles and snapshots are all closed")
        let opened = try open(host,path:"\\??\\C:\\game\\",options:0x21),h = word(outputs(opened)[0])
        let unicode = game.appendingPathComponent("旅行.asi");try Data().write(to:unicode)
        try check(status(try directory(host,h,pattern:"*.asi"))==0xc00000bb,"Unsupported Unicode directory case tables fail explicitly rather than silently omitting a file")
        try FileManager.default.removeItem(at:unicode)
        let link = game.appendingPathComponent("escape.asi")
        try FileManager.default.createSymbolicLink(atPath:link.path,withDestinationPath:"/etc/passwd")
        try check(status(try directory(host,h,pattern:"*.asi"))==0xc00000bb,"Enumeration does not follow a matching host symlink")
        _ = try close(host,h)
        try check(host.liveHandles==0,"Failed directory snapshots release every iterator and file handle")
    }
    static func informationRequest(handle:UInt64, infoClass:UInt64=5, length:UInt64=24, wine:Bool=false,
                                   iosb:UInt64=0x3000, destination:UInt64=0x4000) -> ([String:Any],[UInt64]) {
        request(17,[handle,iosb,destination,length,infoClass],wine:wine,
                output:[range(iosb,16),range(destination,Int(length & 0xffffffff))])
    }
    static func information(_ host:WebKitNTFileHost, handle:UInt64, infoClass:UInt64=5,
                            length:UInt64=24, wine:Bool=false) throws -> [String:Any] {
        let (r,regs)=informationRequest(handle:handle,infoClass:infoClass,length:length,wine:wine)
        return try host.handle(r,registers:regs)
    }
    static func seekRequest(handle:UInt64,position:UInt64,length:UInt64=8,kind:UInt64=14,wine:Bool=false) -> ([String:Any],[UInt64]) {
        let copied:[[String:Any]]=(kind & 0xffffffff)==14 && (length & 0xffffffff)>=8 ?
            [["address":hex(0x2400),"bytes":encoded(position)]] : []
        return request(39,[handle,0x3000,0x2400,length,kind],wine:wine,input:copied,output:[range(0x3000,16)])
    }
    static func seekTests() throws {
        let host=try WebKitNTFileHost.diagnosticFixture()
        for wine in [false,true] {
            let opened=try open(host,wine:wine),h=word(outputs(opened)[0])
            for offset:UInt64 in [0,2,9,0x100000003] {
                for padding:UInt64 in [0,0x7f00000000000000,0xffffffff00000000] {
                    let (r,regs)=seekRequest(handle:h,position:offset,length:padding|8,kind:padding|14,wine:wine)
                    let before=host.positionChanges,reply=try host.handle(r,registers:regs)
                    try check(status(reply)==0&&outputs(reply)==[encoded(0)+encoded(0)]&&host.positionChanges==before+1,
                              "Position change masks scalar padding and publishes exact IOSB")
                    let query=try information(host,handle:h,infoClass:14,length:8,wine:wine)
                    try check(word(outputs(query)[1])==offset,"Query observes exact 64-bit file position")
                }
            }
            for (offset,length,kind,expected):(UInt64,UInt64,UInt64,UInt64) in [
                (UInt64.max,8,14,0xc000000d),(0x8000000000000000,8,14,0xc000000d),
                (0,7,14,0xc00000f1),(0,0,14,0xc00000f1),(0,8,20,0xc00000bb)] {
                let (r,regs)=seekRequest(handle:h,position:offset,length:length,kind:kind,wine:wine),before=host.positionChanges
                let reply=try host.handle(r,registers:regs)
                try check(status(reply)==expected&&host.positionChanges==before,"Failed seek never changes position or file contents")
                try check(word(outputs(try information(host,handle:h,infoClass:14,length:8,wine:wine))[1])==0x100000003,
                          "Failed seek preserves the previous 64-bit offset")
            }
            let (zero,zeroRegs)=seekRequest(handle:h,position:2,wine:wine)
            _=try host.handle(zero,registers:zeroRegs)
            try check(outputs(try read(host,handle:h,length:3,wine:wine))[1]==[51,52,53],"Actual native read follows the shared seek cursor")
            let (bad,badRegs)=seekRequest(handle:h+4,position:0,wine:wine)
            try check(status(try host.handle(bad,registers:badRegs))==0xc0000008,"Unknown seek handle fails")
            var malformed=zero,inputs=zero["input"] as! [[String:Any]]
            inputs[1]["bytes"]=[1];malformed["input"]=inputs;let before=host.positionChanges
            var rejected=false;do{_=try host.handle(malformed,registers:zeroRegs)}catch{rejected=true}
            try check(rejected&&host.positionChanges==before,"Truncated seek snapshot has no cursor side effect")
            _=try close(host,h)
            try check(status(try host.handle(zero,registers:zeroRegs))==0xc0000008&&host.liveHandles==0,"Closed seek handle stays invalid")
        }
    }
    static func informationTests() throws {
        let directory=FileManager.default.temporaryDirectory.appendingPathComponent("FileInfo-"+UUID().uuidString)
        try FileManager.default.createDirectory(at:directory,withIntermediateDirectories:false)
        defer { try? FileManager.default.removeItem(at:directory) }
        let file=directory.appendingPathComponent("sample.bin");try Data("123456789".utf8).write(to:file)
        let host=try WebKitNTFileHost(directory:directory,maximumOpenFiles:64)
        for wine in [false,true] {
            let opened=try open(host,access:0x80100080,wine:wine,create:true),h=word(outputs(opened)[0])
            var st=stat();try check(stat(file.path,&st)==0,"Independent native file metadata")
            for padding:UInt64 in [0,0x7f00000000000000,0xffffffff00000000] {
                let r=try information(host,handle:h,infoClass:padding|5,length:padding|64,wine:wine),o=outputs(r)
                try check(status(r)==0&&o[0]==encoded(0)+encoded(24)&&o[1].count==24,"FileStandardInformation precise IOSB/size/padding")
                try check(word(o[1])==UInt64(st.st_blocks)*512&&word(o[1],8)==9,"Actual allocation/EOF from owned fd")
                try check(o[1][16..<20]==encoded(UInt64(st.st_nlink))[0..<4]&&o[1][20..<24].allSatisfy({$0==0}),"Links/delete/directory and struct padding")
            }
            for (kind,size):(UInt64,Int) in [(4,40),(5,24),(6,8),(8,4),(14,8),(16,4),(17,4),(20,8)] {
                let r=try information(host,handle:h,infoClass:kind,length:128,wine:wine)
                try check(status(r)==0&&outputs(r)[1].count==size&&word(outputs(r)[0],8)==UInt64(size),"Bounded file metadata class \(kind)")
                if kind==8 {try check(outputs(r)[1]==Array(encoded(0x120089).prefix(4)),"GENERIC_READ expands to granted file access")}
                if kind==16 {try check(outputs(r)[1]==[32,0,0,0],"Synchronous mode excludes non-directory constraint")}
                for n in [0,1,UInt64(size-1)] {
                    let small=try information(host,handle:h,infoClass:kind,length:n,wine:wine)
                    try check(status(small)==0xc0000004&&outputs(small)[1].isEmpty&&word(outputs(small)[0],8)==0,"Short file info fails without buffer writes")
                }
            }
            _=try read(host,handle:h,length:3,wine:wine)
            let position=try information(host,handle:h,infoClass:14,length:8,wine:wine)
            try check(word(outputs(position)[1])==3,"Query reports actual shared handle read position")
            _=try information(host,handle:h,wine:wine)
            let remaining=try read(host,handle:h,length:3,wine:wine)
            try check(outputs(remaining)[1]==[52,53,54],"Metadata queries never advance file position")
            for bad in [UInt64(0),UInt64.max,h+4] {
                let r=try information(host,handle:bad,wine:wine)
                try check(status(r)==0xc0000008&&outputs(r)[1].isEmpty,"Unknown file identity rejected")
            }
            let unsupported=try information(host,handle:h,infoClass:18,length:128,wine:wine)
            try check(status(unsupported)==0xc00000bb&&outputs(unsupported)[1].isEmpty,"Unimplemented aggregate info does not invent metadata")
            for change in [0,1,2,3] {
                var (r,regs)=informationRequest(handle:h,wine:wine)
                var out=r["output"] as! [[String:Any]],input=r["input"] as! [[String:Any]]
                if change==0 {out[1]["address"]=hex(0x3008)}
                if change==1 {out[1]["size"]=23}
                if change==2 {out[0]["partial"]=false}
                if change==3 {input[0]["address"]=hex(0x4000)}
                r["output"]=out;r["input"]=input;let before=host.informationQueries
                var rejected=false;do{_=try host.handle(r,registers:regs)}catch{rejected=true}
                try check(rejected&&host.informationQueries==before,"Malformed metadata snapshot has no native query")
                regs[0]=17
            }
            _=try close(host,h)
            let closed=try information(host,handle:h,wine:wine)
            try check(status(closed)==0xc0000008&&host.liveHandles==0,"Closed file cannot be queried or resurrected")
        }
        let minimal=try open(host,access:0x100001),h=word(outputs(minimal)[0])
        try check(status(try information(host,handle:h,infoClass:4,length:40))==0xc0000022,"Basic metadata requires FILE_READ_ATTRIBUTES")
        try check(status(try information(host,handle:h))==0,"File size does not require FILE_READ_ATTRIBUTES")
        // Path replacement must never switch a query to another file.
        try FileManager.default.moveItem(at:file,to:directory.appendingPathComponent("original.bin"))
        try Data([1,2]).write(to:file)
        try check(word(outputs(try information(host,handle:h))[1],8)==9,"Queries use owned fd after pathname replacement")
        _=try close(host,h)
        let fd=Darwin.open(file.path,O_RDWR);try check(fd>=0,"Open authored sparse fixture")
        try check(ftruncate(fd,off_t(0x100000000+123))==0,"Create >4GiB logical sparse fixture without payload")
        Darwin.close(fd)
        let large=try open(host),largeHandle=word(outputs(large)[0])
        try check(word(outputs(try information(host,handle:largeHandle))[1],8)==0x100000000+123,"64-bit actual EOF is not truncated")
        _=try close(host,largeHandle);try check(host.liveHandles==0,"All metadata test handles cleaned")
    }
    static func attributesRequest(path: String, wine: Bool = false, flags: UInt64 = 0x40,
                                  root: UInt64 = 0, full: Bool = false) -> ([String: Any], [UInt64]) {
        let name = Array(path.utf16).flatMap { [Int($0 & 255), Int($0 >> 8)] }
        let object = encoded(48) + encoded(root) + encoded(0x2100) + encoded(flags) + encoded(0) + encoded(0)
        let string = [name.count & 255, name.count >> 8, name.count & 255, name.count >> 8, 0,0,0,0] + encoded(0x2200)
        var (req, regs) = request(full ? 190 : 61,[0x2000,0x3000],wine:wine,
            input:[["address":hex(0x2000),"bytes":object],["address":hex(0x2100),"bytes":string],
                   ["address":hex(0x2200),"bytes":name]], output:[range(0x3000,full ? 56 : 40)])
        // This two-argument syscall must not examine an untrusted guest stack
        // or the two unused argument registers under either original route.
        regs[4] = UInt64.max; regs[8] = UInt64.max; regs[9] = UInt64.max
        req["id"] = 2; return (req,regs)
    }
    static func attributes(_ host: WebKitNTFileHost, path: String, wine: Bool = false,
                           flags: UInt64 = 0x40, root: UInt64 = 0, full: Bool = false) throws -> [String: Any] {
        let (req,regs) = attributesRequest(path:path,wine:wine,flags:flags,root:root,full:full)
        return try host.handle(req,registers:regs)
    }
    static func attributeTests() throws {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent("WebKitNTAttributes-"+UUID().uuidString,isDirectory:true)
        try FileManager.default.createDirectory(at:directory,withIntermediateDirectories:false)
        defer { try? FileManager.default.removeItem(at:directory) }
        for name in ["ordinary.bin","readonly.bin",".hidden.bin","旅行🎮.bin"] {
            try Data("native metadata".utf8).write(to:directory.appendingPathComponent(name))
        }
        let subdirectory=directory.appendingPathComponent("Subfolder",isDirectory:true)
        try FileManager.default.createDirectory(at:subdirectory,withIntermediateDirectories:false)
        try Data("nested".utf8).write(to:subdirectory.appendingPathComponent("Nested.bin"))
        try check(chmod(directory.appendingPathComponent("readonly.bin").path,0o444)==0,"Independent readonly fixture permissions")
        try FileManager.default.createSymbolicLink(atPath:directory.appendingPathComponent("escape.bin").path,withDestinationPath:"/etc/passwd")
        try FileManager.default.createSymbolicLink(atPath:directory.appendingPathComponent("linked-dir").path,withDestinationPath:subdirectory.path)
        let host=try WebKitNTFileHost(directory:directory)
        for wine in [false,true] {
            for (name,mask):(String,UInt64) in [("ordinary.bin",0x80),("readonly.bin",1),(".hidden.bin",2),
                ("旅行🎮.bin",0x80),("Subfolder",0x10),("Subfolder\\Nested.bin",0x80)] {
                let path="\\??\\C:\\"+name,reply=try attributes(host,path:path,wine:wine),data=outputs(reply)
                try check(status(reply)==0 && data.count==1 && data[0].count==40,"Exact FILE_BASIC_INFORMATION for "+name)
                let nativePath=directory.appendingPathComponent(name.replacingOccurrences(of:"\\",with:"/"))
                var native=stat()
                try check(lstat(nativePath.path,&native)==0,"Independent filesystem metadata exists")
                let nativeTimes=[native.st_birthtimespec,native.st_atimespec,native.st_mtimespec,native.st_ctimespec]
                for i in 0..<4 {
                    let ticks=word(data[0],i*8)
                    try check(ticks/10_000_000 == UInt64(nativeTimes[i].tv_sec)+11_644_473_600 &&
                        ticks%10_000_000 == UInt64(nativeTimes[i].tv_nsec/100),"Real native timestamp "+String(i)+" for "+name)
                }
                try check(word(data[0],32)==mask,"Truthful attributes and zero ABI padding for "+name)
                try check(host.liveHandles==0 && host.opens==0 && host.reads==0 && host.closes==0 && host.bytesRead==0,
                    "Attribute query publishes no handle and changes no open/read/close counters")
                let network=try attributes(host,path:path,wine:wine,full:true),networkData=outputs(network)[0]
                try check(status(network)==0&&networkData.count==56,"Exact FILE_NETWORK_OPEN_INFORMATION")
                try check(Array(networkData.prefix(32))==Array(data[0].prefix(32))&&word(networkData,48)==mask,
                    "Full metadata preserves actual timestamps, attribute flags and zero padding")
                let directory = native.st_mode & S_IFMT == S_IFDIR
                let allocation:UInt64 = directory ? 0 : UInt64(native.st_blocks)*512
                let end:UInt64 = directory ? 0 : UInt64(native.st_size)
                try check(word(networkData,32)==allocation&&word(networkData,40)==end,"Full metadata returns real allocation and EOF; directories expose zero sizes")
            }
            let folded=try attributes(host,path:"\\??\\C:\\sUbFoLdEr\\nEsTeD.BiN",wine:wine)
            try check(status(folded)==0 && word(outputs(folded)[0],32)==0x80,"Case-insensitive directory and final component lookup")
            let exact=try attributes(host,path:"\\??\\C:\\ordinary.bin",wine:wine,flags:0)
            try check(status(exact)==0,"Exact-case attribute query without OBJ_CASE_INSENSITIVE")
            let root=try attributes(host,path:"\\??\\C:\\",wine:wine)
            try check(status(root)==0 && word(outputs(root)[0],32)&0x10 != 0,"Owned drive root is a real directory")
            for (path,expected):(String,UInt64) in [
                ("\\??\\C:\\missing.bin",0xc0000034),("\\??\\C:\\escape.bin",0xc0000022),
                ("\\??\\C:\\linked-dir\\Nested.bin",0xc0000022),
                ("\\??\\C:\\..\\ordinary.bin",0xc0000033),("\\??\\C:\\.\\ordinary.bin",0xc0000033),
                ("\\??\\D:\\ordinary.bin",0xc0000033),("C:\\ordinary.bin",0xc0000033),
                ("\\??\\C:\\ordinary.bin:stream",0xc0000033),("\\??\\C:\\ordinary.bin/evil",0xc0000033),
                ("\\??\\C:\\ordinary.bin\0evil",0xc0000033)] {
                let failure=try attributes(host,path:path,wine:wine)
                try check(status(failure)==expected && outputs(failure)==[[]] && host.liveHandles==0,
                    "Attribute path failure is confined and publishes no metadata: "+path)
                let networkFailure=try attributes(host,path:path,wine:wine,full:true)
                try check(status(networkFailure)==expected&&outputs(networkFailure)==[[]]&&host.liveHandles==0,
                    "Full metadata rejects invalid paths without publishing bytes or handles")
            }
            for values in [(UInt64(0x80),UInt64(0)),(0x40,1)] {
                let failure=try attributes(host,path:"\\??\\C:\\ordinary.bin",wine:wine,flags:values.0,root:values.1)
                try check(status(failure)==0xc00000bb && outputs(failure)==[[]],"Unsupported object flags or root handle fail explicitly")
            }
            let preflight=request(61,[0x2000,0x3000],wine:wine),failure=try host.handle(preflight.0,registers:preflight.1)
            try check(status(failure)==0xc0000005 && outputs(failure).isEmpty,"Guest pointer preflight failure performs no metadata I/O")
        }
        let valid=attributesRequest(path:"\\??\\C:\\ordinary.bin")
        func malformed(_ mutate:(inout [String:Any],inout [UInt64])->Void,_ reason:String) throws {
            var req=valid.0,regs=valid.1;mutate(&req,&regs)
            let before=(host.opens,host.reads,host.closes,host.liveHandles,host.bytesRead)
            var rejected=false;do { _=try host.handle(req,registers:regs) } catch { rejected=true }
            try check(rejected && before.0==host.opens && before.1==host.reads && before.2==host.closes &&
                before.3==host.liveHandles && before.4==host.bytesRead,"Malformed attribute declaration: "+reason)
        }
        for size in [0,32,39,41,48] {
            try malformed({ req,_ in req["output"]=[range(0x3000,size)] },"exact 40-byte capacity "+String(size))
        }
        try malformed({ req,_ in req["output"]=[["address":hex(0x3000),"size":40]] },"failure output must permit zero bytes")
        try malformed({ req,_ in req["output"]=[] },"missing output")
        try malformed({ req,_ in req["output"]=[range(0x3000,40),range(0x4000,40)] },"extra output")
        try malformed({ req,_ in req["output"]=[range(0x3008,40)] },"wrong output address")
        try malformed({ req,_ in req["id"]=0 },"invalid request identifier")
        try malformed({ req,_ in req["version"]=2 },"unknown protocol version")
        try malformed({ req,_ in req["kind"]="other" },"unknown NT calling convention")
        try malformed({ req,regs in regs[2]=0;req["output"]=[range(0,40)] },"null output")
        try malformed({ req,regs in regs[2]=0x3001;req["output"]=[range(0x3001,40)] },"unaligned output")
        try malformed({ req,regs in regs[2]=UInt64.max-7;req["output"]=[range(UInt64.max-7,40)] },"overflowing output")
        for address:UInt64 in [0x2000,0x2100,0x2200] {
            try malformed({ req,regs in regs[2]=address;req["output"]=[range(address,40)] },"output aliases copied input")
        }
        for index in 0..<3 {
            try malformed({ req,_ in var input=req["input"] as! [[String:Any]];input.remove(at:index);req["input"]=input },"missing copied input")
            try malformed({ req,_ in var input=req["input"] as! [[String:Any]],bytes=input[index]["bytes"] as! [Int];bytes.removeLast();input[index]["bytes"]=bytes;req["input"]=input },"truncated copied input")
            try malformed({ req,_ in var input=req["input"] as! [[String:Any]];input[index]["partial"]=true;req["input"]=input },"partial input declaration")
            try malformed({ req,_ in var input=req["input"] as! [[String:Any]];input[index]["address"]=hex(0x6000);req["input"]=input },"copied input does not match its guest pointer")
        }
        try malformed({ req,_ in var input=req["input"] as! [[String:Any]];input.append(["address":hex(0x8000),"bytes":encoded(0)]);req["input"]=input },"unused stack snapshot is rejected")
        try malformed({ req,regs in regs[10]=0;var input=req["input"] as! [[String:Any]];input[0]["address"]=hex(0);req["input"]=input },"null object attributes")
        try malformed({ req,regs in regs[10]=0x2001;var input=req["input"] as! [[String:Any]];input[0]["address"]=hex(0x2001);req["input"]=input },"unaligned OBJECT_ATTRIBUTES")
        try malformed({ req,_ in
            var input=req["input"] as! [[String:Any]],object=input[0]["bytes"] as! [Int]
            object.replaceSubrange(16..<24,with:encoded(0x2101));input[0]["bytes"]=object;input[1]["address"]=hex(0x2101);req["input"]=input
        },"unaligned UNICODE_STRING")
        try malformed({ req,_ in
            var input=req["input"] as! [[String:Any]],string=input[1]["bytes"] as! [Int]
            string.replaceSubrange(8..<16,with:encoded(0x2201));input[1]["bytes"]=string;input[2]["address"]=hex(0x2201);req["input"]=input
        },"unaligned UTF16 path")
        try malformed({ req,_ in
            var input=req["input"] as! [[String:Any]],object=input[0]["bytes"] as! [Int]
            object.replaceSubrange(16..<24,with:encoded(0x2000));input[0]["bytes"]=object;input[1]["address"]=hex(0x2000);req["input"]=input
        },"overlapping copied object/string inputs")
        // Invalid UNICODE_STRING semantic values fail with NTSTATUS and no
        // partial FILE_BASIC_INFORMATION, instead of leaking a host exception.
        for (length,maximum) in [(0,0),(1,2),(2049,2050),(12,10)] {
            var req=valid.0,input=req["input"] as! [[String:Any]],string=input[1]["bytes"] as! [Int]
            string[0]=length&255;string[1]=length>>8;string[2]=maximum&255;string[3]=maximum>>8
            input[1]["bytes"]=string;req["input"]=input
            let reply=try host.handle(req,registers:valid.1)
            try check(status(reply)==0xc0000033 && outputs(reply)==[[]],"Invalid UTF16 length has no metadata output")
        }
        var badUnicode=valid.0,input=badUnicode["input"] as! [[String:Any]],string=input[1]["bytes"] as! [Int]
        string[0]=2;string[1]=0;string[2]=2;string[3]=0;input[1]["bytes"]=string;input[2]["bytes"]=[0,0xd8];badUnicode["input"]=input
        let invalidUnicode=try host.handle(badUnicode,registers:valid.1)
        try check(status(invalidUnicode)==0xc0000033 && outputs(invalidUnicode)==[[]],"Unpaired surrogate cannot select another host path")
        for offset in [0,32,40] {
            var req=valid.0,input=req["input"] as! [[String:Any]],object=input[0]["bytes"] as! [Int]
            object.replaceSubrange(offset..<offset+8,with:encoded(offset==0 ? 47 : 1));input[0]["bytes"]=object;req["input"]=input
            let reply=try host.handle(req,registers:valid.1)
            try check(status(reply)==0xc00000bb && outputs(reply)==[[]],"Unsupported OBJECT_ATTRIBUTES length/security pointer publishes no metadata")
        }
        let descriptorCount = { (0..<1024).filter { fcntl(Int32($0),F_GETFD) >= 0 }.count }
        let descriptorsBefore=descriptorCount()
        for _ in 0..<128 {
            let reply=try attributes(host,path:"\\??\\C:\\ordinary.bin")
            try check(status(reply)==0 && host.liveHandles==0,"Repeated queries release temporary descriptors")
        }
        try check(descriptorCount()==descriptorsBefore,"Repeated metadata queries close every temporary native fd")
        let directoryOpen=try open(host,path:"\\??\\C:\\Subfolder")
        try check(status(directoryOpen)==0xc00000ba && host.liveHandles==0,"Attribute directory support does not enable directory read-open")
        var handles:[UInt64]=[]
        for _ in 0..<64 { let reply=try open(host,path:"\\??\\C:\\ordinary.bin");handles.append(word(outputs(reply)[0])) }
        let before=(host.opens,host.reads,host.closes),atCapacity=try attributes(host,path:"\\??\\C:\\ordinary.bin")
        try check(status(atCapacity)==0 && host.liveHandles==64 && before.0==host.opens && before.1==host.reads && before.2==host.closes,
            "Metadata query uses no file-table slot even when all 64 handles are owned")
        let contents=try read(host,handle:handles[0],length:6)
        try check(outputs(contents)[1]==Array("native".utf8).map(Int.init),"Attribute query leaves existing handle position unchanged")
        for handle in handles { _=try close(host,handle) }
        try check(host.liveHandles==0,"Independent attribute fixture releases every persistent handle")
    }
    static func handleBudgetTests() throws {
        let directory=FileManager.default.temporaryDirectory.appendingPathComponent("NTBudget-"+UUID().uuidString)
        try FileManager.default.createDirectory(at:directory,withIntermediateDirectories:false)
        defer { try? FileManager.default.removeItem(at:directory) }
        try Data("123456789".utf8).write(to:directory.appendingPathComponent("sample.bin"))
        let descriptors = { (0..<8192).filter { fcntl(Int32($0),F_GETFD) >= 0 }.count }
        let baseline=descriptors()
        for value in [-1,0,4097,Int.max] {
            var rejected=false
            do { _=try WebKitNTFileHost(directory:directory,maximumOpenFiles:value) } catch { rejected=true }
            try check(rejected&&descriptors()==baseline,"Invalid file-table budget opens no descriptors")
        }
        for wine in [false,true] {
            var owner:WebKitNTFileHost?=try WebKitNTFileHost(directory:directory)
            try check(owner!.maximumOpenFiles==1024,"Normal game file host has the bounded 1024-file budget")
            var handles:[UInt64]=[]
            for _ in 0..<1024 {
                let response=try open(owner!,wine:wine,create:true),statusCode=status(response)
                try check(statusCode==0&&outputs(response)[0].count==8,"Real descriptor open succeeds beyond the former 64-handle ceiling")
                handles.append(word(outputs(response)[0]))
            }
            try check(Set(handles).count==1024&&owner!.liveHandles==1024&&owner!.peakHandles==1024,
                      "All real open descriptors receive separate live opaque handles")
            let count=owner!.opens,exhausted=try open(owner!,wine:wine)
            try check(status(exhausted)==0xc000011f && outputs(exhausted)[0].isEmpty && word(outputs(exhausted)[1])==0xc000011f &&
                      word(outputs(exhausted)[1],8)==0 && owner!.opens==count && owner!.handleLimitFailures==1,
                      "Configured budget returns exact failing NTSTATUS/IOSB and publishes no substitute handle")
            let first=try read(owner!,handle:handles[0],length:2,offset:3,wine:wine),second=try read(owner!,handle:handles[1],length:2,wine:wine)
            try check(outputs(first)[1]==[52,53]&&outputs(second)[1]==[49,50],"Large table preserves independent real file positions")
            try check(status(try attributes(owner!,path:"\\??\\C:\\sample.bin",wine:wine))==0&&owner!.liveHandles==1024,
                      "Temporary descriptor metadata queries still work at the persistent-handle budget")
            let retired=Array(handles.prefix(64));handles.removeFirst(64)
            for handle in retired { try check(status(try close(owner!,handle))==0,"Budget pressure releases each real descriptor") }
            for _ in 0..<64 {
                let response=try open(owner!,wine:wine),h=word(outputs(response)[0]);handles.append(h)
                try check(status(response)==0 && !retired.contains(h),"Freed table capacity gets fresh non-aliasing handles")
            }
            try check(status(try read(owner!,handle:retired[0],length:1,wine:wine))==0xc0000008,
                      "Capacity reuse never revives a stale handle")
            for handle in handles { try check(status(try close(owner!,handle))==0,"All 1024 descriptor owners clean up individually") }
            try check(owner!.liveHandles==0&&owner!.peakHandles==1024,"Large-table cleanup retains only value counters")
            owner=nil;try check(descriptors()==baseline,"Normal teardown closes root and all real file descriptors")
            var forced:WebKitNTFileHost?=try WebKitNTFileHost(directory:directory,maximumOpenFiles:128)
            for _ in 0..<128 { try check(status(try open(forced!,wine:wine))==0,"Forced-close fixture owns real descriptors") }
            forced=nil;try check(descriptors()==baseline,"Forced host teardown closes every outstanding descriptor")
        }
    }
    static func main() throws {
        try handleBudgetTests()
        try attributeTests()
        try informationTests()
        try seekTests()
        try readContextTests()
        let host = try WebKitNTFileHost.diagnosticFixture()
        // Real AMD64 stack values from the failing physical read-only open:
        // ULONG upper padding is unspecified, not part of sharing/disposition.
        for wine in [false,true] { for create in [false,true] {
            for padding:UInt64 in [0x7f00000000000000,0xffffffff00000000,0x1234567800000000] {
                let r=try open(host,access:0x80100080,wine:wine,create:create,upperScalarBits:padding)
                try check(status(r)==0,"ULONG padding must not reject read-only NT file access")
                let h=word(outputs(r)[0]),contents=try read(host,handle:h,length:9,wine:wine)
                try check(outputs(contents)[1]==Array("123456789".utf8).map(Int.init),"Padded scalars read the actual owned file")
                _=try close(host,h);try check(host.liveHandles==0,"Padded scalar open owns/closes one fd")
            }
            let denied=try open(host,access:0x80100082,wine:wine,create:create,upperScalarBits:UInt64.max)
            try check(status(denied)==0xc00000bb&&host.liveHandles==0,"Real lower32 write access remains unsupported")
        }}
        for wine in [false,true] {
            let r=try open(host,access:0x80100080,wine:wine,create:true,
                scalarOverrides:[6:0x7f00000001,7:0xffffffff00000001,10:0x7f00000000])
            try check(status(r)==0,"Exact physical GTA read-only scalar words are accepted")
            let h=word(outputs(r)[0]);_=try close(host,h)
            try check(host.liveHandles==0,"Physical scalar replay cleans up")
        }
        for wine in [false,true] { for create in [false,true] {
            for sharing:UInt64 in [1,2,3,4,5,6,7] {
                let reply=try open(host,access:0x80100080,wine:wine,create:create,sharing:sharing)
                try check(status(reply)==0,"Read-only open accepts ordinary Windows sharing bits")
                let h=word(outputs(reply)[0]),contents=try read(host,handle:h,length:32,wine:wine)
                try check(outputs(contents)[1]==Array("123456789".utf8).map(Int.init),"Sharing flags never request write/delete access or change file contents")
                try check(status(try close(host,h))==0 && host.liveHandles==0,"Shared read-open releases its real fd")
            }
            for sharing:UInt64 in [0,8,UInt64.max] {
                let reply=try open(host,wine:wine,create:create,sharing:sharing)
                try check(status(reply)==0xc00000bb && outputs(reply)[0].isEmpty && host.liveHandles==0,"Unsupported sharing mask publishes no handle")
            }
        }}
        for wine in [false,true] {
            let opened=try open(host,access:0x80100080,wine:wine,create:true)
            try check(status(opened)==0 && outputs(opened)[1]==encoded(0)+encoded(1),"NtCreateFile read-only FILE_OPEN")
            let handle=word(outputs(opened)[0]),contents=try read(host,handle:handle,length:32,wine:wine)
            try check(outputs(contents)[1]==Array("123456789".utf8).map(Int.init),"NtCreateFile returns original file contents")
            try check(status(try close(host,handle))==0 && host.liveHandles==0,"NtCreateFile handle cleanup")
            for disposition:UInt64 in [0,2,3,4,5,UInt64.max] {
                let denied=try open(host,wine:wine,create:true,disposition:disposition)
                try check(status(denied)==0xc00000bb && outputs(denied)[0].isEmpty && host.liveHandles==0,
                    "Unsupported create/truncate disposition has no file operation")
            }
            for fields in [(UInt64(0x100003),UInt64(0),UInt64(0)),(0x100001,0x2500,0),(0x100001,0,0x2500)] {
                let denied=try open(host,access:fields.0,wine:wine,create:true,allocation:fields.1,ea:fields.2)
                try check(status(denied)==0xc00000bb && outputs(denied)[0].isEmpty && host.liveHandles==0,
                    "Writes/allocation/EA unsupported without side effects")
            }
            for path in ["\\??\\C:\\escape.bin","\\??\\C:\\..\\sample.bin"] {
                let denied=try open(host,path:path,wine:wine,create:true)
                try check(status(denied) != 0 && outputs(denied)[0].isEmpty && host.liveHandles==0,"NtCreateFile remains confined")
            }
            let missing=try open(host,path:"\\??\\C:\\not-present.bin",wine:wine,create:true)
            try check(status(missing)==0xc0000034 && outputs(missing)[0].isEmpty,"NtCreateFile FILE_OPEN never creates an absent file")
        }
        for wine in [false,true] {
            let opened = try open(host,wine:wine)
            try check(status(opened) == 0 && outputs(opened)[1] == encoded(0) + encoded(1),"open + FILE_OPENED")
            let handle = word(outputs(opened)[0])
            try check(handle >= 0x100000000 && host.liveHandles == 1,"owned opaque handle")
            var reply = try read(host,handle:handle,length:4,wine:wine)
            try check(status(reply) == 0 && outputs(reply)[1] == [49,50,51,52],"sequential read")
            reply = try read(host,handle:handle,length:16,offset:4,wine:wine)
            try check(status(reply) == 0 && outputs(reply)[1] == [53,54,55,56,57] && word(outputs(reply)[0],8) == 5,"short explicit read")
            reply = try read(host,handle:handle,length:4,wine:wine)
            try check(status(reply) == 0xc0000011 && outputs(reply)[1].isEmpty && word(outputs(reply)[0],8) == 0,"EOF")
            reply = try read(host,handle:handle,length:0,wine:wine)
            try check(status(reply) == 0 && outputs(reply)[1].isEmpty,"zero length")
            reply = try read(host,handle:handle,length:3,offset:0,wine:wine)
            try check(status(reply) == 0 && outputs(reply)[1] == [49,50,51],"seek-read")
            reply = try read(host,handle:handle,length:2,offset:UInt64.max - 1,wine:wine)
            try check(status(reply) == 0 && outputs(reply)[1] == [52,53],"FILE_USE_FILE_POINTER_POSITION")
            reply = try read(host,handle:handle,length:3,offset:UInt64.max,wine:wine)
            try check(status(reply) == 0xc000000d && outputs(reply)[1].isEmpty,"negative offset")
            reply = try read(host,handle:handle,length:3,event:1,wine:wine)
            try check(status(reply) == 0xc00000bb && outputs(reply)[1].isEmpty,"unsupported event fails")
            reply = try read(host,handle:handle,length:2,wine:wine)
            try check(status(reply) == 0 && outputs(reply)[1] == [54,55],"failures don't advance offset")
            let reads = host.reads, opens = host.opens
            for number: UInt64 in [6,51] {
                let (req,regs) = request(number,[0])
                let failure = try host.handle(req,registers:regs)
                try check(status(failure) == 0xc0000005 && outputs(failure).isEmpty,"pointer preflight failure")
            }
            try check(host.reads == reads && host.opens == opens,"invalid pointers cause no native I/O")
            reply = try read(host,handle:handle,length:2,wine:wine)
            try check(status(reply) == 0 && outputs(reply)[1] == [56,57],"pointer failure preserves position")
            try check(status(try close(host,handle)) == 0 && host.liveHandles == 0,"close releases fd")
            try check(status(try close(host,handle)) == 0xc0000008,"double close invalid handle")
            reply = try read(host,handle:handle,length:1,wine:wine)
            try check(status(reply) == 0xc0000008 && outputs(reply)[1].isEmpty,"closed handle can't be read")
        }
        for (path, expected): (String, UInt64) in [
            ("\\??\\C:\\missing.bin",0xc0000034),("\\??\\C:\\escape.bin",0xc0000022),
            ("\\??\\C:\\..\\sample.bin",0xc0000033),("\\??\\C:\\.\\sample.bin",0xc0000033),
            ("\\??\\C:\\sample.bin:stream",0xc0000033),("\\??\\D:\\sample.bin",0xc0000033),
            ("C:\\sample.bin",0xc0000033),("\\??\\C:\\sample.bin\0evil",0xc0000033),
            ("\\??\\C:\\sample.bin/evil",0xc0000033),("\\??\\C:\\",0xc0000033)] {
            let reply = try open(host,path:path)
            try check(status(reply) == expected && outputs(reply)[0].isEmpty && host.liveHandles == 0,"path confinement " + path)
        }
        for args in [(UInt64(0x100003),UInt64(0x60),UInt64(0)), (0x100001,0x40,0), (0x100001,0x60,1)] {
            let reply = try open(host,access:args.0,options:args.1,root:args.2)
            try check(status(reply) == 0xc00000bb && host.liveHandles == 0,"unsupported open is explicit")
        }
        let unicode = try open(host,path:"\\??\\C:\\旅行🎮.bin"), handle = word(outputs(unicode)[0])
        try check(status(unicode) == 0,"UTF16 Unicode path")
        let text = try read(host,handle:handle,length:60000)
        try check(status(text) == 0 && outputs(text)[1] == Array("unicode".utf8).map(Int.init),"bounded maximum and Unicode file bytes")
        _ = try close(host,handle)
        var handles: [UInt64] = []
        for _ in 0..<64 {
            let reply = try open(host); try check(status(reply) == 0,"handle table accepts bounded opens")
            let h = word(outputs(reply)[0]); try check(!handles.contains(h),"opaque handles aren't reused"); handles.append(h)
        }
        try check(status(try open(host)) == 0xc000011f && host.liveHandles == 64,"handle limit has no leak")
        for handle in handles { try check(status(try close(host,handle)) == 0,"table close") }
        try check(host.liveHandles == 0,"all handles released")
        let valid = request(51,[0x3000,0x100001,0x2000,0x3010,1,0x60])
        var bad = valid.0; bad["input"] = [["address":hex(UInt64.max),"bytes":[1,2]]]
        var rejected = false; do { _ = try host.handle(bad,registers:valid.1) } catch { rejected = true }
        try check(rejected && host.liveHandles == 0,"overflowing input rejected before I/O")
        try directoryTests()
        print("{\"passed\":true,\"checks\":\(checks),\"liveHandles\":\(host.liveHandles),\"nativeFileAdapter\":true}")
    }
}
