// SALTLINE world: the 15 km route (coast road -> forest climb -> town -> cliff road) and the land around it.
// World units are metres. Map coords: x east, y north. three.js coords: X = x, Y = height, Z = -y.

export const CTRL = {
  coast:  [[-60, -1850], [40, -1350], [-30, -850], [50, -420], [0, 0], [70, 500], [10, 1000], [95, 1550], [30, 2100], [120, 2650], [50, 3200], [140, 3750], [90, 4250], [260, 4700]],
  forest: [[560, 4950], [940, 4880], [1330, 5080], [1260, 5370], [880, 5520], [860, 5760], [1240, 5900], [1720, 5800],
           [1980, 5560], [2380, 5480], [2700, 5650], [2950, 5520], [3100, 5280]],
  town:   [[3250, 5450], [3300, 5800], [3300, 6250], [3290, 6650]],
  cliff:  [[3150, 6980], [2880, 7180], [2700, 7050], [2450, 7200], [2300, 7480], [2080, 7650], [1900, 7760], [1840, 7800]],
};
export const SEG = ['coast', 'forest', 'town', 'cliff'];
export const SEG_NAME = { coast: 'Coast road', forest: 'Forest climb', town: 'Harbour town', cliff: 'Cliff road' };
export const EXT = { x0: -1600, x1: 4600, y0: -2400, y1: 8800 };

const sst = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
export { sst };

// seeded PRNG
function mulberry(a) { return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
export { mulberry };

// sum-of-sines noise with rotated octaves (port of world15.noise)
const NP = {};
function params(seed, oct) {
  const k = seed * 16 + oct; if (NP[k]) return NP[k];
  const r = mulberry(seed * 9973 + 17), out = [];
  for (let o = 0; o < oct; o++) { const p = [r() * 6.283, r() * 6.283, r() * 6.283]; const rot = r() * 3.14; out.push([Math.cos(rot), Math.sin(rot), p[0], p[1], p[2]]); }
  return (NP[k] = out);
}
export function noise(x, y, scale, seed, oct = 6) {
  const P = params(seed, oct); let s = 0, a = 1, tot = 0;
  for (let o = 0; o < oct; o++) {
    const f = 2 * Math.PI / (scale / 2 ** o), [c, sn, p0, p1, p2] = P[o];
    const u = x * c - y * sn, v = x * sn + y * c;
    s += a * (Math.sin(u * f + p0) * Math.cos(v * f * 0.87 + p1) + 0.5 * Math.sin((u + v) * f * 1.31 + p2)); tot += a * 1.5; a *= 0.5;
  }
  return s / tot;
}

// the coast road hugs the sea: along it the shoreline comes in to about 45 m left of the road
function coastRoadX(y) {
  const P = CTRL.coast; if (y <= P[0][1]) return P[0][0];
  for (let i = 1; i < P.length; i++) if (y <= P[i][1]) { const t = (y - P[i - 1][1]) / (P[i][1] - P[i - 1][1]); return P[i - 1][0] + (P[i][0] - P[i - 1][0]) * t; }
  return P.at(-1)[0];
}
export function coastDist(x, y) {
  let xw = -95 + 45 * Math.sin(y / 640) + 25 * Math.sin(y / 230 + 1.3);
  const hug = sst(-1900, -1600, y) * (1 - sst(4350, 4750, y));
  if (hug > 0) xw = Math.max(xw, xw + (coastRoadX(y) - 46 - 6 * Math.sin(y / 97) - xw) * hug);
  const yn = 7930 + 110 * Math.sin(x / 520) + 50 * Math.sin(x / 170);
  return Math.min(x - xw, yn - y);
}

export function natural(x, y) {
  const dc = coastDist(x, y);
  if (dc <= 0) return -4 - 0.06 * Math.min(-dc, 400);
  const hills = 90 + 140 * noise(x, y, 2600, 1) + 35 * noise(x, y, 600, 2, 4) + 8 * noise(x, y, 120, 3, 3);
  const inland = sst(0, 2200, dc) * (1 - 0.55 * Math.exp(-(((x - 3300) / 500) ** 2 + ((y - 6000) / 900) ** 2)));
  const high = 14 + 14 * sst(40, 400, dc) + 10 * noise(x, y, 900, 4, 3) + Math.max(hills, 0) * inland;
  const low = 4 + dc * 0.085 + 3 * noise(x, y, 300, 6, 3);
  let n = low + (high - low) * sst(140, 560, dc) + 1.6 * noise(x, y, 45, 5, 3);
  // along the coast road the land climbs steeply inland: a wooded hillside above the road
  n += (70 + 50 * noise(x, y, 800, 11, 3)) * sst(70, 300, dc) * sst(-1900, -1500, y) * (1 - sst(4300, 4800, y));
  const cliff = sst(-5, 16, dc);
  return n * cliff + (1 - cliff) * (dc * 0.5);
}

function catmull(P, nPer = 400) {
  const Q = [[2 * P[0][0] - P[1][0], 2 * P[0][1] - P[1][1]], ...P, [2 * P.at(-1)[0] - P.at(-2)[0], 2 * P.at(-1)[1] - P.at(-2)[1]]];
  const out = [], segIdx = [];
  for (let i = 1; i < Q.length - 2; i++) {
    const [p0, p1, p2, p3] = [Q[i - 1], Q[i], Q[i + 1], Q[i + 2]];
    for (let k = 0; k < nPer; k++) {
      const t = k / nPer, t2 = t * t, t3 = t2 * t, o = [];
      for (let d = 0; d < 2; d++) o.push(0.5 * (2 * p1[d] + (-p0[d] + p2[d]) * t + (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * t2 + (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * t3));
      out.push(o); segIdx.push(i - 1);
    }
  }
  out.push(P.at(-1)); segIdx.push(P.length - 1);
  return [out, segIdx];
}

export const ROAD_HALF = 4.0, BED = 7.0;

// Build the road: 1 m samples with map x,y, height, tangent, distance, segment.
export function buildRoad() {
  const all = [], segOf = [];
  for (const k of SEG) for (const p of CTRL[k]) { all.push(p); segOf.push(SEG.indexOf(k)); }
  const [C, ci] = catmull(all);
  const d = [0]; for (let i = 1; i < C.length; i++) d.push(d[i - 1] + Math.hypot(C[i][0] - C[i - 1][0], C[i][1] - C[i - 1][1]));
  const L = d.at(-1), n = Math.floor(L) + 1;
  const x = new Float32Array(n), y = new Float32Array(n), z = new Float32Array(n), seg = new Int8Array(n);
  let j = 0;
  for (let i = 0; i < n; i++) {
    const s = i; while (j < d.length - 2 && d[j + 1] < s) j++;
    const t = (s - d[j]) / Math.max(1e-6, d[j + 1] - d[j]);
    x[i] = C[j][0] + (C[j + 1][0] - C[j][0]) * t; y[i] = C[j][1] + (C[j + 1][1] - C[j][1]) * t;
    seg[i] = segOf[Math.min(ci[j] + (t > 0.5 ? 1 : 0), segOf.length - 1)];
  }
  // smooth segment ids into clean runs
  for (let i = 1; i < n; i++) if (seg[i] < seg[i - 1]) seg[i] = seg[i - 1];
  // height profile: follow land, smooth, limit grade to 9 %
  let zr = new Float32Array(n); for (let i = 0; i < n; i++) zr[i] = Math.max(natural(x[i], y[i]), 9);
  const sig = 90, R = 270, kern = []; let ks = 0; for (let k = -R; k <= R; k++) { const w = Math.exp(-k * k / (2 * sig * sig)); kern.push(w); ks += w; }
  for (let it = 0; it < 6; it++) {
    const o = new Float32Array(n);
    for (let i = 0; i < n; i++) { let s = 0; for (let k = -R; k <= R; k++) { const q = Math.min(n - 1, Math.max(0, i + k)); s += zr[q] * kern[k + R]; } o[i] = s / ks; }
    for (let i = 1; i < n; i++) o[i] = Math.min(o[i - 1] + 0.09, Math.max(o[i - 1] - 0.09, o[i]));
    for (let i = n - 2; i >= 0; i--) o[i] = Math.min(o[i + 1] + 0.09, Math.max(o[i + 1] - 0.09, o[i]));
    zr = o;
  }
  z.set(zr);
  const tx = new Float32Array(n), ty = new Float32Array(n);
  for (let i = 0; i < n; i++) { const a = Math.max(0, i - 2), b = Math.min(n - 1, i + 2); const dx = x[b] - x[a], dy = y[b] - y[a], l = Math.hypot(dx, dy); tx[i] = dx / l; ty[i] = dy / l; }
  // curvature (1/m), smoothed
  const curv = new Float32Array(n);
  for (let i = 3; i < n - 3; i++) { const a1 = Math.atan2(ty[i - 3], tx[i - 3]), a2 = Math.atan2(ty[i + 3], tx[i + 3]); let da = a2 - a1; da = Math.atan2(Math.sin(da), Math.cos(da)); curv[i] = da / 6; }
  const segRange = {}; for (let i = 0; i < n; i++) { const k = SEG[seg[i]]; segRange[k] ??= [i, i]; segRange[k][1] = i; }
  return { n, L: n - 1, x, y, z, tx, ty, seg, curv, segRange };
}

// Distance grids: for each cell, distance to the road centreline and the road height there.
export function buildGrids(road, onProgress) {
  const g = (cell, radius, every) => {
    const nx = Math.ceil((EXT.x1 - EXT.x0) / cell) + 1, ny = Math.ceil((EXT.y1 - EXT.y0) / cell) + 1;
    const D = new Float32Array(nx * ny).fill(1e9), Z = new Float32Array(nx * ny), I = new Int32Array(nx * ny);
    const r = Math.ceil(radius / cell);
    for (let i = 0; i < road.n; i += every) {
      const cx = Math.round((road.x[i] - EXT.x0) / cell), cy = Math.round((road.y[i] - EXT.y0) / cell);
      for (let yy = Math.max(0, cy - r); yy <= Math.min(ny - 1, cy + r); yy++) {
        const wy = EXT.y0 + yy * cell - road.y[i];
        for (let xx = Math.max(0, cx - r); xx <= Math.min(nx - 1, cx + r); xx++) {
          const wx = EXT.x0 + xx * cell - road.x[i], dd = wx * wx + wy * wy, k = yy * nx + xx;
          if (dd < D[k]) { D[k] = dd; Z[k] = road.z[i]; I[k] = i; }
        }
      }
    }
    for (let k = 0; k < D.length; k++) D[k] = Math.sqrt(D[k]);
    return { cell, nx, ny, D, Z, I, radius };
  };
  const fine = g(4, 124, 2); onProgress?.(0.5);
  const coarse = g(16, 460, 4);
  return { fine, coarse };
}

function bil(G, A, x, y) {
  const fx = (x - EXT.x0) / G.cell, fy = (y - EXT.y0) / G.cell;
  const ix = Math.max(0, Math.min(G.nx - 2, Math.floor(fx))), iy = Math.max(0, Math.min(G.ny - 2, Math.floor(fy)));
  const tx = Math.min(1, Math.max(0, fx - ix)), ty = Math.min(1, Math.max(0, fy - iy)), k = iy * G.nx + ix;
  return (A[k] * (1 - tx) + A[k + 1] * tx) * (1 - ty) + (A[k + G.nx] * (1 - tx) + A[k + G.nx + 1] * tx) * ty;
}
export function roadDist(grids, x, y) {
  const d = bil(grids.fine, grids.fine.D, x, y);
  return d < 118 ? d : bil(grids.coarse, grids.coarse.D, x, y);
}

// Final ground height at map (x, y): natural land, with the road corridor carved in (flat bed, 1:2 cuts/embankments).
export function ground(grids, x, y) {
  const nat = natural(x, y), G = grids.fine;
  const d = bil(G, G.D, x, y); if (d >= 120) return nat;
  const zj = bil(G, G.Z, x, y);
  if (d < BED) return zj - 0.25;
  const reach = Math.min(115, BED + 2.0 * Math.abs(nat - zj));
  const w = sst(0, 1, (d - BED) / Math.max(reach - BED, 1e-3));
  return (zj - 0.25) * (1 - w) + nat * w;
}

export function townMask(x, y) { return Math.exp(-(((x - 3300) / 300) ** 2 + ((y - 6050) / 700) ** 2)); }
export function forestCover(x, y, h, d) {
  const dc = coastDist(x, y);
  const hill = sst(-1900, -1500, y) * (1 - sst(4300, 4800, y));
  const f = Math.max(sst(330, 450, dc), sst(95, 170, dc) * hill) * (1 - sst(0.25, 0.4, townMask(x, y))) * sst(-0.32, -0.18, noise(x, y, 700, 9, 3)) * sst(30, 40, h) * sst(8, 14, d);
  return f;
}

