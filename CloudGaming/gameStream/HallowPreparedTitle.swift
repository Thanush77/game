// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit
import Darwin

enum HallowPreparedTitleError: Error { case invalid, unsupported, changed, incomplete, busy }

/// Downloadable data only. The matching executable adapter is already linked
/// into the signed app. A remote manifest cannot supply code or qualify a title.
struct HallowPreparedTitle: Codable, Equatable, Sendable {
    struct File: Codable, Equatable, Sendable {
        let path: String, size: Int64, sha256: String
    }
    static let filename = "jsnow-prepared-title-v1.json"
    static let runtimeID = "jsnow-librequake-native-v1"
    static let titleID = "librequake-full-0.09-beta"
    static let programHash = "edf885511f739ed0c7948762de4864fe9a429fe0f812dbd0082d5dcd5b4ab78b"
    static let content = [
        File(path: "id1/pak0.pak", size: 94_730_968,
             sha256: "08018cb7fc66908881dbae75fbf691125d3f3524fcfddc5c579e8e8877d46382"),
        File(path: "id1/pak1.pak", size: 100_635_264,
             sha256: "0123a39fe034a93cc69ff033f1f707a49d1f64c91833368d38d9a0c70892fe54")]
    let schema: String, title: String, runtime: String, target: String, programSHA256: String
    let files: [File]

    func validate() throws {
        guard schema == "jsnow.prepared-title/1", title == Self.titleID,
              runtime == Self.runtimeID, target == "ios-arm64-native-v1",
              programSHA256 == Self.programHash else { throw HallowPreparedTitleError.unsupported }
        // This registry is deliberately title-specific. No filename or remote
        // claim enables GTA, arbitrary PE code, a shader, or a native library.
        guard files.count == 3, Array(files.prefix(2)) == Self.content,
              files[2].path == "LICENSES.txt", (1...2_097_152).contains(files[2].size),
              HallowGameIntegrity.digest(files[2].sha256) else { throw HallowPreparedTitleError.invalid }
    }
    func data() throws -> Data {
        try validate()
        let encoder = JSONEncoder(); encoder.outputFormatting = [.sortedKeys]
        let bytes = try encoder.encode(self)
        guard bytes.count <= 16_384 else { throw HallowPreparedTitleError.invalid }
        return bytes
    }
    static func read(_ bytes: Data) throws -> Self {
        guard !bytes.isEmpty, bytes.count <= 16_384 else { throw HallowPreparedTitleError.invalid }
        let result = try JSONDecoder().decode(Self.self,from: bytes)
        guard try result.data() == bytes else { throw HallowPreparedTitleError.invalid }
        return result
    }
    var saveProfile: HallowSaveProfile { .libreQuake }
}

/// Metadata accepted against both the immutable cloud index and the built-in
/// native adapter. It still needs verified local working files before launch.
struct HallowPreparedSelection {
    let commit: HallowCatalogCommit, plan: HallowGameIntegrity, title: HallowPreparedTitle
    let packageSHA256: String
    init(commit: HallowCatalogCommit, plan: HallowGameIntegrity, manifest: Data) throws {
        guard !commit.isSaveSnapshot, let reference = commit.integrity else { throw HallowPreparedTitleError.incomplete }
        let encoded = try plan.encoded()
        guard reference.bytes == encoded.count, reference.sha256 == HallowGameIntegrity.hash(encoded)
        else { throw HallowPreparedTitleError.changed }
        try plan.matches(commit.inventory.value,uploadID: commit.id)
        let title = try HallowPreparedTitle.read(manifest)
        guard plan.files.count == title.files.count+1,
              let header = plan.files.first(where: { $0.path == HallowPreparedTitle.filename }),
              header.size == manifest.count, header.sha256 == HallowGameIntegrity.hash(manifest)
        else { throw HallowPreparedTitleError.changed }
        for file in title.files {
            guard let actual = plan.files.first(where: { $0.path == file.path }),
                  actual.size == file.size, actual.sha256 == file.sha256
            else { throw HallowPreparedTitleError.changed }
        }
        self.commit = commit; self.plan = plan; self.title = title
        packageSHA256 = HallowGameIntegrity.hash(manifest)
    }
    @MainActor static func load(_ commit: HallowCatalogCommit,client: HallowSavedCatalogClient) async throws -> Self {
        let plan = try await client.loadIntegrity(commit)
        let bytes = try await client.verifiedSmallFile(commit,path: HallowPreparedTitle.filename,maximumBytes: 16_384)
        return try Self(commit: commit,plan: plan,manifest: bytes)
    }
}

/// One bounded, private working set for this native title. The current upstream
/// engine needs seekable PAK files: these are real phone storage, not remote
/// execution or an app-size-only result. TDLib has its own separate file cache.
@MainActor enum HallowPreparedTitleFiles {
    struct Ready {
        let selection: HallowPreparedSelection, directory: URL
        var pak: URL { directory.appendingPathComponent("id1/pak0.pak") }
    }
    typealias Stream = (UInt32, (Data) throws -> Void) async throws -> Void
    private static func directory(_ url: URL) throws {
        var s = stat()
        guard lstat(url.path,&s) == 0, s.st_mode&S_IFMT == S_IFDIR, s.st_uid == geteuid(),
              url.standardizedFileURL.path == url.resolvingSymlinksInPath().standardizedFileURL.path
        else { throw HallowPreparedTitleError.invalid }
    }
    private static func checkedFile(_ url: URL,_ expected: HallowPreparedTitle.File) throws {
        let fd = open(url.path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)
        guard fd >= 0 else { throw HallowPreparedTitleError.incomplete }; defer { close(fd) }
        var before = stat()
        guard fstat(fd,&before) == 0, before.st_mode&S_IFMT == S_IFREG,
              before.st_nlink == 1, before.st_size == expected.size else { throw HallowPreparedTitleError.changed }
        var hash = SHA256(), buffer = [UInt8](repeating: 0,count: 65_536), position: Int64 = 0
        while position < expected.size {
            try Task.checkCancellation()
            let n = read(fd,&buffer,Int(min(Int64(buffer.count),expected.size-position)))
            if n < 0 && errno == EINTR { continue }
            guard n > 0 else { throw HallowPreparedTitleError.incomplete }
            hash.update(data: Data(buffer.prefix(n))); position += Int64(n)
        }
        var after = stat()
        guard fstat(fd,&after) == 0, before.st_size == after.st_size,
              before.st_mtimespec.tv_sec == after.st_mtimespec.tv_sec,
              before.st_mtimespec.tv_nsec == after.st_mtimespec.tv_nsec,
              hash.finalize().map({String(format: "%02x",$0)}).joined() == expected.sha256
        else { throw HallowPreparedTitleError.changed }
    }
    static func validate(_ ready: Ready) throws {
        try directory(ready.directory); try directory(ready.directory.appendingPathComponent("id1"))
        for file in ready.selection.title.files {
            try checkedFile(ready.directory.appendingPathComponent(file.path),file)
        }
    }
    static func materialize(_ selection: HallowPreparedSelection,under root: URL,
                            current: @escaping () throws -> Void,stream: Stream) async throws -> Ready {
        try current(); try Task.checkCancellation(); try directory(root)
        let name = "\(selection.commit.owner)-\(selection.commit.digest)"
        let output = root.appendingPathComponent(name,isDirectory: true)
        let ready = Ready(selection: selection,directory: output)
        var existing = stat()
        if lstat(output.path,&existing) == 0 {
            try validate(ready); try current(); return ready
        }
        guard errno == ENOENT else { throw HallowPreparedTitleError.invalid }
        let staging = root.appendingPathComponent("stage-"+UUID().uuidString,isDirectory: true)
        let fm = FileManager.default
        try fm.createDirectory(at: staging,withIntermediateDirectories: false,attributes: [.posixPermissions: 0o700])
        var complete = false
        defer { if !complete { try? fm.removeItem(at: staging) } }
        try fm.createDirectory(at: staging.appendingPathComponent("id1"),withIntermediateDirectories: false)
        for file in selection.title.files {
            try current(); try Task.checkCancellation()
            let expected = selection.plan.files.first(where: { $0.path == file.path })!
            let target = staging.appendingPathComponent(file.path)
            let fd = open(target.path,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0o600)
            guard fd >= 0 else { throw HallowPreparedTitleError.invalid }
            do {
                defer { close(fd) }
                var whole = SHA256(), part = SHA256(), position: Int64 = 0, partPosition: Int64 = 0, partIndex = 0
                try await stream(expected.index) { data in
                    try current(); try Task.checkCancellation()
                    guard !data.isEmpty, data.count <= 1_048_576, Int64(data.count) <= file.size-position
                    else { throw HallowPreparedTitleError.changed }
                    whole.update(data: data)
                    var at = 0
                    while at < data.count {
                        guard partIndex < expected.parts.count else { throw HallowPreparedTitleError.changed }
                        let expectedPart = expected.parts[partIndex]
                        let count = min(data.count-at,Int(expectedPart.size-partPosition))
                        guard count > 0 else { throw HallowPreparedTitleError.changed }
                        part.update(data: data.subdata(in: at..<at+count)); at += count; partPosition += Int64(count)
                        if partPosition == expectedPart.size {
                            guard part.finalize().map({String(format: "%02x",$0)}).joined() == expectedPart.sha256
                            else { throw HallowPreparedTitleError.changed }
                            part = SHA256(); partPosition = 0; partIndex += 1
                        }
                    }
                    try data.withUnsafeBytes { bytes in
                        var written = 0
                        while written < data.count {
                            let n = Darwin.write(fd,bytes.baseAddress!+written,data.count-written)
                            if n < 0 && errno == EINTR { continue }
                            guard n > 0 else { throw HallowPreparedTitleError.incomplete }; written += n
                        }
                    }
                    position += Int64(data.count)
                }
                try current(); try Task.checkCancellation()
                guard position == file.size, partIndex == expected.parts.count, partPosition == 0,
                      whole.finalize().map({String(format: "%02x",$0)}).joined() == file.sha256,
                      fsync(fd) == 0 else { throw HallowPreparedTitleError.changed }
            }
        }
        try current(); try Task.checkCancellation()
        // No replacement of any prior title, save, account data or failed cache.
        guard renamex_np(staging.path,output.path,UInt32(RENAME_EXCL)) == 0 else { throw HallowPreparedTitleError.busy }
        complete = true; return ready
    }
    static func load(_ selection: HallowPreparedSelection,client: HallowSavedCatalogClient,
                     under root: URL,current: @escaping () throws -> Void) async throws -> Ready {
        try await materialize(selection,under: root,current: current) { index, consume in
            try await client.streamRuntimeFile(selection.commit,file: index,maximumBytes: 128*1_048_576,consume: consume)
        }
    }
}
