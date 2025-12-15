from __future__ import annotations

from dataclasses import dataclass

from metadevdroid.storage.sqlite_store import SqliteArtifactStore
from metadevdroid.storage.vector_store import VectorStore
from metadevdroid.storage.cache import Cache
from metadevdroid.llm.ollama import OllamaLLM


@dataclass
class RuntimeServices:
    artifact_store: SqliteArtifactStore
    vector_store: VectorStore
    cache: Cache
    llm: OllamaLLM
