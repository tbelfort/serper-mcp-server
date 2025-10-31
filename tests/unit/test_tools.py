import json
from collections import deque

import pytest

from mcp_serp_scraper.config import AppConfig
from mcp_serp_scraper.errors import InternalServerError
from mcp_serp_scraper.logging import get_logger
from mcp_serp_scraper.tools import ToolContext, tool_registry
from mcp_serp_scraper.utils.timeouts import ConcurrencyLimiter


@pytest.fixture()
def config() -> AppConfig:
    return AppConfig(
        server_name="test-server",
        server_version="0.0-test",
        transport="stdio",
        http_port=3000,
        log_level="info",
        request_timeout_ms=1000,
        max_concurrency=2,
        serper_api_key="test-key",
        inter_page_delay_ms=0,
    )


@pytest.fixture()
def limiter(config: AppConfig) -> ConcurrencyLimiter:
    return ConcurrencyLimiter(config.max_concurrency)


class DummyResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self) -> dict:
        return self._payload


class DummyClient:
    def __init__(self, responses: deque[DummyResponse], *, timeout: float):
        self._responses = responses
        self.timeout = timeout

    async def __aenter__(self) -> "DummyClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False

    async def post(self, url: str, json: dict, headers: dict) -> DummyResponse:
        try:
            return self._responses.popleft()
        except IndexError:  # pragma: no cover - defensive
            raise AssertionError("No more responses queued")


@pytest.mark.anyio
async def test_serp_search_returns_pages(monkeypatch, config: AppConfig, limiter: ConcurrencyLimiter) -> None:
    responses = deque(
        [
            DummyResponse(
                200,
                {
                    "searchParameters": {"q": "apple inc", "page": 1, "location": "United States", "engine": "google", "gl": "us"},
                    "organic": [
                        {
                            "title": "Apple",
                            "link": "https://www.apple.com/",
                            "snippet": "Explore",
                            "position": 1,
                        }
                    ],
                    "credits": 1,
                },
            ),
            DummyResponse(
                200,
                {
                    "searchParameters": {"q": "apple inc", "page": 2, "location": "United States", "engine": "google", "gl": "us"},
                    "organic": [
                        {
                            "title": "Apple - Wikipedia",
                            "link": "https://en.wikipedia.org/wiki/Apple_Inc.",
                            "snippet": "Apple Inc. is",
                            "position": 2,
                        }
                    ],
                    "credits": 1,
                },
            ),
        ]
    )

    def client_factory(*_, **kwargs):
        timeout = kwargs.get("timeout")
        return DummyClient(responses, timeout=timeout)

    monkeypatch.setattr("mcp_serp_scraper.tools.serp.httpx.AsyncClient", client_factory)

    context = ToolContext(config=config, logger=get_logger("tests.serp"), limiter=limiter)
    content, structured = await tool_registry.call_tool(
        "serp_search",
        {"q": "apple inc", "pages": 2},
        context=context,
    )

    assert structured["pages_returned"] == 2
    assert structured["credits_total"] == 2
    assert structured["results"][0]["organic"][0]["title"] == "Apple"
    assert "Apple" in content[0].text


@pytest.mark.anyio
async def test_serp_search_requires_api_key(config: AppConfig, limiter: ConcurrencyLimiter) -> None:
    config_without_key = AppConfig(
        server_name=config.server_name,
        server_version=config.server_version,
        transport=config.transport,
        http_port=config.http_port,
        log_level=config.log_level,
        request_timeout_ms=config.request_timeout_ms,
        max_concurrency=config.max_concurrency,
        serper_api_key=None,
        inter_page_delay_ms=config.inter_page_delay_ms,
    )

    context = ToolContext(config=config_without_key, logger=get_logger("tests.no-key"), limiter=limiter)

    with pytest.raises(InternalServerError):
        await tool_registry.call_tool(
            "serp_search",
            {"q": "apple inc", "pages": 1},
            context=context,
        )
