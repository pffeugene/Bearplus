from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from metadevdroid.core.db import SQLiteDB
from metadevdroid.core.entities import Project


class ProjectRepository:
    def __init__(self, db: SQLiteDB):
        self._db = db

    async def list(self) -> list[Project]:
        if self._db.conn is None:
            raise RuntimeError("DB not connected")

        cur = await self._db.conn.execute(
            "SELECT id, name, description, created_at, updated_at FROM projects ORDER BY created_at DESC"
        )
        rows = await cur.fetchall()
        return [self._row_to_project(r) for r in rows]

    async def get(self, project_id: str) -> Project | None:
        if self._db.conn is None:
            raise RuntimeError("DB not connected")

        cur = await self._db.conn.execute(
            "SELECT id, name, description, created_at, updated_at FROM projects WHERE id = ?",
            (project_id,),
        )
        row = await cur.fetchone()
        return self._row_to_project(row) if row else None

    async def create(self, *, name: str, description: str | None) -> Project:
        if self._db.conn is None:
            raise RuntimeError("DB not connected")

        now = datetime.now(timezone.utc)
        project = Project(
            id=str(uuid4()),
            name=name,
            description=description,
            created_at=now,
            updated_at=now,
        )

        await self._db.conn.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (
                project.id,
                project.name,
                project.description,
                project.created_at.isoformat(),
                project.updated_at.isoformat(),
            ),
        )
        await self._db.conn.commit()
        return project

    async def update(
        self,
        project_id: str,
        *,
        name: str | None,
        description: str | None,
    ) -> Project | None:
        existing = await self.get(project_id)
        if existing is None:
            return None

        updated = existing.model_copy(deep=True)
        if name is not None:
            updated.name = name
        if description is not None:
            updated.description = description
        updated.updated_at = datetime.now(timezone.utc)

        if self._db.conn is None:
            raise RuntimeError("DB not connected")

        await self._db.conn.execute(
            "UPDATE projects SET name = ?, description = ?, updated_at = ? WHERE id = ?",
            (
                updated.name,
                updated.description,
                updated.updated_at.isoformat(),
                updated.id,
            ),
        )
        await self._db.conn.commit()
        return updated

    async def delete(self, project_id: str) -> bool:
        if self._db.conn is None:
            raise RuntimeError("DB not connected")

        cur = await self._db.conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        await self._db.conn.commit()
        return cur.rowcount > 0

    @staticmethod
    def _row_to_project(row) -> Project:
        return Project(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
