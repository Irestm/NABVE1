from __future__ import annotations

import sys
import types
from typing import Any

import httpx
import pytest

from modules.english_learning import youtube_subs
from modules.english_learning.srt_parser import parse_srt
from modules.english_learning.youtube_subs import YoutubeSubtitlesError

VTT = """WEBVTT

00:00:01.000 --> 00:00:02.000
Hello there

00:00:03.000 --> 00:00:04.500
General Kenobi
"""


class _DownloadError(Exception):
    pass


def _install_yt_dlp(monkeypatch: pytest.MonkeyPatch, info: dict[str, Any] | None | Exception) -> list[Any]:
    calls: list[Any] = []

    class _YoutubeDL:
        def __init__(self, options: dict[str, Any]) -> None:
            calls.append(options)

        def __enter__(self) -> "_YoutubeDL":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def extract_info(self, url: str, download: bool = True) -> dict[str, Any] | None:
            calls.append((url, download))
            if isinstance(info, Exception):
                raise info
            return info

    module = types.ModuleType("yt_dlp")
    utils = types.ModuleType("yt_dlp.utils")
    setattr(utils, "DownloadError", _DownloadError)
    setattr(module, "YoutubeDL", _YoutubeDL)
    setattr(module, "utils", utils)
    monkeypatch.setitem(sys.modules, "yt_dlp", module)
    monkeypatch.setitem(sys.modules, "yt_dlp.utils", utils)
    return calls


def _install_http(
    monkeypatch: pytest.MonkeyPatch, *, status: int = 200, text: str = VTT, error: Exception | None = None
) -> list[str]:
    requested: list[str] = []

    def _get(url: str, timeout: float) -> httpx.Response:
        requested.append(url)
        assert timeout == youtube_subs._TIMEOUT_SECONDS
        if error is not None:
            raise error
        return httpx.Response(status, text=text, request=httpx.Request("GET", url))

    monkeypatch.setattr(youtube_subs.httpx, "get", _get)
    return requested


def test_fetch_uses_manual_subtitles_and_returns_title(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install_yt_dlp(
        monkeypatch,
        {
            "title": "Star Wars clip",
            "subtitles": {"en": [{"ext": "json3", "url": "j"}, {"ext": "vtt", "url": "https://subs/manual.vtt"}]},
            "automatic_captions": {"en": [{"ext": "vtt", "url": "https://subs/auto.vtt"}]},
        },
    )
    requested = _install_http(monkeypatch)

    srt, title = youtube_subs.fetch_english_srt("https://youtu.be/abc")

    assert title == "Star Wars clip"
    assert requested == ["https://subs/manual.vtt"]
    assert [cue.text for cue in parse_srt(srt)] == ["Hello there", "General Kenobi"]
    options = calls[0]
    assert options["skip_download"] is True and options["noplaylist"] is True
    assert calls[1] == ("https://youtu.be/abc", False)


def test_fetch_falls_back_to_automatic_captions(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_yt_dlp(
        monkeypatch,
        {
            "subtitles": {"ru": [{"ext": "vtt", "url": "ru"}]},
            "automatic_captions": {"en-orig": [{"ext": "vtt", "url": "https://subs/auto.vtt"}]},
        },
    )
    requested = _install_http(monkeypatch)

    _, title = youtube_subs.fetch_english_srt("u")

    assert requested == ["https://subs/auto.vtt"]
    assert title is None


def test_pick_track_accepts_regional_english_variant() -> None:
    tracks = {"en-AU": [{"ext": "vtt", "url": "au"}], "en-CA": [{"ext": "vtt", "url": "ca"}]}

    assert youtube_subs._pick_track(tracks) == "au"


def test_pick_track_skips_entries_without_url() -> None:
    assert youtube_subs._pick_track({"en": [{"ext": "vtt", "url": ""}, {"ext": "vtt"}]}) is None


@pytest.mark.parametrize("info", [None, {}, {"subtitles": None, "automatic_captions": None}])
def test_no_english_track_raises(monkeypatch: pytest.MonkeyPatch, info: dict[str, Any] | None) -> None:
    _install_yt_dlp(monkeypatch, info)
    requested = _install_http(monkeypatch)

    with pytest.raises(YoutubeSubtitlesError, match="нет английских субтитров"):
        youtube_subs.fetch_english_srt("u")
    assert requested == []


def test_download_error_is_wrapped(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_yt_dlp(monkeypatch, _DownloadError("Video unavailable"))

    with pytest.raises(YoutubeSubtitlesError, match="Video unavailable") as excinfo:
        youtube_subs.fetch_english_srt("u")
    assert isinstance(excinfo.value.__cause__, _DownloadError)


@pytest.mark.parametrize(
    ("status", "error"),
    [(404, None), (500, None), (200, httpx.ConnectTimeout("timed out"))],
)
def test_http_failures_are_wrapped(monkeypatch: pytest.MonkeyPatch, status: int, error: Exception | None) -> None:
    _install_yt_dlp(monkeypatch, {"subtitles": {"en": [{"ext": "vtt", "url": "https://subs/x.vtt"}]}})
    _install_http(monkeypatch, status=status, error=error)

    with pytest.raises(YoutubeSubtitlesError, match="Не удалось скачать субтитры YouTube"):
        youtube_subs.fetch_english_srt("u")
