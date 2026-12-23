"""STEP 3 extra points: AV1 crf 46 and 54 (preset 6, as halo_phase6/aa_av1.py used q 30/38/46 at preset 6) for the textured
2x2-AA scene, so the 35 dB and 37 dB predictions can be bracketed by measured points. Same encoder/PSNR code as step3_sizes.py;
raw renders are the hard-linked copies of the same bakes (halo_py/work/step3_keep). Results: step3_extra.json."""
import json, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import step3_sizes as S3
KEEP = os.path.join(S3.ROOT, "work/step3_keep"); RES = os.path.join(HERE, "step3_extra.json")
EXTRA = [("av1", int(q), 6) for q in (sys.argv[1:] or ["46", "54"])]
if __name__ == "__main__":
    res = json.load(open(RES)) if os.path.exists(RES) else dict(rows=[])
    done = {(r["face_px"], r["q"], r["preset"], r["step_m"]) for r in res["rows"]}
    for px in (1024, 1977):
        d = os.path.join(KEEP, f"textured_{px}")
        for codec, q, preset in EXTRA:
            for step in (1, 5):
                if (px, q, preset, round(0.1 * step, 1)) in done: continue
                t0 = time.perf_counter(); total = 0; ps = {}
                tag = f"textured_{px}_{codec}_q{q}_p{preset}_s{step}"
                for f in S3.FACES:
                    src, idx = S3.frames(os.path.join(d, f"face_{f}.rgb"), px, step)
                    out = os.path.join(S3.STREAMS, f"{tag}_{f}.mp4"); total += S3.encode(src, px, idx, codec, q, preset, out)
                    ps[f] = float(np.mean(S3.decoded_psnr(src, px, idx, out)))
                n = len(range(0, S3.N, step))
                res["rows"].append(dict(scene="textured", face_px=px, codec=codec, q=q, preset=preset, step_m=round(0.1 * step, 1), positions=n,
                                        bytes_total=total, bytes_per_position=total / n, psnr_side_faces=float(np.mean([ps[f] for f in S3.FACES[:4]])),
                                        psnr_all_faces=float(np.mean(list(ps.values()))), psnr_per_face=ps, seconds=time.perf_counter() - t0))
                json.dump(res, open(RES, "w"), indent=1)
                S3.log(tag, f"{total / n / 1000:.1f} KB/pos", f"{res['rows'][-1]['psnr_side_faces']:.2f} dB")
    S3.log("step3 extra complete")
