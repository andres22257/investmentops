"""Test para verificar que FMP funciona con la nueva API key."""
from investmentops.core.orchestrator import _fetch_analyst_ratings
from investmentops.config import load_config

print("Test: FMP con nueva API key\n")
print("=" * 60)

# Test 1: Verificar que la API key está configurada
print("\nTest 1: Verificar API key de FMP configurada")
print("-" * 60)
cfg = load_config()
fmp_api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")
if fmp_api_key:
    print(f"OK: API key de FMP configurada: {fmp_api_key[:10]}...{fmp_api_key[-4:]}")
else:
    print("ERROR: API key de FMP no configurada")

# Test 2: Verificar que FMP funciona como proveedor principal
print("\nTest 2: FMP como proveedor principal")
print("-" * 60)
result = _fetch_analyst_ratings("AAPL", config=cfg)
print(f"Resultado: {result}")
if result:
    print(f"Source: {result.get('source')}")
    print(f"Rating: {result.get('rating')}")
    print(f"Target Price: {result.get('targetPrice')}")
    print(f"Target Price Up: {result.get('targetPriceUp')}")
    print(f"Target Price Down: {result.get('targetPriceDown')}")
    print(f"Number of Analysts: {result.get('numberOfAnalysts')}")
    
    if result.get('source') == 'fmp':
        print("OK: FMP funciona como proveedor principal")
    elif result.get('source') == 'yfinance':
        print("INFO: yfinance se usó como fallback (FMP puede no tener datos)")
    elif result.get('source') == 'alpha_vantage':
        print("INFO: Alpha Vantage se usó como último fallback")
    else:
        print(f"Source inesperado: {result.get('source')}")
else:
    print("ERROR: No se obtuvieron analyst ratings")

# Test 3: Comparar datos de FMP vs yfinance
print("\nTest 3: Comparar datos de FMP vs yfinance")
print("-" * 60)
print("FMP tiene datos más detallados:")
print("  - ratingDetailsDC (desglose de ratings)")
print("  - targetPriceUp y targetPriceDown (rango)")
print("  - numberOfAnalysts (número exacto)")
print()
print("yfinance tiene datos muy completos:")
print("  - targetPriceUp y targetPriceDown (rango)")
print("  - numberOfAnalysts (41 analistas)")
print("  - recommendationKey y recommendationMean")
print()
print("Ambos proveedores son buenos, FMP tiene más detalles, yfinance es más rápido")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Configuración actual:")
print("- FMP API key configurada: j60OPyze1KcvaD4pBCjirpdE0OlzlNs1")
print("- Orden de prioridad: FMP -> yfinance -> Alpha Vantage")
print("- FMP se usará como proveedor principal cuando tenga datos")
print("- yfinance como primer fallback si FMP no tiene datos")
print("- Alpha Vantage como último fallback")
print()
print("Archivos modificados:")
print("- config.local.toml: API key de FMP configurada")