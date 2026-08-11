"""Test para verificar si screeners está en metrics."""

from investmentops.discovery import discover
from investmentops.config import load_config

print("=== Test de screeners en metrics ===")

config = load_config()
tickers = ["KGC", "BZ", "FICO"]

entries = discover(tickers, config=config, top_n=3, backtest_days=90)

for entry in entries:
    print(f"\n{entry.ticker}:")
    print(f"  screeners: {entry.metrics.get('screeners')}")
    print(f"  screener_score: {entry.metrics.get('screener_score')}")
