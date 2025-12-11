"""
Centralized configuration management using Pydantic BaseSettings.

Supports multiple environments: local, dev, test, and production.
Configuration can be loaded from .env files and YAML/JSON config files.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings using Pydantic BaseSettings."""

    # Application
    app_name: str = Field(default="MetaDevDroid", description="Application name")
    app_version: str = Field(default="0.1.0", description="Application version")
    debug: bool = Field(default=False, description="Debug mode")
    environment: Literal["local", "dev", "test", "production"] = Field(
        default="local", description="Environment"
    )

    # Server
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, description="Server port")
    reload: bool = Field(default=True, description="Auto-reload on code changes")

    # Database
    database_url: str = Field(
        default="sqlite:///./metadevdroid.db",
        description="SQLAlchemy database URL",
    )

    # Redis
    redis_url: str = Field(default="redis://localhost:6379", description="Redis URL")
    redis_db: int = Field(default=0, description="Redis database number")

    # ChromaDB
    chroma_persist_dir: str = Field(
        default="./chroma_data", description="ChromaDB persistence directory"
    )

    # Ollama
    ollama_base_url: str = Field(
        default="http://localhost:11434", description="Ollama server base URL"
    )
    ollama_model: str = Field(default="llama2", description="Default Ollama model")

    # LangChain
    langchain_debug: bool = Field(default=False, description="LangChain debug mode")

    # Logging
    log_level: str = Field(default="INFO", description="Logging level")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
