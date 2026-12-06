import io
import json

from chatbot_starter import (FileNotifier, MemoryNotifier, MultiNotifier, Notification, NtfyNotifier,
                             StdoutNotifier, WebhookNotifier)

N = Notification("hot_lead", "+15550100001", "en", "60 creators, ready to pay", ("seats:60", "ready_to_pay"), 1.0)


def test_stdout_notifier_prints_one_line():
    buf = io.StringIO()
    StdoutNotifier(buf).notify(N)
    assert buf.getvalue() == "NOTIFY HOT lead from +15550100001 (en): seats:60, ready_to_pay\n"


def test_file_notifier_appends_json_lines(tmp_path):
    path = tmp_path / "n.jsonl"
    sink = FileNotifier(path)
    sink.notify(N)
    sink.notify(Notification("handoff", "+15550100002", "ar", "مرحبا", ("status",), 2.0))
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [r["kind"] for r in rows] == ["hot_lead", "handoff"]
    assert rows[1]["message"] == "مرحبا" and rows[0]["reasons"] == ["seats:60", "ready_to_pay"]


def test_webhook_notifier_posts_json_through_the_transport():
    calls = []
    WebhookNotifier("https://hooks.example.com/in", {"X-Token": "t"}, post=lambda u, h, p: calls.append((u, h, p))).notify(N)
    url, headers, payload = calls[0]
    assert url == "https://hooks.example.com/in" and headers == {"X-Token": "t"}
    assert payload["kind"] == "hot_lead" and payload["phone"] == "+15550100001"


def test_ntfy_notifier_posts_text_with_title_priority_and_tags():
    calls = []
    NtfyNotifier("https://ntfy.example.com/", "/leads/", post=lambda u, h, b: calls.append((u, h, b)) or 200).notify(N)
    url, headers, body = calls[0]
    assert url == "https://ntfy.example.com/leads"
    assert headers == {"Title": "HOT lead", "Priority": "high", "Tags": "fire"}
    assert b"60 creators, ready to pay" in body


def test_ntfy_handoff_uses_default_priority():
    calls = []
    NtfyNotifier("https://ntfy.example.com", "leads", post=lambda u, h, b: calls.append(h) or 200).notify(
        Notification("handoff", "+1", "en", "x", ("status",)))
    assert calls[0]["Priority"] == "default"


def test_multi_notifier_survives_one_broken_sink():
    mem = MemoryNotifier()

    class Broken:
        def notify(self, n):
            raise OSError("down")

    multi = MultiNotifier(Broken(), mem)
    multi.notify(N)
    assert mem.items == [N] and multi.errors == ["Broken: OSError"]
