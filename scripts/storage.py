"""Private, exclusive publication for local artifacts."""

from __future__ import annotations

import os
import stat
from pathlib import Path


def output_location(path: Path) -> Path:
    parent = path.parent.resolve(strict=True)
    if not path.name or path.name in {".", ".."} or not parent.is_dir():
        raise ValueError("Output path must have an existing parent and a new name.")
    if os.name == "posix":
        for directory in (parent, *parent.parents):
            info = directory.stat()
            if info.st_uid not in {0, os.geteuid()}:
                raise ValueError(f"Output parent is owned by another user: {directory}")
            if info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX:
                raise ValueError(f"Output parent is writable by other users: {directory}")
    return parent / path.name


def publish_bytes(path: Path, data: bytes) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    created = False
    linked = False
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
        descriptor = os.open(temporary, flags, 0o600)
        created = True
        try:
            with os.fdopen(descriptor, "wb", closefd=False) as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        finally:
            os.close(descriptor)
        os.link(temporary, path)
        linked = True
        temporary.unlink()
        created = False
    finally:
        try:
            if created and linked:
                path.unlink(missing_ok=True)
        finally:
            if created:
                temporary.unlink(missing_ok=True)
