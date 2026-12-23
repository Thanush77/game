// SPDX-License-Identifier: GPL-3.0-or-later
#if PC_HALLOW_UNIFIED_MAIN && JSNOW_PHASE0_NATIVE
import SwiftUI

/// The existing HALLOW account supplies data; this linked native adapter owns
/// the qualified small title. There is no bot, broker, downloaded executable,
/// second Telegram login, or live Mac game process.
@MainActor final class HallowPreparedLibrary: ObservableObject {
    struct Session: Identifiable {
        let id = UUID()
        let player: Phase0PlayerController
    }
    private struct Base: Codable {
        let owner: Int64, package: String, parent: String?
    }
    @Published private(set) var message = ""
    @Published private(set) var busy = false
    @Published var playing: Session?
    @Published private(set) var selections = [String:HallowPreparedSelection]()
    private let td: HaloCloudTelegramRequesting, cache: URL, generation: () -> UInt64, authorized: () -> Bool
    private let root: URL
    private var inspection: Task<Void,Never>?, operation: Task<Void,Never>?
    private var operationID: UUID?
    private var player: Phase0PlayerController?, playerKey: String?, playerEpoch: UInt64?
    private var invalidated = false
    init(td: HaloCloudTelegramRequesting,cache: URL,generation: @escaping () -> UInt64,authorized: @escaping () -> Bool) {
        self.td = td; self.cache = cache; self.generation = generation; self.authorized = authorized
        root = FileManager.default.urls(for: .applicationSupportDirectory,in: .userDomainMask)[0]
            .appendingPathComponent("HallowPreparedNative",isDirectory: true).resolvingSymlinksInPath()
    }
    private func current(_ epoch: UInt64) throws {
        try Task.checkCancellation()
        guard authorized(), generation() == epoch, !invalidated else { throw HallowSavedCatalogError.wrongAccount }
    }
    private func client(_ epoch: UInt64) -> HallowSavedCatalogClient {
        HallowSavedCatalogClient(td: {[weak self] request in
            guard let self else { throw CancellationError() }; try self.current(epoch)
            let value = try await self.td.send(request); try self.current(epoch); return value
        },requireCurrent: {[weak self] in guard let self else {throw CancellationError()};try self.current(epoch)},filesRoot: cache)
    }
    private func saves(_ epoch: UInt64) -> HallowNativeSaveSync {
        HallowNativeSaveSync(td: td,root: root.appendingPathComponent("Sync"),cache: cache,generation: generation,
            current: {[weak self] in guard let self else {throw CancellationError()};try self.current(epoch)})
    }
    private func folder(_ name: String) throws -> URL {
        let url = root.appendingPathComponent(name,isDirectory: true)
        try FileManager.default.createDirectory(at: url,withIntermediateDirectories: true,attributes: [.posixPermissions:0o700])
        try HallowSaveFiles.directory(url)
        var path = url, values = URLResourceValues(); values.isExcludedFromBackup = true
        try path.setResourceValues(values); return url
    }
    func inspect(_ commits: [HallowCatalogCommit]) {
        inspection?.cancel()
        guard authorized(), !invalidated else { selections = [:]; return }
        let epoch = generation()
        // Other game files are never downloaded by this title-specific route.
        let candidates = Array(commits.filter { !$0.isSaveSnapshot && $0.integrity != nil &&
            $0.inventory.value.files.contains(where: {$0.path == HallowPreparedTitle.filename}) }.prefix(8))
        let keep = Set(candidates.map(\.digest)); selections = selections.filter {keep.contains($0.key)}
        inspection = Task { [weak self] in
            guard let self else { return }
            for commit in candidates where self.selections[commit.digest] == nil {
                do {
                    let selection = try await HallowPreparedSelection.load(commit,client: self.client(epoch))
                    try self.current(epoch); self.selections[commit.digest] = selection
                } catch is CancellationError { return }
                catch { /* Unqualified uploads retain the existing readiness gate. */ }
            }
        }
    }
    func canPlay(_ commit: HallowCatalogCommit) -> Bool {
        authorized() && !invalidated && !busy && playing == nil && selections[commit.digest] != nil
    }
    func play(_ commit: HallowCatalogCommit) {
        guard canPlay(commit), operation == nil, let selection = selections[commit.digest] else { return }
        let epoch = generation(), key = "\(commit.owner)-\(selection.packageSHA256)"
        if let player {
            guard playerKey == key, playerEpoch == epoch, player.canContinueFromLibrary else {
                message = "Close and reopen HALLOW before starting this game again."; return
            }
            player.continueFromLibrary(); playing = Session(player: player); return
        }
        busy = true; message = "Loading your game…"
        let identifier = UUID(); operationID = identifier
        operation = Task { [weak self] in
            guard let self else { return }
            defer { if self.operationID == identifier {self.busy = false; self.operation = nil; self.operationID = nil} }
            do {
                let work = try self.folder("Working"), homes = try self.folder("Homes")
                let ready = try await HallowPreparedTitleFiles.load(selection,client: self.client(epoch),under: work,current: {try self.current(epoch)})
                try self.current(epoch)
                let home = homes.appendingPathComponent(key,isDirectory: true)
                let sync = self.saves(epoch)
                let records = try await sync.versions(game: selection.packageSHA256,owner: commit.owner,profile: selection.title.saveProfile)
                let head = try HallowSaveRecord.head(records)
                let baseURL = homes.appendingPathComponent(key+"-base.json")
                let base: Base
                if FileManager.default.fileExists(atPath: home.path) {
                    try HallowSaveFiles.directory(home)
                    base = try JSONDecoder().decode(Base.self,from: Data(contentsOf: baseURL))
                    guard base.owner == commit.owner, base.package == selection.packageSHA256,
                          base.parent == head?.commit.digest else {throw HallowSaveError.conflict}
                } else {
                    if let head { try await sync.restore(head,profile: selection.title.saveProfile,into: home) }
                    else { try FileManager.default.createDirectory(at: home,withIntermediateDirectories: false) }
                    base = Base(owner: commit.owner,package: selection.packageSHA256,parent: head?.commit.digest)
                    try JSONEncoder().encode(base).write(to: baseURL,options: .atomic)
                }
                try self.current(epoch)
                let configuration = Phase0PlayerConfiguration(contentDirectory: ready.directory,saveDirectory: home,
                    packageSHA256: selection.packageSHA256,onExit: {[weak self] home in
                        self?.finish(selection,home: home,baseURL: baseURL,epoch: epoch)
                    })
                let player = Phase0PlayerController(configuration: configuration)
                self.player = player; self.playerKey = key; self.playerEpoch = epoch
                self.message = ""; self.playing = Session(player: player)
            } catch is CancellationError { }
            catch HallowSaveError.conflict { self.message = "Your saved progress has two versions. Both have been kept." }
            catch { self.message = "Your game could not finish loading. Your files and progress have been kept." }
        }
    }
    private func finish(_ selection: HallowPreparedSelection,home: URL,baseURL: URL,epoch: UInt64) {
        guard operation == nil else { return }
        playing = nil; busy = true; message = "Saving progress to Telegram…"
        let identifier = UUID(); operationID = identifier
        operation = Task { [weak self] in
            guard let self else { return }
            defer { if self.operationID == identifier {self.busy = false; self.operation = nil; self.operationID = nil} }
            do {
                try self.current(epoch)
                guard let player = self.player, player.sessionQuiescent else {throw HallowSaveError.changed}
                let base = try JSONDecoder().decode(Base.self,from: Data(contentsOf: baseURL))
                guard base.owner == selection.commit.owner, base.package == selection.packageSHA256 else {throw HallowSaveError.invalid}
                let record = try await self.saves(epoch).backup(home: home,game: selection.packageSHA256,
                    owner: selection.commit.owner,profile: selection.title.saveProfile,
                    sessionQuiescent: {player.sessionQuiescent},base: .init(parent: base.parent))
                try self.current(epoch)
                try JSONEncoder().encode(Base(owner: base.owner,package: base.package,parent: record.commit.digest))
                    .write(to: baseURL,options: .atomic)
                self.message = "Progress saved to Telegram."
            } catch is CancellationError { }
            catch HallowSaveError.noSaves { self.message = "No new saved progress yet." }
            catch HallowSaveError.conflict { self.message = "Your saved progress has two versions. Both have been kept." }
            catch { self.message = "Progress is kept on this iPhone. Telegram sync will retry when you exit again." }
        }
    }
    func dismiss() {
        // A swipe dismissal must follow the same pause/save/Exit path. The
        // representable disables interactive dismissal; only player Exit acts.
    }
    func accountChanged() {
        inspection?.cancel(); operation?.cancel(); operation = nil; operationID = nil; selections = [:]; playing = nil
        if let player { player.invalidateAccount(); invalidated = true }
        busy = false; message = ""
    }
}

struct HallowPreparedPlayerView: UIViewControllerRepresentable {
    let player: Phase0PlayerController
    func makeUIViewController(context: Context) -> Phase0PlayerController { player }
    func updateUIViewController(_ uiViewController: Phase0PlayerController,context: Context) {}
}
#endif
