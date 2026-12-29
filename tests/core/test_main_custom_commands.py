from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from core.api.deps import get_dispatcher
from core.config import settings
from core.main import app
from core.models import CommandResponse, CommandStatus
from modules.custom_commands import http_api
from modules.custom_commands import service_layer as custom_commands_service_layer
from modules.custom_commands.uow import CustomCommandsUnitOfWork

client: TestClient = TestClient(app)
AUTH: dict[str, str] = {"X-Assistant-Token": settings.api_token}
URL: str = "/api/custom_commands"


class RefreshCounter:
    def __init__(self) -> None:
        self.calls: int = 0

    def __call__(self) -> None:
        self.calls += 1


@pytest.fixture
def attachments_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root: Path = tmp_path / "data" / "custom_commands" / "attachments"
    monkeypatch.setattr(custom_commands_service_layer, "ATTACHMENTS_DIR", root)
    db_path: Path = tmp_path / "assistant.db"
    monkeypatch.setattr(http_api, "CustomCommandsUnitOfWork", lambda: CustomCommandsUnitOfWork(db_path))
    return root


@pytest.fixture
def refresh(monkeypatch: pytest.MonkeyPatch) -> RefreshCounter:
    counter: RefreshCounter = RefreshCounter()
    monkeypatch.setattr(http_api.custom_commands_registry, "refresh", counter)
    return counter


def _files_under(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*") if path.is_file() and path.suffix != ".db")


def _create(data: dict[str, str], files: dict[str, Any] | None = None) -> Any:
    return client.post(URL, data=data, files=files, headers=AUTH)


def _list_ids() -> list[str]:
    response = client.get(URL, headers=AUTH)
    assert response.status_code == 200
    return [command["id"] for command in response.json()["commands"]]


def test_create_open_link_returns_the_command_and_refreshes_registry(
    attachments_dir: Path, refresh: RefreshCounter
) -> None:
    response = _create({"trigger_phrase": "открой почту", "action_type": "open_link", "url": "https://mail.example"})

    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["trigger_phrase"] == "открой почту"
    assert body["action_type"] == "open_link"
    assert body["action_payload"] == {"url": "https://mail.example"}
    assert body["id"]
    assert refresh.calls == 1
    assert _list_ids() == [body["id"]]


def test_create_launch_app_and_text_instruction_store_their_payloads(
    attachments_dir: Path, refresh: RefreshCounter
) -> None:
    launch = _create(
        {"trigger_phrase": "запусти редактор", "action_type": "launch_app", "executable_path": "/usr/bin/gedit"}
    )
    instruction = _create({"trigger_phrase": "утро", "action_type": "text_instruction", "instruction": "какая погода"})

    assert launch.status_code == 200
    assert launch.json()["action_payload"] == {"executable_path": "/usr/bin/gedit"}
    assert instruction.status_code == 200
    assert instruction.json()["action_payload"] == {"instruction": "какая погода"}
    assert sorted(_list_ids()) == sorted([launch.json()["id"], instruction.json()["id"]])


@pytest.mark.parametrize(
    "data",
    [
        {"trigger_phrase": "x", "action_type": "teleport"},
        {"trigger_phrase": "x", "action_type": "open_link"},
        {"trigger_phrase": "x", "action_type": "open_link", "url": "javascript:alert(1)"},
        {"trigger_phrase": "x", "action_type": "open_link", "url": "file:///etc/passwd"},
        {"trigger_phrase": "x", "action_type": "open_link", "url": "ftp://example.com"},
        {"trigger_phrase": "x", "action_type": "open_link", "url": "example.com"},
        {"trigger_phrase": "x", "action_type": "launch_app"},
        {"trigger_phrase": "x", "action_type": "text_instruction"},
        {"trigger_phrase": "x", "action_type": "play_audio"},
        {"trigger_phrase": "x", "action_type": "open_media", "media_type": "gif"},
        {"trigger_phrase": "x", "action_type": "open_media", "media_type": "photo"},
    ],
)
def test_create_rejects_incomplete_or_invalid_payload_with_400(
    attachments_dir: Path, refresh: RefreshCounter, data: dict[str, str]
) -> None:
    response = _create(data)

    assert response.status_code == 400
    assert refresh.calls == 0
    assert _list_ids() == []


def test_create_without_required_form_fields_is_422(attachments_dir: Path, refresh: RefreshCounter) -> None:
    response = _create({"action_type": "open_link", "url": "https://x.example"})

    assert response.status_code == 422


def test_create_play_audio_saves_attachment_under_command_dir(attachments_dir: Path, refresh: RefreshCounter) -> None:
    response = _create(
        {"trigger_phrase": "сыграй гимн", "action_type": "play_audio"},
        files={"file": ("anthem.mp3", b"ID3-bytes", "audio/mpeg")},
    )

    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    saved: Path = attachments_dir.resolve() / body["id"] / "anthem.mp3"
    assert Path(body["action_payload"]["file_path"]) == saved
    assert saved.read_bytes() == b"ID3-bytes"


def test_create_open_media_keeps_media_type_and_file(attachments_dir: Path, refresh: RefreshCounter) -> None:
    response = _create(
        {"trigger_phrase": "покажи кота", "action_type": "open_media", "media_type": "photo"},
        files={"file": ("cat.jpg", b"jpeg", "image/jpeg")},
    )

    assert response.status_code == 200
    payload: dict[str, Any] = response.json()["action_payload"]
    assert payload["media_type"] == "photo"
    assert Path(payload["file_path"]).name == "cat.jpg"


def test_update_without_new_file_keeps_existing_attachment(attachments_dir: Path, refresh: RefreshCounter) -> None:
    created = _create(
        {"trigger_phrase": "сыграй гимн", "action_type": "play_audio"},
        files={"file": ("anthem.mp3", b"ID3", "audio/mpeg")},
    ).json()

    response = _create({"trigger_phrase": "гимн", "action_type": "play_audio", "command_id": created["id"]})

    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["id"] == created["id"]
    assert body["trigger_phrase"] == "гимн"
    assert body["action_payload"]["file_path"] == created["action_payload"]["file_path"]
    assert refresh.calls == 2


def test_update_changes_action_type_and_payload(attachments_dir: Path, refresh: RefreshCounter) -> None:
    created = _create({"trigger_phrase": "сайт", "action_type": "open_link", "url": "https://a.example"}).json()

    response = _create(
        {
            "trigger_phrase": "сайт",
            "action_type": "launch_app",
            "executable_path": "/usr/bin/firefox",
            "command_id": created["id"],
        }
    )

    assert response.status_code == 200
    assert response.json()["action_type"] == "launch_app"
    assert response.json()["action_payload"] == {"executable_path": "/usr/bin/firefox"}


def test_update_with_unsafe_link_is_400_and_keeps_old_url(attachments_dir: Path, refresh: RefreshCounter) -> None:
    created = _create({"trigger_phrase": "сайт", "action_type": "open_link", "url": "https://a.example"}).json()

    response = _create(
        {
            "trigger_phrase": "сайт",
            "action_type": "open_link",
            "url": "javascript:alert(1)",
            "command_id": created["id"],
        }
    )

    assert response.status_code == 400
    assert refresh.calls == 1
    listed = client.get(URL, headers=AUTH).json()["commands"]
    assert listed[0]["action_payload"] == {"url": "https://a.example"}


def test_update_unknown_command_is_404(attachments_dir: Path, refresh: RefreshCounter) -> None:
    response = _create(
        {"trigger_phrase": "x", "action_type": "open_link", "url": "https://x.example", "command_id": "deadbeef"}
    )

    assert response.status_code == 404
    assert refresh.calls == 0


def test_update_play_audio_of_unknown_command_without_file_is_400(
    attachments_dir: Path, refresh: RefreshCounter
) -> None:
    response = _create({"trigger_phrase": "x", "action_type": "play_audio", "command_id": "deadbeef"})

    assert response.status_code == 400


@pytest.mark.parametrize("command_id", ["..", ".", "a/b", "..\\..\\evil", "/etc", "x/../../y"])
def test_update_with_unsafe_command_id_and_file_is_400_and_writes_nothing(
    attachments_dir: Path, refresh: RefreshCounter, tmp_path: Path, command_id: str
) -> None:
    response = _create(
        {"trigger_phrase": "x", "action_type": "play_audio", "command_id": command_id},
        files={"file": ("evil.py", b"print('pwned')", "audio/mpeg")},
    )

    assert response.status_code == 400
    assert _files_under(tmp_path) == []
    assert refresh.calls == 0


@pytest.mark.parametrize("filename", ["..", "dir/..", "..\\.."])
def test_create_with_unsafe_filename_is_400_and_creates_no_row(
    attachments_dir: Path, refresh: RefreshCounter, tmp_path: Path, filename: str
) -> None:
    response = _create(
        {"trigger_phrase": "x", "action_type": "play_audio"},
        files={"file": (filename, b"data", "audio/mpeg")},
    )

    assert response.status_code == 400
    assert _files_under(tmp_path) == []
    assert _list_ids() == []


def test_delete_removes_row_and_attachment_dir(attachments_dir: Path, refresh: RefreshCounter) -> None:
    created = _create(
        {"trigger_phrase": "сыграй гимн", "action_type": "play_audio"},
        files={"file": ("anthem.mp3", b"ID3", "audio/mpeg")},
    ).json()
    command_dir: Path = attachments_dir / created["id"]
    assert command_dir.is_dir()

    response = client.delete(f"{URL}/{created['id']}", headers=AUTH)

    assert response.status_code == 200
    assert response.json() == {"removed": True}
    assert not command_dir.exists()
    assert _list_ids() == []
    assert refresh.calls == 2


def test_delete_unknown_command_is_404(attachments_dir: Path, refresh: RefreshCounter) -> None:
    response = client.delete(f"{URL}/deadbeef", headers=AUTH)

    assert response.status_code == 404
    assert refresh.calls == 0


def test_delete_with_traversal_like_id_touches_nothing_outside(
    attachments_dir: Path, refresh: RefreshCounter, tmp_path: Path
) -> None:
    victim: Path = attachments_dir.parent / "victim.txt"
    victim.parent.mkdir(parents=True, exist_ok=True)
    victim.write_text("keep", encoding="utf-8")

    response = client.delete(f"{URL}/..%5C..%5Cvictim.txt", headers=AUTH)

    assert response.status_code == 404
    assert victim.read_text(encoding="utf-8") == "keep"


def test_delete_attachments_refuses_unsafe_command_id(attachments_dir: Path) -> None:
    victim_dir: Path = attachments_dir.parent / "victim"
    victim_dir.mkdir(parents=True)
    (victim_dir / "keep.txt").write_text("keep", encoding="utf-8")
    custom_commands_service_layer._delete_attachments("../victim")

    assert (victim_dir / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_custom_commands_require_auth(attachments_dir: Path) -> None:
    assert client.get(URL).status_code == 401
    assert client.post(URL, data={"trigger_phrase": "x", "action_type": "open_link", "url": "u"}).status_code == 401
    assert client.delete(f"{URL}/abc").status_code == 401


def _run(command_id: str, approved: bool = False) -> Any:
    return client.post(f"{URL}/{command_id}/run", json={"approved": approved, "language": "ru"}, headers=AUTH)


@pytest.fixture
def confirmation(monkeypatch: pytest.MonkeyPatch) -> dict[str, bool]:
    setting: dict[str, bool] = {"on": False}
    monkeypatch.setattr(http_api.custom_commands_registry, "requires_confirmation", lambda: setting["on"])
    return setting


def test_run_unknown_command_is_404(attachments_dir: Path, refresh: RefreshCounter) -> None:
    assert _run("missing").status_code == 404


def test_run_app_waits_for_approval_only_when_the_setting_is_on(
    attachments_dir: Path, refresh: RefreshCounter, confirmation: dict[str, bool]
) -> None:
    created = _create({"trigger_phrase": "игра", "action_type": "launch_app", "executable_path": "/opt/game"}).json()
    ran: list[str] = []

    async def fake_dispatch(name: str, params: dict[str, Any]) -> CommandResponse:
        ran.append(name)
        return CommandResponse(status=CommandStatus.EXECUTED, command=name, message="готово")

    app.dependency_overrides[get_dispatcher] = lambda: SimpleNamespace(dispatch=fake_dispatch)
    try:
        confirmation["on"] = True
        asked = _run(created["id"]).json()
        assert (asked["status"], asked["token"], asked["message"]) == (
            "confirmation_required",
            None,
            "Выполнить «игра»?",
        )
        assert ran == []
        assert _run(created["id"], approved=True).json()["message"] == "готово"
        confirmation["on"] = False
        assert _run(created["id"]).json()["status"] == "executed"
    finally:
        app.dependency_overrides.pop(get_dispatcher)
    assert ran == [f"custom_{created['id']}"] * 2


def test_run_text_instruction_goes_through_the_text_pipeline(
    attachments_dir: Path,
    refresh: RefreshCounter,
    confirmation: dict[str, bool],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created = _create(
        {"trigger_phrase": "погода", "action_type": "text_instruction", "instruction": "погода в Киеве"}
    ).json()
    asked: list[tuple[str, bool]] = []

    async def fake_query(_dispatcher: Any, text: str, language: str, *, match_custom: bool) -> Any:
        asked.append((text, match_custom))
        return SimpleNamespace(status=None, reply_text="Солнечно.", token=None)

    monkeypatch.setattr(http_api.web_pipeline, "process_text_query", fake_query)
    body = _run(created["id"]).json()
    assert (body["status"], body["message"]) == ("executed", "Солнечно.")
    assert asked == [("погода в Киеве", False)]
