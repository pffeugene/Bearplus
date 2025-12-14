from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from typing import Any


def subscribe_events(
    *,
    base_url: str,
    token: str,
    since: int = 0,
    on_event: Callable[[dict[str, Any]], None] | None = None,
    poll_interval_s: float = 0.5,
) -> Iterator[dict[str, Any]]:
    """Best-effort subscription helper for Streamlit.

    Tries a websocket stream first (if `websockets` is installed). If that fails,
    falls back to REST polling (`GET /api/events?since=...`).

    This is intentionally dependency-light; Streamlit apps can run this in a
    background thread.
    """

    try:
        import asyncio
        import queue
        import threading

        import websockets  # type: ignore

        ws_url = base_url.rstrip("/").replace("http://", "ws://").replace("https://", "wss://")
        ws_url = f"{ws_url}/ws/events?{urllib.parse.urlencode({'token': token, 'since': since})}"

        q: queue.Queue[dict[str, Any]] = queue.Queue()
        stop = threading.Event()

        def _runner() -> None:
            async def _main() -> None:
                async with websockets.connect(ws_url) as ws:  # pragma: no cover
                    while not stop.is_set():
                        raw = await ws.recv()
                        payload = json.loads(raw)
                        q.put(payload)

            try:
                asyncio.run(_main())
            except Exception:
                return

        t = threading.Thread(target=_runner, daemon=True)
        t.start()

        while True:
            try:
                event = q.get(timeout=poll_interval_s)
            except queue.Empty:
                if not t.is_alive():
                    break
                continue

            if on_event:
                on_event(event)
            yield event

    except Exception:
        # Anything websocket-related (import/connect/runtime) falls back to REST polling.
        pass

    latest = since
    while True:
        payload = _rest_events(base_url=base_url, token=token, since=latest)
        for event in payload.get("events", []):
            latest = max(latest, int(event.get("seq", latest)))
            if on_event:
                on_event(event)
            yield event
        time.sleep(poll_interval_s)


def _rest_events(*, base_url: str, token: str, since: int) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}/api/events?{urllib.parse.urlencode({'since': since})}"
    req = urllib.request.Request(url)
    req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:  # pragma: no cover
        raise RuntimeError(f"REST fallback failed: {e.code}")
