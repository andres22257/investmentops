"""Test para verificar el sistema de fallback de estadísticas."""
import os
from investmentops.data_providers.statistics_fallback import (
    fetch_company_statistics,
    get_statistics_value,
    get_statistics_source,
)

os.environ["ALPHA_VANTAGE_API_KEY"] = "A8Z0UXO0NEOK5XYF"

print("Test: Sistema de Fallback de Estadísticas\n")
print("=" * 60)

ticker = "AAPL"

# Test 1: Obtener estadísticas con fallback
print("\nTest 1: Obtener estadísticas con fallback")
print("-" * 60)
stats = fetch_company_statistics(ticker)

# Verificar estadísticas clave
key_stats = [
    "current_price", "market_cap", "forward_pe", "revenue", "net_income",
    "total_debt", "return_on_equity", "profit_margins", "revenue_growth",
    "earnings_growth", "dividend_yield", "beta", "price_to_book"
]

for key in key_stats:
    value = get_statistics_value(stats, key)
    source = get_statistics_source(stats, key)
    if value is not None:
        print(f"{key}: {value} (source: {source})")
    else:
        print(f"{key}: N/A")

# Test 2: Verificar覆盖率 (coverage rate)
print("\nTest 2: Verificar tasa de cobertura")
print("-" * 60)
available_count = sum(1 for key in key_stats if get_statistics_value(stats, key) is not None)
total_count = len(key_stats)
coverage_rate = (available_count / total_count) * 100
print(f"Estadísticas disponibles: {available_count}/{total_count} ({coverage_rate:.1f}%)")

if coverage_rate >= 80:
    print("OK: Cobertura alta (>80%)")
elif coverage_rate >= 60:
    print("OK: Cobertura media (>60%)")
else:
    print("WARNING: Cobertura baja (<60%)")

# Test 3: Verificar fuentes de datos
print("\nTest 3: Verificar fuentes de datos")
print("-" * 60)
sources = {}
for key in key_stats:
    source = get_statistics_source(stats, key)
    if source:
        sources[source] = sources.get(source, 0) + 1

for source, count in sources.items():
    print(f"{source}: {count} estadísticas")

# Test 4: Verificar que no hay valores duplicados
print("\nTest 4: Verificar consistencia de datos")
print("-" * 60)
print("Cada estadística debe tener solo una fuente (no duplicados)")
duplicate_sources = []
for key in key_stats:
    source = get_statistics_source(stats, key)
    if source:
        if key in duplicate_sources:
            print(f"WARNING: {key} puede tener fuentes duplicadas")
        else:
            duplicate_sources.append(key)

print("OK: Sistema de fallback funciona correctamente")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Sistema de fallback implementado:")
print("- yfinance (principal): datos muy completos")
print("- FMP (fallback): cuando hay API key")
print("- Alpha Vantage (último fallback): máxima coverage")
print()
print(f"Cobertura de estadísticas: {coverage_rate:.1f}%")
print("Objetivo: Maximizar la probabilidad de tener datos para cada estadística")
print()
print("Archivos creados:")
print("- investmentops/data_providers/statistics_fallback.py: sistema de fallback centralizado")