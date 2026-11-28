"""Ticker symbol validation.

Kept isolated from date/request validation so it can be reused (and unit
tested) independently, and so tightening the ticker rules later doesn't risk
touching unrelated validation logic.
"""

from __future__ import annotations

import re

from app.config.constants import MAX_TICKERS_PER_REQUEST, TICKER_MAX_LENGTH, TICKER_PATTERN
from app.utils.exceptions import ValidationError

_TICKER_RE = re.compile(TICKER_PATTERN)


def validate_ticker(ticker: str) -> str:
    """Validate and normalize a ticker symbol.

    Returns the normalized (uppercased, trimmed) ticker on success.
    Raises ValidationError with a client-safe message on failure.
    """
    if ticker is None or not isinstance(ticker, str):
        raise ValidationError("Field 'ticker' is required and must be a string.")

    normalized = ticker.strip().upper()

    if not normalized:
        raise ValidationError("Field 'ticker' must not be empty.")

    if len(normalized) > TICKER_MAX_LENGTH:
        raise ValidationError(
            f"Field 'ticker' must be at most {TICKER_MAX_LENGTH} characters.",
            details={"ticker": ticker},
        )

    if not _TICKER_RE.match(normalized):
        raise ValidationError(
            "Field 'ticker' must be a valid ticker symbol, e.g. 'AAPL' or 'BRK.B'.",
            details={"ticker": ticker},
        )

    return normalized


def validate_tickers(tickers: list[str] | str | None) -> tuple[str, ...] | None:
    """Validate an optional list of ticker symbols.

    Returns None when no tickers were given (meaning "return every stock"),
    otherwise a de-duplicated tuple of normalized tickers in request order.
    A single comma-separated string ("AAPL, MSFT") is also accepted, since
    some AI assistants send lists that way.
    """
    if tickers is None:
        return None

    if isinstance(tickers, str):
        raw = [part for part in tickers.split(",")]
    elif isinstance(tickers, (list, tuple)):
        raw = list(tickers)
    else:
        raise ValidationError(
            "Field 'tickers' must be a list of ticker symbols, e.g. ['AAPL', 'MSFT']."
        )

    raw = [t for t in raw if not (isinstance(t, str) and not t.strip())]
    if not raw:
        return None

    if len(raw) > MAX_TICKERS_PER_REQUEST:
        raise ValidationError(
            f"Field 'tickers' must contain at most {MAX_TICKERS_PER_REQUEST} symbols; "
            "omit it to get every stock.",
            details={"count": len(raw)},
        )

    normalized: list[str] = []
    for ticker in raw:
        value = validate_ticker(ticker)
        if value not in normalized:
            normalized.append(value)
    return tuple(normalized)
