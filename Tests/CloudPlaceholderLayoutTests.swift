import Foundation
import Darwin

@main struct CloudPlaceholderLayoutTests {
    static func main() throws {
        var checks = 0
        func check(_ value: @autoclosure () throws -> Bool, _ message: String) throws {
            checks += 1; if try !value() { throw NSError(domain: message, code: checks) }
        }
        let fm = FileManager.default, root = fm.temporaryDirectory.appendingPathComponent("CloudLayout-" + UUID().uuidString)
        let folder = root.appendingPathComponent("cloud"), state = root.appendingPathComponent("cache-state")
        try fm.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: root) }
        for path in ["", "/game", "../game", "game/../a", "game//a", "game\\a", "game/", "game\0exe"] {
            try check(!CloudPlaceholderLayout.safePath(path), "Invalid relative paths rejected")
        }
        for path in ["GTA5.exe", "mods/a.ini", "旅行/🎮.bin"] { try check(CloudPlaceholderLayout.safePath(path), "Valid relative file names retained") }
        let first = Data("first remote account/manifest identity".utf8), second = Data("second remote account/manifest identity".utf8)
        let entries = [CloudPlaceholderEntry(path: "archive.rpf", size: 64 * 1024 * 1024), CloudPlaceholderEntry(path: "mods/a.ini", size: 4096)]
        func prepare(_ identity: Data = first, _ legacy: Data? = nil, _ selected: [CloudPlaceholderEntry]? = nil) throws {
            try CloudPlaceholderLayout.prepare(folder: folder, state: state, identity: identity, legacyIdentity: legacy, entries: selected ?? entries)
        }
        try prepare()
        let archive = folder.appendingPathComponent("archive.rpf"), marker = folder.appendingPathComponent(".pc-games-placeholders.json")
        var metadata = stat(); try check(stat(archive.path, &metadata) == 0 && metadata.st_size == entries[0].size, "Placeholder has its real declared remote length")
        try check(metadata.st_blocks * 512 < 1024 * 1024, "A large remote archive is sparse, not an allocated local copy")
        let fd = open(archive.path, O_RDWR); try check(fd >= 0, "Open actual placeholder")
        defer { close(fd) }
        let witness = Data([19, 37, 83, 131]); try witness.withUnsafeBytes { bytes in
            try check(pwrite(fd, bytes.baseAddress!, bytes.count, 8192) == bytes.count, "Write authored downloaded-byte witness")
        }
        try fm.createDirectory(at: state, withIntermediateDirectories: true)
        let map = state.appendingPathComponent("block-map"); try Data("present blocks".utf8).write(to: map)
        let inode = metadata.st_ino; try prepare()
        try check(stat(archive.path, &metadata) == 0 && metadata.st_ino == inode, "Same manifest preserves the actual inode and cached bytes")
        let read = try FileHandle(forReadingFrom: archive); try read.seek(toOffset: 8192)
        try check(try read.read(upToCount: witness.count) == witness, "Repeated startup preserves downloaded payload")
        try read.close(); try check(fm.fileExists(atPath: map.path), "Stable manifest preserves block maps")
        let migrated = entries + [CloudPlaceholderEntry(path: "GTA5.exe", size: 8192)]
        try prepare(second, first, migrated)
        try check(stat(archive.path, &metadata) == 0 && metadata.st_ino == inode && fm.fileExists(atPath: map.path), "Verified append-only migration preserves archive inodes and cache maps")
        try check(try Data(contentsOf: marker) == second, "Migration publishes the new remote identity")
        try check(ftruncate(fd, 17) == 0, "Model an externally truncated cached file")
        try prepare(second, nil, migrated)
        try check(stat(archive.path, &metadata) == 0 && metadata.st_size == entries[0].size && metadata.st_ino != inode, "Repair replaces the inode so old present bits cannot expose zero-filled holes")
        let replacementInode = metadata.st_ino
        try prepare(first)
        try check(stat(archive.path, &metadata) == 0 && metadata.st_ino != replacementInode && !fm.fileExists(atPath: map.path), "Different remote identity retires cached payload and maps")
        try check(!fm.fileExists(atPath: folder.appendingPathComponent("GTA5.exe").path), "Files absent from a different manifest cannot survive as a fallback")
        let markerBefore = try Data(contentsOf: marker)
        for bad in [[CloudPlaceholderEntry(path: "../escape", size: 1)], [CloudPlaceholderEntry(path: "bad", size: -1)],
                    [CloudPlaceholderEntry(path: "A", size: 1), CloudPlaceholderEntry(path: "a", size: 1)]] {
            var rejected = false; do { try prepare(first, nil, bad) } catch { rejected = true }
            try check(rejected && (try Data(contentsOf: marker)) == markerBefore, "Invalid manifest fails before changing its marker or cache")
        }
        try fm.removeItem(at: folder.appendingPathComponent("mods/a.ini"))
        try fm.removeItem(at: folder.appendingPathComponent("mods"))
        let outside = root.appendingPathComponent("outside"); try fm.createDirectory(at: outside, withIntermediateDirectories: true)
        try Data("outside witness".utf8).write(to: outside.appendingPathComponent("a.ini"))
        try fm.createSymbolicLink(at: folder.appendingPathComponent("mods"), withDestinationURL: outside)
        var rejected = false; do { try prepare() } catch { rejected = true }
        try check(rejected && (try Data(contentsOf: outside.appendingPathComponent("a.ini"))) == Data("outside witness".utf8), "A symlink parent never grants writes outside the owned cache")
        let report: [String: Any] = ["passed": true, "checks": checks, "realSparseFiles": true, "telegramAuthenticated": false, "gameplayQualified": false]
        print(String(data: try JSONSerialization.data(withJSONObject: report, options: [.sortedKeys]), encoding: .utf8)!)
    }
}
