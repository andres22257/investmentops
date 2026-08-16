"""Test para depurar y corregir problemas en screeners."""
import requests
from investmentops.config import load_config

print("Test: Depuración de Screeners\n")
print("=" * 60)

cfg = load_config()
fmp_api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")

# Test 1: Verificar endpoint de earnings calendar
print("\nTest 1: Earnings Calendar endpoint")
print("-" * 60)
ticker = "AAPL"
url = f"https://financialmodelingprep.com/stable/earnings-calendar?symbol={ticker}&apikey={fmp_api_key}"
response = requests.get(url, timeout=10)
print(f"Status: {response.status_code}")
if response.status_code == 200:
    data = response.json()
    print(f"Datos: {data}")
    if isinstance(data, list):
        print(f"Longitud: {len(data)}")
        if len(data) > 0:
            print(f"Primer elemento: {data[0]}")
else:
    print(f"Error: {response.text}")

# Test 2: Verificar endpoint de stock screener
print("\nTest 2: Stock Screener endpoint")
print("-" * 60)
url = f"https://financialmodelingprep.com/stable/company-screener?marketCapMoreThan=1000000000&marketCapLowerThan=50000000000&apikey={fmp_api_key}"
response = requests.get(url, timeout=10)
print(f"Status: {response.status_code}")
if response.status_code == 200:
    data = response.json()
    print(f"Datos: {data}")
    if isinstance(data, list):
        print(f"Longitud: {len(data)}")
        if len(data) > 0:
            print(f"Primera empresa: {data[0]}")
else:
    print(f"Error: {response.text}")

# Test 3: Probar sin límites de market cap
print("\nTest 3: Stock Screener sin límites de market cap")
print("-" * 60)
url = f"https://financialmodelingprep.com/stable/company-screener?apikey={fmp_api_key}"
response = requests.get(url, timeout=10)
print(f"Status: {response.status_code}")
if response.status_code == 200:
    data = response.json()
    print(f"Datos: {data}")
    if isinstance(data, list):
        print(f"Longitud: {len(data)}")
        if len(data) > 0:
            print(f"Primera empresa: {data[0]}")
else:
    print(f"Error: {response.text}")