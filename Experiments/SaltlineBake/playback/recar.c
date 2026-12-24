// SALTLINE playback, the car in surfaces (24 December 2026): a height field (1/depth over the picture) as a crack-free triangle mesh, fine where it
// bends and coarse where it is flat (right-angled triangles halved at their long side, after Evans, Kirkpatrick and Townsend).
// gcc -O3 -shared -fPIC recar.c -o recar.so
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const float *w, *k; const unsigned *sum; int N, G, least; float *err; float most; int *id; int *vx, *tri; int nv, nt, capv, capt; } M;
static int used(M *m, int ax, int ay, int bx, int by, int cx, int cy) {          // does the surface have a pixel in the triangle's box?
    int x0 = ax < bx ? ax : bx, x1 = ax > bx ? ax : bx, y0 = ay < by ? ay : by, y1 = ay > by ? ay : by; if (cx < x0) x0 = cx; if (cx > x1) x1 = cx; if (cy < y0) y0 = cy; if (cy > y1) y1 = cy;
    const unsigned *s = m->sum; int G = m->G; return s[y1 * G + x1] - s[y0 * G + x1] - s[y1 * G + x0] + s[y0 * G + x0] > 0; }
static int vert(M *m, int x, int y) { int *i = &m->id[y * m->G + x]; if (*i < 0) { if (m->nv < m->capv) { m->vx[2 * m->nv] = x; m->vx[2 * m->nv + 1] = y; } *i = m->nv++; } return *i; }
static void go(M *m, int ax, int ay, int bx, int by, int cx, int cy) {
    if (!used(m, ax, ay, bx, by, cx, cy)) return;
    int mx = (ax + bx) >> 1, my = (ay + by) >> 1;
    if (abs(ax - cx) + abs(ay - cy) > 1 && m->err[my * m->G + mx] > m->most) { go(m, cx, cy, ax, ay, mx, my); go(m, bx, by, cx, cy, mx, my); return; }
    int a = vert(m, ax, ay), b = vert(m, bx, by), c = vert(m, cx, cy); if (m->nt < m->capt) { m->tri[3 * m->nt] = a; m->tri[3 * m->nt + 1] = b; m->tri[3 * m->nt + 2] = c; } m->nt++;
}
// w: 1/depth at the corners of an N x N field of pixels (N a power of two; (N+1) x (N+1) values); k: how many pixels an error of 1 in w moves a point;
// use: which pixels the surface has (N x N); least: no side shorter than this (and none longer than 24). Out: corners (x, y) and triangles. Returns the number of triangles.
int mesh(const float *w, const float *k, const unsigned char *use, int N, float most, int least, int *vx, int capv, int *tri, int capt, int *nv) {
    int G = N + 1; M m = { w, k, 0, N, G, least, 0, most, 0, vx, tri, 0, 0, capv, capt };
    unsigned *s = calloc((size_t)G * G, 4); for (int y = 0; y < N; y++) { unsigned r = 0; for (int x = 0; x < N; x++) { r += use[y * N + x] != 0; s[(y + 1) * G + x + 1] = s[y * G + x + 1] + r; } } m.sum = s;
    m.err = calloc((size_t)G * G, 4); m.id = malloc((size_t)G * G * 4); memset(m.id, 255, (size_t)G * G * 4);
    long all = (long)N * N * 2 - 2, parents = all - (long)N * N;
    for (long i = all - 1; i >= 0; i--) {
        long id = i + 2; int ax = 0, ay = 0, bx = 0, by = 0, cx = 0, cy = 0; if (id & 1) bx = by = cx = N; else ax = ay = cy = N;
        while ((id >>= 1) > 1) { int mx = (ax + bx) >> 1, my = (ay + by) >> 1; if (id & 1) { bx = ax; by = ay; ax = cx; ay = cy; } else { ax = bx; ay = by; bx = cx; by = cy; } cx = mx; cy = my; }
        int mx = (ax + bx) >> 1, my = (ay + by) >> 1, o = my * G + mx; int leg = abs(ax - cx) + abs(ay - cy); float e = 0;
        if (leg > least) { e = leg > 24 ? 1e9f : fabsf((w[ay * G + ax] + w[by * G + bx]) * 0.5f - w[o]) * k[o]; if (!used(&m, ax, ay, bx, by, cx, cy)) e = 0; }
        if (i < parents) { int lx = (ax + cx) >> 1, ly = (ay + cy) >> 1, rx = (bx + cx) >> 1, ry = (by + cy) >> 1; e = fmaxf(e, fmaxf(m.err[ly * G + lx], m.err[ry * G + rx])); }
        if (e > m.err[o]) m.err[o] = e;
    }
    go(&m, 0, 0, N, N, N, 0); go(&m, N, N, 0, 0, 0, N); free(s); free(m.err); free(m.id); *nv = m.nv; return m.nt;
}
