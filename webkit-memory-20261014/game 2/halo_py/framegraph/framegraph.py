"""
Project Halo - Experiment 2: FRAME GRAPH (zero phone CPU/GPU rendering).

Idea: render every view the player can reach OFFLINE (dev hardware), encode as video,
store in Telegram. At play time the phone only (1) picks which stored frame matches the
player's quantized pose (an index lookup) and (2) decodes video on its fixed-function media
engine. No game rendering on the phone's CPU or GPU.

Measured here: storage per node, image error from pose quantization (spacing, headings),
codec error, and bandwidth needed vs. measured Telegram throughput.
"""
import sys, os, time, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bake"))
import halo_offload as H

W, Hh = 160, 90
XS = np.linspace(-5, 5, 21); ZS = np.linspace(-5, 5, 21)   # 0.5 m spacing
NH = 32                                                    # 11.25 deg headings
EYE_Y, PITCH = 1.2, -0.18
VOL = None
HERE = os.path.dirname(os.path.abspath(__file__))

def look_of(eye, h): return eye + np.array([np.cos(h), PITCH, np.sin(h)])

def _init():
    global VOL
    VOL = np.load(os.path.join(HERE, "..", "bake", "vol.npy"))

def render_pose(args):
    x, z, h = args
    eye = np.array([x, EYE_Y, z])
    img = H.render_halo(eye, look_of(eye, h), W, Hh, VOL)
    return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)

def render_node(ij):
    i, j = ij
    eye = np.array([XS[i], EYE_Y, ZS[j]])
    if H.sdf(eye[None])[0] < 0.35: return ij, None           # inside/too close to geometry
    return ij, np.stack([render_pose((XS[i], ZS[j], 2 * np.pi * k / NH)) for k in range(NH)])

if __name__ == "__main__":
    from multiprocessing import Pool
    frames = np.lib.format.open_memmap(f"{HERE}/frames.npy", "w+", np.uint8, (21, 21, NH, Hh, W, 3))
    valid = np.zeros((21, 21), bool); t0 = time.perf_counter()
    with Pool(4, initializer=_init) as pool:
        for n, (ij, f) in enumerate(pool.imap_unordered(render_node, [(i, j) for i in range(21) for j in range(21)])):
            if f is not None: frames[ij] = f; valid[ij] = True
            if n % 50 == 0: print(n, round(time.perf_counter() - t0), flush=True)
        frames.flush(); np.save(f"{HERE}/valid.npy", valid)
        rng = np.random.default_rng(11); poses = []
        while len(poses) < 160:
            x, z, h = rng.uniform(-5, 5), rng.uniform(-5, 5), rng.uniform(0, 2 * np.pi)
            if H.sdf(np.array([[x, EYE_Y, z]]))[0] >= 0.35: poses.append((x, z, h))
        truth = np.stack(pool.map(render_pose, poses))
    np.save(f"{HERE}/truth.npy", truth); np.save(f"{HERE}/truth_poses.npy", np.array(poses))
    json.dump(dict(render_seconds=time.perf_counter() - t0, valid_nodes=int(valid.sum()),
                   frames=int(valid.sum()) * NH, W=W, H=Hh), open(f"{HERE}/render_meta.json", "w"))
    print("done", int(valid.sum()), "nodes", round(time.perf_counter() - t0), "s")
