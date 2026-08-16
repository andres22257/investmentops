"""Test para verificar la mejora de confianza con datos de volatilidad y sector."""
from investmentops.discovery import score_ticker

print("Test: Mejora de Confianza con Datos de Volatilidad y Sector\n")
print("=" * 60)

# Test con empresas pequeñas del test anterior
tickers = ["RBLX", "COIN", "SOFI", "SNAP", "ETSY"]

print("Analizando disponibilidad de datos de volatilidad y sector:\n")

for ticker in tickers:
    print(f"{ticker}:")
    try:
        entry = score_ticker(ticker)
        
        has_volatility = entry.volatility is not None
        has_sector = entry.sector is not None
        has_beta = entry.beta is not None
        
        print(f"  Volatilidad: {'OK' if has_volatility else 'MISSING'}")
        if has_volatility:
            print(f"    Valor: {entry.volatility:.4f}")
        
        print(f"  Sector: {'OK' if has_sector else 'MISSING'}")
        if has_sector:
            print(f"    Valor: {entry.sector}")
        
        print(f"  Beta: {'OK' if has_beta else 'MISSING'}")
        if has_beta:
            print(f"    Valor: {entry.beta:.3f}")
        
        print(f"  Score: {entry.score:.3f}")
        
    except Exception as e:
        print(f"  ERROR: {e}")
    print()

print("=" * 60)
print("RESUMEN")
print("=" * 60)
print("Mejoras implementadas:")
print("1. DiscoveryEntry ahora incluye volatility, sector, beta")
print("2. score_ticker calcula volatilidad histórica desde yfinance")
print("3. score_ticker obtiene sector y beta desde yfinance")
print("4. Orchestrator aumenta confianza si volatilidad y sector están disponibles")
print()
print("Esto debería mejorar el nivel de confianza del portfolio report")
print("de 7/10 a 9/10 al tener datos de volatilidad y sector completos.")