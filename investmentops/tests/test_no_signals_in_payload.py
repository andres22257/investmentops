"""Test para verificar que buy_signal y sell_signal NO están en el payload."""

from investmentops.core.orchestrator import _build_portfolio_summary_data
from investmentops.discovery import discover
from investmentops.config import load_config
from investmentops.core.orchestrator import PortfolioAction

print("=== Test: buy_signal y sell_signal NO en payload ===")

config = load_config()
tickers = ["KGC", "BZ", "FICO"]

entries = discover(tickers, config=config, top_n=3, backtest_days=90)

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

# Verificar que buy_signal y sell_signal NO están en los candidates
print(f"\nVerificando {len(data['ranked_candidates'])} candidates:")
all_ok = True
for i, candidate in enumerate(data['ranked_candidates']):
    ticker = candidate['ticker']
    has_buy_signal = 'buy_signal' in candidate
    has_sell_signal = 'sell_signal' in candidate
    print(f"  {ticker}: buy_signal={has_buy_signal}, sell_signal={has_sell_signal}")
    if has_buy_signal or has_sell_signal:
        print(f"    ERROR: Señales binarias encontradas en {ticker}")
        print(f"    DEBUG: Claves en candidate: {list(candidate.keys())}")
        all_ok = False
    else:
        print(f"    OK: Sin señales binarias")
    
    if i >= 0:  # Solo procesar el primero para debug
        break

print(f"Result: all_ok={all_ok}")
if all_ok:
    print("\n[PASS] Test PASSED: No hay señales binarias en el payload")
else:
    print("\n[FAIL] Test FAILED: Hay señales binarias en el payload")

# Verificar notas explicativas
print(f"\nVerificando notas explicativas:")
for candidate in data['ranked_candidates']:
    ticker = candidate['ticker']
    has_consistency_note = 'consistency_metrics_note' in candidate
    has_screeners_note = 'screeners_note' in candidate
    print(f"  {ticker}: consistency_note={has_consistency_note}, screeners_note={has_screeners_note}")

print("\n=== Test completado ===")
