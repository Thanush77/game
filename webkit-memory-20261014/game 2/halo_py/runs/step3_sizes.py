"""STEP 3 (odd 1977 px faces are padded by one edge row/column for 4:2:0 encoding, cropped for PSNR): 1080p-equivalent Cube-Node sizes. Metal Halo kernel (HaloFaceBake), 2x2 supersampling, path x in [-5, 5]
at z = 4.0, 0.1 m steps (101 positions); plain and textured scenes; 1977 and 1024 px faces.
Encodes: HEVC (libx265 medium) crf 23; AV1 (libsvtav1) crf 30/38 x preset 6/4; keyint 30, scene-cut off.
Walk = all 101 positions (0.1 m); drive = every 5th position (0.5 m, 21 positions), encoded as its own stream.
PSNR = research definition (analyze_helpers.psnr8 per frame vs the uncompressed render, mean over frames, mean over
side faces px/nx/pz/nz); the all-6-face mean is reported too. Bytes = all 6 face files / positions.
Resumable: finished rows are kept in step3_sizes.json. Raw renders are deleted after each scene/size."""
import json, os, subprocess, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); GAME = os.path.dirname(ROOT)
FFMPEG = "/Users/syedkhaja/game/Reports/local/halo-tools/bin/ffmpeg"
BAKE = os.path.join(GAME, "HaloCubeNode/Bake/.build/release/HaloFaceBake")
SHADER = os.path.join(GAME, "HaloMetalBench/Sources/HaloMetalCore/Shaders.metal")
VOLUME = os.path.join(GAME, "HaloMetalBench/Sources/HaloMetalCore/Assets/volume.f16.bin")
WORK = os.path.join(ROOT, "work/step3"); STREAMS = os.path.join(ROOT, "streams/step3"); RES = os.path.join(HERE, "step3_sizes.json")
FACES = ["px", "nx", "pz", "nz", "py", "ny"]; N = 101
CONFIGS = [("hevc", 23, None), ("av1", 30, 6), ("av1", 38, 6), ("av1", 30, 4), ("av1", 38, 4)]

def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
def psnr8(a, b):
    m = np.mean((a.astype(np.float32) - b.astype(np.float32)) ** 2); return 99.0 if m == 0 else float(10 * np.log10(255 ** 2 / m))

def frames(path, px, step):
    mm = np.memmap(path, np.uint8, "r", shape=(N, px, px, 3)); return mm, list(range(0, N, step))

def encode(src, px, idx, codec, q, preset, out):
    # 4:2:0 needs even dimensions: odd faces (1977 px) get one edge-replicated row/column for encoding only;
    # decoded frames are cropped back to px x px before PSNR.
    ep = px + (px % 2)
    if codec == "hevc":
        v = ["-c:v", "libx265", "-preset", "medium", "-crf", str(q), "-tag:v", "hvc1",
             "-x265-params", "log-level=error:keyint=30:min-keyint=30:scenecut=0"]
    else:
        v = ["-c:v", "libsvtav1", "-preset", str(preset), "-crf", str(q), "-g", "30", "-svtav1-params", "scd=0"]
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ep}x{ep}", "-r", "30", "-i", "-", *v,
           "-pix_fmt", "yuv420p", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in idx:
        fr = np.asarray(src[i]) if ep == px else np.pad(np.asarray(src[i]), ((0, 1), (0, 1), (0, 0)), mode="edge")
        p.stdin.write(np.ascontiguousarray(fr).tobytes())
    p.stdin.close(); assert p.wait() == 0, cmd
    return os.path.getsize(out)

def decoded_psnr(src, px, idx, path, scale_to=None, ref=None):
    vf = ["-vf", f"scale={scale_to}:{scale_to}:flags=bilinear"] if scale_to else []
    p = subprocess.Popen([FFMPEG, "-loglevel", "error", "-i", path, *vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    size = scale_to or (px + px % 2); n = size * size * 3; out = []
    for i in idx:
        buf = p.stdout.read(n); assert len(buf) == n, path
        img = np.frombuffer(buf, np.uint8).reshape(size, size, 3)
        if not scale_to: img = img[:px, :px]
        out.append(psnr8(img, (ref if ref is not None else src)[i]))
    p.stdout.close(); p.wait(); return out

def bake(scene, px):
    d = os.path.join(WORK, f"{scene}_{px}")
    if os.path.exists(os.path.join(d, "bake.json")): return d
    log("bake", scene, px)
    subprocess.run([BAKE, "--face-px", str(px), "--ss", "2", "--scene", scene, "--x0", "-5", "--x1", "5", "--step", "0.1", "--z", "4.0",
                    "--out", d, "--phase2-shader", SHADER, "--volume", VOLUME], check=True, stdout=subprocess.DEVNULL)
    return d

if __name__ == "__main__":
    os.makedirs(WORK, exist_ok=True); os.makedirs(STREAMS, exist_ok=True)
    res = json.load(open(RES)) if os.path.exists(RES) else dict(rows=[], bakes={}, upscale=[])
    done = {(r["scene"], r["face_px"], r["codec"], r["q"], r["preset"], r["step_m"]) for r in res["rows"]}
    def save(): json.dump(res, open(RES, "w"), indent=1)
    for scene in sys.argv[1:] or ["plain", "textured"]:
        for px in (1024, 1977):
            todo = [(c, q, pr, st) for c, q, pr in CONFIGS for st in (1, 5) if (scene, px, c, q, pr, round(0.1 * st, 1)) not in done]
            if not todo: continue
            d = bake(scene, px); res["bakes"][f"{scene}_{px}"] = json.load(open(os.path.join(d, "bake.json"))); save()
            for codec, q, preset, step in todo:
                t0 = time.perf_counter(); total = 0; ps = {}
                tag = f"{scene}_{px}_{codec}_q{q}" + (f"_p{preset}" if preset else "") + f"_s{step}"
                for f in FACES:
                    src, idx = frames(os.path.join(d, f"face_{f}.rgb"), px, step)
                    out = os.path.join(STREAMS, f"{tag}_{f}.mp4"); total += encode(src, px, idx, codec, q, preset, out)
                    ps[f] = float(np.mean(decoded_psnr(src, px, idx, out)))
                n = len(range(0, N, step))
                row = dict(scene=scene, face_px=px, codec=codec, q=q, preset=preset, step_m=round(0.1 * step, 1), positions=n,
                           bytes_total=total, bytes_per_position=total / n, psnr_side_faces=float(np.mean([ps[f] for f in FACES[:4]])),
                           psnr_all_faces=float(np.mean(list(ps.values()))), psnr_per_face=ps, seconds=time.perf_counter() - t0)
                res["rows"].append(row); save()
                log(tag, f"{row['bytes_per_position'] / 1000:.1f} KB/pos", f"{row['psnr_side_faces']:.2f} dB", f"{row['seconds']:.0f} s")
            if px == 1977:   # 1024 px faces upscaled by the compositor (bilinear) vs the 1977 px render, side faces, every 10th position
                d1 = os.path.join(WORK, f"{scene}_1024")
                if os.path.exists(os.path.join(d1, "bake.json")):
                    for codec, q, preset in CONFIGS:
                        tag = f"{scene}_1024_{codec}_q{q}" + (f"_p{preset}" if preset else "") + "_s1"
                        if any(u["tag"] == tag for u in res["upscale"]): continue
                        vals = []
                        for f in FACES[:4]:
                            ref, _ = frames(os.path.join(d, f"face_{f}.rgb"), 1977, 1)
                            allp = decoded_psnr(None, 1024, list(range(N)), os.path.join(STREAMS, f"{tag}_{f}.mp4"), scale_to=1977, ref=ref)
                            vals.append(float(np.mean(allp[::10])))
                        res["upscale"].append(dict(tag=tag, scene=scene, codec=codec, q=q, preset=preset,
                                                   psnr_1024_upscaled_vs_1977_render_side_faces=float(np.mean(vals)))); save()
                        log("upscale", tag, f"{np.mean(vals):.2f} dB")
                    subprocess.run(["rm", "-rf", d1])
                subprocess.run(["rm", "-rf", d])   # raw 1977 px renders are ~7 GB per scene
    log("step3 complete")
