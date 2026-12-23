"""
Project Halo - Experiment 1: precompute offload ("Telegram-stored engine work").

Hypothesis (user's target): the phone performs <=10% of per-frame compute;
the remaining work is precomputed offline and delivered as stored data.

Method: a ray-marched scene with soft shadows + high-quality ambient occlusion
(the expensive, view-independent lighting work). Two renderers:
  REFERENCE : computes everything per frame (what a phone would do natively).
  HALO      : per frame only primary visibility + normal + trilinear lookup into a
              baked lighting volume (shadow + 6-direction ambient cube) that was
              computed once offline and stored as a blob (=> Telegram).
Work metric: SDF evaluations (hardware-independent) + wall time.
Quality metric: PSNR vs reference on camera views NOT used during baking.
"""
import numpy as np, time, zlib, json, sys

EVALS = [0]
SPHERES = np.array([[-1.2, 0.8, 0.0, 0.8], [1.3, 0.6, 0.6, 0.6], [0.2, 0.45, -1.4, 0.45]])

def sdf(p, spheres=SPHERES):
    EVALS[0] += p.shape[0]
    d = p[:, 1].copy()                                   # ground plane y=0
    for cx, cy, cz, r in spheres:
        d = np.minimum(d, np.linalg.norm(p - [cx, cy, cz], axis=1) - r)
    q = np.abs(p - [0.3, 0.5, 1.6]) - [0.5, 0.5, 0.5]     # box
    box = np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)
    d = np.minimum(d, box)
    tq = p - [2.2, 0.25, -1.2]                            # torus
    tor = np.sqrt((np.sqrt(tq[:, 0]**2 + tq[:, 2]**2) - 0.6)**2 + tq[:, 1]**2) - 0.22
    return np.minimum(d, tor)

def normal(p, f):
    e = 1e-3
    k = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]], float)
    n = sum(kk * f(p + e * kk)[:, None] for kk in k)
    return n / np.linalg.norm(n, axis=1, keepdims=True)

SUN = np.array([0.6, 0.8, 0.35]); SUN /= np.linalg.norm(SUN)

def soft_shadow(p, f, steps=48, k=12.0, tmax=8.0):
    res = np.ones(len(p)); t = np.full(len(p), 0.03); act = np.ones(len(p), bool)
    for _ in range(steps):
        idx = np.nonzero(act)[0]
        if idx.size == 0: break
        h = f(p[idx] + SUN * t[idx, None])
        res[idx] = np.minimum(res[idx], k * h / t[idx])
        t[idx] += np.clip(h, 0.02, 0.5)
        act[idx] = (h > 1e-3) & (t[idx] < tmax)
    return np.clip(res, 0, 1)

RNG = np.random.default_rng(7)
def hemi_dirs(n_samples):
    u1, u2 = RNG.random(n_samples), RNG.random(n_samples)   # cosine-weighted, +Z hemisphere
    r, phi = np.sqrt(u1), 2 * np.pi * u2
    return np.stack([r * np.cos(phi), r * np.sin(phi), np.sqrt(1 - u1)], 1)
AO_DIRS = hemi_dirs(32)

def basis(n):
    a = np.where(np.abs(n[:, :1]) > 0.9, [[0, 1, 0]], [[1, 0, 0]])
    t = np.cross(n, a); t /= np.linalg.norm(t, axis=1, keepdims=True)
    return t, np.cross(n, t)

def ambient_occ(p, n, f, steps=10, maxd=1.5):
    t1, t2 = basis(n); vis = np.zeros(len(p))
    for d in AO_DIRS:
        w = t1 * d[0] + t2 * d[1] + n * d[2]
        t = np.full(len(p), 0.04); hit = np.zeros(len(p), bool)
        for _ in range(steps):
            idx = np.nonzero(~hit & (t < maxd))[0]
            if idx.size == 0: break
            h = f(p[idx] + w[idx] * t[idx, None])
            hit[idx] |= h < 2e-3
            t[idx] += np.maximum(h, 0.03)
        vis += ~hit
    return vis / len(AO_DIRS)

def camera_rays(eye, look, W, H, fov=1.0):
    fw = look - eye; fw /= np.linalg.norm(fw)
    rt = np.cross(fw, [0, 1, 0]); rt /= np.linalg.norm(rt); up = np.cross(rt, fw)
    x = (np.arange(W) + 0.5) / W * 2 - 1; y = (np.arange(H) + 0.5) / H * 2 - 1
    X, Y = np.meshgrid(x * W / H * np.tan(fov / 2), -y * np.tan(fov / 2))
    d = fw + X.reshape(-1, 1) * rt + Y.reshape(-1, 1) * up
    return np.repeat(eye[None], W * H, 0), d / np.linalg.norm(d, axis=1, keepdims=True)

def primary(o, d, f, steps=96, tmax=25):
    t = np.zeros(len(o)); hit = np.zeros(len(o), bool); act = np.ones(len(o), bool)
    for _ in range(steps):
        idx = np.nonzero(act)[0]
        if idx.size == 0: break
        h = f(o[idx] + d[idx] * t[idx, None])
        t[idx] += h
        hit[idx] = h < 1e-3
        act[idx] = ~hit[idx] & (t[idx] < tmax)
    return t, hit

def albedo(p):
    chk = ((np.floor(p[:, 0]) + np.floor(p[:, 2])) % 2 == 0) & (p[:, 1] < 0.01)
    a = np.tile([0.75, 0.72, 0.68], (len(p), 1)); a[chk] = [0.45, 0.45, 0.5]
    return a

SKY = np.array([0.35, 0.45, 0.65]); SUNC = np.array([1.6, 1.45, 1.25])
def shade(p, n, sh, ao, d):
    ndl = np.clip(n @ SUN, 0, 1)[:, None]
    return albedo(p) * (SUNC * ndl * sh[:, None] + SKY * ao[:, None])

def finish(col, hit, d, W, H):
    sky = SKY + 0.4 * (1 - np.clip(d[:, 1:2], 0, 1))
    img = np.where(hit[:, None], col, sky)
    return np.clip(img / (1 + img), 0, 1) ** (1 / 2.2)   # tonemap + gamma

# ---------------- REFERENCE (full per-frame compute) ----------------
def render_reference(eye, look, W, H, f=sdf):
    o, d = camera_rays(eye, look, W, H); t, hit = primary(o, d, f)
    col = np.zeros((len(o), 3)); idx = np.nonzero(hit)[0]
    p = o[idx] + d[idx] * t[idx, None]; n = normal(p, f); ps = p + n * 2e-3
    col[idx] = shade(p, n, soft_shadow(ps, f), ambient_occ(ps, n, f), d[idx])
    return finish(col, hit, d, W, H).reshape(H, W, 3)

# ---------------- OFFLINE BAKE (=> stored in Telegram) ----------------
LO = np.array([-4.0, -0.25, -4.0]); HI = np.array([4.0, 2.75, 4.0])
AXES = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)

def bake(res, f=sdf):
    nx, ny, nz = res
    gx, gy, gz = [np.linspace(LO[i], HI[i], r) for i, r in enumerate(res)]
    P = np.stack(np.meshgrid(gx, gy, gz, indexing='ij'), -1).reshape(-1, 3)
    # push points that lie inside/near geometry out to the surface shell (avoids black leaks)
    for _ in range(4):
        h = f(P); n = normal(P, f)
        P = np.where((h < 0.04)[:, None], P + n * (0.04 - h)[:, None], P)
    shadow = soft_shadow(P, f)
    cube = np.stack([ambient_occ(P, np.tile(a, (len(P), 1)), f) for a in AXES], 1)
    vol = np.concatenate([shadow[:, None], cube], 1).reshape(nx, ny, nz, 7)
    return vol.astype(np.float16)

def trilinear(vol, p):
    res = np.array(vol.shape[:3]); g = (p - LO) / (HI - LO) * (res - 1)
    g = np.clip(g, 0, res - 1 - 1e-6); i0 = np.floor(g).astype(int); fr = g - i0
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (fr[:, 0] if dx else 1 - fr[:, 0]) * (fr[:, 1] if dy else 1 - fr[:, 1]) * (fr[:, 2] if dz else 1 - fr[:, 2])
                out = out + w[:, None] * vol[i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz].astype(np.float32)
    return out

# ---------------- HALO RUNTIME (phone side) ----------------
def render_halo(eye, look, W, H, vol, f=sdf):
    o, d = camera_rays(eye, look, W, H); t, hit = primary(o, d, f)
    col = np.zeros((len(o), 3)); idx = np.nonzero(hit)[0]
    p = o[idx] + d[idx] * t[idx, None]; n = normal(p, f)
    voxel = ((HI - LO) / (np.array(vol.shape[:3]) - 1)).min()
    L = trilinear(vol, p + n * 0.6 * voxel)
    sh = L[:, 0]; c = L[:, 1:]; n2 = n * n                           # ambient-cube evaluation
    ao = (n2[:, 0] * np.where(n[:, 0] > 0, c[:, 0], c[:, 1]) + n2[:, 1] * np.where(n[:, 1] > 0, c[:, 2], c[:, 3])
          + n2[:, 2] * np.where(n[:, 2] > 0, c[:, 4], c[:, 5]))
    col[idx] = shade(p, n, np.clip(sh, 0, 1), np.clip(ao, 0, 1), d[idx])
    return finish(col, hit, d, W, H).reshape(H, W, 3)

def psnr(a, b): return 10 * np.log10(1.0 / np.mean((a - b) ** 2))

def measure(fn, *a):
    EVALS[0] = 0; t0 = time.perf_counter(); img = fn(*a); return img, EVALS[0], time.perf_counter() - t0

if __name__ == "__main__":
    W, H = int(sys.argv[1]), int(sys.argv[2]); res = tuple(int(x) for x in sys.argv[3].split(','))
    t0 = time.perf_counter(); EVALS[0] = 0; vol = bake(res); bake_s = time.perf_counter() - t0; bake_evals = EVALS[0]
    blob = zlib.compress(vol.tobytes(), 9); np.save('halo/bake/vol.npy', vol)
    views = {"view_A": ([4.5, 2.6, 5.0], [0, 0.5, 0]), "view_B": ([-5.0, 1.6, 2.5], [0.3, 0.6, 0]),
             "view_C": ([1.0, 4.5, -5.5], [0, 0.3, 0.2])}
    rows = []
    for name, (e, l) in views.items():
        e, l = np.array(e, float), np.array(l, float)
        ref, ev_r, s_r = measure(render_reference, e, l, W, H)
        hal, ev_h, s_h = measure(render_halo, e, l, W, H, vol)
        np.save(f'halo/bake/{name}_ref.npy', ref); np.save(f'halo/bake/{name}_halo.npy', hal)
        rows.append(dict(view=name, ref_evals=ev_r, halo_evals=ev_h, eval_fraction=ev_h / ev_r,
                         ref_s=s_r, halo_s=s_h, time_fraction=s_h / s_r, psnr_db=psnr(ref, hal)))
    out = dict(W=W, H=H, grid=res, bake_seconds=bake_s, bake_evals=bake_evals,
               raw_bytes=vol.nbytes, zlib_bytes=len(blob), rows=rows)
    json.dump(out, open(f'halo/bake/results_{res[0]}.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))
