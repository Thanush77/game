// SALTLINE look.py: the phone's own lines (Real.swift, between its marks) as C++
#include <cmath>
#include <cstring>
#include <algorithm>
#define constant const
#define thread
struct float2; struct float3; struct S2 { float a, b; operator float2() const; }; struct S3 { float a, b, c; operator float3() const; S3 &operator=(const float3 &); };
struct float2 { float x, y; float2() {} float2(float a, float b) : x(a), y(b) {} explicit float2(float a) : x(a), y(a) {} };
struct float3 { union { struct { float x, y, z; }; S2 xy; }; float3() {} float3(float a, float b, float c) : x(a), y(b), z(c) {} explicit float3(float a) : x(a), y(a), z(a) {} float3 &operator+=(const float3 &o) { x += o.x; y += o.y; z += o.z; return *this; } };
struct float4 { union { struct { float x, y, z, w; }; S2 xy; S3 xyz; }; float4() {} float4(float a, float b, float c, float d) : x(a), y(b), z(c), w(d) {} float4(const float3 &a, float d) : x(a.x), y(a.y), z(a.z), w(d) {} };
inline S2::operator float2() const { return float2(a, b); } inline S3::operator float3() const { return float3(a, b, c); } inline S3 &S3::operator=(const float3 &o) { a = o.x; b = o.y; c = o.z; return *this; } struct float4x4 { float4 c[4]; };
#define OP(o) inline float2 operator o(float2 a, float2 b) { return float2(a.x o b.x, a.y o b.y); } inline float3 operator o(float3 a, float3 b) { return float3(a.x o b.x, a.y o b.y, a.z o b.z); } inline float4 operator o(float4 a, float4 b) { return float4(a.x o b.x, a.y o b.y, a.z o b.z, a.w o b.w); }
OP(+) OP(-) OP(*)
#define OF(o) inline float2 operator o(float2 a, float b) { return float2(a.x o b, a.y o b); } inline float3 operator o(float3 a, float b) { return float3(a.x o b, a.y o b, a.z o b); }
OF(*) OF(/) OF(+)
inline float3 operator*(float a, float3 b) { return b * a; } inline float3 operator-(float a, float3 b) { return float3(a - b.x, a - b.y, a - b.z); } inline float4 operator*(float a, float4 b) { return float4(a * b.x, a * b.y, a * b.z, a * b.w); } inline float2 operator-(float2 a) { return float2(-a.x, -a.y); } inline float3 operator-(float3 a) { return float3(-a.x, -a.y, -a.z); }
inline float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; } inline float length(float3 a) { return sqrtf(dot(a, a)); } inline float length(float2 a) { return sqrtf(a.x * a.x + a.y * a.y); } inline float3 normalize(float3 a) { return a / length(a); } inline float3 reflect(float3 i, float3 n) { return i - n * (2 * dot(i, n)); }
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
#define RZ_HALF .5f
#ifndef RZ_STEP
#define RZ_STEP .35f
#define RZ_SOFT 2.5f
#endif
inline float2 max(float2 a, float2 b) { return float2(max(a.x, b.x), max(a.y, b.y)); } inline float3 max(float3 a, float3 b) { return float3(max(a.x, b.x), max(a.y, b.y), max(a.z, b.z)); }
static float EYE[3]; extern "C" void eye(const float *e) { memcpy(EYE, e, 12); }          // (the camera in the car's axes: the mirrors' sharpness asks for it)
static float OFF[8]; extern "C" void offs(const float *o) { memcpy(OFF, o, 32); }          // (offA, offB: the car against the two panoramas' places; all nought: as if taken where it stands)
#include "lit.h"
extern "C" void envs(const float **a, const float **b, int w, int h) { for (int k = 0; k < 7; k++) { ENV[0][k] = a[k]; ENV[1][k] = b[k]; } EW = w; EH = h; }
extern "C" void shade(int n, const float *q, const int *id, const float *table, const float *say, float *out) {          // q: at, n, v, light, open, lit, wide; id: part, material; say: sun 4, turn 4, lamp 4, gives 4
    RZU u; memset(&u, 0, sizeof u); memcpy(&u.sun, say, 16); memcpy(&u.turn, say + 4, 16); memcpy(&u.lamp, say + 8, 16); memcpy(&u.gives, say + 12, 16); memcpy(&u.eye, EYE, 12); memcpy(&u.offA, OFF, 16); memcpy(&u.offB, OFF + 4, 16); memcpy(&u.run, RUN, 16); for (int k = 0; k < 9; k++) memcpy(&u.sh[k], SHL + 4 * k, 12);
#pragma omp parallel for schedule(dynamic, 512)
    for (int i = 0; i < n; i++) { const float *p = q + 15 * i; if (id[2 * i] < 0) { RZS w = rz_meet(float3(p[0], p[1], p[2]), float3(p[3], p[4], p[5]), u, 0); float3 c = rz_fast(w, 0, u, 0) * w.dark; out[4*i] = c.x; out[4*i+1] = c.y; out[4*i+2] = c.z; out[4*i+3] = 0; continue; }
        RZP r; r.at = float3(p[0], p[1], p[2]); r.n = float3(p[3], p[4], p[5]); r.v = float3(p[6], p[7], p[8]); r.light = float3(p[9], p[10], p[11]); r.open = p[12]; r.lit = p[13]; r.wide = p[14]; r.part = id[2 * i]; const float *t = table + 8 * id[2 * i + 1]; float4 a(t[0], t[1], t[2], t[3]), b(t[4], t[5], t[6], t[7]);
        if (b.w > .5f && b.w < 1.5f) { float4 c = rz_pane(r, u, 0); memcpy(out + 4 * i, &c, 16); } else { float3 c = rz_lit(r, a, b, u, 0); out[4*i] = c.x; out[4*i+1] = c.y; out[4*i+2] = c.z; out[4*i+3] = 0; } }
}
