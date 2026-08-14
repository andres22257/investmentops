#!/usr/bin/env python3
"""Check what guidance/target data yfinance provides."""
import yfinance as yf

ticker = yf.Ticker('AAPL')
info = ticker.info

print('=== Guidance/Target Related Keys ===')
guidance_keywords = ['target', 'estimate', 'guide', 'forward', 'revenue', 'earnings', 'analyst']
for k in sorted(info.keys()):
    if any(kw in k.lower() for kw in guidance_keywords):
        v = info.get(k)
        if v is not None:
            print(f'{k}: {v}')

print('\n=== Key Targets ===')
print(f'targetPrice (analyst consensus): {info.get("targetPrice")}')
print(f'numberOfAnalysts: {info.get("numberOfAnalysts")}')
print(f'recommendationKey: {info.get("recommendationKey")}')

print('\n=== Earnings Info ===')
print(f'earningsDate: {info.get("earningsDate")}')
print(f'earningsTimezoneType: {info.get("earningsTimezoneType")}')
print(f'earningsTzOffset: {info.get("earningsTzOffset")}')

# Check if there's forward data in quarterly_financials
print('\n=== Quarterly Financials Available ===')
if hasattr(ticker, 'quarterly_financials'):
    qf = ticker.quarterly_financials
    if qf is not None and not qf.empty:
        print(f'Columns: {list(qf.index)[:5]}...')
        print(f'Dates: {list(qf.columns)[:3]}')

# Check earnings history
print('\n=== Earnings History Sample ===')
if hasattr(ticker, 'earnings_history'):
    eh = ticker.earnings_history
    if eh is not None and not eh.empty:
        print(f'Columns: {list(eh.columns)}')
        print(eh.head(2))
    else:
        print('No earnings history available')
