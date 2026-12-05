#!/usr/bin/env python3
"""Install ARM's checksum-pinned ASTC bake tool privately; no system changes."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

VERSION = "5.7.1"
COMMIT = "0affb51aaf0e0de3a8b038fa32487d59754a1eed"
ARCHIVE_SHA256 = "cb2dd75e33fcc12ebaae9e2230649e30da10c152b029a6d2f3440f6d45ed5c45"
URL = f"https://github.com/ARM-software/astc-encoder/releases/download/{VERSION}/astcenc-{VERSION}-macos-universal.zip"
ROOT = Path(__file__).resolve().parents[1]


def download(url, maximum):
    # Use macOS's HTTPS trust store; never disable certificate verification.
    result = subprocess.run(["/usr/bin/curl", "--fail", "--location", "--silent", "--show-error",
        "--proto", "=https", "--proto-redir", "=https", "--max-time", "45",
        "--max-filesize", str(maximum), url], capture_output=True, timeout=50, check=True)
    data = result.stdout
    if len(data) > maximum:
        raise ValueError("download size limit")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / f"ThirdParty/downloads/astcenc-{VERSION}")
    out = parser.parse_args().output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    archive = download(URL, 2_097_152)
    if hashlib.sha256(archive).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("release checksum mismatch")
    (out / "release.zip").write_bytes(archive)
    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        matches = [entry for entry in package.infolist() if Path(entry.filename).name == "astcenc" and not entry.is_dir()]
        if len(matches) != 1 or matches[0].file_size > 8_388_608:
            raise ValueError("unexpected release layout")
        binary = package.read(matches[0])
    tool = out / "astcenc"
    tool.write_bytes(binary)
    tool.chmod(0o700)
    license_url = f"https://raw.githubusercontent.com/ARM-software/astc-encoder/{COMMIT}/LICENSE.txt"
    license_data = download(license_url, 65_536)
    (out / "LICENSE.txt").write_bytes(license_data)
    result = subprocess.run([str(tool), "-version"], capture_output=True, text=True, timeout=15, check=True)
    if VERSION not in result.stdout:
        raise ValueError("wrong tool version")
    (out / "version.stdout").write_text(result.stdout)
    (out / "version.stderr").write_text(result.stderr)
    receipt = {"tool": "ARM astcenc", "version": VERSION, "sourceCommit": COMMIT,
               "releaseURL": URL, "releaseSHA256": ARCHIVE_SHA256,
               "binarySHA256": hashlib.sha256(binary).hexdigest(),
               "licenseURL": license_url, "licenseSHA256": hashlib.sha256(license_data).hexdigest(),
               "systemInstallation": False, "gameExecuted": False, "phoneUsed": False}
    (out / "provenance.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"tool": str(tool), "version": VERSION, "binarySHA256": receipt["binarySHA256"]}))


if __name__ == "__main__":
    main()
