// SALTLINE envs.py: a panorama made softer, as a rough or a matt surface sees it (light, not grey values; across x down x 3 floats)
#include <math.h>
#include <stdlib.h>
void soften(const float *in, int w, int h, float *out, int W, int H, float power, float reach) {          // power: of the cosine round the direction; reach: how far to look (radians)
#pragma omp parallel for schedule(dynamic, 1)
    for (int y = 0; y < H; y++) { float te = 3.14159265f * (y + .5f) / H, sy = sinf(te), cy = cosf(te); int y0 = (int)((te - reach) / 3.14159265f * h), y1 = (int)((te + reach) / 3.14159265f * h) + 1; if (y0 < 0) y0 = 0; if (y1 > h) y1 = h; float cr = cosf(reach);
        for (int x = 0; x < W; x++) { float ph = 6.2831853f * (x + .5f) / W; double a[3] = {0, 0, 0}, s = 0;
            for (int j = y0; j < y1; j++) { float t = 3.14159265f * (j + .5f) / h, sj = sinf(t), cj = cosf(t); float need = (cr - cy * cj) / fmaxf(sy * sj, 1e-6f); int half = w / 2; if (need > 1) continue; if (need > -1) half = (int)(acosf(need) / 6.2831853f * w) + 1; if (half > w / 2) half = w / 2; int c = (int)(ph / 6.2831853f * w);
                for (int d = -half; d < half; d++) { int i = ((c + d) % w + w) % w; float q = 6.2831853f * (i + .5f) / w, k = cy * cj + sy * sj * cosf(q - ph); if (k <= cr || k <= 0) continue; float g = (power == 1 ? k : powf(k, power)) * sj; const float *p = in + 3 * (j * w + i); a[0] += g * p[0]; a[1] += g * p[1]; a[2] += g * p[2]; s += g; } }
            for (int k = 0; k < 3; k++) out[3 * (y * W + x) + k] = a[k] / (s + 1e-20); } }
}
