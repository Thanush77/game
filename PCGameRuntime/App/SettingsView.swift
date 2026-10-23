import SwiftUI

struct SettingsView: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            Form {
                Section("Installation storage") {
                    Toggle("Copy files into iPhone storage", isOn: $model.copyFiles).disabled(model.busy || model.container != nil)
                    Text(model.copyFiles ? "Creates one local copy. Keep the source unchanged until import completes. Large installations need enough free space." : "Uses the selected folder without making another copy. Choose a folder in On My iPhone for local storage. External storage must stay connected, and the folder must remain accessible.")
                        .font(.caption).foregroundStyle(.secondary)
                }
                Section("Diagnostics") { Toggle("Show memory and thermal measurements", isOn: $model.showMetrics) }
                Section("Game files") {
                    NavigationLink("Downloads") { TelegramDownloadsView() }
                }
                Section("Initial graphics target") {
                    LabeledContent("Internal resolution", value: "1280 × 720")
                    LabeledContent("Frame rate target", value: "30 FPS")
                    LabeledContent("Quality / MSAA", value: "Low / Off")
                    Text("Planning targets only. No game renderer is available to apply these settings or measure game performance.").font(.caption).foregroundStyle(.secondary)
                }
                Section("Input") {
                    Text("PlayStation-style touch controls appear during play. A paired DualSense, DualShock or other supported controller takes over automatically.").font(.subheadline)
                    Text("× / ○ / □ / △ map to A / B / X / Y in Windows games. Use View for the camera and Options for the pause menu. Keys opens Enter, Escape, Tab and Space for launch dialogs.").font(.caption).foregroundStyle(.secondary)
                }
            }.navigationTitle("Settings").navigationBarTitleDisplayMode(.inline).toolbar { Button("Done") { dismiss() } }
        }
    }
}
