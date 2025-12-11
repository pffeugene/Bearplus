from __future__ import annotations

import asyncio

from metadevdroid.core.repositories.pipeline_runs import PipelineRunRepository


class PipelineRunner:
    def __init__(self, runs: PipelineRunRepository) -> None:
        self._runs = runs

    async def run(self, run_id: str, parameters: dict) -> None:
        await self._runs.set_status(run_id, status="running")

        await asyncio.sleep(1)

        output = f"Mocked pipeline completed. parameters={parameters!r}"
        await self._runs.set_status(run_id, status="succeeded", output=output)
