#!/usr/bin/env python3
"""Check the actual archive worker, owned layout fixtures and original GTA inputs."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "jsnow/Bakery"))
from auto_baker import bake, identity, PIPELINE, TARGET
from rpf_archive import Archive, UnsupportedRPF, MAGIC, OPEN, NG, AES, MAX_PAYLOAD, page_bytes, verified_source


def sha(data):
    return hashlib.sha256(data).hexdigest()


def raw_deflate(data):
    encoder = zlib.compressobj(wbits=-15)
    return encoder.compress(data) + encoder.flush()


def fixture(files, encoding=OPEN):
    """Owned flat files. Pack the documented fields directly, outside the reader."""
    names = bytearray(b"\0")
    offsets = []
    for name, _, _ in files:
        offsets.append(len(names))
        names.extend(name.encode() + b"\0")
    names.extend(b"\0" * (-len(names) % 16))
    count = len(files) + 1
    table = bytearray(struct.pack("<IIII", 0, 0x7FFFFF00, 1, len(files)))
    start = (16 + count * 16 + len(names) + 511) // 512 * 512
    payload = bytearray()
    for name_offset, (_, data, mode) in zip(offsets, files):
        packed_data = raw_deflate(data) if mode == "deflate" else data
        sector = (start + len(payload)) // 512
        if mode == "resource":
            # One 512-byte system page; original resource bytes are not decoded.
            stored = len(packed_data)
            packed = name_offset | (stored << 16) | ((sector | 0x800000) << 40)
            table.extend(struct.pack("<QII", packed, 1 << 27, 0))
        else:
            stored = len(packed_data) if mode == "deflate" else 0
            packed = name_offset | (stored << 16) | (sector << 40)
            table.extend(struct.pack("<QII", packed, len(data), int(mode == "encrypted")))
        payload.extend(packed_data)
        payload.extend(b"\0" * (-len(payload) % 512))
    header = struct.pack("<IIII", 0x52504637, count, len(names), encoding)
    result = header + table + names
    return result + b"\0" * (start - len(result)) + payload


def load(data, size=None, calls=None):
    def read(offset, count):
        if calls is not None:
            calls.append((offset, count))
        return data[offset:offset + count]
    return Archive(read, len(data) if size is None else size).inspect()


def job(path, data):
    source = identity(["jsnow-bake-source-v1", path, str(len(data)), sha(data)])
    task = {"file": 0, "format": "rage-rpf7", "operation": "inspect-archive",
            "cacheKey": identity([PIPELINE, TARGET, source, path, sha(data), "rage-rpf7", "inspect-archive"])}
    part = {"offset": 0, "size": len(data), "sha256": sha(data)}
    index = {"version": 1, "owner": 42, "upload": "a" * 32,
             "files": [{"index": 0, "path": path, "size": len(data), "sha256": sha(data), "parts": [part]}]}
    raw = json.dumps(index, sort_keys=True).encode()
    work = {"version": 1, "owner": 42, "upload": index["upload"], "indexSHA256": sha(raw),
            "sourceSHA256": source, "task": task, "path": path, "bytes": len(data),
            "sha256": sha(data), "parts": [dict(part, message=1_048_576)]}
    return work, index, raw


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--originals", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--upload-proof", type=Path)
    p.add_argument("--tool", type=Path)
    p.add_argument("--dds-decoder", type=Path)
    p.add_argument("--shader-tool", type=Path)
    args = p.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    sources = [ROOT / "jsnow/Bakery/rpf_archive.py", ROOT / "jsnow/Bakery/auto_baker.py",
               ROOT / "jsnow/Bakery/dds_texture.py", ROOT / "jsnow/Bakery/shader_baker.py", Path(__file__).resolve()]
    controls, original_results = [], []
    receipt = {"status": "INCOMPLETE", "startedUTC": datetime.now(timezone.utc).isoformat(),
               "sourceSHA256": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in sources},
               "phoneUsed": False, "liveTelegram": False, "gameExecuted": False,
               "wholeGamePrepared": False, "gameplayQualified": False,
               "fps120Qualified": False, "phone10PercentQualified": False, "fiveHourHeatQualified": False}
    def check(ok, label):
        if not ok:
            raise AssertionError(label)
        controls.append(label)
    def rejects(call, label, reason=None):
        try:
            call()
        except (ValueError, OSError) as error:
            if reason is not None and reason not in str(error):
                raise AssertionError((label, str(error))) from error
            controls.append(label)
        else:
            raise AssertionError(label)
    try:
        stored, compressed = b"DDS " + bytes(range(256)) * 3, b"DXBC" + bytes(range(251)) * 3
        resource = b"RSC7" + struct.pack("<III", 1, 1 << 27, 0) + raw_deflate(bytes(512))
        data = fixture([("texture.dds", stored, "stored"), ("shader.dxbc", compressed, "deflate"),
                        ("empty.dat", b"", "stored"), ("locked.dat", b"private", "encrypted"),
                        ("drawable.ydr", resource, "resource")])
        (out / "owned.rpf").write_bytes(data)
        reads = []
        archive = load(data, calls=reads)
        check(data[:16].hex() == "3746505206000000400000004f50454e", "independent literal little-endian header and field layout")
        check(len(archive.entries) == 6 and archive.entries[1].path == "texture.dds", "original tree names and file identity indexed")
        check(archive.binary(archive.entries[1]) == stored, "stored binary extracted byte-for-byte")
        check(archive.binary(archive.entries[2]) == compressed, "raw deflate binary extracted byte-for-byte")
        check(archive.binary(archive.entries[3]) == b"", "empty binary is an exact empty input")
        rejects(lambda: archive.binary(archive.entries[4]), "encrypted binary stays unsupported", "encrypted-binary")
        rejects(lambda: archive.binary(archive.entries[5]), "resource data requires actual GTA resource decoder", "resource-or-directory")
        rejects(lambda: archive.binary(archive.entries[1], 1), "binary expansion cannot exceed output budget", "size-bound")
        check(page_bytes(1 << 27) == 512 and page_bytes((1 << 26) | 1) == 2048,
              "resource page-size fields use actual size weights")
        check(archive.entries[5].kind == "resource" and archive.entries[5].output_bytes == 512,
              "resource marker does not become a binary file offset")
        for encoding in (0, OPEN):
            other = load(fixture([("a", b"bytes", "stored")], encoding))
            check(other.binary(other.entries[1]) == b"bytes", f"plain directory encoding {encoding} accepted")
        for encoding, expected in ((NG, "ng"), (AES, "aes"), (7, "unknown")):
            rejects(lambda e=encoding: load(fixture([("a", b"x", "stored")], e)),
                    f"directory encoding {expected} is explicit", "directory-" + expected)
        rejects(lambda: load(b"RPF7" + data[4:]), "human label is not an archive signature", "signature")
        rejects(lambda: load(data[:15]), "truncated header rejected", "short-header")
        for name, change, reason in [
            ("entry bound", lambda b: struct.pack_into("<I", b, 4, 65_537), "metadata-bound"),
            ("name bound", lambda b: struct.pack_into("<I", b, 8, 0), "metadata-bound"),
            ("directory range", lambda b: struct.pack_into("<I", b, 28, 999), "directory-range"),
            ("cycle", lambda b: struct.pack_into("<I", b, 24, 0), "cyclic-or-shared"),
            ("name offset", lambda b: struct.pack_into("<H", b, 32, 65535), "name-offset"),
            ("metadata overlap", lambda b: b.__setitem__(slice(37, 40), bytes(3)), "overlaps-metadata"),
            ("payload outside", lambda b: b.__setitem__(slice(37, 40), b"\xfe\xff\x7f"), "payload-range"),
            ("encryption flag", lambda b: struct.pack_into("<I", b, 44, 2), "encryption-flag"),
        ]:
            bad = bytearray(data)
            change(bad)
            rejects(lambda b=bytes(bad): load(b), name + " rejected", reason)
        bad = bytearray(data)
        struct.pack_into("<I", bad, 28, 4)
        rejects(lambda: load(bytes(bad)), "orphaned entry rejected", "unreachable-entry")
        for name in ("../bad", "..", "a\\b", "C:bad", "a\x01b", "x" * 256):
            rejects(lambda n=name: load(fixture([(n, b"a", "stored")])), "unsafe or overlong entry name rejected " + repr(name))
        rejects(lambda: load(fixture([("a", b"a", "stored"), ("A", b"b", "stored")])),
                "case-folded duplicate paths rejected", "path-bound-or-duplicate")
        rejects(lambda: Archive(lambda *_: b"", True), "Boolean cannot impersonate file size")
        rejects(lambda: Archive(lambda *_: b"", 1024).inspect(), "short metadata read rejected", "short-read")
        # A large virtual archive must need only its bounded metadata for indexing.
        virtual_reads = []
        load(data, size=2 * 1024 ** 3, calls=virtual_reads)
        check(sum(n for _, n in virtual_reads) == archive.metadata_bytes and max(n for _, n in virtual_reads) <= 65_536,
              "2 GiB archive indexing reads bounded metadata without a whole-file allocation")
        # Exercise nested directory topology independently of the flat writer.
        tree = bytearray(fixture([("dir", b"unused", "stored"), ("root.bin", b"root", "stored"), ("leaf.bin", b"leaf", "stored")]))
        struct.pack_into("<I", tree, 28, 2)
        name_offset = int.from_bytes(tree[32:34], "little")
        struct.pack_into("<IIII", tree, 32, name_offset, 0x7FFFFF00, 3, 1)
        tree_archive = load(bytes(tree))
        check(tree_archive.entries[3].path == "dir/leaf.bin" and tree_archive.binary(tree_archive.entries[3]) == b"leaf",
              "directory child ranges produce the actual nested path")
        tree[40:44] = struct.pack("<I", 1)
        rejects(lambda: load(bytes(tree)), "directory self-reference rejected", "cyclic-or-shared")
        for mutation, label in [("short", "compressed truncation"), ("long", "trailing compressed bytes"),
                                ("wrong-output", "wrong expanded size"), ("invalid", "invalid deflate")]:
            bad = bytearray(fixture([("a", b"A" * 4096, "deflate")]))
            packed = int.from_bytes(bad[32:40], "little")
            length = (packed >> 16) & 0xFFFFFF
            if mutation in ("short", "long"):
                length += -1 if mutation == "short" else 1
                packed = (packed & ~(0xFFFFFF << 16)) | (length << 16)
                bad[32:40] = packed.to_bytes(8, "little")
            elif mutation == "wrong-output":
                struct.pack_into("<I", bad, 40, 2)
            else:
                bad[512:516] = b"\xff" * 4
            malformed = load(bytes(bad))
            rejects(lambda a=malformed: a.binary(a.entries[1]), label + " rejected", "deflate")
        # Run the real auto-baker dispatch using immutable acknowledged work.
        source = out / "sources"
        source.mkdir()
        (source / "owned.rpf").write_bytes(data)
        work, index, raw = job("owned.rpf", data)
        def run(w=work, i=index, r=raw, root=source, cache=None, owner=42):
            return bake(w, i, r, root, cache or out / "cache", "/unused-for-archive", owner)
        first = run()
        artifact = Path(first["artifact"])
        indexed = json.loads((artifact.parent / "index.json").read_text())
        check(first["extractedInputs"] == 3 and not first["wholeGamePrepared"] and not first["canPlay"],
              "actual worker dispatch yields inputs without enabling Play")
        check([(r["format"], (artifact.parent / r["path"]).read_bytes()) for r in indexed["inputs"]]
              == [("dds-texture", stored), ("directx-shader-container", compressed), ("opaque", b"")],
              "archive extraction supplies the original texture and shader input bytes")
        check(len(indexed["requirements"]) == 2, "encrypted binary and resource interpretation are retained requirements")
        check(run(root=out / "nonexistent-source")["reused"], "verified archive outputs are reused without original redownload")
        original_output = (artifact.parent / "files/000001.bin").read_bytes()
        (artifact.parent / "files/000001.bin").write_bytes(b"corrupted")
        check(not run()["reused"] and (artifact.parent / "files/000001.bin").read_bytes() == original_output,
              "corrupt extraction is rebuilt from original data")
        check(any(artifact.parent.parent.glob(artifact.parent.name + ".invalid-*")), "corrupt previous output is preserved")
        rejects(lambda: run(owner=99), "foreign owner rejected before archive work")
        bad = deepcopy(work)
        bad["parts"] = []
        rejects(lambda: run(w=bad), "incomplete input acknowledgement rejected")
        bad = deepcopy(work)
        bad["task"]["cacheKey"] = "0" * 64
        rejects(lambda: run(w=bad), "forged parent bake identity rejected")
        (source / "owned.rpf").write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        rejects(lambda: run(cache=out / "changed-cache"), "changed original checksum rejected", "checksum")
        (source / "owned.rpf").write_bytes(data)
        (source / "owned.rpf").rename(source / "hidden.rpf")
        (source / "owned.rpf").symlink_to("hidden.rpf")
        rejects(lambda: run(cache=out / "symlink-cache"), "source symlink rejected")
        (source / "owned.rpf").unlink()
        (source / "hidden.rpf").rename(source / "owned.rpf")
        def changed_while_open():
            with verified_source(source, work) as read:
                with (source / "owned.rpf").open("r+b") as f:
                    f.seek(len(data) - 1)
                    f.write(b"x")
                read(0, 16)
        rejects(changed_while_open, "original mutation during reads rejected before publication", "original-changed")
        (source / "owned.rpf").write_bytes(data)
        if args.upload_proof is not None:
            if not all((args.tool, args.dds_decoder, args.shader_tool)):
                raise ValueError("connected proof requires actual preparation tools")
            upload = json.loads((args.upload_proof / "receipt.json").read_text())
            check(upload["status"] == "PASS_LOCAL_NATIVE_UPLOAD_ASAN" and
                  all(sha((ROOT / name).read_bytes()) == value for name,value in upload["sourceSHA256"].items()),
                  "connected proof binds the current production upload sources")
            proof = args.upload_proof / "bake-proof"
            connected = fixture([("bad.dds", b"DDS invalid", "stored"),
                                 ("valid.dds", (proof / "owned.dds").read_bytes(), "deflate"),
                                 ("vertex.dxbc", (proof / "owned-vertex.dxbc").read_bytes(), "stored")])
            (source / "connected.rpf").write_bytes(connected)
            cw,ci,cr = job("connected.rpf", connected)
            result = bake(cw,ci,cr,source,out / "connected-cache",args.tool,42,args.dds_decoder,args.shader_tool)
            check([r["status"] for r in result["candidates"]] ==
                  ["derived-input-rejected","texture-candidates-prepared","shader-candidate-prepared"],
                  "archive automatically prepares actual ASTC and iOS Metal candidates despite an invalid sibling")
            check(all(r["derivedFrom"]["archiveSHA256"] == sha(connected) and not r["wholeGamePrepared"]
                      and not r["canPlay"] for r in result["candidates"]),
                  "derived jobs bind the original archive instead of inventing Telegram acknowledgements")
            hidden = source / "connected-hidden.rpf"
            (source / "connected.rpf").rename(hidden)
            try:
                reused = bake(cw,ci,cr,source,out / "connected-cache",args.tool,42,args.dds_decoder,args.shader_tool)
            finally:
                hidden.rename(source / "connected.rpf")
            check(reused["reused"] and all(r["reused"] for r in reused["candidates"][1:]),
                  "archive extraction and successful child candidates reuse without original archive")
            (out / "connected-results.json").write_text(json.dumps(result,indent=2)+"\n")
            receipt["connectedPreparation"] = {"uploadReceiptSHA256":sha((args.upload_proof / "receipt.json").read_bytes()),
                "encoderSHA256":sha(args.tool.read_bytes()),"ddsDecoderSHA256":sha(args.dds_decoder.read_bytes()),
                "shaderCompilerSHA256":sha(args.shader_tool.read_bytes()),"actualASTCAndMetalCandidatesPrepared":True,
                "originalGTAAssetsUsed":False}
        # Bind the actual original samples to the already recorded whole hashes.
        upstream = json.loads((args.originals.parent.parent / "archive-layout-v1/receipt.json").read_text())
        for original in upstream["files"]:
            path = args.originals / original["path"]
            original_data = path.read_bytes()
            check(len(original_data) == original["bytes"] and sha(original_data) == original["sha256"],
                  "actual original archive matches its existing whole-file evidence " + original["path"])
            w, i, r = job(original["path"], original_data)
            result = bake(w, i, r, args.originals, out / "original-cache", "/unused", 42)
            record = {"path": original["path"], "bytes": len(original_data), "sha256": sha(original_data), "result": result}
            if original["plainDirectoryTable"]:
                contents = json.loads((Path(result["artifact"]).parent / "index.json").read_text())
                check(len(contents["entries"]) == 1 and not contents["inputs"] and result["extractedInputs"] == 0,
                      "actual x64w archive is indexed as empty, without invented game resources")
                record["entries"] = contents["entries"]
            else:
                check(result["status"] == "requires-format-or-game-recipe" and result["reason"] == "rpf7-directory-ng"
                      and result["originalChecksumVerified"] and "artifact" not in result,
                      "actual NG archive remains explicit and is not misreported as decrypted")
            check(path.read_bytes() == original_data, "actual original archive remains byte-identical " + original["path"])
            original_results.append(record)
        receipt["controls"] = controls
        receipt["originalArchives"] = original_results
        receipt["archivePayloadsExtractedFromActualGTA"] = False
        receipt["ownedFixturePayloadsExtracted"] = 3
        check(all(sha((ROOT / name).read_bytes()) == value for name, value in receipt["sourceSHA256"].items()),
              "qualified archive sources remain unchanged throughout the run")
        receipt["status"] = "RPF7_ARCHIVE_INTAKE_AND_SUPPORTED_BINARY_INPUTS_VERIFIED_NOT_GAMEPLAY"
    except BaseException as error:
        receipt["failure"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        receipt["finishedUTC"] = datetime.now(timezone.utc).isoformat()
        receipt["artifactSHA256"] = {str(p.relative_to(out)): sha(p.read_bytes()) for p in out.rglob("*")
                                     if p.is_file() and not p.is_symlink() and p.name != "receipt.json"}
        (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"status": receipt["status"], "controls": len(controls), "actualArchives": len(original_results)}))


if __name__ == "__main__":
    main()
