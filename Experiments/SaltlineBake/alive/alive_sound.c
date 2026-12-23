// The place's sound as the phone makes it (Alive.swift, AliveSound): the same steps, line for line, so it can be heard and measured
// before a phone run.  gcc -O2 -shared -fPIC alive_sound.c -lm -o alive_sound.so ; python3 alive_mix.py
#include <math.h>
#include <stdint.h>
typedef float F;
static uint32_t xs(uint32_t *x) { *x ^= *x << 13; *x ^= *x >> 17; *x ^= *x << 5; return *x; }
static F nz(uint32_t *x) { return (F)(int32_t)xs(x) * (1.0f / 2147483648.0f); }
static F uni(uint32_t *x) { return (F)(xs(x) >> 8) * (1.0f / 16777216.0f); }
// want: 0 speed m/s, 1 metres to the shore, 2 sea pan (-1 left), 3 gust 0-1, 4 forest nearness 0-1, 5 rail gain, 6 rail pan,
// 7 other car gain, 8 its pan, 9 its pitch, 10 poles passed (a count), 11 volume, 12 gravel 0-1, 13 pole pan
void alive_block(const F *want, F *st, uint32_t *seed, F sr, F *l, F *r, int n) {
    const F tau = 6.2831853f; uint32_t x = *seed;
    const F ease = 1 - expf(-1 / (0.03f * sr));
    #define POLE(hz) (1 - expf(-tau * (hz) / sr))
    F speed = st[0], dist = st[1], dt = (F)n / sr;
    // two trains of breakers: each swells, topples, and runs out hissing
    F roar = 0, crash = 0, hiss = 0; const F T[2] = { 8.3f, 11.9f };
    for (int j = 0; j < 2; j++) {
        F p = st[20 + j] + dt / T[j] * (0.85f + 0.3f * st[22 + j]); if (p >= 1) { p -= 1; st[22 + j] = uni(&x); } st[20 + j] = p;
        F big = 0.55f + 0.45f * st[22 + j], b = fminf(1, p / 0.46f);
        roar += big * (p < 0.5f ? b * b * b : expf(-(p - 0.5f) * 7));
        crash += p > 0.44f ? big * (1 - expf(-(p - 0.44f) * 60)) * expf(-(p - 0.44f) * 9) : 0;
        hiss += p > 0.5f ? big * (1 - expf(-(p - 0.5f) * 18)) * expf(-(p - 0.5f) * 5) : 0;
    }
    F near_ = 1 / (1 + dist / 16), quiet = 1 - 0.72f * fminf(1, speed / 38);
    F gRoar = 0.9f * roar * near_, gCrash = 0.5f * crash * near_, gHiss = 0.17f * hiss * near_ / (1 + dist / 30);
    F kAir = POLE(fminf(sr * 0.4f, 14000 / (1 + dist / 25))), kLow = POLE(300), kMid = POLE(1500), kHi = POLE(3600), kRl = POLE(6500), kRh = POLE(2300), kG = POLE(260 + 260 * st[3]);
    F kRail = POLE(2600), kRailL = POLE(420), kPole = POLE(900), kStone = POLE(1900), kSlow = POLE(9);
    // the cicadas swell and die away over a quarter of a minute
    st[24] += dt / 17; if (st[24] >= 1) st[24] -= 1; F sw = 0.5f - 0.5f * cosf(tau * st[24]); F cic = sw * sw * 0.02f * st[4] * quiet;
    if (want[10] != st[25]) { st[25] = want[10]; st[26] = 0.0001f; }                       // a pole goes by
    for (int i = 0; i < n; i++) {
        for (int k = 0; k < 10; k++) st[k] += (want[k] - st[k]) * ease;
        st[11] += (want[11] - st[11]) * ease * 0.3f; st[12] += (want[12] - st[12]) * ease;
        st[30] += (gRoar - st[30]) * ease * 0.3f; st[31] += (gCrash - st[31]) * ease; st[32] += (gHiss - st[32]) * ease * 0.5f;
        speed = st[0]; F g = st[3], n1 = nz(&x), n2 = nz(&x);
        F sL = 0.62f - 0.38f * st[2], sR = 0.62f + 0.38f * st[2];                          // the sea's side; the forest is the other
        // the surf
        st[40] += (n1 - st[40]) * kLow; st[41] += (n2 - st[41]) * kLow; st[42] += (n1 - st[42]) * kMid; st[43] += (n2 - st[43]) * kMid; st[44] += (n1 - st[44]) * kHi; st[45] += (n2 - st[45]) * kHi;
        F a = st[40] * 2.2f * st[30] + st[42] * st[31] + (n1 - st[44]) * st[32], b = st[41] * 2.2f * st[30] + st[43] * st[31] + (n2 - st[45]) * st[32];
        st[46] += (a - st[46]) * kAir; st[47] += (b - st[47]) * kAir; F q = quiet; F L = st[46] * sL * q, R = st[47] * sR * q;
        // the wind in the palms: a breath underneath, the leaflets' dry patter over it, both with the gust
        st[48] += (n2 - st[48]) * kG; st[49] += (n1 - st[49]) * kG; st[50] += (n1 - st[50]) * kRl; st[51] += (st[50] - st[51]) * kRh; st[52] += (n2 - st[52]) * kRl; st[53] += (st[52] - st[53]) * kRh; st[54] += (n1 - st[54]) * kSlow; st[55] += (n2 - st[55]) * kSlow;
        F gg = g * g, pat = fminf(1.6f, fabsf(st[54]) * 26), pat2 = fminf(1.6f, fabsf(st[55]) * 26);
        L += (st[48] * 0.5f * gg + (st[50] - st[51]) * (0.012f + 0.085f * gg) * (0.4f + pat)) * q; R += (st[49] * 0.5f * gg + (st[52] - st[53]) * (0.012f + 0.085f * gg) * (0.4f + pat2)) * q;
        // the forest's insects, on its own side
        if (cic > 0.0002f) {
            st[27] += 4680 / sr; if (st[27] >= 1) st[27] -= 1; st[28] += 5230 / sr; if (st[28] >= 1) st[28] -= 1; st[29] += 87 / sr; if (st[29] >= 1) st[29] -= 1;
            F pu = 0.5f + 0.5f * sinf(tau * st[29]); F c = (sinf(tau * st[27]) + 0.7f * sinf(tau * st[28])) * pu * pu * cic; L += c * sR; R += c * sL;
        }
        // birds: three voices, each a phrase of notes, then a rest. Voices 0 and 1 sing in the forest, 2 is a gull over the water
        for (int v = 0; v < 3; v++) {
            F *s = st + 60 + v * 12;       // 0 rest left (s), 1 notes left, 2 time in note, 3 note's length, 4 from Hz, 5 to Hz, 6 phase, 7 loudness, 8 pan, 9 gap, 10 kind
            if (s[0] > 0) { s[0] -= 1 / sr; if (s[0] <= 0) {
                s[10] = floorf(uni(&x) * 3); s[7] = 0.25f + 0.75f * uni(&x); s[8] = v == 2 ? 0 : uni(&x) * 0.5f; s[2] = 0;
                if (v == 2) { s[1] = 3 + floorf(uni(&x) * 5); s[3] = 0.34f; s[4] = 1650 + 250 * uni(&x); s[5] = s[4] * 0.62f; s[9] = 0.14f; }
                else if (s[10] < 1) { s[1] = 6 + floorf(uni(&x) * 9); s[3] = 0.055f; s[4] = 3900 + 900 * uni(&x); s[5] = s[4] * 0.78f; s[9] = 0.035f; }          // a trill
                else if (s[10] < 2) { s[1] = 2 + floorf(uni(&x) * 2); s[3] = 0.26f; s[4] = 2300 + 500 * uni(&x); s[5] = s[4] * 1.22f; s[9] = 0.09f; }             // a whistle that rises
                else { s[1] = 4 + floorf(uni(&x) * 4); s[3] = 0.11f; s[4] = 2900 + 1200 * uni(&x); s[5] = s[4] * (0.7f + 0.6f * uni(&x)); s[9] = 0.06f; }         // a warble
            } continue; }
            if (s[1] <= 0) { s[0] = (v == 2 ? 6 : 2.5f) + uni(&x) * (v == 2 ? 14 : 7); continue; }
            s[2] += 1 / sr; if (s[2] > s[3] + s[9]) { s[2] = 0; s[1] -= 1; if (s[10] >= 2 && v < 2) { F w = s[4]; s[4] = s[5]; s[5] = w * (0.9f + 0.2f * uni(&x)); } continue; }
            if (s[2] < s[3]) {
                F u = s[2] / s[3], hz = s[4] + (s[5] - s[4]) * u; s[6] += hz / sr; if (s[6] >= 1) s[6] -= 1;
                F e = sinf(3.14159265f * u); e *= e; F c = sinf(tau * s[6]);
                if (v == 2) { c = 0.6f * c + 0.5f * sinf(2 * tau * s[6]) + 0.35f * sinf(3 * tau * s[6]); c *= 0.75f + 0.25f * sinf(tau * 38 * s[2]); }
                F o = c * e * s[7] * q * (v == 2 ? 0.05f * (0.35f + near_) : 0.055f * st[4]);
                if (v == 2) { L += o * sL; R += o * sR; } else { L += o * (sR - s[8] * 0.4f); R += o * (sL + s[8] * 0.4f); }
            }
        }
        // the rail beside the car: the car's own rush thrown back, chopped by the posts (one every 4 m)
        st[14] += speed / 4 / sr; if (st[14] >= 1) st[14] -= 1;
        F rush = fminf(1, speed / 45); st[56] += (n2 - st[56]) * kRail; st[57] += (st[56] - st[57]) * kRailL;
        F rl = (st[56] - st[57]) * rush * rush * 0.42f * st[5] * (0.55f + 0.45f * cosf(tau * st[14])); L += rl * (0.6f - 0.4f * st[6]); R += rl * (0.6f + 0.4f * st[6]);
        // a power pole goes by: one soft thump of air
        if (st[26] > 0) { st[26] += 1 / sr; F t = st[26], e = (1 - expf(-t * 60)) * expf(-t * 16); st[58] += (n1 - st[58]) * kPole; F o = st[58] * e * rush * 1.1f; L += o * (0.6f - 0.4f * want[13]); R += o * (0.6f + 0.4f * want[13]); if (t > 0.5f) st[26] = 0; }
        // another car: its engine and tyres, higher as it comes and lower as it goes
        if (st[7] > 0.0005f) {
            st[15] += 92 * st[9] / sr; if (st[15] >= 1) st[15] -= 1; F ph = tau * st[15]; F e = 0.5f * sinf(ph) + 0.4f * sinf(2 * ph + 0.5f) + 0.3f * sinf(3 * ph + 1.1f) + 0.15f * sinf(6 * ph);
            F o = (e * 0.35f + (st[56] - st[57]) * 1.3f) * st[7]; L += o * (0.6f - 0.4f * st[8]); R += o * (0.6f + 0.4f * st[8]);
        }
        // stones under the tyres: hits, thick with speed, each ringing for a moment in the wheel arch
        if (st[12] > 0.01f) {
            F ch = fminf(0.06f, (60 + 38 * speed) / sr); if (fabsf(n2) > 1 - ch) st[59] = n1 > 0 ? 1 : -1; st[59] *= 0.93f; st[16] += (st[59] - st[16]) * kStone;
            F lv = st[12] * fminf(1, speed / 14); F o = st[16] * 0.2f * lv + st[41] * 0.75f * lv * fminf(1, speed / 25); L += o; R += o;
        }
        F vol = st[11]; l[i] = tanhf(L) * vol; r[i] = tanhf(R) * vol;
    }
    *seed = x;
}
