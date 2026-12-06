"""Tiny HTTP helpers on urllib. Every network call in the package goes through
a transport callable, so tests (and your own code) can swap it out."""

from __future__ import annotations

import json
import urllib.request
from typing import Callable, Mapping

# post_json(url, headers, payload) -> parsed JSON response
JsonTransport = Callable[[str, Mapping[str, str], dict], dict]
# post_bytes(url, headers, body) -> HTTP status code
BytesTransport = Callable[[str, Mapping[str, str], bytes], int]


class TransportError(RuntimeError):
    pass


def _check_scheme(url: str) -> None:
    if not url.startswith(("https://", "http://")):
        raise TransportError("only http and https URLs are allowed")


def urllib_post_json(url: str, headers: Mapping[str, str], payload: dict, timeout: float = 20.0) -> dict:
    _check_scheme(url)
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (scheme checked above)
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # network errors, HTTP errors, bad JSON
        raise TransportError(f"POST {url} failed: {type(exc).__name__}") from exc


def urllib_post_bytes(url: str, headers: Mapping[str, str], body: bytes, timeout: float = 10.0) -> int:
    _check_scheme(url)
    req = urllib.request.Request(url, data=body, method="POST")
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return resp.status
    except Exception as exc:
        raise TransportError(f"POST {url} failed: {type(exc).__name__}") from exc
