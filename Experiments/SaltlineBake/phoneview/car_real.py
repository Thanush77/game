"""The level's own car as the phone's shader draws it (Drive.swift: car_shade, the lamps' halos, the shadows, the glass, the fast
wheels), before any phone run: left as on the morning of 23 December, right with that day's changes. The car is the level's export
(car.json, car.bin, its textures), lit by the level's header and backdrop (sky.jpg, sky.json), standing on a flat grey road.
    gcc -O3 -march=native -ffast-math -shared -fPIC rast.c -o rast.so
    python3 car_real.py FOLDER OUT.jpg [--orbit DEG] [--brake] [--speed KMH] [--sun DEG] [--dist M] [--height M] [--only new]
FOLDER holds car.json, car.bin, car_tex*.jpg, sky.jpg, sky.json and rast.so. The formulas are the shader's, line for line; rain
beads, road dirt, the tyre's grooves and the cube of the surroundings are left out (the car is shown as with -no-mirror-cube)."""
import sys, json, math, ctypes, os, numpy as np, cv2
D, OUT = sys.argv[1], sys.argv[2]; A = sys.argv[3:]
def opt(n, d): return float(A[A.index(n) + 1]) if n in A else d
ORBIT = math.radians(opt('--orbit', 0)); BRAKE = 1.0 if '--brake' in A else 0.0; SPEED = opt('--speed', 0); SUNREL = math.radians(opt('--sun', 60))
W, H = 1434, 660
J = json.load(open(os.path.join(D, 'car.json'))); raw = open(os.path.join(D, 'car.bin'), 'rb').read(); nv, ni = J['vertexCount'], J['indexCount']
V0 = np.frombuffer(raw[:nv * 32], '<f4').reshape(nv, 8).copy(); I = np.frombuffer(raw[nv * 32:], '<u4').astype(np.int32).reshape(-1, 3)
PARTS = J['parts']; ntri = len(I); tri_part = np.zeros(ntri, np.int32)
for k, p in enumerate(PARTS): tri_part[p['first'] // 3:(p['first'] + p['count']) // 3] = k
p_mat = np.array([p['material'] for p in PARTS]); p_wheel = np.array([p.get('wheel', -1) for p in PARTS]); p_spin = np.array([bool(p.get('spin', False)) for p in PARTS])
WC = np.array([w['centre'] for w in J['wheels']], np.float32); WR = float(J['wheels'][0]['radius'])
SJ = json.load(open(os.path.join(D, 'sky.json'))); SKY = cv2.imread(os.path.join(D, 'sky.jpg'))[:, :, ::-1].astype(np.float32) / 255.0
SUN_IRR = np.array([6.4, 6.0, 5.4], np.float32); SKY_RAD = np.array([0.27, 0.35, 0.5], np.float32); EXPO = 0.62      # p90_area.py, daylight
az_s = math.radians(SJ['sunAzimuthDeg']); el_s = math.radians(SJ['sunElevationDeg'])
L = np.array([math.cos(el_s) * math.cos(az_s), math.cos(el_s) * math.sin(az_s), math.sin(el_s)], np.float32)          # toward the sun
MAPX = (SJ['sunPixel'][0] + 0.5) / SJ['size'][0]; MAPY = az_s
PYR = [SKY]
for _ in range(8): PYR.append(cv2.resize(PYR[-1], (max(1, PYR[-1].shape[1] // 2), max(1, PYR[-1].shape[0] // 2)), interpolation=cv2.INTER_AREA))
lib = ctypes.CDLL(os.path.join(D, 'rast.so'))
def raster(sv, idx, w, h):
    tri = np.full(w * h, -1, np.int32); bary = np.zeros((w * h, 3), np.float32); dep = np.full(w * h, 1e30, np.float32)
    sv = np.ascontiguousarray(sv, np.float32); idx = np.ascontiguousarray(idx, np.int32)
    lib.raster(sv.ctypes.data_as(ctypes.c_void_p), idx.ctypes.data_as(ctypes.c_void_p), ctypes.c_int(len(idx)), ctypes.c_int(w), ctypes.c_int(h),
               tri.ctypes.data_as(ctypes.c_void_p), bary.ctypes.data_as(ctypes.c_void_p), dep.ctypes.data_as(ctypes.c_void_p))
    return tri, bary, dep
def tone(x):
    x = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.maximum(x, 0.0031308) ** (1 / 2.4) - 0.055)
def sky_at(d, lod):
    az = np.arctan2(d[..., 1], d[..., 0]); el = np.arcsin(np.clip(d[..., 2], -1, 1))
    u = np.mod(MAPX - (az - MAPY) / 6.2831853, 1.0); v = np.clip((1.3089969 - el) / 1.5707963, 0.001, 0.999)
    im = PYR[int(np.clip(round(lod), 0, 8))]
    return im[np.clip((v * im.shape[0]).astype(int), 0, im.shape[0] - 1), np.clip((u * im.shape[1]).astype(int), 0, im.shape[1] - 1)] ** 2.2 * 1.5
def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def norm(a): return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)

# ---------------------------------------------------------------- materials, as DriveRenderer.init reads them
MATS = []; TEX = {}
for k, mj in enumerate(J['materials']):
    name = mj.get('name', ''); low = name.lower(); kn = mj.get('kind', 'plain'); kind = {'paint': 1, 'glass': 2, 'light': 3, 'tyre': 4}.get(kn, 0)
    base = np.array((mj.get('base', [0.5, 0.5, 0.5]) + [0.5, 0.5, 0.5])[:3], np.float32); emit = np.array((mj.get('emit', []) + [0, 0, 0])[:3], np.float32)
    rough = float(mj.get('rough', 0.5)); metal = float(mj.get('metal', 0))
    if kind == 4: rough = max(rough, 0.82)
    if kn == 'plain' and low == 'carbon': rough = 0.6
    if kind == 1: base = np.array([0.006, 0.006, 0.007], np.float32); metal = 0; rough = 0.35
    cabin = any(t in low for t in ('interior', 'dashboard', 'floormat', 'panel'))
    if kind == 0 and base.max() < 0.02 and cabin: base = np.array([0.032, 0.029, 0.027], np.float32); metal = 0; rough = 0.78
    lamp = (1 if 'headlight' in low else 2 if 'brakelight' in low else 3 if 'signal' in low else 4 if 'led' in low else 0) if kind == 3 else 0
    if mj.get('texture') and os.path.exists(os.path.join(D, mj['texture'])): TEX[k] = (cv2.imread(os.path.join(D, mj['texture']))[:, :, ::-1].astype(np.float32) / 255.0) ** 2.2
    MATS.append(dict(name=name, low=low, kind=kind, base=base, emit=emit, rough=rough, metal=metal, cabin=cabin, lamp=lamp,
                     brake=(kind == 3 and 'brake' in low), red_led=(kind == 3 and 'led' in low and emit[0] > 2 * emit[2]),
                     ghost=any(t in low for t in ('rim', 'disc', 'tireside', 'tyreside')),
                     caster=(kind in (1, 2, 4) or low == 'carbon' or 'rim2' in low or 'mechanical' in low)))

def build(new):
    V = V0.copy(); is_wheel = np.zeros(nv, bool)
    for k, p in enumerate(PARTS):
        if p.get('wheel', -1) >= 0: is_wheel[np.unique(I[p['first'] // 3:(p['first'] + p['count']) // 3])] = True
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    w = smooth(-1.25, -1.75, x) * smooth(0.48, 0.64, np.abs(y)); lift = (z < 0.5) & ~is_wheel
    V[:, 2] = np.where(lift, z + (0.5 - (0.5 - z) * 0.12 - z) * w, z)
    if not new: V[:, 1] = np.where(is_wheel & (x < 0), y + np.where(y < 0, -0.04, 0.04), y)       # the rear wheels' corners 4 cm out (the fault put right on 23 Dec)
    return V

def car_shade(P, local, n, v, uv, mi, new, wheel, pix, fwd, through=0.0, smear=0.0, axle=None):
    m = MATS[mi]; kind = 5 if (new and m['cabin'] and m['kind'] == 0) else m['kind']
    a = np.broadcast_to(m['base'], P.shape).copy()
    if mi in TEX:
        t = TEX[mi]; a = a * t[np.clip((np.mod(uv[..., 1], 1.0) * t.shape[0]).astype(int), 0, t.shape[0] - 1), np.clip((np.mod(uv[..., 0], 1.0) * t.shape[1]).astype(int), 0, t.shape[1] - 1)]
    metal = m['metal']; rough = max(0.03, min(1.0, m['rough']))
    n = np.where((np.sum(n * v, -1, keepdims=True) < 0), -n, n)
    openness = 0.5 + 0.5 * smooth(0.03, 0.45, local[..., 2:3])
    if wheel >= 0: openness = 1.0 - 0.7 * smooth(0.05, 0.95, (P[..., 2:3] - WC[wheel][2]) / WR)
    if smear > 0 and wheel >= 0:
        if kind == 4:
            if mi in TEX: a = a * (1 - smear * 0.85) + 0.014 * smear * 0.85
        elif mi in TEX: a = a * (1 - smear) + m['base'] * TEX[mi].mean((0, 1)) * smear
        else:
            ax = np.where(np.sum(axle * v, -1, keepdims=True) < 0, -axle, axle); n = norm(n * (1 - smear * 0.75) + ax * smear * 0.75)
    shade = 1.0
    if kind == 5: shade *= 0.6; openness = openness * 0.5
    ndl = np.maximum(np.sum(n * L, -1, keepdims=True), 0); ndv = np.maximum(np.sum(n * v, -1, keepdims=True), 0.001)
    h = norm(L + v); ndh = np.maximum(np.sum(n * h, -1, keepdims=True), 0)
    amb = (np.array([0.05, 0.045, 0.04]) * (0.5 - n[..., 2:3] * 0.5) + SKY_RAD * (n[..., 2:3] * 0.5 + 0.5)) * openness
    r0 = -v + 2 * np.sum(n * v, -1, keepdims=True) * n; r = r0.copy(); r[..., 2] = np.maximum(r[..., 2], 0.02)
    ground = np.array([0.125, 0.12, 0.11] if new else [0.075, 0.07, 0.062]) * (SUN_IRR * shade * max(L[2], 0.1) + SKY_RAD * 2.0) / 3.14159
    if new: amb = amb + ground * 3.14159 * 0.55 * (0.5 - 0.5 * n[..., 2:3]) * openness
    below = smooth(0.03, -0.08, r0[..., 2:3]); tl = np.zeros_like(below); tree = np.zeros(3)
    if new and wheel < 0:
        rl = np.maximum(np.linalg.norm(r0[..., :2], axis=-1, keepdims=True), 0.001); sd = np.abs(r0[..., 0:1] * fwd[1] - r0[..., 1:2] * fwd[0]) / rl
        az = np.arctan2(r0[..., 1:2], r0[..., 0:1]); trav = (P[..., 0:1] * fwd[0] + P[..., 1:2] * fwd[1]) * 0.3
        top = (0.07 + 0.2 * (0.5 + 0.5 * np.sin(az * 7.0 + trav)) * (0.55 + 0.45 * np.sin(az * 23.0 + trav * 2.3))) * smooth(0.2, 0.75, sd)
        tl = smooth(top, top * 0.7 - 0.005, r0[..., 2:3]) * (top >= 0.004); tree = np.array([0.036, 0.06, 0.022]) * (SUN_IRR * shade * 0.5 + SKY_RAD * 3.0) / 3.14159
    def env_at(lod):
        e = sky_at(norm(r), lod); e = e * (1 - tl) + tree * tl; return e * (1 - below) + ground * below
    env = env_at(rough * 7.0) * (0.45 + 0.55 * openness)
    f0 = 0.04 * (1 - metal) + a * metal; F = f0 + (1 - f0) * (1 - ndv) ** 5
    al = rough * rough; d = al * al / (3.14159 * (ndh * ndh * (al * al - 1) + 1) ** 2)
    c = a * (1 - metal) * (amb + SUN_IRR * ndl * shade / 3.14159)
    c = c + F * env * (1 - rough * 0.6) * (0.2 if kind == 1 else 1.0) + F * np.minimum(d, 60.0) * SUN_IRR * ndl * shade * (0.18 if (kind == 1 and new) else 0.25)
    alpha = np.ones_like(ndv)
    if kind == 1:
        fc = 0.055 + 0.945 * (1 - ndv) ** 5; envc = env_at(0.0)
        if new:
            g_ = smooth(0.35, -0.35, r0[..., 2:3]); sf = sky_at(norm(r), 5.0) * (1 - g_) + ground * g_; sf = sf * 0.35 + 0.65 * (sf @ np.array([0.2126, 0.7152, 0.0722]))[..., None]; c = c + np.array([0.052, 0.052, 0.053]) * sf * (0.45 + 0.55 * openness)
        ac = 0.0009; dc = ac / (3.14159 * (ndh * ndh * (ac - 1) + 1) ** 2); ab = 0.09; db = ab / (3.14159 * (ndh * ndh * (ab - 1) + 1) ** 2)
        c = c * (1 - fc) + fc * envc * 0.8 * (0.55 + 0.45 * openness) + fc * (np.minimum(dc, 400.0) * 0.25 + np.minimum(db, 6.0) * 0.05) * SUN_IRR * ndl * shade
    elif kind == 2:
        ag = 0.0016; dg = ag / (3.14159 * (ndh * ndh * (ag - 1) + 1) ** 2); Fx = F[..., 0:1]; refl = np.maximum(Fx, 0.06) * (env + np.minimum(dg, 250.0) * 0.2 * SUN_IRR * ndl * shade)
        c = np.array([0.012, 0.012, 0.014]) * (1 - Fx) + refl
        if through > 0.01:
            alpha = np.clip(through + (1 - through) * Fx * 1.5, 0, 1); c = np.array([0.012, 0.012, 0.014]) * (1 - Fx) + refl / alpha
    if kind == 3:
        e = m['emit'].copy()
        if new and m['lamp'] > 0:
            en = e / max(e.max(), 1e-4); lv = 0.5 if m['lamp'] == 1 else (0.2 if m['lamp'] == 3 else 0.36 + 3.0 * BRAKE)
            if m['lamp'] in (2, 4): en = np.array([1.0, 0.02, 0.012])
            c = c + en * lv / max(EXPO, 0.05)
        else: c = c + e * ((1 + 4 * BRAKE) if (m['brake'] or (new and m['red_led'])) else 1) * 9.0
    else: c = c + m['emit']
    return tone(c * EXPO), alpha

def render(new):
    V = build(new); yaw = az_s - SUNREL; cy, sy = math.cos(yaw), math.sin(yaw)
    R = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]], np.float32); fwd = R[:, 0]; left = R[:, 1]
    Pw = V[:, :3] @ R.T; Nw = V[:, 3:6] @ R.T
    back = np.array([math.cos(yaw + math.pi + ORBIT), math.sin(yaw + math.pi + ORBIT), 0.0], np.float32)
    dist = opt('--dist', 6.2 if ORBIT == 0 else 5.2); hgt = opt('--height', 1.9 if ORBIT == 0 else 1.15)
    eye = back * dist + np.array([0, 0, hgt], np.float32); target = (fwd * 3.0 + np.array([0, 0, 0.55])) if ORBIT == 0 else np.array([0, 0, 0.6])
    look = norm(target - eye); right = norm(np.cross(look, [0, 0, 1.0])); upv = np.cross(right, look); fl = 1100.0 * W / 1434
    def project(P):
        q = P - eye; vd = q @ look; return np.stack([W / 2 + fl * (q @ right) / vd, H / 2 - fl * (q @ upv) / vd, -1.0 / vd, 1.0 / vd], -1), vd
    sv, _ = project(Pw); sv[sv[:, 3] <= 0] = 0
    xs, ys = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    dirs = norm(look[None, None] * fl + right[None, None] * (xs - W / 2)[..., None] + upv[None, None] * (H / 2 - ys)[..., None]).astype(np.float32)
    vdot = dirs @ look
    t_mat = p_mat[tri_part]; t_wheel = p_wheel[tri_part]; t_spin = p_spin[tri_part]
    is_glass = np.array([MATS[k]['kind'] == 2 for k in range(len(MATS))])[t_mat]
    smear = min(1.0, max(0.0, (abs(SPEED / 3.6 / WR) / 120.0 - 0.1) * 0.9) / 0.3) if new else 0.0           # one frame at 120 a second
    sm_tri = t_spin & (t_wheel >= 0) & np.array([m['ghost'] for m in MATS])[t_mat]
    rim_tri = sm_tri & np.array([(m['kind'] == 0 and k not in TEX) for k, m in enumerate(MATS)])[t_mat]
    def gbuf(sel):
        idx = I[sel]; tri, bary, dep = raster(sv, idx, W, H); ok = tri >= 0; tg = np.where(sel)[0][np.maximum(tri, 0)]
        return ok.reshape(H, W), tg.reshape(H, W), bary.reshape(H, W, 3), dep.reshape(H, W)
    opaque = ~is_glass if new else np.ones(ntri, bool)
    ok, tg, bary, dep = gbuf(opaque)
    if smear > 0:
        ign = np.mod(52.9829189 * np.mod(xs * 0.06711056 + ys * 0.00583715, 1.0), 1.0); drop = ok & rim_tri[tg] & (ign > 1.0 + (0.25 - 1.0) * smear)
        ok2, tg2, bary2, dep2 = gbuf(opaque & ~rim_tri)
        ok = np.where(drop, ok2, ok); tg = np.where(drop, tg2, tg); bary = np.where(drop[..., None], bary2, bary); dep = np.where(drop, dep2, dep)
    img = np.zeros((H, W, 3), np.float32)
    # ---- the road and the backdrop
    tgd = -eye[2] / np.minimum(dirs[..., 2], -1e-4); gp = eye + dirs * tgd[..., None]; on_ground = dirs[..., 2] < -0.004
    road = tone(np.array([0.1, 0.1, 0.1]) * (SUN_IRR * L[2] + SKY_RAD * 3.14159) / 3.14159 * EXPO)
    img[:] = (sky_at(dirs, 0.0) / 1.5) ** (1 / 2.2)
    g = np.broadcast_to(road, (H, W, 3)).copy(); gl = np.stack([gp @ fwd, gp @ left], -1); L2 = float(J['bounds'][1][0] - J['bounds'][0][0]); W2 = min(2.1, float(J['bounds'][1][1] - J['bounds'][0][1]))
    for off in (3.6, -3.6):
        g = np.where((np.abs(gl[..., 1] - off - 1.8) < 0.08)[..., None], 0.78, g)                          # the lane's edge lines (the car stands in the right-hand lane)
    def blob(cx, cy, hx, hy, k):
        q = np.stack([(gl[..., 0] - cx) / hx, (gl[..., 1] - cy) / hy], -1)
        e = np.maximum(np.abs(q) - [0.55, 0.35], 0) / [0.45, 0.65]; return k * (1 - smooth(0, 1, np.linalg.norm(e, axis=-1))) * (np.abs(q).max(-1) <= 1)
    sl = np.array([-L @ fwd, -L @ left]); shift = sl / max(L[2], 0.25) * 0.25
    g *= (1 - blob(shift[0], shift[1], L2 * 0.56, W2 * 0.62, 0.88))[..., None]
    for wc in WC: g *= (1 - blob(wc[0], wc[1] + (0 if new or wc[0] > 0 else math.copysign(0.0, wc[1])), 0.44, 0.25, 0.6))[..., None]
    if new:
        # the car's own shape laid on the road along the sun's rays: a picture of the casters from the sun's side
        ux = norm(np.cross(L, [0, 0, 1.0])); uy = np.cross(L, ux); S = 512; sc = S / 9.0
        cast = np.array([m['caster'] for m in MATS])[t_mat]
        svl = np.stack([S / 2 + (Pw @ ux) * sc, S / 2 + (Pw @ uy) * sc, -(Pw @ L), np.ones(nv, np.float32)], -1)
        tri_l, _, _ = raster(svl, I[cast], S, S); hit = (tri_l >= 0).reshape(S, S)
        gq = gp + np.array([0, 0, 0.025]); lx = np.clip((S / 2 + (gq @ ux) * sc).astype(int), 0, S - 1); ly = np.clip((S / 2 + (gq @ uy) * sc).astype(int), 0, S - 1)
        g *= np.where(hit[ly, lx], 1 - 0.7, 1.0)[..., None]
    else:
        flat = math.hypot(L[0], L[1]); ln = min(7.5, 1.15 * flat / max(L[2], 0.05)); dxy = sl / max(np.linalg.norm(sl), 1e-6)
        ang = math.atan2(dxy[1], dxy[0]); c_, s_ = math.cos(ang), math.sin(ang); px = gl[..., 0] - dxy[0] * ln * 0.5; py = gl[..., 1] - dxy[1] * ln * 0.5
        q = np.stack([(px * c_ + py * s_) / (ln * 0.5 + L2 * 0.3), (-px * s_ + py * c_) / ((abs(c_) * W2 + abs(s_) * L2) * 0.45)], -1)
        e = np.maximum(np.abs(q) - [0.55, 0.35], 0) / [0.45, 0.65]; g *= (1 - 0.5 * (1 - smooth(0, 1, np.linalg.norm(e, axis=-1))) * (np.abs(q).max(-1) <= 1))[..., None]
    img[on_ground] = g[on_ground]
    # ---- the car
    def attr(tg_, bary_, col): return np.einsum('hwk,hwkc->hwc', bary_, col[I[tg_]])
    def shade_layer(ok_, tg_, bary_, through=0.0):
        col = np.zeros((H, W, 3), np.float32); alp = np.ones((H, W, 1), np.float32)
        Pp = attr(tg_, bary_, Pw); Np = norm(attr(tg_, bary_, Nw)); Lp = attr(tg_, bary_, V[:, :3]); UV = attr(tg_, bary_, V[:, 6:8]); vv = norm(eye - Pp)
        for pk in np.unique(tri_part[tg_[ok_]]):
            msk = ok_ & (tri_part[tg_] == pk); mi = int(p_mat[pk]); wh = int(p_wheel[pk])
            s_ = smear if (wh >= 0 and p_spin[pk] and MATS[mi]['ghost']) else 0.0
            c_, a_ = car_shade(Pp[msk], Lp[msk], Np[msk], vv[msk], UV[msk], mi, new, wh, None, fwd, through=through, smear=s_, axle=left * (1.0 if wh < 0 or WC[wh][1] >= 0 else -1.0))
            col[msk] = c_; alp[msk] = a_
        return col, alp
    col, _ = shade_layer(ok, tg, bary); img = np.where(ok[..., None], col, img)
    # ---- a fast wheel's spokes as one half-clear disc
    if smear > 0.03:
        rimk = next(k for k, m in enumerate(MATS) if 'rim' in m['low']); oc = R.T @ eye; dc = dirs @ R
        for w in range(4):
            sel = np.unique(I[(t_wheel == w) & t_spin & np.array(['rim' in m['low'] for m in MATS])[t_mat]]); c = WC[w]; outw = 1.0 if c[1] >= 0 else -1.0
            rr = float(np.hypot(V[sel, 0] - c[0], V[sel, 2] - c[2]).max()); face = c[1] + outw * max(0.0, float(((V[sel, 1] - c[1]) * outw).max()) - 0.02)
            t = (face - oc[1]) / np.where(np.abs(dc[..., 1]) < 1e-6, 1e-6, dc[..., 1]); pl = oc + dc * t[..., None]
            rad = np.hypot(pl[..., 0] - c[0], pl[..., 2] - c[2]) / rr; vis = (t > 0) & (rad <= 1.0) & ((-1.0 / np.maximum(t * vdot, 1e-6) < dep) | ~ok)
            if not vis.any(): continue
            Pd = (pl @ R.T)[vis]; nd = np.broadcast_to(left * outw, Pd.shape); cd, _ = car_shade(Pd, pl[vis], nd, norm(eye - Pd), np.zeros((len(Pd), 2)), rimk, new, w, None, fwd)
            r_ = rad[vis]; hub = 1 - smooth(0.16, 0.24, r_); lip = smooth(0.84, 0.9, r_); al = (np.minimum(0.38 + 0.5 * hub + 0.45 * lip, 0.9) * (1 - smooth(0.975, 1.0, r_)) * smear)[:, None]
            img[vis] = img[vis] * (1 - al) + cd * al
            if w == 0: print('rim radius %.3f m, disc %.3f m out from the wheel\'s middle' % (rr, abs(face - c[1])))
    # ---- the glass, laid over the cabin
    if new:
        okg, tgg, baryg, depg = gbuf(is_glass); okg = okg & ((depg < dep) | ~ok)
        colg, alg = shade_layer(okg, tgg, baryg, through=0.5); img = np.where(okg[..., None], img * (1 - alg) + colg * alg, img)
    # ---- the lamps' halos
    dk = 0.1 if new else 1.0
    for pk, p in enumerate(PARTS):
        m = MATS[p['material']]; low = m['low']; red = new and m['red_led']
        kind = 0 if 'headlight' in low else (1 if ('brakelight' in low or red) else (2 if 'led' in low else -1))
        if kind < 0 or p['count'] == 0: continue
        vs = V[np.unique(I[p['first'] // 3:(p['first'] + p['count']) // 3]), :3]
        for side in (0, 1):
            q = vs[vs[:, 1] >= 0] if side == 0 else vs[vs[:, 1] < 0]
            if len(q) == 0: continue
            c = (q.min(0) + q.max(0)) / 2; e = q.max(0) - q.min(0); size = max(0.05, min(0.35, max(e[1], e[2]) * 0.5)) * (0.4 if red else 1.0)
            colr = np.array([1.0, 0.9, 0.78] if kind == 0 else ([1.0, 0.06, 0.03] if kind == 1 else [0.85, 0.92, 1.0])); cw = R @ c; fdir = fwd * (1.0 if c[0] >= 0 else -1.0)
            v = norm(eye - cw); facing = float(np.clip(fdir @ v * 1.4 + 0.1, 0, 1)); bk = BRAKE if kind == 1 else 0.0
            strength = (0.9 * dk if kind == 0 else (0.26 * dk + 0.8 * bk * (0.5 + 0.5 * dk) if kind == 1 else 0.5 * dk))
            sz = size * (1.3 + 1.5 * facing) * (1 + 0.3 * bk); cs_ = cw + v * 0.1; scr, vd = project(cs_[None]); rad_px = sz * fl / float(vd[0])
            qx = (xs - scr[0, 0]) / rad_px; qy = (ys - scr[0, 1]) / rad_px; r2 = qx * qx + qy * qy; inside = (np.abs(qx) <= 1) & (np.abs(qy) <= 1) & ((-1.0 / float(vd[0]) < dep) | ~ok)
            aa = (np.exp(-r2 * 6.0) * 0.55 + np.exp(-r2 * 45.0) * 1.1) * inside; img += (colr * strength * facing)[None, None] * aa[..., None]
    return np.clip(img, 0, 1), ok
if '--only' in A: pic, ok = render(A[A.index('--only') + 1] == 'new'); pics = [pic]
else:
    a, ok = render(False); b, _ = render(True); pics = [a, np.ones((H, 6, 3), np.float32), b]
pic = (np.hstack(pics)[:, :, ::-1] * 255).astype(np.uint8)
cv2.imwrite(OUT, pic, [cv2.IMWRITE_JPEG_QUALITY, 92]); print('wrote', OUT)
