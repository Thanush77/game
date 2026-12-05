import SwiftUI

/// One clock for picture, sound and haptics, in seconds from the first frame.
///
/// "Maelstrom": a drop of light falls into a pool of black liquid glass, and its
/// ripples wind into a vortex that drains into a glowing eye, faster and faster,
/// until everything is swallowed. A silent beat, a trigger, then the logo
/// detonates out of the singularity and the pool calms around it, amber last.
enum HallowIntro {
    static let fall = 0.08
    static let impact = 0.4
    static let rebound = 0.62
    static let spinUp = 1.0
    static let ramp = 2.2
    static let inhale = 3.3
    static let silence = 3.75
    static let primer = 3.86
    static let drop = 3.95
    static let sweep = 4.65
    static let amber = 5.0
    static let lettersStart = 5.4
    static let pulses: [Double] = [5.75, 5.91]
    static let shine = 6.2
    static let exitStart = 6.6
    static let exitDuration = 0.4
    static var end: Double { exitStart + exitDuration }

    /// Riser ticks, 180 ms apart and accelerating to 50 ms, ending before the silence.
    /// The eye flashes on each; the sound and haptics tick with it.
    static let ticks: [Double] = {
        var out: [Double] = []
        var t = 2.6, gap = 0.18
        while t < HallowIntro.silence - 0.015 { out.append(t); t += gap; gap = max(0.05, gap * 0.88) }
        return out
    }()

    static func pulse(_ t: Double) -> Double {
        pulses.reduce(0) { $0 + HallowEase.bump(t - $1, attack: 0.012, decay: 0.07) }
    }

    /// Glints while the vortex winds up: the arms flare, with a chime and a sharp tap.
    static let glints: [Double] = [1.25, 1.55, 1.9, 2.15, 2.4]

    static func tick(_ t: Double) -> Double {
        (ticks + glints).reduce(0) { max($0, HallowEase.bump(t - $1, attack: 0.004, decay: 0.06)) }
    }

    /// Camera shake after the drop: trauma squared drives smooth noise.
    static func shake(_ t: Double) -> CGSize {
        guard t >= drop else { return .zero }
        let trauma = max(0, 1 - (t - drop) / 0.55)
        let a = 18 * trauma * trauma
        return CGSize(width: a * (sin(t * 71) * 0.6 + sin(t * 113 + 1.7) * 0.4),
                      height: a * (sin(t * 83 + 0.4) * 0.6 + sin(t * 127 + 2.9) * 0.4))
    }

    // MARK: The vortex

    /// How far the water has turned (radians): a slow drift, a speed ramp into the inhale, and an unwind after the drop.
    static func turn(_ t: Double) -> Double {
        let x = HallowEase.progress(t, ramp, silence - ramp)
        let wound = 0.3 * max(min(t, silence) - spinUp, 0) + 7.0 * (silence - ramp) * pow(x, 4) / 4
        guard t >= drop else { return wound }
        let since = t - drop
        return wound - 1.2 * (1 - exp(-since / 0.35)) - 0.1 * since
    }

    /// Phase of the spiral arms: each unit moves every crest inward and forward.
    static func flow(_ t: Double) -> Double {
        let x = HallowEase.progress(t, ramp, silence - ramp)
        let drawn = 1.6 * max(min(t, silence) - spinUp, 0) + 24 * (silence - ramp) * pow(x, 4) / 4
        guard t >= drop else { return drawn }
        let since = t - drop
        return drawn - 8 * (1 - exp(-since / 0.5)) - 0.5 * since
    }

    /// Where the three arms point, for the sound's panning and the haptic waves.
    static func armAngle(_ t: Double) -> Double { turn(t) + flow(t) / 3 }

    /// Vortex strength before the drop, 0...1.
    static func vortex(_ t: Double) -> Double { HallowEase.smoother(HallowEase.progress(t, spinUp, 1.2)) }

    /// The inhale: everything drawn into the eye, 0...1.
    static func pull(_ t: Double) -> Double { t < drop ? HallowEase.inCubic(HallowEase.progress(t, inhale, silence - inhale)) : 0 }

    /// Rings on the pool as (radius, amplitude, wavenumber, width), in screen heights from the eye.
    static func ripples(_ t: Double) -> [Float] {
        var out: [Double] = []
        func ring(_ start: Double, speed: Double, from r0: Double, amp: Double, decay: Double, k: Double, width: Double) {
            let dt = t - start
            guard dt >= 0 && dt < decay * 5 else { return }
            out += [r0 + speed * dt, amp * exp(-dt / decay) * min(dt / 0.04, 1), k, width + 0.06 * dt]
        }
        ring(impact, speed: 0.75, from: 0, amp: 0.014, decay: 0.9, k: 60, width: 0.07)
        ring(rebound, speed: 0.6, from: 0, amp: 0.008, decay: 0.7, k: 75, width: 0.05)
        ring(drop, speed: 1.3, from: 0.2, amp: 0.03, decay: 0.5, k: 35, width: 0.12)
        for p in pulses { ring(p, speed: 0.7, from: 0.34, amp: 0.006, decay: 0.45, k: 70, width: 0.05) }
        return out.isEmpty ? [0, 0, 1, 1] : out.map { Float($0) }
    }
}

enum HallowEase {
    static func clamp(_ x: Double) -> Double { min(max(x, 0), 1) }
    static func progress(_ t: Double, _ start: Double, _ duration: Double) -> Double { clamp((t - start) / duration) }
    static func outCubic(_ x: Double) -> Double { 1 - pow(1 - x, 3) }
    static func inCubic(_ x: Double) -> Double { x * x * x }
    static func inOutCubic(_ x: Double) -> Double { x < 0.5 ? 4 * x * x * x : 1 - pow(-2 * x + 2, 3) / 2 }
    static func smoother(_ x: Double) -> Double { x * x * x * (x * (x * 6 - 15) + 10) }
    static func bump(_ dt: Double, attack: Double, decay: Double) -> Double {
        if dt < 0 { return 0 }
        if dt < attack { return dt / attack }
        return exp(-(dt - attack) / decay)
    }
    static func hash(_ n: Double) -> Double {
        let x = sin(n * 12.9898 + 78.233) * 43758.5453
        return x - floor(x)
    }
}

/// The intro as a pure function of time `t`, so any frame can be rendered
/// and inspected off-device. `calm` drops the shake and liquid motion for Reduce Motion.
struct HallowIntroScene: View {
    let t: Double
    let mark: Image
    let silhouette: Image
    let shaders: ShaderLibrary
    var calm = false

    private static let cobalt = Color(red: 0.18, green: 0.42, blue: 1.0)
    private static let blue = Color(red: 0.25, green: 0.52, blue: 1.0)
    private static let ice = Color(red: 0.82, green: 0.92, blue: 1.0)
    private static let amber = Color(red: 1.0, green: 0.62, blue: 0.26)

    var body: some View {
        GeometryReader { geo in
            let I = HallowIntro.self
            let ex = HallowEase.inOutCubic(HallowEase.progress(t, I.exitStart, I.exitDuration))
            let push = t < I.drop
                ? 1 + 0.14 * pow(HallowEase.progress(t, I.spinUp, I.silence - I.spinUp), 2)
                : 1.04 + 0.03 * exp(-(t - I.drop) / 0.6)
            ZStack {
                Color.black.opacity(1 - ex)
                ZStack {
                    stage(geo.size)
                    wordmark(geo.size)
                }
                .scaleEffect(push * (1 + 0.08 * ex))
                .offset(calm ? .zero : HallowIntro.shake(t))
                .opacity(1 - ex)
            }
            .frame(width: geo.size.width, height: geo.size.height)
        }
        .ignoresSafeArea()
    }

    private func center(_ size: CGSize) -> CGPoint { CGPoint(x: size.width / 2, y: size.height * 0.44) }
    private func logoSide(_ size: CGSize) -> Double { size.height * 0.8 }
    private var dark: Bool { t >= HallowIntro.silence && t < HallowIntro.drop }

    // MARK: Stage: the pool and everything over it, through the post shader.

    private func stage(_ size: CGSize) -> some View {
        let I = HallowIntro.self
        let w = size.width, h = size.height
        let c = center(size)
        let since = t - I.drop
        let ripples = I.ripples(t)
        let shockP = HallowEase.progress(t, I.drop, 0.8)
        let shock: (Double, Double) = since >= 0 && shockP < 1 && !calm ? (1.5 * HallowEase.outCubic(shockP), 26 * pow(1 - shockP, 1.4)) : (0, 0)
        let flash = calm ? 0 : HallowEase.bump(since, attack: 0.012, decay: 0.05)
        let split = calm ? 0 : 0.012 * HallowEase.bump(since, attack: 0.01, decay: 0.12)
        let post = shaders.hallowPost(.float4(c.x, c.y, h, t), .floatArray(ripples),
                                      .float4(shock.0, shock.1, 0, 0), .float4(flash, split, 0.55, calm ? 0 : 10))
        return ZStack {
            Color.black
            if !dark {
                liquid(size, ripples: ripples)
                motes(size)
                fallingLight(size)
                if t >= I.drop {
                    amberGlow(size)
                    hero(size)
                }
                sparks(size)
            } else {
                singularity(size)
            }
        }
        .frame(width: w, height: h)
        .drawingGroup()
        .layerEffect(post, maxSampleOffset: CGSize(width: 60, height: 60))
    }

    private func liquid(_ size: CGSize, ripples: [Float]) -> some View {
        let I = HallowIntro.self
        let h = Double(size.height)
        let c = center(size)
        let v = I.vortex(t), pull = I.pull(t)
        let since = t - I.drop
        let after = t >= I.drop
        let motion = calm ? 0.3 : 1.0
        let ramp = HallowEase.progress(t, I.ramp, I.silence - I.ramp)
        // The eye: a funnel ringed with light that tightens to a point; after the drop, a pool of light round the logo.
        let funnel = after ? 0 : 0.06 * v * (1 - pull)
        let rimRadius = after ? 0.33 : 0.004 + 0.12 * v * (1 - pull)
        let rimWidth = after ? 0.12 : 0.02 + 0.012 * v
        let glow = after
            ? 0.42 + 1.1 * HallowEase.bump(since, attack: 0.02, decay: 0.3) + 0.4 * I.pulse(t)
            : (0.08 + 0.5 * v + 0.4 * ramp + 0.8 * I.tick(t)) * (1 + 2 * pull) * HallowEase.progress(t, I.impact, 0.3)
        let keyAngle = -2.3 + 0.12 * t + 1.6 * HallowEase.inOutCubic(HallowEase.progress(t, I.sweep, 0.5))
            + 1.2 * HallowEase.inOutCubic(HallowEase.progress(t, I.shine, 0.6))
        let keyLevel = after
            ? 0.75 + 0.8 * HallowEase.bump(since, attack: 0.02, decay: 0.3)
            : HallowEase.progress(t, I.impact, 0.1) * (1 - 0.75 * pull)
        let amber = HallowEase.smoother(HallowEase.progress(t, I.amber, 0.5))
        let threads = after ? 0.35 + 0.65 * exp(-since / 0.4) : (0.15 + 0.85 * v) * (1 + pull) * (1 + 0.8 * I.tick(t))
        let arms = after ? (0.005 + 0.008 * exp(-since / 0.5)) * motion : 0.009 * v + 0.006 * ramp * ramp
        let reveal = t < I.impact ? 0 : (after ? 3 : (0.75 * (t - I.impact) + 0.2) * pow(1 - pull, 1.3))
        let shader = shaders.hallowLiquid(.float4(c.x, c.y, h, t),
                                          .float4(I.turn(t) * motion, I.flow(t) * motion, arms, pull),
                                          .float4(rimRadius, glow, funnel, rimWidth),
                                          .float4(keyAngle, keyLevel, amber, threads),
                                          .float4(reveal, 0, 0, 0),
                                          .floatArray(ripples))
        return Rectangle().fill(Color.black).colorEffect(shader)
    }

    // MARK: The opening: a drop of light falling into the pool.

    @ViewBuilder
    private func fallingLight(_ size: CGSize) -> some View {
        let I = HallowIntro.self
        if t >= I.fall && t < I.impact + 0.6 {
            let x = HallowEase.progress(t, I.fall, I.impact - I.fall)
            let falling = t < I.impact
            let r = 9 - 6.5 * HallowEase.inCubic(x)
            let drift = pow(1 - x, 2)
            let splash = HallowEase.bump(t - I.impact, attack: 0.01, decay: 0.14)
            ZStack {
                if falling {
                    Circle()
                        .fill(RadialGradient(colors: [.white, Self.ice.opacity(0.8), Self.blue.opacity(0.3), .clear],
                                             center: .center, startRadius: 0, endRadius: r * 3))
                        .frame(width: r * 6, height: r * 6)
                        .offset(x: 34 * drift, y: -52 * drift)
                        .opacity(HallowEase.smoother(min(x * 3, 1)))
                }
                Circle()
                    .fill(RadialGradient(colors: [Self.ice.opacity(0.9), Self.blue.opacity(0.4), .clear],
                                         center: .center, startRadius: 0, endRadius: 80))
                    .frame(width: 160, height: 160)
                    .opacity(splash)
            }
            .position(center(size))
            .blendMode(.plusLighter)
        }
    }

    // MARK: The silent beat: one point of light, which flickers on the trigger.

    private func singularity(_ size: CGSize) -> some View {
        let flick = HallowEase.bump(t - HallowIntro.primer, attack: 0.005, decay: 0.035)
        return ZStack {
            Capsule()
                .fill(LinearGradient(colors: [.clear, Self.ice, .clear], startPoint: .leading, endPoint: .trailing))
                .frame(width: 260 * flick + 1, height: 1.5)
                .opacity(flick)
            Circle().fill(Self.ice).frame(width: 3 + 3 * flick, height: 3 + 3 * flick).blur(radius: 0.6)
        }
        .position(center(size))
    }

    // MARK: The hero: slammed out of the singularity, lit from within, cool first, amber last.

    @ViewBuilder
    private func hero(_ size: CGSize) -> some View {
        let I = HallowIntro.self
        let since = t - I.drop
        let side = logoSide(size)
        let warm = HallowEase.smoother(HallowEase.progress(t, I.amber, 0.35))
        let flare = HallowEase.bump(since, attack: 0.02, decay: 0.2)
        let slam = calm ? 1 : 1 + 0.16 * exp(-since / 0.18) * cos(since * 22)
        let logo = mark.resizable().interpolation(.high).frame(width: side, height: side)
        ZStack {
            // A dark plate behind the glass keeps the pool from showing through the logo.
            Color.black
                .frame(width: side, height: side)
                .mask(silhouette.resizable().interpolation(.high).frame(width: side, height: side))
                .blur(radius: 3)
                .opacity(0.9)
            logo.blur(radius: 26).opacity(0.5 + 0.7 * flare + 0.5 * I.pulse(t)).blendMode(.plusLighter)
            logo.colorMultiply(Color(red: 0.62, green: 0.8, blue: 1.0)).opacity(1 - warm)
            logo.opacity(warm)
            logo.opacity(0.7 * flare + 0.4 * I.pulse(t)).blendMode(.plusLighter)
            sweep(side: side, at: I.sweep, duration: 0.5, strength: 0.75, logo: logo)
            sweep(side: side, at: I.shine, duration: 0.6, strength: 0.3, logo: logo)
        }
        .scaleEffect(slam)
        .position(center(size))
    }

    private func amberGlow(_ size: CGSize) -> some View {
        let h = size.height
        return Circle()
            .fill(RadialGradient(colors: [Self.amber.opacity(0.5), .clear], center: .center, startRadius: 0, endRadius: h * 0.35))
            .frame(width: h * 0.7, height: h * 0.7)
            .position(x: center(size).x - h * 0.24, y: center(size).y - h * 0.04)
            .opacity(HallowEase.smoother(HallowEase.progress(t, HallowIntro.amber, 0.35)))
            .blendMode(.plusLighter)
    }

    @ViewBuilder
    private func sweep(side: Double, at start: Double, duration: Double, strength: Double, logo: some View) -> some View {
        let g = HallowEase.progress(t, start, duration)
        if g > 0 && g < 1 {
            Rectangle()
                .fill(LinearGradient(stops: [.init(color: .clear, location: 0), .init(color: .white, location: 0.5), .init(color: .clear, location: 1)],
                                     startPoint: .leading, endPoint: .trailing))
                .frame(width: side * 0.09, height: side * 1.6)
                .rotationEffect(.degrees(24))
                .offset(x: (-0.55 + 1.1 * HallowEase.inOutCubic(g)) * side)
                .frame(width: side, height: side)
                .mask(logo)
                .opacity(strength * sin(.pi * g))
                .blendMode(.plusLighter)
        }
    }

    // MARK: Particles: motes riding the vortex in, sparks flung out by the drop.

    private func motes(_ size: CGSize) -> some View {
        let I = HallowIntro.self
        let c = center(size)
        let h = Double(size.height)
        let v = I.vortex(t), pull = I.pull(t)
        return Canvas { ctx, _ in
            guard v > 0.01 && t < I.silence else { return }
            ctx.blendMode = .plusLighter
            let zoom = 1 + 2.5 * pull
            let outer = log(1.15), inner = log(0.05)
            for i in 0..<72 {
                let seed = Double(i) + 300
                let rate = 0.05 * (0.6 + 0.8 * HallowEase.hash(seed + 1))
                var trail: [CGPoint] = []
                var lap = 0.0, alpha = 0.0
                for k in 0..<5 {
                    let tk = t - Double(k) * 0.03
                    let f = I.flow(tk)
                    let raw = HallowEase.hash(seed) + f * rate
                    if k == 0 { lap = floor(raw) } else if floor(raw) != lap { break }
                    let u = raw - floor(raw)
                    if k == 0 { alpha = sin(.pi * u) }
                    let lr = outer - u * (outer - inner)
                    let theta = 6.283 * HallowEase.hash(seed + 2) + (7 * lr + f) / 3 + I.turn(tk)
                    let r = exp(lr) / zoom * h
                    trail.append(CGPoint(x: Double(c.x) + cos(theta) * r, y: Double(c.y) + sin(theta) * r))
                }
                let a = min(alpha * v * (0.55 + 0.45 * pull) * (0.5 + 0.5 * HallowEase.hash(seed + 3)), 1)
                guard a > 0.02, let head = trail.first, let tail = trail.last else { continue }
                let tint: Color = i % 3 == 0 ? Self.ice : Self.blue
                var path = Path()
                path.addLines(trail)
                ctx.stroke(path, with: .linearGradient(Gradient(colors: [tint.opacity(a), .clear]), startPoint: head, endPoint: tail),
                           style: StrokeStyle(lineWidth: 1.4, lineCap: .round, lineJoin: .round))
                let dot = 1.1 + HallowEase.hash(seed + 4)
                ctx.fill(Path(ellipseIn: CGRect(x: head.x - dot, y: head.y - dot, width: 2 * dot, height: 2 * dot)), with: .color(Self.ice.opacity(a)))
            }
        }
    }

    @ViewBuilder
    private func sparks(_ size: CGSize) -> some View {
        let since = t - HallowIntro.drop
        if since >= 0 && since < 1.6 && !calm {
            let c = center(size)
            let h = Double(size.height)
            Canvas { ctx, _ in
                ctx.blendMode = .plusLighter
                // Fast out of the hit, then slow motion; flung forward along the vortex's turn.
                let fade = 1 - HallowEase.smoother(min(since / 1.6, 1))
                for i in 0..<80 {
                    let seed = Double(i) + 900
                    var trail: [CGPoint] = []
                    for k in 0..<5 {
                        let s = max(since - Double(k) * 0.025, 0)
                        let travel = HallowEase.outCubic(min(s / 1.5, 1))
                        let r = h * (0.08 + (0.35 + 0.9 * HallowEase.hash(seed)) * travel)
                        let theta = 6.283 * HallowEase.hash(seed + 1) + 1.3 * travel * (0.6 + 0.8 * HallowEase.hash(seed + 2))
                        trail.append(CGPoint(x: Double(c.x) + cos(theta) * r, y: Double(c.y) + sin(theta) * r))
                    }
                    guard let head = trail.first, let tail = trail.last else { continue }
                    let tint: Color = i % 3 == 0 ? Self.ice : Self.blue
                    var path = Path()
                    path.addLines(trail)
                    ctx.stroke(path, with: .linearGradient(Gradient(colors: [tint.opacity(fade * 0.9), .clear]), startPoint: head, endPoint: tail),
                               style: StrokeStyle(lineWidth: 1.5, lineCap: .round, lineJoin: .round))
                }
            }
        }
    }

    // MARK: Lock-up

    @ViewBuilder
    private func wordmark(_ size: CGSize) -> some View {
        let I = HallowIntro.self
        if t >= I.lettersStart {
            let p = HallowEase.outCubic(HallowEase.progress(t, I.lettersStart, 0.6))
            let pulse = I.pulse(t)
            Text("HALLOW")
                .font(.system(size: size.height * 0.07, weight: .regular))
                .tracking(size.height * (0.06 - 0.018 * p))
                .foregroundStyle(Color.white)
                .opacity(p)
                .blur(radius: 5 * (1 - p))
                .shadow(color: Self.blue.opacity(0.35 + 0.4 * pulse), radius: 10 + 8 * pulse)
                .position(x: size.width / 2, y: size.height * 0.85)
        }
    }
}
