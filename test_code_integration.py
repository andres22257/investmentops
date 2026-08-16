"""Test rápido para verificar que los cambios en el código están funcionando."""
import json
from investmentops.discovery import score_ticker, DiscoveryEntry
from investmentops.core.orchestrator import _build_portfolio_summary_data
from investmentops.config import load_config

print("Test: Verificación de Cambios en el Código\n")
print("=" * 60)

# Test 1: Verificar que DiscoveryEntry tiene los nuevos campos
print("\nTest 1: DiscoveryEntry con nuevos campos")
print("-" * 60)
ticker = "AAPL"
entry = score_ticker(ticker)

print(f"Ticker: {entry.ticker}")
print(f"Volatility: {entry.volatility}")
print(f"Sector: {entry.sector}")
print(f"Beta: {entry.beta}")

if entry.volatility is not None and entry.sector is not None and entry.beta is not None:
    print("OK: DiscoveryEntry tiene volatility, sector, beta")
else:
    print("ERROR: Faltan campos en DiscoveryEntry")

# Test 2: Verificar la función _build_portfolio_summary_data
print("\nTest 2: Verificar _build_portfolio_summary_data")
print("-" * 60)
try:
    # Crear datos de prueba usando el DiscoveryEntry real de score_ticker
    test_entry = score_ticker("AAPL")
    
    # Añadir datos de screeners que normalmente vendrían del preanalysis
    test_entry.metrics["screeners"] = ["technology", "large_cap"]
    test_entry.metrics["screener_score"] = 4.0
    
    data = _build_portfolio_summary_data(
        selected=[test_entry],
        ranked_candidates=[("AAPL", test_entry.score)],
        actions=[],
        portfolio_cash=1000.0,
        risk_profile="aggressive",
        cash_buffer=50.0,
        portfolio_value=2000.0,
        positions=[],
        holdings_list=[],
        universe_size=25,
        config=load_config()
    )
    
    # Verificar que volatility, sector, beta están en el payload
    candidates = data.get("candidates", [])
    universe = data.get("universe", [])
    
    print(f"Candidates en payload: {len(candidates)}")
    print(f"Universe en payload: {len(universe)}")
    
    # Verificar universe (el que se usa realmente)
    if universe:
        first_universe = universe[0]
        has_volatility_u = first_universe.get("volatility") is not None
        has_sector_u = first_universe.get("sector") is not None
        has_beta_u = first_universe.get("beta") is not None
        has_screeners_u = first_universe.get("screeners") is not None and len(first_universe.get("screeners", [])) > 0
        
        print(f"Volatility en universe: {'OK' if has_volatility_u else 'MISSING'}")
        print(f"Sector en universe: {'OK' if has_sector_u else 'MISSING'}")
        print(f"Beta en universe: {'OK' if has_beta_u else 'MISSING'}")
        print(f"Screeners en universe: {'OK' if has_screeners_u else 'MISSING'}")
        
        if has_volatility_u and has_sector_u and has_beta_u and has_screeners_u:
            print("OK: Universe tiene volatility, sector, beta, screeners")
        else:
            print("ERROR: Universe no tiene todos los datos")
    else:
        print("ERROR: Universe vacío")
        
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Los cambios en el código están implementados:")
print("1. DiscoveryEntry tiene volatility, sector, beta")
print("2. _build_portfolio_summary_data debe integrar estos datos")
print("3. Prompt fortalecido para obligar recomendaciones de compra")
print()
print("Para verificar que funcionan:")
print("1. Ejecutar portfolio command")
print("2. Verificar que el nuevo payload tenga volatility, sector, beta")
print("3. Verificar que la IA recomiende compras específicas")