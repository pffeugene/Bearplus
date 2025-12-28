"""Core configuration management for MetaDevDroid.

Features:
- Load configuration from YAML/JSON files
- Override configuration via environment variables
- Environment-aware configuration (local/dev/staging/test/production)
- Validation using Pydantic models
- Optional hot-reload (polling) for configuration files

Environment variable support
----------------------------

This module supports two styles of environment variables:

1) **Legacy flat variables** (for backwards compatibility)
   - HOST, PORT, REDIS_URL, CHROMA_PERSIST_DIR, LOG_LEVEL, etc.

2) **Nested variables** using ``__`` as a delimiter
   - API__HOST, API__PORT
   - STORAGE__REDIS_URL, STORAGE__CHROMA_PERSIST_DIR
   - LOGGING__LEVEL, SECURITY__ALLOWED_ORIGINS

Config files
------------

YAML/JSON config files can be either:

- A flat object (single environment)
- A mapping keyed by environment name, e.g.:

  production:
    api:
      host: 0.0.0.0
      port: 8000

  local:
    api:
      host: 127.0.0.1
      port: 8000
"""

from __future__ import annotations

import json
import os
import threading
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, Literal, Optional

import yaml
from pydantic import BaseModel, Field

from .exceptions import ConfigurationError

Environment = Literal["local", "dev", "staging", "test", "production"]


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _set_nested(target: Dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    cur = target
    for p in parts[:-1]:
        cur = cur.setdefault(p, {})
    cur[parts[-1]] = value


def _coerce_env_value(raw: str) -> Any:
    v = raw.strip()

    if v.lower() in {"true", "false"}:
        return v.lower() == "true"

    # integers
    try:
        if v.isdigit() or (v.startswith("-") and v[1:].isdigit()):
            return int(v)
    except Exception:
        pass

    # JSON-ish
    if (v.startswith("{") and v.endswith("}")) or (v.startswith("[") and v.endswith("]")):
        try:
            return json.loads(v)
        except Exception:
            return raw

    return raw


def _load_config_file(path: Path, environment: Environment) -> Dict[str, Any]:
    if not path.exists():
        raise ConfigurationError(
            f"Config file not found: {path}",
            context={"config_file": str(path)},
        )

    try:
        if path.suffix.lower() in {".yaml", ".yml"}:
            data = yaml.safe_load(path.read_text()) or {}
        elif path.suffix.lower() == ".json":
            data = json.loads(path.read_text())
        else:
            raise ConfigurationError(
                "Unsupported config file format",
                context={"config_file": str(path), "suffix": path.suffix},
            )
    except ConfigurationError:
        raise
    except Exception as e:
        raise ConfigurationError(
            "Failed to parse config file",
            context={"config_file": str(path)},
            cause=e,
        )

    if isinstance(data, dict) and environment in data and isinstance(data[environment], dict):
        return data[environment]

    if not isinstance(data, dict):
        raise ConfigurationError(
            "Config file must contain a JSON/YAML object",
            context={"config_file": str(path), "type": type(data).__name__},
        )

    return data


def _env_overrides() -> Dict[str, Any]:
    """Extract only the environment variables relevant to settings.

    We intentionally avoid reading defaults here to preserve precedence:
    defaults < config file < env overrides < explicit overrides.
    """

    env = os.environ
    overrides: Dict[str, Any] = {}

    legacy_map = {
        "APP_NAME": "app_name",
        "APP_VERSION": "app_version",
        "DEBUG": "debug",
        "ENVIRONMENT": "environment",
        "HOST": "api.host",
        "PORT": "api.port",
        "RELOAD": "api.reload",
        "CORS_ORIGINS": "api.cors_origins",
        "DATABASE_URL": "storage.database_url",
        "REDIS_URL": "storage.redis_url",
        "REDIS_DB": "storage.redis_db",
        "CHROMA_PERSIST_DIR": "storage.chroma_persist_dir",
        "OLLAMA_BASE_URL": "agents.ollama_base_url",
        "OLLAMA_MODEL": "agents.ollama_model",
        "LANGCHAIN_DEBUG": "agents.langchain_debug",
        "LOG_LEVEL": "logging.level",
        "LOG_JSON": "logging.json",
        "LOG_FILE": "logging.file",
        "LOG_MAX_BYTES": "logging.max_bytes",
        "LOG_BACKUP_COUNT": "logging.backup_count",
        "API_KEY": "security.api_key",
        "ALLOWED_ORIGINS": "security.allowed_origins",
    }

    for k, path in legacy_map.items():
        if k in env and env[k] != "":
            _set_nested(overrides, path, _coerce_env_value(env[k]))

    # Nested variables with __ delimiter (e.g. API__HOST)
    for k, v in env.items():
        if "__" not in k or not v:
            continue
        key_path = k.lower().replace("__", ".")
        # allow both API.host and api.host
        _set_nested(overrides, key_path, _coerce_env_value(v))

    return overrides


class StorageSettings(BaseModel):
    database_url: str = Field(
        default="sqlite:///./metadevdroid.db", description="SQL database connection URL"
    )
    redis_url: str = Field(default="redis://localhost:6379", description="Redis URL")
    redis_db: int = Field(default=0, description="Redis database number")
    chroma_persist_dir: str = Field(default="./chroma_data", description="ChromaDB directory")


class APISettings(BaseModel):
    host: str = Field(default="0.0.0.0", description="API host")
    port: int = Field(default=8000, description="API port")
    reload: bool = Field(default=True, description="Auto-reload server")
    cors_origins: list[str] = Field(default_factory=lambda: ["*"], description="CORS origins")


class LoggingSettings(BaseModel):
    level: str = Field(default="INFO", description="Log level")
    json: bool = Field(default=False, description="Use JSON renderer for console")

    file: Optional[str] = Field(default=None, description="Optional human-readable log file")
    json_file: Optional[str] = Field(default=None, description="Optional structured JSON log")

    max_bytes: int = Field(default=10 * 1024 * 1024, description="Max bytes per rotated file")
    backup_count: int = Field(default=5, description="Rotated log file backups")


class AgentSettings(BaseModel):
    ollama_base_url: str = Field(
        default="http://localhost:11434", description="Ollama server base URL"
    )
    ollama_model: str = Field(default="llama2", description="Default Ollama model")
    langchain_debug: bool = Field(default=False, description="LangChain debug mode")
    max_iterations: int = Field(default=10, description="Max agent iterations")
    max_execution_time: int = Field(default=60, description="Max execution time seconds")


class SecuritySettings(BaseModel):
    api_key: Optional[str] = Field(default=None, description="Optional API key")
    allowed_origins: list[str] = Field(
        default_factory=lambda: ["*"], description="Allowed origins for security policies"
    )


class Settings(BaseModel):
    """Validated application configuration."""

    app_name: str = Field(default="MetaDevDroid")
    app_version: str = Field(default="0.1.0")
    debug: bool = Field(default=False)

    environment: Environment = Field(default="local")

    storage: StorageSettings = Field(default_factory=StorageSettings)
    api: APISettings = Field(default_factory=APISettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    agents: AgentSettings = Field(default_factory=AgentSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)

    # ---- Backwards-compatible attributes (used by the bootstrap skeleton) ----
    @property
    def host(self) -> str:  # pragma: no cover
        return self.api.host

    @property
    def port(self) -> int:  # pragma: no cover
        return self.api.port

    @property
    def reload(self) -> bool:  # pragma: no cover
        return self.api.reload

    @property
    def cors_origins(self) -> list[str]:  # pragma: no cover
        return self.api.cors_origins

    @property
    def database_url(self) -> str:  # pragma: no cover
        return self.storage.database_url

    @property
    def redis_url(self) -> str:  # pragma: no cover
        return self.storage.redis_url

    @property
    def redis_db(self) -> int:  # pragma: no cover
        return self.storage.redis_db

    @property
    def chroma_persist_dir(self) -> str:  # pragma: no cover
        return self.storage.chroma_persist_dir

    @property
    def ollama_base_url(self) -> str:  # pragma: no cover
        return self.agents.ollama_base_url

    @property
    def ollama_model(self) -> str:  # pragma: no cover
        return self.agents.ollama_model

    @property
    def langchain_debug(self) -> bool:  # pragma: no cover
        return self.agents.langchain_debug

    @property
    def log_level(self) -> str:  # pragma: no cover
        return self.logging.level


def load_settings(
    *,
    config_file: Optional[str] = None,
    environment: Optional[Environment] = None,
    overrides: Optional[Dict[str, Any]] = None,
) -> Settings:
    """Load settings from config file + environment variables.

    Args:
        config_file: Optional path to YAML/JSON config file.
        environment: Optional environment override.
        overrides: Optional explicit overrides dict.

    Returns:
        Validated settings.

    Raises:
        ConfigurationError: If config file is missing/invalid.
    """

    env_value = os.getenv("ENVIRONMENT")
    env_name: Environment = (environment or env_value or "local")  # type: ignore[assignment]
    if env_name not in {"local", "dev", "staging", "test", "production"}:
        raise ConfigurationError(
            "Invalid environment value",
            context={"environment": env_name},
        )

    file_data: Dict[str, Any] = {}
    if config_file:
        file_data = _load_config_file(Path(config_file), env_name)

    env_data = _env_overrides()
    merged = _deep_merge(file_data, env_data)
    if overrides:
        merged = _deep_merge(merged, overrides)

    # Ensure environment is set even if config file omitted it.
    merged.setdefault("environment", env_name)

    try:
        return Settings.model_validate(merged)
    except Exception as e:
        raise ConfigurationError(
            "Configuration validation failed",
            context={"environment": env_name, "errors": str(e)},
            cause=e,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Get cached settings.

    The cache is cleared automatically when hot-reload is enabled and changes are detected.
    """

    config_file = os.getenv("CONFIG_FILE") or os.getenv("METADEVDROID_CONFIG_FILE")
    return load_settings(config_file=config_file)


class ConfigHotReloader:
    """Polling-based config hot reloader.

    This is intentionally lightweight (no external watcher dependencies).
    """

    def __init__(
        self,
        config_file: str,
        interval_seconds: float = 1.0,
        on_reload: Optional[Callable[[Settings], None]] = None,
    ) -> None:
        self.config_file = Path(config_file)
        self.interval_seconds = interval_seconds
        self.on_reload = on_reload
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._last_mtime: Optional[float] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                mtime = self.config_file.stat().st_mtime
                if self._last_mtime is None:
                    self._last_mtime = mtime
                elif mtime != self._last_mtime:
                    self._last_mtime = mtime
                    # clear cache and reload
                    get_settings.cache_clear()
                    settings = get_settings()
                    if self.on_reload:
                        self.on_reload(settings)
            except Exception:
                # Hot-reload must never crash the app.
                pass

            time.sleep(self.interval_seconds)


_hot_reloader: Optional[ConfigHotReloader] = None


def enable_hot_reload(
    config_file: Optional[str] = None,
    interval_seconds: float = 1.0,
    on_reload: Optional[Callable[[Settings], None]] = None,
) -> None:
    """Enable configuration hot reload for a YAML/JSON config file."""

    global _hot_reloader
    config_file = config_file or os.getenv("CONFIG_FILE") or os.getenv("METADEVDROID_CONFIG_FILE")
    if not config_file:
        raise ConfigurationError("Hot reload requires a config file path")

    _hot_reloader = ConfigHotReloader(
        config_file=config_file,
        interval_seconds=interval_seconds,
        on_reload=on_reload,
    )
    _hot_reloader.start()


def disable_hot_reload() -> None:
    """Disable config hot reload."""

    global _hot_reloader
    if _hot_reloader:
        _hot_reloader.stop()
    _hot_reloader = None
