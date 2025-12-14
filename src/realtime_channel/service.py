from __future__ import annotations

import json
import logging
from typing import Any

from .bus import EventBus
from .events import BaseEvent
from .metrics import observe_event
from .store import EventStore


class RealtimeService:
    def __init__(self, *, bus: EventBus, store: EventStore) -> None:
        self.bus = bus
        self.store = store
        self._logger = logging.getLogger("realtime.events")

    async def emit(self, event: BaseEvent | dict[str, Any]) -> dict[str, Any]:
        if isinstance(event, BaseEvent):
            payload: dict[str, Any] = event.model_dump(mode="json")
        else:
            payload = dict(event)

        event_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        seq = self.store.append(event_json)
        payload["seq"] = seq

        observe_event(payload)
        self._logger.info("event", extra={"event": payload})

        message = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        await self.bus.publish(message)
        return payload

    def replay_since(self, since_seq: int) -> list[dict[str, Any]]:
        return self.store.list_since(since_seq)

    def latest_seq(self) -> int:
        return self.store.latest_seq()
