"""Test para investigar qué datos de Alpha Vantage aportan valor para earnings."""
import os
import requests
from datetime import datetime

API_KEY = "A8Z0UXO0NEOK5XYF"  # API key proporcionada
BASE_URL = "https://www.alphavantage.co/query"

ticker = "AAPL"  # Usar AAPL como ejemplo

print("Investigación: Alpha Vantage para Earnings\n")
print("=" * 60)

# 1. Earnings Calendar
print("\n1. EARNINGS CALENDAR")
print("-" * 60)
url = f"{BASE_URL}?function=EARNINGS_CALENDAR&symbol={ticker}&apikey={API_KEY}"
try:
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        print(f"Datos recibidos: {list(data.keys())}")
        if 'quarterlyEarnings' in data:
            earnings = data['quarterlyEarnings']
            if earnings and len(earnings) > 0:
                print(f"Último earnings: {earnings[0]}")
            else:
                print("No hay datos de earnings")
        else:
            print("No hay clave 'quarterlyEarnings'")
    else:
        print(f"Error: Status {response.status_code}")
except Exception as e:
    print(f"Error: {e}")

# 2. Earnings (historical EPS/Revenue)
print("\n2. EARNINGS (HISTORICAL EPS/REVENUE)")
print("-" * 60)
url = f"{BASE_URL}?function=EARNINGS&symbol={ticker}&apikey={API_KEY}"
try:
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        print(f"Datos recibidos: {list(data.keys())}")
        if 'quarterlyEarnings' in data:
            earnings = data['quarterlyEarnings']
            if earnings and len(earnings) > 0:
                print(f"Total earnings históricos: {len(earnings)}")
                print(f"Último earnings: {earnings[0]}")
                print(f"Segundo earnings: {earnings[1] if len(earnings) > 1 else 'N/A'}")
            else:
                print("No hay datos de earnings")
        else:
            print("No hay clave 'quarterlyEarnings'")
    else:
        print(f"Error: Status {response.status_code}")
except Exception as e:
    print(f"Error: {e}")

# 3. Overview (para comparar con FMP/yfinance)
print("\n3. OVERVIEW (para comparar con FMP/yfinance)")
print("-" * 60)
url = f"{BASE_URL}?function=OVERVIEW&symbol={ticker}&apikey={API_KEY}"
try:
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        print(f"Datos recibidos: {list(data.keys())}")
        keys_earnings = [k for k in data.keys() if 'earnings' in k.lower() or 'eps' in k.lower()]
        print(f"Claves relacionadas con earnings: {keys_earnings}")
    else:
        print(f"Error: Status {response.status_code}")
except Exception as e:
    print(f"Error: {e}")

print("\n" + "=" * 60)
print("ANÁLISIS")
print("=" * 60)
print("Datos potencialmente útiles de Alpha Vantage:")
print("1. EARNINGS_CALENDAR - Earnings calendar con fechas")
print("2. EARNINGS - EPS historical, Revenue historical, Estimate vs Actual")
print()
print("Comparación con FMP/yfinance:")
print("- FMP: earnings_surprises, analyst ratings, company ratings")
print("- yfinance: earnings_history, calendar")
print("- Alpha Vantage: earnings calendar, EPS/Revenue historical")
print()
print("Recomendación:")
print("- Alpha Vantage puede complementar para earnings calendar")
print("- Alpha Vantage puede validar EPS/Revenue de FMP/yfinance")
print("- NO duplicar datos que ya están bien cubiertos por FMP/yfinance")