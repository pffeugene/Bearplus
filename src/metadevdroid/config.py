"""Backwards-compatible configuration module.

The bootstrap skeleton originally exposed configuration via ``metadevdroid.config``.
The production-ready implementation lives in :mod:`metadevdroid.core.config`.

This module re-exports the public configuration API to avoid breaking imports.
"""

from metadevdroid.core.config import (
    APISettings,
    AgentSettings,
    ConfigHotReloader,
    LoggingSettings,
    SecuritySettings,
    Settings,
    StorageSettings,
    disable_hot_reload,
    enable_hot_reload,
    get_settings,
    load_settings,
)

__all__ = [
    "Settings",
    "StorageSettings",
    "APISettings",
    "LoggingSettings",
    "AgentSettings",
    "SecuritySettings",
    "get_settings",
    "load_settings",
    "enable_hot_reload",
    "disable_hot_reload",
    "ConfigHotReloader",
]
