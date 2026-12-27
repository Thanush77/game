"""SALTLINE: the pictures vote on each other's pieces (26 December 2026). A picture knows what it sees; what lies behind that, it borrows or guesses: dark squares hung beside the bus shelter, torn palm leaves, ladders along poles
(Andrew's picture of 25 December, 23:49). Every surface is seen by dozens of pictures from other places. A piece that hangs where others look through, or whose colour nobody else sees there, gets the mark 3 (gone: Playback.arrange);
a guess (kind 4) stays only where another picture confirms it. What is then missing is there from another picture, or from the panorama that lies under everything (sh_hole).
ASTC_BIN=... python3 clean.py part I N OUT URL CARBRANCH PACK [PACK ...]   (the I-th of N stretches of the kilometre)      python3 clean.py join OUT K DIR   -> OUT/tags-K.bin, .json (all marks of the pictures touched)
PACK kmp-<run and pack>: the driving pictures (saltline-kmp-*), which vote among themselves; their marks for wind and sea are made here too
NEW="PACK PACK": only these packs' pictures get new marks, all others only vote (27 December: 2412271 to 2412273 had come to the phone without ever going through the vote: torn strips beside everything)"""
import sys, os, json, glob, subprocess, ctypes, time, collections, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); f, i32 = ctypes.c_float, ctypes.c_int
QT = np.dtype([('x', '<u2'), ('y', '<u2'), ('s', '<u2'), ('flag', '<u2'), ('w0', '<f4'), ('wx', '<f4'), ('wy', '<f4')]); P = lambda a: a.ctypes.data_as(ctypes.c_void_p); MARGIN = 9.5; SETS = ['tags'] + ['tags-%d' % k for k in range(1, 9 if os.environ.get('SOLID') else 8)] + (['tags-10'] if os.environ.get('KM') else [])          # (tags-7: the bend signs taken out, signs.py; from 8 on: this vote's own)
class Pic(ctypes.Structure): _fields_ = [('pos', f * 3), ('F', f * 3), ('R', f * 3), ('U', f * 3), ('tx', f), ('ty', f), ('W', i32), ('H', i32), ('w', i32), ('h', i32), ('near', ctypes.c_void_p), ('far', ctypes.c_void_p), ('rgb', ctypes.c_void_p)]
def lib():
    so = '/tmp/clean-%d.so' % os.getpid(); subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', HERE + '/clean.c', '-o', so, '-lm'], check=True); return ctypes.CDLL(so)
def astc(path): o = '/tmp/clean-%d.png' % os.getpid(); subprocess.run([os.environ['ASTC_BIN'], '-dl', path, o, '-silent'], check=True); return cv2.imread(o, cv2.IMREAD_UNCHANGED)
class Set:
    def __init__(s, folder, views, marks, before=None): s.before = before; s.d, s.v, s.m, s.L, s.keep, s.raws = folder, views, marks, lib(), collections.OrderedDict(), collections.OrderedDict()
    def raw(s, n):
        if n not in s.raws:
            k = s.d + '/' + n; p = astc(k + '.astc'); b = astc(k + '-b.astc'); q = np.fromfile(k + '.q', QT); m = s.m(n, len(q))
            if m is not None: q['flag'] = (q['flag'] & 7) | (m.astype(np.uint16) << 3)
            s.raws[n] = (np.ascontiguousarray(q), np.ascontiguousarray(p[..., :3]), np.ascontiguousarray(p[..., 3]), np.ascontiguousarray(b[..., :3]))
            while len(s.raws) > (45 if os.environ.get('SOLID') else 12): s.raws.popitem(last=False)
        return s.raws[n]
    def pic(s, n):
        if n not in s.keep:
            v = s.v[n]; q, p, a, b = s.raw(n); W, H = v['size']; w, h = W // 2, H // 2; o = Pic(); o.pos[:] = v['pos']; o.F[:] = v['forward']; o.R[:] = v['right']; o.U[:] = v['up']; o.tx, o.ty = v['tan']; o.W, o.H, o.w, o.h = W, H, w, h
            N = np.zeros((h, w), np.float32); M = np.zeros((h, w), np.float32); rgb = np.ascontiguousarray(cv2.resize(p, (w, h), interpolation=cv2.INTER_AREA)); o.near, o.far, o.rgb = N.ctypes.data, M.ctypes.data, rgb.ctypes.data
            front = np.ascontiguousarray(q[:v['front']]); s.L.maps(P(front), len(front), P(a), ctypes.byref(o)); s.keep[n] = (o, N, M, rgb)
            while len(s.keep) > 150: s.keep.popitem(last=False)
        return s.keep[n]
    def votes(s, n, others, tol=.05):
        q, p, a, b = s.raw(n); A = s.pic(n)[0]; bs = [s.pic(u)[0] for u in others]; B = (Pic * len(bs))(*bs); o = np.zeros((len(q), 5), np.float32)
        s.L.vote(P(q), len(q), s.v[n]['front'], P(a), P(p), P(b), b.shape[1], b.shape[0], ctypes.byref(A), B, len(bs), P(o), f(tol)); return q, o
def bad(q, o, front):
    n = np.maximum(o[:, 0], 1); there, empty, same, other = [o[:, k] / n for k in (1, 2, 3, 4)]; k = q['flag'] & 7; back = np.arange(len(q)) >= front; sea = (q['flag'] >> 3) == 2
    m = (empty >= 2) & (empty > 1.5 * there); m |= (other >= 2.5) & (other > 4 * same) & ~sea                          # seen through by more than have it; there is something, but of another colour (the sea's own colour changes with the way one looks)
    m |= back & (empty >= .6) & (empty > there); m |= back & (other >= .6) & (other > 1.5 * same)                      # behind things: the first good objection is enough
    m &= ~(~back & (there >= 2) & (empty <= .5 * there))                          # (what is seen is not struck for its colour alone where nobody looks through it: a round pole is sunlit from one side and dark from the other)
    m[o[:, 0] == 0] = False; m |= back & (k == 4) & (same < .34); m |= back & (k == 3) & (same < .1) & (there + empty > .5); return m
def give_back(S, n, others):
    # With the bend signs (tags-7) went the poles and trunks right behind or beside them: a pole ended in mid-air over the sea and stood on as a stump at the rail (on the phone since 25 December, 17:45). What is not the sign's yellow and what
    # others see there too, in that colour, gets back the mark it had before.
    q, p, a, b = S.raw(n); v = S.v[n]; I = np.nonzero(((q['flag'] >> 3) == 3) & (np.arange(len(q)) < v['front']))[0]; m0 = S.before(n, len(q)) if S.before else None
    if not len(I): return I, None
    hsv = cv2.cvtColor(p, cv2.COLOR_BGR2HSV); Y = cv2.dilate(((hsv[..., 0] > 14) & (hsv[..., 0] < 34) & (hsv[..., 1] > 130) & (hsv[..., 2] > 60)).astype(np.uint8), np.ones((9, 9), np.uint8)); r = np.ascontiguousarray(q[I]); r['flag'] &= 7
    A = S.pic(n)[0]; bs = [S.pic(u)[0] for u in others]; B = (Pic * len(bs))(*bs); o = np.zeros((len(I), 5), np.float32); S.L.vote(P(r), len(r), len(r), P(a), P(p), P(b), b.shape[1], b.shape[0], ctypes.byref(A), B, len(bs), P(o), f(.05))
    k = np.maximum(o[:, 0], 1); empty, same, other = [o[:, j] / k for j in (2, 3, 4)]; y = np.array([Y[int(t['y']):int(t['y']) + int(t['s']), int(t['x']):int(t['x']) + int(t['s'])].mean() for t in r]); ok = (y < .3) & (same >= 2) & (same > .7 * empty) & (same > .7 * other); I = I[ok]
    return I, (m0[I] if m0 is not None else np.zeros(len(I), np.uint8))
def solid(S, n, others):
    # Trunks and poles (26 December, 12:15, Andrew: "Can you see that tree?"): in one picture of 4,501 a trunk behind a leaf had got the leaf's distance, tore as soon as one looked past it from the side, and that picture led. So: what at least three others
    # have at the very same place (within a pixel, 3 %), in the same colour, and hardly any looks through, and is brown or grey as wood is, gets the mark 8 more: the phone puts it before whatever is farther off, whoever leads (sn_*, Playback.swift)
    q, p, a, b = S.raw(n); v = S.v[n]; S.L.strict(1, f(.05)); q, o = S.votes(n, others, .03); S.L.strict(2, f(-1)); k = np.maximum(o[:, 0], 1); there, empty, same, other = [o[:, j] / k for j in (1, 2, 3, 4)]
    S.alone = getattr(S, 'alone', {}); S.alone[n] = (np.arange(len(q)) < v['front']) & (q['w0'] > 1 / 50) & (q['w0'] < 1 / 4) & (q['s'] <= 64) & ((q['flag'] >> 3) < 2)
    m = (there >= 3) & (empty <= .34 * there) & (same >= 2) & (same >= other) & (np.arange(len(q)) < v['front']) & (q['w0'] > 1 / 50) & (q['w0'] < 1 / 4) & (q['s'] <= 64) & ((q['flag'] >> 3) < 2)
    for i in np.nonzero(m)[0]:
        t = q[i]; x, y, s = int(t['x']), int(t['y']), int(t['s']); c = p[y:y + s, x:x + s].reshape(-1, 3); al = a[y:y + s, x:x + s].ravel(); kind = int(t['flag']) & 7; c = c[al >= 128] if kind == 1 else (c[al <= 40] if kind == 2 else c)
        if len(c) < 6: m[i] = False; continue
        B, G, R = c.astype(np.float32).mean(0) / 255; m[i] = R > G * .99 and R > B * 1.04 and .1 * B + .6 * G + .3 * R < .66
    # (alone it is a scrap: a trunk's pieces have others above or below them as far off)
    I = np.nonzero(m)[0]
    if len(I):
        T = q[I]; X, Y, Z, W = T['x'] + T['s'] / 2., T['y'] + T['s'] / 2., T['s'].astype(float), T['w0']; near = (np.abs(X[:, None] - X[None]) < (Z[:, None] + Z[None]) * .75 + 6) & (np.abs(Y[:, None] - Y[None]) < (Z[:, None] + Z[None]) * .5 + 40) & (np.abs(W[:, None] / W[None] - 1) < .08)
        tall = np.array([(Y[j] + Z[j] / 2).max() - (Y[j] - Z[j] / 2).min() for j in near]); m[I[tall < 60]] = False
    return m
def misplaced(S, n, others, solids):
    # ... and the pieces that tore: as brown as wood, not confirmed, and in this very direction the others have a confirmed trunk 3 to 40 % farther off. They stood beside the trunk, now whole, as a torn lump (on the phone, 12:39): gone (mark 3)
    q, p, a, b = S.raw(n); v = S.v[n]; W, H = v['size']; tx, ty = v['tan']; O, F, R, U = [np.array(v[k]) for k in ('pos', 'forward', 'right', 'up')]; g = 4; D = np.zeros((H // g + 1, W // g + 1), np.float32)
    for u in others:
        if u not in solids: continue
        k = solids[u]; t = S.raw(u)[0][k]; w = S.v[u]
        if not len(t): continue
        o = np.linspace(.1, .9, 5); dx, dy = [e.ravel() for e in np.meshgrid(o, o)]; x = t['x'][:, None] + dx * t['s'][:, None]; y = t['y'][:, None] + dy * t['s'][:, None]; X = (x / w['size'][0] * 2 - 1) * w['tan'][0]; Y = (1 - y / w['size'][1] * 2) * w['tan'][1]
        P_ = np.array(w['pos']) + (np.array(w['forward']) + X[..., None] * np.array(w['right']) + Y[..., None] * np.array(w['up'])) / t['w0'][:, None, None]; d = (P_ - O).reshape(-1, 3); z = d @ F; d, z = d[z > .5], z[z > .5]; i = ((d @ R / z / tx + 1) * .5 * W / g).astype(int); j = ((1 - d @ U / z / ty) * .5 * H / g).astype(int); ok = (i >= 0) & (j >= 0) & (i < D.shape[1]) & (j < D.shape[0]); np.maximum.at(D, (j[ok], i[ok]), 1 / z[ok])
    D = cv2.morphologyEx(D, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)); m = np.zeros(len(q), bool)
    for i in np.nonzero(S.alone[n] & ~solids[n])[0]:
        t = q[i]; x, y, s = int(t['x']), int(t['y']), int(t['s']); d = D[y // g:(y + s) // g + 1, x // g:(x + s) // g + 1]
        if (d > 0).mean() < .5: continue
        r = t['w0'] / np.median(d[d > 0]); c = p[y:y + s, x:x + s].reshape(-1, 3); al = a[y:y + s, x:x + s].ravel(); kind = int(t['flag']) & 7; c = c[al >= 128] if kind == 1 else (c[al <= 40] if kind == 2 else c)
        if not 1.03 < r < 1.4 or len(c) < 6: continue
        B, G, R_ = c.astype(np.float32).mean(0) / 255; m[i] = R_ > G * .99 and R_ > B * 1.04 and .1 * B + .6 * G + .3 * R_ < .66
    return m
def of(folder, views, marks, names, out, i, before=None):
    S = Set(folder, views, marks, before); given = veils = 0; at, where = 0, {}; t = time.time(); os.makedirs(out, exist_ok=True)
    with open('%s/part-%d.bin' % (out, i), 'wb') as g:
        for c, n in enumerate(names):
            v = views[n]; near = [u for u, w in views.items() if u != n and w['forward'][2] > -.6 and abs(w['s'] - v['s']) <= MARGIN and u[1] != '9' and os.path.exists(folder + '/' + u + '.q')]; q, o = S.votes(n, near); m = bad(q, o, v['front'])
            I, was = give_back(S, n, near); made = (q['flag'] >> 3).astype(np.uint8); made[m] = 3
            if len(I): made[I] = was; given += len(I)
            # (and a sign that is out leaves a veil, mark 4: the phone draws nothing there and lets nothing of this picture behind it through. The sign hid a pole, the sea beside it slid into the gap as the camera moved, and the picture was sure of it:
            # the pole ended in mid-air although three neighbours showed it whole. Behind a veil the picture has no say, and they have)
            Z = (made == 3) & ((q['flag'] >> 3) == 3); Z[v['front']:] = False; made[Z] = 4
            if Z.any():          # (and ten pixels round it what stands as far off as the sign: strips of the pole's edge, left over, stood before the gap)
                D_ = np.zeros((v['size'][1], v['size'][0]), np.float32); cx = np.minimum(q['x'].astype(int) + q['s'] // 2, D_.shape[1] - 1); cy = np.minimum(q['y'].astype(int) + q['s'] // 2, D_.shape[0] - 1)
                for z in q[Z]: D_[int(z['y']):int(z['y']) + int(z['s']), int(z['x']):int(z['x']) + int(z['s'])] = z['w0']
                D_ = cv2.dilate(D_, np.ones((21, 21), np.uint8))[cy, cx]; made[(D_ > 0) & (np.abs(q['w0'] / np.maximum(D_, 1e-6) - 1) < .15) & (np.arange(len(q)) < v['front']) & (q['s'] <= 32)] = 4
            veils += int((made == 4).sum())
            if os.environ.get('SOLID'):          # (SOLID=1: the marks as they were, and the trunks and poles)
                rest = lambda u: [x for x, w in views.items() if x != u and w['forward'][2] > -.6 and abs(w['s'] - views[u]['s']) <= MARGIN and x[1] != '9' and os.path.exists(folder + '/' + x + '.q')]; made = made if os.environ.get('KM') else (q['flag'] >> 3).astype(np.uint8); S.solids = getattr(S, 'solids', {})          # (KM=1: the driving pictures, which nothing has cleaned yet: the vote and the trunks in one)
                for u in [n] + [u for u in near if abs(views[u]['s'] - v['s']) <= 6.1]:
                    if u not in S.solids: S.solids[u] = solid(S, u, near if u == n else rest(u))
                made[S.solids[n] & (made < 2)] |= 8; made[misplaced(S, n, near, S.solids)] = 3
            g.write(made.tobytes()); where[n] = [at, len(made)]; at += len(made)
            if c % 20 == 0: print(n, len(near), len(q), 'gone', int(m.sum()), 'front', int(m[:v['front']].sum()), 'given back', given, 'veils', veils, '%.0f s' % (time.time() - t), flush=True)
    json.dump(where, open('%s/part-%d.json' % (out, i), 'w'))
home = lambda b: 'playback' if '-kmp-' in b else 'ring'
def part(i, N, out, url, car, packs):
    R = '/tmp/clean-git'; D = '/tmp/clean-in'; os.makedirs(D, exist_ok=True); subprocess.run(['git', 'init', '-q', R])
    def g(*a):          # (the line breaks off now and then: three more tries, longer and longer apart; "show" of what is not there stays empty)
        for w in (0, 10, 40, 90):
            time.sleep(w); r = subprocess.run(['git', '-C', R, *a], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if r.returncode == 0 or b'does not exist' in r.stderr or a[0] in ('remote', 'config'): return r.stdout
            print('git', a[0], r.stderr[-200:], flush=True)
        return r.stdout
    g('remote', 'add', 'origin', url); g('config', 'remote.origin.promisor', 'true'); g('config', 'remote.origin.partialclonefilter', 'blob:none'); ls = [l.split('\t')[1].split('heads/')[1] for l in g('ls-remote', 'origin', *['refs/heads/saltline-%s-*' % (p if p.startswith('kmp-') else 'ringp-' + p) for p in packs]).decode().split('\n') if l]; packs = [p.split('-')[-1] for p in packs]
    for k in range(0, len(ls), 20): g('fetch', '-q', '--depth=1', '--filter=blob:none', 'origin', *['+refs/heads/%s:refs/r/%s' % (b, b) for b in ls[k:k + 20]])
    V = {}
    for b in sorted(ls, key=lambda b: packs.index(b.split('-')[2])):
        J = json.loads(g('show', 'refs/r/%s:%s/index.json' % (b, home(b))))          # (kmp-...: the driving pictures, all of one size)
        for v in J['views']: V[v['name']] = dict({'size': J.get('size'), 'tan': [J.get('tanH'), J.get('tanV')]}, **v, branch=b)
    lo, hi = min(v['s'] for v in V.values()), max(v['s'] for v in V.values()) + 1; a, b = lo + (hi - lo) * i / N, lo + (hi - lo) * (i + 1) / N; W = {}
    for n, v in V.items():
        if a - MARGIN <= v['s'] < b + MARGIN: W.setdefault(v['branch'], []).extend(home(v['branch']) + '/' + n + e for e in ('.q', '.astc', '-b.astc'))
    for br, F in W.items(): subprocess.run(['tar', 'x', '--strip-components=1', '-C', D], input=g('archive', '--format=tar', 'refs/r/' + br, *F))
    g('fetch', '-q', '--depth=1', '--filter=blob:none', 'origin', '+refs/heads/%s:refs/r/car' % car); T = {}
    for s in SETS:
        j = g('show', 'refs/r/car:playback-car/%s.json' % s)
        if j: T[s] = (np.frombuffer(g('show', 'refs/r/car:playback-car/%s.bin' % s), np.uint8), json.loads(j))
    print('marks', {s: len(T[s][1]) for s in T}, 'pictures', len(V), 'here', sum(map(len, W.values())) // 3, flush=True)
    def marks(n, c, last=len(SETS)):
        m = None
        for s in SETS[:last]:
            e = T.get(s, (0, {}))[1].get(n)
            if e and e[1] == c: m = T[s][0][e[0]:e[0] + c]
        if m is None and '-kmp-' in V[n]['branch']: import tags; m = tags.one((D + '/' + n + '.q', V[n], *V[n]['size'], *V[n]['tan']))[1]          # (new pictures: what the wind moves, what is sea)
        return m
    of(D, {n: v for n, v in V.items() if os.path.exists(D + '/' + n + '.q')}, marks, sorted((n for n, v in V.items() if a <= v['s'] < b and v['forward'][2] > -.6 and (not os.environ.get('NEW') or v['branch'].split('-')[2] in os.environ['NEW'].split())), key=lambda n: V[n]['s']), out, i, lambda n, c: marks(n, c, 7))          # (before: without the signs' marks)
def join(out, k, d):
    os.makedirs(out, exist_ok=True); at, where = 0, {}
    with open('%s/tags-%s.bin' % (out, k), 'wb') as g:
        for j in sorted(glob.glob(d + '/**/part-*.json', recursive=True)): b = open(j[:-5] + '.bin', 'rb').read(); g.write(b); where.update({n: [a + at, c] for n, (a, c) in json.load(open(j)).items()}); at += len(b)
    json.dump(where, open('%s/tags-%s.json' % (out, k), 'w')); print(len(where), 'pictures', at, 'bytes')
if __name__ == '__main__':
    if sys.argv[1] == 'part': part(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6], sys.argv[7:])
    else: join(*sys.argv[2:5])
