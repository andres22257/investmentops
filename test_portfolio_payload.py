"""Test unitario para verificar que el payload de portfolio incluye noticias de sector y analyst ratings."""
from investmentops.core.orchestrator import _build_portfolio_summary_data
from investmentops.discovery import DiscoveryEntry
from investmentops.data_layer.portfolio import PortfolioPosition

print("Test unitario: Payload de Portfolio con nuevos datos\n")
print("=" * 60)

# Crear datos de prueba
test_entries = [
    DiscoveryEntry(
        ticker="KGC",
        score=0.85,
        metrics={
            "current_price": 27.31,
            "target_mean_price": 35.50,
            "momentum_7d": -0.0119,
            "momentum_30d": 0.1915,
            "volume_spike": 1.5,
            "market_cap": 32400000000,
            "revenue": 7051000000,
            "net_income": 2390000000,
            "forward_pe": 13.55,
            "return_on_equity": 0.125,
        }
    )
]

ranked_candidates = [("KGC", 0.85)]
actions = []
portfolio_cash = 764.77
risk_profile = "aggressive"
cash_buffer = 0.1
portfolio_value = 870.87
positions = [PortfolioPosition(ticker="KGC", shares=3.885, average_cost=25.74)]
holdings_list = ["KGC"]

# Test 1: Construir payload sin API key (fallback)
print("\nTest 1: Payload sin API key de FMP")
print("-" * 60)
try:
    data = _build_portfolio_summary_data(
        selected=test_entries,
        ranked_candidates=ranked_candidates,
        actions=actions,
        portfolio_cash=portfolio_cash,
        risk_profile=risk_profile,
        cash_buffer=cash_buffer,
        portfolio_value=portfolio_value,
        positions=positions,
        holdings_list=holdings_list,
        config={"data_providers": {"fundamentals": {"api_key": ""}}}
    )
    
    print(f"Portfolio profile: {data.get('portfolio_profile', {})}")
    print(f"Number of candidates: {len(data.get('ranked_candidates', []))}")
    
    if data.get('ranked_candidates'):
        candidate = data['ranked_candidates'][0]
        print(f"\nCandidato: {candidate.get('ticker')}")
        print(f"  Sector news: {candidate.get('sector_news', {})}")
        print(f"  Analyst ratings: {candidate.get('analyst_ratings', {})}")
        
        # Verificar que los campos existan
        has_sector_news = 'sector_news' in candidate
        has_analyst_ratings = 'analyst_ratings' in candidate
        
        print(f"\n  Tiene sector_news: {has_sector_news}")
        print(f"  Tiene analyst_ratings: {has_analyst_ratings}")
        
        if has_sector_news:
            print(f"  Sector news count: {candidate['sector_news'].get('count', 0)}")
        
        if has_analyst_ratings:
            print(f"  Analyst rating: {candidate['analyst_ratings'].get('rating', 'N/A')}")
        
        print(f"\nEstructura correcta: {'YES' if has_sector_news and has_analyst_ratings else 'NO'}")
    else:
        print("ERROR: No se generaron ranked_candidates")
        
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("El payload de portfolio:")
print("- Incluye sector_news para cada candidato [PENDIENTE]")
print("- Incluye analyst_ratings para cada candidato [PENDIENTE]")
print("- Funciona en modo fallback sin API key [PENDIENTE]")
print("\nPróximo paso: Verificar que la IA usa estos datos correctamente")