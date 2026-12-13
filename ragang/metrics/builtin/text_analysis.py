"""Language-aware lexical analysis shared by token-based metrics.

Splitting on spaces treats ``환불은`` and ``환불`` as unrelated words and turns a whole Chinese
sentence into a single one. ``TextAnalyzer`` divides a text by script and sends every part to the
analyzer that fits it, so one document may mix languages.

================================  ==================================  ===========================
Script                            Optional package                    Without it
================================  ==================================  ===========================
Hangul                            Kiwi (``ragang[ko]``)               particle and ending rules
Japanese                          SudachiPy (``ragang[multilingual]``)  character pairs
Chinese, Thai, Lao, Khmer, Burmese  ICU (``ragang[multilingual]``)    character pairs
Every script that uses spaces     none                                Unicode words
================================  ==================================  ===========================

Backends
--------
``auto``
    The installed analyzers. They are recorded in metric provenance, so runs with different
    analyzers are never compared as the same evaluator.
``kiwi``
    Like ``auto``, but fails when Kiwi is missing.
``regex``
    Only the dependency-free column, even when the packages are installed.
``whitespace``
    The legacy ``str.split()`` behavior with no normalization or stopwords.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
import importlib.util
import json
import re
import threading
import unicodedata

from ragang.metrics.builtin.lexical_languages import (
    CHINESE_STOPWORDS, ENGLISH_STOPWORDS, JAPANESE_STOPWORDS, KOREAN_STOPWORDS, THAI_STOPWORDS, WORD_SCRIPTS,
)

ANALYZER_VERSION = "2"
BACKENDS = ("auto", "kiwi", "regex", "whitespace")
DEFAULT_STOPWORDS = KOREAN_STOPWORDS | ENGLISH_STOPWORDS

# Content morphemes in the Sejong-derived tag set used by Kiwi. Irregular and
# regular-conjugation variants (e.g. ``VV-R``, ``VA-I``) are matched by prefix.
_KIWI_CONTENT_TAGS = frozenset({"NNG", "NNP", "NR", "XR", "VV", "VA"})
# Kiwi separates these prefixes from the noun. Dropping them would turn ``미장착`` into ``장착``.
_KOREAN_NEGATIONS = frozenset("미비불부무")
_KOREAN_UNITS = frozenset("일 월 년 시 시간 분 초 개 개월 명 원 번 회 건 주 층 호 차 권 장 대 세 인 달 만".split())
_SUDACHI_CONTENT_TAGS = frozenset({"名詞", "動詞", "形容詞", "形状詞", "副詞", "接頭辞", "接尾辞"})
# Share of Kana from which Han characters are read as Japanese instead of Chinese.
_KANA_SHARE = 0.05
# SudachiPy rejects inputs above 49,149 bytes.
_SEGMENT_CHARS = 10_000

# Longest suffix wins. A one-syllable suffix is stripped only from tokens of at
# least three syllables to avoid cutting nouns such as ``사과`` or ``나이``.
_KOREAN_SUFFIXES = tuple(sorted("""
에서부터 으로부터 이라는 이라고 에게서 한테서 에서는 으로는 에게는 이라면 입니다 습니다
합니다 했습니다 됩니다 있습니다 없습니다 하는 하고 하며 하여 해서 했다 한다 하다 이다
에서 으로 에게 한테 까지 부터 처럼 보다 마다 조차 마저 이나 이며 이고 라는 라고 이란
께서 에는 와는 과는 로는 은 는 이 가 을 를 에 의 와 과 도 만 로 나 랑
""".split(), key=len, reverse=True))

_HANGUL = "\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\uac00-\ud7ff"
_KANA = "\u3041-\u309f\u30a1-\u30fa\u30fc-\u30ff\u31f0-\u31ff"
_HAN = "\u3005-\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323af"
# Locale of the dictionary for each block that is written without spaces.
_SEGMENTED = {"th": "\u0e00-\u0e7f", "lo": "\u0e80-\u0eff", "my": "\u1000-\u109f\ua9e0-\ua9ff\uaa60-\uaa7f",
              "km": "\u1780-\u17ff"}
# Vowel signs are optional in Arabic and Hebrew, so the same word occurs with and without them.
_OPTIONAL_MARKS = re.compile("[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7\u0610-\u061a\u0640\u064b-\u065f\u0670\u06d6-\u06dc\u06df-\u06e8\u06ea-\u06ed]")
_HANGUL_CHAR = re.compile(f"[{_HANGUL}]")
_KANA_CHAR = re.compile(f"[{_KANA}]")
_HAN_CHAR = re.compile(f"[{_HAN}]")
_SCRIPT_RANGES = (("latin", 0x41, 0x24F), ("greek", 0x370, 0x3FF), ("cyrillic", 0x400, 0x52F), ("hebrew", 0x590, 0x5FF),
                  ("arabic", 0x600, 0x77F), ("devanagari", 0x900, 0x97F), ("latin", 0x1E00, 0x1EFF),
                  ("greek", 0x1F00, 0x1FFF))


@lru_cache(maxsize=1)
def _runs() -> re.Pattern:
    """Pattern that finds the next word or the next run of a script written without spaces."""
    # ``\\w`` leaves out combining marks and would cut Hindi and Tamil words into pieces.
    marks, start = [], None
    for code in range(0x300, 0x1F000):
        if unicodedata.category(chr(code)) in ("Mn", "Mc") or code in (0x200C, 0x200D):
            start = code if start is None else start
        elif start is not None:
            marks.append(f"{chr(start)}-{chr(code - 1)}")
            start = None
    segmented = "".join(_SEGMENTED.values())
    letter = f"[^\\W{_HANGUL}{_KANA}{_HAN}{segmented}]"
    groups = [f"(?P<{locale}>[{block}]+)" for locale, block in _SEGMENTED.items()]
    return re.compile("|".join([
        f"(?P<ko>[{_HANGUL}]+)", f"(?P<cjk>[{_HAN}{_KANA}]+)", *groups,
        # Decimals, thousands separators, dates and version numbers stay in one piece.
        f"(?P<number>\\d+(?:[.,]\\d+)+(?!{letter}))",
        f"(?P<word>{letter}(?:{letter}|[{''.join(marks)}])*)",
    ]))


def _strip_korean_suffix(token: str) -> str:
    if not _HANGUL_CHAR.search(token):
        return token
    for suffix in _KOREAN_SUFFIXES:
        if not token.endswith(suffix):
            continue
        stem = token[: -len(suffix)]
        minimum_stem = 2 if len(suffix) == 1 else 1
        if len(stem) >= minimum_stem:
            return stem
    return token


_lock = threading.Lock()
_kiwi_instance = None
_sudachi_dictionary = None
_local = threading.local()


def _importable(*names: str) -> bool:
    try:
        return all(importlib.util.find_spec(name) is not None for name in names)
    except (ImportError, ValueError):
        return False


def kiwi_available() -> bool:
    """Return whether the optional Korean morphological analyzer is installed."""
    return _importable("kiwipiepy")


def sudachi_available() -> bool:
    """Return whether the optional Japanese analyzer and its dictionary are installed."""
    return _importable("sudachipy", "sudachidict_core")


def icu_available() -> bool:
    """Return whether the optional ICU word segmenter is installed."""
    return _importable("icu4py")


def _kiwi():
    global _kiwi_instance
    with _lock:
        if _kiwi_instance is None:
            from kiwipiepy import Kiwi
            _kiwi_instance = Kiwi()
        return _kiwi_instance


def _sudachi():
    """Return the tokenizer of this thread. SudachiPy tokenizers cannot be used concurrently."""
    global _sudachi_dictionary
    if not hasattr(_local, "sudachi"):
        from sudachipy import Dictionary, SplitMode
        with _lock:
            if _sudachi_dictionary is None:
                _sudachi_dictionary = Dictionary(dict="core")
            # Short units match more reliably than compounds. ``create`` became ``tokenizer`` in 0.7.
            build = getattr(_sudachi_dictionary, "tokenizer", None) or _sudachi_dictionary.create
            _local.sudachi = build(mode=SplitMode.A)
    return _local.sudachi


def _character_pairs(run: str) -> list[str]:
    """Return overlapping pairs of characters, the usual baseline for text without spaces."""
    units: list[str] = []
    for char in run:
        if units and unicodedata.category(char) in ("Mn", "Mc"):
            units[-1] += char
        else:
            units.append(char)
    return units if len(units) < 2 else ["".join(pair) for pair in zip(units, units[1:])]


def _word_script(word: str) -> str | None:
    code = ord(word[0])
    return next((name for name, first, last in _SCRIPT_RANGES if first <= code <= last), None)


@dataclass(frozen=True)
class LexicalContext:
    """Language decisions shared by texts that are compared with each other.

    A short question may not show its language. Reading it like the documents keeps both sides in
    the same units.

    Attributes:
        han: ``ja`` or ``zh``, the language of Han characters.
        stopwords: Function words to drop, keyed by script or language.
        segmenters: Analyzers that apply to the texts.
    """
    han: str = "zh"
    stopwords: dict[str, frozenset[str]] = field(default_factory=dict)
    segmenters: tuple[str, ...] = ()


class TextAnalyzer:
    """Normalize text into comparable content terms.

    Words are compared as written. Apart from Korean and Japanese verbs, inflected forms are not
    reduced to a stem.

    Args:
        backend: ``auto``, ``kiwi``, ``regex`` or ``whitespace``.
        stopwords: ``True`` to drop the function words of the language of each text, ``False`` for none, or an
            iterable of custom stopwords that replaces the built-in lists.
        extra_stopwords: Words added to the active stopword list.

    Raises:
        ValueError: For an unknown backend.
        ImportError: When ``kiwi`` is requested but not installed.
    """

    def __init__(self, backend: str = "auto", stopwords=True, extra_stopwords=()):
        if backend not in BACKENDS:
            raise ValueError(f"tokenizer must be one of {', '.join(BACKENDS)}.")
        if backend == "kiwi" and not kiwi_available():
            raise ImportError('tokenizer="kiwi" requires kiwipiepy: pip install "ragang[ko]"')
        self.backend = backend
        self.resolved_backend = ("kiwi" if kiwi_available() else "regex") if backend == "auto" else backend
        optional = backend in ("auto", "kiwi")
        self._use_sudachi = optional and sudachi_available()
        self._use_icu = optional and icu_available()
        self._by_language = stopwords is True and self.resolved_backend != "whitespace"
        if self.resolved_backend == "whitespace" or stopwords in (True, False, None):
            words = frozenset()
        elif isinstance(stopwords, str):
            raise ValueError("stopwords must be True, False, or an iterable of words.")
        else:
            words = frozenset(self._normalize(word) for word in stopwords)
        if isinstance(extra_stopwords, str):
            raise ValueError("extra_stopwords must be an iterable of words.")
        self.stopwords = words | frozenset(self._normalize(word) for word in extra_stopwords)

    @staticmethod
    def _normalize(text: str) -> str:
        text = unicodedata.normalize("NFKC", str(text))
        # NFKC splits the Thai and Lao vowel AM, which the dictionaries expect in one piece.
        text = text.replace("\u0e4d\u0e32", "\u0e33").replace("\u0ecd\u0eb2", "\u0eb3")
        return _OPTIONAL_MARKS.sub("", text).casefold().strip()

    def describe(self) -> str:
        """Short, content-free identifier recorded in metric provenance."""
        if self.resolved_backend == "whitespace":
            return "whitespace"
        custom = None
        if self.stopwords:
            # Equivalent normalized sets share an identity without recording their contents.
            encoded = json.dumps(sorted(self.stopwords), separators=(",", ":")).encode()
            custom = "custom-stopwords-" + sha256(encoded).hexdigest()[:16]
        parts = [self.resolved_backend]
        if self._by_language:
            parts.append("default-stopwords")
        if custom or not self._by_language:
            parts.append(custom or "no-stopwords")
        parts.append(f"v{ANALYZER_VERSION}")
        if self.resolved_backend == "kiwi":
            parts += [f"kiwi-{version('kiwipiepy')}", f"model-{version('kiwipiepy-model')}"]
        if self._use_sudachi:
            parts += [f"sudachi-{version('SudachiPy')}", f"core-{version('SudachiDict-core')}"]
        if self._use_icu:
            parts.append(f"icu4py-{version('icu4py')}")
        return "/".join(parts)

    def context(self, texts) -> LexicalContext:
        """Decide once how to read texts that are compared with each other.

        Args:
            texts: The compared texts, such as a question and its retrieved documents.

        Returns:
            The decisions to pass to ``tokens`` or ``terms``.
        """
        if self.resolved_backend == "whitespace":
            return LexicalContext(segmenters=("whitespace",))
        texts = [self._normalize(text) for text in texts]
        kana = sum(len(_KANA_CHAR.findall(text)) for text in texts)
        han = "zh"
        if kana and kana / (kana + sum(len(_HAN_CHAR.findall(text)) for text in texts)) >= _KANA_SHARE:
            han = "ja"
        words: dict[str, set[str]] = {}
        segmenters = set()
        for text in texts:
            for match in _runs().finditer(text):
                kind, run = match.lastgroup, match.group()
                segmenters.add(self._segmenter(kind, run, han))
                if kind == "word" and (script := _word_script(run)):
                    words.setdefault(script, set()).add(run)
        return LexicalContext(han, self._function_words(words) if self._by_language else {}, tuple(sorted(segmenters)))

    def _segmenter(self, kind: str, run: str, han: str) -> str:
        if kind == "ko":
            return "kiwi" if self.resolved_backend == "kiwi" else "korean-rules"
        if kind in ("word", "number"):
            return "words"
        if kind == "cjk" and (han == "ja" or _KANA_CHAR.search(run)):
            return "sudachi" if self._use_sudachi else "character-pairs"
        return "icu" if self._use_icu else "character-pairs"

    def tokens(self, text: str, context: LexicalContext | None = None) -> list[str]:
        """Return the normalized content terms in order, including repetitions.

        Args:
            text: Text to analyze.
            context: Decisions from ``context`` for texts that are compared. By default the text decides.
        """
        if self.resolved_backend == "whitespace":
            return text.split()
        context = context or self.context([text])
        text = self._normalize(text)
        found: list[tuple[int, str, str]] = []
        if self.resolved_backend == "kiwi" and _HANGUL_CHAR.search(text):
            found += self._korean_morphemes(text)
        for match in _runs().finditer(text):
            kind, run, start = match.lastgroup, match.group(), match.start()
            if kind == "ko":
                if self.resolved_backend != "kiwi":
                    term, before = _strip_korean_suffix(run), text[start - 1:start]
                    # ``KX2400은`` leaves a particle and ``30일`` a unit, which Kiwi drops as well.
                    if not (before.isalnum() and run in _KOREAN_SUFFIXES or before.isdigit() and term in _KOREAN_UNITS):
                        found.append((start, "ko", term))
            elif kind in ("word", "number"):
                found.append((start, _word_script(run) or "", run))
            else:
                found += [(start + offset, language, term) for offset, language, term in self._segment(kind, run, context.han)]
        found.sort(key=lambda item: item[0])
        return [term for _, script, term in found
                if term and term not in self.stopwords and term not in context.stopwords.get(script, ())]

    def terms(self, text: str, context: LexicalContext | None = None) -> set[str]:
        """Return the distinct content terms."""
        return set(self.tokens(text, context))

    @staticmethod
    def _korean_morphemes(text: str) -> list[tuple[int, str, str]]:
        found, prefix = [], None
        for token in _kiwi().tokenize(text):
            if not _HANGUL_CHAR.search(token.form):
                prefix = None
                continue
            tag = token.tag.split("-")[0]
            if tag == "XPN" and token.form in _KOREAN_NEGATIONS:
                prefix = token
                continue
            if tag in _KIWI_CONTENT_TAGS:
                attached = prefix is not None and prefix.start + prefix.len == token.start
                found.append((token.start, "ko", (prefix.form if attached else "") + token.form))
            prefix = None
        return found

    def _segment(self, kind: str, run: str, han: str) -> list[tuple[int, str, str]]:
        """Split a run without spaces into ``(offset, language, term)``."""
        segmenter = self._segmenter(kind, run, han)
        if segmenter == "character-pairs":
            return [(0, "", pair) for pair in _character_pairs(run)]
        found = []
        for base in range(0, len(run), _SEGMENT_CHARS):
            piece = run[base:base + _SEGMENT_CHARS]
            if segmenter == "sudachi":
                for morpheme in _sudachi().tokenize(piece):
                    tag = morpheme.part_of_speech()
                    if tag[0] in _SUDACHI_CONTENT_TAGS:
                        inflected = tag[0] in ("動詞", "形容詞")
                        found.append((base + morpheme.begin(), "ja",
                                      morpheme.dictionary_form() if inflected else morpheme.surface()))
                continue
            from icu4py.breakers import WordBreaker
            locale, offset = ("zh" if kind == "cjk" else kind), 0
            for part in WordBreaker(piece, locale):
                word = str(part)
                found.append((base + offset, locale, word))
                offset += len(word)
        return found

    @staticmethod
    def _function_words(words: dict[str, set[str]]) -> dict[str, frozenset[str]]:
        """Choose the function words to drop from the language that each script is written in here."""
        removed = {"ko": KOREAN_STOPWORDS, "zh": CHINESE_STOPWORDS, "ja": JAPANESE_STOPWORDS, "th": THAI_STOPWORDS}
        for script, used in words.items():
            languages = WORD_SCRIPTS[script]
            # Single letters such as ``x`` or ``w`` are often symbols, so they only count for English.
            hits = {name: sum(len(word) > 1 or name == "en" for word in used & listed)
                    for name, listed in languages.items()}
            best = max(hits.values())
            # One word such as ``y`` is too little evidence, except for English, the usual second
            # language of technical text.
            if best < 2 and not hits.get("en"):
                continue
            # A short text can fit several languages. Then only their common function words are dropped,
            # so the Vietnamese noun ``do`` is not mistaken for the English verb.
            removed[script] = frozenset.intersection(*(languages[name] for name in hits if hits[name] == best))
        return removed
