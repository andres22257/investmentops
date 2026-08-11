"""Test para verificar métricas de consistencia específicas para FICO y ARGX."""

import yfinance as yf
import numpy as np

print("=== Test de métricas de consistencia para FICO y ARGX ===")

for ticker in ["FICO", "ARGX"]:
    print(f"\n{ticker}:")
    try:
        ticker_obj = yf.Ticker(ticker)
        financials = ticker_obj.financials
        
        # Margin consistency
        revenue_series = financials.loc['Total Revenue'].dropna().values
        net_income_series = financials.loc['Net Income Common Stockholders'].dropna().values
        
        min_length = min(len(revenue_series), len(net_income_series))
        margin_series = []
        for i in range(min_length):
            if revenue_series[i] > 0:
                margin_series.append(net_income_series[i] / revenue_series[i])
        
        if len(margin_series) > 1:
            mean_margin = np.mean(margin_series)
            std_margin = np.std(margin_series)
            if mean_margin > 0:
                margin_consistency = 1 - (std_margin / mean_margin)
                margin_consistency = max(0.0, min(1.0, margin_consistency))
                print(f"  margin_consistency: {margin_consistency:.3f}")
            else:
                print(f"  margin_consistency: None (mean_margin <= 0)")
        else:
            print(f"  margin_consistency: None (datos insuficientes)")
        
        # ROE consistency
        balance = ticker_obj.balance_sheet
        if 'Stockholders Equity' in balance.index:
            equity_series = balance.loc['Stockholders Equity'].dropna().values
            
            if len(equity_series) > 1 and len(net_income_series) > 1:
                min_length = min(len(equity_series), len(net_income_series))
                roe_series = []
                for i in range(min_length):
                    if equity_series[i] > 0:
                        roe_series.append(net_income_series[i] / equity_series[i])
                
                if len(roe_series) > 1:
                    mean_roe = np.mean(roe_series)
                    std_roe = np.std(roe_series)
                    if mean_roe > 0:
                        roe_consistency = 1 - (std_roe / mean_roe)
                        roe_consistency = max(0.0, min(1.0, roe_consistency))
                        print(f"  roe_consistency: {roe_consistency:.3f}")
                    else:
                        print(f"  roe_consistency: None (mean_roe <= 0)")
                else:
                    print(f"  roe_consistency: None (datos insuficientes)")
            else:
                print(f"  roe_consistency: None (no equity data)")
        
        # Cashflow consistency
        cashflow = ticker_obj.cash_flow
        if 'Free Cash Flow' in cashflow.index:
            cf_series = cashflow.loc['Free Cash Flow'].dropna().values
            
            if len(cf_series) > 1:
                mean_cf = np.mean(cf_series)
                std_cf = np.std(cf_series)
                if mean_cf > 0:
                    cf_consistency = 1 - (std_cf / mean_cf)
                    cf_consistency = max(0.0, min(1.0, cf_consistency))
                    print(f"  cashflow_consistency: {cf_consistency:.3f}")
                else:
                    print(f"  cashflow_consistency: None (mean_cf <= 0)")
            else:
                print(f"  cashflow_consistency: None (datos insuficientes)")
        else:
            print(f"  cashflow_consistency: None (no cashflow data)")
            
    except Exception as e:
        print(f"  Error: {type(e).__name__}: {e}")
