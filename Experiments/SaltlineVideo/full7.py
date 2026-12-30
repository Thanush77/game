# The film, cut 7 (31 December). The script Andrew agreed; only real phone recordings for the driving, exactly as recorded (no grade, no zoom, no slow motion),
# in a 2.39:1 frame; three new 3D scenes (Y0 the phone, Y1 the results, Y2 the storage) that fill the whole picture. No music.
#   python3 full7.py times | part OUT A B | look T T ...   (the sheet: /tmp/full7.jpg)
import glob, json, math, sys, os
from film import *
EX = '/home/claude/w/ex/f/'; DUR = json.load(open('/home/claude/w/voice/pick7.json')); BLU = (140, 192, 255); WH = (255, 255, 255); END = 111.0
FRN = dict(Y0=156, Y1=420, Y2=576)
# name, start, kind, source, first frame, height of the crop (0 top, 1 bottom)
SEG = [('dark', 0.0, 'black', None, 0, 0), ('s1', 1.3, 'clip', 't1', 0, .92), ('s2', 7.0, 'clip', 'tyre', 6, .5), ('s3', 9.1, 'clip', 'lights', 0, .5), ('s4', 11.0, 'clip', 'driver', 30, .5),
 ('Y0', 12.8, 'seq', 'Y0', 0, 0), ('s5', 18.0, 'clip', 't8', 0, .95), ('s6', 22.4, 'clip', 't7', 0, .95), ('s7', 27.0, 'clip', 'turn', 60, .6), ('s8', 29.6, 'clip', 't6', 0, .8), ('s9', 33.0, 'clip', 'side', 20, .6),
 ('s10', 36.8, 'clip', 't2', 0, .95), ('s11', 44.2, 'clip', 'q6', 0, .5), ('s12', 45.1, 'clip', 'q1', 4, .6), ('Y1', 46.0, 'seq', 'Y1', 0, 0), ('Y2', 60.0, 'seq', 'Y2', 0, 0),
 ('s13', 79.2, 'clip', 't1', 342, .92), ('s14', 82.6, 'clip', 'front', 60, .7), ('s15', 85.8, 'clip', 'road', 30, .5), ('s16', 89.8, 'clip', 't5', 0, .95), ('s17', 95.0, 'clip', 't6', 300, .8), ('s18', 98.2, 'clip', 't9', 0, .92), ('end', 107.0, 'black', None, 0, 0)]
SEG = [(n, a, SEG[i + 1][1] if i + 1 < len(SEG) else END, k, s, f0, cy) for i, (n, a, k, s, f0, cy) in enumerate(SEG)]; AT = {x[0]: x[1] for x in SEG}
VO = [('l1', 3.9), ('l2a', 7.25), ('l2b', 9.35), ('l2c', 13.1), ('l2d', 18.4), ('l3a', 22.8), ('l3b', 27.4), ('l3c', 30.0), ('l4a', 37.8), ('l4b', 39.9), ('l5', 46.4), ('l6', 49.0), ('l7', 52.8), ('l8', 56.8),
 ('l9a', 60.4), ('l9b', 63.0), ('l9c', 68.2), ('l9d', 76.0), ('l10', 80.5), ('l11a', 82.75), ('l11b', 86.05), ('l11c', 89.95), ('l11d', 95.3), ('l12', 98.9), ('l13', 105.2)]
if len(sys.argv) > 1 and sys.argv[1] == 'times': print(json.dumps(dict(end=END, at=AT, seg=[x[:4] for x in SEG], vo=VO))); sys.exit()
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
SUB = dict(l1=[('What if your phone could run games like this?', 0)], l2a=[('Let me be clear from the outset.', 0)], l2c=[('This is the real game, running live, and captured directly on an iPhone.', 0)], l2d=[('Every frame of gameplay is exactly what the device produced.', 0)],
 l3a=[('Console-quality games have already made their way onto the iPhone.', 0)], l3b=[('But they often come at a cost.', 0)], l3c=[('Over longer sessions, the phone can heat up,', 0), ('the battery drains quickly, and performance can begin to slip.', .42)],
 l4a=[('This is a different approach.', 0)], l4b=[('One built to deliver this level of detail, while demanding far less from the device.', 0)], l5=[('The results speak for themselves.', 0)], l9a=[('Storage was the next challenge.', 0)], l9b=[('Games at this scale are enormous, so the files don\u2019t need to live on your phone.', 0)],
 l9c=[('They\u2019re held in your own private cloud space, and streamed in as you play,', 0), ('keeping your storage free for everything else.', .64)], l9d=[('The game itself still runs entirely on your device.', 0)], l10=[('And this is just one road.', 0)], l11a=[('The same approach is designed for something far greater.', 0)],
 l11b=[('Vast open worlds, and large-scale action games.', 0)], l11c=[('With the kind of high-end visuals usually reserved for the most powerful machines.', 0)], l11d=[('Built for the phone you already own.', 0)],
 l12=[('If this video earns a strong response, I\u2019ll follow up with hand-cam footage,', 0), ('so you can see it running live.', .70)], l13=[('Thanks for watching.', 0)])
TX = []
for i, (l, t) in enumerate(VO):
    P = SUB.get(l, []); d = DUR[l]; nx = VO[i + 1][1] if i + 1 < len(VO) else END; sb = next(x[2] for x in SEG if x[1] <= t < x[2])
    for j, (w_, u) in enumerate(P): TX.append((t + u * d - .04, (t + P[j + 1][1] * d - .04) if j + 1 < len(P) else min(t + d + .35, nx - .05, max(sb, t + d)), line(w_, 'InterDisplay-Medium', 40)))
REC = line('Running and recorded on an iPhone', 'InterDisplay-SemiBold', 34); RECs = line('Recorded on an iPhone', 'InterDisplay-Medium', 25, (176, 184, 198), 0, 0)
ST = [(line(w_, 'InterDisplay-Bold', 104), t) for w_, t in (('Render', 9.35 + .75), ('Trailer', 9.35 + 1.45), ('Concept', 9.35 + 2.35))]
NOTE = [line(x, 'InterDisplay-Medium', 27, (188, 198, 214), 0, .8) for x in ('Measured with the game drawing at 60 % of the screen\u2019s resolution, scaled up; the test began with a warm phone.', 'The clips in this film were recorded at full resolution.')]
CR = [line(x, 'InterDisplay-Medium', 25, (150, 158, 172), 0, 0) for x in ("Car: \u2018Car Concept\u2019, Khronos Group, CC BY 4.0, changed.", 'Plants, rocks and skies: Poly Haven (CC0).   Sounds: OpenGameArt (CC0).   Voice: computer voice.', 'The phone, results and storage scenes are 3D animation. Average measured on the test drive: 119.6 frames per second.')]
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
    elif kind == 'seq': f = c.at(q * 30 + 1e-6)
    else: f = np.zeros((H, W, 3), np.uint8)
    if n == 's1' : put(f, REC, W / 2, 48, ease((q - .5) / .6), True)
    elif kind == 'clip': put(f, RECs, W / 2, 54, .9, True)
    if n in ('s3', 's4'):
        x = (W - sum(L[1] for L, _ in ST) - 2 * 110) / 2
        for L, ti in ST:
            u = ease((t - ti + .12) / .22); put(f, L, x, 470, u)
            v = ease((t - ti - .30) / .22)
            if v > 0: cv2.rectangle(f, (int(x - 14), 536), (int(x - 14 + (L[1] + 28) * v), 545), (70, 70, 255), -1)
            x += L[1] + 110
    T = [x for x in TX if x[0] <= t < x[1]]
    if T:
        a_, b_, L = T[-1]; k = min(1, (t - a_) / .14) * min(1, (b_ - t) / .12)
        up = n == 'Y2' and (q < 2.8 or 8.0 < q < 15.6)          # there the scene has its own words at the foot of the picture
        if kind == 'seq': f = (f * (1 - (SHADE[::-1] if up else SHADE) * k)).astype(np.uint8)
        put(f, L, W / 2, 40 if up else 984, k, True)
    if n == 'Y1': [put(f, L, W / 2, 972 + 38 * i, ease((q - 3.6) / .5) * (1 - ease((q - 13.6) / .3)), True) for i, L in enumerate(NOTE)]
    if n == 's18': f = (f * (1 - ease((q - 7.3) / 1.5))).astype(np.uint8) if q > 7.3 else f
    if n == 'end':
        for i, L in enumerate(CR): put(f, L, W / 2, 480 + 46 * i, ease((q - .5) / .5) * (1 - ease((q - 3.5) / .5)), True)
    return f
if __name__ == '__main__':
    m = sys.argv[1]
    if m == 'look': r = [cv2.resize(at(float(x)), (640, 360)) for x in sys.argv[2:]]; r += [r[0] * 0] * (-len(r) % 4); cv2.imwrite('/tmp/full7.jpg', np.vstack([np.hstack(r[i:i + 4]) for i in range(0, len(r), 4)]))
    else:
        o = Out(sys.argv[2]); a, b = int(round(float(sys.argv[3]) * 60)), int(round(float(sys.argv[4]) * 60)); [o.put(at(i / 60 + 1e-5)) for i in range(a, b)]; o.end()
