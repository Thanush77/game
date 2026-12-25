"""SALTLINE: the street's asphalt from near by (25 December 2026), for Asphalt.swift: asphalt.bin, two maps in road metres (across, along), all their levels, ASTC as astcenc writes it.   ASTC_BIN=... python3 asphalt.py OUT
fine:  2.048 x 2.048 m, 2 mm a pixel, 1024 x 1024, repeats: stones of 5 to 12 mm in bitumen. R: how light (128: as the picture is), lit by the scene's own sun; G, B: slope to the left and ahead; A: how far white paint is worn off
broad: 10.24 m across (from 3.39 m right of the pictures' line), 81.92 m along (repeats), 1 cm a pixel, 1024 x 8192: R: how light; G: how much of the fine map shows (bitumen is smooth); B: how worn the paint is here
Every level is the mean of the one below, so that far off, where a stone is thinner than a pixel, nothing is left of it but its mean, 128: no shimmer.
asphalt.bin: 'ASP1', number of maps, then for each: width, height, levels, block, bytes (32 bit each); then the blocks, map after map, level after level."""
import sys, os, struct, subprocess, tempfile, numpy as np, cv2
ASTC = os.environ.get('ASTC_BIN', 'astcenc-avx2'); W0 = -3.39
def blur(a, s, wrapx=True):          # periodic along; across too if wrapx
    p = int(s * 3) + 2; q = np.pad(a, ((p, p), (p, p)), mode='wrap'); 
    if not wrapx: q[:, :p] = q[:, p:p + 1]; q[:, -p:] = q[:, -p - 1:-p]
    return cv2.GaussianBlur(q.astype(np.float32), (0, 0), s)[p:-p, p:-p]
def noise(rng, h, w, sy, sx):          # smooth, spread 1, repeats
    k = np.exp(-2 * np.pi ** 2 * ((np.fft.fftfreq(h)[:, None] * sy) ** 2 + (np.fft.rfftfreq(w)[None] * sx) ** 2)); a = np.fft.irfft2(np.fft.rfft2(rng.normal(size=(h, w))) * k, s=(h, w)); return ((a - a.mean()) / a.std()).astype(np.float32)
def fine(seed=3):
    rng = np.random.default_rng(seed); N = 4096; mm = 0.5; H = np.zeros((N, N), np.float32); A = np.full((N, N), 0.62, np.float32); A += 0.05 * noise(rng, N, N, 3, 3)
    n = 62000; r = np.clip(rng.lognormal(np.log(3.9), 0.28, n), 2.3, 6.6); order = np.argsort(r); X, Y = rng.uniform(0, N, (2, n))
    for i in order:          # (large ones last: they stand out)
        R = r[i] / mm; m = int(R * 1.35) + 2; y0, x0 = int(Y[i]), int(X[i]); g = np.arange(-m, m + 1); gx = g - (X[i] - x0); gy = (g - (Y[i] - y0))[:, None]; a = rng.uniform(0, np.pi); u = gx * np.cos(a) + gy * np.sin(a); v = -gx * np.sin(a) + gy * np.cos(a); e = rng.uniform(1.0, 1.45)
        th = np.arctan2(v, u); lim = 1 + 0.10 * np.sin(3 * th + rng.uniform(0, 6)) + 0.07 * np.sin(5 * th + rng.uniform(0, 6)); d = np.sqrt((u / e) ** 2 + (v * e) ** 2) / (R * lim)
        t = rng.normal(0, 0.10, 2); top = 0.55 + 0.12 * rng.normal() + (gx * t[0] + gy * t[1]) / (2 * R); h = np.where(d < 1, top * np.clip((1 - d) * 3.2, 0, 1) ** 0.6, 0); ys, xs = (y0 + g) % N, (x0 + g) % N; J = np.ix_(ys, xs); on = h > H[J]
        kind = rng.random(); tone = 1.0 + 0.17 * rng.normal(); tone = rng.uniform(1.45, 1.95) if kind < 0.055 else (rng.uniform(0.62, 0.8) if kind > 0.86 else tone)
        cover = np.clip((h - 0.16) * 6, 0, 1); q = H[J]; q[on] = h[on]; H[J] = q; b = A[J]; b[on] = (b * (1 - cover) + tone * cover)[on]; A[J] = b
    H = blur(H, 1.0) * 2.0          # (millimetres: stones stand some 1 mm out of the bitumen)
    sx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * mm); sy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * mm)          # columns: to the left (l), rows: ahead (s)
    left, ahead, up = 0.375, 0.556, 0.742          # (toward the sun, seen along the road, which runs to +y within 20 degrees: x is right)
    lit = np.clip((-sx * left - sy * ahead + up) / np.sqrt(1 + sx * sx + sy * sy), 0, None) / up; sun = np.clip(1 - 1.1 * np.clip(blur(np.roll(np.roll(H, -3, 0), -2, 1), 1.5) - H, 0, None), 0.35, 1)          # (its own small shadows)
    ao = np.clip(1 + 0.45 * (H - blur(H, 7)), 0.6, 1.15); L = A * (0.80 * lit * sun + 0.20) * ao; L /= L.mean(); L *= 1 + 0.030 * noise(rng, N, N, 90, 90)
    small = lambda a: cv2.resize(a, (1024, 1024), interpolation=cv2.INTER_AREA); L, sx, sy, Hs = small(L), small(sx), small(sy), small(H)
    L = 1 + (L - 1) * 0.80; w = noise(rng, 1024, 1024, 2.2, 2.2) * 0.55 + noise(rng, 1024, 1024, 9, 9) * 0.65 + 0.5 * (Hs - Hs.mean()) / Hs.std(); wear = np.clip((w - 1.15) * 3.0, 0, 1)          # (paint goes first where a stone stands out)
    print('fine: spread %.3f, levels %s; slope %.3f; paint gone %.3f' % (L.std(), [round(float(cv2.resize(L, (1024 >> k, 1024 >> k), interpolation=cv2.INTER_AREA).std()), 3) for k in range(6)], sx.std(), wear.mean())); L /= L.mean()
    return np.stack([L * 0.5, 0.5 + sx * 0.8, 0.5 + sy * 0.8, wear], -1)
def line(img, pts, wide, soft=1.0):          # a line through points (pixels), its width in pixels, into a mask (repeats along)
    h = img.shape[0]; p = np.array(pts, np.float32)
    for o in (-h, 0, h):
        for k in range(len(p) - 1): cv2.line(img, tuple(int(v * 16) for v in (p[k] + (0, o))), tuple(int(v * 16) for v in (p[k + 1] + (0, o))), 1.0, max(1, int(round(wide[k] if np.ndim(wide) else wide))), cv2.LINE_AA, 4)
def walk(rng, x, y, dx, dy, n, step, stray, back=0.12):
    out = [(x, y)]; ang = np.arctan2(dy, dx); a = ang
    for _ in range(n): a += rng.normal(0, stray) - back * (a - ang); x += step * np.cos(a); y += step * np.sin(a); out.append((x, y))
    return out
def broad(seed=11):
    rng = np.random.default_rng(seed); h, w = 8192, 1024; l = W0 + (np.arange(w) + 0.5) * 0.01; Y = np.arange(h)[:, None]; col = lambda m: int((m - W0) * 100)
    L = 1 + 0.032 * noise(rng, h, w, 260, 40) + 0.026 * noise(rng, h, w, 45, 14) + 0.018 * noise(rng, h, w, 9, 7); G = np.ones((h, w), np.float32) + 0.13 * noise(rng, h, w, 60, 25)
    way = 0.07 * noise(rng, h, 1, 700, 1); T = np.zeros((h, w), np.float32)          # the wheels' tracks: polished and a little darker, wandering by a hand
    for mid in (-0.02, 3.60):
        for side in (-0.78, 0.78): T += np.exp(-((l[None] - mid - side - way) / 0.23) ** 2)
        L -= 0.034 * np.exp(-((l[None] - mid) / 0.20) ** 2) * (1 + 0.3 * noise(rng, h, w, 150, 12))
    L -= 0.062 * T * (1 + 0.25 * noise(rng, h, w, 120, 12)); G -= 0.22 * T; edge = np.clip((np.abs(l - 1.80) - 3.75) / 0.5, 0, 1)[None]; L += 0.035 * edge * (1 + 0.5 * noise(rng, h, w, 50, 20)); G += 0.12 * edge
    # repairs: cut out straight, filled with newer (darker) or older mix, their rim sealed with bitumen
    seal = np.zeros((h, w), np.float32); ragged = noise(rng, h, w, 5, 5)
    for y, a, long, wide, tone, rough in ((420, -1.62, 300, 1.75, 0.89, 0.70), (1500, 2.06, 760, 1.45, 0.915, 0.8), (2990, -0.35, 170, 1.75, 0.885, 0.70), (4180, 2.06, 260, 3.10, 1.085, 1.15), (5250, -1.70, 980, 0.95, 0.915, 0.8), (6680, 3.75, 420, 1.40, 0.89, 0.7), (7560, 0.05, 280, 1.55, 1.07, 1.2), (3560, -3.30, 90, 10.0, 0.90, 0.8)):
        x0, x1 = col(a), col(a + wide); M = np.zeros((h, w), np.float32); q = np.array([[x0, y], [x1, y + rng.integers(-5, 6)], [x1 + rng.integers(-4, 5), y + long], [x0 + rng.integers(-4, 5), y + long + rng.integers(-5, 6)]], np.int32); cv2.fillPoly(M, [q], 1.0, cv2.LINE_AA); M = np.clip((blur(M, 5, False) - 0.5) * 4 + 0.5 + 0.35 * ragged * (np.abs(blur(M, 5, False) - 0.5) < 0.45), 0, 1)          # (its corners rounded, its edge a little frayed)
        L = L * (1 - M) + (1 + (L - 1) * 0.7 + 0.022 * noise(rng, h, w, 30, 30)) * tone * M; G = G * (1 - M) + rough * M; r = np.zeros_like(M); cv2.polylines(r, [q], True, 1.0, 7, cv2.LINE_AA); r = np.clip(blur(r, 1.6, False) * 1.5 + 0.28 * ragged * (r > 0), 0, 1); seal = np.maximum(seal, r * np.clip(0.80 + 0.40 * noise(rng, h, w, 40, 40), 0.15, 1))
    # the seam where the two lanes were laid, now and then filled; cracks that were filled
    s = np.zeros((h, w), np.float32); xs = col(1.98) + 2.5 * noise(rng, h, 1, 60, 1)[:, 0]; line(s, [(xs[k % h], k) for k in range(0, h + 1, 32)], 2); seal = np.maximum(seal, 0.55 * s * np.clip(0.4 + 0.9 * noise(rng, h, 1, 220, 1), 0, 1))
    for x, y, dx, dy, n in ((-1.5, 1120, 1, 0.10, 26), (0.5, 2250, 0.1, 1, 34), (4.9, 2700, -1, 0.16, 24), (3.0, 3600, 0.05, 1, 30), (-1.7, 4830, 1, -0.05, 36), (1.1, 6210, -0.12, 1, 28), (5.2, 7150, -1, 0.07, 30), (-0.8, 7980, 0.08, 1, 22)):
        s = np.zeros((h, w), np.float32); p = walk(rng, col(x), y, dx, dy, n, 9, 0.30); line(s, p, np.clip(3.6 + rng.normal(0, 0.8, n), 2, 5)); seal = np.maximum(seal, s)
    seal = blur(seal, 0.7, False) * np.clip(1 + 0.12 * ragged, 0, 1); L = L * (1 - seal) + 0.66 * seal; G = G * (1 - seal) + 0.25 * seal
    # fine cracks, open: along the tracks, across, and here and there a net of them
    c = np.zeros((h, w), np.float32)
    for _ in range(34): x = rng.choice([-0.8, 0.78, 2.8, 4.4, 1.6, -1.6]) + rng.normal(0, 0.12); line(c, walk(rng, col(x), rng.uniform(0, h), rng.normal(0, 0.1), 1, int(rng.integers(20, 90)), 5, 0.55), 1)
    for _ in range(16): line(c, walk(rng, col(rng.uniform(-2.6, 5)), rng.uniform(0, h), rng.choice([-1, 1]), rng.normal(0, 0.15), int(rng.integers(16, 60)), 5, 0.55), 1)
    for _ in range(5):          # (a net: the borders of random cells)
        x, y, a, b = col(rng.choice([-0.8, 0.78, 2.8, 4.4])), int(rng.uniform(300, h - 700)), 38, int(rng.integers(90, 210)); p = rng.uniform((0, 0), (2 * a, 2 * b), (a * b // 110, 2)); yy, xx = np.mgrid[0:2 * b, 0:2 * a]; d = np.sort(np.sqrt((xx[..., None] - p[:, 0]) ** 2 + (yy[..., None] - p[:, 1]) ** 2), -1); net = np.clip(1.5 - (d[..., 1] - d[..., 0]), 0, 1) * np.clip((d[..., 0] - 2) / 3, 0, 1) * np.clip(1.6 - 1.6 * np.hypot((xx - a) / a, (yy - b) / b), 0, 1); c[y:y + 2 * b, x - a:x + a] = np.maximum(c[y:y + 2 * b, x - a:x + a], net)
    c *= np.clip(0.75 + 0.35 * noise(rng, h, w, 18, 18), 0.1, 1); L *= 1 - 0.34 * c * (1 - seal)
    L /= np.median(L); wear = np.clip(0.42 + 0.24 * noise(rng, h, w, 90, 40) + 0.16 * noise(rng, h, w, 14, 14) + 0.25 * (T > 0.5), 0, 1); print('broad: spread %.3f, mean %.3f, least %.2f; seams %.3f' % (L.std(), L.mean(), L.min(), seal.mean()))
    return np.stack([L * 0.5, np.clip(G, 0, 1.6) / 1.6, wear, np.ones_like(L)], -1)
def pack(a, block, levels):
    out = b''; t = tempfile.mkdtemp(); first = None
    for k in range(levels):
        b = np.clip(np.round(a * 255), 0, 255).astype(np.uint8); first = b if first is None else first; cv2.imwrite(t + '/a.png', b[..., [2, 1, 0, 3]]); subprocess.run([ASTC, '-cl', t + '/a.png', t + '/a.astc', block, '-medium', '-silent'], check=True); out += open(t + '/a.astc', 'rb').read()[16:]
        h, w = a.shape[:2]; a = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4 if min(h, w) > 1 else a
    for f in os.listdir(t): os.remove(t + '/' + f)
    os.rmdir(t); return out, first
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); head = b'ASP1' + struct.pack('<I', 2); body = b''
    for name, a, block, levels in (('fine', fine(), 5, 9), ('broad', broad(), 6, 8)):
        d, first = pack(a.astype(np.float32), '%dx%d' % (block, block), levels); head += struct.pack('<5I', a.shape[1], a.shape[0], levels, block, len(d)); body += d
        if len(sys.argv) > 2: cv2.imwrite(sys.argv[2] + '/asphalt-%s.png' % name, first[..., [2, 1, 0, 3]])
    open(out + '/asphalt.bin', 'wb').write(head + body); print('asphalt.bin', len(head + body))
