"""
End-to-end tests for the `get_daily_graphs` tool.

These go through `mcp.call_tool(...)`, the same path a real MCP client
invokes, so they also verify the return-type-annotation -> structuredContent
wiring described in app/services/response_formatter.py, and that validation/
downstream errors surface as `ToolError` with structured JSON text (see
app/utils/exceptions.py).
"""

import httpx
import pytest
import respx
from mcp.server.fastmcp.exceptions import ToolError

from app.server import create_server
from tests import sample_payloads


@pytest.fixture
async def server():
    mcp, client = create_server()
    yield mcp
    await client.aclose()


@pytest.mark.asyncio
async def test_get_daily_graphs_filters_to_requested_tickers(server):
    with respx.mock(base_url="https://api.ssi.test") as mock:
        mock.get("/daily-graphs").mock(
            return_value=httpx.Response(200, json=sample_payloads.daily_graphs())
        )
        content, structured = await server.call_tool(
            "get_daily_graphs", {"tickers": ["nvda"], "date": "2026-07-22"}
        )

    data = structured["data"]
    assert data["social_buzz"][1] == {"fields": "one_week_st", "NVDA": 454.0}
    assert all(set(row) == {"fields", "NVDA"} for row in data["sentiment_change"])
    assert data["alerts"]["PRICE"]["longtermMomentumAlerts"] == [
        {"stock": "NVDA", "result": "STRONG_SELL"}
    ]
    assert data["alerts"]["PRICE"]["preMarketAlerts"] == []
    assert data["date"] == sample_payloads.LAST_PULLED
    assert structured["tickers_requested"] == ["NVDA"]
    assert "tickers_not_found" not in structured
    assert content[0].type == "text"
    assert "AAPL" not in content[0].text


@pytest.mark.asyncio
async def test_get_daily_graphs_without_tickers_returns_everything(server):
    payload = sample_payloads.daily_graphs()
    with respx.mock(base_url="https://api.ssi.test") as mock:
        mock.get("/daily-graphs").mock(return_value=httpx.Response(200, json=payload))
        _, structured = await server.call_tool("get_daily_graphs", {"date": "2026-07-22"})

    assert structured == payload


@pytest.mark.asyncio
async def test_get_daily_graphs_reports_unknown_tickers(server):
    with respx.mock(base_url="https://api.ssi.test") as mock:
        mock.get("/daily-graphs").mock(
            return_value=httpx.Response(200, json=sample_payloads.daily_graphs())
        )
        _, structured = await server.call_tool(
            "get_daily_graphs", {"tickers": ["AAPL", "RELIANCE"], "date": "2026-07-22"}
        )

    assert structured["tickers_not_found"] == ["RELIANCE"]
    assert structured["available_tickers"] == ["AAPL", "NVDA", "TSLA"]
    assert structured["data"]["social_buzz"][0] == {"fields": "one_day_st", "AAPL": 81.8}


@pytest.mark.asyncio
async def test_get_daily_graphs_rejects_invalid_ticker(server):
    with pytest.raises(ToolError) as exc_info:
        await server.call_tool("get_daily_graphs", {"tickers": ["$$$"], "date": "2026-07-22"})

    assert "validation_error" in str(exc_info.value)


@pytest.mark.asyncio
async def test_get_daily_graphs_rejects_malformed_date(server):
    with pytest.raises(ToolError) as exc_info:
        await server.call_tool("get_daily_graphs", {"tickers": ["AAPL"], "date": "07/22/2026"})

    assert "validation_error" in str(exc_info.value)


@pytest.mark.asyncio
async def test_get_daily_graphs_surfaces_downstream_error(server):
    with respx.mock(base_url="https://api.ssi.test") as mock:
        mock.get("/daily-graphs").mock(return_value=httpx.Response(500))
        with pytest.raises(ToolError) as exc_info:
            await server.call_tool(
                "get_daily_graphs", {"tickers": ["AAPL"], "date": "2026-07-22"}
            )

    assert "downstream_api_error" in str(exc_info.value)
