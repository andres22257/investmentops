"""Test para verificar si los screeners están disponibles en el payload."""

from investmentops.core.orchestrator import recommend_portfolio
from investmentops.config import load_config

print("=== Test de disponibilidad de screeners ===")

config = load_config()

result = recommend_portfolio(
    ["KGC", "BZ", "FICO"],
    config=config,
    top_n=3,
    backtest_days=90,
    use_ai_summary=False,
    save_report=False,
)

print("Candidates en universe:")
for candidate in result.ranked_candidates:
    ticker = candidate[0]
    print(f"\n{ticker}:")
    # Buscar en shortlist_evidence
    for evidence in result.shortlist_evidence:
        if evidence.get('ticker') == ticker:
            print(f"  screeners: {evidence.get('screeners')}")
            print(f  "  screener_score: {evidence.get('screener_score')}")
            break
