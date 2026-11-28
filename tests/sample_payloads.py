"""Trimmed copies of real SSi API responses (same shape, three stocks)."""

LAST_PULLED = {"lastPulledDate": "2026-11-27T08:30:00Z"}


def _rows(names, values):
    return [{"fields": n, **{t: v for t, v in zip(("AAPL", "NVDA", "TSLA"), values)}} for n in names]


def daily_graphs():
    names = ["one_day_st", "one_week_st"]
    change = [f"{n}_change_percent" for n in names]
    return {
        "status": True,
        "data": {
            "date": dict(LAST_PULLED),
            "social_buzz": _rows(names, (81.8, 454.0, 91.7)),
            "sentiment": _rows(names, (0.01, -0.03, 0.02)),
            "social_buzz_change": _rows(change, (5.0, -2.0, 1.0)),
            "sentiment_change": _rows(change, (0.5, 0.1, -0.4)),
            "alerts": {
                "PRICE": {
                    "preMarketAlerts": [{"stock": "TSLA", "result": "SELL"}],
                    "momentumAlerts": [],
                    "longtermMomentumAlerts": [{"stock": "NVDA", "result": "STRONG_SELL"}],
                },
                "SENTIMENT": {
                    "preMarketAlerts": [{"stock": "AAPL", "result": "BUY"}],
                    "momentumAlerts": [],
                    "longtermMomentumAlerts": [],
                },
            },
        },
    }


def stock_price():
    row = lambda d, c: {"date": d, "OHLCV": [c - 1, c + 1, c - 2, c, 1000]}  # noqa: E731
    return {
        "status": True,
        "data": {
            "date": dict(LAST_PULLED),
            "price": {
                "META": [row("2026-11-25", 609.9), row("2026-11-24", 589.8)],
                "TSLA": [row("2026-11-25", 350.0), row("2026-11-24", 345.0)],
            },
        },
    }
