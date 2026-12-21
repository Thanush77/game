// SALTLINE, the real game: the 3D driving game (three.js, real car physics, the whole 15 km route) running inside Hallow.
// Its files ship inside SaltlineKit.framework/SaltlineGame and are served through saltline://game/, because WKWebView
// won't load ES modules or fetch() from file://.
import SwiftUI
import WebKit
import UniformTypeIdentifiers

enum SaltlineGameFiles {
    /// SaltlineKit.framework/SaltlineGame
    static var root: URL? {
        Bundle(for: SaltlineGameSchemeHandler.self).url(forResource: "SaltlineGame", withExtension: nil)
    }
}

/// saltline://game/<path>  ->  SaltlineKit.framework/SaltlineGame/<path>
final class SaltlineGameSchemeHandler: NSObject, WKURLSchemeHandler {
    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url else { return }
        var path = url.path.isEmpty || url.path == "/" ? "index.html" : String(url.path.dropFirst())
        path = path.removingPercentEncoding ?? path
        guard let root = SaltlineGameFiles.root?.standardizedFileURL else {
            task.didFailWithError(URLError(.fileDoesNotExist)); return
        }
        let file = root.appendingPathComponent(path).standardizedFileURL
        guard file.path.hasPrefix(root.path + "/"), let data = try? Data(contentsOf: file, options: .mappedIfSafe) else {
            task.didReceive(HTTPURLResponse(url: url, statusCode: 404, httpVersion: "HTTP/1.1", headerFields: ["Content-Length": "0"])!)
            task.didFinish(); return
        }
        let ext = file.pathExtension.lowercased()
        let mime = ext == "js" || ext == "mjs" ? "text/javascript" : (UTType(filenameExtension: ext)?.preferredMIMEType ?? "application/octet-stream")
        task.didReceive(HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1",
            headerFields: ["Content-Type": mime, "Content-Length": "\(data.count)", "Cache-Control": "no-cache"])!)
        task.didReceive(data); task.didFinish()
    }
    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}
}

final class SaltlineGameMessages: NSObject, WKScriptMessageHandler {
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        let heat = ["nominal", "fair", "serious", "critical"][min(3, ProcessInfo.processInfo.thermalState.rawValue)]
        NSLog("SALTLINE game: %@ [heat %@, low power %@]", "\(message.body)", heat, ProcessInfo.processInfo.isLowPowerModeEnabled ? "on" : "off")
    }
}

/// If iOS stops the web content process (memory), reload the game instead of leaving a black screen.
final class SaltlineGameNavigation: NSObject, WKNavigationDelegate {
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        NSLog("SALTLINE game: web content process ended; reloading")
        webView.reload()
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        NSLog("SALTLINE game: navigation failed: %@", error.localizedDescription)
    }
}

struct SaltlineGameWebView: UIViewRepresentable {
    func makeCoordinator() -> SaltlineGameNavigation { SaltlineGameNavigation() }
    func makeUIView(context: Context) -> WKWebView {
        // Test launches from the Mac (--saltline-test): the autopilot drives from 2.5 km and the frame rate is logged.
        let test = ProcessInfo.processInfo.arguments.contains("--saltline-test")
        let cfg = WKWebViewConfiguration()
        cfg.setURLSchemeHandler(SaltlineGameSchemeHandler(), forURLScheme: "saltline")
        cfg.allowsInlineMediaPlayback = true
        cfg.mediaTypesRequiringUserActionForPlayback = []
        // Page errors go to Hallow's log (lines start with "SALTLINE game:").
        let log = """
        (() => { const post = m => { try { webkit.messageHandlers.saltline.postMessage(String(m)); } catch (_) {} };
          addEventListener('error', e => post('error ' + e.message + ' @' + (e.filename || '') + ':' + e.lineno));
          addEventListener('unhandledrejection', e => post('rejection ' + (e.reason && (e.reason.stack || e.reason))));
          const ce = console.error.bind(console); console.error = (...a) => { post('console ' + a.join(' ')); ce(...a); };
          addEventListener('load', () => post('loaded ' + innerWidth + 'x' + innerHeight + ' dpr ' + devicePixelRatio));
          let ft = []; if (\(test)) { let last = performance.now(); const tick = t => { ft.push(t - last); last = t; requestAnimationFrame(tick); }; requestAnimationFrame(tick); }
          if (\(test)) setInterval(() => { const g = id => document.getElementById(id);
            const s = ft.slice().sort((a, b) => a - b); const p = q => s.length ? s[Math.min(s.length - 1, Math.floor(q * s.length))].toFixed(1) : '?'; ft = [];
            post('frames ms p50=' + p(0.5) + ' p90=' + p(0.9) + ' p99=' + p(0.99) + ' n=' + s.length);
            post('status fps=' + (g('fps') ? g('fps').textContent : '?') + ' load=' + (g('loadtxt') ? g('loadtxt').textContent : '')
              + ' menu=' + (g('menu') && !g('menu').classList.contains('off')) + ' speed=' + (g('spd') ? g('spd').textContent : '')
              + ' km=' + (g('togo') ? g('togo').textContent : '')); }, 3000); })();
        """
        cfg.userContentController.addUserScript(WKUserScript(source: log, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        cfg.userContentController.add(SaltlineGameMessages(), name: "saltline")
        let wv = WKWebView(frame: .zero, configuration: cfg)
        wv.navigationDelegate = context.coordinator
        wv.isOpaque = false; wv.backgroundColor = .black
        wv.scrollView.isScrollEnabled = false; wv.scrollView.bounces = false
        wv.scrollView.contentInsetAdjustmentBehavior = .never
        wv.isInspectable = true
        wv.load(URLRequest(url: URL(string: test ? "saltline://game/index.html?s=5050&v=30" : "saltline://game/index.html")!))
        return wv
    }
    func updateUIView(_ uiView: WKWebView, context: Context) {}
}

struct SaltlineGameView: View {
    var onClose: () -> Void
    var body: some View {
        ZStack(alignment: .leading) {
            Color.black.ignoresSafeArea()
            if SaltlineGameFiles.root != nil {
                SaltlineGameWebView().ignoresSafeArea()
            } else {
                Text("SALTLINE's game files are missing from this build.").foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
            Button(action: onClose) {
                Image(systemName: "xmark").font(.system(size: 12, weight: .bold))
                    .frame(width: 28, height: 28).background(.black.opacity(0.4), in: Circle())
            }
            .foregroundStyle(.white.opacity(0.75)).padding(.leading, 10)
            .accessibilityLabel("Close SALTLINE")
        }
        .statusBarHidden(true)
        .persistentSystemOverlays(.hidden)
        .onAppear { UIApplication.shared.isIdleTimerDisabled = true }
        .onDisappear { UIApplication.shared.isIdleTimerDisabled = false }
    }
}
