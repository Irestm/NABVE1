from __future__ import annotations

from core.voice.phrase_matching import fuzzy_contains_phrase, fuzzy_matches_any, with_transliterated_variant


def test_matches_single_word_phrase() -> None:
    assert fuzzy_contains_phrase("ассистент привет", "ассистент")


def test_matches_multi_word_phrase() -> None:
    assert fuzzy_contains_phrase("ну хватит уже болтать", "хватит уже")


def test_tolerates_minor_stt_noise() -> None:
    assert fuzzy_contains_phrase("ассистэнт", "ассистент")


def test_does_not_match_unrelated_text() -> None:
    assert not fuzzy_contains_phrase("какая сегодня погода", "хватит уже")


def test_empty_phrase_never_matches() -> None:
    assert not fuzzy_contains_phrase("что угодно", "")


def test_matches_any_finds_a_word_buried_in_a_longer_sentence() -> None:
    assert fuzzy_matches_any("да, давай, выключай", {"да", "подтверждаю", "согласен"})


def test_matches_any_false_when_nothing_present() -> None:
    assert not fuzzy_matches_any("нет, не надо", {"да", "подтверждаю", "согласен"})


def test_short_utterance_matches_the_key_word_of_a_longer_stored_phrase() -> None:
    assert fuzzy_contains_phrase("тишина", "пусть будет тишина")


def test_short_utterance_does_not_match_an_unrelated_longer_phrase() -> None:
    assert not fuzzy_contains_phrase("апельсин", "пусть будет тишина")


def test_single_word_still_matches_single_word_phrase_both_directions() -> None:
    assert fuzzy_contains_phrase("да", "да")
    assert not fuzzy_contains_phrase("нет", "да")


def test_yo_ye_orthographic_variants_match_each_other() -> None:
    assert fuzzy_contains_phrase("орёл", "орел")
    assert fuzzy_contains_phrase("орел", "орёл")
    assert fuzzy_contains_phrase("скажи орёл громко", "орел")


def test_transliterated_variant_lets_a_latin_transcription_of_a_stop_word_match() -> None:
    assert fuzzy_matches_any("Stop", with_transliterated_variant("стоп"))
    assert fuzzy_matches_any("okay Stop now", with_transliterated_variant("стоп"))
    assert not fuzzy_contains_phrase("Stop", "стоп")


def test_transliterated_variant_is_unchanged_for_already_latin_phrases() -> None:
    assert with_transliterated_variant("stop") == ("stop",)


def test_transliteration_is_not_folded_into_the_shared_matchers_by_default() -> None:
    assert not fuzzy_contains_phrase("включи на ютубе лоу фай бит", "выключи компьютер")
