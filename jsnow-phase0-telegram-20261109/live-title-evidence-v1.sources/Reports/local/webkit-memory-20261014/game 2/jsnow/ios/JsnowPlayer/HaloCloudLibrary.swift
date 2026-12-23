// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_GAMESTREAM && JSNOW_TDLIB
import Foundation
import Security
import SwiftUI
import Combine

protocol HaloCloudTelegramRequesting {
    func send(_ request:[String:Any]) async throws -> [String:Any]
}
struct HaloCloudStoredLink:Codable { let owner:Int64, bot:Int64, text:String, nonce:String }
protocol HaloCloudLinkStorage {
    func load(owner:Int64,bot:Int64) -> HaloCloudStoredLink?
    func save(_ value:HaloCloudStoredLink) throws
}
#if !HALLOW_CLOUD_MODEL_TEST && !PC_HALLOW_UNIFIED_MAIN
extension TDLibClient:HaloCloudTelegramRequesting {}
#endif
private struct HaloCloudLinkStore:HaloCloudLinkStorage {
    private static let service="local.HaloPlay.cloud-link-v1"
    func load(owner:Int64,bot:Int64) -> HaloCloudStoredLink? {
        let q:[String:Any]=[kSecClass as String:kSecClassGenericPassword,kSecAttrService as String:Self.service,
            kSecAttrAccount as String:"\(owner):\(bot)",kSecReturnData as String:true,kSecMatchLimit as String:kSecMatchLimitOne]
        var result:CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary,&result)==errSecSuccess, let data=result as? Data, data.count<=32768,
              let value=try? JSONDecoder().decode(HaloCloudStoredLink.self,from:data), value.owner==owner, value.bot==bot else { return nil }
        return value
    }
    func save(_ value:HaloCloudStoredLink) throws {
        let q:[String:Any]=[kSecClass as String:kSecClassGenericPassword,kSecAttrService as String:Self.service,
            kSecAttrAccount as String:"\(value.owner):\(value.bot)"]
        let data=try JSONEncoder().encode(value)
        let status=SecItemUpdate(q as CFDictionary,[kSecValueData as String:data] as CFDictionary)
        if status==errSecItemNotFound {
            var entry=q; entry[kSecValueData as String]=data
            entry[kSecAttrAccessible as String]=kSecAttrAccessibleWhenUnlockedThisDeviceOnly
            guard SecItemAdd(entry as CFDictionary,nil)==errSecSuccess else { throw HallowCloudError.unauthorized }
        } else if status != errSecSuccess { throw HallowCloudError.unauthorized }
    }
}

@MainActor final class HaloCloudLibraryModel:ObservableObject {
    @Published private(set) var games=[HallowCloudGame]()
    @Published private(set) var savedUploads=[HallowCatalogCommit]()
    @Published private(set) var catalogNotice=""
    @Published private(set) var status="Connecting your game library…"
    @Published private(set) var workers=0
    @Published private(set) var loading=false
    @Published var playing:HallowCloudPlaySession?
    @Published private(set) var closing:HallowCloudPlaySession?
    private var observer:AnyCancellable?
    private var preparationObserver:AnyCancellable?
    private let preparation:HallowGamePreparationStore?
    private let remotePreparation:HallowRemoteGamePreparationCache?
    private var inspectionTask:Task<Void,Never>?
    private var inspectionInFlight:String?
    private var inspectionAttempted=Set<String>()
    private var inspectionLabels=[String:String]()
    private let td:HaloCloudTelegramRequesting, links:HaloCloudLinkStorage
    private let makeAPI:(HallowCloudCredentials,Int64)->HallowCloudAPI
    private var api:HallowCloudAPI?
    private var uploadBot:Int64?
    private var catalogOwner:Int64?
    private let catalogReader:HallowSavedCatalogClient.ReadDocument?
    private let catalogFilesRoot:URL
    private let botUsername:String
    private let catalogCheckOnly:Bool
    private let catalogCheckReport:URL?
    private var catalogMethods=[String:Int]()
    private var epoch=0
    init(td:HaloCloudTelegramRequesting,links:HaloCloudLinkStorage,makeAPI:@escaping (HallowCloudCredentials,Int64)->HallowCloudAPI,
         catalogReader:HallowSavedCatalogClient.ReadDocument?=nil,catalogCheckOnly:Bool=false,catalogCheckReport:URL?=nil,
         catalogFilesRoot:URL=FileManager.default.temporaryDirectory.appendingPathComponent("tdlib-files"),
         botUsername:String=Bundle.main.object(forInfoDictionaryKey:"HaloBotUsername") as? String ?? "HaloPlay_2db7b239_bot",
         preparation:HallowGamePreparationStore?=nil,remotePreparation:HallowRemoteGamePreparationCache?=nil) {
        self.td=td; self.links=links; self.makeAPI=makeAPI;self.catalogReader=catalogReader
        self.catalogCheckOnly=catalogCheckOnly;self.catalogCheckReport=catalogCheckReport
        self.catalogFilesRoot=catalogFilesRoot;self.botUsername=botUsername
        self.preparation=preparation
        self.remotePreparation=remotePreparation
        preparationObserver=preparation?.$revision.dropFirst().sink { [weak self] _ in self?.objectWillChange.send() }
    }
    #if !HALLOW_CLOUD_MODEL_TEST
    convenience init(existingTelegram td:HaloCloudTelegramRequesting,catalogFilesRoot:URL,preparation:HallowGamePreparationStore?=nil) {
        self.init(td:td,links:HaloCloudLinkStore(),makeAPI:{HallowCloudAPI(transport:HallowCloudHTTP($0),owner:$1)},
                  catalogFilesRoot:catalogFilesRoot,preparation:preparation,
                  remotePreparation:preparation.map {_ in HallowRemoteGamePreparationCache(root:
                    FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0]
                        .appendingPathComponent("JSNOWRemotePreparation",isDirectory:true))})
    }
    #if !PC_HALLOW_UNIFIED_MAIN
    convenience init(td:TDLibClient) {
        let check=ProcessInfo.processInfo.arguments.contains("--hallow-catalog-check")
        let report=check ? FileManager.default.urls(for:.documentDirectory,in:.userDomainMask).first?.appendingPathComponent("HaloCatalogChecks/latest.json"):nil
        self.init(td:td,links:HaloCloudLinkStore(),makeAPI:{HallowCloudAPI(transport:HallowCloudHTTP($0),owner:$1)},
                  catalogCheckOnly:check,catalogCheckReport:report)
    }
    #endif
    #endif
    func accountChanged() {
        cancelStoredInspection();inspectionAttempted=[];inspectionLabels=[:]
        epoch+=1; api=nil; uploadBot=nil; games=[];savedUploads=[];catalogOwner=nil;catalogNotice=""; workers=0; loading=false;catalogMethods=[:]
        if catalogCheckOnly,let url=catalogCheckReport {try? FileManager.default.removeItem(at:url)}
        status="Connecting your game library…"
        if playing != nil { exit() }
    }
    private func require(_ generation:Int) throws { try Task.checkCancellation(); guard generation==epoch else { throw CancellationError() } }
    private static func id(_ value:Any?) -> Int64 { (value as? NSNumber)?.int64Value ?? 0 }
    private func catalog(_ generation:Int) -> HallowSavedCatalogClient {
        HallowSavedCatalogClient(td:{[weak self] request in
            guard let self else {throw CancellationError()};try self.require(generation)
            guard let method=request["@type"] as? String else {throw HallowSavedCatalogError.invalid}
            if self.catalogCheckOnly {
                guard ["getMe","createPrivateChat","searchChatMessages","getMessages","downloadFile"].contains(method) else {throw HallowSavedCatalogError.invalid}
                self.catalogMethods[method,default:0]+=1
            }
            return try await self.td.send(request)
        },requireCurrent:{[weak self] in
            guard let self else {throw CancellationError()};try self.require(generation)
        },filesRoot:catalogFilesRoot,readDocument:catalogReader)
    }
    private func recordCatalogCheck(_ snapshot:HallowCatalogSnapshot) throws {
        guard catalogCheckOnly,let url=catalogCheckReport else {return}
        #if os(iOS) && !targetEnvironment(simulator)
        let physical=true
        #else
        let physical=false
        #endif
        let report:[String:Any]=["schema":"hallow.device-catalog-check/1",
            "status":!snapshot.commits.isEmpty && snapshot.rejected==0 && snapshot.conflicts==0 && !snapshot.truncated ? "PASS_DEVICE_CATALOG_METADATA":"CATALOG_NOT_QUALIFIED",
            "catalogs":snapshot.commits.map { ["game":$0.inventory.value.game,"digest":$0.digest,
                "files":$0.inventory.value.files.count,"parts":$0.inventory.entries.count,"declaredBytes":$0.inventory.total] as [String:Any] },
            "rejected":snapshot.rejected,"conflicts":snapshot.conflicts,"truncated":snapshot.truncated,
            "catalogRequestCounts":catalogMethods,"catalogOnly":true,"serviceLinkAttempted":false,
            "physicalDevice":physical,"injectedCatalogReader":catalogReader != nil,
            "recordedUTC":ISO8601DateFormatter().string(from:Date()),
            "gamePayloadDownloadRequested":false,"gameExecuted":false,"gameplayQualified":false,
            "build":Bundle.main.object(forInfoDictionaryKey:"CFBundleVersion") as? String ?? "unknown"]
        try FileManager.default.createDirectory(at:url.deletingLastPathComponent(),withIntermediateDirectories:true)
        try JSONSerialization.data(withJSONObject:report,options:[.sortedKeys,.prettyPrinted]).write(to:url,options:.atomic)
    }
    func refresh() async {
        guard !loading else { return }; loading=true
        if catalogCheckOnly {
            catalogMethods=[:]
            if let url=catalogCheckReport {try? FileManager.default.removeItem(at:url)}
        }
        let generation=epoch
        defer { if generation==epoch { loading=false } }
        do {
            let me=try await td.send(["@type":"getMe"]), owner=Self.id(me["id"])
            try require(generation); guard owner>0 else { throw HallowCloudError.unauthorized }
            if catalogOwner != owner {savedUploads=[];catalogOwner=owner;catalogNotice=""}
            if let api,api.owner != owner { self.api=nil; uploadBot=nil; games=[]; workers=0 }
            do {
                let snapshot=try await catalog(generation).discover(owner:owner);try require(generation)
                savedUploads=snapshot.commits.filter{!$0.isSaveSnapshot}
                if let preparation {
                    for commit in savedUploads {try? preparation.reconcile(commit)}
                }
                catalogNotice=snapshot.rejected>0 || snapshot.conflicts>0 || snapshot.truncated ? "Some saved uploads could not be verified. Try refreshing.":""
                if catalogCheckOnly {
                    try recordCatalogCheck(snapshot)
                    status=savedUploads.isEmpty ? "Your saved uploads will appear here.":"Saved in Telegram"
                    return
                }
            } catch is CancellationError {throw CancellationError()}
            catch HallowSavedCatalogError.wrongAccount {accountChanged();throw HallowCloudError.unauthorized}
            catch {catalogNotice="Your saved uploads could not be refreshed."}
            if catalogCheckOnly {status="Your saved uploads could not be refreshed.";return}
            if preparation != nil {
                // Native JSNOW intake uses the existing Telegram account only.
                // Do not contact the historical broker or allocate a worker.
                api=nil;uploadBot=nil;games=[];workers=0
                status=savedUploads.isEmpty ? "Upload a game to begin JSNOW preparation.":""
                inspectStoredGames(generation)
                return
            }
            if api==nil {
                let chat=try await td.send(["@type":"searchPublicChat","username":botUsername])
                try require(generation)
                guard owner>0, let type=chat["type"] as? [String:Any], type["@type"] as? String=="chatTypePrivate",
                      let bot=type["user_id"] as? NSNumber, bot.int64Value>0, Self.id(chat["id"]) != 0 else { throw HallowCloudError.unauthorized }
                let chatID=Self.id(chat["id"]), botID=bot.int64Value
                if let saved=links.load(owner:owner,bot:botID), let credentials=try? HallowCloudCredentials(link:saved.text,nonce:saved.nonce) {
                    let candidate=makeAPI(credentials,owner)
                    do { let library=try await candidate.library(); try require(generation); api=candidate; uploadBot=botID; accept(library); return }
                    catch HallowCloudError.unauthorized { /* Re-link only an explicitly expired device token. */ }
                }
                // Normal foreground app action; credentials never enter chat UI,
                // console logs, Documents or the game worker.
                try require(generation)
                let nonce=try HallowGameStreamIdentity.random(24).hallowHex
                _ = try await td.send(["@type":"sendMessage","chat_id":chatID,
                    "input_message_content":["@type":"inputMessageText","text":["@type":"formattedText","text":"/hallow "+nonce]]])
                let deadline=ProcessInfo.processInfo.systemUptime+35
                var linked:HaloCloudStoredLink?
                while ProcessInfo.processInfo.systemUptime<deadline {
                    try require(generation)
                    let reply=try await td.send(["@type":"getChatHistory","chat_id":chatID,"from_message_id":0,"offset":0,"limit":30,"only_local":false])
                    for message in reply["messages"] as? [[String:Any]] ?? [] {
                        guard Self.id(message["chat_id"])==chatID, let sender=message["sender_id"] as? [String:Any],
                              sender["@type"] as? String=="messageSenderUser",Self.id(sender["user_id"])==botID,
                              let content=message["content"] as? [String:Any],content["@type"] as? String=="messageText",
                              let text=content["text"] as? [String:Any],let string=text["text"] as? String,
                              (try? HallowCloudCredentials(link:string,nonce:nonce)) != nil else { continue }
                        linked=HaloCloudStoredLink(owner:owner,bot:botID,text:string,nonce:nonce); break
                    }
                    if linked != nil { break }; try await Task.sleep(nanoseconds:1_000_000_000)
                }
                guard let linked else { throw HallowCloudError.unavailable }
                let credentials=try HallowCloudCredentials(link:linked.text,nonce:linked.nonce)
                let candidate=makeAPI(credentials,owner)
                let library=try await candidate.library()
                try require(generation); try links.save(linked); api=candidate; uploadBot=botID; accept(library)
            } else if let api { let library=try await api.library(); try require(generation); accept(library) }
        } catch is CancellationError { return }
        catch { if generation==epoch { status=(error as? HallowCloudError)?.errorDescription ?? "Your game library could not connect. Please try again." } }
    }
    private func accept(_ library:HallowCloudLibrary) {
        games=library.games; workers=library.configuredWorkers
        status=workers==0 ? "Game streaming is not available yet." : games.isEmpty ? "Your uploaded games will appear here when connected to the game service." : ""
    }
    /// Only called after the foreground uploader verifies the committed cloud
    /// index. Older refresh work must not erase the newly acknowledged icon.
    func uploadCompleted(_ commit:HallowCatalogCommit) throws {
        guard !commit.isSaveSnapshot else {throw HallowSavedCatalogError.invalid}
        guard !catalogCheckOnly,playing==nil,closing==nil else {throw HallowSavedCatalogError.unavailable}
        if let owner=catalogOwner,owner != commit.owner {throw HallowSavedCatalogError.wrongAccount}
        let selected=try HallowCatalogCommit.select(savedUploads+[commit])
        guard selected.conflicts==0 else {throw HallowSavedCatalogError.conflict}
        cancelStoredInspection()
        epoch+=1;loading=false;catalogOwner=commit.owner;savedUploads=selected.commits
        status=preparation != nil ? "":workers==0 ? "Saved in Telegram. Game streaming is not available yet.":""
        inspectStoredGames(epoch)
    }
    func savedStatus(_ commit:HallowCatalogCommit)->String {
        if let label=inspectionLabels[commit.digest] {return label}
        return preparation?.readiness(commit).label ?? "Saved in Telegram"
    }
    private func cancelStoredInspection() {
        if let digest=inspectionInFlight {inspectionLabels[digest]="Uploaded · JSNOW inspection pending"}
        inspectionTask?.cancel();inspectionTask=nil;inspectionInFlight=nil
    }
    #if HALLOW_CLOUD_MODEL_TEST
    func inspectionCompletionForTesting()->Task<Void,Never>? {inspectionTask}
    #endif
    /// Older Telegram uploads have no local intake journal. Recover a bounded
    /// original-executable inspection automatically using this same account.
    /// At most two files (64MiB each) per library lifetime; retries require a
    /// new library instance. No metadata outcome enables Play or a cloud host.
    private func inspectStoredGames(_ generation:Int) {
        guard !catalogCheckOnly,let preparation,let remotePreparation,inspectionTask==nil,
              inspectionAttempted.count<2 else {return}
        let pending=savedUploads.filter {
            $0.integrity != nil && preparation.readiness($0) == .inspectionRequired && !inspectionAttempted.contains($0.digest)
        }.prefix(2-inspectionAttempted.count)
        guard !pending.isEmpty else {return}
        inspectionTask=Task { [weak self] in
            guard let self else {return}
            defer {
                if generation==self.epoch {
                    if let digest=self.inspectionInFlight {self.inspectionLabels[digest]="Uploaded · JSNOW inspection pending"}
                    self.inspectionTask=nil;self.inspectionInFlight=nil;self.objectWillChange.send()
                }
            }
            for commit in pending {
                do {
                    try self.require(generation)
                    self.inspectionAttempted.insert(commit.digest)
                    if (try? remotePreparation.load(commit)) != nil {
                        self.inspectionLabels[commit.digest]="Uploaded · JSNOW compatibility pending"
                        self.objectWillChange.send();continue
                    }
                    self.inspectionInFlight=commit.digest
                    self.inspectionLabels[commit.digest]="Preparing game…";self.objectWillChange.send()
                    let report=try await HallowRemoteGamePreparation.inspect(commit:commit,client:self.catalog(generation))
                    let me=try await self.td.send(["@type":"getMe"])
                    try self.require(generation)
                    guard Self.id(me["id"])==commit.owner,self.catalogOwner==commit.owner,
                          self.savedUploads.contains(where:{$0.id==commit.id && $0.digest==commit.digest}) else {throw CancellationError()}
                    try remotePreparation.save(report,commit:commit)
                    self.inspectionLabels[commit.digest]="Uploaded · JSNOW compatibility pending"
                } catch is CancellationError {return}
                catch {
                    guard generation==self.epoch else {return}
                    self.inspectionLabels[commit.digest]="Uploaded · JSNOW inspection pending"
                }
                self.inspectionInFlight=nil
                self.objectWillChange.send()
            }
        }
    }
    func canPlaySaved(_ commit:HallowCatalogCommit)->Bool {
        guard !loading,playing==nil,closing==nil,catalogOwner==commit.owner else {return false}
        if let preparation {return preparation.readiness(commit).canPlay}
        return workers>0
    }
    /// Unified uploader completion hook. The caller supplies its existing
    /// TelegramGameStore manifest; another app's private data is never read.
    @discardableResult func connectUploadedGame(manifest:Data) async -> Bool {
        guard preparation==nil else {return false}
        guard !catalogCheckOnly,!loading,playing==nil,closing==nil else { return false }
        let generation=epoch
        loading=true;status="Saving your upload…"
        defer { if generation==epoch { loading=false } }
        do {
            let me=try await td.send(["@type":"getMe"]);try require(generation)
            let owner=Self.id(me["id"]);guard owner>0 else {throw HallowCloudError.unauthorized}
            let commit=try HallowCatalogCommit(inventory:manifest,owner:owner)
            _=try await catalog(generation).publish(commit);try require(generation)
            if catalogOwner != owner {savedUploads=[];catalogOwner=owner}
            savedUploads=try HallowCatalogCommit.select(savedUploads+[commit]).commits
            guard let api,api.owner==owner,let uploadBot else {
                status="Saved in Telegram. Game streaming is not available yet.";return false
            }
            status="Connecting your upload…"
            let plan=try HallowCloudUploadPlan(data:manifest,owner:api.owner)
            let handoff=HallowCloudUploadHandoff(api:api,td:{ [td] request in try await td.send(request) },
                requireCurrent:{ [weak self] in guard let self else { throw CancellationError() };try self.require(generation) })
            try await handoff.connect(plan,bot:uploadBot)
            let library=try await api.library()
            try require(generation);accept(library);return true
        } catch is CancellationError { return false }
        catch HallowSavedCatalogError.wrongAccount {accountChanged();return false}
        catch { if generation==epoch { status=(error as? HallowCloudError)?.errorDescription ?? "Your upload could not connect. Your originals have been kept." };return false }
    }
    func playSaved(_ commit:HallowCatalogCommit) async {
        if let preparation {status=preparation.readiness(commit).label;return}
        guard workers>0,catalogOwner==commit.owner,savedUploads.contains(where:{$0.id==commit.id && $0.digest==commit.digest}) else {return}
        let generation=epoch
        guard await connectUploadedGame(manifest:commit.inventory.canonical),generation==epoch,
              let game=games.first(where:{$0.game==commit.inventory.value.game}) else {return}
        play(game)
    }
    func play(_ game:HallowCloudGame) {
        guard preparation==nil,!loading, playing==nil, closing==nil, let api, workers>0, game.supported, game.partsMissing==0 else { return }
        do {
            let stored=try HallowGameStreamIdentityStore.loadOrCreate()
            let identity=try HallowGameStreamIdentity(bundle:stored.bundle,password:stored.password)
            let tls=try HallowGameStreamIdentityStore.tlsIdentity(stored)
            let session=HallowCloudPlaySession(api:api,device:"HALLOW-"+stored.clientID) { allocation in
                guard let address=allocation.stream?.address else { throw HallowCloudError.malformed }
                let transport=HallowGameStreamHTTP(endpoint:try HallowGameStreamEndpoint(host:address),identity:tls)
                return try HallowGameStreamControl(transport:transport,identity:identity,clientID:stored.clientID,deviceName:allocation.pairingName)
            }
            playing=session; session.play(game:game.game)
        } catch { status="Your game connection could not start. Please try again." }
    }
    func exit() {
        guard let session=playing else { return }
        let generation=epoch
        playing=nil; closing=session; session.end()
        observer=session.$phase.receive(on:DispatchQueue.main).sink { [weak self,weak session] phase in
            guard let self, let session, self.closing===session else { return }
            if phase == .idle {
                self.closing=nil; self.observer=nil
                if generation==self.epoch { Task { await self.refresh() } }
            } else { self.objectWillChange.send() }
        }
    }
    func retryClosing() { closing?.end() }
}

extension HallowCloudPlaySession:Identifiable { nonisolated var id:ObjectIdentifier { ObjectIdentifier(self) } }

#if !HALLOW_CLOUD_MODEL_TEST
struct HaloCloudHomeView:View {
    @ObservedObject var model:HaloCloudLibraryModel
    var onAccount:(()->Void)?=nil
    var onUpload:(()->Void)?=nil
    var storedStatus:((HallowCatalogCommit)->String?)?=nil
    var canPlayStored:((HallowCatalogCommit)->Bool)?=nil
    var playStored:((HallowCatalogCommit)->Void)?=nil
    var storedMessage=""
    var storedBusy=false
    var body:some View {
        NavigationStack {
            List {
                if !model.status.isEmpty { Text(model.status).foregroundStyle(.secondary) }
                if !storedMessage.isEmpty {Text(storedMessage).foregroundStyle(.secondary)}
                if !model.catalogNotice.isEmpty {Text(model.catalogNotice).font(.caption).foregroundStyle(.secondary)}
                ForEach(model.savedUploads) { upload in
                    HStack(spacing:16) {
                        Image(systemName:"gamecontroller.fill").font(.largeTitle).foregroundStyle(.mint)
                        VStack(alignment:.leading,spacing:6) {
                            Text(model.games.first(where:{$0.game==upload.inventory.value.game})?.title ?? upload.title).font(.headline)
                            Text(storedStatus?(upload) ?? model.savedStatus(upload)).font(.caption).foregroundStyle(.secondary)
                        }
                        Spacer()
                        Button("Play") {
                            if canPlayStored?(upload)==true {playStored?(upload)}
                            else {Task {await model.playSaved(upload)}}
                        }.disabled(storedBusy || !(canPlayStored?(upload)==true || model.canPlaySaved(upload)))
                    }.padding(.vertical,8)
                }
                ForEach(model.games.filter { game in !model.savedUploads.contains(where:{$0.inventory.value.game==game.game}) }) { game in
                    HStack(spacing:16) {
                        Image(systemName:"gamecontroller.fill").font(.largeTitle).foregroundStyle(.mint)
                        VStack(alignment:.leading,spacing:6) {
                            Text(game.title).font(.headline)
                            Text(game.partsMissing>0 ? "Upload connection incomplete" : "Saved in Telegram").font(.caption).foregroundStyle(.secondary)
                        }
                        Spacer()
                        Button("Play") { model.play(game) }
                            .disabled(model.loading || model.workers==0 || !game.supported || game.partsMissing>0 || model.closing != nil)
                    }.padding(.vertical,8)
                }
                if let closing=model.closing {
                    if case .failed(let message)=closing.phase { Text(message); Button("Retry closing game") { model.retryClosing() } }
                    else { Label("Finishing your session…",systemImage:"clock") }
                }
                Button("Refresh") { Task { await model.refresh() } }.disabled(model.loading)
            }.navigationTitle("HALLOW")
                .toolbar {
                    if let onUpload {ToolbarItem(placement:.topBarTrailing) {Button("Upload",systemImage:"square.and.arrow.up",action:onUpload)}}
                    if let onAccount {ToolbarItem(placement:.topBarTrailing) {Button("Telegram",action:onAccount)}}
                }
                .overlay { if model.loading && model.games.isEmpty && model.savedUploads.isEmpty { ProgressView("Connecting your games…") } }
                .refreshable { await model.refresh() }
                .task { await model.refresh() }
                .fullScreenCover(item:Binding(get:{model.playing},set:{ if $0==nil { model.exit() } })) { session in
                    HaloCloudPlayView(session:session,onExit:{model.exit()})
                }
        }.preferredColorScheme(.dark)
    }
}
#endif
#endif
