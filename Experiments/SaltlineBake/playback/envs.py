"""SALTLINE: what the car mirrors. Panoramas of the real surroundings (bake.py RING_PANO: e*.jpg, e*.json; branches saltline-pano-*) -> OUT/e*.rze and envs.json for Real.swift.
  ASTC_BIN=... python3 envs.py OUT FOLDER [FOLDER ...]
A .rze holds the panorama in seven steps, each half as wide: as sharp as it was taken, then as metal of roughness 0.1, 0.2, 0.35, 0.55, 0.8 mirrors it, and last what falls on a matt surface; all worked out in light and kept in the pictures' own grey values, ASTC 6x6."""
import sys, os, glob, json, ctypes, subprocess, struct, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = os.environ.get('TMPDIR', '/tmp'); so = TMP + '/envs-%d.so' % os.getuid(); src = HERE + '/envs.c'
if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src): subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', src, '-o', so, '-lm'], check=True)
C = ctypes.CDLL(so); fp = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
def light(c):          # (pz_light)
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4); p = c.max(-1, keepdims=True); hi = p > 0.76; p0 = 0.0576 / np.maximum(1 - p, 0.075) + 0.52; g = 1 - 1 / (0.15 * (p0 - p) + 1); c = np.where(hi, np.maximum((c - p * g) / (1 - g), 0) * (p0 / np.maximum(p, 1e-6)), c)
    m = c.min(-1, keepdims=True); return c + (np.where(m < 0.04, 0.4 * np.sqrt(np.maximum(m, 0)), m + 0.04) - m)
def shown(c):          # (pz_shown)
    m = c.min(-1, keepdims=True); c = c - np.where(m < 0.08, m - 6.25 * m * m, 0.04); p = c.max(-1, keepdims=True); hi = p > 0.76; q = 1 - 0.0576 / np.where(hi, p - 0.52, 1); g = 1 - 1 / (0.15 * (p - q) + 1); c = np.where(hi, c * (q / np.maximum(p, 1e-6)) * (1 - g) + q * g, c)
    c = np.maximum(c, 0); return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
def steps(jpg):
    a = cv2.imread(jpg)[:, :, ::-1].astype(np.float32) / 255; L = [a]; h, w = a.shape[:2]; l = np.ascontiguousarray(light(a), np.float32); half = cv2.resize(l, (w // 2, h // 2), interpolation=cv2.INTER_AREA); q = np.ascontiguousarray(cv2.resize(l, (w // 4, h // 4), interpolation=cv2.INTER_AREA)); e = np.ascontiguousarray(cv2.resize(l, (w // 16, h // 16), interpolation=cv2.INTER_AREA)); half = np.ascontiguousarray(half)
    for k, rough in enumerate((0.1, 0.2, 0.35, 0.55, 0.8, None), 1):
        W, H = w >> k, h >> k; o = np.zeros((H, W, 3), np.float32); s = half if k == 1 else q if k < 4 else e
        if rough is None: C.soften(fp(e), e.shape[1], e.shape[0], fp(o), W, H, ctypes.c_float(1), ctypes.c_float(1.5707))
        else: pw = 2 / rough ** 4 / 4 - 0.5; C.soften(fp(s), s.shape[1], s.shape[0], fp(o), W, H, ctypes.c_float(max(pw, 1.0)), ctypes.c_float(min(1.5, 3.1 * (1 / max(pw, 1.0)) ** .5)))          # (round the mirrored ray the cone is four times as wide as round the normal)
        L.append(np.clip(shown(o), 0, 1).astype(np.float32))
    return L
def main(out, *folders):
    os.makedirs(out, exist_ok=True); every = []; exe = os.environ['ASTC_BIN']
    for f in folders:
        for j in sorted(glob.glob(f + '/**/e*.json', recursive=True)):
            m = json.load(open(j)); n = m['name']; every.append(dict(name=n, s=m['s'], car=m['car'], yaw=m['yaw'])); o = out + '/' + n + '.rze'
            if os.path.exists(o): continue
            L = steps(j[:-5] + '.jpg'); b = b''
            for k, a in enumerate(L):
                t = TMP + '/envs-%d' % os.getpid(); cv2.imwrite(t + '.png', np.round(a[:, :, ::-1] * 255).astype(np.uint8)); subprocess.run([exe, '-cl', t + '.png', t + '.astc', '6x6', '-medium', '-silent'], check=True); b += open(t + '.astc', 'rb').read()[16:]
            open(o, 'wb').write(b'RZE1' + struct.pack('<5I', L[0].shape[1], L[0].shape[0], len(L), 6, 0) + b); print(n, len(b) // 1024, 'KB', flush=True)
    have = json.load(open(out + '/envs.json')) if os.path.exists(out + '/envs.json') else []; got = {e['name']: e for e in have + every}; json.dump(sorted(got.values(), key=lambda e: e['s']), open(out + '/envs.json', 'w'))
if __name__ == '__main__': main(*sys.argv[1:])
