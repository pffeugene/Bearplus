from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass
class SqliteArtifactStore:
    db_path: Path

    def __post_init__(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS artifacts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def save_markdown(self, *, run_id: str, kind: str, markdown: str, metadata: Optional[Dict[str, Any]] = None) -> str:
        meta = metadata or {}
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO artifacts (run_id, kind, content, metadata_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (run_id, kind, markdown, json.dumps(meta, sort_keys=True), time.time()),
            )
            artifact_id = cur.lastrowid
        return f"sqlite://artifacts/{artifact_id}"

    def load(self, ref: str) -> Dict[str, Any]:
        if not ref.startswith("sqlite://artifacts/"):
            raise ValueError(f"Unsupported artifact ref: {ref}")
        artifact_id = int(ref.split("/")[-1])
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM artifacts WHERE id=?", (artifact_id,)).fetchone()
            if row is None:
                raise KeyError(f"Artifact not found: {ref}")
            return {
                "id": row["id"],
                "run_id": row["run_id"],
                "kind": row["kind"],
                "content": row["content"],
                "metadata": json.loads(row["metadata_json"]),
                "created_at": row["created_at"],
            }
