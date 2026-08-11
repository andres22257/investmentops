"""Test para calcular margin_consistency específico para BZ."""

import yfinance as yf
import numpy as np

print("=== Test de margin_consistency para BZ ===")

ticker = yf.Ticker("BZ")

try:
    financials = ticker.financials
    
    # Obtener series temporales
    revenue_series = financials.loc['Total Revenue'].dropna().values
    net_income_series = financials.loc['Net Income'].dropna().values
    
    print(f"Revenue series: {revenue_series}")
    print(f"Net income series: {net_income_series}")
    
    # Calcular series de márgenes
    min_length = min(len(revenue_series), len(net_income_series))
    margin_series = []
    for i in range(min_length):
        if revenue_series[i] > 0:
            margin_series.append(net_income_series[i] / revenue_series[i])
    
    print(f"Margin series: {margin_series}")
    
    # Calcular consistencia de márgenes (estabilidad relativa)
    if len(margin_series) > 1:
        mean_margin = np.mean(margin_series)
        std_margin = np.std(margin_series)
        
        if mean_margin > 0:
            # Coeficiente de variación invertido (mayor = más consistente)
            consistency = 1 - (std_margin / mean_margin)
            consistency = max(0.0, min(1.0, consistency))  # Normalizar entre 0 y 1
            print(f"Margin consistency calculada: {consistency:.3f}")
            print(f"  Mean margin: {mean_margin:.3f}")
            print(f"  Std margin: {std_margin:.3f}")
        else:
            print("No se puede calcular consistencia (margin promedio <= 0)")
    else:
        print("No hay suficientes datos para calcular consistencia")
        
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
