"""What the player SEES of the driving: hands, steering wheel and front tyres, the body's weight, the camera; and the engine at the line. The phone's own Swift (drive_port.py) on the game's own road.
  python3 drive_seen.py openworld-poses.json [drive-log.csv ...]          (logs: the phone's black box; the player's own drives, not the self-driving test's)
An error when a number leaves its limits."""
import math, sys
import numpy as np
from drive_port import Car, Seen, Eye, Thumb
from drive_replay import Drive, Road
import drive_log
F = 1 / 120; deg = math.degrees; bad = []
def say(name, v, lo=None, hi=None, unit=''):
    out = (lo is not None and v < lo) or (hi is not None and v > hi); bad.append(name) if out else None
    print('  %-96s %9.3f %-7s %s' % (name, v, unit, '' if lo is None and hi is None else ('OUT' if out else 'ok')))


def alone(road):
    """No arrow at all, on the game's own road: how far the car itself turns its wheels, and what is shown of it."""
    print('nothing pressed left or right (degrees): what the car itself steers | what is seen of it')
    def one(name, help, kmh, secs, th, br, side=0.0, head=0.0, kick=None, under=None, moving=False):
        w = Drive(road, help); w.start(200, side, kmh, head); s = Seen(); most = seen = 0.0; back = 0.0
        for i in range(int(secs * 120)):
            if kick and i == 60: w.c.kick(*kick)
            gas = th if th is not None else max(0, min(1, (kmh / 3.6 - w.c.u) * 0.4 + 0.1))
            if under: w.under = under
            c = w.go(gas, br, 0); a = s.wheel(0.0, c.u); most = max(most, abs(c.steer)); seen = max(seen, abs(a)); back = min(back, c.u)
        print('  %-70s %7.2f | %g%s' % (name, deg(most), deg(seen), '   (backwards at %.0f km/h)' % (-back * 3.6) if back < -0.5 else '')); return seen
    worst = 0
    for h, n in ((1.0, 'full help'), (0.5, 'light help'), (0.0, 'no help')):
        for v in (60, 150, 300): worst = max(worst, one('%s, %d km/h, 25 s through the bends' % (n, v), h, v, 25 if v < 300 else 12, None, 0))
        worst = max(worst, one('%s, one side on the stones, 80 km/h' % n, h, 80, 6, None, 0, side=4.9), one('%s, the road leaning 3 degrees, 100 km/h' % n, h, 100, 6, None, 0, under=[0.05, -0.05, 0.05, -0.05]),
                    one('%s, tail knocked out at 120 km/h (the car steers into the slide)' % n, h, 120, 4, None, 0, kick=(3.0, 0.8)), one('%s, askew to the road, braking from 150 to a stand, then backwards' % n, h, 150, 9, 0, 1, head=0.06), one('%s, standing' % n, h, 0, 3, 0, 0))
    say('the most ever seen without an arrow, degrees', deg(worst), hi=0)


def logs(files):
    for f in files:
        d = drive_log.read(f); mine = (d['state'].astype(int) & 8) == 0; b = d['buttons'].astype(int); t = d['t']; s = Seen(); h = Thumb(); off = 9.0; real = seen = pressed = 0.0; moved = 0.0; n = 0
        for i in range(1, len(t)):
            if not mine[i]: continue
            want = (b[i] & 1) - (b[i] >> 1 & 1); k = max(1, min(12, int((t[i] - t[i - 1]) * 120 + 0.5)))
            for _ in range(k): a = s.wheel(h(want, d['kmh'][i] / 3.6), d['kmh'][i] / 3.6)
            off = 0 if want else off + k * F; n += 1
            if off > 0.5: real = max(real, abs(d['wheel_deg'][i])); seen = max(seen, abs(deg(a))); moved += k * F * (abs(d['wheel_deg'][i]) > 0.5)
            else: pressed = max(pressed, abs(deg(a)))
        if n: print('  %s\n    his drive, %.0f s: with no arrow for half a second the car itself steered by up to %.1f degrees (over half a degree for %.0f s); seen %g; with an arrow seen up to %.1f' % (f, n / 60, real, moved, seen, pressed)); say('seen without an arrow, degrees', seen, hi=0)


def arrows():
    print('an arrow held for a second, then let go')
    for v in (0, 50, 100, 200, 300, -20):
        c = Car(max(0, v), 0.3); s = Seen(); h = Thumb(); u = v / 3.6
        if v < 0: [c.go(0, 1, 0) for _ in range(300)]; u = c.u
        got = []; yaw0 = c.yaw
        for i in range(300):
            want = 1 if i < 120 else 0; th, br = (max(0, min(1, (u - c.u) * 0.4 + 0.1)), 0) if v >= 0 else (0, 0.5); ask = h(want, c.u); c.road(0, 0, 0); c.go(th if v else 0, br if v else 0, ask); got.append(deg(s.wheel(ask, c.u))); 
            if i == 119: turned = deg(c.yaw - yaw0)
        g = np.array(got); top = g[:120].max(); half = np.argmax(g > top / 2) * F * 1000; gone = np.argmax(g[120:] == 0) * F * 1000 if (g[120:] == 0).any() else 9999
        print('  %4d km/h: up to %5.1f degrees, half of it after %3.0f ms; let go: straight after %3.0f ms, past the middle by %.2f; the car turned %+.1f degrees in that second' % (v, top, half, gone, max(0, -g.min()), turned))
        if v >= 0: say('  half way within, ms', half, 20, 130)
        say('  back to straight within, ms', gone, 60, 450); say('  past the middle, degrees', max(0, -g.min()), hi=0)
        if v: say('  the car goes the way the wheels point (1: yes)', float(np.sign(turned) == np.sign(v)), 1)


def body():
    print('the body as it is seen (degrees): the springs alone | with the weight shown')
    for name, v, th, br, st in (('full gas from a stand', 0, 1, 0, 0), ('brakes from 200', 200, 0, 1, 0), ('a full bend at 120', 120, 0.5, 0, 1), ('a full bend at 250', 250, 0.6, 0, 1), ('brakes and a bend from 160', 160, 0, 1, 1)):
        c = Car(v, 0.3, help=0.0); a, b = Seen(False), Seen(True); h = Thumb(help=0.0); A, B = [], []
        for i in range(240): c.go(th, br, h(st, c.u)); A.append(a.body(c)); B.append(b.body(c))
        A, B = np.abs(np.array(A)), np.array(B); low = np.where(B[:, 0] < 0, -1.38 * B[:, 0], 1.55 * B[:, 0]) + 0.93 * np.abs(B[:, 1]) - B[:, 2]; B = np.abs(B)
        print('  %-28s nod %.2f | %.2f   lean %.2f | %.2f   lowest corner of the body comes down %.0f mm' % (name, deg(A[:, 0].max()), deg(B[:, 0].max()), deg(A[:, 1].max()), deg(B[:, 1].max()), low.max() * 1000)); say('  tyre through the arch: air left of 29 mm', 29 - low.max() * 1000, 0)
    # does it tremble? a steady 100 and 300 on the waves of the road: the same as without it
    for v in (100, 300):
        c = Car(v, 0.3); a, b = Seen(False), Seen(True); A, B = [], []
        for i in range(960):
            r = [0.4 * 0.5 * (0.006 * math.sin((c.x + (1.38 if j < 2 else -1.3)) * .41) + 0.003 * math.sin((c.x + (1.38 if j < 2 else -1.3)) * 1.07 + 2.1)) for j in range(4)]; c.go(max(0, min(1, (v / 3.6 - c.u) * 0.4 + 0.2)), 0, 0, road=r); A.append(a.body(c)); B.append(b.body(c))
        q = lambda x: deg(np.ptp(np.array(x)[360:, 0])); say('steady %d km/h on the road\'s waves: nod to and fro more than before by, degrees' % v, q(B) - q(A), hi=0.03)
    c = Car(120, 0.3); b = Seen(True); [(c.go(0, 1, 0), b.body(c)) for _ in range(90)]; p = []
    for _ in range(240): c.go(0, 0, 0); p.append(deg(b.body(c)[0]))
    p = np.array(p) - p[-1]; say('off the brakes: the nose swings past level by, degrees', p.max(), hi=0.12)
    c = Car(150, 0.3); b = Seen(True); q = []
    while c.u > 0.02 and len(q) < 900: c.go(0, 1, 0); q.append(b.body(c)[0])
    for _ in range(170): c.go(0, 1, 0); q.append(b.body(c)[0])
    say('stopped, brake held: the body still moves in the second second by, degrees', deg(np.ptp(np.array(q)[-60:])), hi=0.01)


def camera():
    print('the camera')
    c = Car(60, 0.3); e = Eye(); [e(c) for _ in range(240)]; c.yaw += 0.1; got = [e(c)[9] for _ in range(240)]; g = np.array(got) - got[0]; k = lambda q: np.argmax(np.array(got) > q * 0.1) * F * 1000
    say('the car turned at a blow: the camera has gone half of it after, ms', k(0.5), 150, 400); say('    nine tenths after, ms', k(0.9), 300, 800); say('    past it by, %', max(0, (max(got) / 0.1 - 1) * 100), hi=1)
    for v in (0, 100, 300):                               # the swipe's way home (DriveMode's lines, copied by hand)
        sp = v / 3.6; hurry = min(1, max(0, (sp - 14) / 28)); 
        for new in (False, True):
            wait, w = (1.4 - 0.7 * hurry, 2.1 + 0.9 * hurry) if new else (1.4, 2.0976); y = math.radians(90); r = 0; t = wait
            while abs(y) > math.radians(5) and v: r += (-w * w * y - 2 * w * r) * F; y += r * F; t += F
            if v: print('  a look to the side by 90 degrees at %d km/h, let go: back behind the car (within 5 degrees) after %.1f s, %3.0f m (%s)' % (v, t, t * sp, 'now' if new else 'before'))


def line():
    print('at the line, GAS pressed for a second and a half, then let go')
    c = Car(0, 0.3); r = []
    for i in range(480): c.road(0, 0, 0, 0, 0, True); c.L.car_revs(c.c, 1.0 if 60 <= i < 240 else 0.0); c.go(0, 1, 0); r.append((c.rpm, c.pull, c.x, c.rollB))
    r = np.array(r); say('revs reached', r[:, 0].max(), 6000, 7600); say('  three quarters of the way after, ms', (np.argmax(r[:, 0] > 900 + 0.75 * (r[:, 0].max() - 900)) - 60) * F * 1000, 100, 600); say('  back under 1500 after, ms', np.argmax(r[240:, 0] < 1500) * F * 1000, 300, 1600)
    say('  the car moves by, mm', abs(np.ptp(r[:, 2])) * 1000, hi=0.5); say('  the body rocks by, degrees', deg(np.ptp(r[:, 3])), 0.005, 0.3)
    c.L.car_revs(c.c, 0.0); c.road(); t = 0
    while c.u < 27.78 and t < 9: c.go(1, 0, 0); t += F
    say('GO: 0 to 100 km/h, s', t, 3.2, 3.6)
    c = Car(150, 0.3); g = c.gear; pull = []
    while c.gear == g: c.go(0, 1, 0)
    for _ in range(24): pull.append(c.pull); c.go(0, 1, 0)
    say('a change down: how far open the engine sounds (0 before)', max(pull), 0.4, 0.8)


if __name__ == '__main__':
    road = Road(sys.argv[1]); alone(road); logs(sys.argv[2:]); arrows(); body(); camera(); line(); print('ALL IN' if not bad else 'OUT: ' + '; '.join(bad)); sys.exit(1 if bad else 0)
