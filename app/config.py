"""Application configuration."""
from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Core
    app_name: str = "Orchestrator Backend"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = True

    # Database
    database_url: str = "postgresql://user:password@localhost:5432/orchestrator"
    database_echo: bool = False

    # Security
    api_key_header: str = "X-API-Key"
    admin_api_key: str = "admin-secret-key"
    api_keys: dict[str, list[str]] = {"default": []}

    # Logging
    log_level: str = "INFO"
    log_format: str = "json"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    
    # Monitoring
    prometheus_endpoint: str = "http://localhost:9090"
    monitoring_scan_interval: int = 30
    monitoring_dry_run: bool = False
    monitoring_webhook_slack: Optional[str] = None
    monitoring_webhook_email: Optional[str] = None


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
