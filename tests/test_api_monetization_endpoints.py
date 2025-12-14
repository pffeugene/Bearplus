from __future__ import annotations

import asyncio

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import build_app


@pytest.mark.asyncio
async def test_post_run_and_get_result() -> None:
    app = build_app()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/agents/monetization/run",
            json={
                "product_type": "saas",
                "currency": "USD",
                "regions": ["US"],
                "usage_metrics": {"mau": 5000, "paid_conversion_rate": 0.03, "churn_rate_monthly": 0.03},
            },
        )
        assert resp.status_code == 202
        task_id = resp.json()["taskId"]

        for _ in range(50):
            poll = await client.get(f"/agents/monetization/{task_id}")
            assert poll.status_code == 200
            body = poll.json()
            if body["status"] == "succeeded":
                assert "result" in body
                assert body["result"]["tiered_pricing_table"], "should return pricing tiers"
                return
            await asyncio.sleep(0.01)

        raise AssertionError("task did not finish in time")


@pytest.mark.asyncio
async def test_get_unknown_task_returns_consistent_error_payload() -> None:
    app = build_app()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/agents/monetization/not-a-real-task")
        assert resp.status_code == 404
        payload = resp.json()
        assert payload["error"]["code"] == "TASK_NOT_FOUND"
