"""Test para verificar si backtest_return está disponible para todos los tickers."""

from investmentops.discovery import discover
from investmentops.config import load_config

print("=== Test de disponibilidad de backtest_return ===")

config = load_config()
tickers = ["KGC", "BZ", "FICO", "INCY", "ARGX"]

entries = discover(tickers, config=config, top_n=5, backtest_days=90)

for entry in entries:
    print(f"\n{entry.ticker}:")
    print(f"  backtest_return: {entry.backtest_return}")
    print(f"  backtest_total_return: {entry.metrics.get('backtest_total_return')}")
