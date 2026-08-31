"""Tests unitarios (sin red) del filtro de régimen de mercado."""

from __future__ import annotations

from investmentops.core.orchestrator import _classify_market_regime


def test_risk_on_when_price_above_sma200():
    assert _classify_market_regime(5500.0, 5400.0) == "RISK_ON"


def test_risk_off_when_price_below_sma200():
    assert _classify_market_regime(5300.0, 5400.0) == "RISK_OFF"


def test_unknown_without_data():
    assert _classify_market_regime(None, 5400.0) == "UNKNOWN"
    assert _classify_market_regime(5500.0, None) == "UNKNOWN"
    assert _classify_market_regime(5500.0, 0.0) == "UNKNOWN"
