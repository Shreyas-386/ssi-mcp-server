"""Unit tests for app/services/ticker_filter.py."""

from app.services.ticker_filter import available_tickers, filter_payload
from tests import sample_payloads


def test_available_tickers_reads_rows_prices_and_alerts():
    assert available_tickers(sample_payloads.daily_graphs()) == ["AAPL", "NVDA", "TSLA"]
    assert available_tickers(sample_payloads.stock_price()) == ["META", "TSLA"]


def test_no_tickers_returns_payload_unchanged():
    payload = sample_payloads.daily_graphs()
    assert filter_payload(payload, None) is payload


def test_filter_keeps_only_requested_stocks_and_values():
    result = filter_payload(sample_payloads.daily_graphs(), ("AAPL", "TSLA"))
    data = result["data"]
    assert data["social_buzz"][0] == {"fields": "one_day_st", "AAPL": 81.8, "TSLA": 91.7}
    assert data["alerts"]["PRICE"]["preMarketAlerts"] == [{"stock": "TSLA", "result": "SELL"}]
    assert data["alerts"]["PRICE"]["longtermMomentumAlerts"] == []
    assert "tickers_not_found" not in result


def test_filter_does_not_mutate_input():
    payload = sample_payloads.daily_graphs()
    filter_payload(payload, ("AAPL",))
    assert payload == sample_payloads.daily_graphs()


def test_unrecognized_shape_passes_through():
    payload = {"ticker": "AAPL", "score": 1}
    assert filter_payload(payload, ("AAPL",)) == payload
