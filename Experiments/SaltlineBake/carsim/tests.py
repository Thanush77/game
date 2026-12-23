# The car's numbers, from the line-for-line copy of DriveCar (car.py; car_before.py is the car as it was on 23 December, 10:00).
#   python3 tests.py            both, side by side
import math, json, sys, importlib
def run(mod, wet):
    M = importlib.import_module(mod); out = {}
    def new(kmh=0.0):
        c = M.Car(); c.wet = wet; c.u = kmh / 3.6; return c
    dt = 1 / 480.0
    # 0-100 and 0-200 km/h
    c = new(); t = 0; t100 = t200 = None
    while t < 30 and t200 is None:
        c.step(dt, 1, 0, 0); t += dt
        if t100 is None and c.u * 3.6 >= 100: t100 = t
        if c.u * 3.6 >= 200: t200 = t
    out['0-100 s'] = t100; out['0-200 s'] = t200
    c = new(); t = 0
    while t < 60: c.step(dt, 1, 0, 0); t += dt
    out['top km/h'] = c.u * 3.6
    # 100-0 and 200-0
    for v0 in (100, 200):
        c = new(v0); t = 0; x0 = c.pos[0]; pk = 0
        for _ in range(int(0.5 / dt)): c.step(dt, 0.3, 0, 0)
        x0 = c.pos[0]; c.u = v0 / 3.6
        while c.u > 0.3 and t < 20: c.step(dt, 0, 1, 0); t += dt; pk = max(pk, -c.ax / 9.81)
        out['%d-0 m' % v0] = c.pos[0] - x0; out['%d-0 peak g' % v0] = pk
    # steady cornering: hold the arrow, the most side force held for a second
    for v0 in (60, 100, 150):
        c = new(v0); t = 0; gs = []; slip = 0
        while t < 6:
            th = min(1, max(0, (v0 / 3.6 - c.u) * 0.4)); c.step(dt, th, 0, 1); t += dt
            if t > 3: gs.append(abs(c.ay) / 9.81); slip = max(slip, abs(math.degrees(math.atan2(c.v, max(abs(c.u), 1)))))
        out['hold %d: g' % v0] = sum(gs) / len(gs); out['hold %d: slip deg' % v0] = slip
    # lane change at 100: arrow left 0.4 s, right 0.4 s (the arrow eased as the game eases it)
    def arrows(v0, held, T, th_fn=None):
        c = new(v0); arrow = 0.0; t = 0; fd = 1 / 120.0; log = []
        while t < T:
            want = held(t)
            if abs(want) > abs(arrow) + 1e-4 and want * arrow >= 0: arrow += (want - arrow) * (1 - math.exp(-fd / 0.4))
            else: arrow += max(-fd * 5, min(fd * 5, want - arrow))
            th, br = th_fn(t, c) if th_fn else (min(1, max(0, (v0 / 3.6 - c.u) * 0.4)), 0)
            for _ in range(4): c.step(fd / 4, th, br, arrow)
            t += fd; log.append((t, c.pos[1], math.degrees(c.yaw), math.degrees(math.atan2(c.v, max(abs(c.u), 1))), c.ay / 9.81, c.u * 3.6))
        return log
    lc = arrows(100, lambda t: 1 if t < 0.4 else (-1 if 0.5 < t < 0.9 else 0), 3.0)
    out['lane change 100: sideways m'] = lc[-1][1]; out['lane change 100: heading left over deg'] = lc[-1][2]; out['lane change 100: worst slip deg'] = max(abs(x[3]) for x in lc)
    # lift off the throttle in the middle of a bend at 150, and brake hard in a bend at 150
    lo = arrows(150, lambda t: 1, 6.0, th_fn=lambda t, c: ((min(1, max(0, (150 / 3.6 - c.u) * 0.4)), 0) if t < 3 else (0, 0)))
    out['lift-off in a bend at 150: worst slip deg'] = max(abs(x[3]) for x in lo if x[0] > 3)
    bb = arrows(150, lambda t: 1, 6.0, th_fn=lambda t, c: ((min(1, max(0, (150 / 3.6 - c.u) * 0.4)), 0) if t < 3 else (0, 1)))
    out['brake in a bend at 150: worst slip deg'] = max(abs(x[3]) for x in bb if x[0] > 3)
    # full throttle out of a slow bend (40 km/h, arrow held)
    po = arrows(40, lambda t: 1, 5.0, th_fn=lambda t, c: (1, 0) if t > 1.5 else (0.2, 0))
    out['power in a bend from 40: worst slip deg'] = max(abs(x[3]) for x in po)
    # the self-driving lap of the kilometre, as the game steers it (pure pursuit, 14 points ahead), at 90 and 200 km/h
    R = json.load(open(__file__.rsplit('/', 1)[0] + '/route.json'))
    for kmh in (90, 200):
        c = new(kmh); c.pos = [R[0][0], R[0][1]]; c.yaw = R[0][2]; idx = 0; fd = 1 / 120.0; worst = 0; gmax = 0; t = 0
        while idx < len(R) - 20 and t < 120:
            lo_, hi_ = max(0, idx - 60), min(len(R) - 1, idx + 60)
            idx = min(range(lo_, hi_ + 1), key=lambda i: (R[i][0] - c.pos[0]) ** 2 + (R[i][1] - c.pos[1]) ** 2)
            a_ = R[min(len(R) - 1, idx + 14)]; to = (a_[0] - c.pos[0], a_[1] - c.pos[1]); d = math.atan2(to[1], to[0]) - c.yaw; d = math.atan2(math.sin(d), math.cos(d))
            la = max(math.hypot(*to), 3); bend = math.atan(2 * (c.a + c.b) * math.sin(d) / la)
            steer = max(-1, min(1, bend * 1.15 / max(M.lock_at(c, abs(c.u)), 0.01))); tg = kmh / 3.6
            th = min(1, (tg - c.u) * 0.4) if c.u < tg else 0; br = 0.3 if c.u > tg + 3 else 0
            for _ in range(4): c.step(fd / 4, th, br, steer)
            t += fd; r_ = R[idx]; lat = -(c.pos[0] - r_[0]) * math.sin(r_[2]) + (c.pos[1] - r_[1]) * math.cos(r_[2])
            if idx > 30: worst = max(worst, abs(lat)); gmax = max(gmax, abs(c.ay) / 9.81)
        out['self-driving %d: worst off line m' % kmh] = worst; out['self-driving %d: most g' % kmh] = gmax
    return out
if __name__ == '__main__':
    mods = sys.argv[1:] or ['car_before', 'car']
    for wet in (0.0, 0.8):
        res = [run(m, wet) for m in mods]
        print('\nwet = %.1f %s' % (wet, ' | '.join(mods)))
        for k in res[0]: print('  %-44s %s' % (k, '   '.join('%8.2f' % (r[k] if r[k] is not None else -1) for r in res)))
