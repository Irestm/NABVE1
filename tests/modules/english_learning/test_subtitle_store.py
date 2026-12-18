from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from modules.english_learning import subtitle_store


@pytest.fixture(autouse=True)
def _directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(subtitle_store, "SUBTITLES_DIR", tmp_path)


def test_cyrillic_titles_do_not_share_files() -> None:
    subtitle_store.save(None, "Друзья", 1, 1, "friends")
    assert subtitle_store.cached(None, "Шерлок", 1, 1) is None
    cached = subtitle_store.cached(None, " друзья ", 1, 1)
    assert cached is not None and cached.read_text(encoding="utf-8") == "friends"


def test_mixed_titles_differ_and_unicode_forms_match() -> None:
    assert subtitle_store.movie_path(None, "Брат 2") != subtitle_store.movie_path(None, "Форсаж 2")
    title = "Чужой"
    assert subtitle_store.movie_path(None, title) == subtitle_store.movie_path(
        None, unicodedata.normalize("NFD", title)
    )


def test_latin_titles_keep_their_folder(tmp_path: Path) -> None:
    assert subtitle_store.movie_path(None, "The Matrix").parent == tmp_path / "local_the_matrix"
