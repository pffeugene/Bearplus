from sqlmodel import Session
from metadevdroid.config.settings import settings
from metadevdroid.memory.database import get_session
from metadevdroid.memory.services.memory_service import MemoryService
from metadevdroid.memory.backends.vector_store import VectorStore
from metadevdroid.memory.backends.cache import CacheBackend


def create_memory_service(session: Session = None) -> MemoryService:
    """Factory function to create a MemoryService instance from config."""
    
    if session is None:
        session = next(get_session())
    
    vector_store = VectorStore(
        persist_directory=settings.chroma_persist_directory,
        collection_name=settings.chroma_collection_name,
        enabled=settings.chroma_enabled
    )
    
    cache = CacheBackend(
        redis_url=settings.redis_url,
        enabled=settings.redis_enabled,
        default_ttl=settings.cache_ttl
    )
    
    return MemoryService(
        session=session,
        vector_store=vector_store,
        cache=cache
    )
