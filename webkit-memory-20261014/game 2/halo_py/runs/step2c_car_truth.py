"""STEP 2c: Core Animation car frames (homography sprites + soft depth layers) vs a true 2x2-AA render of the same view
with the three cars as geometry (dynamic_layers.shade, Halo lighting). Car-region PSNR as in dynamic_aa.py:
region = pixels where the truth differs from the car-free render by > 6 (sum |RGB|)."""
import glob, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); GAME = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "framegraph"))
import framegraph as F, dynamic_layers as Dl, analyze_helpers as A
H = F.H; W, Hh, SS = 960, 540, 2
def render(eye, h, cars):
    look = F.look_of(eye, h); _, d = H.camera_rays(eye, look, W * SS, Hh * SS)
    fs = [Dl.car_sdf(c) for c in cars]
    f = (lambda p: np.minimum.reduce([H.sdf(p)] + [g(p) for g in fs])) if cars else H.sdf
    o = np.repeat(eye[None], len(d), 0); t, hit = H.primary(o, d, f); col = np.zeros((len(o), 3)); idx = np.nonzero(hit)[0]
    p = o[idx] + d[idx] * t[idx, None]; n = H.normal(p, f)
    vox = ((H.HI - H.LO) / (np.array(F.VOL.shape[:3]) - 1)).min(); L = H.trilinear(F.VOL, p + n * 0.6 * vox); c = L[:, 1:]; n2 = n * n
    ao = (n2[:, 0] * np.where(n[:, 0] > 0, c[:, 0], c[:, 1]) + n2[:, 1] * np.where(n[:, 1] > 0, c[:, 2], c[:, 3]) + n2[:, 2] * np.where(n[:, 2] > 0, c[:, 4], c[:, 5]))
    alb = H.albedo(p)
    for g in fs: alb[g(p) < 5e-3] = [0.72, 0.12, 0.08]
    col[idx] = alb * (H.SUNC * np.clip(n @ H.SUN, 0, 1)[:, None] * np.clip(L[:, 0], 0, 1)[:, None] + H.SKY * np.clip(ao, 0, 1)[:, None])
    img = np.clip(H.finish(col, hit, d, 0, 0), 0, 1).reshape(Hh * SS, W * SS, 3)
    return (img.reshape(Hh, SS, W, SS, 3).mean((1, 3)) * 255 + 0.5).astype(np.uint8)
if __name__ == "__main__":
    F._init(); cap = sys.argv[1]; meta = json.load(open(os.path.join(cap, "correctness.json")))
    tl = json.load(open(os.path.join(GAME, "HaloCubeNode/Bundle/phase6a/cars_timeline.json"))); out = []
    for c in meta["captures"]:
        if c.get("variant") != "av1_cars": continue
        eye = np.array([-5 + 0.1 * c["node"], F.EYE_Y, 4.0]); cars = [np.array(k[int(round(c["t"] * 60))]) for k in tl["cars"]]
        img = np.fromfile(os.path.join(cap, c["file"]), np.uint8).reshape(Hh, W, 4)[..., :3]
        truth, bg = render(eye, c["heading"], cars), render(eye, c["heading"], [])
        region = np.abs(truth.astype(int) - bg.astype(int)).sum(2) > 6
        out.append(dict(file=c["file"], node=c["node"], heading=c["heading"], t=c["t"], car_region_pixels=int(region.sum()),
                        car_region_psnr=float(Dl.region_psnr(img, truth, region)), full_frame_psnr=float(A.psnr8(img, truth)),
                        car_distances_m=[float(np.linalg.norm(k - eye)) for k in cars]))
        print(out[-1], flush=True)
    json.dump(out, open(os.path.join(HERE, "step2c_car_truth.json"), "w"), indent=1)
