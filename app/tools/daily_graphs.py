"""
`get_daily_graphs` MCP tool.

Maps directly to the existing GET /daily-graphs REST endpoint, per the HLD's
"Scope and MCP Tools" table and the worked example in "Example:
get_daily_graphs Request and Response".
"""

# NOTE: deliberately no `from __future__ import annotations` here. FastMCP
# inspects this module's tool function signatures at registration time with
# raw `inspect.signature()` (not `typing.get_type_hints()`), so postponed
# evaluation would turn annotations into strings and break its runtime
# `issubclass(annotation, Context)` check (verified against mcp==1.12.4).

from typing import Optional

from mcp.server.fastmcp import FastMCP

from app.config.constants import TICKERS_USAGE_HINT, TOOL_GET_DAILY_GRAPHS
from app.middleware.error_handler import handle_tool_errors
from app.models.responses import DailyGraphsResponse
from app.services.api_client import SSIApiClient
from app.services.response_formatter import parse_daily_graphs_response
from app.validators.request_validator import validate_daily_graphs_request


def register(mcp: FastMCP, api_client: SSIApiClient) -> None:
    @mcp.tool(
        name=TOOL_GET_DAILY_GRAPHS,
        description=(
            "Retrieve SSi Daily Graphs data: social buzz, sentiment, their "
            "percentage changes over 1 day / 1 week / 2 weeks / 1 month, and "
            "price/sentiment alerts. " + TICKERS_USAGE_HINT
        ),
    )
    @handle_tool_errors(TOOL_GET_DAILY_GRAPHS)
    async def get_daily_graphs(
        date: str, tickers: Optional[list[str]] = None
    ) -> DailyGraphsResponse:
        """
        Args:
            date: ISO-8601 date (YYYY-MM-DD) to fetch data for.
            tickers: Stock ticker symbols, e.g. ["AAPL", "NVDA"]. Omit for all stocks.
        """
        # NOTE: the return type annotation above is load-bearing -- FastMCP
        # uses it to build the tool's structuredContent automatically. Do
        # not widen it to `dict`; see app/services/response_formatter.py.
        request = validate_daily_graphs_request(tickers=tickers, date=date)
        data = await api_client.get_daily_graphs(request.tickers, request.date)
        return parse_daily_graphs_response(data, request.tickers)
