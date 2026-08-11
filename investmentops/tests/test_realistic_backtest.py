"""Test unitario para verificar que realistic_backtest funciona correctamente."""

from investmentops.discovery import realistic_backtest

print("=== Test de realistic_backtest ===")

tickers = ["BZ", "FICO"]  # Solo 2 tickers para probar

try:
    result = realistic_backtest(tickers, days=90)
    print(f"Resultado: {result}")
    
    if result:
        print(f"\nMétricas agregadas:")
        print(f"  total_return: {result.get('total_return')}")
        print(f"  cagr: {result.get('cagr')}")
        print(f"  max_drawdown: {result.get('max_drawdown')}")
        
        print(f"\nRetornos por ticker:")
        per_ticker = result.get('per_ticker_return', {})
        for ticker, ret in per_ticker.items():
            print(f"  {ticker}: {ret:.2%}" if ret else f"  {ticker}: None")
    else:
        print("Resultado vacío o None")
        
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
