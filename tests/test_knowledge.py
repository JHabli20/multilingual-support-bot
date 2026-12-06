import json

import pytest

from chatbot_starter.knowledge import KnowledgeBase
from chatbot_starter.language import SUPPORTED


def test_default_kb_loads():
    kb = KnowledgeBase.default()
    assert kb.company == "Acme Streaming Agency Tools"
    assert len(kb.cards) >= 10


def test_every_card_has_text_and_keywords_in_every_supported_language():
    for card in KnowledgeBase.default().cards:
        for lang in SUPPORTED:
            assert card.text.get(lang), (card.id, lang)
            assert card.keywords.get(lang), (card.id, lang)


def test_duplicate_ids_are_rejected():
    card = {"id": "a", "text": {"en": "x"}}
    with pytest.raises(ValueError):
        KnowledgeBase.from_dict({"cards": [card, card]})


def test_cards_need_english_fallback():
    with pytest.raises(ValueError):
        KnowledgeBase.from_dict({"cards": [{"id": "a", "text": {"es": "x"}}]})


def test_from_json_roundtrip(tmp_path):
    p = tmp_path / "kb.json"
    p.write_text(json.dumps({"company": "X", "cards": [{"id": "a", "text": {"en": "hi"}}]}))
    assert KnowledgeBase.from_json(p).get("a").text_for("tr") == "hi"
