# Engine for the paper-look Shorts (taken out of paper.py on 2 Jan 2027, with additions for the new Shorts: one endless board, travelling camera, uncached video prints).
import sys, os, json, math, subprocess, functools, wave, glob, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
W, H, FPS = 1080, 1920, 60
HERE = '/home/claude/w/paper'; AS = HERE + '/assets/'; FN = HERE + '/fonts/'; OUT = HERE + '/out'; os.makedirs(OUT, exist_ok=True); os.makedirs(HERE + '/tmp', exist_ok=True)
CUTS = '/mnt/user-data/uploads/game/Reports/local/saltline-video/cuts/'; HANDCAM = '/mnt/user-data/uploads/a58463e5-20261231_161545.mp4'
PAPER = (196, 206, 210); INK = (38, 40, 43); RED = (27, 33, 179); DEEP = (40, 36, 160); YEL = (58, 210, 221); DARK = (74, 60, 50); CREAM = (214, 232, 238); GREY = (176, 182, 184); WHITE = (236, 243, 246)
def ease(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def c01(x): return min(1.0, max(0.0, x))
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
            u = ease((t - t0 - .15) / .35) if col == INK else ease((t - t0 + .06) / .2)          # on a dark sheet the marker goes first, so the dark letters are never on the dark paper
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
@functools.lru_cache(maxsize=16)
def stampspr(s, size=84):
    w_ = word(s, size, 900, DEEP); tp = int(size * .22); h = w_.h - 2 * tp; w = int(w_.adv) + 70; a = np.zeros((h, w), np.float32); bw = max(7, int(size / 12)); cv2.rectangle(a, (bw, bw), (w - bw - 1, h - bw - 1), 1.0, bw, cv2.LINE_AA)
    src = w_.a[tp + 4:tp + 4 + h]; sx = max(0, w_.pad - 35); dx = max(0, 35 - w_.pad); cw = min(src.shape[1] - sx, w - dx); hh = min(src.shape[0], h); a[:hh, dx:dx + cw] = np.maximum(a[:hh, dx:dx + cw], src[:hh, sx:sx + cw])          # any size of stamp (the old line only worked for small ones)
    r = np.random.default_rng(5); a *= np.clip(.55 + cv2.GaussianBlur(r.uniform(0, 1, a.shape).astype(np.float32), (0, 0), 2.2) * 1.1, 0, 1) * (cv2.GaussianBlur(r.uniform(0, 1, a.shape).astype(np.float32), (0, 0), .8) > .36); return S(np.full((h, w, 3), DEEP, np.uint8), cv2.GaussianBlur(a, (0, 0), .7))
def stamp(f, c, s, x, y, tau, rot=-8, d=.4, size=84):          # hits the page
    if tau < 0: return
    u = c01(tau / .09); sp = stampspr(s, size); sh = 6 * math.exp(-tau * 14) * math.sin(tau * 70); blit(f, sp.im, mul(cam_m(c, d), trs(x + sh, y, 1.5 - .5 * ease(u), rot, sp.w / 2, sp.h / 2)), u * .92)
BRAND = dict(gpu_0=[(.505, .36, .635, .495), ('e', .743, .282, .046, .07)], tower_1=[(.385, .355, .80, .396), (.36, .016, .47, .038), (.70, .016, .84, .038)], rack_2=[(.185, .446, .28, .463), (.185, .472, .28, .489), (.185, .552, .28, .568), (.15, .686, .21, .704), (.15, .713, .21, .731), (.45, .760, .54, .787), (.45, .840, .54, .865)],
             gpuhi_0=[(.38, .70, .57, .79)], pc_0=[(.06, .535, .235, .585), (.33, .535, .59, .59), (.255, .225, .385, .335), (.47, .20, .53, .36), (.115, .36, .17, .42)],
             gpu5090_0=[('e', .23, .20, .054, .078), ('e', .453, .351, .054, .078), ('e', .693, .526, .054, .078), ('p', [(.040, .462), (.062, .408), (.268, .568), (.250, .640)]), ('p', [(.215, .472), (.236, .422), (.440, .584), (.420, .645)])])
def unbrand(name, im):          # makers' names and logos on the photographed hardware are painted out: the film is not about any company
    if name not in BRAND: return im
    h, w = im.shape[:2]; m = np.zeros((h, w), np.uint8)
    for r in BRAND[name]:
        if r[0] == 'e': cv2.ellipse(m, (int(r[1] * w), int(r[2] * h)), (int(r[3] * w), int(r[4] * h)), 0, 0, 360, 255, -1)
        elif r[0] == 'p': cv2.fillPoly(m, [np.array([(int(px * w), int(py * h)) for px, py in r[1]], np.int32)], 255)
        else: m[int(r[1] * h):int(r[3] * h), int(r[0] * w):int(r[2] * w)] = 255
    out = im.copy(); out[:, :, :3] = cv2.inpaint(np.ascontiguousarray(im[:, :, :3]), m, 7, cv2.INPAINT_TELEA); return out
@functools.lru_cache(maxsize=16)
def cutout(name, long_side, dark=0.0):          # a real photo, cut out by the model: black and white, strong contrast; stray bits of the old background are dropped
    im = cv2.imread(AS + name + '.png', cv2.IMREAD_UNCHANGED); a = im[:, :, 3]; n, lab, st, _ = cv2.connectedComponentsWithStats((a > 110).astype(np.uint8), 8); k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); keep = (lab == k).astype(np.uint8); keep = cv2.dilate(keep, np.ones((5, 5), np.uint8)); a = (a * keep).astype(np.uint8)
    x, y, w, h = cv2.boundingRect((a > 20).astype(np.uint8)); im = unbrand(name, im[y:y + h, x:x + w]); a = a[y:y + h, x:x + w]; s = long_side / max(w, h); im = cv2.resize(im, (max(2, int(w * s)), max(2, int(h * s))), interpolation=cv2.INTER_AREA); a = cv2.resize(a, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(im[:, :, :3], cv2.COLOR_BGR2GRAY).astype(np.float32); lo, hi = np.percentile(g[a > 128], (3, 97)); g = np.clip((g - lo) / max(1, hi - lo), 0, 1); g = (g * g * (3 - 2 * g)) ** (1 + dark) * 236 + 10; g += np.random.default_rng(3).normal(0, 3, g.shape)
    a = cv2.erode(a, np.ones((3, 3), np.uint8)); return S(np.dstack([g * .97, g * .99, g]).clip(0, 255).astype(np.uint8), a)
class Vid:          # a real recording, shown as a print lying on the page: only made smaller and cropped, nothing else done to it
    def __init__(s, path, t0=0.0, crop=None): s.cap = cv2.VideoCapture(path); s.fps = s.cap.get(cv2.CAP_PROP_FPS); s.n = int(s.cap.get(cv2.CAP_PROP_FRAME_COUNT)); s.t0 = t0; s.i = -1; s.fr = None; s.crop = crop; s.cache = {}; s.hist = {}
    def get(s, t):
        i = int(min(s.n - 2, max(0, round((s.t0 + max(0, t)) * s.fps))))
        if i in s.hist: s.fr = s.hist[i]; return s.fr          # a frame asked for again (the blur between stations asks for neighbours) comes from a short memory, not from a slow jump in the file
        if s.i < i <= s.i + 16:
            for _ in range(i - s.i - 1): s.cap.grab()
        else: s.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, fr = s.cap.read()
        if ok and s.crop: x, y, w, h = s.crop; fr = fr[y:y + h, x:x + w]
        s.fr = fr if ok else s.fr; s.i = i; s.hist[i] = s.fr
        if len(s.hist) > 10: s.hist.pop(min(s.hist))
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
def sweep(f, t, tc, col, seed):          # a torn sheet crosses the picture and hides the cut
    u = (t - tc + .3) / .6
    if 0 < u < 1: sp = sheet(1500, 2500, col, seed); blit(f, sp.sh, trs(-860 + 2800 * u + 14, H / 2 + 20, 1, 7, sp.w / 2 + sp.p, sp.h / 2 + sp.p), .4); blit(f, sp.im, trs(-860 + 2800 * u, H / 2, 1, 7, sp.w / 2, sp.h / 2))
SR = 48000; SFD = ['/home/claude/w/sfx/', '/home/claude/w/shorts/sfx2/']
def rd(p, af=None): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p] + (['-af', af] if af else []) + ['-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout, np.float32).astype(np.float64)
def find(n): c = [x for d in SFD for x in glob.glob(d + '*' + n + '*')]; assert c, n; return sorted(c, key=len)[0]

# ---------------------------------------------------------------- additions (2 Jan 2027)
def base2(c):          # one endless page under the whole board: it moves exactly with the pieces that lie on it
    M = mul(cam_m(dict(c, x0=0.0, y0=0.0), 0.0), trs(-850, -1500)); return cv2.warpAffine(page(False), M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
def local(c, ox, oy): return dict(c, x=c['x'] - ox, y=c['y'] - oy, x0=540.0, y0=960.0)          # a scene is drawn in its own 1080x1920 frame; this is the camera as that scene sees it
def vprint(vid, t, w, border=14):          # a real recording as a print, made fresh every time (never kept): only made smaller, nothing else done to it
    fr = vid.get(t); w = int(w); h = int(round(w * fr.shape[0] / fr.shape[1])); b = border; im = np.full((h + 2 * b, w + 2 * b, 3), WHITE, np.uint8)
    im[b:b + h, b:b + w] = cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA if w < fr.shape[1] else cv2.INTER_CUBIC); return S(im, np.full(im.shape[:2], 255, np.uint8))
def fullvid(vid, t, cx=.5, zoom=1.0):          # a real recording filling the upright frame: a 9:16 piece cut out of it and made bigger, nothing else
    fr = vid.get(t); h, w = fr.shape[:2]; ch = h / zoom; cw = ch * W / H; x0 = min(max(0.0, cx * w - cw / 2), w - cw); y0 = (h - ch) / 2
    M = np.array([[W / cw, 0, -x0 * W / cw], [0, H / ch, -y0 * H / ch]], np.float64); return cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
@functools.lru_cache(maxsize=16)
def tape(w=170, h=52, seed=1):          # a strip of paper tape, a little see-through
    r = np.random.default_rng(seed); a = np.full((h, w), .78, np.float32); e = 6 + cv2.GaussianBlur(r.normal(0, 2.5, (h, 1)).astype(np.float32), (0, 0), 2)[:, 0] * 2
    xx = np.arange(w)[None, :]; a[(xx < e[:, None]) | (xx > w - e[:, None])] = 0; return S(grain(h, w, (196, 222, 232), 300 + seed, .7), a)
def pen_arrow(f, c, a, b, u, seed, thick=9, d=.3, head=46):          # a hand-drawn arrow from a to b; the head comes last
    pen(f, c, stroke(a, b, seed, 30), u / .7, thick, d=d); v = np.array(b, np.float64) - np.array(a, np.float64); v /= (np.linalg.norm(v) + 1e-9)
    for k, ang in enumerate((150, -150)):
        r = math.radians(ang); w = np.array([v[0] * math.cos(r) - v[1] * math.sin(r), v[0] * math.sin(r) + v[1] * math.cos(r)]); pen(f, c, stroke(b, tuple(np.array(b) + w * head), seed + 1 + k, 10), (u - .7 - .1 * k) / .2, thick, d=d)
def tally(f, c, x, y, n, tau, dt=.16, hgt=120, gap=34, seed=900, d=.3, thick=10):          # tally marks as a hand draws them: four strokes, the fifth across
    for i in range(n):
        g, k = divmod(i, 5); x0 = x + g * (gap * 5 + 40)
        if k < 4: pen(f, c, stroke((x0 + k * gap, y), (x0 + k * gap - 8, y + hgt), seed + i, 12), (tau - i * dt) / (dt * .8), thick, d=d)
        else: pen(f, c, stroke((x0 - 22, y + hgt * .72), (x0 + 3 * gap + 22, y + hgt * .22), seed + i, 16), (tau - i * dt) / (dt * .8), thick, d=d)
def tick(f, c, x, y, tau, s=1.0, seed=950, d=.3, thick=11, col=RED):          # a tick
    pen(f, c, stroke((x, y), (x + 26 * s, y + 34 * s), seed, 8), tau / .1, thick, col, d); pen(f, c, stroke((x + 26 * s, y + 34 * s), (x + 84 * s, y - 40 * s), seed + 1, 12), (tau - .1) / .14, thick, col, d)
def cross(f, c, x, y, w, h, tau, seed=960, thick=13, d=.3):          # the pen crosses something out in two strokes
    pen(f, c, stroke((x - w / 2, y - h / 2), (x + w / 2, y + h / 2), seed), tau / .16, thick, d=d); pen(f, c, stroke((x + w / 2, y - h / 2), (x - w / 2, y + h / 2), seed + 1), (tau - .2) / .16, thick, d=d)
def rows_of(ws, big=(), size=60, maxw=900):          # ws: [(word, time)] -> rows for phrase(), wrapped to the width; big: indexes of the words shown twice as large
    rows = []; cur = []; cw = 0.0
    for i, (s, tw) in enumerate(ws):
        b = i in big; w_ = word(s, size * (2 if b else 1), 900 if b else 600).adv + size * .30
        if cur and (cw + w_ > maxw or b or cur[-1][2]): rows.append(cur); cur = []; cw = 0.0
        cur.append((s, tw, b)); cw += w_
    return rows + ([cur] if cur else [])

