// HALLOW / JSNOW: surface light (JSNOW v2), contact shadows, game controllers, saves and MetalFX upscaling.

import Foundation
import CryptoKit
import Metal
import MetalKit
import MetalFX
import GameController
import simd

// MARK: - Surface light: the level's own triangles and textures, lit by light atlases baked onto their surfaces

/// A game baked by surface_bake.py carries no stored views. Each tile of the level brings its triangles (position, normal,
/// texture uv, light-atlas uv), a light atlas (rgb: indirect light, a: how much sun reaches the texel) and light probes for
/// the live people, animals and carts. Materials are the game's own textures. The tiles and materials are regions of the
/// streamed level: they come from Telegram into the 1 GB cache like stored-view regions, nearest first and ahead of the camera.
struct SurfaceUniforms {
    var vp: simd_float4x4
    var eyeTime: SIMD4<Float>        // eye xyz, seconds
    var sun: SIMD4<Float>            // direction the sunlight travels, w: exposure
    var sunIrr: SIMD4<Float>         // sun irradiance x time-of-day multiplier, w: wind
    var skyMul: SIMD4<Float>         // multiplier on the stored indirect light, w: glow at night
    var fog: SIMD4<Float>            // fog colour as shown, w: density per inch
    var weather: SIMD4<Float>        // wet, lightning, 1 when the atlas's sun channel is a distance to the shadow edge, 0
    var skyColour: SIMD4<Float>      // sky radiance (linear): what wet ground and water reflect
    var tintMul: SIMD4<Float>
    var tintAdd: SIMD4<Float>
    var skyMap: SIMD4<Float> = .zero  // the backdrop's sun column (0-1), the sun's azimuth (rad), 1 when a backdrop is bound (SALTLINE)
    var alive: SIMD4<Float> = .zero   // Alive.uniform: wind 0/1, a cloud shadow's darkness, how far the clouds have moved (m)
    var cubeAt: SIMD4<Float> = .zero  // where the surroundings picture was taken from (inches); w: 1 when the road's mirror rays are traced
}
struct SurfaceMaterialUniforms { var kind: Int32; var masked: Int32; var glow: Int32; var sunRed: Int32 = 0; var tint: Int32 = 0; var card: Int32 = 0, pad1: Int32 = 0, pad2: Int32 = 0 }   // sunRed: split light, the sun term is .r of its own texture

let surfaceShaderSource = """
#include <metal_stdlib>
using namespace metal;
struct SU { float4x4 vp; float4 eyeTime; float4 sun; float4 sunIrr; float4 skyMul; float4 fog; float4 weather; float4 skyColour; float4 tintMul; float4 tintAdd; float4 skyMap; float4 alive; float4 cubeAt; };
struct SM { int kind; int masked; int glow; int sunRed; int tint; int card; int pad1; int pad2; };   // card: a plant drawn on flat cards; glow 2: a road sign's reflective face   // tint 1: palm leaves (their colour was a Blender node graph, so they arrived white)
// Two pipelines from one shader: without the cut-out test, solid surfaces keep the GPU's hidden-surface removal (an Apple GPU then
// shades each pixel once); cut-out leaves (masked) are drawn after all of them with the test.
constant bool MASKED_PASS [[function_constant(0)]];
constant bool A2C [[function_constant(1)]];          // multisampled: leaf edges by coverage (smooth), not a hard cut
constant bool RT_ON [[function_constant(2)]];        // the wet road's mirror rays are traced against the level's own triangles (launch flag -rt)
struct SIn { float3 pos [[attribute(0)]]; float3 nrm [[attribute(1)]]; float2 uv [[attribute(2)]]; float2 luv [[attribute(3)]]; };
struct SV { float4 position [[position]]; float3 world; float3 nrm; float2 uv; float2 luv; };
vertex SV s_vert(SIn in [[stage_in]], constant SU &u [[buffer(1)]], constant SM &m [[buffer(2)]]) {
    SV o; float3 w = in.pos;
    if (m.kind == 1 && u.alive.x > 0.5) {        // one wind with gusts that travel (Alive.gust has the same lines): a plant on a card stands on its root and bends; leaves flutter and bob
        float2 p = w.xy / 39.37; float t = u.eyeTime.w, a = dot(p, float2(0.8, 0.6));
        float g = clamp(0.5 + 0.28 * sin(0.42 * t - 0.045 * a) + 0.22 * sin(0.97 * t - 0.021 * a + 1.7), 0.0, 1.0);
        float ph = t * (2.2 + 1.2 * g) + dot(w.xy, float2(0.011, 0.013));
        if (m.card != 0) { float top = 1.0 - clamp(in.uv.y, 0.0, 1.0); float b = (0.8 + 3.6 * g * g) * (0.65 + 0.35 * sin(ph)); w.xy += (float2(0.8, 0.6) * b + float2(-0.6, 0.8) * (0.5 * g * sin(ph * 2.3 + 1.0))) * (top * top); }
        else { float f = 0.35 + 1.5 * g; float q = ph + w.z * 0.021; w += float3(float2(sin(q) + 0.5 * sin(q * 2.7 + 1.3), 0.6 * cos(q * 1.7)) * f, sin(q * 1.3 + 0.7) * f * 0.8); }
    } else if (m.kind == 1) {        // foliage sways in the wind
        float ph = u.eyeTime.w * 2.3 + dot(w.xy, float2(0.011, 0.013));
        w.xy += float2(sin(ph) + 0.5 * sin(ph * 2.7 + 1.3), 0.6 * cos(ph * 1.7)) * (u.sunIrr.w * 1.2);
    }
    o.world = w; o.position = u.vp * float4(w, 1.0); o.nrm = in.nrm; o.uv = in.uv; o.luv = in.luv; return o;
}
static half3 tone(half3 x) {           // the bake's own curve (ow_bake.py tone): ACES fit, then sRGB (half precision: twice the rate on Apple GPUs)
    x = min(x, half3(48.0h));         // (half precision overflows in the curve above about 160: the sun's glint on water lost its red and showed cyan)
    x = clamp((x * (2.51h * x + 0.03h)) / (x * (2.43h * x + 0.59h) + 0.14h), 0.0h, 1.0h);
    return select(1.055h * pow(max(x, half3(0.0031308h)), half3(1.0h / 2.4h)) - 0.055h, 12.92h * x, x <= half3(0.0031308h));
}
static float s_hash(float2 p) { return fract(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
static float s_noise(float2 p) {
    float2 i = floor(p), f = fract(p); float2 w = f * f * (3.0 - 2.0 * f);
    return mix(mix(s_hash(i), s_hash(i + float2(1, 0)), w.x), mix(s_hash(i + float2(0, 1)), s_hash(i + float2(1, 1)), w.x), w.y);
}
fragment half4 s_frag(SV in [[stage_in]], constant SU &u [[buffer(1)]], constant SM &m [[buffer(2)]],
                      texture2d<half> albedo [[texture(0)]], texture2d<half> light [[texture(1)]], texture2d<half> sunTex [[texture(2)]], texture2d<half> skyTex [[texture(3)]], texturecube<half> surround [[texture(4)]], texture2d_array<half> detailTex [[texture(5)]], sampler tex [[sampler(0)]], sampler lin [[sampler(1)]],
                      raytracing::instance_acceleration_structure accel [[buffer(5), function_constant(RT_ON)]]) {
    float3 wdx = dfdx(in.world), wdy = dfdy(in.world); float2 udx = dfdx(in.uv), udy = dfdy(in.uv);    // (taken before the cut-out test)
    half4 a = albedo.sample(tex, in.uv);
    if (MASKED_PASS && a.a < (A2C ? 0.06h : 0.5h)) discard_fragment();
    // m.tint carries more than the tint (SurfaceWorld.init packs it): bits 0-3 the tint itself (1: palm leaves); bit 4: rock (two
    // layings of the detail layer are mixed where a face turns); bits 8-11: which layer of the scanned detail this kind of
    // surface takes, plus one (0: none); bits 12-23: one repeat of that layer, centimetres; bits 24-30: its mean roughness, hundredths
    int tintv = m.tint & 15; int dl = (m.tint >> 8) & 15;
    if (tintv != 0) {                      // the palm's own colours, as its Blender material made them (green leaflets, grey-brown bark)
        float nz = s_noise(in.world.xy / 39.37 * 1.7 + in.world.z / 39.37 * 0.9);
        a.rgb = tintv == 1 ? half3(mix(float3(0.09, 0.15, 0.03), float3(0.24, 0.27, 0.07), nz)) : half3(mix(float3(0.2, 0.17, 0.12), float3(0.34, 0.3, 0.22), nz)) * a.rgb;
    }
    half outA = 1.0h;
    if (A2C && MASKED_PASS) { half wa = max(half(fwidth(float(a.a))), 0.0001h); outA = saturate((a.a - 0.5h) / wa + 0.5h); }
    // a leaf's see-through texels carry no real colour (often white): where a filtered texel is half see-through, it is mostly
    // that, so the cut edge is darkened instead of fringed white (palm fronds against the sunset)
    if (MASKED_PASS && !A2C) a.rgb *= half(saturate((float(a.a) - 0.45) * 2.5));
    float3 v = u.eyeTime.xyz - in.world; float dist = length(v); half3 vd = half3(v / max(dist, 0.001));
    half3 n = half3(normalize(in.nrm)); if (dot(n, vd) < 0.0h) n = -n;
    half3 n0 = n; half puddle = 0.0h; half foam = 0.0h; half shoulder = 0.0h; int fm = int(u.tintAdd.w + 0.5);
    half dampD = 1.0h;                      // daylight: how damp this spot of the road still is (1 everywhere on a road wet from rain)
    // A plant drawn on a flat card is lit as the rounded thing it stands for (SALTLINE): its normal swings round from one edge
    // of the card to the other and leans up toward the top, so each crown has a sunlit side and a side in its own shade.
    half crown = 0.0h;
    if (m.card != 0) {
        float det = udx.x * udy.y - udx.y * udy.x; float sg = det < 0.0 ? -1.0 : 1.0;
        float3 T = (wdx * udy.y - wdy * udx.y) * sg; float3 B = (wdy * udx.x - wdx * udy.x) * sg; float tl = length(T);
        if (tl > 1e-7) {
            float su = in.uv.x * 2.0 - 1.0; float up = B.z >= 0.0 ? in.uv.y : 1.0 - in.uv.y;
            float3 nf = float3(n) * sqrt(max(1.0 - 0.85 * su * su, 0.05)) + (T / tl) * (0.92 * su) + float3(0.0, 0.0, clamp(up * 1.1 - 0.25, -0.2, 0.9));
            n = half3(normalize(nf)); crown = 1.0h;
        }
    }
    // the grain of asphalt and soil close to the eye (the baked colour is one texel every few centimetres): fades out where a
    // pixel covers more than the grain, a few metres from the camera
    half grain = 0.5h; half fine = 0.0h;
    if (m.kind == 3 || m.kind == 4) {
        float2 gp = in.world.xy / 39.37; float pix = max(length(wdx.xy), length(wdy.xy)) / 39.37;
        fine = half(saturate(1.0 - pix / 0.035));
        if (fine > 0.0h) {
            grain = half(s_noise(gp * 90.0) * 0.6 + s_noise(gp * 31.0 + 7.7) * 0.4);
            a.rgb *= 1.0h + fine * (grain - 0.5h) * (m.kind == 3 ? 0.5h : 0.7h) * (dl > 0 ? 0.45h : 1.0h);    // (with a scanned detail layer, most of the grain is its work)
        }
    }
    if (m.kind >= 3 && (fm & 2) == 0) {                     // (uniform per draw, so the derivatives below stay defined)
        // ground and road relief from their own pictures (SALTLINE): the light stones and dark cracks of the baked colour are
        // read as height, and the surface-gradient bump (Mikkelsen 2010) tilts the normal by it; no extra texture, a few
        // instructions, fading out by 60 m where a pixel covers more than a stone
        // (half as strong where a scanned detail layer gives the stones their real shape: the picture keeps the cracks and patches)
        float h = float(dot(a.rgb, half3(0.3h, 0.59h, 0.11h))) * (m.kind == 3 ? 0.9 : 2.2) * saturate(1.0 - dist / 2400.0) * (dl > 0 ? 0.5 : 1.0);
        float3 dpx = dfdx(in.world), dpy = dfdy(in.world); float3 nn = float3(n);
        float3 r1 = cross(dpy, nn), r2 = cross(nn, dpx); float det = dot(dpx, r1);
        float3 g = sign(det) * (dfdx(h) * r1 + dfdy(h) * r2);
        n = half3(normalize(abs(det) * nn - g));
    }
    // The small shape and shine of this kind of surface, from its scan (Experiments/SaltlineBake/detail_pack.py: one tiling layer
    // a kind; r g: the normal's tilt toward +u and +v, b: roughness, a: how open the point is to the sky, b and a relative to
    // their mean so the layer never changes a surface's average look). The layer is laid along the two world directions the
    // face looks along least (ground and road: x and y; a wall, a trunk, a rail: one level direction and straight down), read
    // once near the eye (twice on rock, where a face turns from one laying to the next, so no seam shows), and fades out where
    // a pixel covers more than its stones or the surface is far off: there this costs nothing.
    // nd is the normal the sun's own light meets. On a wet road n, which the mirror below uses, keeps a third of the tilt: the
    // film of water lies smoother than the stones under it.
    half3 nd = n; half dfade = 0.0h; half drel = 1.0h; half dopen = 1.0h;
    if (dl > 0 && (fm & 2) == 0) {
        float pixm = max(length(wdx), length(wdy)) / 39.37;                 // metres a pixel covers, the longer way
        dfade = half(saturate(2.0 - pixm / 0.06) * saturate(1.75 - dist / 1600.0));
        if (dfade > 0.0h) {
            float rep = max(float((m.tint >> 12) & 4095), 1.0) * 0.3937;      // one repeat of the layer, inches
            uint layer = uint(dl - 1); float3 an = abs(float3(n0));
            int ax1 = (m.kind == 3 || m.kind == 4 || (an.z >= an.x && an.z >= an.y)) ? 2 : (an.x >= an.y ? 0 : 1);
            float3 Tu = ax1 == 0 ? float3(0.0, 1.0, 0.0) : float3(1.0, 0.0, 0.0);
            float3 Tv = ax1 == 2 ? float3(0.0, 1.0, 0.0) : float3(0.0, 0.0, -1.0);
            half4 dt = detailTex.sample(tex, float2(dot(in.world, Tu), dot(in.world, Tv)) / rep, layer,
                                        gradient2d(float2(dot(wdx, Tu), dot(wdx, Tv)) / rep, float2(dot(wdy, Tu), dot(wdy, Tv)) / rep));
            float3 tilt = Tu * (float(dt.r) * 2.0 - 1.0) + Tv * (float(dt.g) * 2.0 - 1.0);
            if ((m.tint & 16) != 0) {
                float first = max(an.x, max(an.y, an.z));
                int ax2 = ax1 == 2 ? (an.x >= an.y ? 0 : 1) : (ax1 == 0 ? (an.y >= an.z ? 1 : 2) : (an.x >= an.z ? 0 : 2));
                float second = ax2 == 0 ? an.x : (ax2 == 1 ? an.y : an.z);
                float w2 = saturate((second / max(first, 0.001) - 0.6) / 0.4) * 0.5;
                if (w2 > 0.02) {
                    float3 Su = ax2 == 0 ? float3(0.0, 1.0, 0.0) : float3(1.0, 0.0, 0.0);
                    float3 Sv = ax2 == 2 ? float3(0.0, 1.0, 0.0) : float3(0.0, 0.0, -1.0);
                    half4 dt2 = detailTex.sample(tex, float2(dot(in.world, Su), dot(in.world, Sv)) / rep, layer,
                                                 gradient2d(float2(dot(wdx, Su), dot(wdx, Sv)) / rep, float2(dot(wdy, Su), dot(wdy, Sv)) / rep));
                    tilt = mix(tilt, Su * (float(dt2.r) * 2.0 - 1.0) + Sv * (float(dt2.g) * 2.0 - 1.0), w2); dt = mix(dt, dt2, half(w2));
                }
            }
            float3 nflat = float3(n0); tilt -= nflat * dot(tilt, nflat);     // along the surface (the laying is only nearly so)
            float lean = float(dfade) * (m.kind == 5 ? 1.0 : 0.85);
            nd = half3(normalize(float3(n) + tilt * lean));
            n = m.kind == 3 ? half3(normalize(float3(n) + tilt * (lean * 0.3))) : nd;
            drel = mix(1.0h, dt.b * 2.0h, dfade); dopen = mix(1.0h, clamp(dt.a * 2.0h, 0.45h, 1.3h), dfade);
        }
    }
    if (m.kind == 3 && (fm & 2) == 0) {    // standing water in the road's dips: flat and black, a sharp mirror
        // Water stands where a road holds it: in the ruts the wheels have pressed (1.0 and 2.6 m from the middle, both lanes) and
        // along the edges, in long strips; elsewhere only in the odd dip. (The road's own picture is laid across it: u is the way across.)
        float2 pp = in.world.xy / 39.37;
        float ax = abs(in.uv.x - 0.5) * 10.6, d1 = (ax - 1.0) / 0.4, d2 = (ax - 2.6) / 0.4;
        float rut = max(exp(-d1 * d1), exp(-d2 * d2));
        float nz = s_noise(pp * 0.2) * 0.6 + s_noise(pp * 1.3 + 13.1) * 0.4 + rut * 0.13 + smoothstep(3.2, 3.9, ax) * 0.1;
        // In daylight the road is drying: most of it dry and matt, water left only in the low places, each ringed by a damp margin.
        bool drying = u.skyMap.z > 2.5;
        // (first daylight frames from the iPhone, 23 December 07:15: with the damp margin starting at 0.57 nearly the whole road was
        //  a mirror and lay under white sheets of sky. A dry road: water only in the deepest dips, a narrow damp rim round each.)
        puddle = half(smoothstep(drying ? 0.9 : 0.6, drying ? 0.94 : 0.68, nz)); n = normalize(mix(n, n0, puddle));
        if (drying) dampD = half(smoothstep(0.84, 0.93, nz));
        shoulder = half(smoothstep(3.9, 4.1, ax));
    }
    if (m.kind == 2 && u.skyMap.z > 0.5) {
        // the sea (SALTLINE): long swells and short chop (sums of travelling waves, deep-water speeds), calmer to the eye far off
        float2 p = in.world.xy / 39.37; float tt = u.eyeTime.w; float2 g = float2(0.0);
        const float4 WV[6] = { float4(0.82, 0.57, 0.11, 0.030), float4(0.55, 0.83, 0.19, 0.016), float4(0.97, -0.24, 0.37, 0.007),
                               float4(-0.3, 0.95, 0.71, 0.0035), float4(0.7, -0.71, 1.37, 0.0018), float4(-0.86, -0.5, 2.6, 0.0009) };
        float hw = 0.0;
        for (int i = 0; i < 6; i++) { float k = WV[i].z; float ph = k * dot(WV[i].xy, p) - sqrt(9.81 * k) * tt + float(i) * 1.7; g += WV[i].xy * (WV[i].w * k * cos(ph)); hw += WV[i].w * sin(ph); }
        // white water: crests that break (the tallest summed swells, torn by noise into streaks), thinning out with distance
        float fz = s_noise(p * 0.9 + float2(tt * 0.3, 0.0)) * 0.6 + s_noise(p * 3.7 - float2(0.0, tt * 0.5)) * 0.4;
        foam = half(smoothstep(0.028, 0.05, hw + (fz - 0.5) * 0.03) * saturate(1.0 - dist / (900.0 * 39.37)));
        g *= 3.0 * saturate(1.0 - dist / (1400.0 * 39.37)) + 0.25;
        n = half3(normalize(float3(-g.x, -g.y, 1.0)));
    }
    if (dfade > 0.0h) nd = normalize(mix(nd, n0, puddle)); else nd = n;      // (standing water covers the stones; without a detail layer there is one normal, as before)
    half3 ind = light.sample(lin, in.luv).rgb;                         // indirect light: sky and every bounce
    if (m.kind == 1) ind = max(ind * 1.35h, half3(u.skyColour.rgb) * 0.2h);    // a leaf in deep shade still sees a patch of sky (and the evening sky is most of the light there is)
    if (u.skyMap.z > 2.5) {
        // Daylight shade as a camera records it: under trees and overhangs the baked light falls to a fifth of the open sky's and
        // less, and the picture went black there while the road beside it was exposed for the sun. Light below the open sky's own
        // is drawn up toward it (a fifth becomes two fifths), so shade keeps its shape and its colours; open ground is unchanged.
        half3 e0 = half3(u.skyColour.rgb) * 3.14159h;
        // (Leaves more: measured on the phone on 23 December against the path-traced frame of the same bend, the road was equal, 138
        //  against 140 of 255, and the jungle half as bright, 29 against 58: light bounces from leaf to leaf far more than the baked light holds.)
        ind = select(ind, e0 * pow(max(ind, half3(0.0001h)) / e0, half3(m.kind == 1 ? 0.42h : 0.6h)), ind < e0);
    }
    ind *= dopen;                                                      // the scanned detail: hollows between stones and in bark see less of the sky (1 without a layer)
    if (u.weather.w > 0.5) return half4(a.rgb * ind, 1.0h);            // -gpu-probe "plainShade": two texture reads, no lighting maths
    half4 S = sunTex.sample(lin, in.luv); half sunA = m.sunRed != 0 ? S.r : S.a;   // split light: own 8-bit texture; else the atlas's alpha
    if (u.weather.z > 0.5) {               // distance to the shadow edge (0.5 on it): a straight, sharp edge at any texel size, eased over one pixel
        half code = sunA; half w = half(max(fwidth(float(code)), m.kind == 5 ? 0.24 : ((m.kind == 3 || m.kind == 4) && u.skyMap.z > 2.5 ? 0.16 : 0.06)));     // (mid-day road and ground: the shade of palm crowns as soft dapples, not hard blots the size of the light's texels)
        sunA = smoothstep(0.5h - w, 0.5h + w, code);
    }
    if (u.alive.y > 0.0) {                 // clouds' shadows slide over land and sea (Alive.sunPast has the same lines)
        float2 cq = in.world.xy / 39.37 - u.alive.zw; float cv = sin(cq.x * 0.0131 + 1.3 * sin(cq.y * 0.0093)) + sin(cq.y * 0.0117 + 1.1 * sin(cq.x * 0.0071 + 2.0));
        sunA *= half(1.0 - u.alive.y * smoothstep(0.6, 1.3, cv));
    }
    half cosl = max(dot(nd, half3(-u.sun.xyz)), 0.0h) * mix(1.0h, min(dopen, 1.0h), 0.5h);    // (nd: the scanned detail's normal; its hollows are half in their own shade)
    if (m.kind == 1) cosl = crown > 0.5h ? saturate((dot(n, half3(-u.sun.xyz)) + 0.3h) / 1.3h)        // a crown: its sunward side lit, the light wrapping a little way round
                                         : 0.3h + 0.7h * abs(dot(n, half3(-u.sun.xyz)));              // a leaf is lit from either side (thin, it passes and scatters the light)
    half open = saturate(sunA * 1.4h + 0.15h);                          // rain only wets what the sky can reach
    half wet = (u.skyMap.w > 0.5 ? 0.0h : half(u.weather.x)) * smoothstep(0.55h, 0.9h, n.z) * open;   // skyMap.w: only roads get wet (SALTLINE)
    half roadWet = m.kind == 3 ? half(u.weather.x) * dampD : 0.0h;            // rain wets the road in shade as in sun     // a wet road: darker, and a mirror for the sky (SALTLINE)
    if (m.kind == 5 && u.skyMap.z > 2.5) a.rgb = min(a.rgb * 2.2h, half3(1.0h));      // mid-day: the rail's picture was painted for the evening (dark zinc under a bright mirror); weathered zinc in daylight is a pale grey, as in the rendered frames
    if (m.kind == 1 && u.skyMap.z < 2.5) { half la = dot(a.rgb, half3(0.3h, 0.59h, 0.11h)); a.rgb = max(mix(half3(la), a.rgb, 1.15h), half3(0.0h)) * 0.85h; }   // leaves: their own green, not silver (evening; at mid-day their picture's own colour)
    half3 alb = a.rgb * (1.0h - 0.45h * wet) * (1.0h - 0.48h * roadWet) * (1.0h - 0.5h * puddle * roadWet);
    if (shoulder > 0.0h && u.skyMap.z < 2.5) { half sl = dot(alb, half3(0.3h, 0.59h, 0.11h)); alb = mix(alb, mix(half3(sl), alb, 0.6h) * 0.5h, shoulder); }     // wet gravel: dark and grey, not a pale strip
    bool noonLeaf = m.kind == 1 && u.skyMap.z > 2.5;
    if (noonLeaf) { half la = dot(alb, half3(0.3h, 0.59h, 0.11h)); alb = max(mix(half3(la), alb, 1.3h), half3(0.0h)); }      // (the pictures' green came out at 0.40 saturation against 0.69 in the path-traced frame)
    half3 c = alb * 0.31831h * (ind * half3(u.skyMul.rgb) + half3(u.sunIrr.rgb) * cosl * sunA * (m.kind == 1 ? 0.6h : 1.0h));
    if (noonLeaf) c += alb * half3(1.05h, 1.25h, 0.3h) * 0.31831h * (ind * half3(u.skyMul.rgb) * 0.45h + half3(u.sunIrr.rgb) * sunA * 0.22h);      // light that came through the leaf from its other side: yellower and greener than what it throws back
    if (m.glow == 1) c += a.rgb * half(u.skyMul.w) * 0.9h;            // windows and lamps at night
    if (m.glow == 2) c += a.rgb * 0.5h;                               // a road sign's reflective sheeting: bright toward the driver in any light
    if (m.kind == 1 && u.skyMap.z > 0.5) {
        // leaves against the low sun glow through (thin leaves pass a warm part of the light), and no two plants are quite the same colour
        half back = half(pow(saturate(dot(-float3(vd), -float3(u.sun.xyz))), 5.0));
        // looking toward the sun we see the shaded side of the leaves (a card's light is baked for its lit side): dark silhouettes
        half toward = half(pow(saturate(dot(-float3(vd), -float3(u.sun.xyz)) * 1.15), 2.0));
        c *= 1.0h - 0.25h * toward;
        c += alb * alb * half3(u.sunIrr.rgb) * sunA * back * 0.22h;
        // wet leaves after the rain: each mirrors a little of what faces it (the bright evening sky, or the dark hill), most where
        // its face lies along the line of sight; the light parts of its own picture are the faces turned outward
        // (a plant drawn on a card has no leaf faces to mirror anything: a faint shine on the light parts of its picture and no more.
        //  Lit by its made-up round normal, a whole card turned pale and read as a paper cut-out.)
        half nv = abs(dot(n, vd)); half fl = crown > 0.5h ? 0.03h : 0.04h + 0.3h * pow(1.0h - nv, 4.0h);
        half3 rl = reflect(-vd, n); half toGlow = saturate(dot(normalize(half3(rl.x, rl.y, 0.25h)), normalize(half3(half(-u.sun.x), half(-u.sun.y), 0.0h))) * 0.5h + 0.5h);
        half3 mir = half3(u.skyColour.rgb) * (0.35h + 2.4h * toGlow * toGlow) * mix(half3(0.8h, 0.9h, 1.15h), half3(1.5h, 1.0h, 0.62h), toGlow);
        // mid-day: a leaf's waxy face mirrors the bright sky it is turned to, about as bright as the light that reaches it. That grey
        // sheen over the green is what a real leaf looks like at noon; without it every plant is one flat saturated green.
        if (u.skyMap.z > 2.5) { mir = ind * half3(u.skyMul.rgb) * (0.31831h * 1.6h); fl = crown > 0.5h ? 0.04h : 0.05h + 0.3h * pow(1.0h - nv, 4.0h); }
        half faceOut = saturate(dot(a.rgb, half3(0.3h, 0.59h, 0.11h)) * 5.0h);
        c += mir * fl * (crown > 0.5h ? faceOut * faceOut : 0.35h + 0.65h * faceOut) * 0.9h;
        half3 hvl = normalize(vd - half3(u.sun.xyz)); c += half3(u.sunIrr.rgb) * sunA * pow(saturate(abs(dot(n, hvl))), 24.0h) * faceOut * (u.skyMap.z > 2.5 ? 0.05h : 0.12h);     // and points of the sun where it reaches them
        float2 cell = floor(in.world.xy / (39.37 * 3.0)); half vary = half(s_hash(cell) - 0.5);
        c *= half3(1.0h + 0.16h * vary, 1.0h + 0.06h * vary, 1.0h - 0.1h * vary);
    }
    if (m.kind >= 3) {                                                   // the low sun glinting on stones, asphalt and damp mud
        half3 hv = normalize(vd - half3(u.sun.xyz)); half nh = saturate(dot(n, hv));
        half shine = m.kind == 3 ? 0.07h + 0.5h * roadWet : 0.035h;
        // (with a scanned detail layer each stone glints by its own tilt and smoothness: gloss is 1 at the layer's mean roughness,
        //  more on its smoother points, less on its rougher; without a layer nd is n and gloss 1, as before)
        half gloss = clamp(2.0h - drel, 0.5h, 1.6h); half nhd = saturate(dot(nd, hv));
        c += half3(u.sunIrr.rgb) * sunA * cosl * shine * gloss * gloss * pow(nhd, (m.kind == 3 ? 90.0h : 40.0h) * gloss) * 6.0h;
        if (m.kind == 3) c += half3(u.sunIrr.rgb) * sunA * roadWet * (pow(nh, 600.0h) * (4.0h + 30.0h * puddle) + pow(nh, 40.0h) * 0.25h);   // the sun's streak on the wet road
    }
    if (m.kind == 0 && dfade > 0.0h) {      // rock and bark, damp after the rain: the low sun on their smoother faces, and the sky's light along their edges
        half3 hv = normalize(vd - half3(u.sun.xyz)); half gloss = clamp(2.0h - drel, 0.5h, 1.6h);
        c += half3(u.sunIrr.rgb) * sunA * cosl * pow(saturate(dot(nd, hv)), 28.0h * gloss) * (0.05h * gloss * gloss * dfade);
        c += ind * half3(u.skyMul.rgb) * (pow(1.0h - saturate(dot(nd, vd)), 4.0h) * 0.06h * gloss * dfade);
    }
    half dayRail = u.skyMap.z > 2.5 ? 1.0h : 0.0h;                       // mid-day: the rail is weathered zinc (the level's daylight picture of it): mostly matt, a dull mirror
    if (m.kind == 5) c *= mix(0.28h, 0.7h, dayRail);                     // steel: little diffuse light, mostly reflection (below)
    half mirror = m.kind == 2 || m.kind == 5 ? 1.0h : max(wet, roadWet);    // water, steel and wet ground reflect the sky
    if (mirror > 0.0h) {
        half fres = 0.04h + 0.96h * pow(1.0h - saturate(dot(n, vd)), 5.0h);
        // wet asphalt: a soft sheen broken up by its stones where the film is thin, a sharp mirror where water stands
        // (rough wet stone throws light back over a wider angle than a smooth film: a floor under the film's own reflectance)
        // (with a scanned detail layer the sheen is broken up by the stones themselves, as far as the layer reaches: its smoother
        //  points and the hollows where the water gathers mirror more, the rough tops that stand out of the film less)
        half grainD = grain; half fineD = fine;
        if (dfade > 0.0h) { grainD = mix(grain, saturate(0.5h + (1.0h - drel) * 0.9h + (1.0h - dopen) * 0.35h), dfade); fineD = max(fine, dfade); }
        if (m.kind == 3) fres = mix((fres * 0.8h + 0.07h) * (0.5h + 0.6h * mix(1.0h, grainD * 1.7h, fineD)), min(fres * 1.3h + 0.02h, 1.0h), puddle);
        if (m.kind == 5) fres = 0.35h + 0.65h * pow(1.0h - saturate(dot(n, vd)), 5.0h);           // zinc: a metal's reflectance
        if (m.kind == 5) fres *= clamp(1.5h - 0.5h * drel, 0.6h, 1.4h);                           // each zinc crystal a little brighter or duller than the next (1 without a layer)
        half3 env = half3(u.skyColour.rgb);
        bool around = m.kind == 3 && u.skyColour.w > 0.5;
        if (u.skyMap.z > 0.5 && !around) {                              // the backdrop itself, seen in the mirror direction
            float3 r = reflect(-float3(vd), float3(n)); r.z = abs(r.z);
            float az = atan2(r.y, r.x); float el = asin(clamp(r.z, -1.0, 1.0));
            float2 suv = float2(fract(u.skyMap.x - (az - u.skyMap.y) / 6.2831853), clamp(u.skyMap.z > 1.5 ? (1.3089969 - el) / 1.5707963 : 0.5 - el / 3.14159265, 0.001, 0.999));
            half3 sk = skyTex.sample(tex, suv, level(m.kind == 2 ? 1.5 : (m.kind == 5 ? 3.5 : 3.0 - 2.7 * float(puddle)))).rgb; if (u.skyMap.z > 2.5 && u.skyMap.z < 3.5) sk = 1.0h - pow(1.0h - saturate(sk), half3(2.2h)); env = pow(sk, half3(2.2h)) * (m.kind == 3 && u.skyMap.z < 2.5 ? half3(1.75h, 1.5h, 1.3h) : half3(1.5h));
            if (m.kind == 3) { half el2 = dot(env, half3(0.3h, 0.59h, 0.11h)); env = mix(half3(el2), env, 0.78h); }
        }
        if (around) {                 // what stands beside the road, seen in the wet: the palms and the hillside as dark shapes against the sky's glow
            float3 r = reflect(-float3(vd), float3(n)); r.z = abs(r.z) + 0.02;      // (the picture of the car's surroundings, drawn one side a frame)
            // Ray tracing (-rt): the mirror ray is followed through the level's solid triangles (ground, rails, posts, trunks, rock,
            // signs). Where it lands, the surroundings picture is read toward that very point, so a post's reflection stands under the
            // post and a trunk's under the trunk. Without it the picture is read along the mirror direction, as from the car.
            float3 look = r; bool struck = false;
            if (RT_ON && u.cubeAt.w > 0.5 && dist < 1400.0) {
                raytracing::ray rr; rr.origin = in.world + float3(n0) * 1.5; rr.direction = normalize(r); rr.min_distance = 2.0; rr.max_distance = 6000.0;
                raytracing::intersector<raytracing::triangle_data, raytracing::instancing> isect;
                isect.force_opacity(raytracing::forced_opacity::opaque);
                auto hit = isect.intersect(rr, accel, 0xFF);
                if (hit.type != raytracing::intersection_type::none) { look = rr.origin + rr.direction * hit.distance - u.cubeAt.xyz; struck = true; }
            }
            // (where a ray struck something solid the picture is read a little softer: its edge there is the ray's own, exact, and
            //  the small picture's texels must not show through it as steps)
            half4 sc4 = surround.sample(tex, look, level((struck ? 3.2 : 2.8) - 2.2 * float(puddle)));          // (a: 1 where the level itself was drawn, 0 where only the far world shows)
            half3 sc = sc4.rgb;
            // that picture is as the screen shows it (after the camera's curve); back to light, so a mirror is never brighter than what it mirrors
            half3 shown = pow(max(sc, half3(0.0h)), half3(2.2h));
            half3 ev = shown / max(half3(1.25h) - shown, half3(0.2h)) * (0.8h / max(half(u.sun.w), 0.2h)) * (u.skyMap.z > 2.5 ? half3(1.0h) : half3(1.08h, 1.0h, 0.94h));
            // what the picture shows of the far world (sky, clouds, sun, far hills) is mirrored from the far world itself, at its own
            // detail: a small cube would blur the clouds away. The level's own shapes (palms, trunks, rails) stay from the picture.
            if (u.skyMap.z > 0.5) {
                float3 rn = normalize(r); float az = atan2(rn.y, rn.x); float el = asin(clamp(rn.z, -1.0, 1.0));
                float2 suv = float2(fract(u.skyMap.x - (az - u.skyMap.y) / 6.2831853), clamp(u.skyMap.z > 1.5 ? (1.3089969 - el) / 1.5707963 : 0.5 - el / 3.14159265, 0.001, 0.999));
                half3 sk = skyTex.sample(tex, suv, level(2.6 - 2.4 * float(puddle))).rgb; if (u.skyMap.z > 2.5 && u.skyMap.z < 3.5) sk = 1.0h - pow(1.0h - saturate(sk), half3(2.2h));
                ev = mix(pow(sk, half3(2.2h)) * (u.skyMap.z < 2.5 ? half3(1.75h, 1.5h, 1.3h) : half3(1.5h)), ev, struck ? 1.0h : saturate(sc4.a));
            }
            // beads of water on the stones near the eye, each a point of that light (they pass under the car, they do not swim)
            // (only where a bead covers more than a pixel, so nothing glitters or crawls: the nearest few metres)
            half nearB = saturate(1.0h - 2.9h * (1.0h - fine));
            if (nearB > 0.0h) { half bead = half(s_noise(in.world.xy / 39.37 * 60.0)); ev *= 1.0h + nearB * smoothstep(0.8h, 0.97h, bead) * 2.5h * (1.0h - puddle); }
            half el3 = dot(ev, half3(0.3h, 0.59h, 0.11h)); env = mix(half3(el3), ev, 0.85h);
        }
        half seen = m.kind == 3 ? (around ? 1.0h : 0.62h + 0.38h * saturate(sunA * 1.2h)) : (m.kind == 4 ? open : 1.0h);
        // steel shows its own picture in what it mirrors (dirt, bolts, rust and seams are duller than clean zinc)
        half3 zinc = m.kind == 5 ? saturate(a.rgb / 0.44h) : half3(1.0h);
        c += mirror * fres * env * half3(u.skyMul.rgb) * seen * (m.kind == 5 ? half3(0.4h, 0.42h, 0.45h) * zinc * mix(1.0h, 0.45h, dayRail) : (m.kind == 2 ? (u.skyMap.z > 2.5 ? half3(0.42h, 0.5h, 0.58h) : half3(0.86h, 0.76h, 0.7h)) : half3(1.0h)));
        if (m.kind == 5) {                                               // the low sun running along the rail
            half nh = saturate(dot(n, normalize(vd - half3(u.sun.xyz))));
            c += half3(u.sunIrr.rgb) * sunA * (dayRail > 0.5h ? pow(nh, 40.0h) * 0.08h : pow(nh, 140.0h) * 0.55h) * zinc;
        }
        if (m.kind == 2) {                                               // the sun's glitter on the water
            half nh = saturate(dot(n, normalize(vd - half3(u.sun.xyz))));
            c += half3(u.sunIrr.rgb) * sunA * (pow(nh, 500.0h) * 12.0h + pow(nh, 70.0h) * 1.1h + pow(nh, 14.0h) * 0.12h);    // glitter, its bright core, the wide golden path
            // the path is made of countless small faces that flash and go: each half-metre of water turns a little, six times a second
            float2 pc = floor(in.world.xy / 39.37 * 2.2); float tw = floor(u.eyeTime.w * 6.0);
            half3 n2 = normalize(n + half3(half(s_hash(pc + tw) - 0.5), half(s_hash(pc + tw + 17.3) - 0.5), 0.0h) * 0.22h);
            c += half3(u.sunIrr.rgb) * sunA * pow(saturate(dot(n2, normalize(vd - half3(u.sun.xyz)))), 260.0h) * 7.0h * half(saturate(1.0 - dist / (140.0 * 39.37)));
        }
    }
    if (m.kind == 3 && u.skyMap.z > 2.5 && roadWet < 0.999h) {
        // Dry asphalt at mid-day, seen along its length: the tops of its stones mirror the sky, faintly underfoot and more and more
        // toward the distance, so a real road pales to a grey-white ribbon far ahead and a shadow lying on it is never black
        // (the sun is shaded there, the sky is not). Without this the dry road was one flat dark grey from bonnet to horizon.
        half graze = pow(1.0h - saturate(dot(n, vd)), 4.0h);
        float3 r = reflect(-float3(vd), float3(n)); r.z = abs(r.z);
        float az = atan2(r.y, r.x); float el = asin(clamp(r.z, -1.0, 1.0));
        float2 suv = float2(fract(u.skyMap.x - (az - u.skyMap.y) / 6.2831853), clamp((1.3089969 - el) / 1.5707963, 0.001, 0.999));
        half3 sk = skyTex.sample(tex, suv, level(5.0)).rgb; if (u.skyMap.z < 3.5) sk = 1.0h - pow(1.0h - saturate(sk), half3(2.2h));
        half3 envd = pow(sk, half3(2.2h)) * 1.5h; envd = mix(half3(dot(envd, half3(0.3h, 0.59h, 0.11h))), envd, 0.6h);
        c += envd * half3(u.skyMul.rgb) * (0.03h + 0.3h * graze) * (1.0h - roadWet) * mix(1.0h, 0.55h + grain * 0.9h, fine);
    }
    if (foam > 0.0h) c = mix(c, half3(0.75h) * 0.31831h * (ind * half3(u.skyMul.rgb) + half3(u.sunIrr.rgb) * max(cosl, 0.35h) * sunA), foam * 0.85h);
    c += a.rgb * half(u.weather.y) * 0.12h;                             // lightning
    half3 s = tone(c * half(u.sun.w));
    if (u.skyMap.z > 0.5 && (fm & 1) == 0) {
        float3 dv = -float3(vd); float az = atan2(dv.y, dv.x);
        float2 huv = float2(fract(u.skyMap.x - (az - u.skyMap.y) / 6.2831853), u.skyMap.z > 1.5 ? (1.3089969 - 0.11) / 1.5707963 : 0.5 - 0.035);
        half3 hz = skyTex.sample(tex, huv, level(5.0)).rgb; if (u.skyMap.z > 2.5 && u.skyMap.z < 3.5) hz = 1.0h - pow(1.0h - saturate(hz), half3(2.2h));
        // the air between: thicker to the eye toward the low sun, where the damp air glows (palms and hills fade into gold)
        float toSun = saturate(dot(dv, -u.sun.xyz)); toSun = toSun * toSun * toSun;
        half fa = half(1.0 - exp(-dist * (1.0 + 1.8 * toSun) / ((u.skyMap.z > 2.5 ? 7000.0 : 1700.0) * 39.37))) * 0.92h;       // (mid-day air is clear: a far hill, not the next bend, takes its colour)
        s = mix(s, hz, fa);
    }
    half f = half(1.0 - exp(-dist * u.fog.w)); s = mix(s, half3(u.fog.rgb), f);
    return half4(s * half3(u.tintMul.rgb) + half3(u.tintAdd.rgb), outA);
}
"""

final class SurfaceWorld {
    struct Material { let region: String; let masked: Bool; let kind: Int32; let glow: Bool; var small = false; var stones = false; var tint: Int32 = 0; var card = false; var sign = false; var lod: Int8 = 0 }      // lod: 1 a tree as real geometry (drawn near), 2 its card (drawn far)
    struct Info { let name: String; let lo: SIMD3<Float>; let hi: SIMD3<Float>; let materials: [Int] }
    /// A tile on the GPU, with its triangles kept on the CPU too (collisions for free walking) and its light probes.
    final class Tile {
        let info: Info; let vertices: MTLBuffer; let indices: MTLBuffer; let light: MTLTexture; let sun: MTLTexture; let sunRed: Bool
        let draws: [(material: Int, first: Int, count: Int)]
        let positions: [SIMD3<Float>]; let triangles: [UInt32]; let buckets: [Int: [Int32]]
        let probePlaces: [SIMD4<Float>]; let probeSky: [Float]      // x y z sun; average indirect light (luminance)
        let probeGrid: [Int: [Int]]; let openSky: Float              // probes by 2 m square; this tile's open-sky light (brightest tenth)
        /// Each draw's own box (30 inches wider than its corners: leaves sway), for the view test draw by draw; empty: no such test.
        var drawLo: [SIMD3<Float>] = []; var drawHi: [SIMD3<Float>] = []
        /// Bytes this tile holds on the GPU (corners, triangles, light) and on the CPU (what collisions need), for the status file.
        var gpuBytes = 0; var cpuBytes = 0
        init(info: Info, vertices: MTLBuffer, indices: MTLBuffer, light: MTLTexture, sun: MTLTexture, sunRed: Bool, draws: [(material: Int, first: Int, count: Int)], positions: [SIMD3<Float>], triangles: [UInt32],
             buckets: [Int: [Int32]], probePlaces: [SIMD4<Float>], probeSky: [Float]) {
            self.info = info; self.vertices = vertices; self.indices = indices; self.light = light; self.sun = sun; self.sunRed = sunRed; self.draws = draws; self.positions = positions; self.triangles = triangles
            self.buckets = buckets; self.probePlaces = probePlaces; self.probeSky = probeSky
            var g: [Int: [Int]] = [:]; for (k, q) in probePlaces.enumerated() { g[Tile.square(q.x, q.y), default: []].append(k) }; probeGrid = g
            let sorted = probeSky.sorted(); openSky = sorted.count >= 10 ? sorted[sorted.count * 9 / 10] : 0
        }
        static func square(_ x: Float, _ y: Float) -> Int { let i = Int((x / 80).rounded(.down)), j = Int((y / 80).rounded(.down)); return (i &* 73_856_093) ^ (j &* 19_349_663) }
    }
    static let cell: Float = 40                       // collision buckets: 1 m squares
    static func bucket(_ x: Float, _ y: Float) -> Int { let i = Int((x / cell).rounded(.down)), j = Int((y / cell).rounded(.down)); return (i &* 73_856_093) ^ (j &* 19_349_663) }

    let device: MTLDevice; let store: RegionStore
    let infos: [Info]; let materials: [Material]
    /// SALTLINE from the cloud's pictures (Playback.rules): of the level only what the wheels stand on is wanted, and how the sun falls there. No pictures,
    /// no corners or light on the GPU, 70 m round the car; with `fixed` (ground-LEVEL.sgr) no tiles at all (-ground-tiles: the tiles all the same). -keep-level: the whole level, as before.
    static var groundOnly = false
    var fixed: RoadGround?
    let sunTravels: SIMD3<Float>; let sunIrradiance: SIMD3<Float>; let skyRadiance: SIMD3<Float>; let exposure: Float
    /// The light atlases' fourth channel holds a distance to the shadow edge (surface_bake.py sun_code), not plain sun reach.
    let sunDistance: Bool
    /// Tiles closer than this (inches, horizontally) are kept on the GPU and drawn; the next ones along the way are fetched early.
    var reach: Float = 180 * 39.37
    private var tiles: [String: Tile] = [:]; private var textures: [Int: MTLTexture] = [:]
    private var loadingTiles: Set<String> = []; private var loadingMaterials: Set<Int> = []; private var badTiles: Set<String> = []
    private var badMaterials: Set<Int> = []
    private var materialContents: [Int: SHA256.Digest] = [:]
    private var pendingContents: [SHA256.Digest: Set<Int>] = [:]
    private let lock = NSLock(); private let loader = DispatchQueue(label: "jsnow.surface.loader", qos: .userInitiated, attributes: .concurrent)
    private let library: MTLLibrary; private var pipelines: [UInt: MTLRenderPipelineState] = [:]
    private let depthState: MTLDepthStencilState; private let textureSampler: MTLSamplerState; private let lightSampler: MTLSamplerState
    private let grey: MTLTexture; private let vertexDescriptor: MTLVertexDescriptor
    /// Reference for the probes' sky light (the open sky of this level), so that 1 means "out in the open" as the actors expect.
    private var openSky: Float = 0
    /// A 360-degree picture of the world beyond the level (SALTLINE's sky.jpg), reflected by water and wet roads; skyMap as SurfaceUniforms.skyMap.
    var skyTexture: MTLTexture?; var skyMap = SIMD4<Float>(0, 0, 0, 0)
    /// The scanned detail of surfaces (Experiments/SaltlineBake/detail_pack.py; the level header's "detail"): one tiling layer a
    /// kind of surface (asphalt, gravel, rock, bark, steel) holding the scan's normal tilt, roughness and openness to the sky,
    /// which the surface shader lays over the baked picture near the eye. The layers are regions of the level like tiles and
    /// materials (fetched and checked against the level's sha256 list). Until they have arrived, and for good in a level without
    /// them, a one-texel neutral layer is bound: no tilt, mean roughness, mean openness, so the picture is exactly as before.
    private struct DetailLayer { let region: String; let kind: String }
    private var detailLayers: [DetailLayer] = []; private var detailSize = 0, detailLevels = 0
    private var detailTexture: MTLTexture?
    /// 0: this level has no detail layers; 1: waiting for them; 2: on the GPU; 3: they could not be had (neutral layer stays).
    private(set) var detailState = 0
    /// What a pass binds at texture 5 of the surface shader.
    var detailForPass: MTLTexture? { lock.lock(); defer { lock.unlock() }; return detailTexture }
    /// A cube picture of what stands round the player's car (SALTLINE draws it one side a frame): the wet road mirrors it, so the
    /// trees beside the road lie dark in it and the sky's glow bright between them. nil: the road mirrors the backdrop alone.
    var surroundCube: MTLTexture?
    /// Ray tracing (launch flag -rt): the level's triangles near the car in the GPU's own structures, for the wet road's mirror rays.
    var roadRays: RoadRays?; var cubeCentre = SIMD3<Float>(0, 0, 0); private(set) var raysTraced = false
    private lazy var cutOutMaterials: Set<Int> = { var s = Set<Int>(); for (i, m) in materials.enumerated() where m.masked { s.insert(i) }; return s }()
    private lazy var noCube: MTLTexture? = device.makeTexture(descriptor: MTLTextureDescriptor.textureCubeDescriptor(pixelFormat: .rgba8Unorm, size: 1, mipmapped: false))
    /// Rain on the ground without the open world's weather (0 dry - 1 soaked), when no open world sets it.
    var wetness: Float = 0
    /// Plants (foliage materials) left out entirely, or drawn only in tiles nearer than this (inches): for measuring and for the GPU budget.
    var skipFoliage = false; var foliageReach: Float = .infinity
    /// How far grass, ferns and low shrubs are drawn (inches); .infinity: everywhere.
    var smallPlantReach: Float = .infinity
    /// Trees as real geometry are drawn in tiles nearer than this (inches); beyond it, and in the car's mirror picture, their cards.
    var treeReach: Float = 110 * 39.37
    /// Parts of the shading left out (self-driving test): 1 haze, 2 relief and puddles.
    var featureMask = 0
    /// Lamps and lit windows when the world is not live (SALTLINE at dusk: the streetlights are on).
    var glowLevel: Float = 0
    /// How far the roadside stones and pebbles are drawn (inches).
    var stoneReach: Float = .infinity
    private(set) var lastTiles = 0, lastTriangles = 0, framesMissingTiles = 0, tileLoadErrors = 0

    init(device: MTLDevice, header h: [String: Any], store: RegionStore) throws {
        self.device = device; self.store = store
        func floats(_ v: Any?) -> [Float] { (v as? [NSNumber] ?? []).map { $0.floatValue } }
        func v3(_ v: Any?) -> SIMD3<Float> { let f = floats(v); return f.count >= 3 ? SIMD3(f[0], f[1], f[2]) : .zero }
        guard let ts = h["tiles"] as? [[String: Any]], let ms = h["materials"] as? [[String: Any]] else { throw PackError(description: "surface level: no tiles or materials") }
        // The scanned detail layers (detail_pack.py; -no-detail leaves them out): which kind of surface takes which layer, how
        // large one repeat of it is, its mean roughness. Packed into the tint of each material of that kind (bits 8 to 30),
        // where the surface shader reads them (see s_frag); the layers themselves are loaded after everything else is set up.
        var layersFound: [DetailLayer] = []; var detailBits: [String: Int32] = [:]; var sizeFound = 0, levelsFound = 0
        if let dh = h["detail"] as? [String: Any], let layerList = dh["layers"] as? [[String: Any]], !LaunchArgs.all.contains("-no-detail") {
            let size: Int = (dh["size"] as? NSNumber)?.intValue ?? 0, levels: Int = (dh["levels"] as? NSNumber)?.intValue ?? 0
            if size >= 64, size <= 2048, size & (size - 1) == 0, levels >= 1, levels <= 12, (size >> (levels - 1)) >= 1 {
                for l in layerList {
                    guard layersFound.count < 15, let region = l["region"] as? String, let cls = l["class"] as? String, store.infos[region] != nil else { continue }
                    let mm: Int = (l["millimetres"] as? NSNumber)?.intValue ?? 2000
                    let cm: Int = min(max(mm / 10, 5), 4095)
                    let rough: Float = (l["roughness"] as? NSNumber)?.floatValue ?? 0.6
                    let r100: Int = rough.isFinite ? min(max(Int((rough * 100).rounded()), 1), 100) : 60
                    let index: Int = layersFound.count
                    if detailBits[cls] == nil { detailBits[cls] = Int32(((index + 1) << 8) | (cm << 12) | (r100 << 24)) }
                    layersFound.append(DetailLayer(region: region, kind: cls))
                }
                sizeFound = size; levelsFound = levels
            }
        }
        var mats: [Material] = []
        for m in ms {
            let k = (m["kind"] as? String) ?? "plain"; let nm = (m["name"] as? String) ?? ""; let road = nm.hasPrefix("road_")
            // 3: a road surface that rain can soak; 4: the ground (both get relief and sun glints) (SALTLINE)
            let steel = nm.contains("steel") || nm.hasSuffix("post")             // 5: galvanised steel (guardrails and their posts)
            let kind: Int32 = k == "foliage" ? 1 : (k == "water" ? 2 : (road ? 3 : (nm.hasPrefix("ground_") ? 4 : (steel ? 5 : 0))))
            // small plants (grass, ferns, low shrubs): a few pixels each beyond a short distance, so not drawn there (SALTLINE)
            let small = kind == 1 && (["grass", "fern", "shrub_03", "shrub_04", "rooibos"].contains { nm.contains($0) }
                                      || (nm.hasPrefix("leaf_") && ["calathea", "anthurium", "shrub_01", "shrub_02"].contains { nm.contains($0) }))
            // a tree carried as real geometry (trunk, limbs, every twig of leaves) is drawn near the camera; its card stands in further off
            let tree = ["island_tree", "tree_small"].contains { nm.contains($0) }
            let lod: Int8 = nm.hasPrefix("card_") ? (nm.contains("_lod_") ? 2 : 0) : (tree ? 1 : 0)
            let stones = nm.contains("rock_07")            // the roadside stones and pebbles (one scanned stone, many sizes)
            var tint: Int32 = nm.contains("palm_leaf") ? 1 : 0
            if !detailBits.isEmpty, !(m["masked"] as? Bool ?? false) {
                // which scanned detail layer this kind of surface takes: the road asphalt, the ground gravel and soil, steel its
                // zinc; of the rest, trunks, limbs and poles bark, and stones, boulders and rock faces rock (bit 4: two layings mixed)
                let woody: Bool = kind == 0 && (tree || ["bark", "trunk", "branch", "pole_wood"].contains { nm.contains($0) })
                let rocky: Bool = kind == 0 && !woody && ["rock", "boulder", "coast_", "cliff", "stone"].contains { nm.contains($0) }
                var cls = ""
                if kind == 3 { cls = "asphalt" } else if kind == 4 { cls = "gravel" } else if kind == 5 { cls = "steel" } else if woody { cls = "bark" } else if rocky { cls = "rock" }
                if let bits = detailBits[cls] { tint |= bits; if rocky { tint |= 16 } }
            }
            mats.append(Material(region: m["region"] as? String ?? "", masked: m["masked"] as? Bool ?? false, kind: kind, glow: m["glow"] as? Bool ?? false, small: small, stones: stones, tint: tint, card: nm.hasPrefix("card_"), sign: nm.contains("chevron") || nm.contains("reflector") || nm.hasPrefix("sign_"), lod: lod))
        }
        materials = mats
        detailLayers = layersFound; detailSize = sizeFound; detailLevels = levelsFound
        var list: [Info] = []
        for t in ts {
            guard let name = t["name"] as? String, let b = t["bounds"] as? [Any], b.count == 2 else { continue }
            list.append(Info(name: name, lo: v3(b[0]), hi: v3(b[1]), materials: (t["materials"] as? [NSNumber] ?? []).map { $0.intValue }))
        }
        infos = list
        sunTravels = simd_normalize(v3(h["sunTravels"]) + SIMD3(0, 0, -1e-6)); sunIrradiance = v3(h["sunIrradiance"]); skyRadiance = v3(h["sky"])
        var levelExposure = (h["exposure"] as? NSNumber)?.floatValue ?? 1
        // -exposure-scale X: the level's exposure times X (to find the right exposure on the phone without baking the level again)
        if let i = LaunchArgs.all.lastIndex(of: "-exposure-scale"), i + 1 < LaunchArgs.all.count, let v = Float(LaunchArgs.all[i + 1]), v > 0 { levelExposure *= v }
        exposure = levelExposure
        sunDistance = (h["sunCode"] as? String) == "distance"
        library = try device.makeLibrary(source: surfaceShaderSource, options: nil)
        let vd = MTLVertexDescriptor()
        let attributes: [(MTLVertexFormat, Int)] = [(.float3, 0), (.float3, 12), (.float2, 24), (.float2, 32)]
        for (i, a) in attributes.enumerated() { vd.attributes[i].format = a.0; vd.attributes[i].offset = a.1; vd.attributes[i].bufferIndex = 0 }
        vd.layouts[0].stride = 40; vd.layouts[0].stepFunction = .perVertex; vertexDescriptor = vd
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .lessEqual; dd.isDepthWriteEnabled = true   // lessEqual: -gpu-ramp's repeated level draws are shaded in full
        let ts0 = MTLSamplerDescriptor(); ts0.minFilter = .linear; ts0.magFilter = .linear; ts0.mipFilter = .linear; ts0.sAddressMode = .repeat; ts0.tAddressMode = .repeat; ts0.maxAnisotropy = 4
        let ls = MTLSamplerDescriptor(); ls.minFilter = .linear; ls.magFilter = .linear; ls.sAddressMode = .clampToEdge; ls.tAddressMode = .clampToEdge
        let gd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm_srgb, width: 1, height: 1, mipmapped: false)
        guard let ds = device.makeDepthStencilState(descriptor: dd), let s0 = device.makeSamplerState(descriptor: ts0), let s1 = device.makeSamplerState(descriptor: ls),
              let g = device.makeTexture(descriptor: gd) else { throw PackError(description: "surface level: Metal states") }
        let mid: [UInt8] = [128, 128, 128, 255]; g.replace(region: MTLRegionMake2D(0, 0, 1, 1), mipmapLevel: 0, withBytes: mid, bytesPerRow: 4)
        depthState = ds; textureSampler = s0; lightSampler = s1; grey = g
        NSLog("CELLS SURFACE level tiles=%lld materials=%lld light=%@", Int64(infos.count), Int64(materials.count), (h["lightFormat"] as? String ?? "rgba16f") as NSString)
        // the scanned detail: a neutral layer now (bound in every pass), the level's own layers as soon as they are here
        detailTexture = SurfaceWorld.neutralDetail(device, layers: max(1, detailLayers.count))
        if !detailLayers.isEmpty && !SurfaceWorld.groundOnly {
            detailState = 1
            NSLog("CELLS SURFACE detail layers named=%lld size=%lld levels=%lld", Int64(detailLayers.count), Int64(detailSize), Int64(detailLevels))
            loader.async { [weak self] in self?.detailStep(0, lastAsked: -1000) }
        }
    }

    // MARK: scanned detail layers (detail_pack.py)

    /// A one-texel layer that changes nothing (no tilt, mean roughness, mean openness), one slice for each layer the level names.
    private static func neutralDetail(_ device: MTLDevice, layers: Int) -> MTLTexture? {
        let td = MTLTextureDescriptor(); td.textureType = .type2DArray; td.pixelFormat = .rgba8Unorm; td.width = 1; td.height = 1; td.arrayLength = layers
        td.mipmapLevelCount = 1; td.usage = .shaderRead; td.storageMode = .shared
        guard let t = device.makeTexture(descriptor: td) else { return nil }
        let mid: [UInt8] = [128, 128, 128, 128]
        for k in 0..<layers { t.replace(region: MTLRegionMake2D(0, 0, 1, 1), mipmapLevel: 0, slice: k, withBytes: mid, bytesPerRow: 4, bytesPerImage: 4) }
        return t
    }

    /// A detail layer's bytes: from the level's cache if it is there, else from its file if that is whole (its length and
    /// sha256 checked against the level's list, as the cache checks every region), else nil.
    private func detailData(_ name: String) -> Data? {
        if store.has(name) { return store.data(name) }
        guard let info = store.infos[name], let d = try? Data(contentsOf: store.file(name), options: .alwaysMapped), d.count == info.bytes else { return nil }
        let hex: String = SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined()
        return hex == info.sha256 ? d : nil
    }

    /// Waits for the detail layers, asking the level's source for those not on the phone (again every half minute, for two
    /// minutes), then puts on the GPU what has come. Runs on the loader's queue, never on the frame's.
    private func detailStep(_ tries: Int, lastAsked: Int) {
        var blobs: [Data?] = []; var missing: [String] = []
        for l in detailLayers { let d: Data? = detailData(l.region); blobs.append(d); if d == nil { missing.append(l.region) } }
        if missing.isEmpty || tries >= 240 { buildDetail(blobs); return }
        var asked: Int = lastAsked
        if tries - lastAsked >= 60, let fetch = store.fetch {
            asked = tries
            for name in missing { fetch(name, store.file(name)) { _ in } }
        }
        loader.asyncAfter(deadline: .now() + 0.5) { [weak self] in self?.detailStep(tries + 1, lastAsked: asked) }
    }

    /// One detail layer's texels out of its region file (every level, largest first, four bytes a texel, rows top to bottom), or nil.
    private static func detailPixels(_ d: Data, size: Int, levels: Int) -> [UInt8]? {
        guard d.count > 12, d.prefix(4) == Data("JSND".utf8) else { return nil }
        let n: Int = Int(d.subdata(in: 8..<12).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) }); let base: Int = 12 + n
        guard n > 0, base <= d.count, let h = (try? JSONSerialization.jsonObject(with: d.subdata(in: 12..<base))) as? [String: Any] else { return nil }
        let r: [Int] = (h["blob"] as? [NSNumber] ?? []).map { $0.intValue }
        var want: Int = 0
        for level in 0..<levels { let s: Int = max(1, size >> level); want += s * s * 4 }
        guard r.count == 3, r[0] >= 0, r[1] > 0, base + r[0] + r[1] <= d.count, r[2] == want else { return nil }
        guard (h["size"] as? NSNumber)?.intValue == size, (h["levels"] as? NSNumber)?.intValue == levels else { return nil }
        return try? inflateRaw(d.subdata(in: (base + r[0])..<(base + r[0] + r[1])), expected: want)
    }

    private func buildDetail(_ blobs: [Data?]) {
        let size: Int = detailSize, levels: Int = detailLevels, count: Int = detailLayers.count
        let td = MTLTextureDescriptor(); td.textureType = .type2DArray; td.pixelFormat = .rgba8Unorm; td.width = max(size, 1); td.height = max(size, 1); td.arrayLength = max(count, 1)
        td.mipmapLevelCount = max(levels, 1); td.usage = .shaderRead; td.storageMode = .shared
        guard count > 0, size > 0, levels > 0, let t = device.makeTexture(descriptor: td) else { lock.lock(); detailState = 3; lock.unlock(); return }
        var good = 0
        for k in 0..<count {
            var pixels: [UInt8]? = nil
            if k < blobs.count, let d = blobs[k] { pixels = SurfaceWorld.detailPixels(d, size: size, levels: levels) }
            if pixels != nil { good += 1 }
            else { NSLog("CELLS SURFACE detail layer %@ (%@) is missing or damaged: that kind of surface keeps its plain look", detailLayers[k].region as NSString, detailLayers[k].kind as NSString) }
            var at: Int = 0
            for level in 0..<levels {
                let s: Int = max(1, size >> level); let n: Int = s * s * 4
                let where_ = MTLRegionMake2D(0, 0, s, s)
                if let p = pixels {
                    let start: Int = at
                    p.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
                        if let b = raw.baseAddress { t.replace(region: where_, mipmapLevel: level, slice: k, withBytes: b + start, bytesPerRow: s * 4, bytesPerImage: n) }
                    }
                } else {
                    let flat = [UInt8](repeating: 128, count: n)
                    t.replace(region: where_, mipmapLevel: level, slice: k, withBytes: flat, bytesPerRow: s * 4, bytesPerImage: n)
                }
                at += n
            }
        }
        lock.lock(); if good > 0 { detailTexture = t }; detailState = good > 0 ? 2 : 3; lock.unlock()
        NSLog("CELLS SURFACE detail layers on the GPU=%lld of %lld, %lld x %lld", Int64(good), Int64(count), Int64(size), Int64(size))
    }

    private func pipeline(_ format: MTLPixelFormat, masked: Bool = false, rays: Bool = false) throws -> MTLRenderPipelineState {
        let key = Int(format.rawValue) * 2 + (masked ? 1 : 0) + (rays ? 1_000_000 : 0); if let p = pipelines[UInt(key)] { return p }
        let cv = MTLFunctionConstantValues(); var flag = masked; cv.setConstantValue(&flag, type: .bool, index: 0)
        var a2c = masked && RenderSamples.count > 1; cv.setConstantValue(&a2c, type: .bool, index: 1)
        var rt = rays; cv.setConstantValue(&rt, type: .bool, index: 2)
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: "s_vert"); d.fragmentFunction = try library.makeFunction(name: "s_frag", constantValues: cv)
        d.vertexDescriptor = vertexDescriptor; d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        d.rasterSampleCount = RenderSamples.count; d.isAlphaToCoverageEnabled = a2c
        let p = try device.makeRenderPipelineState(descriptor: d); pipelines[UInt(key)] = p; return p
    }

    private func distance(_ i: Info, _ p: SIMD3<Float>) -> Float {
        let c = simd_clamp(p, i.lo, i.hi); return simd_length(SIMD2(c.x - p.x, c.y - p.y))
    }

    /// How short of memory the app is: 0 with room to spare, 1 when iOS is close to ending it (see MemoryGauge).
    private(set) var memoryTight: Float = 0
    /// The tiles in reach and the ones the camera is heading for: asked of the region store (Telegram), and put on the GPU once here.
    /// A level too large to hold whole: as memory runs short, what lies behind the camera is let go first (the kept circle
    /// slides forward along the way the camera is going and shrinks), so the road ahead is always there.
    /// (From the frame loop this only hands the planning to a queue of its own: it walks every tile of the level, and at twenty
    ///  times a second it was a share of the frame's 8 ms. A plan still running when the next is asked for is left to finish.)
    func prefetch(eye: SIMD3<Float>, ahead: SIMD3<Float>) {
        lock.lock(); if planning { lock.unlock(); return }; planning = true; lock.unlock()
        planner.async { [weak self] in
            guard let s = self else { return }
            s.plan(eye: eye, ahead: ahead)
            s.lock.lock(); s.planning = false; s.lock.unlock()
        }
    }
    private let planner = DispatchQueue(label: "jsnow.surface.planner", qos: .userInitiated)
    private let planLock = NSLock(); private var planning = false
    /// The plan itself, on the caller's thread (the loading screen and the wait for the road round the car need its answer at once).
    private func plan(eye: SIMD3<Float>, ahead: SIMD3<Float>) {
        if fixed != nil { return }
        planLock.lock(); defer { planLock.unlock() }
        let mem = MemoryGauge.read(); let bare: Bool = SurfaceWorld.groundOnly
        let want: Float = Float(min(1, max(0, (1500 - mem.roomMB) / 800)))          // 0 with 1.5 GB to spare, 1 with 700 MB
        memoryTight = want > memoryTight ? want : max(want, memoryTight - 0.002)     // tightens at once, eases slowly (no loading and letting go in turns)
        let tight = memoryTight
        // (the last resort, with under 500 MB left: less of the road ahead is held too)
        let squeeze = Float(min(1, max(0, (500 - mem.roomMB) / 300))); let reach = (bare ? min(self.reach, 70 * 39.37) : self.reach) * (1 - 0.25 * squeeze)
        var way = ahead - eye; way.z = 0; let wl = simd_length(way); let fwd: SIMD3<Float> = wl > 1 ? way / wl : SIMD3<Float>(0, 0, 0)
        let centre = eye + fwd * (reach * 0.38 * tight), nearReach = reach * (1 - 0.3 * tight), keep = 1.6 - 0.55 * tight
        let near = infos.filter { distance($0, centre) < nearReach }.sorted { distance($0, eye) < distance($1, eye) }
        let soon = infos.filter { distance($0, ahead) < reach * (1 - 0.25 * tight) && distance($0, centre) >= nearReach }.sorted { distance($0, ahead) < distance($1, ahead) }
        // (each picture is named once, where it is first wanted: a hundred tiles share a few hundred pictures, and naming every
        //  one for every tile was thousands of strings, set insertions and lock takings a call)
        var names: [String] = []; var pinned = Set<String>(); var named = Set<Int>()
        for i in near { names.append(i.name); pinned.insert(i.name); for m in i.materials where !bare && m >= 0 && m < materials.count && named.insert(m).inserted { names.append(materials[m].region); pinned.insert(materials[m].region) } }
        for i in soon { names.append(i.name); for m in i.materials where !bare && m >= 0 && m < materials.count && named.insert(m).inserted { names.append(materials[m].region) } }
        store.want(names, pinned: pinned)
        var asked = Set<Int>()
        for i in near + soon { loadTile(i); for m in i.materials where !bare && m >= 0 && m < materials.count && asked.insert(m).inserted { loadMaterial(m) } }
        // tiles far behind give their GPU memory back
        lock.lock(); let far = tiles.values.filter { distance($0.info, centre) > nearReach * keep && distance($0.info, ahead) > reach * (1 - 0.25 * tight) * keep }.map { $0.info.name }
        for n in far { tiles[n] = nil }
        if !far.isEmpty {                                   // textures that no tile kept or wanted uses give their memory back
            var used = Set<Int>(); for t in tiles.values { used.formUnion(t.info.materials) }; for i in near + soon { used.formUnion(i.materials) }
            for m in Array(textures.keys) where !used.contains(m) { textures[m] = nil; materialContents[m] = nil }
        }
        lock.unlock()
    }

    /// Everything in reach, loaded before play starts (the loading screen's regions are already in the cache).
    /// Everything within `radius` of eye on the GPU, tiles and their pictures (no waiting: asks for what is missing and answers).
    func ready(around eye: SIMD3<Float>, radius: Float) -> Bool {
        if fixed != nil { return true }
        plan(eye: eye, ahead: eye); let bare: Bool = SurfaceWorld.groundOnly
        lock.lock(); defer { lock.unlock() }
        if bare { return infos.filter { distance($0, eye) < min(radius, 40 * 39.37) }.allSatisfy { tiles[$0.name] != nil } }
        return infos.filter { distance($0, eye) < radius }.allSatisfy { tiles[$0.name] != nil && $0.materials.allSatisfy { textures[$0] != nil } }
    }

    @discardableResult func loadAll(around eye: SIMD3<Float>, timeout: Double) -> Bool {
        if SurfaceWorld.groundOnly {                  // (only the ground: what is under the car now; the rest comes while the first pictures load)
            let t1 = CACurrentMediaTime(); while CACurrentMediaTime() - t1 < timeout { if ready(around: eye, radius: 15 * 39.37) { return true }; Thread.sleep(forTimeInterval: 0.02) }
            return false
        }
        let failures = store.loadFailures
        plan(eye: eye, ahead: eye); let t0 = CACurrentMediaTime()
        while CACurrentMediaTime() - t0 < timeout {
            lock.lock()
            let required = infos.filter { distance($0, eye) < reach }
            let complete = required.allSatisfy { tiles[$0.name] != nil && $0.materials.allSatisfy { textures[$0] != nil } }
            let failed = required.contains { badTiles.contains($0.name) || !$0.materials.allSatisfy { !badMaterials.contains($0) } }
            let busy = !loadingTiles.isEmpty || !loadingMaterials.isEmpty
            lock.unlock()
            if complete { return true }
            if failed || store.loadFailures > failures { return false }
            // A cold region cache can still be downloading even when no GPU
            // upload has started. Try newly arrived regions before deciding.
            if !busy, store.fetch == nil, required.contains(where: { !store.has($0.name) || $0.materials.contains { !store.has(materials[$0].region) } }) { return false }
            plan(eye: eye, ahead: eye)
            Thread.sleep(forTimeInterval: 0.02)
        }
        return false
    }

    private func loadTile(_ info: Info) {
        lock.lock()
        if tiles[info.name] != nil || loadingTiles.contains(info.name) || badTiles.contains(info.name) || !store.has(info.name) { lock.unlock(); return }
        loadingTiles.insert(info.name); lock.unlock()
        loader.async { [weak self] in
            guard let self = self else { return }
            var made: Tile?
            do { if let d = self.store.data(info.name) { made = try self.makeTile(info, d) } }
            catch { NSLog("CELLS SURFACE tile %@ unusable: %@", info.name, "\(error)") }
            self.lock.lock(); self.loadingTiles.remove(info.name)
            if let t = made { self.tiles[info.name] = t; self.openSky = max(self.openSky, t.openSky) } else { self.badTiles.insert(info.name); self.tileLoadErrors += 1 }
            self.lock.unlock()
        }
    }

    private func loadMaterial(_ m: Int) {
        lock.lock()
        if textures[m] != nil || loadingMaterials.contains(m) || badMaterials.contains(m) || !store.has(materials[m].region) { lock.unlock(); return }
        loadingMaterials.insert(m); lock.unlock()
        loader.async { [weak self] in
            guard let self = self else { return }
            guard let d = self.store.data(self.materials[m].region) else {
                self.finishMaterial(m, texture: nil); return
            }
            // Source materials can contain identical image bytes. Share that
            // immutable GPU texture, while retaining each material's own rules.
            // No extra cache owns textures after their live materials evict.
            let content = SHA256.hash(data: d)
            self.lock.lock()
            if let resident = self.materialContents.first(where: { $0.value == content && self.textures[$0.key] != nil }),
               let texture = self.textures[resident.key] {
                self.textures[m] = texture; self.materialContents[m] = content; self.loadingMaterials.remove(m)
                self.lock.unlock(); return
            }
            if self.pendingContents[content] != nil {
                self.pendingContents[content]!.insert(m); self.lock.unlock(); return
            }
            self.pendingContents[content] = [m]; self.lock.unlock()
            if SurfaceWorld.isPacked(d) {          // already in the GPU's own blocks (made by the cloud bake): nothing to decode
                self.deliver(self.packedTexture(d), content: content); return
            }
            let options: [MTKTextureLoader.Option: Any] = [.SRGB: true, .generateMipmaps: true, .textureUsage: NSNumber(value: MTLTextureUsage.shaderRead.rawValue),
                                                           .textureStorageMode: NSNumber(value: MTLStorageMode.private.rawValue)]
            // The synchronous API blocks a dispatch worker waiting for MetalKit.
            // A large material batch can occupy the whole worker pool this way.
            // Return the worker while MetalKit decodes/uploads and finishes below.
            let textureLoader = MTKTextureLoader(device: self.device)
            textureLoader.newTexture(data: d, options: options) { [weak self, textureLoader] texture, _ in
                _ = textureLoader // retain the loader until its completion has run
                self?.deliver(texture, content: content)
            }
        }
    }

    /// A picture has arrived (or could not be made): every material waiting for those same bytes gets it.
    private func deliver(_ texture: MTLTexture?, content: SHA256.Digest) {
        lock.lock(); let waiting: Set<Int> = pendingContents.removeValue(forKey: content) ?? []
        for id in waiting {
            loadingMaterials.remove(id)
            if let t = texture { textures[id] = t; materialContents[id] = content } else { badMaterials.insert(id) }
        }
        lock.unlock()
        if texture == nil { for id in waiting { NSLog("CELLS SURFACE material %@ could not be loaded", materials[id].region) } }
    }

    /// A picture already in the GPU's own compressed blocks (ASTC, written by the cloud bake when it has the encoder:
    /// surface_bake.py material_file): "JSTX", version 1, block width, block height, flags (1: sRGB), width, height, level count
    /// (eight 32-bit words, low byte first), then for each level, largest first, its byte count and its blocks. A sixth to a
    /// ninth of the memory of the same picture decoded to four bytes a pixel, its smaller levels made in the bake, and nothing
    /// to decode on the phone. A level without such pictures loads as before (JPEG and PNG through MetalKit).
    static func isPacked(_ d: Data) -> Bool { return d.count >= 36 && d.prefix(4) == Data("JSTX".utf8) }
    private func packedTexture(_ d: Data) -> MTLTexture? {
        let origin: Int = d.startIndex                    // (a piece of a larger Data keeps the larger one's numbering)
        func word(_ at: Int) -> Int { return Int(d.subdata(in: (origin + at)..<(origin + at + 4)).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) }) }
        let version: Int = word(4), bw: Int = word(8), bh: Int = word(12), flags: Int = word(16), w: Int = word(20), h: Int = word(24), levels: Int = word(28)
        guard version == 1, w > 0, h > 0, w <= 16384, h <= 16384, levels >= 1, levels <= 15 else { return nil }
        var chain: Int = 1; while (max(w, h) >> chain) > 0 { chain += 1 }      // as many levels as the picture can have, down to one texel
        guard levels <= chain else { return nil }
        let srgb: Bool = (flags & 1) != 0
        var format: MTLPixelFormat = .invalid
        if bw == 4 && bh == 4 { format = srgb ? .astc_4x4_srgb : .astc_4x4_ldr }
        else if bw == 5 && bh == 5 { format = srgb ? .astc_5x5_srgb : .astc_5x5_ldr }
        else if bw == 6 && bh == 6 { format = srgb ? .astc_6x6_srgb : .astc_6x6_ldr }
        else if bw == 8 && bh == 8 { format = srgb ? .astc_8x8_srgb : .astc_8x8_ldr }
        if format == .invalid { return nil }
        let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: w, height: h, mipmapped: false)
        td.mipmapLevelCount = levels; td.usage = .shaderRead; td.storageMode = .shared
        guard let t = device.makeTexture(descriptor: td) else { return nil }
        var at: Int = 32
        for level in 0..<levels {
            guard at + 4 <= d.count else { return nil }
            let bytes: Int = word(at); at += 4
            let lw: Int = max(1, w >> level), lh: Int = max(1, h >> level)
            let across: Int = (lw + bw - 1) / bw, down: Int = (lh + bh - 1) / bh
            guard bytes == across * down * 16, at + bytes <= d.count else { return nil }
            let start: Int = at
            d.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
                if let base = raw.baseAddress { t.replace(region: MTLRegionMake2D(0, 0, lw, lh), mipmapLevel: level, slice: 0, withBytes: base + start, bytesPerRow: across * 16, bytesPerImage: bytes) }
            }
            at += bytes
        }
        return t
    }

    private func finishMaterial(_ m: Int, texture: MTLTexture?) {
        lock.lock(); loadingMaterials.remove(m)
        if let t = texture { textures[m] = t } else { badMaterials.insert(m) }
        lock.unlock()
        if texture == nil { NSLog("CELLS SURFACE material %@ could not be loaded", materials[m].region) }
        // Grey is a temporary display fallback, never a successfully loaded asset.
    }

    /// A tile's light: one RGBA16F atlas (sun term in .a), or split light (compact_light.py): RGB9E5 indirect at any size
    /// with the same light uv, plus an 8-bit sun texture. 8 -> 5 bytes a texel on the GPU at full resolution.
    private func lightTextures(_ l: [String: Any], _ blob: (Any?) throws -> [UInt8]) throws -> (MTLTexture, MTLTexture, Bool) {
        func size(_ v: Any?) -> (Int, Int) { let d = v as? [String: Any]; return ((d?["width"] as? NSNumber)?.intValue ?? 0, (d?["height"] as? NSNumber)?.intValue ?? 0) }
        func texture(_ format: MTLPixelFormat, _ w: Int, _ h: Int, _ bytes: [UInt8], _ texel: Int) throws -> MTLTexture {
            guard w > 0, h > 0, bytes.count == w * h * texel else { throw PackError(description: "surface tile light sizes") }
            let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: w, height: h, mipmapped: false); td.usage = .shaderRead
            guard let t = device.makeTexture(descriptor: td) else { throw PackError(description: "surface tile GPU memory") }
            bytes.withUnsafeBytes { t.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0, withBytes: $0.baseAddress!, bytesPerRow: w * texel) }
            return t
        }
        if (l["format"] as? String) == "split-rgb9e5-r8" {
            let (iw, ih) = size(l["indirect"]); let (sw, sh) = size(l["sun"])
            let indirect = try texture(.rgb9e5Float, iw, ih, try blob(l["indirect"]), 4), sun = try texture(.r8Unorm, sw, sh, try blob(l["sun"]), 1)
            return (indirect, sun, true)
        }
        let (w, h) = size(l); let t = try texture(.rgba16Float, w, h, try blob(l), 8)
        return (t, t, false)
    }
    private func makeTile(_ info: Info, _ d: Data) throws -> Tile {
        guard d.count > 12, d.prefix(4) == Data("JSNT".utf8) else { throw PackError(description: "not a surface tile") }
        let n = Int(d.subdata(in: 8..<12).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) }), base = 12 + n
        guard base <= d.count, let h = try JSONSerialization.jsonObject(with: d.subdata(in: 12..<base)) as? [String: Any] else { throw PackError(description: "surface tile header") }
        func blob(_ v: Any?) throws -> [UInt8] {
            let r = ((v as? [String: Any])?["blob"] as? [NSNumber] ?? []).map { $0.intValue }
            guard r.count == 3, base + r[0] + r[1] <= d.count else { throw PackError(description: "surface tile blob") }
            return try inflateRaw(d.subdata(in: (base + r[0])..<(base + r[0] + r[1])), expected: r[2])
        }
        let vb = try blob(h["vertices"]), ib = try blob(h["indices"]), pb = try blob(h["probes"])
        guard vb.count > 0, vb.count % 40 == 0, ib.count > 0, ib.count % 12 == 0 else { throw PackError(description: "surface tile sizes") }
        let bare: Bool = SurfaceWorld.groundOnly                                     // (nothing of it is drawn: the GPU gets no more than a corner)
        guard let vbuf = vb.withUnsafeBytes({ device.makeBuffer(bytes: $0.baseAddress!, length: bare ? 40 : $0.count, options: []) }),
              let ibuf = ib.withUnsafeBytes({ device.makeBuffer(bytes: $0.baseAddress!, length: bare ? 12 : $0.count, options: []) }) else { throw PackError(description: "surface tile GPU memory") }
        let (lt, st, sunRed): (MTLTexture, MTLTexture, Bool) = try bare ? (grey, grey, false) : lightTextures(h["light"] as? [String: Any] ?? [:], blob)
        let draws = (h["draws"] as? [[String: Any]] ?? []).map { (material: ($0["material"] as? NSNumber)?.intValue ?? 0, first: ($0["first"] as? NSNumber)?.intValue ?? 0, count: ($0["count"] as? NSNumber)?.intValue ?? 0) }
        // CPU copies for collisions: positions, triangles, and which triangles touch each 2.4 m square
        var positions = [SIMD3<Float>](repeating: .zero, count: vb.count / 40)
        vb.withUnsafeBytes { raw in for i in 0..<positions.count { let o = i * 40; positions[i] = SIMD3(raw.loadUnaligned(fromByteOffset: o, as: Float.self), raw.loadUnaligned(fromByteOffset: o + 4, as: Float.self), raw.loadUnaligned(fromByteOffset: o + 8, as: Float.self)) } }
        var triangles = [UInt32](repeating: 0, count: ib.count / 4)
        ib.withUnsafeBytes { raw in for i in 0..<triangles.count { triangles[i] = raw.loadUnaligned(fromByteOffset: i * 4, as: UInt32.self) } }
        // each draw's own box, 30 inches wider than its corners (leaves sway): the view test leaves out what lies off the picture
        var drawLo = [SIMD3<Float>](repeating: SIMD3<Float>(repeating: Float.greatestFiniteMagnitude), count: draws.count)
        var drawHi = [SIMD3<Float>](repeating: SIMD3<Float>(repeating: -Float.greatestFiniteMagnitude), count: draws.count)
        var boxesOK = true
        for k in 0..<draws.count {
            let a: Int = draws[k].first, b: Int = draws[k].first + draws[k].count
            if draws[k].count <= 0 { continue }
            if a < 0 || b > triangles.count { boxesOK = false; break }
            var lo: SIMD3<Float> = drawLo[k], hi: SIMD3<Float> = drawHi[k]
            for i in a..<b { let v = Int(triangles[i]); if v < positions.count { let q: SIMD3<Float> = positions[v]; lo = simd_min(lo, q); hi = simd_max(hi, q) } }
            drawLo[k] = lo - SIMD3<Float>(repeating: 30); drawHi[k] = hi + SIMD3<Float>(repeating: 30)
        }
        if !boxesOK { drawLo = []; drawHi = [] }
        // Collisions (the car's wheels on the ground, walking) need solid things only: leaves and plants on cards (cut-out
        // pictures) are left out. They are most of a jungle level's triangles, and a ray down to the road must not stop on a frond.
        if boxesOK, SurfaceWorld.solidCollisionsOnly {
            var solid: [UInt32] = []; solid.reserveCapacity(triangles.count / 2)
            for dr in draws where dr.count > 0 {
                let leafy: Bool = dr.material >= 0 && dr.material < materials.count ? (materials[dr.material].masked || materials[dr.material].kind == 1) : false
                if leafy { continue }
                solid.append(contentsOf: triangles[dr.first..<(dr.first + dr.count)])
            }
            if solid.count < triangles.count {
                var slot = [Int32](repeating: -1, count: positions.count); var kept: [SIMD3<Float>] = []; kept.reserveCapacity(solid.count / 2)
                for i in 0..<solid.count {
                    let v = Int(solid[i]); if v >= slot.count { solid[i] = 0; continue }
                    if slot[v] < 0 { slot[v] = Int32(kept.count); kept.append(positions[v]) }
                    solid[i] = UInt32(slot[v])
                }
                if kept.isEmpty { kept = [SIMD3<Float>(0, 0, 0)]; solid = [] }
                positions = kept; triangles = solid
            }
        }
        var buckets: [Int: [Int32]] = [:]
        for t in 0..<(triangles.count / 3) {
            let a = positions[Int(triangles[3 * t])], b = positions[Int(triangles[3 * t + 1])], c = positions[Int(triangles[3 * t + 2])]
            let lo = simd_min(a, simd_min(b, c)), hi = simd_max(a, simd_max(b, c))
            let i0 = Int((lo.x / SurfaceWorld.cell).rounded(.down)), i1 = Int((hi.x / SurfaceWorld.cell).rounded(.down)), j0 = Int((lo.y / SurfaceWorld.cell).rounded(.down)), j1 = Int((hi.y / SurfaceWorld.cell).rounded(.down))
            if (i1 - i0 + 1) * (j1 - j0 + 1) > 16384 { continue }         // a huge triangle (sky dome, backdrop): never in the way of walking
            for j in j0...j1 { for i in i0...i1 { buckets[(i &* 73_856_093) ^ (j &* 19_349_663), default: []].append(Int32(t)) } }
        }
        // probes: float16 x y z sun, then six rgb directions; kept as place + sun, and the average indirect light
        var places: [SIMD4<Float>] = []; var glow: [Float] = []
        let count = ((h["probes"] as? [String: Any])?["count"] as? NSNumber)?.intValue ?? 0
        if count > 0, pb.count == count * 22 * 2 {
            pb.withUnsafeBytes { raw in
                for k in 0..<count {
                    func f(_ j: Int) -> Float { Float(raw.loadUnaligned(fromByteOffset: (k * 22 + j) * 2, as: Float16.self)) }
                    // float16 places: a level larger than 65504 inches (1.66 km) from its origin cannot store them (SALTLINE); such probes are skipped
                    let place = SIMD4(f(0), f(1), f(2), f(3)); guard place.x.isFinite, place.y.isFinite, place.z.isFinite, place.w.isFinite else { continue }
                    places.append(place)
                    var s = SIMD3<Float>(0, 0, 0); for dir in 0..<6 { s += SIMD3(f(4 + 3 * dir), f(5 + 3 * dir), f(6 + 3 * dir)) }; let lum = simd_dot(s / 6, SIMD3<Float>(0.2126, 0.7152, 0.0722)); glow.append(lum.isFinite ? lum : 0)
                }
            }
        }
        var bucketEntries = 0; for (_, list) in buckets { bucketEntries += list.count }
        let made = Tile(info: info, vertices: vbuf, indices: ibuf, light: lt, sun: st, sunRed: sunRed, draws: draws, positions: positions, triangles: triangles, buckets: buckets, probePlaces: places, probeSky: glow)
        made.drawLo = drawLo; made.drawHi = drawHi
        made.gpuBytes = vbuf.length + ibuf.length + lt.allocatedSize + (st === lt ? 0 : st.allocatedSize)
        made.cpuBytes = positions.count * 16 + triangles.count * 4 + bucketEntries * 4 + buckets.count * 48
        return made
    }

    /// -all-collisions: leaves and cards stop rays too, as before 22 December (the default keeps solid things only).
    static let solidCollisionsOnly: Bool = !LaunchArgs.all.contains("-all-collisions")
    /// -cull-draws 0: every draw of a tile in view is sent, as before 22 December (the default tests each draw's own box).
    static let cullDraws: Bool = { if let i = LaunchArgs.all.lastIndex(of: "-cull-draws"), i + 1 < LaunchArgs.all.count { return LaunchArgs.all[i + 1] != "0" }; return true }()

    /// What one pass sent to the GPU, and how long the CPU took to say it: the frame's own pass, and a side of the car's surroundings.
    struct PassCount { var tiles = 0, draws = 0, triangles = 0, drawsOutOfView = 0; var cpuMs = 0.0 }
    private(set) var lastPass = PassCount(), lastMirrorPass = PassCount()
    /// What a draw needs to know of its material, without the material's strings (copied for every draw, they cost a retain each).
    private struct DrawRule { var masked: Bool; var kind: Int32; var small: Bool; var stones: Bool; var lod: Int8 }
    private var drawRules: [DrawRule] = []
    /// Every material's uniforms, without and with the split-light flag, made once: a draw sets an offset into this buffer
    /// instead of copying 32 bytes into the encoder twice.
    private var materialUniforms: MTLBuffer?
    private static let uniformStride = 256
    private typealias SeenTile = (tile: Tile, far: Float, whole: Bool)

    /// The one place a material's uniforms are made (the draw loop reads them from the buffer prepareDrawTables fills from here:
    /// a new field of SurfaceMaterialUniforms is set here and nowhere else).
    private func uniforms(of m: Material, sunRed: Bool) -> SurfaceMaterialUniforms {
        return SurfaceMaterialUniforms(kind: m.kind, masked: m.masked ? 1 : 0, glow: m.sign ? 2 : (m.glow ? 1 : 0), sunRed: sunRed ? 1 : 0, tint: m.tint, card: m.card && m.kind == 1 ? 1 : 0)
    }
    private func prepareDrawTables() {
        if drawRules.count == materials.count { return }
        var rules: [DrawRule] = []; rules.reserveCapacity(materials.count)
        let stride: Int = SurfaceWorld.uniformStride, size: Int = MemoryLayout<SurfaceMaterialUniforms>.stride
        let buffer: MTLBuffer? = size <= stride ? device.makeBuffer(length: max(1, materials.count) * 2 * stride, options: [.storageModeShared]) : nil
        for (i, m) in materials.enumerated() {
            rules.append(DrawRule(masked: m.masked, kind: m.kind, small: m.small, stones: m.stones, lod: m.lod))
            if let b = buffer {
                var plain = uniforms(of: m, sunRed: false), split = uniforms(of: m, sunRed: true)
                memcpy(b.contents() + (i * 2) * stride, &plain, size); memcpy(b.contents() + (i * 2 + 1) * stride, &split, size)
            }
        }
        materialUniforms = buffer; drawRules = rules
    }

    /// A box against the view: 0 wholly outside, 1 partly inside, 2 wholly inside (its parts need no test of their own).
    private func inView(_ lo: SIMD3<Float>, _ hi: SIMD3<Float>, _ vp: simd_float4x4) -> Int {
        var o0 = 0, o1 = 0, o2 = 0, o3 = 0, o4 = 0
        for k in 0..<8 {
            let p = SIMD4<Float>(k & 1 == 0 ? lo.x : hi.x, k & 2 == 0 ? lo.y : hi.y, k & 4 == 0 ? lo.z : hi.z, 1); let c: SIMD4<Float> = vp * p
            if c.x < -c.w { o0 += 1 }; if c.x > c.w { o1 += 1 }; if c.y < -c.w { o2 += 1 }; if c.y > c.w { o3 += 1 }; if c.w < 0 { o4 += 1 }
        }
        if o0 == 8 || o1 == 8 || o2 == 8 || o3 == 8 || o4 == 8 { return 0 }
        return o0 + o1 + o2 + o3 + o4 == 0 ? 2 : 1
    }

    /// The frame's uniforms, as the surface shader takes them.
    private func frameUniforms(vp: simd_float4x4, eye: SIMD3<Float>, atmo: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>),
                               tintMul: SIMD4<Float>, tintAdd: SIMD4<Float>, mirror: Bool) -> SurfaceUniforms {
        let live = atmo.4.z > 0.5                         // the open world sets the day, night and weather; otherwise midday, clear
        let sunMul = live ? SIMD3(atmo.0.x, atmo.0.y, atmo.0.z) : SIMD3<Float>(1, 1, 1), skyMul = live ? SIMD3(atmo.1.x, atmo.1.y, atmo.1.z) : SIMD3<Float>(1, 1, 1)
        let fogColour: SIMD3<Float> = live ? simd_max(SIMD3<Float>(atmo.2.x, atmo.2.y, atmo.2.z), SIMD3<Float>(repeating: 0)).squareRoot() : SIMD3<Float>(repeating: 0)
        let probeFlat: Float = GPUProbe.mode == 4 ? 1 : 0
        let sunCodeFlag: Float = sunDistance ? 1 : 0
        var u = SurfaceUniforms(vp: vp, eyeTime: SIMD4(eye, live ? atmo.3.w : (skyTexture != nil ? Float(CACurrentMediaTime().truncatingRemainder(dividingBy: 900)) : 0)), sun: SIMD4(sunTravels, exposure), sunIrr: SIMD4(sunIrradiance * sunMul, live ? atmo.0.w : 0.35),
                                skyMul: SIMD4(skyMul, live ? atmo.1.w : glowLevel), fog: SIMD4(fogColour, live ? atmo.2.w : 0), weather: SIMD4(live ? atmo.4.x : wetness, live ? atmo.4.y : 0, sunCodeFlag, probeFlat),
                                skyColour: SIMD4(skyRadiance, !mirror && surroundCube != nil ? 1 : 0), tintMul: tintMul, tintAdd: SIMD4(tintAdd.x, tintAdd.y, tintAdd.z, Float(featureMask)), skyMap: skyTexture != nil ? skyMap : .zero)
        u.cubeAt = SIMD4(cubeCentre, !mirror && roadRays != nil ? 1 : 0)
        if let al = Alive.shared, skyTexture != nil { u.alive = al.uniform }      // wind and cloud shadows (Alive.swift)
        return u
    }

    /// The tiles in reach (all of them: the road's mirror rays want those behind the camera too), those of them in view, nearest
    /// first (overlapping tile bounds can both contain the eye: their order is kept stable by name instead of depending on
    /// loading order), and every material's picture by its number.
    private func tilesInView(vp: simd_float4x4, eye: SIMD3<Float>, reach: Float, mirror: Bool) -> (inReach: [Tile], seen: [SeenTile], pictures: [MTLTexture?]) {
        lock.lock(); let inReach: [Tile] = tiles.values.filter { distance($0.info, eye) < reach }; let tex: [Int: MTLTexture] = textures; lock.unlock()
        var seen: [SeenTile] = []; seen.reserveCapacity(inReach.count)
        var nearCount = 0
        for t in inReach {
            let far: Float = distance(t.info, eye); if far < reach * 0.5 { nearCount += 1 }
            let v: Int = inView(t.info.lo, t.info.hi, vp); if v > 0 { seen.append((tile: t, far: far, whole: v == 2)) }
        }
        if !mirror { var wanted = 0; for i in infos where distance(i, eye) < reach * 0.5 { wanted += 1 }; if nearCount < wanted { framesMissingTiles += 1 } }
        seen.sort { $0.far == $1.far ? $0.tile.info.name < $1.tile.info.name : $0.far < $1.far }
        var pictures = [MTLTexture?](repeating: nil, count: materials.count)
        for (k, t) in tex where k >= 0 && k < pictures.count { pictures[k] = t }
        return (inReach, seen, pictures)
    }

    /// The road's mirror rays (launch flag -rt): the structures for the tiles near the eye, kept up to date once a frame.
    private func rayStructures(_ inReach: [Tile], eye: SIMD3<Float>) -> (whole: MTLAccelerationStructure?, parts: [MTLAccelerationStructure]) {
        guard let rr = roadRays else { return (nil, []) }
        let rayReach: Float = rr.reach; rr.update(inReach.filter { distance($0.info, eye) < rayReach }, cutOut: cutOutMaterials)
        let now = rr.current(); return (now.0, now.1)
    }

    /// What every encoder of a surface pass starts from.
    private func beginPass(_ enc: MTLRenderCommandEncoder, pipeline p: MTLRenderPipelineState, uniforms u: inout SurfaceUniforms, mirror: Bool,
                           rays: MTLAccelerationStructure?, rayParts: [MTLAccelerationStructure]) {
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        if let acc = rays {
            enc.setFragmentAccelerationStructure(acc, bufferIndex: 5)
            for part in rayParts { enc.useResource(part, usage: .read, stages: .fragment) }
        }
        enc.setVertexBytes(&u, length: MemoryLayout<SurfaceUniforms>.stride, index: 1); enc.setFragmentBytes(&u, length: MemoryLayout<SurfaceUniforms>.stride, index: 1)
        enc.setFragmentSamplerState(textureSampler, index: 0); enc.setFragmentSamplerState(lightSampler, index: 1); enc.setFragmentTexture(skyTexture ?? grey, index: 3)
        enc.setFragmentTexture(mirror ? noCube : (surroundCube ?? noCube), index: 4)
        enc.setFragmentTexture(detailForPass, index: 5)        // the scanned detail layers (a neutral one-texel layer until they arrive)
        if let b = materialUniforms { enc.setVertexBuffer(b, offset: 0, index: 2); enc.setFragmentBuffer(b, offset: 0, index: 2) }
    }

    /// The draws of a run of tiles: the solid surfaces (masked false) or the cut-out leaves (masked true).
    private func drawTiles(_ enc: MTLRenderCommandEncoder, _ list: ArraySlice<SeenTile>, masked: Bool, mirror: Bool, vp: simd_float4x4, pictures: [MTLTexture?], count: inout PassCount) {
        let rules: [DrawRule] = drawRules, stride: Int = SurfaceWorld.uniformStride, haveBuffer: Bool = materialUniforms != nil, cull: Bool = SurfaceWorld.cullDraws
        var lastPicture: MTLTexture? = nil
        for item in list {
            let t: Tile = item.tile, far: Float = item.far
            let test: Bool = cull && !item.whole && t.drawLo.count == t.draws.count
            var bound = false
            for k in 0..<t.draws.count {
                let d = t.draws[k]
                if d.count <= 0 || d.material < 0 || d.material >= rules.count { continue }
                let m: DrawRule = rules[d.material]
                if m.masked != masked { continue }
                let picture: MTLTexture? = pictures[d.material]
                if m.masked && picture == nil { continue }        // a leaf card whose picture has not arrived: nothing, not a grey board
                if m.kind == 1 && (skipFoliage || far > foliageReach || (m.small && (mirror || far > smallPlantReach))) { continue }
                if m.stones && (mirror || far > stoneReach) { continue }
                if m.lod == 1 && (mirror || far > treeReach) { continue }
                if m.lod == 2 && !mirror && far <= treeReach { continue }
                if test && inView(t.drawLo[k], t.drawHi[k], vp) == 0 { count.drawsOutOfView += 1; continue }
                if !bound { bound = true; enc.setVertexBuffer(t.vertices, offset: 0, index: 0); enc.setFragmentTexture(t.light, index: 1); enc.setFragmentTexture(t.sun, index: 2) }
                if haveBuffer {
                    let at: Int = (d.material * 2 + (t.sunRed ? 1 : 0)) * stride
                    enc.setVertexBufferOffset(at, index: 2); enc.setFragmentBufferOffset(at, index: 2)
                } else {
                    var mu = uniforms(of: materials[d.material], sunRed: t.sunRed)
                    enc.setVertexBytes(&mu, length: MemoryLayout<SurfaceMaterialUniforms>.stride, index: 2); enc.setFragmentBytes(&mu, length: MemoryLayout<SurfaceMaterialUniforms>.stride, index: 2)
                }
                let shown: MTLTexture = picture ?? grey
                if lastPicture !== shown { enc.setFragmentTexture(shown, index: 0); lastPicture = shown }
                enc.drawIndexedPrimitives(type: .triangle, indexCount: d.count, indexType: .uint32, indexBuffer: t.indices, indexBufferOffset: d.first * 4)
                count.draws += 1; count.triangles += d.count / 3
            }
        }
    }

    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, format: MTLPixelFormat,
                atmo: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>), tintMul: SIMD4<Float>, tintAdd: SIMD4<Float>, mirrorReach: Float? = nil) throws {
        // mirrorReach: a side view for something's reflections (the car's surroundings): only that far, no small plants or stones, and
        // the frame's own counts are left alone
        let t0 = CACurrentMediaTime()
        let mirror = mirrorReach != nil, reach = mirrorReach ?? self.reach
        prepareDrawTables()
        var u = frameUniforms(vp: vp, eye: eye, atmo: atmo, tintMul: tintMul, tintAdd: tintAdd, mirror: mirror)
        let view = tilesInView(vp: vp, eye: eye, reach: reach, mirror: mirror)
        var rays: (whole: MTLAccelerationStructure?, parts: [MTLAccelerationStructure]) = (nil, [])
        if !mirror { rays = rayStructures(view.inReach, eye: eye) }
        let rt: Bool = rays.whole != nil; if !mirror { raysTraced = rt }
        let solid = try pipeline(format, masked: false, rays: rt), leaves = try pipeline(format, masked: true, rays: rt)
        var count = PassCount(); count.tiles = view.seen.count
        // solid surfaces first, near to far, then the cut-out leaves (the GPU's hidden-surface removal stays on for the first pass)
        beginPass(enc, pipeline: solid, uniforms: &u, mirror: mirror, rays: rays.whole, rayParts: rays.parts)
        drawTiles(enc, view.seen[...], masked: false, mirror: mirror, vp: vp, pictures: view.pictures, count: &count)
        enc.setRenderPipelineState(leaves)
        drawTiles(enc, view.seen[...], masked: true, mirror: mirror, vp: vp, pictures: view.pictures, count: &count)
        count.cpuMs = (CACurrentMediaTime() - t0) * 1000
        if mirror { lastMirrorPass = count } else { lastPass = count; lastTiles = count.tiles; lastTriangles = count.triangles }
    }

    /// The frame's own pass through several encoders at once (-encode-threads N): the tiles, nearest first, are cut into N runs
    /// of about as many draws each, and each run is encoded on a thread of its own into a child of `par`. The children are made
    /// in the order the single encoder would have drawn (the solid runs, then the leaf runs), so the picture is the same; only
    /// the CPU's time to say it is spread over cores. The caller makes one more child after this for what is drawn over the level.
    func encodeParallel(_ par: MTLParallelRenderCommandEncoder, threads: Int, vp: simd_float4x4, eye: SIMD3<Float>, format: MTLPixelFormat,
                        atmo: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>), tintMul: SIMD4<Float>, tintAdd: SIMD4<Float>) throws {
        let t0 = CACurrentMediaTime()
        prepareDrawTables()
        var u = frameUniforms(vp: vp, eye: eye, atmo: atmo, tintMul: tintMul, tintAdd: tintAdd, mirror: false)
        let view = tilesInView(vp: vp, eye: eye, reach: self.reach, mirror: false)
        let rays = rayStructures(view.inReach, eye: eye)
        let rt: Bool = rays.whole != nil; raysTraced = rt
        let solid = try pipeline(format, masked: false, rays: rt), leaves = try pipeline(format, masked: true, rays: rt)
        let seen: [SeenTile] = view.seen, pictures: [MTLTexture?] = view.pictures
        // runs of about as many draws each
        let n: Int = max(1, min(threads, 8, max(1, seen.count)))
        var total = 0; for s in seen { total += s.tile.draws.count }
        var cuts: [Int] = [0]; var acc = 0
        for (i, s) in seen.enumerated() { acc += s.tile.draws.count; if cuts.count < n && acc * n >= total * cuts.count && i + 1 < seen.count { cuts.append(i + 1) } }
        cuts.append(seen.count)
        let runs: Int = cuts.count - 1
        var encoders: [MTLRenderCommandEncoder] = []
        for pass in 0..<2 {
            for _ in 0..<runs {
                guard let e = par.makeRenderCommandEncoder() else { for made in encoders { made.endEncoding() }; throw PackError(description: "surface level: no encoder for a run of tiles") }
                beginPass(e, pipeline: pass == 0 ? solid : leaves, uniforms: &u, mirror: false, rays: rays.whole, rayParts: rays.parts); encoders.append(e)
            }
        }
        let counts = UnsafeMutablePointer<PassCount>.allocate(capacity: runs * 2); counts.initialize(repeating: PassCount(), count: runs * 2)
        defer { counts.deinitialize(count: runs * 2); counts.deallocate() }
        let list: [MTLRenderCommandEncoder] = encoders, bounds: [Int] = cuts
        DispatchQueue.concurrentPerform(iterations: runs * 2) { j in
            let r: Int = j % runs; var c = PassCount()
            self.drawTiles(list[j], seen[bounds[r]..<bounds[r + 1]], masked: j >= runs, mirror: false, vp: vp, pictures: pictures, count: &c)
            list[j].endEncoding(); counts[j] = c
        }
        var count = PassCount(); count.tiles = seen.count
        for j in 0..<(runs * 2) { count.draws += counts[j].draws; count.triangles += counts[j].triangles; count.drawsOutOfView += counts[j].drawsOutOfView }
        count.cpuMs = (CACurrentMediaTime() - t0) * 1000
        lastPass = count; lastTiles = count.tiles; lastTriangles = count.triangles
    }

    /// Megabytes the level holds right now: its pictures and its tiles on the GPU, the tiles' copies on the CPU, and how many of
    /// the pictures are in the GPU's own compressed blocks.
    var memoryMB: (pictures: Double, tilesGPU: Double, tilesCPU: Double, compressedPictures: Int) {
        lock.lock(); defer { lock.unlock() }
        var seenPictures = Set<ObjectIdentifier>(); var pic = 0, packed = 0
        for (_, t) in textures where seenPictures.insert(ObjectIdentifier(t)).inserted {
            pic += t.allocatedSize
            if t.pixelFormat != .rgba8Unorm_srgb && t.pixelFormat != .rgba8Unorm && t.pixelFormat != .bgra8Unorm_srgb && t.pixelFormat != .bgra8Unorm { packed += 1 }
        }
        var g = 0, c = 0; for (_, t) in tiles { g += t.gpuBytes; c += t.cpuBytes }
        return (Double(pic) / 1_048_576, Double(g) / 1_048_576, Double(c) / 1_048_576, packed)
    }

    // MARK: collisions (free walking) and light for the live characters

    /// Nearest hit of the segment o + d*t (d of unit length), 0 < t < maxT, against the level's triangles in loaded tiles.
    func cast(_ o: SIMD3<Float>, _ d: SIMD3<Float>, maxT: Float) -> Float? {
        if let g = fixed { return g.down(o, maxT: maxT) }
        let e = o + d * maxT; let lo = simd_min(o, e), hi = simd_max(o, e)
        lock.lock(); let near = tiles.values.filter { $0.info.lo.x <= hi.x + 1 && $0.info.hi.x >= lo.x - 1 && $0.info.lo.y <= hi.y + 1 && $0.info.hi.y >= lo.y - 1 }; lock.unlock()
        var best = maxT; var hit = false
        let i0 = Int((lo.x / SurfaceWorld.cell).rounded(.down)), i1 = Int((hi.x / SurfaceWorld.cell).rounded(.down)), j0 = Int((lo.y / SurfaceWorld.cell).rounded(.down)), j1 = Int((hi.y / SurfaceWorld.cell).rounded(.down))
        guard (i1 - i0 + 1) * (j1 - j0 + 1) <= 400 else { return nil }
        for t in near {
            for j in j0...j1 { for i in i0...i1 {
                guard let list = t.buckets[(i &* 73_856_093) ^ (j &* 19_349_663)] else { continue }
                for k in list {
                    let a = t.positions[Int(t.triangles[Int(k) * 3])], b = t.positions[Int(t.triangles[Int(k) * 3 + 1])], c = t.positions[Int(t.triangles[Int(k) * 3 + 2])]
                    let e1 = b - a, e2 = c - a, p = simd_cross(d, e2), det = simd_dot(e1, p)
                    if abs(det) < 1e-7 { continue }
                    let inv = 1 / det, s = o - a, uu = simd_dot(s, p) * inv; if uu < 0 || uu > 1 { continue }
                    let q = simd_cross(s, e1), vv = simd_dot(d, q) * inv; if vv < 0 || uu + vv > 1 { continue }
                    let tt = simd_dot(e2, q) * inv; if tt > 0.01 && tt < best { best = tt; hit = true }
                }
            } }
        }
        return hit ? best : nil
    }

    /// True when every tile around p is on the GPU (walking is held still at a tile's edge until the next tile has arrived).
    func ready(at p: SIMD3<Float>) -> Bool {
        if fixed != nil { return true }
        lock.lock(); defer { lock.unlock() }
        let here = infos.filter { p.x >= $0.lo.x - 40 && p.x <= $0.hi.x + 40 && p.y >= $0.lo.y - 40 && p.y <= $0.hi.y + 40 }
        return here.allSatisfy { tiles[$0.name] != nil }
    }

    /// Sun reach (x) and sky light (y, 1 = open sky) at p from the nearest light probe within 3 m; nil where there is none.
    func light(at p: SIMD3<Float>) -> SIMD2<Float>? {
        if fixed != nil { return nil }                       // (this level stores no probes past 1.66 km from its origin, so there never were any on this road)
        lock.lock(); let list = tiles.values.filter { p.x >= $0.info.lo.x - 120 && p.x <= $0.info.hi.x + 120 && p.y >= $0.info.lo.y - 120 && p.y <= $0.info.hi.y + 120 }; let sky = openSky; lock.unlock()
        var best: Float = 120 * 120; var out: SIMD2<Float>?
        let ci = Int((p.x / 80).rounded(.down)), cj = Int((p.y / 80).rounded(.down))
        for t in list {
            for j in (cj - 1)...(cj + 1) { for i in (ci - 1)...(ci + 1) {
                for k in t.probeGrid[(i &* 73_856_093) ^ (j &* 19_349_663)] ?? [] {
                    let q = t.probePlaces[k]; let dx = q.x - p.x, dy = q.y - p.y, dz = q.z - p.z, dd = dx * dx + dy * dy
                    if dd < best, abs(dz) < 120 { best = dd; out = SIMD2(q.w, sky > 0 ? min(max(t.probeSky[k] / sky, 0.05), 1.2) : 1) }
                }
            } }
        }
        return out
    }

    var loadedTileCount: Int { lock.lock(); defer { lock.unlock() }; return tiles.count }
    var loadedMaterialCount: Int { lock.lock(); defer { lock.unlock() }; return textures.count }
    var uniqueMaterialTextureCount: Int { lock.lock(); defer { lock.unlock() }; return Set(textures.values.map { ObjectIdentifier($0) }).count }
    var materialLoadErrors: Int { lock.lock(); defer { lock.unlock() }; return badMaterials.count }
    var assetLoadErrors: Int { lock.lock(); defer { lock.unlock() }; return badTiles.count + badMaterials.count }
}

// MARK: - Contact shadows under the live people, animals and carts

/// A soft dark patch on the ground under each live character, pushed away from the sun by its height and as dark as the sun
/// is strong where it stands. Drawn after the level and before the characters, against the level's depth.
final class ContactShadows {
    struct Instance { var centre: SIMD4<Float>; var size: SIMD4<Float> }     // x y z yaw(rad); half length, half width, strength, height
    struct Uniforms { var vp: simd_float4x4; var sun: SIMD4<Float> }
    static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct BI { float4 centre; float4 size; };
    struct BU { float4x4 vp; float4 sun; };
    struct BV { float4 position [[position]]; float2 q; float s; };
    vertex BV b_vert(uint vid [[vertex_id]], uint iid [[instance_id]], const device BI *inst [[buffer(0)]], constant BU &u [[buffer(1)]]) {
        const float2 corners[6] = { float2(-1, -1), float2(1, -1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(-1, 1) };
        BI b = inst[iid]; float2 q = corners[vid]; float c = cos(b.centre.w), s = sin(b.centre.w);
        float2 off = float2(q.x * b.size.x * c - q.y * b.size.y * s, q.x * b.size.x * s + q.y * b.size.y * c);
        float2 away = u.sun.xy / max(-u.sun.z, 0.35) * b.size.w;
        BV o; o.position = u.vp * float4(b.centre.xy + off + away, b.centre.z + 1.5, 1.0); o.q = q; o.s = b.size.z; return o;
    }
    fragment float4 b_frag(BV in [[stage_in]]) { float r = length(in.q); return float4(0.0, 0.0, 0.0, in.s * (1.0 - smoothstep(0.45, 1.0, r))); }
    """
    let device: MTLDevice; private let library: MTLLibrary; private var pipelines: [UInt: MTLRenderPipelineState] = [:]; private let depthState: MTLDepthStencilState
    private var rings: [MTLBuffer] = []; private var ring = 0; let capacity = 2048

    init?(device: MTLDevice) {
        self.device = device
        guard let lib = try? device.makeLibrary(source: ContactShadows.source, options: nil) else { return nil }
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .lessEqual; dd.isDepthWriteEnabled = false
        guard let ds = device.makeDepthStencilState(descriptor: dd) else { return nil }
        library = lib; depthState = ds
        for _ in 0..<6 { guard let b = device.makeBuffer(length: capacity * MemoryLayout<Instance>.stride, options: .storageModeShared) else { return nil }; rings.append(b) }      // 3 frames in flight x 2 uses
    }

    private func pipeline(_ format: MTLPixelFormat) throws -> MTLRenderPipelineState {
        if let p = pipelines[format.rawValue] { return p }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = library.makeFunction(name: "b_vert"); d.fragmentFunction = library.makeFunction(name: "b_frag")
        d.colorAttachments[0].pixelFormat = format; d.depthAttachmentPixelFormat = .depth32Float
        let a = d.colorAttachments[0]!; a.isBlendingEnabled = true
        a.sourceRGBBlendFactor = .zero; a.destinationRGBBlendFactor = .oneMinusSourceAlpha; a.sourceAlphaBlendFactor = .zero; a.destinationAlphaBlendFactor = .one
        let p = try device.makeRenderPipelineState(descriptor: d); pipelines[format.rawValue] = p; return p
    }

    /// sunStrength: how bright the sun is now (0 at night, in a storm low); light(p).x: how much sun reaches p.
    func encode(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, sunTravels: SIMD3<Float>, sunStrength: Float, draws: [PGDraw], light: (SIMD3<Float>) -> SIMD2<Float>, format: MTLPixelFormat) {
        guard sunStrength > 0.02, !draws.isEmpty, let p = try? pipeline(format) else { return }
        ring = (ring + 1) % rings.count; let buf = rings[ring]; let out = buf.contents().bindMemory(to: Instance.self, capacity: capacity); var n = 0
        for d in draws where n < capacity {
            let pos = SIMD3<Float>(d.x, d.y, d.z); if simd_length(pos - eye) > 2400 { continue }
            var half = SIMD2<Float>(15, 11), height: Float = 34
            switch d.kind {
            case Int32(PG_HUMAN): if d.clip == Int32(PG_CLIP_DEATH) { half = SIMD2(34, 14); height = 6 }
            case Int32(PG_ANIMAL): half = SIMD2(26, 11); height = 18
            case Int32(PG_CAR): half = SIMD2(95, 44); height = 30
            default: continue
            }
            let strength = min(0.55, 0.55 * sunStrength * light(pos + SIMD3(0, 0, 40)).x)
            if strength < 0.02 { continue }
            out[n] = Instance(centre: SIMD4(pos, d.yaw * .pi / 180), size: SIMD4(half.x, half.y, strength, height)); n += 1
        }
        guard n > 0 else { return }
        var u = Uniforms(vp: vp, sun: SIMD4(sunTravels, 0))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        enc.setVertexBuffer(buf, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 1)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: n)
    }

    /// Lasting marks the play leaves on the world (scorched ground where fire burned): x, y, ground z, radius; w of strength.
    func encodeMarks(_ enc: MTLRenderCommandEncoder, vp: simd_float4x4, eye: SIMD3<Float>, marks: [(place: SIMD4<Float>, strength: Float)], format: MTLPixelFormat) {
        guard !marks.isEmpty, let p = try? pipeline(format) else { return }
        ring = (ring + 1) % rings.count; let buf = rings[ring]; let out = buf.contents().bindMemory(to: Instance.self, capacity: capacity); var n = 0
        for m in marks where n < capacity && simd_length(SIMD3(m.place.x, m.place.y, m.place.z) - eye) < 4000 {
            out[n] = Instance(centre: SIMD4(m.place.x, m.place.y, m.place.z, 0), size: SIMD4(m.place.w, m.place.w, m.strength, 0)); n += 1
        }
        guard n > 0 else { return }
        var u = Uniforms(vp: vp, sun: SIMD4(0, 0, -1, 0))
        enc.setRenderPipelineState(p); enc.setDepthStencilState(depthState); enc.setCullMode(.none)
        enc.setVertexBuffer(buf, offset: 0, index: 0); enc.setVertexBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 1)
        enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: n)
    }
}

// MARK: - Game controllers (Xbox, PlayStation, MFi): move, look, sprint, jump

enum GamePad {
    struct State { var move: SIMD2<Float>; var look: SIMD2<Float>; var sprint: Bool; var jump: Bool }
    static func poll() -> State? {
        guard let p = GCController.current?.extendedGamepad ?? GCController.controllers().first?.extendedGamepad else { return nil }
        func dz(_ v: Float) -> Float { abs(v) < 0.12 ? 0 : (v - (v > 0 ? 0.12 : -0.12)) / 0.88 }
        return State(move: SIMD2(dz(p.leftThumbstick.xAxis.value), dz(p.leftThumbstick.yAxis.value)),
                     look: SIMD2(dz(p.rightThumbstick.xAxis.value), dz(p.rightThumbstick.yAxis.value)),
                     sprint: (p.leftThumbstickButton?.isPressed ?? false) || p.leftTrigger.value > 0.5, jump: p.buttonA.isPressed)
    }
}

// MARK: - Saves: on the phone and in Telegram (Saved Messages), so play goes on from another phone signed in to the same account

struct SaveGame: Codable {
    var game: String; var eye: [Float]; var yaw: Float; var pitch: Float; var playSeconds: Double; var savedAt: Double
    var marks: [[Float]]? = nil
    // Optional fields keep older camera-only saves readable. New saves carry
    // the shared world's state, not original GTA save data.
    var revision: Int? = nil
    var worldState: Data? = nil
    var worldSHA256: String? = nil
    var verticalVelocity: Float? = nil
    var onGround: Bool? = nil
    var safeEye: [Float]? = nil

    func validate(for expectedGame: String) throws {
        func require(_ ok: Bool) throws { if !ok { throw PackError(description: "invalid or mismatched game save") } }
        func point(_ p: [Float]) -> Bool { p.count == 3 && p.allSatisfy { $0.isFinite && abs($0) <= 1e7 } }
        try require(SaveStore.validName(game) && game == expectedGame && point(eye))
        try require(yaw.isFinite && abs(yaw) <= 1e6 && pitch.isFinite && abs(pitch) <= .pi / 2)
        try require(playSeconds.isFinite && playSeconds >= 0 && playSeconds <= 1e9 && savedAt.isFinite && savedAt > 0 && savedAt < 1e12)
        try require((marks?.count ?? 0) <= 4096)
        for m in marks ?? [] { try require(m.count == 5 && m.allSatisfy { $0.isFinite && abs($0) <= 1e7 } && m[3] >= 0 && m[4] >= 0) }
        if let p = safeEye { try require(point(p)) }
        if let v = verticalVelocity { try require(v.isFinite && abs(v) <= 100000) }
        if let state = worldState {
            try require(revision == 1 && !state.isEmpty && state.count <= 2 * 1024 * 1024)
            try require(worldSHA256 == SHA256.hash(data: state).map { String(format: "%02x", $0) }.joined())
        } else { try require(revision == nil && worldSHA256 == nil) }
    }
}

enum SaveStore {
    static let maximumBytes = 4 * 1024 * 1024
    static var folder: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("saves", isDirectory: true) }
    static func validName(_ game: String) -> Bool {
        !game.isEmpty && game.utf8.count <= 128 && game.utf8.allSatisfy { (48...57).contains($0) || (65...90).contains($0) || (97...122).contains($0) || $0 == 45 || $0 == 95 }
    }
    static func decode(_ data: Data, game: String) throws -> SaveGame {
        guard data.count <= maximumBytes else { throw PackError(description: "save exceeds size limit") }
        let s = try JSONDecoder().decode(SaveGame.self, from: data); try s.validate(for: game); return s
    }
    static func read(_ url: URL, game: String) throws -> SaveGame {
        let f = try FileHandle(forReadingFrom: url); defer { try? f.close() }
        return try decode(f.read(upToCount: maximumBytes + 1) ?? Data(), game: game)
    }
    static func local(_ game: String) -> SaveGame? {
        guard validName(game) else { return nil }
        return try? read(folder.appendingPathComponent(game + ".json"), game: game)
    }
    /// Atomic local save first; failed Telegram uploads retain their copy.
    /// Cloud delivery is reported separately from local persistence.
    static func write(_ s: SaveGame, toTelegram: Bool) throws {
        try s.validate(for: s.game)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let d = try JSONEncoder().encode(s)
        guard d.count <= maximumBytes else { throw PackError(description: "save exceeds size limit") }
        let localURL = folder.appendingPathComponent(s.game + ".json")
        if FileManager.default.fileExists(atPath: localURL.path) {
            let current = try read(localURL, game: s.game)
            if current.savedAt > s.savedAt { throw PackError(description: "refusing to replace a newer save") }
        }
        try d.write(to: localURL, options: .atomic)
        if toTelegram {
            let stamp = String(format: "%.6f", locale: Locale(identifier: "en_US_POSIX"), s.savedAt)
            let copy = folder.appendingPathComponent("\(s.game)-\(stamp).json")
            try d.write(to: copy, options: .atomic)
            TelegramLink.shared.uploadOne(file: copy, name: "\(s.game).save/\(stamp).json") { ok in
                if ok { try? FileManager.default.removeItem(at: copy) }
                NSLog("CELLS SAVE telegram=%@ game=%@", ok ? "confirmed" : "failed; local copy retained", s.game)
            }
        }
    }
    static func newest(_ game: String, completion: @escaping (Result<SaveGame?, Error>) -> Void) {
        guard validName(game) else { completion(.failure(PackError(description: "invalid save game name"))); return }
        let localURL = folder.appendingPathComponent(game + ".json")
        var mine: SaveGame?
        do { if FileManager.default.fileExists(atPath: localURL.path) { mine = try read(localURL, game: game) } }
        catch { completion(.failure(error)); return } // never silently overwrite damaged local progress
        let prefix = game + ".save/"
        func timestamp(_ name: String) -> Double? {
            guard name.hasPrefix(prefix), name.hasSuffix(".json"), let n = Double(name.dropFirst(prefix.count).dropLast(5)), n.isFinite, n > 0, n < 1e12 else { return nil }; return n
        }
        let remote = TelegramLink.shared.index.keys.compactMap { n -> (String, Double)? in timestamp(n).map { (n, $0) } }.max { $0.1 < $1.1 }
        guard let entry = remote, entry.1 > (mine?.savedAt ?? 0) + 0.000001 else { completion(.success(mine)); return }
        TelegramLink.shared.fetch(name: entry.0) { url in
            let result: Result<SaveGame?, Error>
            do {
                guard let url = url else { throw PackError(description: "newer Telegram save could not be downloaded") }
                let s = try read(url, game: game)
                guard abs(s.savedAt - entry.1) < 1.000001 else { throw PackError(description: "Telegram save timestamp mismatch") }
                result = .success(s)
            } catch { result = .failure(error) }
            DispatchQueue.main.async { completion(result) }
        }
    }
}

/// SALTLINE -msaa N: the scene drawn with N samples a pixel (edges and leaves smooth; MetalFX's spatial scaler expects an
/// anti-aliased frame), resolved before it is sharpened up. Every pipeline that draws into that pass uses this count.
enum RenderSamples {
    static let count: Int = {
        let a = LaunchArgs.all
        guard a.contains("-drive"), let i = a.lastIndex(of: "-msaa"), i + 1 < a.count, let n = Int(a[i + 1]), n == 2 || n == 4 else { return 1 }
        return n
    }()
}

// MARK: - MetalFX: the frame drawn at a lower resolution and sharpened up to the screen's

final class Upscaler {
    let device: MTLDevice; let scale: Float
    private var scaler: MTLFXSpatialScaler?; private var colour: MTLTexture?; private var depth: MTLTexture?; private var output: MTLTexture?; private var msaa: MTLTexture?
    private var size = (0, 0, 0, 0); private var copyPipelines: [UInt: MTLRenderPipelineState] = [:]; private let library: MTLLibrary?
    private var failed = false
    /// SALTLINE: bloom, vignette and grain in the copy to the screen (off for everything else).
    var post = false
    /// 0 to 1: motion blur at the picture's edges (speed).
    var motionBlur: Float = 0
    /// Where the sun is on the screen (0-1 across and down); far off the screen when it is behind the camera. Shafts of light spread from it.
    var sunUV = SIMD2<Float>(-10, -10)
    /// How much of a small camera's lens the picture shows (0 none, 1 the dash camera): bent lines, colour fringes, a darker rim, more bloom and grain.
    var lens: Float = 0
    /// The level is lit by a daylight sky: the picture is graded as a mid-day photograph (no golden-hour cast).
    var dayLight = false
    /// Edges smoothed in the finished picture (-no-aa turns it off).
    var smoothEdges = !LaunchArgs.all.contains("-no-aa")
    private var bloom: [MTLTexture] = []; private var postPipes: [String: MTLRenderPipelineState] = [:]; private var frameNo: Float = 0
    static let copySource = """
    #include <metal_stdlib>
    using namespace metal;
    struct CV { float4 position [[position]]; float2 uv; };
    vertex CV c_vert(uint vid [[vertex_id]]) { float2 p = float2((vid << 1) & 2, vid & 2); CV o; o.position = float4(p * 2.0 - 1.0, 0.0, 1.0); o.uv = float2(p.x, 1.0 - p.y); return o; }
    fragment float4 c_frag(CV in [[stage_in]], texture2d<float> t [[texture(0)]]) { constexpr sampler s(filter::linear, address::clamp_to_edge); return t.sample(s, in.uv); }
    // SALTLINE's camera: the light that spills round bright things (sun, glitter on the sea, lamps), a soft vignette, fine grain
    fragment float4 bd_frag(CV in [[stage_in]], texture2d<float> t [[texture(0)]], constant float4 &k [[buffer(0)]]) {
        constexpr sampler s(filter::linear, address::clamp_to_edge); float2 o = k.xy;
        float3 c = (t.sample(s, in.uv + float2(-o.x, -o.y)).rgb + t.sample(s, in.uv + float2(o.x, -o.y)).rgb + t.sample(s, in.uv + float2(-o.x, o.y)).rgb + t.sample(s, in.uv + float2(o.x, o.y)).rgb) * 0.25;
        if (k.z > 0.5) { float l = max(c.r, max(c.g, c.b)); float w = saturate((l - 0.66) / 0.34); c *= w * w; }
        return float4(c, 1.0);
    }
    fragment float4 bb_frag(CV in [[stage_in]], texture2d<float> t [[texture(0)]], constant float4 &k [[buffer(0)]]) {
        constexpr sampler s(filter::linear, address::clamp_to_edge); float2 d = k.xy;
        float3 c = t.sample(s, in.uv).rgb * 0.2270270270;
        c += (t.sample(s, in.uv + d * 1.3846153846).rgb + t.sample(s, in.uv - d * 1.3846153846).rgb) * 0.3162162162;
        c += (t.sample(s, in.uv + d * 3.2307692308).rgb + t.sample(s, in.uv - d * 3.2307692308).rgb) * 0.0702702703;
        return float4(c, 1.0);
    }
    struct PK { float4 a; float4 b; };                 // a: frame, speed blur, the sun on the screen; b: how much of a small camera's lens (the dash camera), 1 to smooth edges
    // Edges smoothed in the finished picture (after Lottes' FXAA, the short form): where a pixel and its diagonal neighbours differ
    // enough to be an edge, the colour is taken along the edge's own direction. Stair-steps on rails, lines, trunks and leaves go;
    // flat areas and fine texture are left as they are.
    static float3 smoothEdges(texture2d<float> t, sampler s, float2 uv) {
        float2 px = 1.0 / float2(t.get_width(), t.get_height()); const float3 W = float3(0.299, 0.587, 0.114);
        float3 m = t.sample(s, uv).rgb;
        float3 nw = t.sample(s, uv + float2(-0.5, -0.5) * px).rgb, ne = t.sample(s, uv + float2(0.5, -0.5) * px).rgb;
        float3 sw = t.sample(s, uv + float2(-0.5, 0.5) * px).rgb, se = t.sample(s, uv + float2(0.5, 0.5) * px).rgb;
        float lm = dot(m, W), lnw = dot(nw, W), lne = dot(ne, W), lsw = dot(sw, W), lse = dot(se, W);
        float lo = min(lm, min(min(lnw, lne), min(lsw, lse))), hi = max(lm, max(max(lnw, lne), max(lsw, lse)));
        if (hi - lo < max(0.03, hi * 0.11)) return m;
        float2 dir = float2(-((lnw + lne) - (lsw + lse)), (lnw + lsw) - (lne + lse));
        float shrink = 1.0 / (min(abs(dir.x), abs(dir.y)) + max((lnw + lne + lsw + lse) * 0.03, 0.0078));
        dir = clamp(dir * shrink, float2(-8.0), float2(8.0)) * px;
        float3 a = 0.5 * (t.sample(s, uv + dir * (1.0 / 3.0 - 0.5)).rgb + t.sample(s, uv + dir * (2.0 / 3.0 - 0.5)).rgb);
        float3 b = a * 0.5 + 0.25 * (t.sample(s, uv - dir * 0.5).rgb + t.sample(s, uv + dir * 0.5).rgb);
        float lb = dot(b, W); return (lb < lo || lb > hi) ? a : b;
    }
    fragment float4 p_frag(CV in [[stage_in]], texture2d<float> t [[texture(0)]], texture2d<float> b1 [[texture(1)]], texture2d<float> b2 [[texture(2)]], constant PK &kk [[buffer(0)]]) {
        constexpr sampler s(filter::linear, address::clamp_to_edge);
        float4 k = kk.a; float lens = kk.b.x; float day = kk.b.z; float2 uv = in.uv;
        // a small wide lens bends straight lines outward toward the corners, and splits colours a little at the edges
        float2 d0 = in.uv - 0.5; float2 da0 = d0 * float2(1.0, 0.46); float r2 = dot(da0, da0) * 3.3;       // about 1 in the corners
        if (lens > 0.0) uv = 0.5 + d0 * (1.0 + 0.15 * lens * r2) / (1.0 + 0.15 * lens);
        float3 c = kk.b.y > 0.5 ? smoothEdges(t, s, uv) : t.sample(s, uv).rgb;
        if (lens > 0.0) { float2 fr = (uv - 0.5) * (0.004 * lens * r2); c.r = t.sample(s, uv + fr).r; c.b = t.sample(s, uv - fr).b; }
        // speed: the edges of the picture streak toward the point the car is heading for (the middle stays sharp)
        float2 dir = uv - float2(0.5, 0.47); float amt = k.y * smoothstep(0.3, 0.72, length(dir)) * 0.022;
        if (amt > 0.0006) { float3 acc = c; for (int i = 1; i <= 4; i++) acc += t.sample(s, uv - dir * amt * float(i)).rgb; c = acc * 0.2; }
        float3 g = (b1.sample(s, uv).rgb * 0.5 + b2.sample(s, uv).rgb * 0.65) * (1.0 + 0.35 * lens) * mix(1.0, 0.4, day);          // (a small sensor blooms more round the bright sky; at mid-day the whole sky is bright: less of it, or the clouds wash out and a haze lies over the palms)
        c = saturate(c);                                                          // (above 1 the S-curve below folds colours over: cyan sparks)
        c = 1.0 - (1.0 - c) * (1.0 - saturate(g * 0.85));                        // screen blend: the glow never clips
        if (k.z > -1.0) {       // shafts from the low sun, through the palms and the damp air: the glow smeared along lines from the sun
            float2 dv = uv - k.zw; float2 da = dv * float2(2.17, 1.0); float fall = exp(-dot(da, da) * 2.4);
            if (fall > 0.03) {
                float3 ray = float3(0.0);
                for (int i = 1; i <= 8; i++) ray += b1.sample(s, uv - dv * (float(i) * 0.09), level(0.0)).rgb * (1.0 - float(i) * 0.1);
                c = min(c + ray * (0.07 * fall) * mix(float3(1.0, 0.8, 0.55), float3(0.4, 0.4, 0.38), day), float3(1.0));
            }
            // the lens itself: a soft glare round the sun and a faint streak across it, as much as the sun shows (none when a palm hides it)
            float shows = saturate(dot(b2.sample(s, k.zw).rgb, float3(0.5)));
            float glare = exp(-dot(da, da) * 38.0) * 0.1 + exp(-abs(dv.y) * 150.0) * exp(-abs(dv.x) * 2.8) * 0.13;
            c = min(c + glare * shows * mix(float3(1.0, 0.74, 0.44), float3(0.5, 0.5, 0.48), day), float3(1.0));
        }
        // a film-like grade: a gentle S-curve, warm highlights and cool shadows (golden hour), a touch more colour
        float L = dot(c, float3(0.2126, 0.7152, 0.0722));
        // (daylight: what a camera records at mid-day: a lighter curve, no colour cast, no added colour)
        c = mix(c, c * c * (3.0 - 2.0 * c), mix(0.42, 0.1, day));          // (mid-day: shade must keep its detail; the level's own curve has contrast enough)
        c *= mix(mix(float3(0.93, 0.98, 1.07), float3(1.1, 1.0, 0.84), smoothstep(0.04, 0.5, L)), float3(1.0), day);
        c = mix(float3(dot(c, float3(0.2126, 0.7152, 0.0722))), c, mix(1.06, 1.0, day));
        float2 q = in.uv - 0.5; c *= 1.0 - dot(q, q) * (mix(0.5, 0.3, day) + 0.45 * lens);
        float n = fract(sin(dot(in.position.xy + k.x, float2(12.9898, 78.233))) * 43758.5453) - 0.5; c += n * ((1.6 + 2.2 * lens) / 255.0);
        return float4(c, 1.0);
    }
    """
    /// direct: no MetalFX; the frame is drawn at the drawable's own size (the display scales it to the screen) and only the camera
    /// pass (bloom, grade) runs on it: the cheapest full frame (SALTLINE -no-metalfx).
    let direct: Bool
    init(device: MTLDevice, scale: Float, direct: Bool = false) {
        self.device = device; self.direct = direct; self.scale = direct ? 1 : min(max(scale, 0.4), 1); library = try? device.makeLibrary(source: Upscaler.copySource, options: nil)
    }
    var inputSize: (Int, Int) { (size.0, size.1) }
    var active: Bool { (scaler != nil || (direct && colour != nil)) && !failed }

    /// The offscreen pass at the lower resolution for a screen of (width, height); nil if MetalFX cannot be used here.
    func scenePass(width: Int, height: Int, format: MTLPixelFormat, clear: MTLClearColor) -> MTLRenderPassDescriptor? {
        guard !failed, library != nil, direct || MTLFXSpatialScalerDescriptor.supportsDevice(device) else { return nil }
        let iw = max(16, Int(Float(width) * scale)), ih = max(16, Int(Float(height) * scale))
        if direct, size != (iw, ih, width, height) || colour == nil {
            let cd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: iw, height: ih, mipmapped: false); cd.storageMode = .private; cd.usage = [.renderTarget, .shaderRead]
            let dd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: iw, height: ih, mipmapped: false); dd.storageMode = .memoryless; dd.usage = .renderTarget
            let n = RenderSamples.count; msaa = nil
            if n > 1 {      // smooth edges at full resolution: the samples stay in tile memory, the resolved frame is written out
                dd.textureType = .type2DMultisample; dd.sampleCount = n
                let md = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: iw, height: ih, mipmapped: false)
                md.textureType = .type2DMultisample; md.sampleCount = n; md.storageMode = .memoryless; md.usage = .renderTarget
                msaa = device.makeTexture(descriptor: md); if msaa == nil { failed = true; return nil }
            }
            guard let c = device.makeTexture(descriptor: cd), let d = device.makeTexture(descriptor: dd) else { failed = true; return nil }
            colour = c; depth = d; output = c; size = (iw, ih, width, height)
            NSLog("CELLS DIRECT frame %lldx%lld (no MetalFX)", Int64(iw), Int64(ih))
        }
        if !direct, size != (iw, ih, width, height) || scaler == nil {
            let sd = MTLFXSpatialScalerDescriptor(); sd.inputWidth = iw; sd.inputHeight = ih; sd.outputWidth = width; sd.outputHeight = height
            sd.colorTextureFormat = format; sd.outputTextureFormat = format; sd.colorProcessingMode = .perceptual
            guard let s = sd.makeSpatialScaler(device: device) else { failed = true; NSLog("CELLS METALFX unavailable"); return nil }
            let cd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: iw, height: ih, mipmapped: false); cd.storageMode = .private; cd.usage = [s.colorTextureUsage, .renderTarget]
            let dd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: iw, height: ih, mipmapped: false); dd.storageMode = .private; dd.usage = .renderTarget
            let n = RenderSamples.count; msaa = nil
            if n > 1 {      // samples live only in the GPU's tile memory; only the resolved frame is written out
                dd.textureType = .type2DMultisample; dd.sampleCount = n; dd.storageMode = .memoryless
                let md = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: iw, height: ih, mipmapped: false)
                md.textureType = .type2DMultisample; md.sampleCount = n; md.storageMode = .memoryless; md.usage = .renderTarget
                msaa = device.makeTexture(descriptor: md); if msaa == nil { failed = true; return nil }
            }
            let od = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: format, width: width, height: height, mipmapped: false); od.storageMode = .private; od.usage = [s.outputTextureUsage, .shaderRead]
            guard let c = device.makeTexture(descriptor: cd), let d = device.makeTexture(descriptor: dd), let o = device.makeTexture(descriptor: od) else { failed = true; return nil }
            s.colorTexture = c; s.outputTexture = o; s.inputContentWidth = iw; s.inputContentHeight = ih
            scaler = s; colour = c; depth = d; output = o; size = (iw, ih, width, height)
            NSLog("CELLS METALFX spatial %lldx%lld -> %lldx%lld", Int64(iw), Int64(ih), Int64(width), Int64(height))
        }
        let pass = MTLRenderPassDescriptor()
        if let m = msaa {
            pass.colorAttachments[0].texture = m; pass.colorAttachments[0].resolveTexture = colour; pass.colorAttachments[0].loadAction = .clear
            pass.colorAttachments[0].storeAction = .multisampleResolve; pass.colorAttachments[0].clearColor = clear
        } else { pass.colorAttachments[0].texture = colour; pass.colorAttachments[0].loadAction = .clear; pass.colorAttachments[0].storeAction = .store; pass.colorAttachments[0].clearColor = clear }
        pass.depthAttachment.texture = depth; pass.depthAttachment.loadAction = .clear; pass.depthAttachment.clearDepth = 1; pass.depthAttachment.storeAction = .dontCare
        return pass
    }

    /// Sharpens the offscreen frame up to the screen's size and copies it into the drawable.
    func finish(_ cb: MTLCommandBuffer, into drawable: MTLTexture) { prepare(cb); present(cb, into: drawable) }

    /// Everything that needs no drawable: the sharpening up (MetalFX) and the bloom. It can go in a command buffer that is
    /// committed before the drawable is asked for, so the GPU never waits for the screen inside the frame's own work.
    private var prepared = false
    func prepare(_ cb: MTLCommandBuffer) {
        prepared = false
        guard let lib = library else { return }
        if !direct { guard let s = scaler else { return }; s.encode(commandBuffer: cb) }
        if post, let src = colour { prepared = bloomPasses(cb, src: src, lib: lib) }
    }
    /// The last pass, into the drawable: the camera pass (grade, bloom, blur, grain) or a plain copy.
    func present(_ cb: MTLCommandBuffer, into drawable: MTLTexture) {
        guard let lib = library, let up = direct ? colour : output else { return }
        if post, prepared, finalPass(cb, upscaled: up, into: drawable, lib: lib) { return }
        copy(cb, up, into: drawable, lib: lib)
    }

    private func copy(_ cb: MTLCommandBuffer, _ o: MTLTexture, into drawable: MTLTexture, lib: MTLLibrary) {
        let pass = MTLRenderPassDescriptor(); pass.colorAttachments[0].texture = drawable; pass.colorAttachments[0].loadAction = .dontCare; pass.colorAttachments[0].storeAction = .store
        guard let enc = cb.makeRenderCommandEncoder(descriptor: pass) else { return }
        if copyPipelines[drawable.pixelFormat.rawValue] == nil {
            let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: "c_vert"); d.fragmentFunction = lib.makeFunction(name: "c_frag"); d.colorAttachments[0].pixelFormat = drawable.pixelFormat
            copyPipelines[drawable.pixelFormat.rawValue] = try? device.makeRenderPipelineState(descriptor: d)
        }
        if let p = copyPipelines[drawable.pixelFormat.rawValue] { enc.setRenderPipelineState(p); enc.setFragmentTexture(o, index: 0); enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3) }
        enc.endEncoding()
    }

    private func postPipe(_ frag: String, _ format: MTLPixelFormat, _ lib: MTLLibrary) -> MTLRenderPipelineState? {
        let key = frag + "\(format.rawValue)"; if let p = postPipes[key] { return p }
        let d = MTLRenderPipelineDescriptor(); d.vertexFunction = lib.makeFunction(name: "c_vert"); d.fragmentFunction = lib.makeFunction(name: frag); d.colorAttachments[0].pixelFormat = format
        let p = try? device.makeRenderPipelineState(descriptor: d); postPipes[key] = p; return p
    }
    /// Bright parts of the small frame, blurred at a quarter and an eighth of its size, laid over the sharpened frame.
    private func bloomPasses(_ cb: MTLCommandBuffer, src: MTLTexture, lib: MTLLibrary) -> Bool {
        let w1 = max(8, src.width / 4), h1 = max(8, src.height / 4), w2 = max(4, src.width / 8), h2 = max(4, src.height / 8)
        if bloom.count != 4 || bloom[0].width != w1 || bloom[0].height != h1 {
            bloom = []
            for (w, h) in [(w1, h1), (w1, h1), (w2, h2), (w2, h2)] {
                let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba16Float, width: w, height: h, mipmapped: false); td.storageMode = .private; td.usage = [.renderTarget, .shaderRead]
                guard let t = device.makeTexture(descriptor: td) else { return false }; bloom.append(t)
            }
        }
        guard let down = postPipe("bd_frag", .rgba16Float, lib), let blur = postPipe("bb_frag", .rgba16Float, lib) else { return false }
        func pass(_ target: MTLTexture, _ pipe: MTLRenderPipelineState, _ input: MTLTexture, _ k: SIMD4<Float>) {
            let pd = MTLRenderPassDescriptor(); pd.colorAttachments[0].texture = target; pd.colorAttachments[0].loadAction = .dontCare; pd.colorAttachments[0].storeAction = .store
            guard let e = cb.makeRenderCommandEncoder(descriptor: pd) else { return }
            var kk = k; e.setRenderPipelineState(pipe); e.setFragmentTexture(input, index: 0); e.setFragmentBytes(&kk, length: 16, index: 0)
            e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); e.endEncoding()
        }
        pass(bloom[0], down, src, SIMD4(1 / Float(src.width), 1 / Float(src.height), 1, 0))
        pass(bloom[1], blur, bloom[0], SIMD4(1 / Float(w1), 0, 0, 0)); pass(bloom[0], blur, bloom[1], SIMD4(0, 1 / Float(h1), 0, 0))
        pass(bloom[2], down, bloom[0], SIMD4(1 / Float(w1), 1 / Float(h1), 0, 0))
        pass(bloom[3], blur, bloom[2], SIMD4(1 / Float(w2), 0, 0, 0)); pass(bloom[2], blur, bloom[3], SIMD4(0, 1 / Float(h2), 0, 0))
        return true
    }

    private func finalPass(_ cb: MTLCommandBuffer, upscaled: MTLTexture, into drawable: MTLTexture, lib: MTLLibrary) -> Bool {
        guard bloom.count == 4, let fin = postPipe("p_frag", drawable.pixelFormat, lib) else { return false }
        let pd = MTLRenderPassDescriptor(); pd.colorAttachments[0].texture = drawable; pd.colorAttachments[0].loadAction = .dontCare; pd.colorAttachments[0].storeAction = .store
        guard let e = cb.makeRenderCommandEncoder(descriptor: pd) else { return false }
        frameNo = (frameNo + 1).truncatingRemainder(dividingBy: 997); var k = [SIMD4<Float>(frameNo * 7.31, motionBlur, sunUV.x, sunUV.y), SIMD4<Float>(lens, smoothEdges ? 1 : 0, dayLight ? 1 : 0, 0)]
        e.setRenderPipelineState(fin); e.setFragmentTexture(upscaled, index: 0); e.setFragmentTexture(bloom[0], index: 1); e.setFragmentTexture(bloom[2], index: 2)
        e.setFragmentBytes(&k, length: 32, index: 0); e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3); e.endEncoding()
        return true
    }
}


/// How much memory the app holds and how much more iOS will let it take before ending it (read once a second; safe to ask
/// every frame from any thread).
enum MemoryGauge {
    private static var at = 0.0, used = 0.0, room = 8192.0
    private static var lock = os_unfair_lock()
    static func read() -> (usedMB: Double, roomMB: Double) {
        os_unfair_lock_lock(&lock); defer { os_unfair_lock_unlock(&lock) }
        let now = CACurrentMediaTime()
        if now - at > 1 { at = now; used = appMemoryMB(); let r = os_proc_available_memory(); room = r > 0 ? Double(r) / 1_048_576 : 8192 }
        return (used, room)
    }
}


/// Ray tracing on the phone's GPU (launch flag -rt). The level's triangles near the car are kept in Metal's own ray-tracing
/// structures: one for each tile, built once when the tile arrives (on the GPU, off the frame's own queue), joined into one
/// structure whenever the set of tiles changes. The surface shader then follows the wet road's mirror ray through them.
/// Every triangle counts as solid (a leaf card's cut-out is settled by the surroundings picture the shader reads at the hit).
final class RoadRays {
    let device: MTLDevice; private let queue: MTLCommandQueue; private let lock = NSLock()
    private var built: [String: MTLAccelerationStructure] = [:]; private var building: Set<String> = []; private var sizes: [String: Int] = [:]; private var empty: Set<String> = []
    private var whole: MTLAccelerationStructure?; private var wholeParts: [MTLAccelerationStructure] = []; private var wholeNames: [String] = []; private var joining = false
    /// Tiles nearer than this (inches) are traced; further off the road mirrors the surroundings picture as before.
    var reach: Float = 150 * 39.37
    private(set) var tileCount = 0; private(set) var triangleCount = 0

    init?(device: MTLDevice) {
        guard device.supportsRaytracing, device.supportsRaytracingFromRender, let q = device.makeCommandQueue() else { return nil }
        self.device = device; queue = q
    }

    /// The joined structure and the tile structures it stands on (to be marked as used by the pass that reads it).
    func current() -> (MTLAccelerationStructure?, [MTLAccelerationStructure]) { lock.lock(); defer { lock.unlock() }; return (whole, wholeParts) }

    /// Once a frame, with the tiles within reach: starts one missing tile, forgets the far ones, joins them when the set has changed.
    func update(_ tiles: [SurfaceWorld.Tile], cutOut: Set<Int>) {
        lock.lock()
        var names = Set<String>(); for t in tiles { names.insert(t.info.name) }
        for n in Array(built.keys) where !names.contains(n) { built[n] = nil; sizes[n] = nil }
        var next: SurfaceWorld.Tile? = nil
        for t in tiles where built[t.info.name] == nil && !building.contains(t.info.name) && !empty.contains(t.info.name) { next = t; break }
        if let t = next { building.insert(t.info.name) }
        var have: [String] = []; for t in tiles where built[t.info.name] != nil { have.append(t.info.name) }
        have.sort()
        var parts: [MTLAccelerationStructure] = []; var tris = 0
        let mustJoin = !joining && !have.isEmpty && have != wholeNames
        if mustJoin { joining = true; for n in have { if let a = built[n] { parts.append(a); tris += sizes[n] ?? 0 } } }
        lock.unlock()
        if let t = next { start(t, cutOut) }
        if mustJoin { join(have, parts, tris) }
    }

    private func start(_ t: SurfaceWorld.Tile, _ cutOut: Set<Int>) {
        // solid surfaces only: a leaf card is a large four-cornered face mostly of nothing, and thousands of them overlapping made
        // each ray slow (27 ms a frame on the first phone run) and drew their rectangles into the mirror
        let name = t.info.name; var count = 0; var list: [MTLAccelerationStructureGeometryDescriptor] = []
        for dr in t.draws where dr.count >= 3 && !cutOut.contains(dr.material) {
            let g = MTLAccelerationStructureTriangleGeometryDescriptor()
            g.vertexBuffer = t.vertices; g.vertexStride = 40; g.indexBuffer = t.indices; g.indexBufferOffset = dr.first * 4; g.indexType = .uint32; g.triangleCount = dr.count / 3
            list.append(g); count += dr.count / 3
        }
        // (a tile of nothing but leaves has no solid triangle: it is remembered as empty, never asked of Metal)
        if list.isEmpty { lock.lock(); building.remove(name); empty.insert(name); lock.unlock(); return }
        let d = MTLPrimitiveAccelerationStructureDescriptor(); d.geometryDescriptors = list
        let need = device.accelerationStructureSizes(descriptor: d)
        guard count > 0, let acc = device.makeAccelerationStructure(size: need.accelerationStructureSize),
              let scratch = device.makeBuffer(length: max(need.buildScratchBufferSize, 16), options: .storageModePrivate),
              let cb = queue.makeCommandBuffer(), let enc = cb.makeAccelerationStructureCommandEncoder() else {
            lock.lock(); building.remove(name); lock.unlock(); return
        }
        enc.build(accelerationStructure: acc, descriptor: d, scratchBuffer: scratch, scratchBufferOffset: 0); enc.endEncoding()
        cb.addCompletedHandler { [weak self] _ in
            guard let s = self else { return }
            s.lock.lock(); s.building.remove(name); s.built[name] = acc; s.sizes[name] = count; s.lock.unlock()
        }
        cb.commit()
    }

    private func join(_ names: [String], _ parts: [MTLAccelerationStructure], _ tris: Int) {
        let stride = MemoryLayout<MTLAccelerationStructureInstanceDescriptor>.stride
        guard !parts.isEmpty, let ib = device.makeBuffer(length: stride * parts.count, options: .storageModeShared) else { lock.lock(); joining = false; lock.unlock(); return }
        let p = ib.contents().bindMemory(to: MTLAccelerationStructureInstanceDescriptor.self, capacity: parts.count)
        for i in 0..<parts.count {
            var one = MTLAccelerationStructureInstanceDescriptor()
            one.transformationMatrix = MTLPackedFloat4x3(columns: (MTLPackedFloat3Make(1, 0, 0), MTLPackedFloat3Make(0, 1, 0), MTLPackedFloat3Make(0, 0, 1), MTLPackedFloat3Make(0, 0, 0)))
            one.options = .opaque; one.mask = 0xFF; one.intersectionFunctionTableOffset = 0; one.accelerationStructureIndex = UInt32(i)
            p[i] = one
        }
        let d = MTLInstanceAccelerationStructureDescriptor(); d.instancedAccelerationStructures = parts; d.instanceCount = parts.count; d.instanceDescriptorBuffer = ib
        let need = device.accelerationStructureSizes(descriptor: d)
        guard let acc = device.makeAccelerationStructure(size: need.accelerationStructureSize),
              let scratch = device.makeBuffer(length: max(need.buildScratchBufferSize, 16), options: .storageModePrivate),
              let cb = queue.makeCommandBuffer(), let enc = cb.makeAccelerationStructureCommandEncoder() else { lock.lock(); joining = false; lock.unlock(); return }
        enc.build(accelerationStructure: acc, descriptor: d, scratchBuffer: scratch, scratchBufferOffset: 0); enc.endEncoding()
        cb.addCompletedHandler { [weak self] _ in
            guard let s = self else { return }
            s.lock.lock(); s.whole = acc; s.wholeParts = parts; s.wholeNames = names; s.joining = false; s.tileCount = parts.count; s.triangleCount = tris; s.lock.unlock()
            _ = ib
        }
        cb.commit()
    }
}

// MARK: - The ground under the car, without the level

/// Data/ground-LEVEL.sgr (made by playback/ground.py, put into the app by run_saltline.sh), 9 MB instead of the level's tiles: the height of the level's solid surfaces every 12.5 cm within 9 m of the
/// road (against the level's own triangles at 90,000 other places on the road: the same to a millimetre in 999 of 1000), and every metre to 110 m
/// (the birds, and how far the sea is). SurfaceWorld.cast hands it its questions, which here all look straight down.
final class RoadGround {
    private let across: Int, along: Int, wide: Int, long: Int, corner: SIMD2<Float>, first: SIMD2<Float>
    private let block: [Int32], fine: [Float], high: [Float]          // for every square metre its block of 9 x 9 heights (-1: none); -1000: nothing there
    let bytes: Int
    init?(_ url: URL) {
        guard let d = try? Data(contentsOf: url), d.count > 52, d.prefix(4) == Data("SGR2".utf8) else { return nil }
        func ints(_ from: Int, _ k: Int) -> [Int32] {
            var out = [Int32](repeating: 0, count: k); if k <= 0 || from + k * 4 > d.count { return out }
            out.withUnsafeMutableBytes { (raw: UnsafeMutableRawBufferPointer) in d.copyBytes(to: raw, from: (d.startIndex + from)..<(d.startIndex + from + k * 4)) }
            return out
        }
        func floats(_ from: Int, _ k: Int) -> [Float] { return ints(from, k).map { (v: Int32) -> Float in Float(bitPattern: UInt32(bitPattern: v)) } }
        let a: [Int32] = ints(4, 8), f: [Float] = floats(36, 4); let w = Int(a[0]), l = Int(a[1]), n = Int(a[2]), w2 = Int(a[4]), l2 = Int(a[5])
        guard w > 0, l > 0, n > 0, w2 > 1, l2 > 1, a[3] == 8, w < 100_000, l < 100_000, n < 1_000_000, w2 < 100_000, l2 < 100_000 else { return nil }
        let at1: Int = 52, at2: Int = at1 + w * l * 4, at3: Int = at2 + n * 81 * 4; guard d.count == at3 + w2 * l2 * 4 else { return nil }
        across = w; along = l; wide = w2; long = l2; corner = SIMD2<Float>(f[0], f[1]); first = SIMD2<Float>(f[2], f[3])
        block = ints(at1, w * l); fine = floats(at2, n * 81); high = floats(at3, w2 * l2); bytes = d.count
    }
    /// Between four heights; where one of them is missing, the nearest that is there.
    private func between(_ h: SIMD4<Float>, _ x: Float, _ y: Float) -> Float? {
        if h.min() < -900 {
            let near: Int = (x >= 0.5 ? 1 : 0) + (y >= 0.5 ? 2 : 0); if h[near] > -900 { return h[near] }
            let top: Float = h.max(); return top > -900 ? top : nil
        }
        let low: Float = h.x + (h.y - h.x) * x, up: Float = h.z + (h.w - h.z) * x; return low + (up - low) * y
    }
    private func height(_ x: Float, _ y: Float) -> Float? {
        let gx: Float = x - corner.x, gy: Float = y - corner.y; let i = Int(gx.rounded(.down)), j = Int(gy.rounded(.down))
        if i >= 0, j >= 0, i < across, j < along {
            let b = Int(block[j * across + i])
            if b >= 0 {
                let u: Float = (gx - Float(i)) * 8, v: Float = (gy - Float(j)) * 8; let p: Int = min(7, Int(u)), q: Int = min(7, Int(v)); let k: Int = b * 81 + q * 9 + p
                return between(SIMD4<Float>(fine[k], fine[k + 1], fine[k + 9], fine[k + 10]), u - Float(p), v - Float(q))
            }
        }
        let hx: Float = x - first.x, hy: Float = y - first.y; let p = Int(hx.rounded(.down)), q = Int(hy.rounded(.down))
        guard p >= 0, q >= 0, p + 1 < wide, q + 1 < long else { return nil }
        let k: Int = q * wide + p; return between(SIMD4<Float>(high[k], high[k + 1], high[k + wide], high[k + wide + 1]), hx - Float(p), hy - Float(q))
    }
    /// How far below o (inches) the ground lies; nil: further than maxT, or o is under it.
    func down(_ o: SIMD3<Float>, maxT: Float) -> Float? {
        guard o.x.isFinite, o.y.isFinite, abs(o.x) < 1e7, abs(o.y) < 1e7, let h = height(o.x / 39.37, o.y / 39.37) else { return nil }
        let far: Float = o.z - h * 39.37; return far > 0.01 && far < maxT ? far : nil
    }
}
