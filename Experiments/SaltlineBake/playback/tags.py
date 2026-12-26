"""SALTLINE: what the wind moves (1) and what is sea (2), for every piece of every picture on the phone, as one small file (tags.bin, tags.json: name -> [begin, pieces]).
The packs' own marks (layers.py) go by how much of a square a plant covers: along leaves and trunks one piece in five stayed behind when the wind came (24 December: broken trunks, still
squares in the crowns), and large squares of open sea bore no mark at all. Here the wind spreads to what touches mostly moving pieces at the same distance; the sea is what lies at its height under the horizon.
python3 tags.py STREAM OUT   (STREAM: the folder with playback/ and playback-ring/)
python3 tags.py pack NUMBER OUT K   (one pack alone, from its branches: OUT/tags-K.bin and .json)"""
import sys, os, json, time, numpy as np
from concurrent.futures import ProcessPoolExecutor
QT = np.dtype([('x', '<u2'), ('y', '<u2'), ('s', '<u2'), ('flag', '<u2'), ('w0', '<f4'), ('wx', '<f4'), ('wy', '<f4')]); SEA = 1.6
def wind(q, W, H, rounds=4):
    G = 4; gw, gh = (W + G - 1) // G + 2, (H + G - 1) // G + 2; made = (q['flag'] >> 3).astype(np.uint8); lay = ((q['flag'] & 7) == 1).astype(int); x0 = q['x'].astype(int) // G + 1; y0 = q['y'].astype(int) // G + 1; s = np.maximum(1, q['s'].astype(int) // G)
    n = len(q); idx = np.full(2 * gh * gw, -1, np.int32)
    for k in np.unique(s):          # (all pieces of one size at once)
        i = np.nonzero(s == k)[0]; o = (np.arange(k)[:, None] * gw + np.arange(k)[None]).ravel(); at = (lay[i] * gh + y0[i]) * gw + x0[i]; ok = (y0[i] + k <= gh) & (x0[i] + k <= gw); idx[(at[ok, None] + o[None]).ravel()] = np.repeat(i[ok], len(o))
    idx = idx.reshape(2, gh, gw); w = q['w0']; A, B = [], []
    for a in (0, 1):
        for b in (0, 1):
            for dy, dx in ((0, 1), (1, 0)):
                p, r = idx[a, :gh - dy, :gw - dx].ravel(), idx[b, dy:, dx:].ravel(); m = (p >= 0) & (r >= 0) & (p != r); p, r = p[m], r[m]; t = w[p] / np.maximum(w[r], 1e-9); m = (t < 1.07) & (t > 0.93) & (w[p] > 1 / 150); A += [p[m], r[m]]; B += [r[m], p[m]]
    A, B = np.concatenate(A), np.concatenate(B); near = np.bincount(A, minlength=n); share = lambda: np.bincount(A, weights=(made[B] == 1).astype(float), minlength=n)
    for _ in range(rounds): made[(made != 1) & (near > 0) & (share() > 0.5 * near)] = 1
    made[(made == 1) & (near > 0) & (share() < 0.15 * near)] = 0; return made
def one(a):
    f, v, W, H, tx, ty = a; q = np.fromfile(f, QT); n = v['front']; made = np.zeros(len(q), np.uint8); made[:n] = wind(q[:n], W, H); s = q['s'].astype(float)
    F, R, U = [np.array(v[k]) for k in ('forward', 'right', 'up')]; X = ((q['x'] + s / 2) / W * 2 - 1) * tx; Y = ((q['y'] + s / 2) / H * 2 - 1) * ty; dz = F[2] + X * R[2] - Y * U[2]; z = v['pos'][2] + dz / np.maximum(q['w0'], 1e-6)
    level = np.maximum(-dz, 0) / max(v['pos'][2] - 0.1, 0.5); off = np.abs(q['w0'] / np.maximum(level, 1e-6) - 1)          # (how far from the sea's own depth in that direction; the pieces' depth is rougher the further they are)
    sea = (dz < -0.002) & ((off < np.where(level > 1 / 60, 0.07, np.where(level > 1 / 150, 0.14, 0.45))) | ((q['w0'] < 1 / 700) & (level < 1 / 250)) | ((made == 2) & (off < 0.25))); made[made == 2] = 0; made[sea & (made != 1)] = 2; return v['name'], made
def of_pack(pack, out, number):
    """the marks of one pack, straight from its branches (saltline-ringp-<pack>-*; only the pieces' files are fetched): OUT/tags-<number>.bin, .json"""
    import subprocess, tempfile; url = 'https://github.com/Thanush77/game.git'; at, where = 0, {}; os.makedirs(out, exist_ok=True); g = lambda *a, **k: subprocess.run(['git', *a], check=True, stdout=subprocess.PIPE, **k).stdout
    names = sorted(l.split('refs/heads/')[1] for l in g('ls-remote', url, 'refs/heads/saltline-%s-*' % (pack if pack.startswith('kmp-') else 'ringp-' + pack)).decode().split('\n') if 'refs/heads/' in l)
    with tempfile.TemporaryDirectory() as d, open('%s/tags-%s.bin~' % (out, number), 'wb') as f:
        g('init', '-q', d); q = d + '/a.q'
        for b in names:
            g('-C', d, 'fetch', '-q', '--depth', '1', '--filter=blob:none', url, b)
            at_ = 'playback' if pack.startswith('kmp-') else 'ring'; J = json.loads(g('-C', d, 'show', 'FETCH_HEAD:%s/index.json' % at_))          # (kmp-NUMBER: the driving pictures, all of one size)
            for v in J['views']:
                open(q, 'wb').write(g('-C', d, 'show', 'FETCH_HEAD:%s/%s.q' % (at_, v['name']))); n, m = one((q, v, *v.get('size', J.get('size')), *(v.get('tan') or (J['tanH'], J['tanV'])))); f.write(m.tobytes()); where[n] = [at, len(m)]; at += len(m)
            print(b, len(where), flush=True)
    os.replace('%s/tags-%s.bin~' % (out, number), '%s/tags-%s.bin' % (out, number)); json.dump(where, open('%s/tags-%s.json' % (out, number), 'w')); print(len(where), 'pictures', at, 'pieces')
if __name__ == '__main__' and sys.argv[1] == 'pack': of_pack(*sys.argv[2:5])
elif __name__ == '__main__':
    S, out = sys.argv[1:3]; todo = []; t0 = time.time(); os.makedirs(out, exist_ok=True)
    J = json.load(open(S + '/playback/index.json')); todo += [(S + '/playback/%s.q' % v['name'], v, *J['size'], J['tanH'], J['tanV']) for v in J['views']]
    I = json.load(open(S + '/playback-ring/index.json')); todo += [(S + '/playback-ring/%s.q' % v['name'], v, *v['size'], *v['tan']) for v in I['views']]
    todo = [a for a in todo if os.path.exists(a[0])]; at, where = 0, {}
    with open(out + '/tags.bin~', 'wb') as f, ProcessPoolExecutor(2) as pool:
        for n, m in pool.map(one, todo, chunksize=8): f.write(m.tobytes()); where[n] = [at, len(m)]; at += len(m)
    os.replace(out + '/tags.bin~', out + '/tags.bin'); json.dump(where, open(out + '/tags.json', 'w')); print(len(where), 'pictures', at, 'pieces', round(time.time() - t0, 1), 's')
