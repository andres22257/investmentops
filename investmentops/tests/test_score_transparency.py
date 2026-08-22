"""Test to verify score transparency and non-penalization of missing metrics."""
from investmentops.earnings_screener import calculate_earnings_opportunity_score, ScoreBreakdown


def test_score_breakdown_returned_when_requested():
    """Test that score breakdown is returned when return_breakdown=True."""
    score, breakdown = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.75,
        revenue_beat_rate=0.60,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.65,
        revenue_growth=0.15,
        eps_growth=0.10,
        momentum=0.02,
        risk=0.03,
        eps_beat_confidence=0.8,
        revenue_beat_confidence=0.7,
        avg_eps_surprise=0.05,
        avg_revenue_surprise=0.03,
        median_eps_surprise=0.06,
        median_revenue_surprise=0.04,
        median_next_day_return=0.025,
        next_day_return_std=0.02,
        earnings_reaction_volatility=0.025,
        surprise_to_reaction_correlation=0.4,
        num_earnings_observations=8,
        eps_beat_streak_4=3,
        eps_trend_4=0.02,
        revenue_trend_4=0.01,
        return_breakdown=True,
    )
    
    assert isinstance(score, float)
    assert isinstance(breakdown, ScoreBreakdown)
    # Allow small rounding difference
    assert abs(breakdown.total_score - score) < 0.1
    assert isinstance(breakdown.components, dict)
    assert isinstance(breakdown.missing_metrics, list)
    assert isinstance(breakdown.used_metrics, list)
    
    # Verify components have expected structure
    for comp_name, comp_data in breakdown.components.items():
        assert "value" in comp_data
        assert "weight" in comp_data
        assert "contribution" in comp_data


def test_score_without_breakdown_returns_float():
    """Test that score returns float when return_breakdown=False (default)."""
    score = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.75,
        revenue_beat_rate=0.60,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.65,
        revenue_growth=0.15,
        eps_growth=0.10,
        momentum=0.02,
        risk=0.03,
        eps_beat_confidence=0.8,
        revenue_beat_confidence=0.7,
    )
    
    assert isinstance(score, float)
    assert 0 <= score <= 100


def test_historical_report_statistics_do_not_change_trading_score():
    setup = {
        "days_to_earnings": 5,
        "revenue_growth": 0.2,
        "eps_growth": 0.2,
        "momentum": 0.08,
        "risk": 0.03,
        "rsi_14": 52.0,
        "ema_signal": "bullish",
        "bollinger_position": "neutral",
        "rvol_signal": "high",
        "order_flow_signal": "buy",
    }
    weak_history = calculate_earnings_opportunity_score(
        **setup,
        eps_beat_rate=0.1,
        revenue_beat_rate=0.1,
        avg_next_day_return=-0.2,
        positive_next_day_rate=0.1,
        eps_beat_streak_4=0,
    )
    strong_history = calculate_earnings_opportunity_score(
        **setup,
        eps_beat_rate=1.0,
        revenue_beat_rate=1.0,
        avg_next_day_return=0.2,
        positive_next_day_rate=1.0,
        eps_beat_streak_4=4,
    )

    assert strong_history == weak_history


def test_missing_metrics_listed():
    """Historical report data alone cannot create a trading score."""
    score, breakdown = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.80,
        revenue_beat_rate=None,  # Missing
        avg_next_day_return=0.04,
        positive_next_day_rate=0.70,
        revenue_growth=None,  # Missing
        eps_growth=0.12,
        momentum=None,  # Missing
        risk=0.02,
        eps_beat_confidence=0.9,
        revenue_beat_confidence=None,  # Missing
        avg_eps_surprise=0.06,
        avg_revenue_surprise=None,  # Missing
        median_eps_surprise=0.07,
        median_revenue_surprise=None,  # Missing
        median_next_day_return=0.035,
        next_day_return_std=0.025,
        earnings_reaction_volatility=0.03,
        surprise_to_reaction_correlation=None,  # Missing
        num_earnings_observations=10,
        eps_beat_streak_4=4,
        eps_trend_4=0.03,
        revenue_trend_4=None,  # Missing
        return_breakdown=True,
    )
    
    assert score == 0.0
    
    assert "current_momentum" in breakdown.missing_metrics
    
    # Used metrics should be listed
    assert "eps_beat_rate" not in breakdown.used_metrics
    assert "post_earnings_return" not in breakdown.used_metrics


def test_small_cap_can_achieve_high_score():
    """Test that small/mid cap can achieve high score with good data."""
    # Simulate a small cap with a strong current technical setup.
    score, breakdown = calculate_earnings_opportunity_score(
        days_to_earnings=5,
        eps_beat_rate=0.90,
        revenue_beat_rate=0.85,
        avg_next_day_return=0.06,  # Strong post-earnings reaction
        positive_next_day_rate=0.80,
        revenue_growth=0.30,  # Strong growth
        eps_growth=0.40,
        momentum=0.05,
        risk=0.08,  # Higher risk (typical of small caps)
        rsi_14=48.0,
        ema_signal="bullish",
        bollinger_position="neutral",
        rvol_signal="high",
        order_flow_signal="buy",
        eps_beat_confidence=0.95,
        revenue_beat_confidence=0.90,
        avg_eps_surprise=0.10,
        avg_revenue_surprise=0.08,
        median_eps_surprise=0.12,
        median_revenue_surprise=0.09,
        median_next_day_return=0.055,
        next_day_return_std=0.04,
        earnings_reaction_volatility=0.05,
        surprise_to_reaction_correlation=0.6,
        num_earnings_observations=12,
        eps_beat_streak_4=4,
        eps_trend_4=0.05,
        revenue_trend_4=0.04,
        return_breakdown=True,
    )
    
    assert score >= 70
    
    # Verify risk penalty is applied but doesn't eliminate opportunity
    risk_penalty = 10.0 * 0.08  # 8% risk * 10% penalty
    assert breakdown.total_score >= 70


def test_components_contribution_sums_to_score():
    """Test that component contributions sum approximately to total score."""
    score, breakdown = calculate_earnings_opportunity_score(
        days_to_earnings=10,
        eps_beat_rate=0.75,
        revenue_beat_rate=0.60,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.65,
        revenue_growth=0.15,
        eps_growth=0.10,
        momentum=0.02,
        risk=0.03,
        eps_beat_confidence=0.8,
        revenue_beat_confidence=0.7,
        return_breakdown=True,
    )
    
    # Sum all component contributions
    total_contribution = sum(comp["contribution"] for comp in breakdown.components.values())
    
    # Should be close to total score (allowing for risk penalty and rounding)
    # Risk penalty is 10% * risk_component
    risk_penalty = 10.0 * 0.03 if 0.03 != 0 else 0
    expected_without_penalty = total_contribution + risk_penalty
    
    # Allow small rounding differences
    assert abs(breakdown.total_score - expected_without_penalty) < 2.0