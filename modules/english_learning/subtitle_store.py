from __future__ import annotations

import hashlib
import re
import unicodedata
from pathlib import Path

from core.config import DATA_DIR

SUBTITLES_DIR: Path = DATA_DIR / "subtitles"
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def _folder_name(imdb_id: str | None, series_title: str) -> str:
    if imdb_id:
        return _UNSAFE.sub("_", imdb_id)
    title = unicodedata.normalize("NFC", series_title.strip().lower())
    slug = _UNSAFE.sub("_", title).strip("_")
    if not title.isascii():
        digest = hashlib.sha256(title.encode("utf-8")).hexdigest()[:12]
        slug = f"{slug}_{digest}" if slug else digest
    return f"local_{slug or 'series'}"


def subtitle_path(imdb_id: str | None, series_title: str, season: int, episode: int, variant: str = "en") -> Path:
    return SUBTITLES_DIR / _folder_name(imdb_id, series_title) / f"S{season:02d}E{episode:02d}.{variant}.srt"


def cached(imdb_id: str | None, series_title: str, season: int, episode: int) -> Path | None:
    path = subtitle_path(imdb_id, series_title, season, episode)
    return path if path.exists() and path.stat().st_size > 0 else None


def save(imdb_id: str | None, series_title: str, season: int, episode: int, text: str, variant: str = "en") -> Path:
    path = subtitle_path(imdb_id, series_title, season, episode, variant)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def movie_path(imdb_id: str | None, title: str, variant: str = "en") -> Path:
    return SUBTITLES_DIR / _folder_name(imdb_id, title) / f"movie.{variant}.srt"


def cached_movie(imdb_id: str | None, title: str) -> Path | None:
    path = movie_path(imdb_id, title)
    return path if path.exists() and path.stat().st_size > 0 else None


def save_movie(imdb_id: str | None, title: str, text: str, variant: str = "en") -> Path:
    path = movie_path(imdb_id, title, variant)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
