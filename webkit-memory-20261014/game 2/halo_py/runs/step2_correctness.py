"""STEP 2a/2c correctness: Core Animation cube captures from the iPhone vs the reprojection math.
Reprojection = cubenode.reproject generalised to the capture size (same face selection + bilinear sampling,
view_convention look=(cos h,-0.18,sin h), vertical FOV 1.0 rad, 16:9).
Two references per capture: (a) faces decoded on the Mac by ffmpeg from the same streams the phone played
(isolates compositor geometry/colour), (b) uncompressed source faces (adds codec error).
Usage: step2_correctness.py <captures_dir>"""
import json, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); GAME = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "framegraph"))
import framegraph as F, cubenode as C, analyze_helpers as A
H = F.H
FFMPEG = "/Users/syedkhaja/game/Reports/local/halo-tools/bin/ffmpeg"
FACES = list(C.FACES)

def decode(path, px):
    raw = subprocess.run([FFMPEG, "-loglevel", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, px, px, 3)

def reproject(faces, h, W, Hh):
    d = C.view_dirs(h, W, Hh); Fs = faces.shape[1]; out = np.zeros((len(d), 3)); best = np.full(len(d), -1.0); fid = np.zeros(len(d), int)
    for i, k in enumerate(FACES):
        s = d @ C.FACES[k][0]; m = s > best; best[m] = s[m]; fid[m] = i
    for i, k in enumerate(FACES):
        m = fid == i
        if not m.any(): continue
        fw, rt, up = C.FACES[k]; dd = d[m]; s = dd @ fw
        u = (dd @ rt) / s; v = (dd @ up) / s
        cx = np.clip((u + 1) / 2 * Fs - 0.5, 0, Fs - 1.001); cy = np.clip((1 - v) / 2 * Fs - 0.5, 0, Fs - 1.001)
        x0, y0 = np.floor(cx).astype(int), np.floor(cy).astype(int); fx, fy = (cx - x0)[:, None], (cy - y0)[:, None]
        img = faces[i].astype(np.float32)
        out[m] = (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy) + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8).reshape(Hh, W, 3)

if __name__ == "__main__":
    cap = sys.argv[1]; meta = json.load(open(os.path.join(cap, "correctness.json"))); F._init()
    dec = {"hevc": np.stack([decode(os.path.join(GAME, f"halo_cubenode/face_{f}.mp4"), 160) for f in FACES], 1),
           "av1": np.stack([decode(os.path.join(GAME, f"HaloCubeNode/Bundle/phase6a/av1_160/face_{f}.mp4"), 160) for f in FACES], 1)}
    bake = os.path.join(ROOT, "work/6a/bake160")
    src = {"av1": np.stack([np.fromfile(os.path.join(bake, f"face_{f}.rgb"), np.uint8).reshape(101, 160, 160, 3) for f in FACES], 1)
           if os.path.exists(os.path.join(bake, "face_px.rgb")) else None, "hevc": {}}
    rows = []
    for c in meta["captures"]:
        if "file" not in c or c["variant"] == "av1_cars": continue
        W, Hh = c["px"]; img = np.fromfile(os.path.join(cap, c["file"]), np.uint8).reshape(Hh, W, 4)[..., :3]
        codec = "av1" if c["variant"].startswith("av1") else "hevc"; n = c["node"]; h = c["heading"]
        ref_dec = reproject(dec[codec][n], h, W, Hh)
        if codec == "hevc":
            if n not in src["hevc"]: src["hevc"][n] = C.render_faces((float(np.round(-5 + 0.1 * n, 3)), 4.0, 160))
            s = src["hevc"][n]
        else: s = src["av1"][n] if src["av1"] is not None else None
        row = dict(variant=c["variant"], node=n, x=round(-5 + 0.1 * n, 3), heading=h, px=[W, Hh],
                   psnr_vs_reprojection_of_decoded_faces=float(A.psnr8(img, ref_dec)), mean_abs_rgb_diff=float(np.abs(img.astype(int) - ref_dec).mean()))
        if s is not None: row["psnr_vs_reprojection_of_source_faces"] = float(A.psnr8(img, reproject(s, h, W, Hh)))
        rows.append(row); print(row["variant"], n, round(h, 3), round(row["psnr_vs_reprojection_of_decoded_faces"], 2), flush=True)
    summary = {}
    for v in sorted({r["variant"] for r in rows}):
        p = [r["psnr_vs_reprojection_of_decoded_faces"] for r in rows if r["variant"] == v]
        q = [r.get("psnr_vs_reprojection_of_source_faces") for r in rows if r["variant"] == v and "psnr_vs_reprojection_of_source_faces" in r]
        summary[v] = dict(n=len(p), mean=float(np.mean(p)), min=float(np.min(p)), gate_35dB_all=bool(min(p) >= 35),
                          vs_source_mean=float(np.mean(q)) if q else None, vs_source_min=float(np.min(q)) if q else None)
    json.dump(dict(summary=summary, rows=rows), open(os.path.join(HERE, "step2_correctness.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))
