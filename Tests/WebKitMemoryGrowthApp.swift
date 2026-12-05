// Isolated public-API WebKit memory probe. No game or native execution helper.
import Foundation
import SwiftUI
import WebKit
#if os(iOS)
import UIKit
#else
import AppKit
#endif

final class MemoryGrowthController: NSObject, ObservableObject, WKURLSchemeHandler, WKScriptMessageHandler, WKNavigationDelegate {
    @Published var status = "Waiting for the memory experiment"
    private(set) var web: WKWebView!
    let directory: URL
    let output: URL
    let mode: String
    var started = false
    var finished = false
    var result: [String: Any]?
    var foregroundInterrupted = false
    init(directory: URL, output: URL, mode: String) {
        self.directory = directory; self.output = output; self.mode = mode
        super.init()
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.setURLSchemeHandler(self, forURLScheme: "engine")
        config.userContentController.add(self, name: "progress")
        config.userContentController.add(self, name: "result")
        web = WKWebView(frame: .zero, configuration: config)
        web.navigationDelegate = self
    }
    func start() {
        guard !started else { return }; started = true
        #if os(iOS)
        UIApplication.shared.isIdleTimerDisabled = true
        #endif
        web.load(URLRequest(url: URL(string: "engine://local/index.html?mode=" + mode)!))
    }
    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url, url.host == "local", url.scheme == "engine",
              ["/index.html", "/engine.js", "/probe.js"].contains(url.path) else {
            task.didFailWithError(NSError(domain: "MemoryGrowth", code: 1)); return
        }
        do {
            let data = try Data(contentsOf: directory.appendingPathComponent(String(url.path.dropFirst())))
            let mime = url.path.hasSuffix(".js") ? "application/javascript" : "text/html; charset=utf-8"
            task.didReceive(HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: [
                "Content-Type": mime, "Content-Length": String(data.count), "Cache-Control": "no-store",
                "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp"
            ])!)
            task.didReceive(data); task.didFinish()
        } catch { task.didFailWithError(error) }
    }
    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}
    func save(_ value: [String: Any], progress: Bool) {
        var record = value
        #if os(iOS) && !targetEnvironment(simulator)
        record["physicalIPhoneTested"] = true
        #else
        record["physicalIPhoneTested"] = false
        #endif
        record["osVersion"] = ProcessInfo.processInfo.operatingSystemVersionString
        record["probeBuild"] = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") ?? "mac"
        record["foregroundInterrupted"] = foregroundInterrupted
        record["debuggerAttachedByHarness"] = false
        record["processFootprintMeasured"] = false
        if let data = try? JSONSerialization.data(withJSONObject: record, options: [.prettyPrinted, .sortedKeys]) {
            let path = progress ? output.deletingLastPathComponent().appendingPathComponent("memory-growth-progress.json") : output
            try? data.write(to: path, options: .atomic)
        }
        if !progress { result = record }
    }
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let string = message.body as? String,
              let data = string.data(using: .utf8),
              let value = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return }
        if message.name == "progress" {
            status = value["phase"] as? String ?? "Measuring"; save(value, progress: true)
        } else { finish(value) }
    }
    func finish(_ value: [String: Any]) {
        guard !finished else { return }; finished = true
        save(value, progress: false); status = "Memory experiment: " + (value["status"] as? String ?? "failed")
        #if os(iOS)
        UIApplication.shared.isIdleTimerDisabled = false
        #endif
        web.loadHTMLString("<p>Memory experiment finished. No game was run.</p>", baseURL: nil)
    }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        finish(["status": "terminated", "error": "WebContent terminated; consult external memory logs", "gtaTested": false])
    }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        finish(["status": "failed", "error": error.localizedDescription, "gtaTested": false])
    }
}

#if os(iOS)
struct MemoryWeb: UIViewRepresentable {
    let controller: MemoryGrowthController
    func makeUIView(context: Context) -> WKWebView { controller.web }
    func updateUIView(_ view: WKWebView, context: Context) {}
}
@main struct MemoryGrowthApp: App {
    @Environment(\.scenePhase) private var scenePhase
    @StateObject private var controller = MemoryGrowthController(
        directory: Bundle.main.resourceURL!.appendingPathComponent("MemoryProbe"),
        output: FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("memory-growth-result.json"),
        mode: CommandLine.arguments.contains("--shared") ? "shared" : "nonshared")
    var body: some Scene {
        WindowGroup {
            VStack {
                Text("Controlled WebAssembly memory experiment").font(.headline)
                Text(controller.status).padding()
                MemoryWeb(controller: controller)
            }
            .onAppear { if UIApplication.shared.applicationState == .active { controller.start() } }
            .onChange(of: scenePhase) { phase in
                if phase == .active { controller.start() }
                else if controller.started && !controller.finished { controller.foregroundInterrupted = true }
            }
        }
    }
}
#else
@main struct MemoryGrowthMain {
    static func main() throws {
        guard CommandLine.arguments.count >= 3 else { throw NSError(domain: "MemoryGrowth", code: 2) }
        _ = NSApplication.shared
        NSApplication.shared.setActivationPolicy(.regular)
        let controller = MemoryGrowthController(directory: URL(fileURLWithPath: CommandLine.arguments[1]),
            output: URL(fileURLWithPath: CommandLine.arguments[2]),
            mode: CommandLine.arguments.contains("--shared") ? "shared" : "nonshared")
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 700, height: 400),
            styleMask: [.titled, .closable], backing: .buffered, defer: false)
        window.title = "Controlled memory growth"; window.contentView = controller.web
        window.makeKeyAndOrderFront(nil); NSApplication.shared.activate(ignoringOtherApps: true)
        let started = ProcessInfo.processInfo.systemUptime
        controller.start()
        while controller.result == nil && ProcessInfo.processInfo.systemUptime-started < 120 {
            RunLoop.main.run(until: Date(timeIntervalSinceNow: 0.05))
        }
        if controller.result == nil { controller.finish(["status": "timeout", "gtaTested": false]) }
        window.orderOut(nil)
    }
}
#endif
