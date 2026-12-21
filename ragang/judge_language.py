"""Ask judges to write their explanations in one language, and count explanations that did not.

Local judge models drift into the language they were trained on most: in a Korean trial a Qwen
model wrote some reasons in Chinese. The verdict itself is unaffected, but the dashboard shows the
reasons to reviewers who may not read that language.
"""

import re

# Code: (English name, native name, scripts that a text in this language is written in).
LANGUAGES = {
    "ko": ("Korean", "한국어", ("hangul",)),
    "en": ("English", "English", ("latin",)),
    "zh": ("Simplified Chinese", "简体中文", ("han",)),
    "zh-TW": ("Traditional Chinese", "繁體中文", ("han",)),
    "ja": ("Japanese", "日本語", ("kana", "han")),
    "es": ("Spanish", "Español", ("latin",)),
    "fr": ("French", "Français", ("latin",)),
    "de": ("German", "Deutsch", ("latin",)),
    "pt": ("Portuguese", "Português", ("latin",)),
    "ru": ("Russian", "Русский", ("cyrillic",)),
    "vi": ("Vietnamese", "Tiếng Việt", ("latin",)),
    "id": ("Indonesian", "Bahasa Indonesia", ("latin",)),
}
_SCRIPTS = {
    "hangul": re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]"),
    "kana": re.compile(r"[\u3040-\u30ff]"),
    "han": re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]"),
    "cyrillic": re.compile(r"[\u0400-\u04ff]"),
    "latin": re.compile(r"[A-Za-z\u00c0-\u024f\u1e00-\u1eff]"),
}


def validate(code):
    """Return the language code, or raise ``ValueError`` for an unsupported one. ``None`` passes."""
    if code is not None and code not in LANGUAGES:
        raise ValueError(f"reason_language must be one of {', '.join(LANGUAGES)}")
    return code


def instruction(code):
    """Prompt sentence that fixes the language of every free-text field the judge writes."""
    english, native, _ = LANGUAGES[code]
    other = "" if code.startswith("zh") else ", including Chinese,"
    sentence = (f"\nWrite every free-text value you return (claims, reasons) in {english} ({native}). "
                f"Do not use any other language{other} even when the documents or answer use one.")
    if code == "ko":
        sentence += " 모든 설명은 반드시 한국어로 쓰세요."
    return sentence


def _counts(text):
    return {name: len(pattern.findall(text)) for name, pattern in _SCRIPTS.items()}


def in_language(text, code):
    """Whether the letters of a text are mostly in the scripts of the language.

    Text without letters (numbers, symbols) passes. Japanese mixes kana and Han, so it passes when
    either is the main script; Korean that quotes a few Han characters still passes.
    """
    counts = _counts(text)
    letters = sum(counts.values())
    if not letters:
        return True
    expected = sum(counts[name] for name in LANGUAGES[code][2])
    if code.startswith("zh") and (counts["kana"] or counts["hangul"]):
        return False
    return expected * 2 > letters


def off_language(texts, code):
    """Number of non-empty texts that are not mostly written in the language."""
    return sum(1 for text in texts if isinstance(text, str) and text.strip() and not in_language(text, code))
