from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
from pathlib import Path

from core.logger import get_logger

logger = get_logger(__name__)

_DISPLAY_NUMBER = 97
_DISPLAY = f":{_DISPLAY_NUMBER}"
_LOCK_PATH = Path(f"/tmp/.X{_DISPLAY_NUMBER}-lock")
_SOCKET_PATH = Path(f"/tmp/.X11-unix/X{_DISPLAY_NUMBER}")

_process: subprocess.Popen | None = None
_ready: str | None = None
_unavailable = False
_lock = asyncio.Lock()


def _lock_owner_pid() -> int | None:
    try:
        return int(_LOCK_PATH.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def _process_is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _find_live_xvfb_pid() -> int | None:
    """Scans /proc directly for any already-running `Xvfb :97 ...` process,
    independent of _LOCK_PATH — found live: on this environment Xvfb binds
    its socket in Linux's abstract namespace rather than a filesystem path
    at all (no /tmp/.X11-unix/X97 ever appears even for a genuinely running
    server), so a missing lock file doesn't just mean a missing *extra*
    signal, it can be the *only* signal this module had, and a plain
    SIGKILL/crash (skipping the lock file's own cleanup) made a real, still
    -bound-to-:97 orphan look dead — the exact case get_display()'s owner
    check exists for, just via a second, more direct source of truth than
    one file that isn't reliably there."""
    try:
        pid_dirs = [entry for entry in os.listdir("/proc") if entry.isdigit()]
    except OSError:
        return None
    for pid_str in pid_dirs:
        try:
            cmdline = Path("/proc", pid_str, "cmdline").read_bytes()
        except OSError:
            continue
        args = [part.decode("utf-8", "replace") for part in cmdline.split(b"\x00") if part]
        if args and Path(args[0]).name == "Xvfb" and _DISPLAY in args[1:]:
            return int(pid_str)
    return None


async def get_display() -> str | None:
    """Starts (once per backend process) a headless Xvfb X server and
    returns its DISPLAY string, so Playwright's ai_bridge browser contexts
    can launch fully headed — real rendering, which Gemini's anti-headless
    detection requires (see providers/base.py's launch comment) — without
    ever appearing on the user's actual screen. Returns None if Xvfb isn't
    installed, so the caller can fall back to the old best-effort
    minimized-on-the-real-display behavior."""
    global _process, _ready, _unavailable
    if _ready is not None or _unavailable:
        return _ready

    async with _lock:
        if _ready is not None or _unavailable:
            return _ready

        if shutil.which("Xvfb") is None:
            logger.warning(
                "Xvfb not found on PATH; ai_bridge browser windows will use the real "
                "display instead of a hidden one. Install it with: sudo apt-get install xvfb"
            )
            _unavailable = True
            return None

        owner_pid = _lock_owner_pid()
        if owner_pid is None or not _process_is_alive(owner_pid):
            owner_pid = _find_live_xvfb_pid()
        if owner_pid is not None and _process_is_alive(owner_pid):
            _ready = _DISPLAY
            logger.info(
                "Reusing existing Xvfb display %s (pid=%s) left running by an earlier process",
                _DISPLAY,
                owner_pid,
            )
            return _ready

        if _LOCK_PATH.exists():
            try:
                _LOCK_PATH.unlink()
            except OSError:
                logger.debug("Could not remove stale Xvfb lock at %s", _LOCK_PATH, exc_info=True)

        process = await _spawn_xvfb()
        if process is None:
            logger.warning(
                "Xvfb failed to bind on the first attempt; clearing stale display files and retrying once"
            )
            _clear_stale_display_files()
            process = await _spawn_xvfb()

        if process is None:
            logger.warning(
                "Xvfb still failed to bind after a retry; ai_bridge browser windows will use "
                "the real display instead of a hidden one"
            )
            _unavailable = True
            return None

        _process = process
        _ready = _DISPLAY
        logger.info("Started hidden Xvfb display %s for ai_bridge browser automation", _DISPLAY)
        return _ready


async def _spawn_xvfb() -> subprocess.Popen | None:
    """One attempt to start Xvfb on _DISPLAY and confirm it actually bound
    (still alive after a short grace period) rather than exiting right
    away (e.g. because the display is genuinely still in use). Never
    raises — get_display() decides whether a None result is worth a
    cleanup-and-retry or a final give-up."""
    process = subprocess.Popen(
        ["Xvfb", _DISPLAY, "-screen", "0", "1280x1024x24", "-nolisten", "tcp"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    await asyncio.sleep(0.5)
    if process.poll() is not None:
        return None
    return process


def _clear_stale_display_files() -> None:
    for path in (_LOCK_PATH, _SOCKET_PATH):
        try:
            path.unlink()
        except OSError:
            logger.debug("Could not remove stale Xvfb artifact at %s", path, exc_info=True)


def stop() -> None:
    global _process, _ready
    if _process is not None:
        _process.terminate()
        try:
            _process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            logger.warning("Xvfb pid=%s did not exit after terminate(); killing it", _process.pid)
            _process.kill()
            _process.wait(timeout=3)
        _process = None
    _ready = None
