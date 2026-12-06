"""Per-phone-number conversation memory, in memory with optional JSON persistence."""

from __future__ import annotations

import json
import os
import re
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path


def normalize_phone(raw: str) -> str:
    """Keep digits only and prefix with a plus, so '+1 (555) 010-0100' and
    '15550100100' map to the same conversation."""
    digits = re.sub(r"\D", "", raw or "")
    if not digits:
        raise ValueError("empty phone number")
    return "+" + digits


@dataclass
class Turn:
    role: str  # "user" or "bot"
    text: str
    ts: float = 0.0


@dataclass
class Conversation:
    phone: str
    lang: str = "en"
    turns: list[Turn] = field(default_factory=list)
    replies_sent: int = 0
    closed: bool = False  # the customer opted out
    handoffs: int = 0
    budget_notified: bool = False
    hot_points: dict[str, int] = field(default_factory=dict)
    hot_notified: bool = False

    @property
    def handed_off(self) -> bool:
        return self.handoffs > 0

    def add(self, role: str, text: str, ts: float, max_turns: int) -> None:
        self.turns.append(Turn(role, text, ts))
        if len(self.turns) > max_turns:
            del self.turns[: len(self.turns) - max_turns]

    def history(self, limit: int = 6) -> list[Turn]:
        return self.turns[-limit:]


class ConversationStore:
    def __init__(self, path: str | Path | None = None) -> None:
        self._path = Path(path) if path else None
        self._data: dict[str, Conversation] = {}
        self._lock = threading.Lock()
        if self._path and self._path.exists():
            self._load()

    def get(self, phone: str) -> Conversation:
        key = normalize_phone(phone)
        with self._lock:
            if key not in self._data:
                self._data[key] = Conversation(phone=key)
            return self._data[key]

    def peek(self, phone: str) -> Conversation | None:
        return self._data.get(normalize_phone(phone))

    def all(self) -> list[Conversation]:
        return list(self._data.values())

    def __len__(self) -> int:
        return len(self._data)

    def save(self) -> None:
        if not self._path:
            return
        with self._lock:
            payload = {k: asdict(v) for k, v in self._data.items()}
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self._path)

    def _load(self) -> None:
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        for key, value in raw.items():
            turns = [Turn(**t) for t in value.pop("turns", [])]
            self._data[key] = Conversation(turns=turns, **value)
