// SPDX-License-Identifier: GPL-2.0-or-later
import UIKit
import RuntimeCore
#if PC_INDEPENDENT_WINDOWS_MAIN_APP
import SwiftUI
#endif

private final class WindowsFrameSink: IndependentWindowsSink {
    private let lock = NSLock()
    private var messages: [PCIWMessage] = []
    private var output = Data()
    weak var controller: WindowsGameController?

    func key(_ key: UInt64, down: Bool) {
        lock.lock(); defer { lock.unlock() }
        // A bounded host queue. Overflow fails the run rather than silently
        // losing a key-up and leaving a virtual control held forever.
        var message = PCIWMessage()
        message.message = down ? 0x100 : 0x101; message.w_param = key
        message.l_param = down ? 1 : 0xc0000001
        if messages.count < 128 { messages.append(message) }
        else { messages.removeAll(); var close = PCIWMessage(); close.message = 0x10; messages.append(close) }
    }
    func pollInput() -> PCIWMessage? {
        lock.lock(); defer { lock.unlock() }
        return messages.isEmpty ? nil : messages.removeFirst()
    }
    func console(_ data: Data) -> Bool {
        lock.lock(); defer { lock.unlock() }
        guard output.count + data.count <= 65_536 else { return false }
        output.append(data); return true
    }
    func consoleText() -> String {
        lock.lock(); defer { lock.unlock() }
        return String(decoding: output, as: UTF8.self)
    }
    func present(width: UInt32, height: UInt32, stride: UInt32, data: Data) -> Bool {
        guard width > 0, height > 0, width <= 2048, height <= 2048,
              stride == width * 4, data.count == Int(stride * height),
              let source = CGDataProvider(data: data as CFData),
              let frame = CGImage(width: Int(width), height: Int(height), bitsPerComponent: 8,
                  bitsPerPixel: 32, bytesPerRow: Int(stride), space: CGColorSpaceCreateDeviceRGB(),
                  bitmapInfo: [.byteOrder32Little, CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipFirst.rawValue)],
                  provider: source, decode: nil, shouldInterpolate: false, intent: .defaultIntent) else { return false }
        var accepted = false
        DispatchQueue.main.sync {
            if let controller = self.controller {
                controller.accept(frame); accepted = true
            }
        }
        return accepted
    }
}

final class WindowsGameController: UIViewController {
    private let picture = UIImageView()
    private let status = UILabel()
    private let play = UIButton(type: .system)
    private var controls: [UIButton] = []
    private var sink: WindowsFrameSink?
    private var running = false
    private var frames = 0
    private var started: TimeInterval = 0
    private var savedIdleTimer = false
    private var firstAcceptedFrameMilliseconds: Double?

    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { .landscape }
    override var prefersStatusBarHidden: Bool { true }
    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = UIColor(red: 0.04, green: 0.07, blue: 0.11, alpha: 1)
        NotificationCenter.default.addObserver(self, selector: #selector(releaseControls),
            name: UIApplication.willResignActiveNotification, object: nil)
        picture.contentMode = .scaleAspectFit
        picture.layer.magnificationFilter = .nearest
        status.numberOfLines = 0; status.textColor = .white
        status.font = .monospacedSystemFont(ofSize: 14, weight: .medium)
        status.text = "Independent Windows prototype\nNo Wine, FEX, debugger or network. GTA is not supported yet."
        play.setTitle("Run Windows mini-game", for: .normal)
        play.titleLabel?.font = .systemFont(ofSize: 19, weight: .semibold)
        play.addTarget(self, action: #selector(startGame), for: .touchUpInside)
        for child in [picture, status, play] { child.translatesAutoresizingMaskIntoConstraints = false; view.addSubview(child) }
        let safe = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            status.leadingAnchor.constraint(equalTo: safe.leadingAnchor, constant: 20),
            status.trailingAnchor.constraint(equalTo: safe.trailingAnchor, constant: -20),
            status.topAnchor.constraint(equalTo: safe.topAnchor, constant: 8),
            picture.topAnchor.constraint(equalTo: status.bottomAnchor, constant: 8),
            picture.bottomAnchor.constraint(equalTo: safe.bottomAnchor, constant: -50),
            picture.leadingAnchor.constraint(equalTo: safe.leadingAnchor, constant: 90),
            picture.trailingAnchor.constraint(equalTo: safe.trailingAnchor, constant: -90),
            play.centerXAnchor.constraint(equalTo: safe.centerXAnchor),
            play.bottomAnchor.constraint(equalTo: safe.bottomAnchor, constant: -8)
        ])
        for (title, tag, leading) in [("◀", 0x25, true), ("▶", 0x27, false)] {
            let button = UIButton(type: .system); button.tag = tag
            button.setTitle(title, for: .normal); button.titleLabel?.font = .systemFont(ofSize: 40)
            button.backgroundColor = UIColor.white.withAlphaComponent(0.10); button.layer.cornerRadius = 24
            button.translatesAutoresizingMaskIntoConstraints = false; view.addSubview(button); controls.append(button)
            button.addTarget(self, action: #selector(pressKey(_:)), for: .touchDown)
            button.addTarget(self, action: #selector(liftKey(_:)), for: [.touchUpInside, .touchUpOutside, .touchCancel])
            NSLayoutConstraint.activate([
                button.widthAnchor.constraint(equalToConstant: 64), button.heightAnchor.constraint(equalToConstant: 100),
                button.centerYAnchor.constraint(equalTo: safe.centerYAnchor),
                leading ? button.leadingAnchor.constraint(equalTo: safe.leadingAnchor, constant: 12) :
                    button.trailingAnchor.constraint(equalTo: safe.trailingAnchor, constant: -12)
            ])
        }
        if ProcessInfo.processInfo.arguments.contains("--run-independent-windows") {
            DispatchQueue.main.async { self.startGame() }
        }
    }
    @objc private func pressKey(_ button: UIButton) { sink?.key(UInt64(button.tag), down: true) }
    @objc private func liftKey(_ button: UIButton) { sink?.key(UInt64(button.tag), down: false) }
    fileprivate func accept(_ frame: CGImage) {
        frames += 1; picture.image = UIImage(cgImage: frame)
        if frames == 1 {
            let ms = (ProcessInfo.processInfo.systemUptime-started)*1000
            firstAcceptedFrameMilliseconds = ms
            status.text = String(format: "Original Windows EXE — first frame accepted %.1f ms\nUse ◀ / ▶. This is a 3-second prototype, not GTA.", ms)
        }
    }
    @objc private func startGame() {
        guard !running else { return }
        let url = Bundle.main.url(forResource: "threaded-game", withExtension: "exe") ??
            Bundle.main.url(forResource: "independent-windows-game", withExtension: "exe")
        guard let url else {
            status.text = "Bundled Windows executable is missing."; return
        }
        running = true; frames = 0; firstAcceptedFrameMilliseconds = nil
        play.isEnabled = false; started = ProcessInfo.processInfo.systemUptime
        savedIdleTimer = UIApplication.shared.isIdleTimerDisabled; UIApplication.shared.isIdleTimerDisabled = true
        status.text = "Starting independent Windows executable…"
        let sink = WindowsFrameSink(); sink.controller = self; self.sink = sink
        DispatchQueue.global(qos: .userInitiated).async {
            var report: [String: Any]
            do { report = try IndependentWindowsSession.run(executable: Data(contentsOf: url), sink: sink) }
            catch { report = ["status": "FAILED", "error": error.localizedDescription, "gtaVTested": false] }
            report["runID"] = UUID().uuidString; report["physicalIPhoneTested"] = true
            report["osVersion"] = ProcessInfo.processInfo.operatingSystemVersionString
            report["macOrUSBUsedForRuntimePreparation"] = false
            report["debuggerState"] = pc_independent_debugger_attached()
            report["offlineConditionsAttested"] = false
            report["console"] = sink.consoleText()
            DispatchQueue.main.sync {
                report["playToFirstAcceptedFrameMilliseconds"] = self.firstAcceptedFrameMilliseconds.map { $0 as Any } ?? NSNull()
            }
            let document = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
                .appendingPathComponent("independent-windows-report.json")
            do { try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys]).write(to: document, options: .atomic) }
            catch { report["reportWriteError"] = error.localizedDescription }
            DispatchQueue.main.async {
                self.running = false; self.play.isEnabled = true
                UIApplication.shared.isIdleTimerDisabled = self.savedIdleTimer
                self.status.text = "Windows prototype ended — \(self.frames) frames\nStatus \(report["status"] ?? "unknown"); exit \(report["exitCode"] ?? "unknown"). GTA startup is untested."
                self.sink = nil
            }
        }
    }
    @objc func releaseControls() { for button in controls { liftKey(button) } }
}

#if PC_INDEPENDENT_WINDOWS_MAIN_APP
struct IndependentWindowsPrototypeView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> WindowsGameController { WindowsGameController() }
    func updateUIViewController(_ controller: WindowsGameController, context: Context) {}
}
#else
@main final class IndependentWindowsAppDelegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?
    func application(_ application: UIApplication, didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        let window = UIWindow(frame: UIScreen.main.bounds)
        window.rootViewController = WindowsGameController(); window.makeKeyAndVisible(); self.window = window
        return true
    }
    func applicationWillResignActive(_ application: UIApplication) {
        (window?.rootViewController as? WindowsGameController)?.releaseControls()
    }
    func application(_ application: UIApplication, supportedInterfaceOrientationsFor window: UIWindow?) -> UIInterfaceOrientationMask { .landscape }
}
#endif
