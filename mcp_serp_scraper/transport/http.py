"""HTTP transport stub for future expansion."""

from __future__ import annotations

import logging

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..config import AppConfig


def create_app(config: AppConfig) -> Starlette:
    """Return a Starlette application exposing a health endpoint."""

    async def health_check(_request):
        return JSONResponse(
            {
                "status": "ok",
                "name": config.server_name,
                "version": config.server_version,
            }
        )

    return Starlette(routes=[Route("/health", health_check)])


async def serve_http(config: AppConfig, *, logger: logging.Logger) -> None:  # pragma: no cover - stub
    logger.warning(
        "HTTP transport selected but not yet implemented",
        extra={"extra_data": {"port": config.http_port}},
    )
    raise NotImplementedError("HTTP transport is not implemented for the SERP scraper")


__all__ = ["create_app", "serve_http"]
