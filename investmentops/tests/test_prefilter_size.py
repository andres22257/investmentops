"""Test para verificar que el prefilter size no excede 15."""

from investmentops.core.orchestrator import _calculate_portfolio_prefilter_size
from investmentops.config import load_config

print("=== Test: prefilter size maximo 15 ===")

config = load_config()

# Test con 244 tickers (simulando el universo real)
size_244 = _calculate_portfolio_prefilter_size(244, config=config)
print(f"Prefilter size para 244 tickers: {size_244}")

# Test con 100 tickers
size_100 = _calculate_portfolio_prefilter_size(100, config=config)
print(f"Prefilter size para 100 tickers: {size_100}")

# Test con 50 tickers
size_50 = _calculate_portfolio_prefilter_size(50, config=config)
print(f"Prefilter size para 50 tickers: {size_50}")

# Test con 10 tickers
size_10 = _calculate_portfolio_prefilter_size(10, config=config)
print(f"Prefilter size para 10 tickers: {size_10}")

if size_244 <= 15 and size_100 <= 15 and size_50 <= 15 and size_10 <= 15:
    print("[PASS] Todos los prefilter sizes son <= 15")
else:
    print(f"[FAIL] Algunos prefilter sizes exceden 15")
