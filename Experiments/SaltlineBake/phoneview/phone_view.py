#!/usr/bin/env python3
"""SALTLINE phone view: frames of a PUBLISHED level's own data (the files the phone streams), drawn here without a phone.

  python3 phone_view.py STREAM_COMMIT [--views 0.1,0.5,0.9] [--width 1434 --height 660] [--out DIR] [--reach 260]

What it shows: the level's triangles, its pictures (cut-outs cut), its baked light and sun shadows, the sun term and exposure as
the phone's surface shader adds them, the backdrop behind. What it does NOT show: the car, reflections, the wet road, the sea's
shine, leaves' translucency, the camera's bloom and grade. So it answers "is the level's data right" (plants, ground, light,
exposure, holes), not "is the phone's picture finished".
Files come from the level's commit on GitHub through `gh api` and are kept in --cache.
"""
import argparse, ctypes, io, json, math, os, struct, subprocess, sys, zlib
from pathlib import Path
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'ProvingGround' / 'world'))
import compact_light as CL

ap = argparse.ArgumentParser(); ap.add_argument('sha'); ap.add_argument('--views', default='0.08,0.35,0.62,0.9'); ap.add_argument('--width', type=int, default=1434)
ap.add_argument('--height', type=int, default=660); ap.add_argument('--out', default='.'); ap.add_argument('--cache', default='/tmp/phoneview-cache')
ap.add_argument('--reach', type=float, default=260.0); ap.add_argument('--fov', type=float, default=58.0); ap.add_argument('--ss', type=int, default=2)
ap.add_argument('--dump', action='store_true', help='also save each view before the tone curve (light, colour, masks) for trying curves and shading without drawing again')
ap.add_argument('--old-shade', action='store_true', help='daylight shade and leaves as the engine drew them before 23 December')
ap.add_argument('--repo', default='Thanush77/game'); ap.add_argument('--turn', type=float, default=0.0, help='degrees to look left of the road'); ap.add_argument('--back', type=float, default=5.9); ap.add_argument('--up', type=float, default=1.75)
a = ap.parse_args()
cache = Path(a.cache) / a.sha[:12]; (cache / 'regions').mkdir(parents=True, exist_ok=True); (cache / 'viewer').mkdir(exist_ok=True); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
so = Path('/tmp/phoneview-raster.so')
if not so.exists(): subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', str(HERE / 'raster.c'), '-o', str(so)], check=True)
lib = ctypes.CDLL(str(so))

tree = {}
for line in subprocess.run(['gh', 'api', f'repos/{a.repo}/git/trees/{a.sha}?recursive=1', '-q', '.tree[] | select(.type=="blob") | [.path,.sha,.size] | @tsv'], capture_output=True, text=True, check=True).stdout.splitlines():
    p, s, n = line.split('\t'); tree[p] = (s, int(n))
def fetch(rel):
    f = cache / rel
    if f.exists() and f.stat().st_size > 0: return f
    names = [f'saltline.stream/{rel}'] if f'saltline.stream/{rel}' in tree else sorted(k for k in tree if k.startswith(f'saltline.stream/{rel}.part'))
    if not names: raise FileNotFoundError(rel)
    with open(str(f) + '.tmp', 'wb') as o:
        for nm in names:
            r = subprocess.run(['gh', 'api', '-H', 'Accept: application/vnd.github.raw', f'repos/{a.repo}/git/blobs/{tree[nm][0]}'], capture_output=True, check=True); o.write(r.stdout)
    os.replace(str(f) + '.tmp', f); return f

raw = fetch('base.jsnw').read_bytes(); n = struct.unpack('<I', raw[8:12])[0]; sf = json.loads(raw[12:12 + n])['surface']; del raw
skyrad = np.array(sf.get('sky', [0.3, 0.35, 0.5]), np.float32); sun = np.array(sf['sunTravels'], np.float32); sirr = np.array(sf['sunIrradiance'], np.float32); expo = float(sf['exposure']); coded = sf.get('sunCode') == 'distance'
poses = json.loads(fetch('openworld-poses.json').read_text()); path = poses.get('path') or poses['poses']
sj = json.loads(fetch('sky.json').read_text()); sky = np.asarray(Image.open(fetch('sky.jpg')).convert('RGB')); SH, SW = sky.shape[:2]
su = sj['sunPixel'][0]; saz = math.radians(sj['sunAzimuthDeg']); band = sj.get('band'); lift = bool(sj.get('day')) and not sj.get('exposed')
IN = 39.37
_blur = None
def sky_lin(d, keep=0.6):           # the backdrop as light, blurred (what a rough mirror shows of it), toward directions d
    global _blur
    if _blur is None:
        import cv2
        _blur = {}
        for f in (32, 4):
            sm = cv2.resize(sky, (max(SW // f, 8), max(SH // f, 4)), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
            if lift: sm = 1 - (1 - sm) ** 2.2
            _blur[f] = sm
    B = _blur[4 if keep >= 1.0 else 32]          # (water: a nearly sharp mirror; a road: a rough one)
    az = np.arctan2(d[:, 1], d[:, 0]); el = np.arcsin(np.clip(d[:, 2], -1, 1)); h, w = B.shape[:2]
    uu = ((su / SW - (((az - saz + np.pi) % (2 * np.pi)) - np.pi) / (2 * np.pi)) % 1.0) * w
    vv = np.clip((math.radians(band[1]) - el) / math.radians(band[1] - band[0]), 0, 0.999) * h if band else np.clip(0.5 - el / np.pi, 0, 0.999) * h
    e = B[vv.astype(int), uu.astype(int) % w] ** 2.2 * 1.5; g = (e @ np.array([0.3, 0.59, 0.11], np.float32))[:, None]
    return g + (e - g) * keep
DAY = bool(sj.get('day'))
_pic = {}
def picture(mi):
    if mi not in _pic:
        m = sf['materials'][mi]; b = fetch(f"regions/{m['region']}.jsnr").read_bytes()
        if b[:4] == b'JSTX':            # packed for the phone's GPU: the bake keeps a plain copy beside the level, named by this file's hash
            import hashlib
            key = hashlib.sha256(b).hexdigest()[:20]; ext = 'png' if f'saltline.stream/viewer/{key}.png' in tree else 'jpg'
            b = fetch(f'viewer/{key}.{ext}').read_bytes()
        _pic[mi] = np.ascontiguousarray(np.asarray(Image.open(io.BytesIO(b)).convert('RGBA')))
    return _pic[mi]
def tone(x):
    x = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.clip(x, 0.0031308, None), 1 / 2.4) - 0.055)
def bil(img, u, v, wrap):
    H, W = img.shape[:2]; x = u * W - .5; y = v * H - .5; x0 = np.floor(x).astype(np.int64); y0 = np.floor(y).astype(np.int64); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    if wrap: X0, X1, Y0, Y1 = x0 % W, (x0 + 1) % W, y0 % H, (y0 + 1) % H
    else: X0, X1, Y0, Y1 = np.clip(x0, 0, W - 1), np.clip(x0 + 1, 0, W - 1), np.clip(y0, 0, H - 1), np.clip(y0 + 1, 0, H - 1)
    q = img if img.ndim == 3 else img[..., None]
    return (q[Y0, X0] * (1 - fx) + q[Y0, X1] * fx) * (1 - fy) + (q[Y1, X0] * (1 - fx) + q[Y1, X1] * fx) * fy
def reach(x, w=0.06):
    if not coded: return x
    t = np.clip((x - 0.5 + w) / (2 * w), 0, 1); return t * t * (3 - 2 * t)

W, H = a.width * a.ss, a.height * a.ss; focal = H / 2 / math.tan(math.radians(a.fov) / 2); NM = len(sf['materials'])
for vi, frac in enumerate(float(x) for x in a.views.split(',')):
    p = path[int(frac * (len(path) - 1))]; yaw = math.radians(p['angles'][1]); f = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    # the game's chase camera: behind the car and above the road (the pose's own height is the driver's eye; the road is below it)
    road_z = p['origin'][2] / IN - float(poses.get('eyeHeight', 1.2 * IN)) / IN if poses.get('eyeHeight', 0) > 3 else p['origin'][2] / IN - 1.2
    eye = np.array([p['origin'][0] / IN, p['origin'][1] / IN, road_z + a.up]) - f * a.back
    yt = yaw + math.radians(a.turn); fw = np.array([math.cos(yt), math.sin(yt), 0.0]) + np.array([0, 0, -0.10 if a.turn == 0 else 0.12]); fw /= np.linalg.norm(fw); rt = np.cross(fw, [0, 0, 1.0]); rt /= np.linalg.norm(rt); up = np.cross(rt, fw)
    R = np.stack([rt, up, fw]).astype(np.float32)
    zb = np.full(W * H, 1e30, np.float32); om = np.full(W * H, -1, np.int32); ot = np.full(W * H, -1, np.int32); oa = np.zeros((W * H, 7), np.float32)
    tiles = {}
    for k, t in enumerate(sf['tiles']):
        lo, hi = np.array(t['bounds'][0]) / IN, np.array(t['bounds'][1]) / IN
        d = np.maximum(np.maximum(lo[:2] - eye[:2], eye[:2] - hi[:2]), 0); c = (lo + hi) / 2 - eye
        if np.hypot(*d) > a.reach or (c @ fw < -40 and np.hypot(*d) > 30): continue
        b = fetch(f"regions/{t['name']}.jsnr").read_bytes(); th, base, rawf = CL.read_tile(b)
        V = np.frombuffer(rawf(th['vertices']['blob']), np.float32).reshape(-1, 10); I = np.ascontiguousarray(np.frombuffer(rawf(th['indices']['blob']), np.uint32))
        tm = np.zeros(len(I) // 3, np.int32)
        for dr in th['draws']: tm[dr['first'] // 3:(dr['first'] + dr['count']) // 3] = dr['material']
        L = CL.tile_light(th, rawf); tiles[k] = L
        P = np.ascontiguousarray(((V[:, :3] / IN - eye.astype(np.float32)) @ R.T).astype(np.float32)); A = np.ascontiguousarray(V[:, 3:10][:, [3, 4, 5, 6, 0, 1, 2]])      # u v lu lv nx ny nz
        al = (ctypes.c_void_p * NM)(); aw = np.zeros(NM, np.int32); ah = np.zeros(NM, np.int32); keep = []
        for mi in np.unique(tm):
            if sf['materials'][mi]['masked']:
                pc = picture(int(mi)); pl = np.ascontiguousarray(pc[..., 3]); keep.append(pl); al[mi] = pl.ctypes.data; aw[mi] = pl.shape[1]; ah[mi] = pl.shape[0]
        lib.raster(W, H, ctypes.c_float(focal), P.ctypes.data_as(ctypes.c_void_p), A.ctypes.data_as(ctypes.c_void_p), I.ctypes.data_as(ctypes.c_void_p), len(tm), tm.ctypes.data_as(ctypes.c_void_p),
                   al, aw.ctypes.data_as(ctypes.c_void_p), ah.ctypes.data_as(ctypes.c_void_p), k, zb.ctypes.data_as(ctypes.c_void_p), om.ctypes.data_as(ctypes.c_void_p), ot.ctypes.data_as(ctypes.c_void_p), oa.ctypes.data_as(ctypes.c_void_p))
        del V, I, P, A, b
    hit = om >= 0; col = np.zeros((W * H, 3), np.float32)
    if a.dump: D = {'lin': np.zeros((W * H, 3), np.float32), 'alb': np.zeros((W * H, 3), np.float32), 'ind': np.zeros((W * H, 3), np.float32), 'leaf': np.zeros(W * H, bool), 'nz': np.zeros(W * H, np.float32), 'nv': np.zeros(W * H, np.float32), 'sunlit': np.zeros(W * H, np.float32), 'mat': np.zeros(W * H, np.uint16)}
    xs, ys = np.meshgrid(np.arange(W) + .5 - W / 2, H / 2 - (np.arange(H) + .5)); dirs = (xs[..., None] * rt + ys[..., None] * up) / focal + fw; dirs /= np.linalg.norm(dirs, axis=-1, keepdims=True); dirs = dirs.reshape(-1, 3).astype(np.float32)
    nn = oa[:, 4:7]; nn = nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-6); nn = np.where(((nn * dirs).sum(1) > 0)[:, None], -nn, nn)
    for k, L in tiles.items():
        st = hit & (ot == k)
        if not st.any(): continue
        ix = np.nonzero(st)[0]; Lt = bil(L, oa[ix, 2], oa[ix, 3], False); alb = np.zeros((len(ix), 3), np.float32)
        for mi in np.unique(om[ix]):
            q = om[ix] == mi; pc = picture(int(mi)); s = bil(pc[..., :3].astype(np.float32) / 255, oa[ix[q], 0], oa[ix[q], 1], True)
            alb[q] = np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)
        cosl = np.maximum(nn[ix] @ (-sun), 0)[:, None]; ind = Lt[:, :3].copy(); sunf = np.ones((len(ix), 1), np.float32)
        steel = np.array([('steel' in sf['materials'][int(mi)]['name']) or sf['materials'][int(mi)]['name'].endswith('post') for mi in om[ix]]) & (DAY and not a.old_shade)
        if steel.any(): alb[steel] = np.minimum(alb[steel] * 2.2, 1) * 0.7          # weathered zinc at mid-day, mostly matt (Surface.swift does the same; its dull mirror of the sky is not drawn here)
        # the shadow's edge: sharp on most things; on the road and the ground at mid-day a hand's width soft (Surface.swift's w), so the
        # shade of palm crowns falls as soft dapples, not as hard blots the size of the light's texels
        soft = np.array([sf['materials'][int(mi)]['name'].startswith(('road_', 'ground_')) for mi in om[ix]]) & (DAY and not a.old_shade)
        rch = reach(Lt[:, 3], np.where(soft, 0.16, 0.06).astype(np.float32))
        # leaves, as the phone's surface shader treats them: a floor of sky light in deep shade, lit from either side, their own green
        leaf = np.array([sf['materials'][int(mi)].get('kind') == 'foliage' for mi in om[ix]])
        if leaf.any():
            ind[leaf] = np.maximum(ind[leaf] * 1.35, skyrad * 0.2); cosl[leaf] = 0.3 + 0.7 * np.abs(nn[ix][leaf] @ (-sun))[:, None]; sunf[leaf] = 0.6
            if not DAY: g = (alb[leaf] @ np.array([0.3, 0.59, 0.11], np.float32))[:, None]; alb[leaf] = np.maximum(g + (alb[leaf] - g) * 1.15, 0) * 0.85
        if DAY and not a.old_shade:          # daylight shade drawn up toward the open sky's light (Surface.swift does the same)
            e0 = skyrad * np.pi; ind = np.where(ind < e0, e0 * np.power(np.maximum(ind, 1e-4) / e0, 0.6), ind)
        lin = alb / np.pi * (ind + sirr * cosl * sunf * rch[:, None])
        if leaf.any():
            vs = np.clip(-(dirs[ix][leaf] @ (-sun)) * -1.0, 0, 1)            # looking toward the sun
            lin[leaf] = lin[leaf] * (1 - 0.25 * np.clip(vs * 1.15, 0, 1)[:, None] ** 2) + alb[leaf] ** 2 * sirr * rch[leaf][:, None] * (vs[:, None] ** 5) * 0.22
        if leaf.any() and DAY and not a.old_shade:          # the sky's sheen on a leaf's waxy face at mid-day
            nvl = np.abs((nn[ix][leaf] * dirs[ix][leaf]).sum(1))[:, None]; face = np.clip((alb[leaf] @ np.array([0.3, 0.59, 0.11], np.float32))[:, None] * 5, 0, 1)
            lin[leaf] += ind[leaf] / np.pi * 1.6 * (0.05 + 0.3 * (1 - nvl) ** 4) * (0.35 + 0.65 * face) * 0.9
        road = np.array([sf['materials'][int(mi)]['name'].startswith('road_') for mi in om[ix]])
        if road.any() and DAY and not a.old_shade:          # dry asphalt mirrors the sky at a glancing angle (Surface.swift does the same)
            nr = nn[ix][road]; dv = dirs[ix][road]; nvr = np.abs((nr * dv).sum(1))[:, None]; rr = dv - 2 * (nr * dv).sum(1)[:, None] * nr; rr[:, 2] = np.abs(rr[:, 2]); rr /= np.linalg.norm(rr, axis=1, keepdims=True)
            lin[road] += sky_lin(rr) * (0.03 + 0.3 * (1 - nvr) ** 4)
        water = np.array([sf['materials'][int(mi)].get('kind') == 'water' for mi in om[ix]])
        if water.any():          # the sea mirrors the sky by its angle to the eye (flat here: the phone adds swell, chop, foam and the sun's glitter)
            dv = dirs[ix][water]; nr = np.tile(np.array([0, 0, 1], np.float32), (len(dv), 1)); nvr = np.abs(dv[:, 2])[:, None]; rr = dv.copy(); rr[:, 2] = np.abs(rr[:, 2])
            lin[water] += sky_lin(rr, 1.0) * (0.04 + 0.96 * (1 - nvr) ** 5) * np.array([0.9, 0.92, 0.94], np.float32)
        col[ix] = tone(lin * expo)
        if a.dump:
            D['lin'][ix] = lin; D['alb'][ix] = alb; D['ind'][ix] = ind; D['leaf'][ix] = leaf; D['nz'][ix] = nn[ix, 2]; D['nv'][ix] = np.abs((nn[ix] * dirs[ix]).sum(1)); D['sunlit'][ix] = (rch * cosl[:, 0]); D['mat'][ix] = om[ix]
    az = np.arctan2(dirs[:, 1], dirs[:, 0]); el = np.arcsin(np.clip(dirs[:, 2], -1, 1))
    uu = (su - (((az - saz + np.pi) % (2 * np.pi)) - np.pi) / (2 * np.pi) * SW) % SW
    vv = np.clip((math.radians(band[1]) - el) / math.radians(band[1] - band[0]) * SH, 0, SH - 1) if band else np.clip(SH / 2 - el / np.pi * SH, 0, SH - 1)
    sk = sky[vv.astype(int), uu.astype(int) % SW].astype(np.float32) / 255
    if lift: sk = 1 - (1 - sk) ** 2.2                    # (the first daylight backdrop was saved too dark; the phone lifts it the same way)
    col[~hit] = sk[~hit]
    if a.dump: np.savez(out / f'phone-view-{vi}.npz', hit=hit, sky=sk.astype(np.float32), expo=expo, names=np.array([m['name'] for m in sf['materials']]), skyrad=skyrad, sirr=sirr, W=W, H=H, ss=a.ss, **{k: (v.astype(np.float16) if v.dtype == np.float32 else v) for k, v in D.items()})
    img = (np.clip(col, 0, 1).reshape(a.height, a.ss, a.width, a.ss, 3).mean((1, 3)) * 255 + 0.5).astype(np.uint8)
    fn = out / f'phone-view-{vi}.jpg'; Image.fromarray(img).save(fn, quality=90)
    print('view', vi, 'at', [round(float(x), 1) for x in eye], 'tiles', len(tiles), 'covered', round(float(hit.mean()), 3), '->', fn, flush=True)
