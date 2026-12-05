import SwiftUI
import UIKit

/// External on-device preparation UI. Readiness means the exact requested
/// pool was published and the helper detached, never just CS_DEBUGGED.
struct JITEnableView: View {
    let bundleID: String
    /// Base64 of the StikDebug script that allocates our pool, if available.
    var scriptBase64: String? = nil
    /// Returns true only after our controlled pool handover and detach.
    let isReady: () -> Bool
    /// Called once, on the main actor, when readiness is first detected.
    let onReady: () -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var polling = false
    @State private var elapsed = 0
    @State private var stikInstalled = JITEnableView.canOpenStik()
    private let mint = Color(red: 0.55, green: 0.95, blue: 0.74)
    private let poll = Timer.publish(every: 1, on: .main, in: .common).autoconnect()

    var body: some View {
        ZStack {
            Color(red: 0.035, green: 0.05, blue: 0.07).ignoresSafeArea()
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    Label("OFFLINE LAUNCH", systemImage: "wifi.slash")
                        .font(.caption.weight(.bold)).tracking(1.6).foregroundStyle(mint)
                    Text("Enable on-device JIT")
                        .font(.system(size: 30, weight: .black, design: .rounded))
                    Text("StikDebug can prepare executable memory on this iPhone using a local device connection. It requires one-time helper setup. This integration still needs testing on your iOS version; opening the helper does not itself mean preparation succeeded.")
                        .font(.subheadline).foregroundStyle(.secondary)

                    steps

                    if polling {
                        HStack(spacing: 10) {
                            ProgressView().tint(mint)
                            Text("Waiting for JIT… \(elapsed)s").font(.callout.monospacedDigit())
                        }.foregroundStyle(mint)
                    }

                    Button { enable() } label: {
                        Label(stikInstalled ? "ENABLE JIT WITH STIKDEBUG" : "GET STIKDEBUG",
                              systemImage: stikInstalled ? "bolt.fill" : "arrow.down.app")
                            .font(.headline).frame(maxWidth: .infinity).padding(.vertical, 14)
                    }
                    .buttonStyle(.plain).foregroundStyle(.black)
                    .background(mint, in: RoundedRectangle(cornerRadius: 16))

                    Button("I'll do it later") { dismiss() }
                        .buttonStyle(.bordered).tint(mint).frame(maxWidth: .infinity)
                }
                .padding(24)
            }
        }
        .onAppear { if isReady() { finish() } }
        .onReceive(poll) { _ in
            guard polling else { return }
            elapsed += 1
            stikInstalled = JITEnableView.canOpenStik()
            if isReady() { finish() }
            if elapsed >= 600 { polling = false }   // give up the spinner, keep the screen
        }
    }

    private var steps: some View {
        VStack(alignment: .leading, spacing: 12) {
            step(1, "Install StikDebug and configure its device pairing file and LocalDevVPN.")
            step(2, "Start its local VPN connection, then tap Enable below and approve our preparation script.")
            step(3, "Return to PC Games after preparation. Every fresh app process needs preparation; a running session can resume.")
        }
        .padding(18)
        .background(Color.white.opacity(0.055), in: RoundedRectangle(cornerRadius: 16))
    }

    private func step(_ n: Int, _ text: String) -> some View {
        HStack(alignment: .top, spacing: 12) {
            Text("\(n)").font(.caption.bold()).frame(width: 22, height: 22)
                .background(mint.opacity(0.18), in: Circle()).foregroundStyle(mint)
            Text(text).font(.subheadline).foregroundStyle(.secondary)
        }
    }

    private func enable() {
        guard stikInstalled else {
            // Point the user at StikDebug; its install is outside this app.
            if let store = URL(string: "https://github.com/StikDebug/StikDebug") {
                UIApplication.shared.open(store)
            }
            return
        }
        guard let scriptBase64, !scriptBase64.isEmpty else { return }
        var components = URLComponents()
        components.scheme = JITEnableView.helperScheme
        components.host = "enable-jit"
        components.queryItems = [URLQueryItem(name: "bundle-id", value: bundleID),
                                 URLQueryItem(name: "pid", value: String(ProcessInfo.processInfo.processIdentifier)),
                                 URLQueryItem(name: "script-data", value: scriptBase64)]
        guard let url = components.url else { return }
        UIApplication.shared.open(url) { ok in
            polling = ok
            if !ok { stikInstalled = false }
        }
    }

    private func finish() {
        polling = false
        onReady()
        dismiss()
    }

    private static var helperScheme: String {
        for scheme in ["stikdebug", "stikjit"] {
            if let url = URL(string: scheme + "://enable-jit"), UIApplication.shared.canOpenURL(url) { return scheme }
        }
        return "stikdebug"
    }
    private static func canOpenStik() -> Bool {
        guard let url = URL(string: helperScheme + "://enable-jit") else { return false }
        return UIApplication.shared.canOpenURL(url)
    }
}
