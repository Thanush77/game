// Real C cloud-cache + copied NT read boundary. Remote bytes are authored
// deterministic data; an unfetched sparse file must never be exposed as zeros.
import Foundation
import Darwin

private final class Source {
    let bytes = (0..<(3 * 1024 * 1024 + 37)).map { UInt8(truncatingIfNeeded: ($0 * 37 + $0 / 257 + 19)) }
    var fail = false, calls = 0
}
private final class FetchOwner {
    let source: Source, destroyed: DispatchSemaphore
    init(_ source: Source, _ destroyed: DispatchSemaphore) { self.source = source; self.destroyed = destroyed }
    deinit { destroyed.signal() }
}
private func fetch(_ context: UnsafeMutableRawPointer?, _ file: UInt32, _ offset: UInt64,
                   _ destination: UnsafeMutableRawPointer?, _ length: Int) -> Int32 {
    guard let context, let destination else { return -1 }
    let source = Unmanaged<Source>.fromOpaque(context).takeUnretainedValue()
    source.calls += 1
    guard !source.fail, file == 7, offset <= UInt64(source.bytes.count), length >= 0,
          UInt64(length) <= UInt64(source.bytes.count) - offset else { return -1 }
    source.bytes.withUnsafeBytes { destination.copyMemory(from: $0.baseAddress!.advanced(by: Int(offset)), byteCount: length) }
    return 0
}

@main struct WebKitCloudFileHostTests {
    static func main() throws {
        let t = NTFileHostTests.self, fm = FileManager.default
        // Run the unchanged local NT boundary and the real cloud integration
        // in one invocation, using the same current provider implementation.
        try t.main()
        let base = fm.temporaryDirectory.appendingPathComponent("WebKitCloud-" + UUID().uuidString)
        let windows = base.appendingPathComponent("windows-root"), game = base.appendingPathComponent("game-source")
        let state = base.appendingPathComponent("cache-state")
        for folder in [windows, game, state] { try fm.createDirectory(at: folder, withIntermediateDirectories: true) }
        defer { try? fm.removeItem(at: base) }
        try Data("owned windows file".utf8).write(to: windows.appendingPathComponent("local.bin"))
        try fm.createDirectory(at: windows.appendingPathComponent("game"), withIntermediateDirectories: false)
        try Data("wrong mount".utf8).write(to: windows.appendingPathComponent("game/archive.rpf"))
        try fm.createSymbolicLink(atPath: game.appendingPathComponent("escape.rpf").path, withDestinationPath: "/etc/passwd")
        let source = Source(), placeholder = game.appendingPathComponent("archive.rpf")
        let fd = Darwin.open(placeholder.path, O_CREAT | O_EXCL | O_RDWR | O_CLOEXEC, 0o600)
        try t.check(fd >= 0 && ftruncate(fd, off_t(source.bytes.count)) == 0, "Authored remote archive is a real sparse placeholder")
        Darwin.close(fd)
        var fetcher = PCCloudFetcher(context: Unmanaged.passUnretained(source).toOpaque(), fetch: fetch)
        guard let cache = pc_cloud_files_create(state.path, 4 << 20, &fetcher) else { throw NSError(domain: "Cache creation", code: 1) }
        var manuallyOwned = true
        defer { if manuallyOwned { pc_cloud_files_destroy(cache) } }
        try t.check(pc_cloud_files_add(cache, placeholder.path, UInt64(source.bytes.count), 7) == 0, "Register original placeholder inode and full remote size")
        let destroyed = DispatchSemaphore(value: 0), teardownComplete = DispatchSemaphore(value: 0)
        var lease: WebKitCloudReadLease? = WebKitCloudReadLease(cache: cache, fetchOwner: FetchOwner(source, destroyed),
            onDestroyed: { teardownComplete.signal() })
        var scratch = [UInt8](repeating: 0xaa, count: 8)
        try t.check(scratch.withUnsafeMutableBytes { lease!.read(fd: 0, offset: 0, into: $0).0 } == 0xc0000128,
                    "Borrowed lease cannot read before ownership transfer")
        func fdCount() -> Int { (0..<min(getdtablesize(), 1024)).filter { fcntl($0, F_GETFD) >= 0 }.count }
        let originalFDs = fdCount()
        let accessReleased = DispatchSemaphore(value: 0)
        var accessOwner: FetchOwner? = FetchOwner(source, accessReleased)
        var scopedHost: WebKitNTFileHost? = try WebKitNTFileHost(directory: windows, gameDirectory: game, fileAccessOwner: accessOwner)
        accessOwner = nil
        try t.check(accessReleased.wait(timeout: .now()) == .timedOut && scopedHost!.liveHandles == 0,
                    "The file host retains selected-folder access while its root descriptors are live")
        scopedHost = nil
        try t.check(accessReleased.wait(timeout: .now()) == .success && fdCount() == originalFDs,
                    "Folder access releases after the host closes its owned descriptors")
        for _ in 0..<5 {
            do {
                _ = try WebKitNTFileHost(directory: windows, gameDirectory: base.appendingPathComponent("missing"))
                throw NSError(domain: "Invalid game root unexpectedly opened", code: 1)
            } catch let error as NSError {
                try t.check(error.domain == NSPOSIXErrorDomain && error.code == Int(ENOENT), "Failed game mount reports its actual open error")
            }
        }
        try t.check(fdCount() == originalFDs && lease!.stats().files == 1 && teardownComplete.wait(timeout: .now()) == .timedOut,
                    "Failed host initialization closes its root fd without consuming the borrowed cloud cache")
        var host: WebKitNTFileHost? = try WebKitNTFileHost(directory: windows, gameDirectory: game,
            readFile: { [lease = lease!] fd, offset, buffer in lease.read(fd: fd, offset: offset, into: buffer) })
        lease!.adopt(); manuallyOwned = false
        try t.check(scratch.withUnsafeMutableBytes { lease!.read(fd: -1, offset: 0, into: $0).0 } == 0xc000000d &&
                    scratch.withUnsafeMutableBytes { lease!.read(fd: 0, offset: UInt64.max, into: $0).0 } == 0xc000000d,
                    "Malformed extents never reach cloud fetching")
        for wine in [false, true] {
            let reply = try t.open(host!, path: "\\??\\C:\\GaMe\\ARCHIVE.RPF", wine: wine)
            try t.check(t.status(reply) == 0, "Case-insensitive C game mount opens the cloud source, not the root decoy")
            let handle = t.word(t.outputs(reply)[0])
            let ranges:[(Int,Int)]=[(0,43),(1048561,64),(2097161,177),(source.bytes.count-9,64),
                                   (65520,524287),(524270,1048579)]
            for (offset,length) in ranges {
                let read = try t.read(host!, handle: handle, length: UInt64(length), offset: UInt64(offset), wine: wine)
                let count = min(length, source.bytes.count - offset)
                try t.check(t.status(read) == 0 && t.outputs(read)[1] == source.bytes[offset..<offset + count].map(Int.init),
                            "Real C cache prepares exact NT read bytes across blocks and short EOF")
                try t.check(t.word(t.outputs(read)[0], 8) == UInt64(count), "Actual short read count is published through IO_STATUS_BLOCK")
            }
            let calls = source.calls
            let eof = try t.read(host!, handle: handle, length: 1, offset: UInt64(source.bytes.count), wine: wine)
            let zero = try t.read(host!, handle: handle, length: 0, offset: 0, wine: wine)
            try t.check(t.status(eof) == 0xc0000011 && t.status(zero) == 0 && source.calls == calls,
                        "EOF and zero reads perform no cloud transfer")
            try t.check(t.status(try t.close(host!, handle)) == 0 && host!.liveHandles == 0, "Remote archive handles close normally")
            let local = try t.open(host!, path: "\\??\\C:\\local.bin", wine: wine), localHandle = t.word(t.outputs(local)[0])
            let read = try t.read(host!, handle: localHandle, length: 32, wine: wine)
            try t.check(t.outputs(read)[1] == Array("owned windows file".utf8).map(Int.init) && source.calls == calls,
                        "Unregistered original Windows files remain local and unchanged")
            _ = try t.close(host!, localHandle)
            for path in ["\\??\\C:\\game\\..\\local.bin", "\\??\\C:\\game\\escape.rpf"] {
                let bad = try t.open(host!, path: path, wine: wine)
                try t.check(t.status(bad) != 0 && host!.liveHandles == 0, "Mounted paths cannot traverse or follow symlinks")
            }
            let metadata = try t.attributes(host!, path: "\\??\\C:\\GAME", wine: wine)
            try t.check(t.status(metadata) == 0 && t.word(t.outputs(metadata)[0], 32) & 0x10 != 0, "Mounted root metadata describes the actual owned directory")
            let sensitive = try t.open(host!, path: "\\??\\C:\\GAME\\archive.rpf", attributes: 0, wine: wine)
            try t.check(t.status(sensitive) == 0xc0000034 && host!.liveHandles == 0, "Case-sensitive paths do not acquire an insensitive game mount")
        }
        try t.check(pc_cloud_files_clear(cache) == 0, "Reset authored cache for failure-path observation")
        let opened = try t.open(host!, path: "\\??\\C:\\game\\archive.rpf"), handle = t.word(t.outputs(opened)[0])
        source.fail = true
        let before = host!.reads, failure = try t.read(host!, handle: handle, length: 32)
        try t.check(t.status(failure) != 0 && t.outputs(failure)[1].isEmpty && host!.reads == before,
                    "Failed remote preparation never reads or returns sparse zeros")
        source.fail = false
        let retried = try t.read(host!, handle: handle, length: 32)
        try t.check(t.outputs(retried)[1] == source.bytes.prefix(32).map(Int.init), "Failed fetch preserves sequential file position for a successful retry")
        _ = try t.close(host!, handle)
        let stats = lease!.stats()
        try t.check(host!.preparationFailures == 1 && stats.fetch_failures > 0 && stats.fetched_bytes > 0,
                    "Real adapter and cache record fetched data and actual failures")
        try t.check(host!.liveHandles == 0, "Combined path retires every NT file handle")
        host = nil
        try t.check(destroyed.wait(timeout: .now()) == .timedOut && teardownComplete.wait(timeout: .now()) == .timedOut,
                    "Live lease retains its native fetch callback owner and excludes a replacement session")
        lease = nil
        try t.check(teardownComplete.wait(timeout: .now() + 5) == .success, "Replacement session is allowed only after native teardown finishes")
        try t.check(destroyed.wait(timeout: .now() + 5) == .success, "Native cache is destroyed before its fetch owner is released")
        print("{\"passed\":true,\"checks\":\(t.checks),\"realCloudCache\":true,\"liveHandles\":0,\"gtaTested\":false}")
    }
}
