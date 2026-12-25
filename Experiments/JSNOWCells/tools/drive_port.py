"""SALTLINE's car on this computer: the phone's own Swift (DriveCar, DriveHands and DriveEye in Sources/Drive.swift), turned into C++ by
swift_cc.py each time it is used, so that it cannot drift from what the phone runs. (Until 24 December this was a copy by hand.)
  from drive_port import Car, Thumb, Eye, Route          drive it a frame at a time
  python3 drive_test.py                                 all scripted runs, old feel beside new, with limits"""
import ctypes as C, json, math, pathlib, re, sys
import numpy as np
from swift_cc import classes, build
HERE = pathlib.Path(__file__).resolve().parent; SWIFT = HERE.parent / 'Sources' / 'Drive.swift'

GLUE = r'''
extern "C" {
DriveCar *car_new(int old) { auto c = new DriveCar(); bool n = !old; c->racing = c->newGuide = c->newSteer = c->newFeet = c->newGears = c->newRail = c->newSprings = c->bites = n; c->laneHelp = n ? 1 : 0; return c; }
void car_parts(DriveCar *c, int steer, int feet, int gears, int rail, int springs, float lane) { c->newSteer = steer; c->newFeet = feet; c->newGears = gears; c->newRail = rail; c->newSprings = springs; c->laneHelp = lane; }
void car_place(DriveCar *c, float x, float y, float yaw) { c->pos = F2(x, y); c->yaw = yaw; c->placed(); }
float car_ask(DriveCar *c, float bend) { return c->ask(bend); }
void car_free(DriveCar *c) { delete c; }
void car_start(DriveCar *c, float x, float y, float yaw, float u, float wet) { c->rest(); c->pos = F2(x, y); c->placed(); c->yaw = yaw; c->wet = wet; c->u = u; for (int i = 0; i < 4; i++) c->wheelW[i] = u / c->wheelR;
  while (c->gearNow < 6 && u / c->wheelR * 9.5493 * DriveCar::ratios[c->gearNow - 1] * DriveCar::finalDrive > 6500) c->gearNow++; c->rpm = max(900.0f, u / c->wheelR * 9.5493 * DriveCar::ratios[c->gearNow - 1] * DriveCar::finalDrive);
  if (u > 0) for (int i = 0; i < 960; i++) c->springs(1.0 / 480, F4()); }
void car_road(DriveCar *c, float yaw, float bend, float crest, float gl, float gr, int parked) { c->roadYaw = yaw; c->roadBend = bend; c->roadSoon = bend; c->roadTight = s_abs(bend); c->roadCrest = crest; c->gravelL = gl; c->gravelR = gr; c->parked = parked; }
void car_ahead(DriveCar *c, float soon, float tight) { c->roadSoon = soon; c->roadTight = tight; }
void car_noon(DriveCar *c, int on) { c->newGuide = !on; c->racing = !on; }
void car_soft(DriveCar *c, int on) { c->racing = !on; }
void car_wheel(DriveCar *c, float r) { c->wheelR = r; }
void car_rail(DriveCar *c, int on, float px, float py, float nx, float ny, float gap) { c->railOn = on; c->railPoint = F2(px, py); c->railNormal = F2(nx, ny); c->railGap = gap; }
void car_kick(DriveCar *c, float v, float r) { c->v += v; c->r += r; }
void car_bites(DriveCar *c, int on) { c->bites = on; }
void car_lane(DriveCar *c, float h) { c->laneHelp = h; }
void car_revs(DriveCar *c, float r) { c->revs = r; }
void car_help(DriveCar *c, float esc, float tc, float abs) { c->assist = esc; c->tcHelp = tc; c->absHelp = abs; }
void car_go(DriveCar *c, float dt, float th, float br, float st, const float *road, double *o) {
  c->hit = max(0.0f, c->hit - dt * 2); c->advance(dt, th, br, st, std::vector<float>(road, road + 4));
  double q[] = {c->exact.x, c->exact.y, c->yaw, c->u, c->v, c->r, c->steer, c->ax, c->ay, c->axNow, c->ayNow, c->heave, c->pitchB, c->rollB, (double)c->gearNow, c->rpm, c->shiftT, c->engineTorque,
    c->slide, c->wheelSlip, (double)c->absOn, (double)c->tcOn, (double)c->escOn, c->railPush, c->railSide, c->hit, c->load[0], c->load[1], c->load[2], c->load[3], c->wheelW[0], c->wheelW[1], c->wheelW[2], c->wheelW[3], c->pos.x, c->pos.y, c->scrape, c->enginePull, c->rub[0], c->rub[1], c->rub[2], c->rub[3]};
  for (int i = 0; i < int(sizeof(q) / 8); i++) o[i] = q[i]; }
DriveHands *hands_new(int old) { auto h = new DriveHands(); h->old = old; return h; }
void hands_full(DriveHands *h, int on) { h->full = on; }
float hands_go(DriveHands *h, float want, float speed, float dt) { return h->steer(want, speed, dt); }
}
'''
NAMES = 'x y yaw u v r steer ax ay axNow ayNow heave pitchB rollB gear rpm shiftT torque slide wheelSlip absOn tcOn escOn railPush railSide hit load0 load1 load2 load3 w0 w1 w2 w3 fx fy scrape pull rub0 rub1 rub2 rub3'.split()
_lib = {}


def cpp(swift=None):
    s = pathlib.Path(swift or SWIFT).read_text()
    s = re.sub(r'DriveCar\.help\([^)]*\)', '1', s); s = re.sub(r'!?DriveCar\.feel\([^)]*\)', 'true', s)              # (launch flags: set from here instead)
    s = s.replace('Playback.rimWide', 'false'); s = re.sub(r'!LaunchArgs\.all\.contains\("[^"]*"\)', 'true', s); s = re.sub(r'LaunchArgs\.all\.contains\("[^"]*"\)', 'false', s)
    s = re.sub(r'(?s)    (private )?static func help\(.*?\n    \}\n', '', s); s = re.sub(r'\n    static func feel\(.*', '', s)
    names = [n for n in ('DriveCar', 'DriveHands', 'DriveShown', 'DriveLean', 'DriveEye') if re.search(r'final class %s ' % n, s)]
    return classes(s, names), names


def lib(swift=None):
    k = str(swift or SWIFT)
    if k not in _lib:
        c, names = cpp(swift); g = GLUE + (EYE_GLUE if 'DriveEye' in names else '') + (SEEN_GLUE if 'DriveShown' in names else '') + (FEEL_GLUE if 'newFeel' in c else ''); L = C.CDLL(build(c + g)); f, d, i, p = C.c_float, C.c_double, C.c_int, C.c_void_p; D = C.POINTER(C.c_double); FP = C.POINTER(C.c_float)
        for n, res, args in (('car_new', p, [i]), ('car_parts', None, [p] + [i] * 5 + [f]), ('car_free', None, [p]), ('car_ask', f, [p, f]), ('car_place', None, [p, f, f, f]), ('car_start', None, [p] + [f] * 5), ('car_road', None, [p] + [f] * 5 + [i]), ('car_ahead', None, [p, f, f]), ('car_revs', None, [p, f]), ('car_bites', None, [p, i]), ('car_lane', None, [p, f]), ('car_noon', None, [p, i]), ('car_soft', None, [p, i]), ('car_wheel', None, [p, f]), ('car_rail', None, [p, i] + [f] * 5), ('car_help', None, [p, f, f, f]), ('car_kick', None, [p, f, f]),
                             ('car_go', None, [p, f, f, f, f, FP, D]), ('hands_new', p, [i]), ('hands_full', None, [p, i]), ('hands_go', f, [p, f, f, f])) + ((('eye_new', p, []), ('eye_carry', None, [p, f, f, f]), ('eye_road', None, [p, i, f, f, f, f, f]), ('eye_go', None, [p, D, D])) if 'DriveEye' in names else ()) + ((('shown_new', p, []), ('shown_go', f, [p, f, f, f]), ('lean_new', p, [i]), ('lean_go', None, [p, f, f, f, f, f, f, D])) if 'DriveShown' in names else ()) + (tuple((n, None, [p, i]) for n in ('car_feel', 'hands_feel', 'shown_feel', 'eye_feel')) if 'newFeel' in c else ()):
            q = getattr(L, n); q.restype = res; q.argtypes = args
        _lib[k] = L
    return _lib[k]


FEEL_GLUE = r'''
extern "C" {          // (-feel-old)
void car_feel(DriveCar *c, int old) { c->newFeel = !old; }
void hands_feel(DriveHands *h, int old) { h->newFeel = !old; }
void shown_feel(DriveShown *s, int old) { s->newFeel = !old; }
void eye_feel(DriveEye *e, int old) { e->newFeel = !old; }
}
'''
SEEN_GLUE = r'''
extern "C" {
DriveShown *shown_new() { return new DriveShown(); }
float shown_go(DriveShown *s, float ask, float speed, float dt) { return s->step(ask, speed, dt); }
DriveLean *lean_new(int soft) { auto l = new DriveLean(); l->soft = soft; return l; }
void lean_go(DriveLean *l, float ax, float ay, float nod, float lean, float up, float dt, double *o) { l->step(ax, ay, nod, lean, up, dt); o[0] = l->pitch; o[1] = l->roll; o[2] = l->heave; }
}
'''
EYE_GLUE = r'''
extern "C" {
void eye_carry(DriveEye *e, float a, float b, float c) { e->carry(a, b, c); }
DriveEye *eye_new() { return new DriveEye(); }
void eye_road(DriveEye *e, int steady, float yaw, float bend, float place, float open, float back) { e->steady = steady; e->roadOn = 1; e->roadYaw = yaw; e->roadBend = bend; e->place = place; e->open = open; e->roadBack = back; }
// in: dt, car yaw u v r ax ay z climb gas, look round, up, x, y of the car; out: eye from the car, yaw, pitch, fov, then the eye in inches as the picture gets it
void eye_go(DriveEye *e, double *q, double *o) { e->step(q[0], q[1], q[2], q[3], q[4], q[5], q[6], q[7], q[8], q[9], q[10], q[11], 5.98, 1.9, 4.0, 1.6, 0.2, 1);
  o[0] = e->eye.x; o[1] = e->eye.y; o[2] = e->eye.z; o[3] = e->yaw; o[4] = e->pitch; o[5] = e->fov; o[9] = e->hd;
  double k = double(39.37f); o[6] = float((q[12] + double(e->eye.x)) * k); o[7] = float((q[13] + double(e->eye.y)) * k); o[8] = float((double(float(q[7])) + double(e->eye.z)) * k); }
}
'''


class Car:
    def __init__(s, kmh=0.0, wet=0.3, old=False, x=0.0, y=0.0, yaw=0.0, help=1.0):
        s.L = lib(); s.c = s.L.car_new(int(old)); old or s.L.car_parts(s.c, 1, 1, 1, 1, 1, help); s.o = (C.c_double * len(NAMES))(); s.L.car_start(s.c, x, y, yaw, kmh / 3.6, wet); s.flat = (C.c_float * 4)(); s.u = kmh / 3.6; s.x = x; s.y = y; s.yaw = yaw; s.go(0, 0, 0, dt=0)
    def __del__(s):
        try: s.L.car_free(s.c)
        except Exception: pass
    def go(s, th, br, st, dt=1 / 120, road=None):
        s.L.car_go(s.c, dt, th, br, st, (C.c_float * 4)(*road) if road is not None else s.flat, s.o)
        for n, v in zip(NAMES, s.o): setattr(s, n, v)
        return s
    def road(s, yaw=0.0, bend=0.0, crest=0.0, gl=0.0, gr=0.0, parked=False): s.L.car_road(s.c, yaw, bend, crest, gl, gr, int(parked))
    def ahead(s, soon, tight): s.L.car_ahead(s.c, soon, tight)
    def ask(s, bend): return s.L.car_ask(s.c, bend)
    def kick(s, v, r): s.L.car_kick(s.c, v, r)
    def rail(s, gap, px=0.0, py=0.0, nx=0.0, ny=1.0): s.L.car_rail(s.c, 1, px, py, nx, ny, gap)
    @property
    def slip(s): return math.degrees(math.atan2(s.v, max(abs(s.u), 1)))


class Thumb:
    def __init__(s, old=False, help=1.0): s.L = lib(); s.h = s.L.hands_new(int(old)); s.L.hands_full(s.h, int(not old and help > 0.75))
    def __call__(s, want, speed, dt=1 / 120): return s.L.hands_go(s.h, want, speed, dt)


class Eye:
    """The chase camera behind a Car; z: the ground under it, climb: the road's slope there."""
    def __init__(s): s.L = lib(); s.e = s.L.eye_new(); s.o = (C.c_double * 10)(); s.q = (C.c_double * 14)()
    def __call__(s, c, z=0.0, climb=0.0, gas=0.0, look=(0.0, 0.0), dt=1 / 120):
        s.q[:] = [dt, c.yaw, c.u, c.v, c.r, c.ax, c.ay, z, climb, gas, look[0], look[1], c.x, c.y]; s.L.eye_go(s.e, s.q, s.o); return list(s.o)


class Seen:
    """What is drawn of the steering (radians, left +) and of the body (nod, lean, rise): DriveShown and DriveLean, a frame at a time."""
    def __init__(s, soft=True): s.L = lib(); s.a = s.L.shown_new(); s.b = s.L.lean_new(int(soft)); s.o = (C.c_double * 3)()
    def wheel(s, ask, u, dt=1 / 120): return s.L.shown_go(s.a, ask, u, dt)
    def body(s, c, dt=1 / 120): s.L.lean_go(s.b, c.ax, c.ay, c.pitchB, c.rollB, c.heave, dt, s.o); return s.o[0], s.o[1], s.o[2]


class Route:
    """A road of its own for tests: bends and climbs like the game's (openworld-poses.json when a path to it is given)."""
    def __init__(s, bend, step=1.25, length=4000, climb=None):
        n = int(length / step); s.step = step; s.s = np.arange(n) * step; s.k = np.array([bend(q) for q in s.s]); s.yaw = np.cumsum(s.k) * step
        s.x = np.cumsum(np.cos(s.yaw)) * step; s.y = np.cumsum(np.sin(s.yaw)) * step; s.n = n; s.i = 0
    def at(s, x, y):
        a = max(0, s.i - 20); b = min(s.n, s.i + 40); d = (s.x[a:b] - x) ** 2 + (s.y[a:b] - y) ** 2; i = a + int(d.argmin()); s.i = i; t = ((x - s.x[i]) * math.cos(s.yaw[i]) + (y - s.y[i]) * math.sin(s.yaw[i]))
        yaw = s.yaw[i] + s.k[i] * t; lat = -(x - s.x[i]) * math.sin(s.yaw[i]) + (y - s.y[i]) * math.cos(s.yaw[i]) - 0.5 * s.k[i] * t * t
        return yaw, s.k[i], lat, s.s[i] + t


if __name__ == '__main__':
    print('see drive_test.py')
