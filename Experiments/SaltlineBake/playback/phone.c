// the phone's drawing of one view: quads -> triangles, perspective, depth as Playback.swift, wind; colour in 8 bit, alpha = trust
#include <math.h>
#include <string.h>
#include <stdlib.h>
typedef struct { unsigned short x, y, s, flag; float w0, wx, wy; } Quad;
typedef struct { float M[12];            // rows: screen x*w, y*w, w  (from stored view's pixel offset, h): X = M0*px+M1*py+M2*h+M3
  float posz, base, right[3], up[3], fwd[3], pos[3], camR[3], camU[3], camF[3]; float f; int W, H, VW, VH; float tanH, tanV, grow, near, t, windA, windB, windRate, trunk, water, soft, crisp, cover, ob[12]; } Cam;
static void wind(const Cam *c, const float *p, float *m) {
  float up = (p[2] - c->base) / 7; up = up < 0 ? 0 : up > 1.25f ? 1.25f : up; float t = c->t;
  float a = .8f * p[0] + .6f * p[1], g = .5f + .28f * sinf(.42f * t - .045f * a) + .22f * sinf(.97f * t - .021f * a + 1.7f); g = g < 0 ? 0 : g > 1 ? 1 : g;
  float ph = t * 1.25f + .31f * p[0] + .22f * p[1], b = up * up * (.03f + .075f * g * (.6f + .4f * sinf(ph))) * c->windA, q = t * 2.9f * c->windRate + 1.9f * p[0] + 1.5f * p[1] + 2.1f * p[2];
  float l = (p[2] - c->base) / 1.2f; l = l < 0 ? 0 : l > 1 ? 1 : l; l *= (.004f + .011f * g) * c->windB;
  m[0] = .8f * b + sinf(q) * l; m[1] = .6f * b + .7f * cosf(q * .83f + .6f) * l; m[2] = .6f * sinf(q * 1.21f + 1.1f) * l; }
static inline void tex(const unsigned char *im, int ch, int w, int h, float u, float v, float *o) {
  u -= .5f; v -= .5f; if (u < 0) u = 0; if (v < 0) v = 0; if (u > w - 1.001f) u = w - 1.001f; if (v > h - 1.001f) v = h - 1.001f; int x = (int)u, y = (int)v; float a = u - x, b = v - y; const unsigned char *p = im + (y * (size_t)w + x) * ch, *q = p + w * (size_t)ch;
  for (int k = 0; k < ch; k++) o[k] = (p[k] * (1 - a) + p[k + ch] * a) * (1 - b) + (q[k] * (1 - a) + q[k + ch] * a) * b; }
static inline void tx2(const Cam *c, const unsigned char *im, int w, int h, float u, float v, float mag, float *o) {   // mag: screen pixels a picture pixel
  if (c->soft > 0 && mag < .99f) { float r = c->soft * .5f * (1 / mag - 1) + c->soft * .12f; float a[4], b[4]; tex(im, 4, w, h, u - r, v - r, a); tex(im, 4, w, h, u + r, v + r, b); for (int k = 0; k < 4; k++) o[k] = (a[k] + b[k]) * .5f; return; }
  tex(im, 4, w, h, u, v, o); if (c->crisp > 0) { float a[4], b[4], r = .8f; tex(im, 4, w, h, u - r, v + r * .0f, a); tex(im, 4, w, h, u + r, v, b); float d[4], e[4]; tex(im, 4, w, h, u, v - r, d); tex(im, 4, w, h, u, v + r, e); for (int k = 0; k < 3; k++) { float x = o[k] + c->crisp * (o[k] - (a[k] + b[k] + d[k] + e[k]) * .25f); o[k] = x < 0 ? 0 : x > 255 ? 255 : x; } } }
static float sst(float x) { x = x / .04f; x = x < 0 ? 0 : x > 1 ? 1 : x; return x * x * (3 - 2 * x); }
// align: per quad 2 floats: how far (picture pixels) the picture is shifted when read (NULL: none); sway: per quad 0..1 (NULL: 1)
void draw(const Cam *c, const Quad *q, int n, const unsigned char *rgba, const unsigned char *back, const float *sway, float *zb, unsigned char *out, unsigned char *trust, unsigned char *kind, float *suv) {
  int W = c->W, H = c->H;
  for (int k = 0; k < n; k++) { const Quad *a = q + k; int fl = a->flag & 7, made = a->flag >> 3; float s = a->s, lift = 0; if (c->cover > 0 && fl < 3) { float h = a->w0 < 0 ? 0 : a->w0, kx = (a->x + s * .5f - c->VW * .5f) / (c->VW * .5f) * c->tanH, ky = (a->y + s * .5f - c->VH * .5f) / (c->VH * .5f) * c->tanV, q_[3], X_ = 0, Y_ = 0, Z_ = 0; for (int j = 0; j < 3; j++) { q_[j] = c->ob[9 + j] * h + c->fwd[j] + c->right[j] * kx - c->up[j] * ky; X_ += q_[j] * c->ob[j]; Y_ += q_[j] * c->ob[3 + j]; Z_ += q_[j] * c->ob[6 + j]; } int in = Z_ > c->cover * h && fabsf(X_) < c->tanH * .92f * Z_ && fabsf(Y_) < c->tanV * .90f * Z_; lift = in ? 0 : 1000; }
    float X[4], Y[4], Z[4], I[4], U[4], V[4]; int bad = 0;
    for (int i = 0; i < 4; i++) { float ox = (i == 1 || i == 2) ? s + c->grow : -c->grow, oy = i >= 2 ? s + c->grow : -c->grow, px = a->x + ox, py = a->y + oy, h = a->w0 + a->wx * (ox - s * .5f) + a->wy * (oy - s * .5f); if (h < 0) h = 0;
      float dx = px - c->VW * .5f, dy = py - c->VH * .5f; const float *M = c->M; float x = M[0] * dx + M[1] * dy + M[2] * h + M[3], y = M[4] * dx + M[5] * dy + M[6] * h + M[7], w = M[8] * dx + M[9] * dy + M[10] * h + M[11];
      if (made == 1 && h > 2e-3f && (c->windA > 0 || c->windB > 0)) { float P[3], m[3]; float kx = dx / (c->VW * .5f) * c->tanH, ky = dy / (c->VH * .5f) * c->tanV; for (int j = 0; j < 3; j++) P[j] = c->pos[j] + (c->fwd[j] + c->right[j] * kx - c->up[j] * ky) / h; wind(c, P, m); float sw = sway ? sway[k] : 1; float mx = 0, my = 0, mz = 0; for (int j = 0; j < 3; j++) { float v = m[j] * h * sw; mx += v * c->camR[j]; my += v * c->camU[j]; mz += v * c->camF[j]; } x += c->f * mx; y -= c->f * my; w += mz; }
      if (w < .02f) { bad = 1; break; } X[i] = x / w + W * .5f; Y[i] = y / w + H * .5f; I[i] = 1 / w; Z[i] = h / w * c->near + lift; U[i] = px; V[i] = py; }
    if (bad) continue;          // (Z: near*h/w, larger = nearer)
    static const int T[2][3] = {{0, 1, 2}, {0, 2, 3}};
    for (int tt = 0; tt < 2; tt++) { int i0 = T[tt][0], i1 = T[tt][1], i2 = T[tt][2]; float x0 = X[i0], y0 = Y[i0], x1 = X[i1], y1 = Y[i1], x2 = X[i2], y2 = Y[i2], ar = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0); if (fabsf(ar) < 1e-9f) continue; float inv = 1 / ar; float ua = fabsf((U[i1] - U[i0]) * (V[i2] - V[i0]) - (U[i2] - U[i0]) * (V[i1] - V[i0])), MAG = sqrtf(fabsf(ar) / fmaxf(ua, 1e-6f));
      int ya = (int)ceilf(fminf(y0, fminf(y1, y2)) - .5f), yb = (int)floorf(fmaxf(y0, fmaxf(y1, y2)) - .5f), xa = (int)ceilf(fminf(x0, fminf(x1, x2)) - .5f), xb = (int)floorf(fmaxf(x0, fmaxf(x1, x2)) - .5f); if (ya < 0) ya = 0; if (yb >= H) yb = H - 1; if (xa < 0) xa = 0; if (xb >= W) xb = W - 1;
      for (int y = ya; y <= yb; y++) for (int x = xa; x <= xb; x++) { float px = x + .5f, py = y + .5f, b1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) * inv, b2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) * inv, b0 = 1 - b1 - b2; if (b0 < -1e-5f || b1 < -1e-5f || b2 < -1e-5f) continue;
        float z = b0 * Z[i0] + b1 * Z[i1] + b2 * Z[i2]; size_t at = y * (size_t)W + x; if (z < zb[at] - 1e-7f) continue;
        float w = 1 / (b0 * I[i0] + b1 * I[i1] + b2 * I[i2]), u = (b0 * I[i0] * U[i0] + b1 * I[i1] * U[i1] + b2 * I[i2] * U[i2]) * w, v = (b0 * I[i0] * V[i0] + b1 * I[i1] * V[i1] + b2 * I[i2] * V[i2]) * w, o[4]; int tr = 255;
        if (fl == 1 || fl == 2) { float cu = fminf(fmaxf(u, a->x + .5f), a->x + s - .5f), cv = fminf(fmaxf(v, a->y + .5f), a->y + s - .5f); float al[4]; tex(rgba, 4, c->VW, c->VH, cu, cv, al); tx2(c, rgba, c->VW, c->VH, cu, cv, MAG, o); o[3] = al[3]; if (fl == 1 ? o[3] < 127.5f : o[3] >= 127.5f) continue; }
        else if (fl >= 3) { tex(back, 3, c->VW / 2, c->VH / 2, u * .5f, v * .5f, o); }
        else { float vv = v; if (made == 2 && c->water > 0) { float h = 0; /* 1/depth in the stored view */ float hh = a->w0 + a->wx * (u - a->x - s * .5f) + a->wy * (v - a->y - s * .5f); (void)h; if (hh > 1e-6f) { float kx = (u - c->VW * .5f) / (c->VW * .5f) * c->tanH, ky = (v - c->VH * .5f) / (c->VH * .5f) * c->tanV, X_ = c->pos[0] + (c->fwd[0] + c->right[0] * kx - c->up[0] * ky) / hh, Y_ = c->pos[1] + (c->fwd[1] + c->right[1] * kx - c->up[1] * ky) / hh, t = c->t; float q_ = sinf(.55f * X_ + .23f * Y_ + t * .9f) + .6f * sinf(-.31f * X_ + .83f * Y_ + t * 1.27f + 1.3f) + .4f * sinf(1.37f * X_ + .71f * Y_ + t * 1.9f); vv += q_ * .018f * fminf(hh, .05f) * .5f / c->tanV * c->VH * c->water; u += .35f * q_ * .018f * fminf(hh, .05f) * .5f / c->tanH * c->VW * c->water; } }
          tx2(c, rgba, c->VW, c->VH, u, vv, MAG, o); }
        float uu = u / c->VW, vv2 = v / c->VH, rim = sst(uu) * sst(1 - uu) * sst(vv2) * sst(1 - vv2); if (rim < .002f) rim = .002f; float tv = (fl == 3 ? .004f : fl == 4 ? .0005f : 1.f) * rim; tr = (int)(sqrtf(tv) * 255 + .5f);
        zb[at] = z; out[at * 3] = o[0] + .5f; out[at * 3 + 1] = o[1] + .5f; out[at * 3 + 2] = o[2] + .5f; trust[at] = tr; kind[at] = fl >= 3 ? fl : 1 + 0 * made; if (suv) { suv[at * 2] = u; suv[at * 2 + 1] = v; } } } } }
