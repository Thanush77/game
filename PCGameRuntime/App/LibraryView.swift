import SwiftUI
import UniformTypeIdentifiers
import RuntimeCore

struct LibraryView: View {
    @EnvironmentObject private var model: AppModel
    @State private var importing = false
    @State private var diagnostics = false
    @State private var settings = false
    @State private var arena = false
    @State private var stream = false
    private let mint = Color(red: 0.55, green: 0.95, blue: 0.74)
    private let panel = Color.white.opacity(0.055)
    private let clock = Timer.publish(every: 1, on: .main, in: .common).autoconnect()

    var body: some View {
        // Landscape-first: a fixed hero column on the left keeps PLAY and
        // IMPORT permanently on screen, so they never sit below a scroll fold.
        // Details scroll independently on the right.
        GeometryReader { geo in
            let wide = geo.size.width > geo.size.height
            let heroWidth = wide ? max(320, geo.size.width * 0.42) : geo.size.width
            ZStack {
                Color(red: 0.035, green: 0.05, blue: 0.07).ignoresSafeArea()
                if wide {
                    HStack(spacing: 0) {
                        hero.frame(width: heroWidth)
                        Divider().overlay(Color.white.opacity(0.08))
                        details
                    }
                } else {
                    ScrollView { VStack(spacing: 20) { hero; details }.padding(.bottom, 24) }
                }
            }
        }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.folder]) { result in
            switch result {
            case .success(let url): model.importFolder(url)
            case .failure(let error): model.fail(error, component: "IMPORT", stage: "folder-selection")
            }
        }
        .sheet(isPresented: $settings) { SettingsView() }
        .sheet(isPresented: $diagnostics) { DiagnosticsView() }
        .sheet(isPresented: $arena) { HallowArenaLibraryView() }
        .fullScreenCover(isPresented: $stream) { HallowArenaStreamView() }
        .onReceive(clock) { _ in model.refreshMetrics() }
        .task { model.runTransferActionsIfRequested(); model.runNativeConformanceIfRequested() }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.didReceiveMemoryWarningNotification)) { _ in model.memoryWarning() }
    }

    // MARK: - Hero (always visible)

    private var hero: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Label("HALLOW", systemImage: "gamecontroller.fill")
                    .font(.caption.weight(.semibold)).tracking(1.6)
                Spacer()
                Circle().fill(statusColor).frame(width: 7, height: 7)
            }.foregroundStyle(mint)

            ScrollView {
                VStack(alignment: .leading, spacing: 10) {
                    Text("Grand Theft\nAuto V")
                        .font(.system(size: 34, weight: .black, design: .rounded))
                        .fixedSize(horizontal: false, vertical: true)
                    Text("WINDOWS • LOCAL PLAY").font(.caption.weight(.semibold))
                        .tracking(1.4).foregroundStyle(.secondary)
                    statusPill
                }.frame(maxWidth: .infinity, alignment: .leading)
            }
            // Actions remain outside the scroll view, including on short
            // landscape screens and at larger accessibility text sizes.
            VStack(spacing: 8) {
                playButton
                if model.canCancelLaunch {
                    Button("CANCEL LAUNCH") { model.cancelLaunch() }
                        .font(.caption.weight(.bold)).buttonStyle(.bordered).tint(mint)
                }
                if model.container == nil { importButton }
                if let hint = primaryHint {
                    Text(hint).font(.caption).foregroundStyle(.secondary)
                        .lineLimit(2).frame(maxWidth: .infinity, alignment: .leading)
                }
            }.fixedSize(horizontal: false, vertical: true).layoutPriority(1)
        }
        .padding(18)
    }

    private var playButton: some View {
        let enabled = model.canPlay || model.canResumeGame
        return Button {
            if model.canResumeGame { model.resumeGame() } else { model.play() }
        } label: {
            HStack(spacing: 12) {
                if model.waitingForMacPreparation { Image(systemName: "desktopcomputer") }
                else if model.launchPreparing { ProgressView().tint(mint) }
                else { Image(systemName: "play.fill") }
                Text(model.canResumeGame ? "RESUME" : model.waitingForMacPreparation ? "WAITING FOR MAC" : model.launchPreparing ? "PREPARING…" : "PLAY")
                    .font(.system(size: 20, weight: .heavy, design: .rounded))
            }
            .frame(maxWidth: .infinity).padding(.vertical, 14)
        }
        .buttonStyle(.plain)
        .foregroundStyle(enabled ? .black : .white.opacity(0.6))
        .background(enabled ? mint : Color.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 16))
        .disabled(!enabled)
    }

    private var importButton: some View {
        VStack(spacing: 10) {
            Button { importing = true } label: {
                Label("IMPORT GTA V", systemImage: "square.and.arrow.down")
                    .frame(maxWidth: .infinity).padding(.vertical, 11)
            }.buttonStyle(.borderedProminent).tint(mint).foregroundStyle(.black)
                .disabled(model.busy)
            if model.usbTransferAvailable {
                Button("IMPORT USB TRANSFER") { model.importUSBGame() }
                    .buttonStyle(.bordered).tint(mint).disabled(model.busy)
            }
        }
    }

    private var statusPill: some View {
        HStack(spacing: 8) {
            Text(model.status.rawValue.uppercased())
                .font(.caption.weight(.bold))
            if model.busy { ProgressView().controlSize(.mini).tint(mint) }
        }
        .padding(.horizontal, 12).padding(.vertical, 8)
        .background(statusColor.opacity(0.14), in: Capsule())
        .foregroundStyle(statusColor)
    }

    private var statusColor: Color {
        switch model.status {
        case .running: return mint
        case .error: return .orange
        default: return model.canPlay ? mint : .secondary
        }
    }

    private var primaryHint: String? {
        if model.launchPreparing { return model.launchMessage }
        if model.canResumeGame { return "Resume your existing session without preparing again." }
        if model.status == .running { return model.stage }
        if model.canPlay { return "Ready. Tap PLAY to launch." }
        return model.blockers.first
    }

    // MARK: - Details (scrollable)

    private var details: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                card {
                    Label("Streaming experiment", systemImage: "display").font(.headline)
                    Text("The iPhone receives video and sends controls. A configured development service runs this original test game.")
                        .font(.subheadline).foregroundStyle(.secondary)
                    Button("OPEN STREAM") { stream = true }.buttonStyle(.bordered).tint(mint)
                }
                card {
                    Label("Local validation game", systemImage: "sparkles").font(.headline)
                    Text("Engineering control for touch, graphics and sound. This diagnostic runs on the iPhone; the consumer streaming engine is a separate development milestone.")
                        .font(.subheadline).foregroundStyle(.secondary)
                    Button("PLAY ARENA") { arena = true }.buttonStyle(.borderedProminent).tint(mint).foregroundStyle(.black)
                        .accessibilityIdentifier("library.arena")
                }
                if model.launchPreparing {
                    card {
                        Label(model.waitingForMacPreparation ? "Mac preparation required" : "Preparing game",
                              systemImage: model.waitingForMacPreparation ? "desktopcomputer" : "hourglass").font(.headline)
                        Text(model.launchMessage).font(.subheadline)
                        if !model.waitingForMacPreparation { ProgressView().tint(mint) }
                        Text(model.waitingForMacPreparation
                             ? "This development build needs Mac-assisted setup for each fresh game launch. Independent offline GTA startup is still being developed."
                             : "Game files are ready. Runtime preparation must finish before GTA can start.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                }
                if model.busy, let progress = model.progress, progress.totalBytes > 0 {
                    card {
                        ProgressView(value: Double(progress.completedBytes), total: Double(progress.totalBytes)).tint(mint)
                        Text("\(ByteCountFormatter.string(fromByteCount: progress.completedBytes, countStyle: .file)) / \(ByteCountFormatter.string(fromByteCount: progress.totalBytes, countStyle: .file))")
                            .font(.caption.monospacedDigit()).foregroundStyle(.secondary)
                        Button("Cancel import", role: .cancel) { model.cancelImport() }
                    }
                }

                card {
                    Label("Execution status", systemImage: "wrench.and.screwdriver").font(.headline)
                    if model.blockers.isEmpty {
                        Text("All checks passed.").font(.subheadline).foregroundStyle(mint)
                    } else {
                        ForEach(model.blockers, id: \.self) {
                            Label($0, systemImage: "circle").labelStyle(.titleAndIcon)
                                .font(.subheadline).foregroundStyle(.secondary)
                        }
                    }
                    if model.status == .running {
                        Text(model.stage).font(.caption.monospaced()).foregroundStyle(mint)
                    }
                }

                if let error = model.lastError {
                    card {
                        Text("\(error.component) · \(error.code)").font(.caption.monospaced().bold())
                        Text(error.message).font(.subheadline)
                        Text(error.possibleCause).font(.caption)
                    }.foregroundStyle(.orange)
                }

                if let inspection = model.container?.inspection {
                    card {
                        Text("Installation inspection").font(.headline)
                        Text("\(inspection.executable) · \(inspection.pe.format) · \(inspection.pe.architecture)")
                        Text("\(inspection.pe.sections.count) sections · \(inspection.pe.imports.count) static imports")
                        Text("Graphics: \(inspection.graphicsEvidence.isEmpty ? "Requires runtime inspection" : inspection.graphicsEvidence.joined(separator: ", "))")
                    }.font(.caption).foregroundStyle(.secondary)
                }

                HStack(spacing: 12) {
                    Button { settings = true } label: { Label("SETTINGS", systemImage: "slider.horizontal.3").frame(maxWidth: .infinity) }
                    Button { diagnostics = true } label: { Label("DIAGNOSTICS", systemImage: "waveform.path.ecg").frame(maxWidth: .infinity) }
                }.font(.caption.weight(.bold)).buttonStyle(.bordered).tint(mint)

                if model.showMetrics {
                    Text("Memory: \(model.metrics.physicalFootprintBytes.map { ByteCountFormatter.string(fromByteCount: Int64($0), countStyle: .memory) } ?? "unavailable") · Thermal: \(model.metrics.thermalState)")
                        .font(.caption.monospacedDigit()).foregroundStyle(mint)
                }

                Text(HostMetrics.testEnvironment)
                    .font(.caption2).foregroundStyle(.secondary)
            }
            .padding(22)
        }
    }

    @ViewBuilder private func card<Content: View>(@ViewBuilder _ content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 10) { content() }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(18)
            .background(panel, in: RoundedRectangle(cornerRadius: 18))
    }
}
