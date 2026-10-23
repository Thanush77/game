import SwiftUI

/// Consumer entry point. Local compatibility labs remain explicit launch modes.
@MainActor struct HallowRemoteLibraryView: View {
    @ObservedObject private var telegram = TelegramDownloadsModel.shared
    @ObservedObject private var games = TelegramGameStore.shared
    @State private var account = false
    @State private var stream = false
    private let mint = Color(red: 0.55, green: 0.95, blue: 0.74)
    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 24) {
                    Text("Your games.\nOn your screen.").font(.largeTitle.bold())
                    Text("Games run on a remote worker. Your iPhone receives video and sends controls.")
                        .foregroundStyle(.secondary)
                    Button { account = true } label: {
                        Label(telegram.authorization == .ready ? "Telegram connected" : "Connect Telegram", systemImage: "checkmark.shield")
                    }.buttonStyle(.bordered)
                    if let manifest = games.manifest, manifest.game == "GTA5", !manifest.files.isEmpty {
                        VStack(alignment: .leading, spacing: 12) {
                            Text("Grand Theft Auto V").font(.title2.bold())
                            Label("Saved in Telegram", systemImage: "cloud")
                            Text("Remote game worker required").foregroundStyle(.secondary)
                            Button("Play") {}.buttonStyle(.borderedProminent).disabled(true)
                            Text("GTA V streaming is not available yet. HALLOW will enable Play when a compatible worker is ready.")
                                .font(.caption).foregroundStyle(.secondary)
                        }.frame(maxWidth: .infinity, alignment: .leading).padding(20)
                            .background(.white.opacity(0.06), in: RoundedRectangle(cornerRadius: 20))
                    } else {
                        Text("Connect Telegram to prepare your game library. Remote game preparation is still in development.")
                            .foregroundStyle(.secondary)
                    }
                    DisclosureGroup("Development tests") {
                        VStack(alignment: .leading, spacing: 12) {
                            Text("Original Arena on the configured development worker. This checks streaming, not GTA V compatibility.")
                                .font(.caption).foregroundStyle(.secondary)
                            Button("Open Arena stream") { stream = true }.buttonStyle(.bordered)
                        }.padding(.top, 12)
                    }
                }.frame(maxWidth: 720, alignment: .leading).padding(24).frame(maxWidth: .infinity)
            }.navigationTitle("HALLOW").tint(mint).background(Color(red: 0.035, green: 0.05, blue: 0.07))
                .sheet(isPresented: $account) { NavigationStack { TelegramDownloadsView(allowsFileDownloads: false) } }
                .fullScreenCover(isPresented: $stream) { HallowArenaStreamView() }
                .task { if UserDefaults.standard.bool(forKey: "telegramStorageConsent") { telegram.connect() } }
        }.preferredColorScheme(.dark)
    }
}
