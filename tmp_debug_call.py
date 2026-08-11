from unittest.mock import patch
from investmentops.core.orchestrator import recommend_portfolio

def fake_discover(tickers, config=None, top_n=None, backtest_days=None):
    Entry = type
    return [
        Entry('Entry', (), {'ticker': 'AAPL', 'score': 0.20, 'metrics': {'momentum_30d': 0.10, 'forward_pe':25.0, 'earnings_quarterly_growth':0.05,'dividend_yield':0.0,'profit_margins':0.05,'debt_to_equity':3.0,'beta':1.5}})(),
        Entry('Entry', (), {'ticker': 'VALUE', 'score': 0.05, 'metrics': {'momentum_30d':0.10,'forward_pe':8.0,'price_to_book':0.8,'earnings_quarterly_growth':0.35,'dividend_yield':0.08,'profit_margins':0.25,'debt_to_equity':0.4,'beta':0.8}})(),
    ]

with patch('investmentops.discovery.discover', side_effect=fake_discover):
    res = recommend_portfolio(['AAPL','VALUE'], top_n=2, backtest_days=0)
    print('ranked candidates:', res.ranked_candidates)
    print('recommendation:', res.recommendation)
