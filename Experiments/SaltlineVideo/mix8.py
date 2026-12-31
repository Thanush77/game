# The sound of cut 8: music again ("Pursuit", Scott Buckley, CC BY 4.0), played unbroken from 51.80 s of the track so that its own quiet, its stop and its
# climb fall where the film needs them; under the voice it is held down, between the lines it comes up. No engine, no wind, no small game sounds: only low
# hits, air and a few metal blows where the picture has them. The voice a little faster (x1.04), closer and firmer.  ->  full8.wav   (NOMUSIC=1: full8n.wav)
import math, numpy as np, json, subprocess, wave, os
from scipy.signal import butter, sosfilt, lfilter, fftconvolve
from scipy.ndimage import minimum_filter1d, uniform_filter1d
SR = 48000; J = json.loads(subprocess.run(['python3', 'full8.py', 'times'], capture_output=True, text=True).stdout); END = J['end']; X = J['at']
n = int(SR * (END + .02)); M = np.zeros((n, 2)); F = np.zeros((n, 2)); rng = np.random.default_rng(5)
def rd(p, ch=2, af=None): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p] + (['-af', af] if af else []) + ['-f', 'f32le', '-ac', str(ch), '-ar', str(SR), '-'], capture_output=True).stdout, np.float32).reshape(-1, ch).astype(float)
def put(T, t, x, g=1.0, pan=0):
    x = x if x.ndim == 2 else np.stack([x, x], 1); x = x * np.array([1 - max(0, pan), 1 + min(0, pan)]) * g; i = int(t * SR)
    if i < 0: x = x[-i:]; i = 0
    x = x[:max(0, n - i)]; T[i:i + len(x)] += x
def fade(x, a, b): m = len(x); q = np.arange(m) / SR; e = np.minimum(1, q / max(a, 1e-4)) * np.minimum(1, (m / SR - q) / max(b, 1e-4)); return x * (e[:, None] if x.ndim == 2 else e)
def seg(x, a, b): return x[int(a * SR):int(b * SR)].copy()
bp = lambda x, lo, hi: sosfilt(butter(2, [lo, min(hi, 21000)], 'band', fs=SR, output='sos'), x)
# ---- sounds of our own
def boom(k=1.0, f0=92, f1=30, d=2.0):
    q = np.arange(int(SR * d)) / SR; f = f1 + (f0 - f1) * np.exp(-q * 10); x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-q * 2.4); c = sosfilt(butter(2, 1700, fs=SR, output='sos'), rng.standard_normal(len(q))) * np.exp(-q * 30) * .9; return np.tanh((x * 1.5 + c) * k) * .55
_C = [70 * 2 ** (j / 2) for j in range(17)]
def sweep(d, f, a):          # noise whose pitch glides: f(u) Hz, a(u) loudness, u from 0 to 1; a bank of bands, so nothing clicks
    N = int(SR * d); x = rng.standard_normal(N); u = np.arange(N) / N; lf = np.log2(f(u)); o = np.zeros(N)
    for c in _C: o += bp(x, c / 1.27, c * 1.27) * np.exp(-.5 * ((lf - math.log2(c)) / .45) ** 2)
    return o * a(u)
def riser(d, k=.30): return (sweep(d, lambda u: 220 * 2 ** (u * 4.8), lambda u: u ** 2.2) * 1.5 + np.sin(2 * np.pi * np.cumsum(60 * 2 ** (np.arange(int(SR * d)) / int(SR * d) * 2.4)) / SR) * .3 * (np.arange(int(SR * d)) / int(SR * d)) ** 2.3) * k
def whoosh(d, k, f0=400, f1=3000): return sweep(d, lambda u: f0 + (f1 - f0) * np.sin(np.pi * u) ** 1.5, lambda u: np.sin(np.pi * u) ** 1.6) * k * 1.6
def engine(d, f0, k):       # an engine: a row of harmonics with a rough edge
    q = np.arange(int(SR * d)) / SR; f = np.interp(q, np.linspace(0, d, len(f0)), f0); ph = 2 * np.pi * np.cumsum(f) / SR; x = sum(np.sin(ph * h + h * h) * a for h, a in ((.5, .5), (1, 1), (1.5, .5), (2, .8), (3, .5), (4, .35), (6, .22), (8, .12))); x = np.tanh(x * (1.3 + .4 * np.sin(ph * .5))); return bp(x + .25 * rng.standard_normal(len(q)) * np.abs(np.sin(ph * .5)), 60, 3800) * k
def glass(k=1.0, d=1.8, m=170):      # a pane goes: one crack, then a rain of small bright pieces to both sides
    N = int(SR * d); o = np.zeros((N, 2)); q = np.arange(N) / SR; c = bp(rng.standard_normal(N), 2200, 15000) * np.exp(-q * 9) * .9 + bp(rng.standard_normal(N), 500, 3000) * np.exp(-q * 22) * .8; o += c[:, None]
    for i in range(m):
        t = abs(rng.normal(0, .32)) + rng.random() * .5 * (i > m * .6); f = rng.uniform(2600, 9500); L = int(SR * rng.uniform(.03, .11)); i0 = int(t * SR)
        if i0 + L >= N: continue
        g = np.sin(2 * np.pi * f * np.arange(L) / SR + rng.random() * 6) * np.exp(-np.arange(L) / (L * .22)) * rng.uniform(.05, .22) * math.exp(-t * 1.6); p = rng.uniform(-.8, .8); o[i0:i0 + L, 0] += g * (1 - max(0, p)); o[i0:i0 + L, 1] += g * (1 + min(0, p))
    return o * k
def heart(k=.5): a = boom(k, 62, 34, .5); b = boom(k * .7, 56, 32, .5); o = np.zeros(int(SR * .9)); o[:len(a)] += a; i = int(.19 * SR); o[i:i + len(b)] += b; return sosfilt(butter(2, 180, fs=SR, output='sos'), o) * 1.6
def fx(name, g=1.0, speed=1.0, af=''):
    x = rd('/home/claude/w/sfx/sfx-' + name + '.ogg', 2, (f'asetrate={int(SR * speed)},aresample={SR}' if speed != 1 else 'anull') + (',' + af if af else '')); return x / (np.abs(x).max() + 1e-9) * g
big = 'aecho=0.8:0.7:60|97:0.35|0.22,lowshelf=g=9:f=120'
def tail(x, d=1.8, k=.5):         # what a hall keeps of a sound that has stopped
    q = np.arange(int(SR * d)) / SR; o = np.stack([fftconvolve(x[:, c], bp(rng.standard_normal(len(q)), 150, 6000) * np.exp(-q * 3.6)) for c in (0, 1)], 1); return o / (np.abs(o).max() + 1e-9) * np.abs(x).max() * k



NOM = os.environ.get('NOMUSIC') == '1'; OUTW = 'full8n.wav' if NOM else 'full8.wav'; OFF = J['off']; DUR = J['dur']; VOL = J['vo']; A = J['at']
def slam(t, k=1.0): put(F, t, boom(1.4 * k, 120, 26, 2.6)); put(F, t, fx('100-cc0-metal--metal_slam_01', .30 * k, .65, big))
def cut(t, k=.22): put(F, t - .13, whoosh(.26, k, 500, 4200), 1, rng.uniform(-.4, .4))
# ---- the voice
PF = json.load(open('/home/claude/w/voice/pickf8.json')); V = np.zeros(n); act = np.zeros(n)
for l, a in VOL:
    y = rd(PF['lines'][l]['file'], 1, "asetrate=24000*0.965,aresample=48000,atempo=%.4f,highpass=f=70,equalizer=f=150:t=q:w=1:g=2,equalizer=f=3800:t=q:w=1.1:g=3,equalizer=f=9500:t=q:w=1.5:g=1.5,acompressor=threshold=-24dB:ratio=3.5:attack=6:release=120:makeup=3" % (PF['tempo'] / .965))[:, 0]
    k = np.abs(y) > .02; y = y / np.sqrt(np.mean(y[k] ** 2)) * .17; q = int(a * SR); V[q:q + len(y)] += y[:n - q]; act[max(0, int((a - .10) * SR)):int((a + DUR[l] + .12) * SR)] = 1
R_ = np.zeros(n)
for d, g in ((.019, .20), (.031, .17), (.047, .13), (.071, .09), (.103, .06), (.149, .035)): z_ = int(d * SR); R_[z_:] += V[:-z_] * g
VW = np.tanh(np.stack([V + R_ * .30, V + np.roll(R_, 211) * .30], 1) * 1.08)
act = uniform_filter1d(uniform_filter1d(act, int(.30 * SR)), int(.12 * SR))          # slow enough that the music does not pump between two lines
# ---- the music: one unbroken piece of the track; a hand on its level
tq = np.arange(n) / SR
if not NOM:
    m = rd('/home/claude/w/snd2/music-pursuit.ogg')[int(OFF * SR):][:n]; M[:len(m)] = m; env = 10 * np.log10(uniform_filter1d((M ** 2).mean(1), int(.4 * SR)) + 1e-10)
    free = np.interp(tq, [0, 6.0, 6.3, 27.0, 28.5, 43.6, 43.9, 61.0, 66.8, 87.7, 88.2, 94.9, 95.2, 100, END], [-13.5, -13.5, -17, -17, -14.5, -14.5, -18, -18, -13.5, -13.5, -17, -17, -14, -15, -15])
    g = np.clip(free - env, -18, 3); g = uniform_filter1d(g, int(.22 * SR)); M *= (10 ** (g / 20))[:, None]
    # under the voice the middle of the music steps back most, its depth least: the drums keep their weight and the words stay clear
    dm = np.interp(tq, [0, 6.0, 6.3, 28.4, 28.6, 43.6, 43.9, 66.5, 66.9, 87.7, 88.2, END], [-8, -8, -9, -9, -8, -8, -9, -9, -8.5, -8.5, -9, -9]) * act
    lo = np.stack([sosfilt(butter(2, 220, fs=SR, output='sos'), M[:, c]) for c in (0, 1)], 1); hi = np.stack([sosfilt(butter(2, 5500, 'high', fs=SR, output='sos'), M[:, c]) for c in (0, 1)], 1); mid = M - lo - hi
    M[:] = lo * (10 ** (dm * .4 / 20))[:, None] + mid * (10 ** (dm / 20))[:, None] + hi * (10 ** (dm * .65 / 20))[:, None]
    M *= np.interp(tq, [0, .02, 100.5, 104.7, END], [0, 1, 1, 0, 0])[:, None]
# ---- hits and air
put(F, .05, boom(1.2)); [cut(A[x]) for x in ('h2', 'h3', 'h4', 'h5', 'f2', 'a2', 'a3', 'a4', 'a5', 'r2')]; [cut(A[x], .16) for x in ('a7', 'a8')]
a = A['Y5']; put(F, a - .8, riser(.8, .28)); put(F, a, boom(1.3, 100, 26, 2.6)); T5 = (2.51, 3.22, 4.01)
for i, t in enumerate(T5): put(F, a + t - .02, boom(.8, 110, 38, .9)); put(F, a + t + .13, whoosh(.26, .55, 900, 6500), 1, (-.4, 0, .4)[i]); put(F, a + t + .27, fx('100-cc0-metal--metal_hit_02', .07, 1.5))
a = A['Y0']; put(F, a - .05, whoosh(2.5, .34, 220, 1900)); put(F, a + 2.1, boom(1.0)); put(F, a + 3.6, whoosh(1.5, .2, 200, 1200))
a = A['f1']; put(F, a, boom(.9))
a = A['Y3']; put(F, a - .2, whoosh(.5, .4)); put(F, a + .3, sweep(4.6, lambda u: 700 * 2 ** (u * 1.4), lambda u: np.sin(np.pi * u) ** 1.2) * .10); SL, BA, PE = 8.07, 10.9, 12.35
put(F, a + 6.95, heart(.42)); put(F, a + 7.5, heart(.5)); slam(a + SL, .9); put(F, a + SL, bp(rng.standard_normal(int(SR * 2.6)), 50, 420) * np.exp(-np.arange(int(SR * 2.6)) / SR * 1.3) * .32); put(F, a + SL + .1, sweep(2.2, lambda u: 300 * 2 ** (u * 2.2), lambda u: np.sin(np.pi * u) ** .7) * .16)
put(F, a + BA - .9, whoosh(1.0, .35, 250, 2400)); put(F, a + BA, sweep(1.5, lambda u: 1100 * 2 ** (-u * 2.6), lambda u: np.sin(np.pi * np.minimum(1, u * 1.05)) ** .6) * .22); put(F, a + PE - .7, whoosh(.9, .35, 250, 2400)); put(F, a + PE, sweep(2.1, lambda u: 1500 * 2 ** (-u * 2.2), lambda u: np.sin(np.pi * u) ** .6) * .16)
a = A['a1']; put(F, a, boom(1.1)); put(F, A['a6'] - 1.9, riser(1.9 + 1.03, .42)); a = A['Y1']; put(F, a, boom(1.6, 120, 26, 3.0))
el = 2.8; put(F, a + el - .5, sweep(2.9, lambda u: 500 * 2 ** (u * 3.0), lambda u: np.sin(np.pi * np.minimum(1, u * 1.04)) ** .8) * .22); slam(a + el + 1.0, .9); b = a + 6.6; put(F, b - .7, whoosh(1.3, .45, 250, 2600)); put(F, b, sweep(1.6, lambda u: 160 * 2 ** (u * 2.6), lambda u: np.minimum(1, u * 6) * (1 - u) ** .4) * .40)
slam(b + 1.2, .8); c = a + 10.4; put(F, c - 1.0, whoosh(1.4, .45, 250, 2600)); put(F, c + .3, sweep(2.4, lambda u: 5200 * 2 ** (-u * 3.2), lambda u: np.sin(np.pi * u) ** .8) * .22); slam(c + 1.1, .7)
a = A['Y2'] - 13 / 30; put(F, A['Y2'] - .2, whoosh(.5, .45)); put(F, A['Y2'], boom(1.2, 90, 24, 3.0)); put(F, a + .9, bp(rng.standard_normal(int(SR * 1.5)), 40, 170) * np.linspace(0, 1, int(SR * 1.5)) ** 2 * .45); put(F, a + 2.3, boom(1.2)); put(F, a + 2.2, whoosh(4.6, .5, 200, 2400))
put(F, a + 7.2, whoosh(2.2, .6, 160, 1500)); put(F, a + 8.3, whoosh(1.1, .5, 300, 2600)); slam(a + 9.4, 1.2); put(F, a + 9.42, fx('100-cc0-metal--lock_open_01', .34, .7)); put(F, a + 11.0, sweep(3.4, lambda u: 1600 * 2 ** (u * 1.1), lambda u: np.sin(np.pi * u) ** 1.1) * .09)
put(F, a + 15.2, riser(3.2, .42)); put(F, a + 15.4, whoosh(3.0, .4, 180, 1800))
a = A['r1']; put(F, a, boom(1.5, 120, 26, 2.8)); a = A['Y4']; put(F, a, boom(1.0)); put(F, a + .3, sweep(4.4, lambda u: 260 * 2 ** (u * 3.0), lambda u: np.sin(np.pi * u) ** 1.0) * .16); put(F, a + 3.0, boom(1.0, 90, 24, 3.0))
put(F, a + 5.0, bp(rng.standard_normal(int(SR * 4.8)), 36, 150) * np.linspace(0, 1, int(SR * 4.8)) ** 1.5 * .5); put(F, a + 7.6, riser(2.15, .5)); CUT = 9.8; slam(a + CUT - .03, 1.3); put(F, a + CUT, sweep(1.0, lambda u: 2600 * 2 ** (-u * 3.6), lambda u: (1 - u) ** 1.2 * np.minimum(1, u * 30)) * .30)
put(F, OFF * 0 + 95.12 - .02, boom(1.3, 110, 26, 2.8)); put(F, 95.0, whoosh(2.4, .22, 300, 2600))
# ---- together
rms = lambda x: round(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9), 1); s = lambda T, a, b: rms(T[int(a * SR):int(b * SR)])
print('music', {k: s(M, v, v + 1.5) for k, v in A.items()}); print('ours ', {k: s(F, v, v + 1.5) for k, v in A.items()})
mx = (M + F * (1 - .45 * act)[:, None] * .62) * .9 + VW * 1.08
def limit(mx):
    g = np.minimum(1, .80 / np.maximum(1e-6, np.abs(mx).max(1))); g = uniform_filter1d(minimum_filter1d(g, int(.010 * SR)), int(.010 * SR)); return np.clip(mx * g[:, None], -.84, .84), g.min()
def save(mx, name=None):
    name = name or OUTW; w = wave.open(name, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mx * 32767).astype('<i2').tobytes()); w.close()
def lufs(name): r = subprocess.run(['ffmpeg', '-hide_banner', '-i', name, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr; return float([l for l in r.split('\n') if ' I:' in l][-1].split()[1])
o, gm = limit(mx); save(o, 'tmp-' + OUTW); I = lufs('tmp-' + OUTW); k = 10 ** ((-14.0 - I) / 20); o, gm = limit(mx * k); save(o); os.remove('tmp-' + OUTW); print('loudness before', I, 'gain', round(k, 2), 'after', lufs(OUTW), 'hardest limit', round(gm, 2), 'voice', s(VW, 1.0, 3.0))
if os.environ.get('PROFILE'):
    st = lambda T, a, b: 20 * np.log10(np.sqrt(np.mean(T[int(a * SR):int(b * SR)] ** 2)) + 1e-9)
    for a in range(0, int(END)):
        print('%3d  music %5.0f  ours %5.0f  voice %5.0f  all %5.0f   %s' % (a, st(M * .9, a, a + 1), st(F * .56, a, a + 1), st(VW * 1.08, a, a + 1), st(o, a, a + 1), next(x[0] for x in J['seg'] if x[1] <= a + .5 < x[2])))
if os.environ.get('CLARITY'):          # how far the voice stands above everything else where the words live (300 to 4000 Hz), per line
    B = lambda x: sosfilt(butter(2, [300, 4000], 'band', fs=SR, output='sos'), x.mean(1)); vb = B(VW * 1.08); ob = B((M + F * (1 - .45 * act)[:, None] * .62) * .9); out = []
    for l, a in VOL: i, j = int(a * SR), int((a + DUR[l]) * SR); out.append('%s %+.0f' % (l, 10 * np.log10(np.mean(vb[i:j] ** 2) / (np.mean(ob[i:j] ** 2) + 1e-12))))
    print('voice above the rest, dB:', '  '.join(out))
