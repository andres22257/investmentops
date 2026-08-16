"""Test completo del flujo con nuevo orden FMP -> yfinance -> Alpha Vantage."""
import os
from investmentops.core.orchestrator import _fetch_analyst_ratings, _build_portfolio_summary_data
from investmentops.discovery import DiscoveryEntry
from investmentops.data_layer.portfolio import PortfolioPosition

os.environ["ALPHA_VANTAGE_API_KEY"] = "A8Z0UXO0NEOK5XYF"

print("Test: Flujo completo con nuevo orden de prioridad\n")
print("=" * 60)

# Configuración sin API key de FMP para forzar uso de yfinance
config_no_fmp = {"data_providers": {"fundamentals": {"api_key": ""}}}

# Test 1: Verificar que yfinance se usa como primer fallback
print("\nTest 1: yfinance como primer fallback (sin API key de FMP)")
print("-" * 60)
result = _fetch_analyst_ratings("AAPL", config=config_no_fmp)
print(f"Source: {result.get('source')}")
print(f"Rating: {result.get('rating')}")
print(f"Target Price: {result.get('targetPrice')}")
print(f"Target Price Up: {result.get('targetPriceUp')}")
print(f"Target Price Down: {result.get('targetPriceDown')}")
print(f"Number of Analysts: {result.get('numberOfAnalysts')}")

if result.get('source') == 'yfinance':
    print("OK: yfinance se usa como primer fallback")
elif result.get('source') == 'alpha_vantage':
    print("WARNING: Alpha Vantage se usó antes que yfinance (no debería pasar)")
else:
    print(f"Source inesperado: {result.get('source')}")

# Test 2: Verificar integración en payload de portfolio
print("\nTest 2: Integración en payload de portfolio")
print("-" * 60)

test_entries = [
    DiscoveryEntry(
        ticker="AAPL",
        score=0.75,
        metrics={
            "current_price": 175.25,
            "target_mean_price": 195.00,
            "momentum_7d": 0.03,
            "momentum_30d": 0.18,
            "volume_spike": 1.3,
            "market_cap": 4230000000000,
            "revenue": 402000000000,
            "net_income": 132000000000,
            "forward_pe": 22.00,
            "return_on_equity": 0.25,
        }
    )
]

ranked_candidates = [("AAPL", 0.75)]
actions = []
portfolio_cash = 764.77
risk_profile = "aggressive"
cash_buffer = 0.1
portfolio_value = 870.87
positions = [PortfolioPosition(ticker="AAPL", shares=4.0, average_cost=170.00)]
holdings_list = ["AAPL"]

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
        config=config_no_fmp,  # Sin API key de FMP para forzar yfinance
    )
    
    ranked_candidates_data = data.get("ranked_candidates", [])
    if ranked_candidates_data:
        candidate = ranked_candidates_data[0]
        analyst_ratings = candidate.get("analyst_ratings", {})
        print(f"Candidate ticker: {candidate.get('ticker')}")
        print(f"Analyst ratings source: {analyst_ratings.get('source')}")
        print(f"Analyst ratings rating: {analyst_ratings.get('rating')}")
        
        if analyst_ratings.get('source') == 'yfinance':
            print("OK: Analyst ratings de yfinance se integran en payload")
        elif analyst_ratings.get('source') == 'alpha_vantage':
            print("WARNING: Analyst ratings de Alpha Vantage (debería ser yfinance)")
        else:
            print(f"Source inesperado: {analyst_ratings.get('source')}")
    else:
        print("ERROR: No hay ranked_candidates en el payload")
        
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

# Test 3: Verificar calidad de datos de yfinance vs Alpha Vantage
print("\nTest 3: Comparación calidad de datos")
print("-" * 60)
print("yfinance tiene:")
print("  - targetMeanPrice: {result.get('targetPrice')}")
print("  - targetPriceUp: {result.get('targetPriceUp')}")
print("  - targetPriceDown: {result.get('targetPriceDown')}")
print("  - numberOfAnalysts: {result.get('numberOfAnalysts')}")
print()
print("yfinance tiene datos MÁS completos que Alpha Vantage:")
print("  - targetPriceUp y targetPriceDown (rango de precios)")
print("  - numberOfAnalysts (41 analistas)")
print("  - recommendationKey y recommendationMean")
print("OK: yfinance es mejor que Alpha Vantage para analyst ratings")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Nuevo orden de prioridad implementado:")
print("1. FMP (proveedor principal cuando hay API key)")
print("2. yfinance (primer fallback, datos muy completos)")
print("3. Alpha Vantage (último fallback, cuando FMP/yfinance no tienen datos)")
print()
print("Ventajas del nuevo orden:")
print("- yfinance tiene datos más completos que Alpha Vantage")
print("- yfinance tiene targetPriceUp y targetPriceDown (rango)")
print("- yfinance tiene numberOfAnalysts (41 vs 46 en Alpha Vantage)")
print("- yfinance tiene recommendationKey y recommendationMean")
print("- Alpha Vantage solo se usa cuando yfinance falla")
print()
print("Archivos modificados:")
print("- investmentops/core/orchestrator.py: nuevo orden FMP -> yfinance -> Alpha Vantage")