from __future__ import annotations

import re
from pathlib import Path

import pytest

from core.env import EnvSettings, InvalidEnvironmentError, load_env
from modules.ai_bridge.providers.keys import KEY_SPECS

_ROOT: Path = Path(__file__).resolve().parents[2]
_ENV_READ: re.Pattern[str] = re.compile(r"\bos\.(?:environ|getenv)\b|from os import .*\b(?:environ|getenv)\b")
_PROCESS_ENV_OWNERS: frozenset[str] = frozenset(
    {
        "core/bridge_auth.py",
        "core/gpu_worker/client.py",
        "core/gpu_worker/server.py",
        "core/lifecycle/shutdown.py",
        "core/watchdog/supervisor.py",
        "modules/ai_bridge/providers/anthropic_subscription.py",
        "modules/ai_bridge/providers/experimental/base.py",
        "modules/app_catalog/linux.py",
        "modules/app_catalog/windows.py",
        "modules/diagnostics/environment.py",
        "modules/gesture_control/cursor_controller.py",
        "modules/plugin_agent/sandbox_runner.py",
    }
)


def _aliases() -> set[str]:
    return {str(field.validation_alias) for field in EnvSettings.model_fields.values()}


def _example_entries() -> dict[str, str]:
    text: str = (_ROOT / ".env.example").read_text(encoding="utf-8")
    return dict(re.findall(r"^(?:# )?([A-Z][A-Z0-9_]*)=(.*)$", text, flags=re.MULTILINE))


def test_environment_is_read_only_by_settings_and_process_code() -> None:
    readers: set[str] = {
        path.relative_to(_ROOT).as_posix()
        for package in ("core", "modules")
        for path in (_ROOT / package).rglob("*.py")
        if _ENV_READ.search(path.read_text(encoding="utf-8"))
    }

    assert readers == _PROCESS_ENV_OWNERS


def test_env_example_documents_every_setting() -> None:
    docker_only: set[str] = {"UID", "GID", "TORCH_INDEX_URL"}

    assert set(_example_entries()) - docker_only == _aliases()


def test_env_example_values_are_the_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in _aliases():
        monkeypatch.delenv(name, raising=False)
    defaults: EnvSettings = load_env()
    entries: dict[str, str] = _example_entries()
    for name in _aliases() - {"ASSISTANT_BIND_HOST"}:
        monkeypatch.setenv(name, entries[name])

    assert load_env() == defaults


def test_provider_keys_are_settings_fields() -> None:
    for spec in KEY_SPECS.values():
        assert EnvSettings.model_fields[spec.env_var.lower()].validation_alias == spec.env_var


def test_empty_value_means_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ASSISTANT_PORT", "")
    monkeypatch.setenv("ASSISTANT_API_TOKEN", "")

    assert load_env().port == 8756
    assert load_env().api_token is None


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("ASSISTANT_PORT", "abc"),
        ("ASSISTANT_PORT", "70000"),
        ("ASSISTANT_VAD_AGGRESSIVENESS", "4"),
        ("ASSISTANT_WAKE_WORD_BACKEND", "alexa"),
        ("ASSISTANT_VOICE_AUTOSTART", "maybe"),
        ("NABVE_GESTURE_EXPOSURE", "bright"),
    ],
)
def test_invalid_value_names_the_variable_without_leaking_it(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)

    with pytest.raises(InvalidEnvironmentError) as error:
        load_env()

    assert name in str(error.value)
    assert value not in str(error.value)


@pytest.mark.parametrize(("raw", "expected"), [("400", 400), ("auto", "auto"), ("off", "off"), ("0", 0)])
def test_gesture_exposure_accepts_number_or_mode(
    monkeypatch: pytest.MonkeyPatch, raw: str, expected: int | str
) -> None:
    monkeypatch.setenv("NABVE_GESTURE_EXPOSURE", raw)

    assert load_env().gesture_exposure == expected
