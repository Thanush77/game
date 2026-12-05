// Standalone macOS public WKWebView harness. Not included in the iPhone app.
import AppKit
import Foundation
import WebKit

final class Probe: NSObject, WKScriptMessageHandler, WKScriptMessageHandlerWithReply, WKNavigationDelegate {
    var finished = false
    var result: [String: Any]?
    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?, String?) -> Void) {
        guard let request = message.body as? [String: Any],
              let count = request["count"] as? Int, count > 0, count <= 64
        else { replyHandler(nil, "Invalid native-clock batch"); return }
        replyHandler((0..<count).map { _ in ProcessInfo.processInfo.systemUptime }, nil)
    }
    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage) {
        guard let string = message.body as? String, let data = string.data(using: .utf8),
              let decoded = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
        else { result = ["passed": false, "error": "Malformed browser result"]; finished = true; return }
        result = decoded; finished = true
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        result = ["passed": false, "error": error.localizedDescription]; finished = true
    }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        result = ["passed": false, "error": error.localizedDescription]; finished = true
    }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        result = ["passed": false, "error": "WebContent process terminated"]; finished = true
    }
}

@main struct WebKitGuestCPUProbe {
    static func main() throws {
        guard CommandLine.arguments.count == 3, let url = URL(string: CommandLine.arguments[1]),
              url.host == "127.0.0.1", url.scheme == "http"
        else { throw NSError(domain: "Probe", code: 1) }
        _ = NSApplication.shared
        let probe = Probe()
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        configuration.userContentController.add(probe, name: "result")
        configuration.userContentController.addScriptMessageHandler(probe, contentWorld: .page, name: "nativeClock")
        let view = WKWebView(frame: NSRect(x: 0, y: 0, width: 800, height: 600), configuration: configuration)
        view.navigationDelegate = probe
        let window = NSWindow(contentRect: view.frame, styleMask: [.borderless], backing: .buffered, defer: false)
        window.contentView = view
        // Keep the WebContent process active without changing the user's window.
        window.alphaValue = 0
        window.orderFrontRegardless()
        let began = ProcessInfo.processInfo.systemUptime
        view.load(URLRequest(url: url))
        while !probe.finished && ProcessInfo.processInfo.systemUptime - began < 30 {
            RunLoop.main.run(until: Date(timeIntervalSinceNow: 0.05))
        }
        var result = probe.result ?? ["passed": false, "error": "Browser probe timed out"]
        result["totalHarnessSeconds"] = ProcessInfo.processInfo.systemUptime - began
        result["hostOS"] = ProcessInfo.processInfo.operatingSystemVersionString
        result["physicalIPhoneTested"] = false
        result["gtaVTested"] = false
        try JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys])
            .write(to: URL(fileURLWithPath: CommandLine.arguments[2]), options: .atomic)
        configuration.userContentController.removeScriptMessageHandler(forName: "result")
        configuration.userContentController.removeScriptMessageHandler(forName: "nativeClock", contentWorld: .page)
        window.orderOut(nil)
        print("Public WKWebView original x64 loop passed: \(result["passed"] ?? false)")
    }
}
