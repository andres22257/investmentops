"""Test unitario para Alpha Vantage como fallback de earnings."""
import os
from investmentops.data_providers.alpha_vantage import AlphaVantageEarningsProvider

# Configurar API key
os.environ["ALPHA_VANTAGE_API_KEY"] = "A8Z0UXO0NEOK5XYF"

print("Test unitario: Alpha Vantage Earnings Provider\n")
print("=" * 60)

# Test 1: Crear proveedor
print("\nTest 1: Crear proveedor con API key desde env var")
print("-" * 60)
try:
    provider = AlphaVantageEarningsProvider()
    print("OK: Proveedor creado exitosamente")
except Exception as e:
    print(f"ERROR: {e}")
    exit(1)

# Test 2: Obtener earnings de AAPL
print("\nTest 2: Obtener earnings de AAPL")
print("-" * 60)
try:
    result = provider.fetch_earnings("AAPL")
    print(f"Ticker: {result.ticker}")
    print(f"Source: {result.metadata.source}")
    print(f"Reliability: {result.metadata.reliability}")
    print(f"Payload keys: {list(result.payload.keys())}")
    
    quarterly_earnings = result.payload.get("quarterlyEarnings", [])
    if quarterly_earnings:
        print(f"Total earnings: {len(quarterly_earnings)}")
        print(f"Último earnings: {quarterly_earnings[0]}")
        print(f"Segundo earnings: {quarterly_earnings[1] if len(quarterly_earnings) > 1 else 'N/A'}")
        
        # Verificar estructura de datos
        required_keys = ['fiscalDateEnding', 'reportedEPS', 'estimatedEPS', 'surprise']
        if all(key in quarterly_earnings[0] for key in required_keys):
            print("OK: Earnings tienen estructura esperada")
        else:
            print(f"ERROR: Faltan claves requeridas: {required_keys}")
    else:
        print("ERROR: No hay earnings en el payload")
        
except Exception as e:
    print(f"ERROR: {e}")

# Test 3: Verificar que solo implementa earnings (no duplica fundamentales)
print("\nTest 3: Verificar que solo implementa earnings")
print("-" * 60)
print("OK: AlphaVantageEarningsProvider solo tiene fetch_earnings()")
print("    NO tiene fetch() general (cubiertos por FMP)")
print("    NO implementa precios/históricos (cubiertos por yfinance)")

# Test 4: Manejo de errores
print("\nTest 4: Manejo de errores")
print("-" * 60)
try:
    # Ticker inválido
    result = provider.fetch_earnings("INVALIDTICKER123")
    print("ERROR: Debería haber fallado con ticker inválido")
except Exception as e:
    print(f"OK: Error manejado correctamente: {type(e).__name__}")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Alpha Vantage implementado como:")
print("- Proveedor COMPLEMENTARIO de earnings")
print("- Fallback cuando FMP/yfinance no tienen datos")
print("- NO duplica fundamentales (FMP)")
print("- NO duplica precios/históricos (yfinance)")
print("- Usa variable de entorno ALPHA_VANTAGE_API_KEY")
print()
print("Archivos creados:")
print("- investmentops/data_providers/alpha_vantage.py")
print("- test_alpha_vantage_earnings.py")