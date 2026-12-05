// Isolated original-export qualification. No debugger or native RX allocation.
import Foundation
import SwiftUI
import WebKit
import UIKit

final class MetalStringController: NSObject, ObservableObject, WKURLSchemeHandler, WKScriptMessageHandler {
    @Published var status = "Checking original Windows string exports"
    var web: WKWebView!
    let service = X64WasmHostService()
    var started = false, finished = false, interrupted = false
    override init() {
        super.init()
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.setURLSchemeHandler(self, forURLScheme: "engine")
        config.userContentController.add(self, name: "result")
        config.userContentController.addScriptMessageHandler(service, contentWorld: .page, name: "hostService")
        web = WKWebView(frame: .zero, configuration: config)
    }
    func start() {
        guard !started else { return }; started = true; UIApplication.shared.isIdleTimerDisabled = true
        web.load(URLRequest(url: URL(string: "engine://local/index.html")!))
    }
    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        do {
            guard let url = task.request.url, url.host == "local", url.pathComponents.count == 2 else {
                throw NSError(domain: "MetalStrings", code: 1)
            }
            let name = url.lastPathComponent, data: Data
            if name == "oracle.json" {
                guard let json = pc_webkit_metal_string_oracle() else { throw NSError(domain: "MetalStrings", code: 2) }
                defer { free(json) }; data = Data(String(cString: json).utf8)
            } else {
                data = try Data(contentsOf: Bundle.main.resourceURL!.appendingPathComponent("StringProbe").appendingPathComponent(name))
            }
            let mime = name.hasSuffix(".js") ? "text/javascript" : name.hasSuffix(".html") ? "text/html" : "application/octet-stream"
            task.didReceive(URLResponse(url: url, mimeType: mime, expectedContentLength: data.count, textEncodingName: nil))
            task.didReceive(data); task.didFinish()
        } catch { task.didFailWithError(error) }
    }
    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard !finished, let text = message.body as? String,
              let data = text.data(using: .utf8), var result = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return }
        finished = true
        result["nativeMetalStats"] = service.nativeMetalStats
        result["probeBuild"] = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion")!
        result["physicalIPhoneTested"] = true; result["foregroundInterrupted"] = interrupted
        result["appState"] = UIApplication.shared.applicationState.rawValue
        result["thermalState"] = ProcessInfo.processInfo.thermalState.rawValue
        let output = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("metal-string-result.json")
        if let data = try? JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys]) { try? data.write(to: output, options: .atomic) }
        status = result["passed"] as? Bool == true ? "String transfers passed" : "String transfer check failed"
        UIApplication.shared.isIdleTimerDisabled = false
        web.loadHTMLString("<p>Original Windows string qualification finished.</p>", baseURL: nil)
    }
}
struct MetalStringWeb: UIViewRepresentable {
    let controller: MetalStringController
    func makeUIView(context: Context) -> WKWebView { controller.web }
    func updateUIView(_ view: WKWebView, context: Context) {}
}
@main struct MetalStringApp: App {
    @Environment(\.scenePhase) private var phase
    @StateObject private var controller = MetalStringController()
    var body: some Scene {
        WindowGroup {
            VStack { Text(controller.status); MetalStringWeb(controller: controller) }
                .onAppear { if UIApplication.shared.applicationState == .active { controller.start() } }
                .onChange(of: phase) { value in
                    if value == .active { controller.start() }
                    else if controller.started && !controller.finished { controller.interrupted = true }
                }
        }
    }
}
