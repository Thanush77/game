// SALTLINE bake, step 1: export one stretch of the course as plain geometry for the path tracer.
// node export_section.mjs S0 S1 OUT_DIR
// Uses the game's own world (Experiments/SaltlineGame/game/world.js), so the baked world lines up with what HALLOW drives on.
// Map axes: x east, y north, z up (metres). Blender uses the same axes.
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url));
const W0 = await import(path.join(here, '../SaltlineGame/game/world.js'));
let GROUND_MOD = null;      // (23 December) the land between the road and the sea, reshaped for this kilometre: see "the sea side" below
const W = { ...W0, ground: (g, x, y) => (GROUND_MOD ? GROUND_MOD(g, x, y) : W0.ground(g, x, y)) };

const [s0a, s1a, out] = process.argv.slice(2);
const S0 = +s0a, S1 = +s1a, MARGIN = 80, HALF = 150, STEP = process.env.AREA === '1' ? 2.0 : 1.0;
fs.mkdirSync(out, { recursive: true });
const road = W.buildRoad(), grids = W.buildGrids(road);
const a = Math.max(0, S0 - MARGIN), b = Math.min(road.n - 1, S1 + MARGIN);

// ---- the sea side (23 December). The game's world leaves a terrace 1 to 4 m below the road between the rail and the sea, 30 to
// 55 m wide, ending in a low scarp at the water: from a car the eye skims over it and the shore itself is never seen (the beach,
// the surf, the shallows, anything standing there). A coast road cut into a slope is not like that: behind the rail the ground
// falls away, and the driver looks down on the beach and the water's edge. So on this kilometre the land between the road and
// the sea is: flat for a stride behind the rail (wider where something stands: the stall, the shed, the road gang's store, the
// bench), then a bank falling 1 in 2, then a beach rising gently from the waterline, which stays where the world has it.
// Only ground no wheel touches is changed; the road, its bed and the hill side are the world's own.
if ((S0 >= 5300 && S1 <= 6500) || process.env.KM === '1') {
  const TERR = [[5436, 5462, 3.4], [5546, 5576, 14], [5680, 5704, 6], [5798, 5854, 17], [6180, 6200, 4.5], [6252, 6272, 3.6], [6320, 6342, 4.5]];      // [from metre, to metre, metres of extra flat ground]
  const sst = (e0, e1, v) => { const t = Math.max(0, Math.min(1, (v - e0) / (e1 - e0))); return t * t * (3 - 2 * t); };
  const lo = Math.max(0, a - 160), hi = Math.min(road.n - 1, b + 160);
  GROUND_MOD = (g, x, y) => {
    const z0 = W0.ground(g, x, y);
    let bi = lo, bd = 1e18;
    for (let i = lo; i <= hi; i += 4) { const dx = x - road.x[i], dy = y - road.y[i], dd = dx * dx + dy * dy; if (dd < bd) { bd = dd; bi = i; } }
    for (let i = Math.max(lo, bi - 4); i <= Math.min(hi, bi + 4); i++) { const dx = x - road.x[i], dy = y - road.y[i], dd = dx * dx + dy * dy; if (dd < bd) { bd = dd; bi = i; } }
    const d = (x - road.x[bi]) * -road.ty[bi] + (y - road.y[bi]) * road.tx[bi];      // metres to the left of the road's middle: the sea's side
    if (d < 6.0) return z0;
    const dc = W.coastDist(x, y), m = bi + (x - road.x[bi]) * road.tx[bi] + (y - road.y[bi]) * road.ty[bi];
    let flat = 6.9; for (const [m0, m1, w] of TERR) flat += w * sst(m0 - 12, m0, m) * (1 - sst(m1, m1 + 12, m));
    const und = 0.16 * Math.sin(x / 7.3 + y / 11.1) * Math.sin(y / 5.7 - x / 13.3) + 0.07 * Math.sin(x / 2.1 + 1.0) * Math.sin(y / 2.7);
    if (dc <= 0) return Math.max(z0, dc * 0.15 - 0.02);                               // the sea bed shelves gently from the waterline
    const top = road.z[bi] - 0.25, beach = Math.min(2.4, 0.05 * dc + 0.0009 * dc * dc) + und * sst(2, 10, dc);
    if (d <= flat) return top + und * 0.25 * sst(6.0, 7.5, d);
    const bank = top - (d - flat) / (1.9 + 0.35 * Math.sin(m / 37)) + und * sst(0, 3, d - flat);
    return Math.max(bank, beach);
  };
}

// ---- terrain: a grid over the box around this stretch, road corridor included
let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
for (let i = a; i <= b; i++) { x0 = Math.min(x0, road.x[i]); x1 = Math.max(x1, road.x[i]); y0 = Math.min(y0, road.y[i]); y1 = Math.max(y1, road.y[i]); }
x0 = Math.floor(x0 - HALF); x1 = Math.ceil(x1 + HALF); y0 = Math.floor(y0 - HALF); y1 = Math.ceil(y1 + HALF);
const nx = Math.round((x1 - x0) / STEP) + 1, ny = Math.round((y1 - y0) / STEP) + 1;
let obj = ['o terrain'];
for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { const x = x0 + i * STEP, y = y0 + j * STEP; obj.push(`v ${x.toFixed(2)} ${y.toFixed(2)} ${W.ground(grids, x, y).toFixed(3)}`); }
for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) obj.push(`vt ${(i / (nx - 1)).toFixed(5)} ${(j / (ny - 1)).toFixed(5)}`);
for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
  const p = j * nx + i + 1, q = p + 1, r = p + nx, t = r + 1;
  obj.push(`f ${p}/${p} ${q}/${q} ${t}/${t}`, `f ${p}/${p} ${t}/${t} ${r}/${r}`);
}
fs.writeFileSync(path.join(out, 'terrain.obj'), obj.join('\n'));

// ---- road: asphalt to 4.0 m each side, gravel shoulder to 5.3 m; uv u = metres across, v = metres along
obj = ['o road']; const prof = [-5.3, -4.0, -3.6, 0, 3.6, 4.0, 5.3]; let nv = 0;
for (let i = a; i <= b; i++) {
  const lx = -road.ty[i], ly = road.tx[i];   // left of travel
  for (const o of prof) { obj.push(`v ${(road.x[i] + lx * o).toFixed(3)} ${(road.y[i] + ly * o).toFixed(3)} ${(road.z[i] - (Math.abs(o) > 4.05 ? 0.06 : 0)).toFixed(3)}`); obj.push(`vt ${o.toFixed(2)} ${i.toFixed(1)}`); nv++; }
}
const P = prof.length;
for (let k = 0; k < b - a; k++) for (let c = 0; c < P - 1; c++) {
  const p = k * P + c + 1, q = p + 1, r = p + P, t = r + 1;
  obj.push(`f ${p}/${p} ${t}/${t} ${q}/${q}`, `f ${p}/${p} ${r}/${r} ${t}/${t}`);
}
fs.writeFileSync(path.join(out, 'road.obj'), obj.join('\n'));

// ---- guardrails (coast road, both sides): a W-beam strip and a post every 4 m
// (23 December) where people pull off the road the rail stops: a lay-by at the stall, and a length where concrete barriers stand in
// for a rail that was hit (sea side). parts/p41_life.py builds what stands there.
const RAILGAP = [[5441, 5459], [5813, 5839], [6127, 6139]];
const inGap = (i, side) => side === 1 && RAILGAP.some(g => i >= g[0] && i < g[1]);
obj = ['o rail']; let vi = 0;
// A real W-beam's section: two rounded ridges toward the road with a valley between, 31 cm tall, 8 cm deep (the earlier five-point
// strip bulged away from the road and read as a flat board from the side).
const beam = [[0, 0.53], [-0.035, 0.552], [-0.08, 0.588], [-0.08, 0.626], [-0.022, 0.67], [0, 0.685], [-0.022, 0.7], [-0.08, 0.744], [-0.08, 0.782], [-0.035, 0.818], [0, 0.84]];
for (const side of [1, -1]) {
  const start = vi;
  for (let i = a; i <= b; i++) {
    const lx = -road.ty[i] * side, ly = road.tx[i] * side;
    for (let c = 0; c < beam.length; c++) { const [o, h] = beam[c]; obj.push(`v ${(road.x[i] + lx * (5.5 + o)).toFixed(3)} ${(road.y[i] + ly * (5.5 + o)).toFixed(3)} ${(road.z[i] - 0.1 + h).toFixed(3)}`);
      obj.push(`vt ${((i - a) / 4).toFixed(4)} ${(c / (beam.length - 1)).toFixed(3)}`); vi++; }      /* its picture: one length of beam (4 m, post to post) across u, the beam's height across v */
  }
  const B = beam.length;
  for (let k = 0; k < b - a; k++) for (let c = 0; c < B - 1; c++) { if (inGap(a + k, side)) continue; const p = start + k * B + c + 1, q = p + 1, r = p + B, t = r + 1; obj.push(`f ${p}/${p} ${r}/${r} ${q}/${q}`, `f ${q}/${q} ${r}/${r} ${t}/${t}`); }
}
fs.writeFileSync(path.join(out, 'rail.obj'), obj.join('\n'));
const posts = [];
for (const side of [1, -1]) for (let i = a; i <= b; i += 4) { if (inGap(i, side) && i > RAILGAP.find(g => i >= g[0] && i < g[1])[0]) continue; const lx = -road.ty[i] * side, ly = road.tx[i] * side; posts.push([road.x[i] + lx * 5.62, road.y[i] + ly * 5.62, road.z[i] - 0.1, Math.atan2(road.ty[i], road.tx[i])]); }

// cat's-eye studs every 12 m on the centre line and the edge lines
const studs = [];
for (let i = a; i <= b; i += 12) for (const o of [0, 3.63, -3.63]) { const lx = -road.ty[i], ly = road.tx[i]; studs.push([road.x[i] + lx * o, road.y[i] + ly * o, road.z[i], Math.atan2(road.ty[i], road.tx[i])]); }
// ---- scatter: scanned plants and rocks, the same rules as the game, denser
let seed = 9001; const rng = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
const items = [], plants = [];
const add = (m, x, y, s) => items.push({ m, x: +x.toFixed(2), y: +y.toFixed(2), z: +(W.ground(grids, x, y) - 0.05 * s).toFixed(3), s: +s.toFixed(3), r: +(rng() * 6.283).toFixed(3) });
for (let i = a; i <= b; i++) for (const side of [1, -1]) {
  const lx = -road.ty[i] * side, ly = road.tx[i] * side;
  const at = (o) => [road.x[i] + lx * o + (rng() - 0.5), road.y[i] + ly * o + (rng() - 0.5)];
  for (let k = 0; k < 3; k++) { const [x, y] = at(6.6 + rng() ** 1.5 * 40); if (W.coastDist(x, y) > 4 && rng() < 0.7) add('grass_medium_02', x, y, 1.3 + rng() * 1.4); }
  // The verge itself, from the rail's foot out (one plant of a model file stands at each place, so it takes many places to cover
  // the ground as a real verge is covered): grass thick along the rail, thinning outward, small stones lying at the rail's foot.
  if (process.env.SPARSE_VERGE !== '1') {
    for (let k = 0; k < 22; k++) { const [x, y] = at(5.9 + rng() ** 1.6 * 5.5); if (W.coastDist(x, y) > 3 && rng() < 0.92) add(rng() < 0.6 ? 'grass_medium_02' : 'grass_medium_01', x, y, 1.4 + rng() * 1.9); }
    if (rng() < 0.3) { const [x, y] = at(6.2 + rng() * 5); if (W.coastDist(x, y) > 4) add(rng() < 0.6 ? 'fern_02' : 'shrub_04', x, y, 0.7 + rng() * 0.9); }
    for (let k = 0; k < 4; k++) { const [x, y] = at(12 + rng() ** 1.3 * 30); if (W.coastDist(x, y) > 4 && rng() < 0.8) add('grass_medium_02', x, y, 1.2 + rng() * 1.5); }
    if (rng() < 0.5) { const [x, y] = at(5.75 + rng() * 2.2); add('rock_07', x, y, 0.03 + rng() ** 2 * 0.09); }
  }
  if (rng() < 0.45) { const [x, y] = at(8 + rng() * 45); if (W.coastDist(x, y) > 5) add(['fern_02', 'shrub_03', 'shrub_04', 'calathea_orbifolia_01', 'fern_02'][Math.floor(rng() * 5)], x, y, 1.1 + rng() * 1.3); }      // (lush kinds by the road: the dry twig shrub and the dark bush read as dead)
  if (rng() < 0.22) { const [x, y] = at(6.2 + rng() * 15); add(rng() < 0.8 ? 'rock_07' : 'boulder_01', x, y, 0.15 + rng() ** 2 * 1.2); }
  if (rng() < 0.12) { for (let o = 10; o < 110; o += 3) { const [x, y] = at(o); const dc = W.coastDist(x, y); if (dc < 9 && dc > -14) { add(rng() < 0.5 ? 'coast_rocks_01' : 'coast_rocks_02', x, y, 0.6 + rng() * 0.9); break; } } }
  // which side of the road this is: the hillside (inland) or the sea
  const dcS = W.coastDist(road.x[i] + lx * 20, road.y[i] + ly * 20), dcO = W.coastDist(road.x[i] - lx * 20, road.y[i] - ly * 20);
  const inland = dcS > dcO && dcS > 14;
  // forest far up the hillside: broadleaf island trees (no firs on a tropical coast)
  const TREES = ['island_tree_01', 'island_tree_02', 'island_tree_03', 'island_tree_02', 'tree_small_02'];
  const treeScale = (t) => t === 'island_tree_01' ? 1.1 + rng() * 0.9 : t === 'island_tree_02' ? 1.7 + rng() * 1.5 : t === 'island_tree_03' ? 2.0 + rng() * 1.5 : 1.5 + rng() * 1.7;
  for (let k = 0; k < 3; k++) { const [x, y] = at(45 + rng() ** 1.3 * 110); const dc = W.coastDist(x, y); if (dc > 60 && dc < 1e8) { const t = TREES[Math.floor(rng() * 5)]; add(t, x, y, treeScale(t) * 0.8); } }
  // the jungle wall on the hillside: from just behind the rail up the slope, in layers (as in the target frame):
  // big-leaved plants and ferns at the rail, shrubs and young trees behind them, tall trees above, rock breaking through
  if (inland) {
    if (rng() < 0.14) { const [x, y] = at(6.6 + rng() ** 1.5 * 8); add('calathea_orbifolia_01', x, y, 2.2 + rng() * 1.8); }
    if (rng() < 0.1) { const [x, y] = at(6.6 + rng() ** 1.5 * 9); add('anthurium_botany_01', x, y, 2.0 + rng() * 1.6); }
    // real geometry (parts/p36_plants.py): banana plants standing over the rail, clumps of taro at its foot
    if (rng() < 0.24) { const [x, y] = at(7.8 + rng() ** 1.3 * 11); plants.push({ k: 'banana', x: +x.toFixed(2), y: +y.toFixed(2), z: +W.ground(grids, x, y).toFixed(3), s: +(0.8 + rng() * 0.5).toFixed(2), r: +(rng() * 6.283).toFixed(3) }); }
    if (rng() < 0.46) { const [x, y] = at(6.9 + rng() ** 1.6 * 7); plants.push({ k: 'taro', x: +x.toFixed(2), y: +y.toFixed(2), z: +W.ground(grids, x, y).toFixed(3), s: +(0.8 + rng() * 0.6).toFixed(2), r: +(rng() * 6.283).toFixed(3) }); }
    if (rng() < 0.3) { const [x, y] = at(6.5 + rng() ** 1.4 * 12); add('fern_02', x, y, 1.5 + rng() * 1.6); }
    if (rng() < 0.22) { const [x, y] = at(7.5 + rng() * 14); add('anthurium_botany_01', x, y, 1.6 + rng() * 1.8); }
    if (rng() < 0.12) { const [x, y] = at(9 + rng() * 22); add('pachira_aquatica_01', x, y, 1.6 + rng() * 1.6); }
    for (let k = 0; k < 2; k++) if (rng() < 0.3) { const [x, y] = at(9.5 + rng() ** 1.2 * 36); const t = TREES[Math.floor(rng() * 5)]; add(t, x, y, treeScale(t)); }
    if (rng() < 0.14) { const [x, y] = at(10 + rng() * 24); add(rng() < 0.5 ? 'rock_face_01' : 'rock_face_02', x, y, 1.8 + rng() * 2.8); }      /* rock breaking through the jungle, as in the target frame */
  }
  // a few of them on the sea side too, where there is ground for them
  if (!inland && dcS > 9) {
    if (rng() < 0.03) { const [x, y] = at(7.8 + rng() * 6); if (W.coastDist(x, y) > 5) plants.push({ k: 'banana', x: +x.toFixed(2), y: +y.toFixed(2), z: +W.ground(grids, x, y).toFixed(3), s: +(0.7 + rng() * 0.4).toFixed(2), r: +(rng() * 6.283).toFixed(3) }); }
    if (rng() < 0.07) { const [x, y] = at(6.9 + rng() * 5); if (W.coastDist(x, y) > 4) plants.push({ k: 'taro', x: +x.toFixed(2), y: +y.toFixed(2), z: +W.ground(grids, x, y).toFixed(3), s: +(0.7 + rng() * 0.5).toFixed(2), r: +(rng() * 6.283).toFixed(3) }); }
  }
  // rocks along the waterline: the sea breaks on them
  if (rng() < 0.03) { for (let o = 6; o < 120; o += 2) { const [x, y] = at(o); const dc = W.coastDist(x, y); if (dc < 2 && dc > -6) { add('coast_line_01', x, y, 0.7 + rng() * 0.6); break; } } }
  // undergrowth band at the forest edge
  for (let k = 0; k < 5; k++) { const [x, y] = at(8 + rng() * 30); const dc = W.coastDist(x, y); if (dc > 54 && dc < 1e8) add(['shrub_01', 'shrub_02', 'shrub_03', 'shrub_04', 'fern_01', 'fern_02'][Math.floor(rng() * 6)], x, y, 1.0 + rng() * 1.6); }
  // more grass and scrub further out, so the land never looks bare
  for (let k = 0; k < 4; k++) { const [x, y] = at(10 + rng() * 120); if (W.coastDist(x, y) > 6 && rng() < 0.8) add(rng() < 0.7 ? 'grass_medium_02' : ['shrub_04', 'shrub_03', 'shrub_04', 'fern_02', 'fern_02'][Math.floor(rng() * 5)], x, y, 1.2 + rng() * 1.6); }
}
// The jungle at full height (23 December): behind the big leaves at the rail a wall of tall trees whose crowns reach out over
// the verge, young trees and thick undergrowth between, so the hillside is closed green from the ground to the sky as a real
// coastal forest is, not a slope with plants standing on it. Each place is worked out from the road metre itself (not from the
// running random numbers), so nothing already set out moves.
if (process.env.LOOK_RICH === '1' && process.env.JUNGLE !== '0') {          // (for the path-traced frames; the game's own level is built without it until the baked far view carries it)
  const hh = (i, side, k) => { const v = Math.sin(i * 12.9898 + side * 78.233 + k * 37.719) * 43758.5453; return v - Math.floor(v); };
  let nj = 0;
  for (let i = a; i <= b; i++) for (const side of [1, -1]) {
    const lx = -road.ty[i] * side, ly = road.tx[i] * side, px = (o, al) => [road.x[i] + lx * o + road.tx[i] * al, road.y[i] + ly * o + road.ty[i] * al];
    const dcS = W.coastDist(road.x[i] + lx * 20, road.y[i] + ly * 20), dcO = W.coastDist(road.x[i] - lx * 20, road.y[i] - ly * 20);
    const inland = dcS > dcO && dcS > 14;
    const put = (m, o, al, sc) => { const [x, y] = px(o, al); if (W.coastDist(x, y) < 6) return; items.push({ m, x: +x.toFixed(2), y: +y.toFixed(2), z: +(W.ground(grids, x, y) - 0.05 * sc).toFixed(3), s: +sc.toFixed(3), r: +(hh(i, side, 91) * 6.283).toFixed(3) }); nj++; };
    if (inland) {
      if (hh(i, side, 1) < 0.07) put(hh(i, side, 2) < 0.5 ? 'island_tree_02' : 'island_tree_03', 10.5 + hh(i, side, 3) * 7, hh(i, side, 4) - 0.5, 2.7 + hh(i, side, 5) * 1.5);
      if (hh(i, side, 6) < 0.05) put('island_tree_03', 18 + hh(i, side, 7) * 16, hh(i, side, 8) - 0.5, 3.2 + hh(i, side, 9) * 1.8);
      if (hh(i, side, 10) < 0.11) put(hh(i, side, 11) < 0.55 ? 'pachira_aquatica_01' : 'tree_small_02', 8.6 + hh(i, side, 12) * 7, hh(i, side, 13) - 0.5, 1.9 + hh(i, side, 14) * 1.4);
      for (let k = 0; k < 2; k++) if (hh(i, side, 20 + k) < 0.34) put(['calathea_orbifolia_01', 'anthurium_botany_01', 'fern_02', 'shrub_03', 'fern_02', 'anthurium_botany_01'][Math.floor(hh(i, side, 30 + k) * 6)], 6.4 + hh(i, side, 40 + k) ** 1.4 * 6, hh(i, side, 50 + k) - 0.5, 1.4 + hh(i, side, 60 + k) * 1.3);
    } else if (dcS > 10) {
      if (hh(i, side, 70) < 0.07) put(hh(i, side, 71) < 0.6 ? 'shrub_04' : 'fern_02', 6.5 + hh(i, side, 72) * 4, hh(i, side, 73) - 0.5, 1.0 + hh(i, side, 74) * 1.0);
    }
  }
  console.log('jungle at full height: added', nj);
}
// The coast in full (23 December): more of the scanned world. Cliffs standing back on the hillside, shore rocks of several kinds
// along the waterline, weeds and small flowers at the rail's foot on both sides, roots, dead wood and bark on the ground under the
// trees, a flowering tree here and there. Placed from the road metre, like the jungle above.
if (process.env.LOOK_RICH === '1' && process.env.RICH !== '0') {
  const hh = (i, side, k) => { const v = Math.sin(i * 12.9898 + side * 78.233 + k * 37.719 + 5.31) * 43758.5453; return v - Math.floor(v); };
  const pick = (list, h) => list[Math.min(list.length - 1, Math.floor(h * list.length))];
  let nr = 0;
  for (let i = a; i <= b; i++) for (const side of [1, -1]) {
    const lx = -road.ty[i] * side, ly = road.tx[i] * side, px = (o, al) => [road.x[i] + lx * o + road.tx[i] * al, road.y[i] + ly * o + road.ty[i] * al];
    const dcS = W.coastDist(road.x[i] + lx * 20, road.y[i] + ly * 20), dcO = W.coastDist(road.x[i] - lx * 20, road.y[i] - ly * 20);
    const inland = dcS > dcO && dcS > 14;
    const put = (m, o, al, sc, minCoast = 4) => { const [x, y] = px(o, al); if (W.coastDist(x, y) < minCoast) return; items.push({ m, x: +x.toFixed(2), y: +y.toFixed(2), z: +(W.ground(grids, x, y) - 0.03 * sc).toFixed(3), s: +sc.toFixed(3), r: +(hh(i, side, 191) * 6.283).toFixed(3) }); nr++; };
    // weeds and small flowers at the rail's foot and in the first metres behind it, both sides
    for (let k = 0; k < 3; k++) if (hh(i, side, 100 + k) < 0.62) put(pick(['grass_bermuda_01', 'weed_plant_02', 'grass_bermuda_01', 'nettle_plant', 'periwinkle_plant', 'shrub_sorrel_01', 'celandine_01', 'dandelion_01', 'weed_plant_02'], hh(i, side, 110 + k)), 5.85 + hh(i, side, 120 + k) ** 1.5 * 2.6, hh(i, side, 130 + k) - 0.5, 0.9 + hh(i, side, 140 + k) * 0.9);
    if (hh(i, side, 150) < 0.06) put(pick(['rock_09', 'stone_01'], hh(i, side, 151)), 6.0 + hh(i, side, 152) * 3.5, hh(i, side, 153) - 0.5, 0.25 + hh(i, side, 154) ** 2 * 0.8);
    if (inland) {
      if (hh(i, side, 160) < 0.11) put(pick(['root_cluster_01', 'root_cluster_02', 'single_root', 'dry_branches_medium_01', 'bark_debris_01', 'bark_debris_01'], hh(i, side, 161)), 6.2 + hh(i, side, 162) * 5, hh(i, side, 163) - 0.5, 0.8 + hh(i, side, 164) * 0.8);
      if (hh(i, side, 170) < 0.028) put(pick(['dead_tree_trunk', 'dead_tree_trunk_02', 'tree_stump_01'], hh(i, side, 171)), 9.8 + hh(i, side, 172) * 6, hh(i, side, 173) - 0.5, 0.9 + hh(i, side, 174) * 0.5);
      /* (the jacaranda is left out: four of them cost 0.7 GB of the frame's 16) */ if (false && hh(i, side, 180) < 0.014) put('jacaranda_tree', 11 + hh(i, side, 181) * 10, hh(i, side, 182) - 0.5, 1.0 + hh(i, side, 183) * 0.4);
      // (Poly Haven's whole cliffs are left out for now: with them the path tracer was stopped by the runner, out of memory)
    } else {
      // the shore: rocks of several kinds from the top of the beach down to the water
      if (hh(i, side, 200) < 0.05) { for (let o = 9; o < 120; o += 3) { const [x, y] = px(o, 0); const dc = W.coastDist(x, y); if (dc < 16 && dc > 1.5) { items.push({ m: pick(['coast_land_rocks_02', 'coast_land_rocks_03', 'coast_land_rocks_04', 'coast_rocks_03', 'coast_rocks_05', 'sand_rocks_small_01', 'sand_rocks_small_01'], hh(i, side, 201)), x: +x.toFixed(2), y: +y.toFixed(2), z: +(W.ground(grids, x, y) - 0.05).toFixed(3), s: +(0.7 + hh(i, side, 202) * 0.8).toFixed(3), r: +(hh(i, side, 203) * 6.283).toFixed(3) }); nr++; break; } } }
      if (hh(i, side, 210) < 0.012) { for (let o = 9; o < 120; o += 2) { const [x, y] = px(o, 0); const dc = W.coastDist(x, y); if (dc < 2 && dc > -4) { items.push({ m: 'coast_line_02', x: +x.toFixed(2), y: +y.toFixed(2), z: +(W.ground(grids, x, y) - 0.05).toFixed(3), s: +(0.7 + hh(i, side, 212) * 0.6).toFixed(3), r: +(hh(i, side, 213) * 6.283).toFixed(3) }); nr++; break; } } }
    }
  }
  console.log('the coast in full: added', nr);
}
// What grows (23 December, the plants worker): the verge closed with low growth right up to the rail's foot, coastal scrub and
// creepers on the bank above the beach, driftwood near the water; on the hillside the forest's own layers at a person's height:
// heliconia clumps, tree ferns, trunks hung with climbers and lianas, more and bigger bananas and elephant ears. Placed from the
// road metre (nothing already set out moves). For the path-traced frames.
if (process.env.LOOK_RICH === '1' && process.env.GROWTH !== '0') {
  const hh = (i, side, k) => { const v = Math.sin(i * 12.9898 + side * 78.233 + k * 37.719 + 11.7) * 43758.5453; return v - Math.floor(v); };
  const pick = (list, h) => list[Math.min(list.length - 1, Math.floor(h * list.length))];
  let ng = 0;
  for (let i = a; i <= b; i++) for (const side of [1, -1]) {
    const lx = -road.ty[i] * side, ly = road.tx[i] * side, px = (o, al) => [road.x[i] + lx * o + road.tx[i] * al, road.y[i] + ly * o + road.ty[i] * al];
    const dcS = W.coastDist(road.x[i] + lx * 20, road.y[i] + ly * 20), dcO = W.coastDist(road.x[i] - lx * 20, road.y[i] - ly * 20);
    const inland = dcS > dcO && dcS > 14;
    const put = (m, o, al, sc, minCoast = 4, maxCoast = 1e9) => { const [x, y] = px(o, al); const dc = W.coastDist(x, y); if (dc < minCoast || dc > maxCoast) return; items.push({ g: 1, m, x: +x.toFixed(2), y: +y.toFixed(2), z: +(W.ground(grids, x, y) - 0.03 * sc).toFixed(3), s: +sc.toFixed(3), r: +(hh(i, side, 291 + ng % 7) * 6.283).toFixed(3) }); ng++; };
    const grow = (k, o, al, sc, minCoast = 4, maxCoast = 1e9) => { const [x, y] = px(o, al); const dc = W.coastDist(x, y); if (dc < minCoast || dc > maxCoast) return; plants.push({ g: 1, k, x: +x.toFixed(2), y: +y.toFixed(2), z: +W.ground(grids, x, y).toFixed(3), s: +sc.toFixed(2), r: +(hh(i, side, 293 + ng % 5) * 6.283).toFixed(3) }); ng++; };
    // the rail's foot and the first metre behind it: grass in clumps, so no bare strip is left there
    for (let k = 0; k < 3; k++) if (hh(i, side, 300 + k) < 0.8) put(hh(i, side, 303 + k) < 0.55 ? 'grass_medium_02' : 'grass_medium_01', 5.95 + hh(i, side, 306 + k) ** 1.4 * 1.5, hh(i, side, 309 + k) - 0.5, 0.7 + hh(i, side, 312 + k) * 0.9);
    // ... and closed ground cover behind it, out to where the forest or the beach begins: low weeds and short grass, leaf to leaf
    for (let k = 0; k < 14; k++) { const u = hh(i, side, 500 + k), w = hh(i, side, 520 + k), o = 5.95 + hh(i, side, 540 + k) ** 1.25 * 8.5;
      put(u < 0.42 ? 'grass_medium_02' : u < 0.6 ? 'grass_medium_01' : u < 0.7 ? 'grass_bermuda_01' : pick(['weed_plant_02', 'periwinkle_plant', 'shrub_sorrel_01', 'dandelion_01', 'celandine_01', 'nettle_plant'], (u - 0.7) / 0.3), o, w * 1.2 - 0.6, 0.55 + hh(i, side, 560 + k) * 0.75, 7); }
    if (hh(i, side, 320) < 0.16) grow('creeper', 6.7 + hh(i, side, 321) * 1.6, hh(i, side, 322) - 0.5, 0.8 + hh(i, side, 323) * 0.6);
    if (inland) {
      if (hh(i, side, 330) < 0.17) grow('heliconia', 7.0 + hh(i, side, 331) ** 1.3 * 7, hh(i, side, 332) - 0.5, 0.9 + hh(i, side, 333) * 0.7);
      if (hh(i, side, 340) < 0.06) grow('treefern', 8.0 + hh(i, side, 341) * 9, hh(i, side, 342) - 0.5, 0.85 + hh(i, side, 343) * 0.5);
      if (hh(i, side, 350) < 0.055) grow('climber', 8.6 + hh(i, side, 351) * 8, hh(i, side, 352) - 0.5, 0.9 + hh(i, side, 353) * 0.5);
      if (hh(i, side, 360) < 0.12) grow('banana', 7.6 + hh(i, side, 361) * 7, hh(i, side, 362) - 0.5, 1.1 + hh(i, side, 363) * 0.5);
      if (hh(i, side, 370) < 0.26) grow('taro', 6.9 + hh(i, side, 371) ** 1.5 * 4, hh(i, side, 372) - 0.5, 1.0 + hh(i, side, 373) * 0.7);
      if (hh(i, side, 385) < 0.04) grow('bamboo', 9.5 + hh(i, side, 386) * 8, hh(i, side, 387) - 0.5, 0.9 + hh(i, side, 388) * 0.4);
      if (hh(i, side, 390) < 0.03) grow('bougain', 6.9 + hh(i, side, 391) * 2.5, hh(i, side, 392) - 0.5, 0.9 + hh(i, side, 393) * 0.5);
      if (hh(i, side, 380) < 0.2) put(pick(['calathea_orbifolia_01', 'anthurium_botany_01', 'fern_02', 'fern_02'], hh(i, side, 381)), 6.3 + hh(i, side, 382) ** 1.3 * 6, hh(i, side, 383) - 0.5, 1.6 + hh(i, side, 384) * 1.4);
    } else {
      // the bank between the rail and the beach: low coastal scrub and rough grass (kept low: the sea is seen over it)
      for (let k = 0; k < 2; k++) if (hh(i, side, 400 + k) < 0.75) put(hh(i, side, 402 + k) < 0.7 ? 'grass_medium_02' : 'grass_medium_01', 6.4 + hh(i, side, 404 + k) ** 1.2 * 13, hh(i, side, 406 + k) - 0.5, 1.2 + hh(i, side, 408 + k) * 1.2, 7);
      if (hh(i, side, 410) < 0.4) put(pick(['shrub_04', 'fern_02', 'shrub_03', 'wild_rooibos_bush', 'shrub_04', 'shrub_01'], hh(i, side, 411)), 6.9 + hh(i, side, 412) ** 1.2 * 13, hh(i, side, 413) - 0.5, 0.6 + hh(i, side, 414) * 0.7, 8);
      // the bank (the sea side was reshaped: verge, a slope of 1 in 2, beach): tussocks holding the slope, roots and stones showing in it
      for (let k = 0; k < 3; k++) if (hh(i, side, 460 + k) < 0.8) put(hh(i, side, 463 + k) < 0.6 ? 'grass_medium_02' : 'grass_medium_01', 7.0 + hh(i, side, 466 + k) * 15, hh(i, side, 469 + k) - 0.5, 1.1 + hh(i, side, 472 + k) * 1.3, 9);
      if (hh(i, side, 480) < 0.1) put(pick(['root_cluster_01', 'single_root', 'rock_07', 'root_cluster_02', 'boulder_01', 'rock_07', 'bark_debris_01'], hh(i, side, 481)), 8 + hh(i, side, 482) * 13, hh(i, side, 483) - 0.5, 0.35 + hh(i, side, 484) * 0.6, 8);
      // the beach: stones and shell grit lying on the sand in ones and twos
      if (hh(i, side, 490) < 0.1) { const o = 14 + hh(i, side, 491) * 40; put(pick(['sand_rocks_small_01', 'rock_09', 'stone_01', 'sand_rocks_small_01'], hh(i, side, 492)), o, hh(i, side, 493) - 0.5, 0.3 + hh(i, side, 494) * 0.6, 1.5, 15); }
      if (hh(i, side, 420) < 0.2) { const o = 8 + hh(i, side, 421) * 40; grow('creeper', o, hh(i, side, 422) - 0.5, 1.0 + hh(i, side, 423) * 0.8, 7, 26); }
      if (hh(i, side, 440) < 0.03) grow('pandanus', 9 + hh(i, side, 441) * 14, hh(i, side, 442) - 0.5, 0.9 + hh(i, side, 443) * 0.5, 6);
      if (hh(i, side, 450) < 0.018) grow('bougain', 6.9 + hh(i, side, 451) * 3, hh(i, side, 452) - 0.5, 0.8 + hh(i, side, 453) * 0.4, 8);
      if (hh(i, side, 430) < 0.035) { for (let o = 9; o < 120; o += 2) { const [x, y] = px(o, 0); const dc = W.coastDist(x, y); if (dc < 9 && dc > 3.5) { items.push({ g: 1, m: pick(['dead_tree_trunk', 'dry_branches_medium_01', 'single_root', 'dead_tree_trunk_02', 'dry_branches_medium_01'], hh(i, side, 431)), x: +x.toFixed(2), y: +y.toFixed(2), z: +(W.ground(grids, x, y) - 0.04).toFixed(3), s: +(0.6 + hh(i, side, 432) * 0.6).toFixed(3), r: +(hh(i, side, 433) * 6.283).toFixed(3) }); ng++; break; } } }
    }
  }
  // a verge that is looked after: grass blade to blade from the rail out, no bare earth between (23 December; kept last, so every other plant keeps its number)
  for (let i = a; i <= b; i++) for (const side of [1, -1]) for (let k = 0; k < 18; k++) {
    const lx = -road.ty[i] * side, ly = road.tx[i] * side, o = 5.85 + hh(i, side, 640 + k) ** 1.15 * 4.2, al = hh(i, side, 660 + k) * 1.1 - 0.55, x = road.x[i] + lx * o + road.tx[i] * al, y = road.y[i] + ly * o + road.ty[i] * al, dc = W.coastDist(x, y);
    if (dc < 4) continue; const u = hh(i, side, 680 + k);
    items.push({ g: 1, m: u < 0.5 ? 'grass_medium_01' : u < 0.85 ? 'grass_medium_02' : 'grass_bermuda_01', x: +x.toFixed(2), y: +y.toFixed(2), z: +(W.ground(grids, x, y) - 0.03).toFixed(3), s: +(0.45 + hh(i, side, 700 + k) * 0.6).toFixed(3), r: +(hh(i, side, 720 + k) * 6.283).toFixed(3) }); ng++;
  }
  console.log('growth: added', ng);
}
// palms along the sea side of the road: singles and pairs, 9 to 25 m out
const palms = [];
for (let i = a; i <= b; i += 9 + Math.floor(rng() * 14)) {
  let side = 1; { const lx = -road.ty[i], ly = road.tx[i]; side = W.coastDist(road.x[i] + lx * 30, road.y[i] + ly * 30) < W.coastDist(road.x[i] - lx * 30, road.y[i] - ly * 30) ? 1 : -1; }
  if (rng() < 0.3) side = -side;                    // some palms rise out of the jungle on the hillside too
  const lx = -road.ty[i] * side, ly = road.tx[i] * side, o = 10.2 + rng() * 14;       /* clear of the power line that runs 6.75 m from the middle */
  const x = road.x[i] + lx * o, y = road.y[i] + ly * o; if (W.coastDist(x, y) < 2) continue;
  const n = rng() < 0.4 ? 2 : 1;
  for (let k = 0; k < n; k++) { const al = k * (1.5 + rng() * 2.5), ac = k * (rng() - 0.5) * 2.4, px = x + road.tx[i] * al + lx * ac, py = y + road.ty[i] * al + ly * ac;      /* the second palm of a pair stands along the road, not toward it */ palms.push({ x: +px.toFixed(2), y: +py.toFixed(2), z: +W.ground(grids, px, py).toFixed(3), h: +(9 + rng() * 7).toFixed(2), r: +(rng() * 6.283).toFixed(3), lean: +(0.05 + rng() * 0.12).toFixed(3) }); }
}
if (process.env.LOOK_RICH === '1' && process.env.GROWTH !== '0') {
  // under each palm: its nuts lying where they fell, and now and then a whole dead frond
  palms.forEach((p, k) => {
    const h = (j) => { const v = Math.sin(k * 91.7 + j * 17.3) * 43758.5453; return v - Math.floor(v); };
    if (h(1) < 0.75) plants.push({ g: 1, k: 'coconuts', x: p.x, y: p.y, z: +W.ground(grids, p.x, p.y).toFixed(3), s: 1, r: +(h(2) * 6.283).toFixed(3) });
    if (h(3) < 0.5) { const a_ = h(4) * 6.283, d_ = 1.2 + h(5) * 2.2, x = p.x + Math.cos(a_) * d_, y = p.y + Math.sin(a_) * d_; if (W.coastDist(x, y) > 2) plants.push({ g: 1, k: 'frond', x: +x.toFixed(2), y: +y.toFixed(2), z: +W.ground(grids, x, y).toFixed(3), s: 1, r: +(h(6) * 6.283).toFixed(3) }); }
  });
}
// Nothing grows or lies on the road. A plant is set out along the road's normal at its own place; on the inside of a bend that
// can land on the road further on (22 December: a shrub stood in the left lane at 6090 m). Each is tested against the whole road.
{
  const i0 = Math.max(0, a - 200), i1 = Math.min(road.n - 1, b + 200);
  const roadDist = (x, y) => { let m = 1e18; for (let i = i0; i <= i1; i++) { const dx = x - road.x[i], dy = y - road.y[i], d = dx * dx + dy * dy; if (d < m) m = d; } return Math.sqrt(m); };
  const clear = (m) => /cliff|mountainside/.test(m) ? 38 : /tree|pachira|rock_face|coast_rocks|coast_line|coast_land|trunk|stump/.test(m) ? 9.5 : /boulder|rock_07|rock_09|stone_01/.test(m) ? 5.7 : 5.9;       // small things may lie at the rail's foot (5.6 m), nothing on the shoulder or the lanes
  let cut = 0;
  // A rock face is as wide as a house: set out by its middle it can hang over the lane (23 December: at 5470 m a slab stood over the
  // right lane in the rendered frames; the game's own build already moves them). It is moved straight out from the road until
  // its near side is behind the rail, not taken away.
  let moved = 0;
  for (const it of items) if (/rock_face/.test(it.m)) {
    let m = 1e18, j = i0; for (let i = i0; i <= i1; i++) { const dx = it.x - road.x[i], dy = it.y - road.y[i], d = dx * dx + dy * dy; if (d < m) { m = d; j = i; } }
    const d = Math.sqrt(m), need = 9.5 + 3.5 * (it.s || 1);
    if (d < need && d > 0.01) { const ux = (it.x - road.x[j]) / d, uy = (it.y - road.y[j]) / d; it.x = +(road.x[j] + ux * need).toFixed(2); it.y = +(road.y[j] + uy * need).toFixed(2); if (it.z !== undefined) it.z = +(W.ground(grids, it.x, it.y) - 0.05 * (it.s || 1)).toFixed(3); moved++; }
  }
  console.log('rock faces moved back from the road:', moved);
  for (let k = items.length - 1; k >= 0; k--) if (roadDist(items[k].x, items[k].y) < clear(items[k].m)) { items.splice(k, 1); cut++; }
  for (let k = plants.length - 1; k >= 0; k--) if (roadDist(plants[k].x, plants[k].y) < 6.6) { plants.splice(k, 1); cut++; }
  for (let k = palms.length - 1; k >= 0; k--) if (roadDist(palms[k].x, palms[k].y) < 8.5) { palms.splice(k, 1); cut++; }
  console.log('taken off the road:', cut);
  // Elephant ears, calatheas and anthuriums are plants of the forest's wet shade. Standing alone on the sand in full sun, as big as a
  // man, they looked wrong (23 December): on the sea side they go, and a banana stays only here and there up on the verge.
  if (process.env.LOOK_RICH === '1') {
    const seaSide = (x, y) => { let m = 1e18, j = i0; for (let i = i0; i <= i1; i++) { const dx = x - road.x[i], dy = y - road.y[i], d = dx * dx + dy * dy; if (d < m) { m = d; j = i; } } return (x - road.x[j]) * -road.ty[j] + (y - road.y[j]) * road.tx[j] > 0; };
    let wrong = 0;
    for (let k = items.length - 1; k >= 0; k--) if (/calathea|anthurium/.test(items[k].m) && seaSide(items[k].x, items[k].y)) { items.splice(k, 1); wrong++; }
    for (let k = plants.length - 1; k >= 0; k--) { const p = plants[k]; if (!/^(taro|banana|heliconia|treefern)$/.test(p.k) || !seaSide(p.x, p.y)) continue; if (p.k === 'banana' && p.z > 3.2 && Math.abs(Math.sin(p.x * 3.1 + p.y)) < 0.3) continue; plants.splice(k, 1); wrong++; }
    // the island trees were scanned with the plate of earth they stood in; on a slope it stuck out as a slab in the air: sunk in
    for (const it of items) if (/island_tree/.test(it.m) && it.z !== undefined) it.z = +(it.z - 0.3 * it.s).toFixed(3);
    for (const p of plants) if (p.k === 'taro') p.s = +(Math.min(p.s, 1.6) * 0.68).toFixed(2);      // elephant ears a hand to a forearm wide, not as big as a door
    for (const it of items) if (/calathea|anthurium/.test(it.m)) it.s = +(it.s * 0.6).toFixed(3);
    console.log('forest plants taken off the sand:', wrong);
  }
}
// fishing boats lying off the shore (a lamp lit on each): three or four along the stretch, 90 to 160 m from the road, in open water
const boats = [];
for (let i = a + 120; i < b - 60; i += 230 + Math.floor(rng() * 90)) {
  let side = 1; { const lx = -road.ty[i], ly = road.tx[i]; side = W.coastDist(road.x[i] + lx * 30, road.y[i] + ly * 30) < W.coastDist(road.x[i] - lx * 30, road.y[i] - ly * 30) ? 1 : -1; }
  const lx = -road.ty[i] * side, ly = road.tx[i] * side;
  for (let tries = 0; tries < 8; tries++) {
    const o = 90 + rng() * 70, al = (rng() - 0.5) * 80, x = road.x[i] + lx * o + road.tx[i] * al, y = road.y[i] + ly * o + road.ty[i] * al;
    if (x < x0 + 10 || x > x1 - 10 || y < y0 + 10 || y > y1 - 10) continue;                  /* on the level's own water, not out in the backdrop */
    if (W.coastDist(x, y) < -30) { boats.push({ x: +x.toFixed(1), y: +y.toFixed(1), r: +(rng() * 6.283).toFixed(3), s: +(0.85 + rng() * 0.3).toFixed(2) }); break; }
  }
}
// power-line poles along the sea side, just behind the rail, one every 40 m where there is land to stand on (the wires
// themselves are drawn by the game, between each pole and the next)
const poles = [];
for (let i = a + 14; i < b - 5; i += 40) {
  let side = 1; { const lx = -road.ty[i], ly = road.tx[i]; side = W.coastDist(road.x[i] + lx * 30, road.y[i] + ly * 30) < W.coastDist(road.x[i] - lx * 30, road.y[i] - ly * 30) ? 1 : -1; }
  const lx = -road.ty[i] * side, ly = road.tx[i] * side, x = road.x[i] + lx * 6.75, y = road.y[i] + ly * 6.75;
  if (W.coastDist(x, y) < 1.5) continue;
  poles.push([+x.toFixed(2), +y.toFixed(2), +W.ground(grids, x, y).toFixed(2), +Math.atan2(road.ty[i], road.tx[i]).toFixed(4), poles.length % 4 === 1 ? 1 : 0]);
}
// camera: the chase view at the start of this stretch, right-hand lane, looking down the road
// the chase view of the game: the car in the right-hand lane, the camera 6.2 m behind it and 1.9 m up
const lane = -1.8, ki = S0 + 36, ci = ki - 6, li = ki + 4;
const at = (i, up) => [road.x[i] - road.ty[i] * lane, road.y[i] + road.tx[i] * lane, road.z[i] + up];
const carYaw = Math.atan2(road.ty[ki], road.tx[ki]);
const cam = { pos: at(ci, 1.9), look: (() => { const p = at(li, 0.95); return [p[0] - road.ty[li] * 1.6, p[1] + road.tx[li] * 1.6, p[2]]; })() };   // a touch left, toward the sun over the sea
const car = { pos: at(ki, 0.0), yaw: carYaw };
// the same drive metre by metre, for a film (bake.py, FILM=...): where the camera, what it looks at and the car are, 0 to 160 m on
const film = [];
for (let k = 0; k <= 160 && li + k < road.n; k++) { const p = at(li + k, 0.95); film.push({ cam: at(ci + k, 1.9), look: [p[0] - road.ty[li + k] * 1.6, p[1] + road.tx[li + k] * 1.6, p[2]], car: at(ki + k, 0.0), yaw: Math.atan2(road.ty[ki + k], road.tx[ki + k]) }); }
// a thick grass carpet where the camera looks: the first 160 m ahead, from the road edge out to 45 m
const AREA = process.env.AREA === '1';      // the playable area for JSNOW: an even carpet along the whole stretch, not just in front of the hero camera
for (let i = AREA ? a : ci - 4; i < (AREA ? b : Math.min(b, ci + 160)); i++) for (const side of [1, -1]) {
  const lx = -road.ty[i] * side, ly = road.tx[i] * side;
  for (let k = 0; k < (AREA ? 12 : 24); k++) {          // a fuller verge: grass up to the rail
    const o = 6.3 + rng() ** 1.8 * 45, x = road.x[i] + lx * o + (rng() - 0.5) * 1.2, y = road.y[i] + ly * o + (rng() - 0.5) * 1.2;
    if (W.coastDist(x, y) < 3) continue;
    add(rng() < 0.85 ? 'grass_medium_02' : (rng() < 0.5 ? 'grass_medium_01' : 'fern_02'), x, y, 1.0 + rng() * 1.5);
  }
}
// ---- what people have built and left along a coast road (23 December). Each site is a place on the road (its metre, the road's
// middle there, the way the road runs); parts/p41_life.py builds it. Plants, palms and rocks give way where something stands.
const life = [];
{
  const site = (k, m) => { if (m < a + 6 || m > b - 6) return; life.push({ k, m, x: +road.x[m].toFixed(2), y: +road.y[m].toFixed(2), z: +road.z[m].toFixed(2), fx: +road.tx[m].toFixed(4), fy: +road.ty[m].toFixed(4) }); };
  for (const g of RAILGAP) { site('railend', g[0]); if (life.length && life[life.length - 1].m === g[0]) life[life.length - 1].d = 1; site('railend', g[1]); if (life.length && life[life.length - 1].m === g[1]) life[life.length - 1].d = -1; }
  for (const [k, m] of [5480, 5620, 5700, 5770, 5870, 6000, 6060, 6110, 6165, 6225, 6300, 6365].entries()) { site('beach', m); if (life.length && life[life.length - 1].m === m) life[life.length - 1].i = k; }
  site('shelter', 5450); site('house', 5760); site('watch', 6190); site('tank', 6330);
  site('shed', 5560); site('works', 5690); site('stall', 5826); site('landing', 5935); site('barriers', 6133); site('viewpoint', 6262);
  // [metre, metres toward the sea (minus: toward the hill), metres along the road, radius]
  const CLEAR = [[5560, 15.5, 0, 7.5], [5560, 11.5, 6.5, 4.5], [5690, 8.6, -1, 4.5], [5690, 8.6, 8, 4], [5826, 18, -2, 6.5], [5826, 12.6, 0, 6.5], [5826, 8.5, -7, 6], [5826, 8.5, 7, 6], [5826, 8.5, 0, 6],
    [5450, 8.6, 0, 4.5], [6190, 9.6, 0, 4], [6330, 9.4, 2, 5], [5760, -15, 0, 8.5], [5760, -9, 0, 5], [5760, -9.5, -7, 4.5], [5760, -9.5, 7, 4.5],
    [5935, 12, 0, 3], [5935, 18, 0, 3], [5935, 26, -7.5, 5], [5935, 26, -1, 5], [5935, 26, 6, 5], [5935, 33, -16, 9], [5935, 33, 16, 7], [5935, 36, 4, 4], [6133, 6, 0, 6], [6262, 7.4, 0, 3.5]];
  const gone = p => CLEAR.some(([m, o, al, r]) => { if (m < a || m > b) return false; const cx = road.x[m] - road.ty[m] * o + road.tx[m] * al, cy = road.y[m] + road.tx[m] * o + road.ty[m] * al; return Math.hypot(p.x - cx, p.y - cy) < r; });
  for (const arr of [items, plants, palms]) { for (let k = arr.length - 1; k >= 0; k--) if (arr[k] && typeof arr[k].x === 'number' && gone(arr[k])) arr.splice(k, 1); }
}
fs.writeFileSync(path.join(out, 'section.json'), JSON.stringify({ S0, S1, box: [x0, y0, x1, y1], grid: [nx, ny], posts, studs, items, plants, palms, boats, poles, life, cam, car, film,
  sun: { elev: process.env.SUNSET === '1' ? 5.0 : 45.0, azim: 326 },   // daylight: above 20 the bake takes the sky photograph's own sun height        // just above the far hills, as in the target frame (3 put it behind them)
  // the drive line for the engine: right-hand lane, every 5 m, eye 1.2 m up, heading in radians (map axes)
  route: (() => { const r = []; for (let i = a; i <= b; i += 5) { const p = at(i, 1.2); r.push([+p[0].toFixed(2), +p[1].toFixed(2), +p[2].toFixed(2), +Math.atan2(road.ty[i], road.tx[i]).toFixed(4)]); } return r; })() }));
const counts = {}; for (const it of items) counts[it.m] = (counts[it.m] || 0) + 1;
console.log('section', S0, S1, 'terrain', nx, 'x', ny, 'scatter', JSON.stringify(counts));
