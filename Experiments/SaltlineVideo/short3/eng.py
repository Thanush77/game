# The Shorts' picture engine: 1080x1920 at 60 frames a second.
# Real phone recordings are only cut to shape and resized (never recoloured where they are shown as the game).
import cv2, numpy as np, math, json, os, functools
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 60
CUTS = '/mnt/user-data/uploads/game/Reports/local/saltline-video/cuts/'
GF = '/usr/share/fonts/truetype/google-fonts/ofl/'
IN = '/usr/share/fonts/opentype/inter/'
FONTS = dict(
    black=IN + 'InterDisplay-Black.otf', xbold=IN + 'InterDisplay-ExtraBold.otf', bold=IN + 'InterDisplay-Bold.otf',
    semi=IN + 'Inter-SemiBold.otf', med=IN + 'Inter-Medium.otf',
    anton=GF + 'anton/Anton-Regular.ttf', archivo=GF + 'archivoblack/ArchivoBlack-Regular.ttf',
    fira=GF + 'firasans/FiraSans-Black.ttf', firax=GF + 'firasans/FiraSans-ExtraBold.ttf',
    mont=(GF + 'montserrat/Montserrat[wght].ttf', 'Black'), montx=(GF + 'montserrat/Montserrat[wght].ttf', 'ExtraBold'), montb=(GF + 'montserrat/Montserrat[wght].ttf', 'Bold'), monts=(GF + 'montserrat/Montserrat[wght].ttf', 'SemiBold'),
    mono=GF + 'anonymouspro/AnonymousPro-Bold.ttf', crimson=GF + 'crimsontext/CrimsonText-BoldItalic.ttf', crimsonb=GF + 'crimsontext/CrimsonText-Bold.ttf')

# ---------------------------------------------------------------- small maths
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def lerp(a, b, k): return a + (b - a) * k
def prog(t, t0, d): return clamp((t - t0) / d) if d > 0 else (1.0 if t >= t0 else 0.0)
def eo(k): k = clamp(k); return 1 - (1 - k) ** 3                       # ease out
def eio(k): k = clamp(k); return k * k * (3 - 2 * k)                    # ease in and out
def ei(k): k = clamp(k); return k ** 3
def back(k, s=1.7): k = clamp(k) - 1; return 1 + k * k * ((s + 1) * k + s)          # overshoots a little, then settles
def pulse(t, t0, d): return math.sin(math.pi * prog(t, t0, d)) if t0 <= t <= t0 + d else 0.0
def rgb(c): return (c[2], c[1], c[0])                                 # colours are written R,G,B; OpenCV wants B,G,R

# ---------------------------------------------------------------- sprites
class Sp:
    """A picture with see-through parts: bgr (h,w,3 uint8) and a (h,w float32, 0..1)."""
    def __init__(s, bgr, a): s.bgr = np.ascontiguousarray(bgr); s.a = np.ascontiguousarray(a.astype(np.float32)); s.h, s.w = a.shape

def from_pil(im):
    arr = np.asarray(im.convert('RGBA')); return Sp(arr[..., 2::-1], arr[..., 3].astype(np.float32) / 255)

def blit(dst, sp, x, y, op=1.0, scale=1.0, anchor='tl'):
    """Lays a sprite on the frame. anchor: tl (x,y is the top-left) or c (x,y is the middle)."""
    if op <= 0.003 or sp is None: return
    bgr, a = sp.bgr, sp.a
    if abs(scale - 1) > 1e-3:
        nw, nh = max(1, int(round(sp.w * scale))), max(1, int(round(sp.h * scale)))
        it = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
        bgr = cv2.resize(bgr, (nw, nh), interpolation=it); a = cv2.resize(a, (nw, nh), interpolation=it)
    h, w = a.shape
    if anchor == 'c': x -= w / 2; y -= h / 2
    x, y = int(round(x)), int(round(y)); x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, dst.shape[1]), min(y + h, dst.shape[0])
    if x1 <= x0 or y1 <= y0: return
    sb = bgr[y0 - y:y1 - y, x0 - x:x1 - x]; sa = a[y0 - y:y1 - y, x0 - x:x1 - x]
    if op < 0.999: sa = sa * np.float32(op)
    roi = dst[y0:y1, x0:x1]; roi[:] = cv2.blendLinear(sb, roi, sa, 1 - sa)

def add(dst, sp, x, y, op=1.0, anchor='tl'):
    """Adds light (for glows): frame + sprite * alpha."""
    if op <= 0.003: return
    h, w = sp.h, sp.w
    if anchor == 'c': x -= w / 2; y -= h / 2
    x, y = int(round(x)), int(round(y)); x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, dst.shape[1]), min(y + h, dst.shape[0])
    if x1 <= x0 or y1 <= y0: return
    sb = sp.bgr[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32) * (sp.a[y0 - y:y1 - y, x0 - x:x1 - x] * op)[..., None]
    roi = dst[y0:y1, x0:x1]; roi[:] = cv2.add(roi, sb.astype(np.uint8))

def dim(dst, k, col=(0, 0, 0)):
    """Darkens the frame toward a colour. k = how much (0..1)."""
    if k <= 0.003: return
    if col == (0, 0, 0): cv2.convertScaleAbs(dst, dst, alpha=1 - k)
    else: dst[:] = cv2.addWeighted(dst, 1 - k, np.full_like(dst, rgb(col)), k, 0)

# ---------------------------------------------------------------- text
@functools.lru_cache(maxsize=None)
def font(name, size):
    p = FONTS[name]
    if isinstance(p, tuple): f = ImageFont.truetype(p[0], size); f.set_variation_by_name(p[1]); return f      # one file holding every weight
    return ImageFont.truetype(p, size)

@functools.lru_cache(maxsize=4096)
def text(s, name='black', size=96, fill=(255, 255, 255), stroke=0, stroke_fill=(0, 0, 0), shadow=0, track=0.0, fill2=None, shadow_op=.75):
    """A line of text as a sprite. stroke: outline width. shadow: blur of a soft dark shadow. fill2: bottom colour of a top-to-bottom fade."""
    f = font(name, size); sp = track * size
    xs = [0.0]
    for a, b in zip(s, s[1:]): xs.append(xs[-1] + f.getlength(a + b) - f.getlength(b) + sp)
    asc, desc = f.getmetrics(); pad = stroke + shadow * 2 + 6
    w = int(xs[-1] + f.getlength(s[-1])) + pad * 2 + 4; h = asc + desc + pad * 2
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if shadow:
        sh = Image.new('L', (w, h), 0); d = ImageDraw.Draw(sh)
        for ch, x in zip(s, xs): d.text((pad + x, pad + shadow * .6), ch, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
        sh = sh.filter(ImageFilter.GaussianBlur(shadow)).point(lambda v: int(v * shadow_op)); im.paste((0, 0, 0, 255), (0, 0), sh)
    lay = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for ch, x in zip(s, xs): d.text((pad + x, pad), ch, font=f, fill=fill + (255,), stroke_width=stroke, stroke_fill=stroke_fill + (255,))
    if fill2 is not None:                                             # fade the letters' own colour from fill to fill2
        m = Image.new('L', (w, h), 0); dm = ImageDraw.Draw(m)
        for ch, x in zip(s, xs): dm.text((pad + x, pad), ch, font=f, fill=255)
        g = np.linspace(0, 1, h)[:, None, None]; col = (np.array(fill) * (1 - g) + np.array(fill2) * g).astype(np.uint8)
        gi = Image.fromarray(np.repeat(col, w, 1), 'RGB'); lay.paste(gi, (0, 0), m)
    im.alpha_composite(lay)
    bb = im.getbbox(); im = im.crop(bb) if bb else im
    o = from_pil(im); o.dx = (bb[0] if bb else 0) - pad; o.dy = (bb[1] if bb else 0) - pad; o.adv = xs[-1] + f.getlength(s[-1]); o.asc = asc; o.lh = asc + desc   # where the letters sit, for setting words side by side on one baseline
    return o

def fit(s, name, width, **kw):
    """The text at the largest size that still fits this width."""
    lo, hi = 12, 700
    while hi - lo > 1:
        m = (lo + hi) // 2
        if text(s, name, m, **kw).w <= width: lo = m
        else: hi = m
    return text(s, name, lo, **kw), lo

# ---------------------------------------------------------------- shapes
@functools.lru_cache(maxsize=512)
def rrect(w, h, r, fill=(255, 255, 255), op=1.0, border=0, bcol=(255, 255, 255), bop=1.0, glow=0, gcol=None, gop=.6):
    """A rounded box, optional border and outer glow."""
    S = 2; m = glow * 3; im = Image.new('RGBA', ((w + 2 * m) * S, (h + 2 * m) * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    box = (m * S, m * S, (m + w) * S - 1, (m + h) * S - 1)
    if glow:
        g = Image.new('L', im.size, 0); ImageDraw.Draw(g).rounded_rectangle(box, r * S, fill=255)
        g = g.filter(ImageFilter.GaussianBlur(glow * S)).point(lambda v: int(v * gop)); im.paste((gcol or fill) + (255,), (0, 0), g)
    if op > 0: d.rounded_rectangle(box, r * S, fill=fill + (int(255 * op),))
    if border: d.rounded_rectangle(box, r * S, outline=bcol + (int(255 * bop),), width=border * S)
    return from_pil(im.resize((w + 2 * m, h + 2 * m), Image.LANCZOS))

@functools.lru_cache(maxsize=64)
def rmask(w, h, r):
    S = 2; m = Image.new('L', (w * S, h * S), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * S - 1, h * S - 1), r * S, fill=255)
    return np.asarray(m.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255

@functools.lru_cache(maxsize=64)
def glow(w, h, col, op=1.0, power=2.0):
    """A soft oval of light."""
    yy, xx = np.mgrid[0:h, 0:w]; r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)); a = np.clip(1 - r, 0, 1) ** power * op
    return Sp(np.full((h, w, 3), rgb(col), np.uint8), a)

@functools.lru_cache(maxsize=16)
def vgrad(top, bot):
    """A full-frame top-to-bottom colour fade."""
    g = np.linspace(0, 1, H)[:, None, None]; col = (np.array(rgb(top)) * (1 - g) + np.array(rgb(bot)) * g).astype(np.uint8)
    return np.repeat(col, W, 1).copy()

@functools.lru_cache(maxsize=8)
def vignette(k=.55):
    yy, xx = np.mgrid[0:H, 0:W]; r = np.hypot((xx - W / 2) / (W * .62), (yy - H / 2) / (H * .62)); a = np.clip((r - .55) / .75, 0, 1) ** 1.6 * k
    return Sp(np.zeros((H, W, 3), np.uint8), a)

@functools.lru_cache(maxsize=8)
def band(y0, y1, k, feather=160):
    """A dark band across the frame (so words read over the game), soft at its edges."""
    yy = np.arange(H, dtype=np.float32); a = np.clip((yy - (y0 - feather)) / feather, 0, 1) * np.clip(((y1 + feather) - yy) / feather, 0, 1)
    return Sp(np.zeros((H, W, 3), np.uint8), np.repeat((a * k)[:, None], W, 1))

# ---------------------------------------------------------------- the recordings
class Clip:
    def __init__(s, name):
        s.name = name; s.c = cv2.VideoCapture(CUTS + name + '.mp4'); s.n = int(s.c.get(7)); s.w = int(s.c.get(3)); s.h = int(s.c.get(4)); s.i = -1; s.f = None
    def frame(s, i):
        if i > s.n - 1: OVER[s.name] = max(OVER.get(s.name, 0), int(i) - s.n + 1)      # asked for more than the recording holds: noted, so it can be fixed
        i = int(clamp(i, 0, s.n - 1))
        if i == s.i: return s.f
        if i != s.i + 1: s.c.set(1, i)
        ok, f = s.c.read()
        if ok: s.f = f; s.i = i
        return s.f
_clips = {}; OVER = {}
def clip(name):
    if name not in _clips: _clips[name] = Clip(name)
    return _clips[name]

def cover(src, zoom=1.0, cx=.5, cy=.5, out=(W, H)):
    """Fills the frame with the recording (sides cut off). cx, cy: which part stays in the middle, as shares of the recording."""
    ow, oh = out; h, w = src.shape[:2]; k = max(ow / w, oh / h) * zoom; cw, ch = ow / k, oh / k
    x0 = clamp(cx * w - cw / 2, 0, w - cw); y0 = clamp(cy * h - ch / 2, 0, h - ch)
    M = np.float32([[k, 0, -x0 * k], [0, k, -y0 * k]])
    return cv2.warpAffine(src, M, (ow, oh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

def soft(src, k=10, darken=.45, out=(W, H)):
    """The recording out of focus and darker: a backdrop for numbers. Never shown as the game itself."""
    ow, oh = out; small = cover(src, 1.15, out=(ow // k, oh // k)); small = cv2.GaussianBlur(small, (0, 0), 2.2)
    big = cv2.resize(small, (ow, oh), interpolation=cv2.INTER_CUBIC); cv2.convertScaleAbs(big, big, alpha=1 - darken); return big

def card(dst, src, x, y, w, r=30, op=1.0, border=3, bcol=(255, 255, 255), bop=.9, shadow=True, zoom=1.0, cx=.5, cy=.5, aspect=None):
    """The whole recording (not cut) as a sharp rounded picture on the frame. Returns its box."""
    sh, sw = src.shape[:2]; asp = aspect or sw / sh; w = int(round(w)); h = int(round(w / asp)); x = int(round(x)); y = int(round(y))
    pic = cover(src, zoom, cx, cy, out=(w, h)) if (aspect or zoom != 1) else cv2.resize(src, (w, h), interpolation=cv2.INTER_AREA if w < sw else cv2.INTER_CUBIC)
    if shadow: blit(dst, rrect(w, h, r, (0, 0, 0), 0, glow=26, gcol=(0, 0, 0), gop=.7), x - 78, y - 78 + 14, op)
    blit(dst, Sp(pic, rmask(w, h, r)), x, y, op)
    if border: blit(dst, rrect(w, h, r, op=0, border=border, bcol=bcol, bop=bop), x, y, op)
    return x, y, w, h

def quad(dst, src, pts, r=0):
    """The recording drawn on a slanted four-corner shape (a screen seen at an angle). pts: tl, tr, br, bl."""
    h, w = src.shape[:2]; M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(pts))
    pic = cv2.warpPerspective(src, M, (W, H), flags=cv2.INTER_AREA if (pts[1][0] - pts[0][0]) < w else cv2.INTER_LINEAR)
    m = cv2.warpPerspective(rmask(w, h, r) if r else np.ones((h, w), np.float32), M, (W, H), flags=cv2.INTER_LINEAR)
    dst[:] = cv2.blendLinear(pic, dst, m, 1 - m)

# ---------------------------------------------------------------- drawing with lines (antialiased, at 2x)
class Canvas:
    """Draw with PIL at double size, get a sprite. For gauges and icons that are made once or change slowly."""
    def __init__(s, w, h, S=2): s.S = S; s.w = w; s.h = h; s.im = Image.new('RGBA', (w * S, h * S), (0, 0, 0, 0)); s.d = ImageDraw.Draw(s.im)
    def p(s, v): return [int(round(x * s.S)) for x in v]
    def line(s, pts, col, width, op=1.0): s.d.line([tuple(s.p(q)) for q in pts], fill=col + (int(255 * op),), width=int(width * s.S), joint='curve')
    def rr(s, box, r, fill=None, outline=None, width=0, op=1.0):
        s.d.rounded_rectangle(s.p(box), int(r * s.S), fill=(fill + (int(255 * op),)) if fill else None, outline=(outline + (int(255 * op),)) if outline else None, width=int(width * s.S))
    def ell(s, box, fill=None, outline=None, width=0, op=1.0):
        s.d.ellipse(s.p(box), fill=(fill + (int(255 * op),)) if fill else None, outline=(outline + (int(255 * op),)) if outline else None, width=int(width * s.S))
    def arc(s, box, a0, a1, col, width, op=1.0): s.d.arc(s.p(box), a0, a1, fill=col + (int(255 * op),), width=int(width * s.S))
    def pie(s, box, a0, a1, col, op=1.0): s.d.pieslice(s.p(box), a0, a1, fill=col + (int(255 * op),))
    def poly(s, pts, col, op=1.0): s.d.polygon([tuple(s.p(q)) for q in pts], fill=col + (int(255 * op),))
    def sprite(s, blur=0):
        im = s.im.resize((s.w, s.h), Image.LANCZOS)
        if blur: im = im.filter(ImageFilter.GaussianBlur(blur))
        return from_pil(im)

# ---------------------------------------------------------------- writing the film
class Out:
    def __init__(s, path, fps=FPS, crf=17, preset='veryfast'):
        import subprocess
        s.path = path; tmp = path[:-4] + '.part.mp4'; s.tmp = tmp
        s.p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-', '-an',
                                '-c:v', 'libx264', '-preset', preset, '-crf', str(crf), '-pix_fmt', 'yuv420p', '-movflags', '+faststart', tmp], stdin=subprocess.PIPE)
    def write(s, f): s.p.stdin.write(f.tobytes())
    def close(s):
        s.p.stdin.close(); rc = s.p.wait()
        if rc == 0: os.replace(s.tmp, s.path)
        return rc

# ---------------------------------------------------------------- backdrops and looks
@functools.lru_cache(maxsize=16)
def stage(top, bot, gcol, gx=W // 2, gy=800, gw=1700, gh=1700, gop=.5, vig=.5):
    """A still backdrop: a colour fade with a pool of light, darker at the corners."""
    f = vgrad(top, bot).copy(); add(f, glow(gw, gh, gcol, gop), gx, gy, 1.0, 'c'); blit(f, vignette(vig), 0, 0); return f

def backdrop(src, st, k=.40, darken=.5):
    """The stage with the recording far out of focus behind it (only as moving colour)."""
    return cv2.addWeighted(st, 1.0, soft(src, 12, darken), k, 0)

def xray(src):
    """The frame as thin light lines on dark blue: an 'x-ray' look. An effect, never shown as the game's own picture."""
    g = cv2.cvtColor(src, cv2.COLOR_BGR2GRAY); e = cv2.Canny(cv2.GaussianBlur(g, (0, 0), 1.2), 30, 90); e = cv2.GaussianBlur(e, (0, 0), 1.0).astype(np.float32) / 255
    base = np.empty_like(src); base[:] = (46, 20, 8); gg = (g.astype(np.float32) / 255 * .22)[..., None] * np.array([255, 190, 90], np.float32)
    out = base.astype(np.float32) + gg + np.clip(e * 2.2, 0, 1)[..., None] * np.array([255, 235, 120], np.float32)
    return np.clip(out, 0, 255).astype(np.uint8)

def scan(dst, alt, y, soft_px=6, line=(120, 255, 240)):
    """Shows 'alt' above the line y and 'dst' below it, with a bright scan line between."""
    y = int(clamp(y, 0, H))
    if y > 0: dst[:y] = alt[:y]
    if 0 < y < H: add(dst, glow(W * 2, 90, line, .95, 1.2), W / 2, y, 1.0, 'c')

def glass(dst, x, y, w, h, r=36, tint=(255, 255, 255), k=.13, border=2, op=1.0):
    """A frosted glass panel: what is behind it, out of focus and a little lighter."""
    x, y, w, h = int(x), int(y), int(w), int(h); x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0 or op <= 0: return
    roi = dst[y0:y1, x0:x1]; sm = cv2.resize(roi, (max(2, (x1 - x0) // 10), max(2, (y1 - y0) // 10)), interpolation=cv2.INTER_AREA); sm = cv2.GaussianBlur(sm, (0, 0), 2.5)
    bl = cv2.resize(sm, (x1 - x0, y1 - y0), interpolation=cv2.INTER_CUBIC); bl = cv2.addWeighted(bl, .62, np.full_like(bl, rgb(tint)), k, 0)
    m = rmask(w, h, r)[y0 - y:y1 - y, x0 - x:x1 - x] * op; roi[:] = cv2.blendLinear(bl, roi, m, 1 - m)
    if border: blit(dst, rrect(w, h, r, op=0, border=border, bcol=(255, 255, 255), bop=.55), x, y, op)

def phone3d(dst, src, cx, cy, w, yaw, pitch=0.0, roll=0.0, f=2000.0, bezel=20, r=44, glowcol=None):
    """The recording on the screen of a phone seen at an angle (a drawn frame round a real recording)."""
    h = w * 9 / 16
    def P(x, y):
        cyw, syw = math.cos(yaw), math.sin(yaw); cp, sp_ = math.cos(pitch), math.sin(pitch); cr, sr = math.cos(roll), math.sin(roll)
        x, y = x * cr - y * sr, x * sr + y * cr; X = x * cyw; Z = x * syw; Y = y * cp - Z * sp_; Z = y * sp_ + Z * cp; k = f / (f + Z); return [cx + X * k, cy + Y * k]
    hw, hh = w / 2, h / 2; b = bezel
    outer = [P(-hw - b, -hh - b), P(hw + b, -hh - b), P(hw + b, hh + b), P(-hw - b, hh + b)]; inner = [P(-hw, -hh), P(hw, -hh), P(hw, hh), P(-hw, hh)]
    if glowcol: add(dst, glow(int(w * 1.9), int(h * 2.4), glowcol, .55), cx, cy, 1.0, 'c')
    body = np.zeros((int(h + 2 * b), int(w + 2 * b), 3), np.uint8); body[:] = (26, 22, 20); cv2.rectangle(body, (0, 0), (body.shape[1] - 1, body.shape[0] - 1), (150, 150, 158), 5)
    quad(dst, body, outer, r=r + b); quad(dst, cv2.resize(src, (int(w), int(h)), interpolation=cv2.INTER_AREA), inner, r=r)

def put(dst, sp, x, y, op=1.0):
    """A word at pen position x on the line whose top is y (so words of one line share a baseline)."""
    blit(dst, sp, x + sp.dx, y + sp.dy, op)
