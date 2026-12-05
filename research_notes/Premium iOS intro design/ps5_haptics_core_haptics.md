# PS5 DualSense Haptics Engineering and Core Haptics Replication on iPhone

## How does the PS5 DualSense achieve its premium "texture" haptic feeling?

### Takeaway
The DualSense uses Foster-manufactured voice coil actuators (linear resonant actuators) instead of the eccentric rotating mass (ERM) motors found in older controllers. Voice coil actuators move a mass linearly against a spring, functioning like miniature speaker drivers, which allows precise control of amplitude, frequency, and start/stop timing -- enabling texture-like sensations rather than generic buzz.

### Cited Findings
- The DualSense replaces the DualShock 4's spinning off-center weight rumble motors with linear resonant actuators (LRAs) made by Foster in Japan. The voice coil produces a magnetic field that interacts with a permanent magnet, moving it to compress or stretch wave springs. -- [Microcontroller Tips DualSense Teardown](https://www.microcontrollertips.com/tear-down-playstation-5-dualsense-controller-faq)
- Because the motion is back-and-forth rather than rotational, the actuator can start, stop, and change intensity much faster, allowing sharper, one-frame impacts rather than generic rumble. -- [CheatCC: How the DualSense Haptic Motors Work](https://www.cheatcc.com/articles/how-the-dualsense-s-haptic-motors-actually-work/)
- The DualSense integrates vibrotactile and force-feedback actuators tightly packed together; any part that could move while vibrating would create undesired noise. -- [Actronika: What's Under the Hood](https://actronika.com/post/whats-under-the-hood-of-the-dualsense)
- Voice coil motors (VCMs) offer wide-band frequency control, enabling operation across a range of frequencies up to 500 Hz, compared to LRAs that produce maximum vibration force at a single resonant frequency typically above 170 Hz. -- [Meta Haptics Technology](https://developers.meta.com/horizon/design/haptics-technology/); [US Patent 10586431](https://patents.google.com/patent/US10586431)
- The haptic unit in the DualSense is notably larger than the vibration motor found in the DualShock 4. -- [Digit DualSense Teardown](https://www.digit.in/news/gaming/ps5-dualsense-controller-teardown-57161.html)
- Adaptive triggers use a separate spiral motor, not the voice coil actuators -- the trigger mechanism increases or decreases tension independently. -- [TechRadar DualSense Teardown](https://www.techradar.com/news/this-is-how-ps5-dualsense-controller-adaptive-triggers-work)

### Inferences
- The "smooth texture" feeling comes from the voice coil actuator's wide frequency bandwidth. Unlike ERM motors limited to one RPM-to-intensity mapping, VCAs can reproduce complex waveforms across a broad frequency range (potentially up to 500 Hz), enabling simulation of surface textures (sand, rain, mud) as distinct tactile signatures.
- The dual-actuator setup (one per grip) enables spatial haptic effects -- the brain perceives directional feedback, adding to the realism.
- The fast start/stop response of linear actuators means the haptic system can produce crisp transient impacts followed immediately by sustained textures, similar to how Core Haptics layers transient and continuous events.

### Gaps
- No official Sony documentation or developer SDK reference was found specifying the exact frequency response range of the DualSense's Foster actuators.
- The iFixit teardown page was in draft/edit mode and could not be fully accessed for authoritative hardware specifications.


## How can Core Haptics on iPhone replicate this? CHHapticParameterCurve patterns with continuous events

### Takeaway
Core Haptics on iPhone uses a similar linear resonant actuator (the Taptic Engine) and provides continuous events with parameter curves for smooth modulation over time. The key replication strategy is to use `CHHapticEvent` of type `.hapticContinuous` with `CHHapticParameterCurve` objects that smoothly interpolate intensity and sharpness over the event's duration, optionally layering `.hapticTransient` events for accent impacts.

### Cited Findings
- Continuous events last for a specified duration, while transient events are single sharp impulses. Continuous events take the same parameters as transient ones, plus a duration. -- [Donny Wals: Adding Haptics](https://www.donnywals.com/adding-haptics-to-your-app/)
- A `CHHapticParameterCurve` smoothly interpolates a parameter between control points over time. Dynamic parameters are abrupt changes; parameter curves produce much smoother transitions. -- [Donny Wals: Adding Haptics](https://www.donnywals.com/adding-haptics-to-your-app/)
- The pattern is built with `CHHapticPattern(events:parameterCurves:)`, accepting an array of events and an array of parameter curves. -- [Kodeco: Getting Started with Core Haptics](https://www.kodeco.com/10608020-getting-started-with-core-haptics?page=4)
- For values that change in real time based on user input, use `CHHapticAdvancedPatternPlayer` with `sendParameters(_:atTime:)`. For predetermined modulation, use parameter curves baked into the pattern. -- [Core Haptics Patterns Reference](https://tessl.io/registry/thiennc-tesoglobal/ios-skills/files/skills/core-haptics/references/core-haptics-patterns.md)
- The maximum duration of a single continuous haptic event is 30 seconds. -- [Exyte: Creating Haptic Feedback](https://exyte.com/blog/creating-haptic-feedback-with-core-haptics)
- For long patterns, start one player and modulate it rather than rebuilding the pattern for each update, because rebuilding adds latency and breaks playback continuity. -- [Core Haptics Patterns Reference](https://tessl.io/registry/thiennc-tesoglobal/ios-skills/files/skills/core-haptics/references/core-haptics-patterns.md)

### Inferences
- A 6-8 second cinematic intro haptic fits well within the 30-second maximum for continuous events, so a single continuous event can cover the entire duration.
- The DualSense's texture effects can be approximated by shaping both intensity and sharpness curves simultaneously -- varying sharpness creates the "texture change" while intensity modulates perceived strength.
- Layering transient events on top of a continuous event mimics the DualSense's ability to deliver sharp impacts over sustained rumble (like driving over gravel -- sustained road rumble + individual stone impacts).

### Gaps
- No source was found confirming the maximum number of control points allowed in a single `CHHapticParameterCurve`. The framework appears to accept arbitrary numbers, but performance limits are undocumented.


## What intensity values produce STRONG, clearly perceptible haptics on iPhone?

### Takeaway
The intensity parameter ranges from 0.0 (imperceptible) to 1.0 (maximum Taptic Engine output). For clearly perceptible continuous haptics, use base intensity values of 0.7 to 1.0. The common developer mistake of using 0.1-0.3 intensity produces haptics that are barely felt, especially on continuous events. For a premium intro, start the base event at intensity 1.0 and use `hapticIntensityControl` curves (a multiplicative factor) to shape the envelope.

### Cited Findings
- HapticIntensity is the strength of the haptic event, with values between 0 and 1. HapticSharpness describes how tingly or persistent the event feels, also between 0 and 1. -- [Apple Core Haptics Documentation](https://developer.apple.com/documentation/corehaptics)
- HapticIntensityControl is a multiplicative factor (0 to 1) applied to the event's base intensity. A control value of 1 preserves the original intensity; 0.5 halves it. -- [Donny Wals: Adding Haptics](https://www.donnywals.com/adding-haptics-to-your-app/)
- Tutorial examples consistently use intensity 1.0 for transient tap events to get the strongest impact, and 0.7-0.8 for continuous events. -- [Donny Wals: Adding Haptics](https://www.donnywals.com/adding-haptics-to-your-app/)
- The Hacking with Swift explosion example uses intensity 1 and sharpness 0 for the continuous rumble event, and intensity 1 and sharpness 1 for all 16 transient sparkle events. -- [Hacking with Swift: CHHapticParameterCurve](https://www.hackingwithswift.com/example-code/core-haptics/how-to-modify-haptic-events-over-time-using-chhapticparametercurve)
- A kick-style haptic event uses intensity at maximum with sharpness slightly above 0.5. -- [Exyte: Creating Haptic Feedback](https://exyte.com/blog/creating-haptic-feedback-with-core-haptics)
- The WWDC19 session maps intensity to physical force -- a harder bounce should produce higher intensity. -- [Apple WWDC19 Session 810](https://developer.apple.com/videos/play/wwdc2019/810)

### Inferences
- For a premium intro haptic that must be clearly felt: set the base continuous event intensity to 1.0 (maximum), then use a `hapticIntensityControl` parameter curve to sculpt the envelope (fade in from 0.0, swell to 1.0, then taper). This ensures the peak moments are at maximum Taptic Engine output.
- Values below 0.5 on continuous events are very subtle and may be imperceptible through a phone case or while the user's attention is on visuals. For a cinematic intro where the haptic should be unmistakable, keep the effective intensity (base * control) above 0.5 for the "felt" portions.
- The first tap in a rapid sequence may go unperceived (the "ghost effect" noted in WWDC19), so a continuous pre-rumble can "prime" the skin before the main haptic moment.

### Gaps
- No official Apple documentation was found specifying the Taptic Engine's physical output in g-force, displacement, or watts at intensity 1.0. The 0-1 scale is the only documented range.
- No perceptual threshold study specific to iPhone haptics was found that would quantify the minimum perceivable intensity value.


## What is the difference between hapticContinuous and hapticTransient events? When to layer them?

### Takeaway
Transient events are single-cycle sharp impulses (taps, clicks) that cannot have their duration set -- they last one brief cycle. Continuous events sustain over a specified duration (up to 30 seconds) and produce a steady vibration whose character is shaped by intensity and sharpness. Layering them in a single pattern -- a continuous event as the base "texture" with transient events as accents -- is the standard technique for complex, premium-feeling haptic patterns.

### Cited Findings
- Transient: a sharp, compact event that feels like a tap, strike, or impact. It is a single cycle. Continuous: an event that extends over time with a specified duration. -- [Apple WWDC19 Session 810](https://developer.apple.com/videos/play/wwdc2019/810)
- Continuous events take the same intensity and sharpness parameters as transient ones, plus a duration that controls how long the feedback lasts. -- [Donny Wals: Adding Haptics](https://www.donnywals.com/adding-haptics-to-your-app/)
- For transient events, intensity determines their perceived duration (stronger = slightly longer feel). -- [Exyte: Creating Haptic Feedback](https://exyte.com/blog/creating-haptic-feedback-with-core-haptics)
- The Hacking with Swift "explosion" pattern layers a continuous buzz (sharpness 0, intensity 1) with 16 transient pops (sharpness 1, intensity 1) at random times between 0.1 and 1 second. -- [Hacking with Swift: CHHapticParameterCurve](https://www.hackingwithswift.com/example-code/core-haptics/how-to-modify-haptic-events-over-time-using-chhapticparametercurve)
- Kodeco's tutorials build patterns by combining continuous and transient events in a single `CHHapticPattern` -- e.g., rumble and crunch events with transients. -- [Kodeco: Getting Started with Core Haptics](https://www.kodeco.com/10608020-getting-started-with-core-haptics)
- Apple advises treating audio and haptics as "two instruments" that share a tempo but don't have to play identical material. -- [Apple WWDC19 Session 810](https://developer.apple.com/videos/play/wwdc2019/810)

### Inferences
- For a cinematic intro: use a continuous event as the sustained "foundation" texture (the rumble/warmth), and layer transient events at key animation moments (logo reveal, text appearance, visual impacts) for punctuation.
- The transient events riding on top of a continuous base create a tactile richness similar to the DualSense's simultaneous rumble + surface texture.
- Spacing transient events at least 50-100ms apart prevents the "ghost effect" where the first of rapid taps goes unperceived.

### Gaps
- No source was found documenting the exact minimum interval between transient events for both to be perceived.


## What sharpness values create different textures?

### Takeaway
Sharpness controls the character of the haptic feel on a 0-to-1 scale. Low sharpness (0.0-0.3) creates round, warm, organic rumble sensations. Mid sharpness (0.4-0.6) creates balanced mechanical feedback. High sharpness (0.7-1.0) creates crisp, precise, tingly, and more "electrical" sensations. Varying sharpness over time via a parameter curve changes the perceived texture dynamically.

### Cited Findings
- Lower sharpness values feel round and soft. Higher values feel precise, mechanical, and crisp. -- [Apple WWDC19 Session 810](https://developer.apple.com/videos/play/wwdc2019/810)
- Haptic sharpness describes how tingly or persistent the event feels. -- [Apple Core Haptics Documentation](https://developer.apple.com/documentation/corehaptics)
- A sharp haptic feels more urgent to the user, while a less sharp haptic feels very calm. -- [Donny Wals: Adding Haptics](https://www.donnywals.com/adding-haptics-to-your-app/)
- The Hacking with Swift explosion uses sharpness 0 for the continuous rumble (warm, round base) and sharpness 1 for transient pops (crisp sparks). -- [Hacking with Swift: CHHapticParameterCurve](https://www.hackingwithswift.com/example-code/core-haptics/how-to-modify-haptic-events-over-time-using-chhapticparametercurve)
- Lower sharpness with a sustained intensity gives an organic, rumble-like texture. Higher sharpness gives a precise, mechanical texture. -- [Apple WWDC19 Session 810](https://developer.apple.com/videos/play/wwdc2019/810)
- `HapticSharpnessControl` is additive (range -1 to 1), while `HapticIntensityControl` is multiplicative (range 0 to 1). Sharpness control affects only continuous haptics. -- [Apple Core Haptics Documentation](https://developer.apple.com/documentation/corehaptics)

### Inferences
- **Warm rumble (PS5 driving-on-gravel feel):** sharpness 0.0-0.2 with high intensity
- **Smooth mechanical (PS5 walking-on-metal feel):** sharpness 0.4-0.5 with medium-high intensity
- **Crisp/electrical (PS5 rain-on-glass feel):** sharpness 0.8-1.0 with medium intensity
- For a cinematic intro "texture," starting at low sharpness (warm, inviting) and slowly increasing toward mid-range creates a feeling of "something coming to life"
- Sharpness control is additive and only affects continuous events, so a `hapticSharpnessControl` curve can smoothly transition the texture from warm (negative offset) to crisp (positive offset) during playback

### Gaps
- No authoritative source was found that maps specific sharpness values to named physical textures (e.g., "0.3 = leather," "0.7 = glass"). The descriptions are qualitative only.


## How should intensity and sharpness curves be shaped for a 6-8 second cinematic intro?

### Takeaway
Design the curves with three phases: a gradual swell-in (0-2s), a sustained peak with texture variation (2-5s), and a resolved fade-out (5-7s). Use intensity to control perceived strength and sharpness to control texture character. Start subtle and build to a peak that coincides with the visual climax.

### Cited Findings
- A ramp up and down suits smooth, flowing sounds better than sharp transients. -- [Apple WWDC19 Session 810](https://developer.apple.com/videos/play/wwdc2019/810)
- Apple's design framework for haptics is Causality-Harmony-Utility: feedback should match a plausible physical cause, align with visuals and audio, and add value without overwhelming. -- [Apple WWDC19 Session 810](https://developer.apple.com/videos/play/wwdc2019/810)
- Visuals, audio, and haptics must be synchronized. A deliberate latency made a bouncing-ball haptic illusion collapse. -- [Apple WWDC19 Session 810](https://developer.apple.com/videos/play/wwdc2019/810)
- Parameter curves smoothly interpolate between control points, while dynamic parameters produce abrupt changes. -- [Donny Wals: Adding Haptics](https://www.donnywals.com/adding-haptics-to-your-app/)
- The Kodeco tutorial example uses control points at times 0, 0.7, and 1.0 with values 1, 0.5, and 0 for a smooth fade-out over 1 second -- three control points for a 1-second curve. -- [Core Haptics Patterns Reference](https://tessl.io/registry/thiennc-tesoglobal/ios-skills/files/skills/core-haptics/references/core-haptics-patterns.md)

### Inferences
- **Recommended intensity curve shape for a 7-second intro:**
  - 0.0s: intensity control 0.0 (silent start)
  - 0.5s: intensity control 0.15 (barely perceptible warmth begins)
  - 1.5s: intensity control 0.5 (building presence)
  - 2.5s: intensity control 0.85 (approaching peak)
  - 3.0s: intensity control 1.0 (full peak -- align with visual climax)
  - 4.5s: intensity control 0.9 (sustained plateau with slight texture)
  - 5.5s: intensity control 0.7 (beginning resolution)
  - 6.5s: intensity control 0.3 (fading)
  - 7.0s: intensity control 0.0 (silence)
  
- **Recommended sharpness curve shape:**
  - 0.0s: sharpness control -0.3 (extra warm/round start)
  - 2.0s: sharpness control 0.0 (neutral)
  - 3.0s: sharpness control 0.3 (crisp peak matching intensity peak)
  - 5.0s: sharpness control 0.1 (returning to warm)
  - 7.0s: sharpness control -0.2 (warm fade)
  
- **Layered transient accents** (3-5 total, at key animation beats):
  - At logo reveal: intensity 1.0, sharpness 0.8
  - At text appearance: intensity 0.8, sharpness 0.6
  - At final flourish: intensity 1.0, sharpness 1.0

- For smooth interpolation over 7 seconds, 8-10 control points on the intensity curve and 5-6 on the sharpness curve should produce natural-feeling modulation without discontinuities.

### Gaps
- No source was found that specifies an optimal control-point density for smooth interpolation in `CHHapticParameterCurve`. The above recommendations are extrapolated from shorter examples.
- No authoritative source validates the specific numerical curve shapes above -- they are inferred from design principles and should be tuned on a physical device.


## Complete code example: CHHapticPattern with CHHapticParameterCurve for a premium 7-second continuous haptic

### Takeaway
Below is a synthesized code pattern based on the documented API and values from multiple sources. It creates a single continuous haptic event spanning 7 seconds at full base intensity and moderate sharpness, with intensity and sharpness parameter curves that shape the envelope for a cinematic swell-and-fade, plus three transient accent events at key moments.

### Cited Findings
- Pattern initialization uses `CHHapticPattern(events:parameterCurves:)`. -- [Kodeco: Getting Started with Core Haptics](https://www.kodeco.com/10608020-getting-started-with-core-haptics?page=4)
- `CHHapticParameterCurve` takes a parameterID, an array of `ControlPoint` objects (each with relativeTime and value), and a relativeTime for the curve itself. -- [Hacking with Swift: CHHapticParameterCurve](https://www.hackingwithswift.com/example-code/core-haptics/how-to-modify-haptic-events-over-time-using-chhapticparametercurve)
- `hapticIntensityControl` is multiplicative (0-1); `hapticSharpnessControl` is additive (-1 to 1) and affects continuous events only. -- [Apple Core Haptics Documentation](https://developer.apple.com/documentation/corehaptics)
- Continuous event maximum duration is 30 seconds. -- [Exyte: Creating Haptic Feedback](https://exyte.com/blog/creating-haptic-feedback-with-core-haptics)
- Start one player and modulate it rather than rebuilding patterns. -- [Core Haptics Patterns Reference](https://tessl.io/registry/thiennc-tesoglobal/ios-skills/files/skills/core-haptics/references/core-haptics-patterns.md)
- Hacking with Swift uses intensity 1 and sharpness 0 for a continuous base rumble. -- [Hacking with Swift: CHHapticParameterCurve](https://www.hackingwithswift.com/example-code/core-haptics/how-to-modify-haptic-events-over-time-using-chhapticparametercurve)
- Donny Wals documents that a continuous event with sharpness 1 and intensity 0.8 with dynamic parameters at times 0, 1, 2, 2.5 with values 0.3, 1, 0.5, 1 (3 seconds total) is a viable pattern. -- [Donny Wals: Adding Haptics](https://www.donnywals.com/adding-haptics-to-your-app/)

### Synthesized Code Example

```swift
import CoreHaptics

final class CinematicIntroHaptic {
    private var engine: CHHapticEngine?
    
    func prepareEngine() throws {
        guard CHHapticEngine.capabilitiesForHardware().supportsHaptics else {
            return
        }
        engine = try CHHapticEngine()
        engine?.isAutoShutdownEnabled = false  // Keep alive for timed playback
        try engine?.start()
        
        // Handle engine reset
        engine?.resetHandler = { [weak self] in
            try? self?.engine?.start()
        }
    }
    
    func playCinematicIntro() throws {
        guard let engine = engine else { return }
        
        // === CONTINUOUS BASE EVENT ===
        // Full intensity base, moderate-low sharpness for warm foundation
        // Curves will shape the actual envelope
        let baseEvent = CHHapticEvent(
            eventType: .hapticContinuous,
            parameters: [
                CHHapticEventParameter(parameterID: .hapticIntensity, value: 1.0),
                CHHapticEventParameter(parameterID: .hapticSharpness, value: 0.3)
            ],
            relativeTime: 0,
            duration: 7.0
        )
        
        // === INTENSITY CURVE (multiplicative, 0-1) ===
        // Slow swell -> peak -> sustained -> fade
        let intensityCurve = CHHapticParameterCurve(
            parameterID: .hapticIntensityControl,
            controlPoints: [
                .init(relativeTime: 0.0,  value: 0.0),   // Silent start
                .init(relativeTime: 0.5,  value: 0.15),  // Barely perceptible warmth
                .init(relativeTime: 1.5,  value: 0.5),   // Building presence
                .init(relativeTime: 2.5,  value: 0.85),  // Approaching peak
                .init(relativeTime: 3.0,  value: 1.0),   // FULL PEAK (visual climax)
                .init(relativeTime: 4.5,  value: 0.9),   // Sustained plateau
                .init(relativeTime: 5.5,  value: 0.7),   // Begin resolution
                .init(relativeTime: 6.5,  value: 0.3),   // Fading
                .init(relativeTime: 7.0,  value: 0.0)    // Clean end
            ],
            relativeTime: 0
        )
        
        // === SHARPNESS CURVE (additive, -1 to 1) ===
        // Warm start -> crisp peak -> warm fade
        let sharpnessCurve = CHHapticParameterCurve(
            parameterID: .hapticSharpnessControl,
            controlPoints: [
                .init(relativeTime: 0.0,  value: -0.2),  // Extra warm/round
                .init(relativeTime: 2.0,  value: 0.0),   // Neutral
                .init(relativeTime: 3.0,  value: 0.4),   // Crisp at peak
                .init(relativeTime: 5.0,  value: 0.1),   // Returning warm
                .init(relativeTime: 7.0,  value: -0.2)   // Warm fade out
            ],
            relativeTime: 0
        )
        
        // === TRANSIENT ACCENT EVENTS ===
        // Layered at key animation moments for punctuation
        
        // Accent 1: Initial presence (e.g., first visual element appears)
        let accent1 = CHHapticEvent(
            eventType: .hapticTransient,
            parameters: [
                CHHapticEventParameter(parameterID: .hapticIntensity, value: 0.7),
                CHHapticEventParameter(parameterID: .hapticSharpness, value: 0.5)
            ],
            relativeTime: 1.5
        )
        
        // Accent 2: Logo reveal (main impact moment)
        let accent2 = CHHapticEvent(
            eventType: .hapticTransient,
            parameters: [
                CHHapticEventParameter(parameterID: .hapticIntensity, value: 1.0),
                CHHapticEventParameter(parameterID: .hapticSharpness, value: 0.8)
            ],
            relativeTime: 3.0
        )
        
        // Accent 3: Final flourish
        let accent3 = CHHapticEvent(
            eventType: .hapticTransient,
            parameters: [
                CHHapticEventParameter(parameterID: .hapticIntensity, value: 1.0),
                CHHapticEventParameter(parameterID: .hapticSharpness, value: 1.0)
            ],
            relativeTime: 5.0
        )
        
        // === BUILD AND PLAY ===
        let pattern = try CHHapticPattern(
            events: [baseEvent, accent1, accent2, accent3],
            parameterCurves: [intensityCurve, sharpnessCurve]
        )
        
        let player = try engine.makePlayer(with: pattern)
        try player.start(atTime: CHHapticTimeImmediate)
    }
}
```

### Inferences
- Setting the base event intensity to 1.0 and sculpting with the intensity control curve ensures the peak moments hit maximum Taptic Engine output. This is the opposite of the common mistake where developers set base intensity low (0.1-0.3) and then have no headroom for the curve to produce perceivable haptics.
- The 9 control points on the intensity curve and 5 on the sharpness curve provide smooth interpolation over 7 seconds without excessive complexity.
- Transient accents at 1.5s, 3.0s, and 5.0s provide three punctuation moments spaced far enough apart (1.5s minimum gap) to each be distinctly perceived.

### Gaps
- The code above is synthesized from documented API patterns and has not been tested on a physical device. The exact curve values will need tuning on hardware.
- Whether `hapticSharpnessControl` curve is supported identically to `hapticIntensityControl` curve in `CHHapticParameterCurve` needs verification -- most examples only demonstrate intensity curves.


## How many control points should a parameter curve have for smooth interpolation?

### Takeaway
Documented examples use 2-4 control points for 1-3 second patterns. For a 7-second pattern, 8-10 control points on the primary (intensity) curve and 5-6 on secondary (sharpness) curves should produce smooth, continuous modulation. Core Haptics linearly interpolates between control points.

### Cited Findings
- Hacking with Swift uses 2 control points for a 1-second fade: (time 0, value 1) and (time 1, value 0). -- [Hacking with Swift: CHHapticParameterCurve](https://www.hackingwithswift.com/example-code/core-haptics/how-to-modify-haptic-events-over-time-using-chhapticparametercurve)
- Donny Wals uses 4 control points for a 3-second pattern: times 0, 1, 2, 3 with values 0, 1, 0.5, 1. -- [Donny Wals: Adding Haptics](https://www.donnywals.com/adding-haptics-to-your-app/)
- The Core Haptics patterns reference uses 3 control points for a 1-second curve: (0, 1), (0.7, 0.5), (1, 0). -- [Core Haptics Patterns Reference](https://tessl.io/registry/thiennc-tesoglobal/ios-skills/files/skills/core-haptics/references/core-haptics-patterns.md)

### Inferences
- The observed ratio is roughly 1-2 control points per second of pattern duration. For 7 seconds, that suggests 7-14 control points for full expressiveness.
- Fewer control points create broader, more gradual sweeps (cinematic feel). More control points create complex texture variations.
- Linear interpolation between points means sharp direction changes at control points -- if a completely smooth S-curve is desired, add intermediate points at the inflection regions.

### Gaps
- No documentation was found on the maximum number of control points supported by `CHHapticParameterCurve` or any performance degradation with high point counts.
- No documentation confirms whether Core Haptics uses linear or some other interpolation method between control points, though all examples assume linear interpolation.


## Maximum haptic intensity the iPhone Taptic Engine can produce

### Takeaway
The software maximum is intensity 1.0 in Core Haptics. No official Apple documentation specifies the hardware output in physical units (g-force, displacement, etc.). To use maximum output effectively: set base event intensity to 1.0 and use intensity control curves to shape the envelope, rather than setting a low base and trying to boost it.

### Cited Findings
- HapticIntensity ranges from 0 to 1, with 1.0 being the maximum a developer can request. -- [Apple Core Haptics Documentation](https://developer.apple.com/documentation/corehaptics)
- HapticIntensityControl is multiplicative (0-1), applied to the event's base intensity. A base of 1.0 with a control of 1.0 yields the absolute maximum output. -- [Donny Wals: Adding Haptics](https://www.donnywals.com/adding-haptics-to-your-app/)
- Core Haptics requires iPhone 8 or newer. The Taptic Engine is a linear resonant actuator. -- [Apple WWDC19 Session 810](https://developer.apple.com/videos/play/wwdc2019/810)
- The Taptic Engine is designed for low frequencies that people feel but don't hear. A sound can fall below hearing while the haptic is still felt. -- [Apple WWDC19 Session 810](https://developer.apple.com/videos/play/wwdc2019/810)

### Inferences
- Effective intensity = base intensity * intensity control. To hit maximum: base = 1.0, control = 1.0.
- The Taptic Engine in newer iPhones (iPhone 14 Pro and later) may produce stronger output than older models, but Apple does not differentiate intensity scales by device model -- 1.0 is always the maximum available on the current hardware.
- For patterns that need variation, always start at base 1.0 and reduce with curves. Never start low and try to exceed 1.0 -- values are clamped.

### Gaps
- No teardown or specification sheet was found documenting the Taptic Engine's peak output in g-force, newtons, or displacement across iPhone generations.
- Whether newer iPhones (e.g., iPhone 15 Pro, iPhone 16 Pro) have physically stronger Taptic Engines than iPhone 8 is not documented in any found source.


## AHAP File Format for the Cinematic Intro Pattern

### Takeaway
The same pattern can be expressed as an AHAP (Apple Haptic and Audio Pattern) JSON file, which is useful for designer iteration without recompiling. The AHAP format uses `ParameterCurve` objects with `ParameterCurveControlPoints`.

### Cited Findings
- AHAP files use JSON format with a Version field and a Pattern array containing Event and ParameterCurve entries. -- [Apple: Representing Haptic Patterns in AHAP Files](https://developer.apple.com/documentation/corehaptics/representing-haptic-patterns-in-ahap-files)
- Play AHAP files with `engine.playPattern(from:)` using a bundled file URL. -- [Donny Wals: Adding Haptics](https://www.donnywals.com/adding-haptics-to-your-app/)

### Synthesized AHAP Example

```json
{
    "Version": 1.0,
    "Pattern": [
        {
            "Event": {
                "Time": 0.0,
                "EventType": "HapticContinuous",
                "EventDuration": 7.0,
                "EventParameters": [
                    { "ParameterID": "HapticIntensity", "ParameterValue": 1.0 },
                    { "ParameterID": "HapticSharpness", "ParameterValue": 0.3 }
                ]
            }
        },
        {
            "Event": {
                "Time": 1.5,
                "EventType": "HapticTransient",
                "EventParameters": [
                    { "ParameterID": "HapticIntensity", "ParameterValue": 0.7 },
                    { "ParameterID": "HapticSharpness", "ParameterValue": 0.5 }
                ]
            }
        },
        {
            "Event": {
                "Time": 3.0,
                "EventType": "HapticTransient",
                "EventParameters": [
                    { "ParameterID": "HapticIntensity", "ParameterValue": 1.0 },
                    { "ParameterID": "HapticSharpness", "ParameterValue": 0.8 }
                ]
            }
        },
        {
            "Event": {
                "Time": 5.0,
                "EventType": "HapticTransient",
                "EventParameters": [
                    { "ParameterID": "HapticIntensity", "ParameterValue": 1.0 },
                    { "ParameterID": "HapticSharpness", "ParameterValue": 1.0 }
                ]
            }
        },
        {
            "ParameterCurve": {
                "ParameterID": "HapticIntensityControl",
                "Time": 0.0,
                "ParameterCurveControlPoints": [
                    { "Time": 0.0,  "ParameterValue": 0.0  },
                    { "Time": 0.5,  "ParameterValue": 0.15 },
                    { "Time": 1.5,  "ParameterValue": 0.5  },
                    { "Time": 2.5,  "ParameterValue": 0.85 },
                    { "Time": 3.0,  "ParameterValue": 1.0  },
                    { "Time": 4.5,  "ParameterValue": 0.9  },
                    { "Time": 5.5,  "ParameterValue": 0.7  },
                    { "Time": 6.5,  "ParameterValue": 0.3  },
                    { "Time": 7.0,  "ParameterValue": 0.0  }
                ]
            }
        },
        {
            "ParameterCurve": {
                "ParameterID": "HapticSharpnessControl",
                "Time": 0.0,
                "ParameterCurveControlPoints": [
                    { "Time": 0.0,  "ParameterValue": -0.2 },
                    { "Time": 2.0,  "ParameterValue": 0.0  },
                    { "Time": 3.0,  "ParameterValue": 0.4  },
                    { "Time": 5.0,  "ParameterValue": 0.1  },
                    { "Time": 7.0,  "ParameterValue": -0.2 }
                ]
            }
        }
    ]
}
```

### Inferences
- AHAP files enable rapid haptic prototyping -- designers can adjust control point values in JSON without touching Swift code or recompiling.
- The AHAP file can be loaded and played in a single line: `try engine.playPattern(from: Bundle.main.url(forResource: "intro", withExtension: "ahap")!)`

### Gaps
- Whether `HapticSharpnessControl` is supported as a `ParameterCurve` ParameterID in AHAP format (vs. only as a dynamic parameter) needs verification against the current Apple documentation.
