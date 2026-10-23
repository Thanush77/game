#!/usr/bin/env python3
"""Build pinned GameStream core and link its whole connection path (jobs=2)."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import socket
import subprocess
import threading

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "CloudGaming/gameStream/source-lock.json"
PROBE = ROOT / "CloudGaming/gameStream/transport_probe.c"


def sha(path):
    value = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def output(command, **kwargs):
    return subprocess.check_output(command, text=True, **kwargs).strip()


def fingerprint(source, lock):
    for folder, expected in {".": lock["revision"], **lock["submodules"]}.items():
        repo = source / folder
        if output(["git", "-C", str(repo), "rev-parse", "HEAD"]) != expected:
            raise RuntimeError(f"Wrong source revision: {folder}")
        if output(["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=all"]):
            raise RuntimeError(f"Modified upstream sources: {folder}")
    names = subprocess.check_output(["git", "-C", str(source), "ls-files", "--recurse-submodules", "-z"]).split(b"\0")
    return {name.decode(): sha(source / name.decode()) for name in names if name}


def loopback_probe(binary, folder):
    # This fixture is deliberately not a Sunshine/game server. It rejects RTSP.
    errors, requests = [], []
    stop = threading.Event()
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0)); listener.listen(4); listener.settimeout(.2)
        def serve():
            try:
                while not stop.is_set():
                    try:
                        conn, _ = listener.accept()
                    except socket.timeout:
                        continue
                    with conn:
                        conn.settimeout(2)
                        data = b""
                        while b"\r\n\r\n" not in data and len(data) < 16384:
                            part = conn.recv(4096)
                            if not part:
                                break  # Host reachability probe, not RTSP.
                            data += part
                        if data:
                            if not data.startswith(b"OPTIONS "):
                                raise RuntimeError("Unexpected loopback request")
                            requests.append(data.decode("ascii"))
                            conn.sendall(b"RTSP/1.0 503 Service Unavailable\r\nCSeq: 1\r\n\r\n")
            except Exception as error:
                errors.append(str(error))
        thread = threading.Thread(target=serve, daemon=True); thread.start()
        try:
            with (folder / "probe.stderr.log").open("w") as log:
                result = subprocess.run([str(binary), str(listener.getsockname()[1])],
                                        stdout=subprocess.PIPE, stderr=log, text=True, timeout=35)
        finally:
            stop.set(); thread.join(timeout=3)
        if thread.is_alive() or errors or result.returncode or len(requests) != 2:
            raise RuntimeError(f"Loopback probe failed: exit={result.returncode}, requests={len(requests)}, errors={errors}")
    receipt = json.loads(result.stdout)
    receipt["fixture"] = "loopback RTSP 503; no game, provider or internet stream"
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=("macos", "ios"), required=True)
    parser.add_argument("--source", type=Path, default=ROOT / "ThirdParty/downloads/moonlight-common-c-421bd74")
    parser.add_argument("--output", type=Path, required=True, help="Fresh folder outside the source tree")
    parser.add_argument("--openssl-root", type=Path, help="Required iOS arm64 OpenSSL installation")
    args = parser.parse_args()
    processes = output(["ps", "-Ao", "comm"]).splitlines()
    if any(Path(p.strip()).name in {"xcodebuild", "swift-frontend", "clang", "make", "cmake"} for p in processes):
        raise SystemExit("Build lane occupied; check Reports/local/wine-pipeline.log")
    source, folder = args.source.resolve(), args.output.resolve()
    if folder.is_relative_to(source):
        raise SystemExit("Build outside upstream sources")
    lock = json.loads(LOCK.read_text())
    inputs = fingerprint(source, lock)
    own_inputs = {str(p.relative_to(ROOT)): sha(p) for p in (LOCK, PROBE, Path(__file__).resolve())}
    cmake = shutil.which("cmake") or str(ROOT / ".venv/bin/cmake")
    crypto_inputs = {}
    flags = ["-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF", "-DCMAKE_OSX_DEPLOYMENT_TARGET=13.0"]
    link = ["xcrun", "clang", "-Wall", "-Wextra", "-Werror", "-I", str(source / "src"), str(PROBE)]
    if args.platform == "ios":
        if not args.openssl_root:
            raise SystemExit("--openssl-root must name an existing arm64 iOS OpenSSL installation")
        openssl = args.openssl_root.resolve()
        crypto = openssl / "lib/libcrypto.a"
        if "arm64" not in output(["xcrun", "lipo", "-info", str(crypto)]):
            raise SystemExit("OpenSSL archive lacks arm64")
        crypto_inputs = {str(p.relative_to(openssl)): sha(p) for p in sorted(openssl.rglob("*")) if p.is_file()}
        flags = ["-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF", "-DCMAKE_SYSTEM_NAME=iOS",
                 "-DCMAKE_OSX_SYSROOT=iphoneos", "-DCMAKE_OSX_ARCHITECTURES=arm64",
                 "-DCMAKE_OSX_DEPLOYMENT_TARGET=17.0", "-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY",
                 f"-DOPENSSL_INCLUDE_DIR={openssl / 'include'}", f"-DOPENSSL_CRYPTO_LIBRARY={crypto}",
                 f"-DOPENSSL_SSL_LIBRARY={openssl / 'lib/libssl.a'}"]
        sdk = output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"])
        link += ["-target", "arm64-apple-ios17.0", "-isysroot", sdk]
        crypto_link = [str(crypto)]
    else:
        crypto_link = output(["pkg-config", "--libs", "libcrypto"]).split()
    folder.mkdir(parents=True, exist_ok=False)
    receipt = {"platform": args.platform, "upstream": lock, "sourceSHA256": inputs,
               "hallowSourceSHA256": own_inputs, "opensslInputSHA256": crypto_inputs,
               "jobs": 2, "buildSucceeded": False, "deviceRun": False,
               "gameplayQualified": False, "commands": []}
    with (ROOT / "Reports/local/wine-pipeline.log").open("a") as log:
        log.write("\nHALLOW GAMESTREAM " + datetime.now(timezone.utc).isoformat() + " Sole jobs2 " + args.platform + " " + folder.name + "\n")
    def run(command, name):
        receipt["commands"].append(command)
        with (folder / name).open("w") as log:
            subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
    try:
        build = folder / "build"
        run([cmake, "-S", str(source), "-B", str(build), *flags], "configure.log")
        run([cmake, "--build", str(build), "--parallel", "2"], "build.log")
        artifacts = [build / "libmoonlight-common-c.a", build / "enet/libenet.a"]
        binary = folder / "transport-probe"
        run([*link, *map(str, artifacts), *crypto_link, "-o", str(binary)], "link.log")
        if args.platform == "macos":
            receipt["connectionFailureProbe"] = loopback_probe(binary, folder)
        else:
            receipt["linkedPlatform"] = output(["xcrun", "vtool", "-show-build", str(binary)])
            if "platform IOS\n" not in receipt["linkedPlatform"]:
                raise RuntimeError("Linked executable is not an iOS target")
        if fingerprint(source, lock) != inputs or any(sha(ROOT / name) != digest for name, digest in own_inputs.items()):
            raise RuntimeError("Source inputs changed during build")
        if args.platform == "ios" and any(sha(openssl / name) != digest for name, digest in crypto_inputs.items()):
            raise RuntimeError("OpenSSL inputs changed during build")
        receipt["artifactsSHA256"] = {str(p.relative_to(folder)): sha(p) for p in [*artifacts, binary]}
        receipt["buildSucceeded"] = True
    finally:
        (folder / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"buildSucceeded": True, "platform": args.platform, "receipt": str(folder / "receipt.json")}))


if __name__ == "__main__":
    main()
