"""Test para verificar que las métricas de consistencia se envían al payload de IA."""

from investmentops.discovery import discover
from investmentops.config import load_config

print("=== Test de métricas de consistencia en payload ===")

config = load_config()
tickers = ["BZ", "FICO"]

entries = discover(tickers, config=config, top_n=2, backtest_days=90)

for entry in entries:
    print(f"\n{entry.ticker}:")
    print(f"  margin_consistency en metrics: {entry.metrics.get('margin_consistency')}")
    print(f"  roe_consistency en metrics: {entry.metrics.get('roe_consistency')}")
    print(f"  cashflow_consistency en metrics: {entry.metrics.get('cashflow_consistency')}")
