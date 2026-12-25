"""Which sound is that? Every part of SALTLINE's sound by itself, over a whole drive (idling, gentle start, 60, 150, 300 km/h, lifting, braking, parked), with the phone's own Swift:
DriveVoice, DriveBaked, DriveAfterfire (Drive.swift) and AliveVoice (Alive.swift), made into C++ by swift_cc.py, the car on the game's own road.
  python3 drive_noise.py openworld-poses.json sound.bin [folder for WAVs] [log=drive-log.csv]
Prints for each part how loud it is in each stretch of the drive beside the engine (dB, weighted as the ear hears: A), its quickest change, and every one-shot with its moment and its cause, as it
was (-old-noise) and as it is; ends with an error when something without a cause can be heard. The steps DriveMode and Alive take once a frame stand here a second time: keep them level."""
import ctypes as C, math, pathlib, random, sys, wave
import numpy as np
from swift_cc import classes, build, one, strip
import drive_port as dp, drive_sound as ds
from drive_replay import Road, Drive
HERE = pathlib.Path(__file__).resolve().parent; SR = 48000; N = 400; P = C.POINTER(C.c_float); U = C.POINTER(C.c_uint32); q = lambda a: a.ctypes.data_as(P)
PARTS = 'engine cracks whine clack road squeal wind water rail bump brakes echo shore leaves insects birds gulls rush poles stones cars'.split(); CAR = 12
SHORE = 30.0          # metres to the water (about what the level has beside the kilometre)
def libs():
    s = dp.SWIFT.read_text(); new = 'final class DriveAfterfire ' in s; names = ['DriveVoice', 'DriveBaked'] + (['DriveAfterfire'] if new else [])
    c = classes(s, names); a = (HERE.parent / 'Sources' / 'Alive.swift').read_text(); c += one('AliveVoice', strip(a), ['AliveVoice', 'DriveVoice'])
    c += '''extern "C" { void voice(float *w, float *s, uint32_t *d, float sr, float *l, float *r, int n, float *g, int have) { DriveVoice::block(w, s, d, sr, l, r, n, g, have); }
void baked(float *w, float *o, uint32_t *d, const float *t, float sr, float *g, int n) { DriveBaked::block(w, o, d, t, (const int16_t *)(t + 1024), sr, g, n); }
void place(float *w, float *s, uint32_t *d, float sr, float *l, float *r, int n) { AliveVoice::block(w, s, d, sr, l, r, n); } }
'''
    if new: c += 'extern "C" { DriveAfterfire *fire_new() { return new DriveAfterfire(); } void fire_rest(DriveAfterfire *f) { f->rest(); } float fire_go(DriveAfterfire *f, float th, float rpm, float u, int gear, int was, int w, float dt) { return f->step(th, rpm, u, gear, was, w, dt); } }\n'
    L = C.CDLL(build(c, 'noise')); f, i, p = C.c_float, C.c_int, C.c_void_p
    L.voice.argtypes = [P, P, U, f, P, P, i, P, i]; L.baked.argtypes = [P, P, U, P, f, P, i]; L.place.argtypes = [P, P, U, f, P, P, i]
    if new: L.fire_new.restype = p; L.fire_new.argtypes = []; L.fire_rest.argtypes = [p]; L.fire_go.restype = f; L.fire_go.argtypes = [p, f, f, f, i, i, i, f]
    return L, new


class Tape:
    """what the game hands to the two sounds, frame by frame, and what happened"""
    def __init__(s, old, L, new, hum=False): s.hum = hum; s.w = []; s.a = []; s.events = []; s.marks = []; s.old = old; s.dice = random.Random(5); s.L = L; s.fire = L.fire_new() if new else None; s.passed = 0; s.t = 0.0; s.hit = 0; s.grav = 0; s.press = 0; s.stand = 0; s.gear = 1; s.along = None; s.vol = 0.0; s.shut = 0; s.m = []
    def mark(s, name): s.marks.append((s.t, name))
    def note(s, what, level, why): s.events.append((s.t, what, level, why))
    def frame(s, c, th, br, side=0.0, along=0.0, gravel=0, waiting=False, wet=0.3):
        """DriveMode.advance's and Alive.step's lines for the sound"""
        w = np.zeros(24, np.float32); old = s.old; sp = math.hypot(c.u, c.v); w[21] = 0 if old else 1; w[22] = 0 if old or s.hum else 1; w[23] = 0 if old else 1; load = 0 if waiting else c.pull; lead = 0.0
        w[0] = c.rpm; w[1] = load; w[2] = sp; w[3] = ds.squeal(c, sp); w[4] = wet; w[5] = 1; w[7] = c.scrape; w[8] = c.railSide; w[9] = abs(c.u) / 0.3597 / 6.2832 * 3.65; w[10] = c.absOn; w[14] = br * min(1, sp / 4); w[16] = 0.85 if old else (0.45 if s.hum else 0)
        if not old: w[3] = squeal(c, sp)
        w[18] = max(1, min(12, 5.52 + side - 1.8)); w[19] = max(1, min(12, 5.52 - side + 1.8)); g = int(c.gear); was = s.gear; s.gear = g; bang = 0.0
        if sp < 0.3 and th < 0.02: s.stand += 1 / 120
        else: s.stand = 0
        if old: w[5] = 0 if s.stand > 14 else 1
        else: to = 0.6 if s.stand > 14 else 1.0; s.vol += max(-1 / 120 / 6, min(1 / 120 / 0.4, to - s.vol)); w[5] = s.vol
        if g != was and sp > 1 and not waiting: w[15] = 0.7 if old else 0.45; s.note('clack', float(w[15]), 'gear %d to %d' % (was, g))
        if old or s.fire is None:
            if not waiting and abs(c.u) > 4:
                if g > was and c.rpm > 5800 and th > 0.6: bang = 1.0; why = 'change up under gas, %d rpm' % c.rpm
                elif g < was and c.rpm > 4200: bang = 0.6; why = 'change down, %d rpm, gas %.0f' % (c.rpm, th)
                elif th < 0.05 and c.rpm > 4600:
                    d = s.dice.random(); k = 5 / 120 * min(1, (c.rpm - 4600) / 1500)
                    if d < k: bang = 0.45 + 0.35 * d * 24; why = 'by chance, gas off for %.1f s, %d rpm' % (s.shut, c.rpm)
        else:
            bang = s.L.fire_go(s.fire, th, c.rpm, c.u, g, was, int(waiting), 1 / 120); why = ('change up' if g > was else 'let off') + ' at %d rpm' % c.rpm
        s.shut = s.shut + 1 / 120 if th < 0.05 else 0
        if bang > 0: w[6] = bang; s.note('crack', bang, why)
        hit = c.hit if c.hit > s.hit + 0.08 else 0; s.hit = c.hit; bump = 0
        if hit: w[12] = hit; s.note('blow', hit, 'the rail')
        if gravel != s.grav: bump = 0.45 if sp > 5 else 0; s.grav = gravel
        if bump: w[13] = bump; s.note('bump', bump, 'the asphalt\'s edge')
        a = np.zeros(16, np.float32); lat = side; L, R = max(0.4, 7.3 - lat), max(0.4, 3.7 + lat); rail = 1 / (0.45 + min(L, R) * 0.38); near = int(along / 40)
        if s.along is not None and near == s.along + 1: s.passed += 1; s.note('pole', 1, 'a pole every 40 m (supposed)')
        s.along = near; t = s.t + 100; ang = 0.42 * t - 0.045 * along, 0.97 * t - 0.021 * along + 1.7; gust = max(0, min(1, 0.5 + 0.28 * math.sin(ang[0]) + 0.22 * math.sin(ang[1])))
        a[:14] = [0 if waiting else abs(c.u), SHORE, -1, gust, 0.8, min(1.3, rail), -1 if L < R else 1, 0, 0, 1, s.passed, 1, gravel > 0, -1]; a[14] = 0 if old else (1 if s.hum else 2); s.w.append(w); s.a.append(a); s.t += 1 / 120; s.m.append((1.0, 1.0))
    def menu(s, secs):
        """left to the start screen at speed: the car's sound is taken down, the coast goes on, nothing is stepped any more"""
        w = s.w[-1].copy(); a = s.a[-1].copy(); w[[6, 12, 13, 15]] = 0; a[0:1] *= s.old; a[5] *= s.old; a[7] *= s.old; a[12] *= s.old
        for i in range(int(secs * 120)): s.w.append(w); s.a.append(a); s.m.append((max(0.0, 1 - i / 30), 1.0)); s.t += 1 / 120
    def again(s):
        """the car set down at the start"""
        s.vol = 0.0; s.gear = 1; s.along = None; s.fire and s.L.fire_rest(s.fire)


def squeal(c, sp):
    spin = min(1, c.wheelSlip) * max(0, 1 - sp / 22); edge = max(0, min(1, (abs(c.ay) / 9.81 - 0.9) / 0.35)) * 0.3 * min(1, sp / 12); return max(min(1, c.slide), spin, edge, 0.5 if c.absOn and sp > 4 else 0)


def play(tape, L, bank, only=None):
    """one part of it (None: all), 48,000 a second: the car's and the place's"""
    mask = 0 if only is None else 1 << PARTS.index(only); out = []; st = np.zeros(12800, np.float32); own = np.zeros(256, np.float32); d = C.c_uint32(0x2545F491); d2 = C.c_uint32(0x1F3D5B79); sa = np.zeros(128, np.float32)
    for k, v in ((1, 60), (2, -1), (9, 1), (60, 1), (72, 3), (84, 4), (20, 0.3), (21, 0.75), (22, 0.6), (23, 0.6)): sa[k] = v
    l, r, g = np.zeros(N, np.float32), np.zeros(N, np.float32), np.zeros(3 * N, np.float32); la, ra = np.zeros(N // 2, np.float32), np.zeros(N // 2, np.float32); car = only is None or PARTS.index(only) < CAR; land = only is None or not car; A = np.zeros((len(tape.w), N, 2), np.float32); B = np.zeros((len(tape.w), N // 2, 2), np.float32)
    wa = np.zeros(24, np.float32); aa = np.zeros(16, np.float32)
    for k in range(len(tape.w)):
        if car: wa[:] = tape.w[k]; wa[20] = mask; L.baked(q(wa), q(own), C.byref(d), q(bank), SR, q(g), N); L.voice(q(wa), q(st), C.byref(d), SR, q(l), q(r), N, q(g), 1); A[k, :, 0] = l; A[k, :, 1] = r
        if land: aa[:] = tape.a[k]; aa[15] = mask; L.place(q(aa), q(sa), C.byref(d2), SR / 2, q(la), q(ra), N // 2); B[k, :, 0] = la; B[k, :, 1] = ra
    m = np.array(tape.m, np.float32); A *= m[:, :1, None]; B *= m[:, 1:, None]; B = B.reshape(-1, 2); up = np.repeat(B, 2, 0); up[1:-1:2] = (B[:-1] + B[1:]) / 2; return A.reshape(-1, 2) + up


def ear(a):
    """A-weighted loudness in twentieths of a second (dB)"""
    n = 2400; m = len(a) // n; x = a[:m * n].reshape(m, n, 2); f = np.fft.rfftfreq(n, 1 / SR); f2 = f * f; W = 1.2589 * 12194 ** 2 * f2 * f2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2) + 1e-9)
    F = np.abs(np.fft.rfft(x, axis=1)) * W[None, :, None]; return 10 * np.log10((F ** 2).sum((1, 2)) / n / n + 1e-12)


def steady(road, L, bank):
    """a held speed, 10 s each: the engine beside all that sounds on while one drives, as it was until noon of 25 December (-old-hum) and as it is; how far each swells (half-second means)"""
    bad = []; f = np.fft.rfftfreq(2400, 1 / SR); print('\nat a held speed, dB(A) through a phone\'s small speaker (supposed: 12 dB an octave less below 350 Hz); in brackets: how far it swells')
    def heard(x):
        x = x[2 * SR:]; y = x.reshape(-1, 2400, 2); f2 = np.maximum(f, 1) ** 2; W = 1.2589 * 12194 ** 2 * f2 * f2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2)); W = W * (f / 350) ** 2 / np.sqrt(1 + (f / 350) ** 4)
        e = (np.abs(np.fft.rfft(y, axis=1) * W[None, :, None]) ** 2).sum((1, 2)) / 2400 ** 2; return 10 * math.log10(e.mean() + 1e-12), float(np.ptp(10 * np.log10(np.convolve(e, np.ones(10) / 10, 'valid') + 1e-12)))
    for kmh in (30, 60, 100, 150, 200, 250, 296):
        for hum in (True, False):
            t = Tape(False, L, True, hum); d = Drive(road, 1.0); d.start(130, 0, kmh)
            for i in range(1200): a = max(0, min(1, (kmh / 3.6 - d.c.u) * 0.35 + (kmh / 330) ** 2 * 0.9 + 0.03)); d.go(a, 0, 0); t.frame(d.c, a, 0, d.side, d.along, 0)
            h = {p: heard(play(t, L, bank, p)) for p in ('engine', 'road', 'wind', 'whine', 'rush', 'echo', 'water')}; print('%4d km/h %-9s' % (kmh, '-old-hum' if hum else 'now') + '  '.join('%s %.0f (%.0f)' % (p, *v) if v[0] > -100 else p + ' none' for p, v in h.items()))
            if not hum:
                if max(h['road'][0], h['wind'][0]) > h['engine'][0] - 10: bad.append('tyres or wind less than 10 dB under the engine at %d km/h' % kmh)
                if max(h[p][0] for p in ('whine', 'rush', 'echo', 'water')) > -100: bad.append('whine, rush, echo or water at %d km/h' % kmh)
                if max(h['road'][1], h['wind'][1]) > 3: bad.append('tyres or wind swell at %d km/h' % kmh)
    return bad


def the_drive(road, tape):
    """idling 20 s; short gentle pushes of the gas to 60, held there; the same at 150 and at 300; let go; the brakes to a stand; parked"""
    d = Drive(road, 1.0); d.start(120, 0, 0); c = d.c
    def go(secs, gas, br, name=None, until=None):
        if name: tape.mark(name)
        for i in range(int(secs * 120)):
            a = gas(i / 120, d.c) if callable(gas) else gas; step(a, br)
            if until and until(d.c): break
    def step(a, br): c = d.go(a, br, 0); tape.frame(c, a, br, d.side, d.along, int(d.gl + d.gr)); return c
    held = {'on': False}
    def about(kmh):                                                                       # a thumb on a button: on below, off above
        def f(t, c):
            if c.u * 3.6 < kmh - 3: held['on'] = True
            if c.u * 3.6 > kmh + 2: held['on'] = False
            return float(held['on'])
        return f
    go(20, 0, 0, 'idle'); go(3, lambda t, c: float(t % 1.0 < 0.35), 0, 'gentle start'); go(12, about(60), 0, '60'); go(20, 1, 0, 'gas to 150', lambda c: c.u * 3.6 > 150); go(12, about(150), 0, '150'); go(2.5, 0, 0, 'let go at 150'); go(40, 1, 0, 'gas to 300', lambda c: c.u * 3.6 > 296); go(12, about(296), 0, '300'); go(4, 0, 0, 'let go at 300'); go(20, 0, 1, 'brakes', lambda c: c.u < 0.05); go(40, 0, 0, 'parked')
    go(9, 1, 0, 'off again'); tape.mark('start screen'); tape.menu(5); d.start(120, 0, 0); tape.again(); go(4, 0, 0, 'at the start')


def spans(tape): t = [m[0] for m in tape.marks] + [tape.t]; return [(tape.marks[k][1], int(t[k] * 20) + (4 if k else 10), int(t[k + 1] * 20)) for k in range(len(tape.marks))]


def report(tape, L, bank, title, folder=None):
    print('\n== ' + title); S = spans(tape); full = play(tape, L, bank); E = {p: ear(play(tape, L, bank, p)) for p in PARTS}; tot = ear(full)
    mean = lambda x: 10 * math.log10(np.mean(10 ** (x / 10)) + 1e-12); print('%-9s' % 'dB (A)' + ''.join('%14s' % n[0] for n in S) + '   quickest rise in 0.1 s')
    for p in ['all'] + PARTS:
        e = tot if p == 'all' else E[p]
        if e.max() < -85: print('%-9s silent' % p); continue
        rise = np.maximum(e[2:], -75) - np.maximum(e[:-2], -75); print('%-9s' % p + ''.join('%14s' % ('%.0f/%.0f' % (mean(e[a:b]), e[a:b].max()) if e[a:b].max() > -85 else '.') for _, a, b in S) + '%8.1f' % rise[10:].max())
    here = lambda name: next((a, b) for n, a, b in S if n == name); e = lambda p, n: E[p][slice(*here(n))]; bad = []
    if not tape.old:                                                                      # what must hold now
        for n in ('idle', 'parked'):
            for p in PARTS:
                if p not in ('engine', 'echo', 'shore') and e(p, n).max() > -58: bad.append('%s heard while %s (%.0f dB)' % (p, n, e(p, n).max()))
            if e('shore', n).max() > e('engine', n).mean() + 9: bad.append('the sea too loud while ' + n)
        if E['rush'][slice(*here('start screen'))][30:].max() > -70: bad.append('the rail goes on behind the start screen')
        if any(E[p].max() > -60 for p in ('insects', 'birds', 'gulls', 'poles')): bad.append('birds, insects or poles')
        for t, what, level, why in tape.events:
            if what == 'crack':
                k = int(t * 20); m = min(len(tot), k + 6); over = E['cracks'][k:m].max() - E['engine'][k:m].max()
                if over > -3: bad.append('a crack at %.1f s only %.0f dB under the engine' % (t, -over))
    if folder: folder.mkdir(parents=True, exist_ok=True); w = wave.open(str(folder / (title.split()[0] + '.wav')), 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(full, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()
    return E, tot, S, bad


def main():
    A = [a for a in sys.argv[1:] if '=' not in a]; road = Road(A[0]); ds.use(A[1]); bank = ds.BANK; folder = pathlib.Path(A[2]) if len(A) > 2 else None; L, new = libs()
    worst = []
    for old in ([True, False] if new else [True]):
        t = Tape(old, L, new); the_drive(road, t); E, tot, S, bad = report(t, L, bank, 'old (-old-noise)' if old else 'new', folder); print('one-shots: ' + ', '.join('%s %d' % (k, sum(e[1] == k for e in t.events)) for k in sorted({e[1] for e in t.events})))
        for e in t.events:
            if e[1] != 'pole': k = min(len(tot) - 1, int(e[0] * 20) + 1); part = {'crack': 'cracks', 'clack': 'clack', 'blow': 'rail', 'bump': 'bump'}[e[1]]; print('  %6.1f s %-6s %.2f  %5.0f dB, engine %4.0f   %s   [%s]' % (e[0], e[1], e[2], E[part][k:k + 4].max(), E['engine'][k:k + 4].max(), e[3], [m[1] for m in t.marks if m[0] <= e[0] + 0.001][-1]))
    for a in sys.argv[1:]:
        if a.startswith('log='): log(a[4:], L, new)
    if new: bad += steady(road, L, bank)
    print('ALL IN' if not bad else 'OUT: ' + '; '.join(bad)); sys.exit(1 if bad else 0)


def log(path, L, new):
    """a drive from the phone's black box: how many cracks it had by the old rule (worked out from its revs and gas, thrown 200 times) and has by the new"""
    import pandas as pd
    d = pd.read_csv(path); r = random.Random(1); chance = 0.0; ups = downs = 0; f = L.fire_new() if new else None; now = []; g0 = 1; t0 = d.t.iloc[0]
    for q in d.itertuples():
        dt = min(0.05, 0 if q.Index == 0 else q.t - before); before = q.t; g = int(q.gear)
        if q.kmh > 14.4:
            if g > g0 and q.rpm > 5800 and q.gas > 0.6: ups += 1
            elif g < g0 and q.rpm > 4200: downs += 1
            elif q.gas < 0.05 and q.rpm > 4600: chance += dt * 5 * min(1, (q.rpm - 4600) / 1500)
        if new:
            b = L.fire_go(f, q.gas, q.rpm, q.kmh / 3.6, g, g0, 0, dt)
            if b > 0: now.append((round(q.t - t0, 1), round(b, 2), 'up' if g > g0 else 'let go'))
        g0 = g
    print('\n%s: %.0f s; before: %.1f cracks by chance, %d at changes up, %d at changes down; now: %s' % (pathlib.Path(path).name, d.t.iloc[-1] - t0, chance, ups, downs, now))
if __name__ == '__main__': main()
