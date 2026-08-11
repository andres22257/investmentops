"""Test para validar que las métricas calculadas tienen sentido."""

import yfinance as yf

print("=== Validación de métricas para BZ ===")

ticker = yf.Ticker("BZ")
info = ticker.info

print("Datos de yfinance info:")
print(f"  profitMargins: {info.get('profitMargins')}")
print(f"  returnOnAssets: {info.get('returnOnAssets')}")
print(f"  currentRatio: {info.get('currentRatio')}")
print(f"  forwardPE: {info.get('forwardPE')}")

# Calcular margen neto manualmente
financials = ticker.financials
net_income = financials.loc['Net Income Common Stockholders'].iloc[0]
revenue = financials.loc['Total Revenue'].iloc[0]
calculated_margin = net_income / revenue if revenue > 0 else None

print(f"\nCálculo manual:")
print(f"  Net Income: {net_income}")
print(f"  Revenue: {revenue}")
print(f"  Margen calculado: {calculated_margin:.3f}" if calculated_margin else "Margen calculado: None")

# Comparar con el reporte
report_margin = 0.40103
report_roa = 0.076570004
report_current_ratio = 4.328

print(f"\nComparación con reporte:")
print(f"  Margen reporte: {report_margin:.3f}")
print(f"  Margen info: {info.get('profitMargins')}")
print(f"  Margen calculado: {calculated_margin:.3f}" if calculated_margin else "Margen calculado: None")
print(f"  ROA reporte: {report_roa:.3f}")
print(f"  ROA info: {info.get('returnOnAssets')}")
print(f"  Current ratio reporte: {report_current_ratio:.3f}")
print(f"  Current ratio info: {info.get('currentRatio')}")
