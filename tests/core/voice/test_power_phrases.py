from __future__ import annotations

import pytest

from core.i18n import language_scope
from core.models import CommandResponse, CommandStatus
from core.voice.intent import Command, interpret
from core.voice.responses import localize_response


@pytest.mark.parametrize(
    ("text", "language", "name"),
    [
        ("выключи компьютер", "ru", "shutdown"),
        ("Выключи компьютер, пожалуйста!", "ru", "shutdown"),
        ("джарвис выключи ноутбук", "ru", "shutdown"),
        ("перезагрузи компьютер", "ru", "restart"),
        ("вимкни комп'ютер", "uk", "shutdown"),
        ("перезавантаж комп'ютер", "uk", "restart"),
        ("shut down the computer", "en", "shutdown"),
        ("Shut down.", "en", "shutdown"),
        ("restart my computer please", "en", "restart"),
    ],
)
def test_power_phrases_still_work(text: str, language: str, name: str) -> None:
    assert interpret(text, language) == Command(name, {})


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("выключи звук", "ru"),
        ("выключи музыку", "ru"),
        ("выключи экран", "ru"),
        ("выключи камеру", "ru"),
        ("включи компьютер", "ru"),
        ("включи компьютир", "ru"),
        ("выключи компот", "ru"),
        ("не выключай компьютер", "ru"),
        ("как выключить компьютер", "ru"),
        ("юля выключила компьютер", "ru"),
        ("отмени выключение компьютера", "ru"),
        ("открой браузер и выключи компьютер", "ru"),
        ("выключи компьютер через два часа", "ru"),
        ("вимкни звук", "uk"),
        ("увімкни комп'ютер", "uk"),
        ("не вимикай комп'ютер", "uk"),
        ("turn off the sound", "en"),
        ("turn off the music", "en"),
        ("shut down chrome", "en"),
        ("sit down", "en"),
        ("don't shut down", "en"),
        ("start a timer for 5 minutes", "en"),
        ("start the music", "en"),
        ("start spotify", "en"),
        ("the best restaurant", "en"),
        ("restart the song", "en"),
    ],
)
def test_other_phrases_do_not_turn_the_computer_off(text: str, language: str) -> None:
    assert interpret(text, language) not in (Command("shutdown", {}), Command("restart", {}))


@pytest.mark.parametrize(
    ("command", "language", "question"),
    [
        ("shutdown", "ru", "Выключить компьютер? Скажите «да» или «нет»."),
        ("restart", "uk", "Перезавантажити комп'ютер? Скажіть «так» або «ні»."),
        ("shutdown", "en", "Shut down the computer? Say yes or no."),
    ],
)
def test_confirmation_names_the_action(command: str, language: str, question: str) -> None:
    response = CommandResponse(status=CommandStatus.CONFIRMATION_REQUIRED, command=command, message="", token="t")
    assert localize_response(response, language) == question


async def test_dispatcher_asks_about_the_named_action() -> None:
    from core.dispatcher import CommandDispatcher

    dispatcher = CommandDispatcher()

    async def handler(params: dict[str, object]) -> dict[str, object]:
        return {}

    dispatcher.register("shutdown", handler, dangerous=True)
    with language_scope("en"):
        response = await dispatcher.dispatch("shutdown", {})
    assert response.message == "Shut down the computer? Say yes or no."


@pytest.mark.parametrize(
    ("text", "language", "name"),
    [
        ("заблокируй экран", "ru", "lock_screen"),
        ("джарвис, заблокируй компьютер", "ru", "lock_screen"),
        ("заблокуй екран", "uk", "lock_screen"),
        ("lock the screen", "en", "lock_screen"),
        ("переведи в спящий режим", "ru", "suspend"),
        ("спящий режим", "ru", "suspend"),
        ("усыпи ноутбук", "ru", "suspend"),
        ("переведи в сплячий режим", "uk", "suspend"),
        ("put the computer to sleep", "en", "suspend"),
        ("go to sleep", "en", "suspend"),
    ],
)
def test_sleep_and_lock_phrases_still_work(text: str, language: str, name: str) -> None:
    assert interpret(text, language) == Command(name, {})


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("в", "ru"),
        ("на", "ru"),
        ("сон", "ru"),
        ("мне приснился сон", "ru"),
        ("что такое спящий режим", "ru"),
        ("как включить спящий режим", "ru"),
        ("разблокируй экран", "ru"),
        ("не блокируй экран", "ru"),
        ("розблокуй екран", "uk"),
        ("the", "en"),
        ("unlock the screen", "en"),
        ("i want to sleep", "en"),
    ],
)
def test_other_phrases_do_not_sleep_or_lock(text: str, language: str) -> None:
    assert interpret(text, language) not in (Command("suspend", {}), Command("lock_screen", {}))
