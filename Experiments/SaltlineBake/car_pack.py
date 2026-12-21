"""The SALTLINE car for the phone: car.glb (exported by parts/p90_area.py) -> car.json + car.bin + textures, the format
Drive.swift (JSNOWCells) draws live.

  python3 car_pack.py CAR.glb OUT_DIR

Car space: x forward, y left, z up, metres; origin on the ground under the middle of the car.
car.bin: float32 vertices (position xyz, normal xyz, uv) = 32 bytes each, then uint32 indices.
car.json: {"vertexCount", "indexCount", "bounds": [lo, hi], "parts": [{"first", "count", "material"}],
           "materials": [{"name", "base": [r,g,b,a] linear, "metal", "rough", "emit": [r,g,b], "texture": file or null, "mask": bool, "kind"}]}
kind: "paint" (clear coat), "glass", "light" (emissive), "tyre", "plain".
"""
import io, json, struct, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'ProvingGround' / 'world'))
from scene_bake import load_gltf, accessor, _local                       # the same glTF reader the area import uses


def main(src, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    g, bufs, folder = load_gltf(src)
    from PIL import Image

    def image_bytes(ti):
        t = g['textures'][ti]; im = g['images'][t['source']]
        if 'uri' in im: return (Path(folder) / im['uri']).read_bytes()
        v = g['bufferViews'][im['bufferView']]; return bufs[v['buffer']][v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]

    mats = []; tex_done = {}
    for i, m in enumerate(g.get('materials', [])):
        name = m.get('name', f'm{i}'); pbr = m.get('pbrMetallicRoughness', {}); low = name.lower()
        base = [float(x) for x in pbr.get('baseColorFactor', [1, 1, 1, 1])]
        em = np.array(m.get('emissiveFactor', [0, 0, 0]), float) * m.get('extensions', {}).get('KHR_materials_emissive_strength', {}).get('emissiveStrength', 1.0)
        tex = None
        if 'baseColorTexture' in pbr:
            ti = pbr['baseColorTexture']['index']
            if ti not in tex_done:
                im = Image.open(io.BytesIO(image_bytes(ti))); has_a = im.mode in ('RGBA', 'LA')
                im = im.convert('RGBA' if has_a else 'RGB')
                if max(im.size) > 1024: s = 1024 / max(im.size); im = im.resize((round(im.size[0] * s), round(im.size[1] * s)), Image.LANCZOS)
                fn = f'car_tex{ti}.png' if has_a else f'car_tex{ti}.jpg'; im.save(out / fn, **({} if has_a else {'quality': 90}))
                tex_done[ti] = fn
            tex = tex_done[ti]
        kind = 'plain'
        if 'paint' in low: kind = 'paint'
        elif 'glass' in low or 'window' in low or m.get('alphaMode') == 'BLEND': kind = 'glass'
        elif any(k in low for k in ('brakelight', 'headlight', 'signallight', 'taillight', 'led', 'lamp', 'brake_light', 'light_bar')): kind = 'light'
        elif 'tire' in low or 'tyre' in low or 'rubber' in low: kind = 'tyre'
        mats.append({'name': name, 'base': base, 'metal': float(pbr.get('metallicFactor', 1.0)), 'rough': float(pbr.get('roughnessFactor', 1.0)),
                     'emit': (em.tolist() if kind == 'light' else [0.0, 0.0, 0.0]), 'texture': tex, 'mask': m.get('alphaMode') == 'MASK', 'kind': kind})
    if not mats: mats = [{'name': 'default', 'base': [0.5, 0.5, 0.5, 1], 'metal': 0, 'rough': 0.6, 'emit': [0, 0, 0], 'texture': None, 'mask': False, 'kind': 'plain'}]

    groups = {}
    def walk(n, parent):
        node = g['nodes'][n]; M = parent @ _local(node)
        if 'mesh' in node:
            for prim in g['meshes'][node['mesh']]['primitives']:
                if prim.get('mode', 4) != 4: continue
                at = prim['attributes']; P = accessor(g, bufs, at['POSITION']).astype(np.float64)
                idx = accessor(g, bufs, prim['indices']).ravel().astype(np.int64) if 'indices' in prim else np.arange(len(P))
                W = (M[:3, :3] @ P.T + M[:3, 3:4]).T
                if 'NORMAL' in at:
                    Nm = np.linalg.inv(M[:3, :3]).T; N = (Nm @ accessor(g, bufs, at['NORMAL']).astype(np.float64).T).T
                    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
                else: N = np.zeros_like(W); N[:, 1] = 1
                UV = accessor(g, bufs, at['TEXCOORD_0']).astype(np.float32) if 'TEXCOORD_0' in at else np.zeros((len(W), 2), np.float32)
                if np.linalg.det(M[:3, :3]) < 0: idx = idx.reshape(-1, 3)[:, ::-1].ravel()
                groups.setdefault(min(prim.get('material', 0), len(mats) - 1), []).append((W, N, UV, idx.reshape(-1, 3)))
        for c in node.get('children', []): walk(c, M)
    for n in g['scenes'][g.get('scene', 0)]['nodes']: walk(n, np.eye(4))

    # glTF (x left, y up, z forward: the car faces +Z) -> car space (x forward, y left, z up)
    def tocar(a): return np.stack([a[:, 2], a[:, 0], a[:, 1]], 1)
    # the wheels are their own parts, so the phone can spin them with the speed and turn the front ones with the steering;
    # brake calipers stay with their wheel's steering but do not spin
    WHEEL = ('tire', 'tyre', 'rim', 'disc', 'wheel', 'brake', 'hub', 'lug')
    wheelish = {mi for mi in groups if any(k in mats[mi]['name'].lower() for k in WHEEL) and 'light' not in mats[mi]['name'].lower()}
    allV = np.concatenate([tocar(W) for items in groups.values() for W, N, UV, F in items])
    lo0 = allV.min(0); hi0 = allV.max(0); shift = np.array([(lo0[0] + hi0[0]) / 2, (lo0[1] + hi0[1]) / 2, lo0[2]])
    chunks = {}                                          # (material, wheel or -1) -> list of (V, F)
    for mi, items in groups.items():
        for W, N, UV, F in items:
            P = tocar(W) - shift; Vx = np.concatenate([P, tocar(N), UV], 1).astype(np.float32)
            if mi in wheelish:
                c = P[F].mean(1); wk = (c[:, 0] < 0).astype(int) * 2 + (c[:, 1] < 0).astype(int)     # 0 front-left, 1 front-right, 2 rear-left, 3 rear-right
                for w in range(4):
                    sel = F[wk == w]
                    if len(sel): chunks.setdefault((mi, w), []).append((Vx, sel))
            else: chunks.setdefault((mi, -1), []).append((Vx, F))
    wheels = []
    for w in range(4):                                    # each wheel's centre: the middle of its tyre (or of all its parts)
        pts = [Vx[sel.ravel(), :3] for (mi, ww), lst in chunks.items() if ww == w and any(k in mats[mi]['name'].lower() for k in ('tire', 'tyre')) for Vx, sel in lst]
        if not pts: pts = [Vx[sel.ravel(), :3] for (mi, ww), lst in chunks.items() if ww == w for Vx, sel in lst]
        if pts: q = np.concatenate(pts); a = q.min(0); b = q.max(0); wheels.append({'centre': ((a + b) / 2).round(4).tolist(), 'radius': round(float(max(b[0] - a[0], b[2] - a[2]) / 2), 4)})
        else: wheels.append({'centre': [0, 0, 0.34], 'radius': 0.34})
    V = []; I = []; parts = []; base = 0; first = 0
    for (mi, w), lst in sorted(chunks.items()):
        cnt = 0
        for Vx, F in lst:
            used, inv = np.unique(F.ravel(), return_inverse=True)
            V.append(Vx[used]); I.append((inv + base).astype(np.uint32)); base += len(used); cnt += F.size
        parts.append({'first': first, 'count': cnt, 'material': mi, 'wheel': w, 'spin': bool(w >= 0 and 'brake' not in mats[mi]['name'].lower())}); first += cnt
    V = np.concatenate(V); I = np.concatenate(I).ravel()
    lo = V[:, :3].min(0); hi = V[:, :3].max(0)
    (out / 'car.bin').write_bytes(V.tobytes() + I.astype(np.uint32).tobytes())
    (out / 'car.json').write_text(json.dumps({'vertexCount': int(len(V)), 'indexCount': int(len(I)), 'bounds': [lo.tolist(), hi.tolist()], 'wheels': wheels, 'parts': parts, 'materials': mats}, indent=1))
    print('wheels', wheels)
    print(f'car: {len(V)} vertices, {len(I) // 3} triangles, {len(mats)} materials, size {np.round(hi - lo, 2).tolist()} m (forward, left, up)')
    for m in mats: print('  ', m['kind'], m['name'], m['texture'] or '')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
