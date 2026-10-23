# SPDX-License-Identifier: GPL-3.0-or-later
"""A small test game uploaded the way HALLOW does it."""
from __future__ import annotations

import hashlib
import io
import zipfile

SMALL_FILES = {"bink2w64.dll": b"dll" * 50, "x64/data/config.txt": b"settings"}


def small_bundle() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        for name, data in SMALL_FILES.items():
            bundle.writestr(name, data)
    return buffer.getvalue()


def game_files(seed: bytes = b"") -> dict[str, bytes]:
    return {
        "PlayGTAV.exe": b"MZ" + seed + b"launcher" * 20,
        "common.rpf": b"RPF7" + seed + bytes(range(256)) * 3,
        "x64a.rpf": b"RPF7" + seed + b"x64a" * 100,
        "update/update.rpf": b"RPF7" + seed + b"update" * 40,
        "_hallow/small-files.zip": small_bundle(),
    }


def upload(telegram, user: int, files: dict[str, bytes], part_size: int = 300, game: str = "GTA5",
           hashes: bool = False) -> tuple[dict, list[tuple[int, str, int]]]:
    """Returns HALLOW's manifest and the (message id, caption, size) of each part in Saved Messages."""
    manifest = {"version": 2 if hashes else 1, "game": game, "chat": user, "files": []}
    documents = []
    for index, (path, data) in enumerate(files.items()):
        entry = {"index": index, "path": path, "size": len(data), "parts": []}
        if path.endswith(".zip"):
            entry["extract"] = True
        for number, offset in enumerate(range(0, len(data), part_size), 1):
            chunk = data[offset:offset + part_size]
            caption = f"PC Games {game} {path} part {number} bytes {offset}-{offset + len(chunk)}"
            message = telegram.add(user, chunk, caption)
            part = {"offset": offset, "size": len(chunk), "message": message}
            if hashes:
                part["sha256"] = hashlib.sha256(chunk).hexdigest()
            entry["parts"].append(part)
            documents.append((message, caption, len(chunk)))
        manifest["files"].append(entry)
    return manifest, documents


async def forward(bot, telegram, user: int, documents, skip: int = 0) -> list[int]:
    """HALLOW forwards each part to the bot; the bot sees new message ids."""
    forwarded = []
    for message, caption, size in documents[skip:]:
        data, _ = telegram.messages[(user, message)]
        copy = telegram.add(user, data, caption)
        await bot.on_document(user, copy, caption, size)
        forwarded.append(copy)
    return forwarded
