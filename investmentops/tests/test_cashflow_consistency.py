"""Test individual para cashflow_consistency."""

import yfinance as yf
import numpy as np

print("=== Test de cashflow_consistency para BZ ===")

ticker = yf.Ticker("BZ")

try:
    # Obtener cash flow statement
    cashflow = ticker.cash_flow
    
    print("Buscando filas relacionadas con cash flow...")
    for row in cashflow.index:
        if 'free cash flow' in row.lower() or 'operating cash flow' in row.lower():
            print(f"  {row}")
    
    # Intentar con Free Cash Flow
    if 'Free Cash Flow' in cashflow.index:
        cashflow_series = cashflow.loc['Free Cash Flow'].dropna().values
        print(f"Free Cash Flow: {cashflow_series}")
    elif 'Operating Cash Flow' in cashflow.index:
        cashflow_series = cashflow.loc['Operating Cash Flow'].dropna().values
        print(f"Operating Cash Flow: {cashflow_series}")
    else:
        print("No se encontró serie de cashflow")
        cashflow_series = None
    
    if cashflow_series is not None and len(cashflow_series) > 1:
        mean_cf = np.mean(cashflow_series)
        std_cf = np.std(cashflow_series)
        
        print(f"Mean CF: {mean_cf:.0f}")
        print(f"Std CF: {std_cf:.0f}")
        
        if mean_cf > 0:
            cf_consistency = 1 - (std_cf / mean_cf)
            cf_consistency = max(0.0, min(1.0, cf_consistency))
            print(f"cashflow_consistency: {cf_consistency:.3f}")
        else:
            print("Cashflow promedio <= 0, no se puede calcular consistencia")
    else:
        print("Datos insuficientes para calcular cashflow_consistency")
            
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
