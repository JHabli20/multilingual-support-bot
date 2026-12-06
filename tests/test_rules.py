import pytest

from chatbot_starter import rules


@pytest.mark.parametrize(
    "text",
    ["STOP", "stop", "Please stop", "unsubscribe", "Stop sending me messages", "توقف", "Parar", "Arrêtez",
     "Dur", "do not contact me again", "الغاء الاشتراك"],
)
def test_opt_out_words(text):
    assert rules.is_opt_out(text)


@pytest.mark.parametrize(
    "text",
    ["How do I stop a live show from repeating every week?", "Can you stop by next week?", "pricing", ""],
)
def test_long_or_unrelated_sentences_are_not_opt_out(text):
    assert not rules.is_opt_out(text)


def test_resume_words():
    assert rules.is_resume("START")
    assert rules.is_resume("ابدأ")
    assert not rules.is_resume("I want to start a trial with my team")


def test_hot_many_seats_alone_is_hot():
    s = rules.score_hot("We need 60 creator seats")
    assert s.score >= rules.HOT_THRESHOLD
    assert "seats:60" in s.reasons


def test_hot_several_markets_and_mid_sized_roster():
    s = rules.score_hot("We have 12 creators in several markets")
    assert s.score >= rules.HOT_THRESHOLD


def test_hot_ready_to_pay_in_each_language():
    for text in ["We are ready to pay", "Estamos listos para pagar", "Nous sommes prêts à payer",
                 "Ödemeye hazırız", "نحن جاهزون للدفع"]:
        assert rules.score_hot(text).points.get("pay") == 3, text


def test_hot_arabic_indic_digits_and_words():
    assert rules.score_hot("عندنا ٤٠ منشئ").score >= rules.HOT_THRESHOLD
    assert rules.score_hot("لدينا العشرات من المنشئين").score >= rules.HOT_THRESHOLD


@pytest.mark.parametrize("text", ["How much does it cost?", "I have 2 creators", "Can I pay by card?", "hello"])
def test_ordinary_questions_are_not_hot(text):
    assert rules.score_hot(text).score < rules.HOT_THRESHOLD


def test_status_and_technical_cues():
    assert rules.is_status("What is the status of my invoice?")
    assert rules.is_status("¿Cuál es el estado de mi pedido?")
    assert rules.is_status("Où en est ma demande ?")
    assert rules.is_technical("The app crashes when I log in")
    assert rules.is_technical("La API devuelve un error 500")
    assert rules.is_technical("لا يعمل التطبيق")
    assert not rules.is_technical("How much does it cost?")


def test_feature_question_detection():
    assert rules.is_feature_question("Do you support Pinterest?", "en")
    assert rules.is_feature_question("Is there a desktop app?", "en")
    assert not rules.is_feature_question("How much does it cost?", "en")


def test_small_talk_detectors():
    assert rules.is_greeting("Good morning")
    assert rules.is_greeting("مرحبا")
    assert rules.is_thanks("merci beaucoup")
    assert rules.is_ack("👍")
    assert rules.is_ack("ok")
    assert not rules.is_ack("ok but what about pricing")
