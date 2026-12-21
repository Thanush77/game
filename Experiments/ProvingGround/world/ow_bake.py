"""God's Eye bake of the open-world level (ow_world.py) into a JSNOW package: stored views every lattice step along the road,
path traced (Mitsuba 3) and denoised (Open Image Denoise). Colour alpha carries how much of each pixel's light comes straight
from the sun (0-250 = share 0-1), or 255 where the surface glows at night (windows, street lamps), so the phone can run a full
day and night over the baked light: sunlight fades, sunset tints it, windows and lamps light up.

  python3 ow_bake.py lattice OUT            lattice points along the road (OUT/lattice.json)
  python3 ow_bake.py cells   OUT [--spp N] [--limit K] [--part I/N]   render missing cells (resumable, splittable)
  python3 ow_bake.py package OUT            OUT/openworld.jsnw + OUT/openworld-poses.json (5-minute ride)
  python3 ow_bake.py check   OUT [--views N]   package look-up against a direct path trace from between lattice points
  python3 ow_bake.py look    OUT X Y Z YAW  one direct render, for eyeballing the level
"""
import argparse, json, math, struct, sys, time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'JSNOWScene'))
import bake as B

GRID = [256.0, 256.0, 64.0]
EYE = 95.0                                       # rider's eye above the road (2.4 m: on horseback)
WALK_EYE = 64.0                                  # on foot (1.63 m)
SUN = np.array([0.52, 0.42, -0.74]); SUN /= np.linalg.norm(SUN)     # direction the sunlight travels
SUN_IRR = np.array([3.3, 3.1, 2.8]); SKY = np.array([0.16, 0.22, 0.34])
EXPOSURE = 1.3
SPEED_MS = 11.0                                  # gallop
WALK_MS = 1.6
def srgb_lin(c): return np.power(np.asarray(c, float), 2.2)


class Baker:
    def __init__(self, out):
        import mitsuba as mi
        mi.set_variant('llvm_ad_rgb'); self.mi = mi
        z = np.load(Path(out)/'world.npz'); infos = [json.loads(s) for s in z['parts']]
        d = {'type': 'scene'}; self.emissive = []; self.foliage = []; self.water = []; self.parts = []
        cmap = z['cmap'].astype(np.float32) / 65535; road = z['roadtex'].astype(np.float32) / 65535
        for i, info in enumerate(infos):
            v = z[f'v{i}']; f = z[f'f{i}']; uv = z[f'uv{i}'] if f'uv{i}' in z else None; nn = z[f'n{i}'] if f'n{i}' in z else None
            self.parts.append({'v': v, 'f': f})
            mesh = mi.Mesh(info['name'], vertex_count=len(v), face_count=len(f), has_vertex_normals=nn is not None, has_vertex_texcoords=uv is not None)
            p = mi.traverse(mesh); p['vertex_positions'] = mi.Float(v.ravel()); p['faces'] = mi.UInt(f.ravel().astype(np.uint32))
            if uv is not None: p['vertex_texcoords'] = mi.Float(uv.ravel())
            if nn is not None: p['vertex_normals'] = mi.Float(nn.ravel())
            p.update()
            m = info['mat']; t = m['type']
            if t == 'colourmap': bsdf = {'type': 'diffuse', 'reflectance': {'type': 'bitmap', 'bitmap': mi.Bitmap(cmap), 'raw': True, 'filter_type': 'bilinear'}}
            elif t == 'road': bsdf = {'type': 'diffuse', 'reflectance': {'type': 'bitmap', 'bitmap': mi.Bitmap(road), 'raw': True}}
            elif t in ('glass_dark', 'water'): bsdf = {'type': 'plastic', 'diffuse_reflectance': {'type': 'rgb', 'value': srgb_lin(m['rgb']).tolist()}, 'int_ior': 1.5 if t == 'glass_dark' else 1.33}
            else: bsdf = {'type': 'diffuse', 'reflectance': {'type': 'rgb', 'value': srgb_lin(m['rgb']).tolist()}}
            mesh.set_bsdf(mi.load_dict({'type': 'twosided', 'bsdf': bsdf})); d[f'm{i:02d}'] = mesh
            if info['emissive']: self.emissive.append(f'm{i:02d}')
            if info['name'].startswith('crowns'): self.foliage.append(f'm{i:02d}')
            if info['name'] == 'lake': self.water.append(f'm{i:02d}')
        d['sun'] = {'type': 'directional', 'direction': SUN.tolist(), 'irradiance': {'type': 'rgb', 'value': SUN_IRR.tolist()}}
        d['sky'] = {'type': 'constant', 'radiance': {'type': 'rgb', 'value': SKY.tolist()}}
        self.scene = mi.load_dict(d)
        import drjit as dr                                                      # the shape_index AOV gives each shape's registry id
        reg = {s.id(): int(dr.reinterpret_array(mi.UInt32, mi.ShapePtr(s))[0]) for s in self.scene.shapes()}
        self.glow = [reg[n] for n in self.emissive]; self.leaf = [reg[n] for n in self.foliage]; self.wet = [reg[n] for n in self.water]
        self.integrator = mi.load_dict({'type': 'aov', 'aovs': 'dd.y:depth,alb:albedo,nn:sh_normal,si:shape_index', 'integrator': {'type': 'path', 'max_depth': 4}})

    def cast(self, origins, dirs):
        mi = self.mi; o = np.asarray(origins, np.float32); d = np.asarray(dirs, np.float32)
        si = self.scene.ray_intersect(mi.Ray3f(mi.Point3f(o[:, 0], o[:, 1], o[:, 2]), mi.Vector3f(d[:, 0], d[:, 1], d[:, 2])))
        t = np.array(si.t); n = np.stack([np.array(si.n.x), np.array(si.n.y), np.array(si.n.z)], 1)
        return np.where(np.isfinite(t), t, np.inf), n

    def render_aov(self, sensor, spp):
        import pyoidn
        a = np.array(self.mi.render(self.scene, sensor=sensor, integrator=self.integrator, spp=spp), np.float32)
        rgb = pyoidn.denoise(np.ascontiguousarray(a[..., :3]), np.ascontiguousarray(np.clip(a[..., 5:8], 0, 1)), np.ascontiguousarray(a[..., 8:11]), hdr=True)
        return np.maximum(rgb, 0), a

    def render(self, sensor, spp):
        rgb, a = self.render_aov(sensor, spp); return rgb, a[..., 4]

    def share(self, origin, dirs, a, rgb):
        """Share of each pixel's light that comes straight from the sun (first bounce), 0-1; -1 where the surface glows."""
        dist = a[..., 4].reshape(-1); alb = np.clip(a[..., 5:8], 0, 1).reshape(-1, 3); n = a[..., 8:11].reshape(-1, 3); d = dirs.reshape(-1, 3)
        hit = dist > 0; n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6); n = np.where(((n * d).sum(1) > 0)[:, None], -n, n)
        P = origin + d * dist[:, None]; L = -SUN; out = np.zeros(len(d), np.float32)
        cosl = np.maximum((n * L).sum(1), 0); lit = hit & (cosl > 0)
        if lit.any():
            t, _ = self.cast(P[lit] + n[lit] * 1.0 + L * 0.5, np.tile(L, (lit.sum(), 1))); vis = ~np.isfinite(t)
            direct = alb[lit] * SUN_IRR * (cosl[lit] * vis)[:, None] / math.pi
            lum = lambda c: c @ np.array([0.2126, 0.7152, 0.0722])
            out[lit] = np.clip(lum(direct) / np.maximum(lum(rgb.reshape(-1, 3)[lit]), 1e-6), 0, 1)
        raw = a[..., 11].reshape(-1); si = np.round(raw).astype(int); exact = hit & (np.abs(raw - si) < 0.02)
        kind = np.zeros(len(d), np.uint8); kind[exact & np.isin(si, self.leaf)] = 1; kind[exact & np.isin(si, self.wet)] = 2; kind[exact & np.isin(si, self.glow)] = 3
        return out, kind


def road_points(out):
    m = json.loads((Path(out)/'world.json').read_text()); return np.array(m['road']['points'], float), m


def plaza_frame(out):
    pts, m = road_points(out); a, b = m['plaza']['from'], m['plaza']['to']; t = pts[b, :2] - pts[a, :2]; t /= np.linalg.norm(t)
    nrm = np.array([-t[1], t[0]]); return pts[a], t, nrm, float(np.linalg.norm(pts[b, :2] - pts[a, :2])), m['plaza']['depth'], m


def lattice(out):
    """Stored views on horseback height all along the road, and on foot height over the whole market square (free roaming)."""
    pts, m = road_points(out); keys = []; seen = set()
    if BRUTAL:
        path = brutal_route(out)[0]
        for p in path:
            k = tuple(int(round(c)) for c in np.array(p['origin']) / GRID)
            if k not in seen: seen.add(k); keys.append(list(k))
        A = np.array(m['arena']['centre']); Az = m['arena']['z']; obs = np.array([q[:3] for q in m['obstacles']])
        for u in np.arange(-34 * 39.37, 34 * 39.37, GRID[0] / 2):
            for v in np.arange(-34 * 39.37, 34 * 39.37, GRID[0] / 2):
                if math.hypot(u, v) > 32 * 39.37: continue
                p = A + [u, v]
                if (np.hypot(obs[:, 0] - p[0], obs[:, 1] - p[1]) < obs[:, 2] + 20).any(): continue
                k = tuple(int(round(c)) for c in np.r_[p, Az + WALK_EYE] / GRID)
                if k not in seen: seen.add(k); keys.append(list(k))
        return keys
    for p in pts:
        k = tuple(int(round(c)) for c in (p + [0, 0, EYE]) / GRID)
        if k not in seen: seen.add(k); keys.append(list(k))
    o, t, nrm, length, depth, m = plaza_frame(out); obs = np.array([q[:3] for q in m['obstacles']])
    for u in np.arange(-150, length + 60, GRID[0] / 2):
        for v in np.arange(-130, depth, GRID[0] / 2):
            p = o[:2] + t * u + nrm * v
            if (np.hypot(obs[:, 0] - p[0], obs[:, 1] - p[1]) < obs[:, 2] + 20).any(): continue
            if any(abs((p[0] - bx['c'][0]) * bx['ax'][0] + (p[1] - bx['c'][1]) * bx['ax'][1]) < bx['hx'] + 40 and
                   abs(-(p[0] - bx['c'][0]) * bx['ax'][1] + (p[1] - bx['c'][1]) * bx['ax'][0]) < bx['hy'] + 40 for bx in m['buildings']): continue
            k = tuple(int(round(c)) for c in np.r_[p, o[2] + WALK_EYE] / GRID)
            if k not in seen: seen.add(k); keys.append(list(k))
    return keys


def face_sensor(baker, pos, k, spp, n=B.N):
    """One cube face, as bake.py's, but seeing as far as the valley goes (Mitsuba's default far clip is 10 000 units = 254 m)."""
    mi = baker.mi; f = B.FWD[k]; u = B.UPV[k]; fov = math.degrees(2 * math.atan((n / 2) / (n / 2 - 1)))
    return mi.load_dict({'type': 'perspective', 'fov': fov, 'fov_axis': 'x', 'near_clip': 1.0, 'far_clip': 1.0e6,
                         'to_world': mi.ScalarTransform4f().look_at(origin=list(map(float, pos)), target=list(map(float, pos + f)), up=list(map(float, u))),
                         'film': {'type': 'hdrfilm', 'width': n, 'height': n, 'rfilter': {'type': 'box'}, 'pixel_format': 'rgba'},
                         'sampler': {'type': 'independent', 'sample_count': spp}})


def encode_alpha(share, kind):
    """0-127 plain surface (sun share x127), 128-191 foliage (sways in the wind), 192-254 water (ripples), 255 glows at night."""
    s = np.clip(share, 0, 1); a = np.round(s * 127)
    a = np.where(kind == 1, 128 + np.round(s * 63), a); a = np.where(kind == 2, 192 + np.round(s * 62), a); a = np.where(kind == 3, 255, a)
    return a.astype(np.uint8)


def render_cell(baker, key, spp):
    pos = np.array(key, float) * GRID; col = np.zeros((6, B.N, B.N, 4), np.uint8); inv = np.zeros((6, B.N, B.N), np.float16)
    for k in range(6):
        rgb, a = baker.render_aov(face_sensor(baker, pos, k, spp), spp)
        dirs = B.face_rays(k); s, kind = baker.share(pos, dirs, a, rgb); col[k, ..., :3] = tone(rgb); col[k, ..., 3] = encode_alpha(s, kind).reshape(B.N, B.N)
        dist = a[..., 4]; z = dist * (dirs @ B.FWD[k]); inv[k] = np.where(dist > 0, 1 / np.maximum(z, 1e-3), 0).astype(np.float16)
    return col, inv


def tone(rgb):
    x = np.asarray(rgb, np.float32) * EXPOSURE; x = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)
    s = np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.clip(x, 0.0031308, None), 1 / 2.4) - 0.055)
    return (np.clip(s, 0, 1) * 255 + 0.5).astype(np.uint8)


def ride(out):
    if BRUTAL: return brutal_route(out)
    return ride_witcher(out)


def ride_witcher(out):
    """The 5-minute test route: a gallop once round the valley on the right of the road, looking round as riders do; slow down
    at the village, dismount, jog across the market square (free roaming on foot) and stop face to face with the merchant (a
    dialogue close-up). Returns the poses (20 a second) and the named stretches."""
    pts, m = road_points(out); a, b = m['plaza']['from'], m['plaza']['to']; P = np.r_[pts, pts[:1]]
    seg = np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1); s = np.r_[0, np.cumsum(seg)]; total = s[-1]
    at = lambda d, c: np.interp(d % total, s, P[:, c])
    q = np.arange(s[b + 5], s[a - 10] + total, SPEED_MS * 39.37 / 20)
    n = len(q); slow = np.clip((q[-1] - q) / (SPEED_MS * 39.37 * 2.5), 0, 1)              # ease off over the last 2.5 s of road
    q = q[0] + np.r_[0, np.cumsum(np.diff(q) * np.maximum(slow[1:], 0.12))]; q = q[q <= s[a - 10] + total]
    x, y, z = at(q, 0), at(q, 1), at(q, 2); tx, ty = at(q + 600, 0) - at(q - 600, 0), at(q + 600, 1) - at(q - 600, 1); tl = np.hypot(tx, ty); tx /= tl; ty /= tl
    t = np.arange(len(q)) / 20.0; lane = 55.0; bob = 3.5 * np.abs(np.sin(t * np.pi * 2.1)) * np.minimum(1, slow[:len(q)] * 3)
    poses = [(x[i] + ty[i] * lane, y[i] - tx[i] * lane, z[i] + EYE + bob[i], 2.0 + 4 * math.sin(t[i] * 0.23),
              math.degrees(math.atan2(ty[i], tx[i])) + 28 * math.sin(t[i] * 0.35) + 9 * math.sin(t[i] * 1.1 + 1)) for i in range(len(q))]
    stretches = [{'name': 'gallop', 'from': 0, 'to': len(poses)}]
    last = np.array(poses[-1][:3]); ground = last[2] - EYE
    for k in range(30):                                                           # dismount: 1.5 s
        f = (k + 1) / 30; poses.append((last[0], last[1], ground + EYE * (1 - f) + WALK_EYE * f, poses[-1][3], poses[-1][4]))
    stretches.append({'name': 'dismount', 'from': stretches[-1]['to'], 'to': len(poses)})
    o, tt, nrm, length, depth, m = plaza_frame(out); st = m['stalls'][0]; sn = np.array(st[3:5]); merchant = np.array(st[:2]) - sn * 1.6 * 39.37
    stop = merchant - sn * 1.4 * 39.37; F = lambda u, v: o[:2] + tt * u * 39.37 + nrm * v * 39.37
    way = [last[:2], F(2, 6), F(22, 22), F(36, 16), stop]; walk = []
    for p0, p1 in zip(way, way[1:]):
        L = np.linalg.norm(p1 - p0); k = max(1, int(L / (3.0 * 39.37 / 20)))
        for i in range(k): walk.append(p0 + (p1 - p0) * (i / k))
    for i, p in enumerate(walk):
        nxt = walk[min(i + 8, len(walk) - 1)] - p; yaw = math.degrees(math.atan2(nxt[1], nxt[0])) if np.linalg.norm(nxt) > 1 else poses[-1][4]
        poses.append((p[0], p[1], ground + WALK_EYE + 1.2 * math.sin(i * 0.9), 3.0, yaw + 15 * math.sin(i / 20 * 0.8)))
    stretches.append({'name': 'free roam on foot', 'from': stretches[-1]['to'], 'to': len(poses)})
    face = math.degrees(math.atan2(sn[1], sn[0]))
    for i in range(120): poses.append((stop[0], stop[1], ground + WALK_EYE, 4.0, face + 2 * math.sin(i / 20)))
    stretches.append({'name': 'dialogue close-up', 'from': stretches[-1]['to'], 'to': len(poses)})
    path = [{'origin': [round(float(p[0]), 2), round(float(p[1]), 2), round(float(p[2]), 2)], 'angles': [round(float(p[3]), 2), round(float(p[4]), 2), 0.0]} for p in poses]
    return path, stretches, {'merchant': [float(merchant[0]), float(merchant[1]), float(ground)], 'merchantYawDeg': float(math.degrees(math.atan2(-sn[1], -sn[0])))}


BRUTAL = __import__('os').environ.get('BRUTAL') == '1'
FLY_MS = 30.0                                    # flying, three times the gallop
FLY_UP = 38.0 * 39.37                            # cruise height above the highest ground just ahead


def brutal_route(out):
    """The brutal test route (about 5 minutes): gallop through the city; take off; fly at 30 m/s over the lake, the swamp and
    along the mountains through the storm; land at the ruined arena and fight the boss on foot; take off again and fly back
    over the city at night. Poses 20 a second; the stretches name each part."""
    pts, m = road_points(out); z = np.load(Path(out)/'world.npz'); Hm = z['height'].astype(float) * 39.37
    hg = m['height']; ox, oy = hg['origin']; st_ = hg['step']; ny, nx = Hm.shape
    def ground(x, y):
        fx = np.clip((np.asarray(x) - ox) / st_, 0, nx - 1.001); fy = np.clip((np.asarray(y) - oy) / st_, 0, ny - 1.001)
        i = np.floor(fx).astype(int); j = np.floor(fy).astype(int); a_ = fx - i; b_ = fy - j
        return (Hm[j, i] * (1 - a_) + Hm[j, i + 1] * a_) * (1 - b_) + (Hm[j + 1, i] * (1 - a_) + Hm[j + 1, i + 1] * a_) * b_
    P = np.r_[pts, pts[:1]]; seg = np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1); s = np.r_[0, np.cumsum(seg)]; total = s[-1]
    at = lambda d, c: np.interp(d % total, s, P[:, c])
    ta, tb = m['road']['town']; poses = []; stretches = []
    def mark(name, start): stretches.append({'name': name, 'from': start, 'to': len(poses)})
    # 1. gallop through the city
    q = np.arange(s[max(ta - 20, 0)], s[min(tb + 15, len(s) - 1)], SPEED_MS * 39.37 / 20)
    for k, d in enumerate(q):
        x, y, zz = at(d, 0), at(d, 1), at(d, 2); tx, ty = at(d + 600, 0) - at(d - 600, 0), at(d + 600, 1) - at(d - 600, 1); tl = math.hypot(tx, ty); tx, ty = tx / tl, ty / tl
        t = k / 20; poses.append((x + ty * 55, y - tx * 55, zz + EYE + 3.5 * abs(math.sin(t * math.pi * 2.1)), 2.0 + 3 * math.sin(t * 0.4), math.degrees(math.atan2(ty, tx)) + 30 * math.sin(t * 0.5)))
    mark('gallop through the city', 0)
    # flight paths: smooth curves through waypoints, high enough above what lies ahead
    def fly(way, name, start_speed, end_speed=FLY_MS, land_at=None):
        way = [np.asarray(w, float) for w in way]; dense = []
        for a_, b_ in zip(way, way[1:]):
            n_ = max(2, int(np.linalg.norm(b_ - a_) / 40)); dense += [a_ + (b_ - a_) * (i / n_) for i in range(n_)]
        dense.append(way[-1]); dense = np.array(dense)
        for _ in range(40): dense[1:-1] = 0.25 * dense[:-2] + 0.5 * dense[1:-1] + 0.25 * dense[2:]      # round the corners
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))]; first = len(poses); d = 0.0; v = start_speed; x0, y0, z0 = poses[-1][:3]
        while d < L[-1]:
            v = min(end_speed, v + 2.5 / 20) if L[-1] - d > (land_at or 0) else max(4.0, v - 3.0 / 20)
            x = np.interp(d, L, dense[:, 0]); y = np.interp(d, L, dense[:, 1])
            look = [ground(np.interp(min(d + a2, L[-1]), L, dense[:, 0]), np.interp(min(d + a2, L[-1]), L, dense[:, 1])) for a2 in (0, 1200, 2400, 3600, 4800)]
            cruise = max(look) + FLY_UP; k = len(poses) - first; up = min(1.0, k / 160)
            if land_at is not None: up = min(up, max(0.0, (L[-1] - d) / land_at))
            zz = z0 + (cruise - z0) * up if land_at is None or k < 160 else ground(x, y) + WALK_EYE + (cruise - ground(x, y) - WALK_EYE) * up
            nx_, ny_ = np.interp(min(d + 400, L[-1]), L, dense[:, 0]) - x, np.interp(min(d + 400, L[-1]), L, dense[:, 1]) - y
            yaw = math.degrees(math.atan2(ny_, nx_)) if abs(nx_) + abs(ny_) > 1 else poses[-1][4]; t = k / 20
            poses.append((x, y, zz, 8.0 + 6 * math.sin(t * 0.3), yaw + 20 * math.sin(t * 0.25))); d += v * 39.37 / 20
        mark(name, first)
    A = np.array(m['arena']['centre']); Az = m['arena']['z']; L0 = np.array(m['lake']['centre'])
    end = np.array(poses[-1][:2]); out_dir = end / np.linalg.norm(end)
    r_m = 640 * 39.37; ang_l = math.atan2(L0[1], L0[0])
    way1 = [end, end + (end - np.array(pts[min(tb + 5, len(pts) - 1)][:2])) * 0 + out_dir * -2000, L0, L0 + (L0 / np.linalg.norm(L0)) * 9000]
    way1 += [r_m * np.r_[math.cos(ang_l - k * 0.35), math.sin(ang_l - k * 0.35)] for k in range(1, 9)]
    way1 += [A + (A / np.linalg.norm(A)) * 2500, A + (A / np.linalg.norm(A)) * 1200]
    fly(way1, 'fly: lake, swamp, mountains, storm', SPEED_MS, land_at=2400)
    # 3. the arena: on foot round the boss, closing in and backing off
    first = len(poses); lx, ly = poses[-1][:2]; a0 = math.atan2(ly - A[1], lx - A[0]); r0 = math.hypot(lx - A[0], ly - A[1])
    for k in range(55 * 20):
        t = k / 20; r = (r0 if t < 3 else 0) * max(0, 1 - t / 3) + min(1, t / 3) * (11 + 4 * math.sin(t * 0.7)) * 39.37
        a = a0 + t * 0.22 + 0.25 * math.sin(t * 0.9); x, y = A[0] + r * math.cos(a), A[1] + r * math.sin(a)
        poses.append((x, y, ground(x, y) + WALK_EYE + 1.0 * math.sin(k * 0.9), 2.0, math.degrees(math.atan2(A[1] - y, A[0] - x)) + 12 * math.sin(t * 1.3)))
    mark('boss fight on foot', first)
    # 4. back over the city at night
    town_mid = np.array(pts[(ta + tb) // 2][:2]); beyond = town_mid + town_mid / np.linalg.norm(town_mid) * 9000
    t0_, t1_ = np.array(pts[ta][:2]), np.array(pts[tb][:2]); side = town_mid / np.linalg.norm(town_mid)
    fly([np.array(poses[-1][:2]), A + (town_mid - A) * 0.35, town_mid, beyond, t1_ + side * 3000, t0_ - side * 3000, t0_ + (t0_ - town_mid) * 0.8],
        'fly over the city at night', 4.0)
    path = [{'origin': [round(float(p[0]), 2), round(float(p[1]), 2), round(float(p[2]), 2)], 'angles': [round(float(p[3]), 2), round(float(p[4]), 2), 0.0]} for p in poses]
    st0 = m['stalls'][0]; sn = np.array(st0[3:5]); merchant = np.array(st0[:2]) - sn * 1.6 * 39.37
    return path, stretches, {'merchant': [float(merchant[0]), float(merchant[1]), float(st0[2])], 'merchantYawDeg': float(math.degrees(math.atan2(-sn[1], -sn[0]))),
                             'boss': [float(A[0]), float(A[1]), float(Az)]}


def write_package(baker, out, keys):
    out = Path(out); occ_d = B.deflate(b'\x00'); tris = np.concatenate([p['v'][p['f']] for p in baker.parts]).astype(np.float32); mesh_d = B.deflate(tris.tobytes())
    blobs = [occ_d, mesh_d]; offset = len(occ_d) + len(mesh_d); cells = []
    for k in keys:
        f = out/'cells'/('%d_%d_%d.npz' % tuple(k))
        if not f.exists(): continue
        z = np.load(f); c = B.deflate(z['col'].tobytes()); d = B.deflate(z['inv'].tobytes())
        cells.append({'k': [int(x) for x in k], 'c': [offset, len(c)], 'd': [offset + len(c), len(d)]}); blobs += [c, d]; offset += len(c) + len(d)
    path, stretches, extra = ride(out)
    header = {'format': 'jsnow-cells-1', 'level': 'openworld', 'grid': GRID, 'eye': path[0]['origin'], 'colour': 'rgba', 'face': B.N,
              'background': [0.62, 0.74, 0.88], 'samplesPerPixel': json.loads((out/'lattice.json').read_text()).get('spp'), 'exposure': EXPOSURE, 'palette': [0, 0],
              'occupancy': {'origin': [-1e6, -1e6, -1e6], 'voxel': 16, 'dims': [1, 1, 1], 'blob': [0, len(occ_d)]},
              'mesh': {'blob': [len(occ_d), len(mesh_d)], 'triangles': int(len(tris))}, 'cells': cells,
              'atmosphere': {'sunTravels': SUN.tolist(), 'alpha': 'share of light straight from the sun x250; 255 glows at night'},
              'source': 'Proving Ground open world (generated, ow_world.py); path traced with Mitsuba 3, denoised with Open Image Denoise'}
    hj = json.dumps(header, separators=(',', ':')).encode()
    (out/'openworld.jsnw').write_bytes(b'JSNW' + struct.pack('<II', 1, len(hj)) + hj + b''.join(blobs))
    rng = np.random.default_rng(7); views = [dict(path[int(i)]) for i in rng.integers(0, len(path), 8)]
    (out/'openworld-poses.json').write_text(json.dumps({'viewRows': 152, 'pixelAspect': 1, 'eyeHeight': 0, 'capture': {'width': 717, 'height': 330, 'fov': 60},
                                                     'poses': views, 'path': path, 'stretches': stretches, **extra}))
    return header, path


def check(baker, out, views, spp, width=320, height=180, fov=60):
    import mitsuba as mi
    h, cells = B.read_package(Path(out)/'openworld.jsnw'); path = ride(out)[0]; rng = np.random.default_rng(11); res = []; pics = []
    for i in range(views):
        p = path[int(rng.integers(len(path)))]; eye = np.array(p['origin']); yaw = math.radians(p['angles'][1] + rng.uniform(-60, 60)); pitch = 0.0
        f = np.array([np.cos(yaw), np.sin(yaw), 0]); r = np.array([np.sin(yaw), -np.cos(yaw), 0]); u = np.cross(r, f)
        sensor = mi.load_dict({'type': 'perspective', 'fov': fov, 'fov_axis': 'y', 'far_clip': 1.0e6, 'to_world': mi.ScalarTransform4f().look_at(origin=eye.tolist(), target=(eye + f).tolist(), up=u.tolist()),
                               'film': {'type': 'hdrfilm', 'width': width, 'height': height, 'rfilter': {'type': 'box'}, 'pixel_format': 'rgba'},
                               'sampler': {'type': 'independent', 'sample_count': spp}})
        lin, dist = baker.render(sensor, spp); truth = tone(lin)
        s = height / 2 / np.tan(np.radians(fov) / 2); xs, ys = np.meshgrid(np.arange(width) + .5 - width / 2, height / 2 - (np.arange(height) + .5))
        d = f[None, None] + (xs[..., None] * r + ys[..., None] * u) / s; d /= np.linalg.norm(d, axis=-1, keepdims=True)
        t, _ = baker.cast(np.tile(eye, (width * height, 1)), d.reshape(-1, 3)); hit = np.isfinite(t) & (t < 1e6)
        P = eye + d.reshape(-1, 3) * np.where(hit, t, 0)[:, None]
        got = np.zeros((width * height, 3), np.uint8); got[~hit] = truth.reshape(-1, 3)[~hit]
        holes = 0.0
        if hit.any(): got[hit], holes = B.shade_rgba(P[hit], eye, cells, np.array(h['grid']), bilinear=True)
        mae = float(np.abs(got.reshape(height, width, 3).astype(int) - truth.astype(int))[hit.reshape(height, width)].mean())
        res.append({'eye': eye.round(0).tolist(), 'mae': round(mae, 2), 'holes': round(holes, 4)}); pics.append(np.concatenate([got.reshape(height, width, 3), truth], 1))
    from PIL import Image
    Image.fromarray(np.concatenate(pics, 0)).save(Path(out)/'check.png')
    m = [r['mae'] for r in res]
    return {'views': res, 'meanMAE': round(float(np.mean(m)), 2), 'worstMAE': max(m), 'gateMAE': 6.0, 'pass': float(np.mean(m)) <= 6.0, 'picture': str(Path(out)/'check.png'),
            'layout': 'each row: package look-up as the phone draws it (left), direct path trace (right)'}


def write_rules(out, with_triangles=True):
    """What the open-world rules need besides the level mesh: ground heights, obstacles, houses, the road, places.
    openworld.rules (no triangles: the phone takes them from the package) and openworld-bench.rules (with them), plus the
    ride as float32 x, y, z, yaw, onFoot per pose for the desktop runner."""
    out = Path(out); m = json.loads((out/'world.json').read_text()); z = np.load(out/'world.npz'); path, stretches, extra = ride(out)
    H = (z['height'].astype(np.float32) * 39.37); road = np.array(m['road']['points'], np.float32); obs = np.array(m['obstacles'], np.float32)
    boxes = np.array([[b['c'][0], b['c'][1], b['ax'][0], b['ax'][1], b['hx'], b['hy']] for b in m['buildings']], np.float32)
    hgt = m['height']; sw = m['swamp']; mx, my, _ = extra['merchant']
    f = np.array([hgt['origin'][0], hgt['origin'][1], hgt['step'], m['lake']['level'], sw['centre'][0], sw['centre'][1], sw['radius'], m['camp'][0], m['camp'][1],
                  mx, my, extra['merchantYawDeg'], path[0]['origin'][0], path[0]['origin'][1]] + (extra['boss'][:2] if 'boss' in extra else []), np.float32)
    tris = np.concatenate([z[f'v{i}'][z[f'f{i}']] for i in range(len(z['parts']))]).astype(np.float32)
    for name, t in (('openworld.rules', np.zeros((0, 3, 3), np.float32)), ('openworld-bench.rules', tris)):
        n = np.array([len(t), H.shape[1], H.shape[0], len(obs), len(boxes), len(road), m['road']['town'][0], m['road']['town'][1]], np.int32)
        (out/name).write_bytes((b'OWR2' if 'boss' in extra else b'OWR1') + n.tobytes() + f.tobytes() + t.tobytes() + H.tobytes() + obs.tobytes() + boxes.tobytes() + road.tobytes())
    onfoot = np.zeros(len(path), np.float32)                                    # 0 riding, 1 on foot, 2 flying
    for s_ in stretches: onfoot[s_['from']:s_['to']] = 2 if s_['name'].startswith('fly') else 1 if ('foot' in s_['name'] or 'dialogue' in s_['name']) else 0
    P = np.array([[p['origin'][0], p['origin'][1], p['origin'][2], p['angles'][1], o] for p, o in zip(path, onfoot)], np.float32); (out/'ride.f32').write_bytes(P.tobytes())
    print('rules:', (out/'openworld.rules').stat().st_size, 'bytes;', len(obs), 'obstacles,', len(boxes), 'houses,', len(road), 'road points; ride', len(path), 'poses')


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('cmd', choices=['lattice', 'cells', 'package', 'check', 'look', 'rules']); a.add_argument('out'); a.add_argument('rest', nargs='*')
    a.add_argument('--spp', type=int, default=16); a.add_argument('--limit', type=int, default=0); a.add_argument('--views', type=int, default=8); a.add_argument('--part', default='0/1')
    x = a.parse_args(); out = Path(x.out)
    if x.cmd == 'lattice':
        keys = lattice(out); (out/'lattice.json').write_text(json.dumps({'grid': GRID, 'keys': keys, 'spp': x.spp})); print(len(keys), 'lattice points along the road'); return
    if x.cmd == 'rules': write_rules(out); return
    baker = Baker(out)
    if x.cmd == 'look':
        X, Y, Z, yaw = map(float, x.rest[:4]); from PIL import Image
        lin, _ = baker.render(B.pose_sensor(baker, [X, Y, Z], yaw, 0, 640, 300, 60, x.spp), x.spp); Image.fromarray(tone(lin)).save(out/'look.png'); print(out/'look.png')
    elif x.cmd == 'cells':
        keys = json.loads((out/'lattice.json').read_text())['keys']; part, parts = map(int, x.part.split('/')); keys = keys[part::parts]
        (out/'cells').mkdir(exist_ok=True); done = 0; t0 = time.time()
        for k in keys:
            f = out/'cells'/('%d_%d_%d.npz' % tuple(k))
            if f.exists(): continue
            col, inv = render_cell(baker, k, x.spp); np.savez(f, col=col, inv=inv); done += 1
            print('cell', k, 'done', done, 'avg s', round((time.time() - t0) / done, 1), flush=True)
            if x.limit and done >= x.limit: break
        print('remaining', sum(not (out/'cells'/('%d_%d_%d.npz' % tuple(k))).exists() for k in keys))
    elif x.cmd == 'package':
        keys = json.loads((out/'lattice.json').read_text())['keys']; header, path = write_package(baker, out, keys)
        print('package', (out/'openworld.jsnw').stat().st_size, 'bytes,', len(header['cells']), 'cells,', header['mesh']['triangles'], 'triangles; ride', len(path), 'poses =', round(len(path) / 20 / 60, 2), 'min')
    elif x.cmd == 'check':
        print(json.dumps(check(baker, out, x.views, x.spp), indent=1))


if __name__ == '__main__': main()
