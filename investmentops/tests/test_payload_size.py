"""Test para verificar el tamaño del payload enviado a la IA."""

from investmentops.core.orchestrator import _build_portfolio_summary_data
from investmentops.discovery import discover
from investmentops.config import load_config

print("=== Test de tamaño del payload ===")

config = load_config()
tickers = ["KGC", "BZ", "FICO", "INCY", "ARGX", "GOOGL", "HALO", "YB", "TWLO", "TDG", "FSM", "FTNT", "HWM", "ZM", "MDT"]

entries = discover(tickers, config=config, top_n=15, backtest_days=90)

# Crear datos de portfolio simulados
portfolio_cash = 10000.0
risk_profile = "moderate"
cash_buffer = 0.1
portfolio_value = 50000.0
positions = []
holdings_list = []

# Crear ranked_candidates
ranked_candidates = [(entry.ticker, entry.score) for entry in entries]

# Crear acciones simuladas
from investmentops.core.orchestrator import PortfolioAction
actions = [
    PortfolioAction(
        ticker=entry.ticker,
        action="hold" if i < 3 else "buy",
        suggested_shares=10 if i < 3 else 5,
        allocation_value=1000.0 if i < 3 else 500.0,
        reason="test"
    )
    for i, entry in enumerate(entries)
]

data = _build_portfolio_summary_data(
    selected=entries,
    ranked_candidates=ranked_candidates,
    actions=actions,
    portfolio_cash=portfolio_cash,
    risk_profile=risk_profile,
    cash_buffer=cash_buffer,
    portfolio_value=portfolio_value,
    positions=positions,
    holdings_list=holdings_list,
    universe_size=244,
    all_entries=entries,
)

print(f"universe_size: {data['universe_size']}")
print(f"len(universe): {len(data['universe'])}")
print(f"len(ranked_candidates): {len(data['ranked_candidates'])}")
print(f"len(candidate_actions): {len(data['candidate_actions'])}")
