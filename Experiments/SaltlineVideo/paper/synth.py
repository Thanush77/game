# A small kit of edit sounds made from scratch (the way stock whooshes, risers and sub hits are made): used only where no public-domain recording measures well.
import numpy as np
SR = 48000
def _pink(n, seed):
    r = np.random.default_rng(seed); X = np.fft.rfft(r.standard_normal(n)); f = np.fft.rfftfreq(n, 1 / SR); X[1:] /= np.sqrt(f[1:]); X[0] = 0; x = np.fft.irfft(X, n); return x / (np.abs(x).max() + 1e-9)
def _sweepband(x, fc, octaves=1.0, win=1024, hop=128):          # a band of noise whose centre moves along fc (one value per sample)
    n = len(x); pad = win; xp = np.concatenate([np.zeros(pad), x, np.zeros(pad)]); w = np.hanning(win); out = np.zeros(len(xp)); nrm = np.zeros(len(xp)); f = np.fft.rfftfreq(win, 1 / SR) + 1e-6
    for i in range(0, len(xp) - win, hop):
        c = fc[min(n - 1, max(0, i + win // 2 - pad))]; g = np.exp(-.5 * (np.log2(f / c) / (octaves / 2.355)) ** 2); seg = np.fft.irfft(np.fft.rfft(xp[i:i + win] * w) * g, win) * w; out[i:i + win] += seg; nrm[i:i + win] += w * w
    return (out / (nrm + 1e-9))[pad:pad + n]
def _norm(x, pk=.9): return x / (np.abs(x).max() + 1e-9) * pk
def _fade(x, a=.004, b=.02): na, nb = int(a * SR), int(b * SR); x = x.copy(); x[:na] *= np.linspace(0, 1, na); x[-nb:] *= np.linspace(1, 0, nb); return x
def whoosh(dur=.55, f0=260, f1=2600, f2=520, peak=.48, seed=1, octaves=1.25):          # air passing: a band of noise that rises and falls in pitch under one smooth swell
    n = int(dur * SR); u = np.arange(n) / n; ua = np.clip(u / peak, 0, 1); ub = np.clip((u - peak) / (1 - peak), 0, 1); lf = np.where(u < peak, np.log(f0) + (np.log(f1) - np.log(f0)) * ua ** 1.3, np.log(f1) + (np.log(f2) - np.log(f1)) * ub ** .8); env = np.where(u < peak, ua ** 2.2, (1 - ub) ** 1.6)
    return _fade(_norm(_sweepband(_pink(n, seed), np.exp(lf), octaves) * env))
def riser(dur=1.3, seed=5):          # tension: noise and a tone climbing, swelling to the end, cut off at the hit
    n = int(dur * SR); u = np.arange(n) / n; nz = _sweepband(_pink(n, seed), 350 * (7000 / 350) ** (u ** 1.4), 1.6) * u ** 2.6; f = 160 * (900 / 160) ** (u ** 1.5); tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * u ** 3.0 * .22; trem = 1 - .25 * (.5 + .5 * np.sin(2 * np.pi * np.cumsum(6 + 22 * u ** 2) / SR)) * u
    return _fade(_norm((nz / (np.abs(nz).max() + 1e-9) + tone) * trem), .01, .012)
def _band(n, lo, hi, seed):          # noise kept between two frequencies
    r = np.random.default_rng(seed); X = np.fft.rfft(r.standard_normal(n)); f = np.fft.rfftfreq(n, 1 / SR); X *= (1 / (1 + (lo / (f + 1e-6)) ** 6)) * (1 / (1 + (f / hi) ** 6)); x = np.fft.irfft(X, n); return x / (np.abs(x).max() + 1e-9)
def boom(dur=2.0, seed=9):          # the big hit, built to be heard on a phone speaker too: a short sub drop (for headphones), a drum-like body in the low mids, a slam of noise, and a darker tail
    n = int(dur * SR); t = np.arange(n) / SR; att = np.minimum(1, t / .003)
    f = 40 + 45 * np.exp(-t / .08); sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .30)
    f2 = 175 + 210 * np.exp(-t / .03); body = np.tanh(3.0 * (np.sin(2 * np.pi * np.cumsum(f2) / SR) + .7 * np.sin(2 * np.pi * np.cumsum(f2 * 1.5) / SR))) * np.exp(-t / .30)          # driven hard: overtones up to about 1.5 kHz
    slam = _band(n, 320, 4200, seed) * np.exp(-t / .12); tail = _band(n, 260, 2400, seed + 1) * np.exp(-t / .55) * np.minimum(1, t / .012)
    return _fade(np.tanh(1.3 * (.36 * sub + .55 * body + 1.0 * slam + .50 * tail) * att) * .92, .001, .25)
def pop(f0=430, f1=1250, dur=.11, tau=.024):          # a bubble pop: a very short tone that jumps up in pitch
    n = int(dur * SR); t = np.arange(n) / SR; u = t / dur; f = f0 + (f1 - f0) * u ** .45; ph = 2 * np.pi * np.cumsum(f) / SR; return _fade(_norm((np.sin(ph) + .18 * np.sin(2 * ph)) * np.exp(-t / tau) * np.minimum(1, t / .0015)), .0005, .01)
def ding(f=1568.0, dur=1.3):          # a small bell
    n = int(dur * SR); t = np.arange(n) / SR; x = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / tau) for r, a, tau in ((1, 1.0, .42), (2.0, .32, .26), (2.76, .26, .18), (5.4, .14, .09), (8.93, .06, .05))); r = np.random.default_rng(3).standard_normal(n) * np.exp(-t / .003) * .25; return _fade(_norm((x + r) * np.minimum(1, t / .001)), .0005, .15)
def thud(dur=.30, seed=4):          # a stamp coming down on paper: a knock and a short slap, in the range a phone can play
    n = int(dur * SR); t = np.arange(n) / SR; f = 240 + 320 * np.exp(-t / .012); body = np.tanh(2.4 * np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.exp(-t / .040); slap = _band(n, 450, 5200, seed) * np.exp(-t / .040)
    return _fade(np.tanh(1.2 * (.45 * body + 1.25 * slap)) * .9, .0005, .05)
def tick(seed=2):          # one key being pressed
    n = int(.035 * SR); t = np.arange(n) / SR; r = np.random.default_rng(seed); X = np.fft.rfft(r.standard_normal(n)); fq = np.fft.rfftfreq(n, 1 / SR); x = np.fft.irfft(X * np.exp(-.5 * (np.log2((fq + 1) / 3200) / .7) ** 2), n); return _fade(_norm(x * np.exp(-t / .006)), .0003, .006)
if __name__ == '__main__':
    import wave, sys
    for name, x in (('whoosh', whoosh()), ('riser', riser()), ('boom', boom()), ('pop', pop()), ('ding', ding()), ('thud', thud()), ('tick', tick())):
        e = np.abs(x); print(name, round(len(x) / SR, 2), 's, peak at', round(np.argmax(e) / len(x), 2))
