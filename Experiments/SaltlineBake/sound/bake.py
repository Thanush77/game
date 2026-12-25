"""SALTLINE: bakes the car's sounds out of the paper engine (engine.c) and the paper tyre (tyre.c) into one file for the phone, sound.bin (STREAM/playback-car).
No recording is used anywhere. Every seed is fixed: the same source on the same machine gives the same file.
  python3 bake.py WORK OUT/sound.bin            about 10 minutes on two cores; WORK keeps the raw runs (300 MB), so that a second bake takes seconds
How the engine is kept: at 28 revs from 850 to 8,500 a minute, each at three loads (shut, a third, full), a loop of a second or two, in two mixes (behind the car, inside it).
Every loop is a whole number of the engine's cycles and starts at the same place of the crank, so that the phone can lay neighbours over each other in step."""
import math, os, pathlib, struct, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.signal import resample_poly, butter, sosfilt, sosfiltfilt, firwin2, fftconvolve
SR = 48000; HERE = pathlib.Path(__file__).resolve().parent
REVS = [850 * (8500 / 850) ** (i / 27) for i in range(28)]; GAS = [0.0, 0.35, 1.0]
def cycles(rpm, j): s = (0.92 if j else 1.3) * (1 + 0.9 * max(0, 1 - rpm / 2600)); return max(12, int(s * rpm / 120)) | 1

def tool(name, work):
    out = work / name; src = HERE / (name + '.c')
    if not out.exists() or out.stat().st_mtime < src.stat().st_mtime: subprocess.run(['cc', '-O3', '-march=native', '-ffast-math', '-o', str(out), str(src), '-lm'], check=True)
    return str(out)
def raw(path): return resample_poly(np.fromfile(path, np.float32).reshape(-1, 3).astype(float), 1, 3, axis=0)
def runs(work):
    exe = tool('engine', work); todo = []
    for i, r in enumerate(REVS):
        for j, g in enumerate(GAS):
            f = work / ('l%02d%d.f32' % (i, j))
            if not f.exists() or f.stat().st_mtime < pathlib.Path(exe).stat().st_mtime: todo.append([exe, 'loop', '%.6f' % r, str(g), str(cycles(r, j) + 2), str(max(0.4, 480 / r)), str(100 * j + i + 1), str(f)])
    for k in range(10):
        f = work / ('p%d.f32' % k)
        if not f.exists() or f.stat().st_mtime < pathlib.Path(exe).stat().st_mtime: todo.append([exe, 'pop', str(100 + 14 * k), str((k * 0.37) % 1), str(k + 1), str(f)])
    def go(c): subprocess.run(['nice'] + c, check=True, stdout=subprocess.DEVNULL)
    with ThreadPoolExecutor(2) as ex: list(ex.map(go, todo))

# ---- how it is heard
def eq(points):          # a filter by its gains (Hz: dB), no delay
    f = [0] + [p[0] for p in points] + [SR / 2]; g = [points[0][1]] + [p[1] for p in points] + [points[-1][1]]; return firwin2(1023, f, 10 ** (np.array(g) / 20), fs=SR)
def through(x, h): return fftconvolve(x, h, 'same')
def late(x, sec):        # delayed by a part of a sample too
    n = sec * SR; k = int(n); a = n - k; y = np.zeros_like(x); y[k + 1:] = (1 - a) * x[1:len(x) - k] + a * x[:len(x) - k - 1]; return y
LOW = butter(2, 28, 'high', fs=SR, output='sos')
def behind(a, rpm):
    """5 m behind the car and 1.5 m up: the exhaust, straight and off the road (0.45 ms later: a dip near 1.1 kHz, as in any recording made beside a road), a little intake and block"""
    x = a[:, 0]; x = x + 0.45 * late(sosfilt(butter(1, 1500, fs=SR, output='sos'), x), 0.00045); low = max(0, min(1, (5200 - rpm) / 3500))
    x = through(x, eq([(60, 0), (300, 0), (700, 1), (1500, 1.5 + 5 * low), (3000, 1.5 + 8 * low), (6000, 1 + 9 * low), (12000, -1 + 8 * low), (18000, -12)])); return x + 4.5 * a[:, 1] + 5 * a[:, 2]
def inside(a, rpm):
    """in the driver's seat of a stripped car: the block and the gears through the frame, the intake behind the head, the exhaust dull through the panels, the shell's own notes"""
    x = through(a[:, 0], eq([(40, 2), (120, 3), (250, -1), (500, -7), (1000, -13), (2500, -22), (6000, -34), (18000, -60)])); y = through(a[:, 1], eq([(80, 0), (400, 4), (1200, 3), (3000, -1), (8000, -8), (18000, -20)])) * 9
    z = through(a[:, 2], eq([(100, 0), (900, 3), (2500, 2), (5000, -2), (10000, -8), (18000, -20)])) * 9; m = x + y + z; o = m.copy()
    for ms, g, hz in ((2.9, 0.42, 2600), (4.7, -0.30, 2000), (7.3, 0.24, 1500), (11.1, 0.16, 1100)): o += g * late(sosfilt(butter(1, hz, fs=SR, output='sos'), m), ms / 1000)
    return o
def loop(x, rpm, n, sr=SR):
    """n whole cycles out of x (which has one and a half more before them), closed upon itself over one cycle; a few samples more than it needs"""
    c = 120 / rpm * sr; L = n * c; s0 = 1.25 * c; t = np.arange(int(math.ceil(L)) + 5)
    def at(p): k = np.floor(p).astype(int); u = p - k; a, b, cc, d = x[k - 1], x[k], x[k + 1], x[k + 2]; return b + 0.5 * u * (cc - a + u * (2 * a - 5 * b + 4 * cc - d + u * (3 * (b - cc) + d - a)))
    here = at(np.minimum(s0 + t, len(x) - 4)); w = np.clip((t - (L - c)) / c, 0, 1); w = w * w * (3 - 2 * w); before = at(np.maximum(s0 + t - L, 1.0)); return here * (1 - w) + before * w, L
def turn(y, L, n, m=2048):
    """its mean cycle, m places of the crank"""
    p = np.arange(n * m) / m * (L / n); return np.interp(p, np.arange(len(y)), y).reshape(n, m).mean(0)
def fit(a, b, ref_hz):
    """by how much of a cycle b must be read later so that it lies over a: the best of all shifts within a sixth of a cycle either way"""
    m = len(a); A, B = np.fft.rfft(a), np.fft.rfft(b); k = np.arange(len(A)); hz = k * ref_hz; w = (hz > 40) & (hz < 2600); q = A * np.conj(B) * w / (np.abs(A) * np.abs(B) + 1e-9 * np.abs(A).max() ** 2) ** 0.35
    c = np.fft.irfft(q, m); lags = np.arange(m); lags = np.where(lags > m // 2, lags - m, lags); c = np.where(np.abs(lags) <= m // 10, c, -9e99); return -lags[int(np.argmax(c))] / m
OCT = np.array([125 * 2 ** (i / 2) for i in range(14)])
def octaves(x):
    p = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2 / len(x); hz = np.fft.rfftfreq(len(x), 1 / SR); return 10 * np.log10(np.array([p[(hz >= f / 1.19) & (hz < f * 1.19)].sum() for f in OCT]) + 1e-12)
def engine_part(work):
    table = []; sounds = []; mean = {}; heard = {}; lev = np.zeros((2, 3, len(REVS), len(OCT)))
    for i, r in enumerate(REVS):
        for j in range(3):
            a = raw(work / ('l%02d%d.f32' % (i, j)))
            for v, view in enumerate((behind, inside)): x = sosfiltfilt(LOW, view(a, r)); heard[v, i, j] = x; lev[v, j, i] = octaves(x)
    # a pipe may ring at one of the kept revs and not at the next: heard one after another that would be a jump. The brightness of each is drawn towards that of its neighbours (6 dB at most), more so the higher the sound
    k = np.arange(len(REVS)); w = np.exp(-0.5 * ((k[:, None] - k[None]) / 1.8) ** 2); w /= w.sum(1, keepdims=True); aim = np.einsum('ab,vjbo->vjao', w, lev); fix = np.clip(aim - lev, -6, 6) * np.clip((np.log2(OCT) - math.log2(180)) / 2.5, 0, 0.9)
    for i, r in enumerate(REVS):
        for j in range(3):
            n = cycles(r, j); two = [through(heard[v, i, j], eq(list(zip(OCT, fix[v, j, i])))) for v in range(2)]; y, L = loop(two[0], r, n); z, L2 = loop(resample_poly(two[1], 1, 2), r, n, SR // 2)      # (inside there is nothing above 12 kHz)
            table.append([r, n, 0.0, L, L2]); sounds.append([y, z]); mean[i, j] = turn(y, L, n)
    # in step: full gas from revs to revs, the other loads against full gas and against themselves one step lower
    sh = {}; roll = lambda y, d: np.roll(y, -int(round(d * len(y))))
    for i, r in enumerate(REVS):
        hz = r / 120
        sh[i, 2] = 0.0 if i == 0 else sh[i - 1, 2] + fit(roll(mean[i - 1, 2], sh[i - 1, 2]), roll(mean[i, 2], sh[i - 1, 2]), hz)
        for j in (1, 0):
            near = roll(mean[i, 2 if j else 1], sh[i, 2 if j else 1]); near = near / np.abs(near).max(); g = sh[i, 2 if j else 1]
            if i: own = roll(mean[i - 1, j], sh[i - 1, j]); near = near + (1.6 if j == 0 else 1.0) * own / np.abs(own).max(); g = sh[i - 1, j]
            sh[i, j] = g + fit(near, roll(mean[i, j], g), hz)
    for q, (i, j) in zip(table, [(i, j) for i in range(len(REVS)) for j in range(3)]): q[2] = sh[i, j] % 1.0
    # loudness: a real one is 25 dB louder at full gas and high revs than idling; a fifth of that is taken away, or the idle is lost on a phone. The peaks are rounded off a little, as every recording's are.
    tops = []
    for v in range(2):
        lev = np.array([s[v].std() for s in sounds]); top = np.median(lev[-9:][2::3]); g = (lev / top) ** -0.22 / top; tops.append(top)
        for k, s in enumerate(sounds): shut = k % 3 == 0 and table[k][0] > 2500; s[v] = np.tanh(s[v] * g[k] * (1.05 if shut else 1.0) * 0.30 * 1.25) / 1.25
    return table, sounds, tops

# ---- the road, the wind, the sliding tyre: 24,000 a second, two channels, closed upon themselves
def hiss(points, secs, seed, wide=0.6, alive=0.0):
    """noise with a given spectrum (Hz: dB for each third of an octave), going round without a seam; wide: how unlike the two ears are; alive: how much it comes and goes"""
    sr = SR // 2; n = int(secs * sr); rng = np.random.default_rng(seed); hz = np.fft.rfftfreq(n, 1 / sr); k = np.log(np.maximum(hz, 1)); amp = 10 ** (np.interp(k, [math.log(p[0]) for p in points], [p[1] for p in points]) / 20) / np.sqrt(np.maximum(hz, 20)); amp[hz < 22] = 0
    def one(a=amp): return np.fft.irfft(a * (rng.normal(size=len(hz)) + 1j * rng.normal(size=len(hz))), n)
    m, l, r = one(), one(), one(); out = np.stack([m * math.sqrt(1 - wide ** 2) + l * wide, m * math.sqrt(1 - wide ** 2) + r * wide], 1)
    if alive: slow = one(np.where((hz > 0.2) & (hz < 14), 1 / np.sqrt(np.maximum(hz, 1)), 0.0)); slow /= slow.std(); out *= np.maximum(0.3, 1 + alive * slow)[:, None]
    return out / out.std()
def slides(work, slip, load, secs, seed):
    f = work / 't.f32'; subprocess.run([tool('tyre', work), str(slip), str(load), str(secs + 0.8), str(seed), str(f)], check=True); a = np.fromfile(f, np.float32).reshape(-1, 2).astype(float); f.unlink(); a = resample_poly(a[SR // 4:], 1, 2, axis=0)
    n = int(secs * SR / 2); k = SR // 8; w = np.linspace(0, 1, k)[:, None]; y = a[k:k + n].copy(); y[-k:] = y[-k:] * np.sqrt(1 - w) + a[:k] * np.sqrt(w); return y / y.std()
def road_part(work):
    near = [(30, -16), (60, -12), (125, -9), (250, -6), (500, -2), (800, 0), (1100, 0), (1600, -3), (2500, -8), (4000, -13), (8000, -21), (12000, -28)]              # beside a road the tyres are loudest about 1 kHz
    seat = [(24, -4), (38, 0), (70, -3), (110, -4), (165, -8), (208, -3), (225, -4), (260, -10), (400, -14), (800, -19), (1600, -27), (4000, -38), (12000, -55)]     # inside: the floor's boom and the ring of the air in the tyre (about 210 Hz)
    out = [hiss(near, 4.1, 11, 0.7, 0.16), hiss(seat, 4.1, 12, 0.35, 0.10),
           hiss([(30, -2), (80, 0), (200, -2), (500, -6), (1200, -12), (3000, -20), (8000, -30), (12000, -36)], 5.3, 13, 0.85, 0.28), hiss([(30, -8), (80, -5), (250, -4), (700, 0), (1500, 0), (3000, -4), (6000, -11), (12000, -22)], 5.3, 14, 0.6, 0.20)]
    howl = slides(work, 1.2, 1.0, 3.3, 5); scrub = slides(work, 3.5, 1.0, 3.3, 6); low = slides(work, 1.5, 1.0, 3.7, 8); scrub2 = slides(work, 3.0, 1.0, 3.7, 9)
    return out + [slides(work, 0.5, 0.23, 3.9, 3), howl * 0.9 + scrub * 0.42, low * 0.62 + scrub2 * 0.75]
ROOM = 1024          # numbers before the samples
def pack(table, sounds, pops, roads, tops, out):
    """sound.bin: 1024 floats, then 16-bit samples. The floats: 0 mark (2512.25), 1 revs kept, 2 loads, 3 samples, 4 the first revs, 5 ln of the step between revs, 6 to 8 the loads, 9 pops, 10 road loops, 11 how loud a sample of 32767 is for
    the engine behind, 12 inside, 13 the pops, 14 the road loops; from 32 the engine, 8 each (revs, cycles, shift, length and start behind, length and start inside, 0); from 720 the pops (start, length); from 760 the road loops (start, frames)"""
    h = np.zeros(ROOM, np.float32); pcm = []; at = 0
    def put(y, k):
        nonlocal at
        q = np.round(np.clip(np.asarray(y).ravel() / k, -1, 1) * 32767).astype('<i2'); pcm.append(q); a = at; at += len(q); return a
    ks = [max(np.abs(s[v]).max() for s in sounds) for v in range(2)]; kp = max(np.abs(p).max() for p in pops); kr = max(np.abs(r).max() for r in roads)
    for k, (q, s) in enumerate(zip(table, sounds)): h[32 + 8 * k:40 + 8 * k] = [q[0], q[1], q[2], q[3], put(s[0], ks[0]), q[4], put(s[1], ks[1]), 0]
    for k, p in enumerate(pops): h[720 + 2 * k:722 + 2 * k] = [put(p, kp), len(p)]
    for k, r in enumerate(roads): h[760 + 2 * k:762 + 2 * k] = [put(r, kr), len(r) - 1]                # (the last frame is there only to be read across to)
    h[:15] = [2512.25, len(REVS), 3, at, REVS[0], math.log(REVS[1] / REVS[0])] + GAS + [len(pops), len(roads), ks[0], ks[1], kp, kr]; assert at < 1 << 24
    out.parent.mkdir(parents=True, exist_ok=True); out.write_bytes(h.astype('<f4').tobytes() + np.concatenate(pcm).tobytes()); print('%s: %.1f MB (engine behind %.1f, inside %.1f, pops %.1f, road %.1f)' % ((out, out.stat().st_size / 1e6) + tuple(2 * sum(np.asarray(y).size for y in g) / 1e6 for g in ([s[0] for s in sounds], [s[1] for s in sounds], pops, roads))))
def main():
    work = pathlib.Path(sys.argv[1]); work.mkdir(parents=True, exist_ok=True); runs(work); table, sounds, tops = engine_part(work); pops = []
    for k in range(10):
        a = raw(work / ('p%d.f32' % k)); y = sosfiltfilt(LOW, behind(a, 8000))[int(0.015 * SR):int(0.36 * SR)]; y = y / np.abs(y).max(); y *= np.minimum(1, np.arange(len(y)) / 40) * np.minimum(1, (len(y) - np.arange(len(y))) / 3000); pops.append(np.tanh(1.6 * y) / 1.6)
    roads = [np.concatenate([r, r[:1]]) for r in road_part(work)]; pack(table, sounds, pops, roads, tops, pathlib.Path(sys.argv[2]))
if __name__ == '__main__': main()
