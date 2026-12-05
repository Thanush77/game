# Hyper haptics: a Core Haptics design playbook for a 7-second cinematic iPhone intro

Scope: the iPhone Taptic Engine only (a single linear resonant actuator, LRA), iOS 17–26, iPhone 17 Pro Max. The local SDK checked was iPhoneOS18.1.sdk (`/Applications/Xcode.app/.../iPhoneOS18.1.sdk/System/Library/Frameworks/CoreHaptics.framework/Headers`). Header quotes below come from that SDK. No iOS 26 SDK was available locally, so I could not check what changed in Core Haptics in iOS 26.

Note on sourcing: "Cited Findings" are facts from the linked source. "Inferences" hold my own synthesis and the parameter recipes. They are starting values to tune on the device, not published Apple numbers.

---

## 1. Apple's "F1 The Movie" haptic trailer: how it was made, what it felt like, how it is synced

### Takeaway
Apple released a roughly two-minute haptic trailer in June 2025. It played only in the Apple TV app on iOS 18.4 or later. Under the hood, the HLS master playlist points to an AHAP file through a custom `#EXT-X-SESSION-DATA` tag, and the Apple TV app plays that file in time with the video. Apple has published no engineering details. Reviewers said the engine "roar" and revs felt like a physical ramp in the hands, and that bounces, crashes and sharp turns landed as precise pulses "synced perfectly to every frame".

### Cited Findings
- Release and access: an iPhone-only haptic trailer in the Apple TV app (TV+ tab banner, or the film's detail page). It needs "iOS 18.4 or later". — [9to5Mac, 11 Jun 2025](https://9to5mac.com/2025/06/11/apple-f1-movie-haptic-trailer/)
- What it felt like (9to5Mac): "you can feel the roar of the car's engine in your hands"; "When the engine revs, you can feel the ramp up physically in your hands"; in a ping-pong scene "each bounce is punctuated by a haptic effect"; "The intensity and feelings perfectly match what you are watching on screen." The verdict: "You probably wouldn't want to watch a whole film this way, but it makes for a compelling and unique trailer gimmick." — [9to5Mac](https://9to5mac.com/2025/06/11/apple-f1-movie-haptic-trailer/)
- What it felt like (racinggames.gg): the trailer "begins with a soft buzz from a seatbelt clicking or a ball bouncing on the wall", and the vibrations "increase as things get more intense". The engine, crashes and sharp turns "come alive with precise haptic pulses" that are "synced perfectly to every frame". The reviewer compares it to DBOX motion seats. Criticisms: some phones "didn't vibrate even when all the technical conditions were met", it worked only if the trailer "was played perfectly", and some people joked that it felt like a "restaurant pager". It runs about two minutes. — [racinggames.gg](https://racinggames.gg/article/apples-f1-haptic-trailer-might-be-a-gimmick-but-its-a-brilliant-one)
- What Hi-Fi's headline: "Apple's trailer for F1 The Movie has an innovative feature – and I was shocked how good it is". A search snippet says the reviewer was impressed by "the speed and precision of the haptic effects". I could not load the full article. — [What Hi-Fi](https://www.whathifi.com/tv-home-cinema/apples-trailer-for-f1-the-movie-has-an-innovative-feature-and-i-was-shocked-how-good-it-is)
- Trade press called it "the world's first haptic film trailer" (headline). — [TVBEurope](https://www.tvbeurope.com/media-consumption/apple-releases-worlds-first-haptic-film-trailer)
- Delivery mechanism: the trailer's HLS master manifest contains `#EXT-X-SESSION-DATA:DATA-ID="com.apple.hls.haptics.url",VALUE="https://[redacted].apple.com/[redacted]/apx_touch_clip_0516.ahap",LANGUAGE="en-US"`. The `.ahap` file held the timing and intensity data behind the engine rumbles and crash impacts. Safari on iPhone did not play haptics from the same manifest. The author suspects the Apple TV app has its own logic for syncing. — [Mux blog](https://www.mux.com/blog/how-apple-made-the-f1-movie-trailer-literally-shake-things-up); same tag reported by [Diagnal](https://www.diagnal.com/?p=11643)
- Apple's own outlets described it only as showing "the precision and fidelity of the Taptic Engine" (as relayed by 9to5Mac). They gave no technical breakdown. — [9to5Mac](https://9to5mac.com/2025/06/11/apple-f1-movie-haptic-trailer/)

### Inferences
- The production model is a single, hand-authored (or tool-assisted) AHAP track timed to a fixed media timeline. That matches our case: a 7-second intro with a pre-rendered soundtrack is the same problem at a smaller scale. One AHAP file (or a few layered ones) authored against the soundtrack's timeline, started on the same clock as the audio, is the right architecture.
- The descriptions people singled out tell us what to aim for: (1) a felt low "roar" that ramps with the revs, meaning continuous low-sharpness energy with rising intensity and sharpness; (2) crisp, frame-accurate punctuation on discrete events (bounces, crashes, seatbelt click), meaning transients; (3) a quiet opening that escalates, meaning contrast and an energy arc. The "restaurant pager" jokes are the failure mode: steady, unmodulated buzzing.
- Apple chose a two-minute piece for a haptic novelty. Our 7 seconds is short enough that fatigue is not a risk, so we can spend more intensity than a UI would. We should still save the peak (1.0) for one or two moments.

### Gaps
- No Apple engineering talk, newsroom post or developer documentation explains how the Apple TV app syncs the AHAP to AVPlayer, which clock it uses, or how seeking and pausing are handled. `com.apple.hls.haptics.url` is not documented for third-party AVPlayer use, as far as I found.
- The contents of the AHAP file (event counts, whether it uses transients or continuous events, parameter curves) have not been published. Nobody I found posted the JSON.
- I found no source saying the trailer played in Apple Wallet. Only the Apple TV app is documented.
- I found no review that names gear shifts specifically. Reviews describe engine revs, crashes, sharp turns, bounces and a seatbelt click.

---

## 2. Apple's design guidance: WWDC19 "Introducing Core Haptics" (520), WWDC19 "Expanding the Sensory Experience with Core Haptics" (223), WWDC21 "Practice audio haptic design" (10278), and the HIG

### Takeaway
Apple's framework rests on three principles: causality, harmony and utility. Audio and haptics are "two instruments, one that you can hear and one that you can feel". They need not play the same notes, but they must keep the same tempo. Sharp attacks pair with transients, and smooth swells pair with continuous ramps. Moderation and synchrony matter more than raw strength.

### Cited Findings
- Causality: "for feedback to be useful it must be obvious what caused it". Design by imagining "what it would feel and sound like if what you interact with would be a physical object." — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Harmony: "things should feel the way they look, the way they sound". Latency between visuals and feedback "is clearly broken, and the illusion of a real bouncing ball is completely not there." — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Utility: "Use moderation. Don't add sound and haptics just because you can." Too much feedback "will overwhelm people, and it will diminish the value of what's really important." — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Two instruments: haptics and audio are "two instruments, one that you can hear and one that you can feel". They "don't always necessarily have to play the same thing, but they do have to play in the same tempo." — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Matching haptic type to the sound: "For a sharp transient, a chime with a sharp attack will probably work really well… But if we have a sound that's much smoother… a continuous haptic ramping up and down probably works better." "These are not hard rules." — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Anticipation by offset: in the Apple Watch alarm, the haptic ramps up first and then stops, and the sound follows "as an answer to the haptic". — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Masking ("ghost") effect: when four transient taps are played in sequence, people often miss the first one: "the sequence of four taps is actually reported as a triple tap only". Apple suggests using a light first tap as a primer that "wake[s] up the skin". — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Scale with physics: in the bouncing-ball demo, intensity tracks impact velocity ("The harder the ball hits the edge, the more intense the haptic and the louder the audio"), and the bounce uses a high-sharpness transient. — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Sharpness has no audio analogue. It runs from "a very round and organic feel at 0" to "a more crisp and precise feel at 1". Low sharpness on a continuous event is "organic or rumble-like", and high sharpness is "more precise and more mechanical". — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/), [WWDC19 520](https://developer.apple.com/videos/play/wwdc2019/520/)
- Process: "The best results come when sound, haptics, and visuals are designed hand in hand." Imagine the app being used "a hundred times more" and cut whatever doesn't hold up. — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- WWDC21 restates the principles: "Our senses work best when they are coherent, consistent, and working together"; "A small ball should feel small and sound small. A large ball ought to sound and feel heavier". "Reserve haptics and audio for significant moments". — [WWDC21 10278](https://developer.apple.com/videos/play/wwdc2021/10278/)
- WWDC21 shield case study: three transients paired with continuous, progressive audio gave "no harmony between the two senses". A continuous haptic progression felt like "a good transformation for gaining a shield". The fix kept the continuous haptic and paired it with the preferred audio through an `AudioCustom` event in the AHAP. The shield animation is 500 ms, and the haptic player starts before the visual animation is added. — [WWDC21 10278](https://developer.apple.com/videos/play/wwdc2021/10278/)
- WWDC21 texture: a rolling texture is a 2-second AHAP of "nearly 100 entries". Its intensity is updated every frame from ball speed, and it loops seamlessly through `CHHapticAdvancedPatternPlayer` looping. The visual dot grid was made denser to match how dense the haptic felt. Testing note: the Simulator has no haptics, so test on iPhone 8 or later "with the ringer on and volume high". — [WWDC21 10278](https://developer.apple.com/videos/play/wwdc2021/10278/)
- HIG: "match the intensity and sharpness of a haptic with the intensity and sharpness of the animation it accompanies"; "Avoid overusing haptics… the best haptic experience is one that people may not be conscious of, but miss when it's turned off"; "Make haptics optional"; make sure haptics "don't disrupt experiences involving device features like the camera, gyroscope, or microphone." Sharpness conveys "soft, rounded, or organic" versus "crisp, precise, or mechanical". — [Apple HIG, Playing haptics (JSON source)](https://developer.apple.com/tutorials/data/design/human-interface-guidelines/playing-haptics.json) / [HIG page](https://developer.apple.com/design/human-interface-guidelines/playing-haptics)
- HIG: "In most apps, prefer playing short haptics that complement discrete events… long-running haptics in an app can dilute the meaning of the feedback". — [Apple HIG](https://developer.apple.com/design/human-interface-guidelines/playing-haptics)

### Inferences
- For a launch intro, "utility" means a short, single, intentional story arc (ignition, build, drop, hit, settle), not haptics on every visual change. Under the "two instruments" idea, the haptic track should be scored as its own part against the music's tempo map, hitting downbeats and accents. It should not copy the waveform.
- The WWDC21 shield lesson applies directly to risers. If the soundtrack has a progressive swell, use a continuous event with rising curves. Use a transient train only if the audio itself has rhythmic pulses.
- The "ghost tap" finding gives a practical trick: put a light primer transient (intensity about 0.3–0.4) 60–120 ms before the first big hit, so the hit is felt in full rather than half-masked. The timing is my estimate; Apple gave no number.

### Gaps
- Apple publishes no numeric design values (ms spacing, recommended intensities) in these sessions. The WWDC transcripts include only examples such as an intensity dynamic parameter of 0.3 at 0.5 s.
- The WWDC21 session never shows the shield or texture AHAP parameter values.

---

## 3. Audio-to-haptic conversion: Apple, Meta Haptics Studio (ex-Lofelt), Nice Vibrations, Interhaptics and open tools

### Takeaway
Every tool follows the same recipe. A loudness (RMS) envelope becomes continuous intensity. Spectral content becomes sharpness (via zero-crossing rate, a band-limited frequency envelope, or clamping). Onset detection becomes transients ("emphasis"). Settings documented by the one open tool I found: 10 ms frames, an onset threshold of about 1.5 (1.0–1.2 to catch more percussive detail), a minimum transient gap of 50 ms, a silence floor of about 0.02, and about 16 intensity-curve points per second. Apple itself ships pre-authored haptic tracks keyed to specific recordings (Music Haptics), not a live converter. Hand-polishing after the automatic pass is standard.

### Cited Findings
- Apple Music Haptics (iOS 18) "plays haptic tracks along with audio tracks based on the Now Playing Session". Apps opt in with the `MusicHapticsSupported` Info.plist key and identify the track by ISRC (`MPNowPlayingInfoPropertyInternationalStandardRecordingCode`). `MAMusicHapticsManager.checkHapticTrackAvailability(forMediaMatchingCode:)` reports "whether a specific media track with the supplied ISRC has an available haptic track." — iOS 18.1 SDK header `MediaAccessibility.framework/Headers/MAMusicHaptics.h` (Apple doc, URL not separately fetched: [MAMusicHapticsManager](https://developer.apple.com/documentation/mediaaccessibility/mamusichapticsmanager))
- Music Haptics plays "taps, textures, and refined vibrations" to the music. It needs iPhone 12 or later on iOS 18 and works in Apple Music, Apple Music Classical, Shazam and supported third-party apps. Apple added playlists such as "Haptics Beats", "Haptics Bass" and "Haptics Vibrations". — [9to5Mac](https://9to5mac.com/2024/06/11/apple-music-in-ios-18-gets-two-new-features/), [PhoneArena](https://phonearena.com/news/ios-18-music-haptics_id162703)
- Apple's sync-friendly path: an AHAP can contain an `AudioCustom` event with `EventWaveformPath` (a bundle-relative audio file) alongside haptic events. Volume is set by the `AudioVolume` parameter. — [Apple, Representing haptic patterns in AHAP files](https://developer.apple.com/documentation/corehaptics/representing-haptic-patterns-in-ahap-files.md); used in the shield demo of [WWDC21 10278](https://developer.apple.com/videos/play/wwdc2021/10278/)
- Meta Haptics Studio (the successor to Lofelt Studio) analyses audio when a clip is added and produces amplitude envelopes, frequency envelopes and "emphasis" breakpoints. Amplitude has Gain and Resolution controls ("A lower resolution value will result in a smoother envelope with fewer breakpoints"). Emphasis has a Sensitivity control (how many emphasis points) and Envelope Reduction (how far the underlying amplitude is pushed down under each emphasis point, so the point stands out). Frequency has an Audio Filter (the band analysed) and a Haptic Output clamp: "Clamping the value from 0-20% will produce only lower, smoother vibrations… 80-100% will produce only higher, sharper vibrations." — [Meta, Haptics Studio feature walkthrough](https://developers.meta.com/horizon/documentation/unity/unity-haptics-studio-feature-walkthrough/)
- Meta: emphasis points "can either replace short rises in the amplitude envelope, such as a click, or they can add texture on top of a longer modulation, such as an engine sputtering while running." — [Meta walkthrough](https://developers.meta.com/horizon/documentation/unity/unity-haptics-studio-feature-walkthrough/)
- A Meta Haptics Studio tutorial suggests an Audio Filter of 700–2000 Hz for metallic sounds, to "focus on the upper harmonics typical of metallic objects" (search excerpt). — [Brown VR Wiki, Meta Haptics Studio tutorial](https://www.vrwiki.cs.brown.edu/vr-development-software/vr-user-experience/meta-haptics-studio-interactions-tutorial)
- Open-source converter (haptify) documented defaults: analysis frame of 10 ms; "an RMS loudness envelope is computed per frame; energy-flux onset detection finds percussive hits"; onset threshold 1.5 ("lower finds more taps"; 1.0–1.2 suggested for missed percussive detail); minimum gap between transients 50 ms; envelope exponent (gamma) 1.0 ("<1.0 boosts quiet passages"); silence threshold 0.02; intensity-curve density 16 points per second of audio; "the zero-crossing rate estimates how sharp each moment feels", emitted as a sharpness curve on iOS; sustained passages become continuous events "shaped by an intensity curve" and simplified with Ramer-Douglas-Peucker. — [haptify on pub.dev](https://pub.dev/packages/haptify)
- Nice Vibrations (the Lofelt-based Unity library from More Mountains) uses AHAP for "complete control over intensity and sharpness over time". On Android only control-point-based AHAPs work, because of hardware and API limits. — [Nice Vibrations docs, advanced patterns](https://nice-vibrations-docs.moremountains.com/advanced-patterns.html), [platform specifics](https://nice-vibrations-docs.moremountains.com/platform-specifics.html)
- PlayStation's Returnal haptic designer treated the DualSense actuators like a loudspeaker, so "the same principles and techniques used for designing sound" applied. Rain pulses were "procedurally synthesised at runtime" so they could be tuned in-game. — [PlayStation Blog](https://blog.playstation.com/2021/05/13/how-housemarque-created-returnals-immersive-dualsense-controller-effects/)

### Inferences
- A recommended converter pipeline for the 7-second soundtrack (my synthesis of the sources above):
  1. Split the soundtrack into stems if you can (sub/kick, mids, high percussion and sparkle). Most "hyper" feel comes from feeding different stems to different haptic roles. Sub and bass drive continuous intensity. Kick and impacts drive transients. Hats and sparkles drive sparse, high-sharpness transients.
  2. Intensity envelope: RMS over 10 ms frames, with attack about 5–10 ms and release about 60–120 ms on the follower. These attack and release values are my estimates; the tools don't publish them. Apply gamma 0.6–0.8, because low-end energy feels weak on an LRA and gamma below 1 lifts it. Gate at a silence threshold of about 0.02–0.05. Then normalise so the loudest section reaches 1.0.
  3. Sharpness: map spectral centroid or zero-crossing rate into 0.1–0.9, and clamp sustained beds to 0.05–0.35 (rumble). High sharpness on long continuous beds tends to read as buzz (see section 7).
  4. Transients: spectral-flux onsets with a threshold of 1.2–1.5 and a minimum gap of at least 50 ms. Set intensity from the onset strength and sharpness from the onset's centroid (kick 0.3–0.5, snare and clap 0.6–0.8, metal and glass 0.85–1.0).
  5. Duck the continuous bed by 30–50% for 30–60 ms under each big transient (Meta's "envelope reduction"), so the hit stands out.
  6. Simplify the curves to about 16 points per second and hand-edit the peaks.
- Use the automatic pass only as a starting draft. Every source (Meta, Apple's shield example, Returnal's in-game tuning) relies on editing and device testing afterwards.

### Gaps
- I could not find documentation on Interhaptics' audio-to-haptic analysis parameters or its iOS export path in this pass.
- I found no public documentation of Lofelt's own algorithm (envelope attack and release constants, emphasis thresholds), nor of how Meta Haptics Studio exports to AHAP for iPhone. Nice Vibrations' platform page is deprecated and doesn't describe the conversion.
- Apple has not documented how Music Haptics tracks are authored (by hand, automatically, or a mix). The API only shows they are pre-made assets keyed by ISRC.
- I found no source for envelope-follower attack and release times; the values above are my estimates.

---

## 4. Technical and perceptual limits of the iPhone Taptic Engine, and keeping haptics in sync

### Takeaway
Intensity and sharpness are normalised 0–1 controls. Intensity is "perceived intensity (volume)". Sharpness "may map to frequency, frequency content (i.e., filtering), or some other signal processing", so it is not a direct Hz control. The actuator rings for about 20–50 ms after a short drive (Android data), so transients closer than about 50 ms start to blur. Peak human sensitivity is near 250 Hz. Apple documents no limit on event count or control points. Error -4899 is a generic "lack of memory" failure. The key sync fact: Core Haptics engine time "doesn't correlate" with AVAudioPlayer's clock. Put the audio inside the haptic engine (an `AudioCustom` event or a registered audio resource) and start every player at the same `engine.currentTime + lead`.

### Cited Findings
Parameters and envelopes (SDK header, CHHapticParameter.h):
- `HapticIntensity`: "The perceived intensity (volume) of a haptic event. Range: 0.0 (maximum attenuation) to 1.0 (no attenuation)." — iOS 18.1 SDK `CHHapticParameter.h`; see also [Apple AHAP reference](https://developer.apple.com/documentation/corehaptics/representing-haptic-patterns-in-ahap-files.md)
- `HapticSharpness`: "Depending on the event's signal content, this may map to frequency, frequency content (i.e., filtering), or some other signal processing. Range: 0.0 (least sharp) to 1.0 (most sharp)." — iOS 18.1 SDK `CHHapticParameter.h`
- `AttackTime`, `DecayTime`, `ReleaseTime`: each 0–1, "default: 0.0 (shortest…). Higher values increase the time exponentially." Decay takes effect only when `Sustained` = 0. `Sustained` = 1 (the default) gives an attack/release envelope over the full duration, and 0 gives attack/decay with no sustain. — iOS 18.1 SDK `CHHapticParameter.h`
- Normalisation: "A value of 0 doesn't mean that the parameter has no effect… It's a normalized value that maps to the minimum value the system supports". Out-of-range values in an AHAP are clamped, and unsupported keys are ignored. — [Apple AHAP reference](https://developer.apple.com/documentation/corehaptics/representing-haptic-patterns-in-ahap-files.md)
- Dynamic and curve parameters: `HapticIntensityControl` (0–1, multiplicative); `HapticSharpnessControl` (−1 to 1, additive, and it "affects only continuous haptics"); attack, decay and release controls (−1 to 1, additive). — [Apple AHAP reference](https://developer.apple.com/documentation/corehaptics/representing-haptic-patterns-in-ahap-files.md)
- Parameter curves "interpolate linearly between parameter values". They "apply to all events in a pattern; it isn't possible to apply one to only a single event." — [Apple, CHHapticParameterCurve](https://developer.apple.com/documentation/corehaptics/chhapticparametercurve.md)
- Transient events "complete on their own". If a transient is given a longer duration, the pattern is "padded" out. A continuous event with duration 0 has "no fixed end". Pattern duration is "the start time of the pattern's last event or parameter, plus that event's duration". — iOS 18.1 SDK `CHHapticEvent.h`, `CHHapticPattern.h`
- `playbackRate` (advanced player) "scales the relative times of all events and parameters… as well as the durations of Continuous events". — iOS 18.1 SDK `CHHapticPatternPlayer.h`
- Overlapping events "mix". — [WWDC19 520](https://developer.apple.com/videos/play/wwdc2019/520/)

Limits and errors:
- Error codes from the SDK: `CHHapticErrorCodeMemoryError = -4899` "The operation failed due to lack of memory"; `ResourceNotAvailable = -4825` "could not be completed due to a limit on available resources"; `InsufficientPower = -4897` "failed due to power restrictions"; `BadParameterEntry = -4831` (invalid parameter or parameter-curve entry); `InvalidEventDuration = -4823`; `EngineNotRunning = -4805`; `ServerInterrupted = -4811`; `FileNotFound = -4851`. — iOS 18.1 SDK `CHHapticErrors.h`; [Apple, CHHapticError.Code](https://developer.apple.com/documentation/corehaptics/chhapticerror/code)
- I found no published Apple limit on events per pattern or control points per curve. The class docs list `controlPoints` as an array with no maximum. — [Apple, CHHapticParameterCurve](https://developer.apple.com/documentation/corehaptics/chhapticparametercurve.md)
- Apple's own example texture is about 100 entries over 2 s (about 50 events per second) and plays fine. — [WWDC21 10278](https://developer.apple.com/videos/play/wwdc2021/10278/)

Perception and actuator physics:
- An LRA keeps ringing after its input stops. A good keyclick signal "should last between 10 to 20 milliseconds. However, the actuator may continue to ring for another 20 to 50 milliseconds after a 20-millisecond input… has ended." — [Android Developers, Haptics design principles](https://developer.android.com/develop/ui/views/haptics/haptics-principles)
- Practical minimum spacing used by tools: haptify's default "Minimum ms between transients (default 50)". — [haptify](https://pub.dev/packages/haptify)
- Masking: in a run of four quick taps, the first is often not perceived. — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Skin sensitivity: the Pacinian channel peaks near 250 Hz and spans roughly 65–400 Hz at the fingertip (Makous et al. 1995). Thresholds from 63–250 Hz are attributed to the Pacinian channel and 8–31.5 Hz to non-Pacinian channels (Morioka et al. 2008). These come from search excerpts of the papers. — [Makous et al., via PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC6577777), [Morioka, Whitehouse & Griffin (Southampton)](https://eprints.soton.ac.uk/58637/1/14594_DJW_MM_MJG_2008_Vibrotactile_thresholds_at_finger_forearm_toe_and_heel.pdf)
- Taptic Engine frequency: a secondary guide says the engine's "natural range" is about 100–250 Hz and that Core Haptics exposes no direct Hz control. Apple publishes no spec. — [HackerNoon iOS haptics guide](https://hackernoon.com/the-ios-guide-to-haptic-feedback) (secondary, unverified)
- Accuracy: a laser-vibrometry study found Core Haptics on the iPhone Taptic Engine reproduced target frequencies more accurately than Android coin motors. — [NSF PAR study](https://par.nsf.gov/servlets/purl/10301927)

Latency and sync:
- Immediate mode plays "at the soonest possible moment with the minimal latency". Scheduled mode takes "an absolute timestamp" to "synchronize this event with some other systems such as another audio player or a game event or a graphics event". UIKit feedback generators sit on Core Haptics and "share the same low-latency performance characteristics". Apple gives no figure in ms. — [WWDC19 520](https://developer.apple.com/videos/play/wwdc2019/520/)
- `currentTime`: "The absolute time… to use for scheduling haptic and audio events." Note: "The Core Haptics engine time doesn't correlate to time used in media playback classes from other frameworks, such as AVAudioPlayer." — [Apple, CHHapticEngine.currentTime](https://developer.apple.com/documentation/corehaptics/chhapticengine/currenttime.md)
- `CHHapticEngine(audioSession:)` binds the engine to an `AVAudioSession`. Engines sharing a session "will have identical audio behavior with regard to interruptions". — iOS 18.1 SDK `CHHapticEngine.h`
- `registerAudioResource(_:options:)` registers an audio file as a custom waveform for audio events. Options are `UseVolumeEnvelope` (ramps playback in and out "for preventing clicks"; default true) and `LoopEnabled` (default false). In an AHAP you point to the file with `EventWaveformPath`. — [Apple, registerAudioResource](https://developer.apple.com/documentation/corehaptics/chhapticengine/registeraudioresource(_:options:).md), iOS 18.1 SDK `CHHapticEngine.h`
- `isAutoShutdownEnabled`: when on, the engine stops idle hardware, which "may affect the start times of the pattern players… if the engine has to resume from its shutdown state." It is off by default. — iOS 18.1 SDK `CHHapticEngine.h`
- `resetHandler`: after a haptic-server failure, "the client must release all haptic pattern players and recreate them". `stoppedHandler` reasons include audio-session interruption, app suspended, idle timeout and system error. — iOS 18.1 SDK `CHHapticEngine.h`
- A blog claims about 20 ms audio-tactile simultaneity windows and 8–15 ms onset latency on iPhone 13 Pro, but cites no source. Treat as unverified. — [omr.it.com blog](https://omr.it.com/blog/haptic-feedback-timing-audio-tactile-synchronization/)

### Inferences
- **Spacing rules of thumb** (from the 20–50 ms ring-down plus the 50 ms tool default):
  - Accents meant to be felt as separate taps: at least 60–80 ms apart. Big impacts: at least 120 ms apart, so each one decays before the next.
  - 30–50 ms spacing (about 20–33 Hz) blurs into a textured "grain" or purr. That suits engine or rattle texture, not distinct accents.
  - Below about 25 ms (above about 40 Hz), trains merge into a buzz. Avoid that unless a short, deliberate snarl is the goal.
  - Use one transient for ghost-tap priming (section 2).
- **Intensity is perceptually compressive.** Values below about 0.3 are barely felt on a held phone. Most felt "contrast" sits between about 0.4 and 1.0, so use about 0.35–0.5 as the "quiet" level, about 0.6–0.75 as body, and 0.9–1.0 only for peaks. These ranges come from design practice and should be tuned on the 17 Pro Max.
- **Sharpness:** keep beds and rumbles at 0.0–0.35, punches at 0.4–0.7, and clicks, glass and sparkle at 0.8–1.0. `HapticSharpnessControl` curves change only continuous events, so set each transient's sharpness individually.
- **Curve cross-talk:** because curves and dynamic parameters act on the whole pattern, author layers as separate patterns played by separate players. For example, a "body" pattern holds the continuous events plus curves, and an "accents" pattern holds the transients. Start all players at the same engine timestamp. Otherwise a fade-down intensity curve on the rumble will also weaken every accent that lands in that window.
- **Ending curves:** end every intensity curve at 1.0 and every sharpness curve at 0.0, in case the last value persists after the curve ends. This is defensive; I could not confirm how values hold after a curve finishes.
- **Size limits and -4899:** a 7-second intro (about 100–300 events plus a handful of curves) is well within what Apple's own demo uses. If -4899 or -4825 appears, the usual fixes are fewer events (merge micro-transients into a continuous event with an intensity curve), fewer or shorter curves, splitting the pattern into time-sliced players, and making players once ahead of time rather than per frame. Some developers keep curves to 16 points or fewer; I could not verify that limit (see Gaps), but splitting long curves into several `ParameterCurve` entries is harmless.
- **Sync recipe for the intro** (my synthesis of the documented APIs):
  1. Create the engine with the app's `AVAudioSession`. Disable auto-shutdown. Start the engine before the splash appears, during app launch.
  2. Put the soundtrack in the haptic engine's clock domain, either as an `AudioCustom` event in the AHAP (`EventWaveformPath`) or as a registered resource played by its own player. If the file already has clean edges, turn off `UseVolumeEnvelope` so the first transient isn't softened.
  3. Make all players ahead of time. Then call `t0 = engine.currentTime + 0.05…0.10` and `start(atTime: t0)` on every player (audio, body, accents).
  4. Drive the real-time animation from the same clock: on each display-link tick, `progress = (engine.currentTime − t0) / 7.0`. Don't use a separate `CACurrentMediaTime` timeline, because Apple says the clocks don't correlate.
  5. If you must use AVAudioPlayer or AVPlayer for the music, calibrate the offset on the device, using the slow-motion camera or by recording the phone with a contact mic. Expect to re-tune per iOS release.

```swift
import CoreHaptics
import AVFoundation
import QuartzCore

final class IntroHaptics {
    private let engine: CHHapticEngine
    private var players: [CHHapticPatternPlayer] = []
    private(set) var t0: TimeInterval = 0

    init() throws {
        engine = try CHHapticEngine(audioSession: .sharedInstance())
        engine.isAutoShutdownEnabled = false          // avoid wake-up latency shifting start times
        engine.stoppedHandler = { reason in /* log; mark engine as needing restart */ }
        engine.resetHandler = { [weak self] in        // server reset: restart + rebuild players
            try? self?.engine.start(); /* re-make players */
        }
        try engine.start()                             // do this early, before the splash
    }

    func prepare(bodyAHAP: URL, accentsAHAP: URL, soundtrack: URL) throws {
        let audioID = try engine.registerAudioResource(
            soundtrack, options: [CHHapticAudioResourceKeyUseVolumeEnvelope: false])
        let audio = CHHapticEvent(audioResourceID: audioID,
                                  parameters: [CHHapticEventParameter(parameterID: .audioVolume, value: 1.0)],
                                  relativeTime: 0)
        let patterns = [try CHHapticPattern(events: [audio], parameters: []),
                        try CHHapticPattern(contentsOf: bodyAHAP),      // iOS 16+
                        try CHHapticPattern(contentsOf: accentsAHAP)]
        players = try patterns.map { try engine.makePlayer(with: $0) }
    }

    /// Starts audio + all haptic layers on one clock; returns the shared start time.
    @discardableResult
    func play(lead: TimeInterval = 0.08) throws -> TimeInterval {
        t0 = engine.currentTime + lead
        for p in players { try p.start(atTime: t0) }
        return t0
    }

    /// Call from CADisplayLink to drive the animation on the haptic/audio clock.
    var elapsed: TimeInterval { engine.currentTime - t0 }
}
```

### Gaps
- No official numbers for the Taptic Engine's resonant frequency, its usable band for continuous events, or the Hz each sharpness value maps to. The arXiv iPhone vibration study ([arXiv 2206.10309](https://arxiv.org/abs/2206.10309)) measured an iPhone 12 Pro Max with Core Haptics, but I could not read its figures. No iPhone 17 Pro Max measurements were found.
- No published maximum for events per pattern, control points per curve, or pattern memory. I found no developer thread tying -4899 to pattern size. The SDK only says "lack of memory".
- No official latency figure (ms) for immediate start or for audio-to-haptic offset.
- The relationship between `engine.currentTime` and host time (`mach_absolute_time` / `CACurrentMediaTime`) is not documented.
- The maximum length or size of `AudioCustom` resources is not documented in the sources I found.
- I found no rigorous perceptual study of the minimum tap spacing on an iPhone LRA. The 50–80 ms guidance is inferred from Android ring-down data and tool defaults.

---

## 5. PS5 DualSense haptic design (Astro's Playroom, Returnal) and how to approximate it on one LRA

### Takeaway
DualSense designers describe haptics as surface-specific "textures": hard, clicky metal; light, spread-out sand; thin, localised ice; "pins and needles" for a sandstorm. They "choreograph" contrast across a level and hold back maximum power for rare moments. The DualSense has two voice-coil actuators driven like audio, so stereo placement and its built-in speaker are not available on iPhone. The texture vocabulary carries over: shape grain density, spacing irregularity, sharpness and envelope.

### Cited Findings
- Astro's Playroom grew out of about 80 tech demos built on early DualSense prototypes, each focused on a small sensation such as walking on grass or firing a gun. — [CGMagazine interview with Team Asobi](https://www.cgmagonline.com/interviews/the-team-behind-the-astros-playroom)
- Director Nicolas Doucet described designing levels with a kind of "choreography" so the haptic contrast as players move through them feels as strong as possible. The team worked as intensive beta testers for the controller's haptics. These are search excerpts from launch-era interviews, and exact attribution among them is uncertain. — [CGMagazine](https://www.cgmagonline.com/interviews/the-team-behind-the-astros-playroom), [Newshub](https://newshub.co.nz/home/entertainment/2020/11/ps5-game-astro-s-playroom-is-a-love-letter-to-playstation-says-director-nicolas-doucet.html)
- Reviewers' texture vocabulary for Astro's Playroom: metal surfaces give "hard, clicky footsteps"; beach sand is "lighter and more spread out"; skating on ice gives "a thinner, localized sensation" and "grinding across a slick surface"; the sandstorm feels "like pins and needles, if pins and needles were nice," with the speaker adding a rattle of sand grains. These are search excerpts across these previews, and which outlet said which line is uncertain. — [GameSpot preview](https://www.Gamespot.Com/articles/astros-playroom-preview---a-dualsense-showcase/1100-6483779/), [TheGamer](https://www.thegamer.com/astros-playroom-cooling-springs-ps5-gameplay-and-dualsense-impressions/), [Inverse](https://inverse.com/gaming/ps5-dualsense-astros-playroom-impressions), [Stevivor](https://stevivor.com/previews/astros-playroom-preview-first-impressions-of-the-ps5s-dualsense)
- Returnal (Housemarque and PlayStation Creative Services Group): three pillars, Immersion, Communication and Power. Strong haptics were "reserved power for when it was needed", above a "middle-ground baseline", so big moments "take the player by surprise". Obolites give "individual granular taps". Rain pulses are "procedurally synthesised at runtime". The Killsight shot uses a maximised pulse for "a real sense of kickback". Landing hardness scales how strongly the impact is felt. — [PlayStation Blog](https://blog.playstation.com/2021/05/13/how-housemarque-created-returnals-immersive-dualsense-controller-effects/)
- Android's guidance: "Rich haptics can also be produced by sequencing clear haptics primitives in varied amplitudes and intervals." — [Android Developers](https://developer.android.com/develop/ui/views/haptics/haptics-principles)

### Inferences
Approximations on a single iPhone LRA (my parameter suggestions; tune on device):

| Texture | Core Haptics recipe |
|---|---|
| Rain | Sparse random transients, 40–180 ms apart (Poisson-like, never periodic). Intensity 0.15–0.45 (random), sharpness 0.55–0.85. Optionally a faint continuous bed at intensity 0.1, sharpness 0.4. Irregular timing is what reads as "natural". |
| Sand / gravel | Dense transient grain 30–45 ms apart with ±30% jitter. Intensity 0.2–0.35, sharpness 0.3–0.5. Underlay continuous at intensity 0.2, sharpness 0.2. "Spread out" means low peak and high density. |
| Metal footstep / clank | One transient at intensity 0.9–1.0, sharpness 0.85–1.0, then a second at +25–35 ms (intensity 0.4, sharpness 1.0) for "ring". Optionally a continuous tail of 80–120 ms, sharpness 0.9, intensity 0.3 with fast release. |
| Glass / ice | Thin and localised: high sharpness (0.9–1.0) and low intensity (0.25–0.5). Short continuous scrape segments (60–150 ms) with a sharpness curve wobbling ±0.15. Avoid low-sharpness body. |
| Tension / bowstring | Continuous at sharpness 0.4–0.6, intensity rising slowly 0.2 to 0.7 over 1–2 s. Add a faint transient tick every 120–200 ms, accelerating, for a "creak". |
| Sandstorm ("pins and needles") | Continuous at sharpness 0.7, intensity 0.25–0.35, plus a dense random high-sharpness grain (20–35 ms, intensity 0.15–0.3). Keep it short; long high-sharpness beds risk the "buzzy" numbness from section 7. |

- What doesn't transfer: left/right placement (one actuator), adaptive triggers, and the controller speaker. On iPhone, the soundtrack has to do the speaker's job. Tight audio-haptic layering, such as the sand rattle sound on top of the haptic grain, is what sells the texture.
- Doucet's "choreography of contrast" and Housemarque's "reserved power" both point the same way for a 7-second intro: plan an energy curve with a deliberate low baseline and one or two peaks.

### Gaps
- I did not find a GDC talk or PlayStation Blog post by Team Asobi with technical haptic parameters (frequencies, waveforms). DualSense content is audio-rate waveform data, and those design numbers are not public.
- No direct source covers "glass" or "tension" textures in Astro's Playroom; those recipes are extrapolated.

---

## 6. Patterns that feel "hyper" or powerful: recipes with parameter values

### Takeaway
Power comes from contrast and layering, not from constant 1.0. The building blocks: (a) the impact, a sharp transient at full intensity layered with a low-sharpness continuous body that decays quickly; (b) the rumble, low sharpness and high intensity, modulated; (c) the riser, rising intensity and sharpness plus an accelerating transient train; (d) the drop, 150–300 ms of true silence before the hit. Use high sharpness only for accents and sparkle.

### Cited Findings
- The ingredients Apple documents: transients ("a gavel… striking… momentary"), continuous events (rumble, "background texture"), intensity, sharpness, attack, decay and release envelopes, and intensity and sharpness curves for gradual change. Overlapping events mix. — [WWDC19 520](https://developer.apple.com/videos/play/wwdc2019/520/), iOS 18.1 SDK `CHHapticParameter.h`, [Apple AHAP reference](https://developer.apple.com/documentation/corehaptics/representing-haptic-patterns-in-ahap-files.md)
- WWDC19 names continuous low sharpness as "organic or rumble-like" and cites a racetrack "turbo mode" rumble as a continuous-event use. — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Apple pairs a smooth, progressive sound with a continuous ramp rather than transients (the shield case). — [WWDC21 10278](https://developer.apple.com/videos/play/wwdc2021/10278/)
- "Reserved power" and a "middle-ground baseline" make the big moments surprising. — [PlayStation Blog, Returnal](https://blog.playstation.com/2021/05/13/how-housemarque-created-returnals-immersive-dualsense-controller-effects/)
- Apple's Watch alarm uses a haptic that leads and then stops, with the sound "as an answer", to build anticipation. — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Meta's best practices: leave "whitespace", brief pauses where the skin can rest, so haptics stay impactful. Avoid long, overlapping continuous effects that cause fatigue. — [Meta, Haptics best practices](https://developers.meta.com/horizon/design/haptics-best-practices/)

### Inferences
All values below are my recommended starting points, built from the cited mechanics. Tune them on an iPhone 17 Pro Max in hand, with the soundtrack at performance volume.

**A. Cinematic impact ("hit")**: a layered transient plus a decaying continuous body.
- t = 0: transient, intensity 1.0, sharpness 0.55–0.7 (the "crack").
- t = 0: continuous, 0.35–0.7 s, intensity 1.0, sharpness 0.05–0.15 (the "body"), with an intensity curve 1.0 → 0.6 in the first 80 ms, then → 0 by the end (exponential-looking via 4–5 points).
- Optional t = +0.09 to +0.12 s: a secondary transient at intensity 0.5, sharpness 0.3 (the "bounce", the way a sub-bass hit rebounds).
- Precede it with 150–300 ms of silence (the "drop") and a primer tap at about −90 ms (intensity 0.3, sharpness 0.5).

**B. Rumble (engine or sub bed)**
- Continuous at sharpness 0.1–0.25 and intensity 0.6–0.8. Add slow amplitude modulation (a "throb") with an intensity curve oscillating ±0.15–0.25 at 6–12 Hz, meaning control points every 40–80 ms.
- For firing-cylinder grain, overlay transients at 12–25 Hz (40–80 ms spacing), intensity 0.25–0.4, sharpness 0.15–0.3, in a separate accents pattern.
- Note on "20–60 Hz AM": with 20–50 ms of LRA ring-down, amplitude modulation above about 25 Hz smears into steady buzz. Get the felt "engine frequency" from the transient grain rate (15–25 Hz) instead of trying to modulate the continuous event at 40–60 Hz.
- Revs: raise `HapticSharpnessControl` by +0.2 to +0.4 and intensity toward 1.0 over 250–400 ms, then drop back. This is the F1 "ramp up in your hands" effect.

**C. Riser (build-up, 1.5–2.5 s)**
- Continuous bed: intensity curve 0.25 → 1.0 (ease-in: slow first, steep last 20%), sharpness control 0.0 → +0.5.
- Accelerating transient train: interval 180 → 50 ms (geometric, ratio about 0.85–0.9), intensity 0.35 → 0.9, sharpness 0.35 → 0.85.
- End the riser exactly 150–300 ms before the downbeat and cut everything (the drop).

**D. Drop**
- 150–300 ms of absolute silence (no events, every continuous event ended), then a maximum hit (recipe A). Silence works as an instrument here. This is the single biggest "hyper" multiplier available on a phone.

**E. Heartbeat**
- "Lub" transient at intensity 0.8, sharpness 0.3, then "dub" at +120–150 ms with intensity 0.55, sharpness 0.2. Each can take a short continuous body of 60–80 ms (intensity 0.5, sharpness 0.05) for weight. Repeat at 60–90 BPM (period 0.67–1.0 s), speeding up toward the climax.

**F. Shimmer / sparkle (logo reveal, glints)**
- Sparse transients 60–140 ms apart with random jitter, intensity 0.2–0.45 (falling over 400–700 ms), sharpness 0.85–1.0. Never periodic, and no continuous bed beneath. Pair with high-frequency audio sparkle.

**G. Lock-in / final accent ("logo lands")**
- A double tap: intensity 0.85, sharpness 0.6 at t = 0, then intensity 0.45, sharpness 0.8 at +80–100 ms. Then silence. Ending on silence makes the experience feel "finished".

**Suggested 7-second intro timeline** (assumes a soundtrack with ignition, build, drop, hit and logo shimmer):

| Time (s) | Section | Haptic content |
|---|---|---|
| 0.00–0.30 | Silence | Nothing (contrast baseline) |
| 0.30 | Primer | Transient, intensity 0.3, sharpness 0.5 |
| 0.40 | Ignition | Impact (recipe A, scaled to intensity 0.85) |
| 0.55–3.00 | Engine bed | Rumble (recipe B) with one rev at about 1.5 s |
| 3.00–5.20 | Riser | Recipe C |
| 5.20–5.45 | Drop | Silence |
| 5.45 | Hero hit | Recipe A at full 1.0 plus the bounce tap |
| 6.00–6.60 | Shimmer | Recipe F |
| 6.75 | Lock-in | Recipe G |
| 6.85–7.00 | Silence | Nothing |

AHAP sketch of the **body layer** (continuous events and curves only; the transient trains go in a separate accents pattern, see section 4):

```json
{
  "Version": 1.0,
  "Pattern": [
    { "Event": { "Time": 0.40, "EventType": "HapticContinuous", "EventDuration": 2.60,
      "EventParameters": [
        { "ParameterID": "HapticIntensity", "ParameterValue": 0.80 },
        { "ParameterID": "HapticSharpness", "ParameterValue": 0.15 } ] } },
    { "ParameterCurve": { "ParameterID": "HapticIntensityControl", "Time": 0.40,
      "ParameterCurveControlPoints": [
        { "Time": 0.00, "ParameterValue": 0.00 },
        { "Time": 0.15, "ParameterValue": 0.70 },
        { "Time": 1.05, "ParameterValue": 0.75 },
        { "Time": 1.35, "ParameterValue": 1.00 },
        { "Time": 1.70, "ParameterValue": 0.70 },
        { "Time": 2.45, "ParameterValue": 0.75 },
        { "Time": 2.60, "ParameterValue": 1.00 } ] } },
    { "ParameterCurve": { "ParameterID": "HapticSharpnessControl", "Time": 0.40,
      "ParameterCurveControlPoints": [
        { "Time": 0.00, "ParameterValue": -0.10 },
        { "Time": 1.05, "ParameterValue": -0.05 },
        { "Time": 1.35, "ParameterValue": 0.35 },
        { "Time": 1.70, "ParameterValue": 0.00 },
        { "Time": 2.60, "ParameterValue": 0.00 } ] } },

    { "Event": { "Time": 3.00, "EventType": "HapticContinuous", "EventDuration": 2.20,
      "EventParameters": [
        { "ParameterID": "HapticIntensity", "ParameterValue": 1.00 },
        { "ParameterID": "HapticSharpness", "ParameterValue": 0.30 } ] } },
    { "ParameterCurve": { "ParameterID": "HapticIntensityControl", "Time": 3.00,
      "ParameterCurveControlPoints": [
        { "Time": 0.00, "ParameterValue": 0.25 },
        { "Time": 1.20, "ParameterValue": 0.45 },
        { "Time": 1.80, "ParameterValue": 0.70 },
        { "Time": 2.20, "ParameterValue": 1.00 } ] } },
    { "ParameterCurve": { "ParameterID": "HapticSharpnessControl", "Time": 3.00,
      "ParameterCurveControlPoints": [
        { "Time": 0.00, "ParameterValue": 0.00 },
        { "Time": 2.15, "ParameterValue": 0.50 },
        { "Time": 2.40, "ParameterValue": 0.00 } ] } },

    { "Event": { "Time": 5.45, "EventType": "HapticContinuous", "EventDuration": 0.70,
      "EventParameters": [
        { "ParameterID": "HapticIntensity", "ParameterValue": 1.00 },
        { "ParameterID": "HapticSharpness", "ParameterValue": 0.08 } ] } },
    { "ParameterCurve": { "ParameterID": "HapticIntensityControl", "Time": 5.45,
      "ParameterCurveControlPoints": [
        { "Time": 0.00, "ParameterValue": 1.00 },
        { "Time": 0.08, "ParameterValue": 0.60 },
        { "Time": 0.25, "ParameterValue": 0.30 },
        { "Time": 0.50, "ParameterValue": 0.10 },
        { "Time": 0.70, "ParameterValue": 0.00 },
        { "Time": 0.72, "ParameterValue": 1.00 } ] } }
  ]
}
```

Swift generator for the **accents layer** (primer, ignition, engine grain, accelerating riser train, hero hit, shimmer, lock-in), written as code rather than hand-typing about 100 events:

```swift
func accentEvents() -> [CHHapticEvent] {
    func tap(_ t: Double, _ i: Float, _ s: Float) -> CHHapticEvent {
        CHHapticEvent(eventType: .hapticTransient,
                      parameters: [.init(parameterID: .hapticIntensity, value: i),
                                   .init(parameterID: .hapticSharpness, value: s)],
                      relativeTime: t)
    }
    var e: [CHHapticEvent] = []
    e.append(tap(0.30, 0.30, 0.50))                       // primer (ghost-tap wake-up)
    e.append(tap(0.40, 0.85, 0.60))                       // ignition crack
    // Engine grain: ~15 Hz, slight jitter, quiet & dull (felt as "firing" texture).
    var t = 0.55
    while t < 2.95 { e.append(tap(t, Float.random(in: 0.25...0.38), 0.22)); t += 0.066 * Double.random(in: 0.9...1.1) }
    // Riser: geometric acceleration 180 ms -> 50 ms, intensity/sharpness rising.
    var dt = 0.18; t = 3.00
    while t < 5.15 {
        let p = Float((t - 3.0) / 2.15)
        e.append(tap(t, 0.35 + 0.55 * p, 0.35 + 0.50 * p)); dt = max(0.05, dt * 0.88); t += dt
    }
    // 5.20–5.45: DROP (no events). Hero hit + bounce.
    e.append(tap(5.45, 1.00, 0.65)); e.append(tap(5.56, 0.50, 0.30))
    // Shimmer: sparse, sharp, decaying, irregular.
    t = 6.00; var amp: Float = 0.45
    while t < 6.60 { e.append(tap(t, amp, Float.random(in: 0.85...1.0))); amp *= 0.85; t += Double.random(in: 0.06...0.14) }
    // Lock-in double tap, then silence to 7.0 s.
    e.append(tap(6.75, 0.85, 0.60)); e.append(tap(6.84, 0.45, 0.80))
    return e
}
// let accents = try CHHapticPattern(events: accentEvents(), parameters: [])
```

Notes on the sketch:
- The body-layer curves end at a neutral value (1.0 intensity, 0.0 sharpness) so they don't affect later events.
- The engine grain sits at about 66 ms spacing on purpose: grainy but not buzzy. Shorten it to 45–50 ms only if it feels too "ticky".
- Keep random seeds fixed, or bake the pattern to AHAP once, so every launch feels identical. Brand intros should be deterministic.

### Gaps
- No published source gives Apple's internal values for system effects (for example the Messages "lasers" continuous effect or the Flashlight transient). The recipe numbers above are not validated by any study. They need A/B tuning on the iPhone 17 Pro Max.
- I could not verify how the iPhone 17 Pro Max's Taptic Engine differs from earlier models in strength or bandwidth.

---

## 7. Common mistakes that make haptics feel weak, cheap or "buzzy"

### Takeaway
Haptics feel cheap when they are constant, flat, too frequent, out of sync, or mismatched to the sound. Android's guidance is blunt: "Given the choice of buzzy haptics or no haptics… choose no haptics." Premium feel comes from crisp transients, a modulated body, silence between moments, and tight sync.

### Cited Findings
- Buzzy haptics are "noisy, sharp and penetrating vibrations that leave an after effect such as a tingling sensation even after the vibration is over". "Too much vibration can be annoying and even numbing to the hands." Low-end actuators "tended to produce buzzy long vibrations". — [Android Developers](https://developer.android.com/develop/ui/views/haptics/haptics-principles)
- Haptics that are out of sync or inconsistent with visuals and audio "can be a bit unsettling to the user. In some cases, the user may perceive the haptic actuator to be broken." — [Android Developers](https://developer.android.com/develop/ui/views/haptics/haptics-principles)
- Latency between visuals and haptics "is clearly broken". — [WWDC19 223](https://developer.apple.com/videos/play/wwdc2019/223/)
- Mismatched haptic type: transients against continuous, progressive audio gave "no harmony". — [WWDC21 10278](https://developer.apple.com/videos/play/wwdc2021/10278/)
- Overuse: "Don't add feedback just because you can. It can quickly become overwhelming and unpleasant." — [WWDC21 10278](https://developer.apple.com/videos/play/wwdc2021/10278/); "Avoid overusing haptics" — [Apple HIG](https://developer.apple.com/design/human-interface-guidelines/playing-haptics)
- Missing whitespace: avoid "long, overlapping, or continuous effects" that cause fatigue, and leave pauses so haptics stay impactful. "Similar patterns can blur." — [Meta, Haptics best practices](https://developers.meta.com/horizon/design/haptics-best-practices/)
- No dynamic range: Housemarque kept a "middle-ground baseline" and saved maximum power. — [PlayStation Blog](https://blog.playstation.com/2021/05/13/how-housemarque-created-returnals-immersive-dualsense-controller-effects/)
- Transients too close: the LRA rings for 20–50 ms after a short pulse, and tools enforce about a 50 ms minimum gap. — [Android Developers](https://developer.android.com/develop/ui/views/haptics/haptics-principles), [haptify](https://pub.dev/packages/haptify)
- Reviewer jokes that the F1 trailer felt like a "restaurant pager" show the risk. — [racinggames.gg](https://racinggames.gg/article/apples-f1-haptic-trailer-might-be-a-gimmick-but-its-a-brilliant-one)

### Inferences
Checklist for the intro:
1. **Constant buzzing**: any continuous event over about 1 s without intensity or sharpness motion reads as a pager. Always modulate it, using a throb, a rev or a fade.
2. **Too sharp for too long**: sharpness above 0.6 on a continuous event for more than about 300 ms tends toward tingling or buzz. Keep high sharpness for transients and short scrapes.
3. **Too soft everywhere**: intensities of 0.2–0.4 get lost against the phone's mass and the user's grip. The "quiet" floor for an intro should be about 0.35–0.5, with peaks at 1.0.
4. **No silence**: without 150–300 ms gaps before key hits there is no contrast, and 1.0 feels like 0.6.
5. **Transients under 50 ms apart** when you intend separate hits: they merge into mush. Space them, or turn them into a continuous event with a curve.
6. **Curve cross-talk**: a single pattern with an intensity curve weakens accents without anyone noticing. Use separate layered players.
7. **Clock drift**: haptics started from a different clock than the audio, or with auto-shutdown on, so the first hit lands late. Start everything on the engine clock and pre-warm the engine.
8. **Copying the audio waveform 1:1**: Apple's "two instruments" principle says score the haptics for tempo and meaning, not literal loudness. A literal RMS copy of a full mix gives mud.
9. **Too many tiers that feel alike**: limit the intro to about 4 distinct "voices" (hit, rumble, riser, sparkle) so they don't blur.

### Gaps
- No controlled user studies on "premium" versus "cheap" perception specific to iPhone were found. The guidance is practitioner consensus.

---

## 8. Device settings that affect haptics, and how the app should handle them

### Takeaway
Users can suppress haptics in several places: Sounds & Haptics (System Haptics, and the silent-mode haptics options), Accessibility > Touch > Vibration (a global kill switch), and app-level preferences. The OS can override app haptics (system notifications). Haptics are blocked while recording audio unless the session opts in. The engine stops when the app is suspended or the audio session is interrupted. The app should treat haptics as an enhancement: check capability, handle stop and reset, offer an in-app toggle, and never depend on haptics to convey meaning.

### Cited Findings
- HIG: "Make haptics optional. Let people turn off or mute haptics, and make sure people can still enjoy your app or game without them." — [Apple HIG](https://developer.apple.com/design/human-interface-guidelines/playing-haptics)
- "Even though your app makes a request through the haptic engine, the operating system could still override the request with system services, like haptics from system notifications." — [Apple, CHHapticEngine](https://developer.apple.com/documentation/corehaptics/chhapticengine.md)
- Recording: `setAllowHapticsAndSystemSoundsDuringRecording(_:)` must be set to YES "to allow system sounds and haptics to play while the session is actively using audio input. Default value is NO." — iOS 18.1 SDK `AVFAudio/AVAudioSession.h`; also "iOS forbids haptics when the microphone is recording" — [Nice Vibrations docs](https://nice-vibrations-docs.moremountains.com/platform-specifics.html)
- Engine stop reasons: audio session interrupted, application suspended, idle timeout (auto-shutdown), engine destroyed, system error. `stoppedHandler` is not called for app-initiated stops. `resetHandler` requires recreating players. — iOS 18.1 SDK `CHHapticEngine.h`
- Capability: `CHHapticEngine.capabilitiesForHardware().supportsHaptics`. `playsHapticsOnly` and `playsAudioOnly` take effect only after an engine restart. `isMutedForHaptics` and `isMutedForAudio` let the app mute either channel. — iOS 18.1 SDK `CHHapticEngine.h`, `CHHapticDeviceCapability.h`
- `InsufficientPower` (-4897): "The operation failed due to power restrictions." — iOS 18.1 SDK `CHHapticErrors.h`
- Consumer settings, from secondary consumer guides of mixed quality: System Haptics toggle (Settings > Sounds & Haptics); Haptics options for ring and silent mode (Always Play, Play in Silent Mode, Don't Play in Silent Mode, Never Play); Accessibility > Touch > Vibration can stop vibrations even when other settings are on. — [iPhoneLife, How to fix haptics](https://iphonelife.com/content/how-to-fix-haptics-iphone), [Technobezz](https://www.technobezz.com/how-to-turn-on-vibration-on-iphone-17)
- Low Power Mode did not disable keyboard haptics, as reported in 2022 for iOS 16. — [9to5Mac](https://9to5mac.com/2022/09/20/ios-16-keyboard-haptics-battery-life/), [PhoneArena](https://www.phonearena.com/news/apple-warns-qwerty-haptics-can-impact-iphone-battery_id142681)
- HIG: haptics shouldn't disrupt "the camera, gyroscope, or microphone". — [Apple HIG](https://developer.apple.com/design/human-interface-guidelines/playing-haptics)

### Inferences
Handling plan for the intro:
- On launch, check `supportsHaptics`. If false, or if the user has turned off the in-app "Haptics" toggle, set `isMutedForHaptics = true` (or skip the haptic players) and play audio and animation alone. The intro must still look and sound complete.
- Pre-warm: create and start the engine early. Install `stoppedHandler` and `resetHandler` before `start()`. Disable auto-shutdown during the intro. Ignore failures silently, with no alerts.
- Audio session: choose the category on purpose. `.ambient` respects the Ring/Silent switch for the soundtrack. `.playback` plays the music even in silent mode, which most apps shouldn't do for an intro. Whether the haptic layer still plays in silent mode depends on the user's haptic settings, and the app cannot override them.
- If the app later uses the microphone (voice or recording), call `setAllowHapticsAndSystemSoundsDuringRecording(true)` only if haptics are truly needed while recording.
- Make it skippable, and play the full-strength version once (first launch). On later launches use a shorter or softer version, so the brand moment doesn't wear out (HIG "Avoid overusing haptics").
- Handle `-4897` (power) and `-4899` (memory) by falling back to a lighter accent-only pattern.

### Gaps
- I found no authoritative Apple statement on whether the "System Haptics" toggle, the silent-mode haptics setting, or Low Power Mode suppresses third-party Core Haptics playback on iOS 17–26. Consumer sources describe the settings but not the API behaviour. This needs a device test matrix covering System Haptics on/off, Ring/Silent with each Haptics option, Accessibility Vibration on/off, Low Power Mode on/off, and charging/thermal state.
- It is not documented whether the audio-session category (`.ambient`, `.playback`) changes whether Core Haptics haptic events play in silent mode.
- Thermal and battery throttling of the Taptic Engine is not documented beyond the `InsufficientPower` error.
