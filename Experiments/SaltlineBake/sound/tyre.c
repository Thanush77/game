// SALTLINE: a tyre that slides, on paper (25 December 2026). The rubber in the road's grip sticks and lets go many hundred times a second, as a string under a bow:
// each of four tyres is two springy masses (the tread's block and the belt behind it) dragged over the road by a friction that falls as the rubber moves faster; the
// load on it shivers with the road, its notes wander with the lean. Nothing is tuned to "a note": howl, chirp and scrub come from how hard and how fast it slides.
//   tyre SLIP(m/s) LOAD(0-1) SECONDS SEED OUT      out: stereo 32-bit floats at 48 kHz
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
static uint64_t rs = 88172645463325252ull;
static double uni(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return (double)(rs >> 11) / 9007199254740992.0; }
static double gauss(void) { double s = 0; for (int i = 0; i < 6; i++) s += uni(); return (s - 3) * 1.41421356; }
int main(int c, char **v) {
    if (c < 6) return 1; double slip = atof(v[1]), load = atof(v[2]), secs = atof(v[3]); rs ^= (uint64_t)atoi(v[4]) * 2654435761u; FILE *f = fopen(v[5], "wb"); for (int i = 0; i < 30; i++) uni();
    const int over = 4; const double sr = 48000.0 * over, h = 1 / sr, pi = 3.14159265358979; double x[4][2] = {{0}}, w[4][2] = {{0}}, wan[4] = {0}, lo[4] = {0}, gr[4] = {0}, gl[4] = {0}, sw[4] = {0};
    static const double base[4] = {742, 815, 668, 893}, part[4] = {1, 0.75, 0.55, 0.35};
    for (long i = 0; i < (long)(secs * sr); i++) {
        double L = 0, R = 0;
        for (int t = 0; t < 4; t++) {
            wan[t] += h * 2 * pi * 2.2 * (gauss() * 190 - wan[t]); sw[t] += h * 2 * pi * 0.9 * (gauss() * 330 - sw[t]); lo[t] += h * 2 * pi * 24 * (gauss() * 38 - lo[t]); gr[t] += h * 2 * pi * 1800 * (gauss() * 2.4 - gr[t]); gl[t] += h * 2 * pi * 240 * (gr[t] - gl[t]);
            double grit = gr[t] - gl[t], N = load * part[t] * (1 + 0.10 * lo[t] + 0.16 * sw[t]) + 0.05 * grit * load; if (N < 0) N = 0;
            double f1 = base[t] * (1 + 0.028 * wan[t] + 0.02 * sw[t]) * (1.06 - 0.16 * load), f2 = 2.31 * f1, w1 = 2 * pi * f1, w2 = 2 * pi * f2, vs = slip * (0.8 + 0.25 * part[t]);
            double u = vs - w[t][0] - 0.45 * w[t][1], mu = tanh(u / 0.02) * (0.62 + 0.75 / (1 + fabs(u) / 0.55)), F = N * mu * 5200;
            w[t][0] += h * (F - w1 * w1 * x[t][0] - 2 * 0.055 * w1 * w[t][0]); x[t][0] += h * w[t][0]; w[t][1] += h * (0.45 * F - w2 * w2 * x[t][1] - 2 * 0.045 * w2 * w[t][1]); x[t][1] += h * w[t][1];
            double o = (w[t][0] + 0.7 * w[t][1]) * part[t] + grit * N * 0.10 * (0.5 + slip * 0.35); L += o * (t & 1 ? 0.62 : 1); R += o * (t & 1 ? 1 : 0.62);
        }
        static double l1, l2, r1, r2; double k = 1 - exp(-2 * pi * 9000 / sr); l1 += (L - l1) * k; l2 += (l1 - l2) * k; r1 += (R - r1) * k; r2 += (r1 - r2) * k;
        if (i % over == 0) { float q[2] = {(float)l2, (float)r2}; fwrite(q, 4, 2, f); }
    }
    fclose(f); return 0;
}
