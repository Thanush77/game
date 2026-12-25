"""What a hand and an eye notice of the car, in numbers: the phone's own Swift (drive_port.py), one frame at a time.
  python3 drive_feel.py            the touch, the turn-in, the weight, the lift, the slide; before (-feel-old) beside now"""
import math, sys
import numpy as np
from drive_port import Car, Thumb, Eye, Seen
import drive_port as dp
F = 1 / 120; G = 9.81; deg = math.degrees; R = 0.3597; OLD = False
def car(kmh, help=1.0):
    c = Car(0, 0.3, help=help); c.L.car_wheel(c.c, R); c.L.car_start(c.c, 0, 0, 0, kmh / 3.6, 0.3)
    if hasattr(c.L, 'car_feel'): c.L.car_feel(c.c, int(OLD))
    c.go(0, 0, 0, dt=0); return c
def thumb(help=1.0):
    h = Thumb(help=help)
    if hasattr(h.L, 'hands_feel'): h.L.hands_feel(h.h, int(OLD))
    return h
def seen():
    s = Seen()
    if hasattr(s.L, 'shown_feel'): s.L.shown_feel(s.a, int(OLD))
    return s
def eye():
    e = Eye()
    if hasattr(e.L, 'eye_feel'): e.L.eye_feel(e.e, int(OLD))
    return e
def keep(c, v): return max(0.0, min(1.0, (v / 3.6 - c.u) * 0.4 + 0.1))
def first(a, part): a = np.array(a); e = a[-1]; k = np.nonzero(a / e > part)[0]; return int(k[0]) + 1 if len(k) else -1
def touch(v, help):
    """an arrow laid down at a steady speed: frames until the drawn wheel has turned at all (a tenth of a degree), half, nine tenths; the car's own turning; the side push"""
    c = car(v, help); h = thumb(help); s = seen(); [c.go(keep(c, v), 0, h(0, c.u)) for _ in range(60)]; w = []; r = []; g = []
    for i in range(60): a = h(1, c.u); c.go(keep(c, v), 0, a); w.append(deg(s.wheel(a, c.u))); r.append(deg(c.r)); g.append(c.ayNow / G)
    k = next((i + 1 for i, x in enumerate(w) if abs(x) > 0.1), -1); m = max(g); t = next(i + 1 for i, x in enumerate(g) if x > 0.5 * m); n = next(i + 1 for i, x in enumerate(g) if x > 0.05)
    return k, first(w, 0.5), first(w, 0.9), n, t, m, max(abs(x) for x in np.diff(np.diff(g))) / F / F
def back(v):
    c = car(v); h = thumb(); s = seen(); w = []
    for i in range(60): a = h(1, c.u); c.go(keep(c, v), 0, a); s.wheel(a, c.u)
    for i in range(120): a = h(0, c.u); c.go(keep(c, v), 0, a); w.append(deg(s.wheel(a, c.u)))
    w = np.array(w); return int(np.nonzero(abs(w) > 0.5 * abs(w[0]))[0][-1]) + 2, int(np.nonzero(abs(w) > 0.02)[0][-1]) + 2, float(max(0, -w.min() * np.sign(w[0])))
def lock(v, help=0.0):
    """all the way left, then all the way right: ms from the change of thumbs to nine tenths of the other side's wheel (the steering wheel), and of its side push; the most the tail steps out"""
    c = car(v, help); h = thumb(help); s = seen(); [(lambda a: (c.go(keep(c, v), 0, a), s.wheel(a, c.u)))(h(1, c.u)) for _ in range(150)]; w = []; g = []; b = []
    for i in range(180): a = h(-1, c.u); c.go(keep(c, v), 0, a); w.append(s.wheel(a, c.u)); g.append(c.ayNow); b.append(abs(c.slip))
    e = np.mean(g[100:]); return (np.argmax(np.array(w) < 0.9 * w[-1]) + 1) * F * 1000, (np.argmax(np.array(g) < 0.9 * e) + 1) * F * 1000, max(b)
def most(v):
    c = car(v, 0.0); c.L.car_parts(c.c, 1, 1, 1, 1, 1, 0.0); g = []
    for i in range(900): c.go(keep(c, v), 0, min(1.0, i / 500)); g.append(c.ayNow / G)
    return max(np.convolve(g, np.ones(24) / 24, 'valid'))
def body(kind):
    """what the eye sees of the weight (degrees): the most, ms to nine tenths of it, how far past it swings, s until still"""
    v = dict(brake=200, gas=60, bend=150)[kind]; c = car(v, 0.0); h = thumb(0.0); s = seen(); q = []
    for i in range(120): c.go(keep(c, v), 0, 0); p = s.body(c)
    z = p[0] if kind != 'bend' else p[1]
    for i in range(110 if kind == 'brake' else 150):
        c.go(1 if kind == 'gas' else 0 if kind == 'brake' else keep(c, v), 1 if kind == 'brake' else 0, h(1, c.u) if kind == 'bend' else 0); p = s.body(c); q.append(deg((p[0] if kind != 'bend' else p[1]) - z))
    q = np.array(q); e = q[70:].mean(); a = q * np.sign(e); past = a.max() / abs(e) - 1
    return e, (np.argmax(a > 0.9 * abs(e)) + 1) * F * 1000, past * 100
def camera():
    """full gas from 60, then the brakes from 200: how far the eye draws back or comes near (m), how much the car's width changes (%), the fastest change (% a second)"""
    out = []
    for v, th, br in ((60, 1, 0), (200, 0, 1)):
        c = car(v); e = eye(); d = []; f = []
        for i in range(240): c.go(keep(c, v), 0, 0); c.L.eye_road(e.e, 1, 0, 0, 0, 0, 0); o = e(c, 0, 0, 0)
        for i in range(180): c.go(th, br, 0); c.L.eye_road(e.e, 1, 0, 0, 0, 0, 0); o = e(c, 0, 0, th); d.append(math.hypot(o[0], o[1])); f.append(o[5])
        d = np.array(d); w = 1 / (d - 2.2) / np.tan(np.radians(np.array(f) / 2)); out.append((d[np.argmax(abs(d - d[0]))] - d[0], (w[np.argmax(abs(w - w[0]))] / w[0] - 1) * 100, abs(np.diff(w) / w[0] * 100 * 120).max()))
    return out
def lens(v):
    c = car(v); e = eye()
    for i in range(1200): c.go(keep(c, v) if v < 300 else 1, 0, 0); c.L.eye_road(e.e, 1, 0, 0, 0, 0, 0); o = e(c, 0, 0, 0.5)
    return o[5]
def coast(v): c = car(v); [c.go(0, 0, 0) for _ in range(30)]; u = c.u; [c.go(0, 0, 0) for _ in range(60)]; return (u - c.u) / 0.5 / G
def slide(v, assist, help):
    """the tail knocked out in a bend with gas: how far it goes, how long until it is back, and whether it was held"""
    c = car(v, help); h = thumb(help); c.L.car_help(c.c, assist, assist, 1.0); [c.go(keep(c, v), 0, h(0.6, c.u)) for _ in range(120)]; c.kick(0, 0.9); b = []; sp = c.u; r0 = abs(c.slip)
    for i in range(360): c.go(keep(c, v), 0, h(0.6, c.u)); b.append(abs(c.slip))
    b = np.array(b); k = np.nonzero(b > 0.5 * b.max() + 0.5 * b[-60:].mean())[0]; return b.max(), (k[-1] + 1) * F * 1000 if len(k) else 0, (1 - c.u / sp) * 100
def powerslide():
    """full gas in a tight bend at 50 km/h, arrow held: the tail's angle with the usual help and with none"""
    o = []
    for a in (1.0, 0.0):
        c = car(50, 0.0); h = thumb(0.0); c.L.car_help(c.c, a, a, 1.0); b = []
        for i in range(360): c.go(1 if i > 60 else keep(c, 50), 0, h(1, c.u)); b.append(abs(c.slip))
        o.append(max(b))
    return o
def split(a, b):
    c = car(a); t = 0
    while c.u < b / 3.6 and t < 60: c.go(1, 0, 0); t += F
    return t
def stop(v):
    c = car(v); x = c.x
    while c.u > 0.05: c.go(0, 1, 0)
    return c.x - x
def pedal():
    c = car(100); g = []; [c.go(0.0, 0, 0) for _ in range(60)]
    for i in range(60): c.go(0, 1, 0); g.append(-c.axNow / G)
    b = first(g, 0.05), first(g, 0.5), first(g, 0.9); c = car(150); [c.go(0, 0, 0) for _ in range(60)]; g = []; z = c.pull
    for i in range(60): c.go(1, 0, 0); g.append(c.pull)
    return b, (first(g, 0.05), first(g, 0.5), first(g, 0.9))
def shift(v=120):
    c = car(v); k = c.gear; a = []
    for i in range(1200):
        c.go(1, 0, 0); a.append(c.axNow / G)
        if c.gear > k and i > 20:
            n = len(a)
            for _ in range(50): c.go(1, 0, 0); a.append(c.axNow / G)
            w = np.array(a[n - 1:]); m = a[n - 3]; e = w[-5:].mean(); return (w < 0.5 * m).sum() * F * 1000, m, w.min(), e
def table():
    o = []; add = lambda n, s: o.append((n, s))
    add('0-100, 100-200, 200-300 km/h, s', '%.2f  %.2f  %.2f' % (split(0, 100), split(100, 200), split(200, 300))); add('100-0, 200-0 km/h, m', '%.1f  %.1f' % (stop(100), stop(200)))
    add('most side g at 80, 150, 250, 300 km/h', '  '.join('%.2f' % most(v) for v in (80, 150, 250, 300)))
    add('foot off at 100, 200, 300 km/h, g', '  '.join('%.2f' % coast(v) for v in (100, 200, 300))); add('change up: ms under half the push; push before, least, after, g', '%.0f  %.2f  %.2f  %.2f' % shift())
    for hp, n in ((1.0, 'full'), (0.5, 'light'), (0.0, 'off')):
        for v in (30, 100, 200, 300): add('arrow at %3d, help %-5s: frames to wheel seen, half, 9/10; push felt, half; most g; jerk' % (v, n), '%d %d %d;  %d %d;  %.2f; %4.0f' % touch(v, hp))
    for v in (30, 100, 300): add('let go at %d: frames to half, to still; past the middle, degrees' % v, '%d %d %.3f' % back(v))
    for v in (60, 120, 200, 300): add('left to right at %d, help off: ms of the wheel, of the push; tail, degrees' % v, '%.0f %.0f %.1f' % lock(v))
    b, t = pedal(); add('brake: frames to 5, 50, 90 % of its grip; gas: of its pull', '%d %d %d;  %d %d %d' % (b + t))
    for k in ('brake', 'gas', 'bend'): add('body, %s: degrees seen; ms to 9/10; past, %%' % k, '%.2f %.0f %.0f' % body(k))
    a, b = camera(); add('camera, full gas from 60: m; car wider, %; most a second, %', '%+.2f %+.1f %.1f' % a); add('camera, brakes from 200: the same', '%+.2f %+.1f %.1f' % b)
    add('lens at 0, 100, 200, 300 km/h, degrees', '  '.join('%.2f' % lens(v) for v in (0, 100, 200, 300)))
    for v in (80, 160): add('tail knocked out in a bend at %d: degrees; ms to half; speed lost, %%' % v, '%.1f %.0f %.0f' % slide(v, 1.0, 0.0))
    add('full gas in a tight bend at 50: tail out with the help, without, degrees', '%.1f %.1f' % tuple(powerslide())); return o
if __name__ == '__main__':
    now = table(); two = hasattr(dp.lib(), 'car_feel')
    if two: OLD = True; was = table(); OLD = False
    for i, (n, a) in enumerate(now): print('%-92s %-34s %s' % (n, was[i][1] if two else '', a))
