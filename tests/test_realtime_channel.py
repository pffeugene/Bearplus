import json
import uuid

import fakeredis
import fakeredis.aioredis
from fastapi.testclient import TestClient

from realtime_channel.bus import RedisEventBus
from realtime_channel.main import create_app
from realtime_channel.store import SharedMemoryEventStore


def test_agent_run_emits_events_over_ws_and_redis_and_metrics_and_logging(capfd):
    server = fakeredis.FakeServer()
    async_redis = fakeredis.aioredis.FakeRedis(server=server)
    sync_redis = fakeredis.FakeRedis(server=server, decode_responses=True)

    bus = RedisEventBus(async_redis, channel="test-events")
    store = SharedMemoryEventStore(name=f"test-events-{uuid.uuid4()}", capacity=200)
    app = create_app(
        bus=bus,
        store=store,
        auth_token="test-token",
        rate_limit_per_minute=10_000,
        unlink_shared_memory_on_shutdown=True,
    )

    client = TestClient(app)

    with client.websocket_connect("/ws/events?token=test-token&since=0") as ws:
        resp = client.post(
            "/api/runs/start?wait=true",
            headers={"Authorization": "Bearer test-token"},
            json={"run_id": "run-1"},
        )
        assert resp.status_code == 200

        events = [ws.receive_json() for _ in range(31)]

    assert events[-1]["event_type"] == "run.completed"
    assert events[-1]["run_id"] == "run-1"

    # Store replay
    replay = client.get(
        "/api/events?since=0",
        headers={"Authorization": "Bearer test-token"},
    ).json()
    assert replay["latest_seq"] >= 31
    assert len(replay["events"]) >= 31

    # Redis history written by the RedisEventBus
    history = sync_redis.lrange("test-events:history", 0, -1)
    assert len(history) >= 31
    first = json.loads(history[0])
    assert first["run_id"] == "run-1"

    # Prometheus metrics
    metrics = client.get("/metrics").text
    assert "realtime_events_total" in metrics
    assert 'event_type="agent.status"' in metrics

    # JSON logging
    _, err = capfd.readouterr()
    log_lines = [line for line in err.splitlines() if line.strip()]
    parsed = [json.loads(line) for line in log_lines if line.startswith("{")]
    assert any(rec.get("event", {}).get("run_id") == "run-1" for rec in parsed)
