"""Test unitario para verificar el payload mejorado enviado a la IA."""
from investmentops.core.orchestrator import _build_ai_signal_payload
from investmentops.discovery import score_ticker
from investmentops.config import load_config

print("Test: Payload Mejorado para IA\n")
print("=" * 60)

# Crear DiscoveryEntry real
ticker = "AAPL"
entry = score_ticker(ticker)

# Añadir datos de los 3 proveedores
entry.metrics["screeners"] = ["technology", "large_cap"]
entry.metrics["screener_score"] = 4.0
entry.metrics["current_percentile"] = 65.0
entry.metrics["volatility"] = entry.volatility
entry.metrics["volume_spike"] = 1.5
entry.metrics["momentum_7d"] = 0.02
entry.metrics["momentum_30d"] = 0.05
entry.metrics["momentum_90d"] = 0.08
entry.metrics["profit_margins"] = 0.25
entry.metrics["operating_margins"] = 0.30
entry.metrics["return_on_assets"] = 0.15
entry.metrics["dividend_yield"] = 0.005
entry.metrics["current_ratio"] = 1.5
entry.metrics["price_to_book"] = 25.0
entry.metrics["price_to_sales"] = 7.0
entry.metrics["consistency_score"] = 0.8
entry.metrics["margin_consistency"] = 0.75
entry.metrics["roe_consistency"] = 0.70
entry.metrics["cashflow_consistency"] = 0.65
entry.metrics["recommended_buy_price"] = 145.0
entry.metrics["recommended_sell_price"] = 185.0
entry.metrics["drawdown"] = 0.15

# Simular datos de portfolio
data = {
    "portfolio_profile": {
        "cash": 1000.0,
        "risk_profile": "aggressive",
    },
    "analysis_context": {
        "notes": ["Test analysis"],
        "available_sections": ["ranking", "shortlist"],
        "missing_sections": [],
        "has_sector_news": True,
    },
    "universe_size": 30,
    "ranked_candidates": [
        {
            "ticker": "AAPL",
            "score": 0.85,
            "current_price": 150.0,
            "target_price": 180.0,
            "backtest_return": 0.12,
            "momentum_7d": 0.02,
            "momentum_30d": 0.05,
            "momentum_90d": 0.08,
            "volume_spike": 1.5,
            "market_cap": 2.5e12,
            "forward_pe": 25.0,
            "return_on_equity": 0.30,
            "recommendation_key": "buy",
            "category_scores": {
                "momentum": 0.7,
                "valuation": 0.8,
                "growth": 0.75,
                "quality": 0.85,
                "risk": 0.6,
                "consistency": 0.9,
            },
            "preanalysis_reason": "Strong fundamentals",
            "warnings": [],
            "screeners": ["technology", "large_cap"],
            "screener_score": 4.0,  # NEW: Add explicit screener_score
            "available_metrics": ["volatility", "sector", "beta"],
            "missing_metrics": [],
        }
    ],
    "universe": [
        {
            "ticker": "AAPL",
            "score": 0.85,
            "current_price": 150.0,
            "target_price": 180.0,
            "backtest_return": 0.12,
            "momentum_7d": 0.02,
            "momentum_30d": 0.05,
            "momentum_90d": 0.08,
            "volume_spike": 1.5,
            "market_cap": 2.5e12,
            "forward_pe": 25.0,
            "return_on_equity": 0.30,
            "quality_score": 0.85,
            "revenue_growth": 0.08,
            "earnings_growth": 0.12,
            "debt_to_equity": 0.15,
            "institutional_percent": 0.60,
            "screeners": ["technology", "large_cap"],
            "screener_score": 4.0,  # NEW: Add explicit screener_score
            "available_metrics": ["volatility", "sector", "beta"],
            "missing_metrics": [],
            "volatility": 0.27,
            "sector": "Technology",
            "beta": 1.1,
            "profit_margins": 0.25,
            "operating_margins": 0.30,
            "return_on_assets": 0.15,
            "dividend_yield": 0.005,
            "current_ratio": 1.5,
            "price_to_book": 25.0,
            "price_to_sales": 7.0,
            "consistency_score": 0.8,
            "margin_consistency": 0.75,
            "roe_consistency": 0.70,
            "cashflow_consistency": 0.65,
            "recommended_buy_price": 145.0,
            "recommended_sell_price": 185.0,
            "current_percentile": 65.0,
            "position_classification": "FAIR_VALUE",
            "drawdown": 0.15,
        }
    ],
    "candidate_actions": [],
}

# Generar payload mejorado
ai_payload = _build_ai_signal_payload(data)

print("Verificando payload mejorado para IA:\n")

# Verificar datos de los 3 proveedores en contexto
context = ai_payload.get("analysis_context", {})
has_data_sources = "data_sources" in context
has_analyst_ratings = context.get("analyst_ratings_available", False)
has_sector_news = context.get("sector_news_available", False)

print("Contexto de IA:")
print(f"  OK Data sources: {'OK' if has_data_sources else 'MISSING'}")
if has_data_sources:
    ds = context["data_sources"]
    print(f"    Primary: {ds.get('primary')}")
    print(f"    Fallback 1: {ds.get('fallback_1')}")
    print(f"    Fallback 2: {ds.get('fallback_2')}")
    print(f"    SEC Filings: {ds.get('sec_filings')}")
print(f"  OK Analyst ratings available: {'OK' if has_analyst_ratings else 'MISSING'}")
print(f"  OK Sector news available: {'OK' if has_sector_news else 'MISSING'}")

# Verificar datos enriquecidos en universe
universe = ai_payload.get("universe", [])
if universe:
    first_universe = universe[0]
    print(f"\nPrimer ticker en universe: {first_universe.get('ticker')}")
    
    # Datos básicos
    has_basic = all([
        first_universe.get("score") is not None,
        first_universe.get("current_price") is not None,
        first_universe.get("target_price") is not None,
    ])
    print(f"  OK Datos basicos: {'OK' if has_basic else 'MISSING'}")
    
    # Datos de los 3 proveedores (nuevos)
    has_enhanced = all([
        first_universe.get("volatility") is not None,
        first_universe.get("sector") is not None,
        first_universe.get("beta") is not None,
        first_universe.get("profit_margins") is not None,
        first_universe.get("operating_margins") is not None,
        first_universe.get("return_on_assets") is not None,
        first_universe.get("dividend_yield") is not None,
        first_universe.get("current_ratio") is not None,
        first_universe.get("price_to_book") is not None,
        first_universe.get("price_to_sales") is not None,
    ])
    print(f"  OK Datos de 3 proveedores: {'OK' if has_enhanced else 'MISSING'}")
    
    # Datos de consistencia (nuevos)
    has_consistency = all([
        first_universe.get("consistency_score") is not None,
        first_universe.get("margin_consistency") is not None,
        first_universe.get("roe_consistency") is not None,
        first_universe.get("cashflow_consistency") is not None,
    ])
    print(f"  OK Datos de consistencia: {'OK' if has_consistency else 'MISSING'}")
    
    # Datos de precio recomendado (nuevos)
    has_price_stats = all([
        first_universe.get("recommended_buy_price") is not None,
        first_universe.get("recommended_sell_price") is not None,
        first_universe.get("current_percentile") is not None,
        first_universe.get("position_classification") is not None,
        first_universe.get("drawdown") is not None,
    ])
    print(f"  OK Datos de precio recomendado: {'OK' if has_price_stats else 'MISSING'}")
    
    # Datos de screener (nuevo - explícito)
    has_screener_score = first_universe.get("screener_score") is not None
    has_screeners = first_universe.get("screeners") is not None and len(first_universe.get("screeners", [])) > 0
    print(f"  OK Screener score explícito: {'OK' if has_screener_score else 'MISSING'}")
    print(f"  OK Screeners list: {'OK' if has_screeners else 'MISSING'}")
    
    if all([has_basic, has_enhanced, has_consistency, has_price_stats, has_screener_score, has_screeners]):
        print("\nOK: Payload tiene todos los datos mejorados para IA (incluyendo screener_score explícito)")
    else:
        print("\nERROR: Faltan datos mejorados en el payload")
else:
    print("ERROR: Universe vacio en payload")

print(f"\nTotal campos en universe: {len(first_universe) if universe else 0}")
print(f"Total campos en context: {len(context)}")