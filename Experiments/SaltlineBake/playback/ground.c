// SALTLINE playback: heights for ground.py. gcc -O3 -march=native -shared -fPIC ground.c -o ground_c.so
#include <math.h>
static inline float lo3(float a, float b, float c) { return fminf(a, fminf(b, c)); }
static inline float hi3(float a, float b, float c) { return fmaxf(a, fmaxf(b, c)); }
// t: n triangles in metres from the grid's corner; the highest surface under `roof` at every point, `per` points a metre
void fall(const float *t, int n, float per, int W, int H, const float *roof, float *high) {
    for (int k = 0; k < n; k++, t += 9) {
        int i0 = (int)ceilf(lo3(t[0], t[3], t[6]) * per), i1 = (int)floorf(hi3(t[0], t[3], t[6]) * per), j0 = (int)ceilf(lo3(t[1], t[4], t[7]) * per), j1 = (int)floorf(hi3(t[1], t[4], t[7]) * per);
        if (i0 < 0) i0 = 0; if (j0 < 0) j0 = 0; if (i1 >= W) i1 = W - 1; if (j1 >= H) j1 = H - 1;
        for (int j = j0; j <= j1; j++) for (int i = i0; i <= i1; i++) {
            float x = i / per, y = j / per, ax = t[0] - x, ay = t[1] - y, bx = t[3] - x, by = t[4] - y, cx = t[6] - x, cy = t[7] - y, u = bx * cy - by * cx, v = cx * ay - cy * ax, w = ax * by - ay * bx, s = u + v + w;
            if (fabsf(s) < 1e-10f || ((u < 0 || v < 0 || w < 0) && (u > 0 || v > 0 || w > 0))) continue;
            float z = (u * t[2] + v * t[5] + w * t[8]) / s; if (z < roof[j * W + i] && z > high[j * W + i]) high[j * W + i] = z;
        }
    }
}
