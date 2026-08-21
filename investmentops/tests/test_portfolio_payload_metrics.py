"""Tests para verificar que las métricas de sobrevaloración se envían en el payload de portfolio."""

from unittest.mock import patch, MagicMock
from investmentops.core.orchestrator import _build_ai_signal_payload, _build_portfolio_summary_data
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


def test_ai_signal_payload_preserves_news_and_ratings():
    payload = _build_ai_signal_payload(
        {
            "analysis_context": {},
            "ranked_candidates": [
                {
                    "ticker": "AAPL",
                    "sector_news": {"count": 1, "headlines": ["Headline"]},
                    "company_news": [{"title": "Company event", "source": "fmp"}],
                    "analyst_ratings": {"target_mean_price": 180.0},
                }
            ],
            "universe": [],
        }
    )

    candidate = payload["ranked_candidates"][0]
    assert candidate["sector_news"]["count"] == 1
    assert candidate["company_news"][0]["source"] == "fmp"
    assert candidate["analyst_ratings"]["target_mean_price"] == 180.0
    assert payload["analysis_context"]["analyst_ratings_available"] is True
    assert payload["analysis_context"]["sector_news_available"] is True


def test_ai_signal_payload_preserves_peak_and_valuation_metrics():
    data = {
        "analysis_context": {},
        "ranked_candidates": [
            {
                "ticker": "KGC",
                "current_price": 20.0,
                "forward_pe": 28.0,
                "per_z_score": 2.2,
                "erp_inverse": -0.01,
                "price_margin_divergence": 0.35,
                "roic_vs_wacc": -0.02,
                "rsi_weekly": 82.0,
                "rsi_monthly": 78.0,
                "current_percentile": 93.0,
                "position_classification": "EXPENSIVE",
                "momentum_7d": 0.18,
                "momentum_30d": 0.22,
                "momentum_90d": 0.30,
            }
        ],
        "universe": [],
    }

    candidate = _build_ai_signal_payload(data)["ranked_candidates"][0]

    assert candidate["per_z_score"] == 2.2
    assert candidate["erp_inverse"] == -0.01
    assert candidate["price_margin_divergence"] == 0.35
    assert candidate["rsi_weekly"] == 82.0
    assert candidate["current_percentile"] == 93.0
    assert candidate["position_classification"] == "EXPENSIVE"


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
    """Test que las métricas de sobrevaloración se calculan y están en el payload."""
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
        "roic": 0.12,  # Agregar ROIC para probar roic_vs_wacc
        "debt_to_equity": 0.2,  # Agregar debt_to_equity para WACC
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
            all_valuation_metrics = [
                "per_z_score",
                "erp_inverse",
                "ev_ebitda_vs_sector",
                "price_margin_divergence",
                "roic_vs_wacc",
                "rsi_weekly",
                "rsi_monthly",
                "ema_breakdown",
            ]

            for metric in all_valuation_metrics:
                assert metric in first_candidate, f"Missing metric: {metric}"

            # Verificar que erp_inverse se calculó
            assert first_candidate["erp_inverse"] is not None

            # Verificar que roic_vs_wacc se calculó (con datos de ROIC y debt_to_equity)
            assert first_candidate["roic_vs_wacc"] is not None
