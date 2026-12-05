import SwiftUI
import Foundation
import CryptoKit
import UIKit
import Darwin

@main struct PreparedGameApp: App {
    var body: some Scene { WindowGroup { PreparedGameView() } }
}

private struct PreparedGameView: View {
    @StateObject private var game = PreparedGameController()
    var body: some View {
        VStack(spacing: 10) {
            HStack {
                Text("Windows Tetris · JSNOW").font(.headline)
                Spacer()
                Button("Exit") { game.key(0x1b) }.disabled(!game.running)
            }
            if let image = game.image {
                Image(uiImage: image).resizable().interpolation(.none).aspectRatio(contentMode: .fit)
            } else {
                Color.black.overlay(Text("Starting the Windows game…").foregroundStyle(.white))
            }
            Text(game.status).font(.caption).lineLimit(3)
            HStack {
                Button("←") { game.key(0x25) }
                Button("Rotate") { game.key(0x26) }
                Button("→") { game.key(0x27) }
                Button("Down") { game.key(0x28) }
                Button("Drop") { game.key(0x20) }
            }.buttonStyle(.borderedProminent).disabled(!game.running)
            if !game.running {
                Button("Play with touch controls") { game.start(automated: false) }.buttonStyle(.borderedProminent)
            }
        }.padding().background(Color.black.opacity(0.95)).preferredColorScheme(.dark)
            .task { if !game.started { game.start(automated: true) } }
    }
}

private final class PreparedGameController: ObservableObject, @unchecked Sendable {
    @Published var image: UIImage?
    @Published var status = "Preparing the original Windows executable"
    @Published var running = false
    var started = false
    private let lock = NSLock()
    private var windows: OpaquePointer?
    private var session: OpaquePointer?
    private var automated = false
    private var frames = 0
    private var boardHashes: [String] = []
    private var thermalStates: [Int] = []

    func key(_ value: UInt32) {
        lock.lock()
        if let windows { _ = jn_prepared_win32_key(windows, value) }
        lock.unlock()
    }

    func start(automated: Bool) {
        guard !running else { return }
        started = true; running = true
        status = automated ? "Checking the original game’s input and rendering" : "Touch controls active"
        DispatchQueue.global(qos: .userInitiated).async { self.run(automated: automated) }
    }

    private func receive(_ pixels: UnsafePointer<UInt8>, width: UInt32, height: UInt32) {
        let data = Data(bytes: pixels, count: Int(width) * Int(height) * 4)
        var hash: UInt64 = 14_695_981_039_346_656_037
        for row in 14..<min(454, Int(height)) {
            for column in 14..<min(234, Int(width)) {
                for component in 0..<4 {
                    hash ^= UInt64(data[(row * Int(width) + column) * 4 + component])
                    hash = hash &* 1_099_511_628_211
                }
            }
        }
        if boardHashes.count < 64 { boardHashes.append(String(format: "%016llx", hash)) }
        frames += 1
        thermalStates.append(ProcessInfo.processInfo.thermalState.rawValue)
        if let provider = CGDataProvider(data: data as CFData),
           let bitmap = CGImage(width: Int(width), height: Int(height), bitsPerComponent: 8, bitsPerPixel: 32,
               bytesPerRow: Int(width) * 4, space: CGColorSpaceCreateDeviceRGB(),
               bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedLast.rawValue | CGBitmapInfo.byteOrder32Big.rawValue),
               provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent) {
            let image = UIImage(cgImage: bitmap)
            DispatchQueue.main.async { self.image = image }
        }
        if automated {
            let keys: [UInt32] = [0x27, 0x26, 0x20, 0x25, 0x20, 0x1b]
            if frames <= keys.count { key(keys[frames - 1]) }
        }
    }

    private func run(automated: Bool) {
        self.automated = automated; frames = 0; boardHashes = []; thermalStates = []
        var report: [String: Any] = ["schema": "jsnow.prepared-game-device/1", "runID": UUID().uuidString,
            "build": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") ?? "unknown",
            "processID": ProcessInfo.processInfo.processIdentifier, "automatedInputs": automated,
            "scope": "Original GPL Windows Tetris via prepared native code; intermediate GDI game",
            "runtimeCodeGeneration": false, "AAAQualified": false, "fpsQualified": false,
            "debuggerBefore": jn_cpu_debugger_state()]
        let began = ProcessInfo.processInfo.systemUptime
        do {
            guard jn_cpu_debugger_state() == 0,
                  let executableURL = Bundle.main.url(forResource: "tetris", withExtension: "exe"),
                  let manifestURL = Bundle.main.url(forResource: "preparation", withExtension: "json") else {
                throw NSError(domain: "JSnowGame", code: 1)
            }
            let original = try Data(contentsOf: executableURL)
            let digest = SHA256.hash(data: original).map { String(format: "%02x", $0) }.joined()
            let manifest = try JSONSerialization.jsonObject(with: Data(contentsOf: manifestURL)) as? [String: Any]
            guard digest == manifest?["inputSHA256"] as? String, let windows = jn_prepared_win32_create() else {
                throw NSError(domain: "JSnowGame", code: 2)
            }
            report["inputSHA256"] = digest
            var hooks = JNPreparedGDIHooks()
            hooks.context = Unmanaged.passUnretained(self).toOpaque()
            hooks.present = { context, pixels, width, height in
                guard let context, let pixels else { return }
                Unmanaged<PreparedGameController>.fromOpaque(context).takeUnretainedValue().receive(pixels, width: width, height: height)
            }
            jn_prepared_win32_hooks(windows, &hooks)
            var backend = jn_prepared_win32_backend(windows)
            var createStatus: Int32 = 0
            let prepared = original.withUnsafeBytes { raw in
                jn_prepared_session_create(raw.baseAddress?.assumingMemoryBound(to: UInt8.self), raw.count, &backend, &createStatus)
            }
            guard let prepared else { jn_prepared_win32_destroy(windows); throw NSError(domain: "JSnowGame", code: Int(createStatus)) }
            lock.lock(); self.windows = windows; self.session = prepared; lock.unlock()
            var result = JNPreparedResult()
            var slices = 0
            var runtimeStatus: Int32 = 0
            repeat {
                runtimeStatus = jn_prepared_session_step(prepared, 2048, &result)
                slices += 1
                if ProcessInfo.processInfo.systemUptime - began > (automated ? 60 : 14_400) { jn_prepared_session_cancel(prepared) }
            } while runtimeStatus == Int32(JN_PREPARED_BUDGET)
            lock.lock(); self.windows = nil; self.session = nil; lock.unlock()
            report["runtimeStatus"] = runtimeStatus; report["nativeInstructions"] = result.native_instructions
            report["interpreterInstructions"] = result.interpreter_instructions; report["apiCalls"] = result.api_calls
            report["executionSlices"] = slices; report["frames"] = frames; report["boardHashes"] = boardHashes
            report["tlsCallbacksCompleted"] = result.tls_callbacks_completed
            report["windowsExited"] = result.exited; report["windowsExitCode"] = result.exit_code
            report["stopAddress"] = String(format: "0x%llx", result.stop_address)
            report["stopTarget"] = String(format: "0x%llx", result.stop_target)
            report["elapsedSeconds"] = ProcessInfo.processInfo.systemUptime - began
            report["thermalStatesObserved"] = Array(Set(thermalStates)).sorted()
            report["debuggerAfter"] = jn_cpu_debugger_state()
            let passed = runtimeStatus == 0 && result.exited == 1 && result.exit_code == 0 && result.interpreter_instructions == 0
                && frames >= (automated ? 6 : 1) && jn_cpu_debugger_state() == 0
            report["passed"] = passed
            report["status"] = passed ? "ORIGINAL_WINDOWS_GAME_RENDER_INPUT_EXIT_COMPLETED" : "ORIGINAL_WINDOWS_GAME_STOPPED"
            jn_prepared_session_destroy(prepared); jn_prepared_win32_destroy(windows)
            DispatchQueue.main.async {
                self.running = false
                self.status = passed ? "Windows game exited normally. Play again with touch controls." : "Game stopped. Diagnostic report saved."
            }
        } catch {
            report["status"] = "ORIGINAL_GAME_START_ERROR"; report["error"] = String(describing: error); report["passed"] = false
            DispatchQueue.main.async { self.running = false; self.status = "Game startup stopped. Diagnostic report saved." }
        }
        let directory = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let name = automated ? "jsnow-prepared-game-auto.json" : "jsnow-prepared-game-touch.json"
        if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys, .prettyPrinted]) {
            try? data.write(to: directory.appendingPathComponent(name), options: .atomic)
        }
    }
}
