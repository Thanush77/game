// SALTLINE: a racing flat-six on paper, for its sound (25 December 2026). Everything here is arithmetic of our own: no recording, no other
// program's code. (That gas pulses worked out cylinder by cylinder sound like an engine is what the open-source engine-sim showed; its code, MIT, is not used.)
//
// What is worked out, 144,000 times a second of sound:
//   six cylinders (4.2 litres; their volume by the crank, the burning by Wiebe's curve, no two cycles alike, no two cylinders quite alike),
//   their valves (choked and unchoked flow by the lift),
//   the gas in every pipe as it really moves (Euler's equations in one dimension, second order: a hard push steepens to a shock on its way, which is the bark):
//   intake trumpets with a throttle each, the airbox and its snorkel; exhaust primaries of unequal length, two collectors, two pipes, two
//   silencers with a hole between them, two tail pipes whose open ends throw a part back and let a part out;
//   turbulence where pipes meet and in the jet behind each tail pipe; valves landing on their seats and the burning's knock through the block.
// Out: 32-bit floats, three voices a sample at 144 kHz: the exhaust and the intake as sound pressure (Pa) at 5 m, the block (Pa, roughly).
//   engine loop RPM GAS CYCLES SETTLE SEED OUT     GAS 0 (shut) to 1 (open)
//   engine pop JOULES PLACE SEED OUT               a pocket of unburnt fuel going off in the hot, idle exhaust (PLACE 0 collector to 1 silencer)
// cc -O3 -march=native -ffast-math engine.c -o engine -lm        (about 1.5 to 4 seconds of one core for one second of sound)
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define FS 144000.0
#define G 1.34
#define RG 287.0
#define PA 101325.0
#define TA 298.0
#define MAXN 160
static const double PI = 3.14159265358979, dt = 1 / FS;
static uint64_t rs = 88172645463325252ull;
static double uni(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return (double)(rs >> 11) / 9007199254740992.0; }
static double gauss(void) { double s = 0; for (int i = 0; i < 6; i++) s += uni(); return (s - 3) * 1.41421356; }
static double clampd(double x, double a, double b) { return x < a ? a : x > b ? b : x; }

typedef struct { int n; double dx, af[MAXN + 1], ac[MAXN], r[MAXN + 4], m[MAXN + 4], e[MAXN + 4]; double twall, rough, diam[MAXN];
                 double fl[3], fr[3];      // what goes through the two ends (mass, momentum, energy, per area, + along the pipe)
                 int thr; double tharea; } Pipe;

static void set(Pipe *p, double len, double d0, double d1, double T, double tw) {
    p->n = (int)(len / 0.0142 + 0.5); p->dx = len / p->n; p->twall = tw; p->rough = 0.022; p->thr = -1; p->tharea = 0;
    for (int i = 0; i <= p->n; i++) { double d = d0 + (d1 - d0) * i / p->n; p->af[i] = PI * d * d / 4; }
    for (int i = 0; i < p->n; i++) { p->ac[i] = 0.5 * (p->af[i] + p->af[i + 1]); p->diam[i] = sqrt(4 * p->ac[i] / PI); p->r[i + 2] = PA / (RG * T); p->m[i + 2] = 0; p->e[i + 2] = PA / (G - 1); }
}
static void areas(Pipe *p) { for (int i = 0; i < p->n; i++) { p->ac[i] = 0.5 * (p->af[i] + p->af[i + 1]); p->diam[i] = sqrt(4 * p->ac[i] / PI); } }
static inline void hll(double rl, double ul, double pl, double rr, double ur, double pr, double *f) {
    double cl = sqrt(G * pl / rl), cr = sqrt(G * pr / rr), sl = fmin(fmin(ul - cl, ur - cr), 0), sr = fmax(fmax(ul + cl, ur + cr), 0), w = 1 / (sr - sl);
    double el = pl / (G - 1) + 0.5 * rl * ul * ul, er = pr / (G - 1) + 0.5 * rr * ur * ur;
    f[0] = (sr * rl * ul - sl * rr * ur + sl * sr * (rr - rl)) * w;
    f[1] = (sr * (rl * ul * ul + pl) - sl * (rr * ur * ur + pr) + sl * sr * (rr * ur - rl * ul)) * w;
    f[2] = (sr * ul * (el + pl) - sl * ur * (er + pr) + sl * sr * (er - el)) * w;
}
// mass a second through a hole of area a from (p1,T1) to (p2,T2), + from 1 to 2; h: the enthalpy it carries a kilogram
static double hole(double a, double p1, double T1, double p2, double T2, double *h) {
    double s = 1, p, T, q; if (p1 >= p2) { p = p1; T = T1; q = p2 / p1; } else { p = p2; T = T2; q = p1 / p2; s = -1; }
    *h = G * RG / (G - 1) * T; const double crit = 0.5386; double f;                 // (2/(g+1))^(g/(g-1))
    if (q < crit) f = sqrt(G) * pow(2 / (G + 1), (G + 1) / (2 * (G - 1))); else { double x = pow(q, 1 / G); f = x * sqrt(2 * G / (G - 1) * fmax(0, 1 - q / x)); }
    return s * a * p / sqrt(RG * T) * f;
}
static double pcell(const Pipe *p, int i) { double r = p->r[i + 2], m = p->m[i + 2]; return (G - 1) * (p->e[i + 2] - 0.5 * m * m / r); }
static void step(Pipe *p) {
    int n = p->n; double R[MAXN + 4], U[MAXN + 4], P[MAXN + 4], rl[MAXN + 4], ul[MAXN + 4], pl[MAXN + 4], rr[MAXN + 4], ur[MAXN + 4], pr[MAXN + 4], F0[MAXN + 1], F1[MAXN + 1], F2[MAXN + 1];
    const double k = 0.5 * dt / p->dx;
    for (int i = 0; i < n; i++) { R[i] = p->r[i + 2]; U[i] = p->m[i + 2] / R[i]; P[i] = (G - 1) * (p->e[i + 2] - 0.5 * R[i] * U[i] * U[i]); }
#pragma GCC ivdep
    for (int i = 0; i < n; i++) {
        int a = i ? i - 1 : 0, b = i < n - 1 ? i + 1 : n - 1;
        double q, x = R[i] - R[a], y = R[b] - R[i]; q = x * y; double dr = q > 0 ? 2 * q / (x + y) : 0;
        x = U[i] - U[a]; y = U[b] - U[i]; q = x * y; double du = q > 0 ? 2 * q / (x + y) : 0;
        x = P[i] - P[a]; y = P[b] - P[i]; q = x * y; double dp = q > 0 ? 2 * q / (x + y) : 0;
        double tr = -k * (U[i] * dr + R[i] * du), tu = -k * (U[i] * du + dp / R[i]), tp = -k * (U[i] * dp + G * P[i] * du);
        rl[i] = R[i] + tr - 0.5 * dr; rr[i] = R[i] + tr + 0.5 * dr; ul[i] = U[i] + tu - 0.5 * du; ur[i] = U[i] + tu + 0.5 * du; pl[i] = P[i] + tp - 0.5 * dp; pr[i] = P[i] + tp + 0.5 * dp;
    }
#pragma GCC ivdep
    for (int i = 1; i < n; i++) { double f[3]; hll(rr[i - 1], ur[i - 1], pr[i - 1], rl[i], ul[i], pl[i], f); F0[i] = f[0]; F1[i] = f[1]; F2[i] = f[2]; }
    F0[0] = p->fl[0]; F1[0] = p->fl[1]; F2[0] = p->fl[2]; F0[n] = p->fr[0]; F1[n] = p->fr[1]; F2[n] = p->fr[2];
    double lm = 0, le = 0, pL = 0, pR = 0; int t = p->thr;
    if (t > 0) { double h; lm = hole(p->tharea, P[t - 1], P[t - 1] / (RG * R[t - 1]), P[t], P[t] / (RG * R[t]), &h); le = lm * h; pL = P[t - 1]; pR = P[t]; F0[t] = lm / p->af[t]; F2[t] = le / p->af[t]; F1[t] = 0; }
    double ch = 4 * dt;
#pragma GCC ivdep
    for (int i = 0; i < n; i++) {
        double w = dt / (p->ac[i] * p->dx), a0 = p->af[i], a1 = p->af[i + 1]; double fa = F1[i], fb = F1[i + 1];
        if (i == t) fa = pR; if (i + 1 == t) fb = pL;
        double au = fabs(U[i]), T = P[i] / (RG * R[i]);
        double fric = 0.5 * p->rough * R[i] * U[i] * au / p->diam[i], heat = 0.5 * p->rough * R[i] * (au + 8) * 0.5 * (G * RG / (G - 1)) * (T - p->twall) / p->diam[i];
        p->r[i + 2] += w * (a0 * F0[i] - a1 * F0[i + 1]); p->m[i + 2] += w * (a0 * fa - a1 * fb + P[i] * (a1 - a0)) - dt * fric; p->e[i + 2] += w * (a0 * F2[i] - a1 * F2[i + 1]) - 0.25 * ch * heat;
    }
}
// an end that lies against a vessel (mass, energy in it, volume v): the flow by the waves on both sides
typedef struct { double mass, en, v, T, p; } Vessel;
static void vset(Vessel *q, double v, double T) { q->v = v; q->T = T; q->p = PA; q->mass = PA * v / (RG * T); q->en = PA * v / (G - 1); }
static void vupd(Vessel *q) { q->p = (G - 1) * q->en / q->v; q->T = q->p * q->v / (RG * q->mass); }
static void meet(Pipe *p, int right, Vessel *q, double loss) {
    int i = right ? p->n - 1 : 0; double r = p->r[i + 2], u = p->m[i + 2] / r, P = pcell(p, i), rv = q->p / (RG * q->T); double f[3];
    if (right) { hll(r, u, P, rv, u * loss, q->p, f); double a = p->af[p->n]; q->mass += dt * f[0] * a; q->en += dt * f[2] * a; memcpy(p->fr, f, sizeof f); }
    else { hll(rv, u * loss, q->p, r, u, P, f); double a = p->af[0]; q->mass -= dt * f[0] * a; q->en -= dt * f[2] * a; memcpy(p->fl, f, sizeof f); }
}
// an open end: the air outside pushes back by its weight and lets some of the sound go (resistance and mass side by side)
typedef struct { double il, u, t0; } Mouth;
static void open_end(Pipe *p, Mouth *o) {
    int i = p->n - 1; double r = p->r[i + 2], u = p->m[i + 2] / r, P = pcell(p, i), a = sqrt(p->af[p->n] / PI), c = sqrt(G * P / r), z = r * c;
    double pp = 1.0 * (u - o->il); o->il += dt * pp * c / (0.613 * a); double pb = PA + clampd(z * pp, -30000, 60000);
    double way = clampd(0.5 + u / 24, 0, 1), rb = way * r * pow(pb / P, 1 / G) + (1 - way) * PA / (RG * TA);      // out: its own gas; in: the air outside (softly from one to the other)
    if (u <= 0) pb -= 0.5 * rb * u * u; double ue = u + (P - pb) / z;
    double f[3]; if (u > c) { hll(r, u, P, r, u, P, f); ue = u; o->il = u; } else hll(r, u, P, rb, ue, pb, f);          // (faster than sound nothing comes back)
    memcpy(p->fr, f, sizeof f); o->u = ue;
}
static void wall(Pipe *p, int right) { int i = right ? p->n - 1 : 0; double *f = right ? p->fr : p->fl; f[0] = 0; f[1] = pcell(p, i); f[2] = 0; }

// ---- the engine
static const double BORE = 0.1045, STROKE = 0.0815, ROD = 0.137, CR = 13.0;
typedef struct { double th, m, U, p, V, T, fresh, q, soi, dur, burnt, eff, dpf, pold; int fire; double le, li; Pipe in, ex; } Cyl;
static double vol(double th) { double r = STROKE / 2, a = PI * BORE * BORE / 4, vd = a * STROKE; return vd / (CR - 1) + a * (r + ROD - r * cos(th) - sqrt(ROD * ROD - r * r * sin(th) * sin(th))); }
static double lift(double deg, double open, double dur, double top) { double x = fmod(deg - open + 1440, 720) / dur; if (x >= 1) return 0; double s = sin(PI * x); return top * pow(s, 1.55); }
typedef struct { double a, b, y1, y2, g; } Ring;
static void ringset(Ring *r, double hz, double dec) { double k = exp(-1 / (dec * FS)); r->a = 2 * k * cos(2 * PI * hz / FS); r->b = -k * k; r->g = (1 - k) * 1; r->y1 = r->y2 = 0; }
static double ringgo(Ring *r, double x) { double y = r->g * x + r->a * r->y1 + r->b * r->y2; r->y2 = r->y1; r->y1 = y; return y; }

static Cyl cy[6]; static Pipe sec[2], duct; static Vessel col[2], box; static Mouth tail[2], snork;
static double hot, ownq[6], owna[6];
static void build(double gas) {
    static const double prim[6] = {0.545, 0.495, 0.600, 0.530, 0.480, 0.575}, trum[6] = {0.262, 0.258, 0.262, 0.260, 0.256, 0.264};
    hot = 780 + 330 * gas;
    for (int c = 0; c < 6; c++) {
        set(&cy[c].ex, prim[c], 0.041, 0.0445, hot, 0.72 * hot); set(&cy[c].in, trum[c], 0.046, 0.058, 310, 330);
        cy[c].in.thr = cy[c].in.n * 45 / 100;
        cy[c].m = PA * vol(0) / (RG * 600); cy[c].U = PA * vol(0) / (G - 1); cy[c].fire = 0; cy[c].fresh = 0; ownq[c] = 1 + 0.030 * sin(c * 2.4 + 1); owna[c] = 1.6 * sin(c * 1.7 + 0.4);
    }
    for (int b = 0; b < 2; b++) {
        double len = b ? 1.52 : 1.60; set(&sec[b], len, 0.0635, 0.0635, hot * 0.93, 0.66 * hot);
        // pipe 0.85 m, a silencer 0.30 m long and 135 mm wide, a tail pipe of 80 mm
        for (int i = 0; i <= sec[b].n; i++) { double x = i * sec[b].dx, s0 = len - 0.62, s1 = len - 0.32, d;
            if (x < s0) d = 0.0635; else if (x < s0 + 0.05) d = 0.0635 + (0.135 - 0.0635) * (x - s0) / 0.05; else if (x < s1 - 0.04) d = 0.135; else if (x < s1) d = 0.135 + (0.080 - 0.135) * (x - s1 + 0.04) / 0.04; else d = 0.080 + 0.006 * (x - s1) / 0.32; sec[b].af[i] = PI * d * d / 4; }
        areas(&sec[b]); vset(&col[b], 0.00034, hot * 0.95); tail[b].il = 0;
    }
    vset(&box, 0.013, 305); set(&duct, 0.42, 0.125, 0.105, 300, 305); snork.il = 0;
}
int main(int argc, char **argv) {
    if (argc < 5) return 1; int pop = !strcmp(argv[1], "pop"); double rpm = 1000, gas = 1; int cycles = 1; double settle = 0; const char *out;
    double joule = 0, place = 0;
    if (pop) { joule = atof(argv[2]); place = atof(argv[3]); rs ^= (uint64_t)atoi(argv[4]) * 2654435761u; out = argv[5]; gas = 0.4; }
    else { rpm = atof(argv[2]); gas = atof(argv[3]); cycles = atoi(argv[4]); settle = atof(argv[5]); rs ^= (uint64_t)atoi(argv[6]) * 2654435761u; out = argv[7]; }
    for (int i = 0; i < 20; i++) uni();
    build(gas); FILE *f = fopen(out, "wb"); if (!f) return 2;
    double w = rpm / 60 * 2 * PI, deg = 0; long n0 = pop ? 0 : (long)(ceil(settle * rpm / 120) * 120 / rpm * FS + 0.5), n = pop ? (long)(0.42 * FS) : n0 + (long)(cycles * 120 / rpm * FS + 0.5);
    static const int order[6] = {0, 5, 1, 3, 2, 4};                       // 1-6-2-4-3-5; 1 to 3 on the left, 4 to 6 on the right
    double at[6]; for (int k = 0; k < 6; k++) at[order[k]] = 120.0 * k;
    double full = PI * 0.052 * 0.052 / 4; int idle = gas < 0.02 && rpm < 1700, over = gas < 0.02 && !idle;
    double lo = gas < 0.02 ? (idle ? 0.0068 : 0.010) : 0.012 + 0.5 * gas * gas; double thr = full * lo; int wide = gas > 0.95;
    for (int c = 0; c < 6; c++) { cy[c].in.tharea = thr; if (wide) cy[c].in.thr = -1; }
    double work = 0, air = 0, jet[2][4] = {{0}}, uo[2] = {0}, ui = 0; Ring rg[6], pk[5];
    ringset(&rg[0], 1450, 0.0022); ringset(&rg[1], 2380, 0.0016); ringset(&rg[2], 3720, 0.0012); ringset(&rg[3], 5650, 0.0008); ringset(&rg[4], 890, 0.003); ringset(&rg[5], 7900, 0.0006);
    ringset(&pk[0], 640, 0.0030); ringset(&pk[1], 1080, 0.0022); ringset(&pk[2], 1730, 0.0016); ringset(&pk[3], 2650, 0.0011); ringset(&pk[4], 4300, 0.0007);
    double popat = 0.02, popdur = 0.0005 + 0.0007 * uni(), popmore = 0.35 + 0.35 * uni(); int side = 0, again = 1 + (int)(uni() * 2.6); double seat[6][2] = {{0}}; double jn[2] = {0}, jl[2] = {0};
    double hiss = 0, hl = 0, hh = 0;
    for (long t = 0; t < n; t++) {
        double tick = 0, knock = 0;
        if (!pop) {
            deg = 360 * rpm / 60 * t * dt;
            for (int c = 0; c < 6; c++) {
                Cyl *q = &cy[c]; double d = fmod(deg - at[c] + 720, 720), th = d * PI / 180;            // 0: top, firing
                double V = vol(th), dV = V - vol(th - w * dt); q->V = V; q->p = (G - 1) * q->U / V; q->T = q->p * V / (RG * q->m);
                double le = lift(d, 122, 264, 0.0125), li = lift(d, 326, 274, 0.0135);
                double ae = fmin(2 * PI * 0.0345 * le * 0.80, 2 * PI * 0.0345 * 0.0345 / 4 * 0.86), ai = fmin(2 * PI * 0.0415 * li * 0.80, 2 * PI * 0.0415 * 0.0415 / 4 * 0.90), h;
                // the valves
                double Pe = pcell(&q->ex, 0), Te = Pe / (RG * q->ex.r[2]), Pi = pcell(&q->in, 0), Ti = Pi / (RG * q->in.r[2]), dm = 0, dU = 0, md;
                if (ae > 0) { md = hole(ae, q->p, q->T, Pe, Te, &h); dm -= md; dU -= md * h; double A = q->ex.af[0], u = md / (A * (md > 0 ? Pe / (RG * fmax(300, q->T * 0.9)) : q->ex.r[2])); q->ex.fl[0] = md / A; q->ex.fl[1] = Pe + 0.35 * md / A * clampd(u, -600, 600); q->ex.fl[2] = md * h / A; } else wall(&q->ex, 0);
                if (ai > 0) { md = hole(ai, Pi, Ti, q->p, q->T, &h); dm += md; dU += md * h; q->fresh += md * dt; double A = q->in.af[0]; q->in.fl[0] = -md / A; q->in.fl[1] = Pi; q->in.fl[2] = -md * h / A; if (t >= n0) air += md * dt; } else wall(&q->in, 0);
                // the landing of the valves
                if (le < 0.0003 && q->le >= 0.0003) seat[c][0] = 1; if (li < 0.0003 && q->li >= 0.0003) seat[c][1] = 1; q->le = le; q->li = li;
                for (int k = 0; k < 2; k++) if (seat[c][k] > 0) { tick += seat[c][k] * gauss() * (k ? 1 : 0.8); seat[c][k] *= 0.93; if (seat[c][k] < 0.01) seat[c][k] = 0; }
                // the burning
                if (d >= 600 && d < 640 && !q->fire) {
                    q->fire = 1; q->burnt = 0; double air1 = fmax(0, q->fresh); q->fresh = 0; double var = gas > 0.6 ? 0.022 : gas > 0.02 ? 0.05 : 0.14;
                    q->eff = clampd((1 + var * gauss()) * ownq[c], 0, 1.4); q->soi = 720 - (gas > 0.6 ? 26 : 30) + owna[c] + (0.8 + 2.2 * (1 - gas)) * gauss(); q->dur = 52 + 14 * (1 - gas) + 3 * gauss();
                    if (idle) { q->soi = 722 + 6 * gauss(); q->dur = 74; if (uni() < 0.05) q->eff *= 0.35; }
                    // held back by its own weight: the fuel is cut; what is left in the ports burns now and then, late, into the open valve
                    if (over) { if (uni() < 0.30) { q->eff = 0.25 + 0.55 * uni(); q->soi = 752 + 24 * uni(); q->dur = 95; } else q->eff = 0; }
                    q->q = air1 * 2.45e6 * q->eff;
                }
                if (d > 200 && d < 300) q->fire = 0;
                if (q->q > 0) { double x = (d < 360 ? d + 720 : d) - q->soi; if (x > 0 && x < 1.4 * q->dur) { double b = 1 - exp(-5 * pow(x / q->dur, 3)); if (b > q->burnt) { dU += q->q * (b - q->burnt) / dt; q->burnt = b; } } }
                double Sp = 2 * STROKE * rpm / 60, hc = 3.26 * pow(BORE, -0.2) * pow(q->p * 1e-3, 0.8) * pow(q->T, -0.55) * pow(2.28 * Sp + 4, 0.8) * 1.25, area = 2 * PI * BORE * BORE / 4 + PI * BORE * (4 * V / (PI * BORE * BORE));
                q->m += dm * dt; q->U += dU * dt - q->p * dV - hc * area * (q->T - 480) * dt; if (q->m < 1e-6) q->m = 1e-6; if (q->U < 1) q->U = 1;
                if (t >= n0) work += q->p * dV; double dp = (q->p - q->pold) * FS * 1e-9; q->pold = q->p; q->dpf += (dp - q->dpf) * 0.35; knock += q->dpf;
            }
        } else {
            for (int c = 0; c < 6; c++) { wall(&cy[c].ex, 0); wall(&cy[c].in, 0); }
            double s = t * dt - popat; if (s > 0 && s < popdur) { Pipe *p = &sec[side]; int k = 2 + (int)(place * 0.8 / p->dx); double each = joule / 5 * dt / popdur * 2 * sin(PI * s / popdur) * sin(PI * s / popdur) * (0.7 + 0.6 * uni()); for (int i = k; i < k + 5; i++) p->e[i + 2] += each / (p->ac[i] * p->dx); }
            if (s >= popdur && again > 0) { again--; popat = t * dt + 0.006 + 0.022 * uni(); joule *= popmore; side = 1 - side; place = uni(); popdur = 0.0004 + 0.0007 * uni(); }          // (one going off sets off the next)
        }
        // the pipes' far ends
        for (int c = 0; c < 6; c++) { meet(&cy[c].ex, 1, &col[c / 3], 0.55); meet(&cy[c].in, 1, &box, 0); }
        for (int b = 0; b < 2; b++) {
            meet(&sec[b], 0, &col[b], 0.8); open_end(&sec[b], &tail[b]);
            // turbulence where the three pipes meet and where the silencer opens: the pressure there shivers by a part of the flow's own
            jn[b] += (gauss() - jn[b]) * 0.30; jl[b] += (jn[b] - jl[b]) * 0.02; Pipe *p = &sec[b]; double sh = (jn[b] - jl[b]);
            int k1 = 3, k2 = (int)((p->n * p->dx - 0.60) / p->dx); for (int j = 0; j < 2; j++) { int k = j ? k2 : k1; double r = p->r[k + 2], u = p->m[k + 2] / r; p->e[k + 2] += 0.022 * r * u * u * sh / (G - 1); }
        }
        meet(&duct, 0, &box, 0); open_end(&duct, &snork);
        for (int c = 0; c < 6; c++) { step(&cy[c].ex); step(&cy[c].in); } step(&sec[0]); step(&sec[1]); step(&duct);
        {   // the hole between the silencers
            int k0 = sec[0].n - (int)(0.46 / sec[0].dx), k1 = sec[1].n - (int)(0.46 / sec[1].dx); double h, p0 = pcell(&sec[0], k0), p1 = pcell(&sec[1], k1), T0 = p0 / (RG * sec[0].r[k0 + 2]), T1 = p1 / (RG * sec[1].r[k1 + 2]);
            double md = hole(PI * 0.050 * 0.050 / 4, p0, T0, p1, T1, &h) * 0.8, lim0 = 0.02 * sec[0].r[k0 + 2] * sec[0].ac[k0] * sec[0].dx / dt; md = clampd(md, -lim0, lim0); double w0 = dt / (sec[0].ac[k0] * sec[0].dx), w1 = dt / (sec[1].ac[k1] * sec[1].dx);
            sec[0].r[k0 + 2] -= md * w0; sec[0].e[k0 + 2] -= md * h * w0; sec[1].r[k1 + 2] += md * w1; sec[1].e[k1 + 2] += md * h * w1; }
        for (int b = 0; b < 2; b++) vupd(&col[b]); vupd(&box);
        // the sound: an open end sounds by how fast its flow changes; its jet hisses by the flow itself
        double ex = 0; for (int b = 0; b < 2; b++) {
            double A = sec[b].af[sec[b].n], u = tail[b].u, du = (u - uo[b]) * FS; uo[b] = u; ex += 1.2 * A * du / (4 * PI * 5);
            double au = fabs(u), D = 0.086, fc = clampd(0.32 * au / D, 80, 9000), g1 = 1 - exp(-2 * PI * fc * 2.2 / FS), g0 = 1 - exp(-2 * PI * fc * 0.45 / FS); double x = gauss() * sqrt(FS / 48000);
            jet[b][0] += (x - jet[b][0]) * g1; jet[b][1] += (jet[b][0] - jet[b][1]) * g1; jet[b][2] += (jet[b][1] - jet[b][2]) * g0; double band = (jet[b][1] - jet[b][2]) / sqrt(g1 * 0.6 + 1e-9);
            ex += band * 1.2 * au * au * 4.0e-4 * (0.35 + fmin(1.5, au / 160)); }
        double A = duct.af[duct.n], in = 1.2 * A * (snork.u - ui) * FS / (4 * PI * 5); ui = snork.u;
        // (and the rush of air past the throttles, heard through the trumpets)
        double fl = 0; for (int c = 0; c < 6; c++) { int k = cy[c].in.n / 2; fl += fabs(cy[c].in.m[k + 2]) * (wide ? 1 : 1.6); } hiss = gauss(); hl += (hiss - hl) * 0.26; hh += (hl - hh) * 0.035; in += (hl - hh) * fl * 0.0011;
        double me = 0, rs2 = rpm / 8000; for (int k = 0; k < 6; k++) me += ringgo(&rg[k], tick) * 0.9 * rs2 * sqrt(rs2); for (int k = 0; k < 5; k++) me += ringgo(&pk[k], knock) * 0.004;
        if (t >= n0) { float v[3] = {(float)ex, (float)in, (float)me}; fwrite(v, 4, 3, f); }
        if (!(ex == ex) || fabs(ex) > 1e6) { fprintf(stderr, "lost its footing at %ld (%g)\n", t, ex); return 3; }
    }
    fclose(f); if (!pop) printf("rpm %.0f gas %.2f torque %.0f Nm (gas work) air %.0f%% col %.0f K\n", rpm, gas, work / cycles / (4 * PI), 100 * air / cycles / (6 * PI * BORE * BORE / 4 * STROKE * 1.184), col[0].T); return 0;
}
