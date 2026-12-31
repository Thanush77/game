# The sound of cut 9: the voice and the music, nothing else. Andrew could not hear the words over the music in cut 8, and the made sound effects were bad
# twice; they are all gone. The music ("Pursuit", Scott Buckley, CC BY 4.0, unbroken from 51.80 s of the track) lies far under the voice (about 20 dB)
# and comes up only where nobody speaks.  ->  full9.wav   (NOMUSIC=1: full9n.wav)
import math, numpy as np, json, subprocess, wave, os
from scipy.signal import butter, sosfilt, lfilter, fftconvolve
from scipy.ndimage import minimum_filter1d, uniform_filter1d
SR = 48000; J = json.loads(subprocess.run(['python3', 'full9.py', 'times'], capture_output=True, text=True).stdout); END = J['end']; X = J['at']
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



NOM = os.environ.get('NOMUSIC') == '1'; OUTW = 'full9n.wav' if NOM else 'full9.wav'; OFF = J['off']; DUR = J['dur']; VOL = J['vo']; A = J['at']
# ---- the voice
PF = json.load(open('/home/claude/w/voice/pickf8.json')); V = np.zeros(n); talk = np.zeros(n); IV = []
for l, a in VOL:
    y = rd(PF['lines'][l]['file'], 1, "asetrate=24000*0.965,aresample=48000,atempo=%.4f,highpass=f=75,equalizer=f=150:t=q:w=1:g=1.5,equalizer=f=3600:t=q:w=1.1:g=3.5,equalizer=f=9500:t=q:w=1.5:g=2,acompressor=threshold=-24dB:ratio=3.5:attack=6:release=120:makeup=3" % (PF['tempo'] / .965))[:, 0]
    k = np.abs(y) > .02; y = y / np.sqrt(np.mean(y[k] ** 2)) * .17; q = int(a * SR); V[q:q + len(y)] += y[:n - q]; IV.append([a - .25, a + DUR[l] + .30])
R_ = np.zeros(n)
for d, g in ((.019, .20), (.031, .17), (.047, .13), (.071, .09), (.103, .06), (.149, .035)): z_ = int(d * SR); R_[z_:] += V[:-z_] * g
VW = np.tanh(np.stack([V + R_ * .26, V + np.roll(R_, 211) * .26], 1) * 1.08)
MG = [IV[0]]          # stretches of speaking: two lines close together count as one, so the music does not jump up between them
for a, b in IV[1:]:
    if a - MG[-1][1] < .5: MG[-1][1] = b
    else: MG.append([a, b])
for a, b in MG: talk[max(0, int(a * SR)):int(b * SR)] = 1
talk = uniform_filter1d(uniform_filter1d(talk, int(.45 * SR)), int(.2 * SR)); tq = np.arange(n) / SR
# ---- the music: a quiet bed under the voice
if not NOM:
    m = rd('/home/claude/w/snd2/music-pursuit.ogg')[int(OFF * SR):][:n]; M[:len(m)] = m; env = 10 * np.log10(uniform_filter1d((M ** 2).mean(1), int(.4 * SR)) + 1e-10)
    UNDER, GAP, FREE = -34.0, -30.0, -21.0          # dB: the music while someone speaks, in a breath between two lines, and where nobody speaks for long (the voice sits at about -15)
    OPEN = np.zeros(n)
    for a, b in ((0, .7), (3.5, 6.1), (27.3, 28.8), (41.7, 43.8), (98.2, END + 1)): OPEN[int(a * SR):int(b * SR)] = 1
    OPEN = uniform_filter1d(OPEN, int(.5 * SR)); base = GAP + (FREE - GAP) * OPEN; e2 = 10 * np.log10(uniform_filter1d((M ** 2).mean(1), int(2.0 * SR)) + 1e-10); dyn = np.clip(.4 * (e2 - np.median(e2[e2 > -40])), -3, 3)          # a little of the music's own rise and fall is kept
    g = np.clip(base + (UNDER - base) * talk + dyn - env, -34, 6); g = uniform_filter1d(g, int(.25 * SR)); M *= (10 ** (g / 20))[:, None]
    M *= np.interp(tq, [0, .02, 100.5, 104.7, END], [0, 1, 1, 0, 0])[:, None]
rms = lambda x: round(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9), 1); s = lambda T, a, b: rms(T[int(a * SR):int(b * SR)])
print('speaking', [(round(a, 1), round(b, 1)) for a, b in MG])
mx = M + VW * 1.1
def limit(mx):
    g = np.minimum(1, .80 / np.maximum(1e-6, np.abs(mx).max(1))); g = uniform_filter1d(minimum_filter1d(g, int(.010 * SR)), int(.010 * SR)); return np.clip(mx * g[:, None], -.84, .84), g.min()
def save(mx, name=None):
    name = name or OUTW; w = wave.open(name, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mx * 32767).astype('<i2').tobytes()); w.close()
def lufs(name): r = subprocess.run(['ffmpeg', '-hide_banner', '-i', name, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr; return float([l for l in r.split('\n') if ' I:' in l][-1].split()[1])
o, gm = limit(mx); save(o, 'tmp-' + OUTW); I = lufs('tmp-' + OUTW); k = 10 ** ((-14.0 - I) / 20); o, gm = limit(mx * k); save(o); os.remove('tmp-' + OUTW); print('loudness before', I, 'gain', round(k, 2), 'after', lufs(OUTW), 'hardest limit', round(gm, 2))
B = lambda x: sosfilt(butter(2, [300, 4000], 'band', fs=SR, output='sos'), x.mean(1)); vb = B(VW * 1.1); ob = B(M); out = []          # how far the voice stands above the music where the words live
for l, a in VOL: i, j = int(a * SR), int((a + DUR[l]) * SR); out.append('%s %+.0f' % (l, 10 * np.log10(np.mean(vb[i:j] ** 2) / (np.mean(ob[i:j] ** 2) + 1e-12))))
print('voice above the music, dB:', '  '.join(out))
st = lambda T, a, b: 20 * np.log10(np.sqrt(np.mean(T[int(a * SR):int(b * SR)] ** 2)) + 1e-9); print('per second, music / voice:', ' '.join('%d:%.0f/%.0f' % (a, st(M, a, a + 1), st(VW * 1.1, a, a + 1)) for a in range(0, int(END))))
