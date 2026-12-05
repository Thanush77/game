# SPDX-License-Identifier: GPL-3.0-or-later
"""Metadata-only Saved Messages catalog commits; no transport or game execution.

Catalog v1 binds the exact legacy native v1 inventory. Unknown schema fields and
native v2 hashes are rejected, not silently dropped. Publisher authenticity is
not inferred from hashes of owner-supplied metadata.
"""
from __future__ import annotations
import base64
from dataclasses import dataclass
import hashlib
import json
import re

from .manifest import ManifestError
from .saved_upload import SavedUpload

SCHEMA = "hallow.saved-catalog.commit/1"
MAX_INVENTORY = 1_048_576
MAX_COMMIT = 1_500_000
MAX_ENTRIES = 2048
FILENAME = "hallow-catalog-v1.json"
_UPLOAD = re.compile(r"^[0-9a-f]{32}$")
_HASH = re.compile(r"^[0-9a-f]{64}$")
_FIELDS = {"schema", "owner", "upload", "inventory_b64", "inventory_sha256"}


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ManifestError("duplicate catalog JSON key")
        result[key] = value
    return result


def _json(data: bytes):
    try:
        return json.loads(data, object_pairs_hook=_pairs)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise ManifestError("invalid catalog JSON") from error


def inventory(data: bytes, owner: int) -> tuple[bytes, SavedUpload]:
    if type(owner) is not int or owner <= 0 or not 0 < len(data) <= MAX_INVENTORY:
        raise ManifestError("catalog owner or inventory bound")
    value = _json(data)
    if (not isinstance(value, dict) or set(value) != {"version", "chat", "game", "files"}
            or type(value["version"]) is not int or value["version"] != 1
            or value["chat"] != owner or type(value["chat"]) is not int
            or not isinstance(value["files"], list) or len(value["files"]) > MAX_ENTRIES):
        raise ManifestError("catalog v1 requires the exact native v1 schema and owner")
    count = 0
    for file in value["files"]:
        if not isinstance(file, dict) or set(file) != {"index", "path", "size", "parts"} or not isinstance(file["parts"], list):
            raise ManifestError("unknown catalog file fields")
        try:
            path_bytes = file["path"].encode("utf-8") if isinstance(file["path"], str) else b""
        except UnicodeError as error:
            raise ManifestError("catalog path is not valid UTF-8") from error
        if not isinstance(file["path"], str) or len(path_bytes) > 240:
            raise ManifestError("catalog path exceeds UTF-8 bound")
        for part in file["parts"]:
            count += 1
            if not isinstance(part, dict) or set(part) != {"offset", "size", "message"} or count > MAX_ENTRIES:
                raise ManifestError("unknown catalog part fields or part bound")
    normalized = canonical(value)
    if len(normalized) > MAX_INVENTORY:
        raise ManifestError("canonical inventory exceeds its bound")
    parsed = SavedUpload.read(normalized)
    return normalized, parsed


@dataclass(frozen=True)
class CatalogCommit:
    upload_id: str
    owner: int
    inventory_bytes: bytes
    saved: SavedUpload
    data: bytes

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.data).hexdigest()

    @property
    def caption(self) -> str:
        return f"HALLOW-CATALOG v1 {self.upload_id} {self.digest}"

    @classmethod
    def create(cls, native: bytes, owner: int, upload_id: str | None = None):
        normalized, saved = inventory(native, owner)
        if upload_id is None:
            upload_id = hashlib.sha256(f"hallow.saved-catalog.id/1\n{owner}\n".encode()+normalized).hexdigest()[:32]
        if not isinstance(upload_id, str) or not _UPLOAD.fullmatch(upload_id):
            raise ManifestError("invalid catalog upload identity")
        body = canonical({"schema": SCHEMA, "owner": str(owner), "upload": upload_id,
            "inventory_b64": base64.b64encode(normalized).decode("ascii"),
            "inventory_sha256": hashlib.sha256(normalized).hexdigest()})
        if len(body) > MAX_COMMIT:
            raise ManifestError("catalog commit exceeds its bound")
        return cls(upload_id, owner, normalized, saved, body)

    @classmethod
    def read(cls, data: bytes, owner: int):
        if not 0 < len(data) <= MAX_COMMIT:
            raise ManifestError("catalog commit exceeds its bound")
        value = _json(data)
        if (not isinstance(value, dict) or set(value) != _FIELDS
                or any(type(v) is not str for v in value.values())
                or value["schema"] != SCHEMA or value["owner"] != str(owner)
                or not _HASH.fullmatch(value["inventory_sha256"]) or canonical(value) != data):
            raise ManifestError("invalid/noncanonical catalog envelope or account")
        try:
            native = base64.b64decode(value["inventory_b64"], validate=True)
        except ValueError as error:
            raise ManifestError("invalid catalog base64") from error
        if (base64.b64encode(native).decode("ascii") != value["inventory_b64"]
                or hashlib.sha256(native).hexdigest() != value["inventory_sha256"]):
            raise ManifestError("catalog inventory integrity mismatch")
        result = cls.create(native, owner, value["upload"])
        if result.inventory_bytes != native or result.data != data:
            raise ManifestError("noncanonical catalog inventory")
        return result


def select_commits(commits: list[CatalogCommit]) -> tuple[list[CatalogCommit], int]:
    """Identical retries deduplicate; conflicting upload IDs are excluded entirely."""
    selected, conflicts = {}, set()
    owners = {c.owner for c in commits}
    if len(owners) > 1:
        raise ManifestError("cannot combine accounts in a catalog")
    for commit in commits:
        old = selected.get(commit.upload_id)
        if old is not None and old.digest != commit.digest:
            conflicts.add(commit.upload_id)
        else:
            selected[commit.upload_id] = commit
    return [c for key, c in sorted(selected.items()) if key not in conflicts], len(conflicts)
