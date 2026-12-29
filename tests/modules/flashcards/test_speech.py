from __future__ import annotations

import pytest

from modules.flashcards import speech


@pytest.fixture(autouse=True)
def _empty_cache() -> None:
    speech._cache.clear()


@pytest.mark.parametrize(
    "text, lang", [("apple", "en"), ("їжа", "uk"), ("объём", "ru"), ("straße", "de"), ("kŕč", "sk")]
)
def test_language_is_guessed_from_letters(text: str, lang: str) -> None:
    assert speech.guess_language(text) == lang


def test_own_voices_never_go_to_google() -> None:
    def remote(text: str, lang: str) -> bytes | None:
        raise AssertionError("network")

    spoken = speech.speak("apple", None, local=lambda text, lang: f"{lang}:{text}", remote=remote)
    assert spoken == speech.Speech("en:apple", "audio/wav")
    assert speech.speak("apple", "en", local=lambda text, lang: None, remote=remote) is None


def test_other_languages_are_fetched_once() -> None:
    calls: list[tuple[str, str]] = []

    def remote(text: str, lang: str) -> bytes | None:
        calls.append((text, lang))
        return b"mp3"

    def local(text: str, lang: str) -> str | None:
        raise AssertionError("local")

    first = speech.speak(" jablko ", "sk", local=local, remote=remote)
    assert first == speech.speak("jablko", "sk", local=local, remote=remote)
    assert first is not None and first.mime == "audio/mpeg" and calls == [("jablko", "sk")]


def test_failure_is_not_cached() -> None:
    assert speech.speak("jablko", "sk", remote=lambda text, lang: None) is None
    assert speech.speak("jablko", "sk", remote=lambda text, lang: b"mp3") is not None
