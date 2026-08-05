from unittest.mock import patch
import pandas as pd
from investmentops.data_providers.yfinance import YahooFinanceFundamentalsProvider, _normalize_info_payload

class FXTicker:
    def __init__(self, ticker: str) -> None:
        self.ticker = ticker

    def history(self, *args, **kwargs):
        return pd.DataFrame({'Close': [4000.0]}, index=[pd.Timestamp('2026-07-31')])

class DummyTicker:
    def __init__(self, ticker: str) -> None:
        self.ticker = ticker
        self.info = {'symbol': ticker, 'currency': 'USD', 'marketCap': 1000000000, 'currentPrice': 123.45}
        self.balance_sheet = [{'date': '2024-12-31', 'totalAssets': 1000000.0}]
        self.cashflow = [{'date': '2024-12-31', 'freeCashFlow': 200000.0}]
        self.income_stmt = [{'date': '2024-12-31', 'totalRevenue': 800000.0}]

class CurrencyTicker(DummyTicker):
    def __init__(self, ticker: str) -> None:
        super().__init__(ticker)
        self.info = {
            'symbol': ticker,
            'currency': 'USD',
            'financialCurrency': 'COP',
            'marketCap': 1000000000,
            'currentPrice': 100.0,
        }
        self.income_stmt = [{'date': '2024-12-31', 'totalRevenue': 4000000000.0}]
        self.balance_sheet = [{'date': '2024-12-31', 'totalDebt': 2000000000.0}]


def side_effect(ticker: str):
    if ticker == 'USDCOP=X':
        return FXTicker(ticker)
    return CurrencyTicker(ticker)

with patch('investmentops.data_providers.yfinance.yf.Ticker') as mock_ticker:
    mock_ticker.side_effect = side_effect
    provider = YahooFinanceFundamentalsProvider()
    asset = provider._timeout and None
    # replicate provider logic up to currency extraction
    asset = mock_ticker('AAPL')
    info = _normalize_info_payload(getattr(asset, 'info', None))
    quote_fallbacks = {}
    quote_currency = info.get('currency') or info.get('financialCurrency') or quote_fallbacks.get('currency')
    statement_currency = info.get('financialCurrency') or info.get('currency') or quote_fallbacks.get('currency')
    print('info:', info)
    print('quote_currency:', quote_currency)
    print('statement_currency:', statement_currency)
    print('statement_currency == quote_currency?', statement_currency == quote_currency)
    raw = provider.fetch('AAPL')
    print('raw quote:', raw.payload['quote'])
    print('income_stmt raw:', raw.payload['income_statement'])
