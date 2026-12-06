"""Webhook glue. The payload handling is plain Python; FastAPI is imported
lazily and only if you call ``create_app``.

Expected JSON body: {"id": "m1", "from": "+15550100", "text": "hello", "media": false}
"""

from __future__ import annotations

from typing import Any

from .bot import Bot, Inbound


def handle_payload(bot: Bot, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        inbound = Inbound(
            message_id=str(payload.get("id", "")),
            phone=str(payload["from"]),
            text=str(payload.get("text") or ""),
            media=bool(payload.get("media", False)),
        )
    except KeyError as exc:
        raise ValueError(f"missing field {exc}") from exc
    out = bot.handle(inbound)
    return {"action": out.action, "reply": out.reply, "lang": out.lang, "flags": out.flags, "hot": out.hot}


def create_app(bot: Bot):  # pragma: no cover - needs the optional extra
    try:
        from fastapi import FastAPI, HTTPException
    except ImportError as exc:
        raise RuntimeError("install the extra first: pip install '.[webhook]'") from exc

    app = FastAPI(title="multilingual-chatbot-starter")

    @app.post("/webhook")
    def webhook(payload: dict):
        try:
            return handle_payload(bot, payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/health")
    def health():
        return {"ok": True}

    return app
