from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pytest
from httpx import ASGITransport, AsyncClient

from metadevdroid.agents.architect import ArchitectAgent
from metadevdroid.orchestrator import Orchestrator
from metadevdroid.shared_memory import MEMORY_KEYS, SharedMemory
from metadevdroid.storage.cache import InMemoryCache
from metadevdroid.storage.services import RuntimeServices
from metadevdroid.storage.sqlite_store import SqliteArtifactStore
from metadevdroid.storage.vector_store import SqliteVectorStore


_BLUEPRINT = """# Architecture Blueprint

## System Topology
- API service
- Worker service

## Stack Choices
- Python / FastAPI

## Project Structure
- src/

## API Schemas
- POST /items

## Components
- api: handles HTTP
- worker: async jobs
- db: persistence
"""


@dataclass
class FakeOllama:
    response: str
    last_prompt: Optional[str] = None

    async def generate(self, prompt: str) -> str:
        self.last_prompt = prompt
        return self.response


def _services(tmp_path: Path, llm: FakeOllama) -> RuntimeServices:
    db_path = tmp_path / "artifacts.sqlite3"
    return RuntimeServices(
        artifact_store=SqliteArtifactStore(db_path=db_path),
        vector_store=SqliteVectorStore(db_path=db_path),
        cache=InMemoryCache(),
        llm=llm,
    )


def test_prompt_assembly_includes_market_outputs() -> None:
    agent = ArchitectAgent()
    prompt = agent._build_prompt(market_outputs="B2B invoicing SaaS")
    assert "B2B invoicing SaaS" in prompt
    assert "## System Topology" in prompt
    assert "## API Schemas" in prompt


def test_orchestrator_includes_architect_upstream_dependency(tmp_path: Path) -> None:
    services = _services(tmp_path, FakeOllama(response=_BLUEPRINT))
    orchestrator = Orchestrator.default(services=services)
    assert orchestrator.specs["architect"].depends_on == ("market",)
    assert orchestrator.specs["architect"].concurrency_hint is not None


@pytest.mark.asyncio
async def test_run_persists_artifacts_vectors_and_cache(tmp_path: Path) -> None:
    fake_llm = FakeOllama(response=_BLUEPRINT)
    services = _services(tmp_path, fake_llm)
    orchestrator = Orchestrator.default(services=services)

    memory = SharedMemory()
    memory.set(MEMORY_KEYS.market_outputs, "Target customers are SMBs")

    out = await orchestrator.run(run_id="run-1", memory=memory, targets=["architect"])
    payload = out["architect"]

    assert fake_llm.last_prompt is not None
    assert "Target customers are SMBs" in fake_llm.last_prompt

    blueprint_ref = payload["blueprint_ref"]
    artifact = services.artifact_store.load(blueprint_ref)
    assert artifact["kind"] == "architecture_blueprint_markdown"
    assert artifact["content"] == _BLUEPRINT

    vectors = payload["component_vectors"]
    assert vectors["collection"].startswith("sqlite-chroma://architect_components:run-1")
    assert set(vectors["ids"]) == {"run-1:api", "run-1:worker", "run-1:db"}

    # Verify rows exist in sqlite vector store.
    db_path = tmp_path / "artifacts.sqlite3"
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id, text FROM chroma_vectors WHERE collection=? ORDER BY id",
            ("architect_components:run-1",),
        ).fetchall()
    assert [r[0] for r in rows] == ["run-1:api", "run-1:db", "run-1:worker"]

    quickref_key = payload["quickref_key"]
    quickref = services.cache.get(quickref_key)
    assert quickref is not None
    assert quickref.startswith("# Architecture Blueprint")

    assert memory.get(MEMORY_KEYS.architect_prompt)
    assert memory.get(MEMORY_KEYS.architect_blueprint_ref) == blueprint_ref


@pytest.mark.asyncio
async def test_api_serialization_returns_references(tmp_path: Path) -> None:
    from metadevdroid.api.app import app, get_services

    fake_llm = FakeOllama(response=_BLUEPRINT)
    services = _services(tmp_path, fake_llm)

    app.dependency_overrides[get_services] = lambda: services

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/agents/architect/design",
            json={"run_id": "run-api", "market_outputs": "We need a mobile app backend"},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["run_id"] == "run-api"
    assert body["blueprint_ref"].startswith("sqlite://artifacts/")
    assert body["component_vectors"]["collection"].startswith("sqlite-chroma://architect_components:run-api")
    assert isinstance(body["component_vectors"]["ids"], list)
    assert body["quickref_key"] == "architect:quickref:run-api"

    app.dependency_overrides.clear()
