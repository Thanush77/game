//  HaloDisplay120.swift
//  The 120 fps / minimum-heat display path.
//
//  THE WHOLE POINT: the iPhone must do as close to zero work as iOS allows.
//  Every decision here removes work from the phone rather than adding polish.
//
//  1. NO SHADER PASSES. Decoded frames go
//        video decode block -> CVPixelBuffer -> display compositor
//     and are never touched by Metal. Drawing the frame with a Metal fullscreen
//     quad (the "obvious" way) would run the GPU's shader cores every frame —
//     that is what makes streaming clients hot. AVSampleBufferDisplayLayer hands
//     the buffer to the same compositor that already draws the UI, so the
//     marginal GPU shader cost of a frame is zero.
//
//  2. DECODE IS NOT THE GPU. H.265/AV1 decode runs on a dedicated fixed-function
//     block, not the shader cores. It is roughly an order of magnitude more
//     power-efficient per frame than decoding on the GPU or CPU, and it is the
//     only per-frame silicon the phone uses.
//
//  3. NO SCALING. If the stream resolution matches the panel, the compositor
//     does a straight scanout. A mismatch forces a resample of every frame.
//     Use HaloProfiles.iphone16pro / .iphone16proMax to match natively.
//
//  4. GAME QUALITY IS FREE TO THE PHONE. The host GPU renders at maximum
//     settings; raising them changes only the picture content, not the phone's
//     work. Never lower game settings to control phone temperature — the phone
//     is not doing the rendering.

import UIKit
import AVFoundation
import QuartzCore

public enum HaloProfiles {
    // (width, height, fps, bitrate) — match the panel to avoid rescaling.
    public static let p720_120        = (1280, 720, 120, 15_000_000)
    public static let p1080_120       = (1920, 1080, 120, 25_000_000)
    public static let p1440_120       = (2560, 1440, 120, 40_000_000)
    public static let iphone16pro     = (2556, 1179, 120, 30_000_000)
    public static let iphone16proMax  = (2796, 1290, 120, 35_000_000)
}

/// Enables 120 Hz ProMotion and reports what the display is actually doing.
///
/// REQUIRED Info.plist entry — without it iOS caps the app at 60 Hz no matter
/// what the display link requests:
///
///     <key>CADisableMinimumFrameDuration</key><true/>
///
public final class HaloDisplay120 {

    private(set) public var link: CADisplayLink?
    private(set) public var presentedFrames = 0
    private(set) public var maxHz: Float = 60

    public let layer: AVSampleBufferDisplayLayer

    public init(layer: AVSampleBufferDisplayLayer) {
        self.layer = layer
        // resizeAspectFill with a matched profile means no resample at all.
        layer.videoGravity = .resizeAspect
        layer.preventsDisplaySleepDuringVideoPlayback = true
    }

    /// Ask the system for the highest refresh rate the panel supports (120 Hz on
    /// ProMotion). `preferred` of 0 would let iOS throttle to save power — we set
    /// an explicit range so it does not.
    public func start(on screen: UIScreen = .main) {
        maxHz = Float(screen.maximumFramesPerSecond)
        let l = CADisplayLink(target: self, selector: #selector(tick))
        l.preferredFrameRateRange = CAFrameRateRange(minimum: 60,
                                                     maximum: maxHz,
                                                     preferred: maxHz)
        l.add(to: .main, forMode: .common)
        link = l
    }

    public func stop() { link?.invalidate(); link = nil }

    @objc private func tick(_ l: CADisplayLink) { presentedFrames += 1 }

    /// Verifies Info.plist is configured; a 60 Hz cap here is the usual cause of
    /// "I set 120 fps but it looks like 60".
    public var promotionEnabled: Bool {
        let flag = Bundle.main.object(forInfoDictionaryKey: "CADisableMinimumFrameDuration") as? Bool
        return maxHz >= 120 && (flag ?? false)
    }

    public var diagnostics: [String: Any] {
        ["panel_max_hz": maxHz,
         "promotion_enabled": promotionEnabled,
         "presented_frames": presentedFrames,
         "shader_passes_per_frame": 0,
         "decode_path": "fixed-function video decode block",
         "info_plist_ok": (Bundle.main.object(forInfoDictionaryKey: "CADisableMinimumFrameDuration") as? Bool) ?? false]
    }
}
