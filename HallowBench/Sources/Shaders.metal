// HallowBench shaders.
// scene_*: a deliberately heavy scene (thousands of instanced meshes, many lights, procedural
//          detail) whose cost per pixel is tuned at run time to match a max-settings AAA frame.
// paint_frame_bench: paints an in-between frame from the last real frame and the newest camera.
#include <metal_stdlib>
using namespace metal;

struct Vertex   { float4 position; float4 normal; };
struct Uniforms { float4x4 viewProj; float4 cameraPos; uint lightCount; uint octaves; float time; float pad; };

struct VOut { float4 position [[position]]; float3 world; float3 normal; };

vertex VOut scene_vertex(uint vid [[vertex_id]], uint iid [[instance_id]],
                         const device Vertex* verts [[buffer(0)]],
                         const device float4* instances [[buffer(1)]],
                         constant Uniforms& U [[buffer(2)]]) {
    float4 inst = instances[iid];
    float3 world = inst.xyz + verts[vid].position.xyz * inst.w;
    VOut o;
    o.position = U.viewProj * float4(world, 1.0);
    o.world = world;
    o.normal = verts[vid].normal.xyz;
    return o;
}

static float hash3(float3 p) { return fract(sin(dot(p, float3(127.1, 311.7, 74.7))) * 43758.5453); }
static float noise3(float3 p) {
    float3 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float n000 = hash3(i), n100 = hash3(i + float3(1,0,0)), n010 = hash3(i + float3(0,1,0)), n110 = hash3(i + float3(1,1,0));
    float n001 = hash3(i + float3(0,0,1)), n101 = hash3(i + float3(1,0,1)), n011 = hash3(i + float3(0,1,1)), n111 = hash3(i + float3(1,1,1));
    return mix(mix(mix(n000, n100, f.x), mix(n010, n110, f.x), f.y), mix(mix(n001, n101, f.x), mix(n011, n111, f.x), f.y), f.z);
}

fragment float4 scene_fragment(VOut in [[stage_in]],
                               constant Uniforms& U [[buffer(2)]],
                               const device float4* lights [[buffer(3)]]) {
    float detail = 0.0, amp = 0.5, freq = 1.0;
    for (uint o = 0; o < U.octaves; o++) { detail += amp * noise3(in.world * freq); amp *= 0.5; freq *= 2.03; }
    float3 albedo = mix(float3(0.35, 0.30, 0.28), float3(0.75, 0.70, 0.62), detail);
    float3 n = normalize(in.normal + 0.15 * float3(detail - 0.5));
    float3 v = normalize(U.cameraPos.xyz - in.world);
    float3 color = albedo * 0.04;
    for (uint l = 0; l < U.lightCount; l++) {
        float3 d = lights[l].xyz - in.world;
        float dist2 = dot(d, d);
        float3 L = d * rsqrt(dist2);
        float att = lights[l].w / (1.0 + dist2);
        float3 h = normalize(L + v);
        color += att * (albedo * max(dot(n, L), 0.0) + 0.25 * pow(max(dot(n, h), 0.0), 48.0));
    }
    return float4(color / (1.0 + color), 1.0);
}

struct PaintParams { float4x4 lastToNew; uint2 size; uint iterations; float2 depthScale; };

static float2 ndc_to_uv(float2 n) { return float2(n.x * 0.5 + 0.5, 0.5 - n.y * 0.5); }
static float2 uv_to_ndc(float2 u) { return float2(u.x * 2.0 - 1.0, 1.0 - u.y * 2.0); }

// Same method as composer/paint_frame.metal in the HALLOW pack, with depthScale because the
// depth texture holds the real frame at its (smaller) render size in its top-left corner.
kernel void paint_frame_bench(texture2d<float, access::sample> lastColor [[texture(0)]],
                              depth2d<float, access::sample>   lastDepth [[texture(1)]],
                              texture2d<float, access::write>  outColor  [[texture(2)]],
                              constant PaintParams&            P         [[buffer(0)]],
                              uint2 gid [[thread_position_in_grid]]) {
    if (gid.x >= P.size.x || gid.y >= P.size.y) return;
    constexpr sampler s(filter::linear, address::clamp_to_edge);
    constexpr sampler sd(filter::nearest, address::clamp_to_edge);   // depth is not filterable on every GPU
    float2 target = (float2(gid) + 0.5) / float2(P.size);
    float2 q = target;
    for (uint i = 0; i < P.iterations; i++) {
        float d = lastDepth.sample(sd, q * P.depthScale);
        float4 c = P.lastToNew * float4(uv_to_ndc(q), d, 1.0);
        float2 landed = ndc_to_uv(c.xy / c.w);
        q = clamp(q + (target - landed), float2(0.0), float2(1.0));
    }
    outColor.write(lastColor.sample(s, q), gid);
}
