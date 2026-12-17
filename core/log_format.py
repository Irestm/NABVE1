from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from core.log_redaction import hide_quoted, hide_value, scrub_secrets
from core.request_context import current_request_id


def _without_content(record: logging.LogRecord, message: str) -> str:
    """The same message with what the user said or wrote left out. The
    arguments are still separate here, which is the only moment they can be
    told apart from the program's own words."""
    if not record.args:
        return hide_quoted(message)
    args: Any = (
        {key: hide_value(value) for key, value in record.args.items()}
        if isinstance(record.args, Mapping)
        else tuple(hide_value(value) for value in record.args)
    )
    try:
        return str(record.msg) % args
    except (TypeError, ValueError):
        return hide_quoted(message)


class JsonFormatter(logging.Formatter):
    """One JSON object per line. `safe` is the message without personal
    content, present only when it differs; diagnostics reports use it."""

    def format(self, record: logging.LogRecord) -> str:
        message = scrub_secrets(record.getMessage())
        safe = scrub_secrets(_without_content(record, message))
        entry: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created).astimezone().isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "pid": record.process,
            "message": message,
        }
        if safe != message:
            entry["safe"] = safe
        request_id = current_request_id()
        if request_id is not None:
            entry["request_id"] = request_id
        if record.exc_info:
            entry["exc"] = scrub_secrets(self.formatException(record.exc_info))
        return json.dumps(entry, ensure_ascii=False)
