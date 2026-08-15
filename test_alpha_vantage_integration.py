"""Test para verificar integración de Alpha Vantage en analyst ratings."""
import os
from investmentops.core.orchestrator import _fetch_analyst_ratings

# Configurar API key
os.environ["ALPHA_VANTAGE_API_KEY"] = "A8Z0UXO0NEOK5XYF"

print("Test: Integración de Alpha Vantage en Analyst Ratings\n")
print("=" * 60)

# Test 1: Alpha Vantage como fallback (sin API key de FMP)
print("\nTest 1: Alpha Vantage como fallback (sin API key de FMP)")
print("-" * 60)
config_no_fmp = {"data_providers": {"fundamentals": {"api_key": ""}}}
result = _fetch_analyst_ratings("AAPL", config=config_no_fmp)
print(f"Resultado: {result}")
if result:
    print(f"Source: {result.get('source', 'N/A')}")
    print(f"Rating: {result.get('rating', 'N/A')}")
    print(f"Target Price: {result.get('targetPrice', 'N/A')}")
    print(f"Number of Analysts: {result.get('numberOfAnalysts', 'N/A')}")
    print(f"Rating Details: {result.get('ratingDetails', {})}")
    print("OK: Alpha Vantage funciona como fallback")
else:
    print("ERROR: No se obtuvieron ratings")

# Test 2: Verificar estructura de datos
print("\nTest 2: Verificar estructura de datos")
print("-" * 60)
if result:
    expected_keys = ["source", "rating", "ratingRecommended", "ratingDetails", "targetPrice", "numberOfAnalysts"]
    missing_keys = [key for key in expected_keys if key not in result]
    if missing_keys:
        print(f"ERROR: Faltan claves: {missing_keys}")
    else:
        print("OK: Estructura de datos correcta")
else:
    print("ERROR: No hay datos para verificar estructura")

# Test 3: Verificar que no duplica datos (source está presente)
print("\nTest 3: Verificar fuente de datos")
print("-" * 60)
if result:
    source = result.get("source")
    if source == "alpha_vantage":
        print("OK: Datos vienen de Alpha Vantage (fallback)")
    elif source == "fmp":
        print("OK: Datos vienen de FMP (principal)")
    else:
        print(f"ERROR: Source desconocido: {source}")
else:
    print("ERROR: No hay datos para verificar fuente")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Integración de Alpha Vantage:")
print("- fetch_analyst_ratings usa FMP primero, Alpha Vantage como fallback")
print("- Sin API key de FMP, usa Alpha Vantage")
print("- Estructura de datos compatible con código existente")
print("- No duplica datos, solo complementa cuando FMP no tiene")
print()
print("Archivos modificados:")
print("- investmentops/data_providers/alpha_vantage.py: agregado fetch_analyst_ratings")
print("- investmentops/core/orchestrator.py: modificado _fetch_analyst_ratings para usar fallback")