#include <math.h>
#include <stdlib.h>
typedef struct { float pos[3], r[3], u[3], f[3], tx, ty; int W, H; const unsigned char *pic; const float *h; } View;
static inline float ss(float a, float b, float x) { x = (x - a) / (b - a); x = x < 0 ? 0 : x > 1 ? 1 : x; return x * x * (3 - 2 * x); }
/* h: 1 on the sea's own pieces, 0 elsewhere. grid: x0 + i dx, y0 + j dx at height lev; acc: M*N*4 (bgr sum, weight): the finest picture counts most; soft: the same with all pictures nearly alike (its light has no seams) */
void sea(const View *w, float x0, float y0, float dx, int M, int N, float lev, float reach, float *acc, float *soft) {
    int j0 = (w->pos[1] - reach - y0) / dx, j1 = (w->pos[1] + reach - y0) / dx, i0 = (w->pos[0] - reach - x0) / dx, i1 = (w->pos[0] - 8 - x0) / dx; if (j0 < 0) j0 = 0; if (j1 > N) j1 = N; if (i0 < 0) i0 = 0; if (i1 > M) i1 = M;
    #pragma omp parallel for schedule(dynamic, 32)
    for (int j = j0; j < j1; j++) for (int i = i0; i < i1; i++) { float d[3] = { x0 + (i + .5f) * dx - w->pos[0], y0 + (j + .5f) * dx - w->pos[1], lev - w->pos[2] }, z = d[0] * w->f[0] + d[1] * w->f[1] + d[2] * w->f[2]; if (z < 5) continue;
        float x = (d[0] * w->r[0] + d[1] * w->r[1] + d[2] * w->r[2]) / z / w->tx, y = (d[0] * w->u[0] + d[1] * w->u[1] + d[2] * w->u[2]) / z / w->ty; if (fabsf(x) > .97f || fabsf(y) > .97f) continue;
        float X = (x * .5f + .5f) * w->W, Y = (.5f - y * .5f) * w->H; int xi = X, yi = Y; if (xi < 4 || yi < 4 || xi >= w->W - 4 || yi >= w->H - 4) continue;
        const float *h = w->h + (size_t)yi * w->W + xi; if (h[0] <= 0 || h[-3] <= 0 || h[3] <= 0 || h[-3 * w->W] <= 0 || h[3 * w->W] <= 0) continue;
        float dist = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]), dens = w->W / (2 * w->tx) / z * (-d[2] / dist), q = dens * dens * ss(.97f, .8f, fabsf(x)) * ss(.97f, .8f, fabsf(y)); q *= q;
        X -= .5f; Y -= .5f; int xa = X, ya = Y; float a = X - xa, b = Y - ya; const unsigned char *A = w->pic + 4 * ((size_t)ya * w->W + xa), *B = A + 4 * w->W; float *o = acc + 4 * ((size_t)j * M + i), *O = soft + 4 * ((size_t)j * M + i), r = sqrtf(sqrtf(q));
        for (int e = 0; e < 3; e++) { float t = (A[e] * (1 - a) + A[4 + e] * a) * (1 - b) + (B[e] * (1 - a) + B[4 + e] * a) * b; o[e] += q * t; O[e] += r * t; } o[3] += q; O[3] += r; } }
