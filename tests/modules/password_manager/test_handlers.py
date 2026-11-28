from __future__ import annotations

import json
import logging
from typing import Any, Iterator

import keyring
import keyring.errors
import pytest

from core.dispatcher import CommandDispatcher
from core.models import CommandResponse, CommandStatus
from modules.password_manager import handlers, service_layer
from modules.password_manager.manager import KeyringCredentialStore

_SECRET = "Sup3r-Secret-Value!"
_WATCHED_LOGGERS = ("core.dispatcher", "modules.password_manager.manager")


@pytest.fixture
def vault(monkeypatch: pytest.MonkeyPatch) -> dict[tuple[str, str], str]:
    storage: dict[tuple[str, str], str] = {}

    def _set(service: str, username: str, password: str) -> None:
        storage[(service, username)] = password

    def _get(service: str, username: str) -> str | None:
        return storage.get((service, username))

    def _delete(service: str, username: str) -> None:
        if (service, username) not in storage:
            raise keyring.errors.PasswordDeleteError("not found")
        del storage[(service, username)]

    monkeypatch.setattr(keyring, "set_password", _set)
    monkeypatch.setattr(keyring, "get_password", _get)
    monkeypatch.setattr(keyring, "delete_password", _delete)
    monkeypatch.setattr(handlers, "_store", KeyringCredentialStore())
    return storage


@pytest.fixture
def dispatcher() -> CommandDispatcher:
    instance = CommandDispatcher()
    handlers.register_commands(instance)
    return instance


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    for name in _WATCHED_LOGGERS:
        logging.getLogger(name).addHandler(caplog.handler)
    caplog.set_level(logging.DEBUG)
    yield caplog
    for name in _WATCHED_LOGGERS:
        logging.getLogger(name).removeHandler(caplog.handler)


def _dump(response: CommandResponse) -> str:
    return json.dumps(response.model_dump(mode="json"), ensure_ascii=False)


async def _run_confirmed(dispatcher: CommandDispatcher, command: str, params: dict[str, Any]) -> CommandResponse:
    pending = await dispatcher.dispatch(command, params)
    assert pending.status == CommandStatus.CONFIRMATION_REQUIRED
    assert pending.token
    return await dispatcher.confirm(pending.token, True)


def test_all_password_commands_are_dangerous(dispatcher: CommandDispatcher) -> None:
    for name in ("password_store", "password_get", "password_delete"):
        assert dispatcher.is_dangerous(name)


async def test_store_requires_confirmation_and_does_not_echo_secret(
    dispatcher: CommandDispatcher, vault: dict[tuple[str, str], str]
) -> None:
    params = {"service": "github", "username": "daniil", "password": _SECRET}

    pending = await dispatcher.dispatch("password_store", params)

    assert vault == {}
    assert _SECRET not in _dump(pending)

    response = await dispatcher.confirm(pending.token or "", True)

    assert response.status == CommandStatus.EXECUTED
    assert response.result == {"service": "github", "username": "daniil", "stored": True}
    assert _SECRET not in _dump(response)
    assert vault == {("assistant-password:github", "daniil"): _SECRET}


async def test_cancelled_store_never_reaches_keyring(
    dispatcher: CommandDispatcher, vault: dict[tuple[str, str], str]
) -> None:
    pending = await dispatcher.dispatch("password_store", {"service": "s", "username": "u", "password": _SECRET})

    response = await dispatcher.confirm(pending.token or "", False)

    assert response.status == CommandStatus.CANCELLED
    assert vault == {}
    assert _SECRET not in _dump(response)


async def test_unknown_confirmation_token_is_rejected(dispatcher: CommandDispatcher) -> None:
    response = await dispatcher.confirm("forged-token", True)

    assert response.status == CommandStatus.FAILED


async def test_get_returns_stored_password_only_after_confirmation(
    dispatcher: CommandDispatcher, vault: dict[tuple[str, str], str]
) -> None:
    vault[("assistant-password:mail", "me")] = _SECRET

    pending = await dispatcher.dispatch("password_get", {"service": "mail", "username": "me"})
    assert _SECRET not in _dump(pending)
    response = await dispatcher.confirm(pending.token or "", True)

    assert response.status == CommandStatus.EXECUTED
    assert response.result == {"service": "mail", "username": "me", "password": _SECRET}


async def test_get_missing_password_returns_none(
    dispatcher: CommandDispatcher, vault: dict[tuple[str, str], str]
) -> None:
    response = await _run_confirmed(dispatcher, "password_get", {"service": "mail", "username": "nobody"})

    assert response.status == CommandStatus.EXECUTED
    assert response.result["password"] is None


async def test_delete_reports_whether_something_was_deleted(
    dispatcher: CommandDispatcher, vault: dict[tuple[str, str], str]
) -> None:
    vault[("assistant-password:mail", "me")] = _SECRET

    first = await _run_confirmed(dispatcher, "password_delete", {"service": "mail", "username": "me"})
    second = await _run_confirmed(dispatcher, "password_delete", {"service": "mail", "username": "me"})

    assert first.result["deleted"] is True
    assert second.result["deleted"] is False
    assert vault == {}


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"service": "", "username": "u", "password": _SECRET}, "service"),
        ({"username": "u", "password": _SECRET}, "service"),
        ({"service": "s", "username": "", "password": _SECRET}, "username"),
        ({"service": "s", "username": "u", "password": ""}, "password"),
        ({"service": "s", "username": "u"}, "password"),
    ],
)
async def test_store_with_empty_values_fails_without_leaking_secret(
    dispatcher: CommandDispatcher,
    vault: dict[tuple[str, str], str],
    logs: pytest.LogCaptureFixture,
    params: dict[str, Any],
    expected: str,
) -> None:
    pending = await dispatcher.dispatch("password_store", params)
    response = await dispatcher.confirm(pending.token or "", True)

    assert response.status == CommandStatus.FAILED
    assert expected in response.message
    assert _SECRET not in _dump(response)
    assert vault == {}


@pytest.mark.parametrize(
    ("command", "params", "expected"),
    [
        ("password_get", {"username": "u"}, "сервис"),
        ("password_get", {"service": "s", "username": ""}, "имя пользователя"),
        ("password_delete", {"service": "", "username": "u"}, "сервис"),
        ("password_delete", {"service": "s"}, "имя пользователя"),
    ],
)
async def test_get_and_delete_validate_required_fields(
    dispatcher: CommandDispatcher,
    vault: dict[tuple[str, str], str],
    command: str,
    params: dict[str, Any],
    expected: str,
) -> None:
    response = await _run_confirmed(dispatcher, command, params)

    assert response.status == CommandStatus.FAILED
    assert expected in response.message


async def test_missing_keyring_backend_is_reported(
    dispatcher: CommandDispatcher, monkeypatch: pytest.MonkeyPatch, logs: pytest.LogCaptureFixture
) -> None:
    class _BrokenStore:
        def store_password(self, service: str, username: str, password: str) -> None:
            raise RuntimeError("keyring is not installed. Install it with: pip install keyring")

        def get_password(self, service: str, username: str) -> str | None:
            return None

        def delete_password(self, service: str, username: str) -> bool:
            return False

    monkeypatch.setattr(handlers, "_store", _BrokenStore())

    response = await _run_confirmed(
        dispatcher, "password_store", {"service": "s", "username": "u", "password": _SECRET}
    )

    assert response.status == CommandStatus.FAILED
    assert "keyring" in response.message
    assert _SECRET not in _dump(response)


def test_manager_logs_never_contain_the_password(
    vault: dict[tuple[str, str], str], logs: pytest.LogCaptureFixture
) -> None:
    store = KeyringCredentialStore()

    store.store_password("bank", "me", _SECRET)
    assert store.get_password("bank", "me") == _SECRET
    assert store.delete_password("bank", "me") is True

    assert logs.records
    assert _SECRET not in logs.text


def test_service_layer_store_rejects_empty_password_before_touching_store(
    vault: dict[tuple[str, str], str]
) -> None:
    with pytest.raises(ValueError, match="password"):
        service_layer.store(KeyringCredentialStore(), "s", "u", "")
    assert vault == {}


@pytest.mark.xfail(
    reason=(
        "BUG: core/dispatcher.py CommandDispatcher._execute logs "
        "\"Command '%s' executed with params=%s\" with the raw params dict, so password_store "
        "writes the plaintext password to the log file and console"
    ),
    strict=True,
)
async def test_store_does_not_write_password_to_logs(
    dispatcher: CommandDispatcher, vault: dict[tuple[str, str], str], logs: pytest.LogCaptureFixture
) -> None:
    await _run_confirmed(dispatcher, "password_store", {"service": "s", "username": "u", "password": _SECRET})

    assert vault
    assert _SECRET not in logs.text
