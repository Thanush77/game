# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded byte verification for worker-side preparation and save restores."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat
from typing import BinaryIO

BLOCK_BYTES = 1024 * 1024


class PreparationError(Exception):
    code = "preparation_failed"


class IntegrityError(PreparationError):
    code = "integrity"


class NoSpace(PreparationError):
    code = "no_space"


class BoundedHashWriter:
    """Only writes the declared range and hashes accepted bytes independently.

    The downloader receives no seek operation. This catches broken/incorrect
    download implementations; it is not process isolation from malicious code.
    """
    def __init__(self, output: BinaryIO, size: int):
        self._output, self._size = output, size
        self._start = output.tell()
        self._written = 0
        self._hash = hashlib.sha256()

    def write(self, data: bytes) -> int:
        view = memoryview(data).cast("B")
        if len(view) > self._size - self._written or self._output.tell() != self._start + self._written:
            raise IntegrityError("download attempted to leave its declared byte range")
        done = 0
        while done < len(view):
            count = self._output.write(view[done:])
            if count is None or not 0 < count <= len(view) - done:
                raise IntegrityError("download destination did not accept the bytes")
            self._hash.update(view[done:done + count]); self._written += count; done += count
        return done

    def finish(self, reported_digest: str) -> str:
        if self._written != self._size:
            raise IntegrityError(f"download wrote {self._written} of {self._size} bytes")
        digest = self._hash.hexdigest()
        if reported_digest != digest:
            raise IntegrityError("download's reported hash does not match the bytes it wrote")
        return digest


def hash_range(path: Path, offset: int, size: int, file_size: int) -> str:
    """Hash bounded disk bytes. Concurrent non-overlapping part writes are OK."""
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size != file_size:
            raise IntegrityError("cached file type or length changed")
        with os.fdopen(descriptor, "rb", closefd=False) as source:
            source.seek(offset)
            remaining = size; digest = hashlib.sha256()
            while remaining:
                data = source.read(min(BLOCK_BYTES, remaining))
                if not data: raise IntegrityError("cached range is truncated")
                remaining -= len(data); digest.update(data)
        if os.fstat(descriptor).st_size != file_size:
            raise IntegrityError("cached file length changed during verification")
        return digest.hexdigest()
    finally:
        os.close(descriptor)
