"""Experiment 5b: moving objects, anti-aliased (2x2 supersampling everywhere, as real games do).
Runtime = compositor only: background + soft depth-layer masks (ground = back layer) + car sprite
(premultiplied alpha) warped by a homography from its atlas camera. Reference = supersampled true
render of the scene with the car."""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import framegraph as F, dynamic_layers as Dl, dense as D
H = F.H; SS = 2; W2, H2 = F.W * SS, F.Hh * SS
EDGES = {"layers_2": np.geomspace(1.5, 15, 1), "layers_4": np.geomspace(1.5, 15, 3), "layers_8": np.geomspace(1.5, 15, 7)}
Dl.N_YAW = 64; Dl.R_BINS = np.geomspace(0.8, 10, 10); S2 = Dl.S_ATLAS * SS

def down(x): return x.reshape(F.Hh, SS, F.Wd if False else F.W, SS, *x.shape[2:]).mean((1, 3))

def bg_job(ci):
    eye, look = Dl.cam(ci); _, d = H.camera_rays(eye, look, W2, H2); img, hit, dep = Dl.shade(eye, d, H.sdf)
    ground = hit & ((eye[1] + d[:, 1] * np.where(hit, dep, 0)) < 0.01); dep = np.where(ground, np.inf, dep)
    return ci, img.reshape(H2, W2, 3), dep.reshape(H2, W2)

def truth_job(a):
    ci, r, k = a; eye, look = Dl.cam(ci); c = Dl.car_center(r, Dl.TS[k]); cf = Dl.car_sdf(c)
    _, d = H.camera_rays(eye, look, W2, H2); img, _, _ = Dl.shade(eye, d, lambda p: np.minimum(H.sdf(p), cf(p)), c)
    return a, img.reshape(H2, W2, 3)

def exact_job(a):
    ci, r, k = a; eye, look = Dl.cam(ci); c = Dl.car_center(r, Dl.TS[k])
    _, d = H.camera_rays(eye, look, W2, H2); img, hit, dep = Dl.shade(eye, d, Dl.car_sdf(c), c)
    return a, img.reshape(H2, W2, 3), hit.reshape(H2, W2).astype(np.float32), dep.reshape(H2, W2)

def atlas_job(key):
    iy, ir = key; yaw = 2 * np.pi * iy / Dl.N_YAW; r = Dl.R_BINS[ir]
    eye = Dl.CANON + np.array([r * np.cos(yaw), F.EYE_Y - Dl.CY, r * np.sin(yaw)])
    fov = 2 * np.arctan((Dl.EXTENT / 2) / np.linalg.norm(eye - Dl.CANON))
    _, d = H.camera_rays(eye, Dl.CANON, S2, S2, fov); img, hit, _ = Dl.shade(eye, d, Dl.car_sdf(Dl.CANON), Dl.CANON)
    img = img.reshape(S2, S2, 3); a = hit.reshape(S2, S2).astype(np.float32)
    S = Dl.S_ATLAS; prem = (img * a[..., None]).reshape(S, SS, S, SS, 3).mean((1, 3)); al = a.reshape(S, SS, S, SS).mean((1, 3))
    return key, prem, al

def to8(x): return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)

if __name__ == "__main__":
    from multiprocessing import Pool
    t0 = time.perf_counter(); jobs = [(ci, r, k) for ci in range(len(Dl.CAMS)) for r in Dl.ROUTES for k in range(len(Dl.TS))]
    with Pool(4, initializer=F._init) as pool:
        bgs = {ci: (img, dep) for ci, img, dep in pool.map(bg_job, range(len(Dl.CAMS)))}
        truths = dict(pool.map(truth_job, jobs, chunksize=4))
        exact = {a: (img, hit, dep) for a, img, hit, dep in pool.map(exact_job, jobs, chunksize=4)}
        keys = sorted({Dl.atlas_key(Dl.cam(ci)[0], Dl.car_center(r, Dl.TS[k])) for ci, r, k in jobs})
        atlas = {k: (p, a) for k, p, a in pool.map(atlas_job, keys, chunksize=2)}
    def dn(x): return x.reshape(F.Hh, SS, F.W, SS, *x.shape[2:]).mean((1, 3))
    names = ["ideal_depth_test"] + list(EDGES) + ["atlas_layers_4"]
    scores = {n: {r: [] for r in Dl.ROUTES} for n in names}; full = {n: [] for n in names}; examples = {}
    for (ci, r, k) in jobs:
        bg2, bd2 = bgs[ci]; bg = dn(bg2); tr = to8(dn(truths[(ci, r, k)])); spr2, sa2, sd2 = exact[(ci, r, k)]
        eye, look = Dl.cam(ci); c = Dl.car_center(r, Dl.TS[k]); dist = np.linalg.norm(c - eye)
        region = (np.abs(tr.astype(int) - to8(bg).astype(int)).sum(2) > 6) | (dn(sa2) > 0)
        if region.sum() < 4: continue
        outs = {}
        front2 = (bd2 < sd2).astype(np.float32); a2 = (1 - front2) * sa2                     # ideal, at 2x
        outs["ideal_depth_test"] = dn(a2[..., None] * spr2 + (1 - a2[..., None]) * bg2)
        car_p, car_a = dn(spr2 * sa2[..., None]), dn(sa2)
        for n, e in EDGES.items():
            kc = np.searchsorted(e, dist); upper = e[kc] if kc < len(e) else np.inf
            front = dn((bd2 < upper).astype(np.float32))[..., None]                             # soft pre-computed mask
            outs[n] = front * bg + (1 - front) * (car_p + (1 - car_a[..., None]) * bg)
        key = Dl.atlas_key(eye, c); prem, al = atlas[key]
        cp, ca, _ = Dl.place_sprite(eye, look, c, prem, al, key)
        e = EDGES["layers_4"]; kc = np.searchsorted(e, dist); upper = e[kc] if kc < len(e) else np.inf
        front = dn((bd2 < upper).astype(np.float32))[..., None]
        outs["atlas_layers_4"] = front * bg + (1 - front) * (cp + (1 - ca[..., None]) * bg)
        for n, o in outs.items():
            o8 = to8(o); p = Dl.region_psnr(o8, tr, region); scores[n][r].append(p); full[n].append(Dl.psnr8 if False else None)
            if n == "atlas_layers_4" and ci == 1 and r == "open_z2.9" and k in (16, 24): examples[f"{r}_t{k}"] = np.stack([tr, o8, to8(bg)])
            if n == "atlas_layers_4" and ci == 0 and r == "hidden_z-2.3" and k in (4, 8): examples[f"{r}_c0_t{k}"] = np.stack([tr, o8, to8(bg)])
    res = dict(variants={}, atlas_sprites_used=len(keys), atlas_full_size=Dl.N_YAW * len(Dl.R_BINS), supersampling=SS,
               notes="car casts no shadow (baked static lighting) in both truth and composite")
    for n, d in scores.items():
        allv = [x for s in d.values() for x in s]
        res["variants"][n] = dict(all=dict(n=len(allv), median=float(np.median(allv)), p10=float(np.percentile(allv, 10))),
                                  **{r: dict(n=len(s), median=float(np.median(s)), p10=float(np.percentile(s, 10))) for r, s in d.items() if s})
        print(n, {kk: (round(v["median"], 1), round(v["p10"], 1), v["n"]) for kk, v in res["variants"][n].items()}, flush=True)
    np.savez_compressed(f"{HERE}/dynamic_aa_examples.npz", **examples)
    res["seconds"] = time.perf_counter() - t0; json.dump(res, open(f"{HERE}/dynamic_aa.json", "w"), indent=1)
