"""SALTLINE: the smoke and the marks of sliding tyres (Sources/Smoke.swift) on this computer: the phone's own Swift (TyreSmoke, DriveCar) as C++, its picture of a puff and its shader's light
(between the marks <look>) the same, laid into a frame of a film from the phone. How it looks, how many puffs there are, how much of the screen they cover.
  python3 drive_smoke.py                                  numbers alone, with limits
  python3 drive_smoke.py FRAME.png OUT.jpg [help] [revs]   and pictures: FRAME: a frame of the car standing, seen from behind (the usual camera)"""
import ctypes as C, math, pathlib, re, sys
import numpy as np
from swift_cc import classes, build
from drive_port import Car
HERE = pathlib.Path(__file__).resolve().parent; SRC = (HERE.parent / 'Sources' / 'Smoke.swift').read_text(); F = 1 / 120
GLUE = r'''
extern "C" { TyreSmoke *sm_new() { return new TyreSmoke(); } void sm_step(TyreSmoke *s, float dt, const float *at, const float *rub, float yaw, float u, float v, int spin, float wx, float wy) { s->step(dt, std::vector<float>(at, at + 12), std::vector<float>(rub, rub + 4), yaw, u, v, spin, wx, wy); }
int sm_get(TyreSmoke *s, float *o) { for (int i = 0; i < s->count; i++) { for (int k = 0; k < 14; k++) o[i * 15 + k] = s->puff[i * 14 + k]; o[i * 15 + 14] = s->thick(i); } return s->count; }
float sm_before(float x, float y, float z, float r, float a, float b, float c) { return TyreSmoke::before(x, y, z, r, a, b, c); }
void sm_carry(TyreSmoke *s, const float *q) { s->carry(q[0], q[1], q[2], q[3], q[4], q[5], q[6]); } }
'''


def lib():
    L = C.CDLL(build(classes(SRC, ['TyreSmoke']) + GLUE, 'smoke')); f, p, i = C.c_float, C.c_void_p, C.c_int; FP = C.POINTER(f)
    for n, r, a in (('sm_new', p, []), ('sm_step', None, [p, f, FP, FP, f, f, f, i, f, f]), ('sm_get', i, [p, FP]), ('sm_before', f, [f] * 7), ('sm_carry', None, [p, FP])): q = getattr(L, n); q.restype = r; q.argtypes = a
    return L


WHEELS = ((1.25, .98), (1.25, -.98), (-1.55, .98), (-1.55, -.98))
class Smoke:
    def __init__(s): s.L = lib(); s.p = s.L.sm_new(); s.o = np.zeros((48, 15), np.float32)
    def go(s, c, wind=(0.8, 0.6)):
        cy, sy = math.cos(c.yaw), math.sin(c.yaw); at = [q for x, y in WHEELS for q in (c.x + cy * x - sy * y, c.y + sy * x + cy * y, 0.0)]; rub = (c.rub0, c.rub1, c.rub2, c.rub3)
        s.L.sm_step(s.p, F, (C.c_float * 12)(*at), (C.c_float * 4)(*rub), c.yaw, c.u, c.v, int(c.u >= 0 and c.w2 * .345 > c.u + .5), *wind); s.n = s.L.sm_get(s.p, s.o.ctypes.data_as(C.POINTER(C.c_float))); return s.o[:s.n]


def shape(n, which):
    """TyreTraces.shape, its lines in numpy"""
    def at(i, j, o): x = np.sin(i * 127.1 + j * 311.7 + o * 74.7 + which * 53.9) * 43.7585; return x - np.floor(x)
    def noise(x, y, o):
        i, j = np.floor(x), np.floor(y); p, q = x - i, y - j; a = p ** 3 * (p * (p * 6 - 15) + 10); b = q ** 3 * (q * (q * 6 - 15) + 10); top = at(i, j, o) + (at(i + 1, j, o) - at(i, j, o)) * a; low = at(i, j + 1, o) + (at(i + 1, j + 1, o) - at(i, j + 1, o)) * a; return top + (low - top) * b
    y, x = np.mgrid[0:n, 0:n]; half = n / 2; a = (x + .5 - half) / half; b = (y + .5 - half) / half; big, mid, fine = noise(a * 1.9 + 9, b * 1.9 + 9, 0), noise(a * 4.1 + 9, b * 4.1 + 9, 1), noise(a * 8.7 + 20, b * 8.7 + 20, 2)
    ball = np.maximum(0, 1 - a * a - b * b); h = np.sqrt(ball) * .55 + .42 * big + .16 * mid; d = np.maximum(0, ball * 1.45 - .72 * (1 - (.52 * big + .31 * mid + .17 * fine))); thick = (1 - np.exp(-1.5 * d)) * np.minimum(1, ball * 4)
    H = np.pad(h, 1, 'edge'); gx = np.clip((H[1:-1, :-2] - H[1:-1, 2:]) * half * .5, -1.5, 1.5); gy = np.clip((H[:-2, 1:-1] - H[2:, 1:-1]) * half * .5, -1.5, 1.5); l = np.sqrt(gx * gx + gy * gy + 1)
    return np.stack([gx / l * .5 + .5, gy / l * .5 + .5, .5 / l + .5, thick], -1).clip(0, 1)


def shown(c):
    m = c.min(-1, keepdims=True); c = c - np.where(m < .08, m - 6.25 * m * m, .04); p = c.max(-1, keepdims=True); q = 1 - .0576 / np.maximum(p - .52, 1e-3); g = 1 - 1 / (.15 * (p - q) + 1); c = np.where(p > .76, c * (q / np.maximum(p, 1e-6)) * (1 - g) + q * g, c); c = np.maximum(c, 0)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def camera(W=1434, H=660, yaw=0.0, e=(-5.98, 0, 1.9), look=(4.0, 1.6, .95), fov=38.07):
    e = np.array(e, float); f = np.array(look, float) - e; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f); k = H / 2 / math.tan(math.radians(fov / 2)); return e, f, r, u, k, W, H


def lay(im, puffs, cam, car, L, front, sun, lit=1.0, shapes=[]):
    """The vertex and fragment stages of ts_vert, ts_frag: everything in the car's own metres (it heads along x)."""
    if not shapes: shapes += [shape(128, k) for k in range(4)]
    e, f, r, u, k, W, H = cam; S = np.array([.847, .816, .762]); A = np.array([.153, .184, .238]); sv = np.array([sun @ r, sun @ u, -(sun @ f)]); px = 0; soft = lambda x, a, b: (lambda q: q * q * (3 - 2 * q))(np.clip((x - a) / (b - a), 0, 1)); j = 0
    for q in puffs:
        at = np.array([q[0] - car[0], q[1] - car[1], q[2]]); mine = L.sm_before(at[0], at[1], at[2], q[3], *e); a = q[14] * (mine if front else 1 - mine); far = (at - e) @ f; a *= soft(far - q[3] * .5, .9, 3.0)
        if a < .004: continue
        n = j & 3; j += 1; R = q[3] * 1.25; cx, cy = W / 2 + k * ((at - e) @ r) / far, H / 2 - k * ((at - e) @ u) / far; w = R * k / far; x0, x1, y0, y1 = max(0, int(cx - w)), min(W, int(cx + w) + 1), max(0, int(cy - w)), min(H, int(cy + w) + 1)
        if x1 <= x0 or y1 <= y0: continue
        px += (x1 - x0) * (y1 - y0); X, Y = np.meshgrid((np.arange(x0, x1) + .5 - cx) / w, -(np.arange(y0, y1) + .5 - cy) / w); t = q[10] * 40 + q[7] * (q[10] - .5) * .9; ct, st = math.cos(t), math.sin(t); qx, qy = X * ct - Y * st, X * st + Y * ct
        g = shapes[n][np.clip(((qy * .5 + .5) * 128).astype(int), 0, 127), np.clip(((qx * .5 + .5) * 128).astype(int), 0, 127)] * ((abs(X) <= 1) & (abs(Y) <= 1))[..., None]; high = at[2] + (r[2] * X + u[2] * Y) * R - q[12]
        al = g[..., 3] * a * soft(high, -.02, .20); n0 = g[..., :2] * 2 - 1; N = np.stack([n0[..., 0] * ct + n0[..., 1] * st, n0[..., 1] * ct - n0[..., 0] * st, g[..., 2] * 2 - 1], -1)
        side = np.clip(N @ sv * .62 + .38, 0, 1); th = max(-sv[2], 0) ** 3 * (1 - .7 * g[..., 3]); c = (S * (lit * (.40 + .75 * side + .9 * th))[..., None] + A * (.95 + .35 * N[..., 1:2])) * .62; al = al[..., None]
        im[y0:y1, x0:x1] = im[y0:y1, x0:x1] * (1 - al) + shown(c) * al
    return px


def start(help=1.0, revs=0, secs=6.0, every=None, wind=(.8, .6)):
    c = Car(0, .3, help=help); c.road(parked=True); c.L.car_revs(c.c, revs); [c.go(0, 1, 0) for _ in range(240)]; c.road(); c.L.car_revs(c.c, 0); s = Smoke(); out = []
    for i in range(int(secs * 120)): c.go(1, 0, 0); p = s.go(c, wind); out.append((i * F, c.x, c.u, max(c.rub2, c.rub3), p.copy()))
    return out, s


if __name__ == '__main__':
    bad = 0; cam = camera(717, 330); L = lib(); none = np.zeros((330, 717, 3)); sun = np.array([.3, .6, .742]); sun /= np.linalg.norm(sun)
    for h, n in () if len(sys.argv) > 2 else ((1, 'full help'), (.5, 'light help'), (0, 'no help')):
        for rv in (0, 1):
            o, s = start(h, rv); most = max(len(q[4]) for q in o); last = max((q[0] for q in o if len(q[4])), default=0); cover = 0
            for q in o[::12]: cover = max(cover, lay(none.copy(), q[4], cam, (q[1], 0), L, False, sun) + lay(none.copy(), q[4], cam, (q[1], 0), L, True, sun))
            jump = 0; before = {}
            for q in o:
                now = {round(float(p[10]), 6): p[14] for p in q[4]}; jump = max([jump] + [abs(now[k] - before[k]) for k in now if k in before] + [before[k] for k in before if k not in now]); before = now
            ok = most <= 48 and last < 4.5 and cover / (717 * 330) < 2.5 and jump < .06; bad += not ok
            print('  %-10s %-22s rubs at up to %.1f m/s for %.2f s; %2d puffs at most, the last gone after %.1f s; squares cover %.2f screens at most; a puff changes by %.3f a frame at most  %s' % (n, 'engine held at the line' if rv else 'from idle', max(q[3] for q in o), sum(q[3] > .8 for q in o) * F, most, last, cover / (717 * 330), jump, 'ok' if ok else 'OUT'))
    if len(sys.argv) > 2:
        import cv2
        im = cv2.imread(sys.argv[1])[:, :, ::-1] / 255.; H, W = im.shape[:2]; cam = camera(W, H); h = float(sys.argv[3]) if len(sys.argv) > 3 else 1; o, s = start(h, float(sys.argv[4]) if len(sys.argv) > 4 else 0); rows = []
        for t in (.25, .5, .9, 1.4):
            q = o[int(t * 120)]; p = im.copy(); lay(p, q[4], cam, (q[1], 0), L, True, sun); rows.append(p[H // 3:, W // 4:])
        cv2.imwrite(sys.argv[2], (np.vstack([np.hstack(rows[:2]), np.hstack(rows[2:])])[:, :, ::-1] * 255).clip(0, 255).astype(np.uint8), [1, 90])
    print('ALL IN' if not bad else 'OUT'); sys.exit(bad)
