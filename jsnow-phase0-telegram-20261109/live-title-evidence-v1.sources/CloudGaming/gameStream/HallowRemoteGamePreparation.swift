// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import Darwin

/// Inspect the actual stored executable, not an archived Mac copy. This is
/// source/requirements preparation only; original title semantics still need
/// a qualified adapter before Play can be enabled.
@MainActor enum HallowRemoteGamePreparation {
    enum Failure:Error {case noExecutable,ambiguousExecutable,unsupportedHeader,invalidReport}
    struct Report:Codable,Equatable,Sendable {
        let version:Int
        let source:HallowVerifiedGameSource.Receipt
        let inspection:HallowGameInspection
        func matches(_ commit:HallowCatalogCommit)->Bool {
            let binding=source.binding
            guard version==1,binding.version==1,binding.owner==commit.owner,
                  binding.upload==commit.id,binding.catalogSHA256==commit.digest,
                  binding.indexSHA256==commit.integrity?.sha256,
                  binding.game==commit.inventory.value.game,
                  let file=commit.inventory.value.files.first(where:{$0.index==binding.fileIndex}),
                  file.path==binding.path,file.size==binding.fileSize,
                  source.offset==0,source.length==file.size,source.verifiedBytes==file.size,
                  file.size>0,file.size<=HallowVerifiedGameSource.maximumFileBytes,
                  source.wholeFileSHA256Verified,
                  source.verifiedPartIndices==Array(file.parts.indices),
                  source.readCalls==file.parts.reduce(0,{$0+Int(($1.size+65_535)/65_536)}),
                  inspection.index==binding.fileIndex,inspection.path==binding.path,
                  inspection.size==binding.fileSize,inspection.sha256==binding.fileSHA256,
                  HallowGameIntegrity.digest(binding.fileSHA256),
                  inspection.format=="windows-pe32" || inspection.format=="windows-pe64",
                  let requirements=inspection.requirements,
                  requirements.matches(file:.init(index:binding.fileIndex,path:binding.path,
                    size:binding.fileSize,sha256:binding.fileSHA256,parts:[]),machine:inspection.machine)
            else {return false}
            return inspection.matches(.init(index:binding.fileIndex,path:binding.path,
                size:binding.fileSize,sha256:binding.fileSHA256,parts:[]))
        }
    }

    /// Pick only an unambiguous conventional main executable. Filenames select
    /// an inspection candidate; they never establish a supported title/build.
    static func candidate(_ files:[HallowGameIntegrity.File]) throws -> HallowGameIntegrity.File {
        let executables=files.filter {URL(fileURLWithPath:$0.path).pathExtension.lowercased()=="exe"}
        guard !executables.isEmpty else {throw Failure.noExecutable}
        let known=executables.filter {["gta5.exe","gtaiv.exe"].contains(URL(fileURLWithPath:$0.path).lastPathComponent.lowercased())}
        if known.count==1 {return known[0]}
        guard known.isEmpty else {throw Failure.ambiguousExecutable}
        if executables.count==1 {return executables[0]}
        throw Failure.ambiguousExecutable
    }

    static func inspect(commit:HallowCatalogCommit,client:HallowSavedCatalogClient) async throws -> Report {
        let index=try await client.loadIntegrity(commit)
        try Task.checkCancellation()
        let file=try candidate(index.files)
        let source=try await HallowVerifiedGameSource.open(commit:commit,client:client)
        let image=try await source.verifiedFile(file:file.index,expectedFileSHA256:file.sha256)
        let report=try await parse(image:image,file:file)
        try Task.checkCancellation()
        guard report.matches(commit) else {throw Failure.invalidReport}
        return report
    }

    /// This async nonisolated function parses on the generic executor. TDLib
    /// requests remain on their owning actor; the bounded synchronous parser
    /// does not block the library UI. Only the small report survives return.
    nonisolated static func parse(image:HallowVerifiedGameSource.VerifiedRange,
                                  file:HallowGameIntegrity.File) async throws -> Report {
        try Task.checkCancellation()
        guard image.receipt.wholeFileSHA256Verified,image.bytes.count==file.size else {throw Failure.invalidReport}
        var inspection=HallowGameInspection.inspect(image.bytes.prefix(65_536),file:file)
        guard inspection.format=="windows-pe32" || inspection.format=="windows-pe64" else {throw Failure.unsupportedHeader}
        inspection.requirements=try HallowPERequirements.capture(file:file,readBudget:HallowPERequirements.maximumReadBytes) {offset,count in
            try Task.checkCancellation()
            guard offset>=0,count>=0,offset<=image.bytes.count,Int64(count)<=Int64(image.bytes.count)-offset else {throw Failure.invalidReport}
            return image.bytes.subdata(in:Int(offset)..<(Int(offset)+count))
        }
        return Report(version:1,source:image.receipt,inspection:inspection)
    }
}

/// Small rebuildable inspection metadata only. Original bytes are never saved
/// here. Cached evidence means a prior verified read of this exact immutable
/// catalog/index; it is not a fresh network check or a runtime qualification.
@MainActor final class HallowRemoteGamePreparationCache {
    nonisolated static let maximumEntries=8,maximumTotalBytes=2_097_152
    private let root:URL
    init(root:URL) {self.root=root}
    private func path(_ commit:HallowCatalogCommit)->URL {
        root.appendingPathComponent("\(commit.owner)-\(commit.id)-\(commit.digest).json")
    }
    func load(_ commit:HallowCatalogCommit) throws -> HallowRemoteGamePreparation.Report? {
        var directory=stat()
        if lstat(root.path,&directory)==0 {
            guard directory.st_mode&S_IFMT==S_IFDIR,directory.st_uid==geteuid() else {throw HallowGamePreparationError.invalid}
        } else if errno != ENOENT {throw HallowGamePreparationError.unavailable}
        let url=path(commit),fd=open(url.path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)
        guard fd>=0 else {
            if errno==ENOENT {return nil};throw HallowGamePreparationError.unavailable
        }
        defer {close(fd)}
        var before=stat()
        guard fstat(fd,&before)==0,before.st_mode&S_IFMT==S_IFREG,before.st_nlink==1,
              before.st_uid==geteuid(),before.st_size>0,before.st_size<=262_144 else {throw HallowGamePreparationError.invalid}
        var data=Data(count:Int(before.st_size))
        try data.withUnsafeMutableBytes {buffer in
            var offset=0
            while offset<buffer.count {
                let n=pread(fd,buffer.baseAddress!+offset,buffer.count-offset,off_t(offset))
                if n<0 && errno==EINTR {continue}
                guard n>0 else {throw HallowGamePreparationError.unavailable};offset+=n
            }
        }
        var after=stat()
        guard fstat(fd,&after)==0,before.st_size==after.st_size,
              before.st_mtimespec.tv_sec==after.st_mtimespec.tv_sec,
              before.st_mtimespec.tv_nsec==after.st_mtimespec.tv_nsec else {throw HallowGamePreparationError.invalid}
        let report=try JSONDecoder().decode(HallowRemoteGamePreparation.Report.self,from:data)
        guard report.matches(commit) else {throw HallowGamePreparationError.conflict}
        return report
    }
    func save(_ report:HallowRemoteGamePreparation.Report,commit:HallowCatalogCommit) throws {
        guard report.matches(commit) else {throw HallowGamePreparationError.conflict}
        let encoder=JSONEncoder();encoder.outputFormatting=[.sortedKeys]
        let data=try encoder.encode(report)
        guard data.count<=262_144 else {throw HallowGamePreparationError.invalid}
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true,attributes:[.posixPermissions:0o700])
        var s=stat()
        guard lstat(root.path,&s)==0,s.st_mode&S_IFMT==S_IFDIR,s.st_uid==geteuid() else {throw HallowGamePreparationError.unavailable}
        let url=path(commit)
        try makeRoom(for:data.count,replacing:url)
        try data.write(to:url,options:.atomic)
        try FileManager.default.setAttributes([.posixPermissions:0o600],ofItemAtPath:url.path)
    }
    /// Evict only recognizable, rebuildable records from this dedicated cache.
    /// Other files are preserved and consume quota; a blocked quota is explicit.
    private func makeRoom(for bytes:Int,replacing target:URL) throws {
        let paths=try FileManager.default.contentsOfDirectory(at:root,includingPropertiesForKeys:nil)
        guard paths.count<=64 else {throw HallowGamePreparationError.unavailable}
        var total:Int64=0,count=0
        var candidates:[(URL,Darwin.stat)]=[]
        for url in paths {
            var info=stat()
            guard lstat(url.path,&info)==0,info.st_mode&S_IFMT==S_IFREG,info.st_nlink==1,
                  info.st_uid==geteuid(),info.st_size>=0 else {throw HallowGamePreparationError.unavailable}
            if url==target {continue}
            guard info.st_size<=Int64.max-total else {throw HallowGamePreparationError.invalid}
            total+=info.st_size;count+=1
            if ownedRecord(url,size:info.st_size) {candidates.append((url,info))}
        }
        candidates.sort {
            let a=$0.1.st_mtimespec,b=$1.1.st_mtimespec
            if a.tv_sec != b.tv_sec {return a.tv_sec<b.tv_sec}
            if a.tv_nsec != b.tv_nsec {return a.tv_nsec<b.tv_nsec}
            return $0.0.lastPathComponent<$1.0.lastPathComponent
        }
        var next=0
        while count+1>Self.maximumEntries || total>Int64(Self.maximumTotalBytes-bytes) {
            guard next<candidates.count else {throw HallowGamePreparationError.unavailable}
            let (url,old)=candidates[next];next+=1
            var current=stat()
            guard lstat(url.path,&current)==0,current.st_dev==old.st_dev,current.st_ino==old.st_ino,
                  current.st_nlink==1,current.st_size==old.st_size,
                  current.st_mtimespec.tv_sec==old.st_mtimespec.tv_sec,
                  current.st_mtimespec.tv_nsec==old.st_mtimespec.tv_nsec,unlink(url.path)==0
            else {throw HallowGamePreparationError.unavailable}
            count-=1;total-=old.st_size
        }
    }
    private func ownedRecord(_ url:URL,size:Int64)->Bool {
        guard size>0,size<=262_144 else {return false}
        let fd=open(url.path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)
        guard fd>=0 else {return false}
        let handle=FileHandle(fileDescriptor:fd,closeOnDealloc:true)
        var s=stat()
        guard fstat(fd,&s)==0,s.st_mode&S_IFMT==S_IFREG,s.st_nlink==1,s.st_uid==geteuid(),s.st_size==size,
              let data=try? handle.read(upToCount:Int(size)+1),data.count==size,
              let report=try? JSONDecoder().decode(HallowRemoteGamePreparation.Report.self,from:data)
        else {return false}
        let binding=report.source.binding
        return report.version==1 && binding.version==1 && binding.owner>0 &&
            binding.upload.range(of:"^[0-9a-f]{32}$",options:.regularExpression) != nil &&
            HallowGameIntegrity.digest(binding.catalogSHA256) &&
            url.lastPathComponent=="\(binding.owner)-\(binding.upload)-\(binding.catalogSHA256).json"
    }
}
