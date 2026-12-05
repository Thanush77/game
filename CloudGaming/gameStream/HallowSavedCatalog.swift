// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit
import Darwin

enum HallowSavedCatalogError:Error { case invalid, wrongAccount, incomplete, unavailable, conflict }

/// Unified HALLOW uses one TDLib client/database through ExistingTelegram.
/// TDLib can merge file IDs onto one FileNode/download offset, so admit one
/// catalog download at a time across clients and IDs until aliases are known.
/// Hold ownership through the local copy, not just the downloadFile reply.
/// Cancellation does not cancel a later owner's transfer: only the matching
/// operation releases its token, and no cancelDownloadFile is sent here.
/// Only catalog entry points participate; model/manual downloads and the
/// legacy TelegramRangeReader do not acquire this lane.
@MainActor private enum HallowCatalogDownloadLeases {
    struct Token { let file:Int64,owner:UUID }
    private static var active:Token?
    private static var waiting=[Token]()
    static func claim(_ file:Int64,wait:Duration,current:() throws -> Void) async throws -> Token {
        guard file>0,file<=Int64(Int32.max) else {throw HallowSavedCatalogError.invalid}
        guard wait > .zero,wait <= .seconds(60) else {throw HallowSavedCatalogError.invalid}
        try current()
        let clock=ContinuousClock(),deadline=clock.now.advanced(by:wait)
        let token=Token(file:file,owner:UUID())
        try current()
        guard clock.now<deadline else {throw HallowSavedCatalogError.unavailable}
        if active==nil,waiting.isEmpty {active=token;return token}
        guard waiting.count<16 else {throw HallowSavedCatalogError.conflict}
        waiting.append(token)
        // Cleanup belongs to this caller. No timer/cancellation child task can
        // remove another ticket or release an active TDLib request early.
        defer {waiting.removeAll {$0.owner==token.owner}}
        while true {
            try current()
            guard clock.now<deadline else {throw HallowSavedCatalogError.unavailable}
            if active==nil,waiting.first?.owner==token.owner {
                waiting.removeFirst();active=token;return token
            }
            try await clock.sleep(until:min(deadline,clock.now.advanced(by:.milliseconds(25))))
        }
    }
    static func release(_ token:Token) {
        guard active?.file==token.file,active?.owner==token.owner else {return}
        active=nil
    }
    #if HALLOW_CATALOG_LEASE_TEST
    static var queuedCount:Int {waiting.count}
    static var activeFile:Int64? {active?.file}
    #endif
}

#if HALLOW_CATALOG_LEASE_TEST
/// Read-only owned-fixture observation; absent from production builds.
@MainActor enum HallowCatalogDownloadLeaseTestState {
    static var queuedCount:Int {HallowCatalogDownloadLeases.queuedCount}
    static var activeFile:Int64? {HallowCatalogDownloadLeases.activeFile}
}
#endif

/// A requested bake, never a claim that translation or gameplay is complete.
/// Embedded in the immutable index that is published before payload parts.
struct HallowBakeRequest:Codable,Equatable,Sendable {
    struct Task:Codable,Equatable,Sendable {
        let file:UInt32,format:String,operation:String,cacheKey:String
    }
    let version:Int,pipeline:String,target:String,sourceSHA256:String,tasks:[Task]
    static let pipelineID="jsnow-bake-v1",targetID="ios-arm64-metal-v1"
    private static let formats:Set<String>=["empty","opaque","windows-header-pending","windows-pe32","windows-pe64",
        "directx-shader-container","spirv","rage-rpf7","zip","dds-texture","png","jpeg","ogg-audio","riff-container","elf"]
    private static func operation(_ format:String)->String {
        switch format {
        case "empty":return "verify-empty"
        case "windows-pe32","windows-pe64":return "prepare-native-code"
        case "directx-shader-container","spirv":return "prepare-metal-shader"
        case "dds-texture","png","jpeg":return "prepare-texture"
        case "rage-rpf7","zip":return "inspect-archive"
        case "ogg-audio","riff-container":return "prepare-audio"
        default:return "identify-format"
        }
    }
    /// Exact UTF-8 length-prefixed facts; independent of upload ID, chunk size,
    /// acknowledgements and file enumeration order. Recipe/target changes invalidate.
    private static func identity(_ facts:[Data])->String {
        var hash=SHA256()
        for value in facts {
            var length=UInt64(value.count).bigEndian
            hash.update(data:withUnsafeBytes(of:&length) {Data($0)})
            hash.update(data:value)
        }
        return hash.finalize().map {String(format:"%02x",$0)}.joined()
    }
    static func make(files:[HallowGameIntegrity.File],formats:[UInt32:String]) throws -> Self {
        guard !files.isEmpty,files.count<=2048,formats.count==files.count,
              Set(files.map(\.index)).count==files.count else {throw HallowSavedCatalogError.invalid}
        let sorted=files.sorted {$0.path.utf8.lexicographicallyPrecedes($1.path.utf8)}
        var facts=[Data("jsnow-bake-source-v1".utf8)]
        for file in sorted {
            guard file.size>=0,HallowCatalogInventory.safePath(file.path),HallowGameIntegrity.digest(file.sha256) else {throw HallowSavedCatalogError.invalid}
            facts += [Data(file.path.utf8),Data(String(file.size).utf8),Data(file.sha256.utf8)]
        }
        let source=identity(facts)
        let tasks=try files.map {file -> Task in
            guard let format=formats[file.index],Self.formats.contains(format),
                  (file.size==0)==(format=="empty") else {throw HallowSavedCatalogError.invalid}
            let op=operation(format)
            let key=identity([Data(pipelineID.utf8),Data(targetID.utf8),Data(source.utf8),
                Data(file.path.utf8),Data(file.sha256.utf8),Data(format.utf8),Data(op.utf8)])
            return Task(file:file.index,format:format,operation:op,cacheKey:key)
        }
        return Self(version:1,pipeline:pipelineID,target:targetID,sourceSHA256:source,tasks:tasks)
    }
    func validate(files:[HallowGameIntegrity.File]) throws {
        guard tasks.count==files.count,Set(tasks.map(\.file)).count==tasks.count else {throw HallowSavedCatalogError.invalid}
        let formats=Dictionary(uniqueKeysWithValues:tasks.map {($0.file,$0.format)})
        guard self == (try Self.make(files:files,formats:formats)) else {throw HallowSavedCatalogError.invalid}
    }
}

/// Uploaded before new payload parts. Message IDs are attached by the final
/// catalog; this immutable descriptor records the expected original bytes.
struct HallowGameIntegrity:Codable,Equatable,Sendable {
    static let filename="hallow-game-index-v1.json",maximumBytes=2_097_152
    struct Part:Codable,Equatable,Sendable {let offset:Int64,size:Int64,sha256:String}
    struct File:Codable,Equatable,Sendable {let index:UInt32,path:String,size:Int64,sha256:String,parts:[Part]}
    struct Reference:Codable,Equatable,Sendable {
        let message:Int64,bytes:Int,sha256:String
        func validate() throws {
            guard message>0,message<(1<<51),message%1_048_576==0,
                  bytes>0,bytes<=HallowGameIntegrity.maximumBytes,HallowGameIntegrity.digest(sha256) else {throw HallowSavedCatalogError.invalid}
        }
    }
    let version:Int,owner:Int64,upload:String,game:String,files:[File]
    var bakeRequest:HallowBakeRequest?=nil
    static func digest(_ value:String)->Bool {
        value.utf8.count==64 && value.utf8.allSatisfy { (48...57).contains($0) || (97...102).contains($0) }
    }
    static func hash(_ bytes:Data)->String {SHA256.hash(data:bytes).map {String(format:"%02x",$0)}.joined()}
    func validate() throws {
        guard version==1,owner>0,upload.range(of:"^[0-9a-f]{32}$",options:.regularExpression) != nil,
              game.range(of:"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$",options:.regularExpression) != nil,
              !files.isEmpty,files.count<=2048 else {throw HallowSavedCatalogError.invalid}
        var paths=Set<String>(),indices=Set<UInt32>(),count=0,total:Int64=0
        for file in files {
            guard HallowCatalogInventory.safePath(file.path),paths.insert(file.path.lowercased()).inserted,
                  indices.insert(file.index).inserted,file.size>=0,file.size<=Int64.max-total,Self.digest(file.sha256) else {throw HallowSavedCatalogError.invalid}
            total+=file.size;var position:Int64=0
            for part in file.parts {
                guard part.offset==position,part.size>0,part.size<=512*1_048_576,
                      part.size<=file.size-position,Self.digest(part.sha256),count<2048 else {throw HallowSavedCatalogError.invalid}
                position+=part.size;count+=1
            }
            guard position==file.size else {throw HallowSavedCatalogError.incomplete}
        }
        for path in paths {
            let pieces=path.split(separator:"/")
            if pieces.count>1 {for n in 1..<pieces.count where paths.contains(pieces.prefix(n).joined(separator:"/")) {throw HallowSavedCatalogError.invalid}}
        }
        try bakeRequest?.validate(files:files)
    }
    func encoded() throws -> Data {
        try validate();let encoder=JSONEncoder();encoder.outputFormatting=[.sortedKeys]
        let data=try encoder.encode(self)
        guard data.count<=Self.maximumBytes else {throw HallowSavedCatalogError.invalid};return data
    }
    static func read(_ data:Data) throws -> Self {
        guard !data.isEmpty,data.count<=maximumBytes else {throw HallowSavedCatalogError.invalid}
        let result=try JSONDecoder().decode(Self.self,from:data)
        guard try result.encoded()==data else {throw HallowSavedCatalogError.invalid};return result
    }
    func matches(_ inventory:HallowSavedUpload,uploadID:String) throws {
        try validate()
        guard owner==inventory.chat,game==inventory.game,upload==uploadID,files.count==inventory.files.count else {throw HallowSavedCatalogError.conflict}
        for (expected,actual) in zip(files,inventory.files) {
            guard expected.index==actual.index,expected.path==actual.path,expected.size==actual.size,
                  expected.parts.count==actual.parts.count else {throw HallowSavedCatalogError.conflict}
            for (a,b) in zip(expected.parts,actual.parts) {
                guard a.offset==b.offset,a.size==b.size else {throw HallowSavedCatalogError.conflict}
            }
        }
    }
}

/// Exact legacy native schema. v2/hashes require an explicit catalog schema update.
struct HallowSavedUpload:Codable {
    struct Part:Codable { let offset:Int64, size:Int64, message:Int64 }
    struct File:Codable { let index:UInt32, path:String, size:Int64, parts:[Part] }
    let version:Int, game:String, chat:Int64, files:[File]
}

private enum CatalogJSON {
    static func quoted(_ value:String) -> String {
        var result="\""
        for unit in value.utf16 {
            switch unit {
            case 34:result += "\\\""
            case 92:result += "\\\\"
            case 8:result += "\\b"
            case 9:result += "\\t"
            case 10:result += "\\n"
            case 12:result += "\\f"
            case 13:result += "\\r"
            case 0..<32,127...UInt16.max:result += String(format:"\\u%04x",Int(unit))
            default:result.unicodeScalars.append(UnicodeScalar(unit)!)
            }
        }
        return result+"\""
    }
    static func strings(_ value:[String:String]) -> Data {
        Data(("{"+value.keys.sorted().map { quoted($0)+":"+quoted(value[$0]!) }.joined(separator:",")+"}").utf8)
    }
    static func native(_ value:HallowSavedUpload) -> Data {
        let files=value.files.map { f -> String in
            let parts=f.parts.map { "{\"message\":\($0.message),\"offset\":\($0.offset),\"size\":\($0.size)}" }.joined(separator:",")
            return "{\"index\":\(f.index),\"parts\":[\(parts)],\"path\":\(quoted(f.path)),\"size\":\(f.size)}"
        }.joined(separator:",")
        return Data("{\"chat\":\(value.chat),\"files\":[\(files)],\"game\":\(quoted(value.game)),\"version\":1}".utf8)
    }
    static func hash(_ data:Data) -> String { SHA256.hash(data:data).map { String(format:"%02x",$0) }.joined() }
}

struct HallowCatalogInventory {
    struct Entry { let path:String, offset:Int64, size:Int64, message:Int64, caption:String }
    let value:HallowSavedUpload, entries:[Entry], total:Int64, canonical:Data
    static func safePath(_ path:String) -> Bool {
        guard !path.isEmpty,path.utf8.count<=240,!path.contains("\\"),!path.contains(":"),
              !path.unicodeScalars.contains(where:{ $0.value<32 || "<>\"|?*".unicodeScalars.contains($0) }) else { return false }
        let pieces=path.components(separatedBy:"/")
        let reserved=Set(["con","prn","aux","nul"]+(1...9).flatMap { ["com\($0)","lpt\($0)"] })
        guard pieces.first?.lowercased() != ".hallow" else { return false }
        return pieces.allSatisfy { !$0.isEmpty && ![".",".."].contains($0) && !$0.hasSuffix(".") && !$0.hasSuffix(" ") && !reserved.contains($0.components(separatedBy:".")[0].lowercased()) }
    }
    init(data:Data,owner:Int64) throws {
        guard owner>0,!data.isEmpty,data.count<=HallowCatalogCommit.maximumInventory,
              let object=try JSONSerialization.jsonObject(with:data) as? [String:Any],
              Set(object.keys)==Set(["version","game","chat","files"]),
              let files=object["files"] as? [[String:Any]],files.count<=2048 else { throw HallowSavedCatalogError.invalid }
        for f in files {
            guard Set(f.keys)==Set(["index","path","size","parts"]),let parts=f["parts"] as? [[String:Any]],
                  parts.allSatisfy({Set($0.keys)==Set(["offset","size","message"])}) else { throw HallowSavedCatalogError.invalid }
        }
        let value=try JSONDecoder().decode(HallowSavedUpload.self,from:data)
        guard value.version==1,value.chat==owner,value.game.range(of:"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$",options:.regularExpression) != nil,
              Self.safePath(value.game),!value.files.isEmpty else { throw HallowSavedCatalogError.invalid }
        var paths=Set<String>(),indices=Set<UInt32>(),messages=Set<Int64>(),entries=[Entry](),total:Int64=0
        for file in value.files {
            guard Self.safePath(file.path),file.size>=0,paths.insert(file.path.lowercased()).inserted,
                  indices.insert(file.index).inserted else { throw HallowSavedCatalogError.invalid }
            var expected:Int64=0
            for (index,part) in file.parts.enumerated() {
                guard part.offset==expected,part.size>0,part.size<=4_000*1_048_576,
                      part.message>0,part.message<(1<<51),part.message%1_048_576==0,
                      messages.insert(part.message).inserted,part.size<=Int64.max-expected,entries.count<2048 else { throw HallowSavedCatalogError.invalid }
                expected+=part.size
                entries.append(Entry(path:file.path,offset:part.offset,size:part.size,message:part.message,
                    caption:"PC Games \(value.game) \(file.path) part \(index+1) bytes \(part.offset)-\(expected)"))
            }
            guard expected==file.size,file.size<=Int64.max-total else { throw HallowSavedCatalogError.incomplete }
            total+=file.size
        }
        for path in paths {
            let p=path.split(separator:"/")
            if p.count>1 { for n in 1..<p.count where paths.contains(p.prefix(n).joined(separator:"/")) { throw HallowSavedCatalogError.invalid } }
        }
        let canonical=CatalogJSON.native(value)
        guard canonical.count<=HallowCatalogCommit.maximumInventory else { throw HallowSavedCatalogError.invalid }
        self.value=value;self.entries=entries;self.total=total;self.canonical=canonical
    }
}

struct HallowCatalogCommit:Identifiable {
    static let schema="hallow.saved-catalog.commit/1",filename="hallow-catalog-v1.json"
    static let integritySchema="hallow.saved-catalog.commit/2",integrityFilename="hallow-catalog-v2.json"
    static let saveFilename="hallow-save-catalog-v1.json"
    static let maximumInventory=1_048_576,maximumCommit=1_500_000
    let id:String,owner:Int64,inventory:HallowCatalogInventory,data:Data,digest:String
    let integrity:HallowGameIntegrity.Reference?
    /// Save snapshots share the verified transport, but are not playable games.
    var isSaveSnapshot:Bool {
        integrity != nil && inventory.value.game.range(of:"^Save-[0-9a-f]{16}-[0-9a-f]{32}$",options:.regularExpression) != nil &&
        inventory.value.files.contains(where:{$0.path=="hallow-save-v1.json"})
    }
    var saveGamePrefix:String {String(inventory.value.game.dropFirst("Save-".count).prefix(16))}
    var documentFilename:String {isSaveSnapshot ? Self.saveFilename:(integrity == nil ? Self.filename:Self.integrityFilename)}
    var caption:String {
        if isSaveSnapshot {return "HALLOW-SAVES v1 \(saveGamePrefix) \(id) \(digest)"}
        return "HALLOW-CATALOG v\(integrity == nil ? 1:2) \(id) \(digest)"
    }
    var discoveryQuery:String {isSaveSnapshot ? "HALLOW-SAVES \(saveGamePrefix) \(id)":"HALLOW-CATALOG "+id}
    var title:String {
        let game=inventory.value.game
        guard let suffix=game.range(of:"-[0-9a-f]{32}$",options:.regularExpression) else {return game}
        return String(game[..<suffix.lowerBound])
    }
    init(inventory data:Data,owner:Int64,uploadID supplied:String?=nil,integrity:HallowGameIntegrity.Reference?=nil) throws {
        let inventory=try HallowCatalogInventory(data:data,owner:owner)
        let uploadID=supplied ?? String(CatalogJSON.hash(Data("hallow.saved-catalog.id/1\n\(owner)\n".utf8)+inventory.canonical).prefix(32))
        guard uploadID.range(of:"^[0-9a-f]{32}$",options:.regularExpression) != nil else { throw HallowSavedCatalogError.invalid }
        var fields=["schema":integrity == nil ? Self.schema:Self.integritySchema,"owner":String(owner),"upload":uploadID,
            "inventory_b64":inventory.canonical.base64EncodedString(),"inventory_sha256":CatalogJSON.hash(inventory.canonical)]
        if let integrity {
            try integrity.validate();fields["integrity_message"]=String(integrity.message)
            fields["integrity_bytes"]=String(integrity.bytes);fields["integrity_sha256"]=integrity.sha256
        }
        let body=CatalogJSON.strings(fields)
        guard body.count<=Self.maximumCommit else { throw HallowSavedCatalogError.invalid }
        id=uploadID;self.owner=owner;self.inventory=inventory;self.data=body;digest=CatalogJSON.hash(body);self.integrity=integrity
    }
    init(data:Data,owner:Int64) throws {
        guard !data.isEmpty,data.count<=Self.maximumCommit,
              let fields=try JSONSerialization.jsonObject(with:data) as? [String:String],
              fields["owner"]==String(owner),CatalogJSON.strings(fields)==data,
              let encoded=fields["inventory_b64"],let native=Data(base64Encoded:encoded),native.base64EncodedString()==encoded,
              fields["inventory_sha256"]==CatalogJSON.hash(native) else { throw HallowSavedCatalogError.invalid }
        var keys=Set(["schema","owner","upload","inventory_b64","inventory_sha256"])
        var integrity:HallowGameIntegrity.Reference?
        if fields["schema"]==Self.integritySchema {
            keys.formUnion(["integrity_message","integrity_bytes","integrity_sha256"])
            guard let message=fields["integrity_message"].flatMap(Int64.init),let bytes=fields["integrity_bytes"].flatMap(Int.init),
                  let hash=fields["integrity_sha256"] else {throw HallowSavedCatalogError.invalid}
            integrity = .init(message:message,bytes:bytes,sha256:hash)
        } else {guard fields["schema"]==Self.schema else {throw HallowSavedCatalogError.invalid}}
        guard Set(fields.keys)==keys,let upload=fields["upload"] else {throw HallowSavedCatalogError.invalid}
        let value=try HallowCatalogCommit(inventory:native,owner:owner,uploadID:upload,integrity:integrity)
        guard value.inventory.canonical==native,value.data==data else { throw HallowSavedCatalogError.invalid }
        self=value
    }
    static func select(_ values:[Self]) throws -> (commits:[Self],conflicts:Int) {
        guard Set(values.map(\.owner)).count<=1 else { throw HallowSavedCatalogError.wrongAccount }
        var selected=[String:Self](),conflicts=Set<String>()
        for value in values {
            if let old=selected[value.id],old.digest != value.digest { conflicts.insert(value.id) }
            else { selected[value.id]=value }
        }
        return (selected.keys.sorted().filter { !conflicts.contains($0) }.map { selected[$0]! },conflicts.count)
    }
}

struct HallowCatalogSnapshot {
    let commits:[HallowCatalogCommit],rejected:Int,conflicts:Int,truncated:Bool
}

/// M1's bounded reassembly utility, also used by the storage demonstration.
/// Only verified chunks survive interruption. Destination is an explicit owned
/// workspace, not the selected upload folder or an implicit full phone install.
enum HallowVerifiedGameRestore {
    struct Receipt:Codable {let files:Int,parts:Int,fetchedBytes:Int64,reusedBytes:Int64}
    typealias Fetch=(HallowCatalogInventory.Entry,Int64,Int) async throws -> Data
    private static func regular(_ url:URL,size:Int64?=nil) throws -> Int32 {
        let fd=open(url.path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)
        guard fd>=0 else {throw HallowSavedCatalogError.unavailable}
        var s=stat()
        guard fstat(fd,&s)==0,s.st_mode&S_IFMT==S_IFREG,s.st_nlink==1,
              size.map({s.st_size==$0}) ?? true else {close(fd);throw HallowSavedCatalogError.invalid}
        return fd
    }
    private static func directory(_ url:URL) throws {
        var s=stat()
        if lstat(url.path,&s) != 0 {
            guard errno==ENOENT else {throw HallowSavedCatalogError.invalid}
            try FileManager.default.createDirectory(at:url,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])
            guard lstat(url.path,&s)==0 else {throw HallowSavedCatalogError.invalid}
        }
        guard s.st_mode&S_IFMT==S_IFDIR,s.st_uid==geteuid() else {throw HallowSavedCatalogError.invalid}
    }
    private static func copy(_ fd:Int32,to output:Int32?,hash:inout SHA256) throws {
        var buffer=[UInt8](repeating:0,count:65_536)
        while true {
            try Task.checkCancellation()
            let count=read(fd,&buffer,buffer.count)
            if count<0 && errno==EINTR {continue}
            guard count>=0 else {throw HallowSavedCatalogError.unavailable}
            if count==0 {break}
            let data=Data(buffer.prefix(count));hash.update(data:data)
            if let output {try write(data,to:output)}
        }
    }
    private static func write(_ data:Data,to fd:Int32) throws {
        try data.withUnsafeBytes {bytes in
            var position=0
            while position<data.count {
                let count=Darwin.write(fd,bytes.baseAddress!+position,data.count-position)
                if count<0 && errno==EINTR {continue}
                guard count>0 else {throw HallowSavedCatalogError.unavailable};position+=count
            }
        }
    }
    private static func verified(_ url:URL,size:Int64,sha256:String) throws -> Bool {
        var s=stat()
        if lstat(url.path,&s) != 0 {guard errno==ENOENT else {throw HallowSavedCatalogError.invalid};return false}
        let fd=try regular(url);defer {close(fd)}
        guard fstat(fd,&s)==0,s.st_size==size else {return false}
        var hash=SHA256();try copy(fd,to:nil,hash:&hash)
        return hash.finalize().map {String(format:"%02x",$0)}.joined()==sha256
    }
    static func restore(commit:HallowCatalogCommit,integrity:HallowGameIntegrity,to root:URL,
                        fetch:Fetch) async throws -> Receipt {
        guard let reference=commit.integrity else {throw HallowSavedCatalogError.incomplete}
        let encoded=try integrity.encoded()
        guard reference.bytes==encoded.count,reference.sha256==HallowGameIntegrity.hash(encoded) else {throw HallowSavedCatalogError.conflict}
        try integrity.matches(commit.inventory.value,uploadID:commit.id)
        try directory(root)
        // A workspace marker prevents mixing accounts, versions or uploads.
        let marker=root.appendingPathComponent("workspace.json")
        let markerData=Data("\(commit.owner)\n\(commit.id)\n\(commit.digest)\n".utf8)
        if FileManager.default.fileExists(atPath:marker.path) {
            let fd=try regular(marker,size:Int64(markerData.count));defer {close(fd)}
            var found=Data(count:markerData.count)
            let n=found.withUnsafeMutableBytes {pread(fd,$0.baseAddress,$0.count,0)}
            guard n==found.count,found==markerData else {throw HallowSavedCatalogError.conflict}
        } else {
            guard try FileManager.default.contentsOfDirectory(atPath:root.path).isEmpty else {throw HallowSavedCatalogError.conflict}
            let fd=open(marker.path,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0o600)
            guard fd>=0 else {throw HallowSavedCatalogError.conflict};defer {close(fd)}
            try write(markerData,to:fd);guard fsync(fd)==0 else {throw HallowSavedCatalogError.unavailable}
        }
        let lockURL=root.appendingPathComponent("restore.lock")
        let lock=open(lockURL.path,O_RDWR|O_CREAT|O_CLOEXEC|O_NOFOLLOW,0o600)
        guard lock>=0 else {throw HallowSavedCatalogError.invalid}
        defer {flock(lock,LOCK_UN);close(lock)}
        var lockStat=stat()
        guard fstat(lock,&lockStat)==0,lockStat.st_mode&S_IFMT==S_IFREG,lockStat.st_nlink==1,
              flock(lock,LOCK_EX|LOCK_NB)==0 else {throw HallowSavedCatalogError.conflict}
        let chunks=root.appendingPathComponent("chunks"),outputs=root.appendingPathComponent("files")
        try directory(chunks);try directory(outputs)
        var fetched:Int64=0,reused:Int64=0,partCount=0
        for file in integrity.files {
            try Task.checkCancellation()
            let actual=commit.inventory.value.files.first {$0.index==file.index}!
            for (index,part) in file.parts.enumerated() {
                let cache=chunks.appendingPathComponent(part.sha256+".bin")
                if try verified(cache,size:part.size,sha256:part.sha256) {reused+=part.size;partCount+=1;continue}
                let temp=chunks.appendingPathComponent(UUID().uuidString+".partial")
                let fd=open(temp.path,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0o600)
                guard fd>=0 else {throw HallowSavedCatalogError.invalid}
                var hash=SHA256(),position:Int64=0,complete=false
                do {
                    defer {close(fd);if !complete {unlink(temp.path)}}
                    let source=actual.parts[index]
                    let entry=HallowCatalogInventory.Entry(path:file.path,offset:source.offset,size:source.size,message:source.message,
                        caption:"PC Games \(commit.inventory.value.game) \(file.path) part \(index+1) bytes \(source.offset)-\(source.offset+source.size)")
                    while position<part.size {
                        try Task.checkCancellation()
                        let length=Int(min(65_536,part.size-position))
                        let data=try await fetch(entry,position,length)
                        try Task.checkCancellation()
                        guard data.count==length else {throw HallowSavedCatalogError.incomplete}
                        hash.update(data:data);try write(data,to:fd);position+=Int64(data.count);fetched+=Int64(data.count)
                    }
                    guard hash.finalize().map({String(format:"%02x",$0)}).joined()==part.sha256 else {throw HallowSavedCatalogError.conflict}
                    guard fsync(fd)==0 else {throw HallowSavedCatalogError.unavailable}
                    // Any previous cache is generated data in this exact owned workspace.
                    if FileManager.default.fileExists(atPath:cache.path) {
                        let old=try regular(cache);close(old)
                    }
                    guard rename(temp.path,cache.path)==0 else {throw HallowSavedCatalogError.unavailable}
                    complete=true;partCount+=1
                }
            }
            let output=outputs.appendingPathComponent(String(file.index)+".bin")
            if try verified(output,size:file.size,sha256:file.sha256) {continue}
            let temp=outputs.appendingPathComponent(UUID().uuidString+".partial")
            let fd=open(temp.path,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0o600)
            guard fd>=0 else {throw HallowSavedCatalogError.invalid}
            var hash=SHA256(),complete=false
            do {
                defer {close(fd);if !complete {unlink(temp.path)}}
                for part in file.parts {
                    let source=try regular(chunks.appendingPathComponent(part.sha256+".bin"),size:part.size)
                    do {defer {close(source)};try copy(source,to:fd,hash:&hash)}
                }
                guard hash.finalize().map({String(format:"%02x",$0)}).joined()==file.sha256 else {throw HallowSavedCatalogError.conflict}
                guard fsync(fd)==0 else {throw HallowSavedCatalogError.unavailable}
                if FileManager.default.fileExists(atPath:output.path) {let old=try regular(output);close(old)}
                guard rename(temp.path,output.path)==0 else {throw HallowSavedCatalogError.unavailable};complete=true
            }
        }
        return Receipt(files:integrity.files.count,parts:partCount,fetchedBytes:fetched,reusedBytes:reused)
    }
}

/// Foreground metadata operations in the authenticated app. The default reader
/// accepts only small catalog documents in this app's TDLib cache. No game bytes
/// are downloaded. Neither this class nor the envelope grants game execution.
@MainActor final class HallowSavedCatalogClient {
    typealias Request=([String:Any]) async throws -> [String:Any]
    typealias ReadDocument=(Int64,Int) async throws -> Data
    private let td:Request,requireCurrent:() throws -> Void,readDocument:ReadDocument?
    private let filesRoot:URL,stagingRoot:URL,downloadWait:Duration
    private var runtimeReadInProgress=false
    init(td:@escaping Request,requireCurrent:@escaping () throws -> Void,
         filesRoot:URL=FileManager.default.temporaryDirectory.appendingPathComponent("tdlib-files"),
         stagingRoot:URL=FileManager.default.temporaryDirectory.appendingPathComponent("hallow-catalog"),
         readDocument:ReadDocument?=nil,downloadWait:Duration = .seconds(60)) {
        self.td=td;self.requireCurrent=requireCurrent;self.filesRoot=filesRoot;self.stagingRoot=stagingRoot;self.readDocument=readDocument;self.downloadWait=downloadWait
    }
    private func check() throws {
        try Task.checkCancellation()
        guard downloadWait > .zero,downloadWait <= .seconds(60) else {throw HallowSavedCatalogError.invalid}
        try requireCurrent()
    }
    private func request(_ value:[String:Any]) async throws -> [String:Any] {
        try check();let result=try await td(value);try check();return result
    }
    private static func integer(_ value:Any?) -> Int64? {
        guard let n=value as? NSNumber,CFGetTypeID(n) != CFBooleanGetTypeID(),n.decimalValue==Decimal(n.int64Value) else { return nil }
        return n.int64Value
    }
    private func identity(_ owner:Int64) async throws {
        let me=try await request(["@type":"getMe"])
        guard owner>0,Self.integer(me["id"])==owner else { throw HallowSavedCatalogError.wrongAccount }
    }
    private func savedChat(_ owner:Int64) async throws {
        try await identity(owner)
        let chat=try await request(["@type":"createPrivateChat","user_id":owner,"force":false])
        guard Self.integer(chat["id"])==owner,let type=chat["type"] as? [String:Any],
              type["@type"] as? String=="chatTypePrivate",Self.integer(type["user_id"])==owner else { throw HallowSavedCatalogError.wrongAccount }
        try await identity(owner)
    }
    private static func document(_ message:[String:Any],owner:Int64,caption:String?=nil) -> (id:Int64,size:Int,caption:String)? {
        guard let id=integer(message["id"]),id>0,id<(1<<51),id%1_048_576==0,
              integer(message["chat_id"])==owner,message["is_outgoing"] as? Bool==true,
              message["sending_state"]==nil,message["forward_info"]==nil,
              let sender=message["sender_id"] as? [String:Any],sender["@type"] as? String=="messageSenderUser",integer(sender["user_id"])==owner,
              let content=message["content"] as? [String:Any],content["@type"] as? String=="messageDocument",
              let text=(content["caption"] as? [String:Any])?["text"] as? String,
              caption.map({$0==text}) ?? true,
              let doc=content["document"] as? [String:Any],let filename=doc["file_name"] as? String,
              let file=doc["document"] as? [String:Any],let fileID=integer(file["id"]),fileID>0,fileID<=Int64(Int32.max),
              let size=integer(file["size"]),size>0 else { return nil }
        let limit:Int
        if text.hasPrefix("HALLOW-CATALOG v1 "),filename==HallowCatalogCommit.filename {limit=HallowCatalogCommit.maximumCommit}
        else if text.hasPrefix("HALLOW-CATALOG v2 "),filename==HallowCatalogCommit.integrityFilename {limit=HallowCatalogCommit.maximumCommit}
        else if text.hasPrefix("HALLOW-SAVES v1 "),filename==HallowCatalogCommit.saveFilename {limit=HallowCatalogCommit.maximumCommit}
        else if text.hasPrefix("HALLOW-INTEGRITY v1 "),filename==HallowGameIntegrity.filename {limit=HallowGameIntegrity.maximumBytes}
        else {return nil}
        guard size<=Int64(limit) else {return nil}
        return (fileID,Int(size),text)
    }
    private func bytes(file:Int64,size:Int) async throws -> Data {
        try check()
        let lease=try await HallowCatalogDownloadLeases.claim(file,wait:downloadWait,current:check)
        defer {HallowCatalogDownloadLeases.release(lease)}
        if let readDocument { let data=try await readDocument(file,size);try check();guard data.count==size else { throw HallowSavedCatalogError.invalid };return data }
        let result=try await request(["@type":"downloadFile","file_id":file,"priority":16,"offset":0,"limit":size,"synchronous":true])
        guard Self.integer(result["id"])==file,Self.integer(result["size"])==Int64(size),
              let local=result["local"] as? [String:Any],local["is_downloading_completed"] as? Bool==true,
              let path=local["path"] as? String else { throw HallowSavedCatalogError.incomplete }
        let roots=[filesRoot,stagingRoot].map {$0.resolvingSymlinksInPath().standardizedFileURL.path+"/"}
        let resolved=URL(fileURLWithPath:path).resolvingSymlinksInPath().standardizedFileURL.path
        guard roots.contains(where:{resolved.hasPrefix($0)}) else { throw HallowSavedCatalogError.invalid }
        let fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW)
        guard fd>=0 else { throw HallowSavedCatalogError.invalid };defer {close(fd)}
        var before=stat();guard fstat(fd,&before)==0,before.st_mode&S_IFMT==S_IFREG,before.st_size==Int64(size),before.st_nlink==1 else { throw HallowSavedCatalogError.invalid }
        var data=Data(count:size)
        let got=data.withUnsafeMutableBytes { buffer -> Bool in
            var position=0
            while position<size {
                let count=pread(fd,buffer.baseAddress!+position,size-position,off_t(position))
                if count<0 && errno==EINTR {continue};if count<=0 {return false};position+=count
            };return true
        }
        var after=stat();guard got,fstat(fd,&after)==0,before.st_size==after.st_size,
              before.st_mtimespec.tv_sec==after.st_mtimespec.tv_sec,before.st_mtimespec.tv_nsec==after.st_mtimespec.tv_nsec else { throw HallowSavedCatalogError.invalid }
        return data
    }
    private func verifySources(_ inventory:HallowCatalogInventory,owner:Int64) async throws {
        for start in stride(from:0,to:inventory.entries.count,by:100) {
            try await identity(owner)
            let batch=Array(inventory.entries[start..<min(start+100,inventory.entries.count)])
            let result=try await request(["@type":"getMessages","chat_id":owner,"message_ids":batch.map(\.message)])
            guard let messages=result["messages"] as? [[String:Any]],messages.count==batch.count else { throw HallowSavedCatalogError.incomplete }
            var indexed=[Int64:[String:Any]]()
            for message in messages { guard let id=Self.integer(message["id"]),indexed[id]==nil else { throw HallowSavedCatalogError.invalid };indexed[id]=message }
            for entry in batch {
                guard let message=indexed[entry.message],Self.integer(message["chat_id"])==owner,
                      message["is_outgoing"] as? Bool==true,message["sending_state"]==nil,message["forward_info"]==nil,
                      let sender=message["sender_id"] as? [String:Any],sender["@type"] as? String=="messageSenderUser",
                      Self.integer(sender["user_id"])==owner,
                      let content=message["content"] as? [String:Any],content["@type"] as? String=="messageDocument",
                      (content["caption"] as? [String:Any])?["text"] as? String==entry.caption,
                      let doc=content["document"] as? [String:Any],let file=doc["document"] as? [String:Any],
                      Self.integer(file["size"])==entry.size else { throw HallowSavedCatalogError.incomplete }
            }
        }
        try await identity(owner)
    }
    func loadIntegrity(_ commit:HallowCatalogCommit) async throws -> HallowGameIntegrity {
        guard let reference=commit.integrity else {throw HallowSavedCatalogError.incomplete}
        try reference.validate();try await identity(commit.owner)
        let result=try await request(["@type":"getMessages","chat_id":commit.owner,"message_ids":[reference.message]])
        let caption="HALLOW-INTEGRITY v1 \(commit.id) \(reference.sha256)"
        guard let messages=result["messages"] as? [[String:Any]],messages.count==1,
              Self.integer(messages[0]["id"])==reference.message,
              let doc=Self.document(messages[0],owner:commit.owner,caption:caption),doc.size==reference.bytes else {throw HallowSavedCatalogError.incomplete}
        let data=try await bytes(file:doc.id,size:doc.size)
        guard HallowGameIntegrity.hash(data)==reference.sha256 else {throw HallowSavedCatalogError.conflict}
        let integrity=try HallowGameIntegrity.read(data)
        try integrity.matches(commit.inventory.value,uploadID:commit.id);try await identity(commit.owner)
        return integrity
    }
    /// Explicit storage qualification/reassembly, not an automatic game install.
    func restoreVerified(_ commit:HallowCatalogCommit,to workspace:URL) async throws -> HallowVerifiedGameRestore.Receipt {
        let integrity=try await loadIntegrity(commit)
        var ids=[Int64:Int64]()
        return try await HallowVerifiedGameRestore.restore(commit:commit,integrity:integrity,to:workspace) {entry,offset,length in
            try await self.identity(commit.owner)
            let fileID:Int64
            if let cached=ids[entry.message] {fileID=cached}
            else {
                let response=try await self.request(["@type":"getMessages","chat_id":commit.owner,"message_ids":[entry.message]])
                guard let messages=response["messages"] as? [[String:Any]],messages.count==1 else {throw HallowSavedCatalogError.incomplete}
                let message=messages[0]
                guard Self.integer(message["id"])==entry.message,Self.integer(message["chat_id"])==commit.owner,
                      message["is_outgoing"] as? Bool==true,message["sending_state"]==nil,message["forward_info"]==nil,
                      let sender=message["sender_id"] as? [String:Any],sender["@type"] as? String=="messageSenderUser",
                      Self.integer(sender["user_id"])==commit.owner,
                      let content=message["content"] as? [String:Any],content["@type"] as? String=="messageDocument",
                      (content["caption"] as? [String:Any])?["text"] as? String==entry.caption,
                      let document=content["document"] as? [String:Any],let file=document["document"] as? [String:Any],
                      Self.integer(file["size"])==entry.size,let id=Self.integer(file["id"]),id>0,id<=Int64(Int32.max) else {throw HallowSavedCatalogError.incomplete}
                fileID=id;ids[entry.message]=id
            }
            let data=try await self.range(file:fileID,size:entry.size,offset:offset,length:length)
            try await self.identity(commit.owner);return data
        }
    }
    /// Bounded, checksum-verified metadata inside an already committed upload.
    /// Save history uses this to inspect version headers without restoring each
    /// version's payload. The original message/account bindings still apply.
    func verifiedSmallFile(_ commit:HallowCatalogCommit,path:String,maximumBytes:Int=262_144) async throws -> Data {
        guard maximumBytes>0,maximumBytes<=262_144 else {throw HallowSavedCatalogError.invalid}
        let plan=try await loadIntegrity(commit)
        guard let expected=plan.files.first(where:{$0.path==path}),expected.size<=Int64(maximumBytes),
              let file=commit.inventory.value.files.first(where:{$0.index==expected.index}) else {throw HallowSavedCatalogError.invalid}
        var bytes=Data()
        for (index,part) in file.parts.enumerated() {
            let response=try await request(["@type":"getMessages","chat_id":commit.owner,"message_ids":[part.message]])
            let caption="PC Games \(commit.inventory.value.game) \(file.path) part \(index+1) bytes \(part.offset)-\(part.offset+part.size)"
            guard let messages=response["messages"] as? [[String:Any]],messages.count==1,
                  Self.integer(messages[0]["id"])==part.message,Self.integer(messages[0]["chat_id"])==commit.owner,
                  messages[0]["is_outgoing"] as? Bool==true,messages[0]["sending_state"]==nil,messages[0]["forward_info"]==nil,
                  let sender=messages[0]["sender_id"] as? [String:Any],sender["@type"] as? String=="messageSenderUser",
                  Self.integer(sender["user_id"])==commit.owner,
                  let content=messages[0]["content"] as? [String:Any],content["@type"] as? String=="messageDocument",
                  (content["caption"] as? [String:Any])?["text"] as? String==caption,
                  let document=content["document"] as? [String:Any],let remote=document["document"] as? [String:Any],
                  Self.integer(remote["size"])==part.size,let id=Self.integer(remote["id"]),id>0,id<=Int64(Int32.max) else {throw HallowSavedCatalogError.invalid}
            var hash=SHA256(),offset:Int64=0
            while offset<part.size {
                let data=try await range(file:id,size:part.size,offset:offset,length:Int(min(65_536,part.size-offset)))
                bytes.append(data);hash.update(data:data);offset+=Int64(data.count)
            }
            guard hash.finalize().map({String(format:"%02x",$0)}).joined()==expected.parts[index].sha256 else {throw HallowSavedCatalogError.conflict}
        }
        guard bytes.count==expected.size,HallowGameIntegrity.hash(bytes)==expected.sha256 else {throw HallowSavedCatalogError.conflict}
        try await identity(commit.owner);return bytes
    }
    /// Read-only live availability, including legacy uploads without hashes.
    /// Metadata identity/size is not a whole-content integrity assertion.
    func verifyAvailability(_ commit:HallowCatalogCommit) async throws {
        try await savedChat(commit.owner)
        try await verifySources(commit.inventory,owner:commit.owner)
        try await identity(commit.owner)
    }
    /// Bounded seekable-title intake. Fetch each TDLib document once, then
    /// deliver small local slices. This avoids thousands of Telegram round
    /// trips for a PAK. The receiver must verify whole-part and file hashes
    /// before exposing anything to a runtime. TDLib's file cache remains real.
    func streamRuntimeFile(_ commit:HallowCatalogCommit,file index:UInt32,maximumBytes:Int64,
                           consume:(Data) throws -> Void) async throws {
        guard !commit.isSaveSnapshot,maximumBytes>0,maximumBytes<=128*1_048_576,
              let file=commit.inventory.value.files.first(where:{$0.index==index}),
              file.size>0,file.size<=maximumBytes,!runtimeReadInProgress else {throw HallowSavedCatalogError.invalid}
        runtimeReadInProgress=true;defer {runtimeReadInProgress=false}
        try await identity(commit.owner)
        for (index,part) in file.parts.enumerated() {
            let response=try await request(["@type":"getMessages","chat_id":commit.owner,"message_ids":[part.message]])
            let caption="PC Games \(commit.inventory.value.game) \(file.path) part \(index+1) bytes \(part.offset)-\(part.offset+part.size)"
            guard let messages=response["messages"] as? [[String:Any]],messages.count==1,
                  Self.integer(messages[0]["id"])==part.message,Self.integer(messages[0]["chat_id"])==commit.owner,
                  messages[0]["is_outgoing"] as? Bool==true,messages[0]["sending_state"]==nil,messages[0]["forward_info"]==nil,
                  let sender=messages[0]["sender_id"] as? [String:Any],sender["@type"] as? String=="messageSenderUser",
                  Self.integer(sender["user_id"])==commit.owner,
                  let content=messages[0]["content"] as? [String:Any],content["@type"] as? String=="messageDocument",
                  (content["caption"] as? [String:Any])?["text"] as? String==caption,
                  let document=content["document"] as? [String:Any],let remote=document["document"] as? [String:Any],
                  Self.integer(remote["size"])==part.size,let fileID=Self.integer(remote["id"]),fileID>0,fileID<=Int64(Int32.max)
            else {throw HallowSavedCatalogError.incomplete}
            let lease=try await HallowCatalogDownloadLeases.claim(fileID,wait:downloadWait,current:check)
            defer {HallowCatalogDownloadLeases.release(lease)}
            let value=try await request(["@type":"downloadFile","file_id":fileID,"priority":16,
                "offset":0,"limit":0,"synchronous":true])
            guard Self.integer(value["id"])==fileID,Self.integer(value["size"])==part.size,
                  let local=value["local"] as? [String:Any],local["is_downloading_completed"] as? Bool==true,
                  let path=local["path"] as? String else {throw HallowSavedCatalogError.incomplete}
            try await identity(commit.owner)
            let root=filesRoot.resolvingSymlinksInPath().standardizedFileURL.path+"/"
            let url=URL(fileURLWithPath:path)
            let resolved=url.resolvingSymlinksInPath().standardizedFileURL.path
            var entry=stat()
            // Normalize system aliases such as /var -> /private/var, while
            // refusing a symlink as the document itself or an escaped parent.
            guard lstat(path,&entry)==0,entry.st_mode&S_IFMT==S_IFREG,
                  resolved.hasPrefix(root) else {throw HallowSavedCatalogError.invalid}
            let fd=open(resolved,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)
            guard fd>=0 else {throw HallowSavedCatalogError.invalid}
            do {
                defer {close(fd)}
                var before=stat()
                guard fstat(fd,&before)==0,before.st_mode&S_IFMT==S_IFREG,before.st_nlink==1,
                      before.st_size==part.size else {throw HallowSavedCatalogError.incomplete}
                var position:Int64=0,buffer=[UInt8](repeating:0,count:65_536)
                while position<part.size {
                    try check()
                    let n=pread(fd,&buffer,Int(min(Int64(buffer.count),part.size-position)),off_t(position))
                    if n<0 && errno==EINTR {continue}
                    guard n>0 else {throw HallowSavedCatalogError.incomplete}
                    try consume(Data(buffer.prefix(n)));position+=Int64(n)
                    // Let account changes, cancellation and the foreground UI
                    // run while hashing/copying this local working set.
                    if position%1_048_576==0 {await Task.yield()}
                }
                var after=stat()
                guard fstat(fd,&after)==0,before.st_size==after.st_size,
                      before.st_mtimespec.tv_sec==after.st_mtimespec.tv_sec,
                      before.st_mtimespec.tv_nsec==after.st_mtimespec.tv_nsec else {throw HallowSavedCatalogError.incomplete}
            }
            try await identity(commit.owner)
        }
        try check()
    }
    /// Native-provider entry point: original file index and logical range to
    /// authenticated Telegram parts, without assembling a full game file.
    /// This validates current account/message/part identity and available bytes.
    /// An arbitrary subrange cannot prove a whole-part SHA-256; callers must not
    /// label these bytes checksum-verified unless a matching block proof exists.
    func runtimeRange(_ commit:HallowCatalogCommit,file index:UInt32,offset:Int64,length:Int) async throws -> Data {
        guard !commit.isSaveSnapshot,offset>=0,length>=0,length<=8*1024*1024,
              let file=commit.inventory.value.files.first(where:{$0.index==index}),
              offset<=file.size,Int64(length)<=file.size-offset else {throw HallowSavedCatalogError.invalid}
        guard !runtimeReadInProgress else {throw HallowSavedCatalogError.conflict}
        runtimeReadInProgress=true;defer {runtimeReadInProgress=false}
        try await identity(commit.owner)
        if length==0 {return Data()}
        var result=Data(),at=offset
        result.reserveCapacity(length)
        for (partIndex,part) in file.parts.enumerated() {
            if result.count==length {break}
            if at>=part.offset+part.size {continue}
            guard at>=part.offset else {throw HallowSavedCatalogError.incomplete}
            let response=try await request(["@type":"getMessages","chat_id":commit.owner,"message_ids":[part.message]])
            let caption="PC Games \(commit.inventory.value.game) \(file.path) part \(partIndex+1) bytes \(part.offset)-\(part.offset+part.size)"
            guard let messages=response["messages"] as? [[String:Any]],messages.count==1,
                  Self.integer(messages[0]["id"])==part.message,Self.integer(messages[0]["chat_id"])==commit.owner,
                  messages[0]["is_outgoing"] as? Bool==true,messages[0]["sending_state"]==nil,messages[0]["forward_info"]==nil,
                  let sender=messages[0]["sender_id"] as? [String:Any],sender["@type"] as? String=="messageSenderUser",
                  Self.integer(sender["user_id"])==commit.owner,
                  let content=messages[0]["content"] as? [String:Any],content["@type"] as? String=="messageDocument",
                  (content["caption"] as? [String:Any])?["text"] as? String==caption,
                  let document=content["document"] as? [String:Any],let remote=document["document"] as? [String:Any],
                  Self.integer(remote["size"])==part.size,let id=Self.integer(remote["id"]),id>0,id<=Int64(Int32.max)
                  else {throw HallowSavedCatalogError.incomplete}
            let end=at+min(Int64(length-result.count),part.offset+part.size-at)
            while at<end {
                let count=Int(min(65_536,end-at))
                let bytes=try await range(file:id,size:part.size,offset:at-part.offset,length:count)
                guard bytes.count==count else {throw HallowSavedCatalogError.incomplete}
                result.append(bytes);at+=Int64(count)
            }
            try await identity(commit.owner)
        }
        guard result.count==length else {throw HallowSavedCatalogError.incomplete}
        try check();return result
    }
    private func range(file:Int64,size:Int64,offset:Int64,length:Int) async throws -> Data {
        guard offset>=0,length>0,length<=65_536,offset<=size,Int64(length)<=size-offset else {throw HallowSavedCatalogError.invalid}
        try check()
        let lease=try await HallowCatalogDownloadLeases.claim(file,wait:downloadWait,current:check)
        defer {HallowCatalogDownloadLeases.release(lease)}
        let value=try await request(["@type":"downloadFile","file_id":file,"priority":16,"offset":offset,"limit":length,"synchronous":true])
        guard Self.integer(value["id"])==file,Self.integer(value["size"])==size,
              let local=value["local"] as? [String:Any],let path=local["path"] as? String else {throw HallowSavedCatalogError.incomplete}
        let availability=try await request(["@type":"getFileDownloadedPrefixSize","file_id":file,"offset":offset])
        guard availability["@type"] as? String=="fileDownloadedPrefixSize",
              let prefix=Self.integer(availability["size"]),prefix>=Int64(length) else {throw HallowSavedCatalogError.incomplete}
        let root=filesRoot.resolvingSymlinksInPath().standardizedFileURL.path+"/"
        let resolved=URL(fileURLWithPath:path).resolvingSymlinksInPath().standardizedFileURL.path
        guard resolved.hasPrefix(root) else {throw HallowSavedCatalogError.invalid}
        let fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)
        guard fd>=0 else {throw HallowSavedCatalogError.invalid};defer {close(fd)}
        var before=stat()
        guard fstat(fd,&before)==0,before.st_mode&S_IFMT==S_IFREG,before.st_nlink==1,before.st_size>=offset+Int64(length) else {throw HallowSavedCatalogError.incomplete}
        var data=Data(count:length)
        try data.withUnsafeMutableBytes {bytes in
            var position=0
            while position<length {
                let n=pread(fd,bytes.baseAddress!+position,length-position,off_t(offset)+off_t(position))
                if n<0 && errno==EINTR {continue}
                guard n>0 else {throw HallowSavedCatalogError.incomplete};position+=n
            }
        }
        var after=stat()
        guard fstat(fd,&after)==0,before.st_size==after.st_size,before.st_mtimespec.tv_sec==after.st_mtimespec.tv_sec,
              before.st_mtimespec.tv_nsec==after.st_mtimespec.tv_nsec else {throw HallowSavedCatalogError.incomplete}
        return data
    }
    func publishIntegrity(_ plan:HallowGameIntegrity,timeout:TimeInterval=60,pollNanoseconds:UInt64=500_000_000) async throws -> HallowGameIntegrity.Reference {
        let data=try plan.encoded(),hash=HallowGameIntegrity.hash(data)
        let message=try await publishMetadata(owner:plan.owner,data:data,filename:HallowGameIntegrity.filename,
            caption:"HALLOW-INTEGRITY v1 \(plan.upload) \(hash)",query:"HALLOW-INTEGRITY "+plan.upload,
            timeout:timeout,pollNanoseconds:pollNanoseconds)
        return .init(message:message,bytes:data.count,sha256:hash)
    }
    private func search(owner:Int64,from:Int64=0,query:String="HALLOW-CATALOG") async throws -> [String:Any] {
        try await identity(owner)
        return try await request(["@type":"searchChatMessages","chat_id":owner,"query":query,
            "from_message_id":from,"offset":0,"limit":20,"filter":["@type":"searchMessagesFilterDocument"]])
    }
    func discover(owner:Int64,saveGame:String?=nil) async throws -> HallowCatalogSnapshot {
        if let saveGame {guard HallowGameIntegrity.digest(saveGame) else {throw HallowSavedCatalogError.invalid}}
        let query=saveGame.map{"HALLOW-SAVES "+String($0.prefix(16))} ?? "HALLOW-CATALOG"
        try await savedChat(owner)
        var values=[HallowCatalogCommit](),seen=Set<Int64>(),from:Int64=0,rejected=0,bytesRead=0,sourcesRead=0,truncated=true
        for _ in 0..<10 {
            let page=try await search(owner:owner,from:from,query:query)
            guard let messages=page["messages"] as? [[String:Any]],messages.count<=20,
                  let next=Self.integer(page["next_from_message_id"]),next>=0,next==0 || (next<(1<<51) && next%1_048_576==0 && (from==0 || next<from)) else { throw HallowSavedCatalogError.invalid }
            for message in messages {
                guard let messageID=Self.integer(message["id"]),seen.insert(messageID).inserted else { throw HallowSavedCatalogError.invalid }
                // Telegram full-text hits also include payload captions and
                // document names (for example hallow-save-v1.json). They are
                // not malformed catalog records. Validate only our exact tag;
                // malformed records bearing that tag must still be rejected.
                let caption=((message["content"] as? [String:Any])?["caption"] as? [String:Any])?["text"] as? String ?? ""
                if let saveGame {
                    guard caption.hasPrefix("HALLOW-SAVES ") else {continue}
                    let tokens=caption.split(separator:" ")
                    if tokens.count>=3,tokens[2] != Substring(saveGame.prefix(16)) {continue}
                } else {guard caption.hasPrefix("HALLOW-CATALOG ") else {continue}}
                guard let doc=Self.document(message,owner:owner) else { rejected+=1;continue }
                if bytesRead+doc.size>16_777_216 {try await identity(owner);return try snapshot(values,owner:owner,rejected:rejected,truncated:true)}
                bytesRead+=doc.size
                do {
                    let data=try await bytes(file:doc.id,size:doc.size);let commit=try HallowCatalogCommit(data:data,owner:owner)
                    guard doc.caption==commit.caption else { throw HallowSavedCatalogError.invalid }
                    if let saveGame {
                        guard commit.isSaveSnapshot,commit.saveGamePrefix==String(saveGame.prefix(16)) else {throw HallowSavedCatalogError.invalid}
                    }
                    if let reference=commit.integrity {
                        if bytesRead+reference.bytes>16_777_216 {return try snapshot(values,owner:owner,rejected:rejected,truncated:true)}
                        bytesRead+=reference.bytes;_ = try await loadIntegrity(commit)
                    }
                    if sourcesRead+commit.inventory.entries.count>4096 {try await identity(owner);return try snapshot(values,owner:owner,rejected:rejected,truncated:true)}
                    sourcesRead+=commit.inventory.entries.count
                    try await verifySources(commit.inventory,owner:owner);values.append(commit)
                } catch is CancellationError {throw CancellationError()}
                catch HallowSavedCatalogError.wrongAccount {throw HallowSavedCatalogError.wrongAccount}
                catch {rejected+=1}
            }
            if next==0 {truncated=false;break};from=next
        }
        try await identity(owner);return try snapshot(values,owner:owner,rejected:rejected,truncated:truncated)
    }
    private func snapshot(_ values:[HallowCatalogCommit],owner:Int64,rejected:Int,truncated:Bool) throws -> HallowCatalogSnapshot {
        try check();let selected=try HallowCatalogCommit.select(values)
        return HallowCatalogSnapshot(commits:selected.commits,rejected:rejected,conflicts:selected.conflicts,truncated:truncated)
    }
    func publish(_ commit:HallowCatalogCommit,timeout:TimeInterval=60,pollNanoseconds:UInt64=500_000_000) async throws -> Int64 {
        if commit.integrity != nil {_ = try await loadIntegrity(commit)}
        try await savedChat(commit.owner);try await verifySources(commit.inventory,owner:commit.owner)
        return try await publishMetadata(owner:commit.owner,data:commit.data,filename:commit.documentFilename,
            caption:commit.caption,query:commit.discoveryQuery,timeout:timeout,pollNanoseconds:pollNanoseconds)
    }
    private func publishMetadata(owner:Int64,data:Data,filename:String,caption:String,query:String,
                                 timeout:TimeInterval,pollNanoseconds:UInt64) async throws -> Int64 {
        guard timeout>0,timeout<=120,pollNanoseconds>0 else { throw HallowSavedCatalogError.invalid }
        try await savedChat(owner)
        let folder=stagingRoot.appendingPathComponent("metadata-"+HallowGameIntegrity.hash(data),isDirectory:true)
        let file=folder.appendingPathComponent(filename)
        func cleanStage() {
            var s=stat()
            guard lstat(folder.path,&s)==0,s.st_mode&S_IFMT==S_IFDIR,s.st_uid==geteuid() else {return}
            let fd=open(file.path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)
            guard fd>=0 else {return};defer {close(fd)}
            guard fstat(fd,&s)==0,s.st_mode&S_IFMT==S_IFREG,s.st_nlink==1,s.st_size==Int64(data.count) else {return}
            var found=Data(count:data.count)
            let got=found.withUnsafeMutableBytes {pread(fd,$0.baseAddress,$0.count,0)}
            guard got==found.count,found==data else {return}
            unlink(file.path);rmdir(folder.path)
        }
        func acknowledged(_ page:[String:Any]) async throws -> Int64? {
            guard let messages=page["messages"] as? [[String:Any]],messages.count<=20 else { throw HallowSavedCatalogError.invalid }
            for message in messages {
                if let doc=Self.document(message,owner:owner,caption:caption) {
                    guard doc.size==data.count else { throw HallowSavedCatalogError.conflict }
                    let returned=try await bytes(file:doc.id,size:doc.size)
                    guard returned==data else { throw HallowSavedCatalogError.conflict }
                    return Self.integer(message["id"])
                }
            }
            return nil
        }
        let previous=try await search(owner:owner,query:query)
        if let id=try await acknowledged(previous) {try await identity(owner);cleanStage();return id}
        let pending=(previous["messages"] as? [[String:Any]] ?? []).contains {
            (($0["content"] as? [String:Any])?["caption"] as? [String:Any])?["text"] as? String==caption &&
            ($0["sending_state"] as? [String:Any])?["@type"] as? String=="messageSendingStatePending"
        }
        try FileManager.default.createDirectory(at:stagingRoot,withIntermediateDirectories:true)
        var s=stat()
        if lstat(folder.path,&s) != 0 {
            guard errno==ENOENT else {throw HallowSavedCatalogError.invalid}
            try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])
            guard lstat(folder.path,&s)==0 else {throw HallowSavedCatalogError.invalid}
        }
        guard s.st_mode&S_IFMT==S_IFDIR,s.st_uid==geteuid() else {throw HallowSavedCatalogError.invalid}
        var confirmed=false,submitted=pending
        defer {if confirmed || !submitted {cleanStage()}}
        if lstat(file.path,&s)==0 {
            let fd=open(file.path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)
            guard fd>=0 else {throw HallowSavedCatalogError.invalid};defer {close(fd)}
            guard fstat(fd,&s)==0,s.st_mode&S_IFMT==S_IFREG,s.st_nlink==1,s.st_size==Int64(data.count) else {throw HallowSavedCatalogError.conflict}
            var found=Data(count:data.count)
            let got=found.withUnsafeMutableBytes {pread(fd,$0.baseAddress,$0.count,0)}
            guard got==found.count,found==data else {throw HallowSavedCatalogError.conflict}
        } else {
            guard errno==ENOENT else {throw HallowSavedCatalogError.invalid}
            try data.write(to:file,options:.atomic)
        }
        try await identity(owner)
        if !pending {submitted=true;_=try await request(["@type":"sendMessage","chat_id":owner,
            "options":["@type":"messageSendOptions","disable_notification":true,"allow_paid_broadcast":false,"paid_message_star_count":0],
            "input_message_content":["@type":"inputMessageDocument","document":["@type":"inputDocument",
                "document":["@type":"inputFileLocal","path":file.path],"disable_content_type_detection":true],
                "caption":["@type":"formattedText","text":caption]]])}
        let deadline=ProcessInfo.processInfo.systemUptime+timeout
        while ProcessInfo.processInfo.systemUptime<deadline {
            if let id=try await acknowledged(try await search(owner:owner,query:query)) {try await identity(owner);confirmed=true;return id}
            try await Task.sleep(nanoseconds:pollNanoseconds)
        }
        throw HallowSavedCatalogError.incomplete
    }
}
