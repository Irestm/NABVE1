from __future__ import annotations

import pytest

from core.i18n import LANGUAGES
from core.main import app
from modules.task_orchestrator.step_names import _STEP_NAMES, step_name


def test_every_built_in_command_has_a_plain_name() -> None:
    named = {c.name for c in app.state.dispatcher.list_commands() if not c.name.startswith(("plugin_", "custom_"))}

    assert named - set(_STEP_NAMES) == set()


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_step_name_shows_no_command_identifier(language: str) -> None:
    for command, (_message, key) in _STEP_NAMES.items():
        name = step_name(command, {key: "X"} if key else {}, language)
        assert "_" not in name and "{" not in name


def test_a_password_is_never_part_of_the_step_name() -> None:
    params = {"service": "почта", "username": "я", "password": "секрет"}

    assert step_name("password_store", params, "ru") == "сохранить пароль для «почта»"
