"""A drive from the phone's black box (drive-log.csv) driven again: the same buttons at the same moments, the game's own road, the phone's own Swift (drive_port.py).
  python3 drive_replay.py LOG openworld-poses.json [index.json] [picture.png]
as the car was at noon of 24 December (-noon-car) beside as it is now, with each steering help; an error when a number of now leaves its limits. LOG: Andrew's first drive by
hand is data/drive-20261224.csv.gz (the columns used here). index.json: the list of the cloud's pictures of the kilometre: how the camera stays within them.
Two ways, because a car that drives better ends up elsewhere, and a thumb does what the picture asks for:
  replay   his buttons as they were, also where they answered to a drift that is no more
  thumb    his way of driving (short taps, two to three a second, only when the car is more than 0.7 m from where it was to be), answering to the car of today
  none     the gas held as he held it, no arrow at all"""
import json, math, sys
import numpy as np
from drive_port import Car, Thumb, Eye
import drive_log
F = 1 / 120; deg = math.degrees


class Road:
    """DriveRoute of Drive.swift: directions, bends and the rails' line along the road, smoothed in the same way."""
    def __init__(s, path):
        P = [q for q in json.load(open(path))['path'] if len(q['origin']) == 3]; p = np.array([q['origin'] for q in P], float) / 39.37; s.yaw = np.radians([q['angles'][1] for q in P]); s.x, s.y = p[:, 0], p[:, 1]
        s.s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(s.x), np.diff(s.y)))]); s.n = len(p); s.turn = np.unwrap(s.yaw); s.bend = s.fit(s.turn, 12); s.lx = s.fit(s.x, 6, True); s.ly = s.fit(s.y, 6, True); s.z = s.fit(p[:, 2], 20, True); s.calm = s.fit(s.turn, 25, True); s.climb = s.fit(p[:, 2], 20); s.crest = s.fit(s.climb, 20)
    def fit(s, v, reach, value=False):
        out = np.zeros(s.n)
        for k in range(s.n):
            m = np.abs(s.s - s.s[k]) < reach; x = s.s[m] - s.s[k]; w = 1 - (x / reach) ** 2; d = v[m] - v[k]; sw, sx, sv, sxx, sxv = w.sum(), (w * x).sum(), (w * d).sum(), (w * x * x).sum(), (w * x * d).sum(); u = sw * sxx - sx * sx
            out[k] = (v[k] + ((sv * sxx - sx * sxv) / u if u > 1e-4 else 0)) if value else ((sw * sxv - sx * sv) / u if u > 1e-4 else 0)
        return out
    def near(s, x, y, i): a, b = max(0, i - 60), min(s.n, i + 61); return a + int(((s.x[a:b] - x) ** 2 + (s.y[a:b] - y) ** 2).argmin())
    def at(s, x, y, k):
        a = (x - s.x[k]) * math.cos(s.yaw[k]) + (y - s.y[k]) * math.sin(s.yaw[k]); j = max(0, min(s.n - 1, k + (1 if a > 0 else -1))); t = min(1, abs(a) / max(0.01, abs(s.s[j] - s.s[k]))) if j != k else 0
        mix = lambda v: v[k] + (v[j] - v[k]) * t
        s.now = (mix(s.climb), mix(s.z)); return mix(s.turn), mix(s.bend), mix(s.lx), mix(s.ly), s.s[k] + a, mix(s.crest)
    def bend_at(s, m): return float(np.interp(m, s.s, s.bend))


class Views:
    """What the cloud's pictures let the camera do (Playback.hold and Playback.choose, their lines): index.json of the kilometre."""
    def __init__(s, path):
        j = json.load(open(path)); V = j['views']; s.p, s.f, s.r = (np.array([v[k] for v in V]) for k in ('pos', 'forward', 'right')); s.P, s.F, s.R = s.p.tolist(), s.f.tolist(), s.r.tolist(); s.n = len(V); s.last = 0; s.T = (j['tanH'], j['tanV'])
    def stand(s, e):
        d = lambda k: (e[0] - s.P[k][0]) * s.F[k][0] + (e[1] - s.P[k][1]) * s.F[k][1] + (e[2] - s.P[k][2]) * s.F[k][2]; a = min(range(max(0, s.last - 12), min(s.n, s.last + 13)), key=lambda k: (e[0] - s.P[k][0]) ** 2 + (e[1] - s.P[k][1]) ** 2)
        if (e[0] - s.P[a][0]) ** 2 + (e[1] - s.P[a][1]) ** 2 > 900: a = int(((s.p[:, :2] - np.array(e[:2])) ** 2).sum(1).argmin())
        s.last = a
        if d(a) < 0: a -= 1
        while a >= 0 and a + 1 < s.n and d(a + 1) >= 0: a += 1
        if a < 0 or a + 1 >= s.n: return None
        A, B = s.P[a], s.P[a + 1]; g = [B[i] - A[i] for i in range(3)]; t = max(0, min(1, sum((e[i] - A[i]) * g[i] for i in range(3)) / sum(q * q for q in g))); return a, t, [e[i] - A[i] - g[i] * t for i in range(3)]
    def room(s, fov): h = math.tan(math.radians(fov / 2)); return max(0.05, math.atan(s.T[0]) - math.atan(h * 2868 / 1320) + 0.03), max(0.03, math.atan(s.T[1]) - math.atan(h) + 0.02)
    def hold(s, e, yaw, pitch, fov):
        q = s.stand(e)
        if not q: return e, 0, 0
        lean = lambda x, f, m: x if abs(x) <= f else math.copysign(f + (m - f) * math.tanh((abs(x) - f) / (m - f)), x); a, t, off = q; R = s.R[a]; side = off[0] * R[0] + off[1] * R[1]; now = lean(side, 1.1, 1.8) if side > 0 else lean(side, 2.2, 3.2); F0, F1 = s.F[a], s.F[a + 1]; f = [F0[i] + (F1[i] - F0[i]) * t for i in range(3)]
        dy = yaw - math.atan2(f[1], f[0]); dy = math.atan2(math.sin(dy), math.cos(dy)); dp = pitch - math.asin(f[2]); m, mp = s.room(fov); m -= 0.012; mp = max(0.02, mp - 0.006); return [e[0] + R[0] * (now - side), e[1] + R[1] * (now - side), e[2]], lean(dy, m / 2, m) - dy, lean(dp, mp / 2, mp) - dp
    def spare(s, e, yaw, pitch, fov):
        """how far inside the pictures the frame is: metres to the side, radians round, radians up (below 0: the game would fall back to its own scenery)"""
        q = s.stand(e)
        if not q: return None
        a, t, off = q; F, R = s.F[a], s.R[a]; m, mp = s.room(fov); dy = yaw - math.atan2(F[1], F[0]); return 3.6 - abs(off[0] * R[0] + off[1] * R[1]), m - abs(math.atan2(math.sin(dy), math.cos(dy))), mp - abs(pitch - math.asin(F[2]))


class Drive:
    """The car on the kilometre as DriveMode ties it to the road, the rails, the shoulders and the lap line."""
    LAST, BACK, OFF = 1114.4, 997.9, 1.8
    def __init__(s, road, help=1.0, noon=False, views=None): s.views = views; s.road = road; s.help = help; s.noon = noon; s.start(116, 0, 0)
    def start(s, along, side, kmh, head=0.0):
        r = s.road; s.i = int(np.abs(r.s - along).argmin()); y = float(np.interp(along, r.s, r.turn)); x0 = float(np.interp(along, r.s, r.lx)); y0 = float(np.interp(along, r.s, r.ly))
        s.c = Car(kmh, 0.3, False, x0 - math.sin(y) * side, y0 + math.cos(y) * side, y + head, s.help); s.c.L.car_noon(s.c.c, int(s.noon)); s.c.L.car_wheel(s.c.c, 0.3597); s.h = Thumb(help=s.help); s.gl = s.gr = 0.0; s.joined = False; s.see(); s.z = s.road.now[1]; s.eye = Eye(); s.L = s.c.L; s.under = [0.0] * 4; s.px = None
    def see(s):
        c = s.c; s.i = s.road.near(c.x, c.y, s.i); s.yaw, s.bend, lx, ly, s.along, s.crest = s.road.at(c.x, c.y, s.i); n = (-math.sin(s.yaw), math.cos(s.yaw)); s.side = (c.x - lx) * n[0] + (c.y - ly) * n[1]; s.mid = (lx + n[0] * s.OFF, ly + n[1] * s.OFF); s.n = n
        h = c.yaw - s.yaw; s.head = math.atan2(math.sin(h), math.cos(h)); mid = s.side - s.OFF; s.gl = float(mid + 0.93 > 4); s.gr = float(mid - 0.93 < -4)
    def go(s, th, br, want, parked=False):
        c = s.c; c.road(s.yaw, s.bend, s.crest, s.gl, s.gr, parked); reach = lambda m: s.road.bend_at(m if m < s.LAST else m - s.BACK); u = max(c.u, 0)
        c.ahead(reach(s.along + u * 0.1), max(abs(reach(s.along + u * 1.5 * q / 6)) for q in range(7))); c.rail(5.52, *s.mid, *s.n); s.ask = s.h(want, c.u); c.go(th, br, s.ask, road=s.under); s.gas = th; s.see(); s.joined = s.along > s.LAST
        if s.joined:                                                                     # the lap line: the car as it stands to the road, from the last picture to the first
            r = s.road; yaw0, (climb0, s.zroad) = s.yaw, s.road.now; to = s.along - s.BACK; y = float(np.interp(to, r.s, r.turn)); x0 = float(np.interp(to, r.s, r.lx)); y0 = float(np.interp(to, r.s, r.ly)); c.L.car_place(c.c, x0 - math.sin(y) * s.side, y0 + math.cos(y) * s.side, y + s.head); c.x, c.y, c.yaw = x0 - math.sin(y) * s.side, y0 + math.cos(y) * s.side, y + s.head; s.i = int(np.abs(r.s - to).argmin()); s.see(); z = (s.road.now[1] if not s.noon else float(np.interp(to, r.s, r.z)) + s.z - s.zroad); s.L.eye_carry(s.eye.e, y - yaw0, z - s.z, s.road.now[0] - climb0); s.z = z
        s.look(); return c


    def look(s):
        """The road under the wheels as DriveMode lays it, the camera, and where on the screen (2868 x 1320) it all stands."""
        c = s.c; climb, z = s.road.now; new = not s.noon; s.z += climb * c.u * F if new else 0; s.z += (z - s.z) * F * 25; au = abs(c.u); f2 = (math.cos(c.yaw), math.sin(c.yaw)); calm = 1 - 0.8 * min(1, max(0, (au - 15) / 40)) if new else 1; mv = min(1, au / 15) * 0.4 * calm; sn = math.sin
        for i in range(4):
            wx, wy = (1.38 if i < 2 else -1.3), (0.92 if i % 2 == 0 else -0.92); x = c.x + f2[0] * wx - f2[1] * wy; y = c.y + f2[1] * wx + f2[0] * wy
            h = (0.0025 * sn(x * .83 + y * .31) * sn(y * .67 - x * .22) + 0.001 * sn(x * 2.9 + 1.3) * sn(y * 3.3 + .4)) * 0.5 * calm; w = 0.006 * sn(x * .41 + y * .17) * sn(y * .37 - x * .13 + .6) + 0.003 * sn(x * 1.07 - y * .52 + 2.1)
            if (s.gl if i % 2 == 0 else s.gr): h += 0.012 * sn(x * 5.1 + y * 2.3) * sn(y * 6.7 - x * 1.9) + 0.006 * sn(x * 13 + y * 11); w += 0.045 * sn(x * 1.7 + y * .9) * sn(y * 1.3 - x * .6)
            s.under[i] = h + w * mv
        s.L.eye_road(s.eye.e, int(new), s.yaw, s.bend, s.side, 0.0, float(np.interp(s.along - 6.4, s.road.s, s.road.calm))); o = s.eye(c, s.z, climb, s.gas); e = [c.x + o[0], c.y + o[1], s.z + o[2]]; yaw, pitch, fov = o[3], o[4], o[5]
        if s.views:
            up = 0.0            # (the pictures' own heights are the camera's: 1.9 m over the asphalt)
            held, dy, dp = s.views.hold(e, yaw, pitch, fov)
            if new:
                t = (math.cos(s.yaw), math.sin(s.yaw)); a = (held[0] - e[0]) * t[0] + (held[1] - e[1]) * t[1]; e = [e[0] + t[0] * a, e[1] + t[1] * a, e[2]]; pitch += dp
            else: e = held; yaw += dy; pitch += dp
            s.spare = s.views.spare(e, yaw, pitch, fov)
        k = 660 / math.tan(math.radians(fov / 2)); cp, sp = math.cos(pitch), math.sin(pitch); cy, sy = math.cos(yaw), math.sin(yaw)
        def at(lx, h):
            dx, dy, dz = c.x + f2[0] * lx - e[0], c.y + f2[1] * lx - e[1], s.z + h + lx * climb - e[2]; a = dx * cy + dy * sy; b = -dx * sy + dy * cy; q = a * cp + dz * sp; return 1434 - k * b / q, 660 - k * (-a * sp + dz * cp) / q
        x, y = at(0, 0.9); xt, _ = at(-2.2, 0.9); xn, _ = at(2.2, 0.9); near = k / 6.0; s.px = (x, y, xn - xt, y - near * c.heave * 1.3, c.rollB * 1.3 * near, c.pitchB * 2.2 * k / 4, yaw * k, pitch * k); s.cam = (yaw, pitch, e[0], e[1], e[2])


def run(d, road, way='replay', help=1.0, noon=False, sync=0, views=None, frames=None):
    """Drives the log again; gives a table of what the car did, a line for each line of the log."""
    t = d['t']; b = d['buttons'].astype(int); w = Drive(road, help, noon, views); out = []; w.start(d['along_m'][0], d['side_m'][0], max(0, d['kmh'][0]), math.radians(d['heading_deg'][0])); aim = 0.0; want = 0; wait = 0.0; left = 0.0; since = 0.0
    for i in range(1, len(t)):
        if d['kmh'][i] < 2 and d['kmh'][i - 1] > 30 or t[i] - t[i - 1] > 5: w.start(d['along_m'][i], d['side_m'][i], max(0, d['kmh'][i]), math.radians(d['heading_deg'][i])); aim = 0.0; want = 0; left = 0
        since += min(0.1, t[i] - t[i - 1])
        if sync and since > sync and d['kmh'][i] > 3: w.start(d['along_m'][i], d['side_m'][i], d['kmh'][i], math.radians(d['heading_deg'][i])); w.c.kick(0, math.radians(d['yawrate_dps'][i])); since = 0
        left += min(0.1, t[i] - t[i - 1]); n = int(left * 120 + 0.5); left -= n / 120; hit = 0.0; push = 0.0; his = (b[i] & 1) - (b[i] >> 1 & 1)
        for _ in range(n):
            if way == 'replay': want = his
            elif way == 'none': want = 0
            else:
                wait -= F
                if wait <= 0:
                    miss = w.side + (w.c.u * math.sin(w.head) + w.c.v) * 0.35 - aim
                    if want: want = 0; wait = 0.22
                    elif abs(miss) > 0.7: want = -1 if miss > 0 else 1; wait = min(0.45, 0.1 + 0.08 * abs(miss))
            before = w.c.hit; w.go(float(b[i] >> 2 & 1), float(b[i] >> 3 & 1), want, bool(int(d['state'][i]) & 2)); c = w.c; frames is None or frames.append((t[i], *w.px, w.c.u, c.railPush, float(w.joined), *(w.spare or (9, 9, 9)), want, w.gl + w.gr, w.side, w.head)); push = max(push, c.railPush); hit = max(hit, c.hit if c.hit > before + 0.05 else 0)
        c = w.c; au = max(abs(c.u), 2.5); out.append((t[i], w.side, w.head, c.r, c.u, c.steer, hit, push, want, w.along, w.bend, c.ay, w.gl + w.gr, c.steer - math.atan2(c.v + 1.38 * c.r, au), -math.atan2(c.v - 1.3 * c.r, au), c.heave, c.pitchB, c.rollB))
    return {k: np.array(v) for k, v in zip('t side head r u steer hit push want along bend ay stones slipf slipr heave pitch roll'.split(), zip(*out))}


def table(a):
    """The numbers one feels: with `own` the car's turning less the road's."""
    t = a['t']; dt = np.clip(np.diff(t, prepend=t[0]), 0.008, 0.1); run_ = np.diff(t, prepend=t[0]) < 0.1; jump = np.abs(np.diff(a['along'], prepend=a['along'][0])) > 30; free = run_ & ~jump & (np.convolve(a['push'], np.ones(9), 'same') == 0); own = np.degrees(a['r'] - a['bend'] * a['u']); acc = np.gradient(np.degrees(a['r'])) / dt; jerk = np.gradient(acc) / dt; slow = a['u'] < 16.7; fast = a['u'] > 55
    touch = a['push'] > 0; hits = int(((touch[1:]) & ~touch[:-1]).sum()); w = a['want']; held = np.zeros(len(t)); wide = []
    for i in range(1, len(t)): held[i] = held[i - 1] + dt[i] if w[i] == w[i - 1] and w[i] else 0
    for i in range(len(t)):                                                              # wandering: how far the car goes to the side in the second after an arrow was let go for 0.4 s
        if run_[i] and w[i] == 0 and fast[i]:
            j = np.searchsorted(t, t[i] + 1.0); k = np.searchsorted(t, t[i] - 0.4)
            if j < len(t) and t[j] - t[i] < 1.1 and not w[k:j].any() and not touch[k:j].any(): wide.append(abs(a['side'][j] - a['side'][i]))
    against = free & (held > 0.3) & (own * w < -2) & (np.degrees(a['head']) * w < 0.2) & (a['u'] > 3); presses = int(((w[1:] != 0) & (w[1:] != w[:-1])).sum()); q = lambda v, p: float(np.percentile(v, p)) if len(v) else 0.0
    return [('on the rails, times', hits), ('  s in all', float(dt[touch].sum())), ('  hardest blow (1: 5 m/s)', float(a['hit'].max())), ('on the stones, s', float(dt[a['stones'] > 0].sum())), ('side: 5 % right of, m', q(a['side'], 5)), ('side: 5 % left of, m', q(a['side'], 95)),
            ('over 200 km/h, thumb off: goes aside in 1 s, m, median', q(wide, 50)), ('  one in twenty, m', q(wide, 95)), ('over 200 km/h: turning beside the road\'s own, deg/s rms', float(np.sqrt((own[fast & free] ** 2).mean()))),
            ('under 60 km/h: wheels turned at most, deg', float(np.abs(np.degrees(a['steer'][slow])).max())), ('  turning at most, deg/s', float(np.abs(np.degrees(a['r'][slow])).max())), ('  yaw jerk, 1 in 100, deg/s3', q(np.abs(jerk[slow & free]), 99)), ('  front slip at most, deg', float(np.abs(np.degrees(a['slipf'][slow])).max())),
            ('all: yaw jerk, 1 in 100, deg/s3', q(np.abs(jerk[free]), 99)), ('all: yaw change at most, deg/s2', float(np.abs(acc[free]).max())), ('turns away from a held arrow, s', float(dt[against].sum())), ('arrow presses', presses), ('top speed, km/h', float(a['u'].max() * 3.6)), ('mean speed, km/h', float(a['u'].mean() * 3.6))]


def shake(a):
    """What shakes on the screen (2868 pixels across) above 3 Hz, over 100 km/h, off the rails, the lap line and the log's gaps left out: rms and one in a hundred."""
    from scipy.signal import butter, sosfiltfilt
    sos = butter(2, 3 / 60, 'high', output='sos'); x = a[:, 1:9].copy(); cut = [0, *np.nonzero((a[:, 11] > 0) | (np.abs(np.diff(a[:, 9], prepend=a[0, 9])) > 1))[0], len(a)]; H = np.zeros_like(x); ok = np.zeros(len(a), bool); hop = []
    for p, q in zip(cut, cut[1:]):
        if q - p >= 120: H[p:q] = sosfiltfilt(sos, x[p:q], axis=0); ok[p + 30:q - 30] = True
    for k in np.nonzero(a[:, 11] > 0)[0]:
        if k + 60 < len(a) and np.abs(np.diff(a[k:k + 60, 9])).max() < 1: hop.append(np.ptp(a[k - 1:k + 60, 2]))
    ok &= (a[:, 9] > 27.8) & (np.convolve(a[:, 10] > 0, np.ones(121), 'same') == 0); H = np.abs(H[ok]); out = []
    for k, n in enumerate(('the car, across', 'the car, up and down', 'the car turns (nose to tail)', 'its body, up and down', 'its body leans', 'its body nods', 'the world, across (camera turns)', 'the world, up and down')):
        if n[:3] == 'the' and k == 7: continue
        out += [('px over 3 Hz: ' + n + ', rms', float(np.sqrt((H[:, k] ** 2).mean()))), ('    one in a hundred', float(np.percentile(H[:, k], 99)))]
    return out + [('at the lap line the car goes up and down by, px', float(max(hop or [0]))), ('nearest to the pictures\' end: to the side, m', float(a[:, 12].min())), ('    round, degrees', math.degrees(a[:, 13].min())), ('frames the pictures do not reach, %', float((a[:, 12:15].min(1) < 0).mean() * 100))]


LIMITS = {'on the rails, times': 3, '  hardest blow (1: 5 m/s)': 0.3, 'over 200 km/h, thumb off: goes aside in 1 s, m, median': 0.15, 'under 60 km/h: wheels turned at most, deg': 18, '  turning at most, deg/s': 31, 'turns away from a held arrow, s': 0.05,
          'px over 3 Hz: the car, across, rms': 0.5, 'px over 3 Hz: the car, up and down, rms': 0.2, 'px over 3 Hz: the car turns (nose to tail), rms': 1.0, 'px over 3 Hz: its body leans, rms': 0.3, 'px over 3 Hz: the world, across (camera turns), rms': 0.3, 'at the lap line the car goes up and down by, px': 15, 'frames the pictures do not reach, %': 0}


def main():
    files = sys.argv[1:]; picture = [q for q in files if q.endswith('.png')]; views = [Views(q) for q in files[2:] if q.endswith('.json')]; views = views[0] if views else None
    d = drive_log.read(files[0]); road = Road(files[1]); cols = []; bad = []
    if 'side_m' in d and 'wheel_deg' in d:
        b = d['buttons'].astype(int); his = dict(t=d['t'], side=d['side_m'], head=np.radians(d['heading_deg']), r=np.radians(d['yawrate_dps']), u=d['kmh'] / 3.6, steer=np.radians(d['wheel_deg']), hit=np.maximum(0, np.diff(d['hit'], prepend=0)), push=d['rail'], want=(b & 1) - (b >> 1 & 1), along=d['along_m'], bend=d['bend_per_km'] / 1000, ay=d['ay'], stones=d['gravel'], slipf=np.radians(d['slip_f_deg']), slipr=np.radians(d['slip_r_deg'])); cols.append(('his log', his, None))
    for n, w, h, o in (('noon', 'replay', 1, True), ('NOW', 'replay', 1, False), ('noon', 'thumb', 1, True), ('NOW', 'thumb', 1, False), ('noon', 'none', 1, True), ('NOW', 'none', 1, False), ('noon', 'replay', 0.5, True), ('LIGHT', 'replay', 0.5, False), ('noon', 'replay', 0, True), ('OFF', 'replay', 0, False)): f = []; cols.append((n, run(d, road, w, h, o, views=views, frames=f), np.array(f)))
    print(' ' * 58 + ('         ' if len(cols) > 10 else '') + '|  his buttons    |  like a thumb   |    no arrow     |  help LIGHT     |   help OFF'); print(' ' * 58 + ''.join('%8s ' % n for n, _, _ in cols)); T = [table(a) + (shake(f) if f is not None else []) for _, a, f in cols]
    for k in range(len(T[-1])): print('%-58s' % T[-1][k][0] + ''.join('%8.2f ' % q[k][1] if k < len(q) else '       - ' for q in T))
    for (n, _, _), q in zip(cols, T):
        if n == 'NOW': bad += ['%s %.2f (at most %s)' % (k, v, LIMITS[k]) for k, v in q if k in LIMITS and v > LIMITS[k]]
    print('ALL IN' if not bad else 'OUT: ' + '; '.join(bad))
    if picture:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        f, ax = plt.subplots(5, 1, figsize=(26, 15), sharex=True); k0 = len(cols) - 10; show = [('noon, his buttons', cols[k0][1]), ('now, his buttons', cols[k0 + 1][1]), ('now, no arrow', cols[k0 + 5][1])]
        for i, (n, k) in enumerate((('side', 1), ('r', 57.3), ('steer', 57.3), ('u', 3.6), ('head', 57.3))): [ax[i].plot(a['t'], a[n] * k, lw=0.8, label=l) for l, a in show]; ax[i].set_ylabel(n); ax[i].legend(loc='upper right', fontsize=7); ax[i].grid(alpha=0.3); ax[i].set_xlim(6712, d['t'][-1])
        plt.tight_layout(); plt.savefig(picture[0], dpi=60)
    sys.exit(1 if bad else 0)
if __name__ == '__main__': main()
