"""Input validation and sanitization helpers."""

from __future__ import annotations

import re
from typing import Any, Mapping
from urllib.parse import urlparse

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_SECRET_PATTERNS = [
    re.compile(r"(?i)(bearer\s+)([a-z0-9._-]{10,})"),
    re.compile(r"(?i)(api[_-]?key\s*[=:]\s*)([a-z0-9._-]{8,})"),
    re.compile(r"(?i)(token\s*[=:]\s*)([a-z0-9._-]{8,})"),
]
_ALLOWED_URL_SCHEMES = {"http", "https", "file", "doc"}


def sanitize_text(value: str) -> str:
    """Strip control characters and trim whitespace."""

    cleaned = _CONTROL_CHARS.sub("", value).strip()
    return cleaned


def redact_text(value: str) -> str:
    """Apply sanitization and redact suspicious secret markers."""

    text = sanitize_text(value)
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub(lambda match: f"{match.group(1)}***redacted***", text)
    return text


def redact_mapping(data: Mapping[str, Any]) -> dict[str, Any]:
    """Recursively redact strings inside mappings."""

    redacted: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, str):
            redacted[key] = redact_text(value)
        elif isinstance(value, Mapping):
            redacted[key] = redact_mapping(value)
        elif isinstance(value, list):
            redacted[key] = [redact_text(item) if isinstance(item, str) else item for item in value]
        else:
            redacted[key] = value
    return redacted


def ensure_safe_url(url: str) -> str:
    """Validate that a URL uses an allowed scheme and has a hostname when required."""

    parsed = urlparse(url)
    if parsed.scheme and parsed.scheme not in _ALLOWED_URL_SCHEMES:
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}")
    if parsed.scheme in {"http", "https"} and not parsed.netloc:
        raise ValueError("HTTP(S) URLs must include a hostname")
    return url


def sanitize_arguments(arguments: Mapping[str, Any]) -> dict[str, Any]:
    """Return a sanitized copy of tool arguments for logging."""

    return redact_mapping(arguments)


__all__ = [
    "sanitize_text",
    "redact_text",
    "redact_mapping",
    "ensure_safe_url",
    "sanitize_arguments",
]
