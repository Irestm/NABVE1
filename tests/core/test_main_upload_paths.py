from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.main import app
from modules.custom_commands import http_api as custom_commands_http_api
from modules.custom_commands import service_layer as custom_commands_service_layer
from modules.custom_commands.uow import CustomCommandsUnitOfWork
from modules.wordpress_bridge import http_api as wordpress_http_api

client = TestClient(app)
AUTH = {"X-Assistant-Token": settings.api_token}


@pytest.fixture
def wordpress_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    upload_dir = tmp_path / "data" / "wordpress_uploads"
    monkeypatch.setattr(wordpress_http_api, "_WORDPRESS_UPLOAD_DIR", upload_dir)
    calls: list[list[str]] = []

    async def fake_run_upload_job(job_id: str, file_paths: list[str], *, rewrite_with_ai: bool = False) -> None:
        calls.append(file_paths)

    monkeypatch.setattr(wordpress_http_api.wordpress_service_layer, "run_upload_job", fake_run_upload_job)
    return upload_dir


@pytest.fixture
def custom_commands_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    attachments_dir = tmp_path / "data" / "custom_commands" / "attachments"
    monkeypatch.setattr(custom_commands_service_layer, "ATTACHMENTS_DIR", attachments_dir)
    db_path = tmp_path / "assistant.db"
    monkeypatch.setattr(custom_commands_http_api, "CustomCommandsUnitOfWork", lambda: CustomCommandsUnitOfWork(db_path))
    monkeypatch.setattr(custom_commands_http_api.custom_commands_registry, "refresh", lambda: None)
    return attachments_dir


def _files_under(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*") if path.is_file())


@pytest.mark.parametrize("filename", ["../../plugins/evil.py", "..\\..\\plugins\\evil.py", "/tmp/evil.py"])
def test_wordpress_upload_keeps_traversal_filename_inside_job_dir(
    wordpress_dir: Path, tmp_path: Path, filename: str
) -> None:
    response = client.post(
        "/api/wordpress/upload",
        data={"site_url": "https://wp.example"},
        files=[("files", (filename, b"print('pwned')", "text/x-python"))],
        headers=AUTH,
    )

    assert response.status_code == 200
    job_id = response.json()["job_id"]
    saved = wordpress_dir.resolve() / job_id / "evil.py"
    assert _files_under(tmp_path) == [saved]
    assert saved.read_bytes() == b"print('pwned')"


def test_wordpress_upload_rejects_dot_dot_filename(wordpress_dir: Path, tmp_path: Path) -> None:
    response = client.post(
        "/api/wordpress/upload",
        data={"site_url": "https://wp.example"},
        files=[("files", ("..", b"x", "application/octet-stream"))],
        headers=AUTH,
    )

    assert response.status_code == 400
    assert _files_under(tmp_path) == []


def test_custom_command_upload_keeps_traversal_filename_inside_attachments(
    custom_commands_dirs: Path, tmp_path: Path
) -> None:
    response = client.post(
        "/api/custom_commands",
        data={"trigger_phrase": "сыграй трек", "action_type": "play_audio"},
        files={"file": ("../../../plugins/evil.py", b"print('pwned')", "audio/mpeg")},
        headers=AUTH,
    )

    assert response.status_code == 200
    saved = [path for path in _files_under(tmp_path) if path.name != "assistant.db"]
    assert len(saved) == 1
    assert saved[0].name == "evil.py"
    assert saved[0].parent.parent == custom_commands_dirs.resolve()


def test_custom_command_update_rejects_traversal_command_id(custom_commands_dirs: Path, tmp_path: Path) -> None:
    response = client.post(
        "/api/custom_commands",
        data={"trigger_phrase": "сыграй трек", "action_type": "play_audio", "command_id": "../../plugins"},
        files={"file": ("evil.py", b"print('pwned')", "audio/mpeg")},
        headers=AUTH,
    )

    assert response.status_code == 400
    assert [path for path in _files_under(tmp_path) if path.name != "assistant.db"] == []
