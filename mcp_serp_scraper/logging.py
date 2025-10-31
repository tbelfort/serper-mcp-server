"""Structured logging helpers with redaction."""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from .utils.validation import redact_mapping, redact_text

_LOGGER_NAME = "mcp_serp_scraper"
_LOG_FORMAT_VERSION = "1"


class RedactingJsonFormatter(logging.Formatter):
    """Format log records as JSON while redacting sensitive values."""

    def format(self, record: logging.LogRecord) -> str:  # pragma: no cover - formatting verified via tests
        payload: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "lvl": record.levelname.lower(),
            "logger": record.name,
            "msg": redact_text(record.getMessage()),
            "version": _LOG_FORMAT_VERSION,
        }

        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        if record.stack_info:
            payload["stack"] = record.stack_info

        extra = getattr(record, "extra_data", None)
        if isinstance(extra, dict) and extra:
            payload["extra"] = redact_mapping(extra)

        return json.dumps(payload, ensure_ascii=True)


def setup_logging(level: str) -> logging.Logger:
    """Configure application-wide logging."""

    logger = logging.getLogger()
    logger.setLevel(level.upper())

    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(RedactingJsonFormatter())

    # Avoid duplicate handlers when re-running in dev shells
    logger.handlers = [handler]

    return logging.getLogger(_LOGGER_NAME)


def get_logger(name: str | None = None) -> logging.Logger:
    """Return a child logger that participates in redaction."""

    base_name = _LOGGER_NAME if not name else f"{_LOGGER_NAME}.{name}"
    return logging.getLogger(base_name)


__all__ = ["setup_logging", "get_logger", "RedactingJsonFormatter"]
