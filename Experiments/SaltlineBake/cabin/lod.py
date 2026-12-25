"""SALTLINE: the live car with less work (25 December 2026; Real.swift reads it, CarLess).   lod.py CAR3DIR OUT   -> OUT/less.bin, less.json (car3.bin and car3.json stay as they are and must be the ones it was made from)
What the phone sent of the car for every frame at speed: 223,213 triangles, the wheels' 81,197 four times over (once for each of a pixel's samples), 10,432 of glass, and 304,410 more to the map of its own shadow.
From one side a tenth of them can be seen. Here: 1. a shorter list of triangles over the very same corners (lod.cpp, thin: nothing moves further than 0.7 mm outside, 1.5 mm behind the glass: half a pixel at the
nearest the camera comes is 0.8 mm); 2. for every 7.5 degrees round the car which of them any camera there can see, whatever the wheels, the steering wheel, the arms and the springs do (lod.cpp, draw: the triangles that own
a pixel in one of SHOTS pictures, larger than the phone's, and their neighbours); 3. a coarser list (1.5 mm) of what the sun can see, for the map of the car's own shadow.
less.bin: the triangles of 1 (solid, turning, glass; 3 x 32 bit), then of 3; then for each of 1's solid and turning a mask of 64 bits (one a sector), for each of 3's one of 32."""
import sys, os, math, json, ctypes, time, subprocess, numpy as np
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); SO = os.environ.get('LOD_SO', '/tmp/lod.so')
if not os.path.exists(SO) or os.path.getmtime(SO) < os.path.getmtime(HERE + '/lod.cpp'): subprocess.run(['g++', '-O3', '-march=native', '-fopenmp', '-shared', '-fPIC', HERE + '/lod.cpp', '-o', SO], check=True)
L = ctypes.CDLL(SO); fp = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_float)); ip = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_int)); vp = lambda a: a.ctypes.data_as(ctypes.c_void_p)
SECTORS, SUNS, SHOTS = 48, 24, 64; SUN = (-0.37489, 0.55580, 0.74198)
class Car:
    def __init__(s, d):
        j = s.j = json.load(open(d + '/car3.json')); b = open(d + '/car3.bin', 'rb').read(); s.bytes = len(b); s.sum = int(np.frombuffer(b, '<u4', len(b) // 4).sum(dtype=np.uint32)); n = s.n = j['corners']; C = s.C = np.frombuffer(b, dtype=[('at', '<i2', 4), ('n', '<i2', 4), ('l', 'u1', 4), ('s', '<u4')], count=n); k = j['solid'] + j['turns'] + j['glass']
        s.T = np.frombuffer(b, '<u4', k, n * 24).reshape(-1, 3).astype(np.int32); s.A = np.frombuffer(b, '<i2', offset=n * 24 + k * 4).reshape(j['frames'], j['arms'], 8); s.part = (C['at'][:, 3] & 31).astype(np.int32); s.mat = np.ascontiguousarray(C['at'][:, 3] >> 5, np.int32)
        s.P = np.ascontiguousarray(C['at'][:, :3] * 1e-4, np.float32); s.N = np.ascontiguousarray(C['n'][:, :3] / 32767., np.float32); s.light = np.ascontiguousarray(C['l'] / 255., np.float32); s.table = np.array(j['materials'], np.float32); s.names = j['names']; s.arms = np.where(s.part == 10)[0]; s.glass = np.isin(s.table[s.mat, 7], (1, 12))
        s.axles = np.array(j['axles'], np.float32); s.wheel = np.array(j['wheel'], np.float32); ax = np.array(j['axis']); s.axis = ax / np.linalg.norm(ax); s.head = np.array(j['head'], np.float32)
    def posed(s, wheel=0., steer=0., spin=0., head=(0, 0, 0), lean=(0, 0, 0)):
        """Every corner where the phone puts it: the steering wheel (radians), the front wheels, how far the wheels have turned, the head, the body's pitch, roll and rise."""
        P = s.P.copy(); a = s.part == 9; P[a] = (P[a] - s.wheel) @ rot(s.axis, -wheel).T + s.wheel; f = (wheel / s.j['most'] * .5 + .5) * (s.j['frames'] - 1); k = min(max(int(f), 0), s.j['frames'] - 2); i = s.C['n'][s.arms, 3]; P[s.arms] = (s.A[k][i, :3] * (1 - f + k) + s.A[k + 1][i, :3] * (f - k)) * 1e-4
        a = s.part == 11; h = s.head - (0, 0, .03); P[a] = (P[a] - h) @ (rot((0, 1, 0), head[0]) @ rot((1, 0, 0), head[1]) @ rot((0, 0, 1), head[2])).T + h
        for w in range(4):
            m = np.array([s.axles[w, 0], 0, s.axles[w, 2]], np.float32); a = (s.part == 12 + w) | (s.part == 16 + w); P[a] = (P[a] - m) @ rot((0, 1, 0), spin + w).T + m
            if w < 2: a |= s.part == 20 + w; m = np.array([s.axles[w, 0], s.axles[w, 1], 0], np.float32); P[a] = (P[a] - m) @ rot((0, 0, 1), steer).T + m
        a = (s.part != 4) & (s.part < 12); P[a] = (P[a] - (0, 0, .28)) @ (rot((0, 1, 0), lean[0]) @ rot((1, 0, 0), lean[1])).T + (0, 0, .28 + lean[2]); return np.ascontiguousarray(P, np.float32)
def rot(a, t):
    a = np.array(a, float); a /= np.linalg.norm(a); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]]); return (np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K).astype(np.float32)
def thin(car, out, inside, k=1.0, light=.05, fold=.35):
    """out, inside: how far a corner may lie from the new surface (m); k: how much more its normal may turn. Lacquer and mirrors: 0.5 degrees, panes 0.15, matt things 3.4, wheels 5.7, the cabin 7."""
    t, nm, R = car.table, np.array(car.names), []; coat = (t[:, 7] == 1) | (t[:, 5] > .4) | (t[:, 4] > .5) & (t[:, 3] < .3)
    for p in np.unique(car.part[car.T[:, 0]]):
        T = np.ascontiguousarray(car.T[car.part[car.T[:, 0]] == p]).copy(); cabin = 8 <= p < 12; eps = np.full(len(nm), inside if cabin else out, np.float32); turn = np.where(coat, .008, .06) * k; pane = t[:, 7] == 1; turn[pane] = .0025; eps[pane] = min(.0001, out); turn[nm == 'tail_lens'] = .02          # (a pane mirrors trees and clouds whole: a quarter of a degree off is seen)
        if cabin: turn[:] = .12 * k; turn[np.isin(nm, ('dr_shell', 'dr_stripe', 'dr_visor'))] = .05 * k
        if p >= 12: turn[:] = .10 * k
        shade = np.full(len(nm), light * (1.8 if cabin else 1), np.float32); turn = turn.astype(np.float32); Q = car.P[None]
        if p == 10: Q = np.repeat(Q, 3, 0).copy(); [Q[q].__setitem__(car.arms, car.A[f][car.C['n'][car.arms, 3], :3] * 1e-4) for q, f in enumerate((car.j['frames'] // 2, 1, car.j['frames'] - 2))]
        Q = np.ascontiguousarray(Q, np.float32); m = L.thin(car.n, len(Q), fp(Q), fp(car.N), fp(car.light), ip(car.mat), fp(eps), fp(turn), fp(shade), ctypes.c_float(fold), len(T), ip(T)); R.append(T[:m].copy())
    return np.concatenate(R)
def camera(e, to, tan, W, H): f = np.subtract(to, e); f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.]); r /= np.linalg.norm(r); d = np.cross(f, r); return np.ascontiguousarray(np.r_[e, r / tan, d / (tan * H / W), f], np.float32)
def picture(T, P, c, W, H, skip): i = np.zeros((H, W), np.int32); z = np.zeros((H, W), np.float32); L.draw(len(T), fp(P), ip(T), vp(skip), fp(c), W, H, ip(i), fp(z)); return i, z
def oval(az, room, back=5.98): c, s = math.cos(az), math.sin(az); wide = min(max(room, 3.), 4.6); return 1 / math.sqrt((c / back) ** 2 + (s / wide) ** 2)          # (Playback.oval)
def rings(car, T):          # the triangles at every place: neighbours, whatever their corners' numbers
    _, i = np.unique(np.c_[np.round(car.P * 1e4).astype(np.int32), car.part], axis=0, return_inverse=True); return i.reshape(-1)[T]
def widen(car, T, V, S):
    """The seen ones' neighbours too, in the cabin (what moves there) the neighbours' neighbours. Of what turns all that lies equally far out and to the side and looks the same way seen from the axle: some turn brings it to the same place."""
    p = np.zeros(V.max() + 1, bool); p[V[S].ravel()] = True; S = p[V].any(1); k = car.part[T[:, 0]]; m = S & (k >= 8) & (k < 12); p[:] = False; p[V[m].ravel()] = True; S |= p[V].any(1)
    t = np.where((k >= 12) & (k < 20))[0]; w = k[t] & 3; c = car.P[T[t]].mean(1) - car.axles[w]; r = np.hypot(c[:, 0], c[:, 2]) + 1e-6; n = car.N[T[t]].mean(1); u = np.stack([(n[:, 0] * c[:, 0] + n[:, 2] * c[:, 2]) / r, n[:, 1], np.abs(n[:, 0] * c[:, 2] - n[:, 2] * c[:, 0]) / r], 1)
    _, g = np.unique(np.c_[k[t], car.mat[T[t, 0]], np.round(c[:, 1] / .012), np.round(r / .012), np.round(u * 1.5)].astype(np.int32), axis=0, return_inverse=True); g = g.reshape(-1); on = np.zeros(g.max() + 1, bool); on[g[S[t]]] = True; S[t] |= on[g]; return S
def turns(r, n): q = (np.arange(n) + r.uniform(0, 1, n)) / n * 2.1 - 1.05; r.shuffle(q); return np.clip(q, -1, 1)          # (the steering wheel from end to end, evenly)
def road(t, r): return float(np.sign(t) * .42 * abs(t) ** (1 / .72) + r.uniform(-.06, .06))          # (RealCar.wheelTurn the other way round; the two front wheels do not stand quite alike)
def seen(car, T, V, k, r):
    """Which triangles a camera in sector k can see. az: 0 behind the car, growing to its right (as Real.swift reckons it from the eye)."""
    skip = np.ascontiguousarray(car.glass[T[:, 0]], np.uint8); S = np.zeros(len(T), bool); W = 2560; H = 1200
    U = turns(r, SHOTS)
    for n in range(SHOTS):
        az = math.radians((k + r.uniform(-.25, 1.25)) * 360 / SECTORS); d = oval(az, r.uniform(2.9, 4.7)) * r.uniform(.93, 1.10); turn = U[n]; P = car.posed(turn * car.j['most'], road(turn, r), r.uniform(0, 6.2832), r.uniform(-.12, .12, 3), (r.uniform(-.03, .03), r.uniform(-.04, .04), r.uniform(-.03, .03)))
        h = (.75, 3.1)[n % 2] if n < 8 else r.uniform(.75, 3.1); e = np.array([-d * math.cos(az), -d * math.sin(az), h]); tan = max(.42, 2.75 / max(d - .4, 2.2)); i, _ = picture(T, P, camera(e, (0, 0, .6), tan, W, H), W, H, skip); S[i[i >= 0]] = True
    return widen(car, T, V, S)
def lit(car, T, V, k, r):          # ... and which the sun can, from as far off as makes no difference
    skip = np.ascontiguousarray(car.glass[T[:, 0]], np.uint8); S = np.zeros(len(T), bool)
    U = turns(r, 16)
    for n in range(16):
        a = math.radians((k + r.uniform(-.25, 1.25)) * 360 / SUNS); f = math.hypot(*SUN[:2]); to = np.array([f * math.cos(a), f * math.sin(a), SUN[2]]); turn = U[n]; P = car.posed(turn * car.j['most'], road(turn, r), r.uniform(0, 6.2832), r.uniform(-.12, .12, 3), (r.uniform(-.03, .03), r.uniform(-.04, .04), r.uniform(-.03, .03)))
        i, _ = picture(T, P, camera(np.array([.15, 0, .55]) + to * 400, (.15, 0, .55), 2.75 / 400, 1536, 1536), 1536, 1536, skip); S[i[i >= 0]] = True
    return widen(car, T, V, S)
def spokes(car, T):          # a wheel's spokes are left out when it turns fast (dress.py, veils: their corners say 1): a triangle thinned across their end gets the like corner of theirs
    from scipy.spatial import cKDTree
    e = car.C['n'][:, 3] > 16000; m = e[T]; mixed = np.where((car.part[T[:, 0]] >= 16) & (car.part[T[:, 0]] < 20) & m.any(1) & ~m.all(1))[0]; T = T.copy()
    for w in range(16, 20):          # (theirs or the ring's, whichever lies nearer; where neither does within 3 mm it stays)
        i = mixed[car.part[T[mixed, 0]] == w]
        if not len(i): continue
        A, B, cost = T[i].copy(), T[i].copy(), []
        for X, want in ((A, True), (B, False)): k = np.where((e == want) & (car.part == w) & np.isin(car.mat, np.unique(car.mat[T[i]])))[0]; q, c = np.where(m[i] != want); d, n = cKDTree(car.P[k]).query(car.P[X[q, c]]); X[q, c] = k[n]; z = np.zeros(len(i)); np.maximum.at(z, q, d); cost.append(z)
        a, b = cost; T[i] = np.where((np.minimum(a, b) < .003)[:, None], np.where((a <= b)[:, None], A, B), T[i])
    e_ = e[T]; mixed = mixed[(e_.any(1) & ~e_.all(1))[mixed]]
    print('triangles across the spokes\' end left', len(mixed)); return T
def main(d, out):
    t0 = time.time(); os.makedirs(out, exist_ok=True); car = Car(d); fine = spokes(car, thin(car, .0007, .0015)); g = car.glass[fine[:, 0]]; p = car.part[fine[:, 0]]; turns = (p >= 12) & (p < 20); fine = np.concatenate([fine[~g & ~turns], fine[turns], fine[g]]); ns, nt, ng = int((~g & ~turns).sum()), int(turns.sum()), int(g.sum())
    rough = thin(car, .0015, .003, 6, 1.0, 1.2); rough = rough[~car.glass[rough[:, 0]]]; print('thinned to', ns, nt, ng, 'and', len(rough), round(time.time() - t0), 's', flush=True)
    V, Vr = rings(car, fine), rings(car, rough); M = np.zeros(len(fine), np.uint64); R = np.zeros(len(rough), np.uint32)
    with ThreadPoolExecutor(2) as x:
        for k, S in enumerate(x.map(lambda k: seen(car, fine, V, k, np.random.default_rng(100 + k)), range(SECTORS))): M |= S.astype(np.uint64) << np.uint64(k)
        for k, S in enumerate(x.map(lambda k: lit(car, rough, Vr, k, np.random.default_rng(900 + k)), range(SUNS))): R |= S.astype(np.uint32) << np.uint32(k)
    ever = (M[:ns + nt] != 0); print('never seen', int((~ever).sum())); cnt = lambda m, a, b: [int(((m[a:b] >> m.dtype.type(k)) & m.dtype.type(1)).sum()) for k in range(SECTORS if m is M else SUNS)]
    with open(out + '/less.bin', 'wb') as h: h.write(fine.astype('<u4').tobytes()); h.write(rough.astype('<u4').tobytes()); h.write(M[:ns + nt].astype('<u8').tobytes()); h.write(R.astype('<u4').tobytes())
    a, b, c = cnt(M, 0, ns), cnt(M, ns, ns + nt), cnt(R, 0, len(rough)); json.dump(dict(car=car.bytes, sum=car.sum, corners=car.n, solid=ns, turns=nt, glass=ng, rough=len(rough), sectors=SECTORS, suns=SUNS, near=2.7, far=7.2, low=.8, high=3.05, sunHigh=SUN[2]), open(out + '/less.json', 'w'))
    print('solid by sector', a, '\nturning', b, '\nfor the sun', c, '\n', os.path.getsize(out + '/less.bin') // 1024, 'KB', round(time.time() - t0), 's')
if __name__ == '__main__': main(*sys.argv[1:3])
