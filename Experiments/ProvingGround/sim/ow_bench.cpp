// Open-world rules on a desktop: the 5-minute route from the poses, 60 steps a second. ow_bench RULES PATH [seconds]
// RULES: openworld-bench.rules (ow_bake.py rules); PATH: float32 x, y, z, yaw, onFoot per pose, 20 poses a second.
#include "pg_sim.h"
#include <cstdio>
#include <cstring>
#include <vector>
#include <chrono>
#include <cstdlib>
#include <algorithm>
static std::vector<char> slurp(const char *p) { FILE *f = fopen(p, "rb"); std::vector<char> d; if (!f) return d; fseek(f, 0, SEEK_END); d.resize(ftell(f)); fseek(f, 0, SEEK_SET); fread(d.data(), 1, d.size(), f); fclose(f); return d; }
int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: ow_bench RULES PATH [seconds]\n"); return 2; }
    std::vector<char> r = slurp(argv[1]), path = slurp(argv[2]); bool v2 = r.size() >= 4 && memcmp(r.data(), "OWR2", 4) == 0; if (r.size() < 100 || (memcmp(r.data(), "OWR1", 4) && !v2)) { fprintf(stderr, "bad rules\n"); return 1; }
    const int32_t *n = (const int32_t *)(r.data() + 4); const float *f = (const float *)(r.data() + 4 + 8 * 4); const float *arr = f + (v2 ? 16 : 14);
    OWConfig c{}; c.triangleCount = n[0]; c.hnx = n[1]; c.hny = n[2]; c.obstacleCount = n[3]; c.boxCount = n[4]; c.roadCount = n[5]; c.townFrom = n[6]; c.townTo = n[7];
    c.hox = f[0]; c.hoy = f[1]; c.hstep = f[2]; c.waterLevel = f[3]; c.swampX = f[4]; c.swampY = f[5]; c.swampR = f[6]; c.campX = f[7]; c.campY = f[8];
    c.merchantX = f[9]; c.merchantY = f[10]; c.merchantYaw = f[11]; c.spawnX = f[12]; c.spawnY = f[13];
    c.triangles = arr; arr += size_t(c.triangleCount) * 9; c.height = arr; arr += size_t(c.hnx) * c.hny; c.obstacles = arr; arr += c.obstacleCount * 3; c.boxes = arr; arr += c.boxCount * 6; c.road = arr;
    if (v2) { c.bossX = f[14]; c.bossY = f[15]; }
    bool brutal = v2; c.seed = 7; c.humans = brutal ? 520 : 160; c.animals = brutal ? 120 : 48; c.carts = brutal ? 12 : 6; c.props = brutal ? 60 : 36;
    auto t0 = std::chrono::steady_clock::now(); OWWorld *w = ow_create(&c); if (!w) { fprintf(stderr, "ow_create: %s\n", pg_error()); return 1; }
    printf("create %.0f ms\n", std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count());
    const float *p = (const float *)path.data(); int poses = int(path.size() / 20); int seconds = argc > 3 ? atoi(argv[3]) : poses / 20;
    std::vector<PGDraw> draws(4096); std::vector<OWEvent> ev(512); int64_t seq = 0, evs = 0; int maxDraws = 0;
    for (int t = 0; t < seconds * 60; t++) {
        int k = std::min(poses - 1, t / 3); OWPlayer pl{p[k * 5], p[k * 5 + 1], p[k * 5 + 2], p[k * 5 + 3], float(6.0 + 24.0 * t / (seconds * 60.0)), int(p[k * 5 + 4])};
        ow_step(w, &pl); if (t % 2 == 0) { int d = ow_draws(w, draws.data(), 4096); if (d > maxDraws) maxDraws = d; evs += ow_events(w, ev.data(), 512, &seq); }
        if (t % 1800 == 0 || t == seconds * 60 - 1) { OWStats s; ow_stats(w, &s);
            printf("t=%3ds active %d (vil %d grd %d ban %d mon %d wolf %d deer %d dog %d) carts %d burning %d | spawns %lld swings %lld hits %lld clash %lld bolts %lld igni %lld aard %lld kills %lld playerHits %lld | step %.3f ms mean %.3f max %.2f\n",
                   t / 60, s.active, s.villagers, s.guards, s.bandits, s.monsters, s.wolves, s.deer, s.dogs, s.carts, s.burning, (long long)s.spawns, (long long)s.swings, (long long)s.meleeHits, (long long)s.clashes, (long long)s.bolts, (long long)s.igni, (long long)s.aard, (long long)s.kills, (long long)s.playerHits, s.lastStepMs, s.meanStepMs, s.maxStepMs);
            if (v2) printf("      boss health %.0f attacks %d\n", s.bossHealth, s.bossAttacks); }
    }
    OWStats s; ow_stats(w, &s); printf("events %lld, most things drawn at once %d, raycasts %lld, hash %016llx\n", (long long)evs, maxDraws, (long long)s.raycasts, (unsigned long long)s.hash);
    ow_destroy(w); return 0;
}
