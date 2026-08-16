"""Test para depurar por qué FMP no se usa como principal."""
import requests
from investmentops.config import load_config

print("Test: Depuración de prioridad FMP\n")
print("=" * 60)

# Verificar configuración
cfg = load_config()
fmp_api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")
print(f"API key de FMP configurada: {fmp_api_key[:10]}...{fmp_api_key[-4:] if fmp_api_key else 'N/A'}")

# Test directo del endpoint de FMP
ticker = "AAPL"
url = f"https://financialmodelingprep.com/stable/grades-consensus?symbol={ticker}&apikey={fmp_api_key}"

print(f"\nTest directo del endpoint de FMP:")
print(f"URL: {url}")

try:
    response = requests.get(url, timeout=10)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"Datos: {data}")
        if isinstance(data, list) and len(data) > 0:
            print(f"OK: FMP endpoint funciona y devuelve datos")
        else:
            print(f"WARNING: FMP endpoint devuelve datos vacíos")
    else:
        print(f"ERROR: {response.text}")
        
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

# Test de la función _fetch_analyst_ratings
print("\n\nTest de _fetch_analyst_ratings:")
print("-" * 60)
from investmentops.core.orchestrator import _fetch_analyst_ratings

result = _fetch_analyst_ratings(ticker, config=cfg)
print(f"Resultado: {result}")
print(f"Source: {result.get('source')}")

if result.get('source') == 'fmp':
    print("OK: FMP se usa como principal")
elif result.get('source') == 'yfinance':
    print("WARNING: yfinance se usó en lugar de FMP")
    print("Posibles causas:")
    print("1. FMP endpoint devolvió datos vacíos")
    print("2. Error en el parsing de datos de FMP")
    print("3. Excepción silenciada en el bloque try-except de FMP")
elif result.get('source') == 'alpha_vantage':
    print("WARNING: Alpha Vantage se usó en lugar de FMP y yfinance")
else:
    print(f"Source inesperado: {result.get('source')}")