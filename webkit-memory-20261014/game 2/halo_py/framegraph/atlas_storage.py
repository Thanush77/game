import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dynamic_aa as DA, dynamic_layers as Dl, framegraph as F, aa_av1 as AV
Dl.N_YAW = 256; Dl.R_BINS = np.geomspace(0.8, 10, 30)
def job(key):
    Dl.N_YAW = 256; Dl.R_BINS = np.geomspace(0.8, 10, 30); return DA.atlas_job(key)
if __name__ == "__main__":
    from multiprocessing import Pool
    out = {}
    with Pool(4, initializer=F._init) as pool:
        for ir in (0, 15, 29):
            ring = pool.map(job, [(iy, ir) for iy in range(256)], chunksize=8)
            prem = np.stack([r[1] for r in ring]); al = np.stack([r[2] for r in ring])
            col8 = (np.clip(prem, 0, 1) * 255 + 0.5).astype(np.uint8); a8 = np.repeat((al[..., None] * 255 + 0.5).astype(np.uint8), 3, -1)
            b = AV.enc(col8, "av1", 30, "ring.mkv", gop=32) + AV.enc(a8, "av1", 30, "ring.mkv", gop=32)
            out[f"ring_{ir}_dist_{Dl.R_BINS[ir]:.2f}m"] = b; print(ir, round(Dl.R_BINS[ir], 2), "m:", b, "bytes / 256 sprites", flush=True)
    os.remove("ring.mkv"); out["atlas_total_est_bytes_256x30"] = float(np.mean([v for v in out.values()])) * 30
    json.dump(out, open("atlas_storage.json", "w"), indent=1); print("atlas estimate MB", round(out["atlas_total_est_bytes_256x30"] / 1e6, 2))
