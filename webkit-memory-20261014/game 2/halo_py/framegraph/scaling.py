"""Experiment 4: measured storage scaling of Cube-Node path streams.
Face resolution 160/320/640 px x scene detail {plain, textured (GTA-like high-frequency albedo)}.
Path: z=4.0, x in [-2.5, 2.5], 0.1 m steps (51 positions); drive subset = every 5th (0.5 m)."""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import framegraph as F, cubenode as C, dense as D, analyze_helpers as A
H = F.H
_plain_albedo = H.albedo

def textured_albedo(p):
    """Base albedo x multi-octave procedural detail (bricks/asphalt-like high-frequency content)."""
    a = _plain_albedo(p); x, y, z = p[:, 0], p[:, 1], p[:, 2]; n = np.zeros(len(p))
    for k, f in enumerate((3.1, 7.3, 17.9, 41.3, 97.1, 211.7)):
        n += (0.7 ** k) * np.sin(f * x + 1.7 * k) * np.sin(f * 1.13 * y + 0.6 * k) * np.sin(f * 0.91 * z + 2.3 * k)
    stripes = 0.15 * (np.sin(25 * x) > 0.6) * (p[:, 1] < 0.01)                     # road markings
    tiles = 0.12 * np.sin(13.0 * np.floor(4 * x) + 7.0 * np.floor(4 * z))            # per-tile variation
    return np.clip(a * (0.75 + 0.6 * n[:, None] + tiles[:, None]) + stripes[:, None], 0, 1)

def job(args):
    x, z, Fs, detail = args
    H.albedo = textured_albedo if detail == "textured" else _plain_albedo
    return C.render_faces((x, z, Fs))

if __name__ == "__main__":
    from multiprocessing import Pool
    xs = np.round(np.arange(-2.5, 2.5001, 0.1), 3); out = []; t0 = time.perf_counter(); p = f"{HERE}/sc_tmp.mp4"
    with Pool(4, initializer=F._init) as pool:
        for detail in ("plain", "textured"):
            for Fs in (160, 320, 640):
                pf = np.stack(pool.map(job, [(x, 4.0, Fs, detail) for x in xs], chunksize=2))
                if Fs == 160: np.save(f"{HERE}/scaling_{detail}_160.npy", pf)
                for step in (1, 5):
                    for crf in (23, 28):
                        tot = 0; cps = []
                        for fi in range(6):
                            clip = pf[::step, fi]; tot += D.encode_g(clip, crf, p, 30)
                            if fi in (0, 2): cps.append(np.mean([A.psnr8(a, b) for a, b in zip(clip, A.decode(p, *clip.shape[:3]))]))
                        n = len(pf[::step])
                        out.append(dict(detail=detail, face_px=Fs, step_m=round(0.1 * step, 2), crf=crf, nodes=n,
                                        bytes_per_node=tot / n, codec_psnr=float(np.mean(cps))))
                        print(out[-1], round(time.perf_counter() - t0), flush=True)
    os.remove(p); json.dump(out, open(f"{HERE}/scaling.json", "w"), indent=1)
