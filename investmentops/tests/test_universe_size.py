"""Test para verificar que universe_size coincide con el número de empresas enviadas."""

from investmentops.core.orchestrator import _build_portfolio_summary_data
from investmentops.discovery import discover
from investmentops.config import load_config
from investmentops.core.orchestrator import PortfolioAction

print("=== Test: universe_size coincide con empresas enviadas ===")

config = load_config()
tickers = ["KGC", "BZ", "FICO", "INCY", "ARGX"]

entries = discover(tickers, config=config, top_n=5, backtest_days=90)

portfolio_cash = 10000.0
risk_profile = "moderate"
cash_buffer = 0.1
portfolio_value = 50000.0
positions = []
holdings_list = []

ranked_candidates = [(entry.ticker, entry.score) for entry in entries]

actions = [
    PortfolioAction(
        ticker=entry.ticker,
        held_shares=0.0,
        average_cost=None,
        market_value=None,
        unrealized_pnl=None,
        unrealized_pnl_pct=None,
        action="hold",
        current_price=entry.metrics.get("current_price"),
        target_price=None,
        buy_price=None,
        sell_price=None,
        suggested_shares=10,
        reason="test"
    )
    for entry in entries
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
    all_entries=entries,
)

print(f"Universe size: {data['universe_size']}")
print(f"Len universe: {len(data['universe'])}")
print(f"Len ranked_candidates: {len(data['ranked_candidates'])}")

coincide = data['universe_size'] == len(data['universe']) == len(data['ranked_candidates'])
print(f"Coinciden: {coincide}")

if coincide:
    print("[PASS] Universe size coincide con el número de empresas enviadas")
else:
    print(f"[FAIL] Universe size ({data['universe_size']}) no coincide con universe ({len(data['universe'])}) o ranked_candidates ({len(data['ranked_candidates'])})")
