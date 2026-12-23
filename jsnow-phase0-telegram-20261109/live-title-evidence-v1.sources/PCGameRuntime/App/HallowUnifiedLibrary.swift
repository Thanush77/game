// SPDX-License-Identifier: GPL-3.0-or-later
#if PC_HALLOW_UNIFIED_MAIN
import SwiftUI

/// The existing account handles storage; every new game enters JSNOW intake.
/// A stored upload is not playable until an actual native runtime is qualified.
@MainActor struct HallowUnifiedLibraryView: View {
    @ObservedObject private var telegram = TelegramDownloadsModel.shared
    @StateObject private var library = HaloCloudLibraryModel(
        existingTelegram: HallowExistingTelegram(
            ready: { TelegramDownloadsModel.shared.authorization == .ready },
            generation: { TelegramDownloadsModel.shared.accountEpoch },
            call: { try await TelegramDownloadsModel.shared.call($0, $1) }),
        catalogFilesRoot: TelegramDownloadsModel.shared.cacheRoot,
        preparation:HallowGamePreparationStore.shared)
    @StateObject private var uploader=HallowNativeUpload(
        td:HallowExistingTelegram(ready:{TelegramDownloadsModel.shared.authorization == .ready},
            generation:{TelegramDownloadsModel.shared.accountEpoch},
            call:{try await TelegramDownloadsModel.shared.call($0,$1)}),
        root:FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0].appendingPathComponent("HallowUploads"),
        catalogFilesRoot:TelegramDownloadsModel.shared.cacheRoot,
        generation:{TelegramDownloadsModel.shared.accountEpoch},
        preparation:HallowGamePreparationStore.shared)
    @State private var account = false
    @State private var upload=false
    @State private var uploadTask:Task<Void,Never>?
    #if JSNOW_PHASE0_NATIVE
    @StateObject private var deviceCheck = HallowPreparedTelegramCheck()
    @StateObject private var prepared = HallowPreparedLibrary(
        td:HallowExistingTelegram(ready:{TelegramDownloadsModel.shared.authorization == .ready},
            generation:{TelegramDownloadsModel.shared.accountEpoch},
            call:{try await TelegramDownloadsModel.shared.call($0,$1)}),
        cache:TelegramDownloadsModel.shared.cacheRoot,
        generation:{TelegramDownloadsModel.shared.accountEpoch},
        authorized:{TelegramDownloadsModel.shared.authorization == .ready})
    #endif

    var body: some View {
        Group {
            if telegram.authorization == .ready {
                #if JSNOW_PHASE0_NATIVE
                HaloCloudHomeView(model: library,onAccount:{account=true},onUpload:{upload=true},
                    storedStatus:{prepared.selections[$0.digest] != nil ? "Ready to play":nil},
                    canPlayStored:{prepared.canPlay($0)},playStored:{prepared.play($0)},
                    storedMessage:deviceCheck.running ? deviceCheck.message:prepared.message,storedBusy:prepared.busy || deviceCheck.running)
                #else
                HaloCloudHomeView(model: library, onAccount: { account = true },onUpload:{upload=true})
                #endif
            } else {
                NavigationStack {
                    VStack(spacing: 20) {
                        Text("Your games. On your screen.").font(.title.bold())
                        Text("Connect Telegram to find your uploaded games.").foregroundStyle(.secondary)
                        Button("Connect Telegram") { account = true }.buttonStyle(.borderedProminent)
                    }.padding().navigationTitle("HALLOW")
                }
            }
        }.sheet(isPresented: $account) {
            NavigationStack { TelegramDownloadsView(allowsFileDownloads: false) }
        }.sheet(isPresented:$upload) {
            HallowUploadView(uploader:uploader,start:{url in
                guard uploadTask==nil else {return}
                uploadTask=Task {
                    await uploader.upload(folder:url,onCommit:{try library.uploadCompleted($0)})
                    uploadTask=nil
                }
            })
        }.task {
            if UserDefaults.standard.bool(forKey: "telegramStorageConsent") { telegram.connect() }
            #if JSNOW_PHASE0_NATIVE
            deviceCheck.start(library:library,prepared:prepared)
            #endif
        }.onReceive(telegram.$authorization) { authorization in
            if authorization != .ready {
                uploadTask?.cancel();uploader.accountChanged();library.accountChanged()
                #if JSNOW_PHASE0_NATIVE
                prepared.accountChanged()
                #endif
            }
        }
        #if JSNOW_PHASE0_NATIVE
        .onReceive(library.$savedUploads) {prepared.inspect($0)}
        .fullScreenCover(item:Binding(get:{prepared.playing},set:{_ in prepared.dismiss()})) {session in
            HallowPreparedPlayerView(player:session.player).ignoresSafeArea().interactiveDismissDisabled(true)
        }
        #endif
        .preferredColorScheme(.dark)
    }
}
#endif
