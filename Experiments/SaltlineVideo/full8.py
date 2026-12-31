# The film, cut 8 (31 December). Andrew's words on cut 7: the driving was everywhere, the sound was wrong, there was no excitement. So: the driving only where the
# voice speaks of it (the opening question, "every frame of gameplay", "this level of detail", "this is just one road": about 21 s in all), always the phone's
# own recordings, unchanged; every other line has a 3D scene made for it (Y5 the three words, Y0 the phone, Y3 what it costs, Y1 the results, Y2 the storage,
# Y4 the far world). The cuts sit on the music ("Pursuit", Scott Buckley, CC BY 4.0, played unbroken from 51.80 s of the track).
#   python3 full8.py times | part OUT A B | look T T ...   (the sheet: /tmp/full8.jpg)
import glob, json, math, sys, os
from film import *
EX = '/home/claude/w/ex/f/'; DUR = json.load(open('/home/claude/w/voice/pick8.json')); BLU = (140, 192, 255); WH = (255, 255, 255); END = 105.0; OFF = 51.80
FRN = dict(Y0=156, Y1=420, Y2=576, Y3=440, Y4=738, Y5=153)
# name, start, kind, source, first frame, height of the crop (0 top, 1 bottom)
SEG = [('h1', 0.0, 'clip', 't2', 60, .82), ('h2', 1.57, 'clip', 't5', 100, .9), ('h3', 3.07, 'clip', 't8', 30, .95), ('h4', 4.57, 'clip', 'q1', 6, .6), ('h5', 5.32, 'clip', 'q8', 6, .6),
 ('Y5', 6.07, 'seq', 'Y5', 0, 0), ('Y0', 11.20, 'seq', 'Y0', 0, 0), ('f1', 16.40, 'clip', 't9', 100, .92), ('f2', 18.45, 'clip', 't7', 60, .95), ('Y3', 20.50, 'seq', 'Y3', 0, 0),
 ('a1', 35.17, 'clip', 't6', 200, .8), ('a2', 36.67, 'clip', 'tyre', 0, .5), ('a3', 38.17, 'clip', 'lights', 60, .5), ('a4', 39.66, 'clip', 'driver', 40, .5), ('a5', 41.16, 'clip', 'side', 100, .6),
 ('a6', 42.66, 'clip', 'q2', 0, .5), ('a7', 43.04, 'clip', 'q4', 10, .6), ('a8', 43.41, 'clip', 'q6', 20, .5), ('Y1', 43.70, 'seq', 'Y1', 0, 0), ('Y2', 57.70, 'seq', 'Y2', 13, 0),
 ('r1', 75.67, 'clip', 'road', 60, .5), ('r2', 76.80, 'clip', 't1', 330, .92), ('Y4', 77.92, 'seq', 'Y4', 0, 0), ('end', 102.52, 'black', None, 0, 0)]
SEG = [(n, round(a * 60) / 60, round((SEG[i + 1][1] if i + 1 < len(SEG) else END) * 60) / 60, k, s, f0, cy) for i, (n, a, k, s, f0, cy) in enumerate(SEG)]; AT = {x[0]: x[1] for x in SEG}
VO = [('l1', 0.95), ('l2a', 6.35), ('l2b', 8.10), ('l2c', 11.45), ('l2d', 16.70), ('l3a', 20.80), ('l3b', 25.60), ('l3c', 28.85), ('l4a', 35.42), ('l4b', 37.00), ('l5', 43.95), ('l6', 46.70), ('l7', 50.50), ('l8', 54.50),
 ('l9a', 58.00), ('l9b', 59.95), ('l9c', 64.47), ('l9d', 71.30), ('l10', 75.90), ('l11a', 77.42), ('l11b', 80.30), ('l11c', 83.85), ('l11d', 88.40), ('l12', 90.90), ('l13', 97.20)]
if len(sys.argv) > 1 and sys.argv[1] == 'times': print(json.dumps(dict(end=END, off=OFF, at=AT, seg=[x[:4] for x in SEG], vo=VO, dur=DUR))); sys.exit()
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

# the spoken lines, small, one row at a time; [text, where in the line it starts (0..1)]
SUB = dict(l1=[('What if your phone could run games like this?', 0)], l2a=[('Let me be clear from the outset.', 0)], l2b=[('This is not a render, a trailer, or a concept piece.', 0)], l2c=[('This is the real game, running live, and captured directly on an iPhone.', 0)], l2d=[('Every frame of gameplay is exactly what the device produced.', 0)],
 l3a=[('Console-quality games have already made their way onto the iPhone.', 0)], l3b=[('But they often come at a cost.', 0)], l3c=[('Over longer sessions, the phone can heat up,', 0), ('the battery drains quickly, and performance can begin to slip.', .43)],
 l4a=[('This is a different approach.', 0)], l4b=[('One built to deliver this level of detail, while demanding far less from the device.', 0)], l5=[('The results speak for themselves.', 0)], l9a=[('Storage was the next challenge.', 0)], l9b=[('Games at this scale are enormous, so the files don\u2019t need to live on your phone.', 0)],
 l9c=[('They\u2019re held in your own private cloud space, and streamed in as you play,', 0), ('keeping your storage free for everything else.', .655)], l9d=[('The game itself still runs entirely on your device.', 0)], l10=[('And this is just one road.', 0)], l11a=[('The same approach is designed for something far greater.', 0)],
 l11b=[('Vast open worlds, and large-scale action games.', 0)], l11c=[('With the kind of high-end visuals usually reserved for the most powerful machines.', 0)], l11d=[('Built for the phone you already own.', 0)],
 l12=[('If this video earns a strong response, I\u2019ll follow up with hand-cam footage,', 0), ('so you can see it running live.', .745)], l13=[('Thanks for watching.', 0)])
TX = []
for i, (l, t) in enumerate(VO):
    P = SUB.get(l, []); d = DUR[l]; nx = VO[i + 1][1] if i + 1 < len(VO) else END; sb = next(x[2] for x in SEG if x[1] <= t < x[2])          # a line's words do not hang over into the next scene
    for j, (w_, u) in enumerate(P): TX.append((t + u * d - .04, (t + P[j + 1][1] * d - .04) if j + 1 < len(P) else min(t + d + .30, nx - .05, max(sb, t + d)), line(w_, 'InterDisplay-Medium', 38)))
REC = line('Running and recorded on an iPhone', 'InterDisplay-SemiBold', 34); RECs = line('Recorded on an iPhone', 'InterDisplay-Medium', 25, (176, 184, 198), 0, 0); ILL = line('Illustration', 'InterDisplay-Medium', 24, (150, 158, 172), 0, .6); NXT = line('Next: hand-cam footage', 'InterDisplay-SemiBold', 28, (235, 238, 244), 0, .8)
NOTE = [line(x, 'InterDisplay-Medium', 27, (188, 198, 214), 0, .8) for x in ('Measured with the game drawing at 60 % of the screen\u2019s resolution, scaled up; the test began with a warm phone.', 'The clips in this film were recorded at full resolution.')]
CR = [line(x, 'InterDisplay-Medium', 25, (168, 176, 190), 0, .9) for x in ("Car: \u2018Car Concept\u2019, Khronos Group, CC BY 4.0, changed.", 'Plants, rocks and skies: Poly Haven (CC0).   Sounds: OpenGameArt (CC0).   Voice: computer voice.', 'Music: \u201cPursuit\u201d by Scott Buckley, released under CC-BY 4.0. www.scottbuckley.com.au',
 'Every scene without the game on the whole screen is 3D animation. Average measured on the test drive: 119.6 frames per second.')]
yy_ = np.mgrid[0:H, 0:W][0].astype(np.float32); SHADE = np.clip((yy_ - 860) / 220, 0, 1)[..., None] ** 1.4 * .6
class Seq:
    def __init__(s, name): s.d = {int(x[-8:-4]): x for x in glob.glob(EX + name + '_*.jpg')}; s.k = -1; s.im = None; s.n = FRN[name]; s.name = name
    def at(s, k):
        if not s.d: b = np.full((H, W, 3), 24, np.uint8); cv2.putText(b, s.name + ' (still to come)', (500, 450), 0, 2, (90, 90, 90), 3); return b
        k = max(0, min(int(k), s.n - 1))
        while k not in s.d and k > 0: k -= 1
        if k not in s.d: k = min(s.d)
        if k != s.k: s.im = cv2.resize(cv2.imread(s.d[k]), (W, H), interpolation=cv2.INTER_LANCZOS4); s.k = k
        return s.im.copy()
def wide(f, cy):        # the recording as it is, 1920 wide, between two dark bars
    h, w = f.shape[:2]; b = np.zeros((H, W, 3), np.uint8)
    if w != W: f = cv2.resize(f, (W, int(round(h * W / w))), interpolation=cv2.INTER_AREA if w > W else cv2.INTER_CUBIC); h = f.shape[0]
    if h < 804: f = cv2.copyMakeBorder(f, 0, 804 - h, 0, 0, cv2.BORDER_REPLICATE); h = 804
    y = int(round((h - 804) * cy)); b[138:942] = f[y:y + 804]; return b
def at(t, cl={}):
    n, a, b, kind, src, f0, cy = next((x for x in SEG if x[1] <= t < x[2]), SEG[-1]); q = t - a
    if cl.get('name') != n: cl.clear(); cl['name'] = n; cl['c'] = Clip(src) if kind == 'clip' else Seq(src) if kind == 'seq' else None
    c = cl['c']
    if kind == 'clip': f = wide(c.at(f0 + int(round(q * 60))), cy)
    elif kind == 'seq': f = c.at(f0 + q * 30 + 1e-6)
    else: f = np.zeros((H, W, 3), np.uint8)
    if n in ('h1', 'h2', 'h3', 'h4', 'h5'): put(f, REC, W / 2, 48, ease((t - .25) / .4), True)
    elif kind == 'clip': put(f, RECs, W / 2, 54, .9, True)
    if n == 'Y3': put(f, ILL, 60, 44, ease((q - 8.3) / .5) * .9)
    if n == 'Y4':
        k = ease((t - 93.0) / .4) * (1 - ease((t - 97.0) / .5))          # the hand camera that is promised: a finder's corners and its red light
        if k > 0:
            o = f.copy(); x0, y0, x1, y1, L_ = 70, 56, W - 70, H - 150, 70
            for (x, y, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)): cv2.line(o, (x, y), (x + sx * L_, y), (240, 240, 240), 3, cv2.LINE_AA); cv2.line(o, (x, y), (x, y + sy * L_), (240, 240, 240), 3, cv2.LINE_AA)
            if int(t * 1.6) % 2 == 0: cv2.circle(o, (x0 + 34, y0 + 38), 9, (60, 60, 255), -1, cv2.LINE_AA)
            f = cv2.addWeighted(o, k, f, 1 - k, 0); put(f, NXT, x0 + 56, y0 + 22, k)
        if t > 99.3: f = (f * (1 - ease((t - 99.3) / 2.6))).astype(np.uint8)
    T = [x for x in TX if x[0] <= t < x[1]]
    if T:
        a_, b_, L = T[-1]; k = min(1, (t - a_) / .14) * min(1, (b_ - t) / .12); qs = f0 / 30 + q
        up = n == 'Y2' and (qs < 2.8 or 7.0 < qs < 15.6)          # there the scene has its own words at the foot of the picture
        if kind == 'seq': f = (f * (1 - (SHADE[::-1] if up else SHADE) * k)).astype(np.uint8)
        put(f, L, W / 2, 40 if up else 984, k, True)
    if n == 'Y1': [put(f, L, W / 2, 972 + 38 * i, ease((q - 3.6) / .5) * (1 - ease((q - 13.6) / .3)), True) for i, L in enumerate(NOTE)]
    if t > 98.4:
        for i, L in enumerate(CR): put(f, L, W / 2, 846 + 42 * i, ease((t - 98.4 - .12 * i) / .6) * (1 - ease((t - 104.2) / .6)), True)
    if t < .12: f = (f * ease(t / .12)).astype(np.uint8)
    return f
if __name__ == '__main__':
    m = sys.argv[1]
    if m == 'look': r = [cv2.resize(at(float(x)), (640, 360)) for x in sys.argv[2:]]; r += [r[0] * 0] * (-len(r) % 4); cv2.imwrite('/tmp/full8.jpg', np.vstack([np.hstack(r[i:i + 4]) for i in range(0, len(r), 4)]))
    else:
        o = Out(sys.argv[2]); a, b = int(round(float(sys.argv[3]) * 60)), int(round(float(sys.argv[4]) * 60)); [o.put(at(i / 60 + 1e-5)) for i in range(a, b)]; o.end()
