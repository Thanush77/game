"""
Experiment 5: moving objects with NO game rendering on the phone.
Runtime = compositor only: background view split into N pre-computed DEPTH LAYERS (masks),
a pre-rendered car SPRITE placed by a pre-computed timeline (screen pos, scale, sprite id) and
inserted between layers by its distance. Compared with a true render of the scene with the car.
Variants: exact sprite + per-pixel depth (ideal), exact sprite + N layers (N=2,4,8),
atlas sprite (64 yaw x 5 distances, rendered once at a canonical spot) + 4 layers, and the same
with a per-timeline-step brightness factor from the baked light volume ("probe").
Also measures the storage of depth-layer masks along the Cube-Node path.
"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import framegraph as F, cubenode as C, dense as D, analyze_helpers as A
H = F.H
HALF = np.array([0.45, 0.22, 0.22]); RND = 0.06; CY = 0.3; CANON = np.array([3.2, CY, 3.2])
S_ATLAS, EXTENT = 96, 1.4
CAMS = [((-2.0, 4.0), -1.9), ((0.0, 4.0), -1.5708), ((2.5, 4.0), -1.25)]
ROUTES = {"hidden_z-2.3": -2.3, "open_z2.9": 2.9}
TS = np.linspace(-4.0, 4.0, 40)
R_BINS = np.geomspace(0.8, 10, 10); N_YAW = 64

def car_sdf(c):
    def f(p):
        q = np.abs(p - c) - (HALF - RND); return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - RND
    return f

def shade(eye, d, f, car_c=None):
    o = np.repeat(eye[None], len(d), 0); t, hit = H.primary(o, d, f)
    col = np.zeros((len(o), 3)); idx = np.nonzero(hit)[0]
    p = o[idx] + d[idx] * t[idx, None]; n = H.normal(p, f)
    vox = ((H.HI - H.LO) / (np.array(F.VOL.shape[:3]) - 1)).min(); L = H.trilinear(F.VOL, p + n * 0.6 * vox)
    c = L[:, 1:]; n2 = n * n
    ao = (n2[:, 0] * np.where(n[:, 0] > 0, c[:, 0], c[:, 1]) + n2[:, 1] * np.where(n[:, 1] > 0, c[:, 2], c[:, 3])
          + n2[:, 2] * np.where(n[:, 2] > 0, c[:, 4], c[:, 5]))
    alb = H.albedo(p)
    if car_c is not None: alb[car_sdf(car_c)(p) < 5e-3] = [0.72, 0.12, 0.08]
    ndl = np.clip(n @ H.SUN, 0, 1)[:, None]
    col[idx] = alb * (H.SUNC * ndl * np.clip(L[:, 0], 0, 1)[:, None] + H.SKY * np.clip(ao, 0, 1)[:, None])
    return np.clip(H.finish(col, hit, d, 0, 0), 0, 1), hit, np.where(hit, t, np.inf)

def basis(eye, look):
    fw = look - eye; fw /= np.linalg.norm(fw); rt = np.cross(fw, [0, 1, 0]); rt /= np.linalg.norm(rt); return fw, rt, np.cross(rt, fw)

def cam(ci):
    (x, z), h = CAMS[ci]; eye = np.array([x, F.EYE_Y, z]); return eye, F.look_of(eye, h)

def car_center(route, t): return np.array([t, CY, ROUTES[route]])

# ---------- jobs ----------
def job_background(ci):
    eye, look = cam(ci); _, d = H.camera_rays(eye, look, F.W, F.Hh); img, hit, dep = shade(eye, d, H.sdf)
    ground = hit & ((eye[1] + d[:, 1] * np.where(hit, dep, 0)) < 0.01)          # pre-computed ground mask
    return ci, img, np.where(ground, np.inf, dep)                                # ground = back layer

def job_truth(a):
    ci, route, k = a; eye, look = cam(ci); c = car_center(route, TS[k]); cf = car_sdf(c)
    _, d = H.camera_rays(eye, look, F.W, F.Hh); img, _, _ = shade(eye, d, lambda p: np.minimum(H.sdf(p), cf(p)), c); return a, img

def job_exact_sprite(a):
    ci, route, k = a; eye, look = cam(ci); c = car_center(route, TS[k])
    _, d = H.camera_rays(eye, look, F.W, F.Hh); img, hit, dep = shade(eye, d, car_sdf(c), c); return a, img, hit, dep

def job_atlas(key):
    iy, ir = key; yaw = 2 * np.pi * iy / N_YAW; r = R_BINS[ir]
    eye = CANON + np.array([r * np.cos(yaw), F.EYE_Y - CY, r * np.sin(yaw)])
    fov = 2 * np.arctan((EXTENT / 2) / np.linalg.norm(eye - CANON))
    _, d = H.camera_rays(eye, CANON, S_ATLAS, S_ATLAS, fov); img, hit, _ = shade(eye, d, car_sdf(CANON), CANON)
    return key, img.reshape(S_ATLAS, S_ATLAS, 3), hit.reshape(S_ATLAS, S_ATLAS).astype(np.float32)

def atlas_key(eye, c):
    rel = eye - c; yaw = np.arctan2(rel[2], rel[0]); r = np.hypot(rel[0], rel[2])
    return int(np.round(yaw / (2 * np.pi / N_YAW))) % N_YAW, int(np.argmin(np.abs(R_BINS - r)))

def place_sprite(eye, look, c, spr, alpha, key=None):
    """Compositor emulation: the sprite is warped by an exact homography (rotation + scale) from its
    atlas camera to the actual view direction, then bilinear-sampled. Exact up to the quantization
    of the relative position (yaw, distance)."""
    if key is None: key = atlas_key(eye, c)
    iy, ir = key; yaw = 2 * np.pi * iy / N_YAW; r = R_BINS[ir]
    eye_s = CANON + np.array([r * np.cos(yaw), F.EYE_Y - CY, r * np.sin(yaw)]); dist_q = np.linalg.norm(eye_s - CANON)
    fw_s, rt_s, up_s = basis(eye_s, CANON); ts = (EXTENT / 2) / dist_q                 # tan(fov_s/2)
    fw_a, rt_a, up_a = basis(eye, c); dist = np.linalg.norm(c - eye)
    _, d = H.camera_rays(eye, look, F.W, F.Hh)
    af, ar, au = d @ fw_a, d @ rt_a, d @ up_a
    scale = dist / dist_q
    tu, tv = ar / np.maximum(af, 1e-6) * scale, au / np.maximum(af, 1e-6) * scale     # tangent coords in sprite frame
    su = (tu / ts + 1) * S_ATLAS / 2 - 0.5; sv = (1 - tv / ts) * S_ATLAS / 2 - 0.5
    ok = (af > 0) & (su >= 0) & (su < S_ATLAS - 1) & (sv >= 0) & (sv < S_ATLAS - 1)
    su, sv = np.clip(su, 0, S_ATLAS - 1.001), np.clip(sv, 0, S_ATLAS - 1.001)
    x0, y0 = su.astype(int), sv.astype(int); fx, fy = (su - x0)[:, None], (sv - y0)[:, None]
    def bil(im):
        im = im.reshape(S_ATLAS, S_ATLAS, -1)
        return (im[y0, x0] * (1 - fx) * (1 - fy) + im[y0, x0 + 1] * fx * (1 - fy) + im[y0 + 1, x0] * (1 - fx) * fy + im[y0 + 1, x0 + 1] * fx * fy)
    col = bil(spr).reshape(F.Hh, F.W, 3); a = (bil(alpha)[:, 0] * ok).reshape(F.Hh, F.W)
    return col, a, dist

def composite(bg, bg_depth, car_col, car_a, car_depth_px, edges=None, car_dist=None):
    """edges=None -> ideal per-pixel depth test; else layered: background pixels in bins nearer
    than or equal to the car's bin are drawn over the car."""
    if edges is None: front = bg_depth < car_depth_px
    else: front = np.searchsorted(edges, bg_depth) <= np.searchsorted(edges, car_dist)
    a = np.where(front, 0.0, car_a)[..., None]
    return np.clip(a * car_col + (1 - a) * bg, 0, 1)

def probe(c):
    """Per-step brightness factor from the baked light volume (data, precomputed)."""
    def lum(q):
        L = H.trilinear(F.VOL, q[None])[0]; return 0.6 * 1.45 * L[0] + 0.45 * np.mean(L[1:])
    up = np.array([0, HALF[1] + 0.05, 0]); return lum(c + up) / lum(CANON + up)

def to8(x): return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)

def region_psnr(a, b, m):
    if m.sum() < 4: return None
    d = (a.astype(np.float32) - b.astype(np.float32))[m]; mse = np.mean(d ** 2); return 99.0 if mse == 0 else 10 * np.log10(255 ** 2 / mse)

def render_face_depths(args):
    x, z, Fs = args; eye = np.array([x, F.EYE_Y, z]); out = []
    for k in C.FACES:
        dd = C.face_dirs(k, Fs); o = np.repeat(eye[None], Fs * Fs, 0); t, hit = H.primary(o, dd, H.sdf)
        ground = hit & ((eye[1] + dd[:, 1] * np.where(hit, t, 0)) < 0.01)
        out.append(np.where(hit & ~ground, t, np.inf).reshape(Fs, Fs))
    return np.stack(out)

if __name__ == "__main__":
    from multiprocessing import Pool
    t0 = time.perf_counter(); res = dict(variants={}, notes="car casts no shadow in truth or sprites (baked lighting); see report")
    jobs = [(ci, r, k) for ci in range(len(CAMS)) for r in ROUTES for k in range(len(TS))]
    with Pool(4, initializer=F._init) as pool:
        bgs = {ci: (img.reshape(F.Hh, F.W, 3), dep.reshape(F.Hh, F.W)) for ci, img, dep in pool.map(job_background, range(len(CAMS)))}
        truths = dict(pool.map(job_truth, jobs, chunksize=4))
        exact = {a: (img.reshape(F.Hh, F.W, 3), hit.reshape(F.Hh, F.W).astype(np.float32), dep.reshape(F.Hh, F.W))
                 for a, img, hit, dep in pool.map(job_exact_sprite, jobs, chunksize=4)}
        keys = sorted({atlas_key(cam(ci)[0], car_center(r, TS[k])) for ci, r, k in jobs})
        atlas = {k: (img, al) for k, img, al in pool.map(job_atlas, keys, chunksize=2)}
        xs = np.round(np.arange(-2.5, 2.5001, 0.1), 3)
        face_depths = np.stack(pool.map(render_face_depths, [(x, 4.0, 160) for x in xs], chunksize=2))
    res["atlas_sprites_used"] = len(keys); res["atlas_full_size"] = N_YAW * len(R_BINS)
    variants = {"ideal_depth_test": None, "layers_2": np.geomspace(1.5, 15, 1), "layers_4": np.geomspace(1.5, 15, 3),
                "layers_8": np.geomspace(1.5, 15, 7)}
    scores = {v: {r: [] for r in ROUTES} for v in list(variants) + ["atlas_layers_4", "atlas_probe_layers_4"]}
    examples = {}
    for (ci, r, k) in jobs:
        bg, bd = bgs[ci]; tr8 = to8(truths[(ci, r, k)]); spr, sa, sd = exact[(ci, r, k)]
        eye, look = cam(ci); c = car_center(r, TS[k]); dist = np.linalg.norm(c - eye)
        region = (np.abs(tr8.astype(int) - to8(bg).astype(int)).sum(2) > 6) | (sa > 0)
        for v, e in variants.items():
            out = composite(bg, bd, spr, sa, sd, e, dist); p = region_psnr(to8(out), tr8, region)
            if p is not None: scores[v][r].append(p)
        img, al = atlas[atlas_key(eye, c)]; col, a, dd = place_sprite(eye, look, c, img, al)
        for v, fac in (("atlas_layers_4", 1.0), ("atlas_probe_layers_4", probe(c))):
            out = composite(bg, bd, np.clip(col * fac, 0, 1), a, None, variants["layers_4"], dist)
            p = region_psnr(to8(out), tr8, region)
            if p is not None: scores[v][r].append(p)
            if v == "atlas_probe_layers_4" and ci == 1 and k in (18, 22): examples[f"{r}_t{k}"] = (tr8, to8(out), to8(bg))
    for v, d in scores.items():
        res["variants"][v] = {r: dict(n=len(s), median=float(np.median(s)), p10=float(np.percentile(s, 10))) for r, s in d.items() if s}
        print(v, {r: (round(x["median"], 1), round(x["p10"], 1), x["n"]) for r, x in res["variants"][v].items()}, flush=True)
    np.savez_compressed(f"{HERE}/dynamic_examples.npz", **{k: np.stack(v) for k, v in examples.items()})
    # ---- storage of depth-layer masks along the path (4 layers -> 3 masks per face) ----
    p = f"{HERE}/mask_tmp.mp4"; mask_bytes = 0
    for e in np.geomspace(1.5, 15, 3):
        for fi in range(6):
            m = (face_depths[:, fi] < e).astype(np.uint8) * 255              # ground already excluded
            mask_bytes += D.encode_g(np.repeat(m[..., None], 3, -1), 23, p, 30)
    os.remove(p); res["mask_bytes_per_node_4layers_160px"] = mask_bytes / len(xs)
    res["seconds"] = time.perf_counter() - t0; print("mask bytes/node", res["mask_bytes_per_node_4layers_160px"])
    json.dump(res, open(f"{HERE}/dynamic_layers.json", "w"), indent=1)
