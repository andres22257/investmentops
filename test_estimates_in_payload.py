"""Test unitario pequeño para verificar estimates en payload de portfolio."""

import sys
sys.path.insert(0, ".")

from investmentops.core.orchestrator import _build_portfolio_shortlist_evidence
from investmentops.discovery import DiscoveryEntry

def test_estimates_in_shortlist_evidence():
    """Test que estimates están en el payload de shortlist evidence."""
    print("Test: Estimates en shortlist evidence")
    
    # Crear DiscoveryEntry mock con estimates
    entry = DiscoveryEntry(
        ticker="AAPL",
        score=0.8,
        metrics={
            "current_price": 310.03,
            "earnings_estimate": 6.5,  # Mock estimate
            "revenue_estimate": 385000000000,  # Mock estimate
            "target_upside_pct": 0.05,  # Mock target momentum
        }
    )
    
    # Build shortlist evidence
    evidence = _build_portfolio_shortlist_evidence([entry], {})
    
    print(f"  Evidence keys: {evidence[0].keys()}")
    
    # Verificar que estimates están en el payload
    assert "earnings_estimate" in evidence[0], "earnings_estimate debe estar en payload"
    assert "revenue_estimate" in evidence[0], "revenue_estimate debe estar en payload"
    assert "target_upside_pct" in evidence[0], "target_upside_pct debe estar en payload"
    
    print(f"  Earnings estimate: {evidence[0].get('earnings_estimate')}")
    print(f"  Revenue estimate: {evidence[0].get('revenue_estimate')}")
    print(f"  Target upside pct: {evidence[0].get('target_upside_pct')}")
    
    print("  OK: Estimates están en el payload de shortlist evidence")

if __name__ == "__main__":
    print("Test unitario: Estimates en Payload")
    print("=" * 60)
    
    try:
        test_estimates_in_shortlist_evidence()
        print()
        print("=" * 60)
        print("OK: Test pasó")
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
