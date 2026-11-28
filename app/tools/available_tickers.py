"""
`list_available_tickers` MCP tool.

Tells the AI assistant which stocks SSi actually covers, read live from the
downstream responses. Assistants use it to turn sector/theme questions
("semiconductor stocks", "EV makers") into a concrete `tickers` list for the
data tools, instead of guessing symbols SSi does not track or pulling every
stock. It adds no data of its own: the lists are just the tickers present in
the existing SSi API responses.
"""

# NOTE: deliberately no `from __future__ import annotations` here -- see the
# comment in app/tools/daily_graphs.py for why.

import asyncio
from datetime import date, timedelta

from mcp.server.fastmcp import FastMCP

from app.config.constants import TOOL_LIST_AVAILABLE_TICKERS
from app.middleware.error_handler import handle_tool_errors
from app.models.responses import AvailableTickersResponse
from app.services.api_client import SSIApiClient
from app.services.response_formatter import build_available_tickers_response

# Window used only to make the stock-price request valid; the downstream API
# currently returns its own fixed recent window regardless.
_PRICE_LOOKBACK_DAYS = 30


async def fetch_available_tickers(api_client: SSIApiClient) -> AvailableTickersResponse:
    today = date.today()
    graphs, prices = await asyncio.gather(
        api_client.get_daily_graphs(None, today),
        api_client.get_stock_price(None, today - timedelta(days=_PRICE_LOOKBACK_DAYS), today),
    )
    return build_available_tickers_response(graphs, prices)


def register(mcp: FastMCP, api_client: SSIApiClient) -> None:
    @mcp.tool(
        name=TOOL_LIST_AVAILABLE_TICKERS,
        description=(
            "List the stock tickers SSi covers: `sentiment_tickers` (usable with "
            "get_daily_graphs and get_daily_graphs_60_90_days) and `price_tickers` "
            "(usable with get_stock_price). Call this first when the user asks about "
            "a sector, industry or theme rather than naming tickers, then pass the "
            "matching tickers to the data tools."
        ),
    )
    @handle_tool_errors(TOOL_LIST_AVAILABLE_TICKERS)
    async def list_available_tickers() -> AvailableTickersResponse:
        return await fetch_available_tickers(api_client)
