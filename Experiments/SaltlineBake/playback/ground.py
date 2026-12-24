"""SALTLINE playback: the ground under the car as one small file, so that the phone need not hold the old level (24 December 2026).
  python3 ground.py HEADER.json POSES.json REGIONS OUT.sgr      HEADER.json: the header of the level's base.jsnw; REGIONS: its folder of *.jsnr
Heights of the level's solid surfaces (as SurfaceWorld keeps them: no leaves, no cards): within 9 m of the route every 12.5 cm, looked down for from 3 m over
the road (as DriveMode.ground does); to 110 m every metre, from 6 m over the road (as Alive.height does). Read by RoadGround (Surface.swift)."""
import sys, json, zlib, os, ctypes, subprocess, numpy as np
from scipy.spatial import cKDTree
K = 39.37; PER = 8
def tile(path):
    d = open(path, 'rb').read(); assert d[:4] == b'JSNT'; n = int.from_bytes(d[8:12], 'little'); h = json.loads(d[12:12 + n]); b = 12 + n
    def blob(v): o, c, size = v['blob']; r = zlib.decompress(d[b + o:b + o + c], -15); assert len(r) == size; return r
    return h, blob
def solids(H, reg, px, wide):
    leafy = np.array([bool(m.get('masked')) or m.get('kind') == 'foliage' for m in H['materials']])
    for t in H['tiles']:
        f = os.path.join(reg, t['name'] + '.jsnr'); a, b = np.array(t['bounds'][0]) / K, np.array(t['bounds'][1]) / K; q = np.maximum(np.maximum(a[:2] - px, px - b[:2]), 0); q = np.hypot(q[:, 0], q[:, 1]).min()
        if q > wide: continue
        assert os.path.exists(f), 'missing ' + t['name']
        h, blob = tile(f); v = np.frombuffer(blob(h['vertices']), np.float32).reshape(-1, 10)[:, :3]; ix = np.frombuffer(blob(h['indices']), np.uint32); keep = [ix[d['first']:d['first'] + d['count']] for d in h['draws'] if d['count'] > 0 and not leafy[d['material']]]
        if keep: tri = v[np.concatenate(keep)].reshape(-1, 3, 3); size = np.floor(tri[..., :2].max(1) / 40) - np.floor(tri[..., :2].min(1) / 40) + 1; yield t['name'], tri[size.prod(1) <= 16384]
def main(hj, pj, reg, out, near=9.0, wide=110):
    H = json.load(open(hj))['surface']; P = np.array([q['origin'] for q in json.load(open(pj))['path']], np.float64) / K; px = P[:, :2]
    so = '/tmp/ground_c.so'; src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ground.c')
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src): subprocess.run(['gcc', '-O3', '-march=native', '-shared', '-fPIC', src, '-o', so], check=True)
    C = ctypes.CDLL(so); ptr = lambda a: a.ctypes.data_as(ctypes.c_void_p); fine = np.concatenate([px[:-1] + (px[1:] - px[:-1]) * t for t in (0, 0.5)] + [px[-1:]]); fz = np.concatenate([P[:-1, 2] + (P[1:, 2] - P[:-1, 2]) * t for t in (0, 0.5)] + [P[-1:, 2]]); tree = cKDTree(fine)
    lo = np.floor(px.min(0) - near - 2); n = np.ceil(px.max(0) + near + 2 - lo).astype(int); first = np.floor(px.min(0) - wide); m = np.ceil(px.max(0) + wide - first).astype(int) + 1
    def grid(corner, W, Ht, per, over): gx, gy = np.meshgrid(corner[0] + np.arange(W) / per, corner[1] + np.arange(Ht) / per); d, at = tree.query(np.stack([gx, gy], -1).reshape(-1, 2).astype(np.float32), workers=1); return d.reshape(gx.shape), (fz[at] - 1.2 + over).reshape(gx.shape).astype(np.float32)
    far, roof = grid(first, m[0], m[1], 1, 7.2); high = np.full(roof.shape, -1000, np.float32); W, Ht = n[0] * PER + 1, n[1] * PER + 1; _, roof2 = grid(lo, W, Ht, PER, 3.0); near2 = np.full(roof2.shape, -1000, np.float32)
    for name, tri in solids(H, reg, px, wide):
        T = tri.astype(np.float64) / K
        for c, per, w, h, r, z in ((first, 1, m[0], m[1], roof, high), (lo, PER, W, Ht, roof2, near2)): q = np.ascontiguousarray(T - [c[0], c[1], 0], np.float32); C.fall(ptr(q), len(q), ctypes.c_float(per), int(w), int(h), ptr(r), ptr(z))
        print(name, len(tri), flush=True)
    high[far > wide] = -1000; cx, cy = np.meshgrid(lo[0] + np.arange(n[0]) + 0.5, lo[1] + np.arange(n[1]) + 0.5); dd, _ = tree.query(np.stack([cx, cy], -1).reshape(-1, 2)); on = dd < near; block = np.where(on, np.cumsum(on) - 1, -1).astype(np.int32)
    ys, xs = np.divmod(np.flatnonzero(on), n[0]); blocks = np.stack([near2[y * PER:y * PER + PER + 1, x * PER:x * PER + PER + 1] for y, x in zip(ys, xs)])
    with open(out, 'wb') as g:
        g.write(b'SGR2'); np.array([n[0], n[1], len(blocks), PER, m[0], m[1], 0, 0], np.int32).tofile(g); np.array([lo[0], lo[1], first[0], first[1]], np.float32).tofile(g); block.tofile(g); blocks.tofile(g); high.tofile(g)
    print('squares of a metre', len(blocks), 'holes', int((blocks < -900).sum()), 'of', blocks.size, 'heights', m, round(os.path.getsize(out) / 1e6, 1), 'MB')
if __name__ == '__main__': main(*sys.argv[1:5])
