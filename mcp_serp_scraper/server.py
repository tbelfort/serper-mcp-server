"""Entry point and server wiring for the SERP scraper MCP server."""

from __future__ import annotations

import anyio
import logging
from typing import Any

import mcp.types as types
from mcp.server.lowlevel.server import Server

__all__ = ["create_server", "main"]

from .config import AppConfig, load_config
from .errors import MCPServerError
from .logging import get_logger, setup_logging
from .tools import ToolContext, tool_registry
from .transport.http import serve_http
from .transport.stdio import serve_stdio
from .utils.timeouts import ConcurrencyLimiter


def create_server(config: AppConfig, limiter: ConcurrencyLimiter, logger: logging.Logger) -> Server:
    server = Server(name=config.server_name, version=config.server_version)

    tool_logger = logger.getChild("tools")
    @server.list_tools()
    async def list_tools_handler() -> types.ListToolsResult:
        tools = list(tool_registry.list_tools())
        return types.ListToolsResult(tools=tools)

    @server.call_tool()
    async def call_tool_handler(name: str, arguments: dict[str, Any] | None):
        context = ToolContext(config=config, logger=tool_logger.getChild(name), limiter=limiter)
        try:
            contents, structured = await tool_registry.call_tool(name, arguments or {}, context=context)
            return types.CallToolResult(content=contents, structuredContent=structured, isError=False)
        except MCPServerError as exc:
            tool_logger.warning(
                "tool_failed",
                extra={"extra_data": {"tool": name, "error": str(exc)}},
            )
            return exc.to_call_result()

    return server


async def _run_stdio(server: Server, logger: logging.Logger) -> None:
    await serve_stdio(server, logger=logger)


async def _run_http(config: AppConfig, logger: logging.Logger) -> None:
    await serve_http(config, logger=logger)


def main() -> None:
    config = load_config()
    setup_logging(config.log_level)
    logger = get_logger("server")

    logger.info(
        "server_starting",
        extra={
            "extra_data": {
                "name": config.server_name,
                "version": config.server_version,
                "transport": config.transport,
            }
        },
    )

    limiter = ConcurrencyLimiter(config.max_concurrency)
    server = create_server(config, limiter, logger)

    if config.transport == "http":
        anyio.run(_run_http, config, logger)
    else:
        anyio.run(_run_stdio, server, logger)


if __name__ == "__main__":  # pragma: no cover - manual execution path
    main()
