# Short 2 of the two new paper-look Shorts (2 Jan 2027): a player's story. Andrew locked the lines at 12:22 and said "start" at 12:27.
# Same paper desk and same voice as Short 1, but its own board, its own pictures and its own order: the problems first, then the answer.
#   python3 s2.py plan VOICE | sheet t1 t2 ... | one t | render a b | sound | join
import sys, os, json, math, subprocess, glob, wave, re, difflib, numpy as np, cv2
sys.path.insert(0, '/home/claude/w/paper'); from pe import *
OUT = HERE + '/out2'; os.makedirs(OUT, exist_ok=True); TRAIL = 0.0; LEAD = .30; TEMPO = 1.04; TAKES = '/home/claude/w/shorts3/v5'
LINES = [('d1', "I always wanted to play games like this. But I never could."),
         ('d2', "These games demanded bigger, more powerful machines than I could ever own, and on a phone they meant heat, waiting, and storage that was always full."),
         ('d3', "And now, what if I told you that you could play a game like this on any iOS or Android devices, with no bigger system, no rented GPUs, no hardware running somewhere else, and no cloud streaming, fully locally?"),
         ('d4', "You do not have to take my word for it."),
         ('d5', "What you are watching is a real hand-cam recording of the game, running entirely on an iPhone."),
         ('d6', "Nothing is hidden, nothing is assisting it, and every result has been tested and measured."),
         ('d7', "And it does not merely run. It runs beautifully."),
         ('d8', "The picture is rich in detail, the motion is smooth, and it is built so efficiently that the phone is never pushed to its limit, even after hours of play."),
         ('d9', "Even storage, the oldest worry in mobile gaming, is taken care of."),
         ('d10', "The game's files are designed to rest in a private cloud space, leaving the phone's own storage for everything else."),
         ('d11', "For years, big machines, heat and storage stood between players like me and the games we dreamed of."),
         ('d12', "We built this to clear the way, for every mobile player."), ('d13', "And there is much more to see."),
         ('d14', "The full video and the hand cam are on my channel.")]
GAPS = dict(d1=0.0, d2=.40, d3=.45, d4=.40, d5=.25, d6=.35, d7=.40, d8=.35, d9=.40, d10=.25, d11=.40, d12=.30, d13=.40, d14=.30); TAIL = 1.3          # silence before each line
nm = lambda s: re.sub(r"[^a-z0-9']", '', s.lower())
def align(text, heard):          # the script's own words, each with the time the listening model heard it
    sw = text.split(); a = [nm(x) for x in sw]; b = [nm(x[0]) for x in heard]; tm = [None] * len(sw)
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(n): tm[i + k] = (heard[j + k][1], heard[j + k][2])
    end = heard[-1][2] if heard else len(sw) * .3; known = [(-1, (0.0, 0.0))] + [(i, x) for i, x in enumerate(tm) if x] + [(len(sw), (end, end))]
    for (i0, x0), (i1, x1) in zip(known, known[1:]):
        for i in range(i0 + 1, i1): u0 = (i - i0 - 1) / (i1 - i0 - 1 + 1e-9) if i1 - i0 > 1 else 0; u1 = (i - i0) / (i1 - i0 - 1 + 1e-9) if i1 - i0 > 1 else 1; tm[i] = (x0[1] + (x1[0] - x0[1]) * u0, x0[1] + (x1[0] - x0[1]) * min(1, u1))
    return [[w, round(t[0], 3), round(t[1], 3)] for w, t in zip(sw, tm)]
def plan(voice):          # this Short is as long as its lines need at an unhurried pace (the reading is only made 4 % quicker); it is not squeezed into 60 s
    R = {}
    for tj in glob.glob(TAKES + '/*/takes.json'):
        for r in json.load(open(tj)):
            if r['voice'] == voice: R[r['line']] = dict(r, dir=os.path.dirname(tj))
    L = {}; spoken = 0.0; t = LEAD
    for l, text in LINES: r = R[l]; L[l] = dict(file=r['dir'] + '/' + r['file'], sec=r['sec'], words=align(text, r['words']), heard=r['heard'], utmos=r.get('utmos')); spoken += r['sec']
    for l, _ in LINES: t += GAPS[l]; L[l]['t0'] = round(t, 3); L[l]['words'] = [[w, round(t + a / TEMPO, 3), round(t + b / TEMPO, 3)] for w, a, b in L[l]['words']]; L[l]['sec'] = round(L[l]['sec'] / TEMPO, 3); t += L[l]['sec']
    total = math.ceil((t + TAIL) * 2) / 2; json.dump(dict(voice=voice, tempo=TEMPO, spoken=round(spoken, 2), end=round(t, 3), total=total, lines=L), open(OUT + '/plan.json', 'w'), indent=0); print('voice', voice, 'spoken', round(spoken, 2), 's, tempo x', TEMPO, 'last word ends', round(t, 2), 'film', total, 's')
    for l, text in LINES:
        print(' ', l, L[l]['t0'], '-', round(L[l]['t0'] + L[l]['sec'], 2), '' if nm(L[l]['heard']) == nm(text) else '| heard differently: ' + L[l]['heard'])
if len(sys.argv) > 2 and sys.argv[1] == 'plan': plan(sys.argv[2]); sys.exit()
_P = json.load(open(OUT + '/plan.json')); PL = _P['lines']; TOTAL = DUR = _P['total']
def Wd(l, a=0, b=None): return [(w, t0 - .05) for w, t0, t1 in PL[l]['words'][a:b]]          # a word is on the page just before it is spoken
def ix(l, s, k=0): return [i for i, w in enumerate(PL[l]['words']) if nm(w[0]).startswith(s)][k]
def T(l, s, k=0): return PL[l]['words'][ix(l, s, k)][1] - .05
def E(l, s, k=0): return PL[l]['words'][ix(l, s, k)][2]
def st(l): return PL[l]['words'][0][1]
def en(l): return PL[l]['words'][-1][2]
def rw(l, a, b, big=(), size=60, maxw=900): return rows_of(Wd(l, a, b), tuple(i - a for i in big), size, maxw)          # rows for the words a..b of a line; big = word numbers within the line

# ---------------------------------------------------------------- pieces shared with Short 1
@functools.lru_cache(maxsize=32)
def card(text, w, h, col, seed, size, fg=INK, weight=900, mono=False, edges='tblr'):          # a torn sheet with a word on it
    s0 = torn(w, h, col, seed, edges); s = S.__new__(S); s.__dict__ = dict(s0.__dict__); s.im = s0.im.copy(); ws = word(text, size, weight, fg, mono); x0 = (s.w - ws.w) // 2; y0 = (s.h - ws.h) // 2; a = ws.a[:, :, None]
    r = s.im[y0:y0 + ws.h, x0:x0 + ws.w]; r[:, :, :3] = (r[:, :, :3] * (1 - a) + np.array(fg, np.float32) * a * (r[:, :, 3:4] / 255.0)).astype(np.uint8); return s
@functools.lru_cache(maxsize=4)
def barspr(fill):          # a strip of ten boxes on a cream sheet: the phone's storage, with `fill` of them filled in red
    s0 = torn(760, 250, CREAM, 140, 'lr'); s = S.__new__(S); s.__dict__ = dict(s0.__dict__); im = s0.im.copy(); o = 26 + 40
    for i in range(10):
        x = o + i * 66
        if i < fill: im[o + 70:o + 150, x + 4:x + 60, :3] = (DEEP if i >= 8 else (60, 70, 190))
        cv2.rectangle(im, (x, o + 66), (x + 62, o + 154), (*INK, 255), 3, cv2.LINE_AA)
    s.im = im; return s
MEAS = ["Measured in one 20-minute test on an iPhone: 119.6 frames a second", "on average, using 21 to 23% of the graphics power. In that test the", "game was drawn at 60% of the screen's resolution and scaled up.", "Clips shown were recorded at full resolution, 85 to 120 frames a second."]

def X(l, s, k=0): return [i for i, w in enumerate(PL[l]['words']) if nm(w[0]) == s][k]          # the k-th word that is exactly s ("no", not "now")
def TX(l, s, k=0): return PL[l]['words'][X(l, s, k)][1] - .05
def late(ws, t0, dt=.05): return [(w, max(tw, t0 + dt * k)) for k, (w, tw) in enumerate(ws)]          # words that must wait until something is out of their way

# ---------------------------------------------------------------- the real recordings (played at their own speed, only cut to size)
CR = (30, 20, 1220, 640)
VA = Vid(CUTS + 't7.mp4', .3, (250, 24, 1400, 1056)); VC = Vid(CUTS + 't2.mp4', 3.0); VG = Vid(CUTS + 't7.mp4', 3.8); VH = [Vid(CUTS + 'tyre.mp4', 0.0), Vid(CUTS + 'driver.mp4', 0.0), Vid(CUTS + 'road.mp4', 0.0)]; VS4 = [Vid(CUTS + 't9.mp4', 1.0 + j * .12) for j in range(4)]; VJ = Vid(CUTS + 't1.mp4', .5)
HCa = Vid(HANDCAM, 9.0, CR); HCb = Vid(HANDCAM, 18.2, CR); HCc = Vid(HANDCAM, 28.4, CR); HCd = Vid(HANDCAM, 29.0, CR)          # only the parts of the hand cam where the car is seen from behind or from the side

# ---------------------------------------------------------------- where each scene lies on the board, and when the camera gets there
ST = dict(A=(0, 0), B=(1250, 0), C=(1250, 1900), D=(0, 1900), E=(0, 3800), F=(1250, 3800), G=(1250, 5700), H=(0, 5700), I=(0, 7600), J=(1250, 7600), K=(1250, 9500))
PREV = dict(B='d1', C='d2', E='d3', F='d5', G='d6', H='d7', I='d8', J='d10', K='d12'); TR = .65          # the camera leaves a place as the last word there ends, and takes .65 s to the next
DEP = dict(A=-9.0, D=T('d3', 'with') - .40, **{s: en(l) - .10 for s, l in PREV.items()}); AT = {s: DEP[s] + .35 for s in DEP}; AT['A'] = 0.0          # AT: when the pieces of a place start to land
ORDER = 'ABCDEFGHIJK'; ROT = dict(A=-1.0, B=1.0, C=-.8, D=1.1, E=-1.0, F=.9, G=-.7, H=1.0, I=-.9, J=.9, K=-.8)
def cam(t):
    k = max(i for i, s in enumerate(ORDER) if i == 0 or t >= DEP[s]); s = ORDER[k]; x, y = ST[s][0] + 540.0, ST[s][1] + 960.0; r = ROT[s]; nxt = DEP[ORDER[k + 1]] if k + 1 < len(ORDER) else DUR; z = 1.0 + .07 * c01((t - AT[s]) / max(1.0, nxt - AT[s]))
    if k > 0 and t < DEP[s] + TR:          # on the way from the place before: soft at both ends, a little further back in the middle
        p = ORDER[k - 1]; u = ease((t - DEP[s]) / TR); x0, y0 = ST[p][0] + 540.0, ST[p][1] + 960.0; x = x0 + (x - x0) * u; y = y0 + (y - y0) * u; r = ROT[p] + (ROT[s] - ROT[p]) * u + 2.2 * math.sin(math.pi * u); z = 1.07 + (1.0 - 1.07) * u - .10 * math.sin(math.pi * u)
    return dict(x=x + 12 * math.sin(.6 * t + k), y=y + 16 * math.sin(.45 * t + 2 * k), z=z, r=r + .35 * math.sin(.5 * t), x0=0.0, y0=0.0)
TRAVEL = [(DEP[s], DEP[s] + TR) for s in ORDER[1:]]
def poly(pts, seed, n=20): return np.concatenate([stroke(a, b, seed + i, n) for i, (a, b) in enumerate(zip(pts, pts[1:]))])          # a hand-drawn line through several points

# ---------------------------------------------------------------- the scenes (each in its own 1080 x 1920 frame)
def sA(f, c, t):          # the game is there from the first frame; on "But I never could" it is pulled away and only an empty frame is left
    tb = T('d1', 'but') - .25; u = ease((t - tb) / .55); put(f, c, sheet(620, 380, DEEP, 271), 980, 1640, 1, 11, -.6); put(f, c, sheet(520, 640, CREAM, 272), 90, 1560, 1, -7, -.35); y = 520 - 800 * u
    pen(f, c, poly([(66, 150), (1012, 138), (1018, 896), (60, 904), (66, 150)], 500), (t - tb - .2) / .6, 6, INK, .1)
    put(f, c, vprint(VA, t, 1000), 540, y, 1, -1.5 - 4 * u, .1, lift=1 + 1.6 * math.sin(math.pi * u)); typed(f, c, 'REAL RECORDING FROM AN iPHONE', 318, y + 418, t - .15, 30, -1.5, cps=70)
    phrase(f, c, rw('d1', 0, ix('d1', 'but'), (ix('d1', 'always'),), 60, 940), 540, 1075, t, 60); phrase(f, c, rw('d1', ix('d1', 'but'), None, (ix('d1', 'never'),), 60, 800), 540, 440, t, 60)
def sB(f, c, t):          # what these games asked for: machines that grow, then the three troubles on a phone
    for j, (w, name, size, x, y, r_) in enumerate((('bigger', 'tower_1', 500, 230, 520, -3), ('more', 'rack_2', 640, 600, 500, 2), ('powerful', 'gpu_0', 380, 880, 700, 6))): put(f, c, cutout(name, size), x, y, 1, r_, (-.1, 0, .15)[j], land=t - T('d2', w) + .12)
    typed(f, c, 'BIGGER', 200, 205, t - T('d2', 'bigger') - .2, 30, -3); typed(f, c, 'MORE POWERFUL', 800, 215, t - T('d2', 'powerful') - .2, 30, 3)
    phrase(f, c, rw('d2', 0, ix('d2', 'than'), (ix('d2', 'machines'),), 44, 1010), 540, 915, t, 44); typed(f, c, 'MORE THAN I COULD EVER OWN', 470, 1125, t - T('d2', 'than'), 30, -1.2, cps=50)
    for j, (w, s, x, wd, col, fg) in enumerate((('heat', 'HEAT', 228, 280, DEEP, CREAM), ('waiting', 'WAITING', 545, 310, GREY, INK), ('storage', 'STORAGE', 858, 310, CREAM, INK))): put(f, c, card(s, wd, 150, col, 280 + j, 54, fg), x, 1345, 1, (-4, 2, -3)[j], .1, land=t - T('d2', w) + .1)
    for i in range(3): pen(f, c, hand(np.array([(175 + 55 * i + 14 * math.sin(k * 1.4), 1262 - k * 13) for k in range(9)], np.float64), 510 + i, 1.0), (t - T('d2', 'heat') - .2 - .08 * i) / .35, 8)
    put(f, c, cutout('stopwatch_0', 160), 690, 1262, 1, 12, .25, land=t - T('d2', 'waiting') - .05); stamp(f, c, 'FULL', 880, 1458, t - T('d2', 'full') - .02, -8, .4, 64)
def sC(f, c, t):          # the turn of the story: a dark sheet, "And now", the question, the game, the two kinds of phone
    a = AT['C']; put(f, c, sheet(1200, 2000, DARK, 284), 540, 960, 1, .5, -.05, shadow=.4); b = st('d3') - .2; u = ease((t - b) / .45); sx = -900 + 1440 * u; put(f, c, sheet(1400, 270, DEEP, 285, 'tb'), sx, 290, 1, 1.5, .5, lift=1.4)
    phrase(f, c, rw('d3', 0, 2, (1,), 50, 700), sx, 222, t, 50, d=.5, col=CREAM, gap=1.0); i0, i1 = ix('d3', 'what'), ix('d3', 'on'); phrase(f, c, rw('d3', i0, i1, (ix('d3', 'play'),), 50, 940), 540, 540, t, 50, col=CREAM)
    tg = T('d3', 'game') - .15; put(f, c, vprint(VC, t - tg, 840), 540, 1060, 1, -2, .1, land=t - tg); pin(f, c, 540, 850, t - tg - .4)
    for j, (s, x, r_, col, fg) in enumerate((('iOS', 300, -4, CREAM, INK), ('Android', 770, 3, DEEP, CREAM))): put(f, c, card(s, 400, 170, col, 150 + j, 96, fg), x, 1410, 1, r_, .2, land=t - T('d3', 'ios' if j == 0 else 'android') + .1)
def sD(f, c, t):          # a typed list of what such a game would need; the red pen strikes out every line; then: fully locally, on the phone itself
    a = AT['D']; put(f, c, sheet(980, 1010, CREAM, 286), 540, 740, 1, -1, 0, land=t - a + .1); typeline(f, c, 'WHAT A GAME LIKE THIS NEEDS:', 120, 305, t - a - .3, 30, cps=60, rot=-1)
    for j, (w, lab, spr, sc) in enumerate((('system', 'A BIGGER SYSTEM', ('tower_1', 150), 1), ('gpus', 'RENTED GPUs', ('gpu_0', 170), 1), ('else', 'HARDWARE SOMEWHERE ELSE', ('rack_2', 160), 1), ('streaming', 'CLOUD STREAMING', None, .24))):
        tl = TX('d3', 'no', j) - .15; y = 450 + 205 * j; tx = T('d3', w); s = cutout(*spr) if spr else cloudspr(); put(f, c, s, 185, y, sc, (-5, 4, -3, 0)[j], .1, land=t - tl); typeline(f, c, lab, 290, y - 20, t - tl - .15, 36, cps=60, rot=-1)
        wl = 36 * .6 * len(lab); pen(f, c, stroke((278, y + 4), (302 + wl, y - 8), 520 + j, 24), (t - tx) / .22, 7, RED, .1); stamp(f, c, 'NO', 925, y - 2, t - tx - .12, (-9, 7, -6, 8)[j], .3, 66)
    tf = T('d3', 'fully'); phrase(f, c, rw('d3', ix('d3', 'fully'), None, (ix('d3', 'locally'),), 60, 560), 330, 1345, t, 60); put(f, c, vprint(HCa, t - tf, 420), 800, 1410, 1, 4, .15, land=t - tf + .1); pen(f, c, ring(800, 1410, 260, 150, 530), (t - T('d3', 'locally') - .25) / .4, 10)
def sE(f, c, t):          # do not take my word: here is the hand cam itself
    a = AT['E']; b = a + .05; put(f, c, disc(310), 900, 760, 1, 0, -.8); phrase(f, c, rw('d4', 0, None, (ix('d4', 'word'),), 50, 900), 540, 285, t, 50)
    put(f, c, vprint(HCb, t - b, 960), 540, 830, 1, 1.5, 0, land=t - b); put(f, c, tape(), 110, 590, 1, -30, .15, op=c01((t - b - .45) / .1)); put(f, c, tape(170, 52, 2), 985, 600, 1, 26, .15, op=c01((t - b - .55) / .1))
    typed(f, c, 'REAL HAND-CAM RECORDING', 300, 1122, t - T('d5', 'real'), 30, 1.5, cps=60); typed(f, c, 'Tested on iPhone. Android version to follow.', 545, 1190, t - T('d5', 'real') - .5, 31, 1.5, fg=INK, bg=YEL, cps=60); stamp(f, c, 'REAL', 850, 1085, t - T('d5', 'real') - .02, 9, .4, 96)
    phrase(f, c, rw('d5', ix('d5', 'running'), None, (ix('d5', 'entirely'),), 50, 900), 540, 1290, t, 50)
def sF(f, c, t):          # nothing hidden, nothing helping; the test record and its stamp
    a = AT['F']; put(f, c, sheet(600, 420, DEEP, 287), 960, 330, 1, 12, -.6); put(f, c, vprint(HCc, t - a, 640), 410, 440, 1, -2, 0, land=t - a + .1); pin(f, c, 410, 262, t - a - .4)
    for j, (s, wd, x, y) in enumerate((('NOTHING HIDDEN', 620, 400, 760), ('NOTHING ASSISTING IT', 780, 470, 925))): tl = T('d6', 'nothing', j) - .1; put(f, c, card(s, wd, 130, CREAM, 290 + j, 46), x, y, 1, (-2, 1.5)[j], .1, land=t - tl); tick(f, c, x + wd / 2 + 50, y - 10, t - T('d6', ('hidden', 'assisting')[j]) - .15, .9, 540 + j)
    b = T('d6', 'every') - .15; put(f, c, sheet(900, 330, CREAM, 83), 540, 1290, 1, 1.2, .1, land=t - b); typeline(f, c, 'TEST RECORD: 20 MINUTES, ON AN iPHONE', 130, 1157, t - b - .35, 28, rot=1.2, cps=70)
    for i, s in enumerate(MEAS): typeline(f, c, s, 130, 1213 + 31 * i, t - b - .5 - .08 * i, 19, (70, 72, 76), cps=140, rot=1.2)
    tick(f, c, 820, 1185, t - T('d6', 'tested'), .8, 545); stamp(f, c, 'MEASURED', 700, 1375, t - T('d6', 'measured') - .02, -8, .45, 76)
def sG(f, c, t):          # it runs beautifully: one large print on a dark sheet
    a = AT['G']; put(f, c, sheet(1200, 2000, DARK, 288), 540, 960, 1, -.5, -.05, shadow=.4); put(f, c, vprint(VG, t - a, 1000), 540, 560, 1, 1.5, .1, land=t - a + .1); put(f, c, tape(), 80, 300, 1, -32, .2, op=c01((t - a - .45) / .1)); put(f, c, tape(170, 52, 2), 1005, 310, 1, 28, .2, op=c01((t - a - .5) / .1))
    i = ix('d7', 'it', 1); phrase(f, c, rw('d7', 0, i, (), 46, 900), 540, 985, t, 46, col=CREAM); phrase(f, c, rw('d7', i, None, (ix('d7', 'beautifully'),), 54, 980), 540, 1110, t, 54, col=CREAM)
    pen(f, c, hand(np.array([(190 + 35 * k, 1338 + 9 * math.sin(k * .9)) for k in range(21)], np.float64), 550, 1.2), (t - T('d7', 'beautifully') - .35) / .4, 10)
def gauge(f, c, t, cx, cy, r, t_arc, t_lim, t_needle):          # a dial as a hand draws it: the arc, the red end that means "limit", and a needle that rests low
    ang = lambda u_: math.pi * (1 - u_); P = lambda u_, rr=r: (cx + rr * math.cos(ang(u_)), cy - rr * math.sin(ang(u_)))
    pen(f, c, hand(np.array([P(k / 50) for k in range(51)]), 560, 1.4), (t - t_arc) / .5, 8, INK, .1); pen(f, c, hand(np.array([P(.82 + .18 * k / 14, r + 2) for k in range(15)]), 561, 1.0), (t - t_lim) / .3, 20, RED, .1)
    for k in range(11): pen(f, c, stroke(P(k / 10, r - 26), P(k / 10, r - 8), 562 + k, 4), (t - t_arc - .3 - .03 * k) / .1, 5, INK, .1)
    un = .22 * ease((t - t_needle) / .6) + .006 * math.sin(7 * t) * c01((t - t_needle - .6) * 3)
    if t > t_needle: pen(f, c, stroke((cx, cy), P(un, r - 50), 575, 12), 1.0, 11, RED, .12); pen(f, c, ring(cx, cy, 15, 15, 576), 1.0, 12, INK, .12)
def sH(f, c, t):          # the picture, the motion, and how little of the phone it asks for
    tr = T('d8', 'rich') - .2
    for j in range(3):
        tj = tr + 2.72 * j
        if t >= tj: put(f, c, vprint(VH[j], t - tj, 780), 540 + (-14, 18, -6)[j], 455 + (0, 14, -8)[j], 1, (-2.5, 2, -1)[j], .05 * j, land=t - tj)
    typed(f, c, 'RICH IN DETAIL', 235, 672, t - T('d8', 'rich'), 30, -2.5); pen(f, c, ring(540, 455, 250, 130, 580), (t - T('d8', 'detail') - .15) / .4, 10); ts = T('d8', 'motion') - .1
    for j in range(4): put(f, c, vprint(VS4[j], t - ts, 240, 8), 150 + j * 258, 860, 1, -2 + j, .1, land=t - ts - .07 * j)
    typed(f, c, 'SMOOTH MOTION', 210, 752, t - T('d8', 'smooth') + .1, 28, -2); tb = T('d8', 'built') - .2; put(f, c, sheet(920, 490, CREAM, 289), 540, 1252, 1, 1, .1, land=t - tb); typeline(f, c, 'HOW HARD THE PHONE IS WORKING', 120, 1052, t - tb - .35, 26, cps=70, rot=1)
    gauge(f, c, t, 370, 1395, 215, T('d8', 'efficiently') - .2, T('d8', 'limit') - .35, T('d8', 'never') - .1); typeline(f, c, 'LIMIT', 600, 1375, t - T('d8', 'limit') - .1, 24, RED, cps=40, rot=1); typeline(f, c, 'One 20-minute test on an iPhone: 21 to 23 % of its graphics power.', 120, 1422, t - T('d8', 'never') - .4, 20, (70, 72, 76), cps=140, rot=1)
    tally(f, c, 720, 1250, 6, t - T('d8', 'hours'), .12, 90, 26, 590); typed(f, c, 'PLAYED FOR HOURS', 800, 1345, t - T('d8', 'hours') - .15, 24, 1.5, cps=50)
def sI(f, c, t):          # storage: the full bar; then its files travel up one string into a private paper cloud and the boxes come free
    a = AT['I']; b = st('d10') - .2; tf = T('d10', 'files'); tl = T('d10', 'leaving'); n = 0 if t < tf + .6 else min(6, int((t - tf - .6) / .28) + 1)
    put(f, c, barspr(9 - n), 430, 990, 1, -1.5, 0, land=t - a + .1); typeline(f, c, 'PHONE STORAGE: ALMOST FULL' if n == 0 else 'PHONE STORAGE', 105, 880, t - a - .45, 28, rot=-1.5, cps=60); tick(f, c, 900, 985, t - T('d9', 'taken') - .1, 1.3, 600); typed(f, c, 'TAKEN CARE OF', 850, 1115, t - T('d9', 'care'), 26, 2, cps=50)
    if t < tl - .05: phrase(f, c, rw('d9', 0, ix('d9', 'is'), (ix('d9', 'storage'),), 50, 940), 540, 1230, t, 50)
    else: phrase(f, c, rw('d10', ix('d10', 'leaving'), None, (ix('d10', 'everything'),), 50, 940), 540, 1230, t, 50)
    put(f, c, cloudspr(), 650, 440, 1, 0, .3, land=t - b + .05); pin(f, c, 640, 905, t - tf + .15); string(f, c, (640, 905), (650, 565), ease((t - tf + .3) / .45), 14)
    for i in range(6):
        v = (t - tf - .6 - .28 * i + .5) / .9
        if 0 < v < 1: e = ease(v); put(f, c, sheet(84, 110, CREAM, 90 + i), 640 + 10 * e, 905 - 345 * e, 1, 30 * (i % 3 - 1) * (1 - e), .15, op=min(1, v * 6, (1 - v) * 5), shadow=.3)
    stamp(f, c, 'PRIVATE', 670, 460, t - T('d10', 'private') - .05, -7, .45, 70); typed(f, c, 'DESIGNED TO REST IN A PRIVATE CLOUD SPACE', 540, 255, t - T('d10', 'designed'), 26, 1.2, cps=60)
def sJ(f, c, t):          # three things stood between the player and the game; they are swept aside and the way is drawn
    a = AT['J']; put(f, c, vprint(VJ, t - a, 780), 540, 420, 1, 2, 0, land=t - a + .1); pin(f, c, 540, 228, t - a - .4); typed(f, c, 'THE GAMES WE DREAMED OF', 330, 655, t - T('d11', 'games') + .1, 28, 2, cps=60)
    tp = T('d11', 'players') - .3; put(f, c, vprint(HCd, t - tp, 470), 540, 1318, 1, -2.5, .1, land=t - tp); typed(f, c, 'PLAYERS LIKE ME', 540, 1492, t - tp - .35, 28, -2.5, cps=60); tc = T('d12', 'clear') - .12
    for j, (w, s, col, fg) in enumerate((('big', 'BIG MACHINES', CREAM, INK), ('heat', 'HEAT', DEEP, CREAM), ('storage', 'STORAGE', GREY, INK))): e = max(0.0, t - tc - .08 * j); e = e * e * 9; put(f, c, card(s, 840, 124, col, 300 + j, 62, fg), 540 + (-1, 1, -1)[j] * 1500 * e, 800 + 132 * j, 1, (-1.5, 1, -1)[j] + (-1, 1, -1)[j] * 30 * e, .15, land=t - T('d11', w) + .1)
    i = ix('d12', 'for'); phrase(f, c, rows_of(late(Wd('d12', 0, i), tc + .3, .04), (ix('d12', 'clear'),), 52, 800), 580, 775, t, 52); phrase(f, c, rw('d12', i, None, (), 54, 860), 590, 1075, t, 54); pen(f, c, stroke((352, 1146), (508, 1140), 620, 10), (t - T('d12', 'every') - .2) / .25, 8)
    pen_arrow(f, c, (150, 1230), (150, 690), (t - T('d12', 'way') + .1) / .5, 610, 12)
def sK(f, c, t):          # there is more: the two videos, taped up
    a = AT['K']; put(f, c, disc(330), 160, 1250, 1, 0, -.8); u = ease((t - a - .05) / .45); sx = -900 + 1440 * u; put(f, c, sheet(1400, 300, DEEP, 291, 'tb'), sx, 320, 1, -1.5, .5, lift=1.4); phrase(f, c, rw('d13', 0, None, (ix('d13', 'more'),), 46, 860), sx, 215, t, 46, d=.5, col=CREAM, gap=1.02)
    t1, t2 = st('d14') - .2, T('d14', 'hand') - .15; put(f, c, thumb('/mnt/user-data/outputs/video/Thumbnail main.jpg', 720), 520, 760, 1, 2, 0, land=t - t1); put(f, c, thumb('/mnt/user-data/outputs/video/Thumbnail hand-cam.jpg', 720), 560, 1190, 1, -2, .1, land=t - t2)
    put(f, c, tape(), 180, 580, 1, -30, .2, op=c01((t - t1 - .45) / .1)); put(f, c, tape(170, 52, 2), 900, 1010, 1, 28, .2, op=c01((t - t2 - .45) / .1)); typed(f, c, 'FULL VIDEO', 770, 962, t - t1 - .5, 28, 2); typed(f, c, 'HAND CAM', 320, 1392, t - t2 - .5, 28, -2)
    phrase(f, c, rw('d14', ix('d14', 'on'), None, (ix('d14', 'channel'),), 44, 700), 540, 1440, t, 44)
SC = dict(A=sA, B=sB, C=sC, D=sD, E=sE, F=sF, G=sG, H=sH, I=sI, J=sJ, K=sK)
def picture(t):
    t = max(0.0, t); c = cam(t); f = base2(c)
    for s in ORDER:
        if t >= DEP[s] - .05 and abs(c['x'] - ST[s][0] - 540) < 1500 and abs(c['y'] - ST[s][1] - 960) < 2300: SC[s](f, local(c, *ST[s]), t)
    return finish(f)
def frame(n):
    t = n / FPS
    if any(a <= t <= b for a, b in TRAVEL): return np.mean([picture(t + (i - 2) / 5 / FPS * .8).astype(np.float32) for i in range(5)], 0).astype(np.uint8)
    return picture(t)

# ---------------------------------------------------------------- sound: the voice and a recorded sound for every move. No music.
SFD3 = ['/home/claude/w/sfx3/', '/home/claude/w/shorts/sfx2/', '/home/claude/w/sfx/']
def find3(n): c = [x for d in SFD3 for x in glob.glob(d + '*' + n + '*')]; assert c, n; return sorted(c, key=len)[0]
def wav(path, x, ch=1):
    with wave.open(path, 'wb') as w: w.setnchannels(ch); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
def engine(dur):          # recorded engine loops (CC0) under the opening print: a steady note that rises a little, then falls away as the print is pulled off
    t = np.arange(int(dur * SR)) / SR; p = np.interp(t, [0, dur * .75, dur], [1.15, 1.45, 1.0]); ph = np.cumsum(p); e = np.zeros(len(t))
    for name, g, k in (('engine-soun--loop_3_0', 1.0, 1.0), ('engine-soun--loop_1_0', .55, 1.0), ('engine-soun--loop_3_0', .35, 2.0)):
        x = rd(find3(name)); m = int(.02 * SR); x = x[m:-m]; f_ = int(.015 * SR); w = np.linspace(0, 1, f_); x = np.concatenate([x[f_:-f_], x[-f_:] * (1 - w) + x[:f_] * w]); i = (ph * k) % (len(x) - 1); i0 = i.astype(int); fr = i - i0; e += g * (x[i0] * (1 - fr) + x[i0 + 1] * fr)
    return e * np.interp(t, [0, .08, dur - .7, dur], [0, 1, 1, 0])
def sound():
    n = int(SR * DUR) + 1; v = np.zeros(n)
    for l, _ in LINES:
        x = rd(PL[l]['file'], f'atempo={TEMPO}'); x = x / (np.sqrt((x[np.abs(x) > .02] ** 2).mean()) + 1e-9) * .10; x = np.tanh(x / .9) * .9; f_ = int(.006 * SR); x[:f_] *= np.linspace(0, 1, f_); x[-f_:] *= np.linspace(1, 0, f_); i = int(PL[l]['t0'] * SR); x = x[:n - i]; v[i:i + len(x)] += x
    wav(OUT + '/voice.wav', v); v = rd(OUT + '/voice.wav', 'highpass=f=75,acompressor=threshold=-22dB:ratio=2.2:attack=6:release=140:makeup=1.5'); v = np.pad(v, (0, max(0, n - len(v))))[:n]; vr = np.sqrt((v[np.abs(v) > .02] ** 2).mean()); vp = np.abs(v).max(); F = np.zeros(n); Lg = []
    def put_(t, name, db, af=None, cap=True, cut=None):
        x = rd(find3(name), af); x = x[:int(cut * SR)] if cut else x
        if cut: f_ = int(.02 * SR); x[-f_:] *= np.linspace(1, 0, f_)
        x = x / (np.abs(x).max() + 1e-9); r = np.sqrt((x[np.abs(x) > .05] ** 2).mean()); g = vr * 10 ** (db / 20) / r; g = min(g, vp * 10 ** (-10 / 20)) if cap else g; i = int(max(0, t) * SR); x = x[:max(0, n - i)] * g; F[i:i + len(x)] += x; Lg.append((round(t, 2), name, db))
    land = lambda t, k=0: put_(t, 'sfx--paper_02' if k % 2 == 0 else 'sfx--paper_01', -17); pinp = lambda t: put_(t, 'pop-3-pop-sounds--pop2', -17); penp = lambda t, d=.3: put_(t, 'pencil-sounds--pencil_write.', -14, cut=d)
    big = lambda t: put_(t + .05, 'rollover6', -15); stampp = lambda t, db=-11: put_(t, 'sfx--hit_04', db); swi = lambda t, db=-18: put_(t, 'swishes-sound-pack--swish-9', db); low = lambda t, db=-14: put_(t, 'synthetic_explosion_1.', db, 'lowpass=f=230'); thud = lambda t, db=-15: put_(t, 'sfx--hit_02', db)
    def typ(t, k=5):
        for i in range(k): put_(t + i * .07, 'sound-effects-bu--click4', -24)
    # A: the game is there at once, with its engine low under the voice; then it is pulled away
    tb = T('d1', 'but') - .25; e = engine(tb + .5); e = e / (np.sqrt((e ** 2).mean()) + 1e-9) * vr * 10 ** (-13 / 20); F[:len(e)] += e; put_(0, 'sfx--slam_03', -10, 'lowpass=f=900', cap=False); land(.02); typ(.2, 6); big(T('d1', 'always')); put_(tb - .05, 'qubodup-megaswosh2', -12); penp(tb + .2, .55); low(T('d1', 'never') + .05, -13); big(T('d1', 'never'))
    for s_ in ORDER[1:]: put_(DEP[s_] + .05, 'qubodup-megaswosh1' if ORDER.index(s_) % 2 else 'qubodup-megaswosh2', -14)          # the camera travels
    for j, w in enumerate(('bigger', 'more', 'powerful')): tl = T('d2', w) - .12; land(tl + .45, j); thud(tl + .45, -16 + 2 * j)
    typ(T('d2', 'bigger') + .2, 3); typ(T('d2', 'powerful') + .2, 5); big(T('d2', 'machines')); typ(T('d2', 'than'), 8)
    for j, w in enumerate(('heat', 'waiting', 'storage')): land(T('d2', w) - .1 + .45, j)
    [penp(T('d2', 'heat') + .2 + .08 * i, .18) for i in range(3)]; [put_(T('d2', 'waiting') + .45 + .16 * i, 'sound-effects-bu--click1', -19) for i in range(3)]; stampp(T('d2', 'full') + .02)
    b = st('d3') - .2; put_(b, 'sfx--paper_04', -14); big(T('d3', 'now')); low(T('d3', 'now') + .05, -15); big(T('d3', 'play')); tg = T('d3', 'game') - .15; land(tg + .45); pinp(tg + .45)
    for j, w in enumerate(('ios', 'android')): land(T('d3', w) - .1 + .45, j); swi(T('d3', w) - .05)
    a = AT['D']; land(a + .35); typ(a + .3, 8)
    for j, w in enumerate(('system', 'gpus', 'else', 'streaming')): tl = TX('d3', 'no', j) - .15; land(tl + .42, j); typ(tl + .15, 5); penp(T('d3', w), .2); stampp(T('d3', w) + .14, -12)
    tf = T('d3', 'fully'); land(tf + .35, 1); big(T('d3', 'locally')); penp(T('d3', 'locally') + .25, .4)
    a = AT['E']; land(a + .4); put_(a + .45, 'shutter-camera--photo.', -15); pinp(a + .5); pinp(a + .6); big(T('d4', 'word')); typ(T('d5', 'real'), 8); typ(T('d5', 'real') + .5, 8); put_(T('d5', 'real') + .02, 'sfx--slam_01', -10); low(T('d5', 'real') + .02, -12); big(T('d5', 'entirely'))
    a = AT['F']; land(a + .45); pinp(a + .45)
    for j, w in enumerate(('hidden', 'assisting')): land(T('d6', 'nothing', j) - .1 + .45, j); penp(T('d6', w) + .15, .25)
    b = T('d6', 'every') - .15; land(b + .45, 1); typ(b + .35, 8); penp(T('d6', 'tested'), .24); stampp(T('d6', 'measured') + .02)
    a = AT['G']; put_(a - .3, 'sfx--paper_04', -14); land(a + .45); pinp(a + .5); pinp(a + .55); big(T('d7', 'beautifully')); low(T('d7', 'beautifully') + .05, -13); penp(T('d7', 'beautifully') + .35, .4)
    tr = T('d8', 'rich') - .2; [land(tr + 2.72 * j + .35, j) for j in range(3)]; typ(T('d8', 'rich'), 5); penp(T('d8', 'detail') + .15, .4); ts = T('d8', 'motion') - .1; [swi(ts + .07 * j + .3, -20) for j in range(4)]; typ(T('d8', 'smooth') - .1, 5)
    tb2 = T('d8', 'built') - .2; land(tb2 + .45, 1); typ(tb2 + .35, 8); penp(T('d8', 'efficiently') - .2, .5); penp(T('d8', 'limit') - .35, .3); swi(T('d8', 'never') - .1, -16); put_(T('d8', 'never') + .45, 'sound-effects-bu--click1', -17); [penp(T('d8', 'hours') + .12 * j, .1) for j in range(6)]; typ(T('d8', 'hours') + .15, 6)
    a = AT['I']; land(a + .45); typ(a + .45, 8); big(T('d9', 'storage')); penp(T('d9', 'taken') + .1, .3); typ(T('d9', 'care'), 5); b = st('d10') - .2; put_(b + .2, 'swishes-sound-pack--swishprev.', -20, cut=.6); land(b + .5, 1); tf = T('d10', 'files'); pinp(tf + .15); [swi(tf + .1 + .28 * i, -21) for i in range(6)]; stampp(T('d10', 'private') + .05); typ(T('d10', 'designed'), 8); big(T('d10', 'everything'))
    a = AT['J']; land(a + .45); pinp(a + .45); typ(T('d11', 'games') - .1, 8)
    for j, w in enumerate(('big', 'heat', 'storage')): land(T('d11', w) - .1 + .45, j); thud(T('d11', w) - .1 + .45, -14)
    tp = T('d11', 'players') - .3; land(tp + .45, 1); typ(tp + .35, 6); tc = T('d12', 'clear') - .12; [put_(tc + .08 * j - .05, 'qubodup-megaswosh1' if j % 2 == 0 else 'qubodup-megaswosh2', -13) for j in range(3)]; big(T('d12', 'clear')); low(T('d12', 'clear') + .05, -13); penp(T('d12', 'way') - .1, .5); penp(T('d12', 'every') + .2, .25)
    a = AT['K']; put_(a, 'sfx--paper_04', -14); big(T('d13', 'more')); t1, t2 = st('d14') - .2, T('d14', 'hand') - .15; land(t1 + .45); land(t2 + .45, 1); put_(t1 + .45, 'shutter-camera--photo.', -17); pinp(t1 + .45); pinp(t2 + .45); swi(t2 + .5); typ(t1 + .5, 5); typ(t2 + .5, 4); big(T('d14', 'channel')); low(T('d14', 'channel') + .08, -14)
    m = np.clip(v + F, -1, 1); wav(OUT + '/mix_raw.wav', np.stack([m, m], 1), 2)
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', OUT + '/mix_raw.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr; j = json.loads(r[r.rindex('{'):r.rindex('}') + 1])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', OUT + '/mix_raw.wav', '-af', f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true", '-ar', str(SR), OUT + '/mix.wav'], check=True)
    json.dump(Lg, open(OUT + '/sounds.json', 'w')); print(len(Lg), 'sounds; loudest effect vs voice peak', round(20 * math.log10(np.abs(F[int(.5 * SR):]).max() / vp), 1), 'dB; before levelling', j['input_i'], 'LUFS, LRA', j['input_lra'])
if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'sheet':
        ts = [float(x) for x in sys.argv[2:]]; ims = [cv2.resize(picture(t), (324, 576), interpolation=cv2.INTER_AREA) for t in ts]; rows = [np.hstack(ims[i:i + 8] + [np.zeros_like(ims[0])] * (8 - len(ims[i:i + 8]))) for i in range(0, len(ims), 8)]; cv2.imwrite(HERE + '/tmp/sheet2.jpg', np.vstack(rows), [1, 84]); print(len(ims))
    if mode == 'one': cv2.imwrite(HERE + '/tmp/one2.jpg', picture(float(sys.argv[2])), [1, 92])
    if mode == 'times': print({s: round(AT[s], 2) for s in ORDER}, 'end of speech', round(en('d14'), 2), 'film', TOTAL)
    if mode == 'render':
        a, b = int(sys.argv[2]), int(sys.argv[3]); o = f'{OUT}/part_{a:05d}.mp4'
        ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p', o + '.tmp.mp4'], stdin=subprocess.PIPE)
        for n in range(a, b): ff.stdin.write(frame(n).tobytes())
        ff.stdin.close(); assert ff.wait() == 0; os.replace(o + '.tmp.mp4', o); print('made', o)
    if mode == 'sound': sound()
    if mode == 'join':
        ps = sorted(glob.glob(OUT + '/part_*.mp4')); ps = [p for p in ps if not p.endswith('.tmp.mp4')]; open(OUT + '/list.txt', 'w').write(''.join(f"file '{p}'\n" for p in ps)); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', OUT + '/list.txt', '-c', 'copy', OUT + '/video.mp4'], check=True); sound()
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', OUT + '/video.mp4', '-i', OUT + '/mix.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-t', str(TOTAL), '-movflags', '+faststart', OUT + '/final.part.mp4'], check=True); os.replace(OUT + '/final.part.mp4', OUT + '/final.mp4'); os.remove(OUT + '/video.mp4'); print('made', OUT + '/final.mp4')
