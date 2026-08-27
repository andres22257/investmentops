from unittest.mock import Mock, patch

import pytest

from investmentops.data_providers.alpha_vantage import AlphaVantageEarningsProvider
from investmentops.data_providers.statistics_fallback import fetch_company_statistics


def test_alpha_vantage_reads_key_from_project_config():
    provider = AlphaVantageEarningsProvider(
        config={"data_providers": {"alpha_vantage": {"api_key": "configured-key"}}}
    )

    assert provider._api_key == "configured-key"


def test_statistics_fallback_uses_equity_for_debt_to_equity_and_institutions():
    response = Mock(status_code=200)
    response.json.return_value = []

    info = {
        "totalDebt": 200.0,
        "totalStockholderEquity": 1000.0,
        "percentInsiders": 0.10,
        "heldPercentInstitutions": 0.60,
    }
    ticker = Mock(info=info)

    with patch("requests.get", return_value=response), patch(
        "investmentops.data_providers.statistics_fallback.yf.Ticker", return_value=ticker
    ), patch(
        "investmentops.data_providers.statistics_fallback.AlphaVantageEarningsProvider"
    ):
        stats = fetch_company_statistics(
            "AAPL",
            config={"data_providers": {"fundamentals": {"api_key": "fake"}}},
        )

    assert stats["debt_to_equity"]["value"] == 0.2
    assert stats["institutional_percent"]["value"] == 0.60


def test_statistics_fallback_prefers_fmp_growth_and_derives_margin():
    response = Mock(status_code=200)
    response.json.side_effect = [
        [
            {"revenue": 1200, "netIncome": 120},
            {"revenue": 1000, "netIncome": 100},
        ],
        [],
        [{"price": 50, "marketCap": 6000}],
    ]

    alpha_provider = Mock()
    alpha_provider.fetch_analyst_ratings.return_value = None
    with patch("requests.get", return_value=response), patch(
        "investmentops.data_providers.statistics_fallback.yf.Ticker",
        side_effect=AssertionError("yfinance no debe sustituir datos FMP presentes"),
    ), patch(
        "investmentops.data_providers.statistics_fallback.AlphaVantageEarningsProvider",
        return_value=alpha_provider,
    ):
        stats = fetch_company_statistics(
            "AAPL",
            config={"data_providers": {"fundamentals": {"api_key": "fake"}}},
        )

    assert stats["revenue_growth"]["value"] == pytest.approx(0.2)
    assert stats["revenue_growth"]["source"] == "fmp"
    assert stats["profit_margins"] == {"value": 0.1, "source": "calculated"}
    assert stats["price_to_sales"] == {"value": 5.0, "source": "calculated"}