
// MARK: - Open world: the Witcher-profile test (Experiments/ProvingGround/world, sim/ow_sim.cpp)

/// The open-world rules on the phone, 60 steps a second: the population that comes and goes round the player, fights, animals,
/// carts, signs. Ground, obstacles and road come from openworld.rules; the level mesh from the package.
/// The steps run on their own thread, never on the thread that draws: each frame takes what the last batch of steps produced
/// (people, events, statistics, sun and sky light at their places) and, if that batch is done, starts the next one. A batch
/// is at most 4 steps; when the rules fall behind, time is dropped (the world slows for a moment) instead of piling up.
final class OpenWorld {
    let world: OpaquePointer
    private(set) var draws: [PGDraw] = []
    private(set) var newEvents: [OWEvent] = []
    private var accumulator = 0.0, last = 0.0
    private var transferringState = false // drawing thread; work stays on rulesQueue
    // owned by the rules thread
    private let rulesQueue = DispatchQueue(label: "hallow.openworld.rules", qos: .userInteractive)
    private var buffer = [PGDraw](repeating: PGDraw(), count: 4096)
    private var eventBuffer = [OWEvent](repeating: OWEvent(), count: 512); private var seq: Int64 = 0
    // handed from the rules thread to the drawing thread
    private let shareLock = NSLock()
    private var busy = false, sharedDraws: [PGDraw] = [], sharedEvents: [OWEvent] = [], sharedStats = OWStats(), sharedLight: [Int: SIMD2<Float>] = [:]
    private var sharedSteps = 0, sharedBatchMaxMs = 0.0, sharedDroppedSteps = 0
    private var sharedError: String?
    private var statsSnapshot = OWStats(), lightSnapshot: [Int: SIMD2<Float>] = [:]
    /// Steps done so far (as of the last finished batch).
    var stepsDone: Int { shareLock.lock(); defer { shareLock.unlock() }; return sharedSteps }
    var inputError: String? { shareLock.lock(); defer { shareLock.unlock() }; return sharedError }
    /// Called on the drawing thread when resuming; time away is not simulation debt.
    func resetClock() { last = 0; accumulator = 0 }
    /// The longest batch of steps (ms) since the last call, and the steps dropped because the rules fell behind.
    func takeBatchStats() -> (maxMs: Double, dropped: Int) { shareLock.lock(); defer { shareLock.unlock() }; let r = (sharedBatchMaxMs, sharedDroppedSteps); sharedBatchMaxMs = 0; return r }
    let fires: [SIMD3<Float>]; let chimneys: [SIMD3<Float>]
    let toSun: SIMD3<Float>
    let brutal: Bool
    private var lightCache: [Int: SIMD2<Float>] = [:]

    init(pack: Pack, rules: URL, extras: URL) throws {
        let r = try Data(contentsOf: rules)
        let v2 = r.prefix(4) == Data("OWR2".utf8)          // OWR2: the brutal test, with a boss and a bigger population
        guard r.count > 92, r.prefix(4) == Data("OWR1".utf8) || v2 else { throw PackError(description: "\(rules.lastPathComponent) is not an open-world rules file") }
        brutal = v2
        let x = try JSONSerialization.jsonObject(with: Data(contentsOf: extras)) as? [String: Any] ?? [:]
        func points(_ k: String) -> [SIMD3<Float>] { (x[k] as? [[NSNumber]] ?? []).compactMap { $0.count >= 3 ? SIMD3($0[0].floatValue, $0[1].floatValue, $0[2].floatValue) : nil } }
        fires = points("fires"); chimneys = points("smoke")
        let s = (x["sunTravels"] as? [NSNumber] ?? [0.52, 0.42, -0.74]).map { $0.floatValue }; toSun = simd_normalize(-SIMD3(s[0], s[1], s[2]))
        var made: OpaquePointer?
        r.withUnsafeBytes { raw in
            let n = raw.baseAddress!.advanced(by: 4).assumingMemoryBound(to: Int32.self); let f = raw.baseAddress!.advanced(by: 36).assumingMemoryBound(to: Float.self)
            var c = OWConfig()
            c.hnx = n[1]; c.hny = n[2]; c.obstacleCount = n[3]; c.boxCount = n[4]; c.roadCount = n[5]; c.townFrom = n[6]; c.townTo = n[7]
            c.hox = f[0]; c.hoy = f[1]; c.hstep = f[2]; c.waterLevel = f[3]; c.swampX = f[4]; c.swampY = f[5]; c.swampR = f[6]; c.campX = f[7]; c.campY = f[8]
            c.merchantX = f[9]; c.merchantY = f[10]; c.merchantYaw = f[11]; c.spawnX = f[12]; c.spawnY = f[13]
            if v2 { c.bossX = f[14]; c.bossY = f[15] }
            var a = f.advanced(by: (v2 ? 16 : 14) + Int(n[0]) * 9)
            c.height = UnsafePointer(a); a = a.advanced(by: Int(n[1]) * Int(n[2])); c.obstacles = UnsafePointer(a); a = a.advanced(by: Int(n[3]) * 3)
            c.boxes = UnsafePointer(a); a = a.advanced(by: Int(n[4]) * 6); c.road = UnsafePointer(a)
            c.seed = 7; c.humans = v2 ? 520 : 160; c.animals = v2 ? 120 : 48; c.carts = v2 ? 12 : 6; c.props = v2 ? 60 : 36
            c.triangleCount = Int32(pack.triangles)
            pack.mesh.withUnsafeBytes { mesh in c.triangles = mesh.baseAddress?.assumingMemoryBound(to: Float.self); made = ow_create(&c) }
        }
        guard let w = made else { throw PackError(description: "open-world rules: " + String(cString: pg_error())) }
        world = w
        var st = OWStats(); ow_stats(w, &st); sharedStats = st; statsSnapshot = st      // before any step: the first population
    }

    deinit { ow_destroy(world) }      // a running batch holds the world, so this never runs during one

    /// Queue after any in-flight batch. No later inputs may pass this boundary
    /// until the snapshot/restore callback has returned to the drawing thread.
    func checkpoint(completion: @escaping (Result<Data, PackError>) -> Void) {
        guard !transferringState else { completion(.failure(PackError(description: "world save already in progress"))); return }
        transferringState = true
        rulesQueue.async { [self] in
            let n = ow_checkpoint_size(world)
            var result: Result<Data, PackError>
            if n > 0 && n <= 2 * 1024 * 1024 {
                var data = Data(count: Int(n))
                let written = data.withUnsafeMutableBytes { ow_checkpoint_write(world, $0.bindMemory(to: UInt8.self).baseAddress, n) }
                result = written == n ? .success(data) : .failure(PackError(description: String(cString: pg_error())))
            } else { result = .failure(PackError(description: String(cString: pg_error()))) }
            DispatchQueue.main.async { [self] in transferringState = false; resetClock(); completion(result) }
        }
    }

    func restoreCheckpoint(_ data: Data, completion: @escaping (Result<Void, PackError>) -> Void) {
        guard !transferringState, !data.isEmpty, data.count <= 2 * 1024 * 1024 else {
            completion(.failure(PackError(description: "invalid world checkpoint or transfer in progress"))); return
        }
        transferringState = true
        rulesQueue.async { [self] in
            let status = data.withUnsafeBytes { ow_checkpoint_restore(world, $0.bindMemory(to: UInt8.self).baseAddress, Int32(data.count)) }
            let result: Result<Void, PackError> = status == 0 ? .success(()) : .failure(PackError(description: String(cString: pg_error())))
            if status == 0 {
                // Events already played belong to the save. Do not replay old sounds.
                seq = ow_event_sequence(world); lightCache.removeAll()
                let n = Int(ow_draws(world, &buffer, Int32(buffer.count)))
                var st = OWStats(); ow_stats(world, &st)
                shareLock.lock()
                sharedDraws = Array(buffer[0..<n]); sharedEvents = []; sharedStats = st; sharedLight = [:]
                sharedError = nil; sharedSteps = 0; sharedDroppedSteps = 0; sharedBatchMaxMs = 0
                shareLock.unlock()
            }
            DispatchQueue.main.async { [self] in
                transferringState = false; resetClock()
                if status == 0 { shareLock.lock(); draws = sharedDraws; newEvents = []; statsSnapshot = sharedStats; lightSnapshot = [:]; shareLock.unlock() }
                completion(result)
            }
        }
    }

    /// mode: 0 riding, 1 on foot, 2 flying. Called by the drawing thread once a frame; never waits for the rules.
    /// nil input preserves the recorded benchmark's automatic player. A value,
    /// even with zero buttons, selects the player-controlled test-world rules.
    /// Returns true only when a batch consumed this input snapshot.
    @discardableResult func advance(now: Double, eye: SIMD3<Float>, yawDegrees: Float, dayHours: Float, mode: Int32, input: OWInput? = nil) -> Bool {
        guard !transferringState else { resetClock(); newEvents = []; return false }
        if last == 0 { last = now }
        accumulator += min(max(now - last, 0), 0.1); last = now
        shareLock.lock()
        let ready = !busy, rejected = sharedError != nil
        if ready { draws = sharedDraws; newEvents = sharedEvents; sharedEvents = []; statsSnapshot = sharedStats; lightSnapshot = sharedLight } else { newEvents = [] }
        shareLock.unlock()
        guard !rejected else { return false }
        let step = 1.0 / 60
        guard ready else { if accumulator > 4 * step { shareLock.lock(); sharedDroppedSteps += Int((accumulator - 4 * step) / step); shareLock.unlock(); accumulator = 4 * step }; return false }
        var k = 0; while accumulator >= step && k < 4 { accumulator -= step; k += 1 }
        if accumulator >= step { shareLock.lock(); sharedDroppedSteps += Int(accumulator / step); shareLock.unlock(); accumulator = accumulator.truncatingRemainder(dividingBy: step) }
        guard k > 0 else { return false }
        shareLock.lock(); busy = true; shareLock.unlock()
        var p = OWPlayer(eyeX: eye.x, eyeY: eye.y, eyeZ: eye.z, yawDeg: yawDegrees, dayHours: dayHours, onFoot: mode)
        rulesQueue.async { [self] in
            let t0 = CACurrentMediaTime()
            var completed = 0, failure: String?
            for _ in 0..<k {
                if var action = input {
                    if ow_step_input(world, &p, &action) != 0 { failure = String(cString: pg_error()); break }
                } else { ow_step(world, &p) }
                completed += 1
            }
            let n = Int(ow_draws(world, &buffer, Int32(buffer.count))); let d = Array(buffer[0..<n])
            let e = Int(ow_events(world, &eventBuffer, Int32(eventBuffer.count), &seq)); let ev = Array(eventBuffer[0..<e])
            var st = OWStats(); ow_stats(world, &st)
            var lights: [Int: SIMD2<Float>] = [:]; lights.reserveCapacity(n)
            for x in d { let q = SIMD3<Float>(x.x, x.y, x.z); let key = OpenWorld.lightKey(q); if lights[key] == nil { lights[key] = computeLight(q, key) } }
            let ms = (CACurrentMediaTime() - t0) * 1000
            shareLock.lock()
            sharedDraws = d; sharedEvents += ev; sharedStats = st; sharedLight = lights; sharedSteps += completed; sharedBatchMaxMs = max(sharedBatchMaxMs, ms); sharedError = failure; busy = false
            shareLock.unlock()
        }
        return true
    }

    /// The statistics as of the last finished batch of steps.
    func stats() -> OWStats { shareLock.lock(); defer { shareLock.unlock() }; return statsSnapshot.ticks > 0 ? statsSnapshot : sharedStats }

    static func lightKey(_ p: SIMD3<Float>) -> Int { Int((p.x / 39.37).rounded(.down)) &+ 100_000 &* Int((p.y / 39.37).rounded(.down)) }

    /// Sun visibility (a ray to the sun through the level's triangles) and open sky at a place: worked out on the rules thread
    /// for every drawn thing (cached per metre), read here. A place not worked out yet gets full light for a frame.
    func light(_ p: SIMD3<Float>) -> SIMD2<Float> { lightSnapshot[OpenWorld.lightKey(p)] ?? SIMD2<Float>(1, 1) }

    private func computeLight(_ p: SIMD3<Float>, _ k: Int) -> SIMD2<Float> {      // rules thread only (the ray grid is not shared)
        if let hit = lightCache[k] { return hit }
        let o = p + SIMD3<Float>(0, 0, 50)
        let sun: Float = ow_clear(world, o.x, o.y, o.z, toSun.x, toSun.y, toSun.z, 6000) != 0 ? 1 : 0
        let up: Float = ow_clear(world, o.x, o.y, o.z, 0, 0, 1, 1500) != 0 ? 1 : 0.55
        let r = SIMD2<Float>(sun, up); if lightCache.count > 200_000 { lightCache.removeAll() }; lightCache[k] = r; return r
    }
}

/// The day and the weather over the 5-minute ride: 08:00 to 23:00, a storm with rain and lightning from 1:20 to 2:30, mist at
/// dusk, night in the village at the end. All multipliers apply to the baked daylight (stored views and skins alike).
struct Atmosphere {
    var hours: Float = 12; var sunMul = SIMD3<Float>(1, 1, 1); var skyMul = SIMD3<Float>(1, 1, 1); var glow: Float = 0
    var sky = SIMD3<Float>(0.62, 0.74, 0.88)            // horizon colour as shown on screen
    var fogDensity: Float = 1.0 / 90_000; var rain: Float = 0; var wind: Float = 0.35; var flash: Float = 0; var wet: Float = 0; var storm: Float = 0
    var weather: String = "clear"
    var fogLinear: SIMD3<Float> { sky * sky }

    static func mixv(_ a: SIMD3<Float>, _ b: SIMD3<Float>, _ t: Float) -> SIMD3<Float> { a + (b - a) * max(0, min(1, t)) }
    static func ramp(_ x: Float, _ a: Float, _ b: Float) -> Float { max(0, min(1, (x - a) / (b - a))) }

    static func at(_ t: Double) -> Atmosphere {
        var a = Atmosphere(); let s = Float(t)
        a.hours = 8 + 15 * min(max(s, 0), 303) / 300
        let h = a.hours
        // sun: full by day, red and low from 17:00, gone by 20:00; sky light dims to night by 21:00
        let sunset = ramp(h, 17, 19.2), down = ramp(h, 19.2, 20.0), dusk = ramp(h, 18.8, 21.0)
        a.sunMul = mixv(SIMD3(1, 1, 1), SIMD3(1.0, 0.58, 0.32), sunset) * (1 - down)
        a.skyMul = mixv(mixv(SIMD3(1, 1, 1), SIMD3(0.78, 0.62, 0.72), ramp(h, 17.5, 19.5)), SIMD3(0.07, 0.09, 0.16), dusk)
        a.glow = ramp(h, 18.6, 20.4) * 1.1
        a.sky = mixv(mixv(mixv(SIMD3(0.62, 0.74, 0.88), SIMD3(0.92, 0.58, 0.40), ramp(h, 17.4, 19.0)), SIMD3(0.24, 0.20, 0.34), ramp(h, 19.0, 20.2)), SIMD3(0.025, 0.035, 0.07), ramp(h, 20.2, 21.2))
        // storm: clouds come in from 1:00, rain 1:20 to 2:30, gone by 2:50
        let storm = min(ramp(s, 60, 80), 1 - ramp(s, 150, 170)); a.storm = storm
        a.sunMul *= 1 - 0.82 * storm; a.skyMul = mixv(a.skyMul, a.skyMul * SIMD3(0.62, 0.66, 0.72), storm)
        a.sky = mixv(a.sky, SIMD3(0.40, 0.43, 0.48), storm)
        a.rain = min(ramp(s, 78, 90), 1 - ramp(s, 145, 158)); a.wind = 0.35 + 1.3 * storm
        a.wet = max(a.rain, storm > 0 ? 0 : 1 - ramp(s, 170, 215)) * (s > 80 ? 1 : 0)
        // lightning: a strike every 5-11 s while it rains, fading in a quarter of a second
        if a.rain > 0.3 { var k = 0.0; var strike = 82.0; while strike <= t { k = strike; strike += 5 + 6 * abs(sin(strike * 12.9898)) }; a.flash = Float(exp(-(t - k) * 9)) * (t - k < 0.6 ? 1 : 0) }
        a.sky += SIMD3(repeating: a.flash * 0.5)
        // fog: light haze; thick in the storm; mist at dusk; thin at night
        var fog: Float = 1.0 / 90_000
        fog = fog + (1.0 / 14_000 - fog) * storm
        fog = max(fog, (1.0 / 26_000) * min(ramp(h, 18.4, 19.4), 1 - ramp(h, 21.0, 22.0)))
        fog = max(fog, (1.0 / 45_000) * ramp(h, 21.0, 21.6))
        a.fogDensity = fog
        a.weather = a.rain > 0.05 ? (a.flash > 0.05 ? "storm, lightning" : "rain") : storm > 0.05 ? "clouds" : (h > 18.4 && h < 21.5 ? "mist" : (h >= 21.5 ? "night" : "clear"))
        return a
    }

    var cellUniform: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>) {
        (SIMD4(sunMul, wind), SIMD4(skyMul, glow), SIMD4(fogLinear, fogDensity), .zero, SIMD4(wet, flash, 1, 0))
    }
    var actorLight: ActorLight { ActorLight(sunMul: SIMD4(sunMul, 0), skyMul: SIMD4(skyMul + SIMD3(repeating: flash * 0.6), 0), fog: SIMD4(fogLinear, fogDensity), eye: .zero) }
    var clearColour: MTLClearColor { MTLClearColor(red: Double(sky.x), green: Double(sky.y), blue: Double(sky.z), alpha: 1) }
}

// MARK: - Particles: fire, smoke, rain, sparks, blood, sword arcs, Aard blasts, bolts, birds

struct ParticleGPU { var pos: SIMD4<Float>; var axis: SIMD4<Float>; var colour: SIMD4<Float>; var misc: SIMD4<Float> }
struct ParticleUniforms { var vp: simd_float4x4; var right: SIMD4<Float>; var up: SIMD4<Float>; var eye: SIMD4<Float>; var fog: SIMD4<Float> }

final class ParticleRenderer {
    enum Kind: Int { case fire = 0, smoke = 1, streak = 2, spark = 3, blood = 4, bird = 5, dust = 6, arc = 7 }
    struct Pt { var p: SIMD3<Float>; var v: SIMD3<Float>; var age: Float; var life: Float; var size: Float; var grow: Float; var kind: Kind; var colour: SIMD4<Float>; var seed: Float; var gravity: Float; var drag: Float; var axis = SIMD3<Float>(0, 0, 0) }
    let device: MTLDevice
    private let library: MTLLibrary; private var pipelines: [String: MTLRenderPipelineState] = [:]; private let depthState: MTLDepthStencilState
    private var rings: [MTLBuffer] = []; private var ring = 0; let capacity = 8000
    private var pts: [Pt] = []; private var rain: [SIMD3<Float>] = []; private var seen: [Int: Double] = [:]
    private var flocks: [(anchor: SIMD3<Float>, phase: Float)] = []
    private var rng: UInt64 = 0x9E3779B97F4A7C15
    private var oneOff: [ParticleGPU] = []
    private(set) var lastDrawn = 0
    private var emitCarry: [Int: Float] = [:]

    init(device: MTLDevice) throws {
        self.device = device
        library = try device.makeLibrary(source: particleShaderSource, options: nil)
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .less; dd.isDepthWriteEnabled = false
        guard let ds = device.makeDepthStencilState(descriptor: dd) else { throw PackError(description: "particle depth state") }
        depthState = ds
        for _ in 0..<3 { guard let b = device.makeBuffer(length: capacity * MemoryLayout<ParticleGPU>.stride, options: .storageModeShared) else { throw PackError(description: "particle buffer") }; rings.append(b) }
    }

    private func rand() -> Float { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return Float(rng >> 40) / Float(1 << 24) }
    private func r(_ a: Float, _ b: Float) -> Float { a + (b - a) * rand() }
    private func spread() -> SIMD3<Float> { SIMD3(r(-1, 1), r(-1, 1), r(-1, 1)) }
    /// Emit `rate` a second from a source, carrying the fraction over frames.
    private func count(_ key: Int, rate: Float, dt: Float) -> Int { let c = (emitCarry[key] ?? 0) + rate * dt; let n = Int(c); emitCarry[key] = c - Float(n); return n }
    private func once(_ kind: Int, _ d: PGDraw, now: Double) -> Bool {
        let key = kind &+ 31 &* Int(d.x / 4) &+ 1_000_003 &* Int(d.y / 4) &+ 7919 &* Int(d.z / 4)
        if seen[key] != nil { return false }; seen[key] = now; return true
    }
    private func add(_ p: Pt) { if pts.count < capacity - 600 { pts.append(p) } }
    private func fire(_ at: SIMD3<Float>, size: Float, up: Float = 55) {
        add(Pt(p: at + SIMD3(r(-8, 8), r(-8, 8), r(0, 6)), v: SIMD3(r(-10, 10), r(-10, 10), r(up * 0.7, up * 1.3)), age: 0, life: r(0.45, 0.85), size: size * r(0.8, 1.2), grow: -size * 0.4, kind: .fire, colour: SIMD4(1, 1, 1, 1), seed: rand(), gravity: 0, drag: 0.5))
    }
    private func smoke(_ at: SIMD3<Float>, size: Float, life: Float, alpha: Float, wind: SIMD3<Float>, shade: SIMD3<Float>) {
        add(Pt(p: at + spread() * 6, v: SIMD3(0, 0, r(35, 55)) + wind, age: 0, life: life * r(0.8, 1.2), size: size, grow: size * 3.2 / life, kind: .smoke, colour: SIMD4(shade * r(0.85, 1.1), alpha), seed: rand(), gravity: 0, drag: 0.2))
    }

    /// Advance and emit for one frame. draws: the rules' list (fire, flashes, impacts, bolts); fires and chimneys: the level's own.
    func update(dt: Float, now: Double, time: Float, eye: SIMD3<Float>, atmo: Atmosphere, draws: [PGDraw], fires: [SIMD3<Float>], chimneys: [SIMD3<Float>]) {
        let wind = SIMD3<Float>(1, 0.4, 0) * atmo.wind * 45
        let shade = simd_clamp(atmo.skyMul * 0.42 + atmo.sunMul * 0.12, SIMD3(repeating: 0.03), SIMD3(repeating: 0.75))
        if seen.count > 400 { seen = seen.filter { now - $0.value < 2 } }
        // the level's fires and chimneys near the player
        for (i, f) in fires.enumerated() where simd_length(f - eye) < 6000 {
            for _ in 0..<count(i, rate: 34, dt: dt) { fire(f, size: 13) }
            for _ in 0..<count(10_000 + i, rate: 5, dt: dt) { smoke(f + SIMD3(0, 0, 40), size: 14, life: 4, alpha: 0.3, wind: wind, shade: shade) }
        }
        for (i, c) in chimneys.enumerated() where simd_length(c - eye) < 4800 {
            for _ in 0..<count(20_000 + i, rate: 1.6, dt: dt) { smoke(c, size: 18, life: 6, alpha: 0.22, wind: wind, shade: shade) }
        }
        // burning people, animals and stores, signs, sword arcs, hits
        oneOff.removeAll(keepingCapacity: true)
        for d in draws {
            let p = SIMD3<Float>(d.x, d.y, d.z)
            switch d.kind {
            case Int32(PG_FIRE):
                if d.variant == 2 || d.variant == 3 {
                    if d.time < 0.05, once(PG_FIRE, d, now: now) {
                        let y = d.yaw * .pi / 180; let big = d.variant == 3
                        for _ in 0..<(big ? 220 : 70) { let a = y + r(-0.32, 0.32); let s = big ? r(650, 1000) : r(380, 620)
                            add(Pt(p: p + SIMD3(cos(y), sin(y), 0) * 30, v: SIMD3(cos(a) * s, sin(a) * s, big ? r(-260, 20) : r(-30, 60)), age: 0, life: r(0.45, big ? 1.0 : 0.75), size: big ? r(22, 34) : r(12, 18), grow: big ? 40 : 22, kind: .fire, colour: SIMD4(1, 1, 1, 1.2), seed: rand(), gravity: 0, drag: 1.6)) }
                        if big { for _ in 0..<40 { smoke(p + SIMD3(cos(y), sin(y), 0) * r(100, 500), size: 30, life: 3, alpha: 0.35, wind: wind, shade: shade * 0.5) } }
                    }
                } else {
                    let key = 30_000 + Int(d.x / 16) &* 7 &+ Int(d.y / 16) &* 13
                    for _ in 0..<count(key, rate: 26 * max(d.extra, 0.3), dt: dt) { fire(p, size: d.variant == 1 ? 15 : 11, up: 70) }
                    for _ in 0..<count(key + 1, rate: 4, dt: dt) { smoke(p + SIMD3(0, 0, 30), size: 12, life: 3, alpha: 0.28, wind: wind, shade: shade * 0.6) }
                }
            case Int32(PG_BLAST):
                if d.time < 0.05, once(PG_BLAST, d, now: now) {
                    let y = d.yaw * .pi / 180; let ring = d.variant == 1          // the boss's stomp: a full ring of dust and debris
                    if ring { for _ in 0..<160 { let a = r(0, 6.283); let s = r(500, 900)
                        add(Pt(p: p + SIMD3(cos(a), sin(a), 0) * 60, v: SIMD3(cos(a) * s, sin(a) * s, r(40, 260)), age: 0, life: r(0.8, 1.4), size: r(22, 40), grow: 80, kind: .dust, colour: SIMD4(SIMD3(0.5, 0.46, 0.4) * (shade * 1.6), 0.45), seed: rand(), gravity: 200, drag: 1.8)) }
                        for _ in 0..<40 { add(Pt(p: p, v: spread() * 500 + SIMD3(0, 0, 500), age: 0, life: 1.2, size: r(3, 7), grow: 0, kind: .blood, colour: SIMD4(0.3, 0.28, 0.25, 1), seed: rand(), gravity: 386, drag: 0.2)) } }
                    for _ in 0..<(ring ? 0 : 55) { let a = y + r(-0.6, 0.6); let s = r(300, 520)
                        add(Pt(p: p + SIMD3(0, 0, r(-40, 10)), v: SIMD3(cos(a) * s, sin(a) * s, r(0, 60)), age: 0, life: r(0.6, 1.0), size: r(14, 24), grow: 60, kind: .dust, colour: SIMD4(SIMD3(0.62, 0.6, 0.57) * (shade * 1.6), 0.38), seed: rand(), gravity: 0, drag: 2.5)) }
                    add(Pt(p: p + SIMD3(cos(y), sin(y), 0) * 60, v: SIMD3(cos(y), sin(y), 0) * 300, age: 0, life: 0.4, size: 30, grow: 500, kind: .dust, colour: SIMD4(0.8, 0.85, 1.0, 0.22), seed: rand(), gravity: 0, drag: 1))
                }
            case Int32(PG_SLASH):
                if d.time < 0.05, once(PG_SLASH, d, now: now) {
                    let y = d.yaw * .pi / 180; let side = SIMD3<Float>(-sin(y), cos(y), 0)
                    var q = Pt(p: p + SIMD3(cos(y), sin(y), 0) * 30, v: SIMD3(cos(y), sin(y), 0) * 60, age: 0, life: 0.2, size: 3, grow: 0, kind: .arc, colour: SIMD4(0.75, 0.85, 1.0, 0.9), seed: rand(), gravity: 0, drag: 0)
                    q.axis = side * 70 + SIMD3(0, 0, r(-30, 30)); add(q)
                }
            case Int32(PG_IMPACT):
                if d.extra < 0.05, once(PG_IMPACT, d, now: now) {
                    if d.variant == 3 { for _ in 0..<14 { add(Pt(p: p, v: spread() * 320 + SIMD3(0, 0, 120), age: 0, life: r(0.2, 0.4), size: r(1.2, 2.4), grow: 0, kind: .spark, colour: SIMD4(1, 0.8, 0.4, 1.4), seed: rand(), gravity: 386, drag: 0.5)) } }
                    else if d.variant == 1 || d.variant == 2 { for _ in 0..<10 { add(Pt(p: p, v: spread() * 140 + SIMD3(0, 0, 80), age: 0, life: r(0.35, 0.6), size: r(1.8, 3.5), grow: 0, kind: .blood, colour: SIMD4(0.42, 0.03, 0.02, 0.9), seed: rand(), gravity: 386, drag: 0.3)) } }
                    else { for _ in 0..<4 { add(Pt(p: p, v: spread() * 40 + SIMD3(0, 0, 30), age: 0, life: 0.6, size: 6, grow: 40, kind: .dust, colour: SIMD4(SIMD3(0.55, 0.5, 0.44) * (shade * 1.6), 0.4), seed: rand(), gravity: 0, drag: 1)) } }
                }
            case Int32(PG_TRACER):
                let b = SIMD3<Float>(d.ex, d.ey, d.ez); let seg = b - p; let l = simd_length(seg); if l < 1 { continue }
                let at = p + seg * min(d.extra / 0.12, 1)
                oneOff.append(ParticleGPU(pos: SIMD4(at, 0.7), axis: SIMD4(seg / l * 36, Float(Kind.streak.rawValue)), colour: SIMD4(0.3, 0.22, 0.14, 1), misc: SIMD4(0, 0, 0, 0)))
            default: continue
            }
        }
        // move and age
        var i = 0
        while i < pts.count {
            pts[i].age += dt
            if pts[i].age >= pts[i].life { pts[i] = pts[pts.count - 1]; pts.removeLast(); continue }
            pts[i].v.z -= pts[i].gravity * dt; pts[i].v *= max(0, 1 - pts[i].drag * dt); pts[i].p += pts[i].v * dt; pts[i].size = max(0.5, pts[i].size + pts[i].grow * dt)
            i += 1
        }
        // rain round the camera
        let want = Int(atmo.rain * 2600)
        while rain.count < want { rain.append(eye + SIMD3(r(-1000, 1000), r(-1000, 1000), r(-150, 750))) }
        if rain.count > want { rain.removeLast(rain.count - want) }
        let fall = SIMD3<Float>(wind.x * 1.6, wind.y * 1.6, -380)
        for k in 0..<rain.count {
            var q = rain[k] + fall * dt
            if q.z < eye.z - 150 || abs(q.x - eye.x) > 1000 || abs(q.y - eye.y) > 1000 { q = eye + SIMD3(r(-1000, 1000), r(-1000, 1000), r(500, 750)) }
            rain[k] = q
        }
        // crows over the land by day: three flocks ahead of the player
        if atmo.hours < 19.6 {
            while flocks.count < 3 { flocks.append((anchor: eye + SIMD3(r(-3000, 3000), r(-3000, 3000), r(900, 1500)), phase: rand() * 6)) }
            for k in 0..<flocks.count where simd_length(SIMD2(flocks[k].anchor.x - eye.x, flocks[k].anchor.y - eye.y)) > 5000 { flocks[k].anchor = eye + SIMD3(r(-3500, 3500), r(-3500, 3500), r(900, 1500)) }
        } else { flocks.removeAll() }
        _ = time
    }

    private func pipeline(_ format: MTLPixelFormat, additive: Bool) throws -> MTLRenderPipelineState {
        let key = "\(format.rawValue)-\(additive)"; if let p = pipelines[key] { return p }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: "p_vertex"); d.fragmentFunction = library.makeFunction(name: "p_fragment")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        let c = d.colorAttachments[0]!; c.isBlendingEnabled = true
        if additive { c.sourceRGBBlendFactor = .one; c.destinationRGBBlendFactor = .one; c.sourceAlphaBlendFactor = .zero; c.destinationAlphaBlendFactor = .one }
        else { c.sourceRGBBlendFactor = .sourceAlpha; c.destinationRGBBlendFactor = .oneMinusSourceAlpha; c.sourceAlphaBlendFactor = .zero; c.destinationAlphaBlendFactor = .one }
        let p = try device.makeRenderPipelineState(descriptor: d); pipelines[key] = p; return p
    }

    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, right: SIMD3<Float>, up: SIMD3<Float>, time: Float, atmo: Atmosphere, format: MTLPixelFormat) {
        guard let alpha = try? pipeline(format, additive: false), let add = try? pipeline(format, additive: true) else { return }
        let buffer = rings[ring]; ring = (ring + 1) % rings.count
        let out = buffer.contents().bindMemory(to: ParticleGPU.self, capacity: capacity); var n = 0
        func put(_ g: ParticleGPU) { if n < capacity { out[n] = g; n += 1 } }
        // alpha-blended first: smoke, dust, rain, blood, bolts, birds
        for q in pts where q.kind != .fire && q.kind != .spark && q.kind != .arc {
            let f = q.age / q.life; var c = q.colour
            if q.kind == .smoke || q.kind == .dust { c.w *= min(1, q.age * 4) * (1 - f) }
            put(ParticleGPU(pos: SIMD4(q.p, q.size), axis: SIMD4(q.axis, Float(q.kind.rawValue)), colour: c, misc: SIMD4(f, q.seed, 0, 0)))
        }
        let rainColour = SIMD4<Float>(simd_clamp(atmo.skyMul * 0.7 + SIMD3(repeating: atmo.flash), SIMD3(repeating: 0.2), SIMD3(repeating: 1)), 0.26)
        let fall = simd_normalize(SIMD3<Float>(atmo.wind * 72, atmo.wind * 29, -380)) * 34
        for q in rain { put(ParticleGPU(pos: SIMD4(q, 0.32), axis: SIMD4(fall, Float(Kind.streak.rawValue)), colour: rainColour, misc: .zero)) }
        for g in oneOff { put(g) }
        for (k, f) in flocks.enumerated() {
            for b in 0..<10 {
                let a = time * (0.35 + 0.05 * Float(b % 3)) + Float(b) * 0.63 + f.phase; let rad: Float = 500 + 45 * Float(b)
                let p = f.anchor + SIMD3(cos(a) * rad, sin(a) * rad * 0.8, 60 * sin(a * 2 + Float(b)))
                put(ParticleGPU(pos: SIMD4(p, 11), axis: SIMD4(0, 0, 0, Float(Kind.bird.rawValue)), colour: SIMD4(0.07, 0.07, 0.08, 1), misc: SIMD4(0, Float(k * 10 + b), sin(time * 13 + Float(b) * 1.7), 0)))
            }
        }
        let alphaCount = n
        for q in pts where q.kind == .fire || q.kind == .spark || q.kind == .arc {
            put(ParticleGPU(pos: SIMD4(q.p, q.size), axis: SIMD4(q.axis, Float(q.kind.rawValue)), colour: q.colour, misc: SIMD4(q.age / q.life, q.seed, 0, 0)))
        }
        lastDrawn = n; if n == 0 { return }
        var u = ParticleUniforms(vp: vp, right: SIMD4(right, 0), up: SIMD4(up, 0), eye: SIMD4(eye, time), fog: SIMD4(atmo.sky, atmo.fogDensity))
        enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        enc.setVertexBuffer(buffer, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<ParticleUniforms>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<ParticleUniforms>.stride, index: 1)
        if alphaCount > 0 { enc.setRenderPipelineState(alpha); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: alphaCount, baseInstance: 0) }
        if n > alphaCount { enc.setRenderPipelineState(add); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: n - alphaCount, baseInstance: alphaCount) }
    }
}

let particleShaderSource = """
#include <metal_stdlib>
using namespace metal;
struct P { float4 pos; float4 axis; float4 colour; float4 misc; };
struct U { float4x4 vp; float4 right; float4 up; float4 eye; float4 fog; };
struct O { float4 position [[position]]; float2 uv; float4 colour; float4 misc; float kind; float fogf; };
constant float2 C[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
vertex O p_vertex(uint vid [[vertex_id]], uint iid [[instance_id]], const device P *ps [[buffer(0)]], constant U &u [[buffer(1)]]) {
    P p = ps[iid]; float2 c = C[vid]; float3 w; float3 ax = p.axis.xyz;
    // Close to the camera a puff would cover the screen many times over (the boss's fire breath, the stomp's dust): its size is
    // held to a third of the view's height at its distance, and it fades out within the last 2 m, so the GPU stays in budget.
    float dist = length(p.pos.xyz - u.eye.xyz); float nearFade = smoothstep(30.0, 90.0, dist); float sz = min(p.pos.w, dist * 0.18) * nearFade;
    if (length(ax) > 0.001) { float3 toEye = normalize(u.eye.xyz - p.pos.xyz); float3 side = cross(ax, toEye); float sl = length(side); side = sl > 1e-4 ? side / sl : float3(1, 0, 0); w = p.pos.xyz + ax * (c.y * 0.5) + side * (c.x * sz); }
    else w = p.pos.xyz + (u.right.xyz * c.x + u.up.xyz * c.y) * sz;
    O o; o.position = u.vp * float4(w, 1.0); o.uv = c; o.colour = p.colour; o.colour.a *= nearFade; o.misc = p.misc; o.kind = p.axis.w;
    o.fogf = 1.0 - exp(-length(w - u.eye.xyz) * u.fog.w); return o;
}
static float hash2(float2 p) { return fract(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
static float vnoise(float2 p) { float2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash2(i), hash2(i + float2(1, 0)), f.x), mix(hash2(i + float2(0, 1)), hash2(i + float2(1, 1)), f.x), f.y); }
fragment float4 p_fragment(O i [[stage_in]], constant U &u [[buffer(1)]]) {
    float2 q = i.uv; float r = length(q); int k = int(i.kind + 0.5); float age = i.misc.x, seed = i.misc.y, t = u.eye.w;
    if (k == 0) {
        float n = vnoise(q * 2.5 + float2(seed * 7.0, -t * 3.0 - seed * 3.0));
        float shape = 1.0 - length(q * float2(1.2, 0.75) + float2(0.0, 0.25)) - 0.45 * n * (q.y + 1.0) * 0.5;
        float a = smoothstep(0.0, 0.45, shape) * (1.0 - age);
        if (a * i.colour.a < 0.003) discard_fragment();
        float3 col = mix(float3(1.0, 0.22, 0.03), float3(1.0, 0.86, 0.48), smoothstep(0.2, 0.75, shape));
        return float4(col * a * i.colour.a * (1.0 - i.fogf), 1.0);
    }
    if (k == 3 || k == 7) { float a = (k == 7 ? (1.0 - abs(q.x)) * (1.0 - q.y * q.y) : smoothstep(1.0, 0.0, r)) * i.colour.a * (1.0 - age); return float4(i.colour.rgb * a * (1.0 - i.fogf), 1.0); }
    float a;
    if (k == 1 || k == 6) { float n = vnoise(q * 1.7 + seed * 5.0); a = smoothstep(1.0, 0.2, r + 0.35 * n) * i.colour.a; }
    else if (k == 2) a = (1.0 - abs(q.x)) * i.colour.a;
    else if (k == 4) a = smoothstep(1.0, 0.6, r) * i.colour.a;
    else { float flap = i.misc.z; float wing = abs(q.y - flap * (abs(q.x) - 0.2) * 0.9 + 0.15 * abs(q.x)); a = ((wing < 0.16 && abs(q.x) < 0.95) || r < 0.2) ? i.colour.a : 0.0; }
    if (a < 0.003) discard_fragment();
    return float4(mix(i.colour.rgb, u.fog.rgb, i.fogf), a);
}
"""

// MARK: - Sound: synthesized at start, played in 3D round the listener (AVAudioEngine, HRTF)

final class OWSound {
    private let engine = AVAudioEngine(); private let env = AVAudioEnvironmentNode()
    private let mono = AVAudioFormat(standardFormatWithSampleRate: 44100, channels: 1)!
    private var shots: [AVAudioPlayerNode] = []; private var nextShot = 0
    private var loops: [String: AVAudioPlayerNode] = [:]; private var buffers: [String: AVAudioPCMBuffer] = [:]
    private(set) var played = 0; private(set) var running = false; private(set) var error = ""
    private var seed: UInt32 = 12345
    private var thunderAt: [Double] = []

    init() {
        do { try AVAudioSession.sharedInstance().setCategory(.playback, options: [.mixWithOthers]); try AVAudioSession.sharedInstance().setActive(true) } catch { self.error = "session: \(error)" }
        synthesize()
        engine.attach(env); engine.connect(env, to: engine.mainMixerNode, format: nil)
        env.distanceAttenuationParameters.referenceDistance = 3; env.distanceAttenuationParameters.maximumDistance = 150; env.distanceAttenuationParameters.rolloffFactor = 1.1
        for _ in 0..<16 { let n = AVAudioPlayerNode(); engine.attach(n); engine.connect(n, to: env, format: mono); n.renderingAlgorithm = .HRTF; shots.append(n) }
        for (name, spatial) in [("wind", false), ("rain", false), ("gallop", false), ("steps", false), ("music", false), ("crowd", true), ("fire", true), ("cart", true)] {
            let n = AVAudioPlayerNode(); engine.attach(n); engine.connect(n, to: spatial ? env : engine.mainMixerNode, format: mono)
            if spatial { n.renderingAlgorithm = .HRTF }
            n.volume = 0; loops[name] = n
        }
        do {
            try engine.start(); running = true
            for (name, n) in loops { if let b = buffers[name] { n.scheduleBuffer(b, at: nil, options: .loops); n.play() } }
            for n in shots { n.play() }                 // one-shot voices keep running; a new sound interrupts the old one (no stop() on the main thread)
        } catch { self.error = "engine: \(error)" }
    }

    // -- synthesis ---------------------------------------------------------------------------------------------------------
    private func noise() -> Float { seed = seed &* 1664525 &+ 1013904223; return Float(seed >> 8) / Float(1 << 23) - 1 }
    private func make(_ name: String, _ seconds: Double, _ f: (Int, Float) -> Float) {
        let n = Int(seconds * 44100); guard let b = AVAudioPCMBuffer(pcmFormat: mono, frameCapacity: AVAudioFrameCount(n)) else { return }
        b.frameLength = AVAudioFrameCount(n); let p = b.floatChannelData![0]
        for i in 0..<n { p[i] = max(-1, min(1, f(i, Float(i) / 44100))) }
        if name == "wind" || name == "rain" || name == "crowd" || name == "fire" || name == "music" {         // loops: fade the seam
            let x = min(4410, n / 4); for i in 0..<x { let w = Float(i) / Float(x); p[i] = p[i] * w + p[n - x + i] * (1 - w) }
            b.frameLength = AVAudioFrameCount(n - x)
        }
        buffers[name] = b
    }
    private func synthesize() {
        let tau: Float = 2 * .pi; var lp: Float = 0, lp2: Float = 0, hp: Float = 0, last: Float = 0
        make("swing", 0.3) { _, t in lp += (self.noise() - lp) * (0.05 + 0.5 * t); return lp * pow(sin(.pi * t / 0.3), 2) * 1.6 }
        make("clash", 0.7) { _, t in
            var s: Float = 0; let fs: [Float] = [1870, 2730, 3950, 5310]
            for k in 0..<4 { s += sin(tau * fs[k] * t) * exp(-t * 6 / Float(k + 1)) }
            let n: Float = self.noise() * exp(-t * 60) * 0.5; return s * 0.18 + n }
        make("hit", 0.3) { _, t in lp += (self.noise() - lp) * 0.15; let a: Float = sin(tau * 85 * t) * exp(-t * 18) * 0.8; return a + lp * exp(-t * 22) * 0.9 }
        make("bolt", 0.45) { _, t in let f: Float = 240 - 80 * t; let a: Float = sin(tau * f * t) * exp(-t * 9) * 0.45; let b: Float = self.noise() * exp(-t * 30) * 0.25; return a + b }
        make("igni", 0.9) { _, t in lp += (self.noise() - lp) * 0.25; let pop: Float = self.noise() > 0.995 ? 0.6 : 0; let env: Float = (1 - exp(-t * 20)) * exp(-t * 2.5); return (lp * 1.4 + pop) * env }
        make("aard", 1.0) { _, t in lp += (self.noise() - lp) * 0.04; let a: Float = sin(tau * 48 * t) * exp(-t * 4) * 0.8; return a + lp * exp(-t * 6) * 2.4 }
        make("death", 0.45) { _, t in let f: Float = 120 - 40 * t; let saw = 2 * (f * t - floor(f * t)) - 1; lp += (saw - lp) * 0.08; return lp * sin(.pi * t / 0.45) * 0.9 }
        make("scream", 0.9) { _, t in let f: Float = 700 + 60 * sin(tau * 6 * t); let saw = 2 * (f * t - floor(f * t)) - 1; lp += (saw - lp) * 0.2; return lp * sin(.pi * t / 0.9) * 0.5 }
        var howlPhase: Float = 0
        make("howl", 1.8) { _, t in
            let f: Float = 420 + 260 * sin(Float.pi * t / 1.8) + 8 * sin(tau * 5 * t); howlPhase += tau * f / 44100
            let env: Float = min(1, t / 0.3) * exp(-max(0, t - 1.2) * 5); return sin(howlPhase) * env * 0.4 }
        make("bite", 0.3) { _, t in lp += (self.noise() - lp) * 0.3; return lp * (0.5 + 0.5 * sin(tau * 32 * t)) * sin(.pi * t / 0.3) * 1.2 }
        make("bark", 0.4) { _, t in let b = t < 0.15 ? t : t - 0.2; let saw = 2 * (320 * b - floor(320 * b)) - 1; return (b >= 0 && b < 0.12) ? saw * exp(-b * 25) * 0.5 : 0 }
        make("thunder", 4.0) { _, t in
            lp += (self.noise() - lp) * 0.02; lp2 += (lp - lp2) * 0.05
            let crack: Float = self.noise() * exp(-t * 14) * 0.5; let env: Float = min(1, t / 0.05) * exp(-t * 0.8) * (0.7 + 0.3 * sin(t * 7)); return (lp2 * 6 + crack) * env }
        make("wind", 6.0) { _, t in lp += (self.noise() - lp) * 0.02; return lp * (2.2 + 1.2 * sin(tau * t / 6)) }
        make("rain", 3.0) { _, _ in let x = self.noise(); hp = 0.85 * (hp + x - last); last = x; return hp * 0.25 + (self.noise() > 0.997 ? self.noise() * 0.4 : 0) }
        make("gallop", 0.55) { _, t in
            var s: Float = 0; let starts: [Float] = [0, 0.11, 0.22]
            for o in starts where t >= o { let d: Float = t - o; s += sin(tau * 70 * d) * exp(-d * 35) }
            lp += (self.noise() - lp) * 0.3; return s * 0.7 + lp * s * 0.4 }
        make("steps", 0.7) { _, t in let b = t < 0.35 ? t : t - 0.35; lp += (self.noise() - lp) * 0.5; return lp * exp(-b * 30) * 0.6 }
        make("crowd", 4.0) { _, t in lp += (self.noise() - lp) * 0.3; lp2 += (lp - lp2) * 0.3; let m: Float = 0.6 + 0.4 * sin(tau * 3.1 * t) * sin(tau * 1.7 * t + 1); return (lp - lp2) * m * 1.5 }
        make("fire", 3.0) { _, _ in lp += (self.noise() - lp) * 0.1; return lp * 0.5 + (self.noise() > 0.996 ? self.noise() * 0.7 : 0) }
        make("cart", 1.6) { _, t in
            let b: Float = t.truncatingRemainder(dividingBy: 0.8), c: Float = t.truncatingRemainder(dividingBy: 0.4)
            let creak: Float = sin(tau * 380 * b) * exp(-b * 12) * 0.12; let hoof: Float = sin(tau * 60 * t) * exp(-c * 30) * 0.4; return creak + hoof }
        make("music", 16.0) { _, t in
            let chord: [Float] = t.truncatingRemainder(dividingBy: 16) < 8 ? [110, 220, 261.6, 329.6] : [98, 196, 246.9, 293.7]
            var s: Float = 0; for f in chord { s += sin(tau * f * t) * 0.18 }
            let note: [Float] = [440, 523.3, 587.3, 659.3, 784, 659.3, 587.3, 523.3]; let k = Int(t / 2) % note.count; let nt = t.truncatingRemainder(dividingBy: 2)
            s += sin(tau * note[k] * t) * min(1, nt * 4) * exp(-nt * 1.2) * 0.22
            return s * (0.75 + 0.25 * sin(tau * t / 8))
        }
    }

    // -- playing -----------------------------------------------------------------------------------------------------------
    private func audio(_ p: SIMD3<Float>) -> AVAudio3DPoint { AVAudio3DPoint(x: p.x / 39.37, y: p.z / 39.37, z: -p.y / 39.37) }
    func play(_ name: String, at p: SIMD3<Float>, volume: Float) {
        guard running, let b = buffers[name] else { return }
        let n = shots[nextShot]; nextShot = (nextShot + 1) % shots.count
        n.position = audio(p); n.volume = volume; n.scheduleBuffer(b, at: nil, options: .interrupts, completionHandler: nil); played += 1
    }

    /// Once a frame: listener, loop volumes from what is round the player, and the events of the rules' last steps.
    func update(now: Double, eye: SIMD3<Float>, forward: SIMD3<Float>, atmo: Atmosphere, speed: Float, mode: Int32, events: [OWEvent], draws: [PGDraw], fires: [SIMD3<Float>]) {
        guard running else { return }
        env.listenerPosition = audio(eye)
        env.listenerVectorOrientation = AVAudio3DVectorOrientation(forward: AVAudio3DVector(x: forward.x, y: forward.z, z: -forward.y), up: AVAudio3DVector(x: 0, y: 1, z: 0))
        loops["wind"]?.volume = (mode == 2 ? 0.45 : 0.05) + 0.25 * atmo.wind / 1.65
        loops["rain"]?.volume = 0.7 * atmo.rain
        loops["gallop"]?.volume = mode == 0 && speed > 250 ? 0.55 : 0
        loops["steps"]?.volume = mode == 1 && speed > 30 ? 0.5 : 0
        loops["music"]?.volume = 0.12
        var crowd = 0; var crowdAt = SIMD3<Float>(0, 0, 0); var cart: SIMD3<Float>?; var cartD: Float = 1e9
        for d in draws {
            let p = SIMD3<Float>(d.x, d.y, d.z)
            if d.kind == Int32(PG_HUMAN), d.team == 0, simd_length(p - eye) < 1200 { crowd += 1; crowdAt += p }
            if d.kind == Int32(PG_CAR) { let l = simd_length(p - eye); if l < cartD { cartD = l; cart = p } }
        }
        if let c = loops["crowd"] { c.volume = min(1, Float(crowd) / 25) * 0.8; if crowd > 0 { c.position = audio(crowdAt / Float(crowd)) } }
        if let c = loops["cart"] { c.volume = cart != nil ? 0.8 : 0; if let p = cart { c.position = audio(p) } }
        if let f = loops["fire"] { let near = fires.min { simd_length($0 - eye) < simd_length($1 - eye) }; if let n = near, simd_length(n - eye) < 2400 { f.volume = 0.9; f.position = audio(n) } else { f.volume = 0 } }
        // one-shots: the nearest few of this frame's events
        let names: [Int32: (String, Float)] = [Int32(OW_SWING): ("swing", 0.6), Int32(OW_CLASH): ("clash", 0.7), Int32(OW_HIT): ("hit", 0.8), Int32(OW_BOLT): ("bolt", 0.7), Int32(OW_IGNI): ("igni", 1.0),
                                               Int32(OW_AARD): ("aard", 1.0), Int32(OW_DEATH): ("death", 0.7), Int32(OW_HOWL): ("howl", 0.8), Int32(OW_BURN): ("igni", 0.6), Int32(OW_SCREAM): ("scream", 0.6),
                                               Int32(OW_BITE): ("bite", 0.7), Int32(OW_BARK): ("bark", 0.6)]
        let near = events.filter { simd_length(SIMD3($0.x, $0.y, $0.z) - eye) < 3200 }.sorted { simd_length(SIMD3($0.x, $0.y, $0.z) - eye) < simd_length(SIMD3($1.x, $1.y, $1.z) - eye) }
        for e in near.prefix(6) { if let s = names[e.type] { play(s.0, at: SIMD3(e.x, e.y, e.z), volume: s.1) } }
        // thunder follows the lightning by one to three seconds
        if atmo.flash > 0.9 { if thunderAt.isEmpty || now - (thunderAt.last ?? 0) > 3 { thunderAt.append(now + 1.0 + Double(abs(noise())) * 2) } }
        if let t = thunderAt.first, now >= t { thunderAt.removeFirst(); play("thunder", at: eye + forward * 2000 + SIMD3(0, 0, 1500), volume: 1.0) }
    }

    func pause() { engine.pause(); running = false }
    func resume() {
        guard !running else { return }
        do { try AVAudioSession.sharedInstance().setActive(true); try engine.start(); running = true; error = "" }
        catch { self.error = "resume: \(error)" }
    }
    func stop() { engine.stop(); running = false }
}

/// Memory the app holds right now (what iOS counts against it), in MB.
func appMemoryMB() -> Double {
    var info = task_vm_info_data_t(); var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
    let kr = withUnsafeMutablePointer(to: &info) { $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) { task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count) } }
    return kr == KERN_SUCCESS ? Double(info.phys_footprint) / 1_048_576 : -1
}
