from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "event"):
            payload["event"] = getattr(record, "event")
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, separators=(",", ":"), ensure_ascii=False)


def configure_logging(level: int = logging.INFO) -> None:
    """Ensure realtime event logs are emitted as JSON.

    We attach a dedicated handler to the `realtime.events` logger without
    clobbering any existing handlers (important for test log capture).
    """

    event_logger = logging.getLogger("realtime.events")
    event_logger.setLevel(level)
    event_logger.propagate = False

    if any(isinstance(getattr(h, "formatter", None), JsonFormatter) for h in event_logger.handlers):
        return

    handler = logging.StreamHandler()
    handler.setLevel(level)
    handler.setFormatter(JsonFormatter())
    event_logger.addHandler(handler)
