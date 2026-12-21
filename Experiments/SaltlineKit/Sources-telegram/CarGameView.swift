// SALTLINE "Car Game" screen for HALLOW.
// Plays the baked drive (index.html + player.js + drive/) straight from SALTLINE-car-game.zip in Telegram, through a
// custom scheme (WKWebView won't let a page fetch() file:// neighbours). Nothing is installed on the iPhone.
import SwiftUI
import WebKit

struct CarGameWebView: UIViewRepresentable {
    let stream: SaltlineStream
    func makeUIView(context: Context) -> WKWebView {
        let cfg = WKWebViewConfiguration()
        cfg.setURLSchemeHandler(SaltlineSchemeHandler(stream: stream), forURLScheme: "saltline")
        cfg.allowsInlineMediaPlayback = true
        cfg.mediaTypesRequiringUserActionForPlayback = []
        let wv = WKWebView(frame: .zero, configuration: cfg)
        wv.isOpaque = false; wv.backgroundColor = .black
        wv.scrollView.isScrollEnabled = false; wv.scrollView.contentInsetAdjustmentBehavior = .never
        wv.load(URLRequest(url: URL(string: "saltline://game/index.html")!))
        return wv
    }
    func updateUIView(_ uiView: WKWebView, context: Context) {}
}

struct CarGameView: View {
    @ObservedObject var stream: SaltlineStream
    var onClose: () -> Void
    var body: some View {
        ZStack(alignment: .topLeading) {
            CarGameWebView(stream: stream).ignoresSafeArea()
            HStack(spacing: 10) {
                Button(action: onClose) {
                    Image(systemName: "xmark").font(.system(size: 13, weight: .bold))
                        .frame(width: 30, height: 30).background(.black.opacity(0.45), in: Circle())
                }.foregroundStyle(.white.opacity(0.8)).accessibilityLabel("Close Car Game")
                if let problem = stream.problem {
                    Label(problem, systemImage: "wifi.exclamationmark").font(.caption.weight(.semibold))
                        .padding(.horizontal, 10).padding(.vertical, 6).background(.black.opacity(0.55), in: Capsule())
                        .foregroundStyle(.orange)
                } else if stream.waiting {
                    HStack(spacing: 6) { ProgressView().controlSize(.mini).tint(.white); Text("Streaming from Telegram") }
                        .font(.caption.weight(.semibold)).padding(.horizontal, 10).padding(.vertical, 6)
                        .background(.black.opacity(0.45), in: Capsule()).foregroundStyle(.white.opacity(0.85))
                }
            }.padding(.leading, 18).padding(.top, 12)
        }
        .background(Color.black)
        .statusBarHidden(true)
        .persistentSystemOverlays(.hidden)
    }
}
