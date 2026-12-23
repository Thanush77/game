#!/usr/bin/env python3
"""End-to-end measurement of the Halo streaming engine.

A real render host and a real client run as separate OS processes over connected
datagram sockets. What is measured is the engine's own contribution:

    capture -> encode -> fragment -> socket -> reassemble -> decode -> displayable

Network RTT to a remote host adds on top and is a property of host placement,
not of this code. Measure it with ping and add it to these numbers.
"""
import json, sys, time, argparse
import multiprocessing as mp
import numpy as np

sys.path.insert(0, ".")
from halo_stream.scene import DrivingScene
from halo_stream.server import StreamServer
from halo_stream.client import StreamClient
from halo_stream import transport


def server_proc(ep, q, w, h, fps, bitrate, codec, n_frames, loop):
    try:
        sv = StreamServer(ep, fps=fps, bitrate=bitrate, codec=codec)
        sc = DrivingScene(w, h, seed=1)
        frames = [sc.render(i) for i in range(loop)]  # a real GPU supplies these live
        sv.start_encoder(w, h)
    except Exception as e:                 # fail fast; never leave the parent waiting
        q.put({"error": repr(e)}); return
    q.put("ready")
    sv.run(frames, n_frames)
    q.put({"encode_ms": sv.encode_ms, "frame_bytes": sv.frame_bytes,
           "input_seen": sv.input_seen, "intra_requests": sv.intra_requests,
           "link": ep.stats})


def client_proc(ep, q, codec, timeout):
    cl = StreamClient(ep, codec=codec)
    cl.run(timeout=timeout)
    q.put({"arrival_ms": cl.arrival_ms, "e2e_ms": cl.e2e_ms, "decode_ms": cl.decode_ms,
           "frame_sizes": cl.frame_sizes, "input_rtt_ms": cl.input_rtt_ms,
           "reassembly": cl.re.stats, "decode_errors": cl.decode_errors})


def pct(a, p):
    return round(float(np.percentile(a, p)), 2) if len(a) else None


def run(w, h, fps, bitrate, codec, n_frames, loss=0.0, reorder=0.0, loop=90):
    ctx = mp.get_context("spawn" if sys.platform=="win32" else "fork")
    sep, cep = transport.local_pair(loss=loss, reorder=reorder, seed=11)
    qs, qc = ctx.Queue(), ctx.Queue()
    dec_codec = "hevc" if ("265" in codec or "hevc" in codec) else "h264"
    ps = ctx.Process(target=server_proc,
                     args=(sep, qs, w, h, fps, bitrate, codec, n_frames, loop))
    pc = ctx.Process(target=client_proc,
                     args=(cep, qc, dec_codec, n_frames / fps + 15))
    ps.start(); pc.start()
    ready = qs.get(timeout=600)
    if ready != "ready":
        pc.terminate(); ps.join(5); pc.join(5)
        raise RuntimeError(f"server failed to start: {ready}")
    cres = qc.get(timeout=600); sres = qs.get(timeout=600)
    ps.join(15); pc.join(15)

    e2e, dec, enc = cres["e2e_ms"], cres["decode_ms"], sres["encode_ms"]
    sizes = cres["frame_sizes"]
    arr = cres.get("arrival_ms") or []
    gaps = np.diff(arr) if len(arr) > 2 else np.array([])
    secs = (arr[-1] - arr[0]) / 1000 if len(arr)>1 else None
    observed_fps=(len(arr)-1)/secs if secs and secs>0 else None
    mbps = (np.sum(sizes[1:]) * 8 / 1e6) / secs if secs and secs>0 else 0
    return {
        "scope": "Same-host synthetic cached-scene codec/datagram fixture; not game, remote latency, or display throughput",
        "gameplayQualified": False,
        "distinct_source_variants": loop,
        "observed_decode_fps": round(observed_fps,3) if observed_fps is not None else None,
        "decode_window_seconds": secs,
        "config": {"resolution": f"{w}x{h}", "fps": fps, "codec": codec,
                   "bitrate_target_mbps": bitrate / 1e6,
                   "simulated_loss_pct": round(loss * 100, 2),
                   "simulated_reorder_pct": round(reorder * 100, 2),
                   "frames_sent": n_frames},
        "frames_decoded": len(e2e),
        "delivery_pct": round(100 * len(e2e) / n_frames, 2),
        "engine_latency_ms": {"p50": pct(e2e, 50), "p95": pct(e2e, 95),
                              "p99": pct(e2e, 99),
                              "max": round(float(np.max(e2e)), 2) if e2e else None},
        "encode_ms": {"p50": pct(enc, 50), "p95": pct(enc, 95)},
        "decode_ms": {"p50": pct(dec, 50), "p95": pct(dec, 95)},
        "input_rtt_ms": {"p50": pct(cres["input_rtt_ms"], 50),
                         "p95": pct(cres["input_rtt_ms"], 95),
                         "samples": len(cres["input_rtt_ms"])},
        "frame_interval_ms": {"target": round(1000.0 / fps, 2),
                              "p50": pct(gaps, 50), "p95": pct(gaps, 95),
                              "jitter_sd": round(float(np.std(gaps)), 2) if len(gaps) else None},
        "measured_bitrate_mbps": round(float(mbps), 2),
        "mean_frame_kb": round(float(np.mean(sizes)) / 1024, 1) if sizes else None,
        "reassembly": cres["reassembly"],
        "decode_errors": cres["decode_errors"],
        "intra_refresh_requests": sres["intra_requests"],
        "link": sres["link"],
    }


# VideoToolbox (h264_videotoolbox / hevc_videotoolbox) cannot open inside this
# sandbox — avcodec_open2 is refused because media services are unavailable. On a
# real Mac it opens and is several times faster than libx264; those cases are in
# the device test plan instead.
CASES = [
    dict(w=960,  h=540,  fps=60, bitrate=8_000_000,  codec="libx264"),
    dict(w=1280, h=720,  fps=60, bitrate=12_000_000, codec="libx264"),
    dict(w=1920, h=1080, fps=60, bitrate=20_000_000, codec="libx264"),
    dict(w=1280, h=720,  fps=60, bitrate=12_000_000, codec="libx264", loss=0.01),
    dict(w=1280, h=720,  fps=60, bitrate=12_000_000, codec="libx264", reorder=0.02),
    # --- 120 fps: an 8.33 ms frame budget. Software encode only keeps up at
    # reduced resolution on 2 cores; these cases prove the *pacing, transport and
    # reassembly* hold at 120 Hz, which is what the engine contributes. Hardware
    # encode (NVENC / VideoToolbox) is what extends 120 fps to 1080p and above.
    dict(w=640,  h=360,  fps=120, bitrate=8_000_000,  codec="libx264"),
    dict(w=960,  h=540,  fps=120, bitrate=12_000_000, codec="libx264"),
    dict(w=960,  h=540,  fps=120, bitrate=12_000_000, codec="libx264", loss=0.01),
]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="bench_results.json")
    ap.add_argument("--frames", type=int, default=600)
    ap.add_argument("--case", type=int, default=-1)
    a = ap.parse_args()
    cases = CASES if a.case < 0 else [CASES[a.case]]
    out = []
    for c in cases:
        print(f"-> {c['w']}x{c['h']} {c['codec']} "
              f"loss={c.get('loss',0)*100:.0f}% reorder={c.get('reorder',0)*100:.0f}%",
              flush=True)
        try:
            r = run(n_frames=a.frames, **c)
        except Exception as e:
            r = {"config": c, "error": repr(e)}
        out.append(r); print(json.dumps(r, indent=1), flush=True)
    json.dump(out, open(a.out, "w"), indent=1)
    print("WROTE", a.out)
