// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import Combine
import CryptoKit
import Darwin

enum HallowNativeUploadError: Error {
    case invalidFolder, changedSource, wrongAccount, confirmationPending, remoteConflict, invalidJob, preparation
}

/// The streaming uploader never constructs the local PC runtime or a game install.
/// Its durable file contains only progress metadata. Source files are read-only;
/// one 128 MiB part is staged, with a 64 KiB copy buffer, until acknowledged.
@MainActor final class HallowNativeUpload: ObservableObject {
    struct Fingerprint: Codable, Equatable, Sendable {
        let device: Int64, inode: UInt64, size: Int64, seconds: Int64, nanos: Int64
        init(_ s: stat) {
            device=Int64(s.st_dev); inode=UInt64(s.st_ino); size=s.st_size
            seconds=Int64(s.st_mtimespec.tv_sec); nanos=Int64(s.st_mtimespec.tv_nsec)
        }
    }
    struct Part: Codable, Sendable { let offset: Int64, size: Int64; var message: Int64? }
    struct Source: Codable, Sendable { let path: String, fingerprint: Fingerprint; var parts: [Part] }
    struct Pending: Codable, Sendable { let file: Int, part: Int, sha256: String }
    struct Job: Codable, Sendable {
        let version: Int, id: String, owner: Int64, game: String, partBytes: Int64
        let rootDevice: Int64, rootInode: UInt64
        var files: [Source], pending: Pending?
        var integrity:HallowGameIntegrity?=nil
        var integrityReference:HallowGameIntegrity.Reference?=nil
        var inspections:[HallowGameInspection]?=nil
        var total: Int64 { files.reduce(0) { $0+$1.fingerprint.size } }
        var confirmed: Int64 { files.reduce(0) { $0+$1.parts.reduce(0) { $0+($1.message == nil ? 0:$1.size) } } }
    }
    @Published private(set) var running=false
    @Published private(set) var status="Choose a game folder to upload."
    @Published private(set) var confirmedBytes: Int64=0
    @Published private(set) var totalBytes: Int64=0
    @Published private(set) var currentFile=""
    @Published private(set) var hasPending=false
    private(set) var failureInfo=[String:Any]()
    private let td: HaloCloudTelegramRequesting, root: URL, catalogFilesRoot: URL
    private let preparation:HallowGamePreparationStore?
    private let generation: () -> UInt64
    private let partBytes: Int64, acknowledgementSeconds: Double, pollNanoseconds: UInt64
    private var pauseRequested=false
    private var metadata: URL { root.appendingPathComponent("upload.json") }
    init(td: HaloCloudTelegramRequesting, root: URL, catalogFilesRoot: URL,
         generation: @escaping () -> UInt64, partBytes: Int64=128*1_048_576,
         acknowledgementSeconds: Double=900, pollNanoseconds: UInt64=1_000_000_000,
         preparation:HallowGamePreparationStore?=nil) {
        self.td=td; self.root=root; self.catalogFilesRoot=catalogFilesRoot; self.generation=generation
        self.partBytes=partBytes; self.acknowledgementSeconds=acknowledgementSeconds; self.pollNanoseconds=pollNanoseconds
        self.preparation=preparation
        hasPending=FileManager.default.fileExists(atPath:metadata.path)
        if hasPending { status="Choose the same game folder to resume its upload." }
    }
    func pauseAfterPart() {pauseRequested=true;status="Pausing after the current part is confirmed…"}
    func accountChanged() {
        pauseRequested=true;currentFile="";confirmedBytes=0;totalBytes=0
        status="Upload paused. Connect its Telegram account to resume."
    }
    private func check(_ epoch: UInt64) throws {
        try Task.checkCancellation()
        guard generation()==epoch else {throw HallowNativeUploadError.wrongAccount}
    }
    private func request(_ body: [String: Any], _ epoch: UInt64) async throws -> [String: Any] {
        try check(epoch)
        do {let response=try await td.send(body);try check(epoch);return response}
        catch {
            let native=error as NSError
            failureInfo=["method":body["@type"] as? String ?? "unknown","type":String(reflecting:type(of:error)),
                         "domain":native.domain,"code":native.code]
            throw error
        }
    }
    nonisolated private static func integer(_ value: Any?) -> Int64? {
        guard let n=value as? NSNumber, CFGetTypeID(n) != CFBooleanGetTypeID(),
              n.doubleValue.isFinite,n.doubleValue.rounded()==n.doubleValue,
              n.doubleValue>=Double(Int64.min),n.doubleValue<Double(Int64.max) else {return nil}
        return n.int64Value
    }
    private func identity(_ owner: Int64, _ epoch: UInt64) async throws {
        guard Self.integer(try await request(["@type":"getMe"],epoch)["id"])==owner else {throw HallowNativeUploadError.wrongAccount}
    }
    private func privateRoot() throws {
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true,attributes:[.posixPermissions:0o700])
        var s=stat()
        guard lstat(root.path,&s)==0,s.st_mode&S_IFMT==S_IFDIR,s.st_uid==geteuid() else {throw HallowNativeUploadError.invalidJob}
    }
    private func save(_ job: Job) throws {
        try Self.validate(job);let data=try JSONEncoder().encode(job)
        guard data.count<=2_097_152 else {throw HallowNativeUploadError.invalidJob}
        try privateRoot();try data.write(to:metadata,options:.atomic)
        try FileManager.default.setAttributes([.posixPermissions:0o600],ofItemAtPath:metadata.path)
        hasPending=true;confirmedBytes=job.confirmed;totalBytes=job.total
    }
    private func load() throws -> Job? {
        var s=stat();guard lstat(metadata.path,&s)==0 else {
            if errno==ENOENT {return nil};throw HallowNativeUploadError.invalidJob
        }
        guard s.st_mode&S_IFMT==S_IFREG,s.st_nlink==1,s.st_size>0,s.st_size<=2_097_152 else {throw HallowNativeUploadError.invalidJob}
        let job=try JSONDecoder().decode(Job.self,from:Data(contentsOf:metadata));try Self.validate(job);return job
    }
    nonisolated private static func validate(_ job: Job) throws {
        guard job.version==1,job.owner>0,job.id.range(of:"^[0-9a-f]{32}$",options:.regularExpression) != nil,
              job.game.range(of:"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$",options:.regularExpression) != nil,
              job.partBytes>0,job.partBytes<=512*1_048_576,!job.files.isEmpty,job.files.count<=2048 else {throw HallowNativeUploadError.invalidJob}
        var paths=Set<String>(),ids=Set<Int64>(),parts=0,total:Int64=0
        var firstMissing: (Int,Int)?
        for (fi,file) in job.files.enumerated() {
            guard HallowCatalogInventory.safePath(file.path),paths.insert(file.path.lowercased()).inserted,
                  file.fingerprint.size>=0,file.fingerprint.size<=Int64.max-total else {throw HallowNativeUploadError.invalidJob}
            total+=file.fingerprint.size;var offset:Int64=0
            for (pi,part) in file.parts.enumerated() {
                guard part.offset==offset,part.size>0,offset<file.fingerprint.size,
                      part.size==min(job.partBytes,file.fingerprint.size-offset),parts<2048 else {throw HallowNativeUploadError.invalidJob}
                if let id=part.message {
                    guard firstMissing==nil,id>0,id<(1<<51),id%1_048_576==0,ids.insert(id).inserted else {throw HallowNativeUploadError.invalidJob}
                } else if firstMissing==nil {firstMissing=(fi,pi)}
                offset+=part.size;parts+=1
            }
            guard offset==file.fingerprint.size else {throw HallowNativeUploadError.invalidJob}
        }
        for path in paths {
            let pieces=path.split(separator:"/")
            if pieces.count>1 {
                for count in 1..<pieces.count where paths.contains(pieces.prefix(count).joined(separator:"/")) {
                    throw HallowNativeUploadError.invalidJob
                }
            }
        }
        if let pending=job.pending {
            guard job.files.indices.contains(pending.file),job.files[pending.file].parts.indices.contains(pending.part),
                  job.files[pending.file].parts[pending.part].message==nil,
                  firstMissing?.0==pending.file,firstMissing?.1==pending.part,
                  pending.sha256.range(of:"^[0-9a-f]{64}$",options:.regularExpression) != nil else {throw HallowNativeUploadError.invalidJob}
        }
        if let plan=job.integrity {
            try plan.validate()
            guard plan.owner==job.owner,plan.upload==job.id,plan.game==job.game,plan.files.count==job.files.count else {throw HallowNativeUploadError.invalidJob}
            for (index,pair) in zip(plan.files,job.files).enumerated() {
                let (expected,source)=pair
                guard expected.index==UInt32(index),expected.path==source.path,expected.size==source.fingerprint.size,
                      expected.parts.count==source.parts.count else {throw HallowNativeUploadError.invalidJob}
                for (a,b) in zip(expected.parts,source.parts) {
                    guard a.offset==b.offset,a.size==b.size else {throw HallowNativeUploadError.invalidJob}
                }
            }
        }
        if let reference=job.integrityReference {
            try reference.validate()
            guard let data=try job.integrity?.encoded(),reference.bytes==data.count,
                  reference.sha256==HallowGameIntegrity.hash(data) else {throw HallowNativeUploadError.invalidJob}
        }
        if let inspections=job.inspections {
            guard let plan=job.integrity,inspections.count==plan.files.count,
                  zip(inspections,plan.files).allSatisfy({$0.matches($1)}) else {throw HallowNativeUploadError.invalidJob}
        }
    }
    /// Check the final envelope capacity before sending any payload. Use the
    /// largest valid server-ID digit count so later acknowledgements cannot
    /// push an otherwise accepted index over the legacy catalog limit.
    nonisolated private static func catalogCapacity(_ job:Job) throws {
        var index:Int64=0
        let files=job.files.enumerated().map {fi,file -> HallowSavedUpload.File in
            let parts=file.parts.map {part -> HallowSavedUpload.Part in
                index+=1
                return .init(offset:part.offset,size:part.size,message:(1<<51)-index*1_048_576)
            }
            return .init(index:UInt32(fi),path:file.path,size:file.fingerprint.size,parts:parts)
        }
        do {
            let integrity=try job.integrity.map {plan -> HallowGameIntegrity.Reference in
                let data=try plan.encoded()
                return .init(message:(1<<51)-1_048_576,bytes:data.count,sha256:HallowGameIntegrity.hash(data))
            }
            _=try HallowCatalogCommit(inventory:JSONEncoder().encode(HallowSavedUpload(version:1,game:job.game,chat:job.owner,files:files)),
                owner:job.owner,uploadID:job.id,integrity:integrity)
        } catch {throw HallowNativeUploadError.invalidFolder}
    }
    private struct Folder: Sendable { let device: Int64, inode: UInt64, files: [Source] }
    nonisolated private static func openFolder(_ url: URL) throws -> Int32 {
        let fd=open(url.path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_DIRECTORY)
        guard fd>=0 else {throw HallowNativeUploadError.invalidFolder};return fd
    }
    nonisolated static func stagedPartName(file:Int,part:Int)->String {"part-\(file)-\(part).bin"}
    nonisolated private static func scan(_ folder: URL, partBytes: Int64) throws -> Folder {
        guard partBytes>0,partBytes<=512*1_048_576 else {throw HallowNativeUploadError.invalidJob}
        let fd=try openFolder(folder);defer {close(fd)}
        var rootStat=stat();guard fstat(fd,&rootStat)==0 else {throw HallowNativeUploadError.invalidFolder}
        var files=[Source](),parts=0
        func walk(_ parent: Int32, _ prefix: String, _ depth: Int) throws {
            guard depth<=32,let dir=fdopendir(dup(parent)) else {throw HallowNativeUploadError.invalidFolder}
            defer {closedir(dir)}
            while true {
                errno=0;guard let entry=readdir(dir) else {
                    guard errno==0 else {throw HallowNativeUploadError.invalidFolder};break
                }
                let capacity=MemoryLayout.size(ofValue:entry.pointee.d_name)
                let name=withUnsafePointer(to:&entry.pointee.d_name) {
                    $0.withMemoryRebound(to:CChar.self,capacity:capacity) {String(validatingUTF8:$0)}
                }
                guard let name else {throw HallowNativeUploadError.invalidFolder}
                if name=="." || name==".." {continue}
                try Task.checkCancellation()
                let path=prefix+name
                guard HallowCatalogInventory.safePath(path) else {throw HallowNativeUploadError.invalidFolder}
                var before=stat()
                guard fstatat(parent,name,&before,AT_SYMLINK_NOFOLLOW)==0 else {throw HallowNativeUploadError.changedSource}
                let kind=before.st_mode&S_IFMT
                guard kind==S_IFREG || kind==S_IFDIR else {throw HallowNativeUploadError.invalidFolder}
                let child=openat(parent,name,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK|(kind==S_IFDIR ? O_DIRECTORY:0))
                guard child>=0 else {throw HallowNativeUploadError.invalidFolder}
                do {
                    defer {close(child)}
                    var current=stat();guard fstat(child,&current)==0,Fingerprint(before)==Fingerprint(current) else {throw HallowNativeUploadError.changedSource}
                    if kind==S_IFDIR {try walk(child,path+"/",depth+1)}
                    else {
                        guard current.st_size>=0,files.count<2048 else {throw HallowNativeUploadError.invalidFolder}
                        var list=[Part](),offset:Int64=0
                        while offset<current.st_size {
                            guard parts<2048 else {throw HallowNativeUploadError.invalidFolder}
                            let size=min(partBytes,current.st_size-offset)
                            list.append(Part(offset:offset,size:size,message:nil));offset+=size;parts+=1
                        }
                        files.append(Source(path:path,fingerprint:Fingerprint(current),parts:list))
                    }
                }
            }
        }
        try walk(fd,"",0)
        guard !files.isEmpty else {throw HallowNativeUploadError.invalidFolder}
        return Folder(device:Int64(rootStat.st_dev),inode:UInt64(rootStat.st_ino),files:files.sorted {$0.path<$1.path})
    }
    nonisolated private static func sourceFD(folder: URL, job: Job, file: Source) throws -> Int32 {
        var fd=try openFolder(folder)
        do {
            var s=stat();guard fstat(fd,&s)==0,Int64(s.st_dev)==job.rootDevice,UInt64(s.st_ino)==job.rootInode else {throw HallowNativeUploadError.changedSource}
            let pieces=file.path.split(separator:"/").map(String.init)
            for (index,piece) in pieces.enumerated() {
                let next=openat(fd,piece,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK|(index<pieces.count-1 ? O_DIRECTORY:0))
                guard next>=0 else {throw HallowNativeUploadError.changedSource}
                close(fd);fd=next
            }
            guard fstat(fd,&s)==0,s.st_mode&S_IFMT==S_IFREG,Fingerprint(s)==file.fingerprint else {throw HallowNativeUploadError.changedSource}
            return fd
        } catch {close(fd);throw error}
    }
    nonisolated private static func stage(folder: URL, job: Job, file: Source, part: Part, to output: URL) throws -> String {
        let input=try sourceFD(folder:folder,job:job,file:file);defer {close(input)}
        if let pending=job.pending {
            let old=open(output.path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW)
            if old>=0 {
                defer {close(old)};var s=stat()
                guard fstat(old,&s)==0,s.st_mode&S_IFMT==S_IFREG,s.st_nlink==1,s.st_size==part.size else {throw HallowNativeUploadError.invalidJob}
                var hash=SHA256(),buffer=[UInt8](repeating:0,count:65_536),left=part.size
                while left>0 {
                    try Task.checkCancellation()
                    let n=read(old,&buffer,Int(min(left,Int64(buffer.count))))
                    if n<0 && errno==EINTR {continue};guard n>0 else {throw HallowNativeUploadError.invalidJob}
                    hash.update(data:Data(buffer.prefix(n)));left-=Int64(n)
                }
                let value=hash.finalize().map {String(format:"%02x",$0)}.joined()
                guard value==pending.sha256 else {throw HallowNativeUploadError.changedSource}
                return value
            }
            guard errno==ENOENT else {throw HallowNativeUploadError.invalidJob}
        } else {
            var orphan=stat()
            if lstat(output.path,&orphan)==0 {
                guard orphan.st_mode&S_IFMT==S_IFREG,orphan.st_nlink==1 else {throw HallowNativeUploadError.invalidJob}
                guard unlink(output.path)==0 else {throw HallowNativeUploadError.invalidJob}
            } else if errno != ENOENT {throw HallowNativeUploadError.invalidJob}
        }
        let out=open(output.path,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0o600)
        guard out>=0 else {throw HallowNativeUploadError.invalidJob};defer {close(out)}
        var complete=false;defer {if !complete {unlink(output.path)}}
        var digest=SHA256(),done:Int64=0,buffer=[UInt8](repeating:0,count:65_536)
        while done<part.size {
            try Task.checkCancellation()
            let count=pread(input,&buffer,Int(min(Int64(buffer.count),part.size-done)),off_t(part.offset+done))
            if count<0 && errno==EINTR {continue}
            guard count>0 else {throw HallowNativeUploadError.changedSource}
            digest.update(data:Data(buffer.prefix(count)));var written=0
            try buffer.withUnsafeBytes { bytes in
                while written<count {
                    let n=Darwin.write(out,bytes.baseAddress!+written,count-written)
                    if n<0 && errno==EINTR {continue};guard n>0 else {throw HallowNativeUploadError.invalidJob};written+=n
                }
            }
            done+=Int64(count)
        }
        var after=stat();guard fstat(input,&after)==0,Fingerprint(after)==file.fingerprint,fsync(out)==0 else {throw HallowNativeUploadError.changedSource}
        complete=true
        return digest.finalize().map {String(format:"%02x",$0)}.joined()
    }
    nonisolated private static func same(_ folder: Folder, _ job: Job) -> Bool {
        folder.device==job.rootDevice && folder.inode==job.rootInode && folder.files.count==job.files.count &&
        zip(folder.files,job.files).allSatisfy {$0.path==$1.path && $0.fingerprint==$1.fingerprint}
    }
    /// Bounded streaming preflight. Hashes are authoritative expectations for
    /// new uploads and are checked again while staging every payload part.
    private struct Intake:Sendable {let integrity:HallowGameIntegrity,inspections:[HallowGameInspection]}
    nonisolated private static func integrityPlan(folder:URL,job:Job) throws -> Intake {
        var files=[HallowGameIntegrity.File]()
        var inspections=[HallowGameInspection]()
        var requirementsReadBudget=2_097_152,requirementsMetadataBudget=524_288
        for (index,source) in job.files.enumerated() {
            let fd=try sourceFD(folder:folder,job:job,file:source)
            do {
                defer {close(fd)}
                var whole=SHA256(),parts=[HallowGameIntegrity.Part](),buffer=[UInt8](repeating:0,count:65_536),prefix=Data()
                for part in source.parts {
                    var digest=SHA256(),done:Int64=0
                    while done<part.size {
                        try Task.checkCancellation()
                        let count=pread(fd,&buffer,Int(min(Int64(buffer.count),part.size-done)),off_t(part.offset+done))
                        if count<0 && errno==EINTR {continue}
                        guard count>0 else {throw HallowNativeUploadError.changedSource}
                        let bytes=Data(buffer.prefix(count));digest.update(data:bytes);whole.update(data:bytes);done+=Int64(count)
                        if prefix.count<65_536 {prefix.append(bytes.prefix(65_536-prefix.count))}
                    }
                    parts.append(.init(offset:part.offset,size:part.size,sha256:digest.finalize().map {String(format:"%02x",$0)}.joined()))
                }
                let file=HallowGameIntegrity.File(index:UInt32(index),path:source.path,size:source.fingerprint.size,
                    sha256:whole.finalize().map {String(format:"%02x",$0)}.joined(),parts:parts)
                var inspection=HallowGameInspection.inspect(prefix,file:file)
                if ["windows-pe32","windows-pe64"].contains(inspection.format),requirementsReadBudget>=64,requirementsMetadataBudget>=1024 {
                    let requirements=try HallowPERequirements.capture(file:file,readBudget:requirementsReadBudget) {offset,count in
                        var data=[UInt8](repeating:0,count:count),done=0
                        while done<count {
                            try Task.checkCancellation()
                            let n=data.withUnsafeMutableBytes {buffer in
                                pread(fd,buffer.baseAddress!.advanced(by:done),count-done,off_t(offset+Int64(done)))
                            }
                            if n<0 && errno==EINTR {continue}
                            guard n>0 else {throw HallowNativeUploadError.changedSource};done+=n
                        }
                        return Data(data)
                    }
                    requirementsReadBudget-=requirements.bytesRead
                    let bytes=try requirements.encoded().count
                    if bytes<=requirementsMetadataBudget {inspection.requirements=requirements;requirementsMetadataBudget-=bytes}
                }
                // Deep inspection shares the validated source descriptor; a
                // source change anywhere in checksum/inspection rejects intake.
                var after=stat();guard fstat(fd,&after)==0,Fingerprint(after)==source.fingerprint else {throw HallowNativeUploadError.changedSource}
                files.append(file);inspections.append(inspection)
            }
        }
        var plan=HallowGameIntegrity(version:1,owner:job.owner,upload:job.id,game:job.game,files:files)
        plan.bakeRequest=try HallowBakeRequest.make(files:files,
            formats:Dictionary(uniqueKeysWithValues:inspections.map {($0.index,$0.format)}))
        _=try plan.encoded();return Intake(integrity:plan,inspections:inspections)
    }
    /// Upgrade an older resumable job with bounded headers, retaining its exact
    /// existing checksum index and all confirmed remote parts.
    nonisolated private static func inspectPrior(folder:URL,job:Job) throws -> [HallowGameInspection] {
        guard let plan=job.integrity else {throw HallowNativeUploadError.invalidJob}
        return try zip(job.files,plan.files).map {source,file in
            try Task.checkCancellation()
            let fd=try sourceFD(folder:folder,job:job,file:source);defer {close(fd)}
            let capacity=Int(min(source.fingerprint.size,65_536))
            var bytes=[UInt8](repeating:0,count:capacity),done=0
            while done<capacity {
                let count=bytes.withUnsafeMutableBytes {buffer in
                    pread(fd,buffer.baseAddress!.advanced(by:done),capacity-done,off_t(done))
                }
                if count<0 && errno==EINTR {continue}
                guard count>0 else {throw HallowNativeUploadError.changedSource};done+=count
            }
            var after=stat();guard fstat(fd,&after)==0,Fingerprint(after)==source.fingerprint else {throw HallowNativeUploadError.changedSource}
            return HallowGameInspection.inspect(Data(bytes),file:file)
        }
    }
    private struct Acknowledgement {var id:Int64?;var pending=false}
    private func find(owner: Int64, caption: String, size: Int64, epoch: UInt64) async throws -> Acknowledgement {
        let result=try await request(["@type":"searchChatMessages","chat_id":owner,"query":caption,
            "from_message_id":0,"offset":0,"limit":20,"filter":["@type":"searchMessagesFilterDocument"]],epoch)
        guard let messages=result["messages"] as? [[String:Any]],messages.count<=20 else {throw HallowNativeUploadError.remoteConflict}
        var found=Acknowledgement()
        for message in messages {
            guard let content=message["content"] as? [String:Any],
                  (content["caption"] as? [String:Any])?["text"] as? String==caption else {continue}
            guard Self.integer(message["chat_id"])==owner,message["is_outgoing"] as? Bool==true,message["forward_info"]==nil,
                  let sender=message["sender_id"] as? [String:Any],sender["@type"] as? String=="messageSenderUser",Self.integer(sender["user_id"])==owner,
                  content["@type"] as? String=="messageDocument",let doc=content["document"] as? [String:Any],
                  let file=doc["document"] as? [String:Any],Self.integer(file["size"])==size else {throw HallowNativeUploadError.remoteConflict}
            if let state=message["sending_state"] as? [String:Any] {
                guard state["@type"] as? String=="messageSendingStatePending" else {throw HallowNativeUploadError.confirmationPending}
                found.pending=true;continue
            }
            guard let id=Self.integer(message["id"]),id>0,id<(1<<51),id%1_048_576==0 else {throw HallowNativeUploadError.remoteConflict}
            found.id=min(found.id ?? id,id)
        }
        return found
    }
    private func sendPart(owner: Int64, caption: String, size: Int64, file: URL, epoch: UInt64) async throws -> Int64 {
        try await identity(owner,epoch)
        let existing=try await find(owner:owner,caption:caption,size:size,epoch:epoch)
        if let id=existing.id {return id}
        if !existing.pending {
            _=try await request(["@type":"sendMessage","chat_id":owner,
                "options":["@type":"messageSendOptions","disable_notification":true,"allow_paid_broadcast":false,"paid_message_star_count":0],
                "input_message_content":["@type":"inputMessageDocument","document":["@type":"inputDocument",
                    "document":["@type":"inputFileLocal","path":file.path],"disable_content_type_detection":true],
                    "caption":["@type":"formattedText","text":caption]]],epoch)
        }
        let deadline=ProcessInfo.processInfo.systemUptime+acknowledgementSeconds
        while ProcessInfo.processInfo.systemUptime<deadline {
            try await identity(owner,epoch)
            if let id=try await find(owner:owner,caption:caption,size:size,epoch:epoch).id {return id}
            try await Task.sleep(nanoseconds:pollNanoseconds)
        }
        throw HallowNativeUploadError.confirmationPending
    }
    func upload(folder: URL, onCommit: (HallowCatalogCommit) throws -> Void) async {
        guard !running else {return};running=true;pauseRequested=false;failureInfo=[:]
        defer {running=false}
        let scoped=folder.startAccessingSecurityScopedResource();defer {if scoped {folder.stopAccessingSecurityScopedResource()}}
        let epoch=generation()
        do {
            guard acknowledgementSeconds>0,acknowledgementSeconds<=900,pollNanoseconds>0 else {throw HallowNativeUploadError.invalidJob}
            let me=try await request(["@type":"getMe"],epoch)
            guard let owner=Self.integer(me["id"]),owner>0 else {throw HallowNativeUploadError.wrongAccount}
            try privateRoot();var prior=try load()
            guard prior==nil || prior?.owner==owner else {throw HallowNativeUploadError.wrongAccount}
            // A fresh native TDLib connection may know the user but not yet
            // have initialized its Saved Messages private chat.
            let chat=try await request(["@type":"createPrivateChat","user_id":owner,"force":false],epoch)
            guard Self.integer(chat["id"])==owner,let type=chat["type"] as? [String:Any],
                  type["@type"] as? String=="chatTypePrivate",Self.integer(type["user_id"])==owner else {throw HallowNativeUploadError.wrongAccount}
            status="Checking the selected folder…"
            let bytes=prior?.partBytes ?? partBytes
            let scanning=Task.detached {try Self.scan(folder,partBytes:bytes)}
            let selection=try await withTaskCancellationHandler(operation:{try await scanning.value},onCancel:{scanning.cancel()})
            try check(epoch)
            if let prior {guard Self.same(selection,prior) else {throw HallowNativeUploadError.changedSource}}
            else {
                let id=UUID().uuidString.replacingOccurrences(of:"-",with:"").lowercased()
                let title=folder.lastPathComponent.unicodeScalars.map {CharacterSet(charactersIn:"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-").contains($0) ? String($0):"-"}.joined()
                let slug=String(title.prefix(30)).trimmingCharacters(in:CharacterSet(charactersIn:".-_"))
                let game=(slug.isEmpty ? "Game":slug)+"-"+id
                prior=Job(version:1,id:id,owner:owner,game:game,partBytes:bytes,rootDevice:selection.device,rootInode:selection.inode,files:selection.files,pending:nil)
            }
            var job=prior!;try Self.validate(job);try Self.catalogCapacity(job);try save(job)
            if job.integrity==nil {
                status="Checking game files and preparing the JSNOW index…"
                let snapshot=job
                let hashing=Task.detached {try Self.integrityPlan(folder:folder,job:snapshot)}
                let intake=try await withTaskCancellationHandler(operation:{try await hashing.value},onCancel:{hashing.cancel()})
                job.integrity=intake.integrity;job.inspections=intake.inspections
                try check(epoch);try Self.catalogCapacity(job);try save(job)
            }
            if let preparation {
                if job.inspections==nil {
                    let snapshot=job
                    let inspection=Task.detached {try Self.inspectPrior(folder:folder,job:snapshot)}
                    job.inspections=try await withTaskCancellationHandler(operation:{try await inspection.value},onCancel:{inspection.cancel()})
                    try check(epoch);try save(job)
                }
                let confirmed=job.files.enumerated().flatMap {fi,file in
                    file.parts.enumerated().compactMap {pi,part -> HallowGamePreparationStore.AcknowledgedPart? in
                        part.message.map {.init(file:UInt32(fi),part:pi,message:$0)}
                    }
                }
                do {try preparation.begin(index:job.integrity!,files:job.inspections!,confirmed:confirmed)}
                catch {throw HallowNativeUploadError.preparation}
            }
            let catalog=HallowSavedCatalogClient(td:{[weak self] request in
                guard let self else {throw CancellationError()};return try await self.request(request,epoch)
            },requireCurrent:{[weak self] in guard let self else {throw CancellationError()};try self.check(epoch)},
                filesRoot:catalogFilesRoot,stagingRoot:root.appendingPathComponent("catalog"))
            if job.integrityReference==nil {
                status="Saving the game checksum index to Telegram…"
                job.integrityReference=try await catalog.publishIntegrity(job.integrity!,timeout:min(acknowledgementSeconds,120),pollNanoseconds:pollNanoseconds)
                try check(epoch);try save(job)
            }
            let staging=root.appendingPathComponent(job.id,isDirectory:true)
            var existing=stat()
            if lstat(staging.path,&existing)==0 {
                guard existing.st_mode&S_IFMT==S_IFDIR,existing.st_uid==geteuid() else {throw HallowNativeUploadError.invalidJob}
            } else {
                guard errno==ENOENT else {throw HallowNativeUploadError.invalidJob}
                try FileManager.default.createDirectory(at:staging,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])
            }
            // Migrate only the old uploader's known pending stage. Different
            // parts now have different local paths, so TDLib cannot reuse a
            // prior part's path-to-file identity for a new payload.
            let legacy=staging.appendingPathComponent("part.bin")
            var old=stat()
            if lstat(legacy.path,&old)==0 {
                guard old.st_mode&S_IFMT==S_IFREG,old.st_nlink==1 else {throw HallowNativeUploadError.invalidJob}
                if let pending=job.pending {
                    let target=staging.appendingPathComponent(Self.stagedPartName(file:pending.file,part:pending.part))
                    guard !FileManager.default.fileExists(atPath:target.path) else {throw HallowNativeUploadError.invalidJob}
                    try FileManager.default.moveItem(at:legacy,to:target)
                } else {try FileManager.default.removeItem(at:legacy)}
            }
            for fi in job.files.indices {
                for pi in job.files[fi].parts.indices {
                    try check(epoch)
                    if pauseRequested {status="Upload paused. Choose the same folder to resume.";return}
                    let partFile=staging.appendingPathComponent(Self.stagedPartName(file:fi,part:pi))
                    if job.files[fi].parts[pi].message != nil {
                        var left=stat()
                        if lstat(partFile.path,&left)==0 {
                            guard left.st_mode&S_IFMT==S_IFREG,left.st_nlink==1 else {throw HallowNativeUploadError.invalidJob}
                            try FileManager.default.removeItem(at:partFile)
                        }
                        continue
                    }
                    let snapshot=job,source=job.files[fi],part=source.parts[pi]
                    currentFile=source.path;status="Uploading to Telegram…"
                    let copying=Task.detached {try Self.stage(folder:folder,job:snapshot,file:source,part:part,to:partFile)}
                    let hash=try await withTaskCancellationHandler(operation:{try await copying.value},onCancel:{copying.cancel()})
                    try check(epoch)
                    guard hash==job.integrity!.files[fi].parts[pi].sha256 else {throw HallowNativeUploadError.changedSource}
                    if let pending=job.pending {
                        guard pending.file==fi,pending.part==pi,pending.sha256==hash else {throw HallowNativeUploadError.changedSource}
                    }
                    job.pending=Pending(file:fi,part:pi,sha256:hash);try save(job)
                    let caption="PC Games \(job.game) \(source.path) part \(pi+1) bytes \(part.offset)-\(part.offset+part.size)"
                    let id=try await sendPart(owner:owner,caption:caption,size:part.size,file:partFile,epoch:epoch)
                    try check(epoch);job.files[fi].parts[pi].message=id;job.pending=nil;try save(job)
                    do {try preparation?.confirmed(owner:owner,upload:job.id,file:UInt32(fi),part:pi,message:id)}
                    catch {throw HallowNativeUploadError.preparation}
                    try FileManager.default.removeItem(at:partFile)
                }
            }
            if pauseRequested {status="Upload paused. Choose the same folder to finish saving its icon.";return}
            status="Verifying the upload and saving its game icon…"
            let rescan=Task.detached {try Self.scan(folder,partBytes:bytes)}
            let final=try await withTaskCancellationHandler(operation:{try await rescan.value},onCancel:{rescan.cancel()})
            try check(epoch);guard Self.same(final,job) else {throw HallowNativeUploadError.changedSource}
            let files=try job.files.enumerated().map { index,file -> HallowSavedUpload.File in
                let parts=try file.parts.map {part -> HallowSavedUpload.Part in
                    guard let id=part.message else {throw HallowNativeUploadError.confirmationPending}
                    return .init(offset:part.offset,size:part.size,message:id)
                }
                return .init(index:UInt32(index),path:file.path,size:file.fingerprint.size,parts:parts)
            }
            let native=HallowSavedUpload(version:1,game:job.game,chat:owner,files:files)
            let commit=try HallowCatalogCommit(inventory:JSONEncoder().encode(native),owner:owner,uploadID:job.id,integrity:job.integrityReference)
            _=try await catalog.publish(commit,timeout:min(acknowledgementSeconds,120),pollNanoseconds:pollNanoseconds)
            try await identity(owner,epoch);try check(epoch)
            do {try preparation?.uploadCompleted(commit)}catch {throw HallowNativeUploadError.preparation}
            try onCommit(commit)
            try FileManager.default.removeItem(at:metadata)
            rmdir(staging.path)
            hasPending=false;currentFile=""
            status=preparation == nil ? "Upload complete. Saved in Telegram.":"Upload complete. JSNOW compatibility preparation is pending."
        } catch {
            if failureInfo.isEmpty {
                let native=error as NSError
                failureInfo=["phase":status,"type":String(reflecting:type(of:error)),"domain":native.domain,"code":native.code]
            }
            if error is CancellationError {status="Upload paused. Choose the same folder to resume."}
            else if let e=error as? HallowNativeUploadError {
                switch e {
                case .wrongAccount:status="Upload paused. Connect the Telegram account that started it."
                case .changedSource:status="The selected folder changed. Its originals and existing upload have been kept."
                case .invalidFolder:status="Choose a regular game folder with supported paths and at most 2,048 files and parts."
                case .confirmationPending:status="Telegram has not confirmed this part yet. Choose the same folder to retry."
                case .remoteConflict:status="The upload response could not be verified. Your originals have been kept."
                case .invalidJob:status="Upload progress could not be read or saved. Your originals have been kept."
                case .preparation:status="JSNOW could not save its preparation progress. Your upload and originals have been kept; choose the same folder to resume."
                }
            } else {status="Upload paused. Check the connection and choose the same folder to retry."}
        }
    }
    /// Only the new uploader's private progress/part are forgotten. Uploaded
    /// Telegram parts and the selected original folder are never deleted.
    func forgetPending() async throws {
        guard !running else {throw HallowNativeUploadError.invalidJob}
        running=true;defer {running=false}
        let epoch=generation()
        try privateRoot();guard let job=try load() else {return}
        try await identity(job.owner,epoch);try check(epoch)
        let staging=root.appendingPathComponent(job.id,isDirectory:true)
        var s=stat()
        if lstat(staging.path,&s)==0 {
            guard s.st_mode&S_IFMT==S_IFDIR,s.st_uid==geteuid() else {throw HallowNativeUploadError.invalidJob}
            var names=["part.bin"]
            for fi in job.files.indices {for pi in job.files[fi].parts.indices {names.append(Self.stagedPartName(file:fi,part:pi))}}
            for name in names {
                let file=staging.appendingPathComponent(name)
                if lstat(file.path,&s)==0 {
                    guard s.st_mode&S_IFMT==S_IFREG,s.st_nlink==1 else {throw HallowNativeUploadError.invalidJob}
                    try FileManager.default.removeItem(at:file)
                }
            }
            rmdir(staging.path)
        }
        try FileManager.default.removeItem(at:metadata)
        hasPending=false;confirmedBytes=0;totalBytes=0;currentFile="";status="Choose a game folder to upload."
    }
}
