// HALLOW owns this session from its actual Play action. Guest execution uses
// public WebKit APIs; files, services and the page share one bounded lifetime.
#if PC_WEBKIT_GAME_MAIN
import Foundation
import SwiftUI
import UIKit
import WebKit
import CryptoKit

private enum HallowWebKitBoot {
    static func note(_ stage: String) {
        let report: [String: Any] = ["stage": stage, "uptime": ProcessInfo.processInfo.systemUptime,
            "appState": UIApplication.shared.applicationState.rawValue,
            "probeBuild": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") ?? "unknown"]
        if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys]) {
            try? data.write(to: FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
                .appendingPathComponent("hallow-webkit-game-boot.json"), options: .atomic)
        }
    }
}
private final class HallowWebKitAssets: NSObject, WKURLSchemeHandler {
    let folder = Bundle.main.resourceURL!.appendingPathComponent("WindowsGame")
    private let gameFolder: URL
    init(gameFolder: URL) { self.gameFolder = gameFolder; super.init() }
    private var records: [String: [String: String]] {
        guard let data = try? Data(contentsOf: folder.appendingPathComponent("game-inputs.json")),
              let object = try? JSONSerialization.jsonObject(with: data) as? [String: [String: String]] else { return [:] }
        return object
    }
    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url, url.host == "local", url.scheme == "engine",
              let record = records[String(url.path.dropFirst())], let relative = record["relative"], let expected = record["sha256"],
              !relative.hasPrefix("/"), relative.split(separator: "/").allSatisfy({ $0 != ".." && $0 != "." }) else {
            task.didFailWithError(NSError(domain: "Unknown owned game resource", code: 1)); return
        }
        do {
            let source: URL
            if relative.hasPrefix("root/game/") {
                source = gameFolder.appendingPathComponent(String(relative.dropFirst("root/game/".count)))
            } else { source = folder.appendingPathComponent(relative) }
            let size = try source.resourceValues(forKeys: [.fileSizeKey]).fileSize
            guard let size, (0...128 * 1024 * 1024).contains(size) else { throw NSError(domain: "Oversized game input", code: 3) }
            let data = try Data(contentsOf: source), hash = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
            guard hash == expected else { throw NSError(domain: "Original game resource changed", code: 2) }
            let mime = url.path.hasSuffix(".html") ? "text/html; charset=utf-8" : url.path.hasSuffix(".js") ? "application/javascript; charset=utf-8" : "application/octet-stream"
            task.didReceive(HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: ["Content-Type": mime, "Content-Length": String(data.count), "Cache-Control": "no-store"])!)
            task.didReceive(data); task.didFinish()
        } catch { task.didFailWithError(error) }
    }
    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}
}
@MainActor final class HallowWebKitServices {
    let common: X64WasmHostService
    let surface: UIView?
    let files: WebKitGameFileService
    let gameFolder: URL
    let fileSource: String
    private let accessOwner: AnyObject?
    init(gameFolder: URL, fileHost: WebKitNTFileHost, fileSource: String, accessOwner: AnyObject? = nil) {
        // Establish this session's UIKit owner before the service captures its
        // native surface capability. No previous session's host is borrowed.
        if let view = pc_jf_metal_surface_host_create() {
            surface = Unmanaged<UIView>.fromOpaque(view).takeRetainedValue()
        } else { surface = nil }
        let common = X64WasmHostService();self.common = common
        self.gameFolder = gameFolder; self.fileSource = fileSource; self.accessOwner = accessOwner
        files = WebKitGameFileService(files: fileHost, otherServices: common)
    }
    var fileStats: [String: Int] { files.statistics }
}

@MainActor final class HallowWebKitSession: NSObject, ObservableObject, Identifiable, WKScriptMessageHandler, WKNavigationDelegate {
    let id = UUID()
    var onFinished: (([String: Any]) -> Void)?
    var onProgress: ((String) -> Void)?
    @Published private(set) var ended = false
    @Published var summary = "Starting the actual Windows GTA executable…"
    @Published private(set) var hasPresentedFrame = false
    let web: WKWebView
    let surface: UIView?
    private let service: HallowWebKitServices
    private let playUptime: TimeInterval
    private var started = false, finished = false
    private var startTime: TimeInterval = 0
    private var lifecycleEvents: [[String: Any]] = []
    private var latestProgress: [String: Any] = [:]
    private var foregroundInterrupted = false
    private var droppedLifecycleEvents = 0
    private let investigationSeconds: Int = {
        let args = ProcessInfo.processInfo.arguments
        guard let at = args.firstIndex(of: "--investigate-seconds"), at + 1 < args.count,
              let seconds = Int(args[at + 1]), (60...900).contains(seconds) else { return 300 }
        return seconds
    }()
    init(service: HallowWebKitServices, playUptime: TimeInterval) {
        self.service = service; self.playUptime = playUptime
        surface = service.surface
        HallowWebKitBoot.note("creating WebKit view")
        let config = WKWebViewConfiguration(); config.websiteDataStore = .nonPersistent();config.setURLSchemeHandler(HallowWebKitAssets(gameFolder: service.gameFolder), forURLScheme: "engine")
        web = WKWebView(frame: .zero, configuration: config);super.init()
        web.isOpaque = false;web.backgroundColor = .clear;web.scrollView.backgroundColor = .clear
        web.configuration.userContentController.addUserScript(WKUserScript(source: "document.addEventListener(\"DOMContentLoaded\",()=>{document.body.style.background=\"transparent\";document.body.style.color=\"white\";document.getElementById(\"stage\").style.display=\"none\";});", injectionTime: .atDocumentStart, forMainFrameOnly: true))
        web.navigationDelegate = self;web.configuration.userContentController.add(self, name: "result")
        web.configuration.userContentController.add(self, name: "progress")
        web.configuration.userContentController.addScriptMessageHandler(service.files, contentWorld: .page, name: "hostService")
        web.configuration.userContentController.addUserScript(WKUserScript(
            source: "window.PC_GAME_INVESTIGATION_SECONDS = \(investigationSeconds); window.PC_GAME_PHYSICAL_MEMORY_BYTES = \(ProcessInfo.processInfo.physicalMemory); window.PC_GAME_PROCESSOR_COUNT = \(min(8, max(1, ProcessInfo.processInfo.activeProcessorCount)));",
            injectionTime: .atDocumentStart, forMainFrameOnly: true))
        HallowWebKitBoot.note("WebKit view ready")
    }
    func startWhenActive() async {
        // onAppear and UIKit activation notifications can arrive in either
        // order. A visible scene must not wait forever for a missed notification.
        for _ in 0..<300 {
            guard !started, !finished, !Task.isCancelled else { return }
            if UIApplication.shared.applicationState == .active { start(); return }
            do { try await Task.sleep(nanoseconds: 100_000_000) } catch { return }
        }
        HallowWebKitBoot.note("waiting for foreground activation")
    }
    func start() {
        guard !started, UIApplication.shared.applicationState == .active else { return };started = true
        HallowWebKitBoot.note("starting original game inputs")
        guard surface != nil else { finish(["error": "Native Metal display surface is unavailable"]);return }
        startTime = ProcessInfo.processInfo.systemUptime;UIApplication.shared.isIdleTimerDisabled = true
        web.load(URLRequest(url: URL(string: "engine://local/index.html")!))
        Task { [weak self] in
            while let self, !self.finished, !Task.isCancelled {
                if pc_jf_metal_surface_presented_count() > 0 { self.hasPresentedFrame = true;return }
                do { try await Task.sleep(nanoseconds: 250_000_000) } catch { return }
            }
        }
        let deadlineSeconds = max(180, investigationSeconds + 120)
        Task { [weak self] in
            try? await Task.sleep(nanoseconds: UInt64(deadlineSeconds) * 1_000_000_000)
            guard let self, !self.finished else { return };self.finish(["error": "Actual game startup attempt exceeded its foreground deadline"])
        }
    }
    func lifecycle(_ name: String) {
        guard started, !finished else { return }
        if name != "active" { foregroundInterrupted = true }
        if lifecycleEvents.count == 64 { lifecycleEvents.removeFirst(); droppedLifecycleEvents += 1 }
        lifecycleEvents.append(["event": name, "harnessSeconds": ProcessInfo.processInfo.systemUptime-startTime,
                                "appState": UIApplication.shared.applicationState.rawValue])
        // Persist the transition before iOS suspends WebContent. Otherwise a
        // stale heartbeat still says "active" while another app is visible.
        save(latestProgress.merging(["running": true, "lifecycleTransition": name]) { _, new in new },
             name: "hallow-webkit-game-progress.json")
    }
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        if message.name == "progress", var progress = message.body as? [String: Any], let stage = progress["phase"] as? String {
            summary = stage;onProgress?(stage);progress["running"] = true;latestProgress = progress
            save(progress, name: "hallow-webkit-game-progress.json");return
        }
        guard let string = message.body as? String, let r = try? JSONSerialization.jsonObject(with: Data(string.utf8)) as? [String: Any] else { finish(["error": "Malformed game result"]);return }
        finish(r)
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { finish(["error": error.localizedDescription]) }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { finish(["error": error.localizedDescription]) }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { finish(["error": "Game WebContent process terminated"]) }
    private func save(_ input: [String: Any], name: String) {
        var r = input;r["physicalIPhoneTested"] = true;r["probeBuild"] = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion")
        r["engineSHA256"] = Bundle.main.object(forInfoDictionaryKey: "X64WasmEngineSHA256");r["harnessSeconds"] = ProcessInfo.processInfo.systemUptime-startTime
        r["appState"] = UIApplication.shared.applicationState.rawValue;r["thermalState"] = ProcessInfo.processInfo.thermalState.rawValue
        r["foregroundInterrupted"] = foregroundInterrupted;r["lifecycleEvents"] = lifecycleEvents;r["droppedLifecycleEvents"] = droppedLifecycleEvents
        r["investigationSeconds"] = investigationSeconds;r["startupAcceptanceTargetSeconds"] = 60
        r["nativeMetalStats"] = service.common.nativeMetalStats;r["nativeShaderStats"] = service.common.nativeShaderStats;r["nativeGameFileStats"] = service.fileStats
        r["nativeCompositorPresentedCount"] = pc_jf_metal_surface_presented_count()
        r["gameFileSource"] = service.fileSource;r["selectedLocalGameFolderMounted"] = service.fileSource == "local"
        r["completeInstallationIntegrityVerified"] = false
        r["bundleIdentifier"] = Bundle.main.bundleIdentifier ?? ""
        r["trigger"] = "HALLOW PLAY"
        r["sessionID"] = id.uuidString
        r["secondsAfterPlay"] = ProcessInfo.processInfo.systemUptime - playUptime
        r["engineSHA256"] = Bundle.main.object(forInfoDictionaryKey: "X64WasmEngineSHA256")
        if let data = try? JSONSerialization.data(withJSONObject: r, options: [.prettyPrinted, .sortedKeys]) {
            try? data.write(to: FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent(name), options: .atomic)
        }
    }
    private func finish(_ r: [String: Any]) {
        guard !finished else { return };finished = true;ended = true;save(r, name: "hallow-webkit-game-result.json")
        summary = r["error"] as? String ?? "Actual game execution attempt completed; inspect its result."
        web.configuration.userContentController.removeScriptMessageHandler(forName: "result")
        web.configuration.userContentController.removeScriptMessageHandler(forName: "progress")
        web.configuration.userContentController.removeScriptMessageHandler(forName: "hostService", contentWorld: .page)
        web.stopLoading()
        // Removing handlers alone does not stop a running Wasm document.
        // Unload it so a completed/expired diagnostic cannot keep heating the phone.
        web.loadHTMLString("<!doctype html><title>Diagnostic finished</title>", baseURL: nil)
        UIApplication.shared.isIdleTimerDisabled = false
        onFinished?(r)
    }
    func stop() { finish(["cancelled": true, "gameplayQualified": false, "fpsQualified": false]) }
}
struct HallowWebKitView: UIViewRepresentable {
    let web: WKWebView
    func makeUIView(context: Context) -> WKWebView { web }
    func updateUIView(_ view: WKWebView, context: Context) {}
}
struct HallowMetalSurfaceView: UIViewRepresentable {
    let surface: UIView
    func makeUIView(context: Context) -> UIView { surface }
    func updateUIView(_ view: UIView, context: Context) {}
}

struct HallowWebKitGameView: View {
    @ObservedObject var session: HallowWebKitSession
    var close: () -> Void
    @Environment(\.scenePhase) private var scenePhase
    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()
            if let surface = session.surface { HallowMetalSurfaceView(surface: surface).ignoresSafeArea() }
            // Keep the transparent WebKit view visible for foreground guest
            // execution; native Metal pixels are composited below it.
            HallowWebKitView(web: session.web).ignoresSafeArea().allowsHitTesting(false)
            VStack(spacing: 14) {
                Spacer()
                if session.ended {
                    Text("Game session ended").font(.headline)
                    Text(session.summary).font(.caption).multilineTextAlignment(.center).lineLimit(5)
                } else if !session.hasPresentedFrame {
                    ProgressView().tint(.white)
                    Text("Starting GTA V…").font(.headline)
                }
                Spacer()
                Button(session.ended ? "BACK TO LIBRARY" : "CANCEL") { close() }
                    .buttonStyle(.bordered).padding(.bottom, 12)
            }.padding(24).foregroundStyle(.white)
        }.task { await session.startWhenActive() }
         .onChange(of: scenePhase) { _, phase in session.lifecycle(phase == .active ? "active" : "inactive") }
         .onDisappear { session.stop() }
    }
}
#endif
