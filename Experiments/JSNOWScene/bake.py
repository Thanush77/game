"""Bake stored views of an open high-detail scene (Khronos Sponza) into a JSNOW package for the phone engine.

The scene is path traced ahead of time (Mitsuba 3, CPU), at every reachable lattice point, as six square faces
(colour + inverse forward distance), in exactly the format Experiments/JSNOWCells/Sources/Core.swift reads ('rgba').
The phone then only looks the pictures up: its cost does not depend on how heavy this lighting was.

  python3 bake.py lattice  SCENE.gltf OUT          pick lattice points, write OUT/lattice.json
  python3 bake.py cells    SCENE.gltf OUT [--spp N] [--limit K]   render missing cells into OUT/cells/*.npz (resumable)
  python3 bake.py package  SCENE.gltf OUT          write OUT/sponza.jsnw + OUT/sponza-poses.json
  python3 bake.py check    SCENE.gltf OUT [--views N] [--spp N]   novel views: package look-up vs direct render (MAE /255)
"""
import argparse, json, math, struct, sys, time, zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import scene_load as S

N = 256                                        # face size, as the bundled packages
FWD = np.array([[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)
RGT = np.array([[0, -1, 0], [1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0], [0, -1, 0]], float)
UPV = np.array([[0, 0, 1], [0, 0, 1], [0, 0, 1], [0, 0, 1], [-1, 0, 0], [1, 0, 0]], float)
GRID = [64.0, 64.0, 32.0]                      # 1.6 m apart on the floor plan, eye levels every 0.8 m (floors differ in height)
EYE_ABOVE_FLOOR = (50.0, 82.0)                 # a lattice point is an eye position if a floor is this far below it (1.3-2.1 m)
EXPOSURE = 5.0                                 # Sponza is lit through the open courtyard roof; the galleries are dark at 1.0


def deflate(b): c = zlib.compressobj(9, zlib.DEFLATED, -15); return c.compress(b) + c.flush()
def inflate(b): return zlib.decompress(b, -15)


def face_rays(k, n=N):
    """Unit ray directions of face k, row 0 at the top, in the engine's convention (Core.swift shader / pack.py)."""
    c = (np.arange(n) + 0.5 - n / 2) / (n / 2 - 1)
    a, b = np.meshgrid(c, -c)                                    # a: right, b: up
    d = FWD[k][None, None] + a[..., None] * RGT[k] + b[..., None] * UPV[k]
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


class Baker:
    def __init__(self, gltf):
        import mitsuba as mi
        self.mi = mi; self.parts = S.load(gltf)
        self.scene, _ = S.mitsuba_scene(self.parts)
        # Path tracing plus the guides the denoiser needs: depth (for the stored inverse depth), albedo and shading normal.
        self.integrator = mi.load_dict({'type': 'aov', 'aovs': 'dd.y:depth,alb:albedo,nn:sh_normal', 'integrator': {'type': 'path', 'max_depth': 6}})

    def cast(self, origins, dirs):
        mi = self.mi; o = np.asarray(origins, np.float32); d = np.asarray(dirs, np.float32)
        si = self.scene.ray_intersect(mi.Ray3f(mi.Point3f(o[:, 0], o[:, 1], o[:, 2]), mi.Vector3f(d[:, 0], d[:, 1], d[:, 2])))
        t = np.array(si.t); n = np.stack([np.array(si.n.x), np.array(si.n.y), np.array(si.n.z)], 1)
        return np.where(np.isfinite(t), t, np.inf), n

    def sensor(self, pos, k, spp, n=N):
        mi = self.mi; f = FWD[k]; u = UPV[k]
        fov = math.degrees(2 * math.atan((n / 2) / (n / 2 - 1)))
        return mi.load_dict({'type': 'perspective', 'fov': fov, 'fov_axis': 'x',
                             'to_world': mi.ScalarTransform4f().look_at(origin=list(map(float, pos)), target=list(map(float, pos + f)), up=list(map(float, u))),
                             'film': {'type': 'hdrfilm', 'width': n, 'height': n, 'rfilter': {'type': 'box'}, 'pixel_format': 'rgba'},
                             'sampler': {'type': 'independent', 'sample_count': spp}})

    def render(self, sensor, spp):
        """Linear rgb after denoising (Open Image Denoise, guided by albedo and normals) and distance along each ray (0 = no hit).
        At 32 samples the indoor light that bounces in from the sunlit courtyard is mostly noise without the denoiser."""
        import pyoidn
        a = np.array(self.mi.render(self.scene, sensor=sensor, integrator=self.integrator, spp=spp), np.float32)
        rgb = pyoidn.denoise(np.ascontiguousarray(a[..., :3]), np.ascontiguousarray(np.clip(a[..., 5:8], 0, 1)), np.ascontiguousarray(a[..., 8:11]), hdr=True)
        return np.maximum(rgb, 0), a[..., 4]

    def render_face(self, pos, k, spp):
        return self.render(self.sensor(pos, k, spp), spp)


def lattice(baker):
    v = np.concatenate([p['v'] for p in baker.parts]); lo = np.floor(v.min(0) / GRID); hi = np.ceil(v.max(0) / GRID)
    keys = np.stack(np.meshgrid(*[np.arange(lo[i], hi[i] + 1) for i in range(3)], indexing='ij'), -1).reshape(-1, 3)
    P = keys * GRID; dirs = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    ok = np.ones(len(P), bool); down = None
    for d in dirs:
        t, n = baker.cast(P, np.tile(d, (len(P), 1)))
        facing = (n * np.array(d)).sum(1) < 0                     # we see the front of what we hit: not inside a closed shape
        clear = t > 16
        if d == (0, 0, -1): down = t; ok &= facing & (t >= EYE_ABOVE_FLOOR[0]) & (t <= EYE_ABOVE_FLOOR[1])
        elif d == (0, 0, 1): ok &= clear & (~np.isfinite(t) | facing)      # open sky above is fine
        else: ok &= clear & np.isfinite(t) & facing & (t < 2000)            # walls all round: inside the building
    sky = np.zeros(len(P)); sky[ok] = reaches_sky(baker, P[ok]); lit = ok & (sky > 0.001)
    print('lattice: %d inside, %d of them reachable by daylight (dropped %d in sealed gaps)' % (ok.sum(), lit.sum(), ok.sum() - lit.sum()))
    return keys[lit].astype(int).tolist()


def tone(rgb):
    """Linear light to 8-bit sRGB: exposure, then the ACES filmic fit (Narkowicz 2015), as games tone-map."""
    x = np.asarray(rgb, np.float32) * EXPOSURE; x = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)
    s = np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.clip(x, 0.0031308, None), 1 / 2.4) - 0.055)
    return (np.clip(s, 0, 1) * 255 + 0.5).astype(np.uint8)


def reaches_sky(baker, P, first=192, second=24, seed=3):
    """Share of two-bounce paths from each point that leave the scene. Zero means no daylight can reach the point: it is in a
    sealed gap (Sponza has helper boxes round the building), so a stored view there would be black and nobody can stand there."""
    rng = np.random.default_rng(seed); P = np.asarray(P, float); out = np.zeros(len(P))
    d = rng.normal(size=(first, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
    o = np.repeat(P, first, 0); dd = np.tile(d, (len(P), 1)); t, n = baker.cast(o, dd); esc = ~np.isfinite(t)
    hit = np.isfinite(t); h = o[hit] + dd[hit] * t[hit, None]; nn = n[hit]
    nn = np.where(((nn * dd[hit]).sum(1) > 0)[:, None], -nn, nn)            # face the side the ray came from (two-sided surfaces)
    h = h + nn * 0.5
    e = rng.normal(size=(len(h), second, 3)); e /= np.linalg.norm(e, axis=2, keepdims=True)
    e = np.where(((e * nn[:, None]).sum(2) < 0)[..., None], -e, e)          # into the hemisphere above the surface
    t2, _ = baker.cast(np.repeat(h, second, 0), e.reshape(-1, 3)); esc2 = ~np.isfinite(t2).reshape(-1, second)
    share = np.zeros(len(o)); share[esc] = 1.0; share[hit] = esc2.mean(1)
    return share.reshape(len(P), first).mean(1)


def render_cell(baker, key, spp):
    """Six faces from one lattice point: linear rgb (half floats) and inverse forward depth."""
    pos = np.array(key, float) * GRID; rgb = np.zeros((6, N, N, 3), np.float16); inv = np.zeros((6, N, N), np.float16)
    for k in range(6):
        lin, dist = baker.render_face(pos, k, spp)
        rgb[k] = np.minimum(lin, 60000).astype(np.float16)
        z = dist * (face_rays(k) @ FWD[k])                       # forward distance, as the shader's inverse-depth test uses
        inv[k] = np.where(dist > 0, 1 / np.maximum(z, 1e-3), 0).astype(np.float16)
    return rgb, inv


def cell_colour(z):
    """rgba8 faces of a baked cell (older cells were stored already tone-mapped)."""
    if 'col' in z: return z['col']
    col = np.full(z['rgb'].shape[:3] + (4,), 255, np.uint8); col[..., :3] = tone(z['rgb'].astype(np.float32)); return col


def occupancy(baker, voxel=16, pad=96):
    v = np.concatenate([p['v'] for p in baker.parts]); lo = np.floor((v.min(0) - pad) / voxel) * voxel
    dims = np.ceil((v.max(0) + pad - lo) / voxel).astype(int); solid = np.zeros(dims[::-1], bool)          # z, y, x
    for p in baker.parts:                                       # mark every voxel a triangle passes through (dense samples)
        tri = p['v'][p['f']]; area = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        for i in range(0, len(tri), 20000):
            t = tri[i:i + 20000]; m = np.maximum(3, np.ceil(np.sqrt(area[i:i + 20000]) / (voxel / 3)).astype(int))
            for j in np.unique(m):
                sel = t[m == j]; u, w = np.meshgrid(np.linspace(0, 1, j), np.linspace(0, 1, j)); keep = (u + w) <= 1
                u = u[keep]; w = w[keep]
                pts = sel[:, 0, None] + u[None, :, None] * (sel[:, 1] - sel[:, 0])[:, None] + w[None, :, None] * (sel[:, 2] - sel[:, 0])[:, None]
                idx = np.floor((pts.reshape(-1, 3) - lo) / voxel).astype(int); idx = idx[(idx >= 0).all(1) & (idx < dims).all(1)]
                solid[idx[:, 2], idx[:, 1], idx[:, 0]] = True
    open_bits = np.packbits((~solid).ravel(), bitorder='little').tobytes()       # x fastest, then y, then z (Core.swift isOpen)
    return lo, dims, open_bits


def write_package(baker, out, keys):
    out = Path(out); cells_dir = out/'cells'
    lo, dims, occ = occupancy(baker); occ_d = deflate(occ)
    tris = np.concatenate([p['v'][p['f']] for p in baker.parts]).astype(np.float32); mesh_d = deflate(tris.tobytes())
    blobs = [occ_d, mesh_d]; offset = len(occ_d) + len(mesh_d); cells = []
    for k in keys:
        f = cells_dir/('%d_%d_%d.npz' % tuple(k))
        if not f.exists(): continue
        z = np.load(f); c = deflate(cell_colour(z).tobytes()); d = deflate(z['inv'].tobytes())
        cells.append({'k': [int(x) for x in k], 'c': [offset, len(c)], 'd': [offset + len(c), len(d)]}); blobs += [c, d]; offset += len(c) + len(d)
    centre = np.array([k for k in keys]).mean(0); eye_key = min(keys, key=lambda k: ((np.array(k) - centre) ** 2).sum() + 1e6 * (k[2] != min(x[2] for x in keys)))
    meta = json.loads((out/'lattice.json').read_text())
    header = {'format': 'jsnow-cells-1', 'level': 'sponza', 'grid': GRID, 'eye': [float(x) for x in np.array(eye_key) * GRID], 'colour': 'rgba', 'face': N,
              'background': [0.55, 0.7, 0.9], 'samplesPerPixel': meta.get('spp'), 'exposure': EXPOSURE, 'palette': [0, 0],
              'occupancy': {'origin': [float(x) for x in lo], 'voxel': 16, 'dims': [int(x) for x in dims], 'blob': [0, len(occ_d)]},
              'mesh': {'blob': [len(occ_d), len(mesh_d)], 'triangles': int(len(tris))}, 'cells': cells,
              'source': 'Khronos glTF-Sample-Assets Models/Sponza (Crytek Sponza; CRYENGINE Limited License Agreement); path traced with Mitsuba 3'}
    hj = json.dumps(header, separators=(',', ':')).encode()
    (out/'sponza.jsnw').write_bytes(b'JSNW' + struct.pack('<II', 1, len(hj)) + hj + b''.join(blobs))
    return header, eye_key


def camera_path(keys, steps=240):
    """A timed walk for the phone benchmark: from lattice point to neighbouring lattice point on the ground floor."""
    ground = [k for k in keys if k[2] == min(x[2] for x in keys)]; ks = sorted(ground)
    # snake through the floor plan so consecutive points are neighbours
    rows = {}; [rows.setdefault(k[0], []).append(k) for k in ks]; order = []
    for i, x in enumerate(sorted(rows)): order += sorted(rows[x], key=lambda k: k[1], reverse=bool(i % 2))
    pts = [np.array(k, float) * GRID for k in order]; path = []
    per = max(1, steps // max(1, len(pts) - 1))
    for a, b in zip(pts, pts[1:]):
        yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        for s in range(per): p = a + (b - a) * (s / per); path.append({'origin': [float(x) for x in p], 'angles': [0.0, yaw, 0.0]})
    return path[:steps] if len(path) >= steps else path


def read_package(path):
    raw = Path(path).read_bytes(); hl = struct.unpack('<I', raw[8:12])[0]; h = json.loads(raw[12:12 + hl]); base = 12 + hl
    cells = {}
    for c in h['cells']:
        col = np.frombuffer(inflate(raw[base + c['c'][0]: base + c['c'][0] + c['c'][1]]), np.uint8).reshape(6, h['face'], h['face'], 4)
        inv = np.frombuffer(inflate(raw[base + c['d'][0]: base + c['d'][0] + c['d'][1]]), np.float16).reshape(6, h['face'], h['face']).astype(np.float32)
        cells[tuple(c['k'])] = (np.array(c['k'], float) * h['grid'], col, inv)
    return h, cells


def shade_rgba(P, eye, cells, grid, tol=0.02, count=6, bilinear=False):
    """The phone's fragment shader for full-colour packages, in numpy: each surface point takes the colour of the nearest
    stored view that sees it (inverse-depth test), else the closest match. Cells: nearest first within two lattice steps.
    bilinear: the colour is filtered as the open-world shader does (a linear sampler); otherwise the nearest texel."""
    b = np.round(np.array(eye) / grid).astype(int); cand = []
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            for dz in range(-2, 3):
                k = (b[0] + dx, b[1] + dy, b[2] + dz)
                if k in cells: cand.append((np.linalg.norm(cells[k][0] - eye), k))
    cand = [cells[k] for _, k in sorted(cand)[:count]]
    out = np.zeros((len(P), 3), np.uint8); todo = np.ones(len(P), bool); best = np.full(len(P), np.inf)
    for pos, col, inv in cand:
        rel = P - pos; ar = np.abs(rel)
        face = np.where((ar[:, 0] >= ar[:, 1]) & (ar[:, 0] >= ar[:, 2]), np.where(rel[:, 0] > 0, 0, 2),
                        np.where(ar[:, 1] >= ar[:, 2], np.where(rel[:, 1] > 0, 1, 3), np.where(rel[:, 2] > 0, 4, 5)))
        t = (rel * FWD[face]).sum(1); a = (rel * RGT[face]).sum(1) / t; bb = (rel * UPV[face]).sum(1) / t; n = inv.shape[1]
        x = np.clip(a * (n / 2 - 1) + (n / 2 - .5), 0, n - 1); y = np.clip((n / 2 - .5) - bb * (n / 2 - 1), 0, n - 1)
        x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); x1 = np.minimum(x0 + 1, n - 1); y1 = np.minimum(y0 + 1, n - 1); fx = x - x0; fy = y - y0
        s = inv[face, y0, x0] * (1 - fx) * (1 - fy) + inv[face, y0, x1] * fx * (1 - fy) + inv[face, y1, x0] * (1 - fx) * fy + inv[face, y1, x1] * fx * fy
        err = np.where(s > 0, np.abs(1 / np.maximum(s, 1e-9) - t) / t, 1e8); seen = err <= tol
        if bilinear:
            c = col.astype(np.float32)
            rgb = (c[face, y0, x0, :3] * ((1 - fx) * (1 - fy))[:, None] + c[face, y0, x1, :3] * (fx * (1 - fy))[:, None]
                   + c[face, y1, x0, :3] * ((1 - fx) * fy)[:, None] + c[face, y1, x1, :3] * (fx * fy)[:, None] + 0.5).astype(np.uint8)
        else: rgb = col[face, np.clip(np.round(y), 0, n - 1).astype(int), np.clip(np.round(x), 0, n - 1).astype(int), :3]
        take = todo & (seen | (err < best)); out[take] = rgb[take]
        best = np.where(todo, np.minimum(best, err), best); todo &= ~seen
    return out, float(todo.mean())


def check(baker, out, views, spp, width=320, height=180, fov=60):
    """Novel camera positions between lattice points: the package look-up (what the phone draws) against a direct path
    trace of the same view. Gate from the plan: mean absolute error at most 6 of 255."""
    import mitsuba as mi
    h, cells = read_package(Path(out)/'sponza.jsnw'); keys = list(cells); rng = np.random.default_rng(11); res = []
    for i in range(views):
        k = np.array(keys[int(rng.integers(len(keys)))], float); eye = k * h['grid'] + rng.uniform(-0.45, 0.45, 3) * np.array(h['grid']) * [1, 1, 0]
        yaw = rng.uniform(0, 2 * np.pi); pitch = rng.uniform(-0.25, 0.25)
        f = np.array([np.cos(yaw) * np.cos(pitch), np.sin(yaw) * np.cos(pitch), np.sin(pitch)]); r = np.array([np.sin(yaw), -np.cos(yaw), 0]); u = np.cross(r, f)
        sensor = mi.load_dict({'type': 'perspective', 'fov': fov, 'fov_axis': 'y', 'to_world': mi.ScalarTransform4f().look_at(origin=eye.tolist(), target=(eye + f).tolist(), up=u.tolist()),
                               'film': {'type': 'hdrfilm', 'width': width, 'height': height, 'rfilter': {'type': 'box'}, 'pixel_format': 'rgba'},
                               'sampler': {'type': 'independent', 'sample_count': spp}})
        lin, dist = baker.render(sensor, spp); truth = tone(lin)
        s = height / 2 / np.tan(np.radians(fov) / 2); xs, ys = np.meshgrid(np.arange(width) + .5 - width / 2, height / 2 - (np.arange(height) + .5))
        d = f[None, None] + (xs[..., None] * r + ys[..., None] * u) / s; d /= np.linalg.norm(d, axis=-1, keepdims=True)
        t, _ = baker.cast(np.tile(eye, (width * height, 1)), d.reshape(-1, 3)); hit = np.isfinite(t)
        P = eye + d.reshape(-1, 3) * np.where(hit, t, 0)[:, None]
        got = np.zeros((width * height, 3), np.uint8); got[~hit] = (np.array(h['background']) * 255).astype(np.uint8)
        if hit.any(): got[hit], holes = shade_rgba(P[hit], eye, cells, np.array(h['grid']))
        else: holes = 0.0
        mae = float(np.abs(got.reshape(height, width, 3).astype(int) - truth.astype(int))[hit.reshape(height, width)].mean())
        res.append({'eye': eye.round(1).tolist(), 'yawDeg': round(float(np.degrees(yaw)), 1), 'mae': round(mae, 2), 'holes': round(holes, 4)})
        np.save(Path(out)/f'check-{i}.npy', np.stack([truth, got.reshape(height, width, 3)]))
    m = [r['mae'] for r in res]
    return {'views': res, 'meanMAE': round(float(np.mean(m)), 2), 'worstMAE': max(m), 'gateMAE': 6.0, 'pass': float(np.mean(m)) <= 6.0,
            'note': 'truth is a direct path trace of the same view, denoised the same way as the stored views'}


def pose_sensor(baker, origin, yaw_deg, pitch_deg, width, height, fov, spp):
    """The phone's check-view camera (Core.swift EvalPoses / ViewCamera): eye at the pose origin, yaw about z, Quake pitch
    (positive looks down), vertical field of view `fov`, square pixels, row 0 at the top."""
    mi = baker.mi; yaw = math.radians(yaw_deg); up_pitch = -math.radians(pitch_deg); eye = np.array(origin, float)
    f = np.array([math.cos(yaw) * math.cos(up_pitch), math.sin(yaw) * math.cos(up_pitch), math.sin(up_pitch)]); r = np.array([math.sin(yaw), -math.cos(yaw), 0.0])
    return mi.load_dict({'type': 'perspective', 'fov': fov, 'fov_axis': 'y',
                         'to_world': mi.ScalarTransform4f().look_at(origin=eye.tolist(), target=(eye + f).tolist(), up=np.cross(r, f).tolist()),
                         'film': {'type': 'hdrfilm', 'width': width, 'height': height, 'rfilter': {'type': 'box'}, 'pixel_format': 'rgba'},
                         'sampler': {'type': 'independent', 'sample_count': spp}})


def reference(baker, out, spp):
    """Direct path traces of the poses file's check views, in the layout the phone writes (capture-<pack>.rgb)."""
    q = json.loads((Path(out)/'sponza-poses.json').read_text()); c = q['capture']; data = bytearray()
    for p in q['poses']:
        lin, _ = baker.render(pose_sensor(baker, p['origin'], p['angles'][1], p['angles'][0], c['width'], c['height'], c['fov'], spp), spp)
        data += tone(lin).tobytes()
    (Path(out)/'reference-sponza.rgb').write_bytes(bytes(data)); return len(q['poses'])


def compare(out, phone_file):
    """Phone check views against the direct path traces: mean absolute error per view (0-255), and a side-by-side picture."""
    from PIL import Image
    q = json.loads((Path(out)/'sponza-poses.json').read_text()); w, h = q['capture']['width'], q['capture']['height']; n = len(q['poses'])
    ref = np.frombuffer((Path(out)/'reference-sponza.rgb').read_bytes(), np.uint8).reshape(n, h, w, 3)
    got = np.frombuffer(Path(phone_file).read_bytes(), np.uint8).reshape(-1, h, w, 3)[:n]
    mae = [round(float(np.abs(a.astype(int) - b.astype(int)).mean()), 2) for a, b in zip(got, ref)]
    Image.fromarray(np.concatenate([np.concatenate([g, r], 1) for g, r in zip(got, ref)], 0)).save(Path(out)/'phone-vs-reference.png')
    return {'views': n, 'maePerView': mae, 'meanMAE': round(float(np.mean(mae)), 2), 'gateMAE': 6.0, 'pass': float(np.mean(mae)) <= 6.0,
            'picture': str(Path(out)/'phone-vs-reference.png'), 'layout': 'each row: phone (left), direct path trace (right)'}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('cmd', choices=['lattice', 'cells', 'package', 'check', 'reference', 'compare']); a.add_argument('gltf'); a.add_argument('out')
    a.add_argument('--spp', type=int, default=32); a.add_argument('--limit', type=int, default=0); a.add_argument('--views', type=int, default=12); a.add_argument('--phone', default='')
    x = a.parse_args(); out = Path(x.out); out.mkdir(parents=True, exist_ok=True)
    if x.cmd == 'compare': print(json.dumps(compare(out, x.phone), indent=1)); return
    baker = Baker(x.gltf)
    if x.cmd == 'lattice':
        keys = lattice(baker); (out/'lattice.json').write_text(json.dumps({'grid': GRID, 'keys': keys, 'spp': x.spp}))
        zs = sorted({k[2] for k in keys}); print(len(keys), 'lattice points; eye levels (z keys):', zs)
    elif x.cmd == 'cells':
        meta = json.loads((out/'lattice.json').read_text()); keys = meta['keys']; (out/'cells').mkdir(exist_ok=True); done = 0; t0 = time.time()
        meta['spp'] = x.spp; (out/'lattice.json').write_text(json.dumps(meta))
        for k in keys:
            f = out/'cells'/('%d_%d_%d.npz' % tuple(k))
            if f.exists(): continue
            rgb, inv = render_cell(baker, k, x.spp); np.savez(f, rgb=rgb, inv=inv); done += 1
            print('cell', k, 'done', done, 'avg s', round((time.time() - t0) / done, 1), flush=True)
            if x.limit and done >= x.limit: break
        print('remaining', sum(not (out/'cells'/('%d_%d_%d.npz' % tuple(k))).exists() for k in keys))
    elif x.cmd == 'reference':
        print('reference views', reference(baker, out, x.spp))
    elif x.cmd == 'check':
        print(json.dumps(check(baker, out, x.views, x.spp), indent=1))
    elif x.cmd == 'package':
        keys = json.loads((out/'lattice.json').read_text())['keys']; header, eye = write_package(baker, out, keys)
        path = camera_path([c['k'] for c in header['cells']])
        rng = np.random.default_rng(7); views = []
        for i in range(8):
            p = path[int(rng.integers(len(path)))]; views.append({'origin': p['origin'], 'angles': [0.0, float(rng.uniform(0, 360)), 0.0]})
        (out/'sponza-poses.json').write_text(json.dumps({'viewRows': 152, 'pixelAspect': 1, 'eyeHeight': 0, 'capture': {'width': 717, 'height': 330, 'fov': 60},
                                                         'poses': views, 'path': path}))
        print('package', (out/'sponza.jsnw').stat().st_size, 'bytes,', len(header['cells']), 'cells,', header['mesh']['triangles'], 'triangles; eye key', eye, '; path', len(path))


if __name__ == '__main__': main()
