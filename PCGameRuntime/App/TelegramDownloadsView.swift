import SwiftUI
#if canImport(RuntimeCore)
import RuntimeCore
#endif

struct TelegramDownloadsView: View {
    var allowsFileDownloads = true
    @ObservedObject private var downloads = TelegramDownloadsModel.shared
    @AppStorage("telegramStorageConsent") private var consent = false
    @State private var input = ""
    @State private var disconnecting = false
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    if !consent {
                        Text("Connect your file storage").font(.title2.bold())
                        Text(allowsFileDownloads
                            ? "PC Games uses Telegram to access the files in your Saved Messages and download the files you choose. Your account session is encrypted on this iPhone. You can disconnect in Settings at any time."
                            : "HALLOW connects to your Telegram account to manage your game library. Your account session is encrypted on this iPhone. JSNOW prepares your uploaded games inside HALLOW. You can disconnect here at any time.")
                        Text(allowsFileDownloads ? "Telegram provides the file storage. Downloads run inside PC Games." : "Telegram holds your game files and saves.")
                            .font(.caption).foregroundStyle(.secondary)
                        Button("Agree and connect Telegram") {
                            consent = true; downloads.connect()
                        }.buttonStyle(.borderedProminent).disabled(!downloads.configured)
                        if !downloads.configured {
                            Text("Account connection is not configured in this build.").foregroundStyle(.secondary)
                        }
                    } else {
                        account
                    }
                    if let error = downloads.error {
                        Text(error).font(.subheadline).foregroundStyle(.orange)
                    }
                    if allowsFileDownloads {
                        Text("Downloads pause when iOS suspends PC Games. Reopen Downloads to check progress or resume.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                }.frame(maxWidth: 720, alignment: .leading).padding(20)
                    .frame(maxWidth: .infinity)
            }
            .navigationTitle(allowsFileDownloads ? "Downloads" : "Telegram account").navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } } }
            .onAppear { if consent { downloads.connect() } }
            .onChange(of: downloads.authorization) { _, _ in input = "" }
            .confirmationDialog("Disconnect file storage?", isPresented: $disconnecting, titleVisibility: .visible) {
                Button("Disconnect Telegram", role: .destructive) { downloads.disconnect() }
                Button("Cancel", role: .cancel) {}
            } message: { Text("This ends the Telegram account session in PC Games. Files saved to PC Games/Downloads remain on this iPhone.") }
    }

    @ViewBuilder private var account: some View {
        switch downloads.authorization {
        case .disconnected:
            Text("Connect your account to open your saved files.")
            Button("Connect Telegram") { downloads.connect() }
                .buttonStyle(.borderedProminent).disabled(!downloads.configured)
        case .preparing:
            ProgressView("Connecting securely…")
            if downloads.error != nil { Button("Retry connection") { downloads.connect() } }
        case .phone:
            authentication("Your phone number", hint: "Include the country code, for example +91.", password: false, content: .telephoneNumber)
        case .code(let hint): authentication("Verification code", hint: hint, password: false, content: .oneTimeCode)
        case .password(let hint): authentication("Two-step verification password", hint: hint, password: true)
        case .email: authentication("Email address", hint: "Telegram requires an email address to finish signing in.", password: false)
        case .emailCode(let hint): authentication("Email verification code", hint: "Check \(hint) for the code.", password: false, content: .oneTimeCode)
        case .confirmElsewhere(let link):
            Text("Confirm this connection in your existing Telegram session.")
            Link("Open confirmation", destination: link)
        case .unsupported:
            Text("Telegram requested an authentication step this build does not support yet.")
            Button("Cancel connection") { downloads.disconnect() }
        case .closing: ProgressView("Disconnecting…")
        case .ready:
            HStack {
                Label(downloads.accountName, systemImage: "checkmark.shield.fill")
                Spacer()
                Button("Disconnect", role: .destructive) { disconnecting = true }
            }.font(.subheadline)
            if allowsFileDownloads {
            HStack {
                Text("Your saved files").font(.headline)
                Spacer()
                Button { downloads.refresh() } label: { Image(systemName: "arrow.clockwise") }
                    .disabled(downloads.loadingFiles)
            }
            if downloads.documents.isEmpty, !downloads.loadingFiles {
                Text("No files found on this page. Load more to check older saved files.").foregroundStyle(.secondary)
            }
            ForEach(downloads.documents) { document in documentRow(document) }
            if downloads.loadingFiles { ProgressView("Finding files…") }
            else if downloads.hasMore { Button("Load more files") { downloads.loadMore() } }
            Text("Downloads use iPhone storage. A complete game installation must be imported before it can be launched.")
                .font(.caption).foregroundStyle(.secondary)
            } else {
                Text("Connected. HALLOW uses this account for your Telegram game library.").foregroundStyle(.secondary)
            }
        }
    }

    // One-tap AutoFill: iOS suggests the device's own number and the code from SMS.
    private func authentication(_ title: String, hint: String, password: Bool, content: UITextContentType? = nil) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(title).font(.headline)
            Text(hint).font(.subheadline).foregroundStyle(.secondary)
            Group {
                if password { SecureField(title, text: $input).textContentType(.password) }
                else {
                    TextField(title, text: $input).textInputAutocapitalization(.never).autocorrectionDisabled()
                        .textContentType(content)
                        .keyboardType(content == .telephoneNumber ? .phonePad : content == .oneTimeCode ? .numberPad : .default)
                }
            }.textFieldStyle(.roundedBorder)
            Button {
                let value = input; input = ""; downloads.submit(value)
            } label: {
                if downloads.requestPending { ProgressView() } else { Text("Continue") }
            }.buttonStyle(.borderedProminent)
                .disabled(input.isEmpty || downloads.requestPending)
        }
    }

    private func documentRow(_ document: TelegramDownloadsModel.Document) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(document.name).font(.subheadline.bold()).lineLimit(2)
            if let local = document.localURL {
                HStack {
                    Label("Downloaded", systemImage: "checkmark.circle.fill").foregroundStyle(.green)
                    Spacer()
                    if let saved = downloads.exportedFiles[document.id] {
                        ShareLink("Open / share", item: saved)
                    } else {
                        Button("Save to Files") { downloads.saveToFiles(document) }
                            .disabled(downloads.exportingFiles.contains(document.id))
                    }
                }
                if downloads.exportingFiles.contains(document.id) { ProgressView("Saving to PC Games/Downloads…") }
                if downloads.exportedFiles[document.id] != nil {
                    Text("Saved in Files → On My iPhone → PC Games → Downloads.")
                        .font(.caption).foregroundStyle(.secondary)
                }
                // Keep a direct share action available without copying large files.
                ShareLink("Share downloaded file", item: local).font(.caption)
            } else {
                if document.file.downloadActive || downloads.pendingDownloads.contains(document.id) {
                    if let fraction = document.file.progress { ProgressView(value: fraction) }
                    else { ProgressView() }
                    Text(downloads.pendingDownloads.contains(document.id) ? "Starting download…" : "\(size(document.file.downloadedBytes)) / \(size(document.file.size > 0 ? document.file.size : document.file.expectedSize))")
                        .font(.caption.monospacedDigit()).foregroundStyle(.secondary)
                    Button("Pause download") { downloads.pause(document) }
                } else {
                    HStack {
                        Text(size(document.file.size > 0 ? document.file.size : document.file.expectedSize))
                            .font(.caption).foregroundStyle(.secondary)
                        Spacer()
                        Button(document.file.downloadedBytes > 0 ? "Resume" : "Download") { downloads.download(document) }
                            .disabled(!document.file.canDownload)
                    }
                }
            }
        }.padding(14).background(.quaternary, in: RoundedRectangle(cornerRadius: 14))
    }
    private func size(_ bytes: Int64) -> String { ByteCountFormatter.string(fromByteCount: bytes, countStyle: .file) }
}
