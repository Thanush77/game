# Apple Motion Design Philosophy for Premium iOS Animations

## How does Apple design product reveal animations? What specific timing, easing curves, and motion patterns do they use?

### Takeaway
Apple's product reveal animations rely on seamless, invisible transitions between shots, physics-based motion that feels inevitable rather than arbitrary, and extremely high production value in lighting and camera movement. The specific motion parameters are not publicly documented, but analysis of Apple keynotes reveals a pattern of slow, confident reveals with long dissolves, matched camera movements, and transitions that exploit spatial continuity (e.g., moving through a hole in the floor to transition between scenes).

### Cited Findings
- Apple's pre-recorded keynotes use seamless transitions such as moving through architectural features (a hole in the floor of Steve Jobs Theater into an underground lab) and matching close-up shots of product details to wide environmental shots, making cuts nearly invisible at normal speed -- [9to5Mac analysis of Apple keynote editing techniques](https://9to5mac.com/2023/06/21/apple-keynote-videos-transitions-and-editing/)
- Apple's product reveal transitions are described as setting "the bar for what an online product reveal should be, with seamless transitions, sci-fi-style locations, and high-end VFX and CGI" -- [9to5Mac](https://9to5mac.com/2023/06/21/apple-keynote-videos-transitions-and-editing/)
- The Designing Fluid Interfaces WWDC 2018 session established Apple's core animation philosophy: motion should be responsive, interruptible, and redirectable -- [Apple WWDC 2018 Session 803](https://developer.apple.com/videos/play/wwdc2018/803/)
- Apple's motion principle states that in-between frames should hint at where an element is headed (using Control Center modules as an example), rather than interpolating blindly to the end state -- [Community summaries of WWDC talks](https://open-design.ai/skills/apple-design/)

### Inferences
- Apple's reveal style translates to app intros as: slow scale-up from nothing, crossfade with blur clearing, spatial continuity between elements (one element transforms into the next), and confident pacing that never rushes.
- The "invisible transition" approach maps to SwiftUI's matchedGeometryEffect for hero transitions between views.

### Gaps
- Apple does not publish the specific motion curves, durations, or After Effects/Motion settings used in their keynote productions. The keynote analysis is based on third-party frame-by-frame examination.
- No official documentation exists describing Apple's internal motion design pipeline or toolchain for marketing animations.


## What are Apple's Human Interface Guidelines for motion design on iOS?

### Takeaway
Apple's HIG emphasizes that motion should communicate function (hierarchy, continuity, feedback, status) rather than decorate. Motion should be brief, purposeful, and respect the Reduce Motion accessibility setting. Springs are the preferred animation model because they are inherently interruptible and velocity-aware.

### Cited Findings
- "Don't add motion for the sake of adding motion. Gratuitous or excessive animation can distract people and may make them feel disconnected or physically uncomfortable." -- [Apple Human Interface Guidelines, Motion](https://developer.apple.com/design/human-interface-guidelines/motion)
- Motion should "show status, give feedback and guidance, and add visual richness" while bringing "the interface to life" with "beautiful, fluid motions" -- [Apple HIG Motion page](https://developer.apple.com/design/human-interface-guidelines/motion)
- Apps with depth effects, parallax, multi-axis or spinning motion must disable or soften that animation when Reduce Motion is enabled. However, motion that carries meaning (status change, parent-child navigation) should not be removed entirely -- [Apple App Store Connect Reduced Motion criteria](https://developer.apple.com/help/app-store-connect/manage-app-accessibility/reduced-motion-evaluation-criteria/)
- The Fluid Interfaces talk (WWDC 2018) codified that motion should start from the current on-screen value, inherit the user's gesture velocity, project momentum forward, and be interruptible and reversible at any instant -- [Apple WWDC 2018 Session 803](https://developer.apple.com/videos/play/wwdc2018/803/); [Nathan Gitter's implementation](https://github.com/nathangitter/fluid-interfaces)
- Brief, precise feedback feels lightweight and is often more informative than prominent animation -- [Apple HIG, as cited in community references](https://developer.apple.com/design/human-interface-guidelines/motion)

### Inferences
- For an intro animation: it should feel purposeful (revealing the app's identity), use springs for any interactive elements, and provide a non-animated or reduced-motion fallback via `@Environment(\.accessibilityReduceMotion)`.
- Apple's own system animations (navigation push/pop, sheet presentation, app launch) serve as the implicit standard; custom animations should feel like they belong alongside these.

### Gaps
- The HIG Motion page's full body text could not be fetched via web scrape (JavaScript-rendered content). The principles above are confirmed by multiple secondary sources but the exact wording of all guidelines could not be verified.


## How does Apple use restraint, slow confident motion, and negative space in animations?

### Takeaway
Apple's restraint manifests as: using system-provided animations wherever possible (avoiding custom motion when standard controls already animate), keeping custom animations brief and purposeful, favoring a single consistent motion curve across most of an app, and letting content breathe in negative space rather than filling the screen with simultaneous movement.

### Cited Findings
- Apple advises checking whether the system already animates a control before adding custom motion: standard controls, navigation transitions, and sheets already have built-in animation -- [Apple HIG Motion](https://developer.apple.com/design/human-interface-guidelines/motion)
- Resistance should increase progressively past a boundary (rubberbanding) rather than stopping hard, creating a feeling of physical weight and constraint -- [WWDC 2018 Fluid Interfaces](https://developer.apple.com/videos/play/wwdc2018/803/)
- One community motion-design reference recommends defining one curve for 80% of animations so the app has a single "motion signature" -- [LottieFiles motion design skill](https://claudeskills.info/skills/lottiefiles/motion-design-skill/motion-design/)
- The Android Material Design documentation (the most direct published source on "weighted" feel) states that lighter/smaller objects may accelerate/decelerate faster due to less mass, while larger/heavier objects need more time to reach peak speed and come to rest -- [Android Authentic Motion](https://spot.pcc.edu/~mgoodman/developer.android.com/design/spec/animation/authentic-motion.html)

### Inferences
- "Slow and confident" in Apple's vocabulary means: large hero elements animate over longer durations (0.6-1.2s), secondary elements follow with staggered delays, and nothing moves faster than the eye can track comfortably. The confidence comes from the animation's completeness -- it doesn't stutter, jitter, or take shortcuts.
- Negative space is used by animating one element at a time against a still background, rather than having multiple elements move simultaneously. This draws focus and creates the perception of quality.
- Apple's approach to weight: heavier-feeling elements (full-screen transitions, hero images) use longer durations and gentler easing, while lightweight elements (toggles, indicators) use shorter, snappier springs.

### Gaps
- No Apple source explicitly uses the phrase "slow confident motion." This principle is inferred from observing Apple's own animations and their HIG guidance about purposefulness and restraint.
- Apple does not publish a guide specifically about negative space in motion design.


## What specific SwiftUI animation techniques best replicate Apple's premium feel?

### Takeaway
iOS 17+ provides three spring presets (`.smooth`, `.snappy`, `.bouncy`) as the recommended starting points, with `.smooth` being the closest to Apple's own UI motion. The `Spring(duration:bounce:)` API gives perceptual control. For non-spring animations, `easeInOut` with explicit durations is the standard. Staggered delays, matchedGeometryEffect for spatial continuity, and blur/opacity transitions create the premium layered feel.

### Cited Findings

**Spring Presets (iOS 17+):**
- `.smooth`: Critically damped, no overshoot. Fluid and controlled. Best for most UI transitions -- [Nil Coalescing SwiftUI Animation Timing](https://nilcoalescing.com/blog/AnimationTimingInSwiftUI)
- `.snappy`: Slightly underdamped, small overshoot. Feels responsive. Good for interactive feedback -- [Nil Coalescing](https://nilcoalescing.com/blog/AnimationTimingInSwiftUI)
- `.bouncy`: More underdamped, visible overshoot and oscillation. Playful. Use sparingly -- [Nil Coalescing](https://nilcoalescing.com/blog/AnimationTimingInSwiftUI)
- Each preset accepts optional `duration:` and `extraBounce:` parameters, e.g., `.snappy(duration: 0.4, extraBounce: 0.1)` -- [WWDC23 Animate with Springs notes](https://wwdcnotes.com/documentation/wwdc23-10158-animate-with-springs/)

**Spring Parameters (response/dampingFraction API):**
- `response: 0.3` -- Quick and snappy, for small feedback like button presses -- [Create with Swift](https://www.createwithswift.com/understanding-spring-animations-in-swiftui/)
- `response: 0.55` -- Default, balanced feel -- [Create with Swift](https://www.createwithswift.com/understanding-spring-animations-in-swiftui/)
- `response: 0.9` -- Slower, for dramatic transitions like modal presentations -- [Create with Swift](https://www.createwithswift.com/understanding-spring-animations-in-swiftui/)
- `dampingFraction: 0.5` -- More bounce -- [Create with Swift](https://www.createwithswift.com/understanding-spring-animations-in-swiftui/)
- `dampingFraction: 0.75` -- Balanced (default) -- [Create with Swift](https://www.createwithswift.com/understanding-spring-animations-in-swiftui/)
- `dampingFraction: 0.95` -- Subtle, almost no bounce -- [Create with Swift](https://www.createwithswift.com/understanding-spring-animations-in-swiftui/)

**Spring Parameters (duration/bounce API):**
- `bounce: 0` -- Critically damped, no oscillation (recommended general-purpose default) -- [WWDC23 Animate with Springs](https://wwdcnotes.com/documentation/wwdc23-10158-animate-with-springs/)
- `bounce: 0.15` -- Only slightly bouncy -- [WWDC23](https://wwdcnotes.com/documentation/wwdc23-10158-animate-with-springs/)
- `bounce: 0.3` -- Noticeably bouncy -- [WWDC23](https://wwdcnotes.com/documentation/wwdc23-10158-animate-with-springs/)
- `bounce > 0.4` -- May look exaggerated for UI elements -- [WWDC23](https://wwdcnotes.com/documentation/wwdc23-10158-animate-with-springs/)
- `Spring(duration: 0.5, bounce: 0.3)` corresponds to mass ~1.0, stiffness ~157.9, damping ~17.6 -- [Community source](https://nilcoalescing.com/blog/AnimationTimingInSwiftUI)

**Easing Curves (Cubic Bezier Control Points):**
- `easeIn`: (0.42, 0.00), (1.00, 1.00) -- [Nil Coalescing](https://nilcoalescing.com/blog/AnimationTimingInSwiftUI)
- `easeOut`: (0.00, 0.00), (0.58, 1.00) -- [Nil Coalescing](https://nilcoalescing.com/blog/AnimationTimingInSwiftUI)
- `easeInOut`: (0.42, 0.00), (0.58, 1.00) -- this was SwiftUI's default before iOS 17 -- [Nil Coalescing](https://nilcoalescing.com/blog/AnimationTimingInSwiftUI)

**Staggering and Composition:**
- Staggered delays: `.smooth.delay(0.15)` and `.smooth.delay(0.3)` for sequential element reveals -- [Nil Coalescing](https://nilcoalescing.com/blog/AnimationTimingInSwiftUI)
- Speed modifier: `.bouncy.speed(2)` doubles speed, `.speed(0.5)` halves it -- [Nil Coalescing](https://nilcoalescing.com/blog/AnimationTimingInSwiftUI)
- Repeat: `.easeInOut(duration: 0.4).repeatCount(3, autoreverses: true)` for pulsing effects -- [Nil Coalescing](https://nilcoalescing.com/blog/AnimationTimingInSwiftUI)

### Inferences
- For a premium intro animation, the recommended approach is:
  1. Use `.smooth` (or `Spring(duration: 0.8, bounce: 0)`) for hero element reveals -- critically damped, no overshoot
  2. Use staggered `.smooth.delay()` with 0.1-0.2s increments between elements
  3. Combine spring motion with opacity and blur transitions for depth
  4. Use `matchedGeometryEffect` for elements that transform between states
  5. Keep total sequence under 3-4 seconds for an intro

### Gaps
- Apple does not publish the exact internal parameter values for the `.smooth`, `.snappy`, and `.bouncy` presets (stiffness, damping, mass equivalents). The duration/bounce API abstracts these away intentionally.


## What are the specific duration ranges Apple uses for different types of motion?

### Takeaway
Apple does not publish an official duration table. Based on Apple's API defaults, WWDC guidance, and analysis of system animations, the following ranges represent best practice. These are synthesized from multiple sources, not a single authoritative Apple specification.

### Cited Findings
- Apple's `interpolatingSpring` default duration is 0.5s with bounce 0.0 -- [Apple Developer Documentation](https://developer.apple.com/documentation/swiftui/animation/interpolatingspring(duration:bounce:initialvelocity:))
- Third-party analysis suggests 0.1-0.3s for micro-interactions and 0.3-0.5s for larger transitions as Apple-aligned values -- [Community analysis of Apple HIG](https://applemagazine.com/?p=111985)
- A community motion-design reference defines a "Premium" timing preset of 350-600ms for elegant, luxury-feeling animations -- [LottieFiles motion design skill](https://claudeskills.info/skills/lottiefiles/motion-design-skill/motion-design/)
- Community sources recommend 300-500ms for most microinteractions and 500-700ms for reveals -- [Community sources](https://dev.to/sanjayajoseph/the-subtle-art-of-making-android-animations-feel-expensive-2lk1)
- Code examples in Apple's WWDC notes use durations of 0.4s to 0.6s for spring animations -- [WWDC23 Animate with Springs](https://wwdcnotes.com/documentation/wwdc23-10158-animate-with-springs/)

### Inferences

**Recommended Duration Ranges (synthesized from all sources):**

| Motion Type | Duration Range | Notes |
|---|---|---|
| Micro-feedback (toggle, tap highlight) | 0.1 - 0.25s | Use `.snappy` or short spring |
| Button press / small state change | 0.2 - 0.35s | `response: 0.3`, minimal bounce |
| Card/element transition | 0.3 - 0.5s | `.smooth` or `Spring(duration: 0.4, bounce: 0)` |
| Navigation / page transition | 0.35 - 0.5s | Matches iOS system push/pop (~0.35s) |
| Modal / sheet presentation | 0.4 - 0.6s | `response: 0.55` to `0.9` |
| Hero reveal / product intro | 0.6 - 1.2s | Longer for "premium" pacing |
| Full intro sequence | 2.0 - 4.0s total | Staggered elements across this window |
| Background ambient animation | 2.0 - 8.0s per cycle | Slow, continuous, never distracting |

### Gaps
- Apple does not publish an official duration table or range recommendations. The ranges above are inferred from API defaults, WWDC code examples, system animation observation, and community best practices.
- The iOS system navigation push animation duration (~0.35s) is observed behavior, not a documented specification.


## How does Apple use light, glow, and blur as design elements?

### Takeaway
Apple treats blur, glow, and light as functional design layers that create depth hierarchy and focus, not as decorative effects. In iOS 26, Apple introduced "Liquid Glass" as a first-class material system with real-time refraction, specular highlights, and motion-responsive light. For earlier iOS versions, layered blur materials (`.ultraThinMaterial`, `.regularMaterial`, `.thickMaterial`) and shadow/glow combinations provide the depth cues.

### Cited Findings
- iOS 26's Liquid Glass is a translucent material featuring real-time light bending (lensing), specular highlights responding to device motion, and adaptive shadows -- [Atelier Socle Liquid Glass Guide](https://www.atelier-socle.com/en/articles/swiftui-liquid-glass-guide)
- The `glassEffect()` modifier is the core API, with `.regular` and `.clear` variants and shape/tint parameters. `GlassEffectContainer` provides shared sampling for multiple glass elements -- [Community SwiftUI Liquid Glass guides](https://glama.ai/mcp/servers/@dagba/ios-mcp/blob/526306aff87933391781aba56baef3a788537f18/skills/apple-documentation/SwiftUI-Implementing-Liquid-Glass-Design.md)
- Apple's guidance is that Liquid Glass belongs in the "navigation layer" floating above app content, never in the content layer itself -- [Community guides citing Apple](https://www.atelier-socle.com/en/articles/swiftui-liquid-glass-guide)
- For earlier iOS, `.ultraThinMaterial` through `.thickMaterial` provide graduated blur levels for background depth -- [Swift with Majid](https://swiftwithmajid.com/2021/10/28/blur-effect-and-materials-in-swiftui/)
- The Apple Intelligence-style edge glow uses: an inset rounded rectangle stroked with an angular gradient, rotated on a repeating animation, then blurred and layered for bloom -- [VP0 Apple Intelligence glow tutorial](https://vp0.com/blogs/apple-intelligence-glow-border-effect-code-ios-free-ios-template-vibe-coding-gui)
- Default SwiftUI `.shadow()` is too dark to read as glow; achieving a glow effect requires a bright-colored shadow, often layered multiple times at different radii -- [Hacking with Swift](https://hackingwithswift.com/plus/swiftui-special-effects/shadows-and-glows)
- A blur that peaks at the midpoint of a transition and then clears creates a premium "morph" effect between states -- [Patreon Codelaby morphing views](https://www.patreon.com/Codelaby/posts/morphing-views-125571904)
- Metal shaders via SwiftUI's `layerEffect` and `colorEffect` modifiers enable custom blur kernels, variable-radius blur, and non-uniform glow that can't be achieved with standard modifiers alone -- [Variablur package](https://swiftpackageregistry.com/daprice/Variablur); [Glur package](https://swiftpackageregistry.com/joogps/Glur)

### Inferences
- For a premium intro animation, the recommended blur/light technique stack is:
  1. **Entrance blur**: Start elements at `blur(radius: 20-30)` with `opacity: 0`, animate to `blur(radius: 0)` with `opacity: 1` over 0.8-1.2s. The blur clearing creates a "coming into focus" reveal.
  2. **Glow layers**: Stack multiple `.shadow(color:radius:)` calls with the app's accent color at low opacity (0.3-0.5) and varying radii (10, 20, 40) for a multi-layered bloom.
  3. **Background depth**: Use `.ultraThinMaterial` or `.regularMaterial` backgrounds for overlaying elements, creating natural depth separation.
  4. **Mid-transition blur**: During state changes, briefly increase blur to 8-15 radius at the transition midpoint, then clear. This hides the "in-between" state and makes the transition feel like a camera focus pull.
  5. **Angular gradient glow**: For animated edge effects, use a rotating `AngularGradient` masked to a stroke, with `.blur(radius: 8-12)` for bloom.
- Gate Liquid Glass effects behind `#available(iOS 26, *)` and fall back to material blur for iOS 17-25.

### Gaps
- Apple does not publish specific blur radius values or glow parameters for their own system animations. The values above are derived from community implementations of Apple-like effects.
- The exact rendering pipeline Apple uses for the Apple Intelligence glow border is not publicly documented.


## What makes an animation feel "weighted" and "present" vs cheap and fast?

### Takeaway
Weight and presence come from physics-based motion (springs with appropriate mass), appropriate duration scaling (larger elements move slower), ease-out curves on entry, progressive deceleration, and the absence of linear or uniform motion. Cheapness comes from identical durations for all elements, linear easing, simultaneous movement of unrelated elements, and overly fast timing that doesn't let the eye register what happened.

### Cited Findings
- Lighter or smaller objects may accelerate/decelerate faster (less mass), while larger or heavier objects need more time to reach peak speed and come to rest -- [Android Authentic Motion / Material Design](https://spot.pcc.edu/~mgoodman/developer.android.com/design/spec/animation/authentic-motion.html)
- Objects entering at peak velocity and decelerating to rest (ease-out) feel confident. Easing in on entry delays initial movement, drawing attention to the motion mechanism itself rather than the content -- [Android Authentic Motion](https://spot.pcc.edu/~mgoodman/developer.android.com/design/spec/animation/authentic-motion.html)
- Springs are inherently interruptible and velocity-aware, which is why Apple prefers them for all interactive motion. A spring that inherits gesture velocity feels connected to the user's hand, while a timed animation that ignores velocity feels disconnected -- [WWDC 2018 Fluid Interfaces](https://developer.apple.com/videos/play/wwdc2018/803/)
- Resistance should increase progressively past a boundary (rubberbanding), creating a feeling of physical constraint and material reality -- [WWDC 2018](https://developer.apple.com/videos/play/wwdc2018/803/)
- A 2022 paper co-authored by Apple engineer Arnie Cachelin models "cartoon physics" with inertia, anticipation, and overshoot in normalized timing curves, suggesting Apple thinks about animation in terms of physical simulation rather than arbitrary curves -- [JCGT Paper](https://jcgt.org/published/0011/03/02/paper.pdf)

### Inferences

**What creates "weight" and "presence":**
1. **Duration scales with visual mass**: A full-screen hero image should animate over 0.8-1.2s. A small icon should animate over 0.2-0.3s. Everything in between scales proportionally.
2. **Ease-out on entry, ease-in on exit**: Elements should arrive decelerating (ease-out) and depart accelerating (ease-in). This creates the impression of physical momentum.
3. **Spring with subtle settling**: A spring with `bounce: 0.05-0.15` (or `dampingFraction: 0.8-0.95`) gives a barely perceptible settling that reads as physical without being cartoonish.
4. **Staggered timing**: Elements appearing in sequence with 0.05-0.15s delays between them feel like a deliberate reveal. Everything appearing at once feels like a page load.
5. **One motion at a time**: Animate one property at a time (first position, then scale, then opacity) or at most two coordinated properties. Animating position + rotation + scale + opacity simultaneously feels chaotic.
6. **Asymmetric transitions**: Enter slow, exit fast. The entering element is the important one; the exiting element should get out of the way.

**What makes animation feel cheap:**
1. Linear easing (constant velocity, no acceleration)
2. Identical durations for all elements regardless of size
3. All elements animating simultaneously
4. Bounce that is too high (> 0.4) for non-playful UI
5. Durations under 0.15s (too fast to register) or over 2s per element (feels sluggish)
6. Animation that doesn't respond to interruption or gesture velocity

### Gaps
- No Apple source explicitly defines what makes animation feel "weighted." The principles above are synthesized from Apple's physics-based animation philosophy, Material Design's authentic motion documentation, and animation industry best practices.


## Appendix: Recommended SwiftUI Code Patterns for Premium Intro Animation

These patterns are synthesized from the research above and represent best-practice application of Apple's design principles to an intro animation sequence.

### Hero Element Reveal
```swift
// Fade + scale + blur clear for hero element
struct HeroReveal: View {
    @State private var isVisible = false
    
    var body: some View {
        Image("hero")
            .scaleEffect(isVisible ? 1.0 : 0.92)
            .opacity(isVisible ? 1.0 : 0.0)
            .blur(radius: isVisible ? 0 : 20)
            .animation(
                .smooth(duration: 1.0), // critically damped, ~1s
                value: isVisible
            )
            .onAppear {
                withAnimation { isVisible = true }
            }
    }
}
```

### Staggered Element Sequence
```swift
// Multiple elements with staggered delays
ForEach(Array(items.enumerated()), id: \.offset) { index, item in
    ItemView(item: item)
        .opacity(isVisible ? 1.0 : 0.0)
        .offset(y: isVisible ? 0 : 20)
        .animation(
            .smooth(duration: 0.6).delay(Double(index) * 0.12),
            value: isVisible
        )
}
```

### Glow Effect Layer
```swift
// Multi-layered glow for premium accent
Text("Title")
    .font(.largeTitle.weight(.bold))
    .foregroundStyle(.white)
    .shadow(color: .accentColor.opacity(0.5), radius: 10)
    .shadow(color: .accentColor.opacity(0.3), radius: 20)
    .shadow(color: .accentColor.opacity(0.15), radius: 40)
```

### Reduce Motion Fallback
```swift
@Environment(\.accessibilityReduceMotion) var reduceMotion

// Use crossfade instead of spatial motion when Reduce Motion is on
.animation(
    reduceMotion 
        ? .easeInOut(duration: 0.3) 
        : .smooth(duration: 0.8),
    value: isVisible
)
// Omit scale and offset transforms when Reduce Motion is on
.scaleEffect(reduceMotion ? 1.0 : (isVisible ? 1.0 : 0.92))
.offset(y: reduceMotion ? 0 : (isVisible ? 0 : 20))
```

### Quick-Reference Parameter Table

| Use Case | Animation | Duration | Bounce/Damping | Delay Pattern |
|---|---|---|---|---|
| Hero reveal | `.smooth(duration:)` | 0.8 - 1.0s | bounce: 0 | None (first) |
| Title text | `.smooth(duration:)` | 0.6 - 0.8s | bounce: 0 | 0.3 - 0.5s after hero |
| Subtitle / tagline | `.smooth(duration:)` | 0.5 - 0.7s | bounce: 0 | 0.15 - 0.2s after title |
| CTA button | `.snappy(duration:)` | 0.4 - 0.5s | bounce: 0.1 - 0.15 | 0.2s after subtitle |
| Background blur clear | `.easeOut(duration:)` | 1.0 - 1.5s | N/A | Starts with hero |
| Ambient glow pulse | `.easeInOut(duration:).repeatForever()` | 2.0 - 4.0s | N/A | After sequence completes |
| Particle / accent | `.smooth(duration:)` | 0.4 - 0.6s | bounce: 0 | Stagger 0.05 - 0.1s |

Sources aggregated from: Apple HIG Motion, WWDC 2018 (Designing Fluid Interfaces), WWDC 2023 (Animate with Springs), Apple SwiftUI Animation documentation, and the community sources cited throughout this document.
