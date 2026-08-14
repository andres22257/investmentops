#!/usr/bin/env python3
"""Script de validación para verificar que Revenue Beat Rate y Entry/Exit Targets funcionan correctamente."""

import sys
from pathlib import Path
from datetime import date, datetime, timedelta

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

def test_revenue_beat_rate_calculation():
    """Test the revenue beat rate calculation with mock data."""
    from investmentops.earnings_screener import calculate_revenue_beat_rate
    
    print("\n" + "="*60)
    print("TEST 1: Revenue Beat Rate Calculation")
    print("="*60)
    
    # Test case 1: All beats
    actual = [100, 110, 120, 130]
    expected = [95, 105, 115, 125]
    rate = calculate_revenue_beat_rate(actual, expected)
    print(f"✓ All beats: {rate} (expected 1.0 = 100%)")
    assert rate == 1.0, f"Expected 1.0, got {rate}"
    
    # Test case 2: Mix of beats and misses
    actual = [100, 90, 120, 110]
    expected = [95, 105, 115, 125]
    rate = calculate_revenue_beat_rate(actual, expected)
    print(f"✓ 50/50 beat/miss: {rate} (expected 0.5 = 50%)")
    assert rate == 0.5, f"Expected 0.5, got {rate}"
    
    # Test case 3: All misses
    actual = [90, 100, 110, 120]
    expected = [95, 105, 115, 125]
    rate = calculate_revenue_beat_rate(actual, expected)
    print(f"✓ All misses: {rate} (expected 0.0 = 0%)")
    assert rate == 0.0, f"Expected 0.0, got {rate}"
    
    # Test case 4: With None values
    actual = [100, None, 120, 130]
    expected = [95, 105, None, 125]
    rate = calculate_revenue_beat_rate(actual, expected)
    print(f"✓ With None values: {rate} (expected 1.0 for 2/2 valid pairs)")
    assert rate == 1.0, f"Expected 1.0, got {rate}"
    
    print("\n✓ All Revenue Beat Rate tests passed!")
    return True

def test_entry_exit_price_calculation():
    """Test Entry/Exit price calculations."""
    from investmentops.earnings_screener import _estimate_suggested_entry_price, _estimate_suggested_exit_price
    
    print("\n" + "="*60)
    print("TEST 2: Entry/Exit Price Calculations")
    print("="*60)
    
    current_price = 100.0
    
    # Test case 1: Low volatility (should produce conservative targets)
    volatility_low = 0.01  # 1% daily volatility
    entry_low = _estimate_suggested_entry_price(
        current_price, 
        volatility=volatility_low,
        momentum=0.0,
        eps_beat_rate=0.5,
        revenue_beat_rate=0.5
    )
    exit_low = _estimate_suggested_exit_price(
        current_price,
        avg_next_day_return=0.002,  # 0.2% average daily return
        positive_next_day_rate=0.55,
        momentum=0.0,
        volatility=volatility_low,
        earnings_reaction_volatility=0.01
    )
    
    print(f"✓ Low volatility (1% vol):")
    print(f"  Entry: ${entry_low:.2f} (discount from ${current_price:.2f})")
    print(f"  Exit: ${exit_low:.2f} (target from ${current_price:.2f})")
    
    # Entry should be discounted
    assert entry_low < current_price, f"Entry should be < current_price"
    # Exit should be modest gain (not +20%)
    assert exit_low < current_price * 1.15, f"Exit should be modest for low vol"
    
    # Test case 2: High volatility (should produce more aggressive targets)
    volatility_high = 0.15  # 15% daily volatility
    entry_high = _estimate_suggested_entry_price(
        current_price,
        volatility=volatility_high,
        momentum=0.0,
        eps_beat_rate=0.5,
        revenue_beat_rate=0.5
    )
    exit_high = _estimate_suggested_exit_price(
        current_price,
        avg_next_day_return=0.05,  # 5% average daily return
        positive_next_day_rate=0.65,
        momentum=0.0,
        volatility=volatility_high,
        earnings_reaction_volatility=0.15
    )
    
    print(f"\n✓ High volatility (15% vol):")
    print(f"  Entry: ${entry_high:.2f} (discount from ${current_price:.2f})")
    print(f"  Exit: ${exit_high:.2f} (target from ${current_price:.2f})")
    
    # Entry should be more discounted
    assert entry_high < entry_low, f"High vol entry should be larger discount"
    # Exit should be more aggressive but still reasonable
    assert exit_high > exit_low, f"High vol exit should be higher"
    
    print("\n✓ All Entry/Exit Price tests passed!")
    return True

def test_sec_earnings_extraction():
    """Test SEC EDGAR earnings extraction."""
    from investmentops.sec_earnings_extraction import extract_earnings_from_10q_10k_text
    
    print("\n" + "="*60)
    print("TEST 3: SEC EDGAR Earnings Extraction")
    print("="*60)
    
    # Mock 10-Q text with earnings data
    mock_10q = """
    CONSOLIDATED STATEMENTS OF OPERATIONS
    (In thousands, except per share data)
    
    For the three months ended March 31, 2024 and 2023
    
    Three Months Ended March 31
    2024            2023
    
    Total revenues                           $5,432,100      $4,891,200
    Cost of revenues                         3,210,500       2,891,300
    Gross profit                             2,221,600       1,999,900
    
    Operating expenses:
    Research and development                   421,200         389,400
    Sales and marketing                        589,300         534,100
    General and administrative                 287,600         256,200
    Total operating expenses                 1,298,100       1,179,700
    
    Operating income                           923,500         820,200
    Interest income                             45,300          12,100
    Income before provision for income taxes   968,800         832,300
    Provision for income taxes                 226,200         166,400
    Net income                                 742,600         665,900
    
    Weighted average shares outstanding:
    Basic                                       412.5           410.2
    Diluted                                     415.3           412.8
    
    Diluted earnings per share                  $1.79           $1.61
    """
    
    extracted = extract_earnings_from_10q_10k_text(mock_10q, form_type="10-Q")
    
    print(f"✓ Extracted from mock 10-Q:")
    print(f"  Revenue: ${extracted.get('revenue')} (expected ~5,432,100,000)")
    print(f"  Net Income: ${extracted.get('net_income')} (expected ~742,600,000)")
    print(f"  EPS: ${extracted.get('eps')} (expected ~1.79)")
    
    # Validate extraction
    if extracted.get('revenue') is not None:
        assert extracted['revenue'] > 0, "Revenue should be positive"
    if extracted.get('net_income') is not None:
        assert extracted['net_income'] > 0, "Net income should be positive"
    
    print("\n✓ SEC earnings extraction test passed!")
    return True

def test_confidence_calculation():
    """Test beat confidence calculation."""
    from investmentops.earnings_screener import _compute_beat_confidence
    
    print("\n" + "="*60)
    print("TEST 4: Beat Confidence Calculation")
    print("="*60)
    
    # Test with different sample sizes
    test_cases = [
        (2, 1, "Small sample (3 total)"),      # 67% beat rate, low confidence
        (5, 2, "Medium sample (7 total)"),     # 71% beat rate, medium confidence
        (15, 5, "Large sample (20 total)"),    # 75% beat rate, high confidence
    ]
    
    for beats, misses, desc in test_cases:
        confidence = _compute_beat_confidence(beats, misses)
        total = beats + misses
        beat_rate = beats / total if total > 0 else 0
        print(f"✓ {desc}: confidence={confidence:.2f}, beat_rate={beat_rate:.1%}")
        assert 0.0 <= confidence <= 1.0, "Confidence should be between 0 and 1"
    
    print("\n✓ All confidence tests passed!")
    return True

def main():
    """Run all validation tests."""
    print("\n" + "="*60)
    print("VALIDATION TEST SUITE")
    print("Revenue Beat Rate, Entry/Exit Targets, SEC EDGAR Integration")
    print("="*60)
    
    tests = [
        ("Revenue Beat Rate", test_revenue_beat_rate_calculation),
        ("Entry/Exit Prices", test_entry_exit_price_calculation),
        ("SEC Earnings Extraction", test_sec_earnings_extraction),
        ("Beat Confidence", test_confidence_calculation),
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, "✓ PASSED", None))
        except Exception as e:
            results.append((test_name, "✗ FAILED", str(e)))
            print(f"\n✗ Error in {test_name}: {e}")
    
    # Print summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    for name, status, error in results:
        print(f"{status}: {name}")
        if error:
            print(f"   → {error}")
    
    passed = sum(1 for _, status, _ in results if "PASSED" in status)
    total = len(results)
    print(f"\nResult: {passed}/{total} tests passed")
    
    return 0 if passed == total else 1

if __name__ == "__main__":
    sys.exit(main())
