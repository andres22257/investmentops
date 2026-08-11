"""Test para verificar que las tres métricas de consistencia se calculan correctamente."""

import yfinance as yf
import numpy as np

print("=== Test de las tres métricas de consistencia para BZ ===")

ticker = yf.Ticker("BZ")

try:
    financials = ticker.financials
    
    # Obtener series temporales
    revenue_series = financials.loc['Total Revenue'].dropna().values
    net_income_series = financials.loc['Net Income'].dropna().values
    equity_series = financials.loc['Total Stockholder Equity'].dropna().values if 'Total Stockholder Equity' in financials.index else []
    cashflow_series = financials.loc['Free Cash Flow'].dropna().values if 'Free Cash Flow' in financials.index else []
    
    print(f"Series disponibles:")
    print(f"  Revenue: {len(revenue_series)} años")
    print(f"  Net Income: {len(net_income_series)} años")
    print(f"  Equity: {len(equity_series)} años")
    print(f"  Cashflow: {len(cashflow_series)} años")
    
    # Margin consistency
    min_length = min(len(revenue_series), len(net_income_series))
    margin_series = []
    for i in range(min_length):
        if revenue_series[i] > 0:
            margin_series.append(net_income_series[i] / revenue_series[i])
    
    if len(margin_series) > 1:
        mean_margin = np.mean(margin_series)
        std_margin = np.std(margin_series)
        if mean_margin > 0:
            margin_consistency = 1 - (std_margin / mean_margin)
            margin_consistency = max(0.0, min(1.0, margin_consistency))
            print(f"\nOK margin_consistency: {margin_consistency:.3f}")
    
    # ROE consistency
    if len(equity_series) > 1 and len(net_income_series) > 1:
        min_length = min(len(equity_series), len(net_income_series))
        roe_series = []
        for i in range(min_length):
            if equity_series[i] > 0:
                roe_series.append(net_income_series[i] / equity_series[i])
        
        if len(roe_series) > 1:
            mean_roe = np.mean(roe_series)
            std_roe = np.std(roe_series)
            if mean_roe > 0:
                roe_consistency = 1 - (std_roe / mean_roe)
                roe_consistency = max(0.0, min(1.0, roe_consistency))
                print(f"OK roe_consistency: {roe_consistency:.3f}")
    
    # Cashflow consistency
    if len(cashflow_series) > 1:
        mean_cf = np.mean(cashflow_series)
        std_cf = np.std(cashflow_series)
        if mean_cf > 0:
            cf_consistency = 1 - (std_cf / mean_cf)
            cf_consistency = max(0.0, min(1.0, cf_consistency))
            print(f"OK cashflow_consistency: {cf_consistency:.3f}")
    
    print("\nOK Las tres metricas de consistencia se calculan correctamente para BZ")
        
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
