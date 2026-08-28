"""Verifica que el payload de señal de portfolio no filtre datos clave ni
reintroduzca métricas de trading de earnings de corto plazo, y que el score
de categorías preserve los ceros legítimos."""

from investmentops.core.orchestrator import (
    _build_ai_signal_payload,
    _build_portfolio_category_scores,
)
from investmentops.discovery import DiscoveryEntry


def _ranked_candidate(**overrides) -> dict:
    candidate = {
        "ticker": "AAPL",
        "score": 0.72,
        "current_price": 150.0,
        "target_price": 170.0,
        "revenue": 380_000_000_000,
        "net_income": 96_000_000_000,
        "debt": 110_000_000_000,
        "beta": 1.2,
        "volatility": 0.25,
        "sector": "Technology",
        "dividend_yield": 0.005,
        "forward_pe": 28.0,
        "return_on_equity": 1.5,
        "price_to_book": 40.0,
        "price_to_sales": 8.0,
        "revenue_growth": 0.05,
        "earnings_growth": 0.10,
        "profit_margins": 0.25,
        "operating_margins": 0.30,
        "free_cashflow": 100_000_000_000,
        "debt_to_equity": 2.0,
        "category_scores": {
            "growth": 0.6,
            "quality": 0.7,
            "valuation": 0.5,
            "momentum": 0.4,
            "risk": 0.5,
            "consistency": 0.5,
            "data_quality": 0.8,
        },
        "available_metrics": ["revenue"],
        "missing_metrics": [],
    }
    candidate.update(overrides)
    return candidate


def test_signal_payload_excludes_short_term_earnings_metrics():
    data = {
        "ranked_candidates": [_ranked_candidate()],
        "universe": [],
        "candidate_actions": [],
        "analysis_context": {"notes": []},
        "positions": [],
        "portfolio_profile": {},
        "price_recommendations": {},
        "universe_size": 1,
    }
    payload = _build_ai_signal_payload(data)
    candidate = payload["ranked_candidates"][0]

    for key in (
        "eps_beat_rate",
        "revenue_beat_rate",
        "avg_next_day_return",
        "median_next_day_return",
        "earnings_reaction_volatility",
        "num_earnings_observations",
    ):
        assert key not in candidate, f"Short-term earnings metric {key} leaked into portfolio payload"


def test_signal_payload_includes_core_fundamentals():
    data = {
        "ranked_candidates": [_ranked_candidate()],
        "universe": [],
        "candidate_actions": [],
        "analysis_context": {"notes": []},
        "positions": [],
        "portfolio_profile": {},
        "price_recommendations": {},
        "universe_size": 1,
    }
    payload = _build_ai_signal_payload(data)
    candidate = payload["ranked_candidates"][0]

    for key in ("revenue", "net_income", "debt", "beta", "volatility", "sector", "dividend_yield"):
        assert candidate.get(key) is not None, f"Missing fundamental {key}"


def test_category_scores_preserve_zero_risk_and_consistency():
    entry = DiscoveryEntry(
        ticker="AAPL",
        score=0.5,
        metrics={
            "growth_score": 0.6,
            "valuation_score": 0.5,
            "quality_score": 0.7,
            "momentum_score": 0.4,
            "risk_score": 0.0,
            "consistency_score": 0.0,
            "current_price": 150.0,
            "revenue": 100.0,
            "net_income": 10.0,
        },
    )
    scores = _build_portfolio_category_scores(entry, None)
    assert scores["risk"] == 0.0
    assert scores["consistency"] == 0.0
