"""Tests para verificar que las métricas de sobrevaloración se envían en el payload de portfolio."""

from unittest.mock import patch, MagicMock
from investmentops.core.orchestrator import _build_portfolio_summary_data
from investmentops.data_layer.portfolio import PortfolioPosition


def test_portfolio_payload_includes_erp_inverse():
    """Test que el payload de portfolio incluye erp_inverse."""
    # Mock de DiscoveryEntry con métricas
    mock_entry = MagicMock()
    mock_entry.ticker = "AAPL"
    mock_entry.score = 75.0
    mock_entry.volatility = 0.25
    mock_entry.sector = "Technology"
    mock_entry.beta = 1.2

    # Mock de métricas con forward_pe
    mock_metrics = {
        "current_price": 150.0,
        "target_mean_price": 160.0,
        "forward_pe": 25.0,  # Esto se usará para calcular erp_inverse
        "momentum_7d": 0.05,
        "momentum_30d": 0.10,
        "momentum_90d": 0.15,
        "volume_spike": 1.5,
        "dividend_yield": 0.01,
        "market_cap": 2500000000000,
        "revenue": 400000000000,
        "net_income": 100000000000,
        "debt": 50000000000,
        "return_on_equity": 0.40,
        "quality_score": 0.80,
        "growth_score": 0.75,
        "valuation_score": 0.70,
        "momentum_score": 0.65,
        "risk_score": 0.50,
        "consistency_score": 0.85,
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

            # Verificar que el universo incluye las métricas
            universe = payload.get("universe", [])
            assert len(universe) > 0

            # Verificar que erp_inverse está en el payload
            first_candidate = universe[0]
            assert "erp_inverse" in first_candidate

            # Verificar que erp_inverse se calculó correctamente
            # erp = 1/25 - 0.04 = 0.04 - 0.04 = 0.0
            erp_value = first_candidate["erp_inverse"]
            assert erp_value is not None
            assert abs(erp_value - 0.0) < 0.01  # Debe ser cercano a 0


def test_portfolio_payload_includes_all_valuation_metrics():
    """Test que el payload de portfolio incluye todas las métricas de sobrevaloración."""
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
        "dividend_yield": 0.01,
        "market_cap": 2500000000000,
        "revenue": 400000000000,
        "net_income": 100000000000,
        "debt": 50000000000,
        "return_on_equity": 0.40,
        "quality_score": 0.80,
        "growth_score": 0.75,
        "valuation_score": 0.70,
        "momentum_score": 0.65,
        "risk_score": 0.50,
        "consistency_score": 0.85,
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

            # Verificar que todas las métricas de sobrevaloración están en el payload
            valuation_metrics = [
                "per_z_score",
                "erp_inverse",
                "ev_ebitda_vs_sector",
                "price_margin_divergence",
                "roic_vs_wacc",
                "rsi_weekly",
                "rsi_monthly",
                "ema_breakdown",
            ]

            for metric in valuation_metrics:
                assert metric in first_candidate, f"Missing metric: {metric}"


def test_portfolio_payload_metrics_in_available_list():
    """Test que las métricas de sobrevaloración están en la lista de available_metrics."""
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
        "dividend_yield": 0.01,
        "market_cap": 2500000000000,
        "revenue": 400000000000,
        "net_income": 100000000000,
        "debt": 50000000000,
        "return_on_equity": 0.40,
        "quality_score": 0.80,
        "growth_score": 0.75,
        "valuation_score": 0.70,
        "momentum_score": 0.65,
        "risk_score": 0.50,
        "consistency_score": 0.85,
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

            # Verificar que erp_inverse está en available_metrics
            available_metrics = first_candidate.get("available_metrics", [])
            assert "erp_inverse" in available_metrics

            # Verificar que las otras métricas están en missing_metrics (porque no se calcularon)
            missing_metrics = first_candidate.get("missing_metrics", [])
            expected_missing = [
                "per_z_score",
                "ev_ebitda_vs_sector",
                "price_margin_divergence",
                "roic_vs_wacc",
                "rsi_weekly",
                "rsi_monthly",
                "ema_breakdown",
            ]
            for metric in expected_missing:
                assert metric in missing_metrics, f"Metric {metric} should be in missing_metrics"
