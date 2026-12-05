#if PC_WEBKIT_GAME_MAIN
import Foundation
import SwiftUI
import RuntimeCore
import UIKit

@MainActor extension AppModel {
    func playThroughWebKit() {
        guard canPlay, webKitLaunchTask == nil else { return }
        let playUptime = ProcessInfo.processInfo.systemUptime
        busy = true; launchPreparing = true; waitingForMacPreparation = false
        UIApplication.shared.isIdleTimerDisabled = true
        canCancelLaunch = true; canResumeGame = false; lastError = nil
        stage = "Opening game files…"; launchMessage = stage
        webKitLaunchTask = Task { @MainActor [weak self] in
            guard let self else { return }
            defer {
                self.webKitLaunchTask = nil
                if self.webKitSession == nil { UIApplication.shared.isIdleTimerDisabled = false }
            }
            @MainActor func note(_ phase: String) {
                let report: [String: Any] = ["phase": phase,
                    "build": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") ?? "unknown",
                    "secondsAfterPlay": ProcessInfo.processInfo.systemUptime - playUptime,
                    "appState": UIApplication.shared.applicationState.rawValue,
                    "telegram": TelegramDownloadsModel.shared.launchConnectionState]
                if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys]),
                   let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first {
                    try? data.write(to: documents.appendingPathComponent("hallow-webkit-preparation.json"), options: .atomic)
                }
            }
            var preparedCloud = false
            do {
                guard let resources = Bundle.main.resourceURL?.appendingPathComponent("WindowsGame"),
                      FileManager.default.fileExists(atPath: resources.appendingPathComponent("game-inputs.json").path)
                else { throw RuntimeFailure("RUNTIME", "ASSETS_MISSING", "launch", "This build is missing its Windows runtime resources.") }
                let windows = resources.appendingPathComponent("root"),cloud = TelegramGameStore.shared
                guard let manifest = cloud.manifest, !manifest.files.isEmpty else {
                    throw RuntimeFailure("FILES", "CLOUD_GAME_MISSING", "launch", "Connect the uploaded Telegram game before pressing Play.")
                }
                    guard manifest.files.allSatisfy({ manifest.complete($0) }) else {
                        throw RuntimeFailure("FILES", "UPLOAD_INCOMPLETE", "launch", "Finish uploading the game before starting its cloud session.")
                    }
                    launchMessage = "Connecting your saved Telegram game files…"; stage = launchMessage
                    let telegram = TelegramDownloadsModel.shared; telegram.connect()
                    let deadline = ProcessInfo.processInfo.systemUptime + 30
                    var lastConnectionNote: TimeInterval = 0
                    while telegram.authorization != .ready || telegram.savedChatID == 0 {
                        try Task.checkCancellation()
                        let now = ProcessInfo.processInfo.systemUptime
                        if now - lastConnectionNote >= 1 { note("connecting Telegram"); lastConnectionNote = now }
                        guard ProcessInfo.processInfo.systemUptime < deadline else {
                            throw RuntimeFailure("FILES", "ACCOUNT_CONNECTION", "launch", "Reconnect Telegram in Settings to access your saved game files.")
                        }
                        try await Task.sleep(nanoseconds: 100_000_000)
                    }
                    let data = try Data(contentsOf: resources.appendingPathComponent("game-inputs.json"))
                    let records = try JSONDecoder().decode([String: [String: String]].self, from: data)
                    let bootstrap = Array(Set(records.values.compactMap { entry -> String? in
                        guard let path = entry["relative"], path.hasPrefix("root/game/"), !path.lowercased().hasSuffix(".rpf") else { return nil }
                        return String(path.dropFirst("root/game/".count))
                    })).sorted()
                    guard bootstrap.contains(where: { $0.caseInsensitiveCompare("GTA5.exe") == .orderedSame }) else {
                        throw RuntimeFailure("FILES", "BOOTSTRAP_MISSING", "launch", "The game executable is missing from this build's input manifest.")
                    }
                    launchMessage = "Finishing your Telegram game upload…"; stage = launchMessage
                    note("migrating startup files to Telegram")
                    try await cloud.ensureWebKitBootstrapUploaded(requiredPaths: bootstrap)
                    let game = try await cloud.preparePlay()
                    preparedCloud = true
                    try Task.checkCancellation()
                    launchMessage = "Preparing cached game startup files…"; stage = launchMessage
                    note("preparing startup cache")
                    try await cloud.prepareWebKitBootstrap(requiredPaths: bootstrap)
                    let fileHost = try cloud.takePreparedWebKitFiles(windowsRoot: windows)
                try Task.checkCancellation()
                let services = HallowWebKitServices(gameFolder: game, fileHost: fileHost, fileSource: "telegram-cloud-cache")
                let session = HallowWebKitSession(service: services, playUptime: playUptime)
                session.onProgress = { [weak self] _ in self?.stage = "Starting GTA V…" }
                session.onFinished = { [weak self] report in
                    guard let self else { return }
                    self.busy = false; self.launchPreparing = false; self.canCancelLaunch = false
                    if let error = report["error"] as? String {
                        self.fail(RuntimeFailure("RUNTIME", "WINDOWS_STARTUP", "launch", error), component: "RUNTIME", stage: "launch")
                    } else { self.status = self.container == nil ? .notInstalled : .imported; self.stage = "Game session ended" }
                }
                webKitSession = session
                stage = "Starting GTA V…"; launchMessage = stage
            } catch is CancellationError {
                note("cancelled")
                if preparedCloud { await TelegramGameStore.shared.releasePreparedWebKitCache() }
                busy = false; launchPreparing = false; canCancelLaunch = false
                status = container == nil ? .notInstalled : .imported; stage = "Launch cancelled"
            } catch {
                note("failed")
                if preparedCloud { await TelegramGameStore.shared.releasePreparedWebKitCache() }
                busy = false; launchPreparing = false; canCancelLaunch = false
                fail(error, component: "RUNTIME", stage: "launch")
            }
        }
    }
    func endWebKitGame() {
        webKitLaunchTask?.cancel()
        webKitSession?.stop(); webKitSession = nil
        busy = false; launchPreparing = false; canCancelLaunch = false
        UIApplication.shared.isIdleTimerDisabled = false
    }
}
#endif
