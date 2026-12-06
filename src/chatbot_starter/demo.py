"""Offline demo: replay WhatsApp-style conversations through the bot.

    python -m chatbot_starter.demo                 # replay examples/conversations/*.json
    python -m chatbot_starter.demo --serve         # start the webhook (needs the webhook extra)

No network is used in replay mode.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .bot import Bot, BotConfig, Inbound, ListSender
from .models import HTTPModel, ModelConfigError, TemplateModel
from .notifier import FileNotifier, MultiNotifier, StdoutNotifier

DEFAULT_DIR = Path(__file__).resolve().parents[2] / "examples" / "conversations"


class FakeClock:
    """Deterministic clock so demo output is the same on every run."""

    def __init__(self) -> None:
        self.now = 1_700_000_000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def replay(directory: Path, notify_file: Path | None = None) -> dict[str, int]:
    if not directory.is_dir() and (Path.cwd() / "examples" / "conversations").is_dir():
        directory = Path.cwd() / "examples" / "conversations"
    files = sorted(directory.glob("*.json"))
    if not files:
        raise SystemExit(f"no conversation files in {directory}; pass --dir <folder>")
    clock = FakeClock()
    sender = ListSender()
    sinks = [StdoutNotifier(prefix="  [notify]")]
    if notify_file:
        sinks.append(FileNotifier(notify_file))
    bot = Bot(notifier=MultiNotifier(*sinks), sender=sender, model=TemplateModel(), clock=clock,
              config=BotConfig(max_replies=12))
    totals = {"inbound": 0, "replies_sent": 0, "duplicates_dropped": 0, "hot_leads": 0, "handoffs": 0}

    for path in files:
        convo = json.loads(path.read_text(encoding="utf-8"))
        print(f"=== {convo['title']} ({convo['phone']}) ===")
        for msg in convo["messages"]:
            clock.advance(msg.get("delay", 30))
            inbound = Inbound(msg["id"], convo["phone"], msg.get("text", ""), bool(msg.get("media", False)))
            shown = inbound.text or "[media message]"
            print(f"customer> {shown}")
            out = bot.handle(inbound)
            totals["inbound"] += 1
            if out.action == "duplicate":
                totals["duplicates_dropped"] += 1
            if out.reply:
                print(f"bot     > {out.reply}")
            else:
                print("bot     > (no reply)")
            tags = [out.action, out.lang] + [f for f in out.flags if f != out.action]
            if out.sources:
                tags.append("cards=" + "+".join(out.sources))
            print(f"          [{', '.join(tags)}]")
        print()

    totals["replies_sent"] = len(sender.sent)
    totals["hot_leads"] = sum(1 for c in bot.store.all() if c.hot_notified)
    totals["handoffs"] = sum(1 for c in bot.store.all() if c.handed_off)
    print("--- summary ---")
    print(f"inbound messages:    {totals['inbound']}")
    print(f"replies sent:        {totals['replies_sent']}")
    print(f"duplicates dropped:  {totals['duplicates_dropped']}")
    print(f"hot leads flagged:   {totals['hot_leads']}")
    print(f"chats handed off:    {totals['handoffs']}")
    return totals


def serve(port: int) -> None:  # pragma: no cover - needs the optional extra
    try:
        import uvicorn
    except ImportError:
        raise SystemExit("install the extra first: pip install '.[webhook]'")
    from .webhook import create_app

    try:
        model = HTTPModel.from_env()
        print("model: HTTPModel from environment")
    except ModelConfigError:
        model = TemplateModel()
        print("model: TemplateModel (set CHATBOT_MODEL_* to use an HTTP model)")
    bot = Bot(model=model, notifier=StdoutNotifier(), sender=None)
    uvicorn.run(create_app(bot), host="127.0.0.1", port=port)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m chatbot_starter.demo", description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR, help="folder with conversation JSON files")
    parser.add_argument("--notify-file", type=Path, default=None, help="also append notifications to this JSONL file")
    parser.add_argument("--serve", action="store_true", help="run the FastAPI webhook instead of replaying")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    if args.serve:
        serve(args.port)
    else:
        replay(args.dir, args.notify_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
