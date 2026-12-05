#!/usr/bin/env python3
"""Install/launch a sealed native HALLOW candidate under the owned iPhone lane.

Preserves the existing account/game container. Normal developer signing only;
no debugger attach, JIT preparation or helper app. Installation is not gameplay,
FPS or disconnected-launch qualification. Use a fresh output directory.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DEVICE = "BAF81B3E-0311-477E-A0E2-057C31D013BA"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--configuration", required=True, type=Path)
    p.add_argument("--app", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--observation-seconds", type=int, help="Optional bounded diagnostic run; normal app launches have no short observation deadline")
    a = p.parse_args()
    if a.observation_seconds is not None and not 1 <= a.observation_seconds <= 86400:
        raise ValueError("Observation window must be between1 and86400 seconds")
    app, out = a.app.resolve(), a.output.resolve()
    config = json.loads(a.configuration.read_text())
    info = plistlib.loads((app / "Info.plist").read_bytes())
    if (info["CFBundleIdentifier"] != "local.PCGameRuntime"
            or str(info["CFBundleVersion"]) != config["buildID"]):
        raise ValueError("Matching HALLOW build required")
    group = info.get("TelegramDatabaseAccessGroup")
    if not group or group == "*" or "$(" in group:
        raise ValueError("HALLOW package has an unresolved Telegram Keychain group; refuse installation")
    if config.get("telegramDatabaseAccessGroup") and group != config["telegramDatabaseAccessGroup"]:
        raise ValueError("HALLOW account group changed since candidate preparation")
    if sha(ROOT / "PCGameRuntime.xcodeproj/project.pbxproj") != config["originalProjectSHA256"]:
        raise ValueError("Original project changed")
    if sha(ROOT / "PCGameRuntime-jsnow.xcodeproj/project.pbxproj") != config["generatedProjectSHA256"]:
        raise ValueError("Native candidate configuration changed")
    runtime = app / "gta-startup-root"
    manifest = json.loads((runtime / "startup-inputs.json").read_text())
    if (runtime / "game").exists():
        raise ValueError("Runtime directory must not bundle a game installation")
    for name, digest in manifest["inputSHA256"].items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or sha(runtime / path) != digest:
            raise ValueError("Changed runtime resource: " + name)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True, capture_output=True)
    entitlements = plistlib.loads(subprocess.check_output(
        ["codesign", "-d", "--entitlements", ":-", str(app)], stderr=subprocess.DEVNULL, timeout=30))
    if group not in entitlements.get("keychain-access-groups", []):
        raise ValueError("Signed HALLOW cannot access its preserved Telegram account group")
    if out.exists():
        raise ValueError("Fresh output required")
    out.mkdir(parents=True)
    sources = ["PCGameRuntime/App/HallowNativeGameSession.swift", "PCGameRuntime/App/AppModel.swift",
        "PCGameRuntime/App/PCGameRuntimeApp.swift", "Tests/JitFreeGtaStartupProbe.c",
        "Tests/BlinkUnicornAdapter.c", "RuntimeDeviceProbe/JitFreeModuleBridge.c",
        "RuntimeDeviceProbe/JitFreeExceptionKernel.inc", "RuntimeDeviceProbe/JitFreeGuestMemory.c",
        "RuntimeDeviceProbe/JitFreeProcessEnvironment.c", "RuntimeDeviceProbe/JitFreeMetalProvider.m",
        "RuntimeDeviceProbe/JitFreeMetalSurfaceProvider.m", "jsnow/Runtime/NativeSessionControl.c"]
    sources += ["Tests/JitFreeNativeMemoryProbe.c", "Tests/JitFreeNativeMemoryProbe.h",
                "RuntimeDeviceProbe/JitFreeMetalSurfaceProvider.h", "jsnow/Runtime/NativeSessionControl.h"]
    if config.get("signedCPURegistry"):
        registry = ROOT / config["signedCPURegistry"]
        if sha(registry) != config["signedCPURegistrySHA256"]:
            raise ValueError("Signed CPU registry changed")
        sources += [config["signedCPURegistry"], "Tests/AotBlockReplay.h", "Tests/BlinkAotDispatch.inc"]
    receipt = {"scope": "Actual native HALLOW candidate, installed for GTA observation; not gameplay/FPS qualification",
        "buildID": config["buildID"], "bundleIdentifier": info["CFBundleIdentifier"], "app": str(app),
        "createdUTC": datetime.now(timezone.utc).isoformat(),
        "configurationSHA256": sha(a.configuration), "executableSHA256": sha(app / info["CFBundleExecutable"]),
        "runtimeResourceSHA256": manifest["inputSHA256"],
        "sourceSHA256": {s: sha(ROOT / s) for s in sources},
        "gameplayQualified": False, "fpsQualified": False, "disconnectedColdStartupQualified": False}
    (out / "candidate.json").write_text(json.dumps(receipt, indent=2) + "\n")
    diagnostic_args = [] if a.observation_seconds is None else ["--jsnow-native-deadline-ms=" + str(a.observation_seconds * 1000)]
    for command, log, limit in [
        (["--timeout", "45", "--json-output", str(out / "install.json"), "device", "install", "app",
          "--device", DEVICE, str(app)], "install.log", 55),
        (["--timeout", "15", "--json-output", str(out / "launch.json"), "device", "process", "launch",
          "--device", DEVICE, "--terminate-existing", "local.PCGameRuntime", "--jsnow-native-autoplay", *diagnostic_args], "launch.log", 25),
    ]:
        r = subprocess.run(["xcrun", "devicectl", *command], capture_output=True, text=True, timeout=limit)
        (out / log).write_text(r.stdout + r.stderr)
        r.check_returncode()
    print(json.dumps({"buildID": config["buildID"], "installed": True, "launched": True,
                      "gameplayQualified": False, "fpsQualified": False}))


if __name__ == "__main__":
    main()
