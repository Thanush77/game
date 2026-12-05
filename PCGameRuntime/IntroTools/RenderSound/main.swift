// Renders the HALLOW "Maelstrom" soundtrack and haptic score from the HallowIntro
// timeline. The haptics are designed, not derived from the mix, in four voices:
// a rumble bed, a riser, one hit, and sparse sparkle; the sound shares their timing.
// Run from the repo root:
//   xcrun swiftc -O -target x86_64-apple-macos14 PCGameRuntime/App/HallowIntroScene.swift \
//     PCGameRuntime/App/HallowIntroHaptics.swift PCGameRuntime/IntroTools/RenderSound/main.swift \
//     -o /tmp/render_sound && /tmp/render_sound
// Writes HallowIntroSound.caf and HallowIntroHaptics.json into PCGameRuntime/Assets.xcassets.
import CoreGraphics
import CoreHaptics
import Foundation

let catalog = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
    .deletingLastPathComponent().appendingPathComponent("Assets.xcassets")
let sr = 48000.0
let I = HallowIntro.self
let screen = (w: 956.0, h: 440.0)
let length = I.end + 0.9
let count = Int(length * sr)
var dryL = [Float](repeating: 0, count: count), dryR = [Float](repeating: 0, count: count)
var sendL = [Float](repeating: 0, count: count), sendR = [Float](repeating: 0, count: count)
// Sounds inside the silent beat (the trigger click) bypass the silence gate.
var overL = [Float](repeating: 0, count: count), overR = [Float](repeating: 0, count: count)

var seed: UInt64 = 0x9E3779B97F4A7C15
func noise() -> Double {
    seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17
    return Double(seed % 2_000_001) / 1_000_000.0 - 1.0
}
func hash(_ n: Int) -> Double {
    let x = sin(Double(n) * 12.9898 + 78.233) * 43758.5453
    return x - floor(x)
}
func idx(_ t: Double) -> Int { Int(t * sr) }
func gains(_ pan: Double) -> (Double, Double) {
    let a = (min(max(pan, -1), 1) + 1) * .pi / 4
    return (cos(a), sin(a))
}
func put(_ i: Int, _ l: Double, _ r: Double, send: Double) {
    guard i >= 0 && i < count else { return }
    dryL[i] += Float(l); dryR[i] += Float(r)
    sendL[i] += Float(l * send); sendR[i] += Float(r * send)
}
func put(_ i: Int, _ v: Double, pan: Double = 0, send: Double = 0) {
    let (gl, gr) = gains(pan)
    put(i, v * gl, v * gr, send: send)
}
func panOf(x: Double) -> Double { (x / screen.w) * 2 - 1 }

struct SVF {
    var ic1 = 0.0, ic2 = 0.0
    mutating func band(_ x: Double, fc: Double, q: Double) -> Double {
        let g = tan(.pi * min(fc, sr * 0.45) / sr), k = 1 / q
        let a1 = 1 / (1 + g * (g + k)), a2 = g * a1, a3 = g * a2
        let v3 = x - ic2, v1 = a1 * ic1 + a2 * v3, v2 = ic2 + a2 * ic1 + a3 * v3
        ic1 = 2 * v1 - ic1; ic2 = 2 * v2 - ic2
        return v1
    }
    mutating func low(_ x: Double, fc: Double, q: Double) -> Double {
        let g = tan(.pi * min(fc, sr * 0.45) / sr), k = 1 / q
        let a1 = 1 / (1 + g * (g + k)), a2 = g * a1, a3 = g * a2
        let v3 = x - ic2, v1 = a1 * ic1 + a2 * v3, v2 = ic2 + a2 * ic1 + a3 * v3
        ic1 = 2 * v1 - ic1; ic2 = 2 * v2 - ic2
        return v2
    }
}
struct OnePole {
    var y = 0.0
    mutating func low(_ x: Double, fc: Double) -> Double { y += (1 - exp(-2 * .pi * fc / sr)) * (x - y); return y }
}

func ping(at t0: Double, freq: Double, amp: Double, decay: Double, pan: Double, send: Double,
          partials: [(Double, Double)] = [(1, 1), (2.76, 0.35), (5.4, 0.12)]) {
    let n = Int(decay * 6 * sr)
    for (ratio, weight) in partials {
        let f = freq * ratio, d = decay / sqrt(ratio)
        for j in 0..<n {
            let dt = Double(j) / sr
            put(idx(t0) + j, sin(2 * .pi * f * dt) * min(dt / 0.003, 1) * exp(-dt / d) * amp * weight, pan: pan, send: send)
        }
    }
}

/// Pitch-gliding sine blip from f0 toward f1.
func chirp(at t0: Double, from f0: Double, to f1: Double, glide: Double, decay: Double, amp: Double, pan: Double, send: Double) {
    var phase = 0.0
    for j in 0..<Int(decay * 7 * sr) {
        let dt = Double(j) / sr
        phase += 2 * .pi * (f1 + (f0 - f1) * exp(-dt / glide)) / sr
        put(idx(t0) + j, sin(phase) * min(dt / 0.002, 1) * exp(-dt / decay) * amp, pan: pan, send: send)
    }
}

/// Driven sine kick: the drive adds the harmonics a phone speaker can actually play.
func thump(at t0: Double, from f0: Double, to f1: Double, drop: Double, decay: Double, amp: Double, drive: Double, send: Double) {
    var phase = 0.0
    var lp = OnePole()
    for j in 0..<Int(decay * 6 * sr) {
        let dt = Double(j) / sr
        phase += 2 * .pi * (f1 + (f0 - f1) * exp(-dt / drop)) / sr
        let env = min(dt / 0.003, 1) * exp(-dt / decay)
        let knock = lp.low(noise(), fc: 420) * exp(-dt / 0.02) * 0.9
        put(idx(t0) + j, (tanh(drive * sin(phase)) / tanh(drive) + knock) * env * amp, send: send)
    }
}

func sweep(from t0: Double, duration: Double, fc0: Double, fc1: Double, q: Double, amp: Double,
           shape: Double, pan0: Double, pan1: Double, send: Double, width: Double = 1) {
    var fl = SVF(), fr = SVF()
    let n = Int(duration * sr)
    for j in 0..<n {
        let x = Double(j) / Double(n)
        let fc = fc0 * pow(fc1 / fc0, x)
        let env = pow(sin(.pi * x), shape) * amp * 1.4
        let (gl, gr) = gains(pan0 + (pan1 - pan0) * HallowEase.inOutCubic(x))
        let common = noise()
        let l = fl.band(common * (1 - width) + noise() * width, fc: fc, q: q)
        let r = fr.band(common * (1 - width) + noise() * width, fc: fc, q: q)
        put(idx(t0) + j, l * env * gl, r * env * gr, send: send)
    }
}

/// Additive saw voice pair (detuned) with a time-varying envelope.
func pad(_ f: Double, amp: Double, pan: Double, from t0: Double, to t1: Double, envelope: (Double) -> Double) {
    for detune in [-0.0035, 0.0035] {
        var phase = 6.28 * hash(Int(f * 10 + detune * 1e4))
        let freq = f * (1 + detune)
        let harmonics = max(1, min(9, Int(6500 / freq)))
        let weights = (1...harmonics).map { 1 / pow(Double($0), 1.45) }
        let step = 2 * .pi * freq / sr
        for j in 0..<(idx(t1) - idx(t0)) {
            let t = t0 + Double(j) / sr
            phase += step
            if phase > 2 * .pi { phase -= 2 * .pi }
            let e = envelope(t)
            guard e > 0.0005 else { continue }
            var s = 0.0
            for k in 0..<harmonics { s += sin(Double(k + 1) * phase) * weights[k] }
            put(idx(t0) + j, s * amp * e, pan: pan + detune * 60, send: 0.45)
        }
    }
}

/// Cinematic braam: detuned saw stack through a driven low-pass that slams open and closes.
func braam(at t0: Double, root: Double, duration: Double, amp: Double) {
    var fl = SVF(), fr = SVF()
    let voices: [(ratio: Double, detune: Double)] = [(1, -0.005), (1, 0.005), (1.5, -0.004), (1.5, 0.004),
                                                     (2, -0.003), (2, 0.003), (3, 0.002), (4, -0.002)]
    var phases = voices.indices.map { hash($0 + 40) }
    for j in 0..<Int(duration * sr) {
        let dt = Double(j) / sr
        var l = 0.0, r = 0.0
        for (k, v) in voices.enumerated() {
            phases[k] += root * v.ratio * (1 + v.detune) / sr
            if phases[k] >= 1 { phases[k] -= 1 }
            let saw = (2 * phases[k] - 1) / sqrt(v.ratio)
            if k % 2 == 0 { l += saw } else { r += saw }
        }
        let fc = 220 + 3000 * exp(-dt / 0.22) * min(dt / 0.015, 1)
        let env = min(dt / 0.01, 1) * exp(-dt / (duration * 0.32))
        put(idx(t0) + j, tanh(1.6 * fl.low(l, fc: fc, q: 1.2)) * env * amp, tanh(1.6 * fr.low(r, fc: fc, q: 1.2)) * env * amp, send: 0.35)
    }
}

let glass: [(Double, Double)] = [(1, 1), (2.32, 0.4), (4.25, 0.18), (6.8, 0.07)]

// MARK: The opening: a drop of light falls and lands in the pool, then rebounds.
sweep(from: I.fall, duration: I.impact - I.fall + 0.03, fc0: 2500, fc1: 9000, q: 4, amp: 0.02, shape: 2.5, pan0: 0.3, pan1: 0, send: 0.6)
chirp(at: I.impact, from: 700, to: 2300, glide: 0.012, decay: 0.05, amp: 0.22, pan: 0, send: 0.6)
chirp(at: I.impact, from: 1400, to: 4600, glide: 0.01, decay: 0.025, amp: 0.05, pan: 0, send: 0.6)
thump(at: I.impact, from: 140, to: 60, drop: 0.05, decay: 0.3, amp: 0.35, drive: 2.5, send: 0.4)
chirp(at: I.rebound, from: 1100, to: 3100, glide: 0.01, decay: 0.035, amp: 0.1, pan: 0.15, send: 0.7)
// The rings spreading: a soft wash that widens across the stereo field.
sweep(from: I.impact + 0.02, duration: 1.3, fc0: 5000, fc1: 1200, q: 1.2, amp: 0.035, shape: 0.6, pan0: 0, pan1: 0, send: 0.6)
sweep(from: I.impact + 0.05, duration: 1.2, fc0: 4200, fc1: 900, q: 1.2, amp: 0.025, shape: 0.6, pan0: -0.7, pan1: -0.9, send: 0.5)
sweep(from: I.impact + 0.05, duration: 1.2, fc0: 4400, fc1: 950, q: 1.2, amp: 0.025, shape: 0.6, pan0: 0.7, pan1: 0.9, send: 0.5)

/// 0...1 each time one of the three arms sweeps past, quickening with the vortex.
func armWave(_ t: Double) -> Double { 0.5 + 0.5 * cos(3 * I.armAngle(t)) }

// MARK: Rumble: a driven 55 Hz hum that swells with every passing arm.
do {
    var p = 0.0
    var air = SVF()
    for j in idx(I.impact)..<idx(I.silence) {
        let t = Double(j) / sr
        let rise = HallowEase.progress(t, I.spinUp, I.silence - I.spinUp)
        let env = HallowEase.smoother(HallowEase.progress(t, I.impact, 1.0)) * (0.3 + 0.7 * rise * rise)
        p += 2 * .pi * 55 / sr
        let hum = tanh(2.5 * (sin(p) + 0.5 * sin(2 * p + 0.3)))
        let wave = 0.75 + 0.35 * armWave(t) * I.vortex(t)
        let breath = air.band(noise(), fc: 300 + 900 * rise, q: 0.8) * 0.5
        put(j, (hum * 0.1 * wave + breath * 0.06) * env, send: 0.15)
    }
}

// MARK: Riser: an endless Shepard rise, and water whirling round with the arms, both accelerating.
do {
    let t0 = I.spinUp, t1 = I.silence
    var phases = [Double](repeating: 0, count: 6)
    var climb = 0.0
    var whirlL = SVF(), whirlR = SVF()
    for j in 0..<(idx(t1) - idx(t0)) {
        let t = t0 + Double(j) / sr
        let x = HallowEase.progress(t, t0, t1 - t0)
        climb += (0.12 + 1.5 * x * x * x) / sr
        var shepard = 0.0
        for v in 0..<6 {
            let pos = (Double(v) / 6 + climb).truncatingRemainder(dividingBy: 1)
            phases[v] += 2 * .pi * 110 * pow(2, pos * 5) / sr
            shepard += (sin(phases[v]) + 0.25 * sin(2 * phases[v])) * exp(-pow((pos - 0.5) / 0.2, 2))
        }
        let angle = I.armAngle(t)
        let fade = HallowEase.smoother(HallowEase.progress(t, t0, 0.6))
        let airLevel = (0.03 + 0.16 * pow(x, 2.5)) * fade * (0.55 + 0.45 * armWave(t))
        let fc = 600 + 4500 * x * x
        let l = whirlL.band(noise(), fc: fc, q: 1.3) * airLevel * (1 - 0.6 * cos(angle))
        let r = whirlR.band(noise(), fc: fc * 1.04, q: 1.3) * airLevel * (1 + 0.6 * cos(angle))
        let level = (0.01 + 0.085 * pow(x, 1.8)) * fade
        put(idx(t0) + j, shepard * level + l, shepard * level + r, send: 0.3)
    }
}
let glintNotes = [659.25, 783.99, 987.77, 1174.66, 1318.51]
for (n, at) in I.glints.enumerated() {
    ping(at: at, freq: glintNotes[n % glintNotes.count], amp: 0.026, decay: 0.45, pan: sin(Double(n) * 2.4) * 0.6, send: 0.7, partials: glass)
}
let train = I.ticks
for (n, at) in train.enumerated() {
    let x = Double(n) / Double(max(train.count - 1, 1))
    ping(at: at, freq: 1700 * pow(2, x), amp: 0.03 + 0.06 * x, decay: 0.025, pan: n % 2 == 0 ? -0.3 : 0.3, send: 0.2,
         partials: [(1, 1), (1.5, 0.4)])
    thump(at: at, from: 150, to: 90, drop: 0.02, decay: 0.035, amp: 0.1 + 0.15 * x, drive: 2.5, send: 0.05)
}

// MARK: Inhale: a reverse swell and a sinking tone, cut dead at the silence.
do {
    var filter = SVF()
    var phase = 0.0
    let t0 = I.inhale, t1 = I.silence
    for j in 0..<(idx(t1) - idx(t0)) {
        let x = Double(j) / Double(idx(t1) - idx(t0))
        phase += 2 * .pi * (240 * pow(0.3, x)) / sr
        let swell = filter.band(noise(), fc: 500 * pow(16, x), q: 0.9) * 0.45 * x * x * x
        put(idx(t0) + j, swell + tanh(2.2 * sin(phase)) * 0.16 * x * x, send: 0.25)
    }
}

// MARK: The trigger: one dry click in the silence, 90 ms before the hit.
let primer = I.primer
do {
    var hp = OnePole()
    for j in 0..<Int(0.012 * sr) {
        let dt = Double(j) / sr, x = noise()
        let v = (x - hp.low(x, fc: 2500)) * exp(-dt / 0.002) * 0.12 + sin(2 * .pi * 1400 * dt) * exp(-dt / 0.004) * 0.05
        overL[idx(primer) + j] += Float(v); overR[idx(primer) + j] += Float(v)
    }
}

// MARK: The drop: kick, punch, crack, braam, shockwave, and a slow-motion fall.
thump(at: I.drop, from: 210, to: 36, drop: 0.09, decay: 0.85, amp: 1.0, drive: 4.0, send: 0.12)
thump(at: I.drop + 0.11, from: 140, to: 45, drop: 0.05, decay: 0.18, amp: 0.4, drive: 3.2, send: 0.1)
do {
    var lp1 = OnePole(), lp2 = OnePole(), hp = OnePole()
    for j in 0..<Int(0.6 * sr) {
        let dt = Double(j) / sr, x = noise()
        let punch = lp2.low(lp1.low(x, fc: 260), fc: 260) * exp(-dt / 0.09) * 3.2
        let crack = (x - hp.low(x, fc: 2500)) * exp(-dt / 0.02) * 0.6
        put(idx(I.drop) + j, punch + crack, send: 0.3)
    }
}
braam(at: I.drop, root: 65.41, duration: 1.6, amp: 0.32)
sweep(from: I.drop, duration: 0.9, fc0: 10000, fc1: 700, q: 0.7, amp: 0.22, shape: 0.4, pan0: 0, pan1: 0, send: 0.5)
do {
    // Time slows: a falling tone and air, as the debris drifts.
    var phase = 0.0
    var air = SVF()
    for j in 0..<Int(1.0 * sr) {
        let dt = Double(j) / sr
        phase += 2 * .pi * (110 + 700 * exp(-dt / 0.25)) / sr
        let env = min(dt / 0.05, 1) * exp(-dt / 0.35)
        put(idx(I.drop + 0.06) + j, (tanh(1.5 * sin(phase)) * 0.06 + air.band(noise(), fc: 1800 * exp(-dt / 0.4) + 300, q: 1) * 0.1) * env, send: 0.5)
    }
}
// Sparks flung out: irregular glassy tinkles, slowing, scattered across the stereo field.
var shards: [Double] = []
do {
    var t = I.drop + 0.16, k = 0
    while t < I.drop + 0.95 {
        shards.append(t)
        t += 0.09 + 0.09 * hash(k + 70) + 0.08 * (t - I.drop)
        k += 1
    }
}
for (k, at) in shards.enumerated() {
    ping(at: at, freq: 2400 + 3600 * hash(k + 11), amp: 0.022 * exp(-(at - I.drop) / 0.6), decay: 0.3,
         pan: 2 * hash(k + 4) - 1, send: 0.8, partials: glass)
}

// MARK: The hero: an open cool chord, warmed by a third and a seventh when the amber arrives.
let cool: [(Double, Double, Double)] = [(130.81, 0.06, 0), (196.0, 0.05, -0.4), (261.63, 0.04, 0.4), (293.66, 0.035, -0.6),
                                        (392.0, 0.03, 0.6), (587.33, 0.018, -0.2), (783.99, 0.012, 0.2)]
let warm: [(Double, Double, Double)] = [(329.63, 0.035, 0.3), (493.88, 0.025, -0.3), (659.26, 0.016, 0.7)]
func release(_ t: Double) -> Double { 0.5 * (1 + cos(.pi * HallowEase.progress(t, I.exitStart, 1.1))) }
for (f, a, p) in cool {
    pad(f, amp: a, pan: p, from: I.drop, to: I.end + 0.9) { t in
        HallowEase.smoother(HallowEase.progress(t, I.drop + 0.05, 0.6)) * release(t) * (0.6 + 0.4 * exp(-(t - I.drop) / 1.2))
    }
}
for (f, a, p) in warm {
    pad(f, amp: a, pan: p, from: I.amber, to: I.end + 0.9) { t in HallowEase.smoother(HallowEase.progress(t, I.amber, 0.45)) * release(t) }
}

// MARK: Light sweeps, the amber bell, the wordmark, and the signature.
sweep(from: I.sweep, duration: 0.55, fc0: 3000, fc1: 9000, q: 3, amp: 0.05, shape: 1.5, pan0: -0.8, pan1: 0.8, send: 0.6)
for (k, f) in [1174.66, 1567.98, 1760.0, 2349.32].enumerated() {
    ping(at: I.sweep + 0.1 + 0.07 * Double(k), freq: f, amp: 0.016, decay: 0.5, pan: -0.6 + 0.4 * Double(k), send: 0.8, partials: glass)
}
ping(at: I.amber, freq: 392.0, amp: 0.07, decay: 1.4, pan: -0.3, send: 0.7, partials: [(1, 1), (2, 0.5), (3, 0.25), (4.2, 0.1)])
ping(at: I.amber + 0.004, freq: 659.26, amp: 0.035, decay: 1.1, pan: 0.2, send: 0.7, partials: [(1, 1), (2, 0.3)])
thump(at: I.amber, from: 120, to: 70, drop: 0.04, decay: 0.12, amp: 0.25, drive: 2.5, send: 0.2)
sweep(from: I.lettersStart, duration: 0.4, fc0: 4000, fc1: 7000, q: 1.5, amp: 0.025, shape: 1.5, pan0: -0.5, pan1: 0.5, send: 0.5)
for (k, at) in I.pulses.enumerated() {
    let f = k == 0 ? 1046.5 : 1568.0
    chirp(at: at, from: f * 1.5, to: f, glide: 0.006, decay: 0.055, amp: 0.2, pan: 0, send: 0.35)
    chirp(at: at, from: f * 3, to: f * 2, glide: 0.006, decay: 0.03, amp: 0.06, pan: 0, send: 0.3)
    thump(at: at, from: 160, to: 70, drop: 0.03, decay: 0.07, amp: 0.25, drive: 3, send: 0.05)
    chirp(at: at + 0.01, from: 500, to: 1500, glide: 0.015, decay: 0.04, amp: 0.05, pan: 0, send: 0.6)
}
sweep(from: I.shine, duration: 0.6, fc0: 5000, fc1: 10000, q: 3, amp: 0.025, shape: 1.6, pan0: -0.6, pan1: 0.6, send: 0.6)
sweep(from: I.exitStart, duration: I.exitDuration + 0.2, fc0: 3000, fc1: 600, q: 0.9, amp: 0.05, shape: 1.4, pan0: 0, pan1: 0, send: 0.4)

// MARK: Freeverb on the send bus, 30 ms pre-delay.
final class Comb {
    var buf: [Float], i = 0, store: Float = 0
    let fb: Float, d1: Float, d2: Float
    init(_ n: Int, fb: Float, damp: Float) { buf = .init(repeating: 0, count: n); self.fb = fb; d1 = damp; d2 = 1 - damp }
    func run(_ x: Float) -> Float {
        let y = buf[i]; store = y * d2 + store * d1; buf[i] = x + store * fb
        i += 1; if i == buf.count { i = 0 }
        return y
    }
}
final class Allpass {
    var buf: [Float], i = 0
    init(_ n: Int) { buf = .init(repeating: 0, count: n) }
    func run(_ x: Float) -> Float {
        let b = buf[i]; buf[i] = x + b * 0.5
        i += 1; if i == buf.count { i = 0 }
        return b - x
    }
}
func tank(spread: Int) -> ([Comb], [Allpass]) {
    let k = sr / 44100
    return ([1116, 1188, 1277, 1356, 1422, 1491, 1557, 1617].map { Comb(Int(Double($0 + spread) * k), fb: 0.952, damp: 0.088) },
            [556, 441, 341, 225].map { Allpass(Int(Double($0 + spread) * k)) })
}
let (combsL, apsL) = tank(spread: 0), (combsR, apsR) = tank(spread: 23)
let predelay = Int(0.03 * sr)
// The silent beat: everything (reverb tails too) cuts dead at `silence` and returns on the hit.
func gate(_ t: Double) -> Double {
    if t < I.silence { return 1 }
    if t < I.silence + 0.012 { return 1 - (t - I.silence) / 0.012 }
    return t < I.drop - 0.002 ? 0 : 1
}
var out = [Float](repeating: 0, count: count * 2)
var hp = [OnePole(), OnePole(), OnePole(), OnePole()]
for i in 0..<count {
    let src = i - predelay
    let inL = src >= 0 ? sendL[src] : 0, inR = src >= 0 ? sendR[src] : 0
    let mono = (inL + inR) * 0.015
    var wl: Float = 0, wr: Float = 0
    for c in combsL { wl += c.run(mono + inL * 0.015) }
    for c in combsR { wr += c.run(mono + inR * 0.015) }
    for a in apsL { wl = a.run(wl) }
    for a in apsR { wr = a.run(wr) }
    let g = gate(Double(i) / sr)
    let l = Double(dryL[i] + wl * 1.1) * g + Double(overL[i]), r = Double(dryR[i] + wr * 1.1) * g + Double(overR[i])
    let l1 = l - hp[0].low(l, fc: 50), r1 = r - hp[1].low(r, fc: 50)
    out[2 * i] = Float(l1 - hp[2].low(l1, fc: 50))
    out[2 * i + 1] = Float(r1 - hp[3].low(r1, fc: 50))
}

// Master: soft clip, normalise to -1 dBFS, fade the last 250 ms.
var peak: Float = 0
for v in out { peak = max(peak, abs(v)) }
for i in out.indices { out[i] = Float(tanh(1.6 * Double(out[i] / peak)) / tanh(1.6)) }
peak = 0
for v in out { peak = max(peak, abs(v)) }
let fadeStart = count - Int(0.25 * sr)
for i in 0..<count {
    let g: Float = i < fadeStart ? 1 : Float(count - i) / Float(count - fadeStart)
    out[2 * i] *= 0.891 / peak * g; out[2 * i + 1] *= 0.891 / peak * g
}

// MARK: Analysis (10 ms frames): loudness, and how much sits above 150 Hz for the phone speaker.
let frame = Int(0.01 * sr)
let frames = count / frame
var lpA = OnePole(), lpB = OnePole()
var rmsFull = [Double](repeating: 0, count: frames), rmsSpeaker = rmsFull
for f in 0..<frames {
    var ef = 0.0, es = 0.0
    for i in (f * frame)..<((f + 1) * frame) {
        let m = Double(out[2 * i] + out[2 * i + 1]) / 2
        let speaker = m - lpB.low(lpA.low(m, fc: 150), fc: 150)
        ef += m * m; es += speaker * speaker
    }
    rmsFull[f] = sqrt(ef / Double(frame)); rmsSpeaker[f] = sqrt(es / Double(frame))
}
func db(_ x: Double) -> Double { 20 * log10(max(x, 1e-9)) }
var report = "        full    >150Hz\n"
for f in stride(from: 0, to: frames, by: 10) {
    let d = db(rmsFull[f..<min(f + 10, frames)].max()!), s = db(rmsSpeaker[f..<min(f + 10, frames)].max()!)
    report += String(format: "%4.1fs %6.1f %6.1f dB %@\n", Double(f) / 100, d, s, String(repeating: "#", count: max(0, Int((s + 50) / 2))))
}
print(report)

// MARK: Haptic texture (one continuous voice, 10 ms frames): rumble bed, riser, the hit's body, swells.
func texture(_ t: Double) -> (intensity: Double, sharpness: Double) {
    var best = (intensity: 0.0, sharpness: 0.2)
    func offer(_ i: Double, _ s: Double) { if i > best.intensity { best = (min(i, 1), min(max(s, 0), 1)) } }
    // The falling drop: a faint, sharp shiver that grows until it lands.
    if t >= I.fall + 0.1 && t < I.impact { offer(0.12 * HallowEase.progress(t, I.fall + 0.1, I.impact - I.fall - 0.1), 0.8) }
    // The rings spreading: a soft swell that rolls away.
    if t >= I.impact && t < I.spinUp + 0.5 {
        let dt = t - I.impact
        offer(0.32 * exp(-dt / 0.45) * min(dt / 0.03, 1) * (0.75 + 0.25 * cos(dt * 2 * .pi * 4)), 0.15)
    }
    // Rumble bed: grows with the vortex and swells each time an arm sweeps past, the waves quickening.
    if t >= I.spinUp - 0.2 && t < 2.6 {
        let level = (0.14 + 0.26 * HallowEase.smoother(HallowEase.progress(t, I.spinUp, 2.6 - I.spinUp)))
            * HallowEase.smoother(HallowEase.progress(t, I.spinUp - 0.2, 0.6))
        offer(level * (0.8 + 0.3 * armWave(t)) * (1 + 0.15 * sin(2 * .pi * 8 * t)), 0.12 + 0.08 * armWave(t))
    }
    // Riser: eases in to full power with the speed ramp, sharpening, the throb quickening to 12 Hz.
    if t >= 2.6 && t < I.silence {
        let x = HallowEase.progress(t, 2.6, I.silence - 2.6), e = pow(x, 2.2)
        offer((0.4 + 0.52 * e) * (1 + 0.18 * (1 - e) * sin(2 * .pi * (8 + 4 * x) * t)), 0.12 + 0.5 * e)
    }
    // The hit's body: full, dull, 1 to 0.6 in 80 ms, then a shaking fall over half a second.
    let hit = t - I.drop
    if hit >= 0 && hit < 0.7 {
        let body = hit < 0.08 ? 1 - 0.4 * hit / 0.08 : 0.6 * (1 - HallowEase.smoother(HallowEase.progress(hit, 0.08, 0.6)))
        offer(body * (hit < 0.08 ? 1 : 1 + 0.2 * sin(2 * .pi * 12 * hit)), 0.1)
    }
    // Light sweeps glide up in sharpness as the light crosses the logo.
    let sweep = HallowEase.progress(t, I.sweep, 0.5)
    if sweep > 0 && sweep < 1 { offer(0.32 * sin(.pi * sweep), 0.4 + 0.45 * sweep) }
    let shine = HallowEase.progress(t, I.shine, 0.6)
    if shine > 0 && shine < 1 { offer(0.16 * sin(.pi * shine), 0.75) }
    // The amber arrives as a warm bloom; each signature pulse has a short body behind its tap.
    if t >= I.amber && t < I.amber + 0.6 { offer(0.42 * exp(-(t - I.amber) / 0.16), 0.15) }
    for at in I.pulses where t >= at && t < at + 0.05 { offer(0.55, 0.35) }
    return best
}
var intensity = [Double](repeating: 0, count: frames), sharpness = intensity
for f in 0..<frames {
    let v = texture(Double(f) / 100)
    intensity[f] = v.intensity
    sharpness[f] = v.sharpness
}

// MARK: Transients.
var taps: [(time: Double, intensity: Double, sharpness: Double)] = []
func tap(_ t: Double, _ i: Double, _ s: Double) { taps.append((t, min(i, 1), min(max(s, 0), 1))) }
// The drop of light landing, and its rebound.
tap(I.impact, 0.75, 0.55)
tap(I.rebound, 0.35, 0.75)
// Sparkle while the vortex winds up: sparse sharp glints, each one a flare in the arms.
for (n, at) in I.glints.enumerated() { tap(at, 0.3 + 0.06 * Double(n), 0.9) }
// Riser train: 0.35 to 0.9, sharpening 0.35 to 0.85.
for (n, at) in train.enumerated() {
    let x = Double(n) / Double(max(train.count - 1, 1))
    tap(at, 0.35 + 0.55 * x, 0.35 + 0.5 * x)
}
// The silence, the trigger, the hit, its bounce and one aftershock.
tap(primer, 0.3, 0.5)
tap(I.drop, 1.0, 0.65)
tap(I.drop + 0.11, 0.5, 0.3)
tap(I.drop + 0.3, 0.32, 0.2)
// Shards: sparse, sharp, irregular, fading.
for at in shards where at > I.drop + 0.4 { tap(at, 0.3 * exp(-(at - I.drop - 0.4) / 0.4), 0.9) }
// The amber, the wordmark, the lock-in double tap, and two last sparkles on the shine.
tap(I.amber, 0.6, 0.25)
tap(I.lettersStart, 0.3, 0.7)
tap(I.pulses[0], 0.85, 0.6)
tap(I.pulses[1], 1.0, 0.75)
tap(I.shine + 0.08, 0.22, 1.0)
tap(I.shine + 0.3, 0.16, 1.0)
taps.sort { $0.time < $1.time }
// Accents at least 50 ms apart (the train's closest spacing); anything nearer reads as buzz.
var spaced: [(time: Double, intensity: Double, sharpness: Double)] = []
for tap in taps where spaced.last.map({ tap.time - $0.time >= 0.05 }) ?? true { spaced.append(tap) }
taps = spaced
print("transients: " + taps.map { String(format: "%.2f(%.2f)", $0.time, $0.intensity) }.joined(separator: " "))

// MARK: AHAP output: parts of at most a second, with seams where the texture is silent or starting.
func r3(_ x: Double) -> Double { (x * 1000).rounded() / 1000 }
func ahap(_ pattern: [[String: Any]]) -> [String: Any] { ["Version": 1.0, "Pattern": pattern] }
func curve(_ id: String, at time: Double, _ points: [(Double, Double)]) -> [String: Any] {
    ["ParameterCurve": ["ParameterID": id, "Time": r3(time),
                        "ParameterCurveControlPoints": points.map { ["Time": r3($0.0), "ParameterValue": r3($0.1)] }]]
}
let baseSharpness = 0.5   // the sharpness control is added to this
let seams = [0.0, 0.75, 1.75, 2.75, I.silence, I.silence + 1, I.pulses[0], I.pulses[0] + 1, I.end + 0.5]
var parts: [[String: Any]] = []
var textureCount = 0, tapCount = 0
for (window, next) in zip(seams, seams.dropFirst()) {
    var part: [String: Any] = ["Offset": r3(window)]
    let active = (Int((window * 100).rounded())..<min(Int((next * 100).rounded()), frames)).filter { intensity[$0] > 0.01 }
    if let f0 = active.first, let last = active.last {
        let f1 = last + 1
        var pattern: [[String: Any]] = [["Event": ["Time": r3(Double(f0) / 100 - window), "EventType": "HapticContinuous",
                                                   "EventDuration": r3(Double(f1 - f0) / 100),
                                                   "EventParameters": [["ParameterID": "HapticIntensity", "ParameterValue": 1.0],
                                                                       ["ParameterID": "HapticSharpness", "ParameterValue": baseSharpness]]]]]
        for start in stride(from: f0, to: f1, by: 30) {
            pattern.append(curve("HapticIntensityControl", at: Double(start) / 100 - window,
                                 stride(from: start, to: min(start + 30, f1), by: 2).map { (Double($0 - start) / 100, intensity[$0]) }))
        }
        for start in stride(from: f0, to: f1, by: 60) {
            pattern.append(curve("HapticSharpnessControl", at: Double(start) / 100 - window,
                                 stride(from: start, to: min(start + 60, f1), by: 4).map { (Double($0 - start) / 100, sharpness[$0] - baseSharpness) }))
        }
        part["Texture"] = ahap(pattern)
        textureCount += 1
    }
    let inside = taps.filter { $0.time >= window && $0.time < next }
    if !inside.isEmpty {
        part["Impulses"] = ahap(inside.map { tap in
            ["Event": ["Time": r3(tap.time - window), "EventType": "HapticTransient", "EventParameters": [
                ["ParameterID": "HapticIntensity", "ParameterValue": r3(tap.intensity)],
                ["ParameterID": "HapticSharpness", "ParameterValue": r3(tap.sharpness)]]]] as [String: Any]
        })
        tapCount += inside.count
    }
    if part.count > 1 { parts.append(part) }
}
let hapticsData = try! JSONSerialization.data(withJSONObject: parts, options: [.sortedKeys])
do {
    let loaded = try HallowIntroHaptics.parts(from: hapticsData)
    print("haptics: \(loaded.count) players over \(parts.count) parts (\(textureCount) textures, \(tapCount) transients), all accepted by Core Haptics")
} catch { fatalError("haptic score rejected by Core Haptics: \(error)") }
var strip = ""
for f in stride(from: 0, to: min(frames, Int(I.end * 100)), by: 5) {
    let mark = taps.contains { abs($0.time * 100 - Double(f)) < 2.5 } ? "|" : " "
    strip += String(format: "%4.2fs %@ %@\n", Double(f) / 100, mark, String(repeating: "=", count: Int(intensity[f] * 40)))
}
print(strip)
let hapticsFolder = catalog.appendingPathComponent("HallowIntroHaptics.dataset")
try! FileManager.default.createDirectory(at: hapticsFolder, withIntermediateDirectories: true)
try! hapticsData.write(to: hapticsFolder.appendingPathComponent("HallowIntroHaptics.json"))
try! "{\n  \"data\" : [ { \"filename\" : \"HallowIntroHaptics.json\", \"idiom\" : \"universal\", \"universal-type-identifier\" : \"public.json\" } ],\n  \"info\" : { \"author\" : \"xcode\", \"version\" : 1 }\n}\n"
    .write(to: hapticsFolder.appendingPathComponent("Contents.json"), atomically: true, encoding: .utf8)

// MARK: Sound file
var wav = Data()
func u16(_ v: UInt16) { withUnsafeBytes(of: v.littleEndian) { wav.append(contentsOf: $0) } }
func u32(_ v: UInt32) { withUnsafeBytes(of: v.littleEndian) { wav.append(contentsOf: $0) } }
let bytes = UInt32(out.count * 2)
wav.append(contentsOf: Array("RIFF".utf8)); u32(36 + bytes)
wav.append(contentsOf: Array("WAVEfmt ".utf8)); u32(16); u16(1); u16(2); u32(UInt32(sr)); u32(UInt32(sr) * 4); u16(4); u16(16)
wav.append(contentsOf: Array("data".utf8)); u32(bytes)
for v in out { u16(UInt16(bitPattern: Int16(max(-1, min(1, v)) * 32767))) }
let wavURL = FileManager.default.temporaryDirectory.appendingPathComponent("HallowIntroSound.wav")
try! wav.write(to: wavURL)
let convert = Process()
convert.executableURL = URL(fileURLWithPath: "/usr/bin/afconvert")
convert.arguments = ["-f", "caff", "-d", "alac", wavURL.path,
                     catalog.appendingPathComponent("HallowIntroSound.dataset/HallowIntroSound.caf").path]
try! convert.run()
convert.waitUntilExit()
print("wrote HallowIntroSound.caf (\(String(format: "%.2f", length)) s); wav copy at \(wavURL.path)")
