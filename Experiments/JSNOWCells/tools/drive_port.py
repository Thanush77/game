"""SALTLINE's car (DriveCar in Sources/Drive.swift), the same equations in Python, to try it without a phone.
  python3 drive_port.py            the numbers (dry road, and the game's daylight road)
  python3 drive_port.py stress     400 random drives on each road: does it ever spin, is any number ever not a number
Left out here: sound, heat of the brakes, wheel angles as drawn. Everything else is line for line; keep the two alike.
(24 December: the class as written in Drive.swift was turned into C++ by a script and driven beside this one, 40 random drives of 4 s: 14 mm apart at the end.)"""
import math, sys, random
def clamp(x, a, b): return a if x < a else (b if x > b else x)
class Car:
    m = 1320.0; iz = 2100.0; a = 1.38; b = 1.30; h = 0.44; g = 9.81; track = 1.85
    muDry = 1.48; muRear = 1.06; brakeMax = 24000.0; cdA = 0.55; clA = 1.9; wheelR = 0.345
    slipX = 0.09; slipF = 0.125; slipR = 0.108; tyreC = 1.45; tyreB = math.tan(math.pi / 2 / 1.45); sens = 0.12
    ratios = [3.15, 2.25, 1.72, 1.36, 1.12, 0.94]; finalDrive = 3.65
    torqueAt = [260, 330, 420, 500, 545, 570, 575, 550, 480]          # N m at 0, 1000 ... 8000 revs a minute
    ms = 1180.0; ixx = 420.0; iyy = 1650.0; kF = 38800.0; kR = 43900.0; dF = 3300.0; dR = 3450.0; arbF = 45000.0; kTyre = 280000.0
    def __init__(s):
        s.x = 0.0; s.y = 0.0; s.yaw = 0.0; s.u = 0.0; s.v = 0.0; s.r = 0.0; s.steer = 0.0; s.ax = 0.0; s.ay = 0.0; s.axNow = 0.0; s.ayNow = 0.0
        s.wet = 0.0; s.gravelL = 0.0; s.gravelR = 0.0; s.assist = 1.0; s.tc = 1.0; s.abs = 1.0; s.gearNow = 1; s.rpm = 900.0; s.shiftT = 0.0; s.blipT = 0.0
        s.w = [0.0] * 4; s.thP = 0.0; s.brP = 0.0; s.absT = 0.0; s.stillT = 0.0; s.parked = False; s.absOn = False; s.tcOn = False; s.escOn = False; s.wheelSlip = 0.0; s.engineTorque = 0.0; s.hit = 0.0
        s.heave = 0.0; s.heaveV = 0.0; s.pitchB = 0.0; s.pitchV = 0.0; s.rollB = 0.0; s.rollV = 0.0; L = s.a + s.b
        f = s.m * s.g * s.b / L * 0.5; q = s.m * s.g * s.a / L * 0.5; s.rest = [f, f, q, q]; s.load = list(s.rest); s.travel = [0.0] * 4; s.road = [0.0] * 4; s.bank = 0.0
        s.railOn = False; s.railP = (0.0, 0.0); s.railN = (0.0, 1.0); s.railGap = 0.0; s.halfL = 2.3; s.halfW = 1.0; s.railPush = 0.0
    def lock(s, au): return 0.5 / (1 + (au / 10) ** 1.2)
    def shape(s, rho): return math.sin(s.tyreC * math.atan(s.tyreB * rho))
    def torque(s, rpm):
        if rpm > 8200: return 0.0
        k = clamp(rpm / 1000, 0, 7.999); i = int(k); return s.torqueAt[i] + (s.torqueAt[i + 1] - s.torqueAt[i]) * (k - i)
    def slide(s, tail, au): return clamp((abs(tail) - 0.06) / 0.06, 0, 1) * clamp((au - 6) / 5, 0, 1) * s.assist          # how far the rear tyres are past their grip: 0 to 1
    def advance(s, dt, th, br, st):
        s.bank += dt; n = int(s.bank * 120 + 0.01); n = min(n, 12); s.bank = max(0.0, s.bank - n / 120)
        if s.bank > 1 / 120: s.bank = 0.0
        for _ in range(n * 4): s.step(1 / 480, th, br, st)
    def step(s, dt, th, br, steerIn):
        L = s.a + s.b; sg = 1.0 if s.u >= 0 else -1.0; au = abs(s.u)
        s.thP += clamp(th - s.thP, -14 * dt, 10 * dt); s.brP += clamp(br - s.brP, -14 * dt, 8 * dt); th = s.thP; br = s.brP          # a foot takes a tenth of a second
        # steering
        sIn = clamp(steerIn, -1, 1); target = sIn * s.lock(au); flow = math.atan2(s.v + s.a * s.r, max(au, 3)); beta = abs(math.atan2(s.v, max(au, 3)))
        w = clamp((beta - 0.05) / 0.09, 0, 1); w = w * w * (3 - 2 * w)
        if s.u > 6:
            target += (1 - abs(sIn)) * w * clamp(flow, -0.42, 0.42) * s.assist; lim = s.slipF * (0.95 + 0.7 * (1 - s.assist))
            # (when the tail slides, the wheel is not let turn it further round: it is turned a little against the slide)
            tail = math.atan2(s.v - s.b * s.r, max(au, 2.5)); held = 1 - 1.4 * s.slide(tail, au)
            target = clamp(target, flow - lim * (held if tail > 0 else 1), flow + lim * (held if tail < 0 else 1))
        rate = 2.4 + 2.6 * w; s.steer += clamp(target - s.steer, -rate * dt, rate * dt)
        # what each tyre carries: the springs' push, and what the wheels and axles themselves move over
        un = s.m - s.ms; dl = un * s.axNow * s.h / L * 0.5; ds = un * s.ayNow * s.h / s.track * 0.5
        fz = [max(0.0, s.load[0] - dl - ds), max(0.0, s.load[1] - dl + ds), max(0.0, s.load[2] + dl - ds), max(0.0, s.load[3] + dl + ds)]
        base = s.muDry * (1 - 0.22 * s.wet); surf = [1 - 0.35 * s.gravelL, 1 - 0.35 * s.gravelR]
        cap = [base * surf[i % 2] * (1 if i < 2 else s.muRear) * clamp(1 - s.sens * (fz[i] / s.rest[i] - 1), 0.7, 1.12) * fz[i] for i in range(4)]
        # how each tyre moves over the road
        c = math.cos(s.steer); n = math.sin(s.steer); half = s.track * 0.5; vl = [0.0] * 4; vt = [0.0] * 4; den = [0.0] * 4; nx = [0.0] * 4; ny = [0.0] * 4; room = [0.0] * 4
        for i in range(4):
            X = s.a if i < 2 else -s.b; Y = half if i % 2 == 0 else -half; vx = s.u - Y * s.r; vy = s.v + X * s.r
            if i < 2: vl[i] = vx * c + vy * n; vt[i] = vy * c - vx * n
            else: vl[i] = vx; vt[i] = vy
            den[i] = max(abs(vl[i]), 2.5); nx[i] = (s.w[i] * s.wheelR - vl[i]) / den[i] / s.slipX; ny[i] = -vt[i] / den[i] / (s.slipF if i < 2 else s.slipR)
            q = s.shape(min(abs(ny[i]), 1.0)); room[i] = cap[i] * math.sqrt(max(1 - q * q, 0.03))
        bend = min(1.0, abs(s.ayNow) / 3) * (1 - abs(s.gravelL - s.gravelR)); lowF = min(room[0], room[1]); lowR = min(room[2], room[3])
        hold = [lowF + (room[0] - lowF) * bend, lowF + (room[1] - lowF) * bend, lowR + (room[2] - lowR) * bend, lowR + (room[3] - lowR) * bend]
        # stability control
        ar = math.atan2(s.v - s.b * s.r, max(au, 2.5)); e = s.slide(ar, au); s.escOn = e > 0.05
        # engine and gearbox
        drive = 0.0; bf = 0.0; bb = 0.0; s.absOn = False; s.tcOn = False; s.wheelSlip = 0.0; s.blipT = max(0, s.blipT - dt); ratio = s.ratios[s.gearNow - 1] * s.finalDrive
        s.stillT = s.stillT + dt if (au < 0.3 or s.u < 0) and br > 0.1 and th < 0.1 else 0.0
        back = s.stillT > 0.45 and not s.parked
        if back:
            drive = -4500 * s.wheelR * br if s.u > -8 else 0.0; s.gearNow = 1; s.rpm += (1800 - s.rpm) * min(1, dt * 6); s.engineTorque = 0.0
        else:
            wr = au / s.wheelR * 9.5493; s.shiftT = max(0, s.shiftT - dt)
            if s.shiftT == 0:
                fd = s.finalDrive; k = s.gearNow; up = wr * s.ratios[k - 1] * fd; dn = wr * s.ratios[k - 2] * fd if k > 1 else 0; nxt = wr * s.ratios[k] * fd if k < 6 else 0; dnAt = 6200 if br > 0.1 else 4300
                if k < 6 and up > 7700: s.gearNow += 1; s.shiftT = 0.09
                elif k > 1 and dn < dnAt: s.gearNow -= 1; s.shiftT = 0.07; s.blipT = 0.16
                elif k < 6 and th < 0.4 and br < 0.1 and up > 5200 and nxt > 3000: s.gearNow += 1; s.shiftT = 0.09
                elif k > 1 and th > 0.85 and dn < 6800: s.gearNow -= 1; s.shiftT = 0.07; s.blipT = 0.16
            ratio = s.ratios[s.gearNow - 1] * s.finalDrive; turning = max(0.0, (s.w[2] + s.w[3]) * 0.5) * 9.5493
            want = max(900 + 2600 * th * max(0, 1 - au / 9), turning * ratio); s.rpm += (want - s.rpm) * min(1, dt * (30 if s.blipT > 0 else 14))
            cut = 0.1 if s.shiftT > 0 else 1.0; given = th * s.torque(s.rpm) * cut * (1 - 0.6 * e); s.engineTorque = given; drive = given * ratio * 0.9
            if s.u > 1: closed = max(0, 1 - th / 0.15); inner = 1 - 0.8 * min(1, abs(s.ayNow) / 8); drive -= (25 + 0.011 * s.rpm) * ratio * closed * inner
            bf = br * s.brakeMax * 0.62 * 0.5 * s.wheelR; bb = br * s.brakeMax * 0.38 * 0.5 * s.wheelR * (1 - 0.5 * min(1, abs(s.ayNow) / 8))
        s.absT += dt
        inertia = 1.6 + 0.06 * ratio * ratio; share = [0.0, 0.0, 0.0, 0.0]
        lk = clamp(150 * (s.w[2] - s.w[3]), -(60 + 0.2 * abs(drive)), 60 + 0.2 * abs(drive))
        FX = 0.0; FY = 0.0; MZ = 0.0; s.F = []
        for i in range(4):
            X = s.a if i < 2 else -s.b; Y = half if i % 2 == 0 else -half; I = 1.5 if i < 2 else inertia; Td = 0.0; Tb = bf if i < 2 else bb
            if i >= 2:
                Td = drive * 0.5
                if s.tc > 0 or drive < 0:
                    over = clamp((abs(nx[i]) - 1.2) * 1.5, 0, 0.95); most = (0.98 * hold[i] * (1 - over) + 40) * s.wheelR * (1 + 4 * (1 - s.tc))
                    if Td > most: s.wheelSlip = max(s.wheelSlip, Td / max(most, 1) - 1); Td = most; s.tcOn = True
                    elif Td < -most: Td = -most
                Td += -lk if i == 2 else lk
            if Tb > 0:
                over = clamp((-nx[i] * (1 if vl[i] >= 0 else -1) - 1.2) * 2, 0, 0.9); pulse = 0.80 + 0.03 * math.sin(s.absT * 75 + 1.9 * (i % 2)); most = pulse * hold[i] * (1 - over) * s.wheelR * (1 + 4 * (1 - s.abs))
                if Tb > most and au > 2: Tb = most; s.absOn = True
            if e > 0 and i == (0 if ar < 0 else 1): Tb += e * 0.6 * cap[i] * s.wheelR
            rho = math.sqrt(nx[i] * nx[i] + ny[i] * ny[i]) + 1e-4; K = cap[i] * s.shape(rho) / rho; kx = K / s.slipX / den[i]; R = s.wheelR
            soft = I + dt * R * R * kx; w1 = (I * s.w[i] + dt * (Td + R * kx * vl[i])) / soft
            if Tb > 0: d = dt * Tb / soft; w1 = max(0.0, w1 - d) if w1 > 0 else min(0.0, w1 + d)
            s.w[i] = w1; fx = kx * (w1 * R - vl[i]); fy = K * ny[i]; tot = math.sqrt(fx * fx + fy * fy)
            if tot > cap[i] and tot > 0: fx *= cap[i] / tot; fy *= cap[i] / tot
            s.F.append((fx, fy, fz[i], cap[i], rho))
            if i < 2: bx = fx * c - fy * n; by = fx * n + fy * c
            else: bx = fx; by = fy
            bx -= (47 + 340 * (s.gravelL if i % 2 == 0 else s.gravelR)) * sg * min(1, au / 0.3)          # rolling, and the drag of stones
            FX += bx; FY += by; MZ += X * by - Y * bx
        FX -= 0.5 * 1.225 * s.cdA * s.u * au
        s.axNow = FX / s.m; s.ayNow = FY / s.m
        s.u += (FX / s.m + s.v * s.r) * dt; s.v += (FY / s.m - s.u * s.r) * dt; s.r += MZ / s.iz * dt
        s.rail(dt)
        if au < 0.25 and th < 0.02 and not back:             # standing: every part of it comes to rest and stays there
            k = max(0, 1 - 12 * dt); s.u *= k; s.v *= k; s.r *= k
            if abs(s.u) < 0.004 and abs(s.v) < 0.004 and abs(s.r) < 0.004: s.u = 0.0; s.v = 0.0; s.r = 0.0; s.w = [0.0] * 4; s.axNow = 0.0; s.ayNow = 0.0
        e8 = min(1, dt * 8); s.ax += (s.axNow - s.ax) * e8; s.ay += (s.ayNow - s.ay) * e8
        cy = math.cos(s.yaw); sy = math.sin(s.yaw); s.x += (cy * s.u - sy * s.v) * dt; s.y += (sy * s.u + cy * s.v) * dt; s.yaw += s.r * dt
        s.springs(dt)
    def rail(s, dt):
        """The rails: two lines railGap metres either side of the road's middle (railP a point on it, railN its left-hand normal).
        A corner of the car that nears one is braked so that it comes to rest just at the steel: over 60 ms, whatever its speed."""
        s.railPush = 0.0
        if not s.railOn: return
        cy = math.cos(s.yaw); sy = math.sin(s.yaw); nx, ny = s.railN; mx = nx * cy + ny * sy; my = ny * cy - nx * sy       # the normal in the car's own axes
        mid = (s.x - s.railP[0]) * nx + (s.y - s.railP[1]) * ny; tx = my; ty = -mx                  # (tx, ty): along the rail, in the car's axes
        for i in range(4):
            X = s.halfL if i < 2 else -s.halfL; Y = s.halfW if i % 2 == 0 else -s.halfW; at = mid + X * mx + Y * my; side = 1.0 if at > 0 else -1.0
            gap = s.railGap - at * side; vx = s.u - Y * s.r; vy = s.v + X * s.r; out = (vx * mx + vy * my) * side
            reach = clamp(0.03 * out, 0.0, 0.45)
            if gap > reach: continue
            arm = (X * my - Y * mx) * side; heavy = 1 / (1 / s.m + arm * arm / s.iz)
            if out > 0: acc = min(out / dt, out * out / (2 * max(gap, 0.0001)))
            else: acc = 0.0
            if gap < 0: acc += clamp((0.25 * min(1, -gap / 0.05) + out) / dt, 0, 40) if out > -0.25 else 0.0      # leaning on it: eased back off, never thrown
            if acc <= 0: continue
            j = heavy * acc * dt; along = vx * tx + vy * ty; armT = X * ty - Y * tx; heavyT = 1 / (1 / s.m + armT * armT / s.iz); f = clamp(-along * heavyT * 0.5, -0.28 * j, 0.28 * j)
            px = -side * mx * j + tx * f; py = -side * my * j + ty * f
            s.u += px / s.m; s.v += py / s.m; s.r += (X * py - Y * px) / s.iz; s.railPush = max(s.railPush, acc); s.railSide = side; s.railFront = i < 2
            s.axNow += px / s.m / dt * 0.3; s.ayNow += py / s.m / dt * 0.3; s.hit = max(s.hit, min(1, out / 5)) if out > 0.4 else s.hit
    def springs(s, dt):
        L = s.a + s.b; hw = s.track * 0.5; xs = (s.a, s.a, -s.b, -s.b); ys = (hw, -hw, hw, -hw); axs = clamp(s.axNow, -25, 25); ays = clamp(s.ayNow, -25, 25)
        down = 0.5 * 1.225 * s.clA * s.u * s.u; fz = -down; my = down * (0.55 * s.b - 0.45 * s.a) + s.ms * axs * s.h; mx = s.ms * ays * s.h + s.engineTorque * 0.9
        twist = s.engineTorque * 0.9 / s.track                        # (the engine rocks the body; the axle it drives hangs on the same body, so the tyres do not feel it)
        tilt = (s.road[0] - s.road[1]) / s.track; bar = s.arbF * (s.rollB - tilt); mx -= bar
        for i in range(4):
            k = s.kF if i < 2 else s.kR; d = s.dF if i < 2 else s.dR; c = s.road[i] - (s.heave + xs[i] * s.pitchB + ys[i] * s.rollB); cv = -(s.heaveV + xs[i] * s.pitchV + ys[i] * s.rollV)
            f = k * c + d * cv
            if c > 0.045: f += 3 * k * (c - 0.045)
            elif c < -0.06: f += 3 * k * (c + 0.06)
            fz += f; my += xs[i] * f; mx += ys[i] * f; bf = -bar / s.track if i == 0 else (bar / s.track if i == 1 else 0.0)
            s.travel[i] = c; s.load[i] = max(0.0, s.rest[i] + f + bf + (twist if i % 2 == 0 else -twist) * (0.597 if i < 2 else 0.403))
        s.heaveV += fz / s.ms * dt; s.pitchV += my / s.iyy * dt; s.rollV += mx / s.ixx * dt
        s.heave = clamp(s.heave + s.heaveV * dt, -0.09, 0.09); s.pitchB = clamp(s.pitchB + s.pitchV * dt, -0.07, 0.07); s.rollB = clamp(s.rollB + s.rollV * dt, -0.09, 0.09)
# ---------------------------------------------------------------- the tests
F = 1 / 120
def new(kmh=0.0, wet=0.0):
    c = Car(); c.wet = wet; c.u = kmh / 3.6; c.w = [c.u / c.wheelR] * 4
    while c.gearNow < 6 and c.u / c.wheelR * 9.5493 * c.ratios[c.gearNow - 1] * c.finalDrive > 7000: c.gearNow += 1
    for _ in range(960 if kmh else 0): c.springs(1 / 480)
    return c
def deg(x): return x * 57.29578
def slipDeg(c): return deg(math.atan2(c.v, max(abs(c.u), 1)))
def keep(c, kmh): return clamp((kmh / 3.6 - c.u) * 0.4 + 0.1, 0, 1)
class Thumb:                                     # an arrow held or not, eased as DriveMode.advance eases it
    def __init__(s): s.a = 0.0
    def __call__(s, want, sp=0.0):
        q = min(1, abs(sp) / 55)
        if abs(want) > abs(s.a) + 1e-4 and want * s.a >= 0: s.a += (want - s.a) * (1 - math.exp(-F / (0.35 + 0.1 * q)))
        else: s.a += clamp(want - s.a, -F * (5 - q), F * (5 - q))
        return s.a
def numbers(wet):
    out = []; say = lambda n, v, lo=None, hi=None: out.append((n, v, lo, hi))
    c = new(0, wet); t = 0; t100 = t200 = None; squat = 0; shifts = []; g0 = 1
    while t < 30 and t200 is None:
        c.advance(F, 1, 0, 0); t += F; squat = max(squat, deg(c.pitchB))
        if c.gearNow != g0: shifts.append('%d>%d at %.0f' % (g0, c.gearNow, c.u * 3.6)); g0 = c.gearNow
        if t100 is None and c.u * 3.6 >= 100: t100 = t
        if c.u * 3.6 >= 200: t200 = t
    say('0 to 100 km/h, s', t100, 3.2, 3.8); say('0 to 200 km/h, s', t200); say('sideways in that run, m', abs(c.y), 0, 0.3); say('most squat, degrees', squat, 0.2, 1.5); print('  gears:', ', '.join(shifts))
    while t < 70: c.advance(F, 1, 0, 0); t += F
    say('top speed, km/h', c.u * 3.6)
    for v in (100, 200):
        c = new(v, wet); x = c.x; dive = 0; pk = 0
        while c.u > 0.05 and c.x < 900: c.advance(F, 0, 1, 0); dive = min(dive, deg(c.pitchB)); pk = max(pk, -c.ax / 9.81)
        say('%d to 0, m' % v, c.x - x, *((32, 38) if v == 100 else (None, None))); say('  most g', pk); say('  most dive, degrees', -dive)
    for v in (60, 100, 150):
        c = new(v, wet); gs = []; sl = 0; roll = 0; rs = []
        for k in range(120 * 7):
            c.advance(F, keep(c, v), 0, 1)
            if k > 480: gs.append(abs(c.ayNow) / 9.81); sl = max(sl, abs(slipDeg(c))); roll = max(roll, abs(deg(c.rollB))); rs.append(c.r)
        say('steady bend from %d (now %.0f km/h), g' % (v, c.u * 3.6), sum(gs) / len(gs), 1.2, 1.5); say('  slip, roll degrees', sl); say('  roll', roll)
        if v == 100: say('  loads: inner / outer front', c.F[0][2]); say('  ', c.F[1][2]); say('  yaw rate wavers by, %', (max(rs) - min(rs)) / (sum(rs) / len(rs)) * 100, 0, 3)
    # 250 km/h: straight, then a jab of the wheel; what is left of the yaw a second and two later; crossings of nought
    c = new(250, wet); th = Thumb(); ys = []
    for k in range(480): c.advance(F, keep(c, 250), 0, th(1 if 60 <= k < 90 else 0, c.u)); ys.append(c.r)
    pk = max(abs(y) for y in ys); after = ys[90:]; cross = sum(1 for p, q in zip(after, after[1:]) if p * q < 0 and max(abs(p), abs(q)) > 0.01 * pk)
    say('250 km/h, a quarter-second jab: most yaw rate, deg/s', deg(pk)); say('  left of it after 1 s, %', max(abs(y) for y in ys[210:]) / pk * 100, 0, 5); say('  swings back and forth', cross, 0, 2); say('  heading turned, degrees', deg(c.yaw)); say('  speed held', c.u * 3.6)
    # the same with the road's waves under the wheels: does anything build up
    c = new(250, wet); big = 0; late = 0
    for k in range(1200):
        c.road = [0.006 * math.sin(c.x * 0.41 + i) + 0.0025 * math.sin(c.x * 0.83 + 2 * i) for i in range(4)]; c.advance(F, keep(c, 250), 0, 0); q = abs(deg(c.r)); big = max(big, q if k < 600 else 0); late = max(late, q if k >= 600 else 0)
    say('250 km/h over waves: yaw rate first and last 5 s, deg/s', big); say('  ', late, 0, max(0.3, big * 1.3))
    # standing: with nothing pressed; after a stop with the brake kept on (parked)
    c = new(0, wet); [c.advance(F, 0, 0, 0.7) for _ in range(600)]; say('standing 5 s, moved, mm', math.hypot(c.x, c.y) * 1000, 0, 0.001)
    c = new(60, wet); c.parked = True
    for _ in range(720): c.advance(F, 0, 1, 0.3)
    x, y, yw, p = c.x, c.y, c.yaw, c.pitchB
    for _ in range(600): c.advance(F, 0, 1, 0.3)
    say('stopped, brake held: moved in 5 s, mm', math.hypot(c.x - x, c.y - y) * 1000 + abs(c.yaw - yw) * 1000, 0, 0.001); say('  body moves, degrees', abs(deg(c.pitchB - p)), 0, 0.01)
    # lift off and brake in a bend at 150; full power out of a slow bend
    for n, v, f in (('lift off in a bend at 150', 150, (0, 0)), ('full brake in a bend at 150', 150, (0, 1)), ('full power in a bend from 40', 40, (1, 0))):
        c = new(v, wet); th = Thumb(); w = 0
        for k in range(720):
            q = (keep(c, v), 0) if k < 300 else f; c.advance(F, q[0], q[1], th(1, c.u)); w = max(w, abs(slipDeg(c))) if k > 300 and c.u > 3 else w
        say(n + ': worst slip, degrees', w, 0, 9)
    for v in (50, 100, 200):
        c = new(v, wet); th = Thumb(); w = 0
        for k in range(360): c.advance(F, keep(c, v), 0, th(1 if k < 48 else (-1 if 60 <= k < 108 else 0), c.u)); w = max(w, abs(slipDeg(c)))
        say('lane change at %d: sideways m' % v, c.y); say('  slip', w, 0, 6); say('  heading left, degrees', deg(c.yaw), -2, 2)
    for v in (30, 60, 100, 200, 250):
        c = new(v, wet); th = Thumb()
        for k in range(300): c.advance(F, keep(c, v), 0, th(1 if k < 30 else 0, c.u))
        say('a quarter-second tap at %d turns it, degrees' % v, deg(c.yaw), 2, 7)
    # the rail, 3.3 m to the left: how far past it any corner goes, the biggest jump of the car's place and heading in one frame beyond its own motion
    for v, a in ((60, 4), (120, 8), (200, 15), (250, 25)):
        c = new(v, wet); c.railOn = True; c.railGap = 3.3; c.yaw = math.radians(a); most = -9; jump = 0; turn = 0; back = 0; frames = 0
        for k in range(480):
            x, y, yw = c.x, c.y, c.yaw; sp = math.hypot(c.u, c.v); c.advance(F, 0.3, 0, 0); q = c.y + c.halfL * abs(math.sin(c.yaw)) + c.halfW * abs(math.cos(c.yaw)); most = max(most, q - 3.3)
            jump = max(jump, math.hypot(c.x - x, c.y - y) - max(sp, math.hypot(c.u, c.v)) * F * 1.02); turn = max(turn, abs(deg(c.yaw - yw))); frames += c.railPush > 0; back = max(back, -(c.y - y) / F)
        say('rail at %d km/h, %d degrees: past the steel, mm' % (v, a), most * 1000, -99999, 50); say('  jump beyond its own motion, mm', jump * 1000, -9e9, 1); say('  most turn in a frame, degrees', turn, 0, 5); say('  thrown back at most, m/s', back, -9, 3); say('  speed after, km/h', c.u * 3.6)
    return out
def stress(wet, n=400, seed=7):
    rnd = random.Random(seed); worst = 0; o15 = o30 = bad = 0
    for k in range(n):
        v0 = rnd.choice((0, 30, 50, 80, 110, 150, 200, 250)); c = new(v0, wet); th = Thumb(); nxt = 0; want = 0; p = (0, 0); w = 0; gravel = rnd.random() < 0.25; step = rnd.choice((1, 1, 1, 2, 4))
        rails = rnd.random() < 0.4; c.railOn = rails; c.railGap = 5.5
        for q in range(960 // step):
            t = q * F * step
            if t >= nxt:
                nxt = t + rnd.choice((0.15, 0.3, 0.6, 1.2, 2.0)); want = rnd.choice((-1, -1, 0, 1, 1)); z = rnd.random(); p = (1, 0) if z < 0.45 else ((0, 1) if z < 0.7 else ((0, 0) if z < 0.85 else (1, 1)))
                if gravel: c.gravelL = rnd.choice((0, 1)); c.gravelR = rnd.choice((0, 1))
            a = [th(want, c.u) for _ in range(step)][-1]; c.advance(F * step, p[0], p[1], a)
            if not all(math.isfinite(g) for g in (c.u, c.v, c.r, c.x, c.y, c.heave, c.pitchB, c.rollB)) or abs(c.u) > 110: bad += 1; break
            if abs(c.u) > 5 and not rails: w = max(w, abs(deg(math.atan2(c.v, abs(c.u)))))
        if w > 30 and '-v' in sys.argv: print('   ', k, v0, 'gravel' if gravel else 'asphalt', '%.0f' % w, step)
        worst = max(worst, w); o15 += w > 15; o30 += w > 30
    print('wet %.1f: %d drives, worst slip %.1f degrees, over 15: %d, over 30 (a spin): %d, not a number or runaway: %d' % (wet, n, worst, o15, o30, bad)); return o30 + bad
if __name__ == '__main__':
    fail = 0
    if 'stress' in sys.argv:
        for wet in (0.0, 0.3, 0.85): fail += stress(wet)
    else:
        for wet in (0.0, 0.3):
            print('wet = %.1f' % wet)
            for n, v, lo, hi in numbers(wet):
                ok = '' if lo is None else ('ok' if lo <= v <= hi else 'OUT of %g to %g' % (lo, hi)); fail += ok.startswith('OUT'); print('  %-62s %10.3f  %s' % (n, v, ok))
    sys.exit(1 if fail else 0)
