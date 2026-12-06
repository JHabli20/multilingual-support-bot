"""The Model interface plus two implementations.

A model never sees the whole world. It gets the customer's question, a few
knowledge cards and the recent turns, and must answer from those cards only.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Mapping, Protocol

from .language import LANGUAGE_NAMES
from .memory import Turn
from .transport import JsonTransport, TransportError, urllib_post_json

NO_ANSWER = "NO_ANSWER"


class ModelError(RuntimeError):
    pass


class ModelConfigError(ModelError):
    pass


@dataclass(frozen=True)
class CardView:
    id: str
    text: str
    score: float = 0.0


@dataclass(frozen=True)
class ModelRequest:
    lang: str
    question: str
    cards: tuple[CardView, ...]
    history: tuple[Turn, ...] = ()
    max_chars: int = 600
    company: str = ""


class Model(Protocol):
    def generate(self, request: ModelRequest) -> str: ...


class TemplateModel:
    """Deterministic and offline: replies with the best card's own sentence, and
    adds the runner-up when it scored nearly as well and still fits."""

    def __init__(self, second_card_ratio: float = 0.7) -> None:
        self.second_card_ratio = second_card_ratio

    def generate(self, request: ModelRequest) -> str:
        if not request.cards:
            return NO_ANSWER
        best = request.cards[0]
        reply = best.text
        if len(request.cards) > 1:
            second = request.cards[1]
            if best.score > 0 and second.score >= self.second_card_ratio * best.score:
                joined = f"{reply} {second.text}"
                if len(joined) <= request.max_chars:
                    reply = joined
        return reply


def build_system_prompt(request: ModelRequest) -> str:
    lang_name = LANGUAGE_NAMES.get(request.lang, "English")
    cards = "\n".join(f"[{c.id}] {c.text}" for c in request.cards)
    return (
        f"You are the customer chat assistant for {request.company or 'the company'}. "
        f"Reply in {lang_name}, in at most {request.max_chars} characters, in plain text. "
        "Use ONLY the facts in the knowledge cards below. Do not add prices, numbers, features or "
        f"promises that are not in the cards. If the cards do not answer the question, reply with exactly {NO_ANSWER}.\n\n"
        f"Knowledge cards:\n{cards}"
    )


def build_messages(request: ModelRequest) -> list[dict[str, str]]:
    msgs = [
        {"role": "user" if t.role == "user" else "assistant", "content": t.text}
        for t in request.history
    ]
    msgs.append({"role": "user", "content": request.question})
    # Providers require alternating roles starting with "user"; merge neighbours.
    merged: list[dict[str, str]] = []
    for m in msgs:
        if merged and merged[-1]["role"] == m["role"]:
            merged[-1]["content"] += "\n" + m["content"]
        else:
            merged.append(dict(m))
    while merged and merged[0]["role"] != "user":
        merged.pop(0)
    return merged


@dataclass
class HTTPModel:
    """A pluggable chat-completion client. ``provider`` is ``openai`` (the
    OpenAI-compatible /chat/completions shape) or ``anthropic`` (the /messages
    shape). Configuration comes from the constructor or from env vars; there are
    no defaults for the URL or key on purpose."""

    provider: str
    url: str
    model_name: str
    api_key: str = field(default="", repr=False)
    max_tokens: int = 300
    transport: JsonTransport = urllib_post_json
    anthropic_version: str = "2023-06-01"

    def __post_init__(self) -> None:
        if self.provider not in ("openai", "anthropic"):
            raise ModelConfigError(f"unknown provider {self.provider!r} (use 'openai' or 'anthropic')")
        if not self.url or not self.model_name:
            raise ModelConfigError("url and model_name are required")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None, transport: JsonTransport = urllib_post_json) -> "HTTPModel":
        env = os.environ if env is None else env
        missing = [k for k in ("CHATBOT_MODEL_PROVIDER", "CHATBOT_MODEL_URL", "CHATBOT_MODEL_NAME", "CHATBOT_MODEL_API_KEY")
                   if not env.get(k)]
        if missing:
            raise ModelConfigError("missing environment variables: " + ", ".join(missing))
        return cls(
            provider=env["CHATBOT_MODEL_PROVIDER"].strip().lower(),
            url=env["CHATBOT_MODEL_URL"].strip(),
            model_name=env["CHATBOT_MODEL_NAME"].strip(),
            api_key=env["CHATBOT_MODEL_API_KEY"].strip(),
            transport=transport,
        )

    def build_payload(self, request: ModelRequest) -> tuple[dict[str, str], dict]:
        system = build_system_prompt(request)
        messages = build_messages(request)
        if self.provider == "anthropic":
            headers = {"x-api-key": self.api_key, "anthropic-version": self.anthropic_version}
            payload = {"model": self.model_name, "max_tokens": self.max_tokens, "system": system, "messages": messages}
        else:
            headers = {"Authorization": f"Bearer {self.api_key}"}
            payload = {
                "model": self.model_name,
                "max_tokens": self.max_tokens,
                "temperature": 0,
                "messages": [{"role": "system", "content": system}, *messages],
            }
        return headers, payload

    def generate(self, request: ModelRequest) -> str:
        headers, payload = self.build_payload(request)
        try:
            data = self.transport(self.url, headers, payload)
        except TransportError as exc:
            raise ModelError(str(exc)) from exc
        try:
            if self.provider == "anthropic":
                parts = [b.get("text", "") for b in data["content"] if b.get("type", "text") == "text"]
                text = "".join(parts)
            else:
                text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelError("unexpected response shape") from exc
        return (text or "").strip()
