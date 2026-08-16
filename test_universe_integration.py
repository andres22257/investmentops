"""Test unitario rápido para verificar que volatility, sector, beta se agregan al universe."""
from investmentops.discovery import score_ticker
from investmentops.core.orchestrator import _build_portfolio_summary_data
from investmentops.config import load_config

print("Test: Universe Integration de Volatility, Sector, Beta\n")
print("=" * 60)

# Crear DiscoveryEntry real
ticker = "AAPL"
entry = score_ticker(ticker)

# Añadir screeners a metrics
entry.metrics["screeners"] = ["technology", "large_cap"]
entry.metrics["screener_score"] = 4.0

print(f"DiscoveryEntry para {ticker}:")
print(f"  Volatility: {entry.volatility}")
print(f"  Sector: {entry.sector}")
print(f"  Beta: {entry.beta}")
print(f"  Screeners en metrics: {entry.metrics.get('screeners', [])}")

# Crear payload usando _build_portfolio_summary_data
data = _build_portfolio_summary_data(
    selected=[entry],
    ranked_candidates=[(ticker, entry.score)],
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

# Verificar universe
universe = data.get("universe", [])
print(f"\nUniverse en payload: {len(universe)}")

if universe:
    first_universe = universe[0]
    print(f"\nPrimer ticker en universe: {first_universe.get('ticker')}")
    print(f"  Volatility: {first_universe.get('volatility')}")
    print(f"  Sector: {first_universe.get('sector')}")
    print(f"  Beta: {first_universe.get('beta')}")
    print(f"  Screeners: {first_universe.get('screeners', [])}")
    
    has_volatility = first_universe.get("volatility") is not None
    has_sector = first_universe.get("sector") is not None
    has_beta = first_universe.get("beta") is not None
    has_screeners = first_universe.get("screeners") is not None and len(first_universe.get("screeners", [])) > 0
    
    if has_volatility and has_sector and has_beta and has_screeners:
        print("\nOK: Universe tiene volatility, sector, beta, screeners")
    else:
        print("\nERROR: Universe no tiene todos los datos")
else:
    print("ERROR: Universe vacío")