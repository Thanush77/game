# SPDX-License-Identifier: GPL-3.0-or-later
"""Read original RPF7 inputs for offline baking; never modify game archives.

Independent implementation of the file layout documented by CodeWalker's
RpfFile.cs (reference blob bed44c61f5cc160b4f6b3802b85f180c0a1efa99).
Plain directories/binaries and bounded compressed resource envelopes are
supported. NG requires explicit, verified research material from rpf_ng;
no keys or external reference data are embedded. Resource interpretation is
separate. An extracted input is not a prepared or playable game.
"""
from contextlib import contextmanager
from dataclasses import dataclass, asdict, replace
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import tempfile
import time
import uuid
import zlib

RECIPE = "rpf7-index-binary-resource-inputs-v2"
MAGIC = b"7FPR"
OPEN = 0x4E45504F
AES = 0x0FFFFFF9
NG = 0x0FEFFFFF
MAX_ENTRIES = 65_536
MAX_NAMES = 1_048_576
MAX_INDEX = 32 * 1_048_576
MAX_INPUT = 8 * 1024 ** 3
MAX_PAYLOAD = 64 * 1_048_576
MAX_OUTPUT = 128 * 1_048_576


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def uint(value, maximum):
    return type(value) is int and 0 <= value <= maximum


class UnsupportedRPF(ValueError):
    def __init__(self, reason, facts=None):
        super().__init__(reason)
        self.facts = facts or {}


@dataclass(frozen=True)
class Entry:
    index: int
    name: str
    kind: str
    path: str = ""
    offset: int = 0
    stored_bytes: int = 0
    output_bytes: int = 0
    compressed: bool = False
    encrypted: bool = False
    child_index: int = 0
    child_count: int = 0
    system_flags: int = 0
    graphics_flags: int = 0


@dataclass(frozen=True)
class Resource:
    entry: Entry
    body: bytes

    @property
    def version(self):
        return ((self.entry.system_flags >> 28) << 4) | (self.entry.graphics_flags >> 28)

    @property
    def system_bytes(self):
        return page_bytes(self.entry.system_flags)

    @property
    def graphics_bytes(self):
        return page_bytes(self.entry.graphics_flags)

    def rsc7(self):
        # Derived standalone envelope. The original retail 16-byte prefix is
        # opaque/scrambled; its bytes are never overwritten or called RSC7.
        return struct.pack("<4sIII", b"RSC7", self.version, self.entry.system_flags,
                           self.entry.graphics_flags) + self.body


def page_bytes(flags):
    # Resource page counts have sizes 1,2,4,...,256 times a shifted 512-byte base.
    count = sum(((flags >> bit) & mask) * weight for bit, mask, weight in (
        (27, 1, 1), (26, 1, 2), (25, 1, 4), (24, 1, 8),
        (17, 127, 16), (11, 63, 32), (7, 15, 64), (5, 3, 128), (4, 1, 256)))
    return (512 << (flags & 15)) * count


class Archive:
    """Metadata and payload reads are range-bound and made in at most 64 KiB calls."""
    def __init__(self, read_at, size, *, ng_material=None, name=None):
        require(uint(size, MAX_INPUT), "rpf7-file-size-bound")
        self.size, self.read_at = size, read_at
        self.bytes_read = self.read_calls = 0
        self.entries = ()
        self.encoding = None
        self.metadata_bytes = 0
        self.ng_material, self.name = ng_material, name
        if ng_material is not None:
            from rpf_ng import NGMaterial
            require(isinstance(ng_material, NGMaterial), "rpf7-ng-material-type")

    def read(self, offset, count):
        require(uint(offset, self.size) and uint(count, min(MAX_PAYLOAD, self.size - offset)), "rpf7-read-range")
        chunks = []
        while count:
            length = min(count, 65_536)
            data = self.read_at(offset, length)
            require(isinstance(data, bytes) and len(data) == length, "rpf7-short-read")
            self.bytes_read += length
            self.read_calls += 1
            chunks.append(data)
            offset += length
            count -= length
        return b"".join(chunks)

    def inspect(self):
        self.entries = ()
        require(self.size >= 16, "rpf7-short-header")
        header = self.read(0, 16)
        require(header[:4] == MAGIC, "rpf7-signature")
        count, names_size, encoding = struct.unpack_from("<III", header, 4)
        require(1 <= count <= MAX_ENTRIES and 1 <= names_size <= MAX_NAMES, "rpf7-metadata-bound")
        end = 16 + count * 16 + names_size
        require(end <= self.size, "rpf7-truncated-tables")
        self.encoding, self.metadata_bytes = encoding, end
        if encoding not in (0, OPEN) and not (encoding == NG and self.ng_material is not None):
            name = {AES: "aes", NG: "ng"}.get(encoding, "unknown")
            raise UnsupportedRPF("rpf7-directory-" + name,
                                 {"entries": count, "namesBytes": names_size, "encoding": encoding})
        table = self.read(16, count * 16)
        names = self.read(16 + count * 16, names_size)
        if encoding == NG:
            from rpf_ng import NGMaterial
            require(isinstance(self.ng_material, NGMaterial), "rpf7-ng-material-type")
            table = self.ng_material.decrypt(table, self.name, self.size)
            names = self.ng_material.decrypt(names, self.name, self.size)
        entries = []
        for index in range(count):
            raw = table[index * 16:(index + 1) * 16]
            first, second, third, fourth = struct.unpack("<IIII", raw)
            directory = second == 0x7FFFFF00
            resource = not directory and bool(second & 0x80000000)
            name_offset = first if directory else first & 0xFFFF
            require(name_offset < len(names), "rpf7-name-offset")
            zero = names.find(b"\0", name_offset, min(len(names), name_offset + 256))
            require(zero >= 0, "rpf7-name-termination-or-length")
            name = names[name_offset:zero].decode("utf-8", errors="strict")
            require((index == 0 or bool(name)) and name not in (".", "..")
                    and not any(c in name for c in "/\\:")
                    and all(ord(c) >= 32 and ord(c) != 127 for c in name), "rpf7-unsafe-name")
            if directory:
                require(third <= count and fourth <= count - third, "rpf7-directory-range")
                entry = Entry(index, name, "directory", child_index=third, child_count=fourth)
            else:
                packed = int.from_bytes(raw[:8], "little")
                stored = (packed >> 16) & 0xFFFFFF
                sector = (packed >> 40) & (0x7FFFFF if resource else 0xFFFFFF)
                offset = sector * 512
                if resource:
                    output = page_bytes(third) + page_bytes(fourth)
                    if stored == 0xFFFFFF:
                        require(offset >= end and offset + 16 <= self.size, "rpf7-extended-resource-header")
                        extended = self.read(offset, 16)
                        stored = int.from_bytes(bytes(extended[i] for i in (7, 14, 5, 2)), "little")
                    elif not stored:
                        stored = output
                    entry = Entry(index, name, "resource", offset=offset,
                                  stored_bytes=stored, output_bytes=output,
                                  system_flags=third, graphics_flags=fourth)
                else:
                    require(fourth in (0, 1), "rpf7-binary-encryption-flag")
                    entry = Entry(index, name, "binary", offset=offset,
                                  stored_bytes=stored or third, output_bytes=third,
                                  compressed=bool(stored), encrypted=bool(fourth))
                require(entry.offset <= self.size and entry.stored_bytes <= self.size - entry.offset,
                        "rpf7-payload-range")
                require(not entry.stored_bytes or entry.offset >= end, "rpf7-payload-overlaps-metadata")
            entries.append(entry)
        require(entries[0].kind == "directory", "rpf7-root-kind")
        visited, paths = {0}, set()
        pending = [(0, "", 0)]
        while pending:
            number, prefix, depth = pending.pop()
            parent = entries[number]
            for child in range(parent.child_index, parent.child_index + parent.child_count):
                require(child not in visited, "rpf7-cyclic-or-shared-entry")
                visited.add(child)
                entry = entries[child]
                path = (prefix + "/" if prefix else "") + entry.name
                require(len(path.encode()) <= 4096 and path.casefold() not in paths, "rpf7-path-bound-or-duplicate")
                paths.add(path.casefold())
                entries[child] = replace(entry, path=path)
                if entry.kind == "directory":
                    require(depth < 31, "rpf7-directory-depth")
                    pending.append((child, path, depth + 1))
        require(len(visited) == count, "rpf7-unreachable-entry")
        self.entries = tuple(entries)
        return self

    def binary(self, entry, limit=MAX_PAYLOAD):
        require(isinstance(entry, Entry) and uint(entry.index, len(self.entries) - 1)
                and self.entries[entry.index] == entry, "rpf7-entry-binding")
        require(uint(limit, MAX_PAYLOAD), "rpf7-output-bound")
        if entry.kind != "binary":
            raise UnsupportedRPF("rpf7-resource-or-directory-recipe")
        if entry.encrypted and (self.ng_material is None or self.encoding not in (0, OPEN, NG)):
            raise UnsupportedRPF("rpf7-encrypted-binary")
        if entry.output_bytes > limit or entry.stored_bytes > MAX_PAYLOAD:
            raise UnsupportedRPF("rpf7-binary-size-bound")
        if not entry.compressed:
            if not entry.encrypted:
                return self.read(entry.offset, entry.stored_bytes)
            return b"".join(self.ng_material.decrypt(self.read(entry.offset + i, min(65_536, entry.stored_bytes - i)),
                                                     entry.name, entry.output_bytes)
                            for i in range(0, entry.stored_bytes, 65_536))
        transform = (lambda block: self.ng_material.decrypt(block, entry.name, entry.output_bytes)) if entry.encrypted else None
        return self._inflate(entry.offset, entry.stored_bytes, entry.output_bytes, transform)

    def resource(self, entry, limit=MAX_PAYLOAD):
        require(isinstance(entry, Entry) and uint(entry.index, len(self.entries) - 1)
                and self.entries[entry.index] == entry, "rpf7-entry-binding")
        require(uint(limit, MAX_PAYLOAD), "rpf7-output-bound")
        if entry.kind != "resource":
            raise UnsupportedRPF("rpf7-not-resource")
        # Script encryption is a different recipe; never treat cipher bytes
        # or a decompression failure as a successful raw resource.
        if entry.name.lower().endswith(".ysc"):
            raise UnsupportedRPF("rpf7-script-resource")
        if not 0 < entry.output_bytes <= limit or entry.stored_bytes > MAX_PAYLOAD:
            raise UnsupportedRPF("rpf7-resource-size-bound")
        require(entry.stored_bytes > 16, "rpf7-resource-header-or-stream-truncated")
        body = self._inflate(entry.offset + 16, entry.stored_bytes - 16, entry.output_bytes)
        return Resource(entry, body)

    def _inflate(self, offset, stored_bytes, output_bytes, transform=None):
        decoder = zlib.decompressobj(-15)
        pieces, remaining, written = [], stored_bytes, 0
        while remaining:
            length = min(remaining, 65_536)
            block = self.read(offset, length)
            if transform is not None:
                block = transform(block)
            # One byte over the declared size detects a decompression bomb
            # without allocating its advertised or actual expansion.
            try:
                part = decoder.decompress(block, output_bytes - written + 1)
            except zlib.error as error:
                raise ValueError("rpf7-deflate-invalid") from error
            pieces.append(part)
            written += len(part)
            require(written <= output_bytes and not decoder.unconsumed_tail,
                    "rpf7-deflate-output-size")
            require(not decoder.unused_data, "rpf7-deflate-trailing-data")
            remaining -= length
            offset += length
            require(not decoder.eof or remaining == 0, "rpf7-deflate-early-end")
        require(decoder.eof and written == output_bytes, "rpf7-deflate-truncated-or-wrong-size")
        return b"".join(pieces)


def signature(data):
    for prefix, name in ((MAGIC, "rage-rpf7"), (b"DDS ", "dds-texture"),
                         (b"DXBC", "directx-shader-container"),
                         (b"\x89PNG\r\n\x1a\n", "png")):
        if data.startswith(prefix):
            return name
    return "opaque"


def stat_identity(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


@contextmanager
def verified_source(root, work):
    """Hash the acknowledged original in bounded memory, then retain its open FD."""
    require(uint(work["bytes"], MAX_INPUT), "rpf7-source-size-bound")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    deadline = time.monotonic() + 120
    try:
        components = work["path"].split("/")  # Parent worker has validated the path.
        for i, part in enumerate(components):
            child = os.open(part, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                            | (os.O_DIRECTORY if i < len(components) - 1 else 0), dir_fd=fd)
            os.close(fd)
            fd = child
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size == work["bytes"], "rpf7-original-type-or-size")
        h, left = hashlib.sha256(), before.st_size
        while left:
            require(time.monotonic() <= deadline, "rpf7-source-deadline")
            block = os.read(fd, min(left, 65_536))
            require(bool(block), "rpf7-original-short-read")
            h.update(block)
            left -= len(block)
        require(h.hexdigest() == work["sha256"], "rpf7-original-checksum")
        require(stat_identity(os.fstat(fd)) == stat_identity(before), "rpf7-original-changed")
        def read_at(offset, count):
            require(time.monotonic() <= deadline, "rpf7-source-deadline")
            return os.pread(fd, count, offset)
        try:
            yield read_at
        finally:
            require(stat_identity(os.fstat(fd)) == stat_identity(before), "rpf7-original-changed")
    finally:
        os.close(fd)


def bake_archive(work, source_root, cache_root, owner, base):
    from auto_baker import sha, identity, read_json, bounded_blob, digest, integer
    import rpf_texture
    reader_sha = sha(Path(__file__).read_bytes())
    texture_reader_sha = sha(Path(rpf_texture.__file__).read_bytes())
    key = identity([RECIPE, reader_sha, texture_reader_sha, work["task"]["cacheKey"]])
    cache = Path(cache_root) / str(owner) / key
    require(not Path(cache_root).is_symlink() and not cache.parent.is_symlink()
            and not cache.is_symlink(), "rpf7-cache-symlink")
    marker = cache / "artifact.json"
    if marker.is_file() and not marker.is_symlink():
        try:
            record, _ = read_json(marker, MAX_INDEX)
            require(type(record["version"]) is int and record["version"] == 1
                    and type(record["owner"]) is int and record["owner"] == owner
                    and record["recipe"] == RECIPE and record["readerSHA256"] == reader_sha
                    and record["textureReaderSHA256"] == texture_reader_sha
                    and record["taskCacheKey"] == work["task"]["cacheKey"]
                    and record["sourceSHA256"] == work["sha256"]
                    and record["wholeGamePrepared"] is False and record["canPlay"] is False,
                    "rpf7-cache-binding")
            outputs = record["outputs"]
            require(isinstance(outputs, list) and 1 <= len(outputs) <= MAX_ENTRIES, "rpf7-cache-output-count")
            total = 0
            for i, output in enumerate(outputs):
                name = output["path"]
                require((i == 0 and name == "index.json") or
                        (i > 0 and isinstance(name, str) and
                         ((len(name) == 16 and name.startswith("files/") and name.endswith(".bin") and name[6:12].isdigit())
                          or (len(name) == 24 and name.startswith("textures/") and name.endswith(".dds")
                              and name[9:15].isdigit() and name[15] == "-" and name[16:20].isdigit()))),
                        "rpf7-cache-output-path")
                require(integer(output["bytes"], 0, MAX_INDEX if i == 0 else MAX_PAYLOAD)
                        and digest(output["sha256"]), "rpf7-cache-output-metadata")
                require(not (cache / name).parent.is_symlink(), "rpf7-cache-parent-symlink")
                data = bounded_blob(cache / name, MAX_INDEX if i == 0 else MAX_PAYLOAD)
                require(len(data) == output["bytes"] and sha(data) == output["sha256"], "rpf7-cache-output-hash")
                total += len(data)
            require(total <= MAX_OUTPUT + MAX_INDEX
                    and len({o["path"] for o in outputs}) == len(outputs), "rpf7-cache-total-or-duplicate")
            return dict(base, status="archive-inputs-prepared", reused=True, artifact=str(marker),
                        extractedInputs=len(outputs) - 1)
        except (ValueError, OSError, KeyError, TypeError):
            pass  # A damaged cache is retained when a verified rebuild succeeds.
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="archive-stage-", dir=cache.parent) as temporary:
        stage = Path(temporary)
        (stage / "files").mkdir()
        (stage / "textures").mkdir()
        outputs, indexed, extracted, requirements, total = [], [], [], [], 0
        try:
            with verified_source(source_root, work) as read_at:
                archive = Archive(read_at, work["bytes"]).inspect()
                for entry in archive.entries:
                    indexed.append(asdict(entry))
                    if entry.kind == "directory":
                        continue
                    try:
                        if entry.kind == "resource" and entry.name.lower().endswith(".ytd"):
                            resource = archive.resource(entry)
                            resource_sha = sha(resource.body)
                            for number, texture in enumerate(rpf_texture.textures(resource)):
                                payload = texture.dds()
                                if len(payload) > MAX_OUTPUT - total or len(outputs) >= MAX_ENTRIES - 1:
                                    requirements.append({"entry": entry.index, "path": entry.path,
                                                         "textureIndex": number, "reason": "rpf7-extracted-texture-bound"})
                                    continue
                                name = f"textures/{entry.index:06d}-{number:04d}.dds"
                                (stage / name).write_bytes(payload)
                                item = {"path": name, "bytes": len(payload), "sha256": sha(payload)}
                                total += len(payload)
                                outputs.append(item)
                                extracted.append(dict(item, entry=entry.index, originalPath=entry.path, format="dds-texture",
                                                      textureIndex=number, textureName=texture.name,
                                                      textureNameHash=texture.name_hash, resourceSHA256=resource_sha))
                            requirements.append({"entry": entry.index, "path": entry.path,
                                                 "reason": "rpf7-ytd-material-binding"})
                            continue
                        if len(outputs) >= MAX_ENTRIES - 1:
                            raise UnsupportedRPF("rpf7-extracted-input-count-bound")
                        payload = archive.binary(entry, min(MAX_PAYLOAD, MAX_OUTPUT - total))
                    except UnsupportedRPF as error:
                        requirements.append({"entry": entry.index, "path": entry.path, "reason": str(error)})
                        continue
                    name = f"files/{entry.index:06d}.bin"
                    (stage / name).write_bytes(payload)
                    item = {"path": name, "bytes": len(payload), "sha256": sha(payload)}
                    total += len(payload)
                    outputs.append(item)
                    extracted.append(dict(item, entry=entry.index, originalPath=entry.path, format=signature(payload)))
                    if signature(payload) == "rage-rpf7":
                        requirements.append({"entry": entry.index, "path": entry.path, "reason": "rpf7-nested-archive-recipe"})
                index = {"version": 1, "sourceSHA256": work["sha256"], "originalPath": work["path"],
                         "encoding": archive.encoding, "entries": indexed, "inputs": extracted,
                         "requirements": requirements, "metadataAndPayloadBytesRead": archive.bytes_read,
                         "readCalls": archive.read_calls, "wholeGamePrepared": False, "canPlay": False}
                data = (json.dumps(index, sort_keys=True, indent=2) + "\n").encode()
                require(len(data) <= MAX_INDEX, "rpf7-output-index-bound")
                (stage / "index.json").write_bytes(data)
                outputs.insert(0, {"path": "index.json", "bytes": len(data), "sha256": sha(data)})
            # The original FD identity has been checked again before publication.
        except UnsupportedRPF as error:
            return dict(base, status="requires-format-or-game-recipe", operation=work["task"]["operation"],
                        reason=str(error), archiveHeader=error.facts, originalChecksumVerified=True)
        record = {"version": 1, "owner": owner, "recipe": RECIPE, "readerSHA256": reader_sha,
                  "textureReaderSHA256": texture_reader_sha,
                  "taskCacheKey": work["task"]["cacheKey"], "sourceSHA256": work["sha256"],
                  "outputs": outputs, "wholeGamePrepared": False, "canPlay": False}
        (stage / "artifact.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
        if cache.exists():
            cache.rename(cache.with_name(cache.name + ".invalid-" + uuid.uuid4().hex))
        stage.rename(cache)
    return dict(base, status="archive-inputs-prepared", reused=False, artifact=str(marker),
                extractedInputs=len(extracted))
