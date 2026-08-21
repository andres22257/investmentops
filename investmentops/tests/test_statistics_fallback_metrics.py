from unittest.mock import Mock, patch

from investmentops.data_providers.statistics_fallback import fetch_company_statistics
from investmentops.data_providers.alpha_vantage import AlphaVantageEarningsProvider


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