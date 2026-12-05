// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_PE_REQUIREMENTS_TEST
import Foundation
import CryptoKit
import Darwin

enum HallowPERequirementsProbe {
    enum Failure:Error {case check(String)}
    static func put(_ value:UInt64,_ offset:Int,_ width:Int,_ bytes:inout [UInt8]) {
        for n in 0..<width {bytes[offset+n]=UInt8(truncatingIfNeeded:value>>UInt64(n*8))}
    }
    static func fixture(plus:Bool=true)->Data {
        var b=[UInt8](repeating:0,count:0x1200)
        b[0]=0x4d;b[1]=0x5a;put(0x80,0x3c,4,&b);b[0x80]=0x50;b[0x81]=0x45
        put(plus ? 0x8664:0x14c,0x84,2,&b);put(1,0x86,2,&b)
        let optional=plus ? 240:224,section=0x98+optional,directory=0x98+(plus ? 112:96)
        put(UInt64(optional),0x94,2,&b);put(plus ? 0x20b:0x10b,0x98,2,&b)
        put(0x2000,0x98+16,4,&b);put(0x4000,0x98+56,4,&b);put(0x200,0x98+60,4,&b)
        put(16,0x98+(plus ? 108:92),4,&b);put(0x2000,directory+8,4,&b);put(40,directory+12,4,&b)
        put(0x1000,section+8,4,&b);put(0x2000,section+12,4,&b)
        put(0x1000,section+16,4,&b);put(0x200,section+20,4,&b)
        put(0x2080,0x200,4,&b);put(0x2100,0x20c,4,&b);put(0x2080,0x210,4,&b)
        let width=plus ? 8:4,flag:UInt64=plus ? (1<<63):(1<<31)
        put(0x2140,0x280,width,&b);put(flag|17,0x280+width,width,&b)
        for (offset,name) in [(0x300,"KERNEL32.dll"),(0x342,"CreateFileW")] {
            b.replaceSubrange(offset..<offset+name.utf8.count,with:name.utf8)
        }
        return Data(b)
    }
    static func descriptor(_ data:Data)->HallowGameIntegrity.File {
        .init(index:0,path:"owned.exe",size:Int64(data.count),sha256:HallowGameIntegrity.hash(data),
            parts:[.init(offset:0,size:Int64(data.count),sha256:HallowGameIntegrity.hash(data))])
    }
    static func capture(_ data:Data,budget:Int=HallowPERequirements.maximumReadBytes) throws -> HallowPERequirements {
        try HallowPERequirements.capture(file:descriptor(data),readBudget:budget) {offset,count in
            data.subdata(in:Int(offset)..<Int(offset)+count)
        }
    }
    static func delayFixture(plus:Bool=true,staticImports:Bool=true)->Data {
        var b=[UInt8](fixture(plus:plus))
        let directory=0x98+(plus ? 112:96)
        put(0x2300,directory+13*8,4,&b);put(64,directory+13*8+4,4,&b)
        if !staticImports {put(0,directory+8,4,&b);put(0,directory+12,4,&b)}
        // IMAGE_DELAYLOAD_DESCRIPTOR with RVA-based names and a separate INT.
        let fields:[(Int,UInt64)]=[(0x500,1),(0x504,0x2400),(0x508,0x23d0),(0x50c,0x23c0),(0x510,0x2380)]
        for (offset,value) in fields {
            put(value,offset,4,&b)
        }
        let width=plus ? 8:4,flag:UInt64=plus ? (1<<63):(1<<31)
        put(0x2480,0x580,width,&b);put(flag|23,0x580+width,width,&b)
        // Initial delay IAT values are helper addresses, never name pointers.
        put(plus ? 0x140005000:0x405000,0x5c0,width,&b)
        for (offset,name) in [(0x600,"d3d11.dll"),(0x682,"D3D11CreateDevice")] {
            b.replaceSubrange(offset..<offset+name.utf8.count,with:name.utf8)
        }
        return Data(b)
    }
    static func run() throws -> [String:Any] {
        var checks=[String]()
        func check(_ value:Bool,_ label:String) throws {
            guard value else {throw Failure.check(label)};checks.append(label)
        }
        for plus in [false,true] {
            let data=fixture(plus:plus),result=try capture(data)
            try check(result.status=="complete" && result.pe32Plus==plus && result.machine==(plus ? 0x8664:0x14c),
                "PE\(plus ? 64:32) metadata from source")
            try check(result.libraries==[.init(name:"KERNEL32.dll",symbols:[.init(name:"CreateFileW",ordinal:nil),.init(name:nil,ordinal:17)])],
                "PE\(plus ? 64:32) exact named and ordinal imports")
            try check(result.matches(file:descriptor(data),machine:plus ? 0x8664:0x14c),"validated report binds source\(plus)")
        }
        let original=fixture(),directory=0x98+112
        var fallback=[UInt8](original);put(0,0x200,4,&fallback)
        try check(try capture(Data(fallback)).status=="complete","unbound IAT fallback")
        put(1,0x204,4,&fallback)
        try check(try capture(Data(fallback)).issue=="bound-iat-without-lookup","bound IAT is not treated as name RVAs")
        for plus in [false,true] {
            for withStatic in [false,true] {
                let data=delayFixture(plus:plus,staticImports:withStatic),scanned=try capture(data)
                var delayed=HallowPERequirements.Library(name:"d3d11.dll",symbols:[.init(name:"D3D11CreateDevice",ordinal:nil),.init(name:nil,ordinal:23)])
                delayed.delayLoaded=true
                let expected=withStatic ? [try capture(fixture(plus:plus)).libraries[0],delayed]:[delayed]
                try check(scanned.version==2 && scanned.status=="complete" && scanned.delayImports==true && scanned.libraries==expected,
                    "PE\(plus ? 64:32) named and ordinal delay imports; static=\(withStatic)")
                try check(scanned.matches(file:descriptor(data),machine:plus ? 0x8664:0x14c),"delay report validates \(plus)/\(withStatic)")
            }
        }
        var delay=[UInt8](original);put(0x2300,directory+13*8,4,&delay);put(32,directory+13*8+4,4,&delay)
        let emptyDelay=try capture(Data(delay))
        try check(emptyDelay.status=="complete" && emptyDelay.delayImports==true && emptyDelay.libraries.count==1,
            "empty terminated delay directory is inspected")
        let delayedData=delayFixture(),delayedFile=descriptor(delayedData),scannedDelay=try capture(delayedData)
        var current=HallowGameInspection.inspect(delayedData,file:delayedFile);current.requirements=scannedDelay
        let legacyDelay=HallowPERequirements(version:1,inputSHA256:delayedFile.sha256,status:"partial",issue:"delay-imports-not-scanned",
            machine:scannedDelay.machine,pe32Plus:scannedDelay.pe32Plus,delayImports:true,bytesRead:200,readCalls:8,
            libraries:scannedDelay.libraries.filter({$0.delayLoaded != true}))
        var legacy=current;legacy.requirements=legacyDelay
        try check(legacy.matches(delayedFile),"historical partial delay report stays valid")
        try check(try legacy.merging(current)==current && current.merging(legacy)==current,"resume upgrades delay facts in both directions")
        let legacyStatic=HallowPERequirements(version:1,inputSHA256:descriptor(original).sha256,status:"complete",issue:nil,
            machine:0x8664,pe32Plus:true,delayImports:false,bytesRead:200,readCalls:8,libraries:try capture(original).libraries)
        var oldStatic=HallowGameInspection.inspect(original,file:descriptor(original)),newStatic=oldStatic
        oldStatic.requirements=legacyStatic;newStatic.requirements=try capture(original)
        try check(try oldStatic.merging(newStatic)==newStatic && newStatic.merging(oldStatic)==newStatic,"resume upgrades unchanged legacy static report")
        var changedFacts=legacy
        changedFacts.requirements=HallowPERequirements(version:1,inputSHA256:delayedFile.sha256,status:"partial",issue:"delay-imports-not-scanned",
            machine:0x8664,pe32Plus:true,delayImports:true,bytesRead:200,readCalls:8,libraries:[])
        do {_=try changedFacts.merging(current);throw Failure.check("changed static facts upgraded")}
        catch HallowGamePreparationError.conflict {checks.append("delay upgrade rejects changed static facts")}
        var absent=[UInt8](original);put(0,directory+8,4,&absent);put(0,directory+12,4,&absent)
        try check(try capture(Data(absent)).libraries.isEmpty,"absent static table stays empty")
        var cases=[(Data,String)]()
        var badDelay=[UInt8](delayedData);put(3,0x500,4,&badDelay)
        cases.append((Data(badDelay),"delay-attributes"))
        badDelay=[UInt8](delayedData);put(0,0x500,4,&badDelay)
        cases.append((Data(badDelay),"legacy-delay-va-unsupported"))
        badDelay=[UInt8](delayedData);put(0,0x510,4,&badDelay)
        cases.append((Data(badDelay),"delay-lookup-required"))
        badDelay=[UInt8](delayedData);put(0,0x50c,4,&badDelay)
        cases.append((Data(badDelay),"delay-lookup-required"))
        badDelay=[UInt8](delayedData);put(32,directory+13*8+4,4,&badDelay)
        cases.append((Data(badDelay),"unterminated-delay-directory"))
        badDelay=[UInt8](delayedData);put(0xfffffff0,directory+13*8,4,&badDelay)
        cases.append((Data(badDelay),"delay-directory-range"))
        badDelay=[UInt8](delayedData);put(0,directory+13*8,4,&badDelay)
        cases.append((Data(badDelay),"delay-directory-range"))
        badDelay=[UInt8](delayedData);put(0x2ff0,directory+13*8,4,&badDelay)
        cases.append((Data(badDelay),"cross-region-rva"))
        badDelay=[UInt8](delayedData);put((1<<63)|(1<<20)|23,0x588,8,&badDelay)
        cases.append((Data(badDelay),"ordinal-reserved-bits"))
        badDelay=[UInt8](delayedData);put(0x2ffc,0x510,4,&badDelay)
        cases.append((Data(badDelay),"cross-region-rva"))
        badDelay=[UInt8](delayedData);put(1<<40,0x580,8,&badDelay)
        cases.append((Data(badDelay),"name-rva-reserved-bits"))
        badDelay=[UInt8](delayedData);badDelay[0x600]=0
        cases.append((Data(badDelay),"empty-import-name"))
        let delayedBudget=try capture(delayedData,budget:try capture(original).bytesRead)
        try check(delayedBudget.status=="unresolved" && delayedBudget.issue=="read-budget" && delayedBudget.libraries.isEmpty,
            "delay read budget cannot publish a partial table as complete")
        var malformed=[UInt8](original);put(20,directory+12,4,&malformed)
        cases.append((Data(malformed),"unterminated-import-directory"))
        malformed=[UInt8](original);put((1<<63)|(1<<20)|17,0x288,8,&malformed)
        cases.append((Data(malformed),"ordinal-reserved-bits"))
        malformed=[UInt8](original);put(1<<40,0x280,8,&malformed)
        cases.append((Data(malformed),"name-rva-reserved-bits"))
        malformed=[UInt8](original);put(0x3100,0x280,8,&malformed)
        cases.append((Data(malformed),"unmapped-or-ambiguous-rva"))
        malformed=[UInt8](original);malformed[0x300]=0
        cases.append((Data(malformed),"empty-import-name"))
        malformed=[UInt8](original);put(0x100,0x188+12,4,&malformed)
        cases.append((Data(malformed),"section-range"))
        malformed=[UInt8](original);put(2,0x86,2,&malformed)
        // A second raw section duplicates the first virtual range.
        for n in 0..<40 {malformed[0x188+40+n]=malformed[0x188+n]}
        put(0x300,0x98+60,4,&malformed)
        cases.append((Data(malformed),"overlapping-sections"))
        for (data,issue) in cases {
            let result=try capture(data)
            try check(result.status=="unresolved" && result.issue==issue && result.libraries.isEmpty,
                "explicit parser stop: "+issue)
        }
        let budget=try capture(original,budget:8)
        try check(budget.issue=="read-budget" && budget.bytesRead==0 && budget.readCalls==0,"read budget before source access")
        try check(budget.machine==nil && budget.delayImports==nil,"unresolved fields stay unknown")
        var unresolved=HallowGameInspection.inspect(original,file:descriptor(original));unresolved.requirements=budget
        try check(unresolved.matches(descriptor(original)),"unknown deep metadata retains valid original header")
        var longName=[UInt8](original)
        for n in 0..<512 {longName[0x342+n]=65}
        longName[0x342+512]=0
        let longest=try capture(Data(longName))
        try check(longest.status=="complete" && longest.libraries[0].symbols[0].name?.utf8.count==512,
            "maximum length name includes a separate terminator")
        longName[0x342+512]=65
        try check(try capture(Data(longName)).issue=="import-name-limit","over-limit name stops")
        do {
            _=try HallowPERequirements.capture(file:descriptor(original),readBudget:1024) {_,_ in throw CancellationError()}
            throw Failure.check("cancel swallowed")
        } catch is CancellationError {checks.append("cancellation propagates")}
        let short=try HallowPERequirements.capture(file:descriptor(original),readBudget:1024) {_,_ in Data()}
        try check(short.issue=="short-read","short source does not become complete")
        let req=try capture(original)
        var changed=original;changed[10] ^= 1
        try check(!req.matches(file:descriptor(changed),machine:0x8664),"changed input cannot reuse requirements")
        let file=descriptor(original)
        var deep=HallowGameInspection.inspect(original,file:file);deep.requirements=req
        let shallow=HallowGameInspection.inspect(original,file:file)
        try check(try shallow.merging(deep)==deep && deep.merging(shallow)==deep,"resume preserves additive evidence in both directions")
        var object=try JSONSerialization.jsonObject(with:JSONEncoder().encode(shallow)) as! [String:Any]
        object.removeValue(forKey:"requirements")
        let old=try JSONDecoder().decode(HallowGameInspection.self,from:JSONSerialization.data(withJSONObject:object))
        try check(old==shallow,"legacy inspection decodes without requirements")
        let stale=HallowGameInspection.inspect(changed,file:descriptor(changed))
        do {_=try deep.merging(stale);throw Failure.check("changed source merged")}
        catch HallowGamePreparationError.conflict {checks.append("different originals cannot merge")}
        var edited=deep
        let badJSON=try JSONSerialization.jsonObject(with:req.encoded()) as! [String:Any]
        var wrong=badJSON;wrong["inputSHA256"]=String(repeating:"e",count:64)
        edited.requirements=try JSONDecoder().decode(HallowPERequirements.self,from:JSONSerialization.data(withJSONObject:wrong))
        try check(!edited.matches(file),"persisted requirements require original checksum")
        return ["tests":checks.count,"controls":checks,"scope":"static import metadata, no gameplay or performance"]
    }
    static func inspectOwned(_ path:String) throws -> [String:Any] {
        let fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW)
        guard fd>=0 else {throw Failure.check("owned source unavailable")};defer {close(fd)}
        var before=stat()
        guard fstat(fd,&before)==0,before.st_mode&S_IFMT==S_IFREG,before.st_size>=64,before.st_size<=134_217_728 else {
            throw Failure.check("owned source range")
        }
        var hash=SHA256(),offset:Int64=0
        func readAt(_ at:Int64,_ count:Int) throws -> Data {
            var bytes=[UInt8](repeating:0,count:count),done=0
            while done<count {
                let n=bytes.withUnsafeMutableBytes {pread(fd,$0.baseAddress!.advanced(by:done),count-done,off_t(at+Int64(done)))}
                if n<0 && errno==EINTR {continue}
                guard n>0 else {throw Failure.check("owned source changed")};done+=n
            }
            return Data(bytes)
        }
        while offset<before.st_size {
            let bytes=try readAt(offset,Int(min(65_536,before.st_size-offset)))
            hash.update(data:bytes);offset+=Int64(bytes.count)
        }
        let digest=hash.finalize().map {String(format:"%02x",$0)}.joined()
        let file=HallowGameIntegrity.File(index:0,path:URL(fileURLWithPath:path).lastPathComponent,
            size:before.st_size,sha256:digest,parts:[])
        let result=try HallowPERequirements.capture(file:file,readBudget:HallowPERequirements.maximumReadBytes,read:readAt)
        var after=stat()
        guard fstat(fd,&after)==0,before.st_size==after.st_size,before.st_ino==after.st_ino,
              before.st_mtimespec.tv_sec==after.st_mtimespec.tv_sec,before.st_mtimespec.tv_nsec==after.st_mtimespec.tv_nsec,
              before.st_ctimespec.tv_sec==after.st_ctimespec.tv_sec,before.st_ctimespec.tv_nsec==after.st_ctimespec.tv_nsec else {
            throw Failure.check("owned source mutated")
        }
        return ["bytes":before.st_size,"sha256":digest,"requirements":try JSONSerialization.jsonObject(with:result.encoded()),
            "gameExecuted":false,"currentTelegramIdentityVerified":false,"wholeGameInstallRead":false]
    }
}

@main enum PERequirementsMain {
    @MainActor static func main() async throws {
        var report=try HallowPERequirementsProbe.run()
        report["uploadRegression"]=try await NativeUploadProbe.run()
        if CommandLine.arguments.count==3 && CommandLine.arguments[1]=="--inspect-pe" {
            report["ownedSource"]=try HallowPERequirementsProbe.inspectOwned(CommandLine.arguments[2])
        }
        print(String(data:try JSONSerialization.data(withJSONObject:report,options:[.sortedKeys]),encoding:.utf8)!)
    }
}
#endif
