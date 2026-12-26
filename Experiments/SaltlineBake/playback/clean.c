// The pictures vote on each other's pieces (26 December 2026; clean.py). For every piece of a picture: is there really something, and of that colour?
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef struct { unsigned short x, y, s, flag; float w0, wx, wy; } Quad;
typedef struct { float pos[3], F[3], R[3], U[3], tx, ty; int W, H, w, h; float *near, *far; unsigned char *rgb; } Pic;          // near, far: the largest and least 1/depth in each 2 x 2 pixels; rgb: their mean colour
static inline float at(const Quad *q, float u, float v) { return q->w0 + q->wx * (u - q->x - .5f * q->s) + q->wy * (v - q->y - .5f * q->s); }
// near, far maps of a picture out of its own front pieces. a: its alpha (W x H)
void maps(const Quad *q, int n, const unsigned char *a, Pic *p) {
    int w = p->w, h = p->h; for (int i = 0; i < w * h; i++) p->near[i] = 0, p->far[i] = 9;
    for (int i = 0; i < n; i++) { int kind = q[i].flag & 7; if ((q[i].flag >> 3) == 3) continue; for (int y = q[i].y & ~1; y < q[i].y + q[i].s && y < p->H; y += 2) for (int x = q[i].x & ~1; x < q[i].x + q[i].s && x < p->W; x += 2) {
        if (x / 2 >= w || y / 2 >= h) continue; float z = at(q + i, x + 1, y + 1); if (z < 1e-7f) z = 1e-7f; int o = (y / 2) * w + x / 2;
        if (kind == 1) { int m = 0; for (int k = 0; k < 4; k++) { int X = x + (k & 1), Y = y + (k >> 1); if (X < p->W && Y < p->H && a[Y * p->W + X] > m) m = a[Y * p->W + X]; } if (m < 40) continue; }
        if (kind == 2) { int m = 255; for (int k = 0; k < 4; k++) { int X = x + (k & 1), Y = y + (k >> 1); if (X < p->W && Y < p->H && a[Y * p->W + X] < m) m = a[Y * p->W + X]; } if (m > 40) continue; }
        if (z > p->near[o]) p->near[o] = z; if (z < p->far[o]) p->far[o] = z; } } }
// how near is near: pixels round the place, and from how much farther on it counts as seen through (EM under nought: twice the tolerance)
static int R0 = 2; static float EM = -1; void strict(int r, float e) { R0 = r; EM = e; }
// votes of the pictures B[0..nb) on the pieces of A: out[5 * i]: samples, there (support), empty (seen through), same colour, other colour (sums over samples and pictures)
void vote(const Quad *q, int n, int front, const unsigned char *a, const unsigned char *pic, const unsigned char *back, int bw, int bh, const Pic *A, const Pic *B, int nb, float *out, float tol) {
    #pragma omp parallel for schedule(dynamic, 64)
    for (int i = 0; i < n; i++) { int kind = q[i].flag & 7; float *o = out + 5 * i; memset(o, 0, 20); int g = q[i].s >= 16 ? 4 : 3;
        for (int gy = 0; gy < g; gy++) for (int gx = 0; gx < g; gx++) { float u = q[i].x + (gx + .5f) * q[i].s / g, v = q[i].y + (gy + .5f) * q[i].s / g; int U = u, V = v; if (U >= A->W || V >= A->H) continue; int al = a[V * A->W + U];
            if (i < front && kind == 1 && al < 128) continue; if (i < front && kind == 2 && al > 40) continue; float w = at(q + i, u, v); if (w < 1e-5f) w = 1e-5f; float c[3];
            if (i < front) for (int k = 0; k < 3; k++) c[k] = pic[3 * (V * A->W + U) + k]; else { int X = u / A->W * bw, Y = v / A->H * bh; if (X >= bw) X = bw - 1; if (Y >= bh) Y = bh - 1; for (int k = 0; k < 3; k++) c[k] = back[3 * (Y * bw + X) + k]; }
            float ex = (u / A->W * 2 - 1) * A->tx, ey = (1 - v / A->H * 2) * A->ty, P[3]; for (int k = 0; k < 3; k++) P[k] = A->pos[k] + (A->F[k] + ex * A->R[k] + ey * A->U[k]) / w; float there = 0, empty = 0, same = 0, other = 0;
            for (int j = 0; j < nb; j++) { const Pic *b = B + j; float d[3] = { P[0] - b->pos[0], P[1] - b->pos[1], P[2] - b->pos[2] }, z = d[0] * b->F[0] + d[1] * b->F[1] + d[2] * b->F[2]; if (z < .4f) continue;
                float X = (d[0] * b->R[0] + d[1] * b->R[1] + d[2] * b->R[2]) / z / b->tx, Y = (d[0] * b->U[0] + d[1] * b->U[1] + d[2] * b->U[2]) / z / b->ty; if (fabsf(X) > .97f || fabsf(Y) > .97f) continue;
                int x = (X + 1) * .5f * b->w, y = (1 - Y) * .5f * b->h; if (x < 2 || y < 2 || x >= b->w - 2 || y >= b->h - 2) continue; float hi = 0, lo = 9, W = 1 / z; int hit = 0; float best = 1e9f;
                for (int yy = y - R0; yy <= y + R0; yy++) for (int xx = x - R0; xx <= x + R0; xx++) { int k = yy * b->w + xx; float N = b->near[k], M = b->far[k]; if (N <= 0) continue; if (N > hi) hi = N; if (M < lo) lo = M;
                    if (fabsf(N - W) < tol * W + 4e-4f || fabsf(M - W) < tol * W + 4e-4f) { hit = 1; const unsigned char *t = b->rgb + 3 * k; float e = fmaxf(fabsf(t[0] - c[0]), fmaxf(fabsf(t[1] - c[1]), fabsf(t[2] - c[2]))); if (e < best) best = e; } }
                if (hi <= 0) continue; if (hit) { there++; if (best < 38) same++; else other++; } else if (W > hi * (1 + (EM < 0 ? 2 * tol : EM)) + (EM < 0 ? 8e-4f : 3e-4f)) empty++; }
            o[0]++; o[1] += there; o[2] += empty; o[3] += same; o[4] += other; } } }
