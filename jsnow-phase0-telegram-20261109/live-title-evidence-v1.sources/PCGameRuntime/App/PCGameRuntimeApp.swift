import SwiftUI

@main
struct PCGameRuntimeApp: App {
    #if PC_HALLOW_UNIFIED_MAIN
    var body: some Scene {
        WindowGroup { HallowUnifiedLibraryView().preferredColorScheme(.dark) }
    }
    #else
    @StateObject private var model = AppModel()
    @State private var libraryShown = false
    @State private var introDone = false
    @StateObject private var arena = HallowArenaLibrary()
    @State private var arenaAutoStarted = false
    @State private var streamRootExited = false
    var body: some Scene {
        WindowGroup {
            #if PC_INDEPENDENT_WINDOWS_MAIN_APP
            if ProcessInfo.processInfo.arguments.contains("--run-independent-windows") {
                IndependentWindowsPrototypeView().ignoresSafeArea().preferredColorScheme(.dark)
            } else {
                mainContent
            }
            #else
            mainContent
            #endif
        }
    }

    @ViewBuilder private var mainContent: some View {
        if !streamRootExited && ProcessInfo.processInfo.arguments.contains("--halo-phase3-local-validation") {
            HaloPhase3View(telegram: false, onExit: { streamRootExited = true })
        } else if !streamRootExited && ProcessInfo.processInfo.arguments.contains("--halo-phase3-telegram-validation") {
            HaloPhase3View(telegram: true, onExit: { streamRootExited = true })
        } else if ProcessInfo.processInfo.arguments.contains("--hallow-gta-library-audit") {
            HallowGTAProbeView()
        } else if !streamRootExited && (ProcessInfo.processInfo.arguments.contains("--hallow-arena-stream") || ProcessInfo.processInfo.arguments.contains("--hallow-arena-stream-validation")) {
            HallowArenaStreamView(validation: ProcessInfo.processInfo.arguments.contains("--hallow-arena-stream-validation"), onExit: { streamRootExited = true })
        } else if ProcessInfo.processInfo.arguments.contains("--hallow-arena") || ProcessInfo.processInfo.arguments.contains("--hallow-arena-validation") || ProcessInfo.processInfo.arguments.contains("--hallow-arena-telegram-validation") || ProcessInfo.processInfo.arguments.contains("--hallow-arena-telegram-storage-validation") || ProcessInfo.processInfo.arguments.contains("--hallow-remote-engine-storage-validation") {
            Group {
                if let session = arena.session { HallowArenaGameView(session: session) { arena.session = nil } }
                else { HallowArenaLibraryView(library: arena) }
            }.task {
                // A conditional Group can attach a new task when its child
                // changes from preparation to gameplay. Start the session once.
                guard !arenaAutoStarted else { return }
                arenaAutoStarted = true
                if ProcessInfo.processInfo.arguments.contains("--hallow-remote-engine-storage-validation") {
                    await arena.prepareTelegram(play: false, engineStorage: true)
                } else if ProcessInfo.processInfo.arguments.contains("--hallow-arena-telegram-storage-validation") {
                    await arena.prepareTelegram(play: false)
                } else if ProcessInfo.processInfo.arguments.contains("--hallow-arena-telegram-validation") {
                    await arena.prepareTelegram(validation: true)
                } else {
                    await arena.prepare(play: true, validation: ProcessInfo.processInfo.arguments.contains("--hallow-arena-validation"))
                }
            }
        } else {
        ZStack {
            Group {
                if ProcessInfo.processInfo.arguments.contains("--hallow-local-runtime-lab") || ProcessInfo.processInfo.arguments.contains("--jsnow-native-autoplay") {
                    LibraryView().environmentObject(model)
                } else { HallowRemoteLibraryView() }
            }.preferredColorScheme(.dark)
                .scaleEffect(libraryShown ? 1 : 0.94)
                .opacity(libraryShown ? 1 : 0)
            if !introDone {
                HallowLaunchView(
                    onReveal: { withAnimation(.smooth(duration: 0.9)) { libraryShown = true } },
                    onFinished: { introDone = true }
                )
                .allowsHitTesting(!libraryShown)
            }
        }
#if PC_JSNOW_NATIVE_MAIN
        .fullScreenCover(item: $model.nativeSession) { session in
            HallowNativeGameView(session: session) { model.endNativeGame() }
        }
        .task {
            if ProcessInfo.processInfo.arguments.contains("--jsnow-native-autoplay") {
                model.play()
            }
        }
#elseif PC_WEBKIT_GAME_MAIN
        .fullScreenCover(item: $model.webKitSession) { session in
            HallowWebKitGameView(session: session) { model.endWebKitGame() }
        }
#endif
        }
    }
    #endif
}
