"""SALTLINE's car sound on this computer: the phone's own DriveVoice (Sources/Drive.swift, made into C++ by swift_cc.py), driven by the phone's own car.
Writes a WAV of each scene, prints loudness, peaks, clicks and where the sound lies; ends with an error when something is out of its limits.
  python3 drive_sound.py [folder] [sound.bin] [inside]     with SaltlineBake/sound/bake.py's file: the sound since 25 December (without it, or -old-sound: the voice made on the spot); inside: from the seat"""
import ctypes as C, math, pathlib, random, re, sys, time, wave
import numpy as np
from swift_cc import classes, build
import drive_port as dp
from drive_port import Car, Thumb
SR = 48000; N = 400; P = C.POINTER(C.c_float)          # one block a 120th of a second
def lib(swift=None):
    s = pathlib.Path(swift or dp.SWIFT).read_text(); new = 'final class DriveBaked ' in s
    c = classes(s, ['DriveVoice', 'DriveBaked'] if new else ['DriveVoice']) + '\nextern "C" void voice(float *w, float *s, uint32_t *d, float sr, float *l, float *r, int n%s\n' % (', float *g, int have) { DriveVoice::block(w, s, d, sr, l, r, n, g, have); }' if new else ', float *, int) { DriveVoice::block(w, s, d, sr, l, r, n); }')
    if new: c += 'extern "C" void baked(float *w, float *o, uint32_t *d, const float *t, float sr, float *g, int n) { DriveBaked::block(w, o, d, t, (const int16_t *)(t + 1024), sr, g, n); }\n'
    L = C.CDLL(build(c, 'voice')); U = C.POINTER(C.c_uint32); L.voice.argtypes = [P, P, U, C.c_float, P, P, C.c_int, P, C.c_int]
    if new: L.baked.argtypes = [P, P, U, P, C.c_float, P, C.c_int]
    return L
BANK = None          # sound.bin as floats (use()); None: the voice made on the spot, as with -old-sound
def use(path):
    global BANK
    BANK = None if path is None else np.frombuffer(pathlib.Path(path).read_bytes() + bytes(64), np.float32).copy()
class Voice:
    def __init__(s, sr=SR, inside=0.0, swift=None): s.L = lib(swift); s.w = np.zeros(24, np.float32); s.w[0] = 900; s.w[17] = inside; s.s = np.zeros(12800, np.float32); s.o = np.zeros(256, np.float32); s.d = C.c_uint32(0x2545F491); s.sr = sr; s.out = []; s.pop = 77; s.gear = 0; s.dice = random.Random(5)
    def block(s, n=N):
        l = np.zeros(n, np.float32); r = np.zeros(n, np.float32); g = np.zeros(3 * n, np.float32); q = lambda a: a.ctypes.data_as(P)
        if BANK is not None: s.L.baked(q(s.w), q(s.o), C.byref(s.d), q(BANK), s.sr, q(g), n)
        s.L.voice(q(s.w), q(s.s), C.byref(s.d), s.sr, q(l), q(r), n, q(g), int(BANK is not None)); s.out.append(np.stack([l, r], 1))
    def car(s, c, th, br, gear0, wet=0.3, hit=0.0, bump=0.0):
        """what DriveMode hands over once a frame (keep level with it)"""
        w = s.w; sp = math.hypot(c.u, c.v); cut = 0.12 if c.shiftT > 0 else 1
        w[0] = c.rpm; w[1] = c.pull; w[2] = sp; w[3] = squeal(c, sp); w[4] = wet; w[5] = 1; w[7] = c.scrape; w[8] = c.railSide; w[9] = abs(c.u) / 0.345 / 6.2832 * 3.65; w[10] = c.absOn; w[14] = br * min(1, sp / 4); w[16] = 0.85; w[18] = 9.0; w[19] = 3.6
        if c.gear != gear0: w[15] = 0.7
        if c.gear > gear0 and c.rpm > 5800 and th > 0.6: w[6] = 0.8
        elif c.gear < gear0 and c.rpm > 4200: w[6] = 0.45
        elif th < 0.05 and c.rpm > 4600 and c.u > 4 and s.dice.random() < 5 / 120 * min(1, (c.rpm - 4600) / 1500): w[6] = 0.45 + 0.35 * s.dice.random()
        if hit > 0: w[12] = hit
        if bump > 0: w[13] = bump
def squeal(c, sp):
    spin = min(1, c.wheelSlip) * max(0, 1 - sp / 22); side = abs(c.ay) / 9.81; edge = max(0, min(1, (side - 0.9) / 0.35)) * 0.7 * min(1, sp / 12); return max(min(1, c.slide), spin, edge, 0.5 if c.absOn and sp > 4 else 0)
def scenes(only=None):
    def play(c, secs, th, br, st, v, rail=None):
        h = Thumb(); last = 0
        for i in range(int(secs * 120)):
            g = c.gear; t = i / 120; a = th(t, c) if callable(th) else th; b = br(t, c) if callable(br) else br; q = st(t) if callable(st) else st; c.go(a, b, h(q, c.u)); hit = c.hit if c.hit > last + 0.1 else 0; last = c.hit; v.car(c, a, b, g, hit=hit); v.block()
    hold = lambda k: lambda t, c: max(0, min(1, (k / 3.6 - c.u) * 0.4 + 0.12))
    def standing(v): play(Car(0), 6, 0, 0, 0, v)
    def flat_out(v): play(Car(0), 11, 1, 0, 0, v)
    def lift(v): play(Car(170), 6, 0, 0, 0, v)
    def brakes(v): play(Car(200), 4.5, 0, 1, 0, v)
    def cruise(v): play(Car(120), 6, hold(120), 0, 0, v)
    def fast(v): play(Car(230), 6, hold(230), 0, 0, v)
    def corner(v): play(Car(110), 6, hold(110), 0, lambda t: 1 if t % 3 < 1.6 else (-1 if t % 3 < 2.6 else 0), v)
    def rail(v): c = Car(110, yaw=math.radians(12)); c.rail(4.0); play(c, 5, 0.5, 0, lambda t: 1 if t < 3 else (-1 if t < 3.3 else 0), v)
    def taps(v): play(Car(120), 8, lambda t, c: float(t % 1.0 < 0.5), 0, 0, v)
    def at_line(v):
        c = Car(0); g = c.gear
        for i in range(720): t = i / 120; q = 1.0 if 1 < t < 1.6 or 2.4 < t < 4 else 0.0; c.road(parked=True); c.L.car_revs(c.c, q); c.go(0, 1, 0); v.car(c, 0, 0, g); v.block()
    def example(v):
        """the 20 seconds the reports compare: idling, full gas through the gears, the brakes, a bend on the tyres' limit"""
        c = Car(0, help=0.0); c.L.car_help(c.c, 0.35, 0.6, 1.0); h = Thumb(help=0.0); g = c.gear; v.log = []
        for i in range(2400):
            t = i / 120; gas = 1.0 if 2.5 < t < 11.0 else (max(0.0, min(1.0, (112 / 3.6 - c.u) * 0.5 + 0.35)) if t > 13.6 else 0.0); br = 1.0 if 11.15 < t and c.u > 112 / 3.6 and t < 13.6 else 0.0; c.road(parked=t < 2.5)
            side = 1.0 if 13.9 < t < 17.2 else (-1.0 if 17.2 < t < 19.3 else 0.0); g = c.gear; c.go(gas, br, h(side, c.u)); v.car(c, gas, br, g); v.block(); v.log.append((t, c.rpm, c.gear, c.u * 3.6, c.slide, c.pull, c.ay / 9.81))
    if only == 'example': return dict(example=example)
    return dict(standing=standing, at_line=at_line, flat_out=flat_out, lift=lift, brakes=brakes, cruise_120=cruise, fast_230=fast, corner=corner, rail=rail, gas_taps=taps)
db = lambda x: 20 * math.log10(max(1e-9, x))
def measure(a):
    m = a.mean(1); f = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2; hz = np.fft.rfftfreq(len(m), 1 / SR); band = [100 * f[(hz >= lo) & (hz < hi)].sum() / f.sum() for lo, hi in ((20, 120), (120, 500), (500, 2000), (2000, 6000), (6000, 20000))]
    d = np.diff(m, 2); w = 480; q = d[:len(d) // w * w].reshape(-1, w); loud = np.sqrt((q ** 2).mean(1)); near = np.maximum(np.convolve(loud, np.ones(5) / 5, 'same'), 1e-4); click = float((np.abs(q).max(1) / near).max())
    return dict(rms=db(np.sqrt((a ** 2).mean())), peak=db(np.abs(a).max()), jump=float(np.abs(np.diff(m)).max()), click=click, band=band, dc=abs(float(m.mean())))
def main():
    where = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '/tmp/saltline-sound'); use(sys.argv[2] if len(sys.argv) > 2 else None); seat = float('inside' in sys.argv[3:]); where.mkdir(exist_ok=True, parents=True); bad = []; got = {}
    print('%-12s %8s %8s %8s %8s   share of 20-120 | 120-500 | 500-2k | 2-6k | 6-20k Hz' % ('', 'rms dB', 'peak dB', 'step', 'click'))
    for name, f in scenes().items():
        v = Voice(inside=seat); t = time.time(); f(v); a = np.concatenate(v.out); m = measure(a[SR // 4:]); got[name] = m; w = wave.open(str(where / (name + '.wav')), 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()
        out = []
        if not np.isfinite(a).all(): out.append('not a number')
        if m['peak'] > -1.9: out.append('too loud')
        if m['dc'] > 0.004: out.append('dc')
        if m['jump'] > (0.35 if BANK is None else 0.55): out.append('step')            # (the pushes of the worked-out engine are steeper by nature: at that `click` stays the judge)
        print('%-12s %8.1f %8.1f %8.3f %8.1f   %s  %s' % (name, m['rms'], m['peak'], m['jump'], m['click'], ' '.join('%5.1f' % q for q in m['band']), ', '.join(out))); bad += [name + ' ' + q for q in out]
    if not got['standing']['rms'] < got['cruise_120']['rms'] < got['flat_out']['rms']: bad.append('order of loudness')
    if got['flat_out']['rms'] - got['standing']['rms'] > 22: bad.append('too wide apart')
    v = Voice(inside=seat); v.w[1] = 1; v.w[0] = 6000; v.w[2] = 50; v.w[3] = 0.8; v.w[7] = 0.5; t = time.process_time(); [v.block() for _ in range(1200)]; ms = (time.process_time() - t) / 10 * 1000; print('ten seconds with everything sounding: %.1f ms of one core here for each second' % ms)
    print('ALL IN' if not bad else 'OUT: ' + '; '.join(bad)); sys.exit(1 if bad else 0)
if __name__ == '__main__': main()
