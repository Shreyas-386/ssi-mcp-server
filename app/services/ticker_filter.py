"""
Narrows a downstream SSi response to the tickers an AI assistant asked for.

The SSi REST APIs return every tracked stock on every call (they ignore the
`ticker` query parameter), which is ~35 KB / ~10k tokens per call. When the
assistant passes `tickers`, this module removes every other stock before the
response leaves the MCP server; when it passes none, the response goes back
untouched. Values are never changed -- only whole stocks are dropped -- so
the server still performs no analytics of its own.

Downstream shapes handled (field names from the live API):

* Metric rows -- ``{"fields": "one_week_st", "AAPL": 18.9, "MSFT": 3.1, ...}``
  inside ``social_buzz``, ``sentiment`` and their ``_change`` variants.
* Price map -- ``{"price": {"META": [{"date": ..., "OHLCV": [...]}], ...}}``.
* Alert lists -- ``[{"stock": "RBLX", "result": "SELL"}, ...]``.
"""

from __future__ import annotations

from typing import Any

ROW_LABEL_KEY = "fields"
PRICE_KEY = "price"
ALERT_STOCK_KEY = "stock"


def available_tickers(payload: Any) -> list[str]:
    """Every ticker present in a downstream response, in first-seen order."""
    seen: dict[str, None] = {}

    def walk(node: Any, parent_key: str | None) -> None:
        if isinstance(node, dict):
            if ROW_LABEL_KEY in node:
                for key in node:
                    if key != ROW_LABEL_KEY:
                        seen.setdefault(key, None)
            if parent_key == PRICE_KEY:
                for key in node:
                    seen.setdefault(key, None)
            stock = node.get(ALERT_STOCK_KEY)
            if isinstance(stock, str):
                seen.setdefault(stock, None)
            for key, value in node.items():
                walk(value, key)
        elif isinstance(node, list):
            for item in node:
                walk(item, parent_key)

    walk(payload, None)
    return list(seen)


def filter_payload(payload: dict[str, Any], tickers: tuple[str, ...] | None) -> dict[str, Any]:
    """Return `payload` reduced to `tickers`, or unchanged when `tickers` is None.

    The filtered result also carries ``tickers_requested`` and, when some
    tickers are not covered by this endpoint, ``tickers_not_found`` plus
    ``available_tickers`` so the assistant can correct itself instead of
    guessing. If the payload holds no recognizable per-stock data at all, it
    is returned unchanged rather than reporting every ticker as missing.
    """
    if not tickers:
        return payload

    universe = set(available_tickers(payload))
    if not universe:
        return payload

    wanted = set(tickers)
    drop = universe - wanted

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {key: walk(value) for key, value in node.items() if key not in drop}
        if isinstance(node, list):
            return [
                walk(item)
                for item in node
                if not (isinstance(item, dict) and item.get(ALERT_STOCK_KEY) in drop)
            ]
        return node

    result = walk(payload)
    result["tickers_requested"] = list(tickers)
    missing = [t for t in tickers if t not in universe]
    if missing:
        result["tickers_not_found"] = missing
        result["available_tickers"] = sorted(universe)
    return result
