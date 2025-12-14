from __future__ import annotations

import logging

from fastapi import Depends

from app.agents.asset_artist import AssetArtistAgent
from app.diffusion import DiffusionClient
from app.llm import LLMClient
from app.notifier import Notifier
from app.orchestrator import Orchestrator
from app.shared_memory import SharedMemory
from app.storage import InMemoryObjectStorage, ObjectStorage
from app.tasks import TaskStore

logger = logging.getLogger(__name__)


class UnconfiguredLLMClient(LLMClient):
    async def complete(self, *, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        raise RuntimeError("LLM backend not configured")

    async def health(self) -> bool:
        return False


class UnconfiguredDiffusionClient(DiffusionClient):
    async def render_png(self, *, prompt: str, size_px: int = 512) -> bytes:
        raise RuntimeError("Diffusion backend not configured")

    async def health(self) -> bool:
        return False


_shared_memory = SharedMemory()
_task_store = TaskStore()
_notifier = Notifier()
_storage: ObjectStorage = InMemoryObjectStorage()
_llm: LLMClient = UnconfiguredLLMClient()
_diffusion: DiffusionClient | None = None
_orchestrator: Orchestrator | None = None


def get_shared_memory() -> SharedMemory:
    return _shared_memory


def get_task_store() -> TaskStore:
    return _task_store


def get_notifier() -> Notifier:
    return _notifier


def get_storage() -> ObjectStorage:
    return _storage


def get_llm() -> LLMClient:
    return _llm


def get_diffusion() -> DiffusionClient | None:
    return _diffusion


def get_orchestrator(
    shared_memory: SharedMemory = Depends(get_shared_memory),
    storage: ObjectStorage = Depends(get_storage),
    llm: LLMClient = Depends(get_llm),
    diffusion: DiffusionClient | None = Depends(get_diffusion),
    notifier: Notifier = Depends(get_notifier),
) -> Orchestrator:
    global _orchestrator
    if _orchestrator is None:
        orch = Orchestrator()
        orch.register(
            AssetArtistAgent(
                llm=llm,
                diffusion=diffusion,
                storage=storage,
                shared_memory=shared_memory,
                notifier=notifier,
            )
        )
        _orchestrator = orch
    return _orchestrator
