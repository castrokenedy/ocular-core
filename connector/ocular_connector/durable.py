"""Crash-safe file writes for the spool.

    temp file (O_EXCL, same directory) → write → flush → fsync(file)
    → os.replace(temp, final)  (atomic rename)  → fsync(directory)

After `write_durable` returns, the file content AND its directory entry survive
a process kill or power loss (to the extent the OS/disk honour fsync). A crash
before the rename leaves only a `.partial` file, which recovery deletes: it was
never acknowledged.

Windows has no directory fsync; NTFS journals the rename metadata. The Local
Lab and production run the connector on Linux.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

PARTIAL_SUFFIX = ".partial"
CHUNK = 1024 * 1024


def fsync_directory(directory: Path) -> None:
    if os.name != "posix":  # pragma: no cover - Windows: not supported/needed
        return
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_durable(final: Path, data: bytes) -> None:
    """Write `data` to `final` durably. Never overwrites: `final` must not exist."""
    final.parent.mkdir(parents=True, exist_ok=True)
    fsync_directory(final.parent.parent)  # the new per-item directory entry
    if final.exists():
        raise FileExistsError("Spool destination already exists (never overwritten).")
    partial = final.with_name(final.name + PARTIAL_SUFFIX)
    fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        partial.replace(final)  # atomic rename (os.replace)
        fsync_directory(final.parent)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()
