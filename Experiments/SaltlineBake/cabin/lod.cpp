// SALTLINE lod.py: fewer triangles for the live car (25 December 2026). g++ -O3 -march=native -fopenmp -shared -fPIC lod.cpp -o lod.so
// thin():  corners are taken away, none is moved and none is made: what is left is a shorter list of triangles over the very same corners (car3.bin stays as it is; the arms' frames hold too).
//          Every corner that went is kept in mind, and so long as one of them would lie further than `eps` from the new surface, or its normal or its light would be off by more than allowed, the step is not taken.
//          Edges of holes, of materials and of sharp folds are kept as lines: they may only be thinned along themselves, by the same measure.
// see():   which triangles a camera sees (a depth picture; glass is left out: it hides nothing).
#include <array>
#include <vector>
#include <queue>
#include <cmath>
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <map>
#include <unordered_map>
using namespace std; typedef float F;
struct V { F x, y, z; V operator+(V o) const { return {x + o.x, y + o.y, z + o.z}; } V operator-(V o) const { return {x - o.x, y - o.y, z - o.z}; } V operator*(F s) const { return {x * s, y * s, z * s}; } };
static inline F dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; } static inline V cross(V a, V b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; } static inline F len(V a) { return sqrtf(dot(a, a)); }
// nearest point of a triangle: gives the weights
static F nearest(V p, V a, V b, V c, F *w) {
    V ab = b - a, ac = c - a, ap = p - a; F d1 = dot(ab, ap), d2 = dot(ac, ap); if (d1 <= 0 && d2 <= 0) { w[0] = 1; w[1] = w[2] = 0; return len(ap); }
    V bp = p - b; F d3 = dot(ab, bp), d4 = dot(ac, bp); if (d3 >= 0 && d4 <= d3) { w[1] = 1; w[0] = w[2] = 0; return len(bp); }
    F vc = d1 * d4 - d3 * d2; if (vc <= 0 && d1 >= 0 && d3 <= 0) { F v = d1 / max(d1 - d3, 1e-20f); w[0] = 1 - v; w[1] = v; w[2] = 0; return len(ap - ab * v); }
    V cp = p - c; F d5 = dot(ab, cp), d6 = dot(ac, cp); if (d6 >= 0 && d5 <= d6) { w[2] = 1; w[0] = w[1] = 0; return len(cp); }
    F vb = d5 * d2 - d1 * d6; if (vb <= 0 && d2 >= 0 && d6 <= 0) { F v = d2 / max(d2 - d6, 1e-20f); w[0] = 1 - v; w[1] = 0; w[2] = v; return len(ap - ac * v); }
    F va = d3 * d6 - d5 * d4; if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) { F v = (d4 - d3) / max((d4 - d3) + (d5 - d6), 1e-20f); w[0] = 0; w[1] = 1 - v; w[2] = v; return len(bp - (c - b) * v); }
    F s = va + vb + vc; if (s <= 1e-24f) { w[0] = 1; w[1] = w[2] = 0; return len(ap); } F v = vb / s, u = vc / s; w[0] = 1 - v - u; w[1] = v; w[2] = u; return len(ap - ab * v - ac * u);
}
static F onLine(V p, V a, V b) { V d = b - a; F q = dot(d, d), t = q > 0 ? max(0.f, min(1.f, dot(p - a, d) / q)) : 0; return len(p - a - d * t); }
struct Mesh {
    int nc, poses; const F *P; const F *N; const F *L; const int *mat; const F *eps, *turn, *shade;          // P: poses x corners x 3; per material: how far (m), how much turned (chord), how much lighter or darker (0 to 1)
    vector<int> pid; vector<vector<int>> wedges;          // a corner's place; the corners at a place
    vector<int> f, fm; vector<char> dead; vector<vector<int>> vf; vector<vector<int>> carry; unordered_map<uint64_t, vector<int>> line; unordered_map<uint64_t, int> hard; vector<int> stamp;
    static uint64_t key(int a, int b) { if (a > b) swap(a, b); return ((uint64_t)a << 32) | (uint32_t)b; }
    V at(int pose, int c) const { const F *q = P + 3 * ((size_t)pose * nc + c); return {q[0], q[1], q[2]}; } V nr(int c) const { return {N[3 * c], N[3 * c + 1], N[3 * c + 2]}; }
    int place(int fi, int k) const { return pid[f[3 * fi + k]]; }
    // u goes to v: gives the cost (1: at the limit), or a negative number; when `doit`, does it
    F go(int u, int v, bool doit) {
        vector<int> star, gone, next; for (int t : vf[u]) if (!dead[t]) { bool has = place(t, 0) == v || place(t, 1) == v || place(t, 2) == v; (has ? gone : star).push_back(t); } if (gone.empty()) return -1;
        // lines: u on a line only along it; where lines meet it stays
        int hu = 0, far = -1; { vector<int> seen; for (auto *l : {&star, &gone}) for (int t : *l) for (int k = 0; k < 3; k++) { int o = place(t, k); if (o == u || find(seen.begin(), seen.end(), o) != seen.end()) continue; seen.push_back(o); if (hard.count(key(u, o))) { hu++; if (o != v) far = o; } } }
        if (hu) { if (hu != 2 || !hard.count(key(u, v))) return -1; }
        F worst = 0; F e = 1e9; for (int t : star) e = min(e, eps[fm[t]]); for (int t : gone) e = min(e, eps[fm[t]]);
        int cu = wedges[u][0], cv = wedges[v][0];
        if (hu) { int cf = wedges[far][0]; auto a = line.find(key(u, v)), b = line.find(key(u, far)); for (int s = 0; s < poses; s++) { V p = at(s, cv), q = at(s, cf); worst = max(worst, onLine(at(s, cu), p, q) / e); if (a != line.end()) for (int c : a->second) worst = max(worst, onLine(at(s, c), p, q) / e); if (b != line.end()) for (int c : b->second) worst = max(worst, onLine(at(s, c), p, q) / e); } if (worst > 1) return -1; }
        // link: what u and v have in common are the gone faces' third corners, else a fold
        { vector<int> a, b, m; for (int t : star) for (int k = 0; k < 3; k++) a.push_back(place(t, k)); for (int t : gone) for (int k = 0; k < 3; k++) { int o = place(t, k); if (o != u && o != v) m.push_back(o); } for (int t : vf[v]) if (!dead[t]) for (int k = 0; k < 3; k++) b.push_back(place(t, k)); sort(a.begin(), a.end()); a.erase(unique(a.begin(), a.end()), a.end()); sort(b.begin(), b.end()); b.erase(unique(b.begin(), b.end()), b.end()); int n = 0; for (int x : a) if (x != u && binary_search(b.begin(), b.end(), x) && find(m.begin(), m.end(), x) == m.end()) n++; if (n) return -1; }
        // which corner of v each corner of u becomes
        next.resize(star.size()); for (size_t i = 0; i < star.size(); i++) { int t = star[i], k = 0; while (place(t, k) != u) k++; int c = f[3 * t + k], got = -1; F best = 1e9;
            for (int g : gone) { int x = -1; bool mine = false; for (int j = 0; j < 3; j++) { if (f[3 * g + j] == c) mine = true; if (place(g, j) == v) x = f[3 * g + j]; } if (mine && x >= 0) { got = x; break; } }
            if (got < 0) for (int x : wedges[v]) if (mat[x] == mat[c]) { F d = len(nr(x) - nr(c)); if (d < best) { best = d; got = x; } } if (got < 0) return -1; next[i] = got; }
        // no face turns over
        struct Tri { V a[3][3]; int c[3]; }; vector<Tri> now(star.size()); for (size_t i = 0; i < star.size(); i++) { int t = star[i]; for (int k = 0; k < 3; k++) now[i].c[k] = place(t, k) == u ? next[i] : f[3 * t + k];
            for (int s = 0; s < poses; s++) { V o[3]; for (int k = 0; k < 3; k++) { now[i].a[s][k] = at(s, now[i].c[k]); o[k] = at(s, f[3 * t + k]); } V g0 = cross(o[1] - o[0], o[2] - o[0]), g1 = cross(now[i].a[s][1] - now[i].a[s][0], now[i].a[s][2] - now[i].a[s][0]); F l0 = len(g0), l1 = len(g1); F side = max(len(now[i].a[s][1] - now[i].a[s][0]), max(len(now[i].a[s][2] - now[i].a[s][0]), len(now[i].a[s][2] - now[i].a[s][1]))); if (l1 < 0.02f * side * side && l1 < 0.5f * l0) return -1; if (l0 > 1e-10f && dot(g0, g1) < 0.6f * l0 * l1) return -1; } }
        // every corner that went, and u's own
        vector<int> all; for (auto *l : {&star, &gone}) for (int t : *l) all.insert(all.end(), carry[t].begin(), carry[t].end()); for (int c : wedges[u]) { bool used = false; for (auto *l : {&star, &gone}) for (int t : *l) for (int k = 0; k < 3; k++) used |= f[3 * t + k] == c; if (used) all.push_back(c); }
        sort(all.begin(), all.end()); all.erase(unique(all.begin(), all.end()), all.end()); vector<int> home(all.size());
        for (size_t j = 0; j < all.size(); j++) { int c = all[j]; F best = 1e9; int bi = -1; V p = at(0, c); F lim = eps[mat[c]];
            for (size_t i = 0; i < star.size(); i++) { if (fm[star[i]] != mat[c]) continue; F w[3]; const Tri &t = now[i]; F d = nearest(p, t.a[0][0], t.a[0][1], t.a[0][2], w) / lim; if (d > 1 || d >= best) continue;
                V n = nr(t.c[0]) * w[0] + nr(t.c[1]) * w[1] + nr(t.c[2]) * w[2]; n = n * (1 / (len(n) + 1e-9f)); d = max(d, len(n - nr(c)) / turn[mat[c]]); if (d > 1 || d >= best) continue;
                F q = 0; for (int k = 0; k < 4; k++) q = max(q, fabsf(L[4 * t.c[0] + k] * w[0] + L[4 * t.c[1] + k] * w[1] + L[4 * t.c[2] + k] * w[2] - L[4 * c + k])); d = max(d, q / shade[mat[c]]); if (d > 1 || d >= best) continue;
                for (int s = 1; s < poses; s++) { F x[3]; d = max(d, nearest(at(s, c), t.a[s][0], t.a[s][1], t.a[s][2], x) / lim); } if (d > 1 || d >= best) continue; best = d; bi = (int)i; }
            if (bi < 0) return -1; home[j] = bi; worst = max(worst, best); }
        F cost = worst + 1e-3f + 0.5f * len(at(0, cu) - at(0, cv));          // (short edges first)
        if (!doit) return cost;
        if (hu) { vector<int> l; auto a = line.find(key(u, v)), b = line.find(key(u, far)); if (a != line.end()) { l = a->second; line.erase(key(u, v)); } b = line.find(key(u, far)); if (b != line.end()) { l.insert(l.end(), b->second.begin(), b->second.end()); line.erase(key(u, far)); } l.push_back(cu); line[key(v, far)] = l; hard.erase(key(u, v)); hard.erase(key(u, far)); hard[key(v, far)] = 1; }
        for (int t : gone) { dead[t] = 1; carry[t].clear(); } for (size_t i = 0; i < star.size(); i++) { int t = star[i]; for (int k = 0; k < 3; k++) f[3 * t + k] = now[i].c[k]; carry[t].clear(); vf[v].push_back(t); } for (size_t j = 0; j < all.size(); j++) carry[star[home[j]]].push_back(all[j]); vf[u].clear();
        auto &l = vf[v]; l.erase(remove_if(l.begin(), l.end(), [&](int t) { return dead[t]; }), l.end()); return cost;
    }
    int run() {
        int np = (int)wedges.size(); struct H { F c; int u, v, s; bool operator<(const H &o) const { return c > o.c; } }; priority_queue<H> h; stamp.assign(np, 0);
        auto offer = [&](int u) { if (vf[u].empty()) return; vector<int> o; for (int t : vf[u]) if (!dead[t]) for (int k = 0; k < 3; k++) { int p = place(t, k); if (p != u) o.push_back(p); } sort(o.begin(), o.end()); o.erase(unique(o.begin(), o.end()), o.end()); F best = 1e9; int bv = -1; for (int v : o) { F c = go(u, v, false); if (c >= 0 && c < best) { best = c; bv = v; } } if (bv >= 0) h.push({best, u, bv, stamp[u]}); };
        for (int u = 0; u < np; u++) offer(u); int left = 0; for (char d : dead) left += !d;
        while (!h.empty()) { H e = h.top(); h.pop(); if (e.s != stamp[e.u] || vf[e.u].empty()) continue; vector<int> near; for (int t : vf[e.u]) if (!dead[t]) for (int k = 0; k < 3; k++) near.push_back(place(t, k)); F c = go(e.u, e.v, true); if (c < 0) { stamp[e.u]++; offer(e.u); continue; }
            for (int t : vf[e.v]) for (int k = 0; k < 3; k++) near.push_back(place(t, k)); sort(near.begin(), near.end()); near.erase(unique(near.begin(), near.end()), near.end()); for (int u : near) if (u != e.u && !vf[u].empty()) { stamp[u]++; offer(u); } stamp[e.u]++; }
        left = 0; for (char d : dead) left += !d; return left;
    }
};
// one group of triangles that goes as one (T: n x 3 corners); gives how many are left, in T
extern "C" int thin(int nc, int poses, const F *P, const F *N, const F *L, const int *mat, const F *eps, const F *turn, const F *shade, F fold, int n, int *T) {
    Mesh m; m.nc = nc; m.poses = poses; m.P = P; m.N = N; m.L = L; m.mat = mat; m.eps = eps; m.turn = turn; m.shade = shade; m.pid.assign(nc, -1); map<array<int, 3>, int> where;
    for (int i = 0; i < 3 * n; i++) { int c = T[i]; if (m.pid[c] >= 0) continue; array<int, 3> k = {(int)lrintf(P[3 * c] * 1e4f), (int)lrintf(P[3 * c + 1] * 1e4f), (int)lrintf(P[3 * c + 2] * 1e4f)}; auto it = where.find(k); int id; if (it == where.end()) { id = (int)m.wedges.size(); where[k] = id; m.wedges.push_back({}); } else id = it->second; m.pid[c] = id; m.wedges[id].push_back(c); }
    m.f.assign(T, T + 3 * n); m.fm.resize(n); m.dead.assign(n, 0); m.carry.resize(n); m.vf.resize(m.wedges.size()); struct E { int n, m, a, b; bool hard; }; unordered_map<uint64_t, E> ed;
    for (int t = 0; t < n; t++) { m.fm[t] = mat[T[3 * t]]; int p[3] = {m.pid[T[3 * t]], m.pid[T[3 * t + 1]], m.pid[T[3 * t + 2]]}; if (p[0] == p[1] || p[1] == p[2] || p[0] == p[2]) { m.dead[t] = 1; continue; }
        for (int k = 0; k < 3; k++) { m.vf[p[k]].push_back(t); int a = T[3 * t + k], b = T[3 * t + (k + 1) % 3]; if (m.pid[a] > m.pid[b]) swap(a, b); auto &e = ed[Mesh::key(m.pid[a], m.pid[b])]; if (!e.n) e = {1, m.fm[t], a, b, false}; else { e.n++; if (e.m != m.fm[t] || e.n > 2 || len(m.nr(e.a) - m.nr(a)) > fold || len(m.nr(e.b) - m.nr(b)) > fold) e.hard = true; } } }
    for (auto &e : ed) if (e.second.n != 2 || e.second.hard) m.hard[e.first] = 1; m.run(); int k = 0; for (int t = 0; t < n; t++) if (!m.dead[t]) { for (int j = 0; j < 3; j++) T[3 * k + j] = m.f[3 * t + j]; k++; } return k;
}
// c: eye, right (over tan), down (over tan), ahead; a picture w x h; hidden: triangles that hide nothing and are not asked for. id: the nearest triangle at each place, z its depth (1 / metres)
extern "C" void draw(int n, const F *P, const int *T, const uint8_t *skip, const F *c, int w, int h, int *id, F *z) {
    for (int i = 0; i < w * h; i++) { id[i] = -1; z[i] = 0; } V e = {c[0], c[1], c[2]}, r = {c[3], c[4], c[5]}, d = {c[6], c[7], c[8]}, f = {c[9], c[10], c[11]};
    for (int t = 0; t < n; t++) { if (skip[t]) continue; F x[3], y[3], q[3]; bool out = false; for (int k = 0; k < 3; k++) { const F *p = P + 3 * T[3 * t + k]; V v = V{p[0], p[1], p[2]} - e; F s = dot(v, f); if (s < 0.05f) { out = true; break; } q[k] = 1 / s; x[k] = (dot(v, r) * q[k] + 1) * .5f * w; y[k] = (dot(v, d) * q[k] + 1) * .5f * h; } if (out) continue;
        F a = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]); if (fabsf(a) < 1e-9f) continue; int x0 = max(0, (int)ceilf(min(x[0], min(x[1], x[2])) - .5f)), x1 = min(w - 1, (int)floorf(max(x[0], max(x[1], x[2])) - .5f)), y0 = max(0, (int)ceilf(min(y[0], min(y[1], y[2])) - .5f)), y1 = min(h - 1, (int)floorf(max(y[0], max(y[1], y[2])) - .5f)); F i = 1 / a;
        for (int Y = y0; Y <= y1; Y++) for (int X = x0; X <= x1; X++) { F px = X + .5f, py = Y + .5f; F b = ((px - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (py - y[0])) * i, g = ((x[1] - x[0]) * (py - y[0]) - (px - x[0]) * (y[1] - y[0])) * i, u = 1 - b - g; if (b < 0 || g < 0 || u < 0) continue; F s = u * q[0] + b * q[1] + g * q[2]; int o = Y * w + X; if (s > z[o]) { z[o] = s; id[o] = t; } } }
}
