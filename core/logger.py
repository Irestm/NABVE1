from __future__ import annotations

import logging
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

from core.config import settings
from core.log_format import JsonFormatter

_CONSOLE_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_MAX_BYTES: int = 5 * 1024 * 1024
_BACKUP_COUNT: int = 5

_setup_lock = threading.Lock()
_configured: bool = False
_file_handler: RotatingFileHandler | None = None


def _open_log_file(path: Path) -> RotatingFileHandler:
    """The file appears with the first record, so a process that is about to
    switch to its own file never touches the shared one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(path, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT, encoding="utf-8", delay=True)
    handler.setFormatter(JsonFormatter())
    return handler


def use_own_log_file(process: str) -> None:
    """Every process besides the backend calls this first. Two processes
    can't rotate one file: one keeps writing to the renamed copy, and Windows
    refuses to rename a file the other holds open."""
    global _file_handler
    _configure_root()
    with _setup_lock:
        root = logging.getLogger()
        previous, _file_handler = _file_handler, _open_log_file(settings.log_file.with_name(f"{process}.jsonl"))
        if previous is not None:
            root.removeHandler(previous)
            previous.close()
        root.addHandler(_file_handler)


def _configure_root() -> None:
    global _configured, _file_handler
    with _setup_lock:
        if _configured:
            return
        root = logging.getLogger()
        if root.level == logging.NOTSET or root.level > logging.WARNING:
            root.setLevel(logging.WARNING)

        _file_handler = _open_log_file(settings.log_file)
        root.addHandler(_file_handler)

        console_handler = logging.StreamHandler()
        console_handler.setFormatter(logging.Formatter(_CONSOLE_FORMAT))
        root.addHandler(console_handler)
        _configured = True


def get_logger(name: str) -> logging.Logger:
    _configure_root()
    logger = logging.getLogger(name)
    if logger.level == logging.NOTSET:
        logger.setLevel(logging.INFO)
    return logger
