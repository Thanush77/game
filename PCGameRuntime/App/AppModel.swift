import SwiftUI
import Metal
import OSLog
import GameController
import RuntimeCore

@MainActor
final class AppModel: ObservableObject {
    @Published var container: GameContainer?
    @Published var status: GameStatus = .notInstalled
    @Published var stage = "idle"
    @Published var lastError: RuntimeFailure?
    @Published var busy = false
    @Published var launchPreparing = false
    @Published var waitingForMacPreparation = false
    @Published var launchMessage = ""
    @Published var canCancelLaunch = false
    @Published var canResumeGame = false
#if PC_JSNOW_NATIVE_MAIN
    @Published var nativeSession: HallowNativeSession?
    var nativeLaunchTask: Task<Void, Never>?
#endif
#if PC_WEBKIT_GAME_MAIN
    @Published var webKitSession: HallowWebKitSession?
    var webKitLaunchTask: Task<Void, Never>?
#endif
    @Published var jitScriptBase64: String?
    @Published var progress: ImportProgress?
    @Published var metalResult: MetalTestResult?
    @Published var metrics = HostMetrics.sample()
    @Published var copyFiles = UserDefaults.standard.object(forKey: "copyFiles") as? Bool ?? true {
        didSet { UserDefaults.standard.set(copyFiles, forKey: "copyFiles") }
    }
    @Published var showMetrics = UserDefaults.standard.bool(forKey: "showMetrics") {
        didSet { UserDefaults.standard.set(showMetrics, forKey: "showMetrics") }
    }
    let store: ContainerStore
    let controller = ControllerMonitor()
    let metalDevice = MTLCreateSystemDefaultDevice()?.name ?? "Unavailable"
    private let logger = Logger(subsystem: "local.PCGameRuntime", category: "runtime")
    private var events: [DiagnosticEvent] = []
    private var importTask: Task<Void, Never>?
    private var nativeConformanceStarted = false
    private var transferActionsStarted = false
    @Published var usbTransferAvailable = false
    private let launchID = UUID().uuidString
    private var scopedGameFolder: URL?
    private var touchControls: TouchControllerOverlay?
    private var importCancellationReason: String?
    private var lastVerificationReport = Date.distantPast
    private var verificationPeakBytes: UInt64 = 0
    private var documents: URL { store.root.deletingLastPathComponent() }
    private var incoming: URL { documents.appendingPathComponent("Incoming") }
    private var importedStage: String {
#if PC_WINE_PROBE
        "ready for a Wine launch test"
#else
        "runtime backend unavailable"
#endif
    }

    init() {
        let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        store = ContainerStore(root: documents.appendingPathComponent("Containers"))
        record("APP", "STARTED", "initialization", "Native application started.")
        do {
            container = try store.load()
            status = container == nil ? .notInstalled : .imported
            stage = container == nil ? "waiting for import" : importedStage
        } catch { fail(error, component: "CONTAINER", stage: "restore") }
        writeTransferStatus("idle")
    }

#if PC_WINE_PROBE
    var runtimeCapabilities: [RuntimeCapability] { RuntimeCoordinator.wineCapabilities }
    @Published var wineSummary = ""
    private var wineStarted = false
    private var launchTask: Task<Void, Never>?
    private var mountTask: Task<MountedGame, Error>?
    private var launchCancellationRequested = false
    private var gameVisible = false
    private var playStartedUptime: TimeInterval?
    private var firstFrameRecorded = false
    private var launchIdleTimerPreviousValue: Bool?
    private var startupTimings: [String: Double] = [:]
    private var launchTimeline: GameLaunchTimeline?
    private struct MountedGame: Sendable {
        let folder: URL
        let scoped: Bool
        let executable: String
    }
    var blockers: [String] {
#if PC_JSNOW_NATIVE_MAIN
        canPlay || busy ? [] : ["Connect an uploaded game in Settings."]
#elseif PC_WEBKIT_GAME_MAIN
        canPlay ? ["Windows startup and rendering are still being verified in this development build."] : (busy ? [] : ["Import a Windows game installation or connect its saved cloud files."])
#else
        container == nil ? ["Import a Windows game installation."]
            : (wineStarted && !launchPreparing ? [] : ["Fresh launches need executable-memory preparation. Offline gameplay is supported after preparation; phone-only preparation is not yet verified."])
#endif
    }
#if PC_JSNOW_NATIVE_MAIN
    var canPlay: Bool {
        !busy && nativeSession == nil && TelegramGameStore.shared.manifest?.files.isEmpty == false
    }
#elseif PC_WEBKIT_GAME_MAIN
    var canPlay: Bool {
        !busy && webKitSession == nil && TelegramGameStore.shared.manifest?.files.isEmpty == false
    }
#else
    var canPlay: Bool { !busy && container?.inspection.structurallyValid == true && !wineStarted }
#endif
#else
    var runtimeCapabilities: [RuntimeCapability] { RuntimeCoordinator.capabilities }
    var blockers: [String] { RuntimeCoordinator.blockers(for: container) }
    var canPlay: Bool { !busy && blockers.isEmpty }
    func cancelLaunch() {}
    func resumeGame() {}
    var jitPoolReady: Bool { false }
#endif

    func importFolder(_ url: URL) {
        guard !busy else { return }
        busy = true; stage = "validating installation"; lastError = nil; progress = nil
        let mode: ImportMode = copyFiles ? .copy : .reference
        record("IMPORT", "STARTED", "validate", mode == .copy ? "Importing into local storage." : "Referencing external storage.")
        importTask = Task {
            do {
                let result = try await GameImporter().importGame(from: url, into: store, mode: mode) { [weak self] value in
                    Task { @MainActor in
                        guard let self, self.busy, self.importTask != nil else { return }
                        self.progress = value; self.stage = "transferring installation"
                    }
                }
                container = result; status = .imported; stage = importedStage
                record("IMPORT", "COMPLETE", "container", "Installation validated and imported. Game execution has not yet been verified.")
            } catch is CancellationError {
                status = container == nil ? .notInstalled : .imported; stage = "import cancelled"
                record("IMPORT", "CANCELLED", "copy", "Incomplete staging directory removed.")
            } catch { fail(error, component: "IMPORT", stage: stage) }
            busy = false; progress = nil; importTask = nil
        }
    }
    func cancelImport() {
        importCancellationReason = "Cancelled by user"
        importTask?.cancel()
    }
    // USB files live in our own Documents directory. Reference them in place,
    // avoiding a second full-size copy while retaining normal import checks.
    func importUSBGame(playAfter: Bool = false) {
        guard !busy, container == nil else { return }
        busy = true; lastError = nil; stage = "verifying USB files"
        importCancellationReason = nil; lastVerificationReport = .distantPast; verificationPeakBytes = 0
        writeTransferStatus("verifying")
        importTask = Task {
            do {
                let folder = incoming.appendingPathComponent("GTA5")
                try await USBGameTransfer().verify(root: folder,
                    manifestURL: incoming.appendingPathComponent("transfer-manifest.json")) { [weak self] value in
                    Task { @MainActor in
                        guard let self, self.busy, self.importTask != nil else { return }
                        self.progress = value
                        if Date().timeIntervalSince(self.lastVerificationReport) >= 1 {
                            self.lastVerificationReport = Date()
                            self.writeTransferStatus("verifying")
                        }
                    }
                }
                var excluded = URLResourceValues(); excluded.isExcludedFromBackup = true
                var localFolder = incoming; try localFolder.setResourceValues(excluded)
                container = try await GameImporter().importGame(from: folder, into: store, mode: .reference)
                status = .imported; stage = importedStage
                record("IMPORT", "COMPLETE", "usb", "All transferred SHA-256 hashes verified; imported in place.")
                writeTransferStatus("imported")
            } catch is CancellationError {
                stage = importCancellationReason ?? "verification cancelled"
                writeTransferStatus("cancelled")
            } catch {
                fail(error, component: "IMPORT", stage: "USB verification")
                writeTransferStatus("failed")
            }
            busy = false; progress = nil; importTask = nil
            if playAfter && container != nil { play() }
        }
    }
    func runTransferActionsIfRequested() {
        guard !transferActionsStarted else { return }
        transferActionsStarted = true
        usbTransferAvailable = FileManager.default.fileExists(atPath: incoming.appendingPathComponent("transfer-manifest.json").path)
        // Keep the foreground session awake during a developer-driven transfer
        // or game test; this has no effect on ordinary app launches.
        let arguments = ProcessInfo.processInfo.arguments
        let testAutoplay = ProcessInfo.processInfo.environment["PCGR_TEST_AUTOPLAY"] == "1"
        let playRequested = arguments.contains("--play-imported-game") || testAutoplay
        if arguments.contains("--usb-transfer-session") || testAutoplay {
            UIApplication.shared.isIdleTimerDisabled = true
        }
        writeTransferStatus("ready")
        if arguments.contains("--import-usb-game") && container == nil {
            importUSBGame(playAfter: playRequested)
        } else if playRequested {
            play()
        }
    }
    private func writeTransferStatus(_ phase: String) {
        do {
            let fm = FileManager.default
            try fm.createDirectory(at: incoming, withIntermediateDirectories: true)
            var excluded = URLResourceValues(); excluded.isExcludedFromBackup = true
            var localFolder = incoming; try localFolder.setResourceValues(excluded)
            let free = (try fm.attributesOfFileSystem(forPath: documents.path)[.systemFreeSize] as? NSNumber)?.int64Value ?? 0
            // User-requested, replaceable downloads may use storage iOS can
            // reclaim from caches. Raw statfs space excludes that capacity.
            let capacity = try documents.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey])
            let available = capacity.volumeAvailableCapacityForImportantUsage ?? free
            var report: [String: Any] = ["schemaVersion": 1, "runID": launchID,
                "createdAt": ISO8601DateFormatter().string(from: Date()), "phase": phase,
                "bundleIdentifier": Bundle.main.bundleIdentifier ?? "", "availableBytes": available,
                "freeFileSystemBytes": free, "capacitySource": capacity.volumeAvailableCapacityForImportantUsage == nil ? "filesystem" : "importantUsage",
                "hasContainer": container != nil, "stage": stage]
            let arguments = ProcessInfo.processInfo.arguments
            report["playRequested"] = arguments.contains("--play-imported-game") || ProcessInfo.processInfo.environment["PCGR_TEST_AUTOPLAY"] == "1"
            report["launchFlags"] = arguments.filter { ["--play-imported-game", "--usb-transfer-session", "--wine-cooperative-context", "--wine-launcher=PlayGTAV.exe"].contains($0) }
            report["canPlay"] = canPlay
            report["busy"] = busy
            report["launchPreparing"] = launchPreparing
            report["waitingForMacPreparation"] = waitingForMacPreparation
            report["idleTimerDisabled"] = UIApplication.shared.isIdleTimerDisabled
            report["launchMessage"] = launchMessage
            report["canCancelLaunch"] = canCancelLaunch
            report["canResumeGame"] = canResumeGame
#if PC_WINE_PROBE
            report["startupTimingsSeconds"] = startupTimings
            if let launchTimeline, let data = try? JSONEncoder().encode(launchTimeline),
               let timeline = try? JSONSerialization.jsonObject(with: data) {
                report["gameLaunchTimeline"] = timeline
                report["gameLaunchEndpoint"] = "Actual game start screen; runtime frames are unclassified"
            }
#endif
            if let progress {
                report["verifiedBytes"] = progress.completedBytes
                report["totalBytes"] = progress.totalBytes
            }
            if let footprint = HostMetrics.sample().physicalFootprintBytes {
                verificationPeakBytes = max(verificationPeakBytes, footprint)
                report["physicalFootprintBytes"] = footprint
                report["peakObservedFootprintBytes"] = verificationPeakBytes
            }
            if let importCancellationReason { report["cancellationReason"] = importCancellationReason }
            if let lastError { report["error"] = lastError.message }
            try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys])
                .write(to: documents.appendingPathComponent("transfer-status.json"), options: .atomic)
        } catch { logger.error("Unable to write USB transfer status.") }
    }
    func play() {
#if PC_JSNOW_NATIVE_MAIN
        playThroughNativeRuntime()
#elseif PC_WEBKIT_GAME_MAIN
        playThroughWebKit()
#elseif PC_WINE_PROBE
        playThroughWine()
#else
        do { try RuntimeCoordinator.launch(container) }
        catch { fail(error, component: "RUNTIME", stage: "preflight") }
#endif
    }
#if PC_WINE_PROBE
    // Wine, FEX and DXMT run in this process. The game folder becomes drive
    // D:, and the run starts once the debugger has handed over the pool.
    private func playThroughWine() {
        guard canPlay, let container else { return }
        let playUptime = ProcessInfo.processInfo.systemUptime
        launchTimeline = GameLaunchTimeline(backend: "wine-fex", uptime: playUptime)
        // A manual PLAY needs the same foreground protection as a scripted
        // launch. Auto-lock suspends the memory handover and stalls startup.
        launchIdleTimerPreviousValue = UIApplication.shared.isIdleTimerDisabled
        UIApplication.shared.isIdleTimerDisabled = true
        wineStarted = true
        busy = true
        launchPreparing = true
        waitingForMacPreparation = false
        canCancelLaunch = true
        launchCancellationRequested = false
        playStartedUptime = playUptime
        firstFrameRecorded = false
        startupTimings = [:]
        launchMessage = "Opening local game files…"
        stage = launchMessage
        lastError = nil
        writeTransferStatus("mounting")
        let gameRoot = store.gameRoot
        let local = incoming.appendingPathComponent("GTA5", isDirectory: true)
        let allowLocal = usbTransferAvailable
        let requestedLauncher = ProcessInfo.processInfo.arguments
            .first(where: { $0.hasPrefix("--wine-launcher=") })
            .map { String($0.dropFirst("--wine-launcher=".count)) }
            ?? ProcessInfo.processInfo.environment["PCGR_TEST_LAUNCHER"]
        // File-provider resolution and clone/permission checks must never
        // block the main actor. Prefer the verified app-owned USB folder
        // before trying a bookmark that may point at a previous data GUID.
        let mount = Task.detached(priority: .userInitiated) { () throws -> MountedGame in
            let folder: URL
            var scoped = false
            if container.mode == .copy {
                folder = gameRoot.appendingPathComponent("drive_c/GTA5", isDirectory: true)
            } else if allowLocal,
                      let inspected = try? PEInspector.inspect(url: local.appendingPathComponent(container.inspection.executable)),
                      inspected == container.inspection.pe {
                folder = local
            } else {
                folder = try container.withGameAccess(containerRoot: gameRoot) { url in
                    scoped = url.startAccessingSecurityScopedResource()
                    return url
                }
            }
            do {
                try Task.checkCancellation()
                guard requestedLauncher == nil || requestedLauncher == "PlayGTAV.exe" else {
                    throw RuntimeFailure("RUNTIME", "LAUNCHER", "configure", "Unsupported launcher selection.")
                }
                // Use the same entry point as the user's working GTA run.
                let launcherExists = FileManager.default.fileExists(atPath: folder.appendingPathComponent("PlayGTAV.exe").path)
                let executable = requestedLauncher ?? (launcherExists ? "PlayGTAV.exe" : container.inspection.executable)
                guard FileManager.default.fileExists(atPath: folder.appendingPathComponent(executable).path),
                      pc_wine_probe_configure_game(folder.path, executable) == 0 else {
                    throw RuntimeFailure("RUNTIME", "GAME_PATH", "configure", "The local game executable is unavailable.")
                }
                try Task.checkCancellation()
                guard pc_wine_probe_prepare_placement() == 0 else {
                    throw RuntimeFailure("RUNTIME", "GAME_ACCESS", "mount", "A writable game folder could not be prepared. Relaunch the app after fixing folder access.")
                }
                return MountedGame(folder: folder, scoped: scoped, executable: executable)
            } catch {
                if scoped { folder.stopAccessingSecurityScopedResource() }
                throw error
            }
        }
        mountTask = mount
        launchTask = Task { @MainActor in
            do {
                let mounted = try await mount.value
                mountTask = nil
                if mounted.scoped { scopedGameFolder = mounted.folder }
                if launchCancellationRequested {
                    finishCancelledLaunch()
                    return
                }
                if let began = playStartedUptime {
                    startupTimings["filesReadyAfterPlay"] = ProcessInfo.processInfo.systemUptime - began
                }
                launchTimeline?.record(.localFilesReady)
                waitingForMacPreparation = true
                launchTimeline?.record(.waitingForPreparation)
                launchMessage = "Waiting for Mac preparation. Connecting USB alone does not start GTA."
                stage = launchMessage
                if let context = pc_wine_probe_helper_context() {
                    let script = OnDeviceJITScript.make(contextJSON: String(cString: context))
                    jitScriptBase64 = Data(script.utf8).base64EncodedString()
                }
                writeTransferStatus("waitingForPool")
                var started = false
                while !Task.isCancelled {
                    if !started {
                        canCancelLaunch = pc_wine_probe_can_cancel() != 0
                        if pc_wine_probe_helper_failed != 0 {
                            throw RuntimeFailure("RUNTIME", "HELPER_PREPARATION", "pool", "On-device preparation failed. Check StikDebug's result and relaunch this app before retrying.")
                        }
                        _ = pc_wine_probe_debugger_release_if_requested()
                        let attachedDiagnostic = ProcessInfo.processInfo.arguments.contains("--wine-diagnose-exit")
                        if pc_probe_debugger_rx_ready != 0 && (pc_probe_debugger_attached() == 0 || attachedDiagnostic) {
                            canCancelLaunch = false
                            waitingForMacPreparation = false
                            jitScriptBase64 = nil
                            launchMessage = "Starting Wine and GTA V…"
                            pc_wine_probe_attach_display()
                            gameVisible = true
                            connectTouchControls()
                            guard pc_wine_probe_start() == 0 else {
                                throw RuntimeFailure("RUNTIME", "START_FAILED", "wine", "The runtime could not start. Relaunch the app before retrying.")
                            }
                            launchTimeline?.record(.sessionCreated)
                            started = true
                            if let began = playStartedUptime {
                                startupTimings["wineStartedAfterPlay"] = ProcessInfo.processInfo.systemUptime - began
                            }
                            launchPreparing = false
                            busy = false
                            status = .running
                            record("RUNTIME", "STARTED", "wine", "Pool handed over; \(mounted.executable) started through Wine.")
                            writeTransferStatus("wineStarted")
                        }
                    }
                    wineSummary = String(cString: pc_wine_probe_summary())
                    if started {
                        stage = wineSummary
                        if !firstFrameRecorded && pc_wine_probe_has_presented() != 0 {
                            firstFrameRecorded = true
                            launchTimeline?.record(.runtimeFramePresented)
                            if let began = playStartedUptime {
                                startupTimings["firstRuntimeFrameAfterPlay"] = ProcessInfo.processInfo.systemUptime - began
                            }
                            // A presented frame may be black or a splash. It
                            // does not establish GTA loading or gameplay.
                            writeTransferStatus("wineStarted")
                        }
                        if gameVisible && touchControls == nil { connectTouchControls() }
                        if pc_wine_probe_state() == 2 {
                            showLibrary()
                            canResumeGame = false
                            scopedGameFolder?.stopAccessingSecurityScopedResource(); scopedGameFolder = nil
                            status = .imported
                            restoreLaunchIdleTimer()
                            launchMessage = "Game ended. Relaunch the app for a fresh session."
                            record("RUNTIME", "EXITED", "wine", wineSummary)
                            writeTransferStatus("wineExited")
                            launchTask = nil
                            return
                        }
                    }
                    // Hand the prepared pool over promptly; keep normal
                    // session monitoring at its previous, cheaper frequency.
                    try await Task.sleep(nanoseconds: started ? 500_000_000 : 100_000_000)
                }
                try Task.checkCancellation()
            } catch is CancellationError {
                mountTask = nil
                finishCancelledLaunch()
            } catch {
                launchTimeline?.record(.failed)
                mountTask = nil
                launchPreparing = false; waitingForMacPreparation = false; canCancelLaunch = false; busy = false
                restoreLaunchIdleTimer()
                if gameVisible { showLibrary() }
                scopedGameFolder?.stopAccessingSecurityScopedResource(); scopedGameFolder = nil
                wineStarted = pc_wine_probe_can_cancel() == 0
                fail(error, component: "RUNTIME", stage: "launch")
                launchTask = nil
            }
        }
    }

    func cancelLaunch() {
#if PC_JSNOW_NATIVE_MAIN
        endNativeGame()
        return
#elseif PC_WEBKIT_GAME_MAIN
        endWebKitGame()
        return
#endif
        guard launchPreparing, canCancelLaunch else { return }
        launchCancellationRequested = true
        canCancelLaunch = false
        launchMessage = "Cancelling launch…"
        if let mountTask {
            // A blocked file provider cannot be forcibly interrupted. Its
            // worker finishes cleanup before another mount can start.
            mountTask.cancel()
        } else {
            guard pc_wine_probe_cancel_preparation() == 0 else {
                launchCancellationRequested = false
                launchMessage = "Memory handover is already in progress."
                return
            }
            launchTask?.cancel()
            // The polling task owns cleanup. Keep PLAY disabled until its
            // cancellation catch has run so it cannot reset a newer launch.
        }
    }

    private func finishCancelledLaunch() {
        launchTimeline?.record(.cancelled)
        let reset = pc_wine_probe_cancel_preparation() == 0
        scopedGameFolder?.stopAccessingSecurityScopedResource(); scopedGameFolder = nil
        launchTask = nil; launchPreparing = false; waitingForMacPreparation = false; canCancelLaunch = false; busy = false
        jitScriptBase64 = nil
        restoreLaunchIdleTimer()
        wineStarted = !reset
        status = .imported
        stage = reset ? importedStage : "Relaunch the app before another session."
        launchMessage = "Launch cancelled."
        writeTransferStatus("launchCancelled")
    }

    private func restoreLaunchIdleTimer() {
        guard let previous = launchIdleTimerPreviousValue else { return }
        UIApplication.shared.isIdleTimerDisabled = previous
        launchIdleTimerPreviousValue = nil
    }

    var jitPoolReady: Bool {
        pc_probe_debugger_rx_ready != 0 && pc_probe_debugger_attached() == 0
    }

    func showLibrary() {
        touchControls?.stop(); touchControls = nil
        gameVisible = false
        pc_wine_probe_set_display_visible(0)
        canResumeGame = pc_wine_probe_state() == 1
    }

    func resumeGame() {
        guard canResumeGame, pc_wine_probe_state() == 1 else { return }
        pc_wine_probe_set_display_visible(1)
        gameVisible = true
        canResumeGame = false
        connectTouchControls()
    }

    private func connectTouchControls() {
        guard touchControls == nil else { return }
        let controls = TouchControllerOverlay(monitor: controller)
        controls.onReturnToLibrary = { [weak self] in self?.showLibrary() }
        if controls.start() {
            touchControls = controls
            pc_wine_probe_hide_startup_keys()
            record("INPUT", "TOUCH_CONNECTED", "controls", "Touch controls use GTA keyboard/mouse bindings; physical controllers use XInput.")
        } else {
            record("INPUT", "TOUCH_CONNECT_FAILED", "controls", "No active game window was available for touch controls.")
        }
    }
#endif
    func metalTest(exportAfter: Bool = false) {
        guard !busy else { return }
        let thermal = ProcessInfo.processInfo.thermalState
        guard thermal != .serious, thermal != .critical else {
            fail(RuntimeFailure("THERMAL", "LOAD_SUSPENDED", "conformance", "Wait for thermal pressure to decrease."), component: "THERMAL", stage: "conformance")
            return
        }
        busy = true; stage = "native Metal conformance"
        let cache = store.gameRoot.appendingPathComponent("shaders/native")
        // Without an installation, do not create a partial game container.
        let testCache = container == nil ? FileManager.default.temporaryDirectory.appendingPathComponent("native-metal-cache") : cache
        Task {
            do {
                let result = try await Task.detached { try MetalSmokeTest.run(cacheDirectory: testCache) }.value
                metalResult = result
                record("METAL", result.passed ? "PASS" : "FAIL", "native-conformance", "Offscreen triangle pixels verified; no Direct3D path exercised.")
            } catch { fail(error, component: "METAL", stage: "native-conformance") }
            busy = false; stage = container == nil ? "waiting for import" : importedStage
            if exportAfter {
                do { _ = try export() }
                catch { fail(error, component: "DIAGNOSTICS", stage: "export") }
            }
        }
    }
    func runNativeConformanceIfRequested() {
        guard !nativeConformanceStarted else { return }
#if PC_JIT_FREE_BRIDGE
        if CommandLine.arguments.contains("--native-interpreter-metal-check") || CommandLine.arguments.contains("--native-interpreter-metal-queue-check") {
            guard !busy else { return }
            nativeConformanceStarted=true
            busy=true;stage="Testing the Wine-to-Metal component…"
            let output=documents.appendingPathComponent("jit-free-wine-metal-check.json")
            Task {
                do {
                    let queue=CommandLine.arguments.contains("--native-interpreter-metal-queue-check")
                    let passed=try await Task.detached { try JitFreeWineMetalCheck.runReport(output:output,queueSubmission:queue) }.value
                    busy=false
                    stage=passed ? "Metal device check passed. GTA cold-launch support is incomplete." : "Metal device check failed; inspect the saved report."
                    record("INTERPRETER",passed ? "METAL_PASS" : "METAL_FAIL","native-wine-metal",stage)
                } catch { busy=false;fail(error,component:"INTERPRETER",stage:"native-wine-metal") }
            }
            return
        }
        let interpreterCheckKey = "nativeJitFreeWineCheckOnNextLaunch"
        if CommandLine.arguments.contains("--arm-native-interpreter-wine-check") {
            nativeConformanceStarted = true
            UserDefaults.standard.set(true, forKey: interpreterCheckKey)
            stage = "Interpreter check prepared for the next app launch."
            return
        }
        if CommandLine.arguments.contains("--native-interpreter-wine-check") || UserDefaults.standard.bool(forKey: interpreterCheckKey) {
            guard !busy else { return }
            nativeConformanceStarted = true
            UserDefaults.standard.removeObject(forKey: interpreterCheckKey)
            busy = true
            stage = "Testing the JIT-free runtime components…"
            let output = documents.appendingPathComponent("jit-free-wine-clock-check.json")
            Task {
                do {
                    let outcome = try await Task.detached { try JitFreeWineBridgeCheck.run(output: output) }.value
                    busy = false
                    stage = outcome.passed ? "Runtime component check passed. GTA cold-launch support is incomplete."
                                           : "Interpreter check failed; inspect the saved report."
                    record("INTERPRETER", outcome.passed ? "CLOCK_PASS" : "CLOCK_FAIL", "native-wine-bridge", stage)
                } catch {
                    busy = false
                    fail(error, component: "INTERPRETER", stage: "native-wine-bridge")
                }
            }
            return
        }
#endif
        let directCheckKey = "nativeDirectServiceCheckOnNextLaunch"
        // Arm while connected, then terminate and open manually after USB,
        // Wi-Fi/cellular and VPN are off. This avoids testing the USB route
        // and mistaking it for independent offline access.
        if CommandLine.arguments.contains("--arm-native-debug-service-check") {
            nativeConformanceStarted = true
            UserDefaults.standard.set(true, forKey: directCheckKey)
            stage = "Direct device-service check prepared for the next app launch."
            writeTransferStatus("directServiceTestArmed")
            return
        }
        if CommandLine.arguments.contains("--native-debug-service-check") || UserDefaults.standard.bool(forKey: directCheckKey) {
            guard !busy else { return }
            nativeConformanceStarted = true
            UserDefaults.standard.removeObject(forKey: directCheckKey)
            busy = true
            stage = "Checking direct device-service access…"
            let output = documents.appendingPathComponent("direct-device-service.json")
#if PC_WINE_PROBE
            let attached = Int32(pc_probe_debugger_attached())
#else
            let attached: Int32 = -1
#endif
            Task {
                let report = await DirectDeviceServiceProbe.run(debuggerAttached: attached)
                do {
                    let encoder = JSONEncoder()
                    encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
                    try encoder.encode(report).write(to: output, options: .atomic)
                    let confirmed = report.results.contains { $0.lockdownConfirmed }
                    stage = confirmed ? "Direct transport found; pairing and runtime preparation remain untested."
                                      : "Direct device service unavailable in this test."
                    record("STARTUP", "DIRECT_SERVICE_CHECK", "transport", stage)
                    busy = false
                    writeTransferStatus("directServiceTestComplete")
                } catch {
                    busy = false
                    fail(error, component: "STARTUP", stage: "direct-service-test")
                }
            }
            return
        }
#if PC_WINE_PROBE
        // Exercise the actual UIKit controls without Wine/JIT preparation.
        // This catches initialization/selector regressions independently of
        // the debugger connection used by a full Windows game launch.
        if CommandLine.arguments.contains("--touch-controls-self-test") {
            nativeConformanceStarted = true
            busy = true
            let controls = TouchControllerOverlay(monitor: controller)
            controls.onReturnToLibrary = { [weak self] in
                guard let self else { return }
                self.touchControls?.stop(); self.touchControls = nil
                self.busy = false
                self.stage = self.importedStage
                UIApplication.shared.isIdleTimerDisabled = false
                self.writeTransferStatus("controlsUITestEnded")
            }
            guard controls.start() else {
                busy = false
                fail(RuntimeFailure("INPUT", "NO_UI_HOST", "controls-test", "The controls test needs an active app window."), component: "INPUT", stage: "controls-test")
                return
            }
            touchControls = controls
            UIApplication.shared.isIdleTimerDisabled = true
            stage = "Controls UI test; no Windows game is running."
            writeTransferStatus("controlsUITestReady")
            return
        }
#endif
        guard CommandLine.arguments.contains("--native-metal-self-test") else { return }
        nativeConformanceStarted = true
        metalTest(exportAfter: true)
    }
    func refreshMetrics() { metrics = HostMetrics.sample() }
    func memoryWarning() {
        record("MEMORY", "PRESSURE", stage, "iOS memory warning received; pending import cancelled.")
        importCancellationReason = "Cancelled after an iOS memory warning"
        importTask?.cancel()
    }
    func fail(_ error: Error, component: String, stage: String) {
        // Foundation error descriptions may disclose selected paths. Keep only domain/code.
        let failure = error as? RuntimeFailure ?? RuntimeFailure(component, "OS_\((error as NSError).code)", stage,
            "The operating system rejected this operation.", cause: "Check folder access, available storage, and the local debugger log.")
        lastError = failure; status = .error; self.stage = stage
        record(failure.component, failure.code, failure.stage, failure.message)
        writeTransferStatus("failed")
    }
    func record(_ component: String, _ code: String, _ stage: String, _ message: String) {
        events.append(.init(component, code, stage, message))
        if events.count > 200 { events.removeFirst(events.count - 200) }
        logger.info("[\(component, privacy: .public)] \(code, privacy: .public) \(stage, privacy: .public): \(message, privacy: .public)")
    }
    var report: DiagnosticReport {
        DiagnosticReport(device: UIDevice.current.model, metalDevice: metalDevice, status: status, container: container,
                         stage: stage, error: lastError, metalTest: metalResult,
                         controller: controller.connected ? "Extended controller connected; guest response requires validation" : "No extended controller connected",
                         events: events, capabilities: runtimeCapabilities)
    }
    func export() throws -> [URL] {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent("DiagnosticExports")
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let report = self.report
        let json = folder.appendingPathComponent("PCGameRuntime-diagnostics.json")
        let txt = folder.appendingPathComponent("PCGameRuntime-diagnostics.txt")
        try JSONReport.data(report).write(to: json, options: .atomic)
        try report.text.write(to: txt, atomically: true, encoding: .utf8)
        return [json, txt]
    }
}
