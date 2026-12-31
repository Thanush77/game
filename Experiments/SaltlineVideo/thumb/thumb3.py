# Thumbnails (1280x720) for the two YouTube videos, third design. The picture is a 3D still made for this (explain.py, PART TH):
# the phone floating over a mirror floor with a glow behind it, a real recorded frame of the game on its screen.
# Beside it one block of words, all lines set to the same width. The phone stands in front of the words where they meet.
#   python3 thumb3.py main DIR N OUT.jpg [phone width] [phone middle x] [phone middle y]      N = which still (TH_000N.jpg)
#   python3 thumb3.py hand DIR N OUT.jpg ...
#   python3 thumb3.py hull DIR N OUT.jpg        the still with the worked-out outline of the phone drawn on it (a check)
import sys, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
W, H = 1280, 720; FD = '/usr/share/fonts/opentype/inter/InterDisplay-'; YEL = ((255, 226, 70), (255, 170, 0)); WHT = ((255, 255, 255), (208, 222, 244))
font = lambda n, s: ImageFont.truetype(FD + n + '.otf', s)
# the same list as in explain.py: yaw, tilt, roll, camera, lens, how far from the middle the phone sits, colour, picture
VAR = ((-26, 5, 2, (1.5, -36, 2.6), 40, .15, 0, 0), (-26, 2, 0, (1.5, -36, 5.0), 40, .15, 0, 0), (-30, 5, 3, (0, -27, 2.0), 32, .15, 0, 0), (-20, 4, 2, (1, -38, 2.6), 42, .15, 0, 0),
       (26, 5, -2, (-1.5, -36, 2.6), 40, -.15, 3, 1), (26, 5, -2, (-1.5, -36, 2.6), 40, -.15, 2, 1), (26, 5, -2, (-1.5, -36, 2.6), 40, -.15, 1, 1), (26, 5, -2, (-1.5, -36, 2.6), 40, -.15, 0, 1))
PC = np.array([0, 0, 6.4])

def outline(i, rw=1920, rh=1080):          # where the phone's edge falls in the still, worked out from the camera and the phone's pose
    yaw, tilt, roll, cp, ln, px = VAR[i][:6]; rz = lambda a: np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]); rx = lambda a: np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    M = rz(math.radians(yaw)) @ rx(math.radians(90 + tilt)) @ rz(math.radians(roll)); w, h, R, d = 16.3, 7.8, 1.25, .88; P = []
    for cx, cy, a0 in ((w / 2 - R, h / 2 - R, 0), (-w / 2 + R, h / 2 - R, 90), (-w / 2 + R, -h / 2 + R, 180), (w / 2 - R, -h / 2 + R, 270)):
        for k in range(15): a = math.radians(a0 + 90 * k / 14); P += [(cx + R * math.cos(a), cy + R * math.sin(a), z) for z in (-d / 2, d / 2)]
    Pw = np.array(P) @ M.T + PC; c = np.array(cp, float); v = PC - c; a = math.atan(px * 36 / ln); l = c + np.array([v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a), v[2] - .5])
    f = (l - c) / np.linalg.norm(l - c); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f); D = Pw - c; z = D @ f
    return cv2.convexHull(np.stack([rw / 2 + rw * ln / 36 * (D @ r) / z, rh / 2 - rw * ln / 36 * (D @ u) / z], 1).astype(np.float32))[:, 0]

def line(s, f, track=0.0):          # one line of text as a mask, cut to its ink
    sp = track * f.size; xs = [0.0]
    for a, b in zip(s, s[1:]): xs.append(xs[-1] + f.getlength(a + b) - f.getlength(b) + sp)
    asc, desc = f.getmetrics(); m = Image.new('L', (int(xs[-1] + f.getlength(s[-1])) + 12, asc + desc + 12), 0); d = ImageDraw.Draw(m)
    for ch, x in zip(s, xs): d.text((x + 4, 4), ch, font=f, fill=255)
    return m.crop(m.getbbox())
def fit(s, name, width, track=0.0):          # the same line at the size that makes it exactly this wide
    lo, hi = 10, 900
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if line(s, font(name, mid), track).width <= width: lo = mid
        else: hi = mid
    m = line(s, font(name, lo), track); return m.resize((width, round(m.height * width / m.width)), Image.LANCZOS)
def grad(size, top, bot):
    a = np.linspace(0, 1, size[1])[:, None, None]; g = (np.array(top) * (1 - a) + np.array(bot) * a).astype(np.uint8); return Image.fromarray(np.repeat(g, size[0], 1), 'RGB')
def put(im, m, xy, cols, shadow=(0, 8, 20, 190), glow=None, keep=None):          # a text mask onto the picture: shadow, optional glow, letters; 'keep' is where the picture stays in front
    x, y = int(xy[0]), int(xy[1]); L = Image.new('L', im.size, 0); L.paste(m, (x, y)); base = im.copy()
    if shadow: dx, dy, bl, al = shadow; im.paste(Image.new('RGB', im.size, (0, 2, 8)), (0, 0), ImageChops.offset(L, dx, dy).filter(ImageFilter.GaussianBlur(bl)).point(lambda v: v * al // 255))
    if glow: col, bl, al = glow; im.paste(Image.new('RGB', im.size, col), (0, 0), L.filter(ImageFilter.GaussianBlur(bl)).point(lambda v: min(255, v * al // 255)))
    im.paste(grad(m.size, *cols), (x, y), m)
    if keep is not None:          # the phone throws a soft shadow on the letters it stands in front of, then goes back on top
        sh = ImageChops.multiply(ImageChops.offset(keep, -6 if SIDE else 6, 8).filter(ImageFilter.GaussianBlur(16)), L).point(lambda v: v * 150 // 255); im.paste(Image.new('RGB', im.size, (0, 2, 8)), (0, 0), sh); im.paste(base, (0, 0), keep)
    return x, y, x + m.width, y + m.height

mode, src, n, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]; ex = [float(v) for v in sys.argv[5:8]]; still = Image.open('%s/TH_%04d.jpg' % (src, n)).convert('RGB'); hull = outline(n, *still.size)
if mode == 'hull':
    a = cv2.cvtColor(np.asarray(still), cv2.COLOR_RGB2BGR); cv2.polylines(a, [hull.astype(np.int32)], True, (0, 255, 0), 1, cv2.LINE_AA); cv2.imwrite(out, a, [1, 92]); sys.exit()
right = VAR[n][5] > 0; SIDE = right; BW = int(sys.argv[8]) if len(sys.argv) > 8 else 470; MX = 62; SWAP = len(sys.argv) > 9 and sys.argv[9] == 'swap'          # the words' block: its width and the edge margin; the phone at the other side
pw = ex[0] if len(ex) > 0 else 730; pcx = ex[1] if len(ex) > 1 else (W - 46 - pw / 2 if right else 46 + pw / 2); pcy = ex[2] if len(ex) > 2 else 338
x0, y0 = hull.min(0); x1, y1 = hull.max(0); k = pw / (x1 - x0); ox = (x0 + x1) / 2 * k - pcx; oy = (y0 + y1) / 2 * k - pcy; ox = min(max(ox, 0), still.width * k - W); oy = min(max(oy, 0), still.height * k - H)
im = still.resize((round(still.width * k), round(still.height * k)), Image.LANCZOS).crop((round(ox), round(oy), round(ox) + W, round(oy) + H)); print('zoom %.3f  cut from %d,%d' % (k, ox, oy))
S = 4; mk = np.zeros((H * S, W * S), np.uint8); cv2.fillPoly(mk, [np.round((hull * k - [round(ox), round(oy)]) * S).astype(np.int32)], 255); keep = Image.fromarray(cv2.resize(mk, (W, H), interpolation=cv2.INTER_AREA))
# the words' side goes to near black so that the words carry; the phone itself is left as it is
xx = np.linspace(0, 1, W)[None, :]; xx = xx if right else 1 - xx; a = (np.clip(1 - xx / .56, 0, 1) ** 1.5 * .78)[..., None] * np.ones((H, 1, 1)); a *= 1 - np.asarray(keep, np.float32)[..., None] / 255
im = Image.fromarray((np.asarray(im, np.float32) * (1 - a) + np.array([2, 4, 11]) * a).clip(0, 255).astype(np.uint8))
bx = MX if right else W - MX - BW
big, mid, sub, lab = (('120', 'FPS', 'ON AN iPHONE', 'REAL GAMEPLAY') if mode == 'main' else ('HAND', 'CAM', 'SEE IT RUNNING LIVE', 'REAL GAMEPLAY'))
m1 = fit(big, 'Black', BW, -.03); m2 = fit(mid, 'Black', BW, -.02); m3 = fit(sub, 'ExtraBold', BW, .01); ml = line(lab, font('Bold', 26), .17); g1, g2, g3 = 26, 30, 44
tot = ml.height + g3 + m1.height + g1 + m2.height + g2 + m3.height; y = (H - tot) // 2 - 4
ImageDraw.Draw(im).rectangle((bx, y + ml.height // 2 - 3, bx + 50, y + ml.height // 2 + 2), fill=YEL[0]); put(im, ml, (bx + 68, y), ((210, 222, 240), (210, 222, 240)), shadow=(0, 3, 8, 200)); y += ml.height + g3
b = put(im, m1, (bx, y), YEL if SWAP else WHT, keep=keep); y = b[3] + g1; b = put(im, m2, (bx, y), WHT if SWAP else YEL, keep=keep); y = b[3] + g2; put(im, m3, (bx, y), ((255, 255, 255), (255, 255, 255)), shadow=(0, 5, 14, 210), keep=keep)
im.save(out, quality=95, subsampling=0); print(out, im.size, 'words', bx, bx + BW, 'phone', round(pcx - pw / 2), round(pcx + pw / 2))
