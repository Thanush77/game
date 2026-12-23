"""SALTLINE playback: what the phone will draw, worked out here from the same packed views with the same arithmetic as
Playback.swift (the sheet of each view set out by its depth, view A behind the camera as the base, view B ahead mixed over it).
  python3 mirror.py FOLDER test                 every held-out frame (t*.jpg) against the phone's picture: error, holes
  python3 mirror.py FOLDER frame S SIDE UP OUT  one frame from the game's camera S metres along (absolute), SIDE m left, UP m up
Colour is read from v*.jpg / v*.png beside the views when present, else the .astc is decoded with ASTC_BIN."""
import numpy as np, json, ctypes, cv2, sys, os, subprocess, math, glob, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); so = '/tmp/phoneview-raster.so'
if not os.path.exists(so): subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', os.path.join(HERE, '..', 'phoneview', 'raster.c'), '-o', so], check=True)
lib = ctypes.CDLL(so)
LN = math.log(40000.0)
def depth_of(q): return np.where(q == 0, 20000.0, 0.5 * np.exp((q.astype(np.float32) - 1.0) / 65534.0 * LN)).astype(np.float32)
class Pack:
    def __init__(s, folder):
        s.d = folder; s.ix = json.load(open(os.path.join(folder, 'index.json'))); s.views = s.ix['views']; s.W, s.H = s.ix['size']; s.gw, s.gh = s.ix['grid']
        s.tanH, s.tanV = s.ix['tanH'], s.ix['tanV']; s.cache = {}
    def colour(s, k):
        n = s.views[k]['name']
        for e in ('.png', '.jpg'):
            p = os.path.join(s.d, n + e)
            if os.path.exists(p):
                im = cv2.imread(p)
                if im.shape[1] == s.W: return im
        exe = os.environ.get('ASTC_BIN'); assert exe, 'no full-size picture for ' + n + ' and no ASTC_BIN'
        with tempfile.TemporaryDirectory() as td:
            subprocess.run([exe, '-dl', os.path.join(s.d, n + '.astc'), os.path.join(td, 'o.png'), '-silent'], check=True); return cv2.imread(os.path.join(td, 'o.png'))
    def view(s, k):
        if k not in s.cache:
            v = s.views[k]; q = np.fromfile(os.path.join(s.d, v['name'] + '.d16'), np.uint16).reshape(s.gh, s.gw); z = depth_of(q)
            i, j = np.meshgrid(np.arange(s.gw), np.arange(s.gh))
            u = (i * (s.W - 1) / (s.gw - 1) + 0.5) / s.W; w = (j * (s.H - 1) / (s.gh - 1) + 0.5) / s.H
            f, r, up, p = (np.array(v[n], np.float32) for n in ('forward', 'right', 'up', 'pos'))
            dirs = f + r * ((u * 2 - 1) * s.tanH)[..., None] - up * ((w * 2 - 1) * s.tanV)[..., None]
            idx = np.arange(s.gw * s.gh).reshape(s.gh, s.gw); a = idx[:-1, :-1]; b = idx[:-1, 1:]; c = idx[1:, :-1]; e = idx[1:, 1:]
            T = np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3), np.stack([b, c, e], -1).reshape(-1, 3)]).astype(np.uint32)
            zt = z.reshape(-1)[T]; edge = zt.max(1) > zt.min(1) * 1.12
            s.cache = {kk: vv for kk, vv in s.cache.items() if abs(kk - k) < 3}
            s.cache[k] = dict(p=p, dirs=dirs.reshape(-1, 3).astype(np.float32), z=z.reshape(-1), uv=np.stack([u, w], -1).reshape(-1, 2).astype(np.float32), T=T, edge=edge, im=s.colour(k))
        return s.cache[k]
def game_camera(pack, s_abs, side=0.0, up=0.0):
    """The camera Playback's views were taken with, between the views: position and axes interpolated along the line."""
    V = pack.views; ss = [v['s'] for v in V]; k = max(0, min(len(V) - 2, int(np.searchsorted(ss, s_abs)) - 1)); t = (s_abs - ss[k]) / (ss[k + 1] - ss[k])
    mix = lambda n: np.array(V[k][n], np.float64) * (1 - t) + np.array(V[k + 1][n], np.float64) * t
    f = mix('forward'); f /= np.linalg.norm(f); r = np.array([f[1], -f[0], 0.0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    return dict(pos=mix('pos') - r * side + np.array([0, 0, up]), right=r, up=u, forward=f)
def raster(cam, W, H, focal, P, UV, T):
    R = np.stack([cam['right'], cam['up'], cam['forward']]).astype(np.float32); Pv = np.ascontiguousarray((P - cam['pos'].astype(np.float32)) @ R.T, np.float32)
    A = np.zeros((len(P), 7), np.float32); A[:, :UV.shape[1]] = UV; T = np.ascontiguousarray(T); tm = np.zeros(len(T), np.int32)
    zb = np.full(W * H, 1e30, np.float32); om = np.full(W * H, -1, np.int32); ot = np.full(W * H, -1, np.int32); oa = np.zeros((W * H, 7), np.float32)
    al = (ctypes.c_void_p * 1)(); aw = np.zeros(1, np.int32); ah = np.zeros(1, np.int32)
    lib.raster(W, H, ctypes.c_float(focal), Pv.ctypes.data_as(ctypes.c_void_p), A.ctypes.data_as(ctypes.c_void_p), T.ctypes.data_as(ctypes.c_void_p), len(T), tm.ctypes.data_as(ctypes.c_void_p), al,
               aw.ctypes.data_as(ctypes.c_void_p), ah.ctypes.data_as(ctypes.c_void_p), 0, zb.ctypes.data_as(ctypes.c_void_p), om.ctypes.data_as(ctypes.c_void_p), ot.ctypes.data_as(ctypes.c_void_p), oa.ctypes.data_as(ctypes.c_void_p))
    return zb.reshape(H, W), (ot.reshape(H, W) >= 0), oa.reshape(H, W, 7)[..., :UV.shape[1]]
def footprint(uv, hit, size, z=None, cell=6.0):
    """How many picture pixels a screen pixel covers (the lesser way), and, with z (the view's own depth there), how fast that depth
    changes along the picture: the share it changes by over one square of the sheet. Forward differences, as dfdx and dfdy."""
    px = uv * np.array(size, np.float32); dx = np.zeros(px.shape[:2], np.float32); dy = np.zeros_like(dx)
    dx[:, :-1] = np.linalg.norm(px[:, 1:] - px[:, :-1], axis=-1); dy[:-1] = np.linalg.norm(px[1:] - px[:-1], axis=-1); dx[:, -1] = dx[:, -2]; dy[-1] = dy[-2]
    f = np.where(hit, np.minimum(dx, dy), 0)
    if z is None: return f
    zx = np.zeros_like(dx); zy = np.zeros_like(dx); zx[:, :-1] = np.abs(z[:, 1:] - z[:, :-1]); zy[:-1] = np.abs(z[1:] - z[:-1])
    return f, np.maximum(zx / np.maximum(dx / cell, 1e-3), zy / np.maximum(dy / cell, 1e-3)) / np.maximum(z, 1e-3)
def sample(im, uv):
    h, w = im.shape[:2]; mx = (uv[..., 0] * w - 0.5).astype(np.float32); my = (uv[..., 1] * h - 0.5).astype(np.float32)
    return cv2.remap(im, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
THIN, SLOPE = 0.6, 0.08        # stretched: a screen pixel covers under 0.6 of the picture pixels it would at the view's own place, and the depth changes by over 8% a square
def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def sheet(pack, cam, W, H, focal, v, bias=1.0):
    z = v['z'] * bias; zb, hit, at = raster(cam, W, H, focal, v['p'] + v['dirs'] * z[:, None], np.concatenate([v['uv'], v['z'][:, None]], -1), v['T'])
    f, sl = footprint(at[..., :2], hit, (pack.W, pack.H), at[..., 2], pack.W / (pack.gw - 1)); nominal = ((pack.W / 2) / pack.tanH) / focal
    return zb, hit, at[..., :2], hit & (((f < THIN * nominal) & (sl > SLOPE)) | (f < 0.12 * nominal))
def draw(pack, cam, W, H, tanV, bias=0.994, passes=2):
    """Returns the picture, the share of pixels no view covers, the share still drawn from stretched sheet, and which views."""
    focal = (H / 2) / tanV; k = 0
    for n, v in enumerate(pack.views):
        if np.dot(cam['pos'] - np.array(v['pos']), np.array(v['forward'])) >= 0: k = n
    k = min(k, len(pack.views) - 2); a = pack.view(k); b = pack.view(k + 1)
    seg = np.array(pack.views[k + 1]['pos']) - np.array(pack.views[k]['pos']); t = float(np.clip(np.dot(cam['pos'] - np.array(pack.views[k]['pos']), seg) / np.dot(seg, seg), 0, 1))
    w = float(smooth(0.15, 0.85, t))
    za, ha, uva, rub = sheet(pack, cam, W, H, focal, a); out = sample(a['im'], uva); out[~ha] = (255, 0, 255); da = np.where(rub | ~ha, 1e30, za)
    filled = np.zeros((H, W), bool)
    if passes > 1:
        zb, hb, uvb, rb = sheet(pack, cam, W, H, focal, b, bias); use = hb & ~rb & (zb <= da)      # (a stretched piece of B in front of its next layer: left out here, drawn by the phone's depth test)
        # B's own border fades (a line across the road else); where A is stretched B is shown whole: it sees what A cannot
        ed = smooth(0.0, 0.10, uvb[..., 0]) * smooth(0.0, 0.10, 1 - uvb[..., 0]) * smooth(0.0, 0.22, 1 - uvb[..., 1]) * smooth(0.0, 0.05, uvb[..., 1])
        ww = np.where(use, np.where(rub | ~ha, 1.0, w * ed), 0.0).astype(np.float32)[..., None]
        out = (out.astype(np.float32) * (1 - ww) + sample(b['im'], uvb).astype(np.float32) * ww).astype(np.uint8); filled = use
    return out, float((~ha & ~filled).mean()), float((rub & ~filled).mean()), (k, t, w)
if __name__ == '__main__':
    pack = Pack(sys.argv[1])
    if sys.argv[2] == 'test':
        rows = []
        for f in sorted(glob.glob(os.path.join(pack.d, 't*.json'))):
            m = json.load(open(f)); truth = cv2.imread(f[:-5] + '.jpg'); W, H = m['size']
            cam = dict(pos=np.array(m['pos']), right=np.array(m['right']), up=np.array(m['upv']), forward=np.array(m['forward']))
            for passes in (1, 2):
                out, holes, rubber, (k, t, w) = draw(pack, cam, W, H, m['tanV'], passes=passes)
                err = np.abs(out.astype(np.float32) - truth.astype(np.float32)).mean(-1); cov = ~np.all(out == (255, 0, 255), -1)
                g1 = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY).astype(np.float32); g2 = cv2.cvtColor(truth, cv2.COLOR_BGR2GRAY).astype(np.float32)
                sharp = float(cv2.Laplacian(g1, cv2.CV_32F).var() / max(cv2.Laplacian(g2, cv2.CV_32F).var(), 1e-6))
                print('%s s=%.1f side=%.1f up=%.1f views %d+%d t=%.2f w=%.2f passes=%d: mean error %.2f of 255 (median %.2f, 95th %.1f), holes %.2f%%, stretched %.2f%%, sharpness %.2f of the true frame'
                      % (m['name'], m['s'], m['side'], m['up'], k, k + 1, t, w, passes, err[cov].mean(), np.median(err[cov]), np.percentile(err[cov], 95), holes * 100, rubber * 100, sharp), flush=True)
            side = np.concatenate([truth, out], 0); cv2.imwrite(os.path.join(pack.d, m['name'] + '-truth-over-phone.jpg'), side, [cv2.IMWRITE_JPEG_QUALITY, 92])
            e3 = np.clip(err * 4, 0, 255).astype(np.uint8); cv2.imwrite(os.path.join(pack.d, m['name'] + '-error-x4.jpg'), e3)
    else:
        s_abs, side, up, outp = float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5]), sys.argv[6]
        W, H = 2868, 1320; cam = game_camera(pack, s_abs, side, up); tanV = math.tan(math.radians(52.75) / 2)
        out, holes, rubber, (k, t, w) = draw(pack, cam, W, H, tanV); cv2.imwrite(outp, out, [cv2.IMWRITE_JPEG_QUALITY, 93])
        print('frame at %.1f m (side %.1f, up %.1f): views %d+%d, t=%.2f; no view covers %.2f%%, stretched sheet %.2f%%' % (s_abs, side, up, k, k + 1, t, holes * 100, rubber * 100))
