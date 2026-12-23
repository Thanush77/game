import Foundation
import Darwin

enum ScopedFileReader {
    // Walk from an already selected root with directory descriptors. O_NOFOLLOW
    // prevents links substituted between enumeration and opening from escaping.
    static func openFile(relative: String, root: URL) throws -> FileHandle {
        let parts = relative.split(separator: "/").map(String.init)
        guard !parts.isEmpty, parts.allSatisfy({ $0 != "." && $0 != ".." && !$0.contains("\0") }) else { throw failure() }
        var directory = open(root.path, O_RDONLY | O_DIRECTORY | O_CLOEXEC)
        guard directory >= 0 else { throw failure() }
        defer { close(directory) }
        for part in parts.dropLast() {
            let next = openat(directory, part, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC)
            guard next >= 0 else { throw failure() }
            close(directory); directory = next
        }
        let descriptor = openat(directory, parts.last!, O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK)
        guard descriptor >= 0 else { throw failure() }
        var info = stat()
        guard fstat(descriptor, &info) == 0, info.st_mode & S_IFMT == S_IFREG else {
            close(descriptor); throw failure()
        }
        return FileHandle(fileDescriptor: descriptor, closeOnDealloc: true)
    }
    private static func failure() -> RuntimeFailure {
        .init("IMPORT", "SOURCE_CHANGED", "copy", "A source file became inaccessible or is no longer a regular file inside the selected directory.")
    }
}
