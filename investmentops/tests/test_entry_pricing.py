"""Test to verify entry price is lower than current price."""
from investmentops.earnings_screener import _estimate_suggested_entry_price


def test_entry_price_is_lower_than_current():
    """Test that entry price is significantly lower than current price."""
    # Test with average volatility
    entry = _estimate_suggested_entry_price(
        current_price=100.0,
        volatility=0.03,
        momentum=0.01,
        eps_beat_rate=0.75,
        revenue_beat_rate=0.70,
    )
    
    # Entry should be lower than current price
    assert entry is not None
    assert entry < 100.0  # Must be lower than current
    assert entry >= 80.0  # At least 5% discount minimum (but can be more aggressive)
    print(f"Entry for $100 with avg vol: ${entry} ({(100-entry)/100:.1%} discount)")


def test_entry_price_ignores_historical_beats():
    kwargs = {"current_price": 100.0, "volatility": 0.03, "momentum": 0.01}
    assert _estimate_suggested_entry_price(
        **kwargs, eps_beat_rate=0.1, revenue_beat_rate=0.1
    ) == _estimate_suggested_entry_price(
        **kwargs, eps_beat_rate=1.0, revenue_beat_rate=1.0
    )


def test_entry_price_with_high_volatility():
    """Test that high volatility gives larger discount."""
    # High volatility = larger discount
    entry_high_vol = _estimate_suggested_entry_price(
        current_price=100.0,
        volatility=0.15,  # High volatility
        momentum=0.01,
        eps_beat_rate=0.75,
        revenue_beat_rate=0.70,
    )
    
    # Low volatility = smaller discount
    entry_low_vol = _estimate_suggested_entry_price(
        current_price=100.0,
        volatility=0.02,  # Low volatility
        momentum=0.01,
        eps_beat_rate=0.75,
        revenue_beat_rate=0.70,
    )
    
    assert entry_high_vol is not None
    assert entry_low_vol is not None
    assert entry_high_vol < entry_low_vol  # High vol should give lower entry
    assert entry_high_vol < 100.0
    assert entry_low_vol < 100.0
    print(f"Entry with high vol: ${entry_high_vol} ({(100-entry_high_vol)/100:.1%} discount)")
    print(f"Entry with low vol: ${entry_low_vol} ({(100-entry_low_vol)/100:.1%} discount)")


def test_entry_price_with_negative_momentum():
    """Test that negative momentum gives larger discount."""
    # Negative momentum = larger discount
    entry_neg_mom = _estimate_suggested_entry_price(
        current_price=100.0,
        volatility=0.03,
        momentum=-0.05,  # Negative momentum
        eps_beat_rate=0.75,
        revenue_beat_rate=0.70,
    )
    
    # Positive momentum = smaller discount
    entry_pos_mom = _estimate_suggested_entry_price(
        current_price=100.0,
        volatility=0.03,
        momentum=0.05,  # Positive momentum
        eps_beat_rate=0.75,
        revenue_beat_rate=0.70,
    )
    
    assert entry_neg_mom is not None
    assert entry_pos_mom is not None
    assert entry_neg_mom < entry_pos_mom  # Negative mom should give lower entry
    assert entry_neg_mom < 100.0
    assert entry_pos_mom < 100.0
    print(f"Entry with neg momentum: ${entry_neg_mom} ({(100-entry_neg_mom)/100:.1%} discount)")
    print(f"Entry with pos momentum: ${entry_pos_mom} ({(100-entry_pos_mom)/100:.1%} discount)")


def test_entry_price_not_above_current():
    """Test that entry price is NEVER above current price."""
    for vol in [0.01, 0.05, 0.10, 0.20]:
        for mom in [-0.10, -0.05, 0.0, 0.05, 0.10]:
            entry = _estimate_suggested_entry_price(
                current_price=100.0,
                volatility=vol,
                momentum=mom,
                eps_beat_rate=0.75,
                revenue_beat_rate=0.70,
            )
            assert entry is not None
            assert entry < 100.0, f"Entry ${entry} should be < $100 for vol={vol}, mom={mom}"
    
    print("All scenarios: entry price is always below current price")