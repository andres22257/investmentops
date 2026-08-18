"""Test unitario para verificar el cálculo de confianza con datos agregados."""
from investmentops.discovery import score_ticker
from investmentops.core.orchestrator import _build_portfolio_summary_data
from investmentops.config import load_config

print("Test: Cálculo de Confianza con Datos Agregados\n")
print("=" * 60)

# Crear DiscoveryEntry real
ticker = "AAPL"
entry = score_ticker(ticker)

# Añadir screeners a metrics
entry.metrics["screeners"] = ["technology", "large_cap"]
entry.metrics["screener_score"] = 4.0

# Añadir datos que deberían estar disponibles
entry.metrics["current_percentile"] = 65.0
entry.metrics["volatility"] = entry.volatility
entry.metrics["volume_spike"] = 1.5
entry.metrics["momentum_7d"] = 0.02
entry.metrics["momentum_30d"] = 0.05
entry.metrics["momentum_90d"] = 0.08

print(f"DiscoveryEntry para {ticker}:")
print(f"  Volatility: {entry.volatility}")
print(f"  Sector: {entry.sector}")
print(f"  Beta: {entry.beta}")
print(f"  current_percentile: {entry.metrics.get('current_percentile')}")
print(f"  volume_spike: {entry.metrics.get('volume_spike')}")
print(f"  screeners: {entry.metrics.get('screeners', [])}")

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
    universe_size=30,
    config=load_config()
)

# Verificar datos en universe
universe = data.get("universe", [])
print(f"\nUniverse en payload: {len(universe)}")

if universe:
    first_universe = universe[0]
    print(f"\nPrimer ticker en universe: {first_universe.get('ticker')}")
    print(f"  current_percentile: {first_universe.get('current_percentile')}")
    print(f"  volatility: {first_universe.get('volatility')}")
    print(f"  volume_spike: {first_universe.get('volume_spike')}")
    print(f"  sector: {first_universe.get('sector')}")
    print(f"  beta: {first_universe.get('beta')}")
    print(f"  screeners: {first_universe.get('screeners', [])}")
    
    # Calcular confianza manualmente según la lógica del código
    print("\nCalculando nivel de confianza...")
    confidence_score = 0
    
    # Base: ranking y shortlist
    if data.get("ranked_candidates"):
        confidence_score += 2
        print("  +2: ranked_candidates disponibles")
    if data.get("shortlist_evidence"):
        confidence_score += 2
        print("  +2: shortlist_evidence disponible")
    
    # Evidence of actionable suggestions
    if data.get("actions"):
        confidence_score += 2
        print("  +2: actions disponibles")
    
    # Breadth of ranked candidates
    if len(data.get("ranked_candidates", [])) >= 3:
        confidence_score += 1
        print("  +1: >= 3 ranked candidates")
    
    # Price statistics
    price_stats_count = sum(1 for a in data.get("actions", []) if getattr(a, 'price_statistics', None) is not None)
    if price_stats_count >= max(1, len(data.get("actions", [])) // 3 if data.get("actions") else 1):
        confidence_score += 1
        print("  +1: price statistics disponibles")
    
    # Consistency metrics
    consistency_count = 0
    for ev in data.get("shortlist_evidence", []):
        if ev.get('margin_consistency') is not None or ev.get('roe_consistency') is not None or ev.get('cashflow_consistency') is not None:
            consistency_count += 1
    if data.get("shortlist_evidence") and consistency_count >= max(1, len(data.get("shortlist_evidence", [])) // 4):
        confidence_score += 1
        print("  +1: consistency metrics disponibles")
    
    # Screeners
    screener_presence = any((ev.get('screener_score') or 0) > 0 for ev in data.get("shortlist_evidence", []))
    if screener_presence:
        confidence_score += 1
        print("  +1: screeners disponibles")
    
    # Volatility (del universe)
    volatility_available = any(item.get("volatility") is not None for item in data.get("universe", []))
    if volatility_available:
        confidence_score += 1
        print("  +1: volatility disponible")
    
    # Sector (del universe)
    sector_available = any(item.get("sector") is not None for item in data.get("universe", []))
    if sector_available:
        confidence_score += 1
        print("  +1: sector disponible")
    
    confidence_score = min(10, confidence_score)
    print(f"\nNivel de confianza: {confidence_score}/10")
    
    # Verificar datos disponibles
    has_current_percentile = first_universe.get("current_percentile") is not None
    has_volatility = first_universe.get("volatility") is not None
    has_volume_spike = first_universe.get("volume_spike") is not None
    has_sector = first_universe.get("sector") is not None
    has_beta = first_universe.get("beta") is not None
    has_screeners = first_universe.get("screeners") is not None and len(first_universe.get("screeners", [])) > 0
    
    print("\nVerificación de datos:")
    print(f"  current_percentile: {'OK' if has_current_percentile else 'MISSING'}")
    print(f"  volatility: {'OK' if has_volatility else 'MISSING'}")
    print(f"  volume_spike: {'OK' if has_volume_spike else 'MISSING'}")
    print(f"  sector: {'OK' if has_sector else 'MISSING'}")
    print(f"  beta: {'OK' if has_beta else 'MISSING'}")
    print(f"  screeners: {'OK' if has_screeners else 'MISSING'}")
    
    if has_current_percentile and has_volatility and has_volume_spike and has_sector and has_beta and has_screeners:
        print("\nOK: Todos los datos necesarios están disponibles")
        if confidence_score >= 9:
            print("OK: Nivel de confianza alto (>= 9/10)")
        else:
            print(f"ADVERTENCIA: Nivel de confianza {confidence_score}/10, esperaba >= 9/10")
    else:
        print("\nERROR: Faltan datos necesarios para confianza alta")