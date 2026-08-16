"""Test para verificar que FMP se usa como principal en statistics_fallback."""
import os
from investmentops.data_providers.statistics_fallback import (
    fetch_company_statistics,
    get_statistics_value,
    get_statistics_source,
)

os.environ["ALPHA_VANTAGE_API_KEY"] = "A8Z0UXO0NEOK5XYF"

print("Test: Prioridad FMP en statistics_fallback\n")
print("=" * 60)

ticker = "AAPL"

# Test directo de FMP
print("\nTest 1: Verificar que FMP tiene datos")
print("-" * 60)
import requests
from investmentops.config import load_config

cfg = load_config()
fmp_api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")
print(f"API key de FMP: {fmp_api_key[:10]}...{fmp_api_key[-4:]}")

url = f"https://financialmodelingprep.com/api/v3/income-statement/{ticker}?apikey={fmp_api_key}"
response = requests.get(url, timeout=10)
print(f"FMP income-statement status: {response.status_code}")
if response.status_code == 200:
    data = response.json()
    if isinstance(data, list) and len(data) > 0:
        print(f"FMP tiene datos de income-statement: {data[0].get('revenue')}")
    else:
        print("FMP no tiene datos de income-statement")

# Test del sistema de fallback
print("\nTest 2: Sistema de fallback")
print("-" * 60)
stats = fetch_company_statistics(ticker)

# Verificar fuentes
print("Fuentes de datos por estadística:")
for key in ["revenue", "net_income", "total_debt", "current_price", "market_cap"]:
    source = get_statistics_source(stats, key)
    value = get_statistics_value(stats, key)
    print(f"{key}: {value} (source: {source})")

# Contar fuentes
fmp_count = sum(1 for key in stats.keys() if get_statistics_source(stats, key) == "fmp")
yfinance_count = sum(1 for key in stats.keys() if get_statistics_source(stats, key) == "yfinance")

print(f"\nResumen:")
print(f"FMP: {fmp_count} estadísticas")
print(f"yfinance: {yfinance_count} estadísticas")

if fmp_count > 0:
    print("OK: FMP se usa como principal")
else:
    print("WARNING: FMP no se está usando")