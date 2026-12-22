// SALTLINE phone view: a plain z-buffer rasteriser for one tile of a published level (what the phone holds), so a frame of the
// level's own data can be looked at without a phone. Attributes per corner: u v (picture), lu lv (light), nx ny nz.
// build: gcc -O3 -march=native -ffast-math -shared -fPIC raster.c -o raster.so
#include <math.h>
#include <stdlib.h>
typedef struct { float x, y, z; float a[7]; } V;       // view space: x right, y up, z forward (depth)
static int clip_near(const V *in, int n, V *out, float nz) {
    int m = 0;
    for (int i = 0; i < n; i++) {
        const V *p = &in[i], *q = &in[(i + 1) % n]; int pi = p->z >= nz, qi = q->z >= nz;
        if (pi) out[m++] = *p;
        if (pi != qi) { float t = (nz - p->z) / (q->z - p->z); V r; r.x = p->x + (q->x - p->x) * t; r.y = p->y + (q->y - p->y) * t; r.z = nz;
            for (int k = 0; k < 7; k++) r.a[k] = p->a[k] + (q->a[k] - p->a[k]) * t; out[m++] = r; }
    }
    return m;
}
// P: n*3 view-space positions; A: n*7 attributes; I: m*3; tm: material of each triangle; alpha[mat]: picture's alpha plane or NULL
// (aw, ah its size). Out, W*H each: zb (depth, start at 1e30), om (material, start -1), ot (tile), oa (7 attributes).
void raster(int W, int H, float focal, const float *P, const float *A, const unsigned *I, int m, const int *tm,
            const unsigned char **alpha, const int *aw, const int *ah, int tile, float *zb, int *om, int *ot, float *oa) {
    const float nz = 0.12f, cx = W * 0.5f, cy = H * 0.5f;
    for (int t = 0; t < m; t++) {
        V tri[3], poly[8];
        for (int c = 0; c < 3; c++) { unsigned i = I[t * 3 + c]; tri[c].x = P[i * 3]; tri[c].y = P[i * 3 + 1]; tri[c].z = P[i * 3 + 2]; for (int k = 0; k < 7; k++) tri[c].a[k] = A[i * 7 + k]; }
        if (tri[0].z < nz && tri[1].z < nz && tri[2].z < nz) continue;
        int n = clip_near(tri, 3, poly, nz); if (n < 3) continue;
        int mat = tm[t]; const unsigned char *al = alpha[mat]; int AW = aw[mat], AH = ah[mat];
        float sx[8], sy[8], iz[8];
        for (int i = 0; i < n; i++) { iz[i] = 1.0f / poly[i].z; sx[i] = cx + focal * poly[i].x * iz[i]; sy[i] = cy - focal * poly[i].y * iz[i]; }
        for (int f = 1; f + 1 < n; f++) {
            int ia = 0, ib = f, ic = f + 1;
            float x0 = sx[ia], y0 = sy[ia], x1 = sx[ib], y1 = sy[ib], x2 = sx[ic], y2 = sy[ic];
            float area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0); if (fabsf(area) < 1e-9f) continue;
            float mnx = fminf(x0, fminf(x1, x2)), mxx = fmaxf(x0, fmaxf(x1, x2)), mny = fminf(y0, fminf(y1, y2)), mxy = fmaxf(y0, fmaxf(y1, y2));
            if (mxx < 0 || mnx > W || mxy < 0 || mny > H) continue;
            int X0 = mnx < 0 ? 0 : (int)mnx, X1 = mxx > W - 1 ? W - 1 : (int)mxx, Y0 = mny < 0 ? 0 : (int)mny, Y1 = mxy > H - 1 ? H - 1 : (int)mxy;
            float inv = 1.0f / area;
            for (int y = Y0; y <= Y1; y++) for (int x = X0; x <= X1; x++) {
                float px = x + 0.5f, py = y + 0.5f;
                float w0 = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) * inv, w1 = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) * inv, w2 = 1.0f - w0 - w1;
                if (w0 < 0 || w1 < 0 || w2 < 0) continue;
                float q0 = w0 * iz[ia], q1 = w1 * iz[ib], q2 = w2 * iz[ic], qs = q0 + q1 + q2; float z = 1.0f / qs; int o = y * W + x;
                if (z >= zb[o]) continue;
                q0 *= z; q1 *= z; q2 *= z;
                float u = q0 * poly[ia].a[0] + q1 * poly[ib].a[0] + q2 * poly[ic].a[0], v = q0 * poly[ia].a[1] + q1 * poly[ib].a[1] + q2 * poly[ic].a[1];
                if (al) { float fu = u - floorf(u), fv = v - floorf(v); int tx = (int)(fu * AW), ty = (int)(fv * AH); if (tx >= AW) tx = AW - 1; if (ty >= AH) ty = AH - 1; if (al[ty * AW + tx] < 128) continue; }
                zb[o] = z; om[o] = mat; ot[o] = tile; float *d = oa + (size_t)o * 7; d[0] = u; d[1] = v;
                for (int k = 2; k < 7; k++) d[k] = q0 * poly[ia].a[k] + q1 * poly[ib].a[k] + q2 * poly[ic].a[k];
            }
        }
    }
}
