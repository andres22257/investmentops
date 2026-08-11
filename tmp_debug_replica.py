from investmentops.core.orchestrator import _rank_portfolio_candidates
Entry = type
entries = [
    Entry('Entry', (), {'ticker': 'AAPL', 'score': 0.20, 'metrics': {'momentum_30d': 0.10, 'forward_pe':25.0, 'earnings_quarterly_growth':0.05,'dividend_yield':0.0,'profit_margins':0.05,'debt_to_equity':3.0,'beta':1.5}})(),
    Entry('Entry', (), {'ticker': 'VALUE', 'score': 0.05, 'metrics': {'momentum_30d':0.10,'forward_pe':8.0,'price_to_book':0.8,'earnings_quarterly_growth':0.35,'dividend_yield':0.08,'profit_margins':0.25,'debt_to_equity':0.4,'beta':0.8}})(),
]

# Simulate recommend_portfolio normalized_candidates building (all_have_deep True path)
deep_metric_keys = (
    "forward_pe",
    "price_to_book",
    "priceToBook",
    "pb",
    "earnings_quarterly_growth",
    "earningsQuarterlyGrowth",
    "profit_margins",
    "debt_to_equity",
    "beta",
)
all_have_deep = all(any(k in (entry.metrics or {}) for k in deep_metric_keys) for entry in entries)
normalized_candidates = {}
if all_have_deep:
    for entry in entries:
        # In recommend_portfolio, synthetic_normalized constructed only if revenue/net_income/debt present
        # Here we mimic that: no synthetic normalized available (metrics lack revenue/net_income)
        normalized_candidates[entry.ticker] = (None, [])
else:
    for entry in entries:
        normalized_candidates[entry.ticker] = (None, [])

ranked_with_norm = _rank_portfolio_candidates(entries, normalized_candidates=normalized_candidates, config=None)
ranked_without_norm = _rank_portfolio_candidates(entries, normalized_candidates=None, config=None)

print('with normalized mapping:', [(e.ticker, e.score) for e in ranked_with_norm])
print('without normalized mapping:', [(e.ticker, e.score) for e in ranked_without_norm])
