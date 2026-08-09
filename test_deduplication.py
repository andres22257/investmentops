"""Test script for economic deduplication function."""

from investmentops.core.orchestrator import _deduplicate_economic_equivalents


def test_deduplication():
    """Test the deduplication function with various scenarios."""
    
    # Test 1: [GOOG, GOOGL] -> should keep only GOOGL
    rows1 = [
        {"ticker": "GOOG", "preanalysis_score": 0.5, "screener_score": 1.0},
        {"ticker": "GOOGL", "preanalysis_score": 0.6, "screener_score": 1.0},
    ]
    result1 = _deduplicate_economic_equivalents(rows1)
    assert len(result1) == 1, f"Test 1 failed: expected 1, got {len(result1)}"
    assert result1[0]["ticker"] == "GOOGL", f"Test 1 failed: expected GOOGL, got {result1[0]['ticker']}"
    print("[OK] Test 1 passed: [GOOG, GOOGL] -> [GOOGL]")
    
    # Test 2: [GOOGL, GOOG] -> should keep only GOOGL
    rows2 = [
        {"ticker": "GOOGL", "preanalysis_score": 0.6, "screener_score": 1.0},
        {"ticker": "GOOG", "preanalysis_score": 0.5, "screener_score": 1.0},
    ]
    result2 = _deduplicate_economic_equivalents(rows2)
    assert len(result2) == 1, f"Test 2 failed: expected 1, got {len(result2)}"
    assert result2[0]["ticker"] == "GOOGL", f"Test 2 failed: expected GOOGL, got {result2[0]['ticker']}"
    print("[OK] Test 2 passed: [GOOGL, GOOG] -> [GOOGL]")
    
    # Test 3: [BRK-A, BRK-B] -> should keep only BRK-B
    rows3 = [
        {"ticker": "BRK-A", "preanalysis_score": 0.4, "screener_score": 0.5},
        {"ticker": "BRK-B", "preanalysis_score": 0.5, "screener_score": 0.5},
    ]
    result3 = _deduplicate_economic_equivalents(rows3)
    assert len(result3) == 1, f"Test 3 failed: expected 1, got {len(result3)}"
    assert result3[0]["ticker"] == "BRK-B", f"Test 3 failed: expected BRK-B, got {result3[0]['ticker']}"
    print("[OK] Test 3 passed: [BRK-A, BRK-B] -> [BRK-B]")
    
    # Test 4: [GOOG, GOOGL, MSFT, AAPL] -> should keep GOOGL, MSFT, AAPL
    rows4 = [
        {"ticker": "GOOG", "preanalysis_score": 0.5, "screener_score": 1.0},
        {"ticker": "GOOGL", "preanalysis_score": 0.6, "screener_score": 1.0},
        {"ticker": "MSFT", "preanalysis_score": 0.7, "screener_score": 2.0},
        {"ticker": "AAPL", "preanalysis_score": 0.8, "screener_score": 1.5},
    ]
    result4 = _deduplicate_economic_equivalents(rows4)
    assert len(result4) == 3, f"Test 4 failed: expected 3, got {len(result4)}"
    tickers4 = {row["ticker"] for row in result4}
    assert tickers4 == {"GOOGL", "MSFT", "AAPL"}, f"Test 4 failed: expected {{GOOGL, MSFT, AAPL}}, got {tickers4}"
    print("[OK] Test 4 passed: [GOOG, GOOGL, MSFT, AAPL] -> [GOOGL, MSFT, AAPL]")
    
    # Test 5: Two different companies with same scores -> should keep both
    rows5 = [
        {"ticker": "MSFT", "preanalysis_score": 0.7, "screener_score": 2.0},
        {"ticker": "AAPL", "preanalysis_score": 0.7, "screener_score": 2.0},
    ]
    result5 = _deduplicate_economic_equivalents(rows5)
    assert len(result5) == 2, f"Test 5 failed: expected 2, got {len(result5)}"
    tickers5 = {row["ticker"] for row in result5}
    assert tickers5 == {"MSFT", "AAPL"}, f"Test 5 failed: expected {{MSFT, AAPL}}, got {tickers5}"
    print("[OK] Test 5 passed: [MSFT, AAPL] with same scores -> [MSFT, AAPL]")
    
    # Test 6: Verify uniqueness invariant
    test_rows = [
        {"ticker": "GOOG", "preanalysis_score": 0.5, "screener_score": 1.0},
        {"ticker": "GOOGL", "preanalysis_score": 0.6, "screener_score": 1.0},
        {"ticker": "MSFT", "preanalysis_score": 0.7, "screener_score": 2.0},
    ]
    result6 = _deduplicate_economic_equivalents(test_rows)
    assert len(result6) == len({row["ticker"] for row in result6}), \
        "Uniqueness invariant violated"
    print("[OK] Test 6 passed: Uniqueness invariant verified")
    
    print("\n[OK] All deduplication tests passed!")


if __name__ == "__main__":
    test_deduplication()
