"""JSNOW surface light: an imported area's baked light stored on its surfaces (light atlases, one per tile) instead of in
stored views, so the camera can go anywhere and storage grows with the area of the surfaces, not with the space a player
moves through.

Stored views keep the light seen from points in space: free roaming needs views everywhere a camera can be. Diffuse light
does not depend on where it is seen from, so it can live on the surfaces once. The phone draws the level's own triangles
with their own textures (albedo) times this light: one light look-up per pixel instead of up to six stored views.

Each texel of a tile's light atlas holds
  rgb  irradiance that does not come straight from the sun (sky and every bounce, the sun's bounces included), linear
  a    how much of the sun reaches the texel (0 shadow - 1 lit)
and the phone's colour is  tone(albedo / pi * (rgb * sky(t) + sunIrradiance * sun(t) * max(0, n.l) * a)), the bake's own
tone curve and exposure. Each tile also carries light probes (2 m apart, 1.2 m above the floor) that light the live people,
animals and cars the same way: indirect light from six directions and the sun's reach.

  python3 surface_bake.py tiles  OUT              split the area into tiles and lay out each tile's light atlas
  python3 surface_bake.py light  OUT [--rays 64] [--part I/N]   bake each tile's light atlas and probes (resumable, splittable)
  python3 surface_bake.py check  OUT [--views 6]  drawn as the phone draws it against a direct path trace (gate: mean 6)
  python3 surface_bake.py stream OUT GAME         OUT/GAME.stream with tiles, materials, rules, poses: what the phone uploads
  python3 surface_bake.py phone-check OUT GAME    the uploaded folder alone, drawn with the phone shader's formula (gate: mean 6)

area.json fields used here: tileM (tile size in metres, default 48), texelCm (light atlas texel, default 8; 20-25 for a city),
textureMax (largest texture side sent to the phone, default 1024).
"""
import argparse, hashlib, io, json, math, os, shutil, struct, sys, time, zlib
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ow_bake as O
import scene_bake as SB

IN = 39.37
VERTEX_STRIDE = 40          # float32: position xyz, normal xyz, texture uv, light-atlas uv


def deflate(b):
    c = zlib.compressobj(9, zlib.DEFLATED, -15); return c.compress(b) + c.flush()


def area_settings(out):
    """The area's light (ow_bake's globals) and the surface settings from area.json (copied into world.json by import)."""
    w = SB.configure(out); a = {}
    if (Path(out)/'area.json').exists(): a = json.loads((Path(out)/'area.json').read_text())
    return w, {'tileM': float(w.get('tileM', a.get('tileM', 48))), 'texelCm': float(w.get('texelCm', a.get('texelCm', 8))),
               'textureMax': int(w.get('textureMax', a.get('textureMax', 1024))),
               'atlasPadding': int(w.get('atlasPadding', a.get('atlasPadding', 2)))}      # texels between charts; 4+ allows --light split-half


def load_parts(out):
    z = np.load(Path(out)/'world.npz'); infos = [json.loads(s) for s in z['parts']]
    parts = []
    for i, info in enumerate(infos):
        v = z[f'v{i}'].astype(np.float32); f = z[f'f{i}'].astype(np.int64); n = z[f'n{i}'].astype(np.float32); uv = z[f'uv{i}'].astype(np.float32)
        if np.abs(n).sum() == 0:              # no normals in the file: face normals, averaged at shared corners
            fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); n = np.zeros_like(v)
            for k in range(3): np.add.at(n, f[:, k], fn)
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        parts.append({'info': info, 'v': v, 'f': f, 'n': n, 'uv': uv})
    return parts


# ---- tiles ---------------------------------------------------------------------------------------------------------------
def tiles(out):
    import xatlas
    out = Path(out); w, s = area_settings(out); parts = load_parts(out); T = s['tileM'] * IN; sd = out/'surface'; sd.mkdir(exist_ok=True)
    lo = np.array(w['bounds'][0]); groups = {}
    for i, p in enumerate(parts):
        c = p['v'][p['f']].mean(1); key = np.floor((c[:, :2] - lo[:2]) / T).astype(int)
        for k in sorted({tuple(int(v) for v in x) for x in key}):
            sel = np.nonzero((key[:, 0] == k[0]) & (key[:, 1] == k[1]))[0]; groups.setdefault(k, []).append((i, sel))
    listing = []; t0 = time.time()
    for k, members in sorted(groups.items()):
        name = f't{k[0]}_{k[1]}'; texel = s['texelCm']
        for attempt in range(8):
            a = xatlas.Atlas(); keep = []
            for i, sel in members:
                p = parts[i]; f = p['f'][sel]; used, inv = np.unique(f, return_inverse=True)
                # foliage (cards, leaves) takes its light at a coarser texel than the ground: the atlas sees it shrunk (area.json foliageTexelScale)
                fs = float(w.get('foliageTexelScale', 1.0)) if (p['info'].get('kind') == 'foliage' or p['info']['name'].startswith('crowns')) else 1.0
                a.add_mesh(p['v'][used] * fs, inv.reshape(-1, 3).astype(np.uint32), p['n'][used]); keep.append((i, used))
            po = xatlas.PackOptions(); po.texels_per_unit = 1.0 / (texel / 100 * IN); po.padding = s['atlasPadding']; po.bilinear = True; po.resolution = 0; po.rotate_charts = True
            a.generate(xatlas.ChartOptions(), po)
            if a.atlas_count == 1 and max(a.width, a.height) <= 4096: break
            texel *= 1.25                        # one page per tile, at most 4096 texels a side: coarser light for this tile only
        res = {'width': np.int32(a.width), 'height': np.int32(a.height), 'texelCm': np.float32(texel), 'parts': np.array([i for i, _ in keep], np.int32)}
        bmin = np.full(3, np.inf); bmax = np.full(3, -np.inf); tris = 0
        for j, (i, used) in enumerate(keep):
            vmap, idx, uv = a.get_mesh(j)
            res[f'vert{j}'] = used[vmap].astype(np.int32); res[f'f{j}'] = idx.reshape(-1, 3).astype(np.int32); res[f'uv{j}'] = uv.astype(np.float32)
            pv = parts[i]['v'][used]; bmin = np.minimum(bmin, pv.min(0)); bmax = np.maximum(bmax, pv.max(0)); tris += idx.size // 3
        np.savez_compressed(sd/f'{name}.npz', **res)
        listing.append({'name': name, 'key': list(k), 'bounds': [bmin.round(2).tolist(), bmax.round(2).tolist()], 'triangles': int(tris),
                        'width': int(a.width), 'height': int(a.height), 'texelCm': round(float(texel), 2)})
        print('tile', name, a.width, 'x', a.height, 'texel', round(texel, 1), 'cm', tris, 'triangles', round(time.time() - t0, 1), 's', flush=True)
    (sd/'tiles.json').write_text(json.dumps({'tileM': s['tileM'], 'tiles': listing}, indent=1))


def tile_mesh(out, parts, t):
    """A tile's triangles: positions, normals, texture uv, light-atlas uv, and the part (material) of each triangle."""
    A = np.load(Path(out)/'surface'/f'{t["name"]}.npz'); P = []; N = []; U = []; L = []; F = []; M = []; base = 0
    for j, i in enumerate(A['parts']):
        vi = A[f'vert{j}']; p = parts[int(i)]; P.append(p['v'][vi]); N.append(p['n'][vi]); U.append(p['uv'][vi]); L.append(A[f'uv{j}'])
        F.append(A[f'f{j}'] + base); M.append(np.full(len(A[f'f{j}']), int(i), np.int32)); base += len(vi)
    return np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(L), np.concatenate(F), np.concatenate(M)


def rasterise(pos, nrm, luv, faces, W, H):
    """Every texel centre a triangle covers: its world position and normal."""
    P = np.zeros((H, W, 3), np.float32); Nn = np.zeros((H, W, 3), np.float32); m = np.zeros((H, W), bool); uv = luv * [W, H]
    inside = np.zeros((H, W), bool); thin = os.environ.get('THIN_TEXELS', '1') != '0'
    for a, b, c in faces:
        ua, ub, uc = uv[a], uv[b], uv[c]
        x0 = max(int(np.floor(min(ua[0], ub[0], uc[0]) - .5)), 0); x1 = min(int(np.ceil(max(ua[0], ub[0], uc[0]) - .5)), W - 1)
        y0 = max(int(np.floor(min(ua[1], ub[1], uc[1]) - .5)), 0); y1 = min(int(np.ceil(max(ua[1], ub[1], uc[1]) - .5)), H - 1)
        if x1 < x0 or y1 < y0: continue
        d = (ub[1] - uc[1]) * (ua[0] - uc[0]) + (uc[0] - ub[0]) * (ua[1] - uc[1])
        if abs(d) < 1e-12: continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
        l0 = ((ub[1] - uc[1]) * (xs - uc[0]) + (uc[0] - ub[0]) * (ys - uc[1])) / d
        l1 = ((uc[1] - ua[1]) * (xs - uc[0]) + (ua[0] - uc[0]) * (ys - uc[1])) / d; l2 = 1 - l0 - l1
        ins = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if ins.any():
            yy, xx = np.nonzero(ins); l = np.stack([l0[ins], l1[ins], l2[ins]], 1)
            P[y0 + yy, x0 + xx] = l @ pos[[a, b, c]]; n = l @ nrm[[a, b, c]]
            Nn[y0 + yy, x0 + xx] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12); m[y0 + yy, x0 + xx] = True; inside[y0 + yy, x0 + xx] = True
        if not thin or abs(d) > 1.5 * math.sqrt(max((ua[0] - ub[0]) ** 2 + (ua[1] - ub[1]) ** 2, (ub[0] - uc[0]) ** 2 + (ub[1] - uc[1]) ** 2, (uc[0] - ua[0]) ** 2 + (uc[1] - ua[1]) ** 2)): continue      # (only triangles under 1.5 texels across their narrow way)
        # A triangle narrower than a texel (a guardrail's folds, a wire, a sign's edge) passes between texel centres and was left
        # unlit: black on the phone wherever the picture read those texels. Texels it touches without holding their centre take the
        # light of its nearest point (never over a texel some triangle does hold).
        c0 = np.maximum(l0, 0); c1 = np.maximum(l1, 0); c2 = np.maximum(l2, 0); cs = np.maximum(c0 + c1 + c2, 1e-12); c0 = c0 / cs; c1 = c1 / cs; c2 = c2 / cs
        qx = c0 * ua[0] + c1 * ub[0] + c2 * uc[0]; qy = c0 * ua[1] + c1 * ub[1] + c2 * uc[1]
        near = (~ins) & ((qx - xs) ** 2 + (qy - ys) ** 2 <= 0.5) & ~inside[y0:y1 + 1, x0:x1 + 1]
        if not near.any(): continue
        yy, xx = np.nonzero(near); l = np.stack([c0[near], c1[near], c2[near]], 1)
        P[y0 + yy, x0 + xx] = l @ pos[[a, b, c]]; n = l @ nrm[[a, b, c]]
        Nn[y0 + yy, x0 + xx] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12); m[y0 + yy, x0 + xx] = True
    return P, Nn, m


def cosine_dirs(n, k, rng):
    s = int(round(math.sqrt(k))); k = s * s
    gx, gy = np.meshgrid((np.arange(s) + .5) / s, (np.arange(s) + .5) / s); gx = gx.ravel(); gy = gy.ravel()
    u1 = (gx[None] + rng.uniform(-.5, .5, (len(n), k)) / s) % 1; u2 = (gy[None] + rng.uniform(-.5, .5, (len(n), k)) / s) % 1
    r = np.sqrt(u1); phi = 2 * np.pi * u2; lx, ly, lz = r * np.cos(phi), r * np.sin(phi), np.sqrt(np.maximum(1 - u1, 0))
    up = np.where(np.abs(n[:, 2:3]) < .9, [[0, 0, 1.0]], [[1.0, 0, 0]]); t = np.cross(up, n); t /= np.linalg.norm(t, axis=1, keepdims=True); b = np.cross(n, t)
    return (lx[..., None] * t[:, None] + ly[..., None] * b[:, None] + lz[..., None] * n[:, None]).astype(np.float32), k


class Lighter:
    def __init__(self, out):
        import mitsuba as mi
        self.baker = SB.AreaBaker(out); self.mi = mi
        self.integ = mi.load_dict({'type': 'path', 'max_depth': 4}); self.sampler = mi.load_dict({'type': 'independent'}); self.seed = 0

    def sun(self, P, N):
        L = -O.SUN.astype(np.float32); side = np.where((N @ L)[:, None] < 0, -N, N); vis = np.zeros(len(P), np.float32)
        for s in range(0, len(P), 1_000_000):
            t, _ = self.baker.cast(P[s:s + 1_000_000] + side[s:s + 1_000_000] * 0.6, np.tile(L, (len(P[s:s + 1_000_000]), 1))); vis[s:s + 1_000_000] = ~np.isfinite(t)
        return vis

    def irradiance(self, P, N, rays, rng, batch_rays=1_500_000):
        """Irradiance on (P, N) from everything but the sun's own direct light, cosine-weighted path tracing."""
        mi = self.mi; E = np.zeros((len(P), 3), np.float32); per = max(1, batch_rays // rays)
        for s in range(0, len(P), per):
            e = min(len(P), s + per); d, k = cosine_dirs(N[s:e], rays, rng); o = np.repeat(P[s:e] + N[s:e] * 0.6, k, 0); d = d.reshape(-1, 3)
            self.seed += 1; self.sampler.seed(self.seed, len(o))
            spec, _, _ = self.integ.sample(self.baker.scene, self.sampler, mi.Ray3f(mi.Point3f(o[:, 0], o[:, 1], o[:, 2]), mi.Vector3f(d[:, 0], d[:, 1], d[:, 2])))
            Li = np.stack([np.array(spec[0]), np.array(spec[1]), np.array(spec[2])], 1).reshape(e - s, k, 3)
            E[s:e] = np.pi * np.nan_to_num(Li).mean(1)
        return E


def dilate(img, m, steps):
    img = img.copy(); m = m.copy()
    for _ in range(steps):
        acc = np.zeros_like(img); cnt = np.zeros(m.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sh = np.roll(np.roll(img, dy, 0), dx, 1); sm = np.roll(np.roll(m, dy, 0), dx, 1); acc += sh * sm[..., None]; cnt += sm
        grow = (~m) & (cnt > 0); img[grow] = acc[grow] / cnt[grow][:, None]; m = m | grow
    return img


DARK_VIEW = 12.0                                         # mean 8-bit level below which a check view counts as almost black
SUN_RANGE = 2.0                                          # texels either side of a shadow edge the sun code spans


def sun_code(lighter, pos, nrm, luv, faces, W, H, m, vis):
    """Sun reach as a signed distance to the nearest shadow edge, measured from up to 4 x 4 sun rays a texel: 0.5 on the edge,
    1 at SUN_RANGE texels into the light, 0 as far into the shade. Plain reach (lit or not) blurs into 25 cm stairs; the
    distance interpolates along the edge, so the phone rebuilds a straight, sharp shadow edge at any texel size
    (sun_reach() below and the surface shader). Returns the code and the texels it covers."""
    from scipy import ndimage
    k = max(1, min(4, int(math.sqrt(16e6 / max(W * H, 1)))))      # finer sampling while the tile stays under ~16 M samples (about 1 GB)
    if k > 1: Pf, Nf, mf = rasterise(pos, nrm, luv, faces, W * k, H * k)
    else: Pf, Nf, mf = None, None, m
    vf = np.zeros(mf.shape, bool)
    if k > 1: vf[mf] = lighter.sun(Pf[mf], Nf[mf]) > 0.5
    else: vf[m] = vis > 0.5
    lit = mf & vf; shade = mf & ~vf; R = SUN_RANGE * k
    to_shade = ndimage.distance_transform_edt(~shade) if shade.any() else np.full(mf.shape, R + 1.0)
    to_lit = ndimage.distance_transform_edt(~lit) if lit.any() else np.full(mf.shape, R + 1.0)
    sd = np.clip(np.where(lit, to_shade - .5, .5 - to_lit), -R, R) * mf / k                 # texels; the edge is halfway between samples
    S = sd.reshape(H, k, W, k).sum((1, 3)); C = mf.reshape(H, k, W, k).sum((1, 3))
    fall = np.zeros((H, W), np.float32); fall[m] = (vis * 2 - 1) * SUN_RANGE                  # texels no fine sample landed in
    d = np.where(C > 0, S / np.maximum(C, 1), fall)
    return np.clip(.5 + d / (2 * SUN_RANGE), 0, 1).astype(np.float32), (C > 0) | m


def sun_reach(a, coded, width=None):
    """How much sun a texel gets from the light atlas's fourth channel, as the surface shader works it out."""
    if not coded: return a
    w = np.maximum(.06, width) if width is not None else .06
    x = np.clip((a - (.5 - w)) / (2 * w), 0, 1); return x * x * (3 - 2 * x)


def probe_points(lighter, t, w):
    """Probes 2 m apart over the tile, 1.2 m above the first floor below the route's walking height."""
    b = np.array(t['bounds']); step = 2 * IN
    xs = np.arange(b[0][0] + step / 2, b[1][0], step); ys = np.arange(b[0][1] + step / 2, b[1][1], step)
    if len(xs) == 0 or len(ys) == 0: return np.zeros((0, 3), np.float32)
    X, Y = np.meshgrid(xs, ys); path = w['route']['path']
    ground = [path[i]['origin'][2] for st in w['route']['stretches'] if st['name'] != 'fly' for i in range(st['from'], min(st['to'], len(path)))]
    top = (max(ground) + 2 * IN) if ground else b[1][2] + 100
    org = np.stack([X.ravel(), Y.ravel(), np.full(X.size, top)], 1).astype(np.float32)
    hit, _ = lighter.baker.cast(org, np.tile([0, 0, -1.0], (len(org), 1)).astype(np.float32)); ok = np.isfinite(hit)
    P = org[ok].copy(); P[:, 2] = top - hit[ok] + 1.2 * IN
    return P.astype(np.float32)


def light(out, rays, part):
    import pyoidn, os
    out = Path(out); w, s = area_settings(out); parts = load_parts(out); L = json.loads((out/'surface'/'tiles.json').read_text())['tiles']
    me, n = map(int, part.split('/')); todo = [t for k, t in enumerate(L) if k % n == me]
    lighter = Lighter(out); rng = np.random.default_rng(5 + me)
    for t in todo:
        dest = out/'surface'/f'{t["name"]}.light.npz'
        if dest.exists(): continue
        t0 = time.time(); pos, nrm, uv, luv, faces, mat = tile_mesh(out, parts, t); W, H = t['width'], t['height']
        P, N, m = rasterise(pos, nrm, luv, faces, W, H); Pm = P[m]; Nm = N[m]
        vis = lighter.sun(Pm, Nm); E = lighter.irradiance(Pm, Nm, rays, rng)
        img = np.zeros((H, W, 4), np.float32); col = np.zeros((H, W, 3), np.float32); col[m] = E
        # A leaf is thin: the light that falls on its far side comes through it. Without this the shaded side of every plant
        # (most of a jungle wall seen from the road) is lit by a sliver of sky only and goes black beside a sunlit road.
        try:
            through = float(os.environ.get('LEAF_THROUGH', '0.55'))
            fol = np.array([parts[int(i)]['info'].get('kind') == 'foliage' or str(parts[int(i)]['info'].get('name', '')).startswith('crowns') for i in mat])
            if through > 0 and fol.any():
                Pf, Nf, mf = rasterise(pos, nrm, luv, faces[fol], W, H)
                if mf.any(): col[mf] += through * lighter.irradiance(Pf[mf], -Nf[mf], max(8, rays // 2), rng)
        except Exception:
            import traceback; traceback.print_exc()
        img[..., :3] = np.where(m[..., None], np.maximum(pyoidn.denoise(np.ascontiguousarray(col), filter_type='RTLightmap'), 0), 0)
        code, cm = sun_code(lighter, pos, nrm, luv, faces, W, H, m, vis); img[..., 3] = np.where(cm, code, 0)
        img[..., :3] = dilate(img[..., :3], m, 4); img[..., 3:] = dilate(img[..., 3:], cm, 4)
        # probes: indirect light arriving from six directions (+x -x +y -y +z -z) and the sun's reach
        pp = probe_points(lighter, t, w); probes = np.zeros((len(pp), 22), np.float32)
        if len(pp):
            probes[:, :3] = pp; probes[:, 3] = lighter.sun(pp, np.tile([0, 0, 1.0], (len(pp), 1)).astype(np.float32))
            for k, d in enumerate(([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1])):
                dv = np.array(d, np.float32)
                probes[:, 4 + 3 * k:7 + 3 * k] = lighter.irradiance(pp - dv * 0.6, np.tile(dv, (len(pp), 1)), max(16, rays // 2), rng)
        np.savez_compressed(dest, light=img.astype(np.float16), texels=int(m.sum()), probes=probes.astype(np.float32), seconds=time.time() - t0, rays=rays, sunCode='distance')
        print('light', t['name'], W, 'x', H, int(m.sum()), 'texels', len(pp), 'probes', round(time.time() - t0, 1), 's', flush=True)


# ---- check: the phone's drawing against a direct path trace ----------------------------------------------------------
def check(out, views, spp, width=320, height=180, fov=60):
    import mitsuba as mi
    out = Path(out); w, s = area_settings(out); parts = load_parts(out); L = json.loads((out/'surface'/'tiles.json').read_text())['tiles']
    baker = SB.AreaBaker(out); pages = []; d = {'type': 'scene'}
    for k, t in enumerate(L):                             # the same triangles, light-atlas uv with the tile number in front
        pos, nrm, uv, luv, faces, mat = tile_mesh(out, parts, t); lu = luv.copy(); lu[:, 0] += k
        mesh = mi.Mesh(f'l{k}', vertex_count=len(pos), face_count=len(faces), has_vertex_texcoords=True); p = mi.traverse(mesh)
        p['vertex_positions'] = mi.Float(pos.ravel()); p['faces'] = mi.UInt(faces.ravel().astype(np.uint32)); p['vertex_texcoords'] = mi.Float(lu.ravel()); p.update()
        d[f'l{k:04d}'] = mesh; lz = np.load(out/'surface'/f'{t["name"]}.light.npz'); pages.append(lz['light'].astype(np.float32)); coded = 'sunCode' in lz.files
    lscene = mi.load_dict(d); path = w['route']['path']; rng = np.random.default_rng(11); res = []; pics = []
    for i in range(views):
        p = path[int(rng.integers(len(path)))]; eye = np.array(p['origin']); yaw = math.radians(p['angles'][1] + rng.uniform(-60, 60))
        f = np.array([np.cos(yaw), np.sin(yaw), 0]); r = np.array([np.sin(yaw), -np.cos(yaw), 0]); u = np.cross(r, f)
        sensor = mi.load_dict({'type': 'perspective', 'fov': fov, 'fov_axis': 'y', 'far_clip': 1.0e6, 'to_world': mi.ScalarTransform4f().look_at(origin=eye.tolist(), target=(eye + f).tolist(), up=u.tolist()),
                               'film': {'type': 'hdrfilm', 'width': width, 'height': height, 'rfilter': {'type': 'box'}, 'pixel_format': 'rgba'},
                               'sampler': {'type': 'independent', 'sample_count': spp}})
        rgb, a = baker.render_aov(sensor, spp); truth = O.tone(rgb)
        sc = height / 2 / np.tan(np.radians(fov) / 2); xs, ys = np.meshgrid(np.arange(width) + .5 - width / 2, height / 2 - (np.arange(height) + .5))
        dirs = f[None, None] + (xs[..., None] * r + ys[..., None] * u) / sc; dirs /= np.linalg.norm(dirs, axis=-1, keepdims=True); dirs = dirs.reshape(-1, 3).astype(np.float32)
        o = np.tile(eye, (len(dirs), 1)).astype(np.float32)
        si = lscene.ray_intersect(mi.Ray3f(mi.Point3f(o[:, 0], o[:, 1], o[:, 2]), mi.Vector3f(dirs[:, 0], dirs[:, 1], dirs[:, 2])))
        hit = np.isfinite(np.array(si.t)) & (np.array(si.t) < 1e6); uvx = np.array(si.uv.x); uvy = np.array(si.uv.y)
        alb = a[..., 5:8].reshape(-1, 3); nn = a[..., 8:11].reshape(-1, 3); nn = nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-6)
        nn = np.where(((nn * dirs).sum(1) > 0)[:, None], -nn, nn); texel = np.zeros((len(dirs), 4), np.float32)
        page = np.clip(np.floor(uvx).astype(int), 0, len(pages) - 1)
        for k in np.unique(page[hit]):
            sel = hit & (page == k); img = pages[k]; H, W = img.shape[:2]; lu = (uvx[sel] - k) * W - .5; lv = uvy[sel] * H - .5
            x0 = np.clip(np.floor(lu).astype(int), 0, W - 1); y0 = np.clip(np.floor(lv).astype(int), 0, H - 1); x1 = np.clip(x0 + 1, 0, W - 1); y1 = np.clip(y0 + 1, 0, H - 1)
            fx = np.clip(lu - np.floor(lu), 0, 1)[:, None]; fy = np.clip(lv - np.floor(lv), 0, 1)[:, None]
            texel[sel] = (img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy) + (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy
        A = texel[:, 3].reshape(height, width); hm = hit.reshape(height, width); gx = np.zeros_like(A); gy = np.zeros_like(A)
        gx[:, :-1] = np.where(hm[:, :-1] & hm[:, 1:], np.abs(A[:, 1:] - A[:, :-1]), 0); gy[:-1] = np.where(hm[:-1] & hm[1:], np.abs(A[1:] - A[:-1]), 0)
        reach = sun_reach(texel[:, 3], coded, np.minimum(gx + gy, .5).ravel())[:, None]          # fwidth, as the shader takes it
        cosl = np.maximum(nn @ (-O.SUN), 0)[:, None]; lin = alb / np.pi * (texel[:, :3] + O.SUN_IRR * cosl * reach)
        got = O.tone(lin.reshape(height, width, 3)).reshape(-1, 3); got[~hit] = truth.reshape(-1, 3)[~hit]
        mae = float(np.abs(got.reshape(height, width, 3).astype(int) - truth.astype(int))[hit.reshape(height, width)].mean())
        lit = float(truth.astype(float)[hit.reshape(height, width)].mean()) if hit.any() else 0.0
        res.append({'eye': eye.round(0).tolist(), 'mae': round(mae, 2), 'brightness': round(lit, 1)}); pics.append(np.concatenate([got.reshape(height, width, 3), truth], 1))
    from PIL import Image
    Image.fromarray(np.concatenate(pics, 0)).save(out/'surface'/'check.png'); mm = [x['mae'] for x in res]
    ml = [x['mae'] for x in res if x['brightness'] >= DARK_VIEW]               # an almost black view scores near 0 and flatters the mean
    return {'views': res, 'meanMAE': round(float(np.mean(mm)), 2), 'meanLitMAE': round(float(np.mean(ml)), 2) if ml else None, 'litViews': len(ml),
            'worstMAE': max(mm), 'gateMAE': 6.0, 'pass': float(np.mean(mm)) <= 6.0 and (not ml or float(np.mean(ml)) <= 6.0),
            'picture': str(out/'surface'/'check.png'), 'layout': 'each row: surface light as the phone draws it (left), direct path trace (right)'}


# ---- pictures in the GPU's own compressed blocks (ASTC): a ninth to a quarter of the phone's memory for the same picture ----
def packed_picture(im, block):
    """A PIL picture (RGB or RGBA, sRGB values) as "JSTX": ASTC blocks for every level down to one pixel, the smaller levels
    made here in linear light (a box of four pixels each time, as the phone's GPU made them from the decoded picture).
    None when the encoder (the program named by ASTC_BIN, ARM's astcenc) is missing or fails: the caller keeps JPEG / PNG."""
    import os, subprocess, tempfile
    from PIL import Image
    exe = os.environ.get('ASTC_BIN')
    if not exe or not os.path.exists(exe): return None
    w, h = im.size; a = np.asarray(im.convert('RGBA'), np.float32) / 255
    cur = np.concatenate([np.where(a[..., :3] <= 0.04045, a[..., :3] / 12.92, ((a[..., :3] + 0.055) / 1.055) ** 2.4), a[..., 3:]], -1).astype(np.float32)
    levels = []; lw, lh = w, h; k = 0
    with tempfile.TemporaryDirectory() as td:
        while True:
            c = np.clip(cur[..., :3], 0, 1); shown = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
            px = (np.clip(np.concatenate([shown, cur[..., 3:]], -1), 0, 1) * 255 + 0.5).astype(np.uint8)
            src = os.path.join(td, f'l{k}.png'); dst = os.path.join(td, f'l{k}.astc'); Image.fromarray(px, 'RGBA').save(src)
            r = subprocess.run([exe, '-cs', src, dst, f'{block}x{block}', '-medium' if k < 2 else '-fast', '-silent'], capture_output=True)
            if r.returncode != 0 or not os.path.exists(dst):
                print('packed_picture: the encoder failed:', (r.stderr or r.stdout or b'')[-200:].decode(errors='replace'), flush=True); return None
            blocks = open(dst, 'rb').read()[16:]                               # (the .astc file's own 16-byte header is not kept)
            if len(blocks) != ((lw + block - 1) // block) * ((lh + block - 1) // block) * 16: return None
            levels.append(blocks)
            if lw == 1 and lh == 1: break
            nw, nh = max(1, lw // 2), max(1, lh // 2)
            cur = np.stack([np.asarray(Image.fromarray(np.ascontiguousarray(cur[..., ch]), 'F').resize((nw, nh), Image.BOX)) for ch in range(4)], -1)
            lw, lh = nw, nh; k += 1
    return b'JSTX' + struct.pack('<7I', 1, block, block, 1, w, h, len(levels)) + b''.join(struct.pack('<I', len(b)) + b for b in levels)


def unpacked_picture(d):
    """The largest level of a "JSTX" picture back as a PIL RGBA picture, through the same program's decoder (phone-check);
    mid grey when it cannot be read."""
    import os, subprocess, tempfile
    from PIL import Image
    grey = Image.new('RGBA', (4, 4), (128, 128, 128, 255))
    try:
        ver, bw, bh, flags, w, h, levels = struct.unpack('<7I', d[4:32]); n = struct.unpack('<I', d[32:36])[0]
        exe = os.environ.get('ASTC_BIN')
        if ver != 1 or not exe or not os.path.exists(exe): return grey
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, 'p.astc'); out = os.path.join(td, 'p.png')
            head = bytes([0x13, 0xAB, 0xA1, 0x5C, bw, bh, 1]) + w.to_bytes(3, 'little') + h.to_bytes(3, 'little') + (1).to_bytes(3, 'little')
            open(src, 'wb').write(head + d[36:36 + n])
            r = subprocess.run([exe, '-ds', src, out, '-silent'], capture_output=True)
            if r.returncode != 0 or not os.path.exists(out): return grey
            return Image.open(out).convert('RGBA').copy()
    except Exception:
        return grey


# ---- stream: the folder the phone uploads to Telegram -------------------------------------------------------------------
def material_file(info, size_max):
    """A material's texture as the phone loads it: PNG with the alpha mask for masked materials, JPEG for the rest."""
    from PIL import Image
    m = info['mat']
    if m['type'] == 'texture': im = Image.open(m['image']).convert('RGB')
    else: im = Image.new('RGB', (4, 4), tuple(int(round(min(max(c, 0), 1) * 255)) for c in m['rgb']))
    if max(im.size) > size_max: s = size_max / max(im.size); im = im.resize((max(1, round(im.size[0] * s)), max(1, round(im.size[1] * s))), Image.LANCZOS)
    import os
    if os.environ.get('ASTC_BIN'):
        # in the GPU's own blocks when the encoder is there: 4x4 for the road (painted lines) and tiny pictures, 5x5 for
        # cut-outs (leaf edges), 6x6 for the rest
        name = str(info.get('name', '')); src = im
        if m.get('mask'): src = im.convert('RGBA'); src.putalpha(Image.open(m['mask']).convert('L').resize(im.size, Image.NEAREST))
        packed = packed_picture(src, 4 if (name.startswith('road_') or max(im.size) <= 64) else (5 if m.get('mask') else 6))
        if packed is not None:
            # a plain copy for looking at the level without a phone (SaltlineBake/phoneview): named by the packed picture's own hash
            vd = os.environ.get('VIEWER_DIR')
            if vd:
                import hashlib
                os.makedirs(vd, exist_ok=True); pv = src.copy(); key = hashlib.sha256(packed).hexdigest()[:20]
                if m.get('mask'):
                    if max(pv.size) > 512: pv = pv.resize((max(1, pv.size[0] // 2), max(1, pv.size[1] // 2)), Image.NEAREST)
                    pv.save(os.path.join(vd, key + '.png'))
                else:
                    if max(pv.size) > 1024: pv.thumbnail((1024, 1024), Image.LANCZOS)
                    pv.convert('RGB').save(os.path.join(vd, key + '.jpg'), quality=86)
            return packed, 'jstx'
    buf = io.BytesIO()
    if m.get('mask'):
        a = Image.open(m['mask']).convert('L').resize(im.size, Image.NEAREST); im = im.convert('RGBA'); im.putalpha(a); im.save(buf, 'PNG', optimize=True); return buf.getvalue(), 'png'
    # (colour kept at full resolution: halved, a painted line against asphalt or a sign's edge comes out toothed)
    im.save(buf, 'JPEG', quality=92, optimize=True, subsampling=0); return buf.getvalue(), 'jpg'


def tile_file(name, bounds, pos, nrm, uv, luv, faces, mat, light_img, probes, materials):
    order = sorted(np.unique(mat).tolist(), key=lambda i: (materials[i]['masked'], i))      # opaque materials first, masked after
    draws = []; idx = []; first = 0
    for i in order:
        f = faces[mat == i]; idx.append(f.ravel()); draws.append({'material': int(i), 'first': first, 'count': int(f.size)}); first += f.size
    vert = np.concatenate([pos, nrm, uv, luv], 1).astype(np.float32); assert vert.shape[1] * 4 == VERTEX_STRIDE      # uv: glTF's, v down the image as Metal reads it
    ind = np.concatenate(idx).astype(np.uint32); lb = light_img.astype(np.float16).tobytes(); pb = probes.astype(np.float16).tobytes()
    blobs = [deflate(vert.tobytes()), deflate(ind.tobytes()), deflate(lb), deflate(pb)]; offs = np.cumsum([0] + [len(b) for b in blobs])
    H, W = light_img.shape[:2]
    header = {'format': 'jsnow-surface-tile-1', 'name': name, 'bounds': bounds,
              'vertices': {'count': int(len(vert)), 'stride': VERTEX_STRIDE, 'layout': 'float32 position xyz, normal xyz, texture uv, light uv', 'blob': [int(offs[0]), len(blobs[0]), int(len(vert) * VERTEX_STRIDE)]},
              'indices': {'count': int(len(ind)), 'blob': [int(offs[1]), len(blobs[1]), int(len(ind) * 4)]}, 'draws': draws,
              'light': {'width': int(W), 'height': int(H), 'format': 'rgba16f', 'blob': [int(offs[2]), len(blobs[2]), len(lb)]},
              'probes': {'count': int(len(probes)), 'layout': 'float16 x y z sun, +x -x +y -y +z -z rgb', 'blob': [int(offs[3]), len(blobs[3]), len(pb)]}}
    hj = json.dumps(header, separators=(',', ':')).encode()
    return b'JSNT' + struct.pack('<II', 1, len(hj)) + hj + b''.join(blobs)


def stream(out, game, light_format='split'):
    import compact_light as CL
    if light_format == 'split-half' and area_settings(out)[1]['atlasPadding'] < 4:
        raise SystemExit('--light split-half needs atlasPadding 4 or more in area.json (and tiles + light run again): with less, neighbouring charts mix')
    out = Path(out); w, s = area_settings(out); parts = load_parts(out); L = json.loads((out/'surface'/'tiles.json').read_text())['tiles']
    dst = out/f'{game}.stream'
    if dst.exists(): shutil.rmtree(dst)
    (dst/'regions').mkdir(parents=True); regions = {}
    def put(name, data):
        (dst/'regions'/f'{name}.jsnr').write_bytes(data); regions[name] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    materials = []
    for i, p in enumerate(parts):
        data, kind = material_file(p['info'], s['textureMax']); put(f'mat{i:03d}', data)
        materials.append({'region': f'mat{i:03d}', 'name': p['info']['name'], 'image': kind, 'masked': bool(p['info']['mat'].get('mask')),
                          'kind': p['info'].get('kind', 'plain'), 'glow': bool(p['info'].get('emissive'))})
    tiles_out = []; codes = set()
    for t in L:
        pos, nrm, uv, luv, faces, mat = tile_mesh(out, parts, t); lz = np.load(out/'surface'/f'{t["name"]}.light.npz')
        codes.add(str(lz['sunCode']) if 'sunCode' in lz.files else 'reach')
        data = tile_file(t['name'], t['bounds'], pos, nrm, uv, luv, faces, mat, lz['light'], lz['probes'], materials)
        if light_format.startswith('split'): data = CL.convert_tile(data, light_format == 'split-half')       # RGB9E5 indirect + 8-bit sun: 8 -> 5 bytes a texel on the GPU
        put(t['name'], data)
        tiles_out.append({'name': t['name'], 'bounds': t['bounds'], 'materials': sorted(int(x) for x in np.unique(mat)), 'bytes': len(data)})
    if len(codes) != 1: raise SystemExit(f'tiles were lit by different versions of the bake ({sorted(codes)}): delete surface/*.light.npz and run light again')
    # base.jsnw: no stored views; the level's triangles for the rules (line of sight, ground), the tiles and materials as regions
    tris = np.concatenate([p['v'][p['f']] for p in parts]).astype(np.float32); occ = deflate(b'\x00'); mesh = deflate(tris.tobytes())
    path = w['route']['path']
    header = {'format': 'jsnow-cells-1', 'level': w['name'], 'grid': [float(x) for x in w['grid']], 'eye': path[0]['origin'], 'colour': 'rgba', 'face': 256,
              'background': [float(x) for x in np.sqrt(np.clip(O.SKY, 0, 1))], 'exposure': O.EXPOSURE, 'palette': [0, 0],
              'occupancy': {'origin': [-1e6, -1e6, -1e6], 'voxel': 16, 'dims': [1, 1, 1], 'blob': [0, len(occ)]},
              'mesh': {'blob': [len(occ), len(mesh)], 'triangles': int(len(tris))}, 'cells': [],
              'streamed': {'regions': regions, 'note': 'surface light: tiles and materials are the regions'},
              'surface': {'format': 'jsnow-surface-1', 'tiles': tiles_out, 'materials': materials, 'sunTravels': [float(x) for x in O.SUN],
                          'sunIrradiance': [float(x) for x in O.SUN_IRR], 'sky': [float(x) for x in O.SKY], 'exposure': O.EXPOSURE, 'tileM': s['tileM'],
                          'sunCode': codes.pop(), 'lightFormat': CL.FORMAT if light_format.startswith('split') else 'rgba16f'},
              'atmosphere': {'sunTravels': [float(x) for x in O.SUN]},
              'source': f"{w['name']} ({w['source']}), imported by scene_bake.py; surface light path traced with Mitsuba 3, denoised with Open Image Denoise"}
    hj = json.dumps(header, separators=(',', ':')).encode()
    (dst/'base.jsnw').write_bytes(b'JSNW' + struct.pack('<II', 1, len(hj)) + hj + occ + mesh)
    (dst/'manifest.json').write_text(json.dumps({'kind': 'jsnow-surface-level', 'base': 'base.jsnw', 'regions': regions}, indent=1))
    # rules, route, extras and the population, as for stored-view games
    baker = SB.AreaBaker(out); SB.write_rules(baker, out, w)
    for n in ('openworld.rules', 'openworld-extras.json'): shutil.copy(out/n, dst/n)
    stretches = w['route']['stretches']
    (dst/'openworld-poses.json').write_text(json.dumps({'viewRows': 152, 'pixelAspect': 1, 'eyeHeight': 0, 'capture': {'width': 717, 'height': 330, 'fov': 60},
                                                        'poses': path[:8], 'path': path, 'stretches': stretches}))
    for n in ('actors.pga', 'skins.pgs'):
        for cand in (out/n, HERE.parents[1]/'JSNOWCells'/'Data'/n, HERE.parent/'assets'/n):
            if cand.exists(): shutil.copy(cand, dst/n); break
        else: print('note: no', n, '- copy it from the test world (Data/actors.pga, Data/skins.pgs) before uploading')
    # the loading screen's order: tiles nearest the route's start first (each with its materials), then the rest
    start = np.array(path[0]['origin']); order = []; seen = set()
    def centre(t): b = np.array(t['bounds']); return (b[0] + b[1]) / 2
    for t in sorted(tiles_out, key=lambda t: float(np.linalg.norm(centre(t)[:2] - start[:2]))):
        for name in [t['name']] + [materials[i]['region'] for i in t['materials']]:
            if name not in seen: seen.add(name); order.append(name)
    (dst/'prefetch-order.json').write_text(json.dumps({'note': 'tiles nearest the start first, each with its materials', 'order': [{'name': r, 'bytes': regions[r]['bytes'], 'sha256': regions[r]['sha256']} for r in order]}, separators=(',', ':')))
    total = sum(v['bytes'] for v in regions.values())
    print(f'{dst}: {len(tiles_out)} tiles, {len(materials)} materials, {total / 2**20:.1f} MB; launch HALLOW with  -hallow2 -autoplay -ow -game {game}')


# ---- phone check: the uploaded folder alone, drawn the way the phone's shader draws it ---------------------------------
def read_metal_frame(folder, row, i, eye, yaw, width, height, fov):
    """Require the exact reference camera and an intact opaque byte frame."""
    camera = row.get('camera', {}); name = row.get('file', '')
    if (name != f'view-{i:02d}.rgba' or row.get('width') != width or row.get('height') != height
            or camera.get('width') != width or camera.get('height') != height or camera.get('fov') != fov
            or not np.array_equal(np.asarray(camera.get('eye', [])), eye)
            or not math.isclose(camera.get('yawDegrees', math.inf), math.degrees(yaw), abs_tol=1e-9)):
        raise ValueError(f'Metal comparison camera mismatch in view {i}')
    raw = np.frombuffer((Path(folder)/name).read_bytes(), np.uint8)
    if raw.size != width * height * 4:
        raise ValueError(f'Metal comparison byte length mismatch in view {i}')
    rgba = raw.reshape(height, width, 4)
    if not (rgba[..., 3] == 255).all():
        raise ValueError(f'Metal comparison requires opaque RGBA in view {i}')
    return rgba[..., :3].astype(int)


def read_metal_result(folder, views, base):
    result = json.loads((Path(folder)/'result.json').read_text())
    if (result.get('status') != 'MAC_METAL_SURFACE_SMOKE' or result.get('phoneRun') is not False
            or result.get('packageBaseSHA256') != hashlib.sha256(base).hexdigest()
            or len(result.get('views', [])) != views):
        raise ValueError('Metal comparison requires a complete same-package Mac smoke result with matching view count')
    return result


def phone_check(out, game, views, spp, width=320, height=180, fov=60, ss=2, metal_frames=None, ahead=False, backdrop=None):
    """Reads only OUT/GAME.stream (what Telegram holds), builds the phone's picture from it - tile triangles, the game's
    textures as sent (sRGB, repeat, bilinear), light atlas, probes unused - with the phone shader's formula, and compares
    it with a direct path trace. Catches anything lost between the bake and the phone: texture orientation, materials,
    tile files, compression. Pixels whose first surface is a cut-out (alpha below 0.5) are left out and counted."""
    import mitsuba as mi
    from PIL import Image
    out = Path(out); w, st = area_settings(out); dst = out/f'{game}.stream'; baker = SB.AreaBaker(out)
    observed = None
    if metal_frames is not None:
        metal_frames = Path(metal_frames)
        observed = read_metal_result(metal_frames, views, (dst/'base.jsnw').read_bytes())
    def inflate(b, n):
        d = zlib.decompressobj(-15); r = d.decompress(b) + d.flush(); assert len(r) == n; return r
    raw = (dst/'base.jsnw').read_bytes(); n = struct.unpack('<I', raw[8:12])[0]; sf = json.loads(raw[12:12 + n])['surface']
    coded = sf.get('sunCode') == 'distance'
    mats = []
    for m in sf['materials']:
        mb = (dst/'regions'/f"{m['region']}.jsnr").read_bytes()
        im = unpacked_picture(mb) if mb[:4] == b'JSTX' else Image.open(io.BytesIO(mb)).convert('RGBA')
        a = np.asarray(im).astype(np.float32) / 255; rgb = a[..., :3]; lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        mats.append((lin, a[..., 3], m['masked']))
    tiles = []; d0 = {'type': 'scene'}; d1 = {'type': 'scene'}
    for k, t in enumerate(sf['tiles']):
        b = (dst/'regions'/f"{t['name']}.jsnr").read_bytes(); n = struct.unpack('<I', b[8:12])[0]; th = json.loads(b[12:12 + n]); base = 12 + n
        def blob(sec): r = th[sec]['blob']; return inflate(b[base + r[0]:base + r[0] + r[1]], r[2])
        V = np.frombuffer(blob('vertices'), np.float32).reshape(-1, 10); I = np.frombuffer(blob('indices'), np.uint32).reshape(-1, 3)
        import compact_light as CL
        L = CL.tile_light(th, lambda r: inflate(b[base + r[0]:base + r[0] + r[1]], r[2]))      # either light format, as the phone reads it
        tri_mat = np.zeros(len(I), np.int32)
        for dr in th['draws']: tri_mat[dr['first'] // 3:(dr['first'] + dr['count']) // 3] = dr['material']
        tiles.append((L, tri_mat))
        for dd, col in ((d0, 6), (d1, 8)):
            mesh = mi.Mesh(f'p{k}', vertex_count=len(V), face_count=len(I), has_vertex_normals=True, has_vertex_texcoords=True); p = mi.traverse(mesh)
            p['vertex_positions'] = mi.Float(V[:, :3].ravel()); p['vertex_normals'] = mi.Float(V[:, 3:6].ravel()); p['faces'] = mi.UInt(I.ravel())
            p['vertex_texcoords'] = mi.Float(V[:, col:col + 2].ravel()); p.update(); dd[f'p{k:04d}'] = mesh
    s0 = mi.load_dict(d0); s1 = mi.load_dict(d1)
    shape_tile = {}
    import drjit as dr
    for k, sh in enumerate(s0.shapes()): shape_tile[int(dr.reinterpret_array(mi.UInt32, mi.ShapePtr(sh))[0])] = int(sh.id()[1:])
    def bilinear(img, u, v, wrap):
        H, W = img.shape[:2]; x = u * W - .5; y = v * H - .5; x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
        if wrap: X0, X1, Y0, Y1 = x0 % W, (x0 + 1) % W, y0 % H, (y0 + 1) % H
        else: X0, X1, Y0, Y1 = np.clip(x0, 0, W - 1), np.clip(x0 + 1, 0, W - 1), np.clip(y0, 0, H - 1), np.clip(y0 + 1, 0, H - 1)
        q = img if img.ndim == 3 else img[..., None]
        return ((q[Y0, X0] * (1 - fx) + q[Y0, X1] * fx) * (1 - fy) + (q[Y1, X0] * (1 - fx) + q[Y1, X1] * fx) * fy)
    path = w['route']['path']; rng = np.random.default_rng(11); res = []; pics = []; sun = np.array(sf['sunTravels']); sirr = np.array(sf['sunIrradiance']); expo = sf['exposure']
    sky = None
    if backdrop:                      # the far world as a 360-degree picture (sky.json beside it): filled in where no surface is hit
        bj = json.loads(Path(backdrop).read_text()); sky = np.asarray(Image.open(Path(backdrop).parent / bj['image']).convert('RGB'))
        SH, SW = sky.shape[:2]; su, sv = bj['sunPixel']; saz = math.radians(bj['sunAzimuthDeg'])
    def tone(x):
        x = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)
        return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.clip(x, 0.0031308, None), 1 / 2.4) - 0.055)
    for i in range(views):
        if ahead: p = path[int((i + 0.5) / views * (len(path) - 1))]; eye = np.array(p['origin']); yaw = math.radians(p['angles'][1]); f = np.array([np.cos(yaw), np.sin(yaw), -0.06]); f /= np.linalg.norm(f)
        else: p = path[int(rng.integers(len(path)))]; eye = np.array(p['origin']); yaw = math.radians(p['angles'][1] + rng.uniform(-60, 60)); f = np.array([np.cos(yaw), np.sin(yaw), 0])
        r = np.array([np.sin(yaw), -np.cos(yaw), 0]); u = np.cross(r, f)
        sensor = mi.load_dict({'type': 'perspective', 'fov': fov, 'fov_axis': 'y', 'far_clip': 1.0e6, 'to_world': mi.ScalarTransform4f().look_at(origin=eye.tolist(), target=(eye + f).tolist(), up=u.tolist()),
                               'film': {'type': 'hdrfilm', 'width': width, 'height': height, 'rfilter': {'type': 'box'}, 'pixel_format': 'rgba'},
                               'sampler': {'type': 'independent', 'sample_count': spp}})
        truth = O.tone(baker.render(sensor, spp)[0]).astype(int)
        W2, H2 = width * ss, height * ss; sc = H2 / 2 / np.tan(np.radians(fov) / 2)
        xs, ys = np.meshgrid(np.arange(W2) + .5 - W2 / 2, H2 / 2 - (np.arange(H2) + .5))
        dirs = f[None, None] + (xs[..., None] * r + ys[..., None] * u) / sc; dirs /= np.linalg.norm(dirs, axis=-1, keepdims=True); dirs = dirs.reshape(-1, 3).astype(np.float32)
        o = np.tile(eye, (len(dirs), 1)).astype(np.float32); ray = mi.Ray3f(mi.Point3f(o[:, 0], o[:, 1], o[:, 2]), mi.Vector3f(dirs[:, 0], dirs[:, 1], dirs[:, 2]))
        a = s0.ray_intersect(ray); b2 = s1.ray_intersect(ray)
        hit = np.isfinite(np.array(a.t)) & (np.array(a.t) < 1e6); prim = np.array(a.prim_index).astype(int)
        sid = np.array(dr.reinterpret_array(mi.UInt32, a.shape)).astype(np.int64)
        uv0 = np.stack([np.array(a.uv.x), np.array(a.uv.y)], 1); uv1 = np.stack([np.array(b2.uv.x), np.array(b2.uv.y)], 1)
        nn = np.stack([np.array(a.sh_frame.n.x), np.array(a.sh_frame.n.y), np.array(a.sh_frame.n.z)], 1)
        back = (nn * dirs).sum(1) > 0; nn = np.where(back[:, None], -nn, nn)
        col = np.zeros((len(dirs), 3)); cut = np.zeros(len(dirs), bool)
        tile_of = np.array([shape_tile.get(int(x), -1) for x in sid])
        for k, (L, tri_mat) in enumerate(tiles):
            sel = hit & (tile_of == k)
            if not sel.any(): continue
            mat = tri_mat[np.clip(prim[sel], 0, len(tri_mat) - 1)]; Lt = bilinear(L, uv1[sel, 0], uv1[sel, 1], False)
            alb = np.zeros((sel.sum(), 3)); alpha = np.ones(sel.sum())
            for m in np.unique(mat):
                q = mat == m; lin, al, masked = mats[m]; alb[q] = bilinear(lin, uv0[sel][q, 0], uv0[sel][q, 1], True)
                if masked: alpha[q] = bilinear(al, uv0[sel][q, 0], uv0[sel][q, 1], True)[:, 0]
            cosl = np.maximum(nn[sel] @ (-sun), 0)[:, None]
            col[sel] = tone(alb / np.pi * (Lt[:, :3] + sirr * cosl * sun_reach(Lt[:, 3], coded)[:, None]) * expo); cut[np.nonzero(sel)[0][alpha < 0.5]] = True
        col = col.reshape(H2, W2, 3).reshape(height, ss, width, ss, 3).mean((1, 3)); keep = (hit & ~cut).reshape(H2, W2).reshape(height, ss, width, ss).all((1, 3))
        got = (np.clip(col, 0, 1) * 255 + 0.5).astype(int)
        if sky is not None:           # the picture as the phone shows it: surfaces, and the backdrop wherever there is none
            dd = dirs.reshape(H2, W2, 3).reshape(height, ss, width, ss, 3).mean((1, 3)); dd /= np.linalg.norm(dd, axis=-1, keepdims=True)
            az = np.arctan2(dd[..., 1], dd[..., 0]); el = np.arcsin(np.clip(dd[..., 2], -1, 1))
            uu = (su - (((az - saz + np.pi) % (2 * np.pi)) - np.pi) / (2 * np.pi) * SW) % SW; vv = np.clip(SH / 2 - el / np.pi * SH, 0, SH - 1)
            view = got.copy(); view[~keep] = sky[vv.astype(int), uu.astype(int) % SW][~keep]
            Image.fromarray(view.astype(np.uint8)).save(out/'surface'/f'view-{i:02d}.png')
        if observed is not None:
            got = read_metal_frame(metal_frames, observed['views'][i], i, eye, yaw, width, height, fov)
        got[~keep] = truth[~keep]
        mae = float(np.abs(got - truth)[keep].mean()) if keep.any() else 0.0
        lit = float(truth[keep].mean()) if keep.any() else 0.0
        record = {'eye': eye.round(0).tolist(), 'mae': round(mae, 2), 'brightness': round(lit, 1), 'skippedPixels': int((~keep).sum())}
        if observed is not None:
            back_pixels = back.reshape(height, ss, width, ss).all((1, 3)) & keep
            front_pixels = (~back).reshape(height, ss, width, ss).all((1, 3)) & keep
            for label, selected in [('back', back_pixels), ('front', front_pixels)]:
                record[label+'Pixels'] = int(selected.sum())
                record[label+'MAE'] = round(float(np.abs(got-truth)[selected].mean()), 2) if selected.any() else None
            np.savez_compressed(out/'surface'/f'metal-reference-{i:02d}.npz', truth=truth.astype(np.uint8), keep=keep, back=back_pixels, front=front_pixels)
        res.append(record); pics.append(np.concatenate([got.astype(np.uint8), truth.astype(np.uint8)], 1))
    picture = out/'surface'/('metal-check.png' if observed is not None else 'phone-check.png')
    Image.fromarray(np.concatenate(pics, 0)).save(picture); mm = [x['mae'] for x in res]
    ml = [x['mae'] for x in res if x['brightness'] >= DARK_VIEW]               # an almost black view scores near 0 and flatters the mean
    return {'views': res, 'meanMAE': round(float(np.mean(mm)), 2), 'meanLitMAE': round(float(np.mean(ml)), 2) if ml else None, 'litViews': len(ml),
            'worstMAE': max(mm), 'gateMAE': 6.0, 'pass': float(np.mean(mm)) <= 6.0 and (not ml or float(np.mean(ml)) <= 6.0),
            'picture': str(picture), 'comparisonRenderer': 'Mac Metal' if observed is not None else 'software formula', 'phoneRun': False,
            'layout': 'each row: prepared package rendering (left), direct path trace (right); skippedPixels: sky, cut-out leaves and pixels on an edge, not compared'}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['tiles', 'light', 'check', 'stream', 'phone-check']); ap.add_argument('paths', nargs='+')
    ap.add_argument('--rays', type=int, default=64); ap.add_argument('--part', default='0/1'); ap.add_argument('--views', type=int, default=6); ap.add_argument('--spp', type=int, default=64)
    ap.add_argument('--light', choices=['split', 'split-half', 'rgba16f'], default='split', help='tile light format written by stream')
    ap.add_argument('--width', type=int, default=320); ap.add_argument('--height', type=int, default=180); ap.add_argument('--fov', type=float, default=60)
    ap.add_argument('--ahead', action='store_true', help='phone-check: look straight down the route (a driver\'s view)'); ap.add_argument('--backdrop', help='phone-check: sky.json of a 360-degree backdrop')
    ap.add_argument('--metal-frames', help='compare actual Mac Metal smoke frames instead of the software texture-sampling approximation')
    a = ap.parse_args(); out = a.paths[0]
    if a.cmd == 'tiles': tiles(out)
    elif a.cmd == 'light': light(out, a.rays, a.part)
    elif a.cmd == 'check': print(json.dumps(check(out, a.views, a.spp)))
    elif a.cmd == 'stream': stream(out, a.paths[1], a.light)
    elif a.cmd == 'phone-check': print(json.dumps(phone_check(out, a.paths[1], a.views, a.spp, width=a.width, height=a.height, fov=a.fov, metal_frames=a.metal_frames, ahead=a.ahead, backdrop=a.backdrop)))


if __name__ == '__main__':
    main()
