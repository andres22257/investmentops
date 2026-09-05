"""Pruebas de los escenarios de expectativas (Fase 3, sin IA ni red)."""

import json

from investmentops.expectations import (
    ExpectationsCandidate,
    build_expectations_ai_payload,
    compute_scenarios,
    format_expectations_candidate,
    render_expectations_decision,
)


def _candidate(**overrides):
    defaults = {
        "ticker": "AAPL",
        "company_name": "Apple",
        "sector": "Technology",
        "current_price": 100.0,
        "market_cap": 1_000_000.0,
        "enterprise_value": 1_000_000.0,
        "free_cash_flow": 50_000.0,
        "fcf_years_used": 3,
        "beta": 1.0,
        "wacc": 0.08,
        "fcf_yield": 0.05,
        "implied_growth": 0.04,
        "realized_revenue_cagr": 0.06,
        "realized_net_income_cagr": 0.05,
        "realized_fcf_cagr": 0.04,
        "history_years": 5,
        "gap_revenue": -0.02,
        "gap_net_income": -0.01,
        "gap_fcf": 0.0,
        "classification": "DESCUENTO_EXPECTATIVAS",
        "sustainable_growth": 0.02,
        "profit_margin": 0.2,
        "net_income_positive": True,
        "debt_ratio": 0.3,
        "fcf_margin": 0.15,
        "revenue_growth_recent": 0.05,
        "quality_score": 0.9,
        "rsi_14": 45.0,
        "price_percentile_52w": 40.0,
        "entry_signal": "NEUTRAL",
    }
    defaults.update(overrides)
    return ExpectationsCandidate(**defaults)


def test_compute_scenarios_is_monotonic_and_has_loss():
    scenarios = compute_scenarios(_candidate(implied_growth=0.04, sustainable_growth=0.02))

    assert scenarios is not None
    assert scenarios["bear_growth"] <= scenarios["base_growth"] <= scenarios["bull_growth"]
    assert scenarios["bear_ev"] <= scenarios["base_ev"] <= scenarios["bull_ev"]
    assert scenarios["potential_loss_pct"] <= 0.0
    assert scenarios["potential_upside_pct"] >= 0.0
    assert scenarios["uncertainty_spread_pct"] >= 0.0


def test_compute_scenarios_returns_none_without_anchor():
    assert compute_scenarios(_candidate(free_cash_flow=None)) is None
    assert compute_scenarios(_candidate(implied_growth=None)) is None
    assert compute_scenarios(_candidate(wacc=None)) is None


def test_payload_has_no_buy_actions_and_has_scenarios():
    payload = build_expectations_ai_payload([_candidate()])

    rules = payload["decision_rules"]
    assert "allowed_actions" not in rules
    assert "COMPRAR" not in json.dumps(rules, ensure_ascii=False)
    assert rules.get("expectation_not_recommendation") is True
    assert payload["candidates"][0]["scenarios"] is not None


def test_render_decision_does_not_order_buy():
    text = render_expectations_decision([_candidate()])

    assert "Comprar" not in text
    assert "COMPRAR" not in text
    assert "Candidatas a revisar" in text
    assert "pérdida potencial" in text


def test_format_candidate_shows_scenarios():
    text = format_expectations_candidate(_candidate())

    assert "Escenarios:" in text
    assert "pérdida potencial" in text
