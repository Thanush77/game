import Foundation

public struct ImportProgress: Sendable {
    public let completedBytes: Int64
    public let totalBytes: Int64
}

public actor GameImporter {
    public init() {}

    public func importGame(from source: URL, into store: ContainerStore, mode: ImportMode,
                           progress: @Sendable (ImportProgress) -> Void = { _ in }) throws -> GameContainer {
        let fm = FileManager.default
        let scoped = source.startAccessingSecurityScopedResource()
        defer { if scoped { source.stopAccessingSecurityScopedResource() } }
        guard !fm.fileExists(atPath: store.gameRoot.path) else {
            throw RuntimeFailure("IMPORT", "ALREADY_IMPORTED", "prepare", "A GTA V container already exists. Use its existing installation.")
        }
        let sourceRoot = source.standardizedFileURL.resolvingSymlinksInPath()
        let destinationRoot = store.root.standardizedFileURL.resolvingSymlinksInPath()
        guard destinationRoot != sourceRoot, !destinationRoot.path.hasPrefix(sourceRoot.path + "/"),
              !sourceRoot.path.hasPrefix(destinationRoot.path + "/") else {
            throw RuntimeFailure("IMPORT", "RECURSIVE_SOURCE", "prepare", "Source and container storage must not contain one another.")
        }
        let inspection = try GTA5Inspector.inspect(folder: sourceRoot)
        guard inspection.structurallyValid else {
            throw RuntimeFailure("IMPORT", "INCOMPLETE_INSTALL", "validate", "Expected an x86-64 GTA V installation with common.rpf, update and x64.")
        }
        // Reject symlinks, special files and Windows case collisions before copying anything.
        var files: [(String, Bool)] = []
        var names = Set<String>()
        var total: Int64 = 0
        var pending: [(URL, String)] = [(sourceRoot, "")]
        let keys: Set<URLResourceKey> = [.isDirectoryKey, .isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey]
        while let (directory, prefix) = pending.popLast() {
            try Task.checkCancellation()
            for item in try fm.contentsOfDirectory(at: directory, includingPropertiesForKeys: Array(keys)) {
                let values = try item.resourceValues(forKeys: keys)
                // Build relative paths from components. Foundation can canonicalize
                // /var vs /private/var differently for a root URL and enumerated URLs.
                let relative = prefix + item.lastPathComponent
                guard values.isSymbolicLink != true, values.isDirectory == true || values.isRegularFile == true,
                      names.insert(relative.lowercased()).inserted else {
                    throw RuntimeFailure("IMPORT", "UNSAFE_ENTRY", "scan", "Installation contains a link, special file or filename collision.")
                }
                total += Int64(values.fileSize ?? 0) * (values.isRegularFile == true ? 1 : 0)
                files.append((relative, values.isDirectory == true))
                if values.isDirectory == true { pending.append((item, relative + "/")) }
                guard files.count <= 1_000_000 else { throw RuntimeFailure("IMPORT", "FILE_LIMIT", "scan", "Installation contains too many files.") }
            }
        }
        try fm.createDirectory(at: store.root, withIntermediateDirectories: true)
        if mode == .copy {
            let available = (try fm.attributesOfFileSystem(forPath: store.root.path)[.systemFreeSize] as? NSNumber)?.int64Value ?? 0
            guard available >= total + 512 * 1024 * 1024 else {
                throw RuntimeFailure("IMPORT", "DISK_SPACE", "preflight", "Insufficient local space for the installation plus a 512 MiB reserve.", cause: "Use external reference mode or free local storage.")
            }
        }
        let staging = store.root.appendingPathComponent(".import-\(UUID().uuidString)")
        try fm.createDirectory(at: staging, withIntermediateDirectories: true)
        var committed = false
        defer { if !committed { try? fm.removeItem(at: staging) } }
        for path in ["drive_c/Program Files", "drive_c/users/player/AppData", "drive_c/users/player/Documents", "drive_c/windows", "drive_c/GTA5",
                     "registry", "runtime", "shaders", "cache", "saves", "logs", "config"] {
            try fm.createDirectory(at: staging.appendingPathComponent(path), withIntermediateDirectories: true)
        }
        var bookmark: Data?
        var completed: Int64 = 0
        progress(.init(completedBytes: 0, totalBytes: total))
        if mode == .copy {
            for (relative, isDirectory) in files {
                try Task.checkCancellation()
                let output = staging.appendingPathComponent("drive_c/GTA5").appendingPathComponent(relative)
                if isDirectory { try fm.createDirectory(at: output, withIntermediateDirectories: true); continue }
                try fm.createDirectory(at: output.deletingLastPathComponent(), withIntermediateDirectories: true)
                let reader = try ScopedFileReader.openFile(relative: relative, root: sourceRoot)
                defer { try? reader.close() }
                guard fm.createFile(atPath: output.path, contents: nil) else {
                    throw RuntimeFailure("IMPORT", "CREATE_FILE", "copy", "Unable to create destination file.")
                }
                let writer = try FileHandle(forWritingTo: output)
                defer { try? writer.close() }
                while let chunk = try reader.read(upToCount: 4 * 1024 * 1024), !chunk.isEmpty {
                    try Task.checkCancellation()
                    try writer.write(contentsOf: chunk)
                    completed += Int64(chunk.count)
                    progress(.init(completedBytes: completed, totalBytes: total))
                }
                try writer.synchronize()
            }
            guard completed == total else { throw RuntimeFailure("IMPORT", "SOURCE_CHANGED", "copy", "Installation size changed during transfer; retry from a stable source.") }
            let copied = try GTA5Inspector.inspect(folder: staging.appendingPathComponent("drive_c/GTA5"))
            guard copied.pe == inspection.pe else { throw RuntimeFailure("IMPORT", "SOURCE_CHANGED", "verify", "Executable changed during transfer.") }
        } else {
            #if os(macOS)
            bookmark = try source.bookmarkData(options: [.withSecurityScope, .securityScopeAllowOnlyReadAccess], includingResourceValuesForKeys: nil, relativeTo: nil)
            #else
            bookmark = try source.bookmarkData(options: [.minimalBookmark], includingResourceValuesForKeys: nil, relativeTo: nil)
            #endif
        }
        let container = GameContainer(schemaVersion: 1, id: UUID(), importedAt: Date(), mode: mode, bookmark: bookmark,
                                      inspection: inspection, settings: GTA5Settings())
        try JSONReport.data(container).write(to: staging.appendingPathComponent("config/container.json"), options: .atomic)
        // This is container metadata only. Wine registry hives must be supplied by Wine later.
        try JSONReport.data(["status": "Windows registry backend not integrated"]).write(to: staging.appendingPathComponent("registry/status.json"))
        var excluded = URLResourceValues(); excluded.isExcludedFromBackup = true
        var stagingURL = staging; try stagingURL.setResourceValues(excluded)
        try Task.checkCancellation()
        try fm.moveItem(at: staging, to: store.gameRoot)
        committed = true
        return container
    }
}
