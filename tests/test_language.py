import pytest

from chatbot_starter.language import detect


@pytest.mark.parametrize(
    "text,lang",
    [
        ("Hello, how much does it cost for our team?", "en"),
        ("مرحبا، كم سعر الخطة؟", "ar"),
        ("Hola, ¿cuánto cuesta el plan para nuestros creadores?", "es"),
        ("Bonjour, combien coûte l'offre pour notre équipe ?", "fr"),
        ("Merhaba, fiyatlar nedir? Bir plan istiyoruz.", "tr"),
    ],
)
def test_detects_five_languages(text, lang):
    d = detect(text)
    assert d.lang == lang
    assert d.reliable


def test_arabic_with_an_english_brand_name_is_still_arabic():
    assert detect("هل تدعمون Acme للجدولة؟").lang == "ar"


def test_turkish_dotless_i_is_a_strong_hint():
    assert detect("Çalışıyor mu?").lang == "tr"


def test_spanish_inverted_question_mark_is_a_strong_hint():
    assert detect("¿Planes?").lang == "es"


@pytest.mark.parametrize("text", ["👍", "12345", "", "???"])
def test_no_evidence_is_unreliable_and_falls_back_to_default(text):
    d = detect(text, default="fr")
    assert not d.reliable
    assert d.lang == "fr"


def test_confidence_is_between_zero_and_one():
    d = detect("Bonjour, nous avez besoin de vous pour notre équipe")
    assert 0 < d.confidence <= 1
