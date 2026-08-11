"""Test para verificar si las métricas de consistencia se calculan en el loop de portfolio."""

import yfinance as yf
import numpy as np

print("=== Test de cálculo de consistencia en el loop (simulando código de portfolio) ===")

tickers = ["KGC", "BZ", "FICO", "INCY", "ARGX"]

for ticker in tickers:
    print(f"\n{ticker}:")
    try:
        ticker_obj = yf.Ticker(ticker)
        financials = ticker_obj.financials
        
        revenue_series = financials.loc['Total Revenue'].dropna().values
        net_income_series = financials.loc['Net Income Common Stockholders'].dropna().values
        
        # Margin consistency
        min_length = min(len(revenue_series), len(net_income_series))
        margin_series = []
        for i in range(min_length):
            if revenue_series[i] > 0:
                margin_series.append(net_income_series[i] / revenue_series[i])
        
        margin_consistency = None
        if len(margin_series) > 1:
            mean_margin = np.mean(margin_series)
            std_margin = np.std(margin_series)
            if mean_margin > 0:
                margin_consistency = 1 - (std_margin / mean_margin)
                margin_consistency = max(0.0, min(1.0, margin_consistency))
        
        print(f"  margin_consistency: {margin_consistency:.3f}" if margin_consistency else "  margin_consistency: None")
        
    except Exception as e:
        print(f"  Error: {type(e).__name__}")
