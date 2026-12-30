# The film's sound, made again from zero for full4.py: a quiet opening with a heartbeat, the game on Legionnaire's bars, the story on Titan
# (the film's seconds are Titan's own minus D, so its bars fall on the cuts and its last blow on the end), hits and air of our own, real
# sounds (OpenGameArt, CC0), the voice on top.  ->  full4.wav
import math, numpy as np, json, subprocess, wave, os
from scipy.signal import butter, sosfilt, lfilter, fftconvolve
from scipy.ndimage import minimum_filter1d, uniform_filter1d
SR = 48000; J = json.loads(subprocess.run(['python3', 'full4.py', 'times'], capture_output=True, text=True).stdout); END = J['end']; X = J['at']; P = J['P']; LB = J['LB']; D = J['D']
n = int(SR * (END + .02)); M = np.zeros((n, 2)); F = np.zeros((n, 2)); rng = np.random.default_rng(5); Bk = lambda k: LB + P * k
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

# ---- 1. the opening: no music. Glass, then a low room and a heartbeat, a blow on each "not"
put(F, 0.0, fade(riser(.22, .5), .01, .01)); put(F, .2, glass(.9)); put(F, .2, boom(1.6, 120, 26, 2.6)); put(F, .2, fx('100-cc0-metal--metal_slam_01', .5, .6, big))
q = np.arange(int(SR * 14.2)) / SR; dr = (np.sin(2 * np.pi * 41.2 * q) + .7 * np.sin(2 * np.pi * 55.3 * q + 1) + .5 * np.sin(2 * np.pi * 82.1 * q + 2)) * (.6 + .4 * np.sin(q * .9)) * .05 + bp(rng.standard_normal(len(q)), 120, 900) * .012 * (.5 + .5 * np.sin(q * .6 + 1))
put(F, 1.5, fade(np.stack([dr, np.roll(dr, 700)], 1), 1.6, .12), .6)
for t in np.arange(2.0, 15.3, 1.1): put(F, t, heart(.26 + .008 * t))
for t in (X['hB'], X['hC'], X['hD']): put(F, t - .22, whoosh(.3, .5, 500, 4000)); put(F, t, boom(.9, 100, 30, 1.6)); put(F, t, fx('100-cc0-metal--metal_hit_02', .2, .7, big))
put(F, X['X9'] + .7, whoosh(2.4, .42, 180, 1500)); put(F, X['X9'] + 2.0, boom(1.0)); put(F, X['k1'] + 1.75, riser(1.28, .62)); put(F, X['k1'], boom(.5, 70, 30, 1.0))
# ---- 2. the game: Legionnaire, from its first blow, its bars on the cuts
le = rd('/home/claude/w/snd/music-legionnaire.ogg'); a0 = 1.38 - .04; L = seg(le, a0, a0 + (Bk(9) - LB) + .07); L = fade(L, .004, .05); put(M, LB - .04, L, 1.5); put(M, Bk(9) + .02, tail(seg(le, a0 + (Bk(9) - LB) - .5, a0 + (Bk(9) - LB) + .05), 2.2, .8))
cuts = [a for nm, a, b, k in J['seg'] if nm[0] == 'g' and nm[1:].isdigit()]
for a in cuts:
    onbar = abs((a - LB) / P - round((a - LB) / P)) < .01; put(F, a - .17, whoosh(.3, .30 if onbar else .2, 600, 5000), 1, rng.uniform(-.4, .4))
    if onbar: put(F, a, boom(.55, 90, 32, 1.2))
put(F, Bk(4), boom(1.7, 110, 24, 3.0)); put(F, Bk(4), fx('100-cc0-metal--metal_slam_01', .6, .55, big)); put(F, Bk(4) - 1.1, riser(1.1, .4)); put(F, Bk(9), boom(1.6, 110, 24, 3.0)); put(F, Bk(9) - .9, riser(.9, .45))
en = engine(8.4, [70, 120, 160, 150, 190, 170, 200, 175, 160], .050); put(F, LB, fade(en, .3, .6)); en = engine(11.2, [150, 190, 210, 180, 220, 200, 230, 190, 150], .045); put(F, Bk(5), fade(en, .2, .5))
# ---- 3. the story: Titan, the film's second = its own - D
ti = rd('/home/claude/w/snd/music-titan.ogg'); t0 = 43.4; T = seg(ti, t0 + D, min(len(ti) / SR, END + D)); T = fade(T, 2.2, 1.5)
gt = np.interp(t0 + np.arange(len(T)) / SR, [43.4, 47, 62, 75.5, 83, 98, 105.5, 114.3, 115.2, 118.6, 118.99, 123.9, 127.5, 131.7, 139.9, 143.7, 143.76, END], [1.3, 1.3, 1.25, 1.0, .82, .62, .58, .56, .34, .34, 1.3, 1.2, .85, 1.05, .8, .8, 1.25, 1.2]); put(M, t0, T * gt[:, None])
for s_, k in (('X1', .9), ('X2', .8), ('X7', 1.0), ('X5', .8), ('X6', .7), ('heat', .6), ('X11', .7), ('X4', .7), ('X13', .7), ('crazy', .8), ('trust', .9), ('how', 1.3), ('rules', .7), ('first', 1.0), ('ask', .9)): put(F, X[s_], boom(k))
for s_ in ('X3', 'X5', 'X6', 'heat', 'X4', 'X13'): put(F, X[s_] + .15, fx('100-cc0-metal--metal_hit_02', .13, .9))
put(F, X['k2'] + .25, boom(.6, 70, 30, 1.2))
# the phone burns, sticks, dies
put(F, X['X1'], riser(3.7, .2)); put(F, X['X1'] + 1.6, fx('80-cc0-rpg-sfx-spell_fire_03', .38, .6)); put(F, X['X2'] + .3, fx('80-cc0-rpg-sfx-spell_fire_01', .42, .7))
for t in (1.75, 2.0, 2.2, 2.42): put(F, X['X2'] + t * 1.02, fx('100-cc0-metal--metal_hit_02', .15, 1.4))
put(F, X['X2'] + 3.12, boom(1.2)); put(F, X['X2'] + 3.12, fx('100-cc0-metal--metal_slam_01', .32, .6, big)); put(F, X['rules'] - .2, whoosh(.5, .4))
# the name; the world of lights
put(F, X['X7'] - .1, whoosh(2.6, .30, 300, 4200)); put(F, X['X7'] + 2.55, fx('rpg-sound-pack-metal-ringing', .17, .7)); k3 = 7.5 / 8.2
put(F, X['X3'] + .4 * k3, riser(3.2 * k3, .2)); put(F, X['X3'] + 4.2 * k3, whoosh(1.2, .5, 250, 2600)); put(F, X['X3'] + 5.5 * k3, boom(.9)); put(F, X['how'] - 1.0, riser(1.0, .35)); put(F, X['trust'] - .25, whoosh(.4, .4))
# the proof
put(F, X['X5'] + .4, fx('80-cc0-rpg-sfx-spell_fire_05', .28, .7)); put(F, X['X5'] + 1.9, whoosh(1.1, .45)); put(F, X['X5'] + 4.3, whoosh(1.2, .32, 200, 1500)); put(F, X['X6'] + .2, whoosh(4.3, .2, 300, 1200)); put(F, X['X6'] + 4.3, whoosh(1.3, .4, 1800, 300))
put(F, X['heat'] + 1.5, boom(.9)); put(F, X['heat'] + 1.5, fx('80-cc0-rpg-sfx-spell_fire_03', .3, .7), 1, -.5); put(F, X['heat'] + 3.3, boom(.9)); put(F, X['heat'] + 3.3, fx('80-cc0-rpg-sfx-item_gem_02', .22, .6, big), 1, .5); put(F, X['heat'] + 3.15, whoosh(.5, .4, 3000, 600), 1, .5)
e2 = engine(2.6, [150, 170, 190, 170], .10); put(F, X['X11'], fade(e2, .1, 1.4)); put(F, X['X11'] + .85, whoosh(2.1, .7, 220, 1900)); put(F, X['X11'] + 2.9, boom(1.0)); se = bp(rng.standard_normal(int(SR * 5.2)), 180, 2400) * (.5 + .5 * np.sin(np.arange(int(SR * 5.2)) / SR * 1.3)) * .03; put(F, X['X11'], fade(se, .5, .5))
k4 = 6.75 / 9.0
for i in range(28): put(F, X['X4'] + (1.95 + i * .056) * k4, fx('80-cc0-rpg-sfx-item_gem_0%d' % (1 + i % 4), .07, .9 + i * .012), 1, (-.5 + i / 28) * .8)
put(F, X['X4'] + 4.75 * k4, fx('100-cc0-metal--metal_slam_01', .5, .7, big)); put(F, X['X4'] + 5.0 * k4, fx('100-cc0-metal--lock_open_01', .42, .8)); put(F, X['X4'] + 5.0 * k4, boom(.8))
# three machines go into the phone
for k, t in enumerate((.62, 1.28, 1.92)): t = t / 1.022; put(F, X['X13'] + t - .05, whoosh(.62, .7, 300, 3600)); put(F, X['X13'] + t + .52, boom(.8 + .15 * k)); put(F, X['X13'] + t + .05, fx('100-cc0-metal--metal_slam_01', .2, .9 + .1 * k, big)); put(F, X['X13'] + t + .52, fx('80-cc0-rpg-sfx-spell_fire_05', .16, 1.2))
put(F, X['X13'] + 2.2, fx('100-cc0-metal--lock_open_01', .32, 1.1))
# ---- 4. the car comes out of the glass, on Titan's hardest blow
TB = X['X10'] + 1.0; put(F, TB - 2.5, riser(2.5, .6)); put(F, TB, boom(1.5, 120, 24, 3.2)); put(F, TB, fx('100-cc0-metal--metal_slam_01', .7, .6, big)); put(F, TB, glass(.95, 2.2, 240))
for k in range(40): t = abs(rng.normal(0, .5)); nm, sp = (('100-cc0-metal--metal_hit_02', 1.9), ('80-cc0-rpg-sfx-item_gem_01', 1.0), ('80-cc0-rpg-sfx-item_gem_03', .8), ('80-cc0-rpg-sfx-stones_03', 1.5))[k % 4]; put(F, TB + t, fx(nm, .08 + .13 * math.exp(-t * 2), sp * rng.uniform(1.3, 2.4)), 1, rng.uniform(-.8, .8))
en = engine(5.0, [70, 150, 235, 210, 120, 70, 52, 48], .19); put(F, TB - .05, en * np.interp(np.arange(len(en)) / SR, [0, .12, 1.3, 2.6, 5.0], [0, 1, .95, .45, .0]))
q = np.arange(int(SR * 1.5)) / SR; sk = sum(np.sin(2 * np.pi * np.cumsum(f * (1 + .02 * np.sin(q * 31 + f))) / SR) for f in (870, 1115, 1390)) * np.sin(np.pi * np.minimum(1, q / 1.5)) ** .7 * .028 + bp(rng.standard_normal(len(q)), 700, 2600) * np.sin(np.pi * q / 1.5) * .085; put(F, TB + 1.17, sk); put(F, TB + 1.17, boom(1.0, 80, 34, .8))
put(F, X['first'] - .25, whoosh(.45, .45)); put(F, X['next'], boom(1.1, 100, 26, 2.4)); put(F, X['X12'] - 2.6, riser(2.6, .5))
# ---- 5. what comes next grows out of the phone; the question; the end
z = X['X12']; put(F, z, boom(1.3))
for i in range(26): put(F, z + .15 + i * .045, fx('80-cc0-rpg-sfx-stones_0%d' % (1 + i % 4), .05 + .04 * (i < 14), 1.1 + .02 * i), 1, (-.6 + i / 26 * 1.2))
put(F, z + 1.35, boom(.9)); put(F, z + 3.3, whoosh(.6, .55, 300, 2600)); put(F, z + 3.75, boom(1.5, 100, 24, 2.6)); put(F, z + 3.8, fx('80-cc0-rpg-sfx-stones_03', .42, .45, big)); put(F, z + 4.4, fx('rpg-sound-pack-metal-ringing', .2, .45))
put(F, X['end'] - 2.4, riser(2.4, .55)); put(F, X['end'], boom(1.8, 120, 24, 3.4)); put(F, X['end'], fx('100-cc0-metal--metal_slam_01', .6, .5, big))

# ---- the voice: a little deeper, close, in a small room
PF = json.load(open('/home/claude/w/voice/pickf.json')); V = np.zeros(n); miss = []
for l, a in J['vo']:
    if l not in PF: miss.append(l); continue
    y = rd(PF[l]['file'], 1, "rubberband=pitch=0.925:tempo=0.97:formant=shifted,highpass=f=70,equalizer=f=140:t=q:w=1:g=3.5,equalizer=f=3600:t=q:w=1.1:g=3,acompressor=threshold=-24dB:ratio=3.5:attack=6:release=120:makeup=4")[:, 0]
    k = np.abs(y) > .02; y = y / np.sqrt(np.mean(y[k] ** 2)) * .17; q = int(a * SR); V[q:q + len(y)] += y[:n - q]
R_ = np.zeros(n)
for d, g in ((.019, .20), (.031, .17), (.047, .13), (.071, .09), (.103, .06), (.149, .035)): z_ = int(d * SR); R_[z_:] += V[:-z_] * g
VW = np.tanh(np.stack([V + R_ * .5, V + np.roll(R_, 211) * .5], 1) * 1.05)
act = lfilter([1 - .9997], [1, -.9997], (np.abs(V) > .012).astype(float)); act = np.minimum(1, act * 4); act = np.maximum(act, np.roll(act, -int(.12 * SR)))
rms = lambda x: round(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9), 1); s = lambda T, a, b: rms(T[int(a * SR):int(b * SR)])
print('music', {k: s(M, v, v + 1.5) for k, v in X.items() if k[0] != 'g' or k in ('g0', 'g7', 'g12')}); print('ours ', {k: s(F, v, v + 1.5) for k, v in X.items() if k[0] != 'g' or k in ('g0', 'g7', 'g12')}); print('lines not there yet:', miss)
mx = (M * (1 - .72 * act)[:, None] + F * (1 - .45 * act)[:, None] * .9) * .70 + VW * 1.08
def limit(mx):
    g = np.minimum(1, .93 / np.maximum(1e-6, np.abs(mx).max(1))); g = uniform_filter1d(minimum_filter1d(g, int(.010 * SR)), int(.010 * SR)); return np.clip(mx * g[:, None], -.98, .98), g.min()
def save(mx, name='full4.wav'): w = wave.open(name, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mx * 32767).astype('<i2').tobytes()); w.close()
def lufs(name): r = subprocess.run(['ffmpeg', '-hide_banner', '-i', name, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr; return float([l for l in r.split('\n') if ' I:' in l][-1].split()[1])
o, gm = limit(mx); save(o, 'tmp-full4.wav'); I = lufs('tmp-full4.wav'); k = 10 ** ((-14.0 - I) / 20); o, gm = limit(mx * k); save(o); os.remove('tmp-full4.wav'); print('loudness before', I, 'gain', round(k, 2), 'after', lufs('full4.wav'), 'hardest limit', round(gm, 2), 'voice', s(VW, 2.3, 5.5))
