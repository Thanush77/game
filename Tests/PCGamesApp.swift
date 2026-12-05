// SPDX-License-Identifier: GPL-2.0-or-later
// PC Games: plays the installed Windows GTA V with the JIT-free engine. Needs
// no Mac, cable, debugger, helper app or network. The game files stay where
// the previous PC Games release imported them: Documents/Incoming/GTA5.
import SwiftUI
import Foundation
import Darwin
import UIKit

private enum PCGamesPaths {
    static var documents: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0] }
    static var gameFolder: URL { documents.appendingPathComponent("Incoming/GTA5", isDirectory: true) }
    static var runtimeReport: URL { documents.appendingPathComponent("gta-startup-runtime.json") }
    static var launchRecord: URL { documents.appendingPathComponent("pc-games-launch.json") }
    static var gameInstalled: Bool {
        FileManager.default.fileExists(atPath: gameFolder.appendingPathComponent("GTA5.exe").path)
    }
}

// Times one Play press: tap, engine start, first presented frame, end.
private final class PCGamesLaunchRecord {
    private var record: [String: Any] = [:]
    private let lock = NSLock()
    init() {
        record = ["playTappedUptime": ProcessInfo.processInfo.systemUptime,
                  "debuggerAttached": pc_probe_debugger_attached() != 0,
                  "initialThermalState": ProcessInfo.processInfo.thermalState.rawValue,
                  "buildID": Bundle.main.object(forInfoDictionaryKey: "PCGDiagnosticBuildID") as? String ?? "MISSING"]
        write()
    }
    func mark(_ key: String, _ value: Any) {
        lock.lock(); record[key] = value; lock.unlock(); write()
    }
    func secondsSincePlay() -> Double {
        lock.lock(); defer { lock.unlock() }
        return ProcessInfo.processInfo.systemUptime - (record["playTappedUptime"] as? Double ?? 0)
    }
    func recordThermalChange() {
        let state = ProcessInfo.processInfo.thermalState.rawValue
        lock.lock()
        record["thermalState"] = state
        record["maximumThermalState"] = max(state, record["maximumThermalState"] as? Int ?? record["initialThermalState"] as? Int ?? state)
        record["thermalStateChangedSeconds"] = ProcessInfo.processInfo.systemUptime - (record["playTappedUptime"] as? Double ?? 0)
        lock.unlock(); write()
    }
    private func write() {
        lock.lock(); let snapshot = record; lock.unlock()
        if let data = try? JSONSerialization.data(withJSONObject: snapshot, options: [.prettyPrinted, .sortedKeys]) {
            try? data.write(to: PCGamesPaths.launchRecord, options: .atomic)
        }
    }
}

private enum PCGamesEngine {
    // The engine runs on its own thread for the whole session and returns
    // only when the game exits or the long-session deadline ends.
    static func run(record: PCGamesLaunchRecord, gameFolder: URL = PCGamesPaths.gameFolder) -> String {
        guard let root = Bundle.main.url(forResource: "gta-startup-root", withExtension: nil),
              let nls = Bundle.main.url(forResource: "nls", withExtension: nil),
              let data = try? Data(contentsOf: root.appendingPathComponent("startup-inputs.json")),
              let manifest = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            return "The app is missing its Windows runtime files. Reinstall PC Games."
        }
        guard manifest["diagnosticBuildID"] as? String == Bundle.main.object(forInfoDictionaryKey: "PCGDiagnosticBuildID") as? String else {
            return "The Windows runtime does not match this app build. Reinstall PC Games."
        }
        guard PCGamesPaths.gameInstalled else { return "GTA V is not installed in PC Games." }
        if let ca = Bundle.main.url(forResource: "cacert", withExtension: "pem") {
            Darwin.setenv("MADEIRA_CA_BUNDLE", ca.path, 1)
        }
        let slice = manifest["sliceInstructionBudget"] as? Int ?? 10_000_000
        let timeout = manifest["diagnosticTimeoutMilliseconds"] as? Int ?? 86_400_000
        let main = (manifest["mainRelativePath"] as? String).map { URL(fileURLWithPath: $0).lastPathComponent } ?? "GTA5.exe"
        let strings = ["pc-games", root.path, nls.path, gameFolder.path, main,
                       PCGamesPaths.runtimeReport.path, String(timeout), String(slice), "split-roots"]
        let pointers: [UnsafeMutablePointer<CChar>?] = strings.map { $0.withCString { Darwin.strdup($0) } }
        defer { pointers.forEach { Darwin.free($0) } }
        guard pointers.allSatisfy({ $0 != nil }) else { return "Not enough memory to start the game." }
        var args = pointers
        record.mark("engineStartedSeconds", record.secondsSincePlay())
        let code = args.withUnsafeMutableBufferPointer { pc_gta_startup_probe(Int32($0.count), $0.baseAddress) }
        record.mark("engineReturnCode", code)
        record.mark("engineEndedSeconds", record.secondsSincePlay())
        return code == 0 ? "GTA V closed." : "GTA V stopped (code \(code))."
    }

    // The engine rewrites its progress report about once per second.
    static func framesPresented() -> Int {
        guard let data = try? Data(contentsOf: PCGamesPaths.runtimeReport),
              let report = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let processes = report["processes"] as? [[String: Any]] else { return 0 }
        return processes.reduce(0) { $0 + ($1["metalPresentCalls"] as? Int ?? 0) }
    }
}

private struct GameSurface: UIViewRepresentable {
    func makeUIView(context: Context) -> UIView {
        guard let raw = pc_jf_metal_surface_host_create() else { return UIView() }
        let view = Unmanaged<UIView>.fromOpaque(raw).takeRetainedValue()
        view.backgroundColor = .black
        return view
    }
    func updateUIView(_ uiView: UIView, context: Context) { }
}

@MainActor private final class PCGamesModel: ObservableObject {
    enum Screen { case library, playing }
    @Published var screen: Screen = .library
    @Published var loading = false
    @Published var elapsed = 0
    @Published var message: String?
    @Published var sessionUsed = false
    private var record: PCGamesLaunchRecord?
    private var engineRunning = false
    private var thermalObserver: NSObjectProtocol?
    private var startedPerformanceTest = false

    // Explicit development launch argument; ordinary launches stay in Library.
    // Refuse automated load if the device already reports thermal pressure.
    /// Development launch argument: upload the startup archives to the
    /// signed-in Telegram account without taps (progress in the status file).
    func startTelegramUploadIfRequested() {
        let everything = CommandLine.arguments.contains("--telegram-upload-all")
        guard CommandLine.arguments.contains("--telegram-upload-startup") || everything else { return }
        let account = TelegramDownloadsModel.shared
        account.connect()
        message = "Uploading to Telegram…"
        Task {
            var waited = 0
            while (account.authorization != .ready || account.savedChatID == 0) && waited < 120 {
                try? await Task.sleep(nanoseconds: 500_000_000); waited += 1
            }
            guard account.authorization == .ready else { message = "Connect Telegram first, then try again."; return }
            let store = TelegramGameStore.shared
            await store.upload(paths: everything ? store.allArchives() : TelegramGameStore.startupArchives)
            message = TelegramGameStore.shared.readyToPlay ? "Stored in Telegram." : nil
        }
    }

    private var lifecycleObservers: [NSObjectProtocol] = []
    /// Records when iOS moves the app to the background or back (a dark screen
    /// suspends the game), so a stalled test can be told apart from an engine stall.
    func observeLifecycle() {
        guard lifecycleObservers.isEmpty else { return }
        let names: [(Notification.Name, String)] = [
            (UIApplication.didBecomeActiveNotification, "active"), (UIApplication.willResignActiveNotification, "resign active"),
            (UIApplication.didEnterBackgroundNotification, "background"), (UIApplication.willEnterForegroundNotification, "foreground"),
            (UIApplication.protectedDataWillBecomeUnavailableNotification, "screen locked")]
        lifecycleObservers = names.map { name, label in
            NotificationCenter.default.addObserver(forName: name, object: nil, queue: .main) { _ in TelegramPlayTrace.note("app \(label)") }
        }
    }

    /// Continues an upload that iOS stopped (it resumes after the last finished part).
    func resumePendingUpload() {
        let store = TelegramGameStore.shared
        TelegramPlayTrace.note("launch pendingUpload=\(store.pendingUploadPaths?.count ?? 0) state=\(UIApplication.shared.applicationState.rawValue)")
        guard let paths = store.pendingUploadPaths, !paths.isEmpty,
              !CommandLine.arguments.contains("--telegram-upload-all"),
              !CommandLine.arguments.contains("--telegram-upload-startup") else { return }
        let account = TelegramDownloadsModel.shared
        account.connect()
        Task {
            var waited = 0
            while (account.authorization != .ready || account.savedChatID == 0) && waited < 120 {
                try? await Task.sleep(nanoseconds: 500_000_000); waited += 1
            }
            guard account.authorization == .ready else { return }
            await store.upload(paths: paths)
        }
    }

    func startPerformanceTestIfRequested() {
        // Feasibility probe only (launch argument): WebKit WebAssembly speed.
        if CommandLine.arguments.contains("--webassembly-probe2") { WebAssemblyProbe.shared.run(second: true); return }
        if CommandLine.arguments.contains("--webassembly-probe") { WebAssemblyProbe.shared.run(); return }
        let telegram = CommandLine.arguments.contains("--performance-test-telegram")
        guard CommandLine.arguments.contains("--performance-test") || telegram, !startedPerformanceTest else { return }
        startedPerformanceTest = true
        guard ProcessInfo.processInfo.thermalState.rawValue < ProcessInfo.ThermalState.serious.rawValue else {
            message = "Let the iPhone cool before starting the performance test."; return
        }
        guard telegram else { play(); return }
        // The signed-in Telegram session is restored from its encrypted database.
        let account = TelegramDownloadsModel.shared
        account.connect()
        Task {
            var waited = 0
            while (account.authorization != .ready || account.savedChatID == 0) && waited < 60 {
                try? await Task.sleep(nanoseconds: 500_000_000); waited += 1
            }
            playFromTelegram()
        }
    }

    /// Runs the game from the Telegram-backed copy: big archives stream from
    /// the player's Telegram storage while the game reads them.
    func playFromTelegram() {
        guard !engineRunning, !sessionUsed else { message = "Close and reopen PC Games to play again."; return }
        message = "Preparing the game from Telegram…"
        Task {
            do {
                let folder = try await TelegramGameStore.shared.preparePlay()
                message = nil
                play(folder: folder, source: "telegram")
            } catch { message = TelegramGameStore.describe(error) }
        }
    }

    func play() { play(folder: PCGamesPaths.gameFolder, source: "installed") }

    func play(folder: URL, source: String) {
        guard !engineRunning else { screen = .playing; return }
        // One game per app launch: the engine's process state is not reusable.
        guard !sessionUsed else { message = "Close and reopen PC Games to play again."; return }
        guard PCGamesPaths.gameInstalled else { message = "GTA V is not installed in PC Games."; return }
        let record = PCGamesLaunchRecord()
        self.record = record
        record.mark("gameSource", source)
        if let observer = thermalObserver { NotificationCenter.default.removeObserver(observer) }
        record.recordThermalChange()
        thermalObserver = NotificationCenter.default.addObserver(forName: ProcessInfo.thermalStateDidChangeNotification,
            object: nil, queue: .main) { _ in record.recordThermalChange() }
        engineRunning = true; sessionUsed = true; message = nil; loading = true; elapsed = 0; screen = .playing
        UIApplication.shared.isIdleTimerDisabled = true
        try? FileManager.default.removeItem(at: PCGamesPaths.runtimeReport)
        Thread.detachNewThread {
            let outcome = PCGamesEngine.run(record: record, gameFolder: folder)
            Task { @MainActor in self.finish(outcome) }
        }
        Task { await watchForFirstFrame(record) }
        if source == "telegram" { Task { await recordTelegramTraffic(record) } }
    }

    // Bytes the game pulled from Telegram, for comparing against local play.
    private func recordTelegramTraffic(_ record: PCGamesLaunchRecord) async {
        while engineRunning {
            if let stats = TelegramGameStore.shared.cacheStats() {
                record.mark("telegramFetchedBytes", Int(stats.fetched_bytes))
                record.mark("telegramFetches", Int(stats.fetches))
                record.mark("telegramFetchFailures", Int(stats.fetch_failures))
                record.mark("telegramCachedBytes", Int(stats.cached_bytes))
            }
            try? await Task.sleep(nanoseconds: 5_000_000_000)
        }
    }

    private func watchForFirstFrame(_ record: PCGamesLaunchRecord) async {
        while loading && engineRunning {
            try? await Task.sleep(nanoseconds: 500_000_000)
            elapsed = Int(record.secondsSincePlay())
            if PCGamesEngine.framesPresented() > 0 {
                record.mark("firstFrameSeconds", record.secondsSincePlay())
                loading = false
            }
        }
    }

    private func finish(_ outcome: String) {
        TelegramPlayTrace.note("engine finished: \(outcome)")
        if let observer = thermalObserver { NotificationCenter.default.removeObserver(observer); thermalObserver = nil }
        record?.recordThermalChange()
        engineRunning = false; loading = false; screen = .library
        message = outcome + " Close and reopen PC Games to play again."
        UIApplication.shared.isIdleTimerDisabled = false
    }
}

// Live upload status: percent, speed and time left, from Telegram's reports.
private struct UploadProgressView: View {
    let progress: TelegramGameStore.UploadProgress
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text("\(Int(progress.fraction * 100))%").font(.title.bold().monospacedDigit()).foregroundStyle(.white)
                Text("uploaded").foregroundStyle(.white.opacity(0.7))
            }
            ProgressView(value: progress.fraction).tint(PCGamesBrand.blue)
            Text("\(Self.size(progress.doneBytes)) of \(Self.size(progress.totalBytes))")
                .font(.subheadline.monospacedDigit()).foregroundStyle(.white.opacity(0.85))
            HStack(spacing: 16) {
                Label(progress.bytesPerSecond > 0 ? "\(Self.size(Int64(progress.bytesPerSecond)))/s" : "Measuring…", systemImage: "speedometer")
                Label(Self.duration(progress.secondsRemaining), systemImage: "clock")
            }
            .font(.subheadline.monospacedDigit()).foregroundStyle(.white.opacity(0.85))
            Text("Now uploading \(progress.file). Keep PC Games open on screen.")
                .font(.footnote).foregroundStyle(.white.opacity(0.6))
        }
    }
    static func size(_ bytes: Int64) -> String {
        ByteCountFormatter.string(fromByteCount: bytes, countStyle: .file)
    }
    static func duration(_ seconds: Double?) -> String {
        guard let seconds, seconds.isFinite else { return "Calculating time left…" }
        let total = Int(seconds.rounded())
        if total < 60 { return "Less than a minute left" }
        let hours = total / 3600, minutes = (total % 3600) / 60
        return hours > 0 ? "About \(hours) h \(minutes) min left" : "About \(minutes) min left"
    }
}

private struct LibraryView: View {
    @ObservedObject var model: PCGamesModel
    @ObservedObject private var account = TelegramDownloadsModel.shared
    @ObservedObject private var store = TelegramGameStore.shared
    @State private var showingDownloads = false
    @State private var confirmingUpload = false
    var body: some View {
        ZStack {
            PCGamesBackdrop()
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    PCGamesBrandHeader()
                    if let message = model.message {
                        Text(message).font(.footnote).foregroundStyle(.orange)
                    }
                    // Cloud games: stored in the player's Telegram, played online.
                    VStack(alignment: .leading, spacing: 10) {
                        Label("Cloud games", systemImage: "icloud").font(.title3.bold()).foregroundStyle(.white)
                        Text("Grand Theft Auto V").font(.headline).foregroundStyle(.white.opacity(0.9))
                        telegramStorage
                        Button { showingDownloads = true } label: {
                            Label("Telegram files", systemImage: "arrow.down.circle")
                        }.buttonStyle(.bordered).tint(.white)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .pcGamesGlassCard()
                }
                .padding(36)
            }
        }
        .sheet(isPresented: $showingDownloads) {
            NavigationStack { TelegramDownloadsView() }
        }
        .confirmationDialog("Store GTA V in your Telegram?", isPresented: $confirmingUpload,
                            titleVisibility: .visible) {
            Button("Whole game (about 45 GB)") { Task { await store.upload(paths: store.allArchives()) } }
            Button("Startup files only (about 1.3 GB)") { Task { await store.upload(paths: TelegramGameStore.startupArchives) } }
            Button("Cancel", role: .cancel) { }
        } message: {
            Text("Files go to your private Saved Messages, which only you can see. Keep PC Games open on Wi-Fi until it finishes; it resumes if interrupted. Your installed game stays on this iPhone.")
        }
    }

    // Your games in your private Telegram cloud.
    @ViewBuilder private var telegramStorage: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("Telegram storage").font(.headline).foregroundStyle(.white)
            if account.authorization != .ready {
                Button { showingDownloads = true } label: { Label("Connect Telegram", systemImage: "paperplane") }
                    .buttonStyle(.bordered).tint(PCGamesBrand.blue)
            } else {
                switch store.phase {
                case .uploading(let progress):
                    UploadProgressView(progress: progress)
                case .preparing:
                    ProgressView().tint(.white)
                    Text("Preparing the game from Telegram…").font(.footnote).foregroundStyle(.white.opacity(0.8))
                default:
                    if store.readyToPlay {
                        Text("Stored in Telegram: \((store.manifest?.uploadedBytes ?? 0) >> 20) MB")
                            .font(.footnote).foregroundStyle(.white.opacity(0.8))
                        Button(action: model.playFromTelegram) { Label("Play from Telegram", systemImage: "icloud.and.arrow.down") }
                            .buttonStyle(.borderedProminent).tint(PCGamesBrand.blue)
                            .disabled(!PCGamesPaths.gameInstalled || model.sessionUsed)
                    }
                    Button { confirmingUpload = true } label: {
                        Label(store.readyToPlay ? "Store more in Telegram" : "Store game in Telegram", systemImage: "icloud.and.arrow.up")
                    }
                    .buttonStyle(.bordered).tint(.white).disabled(!PCGamesPaths.gameInstalled)
                    if let done = store.finishedMessage {
                        Label(done, systemImage: "checkmark.circle.fill").font(.footnote).foregroundStyle(.green)
                    }
                    if case .failed(let reason) = store.phase {
                        Text(reason).font(.footnote).foregroundStyle(.orange)
                    }
                }
            }
        }
        .padding(.top, 6)
    }
}

private struct PlayingView: View {
    @ObservedObject var model: PCGamesModel
    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()
            GameSurface().ignoresSafeArea()
            if model.loading {
                VStack(spacing: 12) {
                    ProgressView().tint(.white)
                    Text("Loading Grand Theft Auto V… \(model.elapsed / 60):\(String(format: "%02d", model.elapsed % 60))")
                        .font(.headline).foregroundStyle(.white)
                }
                .padding(20).background(.black.opacity(0.6), in: RoundedRectangle(cornerRadius: 14))
            }
        }
        .statusBarHidden()
        .persistentSystemOverlays(.hidden)
    }
}

@main struct PCGamesApp: App {
    private enum Intro { case playing, leaving, done }
    @StateObject private var model = PCGamesModel()
    // Automated runs (performance, upload and probe flags) skip the intro.
    @State private var intro: Intro = CommandLine.arguments.dropFirst().contains { $0.hasPrefix("--") } ? .done : .playing
    var body: some Scene {
        WindowGroup {
            ZStack {
                switch model.screen {
                case .library:
                    // The library rises into place as the intro dissolves.
                    LibraryView(model: model)
                        .scaleEffect(intro == .playing ? 0.94 : 1)
                        .opacity(intro == .playing ? 0 : 1)
                        .animation(.spring(response: 0.7, dampingFraction: 0.86), value: intro)
                case .playing: PlayingView(model: model)
                }
                if intro != .done && model.screen == .library {
                    PCGamesIntroView(onExit: { intro = .leaving }, onFinish: { intro = .done })
                }
            }
            .background(Color.black.ignoresSafeArea())
            .preferredColorScheme(.dark)
            .task { model.observeLifecycle(); model.startPerformanceTestIfRequested(); model.startTelegramUploadIfRequested(); model.resumePendingUpload() }
        }
    }
}
