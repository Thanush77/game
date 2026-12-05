#!/usr/bin/env python3
"""Build/test 120-FPS media-session integration; no game host or phone run."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shlex
import subprocess
import build_hallow_gamestream as core

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "CloudGaming/gameStream"
BASE = ROOT / "Reports/local/hallow-worker-20261024"
INPUTS = ["HallowGameStreamSession.h", "HallowGameStreamSession.c", "HallowGameStreamBridge.h",
          "HallowGameStreamPlayer.swift", "HallowStreamFrameOrder.swift", "HallowStreamCPUUsage.swift", "HallowStreamDisplayFormat.swift",
          "HallowH264Adapter.h", "HallowH264Adapter.c",
          "HallowOpusAdapter.h", "HallowOpusAdapter.c", "HallowPairCrypto.h", "HallowPairCrypto.c",
          "HallowGameStreamControl.swift", "HallowGameStreamHTTP.swift", "test_stream_session.c",
          "session_transport_probe.c", "source-lock.json", "opus-source-lock.json"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    processes = core.output(["ps", "-Ao", "comm"]).splitlines()
    if any(Path(p.strip()).name in {"xcodebuild", "swift-frontend", "swiftc", "clang", "cmake", "make", "ld"} for p in processes):
        raise SystemExit("Build lane occupied")
    upstream = ROOT / "ThirdParty/downloads/moonlight-common-c-421bd74"
    lock = json.loads((SOURCE / "source-lock.json").read_text())
    upstream_inputs = core.fingerprint(upstream, lock)
    inputs = {str(p.relative_to(ROOT)): core.sha(p) for p in [*[SOURCE / n for n in INPUTS], Path(__file__).resolve(), ROOT / "Scripts/build_hallow_gamestream.py"]}
    # Reuse, verify and bind previously qualified static dependencies. No downloads.
    libraries, dependencies = {}, {}
    for platform in ("macos", "ios"):
        core_dir = BASE / ("gamestream-repro-mac-v1" if platform == "macos" else "gamestream-repro-ios-v1")
        receipt = json.loads((core_dir / "receipt.json").read_text())
        if not receipt.get("buildSucceeded") or receipt["sourceSHA256"] != upstream_inputs:
            raise RuntimeError("GameStream dependency/source receipt mismatch")
        paths = [core_dir / "build/libmoonlight-common-c.a", core_dir / "build/enet/libenet.a"]
        for path in paths:
            digest = core.sha(path)
            if digest != receipt["artifactsSHA256"][str(path.relative_to(core_dir))]:
                raise RuntimeError("GameStream artifact changed")
            dependencies[str(path.relative_to(ROOT))] = digest
        opus_dir = BASE / ("opus-macos-v1" if platform == "macos" else "opus-ios-v1")
        opus = opus_dir / "build/libopus.a"
        if core.sha(opus) != json.loads((opus_dir / "receipt.json").read_text())["archiveSHA256"]:
            raise RuntimeError("Opus artifact changed")
        dependencies[str(opus.relative_to(ROOT))] = core.sha(opus)
        libraries[platform] = [*paths, opus]
    openssl = ROOT / "ThirdParty/build/openssl-ios-install"
    for name in ("lib/libcrypto.a",):
        dependencies[str((openssl / name).relative_to(ROOT))] = core.sha(openssl / name)
    folder = args.output.resolve(); folder.mkdir(parents=True, exist_ok=False)
    receipt = {"status": "INCOMPLETE", "date": datetime.now(timezone.utc).isoformat(), "sourceSHA256": inputs,
               "dependencySHA256": dependencies, "commands": [], "phoneUsed": False, "liveGameStream": False,
               "AAA120FPSQualified": False, "thermalQualified": False}
    with (ROOT / "Reports/local/wine-pipeline.log").open("a") as log:
        log.write("\nHALLOW STREAM SESSION " + datetime.now(timezone.utc).isoformat() + " sole sequential C/Swift jobs2 " + folder.name + "\n")
    def run(command, name, timeout=180):
        receipt["commands"].append(list(map(str, command)))
        with (folder / name).open("w") as log:
            subprocess.run(list(map(str, command)), cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=timeout)
    try:
        includes = ["-I", str(SOURCE), "-I", str(upstream / "src"), "-I", str(ROOT / "ThirdParty/downloads/opus-1.6.1/include")]
        c = ["xcrun", "clang", "-std=c11", "-Wall", "-Wextra", "-Werror", *includes]
        media = [SOURCE / n for n in ("HallowGameStreamSession.c", "HallowH264Adapter.c", "HallowOpusAdapter.c")]
        run([*c, "-O1", "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer", *media,
             SOURCE / "test_stream_session.c", libraries["macos"][-1], "-o", folder / "session-tests"], "sanitizer-build.log")
        run([folder / "session-tests"], "session-tests.json")
        receipt["callbackFixture"] = json.loads((folder / "session-tests.json").read_text())
        crypto = shlex.split(core.output(["pkg-config", "--libs", "libcrypto"]))
        run([*c, "-O2", *media, SOURCE / "session_transport_probe.c", *libraries["macos"], *crypto,
             "-o", folder / "session-loopback"], "loopback-build.log")
        receipt["realCoreFailureRecovery"] = core.loopback_probe(folder / "session-loopback", folder)
        sdk = core.output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"])
        objects = []
        for source in [*media, SOURCE / "HallowPairCrypto.c"]:
            obj = folder / (source.stem + "-ios.o"); objects.append(obj)
            run([*c, "-O2", "-target", "arm64-apple-ios17.0", "-isysroot", sdk, "-I", openssl / "include",
                 "-c", source, "-o", obj], source.stem + "-ios.log")
        # Link the actual iOS player, transport, codec and pairing code together.
        # No installation or signing and no runtime result implied by linkage.
        entry = folder / "link_check.swift"
        entry.write_text("import Foundation\n@main struct LinkCheck { static func main() { _ = HallowGameStreamPlayer() } }\n")
        run(["xcrun", "swiftc", "-O", "-swift-version", "5", "-parse-as-library", "-num-threads", "2",
             "-sdk", sdk, "-target", "arm64-apple-ios17.0", "-Xcc", "-isysroot", "-Xcc", sdk,
             "-Xclang-linker", "-isysroot", "-Xclang-linker", sdk,
             "-import-objc-header", SOURCE / "HallowGameStreamBridge.h", *includes,
             SOURCE / "HallowGameStreamPlayer.swift", SOURCE / "HallowStreamFrameOrder.swift", SOURCE / "HallowStreamCPUUsage.swift", SOURCE / "HallowStreamDisplayFormat.swift",
             SOURCE / "HallowGameStreamControl.swift", SOURCE / "HallowGameStreamHTTP.swift",
             entry, *objects, *libraries["ios"], openssl / "lib/libcrypto.a", "-o", folder / "ios-link-check"], "ios-player-build.log", timeout=240)
        receipt["iosLinkedPlatform"] = core.output(["xcrun", "vtool", "-show-build", str(folder / "ios-link-check")])
        if "platform IOS\n" not in receipt["iosLinkedPlatform"]:
            raise RuntimeError("Incorrect linked platform")
        if any(core.sha(ROOT / n) != h for n,h in {**inputs, **dependencies}.items()):
            raise RuntimeError("Inputs changed during verification")
        receipt["artifactsSHA256"] = {p.name: core.sha(p) for p in [folder / "session-tests", folder / "session-loopback", folder / "ios-link-check"]}
        receipt["limitations"] = ["No allocated AAA game host or successful Sunshine stream",
            "No phone execution, actual displayed FPS, input-to-photon, GPU utilization or five-hour heat/battery measurement",
            "Callback fixture tests glue/codec contracts; loopback intentionally returns RTSP 503",
            "Player is a reusable component; library Play/allocation integration and live interoperability remain unqualified"]
        receipt["status"] = "PASS"
    finally:
        (folder / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        with (ROOT / "Reports/local/wine-pipeline.log").open("a") as log:
            log.write("HALLOW STREAM SESSION DONE " + receipt["status"] + " " + folder.name + " lane released\n")
    print(json.dumps({"status": receipt["status"], "receipt": str(folder / "receipt.json")}))


if __name__ == "__main__":
    main()
