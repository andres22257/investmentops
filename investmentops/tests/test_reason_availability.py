"""Test para verificar si reason está disponible."""

from investmentops.discovery import discover
from investmentops.config import load_config

print("=== Test de disponibilidad de reason ===")

config = load_config()
tickers = ["KGC", "BZ", "FICO"]

entries = discover(tickers, config=config, top_n=3, backtest_days=90)

for entry in entries:
    print(f"\n{entry.ticker}:")
    print(f"  reason: {entry.metrics.get('reason')}")
    print(f"  warnings: {entry.metrics.get('warnings')}")
