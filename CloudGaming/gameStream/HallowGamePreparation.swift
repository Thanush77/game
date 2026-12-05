// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import Combine
import Darwin

/// Facts read from the original file, not inferred game rules or recreated scenes.
/// The upload's checksum pass supplies at most64KiB; no second full game copy.
struct HallowGameInspection:Codable,Equatable,Sendable {
    let index:UInt32,path:String,size:Int64,sha256:String
    let format:String,inspectedBytes:Int
    let machine:UInt16?,imageBytes:UInt32?,entryRVA:UInt32?
    var requirements:HallowPERequirements?=nil

    static func inspect(_ prefix:Data,file:HallowGameIntegrity.File)->Self {
        let bytes=[UInt8](prefix.prefix(65_536))
        func starts(_ value:[UInt8])->Bool {bytes.starts(with:value)}
        func u16(_ offset:Int)->UInt16? {
            guard offset>=0,offset<=bytes.count-2 else {return nil}
            return UInt16(bytes[offset]) | UInt16(bytes[offset+1])<<8
        }
        func u32(_ offset:Int)->UInt32? {
            guard offset>=0,offset<=bytes.count-4 else {return nil}
            return (0..<4).reduce(UInt32(0)) {$0 | UInt32(bytes[offset+$1])<<($1*8)}
        }
        var format="opaque",machine:UInt16?,image:UInt32?,entry:UInt32?
        if file.size==0 {format="empty"}
        else if starts([0x4d,0x5a]) {
            format="windows-header-pending"
            if let offset=u32(0x3c),offset>=64,offset<=65_536-24 {
                let p=Int(offset)
                if p+24<=bytes.count,Array(bytes[p..<p+4])==[0x50,0x45,0,0],let optional=u16(p+20),optional>=64,
                   p+24+Int(optional)<=bytes.count,let magic=u16(p+24),magic==0x20b || magic==0x10b {
                    machine=u16(p+4);entry=u32(p+24+16);image=u32(p+24+56)
                    format=magic==0x20b ? "windows-pe64":"windows-pe32"
                }
            }
        } else if starts(Array("DXBC".utf8)) {format="directx-shader-container"}
        else if starts([3,2,0x23,7]) {format="spirv"}
        // RPF7's integer signature is 0x52504637, stored little-endian.
        // The original GTA archive bytes are "7FPR", not the label "RPF7".
        else if starts([0x37,0x46,0x50,0x52]) {format="rage-rpf7"}
        else if starts([0x50,0x4b,3,4]) {format="zip"}
        else if starts(Array("DDS ".utf8)) {format="dds-texture"}
        else if starts([0x89,0x50,0x4e,0x47,0x0d,0x0a,0x1a,0x0a]) {format="png"}
        else if starts([0xff,0xd8,0xff]) {format="jpeg"}
        else if starts(Array("OggS".utf8)) {format="ogg-audio"}
        else if starts(Array("RIFF".utf8)) {format="riff-container"}
        else if starts([0x7f,0x45,0x4c,0x46]) {format="elf"}
        return Self(index:file.index,path:file.path,size:file.size,sha256:file.sha256,
            format:format,inspectedBytes:bytes.count,machine:machine,imageBytes:image,entryRVA:entry)
    }
    func matches(_ file:HallowGameIntegrity.File)->Bool {
        index==file.index && path==file.path && size==file.size && sha256==file.sha256 &&
        inspectedBytes>=0 && inspectedBytes<=min(size,65_536) && format.utf8.count<=64 &&
        (requirements==nil || requirements!.matches(file: file, machine: machine))
    }
    /// Deep metadata is additive for the same original inspection. An older
    /// resumable job may have only headers; keep an existing stronger record.
    func merging(_ other:Self) throws -> Self {
        var a=self,b=other;a.requirements=nil;b.requirements=nil
        guard a==b else {throw HallowGamePreparationError.conflict}
        if let x=requirements,let y=other.requirements,x != y {
            // A new scanner may complete a formerly unscanned delay directory.
            // Only identical original/static facts permit this additive upgrade.
            if y.extendsLegacyReport(x) {a.requirements=y;return a}
            if x.extendsLegacyReport(y) {a.requirements=x;return a}
            throw HallowGamePreparationError.conflict
        }
        a.requirements=requirements ?? other.requirements;return a
    }
}

enum HallowGamePreparationError:Error {case invalid,conflict,unavailable}

/// Static source requirements, not translated rules, supported APIs or readiness.
/// Version binds the metadata format, not a qualified executable engine package.
struct HallowPERequirements:Codable,Equatable,Sendable {
    struct Symbol:Codable,Equatable,Sendable {let name:String?,ordinal:UInt16?}
    struct Library:Codable,Equatable,Sendable {
        let name:String,symbols:[Symbol]
        // Absent for static imports and historical version-1 reports.
        var delayLoaded:Bool?=nil
    }
    let version:Int,inputSHA256:String,status:String,issue:String?
    let machine:UInt16?,pe32Plus:Bool?,delayImports:Bool?
    let bytesRead:Int,readCalls:Int,libraries:[Library]
    static let maximumReadBytes=262_144,maximumReportBytes=65_536

    func encoded() throws -> Data {
        let e=JSONEncoder();e.outputFormatting=[.sortedKeys];return try e.encode(self)
    }
    func matches(file:HallowGameIntegrity.File,machine:UInt16?)->Bool {
        guard (version==1 || version==2),inputSHA256==file.sha256,(0...Self.maximumReadBytes).contains(bytesRead),
              (0...16_384).contains(readCalls),libraries.count<=256,
              ["complete","partial","unresolved"].contains(status),
              (try? encoded().count).map({$0<=Self.maximumReportBytes})==true else {return false}
        if status=="unresolved" {
            return libraries.isEmpty && self.machine==nil && pe32Plus==nil && delayImports==nil &&
                issue != nil && issue!.utf8.count<=64
        }
        guard self.machine==machine,pe32Plus != nil else {return false}
        if version==1 {
            guard libraries.allSatisfy({$0.delayLoaded==nil}),
                  (status=="complete" && delayImports==false && issue==nil) ||
                  (status=="partial" && delayImports==true && issue=="delay-imports-not-scanned") else {return false}
        } else {
            guard status=="complete",delayImports != nil,issue==nil,
                  libraries.allSatisfy({$0.delayLoaded==nil || $0.delayLoaded==true}),
                  delayImports==true || !libraries.contains(where:{$0.delayLoaded==true}) else {return false}
        }
        var count=0
        for library in libraries {
            guard Self.ascii(library.name) else {return false}
            count+=library.symbols.count;guard count<=8192 else {return false}
            for symbol in library.symbols {
                guard (symbol.name != nil) != (symbol.ordinal != nil),
                      symbol.name==nil || Self.ascii(symbol.name!) else {return false}
            }
        }
        return true
    }
    func extendsLegacyReport(_ old:Self)->Bool {
        guard version==2,status=="complete",issue==nil,delayImports != nil,old.version==1 else {return false}
        guard inputSHA256==old.inputSHA256,machine==old.machine,pe32Plus==old.pe32Plus else {return false}
        let partialDelay=old.status=="partial" && old.issue=="delay-imports-not-scanned" && old.delayImports==true
        let completeStatic=old.status=="complete" && old.issue==nil && old.delayImports==false
        guard (partialDelay && delayImports==true) || (completeStatic && delayImports==false) else {return false}
        guard old.libraries.allSatisfy({$0.delayLoaded==nil}) else {return false}
        return libraries.filter({$0.delayLoaded != true})==old.libraries
    }
    private static func ascii(_ text:String)->Bool {
        !text.isEmpty && text.utf8.count<=512 && text.utf8.allSatisfy {(32...126).contains($0)}
    }
    /// The caller supplies reads from an already validated, open source file.
    /// I/O failures and cancellation propagate; supported-format/limit stops
    /// become explicit unresolved metadata without stopping a legitimate upload.
    static func capture(file:HallowGameIntegrity.File,readBudget:Int,
                        read:@escaping (Int64,Int) throws -> Data) throws -> Self {
        let reader=HallowPEImportReader(size:file.size,budget:min(maximumReadBytes,max(0,readBudget)),read:read)
        do {
            let parsed=try reader.parse()
            let value=Self(version:2,inputSHA256:file.sha256,status:"complete",issue:nil,
                machine:parsed.machine,pe32Plus:parsed.plus,delayImports:parsed.delay,
                bytesRead:reader.bytesRead,readCalls:reader.readCalls,libraries:parsed.libraries)
            guard try value.encoded().count<=maximumReportBytes else {throw HallowPEReadStop.reason("metadata-limit")}
            return value
        } catch let stop as HallowPEReadStop {
            let issue:String
            switch stop {case .reason(let reason):issue=reason}
            return Self(version:2,inputSHA256:file.sha256,status:"unresolved",issue:issue,
                machine:nil,pe32Plus:nil,delayImports:nil,bytesRead:reader.bytesRead,readCalls:reader.readCalls,libraries:[])
        }
    }
}

private enum HallowPEReadStop:Error {case reason(String)}
private final class HallowPEImportReader {
    struct Section {let rva:UInt64,virtualBytes:UInt64,raw:UInt64,rawBytes:UInt64}
    struct Result {let machine:UInt16,plus:Bool,delay:Bool,libraries:[HallowPERequirements.Library]}
    let size:Int64,budget:Int
    let source:(Int64,Int) throws -> Data
    private(set) var bytesRead=0,readCalls=0
    private var sections=[Section](),headerBytes:UInt64=0
    init(size:Int64,budget:Int,read:@escaping (Int64,Int) throws -> Data) {self.size=size;self.budget=budget;source=read}
    private func require(_ condition:Bool,_ issue:String) throws {
        guard condition else {throw HallowPEReadStop.reason(issue)}
    }
    private func bytes(_ offset:UInt64,_ count:Int) throws -> [UInt8] {
        try Task.checkCancellation()
        try require(size>=0 && count>=0 && offset<=UInt64(size) && UInt64(count)<=UInt64(size)-offset,"file-range")
        try require(count<=budget-bytesRead && readCalls<16_384,"read-budget")
        readCalls+=1
        let data=try source(Int64(offset),count)
        bytesRead+=data.count
        try require(data.count==count,"short-read")
        return Array(data)
    }
    private func number(_ bytes:[UInt8],_ offset:Int,_ width:Int)->UInt64 {
        (0..<width).reduce(UInt64(0)) {$0 | UInt64(bytes[offset+$1])<<($1*8)}
    }
    private func mapping(_ rva:UInt64) throws -> (offset:UInt64,available:UInt64) {
        try require(rva<=UInt32.max,"rva-overflow")
        if rva<headerBytes {return (rva,headerBytes-rva)}
        let found=sections.filter {$0.rva<=rva && rva-$0.rva<max($0.virtualBytes,$0.rawBytes)}
        try require(found.count==1,"unmapped-or-ambiguous-rva")
        let s=found[0],delta=rva-s.rva
        try require(delta<s.rawBytes,"unbacked-rva")
        return (s.raw+delta,s.rawBytes-delta)
    }
    private func rvaBytes(_ rva:UInt64,_ count:Int) throws -> [UInt8] {
        let m=try mapping(rva)
        try require(UInt64(count)<=m.available && UInt64(count)<=UInt64(UInt32.max)+1-rva,"cross-region-rva")
        return try bytes(m.offset,count)
    }
    private func string(_ rva:UInt64) throws -> String {
        var result=[UInt8]()
        while result.count<=512 {
            let current=rva+UInt64(result.count),m=try mapping(current)
            let data=try bytes(m.offset,min(64,min(Int(m.available),513-result.count)))
            for byte in data {
                if byte==0 {
                    try require(!result.isEmpty,"empty-import-name")
                    return String(decoding:result,as:UTF8.self)
                }
                try require((32...126).contains(byte),"non-ascii-import-name")
                result.append(byte)
            }
        }
        throw HallowPEReadStop.reason("import-name-limit")
    }
    func parse() throws -> Result {
        let dos=try bytes(0,64)
        try require(dos[0]==0x4d && dos[1]==0x5a,"not-pe")
        let nt=number(dos,60,4)
        try require(nt>=64,"pe-header-offset")
        let coff=try bytes(nt,24)
        try require(Array(coff[0..<4])==[0x50,0x45,0,0],"pe-signature")
        let machine=UInt16(number(coff,4,2)),count=Int(number(coff,6,2)),optionalBytes=Int(number(coff,20,2))
        try require(count>0 && count<=96 && optionalBytes>=96 && optionalBytes<=4096,"pe-header-limits")
        let optional=try bytes(nt+24,optionalBytes),magic=number(optional,0,2)
        try require(magic==0x10b || magic==0x20b,"optional-header-format")
        let plus=magic==0x20b,directoryStart=plus ? 112:96,countOffset=plus ? 108:92
        try require(optional.count>=directoryStart,"optional-header-size")
        let directories=number(optional,countOffset,4)
        try require(directories<=UInt64((optional.count-directoryStart)/8),"directory-count")
        headerBytes=number(optional,60,4)
        let sectionOffset=nt+24+UInt64(optionalBytes)
        try require(headerBytes>=sectionOffset+UInt64(count*40) && headerBytes<=UInt64(size),"header-range")
        let table=try bytes(sectionOffset,count*40)
        for i in 0..<count {
            let base=i*40
            let section=Section(rva:number(table,base+12,4),virtualBytes:number(table,base+8,4),
                raw:number(table,base+20,4),rawBytes:number(table,base+16,4))
            let span=max(section.virtualBytes,section.rawBytes)
            try require(section.rva>=headerBytes && span<=UInt64(UInt32.max)+1-section.rva &&
                section.raw<=UInt64(size) && section.rawBytes<=UInt64(size)-section.raw,"section-range")
            for old in sections where span>0 && max(old.virtualBytes,old.rawBytes)>0 {
                try require(section.rva+span<=old.rva || old.rva+max(old.virtualBytes,old.rawBytes)<=section.rva,"overlapping-sections")
            }
            sections.append(section)
        }
        let delay=directories>13 && (number(optional,directoryStart+13*8,4) != 0 || number(optional,directoryStart+13*8+4,4) != 0)
        var libraries=[HallowPERequirements.Library](),symbols=0
        func appendLibrary(nameRVA:UInt64,thunk:UInt64,delayed:Bool) throws {
            try require(libraries.count<256,"library-limit")
            let name=try string(nameRVA),width=plus ? 8:4,ordinalFlag:UInt64=plus ? (1<<63):(1<<31)
            var imported=[HallowPERequirements.Symbol](),terminated=false
            for index in 0...8192 {
                let slot=try rvaBytes(thunk+UInt64(index*width),width),entry=number(slot,0,width)
                if entry==0 {terminated=true;break}
                try require(symbols<8192,"symbol-limit")
                if entry&ordinalFlag != 0 {
                    try require(entry & ~(ordinalFlag|0xffff)==0,"ordinal-reserved-bits")
                    imported.append(.init(name:nil,ordinal:UInt16(entry&0xffff)))
                } else {
                    try require(entry<=0x7fff_ffff,"name-rva-reserved-bits")
                    _=try rvaBytes(entry,2)
                    imported.append(.init(name:try string(entry+2),ordinal:nil))
                }
                symbols+=1
            }
            try require(terminated,"unterminated-thunks")
            var library=HallowPERequirements.Library(name:name,symbols:imported)
            if delayed {library.delayLoaded=true}
            libraries.append(library)
        }
        if directories>1 {
            let imports=number(optional,directoryStart+8,4),importBytes=number(optional,directoryStart+12,4)
            if imports != 0 || importBytes != 0 {
                try require(imports>0 && importBytes>=20 && importBytes<=UInt64(UInt32.max)+1-imports,"import-directory-range")
                var terminated=false
                for i in 0...256 {
                    try require(UInt64((i+1)*20)<=importBytes,"unterminated-import-directory")
                    let descriptor=try rvaBytes(imports+UInt64(i*20),20)
                    if descriptor.allSatisfy({$0==0}) {terminated=true;break}
                    let lookup=number(descriptor,0,4),iat=number(descriptor,16,4)
                    try require(lookup != 0 || (iat != 0 && number(descriptor,4,4)==0),"bound-iat-without-lookup")
                    try appendLibrary(nameRVA:number(descriptor,12,4),thunk:lookup==0 ? iat:lookup,delayed:false)
                }
                try require(terminated,"library-limit")
            }
        }
        if delay {
            let start=number(optional,directoryStart+13*8,4),length=number(optional,directoryStart+13*8+4,4)
            try require(start>0 && length>=32 && length<=UInt64(UInt32.max)+1-start,"delay-directory-range")
            var terminated=false
            for i in 0...256 {
                try require(UInt64((i+1)*32)<=length,"unterminated-delay-directory")
                let descriptor=try rvaBytes(start+UInt64(i*32),32)
                if descriptor.allSatisfy({$0==0}) {terminated=true;break}
                let attributes=number(descriptor,0,4)
                try require(attributes & ~UInt64(1)==0,"delay-attributes")
                // Current PE32 and PE32+ descriptors use RVAs. Old pointer-based
                // descriptors stay explicit until their thunk semantics qualify.
                try require(attributes==1,"legacy-delay-va-unsupported")
                let lookup=number(descriptor,16,4)
                // Delay IATs initially hold helper addresses, not import names.
                // Never substitute that table when the INT is absent.
                try require(lookup != 0 && number(descriptor,12,4) != 0,"delay-lookup-required")
                try appendLibrary(nameRVA:number(descriptor,4,4),thunk:lookup,delayed:true)
            }
            try require(terminated,"library-limit")
        }
        return Result(machine:machine,plus:plus,delay:delay,libraries:libraries)
    }
}

/// Durable, account/upload/checksum-bound intake for every new HALLOW game.
/// No runtime is currently qualified for arbitrary uploaded games. Ingestion
/// and successful Telegram transfer therefore never manufacture Play readiness.
@MainActor final class HallowGamePreparationStore:ObservableObject {
    static let shared=HallowGamePreparationStore(root:FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0]
        .appendingPathComponent("JSNOWPreparation",isDirectory:true))
    struct AcknowledgedPart:Codable,Equatable {
        let file:UInt32,part:Int,message:Int64
    }
    struct Report:Codable {
        let version:Int,index:HallowGameIntegrity,indexSHA256:String
        var files:[HallowGameInspection]
        var parts:[AcknowledgedPart],catalogDigest:String?
        var uploadedBytes:Int64 {
            parts.reduce(0) {sum,part in
                guard let file=index.files.first(where:{$0.index==part.file}),file.parts.indices.contains(part.part) else {return sum}
                return sum+file.parts[part.part].size
            }
        }
        func validate() throws {
            guard version==1,indexSHA256==HallowGameIntegrity.hash(try index.encoded()),files.count==index.files.count,
                  zip(files,index.files).allSatisfy({$0.matches($1)}),parts.count<=2048,
                  catalogDigest==nil || HallowGameIntegrity.digest(catalogDigest!) else {throw HallowGamePreparationError.invalid}
            var keys=Set<String>(),messages=Set<Int64>()
            for part in parts {
                guard let file=index.files.first(where:{$0.index==part.file}),file.parts.indices.contains(part.part),
                      part.message>0,part.message<(1<<51),part.message%1_048_576==0,
                      messages.insert(part.message).inserted,keys.insert("\(part.file):\(part.part)").inserted else {throw HallowGamePreparationError.invalid}
            }
            if catalogDigest != nil,parts.count != index.files.reduce(0,{$0+$1.parts.count}) {throw HallowGamePreparationError.invalid}
        }
    }
    enum Readiness:Equatable {
        case inspectionRequired,uploading,compatibilityRequired
        var label:String {
            switch self {
            case .inspectionRequired:return "Uploaded · JSNOW inspection needed"
            case .uploading:return "Uploaded · JSNOW intake recovery pending"
            case .compatibilityRequired:return "Uploaded · JSNOW compatibility pending"
            }
        }
        // Only an actual integrated, validated runtime may introduce a ready
        // state. A forged JSON field, asset count or upload cannot enable Play.
        var canPlay:Bool {false}
    }
    @Published private(set) var revision:UInt64=0
    private let root:URL
    private var reports=[String:Report]()
    private var cachedKeys=[String]()
    init(root:URL) {self.root=root}
    private func key(owner:Int64,upload:String) throws -> String {
        guard owner>0,upload.range(of:"^[0-9a-f]{32}$",options:.regularExpression) != nil else {throw HallowGamePreparationError.invalid}
        return "\(owner)-\(upload)"
    }
    private func location(_ key:String)->URL {root.appendingPathComponent(key+".json")}
    private func cache(_ report:Report,key:String) {
        cachedKeys.removeAll {$0==key};cachedKeys.append(key);reports[key]=report
        if cachedKeys.count>8 {reports.removeValue(forKey:cachedKeys.removeFirst())}
    }
    private func store(_ report:Report) throws {
        try report.validate();let key=try key(owner:report.index.owner,upload:report.index.upload)
        let encoder=JSONEncoder();encoder.outputFormatting=[.sortedKeys]
        let data=try encoder.encode(report)
        guard data.count<=8_388_608 else {throw HallowGamePreparationError.invalid}
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true,attributes:[.posixPermissions:0o700])
        var s=stat()
        guard lstat(root.path,&s)==0,s.st_mode&S_IFMT==S_IFDIR,s.st_uid==geteuid() else {throw HallowGamePreparationError.unavailable}
        try data.write(to:location(key),options:.atomic)
        try FileManager.default.setAttributes([.posixPermissions:0o600],ofItemAtPath:location(key).path)
        cache(report,key:key);revision &+= 1
    }
    private func load(owner:Int64,upload:String) throws -> Report? {
        let key=try key(owner:owner,upload:upload)
        if let report=reports[key] {cache(report,key:key);return report}
        let url=location(key),fd=open(url.path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)
        guard fd>=0 else {
            if errno==ENOENT {return nil};throw HallowGamePreparationError.unavailable
        }
        let handle=FileHandle(fileDescriptor:fd,closeOnDealloc:true)
        var s=stat()
        guard fstat(fd,&s)==0,s.st_mode&S_IFMT==S_IFREG,s.st_nlink==1,s.st_uid==geteuid(),s.st_size>0,s.st_size<=8_388_608 else {throw HallowGamePreparationError.invalid}
        let data=try handle.read(upToCount:Int(s.st_size)+1) ?? Data()
        guard data.count==s.st_size else {throw HallowGamePreparationError.invalid}
        let report:Report
        do {report=try JSONDecoder().decode(Report.self,from:data);try report.validate()}
        catch {throw HallowGamePreparationError.invalid}
        guard report.index.owner==owner,report.index.upload==upload else {throw HallowGamePreparationError.conflict}
        cache(report,key:key);return report
    }
    func begin(index:HallowGameIntegrity,files:[HallowGameInspection],confirmed:[AcknowledgedPart]) throws {
        let hash=HallowGameIntegrity.hash(try index.encoded())
        let fresh=Report(version:1,index:index,indexSHA256:hash,files:files,parts:confirmed,catalogDigest:nil)
        try fresh.validate()
        let prior:Report?
        do {prior=try load(owner:index.owner,upload:index.upload)}
        catch HallowGamePreparationError.invalid {
            // This metadata is rebuildable from the uploader's validated job.
            // Preserve the damaged record and regenerate without losing or
            // reuploading a single original/confirmed Telegram part.
            let recordKey=try key(owner:index.owner,upload:index.upload),url=location(recordKey)
            var s=stat()
            guard lstat(url.path,&s)==0,s.st_mode&S_IFMT==S_IFREG,s.st_nlink==1,s.st_uid==geteuid() else {throw HallowGamePreparationError.unavailable}
            try FileManager.default.moveItem(at:url,to:root.appendingPathComponent(recordKey+".invalid-"+UUID().uuidString+".json"))
            reports.removeValue(forKey:recordKey);cachedKeys.removeAll {$0==recordKey};prior=nil
        }
        if var prior {
            guard prior.indexSHA256==hash,prior.files.count==files.count else {throw HallowGamePreparationError.conflict}
            prior.files=try zip(prior.files,files).map {try $0.merging($1)}
            for part in confirmed {
                if let old=prior.parts.first(where:{$0.file==part.file && $0.part==part.part}) {
                    guard old==part else {throw HallowGamePreparationError.conflict}
                } else {prior.parts.append(part)}
            }
            try store(prior)
        } else {try store(fresh)}
    }
    func snapshot(owner:Int64,upload:String) throws -> Report? {try load(owner:owner,upload:upload)}
    struct BakeWork:Codable,Equatable,Sendable {
        struct Part:Codable,Equatable,Sendable {let offset:Int64,size:Int64,message:Int64,sha256:String}
        let version:Int,owner:Int64,upload:String,indexSHA256:String,sourceSHA256:String
        let task:HallowBakeRequest.Task,path:String,bytes:Int64,sha256:String,parts:[Part]
    }
    /// A Mac baker can start each fully available input while the remaining
    /// upload continues. Acknowledgement and checksum facts are not bake success.
    /// Older immutable indexes derive the request without republishing originals.
    func availableBakeWork(owner:Int64,upload:String) throws -> [BakeWork] {
        guard let report=try load(owner:owner,upload:upload) else {return []}
        let request:HallowBakeRequest
        if let stored=report.index.bakeRequest {request=stored}
        else {request=try HallowBakeRequest.make(files:report.index.files,
            formats:Dictionary(uniqueKeysWithValues:report.files.map {($0.index,$0.format)}))}
        try request.validate(files:report.index.files)
        var work=[BakeWork]()
        for task in request.tasks {
            guard let file=report.index.files.first(where:{$0.index==task.file}) else {throw HallowGamePreparationError.invalid}
            var parts=[BakeWork.Part](),complete=true
            for (i,part) in file.parts.enumerated() {
                guard let acknowledgement=report.parts.first(where:{$0.file==file.index && $0.part==i}) else {complete=false;break}
                parts.append(.init(offset:part.offset,size:part.size,message:acknowledgement.message,sha256:part.sha256))
            }
            if complete {work.append(.init(version:1,owner:owner,upload:upload,indexSHA256:report.indexSHA256,
                sourceSHA256:request.sourceSHA256,task:task,path:file.path,bytes:file.size,sha256:file.sha256,parts:parts))}
        }
        return work
    }
    func confirmed(owner:Int64,upload:String,file:UInt32,part:Int,message:Int64) throws {
        guard var report=try load(owner:owner,upload:upload) else {throw HallowGamePreparationError.invalid}
        let value=AcknowledgedPart(file:file,part:part,message:message)
        if let old=report.parts.first(where:{$0.file==file && $0.part==part}) {
            guard old==value else {throw HallowGamePreparationError.conflict};return
        }
        guard report.catalogDigest==nil else {throw HallowGamePreparationError.conflict}
        report.parts.append(value);try store(report)
    }
    func uploadCompleted(_ commit:HallowCatalogCommit) throws {
        guard !commit.isSaveSnapshot,var report=try load(owner:commit.owner,upload:commit.id),
              commit.integrity?.sha256==report.indexSHA256 else {throw HallowGamePreparationError.conflict}
        try report.index.matches(commit.inventory.value,uploadID:commit.id)
        if report.catalogDigest==commit.digest {return}
        // Compare actual remote references too; equal byte totals are not proof
        // that this preparation belongs to the committed upload.
        for file in commit.inventory.value.files {
            for (part,value) in file.parts.enumerated() {
                guard report.parts.contains(where:{$0.file==file.index && $0.part==part && $0.message==value.message}) else {throw HallowGamePreparationError.conflict}
            }
        }
        guard report.catalogDigest==nil || report.catalogDigest==commit.digest else {throw HallowGamePreparationError.conflict}
        report.catalogDigest=commit.digest;try store(report)
    }
    /// Recover a crash after Telegram committed the icon but before this local
    /// journal recorded that commit. Run during library refresh, not view reads.
    func reconcile(_ commit:HallowCatalogCommit) throws {
        guard !commit.isSaveSnapshot,let report=try load(owner:commit.owner,upload:commit.id),report.catalogDigest==nil else {return}
        try uploadCompleted(commit)
    }
    func readiness(_ commit:HallowCatalogCommit)->Readiness {
        guard !commit.isSaveSnapshot,let report=try? load(owner:commit.owner,upload:commit.id),
              report.indexSHA256==commit.integrity?.sha256,
              (try? report.index.matches(commit.inventory.value,uploadID:commit.id)) != nil else {return .inspectionRequired}
        return report.catalogDigest==commit.digest ? .compatibilityRequired:.uploading
    }
}
