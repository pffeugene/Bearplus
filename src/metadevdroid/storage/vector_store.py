from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import List, Protocol, Sequence


class VectorStore(Protocol):
    def upsert_texts(
        self,
        *,
        collection: str,
        ids: Sequence[str],
        texts: Sequence[str],
        embeddings: Sequence[Sequence[float]],
    ) -> None:  # pragma: no cover
        ...

    def get_collection_ref(self, collection: str) -> str:  # pragma: no cover
        ...


def deterministic_embedding(text: str, *, dims: int = 12) -> List[float]:
    digest = sha256(text.encode("utf-8")).digest()
    return [((digest[i] / 255.0) * 2.0 - 1.0) for i in range(dims)]


@dataclass
class SqliteVectorStore:
    db_path: Path

    def __post_init__(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chroma_vectors (
                    collection TEXT NOT NULL,
                    id TEXT NOT NULL,
                    text TEXT NOT NULL,
                    embedding_json TEXT NOT NULL,
                    PRIMARY KEY (collection, id)
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def upsert_texts(
        self,
        *,
        collection: str,
        ids: Sequence[str],
        texts: Sequence[str],
        embeddings: Sequence[Sequence[float]],
    ) -> None:
        if not (len(ids) == len(texts) == len(embeddings)):
            raise ValueError("ids/texts/embeddings length mismatch")
        with self._connect() as conn:
            for i, t, e in zip(ids, texts, embeddings, strict=True):
                conn.execute(
                    "INSERT OR REPLACE INTO chroma_vectors (collection, id, text, embedding_json) VALUES (?, ?, ?, ?)",
                    (collection, i, t, json.dumps(list(e))),
                )

    def get_collection_ref(self, collection: str) -> str:
        return f"sqlite-chroma://{collection}"


@dataclass
class ChromaVectorStore:
    persist_dir: Path

    def __post_init__(self) -> None:
        try:
            import chromadb  # type: ignore
        except Exception as e:  # pragma: no cover
            raise RuntimeError("chromadb package is required for ChromaVectorStore") from e

        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(self.persist_dir))

    def upsert_texts(
        self,
        *,
        collection: str,
        ids: Sequence[str],
        texts: Sequence[str],
        embeddings: Sequence[Sequence[float]],
    ) -> None:
        col = self._client.get_or_create_collection(collection)
        col.upsert(ids=list(ids), documents=list(texts), embeddings=[list(e) for e in embeddings])

    def get_collection_ref(self, collection: str) -> str:
        return f"chroma://{collection}"


def default_vector_store(*, db_path: Path) -> VectorStore:
    chroma_dir = os.getenv("METADEVDROID_CHROMA_DIR")
    if chroma_dir:
        try:
            return ChromaVectorStore(persist_dir=Path(chroma_dir))
        except Exception:
            return SqliteVectorStore(db_path=db_path)
    return SqliteVectorStore(db_path=db_path)
