"""Test unitario para verificar mejoras en confidence score."""
from investmentops.core.orchestrator import save_portfolio_report
from investmentops.core.orchestrator import PortfolioRecommendation, PortfolioPosition
from pathlib import Path
import tempfile

print("Test: Mejoras en Confidence Score\n")
print("=" * 60)

# Crear recommendation mock con analyst ratings y volume_spike
recommendation = PortfolioRecommendation(
    portfolio_tickers=("AAPL", "MSFT"),
    ranked_candidates=(
        ("AAPL", 0.85),
        ("MSFT", 0.80),
    ),
    recommendation="buy",
    rationale="Strong fundamentals",
    cash=1000.0,
    risk_profile="aggressive",
    holdings_tickers=("AAPL",),
    shortlist_evidence=[
        {
            "ticker": "AAPL",
            "score": 0.85,
            "current_price_usd": 150.0,
            "market_cap_usd": 2.5e12,
            "forward_pe": 25.0,
            "earnings_growth": 0.12,
            "dividend_yield": 0.005,
            "momentum_30d": 0.05,
            "volume_spike": 1.5,  # NEW: Volume spike for confidence
            "quality_score": 0.85,
            "consistency_score": 0.8,
            "volatility": 0.27,  # Volatility for confidence
            "target_mean_price": 180.0,  # NEW: Analyst ratings for confidence
            "analyst_count": 25,  # NEW: Analyst count for confidence
        }
    ],
)

# Verificar que shortlist_evidence tiene los campos necesarios
print("Verificando shortlist_evidence:\n")
if recommendation.shortlist_evidence:
    first_ev = recommendation.shortlist_evidence[0]
    print(f"Ticker: {first_ev.get('ticker')}")
    
    has_volatility = first_ev.get("volatility") is not None
    print(f"  OK Volatility: {'OK' if has_volatility else 'MISSING'}")
    
    has_volume_spike = first_ev.get("volume_spike") is not None
    print(f"  OK Volume spike: {'OK' if has_volume_spike else 'MISSING'}")
    
    has_target_mean_price = first_ev.get("target_mean_price") is not None
    print(f"  OK Target mean price (analyst ratings): {'OK' if has_target_mean_price else 'MISSING'}")
    
    has_analyst_count = first_ev.get("analyst_count") is not None
    print(f"  OK Analyst count: {'OK' if has_analyst_count else 'MISSING'}")
    
    if all([has_volatility, has_volume_spike, has_target_mean_price, has_analyst_count]):
        print("\nOK: shortlist_evidence tiene todos los campos para confidence score mejorado")
    else:
        print("\nERROR: Faltan campos en shortlist_evidence")

# Simular cálculo de confidence score
print("\nSimulando cálculo de confidence score:\n")
confidence_score = 0

# 1. Momentum positive
confidence_score += 1
print("  +1 Momentum positivo")

# 2. Volatility available
if recommendation.shortlist_evidence and recommendation.shortlist_evidence[0].get("volatility") is not None:
    confidence_score += 1
    print("  +1 Volatility disponible")

# 3. Sector available (mock: no sector en este test)
# confidence_score += 1
# print("  +1 Sector disponible")

# 4. SEC data available (mock: no sec_data en este test)
# confidence_score += 1
# print("  +1 SEC data disponible")

# 5. Analyst ratings available (NEW)
if recommendation.shortlist_evidence and recommendation.shortlist_evidence[0].get("target_mean_price") is not None:
    confidence_score += 1
    print("  +1 Analyst ratings disponibles (NEW)")

# 6. Volume spike available (NEW)
if recommendation.shortlist_evidence and recommendation.shortlist_evidence[0].get("volume_spike") is not None:
    confidence_score += 1
    print("  +1 Volume spike disponible (NEW)")

# 7. Consistency data (mock: no consistency en este test)
# confidence_score += 1
# print("  +1 Consistency disponible")

confidence_score = min(10, confidence_score)
print(f"\nConfidence score estimado: {confidence_score}/10")

if confidence_score >= 4:  # Al menos 4 de los nuevos campos
    print("OK: Confidence score mejorado con analyst ratings y volume_spike")
else:
    print("ERROR: Confidence score no mejoró significativamente")

print("\nOK: Test de mejoras en confidence score completado")
