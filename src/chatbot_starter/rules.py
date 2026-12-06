"""Rules that run before any answer is composed.

Everything here is plain keyword matching on normalised text, so each rule can
be read, tested and changed without touching a model.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .retrieval import FEATURE_VERBS
from .text import normalize, tokenize


def _joined(text: str) -> str:
    return " " + " ".join(tokenize(text)) + " "


def _norm_phrases(items: list[str]) -> list[str]:
    return [" " + " ".join(tokenize(p)) + " " for p in items]


def _contains_any(joined: str, phrases: list[str]) -> bool:
    return any(p in joined for p in phrases)


# ---------------------------------------------------------------- opt-out

_OPT_OUT_WORDS = {
    normalize(w)
    for w in "stop unsubscribe quit optout parar detener baja arreter arretez desabonner desinscrire "
             "durdur dur توقف ايقاف".split()
}
_OPT_OUT_PHRASES = _norm_phrases([
    "opt out", "stop messaging me", "do not contact me", "dont contact me", "remove me",
    "darme de baja", "no me escriban", "no me contacten", "ne me contactez plus",
    "se desabonner", "me desinscrire", "rahatsiz etmeyin", "abonelikten cik",
    "الغاء الاشتراك", "لا ترسل", "لا تراسلوني", "لا تتصلوا",
])
_RESUME_WORDS = {normalize(w) for w in "start subscribe empezar reprendre baslat ابدا".split()}


def is_opt_out(text: str) -> bool:
    tokens = tokenize(text)
    if not tokens:
        return False
    if len(tokens) <= 4 and any(t in _OPT_OUT_WORDS for t in tokens):
        return True
    return _contains_any(_joined(text), _OPT_OUT_PHRASES)


def is_resume(text: str) -> bool:
    tokens = tokenize(text)
    return 0 < len(tokens) <= 2 and tokens[0] in _RESUME_WORDS


# -------------------------------------------------- greeting, thanks, ack

def _word_set(raw: str) -> set[str]:
    return {t for t in tokenize(raw)}


_GREETING = _word_set(
    "hello hi hey good morning afternoon evening hola buenas buenos dias tardes noches bonjour salut "
    "bonsoir merhaba selam gunaydin مرحبا اهلا هلا السلام عليكم وعليكم سلام صباح مساء الخير النور"
)
_THANKS = _word_set(
    "thanks thank you very much gracias muchas merci beaucoup tesekkurler tesekkur ederim sag olun cok "
    "شكرا جزيلا لك يعطيك العافيه"
)
_ACK = _word_set("ok okay k kk tamam vale bien entendu accord dacord sure حسنا تمام طيب اوكي")


def _only(text: str, vocab: set[str], max_tokens: int) -> bool:
    tokens = tokenize(text)
    return 0 < len(tokens) <= max_tokens and all(t in vocab for t in tokens)


def is_greeting(text: str) -> bool:
    return _only(text, _GREETING, 4)


def is_thanks(text: str) -> bool:
    return _only(text, _THANKS, 5)


def is_ack(text: str) -> bool:
    """Emoji-only or a bare "ok": nothing to answer, nothing to hand off."""
    tokens = tokenize(text)
    return not tokens or _only(text, _ACK, 2)


# ------------------------------------------------- question classification

_STATUS = _norm_phrases([
    "status", "where is my", "where are my", "when will", "any update", "update on", "still waiting",
    "have you received", "did you receive", "is it down", "outage", "release date", "roadmap", "coming soon",
    "estado", "donde esta mi", "cuando estara", "cuando llega", "alguna novedad", "actualizacion",
    "sigo esperando", "ya recibieron", "fecha de lanzamiento",
    "statut", "etat", "ou en est", "quand sera", "des nouvelles", "mise a jour", "toujours en attente",
    "avez vous recu", "date de sortie",
    "durum", "ne zaman", "nerede", "guncelleme", "hala bekliyorum", "aldiniz mi", "kesinti", "cikis tarihi",
    "حاله", "اين طلبي", "متى سيتم", "متى ستصبح", "هل وصلكم", "تحديث", "لا زلت انتظر", "انقطاع", "موعد الاطلاق",
])

_TECH = _norm_phrases([
    "error", "errors", "bug", "bugs", "crash", "crashes", "crashing", "broken", "not working", "doesnt work",
    "does not work", "wont load", "cant login", "cant log in", "api", "webhook", "webhooks", "sdk", "token",
    "stack trace", "exception", "timeout", "500", "404", "integration", "integrations",
    "errores", "fallo", "falla", "no funciona", "no carga", "se cae", "caido", "excepcion", "integracion",
    "erreur", "erreurs", "panne", "plante", "ne marche pas", "ne fonctionne pas", "ne charge pas", "jeton",
    "hata", "hatasi", "hatalar", "calismiyor", "cokuyor", "bozuk", "acilmiyor", "istisna", "entegrasyon",
    "خطا", "مشكله", "لا يعمل", "لا تعمل", "لا يفتح", "تعطل", "عطل", "واجهه برمجيه", "تكامل",
])

_QUESTION_AUX = _word_set(
    "do does can could is are will would "
    "tienen tiene hay puede pueden existe "
    "avez est peut pouvez existe "
    "هل "
)
_EXISTENCE_PHRASES = _norm_phrases([
    "is there", "are there", "hay", "existe", "il y a", "var mi", "يوجد", "tienen", "avez vous", "vous avez",
    "destekliyor mu", "sunuyor musunuz", "هل لديكم", "هل تدعمون",
])
_FEATURE_WORDS = _word_set("available exist exists possible able integrate integrates integration")


def is_technical(text: str) -> bool:
    return _contains_any(_joined(text), _TECH)


def is_status(text: str) -> bool:
    return _contains_any(_joined(text), _STATUS)


def is_feature_question(text: str, lang: str) -> bool:
    """A question of the form "do you have / support / offer X"."""
    tokens = tokenize(text)
    has_q = "?" in text or "؟" in text or (tokens and tokens[0] in _QUESTION_AUX)
    verbs = set().union(*FEATURE_VERBS.values()) | _FEATURE_WORDS
    asks_feature = any(t in verbs for t in tokens)
    return bool((has_q and asks_feature) or _contains_any(_joined(text), _EXISTENCE_PHRASES))


# ---------------------------------------------------------------- hot lead

_COUNT_NOUNS = [normalize(w) for w in (
    "creator seat account host streamer agent licen user member "
    "creador asiento cuenta presentador usuario licencia miembro "
    "createur place compte animateur utilisateur licence membre "
    "yayinci koltuk hesap kullanici lisans uye sunucu icerik "
    "منشئ مقعد حساب مضيف مستخدم ترخيص مبدع عضو مقاعد حسابات").split()]
_MARKET_NOUNS = [normalize(w) for w in (
    "market countr region territor mercado pais marche pays pazar ulke bolge اسواق سوق دول دوله بلدان مناطق").split()]
_BIG_QUANT = {normalize(w) for w in (
    "dozens hundreds thousands decenas cientos centaines dizaines onlarca yuzlerce العشرات المئات مئات عشرات").split()}
_SEVERAL = {normalize(w) for w in (
    "several multiple various different varios multiples diferentes plusieurs differents divers "
    "birkac farkli عدة عده متعدده مختلفه كثير").split()}
_PAY_INTENT = _norm_phrases([
    "ready to pay", "ready to buy", "want to buy", "want to purchase", "send the invoice", "send an invoice",
    "send me the invoice", "sign up now", "we want to subscribe", "ready to sign", "lets start now",
    "listo para pagar", "listos para pagar", "quiero comprar", "queremos comprar", "quiero contratar",
    "queremos contratar", "envie la factura", "mandame la factura",
    "pret a payer", "prets a payer", "je veux acheter", "nous voulons acheter", "envoyez la facture",
    "envoyez moi la facture", "nous voulons souscrire",
    "odemeye hazir", "odemeye haziriz", "odemeye hazirim", "satin almak istiyoruz", "satin almak istiyorum", "satin alacagiz", "faturayi gonderin",
    "جاهز للدفع", "جاهزون للدفع", "نريد الشراء", "اريد الشراء", "ارسل الفاتوره", "ارسلوا الفاتوره",
    "نريد الاشتراك", "اريد الاشتراك",
])

HOT_THRESHOLD = 3


@dataclass(frozen=True)
class HotSignals:
    points: dict[str, int] = field(default_factory=dict)
    reasons: tuple[str, ...] = ()

    @property
    def score(self) -> int:
        return sum(self.points.values())


def _near(tokens: list[str], i: int, nouns: list[str], span: int = 2) -> bool:
    window = [w[2:] if w.startswith("ال") and len(w) > 4 else w for w in tokens[i + 1 : i + 1 + span]]
    return any(any(w.startswith(n) for n in nouns) for w in window)


def score_hot(text: str) -> HotSignals:
    """Score buying intent in one message. Categories: seats, markets, pay."""
    tokens = tokenize(text)
    points: dict[str, int] = {}
    reasons: list[str] = []

    for i, tok in enumerate(tokens):
        if tok.isdigit() and _near(tokens, i, _COUNT_NOUNS):
            n = int(tok) if len(tok) < 7 else 10**6
            p = 3 if n >= 25 else 2 if n >= 10 else 1 if n >= 5 else 0
            if p > points.get("seats", 0):
                points["seats"] = p
                reasons = [r for r in reasons if not r.startswith("seats")] + [f"seats:{n}"]
        elif tok in _BIG_QUANT and _near(tokens, i, _COUNT_NOUNS, span=3):
            if points.get("seats", 0) < 3:
                points["seats"] = 3
                reasons = [r for r in reasons if not r.startswith("seats")] + ["seats:many"]
        if tok.isdigit() and int(tok) >= 2 and _near(tokens, i, _MARKET_NOUNS):
            points["markets"] = 2
            reasons.append(f"markets:{tok}")
        elif tok in _SEVERAL and _near(tokens, i, _MARKET_NOUNS):
            points["markets"] = 2
            reasons.append("markets:several")
    if _contains_any(_joined(text), _PAY_INTENT):
        points["pay"] = 3
        reasons.append("ready_to_pay")
    points = {k: v for k, v in points.items() if v}
    return HotSignals(points, tuple(dict.fromkeys(reasons)))
