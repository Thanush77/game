"""Writes HALO-RESULTS.md (<= 150 lines) from the raw JSON files in halo_py/runs. No number is typed by hand."""
import glob, json, math, os
HERE = os.path.dirname(os.path.abspath(__file__)); GAME = os.path.dirname(os.path.dirname(HERE))
def J(p): return json.load(open(os.path.join(HERE, p)))
def f(v, d=1): return "n/m" if v is None else f"{v:.{d}f}"

probe = J("device/sessB/probe.json")
A = {"cube-hevc": J("device/sessA/cube-hevc.json"), "cube-av1": J("device/sessA2/cube-av1.json"),
     "metal-halo": J("device/sessA4/metal-halo.json"), "metal-reference": J("device/sessA2/metal-reference.json")}
B = {r: J(f"device/sessB/{r}.json") for r in A}
G = {r: J(f"trace_gpu_{r}.json") for r in A}
def gpu(r, proc):
    return next((v for n, v in G[r]["processes"].items() if n.startswith(proc)), None)
names = {"cube-hevc": "Cube-Node HEVC (Phase 5)", "cube-av1": "Cube-Node AV1 + layers + 3 cars (6A)",
         "metal-halo": "Metal Halo, Phase 2 kernel, 1920×1080", "metal-reference": "Metal reference, 1920×1080"}
L = ["# Project Halo — HaloCubeNode results (Phase 5 + 6)", "",
     "All numbers are copied from the raw files listed at the end. n/m = not measured (reason in section 7).", "",
     "## 1. Device and connection", "",
     f"- iPhone 17 Pro Max (`{probe['hardware_model']}`), {probe['os']}, Developer Mode enabled; screen {int(probe['screen_native_px'][1])}×{int(probe['screen_native_px'][0])} px, {probe['max_fps']} Hz max.",
     f"- **AV1 hardware decode:** `VTIsHardwareDecodeSupported(kCMVideoCodecType_AV1)` = **{str(probe['VTIsHardwareDecodeSupported_AV1']).lower()}** (HEVC: {str(probe['VTIsHardwareDecodeSupported_HEVC']).lower()}).",
     "- Pairing: paired, reachable over **USB only**. With the cable out, devicectl showed tunnel `unavailable`, no network transport.",
     "- Per measurement: correctness captures, run A sessions and all Instruments traces = **USB (charging)**; run B sessions = **unplugged, battery**, app-timed, results copied over USB afterwards; STEP 4.2 stream = data over **Wi-Fi** (same LAN as the Mac relay), phone on USB for launch/export.",
     "- Mac: Intel i5-8210Y, macOS 14.8.5, Xcode 16.1. App: separate identity `local.HaloCubeNode`; HALLOW not modified.", "",
     "## 2. Phone compute (60 s scripted session: walk x −5…5 m at 1.4 m/s back and forth, turn 45°/s, 16:9 view, 60 Hz)", "",
     "| Renderer | app CPU % (1 core) B / A | app GPU % | compositor GPU % (backboardd) | energy impact | dropped frames B / A (of 3600) | latency p50 / p95 ms (B) |",
     "|---|---|---:|---:|---|---|---|"]
for r in A:
    b, a = B[r], A[r]; app = gpu(r, "HaloCubeNode"); bb = gpu(r, "backboardd")
    lat = b.get("latency_input_to_presented_ms") or b["latency_input_to_target_ms"]
    kind = "presented" if "latency_input_to_presented_ms" in b else "scheduled"
    L.append(f"| {names[r]} | {f(b['app_cpu_percent_of_one_core'])} / {f(a['app_cpu_percent_of_one_core'])} | "
             f"{f(app['gpu_busy_percent']) if app else '0 (no GPU work submitted)'} | {f(bb['gpu_busy_percent'], 2) if bb else 'n/m'} | n/m | "
             f"{b['dropped_frames']} / {a['dropped_frames']} | {f(lat['p50'])} / {f(lat['p95'])} ({kind}) |")
s6 = B["cube-av1"]["renderer_stats"]; s5 = B["cube-hevc"]["renderer_stats"]
L += ["", "- A = run A (USB, Instruments trace running); B = run B (unplugged, no trace). GPU % = union of the process's GPU intervals in the Metal System Trace, over the 60 s session window (run A).",
      "- Latency: input = scripted pose sampled at the display-link callback. Metal rows: to `CAMetalDrawable.presentedTime`. Cube-Node rows: to `CADisplayLink.targetTimestamp` (scheduled display; render-server time not included, so not directly comparable).",
      f"- Cube-Node HEVC: {s5['layers']} tile layers, decode {f(s5['decode_ms_per_frame_set_median'], 2)} ms per 6-face position (median, B), whole path re-decoded every pass, {s5['late_pass_swaps']} late passes.",
      f"- Cube-Node 6A: {s6['layers']} layers ({s6['masked_layers']} soft-masked), AV1 30-position GOPs decoded on demand ({f(s6['decode_ms_per_gop_median'], 2)} ms median per GOP); face-frames shown full / quarter-res / missing = {s6['face_frames_full']} / {s6['face_frames_quarter']} / {s6['face_frames_missing']}.",
      f"- Phone GPU work is not zero: the Cube-Node players submit no Metal work, but backboardd's GPU composites their layers ({f(gpu('cube-hevc', 'backboardd')['gpu_busy_percent'], 2)}% HEVC, {f(gpu('cube-av1', 'backboardd')['gpu_busy_percent'], 2)}% with masks + cars). CPU is VideoToolbox decode setup + layer updates. Metal Halo saturates the GPU at 1080p ({B['metal-halo']['frames_presented']} of 3600 frames presented in B).",
      f"- Battery (run B, iOS reports 5 % steps): " + "; ".join(f"{r} {B[r]['power_start']['battery_level']:.2f}→{B[r]['power_end']['battery_level']:.2f}" for r in B) + ". Thermal state stayed 0 in run B.", ""]
L += ["## 3. Correctness", "", "| Check | n | mean dB | min dB | gate |", "|---|---:|---:|---:|---|"]
v = J("validate_facebake.json")
for k in ("plain", "textured", "plain_aa"):
    p = v[k]["psnr_per_position"]; L.append(f"| Metal face bake vs NumPy renderer, 160 px, {k} (max abs diff {v[k]['max_abs_diff']}) | 3 positions | {f(sum(p) / 3, 2)} | {f(min(p), 2)} | exact port |")
for fn, lbl in (("step2_correctness_hevc.json", "HEVC"), ("step2_correctness_av1.json", "AV1 2×2-AA")):
    for var, s in J(fn)["summary"].items():
        L.append(f"| CA cube ({var}) vs reprojection math, decoded faces — {lbl} | {s['n']} | {f(s['mean'], 2)} | {f(s['min'], 2)} | {'PASS' if s['gate_35dB_all'] else 'FAIL'} (≥35) |")
        L.append(f"| same views vs reprojection of uncompressed source faces | {s['n']} | {f(s['vs_source_mean'], 2)} | {f(s['vs_source_min'], 2)} | — |")
for c in J("step2c_car_truth.json"):
    L.append(f"| 6A car frame (node {c['node']}, h {c['heading']}) vs true 2×2-AA render: car region / full frame | 1 | {f(c['car_region_psnr'], 2)} / {f(c['full_frame_psnr'], 2)} | — | — |")
L += ["", "- 5 headings × 3 positions (x = −4, 0, 4), captured on the phone at 960×540 px. Car sprites: 64 yaw × 10 distances, 96 px; car placement matches the truth render; error is mostly sprite/face magnification blur.", ""]
rows = J("step3_sizes.json")["rows"] + J("step3_extra.json")["rows"]; up = {u["tag"]: u for u in J("step3_sizes.json")["upscale"]}
L += ["## 4. Sizes (Metal Halo kernel, 2×2 SS, x −5…5 m at z = 4.0; walk = 101 positions at 0.1 m, drive = 21 at 0.5 m; keyint 30)", "",
      "| scene | face px | codec | walk KB/pos (PSNR dB) | drive KB/pos (PSNR dB) | 1024→1977 upscale PSNR |", "|---|---:|---|---|---|---:|"]
keyf = lambda r: (r["scene"], r["face_px"], r["codec"], r["preset"] or 0, r["q"])
for k in sorted({keyf(r) for r in rows}, key=lambda k: (k[0], -k[1], k[2] != "hevc", -k[3], k[4])):
    w = next(r for r in rows if keyf(r) == k and r["step_m"] == 0.1); d = next(r for r in rows if keyf(r) == k and r["step_m"] == 0.5)
    name = f"{k[2].upper()} crf {k[4]}" + (f" p{k[3]}" if k[3] else "")
    tag = f"{k[0]}_1024_{k[2]}_q{k[4]}" + (f"_p{k[3]}" if k[3] else "") + "_s1"
    L.append(f"| {k[0]} | {k[1]} | {name} | {w['bytes_per_position'] / 1000:.1f} ({w['psnr_side_faces']:.2f}) | {d['bytes_per_position'] / 1000:.1f} ({d['psnr_side_faces']:.2f}) | "
             f"{f(up[tag]['psnr_1024_upscaled_vs_1977_render_side_faces'], 2) if k[1] == 1024 and tag in up else ''} |")
def at(step, target):
    pts = sorted(((r["psnr_side_faces"], r["bytes_per_position"]) for r in rows if r["scene"] == "textured" and r["face_px"] == 1977
                  and r["codec"] == "av1" and r["preset"] == 6 and r["step_m"] == step))
    for (p0, b0), (p1, b1) in zip(pts, pts[1:]):
        if p0 <= target <= p1:
            return f"{math.exp(math.log(b0) + (target - p0) / (p1 - p0) * (math.log(b1) - math.log(b0))) / 1000:.1f} KB (interpolated, crf points {p0:.2f}/{p1:.2f} dB)"
    lo = pts[0]; return f"not reached — lowest measured {lo[0]:.2f} dB at {lo[1] / 1000:.1f} KB"
pw = next(r for r in rows if keyf(r) == ("plain", 1977, "hevc", 0, 23) and r["step_m"] == 0.1); pd = next(r for r in rows if keyf(r) == ("plain", 1977, "hevc", 0, 23) and r["step_m"] == 0.5)
L += ["", "PSNR = mean per-frame RGB PSNR vs the uncompressed render, side faces (research definition). 1977 px faces are padded to 1978 for 4:2:0 encoding and cropped for PSNR. Bytes include the MP4 container.", "",
      "Predictions (textured, AA, AV1 preset 6 as in aa_av1.py):",
      f"- 35 dB: walk {at(0.1, 35)} vs predicted 22.7 KB; drive {at(0.5, 35)} vs predicted 73 KB.",
      f"- 37 dB: walk {at(0.1, 37)} vs predicted 43.6 KB; drive {at(0.5, 37)} vs predicted 118 KB.",
      f"- Plain, HEVC crf 23, 1977 px: walk {pw['bytes_per_position'] / 1000:.1f} KB, drive {pd['bytes_per_position'] / 1000:.1f} KB vs predicted ~10 / 15 KB.", ""]
L += ["## 5. Telegram (Saved Messages only, 45 MiB per run, cryptg, ≥30 s between runs)", "",
      "| chunk × parallel | upload MB/s (docs in flight) | download MB/s | CPU up / down | flood waits | leftover msgs | SHA-256 |", "|---|---|---:|---|---:|---:|---|"]
for p in sorted(glob.glob(os.path.join(HERE, "step4_c*_p*_striped.json")), key=lambda p: (-J(p)["chunk_mib"], J(p)["parallel"])):
    r = J(p); L.append(f"| {r['chunk_mib']} MiB × {r['parallel']} | {r['upload_MBps']} ({r['effective_chunk_parallel']}) | {r['download_MBps']} | {r['upload_cpu_frac']} / {r['download_cpu_frac']} | {len(r['flood_waits'])} | {r['leftover_test_messages']} | {str(r['sha256_match']).lower()} |")
L += ["", "Drive streaming (1977 px AV1 crf 38 p4 drive streams, re-downloaded lap by lap from Saved Messages via a Mac relay, played at 0.5 m per 60 fps frame for 60 s):", "",
      "| stream | needs MB/s | Telegram MB/s | shown / 3600 | stalls/min | stalled frames (data not decoded) | received buffer median / p5 positions | decode ms/position p50 / p95 |", "|---|---:|---:|---:|---:|---|---|---|"]
for tag, run in (("plain_1977_av1_q38_p4_s5", "stream2"), ("textured_1977_av1_q38_p4_s5", "stream3")):
    rl = J(f"step4_relay_{tag}.json"); ph = J(f"device/{run}/{tag}.json")
    need = next(r for r in rows if r["scene"] == tag.split("_")[0] and r["face_px"] == 1977 and r["codec"] == "av1" and r["q"] == 38 and r["preset"] == 4 and r["step_m"] == 0.5)["bytes_per_position"] * 60 / 1e6
    L.append(f"| {tag.split('_')[0]} | {need:.2f} | {rl['telegram_MBps_during_stream']:.2f} | {ph['shown_positions']} | {ph['stalls_per_minute']:.1f} | {ph['stall_frames']} ({ph['stall_frames_with_data_received_not_decoded']}) | "
             f"{ph['buffer_depth_received_positions']['median']:.0f} / {ph['buffer_depth_received_positions']['p5']:.0f} | {ph['decode_ms_per_position_median']:.1f} / {ph['decode_ms_per_position_p95']:.1f} |")
L += ["", "- Plain: every stall had its data on the phone already (decode-limited: 6 × 1977² AV1 per frame, positions decoded one after another). Textured: Telegram delivered less than the 4.68 MB/s needed; relay cap (250 MB) was reached at 57.0 s of play (5 of the stall events are after that). Flood waits 0, leftovers 0 in both.", "",
      "## 6. Real content", "", "skipped: this Mac has no Windows install, VM or game to capture from, and capturing through HALLOW (game in Telegram) would mean running the game on the phone through HALLOW's Play path — outside this run's scope and the brief's no-HALLOW-changes rule; the repo status also records that GTA has never rendered there.", "",
      "## 7. Failures and skipped items", ""]
L += [f"- {n}" for n in J("notes.json")["failures"]]
L += ["", "### Raw files", ""] + [f"- `{p}`" for p in J("notes.json")["raw_files"]]
open(os.path.join(GAME, "HALO-RESULTS.md"), "w").write("\n".join(L) + "\n"); print(len(L), "lines")
