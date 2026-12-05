#!/usr/bin/env python3
"""Exercise the real Mac texture baker with work exported by HALLOW's uploader."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "jsnow/Bakery"))
from auto_baker import bake, read_json


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upload", required=True, type=Path)
    p.add_argument("--tool", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    upload = args.upload.resolve()
    upstream = json.loads((upload / "receipt.json").read_text())
    assert upstream["status"] == "PASS_LOCAL_NATIVE_UPLOAD_ASAN" and not upstream.get("failure")
    for name, digest in upstream["sourceSHA256"].items():
        assert sha(ROOT / name) == digest, name
    proof = upload / "bake-proof"
    index, index_bytes = read_json(proof / "index.json")
    work = [read_json(path)[0] for path in sorted((proof / "inbox").glob("*.json"))]
    png = next(w for w in work if w["task"]["format"] == "png")
    controls = []
    receipt = {"status": "INCOMPLETE", "startedUTC": datetime.now(timezone.utc).isoformat(),
               "uploadReceiptSHA256": sha(upload / "receipt.json"), "toolSHA256": sha(args.tool),
               "sourceSHA256": {str(path.relative_to(ROOT)): sha(path) for path in [
                   ROOT / "jsnow/Bakery/auto_baker.py", ROOT / "jsnow/Bakery/dds_texture.py", Path(__file__).resolve()]},
               "phoneUsed": False, "liveTelegram": False, "gameExecuted": False,
               "wholeGamePrepared": False, "phone10PercentQualified": False,
               "fps120Qualified": False, "fiveHourHeatQualified": False}
    def run(w=png, owner=42, cache=None):
        return bake(w, index, index_bytes, proof / "source", cache or out / "cache", args.tool, owner)
    def check(value, name):
        assert value, name
        controls.append(name)
    def rejected(w, label, owner=42):
        try:
            run(w, owner)
        except (ValueError, OSError):
            controls.append(label)
        else:
            raise AssertionError(label)
    try:
        results = [run(w) for w in work]
        (out / "first-results.json").write_text(json.dumps(results, indent=2) + "\n")
        result = next(r for r in results if r["status"] == "texture-candidates-prepared")
        check(not result["reused"], "actual PNG from production upload is encoded to ASTC")
        check(all(not r["wholeGamePrepared"] and not r["canPlay"] for r in results), "partial preparation never claims a runnable game")
        check(any(r["status"] == "requires-format-or-game-recipe" for r in results), "unknown input remains an explicit recipe requirement")
        check(any(r["status"] == "empty-input-verified" for r in results), "zero-byte input uses the real empty checksum")
        marker = Path(result["artifact"])
        artifact = json.loads(marker.read_text())
        check(artifact["width"] == artifact["height"] == 16 and len(artifact["outputs"]) == 2,
              "linear and sRGB candidates have original dimensions and separate metadata")
        outputs = {r["path"]: (marker.parent / r["path"]).read_bytes() for r in artifact["outputs"]}
        # Use ARM's actual decoder too; do not interpret a header as pixel proof.
        for profile, mode in [("linear", "-dl"), ("srgb", "-ds")]:
            reconstructed = out / (profile + "-reconstructed.png")
            proc = subprocess.run([str(args.tool.resolve()), mode, str(marker.parent / (profile + ".astc")), str(reconstructed)],
                                  capture_output=True, text=True, timeout=20, check=True)
            (out / (profile + "-decode.stdout")).write_text(proc.stdout)
            (out / (profile + "-decode.stderr")).write_text(proc.stderr)
            data = reconstructed.read_bytes()
            check(data[:8] == b"\x89PNG\r\n\x1a\n" and data[16:24] == b"\0\0\0\x10\0\0\0\x10",
                  profile + " ASTC candidate decodes through the actual upstream decoder")
        source = proof / "source"
        hidden = proof / "source-hidden"
        source.rename(hidden)
        try:
            check(run()["reused"], "unchanged prepared texture is reused without needing original files again")
        finally:
            hidden.rename(source)
        corrupted = marker.parent / "linear.astc"
        bytes_ = bytearray(corrupted.read_bytes()); bytes_[-1] ^= 1; corrupted.write_bytes(bytes_)
        check(not run()["reused"] and corrupted.read_bytes() == outputs["linear.astc"],
              "corrupt cached output is rebuilt from the verified original")
        check(any(path.name.startswith(marker.parent.name + ".invalid-") for path in marker.parent.parent.iterdir()),
              "corrupt previous artifact is preserved for diagnosis")
        rejected(png, "foreign Telegram owner cannot use the job", owner=99)
        bad = deepcopy(png); bad["parts"] = []
        rejected(bad, "incomplete upload cannot enter the converter")
        bad = deepcopy(png); bad["task"]["cacheKey"] = "0" * 64
        rejected(bad, "forged content or recipe key rejected")
        bad = deepcopy(png); bad["indexSHA256"] = "0" * 64
        rejected(bad, "job cannot be rebound to another source index")
        bad = deepcopy(png); bad["version"] = True
        rejected(bad, "Boolean cannot impersonate the numeric work version")
        bad = deepcopy(png); bad["task"]["file"] = True
        rejected(bad, "Boolean cannot impersonate a numeric source file index")
        original = source / "texture.png"
        original_bytes = original.read_bytes()
        original.write_bytes(original_bytes[:-1] + bytes([original_bytes[-1] ^ 1]))
        try:
            try:
                run(cache=out / "changed-source-cache")
            except ValueError:
                controls.append("changed original checksum rejected before conversion")
            else:
                raise AssertionError("changed original accepted")
        finally:
            original.write_bytes(original_bytes)
        moved = source / "texture-original.png"
        original.rename(moved)
        original.symlink_to(moved.name)
        try:
            try:
                run(cache=out / "symlink-source-cache")
            except OSError:
                controls.append("source symlink rejected before conversion")
            else:
                raise AssertionError("source symlink accepted")
        finally:
            original.unlink(); moved.rename(original)
        check(run()["reused"], "rejected jobs preserve the valid cached artifact")
        # Exercise the actual long-running worker: a new acknowledged job
        # arrives after startup, while another invalid job is already present.
        inbox=out/'watch-inbox';inbox.mkdir()
        (inbox/'invalid.json').write_text('{"version":0}')
        command=[sys.executable,str(ROOT/'jsnow/Bakery/auto_baker.py'),'--inbox',str(inbox),
            '--index',str(proof/'index.json'),'--source',str(source),'--cache',str(out/'cache'),
            '--tool',str(args.tool.resolve()),'--owner','42','--watch','--poll-seconds','0.1']
        receipt['watchCommand']=command
        with (out/'watch.stdout').open('w') as stdout,(out/'watch.stderr').open('w') as stderr:
            child=subprocess.Popen(command,stdout=stdout,stderr=stderr,cwd=ROOT)
            try:
                deadline=time.monotonic()+5
                while time.monotonic()<deadline and 'bake-job-rejected' not in (out/'watch.stdout').read_text():
                    if child.poll() is not None:raise RuntimeError('watcher exited unexpectedly')
                    time.sleep(0.05)
                check('bake-job-rejected' in (out/'watch.stdout').read_text(),'watcher reports a bad job explicitly')
                stage=inbox/'next.pending'
                stage.write_text(json.dumps(png));stage.rename(inbox/'png.json')
                deadline=time.monotonic()+5
                while time.monotonic()<deadline and 'texture-candidates-prepared' not in (out/'watch.stdout').read_text():
                    if child.poll() is not None:raise RuntimeError('watcher exited unexpectedly')
                    time.sleep(0.05)
                check('texture-candidates-prepared' in (out/'watch.stdout').read_text(),
                      'watcher automatically handles a new input while an unrelated rejected job exists')
            finally:
                child.terminate();child.wait(timeout=5)
        receipt["controls"] = controls
        receipt["textureDimensions"] = [16, 16]
        receipt["rawRGBABytes"] = 16 * 16 * 4
        receipt["astcBytesPerVariant"] = artifact["outputs"][0]["bytes"]
        receipt["compressionQualityOrAAAGraphicsQualified"] = False
        assert all(sha(ROOT / name) == digest for name, digest in receipt["sourceSHA256"].items())
        receipt["status"] = "ACTUAL_UPLOAD_WORK_TO_MAC_ASTC_PREPARATION_AND_REUSE_VERIFIED_NOT_GAMEPLAY"
    except BaseException as error:
        receipt["failure"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        receipt["finishedUTC"] = datetime.now(timezone.utc).isoformat()
        receipt["artifactsSHA256"] = {str(path.relative_to(out)): sha(path) for path in out.rglob("*")
                                       if path.is_file() and path.name != "receipt.json"}
        (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"status": receipt["status"], "controls": len(controls), "astcBytesPerVariant": receipt["astcBytesPerVariant"]}))


if __name__ == "__main__":
    main()
