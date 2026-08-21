"""Tests para verificar que Free Cash Flow Yield se calcula y se envía en el payload."""

from unittest.mock import patch, MagicMock
from investmentops.core.orchestrator import _build_portfolio_summary_data


def test_fcf_yield_is_calculated_and_sent():
    """Test que fcf_yield se calcula cuando hay free_cashflow y market_cap."""
    mock_entry = MagicMock()
    mock_entry.ticker = "AAPL"
    mock_entry.score = 75.0
    mock_entry.volatility = 0.25
    mock_entry.sector = "Technology"
    mock_entry.beta = 1.2

    mock_metrics = {
        "current_price": 150.0,
        "target_mean_price": 160.0,
        "forward_pe": 25.0,
        "momentum_7d": 0.05,
        "momentum_30d": 0.10,
        "momentum_90d": 0.15,
        "volume_spike": 1.5,
        "market_cap": 2500000000000,  # $2.5T
        "revenue": 400000000000,  # $400B
        "net_income": 100000000000,  # $100B
        "debt": 50000000000,  # $50B
        "return_on_equity": 0.40,
        "quality_score": 0.80,
        "growth_score": 0.75,
        "valuation_score": 0.70,
        "current_ratio": 1.5,
        "debt_to_equity": 0.2,
        "profit_margins": 0.25,
        "free_cashflow": 80000000000,  # $80B
    }
    mock_entry.metrics = mock_metrics

    ranked_candidates = [("AAPL", 75.0)]

    with patch("investmentops.core.orchestrator._fetch_sector_news") as mock_news:
        mock_news.return_value = []

        with patch("investmentops.core.orchestrator._fetch_analyst_ratings") as mock_ratings:
            mock_ratings.return_value = {}

            payload = _build_portfolio_summary_data(
                selected=[mock_entry],
                ranked_candidates=ranked_candidates,
                actions=[],
                portfolio_cash=10000.0,
                risk_profile="balanced",
                cash_buffer=0.05,
                portfolio_value=10000.0,
                positions=[],
                holdings_list=[],
                all_entries=[mock_entry],
                universe_size=1,
                config={},
            )

            universe = payload.get("universe", [])
            first_candidate = universe[0]

            # Verificar que fcf_yield está en el payload
            assert "fcf_yield" in first_candidate

            # Verificar que fcf_yield se calculó correctamente
            # fcf_yield = free_cashflow / market_cap = 80B / 2500B = 0.032 (3.2%)
            fcf_value = first_candidate["fcf_yield"]
            assert fcf_value is not None
            assert abs(fcf_value - 0.032) < 0.001  # 3.2%


def test_fcf_yield_is_none_when_missing_data():
    """Test que fcf_yield es None cuando faltan datos."""
    mock_entry = MagicMock()
    mock_entry.ticker = "AAPL"
    mock_entry.score = 75.0
    mock_entry.volatility = 0.25
    mock_entry.sector = "Technology"
    mock_entry.beta = 1.2

    mock_metrics = {
        "current_price": 150.0,
        "target_mean_price": 160.0,
        "forward_pe": 25.0,
        "market_cap": 2500000000000,
        # Sin free_cashflow
    }
    mock_entry.metrics = mock_metrics

    ranked_candidates = [("AAPL", 75.0)]

    with patch("investmentops.core.orchestrator._fetch_sector_news") as mock_news:
        mock_news.return_value = []

        with patch("investmentops.core.orchestrator._fetch_analyst_ratings") as mock_ratings:
            mock_ratings.return_value = {}

            payload = _build_portfolio_summary_data(
                selected=[mock_entry],
                ranked_candidates=ranked_candidates,
                actions=[],
                portfolio_cash=10000.0,
                risk_profile="balanced",
                cash_buffer=0.05,
                portfolio_value=10000.0,
                positions=[],
                holdings_list=[],
                all_entries=[mock_entry],
                universe_size=1,
                config={},
            )

            universe = payload.get("universe", [])
            first_candidate = universe[0]

            # Verificar que fcf_yield está en el payload pero es None
            assert "fcf_yield" in first_candidate
            assert first_candidate["fcf_yield"] is None


def test_fcf_yield_is_in_available_metrics():
    """Test que fcf_yield está en available_metrics cuando se calcula."""
    mock_entry = MagicMock()
    mock_entry.ticker = "AAPL"
    mock_entry.score = 75.0
    mock_entry.volatility = 0.25
    mock_entry.sector = "Technology"
    mock_entry.beta = 1.2

    mock_metrics = {
        "current_price": 150.0,
        "target_mean_price": 160.0,
        "forward_pe": 25.0,
        "market_cap": 2500000000000,
        "free_cashflow": 80000000000,
    }
    mock_entry.metrics = mock_metrics

    ranked_candidates = [("AAPL", 75.0)]

    with patch("investmentops.core.orchestrator._fetch_sector_news") as mock_news:
        mock_news.return_value = []

        with patch("investmentops.core.orchestrator._fetch_analyst_ratings") as mock_ratings:
            mock_ratings.return_value = {}

            payload = _build_portfolio_summary_data(
                selected=[mock_entry],
                ranked_candidates=ranked_candidates,
                actions=[],
                portfolio_cash=10000.0,
                risk_profile="balanced",
                cash_buffer=0.05,
                portfolio_value=10000.0,
                positions=[],
                holdings_list=[],
                all_entries=[mock_entry],
                universe_size=1,
                config={},
            )

            universe = payload.get("universe", [])
            first_candidate = universe[0]

            # Verificar que fcf_yield está en available_metrics
            available_metrics = first_candidate.get("available_metrics", [])
            assert "fcf_yield" in available_metrics
