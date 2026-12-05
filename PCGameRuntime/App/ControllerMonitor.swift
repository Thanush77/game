import Foundation
import GameController
import UIKit
import RuntimeCore

@MainActor
final class ControllerMonitor: ObservableObject {
    @Published private(set) var connected = false
    @Published private(set) var physicalControllerConnected = false
    @Published private(set) var controllerName = "No controller"
    @Published private(set) var state = XInputState()
    private var timer: Timer?
    private var observers: [NSObjectProtocol] = []
    private var selectedController: GCController?
    private var selectedPad: GCExtendedGamepad?
    private var touchState: XInputState?
    private var inputHeld = false
    private var keyboardTouchControls = false
    private var drivingLayout = false
    private var keyboard = GTAKeyboardControls()
    private var lastKeyboardSample: TimeInterval?
#if JSNOW_SHARED_WORLD
    private var worldControllerSink: ((XInputState) -> Void)?
    private var worldKeySink: ((Int32, Bool) -> Void)?
    private var worldResetSink: (() -> Void)?
    private var worldRouteToken: UUID?

    @discardableResult
    func installWorldInput(controller: @escaping (XInputState) -> Void,
                           key: @escaping (Int32, Bool) -> Void, reset: @escaping () -> Void) -> UUID {
        clearGuestState()
        let token = UUID(); worldRouteToken = token
        worldControllerSink = controller; worldKeySink = key; worldResetSink = reset
        sample()
        return token
    }

    func removeWorldInput(token: UUID) {
        guard worldRouteToken == token else { return }
        clearGuestState()
        worldControllerSink = nil; worldKeySink = nil; worldResetSink = nil
        worldRouteToken = nil
    }
#endif

    func sendDirectKey(_ key: Int32, down: Bool) {
#if JSNOW_SHARED_WORLD
        if let sink = worldKeySink { sink(key, down); return }
#endif
#if PC_WINE_PROBE
        if down { winios_request_game_focus() }
        winios_post_key(key, down ? 1 : 0)
#endif
    }

    init() {
        let center = NotificationCenter.default
        for name in [Notification.Name.GCControllerDidConnect, .GCControllerDidDisconnect] {
            observers.append(center.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in
                MainActor.assumeIsolated {
                    // Release the previous device before selecting its replacement.
                    self?.clearGuestState()
                    self?.selectedController = nil
                    self?.selectedPad = nil
                    self?.sample()
                }
            })
        }
        for name in [UIApplication.willResignActiveNotification, UIApplication.didEnterBackgroundNotification] {
            observers.append(center.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in
                MainActor.assumeIsolated {
                    if self?.touchState != nil { self?.touchState = XInputState() }
                    self?.clearGuestState()
                }
            })
        }
        observers.append(center.addObserver(forName: UIApplication.didBecomeActiveNotification,
                                            object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated {
                self?.sample()
            }
        })
        // Common modes keep actual snapshots flowing while a touch gesture is
        // tracking. Every tick rechecks app activity and connected devices.
        let polling = Timer(timeInterval: 1.0 / 60, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.sample() }
        }
        timer = polling
        RunLoop.main.add(polling, forMode: .common)
        sample()
    }

    deinit {
        timer?.invalidate()
        for observer in observers { NotificationCenter.default.removeObserver(observer) }
#if PC_WINE_PROBE
        winios_gamepad_set_state(0, nil)
#endif
    }

    private func clearGuestState() {
        state = XInputState()
#if JSNOW_SHARED_WORLD
        worldResetSink?()
#endif
        inputHeld = false
        sendKeyboardEvents(keyboard.reset())
        lastKeyboardSample = nil
#if PC_WINE_PROBE
        // NULL explicitly removes the host slot; no held buttons or axes can
        // survive a disconnect, background transition or monitor shutdown.
        winios_gamepad_set_state(0, nil)
#endif
    }

    func setTouchState(_ value: XInputState?) {
        touchState = value
        sample()
    }

    func setKeyboardTouchControls(_ enabled: Bool) {
        guard keyboardTouchControls != enabled else { return }
        clearGuestState()
        keyboardTouchControls = enabled
        sample()
    }

    func setDrivingLayout(_ driving: Bool) {
        guard drivingLayout != driving else { return }
        sendKeyboardEvents(keyboard.reset())
        drivingLayout = driving
        sample()
    }

    /// Read the actual shared C slot used by Wine, independently of UI state.
    var guestSnapshot: [String: Any] {
        var snapshot: [String: Any] = [
            "applicationActive": UIApplication.shared.applicationState == .active,
            "applicationState": UIApplication.shared.applicationState.rawValue,
            "transport": keyboardTouchControls && selectedPad == nil ? "keyboard/mouse" : "XInput",
            "keyboardKeysHeld": keyboard.heldKeys.sorted(),
            "keyboardMenuOpen": keyboard.menuOpen
        ]
#if PC_WINE_PROBE
        var guest = winios_gamepad()
        snapshot["connected"] = winios_gamepad_get_state(0, &guest) != 0
        snapshot["packet"] = Int(guest.packet)
        snapshot["buttons"] = Int(guest.buttons)
        snapshot["leftTrigger"] = Int(guest.left_trigger)
        snapshot["rightTrigger"] = Int(guest.right_trigger)
        snapshot["leftAxis"] = [Int(guest.lx), Int(guest.ly)]
        snapshot["rightAxis"] = [Int(guest.rx), Int(guest.ry)]
#endif
        return snapshot
    }

    private func sample() {
        let controllers = GCController.controllers().filter { $0.extendedGamepad != nil }
        // A physical pad takes priority over the app's own touch snapshot.
        let controller = controllers.first
        if controller !== selectedController {
            clearGuestState()
            selectedController = controller
            // Keep the selected live profile instead of replacing it every
            // tick. Selection and publication both stay on the main actor.
            selectedPad = controller?.extendedGamepad
        }
        physicalControllerConnected = selectedPad != nil
        connected = selectedPad != nil || touchState != nil
        controllerName = controller?.vendorName ?? (touchState != nil ? "Touch controls" : "No controller")
        // Read current UIKit state. A cached flag can remain false if a
        // monitor is created after the activation notification was delivered.
        guard UIApplication.shared.applicationState == .active else {
            clearGuestState()
            return
        }
        guard let pad = selectedPad else {
            if let touchState { publish(touchState) }
            else { clearGuestState() }
            return
        }
        var value = XInputState()
        let buttons: [(GCControllerButtonInput?, UInt16)] = [
            (pad.dpad.up, 0x0001), (pad.dpad.down, 0x0002), (pad.dpad.left, 0x0004), (pad.dpad.right, 0x0008),
            (pad.buttonMenu, 0x0010), (pad.buttonOptions, 0x0020),
            (pad.leftThumbstickButton, 0x0040), (pad.rightThumbstickButton, 0x0080),
            (pad.leftShoulder, 0x0100), (pad.rightShoulder, 0x0200),
            (pad.buttonA, 0x1000), (pad.buttonB, 0x2000), (pad.buttonX, 0x4000), (pad.buttonY, 0x8000)]
        for (button, mask) in buttons where button?.isPressed == true { value.buttons |= mask }
        // Windows games use XInput's View/Back for the camera/map action.
        // Keep the Sony touchpad click available in addition to Share/Create.
        if let sony = pad as? GCDualSenseGamepad, sony.touchpadButton.isPressed { value.buttons |= 0x0020 }
        if let sony = pad as? GCDualShockGamepad, sony.touchpadButton.isPressed { value.buttons |= 0x0020 }
        value.leftTrigger = XInputState.trigger(pad.leftTrigger.value); value.rightTrigger = XInputState.trigger(pad.rightTrigger.value)
        value.leftX = XInputState.axis(pad.leftThumbstick.xAxis.value); value.leftY = XInputState.axis(pad.leftThumbstick.yAxis.value)
        value.rightX = XInputState.axis(pad.rightThumbstick.xAxis.value); value.rightY = XInputState.axis(pad.rightThumbstick.yAxis.value)
        publish(value)
    }

    private func publish(_ value: XInputState) {
        if state != value { state = value }
#if JSNOW_SHARED_WORLD
        if let sink = worldControllerSink { sink(value); return }
#endif
#if PC_WINE_PROBE
        let held = value.buttons != 0 || value.leftTrigger != 0 || value.rightTrigger != 0 ||
            value.leftX != 0 || value.leftY != 0 || value.rightX != 0 || value.rightY != 0
        // Touch/physical pads do not generate the mouse click which normally
        // activates a Wine window. Queue that activation on a new input edge.
        if held && !inputHeld { winios_request_game_focus() }
        inputHeld = held
        if keyboardTouchControls && selectedPad == nil {
            sendKeyboardEvents(keyboard.update(value, driving: drivingLayout))
            let now = ProcessInfo.processInfo.systemUptime
            if let previous = lastKeyboardSample { sendKeyboardEvents(keyboard.advance(seconds: now-previous)) }
            lastKeyboardSample = now
            // Keep the host slot present and neutral, avoiding Wine's HID
            // discovery fallback. Touch actions use PC keyboard/mouse events;
            // never send the same action through both transports.
            var neutral = winios_gamepad(); neutral.connected = 1
            winios_gamepad_set_state(0, &neutral)
            return
        }
        sendKeyboardEvents(keyboard.reset()); lastKeyboardSample = nil
        var guest = winios_gamepad()
        guest.connected = 1
        guest.buttons = value.buttons
        guest.left_trigger = value.leftTrigger
        guest.right_trigger = value.rightTrigger
        guest.lx = value.leftX; guest.ly = value.leftY
        guest.rx = value.rightX; guest.ry = value.rightY
        // The linked C transport owns packet numbers and synchronizes guest
        // reads; only real GameController samples are published here.
        winios_gamepad_set_state(0, &guest)
#endif
    }

    private func sendKeyboardEvents(_ events: [PCKeyboardEvent]) {
#if PC_WINE_PROBE
        for event in events {
            switch event {
            case let .key(code, down): winios_post_key(code, down ? 1 : 0)
            case let .mouseButton(flags): winios_pointer(0, 0, flags, 0)
            case let .mouseMotion(x, y): winios_post_relative_motion(x, y)
            }
        }
#endif
    }
}
