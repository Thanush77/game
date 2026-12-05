// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit
import Darwin

enum HallowSaveError:Error {case invalid, changed, pending, conflict, incompleteHistory, noSaves}

/// The cloud head from which this runtime session actually started. A nil
/// parent explicitly means a new game, rather than "use whatever is newest".
struct HallowSaveSessionBase {
    let parent:String?
}

/// Paths are relative to the compatibility runtime's user home, never to the
/// phone's system home. Unknown games need an explicit profile before scanning.
struct HallowSaveProfile:Equatable,Sendable {
    let id:String,roots:[String]
    static let gtaV=Self(id:"gtav-single-player-v1",roots:["Documents/Rockstar Games/GTA V/Profiles"])
    static let libreQuake=Self(id:"librequake-native-v1",roots:["id1"])
    func includes(_ path:String)->Bool {
        guard HallowCatalogInventory.safePath(path),roots.contains(where:{path.hasPrefix($0+"/")}) else {return false}
        if id==Self.gtaV.id {
            let name=(path as NSString).lastPathComponent
            return name.hasPrefix("SGTA5") || ["pc_settings.bin","cfg.dat"].contains(name)
        }
        if id==Self.libreQuake.id {
            let name=(path as NSString).lastPathComponent.lowercased()
            return name.hasSuffix(".sav") || name=="config.cfg"
        }
        return true
    }
    func validate() throws {
        guard id.range(of:"^[a-z0-9][a-z0-9-]{0,63}$",options:.regularExpression) != nil,
              !roots.isEmpty,roots.count<=16,Set(roots.map{$0.lowercased()}).count==roots.count,
              roots.allSatisfy(HallowCatalogInventory.safePath) else {throw HallowSaveError.invalid}
        for a in roots {for b in roots where a != b {
            guard !a.lowercased().hasPrefix(b.lowercased()+"/") else {throw HallowSaveError.invalid}
        }}
    }
}

struct HallowSaveVersion:Codable,Equatable,Sendable {
    static let filename="hallow-save-v1.json",maximumBytes=262_144
    struct File:Codable,Equatable,Sendable {let path:String,size:Int64,sha256:String}
    let schema:String,owner:Int64,game:String,id:String,profile:String,parent:String?
    let files:[File]
    var folderName:String {"Save-"+String(game.prefix(16))}
    func validate() throws {
        guard schema=="hallow.save-version/1",owner>0,HallowGameIntegrity.digest(game),
              id.range(of:"^[0-9a-f]{32}$",options:.regularExpression) != nil,
              profile.range(of:"^[a-z0-9][a-z0-9-]{0,63}$",options:.regularExpression) != nil,
              parent.map(HallowGameIntegrity.digest) ?? true,!files.isEmpty,files.count<=512 else {throw HallowSaveError.invalid}
        var paths=Set<String>(),total:Int64=0
        for file in files {
            guard HallowCatalogInventory.safePath(file.path),paths.insert(file.path.lowercased()).inserted,
                  file.size>=0,file.size<=64*1_048_576,HallowGameIntegrity.digest(file.sha256) else {throw HallowSaveError.invalid}
            total+=file.size;guard total<=512*1_048_576 else {throw HallowSaveError.invalid}
        }
        guard files.map(\.path)==files.map(\.path).sorted() else {throw HallowSaveError.invalid}
        for path in paths {for other in paths where path != other {
            guard !path.hasPrefix(other+"/") else {throw HallowSaveError.invalid}
        }}
    }
    func data() throws -> Data {
        try validate();let encoder=JSONEncoder();encoder.outputFormatting=[.sortedKeys]
        let result=try encoder.encode(self)
        guard result.count<=Self.maximumBytes else {throw HallowSaveError.invalid};return result
    }
    static func read(_ data:Data) throws -> Self {
        guard data.count<=maximumBytes else {throw HallowSaveError.invalid}
        let value=try JSONDecoder().decode(Self.self,from:data)
        guard try value.data()==data else {throw HallowSaveError.invalid};return value
    }
    func matches(_ plan:HallowGameIntegrity,profile expected:HallowSaveProfile) throws {
        try validate();try expected.validate()
        guard owner==plan.owner,self.profile==expected.id,files.allSatisfy({expected.includes($0.path)}),
              plan.game.hasPrefix(folderName+"-"),plan.files.count==files.count+1 else {throw HallowSaveError.invalid}
        for (index,file) in files.enumerated() {
            guard let stored=plan.files.first(where:{$0.path=="payload/\(index).bin"}),
                  stored.size==file.size,stored.sha256==file.sha256 else {throw HallowSaveError.invalid}
        }
        guard plan.files.contains(where:{$0.path==Self.filename}) else {throw HallowSaveError.invalid}
    }
}

struct HallowSaveRecord {
    let version:HallowSaveVersion,commit:HallowCatalogCommit
    /// Append-only parents expose two devices saving from the same older state.
    /// Neither timestamps nor last-write-wins may silently discard one branch.
    static func head(_ records:[Self]) throws -> Self? {
        guard !records.isEmpty else {return nil}
        guard Set(records.map{$0.version.owner}).count==1,Set(records.map{$0.version.game}).count==1,
              Set(records.map{$0.version.profile}).count==1 else {throw HallowSaveError.invalid}
        var byDigest=[String:Self](),ids=[String:String]()
        for record in records {
            try record.version.validate()
            guard record.commit.owner==record.version.owner,
                  ids[record.version.id].map({$0==record.commit.digest}) ?? true else {throw HallowSaveError.conflict}
            ids[record.version.id]=record.commit.digest;byDigest[record.commit.digest]=record
        }
        for record in byDigest.values {
            var visited=Set<String>(),current:String?=record.commit.digest
            while let digest=current {
                guard visited.insert(digest).inserted else {throw HallowSaveError.conflict}
                guard let found=byDigest[digest] else {throw HallowSaveError.incompleteHistory}
                current=found.version.parent
            }
        }
        let parents=Set(records.compactMap{$0.version.parent})
        let heads=byDigest.values.filter{!parents.contains($0.commit.digest)}
        guard heads.count==1 else {throw HallowSaveError.conflict};return heads[0]
    }
}

/// Bounded file work. Source save files are never moved, removed or overwritten.
enum HallowSaveFiles {
    private struct Fingerprint:Equatable {
        let device:Int32,inode:UInt64,size:Int64,seconds:Int64,nanos:Int64
        init(_ value:stat) {device=value.st_dev;inode=value.st_ino;size=value.st_size;seconds=Int64(value.st_mtimespec.tv_sec);nanos=Int64(value.st_mtimespec.tv_nsec)}
    }
    static func directory(_ url:URL) throws {
        var s=stat()
        guard lstat(url.path,&s)==0,s.st_mode&S_IFMT==S_IFDIR,
              url.standardizedFileURL.path==url.resolvingSymlinksInPath().standardizedFileURL.path else {throw HallowSaveError.invalid}
    }
    private static func scan(_ home:URL,_ profile:HallowSaveProfile) throws -> [String:Fingerprint] {
        try profile.validate();try directory(home)
        let fm=FileManager.default;var result=[String:Fingerprint](),total:Int64=0
        for root in profile.roots {
            let folder=home.appendingPathComponent(root)
            var s=stat()
            if lstat(folder.path,&s) != 0 {guard errno==ENOENT else {throw HallowSaveError.invalid};continue}
            try directory(folder)
            var scanError:Error?
            guard let enumerator=fm.enumerator(at:folder,includingPropertiesForKeys:nil,options:[],errorHandler:{_,error in scanError=error;return false}) else {throw HallowSaveError.invalid}
            var seen=0
            for case let file as URL in enumerator {
                try Task.checkCancellation();seen+=1
                guard seen<=10_000,file.pathComponents.count-folder.pathComponents.count<=24 else {throw HallowSaveError.invalid}
                var value=stat();guard lstat(file.path,&value)==0 else {throw HallowSaveError.changed}
                let kind=value.st_mode&S_IFMT
                guard kind==S_IFDIR || kind==S_IFREG else {throw HallowSaveError.invalid}
                // Foundation's enumerator may return /private/var while the
                // supplied home is /var (and conversely). Normalize both before
                // taking a relative path; never slice mismatching prefixes.
                let normalized=file.resolvingSymlinksInPath().standardizedFileURL.path
                let prefix=home.resolvingSymlinksInPath().standardizedFileURL.path+"/"
                guard normalized.hasPrefix(prefix) else {throw HallowSaveError.invalid}
                let relative=String(normalized.dropFirst(prefix.count))
                guard HallowCatalogInventory.safePath(relative) else {throw HallowSaveError.invalid}
                if kind==S_IFREG,profile.includes(relative) {
                    guard value.st_nlink==1,value.st_size>=0,value.st_size<=64*1_048_576,result.count<512,
                          !result.keys.contains(where:{$0.lowercased()==relative.lowercased()}) else {throw HallowSaveError.invalid}
                    total+=value.st_size;guard total<=512*1_048_576 else {throw HallowSaveError.invalid}
                    result[relative]=Fingerprint(value)
                }
            }
            if let scanError {throw scanError}
        }
        return result
    }
    private static func copy(_ source:URL,_ target:URL?,expected:Int64) throws -> String {
        guard source.standardizedFileURL.path==source.resolvingSymlinksInPath().standardizedFileURL.path else {throw HallowSaveError.invalid}
        let input=open(source.path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)
        guard input>=0 else {throw HallowSaveError.invalid};defer {close(input)}
        var before=stat();guard fstat(input,&before)==0,before.st_mode&S_IFMT==S_IFREG,before.st_nlink==1,before.st_size==expected else {throw HallowSaveError.changed}
        var output:Int32 = -1
        if let target {
            output=open(target.path,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0o600)
            guard output>=0 else {throw HallowSaveError.invalid}
        }
        defer {if output>=0 {close(output)}}
        var hash=SHA256(),position:Int64=0,buffer=[UInt8](repeating:0,count:65_536)
        while position<expected {
            try Task.checkCancellation()
            let count=pread(input,&buffer,Int(min(65_536,expected-position)),off_t(position))
            if count<0 && errno==EINTR {continue};guard count>0 else {throw HallowSaveError.changed}
            hash.update(data:Data(buffer.prefix(count)));var written=0
            while output>=0 && written<count {
                let n=buffer.withUnsafeBytes {Darwin.write(output,$0.baseAddress!+written,count-written)}
                if n<0 && errno==EINTR {continue};guard n>0 else {throw HallowSaveError.invalid};written+=n
            }
            position+=Int64(count)
        }
        var after=stat();guard (output<0 || fsync(output)==0),fstat(input,&after)==0,Fingerprint(before)==Fingerprint(after) else {throw HallowSaveError.changed}
        return hash.finalize().map{String(format:"%02x",$0)}.joined()
    }
    /// Compare all profiled save files without changing the live home. Used
    /// only while the game writer is stopped; unknown/changed paths stay errors.
    static func matches(home:URL,profile:HallowSaveProfile,files:[HallowSaveVersion.File]) throws -> Bool {
        let original=try scan(home,profile)
        guard Set(original.keys)==Set(files.map(\.path)),original.count==files.count else {return false}
        var equal=true
        for file in files {
            guard original[file.path]?.size==file.size else {return false}
            let digest=try copy(home.appendingPathComponent(file.path),nil,expected:file.size)
            if digest != file.sha256 {equal=false}
        }
        guard try scan(home,profile)==original else {throw HallowSaveError.changed}
        return equal
    }
    static func capture(home:URL,profile:HallowSaveProfile,owner:Int64,game:String,parent:String?,into folder:URL) throws -> HallowSaveVersion {
        guard owner>0,HallowGameIntegrity.digest(game),parent.map(HallowGameIntegrity.digest) ?? true else {throw HallowSaveError.invalid}
        let home=home.resolvingSymlinksInPath().standardizedFileURL
        let original=try scan(home,profile);guard !original.isEmpty else {throw HallowSaveError.noSaves}
        let fm=FileManager.default
        guard !fm.fileExists(atPath:folder.path) else {throw HallowSaveError.invalid}
        try fm.createDirectory(at:folder,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])
        var complete=false;defer {if !complete {try? fm.removeItem(at:folder)}}
        let payload=folder.appendingPathComponent("payload");try fm.createDirectory(at:payload,withIntermediateDirectories:false)
        var files=[HallowSaveVersion.File]()
        for (index,path) in original.keys.sorted().enumerated() {
            let size=original[path]!.size
            let hash=try copy(home.appendingPathComponent(path),payload.appendingPathComponent("\(index).bin"),expected:size)
            files.append(.init(path:path,size:size,sha256:hash))
        }
        guard try scan(home,profile)==original else {throw HallowSaveError.changed}
        let version=HallowSaveVersion(schema:"hallow.save-version/1",owner:owner,game:game,id:UUID().uuidString.replacingOccurrences(of:"-",with:"").lowercased(),profile:profile.id,parent:parent,files:files)
        try version.data().write(to:folder.appendingPathComponent(HallowSaveVersion.filename),options:.atomic)
        complete=true;return version
    }
    static func materialize(version:HallowSaveVersion,plan:HallowGameIntegrity,verifiedFiles:URL,into home:URL) throws {
        let fm=FileManager.default
        guard !fm.fileExists(atPath:home.path) else {throw HallowSaveError.conflict}
        try fm.createDirectory(at:home,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])
        var complete=false;defer {if !complete {try? fm.removeItem(at:home)}}
        for (index,file) in version.files.enumerated() {
            guard let saved=plan.files.first(where:{$0.path=="payload/\(index).bin"}) else {throw HallowSaveError.invalid}
            let target=home.appendingPathComponent(file.path)
            try fm.createDirectory(at:target.deletingLastPathComponent(),withIntermediateDirectories:true)
            guard try copy(verifiedFiles.appendingPathComponent("\(saved.index).bin"),target,expected:file.size)==file.sha256 else {throw HallowSaveError.changed}
        }
        complete=true
    }
}

/// Native TDLib only. Immutable, acknowledged versions stay in Saved Messages.
/// Restoring produces a new home; existing local progress is never overwritten.
/// Runtime session hooks select/install that home in the integration milestone.
@MainActor final class HallowNativeSaveSync {
    struct Resume {
        let home:URL,parent:String?,restored:Bool
    }
    private let td:HaloCloudTelegramRequesting,root:URL,cache:URL,generation:()->UInt64,current:() throws -> Void
    private let partBytes:Int64,acknowledgementSeconds:Double,pollNanoseconds:UInt64
    init(td:HaloCloudTelegramRequesting,root:URL,cache:URL,generation:@escaping ()->UInt64,current:@escaping () throws -> Void,
         partBytes:Int64=128*1_048_576,acknowledgementSeconds:Double=900,pollNanoseconds:UInt64=1_000_000_000) {
        self.td=td;self.root=root.resolvingSymlinksInPath().standardizedFileURL;self.cache=cache;self.generation=generation;self.current=current
        self.partBytes=partBytes;self.acknowledgementSeconds=acknowledgementSeconds;self.pollNanoseconds=pollNanoseconds
    }
    private func client(_ epoch:UInt64)->HallowSavedCatalogClient {
        HallowSavedCatalogClient(td:{request in try self.check(epoch);let value=try await self.td.send(request);try self.check(epoch);return value},
            requireCurrent:{try self.check(epoch)},filesRoot:cache)
    }
    private func check(_ epoch:UInt64) throws {try Task.checkCancellation();try current();guard generation()==epoch else {throw HallowSavedCatalogError.wrongAccount}}
    func versions(game:String,owner:Int64,profile:HallowSaveProfile) async throws -> [HallowSaveRecord] {
        guard HallowGameIntegrity.digest(game),owner>0 else {throw HallowSaveError.invalid};try profile.validate()
        let epoch=generation();let reader=client(epoch);try check(epoch)
        // Query the save namespace for this game, not every game catalog. An
        // unreadable legacy upload must not veto an unrelated save history.
        let history=try await reader.discover(owner:owner,saveGame:game)
        guard !history.truncated,history.conflicts==0,history.rejected==0 else {throw HallowSaveError.incompleteHistory}
        var result=[HallowSaveRecord]()
        for commit in history.commits where commit.inventory.value.game.hasPrefix("Save-"+String(game.prefix(16))+"-") {
            let bytes=try await reader.verifiedSmallFile(commit,path:HallowSaveVersion.filename)
            let version=try HallowSaveVersion.read(bytes)
            guard version.game==game,version.owner==owner else {throw HallowSaveError.invalid}
            let plan=try await reader.loadIntegrity(commit);try version.matches(plan,profile:profile)
            result.append(.init(version:version,commit:commit))
        }
        try check(epoch);return result
    }
    /// Resume pending saves before a writer starts. A clean older local copy
    /// may follow the unique cloud head into a NEW home. Divergent local bytes
    /// and pending versions are never discarded or silently rebased.
    func resume(home:URL,game:String,owner:Int64,profile:HallowSaveProfile,base:HallowSaveSessionBase,
                replacement:URL,sessionQuiescent:() -> Bool) async throws -> Resume {
        guard sessionQuiescent() else {throw HallowSaveError.changed}
        let epoch=generation(),records=try await versions(game:game,owner:owner,profile:profile)
        let head=try HallowSaveRecord.head(records);try check(epoch)
        let work=root.appendingPathComponent("\(owner)-\(game)")
        let pending=FileManager.default.fileExists(atPath:work.appendingPathComponent("Save-"+String(game.prefix(16))).path) ||
            FileManager.default.fileExists(atPath:work.appendingPathComponent("UploadState/upload.json").path)
        if base.parent==head?.commit.digest || pending {
            do {
                let done=try await backup(home:home,game:game,owner:owner,profile:profile,sessionQuiescent:sessionQuiescent,base:base)
                try check(epoch);return Resume(home:home,parent:done.commit.digest,restored:false)
            } catch HallowSaveError.noSaves {
                guard !pending else {throw HallowSaveError.invalid}
                if let head {
                    try await restore(head,profile:profile,into:replacement)
                    try check(epoch);guard sessionQuiescent() else {throw HallowSaveError.changed}
                    return Resume(home:replacement,parent:head.commit.digest,restored:true)
                }
                return Resume(home:home,parent:head?.commit.digest,restored:false)
            }
        }
        guard let head else {throw HallowSaveError.conflict}
        let baseline=records.first(where:{$0.commit.digest==base.parent})
        guard base.parent==nil || baseline != nil else {throw HallowSaveError.incompleteHistory}
        let comparison=Task.detached { () throws -> Bool in
            if try HallowSaveFiles.matches(home:home,profile:profile,files:head.version.files) {return true}
            guard try HallowSaveFiles.matches(home:home,profile:profile,files:baseline?.version.files ?? []) else {
                throw HallowSaveError.conflict
            }
            return false
        }
        let alreadyCurrent=try await withTaskCancellationHandler(operation:{try await comparison.value},onCancel:{comparison.cancel()})
        try check(epoch);guard sessionQuiescent() else {throw HallowSaveError.changed}
        if alreadyCurrent {return Resume(home:home,parent:head.commit.digest,restored:false)}
        try await restore(head,profile:profile,into:replacement)
        try check(epoch);guard sessionQuiescent() else {throw HallowSaveError.changed}
        return Resume(home:replacement,parent:head.commit.digest,restored:true)
    }
    /// A held runtime cannot switch its in-memory state to a newer cloud save.
    /// Check its actual parent even without a checkpoint file, and preserve all
    /// profile files (including configuration) before letting its writer resume.
    func prepareContinuation(home:URL,game:String,owner:Int64,profile:HallowSaveProfile,
                             base:HallowSaveSessionBase,sessionQuiescent:() -> Bool,
                             acknowledged:(HallowSaveSessionBase) throws -> Void) async throws -> HallowSaveSessionBase {
        let epoch=generation();try check(epoch)
        guard sessionQuiescent() else {throw HallowSaveError.changed}
        let record:HallowSaveRecord
        do {
            record=try await backup(home:home,game:game,owner:owner,profile:profile,
                sessionQuiescent:sessionQuiescent,base:base)
        } catch HallowSaveError.noSaves {
            // backup checks the cloud parent before capture can report no files.
            try check(epoch);guard sessionQuiescent() else {throw HallowSaveError.changed}
            return base
        }
        try check(epoch);guard sessionQuiescent() else {throw HallowSaveError.changed}
        let parent=HallowSaveSessionBase(parent:record.commit.digest)
        // A retained pending copy may precede the current paused home. Persist
        // its verified acknowledgement before a mismatch can reject this Play,
        // so the next attempt can safely append the newer local bytes to it.
        try acknowledged(parent)
        try check(epoch);guard sessionQuiescent() else {throw HallowSaveError.changed}
        let files=record.version.files
        let comparison=Task.detached {try HallowSaveFiles.matches(home:home,profile:profile,files:files)}
        let matches=try await withTaskCancellationHandler(operation:{try await comparison.value},onCancel:{comparison.cancel()})
        try check(epoch);guard sessionQuiescent() else {throw HallowSaveError.changed}
        guard matches else {throw HallowSaveError.changed}
        return parent
    }
    /// Caller must stop the game save writer before capture. The immutable copy
    /// and native upload state survive failed sends and a fresh object/process.
    func backup(home:URL,game:String,owner:Int64,profile:HallowSaveProfile,sessionQuiescent:() -> Bool,
                base:HallowSaveSessionBase?=nil) async throws -> HallowSaveRecord {
        guard sessionQuiescent() else {throw HallowSaveError.changed}
        guard base?.parent.map(HallowGameIntegrity.digest) ?? true else {throw HallowSaveError.invalid}
        let epoch=generation(),records=try await versions(game:game,owner:owner,profile:profile)
        let parent=try HallowSaveRecord.head(records);try check(epoch)
        let fm=FileManager.default,work=root.appendingPathComponent("\(owner)-\(game)")
        try fm.createDirectory(at:work,withIntermediateDirectories:true,attributes:[.posixPermissions:0o700]);try HallowSaveFiles.directory(work)
        let pack=work.appendingPathComponent("Save-"+String(game.prefix(16))),header=pack.appendingPathComponent(HallowSaveVersion.filename)
        let version:HallowSaveVersion
        if fm.fileExists(atPath:pack.path) {
            try HallowSaveFiles.directory(pack)
            var s=stat();guard lstat(header.path,&s)==0,s.st_mode&S_IFMT==S_IFREG,s.st_nlink==1,
                  s.st_size>0,s.st_size<=HallowSaveVersion.maximumBytes else {throw HallowSaveError.invalid}
            version=try HallowSaveVersion.read(Data(contentsOf:header))
            guard version.owner==owner,version.game==game,version.profile==profile.id else {throw HallowSaveError.invalid}
            if let base {
                // A prior attempt may already be the acknowledged head after
                // a crash. Recover that exact version; never attach stale
                // gameplay silently to a different device's newer state.
                guard version.parent==base.parent,
                      parent?.commit.digest==base.parent || parent?.version==version else {throw HallowSaveError.conflict}
            }
        } else {
            if let base {guard parent?.commit.digest==base.parent else {throw HallowSaveError.conflict}}
            let task=Task.detached {try HallowSaveFiles.capture(home:home,profile:profile,owner:owner,game:game,parent:parent?.commit.digest,into:pack)}
            version=try await withTaskCancellationHandler(operation:{try await task.value},onCancel:{task.cancel()})
        }
        try check(epoch);guard sessionQuiescent() else {throw HallowSaveError.changed}
        let uploadState=work.appendingPathComponent("UploadState")
        // If the process stopped after acknowledgement but before local cleanup,
        // recover that exact version rather than creating a duplicate catalog.
        if let done=records.first(where:{$0.version.id==version.id}),!fm.fileExists(atPath:uploadState.appendingPathComponent("upload.json").path) {
            guard done.version==version else {throw HallowSaveError.conflict}
            try fm.removeItem(at:pack);return done
        }
        if let parent,parent.version.files==version.files,version.parent==parent.commit.digest {
            try fm.removeItem(at:pack);return parent
        }
        let uploader=HallowNativeUpload(td:td,root:uploadState,catalogFilesRoot:cache,generation:generation,
            partBytes:partBytes,acknowledgementSeconds:acknowledgementSeconds,pollNanoseconds:pollNanoseconds)
        var committed:HallowCatalogCommit?
        await uploader.upload(folder:pack) {value in
            try value.data.write(to:work.appendingPathComponent("last-acknowledged.json"),options:.atomic);committed=value
        }
        try check(epoch)
        guard let committed,!uploader.hasPending else {throw HallowSaveError.pending}
        let plan=try await client(epoch).loadIntegrity(committed);try version.matches(plan,profile:profile)
        try fm.removeItem(at:pack)
        return .init(version:version,commit:committed)
    }
    func restore(_ record:HallowSaveRecord,profile:HallowSaveProfile,into newHome:URL) async throws {
        let epoch=generation();let reader=client(epoch);try check(epoch)
        guard !FileManager.default.fileExists(atPath:newHome.path) else {throw HallowSaveError.conflict}
        let data=try await reader.verifiedSmallFile(record.commit,path:HallowSaveVersion.filename)
        guard try HallowSaveVersion.read(data)==record.version else {throw HallowSaveError.invalid}
        let plan=try await reader.loadIntegrity(record.commit);try record.version.matches(plan,profile:profile)
        let work=root.appendingPathComponent("Restore-"+record.commit.digest)
        _=try await reader.restoreVerified(record.commit,to:work);try check(epoch)
        let task=Task.detached {try HallowSaveFiles.materialize(version:record.version,plan:plan,verifiedFiles:work.appendingPathComponent("files"),into:newHome)}
        try await withTaskCancellationHandler(operation:{try await task.value},onCancel:{task.cancel()});try check(epoch)
    }
}
