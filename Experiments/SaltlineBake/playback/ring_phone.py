"""SALTLINE ring: a frame of the swipe round the car as the phone draws it, made on the CPU from the very files the phone gets (ring.py's drawing).
  ASTC_BIN=... PB_SOFT=1 python3 ring_phone.py RINGDIR FORWARDDIR OUT X[:across] DEG [DEG ...]     X: the car's road metre (5436 to 6432)
RINGDIR: index.json (ring.py join) + r*.astc, r*.q, d*; FORWARDDIR: index.json + v*.astc, v*.q (km.py join). W, H: the frame's size (2868 x 1320); THIN=1: only every place 12 m apart; PITCH: how the finger tips the camera (rad, -0.05
to 0.15), WIDE: the lens opened (degrees, 2.3 at full speed), TIP=1: not lowered for the pictures' upper edge."""
import sys, os, json, math, subprocess, tempfile; os.environ['PB_SOFT'] = '1'; A = sys.argv[1:]; sys.argv = ['ring_phone', '']
import numpy as np, cv2, ring as R
from layers import QT
TMP = os.environ.get('RP_TMP', tempfile.gettempdir())
def picture(f):
    """(by way of a BMP: ten times as quick as PNG)"""
    t = os.path.join(TMP, 'rp-%d.bmp' % os.getpid()); subprocess.run([os.environ['ASTC_BIN'], '-dl', f, t, '-silent'], check=True); b = np.fromfile(t, np.uint8); os.remove(t)
    at, w, h = [int(b[k:k + 4].view(np.int32)[0]) for k in (10, 18, 22)]; n = int(b[28]) // 8; row = (w * n + 3) // 4 * 4; i = b[at:at + row * abs(h)].reshape(abs(h), row)[:, :w * n].reshape(abs(h), w, n); return np.ascontiguousarray(i[::-1] if h > 0 else i)
class Eye: pass
class Line(R.Line):
    def __init__(s, d, face, views): s.d, s.face, s.v, s.c = d, face, sorted(views, key=lambda v: v['s']), {}
    def get(s, k):
        if k not in s.c:
            m = s.v[k]; n = os.path.join(s.d, m['name']); q = np.fromfile(n + '.q', QT); rg = picture(n + '.astc'); V = Eye(); V.W, V.H = m['size']; V.f = V.W / 2 / m['tanH']
            s.c[k] = (q[:m['front']], q[m['front']:], np.ascontiguousarray(rg[..., :3]), np.ascontiguousarray(picture(n + '-b.astc')[..., :3]), (rg[..., 3] >= 5).astype(np.uint8) + 1, V, rg[..., 3].astype(np.float32) / 255)
            if len(s.c) > 4: del s.c[next(iter(s.c))]
        return s.c[k]
def load(rd, fd):
    I = json.load(open(rd + '/index.json')); J = json.load(open(fd + '/index.json')); by = {}
    for v in I['views']: by.setdefault(v['face'], []).append(dict(v, upv=v['up'], tanH=v['tan'][0], tanV=v['tan'][1]))
    low = [k for k in by if by[k][0]['forward'][2] < -0.6]; out = []
    for k in sorted(by, key=lambda k: (k not in low, k)):
        w = by[k]
        if os.environ.get('THIN'):
            w = sorted(w, key=lambda v: v['s']); keep = []; last = -1e9
            for i, v in enumerate(w):
                if (w[i + 1]['s'] if i + 1 < len(w) else 1e9) - last > 12.5: keep.append(v); last = v['s']
            w = keep
        out.append(Line(rd, k, w)); out[-1].low = k in low
    out.append(Line(fd, 0, [dict(v, upv=v['up'], tanH=J['tanH'], tanV=J['tanV'], size=J['size']) for v in J['views']])); return out, I['turn']
def cam(L, X, deg, W, H, lat=0.0, pitch=0.0): return R.camera([l for l in L if l.face], X, deg, W, H, lat, pitch)
def over_top(L, c, off):
    """Playback.overTop: how far the camera must look lower so that the frame does not pass the pictures' upper edge; off: its heading from the road's (rad)"""
    seen = []
    for l in L:
        if getattr(l, 'low', False): continue
        at = np.array(c['car'][:2]) - (5 * np.array(c['forward'][:2]) / np.linalg.norm(c['forward'][:2]) if l.face == 0 else 0); v = min(l.v, key=lambda v: math.dist((v['pos'] if l.face == 0 else v['car'])[:2], at)); seen.append((np.array(v['forward']), np.array(v['right']), np.array(v['upv']), v['tanH'], v['tanV']))
    share = max(0, min(1, (abs((off + math.pi) % (2 * math.pi) - math.pi) - 0.06) / 0.16)); W, H = c['size']; wide = c['tanH']; high = wide * H / W; yaw = math.atan2(c['forward'][1], c['forward'][0]); pitch = math.asin(c['forward'][2]); lower = 0.0; first = None
    for _ in range(3):
        f, r, u = axes(yaw, pitch - lower); room = np.full(13, -0.3)
        for i in range(13):
            d = f + r * ((i / 6 - 1) * wide) + u * high
            for q in seen:
                z = d @ q[0]
                if z >= 0.05 and abs(d @ q[1]) / z < q[3]: room[i] = max(room[i], q[4] - d @ q[2] / z)
        least = room.min(); first = least if first is None else first
        if _ < 2: need = 0.028 - least; lower += 0.5 * (need + math.sqrt(need * need + 0.00006)) * 0.85
    return min(lower, 0.3) * share, first, least
def axes(yaw, p): cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(p), math.sin(p); return np.array([cy * cp, sy * cp, sp]), np.array([sy, -cy, 0]), np.array([-cy * sp, -sy * sp, cp])
def tipped(L, c, wide=0.0, limit=True):
    """the camera with its lens opened by `wide` degrees (Drive.swift, at speed and full throttle 2.3), and lowered as the phone does it"""
    W, H = c['size']; c = dict(c, tanH=math.tan(math.atan(c['tanH'] * H / W) + math.radians(wide / 2)) * W / H); yaw = math.atan2(c['forward'][1], c['forward'][0]); s = over_top(L, c, yaw - c['yaw'])
    if limit: c['forward'], c['right'], c['upv'] = axes(yaw, math.asin(c['forward'][2]) - s[0])
    return c, s
SKY = np.array([[0.6712, 0.7039, 0.7488], [-0.9857, -0.8707, -0.5718], [-0.0539, -0.0038, 0.0471], [0.2803, 0.2597, 0.2241], [0.1472, 0.1523, 0.165]])
def sky(g, c):
    """rg_mix: what no picture shows"""
    W, H = c['size']; m = g.max(-1) == 0; yy, xx = np.nonzero(m); d = np.array(c['forward']) + ((xx + 0.5) / W * 2 - 1)[:, None] * c['tanH'] * np.array(c['right']) + (1 - (yy + 0.5) / H * 2)[:, None] * c['tanH'] * H / W * np.array(c['upv']); d /= np.linalg.norm(d, axis=-1, keepdims=True); s = d @ R.SUN; z = np.clip(d[:, 2], 0.12, 0.36)
    q = np.clip(np.stack([np.ones(len(d)), z, s, s * s, s ** 3], 1) @ SKY, 0, 1); k = R.smooth(0.02, 0.10, d[:, 2])[:, None]; g[m] = (((1 - k) * np.array([0.27, 0.28, 0.27]) + k * q)[:, ::-1] * 255).astype(np.uint8); return g
def frame(L, turns, rd, c, deg, car=True):
    W, H = c['size']; f = W / 2 / c['tanH']; near = [Line.__new__(Line) for _ in L]          # (only the views round there: stand() looks at all of them)
    for n, l in zip(near, L):
        n.__dict__.update(l.__dict__); keep = [i for i, v in enumerate(l.v) if math.dist(v['pos'][:2], c['car'][:2]) < 45]; n.v = [l.v[i] for i in keep]; n.get = (lambda l, keep: lambda k: l.get(keep[k]))(l, keep)
    d = abs((deg + 180) % 360 - 180); x = min(1, max(0, (math.radians(d) - 0.12) / 0.45)); R.ROUND = x * x * (3 - 2 * x)
    g, st = R.ring_frame([n for n in near if n.v], c, f, W, H, np.array([math.cos(c['yaw']), math.sin(c['yaw'])]), deg, math.degrees(math.atan(c['tanH'])), fade=(0.0, 0.45))
    g = sky(g, c)
    if car and turns:
        for t in turns:
            p = os.path.join(rd, t['name'] + '.png'); os.path.exists(p) or cv2.imwrite(p, picture(p[:-4] + '.astc'))
        g = R.draw_car(g, rd, turns, c, f, W, H, c['car'], c['yaw'])
    return g, st
if __name__ == '__main__':
    rd, fd, out, X, *degs = A; X, lat = (X + ':0').split(':')[:2]; L, T = load(rd, fd); W, H = int(os.environ.get('W', 2868)), int(os.environ.get('H', 1320))
    for d in degs:
        c = cam(L, float(X), float(d), W, H, float(lat), float(os.environ.get('PITCH', 0))); c, tip = tipped(L, c, float(os.environ.get('WIDE', 0)), 'TIP' not in os.environ);  g, st = frame(L, T, rd, c, float(d), 'NOCAR' not in os.environ); cv2.imwrite('%s-%s-%03d.jpg' % (out, X, float(d)), g, [1, 93])
        print(X, d, 'holes %.4f guess %.4f room %.3f lowered %.3f room %.3f' % (st['holes'], st['guess'], tip[1], tip[0], tip[2]), *st['used'], flush=True)
