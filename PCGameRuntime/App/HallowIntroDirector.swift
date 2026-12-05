import AVFoundation
import CoreHaptics
import UIKit

/// Plays the intro's sound and haptics against one shared start time.
@MainActor
final class HallowIntroDirector {
    static let shared = HallowIntroDirector()

    private var engine: CHHapticEngine?
    private var players: [(player: CHHapticPatternPlayer, offset: TimeInterval)] = []
    private var sound: AVAudioPlayer?
    private var prepared = false

    func prepare() {
        guard !prepared else { return }
        prepared = true
        prepareSound()
        prepareHaptics()
    }

    private func prepareSound() {
        do {
            // Ambient: the intro respects the silent switch and mixes with other audio.
            try AVAudioSession.sharedInstance().setCategory(.ambient)
            try AVAudioSession.sharedInstance().setActive(true)
            guard let asset = NSDataAsset(name: "HallowIntroSound") else { return Self.log("sound asset missing") }
            let player = try AVAudioPlayer(data: asset.data)
            player.volume = 0.9
            player.prepareToPlay()
            sound = player
        } catch {
            Self.log("sound: \(error)")
        }
    }

    private func prepareHaptics() {
        guard CHHapticEngine.capabilitiesForHardware().supportsHaptics else { return Self.log("haptics unsupported") }
        do {
            let engine = try CHHapticEngine()
            engine.playsHapticsOnly = true
            engine.isAutoShutdownEnabled = false
            engine.stoppedHandler = { reason in Self.log("haptic engine stopped (\(reason.rawValue))") }
            try engine.start()
            guard let score = NSDataAsset(name: "HallowIntroHaptics") else { return Self.log("haptic score missing") }
            players = try HallowIntroHaptics.parts(from: score.data).map { (try engine.makePlayer(with: $0.pattern), $0.offset) }
            self.engine = engine
        } catch {
            Self.log("haptics: \(error)")
        }
    }

    /// Starts sound and haptics `lead` seconds from now, from `offset` seconds
    /// into the intro; the caller starts the picture at the same instant.
    /// A non-zero offset (Reduce Motion) plays only the signature pulses.
    func start(after lead: TimeInterval, from offset: TimeInterval = 0) {
        if let sound {
            sound.currentTime = offset
            if !sound.play(atTime: sound.deviceCurrentTime + lead) { Self.log("sound did not start") }
        }
        guard let engine else { return }
        let when = engine.currentTime + lead
        if offset > 0 {
            do {
                let pulses = HallowIntro.pulses.map { at in
                    CHHapticEvent(eventType: .hapticTransient, parameters: [
                        CHHapticEventParameter(parameterID: .hapticIntensity, value: 0.9),
                        CHHapticEventParameter(parameterID: .hapticSharpness, value: 0.7)
                    ], relativeTime: at - offset)
                }
                try engine.makePlayer(with: CHHapticPattern(events: pulses, parameters: [])).start(atTime: when)
            } catch { Self.log("haptic pulses: \(error)") }
            return
        }
        var failures = 0
        for part in players {
            do { try part.player.start(atTime: when + part.offset) } catch {
                failures += 1
                Self.log("haptic part at \(part.offset)s: \(error)")
            }
        }
        Self.log("started: \(players.count - failures)/\(players.count) haptic parts, sound \(sound != nil)")
    }

    /// Releases the haptic engine; the sound plays out its reverb tail.
    func finish() {
        players.removeAll()
        engine?.stop()
        engine = nil
    }

    nonisolated static func log(_ message: String) { NSLog("[HALLOW] %@", message) }
}
