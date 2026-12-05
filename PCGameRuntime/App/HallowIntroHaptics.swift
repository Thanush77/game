import CoreHaptics
import Foundation

/// The intro's haptic score, rendered by IntroTools/RenderSound.
///
/// The score is stored as one-second parts so each pattern is small enough
/// for Core Haptics to accept in a single send. Every part has up to two
/// layers: `Texture`, a continuous rumble shaped by intensity and sharpness
/// curves, and `Impulses`, the transient accents. They play on separate
/// players because intensity curves would also scale the transients.
enum HallowIntroHaptics {
    struct Part {
        let offset: TimeInterval
        let pattern: CHHapticPattern
    }

    static func parts(from json: Data) throws -> [Part] {
        guard let chunks = try JSONSerialization.jsonObject(with: json) as? [[String: Any]] else {
            throw CocoaError(.fileReadCorruptFile)
        }
        var parts: [Part] = []
        for chunk in chunks {
            let offset = chunk["Offset"] as? Double ?? 0
            for layer in ["Texture", "Impulses"] {
                guard let ahap = chunk[layer] as? [String: Any] else { continue }
                let dictionary = Dictionary(uniqueKeysWithValues: ahap.map { (CHHapticPattern.Key(rawValue: $0.key), $0.value) })
                parts.append(Part(offset: offset, pattern: try CHHapticPattern(dictionary: dictionary)))
            }
        }
        return parts
    }
}
