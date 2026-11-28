from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import core.config as config
from core.main import app
from modules.network_access import http_api

client: TestClient = TestClient(app)
AUTH: dict[str, str] = {"X-Assistant-Token": config.settings.api_token}


def test_lan_access_is_off_without_settings_file(tmp_path: Path) -> None:
    assert config.read_lan_access_enabled(tmp_path / "missing.json") is False


@pytest.mark.parametrize("raw", ["not json", "[]", '{"lan_enabled": "yes"}', '{"lan_enabled": 1}', "{}"])
def test_malformed_settings_keep_lan_access_off(tmp_path: Path, raw: str) -> None:
    path: Path = tmp_path / "network_access.json"
    path.write_text(raw, encoding="utf-8")

    assert config.read_lan_access_enabled(path) is False


def test_lan_access_round_trip(tmp_path: Path) -> None:
    path: Path = tmp_path / "nested" / "network_access.json"

    config.write_lan_access_enabled(True, path)
    assert config.read_lan_access_enabled(path) is True
    config.write_lan_access_enabled(False, path)
    assert config.read_lan_access_enabled(path) is False


def test_bind_host_defaults_to_loopback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(config.BIND_HOST_ENV_VAR, raising=False)

    assert config.resolve_bind_host(tmp_path / "missing.json") == "127.0.0.1"


def test_bind_host_follows_lan_toggle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(config.BIND_HOST_ENV_VAR, raising=False)
    path: Path = tmp_path / "network_access.json"
    config.write_lan_access_enabled(True, path)

    assert config.resolve_bind_host(path) == "0.0.0.0"


def test_bind_host_env_overrides_toggle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.BIND_HOST_ENV_VAR, "192.168.0.5")

    assert config.resolve_bind_host(tmp_path / "missing.json") == "192.168.0.5"


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_new_token_file_is_owner_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NABVE_TEST_TOKEN", raising=False)
    path: Path = tmp_path / "token.txt"

    token: str = config._load_or_create_token(path, "NABVE_TEST_TOKEN")

    assert token and path.read_text(encoding="utf-8") == token
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_existing_token_file_is_tightened_and_reused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NABVE_TEST_TOKEN", raising=False)
    path: Path = tmp_path / "token.txt"
    path.write_text("stored-token\n", encoding="utf-8")
    path.chmod(0o664)

    assert config._load_or_create_token(path, "NABVE_TEST_TOKEN") == "stored-token"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_env_token_wins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NABVE_TEST_TOKEN", "from-env")

    assert config._load_or_create_token(tmp_path / "token.txt", "NABVE_TEST_TOKEN") == "from-env"
    assert not (tmp_path / "token.txt").exists()


def test_lan_api_reports_and_persists_toggle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path: Path = tmp_path / "network_access.json"
    monkeypatch.delenv(config.BIND_HOST_ENV_VAR, raising=False)
    monkeypatch.setattr(http_api, "read_lan_access_enabled", lambda: config.read_lan_access_enabled(path))
    monkeypatch.setattr(
        http_api, "write_lan_access_enabled", lambda enabled: config.write_lan_access_enabled(enabled, path)
    )
    monkeypatch.setattr(http_api, "lan_access_active", lambda: False)

    initial = client.get("/api/network/lan", headers=AUTH)
    enabled = client.put("/api/network/lan", headers=AUTH, json={"enabled": True})

    assert initial.json() == {"enabled": False, "active": False, "restart_required": False, "env_override": False}
    assert enabled.json() == {"enabled": True, "active": False, "restart_required": True, "env_override": False}
    assert config.read_lan_access_enabled(path) is True


def test_lan_api_reports_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.BIND_HOST_ENV_VAR, "0.0.0.0")
    monkeypatch.setattr(http_api, "read_lan_access_enabled", lambda: False)
    monkeypatch.setattr(http_api, "lan_access_active", lambda: True)

    state = client.get("/api/network/lan", headers=AUTH).json()

    assert state["env_override"] is True
    assert state["restart_required"] is False


def test_lan_api_requires_token() -> None:
    assert client.get("/api/network/lan").status_code == 401
    assert client.put("/api/network/lan", json={"enabled": True}).status_code == 401


def test_lan_api_rejects_malformed_body() -> None:
    assert client.put("/api/network/lan", headers=AUTH, json={"enabled": "maybe"}).status_code == 422
