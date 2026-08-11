"""Test unitario para verificar que discover con backtest_days funciona correctamente."""

from investmentops.discovery import discover
from investmentops.config import load_config

print("=== Test de discover con backtest_days ===")

config = load_config()
tickers = ["BZ", "FICO"]  # Solo 2 tickers para probar

try:
    entries = discover(tickers, config=config, top_n=2, backtest_days=90)
    
    print(f"Entries encontrados: {len(entries)}")
    
    for entry in entries:
        print(f"\n{entry.ticker}:")
        print(f"  score: {entry.score}")
        print(f"  backtest_return: {entry.backtest_return}")
        print(f"  backtest_total_return: {entry.metrics.get('backtest_total_return')}")
        print(f"  backtest_cagr: {entry.metrics.get('backtest_cagr')}")
        print(f"  backtest_max_drawdown: {entry.metrics.get('backtest_max_drawdown')}")
        
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
