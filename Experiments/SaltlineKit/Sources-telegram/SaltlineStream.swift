// Streams the SALTLINE game straight from SALTLINE-car-game.zip in Telegram Saved Messages. Nothing is installed:
// each file the page asks for is read from its byte range of the zip, Telegram keeps fetching ahead from there,
// and the streamed pieces are cleared when the game closes.
import Foundation
import WebKit
import UniformTypeIdentifiers

struct SaltlineNotFound: Error {}

@MainActor final class SaltlineStream: ObservableObject {
    let fileID: Int32
    let size: UInt64
    private(set) var entries: [String: SaltlineZip.Entry]
    @Published private(set) var waiting = false
    @Published private(set) var problem: String?
    private var dataOffsets: [String: UInt64] = [:]
    private var busy = false
    private var queue: [CheckedContinuation<Void, Never>] = []
    private var closed = false

    init(fileID: Int32, size: UInt64, entries: [String: SaltlineZip.Entry] = [:]) {
        self.fileID = fileID; self.size = size; self.entries = entries
    }

    /// Reads the zip's file list from its tail.
    func open() async throws {
        if !entries.isEmpty { return }
        entries = try await SaltlineZip.directory(fileSize: size) { [unowned self] offset, count in
            try await self.range(offset, count)
        }
        NSLog("SALTLINE stream: %lld files listed", Int64(entries.count))
    }

    /// One file of the game, checked. Requests run one at a time so the read-ahead keeps one direction.
    func file(_ path: String) async throws -> Data {
        guard let entry = entries[path] else { throw SaltlineNotFound() }
        if busy { await withCheckedContinuation { queue.append($0) } } else { busy = true }
        defer { if queue.isEmpty { busy = false } else { queue.removeFirst().resume() } }
        if closed { throw CancellationError() }
        let start: UInt64
        if let known = dataOffsets[path] { start = known } else {
            start = try SaltlineZip.dataOffset(entry, header: try await range(entry.localOffset, 30))
            dataOffsets[path] = start
        }
        let raw = entry.compressed == 0 ? Data() : try await range(start, Int(entry.compressed))
        return try SaltlineZip.contents(entry, raw: raw, path: path)
    }

    func close() async {
        closed = true
        for waiter in queue { waiter.resume() }
        queue = []
        await SaltlineTelegram.shared.clearStreamed(fileID)
        NSLog("SALTLINE stream closed; streamed pieces cleared")
    }

    private func range(_ offset: UInt64, _ count: Int) async throws -> Data {
        guard count > 0 else { return Data() }
        let telegram = SaltlineTelegram.shared
        var ready = try await telegram.prefixSize(fileID, offset: offset)
        if ready < count {
            waiting = true
            defer { waiting = false }
            try await telegram.download(fileID, from: offset)
            var last = ready, stalled = 0.0, total = 0.0
            while ready < count {
                if closed { throw CancellationError() }
                try await Task.sleep(for: .milliseconds(40))
                stalled += 0.04; total += 0.04
                ready = try await telegram.prefixSize(fileID, offset: offset)
                if ready > last { last = ready; stalled = 0 }
                if stalled > 5 { try await telegram.download(fileID, from: offset); stalled = 0 }   // ask again after a network drop
                if total > 180 {
                    problem = "Telegram stopped sending the game. Check the connection."
                    throw SaltlineError.telegram(problem!)
                }
            }
            problem = nil
        }
        var out = Data(capacity: count), at = offset
        while out.count < count {
            let n = min(4 << 20, count - out.count)
            out.append(try await telegram.readPart(fileID, offset: at, count: n))
            at += UInt64(n)
        }
        return out
    }
}

/// saltline://game/<path>  ->  <path> inside SALTLINE-car-game.zip in Telegram
@MainActor final class SaltlineSchemeHandler: NSObject, WKURLSchemeHandler {
    let stream: SaltlineStream
    private var stopped = Set<ObjectIdentifier>()
    init(stream: SaltlineStream) { self.stream = stream }

    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url else { return }
        var path = url.path.isEmpty || url.path == "/" ? "index.html" : String(url.path.dropFirst())
        path = path.removingPercentEncoding ?? path
        let key = ObjectIdentifier(task)
        Task { @MainActor in
            do {
                let data = try await stream.file(path)
                guard stopped.remove(key) == nil else { return }
                let mime = UTType(filenameExtension: (path as NSString).pathExtension)?.preferredMIMEType ?? "application/octet-stream"
                task.didReceive(HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1",
                    headerFields: ["Content-Type": mime, "Content-Length": "\(data.count)", "Cache-Control": "no-store"])!)
                task.didReceive(data); task.didFinish()
            } catch is SaltlineNotFound {
                guard stopped.remove(key) == nil else { return }
                task.didReceive(HTTPURLResponse(url: url, statusCode: 404, httpVersion: "HTTP/1.1", headerFields: ["Content-Length": "0"])!)
                task.didFinish()
            } catch {
                guard stopped.remove(key) == nil else { return }
                NSLog("SALTLINE stream: %@ failed: %@", path, error.localizedDescription)
                task.didFailWithError(error)
            }
        }
    }

    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) { stopped.insert(ObjectIdentifier(task)) }
}
