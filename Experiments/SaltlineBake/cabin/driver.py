"""SALTLINE: the race driver (24 December 2026). A human body (MakeHuman's base mesh, CC0) seated in the car's middle seat, in a race suit, gloves, boots, a full helmet with
its visor, belts; its hands hold the steering wheel, and for every angle of the wheel the arms are worked out anew (two bones and the wrist). Pure numpy, used inside Blender by cabin.py.
Axes as the car's: x ahead, y left, z up, metres."""
import json, math, os
import numpy as np
WHEEL = np.array([0.885, 0.0, 0.617]); AXIS = np.array([0.947, 0.0, -0.321]); AXIS /= np.linalg.norm(AXIS); GRIP = 0.145          # the steering wheel's middle, its axle (away from the driver), the rim's radius

def rot(axis, a):
    x, y, z = np.asarray(axis, float) / (np.linalg.norm(axis) + 1e-12); c, s = math.cos(a), math.sin(a); t = 1 - c
    return np.array([[t*x*x+c, t*x*y-s*z, t*x*z+s*y], [t*x*y+s*z, t*y*y+c, t*y*z-s*x], [t*x*z-s*y, t*y*z+s*x, t*z*z+c]])
def between(a, b):          # the smallest turn that brings a onto b
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b); v = np.cross(a, b); c = float(a @ b)
    if np.linalg.norm(v) < 1e-9: return np.eye(3) if c > 0 else rot([0, 0, 1] if abs(a[2]) < .9 else [1, 0, 0], math.pi)
    return rot(v, math.atan2(np.linalg.norm(v), c))
def frame(x, up):          # columns: x, the part of up across it, the third
    x = x / np.linalg.norm(x); y = up - x * (up @ x); y /= np.linalg.norm(y); return np.stack([x, y, np.cross(x, y)], 1)

class Body:
    def __init__(s, folder, scale=0.955):
        V, F, G, g = [], [], [], ''
        for l in open(os.path.join(folder, 'base.obj')):
            if l.startswith('v '): V.append([float(a) for a in l.split()[1:4]])
            elif l.startswith('g '): g = l.split()[1]
            elif l.startswith('f '): F.append([int(a.split('/')[0]) - 1 for a in l.split()[1:]]); G.append(g)
        V = np.array(V)
        for name, much in (('universal-male-young-averagemuscle-averageweight.target', 1.0), ('caucasian-male-young.target', 1.0), ('male-young-averagemuscle-averageweight-averageheight.target', 1.0)):
            f = os.path.join(folder, name)
            if os.path.exists(f) and os.path.getsize(f) > 1000:
                for l in open(f):
                    a = l.split()
                    if len(a) == 4 and a[0].isdigit(): V[int(a[0])] += much * np.array([float(x) for x in a[1:]])
                print('DRIVER target', name)
        s.rest = np.stack([V[:, 2], V[:, 0], V[:, 1]], 1) * 0.1          # (theirs: decimetres, y up, looking along z, x to their left)
        body = [k for k in range(len(F)) if G[k] == 'body']; use = np.unique(np.concatenate([F[k] for k in body])); high = s.rest[use]; tall = high[:, 2].max() - high[:, 2].min(); k = 1.76 * scale / tall
        s.rest = (s.rest - [0, 0, high[:, 2].min()]) * k; print('DRIVER body %d points, %d faces, %.2f m tall' % (len(use), len(body), tall * k))
        s.faces = [F[k] for k in body]; s.use = use
        j = json.load(open(os.path.join(folder, 'default.mhskel'))); s.bones = j['bones']; J = {n: s.rest[np.array(i)].mean(0) for n, i in j['joints'].items()}
        s.head = {b: J[q['head']] for b, q in s.bones.items()}; s.tail = {b: J[q['tail']] for b, q in s.bones.items()}; s.up = {b: q.get('parent') for b, q in s.bones.items()}
        w = json.load(open(os.path.join(folder, 'default_weights.mhw')))['weights']; s.names = list(s.bones); W = np.zeros((len(V), len(s.names)), np.float32)
        for b, l in w.items():
            if b in s.bones and l: a = np.array(l); W[a[:, 0].astype(int), s.names.index(b)] = a[:, 1]
        W /= np.maximum(W.sum(1, keepdims=True), 1e-6); s.W = W
        s.order = []; left = list(s.names)
        while left:
            for b in list(left):
                if s.up[b] is None or s.up[b] in s.order: s.order.append(b); left.remove(b)
    def pose(s, turn, hip):
        """turn: bone -> its whole turn in the car's axes (a bone without one goes with its parent); hip: where the root's head goes. Returns the points and the bones' places."""
        R, H = {}, {}
        for b in s.order:
            p = s.up[b]
            if p is None: R[b] = turn.get(b, np.eye(3)); H[b] = np.asarray(hip, float); continue
            R[b] = turn[b] if b in turn else R[p]; H[b] = H[p] + R[p] @ (s.head[b] - s.head[p])
        V = np.zeros_like(s.rest)
        for i, b in enumerate(s.names):
            w = s.W[:, i]; on = w > 0
            if on.any(): V[on] += w[on, None] * ((s.rest[on] - s.head[b]) @ R[b].T + H[b])
        return V, R, H

CURL = (48, 68, 48)
def seat(b, wheel_turn):
    """The driver as he sits, the steering wheel turned by wheel_turn (radians, positive: the car goes left; seen by him against the clock)."""
    lean = rot([0, 1, 0], -math.radians(36))          # the seat's back leans 31 degrees; he faces +x
    t = {}; first = [n for n in b.order if b.up[n] is None][0]
    t[first] = lean; spine = [n for n in b.order if n.startswith('spine')]
    for k, n in enumerate(sorted(spine, reverse=True)): t[n] = rot([0, 1, 0], -math.radians(38 - 1.0 * k))          # (05 the lowest)
    neck = sorted([n for n in b.order if n.startswith('neck')])
    for k, n in enumerate(neck): t[n] = rot([0, 1, 0], -math.radians(26 - 9 * k))
    t['head'] = rot([0, 1, 0], math.radians(3)) @ rot([0, 0, 1], 0.10 * max(-1, min(1, wheel_turn)))
    hip = np.array([0.555, 0.0, 0.200]); V, R, H = b.pose(t, hip)
    # legs: thigh and shin to the pedals (the brake left, the throttle right), knees a little apart
    for side, foot in (('L', np.array([1.335, 0.115, 0.205])), ('R', np.array([1.335, -0.115, 0.205]))):
        limb(b, t, R, H, ['upperleg01.' + side, 'upperleg02.' + side], ['lowerleg01.' + side, 'lowerleg02.' + side], 'foot.' + side, foot, np.array([0.1, 0.35 if side == 'L' else -0.35, 1.0]))
        up = b.tail['foot.' + side] - b.head['foot.' + side]; t['foot.' + side] = between(up, np.array([0.55, 0.0, 0.55 if side == 'L' else 0.5]))
    V, R, H = b.pose(t, hip); W = rot(AXIS, -wheel_turn)          # (seen along the axle, away from him, a turn to the left runs against the clock)
    for side, sg in (('L', 1.0), ('R', -1.0)):
        out = W @ np.array([0.0, sg, 0.0]); up = W @ np.cross(AXIS, [0.0, 1.0, 0.0]) * -1.0; up = up if (W.T @ up)[2] > 0 else -up          # from the wheel's middle to this hand; along the rim there, upward
        grip = WHEEL + out * GRIP; back = -AXIS          # (toward him)
        # the hand: its fingers go round the rim, the palm lies on its outer side, the knuckles look ahead and out, the thumb up along the rim
        hand = 'wrist.' + side; mid = b.head['finger3-1.' + side]; wrist = b.head[hand]; thumb = b.head['finger1-2.' + side] if 'finger1-2.' + side in b.head else b.head['finger1-1.' + side]
        x0 = mid - wrist; rest = frame(x0, thumb - wrist)          # (at rest: along the hand; toward the thumb)
        along = -back * 0.86 + out * 0.10 - up * 0.10; want = frame(along, up); Rh = want @ rest.T
        palm = 0.62 * np.linalg.norm(x0); wristAt = grip + out * 0.030 - want[:, 0] * palm * 1.0 - AXIS * 0.012
        t[hand] = Rh
        for n in b.order:          # the fingers curl round the rim, the thumb lies along it
            if n.startswith('metacarpal') and n.endswith(side): t[n] = Rh
        across = want[:, 1] * (1 if side == 'L' else 1)
        for f in range(2, 6):
            for q, a in enumerate(CURL):
                n = 'finger%d-%d.%s' % (f, q + 1, side)
                if n in b.bones: bend = sum(CURL[:q + 1]); t[n] = rot(across, math.radians(bend) * (-1 if side == 'L' else 1)) @ Rh
        for q, (a, c, d) in enumerate(((0.80, -0.42, 0.42), (0.80, -0.62, 0.10), (0.72, -0.70, -0.12))):          # the thumb bends over the rim: up along it, inward, and round it
            n = 'finger1-%d.%s' % (q + 1, side)
            if n in b.bones: t[n] = between(Rh @ (b.tail[n] - b.head[n]), up * a + out * c + AXIS * d) @ Rh
        # where the fist closes: the middle of the circle its four fingers make; the wrist goes where that middle lies in the rim
        arm = (['upperarm01.' + side, 'upperarm02.' + side], ['lowerarm01.' + side, 'lowerarm02.' + side], hand, None, np.array([-0.25, sg * 0.75, -0.75]))
        for _ in range(3):
            R, H = shoulder(b, t, hip, R, H, side, wristAt)
            limb(b, t, R, H, *arm[:3], wristAt, arm[4]); _, R2, H2 = b.pose(t, hip); q = []
            for f in (2, 3, 4):
                n = ['finger%d-%d.%s' % (f, k, side) for k in (1, 2, 3)]; pts = np.array([H2[m] for m in n] + [H2[n[2]] + R2[n[2]] @ (b.tail[n[2]] - b.head[n[2]])]); e1, e2 = want[:, 0], want[:, 2]; xy = np.stack([pts @ e1, pts @ e2], 1)
                A = np.concatenate([2 * xy, np.ones((4, 1))], 1); c = np.linalg.lstsq(A, (xy ** 2).sum(1), rcond=None)[0]; q.append(e1 * c[0] + e2 * c[1] + want[:, 1] * (pts @ want[:, 1]).mean()); s_r = math.sqrt(max(c[2] + c[0] ** 2 + c[1] ** 2, 0))
            wristAt = wristAt + grip - np.mean(q, 0)
        b.fist = s_r; t[hand] = Rh
    return b.pose(t, hip)

def shoulder(b, t, hip, R, H, side, goal):
    """The shoulder goes along when the arm alone does not reach the rim (the hand that climbs over the top, from 45 degrees on: it hung up to 7 cm off, 24 December's car3.bin): the
    collar bone turns toward the goal by as little as is needed, 40 degrees at most."""
    c, u = 'clavicle.' + side, 'upperarm01.' + side; t.pop(c, None); _, R, H = b.pose(t, hip); most = 0.985 * (np.linalg.norm(b.head['lowerarm01.' + side] - b.head[u]) + np.linalg.norm(b.head['wrist.' + side] - b.head['lowerarm01.' + side]))
    a, d, g = H[c], H[u] - H[c], np.asarray(goal) - H[c]; axis = np.cross(d, g); axis /= np.linalg.norm(axis) + 1e-12; far = lambda q: np.linalg.norm(rot(axis, q) @ d - g)
    if far(0) <= most: return R, H
    lo, hi = 0.0, math.radians(40)
    if far(hi) > most: lo = hi
    else:
        for _ in range(24): m = (lo + hi) / 2; lo, hi = (m, hi) if far(m) > most else (lo, m)
    t[c] = rot(axis, hi if lo != hi else lo) @ R[c]; _, R, H = b.pose(t, hip); return R, H

def limb(b, t, R, H, upper, lower, end, goal, pole):
    """Two bones from where the upper one hangs to the goal, the joint between them toward the pole."""
    p = b.up[upper[0]]; a = H[p] + R[p] @ (b.head[upper[0]] - b.head[p]); l1 = np.linalg.norm(b.head[lower[0]] - b.head[upper[0]]); l2 = np.linalg.norm(b.head[end] - b.head[lower[0]])
    d = goal - a; n = np.linalg.norm(d); n1 = min(n, (l1 + l2) * 0.997); u = d / n; q = (l1 * l1 + n1 * n1 - l2 * l2) / (2 * n1); h = math.sqrt(max(l1 * l1 - q * q, 0)); side = pole - u * (pole @ u); side /= np.linalg.norm(side)
    k = a + u * q + side * h; e = a + u * n1
    v1 = b.head[lower[0]] - b.head[upper[0]]; v2 = b.head[end] - b.head[lower[0]]; bent = np.cross(v1, v2); bend = np.cross(k - a, e - k)
    if np.linalg.norm(bent) < 1e-6: bent = np.array([0, 1.0, 0])
    r1 = frame(k - a, bend) @ frame(v1, bent).T; r2 = frame(e - k, bend) @ frame(v2, bent).T
    for m in upper: t[m] = r1
    for m in lower: t[m] = r2

def helmet():
    """A full-face helmet round its own middle: points, faces, and what each face is (0 shell, 1 visor, 2 its seal, 3 the trim at the neck)."""
    nu, nv = 96, 64; P, F, K = [], [], []
    for i in range(nv + 1):
        el = math.pi * (0.5 - 0.86 * i / nv)          # from the crown to the neck's opening
        for j in range(nu):
            az = 2 * math.pi * j / nu; d = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
            r = 1 / ((abs(d[0]) / 0.140) ** 2.3 + (abs(d[1]) / 0.121) ** 2.3 + (abs(d[2]) / 0.134) ** 2.3) ** (1 / 2.3)
            chin = max(0, math.cos(az)) ** 3 * math.exp(-((el + 0.62) / 0.34) ** 2); r += 0.034 * chin                   # the chin guard stands forward
            r -= 0.012 * max(0, math.sin(abs(az))) * math.exp(-((el + 0.75) / 0.30) ** 2)                                  # drawn in at the jaw
            r += 0.006 * max(0, -math.cos(az)) * math.exp(-((el - 0.55) / 0.35) ** 2)                                     # a small lip behind
            vis = eye(az, el); r += -0.0045 * (1 if vis == 2 else 0) + 0.0025 * (1 if vis == 1 else 0); P.append(d * r)
    for i in range(nv):
        el = math.pi * (0.5 - 0.86 * (i + 0.5) / nv)
        for j in range(nu):
            az = 2 * math.pi * (j + 0.5) / nu; az = az - 2 * math.pi if az > math.pi else az
            F.append([i * nu + j, (i + 1) * nu + j, (i + 1) * nu + (j + 1) % nu, i * nu + (j + 1) % nu]); K.append(eye(az, el) if i < nv - 2 else 3)
    return np.array(P), F, np.array(K)
def eye(az, el):
    az = az - 2 * math.pi if az > math.pi else az; w = abs(az) / 1.32; top = 0.50 - 0.16 * w * w; low = -0.20 + 0.12 * w * w
    if w < 0.955 and low + 0.035 < el < top - 0.035: return 1
    return 2 if w < 1.0 and low < el < top else 0
