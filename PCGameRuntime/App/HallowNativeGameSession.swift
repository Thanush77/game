// jsnow native session: existing checked CPU/Wine/DXMT, HALLOW UI and Telegram.
// Compiled only into the separately qualified native candidate.
#if PC_JSNOW_NATIVE_MAIN
import SwiftUI
import Foundation
import UIKit
import Darwin
import RuntimeCore

private final class NativeGameControl: @unchecked Sendable {
    private let condition = NSCondition()
    private let keyboard: OpaquePointer
    private var cancelled = false, paused = false
    private var heatStop = false
    private var memoryStop = false, nextMemoryCheck: TimeInterval = 0
    var stoppedForHeat: Bool { condition.lock(); defer { condition.unlock() }; return heatStop }
    var stoppedForMemory: Bool { condition.lock(); defer { condition.unlock() }; return memoryStop }
    init?() {
        guard let keyboard = jsnow_native_keyboard_create() else { return nil }
        self.keyboard = keyboard
    }
    deinit { jsnow_native_keyboard_destroy(keyboard) }
    func releaseKeys() { condition.lock(); jsnow_native_keyboard_reset(keyboard); condition.unlock() }
    func key(_ code: UInt16, down: Bool) {
        condition.lock(); defer { condition.unlock() }
        guard !cancelled && !paused && !heatStop && !memoryStop else { return }
        jsnow_native_keyboard_set(keyboard, Int32(code), down ? 1 : 0)
    }
    func readKey(_ code: Int32) -> UInt16 {
        condition.lock(); defer { condition.unlock() }
        guard !cancelled && !paused && !heatStop && !memoryStop else { return 0 }
        return jsnow_native_keyboard_read(keyboard, code)
    }
    func cancel() {
        condition.lock(); cancelled = true; jsnow_native_keyboard_reset(keyboard)
        condition.broadcast(); condition.unlock()
    }
    func pause(_ value: Bool) {
        condition.lock(); paused = value
        if value { jsnow_native_keyboard_reset(keyboard) }
        condition.broadcast(); condition.unlock()
    }
    func shouldStop() -> Int32 {
        condition.lock(); defer { condition.unlock() }
        while paused && !cancelled {
            if ProcessInfo.processInfo.thermalState.rawValue >= 2 { heatStop = true; return 1 }
            _ = condition.wait(until: Date(timeIntervalSinceNow: 0.1))
        }
        if ProcessInfo.processInfo.thermalState.rawValue >= 2 { heatStop = true; return 1 }
        let now = ProcessInfo.processInfo.systemUptime
        if now >= nextMemoryCheck {
            nextMemoryCheck = now + 1
            let available = jsnow_native_available_memory()
            if available > 0 && available < 256 * 1024 * 1024 { memoryStop = true; return 1 }
        }
        return cancelled ? 1 : 0
    }
}

@MainActor final class HallowNativeSession: ObservableObject, Identifiable {
    let id = UUID()
    let surface: UIView
    @Published private(set) var ended = false
    @Published private(set) var hasPresentedFrame = false
    @Published private(set) var message = "Starting game…"
    var onFinished: (() -> Void)?
    private let folder: URL, playUptime: TimeInterval
    private var firstPresentSeconds: TimeInterval?
    private var presentationSamples: [[String: Any]] = []
    private var lastSampleUptime: TimeInterval = 0
    private var lastSampleFrames: UInt64 = 0
    private var cpuUsage: HallowStreamCPUUsage?
    private var cpuStartedUptime: TimeInterval?
    private var lastCPUObservationUptime: TimeInterval?
    private var cpuInitialLogicalCores = 0
    private var cpuObservationCount = 0
    private var cpuIneligibilityReasons = Set<String>()
    private var cpuLifecycleObservers: [NSObjectProtocol] = []
    private let cpuSamplingGapLimitSeconds = 4.0
    private let control: NativeGameControl
    private var worker: Task<Void, Never>?, observer: Task<Void, Never>?
    private var reportURL: URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("hallow-native-game-runtime.json")
    }
    init(folder: URL, playUptime: TimeInterval) throws {
        guard let control = NativeGameControl() else {
            throw RuntimeFailure("INPUT", "MEMORY", "launch", "The game controls could not be created.")
        }
        self.control = control
        self.folder = folder; self.playUptime = playUptime
        guard let raw = pc_jf_metal_surface_host_create() else {
            throw RuntimeFailure("GRAPHICS", "SURFACE", "launch", "The game display could not be created.")
        }
        surface = Unmanaged<UIView>.fromOpaque(raw).takeRetainedValue()
    }
    deinit {
        for observer in cpuLifecycleObservers { NotificationCenter.default.removeObserver(observer) }
    }
    func start() {
        guard worker == nil, !ended else { return }
        beginCPUAccounting()
        let root = Bundle.main.bundleURL.appendingPathComponent("gta-startup-root")
        let nls = Bundle.main.bundleURL.appendingPathComponent("nls")
        let report = reportURL, token = control, game = folder
        let deadlineArgument = ProcessInfo.processInfo.arguments.first { $0.hasPrefix("--jsnow-native-deadline-ms=") }
        let requested = deadlineArgument.flatMap { UInt32($0.split(separator: "=").last ?? "") }
        let deadline = requested.flatMap { (1000...86_400_000).contains($0) ? $0 : nil } ?? 86_400_000
        worker = Task { [weak self] in
            let result = await Task.detached(priority: .userInitiated) { () -> Int32 in
                guard pc_probe_debugger_attached() == 0 else { return 126 }
                let strings = ["jsnow", root.path, nls.path, game.path, "PlayGTAV.exe", report.path,
                               String(deadline), "1000000", "split-roots"]
                let pointers = strings.map { strdup($0) }
                defer { pointers.forEach { free($0) } }
                guard pointers.allSatisfy({ $0 != nil }) else { return 127 }
                var arguments = pointers
                var callback = JSnowNativeControl(context: Unmanaged.passUnretained(token).toOpaque(), should_stop: { opaque in
                    guard let opaque else { return 1 }
                    return Unmanaged<NativeGameControl>.fromOpaque(opaque).takeUnretainedValue().shouldStop()
                }, read_async_key: { opaque, code in
                    guard let opaque else { return 0 }
                    return Unmanaged<NativeGameControl>.fromOpaque(opaque).takeUnretainedValue().readKey(code)
                })
                return arguments.withUnsafeMutableBufferPointer {
                    jsnow_native_run(Int32($0.count), $0.baseAddress, &callback)
                }
            }.value
            guard let self else { return }
            token.releaseKeys()
            self.observer?.cancel(); self.ended = true
            self.message = token.stoppedForHeat ? "Game stopped to let the phone cool."
                : token.stoppedForMemory ? "Game stopped because memory is running low."
                : result == 0 || result == 125 ? "Game session ended" : "The Windows runtime stopped (\(result))."
            self.saveLaunch(stage: "ended", returnCode: result)
            self.removeCPUObservers()
            await TelegramGameStore.shared.releasePreparedWebKitCache()
            UIApplication.shared.isIdleTimerDisabled = false
            self.onFinished?()
        }
        observer = Task { [weak self] in
            while !Task.isCancelled {
                guard let self, !self.ended else { return }
                if !self.hasPresentedFrame && pc_jf_metal_surface_presented_count() > 0 {
                    self.hasPresentedFrame = true; self.message = ""
                    self.firstPresentSeconds = ProcessInfo.processInfo.systemUptime - self.playUptime
                    self.saveLaunch(stage: "firstNativePresent")
                }
                let now = ProcessInfo.processInfo.systemUptime
                if now - self.lastSampleUptime >= 2 {
                    let frames = pc_jf_metal_surface_presented_count()
                    if self.lastSampleUptime > 0, frames >= self.lastSampleFrames {
                        var sample: [String: Any] = ["secondsAfterPlay": now - self.playUptime,
                            "presentationFPS": Double(frames - self.lastSampleFrames) / (now - self.lastSampleUptime),
                            "compositorFrameCount": frames,
                            "thermalState": ProcessInfo.processInfo.thermalState.rawValue]
                        if let footprint = HostMetrics.sample().physicalFootprintBytes { sample["physicalFootprintBytes"] = footprint }
                        sample["availableMemoryBytes"] = jsnow_native_available_memory()
                        self.presentationSamples.append(sample)
                        if self.presentationSamples.count > 60 { self.presentationSamples.removeFirst() }
                    }
                    self.lastSampleUptime = now; self.lastSampleFrames = frames
                    self.saveLaunch(stage: self.hasPresentedFrame ? "presenting" : "running")
                }
                try? await Task.sleep(nanoseconds: 250_000_000)
            }
        }
        saveLaunch(stage: "nativeEngineStarted")
    }
    func cancel() { message = "Closing game…"; control.cancel() }
    func pause(_ value: Bool) {
        if value, !ended { cpuIneligibilityReasons.insert("session-paused-or-scene-inactive") }
        control.pause(value)
    }
    func key(_ code: UInt16, down: Bool) { if !ended { control.key(code, down: down) } }
    private func saveLaunch(stage: String, returnCode: Int32? = nil) {
        let now = ProcessInfo.processInfo.systemUptime
        let cpuReport = observeCPU(at: now)
        var record: [String: Any] = ["engine": "jsnow-native-checked-cpu", "stage": stage,
            "gameFileSource": "telegram-cloud-cache", "sessionID": id.uuidString,
            "build": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") ?? "unknown",
            "presentedFrameCount": pc_jf_metal_surface_presented_count(),
            "secondsAfterPlay": now - playUptime,
            "applicationState": UIApplication.shared.applicationState.rawValue,
            "debuggerAttached": pc_probe_debugger_attached(), "thermalState": ProcessInfo.processInfo.thermalState.rawValue,
            "gameplayQualified": false, "fpsQualified": false, "fps120Qualified": false,
            "phoneCPU10PercentQualified": false, "phoneGPU10PercentQualified": false,
            "phone10PercentQualified": false, "gpuUtilizationMeasured": false,
            "gpuMeasurementState": "unmeasured",
            "fiveHourHeatQualified": false]
        record.merge(cpuReport) { _, new in new }
        record["cpuAccountingObservationCount"] = cpuObservationCount
        record["cpuContinuousForegroundEligible"] = cpuStartedUptime != nil && cpuIneligibilityReasons.isEmpty
        record["cpuIneligibilityReasons"] = cpuIneligibilityReasons.sorted()
        record["cpuSamplingGapLimitSeconds"] = cpuSamplingGapLimitSeconds
        record["nativeRuntimeEvidenceScope"] = "Existing native CPU/Wine/DXMT reference session; not a qualified prepared GTA runtime or general AAA gameplay result."
        record["cpuAccountingScope"] = "Whole HALLOW process getrusage user+system CPU across every thread, including JSNOW simulation, translation, rendering, UI and network work during the native-session window. Earlier Telegram bootstrap/preparation is outside this window. No engine work is exempt."
        record["cpuInterpretation"] = "CPU values are process-time fractions with explicit one-core and initial logical-core denominators, not device power. Pause, inactive/background state, missing accounting, core-count changes or long sampling gaps permanently disqualify this run's continuous foreground interpretation; later raw averages may include that interrupted wall time and cannot qualify low-load gameplay. GPU and compositor utilization, battery/energy and gameplay remain unmeasured."
        if let cpuStartedUptime {
            record["cpuAccountingStartedSecondsAfterPlay"] = cpuStartedUptime - playUptime
            record["cpuAccountingElapsedSeconds"] = now - cpuStartedUptime
        }
        record["presentationSamples"] = presentationSamples
        record["availableMemoryBytes"] = jsnow_native_available_memory()
        record["stoppedForMemory"] = control.stoppedForMemory
        record["presentationMeasurementScope"] = "Compositor callbacks; content may be intro, loading, menus or gameplay. Not gameplay FPS qualification."
        var timing = PCJitFreeSurfaceTiming()
        if pc_jf_metal_surface_timing(&timing) != 0 {
            let histogram = withUnsafeBytes(of: timing.interval_bins) { raw in
                Array(raw.bindMemory(to: UInt64.self))
            }
            record["compositorTiming"] = ["generation": timing.generation, "frames": timing.frames,
                "intervals": timing.intervals, "outOfOrderCallbacks": timing.out_of_order,
                "firstPresentedSeconds": timing.first_presented_seconds,
                "lastPresentedSeconds": timing.last_presented_seconds,
                "intervalSumSeconds": timing.interval_sum_seconds,
                "maximumIntervalSeconds": timing.maximum_interval_seconds,
                "intervalUpperBoundMillisecondsBins": histogram] as [String: Any]
        }
        if let returnCode { record["returncode"] = returnCode }
        if let firstPresentSeconds { record["firstNativePresentSeconds"] = firstPresentSeconds }
        if let data = try? JSONSerialization.data(withJSONObject: record, options: [.sortedKeys, .prettyPrinted]) {
            try? data.write(to: reportURL.deletingLastPathComponent().appendingPathComponent("hallow-native-launch.json"), options: .atomic)
        }
    }
    private func beginCPUAccounting() {
        let now = ProcessInfo.processInfo.systemUptime
        cpuStartedUptime = now; lastCPUObservationUptime = now
        cpuInitialLogicalCores = ProcessInfo.processInfo.activeProcessorCount
        if cpuInitialLogicalCores > 0 {
            let seconds = HallowStreamCPUUsage.processSeconds()
            cpuUsage = HallowStreamCPUUsage(time: now, cpuSeconds: seconds,
                logicalCores: cpuInitialLogicalCores)
            if seconds == nil { cpuIneligibilityReasons.insert("cpu-accounting-unavailable") }
        } else { cpuIneligibilityReasons.insert("logical-cpu-count-unavailable") }
        if UIApplication.shared.applicationState != .active {
            cpuIneligibilityReasons.insert("application-not-active-at-start")
        }
        for (name, reason) in [(UIApplication.willResignActiveNotification, "application-resigned-active"),
                               (UIApplication.didEnterBackgroundNotification, "application-entered-background")] {
            let token = NotificationCenter.default.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in
                MainActor.assumeIsolated {
                    guard let self, !self.ended else { return }
                    self.cpuIneligibilityReasons.insert(reason)
                }
            }
            cpuLifecycleObservers.append(token)
        }
    }
    private func observeCPU(at now: TimeInterval) -> [String: Any] {
        if UIApplication.shared.applicationState != .active {
            cpuIneligibilityReasons.insert("application-not-active-at-observation")
        }
        if ProcessInfo.processInfo.activeProcessorCount != cpuInitialLogicalCores {
            cpuIneligibilityReasons.insert("logical-cpu-count-changed")
        }
        if let prior = lastCPUObservationUptime, now - prior > cpuSamplingGapLimitSeconds {
            cpuIneligibilityReasons.insert("cpu-observation-gap")
        }
        lastCPUObservationUptime = now; cpuObservationCount += 1
        let seconds = HallowStreamCPUUsage.processSeconds()
        if seconds == nil { cpuIneligibilityReasons.insert("cpu-accounting-unavailable") }
        guard let report = cpuUsage?.observe(time: now, cpuSeconds: seconds) else {
            return ["cpuMeasurementState": "unavailable"]
        }
        if report["cpuMeasurementState"] as? String == "unavailable" {
            cpuIneligibilityReasons.insert("cpu-accounting-invalid")
        }
        return report
    }
    private func removeCPUObservers() {
        for observer in cpuLifecycleObservers { NotificationCenter.default.removeObserver(observer) }
        cpuLifecycleObservers.removeAll()
    }
}

private struct NativeGameSurface: UIViewRepresentable {
    let view: UIView
    func makeUIView(context: Context) -> UIView { view }
    func updateUIView(_ view: UIView, context: Context) {}
}
struct HallowNativeGameView: View {
    @ObservedObject var session: HallowNativeSession
    let close: () -> Void
    @Environment(\.scenePhase) private var scene
    var body: some View {
        ZStack(alignment: .topTrailing) {
            Color.black.ignoresSafeArea()
            NativeGameSurface(view: session.surface).ignoresSafeArea()
            if !session.ended {
                VStack { Spacer(); NativeKeyboardPad(onKey: session.key).frame(height: 88).padding(.horizontal) }
            }
            if !session.message.isEmpty { Text(session.message).padding().frame(maxWidth: .infinity, maxHeight: .infinity) }
            Button(session.ended ? "Back to library" : "Close game", action: close).padding()
        }.foregroundStyle(.white).task { session.start() }
            .onChange(of: scene) { _, phase in session.pause(phase != .active) }
            .interactiveDismissDisabled(!session.ended)
    }
}

// Native polling controls deliberately use virtual keys. They do not publish
// into the old Wine host's unrelated keyboard/gamepad slots. Character entry,
// relative mouse/raw input and XInput need their own native guest adapters.
private struct NativeKeyboardPad: UIViewRepresentable {
    let onKey: (UInt16, Bool) -> Void
    func makeUIView(context: Context) -> NativeKeyboardPadView {
        NativeKeyboardPadView(onKey: onKey)
    }
    func updateUIView(_ view: NativeKeyboardPadView, context: Context) { view.onKey = onKey }
    static func dismantleUIView(_ view: NativeKeyboardPadView, coordinator: ()) { view.releaseAll() }
}
private final class NativeKeyboardPadView: UIView {
    var onKey: (UInt16, Bool) -> Void
    private var buttons: [NativeKeyButton] = []
    init(onKey: @escaping (UInt16, Bool) -> Void) {
        self.onKey = onKey
        super.init(frame: .zero)
        let row = UIStackView()
        row.axis = .horizontal; row.spacing = 7; row.distribution = .fillEqually
        row.translatesAutoresizingMaskIntoConstraints = false
        for (title, code): (String, UInt16) in [
            ("W", 0x57), ("A", 0x41), ("S", 0x53), ("D", 0x44),
            ("Jump", 0x20), ("Sprint", 0xa0), ("Use", 0x45),
            ("Vehicle", 0x46), ("Enter", 0x0d), ("Menu", 0x1b)
        ] {
            let button = NativeKeyButton(title: title)
            button.onHeld = { [weak self] down in self?.onKey(code, down) }
            buttons.append(button); row.addArrangedSubview(button)
        }
        addSubview(row)
        NSLayoutConstraint.activate([
            row.leadingAnchor.constraint(equalTo: leadingAnchor), row.trailingAnchor.constraint(equalTo: trailingAnchor),
            row.topAnchor.constraint(equalTo: topAnchor, constant: 10), row.bottomAnchor.constraint(equalTo: bottomAnchor, constant: -10)
        ])
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    func releaseAll() { buttons.forEach { $0.releaseHeld() } }
    override func didMoveToWindow() { super.didMoveToWindow(); if window == nil { releaseAll() } }
}
private final class NativeKeyButton: UIButton {
    var onHeld: ((Bool) -> Void)?
    private var keyHeld = false
    init(title: String) {
        super.init(frame: .zero)
        setTitle(title, for: .normal); setTitleColor(.white, for: .normal)
        titleLabel?.font = .systemFont(ofSize: 13, weight: .semibold)
        titleLabel?.adjustsFontSizeToFitWidth = true
        layer.cornerRadius = 12; layer.borderWidth = 1; layer.borderColor = UIColor.white.cgColor
        backgroundColor = UIColor.black.withAlphaComponent(0.65)
        accessibilityLabel = title; isExclusiveTouch = false
        addTarget(self, action: #selector(press), for: [.touchDown, .touchDragEnter])
        addTarget(self, action: #selector(releaseHeld), for: [.touchUpInside, .touchUpOutside, .touchCancel, .touchDragExit])
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    @objc private func press() {
        guard !keyHeld else { return }; keyHeld = true; accessibilityValue = "Pressed"; onHeld?(true)
    }
    @objc func releaseHeld() {
        guard keyHeld else { return }; keyHeld = false; accessibilityValue = "Released"; onHeld?(false)
    }
}

@MainActor extension AppModel {
    func playThroughNativeRuntime() {
        guard canPlay, nativeLaunchTask == nil else { return }
        busy = true; launchPreparing = true; canCancelLaunch = true; lastError = nil
        UIApplication.shared.isIdleTimerDisabled = true
        let uptime = ProcessInfo.processInfo.systemUptime
        stage = "Opening your game…"; launchMessage = stage
        nativeLaunchTask = Task { [weak self] in
            guard let self else { return }
            defer { self.nativeLaunchTask = nil }
            @MainActor func note(_ phase: String) {
                let record: [String: Any] = ["phase": phase,
                    "build": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") ?? "unknown",
                    "secondsAfterPlay": ProcessInfo.processInfo.systemUptime - uptime,
                    "appState": UIApplication.shared.applicationState.rawValue]
                let url = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
                    .appendingPathComponent("hallow-native-preparation.json")
                if let data = try? JSONSerialization.data(withJSONObject: record, options: [.sortedKeys]) {
                    try? data.write(to: url, options: .atomic)
                }
            }
            do {
                note("connecting Telegram")
                guard ProcessInfo.processInfo.thermalState.rawValue < 2 else {
                    throw RuntimeFailure("DEVICE", "COOLING", "launch", "Let the phone cool before starting a game.")
                }
                let cloud = TelegramGameStore.shared, account = TelegramDownloadsModel.shared
                account.connect()
                let deadline = ProcessInfo.processInfo.systemUptime + 30
                while account.authorization != .ready || account.savedChatID == 0 {
                    try Task.checkCancellation()
                    guard ProcessInfo.processInfo.systemUptime < deadline else {
                        throw RuntimeFailure("FILES", "ACCOUNT", "launch", "Reconnect Telegram in Settings.")
                    }
                    try await Task.sleep(nanoseconds: 100_000_000)
                }
                let index = Bundle.main.bundleURL.appendingPathComponent("WindowsGame/game-inputs.json")
                let records = try JSONDecoder().decode([String: [String: String]].self, from: Data(contentsOf: index))
                let paths = Array(Set(records.values.compactMap { value -> String? in
                    guard let path = value["relative"], path.hasPrefix("root/game/"), !path.lowercased().hasSuffix(".rpf") else { return nil }
                    return String(path.dropFirst("root/game/".count))
                })).sorted()
                guard paths.contains(where: { $0.caseInsensitiveCompare("PlayGTAV.exe") == .orderedSame }) else {
                    throw RuntimeFailure("FILES", "LAUNCHER", "launch", "The game launcher is missing from the runtime manifest.")
                }
                note("checking uploaded startup files")
                try await cloud.ensureWebKitBootstrapUploaded(requiredPaths: paths)
                note("preparing cloud file cache")
                let folder = try await cloud.preparePlay()
                note("preparing startup files")
                try await cloud.prepareWebKitBootstrap(requiredPaths: paths)
                try Task.checkCancellation()
                let session = try HallowNativeSession(folder: folder, playUptime: uptime)
                session.onFinished = { [weak self] in
                    self?.busy = false; self?.launchPreparing = false; self?.canCancelLaunch = false
                }
                nativeSession = session; stage = "Starting game…"; launchMessage = stage
                note("native session ready")
            } catch {
                note(error is CancellationError ? "cancelled" : "failed: \(error.localizedDescription)")
                await TelegramGameStore.shared.releasePreparedWebKitCache()
                busy = false; launchPreparing = false; canCancelLaunch = false
                UIApplication.shared.isIdleTimerDisabled = false
                if error is CancellationError { stage = "Launch cancelled" }
                else { fail(error, component: "RUNTIME", stage: "launch") }
            }
        }
    }
    func endNativeGame() {
        nativeLaunchTask?.cancel()
        guard let session = nativeSession else { return }
        if session.ended { nativeSession = nil }
        else { session.cancel() }
    }
}
#endif
