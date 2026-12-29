from __future__ import annotations

import re
import unicodedata

MAX_TERMS = 500
MAX_TERM_LEN = 300
MAX_DEFINITION_LEN = 1000
MAX_TITLE_LEN = 120

_SEPARATORS = ("\t", " — ", " – ", " - ", " = ", ": ")
_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)
_SOFT_PUNCT = re.compile(r"[.,!?;:…\"'`´()\[\]{}«»„“”‘’\-–—_/\\¿¡]")
_SPACES = re.compile(r"\s+")
_ARTICLES = {"a", "an", "the", "der", "die", "das", "le", "la", "les", "el", "los", "las"}


def parse_terms(raw: str) -> tuple[list[tuple[str, str]], list[int]]:
    pairs: list[tuple[str, str]] = []
    bad: list[int] = []
    for n, line in enumerate((raw or "").splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        for sep in _SEPARATORS:
            if sep in line:
                term, definition = line.split(sep, 1)
                term, definition = term.strip(), definition.strip()
                if term and definition:
                    pairs.append((term[:MAX_TERM_LEN], definition[:MAX_DEFINITION_LEN]))
                    break
        else:
            bad.append(n)
    return pairs, bad


def clean_title(raw: str) -> str:
    return " ".join((raw or "").split())[:MAX_TITLE_LEN]


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKC", text or "").lower().replace("ё", "е").replace("’", "'")


def _without(punctuation: re.Pattern[str], folded: str) -> str:
    words = punctuation.sub(" ", folded).split()
    if len(words) > 1 and words[0] in _ARTICLES:
        words = words[1:]
    return " ".join(words)


def normalize(text: str) -> str:
    return _without(_PUNCT, _fold(text))


def identity(text: str) -> str:
    folded = _fold(text)
    return _without(_SOFT_PUNCT, folded) or " ".join(folded.split())


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        cur = [i]
        for j, cb in enumerate(b, start=1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def allowed_typos(length: int) -> int:
    if length <= 3:
        return 0
    if length <= 6:
        return 1
    if length <= 12:
        return 2
    return max(3, length // 8)


def alternatives(expected: str) -> list[str]:
    parts = [p for p in re.split(r"[/;]", expected or "") if normalize(p)]
    return parts or [expected or ""]


def _close(answer: str, option: str) -> bool:
    target = normalize(option)
    limit = allowed_typos(len(target))
    return abs(len(answer) - len(target)) <= limit and levenshtein(answer, target) <= limit


def judge_answer(expected: str, given: str) -> tuple[bool, list[str]]:
    if not normalize(expected):
        return identity(given) == identity(expected), []
    answer = normalize(given)
    if not answer:
        return False, []
    if _close(answer, expected):
        return True, []
    options = [o.strip() for o in alternatives(expected)]
    if len(options) == 1:
        return False, []
    named: set[int] = set()
    for part in [p for p in re.split(r"[/;]", given) if normalize(p)]:
        hit = next((i for i, o in enumerate(options) if _close(normalize(part), o)), None)
        if hit is None:
            return False, []
        named.add(hit)
    return True, [o for i, o in enumerate(options) if i not in named]


_HEADER = re.compile(r"^\s*(?:набір|набор)\s*[:：]\s*(\S.*)$", re.IGNORECASE)
_LANG_LINE = re.compile(r"^\s*(?:мова|язык|language)\s*[:：]\s*(\S.*)$", re.IGNORECASE)
_LANG_CODE = re.compile(r"\(\s*([a-z]{2})\s*\)|^([a-z]{2})$")

VOICE_LANGUAGES: tuple[str, ...] = ("en", "sk", "cs", "pl", "de", "fr", "es", "it", "uk", "ru")
_LANG_NAMES = {
    "англ": "en",
    "english": "en",
    "словац": "sk",
    "slovak": "sk",
    "slovenč": "sk",
    "чеськ": "cs",
    "чешск": "cs",
    "czech": "cs",
    "польськ": "pl",
    "польск": "pl",
    "polish": "pl",
    "німец": "de",
    "немец": "de",
    "german": "de",
    "deutsch": "de",
    "француз": "fr",
    "french": "fr",
    "іспан": "es",
    "испан": "es",
    "spanish": "es",
    "італ": "it",
    "итал": "it",
    "italian": "it",
    "україн": "uk",
    "украин": "uk",
    "ukrainian": "uk",
    "російськ": "ru",
    "русск": "ru",
    "russian": "ru",
}


def parse_lang(raw: str) -> str | None:
    value = (raw or "").strip().lower()
    found = _LANG_CODE.search(value)
    if found:
        code = found.group(1) or found.group(2)
        if code in VOICE_LANGUAGES:
            return code
    words = re.findall(r"\w+", value)
    return next((code for name, code in _LANG_NAMES.items() if any(word.startswith(name) for word in words)), None)


def parse_set_blocks(raw: str) -> list[tuple[str, list[tuple[str, str]], list[int], str | None]]:
    blocks: list[tuple[str, list[str], list[str | None]]] = []
    collecting = False
    for line in (raw or "").splitlines():
        if line.strip().startswith("```"):
            if blocks and collecting:
                collecting = False
            continue
        header = _HEADER.match(line)
        if header:
            blocks.append((clean_title(header.group(1)), [], [None]))
            collecting = True
        elif collecting and not any(blocks[-1][1]) and (lang_line := _LANG_LINE.match(line)):
            blocks[-1][2][0] = parse_lang(lang_line.group(1))
        elif collecting:
            blocks[-1][1].append(line.strip())
    out: list[tuple[str, list[tuple[str, str]], list[int], str | None]] = []
    for title, lines, lang in blocks:
        pairs, bad = parse_terms("\n".join(lines))
        if title and pairs:
            out.append((title, pairs, bad, lang[0]))
    return out
