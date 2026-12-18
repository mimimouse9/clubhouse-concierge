"""Structured JSON logging via structlog with automatic PII scrubbing."""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog

from clubhouse_concierge.observability.pii import get_redactor


def _scrub_pii_processor(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Structlog processor that redacts PII from every log event field."""
    redactor = get_redactor()
    return redactor.redact_payload(event_dict)


def configure_logging(level: str = "INFO") -> None:
    """Configure Cloud Logging-compatible JSON structured logging."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=numeric_level,
        force=True,
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _scrub_pii_processor,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> Any:
    """Return a bound structlog logger instance."""
    return structlog.get_logger(name)
