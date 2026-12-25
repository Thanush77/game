// the phone's sh_* (Playback.swift) on the CPU: one picture into colour, weight, signed 1/metres
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef struct { unsigned short x, y, s, flag; float w0, wx, wy; } Quad;
typedef struct { float M[9], t[3], pos[3], F[3], R[3], Up[3], tanH, tanV, f, sc, loss, open, openz, ground; int VW, VH, W, H, front, n, level, rule; float clock, cloud; } Set;
static inline float ss(float a, float b, float x) { x = (x - a) / (b - a); x = x < 0 ? 0 : x > 1 ? 1 : x; return x * x * (3 - 2 * x); }
static inline float cl(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float rim(float u, float v) { return ss(0, .09f, u) * ss(0, .09f, 1 - u) * ss(0, .09f, v) * ss(0, .09f, 1 - v); }
static inline void take(const unsigned char *p, int w, int h, float x, float y, float *o) { x = cl(x - .5f, 0, w - 1.001f); y = cl(y - .5f, 0, h - 1.001f); int i = x, j = y; float a = x - i, b = y - j; const unsigned char *q = p + 4 * (j * (long)w + i); int dx = i + 1 < w ? 4 : 0; long dy = j + 1 < h ? 4L * w : 0; for (int c = 0; c < 4; c++) o[c] = (q[c] * (1 - a) + q[c + dx] * a) * (1 - b) + (q[c + dy] * (1 - a) + q[c + dx + dy] * a) * b; }
static float cloudf(float x, float y, float t) { x -= 6.2f * t; y -= 4.4f * t; float n = sinf(.023f * x + 1.4f * sinf(.017f * y + .6f)) + sinf(.027f * y - 1.2f * sinf(.019f * x + 1.9f)) + .45f * sinf(.071f * x + .053f * y + 1.1f * sinf(.041f * y)); return ss(.35f, 1.25f, n); }
static float cl_at(const Set *s, float px, float py, float h) { if (s->cloud <= 0 || h < 8e-4f) return 0; float X = (px / s->VW * 2 - 1) * s->tanH, Y = (py / s->VH * 2 - 1) * s->tanV; return s->cloud * cloudf(s->pos[0] + (s->F[0] + s->R[0] * X - s->Up[0] * Y) / h, s->pos[1] + (s->F[1] + s->R[1] * X - s->Up[1] * Y) / h, s->clock); }
static void cl_on(float *p, float k) { if (k <= 0) return; float m = fmaxf(p[0], fmaxf(p[1], p[2])) / 255, a = k * ss(.10f, .40f, m); p[2] *= 1 - .40f * a; p[1] *= 1 - .365f * a; p[0] *= 1 - .31f * a; }
static float wdepth(const Set *s, const Quad *q, float px, float py, float h) {          // pf_level
    if ((q->flag >> 3) != 2 || !s->level) return h; float X = (px / s->VW * 2 - 1) * s->tanH, Y = (py / s->VH * 2 - 1) * s->tanV, dz = s->F[2] + s->R[2] * X - s->Up[2] * Y, H = fmaxf(s->pos[2] - .1f, .5f), at = -dz / H;
    if (at <= 0) { if (h > 1.5e-3f) return h; at = 0; } float mid = fmaxf(q->w0, 1e-6f), cx = ((q->x + .5f * q->s) / s->VW * 2 - 1) * s->tanH, cy = ((q->y + .5f * q->s) / s->VH * 2 - 1) * s->tanV, lev = -(s->F[2] + s->R[2] * cx - s->Up[2] * cy) / H, off = fabsf(mid / fmaxf(lev, 1e-6f) - 1), w = lev < 6e-3f ? 1 - ss(.35f, .6f, off) : 1 - ss(.05f, .10f, off);
    if (lev < 1.5e-3f) w = mid < 3e-3f ? 1 : 0; return h + (at - h) * (w < 0 ? 0 : w); }
// out: col H*W*4 (b g r, root of the weight as the tile holds it), nr H*W (signed 1/m), id H*W: the piece
void shot(const Quad *q, const Set *s, const unsigned char *pic, int pw, int ph, const unsigned char *bk, int bw, int bh, float *col, float *nr, int *id) {
    int W = s->W, H = s->H, VW = s->VW, VH = s->VH; float vf = VW * .5f / s->tanH, f = s->f; const float *M = s->M, *t = s->t; float *zb = calloc((size_t)W * H, 4); for (size_t i = 0; i < (size_t)W * H; i++) id[i] = -1;
    #pragma omp parallel for schedule(dynamic, 1)
    for (int band = 0; band < 8; band++) { int Y0 = H * band / 8, Y1 = H * (band + 1) / 8;
    for (int pass = 0; pass < 3; pass++) { int a0 = pass == 1 ? s->front : 0, a1 = pass == 1 ? s->n : s->front;
    for (int i = a0; i < a1; i++) { int kind = q[i].flag & 7; if (pass == 0 && kind == 1) continue; if (pass == 2 && kind != 1) continue; int made = q[i].flag >> 3; int bandwet = made == 2;
        float g = .75f, U[4] = { q[i].x - g, q[i].x + q[i].s + g, q[i].x + q[i].s + g, q[i].x - g }, V[4] = { q[i].y - g, q[i].y - g, q[i].y + q[i].s + g, q[i].y + q[i].s + g }, cx = q[i].x + q[i].s * .5f, cy = q[i].y + q[i].s * .5f, X[4], Y[4], Q[4], C[4], K[4]; int out = 0; (void)bandwet;
        for (int k = 0; k < 4; k++) { float w = q[i].w0 + q[i].wx * (U[k] - cx) + q[i].wy * (V[k] - cy); if (w < 0) w = 0; w = wdepth(s, q + i, U[k], V[k], w); K[k] = cl_at(s, U[k], V[k], w); if (s->rule & 1 && pass == 1 && made == 2) w *= .97f; if (w < 1e-7f) w = 1e-7f;
            float dx = (U[k] - VW * .5f) / vf, dy = (V[k] - VH * .5f) / vf, a = M[0] * dx + M[1] * dy + M[2] + t[0] * w, b = M[3] * dx + M[4] * dy + M[5] + t[1] * w, c = M[6] * dx + M[7] * dy + M[8] + t[2] * w; if (c < .02f) { out = 1; break; }
            X[k] = a / c * f + W * .5f; Y[k] = b / c * f + H * .5f; Q[k] = w / c; C[k] = 1 / c; }
        if (out) continue; static const int tri[2][3] = { { 0, 1, 2 }, { 0, 2, 3 } };
        for (int k = 0; k < 2; k++) { int A = tri[k][0], B = tri[k][1], D = tri[k][2]; float ar = (X[B] - X[A]) * (Y[D] - Y[A]) - (X[D] - X[A]) * (Y[B] - Y[A]); if (fabsf(ar) <= 1e-6f) continue; float ia = 1 / ar;
            int mx = ceilf(fmaxf(0.f, fminf(X[A], fminf(X[B], X[D])) - .5f)), Mx = floorf(fminf(W - 1.f, fmaxf(X[A], fmaxf(X[B], X[D])) - .5f)), my = ceilf(fmaxf((float)Y0, fminf(Y[A], fminf(Y[B], Y[D])) - .5f)), My = floorf(fminf(Y1 - 1.f, fmaxf(Y[A], fmaxf(Y[B], Y[D])) - .5f));
            float l1x = (Y[D] - Y[A]) * ia, l1y = -(X[D] - X[A]) * ia, l2x = -(Y[B] - Y[A]) * ia, l2y = (X[B] - X[A]) * ia, l0x = -l1x - l2x, l0y = -l1y - l2y;
            float cX = l0x * C[A] + l1x * C[B] + l2x * C[D], cY = l0y * C[A] + l1y * C[B] + l2y * C[D], uX = l0x * U[A] * C[A] + l1x * U[B] * C[B] + l2x * U[D] * C[D], uY = l0y * U[A] * C[A] + l1y * U[B] * C[B] + l2y * U[D] * C[D], vX = l0x * V[A] * C[A] + l1x * V[B] * C[B] + l2x * V[D] * C[D], vY = l0y * V[A] * C[A] + l1y * V[B] * C[B] + l2y * V[D] * C[D];
            for (int y = my; y <= My; y++) for (int x = mx; x <= Mx; x++) { float pX = x + .5f - X[A], pY = y + .5f - Y[A], l1 = pX * l1x + pY * l1y, l2 = pX * l2x + pY * l2y, l0 = 1 - l1 - l2; if (l0 < 0 || l1 < 0 || l2 < 0) continue;
                float z = l0 * Q[A] + l1 * Q[B] + l2 * Q[D]; size_t o = (size_t)y * W + x; if (z < zb[o] || z <= 0) continue; if (pass == 1 && nr[o] > 0) continue;
                float ic = l0 * C[A] + l1 * C[B] + l2 * C[D], pu = (l0 * U[A] * C[A] + l1 * U[B] * C[B] + l2 * U[D] * C[D]) / ic, pv = (l0 * V[A] * C[A] + l1 * V[B] * C[B] + l2 * V[D] * C[D]) / ic, ux = (uX - pu * cX) / ic * s->sc, uy = (uY - pu * cY) / ic * s->sc, wx = (vX - pv * cX) / ic * s->sc, wy = (vY - pv * cY) / ic * s->sc;
                float p2 = ux * ux + wx * wx, q2 = uy * uy + wy * wy, c2 = ux * uy + wx * wy, m = .5f * (p2 + q2), least = m - sqrtf(fmaxf(m * m - (p2 * q2 - c2 * c2), 0)), wgt = 1 + (cl(least * 4.84f, 5e-4f, 1) - 1) * s->loss, r = rim(pu / VW, pv / VH); wgt *= fmaxf(r, 1e-4f);
                float p[4], u0 = pu, v0 = pv; float *c = col + 4 * o; if (pass != 1 && (kind == 1 || kind == 2)) { u0 = cl(pu, q[i].x + .5f, q[i].x + q[i].s - .5f); v0 = cl(pv, q[i].y + .5f, q[i].y + q[i].s - .5f); }
                if (pass == 1) take(bk, bw, bh, pu / VW * bw, pv / VH * bh, p); else take(pic, pw, ph, u0 / VW * pw, v0 / VH * ph, p);
                if (pass == 0 && kind == 2 && p[3] / 255 > .02f) { if (!(s->rule & 4)) continue;          // (what a wire hides of the thing behind it: as that thing is beside it in the same square; sh_under)
                    float r[3] = {0, 0, 0}, g = 0; const float R = 9; for (int j = 0; j < 4; j++) { float t[4], uu = cl(pu + (j == 0 ? R : j == 1 ? -R : 0), q[i].x + .5f, q[i].x + q[i].s - .5f), vv = cl(pv + (j == 2 ? R : j == 3 ? -R : 0), q[i].y + .5f, q[i].y + q[i].s - .5f); take(pic, pw, ph, uu / VW * pw, vv / VH * ph, t); if (t[3] / 255 <= .02f) { for (int m_ = 0; m_ < 3; m_++) r[m_] += t[m_]; g += 1; } }
                    if (g <= 0) continue; for (int m_ = 0; m_ < 3; m_++) p[m_] = r[m_] / g; wgt *= .05f; } float near = fmaxf(z, 4e-5f); if ((pass == 2 && !(made == 2 && (s->rule & 2))) || (pass == 0 && made != 2)) cl_on(p, (l0 * K[A] * C[A] + l1 * K[B] * C[B] + l2 * K[D] * C[D]) / ic); 
                if (pass == 2) { float e = cl((p[3] / 255 - .06f) * 1.13636f, 0, 1); if (e < .03f) continue; if (e < .9f && (pu < q[i].x || pv < q[i].y || pu >= q[i].x + q[i].s || pv >= q[i].y + q[i].s)) continue;
                    float was = c[3]; was *= was; was *= was; zb[o] = z; if (c[3] <= 0) { for (int j = 0; j < 3; j++) c[j] = p[j]; c[3] = roundf(sqrtf(sqrtf(fmaxf(wgt * e, 1e-9f))) * 255) / 255; nr[o] = near; id[o] = i; continue; }
                    for (int j = 0; j < 3; j++) c[j] += (p[j] - c[j]) * e; c[3] = roundf(sqrtf(sqrtf(fmaxf(was + (wgt - was) * e, 1e-9f))) * 255) / 255; if (e > .5f) { nr[o] = near; id[o] = i; } continue; }
                if (pass == 1) wgt *= kind == 3 ? 2e-5f : (kind == 4 ? 4e-6f : 2e-5f);
                zb[o] = z; for (int j = 0; j < 3; j++) c[j] = p[j]; c[3] = roundf(sqrtf(sqrtf(fmaxf(wgt, 1e-9f))) * 255) / 255; nr[o] = pass == 1 ? -near : near; id[o] = i; } } } } }
    free(zb); }
// sh_lay: mean H*W*4 (b g r, sum), mw H*W
void lay(int n, const float *c, const float *nr, float share, float *mean, float *mw) {
    #pragma omp parallel for
    for (int i = 0; i < n; i++) { float k = c[4 * i + 3], sum = mean[4 * i + 3]; k *= k; k *= k; k = fmaxf(k * share - .04f * sum, 0); float t = sum + k, q = k > 0 ? k / t : 0; for (int j = 0; j < 3; j++) mean[4 * i + j] += (c[4 * i + j] - mean[4 * i + j]) * q; mean[4 * i + 3] = t; mw[i] += (fabsf(nr[i]) - mw[i]) * q; } }
typedef struct { float pos[3], F[3], R[3], U[3], tx, ty; } Fr;          // tx < 0: one that looks steeply down: it has no say here
static int inside(const Fr *b, const float *P, float m) { if (b->tx < 0) return 0; float d[3] = { P[0] - b->pos[0], P[1] - b->pos[1], P[2] - b->pos[2] }, z = d[0] * b->F[0] + d[1] * b->F[1] + d[2] * b->F[2]; if (z < .05f) return 0; float x = (d[0] * b->R[0] + d[1] * b->R[1] + d[2] * b->R[2]) / z, y = (d[0] * b->U[0] + d[1] * b->U[1] + d[2] * b->U[2]) / z; return fabsf(x) < b->tx * m && fabsf(y) < b->ty * m; }
// as lay, but what stands nearer than what is shown, at a place the better pictures (bs[0..nb]) could not have in their frame, comes over it. n: how many-th picture; open: 1 where the next is to be drawn. returns how much of the frame was drawn now
float lay2(int W, int H, const float *c, const float *nr, float share, float next, float *mean, float *mw, unsigned char *open, const Fr *cam, const Fr *bs, int nb, float nearest, int maxn) {
    long drawn = 0; 
    #pragma omp parallel for reduction(+:drawn)
    for (int i = 0; i < W * H; i++) { if (!open[i]) continue; drawn += c[4 * i + 3] > 0; int x = i % W, y = i / W; float e0 = ((x + .5f) / W * 2 - 1) * cam->tx, e1 = (1 - (y + .5f) / H * 2) * cam->ty, v[3], P[3]; for (int k = 0; k < 3; k++) v[k] = cam->F[k] + e0 * cam->R[k] + e1 * cam->U[k];
        float a = c[4 * i + 3], sum = mean[4 * i + 3]; a *= a; a *= a; int over = 0;
        if (nb > 0 && nb <= maxn && nr[i] > mw[i] * 1.12f && nr[i] > .05f && a > .02f && sum > 0) { over = 1; for (int k = 0; k < 3; k++) P[k] = cam->pos[k] + v[k] / nr[i]; for (int j = 0; j < nb && over; j++) if (inside(bs + j, P, .97f)) over = 0; }
        if (over) { for (int j = 0; j < 3; j++) mean[4 * i + j] = c[4 * i + j]; mean[4 * i + 3] = 64 * a; mw[i] = nr[i]; }
        else { float k = fmaxf(a * share - .04f * sum, 0), t = sum + k, q = k > 0 ? k / t : 0; for (int j = 0; j < 3; j++) mean[4 * i + j] += (c[4 * i + j] - mean[4 * i + j]) * q; mean[4 * i + 3] = t; mw[i] += (fabsf(nr[i]) - mw[i]) * q; }
        int shut = next <= .04f * mean[4 * i + 3]; if (shut && nb < maxn) { static const float D[3] = {.28f, .15f, .085f}; for (int t = 0; t < 3 && shut; t++) if (mw[i] < .8f * D[t]) { for (int k = 0; k < 3; k++) P[k] = cam->pos[k] + v[k] / D[t]; int in = 0; for (int j = 0; j <= nb; j++) in |= inside(bs + j, P, .97f); if (!in) shut = 0; } }
        if (shut) open[i] = 0; }
    return drawn / (float)(W * H); }
