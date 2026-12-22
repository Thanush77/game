"""Any game's area into HALLOW: a glTF 2.0 scene (meshes, base-colour textures, alpha masks, emissive surfaces) plus a camera
route becomes the same stored-view package, open-world rules and Telegram stream folder as the test worlds (ow_bake.py),
so the phone plays it with no change. Whatever reads a game's own files only has to write this glTF and route.json.

  AREA/area.gltf or AREA/area.glb   the area, glTF units (metres, +Y up), any node hierarchy, KHR_materials_emissive_strength
  AREA/route.json                   {"points": [{"pos": [x, y, z], "yaw": deg, "mode": "walk"|"ride"|"fly", "speed": m/s}, ...]}
                                    the eye position in glTF coordinates; yaw 0 = looking along +X, 90 = along -Z (glTF);
                                    consecutive points are joined at their speed (default walk 1.6, ride 11, fly 30 m/s)
  AREA/area.json (optional)         {"name": "...", "grid": [x, y, z] inches, "spread": lattice steps either side of the route,
                                     "sun": [x, y, z] direction the light travels (ours: +Z up), "sunIrradiance": [r, g, b],
                                     "sky": [r, g, b], "exposure": 1.3, "foliage": ["name part", ...], "water": [...], "glow": [...],
                                     "population": "normal" | "brutal"}

  python3 scene_bake.py import  AREA OUT          glTF -> OUT/world.npz, world.json, route (checks every reference)
  python3 scene_bake.py lattice OUT
  python3 scene_bake.py cells   OUT [--spp N] [--part I/N]
  python3 scene_bake.py package OUT               OUT/openworld.jsnw, openworld-poses.json, openworld.rules, openworld-extras.json
  python3 scene_bake.py check   OUT [--views N]   package against a direct path trace (gate 6)
  python3 scene_bake.py stream  OUT GAME          OUT/GAME.stream: base, regions, manifest, rules, poses, prefetch order (+ actors/skins)
"""
import argparse, base64, hashlib, json, math, os, shutil, struct, sys, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ow_bake as O
from route_sampling import road_samples
B = O.B

IN = 39.37                                         # inches per metre (the engine's unit)
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], np.float64)   # glTF (x, y up, z) -> ours (x, -z, z up): a rotation, winding kept
SPEEDS = {'walk': 1.6, 'ride': 11.0, 'fly': 30.0}
MODES = {'ride': 0, 'walk': 1, 'fly': 2}


# ---------------------------------------------------------------- glTF reading
def _quat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def _local(node):
    if 'matrix' in node: return np.array(node['matrix'], np.float64).reshape(4, 4).T
    M = np.eye(4); s = np.array(node.get('scale', [1, 1, 1]), float)
    M[:3, :3] = _quat(node.get('rotation', [0, 0, 0, 1])) * s[None, :]; M[:3, 3] = node.get('translation', [0, 0, 0]); return M


def load_gltf(path):
    """Returns (gltf json, list of buffers as bytes, folder)."""
    path = Path(path); data = path.read_bytes()
    if data[:4] == b'glTF':                                                     # .glb: header, JSON chunk, BIN chunk
        n = struct.unpack_from('<I', data, 8)[0]; o = 12; g = None; binc = b''
        while o < n:
            ln, kind = struct.unpack_from('<II', data, o); chunk = data[o + 8:o + 8 + ln]; o += 8 + ln
            if kind == 0x4E4F534A: g = json.loads(chunk)
            elif kind == 0x004E4942: binc = chunk
    else: g = json.loads(data); binc = b''
    bufs = []
    for b in g.get('buffers', []):
        uri = b.get('uri')
        if uri is None: bufs.append(binc)
        elif uri.startswith('data:'): bufs.append(base64.b64decode(uri.split(',', 1)[1]))
        else: bufs.append((path.parent / uri).read_bytes())
    return g, bufs, path.parent


def accessor(g, bufs, i):
    a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]
    dt = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a['componentType']]
    k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]; item = np.dtype(dt).itemsize * k
    stride = v.get('byteStride') or item; start = v.get('byteOffset', 0) + a.get('byteOffset', 0); buf = bufs[v['buffer']]
    if stride == item: arr = np.frombuffer(buf, dt, a['count'] * k, start).reshape(a['count'], k)
    else: arr = np.stack([np.frombuffer(buf, dt, k, start + j * stride) for j in range(a['count'])])
    if a.get('normalized') and dt != np.float32: arr = arr.astype(np.float32) / np.iinfo(dt).max
    return arr


def import_area(area, out):
    """glTF + route -> world.npz (ow_bake's part list, with textured materials) and world.json (route, bounds, settings)."""
    area = Path(area); out = Path(out); (out/'textures').mkdir(parents=True, exist_ok=True)
    src = next((area/n for n in ('area.glb', 'area.gltf') if (area/n).exists()), None)
    if src is None: raise SystemExit(f'{area}: no area.gltf or area.glb')
    cfg = json.loads((area/'area.json').read_text()) if (area/'area.json').exists() else {}
    g, bufs, folder = load_gltf(src); from PIL import Image
    pats = {k: [s.lower() for s in cfg.get(k, [])] for k in ('foliage', 'water', 'glow')}
    def img_path(tex_index):
        t = g['textures'][tex_index]; im = g['images'][t['source']]
        if 'uri' in im: return folder / im['uri']
        v = g['bufferViews'][im['bufferView']]; raw = bufs[v['buffer']][v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]
        p = out/'textures'/f'embedded{t["source"]}.png'; import io; Image.open(io.BytesIO(raw)).save(p); return p
    mats = []
    for i, m in enumerate(g.get('materials', [{}]) or [{}]):
        name = m.get('name', f'material{i}'); pbr = m.get('pbrMetallicRoughness', {}); f = np.array(pbr.get('baseColorFactor', [1, 1, 1, 1]), float)
        info = {'name': name, 'mat': {'type': 'diffuse', 'rgb': (np.power(np.clip(f[:3], 0, 1), 1 / 2.2)).tolist()}, 'emissive': False, 'kind': 'plain'}
        if 'baseColorTexture' in pbr:
            p = img_path(pbr['baseColorTexture']['index']); im = Image.open(p); rgba = np.asarray(im.convert('RGBA'), np.float32) / 255
            rgba[..., :3] *= f[:3]; rgba[..., 3] *= f[3]                         # the colour factor, folded into a copy
            col = out/'textures'/f'm{i:03d}_colour.png'; Image.fromarray((rgba[..., :3] * 255 + 0.5).astype(np.uint8)).save(col)
            info['mat'] = {'type': 'texture', 'image': str(col)}
            if m.get('alphaMode') == 'MASK':
                cut = m.get('alphaCutoff', 0.5); a = out/'textures'/f'm{i:03d}_mask.png'
                Image.fromarray(((rgba[..., 3] >= cut) * 255).astype(np.uint8)).save(a); info['mat']['mask'] = str(a)
        em = np.array(m.get('emissiveFactor', [0, 0, 0]), float) * m.get('extensions', {}).get('KHR_materials_emissive_strength', {}).get('emissiveStrength', 1)
        low = name.lower()
        if em.max() > 0.05 or any(s in low for s in pats['glow']): info['emissive'] = True; info['kind'] = 'glow'
        elif any(s in low for s in pats['water']): info['kind'] = 'water'
        elif m.get('alphaMode') == 'MASK' or any(s in low for s in pats['foliage']): info['kind'] = 'foliage'
        mats.append(info)
    # every mesh primitive, in world space and our axes, grouped by material
    groups = {}
    def walk(n, parent):
        node = g['nodes'][n]; M = parent @ _local(node)
        if 'mesh' in node:
            for prim in g['meshes'][node['mesh']]['primitives']:
                if prim.get('mode', 4) != 4: continue                           # triangles only
                at = prim['attributes']; P = accessor(g, bufs, at['POSITION']).astype(np.float64)
                idx = accessor(g, bufs, prim['indices']).ravel().astype(np.int64) if 'indices' in prim else np.arange(len(P))
                W = (C @ (M[:3, :3] @ P.T + M[:3, 3:4])).T * IN
                Nn = None
                if 'NORMAL' in at:
                    Nm = np.linalg.inv(M[:3, :3]).T; Nn = (C @ (Nm @ accessor(g, bufs, at['NORMAL']).astype(np.float64).T)).T
                    Nn /= np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-9)
                UV = accessor(g, bufs, at['TEXCOORD_0']).astype(np.float32) if 'TEXCOORD_0' in at else None
                # glTF's v runs down the image, and so does Mitsuba's (checked: v = 0.1 reads the top rows), so uv is used as it is
                if np.linalg.det(M[:3, :3]) < 0: idx = idx.reshape(-1, 3)[:, ::-1].ravel()   # mirrored node: keep the winding
                groups.setdefault(prim.get('material', 0), []).append((W, idx.reshape(-1, 3), Nn, UV))
        for c in node.get('children', []): walk(c, M)
    for n in g['scenes'][g.get('scene', 0)]['nodes']: walk(n, np.eye(4))
    arrays = {'cmap': np.zeros((2, 2, 3), np.uint16), 'roadtex': np.zeros((2, 2, 3), np.uint16), 'height': np.zeros((2, 2), np.float32)}
    parts = []; lo = np.full(3, np.inf); hi = np.full(3, -np.inf); tris = 0
    for mi_, items in sorted(groups.items()):
        V = []; F = []; NN = []; UVS = []; base = 0
        for W, f, Nn, UV in items:
            V.append(W); F.append(f + base); base += len(W)
            NN.append(Nn if Nn is not None else np.zeros_like(W)); UVS.append(UV if UV is not None else np.zeros((len(W), 2), np.float32))
        V = np.concatenate(V).astype(np.float32); F = np.concatenate(F).astype(np.int32); k = len(parts)
        arrays[f'v{k}'] = V; arrays[f'f{k}'] = F; arrays[f'n{k}'] = np.concatenate(NN).astype(np.float32); arrays[f'uv{k}'] = np.concatenate(UVS).astype(np.float32)
        info = dict(mats[mi_]) if mi_ < len(mats) else {'name': f'material{mi_}', 'mat': {'type': 'diffuse', 'rgb': [0.7, 0.7, 0.7]}, 'emissive': False, 'kind': 'plain'}
        name = info['name']
        info['name'] = ('crowns_' if info['kind'] == 'foliage' else 'lake' if info['kind'] == 'water' else '') + name   # ow_bake's flags by name
        parts.append(json.dumps(info)); lo = np.minimum(lo, V.min(0)); hi = np.maximum(hi, V.max(0)); tris += len(F)
    arrays['parts'] = np.array(parts)
    np.savez_compressed(out/'world.npz', **arrays)
    # the route: our axes, 20 poses a second
    r = json.loads((area/'route.json').read_text())['points']
    pts = [(C @ np.array(p['pos'], float)) * IN for p in r]
    path, stretches = [], []
    for j in range(len(r) - 1):
        a, b = pts[j], pts[j + 1]; mode = r[j].get('mode', 'walk'); speed = float(r[j].get('speed', SPEEDS[mode])) * IN
        ya, yb = float(r[j].get('yaw', 0)), float(r[j + 1].get('yaw', r[j].get('yaw', 0)))
        dy = (yb - ya + 180) % 360 - 180; steps = max(1, int(round(np.linalg.norm(b - a) / speed * 20)))
        if not stretches or stretches[-1]['name'] != mode: stretches.append({'name': mode, 'from': len(path), 'to': len(path)})
        for s in range(steps):
            t = s / steps; path.append({'origin': (a + (b - a) * t).round(2).tolist(), 'angles': [0.0, ya + dy * t, 0.0]})
        stretches[-1]['to'] = len(path)
    path.append({'origin': pts[-1].round(2).tolist(), 'angles': [0.0, float(r[-1].get('yaw', 0)), 0.0]}); stretches[-1]['to'] = len(path)
    world = {'name': cfg.get('name', area.name), 'source': src.name, 'bounds': [lo.tolist(), hi.tolist()], 'triangles': int(tris),
             'grid': cfg.get('grid', O.GRID), 'spread': int(cfg.get('spread', 1)), 'sun': cfg.get('sun', O.SUN.tolist()),
             'sunIrradiance': cfg.get('sunIrradiance', O.SUN_IRR.tolist()), 'sky': cfg.get('sky', O.SKY.tolist()), 'exposure': cfg.get('exposure', O.EXPOSURE),
             'population': cfg.get('population', 'normal'), 'route': {'path': path, 'stretches': stretches},
             'tileM': float(cfg.get('tileM', 48)), 'texelCm': float(cfg.get('texelCm', 8)), 'textureMax': int(cfg.get('textureMax', 1024)),
             'foliageTexelScale': float(cfg.get('foliageTexelScale', 1.0))}      # surface_bake.py
    (out/'world.json').write_text(json.dumps(world))
    if (area/'sky_light.exr').exists(): shutil.copy(area/'sky_light.exr', out/'sky_light.exr')      # the far world as light (AreaBaker)
    print(f'imported {src.name}: {len(parts)} materials, {tris} triangles, bounds {np.round(lo / IN, 1).tolist()} .. {np.round(hi / IN, 1).tolist()} m;'
          f' route {len(path)} poses = {len(path) / 20:.1f} s')


# ---------------------------------------------------------------- the bake, with ow_bake's code
def configure(out):
    """Points ow_bake at this area: its grid, light, exposure and route."""
    w = json.loads((Path(out)/'world.json').read_text())
    O.GRID = [float(x) for x in w['grid']]; O.SUN = np.array(w['sun'], float) / np.linalg.norm(w['sun'])
    O.SUN_IRR = np.array(w['sunIrradiance'], float); O.SKY = np.array(w['sky'], float); O.EXPOSURE = float(w['exposure']); O.BRUTAL = False
    O.ride = lambda _out: (w['route']['path'], w['route']['stretches'], {})
    return w


def sky_emitter(mi, path, sky_mean):
    """The far world as the level's sky light: a small 360-degree picture in linear light (the level's own backdrop: photographed
    sky, sun glow, far hills, sea), instead of one flat sky colour. So a wall facing the sunset is lit warm and bright, one
    facing away from it dim and blue, and the light under a canopy has the colour of the patch of sky it can see.
    The picture's layout is the Blender camera's (looking north, level: the middle column is +Y, three quarters across is +X,
    the top row straight up). Which turn of Mitsuba's own frame that is, is settled here by trial: each quarter turn (and the
    mirrored picture) is asked for the light from a few thousand directions and compared with the picture itself.
    The whole is scaled so the open ground gets as much sky light as the flat sky gave (the game's exposure stays right)."""
    a = np.array(mi.Bitmap(str(path)).convert(mi.Bitmap.PixelFormat.RGB, mi.Struct.Type.Float32, False), np.float32)[..., :3]
    a = np.nan_to_num(a, nan=0.0, posinf=0.0, neginf=0.0); H, W = a.shape[:2]
    def lookup(img, d):
        az = np.arctan2(d[:, 1], d[:, 0]); el = np.arcsin(np.clip(d[:, 2], -1, 1))
        u = (0.5 - (az - np.pi / 2) / (2 * np.pi)) % 1.0; v = 0.5 - el / np.pi
        return img[np.clip((v * H).astype(int), 0, H - 1), np.clip((u * W).astype(int), 0, W - 1)]
    rng = np.random.default_rng(3); n = 6000
    z = rng.uniform(0.03, 0.98, n); ph = rng.uniform(0, 2 * np.pi, n); r = np.sqrt(1 - z * z); dirs = np.stack([r * np.cos(ph), r * np.sin(ph), z], 1).astype(np.float32)
    want = lookup(a, dirs).mean(1)
    # sky light on open level ground from the picture: the integral of radiance x cosine over the upper half (uniform in z: weight z x 2 pi)
    E = float((want * z).mean() * 2 * np.pi * (0.98 - 0.03) / 1.0); scale = float(np.pi * np.mean(sky_mean) / max(E, 1e-6))
    integ = mi.load_dict({'type': 'path', 'max_depth': 2}); sampler = mi.load_dict({'type': 'independent'}); best = None
    for flip in (False, True):
        f = path if not flip else str(path) + '.flip.exr'
        if flip: mi.Bitmap(np.ascontiguousarray(a[:, ::-1])).write(f)
        for k in range(4):
            c, s_ = [(1, 0), (0, 1), (-1, 0), (0, -1)][k]
            rz = np.array([[c, -s_, 0, 0], [s_, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], float)
            M = rz @ np.array([[-1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)           # Mitsuba's up (+y) to the world's up (+z)
            try: T = mi.ScalarTransform4f(M.tolist())
            except Exception: T = mi.ScalarTransform4f(mi.ScalarMatrix4f(M.tolist()))
            e = {'type': 'envmap', 'filename': str(f), 'scale': scale, 'to_world': T}
            sc = mi.load_dict({'type': 'scene', 'sky': e}); sampler.seed(1, n)
            spec, _, _ = integ.sample(sc, sampler, mi.Ray3f(mi.Point3f(0, 0, 0), mi.Vector3f(dirs[:, 0], dirs[:, 1], dirs[:, 2])))
            got = (np.array(spec[0]) + np.array(spec[1]) + np.array(spec[2])) / 3 / scale
            cc = float(np.corrcoef(np.nan_to_num(got), want)[0, 1])
            print('sky light: mirrored' if flip else 'sky light: as rendered', 'turn', k * 90, 'matches the picture', round(cc, 3), flush=True)
            if best is None or cc > best[0]: best = (cc, e)
    if best[0] < 0.8: raise RuntimeError(f'no turn of the sky picture matches it (best {best[0]:.2f})')
    sun_way = -np.array(O.SUN, float); toward = lookup(a, (sun_way / np.linalg.norm(sun_way))[None].astype(np.float32))[0]; away = lookup(a, (sun_way * [-1, -1, 1] / np.linalg.norm(sun_way))[None].astype(np.float32))[0]
    print('sky light from', Path(path).name, W, 'x', H, 'scale', round(scale, 3), 'radiance toward the sun', (toward * scale).round(2).tolist(), 'opposite', (away * scale).round(2).tolist(), 'match', round(best[0], 3), flush=True)
    return best[1]


class AreaBaker(O.Baker):
    """ow_bake's baker, with textures and alpha masks (the test worlds only had flat colours and two colour maps)."""
    def __init__(self, out):
        import mitsuba as mi
        mi.set_variant('llvm_ad_rgb'); self.mi = mi
        z = np.load(Path(out)/'world.npz'); infos = [json.loads(s) for s in z['parts']]
        d = {'type': 'scene'}; self.emissive = []; self.foliage = []; self.water = []; self.parts = []
        for i, info in enumerate(infos):
            v = z[f'v{i}']; f = z[f'f{i}']; uv = z[f'uv{i}']; nn = z[f'n{i}']
            has_n = bool(np.abs(nn).sum() > 0)
            self.parts.append({'v': v, 'f': f})
            mesh = mi.Mesh(info['name'], vertex_count=len(v), face_count=len(f), has_vertex_normals=has_n, has_vertex_texcoords=True)
            p = mi.traverse(mesh); p['vertex_positions'] = mi.Float(v.ravel()); p['faces'] = mi.UInt(f.ravel().astype(np.uint32)); p['vertex_texcoords'] = mi.Float(uv.ravel())
            if has_n: p['vertex_normals'] = mi.Float(nn.ravel())
            p.update()
            m = info['mat']
            if m['type'] == 'texture': base = {'type': 'diffuse', 'reflectance': {'type': 'bitmap', 'filename': m['image'], 'filter_type': 'bilinear'}}
            else: base = {'type': 'diffuse', 'reflectance': {'type': 'rgb', 'value': O.srgb_lin(m['rgb']).tolist()}}
            bsdf = {'type': 'twosided', 'bsdf': base}
            if m.get('mask'): bsdf = {'type': 'mask', 'opacity': {'type': 'bitmap', 'filename': m['mask'], 'raw': True, 'filter_type': 'nearest'}, 'material': bsdf}
            mesh.set_bsdf(mi.load_dict(bsdf)); key = f'm{i:03d}'
            # a tree's far stand-in card stands inside the tree's own real geometry: it takes light but must not shade the leaves round it
            if '_lod_' in info['name']: continue
            d[key] = mesh
            if info['emissive']: self.emissive.append(key)
            if info['name'].startswith('crowns'): self.foliage.append(key)
            if info['name'].startswith('lake'): self.water.append(key)
        d['sun'] = {'type': 'directional', 'direction': O.SUN.tolist(), 'irradiance': {'type': 'rgb', 'value': O.SUN_IRR.tolist()}}
        d['sky'] = {'type': 'constant', 'radiance': {'type': 'rgb', 'value': O.SKY.tolist()}}
        sky_file = Path(out)/'sky_light.exr'
        if sky_file.exists() and os.environ.get('FLAT_SKY') != '1':
            try: d['sky'] = sky_emitter(mi, sky_file, O.SKY)
            except Exception:
                import traceback; traceback.print_exc(); print('sky light: the flat sky colour is used instead', flush=True)
        self.scene = mi.load_dict(d)
        import drjit as dr
        reg = {s.id(): int(dr.reinterpret_array(mi.UInt32, mi.ShapePtr(s))[0]) for s in self.scene.shapes()}
        self.glow = [reg[n] for n in self.emissive]; self.leaf = [reg[n] for n in self.foliage]; self.wet = [reg[n] for n in self.water]
        self.integrator = mi.load_dict({'type': 'aov', 'aovs': 'dd.y:depth,alb:albedo,nn:sh_normal,si:shape_index', 'integrator': {'type': 'path', 'max_depth': 4}})


def lattice(out, w):
    """Stored views along the route, `spread` lattice steps either side of it (room to look and move around)."""
    grid = np.array(O.GRID); keys = []; seen = set(); s = w['spread']
    for p in w['route']['path']:
        b = np.round(np.array(p['origin']) / grid).astype(int)
        for dx in range(-s, s + 1):
            for dy in range(-s, s + 1):
                k = (int(b[0] + dx), int(b[1] + dy), int(b[2]))
                if k not in seen: seen.add(k); keys.append(list(k))
    return keys


def write_rules(baker, out, w):
    """openworld.rules for an imported area: ground heights under a grid (rays straight down), the route as the road,
    no obstacles or houses beyond the level's own triangles (the phone takes those from the package)."""
    out = Path(out); lo, hi = np.array(w['bounds'][0]), np.array(w['bounds'][1])
    step = float(np.clip(max(hi[0] - lo[0], hi[1] - lo[1]) / 128, 1 * IN, 8 * IN))        # 1 m in a building, up to 8 m in open land
    nx = max(2, int(math.ceil((hi[0] - lo[0]) / step)) + 1); ny = max(2, int(math.ceil((hi[1] - lo[1]) / step)) + 1)
    X, Y = np.meshgrid(lo[0] + np.arange(nx) * step, lo[1] + np.arange(ny) * step)
    # rays start 2 m above the highest walked or ridden point of the route, so roofs and ceilings above it are not taken
    # for ground (a fly-only route starts above everything)
    path = w['route']['path']; ground = [path[i]['origin'][2] for st in w['route']['stretches'] if st['name'] != 'fly' for i in range(st['from'], min(st['to'], len(path)))]
    top = min(hi[2] + 100, max(ground) + 2 * IN) if ground else hi[2] + 100
    org = np.stack([X.ravel(), Y.ravel(), np.full(X.size, top)], 1); t, _ = baker.cast(org, np.tile([0, 0, -1.0], (X.size, 1)))
    H = np.where(np.isfinite(t), top - t, lo[2]).reshape(ny, nx).astype(np.float32)
    road = road_samples(path, O.WALK_EYE)
    start = np.array(path[0]['origin']); obs = np.zeros((0, 3), np.float32); boxes = np.zeros((0, 6), np.float32)
    f = np.array([lo[0], lo[1], step, -1e9, start[0], start[1], 0, start[0], start[1], start[0] + 200, start[1], 0, start[0], start[1]], np.float32)
    n = np.array([0, nx, ny, 0, 0, len(road), 0, 0], np.int32)
    (out/'openworld.rules').write_bytes(b'OWR1' + n.tobytes() + f.tobytes() + H.tobytes() + obs.tobytes() + boxes.tobytes() + road.tobytes())
    # the phone lights the people and animals with the same sun as the stored views (sunTravels: the direction the light travels)
    (out/'openworld-extras.json').write_text(json.dumps({'fires': [], 'smoke': [], 'sunTravels': [float(x) for x in O.SUN], 'source': w['source']}))
    print('rules:', (out/'openworld.rules').stat().st_size, 'bytes; height grid', nx, 'x', ny, 'step', round(step / IN, 2), 'm, rays from', round(top / IN, 2), 'm;',
          'ground', round(float(H.min()) / IN, 2), '..', round(float(H.max()) / IN, 2), 'm')


def name_package(out, w):
    """ow_bake writes the test world's name and source into the package header; put the imported area's there instead."""
    f = Path(out)/'openworld.jsnw'; raw = f.read_bytes(); assert raw[:4] == b'JSNW'
    version, n = struct.unpack('<II', raw[4:12]); header = json.loads(raw[12:12 + n]); blobs = raw[12 + n:]
    header['level'] = w['name']
    header['source'] = f"{w['name']} ({w['source']}), imported by scene_bake.py; path traced with Mitsuba 3, denoised with Open Image Denoise"
    hj = json.dumps(header, separators=(',', ':')).encode()
    f.write_bytes(b'JSNW' + struct.pack('<II', version, len(hj)) + hj + blobs)


def stream(out, game):
    """OUT/GAME.stream, the folder HALLOW uploads to Telegram: base + regions (regions.py) + rules, poses, extras,
    the population's meshes and skins, and the order the route first needs the regions (the loading screen's)."""
    out = Path(out); dst = out/f'{game}.stream'
    if dst.exists(): shutil.rmtree(dst)
    sys.path.insert(0, str(HERE.parents[1]/'JSNOWCells')); import regions as R
    R.split(out/'openworld.jsnw', dst, [6, 6, 4])
    for n in ('openworld.rules', 'openworld-poses.json', 'openworld-extras.json'): shutil.copy(out/n, dst/n)
    for n in ('actors.pga', 'skins.pgs'):
        for cand in (out/n, HERE.parents[1]/'JSNOWCells'/'Data'/n, HERE.parent/'assets'/n):
            if cand.exists(): shutil.copy(cand, dst/n); break
        else: print('note: no', n, '- copy it from the test world (Data/brutal.stream) before uploading')
    _, header, _, _ = R.load_split(dst); regs = header['streamed']['regions']; grid = header['grid']
    have = {tuple(c['k']) for c in header['cells']}; region_of = {tuple(c['k']): c['r'] for c in header['cells']}
    path = json.loads((dst/'openworld-poses.json').read_text())['path']; order = []; seen = set()
    for p in path:
        ks = sorted((k for k in R.needed_keys(p['origin'], grid, 3) if k in have), key=lambda k: sum((k[j] * grid[j] - p['origin'][j]) ** 2 for j in range(3)))
        for k in ks:
            r = region_of[k]
            if r not in seen: seen.add(r); order.append(r)
    order += [r for r in regs if r not in seen]
    (dst/'prefetch-order.json').write_text(json.dumps({'note': 'regions in the order the route first needs them', 'order': [{'name': r, 'bytes': regs[r]['bytes'], 'sha256': regs[r]['sha256']} for r in order]}, separators=(',', ':')))
    total = sum((dst/'regions'/f'{r}.jsnr').stat().st_size for r in regs)
    print(f'{dst}: {len(regs)} regions, {total / 2**20:.1f} MB; launch HALLOW with  -hallow2 -autoplay -ow -game {game}')


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('cmd', choices=['import', 'lattice', 'cells', 'package', 'check', 'stream']); a.add_argument('paths', nargs='+')
    a.add_argument('--spp', type=int, default=16); a.add_argument('--views', type=int, default=6); a.add_argument('--part', default='0/1'); a.add_argument('--limit', type=int, default=0)
    x = a.parse_args()
    if x.cmd == 'import': import_area(x.paths[0], x.paths[1]); return
    out = Path(x.paths[0]); w = configure(out)
    if x.cmd == 'stream': stream(out, x.paths[1]); return
    if x.cmd == 'lattice':
        keys = lattice(out, w); (out/'lattice.json').write_text(json.dumps({'grid': O.GRID, 'keys': keys, 'spp': x.spp})); print(len(keys), 'lattice points'); return
    baker = AreaBaker(out)
    if x.cmd == 'cells':
        keys = json.loads((out/'lattice.json').read_text())['keys']; part, parts = map(int, x.part.split('/')); keys = keys[part::parts]
        (out/'cells').mkdir(exist_ok=True); done = 0; t0 = time.time()
        for k in keys:
            f = out/'cells'/('%d_%d_%d.npz' % tuple(k))
            if f.exists(): continue
            col, inv = O.render_cell(baker, k, x.spp); np.savez(f, col=col, inv=inv); done += 1
            print('cell', k, done, 'avg s', round((time.time() - t0) / done, 1), flush=True)
            if x.limit and done >= x.limit: break
    elif x.cmd == 'package':
        keys = json.loads((out/'lattice.json').read_text())['keys']; header, path = O.write_package(baker, out, keys)
        name_package(out, w); write_rules(baker, out, w); print('package', (out/'openworld.jsnw').stat().st_size, 'bytes,', len(header['cells']), 'views')
    elif x.cmd == 'check':
        r = O.check(baker, out, x.views, x.spp); print(json.dumps({k: r[k] for k in ('meanMAE', 'worstMAE', 'pass')} if isinstance(r, dict) and 'meanMAE' in r else r))


if __name__ == '__main__':
    main()
