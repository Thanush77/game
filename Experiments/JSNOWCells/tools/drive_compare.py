"""Our car's numbers beside a real GT3 car's and what racing games do (Docs/SALTLINE-COMPARE.md), measured on the phone's own Swift (drive_port.py).
  python3 drive_compare.py          as it is beside as it was before the evening of 24 December (-soft-car)"""
import math, sys
import numpy as np
from drive_port import Car as Any, Thumb, Eye
F = 1 / 120; G = 9.81; deg = math.degrees; WET = 0.3; R = 0.3597


SOFT = 0
def Car(kmh, wet, help=1.0):
    c = Any(0, wet, help=help); c.L.car_soft(c.c, SOFT); c.L.car_wheel(c.c, R); c.L.car_start(c.c, 0, 0, 0, kmh / 3.6, wet); c.go(0, 0, 0, dt=0); return c          # (the game's own wheel, 36 cm)
def keep(c, v): return max(0.0, min(1.0, (v / 3.6 - c.u) * 0.4 + 0.1))
def sprint(a, b):
    c = Car(a, WET); t = 0
    while c.u < b / 3.6 and t < 60: c.go(1, 0, 0); t += F
    return t
def top():
    c = Car(280, WET)
    for _ in range(120 * 60): c.go(1, 0, 0)
    return c.u * 3.6
def stop(v):
    c = Car(v, WET); x = c.x; most = 0
    while c.u > 0.05: c.go(0, 1, 0); most = max(most, -c.axNow / G)
    return c.x - x, most, v / 3.6 * v / 3.6 / 2 / (c.x - x) / G
def coast(v): c = Car(v, WET); [c.go(0, 0, 0) for _ in range(30)]; u = c.u; [c.go(0, 0, 0) for _ in range(60)]; return (u - c.u) / 0.5 / G
def corner(v, ask=1.0, help=0.0):
    """held steady: side g, slips, roll, pitch, the wheel"""
    c = Car(v, WET, help=help); got = []
    for i in range(480):
        c.go(keep(c, v), 0, ask)
        if i > 240: got.append((c.ayNow / G, deg(c.steer), c.r, c.u, deg(c.steer - math.atan2(c.v + 1.38 * c.r, c.u)), deg(-math.atan2(c.v - 1.3 * c.r, c.u)), deg(c.rollB), deg(c.pitchB)))
    return np.mean(got, 0)
def gradient(v):
    """understeer: how much more the front slips than the rear for each g, between a quarter and two thirds of the grip (degrees per g)"""
    a, b = corner(v, 0.25), corner(v, 0.62); return ((b[4] - b[5]) - (a[4] - a[5])) / (b[0] - a[0])
def answer(v, ask=0.5):
    """the arrows given at once: s until the car turns at 90 % of what it settles to, and how far past"""
    c = Car(v, WET, help=0.0); h = Thumb(help=0.0); r = []
    for i in range(360): c.go(keep(c, v), 0, h(ask, c.u)); r.append(c.r * c.u)
    r = np.array(r); e = r[240:].mean(); return np.argmax(r > 0.9 * e) * F, (r.max() / e - 1) * 100
def tilt():
    c = Car(150, WET); [c.go(keep(c, 150), 0, 0) for _ in range(120)]; p0, h0 = deg(c.pitchB), c.heave; q = []
    for _ in range(120): c.go(0, 1, 0); q.append((deg(c.pitchB) - p0, c.axNow / G))
    dive = q[70][0] / q[70][1]; a, b = corner(120, 0.2), corner(120, 0.7); return abs(dive), abs((b[6] - a[6]) / (b[0] - a[0]))
def ring():
    """the body let go 15 mm too high, and rolled, at a stand: how often it swings a second (damping small swings: from the first quarter)"""
    out = []
    for road in ([0.02] * 4, [0.02, 0.02, -0.02, -0.02], [0.02, -0.02, 0.02, -0.02]):
        c = Car(0, WET); [c.go(0, 1, 0) for _ in range(60)]; h0 = (c.heave, c.pitchB, c.rollB); v = [(lambda k: (k.heave, k.pitchB, k.rollB))(c.go(0, 1, 0, road=road)) for _ in range(240)]; v = np.array(v); k = [road == [0.02] * 4, road[0] == road[1] != road[2], road[0] != road[1]].index(True); x = v[:, k] - v[-1, k]; s = np.nonzero(np.abs(x) > 0.1 * abs(x[0]))[0]; out.append(((s[-1] + 1) * F, max(0, (-x / x[0]).max()) * 100))
    return out
def shift():
    """full gas from 120: the push before a change up, the least of it, how long it is under half, and the nod (degrees)"""
    c = Car(120, WET); g = c.gear; p = []; a = []
    for i in range(1200):
        c.go(1, 0, 0); a.append(c.axNow / G); p.append(deg(c.pitchB))
        if c.gear > g and i > 20: k = i; [(c.go(1, 0, 0), a.append(c.axNow / G), p.append(deg(c.pitchB))) for _ in range(40)]; w = np.array(a[k:k + 40]); return a[k - 2], w.min(), (w < a[k - 2] / 2).sum() * F * 1000, p[k - 2] - min(p[k:k + 40])
def let_go(v=150):
    """hard on the brakes for a second, then off them: ms until the push is gone, how far the nose swings past where it settles (degrees), s until it is still"""
    c = Car(v, WET); [c.go(0, 1, 0) for _ in range(120)]; a0 = -c.axNow; ax = []; p = []
    for _ in range(180): c.go(0, 0, 0); ax.append(-c.axNow); p.append(deg(c.pitchB))
    ax = np.array(ax); p = np.array(p) - p[-1]; end = ax[-1]; still = np.nonzero(np.abs(p) > 0.05)[0]; return np.argmax(ax < end + 0.1 * (a0 - end)) * F * 1000, max(0, p.max()), still[-1] * F if len(still) else 0
def sink(): c = Car(320, WET); d = Car(0, WET); [c.go(1, 0, 0) for _ in range(120)]; [d.go(0, 1, 0) for _ in range(60)]; return (d.heave - c.heave) * 1000
def most(v):
    """the most side g the tyres give at this speed: the wheel turned slowly further"""
    c = Car(v, WET, 0.0); c.L.car_parts(c.c, 0, 1, 1, 1, 1, 0.0); g = []
    for i in range(900): c.go(keep(c, v), 0, min(1.0, i / 500)); g.append(c.ayNow / G)
    return max(np.convolve(g, np.ones(24) / 24, 'valid'))
def lock():
    c = Car(200, WET); s = []; on = []
    while c.u > 8: c.go(0, 1, 0); s.append(1 - np.array([c.w0, c.w1, c.w2, c.w3]) * R / c.u)
    s = np.array(s)[40:]; return s[:, :2].mean() * 100, s[:, 2:].mean() * 100, s.max() * 100
def spin():
    c = Car(20, WET); s = []
    for _ in range(120): c.go(1, 0, 0); s.append((c.w2 + c.w3) / 2 * R / c.u - 1)
    return np.mean(s) * 100, max(s) * 100


def size():
    """the car's width on the screen (pixels) from a stand to 320 km/h, then hard on the brakes: at a stand; the change to full speed, %; the most in any second, %; under the brakes, %"""
    c = Car(0, WET); e = Eye(); w = []
    def one(th, br):
        c.go(th, br, 0); c.L.eye_road(e.e, 1 - SOFT, 0, 0, 0, 0, 0); o = e(c, 0, 0, th); w.append(1.9 * 660 / math.tan(math.radians(o[5] / 2)) / (-2.2 - o[0]))
    [one(0, 1) for _ in range(240)]; [one(1, 0) for _ in range(120 * 30)]; n = len(w); [one(0, 1) for _ in range(480)]; w = np.array(w[120:]); n -= 120
    return w[0], (w[n - 1] / w[0] - 1) * 100, max(abs(w[120:n] / w[:n - 120] - 1)) * 100, (w[n:n + 150].max() / w[n - 1] - 1) * 100
def table():
    out = []; add = lambda n, *v: out.append((n, ' '.join(v)))
    for a, b in ((0, 100), (0, 200), (100, 200), (200, 300)): add('%d to %d km/h, s' % (a, b), '%.2f' % sprint(a, b))
    c = Car(0, WET); [c.go(1, 0, 0) for _ in range(600)]; add('5 s from a stand: km/h', '%.0f' % (c.u * 3.6)); add('top speed, km/h', '%.0f' % top())
    for v in (100, 200, 300): q = stop(v); add('%d to 0: m; most g; mean g' % v, '%.1f; %.2f; %.2f' % q)
    for v in (100, 200, 300, 322): add('the most side g at %d' % v, '%.2f' % most(v))
    q = corner(150); add('slip angles in a full corner at 150, front; rear, degrees', '%.1f; %.1f' % (q[4], q[5]))
    for v in (80, 120, 200): add('understeer at %d, degrees per g' % v, '%.2f' % gradient(v))
    for v in (80, 120, 200, 300): add('half an arrow at %d: ms to 90 %% of the turn; past it by, %%' % v, '%.0f; %.0f' % (answer(v)[0] * 1000, answer(v)[1]))
    q = tilt(); add('nose down, degrees per g', '%.2f' % q[0]); add('lean, degrees per g', '%.2f' % q[1]); add('the wing presses the body down at 320, mm', '%.0f' % sink())
    q = ring(); add('after a step in the road: nine tenths gone after, ms (bounce; nod; lean)', '; '.join('%.0f' % (k[0] * 1000) for k in q)); add('    past it by, %', '; '.join('%.0f' % k[1] for k in q))
    for v in (100, 200, 300): add('off the gas at %d, g' % v, '%.2f' % coast(v))
    add("the car's width on the screen: standing, px; at 320, %; most in a second, %; braking, %", '%.0f; %+.1f; %.1f; %+.1f' % size())
    q = shift(); add('change up at full gas: push before, g; least; under half for, ms; nod, degrees', '%.2f; %.2f; %.0f; %.2f' % q); q = let_go(); add('off the brakes at 100: push gone after, ms; nose past by, degrees; still after, s', '%.0f; %.2f; %.2f' % q)
    add('brakes: slip front; rear; most, %', '%.1f; %.1f; %.1f' % lock()); add('pulling away: slip of the rear wheels, %', '%.1f' % spin()[0]); return out


if __name__ == '__main__':
    now = table(); SOFT = 1; was = table()
    for (n, a), (_, b) in zip(now, was): print('%-88s %-22s %s' % (n, b, a))
