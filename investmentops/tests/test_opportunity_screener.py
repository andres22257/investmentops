from __future__ import annotations

import pytest

from investmentops.opportunity_screener import (
    _convert_history_to_usd,
    _debt_score,
    _reward_to_risk_score,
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

def test_reward_to_risk_score_maps_quality():
    assert _reward_to_risk_score(None) is None
    assert _reward_to_risk_score(0.5) == pytest.approx(0.0)
    assert _reward_to_risk_score(1.0) == pytest.approx(0.5)
    assert _reward_to_risk_score(1.5) == pytest.approx(1.0)
    assert _reward_to_risk_score(2.5) == pytest.approx(1.0)  # clamp


def test_trade_quality_in_score_rewards_higher_reward_to_risk():
    low_rr, _ = calculate_opportunity_score(
        {"momentum_20d": 0.05, "trend_bullish": True, "reward_to_risk": 0.5}
    )
    high_rr, _ = calculate_opportunity_score(
        {"momentum_20d": 0.05, "trend_bullish": True, "reward_to_risk": 1.5}
    )
    assert high_rr > low_rr

def test_valuation_category_differentiates_moderate_pe() -> None:
    """forward_pe 15 vs 60 deben producir valoración distinta (antes ambos eran 0)."""
    cheap, _ = calculate_opportunity_score(
        {"momentum_20d": 0.05, "trend_bullish": True, "forward_pe": 15.0}
    )
    expensive, _ = calculate_opportunity_score(
        {"momentum_20d": 0.05, "trend_bullish": True, "forward_pe": 60.0}
    )
    assert cheap > expensive


def test_convert_history_to_usd_multiplies_ohlc(monkeypatch) -> None:
    import pandas as pd

    monkeypatch.setattr(
        "investmentops.data_layer.normalization._fetch_fx_rate",
        lambda src, tgt="USD": 1.1,
    )
    history = pd.DataFrame(
        {"Open": [10.0], "High": [12.0], "Low": [9.0], "Close": [11.0], "Volume": [100]}
    )
    out = _convert_history_to_usd(history, "EUR")
    assert out["Close"].iloc[0] == 11.0 * 1.1
    assert out["High"].iloc[0] == 12.0 * 1.1
    assert out["Volume"].iloc[0] == 100  # volumen en acciones, no se convierte


def test_convert_history_keeps_usd_unchanged() -> None:
    import pandas as pd

    history = pd.DataFrame({"Close": [11.0], "Volume": [100]})
    out = _convert_history_to_usd(history, "USD")
    assert out["Close"].iloc[0] == 11.0


def test_screen_deduplicates_cross_listings(monkeypatch) -> None:
    from investmentops.opportunity_screener import (
        OpportunityCandidate,
        screen_opportunity_candidates,
    )

    def fake_analyze(ticker, config=None):
        company = "ZTO Express (Cayman) Inc." if ticker.startswith("ZTO") else "Kinross Gold Corporation"
        score = {"ZTO": 85.0, "KGC": 82.0, "ZTOB.F": 80.0}[ticker]
        return OpportunityCandidate(
            ticker=ticker,
            company_name=company,
            current_price=10.0,
            score=score,
            classification="STRONG_OPPORTUNITY",
            horizon_days=120,
            entry_target=10.0,
            exit_target=10.5,
            extended_target=11.0,
            risk_exit=9.5,
            thesis_exit="x",
            expected_return=0.05,
            expected_risk=0.2,
            data_confidence=1.0,
            missing_metrics=(),
            metrics={"average_dollar_volume": 10_000_000.0},
        )

    monkeypatch.setattr(
        "investmentops.opportunity_screener.analyze_opportunity_ticker", fake_analyze
    )
    result = screen_opportunity_candidates(["ZTO", "KGC", "ZTOB.F"], limit=10)
    assert [candidate.ticker for candidate in result] == ["ZTO", "KGC"]


def test_screen_skips_ticker_that_raises_instead_of_crashing(monkeypatch) -> None:
    from investmentops.opportunity_screener import (
        OpportunityCandidate,
        screen_opportunity_candidates,
    )

    def fake_analyze(ticker, config=None):
        if ticker == "BROKEN":
            raise RuntimeError("Failed to perform, curl: (16)")
        return OpportunityCandidate(
            ticker=ticker,
            company_name=ticker,
            current_price=20.0,
            score=90.0,
            classification="STRONG_OPPORTUNITY",
            horizon_days=120,
            entry_target=20.0,
            exit_target=21.0,
            extended_target=22.0,
            risk_exit=19.0,
            thesis_exit="x",
            expected_return=0.05,
            expected_risk=0.2,
            data_confidence=1.0,
            missing_metrics=(),
            metrics={},
        )

    monkeypatch.setattr(
        "investmentops.opportunity_screener.analyze_opportunity_ticker", fake_analyze
    )
    result = screen_opportunity_candidates(
        ["BROKEN", "GOOD"], limit=10, config={"screening": {"min_price": 5.0}}
    )
    assert [candidate.ticker for candidate in result] == ["GOOD"]


def test_screen_skips_extreme_volatility(monkeypatch) -> None:
    from investmentops.opportunity_screener import (
        OpportunityCandidate,
        screen_opportunity_candidates,
    )

    def fake_analyze(ticker, config=None):
        return OpportunityCandidate(
            ticker=ticker,
            company_name=ticker,
            current_price=20.0,
            score=90.0,
            classification="STRONG_OPPORTUNITY",
            horizon_days=120,
            entry_target=20.0,
            exit_target=21.0,
            extended_target=22.0,
            risk_exit=19.0,
            thesis_exit="x",
            expected_return=0.05,
            expected_risk=0.2,
            data_confidence=1.0,
            missing_metrics=(),
            metrics={"volatility": 0.9} if ticker == "WILD" else {"volatility": 0.3},
        )

    monkeypatch.setattr(
        "investmentops.opportunity_screener.analyze_opportunity_ticker", fake_analyze
    )
    result = screen_opportunity_candidates(
        ["WILD", "CALM"], limit=10, config={"screening": {"min_price": 5.0}}
    )
    assert [candidate.ticker for candidate in result] == ["CALM"]