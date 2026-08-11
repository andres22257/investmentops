"""Test para validar métricas específicas del reporte."""

import yfinance as yf

print("=== Validación de métricas del reporte ===")

# Verificar FICO: revenue=1990869000, net_income=651946000, profit_margins=0.3405
ticker = yf.Ticker("FICO")
info = ticker.info

print("FICO datos reales:")
print(f"  revenue: {info.get('totalRevenue')}")
print(f"  net_income: {info.get('netIncomeToCommon')}")
print(f"  profitMargins: {info.get('profitMargins')}")

# Calcular margen manualmente
revenue = info.get('totalRevenue')
net_income = info.get('netIncomeToCommon')
if revenue and net_income:
    calculated_margin = net_income / revenue
    print(f"  Margen calculado: {calculated_margin:.4f}")
    print(f"  Margen reporte: 0.3405")
    print(f"  Diferencia: {abs(calculated_margin - 0.3405):.4f}")

# Verificar GOOGL
print("\nGOOGL datos reales:")
ticker2 = yf.Ticker("GOOGL")
info2 = ticker2.info
print(f"  revenue: {info2.get('totalRevenue')}")
print(f"  net_income: {info2.get('netIncomeToCommon')}")
print(f"  profitMargins: {info2.get('profitMargins')}")
print(f"  returnOnAssets: {info2.get('returnOnAssets')}")
print(f"  Reporte: profit_margins=0.54771, return_on_assets=0.12958999")
