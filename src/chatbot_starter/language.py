"""Language detection by script and common words.

Arabic is recognised by script. The Latin-script languages (English, Spanish,
French, Turkish) are scored on a small list of very common words plus a few
characters that are strong hints, such as the Spanish inverted question mark
or the Turkish dotless i.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .text import normalize, tokenize

SUPPORTED = ("en", "ar", "es", "fr", "tr")

LANGUAGE_NAMES = {
    "en": "English",
    "ar": "Arabic",
    "es": "Spanish",
    "fr": "French",
    "tr": "Turkish",
}

_COMMON = {
    "en": "the and is are you your do does how what can we our with for have hello hi thanks "
          "please price much many ready need want to of it my this that not i am if when "
          "which who where about from they there will would could a an on in at be or me us "
          "us yes no pay buy it its".split(),
    "es": "el los las una es son usted ustedes tienen tiene como que cuanto para con por hola "
          "gracias favor necesito quiero nuestro nuestros mis mi creadores estan esta pero muy "
          "tambien cuando donde puedo pueden hay si del al nos sus tu su un y".split(),
    "fr": "le les des une est sont vous nous avez comment quoi quel quelle combien pour avec "
          "bonjour merci besoin voulons veux je mes notre dans sur aussi tres ou peut peuvent "
          "pouvez puis du au ce cette ils elle sont quand etes mon ma et".split(),
    "tr": "bir ve bu icin ne nasil kac merhaba tesekkurler evet hayir var mi mu degil fiyat "
          "istiyoruz istiyorum cok ile benim bizim lutfen olarak ama nedir nerede ben biz siz "
          "musunuz misiniz miyiz mumkun gibi daha".split(),
}
# Drop words that are shared between languages so they do not vote for the wrong one.
_shared = {w for lang, ws in _COMMON.items() for w in ws if sum(w in set(o) for o in _COMMON.values()) > 1}
_COMMON_SETS = {lang: {normalize(w) for w in ws} - {normalize(s) for s in _shared} for lang, ws in _COMMON.items()}

_CHAR_HINTS = {
    "tr": ("ğ", "ş", "ı", "İ"),
    "es": ("ñ", "¿", "¡"),
    "fr": ("œ", "à", "è", "ê", "ù", "ë", "î", "ô", "â", "û"),
}
_CHAR_WEIGHT = {"tr": 3.0, "es": 3.0, "fr": 1.0}


@dataclass(frozen=True)
class Detection:
    lang: str
    confidence: float
    reliable: bool
    scores: dict[str, float] = field(default_factory=dict)


def _is_arabic(ch: str) -> bool:
    o = ord(ch)
    return 0x0600 <= o <= 0x06FF or 0x0750 <= o <= 0x077F or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF


def detect(text: str, default: str = "en") -> Detection:
    """Return the most likely language. ``reliable`` is False when there is no
    evidence at all (an emoji, a number, one ambiguous word); callers should then
    keep the language already used in the conversation."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return Detection(default, 0.0, False, {})
    arabic = sum(1 for c in letters if _is_arabic(c))
    if arabic / len(letters) >= 0.5:
        return Detection("ar", 1.0, True, {"ar": float(arabic)})

    tokens = set(tokenize(text))
    scores: dict[str, float] = {}
    for lang, words in _COMMON_SETS.items():
        score = float(len(tokens & words))
        for ch in _CHAR_HINTS.get(lang, ()):
            if ch in text:
                score += _CHAR_WEIGHT[lang]
        if score:
            scores[lang] = score
    if not scores:
        return Detection(default, 0.0, False, {})
    best = max(scores, key=lambda k: (scores[k], k == default))
    total = sum(scores.values())
    return Detection(best, scores[best] / total, True, scores)
