#include <math.h>
#include <stdlib.h>
#include <string.h>
static inline float ss(float a, float b, float x) { x = (x - a) / (b - a); x = x < 0 ? 0 : x > 1 ? 1 : x; return x * x * (3 - 2 * x); }
static inline float cl(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static float sheen(const float *d, int all) {
    float g = 1 - cl(-d[2], 0, 1), S[3] = { -0.37489f, 0.55580f, 0.74198f }, h[3] = { S[0] - d[0], S[1] - d[1], S[2] - d[2] }, l = sqrtf(h[0] * h[0] + h[1] * h[1] + h[2] * h[2]), n = cl(h[2] / l, 0, 1), s = d[0] * S[0] + d[1] * S[1] + d[2] * S[2], n8 = powf(n, 8), n32 = n8 * n8 * n8 * n8, n128 = n32 * n32 * n32 * n32, x = d[0], y = d[1];
    if (!all) return 0.4523f * g * g - 0.2659f * powf(g, 5) + 0.1771f * n8 + 0.3415f * n32 - 0.0947f * n128 - 0.1492f * s + 0.4567f * s * s + 0.9262f * s * s * s;
    return 0.1425f * g + 0.0265f * g * g - 0.0111f * powf(g, 5) + 0.2953f * n8 + 0.0431f * n32 - 0.0248f * n128 + 0.0277f * s + 0.2125f * s * s + 0.3071f * s * s * s + 0.1069f * s * s * s * s + 0.0215f * s * g + 0.0594f * x - 0.1002f * y - 0.0033f * x * x + 0.0023f * x * y - 0.0936f * x * g + 0.1304f * y * g;
}

typedef struct { float pos[3], r[3], u[3], f[3], tx, ty; int W, H; const unsigned char *pic; const float *h; } View;
/* rows: along (N), across (M); P: place of each texel is C + n l; cen: N x 6 (centre xyz, left xyz) */
void ortho(const View *v, int nv, const float *cen, int N, int M, float l0, float dl, float *out, float *wsum, const float *ref, float *soft) {
    #pragma omp parallel for schedule(dynamic, 16)
    for (int j = 0; j < N; j++) { const float *c = cen + 6 * j; float o[3], g = 1; (void)g;
        for (int i = 0; i < M; i++) { float l = l0 + i * dl, p[3] = { c[0] + c[3] * l, c[1] + c[4] * l, c[2] + c[5] * l }, sum = 0, best = 0, sm[3] = { 0, 0, 0 }, ssum = 0; o[0] = o[1] = o[2] = 0;
            if (l < -3.0f) p[2] -= (-3.0f - l) * 0.03f; if (l > 6.4f) p[2] -= (l - 6.4f) * 0.05f;
            for (int k = 0; k < nv; k++) { const View *w = v + k; float d[3] = { p[0] - w->pos[0], p[1] - w->pos[1], p[2] - w->pos[2] }, z = d[0] * w->f[0] + d[1] * w->f[1] + d[2] * w->f[2]; if (z < 0.3f) continue;
                float x = (d[0] * w->r[0] + d[1] * w->r[1] + d[2] * w->r[2]) / z / w->tx, y = (d[0] * w->u[0] + d[1] * w->u[1] + d[2] * w->u[2]) / z / w->ty; if (fabsf(x) > 0.985f || fabsf(y) > 0.985f) continue;
                float dist2 = d[0] * d[0] + d[1] * d[1] + d[2] * d[2], dist = sqrtf(dist2), dens = w->W / (2 * w->tx) / z * (-d[2] / dist); /* pixels a metre along the worst way */
                float q = dens / 200; q = q * q * q; q = q * q * ss(0.985f, 0.85f, fabsf(x)) * ss(0.985f, 0.85f, fabsf(y)); if (q < 1e-7f || q < best * 3e-5f) continue;
                float X = (x * 0.5f + 0.5f) * w->W, Y = (0.5f - y * 0.5f) * w->H; int xi = (int)X, yi = (int)Y; float h = w->h[(size_t)yi * w->W + xi] * z; if (h > 1.05f || h < 0.93f) continue;
                X -= 0.5f; Y -= 0.5f; int x0 = (int)X, y0 = (int)Y; if (x0 < 0) x0 = 0; if (y0 < 0) y0 = 0; int x1 = x0 + 1 < w->W ? x0 + 1 : x0, y1 = y0 + 1 < w->H ? y0 + 1 : y0; float a = X - x0, b = Y - y0; a = a < 0 ? 0 : a; b = b < 0 ? 0 : b;
                const unsigned char *A = w->pic + 4 * ((size_t)y0 * w->W + x0), *B = w->pic + 4 * ((size_t)y0 * w->W + x1), *D = w->pic + 4 * ((size_t)y1 * w->W + x0), *E = w->pic + 4 * ((size_t)y1 * w->W + x1); float t[3];
                for (int e = 0; e < 3; e++) t[e] = (A[e] * (1 - a) + B[e] * a) * (1 - b) + (D[e] * (1 - a) + E[e] * a) * b;
                float n[3] = { d[0] / dist, d[1] / dist, d[2] / dist }, rr[3] = { ref[0] * -c[4] * 0 + c[4] * ref[0], -c[3] * ref[0], ref[2] }; /* looking along the road and down */
                float ex = expf(sheen(rr, 1) - sheen(n, 1)); ex = ex < 0.7f ? 0.7f : ex > 1.4f ? 1.4f : ex; float wh = ss(0.5f, 0.8f, t[1] / 255); ex = ex * (1 - wh) + wh;
                for (int e = 0; e < 3; e++) o[e] += q * t[e] * ex; sum += q; if (q > best) best = q; float r = sqrtf(sqrtf(q)); for (int e = 0; e < 3; e++) sm[e] += r * t[e] * ex; ssum += r; }
            float *O = out + 3 * ((size_t)j * M + i); wsum[(size_t)j * M + i] = best; float *Q = soft + 3 * ((size_t)j * M + i); for (int e = 0; e < 3; e++) { O[e] = sum > 0 ? o[e] / sum : 0; Q[e] = ssum > 0 ? sm[e] / ssum : 0; } } }
}
