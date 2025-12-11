from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from metadevdroid.core.db import SQLiteDB
from metadevdroid.core.entities import PipelineRun


class PipelineRunRepository:
    def __init__(self, db: SQLiteDB):
        self._db = db

    async def create(self, *, project_id: str, pipeline: str) -> PipelineRun:
        if self._db.conn is None:
            raise RuntimeError("DB not connected")

        now = datetime.now(timezone.utc)
        run = PipelineRun(
            id=str(uuid4()),
            project_id=project_id,
            pipeline=pipeline,
            status="queued",
            created_at=now,
            updated_at=now,
        )

        await self._db.conn.execute(
            """
            INSERT INTO pipeline_runs (id, project_id, pipeline, status, created_at, updated_at, output, error)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run.id,
                run.project_id,
                run.pipeline,
                run.status,
                run.created_at.isoformat(),
                run.updated_at.isoformat(),
                run.output,
                run.error,
            ),
        )
        await self._db.conn.commit()
        return run

    async def get(self, run_id: str) -> PipelineRun | None:
        if self._db.conn is None:
            raise RuntimeError("DB not connected")

        cur = await self._db.conn.execute(
            """
            SELECT id, project_id, pipeline, status, created_at, updated_at, output, error
            FROM pipeline_runs WHERE id = ?
            """,
            (run_id,),
        )
        row = await cur.fetchone()
        return self._row_to_run(row) if row else None

    async def set_status(
        self,
        run_id: str,
        *,
        status: str,
        output: str | None = None,
        error: str | None = None,
    ) -> PipelineRun | None:
        run = await self.get(run_id)
        if run is None:
            return None

        now = datetime.now(timezone.utc)
        run.status = status
        run.updated_at = now
        if output is not None:
            run.output = output
        if error is not None:
            run.error = error

        if self._db.conn is None:
            raise RuntimeError("DB not connected")

        await self._db.conn.execute(
            "UPDATE pipeline_runs SET status = ?, updated_at = ?, output = ?, error = ? WHERE id = ?",
            (
                run.status,
                run.updated_at.isoformat(),
                run.output,
                run.error,
                run.id,
            ),
        )
        await self._db.conn.commit()
        return run

    @staticmethod
    def _row_to_run(row) -> PipelineRun:
        return PipelineRun(
            id=row["id"],
            project_id=row["project_id"],
            pipeline=row["pipeline"],
            status=row["status"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            output=row["output"],
            error=row["error"],
        )
