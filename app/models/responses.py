"""
Response models.

The HLD is explicit that "Field names below are illustrative; the
authoritative schema will live in the Tool Definitions deliverable." Rather
than lock this server to a schema that may drift, these models assume
nothing about the downstream payload and pass everything the API returns
straight through via `extra="allow"`. This keeps the MCP layer thin, per the
HLD's "Key Architectural Decision": it must not reinterpret or recompute
SSi's data.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class DownstreamResponseBase(BaseModel):
    """Base for any payload passed through from a downstream SSi REST call.

    No fields are declared: the live SSi API returns ``{"status", "data"}``
    and everything is passed through via ``extra="allow"``. Declaring
    optional fields here would add misleading ``null`` keys to every
    response. When a `tickers` filter was applied, the payload also carries
    ``tickers_requested`` and, if needed, ``tickers_not_found`` /
    ``available_tickers`` (see app/services/ticker_filter.py).
    """

    model_config = ConfigDict(extra="allow")


class DailyGraphsResponse(DownstreamResponseBase):
    """Passthrough model for GET /daily-graphs responses."""


class HistoricalGraphsResponse(DownstreamResponseBase):
    """Passthrough model for GET /daily-graphs-60-90-days responses."""


class StockPriceResponse(DownstreamResponseBase):
    """Passthrough model for GET /daily-graphs-stockprice responses."""


class AvailableTickersResponse(BaseModel):
    """Stocks the SSi APIs currently cover, for the `list_available_tickers` tool."""

    sentiment_tickers: list[str]
    price_tickers: list[str]
    last_pulled_date: str | None = None


class ErrorResponse(BaseModel):
    """Structured error shape returned to MCP clients on failure."""

    error_code: str
    message: str
    details: dict[str, Any] | None = None
