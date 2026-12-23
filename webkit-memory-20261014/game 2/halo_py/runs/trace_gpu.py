"""GPU busy % per process from an Instruments Metal System Trace (xctrace export of metal-gpu-intervals).
Busy = union of all GPU intervals of the process (any channel: vertex/fragment/compute), divided by the window.
Window = [first, last] signpost of the HaloCubeNode 'session' interval when present, else the whole trace.
Usage: trace_gpu.py <trace> <out.json> [process-substring ...]"""
import json, subprocess, sys, xml.etree.ElementTree as ET

def export(trace, schema):
    xml = subprocess.run(["xcrun", "xctrace", "export", "--input", trace, "--xpath",
                          f'/trace-toc/run[@number="1"]/data/table[@schema="{schema}"]'], capture_output=True, check=True).stdout
    root = ET.fromstring(xml); ids, rows = {}, []
    def val(el):
        if "ref" in el.attrib: return ids.get(el.attrib["ref"], (None, None))
        v = (el.text, el.attrib.get("fmt"))
        if "id" in el.attrib: ids[el.attrib["id"]] = v
        for ch in el: val(ch)          # register nested ids
        return v
    for node in root.findall("node"):  # a schema can have several tables (e.g. os-signpost per subsystem)
        if node.find("schema") is None: continue
        cols = [c.findtext("mnemonic") for c in node.find("schema").findall("col")]
        for r in node.findall("row"):
            rows.append({c: val(el) for c, el in zip(cols, list(r))})
    return rows

def union(iv):
    tot, cur_s, cur_e = 0, None, None
    for s, e in sorted(iv):
        if cur_e is None or s > cur_e:
            if cur_e is not None: tot += cur_e - cur_s
            cur_s, cur_e = s, e
        else: cur_e = max(cur_e, e)
    return tot + ((cur_e - cur_s) if cur_e is not None else 0)

def merged(iv):
    out = []
    for s0, e0 in sorted(iv):
        if out and s0 <= out[-1][1]: out[-1][1] = max(out[-1][1], e0)
        else: out.append([s0, e0])
    return out

def busy(m, w0, w1):
    return sum(max(0, min(e, w1) - max(s, w0)) for s, e in m if e > w0 and s < w1)

def merged(iv):
    out = []
    for s0, e0 in sorted(iv):
        if out and s0 <= out[-1][1]: out[-1][1] = max(out[-1][1], e0)
        else: out.append([s0, e0])
    return out

def busy(m, w0, w1):
    return sum(max(0, min(e, w1) - max(s, w0)) for s, e in m if e > w0 and s < w1)

if __name__ == "__main__":
    # The Metal System Trace template does not record the app's own signposts, so the 60 s session window is located
    # from GPU activity: the 60 s window with the most GPU busy time of the anchor process (the app for Metal renderers,
    # backboardd for the Core Animation players, whose screen shows static text before and after the session).
    trace, out, anchor = sys.argv[1], sys.argv[2], sys.argv[3]
    session_ns = int(float(sys.argv[4]) * 1e9) if len(sys.argv) > 4 else 60_000_000_000
    rows = [r for r in export(trace, "metal-gpu-intervals") if r.get("process") and r["process"][1] and r.get("start") and r.get("duration")]
    per = {}
    for r in rows:
        s0 = int(r["start"][0]); per.setdefault(r["process"][1], []).append((s0, s0 + int(r["duration"][0])))
    m = {n: merged(iv) for n, iv in per.items()}
    anchor_name = next((n for n in m if n.startswith(anchor)), None)
    t_end = max(e for iv in m.values() for _, e in iv)
    best = (0, 0)
    for w0 in range(0, max(1, t_end - session_ns), 100_000_000):          # 0.1 s steps
        b = busy(m[anchor_name], w0, w0 + session_ns) if anchor_name else 0
        if b > best[0]: best = (b, w0)
    w0 = best[1]; w1 = w0 + session_ns
    res = dict(window_ns=[w0, w1], window_s=session_ns / 1e9, window_source=f"60 s window with most {anchor} GPU busy time",
               trace_gpu_span_s=t_end / 1e9, processes={})
    for n, iv in m.items():
        res["processes"][n] = dict(gpu_busy_percent=busy(iv, w0, w1) / session_ns * 100,
                                   pre_launch_first_3s_percent=busy(iv, 0, 3_000_000_000) / 3e9 * 100, intervals=len(per[n]))
    json.dump(res, open(out, "w"), indent=1)
    for n, v in res["processes"].items():
        if v["gpu_busy_percent"] > 0.05 or n.startswith(("backboardd", "HaloCubeNode")):
            print(f"{n}: {v['gpu_busy_percent']:.2f}% GPU busy in session window (first 3 s before launch: {v['pre_launch_first_3s_percent']:.2f}%)")
