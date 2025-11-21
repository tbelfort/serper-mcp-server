"""Configuration loading for the MCP SERP Scraper server."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal
import os

from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError, field_validator

DEFAULT_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


class _ConfigModel(BaseModel):
    server_name: str = Field(default="mcp-serp-scraper", alias="MCP_SERVER_NAME")
    server_version: str = Field(default="1.0.0", alias="MCP_SERVER_VERSION")
    transport: Literal["stdio", "http"] = Field(default="stdio", alias="MCP_TRANSPORT")
    http_port: int = Field(default=3000, alias="HTTP_PORT", ge=1, le=65535)
    log_level: str = Field(default="info", alias="LOG_LEVEL")
    request_timeout_ms: int = Field(default=30_000, alias="REQUEST_TIMEOUT_MS", ge=100, le=300_000)
    max_concurrency: int = Field(default=10, alias="MAX_CONCURRENCY", ge=1, le=1000)
    serper_api_key: str | None = Field(default=None, alias="SERPER_API_KEY")
    inter_page_delay_ms: int = Field(default=0, alias="INTER_PAGE_DELAY_MS", ge=0, le=120_000)

    model_config = {
        "populate_by_name": True,
        "use_enum_values": True,
        "extra": "ignore",
    }

    @field_validator("log_level")
    @classmethod
    def _validate_level(cls, value: str) -> str:
        normalized = value.lower().strip()
        allowed = {"critical", "error", "warning", "info", "debug"}
        if normalized not in allowed:
            raise ValueError(f"Unsupported log level '{value}'. Choose from {sorted(allowed)}.")
        return normalized

    @field_validator("serper_api_key")
    @classmethod
    def _clean_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Application configuration resolved from the environment."""

    server_name: str
    server_version: str
    transport: Literal["stdio", "http"]
    http_port: int
    log_level: str
    request_timeout_ms: int
    max_concurrency: int
    serper_api_key: str | None
    inter_page_delay_ms: int


def _collect_env(model: type[_ConfigModel]) -> dict[str, str]:
    data: dict[str, str] = {}
    for field_name, field in model.model_fields.items():
        alias = field.alias or field_name
        value = os.getenv(alias)
        if value is not None:
            data[alias] = value
    return data


def load_config(env_file: str | Path | None = None, *, use_default: bool = True) -> AppConfig:
    """Load configuration from environment variables, applying defaults."""

    dotenv_path: Path | None = None
    if env_file is not None:
        dotenv_path = Path(env_file).expanduser().resolve()
    elif use_default and DEFAULT_ENV_PATH.exists():
        dotenv_path = DEFAULT_ENV_PATH

    preserve: dict[str, str] = {}
    for field in _ConfigModel.model_fields.values():
        alias = field.alias
        if alias and (value := os.environ.get(alias)) is not None:
            preserve[alias] = value

    # Never override already-set environment variables so external callers keep precedence.
    load_dotenv(dotenv_path, override=False)
    os.environ.update(preserve)

    raw_data = _collect_env(_ConfigModel)

    try:
        model = _ConfigModel.model_validate(raw_data)
    except ValidationError as exc:  # pragma: no cover - exercised in tests
        raise ValueError(f"Invalid configuration: {exc}") from exc

    return AppConfig(
        server_name=model.server_name,
        server_version=model.server_version,
        transport=model.transport,
        http_port=model.http_port,
        log_level=model.log_level,
        request_timeout_ms=model.request_timeout_ms,
        max_concurrency=model.max_concurrency,
        serper_api_key=model.serper_api_key,
        inter_page_delay_ms=model.inter_page_delay_ms,
    )


__all__ = ["AppConfig", "load_config"]
