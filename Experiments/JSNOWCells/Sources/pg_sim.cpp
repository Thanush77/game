// Proving Ground rules. See pg_sim.h. Deterministic: one random stream, fixed update order, no clocks in the rules.
#include "pg_sim.h"
#include <vector>
#include <cmath>
#include <cstring>
#include <chrono>
#include <algorithm>
#include <string>

namespace {

const float DT = 1.0f / 60.0f, INF = 1e30f, PI = 3.14159265358979f, G = 386.1f;   // gravity, inches/s^2

struct V3 {
    float x = 0, y = 0, z = 0;
    V3() {}
    V3(float a, float b, float c) : x(a), y(b), z(c) {}
    V3 operator+(V3 o) const { return {x + o.x, y + o.y, z + o.z}; }
    V3 operator-(V3 o) const { return {x - o.x, y - o.y, z - o.z}; }
    V3 operator*(float s) const { return {x * s, y * s, z * s}; }
};
float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
V3 cross(V3 a, V3 b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
float len(V3 a) { return std::sqrt(dot(a, a)); }
float len2d(V3 a) { return std::sqrt(a.x * a.x + a.y * a.y); }
V3 norm(V3 a) { float l = len(a); return l > 1e-9f ? a * (1 / l) : V3(0, 0, 0); }
float wrapDeg(float a) { while (a > 180) a -= 360; while (a < -180) a += 360; return a; }
float yawOf(V3 v) { return std::atan2(v.y, v.x) * 180 / PI; }

struct Rng {
    uint64_t s;
    explicit Rng(uint64_t seed) { s = seed * 0x9E3779B97F4A7C15ull + 0x632BE59BD9B4E019ull; if (!s) s = 1; }
    uint32_t next() { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return uint32_t(s >> 32); }
    float uni() { return float(next() >> 8) * (1.0f / 16777216.0f); }
    float range(float a, float b) { return a + (b - a) * uni(); }
    int below(int n) { return n > 0 ? int(next() % uint32_t(n)) : 0; }
};

// ---- world triangles in a uniform grid, for bullets and ground height -------------------------------------------
struct TriGrid {
    float ox = 0, oy = 0, oz = 0, cell = 48; int nx = 1, ny = 1, nz = 1;
    std::vector<uint32_t> start, items; std::vector<float> tri; std::vector<uint32_t> stamp; uint32_t ray = 0;
    int64_t casts = 0;

    void build(const float *t, int n) {
        tri.assign(t, t + size_t(n) * 9); stamp.assign(n, 0);
        float lo[3] = {INF, INF, INF}, hi[3] = {-INF, -INF, -INF};
        for (size_t i = 0; i < size_t(n) * 3; i++) for (int k = 0; k < 3; k++) { lo[k] = std::min(lo[k], t[i * 3 + k]); hi[k] = std::max(hi[k], t[i * 3 + k]); }
        ox = lo[0] - 1; oy = lo[1] - 1; oz = lo[2] - 1;
        float vol = (hi[0] - ox) * (hi[1] - oy) * (hi[2] - oz); cell = std::max(48.0f, std::cbrt(vol / 4.0e6f));   // big worlds: at most ~4M cells
        nx = std::max(1, int((hi[0] - ox) / cell) + 2); ny = std::max(1, int((hi[1] - oy) / cell) + 2); nz = std::max(1, int((hi[2] - oz) / cell) + 2);
        std::vector<uint32_t> count(size_t(nx) * ny * nz + 1, 0);
        auto forCells = [&](int i, auto f) {
            const float *a = &tri[size_t(i) * 9]; float l[3], h[3];
            for (int k = 0; k < 3; k++) { l[k] = std::min({a[k], a[3 + k], a[6 + k]}); h[k] = std::max({a[k], a[3 + k], a[6 + k]}); }
            int x0 = int((l[0] - ox) / cell), x1 = int((h[0] - ox) / cell), y0 = int((l[1] - oy) / cell), y1 = int((h[1] - oy) / cell), z0 = int((l[2] - oz) / cell), z1 = int((h[2] - oz) / cell);
            for (int z = z0; z <= z1; z++) for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) f((size_t(z) * ny + y) * nx + x);
        };
        for (int i = 0; i < n; i++) forCells(i, [&](size_t c) { count[c + 1]++; });
        for (size_t c = 1; c < count.size(); c++) count[c] += count[c - 1];
        start = count; items.assign(count.back(), 0); std::vector<uint32_t> fill(count.begin(), count.end() - 1);
        for (int i = 0; i < n; i++) forCells(i, [&](size_t c) { items[fill[c]++] = uint32_t(i); });
    }

    // Closest hit along o + d*t (d unit), t in (0, maxT). Returns INF if none; sets the triangle normal facing the ray.
    float cast(V3 o, V3 d, float maxT, V3 *normal) {
        casts++; if (items.empty()) return INF;
        if (++ray == 0) { std::fill(stamp.begin(), stamp.end(), 0); ray = 1; }
        float lo[3] = {ox, oy, oz}, hi[3] = {ox + nx * cell, oy + ny * cell, oz + nz * cell}, od[3] = {o.x, o.y, o.z}, dd[3] = {d.x, d.y, d.z};
        float t0 = 0, t1 = maxT;
        for (int k = 0; k < 3; k++) {          // clip the ray to the grid box
            if (std::fabs(dd[k]) < 1e-12f) { if (od[k] < lo[k] || od[k] > hi[k]) return INF; continue; }
            float a = (lo[k] - od[k]) / dd[k], b = (hi[k] - od[k]) / dd[k]; if (a > b) std::swap(a, b);
            t0 = std::max(t0, a); t1 = std::min(t1, b); if (t0 > t1) return INF;
        }
        int c[3], step[3]; float next[3], delta[3]; int n3[3] = {nx, ny, nz};
        for (int k = 0; k < 3; k++) {
            float p = od[k] + dd[k] * t0; c[k] = std::min(n3[k] - 1, std::max(0, int((p - lo[k]) / cell)));
            if (dd[k] > 1e-12f) { step[k] = 1; next[k] = t0 + ((lo[k] + (c[k] + 1) * cell) - p) / dd[k]; delta[k] = cell / dd[k]; }
            else if (dd[k] < -1e-12f) { step[k] = -1; next[k] = t0 + ((lo[k] + c[k] * cell) - p) / dd[k]; delta[k] = -cell / dd[k]; }
            else { step[k] = 0; next[k] = INF; delta[k] = INF; }
        }
        float best = INF; int bestTri = -1;
        for (;;) {
            size_t cellIndex = (size_t(c[2]) * ny + c[1]) * nx + c[0];
            for (uint32_t j = start[cellIndex]; j < start[cellIndex + 1]; j++) {
                uint32_t i = items[j]; if (stamp[i] == ray) continue; stamp[i] = ray;
                const float *a = &tri[size_t(i) * 9]; V3 p0(a[0], a[1], a[2]), e1 = V3(a[3], a[4], a[5]) - p0, e2 = V3(a[6], a[7], a[8]) - p0;
                V3 pv = cross(d, e2); float det = dot(e1, pv); if (std::fabs(det) < 1e-9f) continue;
                float inv = 1 / det; V3 tv = o - p0; float u = dot(tv, pv) * inv; if (u < 0 || u > 1) continue;
                V3 qv = cross(tv, e1); float v = dot(d, qv) * inv; if (v < 0 || u + v > 1) continue;
                float t = dot(e2, qv) * inv; if (t > 1e-3f && t < best && t < maxT) { best = t; bestTri = int(i); }
            }
            int k = next[0] < next[1] ? (next[0] < next[2] ? 0 : 2) : (next[1] < next[2] ? 1 : 2);
            if (best <= next[k] || next[k] > t1) break;
            c[k] += step[k]; if (c[k] < 0 || c[k] >= n3[k]) break; next[k] += delta[k];
        }
        if (bestTri >= 0 && normal) {
            const float *a = &tri[size_t(bestTri) * 9]; V3 p0(a[0], a[1], a[2]);
            V3 nn = norm(cross(V3(a[3], a[4], a[5]) - p0, V3(a[6], a[7], a[8]) - p0)); if (dot(nn, d) > 0) nn = nn * -1; *normal = nn;
        }
        return best;
    }
};

// ---- the floor people walk on: one level of the occupancy grid, flood-filled from the spawn point --------------------
struct Floor {
    int nx = 0, ny = 0; float ox = 0, oy = 0, voxel = 16, z = 0;
    std::vector<uint8_t> walk; std::vector<float> clear; std::vector<int32_t> cells;      // clearance to a wall, inches
    bool ok(float x, float y, float need) const {
        int i = int(std::floor((x - ox) / voxel)), j = int(std::floor((y - oy) / voxel));
        if (i < 0 || j < 0 || i >= nx || j >= ny) return false; size_t c = size_t(j) * nx + i; return walk[c] && clear[c] >= need;
    }
    V3 centre(int32_t c) const { return V3(ox + (c % nx + 0.5f) * voxel, oy + (c / nx + 0.5f) * voxel, z); }
};

struct Human { V3 p, v, target, threat; float yaw = 0, health = 100, timer = 0, clipTime = 0, think = 0, fireCD = 0, deadTime = 0, roll = 0; int team = 0, state = 0, enemy = -1, burst = 0, clip = 0, variant = 0; };
struct Animal { V3 p, v, target; float yaw = 0, health = 60, timer = 0, clipTime = 0, deadTime = 0; int leader = -1, state = 0, clip = 0, variant = 0; };
struct Car { V3 a, b, p; float yaw = 0, speed = 0, timer = 0, health = 400; int gear = 1, variant = 0; };
struct Prop { V3 p, v; float yaw = 0, spin = 0, radius = 12, height = 34; int variant = 0; };
struct Tracer { V3 a, b; float age = 0; };
struct Impact { V3 p, n; float age = 0; int kind = 0; };
enum { WANDER = 0, FLEE = 1, FIGHT = 2, DEAD = 3, IDLE = 4 };

thread_local std::string lastError;

}  // namespace

struct PGWorld {
    PGConfig cfg{}; TriGrid grid; Floor floor; Rng rng{1};
    std::vector<Human> humans; std::vector<Animal> animals; std::vector<Car> cars; std::vector<Prop> props;
    std::vector<Tracer> tracers; std::vector<Impact> impacts; std::vector<V3> shotsNow, shotsBefore;
    PGPlayer player{}; bool havePlayer = false;
    int64_t ticks = 0, shots = 0, hits = 0, kills = 0, carHits = 0, collisions = 0;
    double lastMs = 0, sumMs = 0, maxMs = 0;

    // -- setup ----------------------------------------------------------------------------------------------------
    bool open(int x, int y, int z) const {
        if (x < 0 || y < 0 || z < 0 || x >= cfg.nx || y >= cfg.ny || z >= cfg.nz) return false;
        size_t b = size_t(x) + size_t(cfg.nx) * (size_t(y) + size_t(cfg.ny) * z); return (cfg.openBits[b >> 3] >> (b & 7)) & 1;
    }

    bool makeFloor() {
        V3 down; float t = grid.cast(V3(cfg.spawnX, cfg.spawnY, cfg.spawnZ), V3(0, 0, -1), 4000, &down);
        if (t >= INF) { lastError = "no floor below the spawn point"; return false; }
        floor.z = cfg.spawnZ - t; floor.voxel = cfg.voxel; floor.ox = cfg.originX; floor.oy = cfg.originY; floor.nx = cfg.nx; floor.ny = cfg.ny;
        int zi = int(std::floor((floor.z + 1 - cfg.originZ) / cfg.voxel));
        while (zi > 0 && open(0, 0, 0) && false) {}
        int si = int((cfg.spawnX - cfg.originX) / cfg.voxel), sj = int((cfg.spawnY - cfg.originY) / cfg.voxel);
        if (!open(si, sj, zi)) zi++;                       // the floor surface sits inside its own voxel: people stand in the one above
        auto walkable = [&](int x, int y) { return open(x, y, zi) && !open(x, y, zi - 1) && open(x, y, zi + 1) && open(x, y, zi + 2) && open(x, y, zi + 3) && open(x, y, zi + 4); };
        std::vector<uint8_t> can(size_t(floor.nx) * floor.ny, 0);
        for (int y = 0; y < floor.ny; y++) for (int x = 0; x < floor.nx; x++) can[size_t(y) * floor.nx + x] = walkable(x, y);
        floor.walk.assign(can.size(), 0);
        if (si < 0 || sj < 0 || si >= floor.nx || sj >= floor.ny || !can[size_t(sj) * floor.nx + si]) { lastError = "the spawn point is not on a walkable floor"; return false; }
        std::vector<int32_t> stack{sj * floor.nx + si}; floor.walk[stack[0]] = 1;
        while (!stack.empty()) {
            int32_t c = stack.back(); stack.pop_back(); int x = c % floor.nx, y = c / floor.nx;
            const int dx[4] = {1, -1, 0, 0}, dy[4] = {0, 0, 1, -1};
            for (int k = 0; k < 4; k++) {
                int a = x + dx[k], b = y + dy[k]; if (a < 0 || b < 0 || a >= floor.nx || b >= floor.ny) continue;
                int32_t n = b * floor.nx + a; if (can[n] && !floor.walk[n]) { floor.walk[n] = 1; stack.push_back(n); }
            }
        }
        // clearance: two-pass chamfer distance to the nearest unwalkable cell
        floor.clear.assign(can.size(), 0); const float big = 1e9f, s = floor.voxel, d2 = floor.voxel * 1.41421356f;
        for (size_t c = 0; c < can.size(); c++) floor.clear[c] = floor.walk[c] ? big : 0;
        auto at = [&](int x, int y) -> float { return (x < 0 || y < 0 || x >= floor.nx || y >= floor.ny) ? 0 : floor.clear[size_t(y) * floor.nx + x]; };
        for (int y = 0; y < floor.ny; y++) for (int x = 0; x < floor.nx; x++) {
            float &v = floor.clear[size_t(y) * floor.nx + x]; if (v == 0) continue;
            v = std::min({v, at(x - 1, y) + s, at(x, y - 1) + s, at(x - 1, y - 1) + d2, at(x + 1, y - 1) + d2});
        }
        for (int y = floor.ny - 1; y >= 0; y--) for (int x = floor.nx - 1; x >= 0; x--) {
            float &v = floor.clear[size_t(y) * floor.nx + x]; if (v == 0) continue;
            v = std::min({v, at(x + 1, y) + s, at(x, y + 1) + s, at(x + 1, y + 1) + d2, at(x - 1, y + 1) + d2});
        }
        for (size_t c = 0; c < can.size(); c++) if (floor.walk[c] && floor.clear[c] >= 16) floor.cells.push_back(int32_t(c));
        if (floor.cells.size() < 20) { lastError = "the walkable floor is too small"; return false; }
        return true;
    }

    V3 randomSpot(float clearance) {
        for (int tries = 0; tries < 64; tries++) {
            V3 c = floor.centre(floor.cells[rng.below(int(floor.cells.size()))]); c.x += rng.range(-6, 6); c.y += rng.range(-6, 6);
            if (floor.ok(c.x, c.y, clearance)) return c;
        }
        return floor.centre(floor.cells[0]);
    }

    V3 spotNear(V3 p, float radius, float clearance) {
        for (int tries = 0; tries < 24; tries++) {
            V3 c(p.x + rng.range(-radius, radius), p.y + rng.range(-radius, radius), floor.z);
            if (floor.ok(c.x, c.y, clearance)) return c;
        }
        return randomSpot(clearance);
    }

    // Straight lanes for cars: the longest runs of cells with room for a car, along x and along y.
    void makeLanes(int want) {
        struct Run { float len; V3 a, b; };
        std::vector<Run> runs; const float need = 46;
        for (int y = 0; y < floor.ny; y++) {
            int x = 0;
            while (x < floor.nx) {
                while (x < floor.nx && !floor.ok(floor.ox + (x + .5f) * floor.voxel, floor.oy + (y + .5f) * floor.voxel, need)) x++;
                int x0 = x; while (x < floor.nx && floor.ok(floor.ox + (x + .5f) * floor.voxel, floor.oy + (y + .5f) * floor.voxel, need)) x++;
                float l = (x - x0) * floor.voxel; if (l > 480) runs.push_back({l, V3(floor.ox + (x0 + .5f) * floor.voxel + 90, floor.oy + (y + .5f) * floor.voxel, floor.z), V3(floor.ox + (x - .5f) * floor.voxel - 90, floor.oy + (y + .5f) * floor.voxel, floor.z)});
            }
        }
        for (int x = 0; x < floor.nx; x++) {
            int y = 0;
            while (y < floor.ny) {
                while (y < floor.ny && !floor.ok(floor.ox + (x + .5f) * floor.voxel, floor.oy + (y + .5f) * floor.voxel, need)) y++;
                int y0 = y; while (y < floor.ny && floor.ok(floor.ox + (x + .5f) * floor.voxel, floor.oy + (y + .5f) * floor.voxel, need)) y++;
                float l = (y - y0) * floor.voxel; if (l > 480) runs.push_back({l, V3(floor.ox + (x + .5f) * floor.voxel, floor.oy + (y0 + .5f) * floor.voxel + 90, floor.z), V3(floor.ox + (x + .5f) * floor.voxel, floor.oy + (y - .5f) * floor.voxel - 90, floor.z)});
            }
        }
        std::stable_sort(runs.begin(), runs.end(), [](const Run &p, const Run &q) { return p.len > q.len; });
        for (const Run &r : runs) {
            if (int(cars.size()) >= want) break;
            bool clash = false;                         // keep lanes apart: no two cars share road
            for (const Car &c : cars) {
                V3 m = (r.a + r.b) * 0.5f, n = (c.a + c.b) * 0.5f; bool sameAxis = (std::fabs(r.a.y - r.b.y) < 1) == (std::fabs(c.a.y - c.b.y) < 1);
                float across = sameAxis ? (std::fabs(r.a.y - r.b.y) < 1 ? std::fabs(m.y - n.y) : std::fabs(m.x - n.x)) : 0;
                if (sameAxis ? across < 120 : segmentsCross(r.a, r.b, c.a, c.b)) { clash = true; break; }
            }
            if (clash) continue;
            Car c; c.a = r.a; c.b = r.b; c.p = r.a; c.yaw = yawOf(r.b - r.a); c.variant = int(cars.size()) % 2; c.timer = rng.range(0, 2); cars.push_back(c);
        }
    }

    static bool segmentsCross(V3 a, V3 b, V3 c, V3 d) {
        auto side = [](V3 p, V3 q, V3 r) { return (q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x); };
        float pad = 60; (void)pad;
        return side(a, b, c) * side(a, b, d) < 0 && side(c, d, a) * side(c, d, b) < 0;
    }

    bool create(const PGConfig *c) {
        cfg = *c; rng = Rng(c->seed ? c->seed : 1);
        if (!c->openBits || c->nx <= 0 || c->ny <= 0 || c->nz <= 0 || !c->triangles || c->triangleCount <= 0) { lastError = "missing occupancy or triangles"; return false; }
        grid.build(c->triangles, c->triangleCount); cfg.triangles = nullptr;
        if (!makeFloor()) return false;
        int soldiers = std::max(0, c->soldiersPerTeam) * 2;
        for (int i = 0; i < std::max(0, c->civilians) + soldiers; i++) {
            Human h; h.p = randomSpot(16); h.target = h.p; h.yaw = rng.range(-180, 180); h.team = i < soldiers ? 1 + (i & 1) : 0;
            h.variant = h.team ? h.team - 1 : 2 + rng.below(3); h.think = rng.range(0, 0.3f); h.timer = rng.range(0, 3); h.clipTime = rng.range(0, 1); h.state = IDLE;
            humans.push_back(h);
        }
        for (int i = 0; i < std::max(0, c->animals); i++) {
            Animal a; a.leader = (i % 5 == 0) ? -1 : i - i % 5; a.p = a.leader < 0 ? randomSpot(14) : spotNear(animals[a.leader].p, 60, 14);
            a.target = a.p; a.yaw = rng.range(-180, 180); a.variant = 0; a.clipTime = rng.range(0, 1); animals.push_back(a);
        }
        makeLanes(std::max(0, c->cars));
        for (int i = 0; i < std::max(0, c->props); i++) {
            Prop p; p.variant = i % 3; p.radius = p.variant == 2 ? 8 : 12; p.height = p.variant == 2 ? 28 : 34; p.p = randomSpot(p.radius + 4); p.yaw = rng.range(-180, 180); props.push_back(p);
        }
        return true;
    }

    // -- shooting ---------------------------------------------------------------------------------------------------
    static float raySphere(V3 o, V3 d, V3 c, float r) {
        V3 m = o - c; float b = dot(m, d), q = dot(m, m) - r * r; if (q > 0 && b > 0) return INF;
        float disc = b * b - q; if (disc < 0) return INF; float t = -b - std::sqrt(disc); return t > 0 ? t : INF;
    }
    static float rayCapsule(V3 o, V3 d, V3 base, float r, float h) {    // vertical capsule from base+r to base+h-r
        float best = INF;
        float a = d.x * d.x + d.y * d.y, bx = o.x - base.x, by = o.y - base.y, b = bx * d.x + by * d.y, cc = bx * bx + by * by - r * r;
        if (a > 1e-9f) { float disc = b * b - a * cc; if (disc >= 0) { float t = (-b - std::sqrt(disc)) / a; float z = o.z + d.z * t; if (t > 0 && z >= base.z + r && z <= base.z + h - r) best = t; } }
        best = std::min(best, raySphere(o, d, base + V3(0, 0, r), r)); best = std::min(best, raySphere(o, d, base + V3(0, 0, h - r), r));
        return best;
    }

    void fire(V3 from, V3 dir, int shooter, float damage) {
        shots++; shotsNow.push_back(from); dir = norm(dir);
        V3 n(0, 0, 1); float best = grid.cast(from, dir, 3000, &n); int kind = 0, index = -1;
        for (size_t i = 0; i < humans.size(); i++) {
            if (int(i) == shooter || humans[i].state == DEAD) continue;
            float t = rayCapsule(from, dir, humans[i].p, 14, 70); if (t < best) { best = t; kind = 1; index = int(i); }
        }
        for (size_t i = 0; i < animals.size(); i++) {
            if (animals[i].state == DEAD) continue;
            float t = raySphere(from, dir, animals[i].p + V3(0, 0, 14), 14); if (t < best) { best = t; kind = 2; index = int(i); }
        }
        for (size_t i = 0; i < cars.size(); i++) {
            V3 f(std::cos(cars[i].yaw * PI / 180), std::sin(cars[i].yaw * PI / 180), 0);
            for (int k = -1; k <= 1; k++) { float t = raySphere(from, dir, cars[i].p + f * (k * 55.0f) + V3(0, 0, 30), 38); if (t < best) { best = t; kind = 3; index = int(i); } }
        }
        for (size_t i = 0; i < props.size(); i++) {
            float t = raySphere(from, dir, props[i].p + V3(0, 0, props[i].height * 0.5f), props[i].radius + 2); if (t < best) { best = t; kind = 4; index = int(i); }
        }
        float shown = best < INF ? best : 3000; V3 end = from + dir * shown;
        tracers.push_back({from + dir * 30, end, 0});
        if (best >= INF) return;
        if (kind == 0) { impacts.push_back({end, n, 0, 0}); return; }
        hits++; impacts.push_back({end, dir * -1, 0, kind});
        if (kind == 1) { Human &h = humans[index]; h.health -= damage; h.threat = from; if (h.health <= 0) { kill(h, dir); } else if (h.team == 0) { h.state = FLEE; h.timer = rng.range(4, 7); } }
        else if (kind == 2) { Animal &a = animals[index]; a.health -= damage * 1.5f; if (a.health <= 0) { a.state = DEAD; a.deadTime = 0; a.v = V3(0, 0, 0); kills++; } }
        else if (kind == 3) { cars[index].health -= damage * 0.2f; }
        else { Prop &p = props[index]; p.v = p.v + dir * 140 + V3(0, 0, 60); p.spin += rng.range(-400, 400); }
    }

    void kill(Human &h, V3 dir) {
        if (h.state == DEAD) return;
        h.state = DEAD; h.deadTime = 0; h.v = V3(0, 0, 0); h.roll = yawOf(dir); kills++;
    }

    bool lineOfSight(V3 a, V3 b) {
        V3 d = b - a; float l = len(d); if (l < 1) return true;
        return grid.cast(a, d * (1 / l), l - 2, nullptr) >= INF;
    }

    // -- people ---------------------------------------------------------------------------------------------------
    void stepHuman(int i) {
        Human &h = humans[i];
        if (h.state == DEAD) {
            h.deadTime += DT;
            if (h.deadTime > 8) {                          // a new person comes in elsewhere, so the crowd keeps its size
                V3 far = randomSpot(16);
                if (havePlayer) for (int k = 0; k < 8; k++) { if (len2d(far - V3(player.eyeX, player.eyeY, 0)) > 500) break; far = randomSpot(16); }
                h = Human{}; h.p = far; h.target = far; h.team = humans[i].team; h.variant = humans[i].variant; h.state = IDLE; h.timer = rng.range(1, 3);
            }
            return;
        }
        // hear gunshots: civilians run, soldiers turn to fight
        if (h.team == 0 && h.state != FLEE)
            for (const V3 &s : shotsBefore) if (len2d(s - h.p) < 700) { h.state = FLEE; h.threat = s; h.timer = rng.range(4, 7); break; }
        float speed = 0; V3 want(0, 0, 0);
        if (h.team != 0) {
            h.think -= DT;
            if (h.think <= 0) {                            // look for the nearest enemy in sight, a few times a second
                h.think = 0.3f; int best = -1; float bd = 1500;
                for (size_t j = 0; j < humans.size(); j++) {
                    const Human &e = humans[j]; if (e.team == 0 || e.team == h.team || e.state == DEAD) continue;
                    float d = len2d(e.p - h.p); if (d < bd && lineOfSight(h.p + V3(0, 0, 60), e.p + V3(0, 0, 50))) { bd = d; best = int(j); }
                }
                h.enemy = best; if (best >= 0 && h.state != FIGHT) { h.state = FIGHT; h.target = spotNear(h.p, 120, 16); } else if (best < 0 && h.state == FIGHT) h.state = WANDER;
            }
        }
        if (h.state == FIGHT && h.enemy >= 0) {
            Human &e = humans[h.enemy];
            if (e.state == DEAD) { h.enemy = -1; h.think = 0; h.state = WANDER; }
            else {
                V3 to = e.p - h.p; h.yaw = yawOf(to);
                if (len2d(h.target - h.p) < 16) h.target = spotNear(h.p, 120, 16);
                want = norm(V3(h.target.x - h.p.x, h.target.y - h.p.y, 0)); speed = 35;
                h.fireCD -= DT;
                if (h.fireCD <= 0) {
                    if (h.burst <= 0) h.burst = 3 + rng.below(4);
                    V3 aim = norm((e.p + V3(0, 0, 48)) - (h.p + V3(0, 0, 58)));
                    aim = norm(aim + V3(rng.range(-.035f, .035f), rng.range(-.035f, .035f), rng.range(-.02f, .02f)));
                    fire(h.p + V3(0, 0, 58), aim, i, 34);
                    h.burst--; h.fireCD = h.burst > 0 ? 0.12f : rng.range(0.6f, 1.4f);
                }
            }
        } else if (h.state == FLEE) {
            h.timer -= DT; V3 away = V3(h.p.x - h.threat.x, h.p.y - h.threat.y, 0);
            if (len2d(away) < 1) away = V3(rng.range(-1, 1), rng.range(-1, 1), 0);
            if (len2d(h.target - h.p) < 24 || !floor.ok(h.target.x, h.target.y, 16)) h.target = spotNear(h.p + norm(away) * 300, 160, 16);
            want = norm(V3(h.target.x - h.p.x, h.target.y - h.p.y, 0)); speed = 160;
            if (h.timer <= 0) { h.state = IDLE; h.timer = rng.range(1, 3); }
        } else if (h.state == IDLE) {
            h.timer -= DT; if (h.timer <= 0) { h.state = WANDER; h.target = spotNear(h.p, 500, 16); }
        } else {                                           // wander to a spot, rest, pick another
            if (len2d(h.target - h.p) < 20) { h.state = IDLE; h.timer = rng.range(0.5f, 4); }
            want = norm(V3(h.target.x - h.p.x, h.target.y - h.p.y, 0)); speed = 55;
        }
        V3 v = want * speed;
        // keep apart from other people and animals nearby
        for (size_t j = 0; j < humans.size(); j++) {
            if (int(j) == i || humans[j].state == DEAD) continue;
            V3 d = h.p - humans[j].p; float l = len2d(d); if (l < 30 && l > 1e-3f) { v = v + V3(d.x, d.y, 0) * ((30 - l) * 4 / l); collisions++; }
        }
        h.v = v; move(h.p, v, 16, [&] { h.target = spotNear(h.p, 300, 16); });
        float s = len2d(v);
        if (h.state != FIGHT && s > 1) h.yaw = h.yaw + wrapDeg(yawOf(v) - h.yaw) * std::min(1.0f, DT * 8);
        int clip = h.state == FIGHT ? (s > 5 ? PG_CLIP_WALK : PG_CLIP_AIM) : (s < 5 ? PG_CLIP_IDLE : (s < 100 ? PG_CLIP_WALK : PG_CLIP_RUN));
        if (clip != h.clip) { h.clip = clip; } h.clipTime += DT * (clip == PG_CLIP_RUN ? s / 160 : clip == PG_CLIP_WALK ? std::max(0.5f, s / 55) : 1);
    }

    template <class F> void move(V3 &p, V3 v, float clearance, F blocked) {
        V3 n = p + v * DT;
        if (floor.ok(n.x, n.y, clearance)) { p.x = n.x; p.y = n.y; }
        else if (floor.ok(n.x, p.y, clearance)) p.x = n.x;
        else if (floor.ok(p.x, n.y, clearance)) p.y = n.y;
        else blocked();
        p.z = floor.z;
    }

    // -- animals: small packs that follow a leader and bolt from people and gunfire --------------------------------------
    void stepAnimal(int i) {
        Animal &a = animals[i];
        if (a.state == DEAD) { a.deadTime += DT; if (a.deadTime > 10) { a = Animal{}; a.leader = animals[i].leader; a.p = randomSpot(14); a.target = a.p; } return; }
        V3 threat; bool scared = false;
        for (const V3 &s : shotsBefore) if (len2d(s - a.p) < 900) { threat = s; scared = true; break; }
        if (!scared) for (const Human &h : humans) if (h.state != DEAD && len2d(h.p - a.p) < 110) { threat = h.p; scared = true; break; }
        if (!scared && havePlayer && len2d(V3(player.eyeX, player.eyeY, 0) - a.p) < 140) { threat = V3(player.eyeX, player.eyeY, 0); scared = true; }
        float speed;
        if (scared) { a.state = FLEE; a.timer = 2.5f; if (len2d(a.target - a.p) < 24 || len2d(a.target - threat) < len2d(a.p - threat)) a.target = spotNear(a.p + norm(V3(a.p.x - threat.x, a.p.y - threat.y, 0)) * 260, 120, 14); }
        if (a.state == FLEE) { a.timer -= DT; speed = 230; if (a.timer <= 0) a.state = WANDER; }
        else {
            speed = 45;
            if (a.leader >= 0 && animals[a.leader].state != DEAD) { const Animal &l = animals[a.leader]; if (len2d(a.target - l.p) > 90) a.target = spotNear(l.p, 60, 14); if (len2d(l.p - a.p) > 150) speed = 120; }
            else if (len2d(a.target - a.p) < 20) { a.timer -= DT; speed = 0; if (a.timer <= 0) { a.target = spotNear(a.p, 400, 14); a.timer = 0; } if (a.timer <= 0 && a.timer > -DT) a.timer = 0; if (a.timer == 0 && len2d(a.target - a.p) < 20) a.timer = 0; }
            if (len2d(a.target - a.p) < 20 && a.timer <= 0) { a.timer = 2.0f + float(i % 4); }
        }
        V3 want = norm(V3(a.target.x - a.p.x, a.target.y - a.p.y, 0)); if (len2d(a.target - a.p) < 12) want = V3(0, 0, 0);
        a.v = want * speed; move(a.p, a.v, 14, [&] { a.target = spotNear(a.p, 300, 14); });
        float s = len2d(a.v); if (s > 1) a.yaw = a.yaw + wrapDeg(yawOf(a.v) - a.yaw) * std::min(1.0f, DT * 10);
        a.clip = s < 5 ? PG_CLIP_IDLE : (s < 100 ? PG_CLIP_WALK : PG_CLIP_RUN); a.clipTime += DT;
    }

    // -- cars: drive a lane forward, stop, reverse back; brake for anything ahead; run over what does not move ------------
    void stepCar(Car &c) {
        V3 axis = norm(c.b - c.a); float along = dot(c.p - c.a, axis), total = len(c.b - c.a);
        float target = c.gear > 0 ? 200 : -90;
        float remaining = c.gear > 0 ? total - along : along;
        if (remaining < (c.speed * c.speed) / (2 * 160) + 4) target = 0;
        if (c.timer > 0) { c.timer -= DT; target = 0; if (c.timer <= 0) c.gear = -c.gear; }
        else if (std::fabs(c.speed) < 1 && remaining < 10) c.timer = 1.5f;
        V3 heading = axis * float(c.gear > 0 ? 1 : -1);
        auto ahead = [&](V3 p, float r) { V3 d = p - c.p; float f = dot(d, heading), side = std::fabs(dot(d, V3(-heading.y, heading.x, 0))); return f > 60 && f < 260 && side < 50 + r; };
        for (const Human &h : humans) if (h.state != DEAD && ahead(h.p, 14)) { target = 0; break; }
        for (const Animal &a : animals) if (a.state != DEAD && ahead(a.p, 12)) { target = 0; break; }
        float accel = target > c.speed ? 120.f : -240.f; if (std::fabs(target - c.speed) < std::fabs(accel * DT)) c.speed = target; else c.speed += (target > c.speed ? 1 : -1) * std::fabs(accel) * DT;
        if (target == 0 && std::fabs(c.speed) < 3) c.speed = 0;
        c.p = c.p + axis * (c.speed * DT); along = std::min(std::max(dot(c.p - c.a, axis), 0.0f), total); c.p = c.a + axis * along; c.p.z = floor.z;
        // what the car body touches (a box 170 x 72)
        V3 f = axis, s(-axis.y, axis.x, 0);
        auto inside = [&](V3 p, float r) { V3 d = p - c.p; return std::fabs(dot(d, f)) < 85 + r && std::fabs(dot(d, s)) < 36 + r; };
        for (Human &h : humans) if (h.state != DEAD && inside(h.p, 14)) {
            if (std::fabs(c.speed) > 40) { kill(h, f * float(c.speed > 0 ? 1 : -1)); carHits++; c.speed *= 0.6f; }
            else { V3 d = h.p - c.p; float side = dot(d, s); h.p = h.p + s * ((side >= 0 ? 1 : -1) * 2.0f); collisions++; }
        }
        for (Animal &a : animals) if (a.state != DEAD && inside(a.p, 12)) { if (std::fabs(c.speed) > 40) { a.state = DEAD; a.deadTime = 0; kills++; carHits++; } }
        for (Prop &p : props) if (inside(p.p, p.radius)) {
            V3 d = p.p - c.p; float side = dot(d, s); p.v = f * (c.speed * 1.3f) + s * ((side >= 0 ? 1 : -1) * 60.0f) + V3(0, 0, std::fabs(c.speed) * 0.4f); p.spin += c.speed; collisions++;
            p.p = p.p + s * ((side >= 0 ? 1 : -1) * 3.0f);
        }
    }

    // -- loose objects: barrels and cones ---------------------------------------------------------------------------------
    void stepProp(Prop &p) {
        p.v.z -= G * DT; V3 n = p.p + p.v * DT;
        if (!floor.ok(n.x, p.p.y, p.radius)) { p.v.x = -p.v.x * 0.4f; n.x = p.p.x; collisions++; }
        if (!floor.ok(p.p.x, n.y, p.radius)) { p.v.y = -p.v.y * 0.4f; n.y = p.p.y; collisions++; }
        p.p = n;
        if (p.p.z <= floor.z) { p.p.z = floor.z; if (p.v.z < -30) p.v.z = -p.v.z * 0.3f; else p.v.z = 0; float k = std::max(0.0f, 1 - 4 * DT); p.v.x *= k; p.v.y *= k; p.spin *= k; }
        p.yaw = wrapDeg(p.yaw + p.spin * DT);
        for (const Human &h : humans) if (h.state != DEAD) { V3 d = p.p - h.p; float l = len2d(d); if (l < p.radius + 14 && l > 1e-3f) { p.v = p.v + V3(d.x, d.y, 0) * (40 / l); } }
    }

    void step(const PGPlayer *pl) {
        auto t0 = std::chrono::steady_clock::now();
        if (pl) { player = *pl; havePlayer = true; }
        shotsBefore.swap(shotsNow); shotsNow.clear();
        if (havePlayer && player.firing) {
            float y = player.yawDeg * PI / 180, p = -player.pitchDeg * PI / 180;
            fire(V3(player.eyeX, player.eyeY, player.eyeZ - 4), V3(std::cos(y) * std::cos(p), std::sin(y) * std::cos(p), std::sin(p)), -1, 50);
        }
        for (int i = 0; i < int(humans.size()); i++) stepHuman(i);
        for (int i = 0; i < int(animals.size()); i++) stepAnimal(i);
        for (Car &c : cars) stepCar(c);
        for (Prop &p : props) stepProp(p);
        for (auto &t : tracers) t.age += DT;
        for (auto &m : impacts) m.age += DT;
        tracers.erase(std::remove_if(tracers.begin(), tracers.end(), [](const Tracer &t) { return t.age > 0.08f; }), tracers.end());
        impacts.erase(std::remove_if(impacts.begin(), impacts.end(), [](const Impact &m) { return m.age > 0.6f; }), impacts.end());
        ticks++;
        double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
        lastMs = ms; sumMs += ms; maxMs = std::max(maxMs, ms);
    }

    uint64_t hash() const {
        uint64_t h = 1469598103934665603ull;
        auto mix = [&](float v) { int32_t q = int32_t(std::lround(v * 16)); for (int k = 0; k < 4; k++) { h ^= uint8_t(q >> (8 * k)); h *= 1099511628211ull; } };
        for (const Human &x : humans) { mix(x.p.x); mix(x.p.y); mix(x.health); mix(float(x.state)); }
        for (const Animal &x : animals) { mix(x.p.x); mix(x.p.y); mix(float(x.state)); }
        for (const Car &x : cars) { mix(x.p.x); mix(x.p.y); mix(x.speed); }
        for (const Prop &x : props) { mix(x.p.x); mix(x.p.y); mix(x.p.z); }
        mix(float(shots)); mix(float(hits)); mix(float(kills));
        return h;
    }
};

extern "C" {

PGWorld *pg_create(const PGConfig *config) {
    lastError.clear(); if (!config) { lastError = "no configuration"; return nullptr; }
    PGWorld *w = new PGWorld();
    if (!w->create(config)) { delete w; return nullptr; }
    return w;
}

void pg_step(PGWorld *w, const PGPlayer *player) { if (w) w->step(player); }

int32_t pg_draws(PGWorld *w, PGDraw *out, int32_t capacity) {
    if (!w || !out) return 0; int32_t n = 0;
    auto put = [&](const PGDraw &d) { if (n < capacity) out[n++] = d; };
    for (const Human &h : w->humans) {
        PGDraw d{}; d.kind = PG_HUMAN; d.variant = h.variant; d.team = h.team; d.x = h.p.x; d.y = h.p.y; d.z = h.p.z; d.yaw = h.yaw;
        if (h.state == DEAD) { d.clip = PG_CLIP_DEATH; d.time = h.deadTime; d.roll = h.roll; } else { d.clip = h.clip; d.time = h.clipTime; }
        put(d);
    }
    for (const Animal &a : w->animals) { PGDraw d{}; d.kind = PG_ANIMAL; d.variant = a.variant; d.x = a.p.x; d.y = a.p.y; d.z = a.p.z; d.yaw = a.yaw; d.clip = a.state == DEAD ? PG_CLIP_DEATH : a.clip; d.time = a.state == DEAD ? a.deadTime : a.clipTime; put(d); }
    for (const Car &c : w->cars) { PGDraw d{}; d.kind = PG_CAR; d.variant = c.variant; d.x = c.p.x; d.y = c.p.y; d.z = c.p.z; d.yaw = c.yaw; d.extra = c.speed; put(d); }
    for (const Prop &p : w->props) { PGDraw d{}; d.kind = PG_PROP; d.variant = p.variant; d.x = p.p.x; d.y = p.p.y; d.z = p.p.z; d.yaw = p.yaw; put(d); }
    for (const Tracer &t : w->tracers) { PGDraw d{}; d.kind = PG_TRACER; d.x = t.a.x; d.y = t.a.y; d.z = t.a.z; d.ex = t.b.x; d.ey = t.b.y; d.ez = t.b.z; d.extra = t.age; put(d); }
    for (const Impact &m : w->impacts) { PGDraw d{}; d.kind = PG_IMPACT; d.variant = m.kind; d.x = m.p.x; d.y = m.p.y; d.z = m.p.z; d.ex = m.n.x; d.ey = m.n.y; d.ez = m.n.z; d.extra = m.age; put(d); }
    return n;
}

void pg_stats(PGWorld *w, PGStats *o) {
    if (!w || !o) return; *o = PGStats{};
    o->ticks = w->ticks; o->humans = int32_t(w->humans.size()); o->animals = int32_t(w->animals.size()); o->cars = int32_t(w->cars.size()); o->props = int32_t(w->props.size());
    for (const auto &h : w->humans) if (h.state != DEAD) o->alive++;
    o->shots = w->shots; o->hits = w->hits; o->kills = w->kills; o->carHits = w->carHits; o->collisions = w->collisions; o->raycasts = w->grid.casts;
    o->lastStepMs = w->lastMs; o->meanStepMs = w->ticks ? w->sumMs / double(w->ticks) : 0; o->maxStepMs = w->maxMs; o->hash = w->hash();
}

const char *pg_error(void) { return lastError.c_str(); }

void pg_destroy(PGWorld *w) { delete w; }

}

// Open-world rules (the Witcher-profile test). This file is appended to pg_sim.cpp (it shares V3, Rng, TriGrid, DT, INF, PI, G
// and lastError from there): cat pg_sim.cpp ow_sim.cpp > one translation unit. Deterministic like the Proving Ground rules.
#include <limits>
#include <utility>
#include <stdexcept>
namespace {
uint64_t checkpointIdentity(const OWConfig &c);
enum { T_VILLAGER = 0, T_GUARD = 1, T_BANDIT = 2, T_MONSTER = 3 };
enum { A_WOLF = 0, A_DEER = 1, A_DOG = 2 };
enum { Z_FIELD = 0, Z_FOREST = 1, Z_VILLAGE = 2, Z_SWAMP = 3, Z_ROAD = 4, Z_CAMP = 5 };
enum { S_WANDER = 0, S_FLEE = 1, S_FIGHT = 2, S_DEAD = 3, S_IDLE = 4, S_TRAVEL = 6 };
const float MI = 39.37f;                       // inches per metre

struct Ground {
    int nx = 0, ny = 0; float ox = 0, oy = 0, cell = MI;
    std::vector<uint8_t> walk; std::vector<float> clear;
    std::vector<float> h; int hnx = 0, hny = 0; float hox = 0, hoy = 0, hstep = 1;
    std::vector<uint8_t> zone; int zx = 0, zy = 0; float zcell = 8 * MI;
    float height(float x, float y) const {
        float fx = std::min(std::max((x - hox) / hstep, 0.0f), float(hnx) - 1.001f), fy = std::min(std::max((y - hoy) / hstep, 0.0f), float(hny) - 1.001f);
        int i = int(fx), j = int(fy); float a = fx - i, b = fy - j; const float *r0 = &h[size_t(j) * hnx], *r1 = r0 + hnx;
        return (r0[i] * (1 - a) + r0[i + 1] * a) * (1 - b) + (r1[i] * (1 - a) + r1[i + 1] * a) * b;
    }
    bool ok(float x, float y, float need) const {
        int i = int(std::floor((x - ox) / cell)), j = int(std::floor((y - oy) / cell));
        if (i < 0 || j < 0 || i >= nx || j >= ny) return false; size_t c = size_t(j) * nx + i; return walk[c] && clear[c] >= need;
    }
    int zoneAt(float x, float y) const {
        int i = int(std::floor((x - ox) / zcell)), j = int(std::floor((y - oy) / zcell));
        if (i < 0 || j < 0 || i >= zx || j >= zy) return Z_FIELD; return zone[size_t(j) * zx + i];
    }
};

struct OHuman { V3 p, v, target, home, knock; float yaw = 0, health = 100, timer = 0, clipTime = 0, think = 0, strikeCD = 0, strike = -1, deadTime = 0, roll = 0, burn = 0, stagger = 0, boltCD = 0;
                int team = 0, state = S_IDLE, enemy = -1, enemyKind = 0, clip = 0, variant = 0, roadIdx = 0, roadDir = 1; bool active = false, fixed = false, crossbow = false, camp = false, screamed = false; };
struct OAnimal { V3 p, v, target, knock; float yaw = 0, health = 60, timer = 0, clipTime = 0, deadTime = 0, biteCD = 0, burn = 0, stagger = 0, think = 0;
                 int leader = -1, state = S_WANDER, clip = 0, variant = 0, prey = -1; bool active = false, preyPlayer = false; };
struct OCart { float s = 0, speed = 0, target = 150; int dir = 1, variant = 0; V3 p; float yaw = 0; bool active = false; };
struct OProp { V3 p, v; float yaw = 0, spin = 0, radius = 12, height = 34, burn = 0; int variant = 0; };
struct OFlash { V3 p; float yaw = 0, age = 0; int kind = 0; };
struct OBolt { V3 a, b; float age = 0; };
struct OMark { V3 p, n; float age = 0; int kind = 0; };
struct OEv { int64_t seq; OWEvent e; };
struct OBoss { V3 p; float yaw = 0, health = 4000, cd = 3, attackAge = -1, deadTime = 0, clipTime = 0; int attack = 0, attacks = 0; bool active = false, dead = false; };
}  // namespace

// All mutable game state belongs here. Static geometry, derived acceleration
// structures and wall-clock profiling deliberately stay outside checkpoints.
struct OWState {
    Rng rng{1};
    std::vector<OHuman> humans; std::vector<OAnimal> animals; std::vector<OCart> carts; std::vector<OProp> props;
    std::vector<OFlash> flashes; std::vector<OBolt> bolts; std::vector<OMark> marks; std::vector<OEv> events; int64_t seq = 0;
    std::vector<V3> danger, dangerNow;
    OWPlayer player{}; V3 pp, pv, prevP; bool havePlayer = false; float fwdYaw = 0; OBoss boss;
    float pBoltCD = 1, pAardCD = 2, pIgniCD = 3, pSwordCD = 0.5f;
    int64_t ticks = 0, spawns = 0, swings = 0, meleeHits = 0, clashes = 0, nBolts = 0, nIgni = 0, nAard = 0, kills = 0, playerHits = 0, collisions = 0;
};

struct OWWorld : OWState {
    OWConfig cfg{}; TriGrid grid; Ground g;
    std::vector<float> rx, ry, rz, rs; float roadTotal = 0;
    uint64_t checkpointWorld = 0;
    double lastMs = 0, sumMs = 0, maxMs = 0;
    int64_t profiledSteps = 0;
    bool flying() const { return player.onFoot == 2; }

    void emit(int type, V3 p) { OEv e; e.seq = ++seq; e.e.type = type; e.e.x = p.x; e.e.y = p.y; e.e.z = p.z; events.push_back(e); if (events.size() > 512) events.erase(events.begin(), events.begin() + 256); }
    bool night() const { return player.dayHours < 6.0f || player.dayHours > 20.5f; }

    // -- ground, zones, road ------------------------------------------------------------------------------------------------
    bool makeGround() {
        const OWConfig &c = cfg; g.hnx = c.hnx; g.hny = c.hny; g.hox = c.hox; g.hoy = c.hoy; g.hstep = c.hstep; g.h.assign(c.height, c.height + size_t(c.hnx) * c.hny);
        float w = (c.hnx - 1) * c.hstep, hgt = (c.hny - 1) * c.hstep; g.ox = c.hox; g.oy = c.hoy; g.nx = int(w / g.cell); g.ny = int(hgt / g.cell);
        g.walk.assign(size_t(g.nx) * g.ny, 1);
        for (int j = 0; j < g.ny; j++) for (int i = 0; i < g.nx; i++) {
            float x = g.ox + (i + .5f) * g.cell, y = g.oy + (j + .5f) * g.cell, z = g.height(x, y);
            float sx = (g.height(x + 40, y) - g.height(x - 40, y)) / 80, sy = (g.height(x, y + 40) - g.height(x, y - 40)) / 80;
            if ((z < c.waterLevel - 6 && std::hypot(x - c.swampX, y - c.swampY) < c.swampR) || sx * sx + sy * sy > 0.64f) g.walk[size_t(j) * g.nx + i] = 0;
        }
        auto stampCircle = [&](float x, float y, float r) {
            int i0 = int((x - r - g.ox) / g.cell), i1 = int((x + r - g.ox) / g.cell), j0 = int((y - r - g.oy) / g.cell), j1 = int((y + r - g.oy) / g.cell);
            for (int j = std::max(0, j0); j <= std::min(g.ny - 1, j1); j++) for (int i = std::max(0, i0); i <= std::min(g.nx - 1, i1); i++) {
                float dx = g.ox + (i + .5f) * g.cell - x, dy = g.oy + (j + .5f) * g.cell - y; if (dx * dx + dy * dy <= (r + 14) * (r + 14)) g.walk[size_t(j) * g.nx + i] = 0;
            }
        };
        for (int k = 0; k < c.obstacleCount; k++) stampCircle(c.obstacles[k * 3], c.obstacles[k * 3 + 1], c.obstacles[k * 3 + 2]);
        for (int k = 0; k < c.boxCount; k++) {
            const float *b = &c.boxes[k * 6]; float r = std::sqrt(b[4] * b[4] + b[5] * b[5]) + 20;
            int i0 = int((b[0] - r - g.ox) / g.cell), i1 = int((b[0] + r - g.ox) / g.cell), j0 = int((b[1] - r - g.oy) / g.cell), j1 = int((b[1] + r - g.oy) / g.cell);
            for (int j = std::max(0, j0); j <= std::min(g.ny - 1, j1); j++) for (int i = std::max(0, i0); i <= std::min(g.nx - 1, i1); i++) {
                float dx = g.ox + (i + .5f) * g.cell - b[0], dy = g.oy + (j + .5f) * g.cell - b[1];
                if (std::fabs(dx * b[2] + dy * b[3]) < b[4] + 12 && std::fabs(-dx * b[3] + dy * b[2]) < b[5] + 12) g.walk[size_t(j) * g.nx + i] = 0;
            }
        }
        g.clear.assign(g.walk.size(), 0); const float big = 1e9f, s = g.cell, d2 = g.cell * 1.41421356f;
        for (size_t k = 0; k < g.walk.size(); k++) g.clear[k] = g.walk[k] ? big : 0;
        auto at = [&](int x, int y) -> float { return (x < 0 || y < 0 || x >= g.nx || y >= g.ny) ? 0 : g.clear[size_t(y) * g.nx + x]; };
        for (int y = 0; y < g.ny; y++) for (int x = 0; x < g.nx; x++) { float &v = g.clear[size_t(y) * g.nx + x]; if (v != 0) v = std::min({v, at(x - 1, y) + s, at(x, y - 1) + s, at(x - 1, y - 1) + d2, at(x + 1, y - 1) + d2}); }
        for (int y = g.ny - 1; y >= 0; y--) for (int x = g.nx - 1; x >= 0; x--) { float &v = g.clear[size_t(y) * g.nx + x]; if (v != 0) v = std::min({v, at(x + 1, y) + s, at(x, y + 1) + s, at(x + 1, y + 1) + d2, at(x - 1, y + 1) + d2}); }
        // zones, 8 m cells
        g.zx = int(w / g.zcell) + 1; g.zy = int(hgt / g.zcell) + 1; g.zone.assign(size_t(g.zx) * g.zy, Z_FIELD); std::vector<uint16_t> trees(g.zone.size(), 0);
        auto zc = [&](float x, float y) -> int { int i = int((x - g.ox) / g.zcell), j = int((y - g.oy) / g.zcell); return (i < 0 || j < 0 || i >= g.zx || j >= g.zy) ? -1 : j * g.zx + i; };
        for (int k = 0; k < c.obstacleCount; k++) if (c.obstacles[k * 3 + 2] < 30) { int z = zc(c.obstacles[k * 3], c.obstacles[k * 3 + 1]); if (z >= 0) trees[z]++; }
        for (int j = 0; j < g.zy; j++) for (int i = 0; i < g.zx; i++) {
            int n = 0; for (int b = -1; b <= 1; b++) for (int a = -1; a <= 1; a++) { int ii = i + a, jj = j + b; if (ii >= 0 && jj >= 0 && ii < g.zx && jj < g.zy) n += trees[size_t(jj) * g.zx + ii]; }
            float x = g.ox + (i + .5f) * g.zcell, y = g.oy + (j + .5f) * g.zcell; uint8_t &z = g.zone[size_t(j) * g.zx + i];
            if (n >= 5) z = Z_FOREST;
            if (std::hypot(x - c.swampX, y - c.swampY) < c.swampR * 1.05f) z = Z_SWAMP;
        }
        auto stampZone = [&](float x, float y, float r, uint8_t zv, bool over) {
            for (float yy = y - r; yy <= y + r; yy += g.zcell) for (float xx = x - r; xx <= x + r; xx += g.zcell) {
                int z = zc(xx, yy); if (z < 0 || std::hypot(xx - x, yy - y) > r) continue; if (over || g.zone[z] == Z_FIELD || g.zone[z] == Z_FOREST) g.zone[z] = zv;
            }
        };
        for (int k = 0; k < c.roadCount; k += 2) stampZone(c.road[k * 3], c.road[k * 3 + 1], 15 * MI, Z_ROAD, false);
        for (int k = c.townFrom; k <= c.townTo && k < c.roadCount; k++) stampZone(c.road[k * 3], c.road[k * 3 + 1], 45 * MI, Z_VILLAGE, true);
        stampZone(c.campX, c.campY, 30 * MI, Z_CAMP, true);
        // road as a closed polyline with arc length
        for (int k = 0; k <= c.roadCount; k++) { int q = k % c.roadCount; rx.push_back(c.road[q * 3]); ry.push_back(c.road[q * 3 + 1]); rz.push_back(c.road[q * 3 + 2]);
            rs.push_back(k == 0 ? 0 : rs.back() + std::hypot(rx[k] - rx[k - 1], ry[k] - ry[k - 1])); }
        roadTotal = rs.back();
        return true;
    }
    int roadSeg(float s) const { s = std::fmod(s, roadTotal); if (s < 0) s += roadTotal; return int(std::upper_bound(rs.begin(), rs.end(), s) - rs.begin()) - 1; }
    V3 roadAt(float s, V3 *tangent) const {
        s = std::fmod(s, roadTotal); if (s < 0) s += roadTotal; int k = std::min(std::max(roadSeg(s), 0), int(rs.size()) - 2);
        float f = (s - rs[k]) / std::max(rs[k + 1] - rs[k], 1e-3f); V3 a(rx[k], ry[k], rz[k]), b(rx[k + 1], ry[k + 1], rz[k + 1]);
        if (tangent) *tangent = norm(V3(b.x - a.x, b.y - a.y, 0)); return a + (b - a) * f;
    }
    float roadNearest(V3 p) const { float best = INF, bs = 0; for (size_t k = 0; k + 1 < rs.size(); k += 2) { float d = (rx[k] - p.x) * (rx[k] - p.x) + (ry[k] - p.y) * (ry[k] - p.y); if (d < best) { best = d; bs = rs[k]; } } return bs; }

    V3 onGround(V3 p) const { p.z = g.height(p.x, p.y); return p; }
    bool ringSpot(V3 centre, float rmin, float rmax, float clearance, bool ahead, V3 &out) {
        for (int t = 0; t < 14; t++) {
            float a = (ahead && rng.uni() < 0.75f ? fwdYaw + rng.range(-100, 100) : rng.range(-180, 180)) * PI / 180;
            float r = std::sqrt(rng.range(rmin * rmin, rmax * rmax)); V3 c(centre.x + std::cos(a) * r, centre.y + std::sin(a) * r, 0);
            if (g.ok(c.x, c.y, clearance)) { out = onGround(c); return true; }
        }
        return false;
    }
    V3 spotNear(V3 p, float radius, float clearance) {
        for (int t = 0; t < 16; t++) { V3 c(p.x + rng.range(-radius, radius), p.y + rng.range(-radius, radius), 0); if (g.ok(c.x, c.y, clearance)) return onGround(c); }
        return p;
    }

    // -- population ---------------------------------------------------------------------------------------------------------
    void spawnHuman(OHuman &h, V3 centre, float rmin, float rmax, bool ahead) {
        V3 p; bool fixed = h.fixed, camp = h.camp;
        if (camp) { if (!ringSpot(V3(cfg.campX, cfg.campY, 0), 2 * MI, 14 * MI, 16, false, p)) { h.active = false; h.timer = 1; return; } }
        else if (!ringSpot(centre, rmin, rmax, 16, ahead, p)) { h.active = false; h.state = S_IDLE; h.timer = 0.5f; return; }
        int z = g.zoneAt(p.x, p.y); float r = rng.uni(); int team = -1; bool dark = night();
        if (camp) team = T_BANDIT;
        else switch (z) {
            case Z_VILLAGE: team = dark ? (r < .3f ? T_VILLAGER : r < .6f ? T_GUARD : -1) : (r < .86f ? T_VILLAGER : T_GUARD); break;
            case Z_ROAD: team = r < .42f ? T_VILLAGER : r < .6f ? T_GUARD : r < .72f ? T_BANDIT : -1; break;
            case Z_FOREST: team = r < .15f ? T_BANDIT : r < .28f ? T_VILLAGER : -1; break;
            case Z_SWAMP: team = r < .8f ? T_MONSTER : -1; break;
            case Z_CAMP: team = r < .5f ? T_BANDIT : -1; break;
            default: team = r < .35f ? T_VILLAGER : -1;
        }
        if (team < 0) { h = OHuman{}; h.active = false; h.timer = rng.range(0.4f, 1.5f); h.camp = camp; return; }
        h = OHuman{}; h.fixed = fixed; h.camp = camp; h.active = true; h.p = p; h.home = p; h.target = p; h.team = team; h.state = S_IDLE; h.timer = rng.range(0.3f, 3);
        h.yaw = rng.range(-180, 180); h.clipTime = rng.range(0, 1); h.think = rng.range(0, 0.4f);
        h.variant = team == T_VILLAGER ? 2 + rng.below(3) : team == T_GUARD ? 0 : team == T_BANDIT ? 1 : 5; h.crossbow = team == T_BANDIT && rng.uni() < 0.3f;
        h.health = team == T_MONSTER ? 70 : team == T_VILLAGER ? 60 : 100;
        if (team == T_VILLAGER && z == Z_ROAD) { h.state = S_TRAVEL; h.roadIdx = roadSeg(roadNearest(p)); h.roadDir = rng.uni() < .5f ? 1 : -1; }
        spawns++;
    }
    void spawnAnimal(int i, V3 centre, float rmin, float rmax, bool ahead) {
        OAnimal &a = animals[i]; int leader = a.leader;
        if (leader >= 0) {                                   // pack members follow their leader in
            const OAnimal &l = animals[leader];
            if (!l.active || l.state == S_DEAD || l.variant == A_DOG) { a.active = false; a.timer = 0.5f; return; }
            a = OAnimal{}; a.leader = leader; a.active = true; a.variant = l.variant; a.p = spotNear(l.p, 6 * MI, 14); a.target = a.p; a.yaw = l.yaw; a.health = a.variant == A_WOLF ? 60 : 40; spawns++; return;
        }
        V3 p; if (!ringSpot(centre, rmin, rmax, 14, ahead, p)) { a.active = false; a.timer = 0.5f; return; }
        int z = g.zoneAt(p.x, p.y); float r = rng.uni(); int v = -1;
        if (z == Z_FOREST) v = r < .55f ? A_WOLF : r < .85f ? A_DEER : -1; else if (z == Z_FIELD) v = r < .5f ? A_DEER : r < .62f ? A_WOLF : -1;
        else if (z == Z_VILLAGE) v = r < .2f ? A_DOG : -1; else if (z == Z_ROAD) v = r < .2f ? A_DOG : -1;
        if (v < 0) { a = OAnimal{}; a.leader = leader; a.active = false; a.timer = rng.range(0.5f, 2); return; }
        a = OAnimal{}; a.leader = leader; a.active = true; a.variant = v; a.p = p; a.target = p; a.yaw = rng.range(-180, 180); a.health = v == A_WOLF ? 60 : 40; a.clipTime = rng.range(0, 1); spawns++;
    }
    void placeCart(OCart &c, bool initial) {
        float s0 = roadNearest(pp); float off = (rng.uni() < .5f ? -1 : 1) * rng.range(initial ? 20 * MI : 70 * MI, 140 * MI);
        if (!initial && rng.uni() < .7f) off = std::fabs(off) * (std::cos((fwdYaw - yawOfRoad(s0)) * PI / 180) >= 0 ? 1 : -1);
        c.s = s0 + off; c.dir = rng.uni() < .5f ? 1 : -1; c.speed = 0; c.target = rng.range(120, 190); c.variant = rng.below(2); c.active = true;
    }
    float yawOfRoad(float s) const { V3 t; roadAt(s, &t); return yawOf(t); }

    bool create(const OWConfig *c) {
        cfg = *c; rng = Rng(c->seed ? c->seed : 1);
        if (!c->triangles || c->triangleCount <= 0 || !c->height || c->hnx < 2 || c->hny < 2 || !c->road || c->roadCount < 8) { lastError = "open world: missing triangles, ground or road"; return false; }
        if (c->obstacleCount < 0 || c->boxCount < 0 || (c->obstacleCount && !c->obstacles) || (c->boxCount && !c->boxes)) { lastError = "open world: invalid obstacle/box arrays"; return false; }
        checkpointWorld = checkpointIdentity(*c);
        grid.build(c->triangles, c->triangleCount); cfg.triangles = nullptr;
        if (!makeGround()) return false;
        pp = onGround(V3(c->spawnX, c->spawnY, 0)); prevP = pp;
        humans.resize(std::max(1, c->humans)); animals.resize(std::max(0, c->animals)); carts.resize(std::max(0, c->carts)); props.resize(std::max(0, c->props));
        OHuman &m = humans[0]; m = OHuman{}; m.active = true; m.fixed = true; m.team = T_VILLAGER; m.variant = 3; m.p = onGround(V3(c->merchantX, c->merchantY, 0)); m.home = m.p; m.target = m.p; m.yaw = c->merchantYaw; m.state = S_IDLE; m.timer = 1e9f;
        for (int i = 1; i < int(humans.size()); i++) { humans[i].camp = i <= 8; spawnHuman(humans[i], pp, 8 * MI, 120 * MI, false); }
        for (int i = 0; i < int(animals.size()); i++) animals[i].leader = (i % 4 == 0) ? -1 : i - i % 4;
        for (int i = 0; i < int(animals.size()); i++) spawnAnimal(i, pp, 15 * MI, 120 * MI, false);
        for (OCart &k : carts) placeCart(k, true);
        if (c->bossX != 0 || c->bossY != 0) { boss.active = true; boss.p = onGround(V3(c->bossX, c->bossY, 0)); }
        V3 mk = humans[0].p;
        for (int i = 0; i < int(props.size()); i++) {
            OProp &p = props[i]; p.variant = i % 3; p.radius = p.variant == 2 ? 20 : 12; p.height = p.variant == 2 ? 30 : 34;
            p.p = i < int(props.size()) * 2 / 3 ? spotNear(mk, 28 * MI, p.radius + 4) : spotNear(V3(c->campX, c->campY, 0), 12 * MI, p.radius + 4); p.yaw = rng.range(-180, 180);
        }
        return true;
    }

    // -- fighting -----------------------------------------------------------------------------------------------------------
    static bool hostile(int a, int b) {           // does team a attack team b?
        if (a == T_VILLAGER) return false; if (a == T_MONSTER) return b != T_MONSTER; if (a == T_GUARD) return b == T_BANDIT || b == T_MONSTER;
        return b == T_VILLAGER || b == T_GUARD || b == T_MONSTER;      // bandits
    }
    bool lineOfSight(V3 a, V3 b) { V3 d = b - a; float l = len(d); if (l < 1) return true; return grid.cast(a, d * (1 / l), l - 2, nullptr) >= INF; }
    void hurtHuman(int i, float dmg, V3 dir, int kind) {
        OHuman &h = humans[i]; if (!h.active || h.state == S_DEAD || h.fixed) return; h.health -= dmg;
        marks.push_back({h.p + V3(0, 0, 50), dir * -1, 0, kind});
        if (h.health <= 0) { h.state = S_DEAD; h.deadTime = 0; h.roll = yawOf(dir); h.v = V3(0, 0, 0); h.burn = 0; kills++; emit(OW_DEATH, h.p); }
        else if (h.team == T_VILLAGER) { h.state = S_FLEE; h.target = h.p + norm(V3(dir.x, dir.y, 0)) * 600; h.timer = rng.range(4, 7); }
    }
    void hurtAnimal(int i, float dmg, V3 dir) {
        OAnimal &a = animals[i]; if (!a.active || a.state == S_DEAD) return; a.health -= dmg; marks.push_back({a.p + V3(0, 0, 20), dir * -1, 0, 2});
        if (a.health <= 0) { a.state = S_DEAD; a.deadTime = 0; a.v = V3(0, 0, 0); a.burn = 0; kills++; emit(OW_DEATH, a.p); }
        else if (a.variant != A_WOLF || a.health < 20) { a.state = S_FLEE; a.timer = 3; a.target = spotNear(a.p + norm(V3(dir.x, dir.y, 0)) * 700, 150, 14); }
    }
    // a crossbow bolt from `from` along dir: the first person, animal, cart or wall it meets
    void bolt(V3 from, V3 dir, int shooter, float dmg, bool includeBoss = false) {
        nBolts++; dir = norm(dir); emit(OW_BOLT, from); V3 n(0, 0, 1); float best = grid.cast(from, dir, 2400, &n); int kind = 0, index = -1;
        for (size_t i = 0; i < humans.size(); i++) { const OHuman &h = humans[i]; if (!h.active || int(i) == shooter || h.state == S_DEAD) continue;
            V3 m = from - (h.p + V3(0, 0, 40)); float b = dot(m, dir), q = dot(m, m) - 26 * 26; if (q > 0 && b > 0) continue; float disc = b * b - q; if (disc < 0) continue; float t = -b - std::sqrt(disc); if (t > 0 && t < best) { best = t; kind = 1; index = int(i); } }
        for (size_t i = 0; i < animals.size(); i++) { const OAnimal &a = animals[i]; if (!a.active || a.state == S_DEAD) continue;
            V3 m = from - (a.p + V3(0, 0, 18)); float b = dot(m, dir), q = dot(m, m) - 18 * 18; if (q > 0 && b > 0) continue; float disc = b * b - q; if (disc < 0) continue; float t = -b - std::sqrt(disc); if (t > 0 && t < best) { best = t; kind = 2; index = int(i); } }
        if (includeBoss && boss.active && !boss.dead) {
            V3 m = from - (boss.p + V3(0, 0, 160)); float b = dot(m, dir), q = dot(m, m) - 80 * 80;
            float disc = b*b-q;
            if (disc >= 0) { float t = -b-std::sqrt(disc); if (t > 0 && t < best) { best=t; kind=3; } }
        }
        V3 end = from + dir * (best < INF ? best : 2400); bolts.push_back({from + dir * 24, end, 0});
        if (best >= INF) return; if (kind == 0) { marks.push_back({end, n, 0, 0}); return; }
        if (kind == 1) hurtHuman(index, dmg, dir, 1); else if (kind == 2) hurtAnimal(index, dmg, dir); else hurtBoss(dmg, dir);
    }

    // Player-controlled mode: camera direction and explicit held buttons. No
    // nearest-enemy auto-aim and no attack without the corresponding button.
    void manualActs(const OWInput &input) {
        pBoltCD-=DT; pAardCD-=DT; pIgniCD-=DT; pSwordCD-=DT;
        if (flying()) return;
        float yaw=std::remainder(player.yawDeg,360.f)*PI/180, pitch=input.pitchUpDeg*PI/180;
        V3 forward(std::cos(yaw),std::sin(yaw),0), eye(player.eyeX,player.eyeY,player.eyeZ);
        V3 aim(forward.x*std::cos(pitch),forward.y*std::cos(pitch),std::sin(pitch));
        auto cone = [&](V3 target,float range,float cosine) {
            V3 delta=target-eye; float distance=len(delta);
            return distance>1 && len2d(target-pp)<range && dot(delta*(1/distance),aim)>cosine && lineOfSight(eye,target);
        };
        if ((input.actions&OW_INPUT_MELEE) && pSwordCD<=0) {
            pSwordCD=.9f;swings++;emit(OW_SWING,pp);flashes.push_back({pp+V3(0,0,40),player.yawDeg,0,0});
            int kind=0,index=-1;float best=INF;V3 point;
            for (size_t i=0;i<humans.size();i++) { const auto &h=humans[i];V3 target=h.p+V3(0,0,45);
                if (h.active && !h.fixed && h.state!=S_DEAD && cone(target,2.4f*MI,.6f) && len(target-eye)<best) { best=len(target-eye);kind=1;index=int(i);point=target; } }
            for (size_t i=0;i<animals.size();i++) { const auto &a=animals[i];V3 target=a.p+V3(0,0,18);
                if (a.active && a.state!=S_DEAD && cone(target,2.4f*MI,.6f) && len(target-eye)<best) { best=len(target-eye);kind=2;index=int(i);point=target; } }
            V3 target=boss.p+V3(0,0,160);
            if (boss.active && !boss.dead && cone(target,5.5f*MI,.6f) && len(target-eye)<best) { kind=3;point=target; }
            if (kind) { meleeHits++;emit(OW_HIT,point);V3 direction=norm(point-eye);
                if (kind==1) hurtHuman(index,40,direction,1);else if (kind==2) hurtAnimal(index,40,direction);else hurtBoss(45,direction); }
        }
        if ((input.actions&OW_INPUT_BOLT) && pBoltCD<=0) { pBoltCD=1.6f;bolt(eye+V3(0,0,-6),aim,-1,45,true); }
        bool push=(input.actions&OW_INPUT_PUSH) && pAardCD<=0;
        bool burn=(input.actions&OW_INPUT_BURN) && pIgniCD<=0;
        if (push) { pAardCD=5;nAard++;emit(OW_AARD,pp);flashes.push_back({pp+V3(0,0,50),player.yawDeg,0,1}); }
        if (burn) { pIgniCD=6;nIgni++;emit(OW_IGNI,pp);flashes.push_back({pp+V3(0,0,50),player.yawDeg,0,2}); }
        if (push || burn) {
            for (size_t i=0;i<humans.size();i++) { auto &h=humans[i];if (!h.active || h.fixed || h.state==S_DEAD) continue;
                V3 target=h.p+V3(0,0,45);
                if (push && cone(target,10*MI,.82f)) { h.knock=forward*520;h.stagger=1.2f;hurtHuman(int(i),6,forward,1); }
                if (burn && cone(target,8*MI,.87f)) { h.burn=4;h.screamed=false;hurtHuman(int(i),15,forward,1); }
            }
            for (size_t i=0;i<animals.size();i++) { auto &a=animals[i];if (!a.active || a.state==S_DEAD) continue;
                V3 target=a.p+V3(0,0,18);
                if (push && cone(target,10*MI,.82f)) { a.knock=forward*600;a.stagger=1;hurtAnimal(int(i),6,forward); }
                if (burn && cone(target,8*MI,.87f)) { a.burn=3;hurtAnimal(int(i),15,forward); }
            }
            for (auto &p:props) { V3 target=p.p+V3(0,0,p.height*.5f);
                if (push && cone(target,10*MI,.82f)) { p.v=forward*520+V3(0,0,220);p.spin+=rng.range(-600,600); }
                if (burn && cone(target,8*MI,.87f)) p.burn=12;
            }
            V3 target=boss.p+V3(0,0,160);
            if (boss.active && !boss.dead) {
                if (push && cone(target,9*MI,.82f)) hurtBoss(25,aim);
                if (burn && cone(target,10*MI,.87f)) hurtBoss(60,aim);
            }
        }
    }

    // Geralt rides through: crossbow at range, Aard to throw back what comes close, Igni to set it alight, the sword at arm's length.
    void playerActs() {
        pBoltCD -= DT; pAardCD -= DT; pIgniCD -= DT; pSwordCD -= DT;
        if (flying()) return;
        V3 eye(player.eyeX, player.eyeY, player.eyeZ); int best = -1, bestKind = 0; float bd = 30 * MI;
        if (boss.active && !boss.dead && len2d(boss.p - pp) < 32 * MI) {         // the boss first: sword close in, signs, bolts
            V3 bc = boss.p + V3(0, 0, 160); V3 to = bc - eye; float d = len2d(boss.p - pp); float yaw = yawOf(to);
            if (d < 5.5f * MI && pSwordCD <= 0) { pSwordCD = 0.8f; swings++; emit(OW_SWING, pp); flashes.push_back({pp + V3(0, 0, 50), yaw, 0, 0}); if (rng.uni() < 0.75f) { meleeHits++; emit(OW_HIT, bc); hurtBoss(45, norm(to)); } return; }
            if (d < 9 * MI && pAardCD <= 0) { pAardCD = 5; nAard++; emit(OW_AARD, pp); flashes.push_back({pp + V3(0, 0, 50), yaw, 0, 1}); hurtBoss(25, norm(to)); return; }
            if (d < 10 * MI && pIgniCD <= 0) { pIgniCD = 6; nIgni++; emit(OW_IGNI, pp); flashes.push_back({pp + V3(0, 0, 50), yaw, 0, 2}); hurtBoss(60, norm(to)); return; }
            if (pBoltCD <= 0) { pBoltCD = 1.4f; nBolts++; emit(OW_BOLT, eye); bolts.push_back({eye + norm(to) * 24, bc, 0}); marks.push_back({bc, norm(to) * -1, 0, 1}); hurtBoss(30, norm(to)); }
            return;
        }
        for (size_t i = 0; i < humans.size(); i++) { const OHuman &h = humans[i]; if (!h.active || h.state == S_DEAD || !(h.team == T_BANDIT || h.team == T_MONSTER)) continue; float d = len2d(h.p - pp); if (d < bd) { bd = d; best = int(i); bestKind = 0; } }
        for (size_t i = 0; i < animals.size(); i++) { const OAnimal &a = animals[i]; if (!a.active || a.state == S_DEAD || a.variant != A_WOLF) continue; float d = len2d(a.p - pp); if (d < bd) { bd = d; best = int(i); bestKind = 1; } }
        if (best < 0) return;
        V3 tp = bestKind == 0 ? humans[best].p + V3(0, 0, 45) : animals[best].p + V3(0, 0, 18); V3 to = tp - eye; float yaw = yawOf(to);
        if (bd < 2.4f * MI && pSwordCD <= 0) {
            pSwordCD = 0.9f; swings++; emit(OW_SWING, pp); flashes.push_back({pp + V3(0, 0, player.onFoot ? 40 : 70), yaw, 0, 0});
            if (rng.uni() < 0.7f) { meleeHits++; emit(OW_HIT, tp); if (bestKind == 0) hurtHuman(best, 40, norm(to), 1); else hurtAnimal(best, 40, norm(to)); }
            return;
        }
        if (bd < 7 * MI && pAardCD <= 0) {
            pAardCD = 5; nAard++; emit(OW_AARD, pp); flashes.push_back({pp + V3(0, 0, 50), yaw, 0, 1}); V3 f(std::cos(yaw * PI / 180), std::sin(yaw * PI / 180), 0);
            auto inCone = [&](V3 p) { V3 d = p - pp; float l = len2d(d); return l < 10 * MI && l > 1 && dot(V3(d.x, d.y, 0), f) / l > 0.82f; };
            for (size_t i = 0; i < humans.size(); i++) { OHuman &h = humans[i]; if (h.active && h.state != S_DEAD && !h.fixed && inCone(h.p)) { h.knock = f * 520; h.stagger = 1.2f; hurtHuman(int(i), 6, f, 1); } }
            for (size_t i = 0; i < animals.size(); i++) { OAnimal &a = animals[i]; if (a.active && a.state != S_DEAD && inCone(a.p)) { a.knock = f * 600; a.stagger = 1.0f; hurtAnimal(int(i), 6, f); } }
            for (OProp &p : props) if (inCone(p.p)) { p.v = f * 520 + V3(0, 0, 220); p.spin += rng.range(-600, 600); }
            return;
        }
        if (bd < 8 * MI && pIgniCD <= 0) {
            pIgniCD = 6; nIgni++; emit(OW_IGNI, pp); flashes.push_back({pp + V3(0, 0, 50), yaw, 0, 2}); V3 f(std::cos(yaw * PI / 180), std::sin(yaw * PI / 180), 0);
            auto inCone = [&](V3 p) { V3 d = p - pp; float l = len2d(d); return l < 8 * MI && l > 1 && dot(V3(d.x, d.y, 0), f) / l > 0.87f; };
            for (size_t i = 0; i < humans.size(); i++) { OHuman &h = humans[i]; if (h.active && h.state != S_DEAD && !h.fixed && inCone(h.p)) { h.burn = 4; h.screamed = false; hurtHuman(int(i), 15, f, 1); } }
            for (size_t i = 0; i < animals.size(); i++) { OAnimal &a = animals[i]; if (a.active && a.state != S_DEAD && inCone(a.p)) { a.burn = 3; hurtAnimal(int(i), 15, f); } }
            for (OProp &p : props) if (inCone(p.p)) p.burn = 12;
            return;
        }
        if (bd > 4 * MI && pBoltCD <= 0 && lineOfSight(eye, tp)) { pBoltCD = 1.6f; bolt(eye + V3(0, 0, -6), to, -1, 45); }
    }

    // -- people -------------------------------------------------------------------------------------------------------------
    template <class F> void move(V3 &p, V3 v, float clearance, F blocked) {
        V3 n = p + v * DT;
        if (g.ok(n.x, n.y, clearance)) { p.x = n.x; p.y = n.y; } else if (g.ok(n.x, p.y, clearance)) p.x = n.x; else if (g.ok(p.x, n.y, clearance)) p.y = n.y; else blocked();
        p.z = g.height(p.x, p.y);
    }
    void stepHuman(int i) {
        OHuman &h = humans[i]; if (!h.active) return;
        if (h.state == S_DEAD) { h.deadTime += DT; return; }
        if (h.fixed) { h.clip = PG_CLIP_IDLE; h.clipTime += DT; h.yaw = cfg.merchantYaw; return; }
        float speed = 0; V3 want(0, 0, 0);
        if (h.stagger > 0) { h.stagger -= DT; h.knock = h.knock * std::max(0.0f, 1 - 4 * DT); move(h.p, h.knock, 14, [] {}); h.clip = PG_CLIP_IDLE; return; }
        if (h.burn > 0) {
            h.burn -= DT; h.health -= 12 * DT; if (!h.screamed) { emit(OW_SCREAM, h.p); h.screamed = true; }
            if (h.health <= 0) { hurtHuman(i, 1, V3(1, 0, 0), 1); return; }
            if (len2d(h.target - h.p) < 30) h.target = spotNear(h.p, 300, 16); want = norm(V3(h.target.x - h.p.x, h.target.y - h.p.y, 0)); speed = 190;
            for (OProp &p : props) if (p.burn <= 0 && len2d(p.p - h.p) < 60) p.burn = 12;
        } else {
            if (h.team == T_VILLAGER && h.state != S_FLEE)
                for (const V3 &d : danger) if (len2d(d - h.p) < 25 * MI) { h.state = S_FLEE; h.target = spotNear(h.p + norm(V3(h.p.x - d.x, h.p.y - d.y, 0)) * 900, 200, 16); h.timer = rng.range(4, 7); break; }
            if (h.team != T_VILLAGER) {
                h.think -= DT;
                if (h.think <= 0) {
                    h.think = 0.4f; int best = -1, bk = 0; float bd = 25 * MI;
                    for (size_t j = 0; j < humans.size(); j++) { const OHuman &e = humans[j]; if (!e.active || e.state == S_DEAD || e.fixed || !hostile(h.team, e.team)) continue; float d = len2d(e.p - h.p); if (d < bd) { bd = d; best = int(j); bk = 0; } }
                    if (h.team != T_MONSTER) for (size_t j = 0; j < animals.size(); j++) { const OAnimal &a = animals[j]; if (!a.active || a.state == S_DEAD || a.variant != A_WOLF) continue; float d = len2d(a.p - h.p); if (d < std::min(bd, 15 * MI)) { bd = d; best = int(j); bk = 1; } }
                    if ((h.team == T_BANDIT || h.team == T_MONSTER) && havePlayer && !flying() && len2d(pp - h.p) < std::min(bd, 20 * MI)) { bd = len2d(pp - h.p); best = 0; bk = 2; }
                    if (best >= 0 && bk == 0 && !lineOfSight(h.p + V3(0, 0, 60), humans[best].p + V3(0, 0, 50))) best = -1;
                    h.enemy = best; h.enemyKind = bk;
                    if (best >= 0) h.state = S_FIGHT; else if (h.state == S_FIGHT) { h.state = S_WANDER; h.target = spotNear(h.p, 400, 16); }
                }
            }
            if (h.state == S_FIGHT && h.enemy >= 0) {
                V3 ep; bool alive;
                if (h.enemyKind == 0) { const OHuman &e = humans[h.enemy]; ep = e.p; alive = e.active && e.state != S_DEAD; }
                else if (h.enemyKind == 1) { const OAnimal &e = animals[h.enemy]; ep = e.p; alive = e.active && e.state != S_DEAD; }
                else { ep = pp; alive = havePlayer; }
                if (!alive) { h.enemy = -1; h.think = 0; h.state = S_WANDER; }
                else {
                    V3 to = ep - h.p; float d = len2d(to); h.yaw = yawOf(to); h.strikeCD -= DT; h.boltCD -= DT;
                    if (h.strike >= 0) {                               // a swing in progress lands after 0.25 s
                        h.strike += DT;
                        if (h.strike >= 0.25f) {
                            h.strike = -1;
                            if (d < 80) {
                                bool fighter = h.enemyKind == 0 && humans[h.enemy].team != T_VILLAGER;
                                if (rng.uni() < (fighter ? 0.45f : 0.7f)) {
                                    meleeHits++; emit(OW_HIT, ep);
                                    float dmg = h.team == T_MONSTER ? 16 : rng.range(18, 30);
                                    if (h.enemyKind == 0) hurtHuman(h.enemy, dmg, norm(to), 1); else if (h.enemyKind == 1) hurtAnimal(h.enemy, dmg, norm(to)); else playerHits++;
                                } else if (fighter) { clashes++; emit(OW_CLASH, (h.p + ep) * 0.5f + V3(0, 0, 50)); marks.push_back({(h.p + ep) * 0.5f + V3(0, 0, 50), V3(0, 0, 1), 0, 3}); }
                            }
                        }
                    } else if (h.crossbow && d > 200 && d < 1000 && h.boltCD <= 0) {
                        h.boltCD = rng.range(2.2f, 3.2f); bolt(h.p + V3(0, 0, 56), (ep + V3(0, 0, h.enemyKind == 2 ? -30 : 45)) - (h.p + V3(0, 0, 56)) + V3(rng.range(-20, 20), rng.range(-20, 20), 0), i, 25);
                    } else if (d < 62 && h.strikeCD <= 0) {
                        h.strike = 0; h.strikeCD = rng.range(0.9f, 1.5f); swings++; emit(OW_SWING, h.p); flashes.push_back({h.p + V3(0, 0, 50), h.yaw, 0, 0});
                    } else if (d >= 55) { want = norm(V3(to.x, to.y, 0)); speed = h.team == T_MONSTER ? 150 : 170; }
                }
            } else if (h.state == S_FLEE) {
                h.timer -= DT; if (len2d(h.target - h.p) < 30) h.target = spotNear(h.p, 400, 16);
                want = norm(V3(h.target.x - h.p.x, h.target.y - h.p.y, 0)); speed = 175; if (h.timer <= 0) { h.state = S_IDLE; h.timer = rng.range(1, 3); }
            } else if (h.state == S_TRAVEL) {
                int k = (h.roadIdx + h.roadDir * 6 + int(rx.size()) * 4) % (int(rx.size()) - 1); V3 t(rx[k], ry[k], 0);
                V3 tg; roadAt(rs[k], &tg); t = t + V3(tg.y, -tg.x, 0) * (float(h.roadDir) * 70.0f);
                if (len2d(t - h.p) < 120) h.roadIdx = k; want = norm(V3(t.x - h.p.x, t.y - h.p.y, 0)); speed = 55;
            } else if (h.state == S_IDLE) {
                h.timer -= DT; if (h.timer <= 0) { h.state = S_WANDER; h.target = spotNear(h.home, h.team == T_VILLAGER ? 900 : 600, 16); }
            } else {
                if (len2d(h.target - h.p) < 24) { h.state = S_IDLE; h.timer = rng.range(0.5f, 5); }
                want = norm(V3(h.target.x - h.p.x, h.target.y - h.p.y, 0)); speed = h.team == T_MONSTER ? 45 : 55;
            }
        }
        V3 v = want * speed;
        for (size_t j = 0; j < humans.size(); j++) {
            const OHuman &o = humans[j]; if (int(j) == i || !o.active || o.state == S_DEAD) continue;
            V3 d = h.p - o.p; if (std::fabs(d.x) > 30 || std::fabs(d.y) > 30) continue; float l = len2d(d); if (l < 30 && l > 1e-3f) { v = v + V3(d.x, d.y, 0) * ((30 - l) * 4 / l); collisions++; }
        }
        h.v = v; move(h.p, v, 16, [&] { h.target = spotNear(h.p, 300, 16); if (h.state == S_TRAVEL) h.state = S_WANDER; });
        float s = len2d(v); if (h.state != S_FIGHT && s > 1) h.yaw = h.yaw + wrapDeg(yawOf(v) - h.yaw) * std::min(1.0f, DT * 8);
        int clip = h.strike >= 0 ? PG_CLIP_AIM : (s < 5 ? PG_CLIP_IDLE : (s < 100 ? PG_CLIP_WALK : PG_CLIP_RUN));
        h.clip = clip; h.clipTime += DT * (clip == PG_CLIP_RUN ? s / 160 : clip == PG_CLIP_WALK ? std::max(0.5f, s / 55) : 1);
    }

    // -- animals: wolf packs hunt, deer bolt, village dogs bark ----------------------------------------------------------------
    void stepAnimal(int i) {
        OAnimal &a = animals[i]; if (!a.active) return;
        if (a.state == S_DEAD) { a.deadTime += DT; return; }
        if (a.stagger > 0) { a.stagger -= DT; a.knock = a.knock * std::max(0.0f, 1 - 4 * DT); move(a.p, a.knock, 12, [] {}); return; }
        if (a.burn > 0) { a.burn -= DT; a.health -= 15 * DT; if (a.health <= 0) { hurtAnimal(i, 1, V3(1, 0, 0)); return; } }
        float speed = 45; a.biteCD -= DT; a.think -= DT;
        if (a.variant == A_WOLF && a.state != S_FLEE) {
            if (a.think <= 0) {
                a.think = 0.5f; a.prey = -1; a.preyPlayer = false; float bd = 15 * MI;
                for (size_t j = 0; j < humans.size(); j++) { const OHuman &h = humans[j]; if (!h.active || h.state == S_DEAD || h.team == T_MONSTER || h.fixed) continue; float d = len2d(h.p - a.p); if (d < bd) { bd = d; a.prey = int(j); } }
                if (havePlayer && !flying() && len2d(pp - a.p) < std::min(bd, 18 * MI)) { a.prey = -1; a.preyPlayer = true; }
                if ((a.prey >= 0 || a.preyPlayer) && a.state != S_FIGHT) { a.state = S_FIGHT; emit(OW_HOWL, a.p); }
                if (a.prey < 0 && !a.preyPlayer && a.state == S_FIGHT) a.state = S_WANDER;
            }
            if (a.state == S_FIGHT) {
                V3 tp = a.preyPlayer ? pp : humans[a.prey].p; V3 to = tp - a.p; float d = len2d(to);
                if (a.prey >= 0 && (!humans[a.prey].active || humans[a.prey].state == S_DEAD)) { a.state = S_WANDER; a.think = 0; }
                else if (d < 50) { speed = 0; a.yaw = yawOf(to); if (a.biteCD <= 0) { a.biteCD = 1.2f; emit(OW_BITE, a.p); if (rng.uni() < 0.6f) { if (a.preyPlayer) playerHits++; else { hurtHuman(a.prey, 12, norm(to), 1); OHuman &h = humans[a.prey]; if (h.team != T_VILLAGER && h.active) { h.enemy = i; h.enemyKind = 1; h.state = S_FIGHT; } } } } }
                else { a.target = tp; speed = 400; }
            }
        } else if (a.variant == A_DEER) {
            bool scared = havePlayer && len2d(pp - a.p) < 40 * MI;
            for (const V3 &d : danger) if (len2d(d - a.p) < 60 * MI) scared = true;
            if (!scared) for (const OHuman &h : humans) if (h.active && h.state != S_DEAD && std::fabs(h.p.x - a.p.x) < 1000 && len2d(h.p - a.p) < 25 * MI) { scared = true; break; }
            if (scared && a.state != S_FLEE) { a.state = S_FLEE; a.timer = 4; V3 from = havePlayer ? pp : a.p; a.target = spotNear(a.p + norm(V3(a.p.x - from.x, a.p.y - from.y, 0)) * 1500, 300, 14); }
        } else if (a.variant == A_DOG && havePlayer && len2d(pp - a.p) < 10 * MI && a.biteCD <= 0) { a.biteCD = rng.range(2, 4); emit(OW_BARK, a.p); }
        if (a.state == S_FLEE) { a.timer -= DT; speed = a.variant == A_DEER ? 450 : 330; if (a.timer <= 0) { a.state = S_WANDER; a.target = a.p; } }
        else if (a.state != S_FIGHT) {
            if (a.leader >= 0 && animals[a.leader].active && animals[a.leader].state != S_DEAD) { const OAnimal &l = animals[a.leader]; if (len2d(a.target - l.p) > 120) a.target = spotNear(l.p, 80, 14); if (len2d(l.p - a.p) > 200) speed = 160; if (l.state == S_FLEE) { a.state = S_FLEE; a.timer = l.timer; a.target = spotNear(l.target, 200, 14); } if (l.state == S_FIGHT && a.variant == A_WOLF) { a.state = S_FIGHT; a.think = 0; } }
            else if (len2d(a.target - a.p) < 24) { a.timer -= DT; speed = 0; if (a.timer <= 0) { a.target = spotNear(a.p, 500, 14); a.timer = rng.range(2, 6); } }
        }
        V3 want = norm(V3(a.target.x - a.p.x, a.target.y - a.p.y, 0)); if (len2d(a.target - a.p) < 12) want = V3(0, 0, 0);
        a.v = want * speed; move(a.p, a.v, 12, [&] { a.target = spotNear(a.p, 300, 12); });
        float s = len2d(a.v); if (s > 1) a.yaw = a.yaw + wrapDeg(yawOf(a.v) - a.yaw) * std::min(1.0f, DT * 10);
        a.clip = s < 5 ? PG_CLIP_IDLE : (s < 100 ? PG_CLIP_WALK : PG_CLIP_RUN); a.clipTime += DT;
    }

    // -- horse carts on the road: keep right, brake for what is ahead, knock down what they hit at speed ------------------------
    void stepCart(OCart &c) {
        if (!c.active) return; V3 t; V3 base = roadAt(c.s, &t); V3 head = t * float(c.dir); V3 right(head.y, -head.x, 0);
        float target = c.target;
        auto ahead = [&](V3 p, float r) { V3 d = p - c.p; float f = dot(d, head), side = std::fabs(dot(d, right)); return f > 180 && f < 450 && side < 45 + r; };
        for (const OHuman &h : humans) if (h.active && h.state != S_DEAD && ahead(h.p, 14)) { target = 0; break; }
        for (const OAnimal &a : animals) if (target > 0 && a.active && a.state != S_DEAD && ahead(a.p, 12)) { target = 0; break; }
        for (const OCart &o : carts) if (target > 0 && &o != &c && o.active && ahead(o.p, 40)) { target = 0; break; }
        if (havePlayer && ahead(pp, 30)) target = 0;
        float accel = target > c.speed ? 80.f : -220.f; if (std::fabs(target - c.speed) < std::fabs(accel * DT)) c.speed = target; else c.speed += (target > c.speed ? 1 : -1) * std::fabs(accel) * DT;
        c.s += c.speed * DT * float(c.dir); base = roadAt(c.s, &t); head = t * float(c.dir); right = V3(head.y, -head.x, 0);
        c.p = base + right * 55.0f; c.p.z = base.z; c.yaw = yawOf(head);
        auto inside = [&](V3 p, float r) { V3 d = p - c.p; return std::fabs(dot(d, head)) < 170 + r && std::fabs(dot(d, right)) < 45 + r; };
        for (size_t i = 0; i < humans.size(); i++) { OHuman &h = humans[i]; if (!h.active || h.state == S_DEAD || h.fixed || !inside(h.p, 14)) continue;
            if (c.speed > 110) { h.knock = head * 300 + right * 200; h.stagger = 1; hurtHuman(int(i), 40, head, 1); c.speed *= 0.5f; } else { h.p = h.p + right * (dot(h.p - c.p, right) >= 0 ? 2.0f : -2.0f); } collisions++; }
        for (OProp &p : props) if (inside(p.p, p.radius)) { p.v = head * (c.speed * 1.2f) + right * (dot(p.p - c.p, right) >= 0 ? 60.f : -60.f) + V3(0, 0, c.speed * 0.4f); p.spin += c.speed; collisions++; }
    }

    void stepProp(OProp &p) {
        p.v.z -= G * DT; V3 n = p.p + p.v * DT;
        if (!g.ok(n.x, p.p.y, p.radius)) { p.v.x = -p.v.x * 0.4f; n.x = p.p.x; collisions++; }
        if (!g.ok(p.p.x, n.y, p.radius)) { p.v.y = -p.v.y * 0.4f; n.y = p.p.y; collisions++; }
        p.p = n; float gz = g.height(p.p.x, p.p.y);
        if (p.p.z <= gz) { p.p.z = gz; if (p.v.z < -30) p.v.z = -p.v.z * 0.3f; else p.v.z = 0; float k = std::max(0.0f, 1 - 4 * DT); p.v.x *= k; p.v.y *= k; p.spin *= k; }
        p.yaw = wrapDeg(p.yaw + p.spin * DT); if (p.burn > 0) p.burn -= DT * (p.variant == 2 ? 0.5f : 1);
        for (const OHuman &h : humans) if (h.active && h.state != S_DEAD) { V3 d = p.p - h.p; if (std::fabs(d.x) > 40 || std::fabs(d.y) > 40) continue; float l = len2d(d); if (l < p.radius + 14 && l > 1e-3f) { p.v = p.v + V3(d.x, d.y, 0) * (40 / l); collisions++; } }
    }

    void hurtBoss(float dmg, V3 dir) {
        if (!boss.active || boss.dead) return; boss.health -= dmg; marks.push_back({boss.p + V3(0, 0, 150), dir * -1, 0, 1});
        if (boss.health <= 0) { boss.dead = true; boss.deadTime = 0; kills++; emit(OW_DEATH, boss.p); flashes.push_back({boss.p + V3(0, 0, 40), 0, 0, 3}); }
    }
    // The boss: a giant who wakes when the player comes on foot. Stomps (a ring blast), breathes fire down a cone, calls monsters.
    void stepBoss() {
        if (!boss.active) return; boss.clipTime += DT;
        if (boss.dead) { boss.deadTime += DT; return; }
        float d = len2d(pp - boss.p); bool awake = havePlayer && !flying() && d < 45 * MI; boss.cd -= DT;
        if (!awake) return;
        V3 to = pp - boss.p; boss.yaw = boss.yaw + wrapDeg(yawOf(to) - boss.yaw) * std::min(1.0f, DT * 3);
        if (boss.attackAge >= 0) {
            boss.attackAge += DT;
            if (boss.attackAge > 0.45f && boss.attackAge - DT <= 0.45f) {
                V3 f(std::cos(boss.yaw * PI / 180), std::sin(boss.yaw * PI / 180), 0);
                if (boss.attack == 0) {
                    emit(OW_AARD, boss.p); flashes.push_back({boss.p + V3(0, 0, 20), boss.yaw, 0, 3});
                    for (size_t i = 0; i < humans.size(); i++) { OHuman &h = humans[i]; if (h.active && h.state != S_DEAD && !h.fixed && h.team != T_MONSTER && len2d(h.p - boss.p) < 12 * MI) { V3 k = norm(V3(h.p.x - boss.p.x, h.p.y - boss.p.y, 0)); h.knock = k * 600; h.stagger = 1.4f; hurtHuman(int(i), 30, k, 1); } }
                    for (OProp &p : props) if (len2d(p.p - boss.p) < 14 * MI) { V3 k = norm(V3(p.p.x - boss.p.x, p.p.y - boss.p.y, 0)); p.v = k * 600 + V3(0, 0, 400); p.spin += 500; }
                    if (d < 9 * MI) playerHits++;
                } else if (boss.attack == 1) {
                    emit(OW_IGNI, boss.p); flashes.push_back({boss.p + V3(0, 0, 230) + f * 60, boss.yaw, 0, 4});
                    for (size_t i = 0; i < humans.size(); i++) { OHuman &h = humans[i]; V3 dd = h.p - boss.p; float l = len2d(dd); if (h.active && h.state != S_DEAD && !h.fixed && l < 16 * MI && l > 1 && dot(V3(dd.x, dd.y, 0), f) / l > 0.85f) { h.burn = 4; h.screamed = false; } }
                    for (OProp &p : props) { V3 dd = p.p - boss.p; float l = len2d(dd); if (l < 16 * MI && l > 1 && dot(V3(dd.x, dd.y, 0), f) / l > 0.85f) p.burn = 12; }
                    if (d < 15 * MI) playerHits++;
                } else {
                    emit(OW_HOWL, boss.p); int called = 0;
                    for (size_t i = 9; i < humans.size() && called < 6; i++) {
                        OHuman &h = humans[i]; if (h.active && len2d(h.p - pp) < 60 * MI) continue;
                        float a = rng.range(-180, 180) * PI / 180; V3 p = spotNear(boss.p + V3(std::cos(a), std::sin(a), 0) * (9 * MI), 200, 16);
                        h = OHuman{}; h.active = true; h.p = p; h.home = p; h.target = p; h.team = T_MONSTER; h.variant = 5; h.health = 70; h.state = S_FIGHT; h.think = 0; spawns++; called++;
                        marks.push_back({p, V3(0, 0, 1), 0, 0});
                    }
                }
            }
            if (boss.attackAge > 1.2f) boss.attackAge = -1;
            return;
        }
        if (d > 10 * MI) { V3 n = boss.p + norm(V3(to.x, to.y, 0)) * (90 * DT); if (g.ok(n.x, n.y, 40)) boss.p = onGround(n); }
        if (boss.cd <= 0) { boss.cd = rng.range(1.8f, 2.8f); boss.attack = (boss.attacks % 5 == 4) ? 2 : (d < 10 * MI ? 0 : 1); boss.attacks++; boss.attackAge = 0; }
    }

    void step(const OWPlayer *pl, const OWInput *input = nullptr) {
        auto t0 = std::chrono::steady_clock::now();
        if (pl) {
            player = *pl; prevP = havePlayer ? pp : onGround(V3(pl->eyeX, pl->eyeY, 0)); pp = onGround(V3(pl->eyeX, pl->eyeY, 0)); havePlayer = true;
            pv = (pp - prevP) * (1 / DT); if (len2d(pv) > 30) fwdYaw = yawOf(pv); else fwdYaw = pl->yawDeg;
        }
        danger.swap(dangerNow); dangerNow.clear();
        for (const OEv &e : events) if (e.seq > seq - 40 && (e.e.type == OW_SWING || e.e.type == OW_BOLT || e.e.type == OW_IGNI || e.e.type == OW_AARD || e.e.type == OW_HOWL || e.e.type == OW_SCREAM)) dangerNow.push_back(V3(e.e.x, e.e.y, e.e.z));
        // the world around the player: whoever is far behind leaves, someone new arrives ahead
        const float leave = 140 * MI;
        for (size_t i = 1; i < humans.size(); i++) {
            OHuman &h = humans[i]; float d = len2d(h.p - pp);
            if (h.camp) { bool near = len2d(V3(cfg.campX, cfg.campY, 0) - pp) < 160 * MI; if ((!h.active && near) || (h.active && h.state == S_DEAD && h.deadTime > 20 && near)) spawnHuman(h, pp, 0, 0, false); else if (!near) h.active = false; continue; }
            if (!h.active) { h.timer -= DT; if (h.timer <= 0) spawnHuman(h, pp, 55 * MI, 125 * MI, true); }
            else if (d > leave || (h.state == S_DEAD && h.deadTime > 12 && d > 30 * MI)) spawnHuman(h, pp, 55 * MI, 125 * MI, true);
        }
        for (size_t i = 0; i < animals.size(); i++) {
            OAnimal &a = animals[i]; float d = len2d(a.p - pp);
            if (!a.active) { a.timer -= DT; if (a.timer <= 0) spawnAnimal(int(i), pp, 60 * MI, 125 * MI, true); }
            else if (d > leave || (a.state == S_DEAD && a.deadTime > 12 && d > 30 * MI)) spawnAnimal(int(i), pp, 60 * MI, 125 * MI, true);
        }
        for (OCart &c : carts) if (!c.active || len2d(c.p - pp) > 150 * MI) placeCart(c, false);
        if (havePlayer) { if (input) manualActs(*input); else playerActs(); }
        stepBoss();
        for (int i = 0; i < int(humans.size()); i++) stepHuman(i);
        for (int i = 0; i < int(animals.size()); i++) stepAnimal(i);
        for (OCart &c : carts) stepCart(c);
        for (OProp &p : props) stepProp(p);
        for (auto &f : flashes) f.age += DT; for (auto &b : bolts) b.age += DT; for (auto &m : marks) m.age += DT;
        flashes.erase(std::remove_if(flashes.begin(), flashes.end(), [](const OFlash &f) { return f.age > (f.kind == 0 ? 0.3f : 1.0f); }), flashes.end());
        bolts.erase(std::remove_if(bolts.begin(), bolts.end(), [](const OBolt &b) { return b.age > 0.12f; }), bolts.end());
        marks.erase(std::remove_if(marks.begin(), marks.end(), [](const OMark &m) { return m.age > 0.6f; }), marks.end());
        ticks++; profiledSteps++;
        double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count(); lastMs = ms; sumMs += ms; maxMs = std::max(maxMs, ms);
    }

    uint64_t hash() const {
        uint64_t h = 1469598103934665603ull;
        auto mix = [&](float v) { int32_t q = int32_t(std::lround(v * 16)); for (int k = 0; k < 4; k++) { h ^= uint8_t(q >> (8 * k)); h *= 1099511628211ull; } };
        for (const OHuman &x : humans) { mix(x.p.x); mix(x.p.y); mix(x.health); mix(float(x.state)); mix(float(x.active)); }
        for (const OAnimal &x : animals) { mix(x.p.x); mix(x.p.y); mix(float(x.state)); }
        for (const OCart &x : carts) { mix(x.s); mix(x.speed); }
        for (const OProp &x : props) { mix(x.p.x); mix(x.p.y); mix(x.p.z); }
        mix(float(swings)); mix(float(nBolts)); mix(float(kills)); mix(float(spawns));
        return h;
    }
};

extern "C" {
OWWorld *ow_create(const OWConfig *c) { lastError.clear(); if (!c) { lastError = "no configuration"; return nullptr; } OWWorld *w = new OWWorld(); if (!w->create(c)) { delete w; return nullptr; } return w; }
void ow_step(OWWorld *w, const OWPlayer *p) { if (w) w->step(p); }
int32_t ow_step_input(OWWorld *w, const OWPlayer *p, const OWInput *input) {
    if (!w || !p || !input) { lastError="manual world input: missing session/player/input";return -1; }
    auto bounded=[](float x,float limit) { return std::isfinite(x) && std::fabs(x)<=limit; };
    if ((input->actions&~uint32_t(OW_INPUT_MELEE|OW_INPUT_BOLT|OW_INPUT_PUSH|OW_INPUT_BURN)) ||
        !bounded(input->pitchUpDeg,89) || !bounded(p->eyeX,1e7f) || !bounded(p->eyeY,1e7f) || !bounded(p->eyeZ,1e7f) ||
        !bounded(p->yawDeg,1e6f) || !std::isfinite(p->dayHours) || p->dayHours<0 || p->dayHours>=24 || p->onFoot<0 || p->onFoot>2) {
        lastError="manual world input: invalid action/pose/time/mode";return -1;
    }
    lastError.clear();w->step(p,input);return 0;
}
int32_t ow_draws(OWWorld *w, PGDraw *out, int32_t capacity) {
    if (!w || !out) return 0; int32_t n = 0; auto put = [&](const PGDraw &d) { if (n < capacity) out[n++] = d; };
    for (const OHuman &h : w->humans) {
        if (!h.active) continue; PGDraw d{}; d.kind = PG_HUMAN; d.variant = h.variant; d.team = h.team; d.x = h.p.x; d.y = h.p.y; d.z = h.p.z; d.yaw = h.yaw;
        if (h.state == S_DEAD) { d.clip = PG_CLIP_DEATH; d.time = h.deadTime; d.roll = h.roll; } else { d.clip = h.clip; d.time = h.strike >= 0 ? h.strike : h.clipTime; }
        d.extra = h.burn > 0 ? 1.0f : 0.0f; put(d);
        if (h.burn > 0 && h.state != S_DEAD) { PGDraw f{}; f.kind = PG_FIRE; f.variant = 0; f.x = h.p.x; f.y = h.p.y; f.z = h.p.z + 30; f.extra = std::min(1.0f, h.burn); put(f); }
    }
    if (w->boss.active) { const OBoss &b = w->boss; PGDraw d{}; d.kind = PG_HUMAN; d.variant = 6; d.team = 3; d.x = b.p.x; d.y = b.p.y; d.z = b.p.z; d.yaw = b.yaw;
        if (b.dead) { d.clip = PG_CLIP_DEATH; d.time = b.deadTime; } else if (b.attackAge >= 0) { d.clip = PG_CLIP_AIM; d.time = b.attackAge; } else { d.clip = PG_CLIP_IDLE; d.time = b.clipTime; }
        d.extra = b.health; put(d); }
    for (const OAnimal &a : w->animals) {
        if (!a.active) continue; PGDraw d{}; d.kind = PG_ANIMAL; d.variant = a.variant; d.x = a.p.x; d.y = a.p.y; d.z = a.p.z; d.yaw = a.yaw;
        d.clip = a.state == S_DEAD ? PG_CLIP_DEATH : a.clip; d.time = a.state == S_DEAD ? a.deadTime : a.clipTime; put(d);
        if (a.burn > 0 && a.state != S_DEAD) { PGDraw f{}; f.kind = PG_FIRE; f.x = a.p.x; f.y = a.p.y; f.z = a.p.z + 14; f.extra = std::min(1.0f, a.burn); put(f); }
    }
    for (const OCart &c : w->carts) { if (!c.active) continue; PGDraw d{}; d.kind = PG_CAR; d.variant = c.variant; d.x = c.p.x; d.y = c.p.y; d.z = c.p.z; d.yaw = c.yaw; d.extra = c.speed;
        d.time = std::fmod(std::fabs(c.s) / 120.0f, 10000.0f); put(d); }                    // the horse's step follows the distance it has gone
    for (const OProp &p : w->props) { PGDraw d{}; d.kind = PG_PROP; d.variant = p.variant; d.x = p.p.x; d.y = p.p.y; d.z = p.p.z; d.yaw = p.yaw; put(d);
        if (p.burn > 0) { PGDraw f{}; f.kind = PG_FIRE; f.variant = 1; f.x = p.p.x; f.y = p.p.y; f.z = p.p.z + p.height * 0.6f; f.extra = std::min(1.0f, p.burn / 3); put(f); } }
    for (const OBolt &b : w->bolts) { PGDraw d{}; d.kind = PG_TRACER; d.x = b.a.x; d.y = b.a.y; d.z = b.a.z; d.ex = b.b.x; d.ey = b.b.y; d.ez = b.b.z; d.extra = b.age; put(d); }
    for (const OMark &m : w->marks) { PGDraw d{}; d.kind = PG_IMPACT; d.variant = m.kind; d.x = m.p.x; d.y = m.p.y; d.z = m.p.z; d.ex = m.n.x; d.ey = m.n.y; d.ez = m.n.z; d.extra = m.age; put(d); }
    for (const OFlash &f : w->flashes) { PGDraw d{}; d.kind = f.kind == 0 ? PG_SLASH : (f.kind == 1 || f.kind == 3) ? PG_BLAST : PG_FIRE; d.variant = f.kind == 2 ? 2 : f.kind == 4 ? 3 : f.kind == 3 ? 1 : 0; d.x = f.p.x; d.y = f.p.y; d.z = f.p.z; d.yaw = f.yaw; d.time = f.age; d.extra = 1; put(d); }
    return n;
}
int32_t ow_events(OWWorld *w, OWEvent *out, int32_t capacity, int64_t *seq) {
    if (!w || !out || !seq) return 0; int32_t n = 0;
    for (const OEv &e : w->events) if (e.seq > *seq && n < capacity) { out[n++] = e.e; *seq = e.seq; }
    return n;
}
void ow_stats(OWWorld *w, OWStats *o) {
    if (!w || !o) return; *o = OWStats{}; o->ticks = w->ticks;
    for (const OHuman &h : w->humans) if (h.active && h.state != S_DEAD) { o->active++; if (h.team == T_VILLAGER) o->villagers++; else if (h.team == T_GUARD) o->guards++; else if (h.team == T_BANDIT) o->bandits++; else o->monsters++; if (h.burn > 0) o->burning++; }
    for (const OAnimal &a : w->animals) if (a.active && a.state != S_DEAD) { o->active++; if (a.variant == A_WOLF) o->wolves++; else if (a.variant == A_DEER) o->deer++; else o->dogs++; if (a.burn > 0) o->burning++; }
    for (const OCart &c : w->carts) if (c.active) o->carts++;
    for (const OProp &p : w->props) { o->props++; if (p.burn > 0) o->burning++; }
    o->spawns = w->spawns; o->swings = w->swings; o->meleeHits = w->meleeHits; o->clashes = w->clashes; o->bolts = w->nBolts; o->igni = w->nIgni; o->aard = w->nAard; o->kills = w->kills;
    o->playerHits = w->playerHits; o->collisions = w->collisions; o->raycasts = w->grid.casts;
    o->bossHealth = w->boss.active ? w->boss.health : 0; o->bossAttacks = w->boss.attacks;
    o->lastStepMs = w->lastMs; o->meanStepMs = w->profiledSteps ? w->sumMs / double(w->profiledSteps) : 0; o->maxStepMs = w->maxMs; o->hash = w->hash();
}
int32_t ow_clear(OWWorld *w, float x, float y, float z, float dx, float dy, float dz, float maxT) {
    if (!w) return 1; V3 d = norm(V3(dx, dy, dz)); return w->grid.cast(V3(x, y, z), d, maxT, nullptr) >= INF ? 1 : 0;
}
void ow_destroy(OWWorld *w) { delete w; }
}

// OWS1: portable little-endian fields, never a dump of native struct padding.
// FNV checks detect accidental corruption/world mismatch; they are NOT authentication.
// Untrusted contents are still bounded and validated before any live state changes.
namespace {
constexpr size_t OW_CHECKPOINT_LIMIT = 2 * 1024 * 1024;
constexpr uint32_t OW_CHECKPOINT_REVISION = 1; // bump for rule or state-layout changes
uint64_t owDigest(const uint8_t *p, size_t n) {
    uint64_t h = 14695981039346656037ull;
    for (size_t i = 0; i < n; ++i) { h ^= p[i]; h *= 1099511628211ull; }
    return h;
}
void owRequire(bool yes, const char *why) { if (!yes) throw std::runtime_error(why); }
struct OWCodec {
    std::vector<uint8_t> bytes; const uint8_t *in = nullptr; size_t size = 0, pos = 0; bool reading = false;
    OWCodec() = default;
    OWCodec(const uint8_t *p, size_t n): in(p), size(n), reading(true) {}
    void u(uint64_t &v, int n) {
        if (reading) {
            owRequire(size - pos >= size_t(n), "checkpoint truncated"); v = 0;
            for (int k = 0; k < n; ++k) v |= uint64_t(in[pos++]) << (k * 8);
        } else {
            owRequire(bytes.size() + n <= OW_CHECKPOINT_LIMIT, "checkpoint too large");
            for (int k = 0; k < n; ++k) bytes.push_back(uint8_t(v >> (k * 8)));
        }
    }
    void i(int &v, int lo, int hi) {
        uint64_t q = uint32_t(v); u(q, 4);
        if (reading) { uint32_t b = uint32_t(q); int32_t s; std::memcpy(&s, &b, 4); v = s; }
        owRequire(v >= lo && v <= hi, "checkpoint integer/reference out of range");
    }
    void f(float &v, float lo = -1e9f, float hi = 1e9f) {
        uint32_t b; std::memcpy(&b, &v, 4); uint64_t q = b; u(q, 4);
        if (reading) { b = uint32_t(q); std::memcpy(&v, &b, 4); }
        owRequire(std::isfinite(v) && v >= lo && v <= hi, "checkpoint nonfinite/out-of-range float");
    }
    void angle(float &v) { f(v, -1e6f, 1e6f); }
    void b(bool &v) { uint64_t q = v ? 1 : 0; u(q, 1); owRequire(q <= 1, "checkpoint invalid bool"); if (reading) v = q != 0; }
    void count(int64_t &v) { uint64_t q = uint64_t(v); u(q, 8); owRequire(q <= 1000000000000ull, "checkpoint counter out of range"); if (reading) v = int64_t(q); }
    void vec(V3 &v, float limit = 1e7f) { f(v.x, -limit, limit); f(v.y, -limit, limit); f(v.z, -limit, limit); }
    template<class T, class F> void list(std::vector<T> &v, size_t maximum, F each, int exact = -1) {
        uint64_t n = v.size(); u(n, 4);
        owRequire(n <= maximum && (exact < 0 || n == uint64_t(exact)), "checkpoint population/length mismatch");
        if (reading) { owRequire(n <= size - pos, "checkpoint truncated list"); v.resize(size_t(n)); }
        for (auto &x : v) each(x);
    }
};
uint64_t checkpointIdentity(const OWConfig &c) {
    // Stream the configuration into a stable fingerprint while input pointers
    // are alive. OWConfig's borrowed pointers are not accessed after create().
    uint64_t h = 14695981039346656037ull;
    auto word = [&](uint32_t b) { for (int i=0;i<4;i++) { h ^= uint8_t(b>>(8*i)); h *= 1099511628211ull; } };
    auto f = [&](float x) { uint32_t b; std::memcpy(&b,&x,4); word(b); };
    for (int x : {c.triangleCount,c.hnx,c.hny,c.obstacleCount,c.boxCount,c.roadCount,c.townFrom,c.townTo,c.humans,c.animals,c.carts,c.props}) word(uint32_t(x));
    word(c.seed);
    for (float x : {c.hox,c.hoy,c.hstep,c.waterLevel,c.swampX,c.swampY,c.swampR,c.campX,c.campY,c.merchantX,c.merchantY,c.merchantYaw,c.spawnX,c.spawnY,c.bossX,c.bossY}) f(x);
    auto array = [&](const float *p,size_t n) { for (size_t i=0;i<n;++i) f(p[i]); };
    array(c.triangles,size_t(c.triangleCount)*9); array(c.height,size_t(c.hnx)*c.hny);
    array(c.obstacles,size_t(c.obstacleCount)*3); array(c.boxes,size_t(c.boxCount)*6); array(c.road,size_t(c.roadCount)*3);
    return h;
}
void owStateFields(OWCodec &a, OWState &s, const OWWorld &w) {
    a.u(s.rng.s,8); owRequire(s.rng.s != 0,"checkpoint random state is zero");
    for (int64_t *v : {&s.seq,&s.ticks,&s.spawns,&s.swings,&s.meleeHits,&s.clashes,&s.nBolts,&s.nIgni,&s.nAard,&s.kills,&s.playerHits,&s.collisions}) a.count(*v);
    a.f(s.player.eyeX,-1e7f,1e7f); a.f(s.player.eyeY,-1e7f,1e7f); a.f(s.player.eyeZ,-1e7f,1e7f); a.angle(s.player.yawDeg);
    a.f(s.player.dayHours,0,24); owRequire(s.player.dayHours<24,"checkpoint invalid day"); a.i(s.player.onFoot,0,2);
    a.vec(s.pp); a.vec(s.pv,1.2e9f); a.vec(s.prevP); a.b(s.havePlayer); a.angle(s.fwdYaw);
    a.f(s.pBoltCD); a.f(s.pAardCD); a.f(s.pIgniCD); a.f(s.pSwordCD);
    int nh=int(w.humans.size()), na=int(w.animals.size());
    auto state = [&](int &v) { a.i(v,0,6); owRequire(v!=5,"checkpoint invalid actor state"); };
    a.list(s.humans,4096,[&](OHuman &h) {
        a.vec(h.p); a.vec(h.v); a.vec(h.target); a.vec(h.home); a.vec(h.knock); a.angle(h.yaw);
        for (float *v : {&h.health,&h.timer,&h.clipTime,&h.think,&h.strikeCD,&h.strike,&h.deadTime,&h.burn,&h.stagger,&h.boltCD}) a.f(*v);
        a.angle(h.roll); a.i(h.team,0,3); state(h.state); a.i(h.enemyKind,0,2);
        a.i(h.enemy,-1,h.enemyKind==0?nh-1:h.enemyKind==1?na-1:0);
        a.i(h.clip,0,4); a.i(h.variant,0,5); a.i(h.roadIdx,0,w.cfg.roadCount-1); a.i(h.roadDir,-1,1); owRequire(h.roadDir!=0,"checkpoint road direction");
        a.b(h.active); a.b(h.fixed); a.b(h.crossbow); a.b(h.camp); a.b(h.screamed);
    },nh);
    a.list(s.animals,4096,[&](OAnimal &x) {
        a.vec(x.p); a.vec(x.v); a.vec(x.target); a.vec(x.knock); a.angle(x.yaw);
        for (float *v : {&x.health,&x.timer,&x.clipTime,&x.deadTime,&x.biteCD,&x.burn,&x.stagger,&x.think}) a.f(*v);
        a.i(x.leader,-1,na-1); state(x.state); a.i(x.clip,0,4); a.i(x.variant,0,2); a.i(x.prey,-1,nh-1); a.b(x.active); a.b(x.preyPlayer);
        // A follower may enter FIGHT with think==0 and choose its prey next tick.
        owRequire(x.variant!=A_WOLF || x.state!=S_FIGHT || x.prey>=0 || x.preyPlayer || x.think<=DT,"checkpoint missing prey");
    },na);
    a.list(s.carts,4096,[&](OCart &x) { a.f(x.s); a.f(x.speed,0,10000); a.f(x.target,0,10000); a.i(x.dir,-1,1); owRequire(x.dir!=0,"checkpoint cart direction"); a.i(x.variant,0,1); a.vec(x.p); a.angle(x.yaw); a.b(x.active); },int(w.carts.size()));
    a.list(s.props,4096,[&](OProp &x) { a.vec(x.p); a.vec(x.v); a.angle(x.yaw); a.f(x.spin); a.f(x.radius,0.01f,10000); a.f(x.height,0.01f,10000); a.f(x.burn); a.i(x.variant,0,2); },int(w.props.size()));
    a.list(s.flashes,4096,[&](OFlash &x) { a.vec(x.p); a.angle(x.yaw); a.f(x.age,0,2); a.i(x.kind,0,4); });
    a.list(s.bolts,4096,[&](OBolt &x) { a.vec(x.a); a.vec(x.b); a.f(x.age,0,1); });
    a.list(s.marks,4096,[&](OMark &x) { a.vec(x.p); a.vec(x.n); a.f(x.age,0,1); a.i(x.kind,0,3); });
    int64_t previous=0;
    a.list(s.events,512,[&](OEv &x) { a.count(x.seq); owRequire(x.seq>previous && x.seq<=s.seq,"checkpoint unordered events"); previous=x.seq; a.i(x.e.type,OW_SWING,OW_BARK); a.f(x.e.x,-1e7f,1e7f); a.f(x.e.y,-1e7f,1e7f); a.f(x.e.z,-1e7f,1e7f); });
    a.list(s.danger,40,[&](V3 &x) { a.vec(x); }); a.list(s.dangerNow,40,[&](V3 &x) { a.vec(x); });
    auto &b=s.boss; a.vec(b.p); a.angle(b.yaw); a.f(b.health); a.f(b.cd); a.f(b.attackAge); a.f(b.deadTime); a.f(b.clipTime); a.i(b.attack,0,2); a.i(b.attacks,0,1000000000); a.b(b.active); a.b(b.dead);
}
std::vector<uint8_t> owEncode(OWWorld *w) {
    owRequire(w!=nullptr,"checkpoint missing world");
    OWCodec a; uint64_t magic=0x3153574f, rev=OW_CHECKPOINT_REVISION, key=w->checkpointWorld;
    a.u(magic,4); a.u(rev,4); a.u(key,8); owStateFields(a,*w,*w);
    uint64_t checksum=owDigest(a.bytes.data(),a.bytes.size()); a.u(checksum,8); return std::move(a.bytes);
}
} // namespace
extern "C" {
int32_t ow_checkpoint_size(OWWorld *w) {
    lastError.clear(); try { return int32_t(owEncode(w).size()); } catch (const std::exception &e) { lastError=e.what(); return -1; }
}
int32_t ow_checkpoint_write(OWWorld *w,uint8_t *out,int32_t capacity) {
    lastError.clear(); try {
        auto bytes=owEncode(w); owRequire(out && capacity>=0 && size_t(capacity)>=bytes.size(),"checkpoint output too small");
        std::memcpy(out,bytes.data(),bytes.size()); return int32_t(bytes.size());
    } catch (const std::exception &e) { lastError=e.what(); return -1; }
}
int32_t ow_checkpoint_restore(OWWorld *w,const uint8_t *data,int32_t size) {
    lastError.clear(); try {
        owRequire(w && data && size>=32 && size_t(size)<=OW_CHECKPOINT_LIMIT,"checkpoint missing/oversized input");
        OWCodec tail(data+size-8,8); uint64_t checksum=0; tail.u(checksum,8);
        owRequire(checksum==owDigest(data,size_t(size)-8),"checkpoint checksum mismatch");
        OWCodec a(data,size_t(size)-8); uint64_t magic=0,rev=0,key=0; a.u(magic,4); a.u(rev,4); a.u(key,8);
        owRequire(magic==0x3153574f && rev==OW_CHECKPOINT_REVISION,"checkpoint unsupported format/rules revision");
        owRequire(key==w->checkpointWorld,"checkpoint world/configuration mismatch");
        OWState candidate; owStateFields(a,candidate,*w); owRequire(a.pos==a.size,"checkpoint trailing bytes");
        static_cast<OWState &>(*w)=std::move(candidate); // commit only after every check
        w->lastMs=w->sumMs=w->maxMs=0; w->profiledSteps=0; w->grid.casts=0;
        return 0;
    } catch (const std::exception &e) { lastError=e.what(); return -1; }
}
int64_t ow_event_sequence(OWWorld *w) { return w?w->seq:0; }
}
