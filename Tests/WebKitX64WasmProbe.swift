// Isolated macOS public WKWebView harness. Offline custom-scheme assets only.
// No application/game files are touched and no device is driven by this tool.
import AppKit
import Foundation
import WebKit

final class X64WasmProbe: NSObject, WKURLSchemeHandler, WKScriptMessageHandler, WKNavigationDelegate {
    let directory: URL
    var result: [String: Any]?
    init(directory: URL) { self.directory = directory }
    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url, url.host == "local",
              ["/index.html", "/engine.js", "/windows.js", "/threads.js", "/process.js", "/tests.js", "/ntdll.dll", "/clocks.exe", "/files.exe", "/create-files.exe", "/memory.exe",
               "/modules.exe", "/math.dll", "/forward.dll", "/tls.exe", "/process.exe", "/kernel32.dll", "/kernelbase.dll",
               "/lifecycle.exe", "/lifecycle.dll", "/heap.exe", "/c_1252.nls", "/c_437.nls", "/l_intl.nls", "/nls-reference.json",
               "/threads.exe", "/suspended.exe", "/exit-thread.exe", "/deadlock.exe",
               "/rtl-threads.exe", "/rtl-suspended.exe", "/win32-threads.exe", "/win32-suspended.exe",
               "/metal.js", "/clear.js", "/startup.js", "/graphics-tests.js", "/ucrtbase.dll", "/winemetal.dll", "/metal-shader.exe",
               "/locale.nls", "/sortdefault.nls", "/normnfc.nls", "/c_20127.nls", "/apiset.bin", "/apiset-reference.json", "/gdi32.dll", "/loader.js", "/user.js", "/user-tests.js", "/d3d-device-tests.js", "/file-attribute-tests.js", "/apiset-lookup-tests.js", "/large-image-tests.js", "/module-admission-tests.js", "/image-rounding-tests.js", "/win32u.dll", "/user32.dll", "/imm32.dll", "/advapi32.dll", "/sechost.dll", "/msvcrt.dll", "/scalar-tests.js", "/scalar-float-reference.json"].contains(url.path) else {
            task.didFailWithError(NSError(domain: "X64WasmProbe", code: 1)); return
        }
        do {
            let data = try Data(contentsOf: directory.appendingPathComponent(String(url.path.dropFirst())))
            let mime = url.path.hasSuffix(".html") ? "text/html; charset=utf-8" :
                url.path.hasSuffix(".js") ? "application/javascript; charset=utf-8" : "application/octet-stream"
            let response = HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: [
                "Content-Type": mime, "Content-Length": String(data.count),
                "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp",
                "Cache-Control": "no-store"
            ])!
            task.didReceive(response); task.didReceive(data); task.didFinish()
        } catch { task.didFailWithError(error) }
    }
    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let string = message.body as? String, let data = string.data(using: .utf8),
              let decoded = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            result = ["passed": false, "error": "Malformed result"]; return
        }
        result = decoded
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        result = ["passed": false, "error": error.localizedDescription]
    }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        result = ["passed": false, "error": error.localizedDescription]
    }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        result = ["passed": false, "error": "WebContent process terminated"]
    }
}

@main struct WebKitX64WasmMain {
    static func main() throws {
        guard CommandLine.arguments.count == 3 else { throw NSError(domain: "X64WasmProbe", code: 2) }
        _ = NSApplication.shared
        let activity = ProcessInfo.processInfo.beginActivity(
            options: [.userInitiated, .latencyCritical], reason: "Windows runtime verification")
        defer { ProcessInfo.processInfo.endActivity(activity) }
        NSApplication.shared.setActivationPolicy(.regular)
        let probe = X64WasmProbe(directory: URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true))
        let config = WKWebViewConfiguration()
        let hostService = X64WasmHostService()
        config.websiteDataStore = .nonPersistent()
        config.setURLSchemeHandler(probe, forURLScheme: "engine")
        config.userContentController.add(probe, name: "result")
        config.userContentController.addScriptMessageHandler(hostService, contentWorld: .page, name: "hostService")
        let web = WKWebView(frame: NSRect(x: 0, y: 0, width: 800, height: 600), configuration: config)
        web.navigationDelegate = probe
        let window = NSWindow(contentRect: web.frame, styleMask: [.titled, .closable], backing: .buffered, defer: false)
        window.title = "Windows runtime verification"
        window.contentView = web
        window.level = .floating
        let start = ProcessInfo.processInfo.systemUptime
        DispatchQueue.main.async {
            window.makeKeyAndOrderFront(nil)
            NSApplication.shared.activate(ignoringOtherApps: true)
            web.load(URLRequest(url: URL(string: "engine://local/index.html")!))
        }
        // This is a full correctness matrix, not a game-startup deadline.
        // Slow/thermally limited Intel hosts may need more than 90 seconds;
        // each guest operation retains its own independent execution limit.
        let completionTimer = Timer(timeInterval: 0.05, repeats: true) { _ in
            if probe.result != nil || ProcessInfo.processInfo.systemUptime - start >= 180 {
                NSApplication.shared.stop(nil)
                // Wake nextEvent so stop also completes when no user event is pending.
                if let event = NSEvent.otherEvent(with: .applicationDefined, location: .zero,
                    modifierFlags: [], timestamp: 0, windowNumber: 0, context: nil,
                    subtype: 0, data1: 0, data2: 0) {
                    NSApplication.shared.postEvent(event, atStart: false)
                }
            }
        }
        RunLoop.main.add(completionTimer, forMode: .common)
        NSApplication.shared.run()
        completionTimer.invalidate()
        var result = probe.result ?? ["passed": false, "error": "Probe timeout"]
        result["harnessSeconds"] = ProcessInfo.processInfo.systemUptime - start
        result["hostOS"] = ProcessInfo.processInfo.operatingSystemVersionString
        result["physicalIPhoneTested"] = false
        result["hostWindowVisible"] = window.isVisible
        result["hostWindowUnoccluded"] = window.occlusionState.contains(.visible)
        result["hostApplicationActive"] = NSApplication.shared.isActive
        result["nativeHostServiceCalls"] = hostService.calls
        result["nativeHostServiceHandled"] = hostService.handled
        result["nativeHostServiceRejected"] = hostService.rejected
        result["ntClockRequests"] = hostService.ntClockRequests
        result["ntCounterCalls"] = hostService.ntCounterCalls
        result["ntSystemTimeCalls"] = hostService.ntSystemTimeCalls
        result["ntFileRequests"] = hostService.ntFileRequests
        result["ntFileOpens"] = hostService.ntFileOpens
        result["ntFileReads"] = hostService.ntFileReads
        result["ntFileCloses"] = hostService.ntFileCloses
        result["ntFileBytes"] = hostService.ntFileBytes
        result["ntFileLiveHandles"] = hostService.ntFileLiveHandles
        result["nativeMetalStats"] = hostService.nativeMetalStats
        try JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys])
            .write(to: URL(fileURLWithPath: CommandLine.arguments[2]), options: .atomic)
        config.userContentController.removeScriptMessageHandler(forName: "result")
        config.userContentController.removeScriptMessageHandler(forName: "hostService", contentWorld: .page)
        window.orderOut(nil)
        if result["passed"] as? Bool != true { exit(1) }
    }
}
