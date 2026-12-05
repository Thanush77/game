// Separate diagnostic consumer of the same checked translator/test resources.
// This replaces only RuntimeDeviceProbe, never the PC Games gameplay product.
import Foundation
import SwiftUI
import UIKit
import WebKit

private final class X64WasmDeviceAssets: NSObject, WKURLSchemeHandler {
    let graphics = ProcessInfo.processInfo.arguments.contains("--wine-metal-integration")
    let shaderParsing = ProcessInfo.processInfo.arguments.contains("--wine-shader-integration")
    let windowD3D = ProcessInfo.processInfo.arguments.contains("--wine-window-d3d-integration")
    var windows: Bool { windowD3D || ProcessInfo.processInfo.arguments.contains("--wine-window-integration") }
    var d3d: Bool { shaderParsing || ProcessInfo.processInfo.arguments.contains("--wine-d3d-integration") }
    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url, url.host == "local",
              ["/index.html", "/engine.js", "/windows.js", "/threads.js", "/process.js", "/tests.js", "/ntdll.dll", "/clocks.exe", "/files.exe", "/create-files.exe", "/memory.exe",
               "/modules.exe", "/math.dll", "/forward.dll", "/tls.exe", "/process.exe", "/kernel32.dll", "/kernelbase.dll",
               "/lifecycle.exe", "/lifecycle.dll", "/heap.exe", "/c_1252.nls", "/c_437.nls", "/l_intl.nls", "/nls-reference.json",
               "/threads.exe", "/suspended.exe", "/exit-thread.exe", "/deadlock.exe",
               "/rtl-threads.exe", "/rtl-suspended.exe", "/win32-threads.exe", "/win32-suspended.exe",
               "/metal.js", "/commands.js", "/clear.js", "/startup.js", "/graphics-tests.js", "/ucrtbase.dll", "/winemetal.dll", "/metal-shader.exe",
               "/locale.nls", "/sortdefault.nls", "/normnfc.nls", "/c_20127.nls", "/apiset.bin", "/apiset-reference.json", "/gdi32.dll", "/loader.js", "/user.js", "/user-tests.js", "/d3d-device-tests.js", "/file-attribute-tests.js", "/apiset-lookup-tests.js", "/large-image-tests.js", "/module-admission-tests.js", "/image-rounding-tests.js", "/win32u.dll", "/user32.dll", "/imm32.dll", "/advapi32.dll", "/sechost.dll", "/msvcrt.dll", "/scalar-tests.js", "/scalar-float-reference.json",
               "/d3d-main.exe", "/dxgi.dll", "/d3d11.dll", "/d3d.js", "/shaders.js", "/d3d-pins.json",
               "/window-main.exe", "/callbacks.js", "/window.js", "/window-startup.js", "/window-d3d.js", "/window-pins.json"].contains(url.path),
              let folder = Bundle.main.resourceURL?.appendingPathComponent(windowD3D ? "X64WasmProbe/window-d3d" : windows ? "X64WasmProbe/window" : shaderParsing ? "X64WasmProbe/d3d-shaders" : d3d ? "X64WasmProbe/d3d" : graphics ? "X64WasmProbe/graphics" : "X64WasmProbe") else {
            task.didFailWithError(NSError(domain: "X64WasmProbe", code: 1)); return
        }
        do {
            let data = try Data(contentsOf: folder.appendingPathComponent(String(url.path.dropFirst())))
            let mime = url.path.hasSuffix(".html") ? "text/html; charset=utf-8" :
                url.path.hasSuffix(".js") ? "application/javascript; charset=utf-8" : "application/octet-stream"
            let response = HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: [
                "Content-Type": mime, "Content-Length": String(data.count),
                "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp",
                "Cache-Control": "no-store"])!
            task.didReceive(response); task.didReceive(data); task.didFinish()
        } catch { task.didFailWithError(error) }
    }
    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}
}

@MainActor final class X64WasmDeviceModel: NSObject, ObservableObject, WKScriptMessageHandler, WKNavigationDelegate {
    @Published var summary = "Checking the x64 → WebAssembly backend…"
    let web: WKWebView
    private let hostService = X64WasmHostService()
    private var started = false
    private var startTime: TimeInterval = 0
    let graphics = ProcessInfo.processInfo.arguments.contains("--wine-metal-integration")
    let shaderParsing = ProcessInfo.processInfo.arguments.contains("--wine-shader-integration")
    let windowD3D = ProcessInfo.processInfo.arguments.contains("--wine-window-d3d-integration")
    var windows: Bool { windowD3D || ProcessInfo.processInfo.arguments.contains("--wine-window-integration") }
    var d3d: Bool { shaderParsing || ProcessInfo.processInfo.arguments.contains("--wine-d3d-integration") }
    override init() {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.setURLSchemeHandler(X64WasmDeviceAssets(), forURLScheme: "engine")
        web = WKWebView(frame: .zero, configuration: config)
        super.init()
        web.configuration.userContentController.add(self, name: "result")
        web.configuration.userContentController.addScriptMessageHandler(hostService, contentWorld: .page, name: "hostService")
        web.navigationDelegate = self
    }
    func start() {
        guard !started, UIApplication.shared.applicationState == .active else { return }; started = true
        UIApplication.shared.isIdleTimerDisabled = true
        startTime = ProcessInfo.processInfo.systemUptime
        // Same offline custom scheme as the qualified host harness.
        guard let folder = Bundle.main.resourceURL?.appendingPathComponent(windowD3D ? "X64WasmProbe/window-d3d" : windows ? "X64WasmProbe/window" : shaderParsing ? "X64WasmProbe/d3d-shaders" : d3d ? "X64WasmProbe/d3d" : graphics ? "X64WasmProbe/graphics" : "X64WasmProbe"),
              FileManager.default.fileExists(atPath: folder.appendingPathComponent("index.html").path) else {
            finish(["passed": false, "error": "Missing fixture assets"]); return
        }
        web.load(URLRequest(url: URL(string: "engine://local/index.html")!))
        Task { [weak self] in
            try? await Task.sleep(nanoseconds: self?.d3d == true || self?.windows == true ? 120_000_000_000 : 90_000_000_000)
            guard let self, self.summary.hasPrefix("Checking") else { return }
            self.finish(["passed": false, "error": "Foreground probe timed out"])
        }
    }
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let string = message.body as? String,
              let result = try? JSONSerialization.jsonObject(with: Data(string.utf8)) as? [String: Any] else {
            finish(["passed": false, "error": "Malformed test result"]); return
        }
        finish(result)
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        finish(["passed": false, "error": error.localizedDescription])
    }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        finish(["passed": false, "error": error.localizedDescription])
    }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        finish(["passed": false, "error": "WebContent process terminated"])
    }
    private func finish(_ input: [String: Any]) {
        guard summary.hasPrefix("Checking") else { return }
        var report = input
        report["physicalIPhoneTested"] = true
        report["hostOS"] = ProcessInfo.processInfo.operatingSystemVersionString
        report["harnessSeconds"] = ProcessInfo.processInfo.systemUptime - startTime
        report["thermalState"] = ProcessInfo.processInfo.thermalState.rawValue
        report["appState"] = UIApplication.shared.applicationState.rawValue
        report["gtaVTested"] = false
        report["windowsIntegrated"] = false
        report["nativeHostServiceCalls"] = hostService.calls
        report["nativeHostServiceHandled"] = hostService.handled
        report["nativeHostServiceRejected"] = hostService.rejected
        report["ntClockRequests"] = hostService.ntClockRequests
        report["ntCounterCalls"] = hostService.ntCounterCalls
        report["ntSystemTimeCalls"] = hostService.ntSystemTimeCalls
        report["ntFileRequests"] = hostService.ntFileRequests
        report["ntFileOpens"] = hostService.ntFileOpens
        report["ntFileReads"] = hostService.ntFileReads
        report["ntFileCloses"] = hostService.ntFileCloses
        report["ntFileBytes"] = hostService.ntFileBytes
        report["ntFileLiveHandles"] = hostService.ntFileLiveHandles
        report["nativeMetalStats"] = hostService.nativeMetalStats
        report["nativeShaderStats"] = hostService.nativeShaderStats
        report["probeBuild"] = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion")
        report["engineSHA256"] = Bundle.main.object(forInfoDictionaryKey: "X64WasmEngineSHA256")
        report["hostValidationSHA256"] = Bundle.main.object(forInfoDictionaryKey: "X64WasmHostValidationSHA256")
        do {
            let data = try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys])
            let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            try data.write(to: documents.appendingPathComponent(windowD3D ? "webkit-window-d3d-result.json" : windows ? "webkit-windows-result.json" : shaderParsing ? "webkit-d3d-shaders-result.json" : d3d ? "webkit-d3d-result.json" : graphics ? "webkit-wine-metal-result.json" : "webkit-x64-wasm-result.json"), options: .atomic)
            summary = report["passed"] as? Bool == true ? (windowD3D ? "Original Wine window and D3D textured readback passed together." : windows ? "Original USER32 window created, messaged and destroyed." : d3d ? "Original D3D11 device created and released." : "Passed \(report["checks"] ?? 0) checks. \(graphics ? "Wine/Metal integration." : "Windows component suite.")") :
                "Test failed. Evidence saved for diagnosis."
        } catch { summary = "Could not save test evidence: \(error.localizedDescription)" }
        web.configuration.userContentController.removeScriptMessageHandler(forName: "result")
        web.configuration.userContentController.removeScriptMessageHandler(forName: "hostService", contentWorld: .page)
        UIApplication.shared.isIdleTimerDisabled = false
    }
}

private struct X64WasmDeviceView: UIViewRepresentable {
    let web: WKWebView
    func makeUIView(context: Context) -> WKWebView { web }
    func updateUIView(_ view: WKWebView, context: Context) {}
}

@main struct X64WasmDeviceApp: App {
    @StateObject private var model = X64WasmDeviceModel()
    var body: some Scene {
        WindowGroup {
            VStack(alignment: .leading, spacing: 16) {
                Text("WebKit x64 Translator").font(.title.bold())
                Text(model.summary)
                Text("Runtime compatibility diagnostic. This does not start GTA or qualify gameplay performance.").font(.footnote)
                X64WasmDeviceView(web: model.web)
            }.padding().onAppear { model.start() }
                .onReceive(NotificationCenter.default.publisher(for: UIApplication.didBecomeActiveNotification)) { _ in model.start() }
        }
    }
}
