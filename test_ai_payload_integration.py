"""Test para verificar la integración de nuevos datos en el payload de IA."""
import json
from investmentops.discovery import score_ticker

print("Test: Integración de Nuevos Datos en Payload de IA\n")
print("=" * 60)

# Test 1: Verificar que DiscoveryEntry tiene los nuevos campos
print("\nTest 1: DiscoveryEntry con nuevos campos")
print("-" * 60)
ticker = "AAPL"
entry = score_ticker(ticker)

print(f"Ticker: {entry.ticker}")
print(f"Score: {entry.score:.3f}")
print(f"Volatility: {entry.volatility}")
print(f"Sector: {entry.sector}")
print(f"Beta: {entry.beta}")

has_volatility = entry.volatility is not None
has_sector = entry.sector is not None
has_beta = entry.beta is not None

if has_volatility and has_sector and has_beta:
    print("OK: DiscoveryEntry tiene volatility, sector, beta")
else:
    print("ERROR: Faltan campos en DiscoveryEntry")

# Test 2: Verificar el payload de IA anterior
print("\nTest 2: Verificar payload de IA anterior")
print("-" * 60)
try:
    with open('.tmp_last_ai_payload.json', 'r', encoding='utf-8') as f:
        payload = json.load(f)
    
    # Verificar si los nuevos datos están en el payload
    first_candidate = payload.get("universe", [{}])[0]
    
    has_volatility_payload = first_candidate.get("volatility") is not None
    has_sector_payload = first_candidate.get("sector") is not None
    has_beta_payload = first_candidate.get("beta") is not None
    has_screeners_payload = first_candidate.get("screeners") is not None and len(first_candidate.get("screeners", [])) > 0
    has_analyst_ratings = first_candidate.get("analyst_ratings") is not None and len(first_candidate.get("analyst_ratings", {})) > 0
    
    print(f"Volatility en payload: {'OK' if has_volatility_payload else 'MISSING'}")
    print(f"Sector en payload: {'OK' if has_sector_payload else 'MISSING'}")
    print(f"Beta en payload: {'OK' if has_beta_payload else 'MISSING'}")
    print(f"Screeners en payload: {'OK' if has_screeners_payload else 'MISSING'}")
    print(f"Analyst ratings en payload: {'OK' if has_analyst_ratings else 'MISSING'}")
    
    if has_volatility_payload and has_sector_payload and has_beta_payload:
        print("OK: Nuevos datos integrados en payload")
    else:
        print("WARNING: Faltan datos en payload - es necesario regenerar el report")
        
except FileNotFoundError:
    print("INFO: No hay payload anterior para comparar")
except Exception as e:
    print(f"ERROR: {e}")

# Test 3: Verificar analyst ratings
print("\nTest 3: Verificar analyst ratings")
print("-" * 60)
try:
    from investmentops.core.orchestrator import _fetch_analyst_ratings
    from investmentops.config import load_config
    
    cfg = load_config()
    ratings = _fetch_analyst_ratings(ticker, config=cfg)
    
    print(f"Analyst ratings para {ticker}:")
    print(f"  Source: {ratings.get('source')}")
    print(f"  Rating: {ratings.get('rating')}")
    print(f"  Target Price: {ratings.get('targetPrice')}")
    print(f"  Number of Analysts: {ratings.get('numberOfAnalysts')}")
    
    if ratings and len(ratings) > 0:
        print("OK: Analyst ratings funcionan")
    else:
        print("WARNING: Analyst ratings vacíos")
        
except Exception as e:
    print(f"ERROR: {e}")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Cambios implementados:")
print("1. DiscoveryEntry ahora incluye volatility, sector, beta")
print("2. _build_portfolio_summary_data incluye estos datos en el payload")
print("3. _build_portfolio_preanalysis_rows incluye screeners en metrics")
print("4. Prompt de portfolio fortalecido para obligar recomendaciones de compra")
print()
print("Para verificar la integración completa:")
print("1. Ejecutar portfolio command para regenerar el report")
print("2. Verificar que el nuevo payload tenga volatility, sector, beta, screeners")
print("3. Verificar que la IA recomiende compras específicas con cantidades y precios")