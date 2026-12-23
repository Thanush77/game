// SALTLINE playback, layers (23 December 2026): a stored view cut into flat pieces, and the drawing of them as the phone does it.
// Inverse depth (1/m) is linear over the picture on any plane, so a road, a wall or the sea is a handful of big squares, and only
// leaves need small ones. A square never bridges two surfaces: at an edge it takes the nearer one, and what lies behind has its
// own picture (the back layer). gcc -O3 -march=native -ffast-math -shared -fPIC layers.c -o layers.so
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef struct { unsigned short x, y, s, flag; float w0, wx, wy; } Quad;        // 20 bytes: corner and side in pixels; 1/z at the middle, its slope a pixel
typedef struct { unsigned char *near; const float *w; const unsigned char *use; int W, H; float f, B, side, tol, jump; int min; Quad *q; int n, cap; } Ctx;
static void add(Ctx *c, int x, int y, int s, int flag, float a, float bx, float by) { if (c->n < c->cap) { Quad q = { x, y, s, flag, a, bx, by }; c->q[c->n] = q; } c->n++; }
// least squares plane of w over the samples whose w lies in [lo, hi]
static int plane(const float *v, const float *px, const float *py, int n, float lo, float hi, float cx, float cy, float *a, float *bx, float *by) {
    double S = 0, X = 0, Y = 0, XX = 0, YY = 0, XY = 0, V = 0, XV = 0, YV = 0;
    for (int i = 0; i < n; i++) if (v[i] >= lo && v[i] <= hi) { double x = px[i] - cx, y = py[i] - cy; S++; X += x; Y += y; XX += x * x; YY += y * y; XY += x * y; V += v[i]; XV += x * v[i]; YV += y * v[i]; }
    if (S < 1) return 0;
    double mx = X / S, my = Y / S, mv = V / S, xx = XX - S * mx * mx, yy = YY - S * my * my, xy = XY - S * mx * my, xv = XV - S * mx * mv, yv = YV - S * my * mv, d = xx * yy - xy * xy;
    if (S < 6 || d < 0.05 * (xx + 1) * (yy + 1)) { *bx = *by = 0; *a = mv; return (int)S; }
    *bx = (xv * yy - yv * xy) / d; *by = (yv * xx - xv * xy) / d; *a = mv - *bx * mx - *by * my; return (int)S;
}
static int cmpf(const void *a, const void *b) { float x = *(const float *)a, y = *(const float *)b; return (x > y) - (x < y); }
// where the widest gap in depth lies (between 1/z of the farther and of the nearer side), and whether either side has another surface in it
static float gap(const float *v, int n, float jump, int *more) {
    static __thread float q[1100]; memcpy(q, v, n * sizeof(float)); qsort(q, n, sizeof(float), cmpf); float fl = q[n - 1] * 0.02f, best = 0; int at = n - 1; *more = 0;
    for (int i = 1; i < n; i++) { float a = fmaxf(q[i - 1], fl), b = fmaxf(q[i], fl), g = b / a; if (g > best) { best = g; at = i; } }
    int k = 0; for (int i = 1; i < n; i++) if (i != at && q[i] > q[i - 1] * jump + 1e-4f) k++;
    *more = k; return at < 1 ? q[0] : sqrtf(fmaxf(q[at - 1], fl) * q[at]) ;
}
static void cut(Ctx *c, int x0, int y0, int s) {
    if (x0 >= c->W || y0 >= c->H) return;
    int step = s >= 32 ? s / 16 : (s >= 16 ? 1 : 1); if (step < 1) step = 1;
    static __thread float v[1100], px[1100], py[1100], e[1100]; int n = 0, off = 0; float lo = 1e9, hi = -1;
    for (int y = y0; y < y0 + s && y < c->H; y += step) for (int x = x0; x < x0 + s && x < c->W; x += step) {
        if (c->use && !c->use[y * c->W + x]) { off++; continue; }
        if (n >= 1090) continue;
        float w = c->w[y * c->W + x]; v[n] = w; px[n] = x + 0.5f; py[n] = y + 0.5f; n++; if (w < lo) lo = w; if (w > hi) hi = w; }
    if (!n) return;
    if (off && s > c->min) { int h = s / 2; cut(c, x0, y0, h); cut(c, x0 + h, y0, h); cut(c, x0, y0 + h, h); cut(c, x0 + h, y0 + h, h); return; }
    float cx = x0 + s * 0.5f, cy = y0 + s * 0.5f;
    // how far a wrong 1/z moves a pixel once the camera has gone B metres on (it grows from the picture's middle) and a little sideways
    float r = hypotf(cx - c->W * 0.5f, cy - c->H * 0.5f), K = r * c->B + c->f * c->side; float a, bx, by;
    int flag = 0;
    if ((hi - lo) * K < c->tol * 0.5f) { add(c, x0, y0, s, 0, (hi + lo) * 0.5f, 0, 0); return; }
    int brk = hi > lo * c->jump + 1e-4f;
    if (!brk || s > c->min || s < 8) {
        plane(v, px, py, n, -1, 1e9, cx, cy, &a, &bx, &by); float worst = 0; int bad = 0;
        for (int i = 0; i < n; i++) { e[i] = fabsf(a + bx * (px[i] - cx) + by * (py[i] - cy) - v[i]) * K; if (e[i] > worst) worst = e[i]; if (e[i] > c->tol) bad++; }
        if (worst < c->tol * 2.5f && bad <= n / 50) { add(c, x0, y0, s, 0, a, bx, by); return; }
        // two clean surfaces in a bigger square (a trunk against the sea): no need to go smaller, the cut-out parts them
        int two = 0;
        if (brk && s > c->min && s <= 32 && c->near) { int more; float m = gap(v, n, c->jump, &more), a1, b1, d1, a2, b2, d2; int k1 = plane(v, px, py, n, m, 1e9, cx, cy, &a1, &b1, &d1), k2 = plane(v, px, py, n, -1, m * 0.999999f, cx, cy, &a2, &b2, &d2), wrong = 0;
            float n1 = 1e9, x1 = 0, n2 = 1e9, x2 = 0;
            for (int i = 0; i < n; i++) { int nr = v[i] >= m; float q = nr ? a1 + b1 * (px[i] - cx) + d1 * (py[i] - cy) : a2 + b2 * (px[i] - cx) + d2 * (py[i] - cy); if (fabsf(q - v[i]) * K > c->tol * 1.5f) wrong++;
                if (nr) { n1 = fminf(n1, v[i]); x1 = fmaxf(x1, v[i]); } else { n2 = fminf(n2, v[i]); x2 = fmaxf(x2, v[i]); } }
            two = k1 > 0 && k2 > 0 && wrong * 60 <= n && x1 <= n1 * c->jump + 1e-4f && x2 <= n2 * c->jump + 1e-4f; }
        if (s > c->min && !two) { int h = s / 2; cut(c, x0, y0, h); cut(c, x0 + h, y0, h); cut(c, x0, y0 + h, h); cut(c, x0 + h, y0 + h, h); return; }
    }
    if (brk) {          // an edge runs through the smallest square: it is drawn twice, the nearer surface with its own pixels and the farther one with the rest
        int more; float cutw = gap(v, n, c->jump, &more);
        if (more && s > 4 && c->near) { int h = s / 2; cut(c, x0, y0, h); cut(c, x0 + h, y0, h); cut(c, x0, y0 + h, h); cut(c, x0 + h, y0 + h, h); return; }
        // (and two pixels all round it, for a piece is drawn a little larger than its square)
        if (c->near) for (int y = y0 - 2; y <= y0 + s + 1 && y < c->H; y++) for (int x = x0 - 2; x <= x0 + s + 1 && x < c->W; x++) { if (x < 0 || y < 0) continue;
            int own = x >= x0 && y >= y0 && x < x0 + s && y < y0 + s; unsigned char *m = &c->near[y * c->W + x]; if (own || *m < 1) *m = (c->w[y * c->W + x] >= cutw ? 2 : 1) | (own ? 4 : 0); else if (!(*m & 4)) *m = c->w[y * c->W + x] >= cutw ? 2 : 1; }
        for (int far = 0; far < 2; far++) {
            float L0 = far ? -1 : cutw, L1 = far ? cutw * 0.999999f : 1e9, h2 = 0.5f * s, top = far ? cutw : hi; if (!plane(v, px, py, n, L0, L1, cx, cy, &a, &bx, &by)) continue;
            float mn = 1e9, mxx = 0; for (int k = 0; k < n; k++) if (v[k] >= L0 && v[k] <= L1) { if (v[k] < mn) mn = v[k]; if (v[k] > mxx) mxx = v[k]; }
            if (mxx > mn * c->jump + 1e-4f) {      // a third surface in the same square: flat, at the depth most of its pixels have
                float m2 = sqrtf(fmaxf(mn, mxx * 0.05f) * mxx), su = 0, sl = 0; int nu = 0, nl = 0; for (int k = 0; k < n; k++) if (v[k] >= L0 && v[k] <= L1) { if (v[k] >= m2) { su += v[k]; nu++; } else { sl += v[k]; nl++; } }
                a = nu * 2 >= nl ? su / nu : sl / nl; add(c, x0, y0, s, far ? 2 : 1, a, 0, 0); continue; }
            float lim = (mxx - mn) / h2; bx = fmaxf(-lim, fminf(lim, bx)); by = fmaxf(-lim, fminf(lim, by)); a = fmaxf(mn, fminf(mxx, a));
            if (a - (fabsf(bx) + fabsf(by)) * h2 < 0 || a + (fabsf(bx) + fabsf(by)) * h2 > top * 1.2f) bx = by = 0;
            add(c, x0, y0, s, far ? 2 : 1, a, bx, by); }
        return;
    } else { plane(v, px, py, n, -1, 1e9, cx, cy, &a, &bx, &by); }
    float m = fabsf(bx) + fabsf(by); if (a - m * 0.5f * s < 0) { bx = by = 0; }
    add(c, x0, y0, s, flag, a, bx, by);
}
int quads(const float *w, const unsigned char *use, int W, int H, float f, float B, float side, float tol, float jump, int big, int small, Quad *q, int cap, unsigned char *near) {
    Ctx c = { near, w, use, W, H, f, B, side, tol, jump, small, q, 0, cap };
    for (int y = 0; y < H; y += big) for (int x = 0; x < W; x += big) cut(&c, x, y, big);
    if (near) for (long i = 0; i < (long)W * H; i++) near[i] &= 3;
    return c.n;
}
// The drawing: pieces of view V (its axes and place R, p given in the live camera's axes) into a z-buffer (1/z, bigger is nearer).
// pix: the view's picture coordinates of what is seen, there: which piece's flag + 1. grow: every piece is drawn this much larger, so no crack shows.
// M: 3x3 row-major, view axes (right, down, forward) to live camera axes (right, down, forward); t: the view's place in live axes.
void draw(const Quad *q, int n, int VW, int VH, float vf, const float *M, const float *t, float f, int W, int H, float grow, int layer, const unsigned char *near, float *zb, float *uv, unsigned char *what) {
    #pragma omp parallel for schedule(static)
    for (int band = 0; band < 8; band++) { int Y0 = H * band / 8, Y1 = H * (band + 1) / 8;
    for (int i = 0; i < n; i++) {
        float x0 = q[i].x - grow, y0 = q[i].y - grow, x1 = q[i].x + q[i].s + grow, y1 = q[i].y + q[i].s + grow, cx = q[i].x + q[i].s * 0.5f, cy = q[i].y + q[i].s * 0.5f;
        float X[4], Y[4], Q[4], U[4] = { x0, x1, x1, x0 }, V[4] = { y0, y0, y1, y1 }; int out = 0;
        for (int k = 0; k < 4; k++) {
            float w = q[i].w0 + q[i].wx * (U[k] - cx) + q[i].wy * (V[k] - cy); if (w < 5e-5f) w = 5e-5f;       // (the sky: 20 km)
            float dx = (U[k] - VW * 0.5f) / vf, dy = (V[k] - VH * 0.5f) / vf;
            float a = M[0] * dx + M[1] * dy + M[2] + t[0] * w, b = M[3] * dx + M[4] * dy + M[5] + t[1] * w, c = M[6] * dx + M[7] * dy + M[8] + t[2] * w;   // (all times 1/w)
            if (c < 0.02f) { out = 1; break; }
            X[k] = a / c * f + W * 0.5f; Y[k] = b / c * f + H * 0.5f; Q[k] = w / c; U[k] = U[k]; }      // Q: 1/z in the live camera
        if (out) continue;
        // 1/z and uv/z are linear on the screen
        float C[4]; for (int k = 0; k < 4; k++) { float w = q[i].w0 + q[i].wx * (U[k] - cx) + q[i].wy * (V[k] - cy); if (w < 5e-5f) w = 5e-5f; C[k] = Q[k] / w; }   // 1/c
        static const int tri[2][3] = { { 0, 1, 2 }, { 0, 2, 3 } };
        for (int g = 0; g < 2; g++) { int A = tri[g][0], Bv = tri[g][1], D = tri[g][2];
            float ar = (X[Bv] - X[A]) * (Y[D] - Y[A]) - (X[D] - X[A]) * (Y[Bv] - Y[A]); if (ar <= 1e-6f) continue;
            float ia = 1 / ar; int mx = (int)ceilf(fmaxf(0.f, fminf(X[A], fminf(X[Bv], X[D])) - 0.5f)), Mx = (int)floorf(fminf(W - 1.f, fmaxf(X[A], fmaxf(X[Bv], X[D])) - 0.5f));
            int my = (int)ceilf(fmaxf((float)Y0, fminf(Y[A], fminf(Y[Bv], Y[D])) - 0.5f)), My = (int)floorf(fminf(Y1 - 1.f, fmaxf(Y[A], fmaxf(Y[Bv], Y[D])) - 0.5f));
            for (int y = my; y <= My; y++) for (int x = mx; x <= Mx; x++) { float pX = x + 0.5f, pY = y + 0.5f;
                float l1 = ((pX - X[A]) * (Y[D] - Y[A]) - (X[D] - X[A]) * (pY - Y[A])) * ia, l2 = ((X[Bv] - X[A]) * (pY - Y[A]) - (pX - X[A]) * (Y[Bv] - Y[A])) * ia, l0 = 1 - l1 - l2;
                if (l0 < 0 || l1 < 0 || l2 < 0) continue;
                float z = l0 * Q[A] + l1 * Q[Bv] + l2 * Q[D]; size_t o = (size_t)y * W + x; if (z <= zb[o]) continue;
                float ic = l0 * C[A] + l1 * C[Bv] + l2 * C[D], pu = (l0 * U[A] * C[A] + l1 * U[Bv] * C[Bv] + l2 * U[D] * C[D]) / ic, pv = (l0 * V[A] * C[A] + l1 * V[Bv] * C[Bv] + l2 * V[D] * C[D]) / ic;
                if (near && (q[i].flag & 7) && (q[i].flag & 7) < 3) {      // the cut-out: its alpha, between the pixels, over a half
                    pu = fmaxf(q[i].x + 0.5f, fminf(q[i].x + q[i].s - 0.5f, pu)); pv = fmaxf(q[i].y + 0.5f, fminf(q[i].y + q[i].s - 0.5f, pv)); float gx = pu - 0.5f, gy = pv - 0.5f;      /* (it keeps to its own pixels: the next square may call the same pixel by another name) */ int ix = (int)floorf(gx), iy = (int)floorf(gy); float tx = gx - ix, ty = gy - iy, al = 0;
                    for (int dy = 0; dy < 2; dy++) for (int dx = 0; dx < 2; dx++) { int sx = ix + dx, sy = iy + dy; sx = sx < 0 ? 0 : sx >= VW ? VW - 1 : sx; sy = sy < 0 ? 0 : sy >= VH ? VH - 1 : sy; al += (dx ? tx : 1 - tx) * (dy ? ty : 1 - ty) * (near[sy * VW + sx] != 1); }
                    if (((q[i].flag & 7) == 1) != (al >= 0.5f)) continue; }
                zb[o] = z; uv[2 * o] = pu; uv[2 * o + 1] = pv; what[o] = (q[i].flag & 7) > 2 ? (q[i].flag & 7) - 1 : layer; }
        } } }
}
