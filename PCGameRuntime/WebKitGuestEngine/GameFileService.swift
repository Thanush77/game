// Read-only file transport shared by the real game consumer and cloud sessions.
// The file host and its cloud lease outlive every request queued here. No lock
// is held while a cloud download needs the main actor to process TDLib updates.
import Foundation
@preconcurrency import WebKit

final class WebKitGameFileService: NSObject, WKScriptMessageHandlerWithReply {
    private let files: WebKitNTFileHost?
    private let otherServices: WKScriptMessageHandlerWithReply
    private let queue = DispatchQueue(label: "local.WebKitGameFiles")
    private let statsLock = NSLock()
    private var lastStats: [String: Int]

    init(files: WebKitNTFileHost?, otherServices: WKScriptMessageHandlerWithReply) {
        self.files = files; self.otherServices = otherServices
        lastStats = Self.snapshot(files)
        super.init()
    }
    private static func snapshot(_ files: WebKitNTFileHost?) -> [String: Int] {
        ["requests": files?.requests ?? 0, "opens": files?.opens ?? 0,
         "reads": files?.reads ?? 0, "closes": files?.closes ?? 0,
         "bytes": files?.bytesRead ?? 0, "liveHandles": files?.liveHandles ?? -1,
         "maximumOpenFiles": files?.maximumOpenFiles ?? 0,
         "peakHandles": files?.peakHandles ?? 0, "handleLimitFailures": files?.handleLimitFailures ?? 0,
         "informationQueries": files?.informationQueries ?? 0,
         "positionChanges": files?.positionChanges ?? 0,
         "directoryQueries": files?.directoryQueries ?? 0,
         "cloudReadCalls": files?.preparationCalls ?? 0,
         "cloudReadFailures": files?.preparationFailures ?? 0]
    }
    // A progress display reads a cached snapshot, never queue.sync. Waiting
    // for a network read on the main actor would deadlock its download client.
    var statistics: [String: Int] {
        statsLock.lock(); defer { statsLock.unlock() }; return lastStats
    }
    private func publishStatistics() {
        let value = Self.snapshot(files)
        statsLock.lock(); lastStats = value; statsLock.unlock()
    }
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?, String?) -> Void) {
        guard message.frameInfo.isMainFrame,
              message.frameInfo.request.url?.scheme == "engine",
              message.frameInfo.request.url?.host == "local",
              let request = message.body as? [String: Any], request["version"] as? Int == 1,
              let id = request["id"] as? Int, id > 0,
              ["syscall", "wine-nt"].contains(request["kind"] as? String ?? ""),
              let state = request["state"] as? [String: Any],
              let words = state["registers"] as? [String], words.count == 16,
              words.allSatisfy({ $0.count == 16 && $0.allSatisfy({ "0123456789abcdef".contains($0) }) }),
              let number = UInt64(words[0], radix: 16) else {
            replyHandler(nil, "Malformed owned game request"); return
        }
        guard [UInt64(6), 15, 17,39, 51,53, 61, 85,190].contains(number) else {
            otherServices.userContentController(controller, didReceive: message, replyHandler: replyHandler); return
        }
        guard let files else { replyHandler(nil, "Owned game file root unavailable"); return }
        let registers = words.map { UInt64($0, radix: 16)! }
        queue.async {
            do {
                let response = try files.handle(request, registers: registers)
                self.publishStatistics()
                DispatchQueue.main.async { replyHandler(response, nil) }
            } catch {
                self.publishStatistics()
                DispatchQueue.main.async { replyHandler(nil, "Malformed game file request") }
            }
        }
    }
}
