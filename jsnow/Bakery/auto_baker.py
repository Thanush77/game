# SPDX-License-Identifier: GPL-3.0-or-later
"""Mac bake worker for acknowledged HALLOW inputs; no game execution service.

Current conversions: PNG and supported DDS -> ASTC linear and sRGB candidates;
a bounded initial DXBC profile -> iOS Metal shader candidates with --shader-tool.
Material binding, CPU translation, other shader features and whole-title
readiness are separate gates.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import tempfile
import time
import uuid
import dds_texture

PIPELINE = "jsnow-bake-v1"
TARGET = "ios-arm64-metal-v1"
RECIPE = "png-astc-two-profiles-4x4-thorough-v1"
OPERATIONS = {"empty": "verify-empty", "windows-pe32": "prepare-native-code", "windows-pe64": "prepare-native-code",
              "directx-shader-container": "prepare-metal-shader", "spirv": "prepare-metal-shader",
              "dds-texture": "prepare-texture", "png": "prepare-texture", "jpeg": "prepare-texture",
              "rage-rpf7": "inspect-archive", "zip": "inspect-archive", "ogg-audio": "prepare-audio",
              "riff-container": "prepare-audio", "elf": "identify-format", "opaque": "identify-format",
              "windows-header-pending": "identify-format"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value, low, high):
    return type(value) is int and low <= value <= high


def digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def safe_path(path):
    return (isinstance(path, str) and 0 < len(path.encode()) <= 4096 and "\\" not in path
            and "\0" not in path and all(part not in ("", ".", "..") for part in path.split("/")))


def identity(facts):
    h = hashlib.sha256()
    for fact in facts:
        data = fact.encode()
        h.update(struct.pack(">Q", len(data)))
        h.update(data)
    return h.hexdigest()


def read_json(path, limit=2_097_152):
    with open(path, "rb") as source:
        data = source.read(limit + 1)
    require(len(data) <= limit, "metadata size limit")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=unique), data


def bounded_blob(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and 0 <= info.st_size <= limit, "cached output size/type")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(limit + 1)
        require(len(data) == info.st_size, "cached output changed")
        return data
    finally:
        os.close(fd)


def validate(work, index, index_bytes, owner):
    require(isinstance(work, dict) and isinstance(index, dict), "metadata object type")
    require(set(work) == {"version", "owner", "upload", "indexSHA256", "sourceSHA256", "task", "path", "bytes", "sha256", "parts"}, "work fields")
    require(integer(work["version"], 1, 1) and integer(work["owner"], 1, (1 << 63) - 1) and work["owner"] == owner, "work owner/version")
    require(work["owner"] == index["owner"] and work["upload"] == index["upload"]
            and isinstance(work["upload"], str) and re.fullmatch("[0-9a-f]{32}", work["upload"]), "upload binding")
    require(integer(index["version"], 1, 1) and integer(index["owner"], 1, (1 << 63) - 1)
            and sha(index_bytes) == work["indexSHA256"], "index binding")
    files = index["files"]
    require(isinstance(files, list) and 0 < len(files) <= 2048, "file bound")
    require(all(isinstance(f, dict) and integer(f.get("index"), 0, (1 << 32) - 1)
                and safe_path(f.get("path")) for f in files), "file entry type")
    require(len({f["index"] for f in files}) == len(files), "duplicate file index")
    require(len({f["path"].lower() for f in files}) == len(files), "duplicate source path")
    facts = ["jsnow-bake-source-v1"]
    for file in sorted(files, key=lambda f: f["path"].encode()):
        require(safe_path(file["path"]) and integer(file["size"], 0, (1 << 63) - 1) and digest(file["sha256"]), "original file facts")
        facts.extend([file["path"], str(file["size"]), file["sha256"]])
    require(identity(facts) == work["sourceSHA256"], "source identity")
    task = work["task"]
    require(isinstance(task, dict) and set(task) == {"file", "format", "operation", "cacheKey"}
            and integer(task["file"], 0, (1 << 32) - 1), "task fields")
    require(isinstance(task["format"], str) and task["format"] in OPERATIONS
            and task["operation"] == OPERATIONS[task["format"]], "operation")
    matched = [file for file in files if file["index"] == task["file"]]
    require(len(matched) == 1, "original file identity")
    file = matched[0]
    require(integer(work["bytes"], 0, (1 << 63) - 1)
            and (work["path"], work["bytes"], work["sha256"]) == (file["path"], file["size"], file["sha256"]), "work original binding")
    key = identity([PIPELINE, TARGET, work["sourceSHA256"], work["path"], work["sha256"], task["format"], task["operation"]])
    require(key == task["cacheKey"], "recipe/target/content identity")
    if "bakeRequest" in index:
        request = index["bakeRequest"]
        require(integer(request["version"], 1, 1) and request["pipeline"] == PIPELINE and request["target"] == TARGET
                and request["sourceSHA256"] == work["sourceSHA256"], "published bake request")
        require(task in request["tasks"], "unpublished task")
    require(isinstance(work["parts"], list) and len(work["parts"]) == len(file["parts"]), "incomplete input parts")
    position = 0
    seen = set()
    for part, expected in zip(work["parts"], file["parts"]):
        require(isinstance(part, dict) and isinstance(expected, dict) and integer(part.get("offset"), 0, (1 << 63) - 1), "part entry type")
        require((part["offset"], part["size"], part["sha256"]) == (expected["offset"], expected["size"], expected["sha256"])
                and part["offset"] == position and integer(part["size"], 1, 512 * 1_048_576), "part binding")
        message = part["message"]
        require(integer(message, 1, (1 << 51) - 1) and message % 1_048_576 == 0 and message not in seen, "part acknowledgement")
        seen.add(message)
        position += part["size"]
    require(position == work["bytes"] and (work["bytes"] == 0) == (task["format"] == "empty"), "input coverage")


def source_snapshot(root, work):
    require(work["bytes"] <= 64 * 1_048_576, "texture input exceeds current worker bound")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        components = work["path"].split("/")
        for i, part in enumerate(components):
            child = os.open(part, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                            | (os.O_DIRECTORY if i < len(components) - 1 else 0), dir_fd=fd)
            os.close(fd)
            fd = child
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size == work["bytes"], "original file changed")
        chunks = []
        remaining = before.st_size
        while remaining:
            data = os.read(fd, min(remaining, 65536))
            require(bool(data), "short original read")
            chunks.append(data)
            remaining -= len(data)
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "original changed during read")
        data = b"".join(chunks)
        require(sha(data) == work["sha256"], "original checksum")
        return data
    finally:
        os.close(fd)


def astc_valid(data, width, height):
    require(len(data) == 16 + ((width + 3) // 4) * ((height + 3) // 4) * 16
            and data[:7] == b"\x13\xab\xa1\x5c\x04\x04\x01"
            and int.from_bytes(data[7:10], "little") == width
            and int.from_bytes(data[10:13], "little") == height
            and int.from_bytes(data[13:16], "little") == 1, "ASTC output contract")


def bake(work, index, index_bytes, source_root, cache_root, tool, owner, dds_decoder=None, shader_tool=None):
    validate(work, index, index_bytes, owner)
    base = {"version": 1, "owner": owner, "upload": work["upload"], "indexSHA256": work["indexSHA256"],
            "taskCacheKey": work["task"]["cacheKey"], "wholeGamePrepared": False, "canPlay": False}
    return _prepare_input(work, source_root, cache_root, tool, owner, base, dds_decoder, shader_tool)


def _prepare_input(work, source_root, cache_root, tool, owner, base, dds_decoder, shader_tool):
    """Internal recipe dispatch after remote validation or checked derivation.

    Archive children are derived local inputs, never fabricated Telegram parts.
    The public bake() entry retains the full acknowledged-input validation.
    """
    if work["task"]["format"] == "rage-rpf7":
        from rpf_archive import bake_archive
        result = bake_archive(work, source_root, cache_root, owner, base)
        if "artifact" in result:
            result["candidates"] = _prepare_archive_inputs(work, result, cache_root, tool, owner, base,
                                                          dds_decoder, shader_tool)
        return result
    if work["task"]["format"] == "directx-shader-container" and shader_tool is not None:
        from shader_baker import bake_shader
        return bake_shader(work, source_root, cache_root, shader_tool, owner, base)
    if work["task"]["format"] == "dds-texture" and dds_decoder is not None:
        return bake_dds(work, source_root, cache_root, tool, dds_decoder, owner, base)
    if work["task"]["format"] not in ("empty", "png"):
        return dict(base, status="requires-format-or-game-recipe", operation=work["task"]["operation"])
    if work["task"]["format"] == "empty":
        require(work["sha256"] == sha(b""), "empty checksum")
        return dict(base, status="empty-input-verified", reused=True)
    tool = Path(tool).resolve(strict=True)
    tool_sha = sha(tool.read_bytes())
    recipe_key = identity([RECIPE, tool_sha, work["task"]["cacheKey"]])
    cache = Path(cache_root) / str(owner) / recipe_key
    require(not Path(cache_root).is_symlink() and not cache.parent.is_symlink() and not cache.is_symlink(), "cache directory symlink")
    marker = cache / "artifact.json"
    if marker.is_file() and not marker.is_symlink():
        try:
            record, _ = read_json(marker, 65_536)
            require(record["owner"] == owner and record["recipe"] == RECIPE and record["toolSHA256"] == tool_sha
                    and record["taskCacheKey"] == work["task"]["cacheKey"] and record["sourceSHA256"] == work["sha256"]
                    and integer(record["width"], 1, 4096) and integer(record["height"], 1, 4096)
                    and len(record["outputs"]) == 2, "cached binding")
            for output, expected_profile in zip(record["outputs"], ("linear", "srgb")):
                require(output["path"] == expected_profile + ".astc", "cached path")
                path = cache / output["path"]
                require(not path.is_symlink(), "cached symlink")
                data = bounded_blob(path, 16_777_232)
                require(len(data) == output["bytes"] and sha(data) == output["sha256"], "cached output checksum")
                astc_valid(data, record["width"], record["height"])
            return dict(base, status="texture-candidates-prepared", reused=True, artifact=str(marker))
        except (OSError, ValueError, KeyError, TypeError):
            pass  # Preserve the bad cache directory; rebuild into a fresh stage.
    data = source_snapshot(source_root, work)
    require(len(data) >= 33 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR", "PNG input contract")
    width, height = struct.unpack(">II", data[16:24])
    require(0 < width <= 4096 and 0 < height <= 4096, "texture dimensions exceed current worker bound")
    parent = cache.parent
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="stage-", dir=parent) as temporary:
        stage = Path(temporary)
        source = stage / "source.png"
        source.write_bytes(data)
        outputs = []
        for profile, mode in [("linear", "-cl"), ("srgb", "-cs")]:
            output = stage / (profile + ".astc")
            command = [str(tool), mode, str(source), str(output), "4x4", "-thorough", "-j", "1"]
            process = subprocess.run(command, capture_output=True, text=True, timeout=120, check=True)
            (stage / (profile + ".stdout")).write_text(process.stdout)
            (stage / (profile + ".stderr")).write_text(process.stderr)
            encoded = output.read_bytes()
            astc_valid(encoded, width, height)
            outputs.append({"path": output.name, "profile": profile, "bytes": len(encoded), "sha256": sha(encoded)})
        source.unlink()
        record = {"version": 1, "owner": owner, "recipe": RECIPE, "toolSHA256": tool_sha,
                  "taskCacheKey": work["task"]["cacheKey"], "sourceSHA256": work["sha256"],
                  "width": width, "height": height, "outputs": outputs,
                  "materialProfileBindingQualified": False, "wholeGamePrepared": False}
        (stage / "artifact.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
        if cache.exists():
            preserved = cache.with_name(cache.name + ".invalid-" + uuid.uuid4().hex)
            cache.rename(preserved)
        stage.rename(cache)
    return dict(base, status="texture-candidates-prepared", reused=False, artifact=str(marker))


def _prepare_archive_inputs(parent, result, cache_root, tool, owner, base, dds_decoder, shader_tool):
    """Automatically feed verified archive bytes into existing asset recipes."""
    from rpf_archive import MAX_INDEX
    root = Path(result["artifact"]).parent
    index, _ = read_json(root / "index.json", MAX_INDEX)
    require(index["sourceSHA256"] == parent["sha256"] and index["wholeGamePrepared"] is False
            and index["canPlay"] is False and isinstance(index["inputs"], list), "derived archive binding")
    candidates = []
    prepared_count = 0
    for item in index["inputs"]:
        require(isinstance(item, dict) and integer(item["entry"], 1, 65_535), "derived archive entry")
        texture = None
        if "textureIndex" in item:
            require(integer(item["textureIndex"], 0, 4095) and item["format"] == "dds-texture"
                    and item["path"] == f"textures/{item['entry']:06d}-{item['textureIndex']:04d}.dds"
                    and safe_path(item["textureName"]) and "/" not in item["textureName"]
                    and integer(item["textureNameHash"], 0, (1 << 32) - 1)
                    and digest(item["resourceSHA256"]), "derived resource texture contract")
            texture = {"index": item["textureIndex"], "name": item["textureName"],
                       "nameHash": item["textureNameHash"], "resourceSHA256": item["resourceSHA256"]}
        else:
            require(item["path"] == f"files/{item['entry']:06d}.bin", "derived binary path")
        require(integer(item["bytes"], 0, 64 * 1_048_576) and digest(item["sha256"])
                and safe_path(item["originalPath"]), "derived archive input contract")
        format_ = item["format"]
        require(format_ in ("png", "dds-texture", "directx-shader-container", "rage-rpf7", "opaque"),
                "derived archive input format")
        key = identity(["jsnow-archive-derived-input-v1", parent["task"]["cacheKey"],
                        parent["sha256"], str(item["entry"]), item["originalPath"], item["sha256"], format_])
        if texture is not None:
            key = identity(["jsnow-resource-texture-input-v1", key, str(texture["index"]),
                            texture["name"], str(texture["nameHash"]), texture["resourceSHA256"]])
        derived_from = {"archiveSHA256": parent["sha256"], "archiveTaskCacheKey": parent["task"]["cacheKey"],
                        "entry": item["entry"], "path": item["originalPath"], "sha256": item["sha256"]}
        if texture is not None:
            derived_from["texture"] = texture
        child_base = dict(base, taskCacheKey=key, derivedFrom=derived_from)
        if format_ not in ("png", "dds-texture", "directx-shader-container"):
            candidates.append(dict(child_base, status="requires-format-or-game-recipe", reason="archive-child-format-recipe"))
            continue
        if prepared_count >= 32:
            candidates.append(dict(child_base, status="requires-format-or-game-recipe", reason="archive-candidate-job-bound"))
            continue
        prepared_count += 1
        work = {"path": item["path"], "bytes": item["bytes"], "sha256": item["sha256"],
                "task": {"format": format_, "operation": OPERATIONS[format_], "cacheKey": key}}
        # Each recipe rechecks the extracted source bytes or its content-bound
        # cached outputs. This cannot turn the child into a remote acknowledgement.
        try:
            candidates.append(_prepare_input(work, root, cache_root, tool, owner, child_base, dds_decoder, shader_tool))
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
            candidates.append(dict(child_base, status="derived-input-rejected", reason=type(error).__name__))
    return candidates


def bake_dds(work, source_root, cache_root, tool, decoder, owner, base):
    tool, decoder = Path(tool).resolve(strict=True), Path(decoder).resolve(strict=True)
    tool_sha, decoder_sha = sha(tool.read_bytes()), sha(decoder.read_bytes())
    key = identity([dds_texture.RECIPE, tool_sha, decoder_sha, work["task"]["cacheKey"]])
    cache = Path(cache_root) / str(owner) / key
    require(not Path(cache_root).is_symlink() and not cache.parent.is_symlink() and not cache.is_symlink(), "cache directory symlink")
    marker = cache / "artifact.json"
    if marker.is_file() and not marker.is_symlink():
        try:
            record, _ = read_json(marker, 65_536)
            require(integer(record["version"], 1, 1) and integer(record["owner"], 1, (1 << 63) - 1) and record["owner"] == owner
                    and record["recipe"] == dds_texture.RECIPE and record["toolSHA256"] == tool_sha
                    and record["decoderSHA256"] == decoder_sha and record["taskCacheKey"] == work["task"]["cacheKey"]
                    and record["sourceSHA256"] == work["sha256"] and record["wholeGamePrepared"] is False
                    and record["materialProfileBindingQualified"] is False, "cached DDS binding")
            info = record["dds"]
            require(integer(info["width"], 1, 4096) and integer(info["height"], 1, 4096)
                    and integer(info["mipCount"], 1, max(info["width"], info["height"]).bit_length())
                    and info["format"] in ("BC1", "BC2", "BC3", "BC7")
                    and info["declaredColorSpace"] in ("unspecified", "linear", "srgb")
                    and info["alphaMode"] in ("unspecified", "straight", "premultiplied", "opaque", "custom")
                    and len(info["levels"]) == info["mipCount"]
                    and len(record["outputs"]) == info["mipCount"] * 2, "cached DDS dimensions/mips")
            offset = 148 if info["declaredColorSpace"] != "unspecified" else 128
            for level, meta in enumerate(info["levels"]):
                w, h = max(1, info["width"] >> level), max(1, info["height"] >> level)
                size = ((w + 3) // 4) * ((h + 3) // 4) * (8 if info["format"] == "BC1" else 16)
                require(isinstance(meta, dict) and all(type(v) is int for v in meta.values())
                        and meta == {"level": level, "width": w, "height": h, "offset": offset, "bytes": size}, "cached DDS source level")
                offset += size
                for i, profile in enumerate(("linear", "srgb")):
                    output = record["outputs"][level * 2 + i]
                    name = f"mip-{level:03d}-{profile}.astc"
                    require(output["path"] == name and output["profile"] == profile
                            and integer(output["level"], level, level) and integer(output["width"], w, w) and integer(output["height"], h, h)
                            and digest(output["decodedRGBASHA256"]), "cached DDS output contract")
                    encoded = bounded_blob(cache / name, 16_777_232)
                    require(integer(output["bytes"], 1, 16_777_232) and len(encoded) == output["bytes"]
                            and sha(encoded) == output["sha256"], "cached DDS output checksum")
                    astc_valid(encoded, w, h)
            require(offset == work["bytes"], "cached DDS byte coverage")
            return dict(base, status="texture-candidates-prepared", reused=True, artifact=str(marker))
        except (OSError, ValueError, KeyError, TypeError):
            pass
    data = source_snapshot(source_root, work)
    try:
        info = dds_texture.parse(data)
    except dds_texture.UnsupportedDDS as error:
        return dict(base, status="requires-format-or-game-recipe", operation=work["task"]["operation"], reason=str(error))
    cache.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + 120
    with tempfile.TemporaryDirectory(prefix="stage-", dir=cache.parent) as temporary:
        stage = Path(temporary); outputs = []
        def run(command, label):
            remaining = deadline - time.monotonic()
            require(remaining > 0, "DDS preparation deadline")
            proc = subprocess.run(command, capture_output=True, text=True, timeout=remaining, check=True)
            (stage / (label + ".stdout")).write_text(proc.stdout)
            (stage / (label + ".stderr")).write_text(proc.stderr)
        for meta in info["levels"]:
            level, w, h = meta["level"], meta["width"], meta["height"]
            blocks, raw, png = stage / "source.blocks", stage / "source.rgba", stage / "source.png"
            blocks.write_bytes(data[meta["offset"]:meta["offset"] + meta["bytes"]])
            run([str(decoder), info["format"], str(w), str(h), str(blocks), str(raw)], f"mip-{level:03d}-decode")
            rgba = bounded_blob(raw, 4096 * 4096 * 4)
            png.write_bytes(dds_texture.rgba_png(rgba, w, h))
            for profile, mode in (("linear", "-cl"), ("srgb", "-cs")):
                output = stage / f"mip-{level:03d}-{profile}.astc"
                run([str(tool), mode, str(png), str(output), "4x4", "-thorough", "-j", "1"], output.stem)
                encoded = bounded_blob(output, 16_777_232); astc_valid(encoded, w, h)
                outputs.append({"level": level, "width": w, "height": h, "profile": profile,
                                "path": output.name, "bytes": len(encoded), "sha256": sha(encoded),
                                "decodedRGBASHA256": sha(rgba)})
            blocks.unlink(); raw.unlink(); png.unlink()
        record = {"version": 1, "owner": owner, "recipe": dds_texture.RECIPE, "toolSHA256": tool_sha,
                  "decoderSHA256": decoder_sha, "taskCacheKey": work["task"]["cacheKey"],
                  "sourceSHA256": work["sha256"], "dds": info, "outputs": outputs,
                  "materialProfileBindingQualified": False, "wholeGamePrepared": False}
        (stage / "artifact.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
        if cache.exists(): cache.rename(cache.with_name(cache.name + ".invalid-" + uuid.uuid4().hex))
        stage.rename(cache)
    return dict(base, status="texture-candidates-prepared", reused=False, artifact=str(marker))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inbox", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--tool", type=Path, required=True)
    parser.add_argument("--dds-decoder", type=Path, help="Pinned Mac BC decoder for supported DDS textures")
    parser.add_argument("--shader-tool", type=Path, help="Offline Mac DXBC-to-iOS Metal candidate compiler")
    parser.add_argument("--owner", type=int, required=True)
    parser.add_argument("--watch", action="store_true", help="Process newly arriving acknowledged work files")
    parser.add_argument("--poll-seconds", type=float, default=2)
    args = parser.parse_args()
    require(0.1 <= args.poll_seconds <= 60, "poll interval")
    seen = {}
    while True:
        index, raw = read_json(args.index)
        results = []
        paths = sorted(args.inbox.glob("*.json"))
        require(len(paths) <= 2048, "inbox job bound")
        for path in paths:
            try:
                work, work_bytes = read_json(path)
                stamp = sha(raw + work_bytes)
                if args.watch and seen.get(path.name) == stamp:
                    continue
                result = bake(work, index, raw, args.source, args.cache, args.tool, args.owner, args.dds_decoder, args.shader_tool)
                seen[path.name] = stamp
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                if not args.watch:
                    raise
                # One rejected/incomplete job must not prevent other files
                # from preparing. Errors remain visible and retry next poll.
                result = {"status": "bake-job-rejected", "input": path.name,
                          "reason": type(error).__name__, "wholeGamePrepared": False, "canPlay": False}
            results.append(result)
        if results or not args.watch:
            print(json.dumps({"results": results, "wholeGamePrepared": False, "phoneUsed": False}, indent=2), flush=True)
        if not args.watch:
            break
        time.sleep(args.poll_seconds)


if __name__ == "__main__":
    main()
