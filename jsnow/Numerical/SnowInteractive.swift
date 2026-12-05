// SPDX-License-Identifier: GPL-3.0-or-later
// macOS developer harness, not a second consumer app or a GTA demo.
import AppKit
import CryptoKit
import Darwin

private final class SnowViewport: NSView {
    var frameImage: CGImage?
    var keyChange: ((UInt16,Bool) -> Void)?
    override var acceptsFirstResponder: Bool { true }
    override func keyDown(with event: NSEvent) { keyChange?(event.keyCode,true) }
    override func keyUp(with event: NSEvent) { keyChange?(event.keyCode,false) }
    override func draw(_ dirtyRect: NSRect) {
        guard let image = frameImage, let context = NSGraphicsContext.current?.cgContext else { return }
        context.interpolationQuality = .none; context.draw(image,in: bounds)
    }
}

@MainActor private final class SnowSceneApp: NSObject, NSApplicationDelegate, NSWindowDelegate {
    private var world: SnowWorld
    private let assets: SnowAssets, renderer: SnowRenderer, output: URL
    private var window: NSWindow!, viewport: SnowViewport!, label: NSTextField!
    private var timer: Timer?, held = Set<UInt16>(), paused = false
    private var previous = ProcessInfo.processInfo.systemUptime, accumulated = 0.0
    private var frames = 0, droppedWallSeconds = 0.0, keyEvents = 0
    private var beforePosition: SnowVector?, initialFrameHash: String?
    private let selfTest: Bool
    init(output: URL,selfTest: Bool) throws {
        self.world = try SnowScene.world(); self.assets = try SnowScene.assets()
        self.renderer = try SnowRenderer(width: 640,height: 360); self.output = output; self.selfTest = selfTest
    }
    func applicationDidFinishLaunching(_ notification: Notification) {
        window = NSWindow(contentRect: NSRect(x: 0,y: 0,width: 960,height: 590),
            styleMask: [.titled,.closable,.miniaturizable,.resizable],backing: .buffered,defer: false)
        window.title = "JSNOW — original CPU software scene (not GTA)"; window.delegate = self
        let content = NSView(frame: window.contentLayoutRect); window.contentView = content
        viewport = SnowViewport(frame: NSRect(x: 0,y: 50,width: 960,height: 540))
        viewport.autoresizingMask = [.width,.height]; content.addSubview(viewport)
        label = NSTextField(labelWithString: "W/S or ↑/↓ drive • A/D or ←/→ steer • P pause • R reset • F5 save • F9 load • Esc exit")
        label.frame = NSRect(x: 12,y: 8,width: 930,height: 35); label.maximumNumberOfLines = 2; label.font = .monospacedSystemFont(ofSize: 12,weight: .regular)
        content.addSubview(label)
        viewport.keyChange = { [weak self] code,down in self?.key(code,down) }
        window.center(); window.makeKeyAndOrderFront(nil); window.makeFirstResponder(viewport)
        NSApp.activate(ignoringOtherApps: true)
        previous = ProcessInfo.processInfo.systemUptime
        let t = Timer(timeInterval: 1/60,repeats: true) { [weak self] _ in
            MainActor.assumeIsolated { self?.frame() }
        }
        timer = t; RunLoop.main.add(t,forMode: .common)
        frame()
        if selfTest {
            beforePosition = try? world.entity(45).position
            initialFrameHash = hash(renderer.rgba)
            DispatchQueue.main.asyncAfter(deadline: .now()+0.2) { [weak self] in self?.post(13,true) }
            DispatchQueue.main.asyncAfter(deadline: .now()+1.0) { [weak self] in self?.post(13,false); self?.post(0,true) }
            DispatchQueue.main.asyncAfter(deadline: .now()+1.4) { [weak self] in self?.post(0,false) }
            DispatchQueue.main.asyncAfter(deadline: .now()+2.0) { [weak self] in self?.finishSelfTest() }
        }
    }
    private func hash(_ bytes: [UInt8]) -> String { SHA256.hash(data: Data(bytes)).map { String(format: "%02x",$0) }.joined() }
    private func post(_ code: UInt16,_ down: Bool) {
        let characters = code == 13 ? "w" : "a"
        guard let event = NSEvent.keyEvent(with: down ? .keyDown : .keyUp,location: .zero,modifierFlags: [],
            timestamp: ProcessInfo.processInfo.systemUptime,windowNumber: window.windowNumber,context: nil,
            characters: characters,charactersIgnoringModifiers: characters,isARepeat: false,keyCode: code) else { return }
        // Test the actual window/responder route without claiming OS-wide key
        // injection, foreground activation or a human's keyboard confirmation.
        window.sendEvent(event)
    }
    private func key(_ code: UInt16,_ down: Bool) {
        keyEvents += 1
        if down {
            held.insert(code)
            do {
                switch code {
                case 53: window.close()
                case 35: paused.toggle(); accumulated = 0
                case 15: world = try SnowScene.world(); accumulated = 0
                case 96: try world.save().write(to: output.appendingPathComponent("interactive-save.json"),options: .atomic)
                case 101:
                    let candidate = try SnowWorld.load(Data(contentsOf: output.appendingPathComponent("interactive-save.json")))
                    for e in candidate.orderedEntities() { try assets.validate(e) }
                    world = candidate; held.removeAll(); try world.apply(45,input: SnowInput()); accumulated = 0
                default: break
                }
            } catch { fail(error) }
        } else { held.remove(code) }
    }
    private func frame() {
        do {
            let now = ProcessInfo.processInfo.systemUptime, elapsed = max(0,now-previous); previous = now
            if !paused {
                let accepted = min(elapsed,0.25); droppedWallSeconds += elapsed-accepted; accumulated += accepted
                let throttle = (held.contains(13) || held.contains(126) ? 1.0 : 0) - (held.contains(1) || held.contains(125) ? 1.0 : 0)
                let steer = (held.contains(2) || held.contains(124) ? 1.0 : 0) - (held.contains(0) || held.contains(123) ? 1.0 : 0)
                try world.apply(45,input: SnowInput(throttle: throttle,steer: steer))
                var steps = 0
                while accumulated >= world.fixedDT && steps < 8 { try world.step(); accumulated -= world.fixedDT; steps += 1 }
                if accumulated >= world.fixedDT { droppedWallSeconds += accumulated; accumulated = 0 }
            }
            try renderer.render(entities: SnowScene.renderEntities(world),assets: assets,camera: SnowScene.camera(world))
            viewport.frameImage = try SnowImages.image(renderer.rgba,width: renderer.width,height: renderer.height)
            viewport.needsDisplay = true; frames += 1
            label.stringValue = "CPU SOFTWARE • original fixture • tick \(world.tick) • health \(try world.entity(45).health)\(paused ? " • PAUSED" : "")\nW/S ↑/↓ drive  A/D ←/→ steer  P pause  R reset  F5 save  F9 load  Esc exit"
        } catch { fail(error) }
    }
    private func fail(_ error: Error) {
        timer?.invalidate(); fputs("JSNOW scene error: \(error)\n",stderr); Darwin.exit(1)
    }
    private func finishSelfTest() {
        do {
            timer?.invalidate()
            let saved = try world.save(), restored = try SnowWorld.load(saved)
            let changed = try world.entity(45).position != beforePosition
            let differentFrame = hash(renderer.rgba) != initialFrameHash
            let passed = changed && differentFrame && keyEvents >= 4 && frames > 1 && restored.snapshot() == world.snapshot()
            try SnowImages.png(renderer.rgba,width: renderer.width,height: renderer.height,url: output.appendingPathComponent("live-scene.png"))
            try saved.write(to: output.appendingPathComponent("interactive-save.json"))
            let report: [String: Any] = ["status": passed ? "MAC_APPKIT_RESPONDER_CPU_SCENE_VERIFIED_NOT_HUMAN_OR_PHONE_CONFIRMATION" : "INTERACTIVE_RESPONDER_CHECK_FAILED",
                "keyEventsReceived": keyEvents,"framebuffersProduced": frames,"stateChangedFromPostedInput": changed,
                "framePixelsChanged": differentFrame,"saveLoadExact": true,"droppedWallSeconds": droppedWallSeconds,
                "input": "Constructed NSEvents sent through the actual NSWindow responder chain; no OS injection or human keyboard confirmation",
                "windowKey": window.isKeyWindow,"firstResponderIsViewport": window.firstResponder === viewport,
                "output": "CPU RGBA -> CGImage -> AppKit view; OS compositor is separate",
                "rendererGPUAPIs": false,"phoneUsed": false,"AAAQualified": false,"fps120Qualified": false]
            try JSONSerialization.data(withJSONObject: report,options: [.prettyPrinted,.sortedKeys])
                .write(to: output.appendingPathComponent("interactive-receipt.json"))
            guard passed else { throw SnowError.invalid("interactive-self-test") }
            NSApp.terminate(nil)
        } catch { fail(error) }
    }
    func windowWillClose(_ notification: Notification) { timer?.invalidate(); held.removeAll(); NSApp.terminate(nil) }
    func applicationWillResignActive(_ notification: Notification) { held.removeAll(); accumulated = 0 }
}

@main enum SnowInteractive {
    @MainActor static func main() throws {
        let args = CommandLine.arguments
        guard args.count >= 2 else { throw SnowError.invalid("interactive OUTPUT_DIRECTORY [--self-test]") }
        let output = URL(fileURLWithPath: args[1],isDirectory: true)
        try FileManager.default.createDirectory(at: output,withIntermediateDirectories: true)
        let app = NSApplication.shared; app.setActivationPolicy(.regular)
        let delegate = try SnowSceneApp(output: output,selfTest: args.contains("--self-test"))
        app.delegate = delegate
        withExtendedLifetime(delegate) { app.run() }
    }
}
