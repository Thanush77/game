/* HALLOW drawing agent: the 20% governor (issue 3, "feels like 120 FPS on 10-20% of the chip").
 *
 * Every cycle = 1 real frame + N painted frames (30 real + 90 painted = 120 shown per second).
 * After each cycle HALLOW reports the measured GPU time. The governor sets the render scale
 * (share of screen pixels drawn, upscaled by MetalFX) so the GPU share stays at the target.
 * It also decides when fast action needs a real frame instead of a painted one, paying for it
 * from budget saved in calm moments.
 * If painted frames alone exceed the budget, no resolution can fix it: the governor raises
 * over_budget so the owner sees the real numbers instead of a hidden failure.
 *
 * Where it goes: HALLOW app, Engine/Composer/.
 */
#ifndef HL_GOVERNOR_H
#define HL_GOVERNOR_H

typedef struct {
    double target_share;     /* 0.20 = 20% of the GPU */
    double cycle_ms;         /* 1000 / real fps, e.g. 33.3 */
    int    paints_per_real;  /* 3 for 30 -> 120 */
    double exponent;         /* GPU time ~ pixels^exponent (0.75 measured from desktop benchmarks) */
    float  scale, min_scale, max_scale;
    double max_step;         /* largest scale change per cycle, e.g. 0.10 = 10% */
    double credit_ms;        /* budget saved in calm cycles, spent on forced real frames */
    double credit_cap_ms;
    int    over_budget;      /* painted frames alone exceed the budget */
} hl_governor;

void  hl_gov_init(hl_governor *g, double target_share, double real_fps, int paints_per_real);
/* Report one finished cycle: GPU ms of its real frame, of its painted frames, and of any
 * extra real frames forced by fast action (paid from saved credit, not used to set the scale). */
void  hl_gov_report(hl_governor *g, double real_ms, double paint_ms_total, double forced_ms);
/* Should the next in-between frame be a real one? hole_share = share of pixels the warp
 * could not fill last time; turn_deg = camera turn since the last real frame. */
int   hl_gov_force_real(hl_governor *g, float hole_share, float turn_deg, double est_real_ms);

#endif
