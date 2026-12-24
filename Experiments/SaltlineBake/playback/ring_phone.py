"""SALTLINE ring: a frame of the swipe round the car as the phone draws it, made on the CPU from the very files the phone gets (ring.py's drawing).
  ASTC_BIN=... PB_SOFT=1 python3 ring_phone.py RINGDIR FORWARDDIR OUT X[:across] DEG [DEG ...]     X: the car's road metre (5436 to 6432)
RINGDIR: index.json (ring.py join) + r*.astc, r*.q, d*; FORWARDDIR: index.json + v*.astc, v*.q (km.py join). W, H: the frame's size (2868 x 1320); THIN=1: only every place 12 m apart; T=0.5: the mix is
settled to the nearer place, as where the car stands (else as while it drives)."""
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
def frame(L, turns, rd, c, deg, car=True):
    W, H = c['size']; f = W / 2 / c['tanH']; near = [Line.__new__(Line) for _ in L]          # (only the views round there: stand() looks at all of them)
    for n, l in zip(near, L):
        n.__dict__.update(l.__dict__); keep = [i for i, v in enumerate(l.v) if math.dist(v['pos'][:2], c['car'][:2]) < 45]; n.v = [l.v[i] for i in keep]; n.get = (lambda l, keep: lambda k: l.get(keep[k]))(l, keep)
    d = abs((deg + 180) % 360 - 180); x = min(1, max(0, (math.radians(d) - 0.12) / 0.45)); R.ROUND = x * x * (3 - 2 * x)
    g, st = R.ring_frame([n for n in near if n.v], c, f, W, H, np.array([math.cos(c['yaw']), math.sin(c['yaw'])]), deg, math.degrees(math.atan(c['tanH'])), fade=(0.0, 0.45))
    if car and turns:
        for t in turns:
            p = os.path.join(rd, t['name'] + '.png'); os.path.exists(p) or cv2.imwrite(p, picture(p[:-4] + '.astc'))
        g = R.draw_car(g, rd, turns, c, f, W, H, c['car'], c['yaw'])
    return g, st
if __name__ == '__main__':
    rd, fd, out, X, *degs = A; X, lat = (X + ':0').split(':')[:2]; L, T = load(rd, fd); W, H = int(os.environ.get('W', 2868)), int(os.environ.get('H', 1320))
    for d in degs:
        c = cam(L, float(X), float(d), W, H, float(lat)); g, st = frame(L, T, rd, c, float(d), 'NOCAR' not in os.environ); cv2.imwrite('%s-%s-%03d.jpg' % (out, X, float(d)), g, [1, 93])
        print(X, d, 'holes %.4f guess %.4f' % (st['holes'], st['guess']), *st['used'], flush=True)
