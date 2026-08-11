"""Test individual para roe_consistency."""

import yfinance as yf
import numpy as np

print("=== Test de roe_consistency para BZ ===")

ticker = yf.Ticker("BZ")

try:
    # Obtener equity del balance sheet
    balance = ticker.balance_sheet
    financials = ticker.financials
    
    # Usar Stockholders Equity del balance sheet
    if 'Stockholders Equity' in balance.index:
        equity_series = balance.loc['Stockholders Equity'].dropna().values
        print(f"Stockholders Equity: {equity_series}")
    else:
        print("No se encontró Stockholders Equity")
        equity_series = None
    
    # Net Income del income statement
    net_income_series = financials.loc['Net Income Common Stockholders'].dropna().values
    print(f"Net Income: {net_income_series}")
    
    if equity_series is not None and len(equity_series) > 1 and len(net_income_series) > 1:
        min_length = min(len(equity_series), len(net_income_series))
        roe_series = []
        for i in range(min_length):
            if equity_series[i] > 0:
                roe_series.append(net_income_series[i] / equity_series[i])
        
        print(f"ROE series: {roe_series}")
        
        if len(roe_series) > 1:
            mean_roe = np.mean(roe_series)
            std_roe = np.std(roe_series)
            
            if mean_roe > 0:
                roe_consistency = 1 - (std_roe / mean_roe)
                roe_consistency = max(0.0, min(1.0, roe_consistency))
                print(f"roe_consistency: {roe_consistency:.3f}")
            else:
                print("ROE promedio <= 0, no se puede calcular consistencia")
        else:
            print("No se pudo calcular roe_consistency (datos insuficientes)")
    else:
        print("Datos insuficientes para calcular roe_consistency")
            
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
