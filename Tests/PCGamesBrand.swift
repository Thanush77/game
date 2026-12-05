// SPDX-License-Identifier: GPL-2.0-or-later
// PC Games brand: the neon glass controller logo, the animated launch intro,
// and the library's header, backdrop and glass cards. Images come from
// Tests/PCGamesBrand/PCGamesAssets.xcassets (built by make_assets.swift).
//
// The intro is a pure function of elapsed time (PCGamesIntroScene) driven by
// a TimelineView, so it runs at the display's full refresh rate and every
// frame can be rendered exactly for review.
import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

enum PCGamesBrand {
    static let blue = Color(red: 0.31, green: 0.55, blue: 1.0)
    static let ice = Color(red: 0.80, green: 0.88, blue: 1.0)
    static let ember = Color(red: 1.0, green: 0.62, blue: 0.31)
    static let night = Color(red: 0.008, green: 0.012, blue: 0.030)
    /// Alpha follows brightness, so the halo blends over any dark background.
    static let logo = Image("BrandLogo")
    /// White silhouette of the bright glass body; masks the light sweeps.
    static let glass = Image("BrandLogoBody")
    static let tagline = "PLAY PC GAMES ANYWHERE"
}

private func clamp01(_ x: Double) -> Double { min(max(x, 0), 1) }
private func phase(_ t: Double, _ start: Double, _ duration: Double) -> Double { clamp01((t - start) / duration) }
private func easeOut(_ x: Double) -> Double { 1 - pow(1 - x, 3) }
private func easeIn(_ x: Double) -> Double { x * x * x }
private func easeInOut(_ x: Double) -> Double { x < 0.5 ? 4 * x * x * x : 1 - pow(-2 * x + 2, 3) / 2 }
/// Damped spring from 0 towards 1 with one soft overshoot of about 7%.
private func spring(_ x: Double) -> Double { x <= 0 ? 0 : 1 - exp(-5.8 * x) * cos(2 * .pi * 1.05 * x) }

/// One frame of the launch intro at `t` seconds.
///
/// 0.10 s  the glass controller powers on: it rises out of blur, tilted back,
///         and springs into place.
/// 0.41 s  it lands: a light flash, two shockwave rings and (on iPhone) a
///         soft haptic tap.
/// 0.95 s  a specular sweep crosses the glass.
/// 0.78 s  "PC GAMES" assembles letter by letter, then the light bar and
///         tagline appear.
/// exitAt  everything zooms towards the viewer and dissolves into the library.
struct PCGamesIntroScene: View {
    static let entranceStart = 0.10
    static let springDuration = 1.3
    /// First moment the spring reaches full size.
    static let landing = entranceStart + 0.238 * springDuration
    static let defaultExit = 2.45
    static let reducedMotionExit = 1.5
    static let exitDuration = 0.55

    let t: Double
    var exitAt = PCGamesIntroScene.defaultExit
    var reduceMotion = false

    var body: some View {
        GeometryReader { geo in
            let side = min(geo.size.height * 0.56, geo.size.width * 0.36, 300)
            // The artwork square includes its halo; the controller itself fills
            // the middle 48% vertically, so the wordmark tucks under it and the
            // group shifts up to centre what is actually visible.
            let art = side * 1.3
            let exit = phase(t, exitAt, Self.exitDuration)
            ZStack {
                backdrop(side: side, size: geo.size)
                    .opacity(1 - easeInOut(exit))
                VStack(spacing: -art * 0.26 + side * 0.06) {
                    logo(side: art)
                    wordmark(side: side)
                }
                .offset(y: -art * 0.13)
                .scaleEffect(reduceMotion ? 1 : 1 + 0.16 * easeIn(exit))
                .blur(radius: reduceMotion ? 0 : 12 * easeIn(exit))
                .opacity(1 - easeOut(exit))
            }
            .frame(width: geo.size.width, height: geo.size.height)
        }
        .ignoresSafeArea()
    }

    // MARK: Backdrop

    private func backdrop(side: CGFloat, size: CGSize) -> some View {
        let glow = reduceMotion ? 1 : easeOut(phase(t, 0, 0.9))
        let breath = 0.88 + 0.12 * sin(2 * .pi * t / 2.6)
        return ZStack {
            PCGamesBrand.night
            RadialGradient(colors: [PCGamesBrand.blue.opacity(0.34), PCGamesBrand.blue.opacity(0.08), .clear],
                           center: .center, startRadius: 0, endRadius: side * 1.9)
                .scaleEffect(0.6 + 0.4 * glow)
                .opacity(glow * breath)
            // Warm rim light from the logo's left edge, carried into the room.
            RadialGradient(colors: [PCGamesBrand.ember.opacity(0.16), .clear],
                           center: .center, startRadius: 0, endRadius: side * 1.1)
                .offset(x: -side * 0.62, y: -side * 0.05)
                .opacity(glow)
            if !reduceMotion {
                PCGamesMotes(t: t, count: 40).opacity(glow * 0.9)
            }
        }
        .frame(width: size.width, height: size.height)
    }

    // MARK: Logo

    private func logo(side: CGFloat) -> some View {
        let appear = easeOut(phase(t, Self.entranceStart, 0.45))
        let s = reduceMotion ? 1 : spring((t - Self.entranceStart) / Self.springDuration)
        let settled = phase(t, 1.2, 0.6)
        let breath = 1 + 0.010 * sin(2 * .pi * (t - 1.2) / 2.6) * settled
        let flash = reduceMotion ? 0 : 0.95 * exp(-pow((t - Self.landing) / 0.16, 2))
        let bloom = flash + (0.16 + 0.08 * sin(2 * .pi * t / 2.6)) * settled
        // Every layer gets an explicit size: the rings grow past the logo and
        // must not resize the artwork, so they sit in the background.
        return ZStack {
            PCGamesBrand.logo.resizable()
                .frame(width: side, height: side)
                .blur(radius: side * 0.10)
                .blendMode(.plusLighter)
                .opacity(bloom)
            PCGamesBrand.logo.resizable()
                .frame(width: side, height: side)
                .brightness(reduceMotion ? 0 : -0.45 * (1 - easeOut(phase(t, Self.entranceStart, 0.7))))
            if !reduceMotion { sweep(side: side, progress: phase(t, 0.95, 0.85)) }
        }
        .frame(width: side, height: side)
        .background { if !reduceMotion { rings(side: side) } }
        .blur(radius: reduceMotion ? 0 : 24 * (1 - easeOut(phase(t, Self.entranceStart, 0.55))))
        .rotation3DEffect(.degrees(24 * (1 - s)), axis: (x: 1, y: 0, z: 0), perspective: 0.6)
        .scaleEffect((0.62 + 0.38 * s) * breath)
        .opacity(appear)
    }

    private func rings(side: CGFloat) -> some View {
        ZStack {
            ForEach(0..<2, id: \.self) { k in
                let p = phase(t, Self.landing + 0.11 * Double(k), 0.95)
                Circle()
                    .stroke(LinearGradient(colors: [PCGamesBrand.ice, PCGamesBrand.blue, PCGamesBrand.ember.opacity(0.8)],
                                           startPoint: .topTrailing, endPoint: .bottomLeading),
                            lineWidth: 2.4 - 1.7 * p)
                    .frame(width: side * (0.55 + 1.3 * easeOut(p)), height: side * (0.55 + 1.3 * easeOut(p)))
                    .opacity(p > 0 && p < 1 ? pow(1 - p, 1.5) * (0.75 - 0.3 * Double(k)) : 0)
                    .blendMode(.plusLighter)
            }
        }
    }

    // MARK: Wordmark

    private func wordmark(side: CGFloat) -> some View {
        let letters = Array("PC GAMES")
        let settle = easeOut(phase(t, 0.78, 0.9))
        let bar = easeInOut(phase(t, 1.05, 0.6))
        let tagline = reduceMotion ? easeOut(phase(t, 0.3, 0.4)) : easeOut(phase(t, 1.3, 0.5))
        return VStack(spacing: side * 0.05) {
            HStack(spacing: side * (0.075 - 0.04 * settle)) {
                ForEach(letters.indices, id: \.self) { i in
                    let p = reduceMotion ? easeOut(phase(t, 0.2, 0.4)) : easeOut(phase(t, 0.78 + 0.045 * Double(i), 0.5))
                    Text(String(letters[i]))
                        .font(.system(size: side * 0.13, weight: .heavy))
                        .fontWidth(.expanded)
                        .foregroundStyle(LinearGradient(colors: [.white, PCGamesBrand.ice], startPoint: .top, endPoint: .bottom))
                        .opacity(p)
                        .offset(y: reduceMotion ? 0 : (1 - p) * side * 0.08)
                        .blur(radius: reduceMotion ? 0 : (1 - p) * 6)
                }
            }
            .shadow(color: PCGamesBrand.blue.opacity(0.55), radius: side * 0.05)
            Capsule()
                .fill(LinearGradient(colors: [PCGamesBrand.blue.opacity(0), PCGamesBrand.blue, PCGamesBrand.ice,
                                              PCGamesBrand.ember.opacity(0.9), PCGamesBrand.ember.opacity(0)],
                                     startPoint: .leading, endPoint: .trailing))
                .frame(width: side * 1.0 * (reduceMotion ? 1 : bar), height: 2)
                .shadow(color: PCGamesBrand.blue, radius: 5)
                .opacity(reduceMotion ? tagline : (bar > 0 ? 1 : 0))
            Text(PCGamesBrand.tagline)
                .font(.system(size: side * 0.05, weight: .semibold))
                .tracking(side * 0.02)
                .foregroundStyle(.white.opacity(0.55))
                .opacity(tagline)
        }
    }

    // MARK: Light sweep

    private func sweep(side: CGFloat, progress: Double) -> some View {
        LinearGradient(stops: [.init(color: .clear, location: 0), .init(color: .white.opacity(0.9), location: 0.5),
                               .init(color: .clear, location: 1)], startPoint: .leading, endPoint: .trailing)
            .frame(width: side * 0.26, height: side * 1.6)
            .rotationEffect(.degrees(22))
            .offset(x: side * (-0.8 + 1.6 * easeInOut(progress)))
            .frame(width: side, height: side)
            .mask(PCGamesBrand.glass.resizable())
            .blendMode(.plusLighter)
            .opacity(progress > 0 && progress < 1 ? 0.65 : 0)
    }
}

/// Plays the intro once and reports when it starts leaving (`onExit`) and
/// when it has gone (`onFinish`). A tap skips straight to the exit.
struct PCGamesIntroView: View {
    var onExit: () -> Void = {}
    var onFinish: () -> Void = {}
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var start = Date()
    @State private var skippedAt: Double?

    private var exitAt: Double {
        min(skippedAt ?? .infinity, reduceMotion ? PCGamesIntroScene.reducedMotionExit : PCGamesIntroScene.defaultExit)
    }

    var body: some View {
        TimelineView(.animation) { timeline in
            PCGamesIntroScene(t: timeline.date.timeIntervalSince(start), exitAt: exitAt, reduceMotion: reduceMotion)
        }
        .contentShape(Rectangle())
        .onTapGesture {
            let now = Date().timeIntervalSince(start)
            if now < exitAt { skippedAt = now }
        }
        .task { await landingHaptic() }
        .task(id: exitAt) {
            let wait = exitAt - Date().timeIntervalSince(start)
            if wait > 0 { try? await Task.sleep(nanoseconds: UInt64(wait * 1e9)) }
            guard !Task.isCancelled else { return }
            onExit()
            try? await Task.sleep(nanoseconds: UInt64(PCGamesIntroScene.exitDuration * 1e9))
            guard !Task.isCancelled else { return }
            onFinish()
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("PC Games")
        .accessibilityHint("Double-tap to skip")
        .accessibilityAddTraits(.isButton)
    }

    private func landingHaptic() async {
        #if canImport(UIKit)
        guard !reduceMotion else { return }
        let generator = UIImpactFeedbackGenerator(style: .soft)
        generator.prepare()
        try? await Task.sleep(nanoseconds: UInt64(PCGamesIntroScene.landing * 1e9))
        guard !Task.isCancelled, skippedAt == nil else { return }
        generator.impactOccurred(intensity: 0.9)
        #endif
    }
}

/// Drifting points of light in the logo's colours. Deterministic in `t`.
struct PCGamesMotes: View {
    let t: Double
    var count = 40

    var body: some View {
        Canvas { context, size in
            for i in 0..<count {
                let a = Self.noise(i, 1), b = Self.noise(i, 2), c = Self.noise(i, 3), d = Self.noise(i, 4)
                let rise = 5 + 14 * c
                let x = a * size.width + sin(t * 0.6 + d * 6.283) * 8
                var y = b * size.height - t * rise
                y -= floor(y / size.height) * size.height
                let r = 0.6 + 1.5 * d
                let twinkle = 0.35 + 0.65 * (0.5 + 0.5 * sin(t * (1.2 + 2 * a) + b * 6.283))
                let color = i % 7 == 0 ? PCGamesBrand.ember : (i % 3 == 0 ? PCGamesBrand.ice : PCGamesBrand.blue)
                let dot = CGRect(x: x - r, y: y - r, width: 2 * r, height: 2 * r)
                context.opacity = twinkle * (0.25 + 0.5 * c) * 0.3
                context.fill(Path(ellipseIn: dot.insetBy(dx: -2.5 * r, dy: -2.5 * r)), with: .color(color))
                context.opacity = twinkle * (0.25 + 0.5 * c)
                context.fill(Path(ellipseIn: dot), with: .color(color))
            }
        }
        .allowsHitTesting(false)
    }

    private static func noise(_ i: Int, _ salt: Int) -> Double {
        let v = sin(Double(i) * 12.9898 + Double(salt) * 78.233) * 43758.5453
        return v - floor(v)
    }
}

/// The logo at a fixed size with a soft glow; a light sweep crosses the glass
/// once when it appears.
struct PCGamesLogoMark: View {
    var size: CGFloat
    @State private var swept = false

    var body: some View {
        ZStack {
            PCGamesBrand.logo.resizable()
                .frame(width: size, height: size)
                .blur(radius: size * 0.10)
                .blendMode(.plusLighter)
                .opacity(0.5)
            PCGamesBrand.logo.resizable()
                .frame(width: size, height: size)
            LinearGradient(stops: [.init(color: .clear, location: 0), .init(color: .white.opacity(0.9), location: 0.5),
                                   .init(color: .clear, location: 1)], startPoint: .leading, endPoint: .trailing)
                .frame(width: size * 0.26, height: size * 1.6)
                .rotationEffect(.degrees(22))
                .offset(x: swept ? size * 0.8 : -size * 0.8)
                .frame(width: size, height: size)
                .mask(PCGamesBrand.glass.resizable())
                .blendMode(.plusLighter)
                .opacity(0.6)
        }
        .frame(width: size, height: size)
        .onAppear { withAnimation(.easeInOut(duration: 1.1).delay(0.45)) { swept = true } }
        .accessibilityHidden(true)
    }
}

/// Library title row: logo, name and tagline.
struct PCGamesBrandHeader: View {
    var body: some View {
        HStack(spacing: 6) {
            PCGamesLogoMark(size: 84).padding(.vertical, -14)
            VStack(alignment: .leading, spacing: 4) {
                Text("PC Games")
                    .font(.system(.largeTitle, weight: .heavy))
                    .fontWidth(.expanded)
                    .foregroundStyle(LinearGradient(colors: [.white, PCGamesBrand.ice], startPoint: .top, endPoint: .bottom))
                    .shadow(color: PCGamesBrand.blue.opacity(0.45), radius: 10)
                Text(PCGamesBrand.tagline)
                    .font(.caption2.weight(.semibold))
                    .tracking(2.2)
                    .foregroundStyle(.white.opacity(0.5))
            }
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isHeader)
    }
}

/// Dark room lit by the logo: blue key light top left, warm fill bottom right.
struct PCGamesBackdrop: View {
    var body: some View {
        ZStack {
            PCGamesBrand.night
            RadialGradient(colors: [PCGamesBrand.blue.opacity(0.26), .clear],
                           center: UnitPoint(x: 0.1, y: 0), startRadius: 0, endRadius: 560)
            RadialGradient(colors: [PCGamesBrand.ember.opacity(0.09), .clear],
                           center: UnitPoint(x: 0.95, y: 1), startRadius: 0, endRadius: 440)
            PCGamesMotes(t: 0, count: 26).opacity(0.45)
        }
        .ignoresSafeArea()
    }
}

extension View {
    /// Frosted glass panel with a lit top edge.
    func pcGamesGlassCard() -> some View {
        let shape = RoundedRectangle(cornerRadius: 26, style: .continuous)
        return padding(22)
            .background(.ultraThinMaterial, in: shape)
            .overlay(shape.strokeBorder(LinearGradient(colors: [.white.opacity(0.24), .white.opacity(0.04), PCGamesBrand.blue.opacity(0.22)],
                                                       startPoint: .topLeading, endPoint: .bottomTrailing), lineWidth: 1))
            .shadow(color: .black.opacity(0.45), radius: 24, y: 12)
    }
}
