# The film, made again from zero (30 December, evening): a hook, the game cut on the music's bars, why it should be impossible,
# the invention, the proof, the break-out, what comes next, and a question left open.
#   python3 full4.py times            the plan as JSON (for the sound, mix4.py)
#   python3 full4.py part OUT A B     seconds A to B as a film file
#   python3 full4.py look T T T ...   those moments on one sheet, /tmp/full4.jpg
import glob, json, math, sys, os
from film import *
EX = '/home/claude/w/ex/f/'; VX = '/home/claude/w/voice/pick.json'
DUR = json.load(open(VX)) if os.path.exists(VX) else {}
P = .353 * 8; LB = 18.60                     # Legionnaire: a bar, and the film second of its first one
B = lambda k: LB + P * k
D = 10.91                                    # Titan: film second = its own second - D (its bars: every 3 s from 40.66, so on the film 29.75 + 3 n)
END = 152.6
FRN = dict(X1=111, X2=132, X3=246, X4=270, X5=216, X6=192, X7=120, X9=138, X10=180, X11=165, X12=246, X13=138)

# ---------------------------------------------------------------- what is seen: name, start, kind, source, options
SEG = [
 ('tease', 0.0, 'seq', 'X10', dict(f0=24, sp=1.0)), ('k0', 1.15, 'black', None, {}),
 ('hA', 2.0, 'clip', 't5', dict(k0=40, z=(1.0, 1.08), ramp=0)), ('hB', 6.2, 'clip', 't1', dict(k0=200)), ('hC', 7.6, 'clip', 'turn', dict(k0=120)), ('hD', 8.9, 'clip', 't7', dict(k0=60)),
 ('X9', 11.0, 'seq', 'X9', {}), ('k1', 15.6, 'black', None, {}),
 # the game, on the bars
 ('g0', B(0), 'clip', 't9', dict(k0=30, ramp=1.6)), ('g1', B(1), 'clip', 'side', dict(k0=20)), ('g2', B(1.5), 'clip', 'driver', {}), ('g3', B(2), 'clip', 'tyre', {}),
 ('g4', B(2.5), 'clip', 't2', dict(k0=40)), ('g5', B(3), 'clip', 'front', dict(k0=60)), ('g6', B(3.5), 'clip', 'lights', dict(k0=40, z=(1.0, 1.22), cy=.66)),
 ('g7', B(4), 'clip', 'turn', dict(k0=40, ramp=.6, dark=.82)),
 ('g8', B(5), 'clip', 'q5', {}), ('g9', B(5.25), 'clip', 'q1', {}), ('g10', B(5.5), 'clip', 't8', dict(k0=60)), ('g11', B(5.75), 'clip', 'q6', {}),
 ('g12', B(6), 'clip', 'q3', {}), ('g13', B(6.25), 'clip', 't7', dict(k0=250)), ('g14', B(6.5), 'clip', 'q8', {}), ('g15', B(6.75), 'clip', 't6', dict(k0=200)),
 ('g16', B(7), 'clip', 't5', dict(k0=300, ramp=.8, z=(1.0, 1.06))), ('g17', B(8), 'clip', 't1', dict(k0=330, ramp=.8, z=(1.06, 1.0))),
 ('k2', B(9), 'black', None, {}),
 # why it should be impossible; the invention
 ('X1', 47.0, 'seq', 'X1', dict(d=3.7)), ('X2', 50.75, 'seq', 'X2', dict(d=4.4)), ('rules', 55.25, 'clip', 'road', dict(k0=10, ramp=0, dark=.55, z=(1.0, 1.05))),
 ('X7', 57.5, 'seq', 'X7', dict(d=4.0)), ('X3', 62.0, 'seq', 'X3', dict(d=8.2)), ('how', 69.5, 'clip', 't6', dict(k0=300, ramp=0, dark=.42, z=(1.0, 1.06))),
 # the proof
 ('trust', 72.5, 'clip', 't8', dict(k0=120, ramp=0, dark=.5, z=(1.05, 1.0))), ('X5', 75.5, 'seq', 'X5', dict(d=7.2)), ('X6', 82.25, 'seq', 'X6', dict(d=6.4)), ('heat', 88.25, 'heat', None, {}),
 ('X11', 93.5, 'seq', 'X11', dict(d=5.5)), ('X4', 98.75, 'seq', 'X4', dict(d=9.0)),
 ('crazy', 105.5, 'clip', 't2', dict(k0=150, ramp=0, dark=.5, z=(1.0, 1.07))), ('X13', 110.0, 'seq', 'X13', dict(d=4.6)),
 ('never', 114.5, 'clip', 'turn', dict(k0=0, ramp=0, dark=.36, z=(1.0, 1.05))),
 # the break-out, what comes next, the open question
 ('X10', 117.99, 'seq', 'X10', {}), ('first', 123.99, 'clip', 'side', dict(k0=60, ramp=.8, dark=.86, z=(1.0, 1.06))), ('next', 127.5, 'black', None, {}),
 ('X12', 131.75, 'seq', 'X12', {}), ('ask', 139.95, 'clip', 't9', dict(k0=280, ramp=0, dark=.42, z=(1.0, 1.07))), ('end', 143.75, 'end', None, {}),
]
SEG = [(n, a, SEG[i + 1][1] if i + 1 < len(SEG) else END, k, s, o) for i, (n, a, k, s, o) in enumerate(SEG)]
AT = {n: a for n, a, b, k, s, o in SEG}

# ---------------------------------------------------------------- what is said: line, second, the words on the picture (None: none), the word in colour, how ('c' below, 's' large in the middle)
YE = (255, 205, 70); BL = (95, 178, 255); HOT = (255, 120, 50)
VO = [
 ('x0', 2.3, 'WHAT IF I TOLD YOU… THIS GAME IS RUNNING ON A PHONE?', 'PHONE?', 'c'),
 ('x1', 6.25, 'NOT A GAMING PC.', None, 's'), ('x2', 7.7, 'NOT A CONSOLE.', None, 's'), ('x3', 9.0, 'NOT STREAMED|FROM THE CLOUD.', None, 's'),
 ('x4', 13.0, 'ONE iPHONE. THAT\'S IT.', 'iPHONE.', 's'), ('q1', 15.8, 'SOUNDS FAKE, RIGHT?', 'FAKE,', 's'), ('q5', 17.5, 'WATCH THIS.', None, 's'),
 ('y1', 18.95, 'THIS IS SALTLINE', 'SALTLINE', 'c'), ('y2', 21.6, 'A GAME WE BUILT OURSELVES, TO PROVE ONE THING', 'ONE', 'c'),
 ('r1', 32.9, None, None, 'c'), ('y3', 38.6, 'EVERY SECOND OF THIS GAMEPLAY WAS RECORDED ON AN iPHONE', 'iPHONE', 'c'),
 ('y5', 44.3, 'HERE\'S WHY THAT SHOULD BE|IMPOSSIBLE.', 'IMPOSSIBLE.', 's'),
 ('c1', 47.3, 'EVERY BIG GAME DOES THIS TO YOUR PHONE', None, 'c'), ('c2', 51.1, 'IT BURNS.', 'BURNS.', 'c'), ('c3', 52.35, 'IT STUTTERS.', 'STUTTERS.', 'c'), ('c4', 53.7, 'IT GIVES UP.', 'UP.', 'c'),
 ('m1', 55.45, 'SO WE CHANGED|THE RULES.', 'RULES.', 's'), ('g1', 57.8, None, None, 'c'), ('g2', 59.25, 'A WHOLE CONSOLE. MADE OF SOFTWARE. FOR YOUR iPHONE.', 'SOFTWARE.', 'c'),
 ('q2', 62.15, 'WHAT IF YOUR PHONE NEVER DID THE HARD WORK?', 'NEVER', 'c'), ('m2', 64.75, 'READY BEFORE YOU PRESS PLAY', 'READY', 'c'), ('m3', 67.75, 'YOUR PHONE JUST PLAYS', 'PLAYS', 'c'),
 ('y6', 69.7, 'THAT\'S OUR SECRET. FOR NOW.', 'SECRET.', 'c'), ('y7', 72.7, 'DON\'T TRUST ME.|TRUST THE NUMBERS.', 'NUMBERS.', 's'),
 ('d1', 75.55, 'SAME PHONE. SAME ROAD.', None, 'c'), ('d2', 77.3, None, None, 'c'), ('d3', 79.75, None, None, 'c'),
 ('e1', 82.5, '20 MINUTES STRAIGHT', '20', 'c'), ('e2', 84.4, 'ABOUT 120 FRAMES, EVERY SECOND', '120', 'c'),
 ('f5', 88.4, None, None, 'c'), ('f6', 90.85, None, None, 'c'),
 ('w1', 95.6, 'A WHOLE WORLD, INSIDE YOUR PHONE', 'WORLD,', 'c'), ('s1', 98.95, 'AND STORAGE?', None, 'c'), ('s2', 100.2, 'YOUR GAMES WILL LIVE IN YOUR OWN PRIVATE SPACE AND FLOW IN AS YOU PLAY', 'PRIVATE', 'c'),
 ('q3', 105.65, 'BUT HERE\'S THE|CRAZY PART.', 'CRAZY', 's'), ('q4', 107.35, 'WHAT IF I TOLD YOU: YOU DON\'T NEED A CONSOLE?', 'CONSOLE?', 'c'),
 ('b1', 110.1, 'NO CONSOLE. NO PC. NO CLOUD.', None, 'c'), ('b2', 112.9, 'JUST THE CHIP IN YOUR POCKET', 'POCKET', 'c'),
 ('w2', 115.25, 'GAMES THIS BIG WERE|NEVER MADE FOR A PHONE.', 'NEVER', 's'), ('w3', 118.1, 'UNTIL NOW.', 'NOW.', 'c'),
 ('h2', 124.4, 'AND SALTLINE IS ONLY THE FIRST', 'FIRST', 'c'), ('n3', 127.7, 'NEXT:|THE BIG ONES.', 'BIG', 's'),
 ('n4', 132.05, 'A GIANT OPEN WORLD', 'OPEN', 'c'), ('n5', 135.6, 'AN EPIC ACTION ADVENTURE', 'EPIC', 'c'), ('n8', 137.75, 'BUILT FOR THE PHONE IN YOUR HAND', 'PHONE', 'c'),
 ('j1', 140.25, 'SO HOW DOES IT|REALLY WORK?', 'WORK?', 's'), ('k2', 144.25, None, None, 'c'), ('z1', 145.7, None, None, 'c'), ('y9', 148.75, None, None, 'c'),
]
# hits: the picture jumps, flashes, its colours part for a moment (second, jump in px, flash 0..1, zoom)
FX = [(0.2, 16, .8, .05), (6.2, 6, .25, .04), (7.6, 6, .25, .04), (8.9, 6, .25, .04), (B(4), 12, .6, .06), (B(9), 8, .0, .0), (47.0, 5, .2, .03), (62.75, 4, .15, .02), (118.99, 9, .35, .0), (143.75, 12, .5, .05)]
FX += [(a, 0, .10 if abs((a - LB) / P - round((a - LB) / P)) < .01 else .0, .035) for n, a, b, k, s, o in SEG if n[0] == 'g' and n != 'g7']
if len(sys.argv) > 1 and sys.argv[1] == 'times':
    print(json.dumps(dict(end=END, at=AT, seg=[(n, a, b, k) for n, a, b, k, s, o in SEG], vo=[(l, t) for l, t, _, _, _ in VO], P=P, LB=LB, D=D))); sys.exit()

# ---------------------------------------------------------------- letters
def blend(f, im, x, y, k=1.0):          # im: BGR + alpha
    x, y = int(round(x)), int(round(y)); h, w = im.shape[:2]; x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + w), min(H, y + h)
    if k <= 0 or x1 <= x0 or y1 <= y0: return f
    s = im[y0 - y:y1 - y, x0 - x:x1 - x]; a = s[..., 3:4].astype(np.float32) * (k / 255); p = f[y0:y1, x0:x1].astype(np.float32); f[y0:y1, x0:x1] = (p * (1 - a) + s[..., :3] * a).astype(np.uint8); return f
def sprite(txt, size, col, fn='InterDisplay-Black', shadow=1.0):
    fo = font(fn, size); w = int(ImageDraw.Draw(Image.new('RGBA', (8, 8))).textlength(txt, font=fo)) + 2; pad = int(size * .4); im = Image.new('RGBA', (w + 2 * pad, int(size * 1.22) + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad, pad), txt, font=fo, fill=col + (255,)); a = np.array(im); A = a[..., 3].astype(np.float32)
    s = np.clip(cv2.GaussianBlur(a[..., 3], (0, 0), size * .10).astype(np.float32) * 1.7 * shadow, 0, 210); o = np.maximum(A, s); rgb = a[..., :3].astype(np.float32) * (A / np.maximum(o, 1))[..., None]
    return np.dstack([rgb[..., ::-1], o]).astype(np.uint8), w, pad
class Slam:      # a few big words in the middle, each landing a moment after the one before
    def __init__(s, t0, t1, text, size=150, acc=None, acol=YE, cy=540, stag=.075, fn='InterDisplay-Black'):
        lines = text.split('|'); fo = font(fn, size); d = ImageDraw.Draw(Image.new('RGBA', (8, 8))); sp = d.textlength(' ', font=fo); wd = max(d.textlength(l, font=fo) for l in lines)
        if wd > 1700: size = int(size * 1700 / wd); fo = font(fn, size); sp = d.textlength(' ', font=fo)
        s.t0, s.t1, s.W = t0, t1, []; lh = int(size * 1.10); y = cy - lh * len(lines) / 2 - size * .08; k = 0
        for l in lines:
            ws = l.split(' '); x = (W - d.textlength(l, font=fo)) / 2
            for w_ in ws: im, ww, pad = sprite(w_, size, acol if acc and w_ == acc else (255, 255, 255), fn); s.W.append((im, x - pad, y - pad, t0 + k * stag)); x += ww - 2 + sp; k += 1
            y += lh
    def draw(s, f, t):
        if not s.t0 <= t < s.t1: return f
        out = min(1, (s.t1 - t) / .09)
        for im, x, y, ti in s.W:
            u = (t - ti) / .13
            if u <= 0: continue
            if u >= 1: blend(f, im, x, y, out)
            else: z = 1 + .75 * (1 - u) ** 3; h, w = im.shape[:2]; g = cv2.resize(im, (int(w * z), int(h * z)), interpolation=cv2.INTER_LINEAR); blend(f, g, x - (g.shape[1] - w) / 2, y - (g.shape[0] - h) / 2, min(1, u * 2.2) * out)
        return f
def cap(t, c, sz=58, acol=YE):       # a line below, at most two rows
    fo = font('InterDisplay-Black', sz); d = ImageDraw.Draw(Image.new('RGBA', (8, 8))); ws = t.split(' '); ls = [ws]
    if d.textlength(t, font=fo) > 1500: k = min(range(1, len(ws)), key=lambda k: abs(d.textlength(' '.join(ws[:k]), font=fo) - d.textlength(' '.join(ws[k:]), font=fo))); ls = [ws[:k], ws[k:]]
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); y = 26; sp = d.textlength(' ', font=fo)
    for l in ls:
        x = (W - d.textlength(' '.join(l), font=fo)) / 2
        for w in l: d.text((x, y), w, font=fo, fill=acol if c and w == c else (255, 255, 255)); x += d.textlength(w, font=fo) + sp
        y += int(sz * 1.18)
    a = np.array(im)[:y + 30]; al = cv2.GaussianBlur(a[..., 3], (0, 0), 9).astype(np.float32); al2 = np.clip(al * 1.9, 0, 205); A = a[..., 3].astype(np.float32); o = np.maximum(A, al2); rgb = a[..., :3].astype(np.float32) * (A / np.maximum(o, 1))[..., None]; return np.dstack([rgb[..., ::-1], o]).astype(np.uint8)
def line(txt, fn, size, col=(255, 255, 255), track=0, shadow=1.0):       # one line, as BGR + alpha, with its width
    fo = font(fn, size); d = ImageDraw.Draw(Image.new('RGBA', (8, 8))); ws = [d.textlength(c, font=fo) + track for c in txt]; w = int(sum(ws)) + 2; pad = int(size * .4); im = Image.new('RGBA', (w + 2 * pad, int(size * 1.22) + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = pad
    for c, cw in zip(txt, ws): d.text((x, pad), c, font=fo, fill=col + (255,)); x += cw
    a = np.array(im); A = a[..., 3].astype(np.float32); s = np.clip(cv2.GaussianBlur(a[..., 3], (0, 0), max(2, size * .10)).astype(np.float32) * 1.7 * shadow, 0, 200); o = np.maximum(A, s); rgb = a[..., :3].astype(np.float32) * (A / np.maximum(o, 1))[..., None]
    return np.dstack([rgb[..., ::-1], o]).astype(np.uint8), w, pad
def put(f, L, x, y, k=1.0, mid=False): im, w, pad = L; return blend(f, im, (x - w / 2 if mid else x) - pad, y - pad, k)

VT = {l: t for l, t, _, _, _ in VO}; TX = []
for i, (l, t, w, c, how) in enumerate(VO):
    if not w: continue
    nx = VO[i + 1][1] if i + 1 < len(VO) else END; t1 = min(t + DUR.get(l, 2.2) / .97 + .35, nx - .05)
    if how == 's':
        seg = next(n for n, a, b, k, s_, o in SEG if a <= t < b); big = l in ('q1', 'q5', 'x1', 'x2', 'y5', 'n3'); t1 = min(max(t1, t + 1.0), [b for n, a, b, k, s_, o in SEG if n == seg][0] - .04) if l not in ('q1',) else t1
        TX.append(('s', Slam(t - .05, t1, w, 168 if big else 132, c, HOT if l == 'y5' else BL if l in ('n3', 'x4') else YE, cy=540 if [k for n, a, b, k, s_, o in SEG if n == seg][0] != 'clip' or seg in ('rules', 'trust', 'crazy', 'never', 'ask') else 345) if l != 'x4' else Slam(t - .05, t1, w, 118, c, BL, cy=178)))
    else: TX.append(('c', t - .05, t1, cap(w, c)))
# words that nobody says
TX += [('s', Slam(B(5) + .12, B(5) + .12 + .82, 'REAL LIGHT.', 150, None, cy=345)), ('s', Slam(B(5) + .97, B(5) + .97 + .82, 'REAL SHADOWS.', 150, None, cy=345)), ('s', Slam(B(5) + 1.82, B(6) - .04, 'REAL REFLECTIONS.', 150, None, cy=345)),
       ('s', Slam(B(6.25), B(6.75) - .03, '≈120 FPS', 230, '≈120', YE, cy=370)), ('s', Slam(B(6.75), B(7) - .03, 'ON A PHONE.', 190, None, cy=360)),
       ('s', Slam(69.65, 72.46, 'HOW?', 400, 'HOW?', YE, cy=470))]
TITLE = Slam(B(4), B(5) - .03, 'S A L T L I N E', 210, None, cy=385, stag=.035); SUB = line('OUR OWN GAME   ·   RUNNING ON AN iPHONE', 'InterDisplay-SemiBold', 40, (235, 240, 250), 4)
T2 = Slam(124.15, 127.46, 'S A L T L I N E', 150, None, cy=355, stag=.03); SUB2 = line('RUNNING ON HALLOW   ·   ON AN iPHONE', 'InterDisplay-SemiBold', 40, (190, 215, 255), 4)
REC = line('REAL GAMEPLAY   ·   RECORDED ON AN iPHONE 17 PRO MAX', 'InterDisplay-SemiBold', 25, (214, 218, 226), 3, shadow=0); ANI = line('ANIMATION', 'InterDisplay-SemiBold', 22, (150, 158, 172), 4, shadow=.6)
MEAS = line('Measured on an iPhone 17 Pro Max  ·  two 20-minute drives, same phone, same road', 'InterDisplay-SemiBold', 30, (190, 200, 220), 1)
NX = line('C O M I N G   T O   H A L L O W', 'InterDisplay-SemiBold', 34, (190, 215, 255))
def tag(k, t):          # a feature's number and name, upper left
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f1, f2, f3 = font('InterDisplay-Black', 104), font('InterDisplay-Bold', 40), font('InterDisplay-SemiBold', 24); d.text((40, 40), k, font=f1, fill=BL); x = 40 + d.textlength(k, font=f1) + 26; d.rectangle((x, 60, x + 4, 150), fill=BL); d.text((x + 26, 58), 'HALLOW', font=f3, fill=(150, 175, 215)); d.text((x + 26, 92), t, font=f2, fill=(255, 255, 255))
    a = np.array(im)[:210, :1400]; al = np.clip(cv2.GaussianBlur(a[..., 3], (0, 0), 16).astype(np.float32) * 2.2, 0, 215); A = a[..., 3].astype(np.float32); o = np.maximum(A, al); return np.dstack([(a[..., :3].astype(np.float32) * (A / np.maximum(o, 1))[..., None])[..., ::-1], o]).astype(np.uint8)
TG = [(AT[n] + .15, AT[n] + 3.1, tag(k, t)) for n, k, t in (('X3', '1', 'READY BEFORE YOU PLAY'), ('X5', '2', 'UNDER A QUARTER OF THE CHIP'), ('X6', '3', 'SMOOTH FOR 20 MINUTES'), ('heat', '4', 'IT RUNS COOLER'), ('X4', '5', 'YOUR OWN PRIVATE SPACE  ·  COMING'), ('X13', '6', 'NO EXTRA HARDWARE'))]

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
yy_, xx_ = np.mgrid[0:H, 0:W].astype(np.float32); BG = (np.clip(1 - np.hypot((xx_ - W / 2) / W, (yy_ - H * .55) / H) * 1.9, 0, 1)[..., None] ** 2 * np.array([46, 22, 9], np.float32)).astype(np.uint8)      # the dark the words stand on
def bloom(f, k=.42): g = f.astype(np.float32); b = cv2.GaussianBlur(cv2.resize(np.maximum(0, g - 150), (480, 270), interpolation=cv2.INTER_AREA), (0, 0), 9); return np.clip(g + cv2.resize(b, (W, H)) * k, 0, 255).astype(np.uint8)
HEATL = [line(t, 'InterDisplay-Black', s, c) for t, s, c in (('NORMAL WAY', 60, (255, 150, 90)), ('HALLOW', 60, (120, 190, 255)), ('GOT HOTTER', 96, (255, 120, 60)), ('COOLED DOWN', 96, (110, 185, 255)))]
HEATS = line('The phone\'s own heat level during the 20-minute drives', 'InterDisplay-SemiBold', 28, (185, 195, 215), 1); HLV = [line(t, 'InterDisplay-SemiBold', 30, (225, 228, 235), 2) for t in ('HEAT   FAIR  →  SERIOUS', 'HEAT   SERIOUS  →  FAIR')]
def tri(f, cx, cy, r, up, col, k):
    if k <= 0: return f
    p = np.array([[cx - r, cy + (r if up else -r) * .8], [cx + r, cy + (r if up else -r) * .8], [cx, cy - (r if up else -r) * .9]], np.int32); o = f.copy(); cv2.fillPoly(o, [p], col, cv2.LINE_AA); return cv2.addWeighted(o, k, f, 1 - k, 0)
def heat(q, cl):       # the same road twice: what the phone's heat did, as it was measured
    if 'h' not in cl: cl['h'] = (Clip('off'), Clip('on'))
    f = np.zeros((H, W, 3), np.uint8); k = 120 + int(q * 60)
    for i, c in enumerate(cl['h']):
        g = c.at(k).astype(np.float32); u = ease((q - (1.5 if i == 0 else 3.3)) / 1.2); tint = np.array([.80, .93, 1.12]) if i == 0 else np.array([1.10, .97, .86]); g = g * (1 + (tint - 1) * (.35 + .65 * u)) * .80; f[90:990, i * 960:(i + 1) * 960] = np.clip(cv2.resize(g, (960, 900)), 0, 255).astype(np.uint8)
    f[90:990, 957:963] = 235; f[90:300] = (f[90:300] * np.linspace(.35, 1, 210)[:, None, None]).astype(np.uint8); f[760:990] = (f[760:990] * np.linspace(1, .25, 230)[:, None, None]).astype(np.uint8)
    put(f, HEATL[0], 480, 240, ease((q - .15) / .25), True); put(f, HEATL[1], 1440, 240, ease((q - .15) / .25), True)
    a = ease((q - 1.5) / .2); b = ease((q - 3.3) / .2); put(f, HEATL[2], 440, 800, a, True); tri(f, 800, 852, 34, True, (60, 120, 255), a); put(f, HLV[0], 480, 915, a, True)
    put(f, HEATL[3], 1400, 800, b, True); tri(f, 1790, 848, 34, False, (255, 185, 110), b); put(f, HLV[1], 1440, 915, b, True); put(f, HEATS, 960, 1016, ease((q - .5) / .4) * .9, True); return f
LOGO = line('H A L L O W', 'InterDisplay-Bold', 92, (255, 255, 255)); P2a = Slam(143.75, END, 'PART 2', 300, None, cy=330, stag=.05); P2b = line('H O W   I T   W O R K S', 'InterDisplay-SemiBold', 54, BL)
CRED = [line(x, 'Inter-Medium', 21, (135, 142, 156), shadow=0) for x in json.load(open('credits4.json'))] if os.path.exists('credits4.json') else []
SOON = line('C O M I N G   S O O N', 'InterDisplay-SemiBold', 34, (200, 208, 222))
def endcard(q):
    f = BG.copy(); P2a.draw(f, 143.75 + q); put(f, P2b, 960, 510, ease((q - .5) / .3), True); put(f, SOON, 960, 600, ease((q - 1.1) / .4) * .9, True); k = ease((q - 2.2) / .5); put(f, LOGO, 960, 730, k, True)
    for i, c in enumerate(CRED): put(f, c, 960, 900 + i * 34, ease((q - 3.0) / .5) * .9, True)
    return (f * (1 - ease((q - (END - 143.75) + .5) / .45))).astype(np.uint8)
def clipframe(q, d, c, o):
    r = o.get('ramp', 1.2); tau = .18; k = o.get('k0', 0) + 60 * (q + r * tau * (1 - math.exp(-q / tau))); z0, z1 = o.get('z', (1.0, 1.035)); u = q / max(d, .01)
    return grade(frame(c.at(min(int(k), c.n - 1)), z0 + (z1 - z0) * u, o.get('cx', .5), o.get('cy', .5), True), 1.0, o.get('dark', 1.0))
def picture(t, cl={}):
    n, a, b, kind, src, o = next((x for x in SEG if x[1] <= t < x[2]), SEG[-1]); q = t - a; d = b - a
    if cl.get('name') != n: cl.clear(); cl['name'] = n; cl['c'] = Clip(src) if kind == 'clip' else Seq(src) if kind == 'seq' else None
    c = cl['c']
    if kind == 'clip': return clipframe(q, d, c, o), n, kind, q, d
    if kind == 'seq':
        sp = o['d'] / d if 'd' in o else o.get('sp', 1.0); f = full(c.at(o.get('f0', 0) + q * sp * 30 + 1e-6))
        if src == 'X11': f = bloom(f)
        return f, n, kind, q, d
    if kind == 'heat': return heat(q, cl), n, kind, q, d
    if kind == 'end': return endcard(q), n, kind, q, d
    return BG.copy(), n, kind, q, d
def at(t):
    f, n, kind, q, d = picture(t)
    # hits
    dx = dy = 0.0; z = 1.0; fl = 0.0; sp_ = 0.0
    for t0, amp, fla, zo in FX:
        u = t - t0
        if 0 <= u < .6: e = math.exp(-u * 9); dx += amp * e * math.sin(u * 61 + t0); dy += amp * e * math.cos(u * 53 + t0 * 2); z += zo * math.exp(-u * 14); fl += fla * max(0, 1 - u / .10); sp_ = max(sp_, (amp + 40 * zo) * max(0, 1 - u / .16))
    if abs(dx) + abs(dy) > .4 or z > 1.002:
        f = cv2.warpAffine(f, np.float32([[z, 0, W / 2 * (1 - z) + dx], [0, z, H / 2 * (1 - z) + dy]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if kind == 'clip': f[:138] = 0; f[942:] = 0
    if sp_ > 1: s = int(sp_ * .5); f = np.dstack([np.roll(f[..., 0], -s, 1), f[..., 1], np.roll(f[..., 2], s, 1)])
    # the first look goes to white, then to nothing
    if n == 'tease': f = np.clip(f.astype(np.float32) * ease(q / .08) + 255 * ease((q - .98) / .14), 0, 255).astype(np.uint8)
    if n == 'k0': f = (np.full_like(f, 255) * (1 - ease(q / .22)) ** 2).astype(np.uint8)
    if n == 'hA': f = (f * ease(q / .6)).astype(np.uint8)
    if kind == 'clip' and n[0] in 'gh' and n not in ('how', 'heat'): put(f, REC, 64, 54, .92); cv2.circle(f, (42, 70), 8, (60, 60, 235), -1, cv2.LINE_AA)
    if n in ('X10', 'X11') or n == 'tease': put(f, ANI, 1700, 1020, .8)
    if n == 'X6': put(f, MEAS, 960, 1020, ease((q - 3.4) / .4) * .9, True)
    if n == 'X12': put(f, NX, 960, 70, ease((q - .5) / .4) * .95, True)
    if n == 'X4' and q > 4.6: put(f, line('Your own private space', 'InterDisplay-SemiBold', 40, (150, 200, 255)), 1330, 104, ease((q - 4.6) / .3), True)
    if n == 'g7': TITLE.draw(f, t); put(f, SUB, 960, 520, ease((q - .5) / .3) * (1 - ease((q - d + .12) / .1)), True)
    if n == 'first': T2.draw(f, t); put(f, SUB2, 960, 455, ease((q - .55) / .3) * (1 - ease((q - d + .12) / .1)), True)
    for a_, b_, g in TG:
        if a_ <= t < b_: k = ease((t - a_) / .22) * (1 - ease((t - b_ + .2) / .2)); blend(f, g, -50 * (1 - ease((t - a_) / .3)), 0, k)
    for e in TX:
        if e[0] == 's': e[1].draw(f, t)
        elif e[1] <= t < e[2]:
            g = e[3]; u = min(1, (t - e[1]) / .13); zz = 1 + .10 * (1 - u) ** 2; y = (1012 if n == 'X6' else 1030) - g.shape[0]
            if zz > 1.002: g = cv2.warpAffine(g, np.float32([[zz, 0, W / 2 * (1 - zz)], [0, zz, g.shape[0] / 2 * (1 - zz)]]), (W, g.shape[0]))
            blend(f, g, 0, y, ease(u * 1.4) * min(1, (e[2] - t) / .08))
    if fl > 0:
        a_, b_ = (138, 942) if kind == 'clip' else (0, H); f[a_:b_] = np.clip(f[a_:b_].astype(np.float32) + 255 * min(1, fl) * .8, 0, 255).astype(np.uint8)
    return f
if __name__ == '__main__':
    if len(sys.argv) == 5 and sys.argv[1] == 'part':
        o = Out(sys.argv[2])
        for k in range(int(round(float(sys.argv[3]) * FPS)), int(round(float(sys.argv[4]) * FPS))): o.put(at(k / FPS))
        o.end()
    elif sys.argv[1] == 'look':
        r = [cv2.resize(at(float(x)), (640, 360), interpolation=cv2.INTER_AREA) for x in sys.argv[2:]]; [cv2.putText(x, s, (8, 22), 0, .6, (0, 255, 255), 2) for x, s in zip(r, sys.argv[2:])]; r += [r[0] * 0] * (-len(r) % 4); cv2.imwrite('/tmp/full4.jpg', np.vstack([np.hstack(r[k:k + 4]) for k in range(0, len(r), 4)]))
