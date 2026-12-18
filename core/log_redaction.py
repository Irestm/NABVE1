from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

REDACTED: str = "***"
_SECRET_KEY_PARTS: tuple[str, ...] = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "credential",
    "authorization",
)


def is_secret_key(key: str) -> bool:
    lowered: str = key.lower()
    return any(part in lowered for part in _SECRET_KEY_PARTS)


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: REDACTED if isinstance(key, str) and is_secret_key(key) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact(item) for item in value)
    return value


_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)\b(bearer|basic)\s+[\w.~+/=-]{8,}"), rf"\1 {REDACTED}"),
    (re.compile(r"\b(?:sk|pk|rk|gsk|ghp|gho|ghs|ghu|xox[abp])[-_][\w-]{16,}"), REDACTED),
    (re.compile(r"\bgithub_pat_\w{20,}"), REDACTED),
    (re.compile(r"\bAIza[\w-]{30,}"), REDACTED),
    (re.compile(r"\bya29\.[\w-]{20,}"), REDACTED),
    (re.compile(r"\bGOCSPX-[\w-]{10,}"), REDACTED),
    (re.compile(r"\b\d{8,10}:[\w-]{30,}"), REDACTED),
    (re.compile(r"(?<=bot)\d{8,10}:[\w-]{30,}"), REDACTED),
    (re.compile(r"(?<![\w-])eyJ[\w-]{8,}+\.[\w-]{8,}+\.[\w-]*+"), REDACTED),
    (re.compile(r"(://[^/\s:@]+:)[^/\s@]+(?=@)"), rf"\1{REDACTED}"),
    (
        re.compile(
            r"(?i)(?<![\w-])(?=[\w-]*?(?:token|api[_-]?key|access[_-]?key|secret|passw(?:or)?d|credential))"
            r"([\w-]++[\"']?\s*+[=:]\s*+[\"']?)(?!None\b|null\b|True\b|False\b|\*\*\*)[^\s\"'&,;)}\]]+"
        ),
        rf"\1{REDACTED}",
    ),
)
_QUOTED: re.Pattern[str] = re.compile(
    r"(?<!\w)'(?:\\.|[^'\\\n])*'(?!\w)|\"(?:\\.|[^\"\\\n])*\"|«[^«»\n]*»|“[^“”\n]*”|`[^`\n]*`"
)
_TECHNICAL: re.Pattern[str] = re.compile(r"[A-Za-z0-9_.:\-+=]{0,64}")


def scrub_secrets(text: str) -> str:
    for pattern, replacement in _SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


class _Hidden(str):
    """Prints without quotes under %r too."""

    def __repr__(self) -> str:
        return str(self)


def _hidden(text: str) -> _Hidden:
    return _Hidden(f"<скрыто, {len(text)} симв.>")


def hide_quoted(text: str) -> str:
    """Hides quoted pieces that look like somebody's words or a path, and
    keeps the ones that look like an identifier ('gemini_api')."""

    def replace(match: re.Match[str]) -> str:
        inner = match.group(0)[1:-1]
        return match.group(0) if _TECHNICAL.fullmatch(inner) else str(_hidden(inner))

    return _QUOTED.sub(replace, text)


def hide_value(value: object) -> object:
    """A log argument without personal content. Inside containers every
    string is hidden: those are command parameters, where a single plain
    word can be a name."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value if _TECHNICAL.fullmatch(value) else _hidden(value)
    if isinstance(value, Mapping):
        return {key: _hide_nested(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_hide_nested(item) for item in value]
    return _Hidden(hide_quoted(str(value)))


def _hide_nested(value: object) -> object:
    return _hidden(value) if isinstance(value, str) else hide_value(value)
