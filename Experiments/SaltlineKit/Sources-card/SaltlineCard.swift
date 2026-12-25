// SALTLINE's title card in HALLOW (25 December 2026). HALLOW and SALTLINE stay two apps: SALTLINE alone fills 2 to 3 GB of memory while it runs, and iOS ends one app without touching the other, so
// HALLOW's other games are left as they are. A touch on START opens SALTLINE (saltline-game://start?from=hallow); there PAUSE has LIBRARY, which opens HALLOW again (hallow-library://back,
// which add_to_hallow.py writes into HALLOW's Info.plist). SALTLINE stays paused behind it, and START goes on with the same drive.
import UIKit
import SwiftUI

@_cdecl("saltline_start")
public func saltline_start() {
    // Runs while the framework loads, before HALLOW's main(). Wait for the app's run loop.
    DispatchQueue.main.async { MainActor.assumeIsolated { SaltlineCardHost.shared.arm() } }
}

struct SaltlineCard: View {
    let start: () -> Void
    private static let picture: UIImage? = Bundle(for: SaltlineCardController.self).url(forResource: "title", withExtension: "jpg").flatMap { UIImage(contentsOfFile: $0.path) }
    private let ink = Color(red: 9.0 / 255, green: 20.0 / 255, blue: 36.0 / 255), line = Color(red: 245.0 / 255, green: 247.0 / 255, blue: 244.0 / 255)
    var body: some View {
        Button(action: start) {
            ZStack(alignment: .bottomLeading) {
                ink
                if let p = SaltlineCard.picture { Image(uiImage: p).resizable().scaledToFill().frame(width: 230, height: 106).clipped() }
                LinearGradient(colors: [ink.opacity(0.85), ink.opacity(0)], startPoint: .bottom, endPoint: .center)
                HStack(alignment: .center) {
                    Text("SALTLINE").font(.system(size: 17, weight: .heavy).width(.expanded)).foregroundColor(line)
                    Spacer()
                    Text("START").font(.system(size: 12, weight: .heavy).width(.expanded)).foregroundColor(ink).padding(.horizontal, 12).frame(height: 28).background(line)
                }.padding(10)
            }.frame(width: 230, height: 106).clipShape(RoundedRectangle(cornerRadius: 10)).overlay(RoundedRectangle(cornerRadius: 10).stroke(line.opacity(0.35), lineWidth: 1))
        }.buttonStyle(.plain).accessibilityLabel("Start SALTLINE")
    }
}

@MainActor final class SaltlineCardHost {
    static let shared = SaltlineCardHost()
    private var window: SaltlineCardWindow?, observer: NSObjectProtocol?
    func arm() {
        observer = NotificationCenter.default.addObserver(forName: UIScene.didActivateNotification, object: nil, queue: .main) { note in
            guard let scene = note.object as? UIWindowScene else { return }
            MainActor.assumeIsolated { SaltlineCardHost.shared.attach(to: scene) }
        }
        for case let scene as UIWindowScene in UIApplication.shared.connectedScenes where scene.activationState == .foregroundActive { attach(to: scene) }
    }
    private func attach(to scene: UIWindowScene) {
        guard window == nil else { return }
        let w = SaltlineCardWindow(windowScene: scene); w.windowLevel = UIWindow.Level(rawValue: UIWindow.Level.normal.rawValue + 1); w.backgroundColor = .clear
        w.rootViewController = SaltlineCardController(); w.isHidden = false          // seen, but never the key window: HALLOW keeps the keyboard and the status bar
        window = w; NSLog("SALTLINE card in HALLOW")
    }
}

/// Touches beside the card go straight through to HALLOW.
final class SaltlineCardWindow: UIWindow {
    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        guard let root = rootViewController as? SaltlineCardController else { return nil }
        if root.presentedViewController != nil { return super.hitTest(point, with: event) }
        guard !root.card.view.isHidden, root.card.view.bounds.contains(root.card.view.convert(point, from: self)) else { return nil }
        return super.hitTest(point, with: event)
    }
}

final class SaltlineCardController: UIViewController {
    let card = UIHostingController(rootView: SaltlineCard(start: {})); private var timer: Timer?
    override func viewDidLoad() {
        super.viewDidLoad(); view.backgroundColor = .clear
        card.rootView = SaltlineCard(start: { [weak self] in self?.start() }); card.view.backgroundColor = .clear; card.view.translatesAutoresizingMaskIntoConstraints = false
        addChild(card); view.addSubview(card.view); card.didMove(toParent: self)
        NSLayoutConstraint.activate([card.view.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor, constant: -16), card.view.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor, constant: -12),
                                     card.view.widthAnchor.constraint(equalToConstant: 230), card.view.heightAnchor.constraint(equalToConstant: 106)])
        timer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in MainActor.assumeIsolated { self?.look() } }
    }
    private var hallow: UIWindow? { return view.window?.windowScene?.windows.first { !($0 is SaltlineCardWindow) && $0.rootViewController != nil } }
    private var top: UIViewController? { var t = hallow?.rootViewController; while let n = t?.presentedViewController { t = n }; return t }
    /// Gone while HALLOW shows a game or a sheet.
    private func look() { let covered: Bool = hallow?.rootViewController?.presentedViewController != nil; if card.view.isHidden != covered { card.view.isHidden = covered }; setNeedsStatusBarAppearanceUpdate() }
    private func start() {
        guard let u = URL(string: "saltline-game://start?from=hallow") else { return }
        UIApplication.shared.open(u, options: [:]) { [weak self] ok in if !ok { MainActor.assumeIsolated { self?.absent() } } }
    }
    private func absent() {
        let a = UIAlertController(title: "SALTLINE is not on this iPhone", message: "Install it from the Mac, then touch START again.", preferredStyle: .alert); a.addAction(UIAlertAction(title: "Close", style: .cancel)); present(a, animated: true)
    }
    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { return top?.supportedInterfaceOrientations ?? .landscape }
    override var prefersStatusBarHidden: Bool { return top?.prefersStatusBarHidden ?? false }
    override var preferredStatusBarStyle: UIStatusBarStyle { return top?.preferredStatusBarStyle ?? .lightContent }
    override var prefersHomeIndicatorAutoHidden: Bool { return top?.prefersHomeIndicatorAutoHidden ?? false }
}
