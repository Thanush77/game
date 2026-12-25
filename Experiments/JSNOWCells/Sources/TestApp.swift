// JSNOW Cells: the test app around the engine (not part of HALLOW). The engine itself is Core, Normals, Prepare and App.

/// Stands in for HALLOW's library around the player: Exit writes the save and pauses, Continue goes on, and the next start of the
/// app begins from the save. Started with -check it does all of this by itself and writes down what happened.
struct LibraryRehearsal: View {
    let game: Game; let work: URL
    @State private var inLibrary = false
    var body: some View {
        ZStack {
            RootView(game: game, onExit: { inLibrary = true })
            if inLibrary {
                Color.black.opacity(0.88).ignoresSafeArea()
                VStack(spacing: 18) {
                    Text("Library").font(.title).foregroundColor(.white)
                    Text(game.savedOnExit ? "Progress saved" : "Nothing new to save").foregroundColor(.white)
                    Text("Continue").font(.headline).foregroundColor(.black).padding(.horizontal, 28).padding(.vertical, 12).background(Capsule().fill(Color.white))
                        .onTapGesture { inLibrary = false; game.resume() }
                }
            }
        }.onAppear { if LaunchArgs.all.contains("-check") { check(started: CACurrentMediaTime()) } }
    }
    private func place() -> [Float] { [game.camera.eye.x, game.camera.eye.y, game.camera.eye.z] }
    private func check(started: Double) {
        let p = game.progress
        // Wait until the rules are running and the player has been put into the level.
        guard p.playing, p.frame > 360, !p.level.isEmpty, simd_length(game.camera.eye) > 0 else {
            if CACurrentMediaTime() - started > 120 { write(["error": "the game did not start within two minutes: \(game.hud)"]); return }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { check(started: started) }
            return
        }
        let r: [String: Any] = ["level": p.level, "startedFromSave": p.fromSave, "placeAtStart": place()]
        game.move = SIMD2<Float>(0, 1)
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) {
            // Let go and stand still before Exit, so the place written into the save is the place read here.
            game.move = .zero
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { leave(r) }
        }
    }
    private func leave(_ start: [String: Any]) {
        var r = start; r["placeAtExit"] = place()
        game.exit()
        let slot = work.appendingPathComponent("home/id1/\(RulesHost.slot).sav")
        r["savedOnExit"] = game.savedOnExit; r["quietAfterExit"] = game.quiet
        r["saveBytes"] = ((try? FileManager.default.attributesOfItem(atPath: slot.path))?[.size] as? Int) ?? 0
        let atPause = game.progress.frame
        DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
            r["framesWhilePaused"] = game.progress.frame - atPause
            inLibrary = false; game.resume()
            DispatchQueue.main.asyncAfter(deadline: .now() + 4) {
                r["framesAfterContinue"] = game.progress.frame - atPause; r["quietWhilePlaying"] = game.quiet; r["levelAfterContinue"] = game.progress.level
                write(r)
            }
        }
    }
    private func write(_ r: [String: Any]) {
        let name = LaunchArgs.all.contains("-fresh") ? "hallow-check-1.json" : "hallow-check-2.json"
        if let d = try? JSONSerialization.data(withJSONObject: r, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: work.appendingPathComponent(name)) }
    }
}

/// Long play without hands, for the five-hour check. The real rules run in one level; a simple automatic player walks, turns, jumps
/// and fires, and starts again when it dies. One line a second records how the phone is doing. The picture is drawn exactly as in
/// normal play. Sound is produced but turned down to nothing, because the run lasts hours.
final class LongPlay {
    private let game: Game; private let minutes: Double; private let level: String; private let folder: URL
    private var timer: Timer?; private var began = 0.0; private var tick = 0; private var seed: UInt64 = 777
    private var lastEye = SIMD3<Float>(0, 0, 0); private var turnLeft: Float = 0; private var jumpTicks = 0; private var deadTicks = 0; private var awayTicks = 0
    private var deaths = 0; private var wasDead = true; private var restarts = 0; private var heatMost = 0; private var batteryStart: Float = -1; private var done = false
    init(game: Game, minutes: Double, level: String, folder: URL) { self.game = game; self.minutes = minutes; self.level = level; self.folder = folder }

    func start() {
        for old in ["longplay-timeline.jsonl", "longplay.json"] { try? FileManager.default.removeItem(at: folder.appendingPathComponent(old)) }
        timer = Timer.scheduledTimer(withTimeInterval: 0.05, repeats: true) { [weak self] _ in self?.beat() }
    }
    private func random() -> Float { seed = seed &* 6364136223846793005 &+ 1442695040888963407; return Float(seed >> 40) / Float(1 << 24) }

    private func beat() {
        guard !done else { return }
        let p = game.progress
        guard p.playing, !p.level.isEmpty else { return }                                  // the rules have not started yet
        // Stay in the chosen level for the whole run: go there at the start, and go back if the player walks out through the exit.
        if p.level != level {
            awayTicks += 1
            if awayTicks % 100 == 1 { game.startLevel(level); if began > 0 { restarts += 1 } }
            if began == 0 { return }
        } else { awayTicks = 0 }
        if began == 0 { began = CACurrentMediaTime(); lastEye = game.camera.eye; batteryStart = UIDevice.current.batteryLevel }
        tick += 1
        let t = game.totals, dead = t.health <= 0
        if dead {
            // Dead: let go, then press fire once a second (the game starts the level again); if that does not help, start the level directly.
            if !wasDead { deaths += 1 }
            deadTicks += 1; game.move = .zero; game.jump = false; game.fire = deadTicks > 40 && deadTicks % 20 < 4
            if deadTicks % 200 == 0 { game.startLevel(level); restarts += 1 }
        } else {
            deadTicks = 0; game.move = SIMD2<Float>(0, 1)
            game.fire = (tick / 20) % 6 == 0                                              // one second of firing in every six
            if jumpTicks > 0 { jumpTicks -= 1 }; game.jump = jumpTicks > 0
            if abs(turnLeft) > 0.01 { let step = max(-9, min(9, turnLeft)); turnLeft -= step; game.look(dx: -step / 0.22, dy: 0) }      // up to 180 degrees a second
        }
        wasDead = dead
        guard tick % 20 == 0 else { return }
        // Once a second: steer, and write one line.
        let eye = game.camera.eye
        if !dead {
            if simd_length(eye - lastEye) < 40 { turnLeft = (90 + random() * 120) * (random() < 0.5 ? -1 : 1); jumpTicks = 6 }       // stuck against something: turn away and hop
            else if random() < 0.25 { turnLeft = (random() - 0.5) * 120 }
        }
        lastEye = eye
        let heat = ProcessInfo.processInfo.thermalState.rawValue; heatMost = max(heatMost, heat)
        let seconds = CACurrentMediaTime() - began
        let line = String(format: "{\"t\":%.2f,\"drawn\":%d,\"shown\":%d,\"late\":%d,\"gpuSeconds\":%.4f,\"gpuFrames\":%d,\"rulesSeconds\":%.4f,\"rulesSteps\":%d,\"heat\":%d,\"battery\":%.2f,\"charging\":%d,\"freeMB\":%d,\"level\":\"%@\",\"health\":%d,\"deaths\":%d,\"restarts\":%d,\"eye\":[%.0f,%.0f,%.0f]}\n",
                          seconds, t.frames, t.shown, t.late, t.gpuSeconds, t.gpuFrames, t.rulesSeconds, t.rulesSteps, heat, UIDevice.current.batteryLevel, UIDevice.current.batteryState.rawValue,
                          Int(os_proc_available_memory() >> 20), p.level, t.health, deaths, restarts, eye.x, eye.y, eye.z)
        let url = folder.appendingPathComponent("longplay-timeline.jsonl")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); h.closeFile() } else { try? line.write(to: url, atomically: true, encoding: .utf8) }
        if seconds >= minutes * 60 {
            done = true; timer?.invalidate(); game.move = .zero; game.fire = false; game.jump = false
            let r: [String: Any] = ["finished": true, "minutesAsked": minutes, "seconds": seconds, "level": level, "deaths": deaths, "levelRestartsByTheTest": restarts, "heatMost": heatMost,
                                    "batteryStart": batteryStart, "batteryEnd": UIDevice.current.batteryLevel, "rulesStepsPerSecond": RulesHost.rate,
                                    "note": "LibreQuake, real rules, automatic player; totals are in the last line of longplay-timeline.jsonl"]
            if let d = try? JSONSerialization.data(withJSONObject: r, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: folder.appendingPathComponent("longplay.json")) }
        }
    }
}

/// The test app. Started with -hallow it opens the player the way HALLOW will: it gets only a folder of game files (as HALLOW downloads
/// them from Telegram) and a work folder; nothing is prepared in advance, so God's Eye prepares each level on the phone.
/// Started with -longplay MINUTES (and -level NAME) it plays by itself and records the phone's state every second.
/// A private developer inbox, separate from the library, Telegram account and game saves.
struct SurfaceInspectionView: View {
    @State private var closed = false
    private static var folder: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("surface-inspection") }
    var body: some View {
        if closed { Text("Scene inspection closed. Open HALLOW normally to return to your library.") }
        else { RootView(game: {
            // CoreDevice's imported inbox is readable but may not be writable by the app.
            // Keep runtime output outside the transferred tree, in an app-created directory.
            let work = Self.folder.deletingLastPathComponent().appendingPathComponent("surface-inspection-results")
            return Game(shipped: Self.folder.appendingPathComponent("input"), work: work)
        }(), onExit: { closed = true }) }
    }
}

@main struct CellsApp: App {
    static let asHallow: (content: URL, work: URL)? = {
        guard LaunchArgs.all.contains("-hallow"), let data = Bundle.main.url(forResource: "Data", withExtension: nil) else { return nil }
        let work = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("hallow-mode"), content = work.appendingPathComponent("downloaded")
        // -fresh: as on the first day. No save, no prepared level, no earlier check result; only the game's files stay.
        if LaunchArgs.all.contains("-fresh") { for old in ["home", "packages", "hallow-check-1.json", "hallow-check-2.json"] { try? FileManager.default.removeItem(at: work.appendingPathComponent(old)) } }
        try? FileManager.default.createDirectory(at: content, withIntermediateDirectories: true)
        if !FileManager.default.fileExists(atPath: content.appendingPathComponent("id1/pak0.pak").path) { try? FileManager.default.copyItem(at: data.appendingPathComponent("id1"), to: content.appendingPathComponent("id1")) }
        return (content, work)
    }()
    static let hallowGame: Game? = asHallow.map { Game(shipped: nil, content: $0.content, work: $0.work, saves: $0.work.appendingPathComponent("home")) }
    static let longPlay: (game: Game, driver: LongPlay)? = {
        let a = LaunchArgs.all
        guard let i = a.firstIndex(of: "-longplay"), i + 1 < a.count, let minutes = Double(a[i + 1]), minutes > 0 else { return nil }
        var level = "lq_e3m1"; if let j = a.firstIndex(of: "-level"), j + 1 < a.count { level = a[j + 1] }
        SoundOut.quiet = !a.contains("-loud")
        let g = Game(); return (g, LongPlay(game: g, minutes: minutes, level: level, folder: g.documents))
    }()
    var body: some Scene {
        WindowGroup {
            Group {
            if LaunchArgs.all.contains("-inspect-surface") { SurfaceInspectionView() }
            else if LaunchArgs.all.contains("-hallow2") { HallowHome() }
            else if let h = CellsApp.asHallow, let g = CellsApp.hallowGame { LibraryRehearsal(game: g, work: h.work) }
            else if let l = CellsApp.longPlay { RootView(game: l.game).onAppear { l.driver.start() } }
            else { SLStoreGate { RootView() } }          // (SALTLINE without its files on this iPhone asks for them first: StoreScreen.swift)
            }.onOpenURL { SLHome.shared.opened($0) }
        }
    }
}
