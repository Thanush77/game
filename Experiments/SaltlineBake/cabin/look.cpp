// SALTLINE look.py: the phone's own lines (Real.swift, between its marks) as C++
#include <cmath>
#include <cstring>
#include <cstdlib>
#include <algorithm>
#define constant const
#define thread
struct float2; struct float3; struct S2 { float a, b; operator float2() const; }; struct S3 { float a, b, c; operator float3() const; S3 &operator=(const float3 &); };
struct float2 { float x, y; float2() {} float2(float a, float b) : x(a), y(b) {} explicit float2(float a) : x(a), y(a) {} };
struct float3 { union { struct { float x, y, z; }; S2 xy; }; float3() {} float3(float a, float b, float c) : x(a), y(b), z(c) {} explicit float3(float a) : x(a), y(a), z(a) {} float3 &operator+=(const float3 &o) { x += o.x; y += o.y; z += o.z; return *this; } };
struct float4 { union { struct { float x, y, z, w; }; S2 xy; S3 xyz; }; float4() {} float4(float a, float b, float c, float d) : x(a), y(b), z(c), w(d) {} float4(const float3 &a, float d) : x(a.x), y(a.y), z(a.z), w(d) {} };
inline S2::operator float2() const { return float2(a, b); } inline S3::operator float3() const { return float3(a, b, c); } inline S3 &S3::operator=(const float3 &o) { a = o.x; b = o.y; c = o.z; return *this; } inline float dot(float2 a, float2 b) { return a.x * b.x + a.y * b.y; } inline float2 operator/(float2 a, float2 b) { return float2(a.x / b.x, a.y / b.y); } inline float2 floor(float2 a) { return float2(floorf(a.x), floorf(a.y)); } struct float4x4 { float4 c[4]; };
#define OP(o) inline float2 operator o(float2 a, float2 b) { return float2(a.x o b.x, a.y o b.y); } inline float3 operator o(float3 a, float3 b) { return float3(a.x o b.x, a.y o b.y, a.z o b.z); } inline float4 operator o(float4 a, float4 b) { return float4(a.x o b.x, a.y o b.y, a.z o b.z, a.w o b.w); }
OP(+) OP(-) OP(*)
#define OF(o) inline float2 operator o(float2 a, float b) { return float2(a.x o b, a.y o b); } inline float3 operator o(float3 a, float b) { return float3(a.x o b, a.y o b, a.z o b); }
OF(*) OF(/) OF(+)
inline float3 operator*(float a, float3 b) { return b * a; } inline float3 operator-(float a, float3 b) { return float3(a - b.x, a - b.y, a - b.z); } inline float4 operator*(float a, float4 b) { return float4(a * b.x, a * b.y, a * b.z, a * b.w); } inline float2 operator-(float2 a) { return float2(-a.x, -a.y); } inline float3 operator-(float3 a) { return float3(-a.x, -a.y, -a.z); }
inline float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; } inline float3 cross(float3 a, float3 b) { return float3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); } inline float3 abs(float3 a) { return float3(fabsf(a.x), fabsf(a.y), fabsf(a.z)); } inline float length(float3 a) { return sqrtf(dot(a, a)); } inline float length(float2 a) { return sqrtf(a.x * a.x + a.y * a.y); } inline float3 normalize(float3 a) { return a / length(a); } inline float3 reflect(float3 i, float3 n) { return i - n * (2 * dot(i, n)); }
inline float min(float a, float b) { return a < b ? a : b; } inline float max(float a, float b) { return a > b ? a : b; } inline float max(double a, double b) { return a > b ? a : b; } inline float min(double a, double b) { return a < b ? a : b; } inline float2 max(float2 a, float b) { return float2(max(a.x, b), max(a.y, b)); } inline float abs(float a) { return fabsf(a); } inline float2 abs(float2 a) { return float2(fabsf(a.x), fabsf(a.y)); }
inline float clamp(float v, float a, float b) { return v < a ? a : v > b ? b : v; } inline float mix(float a, float b, float t) { return a + (b - a) * t; } inline float3 mix(float3 a, float3 b, float t) { return a + (b - a) * t; } inline float smoothstep(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }
static const float *ENV[2][7]; static int EW, EH;
static float3 one(const float *p, int w, int h, float u, float v) { u = u * w - .5f; v = v * h - .5f; int x = (int)floorf(u), y = (int)floorf(v); float a = u - x, b = v - y; auto at = [&](int i, int j) { i = ((i % w) + w) % w; j = j < 0 ? 0 : j >= h ? h - 1 : j; const float *q = p + 3 * (j * w + i); return float3(q[0], q[1], q[2]); }; return mix(mix(at(x, y), at(x + 1, y), a), mix(at(x, y + 1), at(x + 1, y + 1), a), b); }
static float3 env_(float3 d, float l, float m) { float u = .5f - atan2f(d.y, d.x) * .15915494f, v = acosf(clamp(d.z, -1, 1)) * .31830989f; l = clamp(l, 0, 6); int a = (int)l, b = std::min(a + 1, 6); float t = l - a; float3 c[2]; for (int k = 0; k < 2; k++) c[k] = mix(one(ENV[k][a], EW >> a, EH >> a, u, v), one(ENV[k][b], EW >> b, EH >> b, u, v), t); return mix(c[0], c[1], m); }
#define RZENV int none
#define RZTEX none
#define rz_env(d, l, u, ...) (env_(d, l, (u).turn.z) * (u).turn.w)
#define rz_env2(d, e, l, u, ...) (mix(env_(d, l, 0), env_(e, l, 1), (u).turn.z) * (u).turn.w)
// (25 December, evening: the map of how far off things stand, one look at both panoramas, what a frame's way does to it: near, runs)
static const unsigned char *NEAR; static int NN, NS; static float RUN[4], SHL[36]; extern "C" void near_map(const unsigned char *p, int n, int slices) { NEAR = p; NN = n; NS = slices; } extern "C" void runs(const float *r, const float *l) { memcpy(RUN, r, 16); memcpy(SHL, l, 144); }
static float rz_near(float2 uv, float at, int) { float p[3] = {uv.x * NN - .5f, uv.y * NN - .5f, at * NS - .5f}; int i[3]; float f[3]; int e[3] = {NN, NN, NS}; for (int k = 0; k < 3; k++) { p[k] = clamp(p[k], 0, e[k] - 1); i[k] = std::min((int)p[k], e[k] - 2); f[k] = p[k] - i[k]; } float s = 0; for (int c = 0; c < 8; c++) { float w = 1; int q[3]; for (int k = 0; k < 3; k++) { int o = c >> k & 1; q[k] = i[k] + o; w *= o ? f[k] : 1 - f[k]; } s += w * NEAR[((size_t)q[2] * NN + q[1]) * NN + q[0]]; } return s / 255 * .3f; }
static float3 at_uv(int e, float2 q, float l) { l = clamp(l, 0, 6); int a = (int)l, b = std::min(a + 1, 6); return mix(one(ENV[e][a], EW >> a, EH >> a, q.x, q.y), one(ENV[e][b], EW >> b, EH >> b, q.x, q.y), l - a); }
static float3 rz_two(float2 a, float2 b, float l, float m, int) { return mix(at_uv(0, a, l), at_uv(1, b, l), m); }
static float3 rz_done(float3 c) { return c; }
// (26 December: the unrolled kilometre; float pictures, each step: slices, height, width, 4 or 3)

inline float4 operator*(float4 a, float b) { return float4(a.x * b, a.y * b, a.z * b, a.w * b); }
static const float *BS[6], *FR[6], *QS[6]; static int BD[3], FD[3]; static float STRIP[4]; extern "C" void world(const float **a, const int *ad, const float **b, const int *bd, const float **q) { for (int k = 0; k < 6; k++) { BS[k] = a[k]; FR[k] = b[k]; QS[k] = q[k]; } memcpy(BD, ad, 12); memcpy(FD, bd, 12); } extern "C" void strip(const float *s) { memcpy(STRIP, s, 16); }
static void lay_(const float *p, int n, int h, int w, int c, bool wrap, int i, float2 uv, float *o) { float u = uv.x * w - .5f, v = uv.y * h - .5f; int x = (int)floorf(u), y = (int)floorf(v); float a = u - x, b = v - y; p += (size_t)i * w * h * c; auto X = [&](int q) { return wrap ? ((q % w) + w) % w : std::max(0, std::min(q, w - 1)); }; auto Y = [&](int q) { return std::max(0, std::min(q, h - 1)); }; const float *q[4] = {p + c * ((size_t)Y(y) * w + X(x)), p + c * ((size_t)Y(y) * w + X(x + 1)), p + c * ((size_t)Y(y + 1) * w + X(x)), p + c * ((size_t)Y(y + 1) * w + X(x + 1))}; for (int k = 0; k < c; k++) o[k] = (q[0][k] * (1 - a) + q[1][k] * a) * (1 - b) + (q[2][k] * (1 - a) + q[3][k] * a) * b; }
static float4 rz_beside(float2 uv, float which, float l, int) { l = clamp(l, 0, 5); int k = std::min((int)l, 4); float a[4], b[4], t = l - k; lay_(BS[k], BD[0], BD[1] >> k, BD[2] >> k, 4, true, (int)which, uv, a); lay_(BS[k + 1], BD[0], BD[1] >> (k + 1), BD[2] >> (k + 1), 4, true, (int)which, uv, b); return float4(mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t), mix(a[3], b[3], t)); }
static float4 rz_streak(float2 uv, float which, float l, int) { l = clamp(l, 0, 5); int k = std::min((int)l, 4); float a[4], b[4], t = l - k; lay_(QS[k], BD[0], BD[1] >> k, BD[2] / 8 >> k, 4, true, (int)which, uv, a); lay_(QS[k + 1], BD[0], BD[1] >> (k + 1), BD[2] / 8 >> (k + 1), 4, true, (int)which, uv, b); return float4(mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t), mix(a[3], b[3], t)); }
static float3 far_(float2 uv, int i, float l) { l = clamp(l, 0, 5); int k = std::min((int)l, 4); float a[3], b[3], t = l - k; lay_(FR[k], FD[0], FD[1] >> k, FD[2] >> k, 3, true, i, uv, a); lay_(FR[k + 1], FD[0], FD[1] >> (k + 1), FD[2] >> (k + 1), 3, true, i, uv, b); return float3(mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)); }
static float3 rz_beyond(float2 uv, float which, float l, int) { int k = (int)which; return mix(far_(uv, k, l), far_(uv, k + 1, l), which - k); }
static float3 rz_plain(float3 a) { float c[3] = {a.x, a.y, a.z}; for (int k = 0; k < 3; k++) { float v = clamp(c[k], 0, 1); c[k] = v <= .04045f ? v / 12.92f : powf((v + .055f) / 1.055f, 2.4f); } float p = std::max(c[0], std::max(c[1], c[2])); if (p > .76f) { float p0 = .0576f / std::max(1 - p, .075f) + .52f, g = 1 - 1 / (.15f * (p0 - p) + 1); for (int k = 0; k < 3; k++) c[k] = std::max((c[k] - p * g) / (1 - g), 0.f) * (p0 / p); } float m = std::min(c[0], std::min(c[1], c[2])), d = (m < .04f ? .4f * sqrtf(m) : m + .04f) - m; return float3(c[0] + d, c[1] + d, c[2] + d); }          // (pz_light)
#define RZ_T float
#define RZ_T3 float3
struct RZ_T4 : float4 { explicit RZ_T4(float a) : float4(a, a, a, a) {} RZ_T4(const float4 &o) : float4(o) {} };
#define RZ_HALF .5f
#ifndef RZ_STEP
#define RZ_STEP .05f
#define RZ_SOFT .8f
#endif
inline float2 max(float2 a, float2 b) { return float2(max(a.x, b.x), max(a.y, b.y)); } inline float3 max(float3 a, float3 b) { return float3(max(a.x, b.x), max(a.y, b.y), max(a.z, b.z)); }
static float AXLES[16]; extern "C" void axles(const float *a) { memcpy(AXLES, a, 64); } static float EYE[3]; extern "C" void eye(const float *e) { memcpy(EYE, e, 12); }          // (the camera in the car's axes: the mirrors' sharpness asks for it)
static float OFF[8]; extern "C" void offs(const float *o) { memcpy(OFF, o, 32); }          // (offA, offB: the car against the two panoramas' places; all nought: as if taken where it stands)
#include "lit.h"
extern "C" void envs(const float **a, const float **b, int w, int h) { for (int k = 0; k < 7; k++) { ENV[0][k] = a[k]; ENV[1][k] = b[k]; } EW = w; EH = h; }
extern "C" void shade(int n, const float *q, const int *id, const float *table, const float *say, float *out) {          // q: at, n, v, light, open, lit, wide; id: part, material; say: sun 4, turn 4, lamp 4, gives 4
    RZU u; memset(&u, 0, sizeof u); memcpy(&u.sun, say, 16); memcpy(u.axle, AXLES, 64); u.headAt.w = getenv("OLDCAR") ? 0 : 1; memcpy(&u.turn, say + 4, 16); memcpy(&u.lamp, say + 8, 16); memcpy(&u.gives, say + 12, 16); memcpy(&u.eye, EYE, 12); memcpy(&u.offA, OFF, 16); memcpy(&u.offB, OFF + 4, 16); memcpy(&u.run, RUN, 16); memcpy(&u.strip, STRIP, 16); for (int k = 0; k < 9; k++) memcpy(&u.sh[k], SHL + 4 * k, 12);
#pragma omp parallel for schedule(dynamic, 512)
    for (int i = 0; i < n; i++) { const float *p = q + 16 * i; if (id[2 * i] < 0) { RZS w = rz_meet(float3(p[0], p[1], p[2]), float3(p[3], p[4], p[5]), u, 0); float3 c = rz_fast(w, 0, u, 0) * w.dark; out[4*i] = c.x; out[4*i+1] = c.y; out[4*i+2] = c.z; out[4*i+3] = 0; continue; }
        RZP r; r.at = float3(p[0], p[1], p[2]); r.n = float3(p[3], p[4], p[5]); r.v = float3(p[6], p[7], p[8]); r.light = float3(p[9], p[10], p[11]); r.open = p[12]; r.lit = p[13]; r.wide = p[14]; r.part = id[2 * i]; r.extra = p[15]; const float *t = table + 8 * id[2 * i + 1]; float4 a(t[0], t[1], t[2], t[3]), b(t[4], t[5], t[6], t[7]);
        if (b.w > 11.5f) { float3 c = rz_lit(r, a, b, u, 0); float k = clamp(-r.extra, 0, 1); out[4*i] = c.x * k; out[4*i+1] = c.y * k; out[4*i+2] = c.z * k; out[4*i+3] = 1 - k; } else if (b.w > .5f && b.w < 1.5f) { float4 c = rz_pane(r, u, 0); memcpy(out + 4 * i, &c, 16); } else { float3 c = rz_lit(r, a, b, u, 0); out[4*i] = c.x; out[4*i+1] = c.y; out[4*i+2] = c.z; out[4*i+3] = 0; } }
}
