"""Test para verificar si las métricas de consistencia se calculan internamente."""

import yfinance as yf

print("=== Test de cálculo interno de consistencia ===")

ticker = yf.Ticker("BZ")

try:
    # Intentar obtener datos financieros
    financials = ticker.financials
    print(f"Financials disponibles: {len(financials)} años")
    
    if len(financials) > 0:
        print(f"Columnas: {financials.columns.tolist()}")
        print(f"Índice: {financials.index.tolist()}")
        
        # Calcular series temporales
        if 'Total Revenue' in financials.columns:
            revenue_series = financials['Total Revenue']
            print(f"Revenue series: {revenue_series.tolist()}")
            
            # Calcular consistencia simple (desviación estándar relativa)
            if len(revenue_series) > 1:
                revenue_values = revenue_series.values
                mean = revenue_values.mean()
                std = revenue_values.std()
                if mean > 0:
                    consistency = 1 - (std / mean)  # Coeficiente de variación invertido
                    print(f"Consistencia simple de revenue: {consistency:.3f}")
        
        if 'Net Income' in financials.columns:
            net_income_series = financials['Net Income']
            print(f"Net income series: {net_income_series.tolist()}")
            
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
