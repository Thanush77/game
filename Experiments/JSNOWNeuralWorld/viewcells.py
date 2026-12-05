"""View-cell test (synthetic maze): can pixels come from STORAGE instead of from per-frame rendering?

Stored once ("prepare"): at grid nodes, a 360-degree colour panorama plus per-pixel distance.
At play time for an arbitrary camera: take the 4 nearest visible nodes, move their stored points to the new
camera (re-projection with a depth test), fill the few remaining holes. No scene rendering happens at play
time, so the play-time cost depends on the stored resolution only, never on how expensive the stored pixels
were to produce. Compared against ground truth and against lookup WITHOUT depth (nearest panorama, rotated).

Scope: a procedural textured maze with view-independent shading. Not a game, not GTA, not a phone
measurement; moving objects, specular/fog and codec loss are not tested here.
"""
import argparse, json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

PW, PH, TW, TH, FOV, K = 1024, 512, 192, 108, np.pi/2, 4
GATE = {'spacing': .25, 'maxMAE': 6.0, 'minGainOverNoDepthLookup': 3.0}   # fixed before the first run


def make_world(n, seed):
    g = np.random.default_rng(seed).random((n, n)) < .25
    g[0] = g[-1] = True; g[:, 0] = g[:, -1] = True
    return g


def trace(g, o, d):
    """Exact ray casting: colour (0-255) and distance for unit directions d from point o."""
    n = g.shape[0]; N = len(d)
    dx, dy, dz = (np.where(np.abs(c) < 1e-9, 1e-9, c) for c in d.T)
    tz = np.where(dz < 0, -o[2]/dz, (1-o[2])/dz); tdx, tdy = np.abs(1/dx), np.abs(1/dy)
    cx, cy = int(np.floor(o[0])), int(np.floor(o[1]))
    ix = np.full(N, cx); iy = np.full(N, cy); sx = np.where(dx > 0, 1, -1); sy = np.where(dy > 0, 1, -1)
    tmx = np.where(dx > 0, cx+1-o[0], o[0]-cx)*tdx; tmy = np.where(dy > 0, cy+1-o[1], o[1]-cy)*tdy
    tw = np.full(N, np.inf); xside = np.zeros(N, bool); done = np.zeros(N, bool)
    for _ in range(4*n):
        sxm = tmx < tmy; t = np.where(sxm, tmx, tmy); live = ~done
        ix = np.where(live & sxm, ix+sx, ix); iy = np.where(live & ~sxm, iy+sy, iy)
        hit = live & g[np.clip(ix, 0, n-1), np.clip(iy, 0, n-1)]
        tw = np.where(hit, t, tw); xside = np.where(hit, sxm, xside); done |= hit | (t > tz)
        tmx = np.where(sxm, tmx+tdx, tmx); tmy = np.where(~sxm, tmy+tdy, tmy)
        if done.all(): break
    wall = tw <= tz; t = np.minimum(tw, tz); p = o + d*t[:, None]; fx, fy, fz = p.T
    light = .65 + .35*np.sin(fx*.9+.3)*np.cos(fy*.7)
    h = ((ix*73856093) ^ (iy*19349663)) & 1023
    base = .35 + .5*np.stack([(h*.37) % 1, (h*.61) % 1, (h*.83) % 1], 1)
    u = np.where(xside, fy, fx) % 1; row = np.floor(fz*4)
    mortar = (((u*2 + .5*(row % 2)) % 1) < .06) | ((fz*4) % 1 < .1)
    wcol = base*np.where(mortar, .45, 1.)[:, None]*np.where(xside, .8, 1.)[:, None]
    chk = ((np.floor(fx*2)+np.floor(fy*2)) % 2 > 0)[:, None]
    fcol = np.where(dz[:, None] < 0, np.where(chk, [.55, .5, .42], [.3, .3, .34]), np.where(chk, [.2, .26, .42], [.16, .2, .3]))
    return (np.where(wall[:, None], wcol, fcol)*light[:, None]*255).clip(0, 255), t


def pano_dirs():
    lon = (np.arange(PW)+.5)/PW*2*np.pi - np.pi; lat = np.pi/2 - (np.arange(PH)+.5)/PH*np.pi
    lon, lat = np.meshgrid(lon, lat)
    return np.stack([np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)], -1).reshape(-1, 3)


def basis(yaw, pitch):
    f = np.array([np.cos(yaw)*np.cos(pitch), np.sin(yaw)*np.cos(pitch), np.sin(pitch)])
    r = np.array([np.sin(yaw), -np.cos(yaw), 0.]); return f, r, np.cross(r, f)


def view_dirs(yaw, pitch):
    f, r, u = basis(yaw, pitch); k = np.tan(FOV/2)
    x = ((np.arange(TW)+.5)/TW*2-1)*k; y = -((np.arange(TH)+.5)/TH*2-1)*k*TH/TW
    x, y = np.meshgrid(x, y); d = f + x[..., None]*r + y[..., None]*u
    return (d/np.linalg.norm(d, axis=-1, keepdims=True)).reshape(-1, 3)


def reproject(pose, cells, dirs):
    """cells: [(position, colour uint8 [P,3], distance float32 [P])]. Returns image [TH*TW,3] and hole mask."""
    o, yaw, pitch = pose; f, r, u = basis(yaw, pitch); k = np.tan(FOV/2)
    pts = np.concatenate([c[0] + dirs*c[2][:, None] for c in cells]); col = np.concatenate([c[1] for c in cells])
    v = pts - o; zc = v@f; ok = zc > .02; zs = np.where(ok, zc, 1.)
    px = np.where(ok, (v@r/zs/k+1)/2*TW - .5, -9.); py = np.where(ok, (1 - v@u/zs/(k*TH/TW))/2*TH - .5, -9.)
    x0 = np.floor(px).astype(int); y0 = np.floor(py).astype(int)
    zb = np.full(TH*TW, np.inf); passes = []
    for ax in (0, 1):
        for ay in (0, 1):                                          # 2x2 footprint per stored point
            xi = x0+ax; yi = y0+ay; m = ok & (xi >= 0) & (xi < TW) & (yi >= 0) & (yi < TH)
            idx = yi[m]*TW + xi[m]; np.minimum.at(zb, idx, zc[m]); passes.append((idx, m))
    img = np.zeros((TH*TW, 3))
    for idx, m in passes:
        win = zc[m] <= zb[idx]; img[idx[win]] = col[m][win]
    return img, ~np.isfinite(zb)


def fill(img, hole):
    img = img.reshape(TH, TW, 3).copy(); hole = hole.reshape(TH, TW).copy()
    for _ in range(TW):
        if not hole.any(): break
        pi = np.pad(img, ((1, 1), (1, 1), (0, 0))); pv = np.pad(~hole, 1).astype(float)
        acc = np.zeros_like(img); cnt = np.zeros((TH, TW))
        for dy, dx in ((0, 1), (2, 1), (1, 0), (1, 2)):
            w = pv[dy:dy+TH, dx:dx+TW]; acc += pi[dy:dy+TH, dx:dx+TW]*w[..., None]; cnt += w
        new = hole & (cnt > 0); img[new] = acc[new]/cnt[new][:, None]; hole &= ~new
    return img


def no_depth_lookup(cell, d):
    lon = np.arctan2(d[:, 1], d[:, 0]); lat = np.arcsin(np.clip(d[:, 2], -1, 1))
    c = np.floor((lon+np.pi)/(2*np.pi)*PW).astype(int) % PW; r = np.clip(np.floor((np.pi/2-lat)/np.pi*PH).astype(int), 0, PH-1)
    return cell[1].reshape(PH, PW, 3)[r, c].astype(float)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True); p.add_argument('--poses', type=int, default=20)
    p.add_argument('--size', type=int, default=12); p.add_argument('--seed', type=int, default=7)
    a = p.parse_args(); g = make_world(a.size, a.seed); rng = np.random.default_rng(a.seed+1); dirs = pano_dirs()
    free = np.argwhere(~g); poses = []
    for _ in range(a.poses):
        c = free[rng.integers(len(free))]
        poses.append((np.array([c[0]+rng.uniform(.15, .85), c[1]+rng.uniform(.15, .85), rng.uniform(.4, .6)]),
                      rng.uniform(-np.pi, np.pi), rng.uniform(-.25, .25)))
    truths = [trace(g, o, view_dirs(y, pt))[0] for o, y, pt in poses]
    results, preview = {}, []
    for s in (1., .5, .25):
        nodes = np.array([(x, y, .5) for x in np.arange(s/2, a.size, s) for y in np.arange(s/2, a.size, s) if not g[int(x), int(y)]])
        cache, rows = {}, {'mae': [], 'psnr': [], 'holes': [], 'lookupMAE': [], 'lookupPSNR': []}
        for (o, yaw, pitch), truth in zip(poses, truths):
            dist = np.linalg.norm(nodes - o, axis=1); order = np.argsort(dist)[:40]; chosen = []
            for j in order:                                         # nearest nodes with a clear line to the camera
                if trace(g, o, ((nodes[j]-o)/max(dist[j], 1e-9))[None])[1][0] >= dist[j]-1e-6: chosen.append(int(j))
                if len(chosen) == K: break
            chosen = chosen or [int(order[0])]
            for j in chosen:
                if j not in cache:
                    rgb, t = trace(g, nodes[j], dirs); cache[j] = (nodes[j], rgb.round().astype(np.uint8), t.astype(np.float32))
            img, hole = reproject((o, yaw, pitch), [cache[j] for j in chosen], dirs)
            out = fill(img, hole).reshape(-1, 3); look = no_depth_lookup(cache[chosen[0]], view_dirs(yaw, pitch))
            psnr = lambda x: float(10*np.log10(255**2/max(((x-truth)**2).mean(), 1e-9)))
            rows['mae'].append(float(np.abs(out-truth).mean())); rows['psnr'].append(psnr(out)); rows['holes'].append(float(hole.mean()))
            rows['lookupMAE'].append(float(np.abs(look-truth).mean())); rows['lookupPSNR'].append(psnr(look))
            if s == GATE['spacing'] and len(preview) < 4: preview.append(np.concatenate([truth, out, look]).reshape(3, TH, TW, 3))
        results[str(s)] = {'nodesInMap': int(len(nodes)), 'nodesRendered': len(cache), 'rawBytesPerNode': PW*PH*5,
                           'viewCellMAE': float(np.mean(rows['mae'])), 'viewCellWorstMAE': float(np.max(rows['mae'])),
                           'viewCellPSNR': float(np.mean(rows['psnr'])), 'holeFractionBeforeFill': float(np.mean(rows['holes'])),
                           'noDepthLookupMAE': float(np.mean(rows['lookupMAE'])), 'noDepthLookupPSNR': float(np.mean(rows['lookupPSNR']))}
        print(s, json.dumps(results[str(s)]), flush=True)
    r = results[str(GATE['spacing'])]; gain = r['noDepthLookupMAE']/max(r['viewCellMAE'], 1e-9)
    passed = r['viewCellMAE'] <= GATE['maxMAE'] and gain >= GATE['minGainOverNoDepthLookup']
    a.out.mkdir(parents=True, exist_ok=True)
    if preview:
        sheet = np.concatenate([np.concatenate(list(q), 1) for q in preview], 0)
        Image.fromarray(sheet.round().clip(0, 255).astype(np.uint8)).save(a.out/'preview-truth_viewcells_nodepth.png')
    receipt = {'kind': 'jsnow-viewcell-synthetic-test', 'createdUTC': datetime.now(timezone.utc).isoformat(),
               'panorama': [PW, PH], 'target': [TW, TH], 'nodesPerView': K, 'poses': a.poses, 'mapCells': a.size, 'seed': a.seed,
               'gate': GATE, 'gainOverNoDepthLookup': gain, 'verdict': 'PASSED' if passed else 'FAILED', 'bySpacing': results,
               'scope': 'synthetic static maze, view-independent shading, lossless storage; not a game, not GTA, not a phone measurement'}
    (a.out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n'); print('VERDICT', receipt['verdict'], 'gain', round(gain, 2))


if __name__ == '__main__': main()
