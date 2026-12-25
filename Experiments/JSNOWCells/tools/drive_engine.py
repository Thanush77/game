"""The engine alone, as the phone makes it (DriveBaked and DriveVoice, drive_sound.py), held at a speed and run through the gears: how loud each order of the crank is, where the sound lies,
what gas does to it, what the seat does to it, whether a loop can be heard going round, whether anything clicks.
  python3 drive_engine.py sound.bin [folder for WAVs]          before (-engine-old) beside now"""
import math, pathlib, sys, wave
import numpy as np
import drive_sound as ds
from drive_port import Car, Thumb
SR = 48000; db = lambda x: 20 * math.log10(max(1e-9, x))
def voice(old, inside=0.0, only=True): v = ds.Voice(inside=inside); v.w[23] = 0 if old else 1; v.w[20] = 1 if only else 0; return v
def held(rpm, load, inside, old, secs=6.0):
    v = voice(old, inside); w = v.w; w[0] = rpm; w[1] = load; w[2] = rpm / 7700 * 70; w[5] = 1; w[4] = 0.3
    for _ in range(int(secs * 120) + 60): v.block()
    return np.concatenate(v.out)[60 * ds.N:]
def weigh(f): f2 = np.maximum(f, 1.0) ** 2; return 1.2589 * 12194 ** 2 * f2 * f2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
def spectrum(m, n=16384):
    k = (len(m) - n) // (n // 2) + 1; W = np.hanning(n); P = sum(np.abs(np.fft.rfft(m[i * n // 2:i * n // 2 + n] * W)) ** 2 for i in range(k)) / k; return np.fft.rfftfreq(n, 1 / SR), P / (W ** 2).sum() / n * 2
def look(a, rpm):
    m = a.mean(1); f, P = spectrum(m); e = P * weigh(f) ** 2; hz = rpm / 60; o = {}
    for k in (0.5, 1, 1.5, 3, 4.5, 6, 7.5, 9, 12, 15): b = abs(f - k * hz) < max(0.03 * k * hz, 7); o[k] = 10 * math.log10(P[b].sum() + 1e-12)
    top = o[3]; tone = sum(P[abs(f - k * 0.5 * hz) < max(0.004 * k * hz, 5)].sum() for k in range(1, 60)); t = P[(f > 30)].sum()
    # a loop going round: the sound beside itself 0.3 to 3 s later, the best match of all whole cycles beside the usual one (a loop: one stands far out)
    x = m[:SR * 5]; X = np.fft.rfft(x, 2 * len(x)); c = np.fft.irfft(np.abs(X) ** 2)[:len(x)]; c = c / c[0] * len(x) / (len(x) - np.arange(len(x))); w = int(120 / rpm * SR); z = np.abs(c[int(0.3 * SR):int(3 * SR)]); z = z[:len(z) // w * w].reshape(-1, w).max(1); again = z.max(); med = np.median(z)
    return dict(loud=10 * math.log10(e.sum()), centre=(f * P).sum() / P.sum(), eara=(f * e).sum() / e.sum(), o={k: v - top for k, v in o.items()}, hi=100 * P[f > 1000].sum() / t, vhi=100 * P[f > 3000].sum() / t, again=again, usual=med)
def drive(old, inside=0.0, only=False):
    """idling, full gas through the gears, let go at high revs, the brakes, half gas"""
    v = voice(old, inside, only); c = Car(0, help=0.0); g = c.gear; log = []
    for i in range(120 * 22):
        t = i / 120; th = 1.0 if 2 < t < 10 else (0.0 if t < 17 else 0.45); br = 1.0 if 13 < t < 15.5 else 0.0; g = c.gear; c.road(parked=t < 2); c.go(th, br, 0); v.car(c, th, br, g); v.w[23] = 0 if old else 1; v.w[17] = inside; v.block(); log.append((t, c.rpm, c.gear, c.pull))
    return np.concatenate(v.out), np.array(log)
def clicks(a): m = a.mean(1); d = np.diff(m, 2); w = 480; q = d[:len(d) // w * w].reshape(-1, w); l = np.sqrt((q ** 2).mean(1)); near = np.maximum(np.convolve(l, np.ones(5) / 5, 'same'), 1e-4); return float((np.abs(q).max(1) / near).max())
def save(p, a): w = wave.open(str(p), 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()
def gears(a, log):
    """the changes up at full gas: how far the engine drops and for how long (ms under 3 dB below what it was); the lift: how far down after a quarter of a second"""
    m = a.mean(1); n = 240; e = 10 * np.log10((m[:len(m) // n * n].reshape(-1, n) ** 2).mean(1) + 1e-12); e = np.convolve(e, np.ones(3) / 3, 'same'); out = []
    for i in range(2, len(log)):
        if log[i, 2] > log[i - 1, 2] and log[i - 2, 3] > 0.8: k = int(log[i, 0] * 200); b = e[k - 24:k - 2].mean(); q = e[k:k + 40]; out.append((q.min() - b, (q < b - 3).sum() * 5, e[k + 40:k + 60].mean() - b))
    k = int(10.0 * 200); return np.mean(out, 0), e[k + 50:k + 90].mean() - e[k - 60:k - 5].mean()
if __name__ == '__main__':
    ds.use(sys.argv[1]); folder = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None; folder and folder.mkdir(parents=True, exist_ok=True); two = 'want[23]' in ds.dp.SWIFT.read_text()
    print('%-28s %7s %7s %6s %6s %6s | orders against 3: %s | %s' % ('', 'dB(A)', 'centre', 'by ear', '>1k %', '>3k %', ' '.join('%5s' % k for k in (0.5, 1, 1.5, 4.5, 6, 7.5, 9, 12, 15)), 'again usual'))
    for inside in (0.0, 1.0):
        for rpm in (3000, 4000, 6000, 7500, 8500):
            for load in (1.0, 0.35, 0.0):
                for old in ((True, False) if two else (True,)):
                    a = held(rpm, load, inside, old); q = look(a, rpm); print('%-5s %5d gas %.2f %-6s %7.1f %7.0f %6.0f %6.1f %6.1f | %17s %s | %5.2f %5.2f' % ('seat' if inside else 'out', rpm, load, 'before' if old else 'now', q['loud'], q['centre'], q['eara'], q['hi'], q['vhi'], '', ' '.join('%5.1f' % q['o'][k] for k in (0.5, 1, 1.5, 4.5, 6, 7.5, 9, 12, 15)), q['again'], q['usual']))
                    if folder: save(folder / ('held-%d-gas%02d-%s-%s.wav' % (rpm, load * 100, 'seat' if inside else 'out', 'before' if old else 'now')), a[:SR * 4])
    for inside in (0.0, 1.0):
        for old in ((True, False) if two else (True,)):
            a, log = drive(old, inside); (g, l) = gears(a, log); print('drive', 'seat' if inside else 'out', 'before' if old else 'now', 'change up: %.1f dB, %.0f ms, after it %+.1f; lift %.1f dB;' % (*g, l), 'click %.1f' % clicks(a), 'peak %.2f' % np.abs(a).max(), 'step %.2f' % np.abs(np.diff(a.mean(1))).max())
            if folder: save(folder / ('drive-%s-%s.wav' % ('seat' if inside else 'out', 'before' if old else 'now')), a)
