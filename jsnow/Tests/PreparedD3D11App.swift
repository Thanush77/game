import SwiftUI
import UIKit
import Foundation

@main struct PreparedD3D11App: App {
    var body: some Scene { WindowGroup { PreparedD3D11View() } }
}
private struct PreparedD3D11View: View {
    @State private var started = false
    @State private var image: UIImage?
    @State private var status = "Preparing the Windows DirectX sample…"
    var body: some View {
        VStack(spacing: 16) {
            Text("JSNOW · Prepared DirectX 11").font(.headline)
            if let image {
                Image(uiImage: image).resizable().interpolation(.none).scaledToFit()
                    .frame(width: 280, height: 280).background(Color.black)
            } else {
                ProgressView().frame(width: 280, height: 280)
            }
            Text(status).font(.system(.caption, design: .monospaced))
            Text("Compatibility sample · not a game").font(.caption2)
        }.padding()
        .onReceive(NotificationCenter.default.publisher(for: Notification.Name("JSnowPreparedD3DFrame"))) { notification in
            if let data = notification.userInfo?["png"] as? Data, let rendered = UIImage(data: data) {
                image = rendered
            }
        }.task {
            guard !started else { return }
            started = true
            status = await Task.detached(priority: .userInitiated) { runPreparedTriangle() }.value
        }
    }
}
private func runPreparedTriangle() -> String {
    let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    let cache = documents.appendingPathComponent("jsnow-prepared-d3d11-shaders", isDirectory: true)
    let report = documents.appendingPathComponent("jsnow-prepared-d3d11.json")
    let result = Bundle.main.bundlePath.withCString { bundlePath in
        cache.path.withCString { cachePath in
            report.path.withCString { reportPath in
                jn_prepared_d3d11_device_run(bundlePath, cachePath, reportPath)
            }
        }
    }
    guard let data = try? Data(contentsOf: report),
          let values = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
        return "Windows sample stopped; no report was available."
    }
    if result == 0 {
        return "Windows sample completed\nDraws: \(values["draws"] ?? 0)\nNative instructions: \(values["nativeInstructions"] ?? 0)\nInterpreter instructions: \(values["interpreterInstructions"] ?? 0)"
    }
    return "Windows sample stopped\n\(values["error"] ?? values["status"] ?? "Unknown result")"
}
