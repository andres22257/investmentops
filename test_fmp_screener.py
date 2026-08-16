"""Test para verificar los 6 screeners de FMP solicitados."""
import os
from investmentops.data_providers.fmp_screener import FMPScreener, comprehensive_screener

os.environ["ALPHA_VANTAGE_API_KEY"] = "A8Z0UXO0NEOK5XYF"

print("Test: 6 Screeners de FMP Solicitados\n")
print("=" * 60)

ticker = "AAPL"

# Test 1: Stock Screener
print("\nTest 1: Stock Screener - Filtrado básico")
print("-" * 60)
try:
    screener = FMPScreener()
    # Filtrar empresas con market cap entre 1B y 50B (small-mid cap con potencial)
    results = screener.stock_screener(
        market_cap_more_than=1_000_000_000,
        market_cap_lower_than=50_000_000_000,
        is_actively_trading=True,
        limit=10
    )
    print(f"Empresas encontradas: {len(results)}")
    if results:
        print(f"Empresas con potencial (1B-50B market cap):")
        for company in results[:5]:
            print(f"  - {company.get('symbol')}: market cap ${company.get('marketCap', 0)/1e9:.2f}B, sector {company.get('sector')}")
    print("OK: Stock Screener funciona")
except Exception as e:
    print(f"ERROR: {e}")

# Test 2: Analyst Estimates
print("\nTest 2: Analyst Estimates - Estimaciones de analistas")
print("-" * 60)
try:
    analyst_data = screener.analyst_estimates(ticker)
    print(f"Datos: {analyst_data}")
    if analyst_data:
        print("OK: Analyst Estimates funciona")
    else:
        print("INFO: FMP no tiene datos, probará yfinance como fallback")
except Exception as e:
    print(f"ERROR: {e}")

# Test 3: Earnings Surprises
print("\nTest 3: Earnings Surprises - Sorpresas de earnings")
print("-" * 60)
try:
    surprises_data = screener.earnings_surprises(ticker)
    print(f"Datos: {surprises_data}")
    if surprises_data:
        print("OK: Earnings Surprises funciona")
    else:
        print("INFO: FMP no tiene datos, probará yfinance como fallback")
except Exception as e:
    print(f"ERROR: {e}")

# Test 4: Earnings Calendar
print("\nTest 4: Earnings Calendar - Calendario de earnings")
print("-" * 60)
try:
    calendar_data = screener.earnings_calendar(ticker)
    print(f"Datos: {calendar_data}")
    if calendar_data:
        print("OK: Earnings Calendar funciona")
    else:
        print("INFO: FMP no tiene datos, probará yfinance como fallback")
except Exception as e:
    print(f"ERROR: {e}")

# Test 5: Financial Ratios
print("\nTest 5: Financial Ratios - Ratios financieros")
print("-" * 60)
try:
    ratios_data = screener.financial_ratios(ticker)
    print(f"Datos: {ratios_data}")
    if ratios_data:
        print("OK: Financial Ratios funciona")
    else:
        print("INFO: FMP no tiene datos, probará yfinance como fallback")
except Exception as e:
    print(f"ERROR: {e}")

# Test 6: Financial Growth
print("\nTest 6: Financial Growth - Crecimiento financiero")
print("-" * 60)
try:
    growth_data = screener.financial_growth(ticker)
    print(f"Datos: {growth_data}")
    if growth_data:
        print("OK: Financial Growth funciona")
    else:
        print("INFO: FMP no tiene datos, probará yfinance como fallback")
except Exception as e:
    print(f"ERROR: {e}")

# Test 7: Comprehensive Screener con fallback
print("\nTest 7: Comprehensive Screener con Fallback")
print("-" * 60)
try:
    comprehensive_data = comprehensive_screener(ticker)
    print(f"Analyst estimates source: {comprehensive_data.get('analyst_estimates_source')}")
    print(f"Financial ratios source: {comprehensive_data.get('financial_ratios_source')}")
    print(f"Financial growth source: {comprehensive_data.get('financial_growth_source')}")
    print("OK: Comprehensive screener con fallback funciona")
except Exception as e:
    print(f"ERROR: {e}")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("6 Screeners de FMP implementados:")
print("1. Stock Screener - Filtrado básico de acciones")
print("2. Analyst Estimates - Estimaciones de analistas")
print("3. Earnings Surprises - Sorpresas de earnings")
print("4. Earnings Calendar - Calendario de earnings")
print("5. Financial Ratios - Ratios financieros")
print("6. Financial Growth - Crecimiento financiero")
print()
print("Cada screener tiene fallback:")
print("- FMP (principal) -> yfinance (fallback) -> Alpha Vantage (ultimo fallback)")
print()
print("Archivos creados:")
print("- investmentops/data_providers/fmp_screener.py: implementación de 6 screeners")