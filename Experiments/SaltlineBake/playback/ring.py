"""SALTLINE playback, the ring: the pictures right round the car, cut into the phone's pieces, and drawn as the phone draws them.
  python3 ring.py pack RAW OUT        the faces v*.jpg/png + v*.z.npz and the car alone d*.png + d*.z.npz -> phone files and OUT/index.json (a part; ring.py join puts parts together)
  python3 ring.py join REPO PACK OUT  every branch saltline-ringp-PACK-* -> OUT with one index.json (needs git alone: this is what the Mac runs)
  python3 ring.py test RAW OUT FORWARD FORWARDOUT   the held-out frames t* of RAW against the phone's picture (FORWARD: the kilometre's own views round there, packed by layers.py)
What the ring is: README.md, 'The ring'."""
import sys, os, json, glob, math, subprocess, shutil, re
FACES = (82.0, 153.5, 225.0, 296.5)
def join(url, run, out):
    there = []          # (run: one pack number or several, a later one's pictures replace an earlier one's)
    for one in run.split():
        got = subprocess.run(['git', 'ls-remote', url, 'refs/heads/saltline-ringp-%s-*' % one], capture_output=True, text=True, check=True).stdout.split()
        there += sorted(b.split('refs/heads/')[1] for b in got if '/saltline-ringp-' in b)
    print(len(there), 'packs there', flush=True); ix = None
    if not there: sys.exit(4)
    os.makedirs(out, exist_ok=True)
    for b in there:
        mark = os.path.join(out, 'got-' + b + '.json')          # (each pack is fetched by itself and kept: after a break only the rest is fetched)
        if not os.path.exists(mark):
            t = os.path.join(os.environ.get('KM_TMP', '/tmp'), 'ring-' + b); shutil.rmtree(t, ignore_errors=True)
            r = subprocess.run(['git', 'clone', '-q', '--depth', '1', '--filter=blob:none', '--sparse', '-b', b, url, t], capture_output=True, text=True)
            if not r.returncode: r = subprocess.run(['git', '-C', t, 'sparse-checkout', 'set', 'ring'], capture_output=True, text=True)          # (only the phone files: some packs hold the cutting's working files too)
            if r.returncode: print('not fetched:', b, r.stderr[-200:]); sys.exit(5)
            shutil.rmtree(t + '/.git'); p = t + '/ring'
            for f in glob.glob(p + '/*'):
                if not f.endswith('index.json'): shutil.move(f, os.path.join(out, os.path.basename(f)))
            shutil.move(p + '/index.json', mark); shutil.rmtree(t)
        i = json.load(open(mark))
        if ix is None: ix = dict(i, views=[], turn=[])
        for k in i: ix.setdefault(k, i[k])
        ix['views'] += i['views']; ix['turn'] += i['turn']
    ix['views'] = sorted({v['name']: v for v in ix['views']}.values(), key=lambda v: (v['face'], v['s']))
    # the far lane goes by itself: 9 the road's own views from there, 11 to 18 the ways round a car standing there (their names end in 35: 3.5 m to the left; they have the near lane's s). The phone takes what there is of them
    far = [dict(v, face=v['face'] if v['face'] == 9 else v['face'] + 10) for v in ix['views'] if v['face'] == 9 or v['name'][-2:] not in ('00', '50')]          # (whatever does not stand on the near lane's oval goes there: the phone chooses among them by their distance alone, so single pictures can be added at any place, looking any way: RING 'X:left')
    far = [v for v in far if v['face'] != 9 or abs((v['s'] - 5436) % 6) < 0.1]; ix['views'] = [v for v in ix['views'] if v['face'] != 9 and v['name'][-2:] in ('00', '50')]          # (50: half a metre, places every 1.5 m)          # (9: every six metres; between them the ring's own suffice, and half a gigabyte is spared)
    # a place counts when all its faces are there; the road at the feet (the two that look steeply down) may come from the place next to it
    by = {(v['face'], v['s']): v for v in ix['views']}; low = {v['face'] for v in ix['views'] if v['forward'][2] < -0.6}; main = sorted({v['face'] for v in ix['views']} - low)
    whole = sorted({v['s'] for v in ix['views'] if all((k, v['s']) in by for k in main)}); keep = [by[k, s] for k in main for s in whole]
    for k in sorted(low):
        have = [v for v in ix['views'] if v['face'] == k]
        for s in whole: n = min(have, key=lambda v: abs(v['s'] - s)); keep += [dict(n, s=s)] if abs(n['s'] - s) < 13 else []
    print(len(whole), 'whole places,', len({v['s'] for v in ix['views']}) - len(whole), 'not whole yet; widest gap', max([b - a for a, b in zip(whole, whole[1:])], default=0)); ix['views'] = keep + sorted(far, key=lambda v: (v['face'], v['s'])); print(len(far), 'views from the far lane'); ix['turn'] = sorted({v['name']: v for v in ix['turn']}.values(), key=lambda v: v['deg'])
    # pictures of packs that are no longer asked for go (only files of the ring's own naming): they would be copied to the phone for nothing
    want = {v['name'] for v in ix['views']} | {v['name'] for v in ix['turn']}
    for f in glob.glob(out + '/*'):
        b = os.path.basename(f); m = re.match(r'(r[0-9]{7}|d[0-9]{4})(-b)?\.(astc|q)$', b)
        if (m and m.group(1) not in want) or (b.startswith('got-saltline-ringp-') and b[4:-5] not in there): os.remove(f)
    json.dump(ix, open(os.path.join(out, 'index.json'), 'w')); print(len(ix['views']), 'views', len(ix['turn']), 'pictures of the car', round(sum(os.path.getsize(f) for f in glob.glob(out + '/*')) / 1e6), 'MB')
if __name__ == '__main__' and sys.argv[1] == 'join': join(*sys.argv[2:5]); sys.exit(0)
import numpy as np, cv2
os.environ.setdefault('PB_SMALL', '8')
import layers as Y
from layers import QT, F, P
B_STEP, B_SIDE, B_TOL = float(os.environ.get('RING_STEP', '2.0')), float(os.environ.get('RING_SIDE', '1.2')), float(os.environ.get('RING_TOL', '1.6'))
class One(Y.Views):
    """one view as layers.py's Views"""
    def __init__(s, d, m): s.d, s.v, s.t, s.c = d, [m], [], {}; s.W, s.H = m['size']; s.f = s.W / 2 / m['tanH']; s.fronts = []
CACHE = {}
def seen(d, m):
    if m['name'] not in CACHE:
        o = One(d, m); nr = np.zeros((o.H, o.W), np.uint8); CACHE[m['name']] = (Y.quads(o.depth(0), None, o.f, small=8, near=nr), nr, m, o.pic(0))
        if len(CACHE) > 40: del CACHE[next(iter(CACHE))]
    return CACHE[m['name']]
def cut_view(d, m, out, all_=()):
    """all_: every picture that is here: the ones that stand and look nearest to this one's help to see behind things"""
    Y.STEP, Y.SIDE, Y.TOL = B_STEP, B_SIDE, B_TOL; Y.quads.__defaults__ = (64, 8, B_TOL, B_SIDE, None); V = One(d, m); far = []
    for o in all_:
        if o['name'] == m['name'] or o['size'] != m['size']: continue
        a = float(np.dot(o['forward'], m['forward'])); r = float(np.linalg.norm(np.array(o['pos']) - np.array(m['pos'])))
        if a > 0.2 and r < 14: far.append((r - 4 * a, o))
    V.others = [seen(d, o) for _, o in sorted(far, key=lambda q: q[0])[:int(os.environ.get('RING_HELP', '8'))]]; Y.pack(V, 0, out)
def astc(a, b, block, how='-cl', q='-medium'): subprocess.run([os.environ['ASTC_BIN'], how, a, b, block, q, '-silent'], check=True)
def cut_turn(d, m, out):
    """the car alone from one side: its picture (alpha: the cut-out), its pieces"""
    n = m['name']; w, h = m['part']; W, H = m['size']; f = W / 2 / m['tanH']; al = cv2.imread(os.path.join(d, n + '.png'), cv2.IMREAD_UNCHANGED); z = np.load(os.path.join(d, n + '.z.npz'))['z']; a = al[..., 3].copy()
    X0, Y0 = int(round(m['crop'][0] * W)), H - int(round(m['crop'][2] * H)) - h
    # what of its underside would be seen through the road: below the tyres' feet
    r, u, fw, e = [np.array(m[k]) for k in ('right', 'upv', 'forward', 'pos')]; yy, xx = np.mgrid[0:h, 0:w]; dx = ((xx + X0 + 0.5) - W / 2) / f; dy = -((yy + Y0 + 0.5) - H / 2) / f
    up = e[2] + z * (fw[2] + dx * r[2] + dy * u[2]) - m['car'][2]; a[(z > 0) & (up < 0.004)] = 0
    ok = (a > 250).astype(np.uint8); rgb = Y.pushpull(np.where(ok[..., None] > 0, al[..., :3], 0), ok); rgb = np.where(a[..., None] > 60, al[..., :3], rgb).clip(0, 255).astype(np.uint8)
    has = (z > 0) & (a > 128); iw = np.where(has, 1 / np.maximum(z, 0.1), 0).astype(np.float32); iw = Y.pushpull(iw, has); use = cv2.dilate((a > 3).astype(np.uint8), np.ones((3, 3), np.uint8))
    full = np.zeros((H, W), np.float32); fu = np.zeros((H, W), np.uint8); full[Y0:Y0 + h, X0:X0 + w] = iw; fu[Y0:Y0 + h, X0:X0 + w] = use
    Y.STEP = 0.6; q = Y.quads(full, fu, f, small=8, tol=1.5, side=0.5); q = q[q['flag'] != 2]
    # under them the same picture once more on a smooth skin a hand's breadth deeper: seen from a few degrees beside, a gap at an edge shows the car's own colour, not the road
    inside = cv2.erode((a > 200).astype(np.uint8), np.ones((5, 5), np.uint8)); far = np.where(a > 128, iw, 9.0).astype(np.float32); far = cv2.erode(far, np.ones((15, 15), np.uint8)); far = np.where(far > 8, iw, far)
    m2 = (a > 128).astype(np.float32); far = cv2.GaussianBlur(far * m2, (0, 0), 9) / np.maximum(cv2.GaussianBlur(m2, (0, 0), 9), 1e-3); full[Y0:Y0 + h, X0:X0 + w] = far; fu[:] = 0; fu[Y0:Y0 + h, X0:X0 + w] = inside
    under = Y.quads(full, fu, f, small=16, tol=0.8, side=0.5); under['flag'] = 0; n1 = len(q); q = np.concatenate([q, under])
    q.tofile(os.path.join(out, n + '.q')); cv2.imwrite(os.path.join(out, n + '.png'), np.dstack([rgb, a]))
    return dict(name=n, deg=m['deg'], s=m['s'], pos=m['pos'], right=m['right'], up=m['upv'], forward=m['forward'], front=n1, back=len(under), car=m['car'], yaw=m['yaw'], crop=[X0 / W, Y0 / H, w / W, h / H])
def pack(raw, out):
    os.makedirs(out, exist_ok=True); tmp = out.rstrip('/') + '-cut'; os.makedirs(tmp, exist_ok=True); vs = []; tn = []; ix = dict(version=1, unit="metres, z up (the level's own axes)", grow=0.75)
    M = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(raw, 'v*.json')))]; mine = set(os.environ.get('RING_ONLY', '').split())          # (RING_ONLY: the road's metres, or the pictures' names, this machine cuts; the others are only here to help)
    for m in M:
        n = m['name']; src = os.path.join(raw, n + '.jpg'); 
        if not os.path.exists(src) and not os.path.exists(src[:-4] + '.png'): continue
        if mine and '%g' % m['s'] not in mine and n not in mine: continue
        cut_view(raw, m, tmp, M); L = json.load(open(os.path.join(tmp, n + '.layers.json'))); o = 'r' + n[1:]
        (m['forward'][2] > -0.6) and ix.update(size=m['size'], tanH=m['tanH'], tanV=m['tanV'])
        if 'ASTC_BIN' in os.environ:
            rgba = os.path.join(tmp, n + '-rgba.png'); Y.SOFT or cv2.imwrite(rgba, np.dstack([One(raw, m).pic(0), cv2.imread(os.path.join(tmp, n + '-near.png'), 0)]))
            astc(rgba, os.path.join(out, o + '.astc'), os.environ.get('RING_BLOCK', '6x6')); astc(os.path.join(tmp, n + '-back.png'), os.path.join(out, o + '-b.astc'), '8x8')
        open(os.path.join(out, o + '.q'), 'wb').write(open(os.path.join(tmp, n + '.front'), 'rb').read() + open(os.path.join(tmp, n + '.back'), 'rb').read())
        vs.append(dict(name=o, face=int(n[1]), s=m['s'], pos=m['pos'], right=m['right'], up=m['upv'], forward=m['forward'], front=L['front'], edge=L['edge'], back=L['backn'], car=m['car'], yaw=m['yaw'], size=m['size'], tan=[m['tanH'], m['tanV']]))
    for f in sorted(glob.glob(os.path.join(raw, 'd*.json'))):
        m = json.load(open(f)); t = cut_turn(raw, m, tmp); tn.append(t); print(t['name'], 'pieces', t['front'], flush=True); shutil.copy(os.path.join(tmp, t['name'] + '.q'), out); ix['turnTan'] = [m['tanH'], m['tanV']]; ix['turnSize'] = m['size']
        if 'ASTC_BIN' in os.environ: astc(os.path.join(tmp, t['name'] + '.png'), os.path.join(out, t['name'] + '.astc'), '4x4')
    if Y.SOFT: ix['soft'] = 1
    json.dump(dict(ix, views=vs, turn=tn), open(os.path.join(out, 'index.json'), 'w')); print(len(vs), 'views', len(tn), 'pictures of the car', round(sum(os.path.getsize(f) for f in glob.glob(out + '/*')) / 1e6, 1), 'MB')
if __name__ == '__main__' and sys.argv[1] == 'pack': pack(sys.argv[2], sys.argv[3])
# ---------------------------------------------------------------- the phone's drawing (Playback.swift, encodeRing), on the CPU
smooth = Y.smooth
def rim(uv, W, H, wide=0.05):
    x, y = uv[..., 0] / W, uv[..., 1] / H; return smooth(0, wide, x) * smooth(0, wide, 1 - x) * smooth(0, wide, y) * smooth(0, wide, 1 - y)
TRUST = {1: 1.0, 2: 0.01, 3: 0.002}
class Line:
    """views along the road that look the same way: face 0 the kilometre's own, 1 to 4 the ring's"""
    def __init__(s, d, lay, face, metas): s.d, s.lay, s.face, s.v = d, lay, face, sorted(metas, key=lambda m: m['name']); s.c = {}
    def get(s, k):
        if k not in s.c:
            m = s.v[k]; n = os.path.join(s.lay, m['name']); one = One(s.d, m); soft = os.path.exists(n + '-rgba.png') and Y.SOFT
            if soft: rg = cv2.imread(n + '-rgba.png', cv2.IMREAD_UNCHANGED); s.c[k] = (np.fromfile(n + '.front', QT), np.fromfile(n + '.back', QT), rg[..., :3], cv2.imread(n + '-back.png'), (rg[..., 3] >= 5).astype(np.uint8) + 1, one, rg[..., 3].astype(np.float32) / 255)
            else: s.c[k] = (np.fromfile(n + '.front', QT), np.fromfile(n + '.back', QT), one.pic(0), cv2.imread(n + '-back.png'), (cv2.imread(n + '-near.png', 0) >= 128).astype(np.uint8) + 1, one, None)
        return s.c[k]
    def stand(s, eye, ahead, shift=0.0):
        """the two views the camera stands between along the road, and how far"""
        a = [float(np.dot(np.array(v['pos'][:2]) - eye[:2], ahead)) - shift for v in s.v]; k = max([i for i, x in enumerate(a) if x <= 0], default=None)
        if k is None: return 0, None, 0.0
        if k + 1 >= len(a): return k, None, 0.0
        return k, k + 1, -a[k] / max(a[k + 1] - a[k], 1e-6)
SUN = np.array([-0.37489, 0.55580, 0.74198])
def sheen(d):
    """the road's brightness (ln) seen along d: rg_sheen in Playback.swift"""
    g = 1 - np.clip(-d[..., 2], 0, 1); h = SUN - d; h = h / np.linalg.norm(h, axis=-1, keepdims=True); n = np.clip(h[..., 2], 0, 1); s = d @ SUN; x, y = d[..., 0], d[..., 1]
    return 0.1425 * g + 0.0265 * g ** 2 - 0.0111 * g ** 5 + 0.2953 * n ** 8 + 0.0431 * n ** 32 - 0.0248 * n ** 128 + 0.0277 * s + 0.2125 * s ** 2 + 0.3071 * s ** 3 + 0.1069 * s ** 4 + 0.0215 * s * g + 0.0594 * x - 0.1002 * y - 0.0033 * x * x + 0.0023 * x * y - 0.0936 * x * g + 0.1304 * y * g
ROUND = 1.0          # how much of rg_sheen (the camera swung well round the car), the rest pf_sheen (down the road): Playback.swift, ringSwing
def sheen_ahead(d):
    """pf_sheen in Playback.swift"""
    g = 1 - np.clip(-d[..., 2], 0, 1); h = SUN - d; h = h / np.linalg.norm(h, axis=-1, keepdims=True); n = np.clip(h[..., 2], 0, 1); s = d @ SUN
    return 0.4523 * g ** 2 - 0.2659 * g ** 5 + 0.1771 * n ** 8 + 0.3415 * n ** 32 - 0.0947 * n ** 128 - 0.1492 * s + 0.4567 * s * s + 0.9262 * s ** 3
def gain(z, cam, f, W, H, v):
    ground = v['car'][2] if 'car' in v else v['pos'][2] - 1.9; yy, xx = np.mgrid[0:H, 0:W]; d = np.array(cam['forward']) + ((xx + 0.5 - W / 2) / f)[..., None] * np.array(cam['right']) - ((yy + 0.5 - H / 2) / f)[..., None] * np.array(cam['upv'])
    P = np.array(cam['pos']) + d / np.maximum(z, 1e-3)[..., None]; w = (1 - smooth(0.35, 0.6, np.abs(P[..., 2] - ground))) * smooth(0.03, 0.06, z); o = P - np.array(v['pos']); o /= np.linalg.norm(o, axis=-1, keepdims=True); d /= np.linalg.norm(d, axis=-1, keepdims=True)
    return np.clip(np.exp(((sheen(d) - sheen(o)) * ROUND + (0 if ROUND >= 1 else (sheen_ahead(d) - sheen_ahead(o)) * (1 - ROUND))) * w), 0.7, 1.4).astype(np.float32)
def draw_view(line, k, cam, f, W, H, part):
    """one picture of a line from the camera; part: 'front' what it sees, 'back' what lies behind, of a soft pack 'edge' the soft edges, drawn last"""
    fr, bk, pic, bp, nr, V, al = line.get(k); back = part == 'back'
    if al is not None: fr = fr[(fr['flag'] & 7) == 1] if part == 'edge' else fr[(fr['flag'] & 7) != 1]
    elif part == 'edge': return None
    z, uv, what = Y.paint([(bk, 2)] if back else [(fr, 1, nr)], V.W, V.H, V.f, line.v[k], cam, f, W, H)
    c = (Y.sample(bp, uv, V.W, V.H) if back else Y.sample(pic, uv, V.W, V.H)).astype(np.float32); tr = np.select([what == 1, what == 2, what == 3], [1.0, TRUST[2], TRUST[3]], 0.0); r = rim(uv, V.W, V.H, 0.09)
    if part != 'back': k1 = smooth(0.5, 0.8, c[..., 1:2] / 255); c = c * (gain(z, cam, f, W, H, line.v[k])[..., None] * (1 - k1) + k1)          # (white paint keeps its light: rg_road)
    if part == 'edge': r = r * np.clip((Y.sample(al, uv, V.W, V.H) - 0.06) * 1.136, 0, 1)
    return c, z, what, tr, r
def ring_frame(lines, cam, f, W, H, ahead, look, half, debug=None, fade=(0.0, 0.6)):
    """lines: in drawing order (1, 2, 3, 4, then 0 on top). ahead: the road's direction; look: the camera's heading from it (deg); half: half the frame across (deg)"""
    lay = [[np.zeros((H, W, 3), np.float32), np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)] for _ in range(2)]; Z = np.zeros((H, W), np.float32); used = []; eye = np.array(cam['pos'])
    todo = []
    for L in lines:
        m = L.v[0]; w2 = math.degrees(math.atan(m['tanH'])); az = math.degrees(math.atan2(m['forward'][1], m['forward'][0]) - math.atan2(ahead[1], ahead[0])); d = (look - az + 180) % 360 - 180
        if abs(d) > w2 + half + 2: continue
        # (the views down the road three times: from the camera's own place, and under them from 3 and 7 m further back, which reach nearer to its feet)
        if L.face == 0 and abs((look + 180) % 360 - 180) > 6:
            for back in (-7.0, -3.0): a, b, t = L.stand(eye, ahead, back); w = float(smooth(*fade, t)) if b is not None else 0.0; todo.insert(sum(getattr(q[0], 'low', False) or q[0].face == 0 for q in todo), (L, a, b, w)); used.append((9, L.v[a]['name']))          # (those under the ring's own: seen from beside they are drawn out)
        a, b, t = L.stand(eye, ahead); w = float(smooth(*(fade if L.face == 0 else (0.3, 0.7)), t)) if b is not None else 0.0; todo.append((L, a, b, w)); used.append((L.face, L.v[a]['name'], None if b is None else L.v[b]['name'], round(w, 2)))
    order = [(w_, n, p) for w_ in (0, 1) for n in range(len(todo)) for p in (('front', 'back', 'edge') if Y.SOFT else ('front',))] + ([] if Y.SOFT else [(w_, n, 'back') for w_ in (1, 0) for n in range(len(todo))])
    for which, n, part in order:
        for (L, a, b, w) in (todo[n],):
            k = (a, b)[which]; back = part == 'back'
            if k is None: continue
            bias = (1.0, 1.15)[which] * (1.03 ** n); wt = (((1 - w), w)[which] + 0.03) * (0.05 if getattr(L, 'low', False) else 1); got = draw_view(L, k, cam, f, W, H, part)
            if got is None: continue
            c, z, what, tr, r = got; z = z * bias
            C, T, _ = lay[which]; vis = (what > 0) & (z >= Z); t = tr * wt; old = T > 0
            if back: vis &= ~(T > t * 2.5)          # (never over what a picture sees in front)
            q = r if not back else r * t / np.maximum(t + T, 1e-9); q = np.where(old, q, 1.0); tn = np.where(old, T + (t - T) * q, t * np.maximum(r, 0.02))
            q = np.where(vis, q, 0)[..., None]; C[:] = C + (c - C) * q; T[:] = np.where(vis, tn, T); Z = np.where(vis & (r > (0.02 if part != 'edge' else 0.5)) & (not (back and Y.SOFT)), z, Z)
    wa, wb = lay[0][1], lay[1][1]; tot = np.maximum(wa + wb, 1e-9)
    # (a surface the first layer shows clearly nearer hides the second: the second was left out there by depth; the other way round the second's nearer surface counts)
    out = (lay[0][0] * wa[..., None] + lay[1][0] * wb[..., None]) / tot[..., None]; hole = (wa + wb) <= 0
    return out.clip(0, 255).astype(np.uint8), dict(used=used, holes=float(hole.mean()), guess=float(((wa + wb) < 0.02).mean()))
def lines_of(raw, lay, fraw=None, flay=None):
    out = []
    faces = {}          # (those that look steeply down, at the road before the camera's feet, lie under all the others)
    for g in glob.glob(os.path.join(raw, 'v*.json')): faces.setdefault(int(os.path.basename(g)[1]), json.load(open(g))['forward'][2] < -0.6)
    for face in sorted(faces, key=lambda k: (not faces[k], k)):
        M = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(raw, 'v%d*.json' % face)))]; M = [m for m in M if os.path.exists(os.path.join(lay, m['name'] + '.front'))]
        if M: out.append(Line(raw, lay, face, M)); out[-1].low = faces[face]
    if fraw: out.append(Line(fraw, flay, 0, [json.load(open(f)) for f in sorted(glob.glob(os.path.join(fraw, 'v*.json')))]))
    return out
def test(raw, lay, fraw, flay, out, only=None):
    LS = lines_of(raw, lay, fraw, flay); os.makedirs(out, exist_ok=True)
    for f in sorted(glob.glob(os.path.join(raw, 't*.json'))):
        m = json.load(open(f))
        if only and not m['name'].endswith(only): continue
        W, H = m['size']; truth = cv2.imread(f[:-5] + '.jpg'); ahead = np.array([math.cos(m['yaw']), math.sin(m['yaw'])]); got, st = ring_frame(LS, m, W / 2 / m['tanH'], W, H, ahead, m['deg'], math.degrees(math.atan(m['tanH'])))
        e = np.abs(got.astype(np.float32) - truth).mean(-1); g = [cv2.Laplacian(cv2.cvtColor(i, cv2.COLOR_BGR2GRAY).astype(np.float32), cv2.CV_32F).var() for i in (got, truth)]
        print(m['name'], st['used'], 'holes %.4f guess %.4f' % (st['holes'], st['guess']), 'error %.2f median %.1f p95 %.1f detail %.2f' % (e.mean(), np.median(e), np.percentile(e, 95), g[0] / g[1]), flush=True)
        cv2.imwrite(os.path.join(out, m['name'] + '-both.jpg'), np.vstack([truth, got]), [1, 93])
if __name__ == '__main__' and sys.argv[1] == 'test': test(*sys.argv[2:])
def oval(deg, back=5.98, left=7.05, right=3.45):
    """Playback.oval: the camera's place in the car's axes, what it looks at (height), half its view across"""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); n = s * s; room = right if s > 0 else left; wide = max(3.0, min(4.6, room)); tight = min(1.2, (4.6 - wide) / 1.15); r = 1 / math.sqrt((c / back) ** 2 + (s / wide) ** 2)
    return -r * c, -r * s, 1.9 - (0.2 + 0.2 * tight) * n + max(0, 3.0 - room) * 0.7 * n, 0.75 - 0.08 * n, 0.75 + (0.07 + 0.18 * tight) * n
def camera(lines, X, deg, W, H, lat=0.0, pitch=0.0):
    """the phone's camera with the car on road metre X (lat metres left of its lane), swung by deg"""
    v = lines[0].v; s = [m['s'] for m in v]; k = max(0, min(len(v) - 2, int(np.searchsorted(s, X)) - 1)); t = (X - s[k]) / (s[k + 1] - s[k]); car = np.array(v[k]['car']) * (1 - t) + np.array(v[k + 1]['car']) * t; h = v[k]['yaw'] * (1 - t) + v[k + 1]['yaw'] * t
    car = car + lat * np.array([-math.sin(h), math.cos(h), 0]); x, y, z, l, th = oval(deg, left=7.05 - lat, right=3.45 + lat); e = car + [x * math.cos(h) - y * math.sin(h), x * math.sin(h) + y * math.cos(h), z + 5.98 * math.sin(pitch)]
    f = car + [0, 0, l] - e; f /= np.linalg.norm(f); r = np.array([f[1], -f[0], 0]); r /= np.linalg.norm(r); return dict(pos=e, right=r, upv=np.cross(r, f), forward=f, tanH=th, size=[W, H], yaw=h, car=car, deg=deg)
def draw_car(img, tdir, turns, cam, f, W, H, place, yaw):
    """the car alone over img: the two pictures on either side of the angle it is seen from, mixed"""
    to = np.array(place) - np.array(cam['pos']); d = (math.degrees(math.atan2(to[1], to[0]) - yaw)) % 360; a = max([i for i, t in enumerate(turns) if t['deg'] <= d], default=len(turns) - 1); b = (a + 1) % len(turns)
    t = ((d - turns[a]['deg']) % 360) / ((turns[b]['deg'] - turns[a]['deg']) % 360); t = t * t * (3 - 2 * t); out = []
    for q in (turns[a], turns[b]):
        g = yaw - q['yaw']; R = np.array([[math.cos(g), -math.sin(g), 0], [math.sin(g), math.cos(g), 0], [0, 0, 1]]); mv = lambda x: np.array(place) + R @ (np.array(x) - np.array(q['car']))
        src = dict(pos=mv(q['pos']), right=R @ np.array(q['right']), upv=R @ np.array(q['up']), forward=R @ np.array(q['forward'])); Q = np.fromfile(os.path.join(tdir, q['name'] + '.q'), QT); pic = cv2.imread(os.path.join(tdir, q['name'] + '.png'), cv2.IMREAD_UNCHANGED).astype(np.float32)
        z, uv, wh = Y.paint([(Q[:q['front']], 1)], 3000, 1500, 1500.0, src, cam, f, W, H); z1, uv1, wh1 = Y.paint([(Q[q['front']:], 1)], 3000, 1500, 1500.0, src, cam, f, W, H); no = wh == 0; uv[no] = uv1[no]; wh = np.where(no, wh1, wh); cx, cy, cw, ch = q['crop']; u = (uv[..., 0] / 3000 - cx) / cw * pic.shape[1] - 0.5; w = (uv[..., 1] / 1500 - cy) / ch * pic.shape[0] - 0.5
        c = cv2.remap(pic, u.astype(np.float32), w.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT); al = c[..., 3:] / 255 * (wh > 0)[..., None]; out.append(img * (1 - al) + c[..., :3] * al)
    return (out[0] * (1 - t) + out[1] * t).clip(0, 255).astype(np.uint8)
