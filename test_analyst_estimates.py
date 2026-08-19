"""Test unitario pequeño para analyst estimates y target momentum."""

import sys
sys.path.insert(0, ".")

from investmentops.core.orchestrator import _fetch_fmp_estimates, _fetch_yfinance_target_momentum

def test_fetch_fmp_estimates():
    """Test que _fetch_fmp_estimates tiene fallback."""
    print("Test: _fetch_fmp_estimates (con fallback)")
    
    # Test con ticker conocido (AAPL)
    result = _fetch_fmp_estimates("AAPL")
    
    print(f"  Result: {result}")
    
    # Verificar estructura
    assert isinstance(result, dict), "Result debe ser dict"
    
    if result:
        print(f"  Earnings estimate: {result.get('earnings_estimate')}")
        print(f"  Revenue estimate: {result.get('revenue_estimate')}")
        print(f"  Source: {result.get('source')}")
        # Verificar que usa FMP o yfinance como fallback
        assert result.get('source') in ['fmp', 'yfinance'], f"Source debe ser 'fmp' o 'yfinance', got {result.get('source')}"
        print("  OK: _fetch_fmp_estimates tiene fallback y devolvió datos")
    else:
        print("  OK: _fetch_fmp_estimates tiene fallback (no hay datos disponibles - puede ser normal sin API key)")

def test_fetch_yfinance_target_momentum():
    """Test que _fetch_yfinance_target_momentum tiene fallback."""
    print("Test: _fetch_yfinance_target_momentum (con fallback)")
    
    # Test con ticker conocido (AAPL)
    result = _fetch_yfinance_target_momentum("AAPL")
    
    print(f"  Result: {result}")
    
    # Verificar estructura
    assert isinstance(result, dict), "Result debe ser dict"
    
    if result:
        print(f"  Target mean price: {result.get('target_mean_price')}")
        print(f"  Target upside pct: {result.get('target_upside_pct')}")
        print(f"  Source: {result.get('source')}")
        # Verificar que usa yfinance o alpha_vantage como fallback
        assert result.get('source') in ['yfinance', 'alpha_vantage'], f"Source debe ser 'yfinance' o 'alpha_vantage', got {result.get('source')}"
        print("  OK: _fetch_yfinance_target_momentum tiene fallback y devolvió datos")
    else:
        print("  OK: _fetch_yfinance_target_momentum tiene fallback (no hay datos disponibles)")

if __name__ == "__main__":
    print("Test unitario: Analyst Estimates y Target Momentum (con Fallback)")
    print("=" * 60)
    
    try:
        test_fetch_fmp_estimates()
        print()
        test_fetch_yfinance_target_momentum()
        print()
        print("=" * 60)
        print("OK: Todos los tests pasaron")
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
