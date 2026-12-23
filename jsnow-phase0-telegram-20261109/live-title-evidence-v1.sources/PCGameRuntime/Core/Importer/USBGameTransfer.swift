import Foundation
import CryptoKit

/// A completed USB transfer is verified on the phone before the normal importer
/// references it. Nothing here changes game contents or bypasses inspection.
public struct USBTransferManifest: Codable, Sendable {
    public struct File: Codable, Sendable {
        public let path: String
        public let bytes: Int64
        public let sha256: String
    }
    public let schemaVersion: Int
    public let totalBytes: Int64
    public let files: [File]
}

public actor USBGameTransfer {
    public init() {}

    public func verify(root: URL, manifestURL: URL,
                       progress: @Sendable (ImportProgress) -> Void = { _ in }) throws {
        let manifest = try JSONDecoder().decode(USBTransferManifest.self, from: Data(contentsOf: manifestURL))
        guard manifest.schemaVersion == 1, !manifest.files.isEmpty, manifest.files.count <= 100_000,
              manifest.totalBytes > 0 else { throw failure("Invalid transfer manifest.") }
        var names = Set<String>()
        var total: Int64 = 0
        for file in manifest.files {
            let parts = file.path.components(separatedBy: "/")
            guard !parts.isEmpty, parts.allSatisfy({ !$0.isEmpty && $0 != "." && $0 != ".." }),
                  !file.path.contains("\\"), !file.path.contains(":"), !file.path.contains("\0"),
                  names.insert(file.path.lowercased()).inserted, file.bytes >= 0,
                  file.sha256.count == 64, file.sha256.allSatisfy({ "0123456789abcdef".contains($0) }),
                  total <= Int64.max - file.bytes else { throw failure("Unsafe or duplicate transfer entry.") }
            total += file.bytes
        }
        guard total == manifest.totalBytes else { throw failure("Transfer size does not match its manifest.") }
        var completed: Int64 = 0
        for file in manifest.files {
            try Task.checkCancellation()
            let reader = try ScopedFileReader.openFile(relative: file.path, root: root)
            defer { try? reader.close() }
            var hash = SHA256()
            var bytes: Int64 = 0
            while true {
                try Task.checkCancellation()
                // FileHandle returns autoreleased Foundation buffers. This
                // synchronous actor method does not return to a run loop while
                // hashing large files, so drain each chunk explicitly.
                let count: Int = try autoreleasepool {
                    guard let chunk = try reader.read(upToCount: 4 * 1024 * 1024), !chunk.isEmpty else { return 0 }
                    guard Int64(chunk.count) <= file.bytes - bytes else {
                        throw failure("Transferred file has the wrong size.")
                    }
                    hash.update(data: chunk)
                    return chunk.count
                }
                if count == 0 { break }
                bytes += Int64(count)
                completed += Int64(count)
                progress(.init(completedBytes: completed, totalBytes: total))
            }
            let digest = hash.finalize().map { String(format: "%02x", $0) }.joined()
            guard bytes == file.bytes, digest == file.sha256 else {
                throw failure("Transferred file failed its SHA-256 check: \(file.path)")
            }
        }
    }

    private func failure(_ message: String) -> RuntimeFailure {
        .init("IMPORT", "USB_INTEGRITY", "verify", message, cause: "Resume the USB transfer before importing.")
    }
}
