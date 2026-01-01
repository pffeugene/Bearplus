"""Advanced configuration management with multiple source support."""

from __future__ import annotations

import os
import threading
from enum import Enum
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from watchdog.events import FileSystemEventHandler, FileSystemEvent
from watchdog.observers import Observer


class Environment(str, Enum):
    """Application environment."""

    LOCAL = "local"
    DEVELOPMENT = "dev"
    STAGING = "staging"
    TEST = "test"
    PRODUCTION = "production"


class LogLevel(str, Enum):
    """Logging levels."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class DatabaseConfig(BaseModel):
    """Database configuration."""

    url: str = Field(default="sqlite:///./metadevdroid.db", description="Database connection URL")
    echo: bool = Field(default=False, description="Enable SQL query logging")
    pool_size: int = Field(default=5, description="Connection pool size")
    max_overflow: int = Field(default=10, description="Maximum connection pool overflow")


class RedisConfig(BaseModel):
    """Redis configuration."""

    url: str = Field(default="redis://localhost:6379", description="Redis connection URL")
    db: int = Field(default=0, description="Redis database number")
    max_connections: int = Field(default=50, description="Maximum Redis connections")
    socket_timeout: int = Field(default=5, description="Socket timeout in seconds")


class ChromaDBConfig(BaseModel):
    """ChromaDB configuration."""

    persist_directory: str = Field(default="./chroma_data", description="ChromaDB persistence directory")
    collection_name: str = Field(default="metadevdroid", description="Default collection name")
    hnsw_space: str = Field(default="cosine", description="HNSW space type")


class OllamaConfig(BaseModel):
    """Ollama configuration."""

    base_url: str = Field(default="http://localhost:11434", description="Ollama server URL")
    model: str = Field(default="llama2", description="Default Ollama model")
    timeout: int = Field(default=120, description="Request timeout in seconds")


class LangChainConfig(BaseModel):
    """LangChain configuration."""

    debug: bool = Field(default=False, description="Enable LangChain debug mode")
    verbose: bool = Field(default=False, description="Enable verbose output")
    max_iterations: int = Field(default=10, description="Maximum chain iterations")
    max_concurrency: int = Field(default=5, description="Maximum concurrent operations")


class LoggingConfig(BaseModel):
    """Logging configuration."""

    level: LogLevel = Field(default=LogLevel.INFO, description="Logging level")
    format: Literal["json", "console", "plain"] = Field(
        default="json", description="Log output format"
    )
    file: str | None = Field(default=None, description="Log file path")
    max_bytes: int = Field(default=10 * 1024 * 1024, description="Max log file size in bytes")
    backup_count: int = Field(default=5, description="Number of backup log files to keep")
    enable_performance_logging: bool = Field(
        default=True, description="Enable performance metrics logging"
    )


class AgentConfig(BaseModel):
    """Agent configuration."""

    default_model: str = Field(default="llama2", description="Default LLM model")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Default temperature")
    max_tokens: int = Field(default=1000, gt=0, description="Maximum tokens per response")
    timeout: int = Field(default=300, gt=0, description="Agent execution timeout in seconds")
    max_retries: int = Field(default=3, ge=0, description="Maximum retry attempts")


class SecurityConfig(BaseModel):
    """Security configuration."""

    secret_key: str = Field(
        default="dev-secret-key-change-in-production", description="Secret key for signing"
    )
    algorithm: str = Field(default="HS256", description="JWT algorithm")
    access_token_expire_minutes: int = Field(
        default=60, description="Access token expiration time in minutes"
    )
    cors_origins: list[str] = Field(
        default=["http://localhost:3000"], description="CORS allowed origins"
    )
    max_request_size: int = Field(
        default=10 * 1024 * 1024, description="Maximum request size in bytes"
    )


class APISettings(BaseModel):
    """API settings."""

    host: str = Field(default="0.0.0.0", description="API server host")
    port: int = Field(default=8000, gt=0, description="API server port")
    reload: bool = Field(default=True, description="Enable auto-reload on code changes")
    workers: int = Field(default=1, gt=0, description="Number of worker processes")
    prefix: str = Field(default="/api/v1", description="API URL prefix")


class RuntimeSettings(BaseSettings):
    """
    Runtime settings for MetaDevDroid.

    Supports loading from:
    - Environment variables (highest priority)
    - YAML config files
    - JSON config files
    """

    # Application settings
    app_name: str = Field(default="MetaDevDroid", description="Application name")
    app_version: str = Field(default="0.1.0", description="Application version")
    debug: bool = Field(default=False, description="Debug mode")
    environment: Environment = Field(default=Environment.LOCAL, description="Runtime environment")

    # Sub-configurations
    database: DatabaseConfig = Field(default_factory=DatabaseConfig, description="Database settings")
    redis: RedisConfig = Field(default_factory=RedisConfig, description="Redis settings")
    chromadb: ChromaDBConfig = Field(default_factory=ChromaDBConfig, description="ChromaDB settings")
    ollama: OllamaConfig = Field(default_factory=OllamaConfig, description="Ollama settings")
    langchain: LangChainConfig = Field(default_factory=LangChainConfig, description="LangChain settings")
    logging: LoggingConfig = Field(default_factory=LoggingConfig, description="Logging settings")
    agent: AgentConfig = Field(default_factory=AgentConfig, description="Agent settings")
    security: SecurityConfig = Field(default_factory=SecurityConfig, description="Security settings")
    api: APISettings = Field(default_factory=APISettings, description="API settings")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="allow",
    )

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, v: Any) -> Environment:
        """Validate and convert environment to enum."""
        if isinstance(v, str):
            return Environment(v.lower())
        return v

    @model_validator(mode="after")
    def validate_debug_mode(self) -> RuntimeSettings:
        """Ensure debug mode matches environment."""
        if self.environment == Environment.PRODUCTION:
            self.debug = False
            self.api.reload = False
        elif self.environment in (Environment.LOCAL, Environment.DEVELOPMENT):
            self.debug = True
        return self

    @classmethod
    def load_from_yaml(cls, path: str | Path) -> RuntimeSettings:
        """
        Load settings from a YAML file.

        Args:
            path: Path to YAML config file

        Returns:
            RuntimeSettings instance

        Raises:
            FileNotFoundError: If config file doesn't exist
            ValueError: If config file is invalid
        """
        config_path = Path(path)
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")

        try:
            with open(config_path) as f:
                config_data = yaml.safe_load(f) or {}
            return cls(**config_data)
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML config file: {e}") from e

    @classmethod
    def load_from_json(cls, path: str | Path) -> RuntimeSettings:
        """
        Load settings from a JSON file.

        Args:
            path: Path to JSON config file

        Returns:
            RuntimeSettings instance

        Raises:
            FileNotFoundError: If config file doesn't exist
            ValueError: If config file is invalid
        """
        import json

        config_path = Path(path)
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")

        try:
            with open(config_path) as f:
                config_data = json.load(f)
            return cls(**config_data)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON config file: {e}") from e

    def to_dict(self) -> dict[str, Any]:
        """Convert settings to dictionary."""
        return self.model_dump(mode="json")

    def to_yaml(self, path: str | Path) -> None:
        """
        Save settings to a YAML file.

        Args:
            path: Path to save YAML config file
        """
        config_path = Path(path)
        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, "w") as f:
            yaml.dump(self.to_dict(), f, default_flow_style=False, sort_keys=False)

    def to_json(self, path: str | Path) -> None:
        """
        Save settings to a JSON file.

        Args:
            path: Path to save JSON config file
        """
        import json

        config_path = Path(path)
        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)


class ConfigReloadHandler(FileSystemEventHandler):
    """File system event handler for configuration hot reload."""

    def __init__(self, config_path: Path, reload_callback: Any):
        self.config_path = config_path
        self.reload_callback = reload_callback

    def on_modified(self, event: FileSystemEvent) -> None:
        """Handle file modification events."""
        if not event.is_directory:
            if Path(event.src_path) == self.config_path:
                self.reload_callback()


class ConfigManager:
    """
    Configuration manager with hot reload support.

    Manages loading, validation, and hot reloading of configuration.
    """

    _instance: ConfigManager | None = None
    _lock = threading.Lock()

    def __new__(cls) -> ConfigManager:
        """Singleton pattern implementation."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if not hasattr(self, "_initialized"):
            self._settings: RuntimeSettings | None = None
            self._config_path: Path | None = None
            self._observer: Observer | None = None
            self._initialized = True

    def load(
        self,
        config_path: str | Path | None = None,
        environment: str | None = None,
    ) -> RuntimeSettings:
        """
        Load configuration from file or environment variables.

        Args:
            config_path: Optional path to config file (YAML or JSON)
            environment: Optional environment override

        Returns:
            Loaded RuntimeSettings instance
        """
        # Set environment override
        if environment:
            os.environ["METADEV_DROID__ENVIRONMENT"] = environment

        # Load from config file if provided
        if config_path:
            self._config_path = Path(config_path)
            if self._config_path.suffix in (".yaml", ".yml"):
                self._settings = RuntimeSettings.load_from_yaml(self._config_path)
            elif self._config_path.suffix == ".json":
                self._settings = RuntimeSettings.load_from_json(self._config_path)
            else:
                raise ValueError(f"Unsupported config file format: {self._config_path.suffix}")
        else:
            # Load from environment variables and defaults
            self._settings = RuntimeSettings()

        return self._settings

    def get_settings(self) -> RuntimeSettings:
        """
        Get current settings.

        Returns:
            Current RuntimeSettings instance

        Raises:
            RuntimeError: If settings haven't been loaded
        """
        if self._settings is None:
            raise RuntimeError("Settings not loaded. Call load() first.")
        return self._settings

    def enable_hot_reload(self, callback: Any) -> None:
        """
        Enable hot reloading of configuration.

        Args:
            callback: Function to call when config file changes

        Raises:
            RuntimeError: If config file path not set
        """
        if not self._config_path or not self._config_path.exists():
            raise RuntimeError("Config file path not set or doesn't exist")

        if self._observer is not None:
            self.disable_hot_reload()

        self._observer = Observer()
        handler = ConfigReloadHandler(self._config_path, callback)
        self._observer.schedule(handler, str(self._config_path.parent), recursive=False)
        self._observer.start()

    def disable_hot_reload(self) -> None:
        """Disable hot reloading of configuration."""
        if self._observer is not None:
            self._observer.stop()
            self._observer.join()
            self._observer = None

    def reload(self) -> RuntimeSettings:
        """
        Reload configuration from file.

        Returns:
            Reloaded RuntimeSettings instance
        """
        if self._config_path and self._config_path.exists():
            return self.load(self._config_path)
        return self.load()

    def __del__(self) -> None:
        """Cleanup observer on deletion."""
        self.disable_hot_reload()


# Global config manager instance
_config_manager = ConfigManager()


def load_config(
    config_path: str | Path | None = None,
    environment: str | None = None,
) -> RuntimeSettings:
    """
    Load configuration.

    This is a convenience wrapper around ConfigManager.

    Args:
        config_path: Optional path to config file
        environment: Optional environment override

    Returns:
        Loaded RuntimeSettings instance
    """
    return _config_manager.load(config_path, environment)


def get_config() -> RuntimeSettings:
    """
    Get current configuration.

    Returns:
        Current RuntimeSettings instance
    """
    return _config_manager.get_settings()


def enable_config_hot_reload(callback: Any) -> None:
    """
    Enable hot reloading of configuration.

    Args:
        callback: Function to call when config file changes
    """
    _config_manager.enable_hot_reload(callback)


def disable_config_hot_reload() -> None:
    """Disable hot reloading of configuration."""
    _config_manager.disable_config_hot_reload()


def reload_config() -> RuntimeSettings:
    """
    Reload configuration from file.

    Returns:
        Reloaded RuntimeSettings instance
    """
    return _config_manager.reload()
