"""Test simple para verificar que buy_signal y sell_signal NO están en el payload."""

from investmentops.core.orchestrator import _build_portfolio_summary_data
from investmentops.discovery import discover
from investmentops.config import load_config
from investmentops.core.orchestrator import PortfolioAction

print("=== Test simple: buy_signal y sell_signal ===")

config = load_config()
tickers = ["KGC"]

entries = discover(tickers, config=config, top_n=1, backtest_days=90)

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

candidate = data['ranked_candidates'][0]
print(f"Ticker: {candidate['ticker']}")
print(f"Has buy_signal: {'buy_signal' in candidate}")
print(f"Has sell_signal: {'sell_signal' in candidate}")
print(f"Universe size: {data['universe_size']}")
print(f"Len universe: {len(data['universe'])}")
print(f"Len ranked_candidates: {len(data['ranked_candidates'])}")
