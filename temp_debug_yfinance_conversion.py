from unittest.mock import patch
import pandas as pd
from investmentops.data_providers.yfinance import YahooFinanceFundamentalsProvider
from investmentops.data_layer.normalization import financial_statement_from_raw

class FXTicker:
    def __init__(self, ticker: str) -> None:
        self.ticker = ticker

    def history(self, *args, **kwargs):
        return pd.DataFrame({'Close': [4000.0]}, index=[pd.Timestamp('2026-07-31')])

class DummyTicker:
    def __init__(self, ticker: str) -> None:
        self.ticker = ticker
        self.info = {
            'symbol': ticker,
            'currency': 'USD',
            'marketCap': 1000000000,
            'currentPrice': 123.45,
        }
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
    raw = provider.fetch('AAPL')
    print('raw quote:', raw.payload['quote'])
    print('income_stmt raw:', raw.payload['income_statement'])
    print('balance_sheet raw:', raw.payload['balance_sheet_statement'])
    stmt = financial_statement_from_raw(raw)
    print('statement revenue', stmt.revenue, 'net_income', stmt.net_income, 'debt', stmt.debt)
