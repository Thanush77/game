// The SALTLINE screen inside HALLOW: sign in to Telegram once, find SALTLINE-car-game.zip in Saved Messages,
// and Drive. The game streams from Telegram; nothing is downloaded or installed on the iPhone.
import SwiftUI
import UIKit

@MainActor final class SaltlineStore: ObservableObject {
    static let shared = SaltlineStore()
    static let archiveName = "SALTLINE-car-game.zip"
    enum Phase: Equatable { case idle, signIn, finding(Int), notFound, opening, ready, failed(String) }
    @Published private(set) var phase: Phase = .idle
    @Published private(set) var stream: SaltlineStream?
    private var found: SaltlineTelegram.Found?
    private var entries: [String: SaltlineZip.Entry] = [:]
    private var running = false, waitingForSignIn = false

    /// Play: sign in if needed, find the zip, read its file list, then hand out a stream.
    func play() {
        guard !running else { return }
        let telegram = SaltlineTelegram.shared
        telegram.start()
        if telegram.step != .ready { phase = .signIn; waitingForSignIn = true; return }
        running = true
        Task {
            defer { running = false }
            do {
                if found == nil {
                    phase = .finding(0)
                    guard let hit = try await telegram.findDocument(named: Self.archiveName, progress: { self.phase = .finding($0) }) else {
                        phase = .notFound; return
                    }
                    var size = UInt64(max(0, hit.size))
                    if size == 0 { size = UInt64(max(0, try await telegram.fileState(hit.fileID).size)) }
                    found = SaltlineTelegram.Found(fileID: hit.fileID, size: Int64(size))
                    await telegram.clearStreamed(hit.fileID)   // leftovers from an earlier session
                    NSLog("SALTLINE found %@ in Telegram (%lld bytes)", Self.archiveName, Int64(size))
                }
                guard let found else { return }
                phase = .opening
                let stream = SaltlineStream(fileID: found.fileID, size: UInt64(found.size), entries: entries)
                try await stream.open()
                entries = stream.entries
                self.stream = stream
                phase = .ready
            } catch {
                phase = .failed(error.localizedDescription); NSLog("SALTLINE failed: %@", error.localizedDescription)
            }
        }
    }

    func telegramChanged(_ step: SaltlineTelegram.Step) {
        if waitingForSignIn, step == .ready { waitingForSignIn = false; play() }
    }

    /// Leaving the game: stop streaming and clear what was streamed.
    func endDrive() {
        guard let stream else { return }
        self.stream = nil
        phase = .idle
        UIApplication.shared.isIdleTimerDisabled = false
        Task { await stream.close() }
    }
}

struct SaltlineScreen: View {
    var onClose: () -> Void
    @ObservedObject private var store = SaltlineStore.shared
    @ObservedObject private var telegram = SaltlineTelegram.shared
    @State private var entry = ""
    private let accent = Color(red: 0.98, green: 0.78, blue: 0.36)

    var body: some View {
        ZStack(alignment: .topLeading) {
            Color(red: 0.04, green: 0.045, blue: 0.055).ignoresSafeArea()
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("SALTLINE").font(.system(size: 40, weight: .heavy).italic()).foregroundStyle(accent)
                        Text("Car Game").font(.title3.weight(.semibold)).foregroundStyle(.secondary)
                    }
                    content
                }
                .frame(maxWidth: 560, alignment: .leading)
                .padding(.horizontal, 32).padding(.vertical, 28)
                .frame(maxWidth: .infinity)
            }
            Button(action: onClose) {
                Image(systemName: "xmark").font(.system(size: 14, weight: .bold)).frame(width: 34, height: 34)
                    .background(.white.opacity(0.1), in: Circle())
            }
            .foregroundStyle(.white.opacity(0.85)).padding(.leading, 20).padding(.top, 14)
            .accessibilityLabel("Close SALTLINE")
        }
        .preferredColorScheme(.dark)
        .tint(accent)
        .onChange(of: telegram.step) { _, step in store.telegramChanged(step); entry = "" }
        .fullScreenCover(isPresented: Binding(get: { store.stream != nil }, set: { if !$0 { store.endDrive() } })) {
            if let stream = store.stream {
                CarGameView(stream: stream, onClose: { store.endDrive() })
                    .onAppear { UIApplication.shared.isIdleTimerDisabled = true }
            }
        }
    }

    @ViewBuilder private var content: some View {
        switch store.phase {
        case .idle, .ready, .notFound, .failed:
            if case .notFound = store.phase {
                Label("\(SaltlineStore.archiveName) isn't in your Saved Messages.", systemImage: "questionmark.folder")
                    .foregroundStyle(.orange)
            }
            if case .failed(let reason) = store.phase {
                Label(reason, systemImage: "exclamationmark.triangle").foregroundStyle(.orange)
            }
            Text("Plays straight from \(SaltlineStore.archiveName) in your Telegram Saved Messages. Nothing is installed on this iPhone: the drive streams as you go and the streamed pieces are cleared when you leave.")
                .foregroundStyle(.secondary)
            Text("Left thumb: gas and brake. Right thumb: steer. Swipe to look around.")
                .font(.footnote).foregroundStyle(.secondary)
            Button { store.play() } label: {
                Label(store.phase == .idle || store.phase == .ready ? "Play from Telegram" : "Try again", systemImage: "play.fill")
                    .font(.title3.bold()).frame(maxWidth: .infinity).padding(.vertical, 6)
            }.buttonStyle(.borderedProminent)
        case .signIn:
            signIn
        case .finding(let scanned):
            HStack(spacing: 10) { ProgressView(); Text(scanned == 0 ? "Looking in Saved Messages…" : "Looking in Saved Messages… \(scanned) messages checked") }
        case .opening:
            HStack(spacing: 10) { ProgressView(); Text("Opening the drive from Telegram…") }
        }
    }

    @ViewBuilder private var signIn: some View {
        Text("Sign in to Telegram for SALTLINE (once). This is a separate session from HALLOW's own Telegram connection.")
            .foregroundStyle(.secondary)
        switch telegram.step {
        case .idle, .starting:
            HStack(spacing: 10) { ProgressView(); Text("Connecting to Telegram…") }
        case .phone: field("Phone number with country code", keyboard: .phonePad, button: "Send code")
        case .code(let hint): Text(hint).font(.footnote); field("Code", keyboard: .numberPad, button: "Sign in")
        case .password(let hint):
            Text(hint.isEmpty ? "Your account has two-step verification." : "Two-step verification. Hint: \(hint)").font(.footnote)
            field("Password", keyboard: .default, button: "Sign in", secure: true)
        case .email: field("Email address", keyboard: .emailAddress, button: "Continue")
        case .emailCode(let pattern): Text("Enter the code sent to \(pattern).").font(.footnote); field("Email code", keyboard: .numberPad, button: "Sign in")
        case .ready: HStack(spacing: 10) { ProgressView(); Text("Signed in…") }
        case .failed(let reason): Label(reason, systemImage: "exclamationmark.triangle").foregroundStyle(.orange)
        }
        if !telegram.note.isEmpty { Text(telegram.note).font(.footnote).foregroundStyle(.orange) }
    }

    private func field(_ title: String, keyboard: UIKeyboardType, button: String, secure: Bool = false) -> some View {
        HStack(spacing: 10) {
            Group {
                if secure { SecureField(title, text: $entry) } else { TextField(title, text: $entry) }
            }
            .keyboardType(keyboard).textContentType(secure ? .password : keyboard == .phonePad ? .telephoneNumber : .oneTimeCode)
            .autocorrectionDisabled().textInputAutocapitalization(.never)
            .padding(12).background(.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 10))
            Button(button) { telegram.submit(entry) }
                .buttonStyle(.borderedProminent).disabled(entry.isEmpty || telegram.busy)
        }
    }
}
