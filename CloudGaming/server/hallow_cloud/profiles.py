# SPDX-License-Identifier: GPL-3.0-or-later
"""Per-game knowledge: how to launch it, what must exist, where saves live."""
from __future__ import annotations

import fnmatch
import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Profile:
    game: str
    title: str
    launch: tuple[str, ...]          # candidate executables, first existing one wins
    args: tuple[str, ...] = ()
    required: tuple[str, ...] = ()   # files the prepared folder must contain
    save_dirs: tuple[str, ...] = ()  # relative to the player's profile folder
    save_patterns: tuple[str, ...] = ("*",)
    sunshine: dict = field(default_factory=dict)

    def executable(self, root: Path) -> Path | None:
        return next((root / name for name in self.launch if (root / name).is_file()), None)

    def missing(self, root: Path) -> list[str]:
        missing = [name for name in self.required if not (root / name).is_file()]
        if self.executable(root) is None:
            missing.append(" or ".join(self.launch))
        return missing

    def is_save(self, relative_to_save_dir: str) -> bool:
        return any(fnmatch.fnmatch(relative_to_save_dir, pattern) for pattern in self.save_patterns)


def load_profiles(folder: Path) -> dict[str, Profile]:
    profiles = {}
    for file in sorted(folder.glob("*.json")):
        raw = json.loads(file.read_text(encoding="utf-8"))
        profile = Profile(
            game=raw["game"], title=raw.get("title", raw["game"]), launch=tuple(raw["launch"]),
            args=tuple(raw.get("args", ())), required=tuple(raw.get("required", ())),
            save_dirs=tuple(raw.get("save_dirs", ())), save_patterns=tuple(raw.get("save_patterns", ("*",))),
            sunshine=dict(raw.get("sunshine", {})))
        profiles[profile.game] = profile
    return profiles
