# The sound of cut 7: no music. The car, the road, the sea; hits and air for the 3D scenes; the voice.  ->  full7.wav
import math, numpy as np, json, subprocess, wave, os
from scipy.signal import butter, sosfilt, lfilter, fftconvolve
from scipy.ndimage import minimum_filter1d, uniform_filter1d
SR = 48000; J = json.loads(subprocess.run(['python3', 'full7.py', 'times'], capture_output=True, text=True).stdout); END = J['end']; X = J['at']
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


OUTW = 'full7.wav'; N_ = n; q = np.arange(N_) / SR; cl = [x for x in J['seg'] if x[3] == 'clip']
def curve(P): return np.interp(q, [p[0] for p in P], [p[1] for p in P])
# ---- the car: one engine through the whole film; its gears; each camera hears it differently
rp = [(0, 26), (.35, 26), (.55, 74), (.9, 44), (1.3, 60), (3.4, 138), (3.55, 100), (6.8, 150), (7.0, 156), (9.0, 176), (9.15, 128), (12.8, 158), (18, 120), (22.3, 160), (22.45, 118), (27, 152), (29.6, 174), (29.8, 126), (36.8, 162), (37, 120), (44.2, 156), (46, 178), (46.3, 90), (79.0, 90), (79.2, 112), (82.6, 158), (82.75, 116), (89.8, 164), (89.95, 118), (95, 150), (98.2, 160), (98.4, 116), (103, 146), (107, 120), (110, 90)]
en = engine(END + .02, np.interp(np.linspace(0, END, 4000), [p[0] for p in rp], [p[1] for p in rp]), 1.0)[:N_]; en = np.pad(en, (0, N_ - len(en)))
lo = sosfilt(butter(2, 420, fs=SR, output='sos'), en) * 1.6; NEAR = dict(tyre=.8, lights=1.25, driver=.7, t8=.8, front=.85, road=.55, q6=.6, t5=.85, side=.9, turn=1.0)
gl = np.zeros(N_); 
gl[int(.35 * SR):int(1.3 * SR)] = .9
for nm, a, b, k in cl: gl[int(a * SR):int(b * SR)] = NEAR.get({'s2': 'tyre', 's3': 'lights', 's4': 'driver', 's5': 't8', 's14': 'front', 's15': 'road', 's11': 'q6', 's16': 't5', 's9': 'side', 's7': 'turn'}.get(nm), 1.0)
sm = lambda x, d: uniform_filter1d(x, int(d * SR)); gc = sm(gl, .05); gs = sm(np.array([1.0 if any(x[1] <= t < x[2] for x in J['seg'] if x[3] == 'seq') else 0 for t in np.arange(0, END + .02, .01)]).repeat(SR // 100)[:N_], .3)
fo = curve([(0, 1), (104.5, 1), (108.3, 0), (END, 0)]); w1, w2 = rng.standard_normal(N_), rng.standard_normal(N_); wd = lambda w: bp(w, 350, 3600) * .055 + bp(w, 70, 240) * .20
F[:, 0] += (en * gc * .115 + lo * gs * .035 + wd(w1) * gc) * fo; F[:, 1] += (np.roll(en, 90) * gc * .115 + lo * gs * .035 + wd(w2) * gc) * fo
sea = lambda w, p: bp(w, 260, 2600) * (.35 + .65 * np.sin(q * .9 + p) ** 2) * .035; F[:, 0] += sea(w2, 0) * gc * fo; F[:, 1] += sea(w1, 1.2) * gc * fo
hum = (np.sin(2 * np.pi * 48 * q) * .5 + np.sin(2 * np.pi * 72.3 * q) * .3 + bp(rng.standard_normal(N_), 60, 260) * .5) * .035 * gs; F += np.stack([hum, np.roll(hum, 400)], 1)
put(F, .12, fx('100-cc0-metal--lock_open_01', .22, 1.4)); put(F, .4, boom(.7)); put(F, 1.3, boom(1.4)); put(F, .55, riser(.75, .35))
for nm, a, b, k in cl[1:]: put(F, a - .13, whoosh(.28, .32, 500, 4200), 1, rng.uniform(-.5, .5))
for t in (6.96, 18.0, 36.8, 79.2, 98.2): put(F, t, boom(.8))
for i, t in enumerate((10.10, 10.80, 11.70)): put(F, t - .1, boom(.7, 110, 40, .8)); put(F, t + .30, whoosh(.24, .6, 900, 6500)); put(F, t + .42, fx('100-cc0-metal--metal_hit_02', .10, 1.6))
# ---- Y0: along the metal
a = J['at']['Y0']; put(F, a, whoosh(2.6, .4, 220, 1900)); put(F, a + .1, fx('rpg-sound-pack-metal-ringing', .10, .8)); put(F, a + 2.1, boom(1.0)); put(F, a + 3.6, whoosh(1.5, .25, 200, 1200))
# ---- Y1: the line, the column, the heat
a = J['at']['Y1']; put(F, a - 1.2, riser(1.2, .4)); put(F, a, boom(1.5, 120, 26, 3.0)); put(F, a + .15, fx('80-cc0-rpg-sfx-item_gem_02', .12, .6, big)); el = 2.8; put(F, a + el - .5, sweep(2.9, lambda u: 500 * 2 ** (u * 3.0), lambda u: np.sin(np.pi * np.minimum(1, u * 1.04)) ** .8) * .28)
z_ = np.arange(int(SR * 2.7)) / SR; zz = np.sin(2 * np.pi * np.cumsum(180 + 240 * (z_ / 2.7) ** 2) / SR) * np.sin(np.pi * z_ / 2.7) ** .7 * (.7 + .3 * np.sign(np.sin(2 * np.pi * 60 * z_))) * .045; put(F, a + el - .4, zz)
for i in range(22): put(F, a + el + i * .1, fx('80-cc0-rpg-sfx-item_gem_0%d' % (1 + i % 4), .035, 1.3 + .02 * i), 1, -.6 + i / 18)
def slam(t, k=1.0): put(F, t, boom(1.4 * k, 120, 26, 2.6)); put(F, t, fx('100-cc0-metal--metal_slam_01', .42 * k, .65, big))
slam(a + el + 1.0); b = a + 6.6; put(F, b - .7, whoosh(1.3, .5, 250, 2600)); put(F, b, sweep(1.6, lambda u: 160 * 2 ** (u * 2.6), lambda u: np.minimum(1, u * 6) * (1 - u) ** .4) * .5)
for i in range(5): put(F, b + .25 + i * .22, fx('100-cc0-metal--misc_05', .10, 1.5 + .12 * i))
slam(b + 1.2, .9); c = a + 10.4; put(F, c - 1.0, whoosh(1.4, .5, 250, 2600)); put(F, c - .5, fx('80-cc0-rpg-sfx-spell_fire_03', .34, .6)); put(F, c + .3, sweep(2.4, lambda u: 5200 * 2 ** (-u * 3.2), lambda u: np.sin(np.pi * u) ** .8) * .30); slam(c + 1.1, .8)
# ---- Y2: the blocks leave, the rings shut, the stream comes back, into the glass
a = J['at']['Y2']; put(F, a - .25, whoosh(.5, .5)); put(F, a, boom(1.3, 90, 24, 3.0)); put(F, a + .9, bp(rng.standard_normal(int(SR * 1.6)), 40, 170) * np.linspace(0, 1, int(SR * 1.6)) ** 2 * .5); put(F, a + 2.3, boom(1.2)); put(F, a + 2.2, whoosh(4.6, .55, 200, 2400))
for i in range(90): u = i / 90; put(F, a + 2.3 + u * 6.2 + rng.uniform(0, .1), fx(('80-cc0-rpg-sfx-stones_0%d' if i % 3 == 0 else '80-cc0-rpg-sfx-item_gem_0%d') % (1 + i % 4), .05 + .03 * math.sin(math.pi * u), rng.uniform(1.0, 2.0)), 1, rng.uniform(-.8, .8))
put(F, a + 7.2, whoosh(2.2, .7, 160, 1500)); put(F, a + 8.3, whoosh(1.1, .6, 300, 2600)); slam(a + 9.4, 1.25); put(F, a + 9.42, fx('100-cc0-metal--lock_open_01', .5, .7)); put(F, a + 9.6, fx('rpg-sound-pack-metal-ringing', .22, .5))
for i in range(60): put(F, a + 11.3 + i * .085, fx('80-cc0-rpg-sfx-item_gem_0%d' % (1 + i % 4), .05 * (1 - i / 80), 1.1 + .01 * i), 1, rng.uniform(-.5, .5))
put(F, a + 11.4, boom(.8)); put(F, a + 15.0, riser(3.9, .5)); put(F, a + 15.4, whoosh(3.6, .5, 180, 1800)); slam(a + 19.2, .6)

# ---- the voice: as it was spoken, close, in a small room
PF = json.load(open('/home/claude/w/voice/pickf7.json')); V = np.zeros(n); miss = []
for l, a in J['vo']:
    if l not in PF: miss.append(l); continue
    y = rd(PF[l]['file'], 1, "highpass=f=65,equalizer=f=150:t=q:w=1:g=2,equalizer=f=3800:t=q:w=1.1:g=2.5,acompressor=threshold=-22dB:ratio=3:attack=8:release=140:makeup=3")[:, 0]
    k = np.abs(y) > .02; y = y / np.sqrt(np.mean(y[k] ** 2)) * .17; q = int(a * SR); V[q:q + len(y)] += y[:n - q]
R_ = np.zeros(n)
for d, g in ((.019, .20), (.031, .17), (.047, .13), (.071, .09), (.103, .06), (.149, .035)): z_ = int(d * SR); R_[z_:] += V[:-z_] * g
VW = np.tanh(np.stack([V + R_ * .32, V + np.roll(R_, 211) * .32], 1) * 1.05)
act = lfilter([1 - .9997], [1, -.9997], (np.abs(V) > .012).astype(float)); act = np.minimum(1, act * 4); act = np.maximum(act, np.roll(act, -int(.12 * SR)))
rms = lambda x: round(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9), 1); s = lambda T, a, b: rms(T[int(a * SR):int(b * SR)])
print('music', {k: s(M, v, v + 1.5) for k, v in X.items() }); print('ours ', {k: s(F, v, v + 1.5) for k, v in X.items() }); print('lines not there yet:', miss)
mx = (M * (1 - .78 * act)[:, None] + F * (1 - .5 * act)[:, None] * .9) * .70 + VW * 1.08
def limit(mx):
    g = np.minimum(1, .80 / np.maximum(1e-6, np.abs(mx).max(1))); g = uniform_filter1d(minimum_filter1d(g, int(.010 * SR)), int(.010 * SR)); return np.clip(mx * g[:, None], -.84, .84), g.min()
def save(mx, name=None):
    name = name or OUTW; w = wave.open(name, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mx * 32767).astype('<i2').tobytes()); w.close()
def lufs(name): r = subprocess.run(['ffmpeg', '-hide_banner', '-i', name, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr; return float([l for l in r.split('\n') if ' I:' in l][-1].split()[1])
o, gm = limit(mx); save(o, 'tmp-full7.wav'); I = lufs('tmp-full7.wav'); k = 10 ** ((-14.0 - I) / 20); o, gm = limit(mx * k); save(o); os.remove('tmp-full7.wav'); print('loudness before', I, 'gain', round(k, 2), 'after', lufs(OUTW), 'hardest limit', round(gm, 2), 'voice', s(VW, 3.9, 6.2))
