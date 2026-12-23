// SPDX-License-Identifier: GPL-3.0-or-later
import UIKit
import Metal
import QuartzCore
import AVFoundation
import GameController
import CryptoKit
import Darwin

enum PlayerFailure: Error { case message(String) }

/// The same native player can use a verified private Telegram working set.
/// No executable code is loaded from that directory. The caller keeps this
/// controller alive between library visits because the upstream host is a
/// process-wide singleton and deliberately refuses a second initialization.
struct Phase0PlayerConfiguration {
    let contentDirectory: URL, saveDirectory: URL, packageSHA256: String
    let automaticExercise: Bool
    let onExit: (URL) -> Void
    init(contentDirectory: URL,saveDirectory: URL,packageSHA256: String,automaticExercise: Bool = false,onExit: @escaping (URL) -> Void) {
        self.contentDirectory = contentDirectory; self.saveDirectory = saveDirectory
        self.packageSHA256 = packageSHA256; self.automaticExercise = automaticExercise; self.onExit = onExit
    }
}

final class Phase0MetalView: UIView {
    override class var layerClass: AnyClass { CAMetalLayer.self }
    var metal: CAMetalLayer { layer as! CAMetalLayer }
    override func layoutSubviews() {
        super.layoutSubviews()
        metal.contentsScale = window?.screen.scale ?? UIScreen.main.scale
        metal.drawableSize = CGSize(width: bounds.width * metal.contentsScale,
                                    height: bounds.height * metal.contentsScale)
    }
}

final class Phase0TouchView: UIView {
    struct Input { var buttons: UInt16 = 0; var mx: Int16 = 0; var my: Int16 = 0; var lx: Int16 = 0; var ly: Int16 = 0 }
    private var roles: [ObjectIdentifier: String] = [:]
    private var points: [String: CGPoint] = [:]
    private var origins: [String: CGPoint] = [:]
    private let move = CAShapeLayer(), look = CAShapeLayer(), fire = CAShapeLayer(), jump = CAShapeLayer()
    var enabled = false { didSet { if !enabled { reset() }; isHidden = !enabled } }
    var value = Input()
    override init(frame: CGRect) {
        super.init(frame: frame); isMultipleTouchEnabled = true; backgroundColor = .clear
        for layer in [move,look,fire,jump] {
            layer.fillColor = UIColor.white.withAlphaComponent(0.10).cgColor
            layer.strokeColor = UIColor.white.withAlphaComponent(0.45).cgColor
            self.layer.addSublayer(layer)
        }
        for (text, target) in [("FIRE",fire),("JUMP",jump)] {
            let label = CATextLayer(); label.string = text; label.alignmentMode = .center
            label.fontSize = 13; label.foregroundColor = UIColor.white.cgColor
            label.contentsScale = UIScreen.main.scale; target.addSublayer(label)
        }
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    private var fireRect: CGRect { CGRect(x: bounds.width-100, y: bounds.height-135, width: 70, height: 70) }
    private var jumpRect: CGRect { CGRect(x: bounds.width-185, y: bounds.height-85, width: 62, height: 62) }
    override func layoutSubviews() {
        super.layoutSubviews(); CATransaction.begin(); CATransaction.setDisableActions(true)
        move.path = UIBezierPath(ovalIn: CGRect(x: 52,y: bounds.height-150,width: 115,height: 115)).cgPath
        look.path = UIBezierPath(ovalIn: CGRect(x: bounds.width-330,y: bounds.height-150,width: 115,height: 115)).cgPath
        for (target, rect) in [(fire,fireRect),(jump,jumpRect)] {
            target.path = UIBezierPath(ovalIn: rect).cgPath
            target.sublayers?.first?.frame = CGRect(x: rect.minX,y: rect.midY-8,width: rect.width,height: 20)
        }
        CATransaction.commit()
    }
    func reset() { roles.removeAll(); points.removeAll(); origins.removeAll(); value = Input() }
    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard enabled else { return }
        for touch in touches {
            let point = touch.location(in: self)
            let role = fireRect.insetBy(dx: -12,dy: -12).contains(point) ? "fire" :
                jumpRect.insetBy(dx: -12,dy: -12).contains(point) ? "jump" : point.x < bounds.midX ? "move" : "look"
            guard origins[role] == nil else { continue }
            roles[ObjectIdentifier(touch)] = role; origins[role] = point; points[role] = point
        }
        update()
    }
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches { if let role = roles[ObjectIdentifier(touch)] { points[role] = touch.location(in: self) } }
        update()
    }
    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) { end(touches) }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) { end(touches) }
    private func end(_ touches: Set<UITouch>) {
        for touch in touches { if let role = roles.removeValue(forKey: ObjectIdentifier(touch)) { origins[role] = nil; points[role] = nil } }
        update()
    }
    private func update() {
        func axis(_ role: String, _ horizontal: Bool) -> Int16 {
            guard let a = origins[role], let b = points[role] else { return 0 }
            let delta = horizontal ? b.x-a.x : b.y-a.y
            return Int16(max(-1,min(1,delta/55))*28000)
        }
        value = Input(buttons: (origins["fire"] != nil ? 1<<13 : 0) | (origins["jump"] != nil ? 1<<12 : 0),
                      mx: axis("move",true),my: axis("move",false),lx: axis("look",true),ly: axis("look",false))
    }
}

final class Phase0Audio {
    let engine = AVAudioEngine()
    let ring: OpaquePointer
    private let source: AVAudioSourceNode
    init(rate: Double) throws {
        guard let ring = jn_phase0_audio_create(), let format = AVAudioFormat(commonFormat: .pcmFormatFloat32,
              sampleRate: rate, channels: 2, interleaved: false) else { throw PlayerFailure.message("Audio setup failed") }
        self.ring = ring
        source = AVAudioSourceNode(format: format) { _, _, count, list in
            let buffers = UnsafeMutableAudioBufferListPointer(list)
            guard buffers.count == 2, let a = buffers[0].mData, let b = buffers[1].mData else { return -50 }
            jn_phase0_audio_render(ring,a.assumingMemoryBound(to: Float.self),b.assumingMemoryBound(to: Float.self),Int(count))
            return 0
        }
        engine.attach(source); engine.connect(source,to: engine.mainMixerNode,format: format)
        engine.prepare()
    }
    func start() throws {
        let session = AVAudioSession.sharedInstance()
        try session.setCategory(.playback,mode: .default)
        try session.setPreferredIOBufferDuration(0.005)
        try session.setActive(true)
        jn_phase0_audio_pause(ring,0)
        try engine.start()
    }
    func pause() {
        jn_phase0_audio_pause(ring,1); engine.pause()
        try? AVAudioSession.sharedInstance().setActive(false,options: .notifyOthersOnDeactivation)
    }
}

final class Phase0Report {
    let directory: URL
    var presented: [[String:Any]] = [], gpu: [[String:Any]] = [], samples: [[String:Any]] = []
    var note: [String:Any] = [:]
    let runID: String
    var presentedTotal = 0, callbacksTotal = 0, truncated = false
    private let writer = DispatchQueue(label: "hallow.phase0.report",qos: .utility)
    private var flushedPresented = 0, flushedGPU = 0, flushedSamples = 0
    init() throws {
        let arguments = ProcessInfo.processInfo.arguments
        let at = arguments.firstIndex(of: "--run-id")
        let requested = at.flatMap { $0+1 < arguments.count ? arguments[$0+1] : nil } ?? UUID().uuidString
        let allowed = CharacterSet(charactersIn: "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")
        guard requested.count <= 100, !requested.isEmpty, requested.unicodeScalars.allSatisfy({ allowed.contains($0) }),
              requested != ".", requested != ".." else { throw PlayerFailure.message("Invalid run identifier") }
        runID = requested
        directory = FileManager.default.urls(for: .documentDirectory,in: .userDomainMask)[0]
            .appendingPathComponent("JSNOWPhase0",isDirectory: true).appendingPathComponent(runID,isDirectory: true)
        guard !FileManager.default.fileExists(atPath: directory.path) else { throw PlayerFailure.message("A fresh run identifier is required") }
        try FileManager.default.createDirectory(at: directory,withIntermediateDirectories: true)
        note = ["runID":runID,"buildID":Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") ?? "",
                "title":"LibreQuake v0.09-beta full","contentSource":"verified bundled free title; not live Telegram",
                "execution":"offline-baked native gameplay and CPU software renderer inside HALLOW Test on iPhone",
                "phase0Complete":false,"aaaGameplayQualified":false,"fps120Qualified":false,
                "tenPercentQualified":false,"fiveHourHeatQualified":false,"frameGeneration":false,
                "initialMaximumRefreshRate":UIScreen.main.maximumFramesPerSecond]
    }
    func write(_ name: String, _ value: Any) {
        let url = directory.appendingPathComponent(name)
        writer.async { Self.writeNow(url,value) }
    }
    private static func writeNow(_ url: URL,_ value: Any) {
        do { try JSONSerialization.data(withJSONObject: value,options: [.prettyPrinted,.sortedKeys]).write(to: url,options: .atomic) }
        catch { NSLog("Phase0 report write failed: %@",String(describing: error)) }
    }
    private static func append(_ rows: [[String:Any]],to url: URL) {
        guard !rows.isEmpty else { return }
        do {
            var bytes = Data()
            for row in rows { bytes.append(try JSONSerialization.data(withJSONObject: row,options: [.sortedKeys])); bytes.append(10) }
            if !FileManager.default.fileExists(atPath: url.path) { FileManager.default.createFile(atPath: url.path,contents: nil) }
            let file = try FileHandle(forWritingTo: url); defer { try? file.close() }
            try file.seekToEnd(); try file.write(contentsOf: bytes)
        } catch { NSLog("Phase0 incremental log failed: %@",String(describing: error)) }
    }
    func flush() {
        note["presentedCallbacks"] = callbacksTotal; note["positivePresentations"] = presentedTotal
        note["frameLogTruncated"] = truncated
        let p = Array(presented.dropFirst(flushedPresented)), g = Array(gpu.dropFirst(flushedGPU)), s = Array(samples.dropFirst(flushedSamples))
        flushedPresented = presented.count; flushedGPU = gpu.count; flushedSamples = samples.count
        let note = self.note, directory = self.directory, id = runID
        writer.async {
            Self.append(p,to: directory.appendingPathComponent("presentations.jsonl"))
            Self.append(g,to: directory.appendingPathComponent("gpu.jsonl"))
            Self.append(s,to: directory.appendingPathComponent("samples.jsonl"))
            Self.writeNow(directory.appendingPathComponent("session.json"),note)
            Self.writeNow(directory.deletingLastPathComponent().appendingPathComponent("latest.json"),["runID":id,"buildID":note["buildID"] ?? "","directory":id])
        }
    }
    func onPresented(_ row: [String:Any]) {
        callbacksTotal += 1
        if let time = row["presentedTime"] as? Double, time > 0 { presentedTotal += 1 }
        if presented.count < 14400 { presented.append(row) } else { truncated = true }
    }
}

final class Phase0PlayerController: UIViewController, CAMetalDisplayLinkDelegate {
    private let configuration: Phase0PlayerConfiguration?
    private let surface = Phase0MetalView(), touches = Phase0TouchView(), status = UILabel(), menu = UIStackView(), library = UILabel()
    private var device: MTLDevice!, queue: MTLCommandQueue!, pipeline: MTLRenderPipelineState!
    private var textures: [MTLTexture] = [], textureIndex = 0
    private let slots = DispatchSemaphore(value: 3)
    private var link: CAMetalDisplayLink?, audio: Phase0Audio?, report: Phase0Report?
    private var opened = false, playing = false, exited = false, paused = false
    private var failed = false
    private var lastTarget: Double = 0, accumulator: Double = 0, sessionSeconds: Double = 0, lastSample: Double = 0
    private var lastCPU: Double = 0, lastWall: Double = 0, lastPresented = 0, submitted: UInt64 = 0
    private var pcm = [Int16](repeating: 0,count: 16384), digest = [UInt8](repeating: 0,count: 32)
    private var autoMode = ProcessInfo.processInfo.arguments.contains("--auto-exercise")
    private var autoSave: [String:Any]?, didSave = false, didLoad = false, autoEnded = false
    private var saveDirectory: URL?, savedFileObserved = false, loadedProgramCount: UInt64 = 0, finalRestoreRequested = false
    private var needsCapture = true, didPixelCheck = false, backpressure = 0, deferredSteps = 0
    private var controllerButtons: [UIButton] = []
    private var initialSnapshotRecorded = false
    init(configuration: Phase0PlayerConfiguration? = nil) {
        self.configuration = configuration
        super.init(nibName: nil,bundle: nil)
        if let configuration { autoMode = configuration.automaticExercise }
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    var sessionQuiescent: Bool { !playing || paused }
    var canContinueFromLibrary: Bool { !failed }
    var automaticExerciseFinished: Bool { autoEnded }
    var validationFailure: String? { report?.note["failure"] as? String }
    var validationReportDirectory: URL? { report?.directory }
    var validationSaveFile: URL? { slotURL }
    func exitFromValidation() { exitTap() }
    func continueFromLibrary() { playTap() }
    func invalidateAccount() {
        pause("Telegram account changed · close this game session")
        failed = true; playing = false; touches.enabled = false
        for button in controllerButtons { button.isEnabled = false }
    }
    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { .landscape }
    override var prefersStatusBarHidden: Bool { true }
    override var prefersHomeIndicatorAutoHidden: Bool { true }
    override func viewDidLoad() {
        super.viewDidLoad(); view.backgroundColor = .black
        surface.frame = view.bounds; surface.autoresizingMask = [.flexibleWidth,.flexibleHeight]; view.addSubview(surface)
        touches.frame = view.bounds; touches.autoresizingMask = [.flexibleWidth,.flexibleHeight]; touches.enabled = false; view.addSubview(touches)
        library.frame = view.bounds; library.autoresizingMask = [.flexibleWidth,.flexibleHeight]
        library.backgroundColor = UIColor(white: 0.06,alpha: 1); library.textColor = .white
        library.numberOfLines = 4; library.textAlignment = .center; library.font = .systemFont(ofSize: 24,weight: .semibold)
        library.text = "LibreQuake\nPreparing your game…"; view.addSubview(library)
        status.textColor = .white; status.backgroundColor = UIColor.black.withAlphaComponent(0.65)
        status.font = .monospacedSystemFont(ofSize: 12,weight: .regular); status.numberOfLines = 3
        status.translatesAutoresizingMaskIntoConstraints = false; view.addSubview(status)
        menu.axis = .horizontal; menu.spacing = 8; menu.distribution = .fillEqually
        menu.translatesAutoresizingMaskIntoConstraints = false; view.addSubview(menu)
        for (name, action) in [("Play",#selector(playTap)),("Pause",#selector(pauseTap)),("Save",#selector(saveTap)),
                              ("Load",#selector(loadTap)),("Restart",#selector(restartTap)),("Exit",#selector(exitTap))] {
            let button = UIButton(type: .system); button.setTitle(name,for: .normal)
            button.backgroundColor = UIColor.darkGray.withAlphaComponent(0.85); button.tintColor = .white
            button.layer.cornerRadius = 8; button.addTarget(self,action: action,for: .touchUpInside)
            menu.addArrangedSubview(button); controllerButtons.append(button)
        }
        NSLayoutConstraint.activate([
            status.leadingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.leadingAnchor,constant: 10),
            status.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor,constant: 5),
            menu.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor,constant: -10),
            menu.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor,constant: 5),
            menu.widthAnchor.constraint(equalToConstant: 350),menu.heightAnchor.constraint(equalToConstant: 38),
            status.trailingAnchor.constraint(lessThanOrEqualTo: menu.leadingAnchor,constant: -8)])
        NotificationCenter.default.addObserver(self,selector: #selector(backgrounded),name: UIApplication.willResignActiveNotification,object: nil)
        NotificationCenter.default.addObserver(self,selector: #selector(backgrounded),name: AVAudioSession.interruptionNotification,object: nil)
        do {
            report = try Phase0Report(); device = MTLCreateSystemDefaultDevice()
            if let configuration {
                report?.note["contentSource"] = "verified private Telegram prepared-title working set"
                report?.note["packageSHA256"] = configuration.packageSHA256
                report?.note["runtimeCodeDownloaded"] = false
            }
            guard device != nil, let queue = device.makeCommandQueue() else { throw PlayerFailure.message("Metal unavailable") }
            self.queue = queue; surface.metal.device = device; surface.metal.pixelFormat = .bgra8Unorm
            surface.metal.isOpaque = true; surface.metal.framebufferOnly = true; surface.metal.maximumDrawableCount = 3
            guard let url = Bundle.main.url(forResource: "display",withExtension: "metallib") else { throw PlayerFailure.message("Prepared display shader missing") }
            let library = try device.makeLibrary(URL: url), descriptor = MTLRenderPipelineDescriptor()
            descriptor.vertexFunction = library.makeFunction(name: "phase0_vertex")
            descriptor.fragmentFunction = library.makeFunction(name: "phase0_pixel")
            descriptor.colorAttachments[0].pixelFormat = .bgra8Unorm
            pipeline = try device.makeRenderPipelineState(descriptor: descriptor)
            for _ in 0..<3 {
                let descriptor = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r16Uint,width: 320,height: 200,mipmapped: false)
                descriptor.storageMode = .shared; descriptor.usage = .shaderRead
                guard let texture = device.makeTexture(descriptor: descriptor) else { throw PlayerFailure.message("Frame texture unavailable") }
                textures.append(texture)
            }
            report?.note["metalDevice"] = device.name
            status.text = "LibreQuake · prepared game\nVerifying original files…"
            for button in controllerButtons { button.isEnabled = false }
            guard let content = (configuration?.contentDirectory ?? Bundle.main.resourceURL?.appendingPathComponent("Title"))?.resolvingSymlinksInPath()
            else { throw PlayerFailure.message("Game directory missing") }
            DispatchQueue.global(qos: .userInitiated).async { [weak self] in
                do {
                    try Self.verifyContent(content)
                    DispatchQueue.main.async { self?.ready() }
                } catch { DispatchQueue.main.async { self?.fail(error) } }
            }
        } catch { fail(error) }
    }
    nonisolated private static func verifyContent(_ root: URL) throws {
        let expected = ["pak0.pak":"08018cb7fc66908881dbae75fbf691125d3f3524fcfddc5c579e8e8877d46382",
                        "pak1.pak":"0123a39fe034a93cc69ff033f1f707a49d1f64c91833368d38d9a0c70892fe54"]
        for (name,hash) in expected {
            let file = root.appendingPathComponent("id1/"+name)
            guard file.standardizedFileURL.path == file.resolvingSymlinksInPath().standardizedFileURL.path else { throw PlayerFailure.message("Game directory changed") }
            let fd = open(file.path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK)
            guard fd >= 0 else { throw PlayerFailure.message("Original file missing: "+name) }
            let stream = FileHandle(fileDescriptor: fd,closeOnDealloc: true)
            defer { try? stream.close() }
            var info = stat()
            guard fstat(fd,&info) == 0, info.st_mode&S_IFMT == S_IFREG, info.st_nlink == 1 else { throw PlayerFailure.message("Original file is not regular") }
            var digest = SHA256()
            while let data = try stream.read(upToCount: 1048576), !data.isEmpty { digest.update(data: data) }
            guard digest.finalize().map({ String(format: "%02x",$0) }).joined() == hash else { throw PlayerFailure.message("Original file verification failed: "+name) }
        }
    }
    private func ready() {
        guard !failed else { return }
        library.text = "LibreQuake\nReady to play\nTap Play to begin"
        status.text = "LibreQuake · prepared game\nTap Play · left move / right look"
        for button in controllerButtons { button.isEnabled = true }
        report?.note["originalContentVerified"] = true; report?.flush()
        if configuration != nil { start() }
        if autoMode { start() }
    }
    private func check(_ code: Int32) throws {
        if code != 0 { throw PlayerFailure.message(String(cString: jn_title_error())) }
    }
    private func command(_ text: String) throws { try text.withCString { try check(jn_title_command($0)) } }
    private var slotURL: URL? { saveDirectory?.appendingPathComponent("id1/jsnow_phone_slot.sav") }
    private var hasSave: Bool { slotURL.map { FileManager.default.fileExists(atPath: $0.path) } ?? false }
    @objc private func playTap() {
        guard !failed else { return }
        if paused || exited {
            var state = JNTitleSnapshot()
            if opened && jn_title_snapshot(&state) == 0 && state.health <= 0 {
                do { try command(hasSave ? "load jsnow_phone_slot" : "map lq_e0m1") }
                catch { fail(error); return }
            }
            resume()
        } else if !playing { start() }
    }
    private func start() {
        guard !failed else { return }
        guard !opened else { resume(); return }
        do {
            guard let root = configuration?.contentDirectory ?? Bundle.main.resourceURL?.appendingPathComponent("Title"),
                  let report = report else { throw PlayerFailure.message("Game setup missing") }
            var directory: URL
            if autoMode && configuration == nil { directory = report.directory.appendingPathComponent("saves",isDirectory: true) }
            else { directory = configuration?.saveDirectory ?? FileManager.default.urls(for: .applicationSupportDirectory,in: .userDomainMask)[0].appendingPathComponent("JSNOWPhase0/LibreQuake/saves",isDirectory: true) }
            try FileManager.default.createDirectory(at: directory,withIntermediateDirectories: true)
            var excluded = URLResourceValues(); excluded.isExcludedFromBackup = true
            try directory.setResourceValues(excluded)
            saveDirectory = directory
            let pak = root.appendingPathComponent("id1/pak0.pak")
            try pak.path.withCString { game in try directory.path.withCString { saves in try check(jn_title_open(game,saves,120)) } }
            opened = true
            let info = jn_phase0_info()
            guard info.sample_rate > 0, info.game_rate == 120 else { throw PlayerFailure.message("Game timing contract changed") }
            audio = try Phase0Audio(rate: info.sample_rate)
            report.note["sampleRate"] = info.sample_rate; report.note["gameRate"] = info.game_rate
            report.note["automaticInput"] = autoMode; report.note["nativeGameplayPrepared"] = true
            let existingSave = directory.appendingPathComponent("id1/jsnow_phone_slot.sav")
            let restoreExisting = (!autoMode || configuration != nil) && FileManager.default.fileExists(atPath: existingSave.path)
            report.note["startedFromExistingSave"] = restoreExisting
            if restoreExisting {
                let bytes = try Data(contentsOf: existingSave)
                report.note["initialSaveSHA256"] = SHA256.hash(data: bytes).map {String(format: "%02x",$0)}.joined()
                report.note["initialSaveBytes"] = bytes.count
            }
            try command(restoreExisting
                        ? "stopdemo\nload jsnow_phone_slot" : "stopdemo\nmap lq_e0m1")
            resume()
        } catch { fail(error) }
    }
    private func resume() {
        guard opened && !failed else { return }
        do {
            try audio?.start(); UIApplication.shared.isIdleTimerDisabled = true
            UIDevice.current.isBatteryMonitoringEnabled = true
            playing = true; paused = false; exited = false; touches.enabled = !autoMode
            library.isHidden = true
            if !autoMode { report?.note["manualInputEnabled"] = true }
            lastTarget = 0; accumulator = 0; lastCPU = jn_phase0_cpu_seconds(); lastWall = CACurrentMediaTime(); lastSample = lastWall
            lastPresented = report?.presentedTotal ?? 0
            if link == nil {
                let link = CAMetalDisplayLink(metalLayer: surface.metal); self.link = link; link.delegate = self
                let rate = Float(min(120,view.window?.screen.maximumFramesPerSecond ?? UIScreen.main.maximumFramesPerSecond))
                link.preferredFrameRateRange = CAFrameRateRange(minimum: rate,maximum: rate,preferred: rate)
                link.preferredFrameLatency = 1; link.add(to: .main,forMode: .common)
            }
            link?.isPaused = false; status.text = "LibreQuake · playing\nLeft move / right look · FIRE / JUMP"
            report?.note["playing"] = true
        } catch { fail(error) }
    }
    @objc private func pauseTap() {
        guard playing else { return }
        if paused { resume() } else { pause("Paused · tap Play to resume") }
    }
    private func pause(_ message: String) {
        paused = true; link?.isPaused = true; touches.enabled = false; audio?.pause()
        UIApplication.shared.isIdleTimerDisabled = false
        status.text = message; report?.note["playing"] = false; report?.flush()
    }
    @objc private func backgrounded() {
        if playing && !paused {
            do { _ = try saveCurrent(); recordSnapshot("background-save") }
            catch { fail(error); return }
            pause("Paused · tap Play to resume")
        }
    }
    @objc private func saveTap() { queueSave(load: false) }
    @objc private func loadTap() { queueSave(load: true) }
    @objc private func restartTap() {
        guard opened else { return }
        do { try command("map lq_e0m1"); if paused { resume() } }
        catch { fail(error) }
    }
    private func saveCurrent() throws -> Bool {
        var state = JNTitleSnapshot(); try check(jn_title_snapshot(&state))
        guard state.active != 0 && state.health > 0 else { return false }
        try command("save jsnow_phone_slot"); try check(jn_title_step(0,0,0,0,0))
        guard hasSave else { throw PlayerFailure.message("Game did not produce the requested save") }
        return true
    }
    private func queueSave(load: Bool) {
        guard opened else { return }
        do {
            if load {
                guard hasSave else { status.text = "No saved progress yet"; return }
                try command("load jsnow_phone_slot"); try check(jn_title_step(0,0,0,0,0))
            } else if try !saveCurrent() { status.text = "Cannot save while defeated · Load or Restart"; return }
            recordSnapshot(load ? "manual-load" : "manual-save")
        } catch { fail(error) }
    }
    @objc private func exitTap() {
        if !opened || failed {
            playing = false; exited = true; pause("Library · game needs investigation")
            report?.note["exitAfterError"] = true; report?.flush()
            if let configuration { configuration.onExit(saveDirectory ?? configuration.saveDirectory) }
            return
        }
        do { report?.note["exitSavedCurrentState"] = try saveCurrent() }
        catch { fail(error); return }
        recordSnapshot("exit"); exited = true; playing = false
        library.isHidden = false; library.text = "LibreQuake\nTap Play to continue"
        pause("Library · LibreQuake")
        UIDevice.current.isBatteryMonitoringEnabled = false
        report?.note["exitReturnedToLibrary"] = true; report?.flush()
        if let configuration, let saveDirectory { configuration.onExit(saveDirectory) }
    }
    private func input() -> Phase0TouchView.Input {
        if autoMode {
            var value = Phase0TouchView.Input()
            if (3..<6).contains(sessionSeconds) || (17..<19).contains(sessionSeconds) || (22..<24).contains(sessionSeconds) { value.my = -26000 }
            if (6..<8).contains(sessionSeconds) || (14..<16).contains(sessionSeconds) { value.lx = 16000 }
            if (11..<13).contains(sessionSeconds) { value.buttons |= 1<<13 }
            return value
        }
        var value = touches.value
        if let gamepad = GCController.controllers().first?.extendedGamepad {
            func scaled(_ value: Float) -> Int16 { Int16(max(-1,min(1,value))*28000) }
            value.mx = scaled(gamepad.leftThumbstick.xAxis.value); value.my = scaled(-gamepad.leftThumbstick.yAxis.value)
            value.lx = scaled(gamepad.rightThumbstick.xAxis.value); value.ly = scaled(-gamepad.rightThumbstick.yAxis.value)
            if gamepad.rightTrigger.isPressed { value.buttons |= 1<<13 }; if gamepad.buttonA.isPressed { value.buttons |= 1<<12 }
        }
        return value
    }
    func metalDisplayLink(_ link: CAMetalDisplayLink, needsUpdate update: CAMetalDisplayLink.Update) {
        guard playing && !paused else { return }
        guard slots.wait(timeout: .now()) == .success else { backpressure += 1; return }
        var committed = false
        defer { if !committed { slots.signal() } }
        do {
            let begin = CACurrentMediaTime(), target = update.targetPresentationTimestamp
            let delta = lastTarget == 0 ? 1.0/120 : max(0,min(0.05,target-lastTarget))
            lastTarget = target; accumulator += delta; sessionSeconds += delta
            let count = min(4,Int((accumulator+1e-7)*120)); let controls = input()
            if count == 4 && accumulator > 5.0/120 { deferredSteps += Int(accumulator*120)-4 }
            for _ in 0..<count {
                try check(jn_title_step(controls.buttons,controls.mx,controls.my,controls.lx,controls.ly))
                let frames = pcm.withUnsafeMutableBufferPointer { jn_title_audio_copy($0.baseAddress,8192) }
                if frames > 0, let audio = audio { pcm.withUnsafeBufferPointer { _ = jn_phase0_audio_push(audio.ring,$0.baseAddress,frames) } }
                accumulator -= 1.0/120
            }
            var state = JNTitleSnapshot(); try check(jn_title_snapshot(&state))
            if !initialSnapshotRecorded && state.active != 0 && state.connected == 4 {
                initialSnapshotRecorded = true; recordSnapshot("initial-session")
            }
            guard state.width == 320, state.height == 200, let pixels = jn_title_pixels(),
                  let command = queue.makeCommandBuffer() else { throw PlayerFailure.message("Game frame contract rejected") }
            digest.withUnsafeMutableBufferPointer { jn_phase0_pixel_digest(pixels,64000,$0.baseAddress) }
            let fingerprint = digest.map { String(format: "%02x",$0) }.joined()
            let texture = textures[textureIndex]; textureIndex = (textureIndex+1)%textures.count
            texture.replace(region: MTLRegionMake2D(0,0,320,200),mipmapLevel: 0,withBytes: pixels,bytesPerRow: 640)
            if needsCapture && state.connected == 4 && state.steps >= 120 {
                needsCapture = false
                try captureAndCheck(texture: texture,pixels: pixels)
            }
            let drawable = update.drawable, descriptor = MTLRenderPassDescriptor()
            descriptor.colorAttachments[0].texture = drawable.texture
            descriptor.colorAttachments[0].loadAction = .clear; descriptor.colorAttachments[0].storeAction = .store
            descriptor.colorAttachments[0].clearColor = MTLClearColorMake(0,0,0,1)
            guard let encoder = command.makeRenderCommandEncoder(descriptor: descriptor) else { throw PlayerFailure.message("Display encoder unavailable") }
            let width = Double(drawable.texture.width), height = Double(drawable.texture.height)
            let scale = min(width/4,height/3), fittedWidth = 4*scale, fittedHeight = 3*scale
            encoder.setViewport(MTLViewport(originX: (width-fittedWidth)/2,originY: (height-fittedHeight)/2,width: fittedWidth,height: fittedHeight,znear: 0,zfar: 1))
            encoder.setRenderPipelineState(pipeline); encoder.setFragmentTexture(texture,index: 0)
            encoder.drawPrimitives(type: .triangle,vertexStart: 0,vertexCount: 3); encoder.endEncoding()
            submitted += 1; let id = submitted, gameFrame = state.frames, steps = state.steps
            let cpuMS = (CACurrentMediaTime()-begin)*1000, activeTime = sessionSeconds, automatic = autoMode
            drawable.addPresentedHandler { [weak self] shown in
                let time = shown.presentedTime, drawableID = shown.drawableID
                DispatchQueue.main.async {
                    self?.report?.onPresented(["id":id,"drawableID":drawableID,"presentedTime":time,"targetTime":target,
                                              "gameFrame":gameFrame,"steps":steps,"cpuMS":cpuMS,"pixelSHA256":fingerprint,"activeSeconds":activeTime,"automaticInput":automatic])
                }
            }
            let semaphore = slots
            command.addCompletedHandler { [weak self] completed in
                let row: [String:Any] = ["id":id,"gpuStart":completed.gpuStartTime,"gpuEnd":completed.gpuEndTime,"status":completed.status.rawValue]
                semaphore.signal()
                DispatchQueue.main.async {
                    guard let self = self else { return }
                    if (self.report?.gpu.count ?? 0) < 14400 { self.report?.gpu.append(row) }
                    if completed.status == .error { self.fail(PlayerFailure.message("Metal display submission failed")) }
                }
            }
            command.present(drawable); command.commit(); committed = true
            if begin-lastSample >= 1 { sample(at: begin); lastSample = begin }
            if autoMode { try exercise() }
        } catch { fail(error) }
    }
    private func exercise() throws {
        if sessionSeconds >= 1.5 && !didSave {
            guard try saveCurrent() else { throw PlayerFailure.message("Automatic player defeated before early save") }
            didSave = true; autoSave = recordSnapshot("auto-save-request")
            guard let slot = slotURL else { throw PlayerFailure.message("Save path missing") }
            let data = try Data(contentsOf: slot)
            report?.note["savedFileSHA256"] = SHA256.hash(data: data).map { String(format: "%02x",$0) }.joined()
            report?.note["savedFileBytes"] = data.count; savedFileObserved = true
            if configuration != nil, let report {
                let retained = report.directory.appendingPathComponent("saves/id1/jsnow_phone_slot.sav")
                try FileManager.default.createDirectory(at: retained.deletingLastPathComponent(),withIntermediateDirectories: true)
                try data.write(to: retained,options: .atomic)
            }
        }
        if sessionSeconds >= 9 && !didLoad {
            guard savedFileObserved && hasSave else { throw PlayerFailure.message("Original save was not produced") }
            loadedProgramCount = jn_phase0_info().verified_program_loads
            recordSnapshot("auto-before-load"); try command("load jsnow_phone_slot"); didLoad = true
        }
        if sessionSeconds >= 9.2 && report?.note["autoRestoreObserved"] == nil {
            let restored = recordSnapshot("auto-restored")
            guard let a = autoSave?["origin"] as? [Float], let b = restored["origin"] as? [Float], a.count == 3, b.count == 3 else { throw PlayerFailure.message("Save comparison state missing") }
            var squaredDistance: Float = 0
            for index in 0..<3 { let delta = a[index]-b[index]; squaredDistance += delta*delta }
            let distance = Double(squaredDistance).squareRoot()
            report?.note["autoRestoreDistance"] = distance
            guard distance <= 3, (autoSave?["map"] as? String) == (restored["map"] as? String) else { throw PlayerFailure.message("Game save did not restore player state") }
            guard jn_phase0_info().verified_program_loads > loadedProgramCount,
                  (restored["health"] as? Float ?? 0) > 0 else { throw PlayerFailure.message("Original game load did not restore live saved state") }
            report?.note["autoRestoreObserved"] = true
        }
        if sessionSeconds >= 34 && !finalRestoreRequested {
            try command("load jsnow_phone_slot"); finalRestoreRequested = true
        }
        if sessionSeconds >= 35 && !autoEnded {
            autoEnded = true; autoMode = false; recordSnapshot("auto-ended")
            report?.note["automatedExerciseEnded"] = true
            pause("LibreQuake · automatic run finished\nTap Play for your own controls")
            DispatchQueue.main.asyncAfter(deadline: .now()+1) { [weak self] in self?.report?.flush() }
        }
    }
    @discardableResult private func recordSnapshot(_ label: String) -> [String:Any] {
        var state = JNTitleSnapshot(); guard jn_title_snapshot(&state) == 0 else { return [:] }
        let name = withUnsafePointer(to: &state.map) { $0.withMemoryRebound(to: CChar.self,capacity: 64) { String(cString: $0) } }
        let origin = withUnsafePointer(to: &state.origin) { $0.withMemoryRebound(to: Float.self,capacity: 3) { Array(UnsafeBufferPointer(start: $0,count: 3)) } }
        let info = jn_phase0_info()
        let row: [String:Any] = ["label":label,"map":name,"origin":origin,"health":state.health,"steps":state.steps,"frames":state.frames,
                               "serverTime":state.server_time,"nativeStatements":info.native_statements,"programLoads":info.verified_program_loads,
                               "nonzeroAudioSamples":state.nonzero_audio_samples]
        report?.write(label+".json",row); return row
    }
    private func sample(at wall: Double) {
        guard let report = report else { return }
        let cpu = jn_phase0_cpu_seconds(), elapsed = wall-lastWall
        let percent = cpu >= 0 && lastCPU >= 0 && elapsed > 0 ? 100*(cpu-lastCPU)/elapsed : -1
        let count = report.presentedTotal, rate = elapsed > 0 ? Double(count-lastPresented)/elapsed : 0
        let info = jn_phase0_info(), stats = audio.map { jn_phase0_audio_stats($0.ring) }
        let thermal = ProcessInfo.processInfo.thermalState.rawValue
        let row: [String:Any] = ["wallTime":wall,"activeSeconds":sessionSeconds,"processCPUPercentOfOneCore":percent,
                               "presentedPerSecond":rate,"thermalState":thermal,"batteryLevel":UIDevice.current.batteryLevel,
                               "footprintBytes":info.resident_bytes,"nativeStatements":info.native_statements,
                               "audioWritten":stats?.written ?? 0,"audioRead":stats?.read ?? 0,"audioUnderrunFrames":stats?.underrun ?? 0,
                               "audioDroppedFrames":stats?.dropped ?? 0,"audioQueuedFrames":stats?.queued ?? 0,
                               "backpressure":backpressure,"deferredSteps":deferredSteps]
        if report.samples.count < 18000 { report.samples.append(row) }
        report.note["gpuPixelCheckPassed"] = didPixelCheck
        status.text = String(format: "LibreQuake · %.1f presented/s\nCPU %.1f%% of one core · thermal %ld",rate,percent,thermal)
        lastWall = wall; lastCPU = cpu; lastPresented = count; report.flush()
    }
    private func captureAndCheck(texture: MTLTexture,pixels: UnsafePointer<UInt16>) throws {
        let descriptor = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .bgra8Unorm,width: 320,height: 200,mipmapped: false)
        descriptor.storageMode = .shared; descriptor.usage = [.renderTarget,.shaderRead]
        guard let target = device.makeTexture(descriptor: descriptor), let command = queue.makeCommandBuffer() else { throw PlayerFailure.message("Game capture unavailable") }
        let pass = MTLRenderPassDescriptor(); pass.colorAttachments[0].texture = target
        pass.colorAttachments[0].loadAction = .clear; pass.colorAttachments[0].storeAction = .store
        guard let encoder = command.makeRenderCommandEncoder(descriptor: pass) else { throw PlayerFailure.message("Game capture encoder unavailable") }
        encoder.setRenderPipelineState(pipeline); encoder.setFragmentTexture(texture,index: 0)
        encoder.drawPrimitives(type: .triangle,vertexStart: 0,vertexCount: 3); encoder.endEncoding(); command.commit(); command.waitUntilCompleted()
        guard command.status == .completed else { throw PlayerFailure.message("Game capture submission failed") }
        var bytes = [UInt8](repeating: 0,count: 320*200*4)
        bytes.withUnsafeMutableBytes { target.getBytes($0.baseAddress!,bytesPerRow: 1280,from: MTLRegionMake2D(0,0,320,200),mipmapLevel: 0) }
        var maxDifference = 0
        for i in 0..<64000 {
            let v = Int(pixels[i]), expected = [Int((Double(v&31)/31*255).rounded()),Int((Double((v>>5)&63)/63*255).rounded()),Int((Double((v>>11)&31)/31*255).rounded()),255]
            for channel in 0..<4 { maxDifference = max(maxDifference,abs(Int(bytes[i*4+channel])-expected[channel])) }
        }
        guard maxDifference <= 1 else { throw PlayerFailure.message("Actual game GPU pixels differ from RGB565 source") }
        didPixelCheck = true; report?.note["gpuPixelMaximumChannelDifference"] = maxDifference
        let data = Data(bytes), provider = CGDataProvider(data: data as CFData)!
        let bitmap = CGBitmapInfo.byteOrder32Little.union(CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedFirst.rawValue))
        if let image = CGImage(width: 320,height: 200,bitsPerComponent: 8,bitsPerPixel: 32,bytesPerRow: 1280,
                               space: CGColorSpaceCreateDeviceRGB(),bitmapInfo: bitmap,provider: provider,decode: nil,shouldInterpolate: false,intent: .defaultIntent),
           let png = UIImage(cgImage: image).pngData(), let url = report?.directory.appendingPathComponent("actual-game-gpu.png") { try png.write(to: url,options: .atomic) }
    }
    private func fail(_ error: Error) {
        failed = true
        link?.isPaused = true; audio?.pause(); playing = false; paused = true; touches.enabled = false
        UIApplication.shared.isIdleTimerDisabled = false
        status.text = "Game needs investigation\n\(error)"; report?.note["failure"] = String(describing: error); report?.flush()
        for button in controllerButtons { button.isEnabled = button.currentTitle == "Exit" }
    }
}
