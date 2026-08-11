"""Test para verificar que las métricas de consistencia se calculan en el contexto de portfolio."""

from investmentops.core.orchestrator import recommend_portfolio
from investmentops.config import load_config

print("=== Test de métricas de consistencia en recommend_portfolio ===")

config = load_config()

try:
    result = recommend_portfolio(
        ["BZ", "FICO"],
        config=config,
        top_n=2,
        backtest_days=90,
        use_ai_summary=False,  # No gastar tokens en IA
        save_report=False,
    )
    
    print(f"PortfolioRecommendation generado")
    print(f"\nNúmero de acciones: {len(result.actions)}")
    
    # Verificar si las métricas de consistencia están en shortlist_evidence
    for candidate in result.shortlist_evidence:
        print(f"\n{candidate.get('ticker')}:")
        print(f"  margin_consistency: {candidate.get('margin_consistency')}")
        print(f"  roe_consistency: {candidate.get('roe_consistency')}")
        print(f"  cashflow_consistency: {candidate.get('cashflow_consistency')}")
    
    print("\nTest completado")
                
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
