# Recreating Apple's iOS 26 Liquid Glass in a SwiftUI `layerEffect` Metal shader (iOS 18 SDK, no `glassEffect`)

Scope: a code-level reference for a 7-second launch intro: an electric-blue, ice-white and amber glowing glass game-controller logo on black, rendered with a `[[ stitchable ]] half4 f(float2 position, SwiftUI::Layer layer, ...)` shader. Sources are dated where possible. The Apple session material is from June 2025 (WWDC25). The Apple HIG and API documentation pages are living documents, fetched 2026-10-14. The open-source repos were created June to December 2025 and updated into 2026. The reference shader and Swift wiring in the last section were compiled with `xcrun -sdk iphoneos metal -std=metal3.0` and type-checked with `swiftc -typecheck -target arm64-apple-ios17.0` against the local iPhoneOS18.1.sdk, with no errors or warnings. They have not been run on a device.

---

## Q1. What are the defining visual properties of Apple's Liquid Glass?

### Takeaway
Apple defines Liquid Glass first by **lensing**: light is bent and concentrated, not scattered like the old blur materials. Around that sit specular highlights that move with light and device motion, adaptive shadow, tint mapped to the brightness behind it, a thickness that grows with size, and transitions that **modulate the lensing rather than fade opacity**. In shader terms: an edge-concentrated refraction rim plus a moving, angle-dependent rim highlight are the identity. Blur and tint are secondary.

### Cited Findings
- **Lensing is the primary identity.** "The primary way Liquid Glass visually defines itself is through something called Lensing." "Where as previous materials scattered light, this new set of materials dynamically bends, shapes, and concentrates light in real time." (WWDC25 session 219 "Meet Liquid Glass", June 2025, Dynamics chapter) — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Materialize, don't fade.** "Instead of fading, Liquid Glass objects materialize in and out by gradually modulating the light bending and lensing, ensuring a graceful transition that preserves the optical integrity of the material." — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Response to interaction.** "Liquid Glass responds to interaction by instantly flexing and energizing with light." When moving between states it "dynamically morphs between the controls in each context… a singular floating plane". — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Specular highlights move with light and device motion.** "Light sources inside of this environment shine on the material producing highlights that respond to geometry… On interactions, such as locking and unlocking your phone, these lights move in space, causing light to travel around the material, defining its silhouette. And in some cases, the lighting responds to device motion." — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Size-dependent thickness.** "When glass flexes and morphs to larger sizes… its material characteristics change to simulate a thicker, more substantial material. It casts deeper, richer shadows, has more pronounced lensing and refraction effects, and a softer scattering of light." — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Adaptive shadow.** The element "increases the opacity of its shadow when it is over text… lowers the opacity of its shadow when it is over a solid light background." — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Adaptive light and dark.** "Each layer continuously adapts based on what's behind it… it can also independently switch between light and dark." — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Tint mapped to luminance.** "Selecting a color generates a range of tones that are mapped to content brightness underneath the tinted element… inspiration from how colored glass works in reality: changing its hue, brightness and saturation depending on what's behind without deviating too much from the intended color." — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Illumination from within.** "When you interact with Liquid Glass, the material illuminates from within… Starting right under your fingertips, the glow spreads throughout the element and onto any Liquid Glass elements nearby." — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Regular vs Clear.** "Regular is the most versatile… Clear… does not have adaptive behaviors. It is permanently more transparent, which allows the richness of the content underneath to come through." Clear "needs a dimming layer to darken the underlying content" for legibility. The two variants "should never be mixed". — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **HIG wording on the variants.** "The regular variant blurs and adjusts the luminosity of background content to maintain legibility." "The clear variant is highly translucent." "Only use clear Liquid Glass for components that appear over visually rich backgrounds." "If the underlying content is bright, consider adding a dark dimming layer of 35% opacity… If the underlying content is sufficiently dark… you don't need to apply a dimming layer." — [Apple HIG: Materials](https://developer.apple.com/design/human-interface-guidelines/materials)
- **Apple's developer summary.** Liquid Glass "blurs content behind it, reflects color and light of surrounding content, and reacts to touch and pointer interactions in real time." — [Apple: Applying Liquid Glass to custom views](https://developer.apple.com/documentation/swiftui/applying-liquid-glass-to-custom-views)
- **Avoid glass on glass.** "always avoid glass on glass… use fills, transparency, and vibrancy for the top elements." — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Icon material, the closest analogue to a glass logo.** "The material layers different elements like edge highlights, frostiness, and translucency… it really makes it seem as if the icons are lit from within." "Based on gyro input, you can see light moving on the edge of the icon." The design leverages "translucency, shadows per layer for added depth, and specular highlights that help to shape the elements". It also uses "chromatic shadows". (WWDC25 session 220 "Say hello to the new look of app icons", June 2025) — [Apple WWDC25 220](https://developer.apple.com/videos/play/wwdc2025/220/)

### Inferences
- How each property maps to a shader term:

  | Apple property | Shader term |
  |---|---|
  | Lensing | displacement of `layer.sample` position in the bezel band |
  | Thickness | bezel width and `thick` uniform, scaled with logo size |
  | Specular | rim band × light-angle lobe, animated `lightAngle` |
  | Frost | small disk blur, larger for Regular, near zero for Clear |
  | Vibrancy | saturation boost of the refracted sample |
  | Tint | multiply-style tint × luminance, not alpha-over |
  | Materialize | animate the refraction amount (`lens`) 0→1 together with blur and specular, not opacity |
  | Illumination | additive tint glow inside the SDF |
- On black, the intro should behave like the **Clear** variant (no adaptive dimming, high transparency) with the logo's own emissive art behind it. The HIG says no dimming layer is needed over dark content.
- The light-travelling-around-the-silhouette beat that Apple shows on lock and unlock is a natural hero moment for an intro: sweep `lightAngle` through 2π once.

### Gaps
- Apple has not published the material's shader, refractive index, bezel profile, blur radii or tint formula. Everything numeric below comes from reverse-engineering projects, not Apple.
- I found no Apple statement on whether Liquid Glass uses chromatic dispersion. Treat any dispersion as an artistic choice.
- The session 219 transcript has chapter markers only (Dynamics 1:29, Adaptivity 6:00, Principles 10:31), not per-quote timestamps.

---

## Q2. Which open-source recreations exist, and exactly how do they work?

### Takeaway
There are two technical families:

1. **Physically derived displacement profiles.** kube.io and archisvaze: a 1-D Snell's-law ray trace across the bezel, rotated around the shape by the SDF normal.
2. **Closed-form edge-factor shaders.** liquid-glass-studio, and LiquidGlassKit's Metal port of it: SDF, then `asin`/`tan` edge factor, then normal-directed offset, plus dispersion, Fresnel band and angular glare done in LCH.

CSS-only versions (rdev, shuding) are cheaper approximations.

### Cited Findings
**Repository inventory** (from the GitHub API, fetched 2026-10-14):

| Repo | Created | Last push | Stars | License | Technique |
|---|---|---|---|---|---|
| [iyinchao/liquid-glass-studio](https://github.com/iyinchao/liquid-glass-studio) | 2025-06-20 | 2026-09-11 | 741 | MIT | WebGL2/WebGPU, SDF + smin, edge factor, LCH Fresnel and glare |
| [DnV1eX/LiquidGlassKit](https://github.com/DnV1eX/LiquidGlassKit) | 2025-12-17 | 2026-01-09 | 455 | none listed | Metal port of the studio algorithm for iOS 13–18 |
| [archisvaze/liquid-glass](https://github.com/archisvaze/liquid-glass) | 2025-06-11 | 2026-10-14 | 797 | MIT | kube-style SVG displacement map, plus a WebGL ray version |
| [rdev/liquid-glass-react](https://github.com/rdev/liquid-glass-react) | 2025-06-10 | 2025-06-13 | 6390 | MIT | SVG `feDisplacementMap` with per-channel aberration |
| [shuding/liquid-glass](https://github.com/shuding/liquid-glass) | 2025-06-11 | 2026-03-26 | 1195 | MIT | canvas-generated displacement map and backdrop-filter chain |
| [BarredEwe/LiquidGlass](https://github.com/BarredEwe/LiquidGlass) | 2025-06-10 | 2025-12-21 | 199 | none listed | Metal, snapshot texture, heuristic refraction, mip blur |

**kube.io, "Liquid Glass in the browser" (Sept 4, 2025)**
- Surface functions over normalized distance from the edge, x ∈ [0, 1]:
  - Convex circle: `y = sqrt(1-(1-x)^2)`
  - Convex squircle: `y = (1-(1-x)^4)^(1/4)`
  - Concave: `1 - convex`
  - Lip: `mix(convex, concave, smootherstep(x))`
- Normal from the numerical derivative with δ = 0.001: `normal = (-f'(x), 1)`.
- Refraction: Snell's law with n1 = 1 (air) and n2 = 1.5, one refraction event, rays orthogonal to the background.
- Displacement map: 127 ray samples per radius, normalized by `maximumDisplacement`. Encoding is `r = 128 + x·127`, `g = 128 + y·127`, 128 is neutral, and `scale = maximumDisplacement`. Animating `scale` fades the effect without rebuilding the map.
- "Apple's Liquid Glass appears to favor convex profiles." The squircle gives "a softer flat→curve transition that keeps refraction gradients smooth."
- "Concave surfaces push rays outside the glass". This is avoided because it needs background beyond the object.
- Specular is "a simple rim light effect" that "varies based on the angle of the surface normal relative to a fixed light direction". The demo's default specular angle is −60°.

  — [kube.io](https://kube.io/blog/liquid-glass-css-svg/)
- kube.io per-component presets:

  | Component | Specular opacity | Specular saturation | Refraction | Blur |
  |---|---|---|---|---|
  | Magnifying glass | 0.5 | 9 | 1.0 | – |
  | Searchbox | 0.2 | 4 | 0.7 | 1.0 |
  | Switch | 0.5 | 6 | 1.0 | 0.2 |
  | Slider | 0.4 | 7 | 1.0 | 0.0 |
  | Music player | 0.4 | 6 | 1.0 | 1.0 (glass background opacity 0.6) |

  The magnifying glass "uses two displacement maps: one for the refraction on the sides, and one for the zooming." — [kube.io](https://kube.io/blog/liquid-glass-css-svg/)

**archisvaze/liquid-glass `index.html`, exact kube-style profile code**
```js
const SURFACE_FNS = {
  convex_squircle: (x) => Math.pow(1 - Math.pow(1 - x, 4), 0.25),
  convex_circle:   (x) => Math.sqrt(1 - (1 - x) * (1 - x)), ... };
function calculateRefractionProfile(glassThickness, bezelWidth, heightFn, ior, samples) {
  const eta = 1 / ior;
  function refract(nx, ny) { const dot = ny; const k = 1 - eta*eta*(1 - dot*dot);
    if (k < 0) return null; const sq = Math.sqrt(k);
    return [-(eta*dot + sq)*nx, eta - (eta*dot + sq)*ny]; }
  for (i...) { const x = i/samples, y = heightFn(x); const deriv = (heightFn(x+dx) - y)/dx;
    const mag = Math.sqrt(deriv*deriv + 1); const ref = refract(-deriv/mag, -1/mag);
    profile[i] = ref[0] * ((y * bezelWidth + glassThickness) / ref[1]); } }
// map: dX = -cos * disp / maxDisp ; d[idx] = 128 + dX*127*op   (op = 1px AA ramp)
```
- Specular map: `dot = |cos·Lx + sin·Ly|`, `edge = sqrt(max(0, 1-(1-fromSide)^2))` (about a 2-px rim), `col = 255·dot·edge`, `alpha = col·coeff·op`. The default angle is π/3.
- SVG chain: `feGaussianBlur(stdDev)` → `feDisplacementMap(scale = maxDisp·ratio)` → `feColorMatrix saturate(specSat)` composited *in* the specular mask → specular layer at `specOpacity`.
- Defaults: thickness 80, bezel 60, IOR 3.0, blur 0.3, specular opacity 0.5, specular saturation 4.

  — [archisvaze index.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/index.html)

**archisvaze WebGL fragment shader (per-pixel version, verbatim core)**
```glsl
float surfaceHeight(float t){ float s = 1.0 - t; return pow(1.0 - s*s*s*s, 0.25); }
float sd = sdRoundedRect(p, halfSize, uRadius);
if (sd > 0.0) { float shadowFalloff = exp(-sd*sd/800.0); gl_FragColor = vec4(0,0,0, uShadow*shadowFalloff*0.6); return; }
float bezel = min(uBezel, min(uRadius, min(halfSize.x, halfSize.y)) - 1.0);
float t = clamp(distFromEdge / bezel, 0.0, 1.0);
float dh = (surfaceHeight(min(t+dt,1.0)) - surfaceHeight(t)) / dt;
float slopeAngle = atan(dh * (uThickness / bezel));
float thetaR = asin(clamp(sin(slopeAngle)/uIOR, -1.0, 1.0));
float displacement = h * uThickness * (tan(slopeAngle) - tan(thetaR));
vec2 offset = -grad * displacement / uResolution;           // grad = normalized SDF gradient
vec3 color = sampleBgBlurred(refractedUV, uBlur);           // 16-tap Poisson disk
vec2 lightDir = normalize(vec2(0.5, -0.7));
float rimDot = abs(dot(grad, lightDir));
float rimFalloff = 1.0 - smoothstep(0.0, bezel*0.4, distFromEdge);
color += vec3(pow(rimDot*rimFalloff, 1.5) * uSpecular);
float innerShadow = 1.0 - smoothstep(0.0, bezel*0.6, distFromEdge);
color *= mix(1.0, 0.7, innerShadow*0.3);
float innerRim = smoothstep(0.0,2.0,distFromEdge) * (1.0 - smoothstep(2.0,5.0,distFromEdge));
color += vec3(innerRim*0.15*uSpecular);
color = mix(color, vec3(1.0), uTint);
float alpha = smoothstep(0.0, 1.5, distFromEdge);
```
- Defaults: 300×200, radius 60, thickness 50, bezel 60, IOR 3.0, blur 1.5, specular 0.55, tint 0.08, shadow 0.5. — [archisvaze webgl.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/webgl.html)

**liquid-glass-studio `fragment-main.glsl` and LiquidGlassKit `LiquidGlassFragment.metal`** (the Metal file header says it was created 2025-12-05 and is a near line-for-line port)
```glsl
const float N_R = 1.0 - 0.02; const float N_G = 1.0; const float N_B = 1.0 + 0.02;
float nmerged = -1.0 * (merged * u_resolution1x.y);            // depth inside, in points
float x_R_ratio = 1.0 - nmerged / u_refThickness;
float thetaI = safeAsin(pow(x_R_ratio, 2.0));
float thetaT = safeAsin(1.0 / u_refFactor * sin(thetaI));
float edgeFactor = -1.0 * tan(thetaT - thetaI);  if (nmerged >= u_refThickness) edgeFactor = 0.0;
// sample: offset = -normal * edgeFactor * u_refDistance * u_dpr * aspectFix
// per-channel: texture(tex, v_uv + offset * (1.0 - (N_c - 1.0) * factor)).c
float fresnelFactor = clamp(pow(1.0 + merged*u_resolution1x.y/1500.0*pow(500.0/u_refFresnelRange,2.0) + u_refFresnelHardness, 5.0), 0.0, 1.0);
// fresnel: LCH lightness += 20*fresnel*factor; mix(out, LCH_TO_SRGB(...), fresnel*factor*0.7*length(normal))
float glareAngle = (vec2ToAngle(normalize(normal)) - PI/4.0 + u_glareAngle) * 2.0;
float glareAngleFactor = (0.5 + sin(glareAngle)*0.5) * (farside ? 1.2*u_glareOppositeFactor : 1.2) * u_glareFactor;
glareAngleFactor = clamp(pow(glareAngleFactor, 0.1 + u_glareConvergence*2.0), 0.0, 1.0);
// glare: LCH of (refracted bg mixed with tint): L += 150*g*geo, C += 30*g*geo, L clamped to 120
outColor = mix(outColor, texture(u_bg, v_uv), smoothstep(-0.001, 0.001, merged));  // AA
```
- Studio UI defaults: refThickness 20, refDistance 0.05, refFactor (IOR) 1.4, refDispersion 7, Fresnel range 30 / hardness 20% / factor 20%, glare range 30 / hardness 20% / factor 90% / convergence 50% / opposite 80% / angle −45°, blur radius 1, tint alpha 0, shadow expand 25 / factor 15% / offset (0, −10). — [liquid-glass-studio Controls.tsx](https://github.com/iyinchao/liquid-glass-studio/blob/HEAD/src/Controls.tsx); [fragment-main.glsl](https://github.com/iyinchao/liquid-glass-studio/blob/HEAD/src/shaders/fragment-main.glsl)
- LiquidGlassKit presets:
  - glassThickness 6–10
  - refractiveIndex 1.1–1.5
  - dispersionStrength 5–15. The header comment says "0.0-0.02", which contradicts the presets.
  - fresnelDistanceRange 70
  - glareIntensity 0.01–0.1
  - glareDirectionOffset −π/4 or 0.9π
  - tint (0.9, 0.95, 1.0, 0.15), described as "near-clear with cool bias"
  - smooth-union smoothness 0.2 in SDF units normalized by view height
  - parameter comments: "1 = diamond; 2 = circle; 4 = squircle" corner exponent, and "1.45-1.52 for borosilicate glass feel"

  The repo shows no license, so treat it as reference, not copy-paste. — [LiquidGlassKit LiquidGlassView.swift](https://github.com/DnV1eX/LiquidGlassKit/blob/HEAD/Sources/LiquidGlassKit/LiquidGlassView.swift); [LiquidGlassFragment.metal](https://github.com/DnV1eX/LiquidGlassKit/blob/HEAD/Sources/LiquidGlassKit/LiquidGlassFragment.metal)

**rdev/liquid-glass-react**
- Chromatic aberration uses three `feDisplacementMap` passes with scales `S·(−1)`, `S·(−1 − 0.05a)` and `S·(−1 − 0.1a)` for R, G and B. They are recombined with `feBlend mode="screen"`, blurred with `stdDeviation = max(0.1, 0.5 − 0.1a)`, and composited only inside an edge mask. The mask is a radial gradient transparent until `max(30, 80 − 2a)%`, and `feFuncA discrete "0 0.05a 1"`. The centre is the unaberrated original.
- Defaults: displacementScale 70, blurAmount 0.0625, which gives `backdrop-filter: blur(4 + 32·0.0625 = 6px)` over dark (12 + … over light), saturation 140%, aberrationIntensity 2, elasticity 0.15.
- The rim is a 1.5 px masked border with `linear-gradient(135°, white 0 → 0.12 @33% → 0.40 @66% → 0)` in `screen` at 20% opacity, plus a copy in `overlay` (0.32 / 0.60). Box shadow: `0 0 0 0.5px rgba(255,255,255,.5) inset, 0 1px 3px rgba(255,255,255,.25) inset, 0 1px 4px rgba(0,0,0,.35)`.

  — [rdev index.tsx](https://github.com/rdev/liquid-glass-react/blob/HEAD/src/index.tsx)
- The shuding-derived displacement fragment is a non-physical "pinch toward centre": `d = roundedRectSDF(uv-0.5, 0.3, 0.2, 0.6); disp = smoothStep(0.8, 0, d-0.15); s = smoothStep(0,1,disp); uv' = (uv-0.5)*s + 0.5`. — [rdev shader-utils.ts](https://github.com/rdev/liquid-glass-react/blob/HEAD/src/shader-utils.ts)
- shuding: `backdrop-filter: url(#filter) blur(0.25px) contrast(1.2) brightness(1.05) saturate(1.1)` and `box-shadow: 0 4px 8px rgba(0,0,0,.25), 0 -10px 25px inset rgba(0,0,0,.15)`. — [shuding liquid-glass.js](https://github.com/shuding/liquid-glass/blob/HEAD/liquid-glass.js)

**BarredEwe/LiquidGlass (Metal)**
- Refraction is a heuristic: `offset = grad · pow(|sdfN|,10) · −0.16`.
- Blur: 9 jittered taps at mip `lod = mix(0,6,s^1.8)`, then `saturate 1.8`, then `mix(avg, avg², 0.45)`.
- Rim: `1 − pow(1 − |dot(grad,(−1,1))|, 0.5)` × edge^5 × 0.5.
- Veil `(0.96,0.98,1.0)` at 6%, plus 2% animated noise.

  — [BarredEwe shader](https://github.com/BarredEwe/LiquidGlass/blob/HEAD/Sources/LiquidGlass/Shaders/LiquidGlassShader.metal)

**Other sources**
- The ShaderToy `wccSDf` recreation is described by its author as "a simple ray tracing, following the Snell's law… not monte-carlo". A commenter suggests that normal-map distortion validated against a ray-traced reference is the cheaper route. — [r/GraphicsProgramming thread (mirror)](https://redlib.hackliberty.org/r/GraphicsProgramming/comments/1l9abq9/liquid_glass_with_glsl)

### Inferences
- For a SwiftUI `layerEffect`, the **studio/LiquidGlassKit architecture fits best**: analytic SDF → normal → offset → `layer.sample`. It needs no precomputed texture, which is good because only one `.image` argument is allowed (see Q8). For the **displacement magnitude**, the kube/archisvaze Snell profile is more physically grounded and easier to tune: bezel, thickness and IOR are real units.
- Studio and LiquidGlassKit order dispersion red > green > blue (N_R = 0.98 gives a larger red offset). Physically, blue has the higher index and bends most; rdev uses blue > green > red. Either reads as glass. The reference shader uses the physical order.

### Gaps
- I could not fetch the ShaderToy `wccSDf` source (the API needs a key). Its formulas are not extracted.
- LiquidGlassKit and BarredEwe have no license file, so code reuse status is unclear.

---

## Q3. The refraction maths: height profile, normal, Snell, displacement, and why a thin rim reads as glass

### Takeaway
Model the glass as a slab with a flat top and a rounded bezel of width `B`. With `t = clamp(−sdf / B, 0, 1)` and height `h(t)` (convex squircle preferred), the slope gives a surface normal. Snell's law with n ≈ 1.5 gives the refracted ray, and the lateral distance it travels to the background plane is the displacement. Apply it along the inward SDF normal. Displacement is large at the rim and **exactly zero on the flat top**. That band of bending, against an undistorted interior, is what reads as a physical lens rather than a fisheye.

### Cited Findings
- Height functions and normal (−f′, 1); Snell n1 = 1, n2 = 1.5; single refraction; orthogonal rays; "convex surfaces keep them inside" (the sample is pulled inward). — [kube.io](https://kube.io/blog/liquid-glass-css-svg/)
- On the convex circle, "the transition to the flat interior is harsher, producing sharper refraction edges". The squircle keeps "refraction gradients smooth" and makes the bezel look thinner. — [kube.io](https://kube.io/blog/liquid-glass-css-svg/)
- Displacement = `refracted.x · (h·bezel + thickness) / refracted.y`. The surface height is scaled by bezel width, so the profile is a true quarter-circle or squircle in pixels, sitting on a slab of `thickness`. — [archisvaze index.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/index.html)
- The bezel is clamped to `min(uBezel, min(radius, halfSize) − 1)`. — [archisvaze webgl.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/webgl.html)
- Closed-form alternative: `θi = asin((1 − d/T)²)`, `θt = asin(sin θi / n)`, `edge = tan(θi − θt)`, zero for `d ≥ T`. Offset = `−normal · edge · refDistance`. — [liquid-glass-studio fragment-main.glsl](https://github.com/iyinchao/liquid-glass-studio/blob/HEAD/src/shaders/fragment-main.glsl)
- Magnification is a separate "zoom" displacement map with "a stronger refraction effect" in kube's magnifying-glass component. — [kube.io](https://kube.io/blog/liquid-glass-css-svg/)
- Normals by finite differences of the SDF:
  - Studio and LiquidGlassKit use central differences with an epsilon taken from `dfdx`/`dfdy`, scaled ×1414 rather than normalized, so `length(normal)` also acts as an edge weight.
  - They also offer a 4-tap diagonal (isotropic) variant with ε = 0.7071·0.0005.
  - archisvaze uses a forward difference with ε = 0.5 px, normalized.

  — [LiquidGlassKit fragment](https://github.com/DnV1eX/LiquidGlassKit/blob/HEAD/Sources/LiquidGlassKit/LiquidGlassFragment.metal); [archisvaze webgl.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/webgl.html)

### Inferences
- **Displacement across the bezel.** I computed these from the archisvaze/kube formula with n = 1.5; x = 0 is the rim and x = 1 is the start of the flat top. Values are pixels, or points if inputs are points.

  | Profile | T | B | 0 | .1 | .2 | .3 | .4 | .5 | .6 | .7 | .8 | .9 | 1 |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|---|
  | convex squircle | 40 | 30 | 44.7 | 27.7 | 15.8 | 9.4 | 5.5 | 3.0 | 1.5 | 0.6 | 0.2 | 0 | 0 |
  | convex circle | 40 | 30 | 44.1 | 27.4 | 22.1 | 18.3 | 15.1 | 12.3 | 9.6 | 7.1 | 4.7 | 2.3 | 0 |

  The squircle puts about 90% of the bending in the outer ~40% of the bezel. That is the thin, bright, "liquid" rim. The circle spreads it across the whole bezel and reads as a fatter lens with a visible crease where it meets the flat top.
- **Studio edge factor**, computed by me (n = 1.4, d/T = 0…1 in steps of 0.1): 0.98, 0.34, 0.22, 0.16, 0.11, 0.07, 0.05, 0.03, 0.01, 0.003, 0. The falloff is concentrated in a similar way.
- **Maximum shift is about 1.1 × (T + B·h)** at the outermost pixel. Use it to size `maxSampleOffset` (Q8).
- **Why the rim reads as glass.** A real thick slab with rounded edges only deviates rays where the surface tilts. The flat top passes the background undistorted except for blur and tint. The eye reads "solid transparent object" from the contrast between a stable interior and a strongly bending rim. Full-surface distortion reads as a water ripple or fisheye. This is consistent with kube.io's flat-interior model and Apple's "concentrates light" wording.
- **Centre magnification is optional.** For a hero logo, a gentle zoom of 2–6% (`off += -(p - c) * (1 - 1/m)` inside the flat region) adds "thick lens" weight. Apple says larger glass gets "more pronounced lensing". Keep it subtle, or the emblem behind the glass will swim.
- **Bezel rule for a controller silhouette.** Keep `B ≤ ~0.8 × the thinnest half-width` of the shape. Otherwise the two sides' bezels overlap, there is no flat region, and the whole shape distorts. archisvaze clamps for the same reason.

### Gaps
- Apple's actual bezel profile and index are unknown. kube.io's "convex, squircle" is an observation, not confirmed by Apple.
- No source models the second refraction (exit) or a gap between glass and background. All the models are single-surface approximations.

---

## Q4. Chromatic dispersion, specular rim, blur and saturation, inner shadow and drop shadow: formulas and amounts

### Takeaway
Premium settings are small:
- per-channel offset spread of about ±5–15% of the local displacement, applied only where displacement exists (the rim)
- a 2–4 pt rim highlight whose strength follows `dot(normal, light)` with a weaker opposite-side lobe, and which **brightens and saturates the colour behind it** rather than adding flat white
- a saturation boost of about 1.1–1.8×
- inner edge darkening of up to about 9%
- a soft exponential shadow

### Cited Findings
- **Dispersion amounts in code:**
  - studio: per-channel UV scale `1 − (n_c − 1)·factor` with n_R/n_B = 1 ∓ 0.02 and a default factor of 7, so R ×1.14 and B ×0.86 of the base offset
  - LiquidGlassKit presets: 5–15, so ±10–30%
  - rdev, aberration a = 2: G ×1.10 and B ×1.20, masked to the outer ~24% of a radial gradient

  — [liquid-glass-studio](https://github.com/iyinchao/liquid-glass-studio/blob/HEAD/src/shaders/fragment-main.glsl); [LiquidGlassKit](https://github.com/DnV1eX/LiquidGlassKit/blob/HEAD/Sources/LiquidGlassKit/LiquidGlassView.swift); [rdev](https://github.com/rdev/liquid-glass-react/blob/HEAD/src/index.tsx)
- One packaged component defaults its chromatic aberration to 0 and says values of 2–5 look best. — [@real-human/liquid-glass README](https://cdn.jsdelivr.net/npm/@real-human/liquid-glass@1.2.0/README.md) (secondary, via search snippet)
- **Rim and Fresnel band (studio).** `clamp(pow(1 + d·k + hardness, 5), 0, 1)` with `k = (500/range)²/1500`. With range 30 and hardness 0.2, that is 0.185 per point, so the band falls from 1 at the edge to about 0.11 at 3 pt and about 0.002 at 5 pt. Blend `fresnel · 0.2 · 0.7` toward a lightened tint, which is about 14% at most. — [liquid-glass-studio](https://github.com/iyinchao/liquid-glass-studio/blob/HEAD/src/shaders/fragment-main.glsl)
- **Angular glare (studio).**
  - Doubled angle `2·(atan2(n) − π/4 + offset)`, which gives two opposite lobes.
  - `(0.5 + 0.5·sin)` × (far side ? 1.2·opposite : 1.2) × factor, raised to `0.1 + 2·convergence`.
  - The colour is the **refracted background** with LCH L += 150·g and C += 30·g, so highlights take the hue of what is behind them.

  — [liquid-glass-studio](https://github.com/iyinchao/liquid-glass-studio/blob/HEAD/src/shaders/fragment-main.glsl)
- **kube/archisvaze specular.**
  - `|dot(normal, L)|` (abs gives both the lit side and the far side) × a ~2 px rim.
  - In the SVG chain, the refracted image is **saturated by a factor of 4–9** and shown only through the specular mask at opacity 0.2–0.5.

  — [kube.io](https://kube.io/blog/liquid-glass-css-svg/); [archisvaze index.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/index.html)
- **WebGL rim (archisvaze).** `pow(|dot(n,L)| · (1 − smoothstep(0, 0.4B, inside)), 1.5) · spec`, light `normalize(0.5, −0.7)`, plus a hairline `smoothstep(0,2)·(1 − smoothstep(2,5)) · 0.15 · spec`. **Inner shadow** is `color *= mix(1, 0.7, 0.3·(1 − smoothstep(0, 0.6B, inside)))`, which is at most 9% darkening. **Drop shadow** is `exp(−sd²/800)·0.6·shadow`. — [archisvaze webgl.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/webgl.html)
- **Studio drop shadow.** `exp(−|d|/expand)·0.6·factor`, expand 25, factor 0.15, offset (0, −10) px, subtracted from the background. — [liquid-glass-studio fragment-bg.glsl](https://github.com/iyinchao/liquid-glass-studio/blob/HEAD/src/shaders/fragment-bg.glsl)
- **Blur and saturation amounts:**
  - rdev: backdrop blur 6 px over dark, saturation 140% (180% in the container variant)
  - shuding: blur 0.25 px, contrast 1.2, brightness 1.05, saturate 1.1
  - BarredEwe: saturation 1.8 and a mild contrast curve
  - kube: blur levels 0–1 per component

  — [rdev](https://github.com/rdev/liquid-glass-react/blob/HEAD/src/index.tsx); [shuding](https://github.com/shuding/liquid-glass/blob/HEAD/liquid-glass.js); [BarredEwe](https://github.com/BarredEwe/LiquidGlass/blob/HEAD/Sources/LiquidGlass/Shaders/LiquidGlassShader.metal); [kube.io](https://kube.io/blog/liquid-glass-css-svg/)
- **Thickness, shadow and scattering scale together.** Apple says bigger glass has "deeper, richer shadows… more pronounced lensing… softer scattering", and app icons use "chromatic shadows". — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/); [Apple WWDC25 220](https://developer.apple.com/videos/play/wwdc2025/220/)

### Inferences
- **Dispersion recipe.** Sample R at `off·(1 − δ)` and B at `off·(1 + δ)` with δ ≈ 0.05–0.10, and weight by `saturate(shift / (0.5·T))`. This gives zero fringing on the flat top automatically. Total fringe width stays at about 1–2 pt at the very rim.
- **Highlight colour.** `hi = saturate(mix(luma, col, 2–3) · 1.6–1.8 + 0.3)`. Over the electric-blue and amber content, the rim then flashes as saturated blue and gold rather than grey-white, which is the premium tell. Add a separate faint white hairline (≤ 0.12) for definition over black.
- **Light direction.** Use a top-left light (−3π/4 in SwiftUI's y-down space) and a far-side lobe at about 0.5–0.8 of the lit-side strength (studio 0.8; LiquidGlassKit `glareOppositeSideBias`).
- **Chromatic shadow.** On black, a dark drop shadow is invisible. Make the "shadow" darken the glow behind the rim instead, which separates the slab. Optionally add a faint coloured underglow (tint × 0.1, offset down 6–10 pt) as an analogue of Apple's "chromatic shadows".

### Gaps
- There are no measured values for Apple's blur radius, saturation or rim width. All the numbers are from community recreations.
- I found no authoritative "how much dispersion is too much" study. Guidance is from implementation defaults and one README.

---

## Q5. How do glass shapes merge (SDF smooth-min), and how should glass appear and disappear?

### Takeaway
Represent every glass blob as one SDF and combine them with a polynomial smooth-min whose `k` is the blend width in points. Apple's `GlassEffectContainer(spacing:)` behaves like this: larger spacing means blending starts earlier. Animate blob positions with a spring and `k` with a bump during contact to get the liquid neck. Appear and disappear by animating refraction strength, blur and specular from 0 (plus a slight scale), not alpha.

### Cited Findings
- **Container semantics.** "The larger the spacing value on the container, the sooner the Liquid Glass effects behind views blend together and merge the shapes during a transition. A spacing value… larger than the spacing of an interior HStack… causes Liquid Glass effects to blend together at rest." — [Apple: Applying Liquid Glass to custom views](https://developer.apple.com/documentation/swiftui/applying-liquid-glass-to-custom-views)
- "As shapes near one another, their paths start to blend into one another. The higher the spacing, the sooner blending begins." — [Apple: GlassEffectContainer](https://developer.apple.com/documentation/swiftui/glasseffectcontainer)
- **Transitions.**
  - `matchedGeometry` is the default for effects within the container's spacing.
  - `materialize` is for effects "farther from each other than the container's assigned spacing".
  - "The system applies more than opacity changes."
  - `glassEffectID(_:in:)` with a `@Namespace` drives morphs.
  - `glassEffectUnion(id:namespace:)` merges shapes at rest.

  — [Apple: Applying Liquid Glass to custom views](https://developer.apple.com/documentation/swiftui/applying-liquid-glass-to-custom-views)
- **One render for all shapes.** "SwiftUI renders the effects together, improving rendering performance and allowing the effects to interact with and morph into one another." — [Apple: GlassEffectContainer](https://developer.apple.com/documentation/swiftui/glasseffectcontainer)
- **Smooth union in Metal (LiquidGlassKit).** `h = clamp(0.5 + 0.5·(b − a)/k, 0, 1); return mix(b, a, h) − k·h·(1 − h);`. It is applied across up to 16 rounded rectangles with superellipse corners. — [LiquidGlassKit fragment](https://github.com/DnV1eX/LiquidGlassKit/blob/HEAD/Sources/LiquidGlassKit/LiquidGlassFragment.metal)
- **Polynomial smin (Quilez).** iq's article lists exponential, power, root and two polynomial smin variants. The polynomial is "probably the fastest, and also the most intuitive to control, for k maps directly to a blending band size/distance". The second polynomial form is `h = max(k − |a − b|, 0)/k; min(a, b) − h²·k/4`. — [Inigo Quilez: smooth minimum](https://iquilezles.org/articles/smin) (via search snippet; the page returned 404 to direct fetch); [GameDev.net shaderlab](https://gamedev.net/shaderlab/28-smooth-sdf-blending/)
- The polynomial smin "probably suffers from second order discontinuities (derivatives), but visually is pleasing enough". — [glsl-smooth-min](https://github.com/glslify/glsl-smooth-min)
- **Materialize.** Glass objects "materialize in and out by gradually modulating the light bending and lensing", and respond by "flexing and energizing with light". — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- kube.io animates SVG `scale` to fade the effect without rebuilding the map. — [kube.io](https://kube.io/blog/liquid-glass-css-svg/)
- **Spring-driven deformation.** rdev uses `elasticity 0.15` and stretch ∝ `min(dist/300, 1) · elasticity`. studio uses a spring-followed mouse (`u_mouseSpring`) for the second blob. — [rdev](https://github.com/rdev/liquid-glass-react/blob/HEAD/src/index.tsx); [liquid-glass-studio](https://github.com/iyinchao/liquid-glass-studio/blob/HEAD/src/shaders/fragment-main.glsl)

### Inferences
- **Mapping container spacing to `k`.** This is my derivation for the quadratic smin `min(a,b) − h²k/4`. Take two shapes with edge gap `g`:
  - At shape A's surface (a = 0, b = g), the blend is active when g < k, so the surfaces start to **bulge toward each other** when the gap falls below k.
  - At the midpoint (a = b = g/2), the value is g/2 − k/4, so a **bridge forms** when g < k/2.
  - To mimic "spacing S", use k ≈ S to 2S in points.
- **Neck quality.** Inside a smin neck the field is not a true distance. The bezel there reads slightly wider and softer, which actually looks liquid. Compute normals by finite differences of the *combined* SDF so highlights flow continuously across the neck.
- **Controller silhouette.** A rounded-rectangle body plus two circle grips, each smin'd with k ≈ 0.08–0.2 logo units, reads as a modern pad. Pull the grips apart (`split` 1 → 0 with an under-damped spring) so they drop into the body and wobble once. Bump k by +0.08 during contact for the "liquid" neck.
- **Materialize recipe.** Animate:
  - `lens` 0 → 1 with a spring of about 10% overshoot ("flexing")
  - `blur` 0 → target
  - `spec` 0 → target
  - optionally a scale of 0.96 → 1 on `logoScale`

  Keep alpha at 1 inside the SDF the whole time: at lens = 0 the glass is invisible because the samples are undisplaced. Reverse the same curves to dematerialize.

### Gaps
- Apple's internal blending function and its spacing-to-blend mapping are undocumented. The k ↔ spacing mapping above is my derivation, not Apple's.
- I could not fetch iq's article directly (404), so the variant list relies on search snippets.

---

## Q6. What makes glass look cheap versus premium?

### Takeaway
"Cheap" comes from distortion everywhere, rainbow fringes, a uniform white stroke as the rim, static lighting, aliased or sharp-cornered silhouettes, thin features, baked-in bevels, and glass over a flat black or empty background. "Premium" is a stable interior, a thin bending rim, a hue-preserving moving highlight, continuous-curvature (squircle) corners, bold rounded shapes, and rich content behind the glass.

### Cited Findings
- Apple contrasts lensing with older materials that "scattered light". Glass should bend and concentrate light, not just blur. — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Icon guidance:**
  - "Ideally, sharp edges and thin lines should be avoided. Instead, using rounder corners makes it easier for the light to seamlessly travel on the edges of an element."
  - Use "bolder line weights".
  - "Pairing back any built-in static effects… like drop shadows or bevelled edges."
  - "Realistic 3D objects and perspectives… can compete with the material qualities."

  — [Apple WWDC25 220](https://developer.apple.com/videos/play/wwdc2025/220/)
- Use the System Light and Dark gradients "instead of pure white or black backgrounds… they provide the ideal canvas for our material effects". "Softer light-to-dark gradients harmonize best with the direction of light." — [Apple WWDC25 220](https://developer.apple.com/videos/play/wwdc2025/220/)
- **Overuse.** "Use Liquid Glass effects sparingly… overusing this material… can provide a subpar user experience." "Avoid tinting all your elements." — [Apple HIG: Materials](https://developer.apple.com/design/human-interface-guidelines/materials); [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- **Profile choice.** The circle profile gives a "harsher" flat transition and "sharper refraction edges". The squircle keeps gradients smooth. — [kube.io](https://kube.io/blog/liquid-glass-css-svg/)
- **Corners.** LiquidGlassKit exposes a superellipse corner exponent ("4 = squircle") for continuous corners. — [LiquidGlassKit](https://github.com/DnV1eX/LiquidGlassKit/blob/HEAD/Sources/LiquidGlassKit/LiquidGlassView.swift)
- **Anti-aliasing:**
  - archisvaze uses `alpha = smoothstep(0, 1.5, distFromEdge)`.
  - studio blends with `smoothstep(−0.001, 0.001, merged)` in normalized units.
  - kube maps add a 1-px `op` ramp outside the radius.

  — [archisvaze webgl.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/webgl.html); [liquid-glass-studio](https://github.com/iyinchao/liquid-glass-studio/blob/HEAD/src/shaders/fragment-main.glsl); [archisvaze index.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/index.html)
- **Aberration as a tell.** Subtle, selective aberration reads as cinematic, while uniform aberration reads as an amateur filter. This is a weak, camera-oriented source. — [productnation (2026)](https://productnation.co/my/31984/chromatic-aberration-lens-effect-cinematic-look-XID0/)

### Inferences
Checklist for the intro:

1. Displacement exists only in the bezel band, so the emblem inside stays crisp.
2. Dispersion is weighted by displacement and stays at or below about 10%.
3. The highlight is angle-dependent, has two lobes, keeps the hue behind it, and moves (light sweep).
4. Edges are anti-aliased at one device pixel: `cov = saturate(0.5 − d·displayScale)`.
5. Corners use squircle or smin geometry, never sharp joins.
6. The silhouette has bold mass, with grips and body at least 40–60 pt thick at hero size. No thin outlines in glass; draw fine detail as emissive art *behind* the glass.
7. There is something bright behind every part of the rim at the hero moment.
8. Avoid a static "CSS border" stroke as the only rim cue.
9. No noise or grain unless it is very small (BarredEwe uses 2%).

### Gaps
- No Apple or independent source rates specific recreations. The cheap-versus-premium criteria are compiled from Apple's design guidance and implementation behaviour.

---

## Q7. On a black background, what should sit behind the glass so it reads strongly?

### Takeaway
Refraction of black is black, so glass over pure black shows only its rim highlights. Put moving, bright, coloured content behind the glass: the controller's own emissive line art, soft aurora gradients in the brand colours, and especially a bright streak that **crosses behind the rim** so the lens visibly drags it around the silhouette.

### Cited Findings
- "Only use clear Liquid Glass for components that appear over visually rich backgrounds." — [Apple HIG: Materials](https://developer.apple.com/design/human-interface-guidelines/materials)
- Clear "allows the richness of the content underneath to come through and interact with the glass in beautiful ways." — [Apple WWDC25 219](https://developer.apple.com/videos/play/wwdc2025/219/)
- System gradients are preferred "instead of pure white or black backgrounds"; the material should seem "lit from within"; "with the background being glass, you can see the wallpaper through all of the translucent layers." — [Apple WWDC25 220](https://developer.apple.com/videos/play/wwdc2025/220/)
- In SwiftUI the shader's `layer` is "a subregion of the rasterized contents of `self`". The glass can only bend what is drawn *in the view the effect is applied to*. — [Apple: layerEffect](https://developer.apple.com/documentation/swiftui/view/layereffect(_:maxsampleoffset:isenabled:))

### Inferences
- **Layer recipe**, back to front, all inside the view that receives `.layerEffect`:
  1. Black.
  2. Two or three large, low-intensity radial glows: electric blue around #2EA8FF at about 50%, amber around #FFA833 at about 40%, slightly off-centre, drifting slowly. This gives the frost something to scatter and makes the slab body visible.
  3. A thin ice-white (around #E8F6FF) light streak, blurred 4–8 pt, sweeping diagonally behind the logo between about 1.2 s and 4.7 s. As it crosses the bezel it bends and wraps, which is the single strongest "this is glass" cue.
  4. The controller emblem itself (SF Symbol `gamecontroller.fill` or custom paths) as emissive electric-blue art with a glow, slightly smaller than the glass slab. The flat interior shows it crisply and the rim warps its edges.
  5. Optional amber button and d-pad "LEDs" that pulse during the "illuminate from within" beat.

  The colour hex values are my suggestions; the brief named the colours only.
- **Intro beats** (inference, built on Apple's described behaviours):

  | Time | Beat |
  |---|---|
  | 0–0.8 s | glow blooms on black |
  | 0.8–2.0 s | glass materializes (lens spring) |
  | 1.0–3.0 s | grips merge into the body (smin spring) |
  | 3.2–4.6 s | light travels once around the silhouette ("lights move in space… defining its silhouette") |
  | 4.6–5.8 s | inner illumination pulse spreads |
  | 6.3–7.0 s | dematerialize, or hand off to the app |

- Give the glass body a faint tint veil (about 3–6% of the tint colour, as in BarredEwe's 6% veil) so the slab never reads as a hole when no content is behind a region.

### Gaps
- No source specifically addresses Liquid Glass over pure-black cinematic backgrounds. The recipe applies Apple's "visually rich background" guidance and basic optics.

---

## Q8. Performance on mobile GPUs at 120 Hz: sample counts, blur, SDF cost

### Takeaway
The cost is dominated by `layer.sample` count × shaded area. Early-out outside the SDF, do normals and dispersion only inside the bezel band, keep the blur at 9 taps or fewer (bilinear filtering widens each tap), and keep the effect's view no larger than needed. A single `layerEffect` cannot do multi-pass blurs (Gaussian or dual Kawase), so design the backdrop to be soft already. `maxSampleOffset` must cover the largest displacement plus blur radius.

### Cited Findings
- **`maxSampleOffset`.** "If the shader function samples from the layer at locations not equal to the destination position, this value must specify the maximum sampling distance in each axis, for all source pixels." — [Apple: layerEffect](https://developer.apple.com/documentation/swiftui/view/layereffect(_:maxsampleoffset:isenabled:))
- **Signature.** `[[ stitchable ]] half4 name(float2 position, SwiftUI::Layer layer, args...)`. `position` is in user-space coordinates. `Layer::sample(float2)` "returns a linearly-filtered pixel value… as a premultiplied RGBA pixel value". "Views backed by AppKit or UIKit views may not render into the filtered layer." — [Apple: layerEffect](https://developer.apple.com/documentation/swiftui/view/layereffect(_:maxsampleoffset:isenabled:))
- **Return value.** Return "the premultiplied color value in the color space of the destination (typically extended sRGB)". — [Apple: Shader](https://developer.apple.com/documentation/swiftui/shader)
- **Argument types:**
  - `.color` arrives as `half4`, premultiplied.
  - `.floatArray` arrives as `device const float *ptr, int count`.
  - `.image` arrives as `texture2d<half>`, and "only one image parameter is supported per Shader instance".
  - `.boundingRect` arrives as `float4(x, y, w, h)`.

  — [Shader.Argument.color](https://developer.apple.com/documentation/swiftui/shader/argument/color(_:)); [floatArray](https://developer.apple.com/documentation/swiftui/shader/argument/floatarray(_:)); [image](https://developer.apple.com/documentation/swiftui/shader/argument/image(_:)); [boundingRect](https://developer.apple.com/documentation/swiftui/shader/argument/boundingrect)
- Include the header with `#include <SwiftUI/SwiftUI_Metal.h>`; layer effects can read the view's size without changing its layout. — [Hacking with Swift](https://www.hackingwithswift.com/quick-start/swiftui/how-to-add-metal-shaders-to-swiftui-views-using-layer-effects). Apple's docs say `<SwiftUI/SwiftUI.h>`. Both headers exist in the iOS 18.1 SDK (checked locally).
- **Cost guidance:**
  - A `layerEffect` that samples widely is the expensive case. Animation via `TimelineView` means real GPU work every frame. — [drobinin.com](https://drobinin.com/consulting/custom-ui-animations/building-custom-ios-ui-that-stays-smooth/)
  - One author estimates the A17 Pro at about 2.15 TFLOPS, roughly 5000 FLOPs per pixel per frame in theory. That is a theoretical peak only. — [Jacob's Tech Tavern](https://blog.jacobstechtavern.com/p/metal-in-swiftui-how-to-write-shaders)
  - The 120 Hz frame budget is about 8.33 ms. — [axiom display-performance skill](https://skills.cat/skills/charleswiltgen/axiom/axiom-display-performance) (secondary)
- **Blur techniques in the recreations:**
  - archisvaze: 16-tap Poisson disk
  - BarredEwe: 9 jittered taps with mip LOD (needs a texture with mips, which `layer.sample` does not expose)
  - studio: separable two-pass Gaussian with up to 200-radius weights
  - LiquidGlassKit: pre-blurred background texture

  — [archisvaze webgl.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/webgl.html); [BarredEwe](https://github.com/BarredEwe/LiquidGlass/blob/HEAD/Sources/LiquidGlass/Shaders/LiquidGlassShader.metal); [studio hblur](https://github.com/iyinchao/liquid-glass-studio/blob/HEAD/src/shaders/fragment-bg-hblur.glsl)
- **Dual Kawase** (Bjørge, ARM, SIGGRAPH 2015) was designed for bandwidth-limited mobile GPUs: downsample and upsample passes with fewer texel reads. KWin adopted it for "virtually infinite blur with very very little performance cost". It is multi-pass. — [VLC MR 7461](https://code.videolan.org/videolan/vlc/-/merge_requests/7461); [KWin blur.h](https://invent.kde.org/plasma/kwin/-/blob/0179f741bbd4cc01da5866fdf7b6a302869a099b/effects/blur/blur.h)

### Inferences
- **Per-pixel budget of the reference shader:**
  - *Outside the glass:* 1 SDF evaluation (3 primitives + 2 smin, about 40 ALU ops) + 1 sample, then early return.
  - *Flat interior:* 1 SDF + 9 samples (blur) + about 40 ALU ops.
  - *Bezel band:* 5 SDF evaluations (value + 4 for the normal) + Snell profile (2 squircle evaluations, 2 sqrt, 1 rsqrt, about 40 ops) + 11 samples (9 blur + R + B).
- **Example load.** A 400×300 pt logo at 3× is about 1.08 Mpx. At 120 Hz that is about 130 Mpx/s, about 1.4 G samples/s worst case in the glass region. That is heavy but bounded. Profile on device with Instruments (Metal System Trace).
- **Optimisations, in order of value:**
  1. **Shrink the shaded area.** Apply `.layerEffect` to a backdrop view that is only the logo region plus margin, with the black remainder drawn outside the effect.
  2. **Early-out** for `d > shadowRange`.
  3. **Gate** the normal and dispersion work behind `t < 1`.
  4. **Precompute the bezel profile** in Swift as a 32–64-entry `.floatArray`, sampled with `mix` between entries, replacing the per-pixel Snell maths.
  5. **Use an analytic gradient** per primitive, or a 3-tap tetrahedral difference, instead of 4 central SDF taps.
  6. **Keep colour maths in `half`.**
  7. **Reduce blur taps when blur ≤ 1 pt.** For heavy frost, do not loop more: pre-soften the backdrop content (blurred gradients), or pass a pre-blurred static `.image` (the one allowed image) when the backdrop is static.
- **`maxSampleOffset`** ≥ max shift (about 1.1·(T + B)) × (1 + dispersion) + blur radius. For B = 24 and T = 22 pt that is about 48 pt. Larger values presumably make SwiftUI rasterize more padding around the layer (not confirmed in the docs), so don't over-specify.
- **Dynamic content.** Do not put `UIViewRepresentable` content such as `AVPlayerLayer` or `MTKView` inside the effected view; per the docs it will not render into the layer. Animate the backdrop with SwiftUI shapes, gradients and `Canvas`.

### Gaps
- I found no published benchmark of `layerEffect` sample throughput on A18/A19-class GPUs, and no per-sample cost numbers. Profile on the iPhone 17 Pro Max.
- I compiled a test `[[stitchable]]` function using `dfdx` successfully against the iOS 18.1 SDK, but did **not** verify on device that derivatives give correct values inside SwiftUI's stitched fragment pipeline. The reference shader avoids derivatives for this reason.
- To exceed 60 Hz, iPhone apps reportedly need `CADisableMinimumFrameDurationOnPhone`, and Low Power Mode caps ProMotion at 60 Hz. I did not verify these against Apple docs in this pass.
- The exact behaviour of `layer.sample` outside the rasterized region (transparent vs clamped) is not stated in the fetched docs.

---

## Q9. Synthesis: complete reference stitchable shader and SwiftUI wiring

### Takeaway
One `[[ stitchable ]]` function covers the whole effect:
- SDF silhouette with smin merge
- kube/archisvaze Snell bezel profile
- inward normal-directed `layer.sample` displacement, gated to the bezel
- physically ordered, rim-only dispersion
- 9-tap disk frost
- saturation and colour-glass tint
- inner shadow
- two-lobe hue-preserving rim specular plus a white hairline
- inner glow
- one-pixel anti-aliasing and a separation shadow

It is driven by a `TimelineView` keyframe function with all parameters animated as plain floats. Both files compile and type-check against the iOS 18.1 SDK.

### Cited Findings
- The signature, sampling semantics and `maxSampleOffset` rule come from [Apple: layerEffect](https://developer.apple.com/documentation/swiftui/view/layereffect(_:maxsampleoffset:isenabled:)). `.color` is a premultiplied `half4` per [Shader.Argument.color](https://developer.apple.com/documentation/swiftui/shader/argument/color(_:)).
- Formula provenance:
  - squircle height and Snell profile: [kube.io](https://kube.io/blog/liquid-glass-css-svg/), [archisvaze index.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/index.html)
  - inner shadow and hairline: [archisvaze webgl.html](https://github.com/archisvaze/liquid-glass/blob/HEAD/webgl.html)
  - two-lobe glare, hue-preserving highlight and exponential shadow: [liquid-glass-studio](https://github.com/iyinchao/liquid-glass-studio/blob/HEAD/src/shaders/fragment-main.glsl)
  - smooth union: [LiquidGlassKit](https://github.com/DnV1eX/LiquidGlassKit/blob/HEAD/Sources/LiquidGlassKit/LiquidGlassFragment.metal), [iq smin](https://iquilezles.org/articles/smin)

### Inferences
**`LiquidGlassIntro.metal`** (my synthesis; compiled with `xcrun -sdk iphoneos metal -std=metal3.0`, iPhoneOS18.1.sdk, 0 warnings)
```metal
#include <metal_stdlib>
#include <SwiftUI/SwiftUI.h>
using namespace metal;

static inline float sdRoundRect(float2 p, float2 halfSize, float r) {
    float2 q = abs(p) - halfSize + r;
    return min(max(q.x, q.y), 0.0f) + length(max(q, 0.0f)) - r;
}
static inline float sdCircle(float2 p, float r) { return length(p) - r; }

// Quadratic polynomial smooth-min (iq). k = blend band width, same units as a and b.
static inline float smin(float a, float b, float k) {
    k = max(k, 1e-4f);
    float h = max(k - abs(a - b), 0.0f) / k;
    return min(a, b) - h * h * k * 0.25f;
}

// Controller silhouette in logo units (1 unit = s points). split: 0 merged … 1 grips apart.
static float controllerSDF(float2 p, float s, float k, float split) {
    float2 q = p / s;
    float body  = sdRoundRect(q - float2(0.0f, -0.06f), float2(0.60f, 0.24f), 0.24f);
    float2 gOff = float2(0.50f + 0.30f * split, 0.20f + 0.18f * split);
    float gripL = sdCircle(q - float2(-gOff.x, gOff.y), 0.28f);
    float gripR = sdCircle(q - float2( gOff.x, gOff.y), 0.28f);
    float d = smin(body, gripL, k);
    d = smin(d, gripR, k);
    return d * s;
}

static float2 sdfNormal(float2 p, float s, float k, float split) {   // outward unit normal
    const float e = 0.35f;                                            // ~1 px at 3x
    float dx = controllerSDF(p + float2(e, 0.0f), s, k, split) - controllerSDF(p - float2(e, 0.0f), s, k, split);
    float dy = controllerSDF(p + float2(0.0f, e), s, k, split) - controllerSDF(p - float2(0.0f, e), s, k, split);
    float2 g = float2(dx, dy);
    return g * rsqrt(max(dot(g, g), 1e-8f));
}

static inline float squircleH(float t) {          // kube.io convex squircle; t: 0 rim → 1 flat
    float s = 1.0f - t; s *= s; s *= s;
    return sqrt(sqrt(max(1.0f - s, 0.0f)));
}

// Single refraction, vertical view ray (kube/archisvaze). Returns inward shift in points.
static float bezelShift(float t, float bezel, float thick, float eta /* 1/ior */) {
    const float e = 1e-3f;
    t = clamp(t, e, 1.0f);
    float y    = squircleH(t);
    float dydt = (squircleH(min(t + e, 1.0f)) - y) / e;
    float m    = rsqrt(dydt * dydt + 1.0f);
    float nx = -dydt * m, ny = -m;
    float k  = 1.0f - eta * eta * (1.0f - ny * ny);
    if (k <= 0.0f) return 0.0f;
    float a  = eta * ny + sqrt(k);
    float rx = -a * nx, ry = eta - a * ny;
    return rx * (y * bezel + thick) / ry;
}

constant float2 kDisk[8] = {   // golden-angle (Vogel) unit disk
    float2( 0.0906f,  0.2330f), float2(-0.3883f, -0.1916f), float2( 0.5367f, -0.1562f), float2(-0.3434f,  0.5653f),
    float2(-0.1459f, -0.7357f), float2( 0.6683f,  0.4908f), float2(-0.8961f,  0.0973f), float2( 0.6391f, -0.7273f)
};
static half3 blurDisk(SwiftUI::Layer layer, float2 at, float r) {
    half3 acc = layer.sample(at).rgb;
    if (r < 0.25f) return acc;
    for (int i = 0; i < 8; ++i) acc += layer.sample(at + kDisk[i] * r).rgb;
    return acc * (1.0h / 9.0h);
}

[[ stitchable ]] half4 liquidGlassIntro(float2 pos, SwiftUI::Layer layer,
    float2 logoCenter, float logoScale, float mergeK, float split,
    float bezel, float thick, float ior, float lens, float dispersion,
    float blurPt, float lightAngle, float specAmt, float glow, float pxPerPt, half4 tint)
{
    float2 p = pos - logoCenter;
    float d = controllerSDF(p, logoScale, mergeK, split);      // < 0 inside
    half4 base = layer.sample(pos);

    float shadow = exp(-max(d, 0.0f) / max(0.35f * bezel, 1.0f)) * 0.45f * lens;
    half4 outside = half4(base.rgb * half(1.0f - shadow), base.a);
    if (d > 1.0f / pxPerPt) return outside;                     // early-out

    float inside = -d;
    float t = saturate(inside / bezel);
    bool inBezel = t < 1.0f;
    float2 n = inBezel ? sdfNormal(p, logoScale, mergeK, split) : float2(0.0f);
    float shift = inBezel ? bezelShift(t, bezel, thick, 1.0f / ior) * lens : 0.0f;
    float2 off = -n * shift;                                    // convex: sample inward

    half3 col = blurDisk(layer, pos + off, blurPt * lens);
    if (shift > 0.05f && dispersion > 0.0f) {                   // rim-only fringes, blue bends most
        half rC = layer.sample(pos + off * (1.0f - dispersion)).r;
        half bC = layer.sample(pos + off * (1.0f + dispersion)).b;
        half w  = half(saturate(shift / max(0.5f * thick, 1e-3f)));
        col.r = mix(col.r, rC, w);
        col.b = mix(col.b, bC, w);
    }

    half luma = dot(col, half3(0.2126h, 0.7152h, 0.0722h));
    col = max(mix(half3(luma), col, 1.35h), half3(0.0h));      // vibrancy
    half3 tintRGB = tint.rgb / max(tint.a, 0.001h);
    col = mix(col, col * tintRGB * 1.25h + tintRGB * 0.035h, half(0.35f * lens));
    half inner = half(1.0f - smoothstep(0.0f, 0.6f * bezel, inside));
    col *= 1.0h - 0.09h * inner * half(lens);                   // inner shadow ≤ 9 %

    float2 L = float2(cos(lightAngle), sin(lightAngle));
    float ndl = dot(n, L);
    float lobe = pow(saturate(ndl), 2.0f) + 0.55f * pow(saturate(-ndl), 2.0f);
    float band = 1.0f - smoothstep(0.0f, 0.12f * bezel + 1.0f, inside);
    float spec = saturate(lobe * band * specAmt * lens);
    half3 hi = saturate(mix(half3(luma), col, 2.5h) * 1.8h + 0.35h);  // hue-preserving highlight
    col = mix(col, hi, half(spec));
    float hair = smoothstep(0.0f, 0.6f, inside) * (1.0f - smoothstep(0.6f, 1.6f, inside));
    col += half(hair * 0.12f * specAmt * lens);

    col += tintRGB * half(glow * 0.30f * (1.0f - 0.5f * t));   // illuminate from within

    float cov = saturate(0.5f - d * pxPerPt);                   // 1-px AA
    return mix(outside, half4(col, 1.0h), half(cov));
}
```

**SwiftUI wiring** (type-checked with `swiftc -typecheck -target arm64-apple-ios17.0`, iPhoneOS18.1.sdk)
```swift
struct IntroKeys { var lens, blur, spec, glow, split, mergeK, lightAngle: Float }

enum IntroKeyframes {
    static func seg(_ t: Double, _ a: Double, _ b: Double) -> Float { Float(min(max((t - a) / (b - a), 0), 1)) }
    static func easeOut(_ x: Float) -> Float { 1 - pow(1 - x, 3) }
    static func easeInOut(_ x: Float) -> Float { x * x * (3 - 2 * x) }
    static func spring(_ x: Float) -> Float { x >= 1 ? 1 : 1 - exp(-6 * x) * cos(9 * x) } // ~12 % overshoot
    static func at(_ t: Double) -> IntroKeys {
        let lens  = spring(seg(t, 0.8, 2.0)) * (1 - easeOut(seg(t, 6.3, 7.0)))
        let sweep = easeInOut(seg(t, 3.2, 4.6))
        let pulse = sin(Float.pi * seg(t, 4.6, 5.8))
        return IntroKeys(lens: lens, blur: 3.0 * lens,
                         spec: (0.7 + 0.3 * sweep * (1 - sweep) * 4) * lens,
                         glow: (pulse + 0.2 * seg(t, 5.0, 5.8)) * lens,
                         split: 1 - spring(seg(t, 1.0, 3.0)),
                         mergeK: 0.12 + 0.08 * sin(Float.pi * seg(t, 1.6, 3.0)),
                         lightAngle: -0.75 * Float.pi + 2 * Float.pi * sweep)   // top-left start, y-down
    }
}

struct LiquidGlassIntroView: View {
    @Environment(\.displayScale) private var displayScale
    @State private var start = Date.now
    var body: some View {
        TimelineView(.animation) { timeline in
            let t = timeline.date.timeIntervalSince(start)
            let k = IntroKeyframes.at(t)
            GeometryReader { geo in
                let c = CGPoint(x: geo.size.width / 2, y: geo.size.height * 0.45)
                IntroBackdrop(time: t, center: c)        // black + blue/amber glows + white streak + emissive emblem
                    .layerEffect(
                        ShaderLibrary.liquidGlassIntro(
                            .float2(c), .float(150), .float(k.mergeK), .float(k.split),
                            .float(24), .float(22), .float(1.5),           // bezel, thick (pt), ior
                            .float(k.lens), .float(0.08), .float(k.blur),
                            .float(k.lightAngle), .float(k.spec), .float(k.glow),
                            .float(Float(displayScale)),
                            .color(Color(red: 0.55, green: 0.85, blue: 1.0))),
                        maxSampleOffset: CGSize(width: 48, height: 48))
            }
        }
        .background(Color.black)
        .ignoresSafeArea()
    }
}
```
`IntroBackdrop` (also type-checked) is a `ZStack`:
- `Color.black`
- a blue `RadialGradient`: `Color(red: 0.10, green: 0.45, blue: 1.0).opacity(0.55)` to clear, end radius 260, 520 pt frame, positioned at `center` offset by (−60, −40)
- an amber `RadialGradient`: `(1.0, 0.66, 0.20).opacity(0.45)`, radius 200, offset by (+90, +50)
- an ice-white streak: `Capsule` 420×18 with a clear → `(0.91, 0.97, 1.0)` → clear `LinearGradient`, `.blur(radius: 6)`, `.rotationEffect(-18°)`, sweeping x from −320 to +320 over 1.2–4.7 s
- `Image(systemName: "gamecontroller.fill")` at 120 pt bold, electric blue `(0.18, 0.66, 1.0)`, with `.shadow(color: same, radius: 18)`

**Tuning table** (starting points; all in points at a 150 pt logo scale)

| Parameter | Start | Range | Note |
|---|---|---|---|
| `bezel` B | 24 | 16–36 | ≤ 0.8 × thinnest half-width; grow with size ("thicker" glass) |
| `thick` T | 22 | 0.6B–1.3B | larger means stronger rim warp |
| `ior` | 1.5 | 1.4–1.6 | kube 1.5; studio 1.4; archisvaze demos exaggerate to 3.0 |
| `dispersion` | 0.08 | 0–0.12 | above 0.15 starts to rainbow |
| `blurPt` | 3 | 0–6 | Clear-like; larger costs more and looks muddy on dark content |
| `specAmt` | 0.7–1.0 | — | animate during the light sweep |
| `mergeK` | 0.12 units (18 pt) | 0.08–0.2 | bump to +0.08 during contact |
| `maxSampleOffset` | 48 | ≥ 1.1(T+B)(1+δ) + blur | — |

**Possible extensions:**
- A centre "zoom" term for a thick-lens feel.
- A device-motion light: CoreMotion gravity → `lightAngle = atan2(g.y, g.x)` plus a slow intro sweep.
- An offset "chromatic shadow" by evaluating the SDF at `p − (0, 8)` for the outside branch.

### Gaps
- The shader has not been run on an iPhone. Visual tuning, the exact frame cost at 120 Hz, and `TimelineView(.animation)` cadence on ProMotion need on-device verification.
- The visual fidelity of the 9-tap frost at blur above 4 pt is unknown. It may band and need more taps or pre-softened content.
