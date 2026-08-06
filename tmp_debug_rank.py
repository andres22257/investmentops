from unittest.mock import patch
from investmentops.core.orchestrator import recommend_portfolio, _rank_portfolio_candidates
from investmentops.discovery import DiscoveryEntry

with patch('investmentops.discovery.discover') as mock_discover:
    mock_discover.return_value = [
        type('Entry', (), {'ticker':'AAPL','score':0.12,'metrics':{}})(),
        type('Entry', (), {'ticker':'MSFT','score':0.07,'metrics':{}})(),
    ]
    entries = [DiscoveryEntry(ticker='AAPL', score=0.12, metrics={}), DiscoveryEntry(ticker='MSFT', score=0.07, metrics={})]
    ranked = _rank_portfolio_candidates(entries)
    print('ranked helper', [e.ticker for e in ranked])
    result = recommend_portfolio(['AAPL','MSFT'], top_n=2, backtest_days=30)
    print('result ranked', result.ranked_candidates)
    print(result.recommendation)
