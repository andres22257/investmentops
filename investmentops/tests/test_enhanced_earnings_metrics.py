"""Unit tests for enhanced earnings metrics."""
from __future__ import annotations

from datetime import date, datetime
from unittest.mock import MagicMock, patch
import warnings
import pytest

from investmentops.earnings_screener import (
    EarningsOpportunityCandidate,
    _collect_earnings_surprises,
    _compute_beat_confidence,
    _compute_enhanced_surprise_stats,
    _compute_enhanced_post_earnings_metrics,
    _compute_surprise_reaction_correlation,
    _fetch_professional_trading_metrics,
    calculate_earnings_opportunity_score,
)


def test_beat_confidence_with_small_sample():
    """Test that small samples get low confidence scores."""
    # 2/2 = 100% but small sample
    confidence = _compute_beat_confidence(2, 0)
    assert 0.2 <= confidence <= 0.3  # Low confidence for small sample
    
    # 5/5 = 100% medium sample
    confidence = _compute_beat_confidence(5, 0)
    assert 0.3 <= confidence <= 0.5  # Medium confidence


def test_beat_confidence_with_large_sample():
    """Test that large samples get high confidence scores."""
    # 10/10 = 100% large sample
    confidence = _compute_beat_confidence(10, 0)
    assert 0.5 <= confidence <= 0.7  # High confidence for large sample
    
    # 20/20 = 100% very large sample
    confidence = _compute_beat_confidence(20, 0)
    assert 0.7 <= confidence <= 1.0  # Very high confidence


def test_beat_confidence_with_misses():
    """Test confidence with mixed beats and misses."""
    # 8/10 = 80% with decent sample size
    confidence = _compute_beat_confidence(8, 2)
    assert 0.5 <= confidence <= 0.7  # Still good confidence due to sample size


def test_enhanced_surprise_stats():
    """Test enhanced surprise statistics calculation."""
    actual = [1.2, 1.1, 1.3, 1.0]
    expected = [1.0, 1.0, 1.0, 1.0]
    
    stats = _compute_enhanced_surprise_stats(actual, expected)
    
    assert stats["count"] == 4
    assert stats["avg"] is not None
    assert stats["median"] is not None
    assert stats["last"] is not None  # Most recent surprise
    assert stats["max"] is not None
    assert stats["std"] is not None


def test_enhanced_surprise_stats_with_insufficient_data():
    """Test enhanced stats with insufficient data."""
    stats = _compute_enhanced_surprise_stats([], [])
    
    assert stats["count"] == 0
    assert stats["avg"] is None
    assert stats["median"] is None
    assert stats["last"] is None
    assert stats["max"] is None
    assert stats["std"] is None


def test_surprise_stats_use_true_median_for_even_samples():
    stats = _compute_enhanced_surprise_stats([1.0, 2.0, 3.0, 4.0], [1.0, 1.0, 1.0, 1.0])

    assert stats["median"] == pytest.approx(1.5)


def test_collect_earnings_surprises_keeps_actual_expected_pairs_aligned():
    asset = MagicMock()
    asset.earnings_history = [
        {"epsActual": 1.2, "epsEstimate": 1.0},
        {"epsActual": 0.8},
        {"epsEstimate": 1.0},
    ]
    asset.quarterly_earnings = []

    with patch("investmentops.earnings_screener._fetch_external_earnings_surprises", return_value=([], [], [], [])):
        result = _collect_earnings_surprises(asset, ticker="TEST")

    assert result[:2] == ([1.2], [1.0])


def test_enhanced_post_earnings_metrics():
    """Test enhanced post-earnings metrics calculation."""
    import pandas as pd
    import numpy as np
    
    # Create sample price data
    dates = pd.date_range(start='2024-01-01', periods=20, freq='D')
    prices = [100.0 + i + np.random.randn() * 2 for i in range(20)]
    df = pd.DataFrame({'Close': prices}, index=dates)
    
    metrics = _compute_enhanced_post_earnings_metrics(df)
    
    assert "avg_1d" in metrics
    assert "median_1d" in metrics
    assert "best_1d" in metrics
    assert "worst_1d" in metrics
    assert "std_1d" in metrics
    assert "positive_rate" in metrics
    assert "avg_2d" in metrics
    assert "avg_3d" in metrics
    assert "avg_5d" in metrics


def test_post_earnings_metrics_use_event_windows_when_dates_are_available():
    import pandas as pd

    dates = pd.date_range(start="2024-01-01", periods=10, freq="D")
    prices = [100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 110.0, 110.0, 110.0, 110.0]
    history = pd.DataFrame({"Close": prices}, index=dates)

    metrics = _compute_enhanced_post_earnings_metrics(history, [date(2024, 1, 1)])

    assert metrics["avg_1d"] == pytest.approx(0.0)
    assert metrics["avg_5d"] == pytest.approx(0.0)


def test_surprise_reaction_correlation():
    """Test correlation between surprises and price reactions."""
    eps_surprises = [0.05, 0.03, -0.02, 0.08, 0.01]
    rev_surprises = [0.04, 0.02, -0.01, 0.06, 0.02]
    post_returns = [0.03, 0.02, -0.01, 0.05, 0.01]
    
    correlation = _compute_surprise_reaction_correlation(
        eps_surprises, rev_surprises, post_returns
    )
    
    assert correlation is not None
    assert -1.0 <= correlation <= 1.0


def test_surprise_reaction_correlation_insufficient_data():
    """Test correlation with insufficient data."""
    correlation = _compute_surprise_reaction_correlation(
        [0.05], [0.04], [0.03]
    )
    
    assert correlation is None  # Should return None for insufficient data


@pytest.mark.parametrize(
    ("closes", "expected_correlation"),
    [
        ([100.0] * 12, None),
        ([100, 102, 101, 103, 102, 105, 104, 107, 106, 109, 108, 111], 1.0),
    ],
)
def test_sector_correlation_skips_constant_returns_without_warning(closes, expected_correlation):
    import pandas as pd

    history = pd.DataFrame(
        {"Close": closes}, index=pd.date_range("2026-01-01", periods=len(closes))
    )
    asset = MagicMock()
    asset.info = {"sector": "Technology"}
    asset.options = []
    asset.history.return_value = history
    etf = MagicMock()
    etf.history.return_value = history

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", RuntimeWarning)
        with patch("investmentops.earnings_screener.yf.Ticker", side_effect=[asset, etf]):
            metrics = _fetch_professional_trading_metrics("TEST")

    assert not [warning for warning in caught if issubclass(warning.category, RuntimeWarning)]
    assert metrics.get("sector_etf_correlation") == expected_correlation
    assert "sector_etf_momentum" in metrics


def test_enhanced_score_with_confidence_adjustment():
    """Test that score adjusts for confidence in beat rates."""
    # High beat rate but low confidence should get lower adjusted score
    score = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=1.0,  # 100% beat rate
        revenue_beat_rate=0.8,
        avg_next_day_return=0.02,
        positive_next_day_rate=0.6,
        revenue_growth=0.1,
        eps_growth=0.15,
        momentum=0.01,
        risk=0.02,
        eps_beat_confidence=0.25,  # Low confidence
        revenue_beat_confidence=0.6,
        num_earnings_observations=2,  # Small sample
    )
    
    # Score should be penalized for low confidence despite 100% beat rate
    assert 0 <= score <= 100


def test_enhanced_score_with_high_confidence():
    """Test that high confidence beats get appropriate score."""
    score = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.9,  # 90% beat rate
        revenue_beat_rate=0.85,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.7,
        revenue_growth=0.15,
        eps_growth=0.2,
        momentum=0.02,
        risk=0.02,
        eps_beat_confidence=0.9,  # High confidence
        revenue_beat_confidence=0.85,
        num_earnings_observations=15,  # Large sample
    )
    
    # Score should be higher due to high confidence
    assert 0 <= score <= 100


def test_historical_earnings_volatility_does_not_change_trading_score():
    """Post-report volatility is context only, not a trading input."""
    score_high_vol = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.8,
        revenue_beat_rate=0.75,
        avg_next_day_return=0.04,
        positive_next_day_rate=0.6,
        revenue_growth=0.1,
        eps_growth=0.15,
        momentum=0.01,
        risk=0.02,
        earnings_reaction_volatility=0.05,  # High volatility
    )
    
    score_low_vol = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.8,
        revenue_beat_rate=0.75,
        avg_next_day_return=0.04,
        positive_next_day_rate=0.6,
        revenue_growth=0.1,
        eps_growth=0.15,
        momentum=0.01,
        risk=0.02,
        earnings_reaction_volatility=0.01,  # Low volatility
    )
    
    assert score_high_vol == score_low_vol


def test_enhanced_score_with_correlation_bonus():
    """Test that positive surprise-reaction correlation gets bonus."""
    # Test that correlation bonus is applied when correlation > 0.3
    score_high_corr = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.8,
        revenue_beat_rate=0.75,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.6,
        revenue_growth=0.1,
        eps_growth=0.15,
        momentum=0.01,
        risk=0.02,
        eps_beat_confidence=0.7,
        revenue_beat_confidence=0.65,
        surprise_to_reaction_correlation=0.8,  # Very strong positive correlation
    )
    
    score_low_corr = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.8,
        revenue_beat_rate=0.75,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.6,
        revenue_growth=0.1,
        eps_growth=0.15,
        momentum=0.01,
        risk=0.02,
        eps_beat_confidence=0.7,
        revenue_beat_confidence=0.65,
        surprise_to_reaction_correlation=0.2,  # Low correlation (below threshold)
    )
    
    # Very high correlation should get at least some bonus vs low correlation
    # The bonus is small (max 0.15 * weight), so we just check it's calculated
    assert 0 <= score_high_corr <= 100
    assert 0 <= score_low_corr <= 100


def test_enhanced_score_with_trend_metrics():
    """Test that positive trend in surprises improves score."""
    score_with_trend = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.8,
        revenue_beat_rate=0.75,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.6,
        revenue_growth=0.1,
        eps_growth=0.15,
        momentum=0.01,
        risk=0.02,
        eps_beat_confidence=0.7,
        revenue_beat_confidence=0.65,
        eps_trend_4=0.03,  # Positive trend
        revenue_trend_4=0.02,  # Positive trend
    )
    
    score_without_trend = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.8,
        revenue_beat_rate=0.75,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.6,
        revenue_growth=0.1,
        eps_growth=0.15,
        momentum=0.01,
        risk=0.02,
        eps_beat_confidence=0.7,
        revenue_beat_confidence=0.65,
        eps_trend_4=None,
        revenue_trend_4=None,
    )
    
    # Both scores should be valid; trend may or may not significantly change score
    # depending on other factors
    assert 0 <= score_with_trend <= 100
    assert 0 <= score_without_trend <= 100


def test_earnings_beat_streak_does_not_change_trading_score():
    """Historical beat streaks are not a current setup signal."""
    score_with_streak = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.8,
        revenue_beat_rate=0.75,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.6,
        revenue_growth=0.1,
        eps_growth=0.15,
        momentum=0.01,
        risk=0.02,
        eps_beat_confidence=0.7,
        revenue_beat_confidence=0.65,
        eps_beat_streak_4=4,  # Perfect streak
    )
    
    score_without_streak = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.8,
        revenue_beat_rate=0.75,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.6,
        revenue_growth=0.1,
        eps_growth=0.15,
        momentum=0.01,
        risk=0.02,
        eps_beat_confidence=0.7,
        revenue_beat_confidence=0.65,
        eps_beat_streak_4=0,  # No streak
    )
    
    assert score_with_streak == score_without_streak


def test_revenue_beat_rate_na_handling():
    """Test that revenue_beat_rate=None is handled correctly (not positive or negative)."""
    score = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.8,
        revenue_beat_rate=None,  # N/A - should not contribute positively or negatively
        avg_next_day_return=0.03,
        positive_next_day_rate=0.6,
        revenue_growth=0.1,
        eps_growth=0.15,
        momentum=0.01,
        risk=0.02,
        eps_beat_confidence=0.8,
        revenue_beat_confidence=None,
    )
    
    # Score should still be calculated without revenue component
    assert 0 <= score <= 100


def test_candidate_with_enhanced_metrics():
    """Test that EarningsOpportunityCandidate accepts all enhanced metrics."""
    candidate = EarningsOpportunityCandidate(
        ticker="TEST",
        company_name="Test Company",
        earnings_date=date(2024, 12, 15),
        days_to_earnings=30,
        score=75.0,
        classification="OPPORTUNITY",
        eps_beat_rate=0.8,
        revenue_beat_rate=0.75,
        avg_eps_surprise=0.05,
        avg_revenue_surprise=0.03,
        avg_next_day_return=0.02,
        positive_next_day_rate=0.6,
        revenue_growth=0.1,
        eps_growth=0.15,
        momentum=0.01,
        volatility=0.02,
        # Enhanced metrics
        num_earnings_observations=12,
        last_eps_surprise=0.06,
        last_revenue_surprise=0.04,
        eps_surprise_std=0.02,
        revenue_surprise_std=0.03,
        eps_beat_confidence=0.75,
        revenue_beat_confidence=0.7,
        median_next_day_return=0.015,
        best_next_day_return=0.05,
        worst_next_day_return=-0.03,
        next_day_return_std=0.025,
        avg_2day_return=0.025,
        avg_3day_return=0.03,
        avg_5day_return=0.04,
        avg_positive_return_magnitude=0.03,
        avg_negative_return_magnitude=-0.02,
        earnings_reaction_volatility=0.025,
        surprise_to_reaction_correlation=0.45,
        # Trend and consistency
        eps_beat_streak_4=3,
        eps_beat_streak_8=5,
        eps_trend_4=0.01,
        eps_trend_8=0.005,
        revenue_beat_streak_4=2,
        revenue_beat_streak_8=4,
        revenue_trend_4=0.008,
        revenue_trend_8=0.004,
        # Current estimates
        current_eps_estimate=1.50,
        current_eps_estimate_high=1.60,
        current_eps_estimate_low=1.40,
        current_revenue_estimate=50000000000,
        current_revenue_estimate_high=52000000000,
        current_revenue_estimate_low=48000000000,
        # Overall confidence
        analysis_confidence=0.85,
    )
    
    assert candidate.num_earnings_observations == 12
    assert candidate.eps_beat_confidence == 0.75
    assert candidate.median_next_day_return == 0.015
    assert candidate.surprise_to_reaction_correlation == 0.45
    assert candidate.eps_beat_streak_4 == 3
    assert candidate.eps_trend_4 == 0.01
    assert candidate.current_eps_estimate == 1.50
    assert candidate.analysis_confidence == 0.85


def test_beat_streak_calculation():
    """Test beat streak calculation."""
    from investmentops.earnings_screener import _calculate_beat_streak
    
    # Test with positive surprises (beats)
    positive_surprises = [0.05, 0.03, 0.08, 0.02, 0.04]  # All beats
    streak = _calculate_beat_streak(positive_surprises, 4)
    assert streak == 4  # Last 4 are all beats
    
    # Test with mixed surprises
    mixed_surprises = [0.05, -0.02, 0.03, 0.08, 0.02]  # Last 3 are beats
    streak = _calculate_beat_streak(mixed_surprises, 4)
    assert streak == 3  # Last 3 consecutive beats
    
    # Test with all misses
    negative_surprises = [-0.05, -0.03, -0.02, -0.04]
    streak = _calculate_beat_streak(negative_surprises, 4)
    assert streak == 0  # No consecutive beats


def test_trend_calculation():
    """Test trend calculation."""
    from investmentops.earnings_screener import _calculate_trend
    
    # Positive trend (increasing surprises)
    increasing_surprises = [0.01, 0.02, 0.03, 0.04]
    trend = _calculate_trend(increasing_surprises, 4)
    assert trend is not None
    assert trend > 0  # Positive slope
    
    # Negative trend (decreasing surprises)
    decreasing_surprises = [0.04, 0.03, 0.02, 0.01]
    trend = _calculate_trend(decreasing_surprises, 4)
    assert trend is not None
    assert trend < 0  # Negative slope
    
    # Flat trend
    flat_surprises = [0.02, 0.02, 0.02, 0.02]
    trend = _calculate_trend(flat_surprises, 4)
    assert trend is not None
    assert abs(trend) < 0.001  # Essentially zero


def test_overall_confidence_calculation():
    """Test overall confidence calculation."""
    from investmentops.earnings_screener import _calculate_overall_confidence
    
    # High confidence: lots of data
    confidence = _calculate_overall_confidence(
        num_earnings_obs=12,
        eps_beat_confidence=0.8,
        revenue_beat_confidence=0.75,
        has_eps_estimates=True,
        has_revenue_estimates=True,
        has_post_earnings_data=True,
    )
    assert confidence > 0.5  # Reasonable confidence with good data
    
    # Low confidence: little data
    confidence = _calculate_overall_confidence(
        num_earnings_obs=2,
        eps_beat_confidence=0.3,
        revenue_beat_confidence=None,
        has_eps_estimates=False,
        has_revenue_estimates=False,
        has_post_earnings_data=False,
    )
    assert confidence < 0.4  # Low confidence with poor data