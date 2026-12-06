import json
from pathlib import Path

import pytest

from chatbot_starter import Bot
from chatbot_starter.demo import DEFAULT_DIR, main, replay
from chatbot_starter.webhook import create_app, handle_payload


def test_example_conversations_exist_and_are_valid_json():
    files = sorted(DEFAULT_DIR.glob("*.json"))
    assert len(files) >= 5
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        assert data["phone"] and data["messages"]


def test_replay_totals_are_stable(capsys, tmp_path):
    notify_file = tmp_path / "notify.jsonl"
    totals = replay(DEFAULT_DIR, notify_file)
    out = capsys.readouterr().out
    assert totals["duplicates_dropped"] == 1
    assert totals["hot_leads"] == 1
    # 21 inbound, minus one duplicate, one message after STOP and one quiet second handoff
    assert totals["inbound"] == 21 and totals["replies_sent"] == 18
    assert totals["handoffs"] == 3
    assert "HOT lead" in out
    kinds = [json.loads(l)["kind"] for l in notify_file.read_text(encoding="utf-8").splitlines()]
    assert kinds.count("hot_lead") == 1 and "handoff" in kinds


def test_replay_never_sends_twice_for_one_message(capsys):
    totals = replay(DEFAULT_DIR)
    capsys.readouterr()
    assert totals["replies_sent"] <= totals["inbound"] - totals["duplicates_dropped"]


def test_main_runs_with_default_arguments(capsys):
    assert main([]) == 0
    assert "--- summary ---" in capsys.readouterr().out


def test_webhook_payload_roundtrip():
    bot = Bot()
    res = handle_payload(bot, {"id": "w1", "from": "+15550100070", "text": "Bonjour, combien coûte l'offre ?"})
    assert res["lang"] == "fr" and res["action"] == "answered" and "essai gratuit" in res["reply"]
    again = handle_payload(bot, {"id": "w1", "from": "+15550100070", "text": "Bonjour, combien coûte l'offre ?"})
    assert again["action"] == "duplicate" and again["reply"] is None


def test_webhook_payload_requires_a_sender():
    with pytest.raises(ValueError):
        handle_payload(Bot(), {"id": "w2", "text": "hi"})


def test_fastapi_app_is_optional():
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    client = TestClient(create_app(Bot()))
    r = client.post("/webhook", json={"id": "w3", "from": "+15550100071", "text": "How much does it cost?"})
    assert r.status_code == 200 and r.json()["action"] == "answered"
    assert client.post("/webhook", json={"id": "w4"}).status_code == 422
