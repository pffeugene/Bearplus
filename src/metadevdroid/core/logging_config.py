from __future__ import annotations

import logging
from typing import Optional

import structlog
from structlog.stdlib import BoundLogger

_is_configured = False


def configure_logging(level: int = logging.INFO, *, force: bool = False) -> None:
    """Configure stdlib logging + structlog for structured events."""
    global _is_configured

    if _is_configured and not force:
        return

    logging.basicConfig(
        level=level,
        format="%(message)s",
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
    _is_configured = True


def get_logger(name: Optional[str] = None) -> BoundLogger:
    if not _is_configured:
        configure_logging()
    return structlog.get_logger(name or "metadevdroid.core")
