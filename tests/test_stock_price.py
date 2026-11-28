"""End-to-end tests for the `get_stock_price` tool (see test_daily_graphs.py
for notes on why these go through `mcp.call_tool`)."""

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
async def test_get_stock_price_filters_to_requested_tickers(server):
    with respx.mock(base_url="https://api.ssi.test") as mock:
        mock.get(
            "/daily-graphs-stockprice",
            params={"ticker": "TSLA", "start_date": "2026-01-01", "end_date": "2026-01-31"},
        ).mock(return_value=httpx.Response(200, json=sample_payloads.stock_price()))
        content, structured = await server.call_tool(
            "get_stock_price",
            {"tickers": ["tsla"], "start_date": "2026-01-01", "end_date": "2026-01-31"},
        )

    assert list(structured["data"]["price"]) == ["TSLA"]
    assert structured["data"]["price"]["TSLA"][0]["OHLCV"][3] == 350.0
    assert content[0].type == "text"


@pytest.mark.asyncio
async def test_get_stock_price_reports_ticker_without_price_data(server):
    with respx.mock(base_url="https://api.ssi.test") as mock:
        mock.get("/daily-graphs-stockprice").mock(
            return_value=httpx.Response(200, json=sample_payloads.stock_price())
        )
        _, structured = await server.call_tool(
            "get_stock_price",
            {"tickers": ["AAPL", "META"], "start_date": "2026-01-01", "end_date": "2026-01-31"},
        )

    assert list(structured["data"]["price"]) == ["META"]
    assert structured["tickers_not_found"] == ["AAPL"]
    assert structured["available_tickers"] == ["META", "TSLA"]


@pytest.mark.asyncio
async def test_get_stock_price_rejects_inverted_range(server):
    with pytest.raises(ToolError) as exc_info:
        await server.call_tool(
            "get_stock_price",
            {"tickers": ["AAPL"], "start_date": "2026-02-01", "end_date": "2026-01-01"},
        )

    assert "validation_error" in str(exc_info.value)


@pytest.mark.asyncio
async def test_get_stock_price_rejects_range_exceeding_max_span(server):
    with pytest.raises(ToolError) as exc_info:
        await server.call_tool(
            "get_stock_price",
            {"tickers": ["AAPL"], "start_date": "2015-01-01", "end_date": "2025-01-01"},
        )

    assert "validation_error" in str(exc_info.value)


@pytest.mark.asyncio
async def test_get_stock_price_surfaces_downstream_timeout(server):
    with respx.mock(base_url="https://api.ssi.test") as mock:
        mock.get("/daily-graphs-stockprice").mock(side_effect=httpx.TimeoutException("timed out"))
        with pytest.raises(ToolError) as exc_info:
            await server.call_tool(
                "get_stock_price",
                {"tickers": ["AAPL"], "start_date": "2026-01-01", "end_date": "2026-01-31"},
            )

    assert "downstream_timeout" in str(exc_info.value)
