"""Test para validar revenue y net_income del reporte."""

import yfinance as yf

print("=== Validación de revenue y net_income ===")

tickers_data = [
    ("KGC", 7051100000, 2390100000),
    ("BZ", 8267518000, 2735340000),
    ("FICO", 1990869000, 651946000),
]

for ticker, report_revenue, report_net_income in tickers_data:
    print(f"\n{ticker}:")
    yf_ticker = yf.Ticker(ticker)
    info = yf_ticker.info
    
    yf_revenue = info.get('totalRevenue')
    yf_net_income = info.get('netIncomeToCommon')
    
    print(f"  Revenue reporte: {report_revenue}")
    print(f"  Revenue yfinance: {yf_revenue}")
    print(f"  Coincide: {report_revenue == yf_revenue}")
    
    print(f"  Net income reporte: {report_net_income}")
    print(f"  Net income yfinance: {yf_net_income}")
    print(f"  Coincide: {report_net_income == yf_net_income}")
