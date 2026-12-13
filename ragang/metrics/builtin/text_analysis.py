"""Language-aware lexical analysis shared by token-based metrics.

Whitespace splitting treats ``환불은`` and ``환불`` as unrelated tokens, so lexical
metrics under-count Korean matches whenever a particle or ending is attached.
``TextAnalyzer`` normalizes text, separates particles/endings and removes
function words before metrics compare token sets.

Backends
--------
``kiwi``
    Morphological analysis with the optional ``kiwipiepy`` package
    (``pip install "ragang[ko]"``). Only content morphemes are kept: nouns,
    numerals, foreign/Chinese characters, roots, and verb/adjective stems.
``regex``
    Dependency-free fallback. Unicode word tokens are lowercased and a
    conservative list of Korean particles/endings is stripped from Hangul
    tokens. This is a heuristic and less accurate than ``kiwi``.
``auto``
    ``kiwi`` when it can be imported, otherwise ``regex``. The resolved backend
    is recorded in metric provenance so runs with different backends are never
    compared as the same evaluator.
``whitespace``
    The legacy ``str.split()`` behavior with no normalization or stopwords.
"""

from __future__ import annotations

from hashlib import sha256
from importlib.metadata import version
import json
import re
import threading
import unicodedata

ANALYZER_VERSION = "1"
BACKENDS = ("auto", "kiwi", "regex", "whitespace")

# Content morphemes in the Sejong-derived tag set used by Kiwi. Irregular and
# regular-conjugation variants (e.g. ``VV-R``, ``VA-I``) are matched by prefix.
_KIWI_CONTENT_TAGS = frozenset({"NNG", "NNP", "NR", "SL", "SN", "SH", "XR", "VV", "VA"})

# Function words that carry little retrieval signal. Kiwi emits verb stems
# without ``다`` (``하``, ``있``), so both forms are listed.
KOREAN_STOPWORDS = frozenset("""
것 수 등 및 또는 그리고 그러나 하지만 그래서 그런데 따라서 즉 또 또한 혹은
이 그 저 이것 그것 저것 여기 거기 저기 이런 그런 저런 어떤 무슨 무엇 뭐 뭔가 어느
누구 언제 어디 어떻게 왜 얼마 얼마나 몇
하 하다 있 있다 되 되다 없 없다 같 같다 않 않다 이다 아니 아니다
대하 대하다 위하 위하다 통하 통하다 관하 관하다 의하 의하다
때 경우 중 내 외 간 점 데 바 듯 뿐 따름 정도 관련 대한 위한 통한
좀 잘 더 덜 매우 아주 너무 정말 다 모두 모든 각 여러 우리 저희 너희 당신
알려 주 주다 주세요 알 알다 싶 싶다 말 말다 보 보다
""".split())

ENGLISH_STOPWORDS = frozenset("""
a an the and or but if then else when while of at by for with about against between
into through during before after above below to from up down in out on off over under
again further once here there all any both each few more most other some such no nor
not only own same so than too very can will just should now is are was were be been
being have has had having do does did doing i me my myself we our ours ourselves you
your yours yourself yourselves he him his himself she her hers herself it its itself
they them their theirs themselves what which who whom this that these those am
how why where would could may might must shall also as please tell give
""".split())

DEFAULT_STOPWORDS = KOREAN_STOPWORDS | ENGLISH_STOPWORDS

# Longest suffix wins. A one-syllable suffix is stripped only from tokens of at
# least three syllables to avoid cutting nouns such as ``사과`` or ``나이``.
_KOREAN_SUFFIXES = tuple(sorted("""
에서부터 으로부터 이라는 이라고 에게서 한테서 에서는 으로는 에게는 이라면 입니다 습니다
합니다 했습니다 됩니다 있습니다 없습니다 하는 하고 하며 하여 해서 했다 한다 하다 이다
에서 으로 에게 한테 까지 부터 처럼 보다 마다 조차 마저 이나 이며 이고 라는 라고 이란
께서 에는 와는 과는 로는 은 는 이 가 을 를 에 의 와 과 도 만 로 나 랑
""".split(), key=len, reverse=True))
_WORD = re.compile(r"\w+", re.UNICODE)
_HANGUL = re.compile(r"[가-힣]")


def _strip_korean_suffix(token: str) -> str:
    if not _HANGUL.search(token):
        return token
    for suffix in _KOREAN_SUFFIXES:
        if not token.endswith(suffix):
            continue
        stem = token[: -len(suffix)]
        minimum_stem = 2 if len(suffix) == 1 else 1
        if len(stem) >= minimum_stem:
            return stem
    return token


_kiwi_lock = threading.Lock()
_kiwi_instance = None


def kiwi_available() -> bool:
    """Return whether the optional Korean morphological analyzer can be imported."""
    try:
        import kiwipiepy  # noqa: F401
    except Exception:
        return False
    return True


def _kiwi():
    global _kiwi_instance
    with _kiwi_lock:
        if _kiwi_instance is None:
            from kiwipiepy import Kiwi
            _kiwi_instance = Kiwi()
        return _kiwi_instance


class TextAnalyzer:
    """Normalize text into comparable content terms.

    Args:
        backend: ``auto``, ``kiwi``, ``regex`` or ``whitespace``.
        stopwords: ``True`` for the built-in Korean/English list, ``False`` for none, or an iterable
            of custom stopwords that replaces the list.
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
        if self.resolved_backend == "whitespace":
            words = frozenset()
        elif stopwords is True:
            words = DEFAULT_STOPWORDS
        elif stopwords is False or stopwords is None:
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
        return unicodedata.normalize("NFKC", str(text)).casefold().strip()

    def describe(self) -> str:
        """Short, content-free identifier recorded in metric provenance."""
        if self.resolved_backend == "whitespace":
            return "whitespace"
        if self.stopwords == DEFAULT_STOPWORDS:
            stopwords = "default-stopwords"
        elif not self.stopwords:
            stopwords = "no-stopwords"
        else:
            # Equivalent normalized sets share an identity without recording their contents.
            encoded = json.dumps(sorted(self.stopwords), separators=(",", ":")).encode()
            stopwords = "custom-stopwords-" + sha256(encoded).hexdigest()[:16]
        description = f"{self.resolved_backend}/{stopwords}/v{ANALYZER_VERSION}"
        if self.resolved_backend == "kiwi":
            description += f"/kiwi-{version('kiwipiepy')}/model-{version('kiwipiepy-model')}"
        return description

    def tokens(self, text: str) -> list[str]:
        """Return the normalized content terms in order, including repetitions."""
        if self.resolved_backend == "whitespace":
            return text.split()
        normalized = unicodedata.normalize("NFKC", text)
        if self.resolved_backend == "kiwi":
            terms = [
                token.form.casefold() for token in _kiwi().tokenize(normalized)
                if token.tag.split("-")[0] in _KIWI_CONTENT_TAGS
            ]
        else:
            terms = [_strip_korean_suffix(word) for word in _WORD.findall(normalized.casefold())]
        return [term for term in terms if term and term not in self.stopwords]

    def terms(self, text: str) -> set[str]:
        """Return the distinct content terms."""
        return set(self.tokens(text))
