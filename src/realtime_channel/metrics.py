from __future__ import annotations

from typing import Any

from prometheus_client import Counter


EVENTS_TOTAL = Counter(
    "realtime_events_total",
    "Total number of realtime events emitted",
    labelnames=("event_type", "agent_id", "state"),
)


def _label_value(v: str | None) -> str:
    return v if v else "-"


def observe_event(payload: dict[str, Any]) -> None:
    event_type = str(payload.get("event_type", "-"))
    agent_id = _label_value(payload.get("agent_id"))

    state = "-"
    if event_type == "agent.status":
        state = str(payload.get("to_status", "-"))
    elif event_type == "agent.log":
        state = str(payload.get("level", "-"))
    elif event_type == "run.completed":
        state = str(payload.get("status", "-"))
    elif event_type.endswith("error"):
        state = "error"

    EVENTS_TOTAL.labels(event_type=event_type, agent_id=agent_id, state=state).inc()
