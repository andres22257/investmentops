# investmentops/tests/test_data_providers_yfinance.py
"""Pruebas para el proveedor de datos fundamentales basado en yfinance."""

from datetime import date, datetime, timezone
from unittest.mock import patch

import pandas as pd

from investmentops.data_layer.normalization import (
    financial_statement_from_raw,
    market_data_from_raw,
)
from investmentops.data_providers.contracts import DataProvider
from investmentops.data_providers.factory import build_fundamentals_provider
from investmentops.data_providers.yfinance import YahooFinanceFundamentalsProvider
from investmentops.data_providers.alpha_vantage import AlphaVantageEarningsProvider


class DummyTicker:
    def __init__(self, ticker: str) -> None:
        self.ticker = ticker
        self.info = {
            "symbol": ticker,
            "currency": "USD",
            "marketCap": 1_000_000_000,
            "currentPrice": 123.45,
        }
        self.balance_sheet = [
            {"date": "2024-12-31", "totalAssets": 1_000_000.0},
        ]
        self.cashflow = [
            {"date": "2024-12-31", "freeCashFlow": 200_000.0},
        ]
        self.income_stmt = [
            {"date": "2024-12-31", "totalRevenue": 800_000.0},
        ]


def test_build_fundamentals_provider_returns_yfinance_instance_for_yfinance() -> None:
    provider = build_fundamentals_provider("yfinance")

    assert isinstance(provider, YahooFinanceFundamentalsProvider)
    assert isinstance(provider, DataProvider)


@patch("investmentops.data_providers.yfinance.yf.Ticker")
def test_fetch_builds_payload_and_metadata(mock_ticker) -> None:
    mock_ticker.side_effect = lambda ticker: DummyTicker(ticker)

    provider = YahooFinanceFundamentalsProvider()
    result = provider.fetch("AAPL")

    assert result.ticker == "AAPL"
    assert result.payload["quote"]["symbol"] == "AAPL"
    assert result.metadata.source == "yfinance"
    assert result.metadata.reliability == "media"


@patch("investmentops.data_providers.yfinance.yf.Ticker")
def test_fetch_converts_dataframe_values_to_serializable_payload(mock_ticker) -> None:
    class DataFrameTicker:
        def __init__(self, ticker: str) -> None:
            self.info = {"symbol": ticker, "currency": "USD"}
            self.balance_sheet = pd.DataFrame({"date": ["2024-12-31"], "totalAssets": [1000]})
            self.cashflow = pd.DataFrame({"date": ["2024-12-31"], "freeCashFlow": [200]})
            self.income_stmt = pd.DataFrame({"date": ["2024-12-31"], "totalRevenue": [800]})

    mock_ticker.side_effect = lambda ticker: DataFrameTicker(ticker)

    provider = YahooFinanceFundamentalsProvider()
    result = provider.fetch("AAPL")

    assert result.payload["balance_sheet_statement"][0]["date"] == "2024-12-31"
    assert result.payload["cashflow_statement"][0]["freeCashFlow"] == 200
    assert result.payload["income_statement"][0]["totalRevenue"] == 800


@patch("investmentops.data_providers.yfinance.yf.Ticker")
def test_fetch_handles_dataframe_info_payload(mock_ticker) -> None:
    class DataFrameInfoTicker:
        def __init__(self, ticker: str) -> None:
            self.info = pd.DataFrame(
                [
                    {
                        "symbol": ticker,
                        "currency": "USD",
                        "marketCap": 1_000_000_000,
                        "currentPrice": 123.45,
                        "totalRevenue": 800_000.0,
                        "netIncome": 100_000.0,
                        "totalDebt": 50_000.0,
                    }
                ]
            )
            self.balance_sheet = [{"date": "2024-12-31", "totalAssets": 1_000_000.0}]
            self.cashflow = [{"date": "2024-12-31", "freeCashFlow": 200_000.0}]
            self.income_stmt = [{"date": "2024-12-31", "totalRevenue": 800_000.0}]

    mock_ticker.side_effect = lambda ticker: DataFrameInfoTicker(ticker)

    provider = YahooFinanceFundamentalsProvider()
    result = provider.fetch("AAPL")

    assert result.payload["quote"]["symbol"] == "AAPL"
    assert result.payload["quote"]["price"] == 123.45
    assert result.payload["quote"]["marketCap"] == 1_000_000_000
    assert result.payload["income_statement"][0]["revenue"] == 800_000.0


@patch("investmentops.data_providers.yfinance.yf.Ticker")
def test_fetch_and_normalize_yfinance_payload(mock_ticker) -> None:
    mock_ticker.side_effect = lambda ticker: DummyTicker(ticker)

    provider = YahooFinanceFundamentalsProvider()
    raw = provider.fetch("AAPL")

    statement = financial_statement_from_raw(raw)
    market_data = market_data_from_raw(raw)

    assert statement.revenue == 800_000.0
    assert statement.period_end == date(2024, 12, 31)
    assert market_data.price == 123.45
    timestamp = raw.payload["quote"]["timestamp"]
    expected_as_of = datetime.fromtimestamp(timestamp, tz=timezone.utc).date()
    assert market_data.as_of == expected_as_of


@patch("investmentops.data_providers.yfinance.yf.Ticker")
def test_fetch_converts_statement_values_to_quote_currency_when_needed(mock_ticker) -> None:
    class FXTicker:
        def __init__(self, ticker: str) -> None:
            self.ticker = ticker

        def history(self, *args, **kwargs):
            return pd.DataFrame({"Close": [4_000.0]}, index=[pd.Timestamp("2026-07-31")])

    class CurrencyTicker(DummyTicker):
        def __init__(self, ticker: str) -> None:
            super().__init__(ticker)
            self.info = {
                "symbol": ticker,
                "currency": "USD",
                "financialCurrency": "COP",
                "marketCap": 1_000_000_000,
                "currentPrice": 100.0,
            }
            self.income_stmt = [{"date": "2024-12-31", "totalRevenue": 4_000_000_000.0}]
            self.balance_sheet = [{"date": "2024-12-31", "totalDebt": 2_000_000_000.0}]

    def side_effect(ticker: str):
        if ticker == "USDCOP=X":
            return FXTicker(ticker)
        return CurrencyTicker(ticker)

    mock_ticker.side_effect = side_effect

    provider = YahooFinanceFundamentalsProvider()
    raw = provider.fetch("AAPL")
    statement = financial_statement_from_raw(raw)

    assert statement.revenue == 1_000_000.0
    assert statement.debt == 500_000.0


@patch("investmentops.data_providers.yfinance.yf.Ticker")
def test_fetch_historical_returns_payload_for_trend_analysis(mock_ticker) -> None:
    mock_ticker.side_effect = lambda ticker: DummyTicker(ticker)

    provider = YahooFinanceFundamentalsProvider()
    raw = provider.fetch_historical("AAPL")

    assert raw.payload["income_statement"][0]["revenue"] == 800_000.0
    assert raw.payload["balance_sheet_statement"][0]["debt"] == 0.0


@patch("investmentops.data_providers.alpha_vantage.requests.get")
def test_alpha_vantage_fetch_returns_normalizable_payload(mock_get) -> None:
    responses = {
        "INCOME_STATEMENT": {"annualReports": [{"fiscalDateEnding": "2025-12-31", "totalRevenue": "800", "netIncome": "100"}]},
        "BALANCE_SHEET": {"annualReports": [{"fiscalDateEnding": "2025-12-31", "totalLiabilities": "500"}]},
        "OVERVIEW": {"Symbol": "AAPL", "MarketCapitalization": "2000"},
        "GLOBAL_QUOTE": {"Global Quote": {"05. price": "150"}},
    }

    def response(url, *, params, **kwargs):
        result = type("Response", (), {})()
        result.status_code = 200
        result.json = lambda: responses[params["function"]]
        result.raise_for_status = lambda: None
        return result

    mock_get.side_effect = response
    raw = AlphaVantageEarningsProvider(api_key="fake-key").fetch("AAPL")

    assert financial_statement_from_raw(raw).revenue == 800.0
    assert market_data_from_raw(raw).price == 150.0
    assert market_data_from_raw(raw).market_cap == 2000.0
