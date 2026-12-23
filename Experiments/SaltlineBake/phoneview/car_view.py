"""The live car as the phone's shader lights it (Drive.swift, car_shade), in numbers and in a small picture, before any phone run.
A stand-in body (an ellipsoid: black paint, a glass crown, lamp strips across the tail) on a flat road, seen from the chase camera,
lit by a level's own header (sun, sky, exposure) and its own backdrop (sky.jpg + sky.json). Left: as drawn on the morning of
23 December (rain beads aside). Right: with the changes of that day (daylight lamps, the roadside band in the mirror with no cube
of the surroundings, the paint's sun lobe, the car's own shape as its shadow).
    python3 car_view.py SKY.jpg SKY.json OUT.jpg [--brake] [--orbit 70]
The formulas are copied from the shader line for line; when the shader changes, change them here too."""
import sys, json, math, numpy as np, cv2
sky_jpg, sky_json, out = sys.argv[1:4]; BRAKE = 1.0 if '--brake' in sys.argv else 0.0
SJ = json.load(open(sky_json)); SKY = cv2.imread(sky_jpg)[:, :, ::-1].astype(np.float32) / 255.0
SUN_IRR = np.array([6.4, 6.0, 5.4], np.float32); SKY_RAD = np.array([0.27, 0.35, 0.5], np.float32); EXPO = 0.62      # p90_area.py, daylight
az_s = math.radians(SJ['sunAzimuthDeg']); el_s = math.radians(SJ['sunElevationDeg'])
L = np.array([math.cos(el_s) * math.cos(az_s), math.cos(el_s) * math.sin(az_s), math.sin(el_s)], np.float32)         # toward the sun
MAPX = (SJ['sunPixel'][0] + 0.5) / SJ['size'][0]; MAPY = az_s
PYR = [SKY]
for _ in range(8): PYR.append(cv2.resize(PYR[-1], (max(1, PYR[-1].shape[1] // 2), max(1, PYR[-1].shape[0] // 2)), interpolation=cv2.INTER_AREA))

def tone(x):
    x = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.maximum(x, 0.0031308) ** (1 / 2.4) - 0.055)
def sky_at(d, lod):
    az = np.arctan2(d[..., 1], d[..., 0]); el = np.arcsin(np.clip(d[..., 2], -1, 1))
    u = np.mod(MAPX - (az - MAPY) / 6.2831853, 1.0); v = np.clip((1.3089969 - el) / 1.5707963, 0.001, 0.999)
    k = int(np.clip(round(float(np.mean(lod))), 0, 8)); im = PYR[k]
    c = im[np.clip((v * im.shape[0]).astype(int), 0, im.shape[0] - 1), np.clip((u * im.shape[1]).astype(int), 0, im.shape[1] - 1)]
    return c ** 2.2 * 1.5
def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def norm(a): return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)

def car_shade(world, local, n, v, kind, base, rough, emit, lamp, new, fwd, shade=1.0):
    """kind 1 paint, 2 glass, 3 lamp; world in metres here (the shader's inches only scale the slide of the roadside band)"""
    n = np.where((np.sum(n * v, -1, keepdims=True) < 0), -n, n)
    rough = max(0.03, min(1.0, rough)); openness = 0.5 + 0.5 * smooth(0.03, 0.45, local[..., 2:3])
    ndl = np.maximum(np.sum(n * L, -1, keepdims=True), 0); ndv = np.maximum(np.sum(n * v, -1, keepdims=True), 0.001)
    h = norm(L + v); ndh = np.maximum(np.sum(n * h, -1, keepdims=True), 0)
    amb = (np.array([0.05, 0.045, 0.04]) * (0.5 - n[..., 2:3] * 0.5) + SKY_RAD * (n[..., 2:3] * 0.5 + 0.5)) * openness
    r0 = -v + 2 * np.sum(n * v, -1, keepdims=True) * n; r = r0.copy(); r[..., 2] = np.maximum(r[..., 2], 0.02)
    ground = np.array([0.075, 0.07, 0.062]) * (SUN_IRR * shade * max(L[2], 0.1) + SKY_RAD * 2.0) / 3.14159
    below = smooth(0.03, -0.08, r0[..., 2:3])
    tl = np.zeros_like(below); tree = np.zeros(3)
    if new:
        rl = np.maximum(np.linalg.norm(r0[..., :2], axis=-1, keepdims=True), 0.001)
        sd = np.abs(r0[..., 0:1] * fwd[1] - r0[..., 1:2] * fwd[0]) / rl
        az = np.arctan2(r0[..., 1:2], r0[..., 0:1]); trav = (world[..., 0:1] * fwd[0] + world[..., 1:2] * fwd[1]) * 0.3
        top = (0.07 + 0.2 * (0.5 + 0.5 * np.sin(az * 7.0 + trav)) * (0.55 + 0.45 * np.sin(az * 23.0 + trav * 2.3))) * smooth(0.2, 0.75, sd)
        tl = smooth(top, top * 0.7 - 0.005, r0[..., 2:3]) * (top >= 0.004)
        tree = np.array([0.036, 0.06, 0.022]) * (SUN_IRR * shade * 0.5 + SKY_RAD * 3.0) / 3.14159
    def env_at(lod):
        e = sky_at(norm(r), lod); e = e * (1 - tl) + tree * tl; return e * (1 - below) + ground * below
    env = env_at(rough * 7.0) * (0.45 + 0.55 * openness)
    f0 = 0.04; F = f0 + (1 - f0) * (1 - ndv) ** 5
    al = rough * rough; d = al * al / (3.14159 * (ndh * ndh * (al * al - 1) + 1) ** 2)
    c = base * (amb + SUN_IRR * ndl * shade / 3.14159)
    c = c + F * env * (1 - rough * 0.6) * (0.2 if kind == 1 else 1.0) + F * np.minimum(d, 60.0) * SUN_IRR * ndl * shade * (0.14 if (kind == 1 and new) else 0.25)
    if kind == 1:
        fc = 0.055 + 0.945 * (1 - ndv) ** 5; envc = env_at(0.0)
        ac = 0.0009; dc = ac / (3.14159 * (ndh * ndh * (ac - 1) + 1) ** 2); ab = 0.09; db = ab / (3.14159 * (ndh * ndh * (ab - 1) + 1) ** 2)
        c = c * (1 - fc) + fc * envc * 0.8 * (0.55 + 0.45 * openness) + fc * (np.minimum(dc, 400.0) * 0.25 + np.minimum(db, 6.0) * 0.05) * SUN_IRR * ndl * shade
    elif kind == 2:
        ag = 0.0016; dg = ag / (3.14159 * (ndh * ndh * (ag - 1) + 1) ** 2)
        c = np.array([0.012, 0.012, 0.014]) * (1 - F) + np.maximum(F, 0.06) * (env + np.minimum(dg, 250.0) * 0.2 * SUN_IRR * ndl * shade)
    if kind == 3:
        e = np.array(emit, np.float32)
        if new and lamp > 0:
            en = e / max(e.max(), 1e-4); lv = 0.5 if lamp == 1 else (0.2 if lamp == 3 else 0.36 + 3.0 * BRAKE)
            if lamp in (2, 4): en = np.maximum(en, [0.0, 0.012, 0.008])
            c = c + en * lv / max(EXPO, 0.05)
        else: c = c + e * (1 + 4 * BRAKE if lamp in (2, 4) else 1) * 9.0
    return tone(c * EXPO)

# ---------------------------------------------------------------- the picture: an ellipsoid car, the chase camera behind it
W, H = 900, 520; yaw = math.radians(35.0); fwd = np.array([math.cos(yaw), math.sin(yaw), 0.0], np.float32); left = np.array([-fwd[1], fwd[0], 0.0], np.float32)
A = np.array([2.1, 0.98, 0.52]); CZ = 0.66
ORBIT = math.radians(float(sys.argv[sys.argv.index('--orbit') + 1])) if '--orbit' in sys.argv else 0.0      # the camera carried round the car (degrees), nearer and lower
back = np.array([math.cos(yaw + math.pi + ORBIT), math.sin(yaw + math.pi + ORBIT), 0.0])
eye = (back * 6.2 + np.array([0, 0, 1.9])) if ORBIT == 0 else (back * 5.0 + np.array([0, 0, 1.0])); look = norm((fwd * 3.0 + np.array([0, 0, 0.55]) if ORBIT == 0 else np.array([0, 0, 0.6])) - eye)
right = norm(np.cross(look, [0, 0, 1])); upv = np.cross(right, look); fl = 1.15 * W / 2
xs, ys = np.meshgrid(np.arange(W) + 0.5 - W / 2, H / 2 - (np.arange(H) + 0.5))
dirs = norm(look[None, None] * fl + right[None, None] * xs[..., None] + upv[None, None] * ys[..., None]).astype(np.float32)
def to_local(p): return np.stack([np.sum(p * fwd, -1), np.sum(p * left, -1), p[..., 2]], -1)
def hit_ellipsoid(o, d):
    ol = to_local(o) - np.array([0, 0, CZ]); dl = to_local(d); oa = ol / A; da = dl / A
    a = np.sum(da * da, -1); b = 2 * np.sum(oa * da, -1); c = np.sum(oa * oa, -1) - 1; disc = b * b - 4 * a * c
    t = (-b - np.sqrt(np.maximum(disc, 0))) / (2 * a); return (disc > 0) & (t > 0), t
def render(new):
    img = np.zeros((H, W, 3), np.float32)
    # the road: flat grey asphalt in the sun, the hill behind left to the backdrop
    tg = -eye[2] / np.minimum(dirs[..., 2], -1e-4); gp = eye + dirs * tg[..., None]; on_ground = dirs[..., 2] < -0.01
    road = tone(np.array([0.1, 0.1, 0.1]) * (SUN_IRR * L[2] + SKY_RAD * 3.14159) / 3.14159 * EXPO)
    skyc = sky_at(dirs, 0.0); img[:] = tone(skyc / 1.5) if False else (skyc / 1.5) ** (1 / 2.2)             # the backdrop is shown as saved
    g = np.broadcast_to(road, (H, W, 3)).copy()
    gl = to_local(gp); L2 = 4.25; W2 = 2.0
    def blob(cx, cy, hx, hy, k):
        q = np.stack([(gl[..., 0] - cx) / hx, (gl[..., 1] - cy) / hy], -1)
        e = np.maximum(np.abs(q) - [0.55, 0.35], 0) / [0.45, 0.65]; return k * (1 - smooth(0, 1, np.linalg.norm(e, axis=-1))) * (np.abs(q).max(-1) <= 1)
    sh = to_local(-L[None, None] * np.ones((1, 1, 3)))[0, 0]; shift = sh[:2] / max(L[2], 0.25) * 0.25
    g *= (1 - blob(shift[0], shift[1], L2 * 0.56, W2 * 0.62, 0.88))[..., None]
    for wx, wy in ((1.17, 0.92), (1.17, -0.92), (-1.48, 0.93), (-1.48, -0.93)): g *= (1 - blob(wx, wy, 0.44, 0.25, 0.6))[..., None]
    if new:
        hs, _ = hit_ellipsoid(gp + np.array([0, 0, 0.015]), np.broadcast_to(L, gp.shape)); g *= np.where(hs, 1 - 0.7, 1.0)[..., None]
    else:
        flat = math.hypot(L[0], L[1]); ln = min(7.5, 1.15 * flat / max(L[2], 0.05)); dxy = sh[:2] / max(np.linalg.norm(sh[:2]), 1e-6)
        ang = math.atan2(dxy[1], dxy[0]); c, s_ = math.cos(ang), math.sin(ang); px = gl[..., 0] - dxy[0] * ln * 0.5; py = gl[..., 1] - dxy[1] * ln * 0.5
        q = np.stack([(px * c + py * s_) / (ln * 0.5 + L2 * 0.3), (-px * s_ + py * c) / ((abs(c) * W2 + abs(s_) * L2) * 0.45)], -1)
        e = np.maximum(np.abs(q) - [0.55, 0.35], 0) / [0.45, 0.65]; g *= (1 - 0.5 * (1 - smooth(0, 1, np.linalg.norm(e, axis=-1))) * (np.abs(q).max(-1) <= 1))[..., None]
    img[on_ground] = g[on_ground]
    ok, t = hit_ellipsoid(eye[None, None], dirs); P = eye + dirs * t[..., None]; pl = to_local(P); nl = norm((pl - [0, 0, CZ]) / (A * A))
    n = nl[..., 0:1] * fwd + nl[..., 1:2] * left + nl[..., 2:3] * np.array([0, 0, 1.0]); v = -dirs
    paint = car_shade(P, pl, n, v, 1, np.array([0.006, 0.006, 0.007]), 0.35, None, 0, new, fwd)
    glass = car_shade(P, pl, n, v, 2, np.array([1.0, 1.0, 1.0]), 0.0, None, 0, new, fwd)
    tail = car_shade(P, pl, n, v, 3, np.array([0.001] * 3), 0.5, [2.24, 0, 0], 2, new, fwd)
    bar = car_shade(P, pl, n, v, 3, np.array([0.0] * 3), 1.0, [3.0, 0.12, 0.06], 4, new, fwd)
    sig = car_shade(P, pl, n, v, 3, np.array([0.001] * 3), 0.5, [1.6, 0.7, 0], 3, new, fwd)
    body = paint.copy(); is_glass = (pl[..., 2] > 0.93) & (np.abs(pl[..., 1]) < 0.7); body[is_glass] = glass[is_glass]
    rear = pl[..., 0] < -1.55
    m = rear & (np.abs(pl[..., 2] - 0.78) < 0.035) & (np.abs(pl[..., 1]) > 0.25) & (np.abs(pl[..., 1]) < 0.72); body[m] = tail[m]
    m2 = rear & (np.abs(pl[..., 2] - 0.78) < 0.03) & (np.abs(pl[..., 1]) >= 0.72) & (np.abs(pl[..., 1]) < 0.8); body[m2] = sig[m2]
    m3 = rear & (np.abs(pl[..., 2] - 0.5) < 0.012) & (np.abs(pl[..., 1]) < 0.7); body[m3] = bar[m3]
    img[ok] = body[ok]
    stats = {'paint p50': float(np.median(paint[ok & ~is_glass].mean(-1))), 'paint p95': float(np.percentile(paint[ok & ~is_glass].mean(-1), 95)), 'paint max': float(paint[ok].max()),
             'glass p50': float(np.median(glass[ok & is_glass].mean(-1))), 'tail lamp rgb': [round(float(x), 3) for x in tail[m].mean(0)], 'light bar rgb': [round(float(x), 3) for x in bar[m3].mean(0)],
             'signal rgb': [round(float(x), 3) for x in (sig[m2].mean(0) if m2.any() else sig[ok].mean(0))], 'road lit': [round(float(x), 3) for x in road]}
    return np.clip(img, 0, 1), stats
a, sa = render(False); b, sb = render(True)
print('brake', BRAKE); print('before', json.dumps(sa)); print('after ', json.dumps(sb))
pic = (np.hstack([a, np.ones((H, 6, 3), np.float32), b])[:, :, ::-1] * 255).astype(np.uint8)
cv2.putText(pic, 'before (morning of 23 Dec)', (14, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA); cv2.putText(pic, 'after', (W + 20, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
cv2.imwrite(out, pic, [cv2.IMWRITE_JPEG_QUALITY, 90])
