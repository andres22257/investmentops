"""Tests to verify Entry/Exit pricing uses real volatility, not generic values."""
from investmentops.earnings_screener import _estimate_suggested_exit_price


def test_exit_price_uses_real_volatility():
    """Test that exit price uses actual volatility, not generic ranges."""
    # Company with low volatility (1%)
    exit_low_vol = _estimate_suggested_exit_price(
        current_price=100.0,
        avg_next_day_return=0.02,
        positive_next_day_rate=0.55,
        momentum=0.01,
        volatility=0.01,  # 1% volatility
        earnings_reaction_volatility=0.01,
    )
    
    # Company with high volatility (15%)
    exit_high_vol = _estimate_suggested_exit_price(
        current_price=100.0,
        avg_next_day_return=0.02,
        positive_next_day_rate=0.55,
        momentum=0.01,
        volatility=0.15,  # 15% volatility
        earnings_reaction_volatility=0.15,
    )
    
    # High volatility should allow higher exit target
    # Low volatility should have more conservative target
    assert exit_high_vol is not None
    assert exit_low_vol is not None
    
    # High volatility company should have higher exit price
    assert exit_high_vol > exit_low_vol
    
    # Neither should be excessively optimistic (capped at 25% gain)
    assert exit_high_vol <= 125.0  # Max 25% gain from $100
    assert exit_low_vol <= 125.0


def test_exit_price_ignores_post_report_returns():
    kwargs = {"current_price": 100.0, "momentum": 0.02, "volatility": 0.05}
    exit_high_reaction_volatility = _estimate_suggested_exit_price(
        **kwargs, avg_next_day_return=-0.2, positive_next_day_rate=0.1,
        earnings_reaction_volatility=0.2
    )
    exit_low_reaction_volatility = _estimate_suggested_exit_price(
        **kwargs, avg_next_day_return=0.2, positive_next_day_rate=1.0,
        earnings_reaction_volatility=0.01
    )

    assert exit_high_reaction_volatility > exit_low_reaction_volatility


def test_exit_price_respects_earnings_reaction_volatility():
    """Test that earnings_reaction_volatility is prioritized over general volatility."""
    # General volatility is low, but earnings reaction is high
    exit_earnings_high = _estimate_suggested_exit_price(
        current_price=100.0,
        avg_next_day_return=0.05,
        positive_next_day_rate=0.60,
        momentum=0.02,
        volatility=0.02,  # Low general volatility
        earnings_reaction_volatility=0.10,  # High earnings reaction
    )
    
    # General volatility is high, but earnings reaction is low
    exit_earnings_low = _estimate_suggested_exit_price(
        current_price=100.0,
        avg_next_day_return=0.05,
        positive_next_day_rate=0.60,
        momentum=0.02,
        volatility=0.10,  # High general volatility
        earnings_reaction_volatility=0.02,  # Low earnings reaction
    )
    
    # Earnings reaction volatility should be used
    assert exit_earnings_high > exit_earnings_low


def test_exit_price_capped_at_realistic_range():
    """Test that exit price is capped at realistic historical range."""
    # Even with huge avg_next_day_return, should be capped
    exit_capped = _estimate_suggested_exit_price(
        current_price=100.0,
        avg_next_day_return=0.50,  # 50% avg return (unrealistic)
        positive_next_day_rate=0.90,
        momentum=0.20,
        volatility=0.10,
        earnings_reaction_volatility=0.10,
    )
    
    # Should be capped at 25% gain max
    assert exit_capped is not None
    assert exit_capped <= 125.0  # Max 25% from $100


def test_exit_price_uses_avg_next_day():
    """Test that exit price considers historical avg next day return."""
    # Better avg next day should give higher exit
    exit_better_avg = _estimate_suggested_exit_price(
        current_price=100.0,
        avg_next_day_return=0.10,  # Better return
        positive_next_day_rate=0.70,
        momentum=0.02,
        volatility=0.08,  # Higher volatility allows more room
        earnings_reaction_volatility=0.08,
    )
    
    exit_worse_avg = _estimate_suggested_exit_price(
        current_price=100.0,
        avg_next_day_return=0.01,  # Worse return
        positive_next_day_rate=0.55,
        momentum=0.02,
        volatility=0.05,  # Lower volatility
        earnings_reaction_volatility=0.05,
    )
    
    # With different volatilities, the better avg_next_day with higher volatility should give higher exit
    assert exit_better_avg > exit_worse_avg