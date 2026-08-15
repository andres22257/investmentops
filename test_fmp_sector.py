"""Test para investigar endpoints de FMP para análisis de sector."""
import requests
from investmentops.config import load_config

config = load_config()
api_key = config.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")

if not api_key:
    print("No hay API key de FMP configurada")
    exit(1)

base_url = "https://financialmodelingprep.com/api/v3"

# Lista de endpoints potenciales de FMP para análisis de sector
endpoints_to_test = [
    ("stock_news", "/stock_news?limit=5"),  # Noticias generales (sin ticker)
    ("sector_performance", "/sector_performance"),  # Performance por sector
    ("industry_performance", "/industry_performance"),  # Performance por industria
    ("gainers", "/gainers?limit=10"),  # Top ganadores
    ("losers", "/losers?limit=10"),  # Top perdedores
    ("actives", "/actives?limit=10"),  # Más activos
]

print("Probando endpoints de FMP para análisis de sector...\n")

for name, endpoint in endpoints_to_test:
    url = f"{base_url}{endpoint}&apikey={api_key}"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ {name}: {endpoint}")
            print(f"   Tipo de datos: {type(data)}")
            if isinstance(data, list) and len(data) > 0:
                print(f"   Ejemplo: {data[0] if isinstance(data[0], dict) else str(data[0])[:200]}")
            elif isinstance(data, dict):
                print(f"   Claves: {list(data.keys())[:5]}")
            print()
        else:
            print(f"❌ {name}: Status {response.status_code}")
            print()
    except Exception as e:
        print(f"❌ {name}: Error - {e}")
        print()

# También probar noticias por sector específico (si existe)
print("\nProbando noticias específicas de KGC para ver si incluyen sector info...\n")
url = f"{base_url}/stock_news?tickers=KGC&limit=3&apikey={api_key}"
try:
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        print(f"Noticias de KGC:")
        for news in data[:2]:
            print(f"  - {news.get('title', 'N/A')[:80]}")
            print(f"    Tags: {news.get('tags', 'N/A')}")
            print(f"    Sector: {news.get('sector', 'N/A')}")
            print()
except Exception as e:
    print(f"Error: {e}")