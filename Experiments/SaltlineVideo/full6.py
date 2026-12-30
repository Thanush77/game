# The film, cut 6 (30 December, night). Andrew: the pictures are good; the words were not. So: the IDEA first (do the heavy work before you press play),
# then "we built that idea into an app", then the two limits it removes (the processor, the storage) with their proof, the game, what comes next.
# No "secret". A new voice (voice2) and new music (Nightfall, Scott Buckley, CC BY 4.0). Every 3D scene plays at its own speed.
#   python3 full6.py times | part OUT A B | look T T ...   (the sheet: /tmp/full6.jpg)
import glob, json, math, sys, os
from film import *
EX = '/home/claude/w/ex/f/'; VX = '/home/claude/w/voice/pick6.json'
DUR = json.load(open(VX)) if os.path.exists(VX) else {}
# Nightfall: beats every 0.75 s, bars of 3 s from 10.35 s of the piece. Its last full blow before the quiet part: 82.35; the bass comes in at 130.35; its
# last chord: 250.35. The film's second = the piece's - D, so: the name lights up on 82.35, the game's cinema starts on 130.35; at SPL the piece jumps to
# its last bar (32 bars later, the same place in its round), and its last chord opens the end card.
TC = 75.75; D = 130.35 - TC; SPL = TC + 21.0; SPLTO = 247.35; END = 108.5
FRN = dict(X1=111, X2=132, X3=246, X4=270, X5=216, X6=192, X7=120, X9=138, X10=180, X11=165, X12=246, X13=138, X14=225, CA=91, CB=46, CC=113, CD=46)
CINE = json.load(open('cine5.json')) if os.path.exists('cine5.json') else [['CC', 0], ['CB', 0], ['CD', 0], ['CA', 0]]       # the cinema shots and the frame each starts at
SEG = [
 ('X9', 0.0, 'seq', 'X9', {}), ('X10', 3.5, 'seq', 'X10', {}), ('X1', 9.5, 'seq', 'X1', {}), ('X2', 13.2, 'seq', 'X2', {}), ('X3', 17.6, 'seq', 'X3', {}),
 ('X7', 25.75, 'seq', 'X7', {}), ('X14', 30.0, 'seq', 'X14', {}), ('two', 37.5, 'black', None, {}),
 ('X13', 43.5, 'seq', 'X13', {}), ('X5', 48.0, 'seq', 'X5', {}), ('X6', 54.75, 'seq', 'X6', {}), ('X4', 61.5, 'seq', 'X4', {}), ('X11', 70.5, 'seq', 'X11', {}),
 ('c1', TC, 'cine', CINE[0][0], dict(f0=CINE[0][1])), ('c2', TC + 3.75, 'cine', CINE[1][0], dict(f0=CINE[1][1])), ('c3', TC + 5.25, 'cine', CINE[2][0], dict(f0=CINE[2][1])), ('c4', TC + 6.75, 'cine', CINE[3][0], dict(f0=CINE[3][1])),
 ('real', TC + 9.5, 'clip', 't5', dict(k0=300, ramp=.6, z=(1.0, 1.05))),
 ('X12', TC + 12.5, 'seq', 'X12', {}), ('ask', TC + 20.7, 'black', None, {}), ('end', TC + 24.0, 'end', None, {}),
]
SEG = [(n, a, SEG[i + 1][1] if i + 1 < len(SEG) else END, k, s, o) for i, (n, a, k, s, o) in enumerate(SEG)]
AT = {n: a for n, a, b, k, s, o in SEG}
BLU = (140, 192, 255); WH = (255, 255, 255); WARM = (255, 150, 95)
# what is said: line, second, the words below the picture (None: none), the word in blue
VO = [
 ('a1', 0.2, 'What if I told you this game is running on a phone?', 'phone?'),
 ('a2b', 4.95, 'AAA-level graphics. A smooth 120 frames per second.', 'AAA-level'),
 ('b1', 9.8, 'Phones were never built for games like this.', 'never'), ('b2', 13.4, 'They overheat.', None), ('b3', 14.55, 'Frame rates collapse.', None), ('b4', 16.05, 'And the game falls apart.', None),
 ('i1', 17.95, 'So we started with a different idea.', 'idea.'), ('i2', 20.4, 'Do the heavy work before you press play.', 'before'), ('i3', 23.0, 'Then all your phone has to do is play.', 'play.'),
 ('g1', 25.9, 'We built that idea into an app.', None), ('g2', 27.95, 'We call it HALLOW.', 'HALLOW.'),
 ('h1', 30.25, None, None), ('a5', 33.3, None, None),
 ('m1', 37.65, None, None), ('m2', 40.7, None, None),
 ('n1', 43.9, 'No console. No gaming PC. No cloud.', None),
 ('d2', 48.3, 'The conventional way takes around half of the phone\'s graphics power.', 'half'), ('d3', 52.3, 'HALLOW takes less than a quarter.', 'quarter.'),
 ('e1', 54.95, 'Around 120 frames per second, for twenty minutes straight.', '120'), ('f6', 58.9, 'And the phone cooled down as it played.', 'cooled'),
 ('s1', 62.2, 'Your games will live in your own private space, and arrive as you play.', 'private'), ('s2', 66.6, 'So storage is never the limit.', 'never'),
 ('p1', 70.75, 'The proof is SALTLINE.', 'SALTLINE.'), ('p2b', 72.5, 'Our own game, with modern AAA-level graphics.', 'AAA-level'),
 ('r1', TC + 9.55, 'This is real gameplay, recorded on an iPhone.', 'real'),
 ('x12a', TC + 12.75, 'Next: a vast open-world city, and an epic action adventure.', None), ('x3', TC + 17.15, 'Both with the breathtaking visuals of modern AAA games.', 'AAA'),
 ('j1', TC + 21.45, None, None), ('k1', TC + 24.45, None, None), ('k2', TC + 25.75, None, None), ('k3', TC + 30.35, None, None),
]
if len(sys.argv) > 1 and sys.argv[1] == 'times':
    print(json.dumps(dict(end=END, at=AT, seg=[(n, a, b, k) for n, a, b, k, s, o in SEG], vo=[(l, t) for l, t, _, _ in VO], D=D, TC=TC, SPL=SPL, SPLTO=SPLTO))); sys.exit()

# ---------------------------------------------------------------- letters
def blend(f, im, x, y, k=1.0):          # im: BGR + alpha
    x, y = int(round(x)), int(round(y)); h, w = im.shape[:2]; x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + w), min(H, y + h)
    if k <= 0 or x1 <= x0 or y1 <= y0: return f
    s = im[y0 - y:y1 - y, x0 - x:x1 - x]; a = s[..., 3:4].astype(np.float32) * (k / 255); p = f[y0:y1, x0:x1].astype(np.float32); f[y0:y1, x0:x1] = (p * (1 - a) + s[..., :3] * a).astype(np.uint8); return f
def words(parts, fn, size, track=0, shadow=1.0):       # [(text, colour), ...] on one line, as BGR + alpha with its width and margin
    fo = font(fn, size); d = ImageDraw.Draw(Image.new('RGBA', (8, 8))); ws = [[d.textlength(c, font=fo) + track for c in t] for t, _ in parts]; w = int(sum(sum(x) for x in ws)) + 2; pad = int(size * .45) + 6
    im = Image.new('RGBA', (w + 2 * pad, int(size * 1.22) + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = pad
    for (t, col), cw in zip(parts, ws):
        for c, a in zip(t, cw): d.text((x, pad), c, font=fo, fill=col + (255,)); x += a
    a = np.array(im); A = a[..., 3].astype(np.float32); s = np.clip(cv2.GaussianBlur(a[..., 3], (0, 0), max(2, size * .12)).astype(np.float32) * 1.5 * shadow, 0, 190); o = np.maximum(A, s); rgb = a[..., :3].astype(np.float32) * (A / np.maximum(o, 1))[..., None]
    return np.dstack([rgb[..., ::-1], o]).astype(np.uint8), w, pad
line = lambda txt, fn, size, col=WH, track=0, shadow=1.0: words([(txt, col)], fn, size, track, shadow)
def put(f, L, x, y, k=1.0, mid=False): im, w, pad = L; return blend(f, im, (x - w / 2 if mid else x) - pad, y - pad, k)
def cap(t, acc, size=50):          # the spoken line: one or two rows, the one word in blue
    fo = font('InterDisplay-SemiBold', size); d = ImageDraw.Draw(Image.new('RGBA', (8, 8))); ws = t.split(' '); rows = [ws]
    if d.textlength(t, font=fo) > 1380: k = min(range(1, len(ws)), key=lambda k: abs(d.textlength(' '.join(ws[:k]), font=fo) - d.textlength(' '.join(ws[k:]), font=fo))); rows = [ws[:k], ws[k:]]
    out = []
    for r in rows:
        p = []
        for i, w_ in enumerate(r): p.append((w_ + (' ' if i < len(r) - 1 else ''), BLU if acc and w_ == acc else WH))
        out.append(words(p, 'InterDisplay-SemiBold', size))
    return out
yy_, xx_ = np.mgrid[0:H, 0:W].astype(np.float32); BG = (np.clip(1 - np.hypot((xx_ - W / 2) / W, (yy_ - H * .55) / H) * 1.9, 0, 1)[..., None] ** 2 * np.array([46, 22, 9], np.float32)).astype(np.uint8)
SHADE = np.clip((yy_ - 790) / 290, 0, 1)[..., None] ** 1.5 * .62            # a soft darkness under the spoken lines
TX = []
for i, (l, t, w, c) in enumerate(VO):
    if not w: continue
    nx = VO[i + 1][1] if i + 1 < len(VO) else END; sb = next(b for n, a, b, k, s_, o in SEG if a <= max(t, 0) < b); e = t + DUR.get(l, 2.2); TX.append((t - .05, min(e + .4, nx - .06, max(sb - .04, e + .1)), cap(w, c)))
def big(text, size, t0, t1, cy=540, stag=.06, col=WH, acc=None, fn='InterDisplay-Bold'):       # a few large words, each arriving softly after the one before
    fo = font(fn, size); d = ImageDraw.Draw(Image.new('RGBA', (8, 8))); sp = d.textlength(' ', font=fo); rows = text.split('|'); lh = int(size * 1.12); y = cy - lh * len(rows) / 2 - size * .08; S_ = []; k = 0
    for r in rows:
        x = (W - d.textlength(r, font=fo)) / 2
        for w_ in r.split(' '): L = words([(w_, BLU if acc and w_ == acc else col)], fn, size); S_.append((L, x, y, t0 + k * stag)); x += L[1] - 2 + sp; k += 1
        y += lh
    def draw(f, t):
        if not t0 <= t < t1: return f
        out = min(1, (t1 - t) / .25)
        for L, x, y_, ti in S_: u = ease((t - ti) / .45); put(f, L, x, y_ + 26 * (1 - u), u * out)
        return f
    return draw
VT = {l: t for l, t, _, _ in VO}; TWO = big('Two limits,|removed.', 150, AT['two'] + .25, VT['m2'] - .15, cy=520, stag=.16, acc='removed.'); TWOb = big('Your processor.|Your storage.', 138, VT['m2'], AT['X13'] - .02, cy=520, stag=.42)
ASK = big('So how does it|really work?', 118, AT['ask'] + .45, AT['end'] - .05, cy=530, stag=.11, acc='really')
P2 = big('Part 2', 210, AT['end'] + .02, END, cy=235, stag=.08); P2b = line('H O W   I T   W O R K S', 'InterDisplay-SemiBold', 44, BLU); SOON = line('C O M I N G   S O O N', 'InterDisplay-Medium', 26, (170, 180, 198))
LOGO = line('H A L L O W', 'InterDisplay-Bold', 60, WH); NAME = line('S A L T L I N E', 'InterDisplay-Bold', 96, WH); NAMEs = line('C I N E M A T I C', 'InterDisplay-SemiBold', 24, (214, 220, 232), 0, 0)
REC = line('REAL GAMEPLAY   ·   RECORDED ON AN iPHONE 17 PRO MAX', 'InterDisplay-SemiBold', 25, (214, 218, 226), 3, 0)
MEAS = line('Measured on an iPhone 17 Pro Max  ·  two 20-minute drives, same phone, same road', 'InterDisplay-Medium', 27, (176, 188, 210), 1)
HEATN = line('The phone\'s own heat level on that drive:  serious  →  fair', 'InterDisplay-Medium', 27, (176, 188, 210), 1); NX = line('C O M I N G   T O   H A L L O W', 'InterDisplay-SemiBold', 32, (190, 215, 255))
PRIV = line('Your own private space', 'InterDisplay-SemiBold', 38, (150, 200, 255)); UIN = line('The game\'s own screens', 'InterDisplay-Medium', 25, (160, 172, 195), 1)
def tag(k, h, t):          # a scene's small heading, upper left: a number (or none), a word above, its name
    a_ = words([(k or ' ', BLU)], 'InterDisplay-Bold', 92); b_ = line(h, 'InterDisplay-SemiBold', 20, (150, 175, 215)); c_ = line(t, 'InterDisplay-SemiBold', 38, WH); return a_, b_, c_, bool(k)
TG = [(AT[n] + .2, AT[n] + 3.6, tag(k, h, t)) for n, k, h, t in (('X3', '', 'T H E   I D E A', 'Ready before you press play'), ('X13', '1', 'L I M I T   R E M O V E D', 'Your processor'), ('X5', '', 'M E A S U R E D', 'Under a quarter of the chip'), ('X6', '', 'M E A S U R E D', 'About 120 fps, for 20 minutes'), ('X4', '2', 'L I M I T   R E M O V E D', 'Your storage  ·  coming'))]
STEP = [(AT['X14'] + a, AT['X14'] + b, words([(k, BLU)], 'InterDisplay-Bold', 84), line(t, 'InterDisplay-SemiBold', 54, WH)) for a, b, k, t in ((.25, 1.5, '1', 'Open HALLOW'), (1.62, 3.3, '2', 'Choose your game'), (4.3, 7.45, '3', 'Play'))]
TILES = [('1', 'Ready before you press play', 'the heavy work is done first'), ('2', 'No extra hardware', 'no console, no gaming PC, no cloud'), ('3', 'Under a quarter of the chip', '21–23 %, against 44–60 % the normal way'),
         ('4', 'About 120 frames a second', 'for 20 minutes; the phone cooled down'), ('5', 'Your own private space', 'storage is never the limit  ·  coming'), ('6', 'AAA-level graphics', 'SALTLINE today  ·  bigger worlds next')]
TL = [(words([(k, BLU)], 'InterDisplay-Bold', 46), line(a, 'InterDisplay-SemiBold', 30, WH, 0, 0), line(b, 'InterDisplay-Medium', 21, (160, 172, 195), 0, 0)) for k, a, b in TILES]
CRED = [line(x, 'Inter-Medium', 19, (120, 128, 142), 0, 0) for x in json.load(open('credits6.json'))] if os.path.exists('credits6.json') else []
def endcard(q):
    f = BG.copy(); P2(f, AT['end'] + q); put(f, P2b, 960, 372, ease((q - .55) / .4), True); put(f, SOON, 960, 446, ease((q - 1.0) / .5) * .9, True)
    for i, (k, a, b) in enumerate(TL):          # the six things, three to a row
        u = ease((q - 2.3 - i * .11) / .5); x = 150 + (i % 3) * 560; y = 560 + (i // 3) * 150 + 18 * (1 - u)
        if u > 0: put(f, k, x, y, u); put(f, a, x + 62, y + 4, u); put(f, b, x + 62, y + 48, u * .95)
    put(f, LOGO, 960, 884, ease((q - 3.2) / .6), True)
    for i, c in enumerate(CRED): put(f, c, 960, 984 + i * 30, ease((q - 3.8) / .6) * .9, True)
    return (f * (1 - ease((q - (END - AT['end']) + .55) / .5))).astype(np.uint8)

# ---------------------------------------------------------------- pictures
class Seq:
    def __init__(s, name): s.d = {int(x[-8:-4]): x for x in glob.glob(EX + name + '_*.jpg')}; s.k = -1; s.im = None; s.n = FRN[name]; s.name = name
    def at(s, k):
        if not s.d: b = np.full((900, 1600, 3), 24, np.uint8); cv2.putText(b, s.name + ' (still to come)', (500, 450), 0, 2, (90, 90, 90), 3); return b
        k = max(0, min(int(k), s.n - 1))
        while k not in s.d and k > 0: k -= 1
        if k not in s.d: k = min(s.d)
        if k != s.k: s.im = cv2.imread(s.d[k]); s.k = k
        return s.im
full = lambda im: cv2.resize(im, (W, H), interpolation=cv2.INTER_LANCZOS4)
def bloom(f, k=.42): g = f.astype(np.float32); b = cv2.GaussianBlur(cv2.resize(np.maximum(0, g - 150), (480, 270), interpolation=cv2.INTER_AREA), (0, 0), 9); return np.clip(g + cv2.resize(b, (W, H)) * k, 0, 255).astype(np.uint8)
def wide(im, z=1.0):        # a 2.39:1 picture between two dark bars
    h, w = im.shape[:2]; s = W / w * z; b = np.zeros((H, W, 3), np.uint8); b[138:942] = cv2.warpAffine(im, np.float32([[s, 0, W / 2 - w / 2 * s], [0, s, 402 - h / 2 * s]]), (W, 804), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE); return b
def clipframe(q, d, c, o):
    r = o.get('ramp', 1.2); tau = .18; k = o.get('k0', 0) + 60 * (q + r * tau * (1 - math.exp(-q / tau))); z0, z1 = o.get('z', (1.0, 1.035)); u = q / max(d, .01)
    return grade(frame(c.at(min(int(k), c.n - 1)), z0 + (z1 - z0) * u, o.get('cx', .5), o.get('cy', .5), True), 1.0, o.get('dark', 1.0))
def picture(t, cl={}):
    n, a, b, kind, src, o = next((x for x in SEG if x[1] <= t < x[2]), SEG[-1]); q = t - a; d = b - a
    if cl.get('name') != n: cl.clear(); cl['name'] = n; cl['c'] = Clip(src) if kind == 'clip' else Seq(src) if kind in ('seq', 'cine') else None
    c = cl['c']
    if kind == 'clip': return clipframe(q, d, c, o), n, kind, q, d
    if kind == 'cine': return wide(c.at(o.get('f0', 0) + q * 30 + 1e-6), 1.0 + .02 * q / d), n, kind, q, d
    if kind == 'seq':
        sp = o['d'] / d if 'd' in o else o.get('sp', 1.0); f = full(c.at(o.get('f0', 0) + q * sp * 30 + 1e-6))
        if src == 'X11': f = bloom(f)
        return f, n, kind, q, d
    if kind == 'end': return endcard(q), n, kind, q, d
    return BG.copy(), n, kind, q, d
def at(t):
    f, n, kind, q, d = picture(t)
    # the glass breaks: one white moment, the picture shaken
    u = t - (AT['X10'] + 1.0)
    if 0 <= u < .5:
        e = math.exp(-u * 9); f = cv2.warpAffine(f, np.float32([[1, 0, 9 * e * math.sin(u * 61)], [0, 1, 9 * e * math.cos(u * 53)]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if u < .1: f = np.clip(f.astype(np.float32) + 150 * (1 - u / .1), 0, 255).astype(np.uint8)
    if n == 'X9': f = (f * ease((q + .02) / .3)).astype(np.uint8)
    if kind == 'cine':
        put(f, NAMEs, 64, 58, .85)
        if n == 'c1': k = ease((q - .5) / .7) * (1 - ease((q - d + .7) / .5)); put(f, NAME, 960, 420, k, True)
    if kind == 'clip': put(f, REC, 64, 54, .92); cv2.circle(f, (42, 70), 8, (60, 60, 235), -1, cv2.LINE_AA)
    if n == 'X6': put(f, MEAS, 960, 42, ease((q - .6) / .5) * (1 - ease((q - 4.2) / .3)) * .9, True); put(f, HEATN, 960, 42, ease((q - 4.6) / .4) * .9, True)
    if n == 'X12': put(f, NX, 64, 54, ease((q - .5) / .4) * .95)
    if n == 'X14': put(f, UIN, 960, 54, ease((q - 1.7) / .4) * (1 - ease((q - 4.3) / .3)) * .85, True)
    if n == 'X4' and q > 4.0: put(f, PRIV, 1330, 104, ease((q - 4.0) / .3), True)
    if n == 'two': TWO(f, t); TWOb(f, t)
    if n == 'ask': ASK(f, t)
    for a_, b_, (k_, h_, t_, num) in TG:
        if a_ <= t < b_:
            k = ease((t - a_) / .35) * (1 - ease((t - b_ + .3) / .3)); x = 64 - 30 * (1 - ease((t - a_) / .4)); x2 = x + k_[1] + 26 if num else x
            if num: put(f, k_, x, 52, k)
            put(f, h_, x2, 62, k * .9); put(f, t_, x2, 94, k)
    for a_, b_, k_, t_ in STEP:
        if a_ <= t < b_: k = ease((t - a_) / .3) * (1 - ease((t - b_ + .22) / .22)); w = k_[1] + 30 + t_[1]; x = 960 - w / 2; y = 896 + 22 * (1 - ease((t - a_) / .35)); put(f, k_, x, y, k); put(f, t_, x + k_[1] + 30, y + 22, k)
    on = [e for e in TX if e[0] <= t < e[1]]
    if on and n != 'end':
        a_, b_, rows = on[0]; k = ease((t - a_) / .22) * min(1, (b_ - t) / .15); f = (f * (1 - SHADE * k)).astype(np.uint8); y = 1012 - 64 * len(rows) + 14 * (1 - ease((t - a_) / .3))
        for r in rows: put(f, r, 960, y, k, True); y += 64
    return f
if __name__ == '__main__':
    if len(sys.argv) == 5 and sys.argv[1] == 'part':
        o = Out(sys.argv[2])
        for k in range(int(round(float(sys.argv[3]) * FPS)), int(round(float(sys.argv[4]) * FPS))): o.put(at(k / FPS))
        o.end()
    elif sys.argv[1] == 'look':
        r = [cv2.resize(at(float(x)), (640, 360), interpolation=cv2.INTER_AREA) for x in sys.argv[2:]]; [cv2.putText(x, s, (8, 352), 0, .5, (0, 255, 255), 1) for x, s in zip(r, sys.argv[2:])]; r += [r[0] * 0] * (-len(r) % 4); cv2.imwrite('/tmp/full6.jpg', np.vstack([np.hstack(r[k:k + 4]) for k in range(0, len(r), 4)]))
