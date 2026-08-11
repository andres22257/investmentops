"""Test para verificar si hay datos de consistencia en yfinance info."""

import yfinance as yf

print("=== Test de datos de consistencia en yfinance info ===")

ticker = yf.Ticker("BZ")
info = ticker.info

print("Datos disponibles en info relacionados con consistencia:")
for key in sorted(info.keys()):
    if 'consist' in key.lower() or 'stability' in key.lower() or 'trend' in key.lower():
        print(f"  {key}: {info[key]}")

print("\nBuscando datos financieros históricos para consistencia...")
try:
    financials = ticker.financials
    print(f"Financials disponibles: {len(financials)} años")
    if len(financials) > 0:
        print(f"Columnas: {financials.columns.tolist()}")
except Exception as e:
    print(f"Error: {e}")
