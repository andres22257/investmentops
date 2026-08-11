"""Test para verificar margin_consistency en el contexto del código de portfolio."""

import yfinance as yf
import numpy as np

print("=== Test de margin_consistency en contexto de portfolio ===")

tickers = ["BZ", "FICO"]  # Solo 2 tickers para probar

# Simular el cálculo que agregué al orchestrator
for ticker in tickers:
    print(f"\nTicker: {ticker}")
    try:
        ticker_obj = yf.Ticker(ticker)
        financials = ticker_obj.financials
        
        # Obtener series temporales
        revenue_series = financials.loc['Total Revenue'].dropna().values
        net_income_series = financials.loc['Net Income Common Stockholders'].dropna().values
        
        # Calcular series de márgenes
        min_length = min(len(revenue_series), len(net_income_series))
        margin_series = []
        for i in range(min_length):
            if revenue_series[i] > 0:
                margin_series.append(net_income_series[i] / revenue_series[i])
        
        # Calcular consistencia de márgenes
        if len(margin_series) > 1:
            mean_margin = np.mean(margin_series)
            std_margin = np.std(margin_series)
            
            if mean_margin > 0:
                # Coeficiente de variación invertido (mayor = mas consistente)
                consistency = 1 - (std_margin / mean_margin)
                consistency = max(0.0, min(1.0, consistency))  # Normalizar entre 0 y 1
                print(f"margin_consistency: {consistency:.3f}")
        else:
            print("No se pudo calcular margin_consistency (datos insuficientes)")
            
    except Exception as e:
        print(f"Error: {type(e).__name__}: {e}")

print("\nPrueba completada - solo probamos margin_consistency para 2 tickers")