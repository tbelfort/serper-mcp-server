"""Serper.dev-backed SERP scraping tool."""

from __future__ import annotations

import json
import logging
from typing import Any

import anyio
import httpx

from ..config import AppConfig
from ..errors import InternalServerError, TimeoutError
from ..schemas import OrganicResult, PageResult, SerpSearchInput, SerpSearchOutput
from ..utils.validation import redact_mapping
from .registry import tool_registry, ToolContext

SERPER_ENDPOINT = "https://google.serper.dev/search"


def _build_headers(config: AppConfig) -> dict[str, str]:
    if not config.serper_api_key:
        raise InternalServerError(
            "SERPER_API_KEY is not configured; set it in the environment before calling this tool.",
            data={"hint": "Set SERPER_API_KEY to a valid Serper.dev API key"},
        )
    return {
        "X-API-KEY": config.serper_api_key,
        "Content-Type": "application/json",
    }


def _build_payload(params: SerpSearchInput, page: int) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "q": params.q,
        "location": params.location,
        "page": page,
        "gl": params.gl,
        "hl": params.hl,
    }
    if params.autocorrect is not None:
        payload["autocorrect"] = params.autocorrect
    if params.tbs:
        payload["tbs"] = params.tbs
    return payload


def _normalize_organic(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for idx, entry in enumerate(entries, start=1):
        title = entry.get("title")
        link = entry.get("link")
        if not title or not link:
            continue
        position = entry.get("position")
        try:
            position_value = int(position) if position is not None else idx
        except (TypeError, ValueError):
            position_value = idx
        normalized.append(
            {
                "title": title,
                "link": link,
                "snippet": entry.get("snippet"),
                "position": position_value,
            }
        )
    return normalized


async def _fetch_page(
    client: httpx.AsyncClient,
    *,
    payload: dict[str, Any],
    headers: dict[str, str],
    page: int,
    logger: logging.Logger,
) -> tuple[PageResult, int | None]:
    try:
        response = await client.post(SERPER_ENDPOINT, json=payload, headers=headers)
    except httpx.TimeoutException as exc:  # pragma: no cover - exercised via tool tests
        raise TimeoutError(
            message="Serper request timed out",
            data={"page": page},
        ) from exc
    except httpx.RequestError as exc:  # pragma: no cover - difficult to trigger reliably in unit tests
        raise InternalServerError(
            f"Serper request failed for page {page}: {exc.__class__.__name__}",
            data={"page": page},
        ) from exc

    if response.status_code >= 400:
        truncated_body = response.text[:200]
        error_detail: str | None = None
        try:
            error_payload = response.json()
            # Serper commonly returns {"message": "..."} on auth errors.
            if isinstance(error_payload, dict):
                message_value = error_payload.get("message") or error_payload.get("error")
                if isinstance(message_value, str):
                    error_detail = message_value.strip()
        except json.JSONDecodeError:
            error_detail = truncated_body.strip() or None

        logger.error(
            "serper_error_response",
            extra={
                "extra_data": {
                    "status_code": response.status_code,
                    "page": page,
                    "reason": error_detail,
                }
            },
        )

        message_suffix = f": {error_detail}" if error_detail else ""
        raise InternalServerError(
            f"Serper returned {response.status_code} for page {page}{message_suffix}",
            data={
                "page": page,
                "location": payload.get("location"),
                "gl": payload.get("gl"),
                "hl": payload.get("hl"),
                "response": truncated_body,
                "reason": error_detail,
            },
        )

    try:
        data = response.json()
    except json.JSONDecodeError as exc:
        raise InternalServerError(
            "Serper response was not valid JSON",
            data={"page": page},
        ) from exc

    search_parameters = data.get("searchParameters") or {}
    organic_entries = data.get("organic") or []
    organic_payload = _normalize_organic(organic_entries)
    page_result = PageResult(
        page=page,
        searchParameters=search_parameters,
        organic=[OrganicResult(**item) for item in organic_payload],
    )

    credits_raw = data.get("credits")
    credits = None
    if isinstance(credits_raw, int) and credits_raw >= 0:
        credits = credits_raw

    return page_result, credits


def _format_structured(output: SerpSearchOutput) -> str:
    redacted = redact_mapping(output.model_dump())
    return json.dumps(redacted, ensure_ascii=True, indent=2)


@tool_registry.register(
    name="serp_search",
    description="Fetch up to 10 pages of Google SERP results using Serper.dev.",
    input_model=SerpSearchInput,
    output_model=SerpSearchOutput,
    formatter=_format_structured,
)
async def serp_search(context: ToolContext, params: SerpSearchInput) -> SerpSearchOutput:
    api_key = context.config.serper_api_key
    if not api_key:
        context.logger.warning(
            "serper_api_key_missing",
            extra={"extra_data": {"hint": "Set SERPER_API_KEY before invoking serp_search"}},
        )
    else:
        context.logger.debug(
            "serper_api_key_loaded",
            extra={
                "extra_data": {
                    "prefix": api_key[:4],
                    "length": len(api_key),
                }
            },
        )

    headers = _build_headers(context.config)
    timeout_seconds = context.config.request_timeout_ms / 1000
    delay_seconds = context.config.inter_page_delay_ms / 1000 if context.config.inter_page_delay_ms else 0

    context.logger.info(
        "serp_search_start",
        extra={
            "extra_data": {
                "pages": params.pages,
                "location": params.location,
                "query_length": len(params.q),
            }
        },
    )

    results: list[PageResult] = []
    credits_collected: list[int] = []

    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        for page in range(1, params.pages + 1):
            payload = _build_payload(params, page)
            page_result, credits = await _fetch_page(
                client,
                payload=payload,
                headers=headers,
                page=page,
                logger=context.logger,
            )
            results.append(page_result)
            if credits is not None:
                credits_collected.append(credits)

            context.logger.debug(
                "serp_page_fetched",
                extra={"extra_data": {"page": page, "results": len(page_result.organic)}},
            )

            if delay_seconds and page < params.pages:
                await anyio.sleep(delay_seconds)

    credits_total = sum(credits_collected) if credits_collected else None

    output = SerpSearchOutput(
        query=params.q,
        pages_requested=params.pages,
        pages_returned=len(results),
        location=params.location,
        gl=params.gl,
        hl=params.hl,
        engine="google",
        credits_total=credits_total,
        results=results,
    )

    context.logger.info(
        "serp_search_complete",
        extra={
            "extra_data": {
                "pages_returned": len(results),
                "credits_total": credits_total,
            }
        },
    )

    return output
