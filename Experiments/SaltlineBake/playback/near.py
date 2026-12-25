"""SALTLINE: how far off what the car mirrors stands (Real.swift, rz_meet), so that trees, rail and palms run along the paint instead of fading from one panorama to the next.
  python3 near.py ENVS.json PANORAMAS OUT/car-near.bin          (PANORAMAS: the folder of e*.jpg that envs.py had; about 6 minutes on two cores)
For every two metres of the road one square of 96 x 96 bytes over all directions from a little below the horizon to the zenith (rz_oct): 0.3 / 255 over a metre, sideways of the road; 0: far away. Found by near.c. Then nine
numbers of three colours for each panorama: the light of all sides on a matt surface (rz_fall), fitted to envs.py's softest step.
"NEA1", panoramas, 96, 3 (steps from one panorama to the next), slices; bytes; floats. It belongs to the envs.json it was made with (Real.swift asks for the same number of panoramas)."""
import sys, os, json, math, struct, ctypes, subprocess, time, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import envs
TMP = os.environ.get('TMPDIR', '/tmp'); so = TMP + '/near-%d.so' % os.getuid(); subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', '-w', HERE + '/near.c', '-o', so, '-lm'], check=True); C = ctypes.CDLL(so)
F = ctypes.POINTER(ctypes.c_float); f = ctypes.c_float; fp = lambda a: np.ascontiguousarray(a, np.float32).ctypes.data_as(F); op = lambda a: a.ctypes.data_as(F); up = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_ubyte))
INV = np.array([0] + [1 / d for d in (200, 100, 60, 45, 35, 28, 23, 19, 16, 14, 12, 10.5, 9.2, 8.2, 7.3, 6.6, 6, 5.4, 4.9, 4.4, 4, 3.6)], np.float32)
N, STEPS, TOP, W, w, h, E0, E1 = 96, 3, 0.3, 768, 512, 128, math.radians(-12), math.radians(78)
def main(js, folder, out):
    E = sorted(json.load(open(js)), key=lambda e: e['s']); P = np.array([e['car'] for e in E]); YAW = np.array([e['yaw'] for e in E]); n = len(E); SL = (n - 1) * STEPS + 1; held = {}
    def pano(k):
        if k not in held:
            if len(held) > 12: held.pop(min(held))
            held[k] = np.ascontiguousarray(cv2.resize(cv2.imread(folder + '/' + E[k]['name'] + '.jpg')[:, :, ::-1], (W, W // 2), interpolation=cv2.INTER_AREA))
        return held[k]
    i = np.arange(SL); a = np.minimum(i // STEPS, n - 2); t = (i / STEPS - a)[:, None]; pos = P[a] * (1 - t) + P[a + 1] * t; yaw = YAW[a] * (1 - t[:, 0]) + YAW[a + 1] * t[:, 0]; right = np.stack([np.sin(yaw), -np.cos(yaw)], 1); raw = np.zeros((SL, h, w), np.float32)
    for q in range(SL):
        k, s = a[q], t[q, 0]; vs = [k - 1, k + 1, k, k - 2] if s == 0 else [k, k + 1, k - 1, k + 2] if s < .5 else [k + 1, k, k + 2, k - 1] if s < 1 else [k, k + 1, k - 1, k - 2]
        vs = [min(max(v, 0), n - 1) for v in vs]          # (at a panorama's own place it says nothing about distance: its neighbours do)
        V = [pano(v) for v in vs]; ptr = (ctypes.POINTER(ctypes.c_ubyte) * 4)(*[up(v) for v in V]); o = np.zeros((h, w), np.float32)
        C.near_(ptr, W, W // 2, fp([pos[q] - P[v] for v in vs]), fp(right[q]), fp(INV), len(INV), f(.75), w, h, f(E0), f(E1), f(12), f(50), f(.05), f(16), f(.3), op(o)); raw[q] = np.interp(o, np.arange(len(INV)), INV)
        if q % 50 == 0: print(q, 'of', SL, flush=True)
    def med(r): return np.stack([cv2.medianBlur(np.pad(x, ((0, 0), (4, 4)), mode='wrap').astype(np.float32), 5)[:, 4:-4] for x in r])
    def agree(r, reach): o = np.zeros_like(r); C.agree(op(r), SL, w, h, f(E0), f(E1), fp(pos), fp(right), op(o), reach); return o
    r = agree(med(agree(med(raw), 3)), 2); y, x = np.mgrid[0:h, 0:w]; EL = np.degrees(E1 + (E0 - E1) * (y + .5) / h); AZ = (.5 - (x + .5) / w) * 2 * np.pi
    for q in range(SL): m = (EL < 1.5) & (np.cos(AZ) * right[q, 0] + np.sin(AZ) * right[q, 1] > .05); r[q][m] = np.maximum(r[q][m], 1 / 5.6)          # (the rail)
    # onto the square: p = d.xy / (|x| + |y| + z + 0.1)
    v, u = (np.mgrid[0:N, 0:N] + .5) / N * 2 - 1; px, py = (u + v) / 2, (u - v) / 2; zz = 1 - np.abs(px) - np.abs(py); A, B = px ** 2 + py ** 2 + zz ** 2, -.2 * zz; s = (-B + np.sqrt(B * B + 4 * A * .99)) / (2 * A); el = np.arcsin(np.clip(zz * s - .1, -1, 1))
    gu = ((.5 - np.arctan2(py, px) / 2 / np.pi) * w - .5).astype(np.float32); gv = np.clip((E1 - el) / (E1 - E0) * h - .5, -3, h + 2).astype(np.float32); box = np.zeros((SL, N, N), np.uint8)
    for q in range(SL):
        c = cv2.copyMakeBorder(r[q], 4, 4, 8, 8, cv2.BORDER_REPLICATE); c[:, :8] = c[:, -16:-8]; c[:, -8:] = c[:, 8:16]; box[q] = np.round(np.clip(cv2.remap(cv2.GaussianBlur(c, (0, 0), 1.6), gu + 8, gv + 4, cv2.INTER_LINEAR) * (el < E1), 0, TOP) / TOP * 255)
    # the light of all sides, as the phone would have it from the softest step (leaves a little darker: lf_dark)
    ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); y, x = np.mgrid[0:12, 0:24]; th = (y + .5) / 12 * np.pi; az = (.5 - (x + .5) / 24) * 2 * np.pi; X, Y, Z = np.cos(az) * np.sin(th), np.sin(az) * np.sin(th), np.cos(th)
    def leaves(c, D=.3): r, g, b = np.moveaxis(c, -1, 0); q = np.maximum(g, .02); l = ss(.04, .22, (g - b) / q) * ss(-.06, .06, (g - r) / q); o = c * (1 - l * D * (.45 + .55 * ss(.10, .55, g)))[..., None]; y = (o @ np.array([.25, .6, .15]))[..., None]; return o + (y - o) * (l * D * .5)[..., None]
    M = np.stack([X * 0 + 1, Y, Z, X, X * Y, Y * Z, 3 * Z * Z - 1, X * Z, X * X - Y * Y], 2).reshape(-1, 9); g = np.sqrt(np.sin(th)).reshape(-1, 1); sh = []
    for e in E:
        l = envs.light(cv2.imread(folder + '/' + e['name'] + '.jpg')[:, :, ::-1].astype(np.float32) / 255).astype(np.float32); q = np.ascontiguousarray(cv2.resize(l, (l.shape[1] // 16, l.shape[0] // 16), interpolation=cv2.INTER_AREA)); o = np.zeros((12, 24, 3), np.float32)
        envs.C.soften(envs.fp(q), q.shape[1], q.shape[0], envs.fp(o), 24, 12, f(1), f(1.5707)); b = envs.light(leaves(np.clip(envs.shown(o), 0, 1))).reshape(-1, 3); sh.append(np.linalg.lstsq(M * g, b * g, rcond=None)[0])
    open(out, 'wb').write(b'NEA1' + struct.pack('<4I', n, N, STEPS, SL) + box.tobytes() + np.array(sh, np.float32).tobytes()); print(out, SL, 'slices')
if __name__ == '__main__': main(*sys.argv[1:4])
