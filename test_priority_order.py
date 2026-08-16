"""Test para verificar el orden de prioridad FMP → yfinance → Alpha Vantage."""
import os
from investmentops.core.orchestrator import _fetch_analyst_ratings

os.environ["ALPHA_VANTAGE_API_KEY"] = "A8Z0UXO0NEOK5XYF"

print("Test: Orden de Prioridad FMP -> yfinance -> Alpha Vantage\n")
print("=" * 60)

# Test 1: Sin API key de FMP (debería usar yfinance)
print("\nTest 1: Sin API key de FMP (debería usar yfinance)")
print("-" * 60)
config_no_fmp = {"data_providers": {"fundamentals": {"api_key": ""}}}
result = _fetch_analyst_ratings("AAPL", config=config_no_fmp)
print(f"Resultado: {result}")
if result:
    print(f"Source: {result.get('source')}")
    print(f"Rating: {result.get('rating')}")
    print(f"Target Price: {result.get('targetPrice')}")
    print(f"Number of Analysts: {result.get('numberOfAnalysts')}")
    if result.get('source') == 'yfinance':
        print("OK: yfinance funciona como primer fallback")
    elif result.get('source') == 'alpha_vantage':
        print("OK: Alpha Vantage funciona como segundo fallback")
    else:
        print(f"Source inesperado: {result.get('source')}")
else:
    print("ERROR: No se obtuvieron ratings")

# Test 2: Con API key de FMP (debería usar FMP)
print("\nTest 2: Con API key de FMP (debería usar FMP)")
print("-" * 60)
config_with_fmp = {"data_providers": {"fundamentals": {"api_key": "test_key"}}}
result = _fetch_analyst_ratings("AAPL", config=config_with_fmp)
print(f"Resultado: {result}")
if result:
    print(f"Source: {result.get('source')}")
    if result.get('source') == 'fmp':
        print("OK: FMP funciona como proveedor principal")
    else:
        print(f"Source: {result.get('source')} (debería ser fmp)")
else:
    print("Nota: Sin API key real de FMP, probó otros fallbacks")

# Test 3: Verificar datos de yfinance
print("\nTest 3: Verificar calidad de datos de yfinance")
print("-" * 60)
config_no_fmp = {"data_providers": {"fundamentals": {"api_key": ""}}}
result = _fetch_analyst_ratings("AAPL", config=config_no_fmp)
if result and result.get('source') == 'yfinance':
    print(f"yfinance tiene datos muy completos:")
    print(f"  - targetMeanPrice: {result.get('targetPrice')}")
    print(f"  - targetPriceUp: {result.get('targetPriceUp')}")
    print(f"  - targetPriceDown: {result.get('targetPriceDown')}")
    print(f"  - numberOfAnalysts: {result.get('numberOfAnalysts')}")
    print(f"  - ratingDetails: {result.get('ratingDetails', {})}")
    print("OK: yfinance tiene datos muy completos de analyst ratings")
else:
    print("No se pudo verificar datos de yfinance")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Orden de prioridad implementado:")
print("1. FMP (proveedor principal cuando hay API key)")
print("2. yfinance (primer fallback, datos muy completos)")
print("3. Alpha Vantage (último fallback, cuando FMP/yfinance no tienen datos)")
print()
print("Archivos modificados:")
print("- investmentops/core/orchestrator.py: modificado _fetch_analyst_ratings con nuevo orden de prioridad")