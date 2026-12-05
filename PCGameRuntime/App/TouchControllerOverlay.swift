import UIKit
import Combine
import RuntimeCore

/// Controls share the game's rotating root view and pass empty-space touches
/// through to it. No secondary window takes keyboard focus from Wine.
@MainActor
final class TouchControllerOverlay {
    var onReturnToLibrary: (() -> Void)?
    private let monitor: ControllerMonitor
    private weak var host: UIView?
    private var root: TouchControllerView?
    private var timer: Timer?
    private var gamepadReady = false
    private var lastTelemetry: Data?
    private var controllerSubscription: AnyCancellable?
    private var observers: [NSObjectProtocol] = []

    init(monitor: ControllerMonitor) { self.monitor = monitor }

    func start() -> Bool {
        guard root == nil else { return true }
        guard let scene = UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene })
            .first(where: { $0.activationState == .foregroundActive || $0.activationState == .foregroundInactive }),
              let window = scene.windows.first(where: { $0.isKeyWindow }) ?? scene.windows.first,
              let host = window.rootViewController?.view else { return false }
        let controls = TouchControllerView()
        monitor.setKeyboardTouchControls(true)
        controls.onDrivingChanged = { [weak self] driving in self?.monitor.setDrivingLayout(driving) }
        controls.onReturnToLibrary = { [weak self] in self?.onReturnToLibrary?() }
        controls.onState = { [weak self] value in
            guard let self else { return }
            self.monitor.setTouchState(self.gamepadReady ? value : nil)
        }
        controls.onKey = { [weak self] key, pressed in
            self?.monitor.sendDirectKey(Int32(key), down: pressed)
        }
        self.host = host
        controls.frame = host.bounds
        controls.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        host.addSubview(controls)
        root = controls
        // Publish a connected, neutral controller before Wine/game startup.
        // Games can enumerate XInput before their first frame is presented.
        gamepadReady = true
        controls.publish()
        controllerSubscription = monitor.$physicalControllerConnected.removeDuplicates().sink { [weak controls] physical in
            controls?.setPhysicalControllerConnected(physical)
        }
        let center = NotificationCenter.default
        observers.append(center.addObserver(forName: UIApplication.willResignActiveNotification, object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated { self?.root?.reset() }
        })
        observers.append(center.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated { self?.refresh() }
        })
        // UIKit's common-mode timer is independent of Swift's Wine launch
        // task and keeps the overlay above a compositor created later.
        let polling = Timer(timeInterval: 0.25, repeats: true) { [weak self] _ in
            MainActor.assumeIsolated { self?.refresh() }
        }
        timer = polling
        RunLoop.main.add(polling, forMode: .common)
        refresh()
        return true
    }

    private func refresh() {
        guard let host, let root else { return }
        if root.frame != host.bounds { root.frame = host.bounds }
        if host.subviews.last !== root { host.bringSubviewToFront(root) }
        root.layoutIfNeeded()
        var snapshot = root.snapshot
        snapshot["inputReady"] = gamepadReady
        snapshot["guestController"] = monitor.guestSnapshot
        snapshot["orientation"] = host.window?.windowScene?.interfaceOrientation.rawValue ?? 0
        snapshot["attached"] = root.window != nil
        snapshot["topmost"] = host.subviews.last === root
        guard let data = try? JSONSerialization.data(withJSONObject: snapshot, options: [.sortedKeys]),
              data != lastTelemetry else { return }
        lastTelemetry = data
        let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        try? data.write(to: documents.appendingPathComponent("touch-controls.json"), options: .atomic)
    }

    func stop() {
        root?.reset()
        timer?.invalidate(); timer = nil
        monitor.setTouchState(nil)
        monitor.setKeyboardTouchControls(false)
        controllerSubscription?.cancel()
        controllerSubscription = nil
        for observer in observers { NotificationCenter.default.removeObserver(observer) }
        observers.removeAll()
        root?.removeFromSuperview()
        host = nil
        root = nil
    }
}

private final class PadButton: UIButton {
    var onHeld: ((Bool) -> Void)?
    private var touchHeld = false
    init(_ title: String, color: UIColor = .white, accessibility: String? = nil) {
        super.init(frame: .zero)
        setTitle(title, for: .normal)
        setTitleColor(color, for: .normal)
        titleLabel?.font = .systemFont(ofSize: title.count == 1 ? 27 : 12, weight: .semibold)
        accessibilityLabel = accessibility ?? title
        layer.borderWidth = 1.5
        layer.borderColor = UIColor.white.withAlphaComponent(0.55).cgColor
        backgroundColor = UIColor.black.withAlphaComponent(0.52)
        // Keep buttons legible over bright gameplay.
        layer.shadowColor = UIColor.black.cgColor
        layer.shadowOpacity = 0.5
        layer.shadowRadius = 4
        layer.shadowOffset = CGSize(width: 0, height: 1)
        isExclusiveTouch = false
        addTarget(self, action: #selector(press), for: [.touchDown, .touchDragEnter])
        addTarget(self, action: #selector(releaseHeldInput), for: [.touchUpInside, .touchUpOutside, .touchCancel, .touchDragExit])
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    override func layoutSubviews() {
        super.layoutSubviews()
        layer.cornerRadius = min(bounds.width, bounds.height) / 2
    }
    @objc private func press() { setHeld(true) }
    // NSObject uses `release` for memory management. An exported action must
    // never replace that selector while UIKit creates/retains this button.
    @objc func releaseHeldInput() { setHeld(false) }
    func setCaption(_ symbol: String, _ action: String) {
        setTitle(action.isEmpty ? symbol : symbol + "\n" + action, for: .normal)
        titleLabel?.numberOfLines = 2
        titleLabel?.textAlignment = .center
        titleLabel?.font = .systemFont(ofSize: action.isEmpty && symbol.count == 1 ? 27 : 13, weight: .semibold)
        accessibilityLabel = action.isEmpty ? symbol : action + ", " + symbol
    }
    private func setHeld(_ value: Bool) {
        guard value != touchHeld else { return }
        touchHeld = value
        backgroundColor = (value ? UIColor.white : UIColor.black).withAlphaComponent(value ? 0.35 : 0.40)
        accessibilityValue = value ? "Pressed" : "Released"
        onHeld?(value)
    }
}

private final class PadStick: UIView {
    var onAxis: ((Float, Float) -> Void)?
    private var trackedTouch: UITouch?
    private let knob = UIView()
    private let label = UILabel()
    private var offset = CGPoint.zero
    init(_ name: String) {
        super.init(frame: .zero)
        backgroundColor = UIColor.black.withAlphaComponent(0.34)
        layer.borderWidth = 1.5
        layer.borderColor = UIColor.white.withAlphaComponent(0.42).cgColor
        knob.backgroundColor = UIColor.white.withAlphaComponent(0.42)
        knob.isUserInteractionEnabled = false
        label.text = name
        label.font = .systemFont(ofSize: 13, weight: .semibold)
        label.textColor = .white.withAlphaComponent(0.8)
        label.textAlignment = .center
        knob.addSubview(label)
        addSubview(knob)
        isMultipleTouchEnabled = true
        isAccessibilityElement = true
        accessibilityLabel = name == "L" ? "Move joystick" : "Camera joystick"
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    override func layoutSubviews() {
        super.layoutSubviews()
        layer.cornerRadius = min(bounds.width, bounds.height) / 2
        let size = min(bounds.width, bounds.height) * 0.48
        knob.frame = CGRect(x: bounds.midX + offset.x - size / 2,
                            y: bounds.midY + offset.y - size / 2, width: size, height: size)
        knob.layer.cornerRadius = size / 2
        label.frame = knob.bounds
    }
    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard trackedTouch == nil, let touch = touches.first else { return }
        trackedTouch = touch
        update(touch)
    }
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard let touch = trackedTouch, touches.contains(touch) else { return }
        update(touch)
    }
    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) {
        if let touch = trackedTouch, touches.contains(touch) { reset() }
    }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) { reset() }
    private func update(_ touch: UITouch) {
        let point = touch.location(in: self)
        let radius = max(1, min(bounds.width, bounds.height) * 0.28)
        let x = (point.x - bounds.midX) / radius, y = (point.y - bounds.midY) / radius
        let magnitude = max(1, sqrt(x * x + y * y))
        offset = CGPoint(x: x / magnitude * radius, y: y / magnitude * radius)
        setNeedsLayout()
        onAxis?(Float(x / magnitude), Float(-y / magnitude))
    }
    func reset() {
        trackedTouch = nil
        offset = .zero
        setNeedsLayout()
        onAxis?(0, 0)
    }
    func setCaption(_ text: String) {
        label.text = text
        label.font = .systemFont(ofSize: 10, weight: .semibold)
        accessibilityLabel = text
    }
}

private final class TouchControllerView: UIView {
    var onReturnToLibrary: (() -> Void)?
    var onState: ((XInputState?) -> Void)?
    var onKey: ((Int, Bool) -> Void)?
    var onDrivingChanged: ((Bool) -> Void)?
    private let pad = UIView()
    private let toolbar = UIStackView()
    private let keyboard = UIStackView()
    private let left = PadStick("L"), right = PadStick("R")
    private var buttons: [String: PadButton] = [:]
    private var keyButtons: [PadButton] = []
    private var state = XInputState()
    private var physical = false
    private var showPad = true
    private var showKeys = false
    private let padToggle = UIButton(type: .system)
    private let displayToggle = UIButton(type: .system)
    private let modeToggle = UIButton(type: .system)
    private var driving = false
    private var fullscreen = true

    override init(frame: CGRect) {
        super.init(frame: frame)
        backgroundColor = .clear
        isMultipleTouchEnabled = true
        pad.backgroundColor = .clear
        addSubview(pad)
        pad.addSubview(left); pad.addSubview(right)
        left.onAxis = { [weak self] x, y in
            guard let self else { return }
            (self.state.leftX, self.state.leftY) = XInputState.stick(x: x, y: y)
            self.publish()
        }
        right.onAxis = { [weak self] x, y in
            guard let self else { return }
            (self.state.rightX, self.state.rightY) = XInputState.stick(x: x, y: y)
            self.publish()
        }
        let mappings: [(String, UInt16, UIColor, String)] = [
            ("×", 0x1000, .systemBlue, "Cross, confirm or run"),
            ("○", 0x2000, .systemRed, "Circle, back or reload"),
            ("□", 0x4000, .systemPink, "Square, jump"),
            ("△", 0x8000, .systemMint, "Triangle, enter or exit vehicle"),
            ("↑", 0x0001, .white, "D-pad up"), ("↓", 0x0002, .white, "D-pad down"),
            ("←", 0x0004, .white, "D-pad left"), ("→", 0x0008, .white, "D-pad right"),
            ("L1", 0x0100, .white, "L1, weapon wheel"), ("R1", 0x0200, .white, "R1, cover or handbrake"),
            ("L3", 0x0040, .white, "Left stick click"), ("R3", 0x0080, .white, "Right stick click")]
        for (title, mask, color, label) in mappings {
            let button = PadButton(title, color: color, accessibility: label)
            button.onHeld = { [weak self] pressed in
                guard let self else { return }
                if pressed { self.state.buttons |= mask } else { self.state.buttons &= ~mask }
                self.publish()
            }
            buttons[title] = button
            pad.addSubview(button)
        }
        for (title, isLeft) in [("L2", true), ("R2", false)] {
            let button = PadButton(title, accessibility: isLeft ? "L2, aim or brake" : "R2, fire or accelerate")
            button.onHeld = { [weak self] pressed in
                guard let self else { return }
                if isLeft { self.state.leftTrigger = pressed ? 255 : 0 }
                else { self.state.rightTrigger = pressed ? 255 : 0 }
                self.publish()
            }
            buttons[title] = button
            pad.addSubview(button)
        }
        toolbar.axis = .horizontal; toolbar.spacing = 8
        toolbar.distribution = .fillEqually
        for (title, mask) in [("VIEW", UInt16(0x0020)), ("OPTIONS", UInt16(0x0010))] {
            let button = PadButton(title, accessibility: title == "VIEW" ? "View, change camera" : "Pause game; use GTA's Settings menu to change graphics")
            if title == "OPTIONS" { button.setCaption("PAUSE", "SETTINGS") }
            button.onHeld = { [weak self] pressed in
                guard let self else { return }
                if pressed { self.state.buttons |= mask } else { self.state.buttons &= ~mask }
                self.publish()
            }
            buttons[title] = button
            toolbar.addArrangedSubview(button)
        }
        for (button, title, action) in [(padToggle, "PAD", #selector(togglePad)),
                                         (modeToggle, "WALK", #selector(toggleMode)),
                                         (UIButton(type: .system), "KEYS", #selector(toggleKeys)),
                                         (displayToggle, "DESK", #selector(toggleDisplay)),
                                         (UIButton(type: .system), "LIBRARY", #selector(returnToLibrary))] {
            button.setTitle(title, for: .normal)
            button.titleLabel?.font = .systemFont(ofSize: 12, weight: .semibold)
            button.titleLabel?.adjustsFontSizeToFitWidth = true
            button.titleLabel?.minimumScaleFactor = 0.8
            if title == "LIBRARY" {
                button.accessibilityLabel = "Return to app library; tap Resume there to return to the game"
            }
            button.tintColor = .white
            button.backgroundColor = UIColor.black.withAlphaComponent(0.45)
            button.layer.cornerRadius = 17
            button.addTarget(self, action: action, for: .touchUpInside)
            toolbar.addArrangedSubview(button)
        }
        addSubview(toolbar)
        keyboard.axis = .horizontal; keyboard.spacing = 8
        keyboard.distribution = .fillEqually
        for (title, code) in [("Enter", 0x0d), ("Esc", 0x1b), ("Tab", 0x09), ("Space", 0x20)] {
            let button = PadButton(title, accessibility: "Windows " + title)
            button.onHeld = { [weak self] pressed in self?.onKey?(code, pressed) }
            keyButtons.append(button)
            keyboard.addArrangedSubview(button)
        }
        keyboard.isHidden = true
        addSubview(keyboard)
        updateCaptions()
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        let hit = super.hitTest(point, with: event)
        return hit === self || hit === pad ? nil : hit
    }
    override func layoutSubviews() {
        super.layoutSubviews()
        pad.frame = bounds
        let safe = bounds.inset(by: safeAreaInsets).insetBy(dx: 12, dy: 8)
        let scale = min(1, safe.height / 340, safe.width / 780)
        let diameter = (driving ? 150.0 : 128.0) * scale
        let bottom = safe.maxY - 34 * scale
        let l = CGPoint(x: safe.minX + 64 * scale, y: bottom - 55 * scale)
        let r = CGPoint(x: safe.maxX - (driving ? 300 : 216) * scale, y: bottom - 55 * scale)
        left.frame = CGRect(x: l.x - diameter / 2, y: l.y - diameter / 2, width: diameter, height: diameter)
        right.frame = CGRect(x: r.x - diameter / 2, y: r.y - diameter / 2, width: diameter, height: diameter)
        func place(_ name: String, x: CGFloat, y: CGFloat, width: CGFloat = 48, height: CGFloat = 48) {
            buttons[name]?.frame = CGRect(x: x - width * scale / 2, y: y - height * scale / 2,
                                         width: width * scale, height: height * scale)
        }
        let face = CGPoint(x: safe.maxX - 74 * scale, y: bottom - 72 * scale)
        place("△", x: face.x, y: face.y - 55 * scale, width: 56, height: 56)
        place("×", x: face.x, y: face.y + 55 * scale, width: 56, height: 56)
        place("□", x: face.x - 55 * scale, y: face.y, width: 56, height: 56)
        place("○", x: face.x + 55 * scale, y: face.y, width: 56, height: 56)
        let dpad = CGPoint(x: safe.minX + 216 * scale, y: bottom - 64 * scale)
        place("↑", x: dpad.x, y: dpad.y - 44 * scale, width: 44, height: 44)
        place("↓", x: dpad.x, y: dpad.y + 44 * scale, width: 44, height: 44)
        place("←", x: dpad.x - 44 * scale, y: dpad.y, width: 44, height: 44)
        place("→", x: dpad.x + 44 * scale, y: dpad.y, width: 44, height: 44)
        place("L3", x: l.x, y: bottom + 19 * scale, width: 64, height: 34)
        place("R3", x: r.x, y: bottom + 19 * scale, width: 64, height: 34)
        for (name, x) in [("L2", safe.minX + 36 * scale), ("L1", safe.minX + 120 * scale),
                          ("R1", safe.maxX - 120 * scale), ("R2", safe.maxX - 36 * scale)] {
            place(name, x: x, y: safe.minY + 26 * scale, width: 74, height: 50)
        }
        if driving {
            // Pedals are large, separate targets. Steering and camera remain
            // available while accelerating, braking or holding the handbrake.
            let pedalY = bottom - 47 * scale
            place("L2", x: safe.maxX - 143 * scale, y: pedalY, width: 78, height: 112)
            place("R2", x: safe.maxX - 49 * scale, y: pedalY, width: 78, height: 112)
            place("R1", x: safe.maxX - 98 * scale, y: pedalY - 99 * scale, width: 128, height: 54)
            place("△", x: safe.maxX - 215 * scale, y: safe.minY + 83 * scale, width: 78, height: 54)
            place("L1", x: safe.minX + 115 * scale, y: safe.minY + 24 * scale, width: 78, height: 44)
            place("□", x: safe.minX + 32 * scale, y: safe.minY + 80 * scale, width: 64, height: 44)
            place("○", x: safe.maxX - 32 * scale, y: safe.minY + 24 * scale, width: 64, height: 44)
            place("×", x: safe.minX + 32 * scale, y: safe.minY + 24 * scale, width: 64, height: 44)
        }
        let barWidth = min(444, safe.width - 330 * scale)
        toolbar.frame = CGRect(x: safe.midX - barWidth / 2, y: safe.minY, width: barWidth, height: 36)
        keyboard.frame = CGRect(x: safe.midX - barWidth / 2, y: toolbar.frame.maxY + 8, width: barWidth, height: 36)
    }
    func setPhysicalControllerConnected(_ connected: Bool) {
        guard connected != physical else { return }
        reset()
        physical = connected
        pad.isHidden = physical || !showPad
        buttons["VIEW"]?.isEnabled = !physical
        buttons["OPTIONS"]?.isEnabled = !physical
        padToggle.isEnabled = !physical
        padToggle.setTitle(physical ? "PAIRED" : "PAD", for: .normal)
        publish()
    }
    @objc private func togglePad() {
        reset()
        showPad.toggle()
        pad.isHidden = physical || !showPad
        padToggle.setTitle(showPad ? "PAD" : "SHOW", for: .normal)
        publish()
    }
    @objc private func returnToLibrary() {
        reset()
        onReturnToLibrary?()
    }
    @objc private func toggleKeys() {
        keyButtons.forEach { $0.releaseHeldInput() }
        showKeys.toggle()
        keyboard.isHidden = !showKeys
    }
    @objc private func toggleMode() {
        // A held accelerator or stick must never carry into another layout.
        reset()
        driving.toggle()
        onDrivingChanged?(driving)
        updateCaptions()
        setNeedsLayout()
    }
    private func updateCaptions() {
        modeToggle.setTitle(driving ? "DRIVE" : "WALK", for: .normal)
        modeToggle.accessibilityLabel = driving ? "Driving layout; switch to walking" : "Walking layout; switch to driving"
        left.setCaption(driving ? "STEER" : "MOVE")
        right.setCaption("LOOK")
        let captions = driving
            ? ["L2": "BRAKE", "R2": "GAS", "R1": "HANDBRAKE", "L1": "AIM", "△": "EXIT", "□": "WEAPON", "×": "PHONE", "○": "CAMERA", "L3": "HORN", "R3": "LOOK BACK"]
            : ["L2": "AIM", "R2": "FIRE", "R1": "COVER", "L1": "WEAPONS", "△": "ENTER", "□": "JUMP", "×": "RUN", "○": "RELOAD", "L3": "CROUCH", "R3": "LOOK BACK"]
        for (name, caption) in captions { buttons[name]?.setCaption(name, caption) }
    }
    @objc private func toggleDisplay() {
        fullscreen.toggle()
#if PC_WINE_PROBE
        winios_set_game_fullscreen(fullscreen ? 1 : 0)
#endif
        displayToggle.setTitle(fullscreen ? "DESK" : "FULL", for: .normal)
        displayToggle.accessibilityLabel = fullscreen ? "Show Windows desktop" : "Show game fullscreen"
    }
    func publish() { onState?(!physical ? state : nil) }
    var snapshot: [String: Any] {
        func rect(_ frame: CGRect) -> [Double] {
            [Double(frame.origin.x), Double(frame.origin.y), Double(frame.width), Double(frame.height)]
        }
        return ["profile": driving ? "DRIVE" : "WALK", "frame": rect(frame), "physicalController": physical,
                "padVisible": !pad.isHidden, "leftStick": rect(left.frame), "rightStick": rect(right.frame),
                "buttons": buttons.mapValues { rect($0.frame) }, "toolbar": rect(toolbar.frame),
                "buttonsHeld": Int(state.buttons), "leftTrigger": Int(state.leftTrigger), "rightTrigger": Int(state.rightTrigger),
                "leftAxis": [Int(state.leftX), Int(state.leftY)], "rightAxis": [Int(state.rightX), Int(state.rightY)]]
    }
    func reset() {
        buttons.values.forEach { $0.releaseHeldInput() }
        keyButtons.forEach { $0.releaseHeldInput() }
        left.reset(); right.reset()
        state = XInputState()
        publish()
    }
}
