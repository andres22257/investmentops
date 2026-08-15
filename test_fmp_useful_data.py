"""Test unitario para investigar datos útiles de FMP que puedan mejorar el accuracy."""
import requests
from investmentops.config import load_config

config = load_config()
api_key = config.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")

if not api_key:
    print("No hay API key de FMP configurada. Usando modo demo sin API key.")
    print("Para probar funciones reales de FMP, configura la API key en config.local.toml")
    exit(0)

base_url = "https://financialmodelingprep.com/api/v3"

ticker = "KGC"  # Usar KGC como ejemplo

print(f"Investigando datos útiles de FMP para {ticker}...\n")

# 1. Analyst Ratings (qué dicen los analistas)
print("1. ANALYST RATINGS (Recomendaciones de analistas)")
print("-" * 50)
url = f"{base_url}/analyst-ratings/{ticker}?apikey={api_key}"
try:
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        if isinstance(data, list) and len(data) > 0:
            rating = data[0]
            print(f"Rating: {rating.get('rating', 'N/A')}")
            print(f"Rating推荐: {rating.get('ratingRecommended', 'N/A')}")
            print(f"Rating Details: {rating.get('ratingDetails', 'N/A')}")
            print(f"Target Price: {rating.get('targetPrice', 'N/A')}")
            print("\n¿Útil? Podría ser útil para saber el consenso de analistas")
        else:
            print("No hay ratings disponibles")
    else:
        print(f"Error: Status {response.status_code}")
except Exception as e:
    print(f"Error: {e}")
print()

# 2. Earnings Calendar (cuándo reportan earnings)
print("2. EARNINGS CALENDAR (Próximos earnings)")
print("-" * 50)
url = f"{base_url}/earnings-surprises/{ticker}?apikey={api_key}"
try:
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        if isinstance(data, list) and len(data) > 0:
            latest = data[0]
            print(f"Fecha: {latest.get('date', 'N/A')}")
            print(f"EPS Estimado: {latest.get('estimatedEPS', 'N/A')}")
            print(f"EPS Actual: {latest.get('actualEPS', 'N/A')}")
            print(f"Surprise: {latest.get('surprise', 'N/A')}")
            print("\n¿Útil? Podría ser útil para earnings-screener ya lo usa")
        else:
            print("No hay earnings surprises disponibles")
    else:
        print(f"Error: Status {response.status_code}")
except Exception as e:
    print(f"Error: {e}")
print()

# 3. Insider Trading (qué están haciendo los insiders)
print("3. INSIDER TRADING (Actividad de insiders)")
print("-" * 50)
url = f"{base_url}/insider-trading/{ticker}?apikey={api_key}"
try:
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        if isinstance(data, list) and len(data) > 0:
            print(f"Últimas {min(3, len(data))} transacciones:")
            for trade in data[:3]:
                print(f"  - {trade.get('transactionType', 'N/A')}: {trade.get('shares', 'N/A')} shares @ ${trade.get('securityPrice', 'N/A')}")
                print(f"    Fecha: {trade.get('filingDate', 'N/A')}")
            print("\n¿Útil? Podría ser útil para detectar señales de insiders")
        else:
            print("No hay insider trading disponible")
    else:
        print(f"Error: Status {response.status_code}")
except Exception as e:
    print(f"Error: {e}")
print()

# 4. Financial Ratios (ratios financieros adicionales)
print("4. FINANCIAL RATIOS (Ratios financieros)")
print("-" * 50)
url = f"{base_url}/ratios/{ticker}?apikey={api_key}"
try:
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        if isinstance(data, list) and len(data) > 0:
            ratios = data[0]
            print("Ratios clave:")
            useful_ratios = [
                "investmentValuationRatios",
                "liquidityMeasurementRatios", 
                "profitabilityIndicatorRatios",
                "cashFlowIndicatorRatios"
            ]
            for category in useful_ratios:
                if category in ratios:
                    print(f"\n{category}:")
                    for key, value in list(ratios[category].items())[:5]:
                        print(f"  {key}: {value}")
            print("\n¿Útil? Podría complementar los fundamentales existentes")
        else:
            print("No hay ratios disponibles")
    else:
        print(f"Error: Status {response.status_code}")
except Exception as e:
    print(f"Error: {e}")
print()

# 5. Key Metrics (métricas clave)
print("5. KEY METRICS (Métricas clave)")
print("-" * 50)
url = f"{base_url}/key-metrics/{ticker}?apikey={api_key}"
try:
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        if isinstance(data, list) and len(data) > 0:
            metrics = data[0]
            print("Métricas clave:")
            useful_keys = [
                "marketCap",
                "peRatio",
                "pbRatio",
                "eps",
                "roe",
                "debtToEquity",
                "dividendYield"
            ]
            for key in useful_keys:
                if key in metrics:
                    print(f"  {key}: {metrics[key]}")
            print("\n¿Útil? Podría ser redundante con yfinance info")
        else:
            print("No hay key metrics disponibles")
    else:
        print(f"Error: Status {response.status_code}")
except Exception as e:
    print(f"Error: {e}")
print()

print("\n" + "=" * 50)
print("RESUMEN")
print("=" * 50)
print("Datos potencialmente útiles para mejorar accuracy:")
print("1. Analyst Ratings - Conocimiento de consenso de analistas")
print("2. Insider Trading - Señales de insiders (compra/venta)")
print("3. Financial Ratios - Ratios detallados adicionales")
print("\nDatos redundantes (probablemente no útiles):")
print("- Key Metrics (ya disponibles en yfinance info)")
print("- Earnings Surprises (ya usados en earnings-screener)")