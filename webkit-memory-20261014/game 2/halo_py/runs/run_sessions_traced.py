"""STEP 2b/2c sessions with an Instruments Metal System Trace (all processes) around each 60 s session.
Usage: run_sessions_traced.py <run-name> [renderer ...]. Pauses the STEP 3 job (process group) while it runs."""
import json, os, signal, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; S = Path("/private/tmp/claude-501/-Users-syedkhaja-game-Reports-local-webkit-memory-20261014-game-2/8905bd11-ebfb-46b2-b73d-84ec161fc413/scratchpad")
UDID = (S / "udid.txt").read_text().strip(); BID = "local.HaloCubeNode"
def dc(*a, check=True): return subprocess.run(["xcrun", "devicectl", "device", *a], capture_output=True, text=True, check=check)
def step3(sig):
    try:
        pid = int((S / "step3.pid").read_text()); os.killpg(os.getpgid(pid), sig)
    except (ProcessLookupError, ValueError, FileNotFoundError): pass
if __name__ == "__main__":
    run = sys.argv[1]; renderers = sys.argv[2:] or ["cube-hevc", "cube-av1", "metal-halo", "metal-reference"]
    out = HERE / "device" / run; traces = HERE / "traces"; out.mkdir(parents=True, exist_ok=True); traces.mkdir(exist_ok=True)
    log = []; step3(signal.SIGSTOP)
    try:
        def trace_seconds(t):
            toc = subprocess.run(["xcrun", "xctrace", "export", "--input", str(t), "--toc"], capture_output=True, text=True).stdout
            import re; m = re.search(r"<duration>([\d.]+)</duration>", toc); return float(m[1]) if m else 0.0
        queue = list(renderers); tries = {}
        while queue:
            r = queue.pop(0); tries[r] = tries.get(r, 0) + 1
            if log: time.sleep(30)
            trace = traces / f"{run}_{r}.trace"
            for attempt in range(3):     # a trace that stops right away ("Device disconnected") is restarted before launching
                subprocess.run(["rm", "-rf", str(trace)])
                rec = subprocess.Popen(["xcrun", "xctrace", "record", "--template", "Metal System Trace", "--device", UDID, "--all-processes",
                                        "--time-limit", "85s", "--output", str(trace)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                lines = []
                for line in rec.stdout:
                    lines.append(line.strip())
                    if "Starting recording" in line: break
                time.sleep(3)
                if rec.poll() is None: break
                lines += [l.strip() for l in rec.stdout]; rec.wait(); time.sleep(10)
            t_launch = time.time()
            dc("process", "launch", "--device", UDID, "--terminate-existing", BID, "--mode", "session", "--renderer", r, "--run", run,
               "--idle", "5", "--rest", "0", "--seconds", "60")
            deadline = time.time() + 150      # the session (5 s idle + 60 s) decides when to export, not xctrace
            while time.time() < deadline:
                files = dc("info", "files", "--device", UDID, "--domain-type", "appDataContainer", "--domain-identifier", BID,
                           "--json-output", str(S / "files.json"), check=False)
                names = [f["name"] for f in json.loads((S / "files.json").read_text())["result"]["files"]] if files.returncode == 0 else []
                if f"Documents/HaloCubeNode/{run}/{r}.json" in names: break
                time.sleep(5)
            lines += [l.strip() for l in rec.stdout]; rec.wait()
            got = []
            for name in (f"{r}.json", f"{r}_input_script.json", f"{r}_idle.json", "probe.json"):
                res = dc("copy", "from", "--device", UDID, "--domain-type", "appDataContainer", "--domain-identifier", BID,
                         "--source", f"Documents/HaloCubeNode/{run}/{name}", "--destination", str(out / name), check=False)
                got.append((name, res.returncode == 0))
            log.append(dict(renderer=r, trace=str(trace.relative_to(HERE)), xctrace_exit=rec.returncode, trace_attempts=attempt + 1,
                            xctrace_issues=[l for l in lines if "Warning" in l or "Error" in l], exported=got, launch_epoch=t_launch,
                            connection="USB (wired, charging)"))
            log[-1]["trace_seconds"] = trace_seconds(trace)
            print(json.dumps(log[-1]), flush=True)
            if log[-1]["trace_seconds"] < 60 and tries[r] < 3: queue.insert(0, r)   # redo the whole session with a full trace
    finally:
        step3(signal.SIGCONT)
        (out / "run_log.json").write_text(json.dumps(log, indent=1))
