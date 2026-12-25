from __future__ import annotations

import dataclasses
import io
import subprocess
import zipfile
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

import core.main as main_module
from core.api import system as system_api
from core.config import settings
from core.dispatcher import CommandDispatcher
from core.main import app
from core.state import state_manager
from modules.conversation_log import conversation_log
from modules.delayed_execution import http_api as delayed_http_api
from modules.delayed_execution.domain import DelayedCommand
from modules.delayed_execution.uow import DelayedExecutionUnitOfWork
from modules.integrations import packager
from tests.app_state import AppStateSetter

client: TestClient = TestClient(app)
lenient_client: TestClient = TestClient(app, raise_server_exceptions=False)
AUTH: dict[str, str] = {"X-Assistant-Token": settings.api_token}


class Handlers:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def make(self, name: str, result: dict[str, Any] | Exception) -> Callable[[dict[str, Any]], Any]:
        async def handler(params: dict[str, Any]) -> dict[str, Any]:
            self.calls.append((name, params))
            if isinstance(result, Exception):
                raise result
            return result

        return handler


@pytest.fixture
def handlers(app_state: AppStateSetter) -> Handlers:
    registry: Handlers = Handlers()
    fake: CommandDispatcher = CommandDispatcher(confirmation_ttl_seconds=60)
    fake.register("shutdown", registry.make("shutdown", {}), dangerous=True, description="Выключить")
    fake.register("set_power_profile", registry.make("set_power_profile", {"message": "Профиль изменён."}))
    fake.register("test_unlisted", registry.make("test_unlisted", {}), description="без UI")
    fake.register("test_broken", registry.make("test_broken", ValueError("Сломалось по-русски.")))
    fake.register("test_crash", registry.make("test_crash", KeyError("internal")))
    app_state("dispatcher", fake)
    return registry


def test_list_commands_returns_sorted_descriptors_with_danger_flag(handlers: Handlers) -> None:
    response = client.get("/api/commands", headers=AUTH)

    assert response.status_code == 200
    body: list[dict[str, Any]] = response.json()
    assert [item["name"] for item in body] == sorted(item["name"] for item in body)
    by_name: dict[str, dict[str, Any]] = {item["name"]: item for item in body}
    assert by_name["shutdown"]["dangerous"] is True
    assert by_name["shutdown"]["description"] == "Выключить"
    assert by_name["test_unlisted"]["dangerous"] is False


def test_command_ui_lists_only_commands_with_metadata(handlers: Handlers) -> None:
    response = client.get("/api/commands/ui", headers=AUTH)

    assert response.status_code == 200
    by_name: dict[str, dict[str, Any]] = {item["name"]: item for item in response.json()}
    assert set(by_name) == {"shutdown", "set_power_profile"}
    assert by_name["shutdown"]["label"] == "Выключить ПК"
    assert by_name["shutdown"]["icon"] == "Power"
    assert by_name["shutdown"]["group"] == "power"
    assert by_name["shutdown"]["dangerous"] is True
    assert by_name["shutdown"]["params_schema"] is None
    fields: list[dict[str, Any]] = by_name["set_power_profile"]["params_schema"]
    assert fields[0]["name"] == "mode"
    assert fields[0]["type"] == "select"
    assert "Сбалансированный" in fields[0]["options"]


def test_run_safe_command_executes_with_params(handlers: Handlers) -> None:
    response = client.post("/api/command", json={"command": "set_power_profile", "params": {"mode": "x"}}, headers=AUTH)

    assert response.status_code == 200
    assert response.json()["status"] == "executed"
    assert response.json()["message"] == "Профиль изменён."
    assert handlers.calls == [("set_power_profile", {"mode": "x"})]


def test_run_dangerous_command_requires_confirmation(handlers: Handlers) -> None:
    response = client.post("/api/command", json={"command": "shutdown"}, headers=AUTH)

    body: dict[str, Any] = response.json()
    assert body["status"] == "confirmation_required"
    assert body["token"]
    assert handlers.calls == []


def test_confirm_appends_outcome_to_conversation_log(handlers: Handlers) -> None:
    token: str = client.post("/api/command", json={"command": "shutdown"}, headers=AUTH).json()["token"]

    response = client.post("/api/command/confirm", json={"token": token, "approved": False}, headers=AUTH)

    assert response.json()["status"] == "cancelled"
    assert [(turn.role, turn.text) for turn in conversation_log.recent(5)] == [("assistant", "Команда отменена.")]
    assert handlers.calls == []


def test_run_unknown_command_is_404(handlers: Handlers) -> None:
    response = client.post("/api/command", json={"command": "rm_rf"}, headers=AUTH)

    assert response.status_code == 404


@pytest.mark.parametrize("payload", [{}, {"command": ""}, {"command": "shutdown", "params": [1, 2]}])
def test_run_command_with_invalid_body_is_422(handlers: Handlers, payload: dict[str, Any]) -> None:
    response = client.post("/api/command", json=payload, headers=AUTH)

    assert response.status_code == 422
    assert handlers.calls == []


def test_handler_business_error_is_reported_verbatim(handlers: Handlers) -> None:
    response = client.post("/api/command", json={"command": "test_broken"}, headers=AUTH)

    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert response.json()["message"] == "Сломалось по-русски."


def test_handler_unexpected_error_is_reported_generically(handlers: Handlers) -> None:
    response = client.post("/api/command", json={"command": "test_crash"}, headers=AUTH)

    assert response.json()["status"] == "failed"
    assert "internal" not in response.json()["message"]


@pytest.fixture
def delayed_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[], DelayedExecutionUnitOfWork]:
    db_path: Path = tmp_path / "assistant.db"

    def factory() -> DelayedExecutionUnitOfWork:
        return DelayedExecutionUnitOfWork(db_path)

    monkeypatch.setattr(delayed_http_api, "DelayedExecutionUnitOfWork", factory)
    return factory


def _schedule(factory: Callable[[], DelayedExecutionUnitOfWork], name: str, minutes: int) -> int:
    uow: DelayedExecutionUnitOfWork = factory()
    with uow:
        new_id: int = uow.commands.add(
            DelayedCommand(
                command_name=name,
                command_params={},
                run_at=datetime.now() + timedelta(minutes=minutes),
                original_text=f"{name} через {minutes} минут",
            )
        )
        uow.commit()
    return new_id


def test_delayed_lists_pending_soonest_first(delayed_db: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    late: int = _schedule(delayed_db, "shutdown", 60)
    soon: int = _schedule(delayed_db, "open_app", 5)

    response = client.get("/api/delayed", headers=AUTH)

    assert response.status_code == 200
    body: list[dict[str, Any]] = response.json()
    assert [item["id"] for item in body] == [soon, late]
    assert body[0]["command_name"] == "open_app"
    assert body[0]["original_text"] == "open_app через 5 минут"
    assert datetime.fromisoformat(body[0]["run_at"]) < datetime.fromisoformat(body[1]["run_at"])


def test_delayed_cancel_removes_task_and_second_cancel_fails(
    delayed_db: Callable[[], DelayedExecutionUnitOfWork],
) -> None:
    task_id: int = _schedule(delayed_db, "shutdown", 60)

    first = client.post(f"/api/delayed/{task_id}/cancel", headers=AUTH)
    second = client.post(f"/api/delayed/{task_id}/cancel", headers=AUTH)

    assert first.json()["status"] == "executed"
    assert second.json()["status"] == "failed"
    assert client.get("/api/delayed", headers=AUTH).json() == []


def test_delayed_cancel_unknown_task_fails(delayed_db: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    response = client.post("/api/delayed/999/cancel", headers=AUTH)

    assert response.status_code == 200
    assert response.json()["status"] == "failed"


def test_delayed_cancel_with_non_integer_id_is_422(delayed_db: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    assert client.post("/api/delayed/abc/cancel", headers=AUTH).status_code == 422


class PreviewSpy:
    def __init__(self) -> None:
        self.enabled: list[bool] = []
        self.jpeg: bytes | None = None


@pytest.fixture
def preview(monkeypatch: pytest.MonkeyPatch) -> PreviewSpy:
    spy: PreviewSpy = PreviewSpy()
    monkeypatch.setattr(main_module.gesture_controller, "set_preview_enabled", spy.enabled.append)
    monkeypatch.setattr(main_module.gesture_controller, "render_preview_jpeg", lambda: spy.jpeg)
    return spy


@pytest.mark.parametrize("body,expected", [({"enabled": True}, True), ({"enabled": 0}, False), ({}, False)])
def test_gesture_preview_toggle(preview: PreviewSpy, body: dict[str, Any], expected: bool) -> None:
    response = client.post("/api/gesture/preview_enabled", json=body, headers=AUTH)

    assert response.status_code == 200
    assert response.json() == {"enabled": expected}
    assert preview.enabled == [expected]


@pytest.mark.parametrize("raw", [b"[true]", b"not json"])
def test_gesture_preview_toggle_rejects_malformed_body_with_4xx(preview: PreviewSpy, raw: bytes) -> None:
    response = lenient_client.post(
        "/api/gesture/preview_enabled", content=raw, headers={**AUTH, "Content-Type": "application/json"}
    )

    assert 400 <= response.status_code < 500
    assert preview.enabled == []


def test_gesture_preview_is_204_without_frame(preview: PreviewSpy) -> None:
    response = client.get("/api/gesture/preview", headers=AUTH)

    assert response.status_code == 204
    assert response.content == b""


def test_gesture_preview_returns_uncached_jpeg(preview: PreviewSpy) -> None:
    preview.jpeg = b"\xff\xd8jpeg"

    response = client.get("/api/gesture/preview", headers=AUTH)

    assert response.status_code == 200
    assert response.content == b"\xff\xd8jpeg"
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "no-store"


def test_ui_visibility_request_is_consumed_once() -> None:
    state_manager.consume_ui_visibility_request()
    state_manager.request_ui_visibility("show")

    first = client.get("/api/ui/visibility_request", headers=AUTH)
    second = client.get("/api/ui/visibility_request", headers=AUTH)

    assert first.json() == {"action": "show"}
    assert second.json() == {"action": None}


def test_ui_image_request_is_consumed_once() -> None:
    state_manager.consume_image_request()
    state_manager.request_image("<svg/>")

    first = client.get("/api/ui/image_request", headers=AUTH)
    second = client.get("/api/ui/image_request", headers=AUTH)

    assert first.json() == {"svg": "<svg/>"}
    assert second.json() == {"svg": None}


def test_lan_url_embeds_lan_ip_port_and_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(system_api, "detect_lan_ip", lambda: "192.168.1.77")
    monkeypatch.setattr(system_api.network_http_api, "lan_access_active", lambda: True)

    response = client.get("/api/lan_url", headers=AUTH)

    assert response.status_code == 200
    assert response.json() == {"url": f"http://192.168.1.77:{settings.port}/?token={settings.api_token}"}


def test_lan_url_is_409_when_lan_access_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(system_api.network_http_api, "lan_access_active", lambda: False)

    response = client.get("/api/lan_url", headers=AUTH)

    assert response.status_code == 409
    assert settings.api_token not in response.text


def test_lan_url_requires_auth() -> None:
    response = client.get("/api/lan_url")

    assert response.status_code == 401
    assert settings.api_token not in response.text


@pytest.fixture
def figma_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory: Path = tmp_path / "figma_plugin"
    directory.mkdir()
    (directory / "manifest.json").write_text('{"name": "test"}', encoding="utf-8")
    (directory / "ui.html").write_text('const WS_TOKEN = "REPLACE_WITH_YOUR_ASSISTANT_API_TOKEN";', encoding="utf-8")
    monkeypatch.setattr(packager, "_FIGMA_DIR", directory)
    return directory


def test_figma_plugin_download_is_zip_with_token(figma_dir: Path) -> None:
    (figma_dir / "code.js").write_text("// built", encoding="utf-8")

    response = client.get("/api/integrations/figma/plugin.zip", headers=AUTH)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert "jarvis-figma-plugin.zip" in response.headers["content-disposition"]
    archive: zipfile.ZipFile = zipfile.ZipFile(io.BytesIO(response.content))
    assert sorted(archive.namelist()) == ["figma_plugin/code.js", "figma_plugin/manifest.json", "figma_plugin/ui.html"]
    assert settings.bridge_token in archive.read("figma_plugin/ui.html").decode("utf-8")


def test_figma_plugin_download_without_npm_is_500_with_reason(figma_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(packager.shutil, "which", lambda _name: None)

    response = client.get("/api/integrations/figma/plugin.zip", headers=AUTH)

    assert response.status_code == 500
    assert "npm" in response.json()["detail"]


def test_figma_plugin_download_with_failed_npm_install_is_500_with_reason(
    figma_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if kwargs.get("check"):
            raise subprocess.CalledProcessError(1, args, "", "npm ERR! network")
        return subprocess.CompletedProcess(args, 1, "", "npm ERR!")

    monkeypatch.setattr(packager.shutil, "which", lambda _name: "/usr/bin/npm")
    monkeypatch.setattr(packager.subprocess, "run", failing_run)

    response = lenient_client.get("/api/integrations/figma/plugin.zip", headers=AUTH)

    assert response.status_code == 500
    assert "Figma" in response.json()["detail"]


def test_wordpress_and_blender_downloads_are_zips(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(packager, "detect_lan_ip", lambda: "192.168.1.50")

    wordpress = client.get("/api/integrations/wordpress/plugin.zip", headers=AUTH)
    blender = client.get("/api/integrations/blender/addon.zip", headers=AUTH)

    assert wordpress.status_code == 200
    assert blender.status_code == 200
    assert zipfile.ZipFile(io.BytesIO(wordpress.content)).namelist()
    assert all(
        name.startswith("jarvis_voice_control/") for name in zipfile.ZipFile(io.BytesIO(blender.content)).namelist()
    )


def test_integration_downloads_require_auth() -> None:
    for path in (
        "/api/integrations/figma/plugin.zip",
        "/api/integrations/wordpress/plugin.zip",
        "/api/integrations/blender/addon.zip",
    ):
        assert client.get(path).status_code == 401


class LifecycleLog:
    def __init__(self) -> None:
        self.events: list[str] = []

    def mark(self, name: str) -> Callable[..., None]:
        def record(*args: object, **kwargs: object) -> None:
            self.events.append(name)

        return record


class FakeStoppable:
    def __init__(self, log: LifecycleLog, name: str) -> None:
        self.stop: Callable[..., None] = log.mark(name)


class FakeService:
    last_error: str | None = None

    def __init__(self, log: LifecycleLog, name: str) -> None:
        self._log: LifecycleLog = log
        self._name: str = name
        self.is_running: bool = False

    def start(self) -> None:
        self._log.events.append(f"{self._name}.start")
        self.is_running = True

    def stop(self) -> None:
        self._log.events.append(f"{self._name}.stop")
        self.is_running = False


class FakeProviderManager:
    def __init__(self, log: LifecycleLog) -> None:
        self._log: LifecycleLog = log

    async def close_all(self) -> None:
        self._log.events.append("providers.close_all")


@pytest.fixture
def lifecycle(monkeypatch: pytest.MonkeyPatch) -> LifecycleLog:
    log: LifecycleLog = LifecycleLog()
    monkeypatch.setattr(main_module, "settings", dataclasses.replace(settings, voice_autostart=True))
    monkeypatch.setattr(
        main_module, "install_supervised_child_guard", lambda: FakeStoppable(log, "parent_watcher.stop")
    )
    monkeypatch.setattr(main_module.conversation_log, "clear", log.mark("conversation_log.clear"))
    monkeypatch.setattr(main_module.gesture_controller, "bind_loop", log.mark("gesture.bind_loop"))
    monkeypatch.setattr(main_module.gesture_cursor_zoom, "recover_if_stale", log.mark("cursor_zoom.recover"))
    for name in main_module.background_services.names:
        monkeypatch.setitem(main_module.background_services._services, name, FakeService(log, name))
    monkeypatch.setattr(main_module.meeting_service_layer, "recover_after_restart", log.mark("meetings.recover"))
    monkeypatch.setattr(main_module.meeting_service_layer, "cleanup_orphaned_directories", log.mark("meetings.cleanup"))

    async def connect_all() -> None:
        log.events.append("telegram.connect_all")

    async def close_session() -> None:
        log.events.append("youtube.close_session")

    monkeypatch.setattr(main_module.telegram_client_manager, "connect_all_stored_accounts", connect_all)
    monkeypatch.setattr(main_module, "stop_all_audio", log.mark("audio.stop"))
    monkeypatch.setattr(main_module, "get_provider_manager", lambda: FakeProviderManager(log))
    monkeypatch.setattr(main_module.youtube_browser_control, "close_session", close_session)
    monkeypatch.setattr(main_module.virtual_display, "stop", log.mark("virtual_display.stop"))
    return log


def test_lifespan_starts_and_stops_every_service(lifecycle: LifecycleLog) -> None:
    with TestClient(app) as running:
        startup: list[str] = list(lifecycle.events)
        services = {entry["name"]: entry for entry in running.get("/api/status", headers=AUTH).json()["services"]}

    assert set(services) == set(main_module.background_services.names)
    assert services["reminder_checker"] == {"name": "reminder_checker", "state": "running", "error": None}
    assert services["gpu_worker"]["state"] == "stopped"

    shutdown: list[str] = lifecycle.events[len(startup) :]
    for expected in (
        "conversation_log.clear",
        "gesture.bind_loop",
        "cursor_zoom.recover",
        "voice_loop.start",
        "reminder_checker.start",
        "delayed_command_runner.start",
        "hardware_monitor.start",
        "recording_processor.start",
        "recording_transcriber.start",
        "messaging_snooze_checker.start",
        "gmail_poller.start",
        "telegram.connect_all",
    ):
        assert expected in startup
    assert startup.index("telegram.connect_all") < startup.index("telegram_outbound_poller.start")
    assert startup.index("meetings.recover") < startup.index("recording_processor.start")
    assert startup.index("meetings.cleanup") < startup.index("recording_transcriber.start")
    for expected in (
        "parent_watcher.stop",
        "voice_loop.stop",
        "audio.stop",
        "reminder_checker.stop",
        "delayed_command_runner.stop",
        "gesture_controller.stop",
        "plugin_gap_promotion.stop",
        "plugin_hot_reload.stop",
        "hardware_monitor.stop",
        "recording_processor.stop",
        "recording_transcriber.stop",
        "messaging_snooze_checker.stop",
        "gmail_poller.stop",
        "telegram_outbound_poller.stop",
        "gpu_worker.stop",
        "providers.close_all",
        "youtube.close_session",
        "virtual_display.stop",
    ):
        assert expected in shutdown


def test_lifespan_skips_voice_autostart_when_disabled(lifecycle: LifecycleLog, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main_module, "settings", dataclasses.replace(settings, voice_autostart=False))

    with TestClient(app):
        pass

    assert "voice_loop.start" not in lifecycle.events
    assert "reminder_checker.start" in lifecycle.events
