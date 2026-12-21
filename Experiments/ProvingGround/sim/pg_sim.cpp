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
