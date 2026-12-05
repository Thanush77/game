#include <metal_stdlib>
#include <SwiftUI/SwiftUI_Metal.h>
using namespace metal;

// HALLOW "Maelstrom" intro.
//  hallowLiquid: a pool of black liquid glass seen from above. A drop of light reveals it,
//    ripples wind into a vortex of log-spiral arms draining into a glowing eye, and after
//    the drop it calms around the logo. Lit by an overhead key light, a ring softbox and a
//    blue horizon in the reflections, the eye's own light, and amber from the left.
//  hallowPost: ripple and shockwave refraction over the whole frame, the colour split at
//    the drop, the flash, a vignette and dither.

constant float3 cobalt = float3(0.18, 0.42, 1.0);
constant float3 electric = float3(0.25, 0.6, 1.0);
constant float3 ice = float3(0.82, 0.92, 1.0);
constant float3 amber = float3(1.0, 0.62, 0.26);
constant float3 navy = float3(0.02, 0.05, 0.16);

static float2 hash22(float2 p) {
    p = float2(dot(p, float2(127.1, 311.7)), dot(p, float2(269.5, 183.3)));
    return fract(sin(p) * 43758.5453) * 2.0 - 1.0;
}

static float gnoise(float2 p) {
    float2 i = floor(p), f = fract(p);
    float2 u = f * f * (3.0 - 2.0 * f);
    float a = dot(hash22(i), f);
    float b = dot(hash22(i + float2(1.0, 0.0)), f - float2(1.0, 0.0));
    float c = dot(hash22(i + float2(0.0, 1.0)), f - float2(0.0, 1.0));
    float d = dot(hash22(i + float2(1.0, 1.0)), f - float2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

/// ripples: (radius, amplitude, wavenumber, width) per ring, centred on the eye, in screen heights.
static float rippleField(float r, device const float *ripples, int count, thread float &slope) {
    float h = 0.0;
    slope = 0.0;
    for (int i = 0; i + 3 < count; i += 4) {
        float a = ripples[i + 1];
        if (a == 0.0) continue;
        float d = r - ripples[i], k = ripples[i + 2], w2 = ripples[i + 3] * ripples[i + 3];
        float env = exp(-d * d / w2);
        h += a * sin(d * k) * env;
        slope += a * env * (k * cos(d * k) - 2.0 * d / w2 * sin(d * k));
    }
    return h;
}

/// vortex = (turn, inward flow, arm height, pull); eye = (rim radius, rim glow, funnel depth, rim width)
static float surfaceHeight(float2 u, float4 vortex, float4 eye, float time,
                           device const float *ripples, int count, thread float &crest) {
    float zoom = 1.0 + 2.5 * vortex.w;                          // the inhale draws everything into the eye
    float r = length(u) * zoom;
    float spin = vortex.x * (1.0 + 0.35 * exp(-r / 0.18));      // inner water turns faster
    float c = cos(spin), s = sin(spin);
    float2 w = float2(c * u.x + s * u.y, -s * u.x + c * u.y) * zoom;
    float wob = gnoise(w * 2.3 + float2(time * 0.07, 0.0)) + 0.5 * gnoise(w * 5.1 - float2(0.0, time * 0.05));
    // Three log-spiral arms; a growing flow phase moves every crest inward and forward.
    float arm = sin(7.0 * log(max(r, 1e-3)) - 3.0 * atan2(w.y, w.x) + vortex.y + 2.2 * wob);
    float inner = smoothstep(0.02, 0.12, r);
    crest = pow(0.5 + 0.5 * arm, 24.0) * inner;
    float h = vortex.z * arm * inner * exp(-r / 1.2) + 0.03 * wob;
    h -= eye.z * exp(-r * r / 0.02);
    float slope;
    return h + rippleField(length(u), ripples, count, slope);
}

/// frame = (eye x, eye y, screen height, time); light = (key angle, key level, amber, filaments)
/// look = (reveal radius, -, -, -)
[[ stitchable ]] half4 hallowLiquid(float2 p, half4 color, float4 frame, float4 vortex, float4 eye, float4 light, float4 look,
                                    device const float *ripples, int count) {
    float H = frame.z;
    float2 u = (p - frame.xy) / H;
    float r = length(u);
    float e = 1.0 / H;
    float crest, unused;
    float h0 = surfaceHeight(u, vortex, eye, frame.w, ripples, count, crest);
    float hx = surfaceHeight(u + float2(e, 0.0), vortex, eye, frame.w, ripples, count, unused);
    float hy = surfaceHeight(u + float2(0.0, e), vortex, eye, frame.w, ripples, count, unused);
    float3 N = normalize(float3(-(hx - h0) / e, -(hy - h0) / e, 1.0));

    // Overhead key light: a tight glint and a soft sheen.
    float3 L = normalize(float3(0.55 * cos(light.x), 0.55 * sin(light.x), 1.0));
    float ndh = saturate(dot(N, normalize(L + float3(0.0, 0.0, 1.0))));
    float3 col = ice * (pow(ndh, 220.0) * 2.4 + pow(ndh, 24.0) * 0.05) * light.y;

    // Reflections: a dark ceiling, a ring softbox, a blue horizon, amber from the left.
    float3 R = float3(2.0 * N.z * N.xy, 2.0 * N.z * N.z - 1.0);
    float fres = 0.04 + 0.96 * pow(1.0 - N.z, 5.0);
    float ring = smoothstep(0.86, 0.885, R.z) * (1.0 - smoothstep(0.91, 0.935, R.z));
    float horizon = 1.0 - smoothstep(0.35, 0.85, R.z);
    float2 dir = normalize(R.xy + float2(1e-5, 0.0));
    float3 env = mix(ice, electric, 0.25) * ring * 0.9 * light.y
               + cobalt * horizon * (0.45 + 0.55 * saturate(dir.y + 0.3))
               + amber * horizon * pow(saturate(-dir.x), 1.5) * light.z * 1.8
               + amber * ring * saturate(-dir.x) * light.z * 0.8;
    col += env * (0.35 + fres);
    col += navy * 0.25;

    // The eye's light from below: a rim that lights the wave flanks facing it.
    float d = r - eye.x;
    float rim = exp(-d * d / (eye.w * eye.w));
    float3 toEye = normalize(float3(-u, 0.25));
    float facing = pow(saturate(dot(N, normalize(toEye + float3(0.0, 0.0, 1.0)))), 30.0);
    float near = exp(-max(d, 0.0) / 0.35);
    float throat = mix(1.0, smoothstep(0.3 * eye.x, eye.x, r), saturate(eye.z * 20.0));
    col *= throat;
    col += electric * eye.y * (facing * near * 0.8 + rim * 0.9 * throat);
    col += ice * eye.y * pow(rim, 6.0) * 0.9 * (0.2 + 0.8 * saturate(eye.z * 20.0));

    // Light threads riding the arm crests.
    col += mix(electric, ice, crest) * crest * light.w * (0.5 + 0.5 * near);

    // Revealed from the centre by the first ripple; swallowed back into the eye on the inhale.
    col *= 1.0 - smoothstep(look.x - 0.3, look.x + 0.02, r);
    return half4(half3(col), 1.0h);
}

/// frame = (eye x, eye y, screen height, time); shock = (radius in screen heights, amplitude in points, -, -)
/// post = (flash, colour split, vignette, ripple refraction in points)
[[ stitchable ]] half4 hallowPost(float2 p, SwiftUI::Layer layer, float4 frame, device const float *ripples, int count,
                                  float4 shock, float4 post) {
    float H = frame.z;
    float2 u = (p - frame.xy) / H;
    float r = length(u);
    float2 dir = r > 1e-4 ? u / r : float2(0.0);
    float slope;
    rippleField(r, ripples, count, slope);
    float2 off = dir * slope * post.w;
    float x = (r - shock.x) * H / 34.0;
    off += dir * exp(-x * x) * sin(x * 3.0) * shock.y;
    float edge = exp(-x * x) * shock.y / 30.0;

    float3 col = float3(layer.sample(p + off).rgb);
    if (post.y > 0.0) {
        float split = saturate(post.y * 400.0);
        col.r = mix(col.r, float(layer.sample(p + off + u * H * post.y).r), split);
        col.b = mix(col.b, float(layer.sample(p + off - u * H * post.y).b), split);
    }
    col += float3(0.55, 0.75, 1.0) * edge * 0.25;
    col += mix(cobalt, ice, 0.8) * post.x * 1.4 + float3(1.0) * post.x * post.x;
    col *= 1.0 - post.z * smoothstep(0.55, 1.25, r);
    float noise = fract(sin(dot(p + frame.w, float2(12.9898, 78.233))) * 43758.5453) - 0.5;
    col += noise / 255.0;
    return half4(half3(col), 1.0h);
}
