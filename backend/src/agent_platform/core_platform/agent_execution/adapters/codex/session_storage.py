"""Copy a single verified Codex rollout between private Run and session directories."""

import os
import re
import stat
from pathlib import Path
from uuid import UUID, uuid4

from ...workspace.execution_workdir import ensure_private_engine_home

_ROLLOUT_NAME = re.compile(r"rollout-(\d{4})-(\d{2})-(\d{2})T[0-9-]+-([0-9a-f-]{36})\.jsonl")
_MAX_ROLLOUT_BYTES = 64 * 1024 * 1024


def _rollout(directory: Path, session_id: UUID, *, nested: bool) -> tuple[Path, tuple[str, ...]]:
    pattern = f"rollout-*-{session_id}.jsonl"
    candidates = directory.glob(f"*/*/*/{pattern}" if nested else pattern)
    matches = []
    for candidate in candidates:
        match = _ROLLOUT_NAME.fullmatch(candidate.name)
        if match is None:
            continue
        date = match.group(1, 2, 3)
        if nested and candidate.relative_to(directory).parts[:-1] != date:
            continue
        if candidate.resolve(strict=True) != candidate.absolute():
            raise OSError("Codex rollout path contains a symbolic link")
        matches.append((candidate, date))
    if len(matches) != 1:
        raise OSError("Expected exactly one Codex session rollout")
    return matches[0]


def _copy_rollout(source: Path, destination: Path) -> None:
    temporary = destination.with_name(f".{uuid4()}.tmp")
    try:
        fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as input_file:
            info = os.fstat(input_file.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise OSError("Unsupported Codex rollout file type")
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as output:
                remaining = _MAX_ROLLOUT_BYTES
                while chunk := input_file.read(1024 * 1024):
                    remaining -= len(chunk)
                    if remaining < 0:
                        raise OSError("Codex rollout exceeds storage limit")
                    output.write(chunk)
                output.flush()
                os.fsync(output.fileno())
        os.replace(temporary, destination)
        fd = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        temporary.unlink(missing_ok=True)


def _session_directory(root: Path, storage_key: UUID) -> Path:
    namespace = ensure_private_engine_home(root.resolve(strict=True), "codex_sessions")
    return ensure_private_engine_home(namespace, str(storage_key))


def restore_codex_rollout(root: Path, storage_key: UUID, session_id: UUID, home: Path) -> None:
    source, date = _rollout(_session_directory(root, storage_key), session_id, nested=False)
    destination = ensure_private_engine_home(home, "sessions")
    for component in date:
        destination = ensure_private_engine_home(destination, component)
    _copy_rollout(source, destination / source.name)


def persist_codex_rollout(root: Path, storage_key: UUID, session_id: UUID, home: Path) -> None:
    source, _ = _rollout(home.resolve(strict=True) / "sessions", session_id, nested=True)
    destination = _session_directory(root, storage_key)
    _copy_rollout(source, destination / source.name)
