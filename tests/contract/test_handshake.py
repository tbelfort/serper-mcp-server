import json
from collections import deque

import anyio
import pytest

import mcp.types as types
from mcp.client.session import ClientSession
from mcp.server import NotificationOptions
from mcp.shared.message import SessionMessage

from mcp_serp_scraper.config import AppConfig
from mcp_serp_scraper.logging import get_logger
from mcp_serp_scraper.server import create_server
from mcp_serp_scraper.utils.timeouts import ConcurrencyLimiter


class DummyResponse:
    def __init__(self, payload: dict):
        self.status_code = 200
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self) -> dict:
        return self._payload


class DummyClient:
    def __init__(self, responses: deque[DummyResponse], *, timeout: float):
        self._responses = responses
        self.timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url: str, json: dict, headers: dict) -> DummyResponse:
        try:
            return self._responses.popleft()
        except IndexError:  # pragma: no cover - defensive guard
            raise AssertionError("No more responses queued")


@pytest.mark.anyio
async def test_initialize_list_and_call_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    responses = deque(
        [
            DummyResponse(
                {
                    "searchParameters": {
                        "q": "apple inc",
                        "page": 1,
                        "location": "United States",
                        "engine": "google",
                        "gl": "us",
                    },
                    "organic": [
                        {
                            "title": "Apple",
                            "link": "https://www.apple.com/",
                            "snippet": "Explore",
                            "position": 1,
                        }
                    ],
                    "credits": 1,
                }
            )
        ]
    )

    def client_factory(*_, **kwargs):
        timeout = kwargs.get("timeout")
        return DummyClient(responses, timeout=timeout)

    monkeypatch.setattr("mcp_serp_scraper.tools.serp.httpx.AsyncClient", client_factory)

    config = AppConfig(
        server_name="contract-test",
        server_version="1.0.0",
        transport="stdio",
        http_port=3000,
        log_level="info",
        request_timeout_ms=2000,
        max_concurrency=4,
        serper_api_key="test-key",
        inter_page_delay_ms=0,
    )

    limiter = ConcurrencyLimiter(config.max_concurrency)
    server = create_server(config, limiter, get_logger("tests.contract"))
    init_options = server.create_initialization_options(notification_options=NotificationOptions())

    client_to_server_send, client_to_server_recv = anyio.create_memory_object_stream[SessionMessage | Exception](16)
    server_to_client_send, server_to_client_recv = anyio.create_memory_object_stream[SessionMessage](16)

    async def run_server() -> None:
        await server.run(
            client_to_server_recv,
            server_to_client_send,
            init_options,
            raise_exceptions=True,
        )

    async with anyio.create_task_group() as tg:
        tg.start_soon(run_server)

        async with ClientSession(server_to_client_recv, client_to_server_send) as session:
            init_result = await session.initialize()
            assert init_result.serverInfo.name == config.server_name

            tools_result = await session.list_tools()
            tool_names = {tool.name for tool in tools_result.tools}
            assert "serp_search" in tool_names

            serp_result = await session.send_request(
                types.ClientRequest(
                    types.CallToolRequest(
                        params=types.CallToolRequestParams(name="serp_search", arguments={"q": "apple inc", "pages": 1}),
                    )
                ),
                types.CallToolResult,
            )

            assert serp_result.structuredContent is not None
            assert serp_result.structuredContent["results"][0]["organic"][0]["title"] == "Apple"

        tg.cancel_scope.cancel()
