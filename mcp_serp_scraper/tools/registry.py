"""Tool registry and decorator utilities."""

from __future__ import annotations

import inspect
import json
import logging
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, Iterable

import mcp.types as types
from pydantic import BaseModel, ValidationError

from ..config import AppConfig
from ..errors import InvalidParamsError, InternalServerError, MCPServerError
from ..utils.timeouts import ConcurrencyLimiter, run_with_timeout
from ..utils.validation import sanitize_arguments

HandlerType = Callable[["ToolContext", BaseModel], Awaitable[BaseModel | dict[str, Any]] | BaseModel | dict[str, Any]]
FormatterType = Callable[[BaseModel], str]


@dataclass(slots=True)
class ToolDefinition:
    name: str
    description: str
    input_model: type[BaseModel]
    output_model: type[BaseModel]
    handler: HandlerType
    formatter: FormatterType | None = None
    timeout_ms: int | None = None


@dataclass(slots=True)
class ToolContext:
    config: AppConfig
    logger: logging.Logger
    limiter: ConcurrencyLimiter


class ToolRegistry:
    def __init__(self) -> None:
        self._definitions: Dict[str, ToolDefinition] = {}

    def register(
        self,
        *,
        name: str,
        description: str,
        input_model: type[BaseModel],
        output_model: type[BaseModel],
        formatter: FormatterType | None = None,
        timeout_ms: int | None = None,
    ) -> Callable[[HandlerType], HandlerType]:
        """Decorator that registers a tool handler with metadata."""

        def decorator(func: HandlerType) -> HandlerType:
            if name in self._definitions:
                raise ValueError(f"Tool '{name}' is already registered")
            self._definitions[name] = ToolDefinition(
                name=name,
                description=description,
                input_model=input_model,
                output_model=output_model,
                handler=func,
                formatter=formatter,
                timeout_ms=timeout_ms,
            )
            return func

        return decorator

    def list_tools(self) -> Iterable[types.Tool]:
        for definition in sorted(self._definitions.values(), key=lambda d: d.name):
            yield types.Tool(
                name=definition.name,
                description=definition.description,
                inputSchema=definition.input_model.model_json_schema(),
                outputSchema=definition.output_model.model_json_schema(),
            )

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        *,
        context: ToolContext,
    ) -> tuple[list[types.TextContent], dict[str, Any]]:
        definition = self._definitions.get(name)
        if not definition:
            raise InvalidParamsError(f"Unknown tool '{name}'", data={"tool": name})

        try:
            parsed_args = definition.input_model.model_validate(arguments)
        except ValidationError as exc:
            raise InvalidParamsError("Invalid parameters", data={"errors": exc.errors()}) from exc

        context.logger.debug(
            "tool_invocation",
            extra={
                "extra_data": {
                    "tool": name,
                    "arguments": sanitize_arguments(arguments),
                }
            },
        )

        async def _execute() -> dict[str, Any]:
            result = definition.handler(context, parsed_args)
            if inspect.isawaitable(result):
                result = await result  # type: ignore[assignment]
            model = definition.output_model.model_validate(result)
            return model.model_dump()

        async def _run() -> dict[str, Any]:
            async with context.limiter.reserve():
                timeout_ms = definition.timeout_ms or context.config.request_timeout_ms
                return await run_with_timeout(_execute(), timeout_ms, f"tool '{name}' execution")

        try:
            structured = await _run()
        except MCPServerError:
            raise
        except Exception as exc:
            raise InternalServerError(f"Tool '{name}' failed: {exc}") from exc

        output_model = definition.output_model.model_validate(structured)
        if definition.formatter:
            display_text = definition.formatter(output_model)
        else:
            display_text = json.dumps(structured, ensure_ascii=True, indent=2)

        context.logger.info(
            "tool_completed",
            extra={
                "extra_data": {
                    "tool": name,
                }
            },
        )

        return [types.TextContent(type="text", text=display_text)], structured

    def reset(self) -> None:
        self._definitions.clear()


tool_registry = ToolRegistry()

__all__ = ["ToolContext", "ToolRegistry", "tool_registry"]
