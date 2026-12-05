/* Private preview-only RGB colour-table evaluator; no game/GPU execution. */
#include <stddef.h>
#include <stdint.h>
#include <math.h>

int jn_preview_lut17(const uint8_t *input, size_t pixels,
                     const float *table, size_t count, uint8_t *output) {
    if (!input || !table || !output || count != 17u*17u*17u*3u || pixels > 4194304u) return 0;
    for (size_t n = 0; n < pixels; ++n) {
        float f[3] = {input[n*3+2]*(16.f/255.f), input[n*3+1]*(16.f/255.f), input[n*3]*(16.f/255.f)};
        int lo[3];
        for (int c = 0; c < 3; ++c) {
            lo[c] = (int)f[c];
            if (lo[c] == 16) lo[c] = 15;
            f[c] -= (float)lo[c];
        }
        float result[3] = {0.f, 0.f, 0.f};
        for (int r = 0; r < 2; ++r) for (int g = 0; g < 2; ++g) for (int b = 0; b < 2; ++b) {
            float w = (r ? f[0] : 1.f-f[0]) * (g ? f[1] : 1.f-f[1]) * (b ? f[2] : 1.f-f[2]);
            size_t i = (size_t)(((lo[0]+r)*17+(lo[1]+g))*17+(lo[2]+b))*3;
            for (int c = 0; c < 3; ++c) result[c] += w*table[i+(size_t)c];
        }
        for (int c = 0; c < 3; ++c) {
            float v = result[c];
            if (v < 0.f) v = 0.f;
            if (v > 255.f) v = 255.f;
            output[n*3+(size_t)(2-c)] = (uint8_t)(v+.5f);
        }
    }
    return 1;
}
