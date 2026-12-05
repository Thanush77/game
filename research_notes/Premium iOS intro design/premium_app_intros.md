# Premium iOS App Intro Animation: Research Notes

## Real Examples of Exceptional App Intro/Loading Animations

### Takeaway
The most admired app intros share restraint: a dark background, a single focal element that fades or scales in, and deliberate pacing that signals confidence. PlayStation's boot sequence and Calm's breathing intro are the clearest models for what HALLOW needs -- slow emergence, audio-visual pairing, and a single moment of visual drama.

### Cited Findings
- **Calm** opens with a short breathing exercise before any setup. The animation pacing is slow and deliberate, using the intro to physiologically calm the user before content appears. -- [Reteno Calm onboarding teardown](https://gallery.reteno.com/flows/app-screens-calm)
- **Headspace** uses slow easing curves and long transitions that physically slow the user down. Its breathing animation is part of a wider calming design language that pervades the entire app. -- [Blake Crosley Headspace design guide](https://blakecrosley.com/guides/design/headspace)
- **PlayStation 5 first-boot sequence** shows a 3D animation where the PS5 console with a connected DualSense fades in, the PS button lights up, and the sound transitions from a synth tune to a choir-like swell. This sequence only plays on initial setup or after factory reset. -- [Avid Wiki PlayStation 5](https://avid.wiki/PlayStation_5)
- **PlayStation 5 standard boot** shows the logo and health warning, then a blue bokeh effect bursts into yellow sparks. The logo and warning screens are skipped when waking from rest mode. -- [Avid Wiki PlayStation 5](https://avid.wiki/PlayStation_5)
- **Apple's own apps** (e.g. Apple TV+, Apple Music) use a black background with the logo appearing from darkness, often with a subtle glow or light bloom. Apple's design language consistently uses slow fades and minimal motion. -- No primary source found; based on widely observed behavior.

### Inferences
- The most premium-feeling intros share a pattern: black void, single element emergence, slow timing, and a moment where light "finds" the logo. HALLOW should follow this exact template.
- PlayStation's approach of having a special "first boot" vs. "subsequent boot" animation is worth considering -- a longer cinematic intro on first launch, shortened on subsequent launches.
- Audio is integral to every premium boot sequence examined. Even Calm and Headspace pair their visual intros with carefully designed ambient sound.

### Gaps
- Nike app and luxury brand app (Hermes, Louis Vuitton) intro details were not found in search results. These would be valuable comparisons.
- No primary design documentation from Apple on their own app intro philosophy was found.


## Optimal Duration for Premium App Intros

### Takeaway
Premium app intros land between 3-8 seconds for maximum impact. Individual animation phases within that envelope should follow established motion timing bands: 800-1200ms for "slow" and 1200-2000ms for "deliberate" transitions, with a total sequence of multiple phases adding up to the full intro duration.

### Cited Findings
- Animation timing guidance groups motion into bands: 800-1200ms for "slow" motion suitable for emphasis, and 1200-2000ms for "deliberate" motion suitable for app intros, storytelling, and brand experiences. -- [Playbooks animation principles: slow](https://playbooks.com/skills/dylantarre/animation-principles/slow-800-1200ms); [Playbooks: deliberate](https://playbooks.com/skills/dylantarre/animation-principles/deliberate-1200-2000ms)
- For dramatic sequences over 2000ms, a duration of 3-6 seconds is cited as appropriate for product reveals and cinematic moments. -- [Playbooks: dramatic 2000ms+](https://playbooks.com/skills/dylantarre/animation-principles/dramatic-2000ms-plus) (page returned 404, but description was indexed in search results)
- Micro-interactions should be 0.1-0.3s, and standard UI animations should stay under 300ms. Anything over 500ms starts to feel sluggish for interactive elements. -- [iOS animation design skill](https://claudeskills.info/skills/existential-birds/beagle/ios-animation-design/)
- Apple's HIG (cited secondhand) says "When animated feedback is brief and precise, it tends to feel lightweight and unobtrusive" and that "users shouldn't have to wait for an animation to finish before acting." -- [iOS animation skill](https://claudeskills.info/skill/ios-animations/)
- All sources on long animations stress the need for: a skip mechanism, Reduce Motion support, and non-blocking behavior (don't block the user from tapping through). -- [Playbooks: deliberate](https://playbooks.com/skills/dylantarre/animation-principles/deliberate-1200-2000ms)

### Inferences
- For HALLOW, a 6-8 second total intro composed of 3-4 phases is the sweet spot. Each phase should be 1200-2000ms. This gives enough time for the cinematic feeling without overstaying.
- Recommended phase breakdown for a ~7 second intro:
  - Phase 1 (0-1.5s): Black void, ambient glow begins to appear
  - Phase 2 (1.5-3.5s): Logo emerges -- scale, blur-to-sharp, opacity
  - Phase 3 (3.5-5.5s): Text appears with tracking animation
  - Phase 4 (5.5-7s): Hold + subtle breathing glow, then transition out
- On subsequent launches, consider a compressed 3-second version that skips the ambient buildup.
- A "tap to skip" gesture should always be available, immediately transitioning to the main content.

### Gaps
- No A/B testing data was found on optimal intro duration for user retention.
- No data on whether longer intros increase or decrease perceived app quality.


## SwiftUI TimelineView for 120fps ProMotion Animation

### Takeaway
TimelineView with `.animation` schedule is the correct tool for frame-rate-matching continuous animation in SwiftUI. To unlock 120fps on iPhone Pro models, the `CADisableMinimumFrameDurationOnPhone` Info.plist key must be set to `true`. Without it, animations are capped at 60fps.

### Cited Findings
- TimelineView is a container for time-based interfaces that refreshes content on a schedule without needing state changes. "A TimelineView itself has no visual appearance" -- it only manages time-driven updates for its content. -- [Create with Swift: TimelineView](https://www.createwithswift.com/integrating-timelineview-in-a-swiftui-app/)
- The `.animation` schedule produces a pausable sequence of dates at a frequency suitable for animated content. An optional `minimumInterval` parameter can throttle updates. -- [Create with Swift: TimelineView](https://www.createwithswift.com/integrating-timelineview-in-a-swiftui-app/)
- The `context.cadence` property lets the view decide how much detail to show. SwiftUI may reduce update frequency when high-frequency updates are unnecessary. -- [Nil Coalescing: TimelineView](https://www.nilcoalescing.com/blog/TimelineViewInSwiftUI/)
- A confetti demo package confirmed it runs "smoothly at 60fps (120fps on ProMotion-enabled devices)," indicating 120fps is achievable in custom SwiftUI animation. -- [ConfettiDemo Swift package](https://swiftpackageregistry.com/shaundon/ConfettiDemo)
- On iPhone 13 Pro and later Pro models, adding `CADisableMinimumFrameDurationOnPhone = true` to Info.plist unlocks the full refresh-rate range for CADisplayLink and CAAnimation. iPad Pro does NOT require this key. -- [iMore: Apple clears up 120Hz confusion](https://www.imore.com/apple-clears-120hz-iphone-13-pro-confusion-developers)
- A developer on the Apple forums reported RealityView stayed capped at 60fps even after setting CADisableMinimumFrameDurationOnPhone. This may be RealityView-specific. -- [Apple Developer Forums thread](https://developer.apple.com/forums/thread/812708)

### Inferences
- For HALLOW's intro animation, TimelineView with `.animation` schedule is appropriate for continuous glow/breathing effects that need frame-rate-matching. Standard `withAnimation` and `phaseAnimator` should handle the phase transitions.
- The Info.plist key `CADisableMinimumFrameDurationOnPhone = true` should be added to the project to ensure 120fps on iPhone 17 Pro Max.
- For the intro sequence specifically, standard SwiftUI implicit animations (`.animation(.easeInOut(duration: 2))`) may already run at the display's native refresh rate for property interpolation, while TimelineView is needed only for per-frame computed values like glow radius oscillation.

### Gaps
- No authoritative Apple documentation was found confirming whether standard SwiftUI `.animation()` modifier automatically uses ProMotion refresh rates or requires the Info.plist key.
- Whether `TimelineView(.animation)` respects the CADisableMinimumFrameDurationOnPhone key was not confirmed.


## Creating "Weight" and "Presence" in Animation

### Takeaway
Cinematic weight comes from combining multiple animated properties simultaneously -- not just opacity, but blur, scale, and offset moving together on different timing curves. The key insight is that real objects don't just appear: they resolve from blur, they carry mass (scale overshoot), and light finds them before detail does.

### Cited Findings
- A common premium pattern is a keyframed entrance that starts scaled down, blurred, and offset, then fades in and settles with small overshoots. An 1800ms example uses a cubic-bezier ease-out curve. -- [Playbooks: slow animation](https://playbooks.com/skills/dylantarre/animation-principles/slow-800-1200ms)
- Sources recommend pairing timing with strong easing curves and using anticipation and follow-through from traditional animation principles. -- [Playbooks: deliberate animation](https://playbooks.com/skills/dylantarre/animation-principles/deliberate-1200-2000ms)
- Use springs for gesture-driven animations since they handle interruption gracefully. For cinematic, non-interactive sequences, easing curves or keyframes are more controllable. -- [Spring animation guide](https://www.mintlify.com/raphaelsalaja/userinterface-wiki/animation/to-spring-or-not-to-spring)
- Critically damped springs (no bounce, damping ~1.0) produce motion that feels confident and settled. Add bounce only when a gesture carried momentum. -- [Apple-style design prompt](https://aiuxplayground.com/prompts/design-apple-style-ui)
- The SwiftUI `keyframeAnimator` allows parallel tracks for different properties (rotation, scale, opacity), each with its own timing -- enabling the layered, offset animation that creates weight. -- [SwiftUI Advanced Animations](https://cdn.jsdelivr.net/npm/agy-superpowers@5.2.4/template/agent/skills/mobile-developer/references/ios-rules/animation-advanced.md)

### Inferences
- For HALLOW's logo emergence, animate these properties on staggered timings:
  1. **Glow/light** appears first (opacity of radial gradient behind logo): 0-1500ms
  2. **Blur resolves** (blur radius from 20 to 0): offset 200ms, duration 1800ms
  3. **Scale settles** (from 0.92 to 1.0): offset 200ms, duration 2000ms, ease-out
  4. **Opacity** (from 0 to 1): offset 0ms, duration 1200ms, ease-in-out
- The stagger between properties is what creates the feeling that light is "finding" the logo before it fully resolves -- like a camera rack focus.
- Never animate all properties on the same curve and timing. That produces mechanical motion. Each property should have slightly different duration and delay.

### Gaps
- No academic or design-authority source was found on the specific physics of "weight" in UI animation. The recommendations are practitioner consensus.


## Cinematic Techniques: Slow Zoom, Rack Focus, Volumetric Glow

### Takeaway
The most impactful cinematic technique for an app intro is "rack focus" (blur-to-sharp), combined with slow scale change and radial light emergence. These can all be achieved with standard SwiftUI modifiers: `.blur()`, `.scaleEffect()`, and `RadialGradient` with animated parameters.

### Cited Findings
- SwiftUI's `.blur(radius:)` modifier accepts an animatable CGFloat, allowing smooth transitions from blurred to sharp. -- [Apple documentation: SwiftUI blur](https://developer.apple.com/documentation/swiftui/view/blur(radius:opaque:))
- For glow effects, layering a blurred copy behind a sharp copy (bloom technique) creates volumetric light: a wider, more transparent blurred stroke behind a sharp core stroke. -- [Apple Intelligence glow effect guide](https://vp0.com/blogs/apple-intelligence-glow-border-effect-code-ios-free-ios-template-vibe-coding-gui.md)
- The bloom technique uses a `ZStack` with a soft bloom layer (wider stroke, `opacity(0.5)`, `blur(radius: 12)`) behind a sharp core stroke (`blur(radius: 2)`). -- [Apple Intelligence glow effect guide](https://vp0.com/blogs/apple-intelligence-glow-border-effect-code-ios-free-ios-template-vibe-coding-gui.md)
- For a breathing/pulsing radial glow, animate a `RadialGradient`'s opacity and end radius with `.easeInOut` on a `repeatForever(autoreverses: true)` animation. -- Inferred from [AnimatableGradients library](https://gitlink.org.cn/dnrops/AnimatableGradients) and standard SwiftUI animation patterns.

### Inferences
- **Rack focus implementation** for HALLOW:
  ```swift
  .blur(radius: isRevealed ? 0 : 20)
  .animation(.easeOut(duration: 1.8).delay(0.2), value: isRevealed)
  ```
- **Slow zoom implementation**:
  ```swift
  .scaleEffect(isRevealed ? 1.0 : 0.92)
  .animation(.easeOut(duration: 2.5), value: isRevealed)
  ```
- **Volumetric glow behind logo**:
  ```swift
  ZStack {
      // Soft ambient glow
      RadialGradient(
          colors: [Color.blue.opacity(0.3), Color.clear],
          center: .center,
          startRadius: 0,
          endRadius: isGlowing ? 200 : 160
      )
      .blur(radius: 40)
      .opacity(isGlowing ? 0.8 : 0.4)
      
      // Logo
      logoView
  }
  ```
- **Breathing glow** (subtle pulse after logo is revealed):
  ```swift
  .onAppear {
      withAnimation(.easeInOut(duration: 2.5).repeatForever(autoreverses: true)) {
          isGlowing.toggle()
      }
  }
  ```

### Gaps
- Film grain/texture overlay techniques in SwiftUI were not researched. For HALLOW's minimal aesthetic, this may not be needed.
- Light ray (god ray) effects would require Metal shaders and are outside the "minimal, no particles" constraint.


## Animation Phase Sequencing

### Takeaway
SwiftUI offers three mechanisms for sequencing animation phases, from simplest to most powerful: `phaseAnimator` for cycling through discrete states, `keyframeAnimator` for precise multi-track timing, and `withAnimation` completion callbacks for chaining independent animations. For a cinematic intro, `keyframeAnimator` with parallel tracks gives the most control.

### Cited Findings
- `phaseAnimator` steps through a list of values, one animation per step. A per-phase `animation:` closure lets each step use a different curve. Omit trigger to loop, pass trigger for one-shot. -- [SwiftUI Advanced Animations reference](https://cdn.jsdelivr.net/npm/agy-superpowers@5.2.4/template/agent/skills/mobile-developer/references/ios-rules/animation-advanced.md)
- `keyframeAnimator` gives exact control over timing with parallel tracks. Define a struct with animated values, then give each property its own `KeyframeTrack`. Tracks run simultaneously. Keyframe types: `CubicKeyframe` (smooth), `LinearKeyframe` (straight), `SpringKeyframe` (physics), `MoveKeyframe` (instant jump). -- [SwiftUI Advanced Animations reference](https://cdn.jsdelivr.net/npm/agy-superpowers@5.2.4/template/agent/skills/mobile-developer/references/ios-rules/animation-advanced.md)
- The iOS 17+ `withAnimation` overload with `completionCriteria` and `completion` runs a closure when animations finish, allowing chaining. Paul Hudson notes this lets you "animate one thing, then animate something else afterwards." -- [Hacking with Swift: animation completion](https://www.hackingwithswift.com/quick-start/swiftui/how-to-run-a-completion-callback-when-an-animation-finishes)
- The `phaseAnimator` approach is recommended over nested `DispatchQueue.main.asyncAfter` calls for multi-step motion. -- [SwiftUI Advanced Animations reference](https://cdn.jsdelivr.net/npm/agy-superpowers@5.2.4/template/agent/skills/mobile-developer/references/ios-rules/animation-advanced.md)
- `KeyframeTimeline` lets you sample values at a given time, useful for testing animation values without running the view. -- [SwiftUI Advanced Animations reference](https://cdn.jsdelivr.net/npm/agy-superpowers@5.2.4/template/agent/skills/mobile-developer/references/ios-rules/animation-advanced.md)

### Inferences
- For HALLOW's intro, the recommended approach is:
  1. Use `keyframeAnimator` for the logo emergence (blur, scale, opacity on parallel tracks with precise timing)
  2. Use `withAnimation` completion to chain the text reveal after logo emergence completes
  3. Use a `TimelineView(.animation)` for the ongoing breathing glow effect after the intro settles
- Example keyframe structure for logo emergence:
  ```swift
  struct IntroMotion {
      var blur: CGFloat = 20
      var scale: CGFloat = 0.92
      var opacity: Double = 0
      var glowRadius: CGFloat = 0
      var glowOpacity: Double = 0
  }
  
  .keyframeAnimator(initialValue: IntroMotion(), trigger: startIntro) { view, value in
      view
          .blur(radius: value.blur)
          .scaleEffect(value.scale)
          .opacity(value.opacity)
  } keyframes: { _ in
      KeyframeTrack(\.glowOpacity) {
          CubicKeyframe(0.6, duration: 1.5)  // Glow appears first
      }
      KeyframeTrack(\.opacity) {
          LinearKeyframe(0.0, duration: 0.3)  // Brief hold in darkness
          CubicKeyframe(1.0, duration: 1.2)   // Fade in
      }
      KeyframeTrack(\.blur) {
          LinearKeyframe(20, duration: 0.5)   // Hold blur
          CubicKeyframe(0, duration: 1.8)     // Rack focus resolve
      }
      KeyframeTrack(\.scale) {
          LinearKeyframe(0.92, duration: 0.5) // Hold small
          CubicKeyframe(1.0, duration: 2.0)   // Slow zoom settle
      }
  }
  ```

### Gaps
- The interaction between `keyframeAnimator` and `TimelineView` (running simultaneously) was not confirmed. They may conflict if both try to drive the same view properties.


## Premium Typography Animation Techniques

### Takeaway
SwiftUI's `.tracking()` modifier is the key tool for premium text reveals. Animate tracking from tight to final spacing alongside opacity and a small vertical offset for a text that "breathes into existence." Use `.tracking()` over `.kerning()` for wide-spaced uppercase labels.

### Cited Findings
- `.tracking()` adds or removes trailing whitespace to change letter spacing. It resembles kerning but handles spacing differently: it also disables nonessential ligatures. If both tracking and kerning are applied, tracking wins. -- [Apple docs: tracking](https://developer.apple.com/documentation/swiftui/text/tracking(_:).md)
- `.kerning()` shifts characters from their default spacing. Negative values can crop the last character because kerning affects the trailing edge. -- [Apple docs: kerning](https://developer.apple.com/documentation/swiftui/text/kerning(_:).md)
- For tracked, wide-spaced uppercase labels, `.tracking()` is the standard choice. For tight display headlines where ligatures matter, `.kerning()` is better. -- Inferred from Apple documentation
- Tracking leaves extra space after the final glyph, which can affect centering or background padding. -- [Mehmet Baykar: SwiftUI text padding kerning tracking](https://mehmetbaykar.com/posts/swiftui-text-padding-kerning-tracking/)

### Inferences
- For HALLOW's text reveal, animate these properties together:
  ```swift
  Text("HALLOW")
      .font(.system(size: 28, weight: .light, design: .default))
      .tracking(isRevealed ? 12 : 2)
      .opacity(isRevealed ? 1 : 0)
      .offset(y: isRevealed ? 0 : 8)
      .blur(radius: isRevealed ? 0 : 4)
      .animation(.easeOut(duration: 1.5).delay(3.5), value: isRevealed)
  ```
- Use `.light` or `.ultraLight` weight for the app name -- heavy weights feel aggressive, not cinematic.
- Wide tracking (8-14pt) on uppercase text is the Apple-standard premium look (see Apple TV+, Apple Card branding).
- The text should appear AFTER the logo has fully resolved, not simultaneously. This creates a deliberate reveal sequence.
- Consider a subtitle line ("PC Game Runtime") appearing 400-600ms after the main title, with even wider tracking and lower opacity (0.5-0.6).

### Gaps
- Per-character staggered animation (each letter appearing independently) was not found as a built-in SwiftUI technique. It would require splitting the string into individual `Text` views or using `AttributedString` with custom animation.


## Radial Gradient Glow Effects That Pulse/Breathe

### Takeaway
A breathing glow is best achieved by animating a `RadialGradient`'s opacity and radius on a slow `easeInOut` curve with `repeatForever(autoreverses: true)`. Layer two gradient views (a tight bright core and a wide soft ambient) for depth.

### Cited Findings
- SwiftUI's `RadialGradient` is defined by center, startRadius, and endRadius. Changing these parameters animates the gradient's spread. -- [Apple RadialGradient documentation](https://developer.apple.com/documentation/swiftui/radialgradient)
- The AnimatableGradients library provides animatable gradient view modifiers for SwiftUI, targeting iOS 13+. -- [AnimatableGradients](https://gitlink.org.cn/dnrops/AnimatableGradients)
- For glow, a blue `.shadow(color: .blue.opacity(0.35), radius: 20)` with no y-offset spreads evenly around the element. -- [Glassmorphism tutorial](https://dev.to/sebastienlato/how-to-build-apple-style-glassmorphic-ui-in-swiftui-3lgh)
- The bloom technique layers a soft, wide, transparent copy behind a sharp core for volumetric light. -- [Apple Intelligence glow guide](https://vp0.com/blogs/apple-intelligence-glow-border-effect-code-ios-free-ios-template-vibe-coding-gui.md)
- When Reduce Motion is enabled, replace rotation/pulsing with a gentle opacity pulse or a static gradient. -- [Apple Intelligence glow guide](https://vp0.com/blogs/apple-intelligence-glow-border-effect-code-ios-free-ios-template-vibe-coding-gui.md)

### Inferences
- For HALLOW's breathing glow behind the logo:
  ```swift
  struct BreathingGlow: View {
      @State private var isExpanded = false
      
      var body: some View {
          ZStack {
              // Wide ambient glow
              RadialGradient(
                  colors: [
                      Color.blue.opacity(0.15),
                      Color.blue.opacity(0.05),
                      Color.clear
                  ],
                  center: .center,
                  startRadius: 20,
                  endRadius: isExpanded ? 280 : 220
              )
              .blur(radius: 30)
              .opacity(isExpanded ? 0.8 : 0.5)
              
              // Tight core glow
              RadialGradient(
                  colors: [
                      Color.white.opacity(0.2),
                      Color.blue.opacity(0.1),
                      Color.clear
                  ],
                  center: .center,
                  startRadius: 0,
                  endRadius: isExpanded ? 120 : 100
              )
              .blur(radius: 15)
          }
          .onAppear {
              withAnimation(
                  .easeInOut(duration: 3.0)
                  .repeatForever(autoreverses: true)
              ) {
                  isExpanded = true
              }
          }
      }
  }
  ```
- Use a 3-4 second cycle for the breathing animation. Faster feels anxious; slower feels like something is wrong.
- The warm amber accent can be a subtle secondary radial gradient at an offset position, also breathing but on a slightly different cycle (3.5s vs 3.0s) to create organic variation.

### Gaps
- Performance impact of multiple layered animated RadialGradients on iPhone was not benchmarked. Profiling on device is recommended.


## Audio-Visual Synchronization in Premium Intros

### Takeaway
Every premium app intro examined pairs visual motion with carefully designed audio. The audio cue is typically a single ambient tone or chord that swells alongside the visual emergence, not a jingle or melody.

### Cited Findings
- PlayStation 5's first-boot sequence transitions the audio from a synth tune to a choir-like layer, synchronized with the visual 3D animation. -- [Avid Wiki PlayStation 5](https://avid.wiki/PlayStation_5)
- Calm uses ambient nature sounds (rain, waves) during its breathing intro, paired with the visual breathing circle. -- [Reteno Calm teardown](https://gallery.reteno.com/flows/app-screens-calm)
- Headspace uses custom audio that matches its animation pacing, designed to slow the user's breathing and heart rate. -- [Blake Crosley Headspace guide](https://blakecrosley.com/guides/design/headspace)

### Inferences
- For HALLOW, a single low ambient drone or pad that swells from silence to a warm tone over the first 3 seconds, then settles to near-silence, would match the visual emergence pattern.
- The audio should begin slightly before the first visual change (200-300ms lead) to create anticipation.
- A subtle impact or "resolve" sound at the moment the logo snaps to full sharpness would punctuate the rack-focus moment.
- Audio should fade to silence (or near-silence) before the main app content appears, so the transition feels clean.
- For implementation, use `AVAudioPlayer` with a pre-rendered audio file. Attempting to synthesize audio in real-time adds complexity without benefit.
- Respect the device's silent mode: check `AVAudioSession` and skip audio playback when the device is muted.

### Gaps
- No specific technical guidance was found on synchronizing SwiftUI animation timing with AVAudioPlayer playback to frame-level precision.
- No research was found on whether haptic feedback (CoreHaptics) adds to or distracts from cinematic intros.


## Smooth Transition from Intro to Main App Content

### Takeaway
The transition from intro to main content should be state-driven, not timer-driven. Use a `@State` boolean to swap views, wrapped in `withAnimation` for a smooth crossfade. The intro should dissolve rather than slide or push.

### Cited Findings
- A Kodeco tutorial builds an animated splash that fades to reveal the main view, driven by `.onAppear`. The app shows the splash screen for two seconds, then fades it away. The tutorial notes that in production, the exit condition should be tied to real readiness (like an API response), not a timer. -- [Kodeco: Create a Splash Screen with SwiftUI](https://kodeco.com/4503153-how-to-create-a-splash-screen-with-swiftui)
- A SwiftUI book uses a `@State` flag to conditionally show splash or main content. -- [Kodeco SwiftUI Apprentice, Ch. 21](https://www.kodeco.com/books/swiftui-apprentice/v1.0/chapters/21-delightful-ux-final-touches)
- A ShipThat boilerplate drives the splash through discrete states managed by an observable object, with a final fade-out. -- [ShipThat splash screen docs](https://docs.shipthat.app/docs/splash-screen)
- A Hacking with Swift forum thread reports that `.transition(.slide)` with `withAnimation` did not animate the swap correctly -- the main view appeared immediately. -- [HWS Forum thread](https://www.hackingwithswift.com/forums/swiftui/root-view-content-update-with-transition-doesn-t-work/3580)

### Inferences
- For HALLOW, the transition pattern should be:
  ```swift
  struct ContentView: View {
      @State private var introComplete = false
      
      var body: some View {
          ZStack {
              if introComplete {
                  MainAppView()
                      .transition(.opacity)
              }
              
              if !introComplete {
                  IntroView(onComplete: {
                      withAnimation(.easeInOut(duration: 0.8)) {
                          introComplete = true
                      }
                  })
                  .transition(.opacity)
              }
          }
      }
  }
  ```
- Use `.opacity` transition, not `.slide` or `.move`, for the crossfade. Slides feel utilitarian; opacity dissolves feel cinematic.
- The intro view's final phase should be a slow fade to black (or near-black), then the main content fades up from black. This "black moment" creates a clean seam.
- Pre-load the main content behind the intro so it's ready the instant the intro completes. The ZStack approach achieves this.
- Consider a 400-800ms overlap where both views are partially visible (the intro at low opacity, the main content rising) for the smoothest feel.

### Gaps
- The forum thread reporting `.transition(.slide)` failure suggests SwiftUI view transitions can be fragile. Testing the exact transition on device is essential.


## SwiftUI Glassmorphism Implementation for the Logo

### Takeaway
SwiftUI's built-in `.ultraThinMaterial` provides real-time dynamic blur for glass effects. Layer it with white overlay strokes at 0.25-0.3 opacity, subtle drop shadows, and glow shadows for the full glassmorphic look.

### Cited Findings
- SwiftUI provides five material styles: `.ultraThinMaterial` (most glass-like) through `.ultraThickMaterial`. These are real-time, dynamic blurs. -- [Glassmorphism tutorial](https://dev.to/sebastienlato/how-to-build-apple-style-glassmorphic-ui-in-swiftui-3lgh)
- Edge highlights use `.overlay(RoundedRectangle(...).stroke(Color.white.opacity(0.25), lineWidth: 1))`. -- [Glassmorphism tutorial](https://dev.to/sebastienlato/how-to-build-apple-style-glassmorphic-ui-in-swiftui-3lgh)
- Depth via shadow: `.shadow(color: Color.black.opacity(0.15), radius: 20, y: 10)`. -- [Glassmorphism tutorial](https://dev.to/sebastienlato/how-to-build-apple-style-glassmorphic-ui-in-swiftui-3lgh)
- Glow via shadow: `.shadow(color: .blue.opacity(0.35), radius: 20)` with no y-offset for even spread. -- [Glassmorphism tutorial](https://dev.to/sebastienlato/how-to-build-apple-style-glassmorphic-ui-in-swiftui-3lgh)
- Use `.clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))` for Apple-style continuous corners. -- [Glassmorphism tutorial](https://dev.to/sebastienlato/how-to-build-apple-style-glassmorphic-ui-in-swiftui-3lgh)
- Background gradients use low-opacity colors: `LinearGradient(colors: [.blue.opacity(0.4), .purple.opacity(0.4)], ...)` with `.blur(radius: 30)` for soft depth. -- [Glassmorphism tutorial](https://dev.to/sebastienlato/how-to-build-apple-style-glassmorphic-ui-in-swiftui-3lgh)
- iOS 26 introduces `.glassEffect(.regular.tint(.orange).interactive(), in: .rect(cornerRadius: 16.0))` as a native glass modifier. The visionOS `glassBackgroundEffect` does not exist on iPhone. -- [VP0 visionOS glass guide](https://vp0.com/blogs/visionos-glass-effect-swiftui-for-ios)

### Inferences
- For HALLOW's glassmorphic controller logo on a black background:
  ```swift
  ZStack {
      // Breathing glow behind logo
      BreathingGlow()
      
      // Glass controller shape
      ControllerShape()
          .fill(.ultraThinMaterial)
          .overlay(
              ControllerShape()
                  .stroke(Color.white.opacity(0.2), lineWidth: 1)
          )
          .shadow(color: .blue.opacity(0.3), radius: 25)  // Blue glow
          .shadow(color: .white.opacity(0.1), radius: 8)   // Soft white halo
  }
  ```
- On a pure black background, `.ultraThinMaterial` will appear nearly opaque because there's nothing to blur through. Consider placing a subtle gradient or color field behind the glass shape so the material has something to interact with.
- The warm amber accent can be a small radial gradient positioned at one edge of the controller, with `Color.orange.opacity(0.2)` bleeding through the glass.

### Gaps
- 3D perspective effects (`.rotation3DEffect`) for making the controller logo feel volumetric were not researched. This could add significant depth.


## Reduce Motion and Accessibility Compliance

### Takeaway
All animation should respect the user's Reduce Motion accessibility setting. When enabled, replace all motion with instant state changes or simple opacity fades.

### Cited Findings
- Multiple sources stress that dramatic/cinematic animations must support Reduce Motion. -- [Playbooks: deliberate animation](https://playbooks.com/skills/dylantarre/animation-principles/deliberate-1200-2000ms)
- When Reduce Motion is enabled, replace rotation and pulsing with a gentle opacity change or a static gradient. -- [Apple Intelligence glow guide](https://vp0.com/blogs/apple-intelligence-glow-border-effect-code-ios-free-ios-template-vibe-coding-gui.md)

### Inferences
- Use `@Environment(\.accessibilityReduceMotion) var reduceMotion` to detect the setting.
- When enabled: skip the intro entirely or show a static version (logo at full opacity, text visible, no animation) for 1.5 seconds, then transition to main content.
- The breathing glow should stop and hold at a fixed opacity.
- Example:
  ```swift
  @Environment(\.accessibilityReduceMotion) var reduceMotion
  
  .onAppear {
      if reduceMotion {
          // Skip directly to revealed state
          isRevealed = true
          introComplete = true
      } else {
          startIntroSequence()
      }
  }
  ```

### Gaps
- No guidance was found on whether a shortened (but still animated) intro is acceptable under Reduce Motion, or whether all animation must be eliminated entirely.
