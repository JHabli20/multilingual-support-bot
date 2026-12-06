"""Text normalisation, tokenisation and light stemming for five languages."""

from __future__ import annotations

import re
import unicodedata

_DIGITS = {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}
_DIGITS.update({ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")})

_ARABIC_MAP = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ى": "ي",
        "ة": "ه",
        "ؤ": "و",
        "ئ": "ي",
        "ـ": "",
    }
)

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def normalize(text: str) -> str:
    """Lowercase, strip accents and Arabic marks, unify digits and letter variants."""
    text = text.replace("İ", "i").lower().replace("ı", "i")
    text = text.replace("'", "").replace("’", "")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = text.translate(_DIGITS).translate(_ARABIC_MAP)
    return text


def tokenize(text: str) -> list[str]:
    """Normalise and split into word tokens (letters and digits only)."""
    return _TOKEN_RE.findall(normalize(text))


_TR_SUFFIXES = sorted(
    ["lari", "leri", "lar", "ler", "nin", "nun", "dan", "den", "tan", "ten",
     "imiz", "iniz", "miz", "niz", "da", "de", "ta", "te", "in", "un"],
    key=len,
    reverse=True,
)


def stem(token: str, lang: str) -> str:
    """A deliberately light stemmer. Query and documents share it, so it only
    has to be consistent, not linguistically perfect."""
    if token.isdigit():
        return token
    if lang == "ar":
        for prefix in ("وال", "بال", "لل", "ال"):
            if token.startswith(prefix) and len(token) - len(prefix) >= 3:
                token = token[len(prefix):]
                break
        for suffix in ("ات", "ون", "ين"):
            if token.endswith(suffix) and len(token) - len(suffix) >= 3:
                token = token[: -len(suffix)]
                break
        return token
    if lang == "tr":
        for _ in range(2):
            for suffix in _TR_SUFFIXES:
                if token.endswith(suffix) and len(token) - len(suffix) >= 3:
                    token = token[: -len(suffix)]
                    break
            else:
                break
        return token
    if lang == "en":
        if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        for suffix in ("ing", "ed"):
            if len(token) - len(suffix) >= 4 and token.endswith(suffix):
                token = token[: -len(suffix)]
                break
        if len(token) > 4 and token.endswith("e"):
            token = token[:-1]
        return token
    # es, fr: drop plural s/x, then a final vowel on longer words.
    if len(token) > 3 and token[-1] in "sx":
        token = token[:-1]
    if len(token) > 4 and token[-1] in "aeo":
        token = token[:-1]
    return token
