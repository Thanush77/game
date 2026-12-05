// SPDX-License-Identifier: GPL-3.0-or-later
#if PC_HALLOW_UNIFIED_MAIN && JSNOW_PHASE0_NATIVE
import SwiftUI

/// Explicit developer launch mode. Calls the same production upload, catalog,
/// player and save paths with a private, pinned free-title package. It never
/// fabricates a reply, controls outcome, account or gameplay result.
@MainActor final class HallowPreparedTelegramCheck: ObservableObject {
    @Published private(set) var message = ""
    @Published private(set) var running = false
    static var requested: Bool {
        let args=ProcessInfo.processInfo.arguments
        return args.contains("--jsnow-prepared-telegram-check") || args.contains("--jsnow-gta-bake-input")
            || args.contains("--jsnow-gta-asset-input") || args.contains("--jsnow-gta-middleware-input")
    }
    private var task: Task<Void,Never>?
    private var report = [String:Any](), methods = [String:Int](), transfers = [[String:Any]]()
    private var sourceMessages = [Int64:String](), sourceFiles = [Int64:(String,Bool,Int64)]()
    private var owner: Int64 = 0
    private var directory: URL?
    private var completionLease = UIBackgroundTaskIdentifier.invalid
    private var stage = "starting", lastHeartbeat = 0.0
    private enum Failure: Error { case invalid, authentication, upload, catalog, launch, game, save, restore, timeout }
    private func write(_ stage: String) {
        self.stage = stage
        report["stage"] = stage; report["message"] = message
        report["requests"] = methods; report["titleTransfers"] = transfers
        report["updatedUTC"] = ISO8601DateFormatter().string(from: Date())
        report["applicationState"] = UIApplication.shared.applicationState.rawValue
        if let directory, let bytes = try? JSONSerialization.data(withJSONObject: report,options: [.prettyPrinted,.sortedKeys]) {
            try? bytes.write(to: directory.appendingPathComponent("status.json"),options: .atomic)
        }
    }
    private func observe(_ method: String,_ fields: [String:Any],_ value: [String:Any]) {
        methods[method,default: 0] += 1
        if method == "sendMessage", let chat = (fields["chat_id"] as? NSNumber)?.int64Value, chat != owner {
            report["allSendsToSavedMessages"] = false
        }
        if method == "getMessages" {
            for message in value["messages"] as? [[String:Any]] ?? [] {
                guard let id = (message["id"] as? NSNumber)?.int64Value, let name = sourceMessages[id],
                      let content = message["content"] as? [String:Any], let doc = content["document"] as? [String:Any],
                      let file = doc["document"] as? [String:Any], let fid = (file["id"] as? NSNumber)?.int64Value,
                      let size = (file["size"] as? NSNumber)?.int64Value else {continue}
                let local = file["local"] as? [String:Any], path = local?["path"] as? String ?? ""
                sourceFiles[fid] = (name,!path.isEmpty && FileManager.default.fileExists(atPath: path),size)
            }
        }
        if method == "downloadFile", let fid = (fields["file_id"] as? NSNumber)?.int64Value,
           let source = sourceFiles[fid] {
            let local = value["local"] as? [String:Any], path = local?["path"] as? String ?? ""
            transfers.append(["path":source.0,"bytes":source.2,"localFileExistedBefore":source.1,
                "completed":local?["is_downloading_completed"] as? Bool ?? false,
                "returnedFileExists":!path.isEmpty && FileManager.default.fileExists(atPath: path)])
        }
        if ProcessInfo.processInfo.systemUptime-lastHeartbeat > 1 {
            lastHeartbeat = ProcessInfo.processInfo.systemUptime;write(stage)
        }
    }
    private func wait(_ seconds: Double,_ condition: () -> Bool) async throws {
        let deadline = ProcessInfo.processInfo.systemUptime+seconds
        while !condition() {
            try Task.checkCancellation()
            guard ProcessInfo.processInfo.systemUptime < deadline else {throw Failure.timeout}
            if ProcessInfo.processInfo.systemUptime-lastHeartbeat > 2 {
                lastHeartbeat = ProcessInfo.processInfo.systemUptime;write(stage)
            }
            try await Task.sleep(nanoseconds: 250_000_000)
        }
    }
    func start(library: HaloCloudLibraryModel,prepared: HallowPreparedLibrary) {
        guard Self.requested, task == nil else {return}
        running = true
        task = Task { [weak self] in
            guard let self else {return}
            defer {
                self.running = false; HallowExistingTelegram.observer = nil;prepared.progressObserver = nil;UIApplication.shared.isIdleTimerDisabled = false
                if self.completionLease != .invalid {UIApplication.shared.endBackgroundTask(self.completionLease);self.completionLease = .invalid}
            }
            do {
                let arguments = ProcessInfo.processInfo.arguments
                guard let at = arguments.firstIndex(of: "--run-id"),at+1 < arguments.count else {throw Failure.invalid}
                let run = arguments[at+1]
                guard run.range(of: "^[a-zA-Z0-9-]{1,80}$",options: .regularExpression) != nil else {throw Failure.invalid}
                let restore = arguments.contains("--jsnow-cloud-restore-check")
                let useExisting = restore || arguments.contains("--jsnow-use-existing-upload")
                UIApplication.shared.isIdleTimerDisabled = true
                let documents = FileManager.default.urls(for: .documentDirectory,in: .userDomainMask)[0]
                let directory = documents.appendingPathComponent("HallowPreparedChecks/"+run)
                guard !FileManager.default.fileExists(atPath: directory.path) else {throw Failure.invalid}
                try FileManager.default.createDirectory(at: directory,withIntermediateDirectories: true)
                self.directory = directory
                prepared.progressObserver = { [weak self,weak prepared] _ in
                    guard let self,let prepared else {return}
                    self.report["nativeFlow"] = prepared.validation;self.write(self.stage)
                }
                self.report = ["schema":"jsnow.prepared-telegram-device/1","status":"RUNNING","runID":run,
                    "buildID":Bundle.main.object(forInfoDictionaryKey:"CFBundleVersion") ?? "", "restorePass":restore,
                    "liveTelegram":true,"injectedTelegramReplies":false,"externalGameHost":false,
                    "allSendsToSavedMessages":true,"phase0Complete":false,"manualControlsConfirmed":false,
                    "aaaGameplayQualified":false,"fps120Qualified":false,"tenPercentQualified":false,"fiveHourHeatQualified":false]
                self.message = "Connecting your Telegram library…"; self.write("connecting")
                let telegram = TelegramDownloadsModel.shared
                telegram.connect()
                try await self.wait(40) {telegram.authorization == .ready || [.phone,.email,.unsupported,.disconnected].contains(telegram.authorization)}
                guard telegram.authorization == .ready else {throw Failure.authentication}
                let td = HallowExistingTelegram(ready:{telegram.authorization == .ready},generation:{telegram.accountEpoch},call:{try await telegram.call($0,$1)})
                let me = try await td.send(["@type":"getMe"])
                guard let account = (me["id"] as? NSNumber)?.int64Value,account > 0 else {throw Failure.authentication}
                self.owner = account
                HallowExistingTelegram.observer = {[weak self] in self?.observe($0,$1,$2)}
                let gtaCode=arguments.contains("--jsnow-gta-bake-input")
                let gtaAssets=arguments.contains("--jsnow-gta-asset-input")
                let gtaMiddleware=arguments.contains("--jsnow-gta-middleware-input")
                guard [gtaCode,gtaAssets,gtaMiddleware].filter({$0}).count <= 1 else {throw Failure.invalid}
                if gtaCode || gtaAssets || gtaMiddleware {
                    try await self.gtaBakeInput(td:td,telegram:telegram,documents:documents,directory:directory,assets:gtaAssets,middleware:gtaMiddleware)
                    return
                }
                let source = documents.appendingPathComponent("HallowPreparedIntake/LibreQuake")
                let manifest = try Data(contentsOf: source.appendingPathComponent(HallowPreparedTitle.filename))
                _ = try HallowPreparedTitle.read(manifest)
                let package = HallowGameIntegrity.hash(manifest)
                self.report["packageSHA256"] = package;self.report["existingAccountReady"] = true
                let commit: HallowCatalogCommit
                if useExisting {
                    self.message = "Restoring your Telegram game…"; self.write("discovering")
                    while library.loading {try await Task.sleep(nanoseconds:250_000_000)}
                    await library.refresh()
                    prepared.inspect(library.savedUploads)
                    try await self.wait(90) {prepared.selections.values.contains(where: {$0.packageSHA256 == package})}
                    guard let selection = prepared.selections.values.first(where: {$0.packageSHA256 == package}) else {throw Failure.catalog}
                    commit = selection.commit
                } else {
                    self.message = "Uploading the prepared game to Telegram…"; self.write("uploading")
                    // A dedicated journal preserves any other unfinished user
                    // upload. This is the actual product uploader, not a mock.
                    let support = FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0]
                    let uploader = HallowNativeUpload(td:td,root:support.appendingPathComponent("HallowPreparedCheckUploads/librequake-v1"),
                        catalogFilesRoot:telegram.cacheRoot,generation:{telegram.accountEpoch},preparation:HallowGamePreparationStore.shared)
                    let progress = uploader.$confirmedBytes.sink { [weak self,weak uploader] bytes in
                        guard let self,let uploader else {return}
                        self.report["confirmedUploadBytes"] = bytes;self.report["totalUploadBytes"] = uploader.totalBytes
                        self.write("uploading")
                    }
                    var uploaded: HallowCatalogCommit?
                    await uploader.upload(folder:source) {value in try library.uploadCompleted(value);uploaded = value}
                    progress.cancel()
                    guard let uploaded,!uploader.hasPending else {
                        self.report["uploadFailure"] = uploader.failureInfo
                        self.report["uploadMessage"] = uploader.status
                        throw Failure.upload
                    }
                    commit = uploaded
                    prepared.inspect(library.savedUploads)
                    try await self.wait(90) {prepared.selections[commit.digest] != nil}
                }
                self.report["catalogSHA256"] = commit.digest
                for file in commit.inventory.value.files {
                    for (part,source) in file.parts.enumerated() {self.sourceMessages[source.message] = file.path+"#\(part)"}
                }
                self.message = "Loading verified Telegram game files…"; self.write("loading-game")
                guard prepared.canPlay(commit) else {throw Failure.launch}
                prepared.play(commit,automaticExercise:true,freshRestoreID:restore ? run:nil)
                try await self.wait(900) {prepared.playing != nil || (!prepared.busy && !prepared.message.isEmpty)}
                guard let player = prepared.playing?.player else {
                    self.report["loadMessage"] = prepared.message;self.report["nativeFlow"] = prepared.validation;throw Failure.launch
                }
                self.message = "Playing the real prepared game…"; self.write("native-game")
                try await self.wait(90) {player.automaticExerciseFinished || player.validationFailure != nil}
                guard player.validationFailure == nil,player.automaticExerciseFinished else {
                    self.report["gameFailure"] = player.validationFailure ?? "unknown";throw Failure.game
                }
                self.report["nativeFlow"] = prepared.validation
                if restore {
                    guard prepared.validation["cloudSaveRestored"] as? Bool == true,
                          prepared.validation["freshHomeBeforeRestore"] as? Bool == true else {throw Failure.restore}
                }
                self.message = "Saving progress to Telegram…"; self.write("saving")
                // Keep this explicit observation alive until its final receipt
                // is written, even if the user backgrounds the library. The
                // product save owns its independent, shorter background lease.
                self.completionLease = UIApplication.shared.beginBackgroundTask(withName:"HALLOW save observation") { [weak self] in
                    self?.task?.cancel()
                }
                player.exitFromValidation()
                UIApplication.shared.isIdleTimerDisabled = true
                if let file = player.validationSaveFile {
                    try FileManager.default.copyItem(at:file,to:directory.appendingPathComponent("exit-save.sav"))
                }
                try await self.wait(240) {!prepared.busy}
                guard prepared.validation["saveSyncAcknowledged"] as? Bool == true else {
                    self.report["saveMessage"] = prepared.message;self.report["nativeFlow"] = prepared.validation;throw Failure.save
                }
                self.report["nativeFlow"] = prepared.validation
                self.report["status"] = "ACTUAL_TELEGRAM_NATIVE_GAME_AND_ACKNOWLEDGED_SAVE"+(restore ? "_FRESH_CLOUD_RESTORE":"")
                self.message = "Game and progress verified through Telegram.";self.write("complete")
            } catch {
                self.report["status"] = "INCOMPLETE"; self.report["failureType"] = String(reflecting: type(of:error))
                self.report["failure"] = String(describing:error)
                self.message = "The current step needs attention; your files and progress are kept.";self.write("stopped")
            }
        }
    }
    private func gtaBakeInput(td:HallowExistingTelegram,telegram:TelegramDownloadsModel,documents:URL,directory:URL,assets:Bool,middleware:Bool) async throws {
        guard !(assets && middleware) else {throw Failure.invalid}
        let epoch=telegram.accountEpoch,account=owner
        let current:() throws -> Void = {
            try Task.checkCancellation()
            guard telegram.authorization == .ready,telegram.accountEpoch==epoch else {throw HallowSavedCatalogError.wrongAccount}
        }
        let inventory=FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0]
            .appendingPathComponent("PCGames/Telegram/GTA5/manifest.json")
        let bytes=try Data(contentsOf:inventory)
        let commit=try HallowCatalogCommit(inventory:bytes,owner:account)
        guard commit.inventory.value.game=="GTA5" else {throw Failure.invalid}
        self.report["schema"]=middleware ? "jsnow.gta-middleware-input-device/1":assets ? "jsnow.gta-asset-input-device/1":"jsnow.gta-bake-input-device/1"
        self.report["game"]="GTA5";self.report["gameExecuted"]=false;self.report["canPlay"]=false
        self.report["manifestSHA256"]=HallowGameIntegrity.hash(bytes)
        self.report["catalogSHA256"]=commit.digest
        self.report["declaredGameBytes"]=commit.inventory.total
        self.report["declaredGameFiles"]=commit.inventory.value.files.count
        self.report["declaredGameParts"]=commit.inventory.entries.count
        self.report["preexistingContentChecksums"]=false
        let client=HallowSavedCatalogClient(td:{try await td.send($0)},requireCurrent:current,filesRoot:telegram.cacheRoot)
        self.message="Connecting your stored GTA V files…";self.write("checking-gta-documents")
        try await client.verifyAvailability(commit)
        try current();self.report["metadataPartsResolved"]=commit.inventory.entries.count
        // The real manifest declares these base archives as 27,703,808 and
        // 44,112,896 bytes. The shared recovery path retains its per-file and
        // total bounds, computes actual hashes and never rewrites originals.
        let paths=middleware ? ["bink2w64.dll"]:assets ? ["common.rpf","x64a.rpf"]:["GTA5.exe","PlayGTAV.exe"]
        self.report["selectedOriginalPaths"]=paths
        for file in commit.inventory.value.files where paths.contains(file.path) {
            for (index,part) in file.parts.enumerated() {self.sourceMessages[part.message]=file.path+"#\(index)"}
        }
        let recoveryStage=middleware ? "recovering-gta-middleware":assets ? "recovering-gta-assets":"recovering-gta-code"
        self.message=middleware ? "Reading your GTA V video library…":assets ? "Preparing your GTA V assets…":"Preparing your GTA V code…";self.write(recoveryStage)
        let output=directory.appendingPathComponent("Source")
        let recovered=try await HallowLegacyBakeInput.recover(commit,paths:paths,client:client,into:output,current:current) {name,count in
            self.report["recoveringFile"]=name;self.report["recoveredFileBytes"]=count
            if ProcessInfo.processInfo.systemUptime-self.lastHeartbeat>1 {
                self.lastHeartbeat=ProcessInfo.processInfo.systemUptime;self.write(recoveryStage)
            }
        }
        let checks=try await Self.inspectGTAInput(recovered,root:output,archives:assets)
        try current()
        let encoder=JSONEncoder();encoder.outputFormatting=[.sortedKeys,.prettyPrinted]
        try encoder.encode(checks).write(to:directory.appendingPathComponent(middleware ? "middleware-requirements.json":assets ? "archive-inspection.json":"code-requirements.json"),options:.atomic)
        self.report[middleware ? "middlewareFiles":assets ? "assetFiles":"codeFiles"]=recovered.files.map {["path":$0.path,"bytes":$0.bytes,"sha256":$0.sha256] as [String:Any]}
        self.report[middleware ? "recoveredMiddlewareBytes":assets ? "recoveredAssetBytes":"recoveredCodeBytes"]=recovered.files.reduce(Int64(0),{$0+$1.bytes})
        self.report["sourceInventorySHA256"]=recovered.inventorySHA256
        self.report["status"]=middleware ? "ACTUAL_TELEGRAM_GTA_MIDDLEWARE_INPUT_RECOVERED_NOT_GAMEPLAY":assets ? "ACTUAL_TELEGRAM_GTA_ASSET_INPUT_RECOVERED_NOT_GAMEPLAY":"ACTUAL_TELEGRAM_GTA_BAKER_INPUT_RECOVERED_NOT_GAMEPLAY"
        self.message=middleware ? "Your GTA V video library is ready for JSNOW inspection.":assets ? "Your GTA V assets are ready for JSNOW preparation.":"Your GTA V code is ready for JSNOW preparation.";self.write("complete")
    }
    nonisolated private static func inspectGTAInput(_ recovered:HallowLegacyBakeInput.Receipt,root:URL,archives:Bool) async throws -> [HallowGameInspection] {
        try recovered.files.map {file in
            try Task.checkCancellation()
            let bytes=try Data(contentsOf:root.appendingPathComponent(file.path),options:.mappedIfSafe)
            guard bytes.count==file.bytes,HallowGameIntegrity.hash(bytes)==file.sha256 else {throw Failure.invalid}
            let input=HallowGameIntegrity.File(index:file.index,path:file.path,size:file.bytes,sha256:file.sha256,parts:[])
            var inspection=HallowGameInspection.inspect(bytes.prefix(65_536),file:input)
            if archives {
                guard inspection.format=="rage-rpf7" else {throw Failure.invalid}
                return inspection
            }
            guard inspection.format=="windows-pe64" else {throw Failure.invalid}
            inspection.requirements=try HallowPERequirements.capture(file:input,readBudget:HallowPERequirements.maximumReadBytes) {offset,count in
                guard offset>=0,count>=0,offset<=bytes.count,Int64(count)<=Int64(bytes.count)-offset else {throw Failure.invalid}
                return bytes.subdata(in:Int(offset)..<(Int(offset)+count))
            }
            return inspection
        }
    }
}
#endif
