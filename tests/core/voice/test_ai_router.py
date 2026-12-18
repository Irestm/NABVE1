from __future__ import annotations

import pytest

import core.voice.ai_router as ai_router
from core.voice.ai_router import is_degenerate_answer
from modules.ai_bridge.intent_classifier import ClassificationResult
from tests.ai_chain_fakes import use_ai_chain


def test_empty_answer_is_degenerate() -> None:
    assert is_degenerate_answer("")
    assert is_degenerate_answer("   ")


def test_ordinary_answer_is_not_degenerate() -> None:
    assert not is_degenerate_answer("Столица Франции — Париж.")


def test_repeated_word_loop_is_degenerate() -> None:
    assert is_degenerate_answer("да " * 10)


def test_short_repetition_is_not_degenerate() -> None:
    assert not is_degenerate_answer("очень очень интересный вопрос")


def test_candidate_adapters_uses_default_chain_for_simple_query(monkeypatch) -> None:
    use_ai_chain(monkeypatch, "local", "cloud")
    assert ai_router._candidate_adapters("простой вопрос") == ["local", "cloud"]


def test_candidate_adapters_uses_complex_chain_for_live_data_query(monkeypatch) -> None:
    use_ai_chain(monkeypatch, "local", "cloud", complex_chain=["cloud", "local"])
    assert ai_router._candidate_adapters("погугли последние новости про AI") == ["cloud", "local"]


class _FakeAdapter:
    def __init__(self, name: str, *, answer: str | None = None, raises: bool = False) -> None:
        self.name = name
        self._answer = answer
        self._raises = raises

    async def send_prompt(self, prompt_text: str, *, fast_mode: bool = True) -> str:
        if self._raises:
            raise RuntimeError("adapter unavailable")
        return self._answer


async def test_resolve_free_text_reports_progress_for_each_adapter_tried(monkeypatch: pytest.MonkeyPatch) -> None:
    failing = _FakeAdapter("local", raises=True)
    succeeding = _FakeAdapter("ai_bridge", answer="Ответ от облака")
    monkeypatch.setattr(ai_router, "_candidate_adapters", lambda text: [failing, succeeding])

    async def fake_classify(text, commands, adapter, *, context_hint=None):
        return ClassificationResult(matched_command=None, is_direct_question=True, params={})

    monkeypatch.setattr(ai_router, "classify", fake_classify)

    async def fake_record_gap_candidate(text, bus) -> None:
        return None

    monkeypatch.setattr(ai_router, "_record_gap_candidate", fake_record_gap_candidate)
    monkeypatch.setattr(ai_router, "_with_memory_context", lambda text, context_hint=None: text)

    progress_calls: list[str] = []
    command, answer = await ai_router.resolve_free_text("вопрос", [], on_progress=progress_calls.append)

    assert command is None
    assert answer == "Ответ от облака"
    assert progress_calls == ["local", "local", "ai_bridge"]


async def test_resolve_free_text_reports_unhandled_when_classification_failed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    would_be_asked = _FakeAdapter("local", answer="Хорошо, уже сделано!")
    monkeypatch.setattr(ai_router, "_candidate_adapters", lambda text: [would_be_asked])

    async def fake_classify(text, commands, adapter, *, context_hint=None):
        return ClassificationResult(
            matched_command=None, is_direct_question=True, params={}, classification_failed=True
        )

    monkeypatch.setattr(ai_router, "classify", fake_classify)

    command, answer = await ai_router.resolve_free_text("Понять громкость на ноутбуке до 10%", [])

    assert command is None
    assert answer is None


def _mock_profile_context(monkeypatch, *, breath_effect: str | None) -> None:
    monkeypatch.setattr(ai_router.profile_service_layer, "get_context_facts", lambda uow, budget=10: [])
    monkeypatch.setattr(ai_router.profile_service_layer, "format_context_summary", lambda facts: None)
    monkeypatch.setattr(
        ai_router.profile_service_layer,
        "get_fact",
        lambda uow, key: breath_effect if key == ai_router.BREATH_EFFECT_KEY else None,
    )


def test_breath_instruction_never_offered_when_effect_disabled(monkeypatch) -> None:
    _mock_profile_context(monkeypatch, breath_effect="0")
    monkeypatch.setattr(ai_router.random, "random", lambda: 0.0)

    assert ai_router.BREATH_MARKER not in ai_router._with_memory_context("Привет")


def test_breath_instruction_offered_when_effect_enabled_and_roll_succeeds(monkeypatch) -> None:
    _mock_profile_context(monkeypatch, breath_effect="1")
    monkeypatch.setattr(ai_router.random, "random", lambda: 0.0)

    assert ai_router.BREATH_MARKER in ai_router._with_memory_context("Привет")


def test_with_memory_context_prepends_context_hint_when_no_facts_summary(monkeypatch) -> None:
    _mock_profile_context(monkeypatch, breath_effect="0")

    prompt = ai_router._with_memory_context("а сегодня какая была", "Обсуждали погоду в Киеве на завтра.")

    assert prompt.startswith("Обсуждали погоду в Киеве на завтра.")
    assert "а сегодня какая была" in prompt


def test_with_memory_context_combines_facts_summary_and_context_hint(monkeypatch) -> None:
    monkeypatch.setattr(ai_router.profile_service_layer, "get_context_facts", lambda uow, budget=10: ["x"])
    monkeypatch.setattr(ai_router.profile_service_layer, "format_context_summary", lambda facts: "Зовут Даниил.")
    monkeypatch.setattr(ai_router.profile_service_layer, "get_fact", lambda uow, key: None)

    prompt = ai_router._with_memory_context("вопрос", "Обсуждали погоду.")

    assert "Зовут Даниил." in prompt
    assert "Обсуждали погоду." in prompt
    assert prompt.index("Зовут Даниил.") < prompt.index("Обсуждали погоду.") < prompt.index("вопрос")


def test_with_memory_context_without_hint_is_unaffected(monkeypatch) -> None:
    _mock_profile_context(monkeypatch, breath_effect="0")

    assert ai_router._with_memory_context("привет") == "привет"


async def test_resolve_free_text_passes_context_hint_to_classify_and_memory_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _FakeAdapter("local", answer="Ответ с учётом контекста")
    monkeypatch.setattr(ai_router, "_candidate_adapters", lambda text: [adapter])

    seen_classify_hint: list[str | None] = []

    async def fake_classify(text, commands, adapter, *, context_hint=None):
        seen_classify_hint.append(context_hint)
        return ClassificationResult(matched_command=None, is_direct_question=True, params={})

    monkeypatch.setattr(ai_router, "classify", fake_classify)

    async def fake_record_gap_candidate(text, bus) -> None:
        return None

    monkeypatch.setattr(ai_router, "_record_gap_candidate", fake_record_gap_candidate)

    seen_memory_hint: list[str | None] = []

    def fake_with_memory_context(text, context_hint=None):
        seen_memory_hint.append(context_hint)
        return text

    monkeypatch.setattr(ai_router, "_with_memory_context", fake_with_memory_context)

    hint = "Пользователь спросил про погоду в Киеве на завтра."
    command, answer = await ai_router.resolve_free_text("а сегодня какая была", [], context_hint=hint)

    assert answer == "Ответ с учётом контекста"
    assert seen_classify_hint == [hint]
    assert seen_memory_hint == [hint]


def test_breath_instruction_not_offered_on_most_prompts_even_when_enabled(monkeypatch) -> None:
    _mock_profile_context(monkeypatch, breath_effect="1")
    monkeypatch.setattr(ai_router.random, "random", lambda: 0.99)

    assert ai_router.BREATH_MARKER not in ai_router._with_memory_context("Привет")


async def test_free_text_without_any_ai_provider_is_reported_as_unhandled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_router, "_candidate_adapters", lambda text: [])
    tried: list[str] = []

    result = await ai_router.resolve_free_text("show timers", [], on_progress=tried.append)

    assert result == (None, None)
    assert tried == []


@pytest.mark.parametrize("matched", ["get_volume", None])
async def test_a_failed_classifier_hands_over_to_the_next_provider(
    monkeypatch: pytest.MonkeyPatch, matched: str | None
) -> None:
    out_of_credits = _FakeAdapter("gemini", raises=True)
    working = _FakeAdapter("groq", answer="Ответ")
    monkeypatch.setattr(ai_router, "_candidate_adapters", lambda text: [out_of_credits, working])

    async def fake_classify(text, commands, adapter, *, context_hint=None):
        return ClassificationResult(
            matched_command=matched if adapter is working else None,
            is_direct_question=matched is None,
            params={},
            classification_failed=adapter is out_of_credits,
        )

    async def no_gap(text, bus) -> None:
        return None

    monkeypatch.setattr(ai_router, "classify", fake_classify)
    monkeypatch.setattr(ai_router, "_record_gap_candidate", no_gap)
    monkeypatch.setattr(ai_router, "_with_memory_context", lambda text, context_hint=None: text)
    tried: list[str] = []

    command, answer = await ai_router.resolve_free_text("что по звуку", [], on_progress=tried.append)

    assert (command.name if command else None, answer) == (matched, None if matched else "Ответ")
    assert tried == (["gemini", "groq"] if matched else ["gemini", "groq", "groq"])
