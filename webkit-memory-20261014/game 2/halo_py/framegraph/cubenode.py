"""
Project Halo - Experiment 3: CUBE-NODE FRAME GRAPH.

(1) Per stored position, keep 6 cube faces (90 deg each). Any view direction at that position is
    an exact homography of the faces (pure rotation) -> iOS compositor layer transforms, no game
    rendering on the phone. Measure: reprojection error vs direct render, storage per node.
(2) Position: nearest node vs 4-node bilinear cross-fade (compositor opacity) at 0.5/0.25/0.1 m.
(3) Path streams: faces along a straight path encoded as video (inter-coded positions); bytes
    per node at 0.1 m (walking) and 0.5 m (driving @60 fps display) steps.
"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import framegraph as F, analyze_helpers as A, dense as D
H = F.H

FACES = {  # name: (forward, right, up) — right-handed with camera_rays convention (rt = fw x Y)
    "px": ([1, 0, 0], [0, 0, 1], [0, 1, 0]), "nx": ([-1, 0, 0], [0, 0, -1], [0, 1, 0]),
    "pz": ([0, 0, 1], [-1, 0, 0], [0, 1, 0]), "nz": ([0, 0, -1], [1, 0, 0], [0, 1, 0]),
    "py": ([0, 1, 0], [1, 0, 0], [0, 0, -1]), "ny": ([0, -1, 0], [1, 0, 0], [0, 0, 1])}
FACES = {k: tuple(np.array(v, float) for v in b) for k, b in FACES.items()}

def shade_rays(eye, d):
    o = np.repeat(eye[None], len(d), 0); t, hit = H.primary(o, d, H.sdf)
    col = np.zeros((len(o), 3)); idx = np.nonzero(hit)[0]
    p = o[idx] + d[idx] * t[idx, None]; n = H.normal(p, H.sdf)
    vox = ((H.HI - H.LO) / (np.array(F.VOL.shape[:3]) - 1)).min(); L = H.trilinear(F.VOL, p + n * 0.6 * vox)
    c = L[:, 1:]; n2 = n * n
    ao = (n2[:, 0] * np.where(n[:, 0] > 0, c[:, 0], c[:, 1]) + n2[:, 1] * np.where(n[:, 1] > 0, c[:, 2], c[:, 3])
          + n2[:, 2] * np.where(n[:, 2] > 0, c[:, 4], c[:, 5]))
    col[idx] = H.shade(p, n, np.clip(L[:, 0], 0, 1), np.clip(ao, 0, 1), d[idx])
    return np.clip(H.finish(col, hit, d, 0, 0), 0, 1)

def face_dirs(name, Fs):
    fw, rt, up = FACES[name]; u = (np.arange(Fs) + 0.5) / Fs * 2 - 1
    X, Y = np.meshgrid(u, -u)                                  # row 0 = top
    d = fw + X.reshape(-1, 1) * rt + Y.reshape(-1, 1) * up
    return d / np.linalg.norm(d, axis=1, keepdims=True)

def render_faces(args):
    x, z, Fs = args; eye = np.array([x, F.EYE_Y, z])
    return np.stack([(shade_rays(eye, face_dirs(k, Fs)).reshape(Fs, Fs, 3) * 255 + 0.5).astype(np.uint8) for k in FACES])

def view_dirs(h, W=F.W, Hh=F.Hh):
    eye = np.zeros(3); _, d = H.camera_rays(eye, F.look_of(eye, h), W, Hh); return d

def reproject(faces, h):
    """Emulates the compositor: each view pixel samples the cube face it hits (bilinear)."""
    d = view_dirs(h); Fs = faces.shape[1]; out = np.zeros((len(d), 3)); best = np.full(len(d), -1.0); fid = np.zeros(len(d), int)
    for i, k in enumerate(FACES):
        s = d @ FACES[k][0]; m = s > best; best[m] = s[m]; fid[m] = i
    for i, k in enumerate(FACES):
        m = fid == i
        if not m.any(): continue
        fw, rt, up = FACES[k]; dd = d[m]; s = dd @ fw
        u = (dd @ rt) / s; v = (dd @ up) / s
        cx = np.clip((u + 1) / 2 * Fs - 0.5, 0, Fs - 1.001); cy = np.clip((1 - v) / 2 * Fs - 0.5, 0, Fs - 1.001)
        x0, y0 = np.floor(cx).astype(int), np.floor(cy).astype(int); fx, fy = (cx - x0)[:, None], (cy - y0)[:, None]
        img = faces[i].astype(np.float32)
        out[m] = (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy)
                  + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8).reshape(F.Hh, F.W, 3)

if __name__ == "__main__":
    from multiprocessing import Pool
    res = {}; t0 = time.perf_counter(); rng = np.random.default_rng(5)
    with Pool(4, initializer=F._init) as pool:
        # ---- (1) reprojection accuracy at exact node positions, two face resolutions ----
        nodes = [(x, 4.0) for x in np.linspace(-4.5, 4.5, 10)]
        heads = rng.uniform(0, 2 * np.pi, (len(nodes), 4))
        truth = pool.map(F.render_pose, [(x, z, h) for (x, z), hs in zip(nodes, heads) for h in hs])
        res["reprojection"] = []
        for Fs in (160, 224):
            faces = pool.map(render_faces, [(x, z, Fs) for x, z in nodes])
            ps = [A.psnr8(truth[4 * n + j], reproject(faces[n], heads[n, j])) for n in range(len(nodes)) for j in range(4)]
            res["reprojection"].append(dict(face_px=Fs, psnr_mean=float(np.mean(ps)), psnr_min=float(np.min(ps)),
                                            pixels_per_node=6 * Fs * Fs, views_tested=len(ps)))
            print(res["reprojection"][-1], flush=True)
        # ---- (2) nearest vs 4-node cross-fade ----
        tr = np.load(f"{HERE}/truth.npy"); poses = np.load(f"{HERE}/truth_poses.npy")[:120]; tr = tr[:120]
        res["blend"] = []
        for s in (0.5, 0.25, 0.1):
            jobs, meta = [], []
            for (x, z, h) in poses:
                x0, z0 = np.floor(x / s) * s, np.floor(z / s) * s; fx, fz = (x - x0) / s, (z - z0) / s
                cs = [(x0, z0, (1 - fx) * (1 - fz)), (x0 + s, z0, fx * (1 - fz)), (x0, z0 + s, (1 - fx) * fz), (x0 + s, z0 + s, fx * fz)]
                cs = [c for c in cs if H.sdf(np.array([[c[0], F.EYE_Y, c[1]]]))[0] > 0.05]
                meta.append([c[2] for c in cs]); jobs += [(c[0], c[1], h) for c in cs]
            imgs = pool.map(F.render_pose, jobs, chunksize=8); k = 0; pn, pb = [], []
            for n, w in enumerate(meta):
                v = np.stack(imgs[k:k + len(w)]).astype(np.float32); k += len(w); w = np.array(w) / np.sum(w)
                pn.append(A.psnr8(tr[n], v[np.argmax(w)].astype(np.uint8)))
                pb.append(A.psnr8(tr[n], np.clip(np.tensordot(w, v, 1) + 0.5, 0, 255).astype(np.uint8)))
            res["blend"].append(dict(spacing_m=s, nearest_median=float(np.median(pn)), blend_median=float(np.median(pb)),
                                     nearest_p10=float(np.percentile(pn, 10)), blend_p10=float(np.percentile(pb, 10))))
            print(res["blend"][-1], flush=True)
        # ---- (3) path streams of cube faces ----
        path = [(x, 4.0) for x in np.arange(-5, 5.0001, 0.1)]
        pf = np.stack(pool.map(render_faces, [(x, z, 160) for x, z in path]))   # (N,6,160,160,3)
    np.save(f"{HERE}/path_faces.npy", pf)
    res["path"] = []; p = f"{HERE}/pf_tmp.mp4"
    for step in (1, 5):                      # 0.1 m (walk) and 0.5 m (drive @ 60 fps)
        for crf in (23, 28):
            tot = 0; cps = []
            for fi in range(6):
                clip = pf[::step, fi]; tot += D.encode_g(clip, crf, p, 30)
                if fi < 4: cps.append(np.mean([A.psnr8(a, b) for a, b in zip(clip, A.decode(p, *clip.shape[:3]))]))
            n = len(pf[::step])
            res["path"].append(dict(step_m=0.1 * step, crf=crf, nodes=n, bytes_per_node=tot / n, codec_psnr_side_faces=float(np.mean(cps))))
            print(res["path"][-1], flush=True)
    os.remove(p); res["seconds"] = time.perf_counter() - t0
    json.dump(res, open(f"{HERE}/cubenode.json", "w"), indent=1)
