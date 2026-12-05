#!/usr/bin/env python3
"""Locate public archive-format fingerprints in the unchanged owned executable.

This is an offline read-only inventory, not an archive decoder or game run.
Only offsets and fingerprints are recorded. No game key/table bytes are saved.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--reference", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    lane = ROOT / "Reports/local/wine-pipeline.log"
    sources = [ROOT / "Tests/RpfMaterialScan.c", Path(__file__).resolve()]
    receipt = {"status": "INCOMPLETE", "startedUTC": datetime.now(timezone.utc).isoformat(),
               "inputSHA256": sha(args.input), "referenceSHA256": sha(args.reference),
               "sourceSHA256": {str(p.relative_to(ROOT)): sha(p) for p in sources},
               "gameKeysDownloaded": False, "keyBytesWritten": False, "gameExecuted": False,
               "inputModified": False, "phoneUsed": False, "wholeGamePrepared": False}
    with lane.open("a") as f:
        f.write("\nJSNOW RPF MATERIAL sole build/read lane " + out.name + "\n")
    def run(command, name, timeout=30):
        with (out / (name + ".stdout")).open("w") as stdout, (out / (name + ".stderr")).open("w") as stderr:
            subprocess.run(list(map(str, command)), stdout=stdout, stderr=stderr, cwd=ROOT, timeout=timeout, check=True)
    try:
        # The current executable is already bound to the creator's recovered
        # phone/Telegram original. No arbitrary replacement is admitted here.
        expected = "e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7"
        if receipt["inputSHA256"] != expected:
            raise ValueError("original executable identity mismatch")
        expected_ref = "0417c3efb9882d588bf1702567cec9828658d44265f691179517de4491847f6e"
        if receipt["referenceSHA256"] != expected_ref:
            raise ValueError("primary fingerprint reference mismatch")
        text = args.reference.read_text(encoding="utf-8-sig")
        groups = []
        for symbol, width, expected_count in [("PC_NG_KEY_HASHES",272,101), ("PC_NG_DECRYPT_TABLE_HASHES",1024,272)]:
            section = text.split(symbol + " =", 1)[1].split("};", 1)[0]
            hashes = [bytes(int(x,16) for x in re.findall(r"0x([0-9A-Fa-f]{2})", row))
                      for row in re.findall(r"new byte\[\]\s*\{([^}]+)\}", section)]
            if len(hashes) != expected_count or any(len(h) != 20 for h in hashes):
                raise ValueError("fingerprint array contract")
            groups.append((symbol, width, hashes))
        row = text.split("PC_LUT_HASH =",1)[1].split(";",1)[0]
        lookup = bytes(int(x,16) for x in re.findall(r"0x([0-9A-Fa-f]{2})",row))
        if len(lookup) != 20:
            raise ValueError("lookup fingerprint contract")
        groups.append(("PC_LUT_HASH",256,[lookup]))
        payload = bytearray(b"JNRS" + struct.pack("<I",len(groups)))
        for symbol,width,hashes in groups:
            payload.extend(struct.pack("<II",width,len(hashes)))
            for i,h in enumerate(hashes):
                payload.extend(struct.pack("<I",i) + h)
        (out / "fingerprints.bin").write_bytes(payload)
        run(["xcrun","clang","-std=c11","-O2","-Wall","-Wextra","-Wpedantic",sources[0],"-o",out/"scan"],"build")
        # Verify locating and end bounds with a source-owned fixture first.
        owned = bytes(range(32)); fake = bytes(8) + owned
        (out/"owned.bin").write_bytes(fake)
        fake_spec = b"JNRS" + struct.pack("<III",1,32,1) + struct.pack("<I",7) + hashlib.sha1(owned).digest()
        (out/"owned-spec.bin").write_bytes(fake_spec)
        run([out/"scan",out/"owned.bin",out/"owned-spec.bin"],"owned")
        if (out/"owned.stdout").read_text() != "32 7 8\n":
            raise ValueError("independent offset fixture failed")
        began = time.monotonic()
        run([out/"scan",args.input,out/"fingerprints.bin"],"original",120)
        receipt["scanElapsedSeconds"] = time.monotonic() - began
        matched = {(width,i): [] for _,width,hashes in groups for i in range(len(hashes))}
        for line in (out/"original.stdout").read_text().splitlines():
            width,i,offset = map(int,line.split())
            if (width,i) not in matched:
                raise ValueError("unknown fingerprint output")
            matched[(width,i)].append(offset)
        # Independently verify every C match using Python's SHA1 implementation.
        with args.input.open("rb") as original:
            group_results = []
            for symbol,width,hashes in groups:
                entries = []
                for i,h in enumerate(hashes):
                    locations = matched[(width,i)]
                    for offset in locations:
                        if offset % 8 or offset + width > args.input.stat().st_size:
                            raise ValueError("fingerprint range/alignment")
                        original.seek(offset)
                        if hashlib.sha1(original.read(width)).digest() != h:
                            raise ValueError("independent fingerprint mismatch")
                    entries.append({"index":i,"fingerprint":h.hex(),"offsets":locations})
                group_results.append({"symbol":symbol,"width":width,"expected":len(hashes),
                                      "found":sum(bool(e["offsets"]) for e in entries),"entries":entries})
        receipt["groups"] = group_results
        receipt["allReadMaterialLocated"] = all(r["found"] == r["expected"] for r in group_results)
        if sha(args.input) != expected or any(sha(ROOT/n) != h for n,h in receipt["sourceSHA256"].items()):
            raise ValueError("source changed during inventory")
        receipt["status"] = "OWNED_ORIGINAL_RPF_READ_MATERIAL_FINGERPRINT_INVENTORY_NOT_DECRYPTION"
    except BaseException as error:
        receipt["failure"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        receipt["finishedUTC"] = datetime.now(timezone.utc).isoformat()
        receipt["artifactSHA256"] = {str(p.relative_to(out)):sha(p) for p in out.iterdir() if p.is_file() and p.name != "receipt.json"}
        (out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
        with lane.open("a") as f:
            f.write("JSNOW RPF MATERIAL DONE " + receipt["status"] + " lane released\n")
    print(json.dumps({"status":receipt["status"],"groups":[{k:r[k] for k in ("symbol","expected","found")} for r in group_results]}))


if __name__ == "__main__":
    main()
