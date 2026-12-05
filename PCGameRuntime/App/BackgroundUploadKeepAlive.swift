// SPDX-License-Identifier: GPL-2.0-or-later
// Development builds only: keeps PC Games running while a game upload is in
// progress with the screen off, by playing silence (UIBackgroundModes audio).
// Apple does not accept this for a non-audio App Store app; the store build
// must use BGContinuedProcessingTask (iOS 26 SDK) instead.
import AVFoundation

@MainActor final class BackgroundUploadKeepAlive {
    static let shared = BackgroundUploadKeepAlive()
    private var player: AVAudioPlayer?
    private var interruption: NSObjectProtocol?

    func start() {
        guard player == nil else { return }
        do {
            // Mixes with other audio and never interrupts it.
            try AVAudioSession.sharedInstance().setCategory(.playback, options: [.mixWithOthers])
            try AVAudioSession.sharedInstance().setActive(true)
            let player = try AVAudioPlayer(data: Self.silence())
            player.numberOfLoops = -1; player.volume = 0
            player.play()
            self.player = player
            // A call or another app's audio pauses playback; resume afterwards.
            interruption = NotificationCenter.default.addObserver(forName: AVAudioSession.interruptionNotification,
                object: nil, queue: .main) { [weak self] note in
                let raw = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt
                guard raw == AVAudioSession.InterruptionType.ended.rawValue else { return }
                Task { @MainActor in
                    try? AVAudioSession.sharedInstance().setActive(true); self?.player?.play()
                }
            }
        } catch { player = nil }
    }

    func stop() {
        if let interruption { NotificationCenter.default.removeObserver(interruption) }
        interruption = nil
        player?.stop(); player = nil
        try? AVAudioSession.sharedInstance().setActive(false, options: [.notifyOthersOnDeactivation])
    }

    /// One second of 8 kHz mono 16-bit silence as a WAV file.
    private static func silence() -> Data {
        let rate: UInt32 = 8000, samples = rate
        var data = Data()
        func append<T: FixedWidthInteger>(_ value: T) { withUnsafeBytes(of: value.littleEndian) { data.append(contentsOf: $0) } }
        data.append(contentsOf: Array("RIFF".utf8)); append(UInt32(36 + samples * 2))
        data.append(contentsOf: Array("WAVEfmt ".utf8)); append(UInt32(16)); append(UInt16(1)); append(UInt16(1))
        append(rate); append(rate * 2); append(UInt16(2)); append(UInt16(16))
        data.append(contentsOf: Array("data".utf8)); append(UInt32(samples * 2))
        data.append(Data(count: Int(samples * 2)))
        return data
    }
}
