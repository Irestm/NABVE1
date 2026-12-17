from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from pathlib import Path

from core.log_redaction import REDACTED, hide_quoted, scrub_secrets

MAX_LOG_BYTES = 10 * 1024 * 1024
_MIN_SECRET_LENGTH = 6

_EMAIL: re.Pattern[str] = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE: re.Pattern[str] = re.compile(r"(?<![\w.])\+\d[\d\s()-]{8,16}\d")
_FRAME: re.Pattern[str] = re.compile(r'\s*File ".*", line \d+')


class Cleaner:
    """Removes from any text what must not leave the computer: known keys,
    anything shaped like a key, the home folder, emails and phones."""

    def __init__(self, secrets: list[str], home: Path) -> None:
        self._secrets = sorted({value for value in secrets if len(value) >= _MIN_SECRET_LENGTH}, key=len, reverse=True)
        self._home = re.compile(re.escape(str(home)) + r"(?![\w-])", re.IGNORECASE) if len(home.parts) > 1 else None

    def __call__(self, text: str) -> str:
        for secret in self._secrets:
            text = text.replace(secret, REDACTED)
        text = scrub_secrets(text)
        if self._home is not None:
            text = self._home.sub("~", text)
        return _PHONE.sub("<телефон>", _EMAIL.sub("<почта>", text))


def hide_traceback_content(traceback: str) -> str:
    """Keeps the frames, hides quoted text in everything else: an error
    message may quote what the user said."""
    lines: list[str] = []
    after_frame = False
    for line in traceback.split("\n"):
        is_frame = _FRAME.match(line) is not None
        is_code = after_frame and line.startswith("    ")
        lines.append(line if is_frame or is_code else hide_quoted(line))
        after_frame = is_frame
    return "\n".join(lines)


def export_logs(log_file: Path, clean: Callable[[str], str], *, include_content: bool) -> str:
    lines = [_export_line(line, clean, include_content=include_content) for line in _recent_lines(log_file)]
    return "".join(f"{line}\n" for line in lines if line is not None)


def _recent_lines(log_file: Path) -> Iterator[str]:
    """Oldest first, the newest MAX_LOG_BYTES of all rotated files."""
    rotated = sorted(
        (path for path in log_file.parent.glob(f"{log_file.name}.*") if path.suffix[1:].isdigit()),
        key=lambda path: int(path.suffix[1:]),
    )
    chunks: list[list[str]] = []
    left = MAX_LOG_BYTES
    for path in (log_file, *rotated):
        if left <= 0:
            break
        if not path.is_file():
            continue
        with path.open("rb") as handle:
            size = handle.seek(0, 2)
            handle.seek(max(0, size - left))
            if size > left:
                handle.readline()
            chunks.append(handle.read().decode("utf-8", errors="replace").splitlines())
        left -= size
    for chunk in reversed(chunks):
        yield from chunk


def _export_line(line: str, clean: Callable[[str], str], *, include_content: bool) -> str | None:
    """None for a line that can't be parsed: there is no telling what it
    holds."""
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    if not isinstance(entry, dict):
        return None
    safe = entry.pop("safe", None)
    if not include_content:
        if safe is not None:
            entry["message"] = safe
        if "exc" in entry:
            entry["exc"] = hide_traceback_content(str(entry["exc"]))
    return json.dumps(
        {key: clean(value) if isinstance(value, str) else value for key, value in entry.items()}, ensure_ascii=False
    )
