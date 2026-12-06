"""The bot: one ``handle`` call per inbound message, one decision, at most one reply."""

from __future__ import annotations

import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Callable, Protocol

from . import rules
from .knowledge import KnowledgeBase
from .language import detect
from .memory import Conversation, ConversationStore, normalize_phone
from .messages import message
from .models import NO_ANSWER, CardView, Model, ModelError, ModelRequest, TemplateModel
from .notifier import Notification, Notifier
from .retrieval import Retriever
from .text import normalize


@dataclass(frozen=True)
class Inbound:
    message_id: str
    phone: str
    text: str = ""
    media: bool = False  # image, voice note, sticker, document


@dataclass
class Outcome:
    message_id: str
    phone: str
    lang: str
    action: str
    reply: str | None = None
    flags: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    hot: bool = False
    sent: bool = False


class Sender(Protocol):
    def send(self, phone: str, text: str) -> None: ...


class ListSender:
    """Records every send. Used by the demo and the tests."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, phone: str, text: str) -> None:
        self.sent.append((phone, text))


@dataclass
class BotConfig:
    max_replies: int = 12  # replies per conversation before a teammate takes over
    max_reply_chars: int = 600
    max_turns: int = 20
    min_score: float = 0.8
    min_coverage: float = 0.5
    dedupe_window: float = 5.0  # seconds; same phone and same text counts as a duplicate


class DuplicateGuard:
    """Makes one inbound message produce at most one send.

    Two checks: the provider's message id (webhooks are delivered at least
    once), and the same phone repeating the same text inside a short window
    (providers that retry with a fresh id)."""

    def __init__(self, window: float = 5.0, clock: Callable[[], float] = time.time, max_ids: int = 5000) -> None:
        self._window = window
        self._clock = clock
        self._max = max_ids
        self._ids: OrderedDict[str, None] = OrderedDict()
        self._recent: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    def claim(self, message_id: str, phone: str, text: str) -> bool:
        now = self._clock()
        key = (phone, normalize(text).strip())
        with self._lock:
            if message_id and message_id in self._ids:
                return False
            last = self._recent.get(key)
            if text.strip() and last is not None and now - last < self._window:
                return False
            if message_id:
                self._ids[message_id] = None
                while len(self._ids) > self._max:
                    self._ids.popitem(last=False)
            self._recent[key] = now
            if len(self._recent) > self._max:
                self._recent = {k: t for k, t in self._recent.items() if now - t < self._window}
            return True

    def release(self, message_id: str, phone: str, text: str) -> None:
        with self._lock:
            self._ids.pop(message_id, None)
            self._recent.pop((phone, normalize(text).strip()), None)


_NUMBER_RE = re.compile(r"\d+")
_LINK_RE = re.compile(r"https?://\S+|\S+@\S+\.\S+")


def is_grounded(reply: str, request: ModelRequest) -> bool:
    """Cheap check on a model's reply: every number, link and email in it must
    appear in the cards or in the customer's question."""
    source = normalize(" ".join(c.text for c in request.cards) + " " + request.question)
    text = normalize(reply)
    if any(n not in set(_NUMBER_RE.findall(source)) for n in _NUMBER_RE.findall(text)):
        return False
    return all(link.rstrip(".,;") in source for link in _LINK_RE.findall(text))


def trim_reply(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for mark in (". ", "؟ ", "? ", "。"):
        idx = cut.rfind(mark)
        if idx >= limit // 4:
            return cut[: idx + 1].strip()
    return cut.rsplit(" ", 1)[0].strip()


class Bot:
    def __init__(
        self,
        kb: KnowledgeBase | None = None,
        model: Model | None = None,
        notifier: Notifier | None = None,
        sender: Sender | None = None,
        store: ConversationStore | None = None,
        config: BotConfig | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.kb = kb if kb is not None else KnowledgeBase.default()
        self.model = model if model is not None else TemplateModel()
        self.fallback = TemplateModel()
        self.notifier = notifier
        self.sender = sender
        self.store = store if store is not None else ConversationStore()
        self.config = config if config is not None else BotConfig()
        self.clock = clock
        self.retriever = Retriever(self.kb)
        self.guard = DuplicateGuard(self.config.dedupe_window, clock)

    # ------------------------------------------------------------ public API

    def handle(self, inbound: Inbound) -> Outcome:
        phone = normalize_phone(inbound.phone)
        text = (inbound.text or "").strip()
        if not self.guard.claim(inbound.message_id, phone, text):
            conv = self.store.peek(phone)
            return Outcome(inbound.message_id, phone, conv.lang if conv else "en", "duplicate", flags=["duplicate"])
        try:
            outcome = self._process(inbound, phone, text)
        except Exception:
            self.guard.release(inbound.message_id, phone, text)
            raise
        if outcome.reply and self.sender:
            self.sender.send(phone, outcome.reply)
            outcome.sent = True
        self.store.save()
        return outcome

    # --------------------------------------------------------------- pipeline

    def _process(self, inbound: Inbound, phone: str, text: str) -> Outcome:
        now = self.clock()
        conv = self.store.get(phone)
        conv.add("user", text or "[media]", now, self.config.max_turns)
        det = detect(text, default=conv.lang)
        if det.reliable:
            conv.lang = det.lang
        lang = conv.lang
        out = Outcome(inbound.message_id, phone, lang, "answered")

        # 1. opt-out always wins, even over the reply budget
        if text and rules.is_opt_out(text):
            conv.closed = True
            return self._say(conv, out, "opt_out", message("opt_out", lang), flags=["opt_out"])
        if conv.closed:
            if text and rules.is_resume(text):
                conv.closed = False
                return self._say(conv, out, "resumed", message("resumed", lang))
            out.action = "closed"
            out.flags.append("closed")
            return out

        # 2. media with no text
        if inbound.media and not text:
            return self._say(conv, out, "media", message("media", lang), flags=["media_only"])

        # 3. reply budget
        if conv.replies_sent >= self.config.max_replies:
            if conv.budget_notified:
                out.action = "budget_quiet"
                out.flags.append("budget_exhausted")
                return out
            conv.budget_notified = True
            conv.handoffs += 1
            self._notify(out, Notification("handoff", phone, lang, text, ("budget",), now))
            return self._say(conv, out, "budget", message("budget", lang), flags=["handoff:budget"])

        # 4. hot-lead detection (runs on every message, notifies once)
        hot_first = self._check_hot(conv, out, text, now)

        # 5. small talk
        if rules.is_greeting(text):
            return self._say(conv, out, "greeting", message("greeting", lang))
        if rules.is_thanks(text):
            return self._say(conv, out, "thanks", message("thanks", lang))
        if rules.is_ack(text):
            out.action = "ack"
            return out

        # 6. questions a bot should not answer
        if rules.is_technical(text):
            return self._handoff(conv, out, text, "technical", now, hot_first)
        if rules.is_status(text):
            return self._handoff(conv, out, text, "status", now, hot_first)

        # 7. answer from the knowledge base, or hand off
        result = self.retriever.search(text, lang)
        top = result.top
        feature_q = rules.is_feature_question(text, lang)
        if not top or top.score < self.config.min_score or result.coverage < self.config.min_coverage:
            return self._handoff(conv, out, text, "unknown", now, hot_first)
        if feature_q and result.unknown_terms:
            return self._handoff(conv, out, text, "unverified_feature", now, hot_first)

        cards = tuple(
            CardView(h.card.id, h.card.text_for(lang), h.score)
            for h in result.hits
            if h.score >= 0.5 * top.score
        )
        request = ModelRequest(
            lang=lang,
            question=text,
            cards=cards,
            history=tuple(conv.history(7)[:-1]),
            max_chars=self.config.max_reply_chars,
            company=self.kb.company,
        )
        reply = self._generate(request, out)
        if reply is None:
            return self._handoff(conv, out, text, "model_no_answer", now, hot_first)
        out.sources = [c.id for c in cards]
        if hot_first:
            reply = f"{reply} {message('hot_note', lang)}"
        return self._say(conv, out, "answered", reply)

    # --------------------------------------------------------------- helpers

    def _generate(self, request: ModelRequest, out: Outcome) -> str | None:
        try:
            raw = self.model.generate(request).strip()
        except ModelError:
            out.flags.append("model_error")
            raw = self.fallback.generate(request).strip()
        if not raw or raw == NO_ANSWER:
            return None
        if not is_grounded(raw, request):
            out.flags.append("ungrounded_model_reply")
            raw = self.fallback.generate(request).strip()
        return trim_reply(raw, self.config.max_reply_chars)

    def _check_hot(self, conv: Conversation, out: Outcome, text: str, now: float) -> bool:
        signals = rules.score_hot(text)
        for key, pts in signals.points.items():
            conv.hot_points[key] = max(conv.hot_points.get(key, 0), pts)
        if sum(conv.hot_points.values()) < rules.HOT_THRESHOLD:
            return False
        out.hot = True
        if "hot_lead" not in out.flags:
            out.flags.append("hot_lead")
        if conv.hot_notified:
            return False
        conv.hot_notified = True
        reasons = list(signals.reasons) or [f"earlier:{k}" for k in sorted(conv.hot_points)]
        self._notify(out, Notification("hot_lead", conv.phone, conv.lang, text, tuple(reasons), now))
        return True

    def _handoff(self, conv: Conversation, out: Outcome, text: str, reason: str, now: float, hot_first: bool) -> Outcome:
        conv.handoffs += 1
        flag = f"handoff:{reason}"
        if hot_first:
            # the hot-lead notification already told a human; do not send a second one
            pass
        else:
            self._notify(out, Notification("handoff", conv.phone, conv.lang, text, (reason,), now))
        if hot_first:
            return self._say(conv, out, "hot_ack", message("hot_ack", conv.lang), flags=[flag])
        if conv.handoffs > 1:
            out.action = "handoff_quiet"  # a teammate already has this chat; do not repeat ourselves
            out.flags.append(flag)
            return out
        return self._say(conv, out, "handoff", message("handoff", conv.lang), flags=[flag])

    def _say(self, conv: Conversation, out: Outcome, action: str, reply: str, flags: list[str] | None = None) -> Outcome:
        out.action = action
        out.reply = reply
        out.flags.extend(flags or [])
        conv.replies_sent += 1
        conv.add("bot", reply, self.clock(), self.config.max_turns)
        return out

    def _notify(self, out: Outcome, n: Notification) -> None:
        if not self.notifier:
            return
        try:
            self.notifier.notify(n)
        except Exception:
            out.flags.append("notify_failed")  # a broken sink must never block the reply
