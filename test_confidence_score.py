"""Test para evaluar cómo mejorar el nivel de confianza del sistema sin agregar ruido."""
from investmentops.core.orchestrator import _build_portfolio_summary_data
from investmentops.discovery import DiscoveryEntry
from investmentops.data_layer.portfolio import PortfolioPosition

print("Test: Nivel de Confianza del Sistema\n")
print("=" * 60)

# Crear datos de prueba simulando un caso real
test_entries = [
    DiscoveryEntry(
        ticker="KGC",
        score=0.7041,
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
            "margin_consistency": 0.8,
            "roe_consistency": 0.75,
            "cashflow_consistency": 0.7,
        }
    ),
    DiscoveryEntry(
        ticker="FICO",
        score=0.6852,
        metrics={
            "current_price": 1150.50,
            "target_mean_price": 1250.00,
            "momentum_7d": 0.02,
            "momentum_30d": 0.15,
            "volume_spike": 1.2,
            "market_cap": 23450000000,
            "revenue": 1990000000,
            "net_income": 650000000,
            "forward_pe": 18.50,
            "return_on_equity": 0.35,
            "margin_consistency": 0.85,
            "roe_consistency": 0.8,
            "cashflow_consistency": 0.75,
        }
    ),
    DiscoveryEntry(
        ticker="GOOGL",
        score=0.6620,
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
            "margin_consistency": 0.9,
            "roe_consistency": 0.85,
            "cashflow_consistency": 0.8,
        }
    )
]

ranked_candidates = [("KGC", 0.7041), ("FICO", 0.6852), ("GOOGL", 0.6620)]
actions = []
portfolio_cash = 764.77
risk_profile = "aggressive"
cash_buffer = 0.1
portfolio_value = 870.87
positions = [PortfolioPosition(ticker="KGC", shares=3.885, average_cost=25.74)]
holdings_list = ["KGC"]

# Simular estructura de recomendación para calcular confianza
class MockRecommendation:
    def __init__(self):
        self.ranked_candidates = [
            {"ticker": "KGC", "score": 0.7041, "current_price": 27.31, "target_price": 35.50},
            {"ticker": "FICO", "score": 0.6852, "current_price": 1150.50, "target_price": 1250.00},
            {"ticker": "GOOGL", "score": 0.6620, "current_price": 175.25, "target_price": 195.00}
        ]
        self.shortlist_evidence = [
            {
                "ticker": "KGC",
                "margin_consistency": 0.8,
                "roe_consistency": 0.75,
                "cashflow_consistency": 0.7,
                "screener_score": 4.0
            },
            {
                "ticker": "FICO",
                "margin_consistency": 0.85,
                "roe_consistency": 0.8,
                "cashflow_consistency": 0.75,
                "screener_score": 3.0
            },
            {
                "ticker": "GOOGL",
                "margin_consistency": 0.9,
                "roe_consistency": 0.85,
                "cashflow_consistency": 0.8,
                "screener_score": 3.5
            }
        ]
        self.actions = []

rec = MockRecommendation()

# Calcular confianza actual (sin nuevos datos)
confidence_score = 0
if rec.ranked_candidates:
    confidence_score += 2
if rec.shortlist_evidence:
    confidence_score += 2
if rec.actions:
    confidence_score += 2
if len(rec.ranked_candidates) >= 3:
    confidence_score += 1

# Price statistics (simulado)
price_stats_count = sum(1 for a in rec.ranked_candidates if a.get('current_price') is not None)
if price_stats_count >= max(1, len(rec.ranked_candidates) // 3):
    confidence_score += 1

# Consistency metrics
consistency_count = 0
for ev in rec.shortlist_evidence:
    if ev.get('margin_consistency') is not None or ev.get('roe_consistency') is not None or ev.get('cashflow_consistency') is not None:
        consistency_count += 1
if rec.shortlist_evidence and consistency_count >= max(1, len(rec.shortlist_evidence) // 4):
    confidence_score += 1

# Presence of screeners
screener_presence = any((ev.get('screener_score') or 0) > 0 for ev in rec.shortlist_evidence)
if screener_presence:
    confidence_score += 1

confidence_score = min(10, confidence_score)

print(f"Confianza actual (sin nuevos datos): {confidence_score}/10")
print(f"  - Ranked candidates: +2")
print(f"  - Shortlist evidence: +2")
print(f"  - Actions: +0 (no hay acciones)")
print(f"  - Breadth >= 3: +1")
print(f"  - Price statistics: +1")
print(f"  - Consistency metrics: +1")
print(f"  - Screeners presence: +1")
print()

# Probar con nuevos datos agregados
print("Mejoras potenciales sin agregar ruido:")
print("-" * 60)

# 1. Agregar sector_news y analyst_ratings al payload
print("1. Datos ya agregados al payload:")
print("   - sector_news: +0 (complementario, no aumenta confianza)")
print("   - analyst_ratings: +0 (complementario, sin API key retorna {})")
print()

# 2. Mejorar cálculo de consistencia (ya disponible)
print("2. Consistency metrics: +1 (ya implementado)")
print()

# 3. Actions score podría mejorarse si IA genera acciones
print("3. Actions: +0 (requiere IA, no determinista)")
print()

# 4. Podría agregar punto si hay múltiples fuentes de datos
print("4. Multi-source data: +0 (requiere más complejidad)")
print()

print("Conclusión:")
print("-" * 60)
print(f"Confianza actual: {confidence_score}/10")
print("Mejoras posibles sin ruido:")
print("- Nada significativo, el cálculo ya es sólido")
print("- Los nuevos datos (sector_news, analyst_ratings) son complementarios")
print("- Agregar puntos por estos datos sería inflar artificialmente la confianza")
print()
print("Recomendación: MANTENER cálculo actual. Los nuevos datos mejoran la")
print("calidad de la decisión de la IA, pero no deben aumentar la confianza")
print("determinista del sistema.")