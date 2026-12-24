// SALTLINE ring: the phone's drawing of a frame of the swipe (Playback.swift encodeRing, rg_*), on the CPU, one part of one picture at a time. ring_phone.py calls it.
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef struct { unsigned short x, y, s, flag; float w0, wx, wy; } Quad;
typedef struct { float M[9], t[3], f, vf, grow, bias, share, rim, trust[4], pos[3], fw[3], rt[3], up[3], eye[3], ground, round, s0, s1, pw, low; int VW, VH, W, H, part, layer, cut; } Set;          // part: 0 front, 1 behind, 2 soft edges
static inline float ss(float a, float b, float x) { x = (x - a) / (b - a); x = x < 0 ? 0 : x > 1 ? 1 : x; return x * x * (3 - 2 * x); }
static inline float cl(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static float sheen(const float *d, int all) {
    float g = 1 - cl(-d[2], 0, 1), S[3] = { -0.37489f, 0.55580f, 0.74198f }, h[3] = { S[0] - d[0], S[1] - d[1], S[2] - d[2] }, l = sqrtf(h[0] * h[0] + h[1] * h[1] + h[2] * h[2]), n = cl(h[2] / l, 0, 1), s = d[0] * S[0] + d[1] * S[1] + d[2] * S[2], n8 = powf(n, 8), n32 = n8 * n8 * n8 * n8, n128 = n32 * n32 * n32 * n32, x = d[0], y = d[1];
    if (!all) return 0.4523f * g * g - 0.2659f * powf(g, 5) + 0.1771f * n8 + 0.3415f * n32 - 0.0947f * n128 - 0.1492f * s + 0.4567f * s * s + 0.9262f * s * s * s;
    return 0.1425f * g + 0.0265f * g * g - 0.0111f * powf(g, 5) + 0.2953f * n8 + 0.0431f * n32 - 0.0248f * n128 + 0.0277f * s + 0.2125f * s * s + 0.3071f * s * s * s + 0.1069f * s * s * s * s + 0.0215f * s * g + 0.0594f * x - 0.1002f * y - 0.0033f * x * x + 0.0023f * x * y - 0.0936f * x * g + 0.1304f * y * g;
}
static inline void take(const unsigned char *p, int w, int h, float x, float y, float *o) {
    x = cl(x - 0.5f, 0, w - 1.001f); y = cl(y - 0.5f, 0, h - 1.001f); int i = x, j = y; float a = x - i, b = y - j; const unsigned char *q = p + 4 * (j * (long)w + i); int dx = i + 1 < w ? 4 : 0; long dy = j + 1 < h ? 4L * w : 0;
    for (int c = 0; c < 4; c++) o[c] = (q[c] * (1 - a) + q[c + dx] * a) * (1 - b) + (q[c + dy] * (1 - a) + q[c + dx + dy] * a) * b; }
// pic: b g r a (behind: its own picture); col 5 floats a pixel: b g r, how many of the phone's pixels one of the picture's is drawn out to where it is worst, and how many times longer than wide; s1: the phone's pixels for one of this frame's; T the trust, Z 1/z of the nearest so far
void part(const Quad *q, int n, const Set *s, const unsigned char *pic, int pw, int ph, float *col, float *T, float *Z) {
    int W = s->W, H = s->H, VW = s->VW, VH = s->VH; float vf = s->vf, f = s->f; const float *M = s->M, *t = s->t;
    float *zb = calloc((size_t)W * H, 4), *uv = malloc((size_t)W * H * 16); unsigned char *what = calloc((size_t)W * H, 1);
    #pragma omp parallel for schedule(dynamic, 1)
    for (int band = 0; band < 8; band++) { int Y0 = H * band / 8, Y1 = H * (band + 1) / 8;
    for (int i = 0; i < n; i++) { int kind = q[i].flag & 7; if (s->part == 0 && s->cut == 0 && kind == 1) continue; if (s->part == 2 && kind != 1) continue;
        float g = s->grow, U[4] = { q[i].x - g, q[i].x + q[i].s + g, q[i].x + q[i].s + g, q[i].x - g }, V[4] = { q[i].y - g, q[i].y - g, q[i].y + q[i].s + g, q[i].y + q[i].s + g }, cx = q[i].x + q[i].s * 0.5f, cy = q[i].y + q[i].s * 0.5f, X[4], Y[4], Q[4], C[4]; int out = 0;
        for (int k = 0; k < 4; k++) { float w = q[i].w0 + q[i].wx * (U[k] - cx) + q[i].wy * (V[k] - cy); if (w < 5e-5f) w = 5e-5f;
            float dx = (U[k] - VW * 0.5f) / vf, dy = (V[k] - VH * 0.5f) / vf, a = M[0] * dx + M[1] * dy + M[2] + t[0] * w, b = M[3] * dx + M[4] * dy + M[5] + t[1] * w, c = M[6] * dx + M[7] * dy + M[8] + t[2] * w; if (c < 0.02f) { out = 1; break; }
            X[k] = a / c * f + W * 0.5f; Y[k] = b / c * f + H * 0.5f; Q[k] = w / c; C[k] = 1 / c; }
        if (out) continue;
        static const int tri[2][3] = { { 0, 1, 2 }, { 0, 2, 3 } };
        for (int k = 0; k < 2; k++) { int A = tri[k][0], B = tri[k][1], D = tri[k][2]; float ar = (X[B] - X[A]) * (Y[D] - Y[A]) - (X[D] - X[A]) * (Y[B] - Y[A]); if (ar <= 1e-6f) continue; float ia = 1 / ar;
            int mx = (int)ceilf(fmaxf(0.f, fminf(X[A], fminf(X[B], X[D])) - 0.5f)), Mx = (int)floorf(fminf(W - 1.f, fmaxf(X[A], fmaxf(X[B], X[D])) - 0.5f)), my = (int)ceilf(fmaxf((float)Y0, fminf(Y[A], fminf(Y[B], Y[D])) - 0.5f)), My = (int)floorf(fminf(Y1 - 1.f, fmaxf(Y[A], fmaxf(Y[B], Y[D])) - 0.5f));
            float l1x = (Y[D] - Y[A]) * ia, l1y = -(X[D] - X[A]) * ia, l2x = -(Y[B] - Y[A]) * ia, l2y = (X[B] - X[A]) * ia, l0x = -l1x - l2x, l0y = -l1y - l2y;
            float cX = l0x * C[A] + l1x * C[B] + l2x * C[D], cY = l0y * C[A] + l1y * C[B] + l2y * C[D], uX = l0x * U[A] * C[A] + l1x * U[B] * C[B] + l2x * U[D] * C[D], uY = l0y * U[A] * C[A] + l1y * U[B] * C[B] + l2y * U[D] * C[D], vX = l0x * V[A] * C[A] + l1x * V[B] * C[B] + l2x * V[D] * C[D], vY = l0y * V[A] * C[A] + l1y * V[B] * C[B] + l2y * V[D] * C[D];
            for (int y = my; y <= My; y++) for (int x = mx; x <= Mx; x++) { float pX = x + 0.5f - X[A], pY = y + 0.5f - Y[A], l1 = pX * l1x + pY * l1y, l2 = pX * l2x + pY * l2y, l0 = 1 - l1 - l2; if (l0 < 0 || l1 < 0 || l2 < 0) continue;
                float z = l0 * Q[A] + l1 * Q[B] + l2 * Q[D]; size_t o = (size_t)y * W + x; if (z <= zb[o]) continue;
                float ic = l0 * C[A] + l1 * C[B] + l2 * C[D], pu = (l0 * U[A] * C[A] + l1 * U[B] * C[B] + l2 * U[D] * C[D]) / ic, pv = (l0 * V[A] * C[A] + l1 * V[B] * C[B] + l2 * V[D] * C[D]) / ic;
                float ux = (uX - pu * cX) / ic, uy = (uY - pu * cY) / ic, wx = (vX - pv * cX) / ic, wy = (vY - pv * cY) / ic, a = ux * ux + wx * wx, b = uy * uy + wy * wy, c = ux * uy + wx * wy, h = 0.5f * (a + b), d = sqrtf(fmaxf(h * h - (a * b - c * c), 0)), least = sqrtf(fmaxf(h - d, 1e-12f));
                if (kind && kind < 3 && s->part != 1) { float u0 = cl(pu, q[i].x + 0.5f, q[i].x + q[i].s - 0.5f), v0 = cl(pv, q[i].y + 0.5f, q[i].y + q[i].s - 0.5f), p[4]; take(pic, pw, ph, u0, v0, p); if (s->part == 2) { if (p[3] < 0.06f * 255) continue; } else if ((kind == 1) != (p[3] >= 5)) continue; pu = u0; pv = v0; }
                zb[o] = z; uv[4 * o] = pu; uv[4 * o + 1] = pv; uv[4 * o + 2] = s->s1 / least; uv[4 * o + 3] = sqrtf(h + d) / least; what[o] = kind > 2 ? kind - 1 : s->layer; } } } }
    float tx = s->fw[0], ty = s->fw[1], tz = s->fw[2]; (void)tx; (void)ty; (void)tz;
    #pragma omp parallel for schedule(static)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { size_t o = (size_t)y * W + x; if (!what[o]) continue; float z0 = zb[o], z = z0 * s->bias; if (z < Z[o]) continue;
        float u = uv[4 * o] / VW, v = uv[4 * o + 1] / VH, st = uv[4 * o + 2], an = uv[4 * o + 3], r = ss(0, s->rim, u) * ss(0, s->rim, 1 - u) * ss(0, s->rim, v) * ss(0, s->rim, 1 - v), p[4];
        float tr = s->trust[what[o]] * s->share; if (s->s0 > 0) { float k = cl(s->s0 / st, 0, 1); tr *= fmaxf(powf(k, s->pw), 0.0005f); }          // (drawn out: another picture that sees it straighter counts for more)
        if (s->part == 1 && T[o] > tr * 2.5f) continue;
        take(pic, pw, ph, u * pw, v * ph, p); if (s->part == 2) r *= cl((p[3] / 255 - 0.06f) * 1.136f, 0, 1);
        if (s->part != 1) {          // the road's light
            float e0 = (x + 0.5f - W * 0.5f) / f, e1 = -(y + 0.5f - H * 0.5f) / f, d[3], P[3], a[3]; for (int c = 0; c < 3; c++) { d[c] = s->fw[c] + e0 * s->rt[c] + e1 * s->up[c]; P[c] = s->eye[c] + d[c] / fmaxf(z0, 1e-3f); a[c] = P[c] - s->pos[c]; }
            float w = (1 - ss(0.35f, 0.6f, fabsf(P[2] - s->ground))) * ss(0.03f, 0.06f, z0);
            if (w > 0) { float ld = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]), la = sqrtf(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]); for (int c = 0; c < 3; c++) { d[c] /= ld; a[c] /= la; }
                float e = (sheen(d, 1) - sheen(a, 1)) * s->round + (s->round < 1 ? (sheen(d, 0) - sheen(a, 0)) * (1 - s->round) : 0), k = cl(expf(e * w), 0.7f, 1.4f), white = ss(0.5f, 0.8f, p[1] / 255); k = k * (1 - white) + white; for (int c = 0; c < 3; c++) p[c] *= k; } }
        int old = T[o] > 0; float k = r; if (s->part == 1) k = r * tr / fmaxf(tr + T[o], 1e-9f); if (!old) k = 1; float *c = col + 5 * o;
        for (int j = 0; j < 3; j++) c[j] += (p[j] - c[j]) * k; c[3] = old ? c[3] + (st - c[3]) * k : st; c[4] = old ? c[4] + (an - c[4]) * k : an; T[o] = old ? T[o] + (tr - T[o]) * k : tr * fmaxf(r, s->low);
        if (s->part != 1 && r > (s->part == 2 ? 0.5f : 0.02f)) Z[o] = z; }
    free(zb); free(uv); free(what);
}
