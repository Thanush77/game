"""SALTLINE ring: the phone's frames of the swipe, quickly (ringc.c), from the phone's own files.  import ring_c; see Ring.frame. Used by ring_phone.py and the measurements."""
import os, json, math, ctypes, subprocess, tempfile, hashlib, collections, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(HERE, 'ringc.c'); SO = os.path.join(tempfile.gettempdir(), 'ringc-%s.so' % hashlib.md5(open(C, 'rb').read()).hexdigest()[:10])
if not os.path.exists(SO): subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', C, '-o', SO + '~', '-lm'], check=True); os.replace(SO + '~', SO)
L = ctypes.CDLL(SO); f32, i32 = ctypes.c_float, ctypes.c_int; ptr = lambda a: a.ctypes.data_as(ctypes.c_void_p)
class Set(ctypes.Structure): _fields_ = [('M', f32 * 9), ('t', f32 * 3), ('f', f32), ('vf', f32), ('grow', f32), ('bias', f32), ('share', f32), ('rim', f32), ('trust', f32 * 4), ('pos', f32 * 3), ('fw', f32 * 3), ('rt', f32 * 3), ('up', f32 * 3), ('eye', f32 * 3), ('ground', f32), ('round', f32), ('s0', f32), ('s1', f32), ('pw', f32), ('low', f32), ('VW', i32), ('VH', i32), ('W', i32), ('H', i32), ('part', i32), ('layer', i32), ('cut', i32)]
QT = np.dtype([('x', '<u2'), ('y', '<u2'), ('s', '<u2'), ('flag', '<u2'), ('w0', '<f4'), ('wx', '<f4'), ('wy', '<f4')]); TMP = tempfile.gettempdir()
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (x - a) / (b - a))))
def picture(f):
    t = os.path.join(TMP, 'rc-%d.bmp' % os.getpid()); subprocess.run([os.environ.get('ASTC_BIN', 'astcenc-avx2'), '-dl', f, t, '-silent'], check=True); b = np.fromfile(t, np.uint8); os.remove(t)
    at, w, h = [int(b[k:k + 4].view(np.int32)[0]) for k in (10, 18, 22)]; n = int(b[28]) // 8; row = (w * n + 3) // 4 * 4; i = b[at:at + row * abs(h)].reshape(abs(h), row)[:, :w * n].reshape(abs(h), w, n); i = i[::-1] if h > 0 else i
    return np.ascontiguousarray(i if n == 4 else np.dstack([i, np.full(i.shape[:2], 255, np.uint8)]))
class Opt: s0 = 0.0; pw = 4.0; floor = 0.03; band = (0.3, 0.7); fade = (0.0, 0.45); every = 1
class Ring:
    """rd: the ring's folder (index.json, r*); fd: the views down the road (index.json, v*)"""
    def __init__(s, rd, fd, keep=60):
        I = json.load(open(rd + '/index.json')); J = json.load(open(fd + '/index.json')); s.turn = I['turn']; by = {}; s.c = collections.OrderedDict(); s.keep = keep
        for v in I['views']: by.setdefault(v['face'], []).append(dict(v, upv=v['up'], tanH=v['tan'][0], tanV=v['tan'][1], d=rd))
        s.low = [k for k in by if by[k][0]['forward'][2] < -0.6]; s.faces = {k: sorted(v, key=lambda v: v['s']) for k, v in by.items()}; s.order = sorted(by, key=lambda k: (k not in s.low, k))
        s.fwd = sorted([dict(v, upv=v['up'], tanH=J['tanH'], tanV=J['tanV'], size=J['size'], face=0, d=fd) for v in J['views']], key=lambda v: v['s'])
    def load(s, v):
        n = os.path.join(v['d'], v['name'])
        if n not in s.c:
            q = np.fromfile(n + '.q', QT); s.c[n] = (np.ascontiguousarray(q[:v['front']]), np.ascontiguousarray(q[v['front']:]), picture(n + '.astc'), picture(n + '-b.astc'))
            while len(s.c) > s.keep: s.c.popitem(last=False)
        s.c.move_to_end(n); return s.c[n]
    def looks(s, c, o):
        """what Playback.chooseRing takes: [(view behind, view ahead or None, its share, low, face)] in drawing order"""
        eye = np.array(c['pos'][:2]); way = np.array([math.cos(c['yaw']), math.sin(c['yaw'])]); look = math.atan2(c['forward'][1], c['forward'][0]); half = math.degrees(math.atan(c['tanH'])); off = (math.degrees(look - c['yaw']) + 180) % 360 - 180; out = []
        def among(l, shift):
            a = b = None; da, db = -20.0, 20.0
            for v in l:
                d = float((np.array(v['pos'][:2]) - eye) @ way) - shift
                if d <= 0:
                    if d > da: da, a = d, v
                elif d < db: db, b = d, v
            if a is None: return b, None, 0.0
            if b is None: return a, None, 0.0
            return a, b, -da / max(db - da, 0.01)
        def seen(v): az = math.degrees(math.atan2(v['forward'][1], v['forward'][0]) - look); return abs((az + 180) % 360 - 180) <= math.degrees(math.atan(v['tanH'])) + half + 2
        near = lambda l: min(l, key=lambda v: (v['pos'][0] - eye[0]) ** 2 + (v['pos'][1] - eye[1]) ** 2)
        for k in s.order:
            if not seen(near(s.faces[k])): continue
            a, b, t = among(s.faces[k], 0); a is not None and out.append((a, b, smooth(*o.band, t) if b else 0.0, k in s.low, k))
        if s.fwd and seen(near(s.fwd)):
            at = sum(q[3] for q in out)
            if abs(off) > 5.7:
                for back in (-7.0, -3.0):
                    a, b, t = among(s.fwd, back)
                    if a is not None: out.insert(at, (a, b, smooth(*o.fade, t) if b else 0.0, False, 0)); at += 1
            a, b, t = among(s.fwd, 0); a is not None and out.append((a, b, smooth(*o.fade, t) if b else 0.0, False, 0))
        return out, off
    def frame(s, c, o=Opt, sky=None):
        """c: pos, right, upv, forward, tanH, size, yaw -> picture (b g r), how drawn out (ringc.c: col), empty"""
        W, H = c['size']; f = W / 2 / c['tanH']; lay = [(np.zeros((H, W, 5), np.float32), np.zeros((H, W), np.float32)) for _ in (0, 1)]; Z = np.zeros((H, W), np.float32); todo, off = s.looks(c, o); x = min(1, max(0, (math.radians(abs(off)) - 0.12) / 0.45)); D = np.stack([np.array(c['right']), -np.array(c['upv']), np.array(c['forward'])])
        for which in (0, 1):
            for n, (va, vb, w, low, face) in enumerate(todo):
                v = (va, vb)[which]
                if v is None: continue
                share = ((1 - w, w)[which] + o.floor) * (0.05 if low else 1)
                if share <= 0: continue
                fr, bk, pic, bp = s.load(v); A = np.stack([np.array(v['right']), -np.array(v['upv']), np.array(v['forward'])]); k = Set(); k.M[:] = list((D @ A.T).ravel()); k.t[:] = list(D @ (np.array(v['pos']) - np.array(c['pos']))); k.f = f; k.VW, k.VH = v['size']; k.vf = k.VW / 2 / v['tanH']; k.grow = 0.75; k.bias = (1.0, 1.15)[which] * 1.03 ** n; k.share = share; k.rim = 0.09
                k.trust[:] = [0, 1.0, 0.01, 0.002]; k.pos[:] = v['pos']; k.fw[:] = list(map(float, c['forward'])); k.rt[:] = list(map(float, c['right'])); k.up[:] = list(map(float, c['upv'])); k.eye[:] = list(map(float, c['pos'])); k.ground = v['car'][2] if 'car' in v else v['pos'][2] - 1.9; k.round = x * x * (3 - 2 * x); k.s0, k.s1, k.pw, k.low = o.s0, 2868 / W, o.pw, 0.02; k.W, k.H = W, H
                for part in (0, 1, 2):
                    k.part = part; k.layer = 2 if part == 1 else 1; q, p = (bk, bp) if part == 1 else (fr, pic); L.part(ptr(q), len(q), ctypes.byref(k), ptr(p), p.shape[1], p.shape[0], ptr(lay[which][0]), ptr(lay[which][1]), ptr(Z))
        (ca, ta), (cb, tb) = lay; tot = ta + tb; none = tot <= 0; g = (ca * ta[..., None] + cb * tb[..., None]) / np.maximum(tot, 1e-12)[..., None]; return g[..., :3].clip(0, 255).astype(np.uint8), g[..., 3:], none, todo
class Shots:
    """what Playback.chooseShots and encodeShots draw (24 December, evening): every picture by itself, weighed by how near it was taken and how far it is drawn out"""
    s0 = 2.2; pw = 2.0; back = 1e-3; sharp = 4.0; most = 10; reach = 13.0; low = 0.05; skip = 0.0; cost = 0.0          # cost: how many times each pixel is drawn
    def __init__(s, ring, **o): s.r = ring; s.__dict__.update(o)
    def pick(s, c):
        eye = np.array(c['pos']); look = math.atan2(c['forward'][1], c['forward'][0]); half = math.degrees(math.atan(c['tanH'])) + 2; o = []
        for l in list(s.r.faces.values()) + [s.r.fwd]:
            for v in l:
                d = float(np.linalg.norm(np.array(v['pos']) - eye))
                if d >= s.reach: continue
                az = math.degrees(math.atan2(v['forward'][1], v['forward'][0]) - look)
                if abs((az + 180) % 360 - 180) < math.degrees(math.atan(v['tanH'])) + half: o.append((d, v))
        o.sort(key=lambda q: q[0]); main = [d for d, v in o if v['forward'][2] >= -0.6]; cut = main[s.most] if len(main) > s.most else s.reach; close = lambda d: (0.8 / (d + 0.4)) ** s.sharp; least = close(cut); full = close(main[0])
        return [(max(0.0, close(d) - least) / full * (s.low if v['forward'][2] < -0.6 else 1), d, v) for d, v in o if close(d) > least]
    def one(s, c, v):
        off = (math.degrees(math.atan2(c['forward'][1], c['forward'][0]) - c['yaw']) + 180) % 360 - 180; W, H = c['size']; x = min(1, max(0, (math.radians(abs(off)) - 0.12) / 0.45)); D = np.stack([np.array(c['right']), -np.array(c['upv']), np.array(c['forward'])]); col = np.zeros((H, W, 5), np.float32); T = np.zeros((H, W), np.float32); Z = np.zeros((H, W), np.float32)
        fr, bk, pic, bp = s.r.load(v); B = np.stack([np.array(v['right']), -np.array(v['upv']), np.array(v['forward'])]); k = Set(); k.M[:] = list((D @ B.T).ravel()); k.t[:] = list(D @ (np.array(v['pos']) - np.array(c['pos']))); k.f = W / 2 / c['tanH']; k.VW, k.VH = v['size']; k.vf = k.VW / 2 / v['tanH']; k.grow = 0.75; k.bias = 1; k.share = 1; k.rim = 0.09
        k.trust[:] = [0, 1, s.back, s.back / 5]; k.pos[:] = v['pos']; k.fw[:] = list(map(float, c['forward'])); k.rt[:] = list(map(float, c['right'])); k.up[:] = list(map(float, c['upv'])); k.eye[:] = list(map(float, c['pos'])); k.ground = v['car'][2] if 'car' in v else v['pos'][2] - 1.9; k.round = x * x * (3 - 2 * x); k.s0, k.s1, k.pw, k.low = s.s0, 2868 / W, s.pw, 1e-4; k.W, k.H = W, H
        for part in (0, 1, 2): k.part = part; k.layer = 2 if part == 1 else 1; q, p = (bk, bp) if part == 1 else (fr, pic); L.part(ptr(q), len(q), ctypes.byref(k), ptr(p), p.shape[1], p.shape[0], ptr(col), ptr(T), ptr(Z))
        return col, T
    def frame(s, c, drop=()):
        W, H = c['size']; A = np.zeros((H, W, 5), np.float32); S = np.zeros((H, W), np.float32); pk = sorted([q for q in s.pick(c) if q[2]['name'] not in drop], key=lambda q: -q[0]); s.cost = 0.0
        for q, d, v in pk:          # (best first; what has less than `skip` of the weight that is there already counts nought, so where a picture cannot have more it is not drawn at all)
            col, T = s.one(c, v); open_ = q > s.skip * S; s.cost += float((open_ & (T > 0)).mean()); w = np.maximum(T * q - s.skip * S, 0); A += col * w[..., None]; S += w
        A /= np.maximum(S, 1e-30)[..., None]; return A[..., :3].clip(0, 255).astype(np.uint8), A[..., 3:], S <= 0, pk
