/* HALLOW 20% governor implementation. See governor.h. */
#include "governor.h"
#include <math.h>

void hl_gov_init(hl_governor *g, double target_share, double real_fps, int paints_per_real)
{
    g->target_share = target_share;
    g->cycle_ms = 1000.0 / real_fps;
    g->paints_per_real = paints_per_real;
    g->exponent = 0.75;
    g->scale = 0.25f; g->min_scale = 0.02f; g->max_scale = 1.0f;
    g->max_step = 0.10;
    g->credit_ms = 0.0; g->credit_cap_ms = 2.0 * g->cycle_ms * target_share;
    g->over_budget = 0;
}

void hl_gov_report(hl_governor *g, double real_ms, double paint_ms_total, double forced_ms)
{
    double budget = g->target_share * g->cycle_ms;           /* GPU ms allowed per cycle */
    double spare = budget - (real_ms + paint_ms_total);       /* forced frames were already paid from credit */
    (void)forced_ms;
    g->credit_ms = fmin(g->credit_cap_ms, fmax(0.0, g->credit_ms + spare));
    double room_for_real = budget - paint_ms_total;
    if (room_for_real <= 0.0) {                               /* painting alone is too costly */
        g->over_budget = 1;
        g->scale = g->min_scale;
        return;
    }
    g->over_budget = 0;
    /* real_ms ~ scale^exponent: pick the scale that makes the real frame fill the room left */
    double want = g->scale * pow(room_for_real / fmax(real_ms, 1e-3), 1.0 / g->exponent);
    double lo = g->scale * (1.0 - g->max_step), hi = g->scale * (1.0 + g->max_step);
    want = fmin(fmax(want, lo), hi);
    g->scale = (float)fmin(fmax(want, g->min_scale), g->max_scale);
}

int hl_gov_force_real(hl_governor *g, float hole_share, float turn_deg, double est_real_ms)
{
    int fast = hole_share > 0.30f || turn_deg > 25.0f;       /* explosion, sharp turn */
    if (!fast || g->credit_ms < est_real_ms) return 0;        /* calm, or no saved budget: paint */
    g->credit_ms -= est_real_ms;
    return 1;
}
