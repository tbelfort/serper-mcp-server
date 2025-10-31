"""Error types aligned with MCP JSON-RPC codes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import mcp.types as types


@dataclass(eq=False)
class MCPServerError(Exception):
    """Base class for server errors that map to JSON-RPC codes."""

    message: str
    code: int = types.INTERNAL_ERROR
    data: Optional[dict[str, Any]] = None

    def __str__(self) -> str:  # pragma: no cover - format exercised implicitly
        return self.message

    def to_call_result(self) -> types.CallToolResult:
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=self.message)],
            structuredContent=self.data,
            isError=True,
        )


class InvalidParamsError(MCPServerError):
    def __init__(self, message: str, data: Optional[dict[str, Any]] = None):
        super().__init__(message=message, code=types.INVALID_PARAMS, data=data)


class InternalServerError(MCPServerError):
    def __init__(self, message: str, data: Optional[dict[str, Any]] = None):
        super().__init__(message=message, code=types.INTERNAL_ERROR, data=data)


class TimeoutError(MCPServerError):
    def __init__(self, message: str = "Request timed out", data: Optional[dict[str, Any]] = None):
        super().__init__(message=message, code=-32001, data=data)


__all__ = [
    "MCPServerError",
    "InvalidParamsError",
    "InternalServerError",
    "TimeoutError",
]
