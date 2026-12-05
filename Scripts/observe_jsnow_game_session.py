#!/usr/bin/env python3
"""Read one already-launched HALLOW session; never install, relaunch or debug."""
import argparse
import json
from pathlib import Path
import subprocess
import time

DEVICE = "BAF81B3E-0311-477E-A0E2-057C31D013BA"
BUNDLE = "local.PCGameRuntime"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-directory", type=Path, required=True)
    p.add_argument("--seconds", type=int, default=210)
    p.add_argument("--previous-session-id", help="Ignore this report when replaying the same installed build")
    a = p.parse_args()
    if not 10 <= a.seconds <= 1200:
        raise ValueError("Bounded observation required")
    out = a.run_directory.resolve()
    expected = str(json.loads((out / "candidate.json").read_text())["buildID"])
    snapshots = out / "snapshots"
    snapshots.mkdir(exist_ok=False)
    commands = []

    def pull(name, destination, optional=False):
        command = ["xcrun", "devicectl", "--timeout", "12", "device", "copy", "from", "--device", DEVICE,
                   "--domain-type", "appDataContainer", "--domain-identifier", BUNDLE,
                   "--source", "Documents/" + name, "--destination", str(destination)]
        commands.append(command)
        try:
            r = subprocess.run(command, capture_output=True, text=True, timeout=18)
            (out / ("pull-" + name.replace("/", "-") + ".log")).write_text(r.stdout + r.stderr)
            if r.returncode:
                if optional:
                    return False
                r.check_returncode()
            return True
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
            if optional:
                return False
            raise

    began = time.monotonic()
    last = None
    rows = []
    attempts = 0
    stale_reports = 0
    try:
        while time.monotonic() - began < a.seconds:
            # Short sleeps inside the background observer; no blocked model
            # wait or repeated launch. Retain only a few observation snapshots.
            time.sleep(20)
            path = snapshots / f"launch-{attempts:02d}.json"
            attempts += 1
            if not pull("hallow-native-launch.json", path, optional=True):
                print(json.dumps({"observation": "report unavailable"}), flush=True)
                continue
            data = json.loads(path.read_text())
            if str(data.get("build")) != expected:
                if last is not None:
                    raise ValueError("Build changed after matching session began; no runs mixed")
                # Preparation can outlast the first observation interval. An
                # installed update preserves the previous report until its
                # engine actually starts: wait without adopting those frames.
                stale_reports += 1
                print(json.dumps({"observation": "awaiting current build's engine report",
                    "expectedBuild": expected, "staleBuild": data.get("build")}), flush=True)
                continue
            session = data.get("sessionID")
            if not session or session == a.previous_session_id:
                if last is not None:
                    raise ValueError("Session report became stale after observation began")
                stale_reports += 1
                print(json.dumps({"observation": "awaiting fresh session report",
                    "ignoredSessionID": session}), flush=True)
                continue
            if last is not None and data.get("sessionID") != last.get("sessionID"):
                raise ValueError("Session changed while observing; no runs will be mixed")
            last = data
            (out / "hallow-native-launch.json").write_bytes(path.read_bytes())
            row = {key: data.get(key) for key in ("stage", "secondsAfterPlay", "presentedFrameCount", "thermalState", "applicationState")}
            rows.append(row)
            print(json.dumps(row), flush=True)
            if len(rows) == 1:
                # Read the bounded first-failure records while the same session
                # continues. No relaunch or guest interaction is required.
                pull("hallow-native-game-runtime.json.nttrace", out / "early-runtime.nttrace", optional=True)
            if data.get("stage") == "ended":
                break
        if last is None:
            raise ValueError("No matching session report received")
        pull("hallow-native-game-runtime.json", out / "hallow-native-game-runtime.json")
        pull("hallow-native-game-runtime.json.nttrace", out / "runtime.nttrace", optional=True)
        for number in (1, 10, 30, 1800):
            if last.get("presentedFrameCount", 0) >= number:
                pull(f"gta-frame-{number:04d}.txt", out / f"gta-frame-{number:04d}.txt", optional=True)
        pull("touch-controls.json", out / "touch-controls.json", optional=True)
    finally:
        (out / "observation.json").write_text(json.dumps({"buildID": expected, "snapshots": rows,
            "sessionID": last.get("sessionID") if last else None,
            "excludedPreviousSessionID": a.previous_session_id,
            "staleReportsIgnored": stale_reports,
            "elapsedSeconds": time.monotonic()-began, "commands": commands,
            "installed": False, "relaunched": False, "debuggerAttachedByObserver": False}, indent=2) + "\n")


if __name__ == "__main__":
    main()
