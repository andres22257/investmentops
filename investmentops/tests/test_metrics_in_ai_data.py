"""Test para verificar qué métricas están realmente disponibles en los datos de IA."""

from investmentops.discovery import discover
from investmentops.config import load_config

print("=== Test de métricas disponibles en discover ===")

config = load_config()
tickers = ["BZ", "FICO", "INCY", "ARGX", "KGC"]

entries = discover(tickers, config=config, top_n=5)

for entry in entries:
    print(f"\n{entry.ticker}:")
    print(f"  volume_spike: {entry.metrics.get('volume_spike')}")
    print(f"  margin_consistency: {entry.metrics.get('margin_consistency')}")
    print(f"  roe_consistency: {entry.metrics.get('roe_consistency')}")
    print(f"  cashflow_consistency: {entry.metrics.get('cashflow_consistency')}")
    print(f"  consistency_score: {entry.metrics.get('consistency_score')}")
    print(f"  current_ratio: {entry.metrics.get('current_ratio')}")
    print(f"  liquidity_score: {entry.metrics.get('liquidity_score')}")
