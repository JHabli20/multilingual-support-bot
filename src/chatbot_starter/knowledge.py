"""Knowledge cards: small multilingual facts the bot is allowed to state."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PATH = Path(__file__).parent / "data" / "acme_cards.json"


@dataclass(frozen=True)
class Card:
    id: str
    text: dict[str, str]
    keywords: dict[str, list[str]] = field(default_factory=dict)

    def text_for(self, lang: str) -> str:
        return self.text.get(lang) or self.text["en"]

    def keywords_for(self, lang: str) -> list[str]:
        return self.keywords.get(lang) or self.keywords.get("en", [])

    def has_lang(self, lang: str) -> bool:
        return lang in self.text


@dataclass(frozen=True)
class KnowledgeBase:
    company: str
    cards: tuple[Card, ...]

    @classmethod
    def from_dict(cls, data: dict) -> "KnowledgeBase":
        cards = tuple(
            Card(id=c["id"], text=dict(c["text"]), keywords={k: list(v) for k, v in c.get("keywords", {}).items()})
            for c in data["cards"]
        )
        ids = [c.id for c in cards]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate card ids in knowledge base")
        for card in cards:
            if "en" not in card.text:
                raise ValueError(f"card {card.id!r} has no English text (the fallback language)")
        return cls(company=data.get("company", ""), cards=cards)

    @classmethod
    def from_json(cls, path: str | Path) -> "KnowledgeBase":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    @classmethod
    def default(cls) -> "KnowledgeBase":
        return cls.from_json(DEFAULT_PATH)

    def get(self, card_id: str) -> Card:
        for card in self.cards:
            if card.id == card_id:
                return card
        raise KeyError(card_id)
