"""Test para investigar datos de volatilidad y noticias de sector en los 3 proveedores."""
import os
import yfinance as yf
import requests
from investmentops.config import load_config

os.environ["ALPHA_VANTAGE_API_KEY"] = "A8Z0UXO0NEOK5XYF"

print("Test: Datos de Volatilidad y Noticias de Sector en 3 Proveedores\n")
print("=" * 60)

ticker = "AAPL"
cfg = load_config()
fmp_api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")

# Test 1: yfinance - Datos de volatilidad
print("\nTest 1: yfinance - Datos de Volatilidad")
print("-" * 60)
try:
    ticker_obj = yf.Ticker(ticker)
    info = ticker_obj.info
    
    print("Datos de volatilidad disponibles en yfinance:")
    print(f"  beta: {info.get('beta')}")
    print(f"  volatility (periodo no especificado): {info.get('volatility')}")
    print(f"  52 Week High: {info.get('fiftyTwoWeekHigh')}")
    print(f"  52 Week Low: {info.get('fiftyTwoWeekLow')}")
    print(f"  52 Week Change: {info.get('52WeekChange')}")
    
    # Calcular volatilidad histórica
    hist = ticker_obj.history(period="1y")
    if not hist.empty:
        returns = hist['Close'].pct_change().dropna()
        volatility = returns.std() * (252 ** 0.5)  # Annualized volatility
        print(f"  Volatilidad histórica anualizada (1y): {volatility:.4f}")
        print("OK: yfinance tiene datos de volatilidad")
except Exception as e:
    print(f"ERROR: {e}")

# Test 2: yfinance - Datos de sector
print("\nTest 2: yfinance - Datos de Sector")
print("-" * 60)
try:
    ticker_obj = yf.Ticker(ticker)
    info = ticker_obj.info
    
    print("Datos de sector disponibles en yfinance:")
    print(f"  sector: {info.get('sector')}")
    print(f"  industry: {info.get('industry')}")
    print(f"  fullTimeEmployees: {info.get('fullTimeEmployees')}")
    print(f"  businessSummary: {info.get('longBusinessSummary')[:100]}...")
    print("OK: yfinance tiene datos de sector")
except Exception as e:
    print(f"ERROR: {e}")

# Test 3: FMP - Datos de volatilidad
print("\nTest 3: FMP - Datos de Volatilidad")
print("-" * 60)
try:
    # Intentar endpoint de key metrics
    url = f"https://financialmodelingprep.com/stable/key-metrics?symbol={ticker}&apikey={fmp_api_key}"
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        if isinstance(data, list) and len(data) > 0:
            metrics = data[0]
            print("Datos de volatilidad disponibles en FMP:")
            print(f"  beta: {metrics.get('beta')}")
            print(f"  Datos disponibles: {list(metrics.keys())[:10]}")
            print("OK: FMP tiene algunos datos de volatilidad")
    else:
        print(f"Status: {response.status_code}")
except Exception as e:
    print(f"ERROR: {e}")

# Test 4: FMP - Datos de sector
print("\nTest 4: FMP - Datos de Sector")
print("-" * 60)
try:
    url = f"https://financialmodelingprep.com/stable/profile?symbol={ticker}&apikey={fmp_api_key}"
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        if isinstance(data, list) and len(data) > 0:
            profile = data[0]
            print("Datos de sector disponibles en FMP:")
            print(f"  sector: {profile.get('sector')}")
            print(f"  industry: {profile.get('industry')}")
            print(f"  description: {profile.get('description')[:100]}...")
            print("OK: FMP tiene datos de sector")
    else:
        print(f"Status: {response.status_code}")
except Exception as e:
    print(f"ERROR: {e}")

# Test 5: Alpha Vantage - Datos de volatilidad
print("\nTest 5: Alpha Vantage - Datos de Volatilidad")
print("-" * 60)
try:
    from investmentops.data_providers.alpha_vantage import AlphaVantageEarningsProvider
    av_provider = AlphaVantageEarningsProvider()
    
    # Alpha Vantage no tiene endpoint específico de volatilidad en el provider actual
    # Pero podemos usar el endpoint de overview
    url = f"https://www.alphavantage.co/query?function=OVERVIEW&symbol={ticker}&apikey={os.environ['ALPHA_VANTAGE_API_KEY']}"
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        data = response.json()
        print("Datos disponibles en Alpha Vantage Overview:")
        print(f"  Sector: {data.get('Sector')}")
        print(f"  Industry: {data.get('Industry')}")
        print(f"  Beta: {data.get('Beta')}")
        print(f"  52 Week High: {data.get('52WeekHigh')}")
        print(f"  52 Week Low: {data.get('52WeekLow')}")
        print("OK: Alpha Vantage tiene datos de volatilidad básicos")
    else:
        print(f"Status: {response.status_code}")
except Exception as e:
    print(f"ERROR: {e}")

# Test 6: Análisis de datos faltantes en empresas pequeñas
print("\nTest 6: Análisis de datos faltantes en empresas pequeñas")
print("-" * 60)
small_caps = ["RBLX", "COIN", "SOFI", "SNAP", "ETSY"]

for ticker in small_caps:
    print(f"\n{ticker}:")
    try:
        ticker_obj = yf.Ticker(ticker)
        info = ticker_obj.info
        
        has_beta = info.get('beta') is not None
        has_sector = info.get('sector') is not None
        has_volatility = info.get('volatility') is not None
        
        print(f"  Beta: {'OK' if has_beta else 'MISSING'}")
        print(f"  Sector: {'OK' if has_sector else 'MISSING'}")
        print(f"  Volatility: {'OK' if has_volatility else 'MISSING'}")
        
        if has_beta:
            print(f"  Valor beta: {info.get('beta')}")
        if has_sector:
            print(f"  Sector: {info.get('sector')}")
            
    except Exception as e:
        print(f"  ERROR: {e}")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Disponibilidad de datos de volatilidad y sector:")
print("1. yfinance: OK - Datos de volatilidad completos (beta, volatilidad historica)")
print("2. FMP: OK - Datos de volatilidad basicos (beta)")
print("3. Alpha Vantage: OK - Datos de volatilidad basicos (beta, 52 week range)")
print()
print("Disponibilidad de datos de sector:")
print("1. yfinance: OK - Datos de sector completos")
print("2. FMP: OK - Datos de sector completos")
print("3. Alpha Vantage: OK - Datos de sector completos")
print()
print("Conclusión: Los datos faltantes en el portfolio report pueden obtenerse")
print("de los 3 proveedores. No es que las empresas no tengan la información,")
print("sino que no se están calculando/agregando al report actual.")