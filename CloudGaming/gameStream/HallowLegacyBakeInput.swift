// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit
import Darwin

/// Bounded one-time baker input from an older upload, through the same checked
/// account/message/document reader as native title delivery. A newly computed
/// hash is an observation, not a pre-existing cloud checksum or Play permit.
@MainActor enum HallowLegacyBakeInput {
    enum Failure:Error {case invalid,limit,incomplete}
    struct File:Codable,Equatable {
        let index:UInt32,path:String,bytes:Int64,sha256:String
    }
    struct Receipt:Codable,Equatable {
        let schema:String,game:String,inventorySHA256:String,catalogSHA256:String
        let files:[File]
        let preexistingContentChecksums:Bool,gameExecuted:Bool,canPlay:Bool
    }
    static let maximumFileBytes:Int64 = 64*1_048_576
    static let maximumTotalBytes:Int64 = 128*1_048_576

    static func recover(_ commit:HallowCatalogCommit,paths:[String],client:HallowSavedCatalogClient,
                        into output:URL,current:() throws -> Void,
                        progress:(String,Int64) -> Void = {_,_ in}) async throws -> Receipt {
        try current();try Task.checkCancellation()
        guard commit.integrity == nil,!commit.isSaveSnapshot,
              !paths.isEmpty,paths.count<=64,Set(paths.map{$0.lowercased()}).count==paths.count,
              paths.allSatisfy(HallowCatalogInventory.safePath) else {throw Failure.invalid}
        let selected=try paths.map {path -> HallowSavedUpload.File in
            guard let file=commit.inventory.value.files.first(where:{$0.path==path}) else {throw Failure.invalid}
            guard file.size>0,file.size<=maximumFileBytes else {throw Failure.limit}
            return file
        }
        guard selected.reduce(Int64(0),{$0+$1.size})<=maximumTotalBytes else {throw Failure.limit}
        let fm=FileManager.default,parent=output.deletingLastPathComponent()
        var directory=stat()
        guard lstat(parent.path,&directory)==0,directory.st_mode&S_IFMT==S_IFDIR,
              parent.standardizedFileURL.path==parent.resolvingSymlinksInPath().standardizedFileURL.path else {throw Failure.invalid}
        guard !fm.fileExists(atPath:output.path) else {throw Failure.invalid}
        let staging=parent.appendingPathComponent(".bake-input-"+UUID().uuidString)
        try fm.createDirectory(at:staging,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])
        var published=false
        defer {if !published {try? fm.removeItem(at:staging)}}
        var files=[File]()
        for file in selected {
            try current();try Task.checkCancellation()
            let target=staging.appendingPathComponent(file.path)
            try fm.createDirectory(at:target.deletingLastPathComponent(),withIntermediateDirectories:true)
            guard fm.createFile(atPath:target.path,contents:nil,attributes:[.posixPermissions:0o600]) else {throw Failure.invalid}
            let handle=try FileHandle(forWritingTo:target)
            var hash=SHA256(),count:Int64=0
            do {
                try await client.streamRuntimeFile(commit,file:file.index,maximumBytes:maximumFileBytes) {data in
                    try current();try Task.checkCancellation()
                    guard !data.isEmpty,data.count<=65_536,Int64(data.count)<=file.size-count else {throw Failure.incomplete}
                    try handle.write(contentsOf:data);hash.update(data:data);count+=Int64(data.count)
                    progress(file.path,count)
                }
                guard count==file.size else {throw Failure.incomplete}
                try handle.synchronize();try handle.close()
            } catch {try? handle.close();throw error}
            files.append(File(index:file.index,path:file.path,bytes:count,
                sha256:hash.finalize().map{String(format:"%02x",$0)}.joined()))
        }
        try current();try Task.checkCancellation()
        let receipt=Receipt(schema:"jsnow.legacy-bake-input/1",game:commit.inventory.value.game,
            inventorySHA256:HallowGameIntegrity.hash(commit.inventory.canonical),catalogSHA256:commit.digest,
            files:files,preexistingContentChecksums:false,gameExecuted:false,canPlay:false)
        let encoder=JSONEncoder();encoder.outputFormatting=[.sortedKeys,.prettyPrinted]
        try encoder.encode(receipt).write(to:staging.appendingPathComponent("bake-input.json"),options:.atomic)
        guard !fm.fileExists(atPath:output.path) else {throw Failure.invalid}
        try fm.moveItem(at:staging,to:output);published=true
        return receipt
    }
}
