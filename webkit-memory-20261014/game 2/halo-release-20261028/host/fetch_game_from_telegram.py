#!/usr/bin/env python3
"""Manifest-aware engineering restore entry point; defaults to offline planning.

Requires the containing HALLOW repository. No chat scanning, filename flattening,
new Telegram login, forwarding or game execution. See --help for explicit restore.
"""
from pathlib import Path
import runpy

if __name__ == "__main__":
    for root in Path(__file__).resolve().parents:
        entry = root / "Scripts/restore_hallow_saved_game.py"
        if entry.is_file() and (root / "CloudGaming/server/hallow_cloud/saved_upload.py").is_file():
            runpy.run_path(str(entry), run_name="__main__")
            break
    else:
        raise SystemExit("This entry point requires the HALLOW repository's manifest-aware restore implementation.")
