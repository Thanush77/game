import SwiftUI
import RuntimeCore

struct DiagnosticsView: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.dismiss) private var dismiss
    @State private var exports: [URL] = []
    var body: some View {
        NavigationStack {
            List {
                Section("Environment") {
                    row("Test scope", HostMetrics.testEnvironment)
                    row("Device", UIDevice.current.model)
                    row("CPU", HostMetrics.architecture)
                    row("OS", UIDevice.current.systemVersion)
                    row("Metal device", model.metalDevice)
                    row("App memory", model.metrics.physicalFootprintBytes.map { ByteCountFormatter.string(fromByteCount: Int64($0), countStyle: .memory) } ?? "Unavailable")
                    row("Thermal state", model.metrics.thermalState)
                    row("Container", model.container?.mode.rawValue ?? "Not imported")
                    row("Executable", model.container?.inspection.executable ?? "Not imported")
                    row("Current stage", model.stage)
                }
                Section("Compatibility subsystems") {
                    ForEach(model.runtimeCapabilities, id: \.component) { item in
                        VStack(alignment: .leading, spacing: 4) {
                            row(item.component, item.status)
                            Text(item.detail).font(.caption).foregroundStyle(.secondary)
                        }.padding(.vertical, 3)
                    }
                }
                Section("Controller") { ControllerDetails(monitor: model.controller) }
                Section("Native Metal conformance") {
                    Text("Renders an offscreen triangle and verifies pixel readback. This does not test Direct3D.").font(.caption)
                    Button("Run Metal test") { model.metalTest() }.disabled(model.busy)
                    if let result = model.metalResult {
                        row("Pixels verified", result.passed ? "PASS" : "FAIL")
                        row("Pipeline archive", result.pipelineArchiveHit.map { $0 ? "Hit (verified)" : "Miss / cold compile" } ?? "Unavailable in this test environment")
                        if let note = result.pipelineArchiveNote { Text(note).font(.caption).foregroundStyle(.secondary) }
                        row("Shader compilation", String(format: "%.2f ms", result.shaderCompilationMilliseconds))
                        row("GPU duration", result.gpuMilliseconds.map { String(format: "%.3f ms", $0) } ?? "Unavailable")
                    }
                }
                if let error = model.lastError {
                    Section("Last error") {
                        row("Component / code", "\(error.component) / \(error.code)")
                        row("Stage", error.stage); Text(error.message); Text(error.possibleCause).font(.caption)
                    }
                }
                Section("Export") {
                    Button("EXPORT DIAGNOSTICS") {
                        do { exports = try model.export() }
                        catch { model.fail(error, component: "DIAGNOSTICS", stage: "export") }
                    }
                    if !exports.isEmpty { ShareLink(items: exports) { Label("Share JSON + text", systemImage: "square.and.arrow.up") } }
                    Text("Exports contain subsystem status and measurements. File paths, game assets, folder bookmarks and credentials are excluded.").font(.caption).foregroundStyle(.secondary)
                }
            }.navigationTitle("Diagnostics").navigationBarTitleDisplayMode(.inline)
                .toolbar { Button("Done") { dismiss() } }
        }
    }
    private func row(_ title: String, _ value: String) -> some View {
        LabeledContent(title) { Text(value).font(.caption.monospaced()).multilineTextAlignment(.trailing) }
    }
}

private struct ControllerDetails: View {
    @ObservedObject var monitor: ControllerMonitor
    var body: some View {
        Text(monitor.controllerName)
        Text(String(format: "Buttons: 0x%04X · LT %d · RT %d", monitor.state.buttons, monitor.state.leftTrigger, monitor.state.rightTrigger))
            .font(.caption.monospacedDigit())
        Text("Controller snapshots feed the Wine build's input bridge. Loaded XInput module and game response require validation.").font(.caption).foregroundStyle(.secondary)
    }
}
