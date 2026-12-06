import pytest

from chatbot_starter.knowledge import KnowledgeBase
from chatbot_starter.retrieval import Retriever, content_terms
from chatbot_starter.text import normalize, stem, tokenize


@pytest.fixture(scope="module")
def retriever():
    return Retriever(KnowledgeBase.default())


@pytest.mark.parametrize(
    "query,lang,expected",
    [
        ("How much does it cost?", "en", "pricing"),
        ("Can I add more seats later?", "en", "seats"),
        ("Do you send reminders before a live show?", "en", "scheduling"),
        ("Can I export a report as PDF?", "en", "reports"),
        ("Can we pay by bank transfer?", "en", "payments"),
        ("كم سعر الخطة؟", "ar", "pricing"),
        ("¿Cómo invito a los creadores con un enlace?", "es", "onboarding"),
        ("¿Puedo pagar con tarjeta?", "es", "payments"),
        ("Comment annuler mon abonnement ?", "fr", "cancel_plan"),
        ("Y a-t-il une application mobile ?", "fr", "mobile"),
        ("Fiyatlar nedir?", "tr", "pricing"),
        ("Hangi dilleri destekliyorsunuz?", "tr", "languages"),
    ],
)
def test_best_card_ranks_first(retriever, query, lang, expected):
    result = retriever.search(query, lang)
    assert result.top is not None, query
    assert result.top.card.id == expected, [(h.card.id, round(h.score, 2)) for h in result.hits]


def test_scores_are_sorted_descending(retriever):
    scores = [h.score for h in retriever.search("pricing plans and seats for creators", "en", top_k=5).hits]
    assert scores == sorted(scores, reverse=True)
    assert len(scores) >= 2


def test_no_overlap_returns_no_hits(retriever):
    result = retriever.search("quantum entanglement of pineapples", "en")
    assert result.hits == ()
    assert result.coverage == 0.0


def test_unknown_terms_are_reported(retriever):
    result = retriever.search("Do you support Pinterest scheduling?", "en")
    assert "pinterest" in result.unknown_terms
    assert "support" not in result.unknown_terms  # feature verbs are not evidence


def test_bm25_prefers_higher_term_frequency_and_rarer_terms():
    kb = KnowledgeBase.from_dict({"cards": [
        {"id": "many", "text": {"en": "alpha alpha alpha beta"}},
        {"id": "once", "text": {"en": "alpha gamma delta epsilon"}},
        {"id": "other", "text": {"en": "zeta eta theta"}},
    ]})
    r = Retriever(kb)
    ranked = [h.card.id for h in r.search("alpha", "en").hits]
    assert ranked == ["many", "once"]
    # a rare term beats a common one
    kb2 = KnowledgeBase.from_dict({"cards": [
        {"id": "a", "text": {"en": "common rare"}},
        {"id": "b", "text": {"en": "common filler"}},
        {"id": "c", "text": {"en": "common filler more"}},
    ]})
    assert Retriever(kb2).search("common rare", "en").top.card.id == "a"


def test_language_without_card_text_falls_back_to_english():
    kb = KnowledgeBase.from_dict({"cards": [{"id": "a", "text": {"en": "invoice download"}}]})
    assert Retriever(kb).search("invoice", "fr").top.card.id == "a"


def test_normalize_handles_turkish_and_arabic_variants():
    assert normalize("İSTANBUL ışık") == "istanbul isik"
    assert normalize("أحمد") == normalize("احمد")
    assert normalize("٢٠") == "20"


def test_stemmers_are_consistent():
    assert stem("creators", "en") == stem("creator", "en")
    assert stem("pricing", "en") == stem("price", "en")
    assert stem("fiyatlar", "tr") == stem("fiyat", "tr")
    assert stem("التقارير", "ar") == stem("تقارير", "ar")


def test_content_terms_drop_stopwords_and_digits():
    assert content_terms("What is the price of 3 plans?", "en") == ["pric", "plan"]
    assert tokenize("don't") == ["dont"]
