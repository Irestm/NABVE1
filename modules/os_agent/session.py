from __future__ import annotations

_active = False


def start() -> None:
    global _active
    _active = True


def is_active() -> bool:
    return _active


def finish() -> None:
    global _active
    _active = False
