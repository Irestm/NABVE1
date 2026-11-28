from __future__ import annotations

from typing import Any

import pytest

from modules.fitness_tracker import intent_parser as ip

_UK_EN_STEMS_BUG = pytest.mark.xfail(
    reason=(
        "BUG: modules/fitness_tracker/intent_parser.py:88-97 — стемы пола/частей тела/целей только русские; "
        "семантический матчер многоязычный и относит uk/en фразу к категории, но сущность не извлекается "
        "и пользователь получает лишний уточняющий вопрос"
    ),
    strict=True,
)


@pytest.fixture
def force_category(monkeypatch: pytest.MonkeyPatch) -> Any:
    def _apply(label: str, score: float = 0.9) -> list[str]:
        queries: list[str] = []

        def _best_match(query: str) -> tuple[str, float]:
            queries.append(query)
            return label, score

        monkeypatch.setattr(ip, "_ensure_matcher_built", lambda: True)
        monkeypatch.setattr(ip._matcher, "best_match", _best_match)
        return queries

    return _apply


@pytest.mark.parametrize(
    ("label", "text", "entities", "missing"),
    [
        ("weight", "Я сегодня вешу 78,5 кг", {"weight_kg": 78.5}, []),
        ("weight", "Я сьогодні важу 80 кг", {"weight_kg": 80.0}, []),
        ("weight", "I weigh 72.4 kg today", {"weight_kg": 72.4}, []),
        ("weight", "запиши мой вес", {}, ["weight_kg"]),
        ("weight", "запиши мою вагу", {}, ["weight_kg"]),
        ("weight", "log my weight", {}, ["weight_kg"]),
        ("height", "мой рост 180 см", {"height_cm": 180.0}, []),
        ("height", "мій зріст 175 см", {"height_cm": 175.0}, []),
        ("height", "my height is 182 cm", {"height_cm": 182.0}, []),
        ("age", "мне 30 лет", {"age": 30.0}, []),
        ("age", "мені 25 років", {"age": 25.0}, []),
        ("age", "I am 41 years old", {"age": 41.0}, []),
        ("age", "how old", {}, ["age"]),
    ],
)
def test_numeric_categories(
    force_category: Any, label: str, text: str, entities: dict[str, Any], missing: list[str]
) -> None:
    queries = force_category(label)

    result = ip.parse(text)

    assert result.category is ip.IntentCategory(label)
    assert result.entities == entities
    assert result.missing_fields == missing
    assert result.confidence == 0.9
    assert queries == [text.strip().lower()]


@pytest.mark.parametrize(
    ("text", "sex"),
    [
        ("Я мужчина", "male"),
        ("я парень", "male"),
        ("я женщина", "female"),
        ("я девушка", "female"),
        pytest.param("я чоловік", "male", marks=_UK_EN_STEMS_BUG),
        pytest.param("я жінка", "female", marks=_UK_EN_STEMS_BUG),
        pytest.param("I am a man", "male", marks=_UK_EN_STEMS_BUG),
        pytest.param("I am a woman", "female", marks=_UK_EN_STEMS_BUG),
    ],
)
def test_sex_extraction(force_category: Any, text: str, sex: str) -> None:
    force_category("sex")

    result = ip.parse(text)

    assert result.category is ip.IntentCategory.SEX
    assert result.entities == {"sex": sex}
    assert result.missing_fields == []


def test_sex_unknown_word_asks_for_clarification(force_category: Any) -> None:
    force_category("sex")

    result = ip.parse("запиши мой пол")

    assert result.entities == {}
    assert result.missing_fields == ["sex"]


@pytest.mark.parametrize(
    ("text", "entities", "missing"),
    [
        ("замерь бицепс 35 см", {"body_part": "bicep", "value_cm": 35.0}, []),
        ("обхват талии 80", {"body_part": "waist", "value_cm": 80.0}, []),
        ("живот 90 см", {"body_part": "waist", "value_cm": 90.0}, []),
        ("шея 38", {"body_part": "neck", "value_cm": 38.0}, []),
        ("обхват шеи 39", {"body_part": "neck", "value_cm": 39.0}, []),
        ("замерь трицепс", {"body_part": "tricep"}, ["value_cm"]),
        ("замерь 40 см", {"value_cm": 40.0}, ["body_part"]),
        ("замерь", {}, ["body_part", "value_cm"]),
        ("обхват груди 100 см", {"body_part": "chest", "value_cm": 100.0}, []),
        ("обхват грудей 101", {"body_part": "chest", "value_cm": 101.0}, []),
        ("груди 102 см", {"body_part": "chest", "value_cm": 102.0}, []),
        pytest.param("біцепс 36 см", {"body_part": "bicep", "value_cm": 36.0}, [], marks=_UK_EN_STEMS_BUG),
        pytest.param("талія 70 см", {"body_part": "waist", "value_cm": 70.0}, [], marks=_UK_EN_STEMS_BUG),
        pytest.param("biceps 37 cm", {"body_part": "bicep", "value_cm": 37.0}, [], marks=_UK_EN_STEMS_BUG),
        pytest.param("waist 81 cm", {"body_part": "waist", "value_cm": 81.0}, [], marks=_UK_EN_STEMS_BUG),
    ],
)
def test_measurement_extraction(
    force_category: Any, text: str, entities: dict[str, Any], missing: list[str]
) -> None:
    force_category("measurement")

    result = ip.parse(text)

    assert result.category is ip.IntentCategory.MEASUREMENT
    assert result.entities == entities
    assert result.missing_fields == missing


@pytest.mark.parametrize(
    ("text", "grams"),
    [
        ("Я съел курицу 300 грамм", 300.0),
        ("я з'їв вівсянку", None),
        ("I ate 150 g of rice", 150.0),
    ],
)
def test_meal_keeps_full_description(force_category: Any, text: str, grams: float | None) -> None:
    force_category("meal")

    result = ip.parse(text)

    expected: dict[str, Any] = {"description": text.lower()}
    if grams is not None:
        expected["grams"] = grams
    assert result.category is ip.IntentCategory.MEAL
    assert result.entities == expected
    assert result.missing_fields == []


@pytest.mark.parametrize(
    ("text", "goal_type", "target", "unit"),
    [
        ("поставь цель набрать 5 кг", "weight", 5.0, "kg"),
        ("хочу 100 кг в жиме", "strength", 100.0, "kg"),
        ("хочу подтягиваться 15 раз", "strength", 15.0, None),
        ("накачать бицепс до 40 см", "volume", 40.0, None),
        ("хочу похудеть на 10 килограмм", "weight", 10.0, "kg"),
        ("хочу схуднути на 7 кг", "weight", 7.0, "kg"),
        ("хочу стать сильнее", "weight", None, None),
        pytest.param("I want to lose 5 kg", "weight", 5.0, "kg", marks=_UK_EN_STEMS_BUG),
        pytest.param("bench press 100 kg by december", "strength", 100.0, "kg", marks=_UK_EN_STEMS_BUG),
    ],
)
def test_goal_extraction(
    force_category: Any, text: str, goal_type: str, target: float | None, unit: str | None
) -> None:
    force_category("goal")

    result = ip.parse(text)

    assert result.category is ip.IntentCategory.GOAL
    assert result.entities["description"] == text.lower()
    assert result.entities["goal_type"] == goal_type
    if target is None:
        assert "target_value" not in result.entities
        assert "unit" not in result.entities
    else:
        assert result.entities["target_value"] == target
        assert result.entities["unit"] == unit


@pytest.mark.parametrize("text", ["Сколько калорий в яблоке?", "Скільки калорій у яблуці?", "How many calories?"])
def test_question_keeps_original_text(force_category: Any, text: str) -> None:
    force_category("question")

    result = ip.parse(text)

    assert result.category is ip.IntentCategory.QUESTION
    assert result.entities == {"text": text}


@pytest.mark.parametrize("text", ["", "   ", "\n\t"])
def test_blank_text_never_reaches_matcher(force_category: Any, text: str) -> None:
    queries = force_category("weight")

    assert ip.parse(text).category is None
    assert queries == []


@pytest.mark.parametrize("score", [0.0, 0.61, ip._SIMILARITY_THRESHOLD - 1e-6])
def test_below_threshold_keeps_score(force_category: Any, score: float) -> None:
    force_category("weight", score)

    result = ip.parse("вешу 70")

    assert result.category is None
    assert result.confidence == score


def test_threshold_is_inclusive(force_category: Any) -> None:
    force_category("weight", ip._SIMILARITY_THRESHOLD)

    assert ip.parse("вешу 70").category is ip.IntentCategory.WEIGHT


def test_no_match_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ip, "_ensure_matcher_built", lambda: True)
    monkeypatch.setattr(ip._matcher, "best_match", lambda query: None)

    assert ip.parse("что угодно").category is None


def test_ensure_matcher_built_caches_success(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, tuple[str, ...]]] = []

    def _build(catalog: dict[str, tuple[str, ...]]) -> bool:
        calls.append(catalog)
        return True

    monkeypatch.setattr(ip, "_matcher_built", False)
    monkeypatch.setattr(ip._matcher, "build", _build)

    assert ip._ensure_matcher_built() is True
    assert ip._ensure_matcher_built() is True
    assert len(calls) == 1
    assert set(calls[0]) == {category.value for category in ip.IntentCategory}


def test_ensure_matcher_built_retries_after_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    outcomes = iter([False, True])
    monkeypatch.setattr(ip, "_matcher_built", False)
    monkeypatch.setattr(ip._matcher, "build", lambda catalog: next(outcomes))

    assert ip._ensure_matcher_built() is False
    assert ip._ensure_matcher_built() is True
