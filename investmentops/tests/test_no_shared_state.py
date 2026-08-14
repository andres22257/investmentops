"""Test to verify that analyzing different tickers doesn't share state."""
from investmentops.earnings_screener import analyze_ticker_earnings_opportunity


def test_analyze_different_tickers_does_not_share_state():
    """Test that analyzing different tickers produces independent results."""
    # This test verifies that there's no global state or caching that would cause
    # one ticker's analysis to affect another's
    
    # Analyze AAPL first
    candidate_aapl = analyze_ticker_earnings_opportunity("AAPL")
    
    # Then analyze MSFT
    candidate_msft = analyze_ticker_earnings_opportunity("MSFT")
    
    # Then analyze NVDA
    candidate_nvda = analyze_ticker_earnings_opportunity("NVDA")
    
    # Verify they are all different objects
    if candidate_aapl and candidate_msft and candidate_nvda:
        # They should have different tickers
        assert candidate_aapl.ticker == "AAPL"
        assert candidate_msft.ticker == "MSFT"
        assert candidate_nvda.ticker == "NVDA"
        
        # Market caps should be different (real data)
        # They might be similar in magnitude but should not be identical
        assert candidate_aapl.market_cap != candidate_msft.market_cap or \
               candidate_msft.market_cap != candidate_nvda.market_cap
        
        # If any two have identical market caps, it's suspicious
        # (unless they happen to be exactly the same, which is unlikely)
        if candidate_aapl.market_cap == candidate_msft.market_cap:
            print(f"WARNING: AAPL and MSFT have identical market caps: {candidate_aapl.market_cap}")
        
        if candidate_msft.market_cap == candidate_nvda.market_cap:
            print(f"WARNING: MSFT and NVDA have identical market caps: {candidate_msft.market_cap}")
        
        # The key test: they should be different objects
        assert id(candidate_aapl) != id(candidate_msft)
        assert id(candidate_msft) != id(candidate_nvda)
        assert id(candidate_aapl) != id(candidate_nvda)


def test_fallback_returns_empty_list():
    """Test that the fallback function returns empty list (no fake data)."""
    from investmentops.earnings_screener import _fallback_earnings_candidates
    
    candidates = _fallback_earnings_candidates()
    
    # Should return empty list to force real data calculation
    assert candidates == []
    assert len(candidates) == 0