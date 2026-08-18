"""Test unitario para verificar el cálculo de confianza del portfolio report."""
from investmentops.core.orchestrator import PortfolioRecommendation, PortfolioAction

print("Test: Cálculo de Confianza del Portfolio Report\n")
print("=" * 60)

# Añadir acciones
actions = [
    PortfolioAction(
        ticker="AAPL",
        action="buy",
        suggested_shares=10,
        buy_price=150.0,
        target_price=180.0,
        reason="Strong fundamentals",
        price_statistics={"current_price": 150.0, "target_price": 180.0},
    )
]

# Crear una recomendación simulada con datos mínimos
recommendation = PortfolioRecommendation(
    portfolio_tickers=["AAPL", "MSFT", "GOOGL"],
    ranked_candidates=[("AAPL", 0.85), ("MSFT", 0.78), ("GOOGL", 0.72)],
    recommendation="buy",
    rationale="Test recommendation",
    cash=1000.0,
    risk_profile="aggressive",
    holdings_tickers=("AAPL",),
    actions=actions,
)

# Añadir shortlist evidence con datos de calidad
shortlist_evidence = [
    {
        "ticker": "AAPL",
        "score": 0.85,
        "category_scores": {
            "momentum": 0.7,
            "valuation": 0.8,
            "growth": 0.75,
            "quality": 0.85,
            "risk": 0.6,
            "consistency": 0.9,
        },
        "margin_consistency": 0.85,
        "roe_consistency": 0.8,
        "cashflow_consistency": 0.75,
        "screener_score": 4.0,
        "volatility": 0.25,
        "sector": "Technology",
        "beta": 1.1,
    }
]

# Crear una recomendación simulada con datos mínimos
recommendation = PortfolioRecommendation(
    portfolio_tickers=["AAPL", "MSFT", "GOOGL"],
    ranked_candidates=[("AAPL", 0.85), ("MSFT", 0.78), ("GOOGL", 0.72)],
    recommendation="buy",
    rationale="Test recommendation",
    cash=1000.0,
    risk_profile="aggressive",
    holdings_tickers=("AAPL",),
    actions=actions,
    shortlist_evidence=shortlist_evidence,
)

# Calcular confianza manualmente según la lógica del código
print("Calculando nivel de confianza actual...")
confidence_score = 0

# Base: ranking y shortlist
if recommendation.ranked_candidates:
    confidence_score += 2
    print("  +2: ranked_candidates disponibles")
if recommendation.shortlist_evidence:
    confidence_score += 2
    print("  +2: shortlist_evidence disponible")

# Evidence of actionable suggestions
if recommendation.actions:
    confidence_score += 2
    print("  +2: actions disponibles")

# Breadth of ranked candidates
if len(recommendation.ranked_candidates) >= 3:
    confidence_score += 1
    print("  +1: >= 3 ranked candidates")

# Price statistics
price_stats_count = sum(1 for a in recommendation.actions if getattr(a, 'price_statistics', None) is not None)
if price_stats_count >= max(1, len(recommendation.actions) // 3 if recommendation.actions else 1):
    confidence_score += 1
    print("  +1: price statistics disponibles")

# Consistency metrics
consistency_count = 0
for ev in recommendation.shortlist_evidence or ():
    if ev.get('margin_consistency') is not None or ev.get('roe_consistency') is not None or ev.get('cashflow_consistency') is not None:
        consistency_count += 1
if recommendation.shortlist_evidence and consistency_count >= max(1, len(recommendation.shortlist_evidence or []) // 4):
    confidence_score += 1
    print("  +1: consistency metrics disponibles")

# Screeners
screener_presence = any((ev.get('screener_score') or 0) > 0 for ev in recommendation.shortlist_evidence or ())
if screener_presence:
    confidence_score += 1
    print("  +1: screeners disponibles")

# Volatility (del universe - simulado con shortlist_evidence)
volatility_available = any(ev.get("volatility") is not None for ev in recommendation.shortlist_evidence or [])
if volatility_available:
    confidence_score += 1
    print("  +1: volatility disponible")

# Sector (del universe - simulado con shortlist_evidence)
sector_available = any(ev.get("sector") is not None for ev in recommendation.shortlist_evidence or [])
if sector_available:
    confidence_score += 1
    print("  +1: sector disponible")

confidence_score = min(10, confidence_score)
print(f"\nNivel de confianza actual: {confidence_score}/10")

# Verificar áreas para mejorar
print("\nAnálisis de áreas para mejorar:")
print(f"  ¿Tiene datos de volatility? {'SI' if volatility_available else 'NO'}")
print(f"  ¿Tiene datos de sector? {'SI' if sector_available else 'NO'}")
print(f"  ¿Tiene datos de beta? {'SI' if any(ev.get('beta') is not None for ev in recommendation.shortlist_evidence or []) else 'NO'}")
print(f"  ¿Tiene datos de screeners? {'SI' if screener_presence else 'NO'}")
print(f"  ¿Tiene datos de consistency? {'SI' if consistency_count > 0 else 'NO'}")

if confidence_score == 10:
    print("\nOK: Nivel de confianza máximo alcanzado")
else:
    print(f"\nINFO: Nivel de confianza {confidence_score}/10, posible mejorar agregando más datos")