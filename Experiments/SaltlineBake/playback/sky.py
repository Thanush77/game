"""SALTLINE playback: the one sky of all the pictures (26 December 2026), for Playback.swift, sh_sky.
  python3 sky.py RINGFOLDER OUT/sky.bin   (RINGFOLDER, as ring.py join leaves it: index.json, NAME.q, NAME.astc; ASTC_BIN: the astcenc to use; some 500 pictures: 5 minutes on two cores, 1.5 GB)

The pictures come packed in blocks, and a leaf before the sky bleeds into the sky's part of its block; from elsewhere those are scraps in the open sky. The sky itself is infinitely far and the same in all of them: laid over
one another by direction they agree within half a step of 255. First the middle (median) colour of all, coarse, then the mean of those that are within 9 steps of it, 8192 columns for the full circle. Taken is only what a picture calls
infinitely far (1/depth 0, no slope), four of its pixels away from anything else; known is what five pictures saw. Out: "SKY1", w, h (int32), from, wide (turns from the x axis, counter-clockwise), top, high (radians up; float32), 0, then
ASTC 4 x 4 blocks with alpha: 1 where the sky is known, 0.6 for two degrees below that, falling to 0 over another one."""
import sys, os, json, math, subprocess, tempfile, time, numpy as np, cv2
QT = np.dtype([('x', '<u2'), ('y', '<u2'), ('s', '<u2'), ('flag', '<u2'), ('w0', '<f4'), ('wx', '<f4'), ('wy', '<f4')]); ASTC = os.environ.get('ASTC_BIN', 'astcenc-avx2')
W, EL0, EL1, BIN = 2048, -3., 27., 64; H = int(round((EL1 - EL0) / 360 * W)); W2, E1, E0, H2 = 8192, 20., -2., 498; K3 = np.ones((3, 3), np.uint8); TMP = tempfile.mkdtemp()


def picture(f):
    t = TMP + '/p.bmp'; subprocess.run([ASTC, '-dl', f, t, '-silent'], check=True, capture_output=True); return cv2.imread(t, -1)


def skymask(v, q, a):
    """What the picture says is infinitely far, four pixels from anything that is not."""
    w, h = v['size']; fq = q[:v['front']]; fq = fq[fq['s'] > 0]; sk = (fq['w0'] < 1e-7) & (fq['wx'] == 0) & (fq['wy'] == 0); k = fq['flag'] & 7; near = np.zeros((h, w), np.uint8); far = near.copy()          # 1: sky, 2: something
    for t, s_, k_ in zip(fq, sk, k): x, y, s = int(t['x']), int(t['y']), int(t['s']); (near if k_ == 1 else far)[y:y + s, x:x + s] = 1 if s_ else 2
    thing = ((a > 4) & (near == 2)) | (((a <= 18) | (near == 0)) & (far != 1)); return cv2.dilate(thing.astype(np.uint8), np.ones((9, 9), np.uint8)) == 0


def ways(v):
    w, h = v['size']; tx, ty = v['tan']; x = (np.arange(w) + .5) / w * 2 - 1; y = 1 - (np.arange(h) + .5) / h * 2; R, U, F = [np.array(v[k], np.float32) for k in ('right', 'up', 'forward')]
    d = F + R * (x[None, :, None] * tx).astype(np.float32) + U * (y[:, None, None] * ty).astype(np.float32); return d / np.linalg.norm(d, axis=-1, keepdims=True)


def gather(views, load, say=print):
    """views: the pictures' names; load(name) -> (view, pieces, picture b g r a). -> H2 x W2 x 5: b g r, how many agree, how many do not"""
    t0 = time.time(); hist = np.zeros((H * W, 3, BIN), np.uint16); keep = []
    for n in views:
        v, q, p = load(n); m = skymask(v, q, p[..., 3])
        if m.mean() < .02: continue
        keep.append(n); m[:, ::2] = 0; d = ways(v)[m]; el = np.degrees(np.arcsin(d[:, 2])); x = ((np.arctan2(d[:, 1], d[:, 0]) / (2 * np.pi)) % 1 * W).astype(int) % W; y = ((EL1 - el) / 360 * W).astype(int); k = (y >= 0) & (y < H); at = y[k] * W + x[k]; c = p[..., :3][m][k]
        cnt = np.bincount(at, minlength=H * W); u = np.nonzero(cnt >= 4)[0]
        for j in range(3): g = np.bincount(at, weights=c[:, j], minlength=H * W)[u] / cnt[u]; hist[u, j, np.minimum(g * BIN / 256, BIN - 1).astype(int)] += 1
    n0 = hist[:, 0].sum(1); med = (((np.cumsum(hist, -1) >= (n0[:, None, None] + 1) // 2).argmax(-1) + .5) * 256 / BIN).reshape(H, W, 3).astype(np.float32); say('pass 1: %d of %d pictures, %.0f s' % (len(keep), len(views), time.time() - t0), flush=True)
    k = (n0 > 0).reshape(H, W).astype(np.float32); G = cv2.GaussianBlur(k, (0, 0), 3); F = cv2.GaussianBlur(med * k[..., None], (0, 0), 3); m = (k == 0) & (G > .01); med[m] = (F / np.maximum(G, 1e-6)[..., None])[m]
    yy = E1 - (np.arange(H2) + .5) / H2 * (E1 - E0); az = ((np.arange(W2) + .5) / W2 * 2 * np.pi).astype(np.float32); el = np.radians(yy).astype(np.float32); my = ((EL1 - yy) / 360 * W - .5).astype(np.float32); mx = ((np.arange(W2) + .5) / W2 * W - .5).astype(np.float32)
    up = lambda a, i: cv2.remap(np.concatenate([a, a[:, :2]], 1), np.repeat(mx[None], H2, 0), np.repeat(my[:, None], W2, 1), i, borderMode=cv2.BORDER_REPLICATE)
    lo = up(cv2.erode(med, K3), 1) - 9; hi = up(cv2.dilate(med, K3), 1) + 9; there = up((G > .01).astype(np.float32), 0) > 0
    D = np.stack([np.cos(el)[:, None] * np.cos(az), np.cos(el)[:, None] * np.sin(az), np.repeat(np.sin(el)[:, None], W2, 1)], -1).astype(np.float32); S = np.zeros((H2, W2, 3), np.float32); C = np.zeros((H2, W2), np.float32); O = C.copy()
    for n in keep:
        v, q, p = load(n); m = cv2.erode(skymask(v, q, p[..., 3]).astype(np.uint8), K3).astype(np.float32); hv = math.atan2(v['forward'][1], v['forward'][0]); w_ = math.atan(v['tan'][0]) + .15; a0 = int((hv - w_) / (2 * np.pi) * W2); cols = np.arange(a0, a0 + int(2 * w_ / (2 * np.pi) * W2)) % W2
        d = D[:, cols]; z = d @ np.array(v['forward'], np.float32); z = np.where(z < .05, np.nan, z); u = np.nan_to_num((d @ np.array(v['right'], np.float32) / z / v['tan'][0] + 1) * .5 * v['size'][0] - .5, nan=-99).astype(np.float32); w = np.nan_to_num((1 - d @ np.array(v['up'], np.float32) / z / v['tan'][1]) * .5 * v['size'][1] - .5, nan=-99).astype(np.float32)
        c = cv2.remap(p[..., :3], u, w, cv2.INTER_CUBIC, borderValue=0).astype(np.float32); k = cv2.remap(m, u, w, cv2.INTER_LINEAR, borderValue=0) > .99; ok = k & ((c > lo[:, cols]) & (c < hi[:, cols])).all(-1) & there[:, cols]; S[:, cols] += c * ok[..., None]; C[:, cols] += ok; O[:, cols] += k & ~ok
    say('pass 2: %.0f s; seen by two %.3f, disagree %.4f' % (time.time() - t0, (C >= 2).mean(), O.sum() / max(C.sum(), 1)), flush=True); return np.dstack([S / np.maximum(C, 1)[..., None], C, O]).astype(np.float32)


def finish(b):
    """-> b g r a (uint8), the full circle: alpha 255 where the sky is known"""
    C, O = b[..., 3], b[..., 4]; r = O / np.maximum(C + O, 1); P = 128; wide = lambda a: np.concatenate([a[:, -P:], a, a[:, :P]], 1); good = cv2.morphologyEx(((C >= 5) & (r < .25)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(good); g = np.isin(lab, 1 + np.nonzero(st[1:, 4] > 8000)[0]); n, lab, st, _ = cv2.connectedComponentsWithStats(1 - g.astype(np.uint8)); g |= np.isin(lab, 1 + np.nonzero(st[1:, 4] < 1500)[0]) & ~g          # crumbs are no knowledge; little holes are filled from round about
    # ... and three degrees further, from what little was seen there and from round about: over the hills and the far trees nearly every square is half sky, and the sky there is even haze. Judged on what single pictures do see of it for certain: off by
    # 2.0 to 2.7 of 255 up to 70 columns away (1.7 where it is known), where the sky's part of the leaves' squares is off by 7
    use = (C >= 2) & (r < .4); im = wide(b[..., :3] * use[..., None]); k = wide(use.astype(np.float32)); out = im.copy(); done = k > 0
    for s in (1.2, 3, 8, 20, 40): G = cv2.GaussianBlur(k, (0, 0), s); F = cv2.GaussianBlur(im, (0, 0), s); m = ~done & (G > .02); out[m] = (F / np.maximum(G, 1e-6)[..., None])[m]; done |= m
    a = np.clip((70 - cv2.distanceTransform(1 - wide(g.astype(np.uint8)), cv2.DIST_L2, 5)) / 25, 0, 1) * done
    # (only below what is known, in the same column: above it the clouds' tops were drawn out into columns; and never on the horizon itself, where the far sea is)
    kn = wide(g.astype(np.uint8)); top = np.where(kn.any(0), kn.argmax(0), H2); row = np.arange(H2)[:, None]; soft = np.clip((cv2.distanceTransform(kn, cv2.DIST_L2, 5) - 1) / 12, 0, 1); a = np.where(row - top[None] > 24, a, soft * done); a = np.minimum(cv2.GaussianBlur(a.astype(np.float32), (0, 0), 3), a)
    a = a * np.clip(cv2.distanceTransform(np.repeat(kn.any(0)[None].astype(np.uint8), 3, 0), cv2.DIST_L2, 5)[1][None] / 40, 0, 1)
    a = .6 * a + .4 * np.minimum(soft * done, a)          # (0.6: only a piece that sees the sky for certain may take it; more: also what a picture guesses behind a leaf, for there a hill may stand)
    a = a * np.clip((E1 - (row + .5) / H2 * (E1 - E0) - .1) / .4, 0, 1); return np.dstack([out.clip(0, 255), a * 255])[:, P:-P].round().astype(np.uint8)


def write(o, file):
    a = o[..., 3] > 0; x = np.nonzero(a.any(0))[0]; y = np.nonzero(a.any(1))[0]; gap = np.diff(np.concatenate([x, [x[0] + W2]])); i = int(gap.argmax()); x0 = int(x[(i + 1) % len(x)]) - 4; w = (W2 - int(gap[i]) + 8 + 4) // 4 * 4; y0 = max(0, int(y[0]) - 4); h = min((int(y[-1]) + 5 - y0 + 3) // 4 * 4, (H2 - y0) // 4 * 4)          # (the widest gap is left out; nought all round: the phone reads the rim beyond it)
    p = o[y0:y0 + h][:, np.arange(x0, x0 + w) % W2].copy(); p[:, :1, 3] = 0; p[:, -1:, 3] = 0; p[:1, :, 3] = 0; p[-1:, :, 3] = 0; cv2.imwrite(TMP + '/s.png', p); subprocess.run([ASTC, '-cl', TMP + '/s.png', TMP + '/s.astc', '4x4', '-thorough', '-silent'], check=True, capture_output=True); d = open(TMP + '/s.astc', 'rb').read()[16:]; assert len(d) == w * h
    span = E1 - E0; head = b'SKY1' + np.array([w, h], '<i4').tobytes() + np.array([(x0 / W2) % 1, w / W2, math.radians(E1 - y0 / H2 * span), math.radians(h / H2 * span)], '<f4').tobytes(); open(file, 'wb').write(head + bytes(32 - len(head)) + d)
    subprocess.run([ASTC, '-dl', TMP + '/s.astc', TMP + '/t.png', '-silent'], check=True, capture_output=True); e = np.abs(cv2.imread(TMP + '/t.png', -1).astype(int) - p)[p[..., 3] > 250]; print(file, w, 'x', h, len(d) + 32, 'bytes; packed off by %.2f in the middle, %d at most' % (e[:, :3].mean(), e[:, :3].max()))


if __name__ == '__main__':
    R = sys.argv[1]; J = json.load(open(R + '/index.json')); V = {v['name']: dict(v, size=v.get('size') or J.get('size'), tan=v.get('tan') or [J.get('tanH'), J.get('tanV')]) for v in J['views']}
    names = sorted(n for n, v in V.items() if v['forward'][2] > -.6 and os.path.exists('%s/%s.q' % (R, n))); names = names[::max(1, len(names) // 700)]          # (seven hundred say all there is)
    write(finish(gather(names, lambda n: (V[n], np.fromfile('%s/%s.q' % (R, n), QT), picture('%s/%s.astc' % (R, n))))), sys.argv[2])
