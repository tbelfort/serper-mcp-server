"""Stdio transport harness for the SERP scraper server."""

from __future__ import annotations

import logging

from mcp.server import NotificationOptions
from mcp.server import stdio as mcp_stdio
from mcp.server.lowlevel.server import Server


async def serve_stdio(server: Server, *, logger: logging.Logger) -> None:
    """Run the server over stdio transport."""

    initialization = server.create_initialization_options(notification_options=NotificationOptions())
    logger.info("starting stdio transport", extra={"extra_data": {"transport": "stdio"}})

    async with mcp_stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            initialization,
            raise_exceptions=False,
        )


__all__ = ["serve_stdio"]
