from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SharedMemoryConfig:
    sqlite_path: str

    @staticmethod
    def from_env() -> "SharedMemoryConfig":
        sqlite_path = (
            os.environ.get("METADEVDROID_SHARED_MEMORY_SQLITE_PATH")
            or os.environ.get("METADROID_SHARED_MEMORY_SQLITE_PATH")
            or "/tmp/metadevdroid_shared.sqlite"
        )
        return SharedMemoryConfig(sqlite_path=sqlite_path)


class SQLiteBackedStore:
    def __init__(self, sqlite_path: str) -> None:
        self.sqlite_path = sqlite_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.sqlite_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_outputs (
                  run_id TEXT NOT NULL,
                  agent_name TEXT NOT NULL,
                  output_json TEXT NOT NULL,
                  artifacts_json TEXT NOT NULL,
                  created_at REAL NOT NULL,
                  PRIMARY KEY (run_id, agent_name)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS release_plans (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  run_id TEXT NOT NULL,
                  plan_json TEXT NOT NULL,
                  created_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sops (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  text TEXT NOT NULL,
                  metadata_json TEXT NOT NULL,
                  created_at REAL NOT NULL,
                  UNIQUE(name)
                )
                """
            )

    def upsert_agent_output(
        self, run_id: str, agent_name: str, output: dict[str, Any], artifacts: dict[str, Any]
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_outputs (run_id, agent_name, output_json, artifacts_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(run_id, agent_name)
                DO UPDATE SET output_json=excluded.output_json,
                              artifacts_json=excluded.artifacts_json,
                              created_at=excluded.created_at
                """,
                (
                    run_id,
                    agent_name,
                    json.dumps(output, sort_keys=True),
                    json.dumps(artifacts, sort_keys=True),
                    time.time(),
                ),
            )

    def get_agent_output(self, run_id: str, agent_name: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT output_json, artifacts_json, created_at FROM agent_outputs WHERE run_id=? AND agent_name=?",
                (run_id, agent_name),
            )
            row = cur.fetchone()
            if not row:
                return None
            output_json, artifacts_json, created_at = row
            return {
                "run_id": run_id,
                "agent_name": agent_name,
                "output": json.loads(output_json),
                "artifacts": json.loads(artifacts_json),
                "created_at": created_at,
            }

    def insert_release_plan(self, run_id: str, plan: dict[str, Any]) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO release_plans (run_id, plan_json, created_at) VALUES (?, ?, ?)",
                (run_id, json.dumps(plan, sort_keys=True), time.time()),
            )
            return int(cur.lastrowid)

    def list_release_plans(self, run_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT id, plan_json, created_at FROM release_plans WHERE run_id=? ORDER BY id ASC",
                (run_id,),
            )
            rows = cur.fetchall()
        plans: list[dict[str, Any]] = []
        for plan_id, plan_json, created_at in rows:
            plans.append(
                {
                    "id": plan_id,
                    "run_id": run_id,
                    "plan": json.loads(plan_json),
                    "created_at": created_at,
                }
            )
        return plans

    def upsert_sop(self, name: str, text: str, metadata: dict[str, Any] | None = None) -> None:
        metadata = metadata or {}
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sops (name, text, metadata_json, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(name)
                DO UPDATE SET text=excluded.text,
                              metadata_json=excluded.metadata_json,
                              created_at=excluded.created_at
                """,
                (name, text, json.dumps(metadata, sort_keys=True), time.time()),
            )

    def list_sops(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.execute("SELECT name, text, metadata_json, created_at FROM sops ORDER BY name ASC")
            rows = cur.fetchall()
        out: list[dict[str, Any]] = []
        for name, text, metadata_json, created_at in rows:
            out.append(
                {
                    "name": name,
                    "text": text,
                    "metadata": json.loads(metadata_json),
                    "created_at": created_at,
                }
            )
        return out


class SOPEmbeddingStore:
    def __init__(self, sqlite_store: SQLiteBackedStore) -> None:
        self._sqlite = sqlite_store
        self._collection = None

        persist_dir = (
            os.environ.get("METADEVDROID_CHROMA_PERSIST_DIR")
            or os.environ.get("CHROMA_PERSIST_DIR")
        )
        if persist_dir:
            try:
                import chromadb  # type: ignore

                collection_name = os.environ.get(
                    "METADEVDROID_CHROMA_COLLECTION", "metadevdroid_sops"
                )
                client = chromadb.PersistentClient(path=persist_dir)
                self._collection = client.get_or_create_collection(collection_name)
            except Exception:
                self._collection = None

    def upsert_sop(self, name: str, text: str, metadata: dict[str, Any] | None = None) -> None:
        metadata = metadata or {}
        if self._collection is not None:
            self._collection.upsert(ids=[name], documents=[text], metadatas=[metadata])
            return
        self._sqlite.upsert_sop(name=name, text=text, metadata=metadata)

    def list_sops(self) -> list[dict[str, Any]]:
        if self._collection is not None:
            res = self._collection.get(include=["documents", "metadatas"])
            ids = res.get("ids") or []
            docs = res.get("documents") or []
            metas = res.get("metadatas") or []
            out: list[dict[str, Any]] = []
            for i, doc, meta in zip(ids, docs, metas):
                out.append({"name": i, "text": doc, "metadata": meta or {}, "created_at": None})
            return out
        return self._sqlite.list_sops()


class PipelineTriggerStore:
    def __init__(self) -> None:
        self._redis = None
        redis_url = os.environ.get("REDIS_URL")
        if redis_url:
            try:
                import redis  # type: ignore

                self._redis = redis.Redis.from_url(redis_url)
            except Exception:
                self._redis = None

        self._lock = threading.Lock()
        self._memory: dict[str, dict[str, Any]] = {}

    def set_trigger(self, key: str, value: dict[str, Any], ttl_seconds: int | None = None) -> None:
        if self._redis is not None:
            payload = json.dumps(value, sort_keys=True)
            self._redis.set(name=key, value=payload, ex=ttl_seconds)
            return

        with self._lock:
            self._memory[key] = {
                "value": value,
                "expires_at": (time.time() + ttl_seconds) if ttl_seconds else None,
            }

    def get_trigger(self, key: str) -> dict[str, Any] | None:
        if self._redis is not None:
            raw = self._redis.get(key)
            if raw is None:
                return None
            return json.loads(raw)

        with self._lock:
            entry = self._memory.get(key)
            if not entry:
                return None
            expires_at = entry.get("expires_at")
            if expires_at and time.time() > expires_at:
                del self._memory[key]
                return None
            return entry["value"]


class SharedMemory:
    def __init__(self, config: SharedMemoryConfig | None = None) -> None:
        self.config = config or SharedMemoryConfig.from_env()
        self.sqlite = SQLiteBackedStore(self.config.sqlite_path)
        self.sop_embeddings = SOPEmbeddingStore(self.sqlite)
        self.triggers = PipelineTriggerStore()

    @classmethod
    def from_env(cls) -> "SharedMemory":
        return cls(SharedMemoryConfig.from_env())

    def write_agent_output(
        self, run_id: str, agent_name: str, output: dict[str, Any], artifacts: dict[str, Any] | None = None
    ) -> None:
        self.sqlite.upsert_agent_output(run_id, agent_name, output, artifacts or {})

    def read_agent_output(self, run_id: str, agent_name: str) -> dict[str, Any] | None:
        return self.sqlite.get_agent_output(run_id, agent_name)

    def write_release_plan(self, run_id: str, plan: dict[str, Any]) -> int:
        return self.sqlite.insert_release_plan(run_id, plan)

    def list_release_plans(self, run_id: str) -> list[dict[str, Any]]:
        return self.sqlite.list_release_plans(run_id)

    def upsert_sop(self, name: str, text: str, metadata: dict[str, Any] | None = None) -> None:
        self.sop_embeddings.upsert_sop(name=name, text=text, metadata=metadata)

    def list_sops(self) -> list[dict[str, Any]]:
        return self.sop_embeddings.list_sops()
