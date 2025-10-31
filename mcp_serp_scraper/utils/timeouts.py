"""Timeout and concurrency helpers."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, Awaitable, Callable, TypeVar

import anyio
from builtins import TimeoutError as BuiltinTimeoutError

from ..errors import TimeoutError as MCPTimeoutError

T = TypeVar("T")


async def run_with_timeout(operation: Awaitable[T], timeout_ms: int, description: str) -> T:
    """Run an awaitable with a timeout and convert errors to MCP-friendly exceptions."""

    timeout_seconds = timeout_ms / 1000
    try:
        with anyio.fail_after(timeout_seconds):
            return await operation
    except BuiltinTimeoutError as exc:
        raise MCPTimeoutError(f"{description} exceeded {timeout_ms}ms") from exc


class ConcurrencyLimiter:
    """A thin wrapper over anyio.Semaphore with context-manager ergonomics."""

    def __init__(self, max_concurrency: int) -> None:
        self._semaphore = anyio.Semaphore(max_concurrency)

    @asynccontextmanager
    async def reserve(self):
        async with self._semaphore:
            yield

    async def run(self, func: Callable[[], Awaitable[T]]) -> T:
        async with self._semaphore:
            return await func()


__all__ = ["run_with_timeout", "ConcurrencyLimiter"]
