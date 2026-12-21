"""Synthetic 300 m x 300 m city block for the surface-light scale test (9 Dec 2026): ground in 30 m squares, 49 box
buildings 8-40 m tall on 40 m blocks with 12 m streets, three flat-colour materials. Usage: python3 make_city.py AREA"""
import json, sys
from pathlib import Path
import numpy as np

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(3)
V = {0: [], 1: [], 2: []}; F = {0: [], 1: [], 2: []}; N = {0: [], 1: [], 2: []}

def quad(m, a, b, c, d, n):
    base = len(V[m]); V[m] += [a, b, c, d]; N[m] += [n] * 4; F[m] += [[base, base + 1, base + 2], [base, base + 2, base + 3]]

size, cell = 300.0, 30.0
for i in range(int(size / cell)):                 # ground (glTF: y up)
    for j in range(int(size / cell)):
        x0, z0 = i * cell, j * cell; x1, z1 = x0 + cell, z0 + cell
        quad(0, [x0, 0, z0], [x0, 0, z1], [x1, 0, z1], [x1, 0, z0], [0, 1, 0])
block, road = 40.0, 12.0
for i in range(int(size / block)):
    for j in range(int(size / block)):
        x0 = i * block + road / 2; z0 = j * block + road / 2; x1 = x0 + block - road; z1 = z0 + block - road
        h = float(rng.uniform(8, 40))
        quad(1, [x0, 0, z0], [x1, 0, z0], [x1, h, z0], [x0, h, z0], [0, 0, -1])
        quad(1, [x1, 0, z1], [x0, 0, z1], [x0, h, z1], [x1, h, z1], [0, 0, 1])
        quad(1, [x0, 0, z1], [x0, 0, z0], [x0, h, z0], [x0, h, z1], [-1, 0, 0])
        quad(1, [x1, 0, z0], [x1, 0, z1], [x1, h, z1], [x1, h, z0], [1, 0, 0])
        quad(2, [x0, h, z0], [x1, h, z0], [x1, h, z1], [x0, h, z1], [0, 1, 0])
blob = b''; views = []; accessors = []; prims = []
mats = [{'name': 'asphalt', 'pbrMetallicRoughness': {'baseColorFactor': [0.18, 0.18, 0.19, 1]}},
        {'name': 'walls', 'pbrMetallicRoughness': {'baseColorFactor': [0.62, 0.55, 0.45, 1]}},
        {'name': 'roofs', 'pbrMetallicRoughness': {'baseColorFactor': [0.30, 0.22, 0.20, 1]}}]
for m in range(3):
    v = np.array(V[m], np.float32); n = np.array(N[m], np.float32); f = np.array(F[m], np.uint32)
    uv = np.stack([v[:, 0] / 4 + v[:, 1] / 4, v[:, 2] / 4], 1).astype(np.float32)
    for arr, typ, target in ((v, 'VEC3', 34962), (n, 'VEC3', 34962), (uv, 'VEC2', 34962), (f.ravel(), 'SCALAR', 34963)):
        b = arr.tobytes(); views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(b), 'target': target})
        blob += b + b'\0' * ((4 - len(b) % 4) % 4)
        acc = {'bufferView': len(views) - 1, 'componentType': 5125 if typ == 'SCALAR' else 5126,
               'count': int(len(arr) if typ != 'SCALAR' else arr.size), 'type': typ}
        if arr is v: acc['min'] = v.min(0).tolist(); acc['max'] = v.max(0).tolist()
        accessors.append(acc)
    k = len(accessors) - 4
    prims.append({'attributes': {'POSITION': k, 'NORMAL': k + 1, 'TEXCOORD_0': k + 2}, 'indices': k + 3, 'material': m})
g = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}], 'meshes': [{'primitives': prims}],
     'materials': mats, 'accessors': accessors, 'bufferViews': views, 'buffers': [{'uri': 'area.bin', 'byteLength': len(blob)}]}
(out/'area.bin').write_bytes(blob); (out/'area.gltf').write_text(json.dumps(g))
json.dump({'points': [{'pos': [3, 1.6, 6], 'yaw': 0, 'mode': 'walk'}, {'pos': [280, 1.6, 6], 'yaw': 0, 'mode': 'walk'}]}, open(out/'route.json', 'w'))
json.dump({'name': 'Synthetic city block (scale test)', 'sun': [0.45, 0.3, -0.84], 'sunIrradiance': [3.3, 3.1, 2.8], 'sky': [0.16, 0.22, 0.34],
           'exposure': 1.3, 'tileM': 48, 'texelCm': 25, 'textureMax': 1024}, open(out/'area.json', 'w'))
print('wrote', out, sum(len(F[m]) for m in range(3)), 'triangles')
