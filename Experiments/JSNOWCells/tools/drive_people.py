"""Beginners: many random drives with two thumbs on a road with the game's bends, rails and shoulders, through the phone's own Swift. Counts whatever would feel
wrong: spins, snaps, a car that turns against the thumb or goes on turning after it, one that is stuck, pressed through a rail, thrown at a rail.
  python3 drive_people.py [drives of each kind and speed] [full light off morning]"""
import collections, math, random, sys, time
from drive_port import Car, Thumb, Eye, Route
F = 1 / 120; KINDS = ('mash', 'tap', 'hold', 'saw', 'trail', 'stops'); SPEEDS = (0, 40, 80, 130, 200, 250)
ROUTE = Route(lambda q: 0.0018 * math.sin(q / 170) + 0.0005 * math.sin(q / 61), length=3500)


class World:
    """A car on the road, as DriveMode ties it to rails (5.52 m either side of the middle, which lies 1.8 m left of the route), shoulders and camera."""
    def __init__(s, kmh, help=1.0, old=False, start=200, lane=0.0, wet=0.3, off=0.0):
        r = ROUTE; s.i = start; a = r.yaw[s.i]; s.c = Car(kmh, wet, old, r.x[s.i] - math.sin(a) * lane, r.y[s.i] + math.cos(a) * lane, a + off, help); s.h = Thumb(old, help); s.e = Eye(); s.ask = 0; s.near()
    def near(s):
        r = ROUTE; r.i = s.i; s.yaw, s.k, s.lat, s.s = r.at(s.c.x, s.c.y); s.i = r.i; d = s.c.yaw - s.yaw; s.head = math.atan2(math.sin(d), math.cos(d)); mid = s.lat - 1.8; s.gl = float(mid + 0.93 > 4); s.gr = float(mid - 0.93 < -4)
    def go(s, th, br, want, steps=1):
        c = s.c; dt = min(steps * F, 0.05); n = (-math.sin(s.yaw), math.cos(s.yaw)); mx, my = c.x + n[0] * (1.8 - s.lat), c.y + n[1] * (1.8 - s.lat); c.road(s.yaw, s.k, 0.0, s.gl, s.gr); c.rail(5.52, mx, my, *n)
        s.ask = s.h(want, c.u, dt); c.go(th, br, s.ask, dt=dt); s.near(); d = s.e(c, 0, 0, th, dt=dt)[3] - c.yaw; s.cam = math.degrees(math.atan2(math.sin(d), math.cos(d))); return c


def thumbs(rnd, kind, secs):
    out = []; t = 0; want = 0
    while t < secs:
        z = rnd.random(); g, b = 1, 0
        if kind == 'mash': want = rnd.choice((-1, 0, 1)); g = int(rnd.random() < 0.6); b = int(rnd.random() < 0.25); d = rnd.choice((0.08, 0.15, 0.3, 0.6, 1.2))
        elif kind == 'tap': want = rnd.choice((-1, 1)) if want == 0 else 0; d = rnd.uniform(0.06, 0.25) if want else rnd.uniform(0.1, 0.8)
        elif kind == 'hold': want = rnd.choice((-1, 1)) if z < 0.6 else 0; g = int(rnd.random() < 0.8); d = rnd.uniform(0.5, 2.5)
        elif kind == 'saw': want = -want if want else rnd.choice((-1, 1)); d = rnd.uniform(0.15, 0.6)
        elif kind == 'trail': want = rnd.choice((-1, 1)) if z < 0.7 else 0; b = int(rnd.random() < 0.6); g = int(rnd.random() < 0.4); d = rnd.uniform(0.2, 1.2)
        else: want = rnd.choice((-1, 0, 0, 1)); b = int(z < 0.5); g = 1 - b; d = rnd.uniform(0.8, 3.0)                    # stops and goes, brake held at the stand
        out.append((t, want, g, b)); t += d
    return out


def drive(kind, kmh, rnd, help=1.0, old=False, secs=10, rough=False):
    w = World(kmh, help, old, rnd.randrange(100, 1200), rnd.uniform(-1, 3)); c = w.c; plan = thumbs(rnd, kind, secs); j = 0; t = 0; bad = collections.Counter(); log = []; pr = 0; since = 9; was = 0; clear = 9; stuck = 0
    while t < secs:
        while j + 1 < len(plan) and plan[j + 1][0] <= t: j += 1
        _, want, g, b = plan[j]; n = (rnd.choice((1, 1, 1, 1, 2, 2, 3, 6)) if rnd.random() < 0.995 else 36) if rough else 1; dt = min(n * F, 0.05); w.go(g, b, want, n); t += n * F
        clear = 0 if c.railPush > 0 else clear + dt; since = 0 if want != was else since + dt; was = want; slip = math.degrees(math.atan2(c.v, max(c.u, 3))); acc = math.degrees(c.r - pr) / dt; pr = c.r; own = c.r - w.k * c.u; free = clear > 0.6 and c.u > 8
        log.append(dict(t=t, want=want, g=g, b=b, kmh=c.u * 3.6, r=math.degrees(c.r), slip=slip, lat=w.lat, head=math.degrees(w.head), steer=math.degrees(c.steer), ask=w.ask, rail=c.railPush, hit=c.hit, stones=w.gl + w.gr, ay=c.ay, acc=acc, cam=w.cam))
        if not math.isfinite(c.u + c.v + c.r + c.x + c.heave): bad['a wrong number'] = 1; break
        if free and abs(slip) > 12: bad['slides over 12 degrees'] = 1
        if free and abs(slip) > 30: bad['spins'] = 1
        if free and abs(acc) > (500 if c.u > 14 else 800): bad['snaps round'] = 1
        if free and since > 0.45 and own * want < -0.05 and w.head * want < 0.01 and (w.lat - 1.8) * want < 3.2:          # (beside the rail it is held into, it lines up with it)
            bad['turns against a held arrow'] = 1
        if free and since > 0.3 and want == 0 and abs(own) > 0.2 and own * w.head > 0 and own * (w.lat - 1.8) > (0 if abs(w.lat - 1.8) > 2.9 else -9):          # (full help brings it back off the stones)
            bad['turns on after the thumb is lifted'] = 1
        if abs(w.cam) > 25 and c.u > 3: bad['the camera falls 25 degrees behind'] = 1
        if abs(c.pitchB) > 0.0425 or abs(c.rollB) > 0.0455 or abs(c.heave) > 0.045: bad['the body leaves its picture'] = 1
        stuck = stuck + dt if g and not b and abs(c.u) < 1 else 0
        if stuck > 3: bad['stuck with the gas held'] = 1
        if abs(w.lat - 1.8) > 5.52 - 1 + 0.3: bad['through the rail'] = 1
    hs = [max(q['hit'] for q in log[i:i + 3]) for i, (p, q) in enumerate(zip(log, log[1:])) if p['hit'] <= 0.1 < q['hit']]; bad['_hits'] = len(hs); bad['_hard'] = sum(h > 0.5 for h in hs); bad['_s'] = t
    return bad, log


def many(n, help=1.0, old=False, kinds=KINDS, show=False):
    all_ = collections.Counter()
    for kind in kinds:
        rnd = random.Random(5); tot = collections.Counter(); m = 0
        for k in range(n):
            for v in SPEEDS: tot.update(drive(kind, v, rnd, help, old, rough=k % 3 == 0)[0]); m += 1
        if show: print('  %-6s %4d drives, against a rail %4.1f a minute, hard %4.1f; %s' % (kind, m, tot['_hits'] / tot['_s'] * 60, tot['_hard'] / tot['_s'] * 60, ', '.join('%s %.1f%%' % (a, 100 * q / m) for a, q in tot.most_common() if a[0] != '_') or 'nothing else'))
        all_.update(tot); all_['_n'] += m
    return all_


if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10; t0 = time.time()
    for name, h, o in (('full', 1.0, False), ('light', 0.5, False), ('off', 0.0, False), ('morning', 0.0, True)):
        if len(sys.argv) < 3 or name in sys.argv[2:]: print({'morning': '-old-feel'}.get(name, 'steering help ' + name)); many(n, h, o, show=True)
    print('%.0f s' % (time.time() - t0))
