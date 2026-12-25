"""SALTLINE: the map of the sea from above for the live sea (Sea.swift): sea.bin (ASTC 6x6, six levels; then how far every place is from the shore), sea.json.
  ASTC_BIN=... python3 sea.py OUT FOLDER [FOLDER ...]     FOLDER: index.json with .astc and .q (the ring's packs, the views down the road)
1 all pictures' own water is laid on the sea's level (seamap.c), twice: by the finest picture, and by the mean of all; 2 boats and gaps are filled, the shore and the distance from it; the light of large
parts comes from the mean of all, the waves and foam from the finest (25 December: at the water tower the map was made of a few pictures' squares, and they stood on the live sea); 3 packed for the phone."""
import sys, os, json, ctypes, subprocess, tempfile, time, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import ring_c as RC, tags as T
f = ctypes.c_float; X0, Y0, DX, M, N, LEVELS = -254.0, 3440.0, 0.15, 2560, 7488, 6
class View(ctypes.Structure): _fields_ = [('pos', f * 3), ('r', f * 3), ('u', f * 3), ('f', f * 3), ('tx', f), ('ty', f), ('W', ctypes.c_int), ('H', ctypes.c_int), ('pic', ctypes.c_void_p), ('h', ctypes.c_void_p)]
def gather(folders, every=1):
    so = os.path.join(tempfile.gettempdir(), 'seamap-%d.so' % os.getpid()); subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', HERE + '/seamap.c', '-o', so, '-lm'], check=True); L = ctypes.CDLL(so); os.remove(so); todo = {}
    for d in folders:
        J = json.load(open(d + '/index.json'))
        for v in J['views']:
            if v['forward'][2] > -.6 and v['forward'][0] < (.35 if 'size' in v else 2) and os.path.exists(d + '/' + v['name'] + '.astc'): todo[v['name']] = (d, v, *v.get('size', J.get('size')), *v.get('tan', (J.get('tanH'), J.get('tanV'))))
    acc, soft = np.zeros((N, M, 4), np.float32), np.zeros((N, M, 4), np.float32); t0 = time.time(); todo = list(todo.values())[::every]; print(len(todo), 'pictures', flush=True)
    for n, (d, v, W, H, tx, ty) in enumerate(todo):
        q = np.fromfile(d + '/' + v['name'] + '.q', T.QT); _, m = T.one((d + '/' + v['name'] + '.q', v, W, H, tx, ty)); q = q[:v['front']]; m = m[:v['front']]; h = np.zeros((H, W), np.float32); k = q['flag'] & 7
        for a in q[(m == 2) & (k != 1)]: h[a['y']:a['y'] + a['s'], a['x']:a['x'] + a['s']] = 1          # (the sea's pieces, then whatever stands before them)
        for a in q[(m != 2) & ((k == 0) | (k == 1))]: h[a['y']:a['y'] + a['s'], a['x']:a['x'] + a['s']] = 0
        if h.max() == 0: continue
        p = RC.picture(d + '/' + v['name'] + '.astc'); w = View(); w.pos[:] = v['pos']; w.r[:] = v['right']; w.u[:] = v['up']; w.f[:] = v['forward']; w.tx, w.ty = tx, ty; w.W, w.H = W, H; w.pic = p.ctypes.data; w.h = h.ctypes.data
        L.sea(ctypes.byref(w), f(X0), f(Y0), f(DX), M, N, f(.1), f(300), RC.ptr(acc), RC.ptr(soft))
        if n % 100 == 0: print(n, round(time.time() - t0), 's', flush=True)
    return acc, soft
def level(c, have, soft):
    """the finest pictures' waves on the light of all: divided by their own mean round about (3 m), times the others'"""
    g = lambda a, s: cv2.GaussianBlur(a, (0, 0), s, borderType=cv2.BORDER_REPLICATE); k = have.astype(np.float32); s = np.maximum(soft[..., 3:], 1e-12); b = soft[..., :3] / s; out = c.copy(); n = g(k, 20)[..., None]
    lo, hi = g(c * k[..., None], 20) / np.maximum(n, 1e-3), g(b * k[..., None], 20) / np.maximum(n, 1e-3); r = ((hi + 4) / (lo + 4)).clip(.6, 1.6); return np.where(have[..., None], out * r, out)
def finish(acc, soft):
    w = acc[..., 3].copy(); c = acc[..., :3] / np.maximum(w, 1e-12)[..., None]; have = w > 0; c = level(c, have, soft); q = lambda x: cv2.resize(x, (M // 4, N // 4), interpolation=cv2.INTER_AREA)
    C = q(c * have[..., None]); H = q(have.astype(np.float32)); C = C / np.maximum(H, 1e-3)[..., None]; H = H > .5; b, r = C[..., 0], C[..., 2]
    wet = H & ((b - r > 9) | (C.min(-1) > 175)); wet = cv2.morphologyEx(wet.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5))); wet = cv2.morphologyEx(np.pad(wet, 40), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))[40:-40, 40:-40]
    n, l, st, _ = cv2.connectedComponentsWithStats(wet); wet = (l == 1 + np.argmax(st[1:, 4])).astype(np.uint8)
    # everything seaward of the last wet cell of a row is sea; the shore smoothed
    sh = np.array([np.max(np.nonzero(x)[0]) if x.any() else -1 for x in wet]).astype(np.float32); sh = cv2.medianBlur(sh[:, None], 5)[:, 0]; s2 = np.convolve(np.pad(sh, 12, 'edge'), np.hanning(25) / np.hanning(25).sum(), 'same')[12:-12]
    mask = (np.arange(M // 4)[None] < s2[:, None]).astype(np.uint8); D = cv2.distanceTransform(mask, cv2.DIST_L2, 5) * .6; print('shore x', (X0 + s2 * .6)[::200].round(1))
    # only water in it; boats, buoys and gaps filled from round about; in the deep part whatever differs from a wide median
    dry = ((b - r < 14) & (C.min(-1) < 170)) | (C.max(-1) < 70) | ~H; dry = cv2.dilate(dry.astype(np.uint8), np.ones((3, 3))); med = cv2.blur(cv2.medianBlur(C.clip(0, 255).astype(np.uint8), 5), (61, 61)); dev = np.abs(C - med).max(-1) > 26
    dry = cv2.dilate(dry | (dev & (D > 70)).astype(np.uint8), np.ones((3, 3))); ok = (1 - dry).astype(np.float32); F = C * ok[..., None]; fill = np.zeros_like(C); fw = np.zeros_like(ok)
    for s in (2, 5, 12, 30, 80): B = cv2.GaussianBlur(F, (0, 0), s); V = cv2.GaussianBlur(ok, (0, 0), s); t = (V > .02) & (fw == 0); fill[t] = (B / np.maximum(V, 1e-6)[..., None])[t]; fw[t] = 1
    big = cv2.resize(fill, (M, N), interpolation=cv2.INTER_LINEAR); d2 = cv2.GaussianBlur(cv2.resize(cv2.dilate(dry, np.ones((3, 3))).astype(np.float32), (M, N)), (0, 0), 4)[..., None]; d2 = np.maximum(d2, (~have)[..., None].astype(np.float32)); full = c * (1 - d2) + big * d2; full = np.where(np.isfinite(full), full, big)
    return full.clip(0, 255).astype(np.uint8), (D / 80 * 255).clip(0, 255).astype(np.uint8)
def pack(im, sh, out):
    d = b''; t = os.path.join(tempfile.gettempdir(), 'sea-%d' % os.getpid()); h, w = im.shape[:2]; x = im
    for l in range(LEVELS): cv2.imwrite(t + '.png', x); subprocess.run([os.environ.get('ASTC_BIN', 'astcenc-avx2'), '-cl', t + '.png', t + '.astc', '6x6', '-medium', '-silent'], check=True); d += open(t + '.astc', 'rb').read()[16:]; x = cv2.resize(x, (x.shape[1] // 2, x.shape[0] // 2), interpolation=cv2.INTER_AREA)
    os.remove(t + '.png'); os.remove(t + '.astc'); open(out + '/sea.bin', 'wb').write(d + sh.tobytes()); json.dump(dict(w=w, h=h, levels=LEVELS, x0=X0, y0=Y0, dx=DX, sw=sh.shape[1], sh=sh.shape[0]), open(out + '/sea.json', 'w')); print(len(d) + sh.size, 'bytes')
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); a = gather(sys.argv[2:]); im, sh = finish(*a); pack(im, sh, out)
    if os.environ.get('SEA_PNG'): cv2.imwrite(os.environ['SEA_PNG'] + '-map.png', im); cv2.imwrite(os.environ['SEA_PNG'] + '-shore.png', sh)
