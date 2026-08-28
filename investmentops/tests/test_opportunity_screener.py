from __future__ import annotations

import pytest

from investmentops.opportunity_screener import (
    _debt_score,
    _valuation_score,
    calculate_data_confidence,
    calculate_opportunity_score,
    calculate_recovery_metrics,
    calculate_trade_levels,
    calculate_trade_quality,
    classify_opportunity,
    render_opportunity_report,
)


def test_recovery_metrics_distinguish_drawdown_and_recovery() -> None:
    metrics = calculate_recovery_metrics([100, 90, 80, 88, 92])

    assert metrics["drawdown"] == pytest.approx(-0.08)
    assert metrics["distance_from_peak"] == pytest.approx(-0.08)
    assert metrics["recovery_from_low"] == pytest.approx(0.15)


def test_missing_data_reduces_confidence_without_deleting_candidate() -> None:
    confidence, missing = calculate_data_confidence(
        {"observations": 120, "sma20": 100, "volatility": 0.3, "atr14": 2}
    )

    assert 0.0 < confidence < 1.0
    assert "growth" in missing
    assert "valuation" in missing


def test_extreme_atr_does_not_score_better_than_moderate_atr() -> None:
    moderate, _ = calculate_opportunity_score(
        {"momentum_20d": 0.05, "momentum_60d": 0.10, "trend_bullish": True, "atr14_pct": 0.04}
    )
    extreme, _ = calculate_opportunity_score(
        {"momentum_20d": 0.05, "momentum_60d": 0.10, "trend_bullish": True, "atr14_pct": 0.40}
    )

    assert moderate > extreme


def test_trade_levels_offer_small_target_and_risk_exit() -> None:
    levels = calculate_trade_levels(
        {"current_price": 100, "sma20": 99, "atr14": 2}, target_pct=0.05
    )

    assert levels["entry_target"] <= 100
    assert levels["exit_target"] >= 105
    assert levels["risk_exit"] < levels["entry_target"]


def test_low_confidence_or_unreachable_return_is_no_trade() -> None:
    assert classify_opportunity(80, expected_return=0.04, data_confidence=1.0) == "NO_TRADE"
    assert classify_opportunity(80, expected_return=0.06, data_confidence=0.2) == "NO_TRADE"


def test_trade_quality_uses_stop_distance_not_annual_volatility() -> None:
    quality = calculate_trade_quality(entry_target=100, exit_target=110, risk_exit=95)

    assert quality["risk_to_stop_pct"] == pytest.approx(0.05)
    assert quality["reward_to_risk"] == pytest.approx(2.0)


def test_empty_report_explicitly_declines_to_trade() -> None:
    assert "No hay oportunidades operables" in render_opportunity_report([])


def test_valuation_score_does_not_zero_moderate_multiple() -> None:
    """Un PE razonable (15) no debe colapsar a 0 de valoración."""
    assert _valuation_score(15.0, anchor=15.0) == pytest.approx(0.5)
    assert _valuation_score(5.0, anchor=15.0) == pytest.approx(0.75)
    assert _valuation_score(30.0, anchor=15.0) == pytest.approx(1 / 3)


def test_debt_score_rewards_no_debt_and_penalizes_negative_equity() -> None:
    assert _debt_score(None) is None
    assert _debt_score(0.0) == pytest.approx(1.0)
    assert _debt_score(1.5) == pytest.approx(0.5)
    assert _debt_score(-1.0) == pytest.approx(0.1)


def test_valuation_category_differentiates_moderate_pe() -> None:
    """forward_pe 15 vs 60 deben producir valoración distinta (antes ambos eran 0)."""
    cheap, _ = calculate_opportunity_score(
        {"momentum_20d": 0.05, "trend_bullish": True, "forward_pe": 15.0}
    )
    expensive, _ = calculate_opportunity_score(
        {"momentum_20d": 0.05, "trend_bullish": True, "forward_pe": 60.0}
    )
    assert cheap > expensive