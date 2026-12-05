// Authenticated manifest identity owns sparse files and their cache maps.
// No local game installation is consulted or copied by this layout.
import Foundation
import Darwin

struct CloudPlaceholderEntry {
    let path: String
    let size: Int64
}
enum CloudPlaceholderLayout {
    static func safePath(_ path: String) -> Bool {
        !path.isEmpty && !path.hasPrefix("/") && !path.contains("\\") && !path.contains("\0") &&
        path.split(separator: "/", omittingEmptySubsequences: false).allSatisfy { !$0.isEmpty && $0 != "." && $0 != ".." }
    }
    static func prepare(folder: URL, state: URL, identity: Data, legacyIdentity: Data?,
                        entries: [CloudPlaceholderEntry]) throws {
        let fm = FileManager.default, marker = folder.appendingPathComponent(".pc-games-placeholders.json")
        let paths = entries.map { $0.path.lowercased() }
        let root = folder.standardizedFileURL.path, stateRoot = state.standardizedFileURL.path
        guard !entries.isEmpty, entries.count <= 4096, paths.count == Set(paths).count,
              root != stateRoot, !root.hasPrefix(stateRoot + "/"), !stateRoot.hasPrefix(root + "/"),
              entries.allSatisfy({ safePath($0.path) && $0.size > 0 }) else { throw failure() }
        var metadata = stat()
        if lstat(root, &metadata) == 0 && (metadata.st_mode & S_IFMT) != S_IFDIR { throw failure() }
        let existing = try? Data(contentsOf: marker)
        // Even a matching identity must not conceal replaced/truncated files.
        let unchanged = existing == identity
        let preserve = unchanged || (legacyIdentity != nil && existing == legacyIdentity)
        if !preserve {
            if fm.fileExists(atPath: root) { try fm.removeItem(at: folder) }
            if fm.fileExists(atPath: stateRoot) { try fm.removeItem(at: state) }
        }
        try fm.createDirectory(at: folder, withIntermediateDirectories: true)
        for entry in entries {
            let components = entry.path.split(separator: "/").map(String.init)
            var parent = folder
            for component in components.dropLast() {
                parent.appendPathComponent(component, isDirectory: true)
                if lstat(parent.path, &metadata) == 0 {
                    guard (metadata.st_mode & S_IFMT) == S_IFDIR else { throw failure() }
                } else { try fm.createDirectory(at: parent, withIntermediateDirectories: false) }
            }
            let url = folder.appendingPathComponent(entry.path)
            let fd = open(url.path, O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0o600)
            guard fd >= 0 else { throw failure() }
            defer { close(fd) }
            guard fstat(fd, &metadata) == 0, (metadata.st_mode & S_IFMT) == S_IFREG else { throw failure() }
            if metadata.st_size != off_t(entry.size) {
                // Never restore length on the same inode: an old block map
                // could then mark its zeroed holes as downloaded data. Keep
                // the old fd alive until a different inode replaces it.
                let temporary = parent.appendingPathComponent(".cloud-" + UUID().uuidString)
                let replacement = open(temporary.path, O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC, 0o600)
                guard replacement >= 0 else { throw failure() }
                defer { close(replacement); try? fm.removeItem(at: temporary) }
                guard ftruncate(replacement, off_t(entry.size)) == 0, rename(temporary.path, url.path) == 0 else { throw failure() }
            }
        }
        try identity.write(to: marker, options: .atomic)
    }
    private static func failure() -> NSError { NSError(domain: "Cloud game placeholder layout", code: 1) }
}
