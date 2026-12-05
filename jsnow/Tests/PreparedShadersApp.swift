import SwiftUI
import Foundation

@main struct PreparedShadersApp: App {
    var body: some Scene { WindowGroup { PreparedShadersView() } }
}
private struct PreparedShadersView: View {
    @State private var started = false
    @State private var message = "Preparing DirectX shaders before drawing…"
    var body: some View {
        VStack(spacing: 18) {
            Text("JSNOW · Shader Preparation").font(.title2)
            Text(message).font(.body)
            Text("Compatibility development test · not a game").font(.caption)
        }.padding().task {
            guard !started else { return };started = true
            message = await Task.detached(priority: .userInitiated) {
                guard jn_cpu_debugger_state() == 0 else { return "Detach the debugger before running." }
                let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
                let cache = documents.appendingPathComponent("jsnow-prepared-shader-check-cache", isDirectory: true)
                let report = documents.appendingPathComponent("jsnow-prepared-shaders.json")
                guard let fixture = Bundle.main.resourceURL else { return "Shader fixture unavailable." }
                let status = fixture.path.withCString { directory in
                    cache.path.withCString { cachePath in
                        report.path.withCString { reportPath in jn_prepared_shader_device_checks(directory, cachePath, reportPath) }
                    }
                }
                return status == 0 ? "DirectX shaders prepared and cached.\nMetal pixels match both rendered frames." : "Shader preparation needs a correction. Report saved."
            }.value
        }
    }
}
