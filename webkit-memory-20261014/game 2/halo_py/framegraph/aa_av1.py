"""Experiment 6: does realistic anti-aliasing + AV1 bring the textured-scene bitrate down?
Textured Cube-Node path (51 positions, 0.1 m). 320 px faces: no-AA vs 2x2-supersampled (render 640, box
downsample). Codecs: HEVC (x265) vs AV1 (SVT-AV1) at several quality settings -> bytes at equal PSNR."""
import os, sys, json, subprocess, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import framegraph as F, scaling as S, analyze_helpers as A

def enc(clip, codec, q, path, gop=30):
    n, h, w, _ = clip.shape
    if codec == "hevc":
        v = ["-c:v", "libx265", "-preset", "medium", "-crf", str(q), "-x265-params", f"log-level=error:keyint={gop}:min-keyint={gop}:scenecut=0"]
    else:
        v = ["-c:v", "libsvtav1", "-preset", "6", "-crf", str(q), "-g", str(gop), "-svtav1-params", "scd=0"]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "30", "-i", "-",
           *v, "-pix_fmt", "yuv420p", path]
    subprocess.run(cmd, input=np.ascontiguousarray(clip).tobytes(), check=True); return os.path.getsize(path)

if __name__ == "__main__":
    from multiprocessing import Pool
    xs = np.round(np.arange(-2.5, 2.5001, 0.1), 3); t0 = time.perf_counter()
    with Pool(4, initializer=F._init) as pool:
        hi = np.stack(pool.map(S.job, [(x, 4.0, 640, "textured") for x in xs], chunksize=2))
        noaa = np.stack(pool.map(S.job, [(x, 4.0, 320, "textured") for x in xs], chunksize=2))
    aa = (hi.reshape(len(xs), 6, 320, 2, 320, 2, 3).astype(np.float32).mean((3, 5)) + 0.5).astype(np.uint8)
    np.save(f"{HERE}/aa_textured_320.npy", aa); np.save(f"{HERE}/noaa_textured_320.npy", noaa)
    out = []; p = f"{HERE}/aa_tmp.mkv"
    for name, pf in (("noAA", noaa), ("AA2x2", aa)):
        for codec, qs in (("hevc", (23, 28, 33)), ("av1", (30, 38, 46))):
            for step in (1, 5):
                for q in qs:
                    tot, ps = 0, []
                    for fi in range(6):
                        clip = pf[::step, fi]; tot += enc(clip, codec, q, p)
                        if fi in (0, 1, 2, 3): ps.append(np.mean([A.psnr8(a, b) for a, b in zip(clip, A.decode(p, *clip.shape[:3]))]))
                    n = len(pf[::step]); out.append(dict(aa=name, codec=codec, q=q, step_m=round(0.1 * step, 2),
                                                        bytes_per_node=tot / n, psnr=float(np.mean(ps))))
                    print(out[-1], round(time.perf_counter() - t0), flush=True)
    os.remove(p); json.dump(out, open(f"{HERE}/aa_av1.json", "w"), indent=1)
