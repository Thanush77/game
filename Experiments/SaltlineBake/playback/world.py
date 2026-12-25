"""SALTLINE: what stands beside the road, once, as one unrolled picture of the whole kilometre (Real.swift, rz_world): what the car mirrors comes from it, so a trunk's mirror picture is the same trunk from the moment it is near
until it is gone. (Before: two panoramas mixed, another pair every six metres: every leaf had two pictures that faded into one another, and near.py's distances changed from slice to slice.)
  python3 world.py ENVS.json PANORAMAS CAR-NEAR.bin OUT/car-world.bin ASTCENC          (3 minutes on two cores)
1. far: the sky, the sea, the hills without anything near: the middle value of many panoramas in the same direction, a picture every 99.6 m.
2. strips, 24 points a metre, 16 m high: the left side, the road from above, the right side (at which distance they stand in the mirror: rz_world). Each panorama gives the 10 m beside it, seen straight from the side (how far off
   things are: car-near.bin); from one to the next it changes along the line where both show most nearly the same (seam), so nothing is cut through that need not be. What differs from 1. is there, the rest is seen through (colours times how much is there).
3. the strips once more, eight points along the road made one: streaks, for when it drives fast.
"RZW1", points a metre, height, width, steps, slices a strip, metres a slice, far across, down, steps, count, metres apart * 10, metres; ASTC 6 x 6: for each step all slices (left, road, right), then the far ones for each step, then the streaks (width / 8) for each step."""
import sys, os, json, struct, ctypes, subprocess, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = os.environ.get('TMPDIR', '/tmp'); so = TMP + '/world-%d.so' % os.getuid(); f = ctypes.c_float; P = lambda a: a.ctypes.data_as(ctypes.c_void_p); fp = lambda a: np.ascontiguousarray(a, np.float32)
PPM, H, W, LEV, USE, APART, LEFT, RIGHT = 24, 384, 4096, 6, 160, 99.6, 10.0, 5.5
def far(E, load):
    n = len(E); F = []
    for c in np.arange(0, (n - 1) * 6 + 1, APART):
        ks = [k for k in range(n) if abs(k * 6 - c) <= 66][::2]; I = np.stack([load(k) for k in ks]); m = np.zeros(I.shape[1:], np.uint8)
        for y in range(0, 768, 64): m[y:y + 64] = np.median(I[:, y:y + 64], 0)
        F.append(m)
    F = np.stack(F); h = 400; A = np.stack([load(k)[:h] for k in range(0, n, 3)]); K = len(A); sky = np.zeros((h, 1536, 3), np.float32); part = np.zeros((h, 1536), np.float32)          # the sky is the same everywhere: from all of them, where one sees it
    for y in range(0, h, 40):
        a = A[:, y:y + 40].astype(np.float32); b, g, r = a[..., 0], a[..., 1], a[..., 2]; L = .1 * b + .6 * g + .3 * r; ok = ((b > g) & (L > 62)) | ((L > 140) & (b > g * .93)); w = ok.sum(0); part[y:y + 40] = w / K
        for c in range(3): q = np.where(ok, a[..., c], 1e6); q.sort(0); sky[y:y + 40, :, c] = np.take_along_axis(q, np.clip(w // 2, 0, K - 1)[None], 0)[0]
    el = 90 - (np.arange(h)[:, None] + .5) * 180 / 768; m = (part > .05) & (sky[..., 0] < 999) & (el > 1.2); m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    mf = cv2.GaussianBlur(cv2.erode(m, np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 1.5)[..., None] * np.clip((el - 1.2) / 3, 0, 1)[..., None]; G = F.astype(np.float32); G[:, :h] = G[:, :h] * (1 - mf) + np.where(m[..., None] > 0, sky, 0) * mf + 0
    return np.clip(G + .5, 0, 255).astype(np.uint8)
def strips(E, load, F, near):
    C = ctypes.CDLL(so); n = len(E); half = 5 * PPM; w = 2 * half; ov = w - 6 * PPM; total = (n - 1) * 6 * PPM; out = np.zeros((3, H, total, 4), np.float32); prev = None
    for k in range(n):
        I = np.ascontiguousarray(load(k)); y = E[k]['yaw']; fw, rt = fp([np.cos(y), np.sin(y)]), fp([np.sin(y), -np.cos(y)]); q = min(k * 6 / APART, len(F) - 1.0001); i = int(q); A, B = np.ascontiguousarray(F[i]), np.ascontiguousarray(F[i + 1]); m = near[3 * k].copy(); T = np.zeros((3, H, w, 4), np.float32)
        C.tile(P(I), P(A), P(B), f(q - i), P(m), P(fw), P(rt), f(-1), f(-5), f(15), f(PPM), w, H, f(LEFT), f(7.2), f(30), P(T[0])); C.ground(P(I), P(fw), P(rt), f(-5), f(5.5), f(PPM), w, H, P(T[1])); C.tile(P(I), P(A), P(B), f(q - i), P(m), P(fw), P(rt), f(1), f(-5), f(15), f(PPM), w, H, f(RIGHT), f(3.6), f(16), P(T[2]))
        x0 = k * 6 * PPM - half
        if prev is None: out[:, :, 0:half] = T[:, :, half:]
        else:
            for e in range(3):
                a, b = np.ascontiguousarray(prev[e][:, -ov:]), np.ascontiguousarray(T[e][:, :ov]); M = np.zeros((H, ov), np.float32)
                if e == 1: M[:] = np.clip((np.arange(ov) + .5) / ov * 2 - .5, 0, 1)
                else: C.seam(P(a), P(b), ov, H, P(M))
                g = a * (1 - M[..., None]) + b * M[..., None]; e1 = min(total, x0 + ov); out[e][:, x0:e1] = g[:, :e1 - x0]; e2 = min(total, x0 + w)
                if e2 > x0 + ov: out[e][:, x0 + ov:e2] = T[e][:, ov:e2 - x0]
        prev = T
    # the road's sheen differs with the side it was seen from, the same in every panorama: a patch every six metres. Out with it: what all six metres have in common
    g = out[1][..., :3]; L = cv2.blur(g.mean(2), (13, 25)); c = 6 * PPM; q = L[:, :total // c * c].reshape(H, -1, c); q = np.median(q / np.maximum(q.mean(2, keepdims=True), 1), 1); q = np.tile(cv2.GaussianBlur(np.tile(q, (1, 3)), (0, 0), 4)[:, c:2 * c], (1, total // c + 1))[:, :total]; q /= q.mean(1, keepdims=True); out[1][..., :3] = g / np.clip(q, .5, 2)[..., None]
    return np.clip(out + .5, 0, 255).astype(np.uint8)
def astc(im, exe):          # (heights are multiples of six on every step, so slices stacked below one another stay whole)
    a, b = TMP + '/w-%d.png' % os.getpid(), TMP + '/w-%d.astc' % os.getpid(); cv2.imwrite(a, im, [16, 1]); subprocess.run([exe, '-cl', a, b, '6x6', '-fast', '-silent'], check=True); d = open(b, 'rb').read()[16:]; os.remove(a); os.remove(b); return d
def main(js, folder, near, out, exe):
    subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', '-w', HERE + '/world.c', '-o', so, '-lm'], check=True)
    E = sorted(json.load(open(js)), key=lambda e: e['s']); n = len(E); load = lambda k: cv2.imread(folder + '/' + E[k]['name'] + '.jpg'); b = open(near, 'rb').read(); _, N, st, sl = struct.unpack('<4I', b[4:20]); near = np.frombuffer(b, np.uint8, sl * N * N, 20).reshape(sl, N, N)
    F = far(E, load); S = strips(E, load, F, near); total = S.shape[2]; ns = -(-total // (USE * PPM)); mar = (W - USE * PPM) // 2; L = []
    for e in range(3):
        for i in range(ns): x = np.clip(np.arange(W) - mar + i * USE * PPM, 0, total - 1); L.append(S[e][:, x])
    o = b'RZW1' + struct.pack('<12I', PPM, H, W, LEV, ns, USE, 1536, 768, LEV, len(F), int(APART * 10), (n - 1) * 6); L = [np.stack(L)]; G = [F]; Q = [L[0].reshape(3 * ns, H, W // 8, 8, 4).mean(3).round().astype(np.uint8)]; half = lambda a: ((a[:, 0::2, 0::2].astype(np.uint16) + a[:, 1::2, 0::2] + a[:, 0::2, 1::2] + a[:, 1::2, 1::2] + 2) >> 2).astype(np.uint8)
    for k in range(LEV - 1): L.append(half(L[-1])); G.append(half(G[-1])); Q.append(half(Q[-1]))
    if '--raw' in sys.argv: np.savez(out + '.npz', **{'s%d' % k: a for k, a in enumerate(L)}, **{'f%d' % k: a for k, a in enumerate(G)}, **{'q%d' % k: a for k, a in enumerate(Q)})
    for a in L: o += astc(a.reshape(-1, a.shape[2], 4), exe)
    for a in G: o += astc(a.reshape(-1, a.shape[2], 3), exe)
    for a in Q: o += astc(a.reshape(-1, a.shape[2], 4), exe)
    open(out, 'wb').write(o); print(out, len(o), 'bytes;', 3 * ns, 'slices,', len(F), 'far')
if __name__ == '__main__': main(*sys.argv[1:6])
