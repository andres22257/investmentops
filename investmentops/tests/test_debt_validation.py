"""Test para validar debt del reporte."""

import yfinance as yf

print("=== Validación de debt ===")

tickers_data = [
    ("KGC", 738200000),
    ("BZ", 158043000),
    ("FICO", 3074878000),
]

for ticker, report_debt in tickers_data:
    print(f"\n{ticker}:")
    yf_ticker = yf.Ticker(ticker)
    info = yf_ticker.info
    
    yf_debt = info.get('totalDebt')
    yf_debt_to_equity = info.get('debtToEquity')
    
    print(f"  Debt reporte: {report_debt}")
    print(f"  Debt yfinance: {yf_debt}")
    print(f"  Coincide: {report_debt == yf_debt}")
    print(f"  Debt to equity: {yf_debt_to_equity}")
