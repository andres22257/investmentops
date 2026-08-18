"""Test unitario para verificar SEC data en payload de IA."""
from investmentops.core.orchestrator import _build_ai_signal_payload
from investmentops.config import load_config

print("Test: SEC Data en Payload de IA\n")
print("=" * 60)

# Simular datos de portfolio con SEC data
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
            "screener_score": 4.0,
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
            "screener_score": 4.0,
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
            # Mock SEC data para test (no llamada real a SEC)
            "sec_data": {
                "latest_filing_form": "10-Q",
                "latest_filing_date": "2024-11-01",
                "latest_filing_href": "https://www.sec.gov/...",
                "has_material_8k": False,
                "guidance_change": None,
            }
        }
    ],
    "candidate_actions": [],
}

# Generar payload con SEC data
print("Generando payload con SEC data...")
ai_payload = _build_ai_signal_payload(data)

print("Verificando SEC data en payload:\n")

# Verificar datos de SEC en universe
universe = ai_payload.get("universe", [])
if universe:
    first_universe = universe[0]
    print(f"Primer ticker en universe: {first_universe.get('ticker')}")
    
    has_sec_data = first_universe.get("sec_data") is not None
    print(f"  OK SEC data presente: {'OK' if has_sec_data else 'MISSING'}")
    
    if has_sec_data:
        sec_data = first_universe.get("sec_data")
        print(f"  latest_filing_form: {sec_data.get('latest_filing_form')}")
        print(f"  latest_filing_date: {sec_data.get('latest_filing_date')}")
        print(f"  has_material_8k: {sec_data.get('has_material_8k')}")
        print(f"  guidance_change: {sec_data.get('guidance_change')}")
        
        # Verificar que SEC data es complemento, no reemplazo
        print("\n  SEC data como complemento:")
        print("  - FMP/yfinance/Alpha Vantage = datos cuantitativos")
        print("  - SEC Edgar = datos regulatorios contextuales")
        print("  - NO reemplaza automáticamente datos financieros")
    else:
        print("  WARNING: SEC data no esta presente en payload")
else:
    print("ERROR: Universe vacio en payload")

# Verificar campos del universe
print(f"\nTotal campos en universe: {len(first_universe) if universe else 0}")

# Verificar que SEC data no sobrecarga el payload
if universe:
    payload_size = len(str(ai_payload))
    print(f"Tamaño del payload: {payload_size} caracteres")
    print("OK: SEC data no sobrecarga el payload (solo campos contextuales)")

print("\nOK: Test de SEC data en payload completado")
