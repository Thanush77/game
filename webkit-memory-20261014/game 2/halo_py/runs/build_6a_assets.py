"""Phase 6A player assets for HaloCubeNode/Bundle/phase6a:
- faces: plain scene, 2x2-supersampled, Metal Halo kernel (HaloFaceBake) at 160 px; quarter-res 80 px = 2x2 box of the 160 px AA render
- AV1 (libsvtav1 preset 6 crf 30, keyint 30 closed GOP) and HEVC fallback (libx265 crf 23, keyint 30, closed GOP)
- soft depth masks (near < 1.5 m, all non-ground objects) at 160 px from the same bake
- car sprite atlas 64 yaw x 10 distances, 96 px, premultiplied RGBA, rendered by dynamic_aa.atlas_job (2x2 AA)
- 3-car timeline at 60 Hz for 60 s
Run as a file (multiprocessing)."""
import json, os, subprocess, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); GAME = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "framegraph"))
FFMPEG = "/Users/syedkhaja/game/Reports/local/halo-tools/bin/ffmpeg"
BAKE = os.path.join(GAME, "HaloCubeNode/Bake/.build/release/HaloFaceBake")
OUT = os.path.join(GAME, "HaloCubeNode/Bundle/phase6a"); WORK = os.path.join(GAME, "halo_py/work/6a")
FACES = ["px", "nx", "pz", "nz", "py", "ny"]

def encode(frames, codec, path):
    n, h, w, _ = frames.shape
    if codec == "av1":
        v = ["-c:v", "libsvtav1", "-preset", "6", "-crf", "30", "-g", "30", "-svtav1-params", "scd=0:irefresh-type=2"]
    else:
        v = ["-c:v", "libx265", "-preset", "medium", "-crf", "23", "-tag:v", "hvc1",
             "-x265-params", "log-level=error:keyint=30:min-keyint=30:scenecut=0:open-gop=0"]
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "30", "-i", "-", *v,
           "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt470bg", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1", path]
    subprocess.run(cmd, input=np.ascontiguousarray(frames).tobytes(), check=True); return os.path.getsize(path)

def atlas_job(key):
    import dynamic_aa as DA
    return DA.atlas_job(key)

def tri(t, lo, hi, speed, phase):
    L = hi - lo; u = ((t * speed / L) + phase) % 2.0
    return lo + (u if u < 1 else 2 - u) * L

if __name__ == "__main__":
    from multiprocessing import Pool
    import framegraph as F, dynamic_aa as DA, dynamic_layers as Dl
    os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True); t0 = time.perf_counter(); report = {}
    shader = os.path.join(GAME, "HaloMetalBench/Sources/HaloMetalCore/Shaders.metal")
    volume = os.path.join(GAME, "HaloMetalBench/Sources/HaloMetalCore/Assets/volume.f16.bin")
    if not os.path.exists(os.path.join(WORK, "bake160/bake.json")): subprocess.run([BAKE, "--face-px", "160", "--ss", "2", "--scene", "plain", "--x0", "-5", "--x1", "5", "--step", "0.1",
                    "--z", "4.0", "--out", os.path.join(WORK, "bake160"), "--masks", "--phase2-shader", shader, "--volume", volume], check=True)
    report["bake"] = json.load(open(os.path.join(WORK, "bake160/bake.json")))
    os.makedirs(os.path.join(OUT, "masks_160"), exist_ok=True)
    sizes = {}
    for f in FACES:
        full = np.fromfile(os.path.join(WORK, f"bake160/face_{f}.rgb"), np.uint8).reshape(101, 160, 160, 3)
        quarter = (full.reshape(101, 80, 2, 80, 2, 3).astype(np.float32).mean((2, 4)) + 0.5).astype(np.uint8)
        for codec in ("av1", "hevc"):
            for px, frames in ((160, full), (80, quarter)):
                d = os.path.join(OUT, f"{codec}_{px}"); os.makedirs(d, exist_ok=True)
                sizes[f"{codec}_{px}_{f}"] = encode(frames, codec, os.path.join(d, f"face_{f}.mp4"))
        m = np.fromfile(os.path.join(WORK, f"bake160/mask_{f}.u8x2"), np.uint8)
        m.tofile(os.path.join(OUT, f"masks_160/mask_{f}.u8x2"))
        for which, plane in (("near", m.reshape(101, 160, 160, 2)[..., 0]), ("objects", m.reshape(101, 160, 160, 2)[..., 1])):
            sizes[f"mask_{which}_av1_{f}"] = encode(np.repeat(plane[..., None], 3, -1), "av1", os.path.join(WORK, "mask_tmp.mp4"))
    report["bytes"] = sizes
    for codec in ("av1", "hevc"):
        for px in (160, 80):
            report[f"bytes_per_position_{codec}_{px}"] = sum(v for k, v in sizes.items() if k.startswith(f"{codec}_{px}_")) / 101
    report["mask_bytes_per_position_av1_2masks"] = sum(v for k, v in sizes.items() if k.startswith("mask_")) / 101
    # car atlas (dynamic_aa_64x10 configuration)
    keys = [(iy, ir) for iy in range(Dl.N_YAW) for ir in range(len(Dl.R_BINS))]
    with Pool(4, initializer=F._init) as pool:
        ring = pool.map(atlas_job, keys, chunksize=8)
    S = Dl.S_ATLAS; atlas = np.zeros((len(keys), S, S, 4), np.uint8)
    for i, (key, prem, al) in enumerate(ring):
        assert key == keys[i]
        atlas[i, ..., :3] = (np.clip(prem, 0, 1) * 255 + 0.5).astype(np.uint8); atlas[i, ..., 3] = (np.clip(al, 0, 1) * 255 + 0.5).astype(np.uint8)
    atlas.tofile(os.path.join(OUT, "cars_atlas.rgba"))
    json.dump(dict(n_yaw=Dl.N_YAW, r_bins=[float(r) for r in Dl.R_BINS], sprite_px=S, canon=[float(v) for v in Dl.CANON],
                   extent=Dl.EXTENT, eye_y=F.EYE_Y, cy=Dl.CY, half=[float(v) for v in Dl.HALF], key_index="iy * len(r_bins) + ir",
                   source="halo_phase6/dynamic_aa.atlas_job, SS=2, premultiplied"), open(os.path.join(OUT, "cars_atlas.json"), "w"), indent=1)
    report["atlas_bytes_raw"] = int(atlas.nbytes)
    report["atlas_bytes_av1"] = (encode(np.ascontiguousarray(atlas[..., :3]), "av1", os.path.join(WORK, "atlas_tmp.mp4")) +
                                 encode(np.repeat(atlas[..., 3:], 3, -1), "av1", os.path.join(WORK, "atlas_tmp.mp4")))
    ts = np.arange(3600) / 60.0
    cars = [[[tri(t, -4, 4, 3.0, 0.0), Dl.CY, 2.9] for t in ts], [[tri(t, -4, 4, 2.0, 0.5), Dl.CY, -2.3] for t in ts],
            [[tri(t, -4, 4, 1.5, 0.25), Dl.CY, 3.4] for t in ts]]
    json.dump(dict(dt=1 / 60, routes="ping-pong x in [-4,4]: z=2.9 @3.0 m/s, z=-2.3 @2.0 m/s, z=3.4 @1.5 m/s; y=0.3", cars=cars),
              open(os.path.join(OUT, "cars_timeline.json"), "w"))
    report["seconds"] = time.perf_counter() - t0
    json.dump(report, open(os.path.join(ROOT, "runs/step2c_assets.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in report.items() if k not in ("bake", "bytes")}, indent=1))
