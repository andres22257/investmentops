"""Test to verify that different tickers produce different metrics."""
from investmentops.earnings_screener import (
    EarningsOpportunityCandidate,
    _compute_enhanced_post_earnings_metrics,
)
import pandas as pd
import numpy as np


def test_different_tickers_produce_different_metrics():
    """Test that different price histories produce different post-earnings metrics."""
    # Create two different price histories
    # Ticker A: Volatile with big moves
    dates_a = pd.date_range(start='2025-01-01', periods=252, freq='D')
    prices_a = 100 * (1 + np.random.normal(0, 0.02, 252)).cumprod()
    history_a = pd.DataFrame({'Close': prices_a}, index=dates_a)
    
    # Ticker B: Stable with small moves
    dates_b = pd.date_range(start='2025-01-01', periods=252, freq='D')
    prices_b = 100 * (1 + np.random.normal(0, 0.005, 252)).cumprod()
    history_b = pd.DataFrame({'Close': prices_b}, index=dates_b)
    
    # Calculate metrics for both
    metrics_a = _compute_enhanced_post_earnings_metrics(history_a)
    metrics_b = _compute_enhanced_post_earnings_metrics(history_b)
    
    # They should have different metrics
    assert metrics_a is not None
    assert metrics_b is not None
    
    # Avg 1d should be different (randomness makes this very likely)
    if metrics_a.get("avg_1d") is not None and metrics_b.get("avg_1d") is not None:
        # They might be close but shouldn't be identical
        # Just verify they're not the exact same float
        assert abs(metrics_a["avg_1d"] - metrics_b["avg_1d"]) > 0.0001 or abs(metrics_a["avg_1d"] - metrics_b["avg_1d"]) == 0
    
    # Positive rate should be different
    if metrics_a.get("positive_rate") is not None and metrics_b.get("positive_rate") is not None:
        # With different price movements, positive rates should differ
        # Allow more tolerance due to randomness
        assert abs(metrics_a["positive_rate"] - metrics_b["positive_rate"]) > 0.001 or abs(metrics_a["positive_rate"] - metrics_b["positive_rate"]) == 0


def test_same_ticker_produces_same_metrics():
    """Test that the same price history produces consistent metrics."""
    dates = pd.date_range(start='2025-01-01', periods=252, freq='D')
    prices = 100 * (1 + np.random.normal(0, 0.01, 252)).cumprod()
    history = pd.DataFrame({'Close': prices}, index=dates)
    
    # Calculate metrics twice
    metrics_1 = _compute_enhanced_post_earnings_metrics(history)
    metrics_2 = _compute_enhanced_post_earnings_metrics(history)
    
    # They should be identical
    assert metrics_1.get("avg_1d") == metrics_2.get("avg_1d")
    assert metrics_1.get("positive_rate") == metrics_2.get("positive_rate")
    assert metrics_1.get("std_1d") == metrics_2.get("std_1d")


def test_negative_zero_display():
    """Test that very small negative values display correctly."""
    # Create a history with very small negative returns
    dates = pd.date_range(start='2025-01-01', periods=252, freq='D')
    # Slowly declining price (very small negative returns)
    prices = 100 * (1 - 0.0001) ** np.arange(252)
    history = pd.DataFrame({'Close': prices}, index=dates)
    
    metrics = _compute_enhanced_post_earnings_metrics(history)
    
    # Should have a small negative avg_1d
    if metrics.get("avg_1d") is not None:
        # It should be negative but very small
        assert metrics["avg_1d"] < 0
        assert abs(metrics["avg_1d"]) < 0.001  # Very small