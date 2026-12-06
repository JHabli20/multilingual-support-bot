"""Notification sinks: where a human hears about hot leads and handoffs."""

from __future__ import annotations

import json
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Protocol, TextIO

from .transport import BytesTransport, JsonTransport, urllib_post_bytes, urllib_post_json


@dataclass(frozen=True)
class Notification:
    kind: str  # "hot_lead" or "handoff"
    phone: str
    lang: str
    message: str  # the customer's message that triggered it
    reasons: tuple[str, ...] = ()
    ts: float = field(default_factory=time.time)

    def title(self) -> str:
        return {"hot_lead": "HOT lead", "handoff": "Needs a human"}.get(self.kind, self.kind)

    def summary(self) -> str:
        why = ", ".join(self.reasons) if self.reasons else "no detail"
        return f"{self.title()} from {self.phone} ({self.lang}): {why}"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["reasons"] = list(self.reasons)
        return d


class Notifier(Protocol):
    def notify(self, n: Notification) -> None: ...


class StdoutNotifier:
    def __init__(self, stream: TextIO | None = None, prefix: str = "NOTIFY") -> None:
        self._stream = stream
        self._prefix = prefix

    def notify(self, n: Notification) -> None:
        print(f"{self._prefix} {n.summary()}", file=self._stream or sys.stdout)


class FileNotifier:
    """Appends one JSON object per line."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    def notify(self, n: Notification) -> None:
        with self._path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(n.to_dict(), ensure_ascii=False) + "\n")


class WebhookNotifier:
    """POSTs the notification as JSON to any URL you own."""

    def __init__(self, url: str, headers: dict[str, str] | None = None, post: JsonTransport = urllib_post_json) -> None:
        self._url = url
        self._headers = dict(headers or {})
        self._post = post

    def notify(self, n: Notification) -> None:
        self._post(self._url, self._headers, n.to_dict())


class NtfyNotifier:
    """ntfy-style sink: POST the text body to <base_url>/<topic>, with Title,
    Priority and Tags headers. Works with any server that speaks that protocol."""

    def __init__(self, base_url: str, topic: str, post: BytesTransport = urllib_post_bytes) -> None:
        self._url = base_url.rstrip("/") + "/" + topic.strip("/")
        self._post = post

    def notify(self, n: Notification) -> None:
        headers = {
            "Title": n.title(),
            "Priority": "high" if n.kind == "hot_lead" else "default",
            "Tags": "fire" if n.kind == "hot_lead" else "speech_balloon",
        }
        body = f"{n.summary()}\n\n{n.message}".encode("utf-8")
        self._post(self._url, headers, body)


class MemoryNotifier:
    """Keeps notifications in a list. Handy for tests."""

    def __init__(self) -> None:
        self.items: list[Notification] = []

    def notify(self, n: Notification) -> None:
        self.items.append(n)


class MultiNotifier:
    """Fans out to several sinks; one failing sink does not stop the others."""

    def __init__(self, *sinks: Notifier) -> None:
        self._sinks = sinks
        self.errors: list[str] = []

    def notify(self, n: Notification) -> None:
        for sink in self._sinks:
            try:
                sink.notify(n)
            except Exception as exc:
                self.errors.append(f"{type(sink).__name__}: {type(exc).__name__}")
