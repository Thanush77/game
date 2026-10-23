import SwiftUI
import MetalKit
import GameController
import AVFoundation
import RuntimeCore

/// Original, redistributable acceptance workload. No PC-game compatibility claim.
@MainActor final class HallowArenaSession: ObservableObject {
    @Published private(set) var score = 0
    @Published private(set) var hits = 0
    @Published private(set) var status = "Collect mint lights. Avoid coral lights."
    @Published private(set) var fps = 0.0
    @Published private(set) var paused = false
    @Published private(set) var finished = false
    @Published private(set) var steering = false
    @Published private(set) var position = "80, 80"
    @Published private(set) var error: String?
    @Published var sound = true
    let id = UUID().uuidString
    let validation: Bool
    let level: ArenaLevel
    private let telegramEvidence: [String: Any]?
    var simulation: ArenaSimulation
    var input = ArenaInput()
    private var clock = ArenaClock()
    private var lastTime: Double?
    private var activeSeconds = 0.0
    private var lastReport = 0.0
    private var frames = 0, submittedFrames = 0, skippedGPUFrames = 0, completedFrames = 0, presentationCount = 0
    private var finalReason: String?
    private var frameTimes: [Double] = [], cpuTimes: [Double] = [], gpuTimes: [Double] = []
    private var samples: [[String: Any]] = []
    private var touchEvents = 0, controllerSamples = 0, scriptedSamples = 0
    private var touchMovementSteps = 0
    private var pauseCount = 0, resumeCount = 0
    private var gpuReadbackDistinct = 0
    private var audioScheduled = 0, audioCompleted = 0
    private var metalDevice = "unavailable"
    private let audioEngine = AVAudioEngine()
    private let player = AVAudioPlayerNode()
    private var tone: AVAudioPCMBuffer?
    private var audioReady = false
    private let started = Date()
    private var touchTarget: CGPoint?
    let reportURL: URL

    init(level: ArenaLevel, validation: Bool = false, telegramEvidence: [String: Any]? = nil) throws {
        self.level = level; self.validation = validation; self.telegramEvidence = telegramEvidence
        simulation = try ArenaSimulation(level: level)
        let reports = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("HallowLab", isDirectory: true)
        try FileManager.default.createDirectory(at: reports, withIntermediateDirectories: true)
        reportURL = reports.appendingPathComponent("arena-\(id).json")
        writeReport(reason: "started")
    }
    func setDevice(_ name: String) { metalDevice = name }
    func fail(_ message: String) { error = message; stop(reason: "error") }
    func touch(_ location: CGPoint?) {
        guard !finished, !paused else { return }
        touchTarget = location
        steering = location != nil
        if location != nil { touchEvents += 1; if touchEvents == 1 { playTone() } }
        else { input = .init() }
    }
    func setPaused(_ value: Bool) {
        guard !finished, paused != value else { return }
        paused = value; lastTime = nil; clock.reset(); input = .init(); touchTarget = nil; steering = false
        if value { pauseCount += 1; player.stop() } else { resumeCount += 1 }
        writeReport(reason: value ? "paused" : "resumed")
    }
    func update(now: Double) -> Double? {
        guard !finished, !paused else { lastTime = nil; return nil }
        guard ProcessInfo.processInfo.thermalState.rawValue < 2 else {
            status = "Paused while iPhone cools."; setPaused(true); return nil
        }
        guard let previous = lastTime else { lastTime = now; return nil }
        lastTime = now
        let elapsed = max(0, now - previous)
        activeSeconds += elapsed; frames += 1
        if frameTimes.count < 36_000 { frameTimes.append(elapsed * 1000) }
        let before = ProcessInfo.processInfo.systemUptime
        if let pad = GCController.controllers().first?.extendedGamepad {
            input = .init(x: Int(pad.leftThumbstick.xAxis.value * 1000), y: -Int(pad.leftThumbstick.yAxis.value * 1000))
            controllerSamples += 1
        } else if validation {
            // Explicit authored replay, never counted as touch/controller evidence.
            let tick = simulation.tick
            input = .init(x: tick % 360 < 180 ? 900 : -900, y: tick % 480 < 240 ? 700 : -700)
            scriptedSamples += 1
            if scriptedSamples == 2 { playTone() }
        } else if let target = touchTarget {
            let dx = target.x - Double(simulation.playerX) / 256
            let dy = target.y - Double(simulation.playerY) / 256
            let scale = max(30, sqrt(dx * dx + dy * dy))
            input = .init(x: Int(dx / scale * 1000), y: Int(dy / scale * 1000))
        } else { input = .init() }
        let oldScore = simulation.score, oldHits = simulation.hits
        for _ in 0..<clock.consume(seconds: elapsed) {
            let oldX = simulation.playerX, oldY = simulation.playerY
            simulation.step(input)
            if touchTarget != nil, !validation,
               oldX != simulation.playerX || oldY != simulation.playerY { touchMovementSteps += 1 }
        }
        if simulation.score != oldScore || simulation.hits != oldHits { playTone() }
        if cpuTimes.count < 36_000 { cpuTimes.append((ProcessInfo.processInfo.systemUptime - before) * 1000) }
        if activeSeconds - lastReport >= 2 {
            score = simulation.score; hits = simulation.hits
            position = "\(simulation.playerX / 256), \(simulation.playerY / 256)"
            let recent = Array(frameTimes.suffix(120))
            fps = recent.isEmpty ? 0 : 1000 * Double(recent.count) / recent.reduce(0, +)
            samples.append(["activeSeconds": activeSeconds,
                            "footprintBytes": HostMetrics.sample().physicalFootprintBytes ?? 0,
                            "thermal": HostMetrics.sample().thermalState,
                            "tick": simulation.tick, "score": score])
            if samples.count > 1800 { samples.removeFirst() }
            lastReport = activeSeconds; writeReport(reason: "running")
        }
        if validation && activeSeconds >= 20 { stop(reason: "authored-validation-completed") }
        return elapsed
    }
    func gpuCompleted(milliseconds: Double, distinctPixels: Int?) {
        completedFrames += 1
        if milliseconds.isFinite && milliseconds >= 0 && gpuTimes.count < 36_000 { gpuTimes.append(milliseconds) }
        if let distinctPixels { gpuReadbackDistinct = distinctPixels }
        if finished { writeReport(reason: finalReason ?? "finished") }
    }
    func submitted() { submittedFrames += 1 }
    func skippedGPU() { skippedGPUFrames += 1 }
    func presented() { presentationCount += 1; if finished { writeReport(reason: finalReason ?? "finished") } }
    private func playTone() {
        guard sound else { return }
        do {
            if !audioReady {
                try AVAudioSession.sharedInstance().setCategory(.ambient, options: [.mixWithOthers])
                guard let format = AVAudioFormat(standardFormatWithSampleRate: 48_000, channels: 1),
                      let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 3840), let data = buffer.floatChannelData?[0] else { return }
                buffer.frameLength = 3840
                for i in 0..<3840 { data[i] = Float(sin(Double(i) * 880 * 2 * .pi / 48_000)) * 0.12 * Float(1 - Double(i) / 3840) }
                tone = buffer; audioEngine.attach(player); audioEngine.connect(player, to: audioEngine.mainMixerNode, format: format)
                try audioEngine.start(); audioReady = true
            }
            guard let tone else { return }
            if !audioEngine.isRunning { try audioEngine.start() }
            player.scheduleBuffer(tone, completionCallbackType: .dataPlayedBack) { [weak self] _ in
                Task { @MainActor in self?.audioCompleted += 1 }
            }
            player.play(); audioScheduled += 1
        } catch { status = "Audio unavailable; game remains playable." }
    }
    func stop(reason: String = "player-exit") {
        guard !finished else { return }
        finished = true; finalReason = reason; input = .init(); touchTarget = nil; player.stop(); audioEngine.stop()
        score = simulation.score; hits = simulation.hits
        writeReport(reason: reason)
    }
    private func percentile(_ values: [Double], _ p: Double) -> Double {
        guard !values.isEmpty else { return 0 }
        let sorted = values.sorted(); return sorted[min(sorted.count - 1, Int(Double(sorted.count - 1) * p))]
    }
    private func writeReport(reason: String) {
        var report: [String: Any] = [
            "schema": 1, "sessionID": id, "game": "HALLOW Arena (original test game)",
            "buildID": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown",
            "environment": HostMetrics.testEnvironment, "architecture": HostMetrics.architecture,
            "cpuExecution": "local iPhone native signed Swift", "gpuExecution": metalDevice,
            "telegramRole": telegramEvidence == nil ? "No Telegram transfer in this session; local verified data package" : "Game level restored from Telegram and locally SHA-256 verified",
            "started": ISO8601DateFormatter().string(from: started), "reason": reason,
            "finished": finished, "activeSeconds": activeSeconds, "resolution": [1280, 720], "targetFPS": 60,
            "simulationHz": 60, "simulationTicks": simulation.tick, "droppedSimulationSteps": clock.droppedSteps,
            "score": simulation.score, "hits": simulation.hits, "stateSHA256": simulation.snapshot.digest,
            "drawCallbacksWithTiming": frames, "submittedFrames": submittedFrames, "skippedBusyGPUFrames": skippedGPUFrames,
            "completedGPUFrames": completedFrames, "presentedDrawableCallbacks": presentationCount,
            "gpuReadbackDistinctSamples": gpuReadbackDistinct,
            "frameIntervalMedianMs": percentile(frameTimes, 0.5), "frameIntervalP95Ms": percentile(frameTimes, 0.95),
            "simulationCPUMedianMs": percentile(cpuTimes, 0.5), "simulationCPUP95Ms": percentile(cpuTimes, 0.95),
            "gpuMedianMs": percentile(gpuTimes, 0.5), "gpuP95Ms": percentile(gpuTimes, 0.95),
            "touchEvents": touchEvents, "controllerSamples": controllerSamples, "scriptedSamples": scriptedSamples,
            "touchMovementSteps": touchMovementSteps,
            "playerPositionPixels": [Double(simulation.playerX) / 256, Double(simulation.playerY) / 256],
            "pauseCount": pauseCount, "resumeCount": resumeCount, "audioEngineStarted": audioReady,
            "audioBuffersScheduled": audioScheduled, "audioPlaybackCallbacks": audioCompleted,
            "samples": samples,
            "limitations": ["Frame callbacks are not photodiode latency or proof of visible user perception.",
                             "GPU readback checks drawn pixels; it is not a screenshot of the display.",
                             "Audio callbacks do not prove audible output.", "No CPU utilization, GPU utilization, energy, battery or GTA FPS claim."]
        ]
        if let telegramEvidence { report["telegramTransfer"] = telegramEvidence }
        if let error { report["error"] = error }
        do {
            let encoded = try JSONSerialization.data(withJSONObject: report, options: [.sortedKeys, .prettyPrinted])
            try encoded.write(to: reportURL, options: .atomic)
            try encoded.write(to: reportURL.deletingLastPathComponent().appendingPathComponent("latest-arena.json"), options: .atomic)
        } catch { self.error = "Could not save the session measurements." }
    }
}

private struct ArenaQuad { var rectangle: SIMD4<Float>; var color: SIMD4<Float> }

/// Three reusable shared buffers bound CPU/GPU work without waiting on the main
/// thread. A busy GPU drops a draw instead of accumulating stale frame work.
@MainActor private final class ArenaRenderer: NSObject, MTKViewDelegate {
    var session: HallowArenaSession
    private let queue: MTLCommandQueue
    private let pipeline: MTLRenderPipelineState
    private let buffers: [MTLBuffer]
    private var nextBuffer = 0
    private let inflight = DispatchSemaphore(value: 3)
    private var readbackDone = false
    private let maxQuads = 4096
    init(view: MTKView, session: HallowArenaSession) throws {
        self.session = session
        guard let device = MTLCreateSystemDefaultDevice(), let queue = device.makeCommandQueue() else { throw ArenaError.invalidLevel }
        self.queue = queue
        view.device = device; view.colorPixelFormat = .bgra8Unorm
        view.clearColor = MTLClearColor(red: 0.018, green: 0.028, blue: 0.05, alpha: 1)
        view.preferredFramesPerSecond = 60; view.autoResizeDrawable = false; view.drawableSize = CGSize(width: 1280, height: 720)
        view.framebufferOnly = false
        let shader = """
        #include <metal_stdlib>
        using namespace metal;
        struct Quad { float4 rect; float4 color; };
        struct Out { float4 position [[position]]; float4 color; };
        vertex Out arenaVertex(uint v [[vertex_id]], uint i [[instance_id]],
                               constant Quad *q [[buffer(0)]], constant float2 &world [[buffer(1)]]) {
            const float2 corners[6] = {float2(0,0),float2(1,0),float2(0,1),float2(0,1),float2(1,0),float2(1,1)};
            float2 p = q[i].rect.xy + corners[v] * q[i].rect.zw;
            Out out; out.position = float4(p.x / world.x * 2 - 1, 1 - p.y / world.y * 2, 0, 1);
            out.color = q[i].color; return out;
        }
        fragment float4 arenaFragment(Out in [[stage_in]]) { return in.color; }
        """
        let library = try device.makeLibrary(source: shader, options: nil)
        let descriptor = MTLRenderPipelineDescriptor()
        descriptor.vertexFunction = library.makeFunction(name: "arenaVertex")
        descriptor.fragmentFunction = library.makeFunction(name: "arenaFragment")
        descriptor.colorAttachments[0].pixelFormat = .bgra8Unorm
        pipeline = try device.makeRenderPipelineState(descriptor: descriptor)
        buffers = try (0..<3).map { _ in
            guard let buffer = device.makeBuffer(length: 4096 * MemoryLayout<ArenaQuad>.stride, options: .storageModeShared) else { throw ArenaError.invalidLevel }
            return buffer
        }
        super.init(); view.delegate = self; session.setDevice(device.name)
    }
    nonisolated func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {}
    nonisolated func draw(in view: MTKView) { MainActor.assumeIsolated { drawFrame(view) } }
    private func drawFrame(_ view: MTKView) {
        _ = session.update(now: ProcessInfo.processInfo.systemUptime)
        guard !session.paused, !session.finished else { return }
        guard inflight.wait(timeout: .now()) == .success else { session.skippedGPU(); return }
        guard let drawable = view.currentDrawable, let descriptor = view.currentRenderPassDescriptor,
              let command = queue.makeCommandBuffer(), let encoder = command.makeRenderCommandEncoder(descriptor: descriptor) else { inflight.signal(); return }
        let buffer = buffers[nextBuffer]; nextBuffer = (nextBuffer + 1) % buffers.count
        let quads = buffer.contents().bindMemory(to: ArenaQuad.self, capacity: maxQuads)
        var count = 0
        func quad(_ x: Float, _ y: Float, _ w: Float, _ h: Float, _ color: SIMD4<Float>) {
            guard count < maxQuads else { return }
            quads[count] = .init(rectangle: .init(x, y, w, h), color: color); count += 1
        }
        let sim = session.simulation
        let width = Float(sim.level.width), height = Float(sim.level.height)
        for x in stride(from: 0, to: sim.level.width, by: 64) { quad(Float(x), 0, 1, height, .init(0.05, 0.08, 0.12, 1)) }
        for y in stride(from: 0, to: sim.level.height, by: 64) { quad(0, Float(y), width, 1, .init(0.05, 0.08, 0.12, 1)) }
        for r in sim.level.obstacles { quad(Float(r.x), Float(r.y), Float(r.width), Float(r.height), .init(0.14, 0.2, 0.3, 1)) }
        for b in sim.bodies where b.active {
            quad(Float(b.x) / 256 - 5, Float(b.y) / 256 - 5, 10, 10,
                 b.collectible ? .init(0.55, 0.95, 0.74, 1) : .init(0.95, 0.35, 0.38, 1))
        }
        quad(Float(sim.playerX) / 256 - 12, Float(sim.playerY) / 256 - 12, 24, 24, .init(0.4, 0.7, 1, 1))
        var world = SIMD2<Float>(width, height)
        encoder.setRenderPipelineState(pipeline); encoder.setVertexBuffer(buffer, offset: 0, index: 0)
        encoder.setVertexBytes(&world, length: MemoryLayout<SIMD2<Float>>.stride, index: 1)
        encoder.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: count); encoder.endEncoding()
        var readback: MTLBuffer?
        let bytesPerRow = 1280 * 4
        if !readbackDone, let destination = view.device?.makeBuffer(length: bytesPerRow * 720, options: .storageModeShared),
           let blit = command.makeBlitCommandEncoder() {
            blit.copy(from: drawable.texture, sourceSlice: 0, sourceLevel: 0, sourceOrigin: .init(),
                      sourceSize: .init(width: 1280, height: 720, depth: 1), to: destination, destinationOffset: 0,
                      destinationBytesPerRow: bytesPerRow, destinationBytesPerImage: bytesPerRow * 720)
            blit.endEncoding(); readback = destination; readbackDone = true
        }
        let semaphore = inflight, capturedReadback = readback
        command.addCompletedHandler { [weak session] buffer in
            semaphore.signal()
            var distinct: Int?
            if let capturedReadback, buffer.status == .completed {
                let bytes = capturedReadback.contents().bindMemory(to: UInt32.self, capacity: 1280 * 720)
                var colors = Set<UInt32>()
                for i in stride(from: 0, to: 1280 * 720, by: 97) { colors.insert(bytes[i]) }
                distinct = colors.count
            }
            let gpuMs = max(0, buffer.gpuEndTime - buffer.gpuStartTime) * 1000
            let colors = distinct, succeeded = buffer.status == .completed
            Task { @MainActor in
                if succeeded { session?.gpuCompleted(milliseconds: gpuMs, distinctPixels: colors) }
                else { session?.fail("Metal could not complete a frame.") }
            }
        }
        drawable.addPresentedHandler { [weak session] _ in Task { @MainActor in session?.presented() } }
        command.present(drawable); session.submitted(); command.commit()
    }
}

private struct ArenaSurface: UIViewRepresentable {
    let session: HallowArenaSession
    func makeCoordinator() -> Coordinator { Coordinator() }
    func makeUIView(context: Context) -> MTKView {
        let view = MTKView(frame: .zero)
        // SwiftUI owns hit testing; the render surface never competes for input.
        view.isUserInteractionEnabled = false
        do { context.coordinator.renderer = try ArenaRenderer(view: view, session: session) }
        catch { session.fail("The Metal renderer could not start.") }
        return view
    }
    func updateUIView(_ view: MTKView, context: Context) {
        if let renderer = context.coordinator.renderer, renderer.session !== session {
            renderer.session.stop(reason: "session-replaced")
            renderer.session = session
            session.setDevice(view.device?.name ?? "unavailable")
        }
        view.isPaused = session.paused || session.finished
    }
    static func dismantleUIView(_ view: MTKView, coordinator: Coordinator) { view.isPaused = true; view.delegate = nil; coordinator.renderer = nil }
    final class Coordinator { var renderer: ArenaRenderer? }
}

struct HallowArenaGameView: View {
    @ObservedObject var session: HallowArenaSession
    @Environment(\.scenePhase) private var scenePhase
    let exit: () -> Void
    var body: some View {
        VStack(spacing: 8) {
            HStack {
                Text("HALLOW ARENA").font(.headline)
                Spacer()
                Text("\(session.score) collected · \(session.hits) hits · \(session.fps, specifier: "%.1f") FPS").font(.caption.monospacedDigit())
                Button(session.paused ? "Resume" : "Pause") { session.setPaused(!session.paused) }.accessibilityIdentifier("arena.pause")
                Button("Exit") { session.stop(); exit() }.accessibilityIdentifier("arena.exit")
            }
            GeometryReader { geometry in
                ArenaSurface(session: session).allowsHitTesting(false)
                    .overlay {
                        Rectangle().fill(Color.clear).contentShape(Rectangle())
                            .gesture(DragGesture(minimumDistance: 0)
                                .onChanged { value in
                                    guard geometry.size.width > 0, geometry.size.height > 0 else { return }
                                    session.touch(CGPoint(x: value.location.x / geometry.size.width * Double(session.level.width),
                                                          y: value.location.y / geometry.size.height * Double(session.level.height)))
                                }.onEnded { _ in session.touch(nil) })
                            .accessibilityLabel("Arena game field").accessibilityIdentifier("arena.field")
                    }
            }.aspectRatio(1280.0 / 720, contentMode: .fit)
                .overlay { if session.paused { Text("Paused — tap Resume").padding().background(.ultraThinMaterial, in: Capsule()) } }
            HStack {
                Text(session.error ?? (session.finished ? "Session complete. Measurements saved on this iPhone." : session.status)).font(.caption)
                Spacer()
                Toggle("Sound", isOn: $session.sound).fixedSize().font(.caption)
            }
            Text(session.validation ? "Authored validation replay · input is scripted" : "Touch and hold to steer · or use a paired controller")
                .font(.caption).foregroundStyle(.secondary)
            Text("Blue square: \(session.position) · \(session.steering ? "STEERING" : "release to stop")")
                .font(.caption.monospacedDigit()).foregroundStyle(session.steering ? Color.mint : Color.secondary)
        }.padding().background(Color.black).preferredColorScheme(.dark)
            .onChange(of: scenePhase) { _, phase in if phase != .active { session.setPaused(true) } }
            .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.interruptionNotification)) { _ in session.setPaused(true) }
            .onDisappear { session.stop() }
    }
}

@MainActor final class HallowArenaLibrary: ObservableObject {
    @Published var session: HallowArenaSession?
    @Published var preparing = false
    @Published var message = "An original game included with HALLOW."
    @Published var ready = false
    @Published var receipt: VerifiedDataPackageStore.Receipt?
    private let store: VerifiedDataPackageStore
    init() {
        let root = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("HallowDataPackages", isDirectory: true)
        store = VerifiedDataPackageStore(root: root)
    }
    func prepare(play: Bool = false, validation: Bool = false, levelData: Data? = nil, telegramEvidence: [String: Any]? = nil) async {
        guard !play || session == nil else { return }
        guard !preparing else { return }; preparing = true; defer { preparing = false }
        do {
            let encoder = JSONEncoder(); encoder.outputFormatting = [.sortedKeys]
            let data = try levelData ?? encoder.encode(ArenaLevel())
            guard data.count <= 16_384 else { throw ArenaError.invalidLevel }
            let candidateLevel = try JSONDecoder().decode(ArenaLevel.self, from: data)
            try candidateLevel.validate()
            guard candidateLevel.objectCount <= 2000 else { throw ArenaError.invalidLevel }
            let version = String(HallowDataManifest.hash(data).prefix(16))
            let (manifest, chunks) = try HallowDataManifest.make(packageID: "hallow.arena", version: version, files: ["level.json": data])
            receipt = try await store.install(manifest) { reference in
                guard let data = chunks[reference.sha256] else { throw DataPackageError.corruptChunk }; return data
            }
            let installed = try await store.resource("level.json", packageID: "hallow.arena")
            let level = try JSONDecoder().decode(ArenaLevel.self, from: installed); try level.validate()
            ready = true; message = "Engine 1 · level verified · ready to play."
            if play { session = try HallowArenaSession(level: level, validation: validation, telegramEvidence: telegramEvidence) }
        } catch { ready = false; message = "Preparation failed. Tap Prepare to retry; your other games are preserved." }
    }
    func prepareTelegram(play: Bool = true, validation: Bool = false, engineStorage: Bool = false) async {
        guard !preparing else { return }; preparing = true
        message = "Saving the original Arena level to your Telegram Saved Messages and verifying its download…"
        do {
            let artifact = engineStorage ? FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
                .appendingPathComponent("HallowLab/engine-upload.bin") : nil
            let (data, evidence) = try await HallowArenaTelegram.roundTrip(artifactURL: artifact)
            preparing = false
            if engineStorage {
                message = "Remote engine stored in Telegram, downloaded and verified. No game code executed on this iPhone."
                return
            }
            await prepare(play: play, validation: validation, levelData: data, telegramEvidence: evidence)
            if ready { message = "Telegram level downloaded and verified. Engine ready." }
        } catch HallowArenaTelegram.Failure.authentication {
            HallowArenaTelegram.record(stage: "authentication-required", error: HallowArenaTelegram.Failure.authentication)
            preparing = false; message = "Connect Telegram in Settings → Downloads, then try again."
        } catch {
            HallowArenaTelegram.record(stage: "round-trip-failed", error: error)
            preparing = false; message = "Telegram could not finish the Arena transfer. Check the connection and retry."
            // Bounded diagnostics contain no account identifiers or server text.
            let report: [String: Any] = ["status": "FAIL", "stage": "arena-telegram-round-trip",
                                        "errorType": String(reflecting: type(of: error)),
                                        "buildID": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown"]
            let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("HallowLab")
            try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys]) {
                try? data.write(to: folder.appendingPathComponent("arena-telegram-error.json"), options: .atomic)
            }
        }
    }
}

@MainActor struct HallowArenaLibraryView: View {
    @StateObject private var library: HallowArenaLibrary
    @Environment(\.dismiss) private var dismiss
    init(library: HallowArenaLibrary? = nil) { _library = StateObject(wrappedValue: library ?? HallowArenaLibrary()) }
    var body: some View {
        NavigationStack {
            Form {
                Section("HALLOW Arena") {
                    Text("Collect mint lights, avoid coral hazards, and steer around walls. This original native game is included with HALLOW.")
                    Text(library.message).foregroundStyle(.secondary)
                    if library.preparing { ProgressView("Verifying game resources…") }
                    Button(library.ready ? "Verify resources" : "Prepare Engine") { Task { await library.prepare() } }.disabled(library.preparing)
                    Button("Play Arena") { Task { await library.prepare(play: true) } }.disabled(library.preparing).accessibilityIdentifier("arena.play")
                    Button("Save to Telegram and Play") { Task { await library.prepareTelegram() } }.disabled(library.preparing)
                    Text("Saves this small original game level to your own Saved Messages, downloads it again, and verifies it before play.").font(.caption)
                }
                Section("Engine Manager") {
                    LabeledContent("Engine", value: "HALLOW Arena 1 (included)")
                    LabeledContent("Execution", value: "On this iPhone")
                    LabeledContent("Graphics", value: "Metal · 1280 × 720 · target 60 FPS")
                    if let receipt = library.receipt {
                        LabeledContent("Verified data", value: "\(receipt.resourceBytes) bytes")
                        LabeledContent("Reused data", value: "\(receipt.reusedBytes) bytes")
                    }
                    Text("Game data is verified with SHA-256. The engine is included in the app. This test does not run GTA V.").font(.caption)
                }
                Section("Controls and performance") {
                    Text("Touch and hold the field to steer, or use the left stick of a paired controller. Pause before switching apps; returning requires Resume.")
                    Text("The game displays measured frame rate and saves bounded timing, memory, thermal and input-source counts under HALLOW/HallowLab in Files. No touch coordinates or account details are recorded.").font(.caption)
                }
            }.navigationTitle("Play Arena").toolbar { Button("Done") { dismiss() } }
        }.preferredColorScheme(.dark)
            .fullScreenCover(item: $library.session) { session in HallowArenaGameView(session: session) { library.session = nil } }
    }
}
extension HallowArenaSession: Identifiable {}
