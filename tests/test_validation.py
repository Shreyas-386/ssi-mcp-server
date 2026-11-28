from datetime import date, timedelta

import pytest

from app.utils.exceptions import ValidationError
from app.validators.date_validator import validate_date, validate_date_range
from app.validators.request_validator import (
    validate_daily_graphs_request,
    validate_historical_graphs_request,
    validate_stock_price_request,
)
from app.validators.ticker_validator import validate_ticker, validate_tickers


class TestTickerValidator:
    def test_valid_simple_ticker(self):
        assert validate_ticker("aapl") == "AAPL"

    def test_valid_ticker_with_class_suffix(self):
        assert validate_ticker("brk.b") == "BRK.B"

    def test_strips_whitespace(self):
        assert validate_ticker("  msft  ") == "MSFT"

    @pytest.mark.parametrize("bad_ticker", ["", "   ", "TOOLONGTICKER", "AA PL", "AA$PL", None])
    def test_rejects_invalid_tickers(self, bad_ticker):
        with pytest.raises(ValidationError):
            validate_ticker(bad_ticker)


class TestTickersValidator:
    @pytest.mark.parametrize("empty", [None, [], [""], "", "  "])
    def test_no_tickers_means_no_filter(self, empty):
        assert validate_tickers(empty) is None

    def test_normalizes_and_dedupes_in_order(self):
        assert validate_tickers(["nvda", " AMD ", "NVDA"]) == ("NVDA", "AMD")

    def test_accepts_comma_separated_string(self):
        assert validate_tickers("aapl, msft") == ("AAPL", "MSFT")

    def test_rejects_invalid_symbol_in_list(self):
        with pytest.raises(ValidationError):
            validate_tickers(["AAPL", "not a ticker"])

    def test_rejects_non_list(self):
        with pytest.raises(ValidationError):
            validate_tickers(42)

    def test_rejects_too_many(self):
        with pytest.raises(ValidationError):
            validate_tickers([f"T{chr(65 + i // 26)}{chr(65 + i % 26)}" for i in range(51)])


class TestDateValidator:
    def test_valid_past_date(self):
        assert validate_date("2026-07-22") == date(2026, 7, 22)

    def test_rejects_malformed_date(self):
        with pytest.raises(ValidationError):
            validate_date("22-07-2026")

    def test_rejects_future_date(self):
        future = (date.today() + timedelta(days=5)).isoformat()
        with pytest.raises(ValidationError):
            validate_date(future)

    def test_rejects_too_early_date(self):
        with pytest.raises(ValidationError):
            validate_date("1999-01-01")

    def test_valid_range(self):
        start, end = validate_date_range("2026-01-01", "2026-02-01")
        assert start < end

    def test_rejects_inverted_range(self):
        with pytest.raises(ValidationError):
            validate_date_range("2026-02-01", "2026-01-01")

    def test_rejects_range_exceeding_max_span(self):
        with pytest.raises(ValidationError):
            validate_date_range("2015-01-01", "2025-01-01")


class TestRequestValidators:
    def test_daily_graphs_request(self):
        req = validate_daily_graphs_request(tickers=["aapl"], date="2026-07-22")
        assert req.tickers == ("AAPL",)
        assert req.date == date(2026, 7, 22)

    @pytest.mark.parametrize("period", [60, 90])
    def test_historical_graphs_request_valid_periods(self, period):
        req = validate_historical_graphs_request(tickers=["aapl"], period=period)
        assert req.period == period

    @pytest.mark.parametrize("period", [30, 100, "60", None, True])
    def test_historical_graphs_request_rejects_invalid_periods(self, period):
        with pytest.raises(ValidationError):
            validate_historical_graphs_request(tickers=["aapl"], period=period)

    def test_stock_price_request(self):
        req = validate_stock_price_request(
            tickers=None, start_date="2026-01-01", end_date="2026-01-31"
        )
        assert req.tickers is None
        assert req.start_date == date(2026, 1, 1)
        assert req.end_date == date(2026, 1, 31)
