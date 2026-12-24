// SALTLINE: rays through the car, its cabin and its driver (cabin.py uses it): a tree of boxes, looks, and the light at every corner.
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <omp.h>
typedef struct { float x, y, z; } V; typedef struct { float lo[3], hi[3]; int a, n; } N;          // n 0: two children a, a + 1; else n triangles from a
static V *p0, *e1, *e2, *vn[3]; static int *id, nt, nn; static N *nd; static int *tm; static float *mt;          // material: r g b rough metal kind (1 glass)
static inline V sub(V a, V b) { return (V){a.x - b.x, a.y - b.y, a.z - b.z}; } static inline V add(V a, V b) { return (V){a.x + b.x, a.y + b.y, a.z + b.z}; } static inline V mul(V a, float s) { return (V){a.x * s, a.y * s, a.z * s}; }
static inline float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; } static inline V cross(V a, V b) { return (V){a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; } static inline V unit(V a) { return mul(a, 1.f / sqrtf(dot(a, a) + 1e-20f)); }
static float *cen; static float *box;
static void grow(float *lo, float *hi, const float *b) { for (int k = 0; k < 3; k++) { if (b[k] < lo[k]) lo[k] = b[k]; if (b[k + 3] > hi[k]) hi[k] = b[k + 3]; } }
static float area(const float *lo, const float *hi) { float a = hi[0] - lo[0], b = hi[1] - lo[1], c = hi[2] - lo[2]; return a < 0 ? 0 : a * b + b * c + c * a; }
static void split(int at, int a, int n) {
    N *q = &nd[at]; for (int k = 0; k < 3; k++) { q->lo[k] = 1e9; q->hi[k] = -1e9; } float cl[3] = {1e9, 1e9, 1e9}, ch[3] = {-1e9, -1e9, -1e9};
    for (int i = a; i < a + n; i++) { grow(q->lo, q->hi, box + 6 * id[i]); for (int k = 0; k < 3; k++) { float c = cen[3 * id[i] + k]; if (c < cl[k]) cl[k] = c; if (c > ch[k]) ch[k] = c; } }
    q->a = a; q->n = n; if (n <= 3) return; enum { B = 16 }; float best = 1e30; int ax = -1, bs = 0;
    for (int k = 0; k < 3; k++) { if (ch[k] - cl[k] < 1e-7f) continue; float L[B][3], H[B][3]; int c[B] = {0}; for (int b = 0; b < B; b++) for (int j = 0; j < 3; j++) { L[b][j] = 1e9; H[b][j] = -1e9; } float s = B * 0.9999f / (ch[k] - cl[k]);
        for (int i = a; i < a + n; i++) { int b = (cen[3 * id[i] + k] - cl[k]) * s; c[b]++; grow(L[b], H[b], box + 6 * id[i]); }
        float ra[B]; int rc[B]; float l[3] = {1e9, 1e9, 1e9}, h[3] = {-1e9, -1e9, -1e9}; int m = 0; for (int b = B - 1; b > 0; b--) { m += c[b]; float t[6] = {L[b][0], L[b][1], L[b][2], H[b][0], H[b][1], H[b][2]}; if (c[b]) grow(l, h, t); ra[b] = area(l, h); rc[b] = m; }
        for (int j = 0; j < 3; j++) { l[j] = 1e9; h[j] = -1e9; } m = 0; for (int b = 0; b < B - 1; b++) { m += c[b]; float t[6] = {L[b][0], L[b][1], L[b][2], H[b][0], H[b][1], H[b][2]}; if (c[b]) grow(l, h, t); if (!m || !rc[b + 1]) continue; float w = area(l, h) * m + ra[b + 1] * rc[b + 1]; if (w < best) { best = w; ax = k; bs = b; } } }
    int i = a, j = a + n - 1; if (ax < 0) i = a + n / 2; else { float s = B * 0.9999f / (ch[ax] - cl[ax]); while (i <= j) { if ((int)((cen[3 * id[i] + ax] - cl[ax]) * s) <= bs) i++; else { int t = id[i]; id[i] = id[j]; id[j] = t; j--; } } } if (i == a || i == a + n) i = a + n / 2;
    int c = nn; nn += 2; q->a = c; q->n = 0; split(c, a, i - a); split(c + 1, i, a + n - i);
}
void build(int n, const float *P, const float *Nn, const int *m, const float *mats) {
    free(p0); free(id); free(nd); nt = n; p0 = malloc(sizeof(V) * n * 6); e1 = p0 + n; e2 = e1 + n; vn[0] = e2 + n; vn[1] = vn[0] + n; vn[2] = vn[1] + n; id = malloc(4 * n); nd = malloc(sizeof(N) * (2 * n + 2)); cen = malloc(12 * n); box = malloc(24 * n); tm = (int *)m; mt = (float *)mats;
    for (int i = 0; i < n; i++) { const float *q = P + 9 * i; id[i] = i; for (int k = 0; k < 3; k++) { float a = q[k], b = q[3 + k], c = q[6 + k]; box[6 * i + k] = fminf(a, fminf(b, c)); box[6 * i + 3 + k] = fmaxf(a, fmaxf(b, c)); cen[3 * i + k] = .5f * (box[6 * i + k] + box[6 * i + 3 + k]); } }
    nn = 1; split(0, 0, n); for (int i = 0; i < n; i++) { const float *q = P + 9 * id[i], *w = Nn + 9 * id[i]; V a = {q[0], q[1], q[2]}, b = {q[3], q[4], q[5]}, c = {q[6], q[7], q[8]}; p0[i] = a; e1[i] = sub(b, a); e2[i] = sub(c, a); for (int k = 0; k < 3; k++) vn[k][i] = (V){w[3 * k], w[3 * k + 1], w[3 * k + 2]}; } free(cen); free(box);
}
static int hit(V o, V d, float *t, float *u, float *v, int any) {
    int st[64], sp = 0, got = -1; st[sp++] = 0; V r = {1.f / (fabsf(d.x) < 1e-9f ? 1e-9f : d.x), 1.f / (fabsf(d.y) < 1e-9f ? 1e-9f : d.y), 1.f / (fabsf(d.z) < 1e-9f ? 1e-9f : d.z)};
    while (sp) { N *q = &nd[st[--sp]]; float a = (q->lo[0] - o.x) * r.x, b = (q->hi[0] - o.x) * r.x, l = fminf(a, b), h = fmaxf(a, b); a = (q->lo[1] - o.y) * r.y; b = (q->hi[1] - o.y) * r.y; l = fmaxf(l, fminf(a, b)); h = fminf(h, fmaxf(a, b)); a = (q->lo[2] - o.z) * r.z; b = (q->hi[2] - o.z) * r.z; l = fmaxf(l, fminf(a, b)); h = fminf(h, fmaxf(a, b));
        if (h < 0 || l > h || l > *t) continue; if (!q->n) { N *c = &nd[q->a]; V x = {c->lo[0] + c->hi[0] - 2 * o.x, c->lo[1] + c->hi[1] - 2 * o.y, c->lo[2] + c->hi[2] - 2 * o.z}, y = {c[1].lo[0] + c[1].hi[0] - 2 * o.x, c[1].lo[1] + c[1].hi[1] - 2 * o.y, c[1].lo[2] + c[1].hi[2] - 2 * o.z}; int f = dot(x, d) < dot(y, d); st[sp++] = q->a + f; st[sp++] = q->a + 1 - f; continue; }
        for (int i = q->a; i < q->a + q->n; i++) { V h2 = cross(d, e2[i]); float det = dot(e1[i], h2); if (fabsf(det) < 1e-14f) continue; float f = 1 / det; V s = sub(o, p0[i]); float uu = f * dot(s, h2); if (uu < 0 || uu > 1) continue; V c = cross(s, e1[i]); float vv = f * dot(d, c); if (vv < 0 || uu + vv > 1) continue; float tt = f * dot(e2[i], c);
            if (tt > 1e-5f && tt < *t) { if (any && mt[6 * tm[id[i]] + 5] > .5f) continue; *t = tt; *u = uu; *v = vv; got = i; if (any) return i; } } }
    return got;
}
void cast(int n, const float *O, const float *D, float *T, int *I) { 
#pragma omp parallel for schedule(dynamic, 256)
    for (int i = 0; i < n; i++) { float t = 1e9, u, v; int k = hit((V){O[3*i],O[3*i+1],O[3*i+2]}, (V){D[3*i],D[3*i+1],D[3*i+2]}, &t, &u, &v, 0); T[i] = k < 0 ? -1 : t; I[i] = k < 0 ? -1 : id[k]; } }
static inline float rnd(uint32_t *s) { *s ^= *s << 13; *s ^= *s >> 17; *s ^= *s << 5; return (*s >> 8) * (1.f / 16777216.f); }
static V SUN = {0.587f, 0.324f, 0.742f}; static float S0 = 4.4f;
static V sky(V d) {          // the place as the car stands in it: sky over road, the jungle on the right, the sea on the left
    if (d.z > 0) { float h = powf(1 - d.z, 3); V c = {.17f + .50f * h, .32f + .44f * h, .66f + .22f * h}; float g = powf(fmaxf(0, dot(d, SUN)), 12); c = add(c, (V){.7f * g, .65f * g, .5f * g}); if (d.y < 0 && d.z < -.55f * d.y) return (V){.045f, .075f, .025f}; return c; }
    if (d.y > 0 && d.z > -.10f * d.y) return (V){.10f, .22f, .27f}; return (V){.40f, .39f, .37f};
}
static V off(V n, uint32_t *s) { float a = 6.2831853f * rnd(s), r = rnd(s), q = sqrtf(r); V u = unit(fabsf(n.z) < .9f ? cross(n, (V){0, 0, 1}) : cross(n, (V){1, 0, 0})), w = cross(n, u); return unit(add(add(mul(u, q * cosf(a)), mul(w, q * sinf(a))), mul(n, sqrtf(1 - r)))); }
static V sunAt(V p, V n, uint32_t *s) { V d = unit(add(SUN, (V){.012f * (rnd(s) - .5f), .012f * (rnd(s) - .5f), .012f * (rnd(s) - .5f)})); float c = dot(d, n), t = 1e9, u, v; if (c <= 0 || hit(add(p, mul(n, 3e-4f)), d, &t, &u, &v, 1) >= 0) return (V){0, 0, 0}; c *= S0 / 3.14159f * .85f; return (V){c, .95f * c, .87f * c}; }
static V look(V o, V d, uint32_t *s, int deep, int plain) {
    V w = {1, 1, 1}, L = {0, 0, 0};
    for (int b = 0; b < deep; b++) { float t = 1e9, u, v; int k = hit(o, d, &t, &u, &v, 0);
        if (k < 0) { V c = sky(d); if (d.z < 0) { float q = -o.z / d.z; V p = add(o, mul(d, q)); if (q > 0 && q < 40) { V m = sunAt(p, (V){0, 0, 1}, s); c = (V){.11f * (m.x + .45f), .11f * (m.y + .52f), .115f * (m.z + .6f)}; } } return add(L, (V){w.x * c.x, w.y * c.y, w.z * c.z}); }
        float *m = mt + 6 * tm[id[k]]; V n = unit(add(add(mul(vn[0][k], 1 - u - v), mul(vn[1][k], u)), mul(vn[2][k], v))), g = unit(cross(e1[k], e2[k])); if (dot(g, d) > 0) g = mul(g, -1); if (dot(n, g) < 0) n = mul(n, -1); V p = add(o, mul(d, t)); float c = fmaxf(-dot(n, d), .02f), F = .04f + .96f * powf(1 - c, 5);
        if (m[5] > .5f && m[5] < 1.5f) { if (!plain && rnd(s) < F) { d = sub(d, mul(n, 2 * dot(n, d))); o = add(p, mul(g, 3e-4f)); } else { w = (V){w.x * .88f, w.y * .93f, w.z * .90f}; o = add(p, mul(g, -3e-4f)); } continue; }
        float r = m[3], gl = m[4] > .5f ? 1 : F * (1 - .85f * r); V a = {m[0], m[1], m[2]};
        if (!plain && rnd(s) < gl) { d = sub(d, mul(n, 2 * dot(n, d))); d = unit(add(d, mul(off(n, s), r * r))); if (dot(d, g) < 0) d = sub(d, mul(g, 2 * dot(d, g))); if (m[4] > .5f) w = (V){w.x * a.x, w.y * a.y, w.z * a.z}; o = add(p, mul(g, 3e-4f)); continue; }
        w = (V){w.x * a.x, w.y * a.y, w.z * a.z}; V e = sunAt(p, n, s); L = add(L, (V){w.x * e.x, w.y * e.y, w.z * e.z}); d = off(n, s); if (dot(d, g) < 0) d = sub(d, mul(g, 2 * dot(d, g))); o = add(p, mul(g, 3e-4f)); if (w.x + w.y + w.z < .01f) break; }
    return L;
}
void pic(const float *c, int W, int H, int spp, float *out) {          // c: eye, right, down, ahead, tan of half the width
    V e = {c[0], c[1], c[2]}, r = {c[3], c[4], c[5]}, y = {c[6], c[7], c[8]}, f = {c[9], c[10], c[11]};
#pragma omp parallel for schedule(dynamic, 4)
    for (int j = 0; j < H; j++) for (int i = 0; i < W; i++) { uint32_t s = (j * 7919 + i) * 2654435761u + 77; V q = {0, 0, 0}; for (int k = 0; k < spp; k++) { float a = ((i + rnd(&s)) / W * 2 - 1) * c[12], b = ((j + rnd(&s)) - H * .5f) / W * 2 * c[12]; V l = look(e, unit(add(f, add(mul(r, a), mul(y, b)))), &s, 7, 0); q.x += fminf(l.x, 6); q.y += fminf(l.y, 6); q.z += fminf(l.z, 6); } float *o = out + 3 * (j * W + i); o[0] = q.x / spp; o[1] = q.y / spp; o[2] = q.z / spp; }
}
// the light that falls on a corner: from sky and all that shines back (rgb, the sun left out of the first step), and how much of the sun it sees when the car is turned to each of `ns` ways
void bake(int n, const float *P, const float *Nn, int spp, int ns, const float *suns, float *amb, float *sun) {
#pragma omp parallel for schedule(dynamic, 32)
    for (int i = 0; i < n; i++) { uint32_t s = i * 2654435761u + 991; V p = {P[3*i], P[3*i+1], P[3*i+2]}, m = {Nn[3*i], Nn[3*i+1], Nn[3*i+2]}, q = {0, 0, 0}; p = add(p, mul(m, 1.5e-3f));
        for (int k = 0; k < spp; k++) { V l = look(p, off(m, &s), &s, 5, 1); q.x += fminf(l.x, 4); q.y += fminf(l.y, 4); q.z += fminf(l.z, 4); } amb[3*i] = q.x / spp; amb[3*i+1] = q.y / spp; amb[3*i+2] = q.z / spp;
        for (int a = 0; a < ns; a++) { int got = 0; V d0 = {suns[3*a], suns[3*a+1], suns[3*a+2]}; for (int k = 0; k < 12; k++) { V d = unit(add(d0, (V){.05f * (rnd(&s) - .5f), .05f * (rnd(&s) - .5f), .05f * (rnd(&s) - .5f)})); float t = 1e9, u, v; if (hit(p, d, &t, &u, &v, 1) < 0) got++; } sun[i * ns + a] = got / 12.f; } }
}
// how many of these cameras see any of three places on each triangle (through glass)
void seen(int n, const float *P, int nc, const float *C, int *out) {
#pragma omp parallel for schedule(dynamic, 64)
    for (int i = 0; i < n; i++) { const float *q = P + 9 * i; static const float w[4][3] = {{.34f, .33f, .33f}, {.8f, .1f, .1f}, {.1f, .8f, .1f}, {.1f, .1f, .8f}}; int got = 0;
        for (int c = 0; c < nc && got < 3; c++) { int k = c & 3; V p = {w[k][0]*q[0]+w[k][1]*q[3]+w[k][2]*q[6], w[k][0]*q[1]+w[k][1]*q[4]+w[k][2]*q[7], w[k][0]*q[2]+w[k][1]*q[5]+w[k][2]*q[8]}, e = {C[3*c], C[3*c+1], C[3*c+2]}, d = sub(e, p); float l = sqrtf(dot(d, d)), t = l * .999f, u, v; d = mul(d, 1 / l); if (hit(add(p, mul(d, 4e-4f)), d, &t, &u, &v, 1) < 0) got++; } out[i] = got; }
}
static V ground(V p, uint32_t *s, V sn) {          // the road there: the sun if the car lets it, and the open sky's part
    float c = 0, t = 1e9, u, v; V z = {0, 0, 1}; p.z = 1e-3f; if (hit(p, sn, &t, &u, &v, 1) < 0) c = sn.z * S0 / 3.14159f * .85f; t = 1e9; float a = hit(p, off(z, s), &t, &u, &v, 1) < 0 ? 1.f : .12f; return (V){.11f * (c + .45f * a), .11f * (.95f * c + .52f * a), .115f * (.87f * c + .6f * a)}; }
static V openG(V sn) { float c = sn.z * S0 / 3.14159f * .85f; return (V){.11f * (c + .45f), .11f * (.95f * c + .52f), .115f * (.87f * c + .6f)}; }
// the light round it that reaches a corner, against what would reach it with no car there (rgb; `in` 1: against the light from everywhere); its share of open directions
void reach(int n, const float *P, const float *Nn, const int *in, int spp, float *out) {
#pragma omp parallel for schedule(dynamic, 32)
    for (int i = 0; i < n; i++) { uint32_t s = i * 2654435761u + 12345; V p = {P[3*i], P[3*i+1], P[3*i+2]}, m = {Nn[3*i], Nn[3*i+1], Nn[3*i+2]}, q = {0, 0, 0}, r = {0, 0, 0}; p = add(p, mul(m, 1.2e-3f)); float open = 0;
        for (int k = 0; k < spp; k++) { float az = 6.2831853f * rnd(&s); V sn = {.6705f * cosf(az), .6705f * sinf(az), .742f}, d = off(m, &s), o = p, w = {1, 1, 1};
            { V e = d; if (in[i]) { float z = 2 * rnd(&s) - 1, a = 6.2831853f * rnd(&s), h = sqrtf(1 - z * z); e = (V){h * cosf(a), h * sinf(a), z}; } V c = e.z < 0 ? openG(sn) : sky(e); r = add(r, c); }
            for (int b = 0; b < 5; b++) { float t = 1e9, u, v; int h = hit(o, d, &t, &u, &v, 0);
                if (h < 0) { V c; if (d.z < 0) { V g = add(o, mul(d, -o.z / d.z)); c = fabsf(g.x) < 8 && fabsf(g.y) < 8 ? ground(g, &s, sn) : openG(sn); } else c = sky(d); q = add(q, (V){w.x * c.x, w.y * c.y, w.z * c.z}); if (!b) open += 1; break; }
                float *a = mt + 6 * tm[id[h]]; V g = unit(cross(e1[h], e2[h])); if (dot(g, d) > 0) g = mul(g, -1); V x = add(o, mul(d, t)); if (a[5] > .5f && a[5] < 1.5f) { w = (V){w.x * .80f, w.y * .85f, w.z * .83f}; o = add(x, mul(g, -3e-4f)); b--; if (w.x < .02f) break; if (!b) {} continue; }
                w = (V){w.x * a[0], w.y * a[1], w.z * a[2]}; o = add(x, mul(g, 3e-4f)); float c = dot(g, sn); if (c > 0) { t = 1e9; if (hit(o, sn, &t, &u, &v, 1) < 0) { c *= S0 / 3.14159f * .85f; q = add(q, (V){w.x * c, w.y * c * .95f, w.z * c * .87f}); } } d = off(g, &s); if (w.x + w.y + w.z < .02f) break; } }
        out[4*i] = q.x / fmaxf(r.x, 1e-4f); out[4*i+1] = q.y / fmaxf(r.y, 1e-4f); out[4*i+2] = q.z / fmaxf(r.z, 1e-4f); out[4*i+3] = open / spp; }
}
void many(int n, const float *O, const float *D, float *T, int *I, float *UV) {
#pragma omp parallel for schedule(dynamic, 256)
    for (int i = 0; i < n; i++) { float t = 1e9, u = 0, v = 0; int k = hit((V){O[3*i],O[3*i+1],O[3*i+2]}, (V){D[3*i],D[3*i+1],D[3*i+2]}, &t, &u, &v, 0); T[i] = k < 0 ? -1 : t; I[i] = k < 0 ? -1 : id[k]; UV[2*i] = u; UV[2*i+1] = v; } }
void open_(int n, const float *O, const float *D, float *L) {
#pragma omp parallel for schedule(dynamic, 256)
    for (int i = 0; i < n; i++) { float t = 1e9, u, v; L[i] = hit((V){O[3*i],O[3*i+1],O[3*i+2]}, (V){D[3*i],D[3*i+1],D[3*i+2]}, &t, &u, &v, 1) < 0; } }
