"""Centralized configuration management using Pydantic.

This module provides:
- Support for environment variables, YAML, and JSON configs
- Environment-specific configurations (local, dev, test, production)
- Configuration validation with Pydantic
- Default values for all required settings
- Hot reload capability for configuration changes

Required config sections:
- Database/Storage (Redis, ChromaDB)
- API settings (host, port, CORS)
- Logging settings
- Agent settings
- Security settings
"""

from __future__ import annotations

import json
import os
import threading
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """Database and storage configuration."""

    database_url: str = Field(
        default="sqlite:///./metadevdroid.db",
        description="SQLAlchemy database URL",
    )
    database_pool_size: int = Field(default=5, ge=1, le=100, description="Connection pool size")
    database_max_overflow: int = Field(default=10, ge=0, description="Max overflow connections")

    # Redis settings
    redis_url: str = Field(default="redis://localhost:6379", description="Redis URL")
    redis_db: int = Field(default=0, ge=0, le=15, description="Redis database number")
    redis_password: str | None = Field(default=None, description="Redis password")
    redis_timeout: int = Field(default=5, ge=1, description="Redis connection timeout")

    # ChromaDB settings
    chroma_persist_dir: str = Field(
        default="./chroma_data", description="ChromaDB persistence directory"
    )
    chroma_collection_name: str = Field(
        default="metadevdroid_memory", description="Default ChromaDB collection name"
    )
    chroma_tenant: str = Field(default="default", description="ChromaDB tenant")
    chroma_database: str = Field(default="default", description="ChromaDB database")

    model_config = SettingsConfigDict(
        env_prefix="METADEVDROID_DB_",
    )


class APISettings(BaseSettings):
    """API server configuration."""

    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, ge=1, le=65535, description="Server port")
    reload: bool = Field(default=True, description="Auto-reload on code changes")
    workers: int = Field(default=1, ge=1, description="Number of worker processes")

    # CORS settings
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://localhost:8000"],
        description="Allowed CORS origins",
    )
    cors_credentials: bool = Field(default=True, description="Allow credentials in CORS")
    cors_methods: list[str] = Field(
        default_factory=lambda: ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        description="Allowed CORS methods",
    )

    # Rate limiting
    rate_limit_requests: int = Field(default=100, ge=1, description="Requests per window")
    rate_limit_window_seconds: int = Field(
        default=60, ge=1, description="Rate limit window in seconds"
    )

    # API keys
    api_key: str | None = Field(default=None, description="API key for authentication")
    api_key_header: str = Field(default="X-API-Key", description="Header name for API key")

    model_config = SettingsConfigDict(
        env_prefix="METADEVDROID_API_",
    )


class LoggingSettings(BaseSettings):
    """Logging configuration."""

    level: str = Field(default="INFO", description="Logging level")
    format: Literal["console", "json"] = Field(
        default="console", description="Log format"
    )
    dir: str = Field(default="./logs", description="Log directory")
    max_size_mb: int = Field(default=10, ge=1, description="Max log file size in MB")
    backup_count: int = Field(default=5, ge=1, description="Number of backup log files")
    enable_file_logging: bool = Field(default=True, description="Enable file logging")
    enable_console_logging: bool = Field(default=True, description="Enable console logging")

    model_config = SettingsConfigDict(
        env_prefix="METADEVDROID_LOG_",
    )


class AgentSettings(BaseSettings):
    """Agent configuration."""

    # Default agent settings
    default_agent: str = Field(default="dev_assistant", description="Default agent to use")

    # Ollama settings
    ollama_base_url: str = Field(
        default="http://localhost:11434", description="Ollama server base URL"
    )
    ollama_model: str = Field(default="llama2", description="Default Ollama model")
    ollama_temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Model temperature")
    ollama_num_predict: int = Field(
        default=1024, ge=1, description="Max tokens to predict"
    )

    # LangChain settings
    langchain_debug: bool = Field(default=False, description="LangChain debug mode")
    langchain_tracing: bool = Field(default=False, description="Enable LangChain tracing")

    # Agent execution settings
    agent_timeout_seconds: int = Field(
        default=300, ge=1, description="Agent execution timeout"
    )
    agent_max_iterations: int = Field(default=100, ge=1, description="Max agent iterations")
    agent_memory_limit_mb: int = Field(
        default=512, ge=64, description="Agent memory limit in MB"
    )

    # Tool settings
    enable_code_execution: bool = Field(
        default=True, description="Enable code execution tool"
    )
    max_code_execution_time: int = Field(
        default=30, ge=1, description="Max code execution time in seconds"
    )

    model_config = SettingsConfigDict(
        env_prefix="METADEVDROID_AGENT_",
    )


class SecuritySettings(BaseSettings):
    """Security configuration."""

    # JWT settings
    jwt_secret_key: str = Field(
        default="change-me-in-production", description="JWT secret key"
    )
    jwt_algorithm: str = Field(default="HS256", description="JWT algorithm")
    jwt_access_token_expire_minutes: int = Field(
        default=30, ge=1, description="Access token expiration in minutes"
    )

    # Password hashing
    password_hash_algorithm: str = Field(
        default="bcrypt", description="Password hashing algorithm"
    )
    password_hash_rounds: int = Field(default=12, ge=4, description="Hashing rounds")

    # Encryption
    encryption_key: str | None = Field(
        default=None, description="Encryption key for sensitive data"
    )

    model_config = SettingsConfigDict(
        env_prefix="METADEVDROID_SECURITY_",
    )


class MetricsSettings(BaseSettings):
    """Metrics and monitoring configuration."""

    enabled: bool = Field(default=False, description="Enable metrics collection")
    port: int = Field(default=9090, description="Metrics server port")
    path: str = Field(default="/metrics", description="Metrics endpoint path")

    model_config = SettingsConfigDict(
        env_prefix="METADEVDROID_METRICS_",
    )


class Settings(BaseSettings):
    """Application settings combining all configuration sections."""

    # Application info
    name: str = Field(default="MetaDevDroid", description="Application name")
    version: str = Field(default="0.1.0", description="Application version")
    debug: bool = Field(default=False, description="Debug mode")
    environment: Literal["local", "dev", "test", "production"] = Field(
        default="local", description="Environment"
    )
    log_level: str = Field(default="INFO", description="Logging level")

    # Subsections
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    api: APISettings = Field(default_factory=APISettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    agent: AgentSettings = Field(default_factory=AgentSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    metrics: MetricsSettings = Field(default_factory=MetricsSettings)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    @model_validator(mode="after")
    def validate_environment_specific_settings(self) -> Settings:
        """Apply environment-specific defaults."""
        if self.environment == "production":
            # Production defaults
            if self.debug:
                raise ValueError("debug must be False in production")
            if self.logging.format == "console":
                self.logging.format = "json"
            self.api.reload = False
            self.agent.langchain_debug = False
        elif self.environment == "local":
            # Local development defaults
            self.debug = True
            self.logging.format = "console"
        elif self.environment == "test":
            # Test environment defaults
            self.debug = True
            self.logging.level = "DEBUG"
            self.logging.enable_file_logging = False
        return self

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Invalid log level: {v}. Must be one of {valid_levels}")
        return v.upper()


class ConfigLoader:
    """Configuration loader with support for YAML, JSON, and environment variables.

    Features:
    - Load configuration from multiple sources
    - Environment-specific configuration files
    - Hot reload capability
    - Configuration validation
    """

    def __init__(
        self,
        base_path: Path | None = None,
        environment: str | None = None,
    ) -> None:
        """Initialize the configuration loader.

        Args:
            base_path: Base path for configuration files
            environment: Environment name (overrides env var)
        """
        self.base_path = base_path or Path.cwd()
        self._environment = environment
        self._settings: Settings | None = None
        self._lock = threading.RLock()
        self._file_watcher: threading.Thread | None = None
        self._watch_stop = threading.Event()

    @property
    def environment(self) -> str:
        """Get the current environment."""
        if self._environment:
            return self._environment
        return os.getenv("METADEVDROID_ENVIRONMENT", "local")

    def load(self, validate: bool = True) -> Settings:
        """Load configuration from all sources.

        Configuration is loaded in order of precedence:
        1. Environment variables
        2. Environment-specific config file (e.g., config.production.yaml)
        3. Default config file (config.yaml)
        4. Environment-specific JSON file
        5. Default JSON file (config.json)

        Args:
            validate: Whether to validate the configuration

        Returns:
            Loaded and validated Settings
        """
        with self._lock:
            config_data = self._load_all_sources()

            # Apply defaults for missing values
            if not config_data.get("environment"):
                config_data["environment"] = self.environment

            self._settings = Settings(**config_data) if validate else Settings(**config_data)

            return self._settings

    def _load_all_sources(self) -> dict[str, Any]:
        """Load configuration from all available sources."""
        config: dict[str, Any] = {}

        # Load YAML configs
        config.update(self._load_yaml_config())
        config.update(self._load_yaml_config(f"config.{self.environment}.yaml"))

        # Load JSON configs
        config.update(self._load_json_config())
        config.update(self._load_json_config(f"config.{self.environment}.json"))

        return config

    def _load_yaml_config(self, filename: str = "config.yaml") -> dict[str, Any]:
        """Load configuration from YAML file.

        Args:
            filename: YAML filename

        Returns:
            Configuration dictionary
        """
        config_path = self.base_path / filename
        if not config_path.exists():
            return {}

        try:
            with open(config_path, "r", encoding="utf-8") as f:
                content = f.read()
                # Support YAML with environment variable substitution
                content = self._substitute_env_vars(content)
                return yaml.safe_load(content) or {}
        except yaml.YAMLError as e:
            from metadevdroid.core.exceptions import ConfigurationError

            raise ConfigurationError(
                f"Failed to parse YAML configuration: {e}",
                config_source=str(config_path),
            ) from e
        except OSError as e:
            from metadevdroid.core.exceptions import ConfigurationError

            raise ConfigurationError(
                f"Failed to read configuration file: {e}",
                config_source=str(config_path),
            ) from e

    def _load_json_config(self, filename: str = "config.json") -> dict[str, Any]:
        """Load configuration from JSON file.

        Args:
            filename: JSON filename

        Returns:
            Configuration dictionary
        """
        config_path = self.base_path / filename
        if not config_path.exists():
            return {}

        try:
            with open(config_path, "r", encoding="utf-8") as f:
                content = f.read()
                # Support JSON with environment variable substitution
                content = self._substitute_env_vars(content)
                return json.loads(content)
        except json.JSONDecodeError as e:
            from metadevdroid.core.exceptions import ConfigurationError

            raise ConfigurationError(
                f"Failed to parse JSON configuration: {e}",
                config_source=str(config_path),
            ) from e
        except OSError as e:
            from metadevdroid.core.exceptions import ConfigurationError

            raise ConfigurationError(
                f"Failed to read configuration file: {e}",
                config_source=str(config_path),
            ) from e

    def _substitute_env_vars(self, content: str) -> str:
        """Substitute environment variables in config content.

        Supports ${VAR_NAME} and ${VAR_NAME:default} syntax.

        Args:
            content: Configuration content with potential env var placeholders

        Returns:
            Content with environment variables substituted
        """
        import re

        pattern = r"\$\{(\w+)(?::([^}]*))?\}"

        def replace(match: re.Match) -> str:
            var_name = match.group(1)
            default_value = match.group(2) or ""
            return os.getenv(var_name, default_value)

        return re.sub(pattern, replace, content)

    def save(self, settings: Settings, filename: str = "config.yaml") -> None:
        """Save configuration to a file.

        Args:
            settings: Settings to save
            filename: Output filename
        """
        config_path = self.base_path / filename

        try:
            config_dict = settings.model_dump(exclude_none=True)
            with open(config_path, "w", encoding="utf-8") as f:
                yaml.dump(config_dict, f, default_flow_style=False, indent=2)
        except OSError as e:
            raise ConfigurationError(
                f"Failed to save configuration: {e}",
                config_source=str(config_path),
            ) from e

    def get_settings(self) -> Settings:
        """Get the current settings, loading if necessary."""
        if self._settings is None:
            return self.load()
        return self._settings

    def start_watching(
        self,
        callback: callable | None = None,
        poll_interval: float = 5.0,
    ) -> None:
        """Start watching configuration files for changes.

        Args:
            callback: Optional callback when configuration changes
            poll_interval: How often to check for changes (in seconds)
        """
        if self._file_watcher is not None:
            return

        self._watch_stop.clear()

        def watch_loop() -> None:
            last_mtimes: dict[Path, float] = {}
            while not self._watch_stop.is_set():
                current_mtimes = self._get_config_mtimes()

                if last_mtimes and current_mtimes != last_mtimes:
                    # Configuration changed
                    with self._lock:
                        old_settings = self._settings
                        try:
                            self._settings = None  # Force reload
                            new_settings = self.load()

                            if callback:
                                callback(old_settings, new_settings)
                        except Exception:
                            # Keep old settings on error
                            self._settings = old_settings

                last_mtimes = current_mtimes
                self._watch_stop.wait(poll_interval)

        self._file_watcher = threading.Thread(target=watch_loop, daemon=True)
        self._file_watcher.start()

    def stop_watching(self) -> None:
        """Stop watching configuration files."""
        if self._file_watcher is not None:
            self._watch_stop.set()
            self._file_watcher.join(timeout=10)
            self._file_watcher = None

    def _get_config_mtimes(self) -> dict[Path, float]:
        """Get modification times of configuration files."""
        mtimes: dict[Path, float] = {}
        config_files = [
            "config.yaml",
            f"config.{self.environment}.yaml",
            "config.json",
            f"config.{self.environment}.json",
            ".env",
        ]

        for filename in config_files:
            path = self.base_path / filename
            if path.exists():
                mtimes[path] = path.stat().st_mtime

        return mtimes


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Get cached settings instance.

    This function returns a cached settings instance. Use ConfigLoader
    directly if you need hot reload or multiple configurations.

    Returns:
        Cached Settings instance
    """
    return Settings()


def reload_settings() -> Settings:
    """Force reload settings, clearing the cache.

    Returns:
        Fresh Settings instance
    """
    get_settings.cache_clear()
    return get_settings()


def create_config_loader(
    base_path: str | Path | None = None,
    environment: str | None = None,
) -> ConfigLoader:
    """Create a new configuration loader.

    Args:
        base_path: Base path for configuration files
        environment: Environment name

    Returns:
        ConfigLoader instance
    """
    path = Path(base_path) if base_path else Path.cwd()
    return ConfigLoader(base_path=path, environment=environment)


# Export commonly used items
__all__ = [
    "Settings",
    "DatabaseSettings",
    "APISettings",
    "LoggingSettings",
    "AgentSettings",
    "SecuritySettings",
    "MetricsSettings",
    "ConfigLoader",
    "get_settings",
    "reload_settings",
    "create_config_loader",
]
