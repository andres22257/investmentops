"""Test para depurar integración en orchestrator."""
import os
from investmentops.core.orchestrator import _fetch_analyst_ratings

os.environ["ALPHA_VANTAGE_API_KEY"] = "A8Z0UXO0NEOK5XYF"

print("Test: _fetch_analyst_ratings con Alpha Vantage fallback\n")
print("=" * 60)

config_no_fmp = {"data_providers": {"fundamentals": {"api_key": ""}}}

try:
    result = _fetch_analyst_ratings("AAPL", config=config_no_fmp)
    print(f"Resultado: {result}")
    if result:
        print(f"Source: {result.get('source')}")
        print(f"Rating: {result.get('rating')}")
        print(f"Target Price: {result.get('targetPrice')}")
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()