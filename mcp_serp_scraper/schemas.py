"""Typed schemas used by the SERP scraper tool."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class SerpSearchInput(BaseModel):
    q: str = Field(..., min_length=1, max_length=200)
    pages: int = Field(..., ge=1, le=10)
    location: str = Field(default="United States", min_length=1, max_length=100)
    gl: str = Field(default="us", min_length=2, max_length=5)
    hl: str = Field(default="en", min_length=2, max_length=5)
    autocorrect: bool = Field(default=True)
    tbs: str | None = Field(default=None, max_length=32)

    @field_validator("q", "location", mode="before")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                raise ValueError("Value cannot be empty")
            return stripped
        raise TypeError("Value must be a string")

    @field_validator("gl", "hl", mode="before")
    @classmethod
    def _normalize_code(cls, value: str) -> str:
        if not isinstance(value, str):
            raise TypeError("Value must be a string")
        stripped = value.strip()
        if not stripped:
            raise ValueError("Value cannot be empty")
        return stripped.lower()

    @field_validator("tbs", mode="before")
    @classmethod
    def _sanitize_tbs(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class OrganicResult(BaseModel):
    title: str = Field(..., min_length=1)
    link: str = Field(..., min_length=1)
    snippet: str | None = None
    position: int = Field(..., ge=1)


class PageResult(BaseModel):
    page: int = Field(..., ge=1)
    searchParameters: dict[str, Any] = Field(default_factory=dict)
    organic: list[OrganicResult] = Field(default_factory=list)


class SerpSearchOutput(BaseModel):
    query: str
    pages_requested: int = Field(..., ge=1, le=10)
    pages_returned: int = Field(..., ge=0, le=10)
    location: str
    gl: str
    hl: str
    engine: str = Field(default="google")
    credits_total: int | None = Field(default=None, ge=0)
    results: list[PageResult] = Field(default_factory=list)


__all__ = [
    "SerpSearchInput",
    "OrganicResult",
    "PageResult",
    "SerpSearchOutput",
]
