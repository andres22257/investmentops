"""Test individual para verificar si _portfolio_preanalysis_from_yfinance funciona correctamente."""

from investmentops.core.orchestrator import _portfolio_preanalysis_from_yfinance

print("=== Test individual de _portfolio_preanalysis_from_yfinance ===")

ticker = "BZ"  # Prueba con una sola empresa

print(f"Probando ticker: {ticker}")

try:
    # Llamar la función con los argumentos correctos (sin config)
    result = _portfolio_preanalysis_from_yfinance(ticker)
    print(f"Resultado: {result}")
    
    if result and len(result) >= 3:
        preanalysis_data, _, _ = result
        print(f"\nMétricas de consistencia específicas:")
        print(f"  margin_consistency: {preanalysis_data.get('margin_consistency')}")
        print(f"  roe_consistency: {preanalysis_data.get('roe_consistency')}")
        print(f"  cashflow_consistency: {preanalysis_data.get('cashflow_consistency')}")
        
        # Verificar otras métricas calculadas
        print(f"\nOtras métricas calculadas:")
        print(f"  current_ratio: {preanalysis_data.get('current_ratio')}")
        print(f"  liquidity_score: {preanalysis_data.get('liquidity_score')}")
        print(f"  free_cashflow: {preanalysis_data.get('free_cashflow')}")
        print(f"  profit_margins: {preanalysis_data.get('profit_margins')}")
    else:
        print(f"Resultado inesperado: {result}")
        
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
