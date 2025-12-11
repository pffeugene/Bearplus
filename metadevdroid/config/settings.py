from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    database_url: str = Field(
        default="sqlite:///./metadevdroid.db",
        description="SQLite database URL"
    )
    
    redis_url: Optional[str] = Field(
        default=None,
        description="Redis connection URL (e.g., redis://localhost:6379/0)"
    )
    
    redis_enabled: bool = Field(
        default=False,
        description="Enable Redis caching"
    )
    
    chroma_enabled: bool = Field(
        default=False,
        description="Enable ChromaDB vector store"
    )
    
    chroma_persist_directory: str = Field(
        default="./chroma_data",
        description="ChromaDB persistence directory"
    )
    
    chroma_collection_name: str = Field(
        default="metadevdroid_embeddings",
        description="ChromaDB collection name"
    )
    
    embedding_model: str = Field(
        default="llama3",
        description="Embedding model name (e.g., Ollama llama3)"
    )
    
    embedding_provider: str = Field(
        default="ollama",
        description="Embedding provider (ollama, openai, etc.)"
    )
    
    cache_ttl: int = Field(
        default=3600,
        description="Default cache TTL in seconds"
    )


settings = Settings()
