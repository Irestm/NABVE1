from __future__ import annotations

from pathlib import Path

_FORBIDDEN_NAMES: frozenset[str] = frozenset({"", ".", ".."})


def safe_child_path(base: Path, filename: str | None, fallback: str) -> Path:
    raw_name: str = filename or fallback
    name: str = raw_name.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if name in _FORBIDDEN_NAMES or "\x00" in name:
        raise ValueError(f"Unsafe file name: {raw_name!r}")
    resolved_base: Path = base.resolve()
    candidate: Path = (resolved_base / name).resolve()
    if candidate.parent != resolved_base:
        raise ValueError(f"Unsafe file name: {raw_name!r}")
    return candidate
