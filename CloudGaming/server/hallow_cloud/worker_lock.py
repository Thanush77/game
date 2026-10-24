# SPDX-License-Identifier: GPL-3.0-or-later
"""Process lifetime lock shared by the service and standalone worker jobs.

All processes using one worker must share its service data directory. The lock
file remains in place; the OS releases the advisory lock on exit, including a
crash. Removing the file while a process runs would defeat exclusion.
"""
from __future__ import annotations

import os
from pathlib import Path


class WorkerBusy(RuntimeError):
    pass


class WorkerLock:
    def __init__(self, data_dir: Path):
        self.path = data_dir / "worker.lock"
        self.file = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        self.file = os.fdopen(descriptor, "r+b", buffering=0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.file.write(b"\0")
        except OSError as error:
            self.file.close()
            self.file = None
            raise WorkerBusy("Another service or job owns this worker data directory") from error
        return self

    def __exit__(self, *unused):
        if self.file is not None:
            self.file.close()
            self.file = None
