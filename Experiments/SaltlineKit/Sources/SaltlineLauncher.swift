// Adds a small "SALTLINE" button above HALLOW's own screens. It hides itself while HALLOW shows a full-screen game,
// and opens SALTLINE, the real driving game. Touches anywhere else go straight through to HALLOW.
import UIKit
import SwiftUI

@_cdecl("saltline_start")
public func saltline_start() {
    // Runs while the framework loads, before HALLOW's main(). Wait for the app's run loop.
    DispatchQueue.main.async { MainActor.assumeIsolated { SaltlineLauncher.shared.arm() } }
}

@MainActor final class SaltlineLauncher {
    static let shared = SaltlineLauncher()
    private var window: SaltlinePassthroughWindow?
    private var observer: NSObjectProtocol?

    func arm() {
        NSLog("SALTLINE launcher armed")
        observer = NotificationCenter.default.addObserver(forName: UIScene.didActivateNotification, object: nil, queue: .main) { note in
            guard let scene = note.object as? UIWindowScene else { return }
            MainActor.assumeIsolated { SaltlineLauncher.shared.attach(to: scene) }
        }
        for case let scene as UIWindowScene in UIApplication.shared.connectedScenes where scene.activationState == .foregroundActive {
            attach(to: scene)
        }
    }

    private func attach(to scene: UIWindowScene) {
        guard window == nil else { return }
        let w = SaltlinePassthroughWindow(windowScene: scene)
        w.windowLevel = UIWindow.Level(rawValue: UIWindow.Level.normal.rawValue + 1)
        w.backgroundColor = .clear
        w.rootViewController = SaltlineLauncherController()
        w.isHidden = false          // visible, but never made key: HALLOW keeps keyboard focus and status bar.
        window = w
        NSLog("SALTLINE launcher attached")
        // Test launches from the Mac (devicectl ... --saltline-open) open the game without a tap.
        if ProcessInfo.processInfo.arguments.contains("--saltline-open") || ProcessInfo.processInfo.arguments.contains("--saltline-test") {
            DispatchQueue.main.asyncAfter(deadline: .now() + 2) {
                (w.rootViewController as? SaltlineLauncherController)?.openGame()
            }
        }
    }
}

final class SaltlinePassthroughWindow: UIWindow {
    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        guard let root = rootViewController as? SaltlineLauncherController else { return nil }
        if root.presentedViewController != nil { return super.hitTest(point, with: event) }
        let hit = super.hitTest(point, with: event)
        return (hit != nil && hit!.isDescendant(of: root.button) && !root.button.isHidden) ? hit : nil
    }
}

final class SaltlineLauncherController: UIViewController {
    let button = UIButton(type: .system)
    private var timer: Timer?

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .clear
        var config = UIButton.Configuration.filled()
        config.title = "SALTLINE"
        config.image = UIImage(systemName: "car.fill")
        config.imagePadding = 6
        config.cornerStyle = .capsule
        config.baseBackgroundColor = UIColor(red: 0.98, green: 0.78, blue: 0.36, alpha: 0.92)
        config.baseForegroundColor = .black
        config.contentInsets = NSDirectionalEdgeInsets(top: 8, leading: 14, bottom: 8, trailing: 16)
        config.titleTextAttributesTransformer = UIConfigurationTextAttributesTransformer { attributes in
            var a = attributes; a.font = UIFont.systemFont(ofSize: 14, weight: .heavy).italic(); return a
        }
        button.configuration = config
        button.accessibilityLabel = "SALTLINE Car Game"
        button.translatesAutoresizingMaskIntoConstraints = false
        button.addTarget(self, action: #selector(openGame), for: .touchUpInside)
        view.addSubview(button)
        NSLayoutConstraint.activate([
            button.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor, constant: -16),
            button.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor, constant: -12),
        ])
        timer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in
            MainActor.assumeIsolated { self?.refreshVisibility() }
        }
    }

    /// HALLOW's own window (not this overlay).
    private var hallowWindow: UIWindow? {
        view.window?.windowScene?.windows.first { !($0 is SaltlinePassthroughWindow) && $0.rootViewController != nil }
    }
    private var hallowTop: UIViewController? {
        var top = hallowWindow?.rootViewController
        while let next = top?.presentedViewController { top = next }
        return top
    }

    private func refreshVisibility() {
        // Hide over HALLOW's full-screen games and sheets; show on its main screen.
        let covered = hallowWindow?.rootViewController?.presentedViewController != nil
        if button.isHidden != covered { button.isHidden = covered }
        setNeedsStatusBarAppearanceUpdate()
    }

    @objc func openGame() {
        let host = UIHostingController(rootView: SaltlineGameView(onClose: { [weak self] in self?.close() }))
        host.modalPresentationStyle = .fullScreen
        host.overrideUserInterfaceStyle = .dark
        view.window?.makeKey()
        present(host, animated: true)
    }

    private func close() {
        dismiss(animated: true) { [weak self] in self?.hallowWindow?.makeKey() }
    }

    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { hallowTop?.supportedInterfaceOrientations ?? .landscape }
    override var prefersStatusBarHidden: Bool { hallowTop?.prefersStatusBarHidden ?? false }
    override var preferredStatusBarStyle: UIStatusBarStyle { hallowTop?.preferredStatusBarStyle ?? .lightContent }
    override var prefersHomeIndicatorAutoHidden: Bool { hallowTop?.prefersHomeIndicatorAutoHidden ?? false }
}

private extension UIFont {
    func italic() -> UIFont {
        guard let d = fontDescriptor.withSymbolicTraits(fontDescriptor.symbolicTraits.union(.traitItalic)) else { return self }
        return UIFont(descriptor: d, size: pointSize)
    }
}
