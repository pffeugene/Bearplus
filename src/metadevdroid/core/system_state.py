from __future__ import annotations

import asyncio
import logging

from metadevdroid.api.settings import Settings
from metadevdroid.core.agent_registry import AgentRegistry
from metadevdroid.core.db import SQLiteDB
from metadevdroid.core.memory import MemoryLayer
from metadevdroid.core.orchestrator import Orchestrator
from metadevdroid.core.pipelines import PipelineRunner
from metadevdroid.core.repositories.pipeline_runs import PipelineRunRepository
from metadevdroid.core.repositories.projects import ProjectRepository

logger = logging.getLogger(__name__)


class SystemState:
    def __init__(self, *, settings: Settings) -> None:
        self.settings = settings

        self.db = SQLiteDB(path=settings.database_path)

        self.orchestrator = Orchestrator()
        self.memory = MemoryLayer(
            redis_url=settings.redis_url,
            chroma_url=str(settings.chroma_url),
            ollama_url=str(settings.ollama_url),
        )
        self.agent_registry = AgentRegistry()

        self.projects = ProjectRepository(self.db)
        self.pipeline_runs = PipelineRunRepository(self.db)
        self.pipeline_runner = PipelineRunner(self.pipeline_runs)

        self._tasks: set[asyncio.Task] = set()

    async def startup(self) -> None:
        await self.db.connect()
        await self.db.init_schema()

        await asyncio.gather(
            self.orchestrator.start(),
            self.memory.start(),
            self.agent_registry.start(),
        )

    async def shutdown(self) -> None:
        for task in list(self._tasks):
            task.cancel()

        await asyncio.gather(
            self.orchestrator.stop(),
            self.memory.stop(),
            self.agent_registry.stop(),
            return_exceptions=True,
        )

        await self.db.close()

    def track_task(self, task: asyncio.Task) -> None:
        self._tasks.add(task)

        def _done(t: asyncio.Task) -> None:
            self._tasks.discard(t)
            try:
                _ = t.result()
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("Background task failed")

        task.add_done_callback(_done)
