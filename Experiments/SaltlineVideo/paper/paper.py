# The Short in the paper-documentary look (Andrew, 1 Jan 21:04: "this idea of video editing" on our topic). A page on a desk: photo prints, cut-out photos,
# torn sheets, a yellow marker, a red pen, red string and pins. Same lines and voice as the black-studio Short (shorts3/plan3.json). No music.
#   python3 paper.py sheet t1 t2 ... | render [a b] | sound | join
import sys, os, json, math, subprocess, functools, wave, glob, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
W, H, FPS = 1080, 1920, 60
HERE = '/home/claude/w/paper'; AS = HERE + '/assets/'; FN = HERE + '/fonts/'; OUT = HERE + '/out'; os.makedirs(OUT, exist_ok=True); os.makedirs(HERE + '/tmp', exist_ok=True)
# This film has its own timing (Andrew, 2 Jan: "too much pause in between"): the same readings of voice 4, moved closer together. SEG = the pieces of speech, GAP = the silence before each.
P0 = json.load(open('/home/claude/w/shorts3/plan3.json')); CUT3 = 1.73; OLD3B = 12.9
SEG = [('p1', 0, 10), ('p2', 0, 13), ('p3', 0, 7), ('p3', 7, 18), ('p4', 0, 8), ('p5', 0, 8), ('p6', 0, 11), ('p7', 0, 18), ('p8', 0, 7), ('p9', 0, 10), ('p10', 0, 11), ('end', 0, 12)]
GAP = [.35, .55, .55, .75, .85, 1.0, .60, .85, .55, .75, .85, .90]; TAIL = 2.2
P = {l: dict(words=[list(w) for w in P0[l]['words']]) for l, _, _ in SEG}; MOVE = []; _t = 0.0          # MOVE: (old start of the sound, old end, how far it moves)
for (l, i0, i1), g in zip(SEG, GAP):
    ws = P0[l]['words']; sh = _t + g - ws[i0][1]; c0 = P0[l]['t0'] if i0 == 0 else OLD3B; c1 = (P0[l]['t0'] + (CUT3 if l == 'p3' else P0[l]['sec'])) if i0 == 0 else OLD3B + P0[l]['sec'] - CUT3; MOVE.append((c0, c1, sh))
    for i in range(i0, i1): P[l]['words'][i][1] = ws[i][1] + sh; P[l]['words'][i][2] = ws[i][2] + sh
    _t = ws[i1 - 1][2] + sh
DUR = round(_t + TAIL, 2)
def st(l): return P[l]['words'][0][1]
CUTS = '/mnt/user-data/uploads/game/Reports/local/saltline-video/cuts/'; HANDCAM = '/mnt/user-data/uploads/a58463e5-20261231_161545.mp4'
PAPER = (196, 206, 210); INK = (38, 40, 43); RED = (27, 33, 179); DEEP = (40, 36, 160); YEL = (58, 210, 221); DARK = (74, 60, 50); CREAM = (214, 232, 238); GREY = (176, 182, 184); WHITE = (236, 243, 246)
def ease(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def c01(x): return min(1.0, max(0.0, x))
def wt(l, i): return P[l]['words'][i][1] - .05          # a word is on the page just before it is spoken
def we(l, i): return P[l]['words'][i][2]

# ---------------------------------------------------------------- paper, sprites
def grain(h, w, col, seed, k=1.0):
    r = np.random.default_rng(seed); g = r.normal(0, 3.2 * k, (h, w)).astype(np.float32); m = cv2.resize(r.normal(0, 1, (h // 48 + 2, w // 48 + 2)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) * 1.8 * k
    im = np.empty((h, w, 3), np.float32); im[:] = col; im += (g + m)[:, :, None]; fib = np.zeros((h, w), np.float32)
    for _ in range(int(h * w / 2600)):
        x, y = r.uniform(0, w), r.uniform(0, h); a = r.uniform(0, math.pi); l = r.uniform(8, 38); cv2.line(fib, (int(x), int(y)), (int(x + l * math.cos(a)), int(y + l * math.sin(a))), float(r.choice([-1, 1]) * r.uniform(5, 13) * k), 1, cv2.LINE_AA)
    im += cv2.GaussianBlur(fib, (0, 0), .6)[:, :, None]; return np.clip(im, 0, 255).astype(np.uint8)
class S:          # a flat piece: colour already multiplied by its own coverage, plus a soft copy of its outline for the shadow
    def __init__(s, bgr, a):
        a = a.astype(np.float32) / (255 if a.dtype == np.uint8 else 1); s.h, s.w = a.shape; s.im = np.dstack([bgr.astype(np.float32) * a[:, :, None], a * 255]).astype(np.uint8); s.a = a
        p = 60; sh = cv2.GaussianBlur(cv2.copyMakeBorder((a * 255).astype(np.uint8), p, p, p, p, cv2.BORDER_CONSTANT, value=0), (0, 0), 16); s.sh = np.dstack([np.zeros((s.h + 2 * p, s.w + 2 * p, 3), np.uint8), sh]); s.p = p
def cam_m(c, d=0.0):          # scene -> picture, for a piece at depth d (-1 far behind ... +1 in front): nearer pieces move more
    k = 1 + .35 * d; cx = c['x0'] + (c['x'] - c['x0']) * k; cy = c['y0'] + (c['y'] - c['y0']) * k; z = 1 + (c['z'] - 1) * (1 + .6 * d); r = math.radians(c['r']); co, si = math.cos(r) * z, math.sin(r) * z
    return np.array([[co, -si, W / 2 - co * cx + si * cy], [si, co, H / 2 - si * cx - co * cy]], np.float64)
def mul(A, B): return (np.vstack([A, [0, 0, 1]]) @ np.vstack([B, [0, 0, 1]]))[:2]
def trs(x, y, sc=1.0, rot=0.0, ox=0.0, oy=0.0): r = math.radians(rot); co, si = math.cos(r) * sc, math.sin(r) * sc; return np.array([[co, -si, x - co * ox + si * oy], [si, co, y - si * ox - co * oy]], np.float64)
def blit(f, im, M, op=1.0, blur=0.0):
    h, w = im.shape[:2]; pts = (M @ np.array([[0, w, w, 0], [0, 0, h, h], [1, 1, 1, 1]], np.float64)); m = int(3 * blur) + 2
    x0 = max(0, int(math.floor(pts[0].min())) - m); y0 = max(0, int(math.floor(pts[1].min())) - m); x1 = min(W, int(math.ceil(pts[0].max())) + m); y1 = min(H, int(math.ceil(pts[1].max())) + m)
    if x1 <= x0 or y1 <= y0 or op <= 0: return
    M2 = M.copy(); M2[0, 2] -= x0; M2[1, 2] -= y0; pt = cv2.warpAffine(im, M2, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if blur > .5: pt = cv2.GaussianBlur(pt, (0, 0), blur)
    a = pt[:, :, 3:4].astype(np.float32) * (op / 255.0); roi = f[y0:y1, x0:x1]; roi[:] = np.clip(roi * (1 - a) + pt[:, :, :3].astype(np.float32) * op, 0, 255).astype(np.uint8)
def put(f, c, s, x, y, sc=1.0, rot=0.0, d=0.0, op=1.0, land=None, lift=1.0, shadow=.34, blur=0.0):          # a piece on the page; land = seconds since it began to land
    if land is not None:
        if land < 0: return
        u = ease(land / .5); sc *= 1.2 - .2 * u; blur += 9 * (1 - u); lift *= 1 + 3.2 * (1 - u); op *= c01(land / .1)
    C = cam_m(c, d); blur += 2.2 * max(0.0, -d) + 1.2 * max(0.0, d - .6)
    if shadow: blit(f, s.sh, mul(np.array([[1, 0, 9 * lift], [0, 1, 13 * lift]], np.float64), mul(C, trs(x, y, sc, rot, s.w / 2 + s.p, s.h / 2 + s.p))), op * shadow / (.6 + .4 * lift), blur + 3 * (lift - 1))
    blit(f, s.im, mul(C, trs(x, y, sc, rot, s.w / 2, s.h / 2)), op, blur)

def torn(w, h, col, seed, edges='tblr', core=11, k=1.0):          # a torn sheet: uneven edges that show a thin white core
    r = np.random.default_rng(seed); m = 26
    def edge(n): e = np.cumsum(r.normal(0, 1.5, n)); e -= np.linspace(e[0], e[-1], n); e += cv2.GaussianBlur(r.normal(0, 5, (1, n)).astype(np.float32), (0, 0), 6)[0] * 2.2; return e - e.min()
    def mask(grow):
        a = np.zeros((h + 2 * m, w + 2 * m), np.uint8); t = edge(w) if 't' in edges else np.zeros(w); b = edge(w) if 'b' in edges else np.zeros(w); l = edge(h) if 'l' in edges else np.zeros(h); ri = edge(h) if 'r' in edges else np.zeros(h)
        pts = [(m + i, m + t[i] * .8 - grow * ('t' in edges)) for i in range(w)] + [(m + w - ri[j] * .8 + grow * ('r' in edges), m + j) for j in range(h)] + [(m + i, m + h - b[i] * .8 + grow * ('b' in edges)) for i in range(w - 1, -1, -1)] + [(m + l[j] * .8 - grow * ('l' in edges), m + j) for j in range(h - 1, -1, -1)]
        cv2.fillPoly(a, [np.array(pts, np.int32)], 255, cv2.LINE_AA); return a
    st = r.bit_generator.state; a1 = mask(0); r.bit_generator.state = st; a0 = mask(core); g = grain(h + 2 * m, w + 2 * m, col, seed, k); wh = grain(h + 2 * m, w + 2 * m, (244, 246, 247), seed + 1, .6); a1f = (a1 / 255.0)[:, :, None]
    return S((g * a1f + wh * (1 - a1f)).astype(np.uint8), a0)
def font(size, weight=None, mono=False):
    f = ImageFont.truetype(FN + ('SpecialElite-Regular.ttf' if mono else 'PlayfairDisplay.ttf'), int(size))
    if weight and not mono: f.set_variation_by_axes([weight])
    return f
@functools.lru_cache(maxsize=600)
def word(s, size, weight=600, col=INK, mono=False):
    f = font(size, weight, mono); l, t, r_, b = f.getbbox(s); asc, desc = f.getmetrics(); pad = int(size * .18) + 4; im = Image.new('L', (int(r_ - min(l, 0)) + 2 * pad, asc + desc + 2 * pad), 0); ImageDraw.Draw(im).text((pad - min(l, 0), pad), s, font=f, fill=255)
    a = np.asarray(im); sp = S(np.full((*a.shape, 3), col, np.uint8), a); sp.pad = pad; sp.adv = f.getlength(s); sp.asc = asc; sp.xs = [pad + f.getlength(s[:i + 1]) for i in range(len(s))]; return sp
def phrase(f, c, rows, x, y, t, size=62, d=.35, col=INK, gap=1.18, mark=True, bigcol=INK):          # rows of (text, time, big?). Letters come in one after another out of a sideways blur; the big word is twice the size and gets the marker
    lay = []; yy = 0
    for row in rows:
        ws = [(word(s, size * (2 if big else 1), 900 if big else 600, bigcol if big and mark else col), tw, big) for s, tw, big in row]; sp = size * .30; tw_ = sum(w_.adv for w_, _, _ in ws) + sp * (len(ws) - 1); hh = max(size * (2 if b_ else 1) for _, _, b_ in ws); xx = -tw_ / 2
        for w_, t0, big in ws: lay.append((w_, xx, yy + hh * .96 - w_.asc * 1.0, t0, big, hh)); xx += w_.adv + sp
        yy += hh * gap
    C = cam_m(c, d)
    for w_, xx, y_, t0, big, hh in lay:
        if big and mark:
            u = ease((t - t0 - .15) / .35)
            if u > 0: mk = marker(int(w_.adv + 36), int(hh * .74)); blit(f, mk.im[:, :max(2, int(mk.w * u))], mul(C, trs(x + xx - 18, y + y_ + w_.asc * .30, 1, -1.2)), .94)
    for w_, xx, y_, t0, big, hh in lay:
        tau = t - t0
        if tau < 0: continue
        n = len(w_.xs); k = tau / .02; M = mul(C, trs(x + xx - w_.pad, y + y_ - w_.pad))
        if k >= n + 3: blit(f, w_.im, M); continue
        cut = int(w_.xs[min(n - 1, int(k))]) + 2; im = w_.im[:, :cut].copy(); e = min(cut, 16); im[:, cut - e:] = (im[:, cut - e:] * np.linspace(1, .15, e)[None, :, None]).astype(np.uint8); b = int(7 * (1 - c01(k / (n + 3)))) * 2 + 1
        blit(f, cv2.blur(im, (b, 1)) if b > 1 else im, M)
@functools.lru_cache(maxsize=64)
def marker(w, h):
    r = np.random.default_rng(w * 7 + h); a = np.zeros((h + 16, w + 16), np.float32); top = 8 + cv2.GaussianBlur(r.normal(0, 2.2, (1, w)).astype(np.float32), (0, 0), 9)[0] * 2; bot = 8 + h + cv2.GaussianBlur(r.normal(0, 2.2, (1, w)).astype(np.float32), (0, 0), 9)[0] * 2
    yy = np.arange(h + 16)[:, None]; a[:, 8:8 + w] = ((yy > top[None, :]) & (yy < bot[None, :])).astype(np.float32); a = cv2.GaussianBlur(a, (0, 0), 1.2) * (.86 + .14 * cv2.GaussianBlur(r.uniform(0, 1, a.shape).astype(np.float32), (0, 0), 3)); return S(np.full((*a.shape, 3), YEL, np.uint8), a)
@functools.lru_cache(maxsize=64)
def label(s, size=30, fg=CREAM, bg=INK):          # a typed strip
    w_ = word(s, size, mono=True, col=fg); h = max(int(size * 1.75), w_.h + 2); wd = int(w_.adv) + 44; a = np.full((h, wd), 255, np.uint8); im = np.full((h, wd, 3), bg, np.float32); y0 = (h - w_.h) // 2; x0 = 22 - w_.pad; cw = min(w_.w, wd - x0); al = w_.a[:, :cw, None]
    blank = S(im.astype(np.uint8), a); im[y0:y0 + w_.h, x0:x0 + cw] = im[y0:y0 + w_.h, x0:x0 + cw] * (1 - al) + np.array(fg, np.float32) * al; sp = S(im.astype(np.uint8), a); sp.blank = blank; sp.chars = [x0 + x for x in w_.xs]; return sp
def typed(f, c, s, x, y, tau, size=30, rot=0.0, d=.45, fg=CREAM, bg=INK, cps=34):          # the strip is there at once; its letters are typed
    if tau < 0: return
    sp = label(s, size, fg, bg); n = int(tau * cps); C = cam_m(c, d); u = ease(tau / .18); M = mul(C, trs(x, y, 1, rot, sp.w / 2, sp.h / 2))
    blit(f, sp.sh, mul(np.array([[1, 0, 6], [0, 1, 9]], np.float64), mul(C, trs(x, y, 1, rot, sp.w / 2 + sp.p, sp.h / 2 + sp.p))), .3 * u)
    if n >= len(s): blit(f, sp.im, M, u); return
    blit(f, sp.blank.im, M, u)
    if n > 0: blit(f, sp.im[:, :int(sp.chars[n - 1]) + 1], M, u)
def hand(pts, seed, j=2.2):          # a line as a hand draws it: a little unsteady
    r = np.random.default_rng(seed); p = np.array(pts, np.float64); n = len(p); w = cv2.GaussianBlur(r.normal(0, 1, (n, 2)), (0, 0), 3) * j * 2.5; return p + w
def ring(cx, cy, rx, ry, seed, turns=1.12, rot=-8):
    a = np.linspace(math.radians(rot - 100), math.radians(rot - 100) + 2 * math.pi * turns, 90); g = 1 + .05 * np.linspace(-1, 1, 90); return hand(np.stack([cx + rx * g * np.cos(a), cy + ry * g * np.sin(a)], 1), seed, 1.6)
def stroke(a, b, seed, n=24): u = np.linspace(0, 1, n)[:, None]; return hand(np.array(a) * (1 - u) + np.array(b) * u, seed, 1.2)
def pen(f, c, pts, u, thick=9, col=RED, d=.3):          # drawn as far as u (0..1)
    if u <= 0: return
    C = cam_m(c, d); q = (C @ np.vstack([pts.T, np.ones(len(pts))])).T; n = max(2, int(round(len(q) * c01(u)))); z = math.hypot(C[0, 0], C[1, 0])
    cv2.polylines(f, [np.round(q[:n] * 8).astype(np.int32)], False, col, max(1, int(round(thick * z))), cv2.LINE_AA, 3)
def string(f, c, a, b, u=1.0, sag=40, d=.25, fall=0.0):          # a red string from a to b, hanging a little; fall > 0: cut at b, it drops
    if u <= 0: return
    t = np.linspace(0, 1, 40)[:, None]; b2 = np.array(b, np.float64) + (np.array([-60 * fall, 900 * fall * fall]) if fall else 0); p = np.array(a) * (1 - t) + b2 * t; p[:, 1] += sag * (1 + 2 * fall) * 4 * t[:, 0] * (1 - t[:, 0]); C = cam_m(c, d)
    q = (C @ np.vstack([p.T, np.ones(len(p))])).T; n = max(2, int(round(len(q) * c01(u)))); sh = q[:n] + np.array([5, 8]); ov = f.copy(); cv2.polylines(ov, [np.round(sh * 8).astype(np.int32)], False, (40, 40, 40), 5, cv2.LINE_AA, 3); cv2.addWeighted(ov, .22, f, .78, 0, f)
    cv2.polylines(f, [np.round(q[:n] * 8).astype(np.int32)], False, (22, 26, 150), 5, cv2.LINE_AA, 3); cv2.polylines(f, [np.round(q[:n] * 8).astype(np.int32)], False, (40, 48, 196), 2, cv2.LINE_AA, 3)
@functools.lru_cache(maxsize=2)
def pinspr():
    a = np.zeros((64, 64), np.uint8); cv2.circle(a, (32, 32), 19, 255, -1, cv2.LINE_AA); im = np.zeros((64, 64, 3), np.uint8); im[:] = (24, 28, 150); cv2.circle(im, (32, 32), 15, (34, 40, 190), -1, cv2.LINE_AA); cv2.circle(im, (26, 25), 6, (120, 130, 236), -1, cv2.LINE_AA); return S(cv2.GaussianBlur(im, (0, 0), 1.2), a)
def pin(f, c, x, y, tau, d=.3):
    if tau < 0: return
    u = c01(tau / .14); put(f, c, pinspr(), x, y, 1.9 - .9 * ease(u), 0, d, op=u, lift=.5 + 2 * (1 - u), shadow=.45)
@functools.lru_cache(maxsize=8)
def stampspr(s, size=84):
    w_ = word(s, size, 900, DEEP); tp = int(size * .22); h = w_.h - 2 * tp; w = int(w_.adv) + 70; a = np.zeros((h, w), np.float32); cv2.rectangle(a, (7, 7), (w - 8, h - 8), 1.0, 7, cv2.LINE_AA); x0 = 35 - w_.pad; cw = min(w_.w, w - x0); a[:, x0:x0 + cw] = np.maximum(a[:, x0:x0 + cw], w_.a[tp + 4:tp + 4 + h, :cw])
    r = np.random.default_rng(5); a *= np.clip(.55 + cv2.GaussianBlur(r.uniform(0, 1, a.shape).astype(np.float32), (0, 0), 2.2) * 1.1, 0, 1) * (cv2.GaussianBlur(r.uniform(0, 1, a.shape).astype(np.float32), (0, 0), .8) > .36); return S(np.full((h, w, 3), DEEP, np.uint8), cv2.GaussianBlur(a, (0, 0), .7))
def stamp(f, c, s, x, y, tau, rot=-8, d=.4, size=84):          # hits the page
    if tau < 0: return
    u = c01(tau / .09); sp = stampspr(s, size); sh = 6 * math.exp(-tau * 14) * math.sin(tau * 70); blit(f, sp.im, mul(cam_m(c, d), trs(x + sh, y, 1.5 - .5 * ease(u), rot, sp.w / 2, sp.h / 2)), u * .92)
@functools.lru_cache(maxsize=16)
def cutout(name, long_side, dark=0.0):          # a real photo, cut out by the model: black and white, strong contrast; stray bits of the old background are dropped
    im = cv2.imread(AS + name + '.png', cv2.IMREAD_UNCHANGED); a = im[:, :, 3]; n, lab, st, _ = cv2.connectedComponentsWithStats((a > 110).astype(np.uint8), 8); k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); keep = (lab == k).astype(np.uint8); keep = cv2.dilate(keep, np.ones((5, 5), np.uint8)); a = (a * keep).astype(np.uint8)
    x, y, w, h = cv2.boundingRect((a > 20).astype(np.uint8)); im = im[y:y + h, x:x + w]; a = a[y:y + h, x:x + w]; s = long_side / max(w, h); im = cv2.resize(im, (max(2, int(w * s)), max(2, int(h * s))), interpolation=cv2.INTER_AREA); a = cv2.resize(a, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(im[:, :, :3], cv2.COLOR_BGR2GRAY).astype(np.float32); lo, hi = np.percentile(g[a > 128], (3, 97)); g = np.clip((g - lo) / max(1, hi - lo), 0, 1); g = (g * g * (3 - 2 * g)) ** (1 + dark) * 236 + 10; g += np.random.default_rng(3).normal(0, 3, g.shape)
    a = cv2.erode(a, np.ones((3, 3), np.uint8)); return S(np.dstack([g * .97, g * .99, g]).clip(0, 255).astype(np.uint8), a)
class Vid:          # a real recording, shown as a print lying on the page: only made smaller and cropped, nothing else done to it
    def __init__(s, path, t0=0.0, crop=None): s.cap = cv2.VideoCapture(path); s.fps = s.cap.get(cv2.CAP_PROP_FPS); s.n = int(s.cap.get(cv2.CAP_PROP_FRAME_COUNT)); s.t0 = t0; s.i = -1; s.fr = None; s.crop = crop; s.cache = {}
    def get(s, t):
        i = int(min(s.n - 2, max(0, round((s.t0 + max(0, t)) * s.fps))))
        if i != s.i:
            if i != s.i + 1: s.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ok, fr = s.cap.read(); s.fr = fr if ok else s.fr; s.i = i
            if s.crop: x, y, w, h = s.crop; s.fr = s.fr[y:y + h, x:x + w]
        return s.fr
    def spr(s, t, w, border=14):
        fr = s.get(t); h = int(round(w * fr.shape[0] / fr.shape[1])); key = (w, h)
        if key not in s.cache: s.cache[key] = S(np.full((h + 2 * border, w + 2 * border, 3), WHITE, np.uint8), np.full((h + 2 * border, w + 2 * border), 255, np.uint8))
        sp = s.cache[key]; sp.im[border:border + h, border:border + w, :3] = cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA); return sp
@functools.lru_cache(maxsize=4)
def page(dark=False):
    w, h = 1700, 3000; im = grain(h, w, DARK if dark else PAPER, 21 if dark else 20, .8 if dark else 1.0).astype(np.float32); yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); u = (xx * .55 + yy * .83 - 900) / 700
    im *= (1 - (.16 if dark else .085) * (np.clip(u, 0, 1) ** 2 * (3 - 2 * np.clip(u, 0, 1))))[:, :, None]; return np.clip(im, 0, 255).astype(np.uint8)
VIG = None
def base(c, dark=False, foot=True):          # the page under the camera; at its foot two loose sheets lie far down
    pg = page(dark); C = mul(cam_m(c, -.15), trs(c['x0'] - 850, c['y0'] - 1500)); f = cv2.warpAffine(pg, C, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if foot: put(f, c, sheet(760, 460, GREY if not dark else (96, 84, 74), 66), c['x0'] + 330, c['y0'] + 850, 1, -7, -.7, shadow=.25); put(f, c, sheet(640, 420, CREAM if not dark else (120, 108, 98), 67), c['x0'] - 400, c['y0'] + 930, 1, 6, -.5, shadow=.25)
    return f
def finish(f):
    global VIG
    if VIG is None: yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); r = np.hypot((xx - W / 2) / (W * .78), (yy - H / 2) / (H * .72)); VIG = (1 - .30 * np.clip(r - .55, 0, 1) ** 1.6)[:, :, None]
    return np.clip(f.astype(np.float32) * VIG, 0, 255).astype(np.uint8)
def camera(t, a, b, x0=540.0, y0=960.0, z0=1.0, z1=1.10, r0=-1.0, r1=1.0, dx=20.0, dy=-26.0):          # never still: drifts closer, turns a little
    u = (t - a) / max(.01, b - a); return dict(x0=x0, y0=y0, x=x0 + dx * (u - .5), y=y0 + dy * (u - .5), z=z0 + (z1 - z0) * u, r=r0 + (r1 - r0) * u)

# ---------------------------------------------------------------- the pieces of this film
HC = Vid(HANDCAM, 14.0, (30, 20, 1220, 640)); G1 = Vid(CUTS + 't5.mp4'); G2 = Vid(CUTS + 't7.mp4')
def typeline(f, c, s, x, y, tau, size=30, col=INK, d=.1, cps=30, rot=0.0):          # typed straight onto the paper
    if tau < 0: return
    sp = word(s, size, mono=True, col=col); n = min(len(s), int(tau * cps) + 1); blit(f, sp.im[:, :int(sp.xs[n - 1]) + 1], mul(cam_m(c, d), trs(x - sp.pad, y - sp.pad, 1, rot)))
@functools.lru_cache(maxsize=8)
def disc(r, col=DEEP): a = np.zeros((2 * r + 8, 2 * r + 8), np.uint8); cv2.circle(a, (r + 4, r + 4), r, 255, -1, cv2.LINE_AA); return S(grain(2 * r + 8, 2 * r + 8, col, 31, 1.1), a)
@functools.lru_cache(maxsize=2)
def cloudspr():          # cut out of white paper
    w, h = 700, 400; a = np.zeros((h, w), np.uint8)
    for x, y, r in ((190, 250, 120), (320, 180, 150), (470, 210, 130), (560, 270, 95), (120, 290, 80)): cv2.circle(a, (x, y), r, 255, -1, cv2.LINE_AA)
    cv2.rectangle(a, (110, 270), (580, 360), 255, -1); n = cv2.GaussianBlur(np.random.default_rng(8).normal(0, 1, (h, w)).astype(np.float32), (0, 0), 7) * 60; a = ((cv2.GaussianBlur(a, (0, 0), 3).astype(np.float32) + n) > 128).astype(np.uint8) * 255; a = cv2.GaussianBlur(a, (0, 0), .8)
    return S(grain(h, w, (240, 244, 245), 41, .7), a)
@functools.lru_cache(maxsize=2)
def chipmap():          # a square of a hundred cells, printed on a cream sheet
    s = torn(560, 560, CREAM, 52, 'tb'); im = s.im.copy(); o = 26 + 40
    for i in range(11): cv2.line(im, (o + i * 48, o), (o + i * 48, o + 480), (*INK, 255), 2, cv2.LINE_AA); cv2.line(im, (o, o + i * 48), (o + 480, o + i * 48), (*INK, 255), 2, cv2.LINE_AA)
    s.im = im; return s
@functools.lru_cache(maxsize=4)
def thumb(p, w=800): im = cv2.imread(p); h = int(w * im.shape[0] / im.shape[1]); b = 14; c = np.full((h + 2 * b, w + 2 * b, 3), WHITE, np.uint8); c[b:b + h, b:b + w] = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); return S(c, np.full(c.shape[:2], 255, np.uint8))
@functools.lru_cache(maxsize=8)
def sheet(w, h, col, seed, edges='tblr'): return torn(w, h, col, seed, edges)
NOTE = ["Measured in one 20-minute test: 119.6 frames a second", "on average, using 21 to 23% of the graphics power.", "In that test the game was drawn at 60% of the screen's", "resolution and scaled up. Clips shown were recorded", "at full resolution, 85 to 120 frames a second."]
def W_(l, idx, big=()): return [(P[l]['words'][i][0], wt(l, i), i in big) for i in idx]
def sweep(f, t, tc, col, seed):          # a torn sheet crosses the picture and hides the cut
    u = (t - tc + .3) / .6
    if 0 < u < 1: sp = sheet(1500, 2500, col, seed); blit(f, sp.sh, trs(-860 + 2800 * u + 14, H / 2 + 20, 1, 7, sp.w / 2 + sp.p, sp.h / 2 + sp.p), .4); blit(f, sp.im, trs(-860 + 2800 * u, H / 2, 1, 7, sp.w / 2, sp.h / 2))
A = {1: 0.0, 2: st('p2') - .35, 3: st('p3') - .40, 4: st('p4') - .45, 5: st('p5') - .50, 6: st('p6') - .40, 7: st('p7') - .45, 8: st('p8') - .35, 9: st('p9') - .30, 10: st('p10') - .45, 11: st('end') - .25}; TT = we('p3', 6) + .05; TCOOL = wt('p6', 6) - .05          # where each scene starts; TT: the camera starts down the page
SW = [(A[4], CREAM, 61), (TCOOL, GREY, 62), (A[7], DEEP, 63), (A[10], CREAM, 64)]
def s1(t):          # the real phone in a hand, as a print on the page
    c = camera(t, 0, A[2], r0=-1.2, r1=.8); f = base(c); put(f, c, sheet(620, 380, DEEP, 71), 900, 250, 1, 14, -.6); put(f, c, sheet(560, 700, CREAM, 72), 190, 1010, 1, -8, -.35)
    put(f, c, HC.spr(t, 900), 540, 640, 1, -2.5, 0, land=t + .32); pin(f, c, 540, 398, t - .5); typed(f, c, 'HAND CAM. THE REAL PHONE.', 330, 912, t - .7, 28, -2.5)
    phrase(f, c, [W_('p1', range(0, 5)), W_('p1', range(5, 9)), [('iPhone', wt('p1', 9), True)]], 540, 1075, t, 60); return f
def s2(t):          # the game, and the machines such games are built for, tied to it with string
    a = A[2]; c = camera(t, a, A[3], r0=1.0, r1=-.8, dx=-24); f = base(c); put(f, c, disc(330), 640, 720, 1, 0, -.8); put(f, c, sheet(500, 300, GREY, 73), 120, 1120, 1, 9, -.5)
    tt, tr = wt('p2', 5) - .1, wt('p2', 7) - .05; put(f, c, cutout('rack_2', 760), 800, 760, 1, 2, -.1, land=t - tr); put(f, c, cutout('tower_1', 640), 470, 860, 1, -3, 0, land=t - tt)
    put(f, c, G1.spr(t - a, 440), 290, 400, 1, -5, .2, land=t - a + .3); string(f, c, (290, 262), (470, 560), ease((t - tt - .35) / .4)); string(f, c, (290, 262), (800, 400), ease((t - tr - .35) / .4)); pin(f, c, 290, 262, t - a - .25); pin(f, c, 470, 560, t - tt - .7); pin(f, c, 800, 400, t - tr - .7)
    typed(f, c, 'BUILT FOR MACHINES LIKE THESE', 700, 1118, t - wt('p2', 8), 26, 2)
    phrase(f, c, [W_('p2', range(0, 5)), W_('p2', range(5, 11)), [('powerful', wt('p2', 11), True)], [('machines.', wt('p2', 12), False)]], 540, 1180, t, 52); return f
OY = 1700.0
def s3(t):          # the picture is crossed out; the camera drops down the page to the chip, and the pen goes round it
    u = ease((t - TT) / .8); c = camera(t, A[3], A[4], r0=-.8, r1=1.0, z1=1.08); c['y0'] += OY * u; c['y'] += OY * u; f = base(c); n = wt('p3', 4)
    if u < 1:
        put(f, c, sheet(600, 420, DEEP, 74), 160, 300, 1, -12, -.6); put(f, c, G2.spr(t - A[3], 880), 540, 650, 1, 2, 0, land=t - A[3] + .3); pen(f, c, stroke((150, 390), (930, 905), 81), (t - n) / .16, 13); pen(f, c, stroke((930, 390), (150, 905), 82), (t - n - .2) / .16, 13)
        phrase(f, c, [W_('p3', range(0, 4)), [('not', n, True)], W_('p3', range(5, 7))], 540, 1060, t, 60)
    if u > 0:
        put(f, c, sheet(520, 640, CREAM, 75), 880, 360 + OY, 1, 10, -.5); put(f, c, cutout('chip_3', 600), 540, 640 + OY, 1, -8, 0, land=t - TT - .45); pen(f, c, ring(540, 640 + OY, 350, 270, 83), (t - wt('p3', 11)) / .4, 11)
        phrase(f, c, [W_('p3', range(7, 10)), [('how', wt('p3', 10), False), ('little', wt('p3', 11), True)], W_('p3', range(12, 15)), W_('p3', range(15, 18))], 540, 1030 + OY, t, 56)
    if 0 < u < 1: put(f, c, sheet(420, 300, GREY, 76), 170, 960 + OY * .5, 1.3, 20, 1.0, shadow=.25); put(f, c, sheet(380, 520, CREAM, 77), 930, 960 + OY * .62, 1.3, -14, 1.0, shadow=.25)
    return f
def s4(t):          # a sheet lands, its lines type themselves, the number, and a red stamp
    a = A[4]; c = camera(t, a, A[5], r0=-.8, r1=1.0); f = base(c); put(f, c, sheet(560, 360, DEEP, 78), 940, 1480, 1, -10, -.5); put(f, c, sheet(880, 1090, CREAM, 79), 540, 820, 1, -1.5, 0, land=t - a + .1)
    for i, s in enumerate(('TEST RECORD', 'LENGTH ........ 20 MINUTES', 'DEVICE ........ iPHONE')): typeline(f, c, s, 170, 360 + 58 * i, t - a - .12 - .26 * i, 32, rot=-1.5, cps=40)
    phrase(f, c, [[('Around', wt('p4', 0), False)], [('120', wt('p4', 1), True)], W_('p4', range(5, 8))], 540, 585, t, 74, d=.1)
    for i, s in enumerate(NOTE): typeline(f, c, s, 168, 1120 + 36 * i, t - wt('p4', 2) - .12 * i, 21, (70, 72, 76), cps=90, rot=-1.5)
    stamp(f, c, 'MEASURED', 700, 1010, t - wt('p4', 7) - .12, -9); return f
def s5(t):          # the chip, and a hundred cells on a sheet: the marker fills twenty-three
    a = A[5]; c = camera(t, a, A[6], r0=.8, r1=-1.0, dx=-20); f = base(c); put(f, c, disc(250), 300, 470, 1, 0, -.8); put(f, c, cutout('chip_3', 440), 320, 500, 1, -10, .1, land=t - a + .15)
    sx, sy, sr = 650, 850, 3.0; put(f, c, chipmap(), sx, sy, 1, sr, 0, land=t - a - .05); C = mul(cam_m(c, 0), trs(sx, sy, 1, sr, 0, 0)); k = int(round(23 * c01((t - wt('p5', 2)) / .9)))
    if t - a - .05 > .45:
        for i in range(k): m = marker(40, 38); gx, gy = i % 10, 9 - i // 10; blit(f, m.im, mul(C, trs(-240 + gx * 48 - 4, -240 + gy * 48 - 3)), .95)
    string(f, c, (330, 560), (430, 640), ease((t - a - .45) / .3)); pin(f, c, 430, 640, t - a - .72); pen(f, c, ring(650, 1035, 300, 100, 84), (t - we('p5', 3) - .35) / .4, 9); typed(f, c, '23 OF 100', 860, 1168, t - wt('p5', 4), 28, 3)
    phrase(f, c, [W_('p5', range(0, 2)), [('a quarter', wt('p5', 2), True)], W_('p5', range(4, 8))], 540, 1215, t, 56); return f
def s6(t):          # twenty minutes on the stopwatch; on "cooler" the page turns dark and cool
    a = A[6]; c = camera(t, a, A[7], r0=-1.0, r1=.8)
    if t < TCOOL:
        f = base(c); put(f, c, sheet(520, 700, CREAM, 85), 900, 420, 1, 9, -.5); put(f, c, cutout('stopwatch_0', 640), 540, 610, 1, -6, 0, land=t - a + .15); pen(f, c, ring(690, 742, 62, 52, 86), (t - wt('p6', 2) - .1) / .4, 9)
        phrase(f, c, [W_('p6', range(0, 2)), [('twenty', wt('p6', 2), True)], [('minutes,', wt('p6', 3), False)]], 540, 1060, t, 60)
    else:
        f = base(c, True); put(f, c, disc(300, (150, 120, 96)), 760, 430, 1, 0, -.8, shadow=0); put(f, c, HC.spr(t - TCOOL + 10, 800), 540, 640, 1, 2, 0, land=t - TCOOL + .05)
        phrase(f, c, [W_('p6', range(4, 6)), [('cooler', wt('p6', 6), True)], W_('p6', range(7, 11))], 540, 1020, t, 60, col=CREAM)
    return f
def s7(t):          # the files go up red strings into a paper cloud, stamped PRIVATE
    a = A[7]; c = camera(t, a, A[8], r0=.8, r1=-.9, z1=1.08); f = base(c); put(f, c, sheet(600, 380, DEEP, 87), 140, 250, 1, -14, -.6); put(f, c, HC.spr(t - a + 5, 540), 540, 940, 1, 2, 0, land=t - a + .1); ts = wt('p7', 2)
    for j, (x0, x1) in enumerate(((400, 430), (680, 650))): string(f, c, (x0, 800), (x1, 520), ease((t - ts - .1 * j) / .45), 18); pin(f, c, x0, 800, t - ts - .5)
    for i in range(6):
        v = (t - wt('p7', 5) - .22 * i) / .9
        if 0 < v < 1: e = ease(v); x0, x1 = ((400, 430), (680, 650))[i % 2]; put(f, c, sheet(84, 110, CREAM, 90 + i), x0 + (x1 - x0) * e, 800 - 300 * e, 1, 30 * (i % 3 - 1) * (1 - e), .15, op=min(1, v * 6, (1 - v) * 5), shadow=.3)
    put(f, c, cloudspr(), 540, 400, 1, 0, .3, land=t - a - .2); stamp(f, c, 'PRIVATE', 560, 430, t - wt('p7', 10) - .2, -7, .45, 64); tb = wt('p7', 13)
    if t < tb - .06: phrase(f, c, [W_('p7', range(0, 5)), W_('p7', range(5, 10)), [('private', wt('p7', 10), True)], W_('p7', range(11, 13))], 540, 1170, t, 52)
    else: phrase(f, c, [W_('p7', range(13, 15)), W_('p7', range(15, 18))], 540, 1200, t, 64)
    return f
def s8(t):          # the one game hangs by a string; the string is cut and it drops off the page
    a = A[8]; c = camera(t, a, A[9], r0=-1.0, r1=1.0); f = base(c); put(f, c, sheet(560, 700, CREAM, 88), 900, 1000, 1, 12, -.5); k = wt('p8', 5) + .1; tau = max(0.0, t - k); th = .55 * math.exp(-3 * tau) * math.sin(9 * tau) if tau else 0
    phrase(f, c, [W_('p8', range(0, 2)), [('never', wt('p8', 2), True)], W_('p8', range(3, 7))], 540, 1130, t, 60)
    string(f, c, (540, 300), (540 + 245 * math.sin(th), 300 + 245 * math.cos(th)), 1, 4); put(f, c, G1.spr(t - a + 4, 820), 540 - 40 * tau, 760 + 2600 * tau * tau, 1, -3 - 38 * tau, .1, land=t - a + .3, lift=1.5 + 2 * min(tau, 1)); pin(f, c, 540, 300, t - a + .1); return f
def s9(t):          # the phone, and a wide torn red strip across it with the words
    a = A[9]; c = camera(t, a, A[10], r0=.6, r1=-.8, z1=1.12); f = base(c, True); put(f, c, HC.spr(t - a + 13, 940), 540, 660, 1, -1.5, 0, land=t - a + .2); u = ease((t - a - .08) / .45); sx = -900 + 1440 * u
    put(f, c, sheet(1400, 430, DEEP, 89, 'tb'), sx, 1090, 1, -1.5, .5, lift=1.4); phrase(f, c, [W_('p9', range(0, 4)), W_('p9', range(4, 8)), [('can', wt('p9', 8), False), ('become', wt('p9', 9), True)]], sx, 948, t, 54, d=.5, col=CREAM, gap=1.08); return f
def s10(t):          # a note to the people it is for
    a = A[10]; c = camera(t, a, A[11], r0=-.8, r1=.9); f = base(c); put(f, c, disc(260), 930, 300, 1, 0, -.8); put(f, c, sheet(860, 470, CREAM, 91), 540, 600, 1, 1.5, 0, land=t - a + .12); typeline(f, c, 'TO:', 170, 440, t - a - .2, 34, rot=1.5)
    phrase(f, c, [W_('p10', range(0, 4)), W_('p10', range(4, 7))], 540, 500, t, 58, d=.1); phrase(f, c, [W_('p10', range(7, 10)), [('yours.', wt('p10', 10), True)]], 540, 960, t, 70); return f
def s11(t):          # the two videos, pinned up, a string between them
    a = A[11]; c = camera(t, a, DUR, r0=.8, r1=-.8, z1=1.07); f = base(c); put(f, c, sheet(600, 400, DEEP, 93), 990, 1690, 1, -12, -.6); t1, t2 = A[11] - .25, wt('end', 5) - .15          # the first video is already landing at the cut
    put(f, c, thumb('/mnt/user-data/outputs/video/Thumbnail main.jpg', 780), 520, 440, 1, -2.5, 0, land=t - t1); put(f, c, thumb('/mnt/user-data/outputs/video/Thumbnail hand-cam.jpg', 780), 560, 920, 1, 2, .1, land=t - t2)
    string(f, c, (880, 235), (920, 715), ease((t - t2 - .5) / .4), 30); pin(f, c, 880, 235, t - t1 - .45); pin(f, c, 920, 715, t - t2 - .45); typed(f, c, 'FULL VIDEO', 270, 672, t - t1 - .5, 28, -2.5); typed(f, c, 'HAND CAM', 800, 1152, t - t2 - .5, 28, 2)
    phrase(f, c, [W_('end', range(7, 10)), [('my channel', wt('end', 10), True)]], 540, 1260, t, 56); return f
SC = [(A[i + 1], f_) for i, f_ in enumerate((s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11))]
def picture(t):
    t = max(0.0, t); f = [s for a, s in SC if t >= a][-1](t)
    for tc, col, seed in SW: sweep(f, t, tc, col, seed)
    return finish(f)
# where things move fast: those frames are drawn at six moments and averaged (real motion blur)
ACT = [(0, .3)] + [(A[k] - .08, A[k] + .4) for k in (2, 3, 5, 6, 8, 9, 11)] + [(tc - .32, tc + .5) for tc, _, _ in SW] + [(wt('p2', 5) - .1, wt('p2', 5) + .3), (wt('p2', 7) - .05, wt('p2', 7) + .35), (TT, TT + 1.0), (A[5] + .05, A[5] + .5), (wt('p8', 5) + .1, wt('p8', 5) + 1.2), (wt('end', 5) - .15, wt('end', 5) + .3)]
def frame(n):
    t = n / FPS
    if any(a <= t <= b for a, b in ACT): return np.mean([picture(t + (i - 2.5) / 6 / FPS * .8).astype(np.float32) for i in range(6)], 0).astype(np.uint8)
    return picture(t)
# ---------------------------------------------------------------- sound: the voice, and a soft recorded sound for each move. No music.
SR = 48000; SFD = ['/home/claude/w/sfx/', '/home/claude/w/shorts/sfx2/']
def rd(p, af=None): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p] + (['-af', af] if af else []) + ['-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout, np.float32).astype(np.float64)
def find(n): c = [x for d in SFD for x in glob.glob(d + '*' + n + '*')]; assert c, n; return sorted(c, key=len)[0]
def sound():
    v0 = rd('/home/claude/w/shorts3/out5/voice_raw.wav'); n = int(SR * DUR) + 1; v = np.zeros(n)
    for c0, c1, sh in MOVE: a_, b_ = int(c0 * SR), int(c1 * SR) + 1; x = v0[a_:b_]; i_ = int(round((c0 + sh) * SR)); v[i_:i_ + len(x)] += x          # each piece of speech, moved as it is
    with wave.open(OUT + '/voice.wav', 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(v, -1, 1) * 32767).astype('<i2').tobytes())
    v = rd(OUT + '/voice.wav', 'highpass=f=75,acompressor=threshold=-22dB:ratio=2.2:attack=6:release=140:makeup=1.5'); v = np.pad(v, (0, max(0, n - len(v))))[:n]; vr = np.sqrt((v[np.abs(v) > .02] ** 2).mean()); F = np.zeros(n); L = []
    def put_(t, name, db, af=None):
        x = rd(find(name), af); x = x / (np.abs(x).max() + 1e-9); r = np.sqrt((x[np.abs(x) > .05] ** 2).mean()); g = min(vr * 10 ** (db / 20) / r, np.abs(v).max() * 10 ** (-10 / 20)); i = int(max(0, t) * SR); x = x[:max(0, n - i)] * g; F[i:i + len(x)] += x; L.append((round(t, 2), name, db))
    tt, tr, t1, t2, ts = wt('p2', 5) - .1, wt('p2', 7) - .05, A[11] - .25, wt('end', 5) - .15, wt('p7', 2)
    for i, t in enumerate((0.0, A[2], tt, tr, A[3], TT + .45, A[5] - .15, A[5] + .05, A[6] - .15, A[7] + .1, A[7] + .3, A[8] - .2, A[9] - .1, A[9] + .08, t1, t2)): put_(t, 'sfx--paper_02' if i % 2 == 0 else 'sfx--paper_01', -17)                      # a print, a cut-out or a sheet lands
    for tc, _, _ in SW: put_(tc - .28, 'sfx--paper_04', -13)                                                                                                                                      # a torn sheet crosses
    for t in (.5, A[2] + .25, tt + .7, tr + .7, A[5] + .72, ts + .5, ts + .6, A[8] + .1, t1 + .45, t2 + .45): put_(t, 'sfx--plop_01', -16)                                                                       # a pin
    for t in (wt('p3', 4), wt('p3', 4) + .2, wt('p3', 11), we('p5', 3) + .35, wt('p6', 2) + .1): put_(t, 'sfx100v2_air_03', -18, 'lowpass=f=5000')                                               # the red pen
    for t in (wt('p4', 7) + .12, wt('p7', 10) + .2): put_(t, 'sfx--hit_04', -11)                                                                                                                 # the stamp
    for l, i in (('p1', 9), ('p2', 11), ('p3', 4), ('p3', 11), ('p4', 1), ('p5', 2), ('p6', 2), ('p6', 6), ('p7', 10), ('p8', 2), ('p9', 9), ('p10', 10), ('end', 10)): put_(wt(l, i) + .05, 'rollover6', -16)          # one low hit for the big word
    put_(wt('p8', 5) + .1, 'sfx--switch_02', -13)                                                                                                                                                 # the string is cut
    m = np.clip(v + F, -1, 1); st = np.stack([m, m], 1)
    with wave.open(OUT + '/mix_raw.wav', 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype('<i2').tobytes())
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', OUT + '/mix_raw.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr; j = json.loads(r[r.rindex('{'):r.rindex('}') + 1])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', OUT + '/mix_raw.wav', '-af', f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true", '-ar', str(SR), OUT + '/mix.wav'], check=True)
    json.dump(L, open(OUT + '/sounds.json', 'w')); print(len(L), 'sounds; loudest effect vs voice peak', round(20 * math.log10(np.abs(F).max() / np.abs(v).max()), 1), 'dB; before levelling', j['input_i'], 'LUFS')
if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'sheet':
        ts = [float(x) for x in sys.argv[2:]]; ims = [cv2.resize(picture(t), (432, 768), interpolation=cv2.INTER_AREA) for t in ts]; rows = [np.hstack(ims[i:i + 6] + [np.zeros_like(ims[0])] * (6 - len(ims[i:i + 6]))) for i in range(0, len(ims), 6)]; cv2.imwrite(HERE + '/tmp/sheet.jpg', np.vstack(rows), [1, 88]); print(len(ims))
    if mode == 'one': cv2.imwrite(HERE + '/tmp/one.jpg', picture(float(sys.argv[2])), [1, 93])
    if mode == 'render':
        a, b = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, int(round(DUR * FPS))); o = f'{OUT}/part_{a:05d}.mp4'
        ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p', o + '.tmp.mp4'], stdin=subprocess.PIPE)
        for n in range(a, b): ff.stdin.write(frame(n).tobytes())
        ff.stdin.close(); assert ff.wait() == 0; os.replace(o + '.tmp.mp4', o); print('made', o)
    if mode == 'sound': sound()
    if mode == 'join':
        ps = sorted(glob.glob(OUT + '/part_*.mp4')); open(OUT + '/list.txt', 'w').write(''.join(f"file '{p}'\n" for p in ps)); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', OUT + '/list.txt', '-c', 'copy', OUT + '/video.mp4'], check=True); [os.remove(p) for p in ps]; sound()
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', OUT + '/video.mp4', '-i', OUT + '/mix.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', OUT + '/final.part.mp4'], check=True); os.replace(OUT + '/final.part.mp4', OUT + '/final.mp4'); os.remove(OUT + '/video.mp4'); print('made', OUT + '/final.mp4')
