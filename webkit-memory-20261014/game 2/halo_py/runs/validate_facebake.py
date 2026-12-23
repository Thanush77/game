"""Metal face bake (HaloFaceBake) vs the NumPy research renderer, 160 px faces at x = -4, 0, 4 (z = 4)."""
import json, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); GAME = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "framegraph"))
BAKE = os.path.join(GAME, "HaloCubeNode/Bake/.build/release/HaloFaceBake")
FACES = ["px", "nx", "pz", "nz", "py", "ny"]
def metal(scene, ss, px, out):
    subprocess.run([BAKE, "--face-px", str(px), "--ss", str(ss), "--scene", scene, "--x0", "-4", "--x1", "4", "--step", "4", "--z", "4.0", "--out", out,
                    "--phase2-shader", os.path.join(GAME, "HaloMetalBench/Sources/HaloMetalCore/Shaders.metal"),
                    "--volume", os.path.join(GAME, "HaloMetalBench/Sources/HaloMetalCore/Assets/volume.f16.bin")], check=True, stdout=subprocess.DEVNULL)
    return np.stack([np.fromfile(os.path.join(out, f"face_{f}.rgb"), np.uint8).reshape(3, px, px, 3) for f in FACES], 1)
def job(a):
    import scaling as S; return S.job(a)
if __name__ == "__main__":
    from multiprocessing import Pool
    import framegraph as F, analyze_helpers as A
    xs = [-4.0, 0.0, 4.0]; work = os.path.join(ROOT, "work/validate"); res = {}
    with Pool(2, initializer=F._init) as pool:
        ref = {d: np.stack(pool.map(job, [(x, 4.0, 160, d) for x in xs])) for d in ("plain", "textured")}
        hi = np.stack(pool.map(job, [(x, 4.0, 320, "plain") for x in xs]))
    ref["plain_aa"] = (hi.reshape(3, 6, 160, 2, 160, 2, 3).astype(np.float32).mean((3, 5)) + 0.5).astype(np.uint8)
    for name, scene, ss in (("plain", "plain", 1), ("textured", "textured", 1), ("plain_aa", "plain", 2)):
        m = metal(scene, ss, 160, os.path.join(work, name)); r = ref[name]; d = np.abs(m.astype(int) - r.astype(int))
        res[name] = dict(psnr_per_position=[float(A.psnr8(m[i], r[i])) for i in range(3)], max_abs_diff=int(d.max()),
                         fraction_pixels_differing=float((d.max(-1) > 0).mean()), fraction_pixels_diff_gt2=float((d.max(-1) > 2).mean()))
        print(name, json.dumps(res[name]), flush=True)
    json.dump(res, open(os.path.join(HERE, "validate_facebake.json"), "w"), indent=1)
