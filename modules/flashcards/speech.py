from __future__ import annotations

import base64
import re
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock

import httpx

from core.i18n import LANGUAGES as LOCAL_LANGUAGES
from core.logger import get_logger
from core.voice.web_pipeline import synthesize_speech

logger = get_logger(__name__)

GOOGLE_URL = "https://translate.google.com/translate_tts"
MAX_CHARS = 200
CACHE_SIZE = 300
TIMEOUT = httpx.Timeout(10.0, connect=5.0)

_LANGUAGE_HINTS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("uk", re.compile(r"[ґєії]", re.I)),
    ("ru", re.compile(r"[ёыэъ]", re.I)),
    ("uk", re.compile(r"[а-я]", re.I)),
    ("sk", re.compile(r"[ľĺŕ]", re.I)),
    ("cs", re.compile(r"[řůě]", re.I)),
    ("de", re.compile(r"[äöüß]", re.I)),
    ("es", re.compile(r"[ñ¿¡]", re.I)),
    ("fr", re.compile(r"[çœèêëàâîôûù]", re.I)),
    ("pl", re.compile(r"[ąćęłńśźż]", re.I)),
    ("it", re.compile(r"[ìò]", re.I)),
)


@dataclass(frozen=True)
class Speech:
    audio_base64: str
    mime: str


_cache: OrderedDict[tuple[str, str], Speech] = OrderedDict()
_cache_lock = Lock()


def guess_language(text: str) -> str:
    return next((lang for lang, pattern in _LANGUAGE_HINTS if pattern.search(text)), "en")


def fetch_google_mp3(text: str, lang: str) -> bytes | None:
    try:
        response = httpx.get(
            GOOGLE_URL,
            params={"ie": "UTF-8", "client": "tw-ob", "tl": lang, "q": text},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=TIMEOUT,
        )
    except httpx.HTTPError:
        logger.exception("Google speech request failed")
        return None
    if response.status_code != 200 or not response.headers.get("content-type", "").startswith("audio"):
        logger.warning("Google speech returned no audio: HTTP %s", response.status_code)
        return None
    return response.content


def _synthesize(
    text: str,
    lang: str,
    local: Callable[[str, str], str | None],
    remote: Callable[[str, str], bytes | None],
) -> Speech | None:
    if lang in LOCAL_LANGUAGES:
        wav = local(text, lang)
        return Speech(audio_base64=wav, mime="audio/wav") if wav else None
    mp3 = remote(text, lang)
    return Speech(audio_base64=base64.b64encode(mp3).decode("ascii"), mime="audio/mpeg") if mp3 else None


def speak(
    text: str,
    lang: str | None,
    *,
    local: Callable[[str, str], str | None] = synthesize_speech,
    remote: Callable[[str, str], bytes | None] = fetch_google_mp3,
) -> Speech | None:
    words = " ".join(text.split())[:MAX_CHARS]
    if not words:
        return None
    language = lang or guess_language(words)
    if language in LOCAL_LANGUAGES:
        return _synthesize(words, language, local, remote)
    key = (language, words)
    with _cache_lock:
        known = _cache.get(key)
        if known is not None:
            _cache.move_to_end(key)
            return known
    speech = _synthesize(words, language, local, remote)
    if speech is not None:
        with _cache_lock:
            _cache[key] = speech
            while len(_cache) > CACHE_SIZE:
                _cache.popitem(last=False)
    return speech
