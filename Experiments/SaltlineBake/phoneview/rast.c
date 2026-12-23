// Nearest triangle at every pixel, with perspective-correct weights of its three corners (for phoneview/car_real.py).
// gcc -O3 -march=native -ffast-math -shared -fPIC rast.c -o rast.so
#include <math.h>
#include <stdint.h>
void raster(const float *sv, const int32_t *idx, int ntri, int W, int H, int32_t *otri, float *obary, float *odepth) {
    for (int t = 0; t < ntri; t++) {
        const float *a = sv + 4 * idx[3 * t], *b = sv + 4 * idx[3 * t + 1], *c = sv + 4 * idx[3 * t + 2];
        if (a[3] <= 0 || b[3] <= 0 || c[3] <= 0) continue;                 // behind the eye (the camera stands outside the car)
        float minx = fminf(a[0], fminf(b[0], c[0])), maxx = fmaxf(a[0], fmaxf(b[0], c[0]));
        float miny = fminf(a[1], fminf(b[1], c[1])), maxy = fmaxf(a[1], fmaxf(b[1], c[1]));
        if (maxx < 0 || maxy < 0 || minx >= W || miny >= H) continue;
        int x0 = minx < 0 ? 0 : (int)floorf(minx), x1 = maxx > W - 1 ? W - 1 : (int)ceilf(maxx);
        int y0 = miny < 0 ? 0 : (int)floorf(miny), y1 = maxy > H - 1 ? H - 1 : (int)ceilf(maxy);
        float area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
        if (fabsf(area) < 1e-10f) continue;
        float inv = 1.0f / area;
        for (int y = y0; y <= y1; y++) {
            float py = y + 0.5f;
            for (int x = x0; x <= x1; x++) {
                float px = x + 0.5f;
                float w0 = ((b[0] - px) * (c[1] - py) - (b[1] - py) * (c[0] - px)) * inv;
                float w1 = ((c[0] - px) * (a[1] - py) - (c[1] - py) * (a[0] - px)) * inv;
                float w2 = 1.0f - w0 - w1;
                if (w0 < 0 || w1 < 0 || w2 < 0) continue;
                float z = w0 * a[2] + w1 * b[2] + w2 * c[2];
                int i = y * W + x;
                if (z >= odepth[i]) continue;
                float p0 = w0 * a[3], p1 = w1 * b[3], p2 = w2 * c[3], s = p0 + p1 + p2;
                odepth[i] = z; otri[i] = t; obary[3 * i] = p0 / s; obary[3 * i + 1] = p1 / s; obary[3 * i + 2] = p2 / s;
            }
        }
    }
}
