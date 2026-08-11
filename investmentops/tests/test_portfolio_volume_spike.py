"""Test para verificar si volume_spike está en los datos del portafolio."""

from investmentops.discovery import discover
from investmentops.config import load_config

print("=== Test de volume_spike en discover ===")

config = load_config()
tickers = ["BZ", "FICO", "INCY", "ARGX", "KGC"]

entries = discover(tickers, config=config, top_n=5)

for entry in entries:
    print(f"\n{entry.ticker}:")
    print(f"  Score: {entry.score}")
    print(f"  Metrics keys: {list(entry.metrics.keys())}")
    print(f"  volume_spike: {entry.metrics.get('volume_spike')}")
    print(f"  momentum_30d: {entry.metrics.get('momentum_30d')}")
