from __future__ import annotations

import logging
import os
import subprocess
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from core.logger import get_logger


def _root_file_handlers() -> list[RotatingFileHandler]:
    return [h for h in logging.getLogger().handlers if isinstance(h, RotatingFileHandler)]


def test_many_loggers_share_one_rotating_file_handler() -> None:
    loggers = [get_logger(f"tests.logger_shared.n{i}") for i in range(50)]
    assert len(_root_file_handlers()) == 1
    for logger in loggers:
        assert logger.handlers == []
        assert logger.propagate is True


def test_get_logger_sets_info_level_and_keeps_explicit_level() -> None:
    explicit = logging.getLogger("tests.logger_shared.explicit")
    explicit.setLevel(logging.DEBUG)
    assert get_logger("tests.logger_shared.explicit").level == logging.DEBUG
    assert get_logger("tests.logger_shared.fresh").level == logging.INFO


def test_root_stays_at_warning_for_third_party_libraries() -> None:
    get_logger("tests.logger_shared.root_check")
    assert logging.getLogger().level == logging.WARNING
    assert not logging.getLogger("tests.third_party_lib").isEnabledFor(logging.INFO)


def test_info_record_reaches_root_exactly_once(caplog) -> None:
    logger = get_logger("tests.logger_shared.once")
    with caplog.at_level(logging.INFO, logger="tests.logger_shared.once"):
        logger.info("single-record-marker")
    matches = [r for r in caplog.records if r.getMessage() == "single-record-marker"]
    assert len(matches) == 1


def test_every_process_writes_to_its_own_file(tmp_path: Path) -> None:
    script = (
        "import sys\n"
        "from core.logger import get_logger, use_own_log_file\n"
        "logger = get_logger('probe')\n"
        "if len(sys.argv) > 1: use_own_log_file(sys.argv[1])\n"
        "logger.info('from %s', sys.argv[-1])\n"
    )
    env = {**os.environ, "ASSISTANT_LOGS_DIR": str(tmp_path / "logs"), "ASSISTANT_DATA_DIR": str(tmp_path / "data")}
    subprocess.run([sys.executable, "-c", script, "watchdog"], env=env, check=True, capture_output=True)
    assert [path.name for path in (tmp_path / "logs").iterdir()] == ["watchdog.jsonl"]
    subprocess.run([sys.executable, "-c", script], env=env, check=True, capture_output=True)
    assert sorted(path.name for path in (tmp_path / "logs").iterdir()) == ["assistant.jsonl", "watchdog.jsonl"]
