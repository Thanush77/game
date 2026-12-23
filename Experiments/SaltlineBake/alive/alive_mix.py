"""The place's sound, 40 s of driving, mixed offline: alive_sound.c is Alive.swift's sound, line for line. Writes a wav, prints levels."""
import ctypes, sys, wave, numpy as np
from pathlib import Path
H = Path(__file__).resolve().parent; import subprocess; so = '/tmp/alive_sound.so'
subprocess.run(['gcc', '-O2', '-shared', '-fPIC', str(H / 'alive_sound.c'), '-lm', '-o', so], check=True); lib = ctypes.CDLL(so); P = ctypes.POINTER(ctypes.c_float)
SR = 24000; N = 256; st = np.zeros(128, np.float32); seed = ctypes.c_uint32(0x1F3D5B79); want = np.zeros(16, np.float32); st[60] = 1; st[72] = 3; st[84] = 4; st[20] = 0.3; st[21] = 0.75; st[22] = st[23] = 0.6
out = []; tl = []
def put(sec, **k):
    names = dict(speed=0, shore=1, sea=2, gust=3, forest=4, rail=5, railpan=6, car=7, carpan=8, pitch=9, vol=11, gravel=12, polepan=13)
    for _ in range(int(sec * SR / N)):
        t = len(out) * N / SR
        for a, v in k.items(): want[names[a]] = v(t) if callable(v) else v
        if want[0] > 5 and int(t * want[0] / 45) != int((t + N / SR) * want[0] / 45): want[10] += 1
        l = np.zeros(N, np.float32); r = np.zeros(N, np.float32)
        lib.alive_block(want.ctypes.data_as(P), st.ctypes.data_as(P), ctypes.byref(seed), ctypes.c_float(SR), l.ctypes.data_as(P), r.ctypes.data_as(P), N); out.append(np.stack([l, r], 1))
gust = lambda t: float(np.clip(0.5 + 0.28 * np.sin(0.42 * t) + 0.22 * np.sin(0.97 * t + 1.7), 0, 1))
sec = {}
def part(name, s, **k): a = len(out); put(s, **k); sec[name] = np.concatenate(out[a:])
part('standing, shore 30 m', 24, speed=0, shore=30, sea=-1, gust=gust, forest=0.8, rail=0, vol=1, pitch=1, polepan=-1)
part('90 km/h', 12, speed=25, rail=1, railpan=-0.6)
part('another car passes', 6, car=lambda t: float(0.8 / (1 + ((t - 39) * 50 / 6) ** 2) ** 0.5), carpan=lambda t: -1.0 if t > 39 else -0.3, pitch=lambda t: 1.12 if t < 39 else 0.88)
part('on the shoulder', 5, car=0, gravel=1)
part('200 km/h', 6, gravel=0, speed=55)
a = np.concatenate(out); assert np.isfinite(a).all()
db = lambda v: 20 * np.log10(max(1e-9, v))
for k, v in sec.items():
    m = v.mean(1); f = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2; hz = np.fft.rfftfreq(len(m), 1 / SR); b = [f[(hz >= lo) & (hz < hi)].sum() / f.sum() for lo, hi in ((20, 200), (200, 1000), (1000, 4000), (4000, 16000))]
    print('%-24s rms %6.1f dB  peak %6.1f dB  L-R %5.1f dB  bands<200/1k/4k/16k %s' % (k, db(np.sqrt((v ** 2).mean())), db(np.abs(v).max()), db(np.sqrt((v[:, 0] ** 2).mean())) - db(np.sqrt((v[:, 1] ** 2).mean())), ' '.join('%.2f' % q for q in b)))
print('clipped samples', int((np.abs(a) > 0.98).sum()), 'of', len(a))
w = wave.open(sys.argv[1] if len(sys.argv) > 1 else '/tmp/alive.wav', 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32000).astype(np.int16).tobytes()); w.close()
