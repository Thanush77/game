"""Dense Frame Graph patch: 6x6 nodes at 0.1 m, 128 headings, 160x90.
Encoding layouts:
  rot_g{G}: per-node rotation clip (128 frames), keyframe every G frames (random-access cost)
  trans   : per-heading serpentine clip across the 36 nodes (translation coherence)
"""
import os, sys, json, numpy as np, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import framegraph as F, analyze_helpers as A
import subprocess

NHD, S = 128, 0.1
X0, Z0 = 3.5, 3.5                       # open area, clear of geometry
GRID = [(X0 + S * i, Z0 + S * j) for i in range(6) for j in range(6)]

def render(args):
    x, z, k = args; return F.render_pose((x, z, 2 * np.pi * k / NHD))

def encode_g(clip, crf, path, gop):
    n, h, w, _ = clip.shape
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "30",
           "-i", "-", "-c:v", "libx265", "-preset", "medium", "-crf", str(crf), "-g", str(gop),
           "-pix_fmt", "yuv420p", "-tag:v", "hvc1", "-x265-params", f"log-level=error:keyint={gop}:min-keyint={gop}:scenecut=0", path]
    subprocess.run(cmd, input=np.ascontiguousarray(clip).tobytes(), check=True); return os.path.getsize(path)

if __name__ == "__main__":
    from multiprocessing import Pool
    t0 = time.perf_counter()
    with Pool(4, initializer=F._init) as pool:
        imgs = pool.map(render, [(x, z, k) for (x, z) in GRID for k in range(NHD)], chunksize=16)
    fr = np.stack(imgs).reshape(len(GRID), NHD, F.Hh, F.W, 3); np.save(f"{HERE}/dense_frames.npy", fr)
    render_s = time.perf_counter() - t0; res = dict(render_seconds=render_s, nodes=len(GRID), headings=NHD, spacing=S, rows=[])
    p = f"{HERE}/dense_tmp.mp4"
    for crf in (23, 28):
        for gop in (8, 16, 32, 128):
            tot = sum(encode_g(fr[n], crf, p, gop) for n in range(len(GRID)))
            res["rows"].append(dict(layout=f"rot_g{gop}", crf=crf, bytes_per_node=tot / len(GRID),
                                    bytes_per_frame=tot / (len(GRID) * NHD), max_decode_to_reach=gop - 1))
            print(res["rows"][-1], flush=True)
        order = [6 * i + (j if i % 2 == 0 else 5 - j) for i in range(6) for j in range(6)]  # serpentine
        tot = 0; cps = []
        for k in range(NHD):
            clip = fr[order, k]; tot += encode_g(clip, crf, p, 36)
            if k % 32 == 0: cps.append(np.mean([A.psnr8(a, b) for a, b in zip(clip, A.decode(p, *clip.shape[:3]))]))
        res["rows"].append(dict(layout="trans_g36", crf=crf, bytes_per_node=tot / len(GRID),
                                bytes_per_frame=tot / (len(GRID) * NHD), codec_psnr=float(np.mean(cps))))
        print(res["rows"][-1], flush=True)
    os.remove(p); json.dump(res, open(f"{HERE}/dense.json", "w"), indent=1)
