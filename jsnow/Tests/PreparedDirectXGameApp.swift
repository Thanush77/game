import SwiftUI
import UIKit

@main struct PreparedDirectXGameApp: App {
    var body: some Scene { WindowGroup { DirectXGameView() } }
}
private struct DirectXGameView: View {
    @StateObject private var game = DirectXGameController()
    var body: some View {
        VStack(spacing: 10) {
            HStack {
                Text("Windows DirectX Pong · JSNOW").font(.headline)
                Spacer()
                Button("Exit") { _ = jn_prepared_directx_game_close() }.disabled(!game.running)
            }
            NativeGameSurface().aspectRatio(800.0 / 600.0, contentMode: .fit)
            Text(game.status).font(.caption).lineLimit(3)
            HStack(spacing: 40) {
                holdControl("Hold ↑", key: 0x57)
                holdControl("Hold ↓", key: 0x53)
            }.disabled(!game.running)
            if !game.running {
                Button("Play with touch controls") { game.start(automated: false) }.buttonStyle(.borderedProminent)
            }
        }.padding().preferredColorScheme(.dark)
            .onReceive(NotificationCenter.default.publisher(for: Notification.Name("JSnowPreparedD3DFrame"))) { notification in
                if let data = notification.userInfo?["png"] as? Data {
                    game.image = UIImage(data: data)
                    let directory = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
                    try? data.write(to: directory.appendingPathComponent("jsnow-directx-game-latest.png"), options: .atomic)
                }
            }
            .task {
                try? await Task.sleep(nanoseconds: 200_000_000)
                if !game.started { game.start(automated: true) }
            }
    }
    private func holdControl(_ label: String, key: UInt32) -> some View {
        Text(label).padding().background(Color.blue).cornerRadius(8)
            .gesture(DragGesture(minimumDistance: 0)
                .onChanged { _ in game.key(key, down: true) }
                .onEnded { _ in game.key(key, down: false) })
    }
}
private struct NativeGameSurface: UIViewRepresentable {
    func makeUIView(context: Context) -> UIView { jn_prepared_metal_surface_create() ?? UIView() }
    func updateUIView(_ view: UIView, context: Context) {}
}
private final class DirectXGameController: ObservableObject, @unchecked Sendable {
    @Published var image: UIImage?
    @Published var status = "Preparing the real Windows DirectX executable"
    @Published var running = false
    var started = false
    private var held: Set<UInt32> = []
    func key(_ key: UInt32, down: Bool) {
        guard running, held.contains(key) != down else { return }
        if jn_prepared_directx_game_key(key, down ? 1 : 0) != 0 {
            if down { held.insert(key) } else { held.remove(key) }
        }
    }
    func start(automated: Bool) {
        guard !running else { return }
        running = true; started = true; held.removeAll()
        status = automated ? "Running the game’s real startup, rendering and input code" : "Hold ↑ or ↓ to move your paddle"
        DispatchQueue.global(qos: .userInitiated).async {
            let directory = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            let name = automated ? "jsnow-directx-game-auto.json" : "jsnow-directx-game-touch.json"
            let result = jn_prepared_directx_game_run(Bundle.main.bundlePath, directory.appendingPathComponent("PreparedPongShaderCache").path,
                directory.appendingPathComponent(name).path, automated ? 1 : 0)
            DispatchQueue.main.async {
                self.running = false; self.held.removeAll()
                self.status = result == 0 ? "Game rendered and exited normally. Ready for touch controls." : "Game stopped; the actual execution report is saved."
            }
        }
    }
}
