from __future__ import annotations

import io
import json
import logging
import zipfile
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.env import EnvSettings
from core.lifecycle.services import ServiceHealth
from core.log_format import JsonFormatter
from core.log_redaction import is_secret_key
from core.main import app
from modules.diagnostics import environment, log_export, report
from modules.diagnostics.log_export import Cleaner, export_logs, hide_traceback_content

_PHRASE = "напиши Ивану про отпуск"
_HOME = Path("/home/ann")


def _line(message: str, *args: object) -> str:
    return JsonFormatter().format(logging.LogRecord("core.x", logging.INFO, "x.py", 1, message, args, None))


@pytest.fixture
def log_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "assistant.jsonl"
    monkeypatch.setattr(report, "settings", _Settings(path))
    monkeypatch.setattr(environment, "detect_hardware", lambda: {"ram_gb": 16})
    return path


class _Settings:
    api_token = "the-api-token-value"
    bridge_token = "the-bridge-token-value"
    wordpress_token = "the-wordpress-token-value"

    def __init__(self, log_file: Path) -> None:
        self.log_file = log_file


def _open(content: bytes) -> tuple[dict[str, Any], str, str]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        logs = [name for name in archive.namelist() if name.startswith("logs/")]
        assert set(archive.namelist()) - set(logs) == {"README.txt", "report.json"}
        return (
            json.loads(archive.read("report.json")),
            "".join(archive.read(name).decode() for name in logs),
            archive.read("README.txt").decode(),
        )


def test_report_hides_phrases_unless_asked(log_file: Path) -> None:
    log_file.write_text(_line("STT transcribed: %r", _PHRASE) + "\n", encoding="utf-8")
    services = [ServiceHealth("gmail_poller", "failed", f"не смог '{_PHRASE}'")]

    hidden, hidden_logs, hidden_readme = _open(report.build_report(services, include_content=False))
    assert _PHRASE not in hidden_logs and _PHRASE not in json.dumps(hidden, ensure_ascii=False)
    assert "STT transcribed" in hidden_logs and "safe" not in json.loads(hidden_logs)
    assert hidden["services"][0]["state"] == "failed"
    assert "скрыто" in hidden_readme

    full, full_logs, full_readme = _open(report.build_report(services, include_content=True))
    assert _PHRASE in full_logs and full["content_included"] is True
    assert "ВКЛЮЧЕНЫ" in full_readme


def test_secrets_are_removed_even_with_phrases_included(log_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report, "read_key", lambda name: f"plain-{name}-key")
    text = "open the-api-token-value then plain-gemini_api-key for ann@example.com"
    log_file.write_text(json.dumps({"message": text}) + "\n", encoding="utf-8")
    _report, logs, _readme = _open(report.build_report([], include_content=True))
    assert json.loads(logs)["message"] == "open *** then *** for <почта>"


def test_one_failing_section_does_not_lose_the_report(log_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> dict[str, object]:
        raise OSError("disk gone")

    monkeypatch.setattr(environment, "describe_databases", broken)
    described, logs, _readme = _open(report.build_report([], include_content=False))
    assert described["storage"] == {"error": "OSError: disk gone"}
    assert described["system"]["python"]
    assert logs == ""


def test_config_never_shows_the_value_of_an_optional_setting() -> None:
    values: dict[str, Any] = {
        str(f.validation_alias): "leak-me" for f in EnvSettings.model_fields.values() if f.default is None
    }
    described = environment.describe_config(EnvSettings(**values))
    assert "leak-me" not in json.dumps(described)
    assert described["gemini_api_key"] == "set"
    assert described["port"] == 8756


def test_every_secret_setting_is_optional() -> None:
    for name, field in EnvSettings.model_fields.items():
        if is_secret_key(name) or name.endswith("_key"):
            assert field.default is None, name


def test_unparseable_lines_are_dropped(tmp_path: Path) -> None:
    path = tmp_path / "log.jsonl"
    path.write_text(f"2026 | INFO | {_PHRASE}\n" + _line("ok") + "\n[1]\n", encoding="utf-8")
    exported = export_logs(path, Cleaner([], _HOME), include_content=True)
    assert [json.loads(line)["message"] for line in exported.splitlines()] == ["ok"]


def test_rotated_files_are_joined_oldest_first_within_the_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "log.jsonl"
    for name, message in (("log.jsonl.2", "a"), ("log.jsonl.1", "b"), ("log.jsonl", "c")):
        (tmp_path / name).write_text(json.dumps({"message": message}) + "\n", encoding="utf-8")

    def messages() -> list[str]:
        exported = export_logs(path, Cleaner([], _HOME), include_content=True)
        return [json.loads(line)["message"] for line in exported.splitlines()]

    assert messages() == ["a", "b", "c"]
    monkeypatch.setattr(log_export, "MAX_LOG_BYTES", path.stat().st_size + 3)
    assert messages() == ["c"]


def test_cleaner_removes_personal_details() -> None:
    clean = Cleaner([], _HOME)
    assert clean("/home/ann/x /home/anna/y +380 67 123 45 67") == "~/x /home/anna/y <телефон>"


def test_traceback_keeps_code_and_hides_quoted_words() -> None:
    traceback = (
        'Traceback (most recent call last):\n  File "/app/my core/x.py", line 5, in run\n'
        '    raise ValueError("плохой ввод")\n'
        "ValueError: плохой ввод\n  input_value='мой секрет'"
    )
    hidden = hide_traceback_content(traceback)
    assert 'File "/app/my core/x.py", line 5' in hidden
    assert 'raise ValueError("плохой ввод")' in hidden
    assert "мой секрет" not in hidden


def test_api_returns_an_archive_and_the_overview(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(environment, "detect_hardware", lambda: {"ram_gb": 16})
    client = TestClient(app, headers={"X-Assistant-Token": settings.api_token})
    overview = client.get("/api/diagnostics").json()
    assert overview["app_version"] == environment.app_version() != "unknown"
    assert "voice_loop" in {service["name"] for service in overview["services"]}

    response = client.post("/api/diagnostics/report", json={})
    assert response.headers["content-type"] == "application/zip"
    described, _logs, _readme = _open(response.content)
    assert described["content_included"] is False
