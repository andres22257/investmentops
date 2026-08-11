"""Test para verificar si las métricas se están guardando correctamente en el universe."""

from investmentops.discovery import discover
from investmentops.config import load_config

print("=== Test de métricas en discover ===")

config = load_config()
tickers = ["BZ", "FICO", "INCY", "ARGX", "KGC"]

entries = discover(tickers, config=config, top_n=5)

for entry in entries:
    print(f"\n{entry.ticker}:")
    print(f"  Score: {entry.score}")
    print(f"  buy_signal: {entry.metrics.get('buy_signal')}")
    print(f"  sell_signal: {entry.metrics.get('sell_signal')}")
    print(f"  current_ratio: {entry.metrics.get('current_ratio')}")
    print(f"  liquidity_score: {entry.metrics.get('liquidity_score')}")
