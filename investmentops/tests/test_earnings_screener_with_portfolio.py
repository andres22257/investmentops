"""Test para validar que earnings screener incluye datos del portfolio."""

from datetime import date
from unittest.mock import patch, MagicMock
from pathlib import Path
from tempfile import TemporaryDirectory

from investmentops.earnings_screener import (
    EarningsOpportunityCandidate,
    summarize_earnings_screener_with_ai,
)
from investmentops.data_layer.portfolio import PortfolioProfile, PortfolioPosition
from investmentops.ai_providers import AIProviderError


def test_earnings_screener_includes_portfolio_data_in_ai_payload() -> None:
    """Valida que el payload de IA incluya datos del portfolio actual."""
    calls: dict[str, object] = {}

    class DummyProvider:
        def complete(self, prompt: str, *, data: object | None = None):
            calls["prompt"] = prompt
            calls["data"] = data
            return type("Response", (), {"content": "Compra NVDA a $120 (entrada) | Vende a $130 (salida) | Razón: beat histórico fuerte."})()

    # Crear un portfolio de prueba con posiciones
    portfolio = PortfolioProfile(
        cash=5000.0,
        risk_profile="aggressive",
        positions=(
            PortfolioPosition(ticker="AAPL", shares=10.0, average_cost=150.0),
            PortfolioPosition(ticker="MSFT", shares=5.0, average_cost=300.0),
        ),
    )

    with patch("investmentops.earnings_screener.load_portfolio_profile", return_value=portfolio), \
         patch("investmentops.earnings_screener.load_prompt", return_value="Base prompt"), \
         patch("investmentops.earnings_screener.resolve_agent_provider", return_value=MagicMock(provider="test")), \
         patch("investmentops.earnings_screener.build_ai_provider", return_value=DummyProvider()):
        
        result = summarize_earnings_screener_with_ai(
            [
                EarningsOpportunityCandidate(
                    ticker="NVDA",
                    company_name="NVIDIA",
                    earnings_date=date(2026, 1, 14),
                    days_to_earnings=4,
                    sec_filing_days=3,
                    score=88.0,
                    classification="STRONG_OPPORTUNITY",
                    eps_beat_rate=0.9,
                    revenue_beat_rate=0.8,
                    avg_eps_surprise=0.06,
                    avg_revenue_surprise=0.05,
                    avg_next_day_return=0.05,
                    positive_next_day_rate=0.8,
                    revenue_growth=0.2,
                    eps_growth=0.3,
                    momentum=0.04,
                    volatility=0.35,
                    sector="Technology",
                    market_cap=3_000_000_000.0,
                    beat_probability=0.75,
                ),
                EarningsOpportunityCandidate(
                    ticker="AAPL",  # Ya en portfolio
                    company_name="Apple",
                    earnings_date=date(2026, 1, 15),
                    days_to_earnings=5,
                    sec_filing_days=4,
                    score=82.0,
                    classification="OPPORTUNITY",
                    eps_beat_rate=0.85,
                    revenue_beat_rate=0.80,
                    avg_eps_surprise=0.04,
                    avg_revenue_surprise=0.03,
                    avg_next_day_return=0.03,
                    positive_next_day_rate=0.75,
                    revenue_growth=0.15,
                    eps_growth=0.20,
                    momentum=0.02,
                    volatility=0.25,
                    sector="Technology",
                    market_cap=2_500_000_000.0,
                    beat_probability=0.70,
                ),
            ],
            risk_profile="aggressive",
            context_focus="corto plazo",
        )

    assert result is not None
    # Validar que el payload incluye portfolio vacío
    payload = calls["data"]
    assert isinstance(payload, dict)
    assert "portfolio_context" in payload
    assert payload["portfolio_context"]["cash_available"] == 0.0
    assert payload["portfolio_context"]["num_holdings"] == 0
    assert payload["portfolio_context"]["held_tickers"] == []
    assert "compra" in result.lower()
    
    # Validar que el payload incluye portfolio context
    payload = calls["data"]
    assert isinstance(payload, dict)
    assert "portfolio_context" in payload
    
    portfolio_context = payload["portfolio_context"]
    assert portfolio_context["cash_available"] == 5000.0
    assert portfolio_context["risk_profile"] == "aggressive"
    assert portfolio_context["num_holdings"] == 2
    assert "AAPL" in portfolio_context["held_tickers"]
    assert "MSFT" in portfolio_context["held_tickers"]
    
    # Validar que el primer oportunidad (NVDA) no está en holdings
    nvda_opp = next((opp for opp in payload["opportunities"] if opp["ticker"] == "NVDA"), None)
    assert nvda_opp is not None
    assert nvda_opp["is_current_holding"] is False
    
    # Validar que el segundo oportunidad (AAPL) sí está en holdings
    aapl_opp = next((opp for opp in payload["opportunities"] if opp["ticker"] == "AAPL"), None)
    assert aapl_opp is not None
    assert aapl_opp["is_current_holding"] is True
    
    # Validar que el prompt menciona portfolio context
    assert "contexto" in calls["prompt"].lower() or "portafolio" in calls["prompt"].lower()


def test_earnings_screener_with_empty_portfolio() -> None:
    """Valida que el earnings screener funciona sin portfolio.toml."""
    calls: dict[str, object] = {}

    class DummyProvider:
        def complete(self, prompt: str, *, data: object | None = None):
            calls["prompt"] = prompt
            calls["data"] = data
            return type("Response", (), {"content": "Esperar catalyst más claro."})()

    # Portfolio vacío
    empty_portfolio = PortfolioProfile(cash=0.0, risk_profile="balanced", positions=())

    with patch("investmentops.earnings_screener.load_portfolio_profile", return_value=empty_portfolio), \
         patch("investmentops.earnings_screener.load_prompt", return_value="Base prompt"), \
         patch("investmentops.earnings_screener.resolve_agent_provider", return_value=MagicMock(provider="test")), \
         patch("investmentops.earnings_screener.build_ai_provider", return_value=DummyProvider()):
        
        result = summarize_earnings_screener_with_ai(
            [
                EarningsOpportunityCandidate(
                    ticker="TSLA",
                    company_name="Tesla",
                    earnings_date=date(2026, 1, 20),
                    days_to_earnings=10,
                    sec_filing_days=9,
                    score=75.0,
                    classification="OPPORTUNITY",
                    eps_beat_rate=0.65,
                    revenue_beat_rate=0.60,
                    avg_eps_surprise=0.02,
                    avg_revenue_surprise=0.01,
                    avg_next_day_return=0.01,
                    positive_next_day_rate=0.60,
                    revenue_growth=0.10,
                    eps_growth=0.12,
                    momentum=0.01,
                    volatility=0.40,
                    sector="Automotive",
                    market_cap=800_000_000.0,
                    beat_probability=0.55,
                ),
            ],
            risk_profile="balanced",
            context_focus="corto plazo",
        )

    assert result is not None


def test_earnings_screener_keeps_fallback_when_ai_returns_404(capsys) -> None:
    candidate = EarningsOpportunityCandidate(
        ticker="TEST",
        company_name="Test Company",
        earnings_date=None,
        days_to_earnings=5,
        score=72.0,
        classification="OPPORTUNITY",
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_eps_surprise=None,
        avg_revenue_surprise=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=None,
        volatility=None,
    )

    with patch("investmentops.earnings_screener.load_config", return_value={}), \
         patch("investmentops.earnings_screener.load_portfolio_profile", return_value=PortfolioProfile(cash=0.0, risk_profile="balanced", positions=())), \
         patch("investmentops.earnings_screener.load_prompt", return_value="Prompt"), \
         patch("investmentops.earnings_screener.resolve_agent_provider", return_value=MagicMock(provider="openrouter")), \
         patch("investmentops.earnings_screener.build_ai_provider", side_effect=AIProviderError("OpenRouter 404: no endpoints")):
        result = summarize_earnings_screener_with_ai([candidate])

    assert "TEST" in result
    assert "La IA no está disponible" in result
    output = capsys.readouterr().out
    assert "OpenRouter 404: no endpoints" in output
    assert "Traceback" not in output
