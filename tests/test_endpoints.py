import asyncio

import pytest
from httpx import ASGITransport, AsyncClient

from app.agents.asset_artist import AssetArtistAgent
from app.deps import get_notifier, get_orchestrator, get_task_store
from app.diffusion import DiffusionClient
from app.llm import LLMClient
from app.main import create_app
from app.notifier import Notifier
from app.orchestrator import Orchestrator
from app.shared_memory import SharedMemory
from app.storage import InMemoryObjectStorage
from app.tasks import TaskStore


class FakeLLM(LLMClient):
    async def complete(self, *, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        return '{"taskId":"x","assets":[{"assetId":"app-icon","type":"icon","usageContext":"App icon","generationPrompt":"A minimal icon","description":"desc","generationParams":{"style":"flat","aspectRatio":"1:1","sizePx":512}}],"warnings":[]}'


class FakeDiffusion(DiffusionClient):
    async def render_png(self, *, prompt: str, size_px: int = 512) -> bytes:
        return b"png-bytes"


@pytest.mark.asyncio
async def test_run_and_get_task() -> None:
    app = create_app()

    shared_memory = SharedMemory()
    storage = InMemoryObjectStorage()
    notifier = Notifier()
    task_store = TaskStore()

    orch = Orchestrator()
    orch.register(
        AssetArtistAgent(
            llm=FakeLLM(),
            diffusion=FakeDiffusion(),
            storage=storage,
            shared_memory=shared_memory,
            notifier=notifier,
        )
    )

    app.dependency_overrides[get_task_store] = lambda: task_store
    app.dependency_overrides[get_orchestrator] = lambda: orch
    app.dependency_overrides[get_notifier] = lambda: notifier

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/agents/asset-artist/run",
            json={
                "projectBrief": "brief",
                "brandKeywords": ["modern"],
                "platformTargets": ["web"],
                "renderBinaries": True,
            },
        )
        assert resp.status_code == 200
        task_id = resp.json()["taskId"]

        # allow background task to progress
        for _ in range(50):
            r = await client.get(f"/agents/asset-artist/{task_id}")
            assert r.status_code == 200
            body = r.json()
            if body["status"] == "succeeded":
                assert body["manifest"]["taskId"] == task_id
                assert body["manifest"]["assets"][0]["cdnUri"]
                break
            await asyncio.sleep(0.01)
        else:
            raise AssertionError("task did not complete")


@pytest.mark.asyncio
async def test_get_unknown_task_has_harmonized_error() -> None:
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.get("/agents/asset-artist/does-not-exist")
        assert r.status_code == 404
        body = r.json()
        assert body["error"]["code"] == "not_found"
