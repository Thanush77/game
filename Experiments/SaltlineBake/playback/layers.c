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
// ---- soft edges (24 December, PB_SOFT): how much of each edge pixel the nearer thing covers, and its colour without what lies behind it mixed in.
// raw: 1/z as rendered (one value a pixel); wd: the same with outlines widened by a pixel; near: 2 the nearer half of its square, 1 the farther one, 0 no edge.
// pic: b g r; out: b g r and the cover (0 to 255). Put over what lies behind, out gives pic back again. alone: 1 where a pixel shows nothing but its own surface.
void matte(const float *raw, const float *wd, unsigned char *near, const unsigned char *pic, int W, int H, float jump, unsigned char *out, unsigned char *alone, unsigned char *under) {          // under: b g r of what lies behind an edge pixel, 255 where it is known
    unsigned char *skin = calloc(W * (size_t)H, 1);          // the picture's filter reaches a pixel further than the widened outline: these still show a little of the nearer thing
    #pragma omp parallel for schedule(static)
    for (int y = 1; y < H - 1; y++) for (int x = 1; x < W - 1; x++) { size_t p = y * (size_t)W + x; for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) if (wd[p + j * (long)W + i] > wd[p] * jump + 1e-4f) skin[p] = 1; }
    #pragma omp parallel for schedule(dynamic, 16)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { size_t p = y * (size_t)W + x; float w = wd[p]; unsigned char *o = out + p * 4; const unsigned char *C = pic + p * 3; o[0] = C[0]; o[1] = C[1]; o[2] = C[2]; o[3] = near[p] == 1 ? 0 : 255;
        int edge = 0; float cover = 0, sum = 0;          // cover: the share of near values round it, the middle counted most
        for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) { int a = x + i, b = y + j; if (a < 0 || b < 0 || a >= W || b >= H) continue; size_t q = b * (size_t)W + a; float k = (2 - (i != 0)) * (2 - (j != 0)); int far = raw[q] * jump + 1e-4f < w; if (far) edge = 1; else cover += k; sum += k; }
        alone[p] = !edge && !skin[p]; under[p * 4 + 3] = 0;
        if (skin[p] && raw[p] * jump + 1e-4f >= w) {          // its colour from the clean ones of its own surface
            float s = 0, v[3] = {0}; for (int j = -4; j <= 4; j++) for (int i = -4; i <= 4; i++) { int a = x + i, b = y + j; if (a < 0 || b < 0 || a >= W || b >= H) continue; size_t q = b * (size_t)W + a; if (skin[q] || wd[q] > w * jump + 1e-4f || w > wd[q] * jump + 1e-4f || raw[q] * jump + 1e-4f < w) continue; float k = 1.f / (i * i + j * j + 0.1f); k *= k; for (int c = 0; c < 3; c++) v[c] += k * pic[q * 3 + c]; s += k; }
            if (s > 0) { if (!edge) for (int c = 0; c < 3; c++) o[c] = v[c] / s + 0.5f; } }
        if (near[p] == 1 || !edge) continue; cover /= sum;
        float F[3] = {0}, B[3] = {0}, nf = 0, nb = 0, bw = 0;
        for (int r = 3; r <= 7 && nb < 1; r += 2) { nb = 0; B[0] = B[1] = B[2] = 0; for (int j = -r; j <= r; j++) for (int i = -r; i <= r; i++) { int a = x + i, b = y + j; if (a < 0 || b < 0 || a >= W || b >= H) continue; size_t q = b * (size_t)W + a; if (wd[q] * jump + 1e-4f >= w || skin[q] || (near[q] == 2 && r < 5)) continue; float k = 1.f / (i * i + j * j); for (int c = 0; c < 3; c++) B[c] += k * pic[q * 3 + c]; nb += k; }
            if (nb > 0) { for (int c = 0; c < 3; c++) B[c] /= nb; nb = 1; } }
        // (thin blades close together leave no clean pixel between them: then what the rays that went past them saw, mixed as it is)
        int thin = nb < 1; for (int r = 2; r <= 4 && nb < 1; r += 2) { nb = 0; B[0] = B[1] = B[2] = 0; for (int j = -r; j <= r; j++) for (int i = -r; i <= r; i++) { int a = x + i, b = y + j; if (a < 0 || b < 0 || a >= W || b >= H || !(i || j)) continue; size_t q = b * (size_t)W + a; if (raw[q] * jump + 1e-4f >= w) continue; float k = 1.f / (i * i + j * j); for (int c = 0; c < 3; c++) B[c] += k * pic[q * 3 + c]; nb += k; }
            if (nb > 0) { for (int c = 0; c < 3; c++) B[c] /= nb; nb = 1; } }
        if (nb < 1) { o[3] = 255 * fmaxf(cover, raw[p] * jump + 1e-4f < w ? 0 : 0.6f); continue; }
        for (int c = 0; c < 3; c++) under[p * 4 + c] = B[c] + 0.5f; under[p * 4 + 3] = thin ? 128 : 255;
        for (int j = -3; j <= 3; j++) for (int i = -3; i <= 3; i++) { int a = x + i, b = y + j; if (a < 1 || b < 1 || a >= W - 1 || b >= H - 1) continue; size_t q = b * (size_t)W + a; float v = raw[q]; if (v * jump + 1e-4f < w || v > w * 1.3f) continue;
            int pure = 1; for (int n = -1; n <= 1 && pure; n++) for (int m = -1; m <= 1; m++) if (raw[q + n * (long)W + m] * jump + 1e-4f < v) { pure = 0; break; }
            if (!pure) continue; float k = 1.f / (i * i + j * j + 0.5f); for (int c = 0; c < 3; c++) F[c] += k * pic[q * 3 + c]; nf += k; }
        if (nf > 0) for (int c = 0; c < 3; c++) F[c] /= nf;
        else {          // a thing thinner than two pixels: its colour is the one furthest from what lies behind
            float best = -1; for (int j = -2; j <= 2; j++) for (int i = -2; i <= 2; i++) { int a = x + i, b = y + j; if (a < 0 || b < 0 || a >= W || b >= H) continue; size_t q = b * (size_t)W + a; if (raw[q] * jump + 1e-4f < w && (i || j)) continue; float d = 0; for (int c = 0; c < 3; c++) { float e = pic[q * 3 + c] - B[c]; d += e * e; } if (d > best) { best = d; for (int c = 0; c < 3; c++) F[c] = pic[q * 3 + c]; } } }
        float dd = 0, dc = 0; for (int c = 0; c < 3; c++) { float e = F[c] - B[c]; dd += e * e; dc += e * (C[c] - B[c]); }
        int hit = raw[p] * jump + 1e-4f >= w; float al = dd > 1 ? dc / dd : cover, sure = sqrtf(dd); sure = (sure - 15) / 35; sure = sure < 0 ? 0 : sure > 1 ? 1 : sure; al = al < 0 ? 0 : al > 1 ? 1 : al; if (hit && !thin && cover > 0.5f && al < 0.25f) al = 0.25f;
        al = al * sure + (thin ? cover * 0.7f : hit ? fmaxf(cover, 0.5f) : fminf(cover, 0.5f)) * (1 - sure);
        // (never so little that no colour could give the picture's own back)
        for (int c = 0; c < 3; c++) { float d = C[c] - B[c], m = d > 0 ? d / fmaxf(255 - B[c], 1) : -d / fmaxf(B[c], 1); if (m > al) al = m; }
        if (al < 0.06f) { o[3] = 0; continue; }
        if (al > 0.95f) al = 1;
        for (int c = 0; c < 3; c++) { float v = (C[c] - (1 - al) * B[c]) / al; v = fmaxf(F[c] - 90, fminf(F[c] + 90, v)); o[c] = v < 0 ? 0 : v > 255 ? 255 : v + 0.5f; }
        o[3] = 255 * al + 0.5f; }
    free(skin);
}
// Undergrowth, weeds, a hedge: hundreds of blades each at its own depth, a pixel or three wide. Moved each by its own, a clump falls to dust between two views.
// So blades that stand near one another in depth (closer than `band` in ln) are brought to one depth where they are the most: a clump moves as one.
// kind: 1 what is a plant (nothing else is touched)
void clump(const float *w, const unsigned char *kind, int W, int H, int R, float band, int turns, float *out) {
    float *a = malloc(sizeof(float) * W * H), *b = malloc(sizeof(float) * W * H); for (long i = 0; i < (long)W * H; i++) a[i] = w[i] > 1e-3f ? logf(w[i]) : -99;
    for (int t = 0; t < turns; t++) {
        #pragma omp parallel for schedule(dynamic, 16)
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { size_t p = y * (size_t)W + x; b[p] = a[p]; if (kind[p] != 1 || a[p] < -50) continue; float s = 1, v = a[p];
            for (int j = -R; j <= R; j += 2) for (int i = -R; i <= R; i += 2) { int c = x + i, d = y + j; if (c < 0 || d < 0 || c >= W || d >= H) continue; size_t q = d * (size_t)W + c; if (kind[q] != 1) continue; float e = fabsf(a[q] - a[p]); if (e >= band) continue; float k = 1 - e / band; s += k; v += k * a[q]; }
            b[p] = v / s; }
        float *c = a; a = b; b = c; }
    for (long i = 0; i < (long)W * H; i++) out[i] = a[i] < -50 ? w[i] : expf(a[i]); free(a); free(b);
}
// A plant's pixel that stands alone in the depth (at most two like it round it: a ray that met one hair of grass) goes with what is round it.
void lonely(const float *w, const unsigned char *kind, int W, int H, float *out) {
    #pragma omp parallel for schedule(static)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { size_t p = y * (size_t)W + x; out[p] = w[p]; if (kind[p] != 1 || x < 2 || y < 2 || x >= W - 2 || y >= H - 2) continue;
        float v[25]; int n = 0, like = 0; for (int j = -2; j <= 2; j++) for (int i = -2; i <= 2; i++) { float q = w[p + j * (long)W + i]; v[n++] = q; if (q * 1.12f >= w[p]) like++; }
        if (like > 3) continue; for (int a = 0; a <= 12; a++) for (int b = a + 1; b < 25; b++) if (v[b] < v[a]) { float t = v[a]; v[a] = v[b]; v[b] = t; } out[p] = v[12]; }
}
