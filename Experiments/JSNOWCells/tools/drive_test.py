"""SALTLINE: every scripted run of the car, on the phone's own Swift made into C++ (drive_port.py). Prints the feel of the morning of
24 December beside today's; ends with an error when a number of today's leaves its limits.
  python3 drive_test.py             all (about a minute)
  python3 drive_test.py quick       fewer random drives"""
import math, random, sys, time
import numpy as np
from drive_port import Car, Thumb, Eye, Route
import drive_people as people
F = 1 / 120; PIXEL = 2 * math.tan(math.radians(38.07 / 2)) / 1320; deg = math.degrees; bad = []; WET = 0.3          # (0.3: the game's daylight)


def show(name, fn, lo=None, hi=None, form='%.2f'):
    a, b = fn(True), fn(False); ok = (lo is None or b >= lo) and (hi is None or b <= hi)
    lim = '' if lo is None and hi is None else '%s to %s' % ('' if lo is None else form % lo, '' if hi is None else form % hi)
    print('  %-66s %9s %9s   %-16s %s' % (name, form % a if a is not None else '-', form % b, lim, 'ok' if ok else 'OUT')); bad.extend([] if ok else [name])


def keep(c, kmh): return max(0, min(1, (kmh / 3.6 - c.u) * 0.4 + 0.1))
def game_bend(q): return 0.0020 * math.sin(q / 170) + 0.0005 * math.sin(q / 61)          # like the game's kilometre (at most 0.0025), both ways


# ---- 1 steering
def held(kmh, old):
    c = Car(kmh, WET, old); h = Thumb(old); out = []
    for i in range(360): c.go(keep(c, kmh), 0, h(1, c.u)); out.append((c.ayNow, c.r))
    return out
def delay(kmh, old, g=0.1): return next(i + 1 for i, q in enumerate(held(kmh, old)) if q[0] > g * 9.81) / 0.12          # (counted in whole frames of 8 ms)
def tap(kmh, old, secs, what):
    c = Car(kmh, WET, old); h = Thumb(old); ys = []; n = int(secs * 120)
    for i in range(480): c.go(keep(c, kmh), 0, h(1 if i < n else 0, c.u)); ys.append(c.r)
    if what == 'turn': return deg(c.yaw)
    if what == 'side': return c.y
    after = ys[n:]; pk = max(ys); return sum(1 for p, q in zip(after, after[1:]) if p * q < 0 and max(abs(p), abs(q)) > 0.004 * pk)
def person(kmh, old, target=lambda s: 0.0, bend=game_bend, secs=30, seed=1, react=0.2, plan=False):
    """Someone with two arrow buttons: sees where the car will be in two thirds of a second, a little wrongly and a fifth of a second late."""
    r = Route(bend, length=secs * kmh / 3.6 * 1.1 + 300); c = Car(kmh, WET, old); h = Thumb(old); rnd = random.Random(seed); past = []; want = 0; until = 0; press = 0; out = []; see = 0
    for i in range(int(secs * 120)):
        yaw, k, lat, s = r.at(c.x, c.y); c.road(yaw, k); past.append((lat, c.u * math.sin(c.yaw - yaw) + c.v, c.u * c.r - k * c.u * c.u, target(s + (c.u * (0.45 + 2 * react) if plan else 0))))
        if i % 6 == 0: see = rnd.gauss(0, 0.08)
        if i * F >= until:
            o, d, e, a = past[max(0, len(past) - int(react * 120))]; T = 0.45 + react; p = o - a + see + d * T + 0.5 * e * T * T; w = -1 if p > 0.45 else (1 if p < -0.45 else 0)
            if w != want: want = w; until = i * F + 0.06; press += w != 0
        c.go(keep(c, kmh), 0, h(want, c.u)); out.append((lat - target(s), s, lat, c.r, c.slip))
    return np.array(out), press / secs
def lane(kmh, old): return float(np.mean([abs(person(kmh, old, seed=q)[0][360:, 0]).max() for q in (1, 2, 3)]))
def hands_off(kmh, old):
    r = Route(game_bend, length=3000); c = Car(kmh, WET, old); t = 0
    for i in range(120 * 20):
        yaw, k, lat, s = r.at(c.x, c.y); c.road(yaw, k); c.go(keep(c, kmh), 0, 0); t += F
        if abs(lat) > 1.8: break
    return t
def itself(kmh, old):
    """-autodrive: the car follows the route by itself: farthest from it, m"""
    r = Route(game_bend, length=2500); c = Car(kmh, WET, old); c.L.car_parts(c.c, *([int(not old)] * 5), float(not old)); far = 0
    for i in range(120 * 20):
        yaw, k, lat, s = r.at(c.x, c.y); c.road(yaw, k); far = max(far, abs(lat)); j = min(r.n - 1, r.i + 14); dx, dy = r.x[j] - c.x, r.y[j] - c.y; d = math.atan2(dy, dx) - c.yaw; d = math.atan2(math.sin(d), math.cos(d)); c.go(keep(c, kmh), 0, max(-0.6, min(0.6, -0.35 * lat)) if not old else c.ask(2 * math.sin(d) / max(math.hypot(dx, dy), 3) * 1.15))
    return far
def change(kmh, old, what):
    step = lambda s: 0.0 if s < kmh / 3.6 else 3.6; a, _ = person(kmh, old, step, lambda q: 0.0, 9, 2); t0 = int(np.argmax(a[:, 1] >= kmh / 3.6)); lat = a[t0:, 2]
    if what == 'time': late = np.nonzero(abs(lat - 3.6) > 0.6)[0]; return (late[-1] + 1) * F
    return float(lat.max() - 3.6)
def slalom(kmh, old):
    gap = kmh / 3.6 * 1.6; a, _ = person(kmh, old, lambda s: 1.5 * math.sin(math.pi * s / gap), lambda q: 0.0, 16, 3, plan=True); return float(np.sqrt((a[240:, 0] ** 2).mean()))
def slide(kmh, old):
    """the tail thrown out (a knock: 0.9 rad/s of turning, 3 m/s sideways) with no thumb on the arrows: how long until the car goes straight again, 99: a spin"""
    c = Car(kmh, WET, old); c.kick(-3.0, 0.9); last = 0; w = 0
    for i in range(720):
        c.go(keep(c, kmh), 0, 0); w = max(w, abs(c.slip))
        if abs(c.slip) > 1.5 or abs(c.r) > 0.05: last = i
    return 99 if w > 40 else last * F


# ---- 2 pedals, 3 gears
def spin(old, help=1.0, revs=0, what='most', arrow=0):
    """full gas from a stand (revs: held at the line before): how fast the rear tyres run ahead of the road, m/s; for how long, s; the tail out, degrees"""
    c = Car(0, WET, old, help=help); h = Thumb(old, help); c.road(parked=True); c.L.car_revs(c.c, revs); [c.go(0, 1, 0) for _ in range(180)]; c.road(); c.L.car_revs(c.c, 0); most = secs = tail = 0
    for i in range(360): c.go(1, 0, h(arrow if i < 180 else 0, c.u)); most = max(most, max(c.rub2, c.rub3)); secs += max(c.rub2, c.rub3) > 0.5; tail = max(tail, abs(c.slip)) if c.u > 6 else tail
    return dict(most=most, secs=secs * F, tail=tail)[what]
def sprint(to, old):
    c = Car(0, WET, old); t = 0
    while c.u < to / 3.6 and t < 40: c.go(1, 0, 0); t += F
    return t
def stop(kmh, old, what='m'):
    c = Car(kmh, WET, old); x = c.x; last = 0; swing = []
    for i in range(1200):
        c.go(0, 1, 0)
        if 0.05 < c.u < 1.0: last = max(last, -c.axNow)
        if c.u <= 0.05: swing.append(c.pitchB)
        if len(swing) > 60: break
    return c.x - x if what == 'm' else last / 9.81
def locked(old):
    c = Car(120, WET, old); most = 0
    while c.u > 5: c.go(0, 1, 0); most = max(most, 1 - min(c.w0, c.w1, c.w2, c.w3) * 0.345 / c.u)
    return most * 100
def coast(kmh, old): c = Car(kmh, WET, old); [c.go(0, 0, 0) for _ in range(120)]; return -c.ax / 9.81
def hunting(kmh, old):
    c = Car(kmh, WET, old); on = 1; n = 0; g = c.gear
    for i in range(3600): on = 1 if c.u * 3.6 < kmh - 2 else (0 if c.u * 3.6 > kmh + 2 else on); c.go(on, 0, 0); n += c.gear != g; g = c.gear
    return n * 2
def nod(old):
    c = Car(60, WET, old); [c.go(1, 0, 0) for _ in range(60)]; g = c.gear; most = 0
    for i in range(600):
        p = c.pitchB; k = c.gear; c.go(1, 0, 0)
        if c.gear > k: q = []; [q.append(c.go(1, 0, 0).pitchB) for _ in range(36)]; most = max(most, p - min(q))
    return deg(most)
def revs_fall(old):
    c = Car(60, WET, old)
    while True:
        g = c.gear; r = c.rpm; c.go(1, 0, 0)
        if c.gear > g and g == 2:
            t = 0
            while c.rpm > (c.w2 + c.w3) / 2 * 9.5493 * 1.72 * 3.65 * 1.03 and t < 1: c.go(1, 0, 0); t += F
            return t * 1000
def reverse(old): c = Car(0, WET, old); [c.go(0, 1, 0) for _ in range(360)]; return c.u * 3.6


# ---- 4 the rail
def rail(kmh, angle, old, what, gas=0.3, turn=0, secs=5, help=1.0):
    c = Car(kmh, WET, old, yaw=math.radians(angle), help=help); c.rail(5.52); h = Thumb(old, help); past = -9; jump = 0; twist = 0; back = 0; met = False; start = c.u
    for i in range(int(secs * 120)):
        x, y, a = c.x, c.y, c.yaw; v = math.hypot(c.u, c.v); c.go(gas, 0, h(turn(i * F) if callable(turn) else turn, c.u))
        past = max(past, abs(c.y) + 2.3 * abs(math.sin(c.yaw)) + abs(math.cos(c.yaw)) - 5.52); jump = max(jump, math.hypot(c.x - x, c.y - y) - max(v, math.hypot(c.u, c.v)) * F * 1.02); twist = max(twist, abs(deg(c.yaw - a)))
        met = met or c.railPush > 0; back = max(back, (y - c.y) / F if met else 0)
    return dict(past=past * 1000, jump=jump * 1000, twist=twist, back=back, yaw=abs(deg(c.yaw)), kmh=c.u * 3.6, off=5.52 - 1 - c.y, scrape=c.scrape)[what]
CRASH = [(20, 60), (60, 5), (60, 25), (60, 45), (60, 80), (40, 90), (120, 5), (120, 15), (120, 30), (200, 4), (200, 12), (200, 25), (250, 15)]
def worst(what, old, **k): return max(rail(v, a, old, what, help=q, **k) for v, a in CRASH for q in (0.0, 1.0))


# ---- 5 the body on its springs
def body(old, what):
    c = Car(100, WET, old); got = []
    if what == 'swings':
        [c.go(keep(c, 100), 0, 0, road=[0.02] * 4) for _ in range(1)]; hs = [c.go(keep(c, 100), 0, 0, road=[0.02] * 4).heave - 0.02 for _ in range(240)]; hs = [q - hs[-1] for q in hs]; return -min(0, *hs) * 0 + max(0, *hs) / 0.02 * 100
    for v0, th, br, st in ((0, 1, 0, 0), (200, 0, 1, 0), (120, 0, 1, 1), (150, 0.4, 0, 1), (250, 0.4, 0, 0)):
        c = Car(v0, WET, old); h = Thumb(old)
        for i in range(300): c.road(0, 0, 0.00016 if i > 120 else -0.00016); c.go(th, br, h(st, c.u)); got.append((abs(c.pitchB), abs(c.rollB), abs(c.heave)))
    g = np.array(got).max(0); return {'pitch': deg(g[0]), 'roll': deg(g[1]), 'heave': g[2] * 1000}[what]
def light(old):
    """over a made-up crest at 250 km/h (radius 1.1 km; the kilometre's own is far flatter): the lightest any wheel gets, percent of its load just before"""
    c = Car(250, WET, old); [c.go(keep(c, 250), 0, 0) for _ in range(120)]; a = c.load0 + c.load1 + c.load2 + c.load3; m = a; c.road(0, 0, -0.0009)
    for i in range(120): c.go(keep(c, 250), 0, 0); m = min(m, c.load0 + c.load1 + c.load2 + c.load3)
    return m / a * 100
def wag(old):
    """100 km/h, straight: how much the body moves over the road's waves (degrees of nod, most to least; the waves as DriveMode lays them)"""
    c = Car(100, WET, old); k, q = (1, 1) if old else (0.4, 0.5); out = []
    for i in range(960):
        r = []
        for j in range(4):
            x = 0.92 * (1 if j % 2 == 0 else -1); y = c.x + (1.38 if j < 2 else -1.3); r.append(q * (0.0025 * math.sin(x * .83 + y * .31) * math.sin(y * .67 - x * .22) + 0.001 * math.sin(x * 2.9 + 1.3) * math.sin(y * 3.3 + .4)) + k * (0.006 * math.sin(x * .41 + y * .17) * math.sin(y * .37 - x * .13 + .6) + 0.003 * math.sin(x * 1.07 - y * .52 + 2.1)))
        c.go(keep(c, 100), 0, 0, road=r); out.append(deg(c.pitchB))
    return max(out[240:]) - min(out[240:])


# ---- 6 the camera
class OldEye:
    """The camera of the morning of 24 December: its lines from DriveMode.advance (-old-camera), in the same single numbers."""
    def __init__(s): s.p = None; s.hd = None; s.ax = s.ay = s.t = 0
    def __call__(s, c, z=0.0, climb=0.0, gas=0.0, onG=0.0):
        f = np.float32; x, y = f(c.fx), f(c.fy); sp = math.hypot(c.u, c.v); hd = c.yaw
        if sp > 4: hd += math.atan2(c.v, c.u) * .5 + max(-.09, min(.09, c.r * .22)) * min(1, sp / 15)
        if s.hd is None: s.hd = hd
        s.hd += (hd - s.hd) * (1 - math.exp(-F * 3.6)); e = 1 - math.exp(-F * 2.2); s.ax += (c.ax - s.ax) * e; s.ay += (c.ay - s.ay) * e; back = 5.98 + max(-.4, min(.4, s.ax * .036)) + .25 * min(1, sp / 70); side = max(-.6, min(.6, -s.ay * .02))
        wz = z + 1.9 + max(-.25, min(.12, s.ax * .025)); lz = z + .95
        if s.p is None: s.p = wz; s.l = lz
        s.p += (wz - s.p) * (1 - math.exp(-F * 3)); s.l += (lz - s.l) * (1 - math.exp(-F * 2.5)); ch, sh = math.cos(s.hd), math.sin(s.hd); px, py = f(x - f(ch * back) - f(sh * side)), f(y - f(sh * back) + f(ch * side)); lx, ly = f(x + f(ch * 4 - sh * 1.6)), f(y + f(sh * 4 + ch * 1.6))
        s.t += F; T = s.t; rs = .002 * max(0, min(1, (sp - 40) / 40)) + .009 * onG * min(1, sp / 15); k = c.hit * .06
        ex = f(px + f(k * (math.sin(T * 17.3) * .6 + math.sin(T * 31.7 + 1.3) * .4) + rs * .5 * math.sin(T * 73 + .5))); ez = f(s.p + k * (math.sin(T * 23.1 + .7) * .6 + math.sin(T * 41.9) * .4) + rs * (math.sin(T * 61) * .6 + math.sin(T * 87 + 1.1) * .4)); d = (float(lx - ex), float(ly - py), float(f(s.l) - ez))
        return [0, 0, float(ez) - z, math.atan2(d[1], d[0]), math.atan2(d[2], math.hypot(d[0], d[1])), 0, float(ex) * 39.37, float(py) * 39.37, float(ez) * 39.37]
def tremble(old, kmh, how='straight', what='pixels'):
    """What of the camera's motion is faster than an eye takes for motion (over about 4 Hz), as pixels of the picture for something 5 m from the camera and for all of it"""
    c = Car(kmh, WET, old, x=110.0, y=4100.0, yaw=1.3); e = OldEye() if old else Eye(); c.road(1.3); out = []; gas = 0
    if how == 'rail': c.rail(1.9, 110.0, 4100.0, -math.sin(1.3), math.cos(1.3))
    for i in range(1200):
        z = 9 + 0.001 * math.sin(c.y * 2 * math.pi / 2.5) if kmh else 9.0; gas = (keep(c, kmh) if how != 'gears' else 1) if kmh else 0; on = 1.0 if how == 'shoulder' else 0.0; c.road(1.3, 0, 0, on, 0)
        c.go(gas, 0, 0.25 if how == 'rail' and i > 300 else 0, road=[(0.002 + 0.012 * on) * math.sin(c.y * 1.3 + q) for q in range(4)] if kmh else None); o = e(c, z, 0, gas, *([on] if old else [])); out.append(o[3:5] + [o[6] / 39.37, o[7] / 39.37, o[8] / 39.37])
    a = np.array(out)[360:]; a -= a[0]; n = 30; ker = np.hanning(n + 2)[1:-1]; ker /= ker.sum(); fast = np.stack([(v - np.convolve(np.convolve(v, ker, 'same'), ker, 'same') * 1)[80:-80] for v in a.T]); fast -= np.stack([np.convolve(q, np.ones(61) / 61, 'same') for q in fast]); fast = fast[:, 60:-60]
    along = np.array([math.cos(1.3), math.sin(1.3)]); cross = -fast[2] * along[1] + fast[3] * along[0]; turn = np.abs(fast[:2]).max(); shift = max(np.abs(cross).max(), np.abs(fast[4]).max())
    return {'pixels': (turn + shift / 5) / PIXEL, 'urad': turn * 1e6, 'um': shift * 1e6}[what]
def climbing(old):
    """200 km/h up the kilometre's last hill (5 percent): how far the camera sinks toward the road, cm"""
    c = Car(200, WET, old); e = OldEye() if old else Eye(); z = 9.0; s = 0; most = 0
    for i in range(720): s += (0.05 - s) * 0.02 if i > 120 else 0; z += s * c.u * F; c.go(keep(c, 200), 0, 0); o = e(c, z, s); most = max(most, 1.9 - (o[2] + 5.98 * s if not old else o[2]))
    return most * 100
def overswing(old):
    """in and out of a hard bend at 120: how far the camera's heading swings past, degrees"""
    c = Car(120, WET, old); e = OldEye() if old else Eye(); h = Thumb(old); out = []; way = 0
    for i in range(480): c.go(keep(c, 120), 0, h(1 if i < 96 else 0, c.u)); o = e(c); out.append(o[3] - 0.157); way = max(way, c.yaw + math.atan2(c.v, c.u))
    a = np.unwrap(out); return deg(max(a) - way)


def creep(old, how):
    """at a stand with a thumb on an arrow: how far the car goes in 10 s, mm; `stopped`: after braking from 60 with the brake kept on for 1.3 s; `rail`: beside the steel"""
    c = Car(60 if how == 'stopped' else 0, WET, old); h = Thumb(old); i = 0
    if how == 'stopped':
        while c.u > 0.02 and i < 900: c.go(0, 1, h(1, c.u)); i += 1
        for _ in range(60): c.go(0, 1, h(1, c.u))
    x, y, a = c.x, c.y, c.yaw
    for i in range(100 if how == 'stopped' else 1200): c.go(0, float(how == 'stopped'), h(1 if i % 240 < 120 else -1, c.u))
    return math.hypot(c.x - x, c.y - y) * 1000 + abs(c.yaw - a) * 1000
def backwards(old):
    """the brake let go and pressed again at a stand: s until it goes backwards at 1 m/s"""
    c = Car(0, WET, old); t = 0
    while c.u > -1 and t < 5: c.go(0, 1, 0); t += F
    return t
def crowd(old, n):
    a = people.many(n, 1.0, old); s = a['_s'] / 60; return dict(hits=a['_hits'] / s, hard=a['_hard'] / s, spins=a['spins'], through=a['through the rail'], stuck=a['stuck with the gas held'], snaps=100 * a['snaps round'] / a['_n'], after=100 * a['turns on after the thumb is lifted'] / a['_n'], wrong=a['a wrong number'])


def stress(old, n):
    rnd = random.Random(7); spun = 0; worst = 0
    for k in range(n):
        v0 = rnd.choice((0, 30, 50, 80, 110, 150, 200, 250)); c = Car(v0, rnd.choice((0, 0.3, 0.85)), old); th = Thumb(old); nxt = 0; want = 0; p = (0, 0); gravel = rnd.random() < .25; step = rnd.choice((1, 1, 1, 2, 4)); gl = gr = 0; rails = rnd.random() < .4
        if rails: c.rail(5.52)
        for q in range(960 // step):
            t = q * F * step
            if t >= nxt:
                nxt = t + rnd.choice((.15, .3, .6, 1.2, 2.0)); want = rnd.choice((-1, -1, 0, 1, 1)); z = rnd.random(); p = (1, 0) if z < .45 else ((0, 1) if z < .7 else ((0, 0) if z < .85 else (1, 1)))
                if gravel: gl = rnd.choice((0, 1)); gr = rnd.choice((0, 1))
                c.road(0, 0, 0.0016 * rnd.choice((-1, 0, 1)), gl, gr)
            c.go(p[0], p[1], th(want, c.u, F * step), dt=F * step)
            if not all(math.isfinite(g) for g in (c.u, c.v, c.r, c.x, c.y, c.heave, c.pitchB, c.rollB)) or abs(c.u) > 110 or (rails and abs(c.y) > 6.5): return 1000
            if c.u > 5 and not rails: worst = max(worst, abs(deg(math.atan2(c.v, abs(c.u)))))
    return worst


def rate(old, every):
    """the same thumbs at 120 frames a second and at fewer (or with every fifth frame late): how far apart the car ends, m, after 5 s at 120 km/h"""
    def go(steps):
        c = Car(120, WET, old); h = Thumb(old); t = 0; k = 0
        while t < 5 - 1e-6: n = steps[k % len(steps)]; k += 1; want = 1 if 0.5 <= t % 2.4 < 0.7 else (-1 if 1.4 <= t % 2.4 < 1.6 else 0); c.go(0.4, 0, h(want, c.u, n * F), dt=n * F); t += n * F
        return c.x, c.y
    a, b = go([1]), go(every); return math.hypot(a[0] - b[0], a[1] - b[1])


def main():
    n = 60 if 'quick' in sys.argv else 300; t0 = time.time(); print('%-68s %9s %9s   limits' % ('', 'morning', 'now'))
    print('steering by two arrows')
    for v in (60, 120, 200): show('touch to 0.1 g at %d km/h, ms' % v, lambda o: delay(v, o), None, 60, '%.0f')
    for v in (60, 120, 200): show('a 0.1 s tap at %d km/h leaves the car turned, degrees' % v, lambda o: tap(v, o, 0.1, 'turn'), None, 0.15)
    for v in (60, 120, 200): show('  a 0.1 s tap at %d km/h moves it over by, m' % v, lambda o: tap(v, o, 0.1, 'side'), 0.15, 0.6)
    show('a 0.25 s tap at 120 km/h moves it over by, m', lambda o: tap(120, o, 0.25, 'side'), 0.7, 1.6)
    for v in (60, 120, 200): show('let go after 0.5 s at %d: swings back and forth' % v, lambda o: tap(v, o, 0.5, 'swings'), None, 2, '%.0f')
    for v in (60, 120, 200): show('someone holding the lane through the bends at %d: most off, m' % v, lambda o: lane(v, o), None, {60: .5, 120: .8, 200: 1.6}[v])
    for v in (90, 150): show('hands off in the bends at %d: s until out of the lane' % v, lambda o: hands_off(v, o), 3)
    for v in (60, 120, 200): show('lane change (3.6 m) at %d: s until there and steady' % v, lambda o: change(v, o, 'time'), None, 3.0); show('  lane change at %d: too far by, m' % v, lambda o: change(v, o, 'over'), None, 1.0)
    for v in (60, 120): show('slalom 1.5 m either side at %d: off its line, m rms' % v, lambda o: slalom(v, o), None, 1.2)
    for v in (80, 150): show('tail thrown out at %d, hands off: s until straight' % v, lambda o: slide(v, o), None, 2.0)
    for v in (90, 200, 300): show('drives itself at %d: farthest off the line, m' % v, lambda o: itself(v, o), None, 0.8)
    show('0.8 s of full arrow at 12 km/h turns it, degrees', lambda o: tap(12, o, 0.8, 'turn'), 8, 14)
    show('60 frames a second instead of 120: ends elsewhere by, m', lambda o: rate(o, [2]), None, 0.35); show('every fifth frame late: ends elsewhere by, m', lambda o: rate(o, [1, 1, 1, 1, 2]), None, 0.35)
    for n_, h_, lo_, hi_ in (('full help', 1.0, 1.2, 2.6), ('light', 0.5, 2.4, 4.4), ('no help', 0.0, 3.6, 6.6)): show('full gas from a stand, %s: rear tyres ahead of the road by, m/s' % n_, lambda o, h_=h_: spin(o, h_), lo_, hi_)
    show('  the engine held up at the line, full help: m/s', lambda o: spin(o, 1.0, 1), 2.0, 3.6); show('  how long they rub, s', lambda o: spin(o, 1.0, 0, 'secs'), 0.3, 1.1)
    show('  an arrow held at the start, no help: the tail goes out by, degrees', lambda o: spin(o, 0.0, 1, 'tail', 1), hi=9)
    print('pedals'); show('0 to 100 km/h, s', lambda o: sprint(100, o), 3.2, 3.9); show('0 to 200 km/h, s', lambda o: sprint(200, o), 8, 10); show('100 to 0, m', lambda o: stop(100, o), 24, 33); show('200 to 0, m', lambda o: stop(200, o), 80, 125)
    show('a wheel locks at most by, %', locked, None, 22, '%.0f'); show('the last metre a second before standing, most g', lambda o: stop(60, o, 'g'), None, 1.1); show('off the gas at 100, g', lambda o: coast(100, o), 0.1, 0.25); show('brake held at a stand for 3 s: km/h', reverse, -32, -15)
    print('gears')
    for v in (80, 120, 180): show('gas on and off to hold %d: gear changes a minute' % v, lambda o: hunting(v, o), None, 4, '%.0f')
    show('second to third at full gas: ms until the revs are there', revs_fall, None, 110, '%.0f'); show('  the nose drops by, degrees', nod, 0.08, 0.6)
    print('the rail (13 crashes, 20 to 250 km/h, 4 to 90 degrees)')
    show('past the steel at most, mm', lambda o: worst('past', o), None, 60, '%.0f'); show('a jump beyond its own motion, mm', lambda o: worst('jump', o), None, 1); show('most turn in one frame, degrees', lambda o: worst('twist', o), None, 4); show('goes back from it at most, m/s (full help takes it off the stones)', lambda o: worst('back', o), None, 1.7)
    show('8 s later, gas a third down: farthest from along the road, degrees', lambda o: worst('yaw', o, secs=8), None, 15); show('120 km/h at 10 degrees: speed 5 s later on a third of the gas', lambda o: rail(120, 10, o, 'kmh', help=0.0), 90, 150, '%.0f')
    show('arrow held into the rail at 200, no help, full gas 6 s: km/h', lambda o: rail(200, 3, o, 'kmh', 1, 1, 6, 0.0), 100, 215, '%.0f'); show('into it 2.5 s, 0.3 s away: then stands off the steel by, m', lambda o: rail(120, 3, o, 'off', 0.5, lambda t: 1 if t < 2.5 else (-1 if t < 2.8 else 0)), 0.3)
    print('the body'); show('pushed up 20 mm: it goes past by, %', lambda o: body(o, 'swings'), None, 12, '%.0f'); show('most nod in all, degrees', lambda o: body(o, 'pitch'), 0.4, 2.5); show('most lean, degrees', lambda o: body(o, 'roll'), 0.4, 2.7); show('most rise or fall, mm', lambda o: body(o, 'heave'), None, 50, '%.0f')
    show('a made-up crest of 1.1 km radius at 250: load left, %', light, 50, 97, '%.0f'); show('nods over a good road at 100 km/h, degrees', wag, None, 0.15)
    print('the camera (a pixel is %.0f microradians; faster than 4 Hz, something 5 m away)' % (PIXEL * 1e6))
    for v, how in ((0, 'straight'), (60, 'straight'), (120, 'straight'), (250, 'straight'), (120, 'shoulder'), (120, 'gears'), (120, 'rail')): show('%d km/h, %s: pixels' % (v, how), lambda o: tremble(o, v, how), None, 0 if v == 0 else (0.1 if how == 'straight' else 0.5), '%.3f')
    for w, l in (('urad', 52), ('um', 260)): show('  120 km/h, straight: %s' % {'urad': 'microradians', 'um': 'micrometres'}[w], lambda o: tremble(o, 120, 'straight', w), None, l, '%.1f')
    show('sinks on the hill at 200 km/h, cm', climbing, -5, 12, '%.0f'); show('swings past after a bend, degrees', overswing, None, 3)
    print('at a stand'); show('arrows pressed for 10 s: moves by, mm', lambda o: creep(o, 'arrows'), None, 0.01); show('braked to a stop, brake kept on for 1.3 s: moves by, mm', lambda o: creep(o, 'stopped'), None, 1); show('brake pressed at a stand: s until it goes back at 1 m/s', backwards, 0.3, 1.2)
    k = 3 if 'quick' in sys.argv else 8; got = {o: crowd(o, k) for o in (True, False)}; print('beginners, %d random drives of 10 s with everything pressed anyhow (drive_people.py)' % (k * 36))
    for n_, w_, hi in (('against a rail, a minute', 'hits', 9), ('  hard (over 2.5 m/s), a minute', 'hard', 3), ('spins', 'spins', 0), ('pressed through a rail', 'through', 0), ('stuck with the gas held', 'stuck', 0), ('snaps round, % of the drives', 'snaps', 2), ('turns on after the thumb is lifted, %', 'after', 3), ('wrong numbers', 'wrong', 0)): show(n_, lambda o: got[o][w_], None, hi, '%.1f')
    print('random drives'); show('%d of 8 s: most slip off the rails, degrees (over 30 a spin; 1000: a wrong number, or through a rail)' % n, lambda o: stress(o, n), None, 25, '%.1f')
    c = Car(120, WET); h = Thumb(); e = Eye(); t = time.time(); [(c.go(0.5, 0, h(0, c.u)), e(c)) for _ in range(5000)]; print('  one frame of car, hands and camera on this computer, Python around it: %.0f microseconds' % ((time.time() - t) / 5000 * 1e6))
    print('%s, %.0f s' % ('ALL IN' if not bad else 'OUT: ' + '; '.join(bad), time.time() - t0)); sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
