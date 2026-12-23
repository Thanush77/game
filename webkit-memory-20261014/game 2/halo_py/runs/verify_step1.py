"""STEP 1 check: import cubenode from halo_py/framegraph and render one 160 px face set."""
import json, os, sys, time, hashlib
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "framegraph"))
import framegraph as F, cubenode as C

if __name__ == "__main__":
    F._init()
    t0 = time.perf_counter()
    faces = C.render_faces((0.0, 4.0, 160))
    dt = time.perf_counter() - t0
    out = os.path.join(ROOT, "runs", "step1_faces_x0_z4_160.npy"); np.save(out, faces)
    res = dict(shape=list(faces.shape), dtype=str(faces.dtype), render_seconds=dt, x=0.0, z=4.0, face_px=160,
               face_order=list(C.FACES), mean_rgb=[float(v) for v in faces.reshape(-1, 3).mean(0)],
               sha256=hashlib.sha256(faces.tobytes()).hexdigest(), numpy=np.__version__, python=sys.version.split()[0])
    json.dump(res, open(os.path.join(ROOT, "runs", "step1_verify.json"), "w"), indent=1); print(json.dumps(res))
