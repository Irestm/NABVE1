from __future__ import annotations

import logging
import threading
from logging.handlers import RotatingFileHandler

from core.config import settings

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_MAX_BYTES: int = 5 * 1024 * 1024
_BACKUP_COUNT: int = 5

_setup_lock = threading.Lock()
_configured: bool = False


def _configure_root() -> None:
    global _configured
    with _setup_lock:
        if _configured:
            return
        root = logging.getLogger()
        if root.level == logging.NOTSET or root.level > logging.WARNING:
            root.setLevel(logging.WARNING)
        formatter = logging.Formatter(_LOG_FORMAT)

        settings.log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            settings.log_file, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)

        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        root.addHandler(console_handler)
        _configured = True


def get_logger(name: str) -> logging.Logger:
    _configure_root()
    logger = logging.getLogger(name)
    if logger.level == logging.NOTSET:
        logger.setLevel(logging.INFO)
    return logger
