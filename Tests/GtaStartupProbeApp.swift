// SPDX-License-Identifier: GPL-2.0-or-later
// Isolated, bounded execution of unchanged real Windows GTA startup code.
import SwiftUI
import Foundation
import CryptoKit
import Darwin
import UIKit
import UniformTypeIdentifiers

private enum GtaStartupSession { static let id = UUID().uuidString }
private enum GtaStartupFolderStore {
    private static var bookmarkFile: URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("gta-startup-folder.bookmark")
    }
    static func resolve() -> URL? {
        guard let data = try? Data(contentsOf: bookmarkFile) else { return nil }
        var stale = false
        guard let url = try? URL(resolvingBookmarkData: data, options: [.withoutUI], relativeTo: nil,
                                 bookmarkDataIsStale: &stale), !stale else { return nil }
        return url
    }
    static func save(_ folder: URL) throws {
        let data = try folder.bookmarkData(options: [.minimalBookmark], includingResourceValuesForKeys: nil, relativeTo: nil)
        try data.write(to: bookmarkFile, options: .atomic)
    }
}

@MainActor private enum GtaStartupLifecycle {
    private static var events: [[String: Any]] = []
    static func record(_ phase: ScenePhase) {
        let state = phase == .active ? "active" : phase == .background ? "background" : "inactive"
        events.append(["phase": state, "uptimeSeconds": ProcessInfo.processInfo.systemUptime])
        let report: [String: Any] = ["runID": GtaStartupSession.id, "events": events,
                                   "backgroundObserved": events.contains { $0["phase"] as? String == "background" }]
        let url = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("gta-startup-lifecycle.json")
        if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys]) {
            try? data.write(to: url, options: .atomic)
        }
    }
}

@main struct GtaStartupProbeApp: App {
    var body: some Scene { WindowGroup { GtaStartupProbeView() } }
}

private struct GtaMetalOutput: UIViewRepresentable {
    func makeUIView(context: Context) -> UIView {
        guard let raw = pc_jf_metal_surface_host_create() else { return UIView() }
        return Unmanaged<UIView>.fromOpaque(raw).takeRetainedValue()
    }
    func updateUIView(_ uiView: UIView, context: Context) { }
}

private struct GtaStartupProbeView: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var status = "Starting Windows GTA compatibility experiment"
    @State private var details = "Real executable; partial assets; no gameplay qualification"
    @State private var running = false
    @State private var choosingFolder = false
    private var usesSelectedFolder: Bool { ProcessInfo.processInfo.arguments.contains("--choose-game-folder") }
    @MainActor private func start(with folder: URL?) async {
        guard !running else { return }
        running = true
        status = "Running Windows startup diagnostic"
        let result = await Task.detached(priority: .userInitiated) {
            GtaStartupRunner.execute(selectedGameRoot: folder)
        }.value
        status = result.0; details = result.1
    }
    var body: some View {
        VStack(spacing: 14) {
            Text("GTA startup experiment").font(.title)
            Text(status).font(.headline)
            GtaMetalOutput().frame(height: 150).accessibilityLabel("Actual Metal output")
            if usesSelectedFolder && !running {
                Button("Choose local GTA V folder") { choosingFolder = true }
                Text("Select the folder containing GTA5.exe in On My iPhone. Files are opened in place.")
                    .font(.caption)
            }
            ScrollView {
                Text(details).font(.system(.caption, design: .monospaced))
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            Text("Metal output stays black until the game submits a frame. Surface creation is not gameplay proof.")
                .font(.caption).foregroundStyle(.secondary)
        }.padding().onAppear {
            UIApplication.shared.isIdleTimerDisabled = true
            GtaStartupLifecycle.record(scenePhase)
        }.onChange(of: scenePhase) { _, next in GtaStartupLifecycle.record(next) }.task {
            if usesSelectedFolder { status = "Choose the installed game folder"; return }
            await start(with: GtaStartupFolderStore.resolve())
        }.fileImporter(isPresented: $choosingFolder, allowedContentTypes: [.folder]) { result in
            switch result {
            case .success(let folder): Task { await start(with: folder) }
            case .failure(let error): status = "Folder selection failed"; details = error.localizedDescription
            }
        }
    }
}

private enum GtaStartupRunner {
    private static let lock = NSLock()
    private static var cached: (String, String)?

    static func execute(selectedGameRoot: URL? = nil) -> (String, String) {
        lock.lock(); defer { lock.unlock() }
        if let cached { return cached }
        let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let out = documents.appendingPathComponent("gta-startup-check.json")
        let raw = documents.appendingPathComponent("gta-startup-runtime.json")
        let began = ProcessInfo.processInfo.systemUptime
        var scopedFolder: URL?
        defer { scopedFolder?.stopAccessingSecurityScopedResource() }
        var report: [String: Any] = [
            "schemaVersion": 1, "runID": GtaStartupSession.id,
            "diagnosticBuildID": Bundle.main.object(forInfoDictionaryKey: "PCGDiagnosticBuildID") as? String ?? "MISSING",
            "scope": "PHYSICAL REAL WINDOWS GTA STARTUP DIAGNOSTIC",
            "hardwareModel": String(cString: pc_probe_hardware()),
            "osVersion": ProcessInfo.processInfo.operatingSystemVersionString,
            "status": "RUNNING", "cpuBackend": "Blink with native NT/Metal services",
            "jitEnabled": false, "debuggerState": pc_probe_debugger_attached(),
            "debuggerPreparationRequested": false, "hostExecutableAllocationRequested": false,
            "networkRequested": false, "completeGameAssetsPresent": false,
            "gtaGameplayTested": false, "renderedPixelsVerified": false,
            "requestedStartScreenDeadlineMilliseconds": 10000, "standaloneGta10SecondsQualified": false,
            "standaloneGta60SecondsQualified": false, "offlineDisconnectedTested": false
        ]
        func persist() {
            let formatter = ISO8601DateFormatter()
            formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
            report["recordedAt"] = formatter.string(from: Date())
            if let data = try? JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys]) {
                try? data.write(to: out, options: .atomic)
            }
        }
        persist()
        do {
            guard pc_probe_debugger_attached() == 0,
                  let root = Bundle.main.url(forResource: "gta-startup-root", withExtension: nil),
                  let nls = Bundle.main.url(forResource: "nls", withExtension: nil) else {
                throw NSError(domain: "Startup experiment preconditions", code: 1)
            }
            let manifest = try JSONSerialization.jsonObject(with: Data(contentsOf: root.appendingPathComponent("startup-inputs.json"))) as? [String: Any] ?? [:]
            guard manifest["diagnosticBuildID"] as? String == report["diagnosticBuildID"] as? String else {
                throw NSError(domain: "Diagnostic build identity", code: 10)
            }
            guard let hashes = manifest["inputSHA256"] as? [String: String],
                  let main = manifest["mainRelativePath"] as? String,
                  (main == "game/GTA5.exe" || (["game/winsock-smoke.exe","game/crypt32-smoke.exe","game/opengl-lifecycle-smoke.exe","game/runtime-services-smoke.exe","game/present-main.exe","game/memory-status.exe"].contains(main) && manifest["authoredWindowsFixture"] as? Bool == true)),
                  manifest["completeGameAssetsPresent"] as? Bool == false else {
                throw NSError(domain: "Startup input identity", code: 2)
            }
            let gameRoot: URL
            if let selected = selectedGameRoot, main == "game/GTA5.exe" {
                guard main == "game/GTA5.exe", manifest["separateGameRoot"] as? Bool == true,
                      selected.isFileURL, selected.startAccessingSecurityScopedResource() else {
                    throw NSError(domain: "Selected game folder access", code: 8)
                }
                scopedFolder = selected
                guard try selected.resourceValues(forKeys: [.isDirectoryKey]).isDirectory == true else {
                    throw NSError(domain: "Select the folder containing GTA5.exe", code: 9)
                }
                gameRoot = selected
                report["selectedGameFolderOpenedInPlace"] = true
                report["gameFolderCopied"] = false
                report["gameFolderSelectionUsedPublicDocumentPicker"] = true
            } else {
                gameRoot = root.appendingPathComponent("game")
                report["selectedGameFolderOpenedInPlace"] = false
            }
            // Hash files incrementally, avoiding another whole-image copy while
            // the interpreter itself mirrors guest memory for this experiment.
            for (name, expected) in hashes {
                guard !name.hasPrefix("/"), !name.split(separator: "/").contains("..") else {
                    throw NSError(domain: "Startup input path", code: 3)
                }
                let file = name.hasPrefix("game/") ? gameRoot.appendingPathComponent(String(name.dropFirst(5))) : root.appendingPathComponent(name)
                let stream = try FileHandle(forReadingFrom: file)
                defer { try? stream.close() }
                var hasher = SHA256()
                while let data = try stream.read(upToCount: 1024 * 1024), !data.isEmpty { hasher.update(data: data) }
                guard hasher.finalize().map({ String(format: "%02x", $0) }).joined() == expected else {
                    throw NSError(domain: "Startup input bytes changed", code: 4)
                }
            }
            if let selectedGameRoot, scopedFolder != nil {
                try GtaStartupFolderStore.save(selectedGameRoot)
                report["localGameFolderBookmarkSaved"] = true
            }
            report["gameExecutableSHA256"] = manifest["gameExecutableSHA256"]
            report["mainExecutableSHA256"] = manifest["mainExecutableSHA256"] ?? manifest["gameExecutableSHA256"]
            report["authoredWindowsFixture"] = manifest["authoredWindowsFixture"] as? Bool ?? false
            report["inputSHA256"] = hashes
            report["missingStaticImportLibraries"] = manifest["missingStaticImportLibraries"]
            report["phase"] = "Original Wine loader executing unchanged Windows executable"
            if let ca = Bundle.main.url(forResource: "cacert", withExtension: "pem") {
                Darwin.setenv("MADEIRA_CA_BUNDLE", ca.path, 1)
            }
            persist()
            let sliceBudget = manifest["sliceInstructionBudget"] as? Int ?? 20000
            let timeoutMilliseconds = manifest["diagnosticTimeoutMilliseconds"] as? Int ?? 60000
            guard (1...10_000_000).contains(sliceBudget) else {
                throw NSError(domain: "Startup slice budget", code: 6)
            }
            guard (1...180_000).contains(timeoutMilliseconds) else {
                throw NSError(domain: "Bounded diagnostic deadline", code: 7)
            }
            let splitRoots = manifest["separateGameRoot"] as? Bool ?? false
            report["sliceInstructionBudget"] = sliceBudget
            report["diagnosticTimeoutMilliseconds"] = timeoutMilliseconds
            report["extendedDiagnostic"] = timeoutMilliseconds > 60000
            report["separateGameRoot"] = splitRoots
            let strings = ["probe", root.path, nls.path, gameRoot.path,
                           URL(fileURLWithPath: main).lastPathComponent, raw.path, String(timeoutMilliseconds), String(sliceBudget)]
                          + (splitRoots ? ["split-roots"] : [])
            let pointers: [UnsafeMutablePointer<CChar>?] = strings.map { $0.withCString { Darwin.strdup($0) } }
            guard pointers.allSatisfy({ $0 != nil }) else {
                pointers.forEach { Darwin.free($0) }
                throw NSError(domain: "Startup argument allocation", code: 5)
            }
            var args = pointers
            let code = args.withUnsafeMutableBufferPointer { pc_gta_startup_probe(Int32($0.count), $0.baseAddress) }
            pointers.forEach { Darwin.free($0) }
            report["harnessReturnCode"] = code
            if let data = try? Data(contentsOf: raw),
               let diagnostic = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
                report["diagnostic"] = diagnostic
                report["status"] = "DIAGNOSTIC COMPLETE — GTA startup unqualified"
                if manifest["authoredWindowsFixture"] as? Bool == true {
                    let independent = manifest["authoredFixtureKind"] as? String
                    let crypt32 = main == "game/crypt32-smoke.exe"
                    let opengl = main == "game/opengl-lifecycle-smoke.exe"
                    let services = main == "game/runtime-services-smoke.exe"
                    var passed = diagnostic["returned"] as? Int == 1 && diagnostic["returnValue"] as? Int == (independent != nil ? 0 : services ? 94 : opengl ? 93 : crypt32 ? 92 : 91) &&
                        diagnostic["adapterStatus"] as? Int == 0 && diagnostic["harnessExitCode"] as? Int == 0
                    let observations = diagnostic["fixtureExports"] as? [String: Any] ?? [:]
                    if independent == "presentation" {
                        passed = passed && observations["PresentProcessChecks"] as? Int == 0x7ffffe &&
                            observations["PresentProcessStage"] as? Int == 22
                    } else if independent == "memory-status" {
                        passed = passed && observations["MemoryStatusChecks"] as? Int == 0x1fffe &&
                            observations["MemoryStatusStage"] as? Int == 16
                    }
                    let kind = independent?.uppercased() ?? (services ? "RUNTIME SERVICES" : opengl ? "OPENGL LIFECYCLE" : crypt32 ? "CRYPT32" : "WINSOCK")
                    report[independent != nil ? "authoredFixturePassed" : services ? "runtimeServicesFixturePassed" : opengl ? "openglLifecycleFixturePassed" : crypt32 ? "crypt32FixturePassed" : "winsockFixturePassed"] = passed
                    report["authoredFixtureKind"] = independent
                    report["status"] = passed ? "WINDOWS \(kind) FIXTURE PASS — GTA startup unqualified" : "WINDOWS \(kind) FIXTURE FAILED"
                }
            } else { throw NSError(domain: "Startup diagnostic report missing", code: Int(code)) }
        } catch {
            report["status"] = "EXPERIMENT FAILED"; report["error"] = String(describing: error)
        }
        report["runMilliseconds"] = (ProcessInfo.processInfo.systemUptime - began) * 1000
        report["debuggerStateAfter"] = pc_probe_debugger_attached()
        persist()
        let result = (report["status"] as? String ?? "FAILED", (try? String(contentsOf: out, encoding: .utf8)) ?? "Report unavailable")
        cached = result
        return result
    }
}
