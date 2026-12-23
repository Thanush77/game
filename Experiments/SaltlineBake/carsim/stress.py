# What a thumb can do to the car: random arrows, throttle and brake, at every speed, dry and wet, on asphalt and with wheels on
# the gravel. The worst angle between where the car points and where it goes (a spin is 30 degrees and more).
#   python3 stress.py [module ...]
import math, random, sys, importlib
def stress(mod, wet, n=400, seed=7):
    M = importlib.import_module(mod); rnd = random.Random(seed); worst = 0; over15 = 0; over30 = 0; case = None
    for k in range(n):
        c = M.Car(); c.wet = wet; v0 = rnd.choice((30, 50, 80, 110, 150, 200, 250)); c.u = v0 / 3.6; arrow = 0.0; fd = 1 / 60.0; t = 0; w = 0
        gravel = rnd.random() < 0.25; nxt = 0; want = 0; th = 0.5; br = 0
        while t < 8:
            if t >= nxt:
                nxt = t + rnd.choice((0.15, 0.3, 0.6, 1.2, 2.0)); want = rnd.choice((-1, -1, 0, 1, 1)); p = rnd.random()
                th, br = (1, 0) if p < 0.45 else ((0, 1) if p < 0.7 else ((0, 0) if p < 0.85 else (1, 1)))
                if gravel: g = rnd.choice((0, 1, 2)); c.surface = 1 - 0.2 * g; c.dragExtra = 650 * g; c.pull = rnd.choice((-1, 1)) * 650 * 0.93 * (g == 1)
            if abs(want) > abs(arrow) + 1e-4 and want * arrow >= 0: arrow += (want - arrow) * (1 - math.exp(-fd / 0.4))
            else: arrow += max(-fd * 5, min(fd * 5, want - arrow))
            for _ in range(4): c.step(fd / 4, th, br, arrow)
            t += fd
            if abs(c.u) > 5: w = max(w, abs(math.degrees(math.atan2(c.v, abs(c.u)))))
        if w > worst: worst = w; case = (k, v0, gravel)
        over15 += w > 15; over30 += w > 30
    return worst, over15, over30, case
if __name__ == '__main__':
    for m in (sys.argv[1:] or ['car_before', 'car']):
        for wet in (0.0, 0.3, 0.85):
            print('%-11s wet %.2f: worst slip %5.1f deg; runs over 15 deg: %d, over 30 deg: %d of 400  %s' % ((m, wet) + stress(m, wet)))
