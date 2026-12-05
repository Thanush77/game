// Actual, read-only Windows game startup attempt on the public WK backend.
import Foundation
import SwiftUI
import UIKit
import WebKit
import CryptoKit

private enum GameBoot {
    static func note(_ stage: String) {
        let report: [String: Any] = ["stage": stage, "uptime": ProcessInfo.processInfo.systemUptime,
            "appState": UIApplication.shared.applicationState.rawValue,
            "probeBuild": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") ?? "unknown"]
        if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys]) {
            try? data.write(to: FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
                .appendingPathComponent("webkit-game-boot.json"), options: .atomic)
        }
    }
}
private final class GameAssets: NSObject, WKURLSchemeHandler {
    let folder = Bundle.main.resourceURL!.appendingPathComponent("WindowsGame")
    private let gameAccess: WebKitGameFolderAccess?
    init(gameAccess: WebKitGameFolderAccess?) { self.gameAccess = gameAccess; super.init() }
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
            if relative.hasPrefix("root/game/"), let gameAccess {
                source = gameAccess.url.appendingPathComponent(String(relative.dropFirst("root/game/".count)))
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
private final class GameService {
    let common: X64WasmHostService
    let files: WebKitGameFileService
    let gameAccess: WebKitGameFolderAccess?
    let source: String
    let setupError: String?
    init() {
        GameBoot.note("initializing game services")
        let common = X64WasmHostService()
        self.common = common
        let root = Bundle.main.resourceURL!.appendingPathComponent("WindowsGame/root")
        let bookmark = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("gta-startup-folder.bookmark")
        var access: WebKitGameFolderAccess?, host: WebKitNTFileHost?, error: String?
        do {
            if FileManager.default.fileExists(atPath: bookmark.path) {
                access = try WebKitGameFolderAccess(bookmark: Data(contentsOf: bookmark))
                let folder = access!.url
                // A placeholder directory requires the prepared cloud reader.
                // This separate local baseline must never read its sparse holes.
                guard !folder.pathComponents.contains(where: { $0.lowercased() == "cloudplay" }),
                      !FileManager.default.fileExists(atPath: folder.appendingPathComponent(".pc-games-placeholders.json").path)
                else { throw NSError(domain: "Saved folder needs the Telegram cloud reader", code: 4) }
                host = try WebKitNTFileHost(directory: root, gameDirectory: folder, fileAccessOwner: access)
            } else { host = try WebKitNTFileHost(directory: root) }
        } catch let failure { error = failure.localizedDescription; access = nil }
        gameAccess = access; setupError = error
        source = access == nil ? "bundled partial diagnostic inputs" : "user-selected local game folder"
        files = WebKitGameFileService(files: host, otherServices: common)
        GameBoot.note(error == nil ? "game file service ready" : "saved folder unavailable")
    }
    var fileStats: [String: Int] { files.statistics }
}
@MainActor private final class GameModel: NSObject, ObservableObject, WKScriptMessageHandler, WKNavigationDelegate {
    @Published var summary = "Starting the actual Windows GTA executable…"
    let web: WKWebView
    private let service = GameService()
    private var started = false, finished = false
    private var startTime: TimeInterval = 0
    private var lifecycleEvents: [[String: Any]] = []
    private var latestProgress: [String: Any] = [:]
    private var foregroundInterrupted = false
    private var droppedLifecycleEvents = 0
    private let investigationSeconds: Int = {
        let args = ProcessInfo.processInfo.arguments
        guard let at = args.firstIndex(of: "--investigate-seconds"), at + 1 < args.count,
              let seconds = Int(args[at + 1]), (60...900).contains(seconds) else { return 60 }
        return seconds
    }()
    override init() {
        GameBoot.note("creating WebKit view")
        let config = WKWebViewConfiguration(); config.websiteDataStore = .nonPersistent();config.setURLSchemeHandler(GameAssets(gameAccess: service.gameAccess), forURLScheme: "engine")
        web = WKWebView(frame: .zero, configuration: config);super.init()
        web.navigationDelegate = self;web.configuration.userContentController.add(self, name: "result")
        web.configuration.userContentController.add(self, name: "progress")
        web.configuration.userContentController.addScriptMessageHandler(service.files, contentWorld: .page, name: "hostService")
        web.configuration.userContentController.addUserScript(WKUserScript(
            source: "window.PC_GAME_INVESTIGATION_SECONDS = \(investigationSeconds);",
            injectionTime: .atDocumentStart, forMainFrameOnly: true))
        GameBoot.note("WebKit view ready")
    }
    func startWhenActive() async {
        // onAppear and UIKit activation notifications can arrive in either
        // order. A visible scene must not wait forever for a missed notification.
        for _ in 0..<300 {
            guard !started, !finished, !Task.isCancelled else { return }
            if UIApplication.shared.applicationState == .active { start(); return }
            do { try await Task.sleep(nanoseconds: 100_000_000) } catch { return }
        }
        GameBoot.note("waiting for foreground activation")
    }
    func start() {
        guard !started, UIApplication.shared.applicationState == .active else { return };started = true
        GameBoot.note("starting original game inputs")
        startTime = ProcessInfo.processInfo.systemUptime;UIApplication.shared.isIdleTimerDisabled = true
        if let error = service.setupError { finish(["error": "Saved game folder unavailable: " + error]); return }
        web.load(URLRequest(url: URL(string: "engine://local/index.html")!))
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
             name: "webkit-game-progress.json")
    }
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        if message.name == "progress", var progress = message.body as? [String: Any], let stage = progress["phase"] as? String {
            summary = stage;progress["running"] = true;latestProgress = progress
            save(progress, name: "webkit-game-progress.json");return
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
        r["gameFileSource"] = service.source;r["selectedLocalGameFolderMounted"] = service.gameAccess != nil
        r["completeInstallationIntegrityVerified"] = false
        if let data = try? JSONSerialization.data(withJSONObject: r, options: [.prettyPrinted, .sortedKeys]) {
            try? data.write(to: FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent(name), options: .atomic)
        }
    }
    private func finish(_ r: [String: Any]) {
        guard !finished else { return };finished = true;save(r, name: "webkit-game-result.json")
        summary = r["error"] as? String ?? "Actual game execution attempt completed; inspect its result."
        web.configuration.userContentController.removeScriptMessageHandler(forName: "result")
        web.configuration.userContentController.removeScriptMessageHandler(forName: "progress")
        web.configuration.userContentController.removeScriptMessageHandler(forName: "hostService", contentWorld: .page)
        web.stopLoading()
        // Removing handlers alone does not stop a running Wasm document.
        // Unload it so a completed/expired diagnostic cannot keep heating the phone.
        web.loadHTMLString("<!doctype html><title>Diagnostic finished</title>", baseURL: nil)
        UIApplication.shared.isIdleTimerDisabled = false
    }
}
private struct GameWebView: UIViewRepresentable {
    let web: WKWebView
    func makeUIView(context: Context) -> WKWebView { web }
    func updateUIView(_ view: WKWebView, context: Context) {}
}
@main struct WebKitGameDeviceApp: App {
    @StateObject private var model = GameModel()
    @Environment(\.scenePhase) private var scenePhase
    var body: some Scene { WindowGroup {
        VStack(alignment: .leading) {
            Text("Actual GTA startup").font(.title.bold());Text(model.summary)
            Text("Original executable hashes remain checked. The saved Files selection supplies local assets when available; this diagnostic does not prove gameplay or FPS.").font(.footnote)
            GameWebView(web: model.web)
        }.padding().onAppear { model.start() }
            .task(id: scenePhase) { await model.startWhenActive() }
            .onReceive(NotificationCenter.default.publisher(for: UIApplication.didBecomeActiveNotification)) { _ in model.lifecycle("active");model.start() }
            .onReceive(NotificationCenter.default.publisher(for: UIApplication.willResignActiveNotification)) { _ in model.lifecycle("inactive") }
            .onReceive(NotificationCenter.default.publisher(for: UIApplication.didEnterBackgroundNotification)) { _ in model.lifecycle("background") }
    } }
}
