"""Splits an already packed car (car.json + car.bin, car_pack.py's format) so each wheel's parts are their own draws:
the phone then spins the wheels with the speed and turns the front ones with the steering. Vertices stay as they are."""
import json, sys, numpy as np, pathlib
d = pathlib.Path(sys.argv[1]); j = json.loads((d / 'car.json').read_text())
if 'wheels' in j: print('already split'); sys.exit(0)
raw = (d / 'car.bin').read_bytes(); nv = j['vertexCount']; ni = j['indexCount']
V = np.frombuffer(raw[:nv * 32], np.float32).reshape(nv, 8); I = np.frombuffer(raw[nv * 32:nv * 32 + ni * 4], np.uint32)
mats = j['materials']; WHEEL = ('tire', 'tyre', 'rim', 'disc', 'wheel', 'brake', 'hub', 'lug')
def wheelish(mi): n = mats[mi]['name'].lower(); return any(k in n for k in WHEEL) and 'light' not in n and mats[mi].get('kind') != 'light'
chunks = []
for p in j['parts']:
    F = I[p['first']:p['first'] + p['count']].reshape(-1, 3)
    if wheelish(p['material']):
        c = V[F, :3].mean(1); wk = (c[:, 0] < 0).astype(int) * 2 + (c[:, 1] < 0).astype(int)
        for w in range(4):
            sel = F[wk == w]
            if len(sel): chunks.append((p['material'], w, sel))
    else: chunks.append((p['material'], -1, F))
wheels = []
for w in range(4):
    sel = [F for mi, ww, F in chunks if ww == w and any(k in mats[mi]['name'].lower() for k in ('tire', 'tyre'))] or [F for mi, ww, F in chunks if ww == w]
    q = V[np.concatenate(sel).ravel(), :3]; a = q.min(0); b = q.max(0)
    wheels.append({'centre': ((a + b) / 2).round(4).tolist(), 'radius': round(float(max(b[0] - a[0], b[2] - a[2]) / 2), 4)})
parts = []; out = []; first = 0
for mi, w, F in chunks:
    out.append(F.ravel()); parts.append({'first': first, 'count': int(F.size), 'material': mi, 'wheel': w, 'spin': bool(w >= 0 and 'brake' not in mats[mi]['name'].lower())}); first += F.size
I2 = np.concatenate(out).astype(np.uint32); assert I2.size == ni
(d / 'car.bin').write_bytes(V.astype(np.float32).tobytes() + I2.tobytes())
j['parts'] = parts; j['wheels'] = wheels; (d / 'car.json').write_text(json.dumps(j, indent=1))
print('wheels', wheels); print(len(parts), 'parts,', sum(1 for p in parts if p['wheel'] >= 0), 'on wheels')
